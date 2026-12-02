# Biểu diễn tọa độ, GeoJSON và thứ tự kinh độ-vĩ độ

## 1. Vì sao thứ tự tọa độ quan trọng?

Elasticsearch có thể lập chỉ mục vị trí địa lý để tìm địa điểm gần một tọa độ, lọc document nằm trong một vùng, tìm các đối tượng giao nhau hoặc tổng hợp dữ liệu theo ô bản đồ. Những thao tác này chỉ chính xác khi dữ liệu tọa độ được biểu diễn đúng.

Một lỗi phổ biến là đảo **kinh độ (longitude)** và **vĩ độ (latitude)**. Hai giá trị đều là số thập phân nên document đôi khi vẫn được index, nhưng vị trí có thể bị chuyển đến một nơi hoàn toàn khác.

Ví dụ, tọa độ trung tâm Hà Nội thường được biểu diễn gần:

- Kinh độ: 105.8342.
- Vĩ độ: 21.0278.

Trong GeoJSON, thứ tự tọa độ là:

```json
{
  "type": "Point",
  "coordinates": [105.8342, 21.0278]
}
```

Giá trị đầu tiên là longitude, giá trị thứ hai là latitude. Nếu đảo thành [21.0278, 105.8342], điểm không còn nằm ở Hà Nội và latitude còn vượt phạm vi hợp lệ.

Elasticsearch hỗ trợ nhiều cách biểu diễn geo_point. Một số định dạng dùng thứ tự longitude-latitude, trong khi chuỗi dạng lat,lon và object có khóa lat/lon thể hiện thứ tự theo tên trường. Vì vậy, không thể nhìn một cặp số rồi đoán thứ tự.

Bài học này tập trung vào quy tắc tọa độ, GeoJSON, mapping geo_point/geo_shape và cách chuẩn hóa dữ liệu trước khi index.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt longitude và latitude, hiểu phạm vi hợp lệ của từng giá trị.
2. Giải thích hệ tọa độ địa lý WGS84 và mã CRS EPSG:4326.
3. Nêu đúng thứ tự tọa độ của GeoJSON theo RFC 7946.
4. Phân biệt thứ tự của GeoJSON array, geo_point string và geo_point object.
5. Chọn giữa geo_point và geo_shape.
6. Đọc và tạo GeoJSON Point, LineString, Polygon và geometry nhiều phần.
7. Hiểu cấu trúc ring, tọa độ 3 chiều và các lỗi thường gặp.
8. Index dữ liệu địa lý bằng REST API.
9. Kiểm tra dữ liệu và truy vấn theo khoảng cách hoặc hình học.
10. Chuẩn hóa tọa độ ở tầng Java/Spring trước khi gửi Elasticsearch.

## 2. Longitude và latitude

Trái Đất được mô tả bằng hệ tọa độ địa lý với hai thành phần cơ bản:

- **Longitude (kinh độ):** vị trí theo hướng đông/tây so với kinh tuyến gốc.
- **Latitude (vĩ độ):** vị trí theo hướng bắc/nam so với xích đạo.

```mermaid
flowchart TB
    E["Tọa độ địa lý"] --> L["Longitude: kinh độ"]
    E --> A["Latitude: vĩ độ"]
    L --> L1["Đông: giá trị dương"]
    L --> L2["Tây: giá trị âm"]
    A --> A1["Bắc: giá trị dương"]
    A --> A2["Nam: giá trị âm"]
```

### 2.1. Kinh độ

Longitude đo góc theo hướng đông hoặc tây:

- Kinh tuyến gốc Greenwich có longitude 0.
- Phía đông có giá trị dương, tối đa 180.
- Phía tây có giá trị âm, tối thiểu -180.

Phạm vi longitude:

\[
-180 \le longitude \le 180
\]

Ví dụ Hà Nội có longitude khoảng 105.8, Thành phố Hồ Chí Minh khoảng 106.7 và New York khoảng -74.0.

### 2.2. Vĩ độ

Latitude đo góc so với xích đạo:

- Xích đạo có latitude 0.
- Bắc bán cầu có giá trị dương, tối đa 90.
- Nam bán cầu có giá trị âm, tối thiểu -90.

Phạm vi latitude:

\[
-90 \le latitude \le 90
\]

Ví dụ Hà Nội có latitude khoảng 21.0, Thành phố Hồ Chí Minh khoảng 10.8 và Sydney khoảng -33.9.

### 2.3. Kiểm tra phạm vi

Nếu một hệ thống nhận dữ liệu ở Việt Nam mà giá trị được đưa vào latitude là 105.8, dữ liệu đã sai vì latitude không thể vượt 90.

Kiểm tra phạm vi cơ bản:

```text
-90 <= latitude <= 90
-180 <= longitude <= 180
```

Kiểm tra này chưa đủ để xác nhận đúng địa điểm. Một cặp số có thể nằm trong phạm vi nhưng vẫn không phải vị trí mà người dùng định gửi. Cần kết hợp schema đầu vào, nguồn dữ liệu và kiểm tra nghiệp vụ.

## 3. WGS84, EPSG:4326 và CRS nguồn

Tọa độ địa lý thường được lưu dưới dạng độ thập phân (decimal degrees) trong hệ tham chiếu WGS84.

**WGS84** là hệ quy chiếu địa lý được dùng rộng rãi trong GPS và nhiều dịch vụ bản đồ. **EPSG:4326** là mã định danh hệ tọa độ tham chiếu WGS 84.

Elasticsearch geo fields làm việc với tọa độ địa lý theo longitude và latitude. Khi ingest dữ liệu từ GIS hoặc API bản đồ, cần biết hệ tọa độ gốc.

### 3.1. Không phải mọi cặp X/Y đều là longitude/latitude

Một số hệ GIS sử dụng tọa độ phẳng theo mét, ví dụ Web Mercator (EPSG:3857). Hai giá trị X/Y trong hệ đó không phải độ kinh/vĩ tuyến.

Ví dụ:

```json
{
  "x": 11800000,
  "y": 2400000
}
```

