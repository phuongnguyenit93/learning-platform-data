# Geo Tile Grid, Geo Hash Grid và mức chi tiết bản đồ

## 1. Mục tiêu và bối cảnh

Bài thuộc chương **Dữ liệu địa lý** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Một ứng dụng bản đồ thường cần gom hàng nghìn hoặc hàng triệu vị trí thành các ô lưới để hiển thị mật độ cửa hàng, đơn hàng, chuyến xe, sự kiện hoặc điểm quan tâm. Nếu gửi từng điểm lên trình duyệt ở mức zoom toàn thành phố, bản đồ sẽ nặng, chồng lấn marker và khó đọc.

Elasticsearch cung cấp các bucket aggregation dạng lưới cho field địa lý kiểu geo_point. Hai loại quan trọng là **geotile_grid** và **geohash_grid**:

- geotile_grid chia bản đồ theo lưới tile Web Mercator, tương thích trực tiếp với hệ sinh thái bản đồ dạng XYZ/slippy map.
- geohash_grid nhóm điểm theo tiền tố geohash, một mã không gian dạng chuỗi có cấu trúc phân cấp.
- Cả hai trả về bucket cùng doc_count để ứng dụng tô màu, tạo heatmap hoặc biểu diễn cụm điểm.

Sau bài học, bạn có thể:

1. Giải thích cách một vị trí được ánh xạ vào tile hoặc geohash cell.
2. Chọn geotile_grid hay geohash_grid theo hệ thống bản đồ và cách lưu khóa.
3. Chọn precision theo zoom level, diện tích địa lý và mật độ dữ liệu.
4. Dùng bounds, query filter, size và shard_size để giới hạn kết quả.
5. Đọc bucket key và chuyển nó thành hình học hiển thị trên bản đồ.
6. Hiểu doc_count, multi-valued geo_point, geo_shape và các giới hạn của bucket count.
7. Kết hợp grid aggregation với metric sub-aggregation.
8. Thiết kế API bản đồ có lọc thời gian, trạng thái, tenant và viewport.
9. Tích hợp truy vấn vào Java/Spring Boot.
10. Tối ưu số bucket, latency, memory và độ ổn định khi người dùng zoom/pan.

> **Nguyên tắc:** Grid aggregation là cách gom các document theo ô không gian để hiển thị ở một mức chi tiết nhất định. Precision càng cao thì ô càng nhỏ và số bucket tiềm năng càng lớn. Chọn precision theo zoom và ngân sách truy vấn, không chọn mức cao nhất cho mọi request.

## 2. Từ tọa độ đến ô lưới

Một document thường có field geo_point chứa tọa độ latitude/longitude. Khi chạy grid aggregation, Elasticsearch ánh xạ mỗi điểm vào một cell theo quy tắc của grid. Cả geotile_grid và geohash_grid cũng hỗ trợ field geo_shape; khi dùng shape, một hình có thể giao với nhiều cell và được tính vào từng cell giao nhau.

~~~mermaid
flowchart TD
    DOC["Documents có geo_point / geo_shape"] --> FILTER["Query: thời gian, trạng thái, viewport"]
    FILTER --> GRID["geotile_grid hoặc geohash_grid"]
    GRID --> BUCKET["Bucket key + doc_count"]
    BUCKET --> API["API chuyển thành cell / center / bounds"]
    API --> MAP["Bản đồ: cluster, heatmap hoặc polygon"]
~~~

Một bucket không phải là một document. Nó đại diện cho một vùng không gian và chứa số document có vị trí rơi vào vùng đó.

Ví dụ, nếu bucket có doc_count = 42, có 42 document được aggregation đếm trong cell đó. Đây không nhất thiết là 42 người hoặc 42 địa điểm duy nhất; ý nghĩa phụ thuộc cách ứng dụng mô hình hóa document.

### 2.1. Chuẩn bị field geo_point

Grid aggregation cần field địa lý được map rõ ràng là geo_point hoặc geo_shape. Ví dụ mapping cho các điểm dịch vụ dùng geo_point:

~~~http
PUT /service-locations
{
  "mappings": {
    "properties": {
      "service_id": { "type": "keyword" },
      "service_type": { "type": "keyword" },
      "status": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "location": { "type": "geo_point" },
      "updated_at": { "type": "date" },
      "rating": { "type": "half_float" }
    }
  }
}
~~~

Có thể index geo_point bằng object latitude/longitude:

~~~http
PUT /service-locations/_doc/store-001
{
  "service_id": "store-001",
  "service_type": "store",
  "status": "open",
  "tenant_id": "tenant-a",
  "location": {
    "lat": 10.7769,
    "lon": 106.7009
  },
  "updated_at": "2026-11-29T02:00:00Z",
  "rating": 4.6
}
~~~

Elasticsearch hỗ trợ nhiều định dạng geo_point, bao gồm object lat/lon, chuỗi, geohash và mảng tọa độ. Với mảng, thứ tự là [longitude, latitude]. Với GeoJSON cũng dùng thứ tự kinh độ trước vĩ độ. Đây là nguồn lỗi phổ biến vì nhiều API khác nhận latitude trước longitude.

### 2.2. Tọa độ và phạm vi hợp lệ

- Latitude nằm trong khoảng -90 đến +90 độ.
- Longitude nằm trong khoảng -180 đến +180 độ.
- Web Mercator dùng cho geotile không biểu diễn được hai cực; phạm vi vĩ độ hữu ích bị giới hạn xấp xỉ ±85.05112878 độ.
- Không đổi thứ tự lat/lon giữa backend, GeoJSON, thư viện bản đồ và Elasticsearch.
- Chuẩn hóa tọa độ ở tầng ingest và xác thực trước khi index.

