# Geo Distance, Geo Bounds và Geo Centroid aggregation trong Elasticsearch

Một hệ thống giao hàng thường cần trả lời ba câu hỏi địa lý: có bao nhiêu cửa hàng nằm trong từng vành đai khoảng cách từ một kho trung tâm, vùng phân bố cửa hàng bao phủ tới đâu, và tâm phân bố của các điểm cửa hàng nằm ở đâu. Elasticsearch cung cấp ba aggregation tương ứng:

- **Geo Distance aggregation:** chia document thành các bucket theo khoảng cách từ một điểm gốc.
- **Geo Bounds aggregation:** tính hộp giới hạn bao quanh các điểm địa lý được tổng hợp.
- **Geo Centroid aggregation:** tính điểm tâm đại diện cho tập các điểm địa lý.

Ba phép tổng hợp này làm việc trên field địa lý trong document. Chúng thường được dùng cùng query/filter địa lý, Terms aggregation và các metric aggregation khác để xây dựng báo cáo vùng, phân tích mạng lưới chi nhánh hoặc hỗ trợ vận hành logistics.

Bài học thuộc chương **Dữ liệu địa lý** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation và vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Nội dung tập trung vào cách cấu hình và diễn giải Geo Distance, Geo Bounds và Geo Centroid aggregation trên field geo_point.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt Geo Distance, Geo Bounds và Geo Centroid aggregation.
2. Khai báo mapping geo_point và index tọa độ đúng thứ tự.
3. Dùng Geo Distance aggregation để phân nhóm document theo các khoảng cách.
4. Chọn đơn vị đo và distance_type phù hợp.
5. Đọc kết quả bounds gồm top_left và bottom_right.
6. Đọc centroid location và count, hiểu giới hạn của điểm tâm đại diện.
7. Lồng các geo aggregation bên trong Terms hoặc Filter aggregation.
8. Phân biệt geo aggregation với geo query có tên gần giống.
9. Xử lý field thiếu, nhiều điểm và dữ liệu tọa độ không hợp lệ.
10. Kiểm tra kết quả, hiệu năng và độ phù hợp nghiệp vụ trước khi đưa vào production.

## 2. Ba câu hỏi, ba aggregation

| Aggregation | Câu hỏi trả lời | Kiểu kết quả |
|---|---|---|
| geo_distance | Có bao nhiêu document nằm trong từng khoảng cách từ điểm gốc? | Nhiều bucket theo range |
| geo_bounds | Hộp địa lý nào bao quanh tất cả các điểm? | Hai góc của bounding box |
| geo_centroid | Tâm đại diện của tập điểm nằm ở đâu? | Một geo point và số điểm được tính |

Ví dụ với mạng lưới cửa hàng:

- Geo Distance: đếm cửa hàng trong bán kính 2 km, từ 2 đến 5 km và ngoài 5 km tính từ kho.
- Geo Bounds: xác định phạm vi địa lý bao quanh các cửa hàng đang hoạt động.
- Geo Centroid: tìm điểm tâm của mạng lưới cửa hàng để hỗ trợ phân tích hoặc hiển thị.

Các aggregation có thể chạy trong cùng request. Tuy nhiên, mỗi kết quả có ý nghĩa khác nhau: bounding box không phải bán kính, centroid không phải địa chỉ cửa hàng gần nhất, và số document trong distance bucket không phải khoảng cách của từng document.

## 3. Dữ liệu địa lý trong Elasticsearch

### 3.1. geo_point

geo_point biểu diễn một vị trí trên bề mặt Trái Đất bằng vĩ độ (latitude) và kinh độ (longitude). Field này phù hợp với:

- Cửa hàng, kho hàng, trạm giao nhận.
- Thiết bị GPS, phương tiện và vị trí sự kiện.
- Điểm check-in hoặc vị trí người dùng được phép lưu trữ.

Ví dụ mapping:

```http
PUT /geo_store_demo
{
  "mappings": {
    "properties": {
      "store_id": { "type": "keyword" },
      "store_name": { "type": "text" },
      "region": { "type": "keyword" },
      "status": { "type": "keyword" },
      "location": { "type": "geo_point" },
      "updated_at": { "type": "date" }
    }
  }
}
```

Các Geo Distance, Geo Bounds và Geo Centroid aggregation trong bài sử dụng field location có kiểu geo_point.

### 3.2. Các cách biểu diễn geo_point

Elasticsearch chấp nhận nhiều dạng biểu diễn tọa độ. Phải chú ý thứ tự latitude/longitude:

