# Tìm kiếm theo khoảng cách và vùng giới hạn

Elasticsearch hỗ trợ tìm kiếm địa lý qua hai kiểu dữ liệu chính: `geo_point` để lưu tọa độ điểm và `geo_shape` để biểu diễn geometry như điểm, đường hoặc vùng đa giác. Kết hợp các kiểu dữ liệu này với Query DSL, ứng dụng có thể tìm địa điểm gần người dùng, giới hạn kết quả trong viewport bản đồ, tìm điểm thuộc một vùng và sắp xếp theo khoảng cách.

Bài học thuộc chương **Dữ liệu địa lý** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục và tìm kiếm document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Nội dung dưới đây tập trung vào truy vấn khoảng cách và vùng giới hạn, đồng thời kết nối với mapping, sort, pagination và tích hợp ứng dụng.

Sau bài học, bạn có thể:

1. Chọn `geo_point` hoặc `geo_shape` theo yêu cầu nghiệp vụ.
2. Chuẩn hóa tọa độ WGS84 và phân biệt thứ tự latitude/longitude với GeoJSON.
3. Tìm document trong bán kính bằng `geo_distance`.
4. Lọc theo viewport chữ nhật bằng `geo_bounding_box`.
5. Tìm geometry giao nhau/nằm trong vùng bằng `geo_shape` query.
6. Sắp xếp theo khoảng cách, kết hợp relevance và phân trang ổn định.
7. Kiểm tra dữ liệu địa lý không hợp lệ và tối ưu truy vấn.
8. Tích hợp geo mapping/query vào Java hoặc Spring Data Elasticsearch.

> Ví dụ REST API dùng cú pháp Elasticsearch 8.19/9.x. Các tùy chọn có thể thay đổi theo phiên bản; đối chiếu tài liệu của cluster đang chạy.

## 1. Chọn mô hình dữ liệu địa lý

| Field type | Dữ liệu | Truy vấn tiêu biểu |
|---|---|---|
| `geo_point` | Một hoặc nhiều điểm tọa độ | `geo_distance`, `geo_bounding_box`, sort theo khoảng cách |
| `geo_shape` | Point, LineString, Polygon, MultiPolygon và geometry collection được hỗ trợ | `geo_shape` query với quan hệ không gian |

Chọn field type theo câu hỏi nghiệp vụ:

- “Cửa hàng nào cách vị trí người dùng dưới 5 km?” → `geo_point` + `geo_distance`.
- “Địa điểm nào nằm trong khung bản đồ hiện tại?” → `geo_point` + `geo_bounding_box`.
- “Địa điểm nào thuộc ranh giới một quận có hình đa giác?” → dùng `geo_shape` query với Polygon; query này có thể lọc cả field `geo_point` và `geo_shape`.
- “Hai vùng giao nhau hay vùng này nằm hoàn toàn trong vùng kia?” → `geo_shape`.

`geo_point` thường đơn giản và phù hợp cho distance filtering/sorting. Không cần nhân đôi một điểm sang `geo_shape` chỉ để tìm điểm nằm trong Polygon: `geo_shape` query cũng hỗ trợ field `geo_point`. Chỉ lưu thêm `geo_shape` khi document thực sự cần biểu diễn geometry hoặc ứng dụng có use case riêng cho field đó.

### 1.1. Hệ tọa độ và thứ tự longitude/latitude

Elasticsearch dùng hệ tọa độ địa lý WGS84 cho geo fields. Hai thành phần là:

- **Latitude (vĩ độ):** từ -90 đến +90, đo theo hướng Bắc/Nam.
- **Longitude (kinh độ):** từ -180 đến +180, đo theo hướng Đông/Tây.

Một vị trí có thể được biểu diễn theo nhiều cách:

```json
{
  "lat": 10.7769,
  "lon": 106.7009
}
```

```json
[106.7009, 10.7769]
```

```text
"10.7769,106.7009"
```

Điểm dễ nhầm:

- Object Elasticsearch dùng tên rõ ràng `lat` và `lon`.
- Array theo GeoJSON dùng thứ tự **longitude trước, latitude sau**: `[lon, lat]`.
- Chuỗi `"lat,lon"` dùng latitude trước longitude.

Với TP. Hồ Chí Minh, một điểm gần trung tâm có thể được ghi là `{"lat":10.7769,"lon":106.7009}` hoặc GeoJSON `[106.7009,10.7769]`. Nếu đảo thứ tự, vị trí sẽ sai rất xa hoặc bị từ chối do latitude vượt phạm vi.

### 1.2. Khoảng cách trên bề mặt Trái Đất

Kinh độ và vĩ độ là góc trên bề mặt Trái Đất, không phải tọa độ mét trên mặt phẳng. Hai điểm chênh 0,1 độ longitude không tương đương cùng một khoảng cách ở mọi vĩ độ.

Elasticsearch mặc định tính khoảng cách địa lý theo cung lớn trên hình cầu với distance type `arc`. Có thể chọn `plane` trong một số API để tính nhanh hơn cho khu vực nhỏ, nhưng sai số tăng khi khoảng cách lớn hoặc gần vùng cực. Với tìm kiếm vị trí thông thường, ưu tiên mặc định `arc`.

