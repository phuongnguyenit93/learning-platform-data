# Enrich processor và ghép thông tin từ dữ liệu tham chiếu

## 1. Bài toán bổ sung thông tin khi ingest

Một hệ thống đơn hàng có thể chỉ nhận được `email`, `product_id` hoặc địa chỉ IP từ nguồn gửi dữ liệu. Khi tìm kiếm và phân tích, ứng dụng lại cần tên khách hàng, phân khúc, thông tin sản phẩm, khu vực hoặc đơn vị quản lý IP.

Có thể gọi dịch vụ khác để tra cứu từng bản ghi, nhưng cách đó làm tăng độ phức tạp của ứng dụng ingest và phụ thuộc vào dịch vụ bên ngoài. Elasticsearch cung cấp **Enrich processor** để tra cứu dữ liệu tham chiếu đã được chuẩn bị trong một index, sau đó thêm các trường phù hợp vào document đang đi qua ingest pipeline.

Ví dụ:

- Đơn hàng có `email` → thêm tên và phân khúc khách hàng.
- Log có `ip` → thêm tên mạng hoặc phòng ban phụ trách.
- Sự kiện có tọa độ → thêm mã bưu chính hoặc khu vực.
- Giao dịch có giá trị và ngày hiệu lực → thêm nhóm chính sách áp dụng theo một khoảng giá trị.

Bài học thuộc chương **Ingest pipeline** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục và tìm kiếm toàn văn trên document, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch. Enrich processor là một bước trong luồng ingest để bổ sung dữ liệu tham chiếu trước khi document được lưu vào index đích.

Sau bài học, bạn có thể phân biệt source index với enrich index, tạo enrich policy, thực thi policy, cấu hình processor, mô phỏng pipeline, xử lý ba loại policy `match`, `range`, `geo_match` và vận hành việc cập nhật dữ liệu tham chiếu.

## 2. Enrich processor hoạt động như thế nào?

Enrich processor không tra cứu trực tiếp source index theo cách thông thường mỗi khi một document đến. Trước tiên, bạn khai báo một **enrich policy** mô tả:

- Source index nào chứa dữ liệu tham chiếu.
- Dùng kiểu đối sánh nào.
- Field nào trong source index dùng để match.
- Những field nào sẽ được sao chép sang document mới.
- Có cần lọc các document tham chiếu bằng một Query DSL query hay không.

Sau đó, bạn **execute policy**. Elasticsearch đọc dữ liệu phù hợp từ source index và tạo một enrich index nội bộ, được tối ưu cho lookup. Ingest pipeline chứa enrich processor dùng enrich index này để tra cứu dữ liệu khi document đi qua pipeline.

```mermaid
flowchart TD
    A["Source index: dữ liệu tham chiếu"] --> B["Enrich policy"]
    B --> C["Execute policy"]
    C --> D["Enrich index nội bộ"]
    E["Document đầu vào"] --> F["Ingest pipeline"]
    D --> F
    F --> G["Enrich processor"]
    G --> H["Document đã bổ sung dữ liệu"]
    H --> I["Index đích"]
```

Ví dụ, source index lưu hồ sơ khách hàng:

```json
{
  "email": "mardy.brown@example.com",
  "first_name": "Mardy",
  "last_name": "Brown",
  "segment": "premium"
}
```

Document đơn hàng mới chỉ có:

```json
{
  "order_id": "ORD-1001",
  "email": "mardy.brown@example.com",
  "amount": 1250000
}
```

Sau khi enrich, document có thể được bổ sung:

```json
{
  "order_id": "ORD-1001",
  "email": "mardy.brown@example.com",
  "amount": 1250000,
  "customer": {
    "email": "mardy.brown@example.com",
    "first_name": "Mardy",
    "last_name": "Brown",
    "segment": "premium"
  }
}
```

Dữ liệu tham chiếu được sao chép vào document đích tại thời điểm ingest. Document đã lưu không tự thay đổi khi hồ sơ khách hàng ở source index thay đổi.

## 3. Các thành phần chính

| Thành phần | Vai trò | Có thể chỉnh sửa trực tiếp? |
|---|---|---|
| Source index | Lưu dữ liệu tham chiếu gốc | Có, bằng Index/Document API thông thường. |
| Enrich policy | Mô tả source index, kiểu match và các field cần lấy | Không nên coi policy đã tạo là cấu hình có thể sửa tùy ý; tạo policy mới khi cần thay đổi định nghĩa. |
| Enrich index | Bản dữ liệu đã chuẩn bị cho lookup | Không; đây là system index do Elasticsearch quản lý. |
| Ingest pipeline | Chuỗi processor xử lý document đầu vào | Có, qua Ingest Pipeline API. |
| Enrich processor | Tra cứu theo policy và thêm dữ liệu vào target field | Được cấu hình bên trong pipeline. |
| Index đích | Lưu document sau ingest | Có, theo mapping và quyền của ứng dụng. |

