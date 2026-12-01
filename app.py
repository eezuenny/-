import os
import html
import requests
import streamlit as st
import folium
from streamlit_folium import st_folium

st.set_page_config(page_title='우리 동네 맛집 찾기', layout='wide')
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

st.title('우리 동네 맛집 찾기')
st.write('주소를 입력하고 주변 장소를 지도에서 확인하세요.')
if not KAKAO_REST_API_KEY:
    st.warning('KAKAO_REST_API_KEY 환경 변수를 설정해 주세요.')
    st.stop()

with st.form('search'):
    address = st.text_input('주소', placeholder='서울특별시 종로구 세종대로 175')
    keywords = st.multiselect('검색 대상', ['맛집', '카페', '베이커리'], default=['맛집', '카페', '베이커리'])
    radius = st.selectbox('검색 반경 (m)', [500, 1000, 2000, 3000, 5000], index=1)
    submitted = st.form_submit_button('주변 장소 검색')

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
    st.subheader(f'{address} 주변 검색 결과 ({len(places)}건)')
    m = folium.Map(location=[lat, lng], zoom_start=15)
    folium.Marker([lat, lng], tooltip='입력한 주소', icon=folium.Icon(color='blue', icon='home')).add_to(m)
    folium.Circle([lat, lng], radius=radius, color='blue', fill=True, fill_opacity=0.07).add_to(m)
    colors = {'맛집': 'red', '카페': 'orange', '베이커리': 'green'}
    for place in places:
        keyword = place['search_keyword']
        name = html.escape(place['place_name'])
        road = html.escape(place['road_address_name'] or place['address_name'])
        distance = html.escape(place['distance'])
        folium.Marker([float(place['y']), float(place['x'])], tooltip=name,
                      popup=folium.Popup(f'{name}<br>{road}<br>{distance}m', max_width=300),
                      icon=folium.Icon(color=colors[keyword])).add_to(m)
    st.caption('파란색: 기준 위치 | 빨간색: 맛집 | 주황색: 카페 | 초록색: 베이커리')
    st_folium(m, height=500, use_container_width=True, returned_objects=[])
    if places:
        st.dataframe([{'분류': p['search_keyword'], '장소명': p['place_name'],
                       '거리(m)': int(p['distance']) if p['distance'] else None,
                       '주소': p['road_address_name'] or p['address_name'],
                       '상세 정보': p['place_url']} for p in places],
                     hide_index=True, column_config={'상세 정보': st.column_config.LinkColumn('상세 정보')})
    else:
        st.info('검색 반경 내에 검색 결과가 없습니다.')
    st.caption('카카오 키워드 검색 결과이며, 평점이나 맛을 기준으로 검증한 추천은 아닙니다. 중복 장소가 포함될 수 있습니다.')
