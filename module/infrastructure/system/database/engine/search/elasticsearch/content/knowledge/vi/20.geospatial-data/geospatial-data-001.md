# Mapping geo_point và geo_shape

Elasticsearch có hai kiểu dữ liệu địa lý quan trọng: **`geo_point`** để lưu một tọa độ hoặc nhiều điểm, và **`geo_shape`** để lưu hình học như đường, vùng, đa giác hoặc tập hợp hình học. Chọn đúng kiểu mapping giúp truy vấn vị trí, tìm điểm gần nhất, kiểm tra một điểm có nằm trong vùng phục vụ hay hai vùng có giao nhau.

Bài học thuộc chương **Dữ liệu địa lý** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung đi từ hệ tọa độ WGS-84, thứ tự latitude/longitude, các dạng biểu diễn điểm, GeoJSON và WKT đến mapping, indexing, truy vấn khoảng cách, bounding box và quan hệ hình học. Bài thực hành xây index địa điểm có tọa độ cửa hàng và vùng phục vụ, sau đó truy vấn bằng REST API, Java API Client và Spring Data Elasticsearch.

Một lỗi rất phổ biến là đảo thứ tự tọa độ: ứng dụng thường biểu diễn điểm theo `latitude, longitude`, trong khi GeoJSON, WKT và mảng tọa độ của Elasticsearch dùng `longitude, latitude`. Hãy xác định rõ định dạng ở từng biên dữ liệu trước khi lập chỉ mục.

## 1. Khi nào dùng geo_point, khi nào dùng geo_shape?

Hai kiểu mapping phục vụ hai dạng dữ liệu khác nhau:

| Tiêu chí | `geo_point` | `geo_shape` |
| --- | --- | --- |
| Dữ liệu | Một điểm hoặc một mảng điểm | Điểm, đường, polygon, multipolygon, geometry collection, envelope |
| Ví dụ | Vị trí cửa hàng, thiết bị, tài xế | Ranh giới quận, vùng giao hàng, tuyến đường, khu vực cấm |
| Truy vấn thường gặp | Khoảng cách, bounding box, sort theo khoảng cách | Giao nhau, nằm trong, chứa, bounding box, khoảng cách |
| Cấu trúc đầu vào | Object, array, string, GeoJSON, WKT, geohash | GeoJSON hoặc WKT |
| Phân tích | Distance, geo grid, sort khoảng cách, geo line | Geo grid và spatial relation trên hình học |
| Chi phí dữ liệu | Thường nhẹ hơn cho điểm đơn | Phụ thuộc số đỉnh và độ phức tạp hình học |

Ví dụ:

- Tìm cửa hàng trong bán kính 2 km quanh khách hàng: dùng `geo_point`.
- Sắp xếp cửa hàng từ gần đến xa: dùng `geo_point`.
- Kiểm tra điểm giao hàng nằm trong polygon vùng phục vụ: dùng `geo_shape` cho polygon; có thể truy vấn điểm `geo_point` bằng `geo_shape` query.
- Tìm những khu vực giao hàng giao nhau với một vùng quy hoạch: dùng `geo_shape`.
- Lưu một tuyến xe hoặc ranh giới khu vực: dùng `geo_shape`.

Nếu dữ liệu chỉ gồm tọa độ điểm, `geo_point` thường là lựa chọn tự nhiên. `geo_shape` cũng có thể lưu Point, nhưng chỉ nên chọn khi cần mô hình hình học thống nhất hoặc cần các shape phức tạp.

### 1.1. Mô hình dữ liệu địa lý

~~~mermaid
flowchart TD
    A["Dữ liệu nguồn"] --> B{"Loại hình học?"}
    B -->|Tọa độ điểm| C["geo_point"]
    B -->|Đường / vùng / đa giác| D["geo_shape"]
    C --> E["geo_distance / geo_bounding_box"]
    C --> F["Sort theo khoảng cách / geo grid"]
    D --> G["geo_shape relation"]
    D --> H["geo_distance / geo grid"]
    E --> I["Search results"]
    F --> I
    G --> I
    H --> I
~~~

## 2. Hệ tọa độ và thứ tự latitude, longitude

Elasticsearch dùng hệ tọa độ địa lý **WGS-84** cho `geo_point` và `geo_shape`. Một điểm được xác định bằng:

- Latitude (vĩ độ): khoảng từ -90 đến 90 độ.
- Longitude (kinh độ): khoảng từ -180 đến 180 độ.

Latitude cho biết vị trí theo hướng bắc/nam; longitude cho biết vị trí theo hướng đông/tây.

### 2.1. Quy tắc thứ tự tọa độ

Hãy phân biệt hai quy ước:

| Dạng dữ liệu | Thứ tự |
| --- | --- |
| Object có key | `lat` và `lon` theo tên key |
| String tiện dụng của geo_point | `"lat,lon"` |
| Array tọa độ | `[lon, lat]` |
| GeoJSON | `[longitude, latitude]` |
| WKT | `POINT(longitude latitude)` |
| Geohash | Chuỗi geohash đã mã hóa cả hai tọa độ |

Ví dụ một điểm minh họa ở Thành phố Hồ Chí Minh:

~~~json
{
  "lat": 10.7769,
  "lon": 106.7009
}
~~~

Các dạng tương đương:

~~~json
{
  "location_object": {
    "lat": 10.7769,
    "lon": 106.7009
  },
  "location_array": [106.7009, 10.7769],
  "location_string": "10.7769,106.7009",
  "location_geojson": {
    "type": "Point",
    "coordinates": [106.7009, 10.7769]
  },
  "location_wkt": "POINT (106.7009 10.7769)"
}
~~~

Đây là các dạng biểu diễn minh họa cho cùng một vị trí. Trong document thật, hãy dùng một field `location` với đúng một dạng đầu vào, không lưu cả năm field như trên trừ khi có mục đích lưu raw payload.

### 2.2. Vì sao đảo tọa độ nguy hiểm?

Nếu gửi `[10.7769, 106.7009]` cho Elasticsearch, hệ thống hiểu:

- Longitude = 10.7769.
- Latitude = 106.7009.

Latitude vượt quá 90 nên dữ liệu có thể bị từ chối theo mặc định. Tuy nhiên, ở một số khu vực, cả hai số đều nằm trong khoảng hợp lệ; khi đảo tọa độ, document vẫn được index nhưng nằm ở một vị trí hoàn toàn khác.

Đừng dựa vào việc Elasticsearch luôn phát hiện tọa độ bị đảo. Hãy:

1. Quy định một quy ước đầu vào cho API.
2. Dùng tên thuộc tính rõ ràng như `latitude` và `longitude` trong DTO.
3. Chuyển đổi sang GeoJSON/array đúng thứ tự tại một lớp mapping duy nhất.
4. Kiểm tra phạm vi tọa độ trước khi gửi bulk request.
5. Viết test với một điểm đã biết để phát hiện đảo trục.

### 2.3. Hệ tọa độ khác WGS-84

Dữ liệu GIS có thể đến từ UTM, VN-2000 hoặc một hệ tọa độ chiếu khác. Không thể gửi trực tiếp các cặp tọa độ đó vào `geo_point` hay `geo_shape` rồi mong Elasticsearch tự chuyển hệ quy chiếu.

Hãy chuyển dữ liệu về WGS-84 longitude/latitude ở tầng ETL hoặc ứng dụng trước khi index. Lưu metadata về CRS nguồn nếu cần kiểm toán hoặc chuyển đổi lại. Không chỉ đổi tên hai trường X/Y thành lon/lat; phải thực hiện phép biến đổi tọa độ phù hợp với datum và zone.

## 3. Mapping geo_point

Để tìm kiếm theo vị trí, field cần được khai báo tường minh là `geo_point`:

~~~http
PUT /places-geo-point-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": { "type": "keyword" },
      "city": { "type": "keyword" },
      "location": { "type": "geo_point" }
    }
  }
}
~~~

Khi mapping đã tồn tại, Elasticsearch có thể lập chỉ mục tọa độ và hỗ trợ truy vấn không gian, sort khoảng cách, aggregation địa lý và script. Không nên để field tọa độ bị dynamic mapping thành object thông thường nếu ứng dụng cần geo query.

### 3.1. Sáu dạng đầu vào geo_point

Elasticsearch hỗ trợ các cách biểu diễn sau:

**Object có lat/lon**

~~~json
{
  "location": {
    "lat": 10.7769,
    "lon": 106.7009
  }
}
~~~

**Array [lon, lat]**

~~~json
{
  "location": [106.7009, 10.7769]
}
~~~

**String "lat,lon"**

~~~json
{
  "location": "10.7769,106.7009"
}
~~~

**GeoJSON Point**

~~~json
{
  "location": {
    "type": "Point",
    "coordinates": [106.7009, 10.7769]
  }
}
~~~

**WKT POINT**

~~~json
{
  "location": "POINT (106.7009 10.7769)"
}
~~~

**Geohash**

~~~json
{
  "location": "w3gv7"
}
~~~

Geohash là chuỗi Base32 mã hóa các bit latitude/longitude xen kẽ. Chuỗi càng dài thì ô địa lý càng nhỏ và độ chính xác càng cao. Elasticsearch chỉ dùng tối đa 12 ký tự đầu cho mục đích index; thêm ký tự sau giới hạn đó không làm tăng độ chính xác.

Trong API công khai, nên chọn một định dạng chuẩn, thường là object `{lat, lon}` hoặc GeoJSON, để giảm nguy cơ nhầm thứ tự. Các dạng tiện dụng khác hữu ích khi nhập dữ liệu cũ hoặc tích hợp nguồn ngoài.

### 3.2. Một document có nhiều điểm

Một field `geo_point` có thể nhận nhiều điểm:

~~~json
{
  "name": "Đơn hàng có nhiều điểm giao nhận",
  "locations": [
    { "lat": 10.7769, "lon": 106.7009 },
    { "lat": 10.7810, "lon": 106.6950 }
  ]
}
~~~

Khai báo mapping:

~~~json
{
  "properties": {
    "locations": {
      "type": "geo_point"
    }
  }
}
~~~

Khi truy vấn khoảng cách, document được xem là khớp nếu ít nhất một trong các điểm thỏa điều kiện. Với sort theo khoảng cách trên field nhiều điểm, cần xác định `mode` phù hợp (ví dụ `min` để lấy điểm gần nhất).

### 3.3. Các mapping parameter của geo_point

| Parameter | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `ignore_malformed` | `false` | Từ chối document có tọa độ sai; nếu bật, tọa độ hợp lệ về cú pháp nhưng ngoài phạm vi có thể được chuẩn hóa về phạm vi hợp lệ |
| `ignore_z_value` | `true` | Chấp nhận điểm 3 chiều trong source nhưng chỉ index lat/lon; nếu `false`, dữ liệu có hơn hai chiều bị từ chối |
| `index` | `true` | Bật cấu trúc index để truy vấn nhanh; nếu `false`, field vẫn có thể được query qua doc values nhưng chậm hơn |
| `null_value` | Không có | Thay thế giá trị `null` tường minh bằng một tọa độ cấu hình; mặc định `null` được xem như field thiếu |

Ví dụ:

~~~json
{
  "properties": {
    "location": {
      "type": "geo_point",
      "ignore_malformed": false,
      "ignore_z_value": false,
      "index": true
    }
  }
}
~~~

`ignore_malformed: true` có hành vi đặc biệt với tọa độ ngoài phạm vi: Elasticsearch có thể chuẩn hóa giá trị để index. Source vẫn có thể giữ giá trị gốc, trong khi giá trị đã index được chuẩn hóa. Điều này dễ làm source và kết quả truy vấn gây nhầm lẫn.

Trong hệ thống nghiệp vụ, nên validate tọa độ trước khi index và để mặc định từ chối dữ liệu sai. Chỉ bật `ignore_malformed` khi có chính sách xử lý rõ ràng và có thể theo dõi số document bị bỏ qua/chuẩn hóa.

## 4. Mapping geo_shape

`geo_shape` dùng cho hình học địa lý phức tạp. Field phải được khai báo tường minh:

~~~http
PUT /service-zones-geo-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "zone_id": { "type": "keyword" },
      "name": { "type": "keyword" },
      "geometry": { "type": "geo_shape" }
    }
  }
}
~~~

`geo_shape` nhận dữ liệu theo **GeoJSON** hoặc **Well-Known Text (WKT)**. Elasticsearch dùng hệ tọa độ WGS-84 và thứ tự longitude, latitude cho mảng tọa độ.

### 4.1. Các geometry được hỗ trợ