Enrich index có tên bắt đầu bằng `.enrich-*`, là system index, read-only và được force merge để tối ưu truy xuất. Chỉ nên dùng nó thông qua enrich processor hoặc lệnh ES|QL `ENRICH`; không dùng như một index ứng dụng thông thường.

## 4. Chọn loại enrich policy

Elasticsearch hỗ trợ ba loại policy:

| Policy type | Cách match | Trường hợp phù hợp |
|---|---|---|
| `match` | Giá trị chính xác theo term query | Email, mã khách hàng, product ID, mã quốc gia. |
| `range` | Một giá trị đầu vào nằm trong range field của source document | IP thuộc dải mạng, ngày nằm trong khoảng hiệu lực, số tiền thuộc bậc giá. |
| `geo_match` | Quan hệ không gian giữa hình học trong source index và vị trí/hình của document đầu vào | Tọa độ thuộc polygon khu vực, mã bưu chính theo vùng. |

Chọn policy theo kiểu dữ liệu và ý nghĩa nghiệp vụ. Không dùng `match` để thay thế range lookup, hoặc dùng `geo_match` cho khoảng cách bán kính chính xác.

## 5. Chuẩn bị source index cho match policy

Ví dụ ứng dụng muốn bổ sung hồ sơ khách hàng vào đơn hàng dựa trên email. Tạo source index:

```http
PUT /users-reference
{
  "mappings": {
    "properties": {
      "email": {
        "type": "keyword"
      },
      "first_name": {
        "type": "keyword"
      },
      "last_name": {
        "type": "keyword"
      },
      "segment": {
        "type": "keyword"
      },
      "active": {
        "type": "boolean"
      }
    }
  }
}
```

Field `email` dùng `keyword` để so khớp chính xác. Nếu dùng field `text` đã được analyzer tách token, kết quả có thể không còn là phép so khớp email nguyên vẹn như mong muốn.

Index dữ liệu tham chiếu:

```http
PUT /users-reference/_doc/user-001?refresh=wait_for
{
  "email": "mardy.brown@example.com",
  "first_name": "Mardy",
  "last_name": "Brown",
  "segment": "premium",
  "active": true
}

PUT /users-reference/_doc/user-002?refresh=wait_for
{
  "email": "alex.nguyen@example.com",
  "first_name": "Alex",
  "last_name": "Nguyen",
  "segment": "standard",
  "active": true
}
```

Kiểm tra dữ liệu:

```http
GET /users-reference/_search
{
  "query": {
    "match_all": {}
  }
}
```

Trước khi tạo policy, xác nhận source index có document, field match tồn tại và các field muốn bổ sung đã được index.

## 6. Tạo match enrich policy

Tạo policy dùng email để match và lấy tên cùng phân khúc:

```http
PUT /_enrich/policy/users-by-email
{
  "match": {
    "indices": ["users-reference"],
    "match_field": "email",
    "enrich_fields": [
      "first_name",
      "last_name",
      "segment"
    ],
    "query": {
      "term": {
        "active": true
      }
    }
  }
}
```

Ý nghĩa:

- `indices`: một hoặc nhiều source index.
- `match_field`: field dùng để đối sánh trong source index.
- `enrich_fields`: những field cần sao chép sang document đầu vào.
- `query`: tùy chọn lọc document tham chiếu được đưa vào enrich index. Ở đây chỉ lấy hồ sơ đang hoạt động.

Nếu bỏ `query`, policy dùng toàn bộ document phù hợp trong source index. Khi một policy sử dụng nhiều source index, các index đó phải có chung `match_field` tương thích.

Một policy `match` dựa trên exact value. Hãy chuẩn hóa email, mã hoặc ID ở cả source lẫn document đầu vào. Ví dụ chữ hoa/thường, khoảng trắng thừa hoặc cách định dạng khác nhau có thể khiến lookup không khớp.

## 7. Execute policy để tạo enrich index

Tạo policy chưa đủ để sử dụng. Phải execute policy:

```http
PUT /_enrich/policy/users-by-email/_execute
```

Theo mặc định, request chờ cho đến khi enrich index sẵn sàng rồi mới trả response. Với source index lớn, có thể chạy bất đồng bộ:

```http
PUT /_enrich/policy/users-by-email/_execute?wait_for_completion=false
```

Response bất đồng bộ chứa task ID. Theo dõi task bằng Task Management API:

```http
GET /_tasks/<task_id>
```

Chỉ đưa policy vào pipeline sau khi trạng thái thực thi hoàn tất thành công. Nếu task đang `RUNNING`, `SCHEDULED` hoặc đã `FAILED`, chưa nên coi enrich index đã sẵn sàng.

