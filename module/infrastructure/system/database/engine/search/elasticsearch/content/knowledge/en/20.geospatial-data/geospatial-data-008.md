# Kiểm tra dữ liệu không hợp lệ và chi phí truy vấn không gian

## 1. Vì sao phải kiểm tra dữ liệu địa lý?

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch được dùng để lập chỉ mục và tìm kiếm document, từ full-text search đến truy vấn không gian. Dữ liệu địa lý thường đến từ thiết bị GPS, ứng dụng bản đồ, đối tác hoặc file GeoJSON. Các nguồn này có thể dùng quy ước tọa độ khác nhau, gửi giá trị ngoài phạm vi, đảo thứ tự longitude/latitude, thiếu chiều hoặc cung cấp polygon không hợp lệ.

Một document có thể được index thành công nhưng vẫn chứa tọa độ sai về mặt nghiệp vụ. Ví dụ `[106.7, 10.8]` là longitude trước latitude theo GeoJSON, trong khi chuỗi `"10.8,106.7"` lại là latitude trước longitude. Nếu đảo hai số mà cả hai vẫn nằm trong phạm vi hợp lệ, Elasticsearch không thể biết vị trí đã bị đặt nhầm.

Truy vấn không gian cũng có chi phí rất khác nhau. Lọc điểm trong một bounding box đơn giản thường dễ xử lý hơn việc kiểm tra quan hệ giao nhau giữa những polygon có hàng chục nghìn đỉnh. Chọn sai kiểu field, shape quá phức tạp hoặc truy vấn trên phạm vi quá rộng có thể làm tăng latency và tải CPU.

Bài học này tập trung vào hai năng lực: **kiểm soát chất lượng hình học trước và trong khi index**, và **ước lượng, đo lường, giảm chi phí truy vấn không gian**.

Sau bài học, người học có thể:

1. Kiểm tra latitude, longitude, thứ tự tọa độ và cấu trúc GeoJSON/WKT.
2. Phân biệt hành vi của `ignore_malformed`, `ignore_z_value`, `coerce` và `validation_method`.
3. Theo dõi field bị bỏ qua bằng metadata `_ignored`.
4. Chọn `geo_point` hay `geo_shape` theo loại dữ liệu và nhu cầu truy vấn.
5. Chọn `geo_bounding_box`, `geo_distance` hoặc `geo_shape` query theo mục tiêu.
6. Giải thích các yếu tố làm tăng chi phí index và search.
7. Dùng filter context, Profile API và benchmark để chẩn đoán truy vấn chậm.
8. Xây dựng quy trình tiếp nhận, cách ly và sửa dữ liệu địa lý không hợp lệ.

## 2. Kiểm tra tọa độ trước khi index

### 2.1. Phạm vi latitude và longitude

Với tọa độ địa lý WGS-84:

| Thành phần | Phạm vi hợp lệ | Ý nghĩa |
| --- | --- | --- |
| Latitude | `-90` đến `90` | Vĩ độ, Bắc dương và Nam âm |
| Longitude | `-180` đến `180` | Kinh độ, Đông dương và Tây âm |

Kiểm tra dữ liệu ở tầng ứng dụng hoặc ingest pipeline trước khi gửi đến Elasticsearch:

- Hai giá trị phải là số hữu hạn; từ chối `NaN`, `Infinity`, chuỗi rỗng hoặc giá trị không parse được.
- Latitude phải nằm trong `[-90, 90]`.
- Longitude phải nằm trong `[-180, 180]`.
- Xác nhận đơn vị là độ, không phải radian.
- Xác nhận hệ tọa độ là WGS-84 nếu dữ liệu sẽ được index vào `geo_point` hoặc `geo_shape`.
- Kiểm tra thứ tự longitude/latitude theo đúng định dạng đầu vào.
- Kiểm tra tọa độ có nằm trong vùng nghiệp vụ dự kiến hay không. Một cặp số hợp lệ về mặt toán học vẫn có thể sai quốc gia, thành phố hoặc khu vực.

Kiểm tra phạm vi không phát hiện được mọi lỗi. Một cặp số có thể hợp lệ về mặt range nhưng nằm ở khu vực hoàn toàn khác với nơi producer dự kiến. Vì thế cần kiểm tra cả schema và quy ước của nguồn.

### 2.2. Thứ tự tọa độ phụ thuộc định dạng

Đây là lỗi phổ biến khi trao đổi dữ liệu giữa API bản đồ, GeoJSON và Elasticsearch:

| Định dạng | Thứ tự | Ví dụ |
| --- | --- | --- |
| Object `geo_point` | `lat`, `lon` | `{"lat": 10.78, "lon": 106.70}` |
| Chuỗi `geo_point` | `lat,lon` | `"10.78,106.70"` |
| Array `geo_point` | `lon,lat` | `[106.70, 10.78]` |
| GeoJSON | `lon,lat` | `{"type":"Point","coordinates":[106.70,10.78]}` |
| WKT | `lon lat` | `"POINT (106.70 10.78)"` |

Ví dụ ba biểu diễn sau mô tả cùng một điểm:

```json
{
  "location_object": {
    "lat": 10.78,
    "lon": 106.70
  },
  "location_array": [106.70, 10.78],
  "location_string": "10.78,106.70"
}
```

Trong một mapping thực tế, mỗi field chỉ nên có một quy ước chuẩn được công bố cho producer. Không nên để các producer tùy ý gửi object, array hoặc string theo thói quen riêng.

### 2.3. Điểm có chiều thứ ba

GeoJSON có thể chứa tọa độ `[longitude, latitude, altitude]`. Mapping `geo_point` mặc định cho phép giá trị ba chiều được giữ trong `_source`, nhưng chỉ index latitude và longitude; chiều thứ ba bị bỏ qua khi truy vấn không gian.