| Dạng | Ví dụ | Thứ tự |
|---|---|---|
| Object | {"lat": 21.0285, "lon": 105.8542} | Tên thuộc tính rõ ràng |
| String | "21.0285,105.8542" | latitude, longitude |
| Array | [105.8542, 21.0285] | longitude, latitude |
| GeoJSON point | {"type":"Point","coordinates":[105.8542,21.0285]} | longitude, latitude |

Để giảm nhầm lẫn, ví dụ trong bài ưu tiên object có lat và lon.

Hai lỗi phổ biến:

- Đảo latitude và longitude khi gửi mảng hoặc GeoJSON.
- Gửi longitude ngoài khoảng -180 đến 180 hoặc latitude ngoài khoảng -90 đến 90.

Khi tọa độ bị đảo, document vẫn có thể được index nếu các số nằm trong phạm vi hợp lệ, nhưng vị trí sẽ sai. Hãy kiểm tra cả miền giá trị lẫn vị trí hiển thị trên bản đồ.

### 3.3. geo_point và geo_shape

geo_point lưu các điểm. geo_shape phù hợp với hình học như polygon, multipolygon, line string hoặc vùng biên phức tạp. Nếu nghiệp vụ cần tính vùng hành chính, tuyến đường hoặc vùng phủ dịch vụ, hãy chọn geo_shape cho dữ liệu hình học tương ứng. Ba aggregation của bài này được thiết kế để tổng hợp các geo_point.

## 4. Index dữ liệu mẫu

Ta tạo index geo_store_demo để phân tích các cửa hàng quanh một điểm gốc giả định tại Hà Nội. Các tọa độ bên dưới là dữ liệu thực hành minh họa, không phải danh sách cửa hàng có thật.

Điểm gốc:

```json
{
  "lat": 21.0285,
  "lon": 105.8542
}
```

### 4.1. Index các cửa hàng

```http
PUT /geo_store_demo/_doc/s-001
{
  "store_id": "s-001",
  "store_name": "Central Hub",
  "region": "central",
  "status": "active",
  "location": { "lat": 21.0285, "lon": 105.8542 },
  "updated_at": "2026-11-01T08:00:00Z"
}

PUT /geo_store_demo/_doc/s-002
{
  "store_id": "s-002",
  "store_name": "North Point",
  "region": "north",
  "status": "active",
  "location": { "lat": 21.0335, "lon": 105.8580 },
  "updated_at": "2026-11-02T08:00:00Z"
}

PUT /geo_store_demo/_doc/s-003
{
  "store_id": "s-003",
  "store_name": "East Point",
  "region": "east",
  "status": "active",
  "location": { "lat": 21.0400, "lon": 105.8700 },
  "updated_at": "2026-11-03T08:00:00Z"
}

PUT /geo_store_demo/_doc/s-004
{
  "store_id": "s-004",
  "store_name": "South Point",
  "region": "south",
  "status": "active",
  "location": { "lat": 21.0150, "lon": 105.8400 },
  "updated_at": "2026-11-04T08:00:00Z"
}

PUT /geo_store_demo/_doc/s-005
{
  "store_id": "s-005",
  "store_name": "West Point",
  "region": "west",
  "status": "active",
  "location": { "lat": 21.0550, "lon": 105.8800 },
  "updated_at": "2026-11-05T08:00:00Z"
}

PUT /geo_store_demo/_doc/s-006
{
  "store_id": "s-006",
  "store_name": "Outer Point",
  "region": "outer",
  "status": "active",
  "location": { "lat": 21.0800, "lon": 105.9200 },
  "updated_at": "2026-11-06T08:00:00Z"
}

PUT /geo_store_demo/_doc/s-007
{
  "store_id": "s-007",
  "store_name": "Inactive Point",
  "region": "north",
  "status": "inactive",
  "location": { "lat": 21.0600, "lon": 105.9000 },
  "updated_at": "2026-11-07T08:00:00Z"
}

PUT /geo_store_demo/_doc/s-008
{
  "store_id": "s-008",
  "store_name": "No Location Point",
  "region": "unknown",
  "status": "active",
  "updated_at": "2026-11-08T08:00:00Z"
}

POST /geo_store_demo/_refresh
```

Document s-008 không có location để minh họa cách aggregation xử lý document thiếu geo_point. s-007 có vị trí hợp lệ nhưng status inactive; một số ví dụ sẽ loại document này bằng query filter.

### 4.2. Kiểm tra mapping và dữ liệu

```http
GET /geo_store_demo/_mapping

GET /geo_store_demo/_search
{
  "size": 10,
  "_source": ["store_id", "region", "status", "location"],
  "query": {
    "match_all": {}
  }
}
```

Trước khi chạy aggregation, xác nhận:

- location thực sự có mapping geo_point.
- Tọa độ đã index đúng thứ tự.
- Các document thiếu location được hiểu đúng theo nghiệp vụ.
- Filter status được áp dụng nếu báo cáo chỉ tính cửa hàng active.