| GeoJSON | WKT | Mục đích |
| --- | --- | --- |
| `Point` | `POINT` | Một vị trí |
| `LineString` | `LINESTRING` | Tuyến gồm ít nhất hai điểm |
| `Polygon` | `POLYGON` | Vùng có đường biên khép kín, có thể có lỗ |
| `MultiPoint` | `MULTIPOINT` | Tập điểm rời rạc |
| `MultiLineString` | `MULTILINESTRING` | Nhiều tuyến độc lập |
| `MultiPolygon` | `MULTIPOLYGON` | Nhiều vùng polygon |
| `GeometryCollection` | `GEOMETRYCOLLECTION` | Tập hợp nhiều loại geometry |
| `envelope` | `BBOX` | Hình chữ nhật theo hai góc đối diện |

Mọi GeoJSON geometry đều có `type`. Các geometry dựa trên tọa độ dùng `coordinates`; riêng `GeometryCollection` dùng mảng `geometries` chứa các geometry thành phần, không dùng `coordinates` như một polygon.

### 4.2. Point

~~~json
{
  "geometry": {
    "type": "Point",
    "coordinates": [106.7009, 10.7769]
  }
}
~~~

WKT tương đương:

~~~json
{
  "geometry": "POINT (106.7009 10.7769)"
}
~~~

### 4.3. LineString

LineString cần ít nhất hai tọa độ:

~~~json
{
  "geometry": {
    "type": "LineString",
    "coordinates": [
      [106.7009, 10.7769],
      [106.7050, 10.7800],
      [106.7100, 10.7830]
    ]
  }
}
~~~

WKT:

~~~json
{
  "geometry": "LINESTRING (106.7009 10.7769, 106.7050 10.7800, 106.7100 10.7830)"
}
~~~

Hai điểm tạo đoạn thẳng; nhiều điểm tạo tuyến gấp khúc. Elasticsearch lưu hình học để truy vấn quan hệ không gian, không tự suy ra tuyến đường giao thông hợp lệ hay thời gian di chuyển.

### 4.4. Polygon và vòng khép kín

Polygon GeoJSON có mảng vòng:

- Vòng đầu tiên là outer ring.
- Các vòng tiếp theo là inner rings (lỗ bên trong polygon).
- Điểm đầu và điểm cuối của mỗi vòng phải trùng nhau.
- Polygon có ít nhất bốn tọa độ trong một vòng đơn giản: ba đỉnh và điểm đóng vòng lặp lại.

Ví dụ:

~~~json
{
  "geometry": {
    "type": "Polygon",
    "coordinates": [
      [
        [106.6900, 10.7700],
        [106.7200, 10.7700],
        [106.7200, 10.7900],
        [106.6900, 10.7900],
        [106.6900, 10.7700]
      ]
    ]
  }
}
~~~

Polygon có lỗ:

~~~json
{
  "geometry": {
    "type": "Polygon",
    "coordinates": [
      [
        [106.6800, 10.7600],
        [106.7400, 10.7600],
        [106.7400, 10.8100],
        [106.6800, 10.8100],
        [106.6800, 10.7600]
      ],
      [
        [106.7000, 10.7800],
        [106.7100, 10.7800],
        [106.7100, 10.7900],
        [106.7000, 10.7900],
        [106.7000, 10.7800]
      ]
    ]
  }
}
~~~

Vòng thứ hai là lỗ bên trong polygon. Hãy xác minh thứ tự vòng và topology bằng công cụ GIS trước khi index dữ liệu lớn.

### 4.5. MultiPolygon, MultiLineString và GeometryCollection

MultiPolygon dùng khi một đối tượng gồm nhiều vùng rời nhau:

~~~json
{
  "geometry": {
    "type": "MultiPolygon",
    "coordinates": [
      [
        [
          [106.68, 10.76],
          [106.70, 10.76],
          [106.70, 10.78],
          [106.68, 10.78],
          [106.68, 10.76]
        ]
      ],
      [
        [
          [106.72, 10.78],
          [106.74, 10.78],
          [106.74, 10.80],
          [106.72, 10.80],
          [106.72, 10.78]
        ]
      ]
    ]
  }
}
~~~

MultiLineString lưu nhiều tuyến:

~~~json
{
  "geometry": {
    "type": "MultiLineString",
    "coordinates": [
      [[106.69, 10.77], [106.70, 10.78]],
      [[106.72, 10.79], [106.73, 10.80]]
    ]
  }
}
~~~

GeometryCollection cho phép trộn nhiều loại hình học:

~~~json
{
  "geometry": {
    "type": "GeometryCollection",
    "geometries": [
      {
        "type": "Point",
        "coordinates": [106.7009, 10.7769]
      },
      {
        "type": "LineString",
        "coordinates": [
          [106.7009, 10.7769],
          [106.7050, 10.7800]
        ]
      }
    ]
  }
}
~~~

Chỉ dùng collection khi nghiệp vụ thật sự cần một field chứa nhiều geometry type. Nếu cần truy vấn, phân quyền hoặc vòng đời dữ liệu khác nhau, các geometry riêng biệt thường dễ quản lý hơn.

### 4.6. Envelope

Envelope biểu diễn hình chữ nhật bằng hai góc:

~~~json
{
  "geometry": {
    "type": "envelope",
    "coordinates": [
      [106.7400, 10.8100],
      [106.6800, 10.7600]
    ]
  }
}
~~~

Hai điểm lần lượt là góc trên bên trái và góc dưới bên phải theo quy ước longitude/latitude của GeoJSON.

### 4.7. WKT

WKT phù hợp khi nguồn dữ liệu đã có chuỗi geometry:

~~~json
{
  "geometry": "POLYGON ((106.69 10.77, 106.72 10.77, 106.72 10.79, 106.69 10.79, 106.69 10.77))"
}
~~~

WKT của Elasticsearch dùng thứ tự X/Y tương ứng longitude/latitude. Không truyền latitude trước longitude theo thói quen đọc tọa độ.

## 5. Polygon orientation và các mapping parameter của geo_shape

Polygon có hướng của các đỉnh. Elasticsearch dùng hướng để xác định cách diễn giải polygon, đặc biệt khi polygon đi qua đường đổi ngày quốc tế.

### 5.1. orientation

Hai hướng cơ bản:

| Giá trị | Hướng | Tên tương đương |
| --- | --- | --- |
| `RIGHT` | Ngược chiều kim đồng hồ | `right`, `counterclockwise`, `ccw` |
| `LEFT` | Cùng chiều kim đồng hồ | `left`, `clockwise`, `cw` |

Mapping `orientation` đặt mặc định cho polygon WKT. GeoJSON theo mặc định dùng orientation `RIGHT` theo quy tắc GeoJSON, bất kể mapping `orientation`; có thể ghi đè orientation ở từng document khi cần.