Không gửi trực tiếp hai số này vào geo_point như longitude và latitude. Cần chuyển đổi từ CRS nguồn sang WGS84 trước khi index.

### 3.2. Trục tọa độ trong tiêu chuẩn và API

Một nguồn gây nhầm lẫn là một số tài liệu CRS mô tả trục EPSG:4326 theo thứ tự latitude rồi longitude, trong khi GeoJSON theo RFC 7946 xác định vị trí theo longitude rồi latitude.

Không suy ra thứ tự từ tên EPSG hoặc chữ X/Y của một thư viện. Hãy đọc hợp đồng của API đang dùng và chuẩn hóa về quy ước nội bộ rõ ràng.

Trong bài này, quy ước chuẩn hóa nội bộ là:

```text
longitude = kinh độ
latitude  = vĩ độ
```

Với GeoJSON và mảng tọa độ của Elasticsearch, dùng [longitude, latitude].

## 4. Quy tắc cốt lõi của GeoJSON

GeoJSON là định dạng JSON để biểu diễn đối tượng địa lý. RFC 7946 quy định tọa độ trong hệ WGS84 và thứ tự vị trí là **longitude trước, latitude sau**.

Một GeoJSON Point:

```json
{
  "type": "Point",
  "coordinates": [105.8342, 21.0278]
}
```

Cấu trúc:

- type: loại geometry.
- coordinates: tọa độ theo thứ tự longitude, latitude.
- Phần tử thứ nhất: longitude.
- Phần tử thứ hai: latitude.
- Phần tử thứ ba, nếu có: altitude/height.

### 4.1. Vị trí 2 chiều

Một vị trí 2D có dạng [longitude, latitude].

Ví dụ:

```json
[106.7009, 10.7769]
```

Đây là một điểm gần trung tâm Thành phố Hồ Chí Minh. Giá trị đầu là longitude, không phải latitude.

### 4.2. Vị trí 3 chiều

GeoJSON cho phép vị trí có thêm thành phần độ cao:

```json
{
  "type": "Point",
  "coordinates": [106.7009, 10.7769, 12.5]
}
```

Phần tử thứ ba biểu diễn height theo mét so với ellipsoid WGS84 theo quy ước GeoJSON. Không nhầm nó với độ sâu biển, độ cao so với mực nước biển hoặc một chỉ số nghiệp vụ khác nếu nguồn dữ liệu dùng chuẩn khác.

Các phép tính geo thông thường của Elasticsearch chủ yếu sử dụng longitude và latitude. Nếu ứng dụng cần phân tích độ cao, hãy lưu và xử lý giá trị đó với semantics riêng.

### 4.3. Không đảo array khi serialize

Nếu dữ liệu nội bộ có object:

```json
{
  "latitude": 10.7769,
  "longitude": 106.7009
}
```

thì khi tạo GeoJSON phải chuyển thành:

```json
{
  "type": "Point",
  "coordinates": [106.7009, 10.7769]
}
```

Không serialize object thành [latitude, longitude] chỉ vì struct nội bộ lưu latitude trước.

## 5. Thứ tự tọa độ trong các dạng geo_point của Elasticsearch

Đây là bảng cần ghi nhớ. Elasticsearch hỗ trợ nhiều cách nhập một geo_point, và không phải định dạng nào cũng có cùng cách viết:

| Dạng đầu vào | Ví dụ | Thứ tự |
| --- | --- | --- |
| Object | {lat: 21.0278, lon: 105.8342} | Gắn nhãn rõ ràng |
| String | "21.0278,105.8342" | latitude, longitude |
| Array | [105.8342, 21.0278] | longitude, latitude |
| GeoJSON Point | coordinates: [105.8342, 21.0278] | longitude, latitude |
| Geohash | Chuỗi geohash | Mã hóa vị trí, không phải cặp số |

Hai quy tắc dễ nhầm nhất:

- Chuỗi geo_point theo dạng lat,lon dùng latitude trước.
- Array và GeoJSON dùng longitude trước.

### 5.1. Object có khóa lat và lon

Dạng object là cách dễ đọc và khó đảo nhất:

```json
{
  "location": {
    "lat": 21.0278,
    "lon": 105.8342
  }
}
```

Tên khóa thể hiện ý nghĩa từng giá trị. Khi ứng dụng nhận tọa độ từ hai field riêng, đây thường là định dạng thuận tiện để tạo request Elasticsearch.

### 5.2. String có thứ tự lat,lon

Dạng chuỗi của geo_point:

```json
{
  "location": "21.0278,105.8342"
}
```

Thứ tự là latitude rồi longitude. Đây là ngoại lệ thường khiến lập trình viên nhầm với GeoJSON.

Không dùng một hàm chung nối longitude + dấu phẩy + latitude nếu endpoint Elasticsearch mong đợi chuỗi lat,lon.

### 5.3. Array có thứ tự lon,lat

Dạng array:

```json
{
  "location": [105.8342, 21.0278]
}
```

Phần tử thứ nhất là longitude, phần tử thứ hai là latitude. Quy tắc này phù hợp với GeoJSON.

### 5.4. GeoJSON Point

Dạng GeoJSON Point:

```json
{
  "location": {
    "type": "Point",
    "coordinates": [105.8342, 21.0278]
  }
}
```

GeoJSON Point cũng dùng longitude trước. Không viết [21.0278, 105.8342].

### 5.5. Geohash

Một geo_point có thể được biểu diễn bằng geohash string. Geohash mã hóa một vùng vị trí thành chuỗi ký tự, hữu ích trong một số hệ thống bản đồ và indexing.

```json
{
  "location": "<geohash-from-library>"
}
```

Geohash không phải cặp tọa độ thập phân. Khi dùng geohash, cần lấy chuỗi thật từ thư viện tạo geohash và không tự chế chuỗi minh họa để index.

## 6. Mapping geo_point

Dùng geo_point khi mỗi document đại diện cho một vị trí điểm: cửa hàng, thiết bị, trạm giao hàng, người dùng chia sẻ vị trí hoặc điểm đo cảm biến.