## 5. Geo Distance aggregation

Geo Distance aggregation là một bucket aggregation. Nó chia document thành các bucket dựa trên khoảng cách giữa điểm gốc origin và giá trị geo_point của document.

### 5.1. Cú pháp cơ bản

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "stores_by_distance": {
      "geo_distance": {
        "field": "location",
        "origin": {
          "lat": 21.0285,
          "lon": 105.8542
        },
        "unit": "km",
        "distance_type": "arc",
        "ranges": [
          { "key": "within_2km", "to": 2 },
          { "key": "from_2_to_5km", "from": 2, "to": 5 },
          { "key": "beyond_5km", "from": 5 }
        ]
      }
    }
  }
}
```

Các thành phần:

- field: field geo_point cần đo khoảng cách.
- origin: tọa độ điểm gốc.
- unit: đơn vị của các mốc range.
- distance_type: cách tính khoảng cách.
- ranges: danh sách các khoảng cách tạo thành bucket.
- key: tên bucket tùy chọn để response dễ đọc.

### 5.2. Đọc response

Response có dạng:

```json
{
  "aggregations": {
    "stores_by_distance": {
      "buckets": [
        {
          "key": "within_2km",
          "from": 0.0,
          "to": 2.0,
          "doc_count": 2
        },
        {
          "key": "from_2_to_5km",
          "from": 2.0,
          "to": 5.0,
          "doc_count": 3
        },
        {
          "key": "beyond_5km",
          "from": 5.0,
          "doc_count": 1
        }
      ]
    }
  }
}
```

Đây là cấu trúc response minh họa; số document thực tế cần được xác nhận trên cluster với dữ liệu đã index. Mỗi bucket có doc_count là số document thuộc khoảng cách tương ứng.

### 5.3. Biên của range

Các range dùng quy ước:

- from là cận dưới bao gồm.
- to là cận trên không bao gồm.
- Nếu không có from, khoảng bắt đầu từ 0.
- Nếu không có to, khoảng không có cận trên.

Vì vậy hai range liên tiếp to: 2 và from: 2 không chồng lấp tại mốc 2. Document đúng tại khoảng cách 2 km thuộc range thứ hai.

Khi thiết kế nhiều range, hãy tránh khoảng trống hoặc khoảng chồng lấp ngoài ý muốn. Nếu range chồng lấp, một document có thể thuộc nhiều bucket; điều này có thể làm tổng doc_count của các bucket lớn hơn số document duy nhất.

### 5.4. Các đơn vị khoảng cách

Geo Distance aggregation hỗ trợ các đơn vị khoảng cách thông dụng:

| Đơn vị | Ký hiệu |
|---|---|
| Millimeter | mm |
| Centimeter | cm |
| Meter | m |
| Kilometer | km |
| Inch | in |
| Feet | ft |
| Yard | yd |
| Mile | mi |
| Nautical mile | nmi |

Chọn một đơn vị thống nhất cho mọi range trong aggregation. Nếu ứng dụng cần lưu khoảng cách hoặc hiển thị nhiều đơn vị, hãy chuyển đổi ở tầng API và ghi rõ đơn vị trong tên trường/response.

### 5.5. distance_type: arc và plane

distance_type xác định cách tính khoảng cách:

| Giá trị | Đặc điểm | Khi cân nhắc |
|---|---|---|
| arc | Tính khoảng cách theo cung trên bề mặt Trái Đất; phù hợp hơn cho khoảng cách địa lý nói chung | Lựa chọn mặc định cho phần lớn bài toán |
| plane | Dùng phép tính phẳng nhanh hơn trong một số trường hợp nhưng kém chính xác hơn khi phạm vi lớn | Chỉ dùng khi phạm vi nhỏ và đã đo sai số chấp nhận được |

Không chọn plane chỉ vì tên gọi có vẻ đơn giản hoặc nhanh hơn. Hãy kiểm tra sai số tại vĩ độ, khoảng cách và quy mô địa lý thực tế của hệ thống.

## 6. Geo Distance aggregation lồng theo nhóm

Có thể đặt Geo Distance aggregation bên trong Terms aggregation để phân tích từng region:

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "by_region": {
      "terms": {
        "field": "region",
        "size": 20
      },
      "aggs": {
        "distance_from_hub": {
          "geo_distance": {
            "field": "location",
            "origin": {
              "lat": 21.0285,
              "lon": 105.8542
            },
            "unit": "km",
            "ranges": [
              { "to": 2 },
              { "from": 2, "to": 5 },
              { "from": 5 }
            ]
          }
        }
      }
    }
  }
}
```