`ignore_z_value` điều khiển hành vi này:

| Cấu hình | Hành vi |
| --- | --- |
| `true` (mặc định) | Chấp nhận point có chiều thứ ba; chỉ index hai chiều đầu, giữ giá trị đầu vào trong `_source`. |
| `false` | Từ chối point có nhiều hơn hai chiều. |

Nếu altitude có ý nghĩa nghiệp vụ, ví dụ phân biệt tầng tòa nhà, độ cao bay hoặc cao độ địa hình, đừng giả định `geo_point` đã index chiều đó. Hãy lưu altitude ở field số riêng và xác định cách truy vấn ba chiều phù hợp.

## 3. Kiểm tra GeoJSON, WKT và polygon

### 3.1. Cấu trúc hình học

`geo_shape` hỗ trợ các geometry như `Point`, `MultiPoint`, `LineString`, `MultiLineString`, `Polygon`, `MultiPolygon`, `GeometryCollection` và một số dạng mở rộng của Elasticsearch như `Envelope` và `Circle`.

Một vài điều kiện kiểm tra quan trọng:

- Geometry phải có `type` được hỗ trợ và `coordinates` đúng cấu trúc của type đó.
- Các cặp tọa độ phải theo thứ tự `[longitude, latitude]`.
- Mỗi vị trí phải có số chiều phù hợp với chính sách dữ liệu.
- Polygon ring phải đóng: tọa độ đầu và cuối trùng nhau.
- Linear ring của polygon phải có ít nhất bốn vị trí, tính cả vị trí đóng cuối cùng.
- Outer ring và inner ring phải tuân theo quy tắc orientation đã chọn.
- Kiểm tra polygon tự giao cắt, lỗ (hole), ring lồng nhau và hình học rỗng theo tiêu chuẩn nghiệp vụ.
- Với geometry cắt qua kinh tuyến 180 độ, cần kiểm tra cách biểu diễn và orientation quanh International Date Line.

Ví dụ polygon hình chữ nhật có outer ring đóng:

```json
{
  "type": "Polygon",
  "coordinates": [
    [
      [106.68, 10.76],
      [106.72, 10.76],
      [106.72, 10.79],
      [106.68, 10.79],
      [106.68, 10.76]
    ]
  ]
}
```

Đối với GeoJSON, quy tắc right-hand yêu cầu outer ring đi ngược chiều kim đồng hồ và inner ring đi theo chiều kim đồng hồ. GeoJSON dùng orientation mặc định `RIGHT`; có thể chỉ định orientation ở cấp document khi cần xử lý trường hợp đặc biệt. Với WKT, mapping `orientation` quy định mặc định cho polygon vì WKT không quy định một hướng mặc định duy nhất.

### 3.2. Đừng nhầm cú pháp hợp lệ với hình học đúng nghiệp vụ

Một polygon có thể parse được nhưng vẫn sai ý nghĩa:

- Tọa độ đúng range nhưng bị đảo lon/lat.
- Polygon hợp lệ về cú pháp nhưng bao phủ nhầm lục địa.
- Ring tự giao cắt hoặc hole đặt sai vị trí.
- Đường biên đi qua International Date Line nhưng được diễn giải theo hướng không mong muốn.
- Geometry có hàng trăm nghìn đỉnh dù độ chính xác nghiệp vụ chỉ cần vài mét.

Elasticsearch không thay thế một quy trình kiểm định GIS đầy đủ. Với dữ liệu địa chính, ranh giới pháp lý, vùng cấm hoặc vùng an toàn, cần kiểm tra bằng quy tắc nghiệp vụ và công cụ GIS chuyên dụng trước khi index.

## 4. Các tùy chọn xử lý dữ liệu không hợp lệ

### 4.1. ignore_malformed trên geo_point

Với `geo_point`, `ignore_malformed` mặc định là `false`. Nếu định dạng point sai hoặc tọa độ ngoài phạm vi, Elasticsearch từ chối document.

Khi đặt `ignore_malformed: true`, field malformed có thể bị bỏ qua và các field khác của document vẫn được index. Tuy nhiên, có một ngoại lệ quan trọng: nếu định dạng point hợp lệ nhưng latitude/longitude vượt phạm vi, Elasticsearch sẽ **normalize tọa độ về phạm vi hợp lệ rồi index point**. Đây là hành vi đặc biệt của `geo_point`; nó không đơn giản là bỏ qua field và `_ignored` không được thiết lập cho trường hợp normalize này.

Ví dụ mapping nghiêm ngặt:

```http
PUT /places_strict
{
  "mappings": {
    "properties": {
      "name": {
        "type": "keyword"
      },
      "location": {
        "type": "geo_point",
        "ignore_malformed": false,
        "ignore_z_value": false
      }
    }
  }
}
```

Ví dụ mapping cho phép xử lý malformed:

```http
PUT /places_tolerant
{
  "mappings": {
    "properties": {
      "name": {
        "type": "keyword"
      },
      "location": {
        "type": "geo_point",
        "ignore_malformed": true,
        "ignore_z_value": false
      }
    }
  }
}
```

Không nên bật `ignore_malformed` chỉ để giảm lỗi ingest. Với `geo_point`, normalize một tọa độ ngoài range có thể biến dữ liệu sai thành vị trí khác mà producer không hề chủ ý gửi đến.

### 4.2. ignore_malformed trên geo_shape

Với `geo_shape`, `ignore_malformed` mặc định là `false`. GeoJSON hoặc WKT malformed làm document bị từ chối. Nếu đặt `true`, shape malformed có thể bị bỏ qua trong khi các field khác của document vẫn được index.