## 2. Khai báo mapping

Tạo index lab có cả hai loại field:

```http
PUT /places_lab
{
  "mappings": {
    "properties": {
      "place_id": {"type": "keyword"},
      "name": {
        "type": "text",
        "fields": {"keyword": {"type": "keyword"}}
      },
      "category": {"type": "keyword"},
      "district": {"type": "keyword"},
      "rating": {"type": "float"},
      "location": {"type": "geo_point"},
      "location_shape": {"type": "geo_shape"}
    }
  }
}
```

Ý nghĩa:

- `location` dùng cho radius search, bounding box và khoảng cách.
- `location_shape` minh họa field `geo_shape` để lưu geometry; query Polygon ở phần sau cũng sẽ chạy trực tiếp trên `location` kiểu `geo_point`.
- `category` và `district` là keyword để lọc chính xác.
- `rating` có thể dùng làm tiêu chí sort hoặc scoring riêng.

Mapping nên được khai báo trước khi index dữ liệu. Nếu field đã được tạo với kiểu khác, không thể đổi trực tiếp sang `geo_point` hoặc `geo_shape`; tạo index mới với mapping đúng rồi reindex.

### 2.1. Kiểm tra mapping

```http
GET /places_lab/_mapping
```

Kiểm tra Elasticsearch trả về hai field đúng kiểu:

```json
{
  "properties": {
    "location": {"type": "geo_point"},
    "location_shape": {"type": "geo_shape"}
  }
}
```

Đây là trích đoạn minh họa. Mapping thực tế còn chứa các field khác của index.

## 3. Index dữ liệu địa điểm

Với `geo_point`, có thể gửi object có `lat`/`lon`. Ví dụ dùng các địa điểm mẫu tại TP. Hồ Chí Minh:

```http
POST /places_lab/_bulk?refresh=true
{"index":{"_id":"p1"}}
{"place_id":"p1","name":"Bưu điện trung tâm","category":"landmark","district":"District 1","rating":4.7,"location":{"lat":10.7798,"lon":106.6990},"location_shape":{"type":"Point","coordinates":[106.6990,10.7798]}}
{"index":{"_id":"p2"}}
{"place_id":"p2","name":"Chợ Bến Thành","category":"market","district":"District 1","rating":4.5,"location":{"lat":10.7725,"lon":106.6980},"location_shape":{"type":"Point","coordinates":[106.6980,10.7725]}}
{"index":{"_id":"p3"}}
{"place_id":"p3","name":"Nhà thờ Đức Bà","category":"landmark","district":"District 1","rating":4.8,"location":{"lat":10.7798,"lon":106.6997},"location_shape":{"type":"Point","coordinates":[106.6997,10.7798]}}
{"index":{"_id":"p4"}}
{"place_id":"p4","name":"Bảo tàng Chứng tích Chiến tranh","category":"museum","district":"District 3","rating":4.6,"location":{"lat":10.7794,"lon":106.6920},"location_shape":{"type":"Point","coordinates":[106.6920,10.7794]}}
{"index":{"_id":"p5"}}
{"place_id":"p5","name":"Công viên Tao Đàn","category":"park","district":"District 1","rating":4.4,"location":{"lat":10.7731,"lon":106.6920},"location_shape":{"type":"Point","coordinates":[106.6920,10.7731]}}
```

`refresh=true` giúp lab tìm thấy dữ liệu ngay sau khi bulk hoàn tất. Trong production, tránh ép refresh sau từng batch nhỏ; dùng refresh policy phù hợp với ingestion throughput.

Lab lưu cùng tọa độ ở cả `location` và `location_shape` để minh họa hai field type. Trong production, chỉ giữ bản `geo_shape` nếu ứng dụng có nhu cầu lưu/truy vấn geometry riêng; tìm điểm trong Polygon vẫn có thể chạy trực tiếp trên `location` kiểu `geo_point`.

Các dạng `geo_point` khác cũng được hỗ trợ:

```json
{"location": [106.7009, 10.7769]}
```

```json
{"location": "10.7769,106.7009"}
```

```json
{"location": {"lat": 10.7769, "lon": 106.7009}}
```

Dùng object có tên field thường dễ đọc và giảm nhầm lẫn trong code. GeoJSON Point phải theo thứ tự coordinates `[longitude, latitude]`.

## 4. Tìm kiếm theo bán kính với geo_distance

Truy vấn `geo_distance` chọn document có giá trị `geo_point` hoặc `geo_shape` nằm trong bán kính quanh điểm gốc. Với ứng dụng tìm địa điểm và sort theo khoảng cách, `geo_point` thường là lựa chọn đơn giản nhất.

Ví dụ tìm địa điểm trong phạm vi 2 km quanh một vị trí gần trung tâm:

```http
GET /places_lab/_search
{
  "query": {
    "geo_distance": {
      "distance": "2km",
      "location": {
        "lat": 10.7769,
        "lon": 106.7009
      }
    }
  }
}
```

Tham số thường dùng:

| Tham số | Ý nghĩa |
|---|---|
| `distance` | Bán kính, ví dụ `500m`, `2km`, `3mi` |
| `location` | Điểm gốc dùng để tính khoảng cách |
| `distance_type` | `arc` hoặc `plane`; mặc định là `arc` |
| `validation_method` | Cách xử lý tọa độ không hợp lệ |
| `ignore_unmapped` | Bỏ qua index không có field được truy vấn khi tìm nhiều index |

Khoảng cách hỗ trợ các đơn vị metric/imperial như mm, cm, m, km, in, ft, yd, mi và nmi. Nên ghi đơn vị rõ trong chuỗi distance để tránh hiểu nhầm.

### 4.1. Kết hợp bán kính với điều kiện nghiệp vụ

Có thể đặt geo filter cùng các filter khác trong bool query:

```http
GET /places_lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "geo_distance": {
            "distance": "3km",
            "location": {"lat": 10.7769, "lon": 106.7009}
          }
        },
        {"term": {"category": "landmark"}},
        {"range": {"rating": {"gte": 4.5}}}
      ]
    }
  }
}
```

Kết quả phải đồng thời nằm trong bán kính 3 km, có category là landmark và rating từ 4.5 trở lên. Đặt điều kiện địa lý trong `bool.filter` khi chỉ cần lọc kết quả. Filter context không cộng điểm relevance, giúp score của query text hoặc các scoring clauses khác quyết định thứ tự.

### 4.2. Nhiều tọa độ trên một document

`geo_point` có thể chứa nhiều vị trí. Với `geo_distance`, document khớp nếu một trong các điểm của nó thỏa bán kính. Một chuỗi cửa hàng có thể lưu danh sách vị trí, nhưng nếu mỗi chi nhánh có ID, giờ hoạt động hoặc thuộc tính riêng, mô hình mỗi chi nhánh thành một document thường dễ truy vấn và cập nhật hơn.

## 5. Tìm trong vùng chữ nhật với geo_bounding_box

`geo_bounding_box` tìm document có `geo_point` hoặc `geo_shape` giao với hình chữ nhật được xác định bởi hai góc đối diện:

- `top_left`: góc phía trên bên trái.
- `bottom_right`: góc phía dưới bên phải.

Ví dụ giới hạn một khu vực trên bản đồ:

```http
GET /places_lab/_search
{
  "query": {
    "geo_bounding_box": {
      "location": {
        "top_left": {"lat": 10.7900, "lon": 106.6850},
        "bottom_right": {"lat": 10.7650, "lon": 106.7150}
      }
    }
  }
}
```

Đây là lựa chọn phù hợp cho viewport của bản đồ: frontend gửi góc trên trái và dưới phải của vùng đang hiển thị, backend trả các điểm nằm trong vùng.

### 5.1. Dùng bounding box cùng filter

```http
GET /places_lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "geo_bounding_box": {
            "location": {
              "top_left": [106.7150, 10.7900],
              "bottom_right": [106.6850, 10.7650]
            }
          }
        },
        {"term": {"district": "District 1"}}
      ]
    }
  }
}
```

Trong dạng array, thứ tự là `[longitude, latitude]`. Cẩn thận khi dùng tọa độ lấy từ thư viện bản đồ vì nhiều API trả GeoJSON order, còn object Elasticsearch dùng key `lat`/`lon`.

### 5.2. Bounding box và đường đổi ngày quốc tế

Bounding box có thể cắt qua kinh tuyến 180 độ. Khi đó longitude của góc trái/phải có thể khiến box đi qua đường đổi ngày quốc tế. Với bản đồ toàn cầu, không tự giả định longitude bên trái luôn có giá trị số nhỏ hơn bên phải; kiểm thử các viewport đi qua antimeridian và kiểm tra kết quả với phiên bản Elasticsearch đang dùng.

Bounding box là vùng chữ nhật theo tọa độ địa lý, không phải đa giác tùy ý. Nếu ranh giới là đường bờ biển, ranh giới hành chính hoặc vùng cấm có hình dạng phức tạp, dùng `geo_shape`.

## 6. Tìm trong vùng đa giác với geo_shape

Một vùng địa lý phức tạp có thể biểu diễn bằng GeoJSON Polygon. `geo_shape` query hỗ trợ cả field `geo_shape` lẫn `geo_point`, vì vậy có thể tìm trực tiếp các địa điểm đã index bằng `location` kiểu `geo_point`:

```http
GET /places_lab/_search
{
  "query": {
    "geo_shape": {
      "location": {
        "shape": {
          "type": "Polygon",
          "coordinates": [
            [
              [106.6850, 10.7900],
              [106.7150, 10.7900],
              [106.7150, 10.7650],
              [106.6850, 10.7650],
              [106.6850, 10.7900]
            ]
          ]
        },
        "relation": "intersects"
      }
    }
  }
}
```

Polygon có một vòng ngoài. Mỗi coordinate có thứ tự `[longitude, latitude]`. Điểm đầu và cuối của linear ring phải trùng nhau để đóng polygon.

Vì `location` của từng địa điểm là một `geo_point`, quan hệ `intersects` sẽ khớp các điểm giao với vùng polygon. Với dữ liệu điểm, đây là cách thực tế để tìm những địa điểm nằm trong hoặc trên đường biên vùng truy vấn.