Kết quả tạo các region bucket; trong mỗi region, aggregation con tiếp tục chia document theo khoảng cách từ hub. Cách lồng này hữu ích khi dashboard cần xem vùng nào có nhiều cửa hàng gần hoặc xa trung tâm.

### 6.1. Thêm metric vào từng distance bucket

Có thể tính số cửa hàng và một metric khác trong từng range:

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "distance_bands": {
      "geo_distance": {
        "field": "location",
        "origin": {
          "lat": 21.0285,
          "lon": 105.8542
        },
        "unit": "km",
        "ranges": [
          { "key": "near", "to": 2 },
          { "key": "middle", "from": 2, "to": 5 },
          { "key": "far", "from": 5 }
        ]
      },
      "aggs": {
        "stores_by_region": {
          "terms": {
            "field": "region",
            "size": 10
          }
        }
      }
    }
  }
}
```

Trong mỗi distance bucket, stores_by_region chia tiếp số cửa hàng theo region. Có thể thay bằng các metric phù hợp nếu document có dữ liệu số như doanh thu, số đơn hoặc thời gian giao hàng.

## 7. Geo Bounds aggregation

Geo Bounds aggregation tính bounding box bao quanh các geo point trong tập document được chọn. Kết quả gồm hai góc:

- top_left: góc phía trên bên trái của hộp.
- bottom_right: góc phía dưới bên phải của hộp.

### 7.1. Cú pháp

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "store_coverage": {
      "geo_bounds": {
        "field": "location"
      }
    }
  }
}
```

Response có dạng:

```json
{
  "aggregations": {
    "store_coverage": {
      "bounds": {
        "top_left": {
          "lat": 21.0800,
          "lon": 105.8400
        },
        "bottom_right": {
          "lat": 21.0150,
          "lon": 105.9200
        }
      }
    }
  }
}
```

Các tọa độ response trên chỉ minh họa cấu trúc. Giá trị thực tế được tính từ toàn bộ điểm hợp lệ trong tập document khớp query.

### 7.2. Ý nghĩa bounding box

Bounding box là hình chữ nhật theo tọa độ địa lý bao quanh các điểm:

- Latitude lớn hơn nằm về phía bắc.
- Latitude nhỏ hơn nằm về phía nam.
- Longitude nhỏ hơn nằm về phía tây.
- Longitude lớn hơn nằm về phía đông, ngoại trừ trường hợp hộp đi qua kinh tuyến 180 độ.

Bounding box phù hợp để:

- Xác định phạm vi bản đồ cần hiển thị.
- Ước lượng vùng bao phủ của mạng lưới chi nhánh.
- Tạo giới hạn không gian sơ bộ cho một bước xử lý tiếp theo.

Bounding box không phải polygon biên thực tế. Nó có thể bao gồm nhiều khu vực không có điểm nào, đặc biệt khi các điểm phân bố thành hình chữ L, dọc bờ biển hoặc rải rác trên diện rộng.

### 7.3. wrap_longitude

Geo Bounds hỗ trợ wrap_longitude để điều khiển cách xử lý hộp bao khi các điểm nằm hai phía kinh tuyến 180 độ (antimeridian). Ví dụ:

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "aggs": {
    "coverage": {
      "geo_bounds": {
        "field": "location",
        "wrap_longitude": true
      }
    }
  }
}
```

Giá trị mặc định cho phép xử lý wrap longitude. Với dữ liệu toàn cầu gần đường đổi ngày, hãy kiểm tra top_left và bottom_right trên bản đồ của ứng dụng; không giả định longitude nhỏ nhất và lớn nhất luôn tạo ra hộp ngắn nhất theo hướng địa lý.

### 7.4. Geo Bounds theo từng nhóm

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "by_region": {
      "terms": {
        "field": "region",
        "size": 20
      },
      "aggs": {
        "region_bounds": {
          "geo_bounds": {
            "field": "location"
          }
        }
      }
    }
  }
}
```

Mỗi bucket region có bounding box riêng. Nếu một region không có document với location hợp lệ, cần xử lý kết quả thiếu bounds ở tầng ứng dụng.

## 8. Geo Centroid aggregation

Geo Centroid aggregation tính điểm tâm đại diện của tập geo point. Kết quả gồm tọa độ centroid và số điểm được dùng trong phép tính.

