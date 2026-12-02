# Dynamic mapping, explicit mapping và chế độ strict

## 1. Vì sao mapping là một quyết định kiến trúc?

Trong chương **Mapping cơ bản** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, chúng ta tìm hiểu cách Elasticsearch quyết định một trường JSON được lưu và lập chỉ mục như thế nào. Đây là nền tảng để tìm kiếm toàn văn bằng **analyzer**, truy vấn **Query DSL**, xếp hạng **relevance scoring**, thống kê **aggregation** và về sau mở rộng sang **vector search**.

Hãy tưởng tượng một hệ thống bán hàng nhận document:

```json
{
  "sku": "HEADPHONE-101",
  "name": "Tai nghe Bluetooth chống ồn",
  "price": 1490000,
  "category": "audio",
  "available": true,
  "created_at": "2026-11-29"
}
```

Ứng dụng muốn tìm `name` theo từ khóa, lọc `category` chính xác, sắp xếp `price` theo số và thống kê giá trung bình. Nếu Elasticsearch chọn sai kiểu dữ liệu, một trong các thao tác này có thể thất bại hoặc cho kết quả không đúng ý nghĩa. Ví dụ:

- `price` là `keyword` thì sắp xếp sẽ theo thứ tự từ điển, không phải thứ tự số học.
- `category` là `text` thuần túy thì truy vấn `term` hoặc `terms aggregation` không xử lý như một trường giá trị nguyên khối mà ứng dụng mong muốn.
- `name` là `keyword` thuần túy thì `match` không có khả năng phân tích từ như trường `text`.
- `created_at` là chuỗi thường thì các phép tính thời gian không dùng được cơ chế ngày giờ chuyên dụng.

**Mapping** là định nghĩa các trường và kiểu dữ liệu của một index, cùng những tùy chọn liên quan đến cách Elasticsearch lập chỉ mục và truy xuất chúng. Có hai cách chính để hình thành mapping:

1. **Dynamic mapping:** Elasticsearch tự phát hiện trường mới khi nhận document và chọn kiểu theo các quy tắc suy luận.
2. **Explicit mapping:** người thiết kế khai báo tên trường, kiểu dữ liệu và tùy chọn ngay từ đầu.

Thêm một cơ chế rất quan trọng là **`dynamic: "strict"`**: từ chối document chứa trường chưa được khai báo tại phạm vi object tương ứng. Ba lựa chọn này quyết định mức linh hoạt và mức kiểm soát schema của dữ liệu.

### Kết quả học tập

Sau bài học, bạn có thể:

- Đọc và giải thích `mappings.properties` cùng các kiểu `text`, `keyword`, số, ngày, boolean và object.
- Quan sát một document tạo ra dynamic mapping và hiểu giới hạn của suy luận kiểu.
- Viết explicit mapping phù hợp với nghiệp vụ tìm kiếm sản phẩm.
- Phân biệt `dynamic: true`, `false`, `"strict"` và `"runtime"`.
- Kiểm tra lỗi khi gửi trường chưa khai báo, kể cả trong object lồng nhau.
- Lựa chọn chính sách mapping theo vòng đời dữ liệu, độ ổn định schema, tính chính xác và chi phí vận hành.
- Biết khi nào cần tạo index mới rồi `_reindex` thay vì cố đổi kiểu trường đang tồn tại.

## 2. Mapping có vai trò gì trong đường đi của document?

Elasticsearch nhận một document JSON qua Index API hoặc Bulk API. Khi xử lý, nó căn cứ vào mapping để chọn kiểu trường, cách phân tích văn bản, cấu trúc lưu trữ của Lucene và các thao tác truy vấn được phép.

```mermaid
flowchart LR
    A["Document JSON"] --> B{"Trường đã có mapping?"}
    B -->|"Có"| C["Dùng kiểu và cấu hình đã khai báo"]
    B -->|"Chưa"| D{"dynamic của object cha"}
    D -->|"true"| E["Suy luận và thêm field mapping"]
    D -->|"false"| F["Giữ trong _source, không tạo field mapping"]
    D -->|"strict"| G["Từ chối document"]
    D -->|"runtime"| H["Tạo runtime field khi phù hợp"]
    C --> I["Lucene index / lưu document"]
    E --> I
    F --> I
    H --> I
```

Các thuật ngữ quan trọng:

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| `_source` | Document JSON gốc được lưu để trả về, theo cấu hình của index; có thể chứa trường chưa được lập chỉ mục |
| `mappings.properties` | Cây các khai báo trường và kiểu dữ liệu |
| `dynamic` | Chính sách khi gặp trường **chưa có** mapping |
| `type` | Kiểu Elasticsearch, ví dụ `text`, `keyword`, `long`, `date` |
| `analyzer` | Cách phân tích giá trị `text` thành token cho tìm kiếm toàn văn |
| `doc_values` | Cấu trúc theo cột dùng cho sort, aggregation hoặc một số thao tác truy cập trường |
| `fields` | Các multi-field: một giá trị nguồn có nhiều cách lập chỉ mục, ví dụ `name` dạng `text` và `name.keyword` dạng `keyword` |
| `runtime` | Cơ chế diễn giải giá trị trường lúc truy vấn thay vì phải có cùng dạng chỉ mục thời điểm ingest |

Đừng xem mapping là một JSON Schema validator đầy đủ. Nó kiểm soát cách Elasticsearch hiểu và lập chỉ mục trường, nhưng **không tự thay thế mọi quy tắc nghiệp vụ** như bắt buộc `sku` phải có, `price` dương hay `created_at` không được ở tương lai. Các quy tắc đó cần được xác minh bởi ứng dụng, pipeline hoặc cơ chế kiểm tra dữ liệu thích hợp.

## 3. Dynamic mapping: để Elasticsearch tự nhận diện trường

Khi một index được phép dynamic mapping, nếu lần đầu Elasticsearch gặp một trường chưa khai báo, nó cố suy ra kiểu từ **giá trị JSON** và bổ sung mapping. Đây là hành vi mặc định phổ biến của các index Elasticsearch khi không đặt chính sách `dynamic` riêng.

### 3.1. Tạo index có dynamic mapping

Ví dụ trong Kibana Dev Tools hoặc HTTP client tương đương:

```http
PUT /products-dynamic-lab
{
  "mappings": {
    "dynamic": true
  }
}
```

Thêm document:

```http
PUT /products-dynamic-lab/_doc/101?refresh=wait_for
{
  "sku": "HEADPHONE-101",
  "name": "Tai nghe Bluetooth chống ồn",
  "price": 1490000,
  "category": "audio",
  "available": true,
  "created_at": "2026-11-29",
  "labels": ["bluetooth", "office"],
  "specs": {
    "color": "black",
    "battery_hours": 30
  }
}
```

Xem Elasticsearch đã sinh mapping như thế nào:

```http
GET /products-dynamic-lab/_mapping
```

Kết quả có thể bao gồm các trường suy luận theo hướng sau (đây là **minh họa rút gọn** và cấu hình thực tế có thể khác):

```json
{
  "products-dynamic-lab": {
    "mappings": {
      "dynamic": true,
      "properties": {
        "sku": {
          "type": "text",
          "fields": {
            "keyword": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "name": {
          "type": "text",
          "fields": {
            "keyword": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "price": { "type": "long" },
        "category": {
          "type": "text",
          "fields": {
            "keyword": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "available": { "type": "boolean" },
        "created_at": { "type": "date" },
        "labels": {
          "type": "text",
          "fields": {
            "keyword": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "specs": {
          "properties": {
            "color": {
              "type": "text",
              "fields": {
                "keyword": {
                  "type": "keyword",
                  "ignore_above": 256
                }
              }
            },
            "battery_hours": { "type": "long" }
          }
        }
      }
    }
  }
}
```

Điểm cần chú ý: Elasticsearch không thể đoán rằng `sku` là mã sản phẩm cần tìm chính xác, hay `category` dùng chủ yếu để lọc và làm bucket. Vì chúng được gửi như chuỗi, dynamic mapping thường tạo `text` kèm multi-field `keyword`. Bạn vẫn phải **chọn đúng trường** khi viết query: `match` trên `name`, `term` trên `category.keyword`.

### 3.2. Cơ chế suy luận kiểu thường gặp

| Giá trị JSON đầu tiên đủ điều kiện | Kiểu dynamic thường suy luận | Lưu ý |
| --- | --- | --- |
| `"Tai nghe"` | `text` + `keyword` multi-field | Có thể thay bằng dynamic template |
| `1200000` | `long` | Đây là giá trị số nguyên JSON |
| `12.5` | `float` hoặc kiểu số thực theo dynamic mapping của phiên bản/cấu hình | Không dùng suy luận này để quyết định độ chính xác tiền tệ |
| `true` / `false` | `boolean` | Chuỗi `"true"` không phải boolean JSON |
| `"2026-11-29"` | Thường là `date` nếu date detection nhận dạng | Cần dựa trên định dạng ngày và thiết lập nhận dạng |
| `{"color":"black"}` | Object với các property con | Chưa có `nested` tự động |
| `["a", "b"]` | Mapping theo phần tử đầu tiên có giá trị | Elasticsearch không có kiểu `array` độc lập |

Kiểu suy luận cụ thể đối với số thực, chuỗi ngày và quy tắc nhận dạng phụ thuộc phiên bản và các thiết lập `date_detection`, `dynamic_date_formats`, `numeric_detection`. Để xác minh chính xác, hãy kiểm tra kết quả `GET /<index>/_mapping` trên bản Elasticsearch đang dùng.

**Cảnh giác:** `numeric_detection` mặc định thường tắt, nên chuỗi `"1200000"` không tự trở thành số chỉ vì tất cả ký tự là chữ số. Khi bật, Elasticsearch có thể suy luận số từ chuỗi, nhưng điều này có thể làm sai mã sản phẩm, số điện thoại hoặc các identifier có số 0 đầu.

### 3.3. “Giá trị đầu tiên” ảnh hưởng mapping về sau

Giả sử document đầu tiên tạo ra:

```http
PUT /prices-dynamic-lab/_doc/1
{
  "price": "1,490,000"
}
```

Nếu index chưa tồn tại, tùy cấu hình tự động tạo index, `price` có thể được nhận như **chuỗi**, không phải số. Các document về sau gửi `price` kiểu JSON number sẽ phải tuân theo mapping đã được chọn; không thể trông chờ dynamic mapping tự đổi kiểu trường mỗi lần giá trị mới xuất hiện.

Kết quả có thể là query range/sort/aggregation bị lỗi hoặc mang ý nghĩa không mong muốn. Đây là lý do các trường quan trọng như tiền tệ, thời gian và ID nên dùng explicit mapping.

**Lưu ý chạy lab:** ví dụ trên phụ thuộc thiết lập cho phép tự tạo index. Để làm bài lặp lại được trên mọi môi trường, tốt hơn nên tạo index trước bằng `PUT /prices-dynamic-lab`.

### 3.4. `null`, mảng rỗng và object

Một trường có giá trị `null` hoặc mảng rỗng thường chưa cung cấp đủ dữ liệu để Elasticsearch tạo dynamic mapping; kiểu trường có thể chỉ được quyết định khi xuất hiện giá trị thực sự đầu tiên.

```json
{
  "discount": null,
  "tags": [],
  "specs": {
    "color": "black"
  }
}
```

Trong khi đó, object `specs` có thể làm xuất hiện mapping cho `specs.color`. Mảng các object **không tự động** tạo kiểu `nested`; nếu cần bảo toàn mối quan hệ các thuộc tính trong từng phần tử mảng, phải khai báo `nested` một cách có chủ đích.

## 4. Explicit mapping: khai báo kiểu theo nhu cầu nghiệp vụ

Với explicit mapping, người thiết kế xác định trước những trường quan trọng và cách Elasticsearch lập chỉ mục chúng. Đây thường là lựa chọn phù hợp với index nghiệp vụ có schema tương đối ổn định.

### 4.1. Tạo một index sản phẩm có mapping tường minh

```http
PUT /products-explicit-lab
{
  "mappings": {
    "dynamic": false,
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "price": {
        "type": "long",
        "coerce": false
      },
      "stock": {
        "type": "integer"
      },
      "available": {
        "type": "boolean"
      },
      "created_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "tags": {
        "type": "keyword"
      },
      "specs": {
        "type": "object",
        "dynamic": "strict",
        "properties": {
          "color": {
            "type": "keyword"
          },
          "battery_hours": {
            "type": "integer"
          }
        }
      }
    }
  }
}
```

Trong ví dụ, `dynamic: false` ở cấp root cho phép document có **trường mới** chưa khai báo mà không thêm chúng vào mapping (chúng vẫn có thể nằm trong `_source`). Riêng object `specs` đặt `dynamic: "strict"` để từ chối các thuộc tính con bất ngờ. Điều này minh họa rằng **chính sách dynamic có thể khác nhau theo từng object**.

Giải thích các quyết định:

| Trường | Kiểu | Vì sao chọn? |
| --- | --- | --- |
| `sku` | `keyword` | Tìm chính xác ID/mã sản phẩm; không cần tách token |
| `name` | `text` + `name.raw` dạng `keyword` | Tìm toàn văn và tùy nhu cầu có thể sort/filter theo toàn chuỗi |
| `description` | `text` | Tìm kiếm trong mô tả bằng analyzer |
| `category` | `keyword` | Lọc chính xác, nhóm `terms` aggregation |
| `price` | `long` | Lọc/sắp xếp/tính toán tiền theo đơn vị nguyên |
| `stock` | `integer` | Lọc số lượng tồn kho |
| `available` | `boolean` | Lọc trạng thái còn bán |
| `created_at` | `date` | Lọc thời gian, sắp xếp, `date_histogram` |
| `tags` | `keyword` | Lọc và thống kê theo nhãn |
| `specs` | `object` với dynamic strict | Kiểm soát danh sách thuộc tính kỹ thuật |