Khác với ngoại lệ normalize của `geo_point`, không nên mong đợi một polygon malformed được tự động sửa chỉ vì `ignore_malformed: true`. Field bị bỏ qua sẽ không tham gia spatial query.

```http
PUT /areas_strict
{
  "mappings": {
    "properties": {
      "area_name": {
        "type": "keyword"
      },
      "boundary": {
        "type": "geo_shape",
        "ignore_malformed": false,
        "ignore_z_value": false,
        "coerce": false,
        "orientation": "right"
      }
    }
  }
}
```

### 4.3. coerce trên geo_shape

Với `geo_shape`, `coerce: true` tự động đóng linear ring của polygon nếu producer quên lặp lại tọa độ đầu ở cuối. Mặc định là `false`.

```http
PUT /areas_coerced
{
  "mappings": {
    "properties": {
      "boundary": {
        "type": "geo_shape",
        "coerce": true
      }
    }
  }
}
```

`coerce` chỉ xử lý trường hợp ring chưa đóng. Nó không phải công cụ sửa mọi lỗi hình học: không tự sửa tọa độ bị đảo, polygon tự giao cắt, ring sai cấu trúc hoặc vùng địa lý không đúng nghiệp vụ.

Không nhầm `coerce` trong mapping với `validation_method: COERCE` của geo query. Một cái tác động khi index shape; cái còn lại tác động đến hình học truyền vào query.

### 4.4. ignore_z_value

`ignore_z_value` mặc định là `true` cho `geo_point` và `geo_shape`. Khi bật, point ba chiều có thể được chấp nhận nhưng chỉ hai chiều ngang được index. Khi đặt `false`, dữ liệu nhiều hơn hai chiều bị từ chối.

Với ứng dụng cần altitude, nên:

1. Quy định rõ producer có được gửi tọa độ ba chiều hay không.
2. Nếu không hỗ trợ, đặt `ignore_z_value: false` để phát hiện lỗi sớm.
3. Nếu có hỗ trợ altitude, lưu độ cao trong field số riêng và xác định semantics truy vấn.

### 4.5. validation_method trong geo query

Một số geo query như `geo_distance` và `geo_bounding_box` có tham số `validation_method` để kiểm soát tọa độ của **query point/shape**:

| Giá trị | Ý nghĩa |
| --- | --- |
| `STRICT` (mặc định) | Từ chối tọa độ query ngoài phạm vi hợp lệ. |
| `IGNORE_MALFORMED` | Chấp nhận tọa độ malformed theo quy tắc của query. |
| `COERCE` | Cố gắng suy ra/điều chỉnh tọa độ query hợp lệ. |

Tham số này không sửa dữ liệu đã được index. Đừng dùng nó để thay thế validation lúc ingest.

Ví dụ:

```json
{
  "query": {
    "geo_distance": {
      "distance": "5km",
      "validation_method": "STRICT",
      "location": {
        "lat": 10.78,
        "lon": 106.70
      }
    }
  }
}
```

Trong production, giữ `STRICT` cho input từ người dùng trừ khi có một quy tắc normalize rõ ràng. Nếu producer gửi tọa độ ngoài range, nên trả lỗi có thể giải thích thay vì âm thầm đổi vị trí.

## 5. Theo dõi document có field bị bỏ qua

Khi mapping cho phép `ignore_malformed`, field bị bỏ qua có thể được ghi nhận trong metadata `_ignored`. Có thể truy vấn field này để tìm document có dữ liệu địa lý chưa được index:

```http
GET /places_tolerant/_search
{
  "query": {
    "term": {
      "_ignored": "location"
    }
  }
}
```

Có thể kết hợp với `exists` để kiểm tra tình trạng field:

```http
GET /places_tolerant/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "exists": {
            "field": "name"
          }
        }
      ],
      "must_not": [
        {
          "exists": {
            "field": "location"
          }
        }
      ]
    }
  }
}
```

Lưu ý: `_ignored` không ghi nhận trường hợp `geo_point` ngoài range đã được normalize thành công. Nếu cần audit trường hợp này, phải validate ở tầng ứng dụng/ingest và lưu cờ hoặc bản ghi lỗi riêng. `_source` có thể vẫn giữ tọa độ gốc trong khi giá trị được index đã normalize.

Một quy trình ingest an toàn nên:

- Ghi nhận ID nguồn, timestamp, tọa độ gốc và lý do validation thất bại.
- Cách ly record không hợp lệ để sửa hoặc phát lại.
- Theo dõi tỷ lệ lỗi theo producer, phiên bản ứng dụng và loại geometry.
- Không xóa lỗi khỏi pipeline chỉ bằng cách bật `ignore_malformed`.
- Đối chiếu số document được index với số record nhận từ nguồn.

## 6. Chọn geo_point hay geo_shape

| Tiêu chí | geo_point | geo_shape |
| --- | --- | --- |
| Dữ liệu chính | Một hoặc nhiều điểm | Điểm, đường, polygon, multipolygon và geometry phức tạp |
| Ví dụ | Vị trí cửa hàng, thiết bị, tài xế | Ranh giới quận, vùng giao hàng, tuyến đường |
| Query thường dùng | Bounding box, distance, geo sort, grid aggregation | Shape relation, bounding box, distance, grid aggregation |
| Chi phí index | Thường nhẹ hơn shape phức tạp | Tessellation phụ thuộc số vertex và độ phức tạp geometry |
| Validation quan trọng | Range, thứ tự lat/lon, chiều thứ ba | GeoJSON/WKT, ring, orientation, topology và số vertex |

Nếu chỉ cần tìm địa điểm gần người dùng, dùng `geo_point`. Nếu cần kiểm tra một cửa hàng hoặc tuyến đường có giao với vùng nào, dùng `geo_shape`.