Tạo index:

```http
PUT /places-geo-lab
{
  "mappings": {
    "properties": {
      "place_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "location": {
        "type": "geo_point"
      }
    }
  }
}
```

Sau khi mapping, field location có thể nhận các định dạng geo_point hợp lệ.

### 6.1. Index điểm bằng object

```http
PUT /places-geo-lab/_doc/hanoi-01
{
  "place_id": "HN-01",
  "name": "Điểm mẫu tại Hà Nội",
  "category": "landmark",
  "location": {
    "lat": 21.0278,
    "lon": 105.8342
  }
}
```

### 6.2. Index điểm bằng array

```http
PUT /places-geo-lab/_doc/hcm-01
{
  "place_id": "HCM-01",
  "name": "Điểm mẫu tại Thành phố Hồ Chí Minh",
  "category": "landmark",
  "location": [106.7009, 10.7769]
}
```

Lưu ý array là longitude, latitude.

### 6.3. Index điểm bằng chuỗi

```http
PUT /places-geo-lab/_doc/hue-01
{
  "place_id": "HUE-01",
  "name": "Điểm mẫu tại Huế",
  "category": "landmark",
  "location": "16.4637,107.5909"
}
```

Chuỗi là latitude, longitude.

### 6.4. Index điểm bằng GeoJSON

```http
PUT /places-geo-lab/_doc/danang-01
{
  "place_id": "DN-01",
  "name": "Điểm mẫu tại Đà Nẵng",
  "category": "landmark",
  "location": {
    "type": "Point",
    "coordinates": [108.2022, 16.0544]
  }
}
```

GeoJSON coordinates là longitude, latitude. Các ví dụ tọa độ trong bài mang tính minh họa để thực hành.

### 6.5. Kiểm tra mapping

```http
GET /places-geo-lab/_mapping
```

Xác minh field location có kiểu geo_point. Nếu field đã được dynamic mapping thành object hoặc float, cần tạo index/mapping đúng trước khi ingest dữ liệu địa lý.

## 7. GeoJSON geometry types

GeoJSON định nghĩa nhiều loại geometry. geo_point chỉ biểu diễn một điểm; geo_shape dùng cho đường, vùng và hình học phức tạp.

| Geometry | Cấu trúc tọa độ | Ý nghĩa |
| --- | --- | --- |
| Point | Một vị trí | Cửa hàng hoặc trạm |
| MultiPoint | Nhiều vị trí | Một tập điểm |
| LineString | Một chuỗi vị trí | Tuyến đường |
| MultiLineString | Nhiều đường | Mạng tuyến hoặc các đoạn |
| Polygon | Các linear ring | Khu vực có biên |
| MultiPolygon | Nhiều polygon | Khu vực gồm nhiều vùng rời |
| GeometryCollection | Tập geometry | Đối tượng gồm nhiều loại hình học |

Tất cả tọa độ trong các geometry GeoJSON đều theo longitude, latitude (và tùy chọn altitude).

### 7.1. Point

```json
{
  "type": "Point",
  "coordinates": [105.8342, 21.0278]
}
```

Một điểm chỉ có một vị trí.

### 7.2. MultiPoint

```json
{
  "type": "MultiPoint",
  "coordinates": [
    [105.8342, 21.0278],
    [106.7009, 10.7769],
    [108.2022, 16.0544]
  ]
}
```

Dùng khi một geometry chứa nhiều điểm rời nhau. Nếu mỗi điểm cần metadata, trạng thái hoặc vòng đời riêng, có thể phù hợp hơn khi index mỗi điểm thành một document riêng.

### 7.3. LineString

```json
{
  "type": "LineString",
  "coordinates": [
    [105.8342, 21.0278],
    [106.0, 20.5],
    [106.7009, 10.7769]
  ]
}
```

LineString là chuỗi ít nhất hai vị trí, thường dùng cho tuyến đường, đường đi hoặc đường biên dạng tuyến tính.

### 7.4. MultiLineString

```json
{
  "type": "MultiLineString",
  "coordinates": [
    [
      [105.8342, 21.0278],
      [106.0, 20.5]
    ],
    [
      [106.7009, 10.7769],
      [108.2022, 16.0544]
    ]
  ]
}
```

Mỗi phần tử con là một LineString độc lập.

### 7.5. Polygon

Polygon gồm một hoặc nhiều linear ring. Ring đầu tiên là đường bao ngoài; các ring tiếp theo biểu diễn lỗ bên trong.

```json
{
  "type": "Polygon",
  "coordinates": [
    [
      [105.80, 21.00],
      [105.90, 21.00],
      [105.90, 21.10],
      [105.80, 21.10],
      [105.80, 21.00]
    ]
  ]
}
```

Mỗi vị trí trong ring là [longitude, latitude]. Điểm cuối phải lặp lại điểm đầu để đóng ring.

### 7.6. Polygon có lỗ

```json
{
  "type": "Polygon",
  "coordinates": [
    [
      [105.80, 21.00],
      [105.90, 21.00],
      [105.90, 21.10],
      [105.80, 21.10],
      [105.80, 21.00]
    ],
    [
      [105.83, 21.03],
      [105.87, 21.03],
      [105.87, 21.07],
      [105.83, 21.07],
      [105.83, 21.03]
    ]
  ]
}
```

Ring thứ hai là lỗ. Document nằm trong lỗ không được xem là nằm trong phần diện tích polygon được bao phủ.

### 7.7. MultiPolygon

```json
{
  "type": "MultiPolygon",
  "coordinates": [
    [
      [
        [105.80, 21.00],
        [105.90, 21.00],
        [105.90, 21.10],
        [105.80, 21.10],
        [105.80, 21.00]
      ]
    ],
    [
      [
        [106.00, 21.00],
        [106.10, 21.00],
        [106.10, 21.10],
        [106.00, 21.10],
        [106.00, 21.00]
      ]
    ]
  ]
}
```

MultiPolygon chứa nhiều polygon, ví dụ một vùng hành chính gồm các khu vực không liền kề.

### 7.8. GeometryCollection