Nếu ứng dụng nhận tọa độ từ thiết bị, hãy kiểm tra giá trị null, NaN, infinity và giá trị ngoài phạm vi. Không tự động hoán đổi lat/lon chỉ vì một cặp tọa độ trông có vẻ không hợp lệ; hãy từ chối hoặc đưa vào luồng quarantine để tránh sửa sai âm thầm.

### 2.3. Khi nào dùng geo_shape?

Nếu document đại diện cho một vùng phủ dịch vụ, ranh giới quận hoặc khu vực giao hàng, có thể lưu hình học trong field geo_shape:

~~~json
{
  "mappings": {
    "properties": {
      "service_area": { "type": "geo_shape" }
    }
  }
}
~~~

Grid aggregation trên geo_shape đưa một shape vào mọi cell mà hình đó giao nhau. Vì vậy doc_count biểu thị số shape giao với cell, không phải số tâm hình học nằm trong cell. Khả năng aggregate geo_shape trong Elastic Stack phụ thuộc license; tài liệu hiện hành nêu các gói Gold, Platinum hoặc Enterprise. Hãy xác minh quyền sử dụng theo phiên bản và subscription của cluster. Nếu cần đếm điểm đại diện, index thêm một geo_point riêng và aggregate trên field đó.

## 3. geotile_grid: lưới tile Web Mercator

geotile_grid chia thế giới thành các tile theo hệ thống Web Mercator thường dùng trong bản đồ web. Tile có khóa theo cấu trúc:

~~~text
zoom/x/y
~~~

Trong đó:

- zoom là mức phóng đại.
- x là chỉ số tile theo chiều ngang.
- y là chỉ số tile theo chiều dọc.
- Ở zoom z, lưới có 2^z cột và 2^z hàng trên toàn thế giới.

Ví dụ key 12/3412/2047 có nghĩa là tile ở zoom 12, cột 3412, hàng 2047.

### 3.1. Precision và zoom level

Tham số precision của geotile_grid chính là zoom level của tile. Giá trị được hỗ trợ từ 0 đến 29.

| Precision | Số tile mỗi chiều | Tổng tile tiềm năng | Kích thước ngang xấp xỉ tại xích đạo |
|---:|---:|---:|---:|
| 0 | 1 | 1 | 40.075 km |
| 5 | 32 | 1.024 | 1.252 km |
| 8 | 256 | 65.536 | 156,5 km |
| 10 | 1.024 | 1.048.576 | 39,1 km |
| 12 | 4.096 | 16.777.216 | 9,8 km |
| 14 | 16.384 | 268 triệu | 2,45 km |
| 16 | 65.536 | hơn 4,2 tỷ | 611 m |
| 18 | 262.144 | hơn 68 tỷ | 153 m |
| 20 | 1.048.576 | hơn 1 nghìn tỷ | 38 m |

Kích thước trong bảng là độ rộng tile gần xích đạo và chỉ mang tính xấp xỉ. Trong phép chiếu Web Mercator, kích thước mặt đất giảm theo cos(latitude); cùng một zoom, tile ở vĩ độ cao có diện tích mặt đất nhỏ hơn tile ở xích đạo.

Không cần tạo toàn bộ tile tiềm năng. Aggregation chỉ trả các bucket có dữ liệu và nằm trong giới hạn truy vấn. Tuy vậy, precision cao vẫn có thể tạo rất nhiều bucket khi dữ liệu phân bố rộng. Precision 29 có thể tạo tile nhỏ hơn 10 cm mỗi cạnh và tốn nhiều RAM/kích thước kết quả; chỉ dùng khi đã giới hạn vùng và có nhu cầu thật sự.

### 3.2. Query geotile_grid cơ bản

~~~http
GET /service-locations/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "open"
    }
  },
  "aggs": {
    "service_tiles": {
      "geotile_grid": {
        "field": "location",
        "precision": 12,
        "size": 1000
      }
    }
  }
}
~~~

Query lấy các bucket tile ở zoom 12 cho document đang mở. size là số bucket tối đa trả về ở kết quả cuối, không phải số document mỗi bucket.

### 3.3. Response và bucket key

Response rút gọn:

~~~json
{
  "aggregations": {
    "service_tiles": {
      "buckets": [
        {
          "key": "12/3412/2047",
          "doc_count": 42
        },
        {
          "key": "12/3413/2047",
          "doc_count": 27
        }
      ]
    }
  }
}
~~~

Ứng dụng có thể dùng key để tính bounds của tile rồi vẽ polygon hoặc đặt marker ở tâm tile. Không nên coi key là tọa độ latitude/longitude; nó là định danh tile theo zoom/x/y.

### 3.4. Giới hạn khu vực bằng bounds

Nếu bản đồ chỉ hiển thị một viewport, hãy giới hạn grid bằng bounds:

~~~http
GET /service-locations/_search
{
  "size": 0,
  "aggs": {
    "visible_tiles": {
      "geotile_grid": {
        "field": "location",
        "precision": 13,
        "size": 2000,
        "bounds": {
          "top_left": {
            "lat": 11.2,
            "lon": 106.3
          },
          "bottom_right": {
            "lat": 10.3,
            "lon": 107.3
          }
        }
      }
    }
  }
}
~~~

bounds giới hạn vùng địa lý được aggregation xét. Đây là hình chữ nhật bao quanh viewport, không phải polygon tùy ý. Nếu vùng cần phân tích có hình dạng phức tạp, dùng geo_shape query trong query phase để lọc document, sau đó mới chạy grid aggregation.

### 3.5. Bounds trong aggregation và query filter

Hai cách giới hạn có mục đích khác nhau:

- bounds của grid aggregation giới hạn vùng bucket được tạo.
- geo_bounding_box hoặc geo_shape trong query giới hạn tập document đầu vào cho cả hits và aggregation.
- Nếu endpoint chỉ trả aggregation, có thể đặt size: 0 và dùng query filter để giảm tập dữ liệu.
- Nếu cần bảo đảm document ngoài quyền truy cập không ảnh hưởng kết quả, authorization filter phải ở query/backend; bounds không phải cơ chế bảo mật.