Execute policy tạo enrich index nội bộ từ dữ liệu source index tại thời điểm chạy. Enrich index không phải bản sao có thể chỉnh sửa bằng API document thông thường.

## 8. Tạo ingest pipeline với enrich processor

Sau khi policy được execute thành công, tạo pipeline:

```http
PUT /_ingest/pipeline/enrich-order-customer
{
  "description": "Add customer profile fields to incoming orders",
  "processors": [
    {
      "enrich": {
        "tag": "lookup-customer-by-email",
        "description": "Enrich order with customer reference data",
        "policy_name": "users-by-email",
        "field": "email",
        "target_field": "customer",
        "max_matches": 1,
        "ignore_missing": true,
        "override": false
      }
    }
  ]
}
```

Các trường chính:

- `policy_name`: tên enrich policy đã execute.
- `field`: field trong document đầu vào dùng để match với policy `match_field`.
- `target_field`: nơi chứa dữ liệu enrich được thêm vào.
- `max_matches`: số document tham chiếu tối đa được trả về cho một document đầu vào.
- `ignore_missing`: nếu field đầu vào không tồn tại thì bỏ qua processor.
- `override`: có ghi đè các giá trị non-null đã tồn tại trong target field hay không.
- `tag`: tên định danh processor để dễ theo dõi lỗi và thống kê.

Trong ví dụ, `override: false` giúp giữ các giá trị non-null đã có trong `customer`. Nếu muốn dữ liệu tham chiếu mới thay thế target field cũ, có thể dùng `override: true`; đây cũng là mặc định.

## 9. Hiểu target_field và max_matches

Enrich processor thêm cả field match và các field được liệt kê trong `enrich_fields` vào target field.

Với `max_matches: 1`, target field là một JSON object:

```json
{
  "customer": {
    "email": "mardy.brown@example.com",
    "first_name": "Mardy",
    "last_name": "Brown",
    "segment": "premium"
  }
}
```

Khi `max_matches` lớn hơn 1, target field trở thành một JSON array:

```json
{
  "network_matches": [
    {
      "range": "10.100.0.0/16",
      "name": "production"
    },
    {
      "range": "10.100.34.0/24",
      "name": "production-subnet"
    }
  ]
}
```

Giá trị `max_matches` tối đa là 128 nhằm tránh document đầu ra tăng kích thước quá lớn. Chỉ đặt giá trị lớn khi nghiệp vụ thật sự cần nhiều bản ghi match.

## 10. Mô phỏng pipeline trước khi index

Dùng Simulate Ingest API để kiểm tra pipeline mà không ghi document vào index đích:

```http
POST /_ingest/pipeline/enrich-order-customer/_simulate?verbose=true
{
  "docs": [
    {
      "_source": {
        "order_id": "ORD-1001",
        "email": "mardy.brown@example.com",
        "amount": 1250000
      }
    },
    {
      "_source": {
        "order_id": "ORD-1002",
        "email": "unknown@example.com",
        "amount": 800000
      }
    },
    {
      "_source": {
        "order_id": "ORD-1003",
        "amount": 450000
      }
    }
  ]
}
```

Kết quả mong đợi:

- ORD-1001 có object `customer` chứa tên và phân khúc.
- ORD-1002 không có dữ liệu customer vì không tìm thấy email trong enrich index.
- ORD-1003 bỏ qua enrich processor vì thiếu field email và `ignore_missing: true`.

Nếu field email tồn tại nhưng không có bản ghi tương ứng trong enrich index, processor không có dữ liệu để thêm vào `customer`; đây là trường hợp không match, khác với lỗi thực thi processor.

Tham số `verbose=true` giúp xem kết quả sau từng processor. Nó hữu ích khi pipeline có nhiều bước chuẩn hóa, set, rename, enrich hoặc script.

Simulate chỉ kiểm tra cách pipeline xử lý document mẫu. Hãy index một số document vào index thử nghiệm và đọc lại bằng Get API để xác minh mapping và kết quả lưu thực tế trước khi triển khai.

## 11. Index document qua pipeline

Tạo index đích với mapping rõ ràng:

```http
PUT /orders-enriched
{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "email": {
        "type": "keyword"
      },
      "amount": {
        "type": "double"
      },
      "customer": {
        "properties": {
          "email": {
            "type": "keyword"
          },
          "first_name": {
            "type": "keyword"
          },
          "last_name": {
            "type": "keyword"
          },
          "segment": {
            "type": "keyword"
          }
        }
      }
    }
  }
}
```

Gửi document qua pipeline bằng query parameter `pipeline`:

```http
PUT /orders-enriched/_doc/ORD-1001?pipeline=enrich-order-customer
{
  "order_id": "ORD-1001",
  "email": "mardy.brown@example.com",
  "amount": 1250000
}
```

Đọc lại document:

```http
GET /orders-enriched/_doc/ORD-1001
```

Xác nhận `customer.first_name`, `customer.last_name` và `customer.segment` đã được thêm đúng. Nếu document không được enrich, kiểm tra policy đã execute, email có khớp chính xác và request có gọi đúng pipeline hay không.

## 12. Gắn pipeline mặc định cho index

Nếu mọi document ghi vào một index đều cần enrich, có thể cấu hình `index.default_pipeline`:

```http
PUT /orders-with-default-enrich
{
  "settings": {
    "index.default_pipeline": "enrich-order-customer"
  },
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "email": {
        "type": "keyword"
      },
      "amount": {
        "type": "double"
      }
    }
  }
}
```

Khi index document vào index này, pipeline mặc định được áp dụng nếu request không chỉ định pipeline khác. Nếu muốn chỉ định rõ pipeline theo từng request, dùng query parameter `pipeline`.

Một request có thể chủ động bỏ qua default pipeline bằng `pipeline=_none`. Quy tắc này không bỏ qua `index.final_pipeline`.

Elasticsearch còn hỗ trợ `index.final_pipeline`, được chạy sau pipeline request/default và không thể bị bỏ qua bằng cách gửi `pipeline=_none`. Dùng final pipeline cho các bước chuẩn hóa bắt buộc ở cấp index, sau khi đã hiểu thứ tự thực thi và tác động của nó.

Không gắn pipeline mặc định vào index dùng chung nếu một số luồng ghi không có field đầu vào cần thiết. Khi đó hãy thiết kế `ignore_missing`, điều kiện `if` hoặc tách pipeline theo luồng dữ liệu.

## 13. Range policy: tra cứu theo khoảng giá trị

Range enrich policy dùng khi document đầu vào có một giá trị đơn và source index lưu một field dạng range. Ví dụ, log có địa chỉ IP và cần tìm dải mạng tương ứng.

Tạo source index:

```http
PUT /network-reference
{
  "mappings": {
    "properties": {
      "ip_range": {
        "type": "ip_range"
      },
      "network_name": {
        "type": "keyword"
      },
      "department": {
        "type": "keyword"
      }
    }
  }
}
```

Index dải mạng:

```http
PUT /network-reference/_doc/1?refresh=wait_for
{
  "ip_range": "10.100.0.0/16",
  "network_name": "production",
  "department": "OPS"
}

PUT /network-reference/_doc/2?refresh=wait_for
{
  "ip_range": "10.200.0.0/16",
  "network_name": "analytics",
  "department": "DATA"
}
```

Tạo range policy:

```http
PUT /_enrich/policy/network-by-ip
{
  "range": {
    "indices": ["network-reference"],
    "match_field": "ip_range",
    "enrich_fields": [
      "network_name",
      "department"
    ]
  }
}
```

Execute policy:

```http
PUT /_enrich/policy/network-by-ip/_execute
```

Tạo pipeline:

```http
PUT /_ingest/pipeline/enrich-network
{
  "processors": [
    {
      "enrich": {
        "policy_name": "network-by-ip",
        "field": "client_ip",
        "target_field": "network",
        "max_matches": 10
      }
    }
  ]
}
```

Document đầu vào:

```http
POST /network-events/_doc?pipeline=enrich-network
{
  "event_id": "EVT-100",
  "client_ip": "10.100.34.1"
}
```

Địa chỉ `10.100.34.1` nằm trong dải `10.100.0.0/16`, nên document được bổ sung tên mạng và phòng ban. Range policy cũng có thể dùng range cho số hoặc ngày, miễn kiểu của giá trị đầu vào và range field tương thích.

**Giới hạn quan trọng:** range enrich policy so khớp một giá trị đầu vào với range trong enrich index. Không hỗ trợ match một range đầu vào với một range khác.

## 14. Geo match policy: tra cứu theo vùng địa lý

Geo match policy phù hợp khi source index lưu polygon hoặc hình học địa lý và document đầu vào có tọa độ hoặc hình cần đối chiếu.

Tạo source index với `geo_shape`:

```http
PUT /postal-area-reference
{
  "mappings": {
    "properties": {
      "boundary": {
        "type": "geo_shape"
      },
      "postal_code": {
        "type": "keyword"
      },
      "district": {
        "type": "keyword"
      }
    }
  }
}
```

Index vùng tham chiếu mẫu:

```http
PUT /postal-area-reference/_doc/1?refresh=wait_for
{
  "boundary": {
    "type": "envelope",
    "coordinates": [
      [106.60, 10.90],
      [106.80, 10.70]
    ]
  },
  "postal_code": "700000",
  "district": "central"
}
```

Tạo geo_match policy:

```http
PUT /_enrich/policy/postal-area
{
  "geo_match": {
    "indices": ["postal-area-reference"],
    "match_field": "boundary",
    "enrich_fields": [
      "postal_code",
      "district"
    ]
  }
}
```