Đối với polygon thông thường không đi qua đường đổi ngày, orientation thường không ảnh hưởng kết quả. Với polygon có kinh độ trải rộng từ 180 độ trở lên, orientation có thể ảnh hưởng việc Elasticsearch hiểu polygon có đi qua đường đổi ngày hay không. Hãy dùng dữ liệu đã được chuẩn hóa bởi GIS library thay vì tự đoán hướng.

### 5.2. Các parameter của geo_shape

| Parameter | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `orientation` | `RIGHT` | Hướng mặc định cho polygon WKT |
| `ignore_malformed` | `false` | Bỏ qua shape sai định dạng khi bật; mặc định từ chối document |
| `ignore_z_value` | `true` | Chấp nhận tọa độ ba chiều nhưng chỉ index hai chiều đầu theo lat/lon |
| `coerce` | `false` | Nếu bật, tự đóng vòng polygon chưa khép kín |
| `index` | `true` | Bật cấu trúc index để truy vấn nhanh |
| `doc_values` | `true` | Lưu dữ liệu dạng cột để hỗ trợ aggregation/script |

Ví dụ:

~~~json
{
  "properties": {
    "service_area": {
      "type": "geo_shape",
      "orientation": "right",
      "ignore_malformed": false,
      "ignore_z_value": false,
      "coerce": false,
      "index": true,
      "doc_values": true
    }
  }
}
~~~

`coerce: true` có thể tự đóng linear ring chưa khép kín, nhưng không thay thế việc xác thực topology polygon. Nó không sửa mọi lỗi hình học như self-intersection, vòng lồng sai hoặc dữ liệu CRS không đúng.

### 5.3. Cách Elasticsearch index geo_shape

Elasticsearch phân rã hình học thành lưới tam giác và index các phần tử hình học trong cấu trúc BKD. Chi phí xử lý polygon/multipolygon phụ thuộc đáng kể vào số lượng đỉnh. Một polygon có hàng trăm nghìn vertex có thể tốn thời gian index và truy vấn hơn nhiều polygon đơn giản.

Vì vậy:

- Simplify geometry ở độ phân giải phù hợp với nghiệp vụ trước khi index.
- Không lưu chi tiết centimet nếu ứng dụng chỉ cần vùng cấp quận.
- Tránh duplicate vertex và ring không hợp lệ.
- Tách geometry rất lớn thành các phần có quản lý nếu cần.
- Benchmark query với hình học có kích thước thực tế.

## 6. So sánh geo_point và geo_shape trong thực tế

| Bài toán | Kiểu phù hợp | Lý do |
| --- | --- | --- |
| Cửa hàng có một tọa độ | `geo_point` | Tìm gần, sort khoảng cách đơn giản |
| Tài xế gửi GPS nhiều lần | Mảng `geo_point` hoặc mô hình track riêng | Nhiều vị trí theo thời gian |
| Khu vực giao hàng | `geo_shape` Polygon/MultiPolygon | Kiểm tra điểm nằm trong vùng |
| Tuyến xe buýt | `geo_shape` LineString | Truy vấn giao cắt tuyến |
| Quận/huyện | `geo_shape` Polygon | Truy vấn vùng và giao nhau |
| Vị trí một cảm biến | `geo_point` | Dữ liệu điểm đơn |
| Một đối tượng chỉ có điểm nhưng cần query shape relation | `geo_point` vẫn có thể được dùng với `geo_shape` query | Query geometry có thể so với field geo_point |

Một document có thể chứa cả hai:

~~~json
{
  "name": "Kho trung chuyển",
  "location": {
    "lat": 10.7769,
    "lon": 106.7009
  },
  "service_area": {
    "type": "Polygon",
    "coordinates": [
      [
        [106.69, 10.77],
        [106.72, 10.77],
        [106.72, 10.79],
        [106.69, 10.79],
        [106.69, 10.77]
      ]
    ]
  }
}
~~~

`location` là vị trí đại diện của kho; `service_area` là vùng kho có thể phục vụ. Hai field có ý nghĩa khác nhau và không nên gộp thành một geometry nếu ứng dụng cần tìm kiếm theo cả hai.

## 7. Các truy vấn địa lý cơ bản

Geo query thường được đặt trong `bool.filter` khi mục tiêu là giới hạn tập document theo vị trí, không phải cộng điểm relevance.

### 7.1. geo_distance

Tìm document có điểm nằm trong một bán kính:

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        {
          "geo_distance": {
            "distance": "2km",
            "distance_type": "arc",
            "location": {
              "lat": 10.7769,
              "lon": 106.7009
            }
          }
        }
      ]
    }
  }
}
~~~

`distance` có thể dùng các đơn vị như `m`, `km`, `mi`, `yd`. `distance_type`:

- `arc` (mặc định): tính theo cung trên bề mặt trái đất, phù hợp cho khoảng cách địa lý thông thường.
- `plane`: nhanh hơn trong một số trường hợp nhưng kém chính xác trên khoảng cách dài và gần hai cực.

Query có thể dùng với `geo_point` và `geo_shape`. Với document có nhiều điểm, document khớp nếu ít nhất một điểm nằm trong bán kính.

### 7.2. geo_bounding_box

Tìm document có geometry giao với hình chữ nhật:

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "query": {
    "geo_bounding_box": {
      "location": {
        "top_left": {
          "lat": 10.7900,
          "lon": 106.6900
        },
        "bottom_right": {
          "lat": 10.7700,
          "lon": 106.7200
        }
      }
    }
  }
}
~~~

Bounding box cũng có thể dùng với `geo_shape`. Nó phù hợp khi UI có viewport bản đồ và backend cần lấy các document nằm trong khung nhìn hiện tại.

### 7.3. geo_shape query

`geo_shape` query so sánh geometry đã index với một query geometry. Ví dụ tìm vùng phục vụ giao với một polygon:

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "query": {
    "geo_shape": {
      "service_area": {
        "shape": {
          "type": "Polygon",
          "coordinates": [
            [
              [106.6950, 10.7720],
              [106.7100, 10.7720],
              [106.7100, 10.7850],
              [106.6950, 10.7850],
              [106.6950, 10.7720]
            ]
          ]
        },
        "relation": "intersects"
      }
    }
  }
}
~~~

Query shape có thể được gửi inline như ví dụ, hoặc tham chiếu tới shape đã được index trong một index khác bằng `indexed_shape` với `index`, `id`, `path` và `routing` nếu cần.

### 7.4. Spatial relation

Các relation so sánh **geometry trong document** với **query geometry**:

| Relation | Điều kiện |
| --- | --- |
| `INTERSECTS` | Hai geometry có ít nhất một điểm chung; là mặc định |
| `DISJOINT` | Hai geometry không có điểm chung |
| `WITHIN` | Geometry được index nằm hoàn toàn trong query geometry |
| `CONTAINS` | Geometry được index chứa toàn bộ query geometry |

~~~mermaid
flowchart TD
    A["Indexed geometry"] --> B{"So với query geometry"}
    B --> C["INTERSECTS: có phần chung"]
    B --> D["DISJOINT: không có phần chung"]
    B --> E["WITHIN: indexed nằm trong query"]
    B --> F["CONTAINS: indexed bao query"]
~~~

Ví dụ dùng `within` để tìm vùng phục vụ nằm hoàn toàn trong vùng quy hoạch:

~~~json
{
  "query": {
    "geo_shape": {
      "service_area": {
        "shape": {
          "type": "envelope",
          "coordinates": [
            [106.7500, 10.8200],
            [106.6700, 10.7400]
          ]
        },
        "relation": "within"
      }
    }
  }
}
~~~

Lưu ý:

- `WITHIN` không hỗ trợ line geometry.
- `WITHIN` và `CONTAINS` được đánh giá trên hình học 2D longitude/latitude.
- Các relation không phải phép đo khoảng cách cung lớn trên ellipsoid.
- Nếu cần khoảng cách thực trên bề mặt trái đất, dùng `geo_distance`.
- Nếu cần semantics OGC nghiêm ngặt, hãy kiểm thử geometry và relation trên phiên bản triển khai.

### 7.5. geo_polygon và lựa chọn cho code mới

Elasticsearch có `geo_polygon` query để tìm điểm hoặc shape giao với polygon. Tuy nhiên, Geo Polygon query trong Java API Client đã được đánh dấu deprecated từ 7.12 và khuyến nghị dùng `geo_shape` query. Với code mới, `geo_shape` có thể mô tả polygon rõ ràng và hỗ trợ relation linh hoạt hơn.

## 8. Sort theo khoảng cách

Một trang “cửa hàng gần tôi nhất” thường cần sort:

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km",
        "distance_type": "arc",
        "mode": "min"
      }
    }
  ]
}
~~~

Các tùy chọn:

- `order: asc`: gần trước, xa sau.
- `unit`: đơn vị khoảng cách trong sort value.
- `distance_type`: cách tính khoảng cách.
- `mode`: cách chọn khoảng cách khi một document có nhiều điểm; `min` thường dùng để lấy điểm gần nhất.

Có thể kết hợp filter theo category, trạng thái hoạt động hoặc quyền truy cập trong `bool.filter`, rồi sort theo khoảng cách.

## 9. Geo aggregation

Sau khi mapping đúng, Elasticsearch có thể tổng hợp dữ liệu theo vị trí:

- `geo_distance`: nhóm điểm theo các khoảng cách từ tâm.
- `geohash_grid`: chia không gian theo geohash.
- `geotile_grid`: chia theo tile bản đồ Web Mercator, hữu ích cho map visualization.
- `geohex_grid`: chia theo ô H3/hexagonal grid.
- `geo_bounds`: tính bounding box bao phủ các điểm.
- `geo_centroid`: tính tâm địa lý.
- `geo_line`: tạo đường đi từ các điểm theo thứ tự sort.

Ví dụ geotile grid:

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "places_by_tile": {
      "geotile_grid": {
        "field": "location",
        "precision": 8
      }
    }
  }
}
~~~

`precision` càng cao thì tile càng nhỏ và bucket càng nhiều. Hãy giới hạn precision, filter theo viewport hoặc khoảng thời gian và kiểm soát số bucket để tránh aggregation quá lớn.

## 10. Mapping và indexing: ví dụ kết hợp điểm và vùng

Tạo index có cả tọa độ cửa hàng và polygon vùng phục vụ:

~~~http
PUT /places-geo-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": { "type": "keyword" },
      "city": { "type": "keyword" },
      "category": { "type": "keyword" },
      "active": { "type": "boolean" },
      "location": { "type": "geo_point" },
      "service_area": {
        "type": "geo_shape",
        "orientation": "right"
      }
    }
  }
}
~~~

Index một cửa hàng:

~~~http
PUT /places-geo-lab/_doc/store-1?refresh=true
Content-Type: application/json

{
  "name": "Store A",
  "city": "Ho Chi Minh City",
  "category": "grocery",
  "active": true,
  "location": {
    "lat": 10.7769,
    "lon": 106.7009
  },
  "service_area": {
    "type": "Polygon",
    "coordinates": [
      [
        [106.6900, 10.7700],
        [106.7200, 10.7700],
        [106.7200, 10.7900],
        [106.6900, 10.7900],
        [106.6900, 10.7700]
      ]
    ]
  }
}
~~~

Index cửa hàng thứ hai bằng array `[lon, lat]`:

~~~http
PUT /places-geo-lab/_doc/store-2?refresh=true
Content-Type: application/json

{
  "name": "Store B",
  "city": "Ho Chi Minh City",
  "category": "pharmacy",
  "active": true,
  "location": [106.7250, 10.7850],
  "service_area": {
    "type": "Polygon",
    "coordinates": [
      [
        [106.7200, 10.7800],
        [106.7400, 10.7800],
        [106.7400, 10.8000],
        [106.7200, 10.8000],
        [106.7200, 10.7800]
      ]
    ]
  }
}
~~~

Index cửa hàng thứ ba bằng string `lat,lon`:

~~~http
PUT /places-geo-lab/_doc/store-3?refresh=true
Content-Type: application/json

{
  "name": "Store C",
  "city": "Ho Chi Minh City",
  "category": "grocery",
  "active": true,
  "location": "10.7650,106.6850",
  "service_area": {
    "type": "Polygon",
    "coordinates": [
      [
        [106.6800, 10.7600],
        [106.7000, 10.7600],
        [106.7000, 10.7800],
        [106.6800, 10.7800],
        [106.6800, 10.7600]
      ]
    ]
  }
}
~~~

Các cửa hàng và vùng phục vụ là dữ liệu lab minh họa. Khi chạy bài, hãy giữ nguyên quy ước tọa độ và dùng cùng một hệ quy chiếu.

## 11. Lab truy vấn geo_point và geo_shape

### Bước 1. Xác minh mapping

~~~http
GET /places-geo-lab/_mapping
~~~

Kiểm tra:

- `location.type` là `geo_point`.
- `service_area.type` là `geo_shape`.
- Không có field địa lý bị dynamic mapping thành object thường.

### Bước 2. Tìm cửa hàng trong bán kính

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        { "term": { "active": true } },
        {
          "geo_distance": {
            "distance": "1km",
            "location": {
              "lat": 10.7769,
              "lon": 106.7009
            }
          }
        }
      ]
    }
  }
}
~~~

Quan sát cửa hàng được tìm thấy trong bán kính 1 km từ điểm trung tâm. Thay đổi bán kính thành `2km`, `5km` và so sánh số hit.

### Bước 3. Tìm trong bounding box

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "query": {
    "geo_bounding_box": {
      "location": {
        "top_left": {
          "lat": 10.7900,
          "lon": 106.6900
        },
        "bottom_right": {
          "lat": 10.7700,
          "lon": 106.7200
        }
      }
    }
  }
}
~~~

So sánh bounding box với bán kính. Bounding box là hình chữ nhật; geo_distance là vùng tròn theo khoảng cách. Hai truy vấn không nhất thiết trả cùng tập document.

### Bước 4. Sort cửa hàng gần nhất

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "query": {
    "term": {
      "active": true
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
        "unit": "km",
        "distance_type": "arc"
      }
    }
  ]
}
~~~

Kiểm tra thứ tự hit và trường `sort` trong mỗi hit. Sort distance có thể kết hợp với các sort key khác; thứ tự sort khai báo quyết định mức ưu tiên.

### Bước 5. Tìm vùng phục vụ giao với polygon truy vấn

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "query": {
    "geo_shape": {
      "service_area": {
        "shape": {
          "type": "Polygon",
          "coordinates": [
            [
              [106.6950, 10.7720],
              [106.7100, 10.7720],
              [106.7100, 10.7850],
              [106.6950, 10.7850],
              [106.6950, 10.7720]
            ]
          ]
        },
        "relation": "intersects"
      }
    }
  }
}
~~~

Thử thay relation thành `within`, `contains` và `disjoint`. Đọc relation theo hướng geometry được index so với query shape; không suy luận chỉ từ tên relation.

### Bước 6. Kiểm tra điểm có nằm trong một vùng không

Có thể dùng `geo_shape` query trên field `location` kiểu `geo_point`:

~~~http
GET /places-geo-lab/_search
Content-Type: application/json

{
  "query": {
    "geo_shape": {
      "location": {
        "shape": {
          "type": "envelope",
          "coordinates": [
            [106.7200, 10.7900],
            [106.6900, 10.7700]
          ]
        },
        "relation": "intersects"
      }
    }
  }
}
~~~

Đây là cách kiểm tra point field giao với một hình học truy vấn. Nếu nghiệp vụ là kiểm tra vùng phục vụ, hãy chọn đúng field polygon thay vì dùng tọa độ đại diện của cửa hàng.

### Bước 7. Thử geometry sai

Tạo một document với polygon không khép kín khi `coerce=false` hoặc một tọa độ sai. Quan sát lỗi indexing. Sau đó bật `coerce` hoặc `ignore_malformed` trong index thử nghiệm và so sánh hành vi.

Không bật bỏ qua lỗi một cách mặc định trong production. Hãy kiểm tra `_ignored`, log ingest và thống kê lỗi để tránh âm thầm mất dữ liệu địa lý.

## 12. Tích hợp Java API Client

Java API Client có kiểu `GeoLocation` để biểu diễn vị trí cho query. Ví dụ `geo_distance` với tọa độ dạng lat/lon:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.GeoLocation;
import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import co.elastic.clients.elasticsearch.core.SearchResponse;

GeoLocation center = GeoLocation.of(g -> g
    .latlon(p -> p
        .lat(10.7769)
        .lon(106.7009)
    )
);

Query nearby = Query.of(q -> q
    .geoDistance(g -> g
        .field("location")
        .distance("2km")
        .location(center)
    )
);

SearchResponse<PlaceDocument> response = client.search(s -> s
        .index("places-geo-lab")
        .query(nearby)
        .size(20),
    PlaceDocument.class
);
~~~

`GeoLocation.latlon` dùng tên field tường minh nên giảm nguy cơ đảo thứ tự. Nếu dùng `GeoLocation.coords`, danh sách tọa độ phải theo `[lon, lat]`.

### 12.1. Java domain model

~~~java
public record PlaceDocument(
    String name,
    String city,
    String category,
    Boolean active,
    GeoLocation location
) {}
~~~

Đối với lưu document, ứng dụng có thể dùng object `{lat, lon}` hoặc GeoJSON theo mapping đã thống nhất. Kiểu `GeoLocation` của Java API Client được thiết kế cho các query/request geo; nếu dùng nó trong domain model, kiểm tra serializer và schema JSON thực tế với client version đang cài.

### 12.2. geo_shape query

Với geometry phức tạp, REST JSON thường là cách rõ nhất để biểu diễn GeoJSON. Java API Client cũng có `GeoShapeQuery` và `GeoShapeFieldQuery` builder; tên overload phụ thuộc phiên bản generated client.

Quy trình:

1. Tạo `GeoShapeQuery` cho field `service_area`.
2. Tạo inline shape hoặc tham chiếu indexed shape.
3. Chọn `ShapeRelation` như `Intersects`, `Within`, `Contains` hoặc `Disjoint`.
4. Đặt query trong filter context nếu chỉ cần lọc.

Hãy kiểm tra generated API của đúng phiên bản dependency thay vì sao chép builder từ Java Transport Client cũ; Java Transport Client đã deprecated.

## 13. Spring Data Elasticsearch

Spring Data Elasticsearch hỗ trợ kiểu địa lý trong object mapping:

- `GeoPoint` được ánh xạ thành `geo_point`.
- `Point`/`GeoPoint` được chuyển thành cặp lat/lon.
- Các kiểu GeoJSON như `GeoJsonPoint`, `GeoJsonLineString`, `GeoJsonPolygon`, `GeoJsonMultiPolygon` và `GeoJsonGeometryCollection` được ánh xạ theo GeoJSON; field tương ứng được tạo mapping `geo_shape`.

Ví dụ domain model:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.core.geo.GeoPoint;
import org.springframework.data.elasticsearch.core.geo.GeoJsonPolygon;

@Document(indexName = "places-geo-lab")
public class Place {
    @Id
    private String id;

    private String name;

    private String city;

    private GeoPoint location;

    private GeoJsonPolygon serviceArea;
}
~~~