Ví dụ lọc viewport và trạng thái cùng lúc:

~~~http
GET /service-locations/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "open" } },
        {
          "geo_bounding_box": {
            "location": {
              "top_left": {
                "lat": 11.2,
                "lon": 106.3
              },
              "bottom_right": {
                "lat": 10.3,
                "lon": 107.3
              }
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "visible_tiles": {
      "geotile_grid": {
        "field": "location",
        "precision": 13,
        "size": 2000
      }
    }
  }
}
~~~

Khi query đã lọc viewport, bounds bổ sung trong aggregation có thể không cần thiết nếu cùng phạm vi. Chọn một nguồn phạm vi rõ ràng để tránh hai bộ bounds vô tình khác nhau.

## 4. Chọn zoom theo mức chi tiết bản đồ

Một bản đồ tương tác cần thay đổi precision theo zoom. Ở mức quốc gia, các tile lớn giúp tóm tắt mật độ. Khi người dùng zoom vào một quận hoặc khu phố, cần tile nhỏ hơn để phân biệt các cụm gần nhau.

Bảng khởi đầu tham khảo:

| Mức bản đồ | Zoom gợi ý | Mục tiêu |
|---|---:|---|
| Toàn quốc / vùng rộng | 4–6 | Mật độ tổng quát |
| Thành phố / tỉnh | 7–9 | Cụm theo khu vực |
| Quận / huyện | 10–12 | Phân bố địa phương |
| Phường / khu dân cư | 13–15 | Cụm đường phố |
| Khu vực nhỏ | 16–18 | Chi tiết cao, số bucket phải kiểm soát |

Đây là điểm bắt đầu, không phải mapping bắt buộc. Chọn precision dựa trên kích thước viewport theo pixel, mật độ điểm, số bucket mong muốn và độ trễ API.

### 4.1. Không tăng precision tuyến tính theo zoom

Số tile trên mỗi chiều tăng gấp đôi khi zoom tăng một bậc; tổng tile tiềm năng tăng gấp bốn. Nếu zoom tăng từ 10 lên 15, số tile tiềm năng trong cùng phạm vi toàn cầu tăng 1.024 lần.

Do đó, tăng precision một hoặc hai mức có thể làm số bucket tăng mạnh. Luôn giới hạn size và bounds, sau đó đo số bucket thực tế.

### 4.2. Chọn precision từ viewport

Một cách triển khai phổ biến:

1. Client gửi bounding box hiện tại và zoom level.
2. Backend kiểm tra bounding box, tenant và quyền truy cập.
3. Backend ánh xạ zoom vào precision được cho phép.
4. Elasticsearch chạy geo filter và grid aggregation.
5. Backend trả bucket key, doc_count và metadata cần cho bản đồ.
6. Client vẽ tile/cell hoặc marker cụm.

Không cho client tùy ý yêu cầu precision 29. Backend nên giới hạn precision tối đa theo SLO và cấu hình vận hành.

## 5. geohash_grid: lưới theo geohash

Geohash mã hóa vị trí thành chuỗi ký tự. Các ký tự đầu của geohash biểu diễn vùng rộng; càng thêm ký tự, cell càng nhỏ. Các điểm gần nhau thường chia sẻ tiền tố geohash dài hơn.

Ví dụ một geohash có dạng:

~~~text
w3gvk
~~~

geohash_grid gom document theo tiền tố geohash ở precision đã chọn. Khác geotile_grid, key là chuỗi geohash thay vì zoom/x/y.

### 5.1. Precision theo số ký tự

geohash_grid nhận precision theo số ký tự geohash trong khoảng 1 đến 12. API hiện hành cũng hỗ trợ chỉ định precision gần đúng bằng kích thước như 1km hoặc 10m; kiểm tra hỗ trợ của phiên bản Elasticsearch đang triển khai trước khi dùng dạng khoảng cách.

| Precision | Rộng × cao xấp xỉ tại xích đạo | Mục đích thường gặp |
|---:|---:|---|
| 1 | 5.009 km × 4.993 km | Vùng rất rộng |
| 2 | 1.252 km × 624 km | Khu vực lớn |
| 3 | 156,5 km × 156 km | Tỉnh/vùng đô thị lớn |
| 4 | 39,1 km × 19,5 km | Thành phố/khu vực |
| 5 | 4,9 km × 4,9 km | Quận hoặc cụm địa phương |
| 6 | 1,2 km × 609 m | Khu vực nhỏ |
| 7 | 153 m × 152 m | Khu phố |
| 8 | 38,2 m × 19 m | Cụm đường phố |
| 9 | 4,8 m × 4,8 m | Vị trí chi tiết |
| 10–12 | Từ khoảng 1,2 m đến vài cm | Phân tích rất chi tiết, chi phí cao |

Kích thước thay đổi theo vĩ độ; bảng là số liệu xấp xỉ tại xích đạo, không phải diện tích cố định trên toàn cầu. Cell geohash không vuông tuyệt đối vì geohash chia xen kẽ bit longitude và latitude. Precision 12 tạo cell nhỏ hơn một mét vuông và có thể rất tốn RAM/kích thước kết quả; hãy lọc vùng trước khi yêu cầu mức chi tiết cao.

### 5.2. Query geohash_grid

~~~http
GET /service-locations/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "open"
    }
  },
  "aggs": {
    "service_geohashes": {
      "geohash_grid": {
        "field": "location",
        "precision": 6,
        "size": 1000
      }
    }
  }
}
~~~

Response minh họa:

~~~json
{
  "aggregations": {
    "service_geohashes": {
      "buckets": [
        {
          "key": "w3gvkq",
          "doc_count": 42
        },
        {
          "key": "w3gvkr",
          "doc_count": 19
        }
      ]
    }
  }
}
~~~

Key geohash có thể được giải mã thành bounding box bằng thư viện geohash. Không tự xem chuỗi key như tên địa điểm hoặc tọa độ chính xác của một điểm.

### 5.3. Giới hạn khu vực

Có thể cung cấp bounds cho geohash_grid:

~~~http
GET /service-locations/_search
{
  "size": 0,
  "aggs": {
    "service_geohashes": {
      "geohash_grid": {
        "field": "location",
        "precision": 6,
        "size": 1000,
        "bounds": {
          "top_left": {
            "lat": 11.2,
            "lon": 106.3
          },
          "bottom_right": {
            "lat": 10.3,
            "lon": 107.3
          }
        }
      }
    }
  }
}
~~~

Kết hợp bounds với query filter nếu cần giới hạn tập document đầu vào. Như với geotile_grid, bounds là hình chữ nhật địa lý.

## 6. So sánh geotile_grid và geohash_grid

| Tiêu chí | geotile_grid | geohash_grid |
|---|---|---|
| Hệ thống phân ô | Web Mercator XYZ tile | Geohash prefix |
| Bucket key | zoom/x/y | Chuỗi geohash |
| Precision | Zoom 0–29 | Số ký tự geohash |
| Phù hợp | Bản đồ web dùng slippy tiles | Hệ thống dùng geohash hoặc cần mã cell dạng chuỗi |
| Kích thước cell | Tile vuông trên mặt phẳng Web Mercator; kích thước mặt đất thay đổi theo vĩ độ | Cell hình chữ nhật, kích thước thay đổi theo precision và vị trí |
| Chuyển thành bounds | Tính trực tiếp từ z/x/y | Giải mã geohash bằng thư viện |
| Tích hợp client | Dễ ghép với XYZ tile scheme | Cần decode geohash hoặc thư viện hỗ trợ |

Chọn geotile_grid khi frontend đã dùng bản đồ tile theo Web Mercator và cần gắn bucket với tile zoom/x/y. Chọn geohash_grid khi hệ thống đã lưu hoặc trao đổi geohash, hoặc cần một khóa cell phân cấp dạng chuỗi.

Hai aggregation đều nhóm dữ liệu địa lý; chúng không thay thế geo_distance query hay geo_shape query. Grid trả lời câu hỏi “điểm phân bố trong các cell nào?”, còn geo query trả lời “document nào nằm trong vùng hoặc gần vị trí này?”.

## 7. Tính bounds và tâm tile cho geotile key

Để vẽ tile, client/backend cần chuyển key z/x/y thành bounds. Có thể dùng công thức Web Mercator.

Với zoom z:

\[
n = 2^z
\]

Longitude của cạnh trái tile x:

\[
lon_{left} = \frac{x}{n}\times 360 - 180
\]

Longitude cạnh phải:

\[
lon_{right} = \frac{x+1}{n}\times 360 - 180
\]

Latitude cạnh trên tại hàng y:

\[
lat_{top} =
\arctan\left(\sinh\left(\pi\left(1-\frac{2y}{n}\right)\right)\right)
\times \frac{180}{\pi}
\]

Latitude cạnh dưới tại hàng y+1 được tính tương tự:

\[
lat_{bottom} =
\arctan\left(\sinh\left(\pi\left(1-\frac{2(y+1)}{n}\right)\right)\right)
\times \frac{180}{\pi}
\]

Tâm tile được tính tại x+0.5 và y+0.5. Nếu dùng thư viện bản đồ hỗ trợ XYZ tile, hãy ưu tiên hàm chuyển tile/bounds có sẵn để tránh sai số và lỗi thứ tự trục.

### 7.1. Ví dụ JavaScript ở frontend

Đây là hàm thuần để minh họa cách chuyển tile key thành bounds; có thể dùng thư viện bản đồ thay thế trong ứng dụng thực:

~~~javascript
function tileBounds(z, x, y) {
  const n = 2 ** z;

  const lon = (tileX) => (tileX / n) * 360 - 180;
  const lat = (tileY) => {
    const radians = Math.atan(
      Math.sinh(Math.PI * (1 - (2 * tileY) / n))
    );
    return (radians * 180) / Math.PI;
  };

  return {
    west: lon(x),
    east: lon(x + 1),
    north: lat(y),
    south: lat(y + 1)
  };
}
~~~

Hàm trả về west/east/north/south. Khi tạo GeoJSON polygon, tọa độ phải dùng [longitude, latitude] và vòng polygon phải đóng bằng cách lặp lại điểm đầu ở cuối.

## 8. Grid aggregation và số lượng document

### 8.1. doc_count có nghĩa gì?

doc_count là số document được aggregation đếm trong bucket. Nếu mỗi document biểu diễn một cửa hàng có một location, count gần với số cửa hàng trong cell. Nếu document biểu diễn sự kiện, count là số sự kiện.

Nếu document có nhiều geo_point trong cùng field, một document có thể đóng góp vào nhiều cell khác nhau. Vì vậy, tổng doc_count qua tất cả bucket không nhất thiết bằng số document duy nhất của query. Hãy xác định rõ document model trước khi gọi count là “số địa điểm”.

Nếu field là geo_shape, một document được tính vào mỗi cell mà hình học của nó giao nhau. Một polygon trải qua nhiều tile có thể xuất hiện trong nhiều bucket; doc_count lúc này là số shape giao cell, không phải số tâm polygon nằm trong cell. Vì vậy, tổng count qua các cell cũng có thể lớn hơn số document duy nhất.

### 8.2. Một document, nhiều điểm

Ví dụ document chứa nhiều vị trí:

~~~json
{
  "route_id": "R001",
  "checkpoints": [
    { "lat": 10.77, "lon": 106.70 },
    { "lat": 10.78, "lon": 106.71 },
    { "lat": 10.79, "lon": 106.72 }
  ]
}
~~~

Nếu field được map như geo_point multi-valued, một document có thể chạm nhiều cell. Nếu nghiệp vụ cần đếm checkpoint, tốt hơn mô hình hóa mỗi checkpoint thành document riêng hoặc dùng nested model và thiết kế phép đếm phù hợp.

### 8.3. Không cộng count từ các zoom khác nhau

Một tile ở zoom 10 chứa nhiều tile ở zoom 11. Count của tile cha và tổng count các tile con cùng mô tả dữ liệu trong các vùng lồng nhau. Không cộng kết quả ở nhiều precision với nhau vì sẽ đếm trùng.

Khi client zoom, hãy thay precision và chạy lại aggregation cho viewport mới. Không gộp bucket của hai mức zoom vào cùng một tập thống kê.

## 9. Kết hợp metric sub-aggregation

Grid bucket có thể chứa metric aggregation để bổ sung thông tin ngoài số lượng document.

Ví dụ tính rating trung bình và tổng giá trị dịch vụ trong từng tile:

~~~http
GET /service-locations/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "open"
    }
  },
  "aggs": {
    "service_tiles": {
      "geotile_grid": {
        "field": "location",
        "precision": 12,
        "size": 1000
      },
      "aggs": {
        "average_rating": {
          "avg": {
            "field": "rating"
          }
        },
        "service_count": {
          "value_count": {
            "field": "service_id"
          }
        }
      }
    }
  }
}
~~~

Có thể thêm sum, avg, min, max hoặc value_count tùy mô hình dữ liệu. Hãy nhớ:

- doc_count đếm document trong bucket.
- value_count đếm số giá trị có trong field, không phải distinct count.
- cardinality là ước lượng số giá trị duy nhất.
- avg chỉ tính trên document có giá trị field hợp lệ.

Metric giúp tạo bản đồ theo chất lượng, doanh thu hoặc mức độ hoạt động thay vì chỉ tô màu theo mật độ.

## 10. Lọc viewport, thời gian và loại dịch vụ

Một endpoint bản đồ thường nhận nhiều bộ lọc: viewport, thời gian, trạng thái, loại dịch vụ và tenant.

Ví dụ:

~~~http
GET /service-locations/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "open" } },
        { "terms": { "service_type": ["store", "pickup_point"] } },
        {
          "range": {
            "updated_at": {
              "gte": "2026-11-01T00:00:00Z",
              "lt": "2026-12-01T00:00:00Z"
            }
          }
        },
        {
          "geo_bounding_box": {
            "location": {
              "top_left": {
                "lat": 11.2,
                "lon": 106.3
              },
              "bottom_right": {
                "lat": 10.3,
                "lon": 107.3
              }
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "visible_tiles": {
      "geotile_grid": {
        "field": "location",
        "precision": 13,
        "size": 1500
      }
    }
  }
}
~~~

Đặt filter trong bool.filter để không cần tính relevance score. Tenant phải được xác định từ security context phía server; client không được tự ý thay tenant_id để đọc mật độ dữ liệu của tenant khác.

Nếu viewport cắt qua đường đổi ngày quốc tế và longitude bounds đi qua kinh tuyến ±180, hãy kiểm thử cách biểu diễn bounding box theo API và phiên bản Elasticsearch. Không tự sắp xếp lại west/east nếu chưa xử lý trường hợp crossing dateline.

## 11. size, shard_size và phân bố dữ liệu

### 11.1. size giới hạn số bucket cuối cùng

size là số bucket tối đa trả về. Nếu có hàng chục nghìn cell nhưng size chỉ 1.000, response chỉ chứa số bucket được chọn theo cơ chế xếp hạng của aggregation. Các cell bị lược bỏ không có nghĩa là không có document.

Với geotile_grid và geohash_grid, kết quả thường ưu tiên bucket có doc_count lớn. Nếu bản đồ chỉ vẽ top populated cells, size nhỏ có thể chấp nhận. Nếu cần phủ đều viewport, size phải đủ lớn hoặc chia viewport thành nhiều truy vấn/partition có kiểm soát.

### 11.2. shard_size

shard_size điều khiển số bucket candidate được lấy từ mỗi shard trước khi coordinator hợp nhất. Tăng shard_size có thể cải thiện khả năng giữ lại các bucket có dữ liệu rải rác nhưng làm tăng network và memory trung gian.

Tuning theo thứ tự:

1. Bắt đầu với size phù hợp UI.
2. Đo số bucket thực tế và tỷ lệ viewport được phủ.
3. Tăng shard_size nếu dữ liệu phân tán và bucket cần thiết bị bỏ qua.
4. Đo heap coordinator, response time và network.
5. Giữ giới hạn trên cho precision, size và shard_size.

Không mặc định tăng shard_size thật lớn để bù cho precision quá cao.

### 11.3. Đọc kết quả thiếu bucket

Nếu một cell không xuất hiện trong response, có thể do:

- Không có document trong cell.
- Cell nằm ngoài bounds hoặc query filter.
- Bucket bị giới hạn bởi size/shard_size.
- Document không có geo_point hợp lệ.
- Shard có lỗi hoặc request timeout.

Kiểm tra timed_out và _shards.failed trước khi hiển thị kết quả như dữ liệu đầy đủ. Nếu response không đầy đủ, UI nên thể hiện trạng thái hoặc retry thay vì tô vùng thiếu như thể mật độ bằng 0.

## 12. Thiết kế API bản đồ theo zoom và viewport

Một API tốt cần kiểm soát kích thước query và trả metadata đủ cho frontend.

### 12.1. Hợp đồng request gợi ý

~~~json
{
  "viewport": {
    "topLeft": {
      "lat": 11.2,
      "lon": 106.3
    },
    "bottomRight": {
      "lat": 10.3,
      "lon": 107.3
    }
  },
  "zoom": 12,
  "serviceTypes": ["store", "pickup_point"],
  "status": "open",
  "from": "2026-11-01T00:00:00Z",
  "to": "2026-12-01T00:00:00Z"
}
~~~

Backend xác thực:

- Latitude/longitude nằm trong phạm vi hợp lệ.
- topLeft thực sự ở phía trên và bên trái theo quy ước viewport thông thường.
- from nhỏ hơn to và khoảng thời gian không vượt giới hạn.
- serviceTypes thuộc danh sách cho phép.
- zoom nằm trong khoảng được backend hỗ trợ.
- Tenant/authorization đến từ security context.

### 12.2. Ánh xạ zoom sang precision

Ví dụ chính sách backend:

~~~java
int precisionForZoom(int zoom) {
    if (zoom <= 5) return 5;
    if (zoom <= 8) return 8;
    if (zoom <= 11) return 10;
    if (zoom <= 14) return 12;
    if (zoom <= 16) return 14;
    return 16;
}
~~~

Các ngưỡng trên chỉ là ví dụ để bắt đầu benchmark. Không dùng zoom client trực tiếp làm precision mà không có giới hạn. Ứng dụng có thể chọn geohash precision thay vì geotile zoom nếu API trả geohash cells.

### 12.3. Debounce và cache ở client

Khi người dùng kéo bản đồ liên tục, client có thể phát nhiều request. Dùng debounce/throttle để chỉ gọi sau khi viewport ổn định trong một khoảng ngắn. Có thể hủy request cũ nếu thư viện HTTP hỗ trợ cancellation.

Cache response theo các yếu tố:

- Index/alias hoặc phiên bản dữ liệu.
- Tenant và quyền truy cập.
- Bounding box đã chuẩn hóa.
- Precision.
- Filter thời gian, loại dịch vụ và trạng thái.
- Phiên bản query/schema.

Không dùng cache key thiếu tenant hoặc filter bảo mật. Không cache dữ liệu riêng tư ở tầng dùng chung giữa người dùng.

## 13. GeoHash Grid và GeoTile Grid trong bản đồ nhiều mức

### 13.1. Zoom out: gom cụm

Ở zoom thấp, nhiều điểm nằm gần nhau. Grid aggregation gom chúng thành cell lớn. Frontend có thể hiển thị:

- Circle có kích thước theo doc_count.
- Màu theo mật độ.
- Label số lượng.
- Heatmap dựa trên trọng số bucket.

### 13.2. Zoom in: tăng chi tiết

Khi zoom vào, backend chọn precision cao hơn. Một bucket cha có thể tách thành nhiều bucket con. Không cần gửi tất cả marker thô ngay khi zoom vừa tăng; chỉ trả độ chi tiết cần thiết cho viewport hiện tại.

### 13.3. Hysteresis để tránh nhấp nháy

Nếu precision thay đổi đúng tại một ngưỡng zoom, việc zoom lên/xuống quanh ranh giới có thể làm UI đổi chế độ liên tục. Có thể dùng hysteresis nhỏ hoặc debounce để ổn định việc đổi precision. Ví dụ chỉ tăng precision khi zoom vượt ngưỡng trên và chỉ giảm khi zoom xuống dưới ngưỡng thấp hơn một chút.

Đây là quyết định UX phía ứng dụng; Elasticsearch chỉ thực hiện aggregation theo precision được gửi.

## 14. Java và Spring Boot

### 14.1. Gửi geotile_grid bằng Java HttpClient và Jackson

Dùng Map để xây dựng JSON DSL thay vì nối chuỗi. Ví dụ Java 17:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public class MapTileAggregationClient {
    private final HttpClient httpClient = HttpClient.newHttpClient();
    private final ObjectMapper mapper = new ObjectMapper();
    private final String elasticsearchUrl;
    private final String apiKey;

    public MapTileAggregationClient(
            String elasticsearchUrl,
            String apiKey
    ) {
        this.elasticsearchUrl = elasticsearchUrl;
        this.apiKey = apiKey;
    }

    public String loadTiles(
            double topLat,
            double leftLon,
            double bottomLat,
            double rightLon,
            int precision
    ) throws Exception {
        Map<String, Object> body = Map.of(
            "size", 0,
            "query", Map.of(
                "term", Map.of("status", "open")
            ),
            "aggs", Map.of(
                "visible_tiles", Map.of(
                    "geotile_grid", Map.of(
                        "field", "location",
                        "precision", precision,
                        "size", 1500,
                        "bounds", Map.of(
                            "top_left", Map.of(
                                "lat", topLat,
                                "lon", leftLon
                            ),
                            "bottom_right", Map.of(
                                "lat", bottomLat,
                                "lon", rightLon
                            )
                        )
                    )
                )
            )
        );

        String json = mapper.writeValueAsString(body);
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                elasticsearchUrl + "/service-locations/_search"
            ))
            .header("Authorization", "ApiKey " + apiKey)
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IllegalStateException(
                "Grid aggregation failed: HTTP " + response.statusCode()
            );
        }

        return response.body();
    }
}
~~~

Ví dụ minh họa cách tạo request. Production cần cấu hình TLS, timeout, connection pooling, credential từ secret manager và kiểm tra quyền truy cập. Các tham số topLat/leftLon/bottomLat/rightLon phải được validate trước khi đưa vào query.

### 14.2. Parse bucket geotile

~~~java
JsonNode root = mapper.readTree(responseBody);
JsonNode buckets = root
    .path("aggregations")
    .path("visible_tiles")
    .path("buckets");