Execute policy:

```http
PUT /_enrich/policy/postal-area/_execute
```

Tạo pipeline:

```http
PUT /_ingest/pipeline/enrich-postal-area
{
  "processors": [
    {
      "enrich": {
        "policy_name": "postal-area",
        "field": "location",
        "target_field": "geo_context",
        "shape_relation": "INTERSECTS"
      }
    }
  ]
}
```

Document đầu vào:

```http
POST /delivery-events/_doc?pipeline=enrich-postal-area
{
  "event_id": "DEL-001",
  "location": {
    "lat": 10.7769,
    "lon": 106.7009
  }
}
```

Source index dùng `geo_shape`; field đầu vào có thể là `geo_point` hoặc hình học tương thích. `shape_relation` điều khiển quan hệ không gian, mặc định là `INTERSECTS`. Các giá trị hỗ trợ gồm `INTERSECTS`, `DISJOINT`, `WITHIN`, `CONTAINS`; kiểm tra đúng hướng quan hệ với cặp hình của bài toán và thử các trường hợp tiếp xúc biên.

Geo match là kiểm tra quan hệ hình học, không phải truy vấn bán kính. Nếu nghiệp vụ yêu cầu “cách vị trí này không quá 2 km”, hãy dùng `geo_distance` trong search query hoặc xử lý địa lý phù hợp thay vì diễn giải geo_match thành phép đo khoảng cách.

## 15. Lọc dữ liệu tham chiếu ngay trong policy

Thuộc tính `query` trong policy cho phép chỉ đưa một phần source documents vào enrich index. Ví dụ chỉ enrich sản phẩm đang được phép bán:

```http
PUT /_enrich/policy/active-products
{
  "match": {
    "indices": ["product-reference"],
    "match_field": "product_id",
    "enrich_fields": [
      "product_name",
      "brand",
      "category"
    ],
    "query": {
      "bool": {
        "filter": [
          {
            "term": {
              "active": true
            }
          },
          {
            "term": {
              "region": "VN"
            }
          }
        ]
      }
    }
  }
}
```

Query của policy chạy trên source index khi policy được execute. Nếu trạng thái hoặc vùng dữ liệu thay đổi, cần execute lại policy để enrich index phản ánh tập tham chiếu mới.

Hãy chỉ đưa các field thực sự cần vào `enrich_fields`. Enrich document quá nhiều metadata làm tăng kích thước document đích, chi phí ingest và dung lượng index.

## 16. Nhiều source index trong cùng policy

Một policy có thể dùng nhiều source index. Các index phải chia sẻ một `match_field` chung tương thích.

Ví dụ nhiều vùng dữ liệu có thể được lưu theo tháng hoặc theo khu vực:

```http
PUT /_enrich/policy/users-all-regions
{
  "match": {
    "indices": [
      "users-reference-vn",
      "users-reference-sg"
    ],
    "match_field": "email",
    "enrich_fields": [
      "first_name",
      "last_name",
      "region"
    ]
  }
}
```

Trước khi dùng nhiều source index, hãy xác nhận:

- Field match có mặt trong mọi index.
- Kiểu mapping tương thích.
- Tên và kiểu của enrich fields nhất quán.
- Không có bản ghi trùng khóa gây kết quả mơ hồ.
- Query lọc của policy có ý nghĩa trên tất cả index.

Nếu cùng một email xuất hiện trong nhiều source index với thông tin khác nhau, cần xác định quy tắc dữ liệu chuẩn ở upstream. Đừng dựa vào thứ tự kết quả ngẫu nhiên để chọn hồ sơ đúng.

## 17. Cấu hình lỗi và điều kiện chạy processor

Enrich processor hỗ trợ các tùy chọn chung của ingest processor:

- `if`: chỉ chạy khi biểu thức điều kiện đúng.
- `ignore_failure`: bỏ qua lỗi processor thay vì làm pipeline thất bại.
- `on_failure`: xử lý lỗi tại processor hoặc pipeline.
- `tag`: gắn tên giúp định danh processor.
- `description`: mô tả mục đích.

Ví dụ chỉ enrich khi document có email:

```http
PUT /_ingest/pipeline/enrich-when-email-present
{
  "processors": [
    {
      "enrich": {
        "policy_name": "users-by-email",
        "field": "email",
        "target_field": "customer",
        "if": "ctx.email != null",
        "ignore_missing": true,
        "on_failure": [
          {
            "set": {
              "field": "enrich_error",
              "value": "customer_lookup_failed"
            }
          }
        ]
      }
    }
  ]
}
```