### 8.1. Cú pháp

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "store_center": {
      "geo_centroid": {
        "field": "location"
      }
    }
  }
}
```

Response có dạng:

```json
{
  "aggregations": {
    "store_center": {
      "location": {
        "lat": 21.04,
        "lon": 105.87
      },
      "count": 6
    }
  }
}
```

Tọa độ và count trong ví dụ chỉ minh họa cấu trúc response. count phản ánh số geo point được tính; document thiếu location không đóng góp điểm.

### 8.2. Centroid không phải cửa hàng gần nhất

Centroid là điểm đại diện tính từ tập tọa độ. Điểm này:

- Có thể nằm giữa các cửa hàng dù không có cửa hàng nào tại đó.
- Không nhất thiết nằm trên đường giao thông hoặc trong vùng có thể xây kho.
- Không nhất thiết là vị trí có dân số, doanh thu hoặc nhu cầu lớn nhất.
- Không nhất thiết là điểm tối ưu cho bài toán giao hàng.

Nếu cần chọn một cửa hàng thực tế gần tâm, có thể lấy centroid trước, sau đó chạy một search query hoặc tính khoảng cách tới các cửa hàng để tìm điểm gần nhất. Đó là một bước riêng sau aggregation.

### 8.3. Count là số điểm, không luôn là số document

Với mapping geo_point một giá trị cho mỗi document, count thường tương ứng số document có vị trí. Nếu field là mảng nhiều geo_point, một document có thể đóng góp nhiều điểm. Vì vậy không nên luôn diễn giải count là số document duy nhất khi dữ liệu cho phép nhiều vị trí trong một document.

### 8.4. Centroid theo từng nhóm

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "by_region": {
      "terms": {
        "field": "region",
        "size": 20
      },
      "aggs": {
        "region_center": {
          "geo_centroid": {
            "field": "location"
          }
        }
      }
    }
  }
}
```

Kết quả cung cấp tâm phân bố điểm theo từng region. Có thể dùng centroid này làm marker tổng quan trên bản đồ, nhưng cần ghi rõ đó là tâm tính toán, không phải địa chỉ đại diện chính thức của vùng.

## 9. Kết hợp Geo Distance, Geo Bounds và Geo Centroid

Một dashboard mạng lưới cửa hàng có thể cần cả ba thông tin trong cùng request:

1. Số cửa hàng theo khoảng cách từ hub.
2. Phạm vi địa lý bao quanh các cửa hàng.
3. Tâm phân bố của các cửa hàng.

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "distance_bands": {
      "geo_distance": {
        "field": "location",
        "origin": {
          "lat": 21.0285,
          "lon": 105.8542
        },
        "unit": "km",
        "distance_type": "arc",
        "ranges": [
          { "key": "near", "to": 2 },
          { "key": "middle", "from": 2, "to": 5 },
          { "key": "far", "from": 5 }
        ]
      }
    },
    "coverage_bounds": {
      "geo_bounds": {
        "field": "location"
      }
    },
    "network_centroid": {
      "geo_centroid": {
        "field": "location"
      }
    }
  }
}
```

Các aggregation cùng dùng một tập document do query status=active chọn. Chúng trả ba góc nhìn khác nhau:

- distance_bands.buckets: phân bố số document theo khoảng cách.
- coverage_bounds.bounds: hai góc của hộp bao.
- network_centroid.location: điểm tâm đại diện; count cho biết số điểm tham gia.

Đây là một request tổng hợp phù hợp cho dashboard khi các phép tính cần cùng query context. Nếu từng metric cần tập document khác nhau, dùng Filter aggregation hoặc request riêng với điều kiện rõ ràng.

## 10. Phân biệt aggregation với geo query

Elasticsearch có các query và aggregation dùng tên gần giống nhau. Chúng giải quyết mục tiêu khác nhau:

| Thành phần | Loại | Mục đích |
|---|---|---|
| geo_distance query | Query | Chọn document nằm trong khoảng cách từ origin |
| geo_distance aggregation | Bucket aggregation | Chia document thành các bucket khoảng cách |
| geo_bounding_box query | Query | Chọn document có điểm nằm trong hộp tọa độ |
| geo_bounds aggregation | Metric aggregation | Tính hộp bao quanh các điểm trong tập document |
| geo_centroid aggregation | Metric aggregation | Tính điểm tâm của các geo point |

### 10.1. Dùng geo_distance query để lọc trước

Ví dụ chỉ lấy cửa hàng trong bán kính 5 km rồi tính centroid và bounds trên tập đó:

```http
GET /geo_store_demo/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        {
          "geo_distance": {
            "distance": "5km",
            "location": {
              "lat": 21.0285,
              "lon": 105.8542
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "nearby_bounds": {
      "geo_bounds": {
        "field": "location"
      }
    },
    "nearby_center": {
      "geo_centroid": {
        "field": "location"
      }
    }
  }
}
```

Ở đây query loại document ngoài bán kính 5 km trước khi aggregation chạy. Bounds và centroid chỉ tính trên các cửa hàng active nằm trong vùng đó.

### 10.2. Vừa lọc vừa phân nhóm

Có thể dùng geo_distance query để giới hạn phạm vi lớn, rồi dùng Geo Distance aggregation để chia các bucket chi tiết hơn trong phạm vi đã lọc. Hãy chắc chắn các range aggregation nằm trong phạm vi query; nếu query đã loại các điểm ngoài 5 km thì bucket from: 5 trở lên sẽ không có document.

## 11. Field thiếu, nhiều điểm và dữ liệu không hợp lệ

### 11.1. Document không có geo_point

Document không có giá trị hợp lệ cho field geo_point không đóng góp vị trí vào các geo aggregation. Trong lab, s-008 thiếu location:

- Không có khoảng cách để xếp vào Geo Distance bucket.
- Không thể mở rộng Geo Bounds bằng document đó.
- Không đóng góp vào Geo Centroid count hoặc tọa độ.

Nếu cần thống kê số document thiếu vị trí, hãy tạo một query/filter riêng dựa trên exists hoặc dùng các bucket phù hợp để đếm dữ liệu thiếu.

### 11.2. Một document có nhiều geo_point

Field geo_point có thể chứa nhiều vị trí. Khi đó cần phân biệt:

- Số document.
- Số điểm địa lý.
- Khoảng cách gần nhất hay khoảng cách của từng điểm.

Các geo aggregation có thể xử lý giá trị nhiều điểm theo semantics của từng aggregation. Nếu một document đại diện cho nhiều cửa hàng hoặc nhiều điểm giao nhận, hãy kiểm tra kết quả với dữ liệu kiểm thử của phiên bản Elasticsearch đang dùng và thiết kế schema sao cho đơn vị đếm không mơ hồ. Nếu mỗi vị trí là một thực thể độc lập cần phân nhóm, thường nên index mỗi thực thể thành document riêng.

### 11.3. Tọa độ sai

Tọa độ không hợp lệ có thể bị từ chối khi index hoặc xử lý theo cấu hình mapping. Không nên âm thầm chấp nhận dữ liệu sai rồi kỳ vọng aggregation sửa được.

Quy trình ingest nên:

- Kiểm tra latitude trong khoảng -90 đến 90.
- Kiểm tra longitude trong khoảng -180 đến 180.
- Chuẩn hóa thứ tự tọa độ từ nguồn GPS/GeoJSON.
- Xác thực null, chuỗi rỗng và kiểu dữ liệu.
- Ghi nhận lỗi hoặc đưa document sai vào luồng xử lý riêng.

## 12. Hiệu năng và cách thiết kế aggregation

Các geo aggregation phải đọc giá trị địa lý của tập document được chọn. Chi phí phụ thuộc số document, số shard, số bucket, độ phức tạp query và số lượng aggregation con.

### 12.1. Giảm tập document trước aggregation

Nếu chỉ cần cửa hàng active trong một quốc gia hoặc một tenant, hãy đưa điều kiện đó vào query/filter trước khi tính geo aggregation. Điều này giảm số document cần tham gia các bước tổng hợp.

### 12.2. Không tạo range quá nhỏ một cách tùy tiện

Geo Distance aggregation có thể tạo nhiều bucket nếu ứng dụng sinh hàng loạt range. Hãy chọn số khoảng cách phù hợp với câu hỏi nghiệp vụ, tránh hàng trăm bucket gần nhau mà dashboard không sử dụng.

### 12.3. Chọn distance_type phù hợp

Dùng arc khi độ chính xác địa lý là ưu tiên. Chỉ cân nhắc plane cho phạm vi nhỏ, khi sai số đã được kiểm thử và có lý do hiệu năng rõ ràng.

### 12.4. Lồng aggregation có kiểm soát

Geo aggregation có thể nằm trong Terms/Filter aggregation và ngược lại. Tuy nhiên, nhiều chiều bucket nhân với nhau có thể tạo cây aggregation lớn. Hãy:

- Giới hạn terms.size.
- Giới hạn số range distance.
- Chỉ thêm bounds/centroid khi client thực sự cần.
- Dùng query filter để giới hạn document.
- Theo dõi latency, heap, circuit breaker và kích thước response.

### 12.5. Đừng dùng centroid như thuật toán tối ưu vị trí

Centroid là thống kê mô tả. Nó không tối ưu theo thời gian di chuyển, mạng lưới đường, chi phí, dân số hoặc nhu cầu. Nếu cần chọn vị trí kho mới, phải kết hợp dữ liệu nhu cầu, ràng buộc địa lý và thuật toán tối ưu phù hợp.

## 13. Những lỗi thường gặp

**Lỗi 1 — Đảo latitude và longitude.** Object dùng tên lat/lon; array và GeoJSON dùng longitude trước latitude.

**Lỗi 2 — Dùng field không phải geo_point.** Các geo aggregation trong bài cần field địa lý tương thích, thông thường là geo_point.

**Lỗi 3 — Nhầm Geo Distance aggregation với geo_distance query.** Query lọc document theo bán kính; aggregation chia document thành các range bucket.

**Lỗi 4 — Nghĩ Geo Bounds trả polygon biên thực tế.** Nó chỉ trả bounding box, có thể chứa vùng không có điểm.

**Lỗi 5 — Nghĩ centroid là vị trí cửa hàng gần nhất.** Centroid có thể không trùng với bất kỳ document nào.

**Lỗi 6 — Nghĩ count của centroid luôn là số document.** Với field nhiều geo point, count có thể phản ánh số điểm được tính.

**Lỗi 7 — Cộng doc_count của các distance bucket dù range chồng lấp.** Range chồng lấp có thể khiến document được tính trong nhiều bucket.

**Lỗi 8 — Quên đơn vị.** Mốc 5 có thể là 5 mét hoặc 5 km tùy unit; luôn khai báo rõ.

**Lỗi 9 — Chọn plane cho khoảng cách toàn cầu.** Sai số có thể tăng đáng kể khi phạm vi địa lý lớn.

**Lỗi 10 — Bỏ qua document thiếu location.** Các geo aggregation không thể tự suy ra vị trí còn thiếu.

**Lỗi 11 — Dùng bounding box thay cho vùng phủ chính xác.** Nếu cần polygon hoặc vùng hành chính, hãy dùng geo_shape và mô hình dữ liệu phù hợp.

**Lỗi 12 — Lồng quá nhiều bucket.** Nhiều region × distance range × category có thể làm aggregation response lớn và tốn tài nguyên.

## 14. Tích hợp Java API Client và Spring Data Elasticsearch

Elasticsearch Java API Client hỗ trợ các geo aggregation thông qua builder tương ứng. Tên kiểu và builder có thể khác nhẹ theo phiên bản client; REST request trong bài là chuẩn để kiểm chứng semantics trên cluster.

Khi xây search service, có thể tổ chức logic như sau:

1. Dựng query filter theo tenant, status và vùng dữ liệu được phép.
2. Thêm Geo Distance aggregation với origin, unit và ranges.
3. Thêm Geo Bounds và Geo Centroid nếu màn hình cần phạm vi và tâm.
4. Đọc kết quả aggregation theo tên đã đặt trong request.
5. Ánh xạ sang DTO riêng thay vì gắn trực tiếp vào entity document.

DTO báo cáo có thể gồm:

| Thuộc tính | Kiểu/ý nghĩa |
|---|---|
| distanceBuckets | Danh sách range, key và document count |
| boundsTopLeft | Tọa độ góc trên trái |
| boundsBottomRight | Tọa độ góc dưới phải |
| centroid | Điểm tâm lat/lon |
| centroidCount | Số điểm tham gia tính centroid |

Với Spring Data Elasticsearch, có thể dùng NativeQuery hoặc API search tương ứng phiên bản để truyền aggregation. Nên viết integration test trên Elasticsearch thật hoặc môi trường test tương thích, vì mock đơn giản không xác nhận được semantics địa lý, thứ tự tọa độ hay cách tính khoảng cách.

## 15. Quy trình kiểm thử kết quả

Khi kết quả geo aggregation không như mong đợi, kiểm tra theo thứ tự:

1. Xem mapping của field location.
2. Lấy một vài document và xác nhận tọa độ gốc.
3. Xác minh thứ tự lat/lon và miền giá trị.
4. Chạy Geo Distance aggregation với một range đơn giản.
5. So sánh khoảng cách với một công cụ địa lý độc lập trên một vài điểm.
6. Thêm các range và kiểm tra cận dưới/cận trên.
7. Chạy Geo Bounds và đối chiếu bốn cực trị tọa độ.
8. Chạy Geo Centroid và kiểm tra count.
9. Thêm query filter và xác nhận document nào bị loại trước aggregation.
10. Kiểm thử dữ liệu ở gần kinh tuyến 180 độ nếu hệ thống hoạt động toàn cầu.

Không dùng duy nhất một ví dụ tọa độ để kết luận aggregation đúng. Hãy kiểm thử điểm trùng origin, điểm gần biên range, điểm xa, field thiếu và dữ liệu nhiều vị trí.

## 16. Bài tập thực hành

### Bài 1 — Tạo geo_point mapping

Tạo index có field location kiểu geo_point. Index một điểm bằng object, một điểm bằng string và một điểm bằng array. Đọc lại document để xác nhận cách biểu diễn.

**Kết quả mong đợi:** hiểu các định dạng tọa độ và thứ tự lat/lon.

### Bài 2 — Phân nhóm theo khoảng cách

Chạy Geo Distance aggregation với origin đã cho và ba range: dưới 2 km, 2–5 km, từ 5 km trở lên.

**Kết quả mong đợi:** đọc bucket key, from, to và doc_count.

### Bài 3 — Thử đơn vị đo

Chạy cùng aggregation bằng km và m, chuyển đổi range tương ứng. So sánh kết quả bucket.

**Kết quả mong đợi:** hiểu unit thay đổi cách diễn giải các mốc khoảng cách.

### Bài 4 — So sánh arc và plane

Chạy cùng một tập tọa độ bằng distance_type arc và plane. Thử cả điểm gần lẫn điểm xa.

**Kết quả mong đợi:** hiểu vì sao arc phù hợp hơn cho khoảng cách địa lý tổng quát.

### Bài 5 — Tính Geo Bounds

Chạy Geo Bounds trên toàn bộ cửa hàng active và đọc top_left/bottom_right. Vẽ bounding box trên bản đồ.

**Kết quả mong đợi:** phân biệt hộp bao với polygon vùng phủ thực tế.

### Bài 6 — Tính Geo Centroid

Chạy Geo Centroid trên toàn bộ điểm active, sau đó theo từng region.

**Kết quả mong đợi:** đọc location/count và hiểu centroid không nhất thiết là một cửa hàng.

### Bài 7 — Kết hợp ba aggregation

Tạo một search request có distance bands, bounds và centroid trong cùng query context.

**Kết quả mong đợi:** xây response tổng hợp cho dashboard bản đồ.

### Bài 8 — Query và aggregation

Dùng geo_distance query lọc trong bán kính 5 km, rồi chạy Geo Bounds và Geo Centroid. So sánh với aggregation trên toàn bộ cửa hàng active.

**Kết quả mong đợi:** phân biệt lọc document trước aggregation với phân bucket theo khoảng cách.

### Bài 9 — Kiểm thử field thiếu và nhiều điểm

Index document thiếu location và document có nhiều geo_point. Quan sát count và bucket; xác định đơn vị đếm phù hợp với nghiệp vụ.

**Kết quả mong đợi:** tránh giả định số điểm luôn bằng số document.

### Bài 10 — Tích hợp Java

Viết service trả danh sách distance bucket, bounding box và centroid cho một tập cửa hàng. Ánh xạ sang DTO và kiểm tra bằng integration test.

**Kết quả mong đợi:** đưa geo aggregation vào API ứng dụng với kiểu dữ liệu rõ ràng.

## 17. Câu hỏi tự kiểm tra

1. Geo Distance aggregation trả về loại kết quả nào?
2. Geo Bounds aggregation trả về những tọa độ nào?
3. Geo Centroid aggregation trả về những trường nào?
4. Ba aggregation này cần field có kiểu dữ liệu gì?
5. Array và GeoJSON point dùng thứ tự tọa độ nào?
6. Vì sao object lat/lon giúp giảm nhầm lẫn?
7. from và to trong Geo Distance range có semantics gì?
8. Khi nào range chồng lấp làm một document xuất hiện ở nhiều bucket?
9. unit có vai trò gì?
10. arc và plane khác nhau thế nào?
11. Geo Bounds có phải polygon bao phủ chính xác không?
12. wrap_longitude giải quyết trường hợp nào?
13. Centroid có nhất thiết trùng với một geo point đã index không?
14. count của Geo Centroid có luôn là số document không?
15. Document thiếu location ảnh hưởng ba aggregation ra sao?
16. Geo Distance query khác Geo Distance aggregation thế nào?
17. Khi nào nên dùng geo_shape thay vì geo_point?
18. Vì sao nên filter document trước khi chạy geo aggregation?
19. Những trường hợp dữ liệu nào cần có trong bộ integration test?
20. Vì sao không nên dùng centroid như thuật toán chọn vị trí kho tối ưu?

## 18. Ghi nhớ

**Geo Distance** chia document thành các bucket theo khoảng cách từ một origin; cần khai báo field geo_point, unit, distance_type và ranges rõ ràng. **Geo Bounds** trả hộp tọa độ bao quanh các điểm bằng top_left và bottom_right; nó không mô tả polygon biên chính xác. **Geo Centroid** trả điểm tâm đại diện và count; tâm có thể không trùng với bất kỳ vị trí thực tế nào.

Hãy xác thực mapping và thứ tự tọa độ trước khi phân tích. Dùng query filter để giới hạn document đầu vào, dùng các geo aggregation để tổng hợp kết quả, và kiểm thử range boundary, field thiếu, dữ liệu nhiều điểm cùng trường hợp antimeridian nếu có. Khi tích hợp vào Java/Spring Data Elasticsearch, ánh xạ response sang DTO rõ ràng và diễn giải đúng ý nghĩa của từng metric địa lý.