`coerce: false` trên `price` yêu cầu không ép kiểu đầu vào theo các phép coerce mặc định của trường. Vì vậy JSON string `"1490000"` không được coi tương đương JSON number `1490000` ở trường này. Điều đó hữu ích khi muốn phát hiện lỗi chuẩn hóa dữ liệu ngay lúc ingest.

**Không nhầm explicit mapping với strict.** Chỉ việc khai báo `properties` chưa làm index tự động từ chối trường mới: nếu bỏ `dynamic`, việc thêm field có thể vẫn diễn ra theo dynamic mapping mặc định.

### 4.2. Ghi document hợp lệ và truy vấn đúng trường

```http
PUT /products-explicit-lab/_doc/101?refresh=wait_for
{
  "sku": "HEADPHONE-101",
  "name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây cho môi trường văn phòng",
  "category": "audio",
  "price": 1490000,
  "stock": 12,
  "available": true,
  "created_at": "2026-11-29",
  "tags": ["bluetooth", "office"],
  "specs": {
    "color": "black",
    "battery_hours": 30
  }
}
```

Tìm tên theo từ khóa và lọc theo danh mục/giá:

```http
GET /products-explicit-lab/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe chống ồn"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        },
        {
          "range": {
            "price": {
              "lte": 2000000
            }
          }
        },
        {
          "term": {
            "available": true
          }
        }
      ]
    }
  },
  "sort": [
    {
      "_score": "desc"
    },
    {
      "price": "asc"
    }
  ]
}
```

Tổng hợp theo danh mục:

```http
GET /products-explicit-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    },
    "average_price": {
      "avg": {
        "field": "price"
      }
    }
  }
}
```

Chính explicit mapping cho phép ta **biết trước** `category` là keyword và `price` là số, do đó có thể thiết kế query và aggregation rõ ràng, tránh dựa vào các kiểu suy luận tình cờ của dữ liệu đầu tiên.

### 4.3. Mapping cũng quyết định chi phí lưu trữ và tìm kiếm

Các lựa chọn `text`, `keyword`, multi-field, doc values, analyzer hay indexed field ảnh hưởng đến dung lượng index và hành vi truy vấn:

- Thêm `name.raw` tăng khả năng lọc/sắp xếp theo nguyên chuỗi nhưng cũng cần thêm dữ liệu lập chỉ mục.
- Trường `text` dùng analyzer để tạo token; có thể phù hợp tìm kiếm toàn văn nhưng không phải lựa chọn mặc định cho mọi mã định danh.
- `keyword` hữu ích cho term query, sort và aggregation; các giá trị có cardinality cao vẫn có thể tạo chi phí đáng kể cho aggregation.
- Trường số, ngày và vector cần mapping tương ứng để dùng cấu trúc truy vấn tối ưu của Lucene.
- Với dữ liệu tiếng Việt, chất lượng analyzer/tách từ cần được thiết kế và kiểm thử riêng; khai báo `type: "text"` chưa bảo đảm hiểu đúng mọi cách viết tiếng Việt.

## 5. Chế độ strict: từ chối trường chưa được khai báo

Khi đặt `dynamic: "strict"` trên một object, Elasticsearch sẽ **từ chối document có field chưa được khai báo** trong phạm vi đó, thay vì tự bổ sung mapping hoặc lặng lẽ bỏ qua việc lập chỉ mục.

### 5.1. Tạo index strict ở root

```http
PUT /orders-strict-lab
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "total_amount": {
        "type": "long"
      },
      "created_at": {
        "type": "date"
      },
      "customer": {
        "type": "object",
        "properties": {
          "id": {
            "type": "keyword"
          },
          "tier": {
            "type": "keyword"
          }
        }
      }
    }
  }
}
```

Gửi document chỉ gồm các field đã được khai báo:

```http
PUT /orders-strict-lab/_doc/O-1001?refresh=wait_for
{
  "order_id": "O-1001",
  "status": "paid",
  "total_amount": 1490000,
  "created_at": "2026-11-29T08:30:00Z",
  "customer": {
    "id": "C-05",
    "tier": "silver"
  }
}
```

Kỳ vọng thao tác thành công, giả sử index vừa được tạo và node sẵn sàng.

### 5.2. Trường bất ngờ ở root bị từ chối

```http
PUT /orders-strict-lab/_doc/O-1002
{
  "order_id": "O-1002",
  "status": "paid",
  "total_amount": 990000,
  "promo_code": "BLACKFRIDAY"
}
```

`promo_code` chưa xuất hiện trong `properties`. Elasticsearch sẽ báo lỗi liên quan tới strict dynamic mapping, thường có thông tin kiểu `strict_dynamic_mapping_exception` trong phản hồi hoặc nguyên nhân lồng nhau. Document này **không được chấp nhận**; không nên diễn giải lỗi như việc hệ thống chỉ bỏ qua trường `promo_code`.

Nếu ứng dụng thật cần trường `promo_code`, cần thiết kế thay đổi schema: thêm explicit field mapping phù hợp trước khi gửi lại dữ liệu.

### 5.3. Trường mới trong object lồng nhau cũng cần kiểm soát

`dynamic` có tính kế thừa xuống inner object nếu object con không đặt chính sách riêng. Vì thế, trong ví dụ trên, `customer` cũng chịu chính sách strict của root.

```http
PUT /orders-strict-lab/_doc/O-1003
{
  "order_id": "O-1003",
  "status": "paid",
  "total_amount": 580000,
  "customer": {
    "id": "C-06",
    "tier": "gold",
    "unexpected_flag": true
  }
}
```

`customer.unexpected_flag` chưa được khai báo nên request cũng thất bại. Strict là chính sách **theo phạm vi object**, không chỉ là tùy chọn ở root.

Bạn có thể ghi đè chính sách cho một object con:

```http
PUT /orders-mixed-lab
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "metadata": {
        "type": "object",
        "dynamic": false,
        "properties": {
          "channel": {
            "type": "keyword"
          }
        }
      }
    }
  }
}
```

Trong index này:

- `order_id` được khai báo và có thể tìm chính xác.
- Thêm một field chưa khai báo **ở root** bị từ chối.
- Field mới **bên trong `metadata`** có thể xuất hiện trong `_source` nhưng không được lập chỉ mục, vì riêng object đó đặt `dynamic: false`.