### 6.1. Quan hệ không gian

`geo_shape` query hỗ trợ các quan hệ không gian tùy loại geometry và phiên bản:

| Relation | Ý nghĩa khái quát |
|---|---|
| `intersects` | Geometry được index giao với geometry truy vấn |
| `within` | Geometry được index nằm hoàn toàn trong geometry truy vấn |
| `contains` | Geometry được index chứa geometry truy vấn |
| `disjoint` | Hai geometry không giao nhau |

Mặc định thường là `intersects`. Chọn quan hệ theo cách dữ liệu được index và ý nghĩa nghiệp vụ. Với hai Polygon, `within` và `contains` có ý nghĩa khác nhau; không đảo hai quan hệ này.

Các spatial relation được đánh giá trên biểu diễn không gian hai chiều của longitude/latitude, không phải phép đo khoảng cách cung lớn trên ellipsoid. Với vùng rất rộng hoặc vĩ độ cao, kiểm tra kết quả thực tế; dùng `geo_distance` khi yêu cầu là khoảng cách địa lý trên bề mặt Trái Đất. Relation `within` cũng không hỗ trợ line geometries.

### 6.2. Polygon có lỗ và MultiPolygon

Một Polygon có thể có vòng ngoài và các vòng trong biểu diễn lỗ:

```json
{
  "type": "Polygon",
  "coordinates": [
    [
      [106.68, 10.79],
      [106.72, 10.79],
      [106.72, 10.76],
      [106.68, 10.76],
      [106.68, 10.79]
    ],
    [
      [106.695, 10.785],
      [106.705, 10.785],
      [106.705, 10.775],
      [106.695, 10.775],
      [106.695, 10.785]
    ]
  ]
}
```

Vòng đầu là exterior ring; các vòng sau là interior rings (holes). GeoJSON khuyến nghị quy tắc right-hand: vòng ngoài theo chiều ngược kim đồng hồ, vòng trong theo chiều kim đồng hồ. Kiểm tra orientation và cấu hình mapping khi nhập dữ liệu từ GIS có quy ước khác.

`MultiPolygon` dùng khi một vùng gồm nhiều polygon rời nhau, ví dụ một quận/huyện có các đảo hoặc một khu bảo tồn gồm nhiều mảnh. Nếu vùng đến từ nguồn GIS, xác minh CRS, thứ tự tọa độ, ring closure và orientation trước khi index.

### 6.3. Dữ liệu vùng và dữ liệu điểm

Có hai mô hình thường gặp:

1. **Index địa điểm dưới dạng Point, query bằng Polygon:** phù hợp khi cần tìm các điểm nằm trong vùng người dùng vẽ hoặc viewport có đường biên.
2. **Index vùng dưới dạng Polygon, query bằng Point/Polygon:** phù hợp khi cần xác định vùng hành chính nào chứa một vị trí hoặc tìm vùng giao nhau.

`geo_shape` query có thể chạy trên cả field `geo_shape` và `geo_point`. Dùng `geo_point` cho dữ liệu điểm; dùng `geo_shape` khi document cần lưu geometry phức tạp như đường hoặc vùng đa giác. Với point-in-polygon, query Polygon trên field `geo_point` là đủ, không cần tạo field Point trùng lặp.

## 7. Sắp xếp kết quả theo khoảng cách

Lọc theo bán kính chỉ quyết định document nào được giữ. Để đưa địa điểm gần nhất lên trước, dùng `_geo_distance` trong phần `sort`:

```http
GET /places_lab/_search
{
  "query": {
    "geo_distance": {
      "distance": "5km",
      "location": {"lat": 10.7769, "lon": 106.7009}
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {"lat": 10.7769, "lon": 106.7009},
        "order": "asc",
        "unit": "km",
        "distance_type": "arc"
      }
    }
  ]
}
```

Tham số thường dùng:

- `order`: `asc` để gần trước, `desc` để xa trước.
- `unit`: đơn vị distance trong sort response, ví dụ `km` hoặc `m`.
- `distance_type`: `arc` hoặc `plane`.
- `mode`: chọn cách gộp nhiều điểm trên một document; hỗ trợ `min`, `max`, `avg`, `median`.
- `ignore_unmapped`: xử lý index không có geo field trong truy vấn đa index.

Khi một document có nhiều geo points, hãy chọn `mode` theo nghiệp vụ. Mặc định, sort tăng dần dùng khoảng cách nhỏ nhất (`min`), sort giảm dần dùng khoảng cách lớn nhất (`max`). Với tìm kiếm chi nhánh gần nhất, `min` thường phù hợp. Đừng mặc định rằng distance sort tự hiểu điểm nào là chi nhánh chính.

### 7.1. Distance sort không phải relevance score

`_geo_distance` là sort key. Nó không tự biến khoảng cách thành `_score`. Nếu sort chỉ theo khoảng cách, kết quả được sắp theo khoảng cách; điểm relevance của query không phải tiêu chí ưu tiên chính. Dùng field `geo_point` cho distance sort; `geo_shape` field không hỗ trợ sort theo geometry.

Có thể kết hợp score và khoảng cách:

```http
GET /places_lab/_search
{
  "query": {
    "bool": {
      "must": [{"match": {"name": "bảo tàng"}}],
      "filter": [
        {
          "geo_distance": {
            "distance": "10km",
            "location": {"lat": 10.7769, "lon": 106.7009}
          }
        }
      ]
    }
  },
  "sort": [
    {"_score": "desc"},
    {
      "_geo_distance": {
        "location": {"lat": 10.7769, "lon": 106.7009},
        "order": "asc",
        "unit": "km"
      }
    }
  ]
}
```

Ở đây relevance score được ưu tiên; khoảng cách dùng để phân xử giữa những kết quả có score bằng nhau. Nếu muốn cân bằng relevance và proximity thành một điểm tổng hợp, hãy thiết kế scoring có chủ đích.

### 7.2. Boost relevance theo khoảng cách bằng distance_feature

Nếu muốn địa điểm gần vị trí người dùng được boost nhưng vẫn giữ các tín hiệu relevance khác, có thể dùng `distance_feature` cho field `geo_point`:

```http
GET /places_lab/_search
{
  "query": {
    "bool": {
      "must": [{"match": {"name": "bảo tàng"}}],
      "should": [
        {
          "distance_feature": {
            "field": "location",
            "origin": {"lat": 10.7769, "lon": 106.7009},
            "pivot": "2km",
            "boost": 1.5
          }
        }
      ],
      "filter": [
        {
          "geo_distance": {
            "distance": "20km",
            "location": {"lat": 10.7769, "lon": 106.7009}
          }
        }
      ]
    }
  }
}
```

`pivot` là khoảng cách mà tại đó đóng góp boost giảm theo công thức của distance feature. Điều kiện filter giới hạn phạm vi tối đa, còn distance feature ảnh hưởng score. Đánh giá ranking trên bộ truy vấn thực tế; địa điểm gần nhưng không liên quan không nên tự động vượt kết quả phù hợp hơn nếu nghiệp vụ đặt relevance lên trước.
## 8. Phân trang kết quả địa lý

Có thể dùng `from` và `size` cho trang đầu và các trang nông:

```http
GET /places_lab/_search
{
  "from": 0,
  "size": 10,
  "query": {
    "geo_distance": {
      "distance": "10km",
      "location": {"lat": 10.7769, "lon": 106.7009}
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {"lat": 10.7769, "lon": 106.7009},
        "order": "asc",
        "unit": "km"
      }
    },
    {"place_id": "asc"}
  ]
}
```

Với kết quả sâu, `from`/`size` làm Elasticsearch phải giữ nhiều kết quả trung gian và bị giới hạn bởi `index.max_result_window` (mặc định thường là 10.000). Dùng `search_after` cho deep pagination.

### 8.1. search_after với geo sort

Giữ nguyên sort fields và truyền mảng `sort` của hit cuối trang trước vào `search_after`:

```http
GET /places_lab/_search
{
  "size": 10,
  "query": {
    "geo_distance": {
      "distance": "10km",
      "location": {"lat": 10.7769, "lon": 106.7009}
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {"lat": 10.7769, "lon": 106.7009},
        "order": "asc",
        "unit": "km"
      }
    },
    {"place_id": "asc"}
  ],
  "search_after": [1.274, "p3", 4294967298]
}
```

Giá trị `search_after` trên chỉ minh họa. Trong ứng dụng, lấy chính xác `sort` array từ hit cuối cùng của trang trước; không tự tính lại khoảng cách. Field tie-breaker như `place_id` cần có giá trị duy nhất, ổn định và sortable để tránh hai document có cùng khoảng cách làm phân trang lặp hoặc bỏ sót.

### 8.2. Giữ snapshot bằng Point in Time

Nếu dữ liệu có thể thay đổi trong lúc người dùng chuyển trang, thứ tự khoảng cách và tập kết quả có thể thay đổi. Dùng Point in Time (PIT) cùng `search_after` khi cần duyệt nhất quán trên một snapshot:

```http
POST /places_lab/_pit?keep_alive=1m
```

Sau đó gửi `pit.id` trong search body, giữ cùng sort và dùng sort values của hit cuối:

```http
GET /_search
{
  "size": 10,
  "pit": {
    "id": "PIT_ID_FROM_RESPONSE",
    "keep_alive": "1m"
  },
  "query": {
    "geo_distance": {
      "distance": "10km",
      "location": {"lat": 10.7769, "lon": 106.7009}
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {"lat": 10.7769, "lon": 106.7009},
        "order": "asc",
        "unit": "km"
      }
    },
    {"place_id": "asc"}
  ],
  "search_after": [1.274, "p3"]
}
```

`PIT_ID_FROM_RESPONSE` và sort values là placeholder minh họa; thay bằng giá trị Elasticsearch trả về. Khi dùng PIT, Elasticsearch tự thêm `_shard_doc` làm tie-breaker cuối, vì vậy `search_after` phải chứa toàn bộ sort values của hit cuối, bao gồm giá trị `_shard_doc` này. Gia hạn `keep_alive` phù hợp trong mỗi lần truy vấn và đóng PIT khi hoàn tất:

```http
DELETE /_pit
{
  "id": "PIT_ID_FROM_RESPONSE"
}
```