### 6.1. index và doc_values

Các field geo hỗ trợ tùy chọn `index` và `doc_values`:

- `index: true` (mặc định) cho phép truy vấn không gian nhanh.
- `index: false` có thể giảm chi phí index, nhưng truy vấn chỉ dựa trên doc values sẽ chậm hơn đáng kể.
- `doc_values` hỗ trợ một số thao tác như aggregation hoặc scripting.

Không tắt index cho field thường xuyên được dùng trong geo query nếu latency là yêu cầu chính. Hãy quyết định dựa trên workload thực tế, không chỉ dung lượng lưu trữ.

## 7. Chi phí của các loại truy vấn không gian

Không có một thứ tự chi phí cố định cho mọi dataset. Chi phí thực tế phụ thuộc số shard, số document ứng viên, cardinality, số điểm trên document, độ phức tạp hình học và phạm vi truy vấn. Có thể dùng các đặc điểm dưới đây để chọn query ban đầu.

### 7.1. Geo bounding box

`geo_bounding_box` tìm point hoặc shape giao với hình chữ nhật. Đây thường là lựa chọn đơn giản cho bản đồ có viewport hoặc truy vấn theo khu vực chữ nhật:

```http
GET /places/_search
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "active": true
          }
        },
        {
          "geo_bounding_box": {
            "location": {
              "top_left": {
                "lat": 10.82,
                "lon": 106.65
              },
              "bottom_right": {
                "lat": 10.72,
                "lon": 106.78
              }
            }
          }
        }
      ]
    }
  }
}
```

Các góc trong object dùng cặp `lat` và `lon`. Nếu truyền array hoặc GeoJSON thì thứ tự là `[lon, lat]`.

Chi phí phụ thuộc diện tích bounding box và mật độ điểm. Viewport quá rộng có thể khớp phần lớn document. Với bản đồ, nên giới hạn khu vực theo viewport thực tế và kết hợp các filter nghiệp vụ phù hợp.

### 7.2. Geo distance

`geo_distance` tìm point hoặc shape nằm trong bán kính quanh một tâm:

```http
GET /places/_search
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "active": true
          }
        },
        {
          "geo_distance": {
            "distance": "3km",
            "distance_type": "arc",
            "location": {
              "lat": 10.78,
              "lon": 106.70
            }
          }
        }
      ]
    }
  }
}
```

`distance_type` có hai lựa chọn:

| Giá trị | Đặc điểm |
| --- | --- |
| `arc` (mặc định) | Tính khoảng cách trên cung, chính xác hơn cho khoảng cách địa lý. |
| `plane` | Nhanh hơn nhưng kém chính xác ở khoảng cách dài và gần hai cực. |

Chỉ cân nhắc `plane` khi phạm vi nhỏ, sai số chấp nhận được và đã benchmark. Không dùng nó như một tối ưu mặc định cho truy vấn toàn cầu.

Với document có nhiều location, query khớp nếu ít nhất một point thỏa điều kiện khoảng cách. Điều này cần được tính đến khi thiết kế dữ liệu và diễn giải số document match.

### 7.3. Geo shape relation

`geo_shape` query so sánh geometry được index với geometry của query. Các relation chính:

| Relation | Ý nghĩa |
| --- | --- |
| `INTERSECTS` | Hai geometry có ít nhất một điểm chung; là mặc định. |
| `WITHIN` | Shape được index nằm hoàn toàn trong query shape. |
| `CONTAINS` | Shape được index bao trọn query shape. |
| `DISJOINT` | Hai geometry không có điểm chung. |

Ví dụ tìm các cửa hàng có service area giao với một polygon khu vực:

```http
GET /places/_search
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {
          "geo_shape": {
            "service_area": {
              "shape": {
                "type": "Polygon",
                "coordinates": [
                  [
                    [106.68, 10.76],
                    [106.72, 10.76],
                    [106.72, 10.79],
                    [106.68, 10.79],
                    [106.68, 10.76]
                  ]
                ]
              },
              "relation": "intersects"
            }
          }
        }
      ]
    }
  }
}
```

Quan hệ `WITHIN` và `CONTAINS` cần đọc theo hướng của query: `WITHIN` yêu cầu geometry được index nằm trong query geometry; `CONTAINS` yêu cầu geometry được index bao query geometry. Line geometry không được hỗ trợ cho relation `WITHIN`.

Các relation geo shape được tính trong không gian địa lý 2D longitude/latitude của Lucene; chúng không phải phép đo khoảng cách great-circle trên ellipsoid. Với khoảng cách trên bề mặt Trái Đất, dùng `geo_distance`. Nếu nghiệp vụ đòi hỏi semantics OGC/DE-9IM chính xác, cần kiểm thử và xác nhận hành vi trong hệ thống GIS của mình.

### 7.4. Độ phức tạp của geo_shape

Elasticsearch index geo shape bằng cách chia geometry thành triangular mesh rồi index các tam giác trong BKD tree. Chi phí tessellation chủ yếu phụ thuộc số vertex của polygon/multipolygon.

Điều này dẫn đến một số thực hành:

- Không index polygon có hàng trăm nghìn đỉnh nếu nghiệp vụ chỉ cần ranh giới gần đúng ở mức zoom đang sử dụng.
- Dùng dữ liệu đã simplify theo tolerance được nghiệp vụ chấp nhận.
- Tránh gửi query shape cực phức tạp cho mỗi request người dùng.
- Tách geometry lớn thành các phần hợp lý nếu phù hợp semantics và cách quản lý dữ liệu.
- Lưu các shape dùng lặp lại trong một index riêng và tham chiếu bằng `indexed_shape` khi thích hợp.
- Benchmark chi phí index lẫn query sau khi simplify; số vertex giảm có thể cải thiện ingest và search.