Không dùng `ignore_failure: true` một cách tùy tiện. Nếu enrich là điều kiện bắt buộc để document hợp lệ, bỏ qua lỗi có thể làm dữ liệu thiếu metadata mà ứng dụng không nhận biết. Hãy chọn rõ giữa fail-fast, đánh dấu lỗi để xử lý sau hoặc cho phép document đi tiếp.

Phân biệt ba tình huống:

| Tình huống | Hành vi cần hiểu |
|---|---|
| Field đầu vào không tồn tại | `ignore_missing: true` cho phép processor bỏ qua. |
| Field tồn tại nhưng không có bản ghi match | Không có dữ liệu bổ sung; đây có thể là trường hợp bình thường của dữ liệu tham chiếu. |
| Processor gặp lỗi thực thi | Xử lý bằng `on_failure`, `ignore_failure` hoặc để pipeline thất bại theo cấu hình. |

## 18. Thứ tự processor trong pipeline

Processor được thực thi theo thứ tự khai báo. Với enrich, cần chuẩn hóa khóa match trước khi tra cứu và chỉ thực hiện các bước phụ thuộc vào dữ liệu enrich sau đó.

Ví dụ:

```http
PUT /_ingest/pipeline/normalize-and-enrich-user
{
  "processors": [
    {
      "trim": {
        "field": "email",
        "ignore_missing": true
      }
    },
    {
      "lowercase": {
        "field": "email",
        "ignore_missing": true
      }
    },
    {
      "enrich": {
        "policy_name": "users-by-email",
        "field": "email",
        "target_field": "customer",
        "ignore_missing": true
      }
    },
    {
      "set": {
        "field": "customer_lookup_done",
        "value": true,
        "if": "ctx.customer != null"
      }
    }
  ]
}
```

Source index cũng phải dùng cùng quy tắc chuẩn hóa email. Nếu chỉ chuẩn hóa document đầu vào mà source index chưa chuẩn hóa, lookup vẫn có thể không khớp.

Nếu pipeline có nhiều bước, dùng `_simulate?verbose=true` để quan sát document sau từng processor và xác định bước làm sai dữ liệu.

## 19. Cập nhật dữ liệu tham chiếu và refresh policy

Enrich index là bản dữ liệu được tạo khi execute policy. Khi source index thay đổi, enrich index hiện tại không tự cập nhật ngay.

Quy trình refresh:

1. Cập nhật hoặc index thêm document vào source index.
2. Chờ dữ liệu source sẵn sàng để search, hoặc dùng refresh phù hợp trong thao tác ghi.
3. Execute lại enrich policy.
4. Chờ policy hoàn tất thành công.
5. Tiếp tục ingest document mới bằng pipeline.

Ví dụ:

```http
PUT /users-reference/_doc/user-001?refresh=wait_for
{
  "email": "mardy.brown@example.com",
  "first_name": "Mardy",
  "last_name": "Brown",
  "segment": "enterprise",
  "active": true
}

PUT /_enrich/policy/users-by-email/_execute
```

Sau lần execute mới, các document được ingest tiếp theo sẽ sử dụng enrich index mới.

**Document đã được enrich trước đó không tự thay đổi.** Nếu cần cập nhật dữ liệu đã lưu, phải chạy lại pipeline trên dữ liệu cũ, thường thông qua reindex sang index mới với destination pipeline, sau đó kiểm tra và chuyển alias theo quy trình triển khai.

Ví dụ khung reindex:

```http
POST /_reindex
{
  "source": {
    "index": "orders-enriched-v1"
  },
  "dest": {
    "index": "orders-enriched-v2",
    "pipeline": "enrich-order-customer"
  }
}
```

Reindex có thể đọc lại document cũ, chạy pipeline đích và ghi document đã enrich vào index mới. Kiểm tra mapping, số lượng document, lỗi và kết quả mẫu trước khi chuyển alias.

## 20. Thay đổi định nghĩa policy an toàn

Một enrich policy đã tạo không nên được xem như cấu hình có thể chỉnh sửa tùy ý tại chỗ. Khi cần đổi source index, match field, enrich fields hoặc policy type, hãy tạo policy mới và chuyển pipeline sang policy mới.

Quy trình gợi ý:

1. Tạo source index hoặc cập nhật dữ liệu tham chiếu.
2. Tạo policy phiên bản mới, ví dụ `users-by-email-v2`.
3. Execute policy mới và chờ hoàn tất.
4. Tạo pipeline phiên bản mới hoặc cập nhật pipeline để dùng policy mới.
5. Simulate và index thử một số document.
6. Chuyển luồng ingest sang pipeline mới.
7. Theo dõi kết quả rồi mới xóa policy cũ nếu không còn pipeline nào dùng.

Cách đặt tên có version giúp rollback dễ hơn nếu policy mới trả kết quả sai hoặc làm tăng lỗi ingest.

## 21. Hiệu năng và giới hạn vận hành