### 5.4. Strict không phải kiểm tra nghiệp vụ đầy đủ

Strict xác nhận **tên trường mới có được phép hay không**. Nó không tự bảo đảm:

- Mọi trường bắt buộc đều có mặt trong document.
- Giá tiền không âm hoặc nhỏ hơn ngưỡng nghiệp vụ.
- Trạng thái `status` chỉ nhận một trong các giá trị `draft`, `paid`, `cancelled`.
- Một mã khách hàng thật sự tồn tại trong CSDL khác.
- Dữ liệu được phép truy cập bởi đúng người dùng.

Ngay cả giá trị của trường **đã khai báo** cũng chịu những quy tắc parse/coerce riêng của kiểu field. Muốn kiểm soát chặt kiểu đầu vào, cân nhắc cấu hình như `coerce: false` cho số và bổ sung kiểm tra ở ứng dụng/pipeline. Muốn phân quyền hoặc bảo vệ dữ liệu nhạy cảm, cần cấu hình bảo mật của Elasticsearch; strict mapping không đóng vai trò thay thế.

## 6. So sánh bốn chính sách của `dynamic`

Đặt chính sách trong `mappings` của index, hoặc trong một object field có cấu trúc `properties`:

| Giá trị `dynamic` | Khi xuất hiện trường mới | Có thêm mapping cho trường? | Tìm kiếm trường mới ngay như indexed field? | Khi nào phù hợp? |
| --- | --- | --- | --- | --- |
| `true` | Chấp nhận và suy luận kiểu | Có, thường là field được lập chỉ mục | Có, tùy kiểu và refresh | Khám phá dữ liệu, prototype, schema linh hoạt |
| `false` | Chấp nhận document, bỏ qua field mới khi lập chỉ mục | Không | Không, dù có thể thấy trong `_source` | Chỉ muốn index các trường được khai báo |
| `"strict"` | Từ chối document có field mới | Không | Không vì document thất bại | Schema ổn định, phát hiện lỗi dữ liệu sớm |
| `"runtime"` | Thêm field mới theo cơ chế dynamic runtime khi loại dữ liệu được hỗ trợ | Có thể sinh runtime field | Có thể truy vấn qua runtime field, thường tốn xử lý lúc query | Khám phá dữ liệu khi muốn giảm việc lập chỉ mục field động |

Điểm khác biệt quan trọng giữa `false` và `"strict"`:

- `false` **chấp nhận document** có trường mới. Trường mới có thể nằm trong `_source` nhưng **không có chỉ mục để tìm kiếm**.
- `"strict"` **từ chối thao tác ghi** nếu trường mới vi phạm mapping, giúp phát hiện schema drift ngay khi ingest.
- `true` biến trường mới thành một phần schema lập chỉ mục, có thể làm số lượng field tăng nhanh nếu dữ liệu thiếu chuẩn hóa.
- `"runtime"` cung cấp một cách xử lý linh hoạt khác, nhưng không nên xem là miễn phí; việc tính giá trị lúc truy vấn có thể tạo chi phí CPU.

Ở nhiều hệ thống nghiệp vụ, một lựa chọn tốt là **explicit mapping cho trường quan trọng** và chính sách dynamic phù hợp theo từng vùng dữ liệu. Không phải mọi index đều cần strict hoàn toàn.

## 7. Thực hành đối chiếu cùng một document với ba kiểu mapping

Để quan sát sự khác biệt một cách nhất quán, hãy dùng ba index **riêng biệt**. Đây là ví dụ chạy được trong Dev Tools, không yêu cầu truy cập các file của module khác.

### 7.1. Tạo ba index

```http
PUT /mapping-demo-true
{
  "mappings": {
    "dynamic": true,
    "properties": {
      "sku": {
        "type": "keyword"
      }
    }
  }
}

PUT /mapping-demo-false
{
  "mappings": {
    "dynamic": false,
    "properties": {
      "sku": {
        "type": "keyword"
      }
    }
  }
}

PUT /mapping-demo-strict
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword"
      }
    }
  }
}
```

### 7.2. Gửi cùng một payload

```http
PUT /mapping-demo-true/_doc/1?refresh=wait_for
{
  "sku": "P-101",
  "promo_label": "new-arrival"
}

PUT /mapping-demo-false/_doc/1?refresh=wait_for
{
  "sku": "P-101",
  "promo_label": "new-arrival"
}

PUT /mapping-demo-strict/_doc/1?refresh=wait_for
{
  "sku": "P-101",
  "promo_label": "new-arrival"
}
```

Dự kiến:

1. `mapping-demo-true`: thành công; `promo_label` được thêm mapping động.
2. `mapping-demo-false`: thành công; `promo_label` được lưu trong `_source` nhưng không trở thành indexed field.
3. `mapping-demo-strict`: thất bại do `promo_label` chưa khai báo. Nếu muốn thành công, chỉ gửi `sku` hoặc mở rộng explicit mapping.

### 7.3. Kiểm tra mapping, `_source` và khả năng tìm kiếm

```http
GET /mapping-demo-true/_mapping
GET /mapping-demo-false/_mapping
GET /mapping-demo-strict/_mapping

GET /mapping-demo-true/_doc/1
GET /mapping-demo-false/_doc/1
GET /mapping-demo-strict/_doc/1
```

Với index strict, `GET /mapping-demo-strict/_doc/1` dự kiến không tìm được document vì ghi trước đó thất bại.

Thử tìm chính xác `promo_label` trên hai index thành công:

```http
GET /mapping-demo-true/_search
{
  "query": {
    "term": {
      "promo_label.keyword": "new-arrival"
    }
  }
}

GET /mapping-demo-false/_search
{
  "query": {
    "term": {
      "promo_label.keyword": "new-arrival"
    }
  }
}
```

Trên `mapping-demo-true`, dynamic mapping chuỗi thông thường có multi-field `promo_label.keyword`; vì vậy có thể tìm document. Trên `mapping-demo-false`, trường ấy **không tồn tại trong mapping**, nên sẽ không có hit từ điều kiện này. Đây là biểu hiện trực tiếp cho sự khác biệt giữa **dữ liệu có trong `_source`** và **dữ liệu có thể tìm bằng index**.

### 7.4. Bảng kỳ vọng sau lab

| Điều kiện kiểm tra | `dynamic: true` | `dynamic: false` | `dynamic: "strict"` |
| --- | --- | --- | --- |
| Ghi payload có `promo_label` | Thành công | Thành công | Thất bại |
| `_source` chứa `promo_label` | Có | Có | Không có document |
| `_mapping` có `promo_label` | Có | Không | Không |
| `term` trên `promo_label.keyword` tìm thấy hit | Thông thường có sau refresh | Không | Không có document để tìm |
| Mục đích chính | Tự mở rộng schema | Giữ schema indexed cố định | Bắt lỗi field bất ngờ |