`indexed_shape` giúp tái sử dụng shape đã lưu thay vì gửi lại toàn bộ GeoJSON trong mỗi request. Nó giảm payload lặp ở phía client; không có nghĩa phép so sánh không gian bên dưới trở nên miễn phí.

## 8. Giảm chi phí truy vấn

### 8.1. Thu hẹp tập ứng viên bằng filter

Đặt điều kiện không gian trong `bool.filter` cùng điều kiện nghiệp vụ:

```json
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "tenant_id": "tenant-01"
          }
        },
        {
          "term": {
            "status": "active"
          }
        },
        {
          "geo_distance": {
            "distance": "5km",
            "location": {
              "lat": 10.78,
              "lon": 106.70
            }
          }
        }
      ]
    }
  }
}
```

Filter context không tính relevance score cho các điều kiện đó. Nó phù hợp với điều kiện vị trí, trạng thái, tenant hoặc thời gian mang tính bắt buộc. Query planner và cache behavior còn phụ thuộc phiên bản, dữ liệu và request; không nên giả định mọi filter đều được cache hoặc chạy theo đúng thứ tự JSON.

### 8.2. Chọn hình học vừa đủ

- Dùng bounding box khi chỉ cần giới hạn viewport hình chữ nhật.
- Dùng distance khi yêu cầu là bán kính quanh một tâm.
- Dùng shape relation khi cần quan hệ giữa polygon/line/shape.
- Giảm độ phức tạp query polygon và indexed polygon theo tolerance nghiệp vụ.
- Không truy vấn toàn cầu nếu người dùng chỉ cần một khu vực nhỏ.
- Với nhiều tenant hoặc loại document, thêm filter phù hợp để tránh xử lý dữ liệu không liên quan.

### 8.3. Kiểm soát số shard và số điểm trên document

Một search request thường phải được gửi đến các shard chứa index. Quá nhiều shard nhỏ có thể tăng overhead phối hợp; quá ít shard lớn có thể làm một shard xử lý lượng dữ liệu quá lớn. Cấu hình shard cần theo kích thước index, khả năng phân phối và tải truy vấn.

Nếu mỗi document chứa hàng nghìn điểm, `geo_distance` có thể khớp document chỉ vì một điểm trong mảng nằm trong bán kính. Hãy xem xét có nên tách các vị trí thành document riêng hay không, dựa trên yêu cầu truy vấn và đơn vị nghiệp vụ.

### 8.4. Giảm payload và công việc không cần thiết

- Chỉ trả các field cần thiết bằng `_source` filtering.
- Chọn `size` phù hợp với trang hiển thị.
- Nếu không cần chính xác tổng số hits, cân nhắc `track_total_hits: false`.
- Tránh chạy đồng thời nhiều truy vấn polygon phức tạp với phạm vi lớn.
- Đặt timeout và giới hạn tải ở tầng ứng dụng; timeout không làm query rẻ hơn nhưng giúp bảo vệ hệ thống.

Những lựa chọn trên giảm công việc phụ trợ và payload. Chúng không thay thế việc chọn query hình học phù hợp hoặc giảm độ phức tạp shape.

## 9. Đo chi phí bằng Profile API và benchmark

### 9.1. Dùng Profile API để chẩn đoán

Thêm `profile: true` vào search request để xem thời gian các thành phần query trên từng shard:

```http
GET /places/_search
{
  "profile": true,
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        {
          "geo_distance": {
            "distance": "5km",
            "location": {
              "lat": 10.78,
              "lon": 106.70
            }
          }
        }
      ]
    }
  }
}
```

Profile response cung cấp thông tin timing và breakdown của các thành phần search. Đây là công cụ debug, không phải benchmark production: Profile API thêm overhead đáng kể, response rất verbose và không đo network latency, thời gian request nằm trong queue hoặc thời gian coordinating node merge kết quả shard.

### 9.2. Phân biệt các loại thời gian

| Số liệu | Cho biết | Giới hạn |
| --- | --- | --- |
| `took` | Thời gian Elasticsearch xử lý search request | Không bao gồm toàn bộ thời gian mạng/client. |
| Profile timing | Thời gian thành phần query trên shard | Có overhead; không phản ánh end-to-end latency. |
| Client latency | Thời gian từ ứng dụng gửi đến khi nhận response | Bao gồm mạng, queue, serialization và xử lý phía client. |
| p50/p95/p99 | Phân bố latency qua nhiều lần chạy | Cần workload và dữ liệu đủ đại diện. |

Không kết luận query nhanh hơn chỉ từ một lần chạy. Cache, refresh, merge, tải đồng thời và shard placement có thể làm kết quả thay đổi.

### 9.3. Quy trình benchmark

1. Chọn bộ query đại diện: bounding box, distance và shape relation.
2. Dùng cùng snapshot dữ liệu, mapping, shard count và cluster configuration.
3. Ghi lại số document, số điểm trên document, số vertex của shape và phạm vi truy vấn.
4. Chạy warm-up trước khi lấy mẫu.
5. Đo nhiều lần ở tải thấp và tải đồng thời gần production.
6. Ghi p50, p95, p99, throughput, CPU, heap, shard-level timing và response size.
7. Thay đổi một yếu tố mỗi lần, ví dụ radius, số vertex, page size hoặc filter.
8. So sánh cả chi phí ingest nếu thay mapping, geometry hoặc index setting.

Một bảng benchmark hữu ích:

| Case | Query | Phạm vi | Shape complexity | p50 | p95 | Ghi chú |
| --- | --- | --- | --- | --- | --- | --- |
| A | `geo_bounding_box` | Viewport nhỏ | Point | Đo thực tế | Đo thực tế | Baseline |
| B | `geo_distance` | Bán kính 3 km | Point | Đo thực tế | Đo thực tế | `arc` |
| C | `geo_shape intersects` | Polygon khu vực | 50 vertex | Đo thực tế | Đo thực tế | Shape đơn giản |
| D | `geo_shape intersects` | Polygon lớn | 10.000 vertex | Đo thực tế | Đo thực tế | So sánh chi phí |

Các ô thời gian phải được đo trên cluster thực tế; không có giá trị latency chung đúng cho mọi index.

## 10. Quy trình xử lý dữ liệu không hợp lệ

Một pipeline tiếp nhận dữ liệu địa lý có thể thực hiện các bước:

```mermaid
flowchart TD
    A["Nhận record từ producer"] --> B["Kiểm tra schema và định dạng"]
    B --> C{"Point/shape hợp lệ?"}
    C -->|"Không"| D["Ghi lỗi và cách ly record"]
    C -->|"Có"| E["Kiểm tra quy tắc nghiệp vụ"]
    E --> F{"Nằm trong vùng hợp lệ?"}
    F -->|"Không"| D
    F -->|"Có"| G["Index vào Elasticsearch"]
    G --> H["Theo dõi _ignored và tỷ lệ lỗi"]
    D --> I["Sửa dữ liệu hoặc yêu cầu producer gửi lại"]
```

### 10.1. Schema validation

Kiểm tra:

- Field bắt buộc có mặt.
- Kiểu dữ liệu là số hoặc geometry hợp lệ.
- Coordinate order được quy định theo schema.
- Latitude/longitude nằm trong range.
- Không có NaN hoặc Infinity.
- GeoJSON type và số chiều khớp schema.
- Polygon ring đóng, có đủ điểm và orientation đúng.

### 10.2. Business validation

Ngoài schema, có thể kiểm tra:

- Vị trí phải nằm trong quốc gia hoặc vùng phục vụ.
- Cửa hàng phải nằm trong khu vực quản lý của tenant.
- GPS timestamp không quá cũ hoặc nằm trong tương lai bất hợp lý.
- Vị trí thiết bị không nhảy quãng đường vượt ngưỡng vật lý giữa hai lần đo.
- Ranh giới polygon không vượt ra ngoài phạm vi được cấp phép.

Những kiểm tra này là logic của ứng dụng. Elasticsearch không tự biết một tọa độ hợp lệ về mặt nghiệp vụ chỉ từ latitude/longitude.

### 10.3. Quan sát và phản hồi

Theo dõi:

- Số document bị reject khi index.
- Số field xuất hiện trong `_ignored`.
- Tỷ lệ point bị normalize (nếu ứng dụng tự ghi nhận).
- Số polygon bị cách ly do topology.
- Tỷ lệ geo query timeout và latency p95/p99.
- Số vertex trung bình và phân vị cao của geometry.

Đặt cảnh báo khi tỷ lệ malformed tăng đột biến theo producer hoặc phiên bản ứng dụng. Nếu chỉ nhìn số document index thành công, có thể bỏ sót tình trạng field địa lý bị bỏ qua.

## 11. Thực hành REST API: kiểm tra và truy vấn dữ liệu địa lý

Bài lab dùng index riêng `lab_geo_validation_008`. Chạy request `HEAD` trước; chỉ tạo index nếu tên chưa tồn tại. Nếu tên đã được dùng, chọn tên khác và thay nhất quán trong mọi request. Dữ liệu tọa độ trong lab chỉ là dữ liệu minh họa.

### Bước 1 — Tạo mapping nghiêm ngặt

```http
HEAD /lab_geo_validation_008
```

Nếu index chưa tồn tại:

```http
PUT /lab_geo_validation_008
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "name": {
        "type": "keyword"
      },
      "active": {
        "type": "boolean"
      },
      "location": {
        "type": "geo_point",
        "ignore_malformed": false,
        "ignore_z_value": false
      },
      "service_area": {
        "type": "geo_shape",
        "ignore_malformed": false,
        "ignore_z_value": false,
        "coerce": false,
        "orientation": "right"
      }
    }
  }
}
```

Mapping nghiêm ngặt giúp phát hiện sớm tọa độ ngoài range, geometry malformed và field ngoài schema. Trong production, số shard và replica phải theo quy mô dữ liệu và yêu cầu khả dụng.

### Bước 2 — Index một số document hợp lệ

```http
PUT /lab_geo_validation_008/_doc/place-001?refresh=wait_for
{
  "name": "Cafe North",
  "active": true,
  "location": {
    "lat": 10.7800,
    "lon": 106.7000
  },
  "service_area": {
    "type": "Polygon",
    "coordinates": [
      [
        [106.68, 10.76],
        [106.72, 10.76],
        [106.72, 10.79],
        [106.68, 10.79],
        [106.68, 10.76]
      ]
    ]
  }
}

PUT /lab_geo_validation_008/_doc/place-002?refresh=wait_for
{
  "name": "Cafe West",
  "active": true,
  "location": [106.6900, 10.7750]
}

PUT /lab_geo_validation_008/_doc/place-003?refresh=wait_for
{
  "name": "Cafe East",
  "active": false,
  "location": "10.7820,106.7150"
}
```

Ba biểu diễn `geo_point` khác nhau ở ví dụ này đều hợp lệ: object `lat/lon`, array `[lon,lat]` và string `lat,lon`.

### Bước 3 — Thử index point ngoài phạm vi

Request sau dùng array theo thứ tự `[lon,lat]`, nhưng latitude bằng 95:

```http
PUT /lab_geo_validation_008/_doc/place-invalid
{
  "name": "Invalid Point",
  "active": true,
  "location": [106.70, 95.0]
}
```