PIT tiêu thụ tài nguyên và cần được đóng khi không còn dùng. Không mở PIT mới cho mỗi trang nếu mục tiêu là giữ cùng một snapshot.

## 9. Kết hợp geo query với text search và aggregation

Một search thực tế thường kết hợp vị trí với category, trạng thái, từ khóa và rating:

```http
GET /places_lab/_search
{
  "query": {
    "bool": {
      "must": [
        {"match": {"name": "bảo tàng lịch sử"}}
      ],
      "filter": [
        {
          "geo_distance": {
            "distance": "8km",
            "location": {"lat": 10.7769, "lon": 106.7009}
          }
        },
        {"terms": {"category": ["museum", "landmark"]}},
        {"range": {"rating": {"gte": 4.0}}}
      ]
    }
  },
  "sort": [
    {"_score": "desc"},
    {
      "_geo_distance": {
        "location": {"lat": 10.7769, "lon": 106.7009},
        "order": "asc",
        "unit": "km"
      }
    }
  ]
}
```

`must` đóng góp relevance score từ text. Các điều kiện địa lý, category và rating trong `filter` chỉ giới hạn tập kết quả, không làm thay đổi score. Sort ưu tiên relevance rồi dùng khoảng cách làm tiêu chí tiếp theo.

### 9.1. Aggregation theo khoảng cách

`geo_distance` aggregation chia các điểm thành bucket theo khoảng cách tới một origin. Ví dụ đếm số địa điểm trong các vành đai:

```http
GET /places_lab/_search
{
  "size": 0,
  "aggs": {
    "distance_bands": {
      "geo_distance": {
        "field": "location",
        "origin": {"lat": 10.7769, "lon": 106.7009},
        "unit": "km",
        "ranges": [
          {"to": 1},
          {"from": 1, "to": 3},
          {"from": 3, "to": 5},
          {"from": 5}
        ]
      }
    }
  }
}
```

Aggregation hữu ích cho dashboard “bao nhiêu địa điểm trong 1 km, 1–3 km, 3–5 km”. Bucket range là các khoảng theo khoảng cách từ origin, không phải vùng hành chính. Nếu cần đếm theo ranh giới địa lý, dùng geo shape/terms theo district hoặc mô hình vùng đã được chuẩn hóa.

## 10. Kiểm tra và xử lý tọa độ không hợp lệ

Các lỗi phổ biến:

- Latitude vượt [-90, 90].
- Longitude vượt [-180, 180].
- Đảo thứ tự longitude/latitude.
- GeoJSON polygon không đóng vòng.
- Polygon có ring orientation không như mong đợi.
- Dữ liệu GIS dùng CRS khác WGS84 nhưng bị hiểu như longitude/latitude.
- Giá trị null, chuỗi rỗng hoặc tọa độ thiếu một thành phần.

Mặc định Elasticsearch xác thực geo data. Có thể cấu hình validation ở mapping/query nhưng không nên bỏ qua dữ liệu sai một cách vô điều kiện.

### 10.1. Validation method

Một số geo queries có tham số `validation_method`:

| Giá trị | Hành vi khái quát |
|---|---|
| `STRICT` | Từ chối tọa độ không hợp lệ |
| `COERCE` | Điều chỉnh một số giá trị tọa độ về phạm vi hợp lệ theo quy tắc Elasticsearch |
| `IGNORE_MALFORMED` | Chấp nhận geo point có latitude/longitude ngoài phạm vi; không tự sửa tọa độ |

Ví dụ:

```http
GET /places_lab/_search
{
  "query": {
    "geo_distance": {
      "distance": "2km",
      "validation_method": "STRICT",
      "location": {"lat": 10.7769, "lon": 106.7009}
    }
  }
}
```

`STRICT` phù hợp để phát hiện lỗi sớm. `COERCE` không thể thay thế quy trình làm sạch dữ liệu nguồn; nếu tọa độ bị đảo, việc ép về phạm vi hợp lệ có thể tạo vị trí sai mà khó phát hiện.

### 10.2. Làm sạch dữ liệu trước khi index

Tại tầng ingest, nên:

1. Xác nhận CRS nguồn là WGS84 hoặc chuyển đổi sang WGS84.
2. Xác thực latitude/longitude theo đúng phạm vi.
3. Chuẩn hóa một schema duy nhất cho tọa độ.
4. Chuyển GeoJSON về `[lon, lat]`.
5. Kiểm tra Polygon ring closure, orientation và self-intersection.
6. Ghi document lỗi vào dead-letter flow để xử lý, thay vì âm thầm bỏ tọa độ quan trọng.
7. Giữ raw source hoặc nguồn dữ liệu để có thể tái xử lý khi phát hiện sai CRS.

## 11. Hiệu năng và thiết kế chỉ mục địa lý

### 11.1. Chọn đúng field type

- Dùng `geo_point` cho điểm cửa hàng, thiết bị, người dùng, phương tiện và địa điểm.
- Dùng `geo_shape` cho vùng phủ sóng, ranh giới hành chính, khu vực giao hàng, vùng cấm và đường đi.
- Nếu chỉ cần lọc trong viewport chữ nhật, `geo_bounding_box` thường đơn giản hơn polygon query.
- Nếu chỉ cần bán kính, dùng `geo_distance` thay vì tạo polygon gần đúng quanh tâm.
- Chỉ lưu đồng thời geo_point và geo_shape Point khi có hai use case thực sự cần.