## 8. Dynamic mapping có thể gây “mapping explosion” như thế nào?

Một hệ thống ingest log nhận các object như:

```json
{
  "request_id": "R-101",
  "custom_metrics": {
    "metric_user_101": 10,
    "metric_user_102": 20,
    "metric_user_103": 30
  }
}
```

Nếu mỗi request tạo một tên field mới, dynamic mapping có thể làm số lượng field tăng rất nhanh. Điều này thường được gọi là **mapping explosion**.

Hệ quả có thể gồm:

- Tăng kích thước mapping/cluster state, gây thêm áp lực bộ nhớ và công việc điều phối.
- Tăng số field và cấu trúc index, khiến ingest và quản trị phức tạp hơn.
- Vượt giới hạn số field của index, khiến các document mới thất bại.
- Khó xây query, dashboard, schema chung và quy trình nâng cấp nhất quán.

Giải pháp phải phù hợp với bản chất dữ liệu:

- **Khai báo explicit properties** cho các trường thật sự cần lọc, tìm kiếm hoặc thống kê.
- Dùng `dynamic: false` với vùng metadata linh hoạt nếu chỉ cần giữ nội dung trong `_source`.
- Dùng **`flattened`** cho một số object dạng key-value có tập khóa rất lớn hoặc không ổn định, nếu semantics truy vấn của nó đáp ứng nhu cầu.
- Dùng **runtime fields** khi cần diễn giải một số field lúc tìm kiếm nhưng không muốn lập chỉ mục đầy đủ cho từng field động.
- Chuẩn hóa dữ liệu ở pipeline để key không vô tình mang giá trị biến thiên như user ID hay session ID.
- Thiết lập và theo dõi giới hạn mapping field theo nhu cầu thực; không đơn giản nâng giới hạn vô hạn rồi bỏ qua nguyên nhân.

Lưu ý: `flattened` không có toàn bộ semantics của một object với nhiều field typed riêng; truy vấn/sort/range cần được thiết kế phù hợp kiểu dữ liệu này. Runtime field cũng có chi phí lúc query. Cần chọn dựa trên truy vấn thật.

## 9. Dynamic templates: tự động nhưng theo quy tắc có chủ đích

Một trung gian giữa để Elasticsearch suy luận hoàn toàn và liệt kê thủ công mọi field là **dynamic template**. Template cho phép đặt quy tắc khi Elasticsearch phát hiện field mới, ví dụ mọi chuỗi trong một vùng dữ liệu nên là `keyword`.

```http
PUT /events-template-lab
{
  "mappings": {
    "dynamic": true,
    "dynamic_templates": [
      {
        "strings_as_keywords": {
          "match_mapping_type": "string",
          "mapping": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      }
    ],
    "properties": {
      "event_id": {
        "type": "keyword"
      },
      "occurred_at": {
        "type": "date"
      }
    }
  }
}
```

Thêm document:

```http
PUT /events-template-lab/_doc/1?refresh=wait_for
{
  "event_id": "E-01",
  "occurred_at": "2026-11-29T10:00:00Z",
  "service": "catalog",
  "region": "ap-southeast"
}
```

Kiểm tra:

```http
GET /events-template-lab/_mapping
```

Theo template, các field chuỗi mới `service` và `region` được mapping thành `keyword` thay vì `text` kèm `keyword` trong ví dụ mặc định. Template chỉ áp dụng cho trường **mới được phát hiện** và khớp điều kiện, không tự chuyển đổi mapping trường đã có.

**Cảnh giác:** dynamic templates không thay thế việc kiểm soát số field. Nếu dữ liệu tạo ra hàng nghìn tên field mới, template vẫn có thể sinh ra hàng nghìn mapping field. Thứ tự và điều kiện match của nhiều dynamic template cũng ảnh hưởng kết quả, nên cần có dữ liệu mẫu để kiểm chứng.

## 10. Object lồng nhau: strict kế thừa thế nào và khi nào cần `nested`?

### 10.1. Chính sách dynamic được xác định theo từng object

Xét mapping:

```http
PUT /catalog-objects-lab
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "attributes": {
        "type": "object",
        "dynamic": true,
        "properties": {
          "brand": {
            "type": "keyword"
          }
        }
      },
      "compliance": {
        "type": "object",
        "properties": {
          "approved": {
            "type": "boolean"
          }
        }
      }
    }
  }
}
```

Ở đây:

- Root strict: field `unknown_root` sẽ bị từ chối.
- `attributes` có `dynamic: true`: field mới như `attributes.screen_size` có thể tự được mapping.
- `compliance` không ghi `dynamic`: nó thừa hưởng strict từ root; field `compliance.unknown_flag` bị từ chối.

Document minh họa:

```http
PUT /catalog-objects-lab/_doc/1
{
  "sku": "LAPTOP-101",
  "attributes": {
    "brand": "ExampleBrand",
    "screen_size": 14
  },
  "compliance": {
    "approved": true
  }
}
```

Ghi thành công nếu không có lỗi khác. Thêm `compliance.unknown_flag` vào document sẽ làm thao tác bị từ chối.

### 10.2. `object` và `nested` giải quyết hai vấn đề khác nhau

`dynamic` trả lời câu hỏi: *cho phép một trường mới xuất hiện hay không?* `object` và `nested` trả lời câu hỏi: *biểu diễn cấu trúc JSON lồng nhau để tìm kiếm theo quan hệ giữa các thuộc tính thế nào?*

Ví dụ:

```json
{
  "sku": "SHIRT-01",
  "variants": [
    {"color": "red", "size": "L"},
    {"color": "blue", "size": "S"}
  ]
}
```

Với `variants` kiểu `object`, các giá trị có thể được flatten theo cách khiến query kết hợp `color=red` và `size=S` khớp dù **không có một biến thể duy nhất** mang cả hai giá trị.

Nếu nghiệp vụ cần bảo toàn cặp màu-kích thước trong từng phần tử, hãy khai báo `variants` là `nested` và dùng `nested query`. Đây là quyết định mapping cần thực hiện ngay từ đầu; bật strict trên `variants` không tự biến `object` thành `nested`.

```http
PUT /shirts-nested-lab
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "variants": {
        "type": "nested",
        "properties": {
          "color": {
            "type": "keyword"
          },
          "size": {
            "type": "keyword"
          }
        }
      }
    }
  }
}
```

Khi truy vấn, phải dùng đúng kiểu `nested`:

```http
GET /shirts-nested-lab/_search
{
  "query": {
    "nested": {
      "path": "variants",
      "query": {
        "bool": {
          "filter": [
            { "term": { "variants.color": "red" } },
            { "term": { "variants.size": "S" } }
          ]
        }
      }
    }
  }
}
```