for (JsonNode bucket : buckets) {
    String tileKey = bucket.path("key").asText();
    long count = bucket.path("doc_count").asLong();

    // Parse tileKey theo cấu trúc zoom/x/y.
    // Tạo DTO gồm key, count và bounds để trả cho frontend.
}
~~~

Nên giữ tileKey như một chuỗi opaque ở tầng API nếu frontend đã có thư viện giải mã XYZ. Nếu backend tự tính bounds, cần kiểm thử công thức ở nhiều zoom và vĩ độ.

### 14.3. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp GeoPoint để ánh xạ tọa độ trong document:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.core.geo.GeoPoint;

@Document(indexName = "service-locations")
public class ServiceLocation {
    @Id
    private String serviceId;

    @Field(type = FieldType.Keyword)
    private String status;

    @Field(type = FieldType.GeoPoint)
    private GeoPoint location;

    public ServiceLocation() {
    }

    public ServiceLocation(
            String serviceId,
            String status,
            GeoPoint location
    ) {
        this.serviceId = serviceId;
        this.status = status;
        this.location = location;
    }
}
~~~

Có thể tạo GeoPoint bằng latitude và longitude theo constructor của phiên bản Spring Data đang dùng. Khi cần geotile_grid/geohash_grid, dùng NativeQuery/ElasticsearchOperations hoặc Java API Client để gửi aggregation DSL. Tên builder và cách đọc aggregation response thay đổi theo version; xác minh với dependency của dự án trước khi sao chép code vào production.

### 14.4. Tách DTO bản đồ khỏi document lưu trữ

Không trả toàn bộ _source của service location chỉ để vẽ grid. DTO phản hồi nên chứa những trường cần thiết như:

- bucket key.
- doc_count.
- bounds hoặc center nếu frontend cần.
- metric tổng hợp đã được cho phép hiển thị.
- precision và timestamp/phiên bản dữ liệu nếu cần.

Cách này giảm payload và tránh vô tình lộ thông tin địa điểm chi tiết khi người dùng chỉ cần mật độ theo cell.

## 15. Hiệu năng và vận hành

### 15.1. Precision là núm điều khiển cardinality

Tăng precision làm cell nhỏ hơn và số bucket tiềm năng tăng nhanh. Hãy giới hạn:

- Precision tối đa.
- size tối đa.
- shard_size tối đa.
- Diện tích viewport.
- Khoảng thời gian query.
- Số request bản đồ đồng thời.

Nếu viewport rộng và precision cao, hãy yêu cầu client zoom vào hoặc hạ precision tự động.

### 15.2. Filter trước aggregation

Dùng bool.filter để giới hạn tenant, status, service type và thời gian. Nếu chỉ cần grid, đặt size: 0 để bỏ hits. Geo bounding box query giúp giảm document đầu vào theo viewport.

Filter sớm làm giảm số document cần aggregation xử lý, nhưng không loại bỏ chi phí tạo bucket. Hãy benchmark với mật độ dữ liệu thật.

### 15.3. Shard topology và phân bố dữ liệu

Grid aggregation là distributed operation. Mỗi shard tạo bucket candidate rồi coordinator hợp nhất. Số shard quá lớn có thể tăng chi phí điều phối; phân bố dữ liệu lệch có thể khiến một số shard chịu nhiều công việc hơn.

Đo trên topology gần production. Không tăng primary shard chỉ để làm geospatial aggregation nhanh hơn nếu chưa có benchmark và đánh giá indexing/search trade-off.

### 15.4. Theo dõi

Theo dõi:

- Search latency P50/P95/P99.
- CPU, heap, GC của data node và coordinator.
- Search thread pool queue/rejections.
- Số bucket trả về và precision.
- Kích thước response.
- Shard failures, timeout và số document đầu vào.
- Tỷ lệ request bị giới hạn precision/size.

Dùng Profile API có kiểm soát khi điều tra truy vấn cụ thể. Profiling có overhead và không thay thế benchmark dưới tải đại diện.

## 16. Bảo mật và quyền riêng tư vị trí

Dữ liệu vị trí có thể nhạy cảm. Grid aggregation giảm độ chính xác hiển thị nhưng không tự động ẩn danh dữ liệu.

- Xác định tenant từ security context đã xác thực.
- Áp dụng authorization filter trong query trước aggregation.
- Không cho client tự chọn index, tenant hoặc field tùy ý.
- Không trả bucket quá chi tiết khi số document trong cell quá ít.
- Cân nhắc ngưỡng hiển thị tối thiểu (ví dụ chỉ hiển thị cell khi doc_count đạt ngưỡng nghiệp vụ).
- Hạn chế precision cao cho dữ liệu nhạy cảm như vị trí thiết bị hoặc nơi ở.
- Không log tọa độ chính xác, API key hoặc request chứa thông tin cá nhân nếu không cần.
- Kiểm soát quyền export dữ liệu gốc riêng với quyền xem bản đồ mật độ.

Ngưỡng doc_count ở UI là biện pháp giảm rò rỉ, không phải bảo đảm privacy tuyệt đối. Nếu dữ liệu có yêu cầu ẩn danh nghiêm ngặt, cần thiết kế phương pháp thống kê bảo vệ quyền riêng tư ở tầng dữ liệu và chính sách truy cập.