### 11.2. Đơn giản hóa geometry

Một polygon có hàng trăm nghìn đỉnh làm tăng chi phí index, lưu trữ và truy vấn. Với dữ liệu bản đồ, cân nhắc simplify geometry theo mức zoom và độ chính xác nghiệp vụ. Không simplify đến mức làm thay đổi ranh giới pháp lý hoặc khiến một địa điểm bị chuyển sang phía sai của vùng.

### 11.3. Tránh truy vấn quá rộng

Geo query trên hàng triệu document vẫn cần xét phạm vi shard và chi phí query. Nên:

- Thêm filter category/status/tenant nếu nghiệp vụ cho phép.
- Giới hạn page size và chỉ trả source fields cần thiết.
- Dùng bounding box của viewport trước khi tải chi tiết.
- Dùng radius hợp lý thay vì truy vấn toàn cầu khi chỉ cần địa điểm gần người dùng.
- Giới hạn số polygon/đỉnh và validate geometry đầu vào.
- Đo query latency, CPU, heap, shard fan-out và response size.

### 11.4. Profile để tìm bottleneck

```http
GET /places_lab/_search
{
  "profile": true,
  "query": {
    "bool": {
      "filter": [
        {
          "geo_distance": {
            "distance": "5km",
            "location": {"lat": 10.7769, "lon": 106.7009}
          }
        },
        {"term": {"category": "landmark"}}
      ]
    }
  }
}
```

Profile cung cấp breakdown query ở từng shard và có overhead đáng kể. Chỉ bật khi điều tra hoặc benchmark có kiểm soát, không dùng mặc định trên mọi request production.

## 12. Tích hợp Java và Spring Data Elasticsearch

### 12.1. Mô hình Java

Một document địa điểm có thể dùng DTO/record:

```java
public record PlaceDocument(
    String placeId,
    String name,
    String category,
    String district,
    double rating,
    GeoPoint location
) {}
```

`GeoPoint` của Spring Data Elasticsearch biểu diễn latitude/longitude. Khi serializer ghi ra array hoặc GeoJSON, xác nhận JSON thực tế theo thứ tự longitude/latitude của GeoJSON.

### 12.2. Spring Data Elasticsearch mapping

Ví dụ entity với annotation:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.core.geo.GeoPoint;

@Document(indexName = "places_lab")
public class PlaceEntity {
    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String placeId;

    @Field(type = FieldType.Text)
    private String name;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.GeoPoint)
    private GeoPoint location;
}
```

Package/type và cách khởi tạo `GeoPoint` phụ thuộc Spring Data Elasticsearch release train. Kiểm tra generated mapping bằng `GET /places_lab/_mapping`; annotation Java không thay thế việc xác minh mapping server.

### 12.3. Query DSL trong ứng dụng

REST query tương ứng để tìm địa điểm trong 3 km:

```json
{
  "query": {
    "geo_distance": {
      "distance": "3km",
      "location": {
        "lat": 10.7769,
        "lon": 106.7009
      }
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km"
      }
    }
  ]
}
```

Trong Spring Data Elasticsearch, có thể dùng `NativeQuery` với Java API Client builder của release train đang dùng hoặc gửi Query DSL qua client REST tương ứng. Chữ ký builder cho geo distance/geo shape thay đổi theo phiên bản thư viện; hãy kiểm tra request JSON cuối cùng và integration test với đúng server version. Đừng chỉ kiểm tra DTO Java: mapping thực tế trên cluster mới quyết định cách Elasticsearch hiểu field.

## 13. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| Không có kết quả gần vị trí dù tọa độ đúng | Đảo lat/lon hoặc dùng sai đơn vị | Kiểm tra source, mapping và distance unit |
| Latitude/longitude bị reject | Tọa độ ngoài phạm vi | Xác thực WGS84 và nguồn CRS |
| GeoJSON point nằm sai vị trí | Coordinates dùng [lat, lon] | Đổi thành [lon, lat] |
| Geo shape query không khớp địa điểm | Field không được map, tọa độ sai thứ tự hoặc geometry query không hợp lệ | Kiểm tra mapping và GeoJSON; `geo_shape` query hỗ trợ cả `geo_point` lẫn `geo_shape` |
| Polygon không được index | Ring không đóng, geometry invalid hoặc CRS sai | Kiểm tra ring closure, orientation, validity và CRS |
| Kết quả bounding box khác viewport | Gửi nhầm top_left/bottom_right hoặc nhầm thứ tự array | Dùng object lat/lon hoặc array lon/lat có kiểm tra |
| Khoảng cách sort không ổn định khi phân trang | Nhiều hit có cùng distance hoặc dữ liệu thay đổi | Thêm unique tie-breaker, dùng PIT với search_after |
| Địa điểm gần nhưng xếp hạng thấp | Query sort theo score hoặc distance không được đưa vào scoring | Chọn sort ưu tiên hoặc dùng distance_feature |
| Query chậm với polygon lớn | Geometry quá nhiều đỉnh hoặc query vùng quá rộng | Simplify theo độ chính xác, giới hạn vùng và profile |
| Nhiều chi nhánh trên một document cho khoảng cách khó hiểu | Geo point là multi-valued | Chọn mode min/max hoặc tách mỗi chi nhánh thành document |
| Dữ liệu từ GIS bị lệch | CRS nguồn không phải WGS84 | Chuyển đổi CRS trước khi index |

### 13.1. Bộ lệnh kiểm tra

```http
GET /places_lab/_mapping