Tên field Java có thể được ánh xạ theo naming strategy của ứng dụng. Nếu REST mapping dùng `service_area`, hãy cấu hình `@Field(name = "service_area")` hoặc naming strategy tương ứng để tránh tạo nhầm field `serviceArea`.

### 13.1. Tạo GeoPoint

Spring Data `GeoPoint` biểu diễn một vị trí địa lý bằng latitude và longitude. Khi khởi tạo, truyền theo thứ tự constructor mà API của phiên bản đang dùng định nghĩa; khi serialize, Spring Data chuyển thành object `lat`/`lon`.

~~~java
GeoPoint point = new GeoPoint(10.7769, 106.7009);
~~~

Không chuyển object này thành array `[lat, lon]` bằng tay. Nếu tự tạo GeoJSON array, thứ tự phải là `[lon, lat]`.

### 13.2. GeoJSON geometry

Spring Data có các lớp GeoJSON để mô tả point, line, polygon và multi-geometry. Ví dụ:

~~~java
import org.springframework.data.elasticsearch.core.geo.GeoJsonPoint;

GeoJsonPoint point = GeoJsonPoint.of(106.7009, 10.7769);
~~~

Với GeoJSON, constructor/factory thường nhận các tọa độ theo thứ tự X/Y, tức longitude rồi latitude. Kiểm tra JavaDoc của class cụ thể trước khi khởi tạo polygon hoặc geometry phức tạp.

### 13.3. Query bằng Spring Data

Spring Data Elasticsearch hỗ trợ query địa lý qua `Criteria`, `CriteriaQuery`, `NativeQuery` và `ElasticsearchOperations` tùy loại truy vấn và phiên bản. Với truy vấn khoảng cách hoặc bounding box đơn giản, có thể dùng API Criteria được hỗ trợ trong phiên bản đang dùng.

Với `geo_shape` relation phức tạp, inline GeoJSON hoặc indexed shape, `NativeQuery`/Java API Client thường phù hợp hơn vì giữ nguyên cấu trúc Query DSL.

Ví dụ khung gọi:

~~~java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.geoDistance(g -> g
        .field("location")
        .distance("2km")
        .location(l -> l.latlon(p -> p
            .lat(10.7769)
            .lon(106.7009)
        ))
    ))
    .withMaxResults(20)
    .build();

SearchHits<Place> hits =
    operations.search(query, Place.class);
~~~

Đây là ví dụ theo API native query hiện đại; import, builder và cách cấu hình `ElasticsearchOperations` phụ thuộc phiên bản Spring Data Elasticsearch. Kiểm tra compiler và generated client API trong dự án.

## 14. Thay đổi mapping và reindex

Kiểu field là một phần của mapping. Nếu đã tạo field `location` thành `object` hoặc `keyword`, không thể chỉ đổi trực tiếp sang `geo_point` trên index đang chứa dữ liệu như một thay đổi mapping thông thường.

Quy trình chuyển đổi:

1. Tạo index mới với mapping `geo_point` hoặc `geo_shape` đúng.
2. Chuyển đổi dữ liệu nguồn sang WGS-84 và chuẩn hóa thứ tự tọa độ.
3. Reindex hoặc ingest lại dữ liệu vào index mới.
4. Kiểm tra số document, số lỗi, mapping và một tập tọa độ mẫu.
5. Chạy các geo query đối chiếu với kết quả mong đợi.
6. Chuyển alias đọc/ghi sang index mới theo quy trình triển khai.
7. Chỉ xóa index cũ sau khi xác nhận ứng dụng hoạt động ổn định và có bản sao lưu phù hợp.

Nếu thay đổi polygon, hãy kiểm tra ring closure, orientation, holes, self-intersection và CRS trước khi reindex toàn bộ.

## 15. Hiệu năng và độ chính xác

### 15.1. Giảm độ phức tạp geometry

`geo_shape` index hình học qua quá trình tessellation. Số đỉnh càng lớn thì thời gian index và dung lượng index có thể tăng. Dữ liệu bản đồ độ phân giải cao thường cần simplify theo scale hiển thị hoặc yêu cầu nghiệp vụ.

### 15.2. Dùng filter context

Nếu điều kiện địa lý chỉ để giới hạn tập kết quả, đặt trong `bool.filter`. Kết hợp với term/range filters để giảm candidate set:

~~~json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "active": true } },
        { "term": { "category": "grocery" } },
        {
          "geo_distance": {
            "distance": "3km",
            "location": {
              "lat": 10.7769,
              "lon": 106.7009
            }
          }
        }
      ]
    }
  }
}
~~~

### 15.3. Bounding box và radius là hai vùng khác nhau

Bounding box là hình chữ nhật; radius là vùng tròn trên bề mặt trái đất. Bounding box thường hữu ích để lọc viewport bản đồ trước, sau đó geo_distance lọc chính xác hơn theo khoảng cách.

Một chiến lược có thể là:

1. Filter theo bounding box của bản đồ đang hiển thị.
2. Filter theo bán kính nghiệp vụ nếu cần.
3. Sort theo khoảng cách.
4. Giới hạn số hit và chỉ trả field UI cần.

Đừng dùng bounding box như phép thay thế chính xác cho radius.

### 15.4. Hiểu sai số và giới hạn không gian

- Dữ liệu WGS-84 cần được chuyển đổi đúng trước khi index.
- `geo_shape` spatial relations dùng mô hình 2D trên longitude/latitude; không phải mọi relation đều là geodesic.
- Với khoảng cách xa hoặc vùng gần cực, chọn phép đo phù hợp và kiểm thử.
- Polygon đi qua đường đổi ngày cần kiểm tra orientation.
- `ignore_malformed` có thể che giấu dữ liệu sai hoặc chuẩn hóa tọa độ; hãy giám sát.
- Field có nhiều geo_point có semantics khớp nếu bất kỳ điểm nào thỏa query; sort phải chọn mode phù hợp.