## 17. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Đảo latitude và longitude | Điểm xuất hiện sai quốc gia hoặc ngoài bản đồ | Thống nhất thứ tự; mảng geo_point và GeoJSON là [lon, lat] |
| Dùng grid aggregation trên field không phải geo_point | Query lỗi hoặc không có kết quả đúng | Kiểm tra mapping |
| Precision quá cao | Nhiều bucket, latency và memory tăng | Ánh xạ zoom sang precision có giới hạn |
| size quá nhỏ | Mất các cell ít document | Tăng size hoặc chia viewport |
| shard_size quá nhỏ | Candidate bucket bị bỏ ở shard | Benchmark và tăng có kiểm soát |
| Nhầm bucket key với tọa độ | Marker đặt sai vị trí | Decode z/x/y hoặc geohash thành bounds |
| Dùng bounds aggregation như authorization | Có thể lộ dữ liệu ngoài tenant | Lọc tenant ở query/backend |
| Chỉ dùng bounds mà không query viewport | Hits hoặc aggregation khác nhau ngoài dự kiến | Xác định rõ query scope và aggregation scope |
| Coi doc_count là số địa điểm duy nhất | Đếm sai với document multi-valued | Xem lại document model và field semantics |
| Cộng bucket ở nhiều precision | Đếm trùng vùng cha/con | Chỉ cộng trong cùng grid/precision và scope |
| Không kiểm tra timeout/shard failure | Bản đồ hiển thị thiếu cell như thể count bằng 0 | Kiểm tra response trước khi công bố |
| Gọi API liên tục khi pan/zoom | Tăng tải và response cũ ghi đè response mới | Debounce, cancel và gắn request sequence |
| Cache thiếu tenant/filter | Rò dữ liệu giữa người dùng | Cache key chứa toàn bộ scope và quyền |
| Hiển thị cell có count quá thấp | Có thể suy luận vị trí cá nhân | Áp dụng ngưỡng và chính sách privacy |

## 18. Bài tập thực hành

### Bài 1 — Tạo geo_point index

Tạo index service-locations với field location kiểu geo_point. Index ít nhất 1.000 điểm thuộc nhiều service type. Kiểm tra mapping và xác nhận tọa độ trên bản đồ.

### Bài 2 — geotile_grid ở nhiều zoom

Chạy geotile_grid với precision 8, 10, 12 và 14 trên cùng viewport. Ghi số bucket, tổng doc_count, latency và kích thước response. Giải thích sự thay đổi khi zoom.

### Bài 3 — geohash_grid

Chạy geohash_grid với precision 4, 5, 6 và 7. Dùng thư viện geohash để giải mã cell thành bounding box rồi hiển thị trên bản đồ. So sánh cell với geotile_grid ở khu vực tương đương.

### Bài 4 — Bounds và query filter

Chạy aggregation chỉ có bounds, sau đó thêm geo_bounding_box vào query. So sánh tập document, hits và bucket. Giải thích vì sao bounds của aggregation không thay thế query filter.

### Bài 5 — Metric trong cell

Lồng avg(rating), value_count(service_id) và một metric phù hợp vào grid bucket. Tạo heatmap theo count và một lớp màu khác theo rating trung bình.

### Bài 6 — Multi-valued geo_point

Index một document có nhiều checkpoint ở các cell khác nhau. Quan sát document có thể đóng góp vào nhiều bucket và giải thích vì sao tổng doc_count có thể vượt số document duy nhất.

### Bài 7 — API theo viewport

Xây dựng endpoint nhận viewport, zoom, service type và thời gian. Backend validate tọa độ, giới hạn precision, thêm tenant filter từ security context và trả DTO bucket.

### Bài 8 — Debounce và cache

Mô phỏng người dùng pan bản đồ liên tục. Thêm debounce/cancel, bảo đảm response cũ không ghi đè response mới. Kiểm tra cache key có tenant, filter, bounds và precision.

### Bài 9 — Ngưỡng privacy

Tạo dữ liệu vị trí giả lập. Thử ẩn cell có doc_count dưới 3, 5 và 10. Đánh giá ảnh hưởng đến tính hữu ích của bản đồ và nguy cơ suy luận từ cell lân cận.

## 19. Kiến thức cần ghi nhớ

- geotile_grid chia geo_point theo tile Web Mercator với key zoom/x/y; precision là zoom level từ 0 đến 29.
- geohash_grid chia geo_point theo tiền tố geohash; precision là số ký tự, từ 1 đến 12; API hiện hành còn hỗ trợ precision xấp xỉ theo kích thước khoảng cách.
- Cả hai grid aggregation cũng hỗ trợ geo_shape; một shape được tính vào các cell mà nó giao nhau. Kiểm tra license nếu aggregate geo_shape trong Elastic Stack.
- geotile phù hợp với XYZ/slippy map; geohash phù hợp khi hệ thống dùng geohash cell hoặc khóa chuỗi phân cấp.
- Precision càng cao, cell càng nhỏ và số bucket tiềm năng tăng nhanh; ánh xạ precision theo zoom và viewport.
- bounds giới hạn vùng aggregation; geo_bounding_box/geo_shape query giới hạn document đầu vào.
- size giới hạn bucket cuối; shard_size ảnh hưởng số candidate từ từng shard.
- Bucket key không phải tọa độ; cần decode thành bounds hoặc center trước khi vẽ.
- doc_count đếm document trong bucket; document multi-valued có thể đóng góp vào nhiều bucket.
- Không cộng bucket ở nhiều precision vì các cell cha/con chồng lấn.
- Kết hợp grid với metric sub-aggregation để tạo heatmap theo rating, doanh thu hoặc số lượng.
- Validate tọa độ và thứ tự [longitude, latitude] ở ranh giới hệ thống.
- Bảo vệ tenant và vị trí nhạy cảm bằng authorization query, giới hạn precision và ngưỡng hiển thị.
- Theo dõi latency, bucket count, memory, shard failures và timeout dưới tải thực tế.

Grid aggregation giúp Elasticsearch biến dữ liệu vị trí lớn thành các ô có thể hiển thị và phân tích trên bản đồ. Chất lượng trải nghiệm phụ thuộc vào việc chọn đúng grid, precision, viewport, giới hạn bucket và chính sách bảo vệ dữ liệu vị trí.