GET /places_lab/_search
{
  "query": {
    "geo_distance": {
      "distance": "2km",
      "location": {"lat": 10.7769, "lon": 106.7009}
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {"lat": 10.7769, "lon": 106.7009},
        "order": "asc",
        "unit": "km"
      }
    }
  ]
}
```

Nếu query không khớp dữ liệu mong muốn, kiểm tra mapping thực tế, raw source, tọa độ, index/alias, filter còn lại và khoảng cách được tính từ đúng origin.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Khi nào dùng `geo_point`?  
*Đáp án:* Khi lưu vị trí điểm và cần tìm theo bán kính, bounding box hoặc sort theo khoảng cách.

**Câu 2.** Khi nào dùng `geo_shape`?  
*Đáp án:* Khi lưu và truy vấn geometry như Point, LineString, Polygon hoặc MultiPolygon với quan hệ không gian.

**Câu 3.** GeoJSON Point dùng thứ tự tọa độ nào?  
*Đáp án:* `[longitude, latitude]`.

**Câu 4.** Object `geo_point` dùng key nào?  
*Đáp án:* `lat` và `lon`.

**Câu 5.** Query nào tìm điểm trong bán kính?  
*Đáp án:* `geo_distance`.

**Câu 6.** Query nào lọc điểm trong hình chữ nhật?  
*Đáp án:* `geo_bounding_box`.

**Câu 7.** Query nào tìm địa điểm theo ranh giới polygon tùy ý?  
*Đáp án:* Dùng field `geo_shape` và `geo_shape` query; với document point, query polygon bằng relation phù hợp như `intersects`.

**Câu 8.** `_geo_distance` có tự thay đổi relevance score không?  
*Đáp án:* Không. Đây là sort key; dùng `distance_feature` hoặc scoring query nếu muốn boost theo độ gần.

**Câu 9.** Vì sao nên thêm tie-breaker khi dùng search_after?  
*Đáp án:* Để tạo thứ tự ổn định khi nhiều kết quả có cùng khoảng cách.

**Câu 10.** PIT giúp gì khi phân trang?  
*Đáp án:* Giữ snapshot nhất quán trong lúc dữ liệu index thay đổi.

**Câu 11.** `plane` và `arc` khác nhau thế nào?  
*Đáp án:* `arc` tính theo cung lớn trên hình cầu và phù hợp mặc định; `plane` là phép gần đúng nhanh hơn cho phạm vi nhỏ.

**Câu 12.** `geo_shape` query có dùng được với field `geo_point` không?  
*Đáp án:* Có. Query hỗ trợ cả `geo_point` và `geo_shape`; có thể dùng Polygon query để tìm các điểm trong vùng mà không cần nhân đôi field.

**Câu 13.** Vì sao phải xác minh CRS trước khi index?  
*Đáp án:* Elasticsearch diễn giải geo coordinates theo hệ tọa độ địa lý; CRS khác WGS84 có thể khiến vị trí bị lệch.

**Câu 14.** Một document có nhiều geo points sẽ được xử lý thế nào trong distance query?  
*Đáp án:* Document khớp nếu một điểm thỏa điều kiện; distance sort cần chọn mode để gộp nhiều khoảng cách.

## 15. Tài liệu tham khảo chính thức

1. [Geo-point field type — cách lưu và truy vấn điểm](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-point).
2. [Geo-shape field type — Point, Polygon và geometry](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-shape).
3. [Geo-distance query — tìm trong bán kính](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-distance-query).
4. [Geo-bounding-box query — lọc theo viewport chữ nhật](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-bounding-box-query).
5. [Geo-shape query — spatial relations](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-shape-query).
6. [Sort search results — geo distance sorting](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/sort-search-results).
7. [Distance feature query — boost theo khoảng cách](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-distance-feature-query).
8. [Geo-distance aggregation — bucket theo khoảng cách](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-geodistance-aggregation).
9. [Paginate search results — search_after và PIT](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results).
10. [Spring Data Elasticsearch Reference](https://docs.spring.io/spring-data/elasticsearch/reference/).

Đối chiếu tài liệu theo đúng phiên bản Elasticsearch và Spring Data Elasticsearch đang sử dụng, nhất là các tùy chọn geometry, validation và builder API.

## 16. Dọn dữ liệu lab

Chỉ chạy lệnh xóa sau khi hoàn thành thực hành trên index lab riêng và không còn cần dữ liệu:

```http
DELETE /places_lab
```

Lệnh này xóa index và toàn bộ document bên trong. Không chạy trên production hoặc index dùng chung.