```json
{
  "type": "GeometryCollection",
  "geometries": [
    {
      "type": "Point",
      "coordinates": [105.8342, 21.0278]
    },
    {
      "type": "LineString",
      "coordinates": [
        [105.80, 21.00],
        [105.90, 21.10]
      ]
    }
  ]
}
```

GeometryCollection gom nhiều geometry trong một cấu trúc. Trước khi index, xác minh kiểu geometry và khả năng hỗ trợ của phiên bản Elasticsearch đang dùng.

## 8. Quy tắc linear ring và orientation

Một Polygon hợp lệ cần tuân thủ cấu trúc ring:

1. Ring có ít nhất bốn vị trí.
2. Vị trí đầu và cuối giống nhau để đóng vòng.
3. Các vị trí đều theo thứ tự longitude, latitude.
4. Ring ngoài mô tả biên polygon.
5. Ring trong mô tả vùng bị loại khỏi polygon.

### 8.1. Đóng ring

Ring chưa đóng:

```json
[
  [105.80, 21.00],
  [105.90, 21.00],
  [105.90, 21.10],
  [105.80, 21.10]
]
```

Ring đã đóng:

```json
[
  [105.80, 21.00],
  [105.90, 21.00],
  [105.90, 21.10],
  [105.80, 21.10],
  [105.80, 21.00]
]
```

Không bỏ điểm cuối chỉ vì nó trùng điểm đầu. Đây là một phần của cấu trúc linear ring.

### 8.2. Quy tắc right-hand rule của GeoJSON

RFC 7946 quy định hướng vòng theo right-hand rule:

- Ring ngoài của polygon đi ngược chiều kim đồng hồ (counterclockwise).
- Ring lỗ đi theo chiều kim đồng hồ (clockwise).

Một số phần mềm GIS cũ có thể tạo ring theo hướng ngược lại. Hãy chuẩn hóa geometry từ nguồn hoặc cấu hình orientation tương thích khi dùng Elasticsearch. Không dựa vào việc một công cụ có thể tự sửa ring để bỏ qua validation ở pipeline.

### 8.3. Self-intersection và polygon không hợp lệ

Một ring tự cắt hoặc tạo hình học không hợp lệ có thể bị từ chối hoặc tạo kết quả không mong muốn. Hãy kiểm tra topology trước khi index, đặc biệt với polygon do người dùng vẽ trên bản đồ.

Các lỗi thường gặp:

- Ring không đóng.
- Ring có quá ít điểm.
- Hai cạnh tự giao nhau.
- Lỗ nằm ngoài ring ngoài.
- Ring có hướng không như mong đợi.
- Thứ tự longitude/latitude bị đảo.
- Tọa độ chứa NaN, Infinity hoặc null.

## 9. GeoJSON Geometry, Feature và FeatureCollection

GeoJSON có các cấu trúc bao ngoài:

- **Geometry:** mô tả hình học.
- **Feature:** chứa một geometry và object properties.
- **FeatureCollection:** chứa danh sách Feature.

Ví dụ Feature:

```json
{
  "type": "Feature",
  "id": "place-001",
  "properties": {
    "name": "Điểm mẫu",
    "category": "landmark"
  },
  "geometry": {
    "type": "Point",
    "coordinates": [105.8342, 21.0278]
  }
}
```

Khi lưu trong Elasticsearch, thường tách thông tin:

- geometry được đưa vào field geo_point hoặc geo_shape.
- properties được đưa vào các field thông thường như name, category, place_id.
- id có thể dùng làm document ID hoặc field keyword.

Không giả định mọi API geo field đều nhận nguyên Feature hoặc FeatureCollection wrapper. Với mapping geo field, hãy đưa geometry object đúng loại vào field đó.

### 9.1. FeatureCollection

```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "properties": {
        "place_id": "HN-01",
        "name": "Điểm mẫu tại Hà Nội"
      },
      "geometry": {
        "type": "Point",
        "coordinates": [105.8342, 21.0278]
      }
    },
    {
      "type": "Feature",
      "properties": {
        "place_id": "HCM-01",
        "name": "Điểm mẫu tại Thành phố Hồ Chí Minh"
      },
      "geometry": {
        "type": "Point",
        "coordinates": [106.7009, 10.7769]
      }
    }
  ]
}
```

FeatureCollection là container hữu ích để trao đổi dữ liệu. Khi ingest, tách từng Feature thành một document theo mô hình index đã thiết kế. Với Bulk API, mỗi document cần một action/source tương ứng.

## 10. GeoJSON và WKT

Elasticsearch hỗ trợ GeoJSON và Well-Known Text (WKT) cho các thao tác geo shape. Cả hai đều cần hiểu thứ tự tọa độ.

GeoJSON Point:

```json
{
  "type": "Point",
  "coordinates": [105.8342, 21.0278]
}
```

WKT Point:

```text
POINT (105.8342 21.0278)
```

Trong WKT, thứ tự tọa độ là X Y, với dữ liệu địa lý thông thường tương ứng longitude latitude.

### 10.1. WKT không giống geo_point string

Không nhầm hai dạng:

- Geo point string: "21.0278,105.8342" (lat,lon).
- WKT: POINT (105.8342 21.0278) (lon lat).

Dấu phân cách và cấu trúc khác nhau. Không dùng parser của dạng này để tạo chuỗi cho dạng kia.

### 10.2. Khi nào dùng WKT?

WKT phù hợp khi dữ liệu nguồn hoặc công cụ GIS đã xuất geometry theo chuẩn Well-Known Text. Nó cũng hữu ích trong các hệ thống cần biểu diễn shape bằng chuỗi.

Khi dùng WKT, kiểm tra thứ tự X/Y, hệ tọa độ và khả năng hỗ trợ geometry của phiên bản Elasticsearch. Không đưa CRS projected dạng mét vào WKT rồi kỳ vọng Elasticsearch tự chuyển sang WGS84.

## 11. Chọn geo_point hay geo_shape?

Hai kiểu mapping phục vụ nhu cầu khác nhau:

| Tiêu chí | geo_point | geo_shape |
| --- | --- | --- |
| Biểu diễn | Một vị trí điểm | Đường, vùng hoặc geometry phức tạp |
| Ví dụ | Cửa hàng, xe, cảm biến | Ranh giới quận, tuyến đường, vùng giao hàng |
| Dữ liệu đầu vào | Lat/lon, array, GeoJSON Point, geohash | GeoJSON geometry, WKT và các dạng được hỗ trợ |
| Truy vấn | Khoảng cách, bounding box, polygon filter | Quan hệ giữa shape và geometry |
| Kích thước dữ liệu | Thường nhỏ hơn | Có thể lớn hơn đáng kể |
| Dùng khi | Đối tượng có một tọa độ | Đối tượng có hình học hoặc vùng phủ |

### 11.1. geo_point cho một vị trí

```http
PUT /places-geo-lab/_mapping
{
  "properties": {
    "location": {
      "type": "geo_point"
    }
  }
}
```

geo_point phù hợp cho tìm kiếm gần một điểm hoặc sort theo khoảng cách.

### 11.2. geo_shape cho vùng hoặc tuyến

Tạo index vùng:

```http
PUT /delivery-zones-geo-lab
{
  "mappings": {
    "properties": {
      "zone_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "boundary": {
        "type": "geo_shape"
      }
    }
  }
}
```

Index polygon:

```http
PUT /delivery-zones-geo-lab/_doc/zone-hn-01
{
  "zone_id": "HN-01",
  "name": "Vùng giao hàng mẫu",
  "boundary": {
    "type": "Polygon",
    "coordinates": [
      [
        [105.80, 21.00],
        [105.90, 21.00],
        [105.90, 21.10],
        [105.80, 21.10],
        [105.80, 21.00]
      ]
    ]
  }
}
```

Tọa độ polygon đều theo longitude, latitude.

### 11.3. Không dùng geo_shape chỉ vì dữ liệu đến từ GeoJSON

Nếu GeoJSON chỉ có Point, geo_point thường đơn giản và hiệu quả hơn. Chọn mapping theo semantics của dữ liệu, không chỉ theo định dạng file đầu vào.

## 12. Mapping parameters và kiểm soát dữ liệu

Geo fields có một số mapping option giúp kiểm soát cách xử lý tọa độ. Tên option và hành vi cụ thể cần đối chiếu phiên bản Elasticsearch đang triển khai.

Một số điểm thường gặp:

- ignore_malformed: điều khiển cách xử lý giá trị geo không hợp lệ.
- ignore_z_value: điều khiển việc chấp nhận hoặc bỏ qua thành phần thứ ba.
- orientation: quy định hướng polygon ring cho geo_shape trong các trường hợp hỗ trợ.

### 12.1. ignore_malformed

Mặc định, tọa độ sai định dạng hoặc ngoài phạm vi có thể khiến document bị từ chối. Nếu bật ignore_malformed, một số giá trị lỗi có thể được bỏ qua hoặc xử lý theo semantics của field.

Không bật tùy chọn này chỉ để pipeline không báo lỗi. Nếu vị trí là dữ liệu bắt buộc, nên từ chối record sai và ghi nhận lỗi để sửa nguồn.

### 12.2. ignore_z_value

Nếu nguồn gửi vị trí ba chiều nhưng nghiệp vụ chỉ cần hai chiều, cần quyết định rõ cách xử lý thành phần thứ ba. Không để độ cao bị hiểu nhầm là longitude hoặc latitude do serializer sai.

### 12.3. orientation

GeoJSON có quy tắc hướng ring. Mapping geo_shape có thể cấu hình orientation phù hợp với dữ liệu geometry. Hãy chuẩn hóa ring ở upstream và dùng cấu hình nhất quán trên toàn index.

### 12.4. Không dùng mapping option thay validation nghiệp vụ

Mapping chỉ xử lý cấu trúc index. Nó không biết tọa độ có đúng địa chỉ mà người dùng nhập hay không, điểm có nằm trong khu vực kinh doanh hay không, hoặc nguồn dữ liệu có đáng tin cậy hay không.

Validation cần diễn ra ở API/ingest layer trước khi gửi document.

## 13. Quy trình chuẩn hóa tọa độ ở tầng ứng dụng

Một quy trình ingest an toàn có thể gồm:

1. Nhận tọa độ và metadata nguồn.
2. Xác định CRS của dữ liệu.
3. Chuyển đổi về WGS84 nếu cần.
4. Chuẩn hóa thành object có tên latitude và longitude.
5. Kiểm tra kiểu số, giá trị hữu hạn và phạm vi.
6. Chuyển sang format Elasticsearch/GeoJSON theo đúng thứ tự.
7. Index document và kiểm tra lỗi từng item.
8. Lưu nguồn và thời điểm cập nhật để audit.

### 13.1. Dùng object nội bộ có tên rõ ràng

Ví dụ cấu trúc ở tầng ứng dụng:

```json
{
  "latitude": 21.0278,
  "longitude": 105.8342
}
```

Object này dễ đọc và giảm nhầm lẫn. Khi tạo GeoJSON, serializer phải tạo [longitude, latitude].

### 13.2. Tách adapter cho từng định dạng

Không dùng một mảng hai phần tử cho mọi API. Tạo adapter có tên rõ:

```text
toElasticsearchGeoPointObject(latitude, longitude)
toElasticsearchGeoPointString(latitude, longitude)
toGeoJsonCoordinates(longitude, latitude)
toWktPoint(longitude, latitude)
```

Tên hàm nhắc rõ thứ tự tham số giúp code review phát hiện lỗi đảo trục.

### 13.3. Xác thực giá trị số

Từ chối:

- Chuỗi không parse được thành số.
- Null khi vị trí là bắt buộc.
- NaN hoặc Infinity.
- Latitude ngoài [-90, 90].
- Longitude ngoài [-180, 180].
- CRS không xác định.
- Dữ liệu projected chưa được chuyển đổi.