Với mapping `ignore_malformed: false`, Elasticsearch từ chối document. Kiểm tra response lỗi và ghi nhận ID nguồn để xử lý. Sau đó có thể thử trên một index lab khác với `ignore_malformed: true` để quan sát hành vi normalize của `geo_point`; không dùng hành vi này làm chính sách sửa dữ liệu production nếu chưa có quy tắc nghiệp vụ.

### Bước 4 — Thử polygon chưa đóng

Polygon dưới đây thiếu điểm cuối lặp lại điểm đầu:

```http
PUT /lab_geo_validation_008/_doc/area-invalid
{
  "name": "Invalid Area",
  "active": true,
  "location": {
    "lat": 10.77,
    "lon": 106.70
  },
  "service_area": {
    "type": "Polygon",
    "coordinates": [
      [
        [106.68, 10.76],
        [106.72, 10.76],
        [106.72, 10.79],
        [106.68, 10.79]
      ]
    ]
  }
}
```

Với `coerce: false`, ring chưa đóng là malformed và document bị từ chối. Tạo một index lab khác có `coerce: true` rồi gửi lại geometry để quan sát việc Elasticsearch tự đóng ring. Lưu ý thao tác này không sửa polygon tự giao cắt hoặc polygon sai vùng.

### Bước 5 — Truy vấn bounding box

```http
GET /lab_geo_validation_008/_search
{
  "size": 10,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "active": true
          }
        },
        {
          "geo_bounding_box": {
            "location": {
              "top_left": {
                "lat": 10.82,
                "lon": 106.65
              },
              "bottom_right": {
                "lat": 10.72,
                "lon": 106.78
              }
            }
          }
        }
      ]
    }
  }
}
```

Query này trả các document active có point trong viewport. `place-003` không được trả về vì `active` là false.

### Bước 6 — Truy vấn theo khoảng cách

```http
GET /lab_geo_validation_008/_search
{
  "size": 10,
  "query": {
    "bool": {
      "filter": [
        {
          "geo_distance": {
            "distance": "3km",
            "distance_type": "arc",
            "location": {
              "lat": 10.78,
              "lon": 106.70
            }
          }
        }
      ]
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {
          "lat": 10.78,
          "lon": 106.70
        },
        "order": "asc",
        "unit": "km",
        "distance_type": "arc"
      }
    }
  ]
}
```

Query tìm point trong bán kính 3 km và sort theo khoảng cách tăng dần. Nếu một document chứa nhiều point, cần hiểu cách Elasticsearch chọn khoảng cách khi sort và cách document được tính là match.

### Bước 7 — Truy vấn shape relation

```http
GET /lab_geo_validation_008/_search
{
  "size": 10,
  "query": {
    "geo_shape": {
      "service_area": {
        "shape": {
          "type": "Polygon",
          "coordinates": [
            [
              [106.68, 10.76],
              [106.72, 10.76],
              [106.72, 10.79],
              [106.68, 10.79],
              [106.68, 10.76]
            ]
          ]
        },
        "relation": "intersects"
      }
    }
  }
}
```

Trong lab chỉ `place-001` có `service_area`; các document không có field này không match. Thử lần lượt `intersects`, `within` và `contains` với các polygon query khác nhau để hiểu chiều quan hệ.

### Bước 8 — Kiểm tra field bị bỏ qua

Trên một index lab có mapping `ignore_malformed: true`, thử index một field geo_shape malformed nhưng document còn các field hợp lệ. Sau đó tìm những document có field bị bỏ qua:

```http
GET /lab_geo_tolerant_008/_search
{
  "query": {
    "term": {
      "_ignored": "service_area"
    }
  }
}
```

Không dùng truy vấn `_ignored` để phát hiện `geo_point` đã được normalize vì trường hợp đó không đặt `_ignored`.

### Bước 9 — Profile một truy vấn

```http
GET /lab_geo_validation_008/_search
{
  "profile": true,
  "size": 0,
  "query": {
    "geo_distance": {
      "distance": "3km",
      "location": {
        "lat": 10.78,
        "lon": 106.70
      }
    }
  }
}
```

Đọc Profile response để xem chi phí query trên shard. Tắt `profile` khi benchmark latency thực tế vì profiling tự thêm overhead.

### Bước 10 — Kiểm tra và dọn lab

```http
GET /lab_geo_validation_008/_count
GET /lab_geo_validation_008/_mapping
```

Chỉ xóa index sau khi xác nhận nó chứa đúng dữ liệu lab và không còn cần đối chiếu:

```http
DELETE /lab_geo_validation_008
```

Nếu đã tạo thêm `lab_geo_tolerant_008` hoặc index coerce để thử nghiệm, kiểm tra đúng tên rồi xóa riêng từng index lab. Không dùng wildcard và không xóa index ứng dụng hoặc data directory/Docker volume.