Muốn chạy thực tế, cần thêm document `SHIRT-01` vào index trước. Với dữ liệu mẫu đã nêu, truy vấn `red + S` đúng ra **không khớp** khi dùng nested, vì chúng thuộc hai phần tử khác nhau.

## 11. Dynamic runtime mapping: linh hoạt nhưng tính toán khi truy vấn

Elasticsearch cũng hỗ trợ giá trị `dynamic: "runtime"` trong những phiên bản có tính năng tương ứng. Khi field mới có kiểu được nhận diện, Elasticsearch có thể thêm **runtime field** thay vì indexed field thông thường.

```http
PUT /events-runtime-lab
{
  "mappings": {
    "dynamic": "runtime",
    "properties": {
      "event_id": {
        "type": "keyword"
      }
    }
  }
}
```

Thêm dữ liệu:

```http
PUT /events-runtime-lab/_doc/1?refresh=wait_for
{
  "event_id": "E-1001",
  "service": "checkout",
  "latency_ms": 57
}
```

Xem mapping để kiểm tra field nào được thêm dưới `runtime`:

```http
GET /events-runtime-lab/_mapping
```

Khác với `dynamic: false`, các runtime field được khai báo có thể dùng trong một số truy vấn/aggregation phù hợp. Tuy nhiên chúng thường yêu cầu diễn giải giá trị lúc query; đối với dữ liệu lớn và filter chạy thường xuyên, chi phí có thể cao hơn các indexed field tương đương.

**Không nên suy luận** rằng runtime field hỗ trợ giống hệt mọi lựa chọn của trường indexed thông thường. Kiểu hỗ trợ, cú pháp và giới hạn phụ thuộc phiên bản Elasticsearch cùng loại truy vấn. Một thiết kế hay gặp là indexed field cho tiêu chí tìm kiếm nóng và runtime field cho metadata linh hoạt được truy vấn thỉnh thoảng.

## 12. Mapping có thể thay đổi đến đâu sau khi index đã có dữ liệu?

Mapping của Elasticsearch không phải sơ đồ có thể tùy ý đổi kiểu khi dữ liệu đã được lập chỉ mục. Một số thay đổi được hỗ trợ, nhưng **kiểu của field hiện có** nhìn chung không thể đổi trực tiếp trên cùng index.

### 12.1. Thêm field mới có chủ đích

Giả sử index `products-explicit-lab` đã tồn tại, ta muốn thêm `brand`:

```http
PUT /products-explicit-lab/_mapping
{
  "properties": {
    "brand": {
      "type": "keyword"
    }
  }
}
```

Việc bổ sung một field mapping hợp lệ thường được hỗ trợ. Vì root đang `dynamic: false`, trước khi thêm mapping thì những document mang `brand` có thể đã lưu giá trị trong `_source` nhưng chưa được lập chỉ mục.

**Thêm mapping không tự động lập chỉ mục lại các giá trị cũ** đang chỉ nằm trong `_source`. Nếu muốn các document cũ tìm kiếm được bằng `brand`, cần reprocess/reindex những document đó theo quy trình phù hợp.

### 12.2. Không đổi kiểu field tùy tiện

Nếu `price` đã được tạo là `keyword`, không thể chỉ gọi:

```http
PUT /products-explicit-lab/_mapping
{
  "properties": {
    "price": {
      "type": "long"
    }
  }
}
```

Request thay đổi kiểu như vậy sẽ không phù hợp nếu trường hiện có đã là loại khác. Cần xây một index mới với mapping đúng, sau đó chuyển dữ liệu.

### 12.3. Quy trình index mới + reindex + alias

Ví dụ tổng quát:

```mermaid
flowchart LR
    V1["products-v1: mapping cũ"] --> R["_reindex / pipeline chuyển đổi"]
    R --> V2["products-v2: mapping mới"]
    V2 --> QA["Kiểm tra count, mẫu dữ liệu, query, aggregation"]
    QA --> SW["Chuyển alias đọc"]
    SW --> C["Ứng dụng dùng tên alias ổn định"]
```

Các bước:

1. Tạo `products-v2` với mapping và analyzer mới, có thể kèm index template thích hợp.
2. Reindex dữ liệu từ `products-v1` sang `products-v2`. Nếu đổi định dạng field, phải **biến đổi dữ liệu** để phù hợp kiểu mới.
3. Kiểm tra số document, lỗi reindex, dữ liệu mẫu, Query DSL, aggregation và performance.
4. Nếu nguồn vẫn đang được ghi, thiết kế **đồng bộ thay đổi phát sinh** trong khi reindex (dual-write, CDC hoặc quy trình phù hợp); một lần reindex không tự giải quyết mọi thay đổi đồng thời.
5. Chuyển alias đọc/ghi theo kế hoạch được kiểm soát; theo dõi lỗi và phương án quay lại phiên bản trước khi cần.

Minh họa API reindex khi nguồn/đích có dữ liệu tương thích:

```http
POST /_reindex
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
```

Lệnh này chỉ là ví dụ về cơ chế. Nó **không tự tạo mapping đúng cho `products-v2`**, không tự chuyển chuỗi giá tiền không hợp lệ thành số và không bảo đảm đồng bộ thay đổi phát sinh trong lúc chạy. Reindex có thể tốn tài nguyên đáng kể, cần giám sát và thử trên môi trường phù hợp.