Không tự clamp giá trị sai về biên 90 hoặc 180; việc clamp có thể biến dữ liệu sai thành vị trí hợp lệ giả.

### 13.4. Không làm tròn quá sớm

Làm tròn longitude/latitude có thể làm giảm độ chính xác vị trí. Chỉ làm tròn khi nghiệp vụ có chủ đích, ví dụ ẩn vị trí chính xác của người dùng hoặc giảm độ chi tiết khi hiển thị.

Nếu cần giữ tọa độ gốc để audit, lưu riêng giá trị nguồn và phiên bản transform.

## 14. Những lỗi thường gặp khi nhập GeoJSON

| Lỗi | Ví dụ | Hậu quả | Cách xử lý |
| --- | --- | --- | --- |
| Đảo longitude/latitude | [21.0278, 105.8342] | Điểm sai hoặc latitude ngoài phạm vi | Chuẩn hóa [lon, lat] |
| Dùng lat,lon string như GeoJSON | "21.0278,105.8342" chuyển thành array cùng thứ tự | Điểm bị đảo | Parse theo schema rồi serialize đúng định dạng |
| Dùng EPSG:3857 trực tiếp | X/Y tính bằng mét | Tọa độ không đúng | Transform sang WGS84 |
| Nhầm X/Y từ thư viện GIS | X không phải lon | Điểm sai vị trí | Kiểm tra CRS và axis order |
| Polygon không đóng ring | Điểm cuối khác điểm đầu | Geometry không hợp lệ hoặc bị từ chối | Lặp lại điểm đầu |
| Ring có quá ít điểm | Hai hoặc ba vị trí | Polygon không hợp lệ | Bảo đảm ring có ít nhất bốn vị trí |
| Nhầm Feature với Geometry | Đưa nguyên wrapper vào field geo | Mapping parse lỗi | Lấy phần geometry |
| Nhầm độ cao với tọa độ thứ hai | [lon, altitude] | Vĩ độ sai | Dùng [lon, lat, altitude] |
| MultiPolygon lồng sai cấp | Thiếu một mảng bao | Parser không nhận cấu trúc | Kiểm tra nesting theo GeoJSON |
| Dùng tên field không khớp mapping | coordinates thay cho location | Field geo không được index như mong đợi | Kiểm tra mapping và document shape |

## 15. Kiểm tra dữ liệu sau khi index

Sau khi index một document, kiểm tra _source:

```http
GET /places-geo-lab/_doc/hanoi-01
```

_source cho thấy JSON đã lưu. Tuy nhiên, _source chỉ phản ánh dữ liệu được lưu; nó không tự chứng minh điểm đã được diễn giải đúng về địa lý.

### 15.1. Kiểm tra mapping

```http
GET /places-geo-lab/_mapping
```

Xác nhận field là geo_point hoặc geo_shape như mong muốn.

### 15.2. Kiểm tra bằng geo_distance

Tìm điểm trong bán kính quanh vị trí tham chiếu:

```http
POST /places-geo-lab/_search
{
  "query": {
    "geo_distance": {
      "distance": "10km",
      "location": {
        "lat": 21.0278,
        "lon": 105.8342
      }
    }
  }
}
```

Nếu document Hà Nội được index đúng, điểm gần tọa độ tham chiếu có thể được trả về. Đây là kiểm tra hành vi hữu ích hơn việc chỉ nhìn _source.

### 15.3. Kiểm tra bounding box

```http
POST /places-geo-lab/_search
{
  "query": {
    "geo_bounding_box": {
      "location": {
        "top_left": {
          "lat": 21.10,
          "lon": 105.80
        },
        "bottom_right": {
          "lat": 20.95,
          "lon": 105.95
        }
      }
    }
  }
}
```

Trong bounding box, các giá trị được đặt trong object lat và lon, vì vậy không có mảng cần đoán thứ tự.

### 15.4. Sort theo khoảng cách

```http
POST /places-geo-lab/_search
{
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {
          "lat": 21.0278,
          "lon": 105.8342
        },
        "order": "asc",
        "unit": "km",
        "distance_type": "arc"
      }
    }
  ]
}
```

Kết quả gần nhất xuất hiện trước. Với ứng dụng production, kết hợp filter nghiệp vụ, giới hạn size và source filtering để tránh trả dữ liệu không cần thiết.

## 16. Truy vấn geo_shape cơ bản

Với geo_shape, có thể kiểm tra quan hệ giữa geometry truy vấn và shape đã index.

Ví dụ tìm các vùng giao nhau với một polygon truy vấn:

```http
POST /delivery-zones-geo-lab/_search
{
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "Polygon",
          "coordinates": [
            [
              [105.82, 21.02],
              [105.88, 21.02],
              [105.88, 21.08],
              [105.82, 21.08],
              [105.82, 21.02]
            ]
          ]
        },
        "relation": "intersects"
      }
    }
  }
}
```

intersects là quan hệ mặc định thường dùng. Các quan hệ được hỗ trợ còn phụ thuộc loại geometry và phiên bản Elasticsearch; hãy kiểm tra tài liệu tương ứng trước khi chọn within, contains hoặc disjoint.

### 16.1. Phân biệt point query và shape query

- geo_distance trên geo_point trả điểm trong khoảng cách.
- geo_bounding_box trên geo_point lọc điểm trong hộp tọa độ.
- geo_shape query so sánh hình học truy vấn với shape được index.
- geo_distance không thay thế kiểm tra một tuyến đường hoặc polygon giao với khu vực.

Chọn query theo hình học của dữ liệu.

## 17. GeoJSON và antimeridian

Kinh tuyến 180 độ còn gọi là đường đổi ngày quốc tế. Một shape đi qua vùng này có thể bị diễn giải theo đường vòng dài nếu geometry không được biểu diễn phù hợp.

Ví dụ một tuyến ngắn từ longitude 179 sang -179 thực tế đi qua antimeridian, không phải đi vòng gần hết địa cầu theo hướng ngược lại.

Khi dữ liệu có thể đi qua antimeridian:

- Kiểm tra quy tắc cắt geometry của nguồn.
- Chia geometry thành các phần phù hợp nếu cần.
- Không tự nội suy một đoạn thẳng theo kinh độ khi chưa hiểu semantics địa lý.
- Kiểm tra kết quả bằng bản đồ hoặc thư viện GIS độc lập.
- Kiểm tra query shape trên cluster với geometry đại diện.

Với dữ liệu địa lý toàn cầu, đây là trường hợp biên quan trọng. Một ví dụ chỉ nằm trong Việt Nam không đủ để kiểm tra hành vi ở kinh tuyến 180 độ.

## 18. GeoJSON trong pipeline ingest và Bulk API

Khi nhận FeatureCollection từ hệ thống GIS, thường cần tách từng feature thành document.

Ví dụ source Feature:

```json
{
  "type": "Feature",
  "id": "shop-001",
  "properties": {
    "name": "Cửa hàng mẫu",
    "category": "retail"
  },
  "geometry": {
    "type": "Point",
    "coordinates": [106.7009, 10.7769]
  }
}
```

Document Elasticsearch sau khi chuẩn hóa:

```json
{
  "place_id": "shop-001",
  "name": "Cửa hàng mẫu",
  "category": "retail",
  "location": {
    "type": "Point",
    "coordinates": [106.7009, 10.7769]
  }
}
```

Bulk NDJSON:

```http
POST /places-geo-lab/_bulk?refresh=wait_for
{"index":{"_id":"shop-001"}}
{"place_id":"shop-001","name":"Cửa hàng mẫu","category":"retail","location":{"type":"Point","coordinates":[106.7009,10.7769]}}
```

Bulk API trả kết quả theo từng item. HTTP request thành công không đồng nghĩa mọi document đã được index thành công. Luôn kiểm tra cờ errors và lỗi ở từng item.

### 18.1. Không gửi FeatureCollection nguyên khối vào một field geo

Một FeatureCollection là danh sách nhiều Feature, không phải một geometry duy nhất. Hãy tách từng feature thành document hoặc chuyển đổi thành mô hình geometry phù hợp trước khi index.

### 18.2. Giữ properties tách khỏi geometry

Các field như name, category, opening_hours, tenant_id hoặc source_id nên là field thông thường theo mapping nghiệp vụ. Không nhét metadata vào mảng coordinates.

### 18.3. Lưu nguồn CRS và metadata transform

Nếu dữ liệu được chuyển từ CRS projected sang WGS84, lưu metadata về nguồn và pipeline transform ở tầng quản trị/audit khi cần. Điều này giúp truy vết sai số hoặc thay đổi nguồn dữ liệu.

## 19. Tích hợp Java và Spring Data Elasticsearch

Trong Java, nên dùng kiểu dữ liệu có tên rõ cho latitude và longitude, sau đó chuyển đổi tại adapter Elasticsearch.

Pseudocode:

```java
record GeographicCoordinate(double latitude, double longitude) {
    GeographicCoordinate {
        if (!Double.isFinite(latitude) || latitude < -90 || latitude > 90) {
            throw new IllegalArgumentException("Invalid latitude");
        }
        if (!Double.isFinite(longitude) || longitude < -180 || longitude > 180) {
            throw new IllegalArgumentException("Invalid longitude");
        }
    }
}

Map<String, Object> toGeoPointObject(GeographicCoordinate point) {
    return Map.of(
        "lat", point.latitude(),
        "lon", point.longitude()
    );
}

List<Double> toGeoJsonCoordinates(GeographicCoordinate point) {
    return List.of(
        point.longitude(),
        point.latitude()
    );
}
```

Đây là pseudocode minh họa quy tắc chuyển đổi. Trong dự án Java thực tế, có thể dùng class hoặc record phù hợp với phiên bản JDK.

### 19.1. Dùng Spring Data GeoPoint

Spring Data Elasticsearch có kiểu GeoPoint trong package geo. Cách khởi tạo và mapping có thể thay đổi theo phiên bản thư viện; hãy kiểm tra constructor và getter của dependency đang dùng.

Một nguyên tắc quan trọng là không truyền hai số không nhãn theo thứ tự tùy ý. Nếu API nhận lat, lon, hãy gọi đúng thứ tự; nếu serializer tạo GeoJSON, output phải là [lon, lat].

### 19.2. Định nghĩa entity

Ví dụ cấu trúc entity khái quát:

```java
@Document(indexName = "places")
class PlaceDocument {
    @Id
    private String placeId;

    private String name;

    private GeoPoint location;
}
```

Đây là ví dụ định hướng; package import, annotation và cách mapping GeoPoint phụ thuộc phiên bản Spring Data Elasticsearch.

### 19.3. Test serialization

Tạo unit test cho adapter:

- Input latitude 21.0278, longitude 105.8342.
- GeoJSON array kỳ vọng [105.8342, 21.0278].
- Geo point object kỳ vọng lat=21.0278, lon=105.8342.
- Từ chối latitude 105.8342.
- Từ chối longitude 200.
- Từ chối NaN và Infinity.

Test serialization quan trọng vì lỗi đảo tọa độ có thể không làm request Elasticsearch thất bại.

## 20. Lab thực hành

Lab tạo index địa điểm, index điểm bằng nhiều format, tạo polygon vùng giao hàng và kiểm tra truy vấn địa lý.

### Bài A — Tạo mapping geo_point

```http
PUT /places-coordinate-lab
{
  "mappings": {
    "properties": {
      "place_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "location": {
        "type": "geo_point"
      }
    }
  }
}
```

### Bài B — Index cùng một vị trí bằng các format

Tạo các document riêng với cùng tọa độ:

```http
PUT /places-coordinate-lab/_doc/object-format
{
  "place_id": "object-format",
  "name": "Object format",
  "location": {
    "lat": 21.0278,
    "lon": 105.8342
  }
}

PUT /places-coordinate-lab/_doc/string-format
{
  "place_id": "string-format",
  "name": "String format",
  "location": "21.0278,105.8342"
}

PUT /places-coordinate-lab/_doc/array-format
{
  "place_id": "array-format",
  "name": "Array format",
  "location": [105.8342, 21.0278]
}

PUT /places-coordinate-lab/_doc/geojson-format
{
  "place_id": "geojson-format",
  "name": "GeoJSON format",
  "location": {
    "type": "Point",
    "coordinates": [105.8342, 21.0278]
  }
}
```