## 12. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Điểm xuất hiện ở khu vực hoàn toàn khác | Đảo `lat/lon` hoặc `lon/lat` | Chuẩn hóa schema theo producer và kiểm tra mẫu dữ liệu. |
| Document bị từ chối khi index | Tọa độ ngoài range hoặc geometry malformed | Đọc lỗi, cách ly record và sửa nguồn; chỉ bật `ignore_malformed` khi đã xác định chính sách. |
| Document index thành công nhưng không có vị trí | Field bị bỏ qua bởi `ignore_malformed` | Kiểm tra `_ignored` và đối chiếu số record. |
| Point ngoài range vẫn được index | `geo_point.ignore_malformed` normalize tọa độ hợp lệ về range | Audit ở tầng ingest; `_ignored` không đánh dấu trường hợp normalize này. |
| Altitude bị mất khi query | `ignore_z_value: true` chỉ index hai chiều | Lưu altitude ở field riêng hoặc đặt `ignore_z_value: false`. |
| Polygon không index được | Ring chưa đóng hoặc GeoJSON sai cấu trúc | Validate geometry; cân nhắc `coerce` chỉ cho ring chưa đóng. |
| Polygon bao phủ vùng lớn bất thường | Sai coordinate order hoặc orientation quanh dateline | Kiểm tra lon/lat, orientation và hình học trên bản đồ. |
| Truy vấn distance chậm | Bán kính lớn, nhiều candidate hoặc nhiều point/document | Thu hẹp phạm vi, thêm filter và benchmark `arc`/`plane` nếu phù hợp. |
| Truy vấn shape chậm | Polygon/multipolygon có quá nhiều vertex | Simplify theo tolerance nghiệp vụ và đo lại. |
| `WITHIN` trả kết quả khác GIS | Relation dùng mô hình 2D geo của Lucene | Kiểm thử semantics; dùng công cụ GIS nếu cần tiêu chuẩn nghiêm ngặt. |
| Profile cho thời gian cao hơn request thường | Profile API có overhead | Dùng profile để chẩn đoán, đo latency riêng khi không bật profile. |
| Query nhiều index báo unmapped field | Một số index không có geo mapping | Chuẩn hóa mapping hoặc dùng `ignore_unmapped` khi nghiệp vụ cho phép. |

## 13. Checklist trước khi triển khai

### Chất lượng dữ liệu

1. Producer có schema thống nhất cho `geo_point` và GeoJSON không?
2. Coordinate order có được xác nhận bằng ví dụ thực tế không?
3. Latitude/longitude có được kiểm tra range và giá trị số hữu hạn không?
4. Polygon ring có đóng và đủ vị trí không?
5. Orientation, hole, self-intersection và dateline có được kiểm tra không?
6. Có chính sách rõ cho altitude/third dimension không?
7. Có quarantine và audit cho document malformed không?
8. Có theo dõi `_ignored` và tỷ lệ normalize ở tầng ứng dụng không?

### Chi phí truy vấn

1. Field được chọn có đúng loại `geo_point` hoặc `geo_shape` không?
2. Query có dùng hình học đơn giản nhất đáp ứng nghiệp vụ không?
3. Có thu hẹp phạm vi bằng tenant/status/time/filter phù hợp không?
4. Radius hoặc bounding box có lớn hơn nhu cầu không?
5. Geometry có quá nhiều vertex hoặc nhiều point trên một document không?
6. Có dùng `arc` hay `plane` theo yêu cầu độ chính xác đã xác nhận không?
7. Đã đo p50/p95/p99 và tải đồng thời trên dữ liệu gần production chưa?
8. Profile API đã được tắt trong benchmark và production chưa?
9. Có theo dõi ingest throughput sau khi thay mapping/geometry không?

## 14. Bài tập củng cố

1. **Coordinate order:** tạo ba document với object, array và string `geo_point`. Chứng minh chúng mô tả cùng vị trí và giải thích thứ tự từng định dạng.
2. **Range validation:** thử latitude `91`, longitude `181`, `NaN` và chuỗi không phải tọa độ. Ghi lại trường hợp nào bị reject hoặc normalize.
3. **Ignore malformed:** tạo mapping `ignore_malformed: true`, index một field sai định dạng và tìm document qua `_ignored`. Phân biệt với trường hợp `geo_point` ngoài range được normalize.
4. **Third dimension:** index `[lon,lat,altitude]` với `ignore_z_value` bật và tắt. Giải thích dữ liệu nào được giữ trong `_source` và chiều nào được dùng cho geo query.
5. **Polygon coercion:** thử polygon chưa đóng với `coerce: false` và `true`. Nêu giới hạn của việc tự đóng ring.
6. **Query cost:** benchmark `geo_bounding_box`, `geo_distance` và `geo_shape` trên cùng tập dữ liệu, cùng phạm vi kết quả.
7. **Shape complexity:** tạo hai polygon bao cùng khu vực nhưng có số vertex khác nhau. Đo thời gian index và query.
8. **Distance type:** so sánh `arc` và `plane` trong phạm vi nhỏ và khoảng cách dài. Đánh giá sai số và thời gian.
9. **Spatial relation:** tạo hai polygon giao nhau, nằm trong và bao chứa nhau; kiểm tra `intersects`, `within`, `contains`.
10. **Monitoring:** đề xuất dashboard theo dõi reject rate, `_ignored`, query p95, timeout và số vertex trung bình.

**Tiêu chí hoàn thành:** người học phát hiện được lỗi coordinate order/range/GeoJSON, giải thích chính xác các tùy chọn malformed, chọn đúng geo query theo yêu cầu, phân tích được yếu tố chi phí và xây dựng quy trình kiểm tra dữ liệu cùng benchmark có thể lặp lại.

## 15. Tài liệu tham khảo chính thức

- [Elastic — Geo point field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-point)
- [Elastic — Geo shape field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-shape)
- [Elastic — Ignore malformed](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/ignore-malformed)
- [Elastic — Geo queries](https://www.elastic.co/docs/reference/query-languages/query-dsl/geo-queries)
- [Elastic — Geo distance query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-distance-query)
- [Elastic — Geo bounding box query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-bounding-box-query)
- [Elastic — Geo shape query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-shape-query)
- [Elastic — Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile)

Các tùy chọn mapping và query có thể thay đổi theo phiên bản Elasticsearch. Hãy đối chiếu tài liệu của phiên bản đang chạy, kiểm tra dữ liệu mẫu trước khi bật chế độ tolerant và benchmark với phân bố geometry gần production.