Nếu ứng dụng dùng alias `products-read` đã trỏ `products-v1` và cả hai index đã được chuẩn bị, có thể chuyển alias bằng một request:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "products-v1",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products-read"
      }
    }
  ]
}
```

Đây là một thao tác cập nhật alias theo request; ứng dụng cần xác minh quá trình đồng bộ ghi, quyền truy cập và cách rollback. Không xóa index cũ trước khi hoàn thành kiểm tra.

## 13. Mapping và chất lượng truy vấn: những hệ quả thực tế

### 13.1. Analyzer ảnh hưởng tới full-text search

`name` kiểu `text` được analyzer xử lý thành token cho lập chỉ mục và truy vấn. Với tiếng Việt, tokenization, chuẩn hóa chữ hoa/chữ thường, dấu và synonym đều ảnh hưởng khả năng tìm các cụm như “tai nghe không dây”.

Dynamic mapping thông thường không hiểu rằng dữ liệu của ứng dụng là tiếng Việt và cần bộ quy tắc phân tích nào. Nếu chất lượng tìm kiếm là yêu cầu trọng tâm, nên chủ động định nghĩa mapping và analyzer phù hợp, rồi đo relevance với bộ câu hỏi thực.

### 13.2. Query DSL phải phù hợp kiểu field

| Mục tiêu | Field phù hợp | Truy vấn thường dùng |
| --- | --- | --- |
| Tìm theo tên sản phẩm | `name` kiểu `text` | `match`, `multi_match` |
| Tìm chính xác SKU | `sku` kiểu `keyword` | `term` |
| Lọc danh mục | `category` kiểu `keyword` | `term`/`terms` |
| Giá nhỏ hơn ngưỡng | `price` kiểu số | `range` |
| Lọc theo ngày | `created_at` kiểu `date` | `range` |
| Thống kê theo danh mục | `category` kiểu `keyword` | `terms aggregation` |
| Tìm ý nghĩa bằng embedding | Trường vector được khai báo rõ ràng | kNN/vector query theo phiên bản |

Một query dùng sai trường đôi khi **không báo lỗi** mà chỉ trả 0 kết quả hoặc kết quả không mong muốn. Vì vậy luôn đọc `_mapping` và thiết kế tests theo nghiệp vụ tìm kiếm.

### 13.3. Mapping ảnh hưởng tới tài nguyên cluster

Dynamic mapping không kiểm soát có thể gây quá nhiều field và cluster state lớn. Nhiều multi-field không cần thiết tăng chi phí lập chỉ mục/lưu trữ. Runtime field có thể tăng chi phí xử lý query; fielddata trên `text` có thể gây áp lực heap. Quy tắc mapping là một phần của **tối ưu hiệu năng**, không chỉ là chuyện “định dạng JSON cho đúng”.

Với các hệ thống nhiều shard, nhiều index và cluster phân tán, mapping không nhất quán cũng làm việc tìm kiếm hợp nhất khó hơn: cùng field `price` ở index A là số, ở index B là text/keyword khiến query/aggregation không có semantics thống nhất.

## 14. Những sai lầm thường gặp và cách khắc phục

| Sai lầm | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| Để dynamic mapping suy luận hết mọi trường nghiệp vụ | Kiểu dữ liệu bị quyết định bởi document đầu tiên | Khai báo explicit mapping cho trường quan trọng |
| Nghĩ explicit properties tự động bật strict | Trường mới vẫn xuất hiện nếu dynamic còn true | Đặt chính sách `dynamic` rõ ràng |
| Nghĩ `dynamic: false` sẽ từ chối field mới | Dữ liệu vẫn được nhận nhưng không thể search field chưa map | Chọn `"strict"` nếu cần reject |
| Nghĩ strict cũng kiểm tra trường bắt buộc | Document thiếu `sku` có thể vẫn hợp lệ về mặt mapping | Validate ở ứng dụng/pipeline |
| Dùng `term` trên `text` khi cần so khớp cả giá trị | Kết quả không tương đương lọc keyword chính xác | Dùng field `keyword` tương ứng |
| Dùng `match` trên mã SKU | Analyzer có thể biến đổi giá trị theo cách không mong muốn | Mapping `keyword` và term query |
| Gửi `"1490000"` khi muốn số nhưng chưa kiểm soát coerce | Có thể bị ép kiểu hoặc lỗi tùy mapping | Chuẩn hóa JSON number; dùng `coerce: false` khi cần |
| Để khóa động biến thành tên field | Mapping explosion | Dùng object phù hợp, `flattened` hoặc thiết kế lại dữ liệu |
| Tưởng thêm mapping sẽ cập nhật các document cũ | Giá trị cũ vẫn chưa có index cho field mới | Reprocess/reindex document cũ |
| Cố đổi `keyword` sang `long` trên field có sẵn | Elasticsearch từ chối thay đổi không tương thích | Tạo index mới, biến đổi và reindex |
| Bật `fielddata=true` trên nhiều `text` | Heap có thể tăng mạnh | Dùng multi-field `keyword` khi phù hợp |
| Xem strict như cơ chế phân quyền | Có thể vẫn lưu/trả về dữ liệu nhạy cảm trong field hợp lệ | Dùng xác thực, phân quyền, chính sách dữ liệu |

### 14.1. Chẩn đoán khi Bulk API có item lỗi

Bulk API có thể trả HTTP thành công nhưng một vài thao tác ghi bị từ chối vì strict mapping hoặc sai kiểu field. Hãy kiểm tra `errors` và từng `items[i].<action>.error` để biết **document nào** thất bại. Đừng chỉ đọc HTTP status của cả request.

Một lỗi field chưa được khai báo là lỗi **dữ liệu/schema**, thường không nên retry mù quáng: phải sửa payload hoặc cập nhật mapping sau khi đã đánh giá thay đổi schema. Một lỗi tài nguyên tạm thời như `429` lại cần chiến lược retry khác. Hai loại vấn đề này phải được phân biệt rõ ràng.

### 14.2. Lỗi sai kiểu dù field đã khai báo

Ví dụ `price` được khai báo `long` với `coerce: false`:

```http
PUT /products-explicit-lab/_doc/102
{
  "sku": "HEADPHONE-102",
  "name": "Tai nghe cho phòng họp",
  "price": "không rõ",
  "category": "audio"
}
```

Thao tác thường thất bại vì `price` không parse được thành giá trị số đã khai báo. Lỗi này **không xuất phát từ strict hay dynamic**, mà từ bộ phân tích kiểu dữ liệu của field.

Nếu cần biểu diễn “giá chưa có”, nên thống nhất mô hình dữ liệu như bỏ trường, dùng `null` thích hợp hoặc một trạng thái riêng; không nhét chuỗi mô tả vào field số rồi mong mapping tự thích ứng.

## 15. Tích hợp Java và Spring Data Elasticsearch

Trong ứng dụng Java/Spring Boot, mapping thường gắn với kiểu dữ liệu domain và quy tắc serialization. Có thể dùng **Elasticsearch Java API Client** để tạo index/mapping, hoặc **Spring Data Elasticsearch** với annotation và API quản lý index tùy phiên bản.

Ví dụ ý tưởng một lớp document trong Spring Data Elasticsearch (cú pháp minh họa, imports và API cụ thể cần đối chiếu với phiên bản thư viện đang dùng):

```java
@Document(indexName = "products-explicit-lab")
public class ProductDocument {

    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @Field(type = FieldType.Text)
    private String name;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Long)
    private Long price;

    @Field(type = FieldType.Date)
    private Instant createdAt;

    // Constructor/getter/setter theo thiết kế ứng dụng
}
```

Bài học quan trọng:

- Annotation trong ứng dụng và mapping đã tồn tại trên server **phải tương thích**. Chỉnh annotation không mặc nhiên đổi mapping của index có dữ liệu.
- Nếu nhiều service ghi vào cùng index, cần có **schema contract** và cách quản lý thay đổi trường thống nhất, không để mỗi service tự tạo mapping theo payload đầu tiên.
- Với mô hình strict, API nhận dữ liệu phải validate rõ tên field, kiểu, ý nghĩa và phiên bản schema trước khi Bulk/Index.
- Nếu cần zero-downtime schema change, thường dùng index versioning, reindex và alias với quy trình chuyển đổi dữ liệu.
- Phần Mapping quyết định các Query DSL, aggregation, tìm kiếm vector mà client có thể sử dụng hiệu quả; lựa chọn mapper/serializer ảnh hưởng trực tiếp dữ liệu được gửi đi.

## 16. Tiêu chí chọn dynamic, explicit và strict trong dự án

Không có một chính sách duy nhất tối ưu cho mọi loại index. Quyết định nên dựa trên **mức độ biến động schema**, **tầm quan trọng của truy vấn** và **cách xử lý dữ liệu bất ngờ**.

| Loại dữ liệu | Điểm xuất phát nên cân nhắc | Lý do |
| --- | --- | --- |
| Danh mục sản phẩm, đơn hàng, tài khoản tìm kiếm | Explicit mapping + strict hoặc false theo hợp đồng dữ liệu | Tránh mapping sai và lỗi schema thầm lặng |
| Dữ liệu log có một số field ổn định, metadata biến động | Explicit field chính + object có dynamic false/flattened/runtime | Bảo vệ field chính khỏi mapping explosion |
| Prototype, notebook, dữ liệu khám phá | Dynamic mapping có kiểm soát | Tốc độ thử nghiệm, nhưng phải xem `_mapping` thường xuyên |
| Sự kiện có thuộc tính string mới nhưng thường dùng exact match | Dynamic templates cho các field được kiểm soát | Tự động hóa kiểu field theo quy tắc |
| Document nhiều đặc tính kỹ thuật thay đổi theo ngành hàng | Phân tách typed fields quan trọng và vùng linh hoạt | Duy trì query quan trọng mà vẫn mở rộng metadata |
| Dữ liệu yêu cầu tính đầy đủ/độ chính xác cao | Strict kết hợp validate nghiệp vụ | Fail sớm khi field bất ngờ, dễ giám sát lỗi ingest |

Một quy trình thiết kế thực tế:

1. Liệt kê các truy vấn nghiệp vụ: full-text, exact filter, sort, aggregation, vector, điều kiện thời gian.
2. Đánh dấu trường cần indexed field ổn định, chọn kiểu, analyzer, multi-field và doc values phù hợp.
3. Chỉ định vùng nào có thể nhận field mới, dùng `dynamic` theo **từng object**.
4. Xác định cách phản ứng với field bất ngờ: chấp nhận, lưu nhưng không index, hoặc từ chối.
5. Tạo index thử, ingest dữ liệu đại diện và **đọc lại `_mapping`**.
6. Kiểm tra query, aggregate, lỗi parse/coerce, hiệu năng và giới hạn số field.
7. Đưa mapping vào quy trình versioning/template/reindex thay vì thay đổi ngẫu hứng trên production.

## 17. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập A — Dự đoán dynamic mapping

Tạo index mặc định và gửi document:

```json
{
  "sku": "000123",
  "price": 199000,
  "discount": null,
  "labels": ["sale", "new"],
  "created_at": "2026-11-29"
}
```

Hãy dự đoán mapping của `sku`, `price`, `discount`, `labels` và `created_at`. Sau đó truy vấn `_mapping` để kiểm chứng. Giải thích vì sao `sku` không nên tự đổi thành số dù chỉ chứa chữ số.

### Bài tập B — So sánh ba chính sách

Dùng lab mục 7 để thực hiện ba yêu cầu:

1. Gửi document có field `promo_label` vào ba index.
2. Đọc `_source` và `_mapping` sau khi ghi.
3. Tìm bằng `term` trên `promo_label.keyword` và giải thích vì sao một index trả hit, một index không có hit và một index từ chối lúc ghi.

### Bài tập C — Strict ở root, linh hoạt ở object con

Thiết kế một index sự kiện với các yêu cầu:

- `event_id` và `event_type` là keyword.
- `occurred_at` là date.
- Không chấp nhận field mới ở root.
- Trong `metadata` có thể xuất hiện nhiều key bất ngờ nhưng chúng chỉ cần được lưu ở `_source`, chưa cần tìm kiếm.

Hãy viết mapping và thử gửi document chứa `metadata.request_id`; sau đó thêm `unknown_root` và quan sát lỗi.

### Bài tập D — Mapping evolution

Một index đang lưu `price` là keyword, trong khi hệ thống cần range query và average aggregation. Hãy nêu một kế hoạch chuyển đổi:

1. Kiểm tra dữ liệu nguồn có thể parse thành số không.
2. Tạo index mới với `price` kiểu số và quy tắc đơn vị tiền.
3. Reindex kèm biến đổi dữ liệu cần thiết.
4. Xác minh số lượng, giá trị và truy vấn.
5. Chuyển alias và xử lý ghi phát sinh trong lúc chuyển đổi.

Giải thích vì sao không nên cố cập nhật kiểu của field cũ ngay trên index đang phục vụ tìm kiếm.

### Bài tập E — Nhận diện lỗi object và nested

Một document có danh sách biến thể `[{"color":"red","size":"L"},{"color":"blue","size":"S"}]`. Hãy giải thích vì sao mapping `object` có thể cho kết quả sai khi kết hợp `color=red` với `size=S`, và viết mapping `nested` để bảo toàn quan hệ trong từng phần tử.

### Câu hỏi ghi nhớ

1. Dynamic mapping có tự nhận biết `sku` là mã ID và `category` là keyword nghiệp vụ không?
2. Explicit mapping và `dynamic: "strict"` khác nhau ở điểm nào?
3. Khi `dynamic: false`, field mới có xuất hiện trong `_source` không? Có thể lọc field đó như indexed field chưa?
4. Khi đặt strict ở root, object con không khai báo `dynamic` riêng sẽ xử lý field mới ra sao?
5. Một trường đã mapping `keyword` có thể đổi trực tiếp sang `long` không? Phương án thay thế là gì?
6. Vì sao dynamic template vẫn có thể gây mapping explosion?
7. Chế độ strict có bắt buộc document phải chứa mọi field đã khai báo không?
8. Vì sao kiểm tra Bulk phải đọc lỗi theo từng item dù HTTP request ngoài thành công?
9. Thêm explicit field vào mapping có tự index những giá trị cũ trong `_source` không?
10. Khi nào nên dùng `flattened` hoặc runtime field thay cho nhiều field động?

**Ghi nhớ:** Dynamic mapping giúp bắt đầu nhanh nhưng kiểu được suy luận theo dữ liệu, khó bảo đảm hợp đồng schema. Explicit mapping đem lại quyền kiểm soát cách lưu, tìm kiếm và phân tích field. `dynamic: "strict"` cho phép phát hiện trường bất ngờ ngay lúc ghi, còn `dynamic: false` giữ dữ liệu nguồn nhưng không lập chỉ mục field mới. Hãy chọn chính sách theo nhu cầu truy vấn, tính ổn định dữ liệu và quy trình thay đổi mapping của hệ thống.