Các document biểu diễn cùng một vị trí. Dùng geo_distance quanh điểm này để xác minh chúng đều được tìm thấy trong bán kính rất nhỏ phù hợp.

### Bài C — Thử đảo array

Index một document test với array [21.0278, 105.8342]. Elasticsearch có thể từ chối do latitude vượt phạm vi hoặc dữ liệu có thể được diễn giải sai nếu cả hai giá trị đều nằm trong giới hạn.

Không dùng dữ liệu lỗi trong index production. Ghi nhận lỗi và giải thích vì sao array cần [lon, lat].

### Bài D — Tạo geo_shape polygon

```http
PUT /zones-coordinate-lab
{
  "mappings": {
    "properties": {
      "zone_id": {
        "type": "keyword"
      },
      "boundary": {
        "type": "geo_shape"
      }
    }
  }
}

PUT /zones-coordinate-lab/_doc/zone-01
{
  "zone_id": "ZONE-01",
  "boundary": {
    "type": "Polygon",
    "coordinates": [
      [
        [105.80, 21.00],
        [105.90, 21.00],
        [105.90, 21.10],
        [105.80, 21.10],
        [105.80, 21.00]
      ]
    ]
  }
}
```

Xác minh ring đóng và mọi vị trí đều theo longitude-latitude.

### Bài E — Truy vấn geo_distance

Tìm các điểm trong bán kính 5 km quanh điểm mẫu. So sánh kết quả với tọa độ array, string và object.

### Bài F — Truy vấn geo_shape

Dùng một polygon truy vấn nhỏ để kiểm tra relation intersects với vùng đã index. Ghi nhận document có được match không.

### Bài G — Kiểm tra GeoJSON FeatureCollection

Tách hai Feature thành hai document. Giữ properties trong field thông thường và chỉ đưa geometry vào field geo.

### Bài H — Kiểm thử adapter Java

Viết test cho object và GeoJSON array. Đưa vào các giá trị biên latitude -90, latitude 90, longitude -180, longitude 180, cùng các giá trị không hợp lệ.

### Bài I — Ghi kết quả

| Trường hợp | Input | Kết quả index | Vị trí/query kỳ vọng |
| --- | --- | --- | --- |
| Object lat/lon | … | … | … |
| String lat,lon | … | … | … |
| Array lon,lat | … | … | … |
| GeoJSON Point | … | … | … |
| Polygon ring | … | … | … |
| Array đảo trục | … | … | … |

Ghi response thực tế từ cluster, không tự suy đoán kết quả.

## 21. Checklist trước khi đưa dữ liệu địa lý vào production

- [ ] Xác định CRS của nguồn dữ liệu.
- [ ] Chuyển đổi dữ liệu projected sang WGS84 khi cần.
- [ ] Dùng quy ước nội bộ có tên latitude và longitude.
- [ ] Kiểm tra latitude nằm trong [-90, 90].
- [ ] Kiểm tra longitude nằm trong [-180, 180].
- [ ] Xác thực số hữu hạn và dữ liệu null.
- [ ] Dùng [longitude, latitude] cho GeoJSON và array geo_point.
- [ ] Dùng lat,lon cho geo_point string.
- [ ] Dùng object lat/lon khi muốn rõ nghĩa.
- [ ] Chọn geo_point cho điểm và geo_shape cho đường/vùng.
- [ ] Đóng polygon ring và kiểm tra topology.
- [ ] Chuẩn hóa orientation theo quy tắc GeoJSON.
- [ ] Tách Feature properties khỏi geometry.
- [ ] Kiểm tra từng item trong Bulk API response.
- [ ] Test serializer với tọa độ đại diện và giá trị biên.
- [ ] Xác minh bằng geo_distance hoặc geo_shape query.
- [ ] Kiểm tra antimeridian nếu dữ liệu toàn cầu.
- [ ] Ghi nhận nguồn và quy trình transform khi cần audit.

## 22. Câu hỏi tự kiểm tra

1. Longitude và latitude khác nhau thế nào?
2. Phạm vi hợp lệ của longitude là bao nhiêu?
3. Phạm vi hợp lệ của latitude là bao nhiêu?
4. WGS84 và EPSG:4326 liên quan với nhau thế nào?
5. GeoJSON quy định thứ tự tọa độ ra sao?
6. Vì sao một số tài liệu EPSG khiến người dùng nhầm thứ tự trục?
7. geo_point string có thứ tự nào?
8. geo_point array có thứ tự nào?
9. GeoJSON Point có thứ tự nào?
10. Vì sao object lat/lon dễ đọc hơn array?
11. Khi nào dùng geo_point và khi nào dùng geo_shape?
12. Polygon ring cần điều kiện đóng nào?
13. Ring ngoài và ring trong có vai trò gì?
14. Right-hand rule quy định hướng ring ra sao?
15. Feature khác Geometry ở điểm nào?
16. Vì sao không đưa nguyên FeatureCollection vào một geo field?
17. WKT Point dùng thứ tự tọa độ nào?
18. Vì sao EPSG:3857 không thể gửi trực tiếp như longitude/latitude?
19. ignore_malformed có thay thế validation nghiệp vụ không?
20. Cần kiểm tra những gì trước khi index một geometry?

**Ghi nhớ:** Luôn xác định CRS và quy ước trục trước khi ingest. GeoJSON và mảng geo_point dùng [longitude, latitude]; chuỗi geo_point dùng latitude,longitude; object geo_point dùng khóa lat/lon. Chọn geo_point cho vị trí đơn và geo_shape cho đường/vùng. Kiểm tra phạm vi, ring, orientation và serialization ở tầng ứng dụng để tránh lỗi tọa độ vẫn index thành công nhưng trỏ đến vị trí sai.