## 16. Lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gửi array `[lat, lon]` | Điểm bị đảo trục hoặc bị từ chối | Dùng `[lon, lat]` cho array/GeoJSON/WKT |
| Dùng string `lon,lat` cho geo_point | Elasticsearch hiểu nhầm thứ tự | String tiện dụng là `"lat,lon"` |
| Không khai báo mapping địa lý | Field có thể thành object thường | Khai báo `geo_point`/`geo_shape` trước khi index |
| Gửi UTM/VN-2000 như WGS-84 | Vị trí sai dù JSON hợp lệ | Chuyển CRS trước khi index |
| Dùng geo_point để lưu ranh giới polygon | Không thể mô hình hóa vùng | Dùng `geo_shape` |
| Polygon không đóng vòng | Indexing bị lỗi nếu không coerce | Lặp lại tọa độ đầu ở cuối |
| Quên thứ tự lon/lat trong GeoJSON | Polygon nằm sai vị trí | Dùng X=longitude, Y=latitude |
| Dùng `ignore_malformed` như cách sửa dữ liệu | Lỗi nguồn bị che giấu hoặc tọa độ bị chuẩn hóa ngoài ý muốn | Validate ở ingest và giám sát `_ignored` |
| Dùng `plane` cho khoảng cách xa | Kết quả kém chính xác | Dùng `arc` mặc định trừ khi đã benchmark |
| Nhầm `WITHIN` và `CONTAINS` | Trả sai tập geometry | Xác định indexed shape so với query shape |
| Coi geo_shape relation là phép đo geodesic | Kết quả khác GIS geodesic | Dùng `geo_distance` cho khoảng cách trên bề mặt |
| Polygon quá nhiều vertex | Indexing/query tốn tài nguyên | Simplify geometry theo độ phân giải |
| Đổi field type trên index hiện hữu | Mapping conflict | Tạo index mới và reindex |
| Sort field nhiều điểm không chọn mode | Khoảng cách sắp xếp không đúng ý | Chọn `min`, `max` hoặc mode phù hợp |

## 17. Checklist triển khai dữ liệu địa lý

Trước khi đưa mapping vào production:

- [ ] Đã xác định use case cần điểm hay hình học phức tạp.
- [ ] Đã chọn `geo_point` hoặc `geo_shape` đúng cho từng field.
- [ ] Dữ liệu được chuyển về WGS-84.
- [ ] API quy định rõ thứ tự tọa độ cho object, array, string và GeoJSON.
- [ ] Latitude nằm trong [-90, 90], longitude nằm trong [-180, 180].
- [ ] Polygon khép kín, orientation và holes được kiểm tra.
- [ ] `ignore_malformed`, `ignore_z_value`, `coerce` được chọn có chủ đích.
- [ ] Geometry được simplify phù hợp với độ phân giải.
- [ ] Geo query được kiểm thử với điểm nằm trong, ngoài và trên biên.
- [ ] Đã phân biệt `geo_distance` với `geo_shape` relation.
- [ ] Sort distance có `unit`, `distance_type`, `mode` phù hợp.
- [ ] Aggregation grid có precision và bucket limit.
- [ ] Có quy trình reindex khi thay đổi kiểu field hoặc CRS.
- [ ] Có metric và log cho lỗi tọa độ, lỗi geometry và indexing failure.

## 18. Bài tập tự kiểm tra

1. Khi nào nên dùng `geo_point`, khi nào nên dùng `geo_shape`?
2. Vì sao GeoJSON array dùng `[longitude, latitude]`, trong khi string geo_point dùng `"latitude,longitude"`?
3. Một điểm có latitude 10.7769 và longitude 106.7009. Viết biểu diễn object, array, GeoJSON và WKT tương đương.
4. Vì sao không thể index tọa độ UTM trực tiếp vào `geo_point`?
5. Polygon cần những điều kiện nào để trở thành linear ring hợp lệ?
6. Phân biệt `orientation: RIGHT` và `LEFT`. Khi nào orientation ảnh hưởng đường đổi ngày quốc tế?
7. `ignore_malformed`, `ignore_z_value` và `coerce` khác nhau thế nào?
8. Phân biệt `geo_distance`, `geo_bounding_box` và `geo_shape` query.
9. Trong `geo_shape` query, `WITHIN` và `CONTAINS` so sánh indexed geometry với query geometry theo hướng nào?
10. Vì sao không nên dùng spatial relation 2D thay cho phép đo khoảng cách trên bề mặt trái đất?
11. Một document có ba geo_point. Khi nào document được xem là khớp `geo_distance`?
12. Làm thế nào sort các cửa hàng theo điểm gần nhất nếu mỗi cửa hàng có nhiều tọa độ?
13. Vì sao polygon có quá nhiều vertex làm tăng chi phí indexing?
14. Nếu field đã được mapping là object nhưng cần geo_point, hãy mô tả quy trình chuyển đổi bằng index mới và reindex.
15. Thiết kế một API nhận latitude/longitude từ ứng dụng di động, validate tọa độ và chuyển đổi sang GeoJSON đúng thứ tự.

## 19. Tổng kết

`geo_point` là lựa chọn cho tọa độ điểm, tìm trong bán kính, bounding box và sort theo khoảng cách. `geo_shape` dành cho hình học phức tạp như LineString, Polygon, MultiPolygon, GeometryCollection và Envelope; nó cho phép truy vấn quan hệ giao nhau, chứa hoặc nằm trong.

Điều quan trọng nhất khi triển khai là **chuẩn hóa hệ tọa độ và thứ tự trục**. Elasticsearch dùng WGS-84; array, GeoJSON và WKT dùng longitude trước latitude, còn string tiện dụng của geo_point dùng latitude trước longitude. Polygon phải khép kín, orientation cần được hiểu đúng, và geometry lớn nên được đơn giản hóa trước khi index.

Hãy khai báo mapping địa lý rõ ràng, validate dữ liệu ở tầng ingest, dùng `geo_distance` cho khoảng cách trên bề mặt trái đất và `geo_shape` cho quan hệ hình học. Khi thay đổi kiểu field hoặc CRS, tạo index mới và reindex có kiểm chứng. Với các nguyên tắc này, Elasticsearch có thể hỗ trợ tìm địa điểm gần, phân vùng phục vụ, truy vấn ranh giới và phân tích dữ liệu không gian ở quy mô lớn.

### Tài liệu tham khảo

- [Elasticsearch – geo_point field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-point)
- [Elasticsearch – geo_shape field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-shape)
- [Elasticsearch – Geo queries](https://www.elastic.co/docs/reference/query-languages/query-dsl/geo-queries)
- [Elasticsearch – geo_distance query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-distance-query)
- [Elasticsearch – geo_shape query and spatial relations](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-shape-query)
- [Elasticsearch – geo_bounding_box query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-bounding-box-query)
- [Elasticsearch – Geotile grid aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-geotilegrid-aggregation)
- [Spring Data Elasticsearch – Object mapping and geospatial types](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/object-mapping.html)
- [Elasticsearch Java API Client – GeoLocation API](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/8.17.3/co/elastic/clients/elasticsearch/_types/GeoLocation.html)
