import os
import html
import requests
import streamlit as st
import folium
from streamlit_folium import st_folium

st.set_page_config(page_title='내 주변 맛집 찾기', page_icon='🍴', layout='wide')
KAKAO_REST_API_KEY = os.getenv('KAKAO_REST_API_KEY', '')
headers = {'Authorization': f'KakaoAK {KAKAO_REST_API_KEY}'}

# 카카오 API 요청 공통 함수
def kakao_search(url, params):
    response = requests.get(url, headers=headers, params=params, timeout=10)
    response.raise_for_status()
    return response.json()['documents']

# 주소를 위도, 경도로 변환
def address_to_coord(address):
    url = 'https://dapi.kakao.com/v2/local/search/address.json'
    documents = kakao_search(url, {'query': address})
    if not documents:
        return None, None
    return float(documents[0]['y']), float(documents[0]['x'])

# 주변 장소 검색
def search_keywords(lat, lng, keywords=None, radius=1000):
    if keywords is None:
        keywords = ['맛집']
    if isinstance(keywords, str):
        keywords = [keywords]
    url = 'https://dapi.kakao.com/v2/local/search/keyword.json'
    all_places = []
    for keyword in keywords:
        params = {'query': keyword, 'x': lng, 'y': lat,
                  'radius': radius, 'sort': 'distance', 'size': 10}
        for place in kakao_search(url, params):
            place['search_keyword'] = keyword
            all_places.append(place)
    return all_places

st.markdown("""<style>
.block-container {max-width: 1440px; padding-top: 2rem;}
.stButton button, .stFormSubmitButton button {border-radius: 12px; font-weight: 700;}
[data-testid="stVerticalBlockBorderWrapper"] {border-radius: 14px;}
.brand {font-size: 2.3rem; font-weight: 800; letter-spacing: -0.06em; color: #216b4c;}
.tagline {color: #748078; margin-bottom: 1.5rem;}
</style><div class="brand">🍴 내 주변 맛집 찾기</div><div class="tagline">당신의 주변에서 발견하는 맛있는 순간</div>""", unsafe_allow_html=True)
if not KAKAO_REST_API_KEY:
    st.warning('KAKAO_REST_API_KEY 환경 변수를 설정해 주세요.')
    st.stop()

with st.form('search'):
    c1, c2, c3 = st.columns([3, 2, 1])
    with c1:
        address = st.text_input('어디에서 찾으시나요?', placeholder='서울특별시 종로구 세종대로 175')
    with c2:
        keywords = st.multiselect('검색 대상', ['맛집', '카페', '베이커리'], default=['맛집', '카페', '베이커리'])
    with c3:
        radius = st.selectbox('검색 반경 (m)', [500, 1000, 2000, 3000, 5000], index=1)
    submitted = st.form_submit_button('주변 장소 검색', type='primary', use_container_width=True)

if submitted:
    st.session_state.pop('result', None)
    if not address.strip() or not keywords:
        st.warning('주소와 검색 대상을 입력해 주세요.')
    else:
        try:
            lat, lng = address_to_coord(address.strip())
            if lat is None:
                st.warning('주소를 찾지 못했습니다. 도로명 또는 지번 주소를 입력해 주세요.')
            else:
                places = search_keywords(lat, lng, keywords, radius)
                st.session_state['result'] = (address, lat, lng, radius, places)
        except (requests.RequestException, ValueError, KeyError):
            st.error('카카오 API 요청에 실패했습니다. API 키, 권한 및 네트워크를 확인해 주세요.')

if 'result' in st.session_state:
    address, lat, lng, radius, places = st.session_state['result']
    places = sorted(places, key=lambda p: int(p['distance'] or 0))
    unique = {}
    for p in places:
        unique.setdefault(p['id'], p)
    places = list(unique.values())
    st.subheader(f'주변 검색 결과 · {len(places)}곳')
    st.text(address)
    left, right = st.columns([1, 1.8], gap='medium')
    colors = {'맛집': 'red', '카페': 'orange', '베이커리': 'green'}
    icons = {'맛집': '🍴', '카페': '☕', '베이커리': '🥐'}
    with left:
        st.markdown('**가까운 장소부터 보기**')
        with st.container(height=570):
            if not places:
                st.info('검색 반경 내에 검색 결과가 없습니다.')
            for i, p in enumerate(places, 1):
                with st.container(border=True):
                    st.caption(f"{icons[p['search_keyword']]} {p['search_keyword']} · {p['distance']}m")
                    st.text(f"{i}. {p['place_name']}")
                    st.caption(p['road_address_name'] or p['address_name'])
                    if p.get('phone'):
                        st.caption(p['phone'])
                    if p.get('place_url', '').startswith('https://place.map.kakao.com/') or p.get('place_url', '').startswith('http://place.map.kakao.com/'):
                        st.link_button('카카오맵 상세 정보 ↗', p['place_url'])
    with right:
        st.markdown('**주변 지도**')
        m = folium.Map(location=[lat, lng], zoom_start=15, tiles='CartoDB positron')
        folium.Marker([lat, lng], tooltip='입력한 주소', icon=folium.Icon(color='blue', icon='home')).add_to(m)
        folium.Circle([lat, lng], radius=radius, color='#216b4c', fill=True, fill_opacity=0.07).add_to(m)
        for i, p in enumerate(places, 1):
            name = html.escape(p['place_name'])
            road = html.escape(p['road_address_name'] or p['address_name'])
            distance = html.escape(p['distance'])
            folium.Marker([float(p['y']), float(p['x'])], tooltip=f'{i}. {name}',
                          popup=folium.Popup(f'<b>{i}. {name}</b><br>{road}<br>{distance}m', max_width=300),
                          icon=folium.Icon(color=colors[p['search_keyword']])).add_to(m)
        if places:
            m.fit_bounds([[lat, lng]] + [[float(p['y']), float(p['x'])] for p in places], max_zoom=16)
        st_folium(m, height=570, use_container_width=True, returned_objects=[])
        st.caption('🔵 기준 위치 · 🔴 맛집 · 🟠 카페 · 🟢 베이커리')
    st.caption('카카오 키워드 검색 결과입니다. 거리는 입력한 위치 기준 직선거리이며, 평점이나 맛을 기준으로 검증한 추천은 아닙니다.')
else:
    st.info('주소와 검색 조건을 입력하면 주변 장소 목록과 지도가 표시됩니다.')