Enrich processor thực hiện các thao tác tra cứu và có thể làm chậm ingest pipeline. Nó phù hợp với dữ liệu tham chiếu ít thay đổi, không phù hợp để gắn dữ liệu real-time có tần suất cập nhật liên tục.

Một số nguyên tắc:

- Giữ source index chứa dữ liệu tham chiếu gọn và có mapping rõ ràng.
- Chỉ đưa các field cần thiết vào `enrich_fields`.
- Tránh dùng `max_matches` lớn nếu không cần.
- Execute policy ngoài giờ cao điểm khi dữ liệu tham chiếu lớn.
- Benchmark pipeline với tốc độ ingest gần production.
- Theo dõi latency ingest, CPU, heap, queue và lỗi 429.
- Với workload lớn, xem xét bố trí node có vai trò ingest và data phù hợp để giảm remote search operations.
- Theo dõi cache enrich và các thiết lập coordinator khi cần tinh chỉnh sau khi đo đạc.

Enrich coordinator gom các lookup từ các processor thành multi-search để xử lý hiệu quả. Tuy nhiên, số lượng lookup đồng thời và queue vẫn có giới hạn. Khi ingest burst, queue có thể đầy và trả lỗi 429; tăng queue làm tiêu thụ thêm bộ nhớ, nên chỉ thay đổi sau khi xác định bottleneck.

Không dùng enrich processor như một cơ sở dữ liệu join tổng quát hoặc nguồn dữ liệu có tính nhất quán tức thời. Nếu dữ liệu thay đổi liên tục, cân nhắc tra cứu ở ứng dụng, cập nhật đồng bộ upstream hoặc mô hình hóa dữ liệu để không cần enrich ở ingest.

## 22. Bảo mật và quyền truy cập

Để sử dụng enrich policy, tài khoản cần quyền đọc trên các source index và role built-in `enrich_user`. Các thao tác quản lý policy cần cluster privilege `manage_enrich`. Tạo pipeline và ghi index đích cũng cần các quyền tương ứng với API được gọi.

Nguyên tắc:

- Tách tài khoản quản trị policy khỏi tài khoản ingest thông thường.
- Chỉ cấp quyền đọc trên source index cần thiết.
- Giới hạn quyền quản lý enrich policy cho nhóm vận hành.
- Cấp quyền ghi index đích theo đúng phạm vi ứng dụng.
- Không cho client tự chọn policy hoặc target field tùy ý nếu điều đó có thể làm lộ metadata.
- Tránh enrich các trường nhạy cảm không cần cho chức năng tìm kiếm.
- Theo dõi ai thay đổi policy, pipeline và source reference data.

Enrich processor có thể sao chép dữ liệu cá nhân hoặc metadata nội bộ vào nhiều index đích. Khi thay đổi quyền truy cập ở source, các document đã enrich vẫn giữ bản dữ liệu đã sao chép cho đến khi được cập nhật hoặc reindex.

## 23. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Pipeline báo không tìm thấy policy | Policy chưa được tạo hoặc tên `policy_name` sai. | Kiểm tra policy và tên trong processor. |
| Policy tồn tại nhưng processor không enrich | Policy chưa execute thành công. | Execute policy và chờ trạng thái COMPLETE. |
| Không có match dù khóa có vẻ giống | Khác chữ hoa/thường, khoảng trắng, kiểu dữ liệu hoặc field path. | Chuẩn hóa hai phía và kiểm tra mapping. |
| Enrich target bị ghi đè | `override` mặc định là true. | Đặt `override: false` nếu muốn giữ giá trị non-null hiện có. |
| Field đầu vào thiếu làm pipeline lỗi | `ignore_missing` mặc định là false. | Bật `ignore_missing` hoặc điều kiện `if` nếu thiếu field là hợp lệ. |
| Target field thành array ngoài dự kiến | `max_matches` lớn hơn 1. | Đặt `max_matches: 1` nếu chỉ cần một kết quả. |
| Geo lookup không khớp | Source không phải geo_shape hoặc input không phải geometry tương thích. | Kiểm tra mapping và dữ liệu tọa độ. |
| Range lookup không khớp | Range field và giá trị đầu vào không cùng kiểu. | Dùng range mapping đúng như ip_range, date_range hoặc numeric range. |
| Source đã cập nhật nhưng enrich vẫn dữ liệu cũ | Chưa execute lại policy. | Execute policy để tạo enrich index mới. |
| Document cũ vẫn giữ metadata cũ | Enrich chỉ chạy lúc ingest; document cũ không tự refresh. | Reindex hoặc xử lý lại dữ liệu qua pipeline. |
| Ingest chậm sau khi thêm enrich | Lookup làm tăng chi phí pipeline hoặc source index lớn. | Đo pipeline, giảm enrich fields/matches và kiểm tra coordinator/cache. |
| Ingest trả HTTP 429 | Enrich lookup queue bị quá tải. | Kiểm tra concurrency và queue; tăng giới hạn chỉ sau khi đánh giá bộ nhớ. |
| Policy execute bị 403 | Thiếu cluster privilege `manage_enrich`. | Cấp đúng quyền cho tài khoản vận hành. |

## 24. Bài tập thực hành

**Bài 1 — Chọn policy.** Đơn hàng có `product_id` và cần bổ sung tên sản phẩm theo mã chính xác. Dùng policy nào?

*Đáp án:* `match`, với match field kiểu keyword hoặc kiểu dữ liệu phù hợp cho phép so khớp term.

**Bài 2 — Dữ liệu tham chiếu.** Vì sao phải execute enrich policy trước khi dùng trong pipeline?

*Đáp án:* Execute policy tạo enrich index nội bộ đã tối ưu cho lookup. Policy mới tạo chưa có enrich index sẵn sàng.

**Bài 3 — Range.** Log có IP `10.100.34.1`, source index lưu `ip_range` là `10.100.0.0/16`. Chọn policy nào?

*Đáp án:* `range`, vì một giá trị IP đầu vào được so với range field trong source index.

**Bài 4 — Geo.** Source index lưu polygon bằng `geo_shape`, document đầu vào có tọa độ cửa hàng. Chọn policy nào?

*Đáp án:* `geo_match`, với source match field là geo_shape và input field là geo_point hoặc geometry tương thích.

**Bài 5 — max_matches.** Khi `max_matches=5`, target field có kiểu cấu trúc gì?

*Đáp án:* JSON array, có tối đa năm kết quả match.

**Bài 6 — override.** Target field đã có giá trị non-null và processor đặt `override: false`. Điều gì xảy ra?

*Đáp án:* Các giá trị non-null đã có sẽ không bị processor ghi đè.

**Bài 7 — Dữ liệu mới.** Source index vừa cập nhật phân khúc khách hàng. Document ingest sau đó vẫn nhận phân khúc cũ. Cần kiểm tra gì?

*Đáp án:* Policy đã được execute lại sau khi source index cập nhật và task execute đã hoàn tất hay chưa.

**Bài 8 — Document cũ.** Vì sao đơn hàng đã index tuần trước không tự nhận metadata mới sau khi execute policy?

*Đáp án:* Enrich processor chạy trong ingest pipeline. Execute policy chỉ cập nhật enrich index dùng cho các lần lookup tiếp theo; document cũ cần được reindex hoặc xử lý lại.

**Bài 9 — Thiếu field.** Khi email có thể vắng mặt trong một số event, nên cấu hình gì?

*Đáp án:* Dùng `ignore_missing: true` hoặc điều kiện `if` phù hợp, rồi xác minh pipeline vẫn tạo document đúng.

**Bài 10 — Real-time.** Bảng tham chiếu thay đổi liên tục từng giây. Enrich processor có phải lựa chọn lý tưởng không?

*Đáp án:* Không. Enrich phù hợp dữ liệu tham chiếu tương đối ổn định; với dữ liệu real-time cần cân nhắc tra cứu ở ứng dụng hoặc kiến trúc đồng bộ khác.

## 25. Tài liệu tham khảo

- [Elastic — Data enrichment](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/data-enrichment): kiến trúc source index, enrich policy, enrich index và vòng đời dữ liệu.
- [Elastic — Set up an enrich processor](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/set-up-an-enrich-processor): các bước chuẩn bị, execute policy, cấu hình pipeline, cập nhật dữ liệu và yêu cầu quyền.
- [Elastic — Enrich processor reference](https://www.elastic.co/docs/reference/ingest-processor/enrich-processor): `policy_name`, `field`, `target_field`, `max_matches`, `override`, `ignore_missing`, `shape_relation` và xử lý lỗi.
- [Elastic — Exact value enrich example](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/example-enrich-data-based-on-exact-values): ví dụ match policy theo email.
- [Elastic — Range enrich example](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/example-enrich-data-by-matching-value-to-range): ví dụ IP range.
- [Elastic — Geolocation enrich example](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/example-enrich-data-based-on-geolocation): ví dụ geo_match theo geo_shape.
- [Elastic — Execute enrich policy API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-enrich-execute-policy): chạy policy và theo dõi tác vụ thực thi.

**Ghi nhớ:** Enrich processor tra cứu dữ liệu tham chiếu trong enrich index được tạo từ enrich policy. Chọn `match` cho giá trị chính xác, `range` cho một giá trị nằm trong range, `geo_match` cho quan hệ địa lý. Luôn execute policy trước khi dùng, mô phỏng pipeline và kiểm tra document sau ingest. Khi source data đổi, execute policy lại; document đã enrich trước đó cần được xử lý lại nếu muốn cập nhật metadata.

