# Cấu trúc pipeline, processor và thứ tự thực thi

Ingest pipeline là chuỗi bước xử lý document ngay trước khi Elasticsearch lập chỉ mục. Mỗi bước được thực hiện bởi một **processor**; processor sau nhận document đã được processor trước thay đổi. Vì vậy, cấu trúc pipeline và thứ tự processor quyết định dữ liệu cuối cùng được lưu như thế nào, cách xử lý lỗi và cả index đích của document.

Một pipeline có thể chuẩn hóa tên field, chuyển kiểu dữ liệu, phân tích chuỗi log, tạo timestamp, bổ sung thông tin tham chiếu, loại field tạm hoặc định tuyến document. Pipeline được lưu trong cluster state và chạy trên các node có role `ingest`. Khi tải ingest lớn, có thể tách các node ingest chuyên trách để giảm cạnh tranh tài nguyên với node data.

Bài học thuộc chương **Ingest pipeline** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục và tìm kiếm document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Giải thích vị trí của ingest pipeline trong luồng ghi dữ liệu.
2. Đọc và tạo định nghĩa pipeline với metadata và danh sách processor.
3. Chọn processor và sắp xếp chúng theo quan hệ phụ thuộc dữ liệu.
4. Dùng điều kiện `if`, tag và pipeline processor để tổ chức luồng xử lý.
5. Phân biệt `ignore_failure`, `on_failure`, `drop`, `fail` và `terminate`.
6. Kiểm tra pipeline bằng Simulate API trước khi index dữ liệu.
7. Kết hợp request pipeline, `index.default_pipeline` và `index.final_pipeline`.
8. Theo dõi lỗi, độ trễ và hiệu năng ingest trong môi trường thực tế.

> Các ví dụ REST API dùng cú pháp Elasticsearch 8.19/9.x. Một số tham số mới có thể khác giữa các phiên bản; hãy đối chiếu tài liệu đúng phiên bản cluster.

## 1. Ingest pipeline nằm ở đâu trong luồng ghi?

Pipeline xử lý document sau khi Elasticsearch nhận request ghi và trước khi document được lưu vào shard. Một luồng đơn giản:

```mermaid
flowchart TD
    A["Ứng dụng / Bulk API"] --> B["Chọn pipeline áp dụng"]
    B --> C["Ingest node"]
    C --> D["Processor 1"]
    D --> E["Processor 2"]
    E --> F["Processor tiếp theo"]
    F --> G["Index document đã biến đổi"]
    G --> H["Primary shard và replica"]
```

Pipeline phù hợp cho những biến đổi cần được thực hiện thống nhất ở phía Elasticsearch:

- Chuẩn hóa field name và định dạng dữ liệu.
- Parse log hoặc payload JSON thành cấu trúc document.
- Chuyển chuỗi số/ngày thành kiểu phù hợp với mapping.
- Bổ sung timestamp ingest, metadata hoặc dữ liệu enrich.
- Loại dữ liệu tạm, dữ liệu không cần index.
- Định tuyến document sang index/data stream phù hợp.

Pipeline không thay thế mapping. Processor có thể biến đổi source, nhưng mapping vẫn quyết định kiểu dữ liệu mà Elasticsearch index. Ví dụ, processor chuyển `order.total` từ chuỗi `"125.50"` sang số double; mapping nên khai báo field này là numeric để truy vấn range và aggregation đúng.

Pipeline cũng không thay thế mọi tầng ETL. Những bước cần gọi hệ thống bên ngoài tùy ý, xử lý giao dịch nhiều nguồn, hoặc logic nghiệp vụ dài hạn thường phù hợp hơn ở application/stream processing. Ingest pipeline được tối ưu cho biến đổi document trong lúc index.

### 1.1. Ai thực thi pipeline?

Node có role `ingest` mới thực thi ingest processors. Cluster phải có ít nhất một ingest node. Khi không khai báo `node.roles`, Elasticsearch mặc định gán role ingest; nếu tự khai báo danh sách role, cần giữ role này ở ít nhất một node để ingest pipeline hoạt động.

Với workload lớn, cân nhắc node ingest chuyên trách. Tuy nhiên, processor `enrich` có thể cần tra cứu dữ liệu từ index khác; Elastic khuyến nghị đặt role ingest cùng role data trong một số cấu hình để giảm chi phí remote search. Đo workload thực tế trước khi tách role.

## 2. Cấu trúc định nghĩa pipeline

Một pipeline cơ bản có dạng:

```json
{
  "description": "Normalize incoming order documents",
  "version": 1,
  "_meta": {
    "owner": "search-platform",
    "purpose": "normalize-order-events"
  },
  "processors": [
    {
      "set": {
        "field": "event.source",
        "value": "checkout"
      }
    },
    {
      "lowercase": {
        "field": "customer.email"
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "field": "ingest.error",
        "value": "Pipeline processing failed"
      }
    }
  ]
}
```

Các thành phần:

| Thành phần | Vai trò |
|---|---|
| `description` | Mô tả mục đích pipeline để người vận hành hiểu nhanh |
| `version` | Số phiên bản do hệ thống triển khai quản lý; Elasticsearch không tự xác thực ý nghĩa số này |
| `_meta` | Metadata tùy ý, ví dụ owner, ticket, source schema hoặc release |
| `processors` | Danh sách processor chạy tuần tự theo thứ tự khai báo |
| `on_failure` | Luồng xử lý lỗi cấp pipeline khi processor lỗi không có handler riêng |

`processors` là thành phần cốt lõi. Mỗi phần tử của mảng thường chứa đúng một processor cùng cấu hình của processor đó. Processor có thể nhận các tùy chọn chung như `if`, `tag`, `description`, `ignore_failure` và `on_failure`, ngoài các tham số riêng.

Tạo hoặc cập nhật pipeline bằng API:

```http
PUT _ingest/pipeline/orders-normalize-v1
{
  "description": "Normalize order events before indexing",
  "version": 1,
  "processors": [
    {
      "set": {
        "field": "event.source",
        "value": "checkout"
      }
    },
    {
      "lowercase": {
        "field": "customer.email",
        "ignore_missing": true
      }
    }
  ]
}
```

Nếu thành công, Elasticsearch trả về:

```json
{
  "acknowledged": true
}
```

Đọc pipeline đã lưu:

```http
GET _ingest/pipeline/orders-normalize-v1
```

Liệt kê pipeline:

```http
GET _ingest/pipeline
```

Xóa pipeline:

```http
DELETE _ingest/pipeline/orders-normalize-v1
```

Tên pipeline là định danh trong cluster. Đặt tên theo domain, dataset hoặc version để người vận hành nhận ra mục đích; tránh dùng một tên chung như `pipeline1` cho nhiều luồng dữ liệu.

## 3. Thứ tự processor quyết định kết quả

Elasticsearch chạy các processor trong mảng `processors` theo đúng thứ tự khai báo. Mỗi processor nhận document hiện tại, thay đổi document rồi chuyển kết quả cho processor tiếp theo.

Ví dụ, nếu nguồn gửi trường `customer.email` có chữ hoa, ta cần chuẩn hóa trước khi dùng nó làm khóa lookup:

```json
{
  "processors": [
    {
      "lowercase": {
        "field": "customer.email"
      }
    },
    {
      "set": {
        "field": "customer.email_normalized",
        "value": "{{{customer.email}}}"
      }
    }
  ]
}
```

Processor thứ hai nhìn thấy giá trị sau lowercase và copy email đã chuẩn hóa sang field riêng. Nếu đổi thứ tự, field normalized có thể nhận giá trị chưa chuẩn hóa.

Một số quan hệ phụ thuộc thường gặp:

| Bước trước | Bước sau | Lý do |
|---|---|---|
| `json`, `grok`, `dissect` | `rename`, `convert`, `date` | Cần parse dữ liệu thô thành field trước khi chuẩn hóa |
| `rename` | `lowercase`, `trim`, `convert` | Processor sau phải đọc tên field mới |
| `convert` | Logic phụ thuộc kiểu | Cần dữ liệu numeric/boolean đã chuẩn hóa |
| `date` | `date_index_name` hoặc định tuyến theo thời gian | Cần timestamp đã parse |
| `enrich` | `set`, `remove` hoặc mapping chuẩn hóa | Cần enrichment result trước khi chọn field cần giữ |
| `remove` | Processor cuối hoặc kết thúc | Không xóa field mà processor sau còn cần |

### 3.1. Thiết kế pipeline theo từng giai đoạn

Một thứ tự dễ bảo trì thường là:

1. **Ghi nhận metadata:** lưu thời điểm ingest, source hoặc schema version.
2. **Parse:** tách chuỗi thô thành field có cấu trúc.
3. **Chuẩn hóa:** rename, lowercase, trim, convert và chuẩn hóa format.
4. **Enrich:** bổ sung thông tin tham chiếu nếu cần.
5. **Kiểm tra/định tuyến:** xác định loại event, index hoặc data stream đích.
6. **Dọn dữ liệu:** xóa field tạm, payload không cần index.

Đây là gợi ý tổ chức, không phải thứ tự bắt buộc của Elasticsearch. Thứ tự đúng phụ thuộc dữ liệu đầu vào và phụ thuộc giữa các field.

### 3.2. Processor có điều kiện

Processor hỗ trợ tùy chọn `if` dùng biểu thức Painless để quyết định có chạy hay không. Biểu thức truy cập document qua biến `ctx`.

```http
PUT _ingest/pipeline/orders-conditional-v1
{
  "processors": [
    {
      "lowercase": {
        "if": "ctx.customer != null && ctx.customer.email != null",
        "field": "customer.email",
        "tag": "normalize-email"
      }
    },
    {
      "convert": {
        "if": "ctx.order != null && ctx.order.total != null",
        "field": "order.total",
        "type": "double",
        "tag": "convert-order-total"
      }
    }
  ]
}
```

Dùng điều kiện để xử lý field tùy chọn mà không bắt mọi document phải có cùng cấu trúc. Biểu thức `if` phải được kiểm tra với dữ liệu null, thiếu field và kiểu dữ liệu khác nhau. Đừng viết điều kiện quá phức tạp nếu có thể chia thành processor rõ ràng.

### 3.3. Tag và description

`tag` gắn nhãn cho processor; `description` ghi lý do của bước xử lý. Hai trường này đặc biệt hữu ích khi xem pipeline, đọc lỗi hoặc theo dõi processor trong node stats.

```json
{
  "set": {
    "tag": "set-ingest-source",
    "description": "Record which application sent the event",
    "field": "event.source",
    "value": "checkout"
  }
}
```

Dùng tag ổn định, dễ tìm kiếm như `parse-order-date`, `normalize-email` hoặc `remove-raw-payload`. Đừng nhầm tag processor với ID riêng của document hoặc ID của pipeline.

## 4. Nhóm processor thường dùng

Elasticsearch có nhiều processor tích hợp. Chọn processor nhỏ, rõ mục đích và ghép chúng thành chuỗi có thể kiểm thử.

| Nhóm | Processor | Công dụng |
|---|---|---|
| Gán và chỉnh sửa field | `set`, `append`, `rename`, `remove` | Gán, nối, đổi tên hoặc xóa field |
| Chuẩn hóa chuỗi | `lowercase`, `uppercase`, `trim`, `gsub` | Chuẩn hóa chữ và ký tự |
| Chuyển đổi kiểu | `convert`, `bytes` | Chuyển string sang number/boolean hoặc đơn vị byte |
| Parse cấu trúc | `json`, `csv`, `kv`, `split` | Phân tích chuỗi thành field/array |
| Parse log | `grok`, `dissect` | Tách message theo pattern hoặc delimiter |
| Xử lý ngày | `date`, `date_index_name` | Parse timestamp và chọn index theo thời gian |
| Bổ sung dữ liệu | `enrich`, `geoip`, `user_agent`, `inference` | Gắn dữ liệu tham chiếu hoặc phân tích |
| Luồng điều khiển | `pipeline`, `drop`, `fail`, `reroute`, `terminate` | Gọi pipeline con, loại document, báo lỗi, định tuyến hoặc dừng pipeline |
| Xử lý mảng/logic | `foreach`, `script`, `sort` | Xử lý từng phần tử, logic tùy chỉnh hoặc sắp xếp array |

### 4.1. Set, rename, remove và append

```http
PUT _ingest/pipeline/customer-fields-v1
{
  "processors": [
    {
      "set": {
        "field": "customer.source",
        "value": "web"
      }
    },
    {
      "rename": {
        "if": "ctx.customer != null && ctx.customer.fullName != null",
        "field": "customer.fullName",
        "target_field": "customer.full_name"
      }
    },
    {
      "append": {
        "field": "labels",
        "value": "normalized"
      }
    },
    {
      "remove": {
        "field": "debug_payload",
        "ignore_missing": true
      }
    }
  ]
}
```

`set` thay giá trị field theo cấu hình; mặc định có thể ghi đè giá trị hiện tại. Đặt `override: false` khi muốn giữ giá trị nguồn nếu đã có. `rename` chuyển field sang tên khác; field đích không nên xung đột với field đang tồn tại. `append` thêm giá trị vào field array (hoặc tạo array nếu cần). `remove` xóa field; dùng `ignore_missing` nếu field có thể không tồn tại.

### 4.2. Convert và chuẩn hóa chuỗi

```http
PUT _ingest/pipeline/normalize-product-v1
{
  "processors": [
    {
      "trim": {
        "field": "product.name",
        "ignore_missing": true
      }
    },
    {
      "lowercase": {
        "field": "product.sku",
        "ignore_missing": true
      }
    },
    {
      "convert": {
        "field": "product.price",
        "type": "double",
        "ignore_missing": true
      }
    }
  ]
}
```

`convert` hỗ trợ chuyển sang các kiểu được processor quy định. Chuyển đổi thất bại khi giá trị không thể biểu diễn ở kiểu đích. Dữ liệu cần được xác thực và xử lý lỗi rõ ràng; `ignore_missing` chỉ giải quyết field vắng mặt, không có nghĩa là mọi giá trị sai đều được bỏ qua.

### 4.3. Grok, dissect và json

- `grok` dùng pattern để trích field từ chuỗi có cấu trúc tương đối linh hoạt, ví dụ log web server.
- `dissect` tách chuỗi theo delimiter và vị trí field, thường nhẹ hơn grok khi format cố định.
- `json` parse một field string chứa JSON thành object/array có cấu trúc.

Chọn `dissect` khi định dạng đầu vào ổn định; chọn `grok` khi log có nhiều biến thể nhưng có pattern rõ; dùng `json` khi payload đã là JSON nhưng bị gửi dưới dạng chuỗi.

### 4.4. Date processor

`date` parse một hoặc nhiều format đầu vào rồi ghi kết quả vào field đích, thường là `@timestamp`.

```http
PUT _ingest/pipeline/parse-event-date-v1
{
  "processors": [
    {
      "date": {
        "field": "event.time",
        "target_field": "@timestamp",
        "formats": ["ISO8601"],
        "timezone": "UTC"
      }
    }
  ]
}
```

Field đầu vào phải khớp một trong các format đã khai báo. Nếu nguồn gửi Unix epoch milliseconds, hãy khai báo format phù hợp như `UNIX_MS`; không giả định mọi số timestamp đều tính bằng milliseconds. Kiểm tra timezone và format trên dữ liệu thực trước khi index.

### 4.5. Enrich và các processor chuyên biệt

`enrich` tra cứu dữ liệu từ enrich policy đã được chuẩn bị trước, sau đó thêm các field tham chiếu vào document. Ví dụ gắn tên cửa hàng hoặc nhóm sản phẩm từ một mã khóa. Enrich phù hợp với reference data thay đổi không thường xuyên; không nên dùng để lấy dữ liệu giao dịch thời gian thực.

`geoip` bổ sung thông tin địa lý từ địa chỉ IP. `user_agent` phân tích chuỗi User-Agent. `inference` gọi mô hình machine learning đã cấu hình để phân loại hoặc gắn nhãn. Những processor này có yêu cầu triển khai và chi phí riêng; cần benchmark trước khi đưa vào luồng ingest có throughput cao.

## 5. Ví dụ end-to-end: chuẩn hóa order event

Giả sử ứng dụng gửi document:

```json
{
  "order": {
    "id": "ORD-1001",
    "total": "125.50",
    "created_at": "2026-11-29T08:30:00Z"
  },
  "customer": {
    "name": "  Nguyen Van An  ",
    "email": "AN@example.com"
  },
  "raw_payload": "temporary source payload"
}
```

Mục tiêu pipeline:

- Ghi thời điểm Elasticsearch nhận document vào `event.ingested`.
- Chuẩn hóa tên khách hàng và email.
- Chuyển tổng tiền thành double.
- Parse ngày tạo đơn thành `@timestamp`.
- Ghi thông tin lỗi riêng nếu convert hoặc date không thành công.
- Giữ pipeline tiếp tục chạy sau lỗi đã được xử lý ở cấp processor.

Tạo pipeline:

```http
PUT _ingest/pipeline/orders-normalize-v1
{
  "description": "Normalize order events before indexing",
  "version": 1,
  "processors": [
    {
      "set": {
        "tag": "capture-ingest-time",
        "field": "event.ingested",
        "value": "{{{_ingest.timestamp}}}",
        "override": false
      }
    },
    {
      "trim": {
        "tag": "trim-customer-name",
        "if": "ctx.customer != null && ctx.customer.name != null",
        "field": "customer.name"
      }
    },
    {
      "lowercase": {
        "tag": "normalize-customer-email",
        "if": "ctx.customer != null && ctx.customer.email != null",
        "field": "customer.email"
      }
    },
    {
      "convert": {
        "tag": "convert-order-total",
        "if": "ctx.order != null && ctx.order.total != null",
        "field": "order.total",
        "type": "double",
        "on_failure": [
          {
            "set": {
              "field": "ingest.error.stage",
              "value": "convert-order-total"
            }
          },
          {
            "set": {
              "field": "ingest.error.message",
              "value": "{{{_ingest.on_failure_message}}}"
            }
          }
        ]
      }
    },
    {
      "date": {
        "tag": "parse-order-created-at",
        "if": "ctx.order != null && ctx.order.created_at != null",
        "field": "order.created_at",
        "target_field": "@timestamp",
        "formats": ["ISO8601"],
        "timezone": "UTC",
        "on_failure": [
          {
            "set": {
              "field": "ingest.error.stage",
              "value": "parse-order-created-at"
            }
          },
          {
            "set": {
              "field": "ingest.error.message",
              "value": "{{{_ingest.on_failure_message}}}"
            }
          }
        ]
      }
    },
    {
      "remove": {
        "tag": "remove-raw-payload",
        "field": "raw_payload",
        "ignore_missing": true
      }
    }
  ]
}
```

Processor `trim` được đặt trước `lowercase` và các bước sau để các giá trị chuẩn hóa được dùng nhất quán. `convert` và `date` có handler riêng: khi parse thất bại, pipeline ghi lại stage và message, sau đó tiếp tục processor còn lại. Document lỗi vẫn có thể được index; ứng dụng cần quyết định dựa trên field `ingest.error` có chấp nhận document đó hay phải chuyển sang luồng quarantine.

Hai handler cùng ghi vào `ingest.error.stage` và `ingest.error.message`; nếu một document có thể lỗi ở cả hai bước, handler chạy sau sẽ ghi đè thông tin trước. Với pipeline production cần lưu nhiều lỗi, hãy ghi mỗi lỗi vào field riêng theo stage hoặc dùng cấu trúc array phù hợp.

Với document mẫu hợp lệ, source sau xử lý có dạng khái quát:

```json
{
  "order": {
    "id": "ORD-1001",
    "total": 125.5,
    "created_at": "2026-11-29T08:30:00Z"
  },
  "customer": {
    "name": "Nguyen Van An",
    "email": "an@example.com"
  },
  "event": {
    "ingested": "2026-11-29T..."
  },
  "@timestamp": "2026-11-29T08:30:00Z"
}
```

Timestamp thực tế của `event.ingested` do Elasticsearch tạo tại thời điểm request được nhận. `@timestamp` là thời điểm event xảy ra theo dữ liệu nguồn. Hai thời điểm có mục đích khác nhau; không ghi đè event time bằng ingest time nếu nghiệp vụ cần đo độ trễ xử lý.

## 6. Kiểm tra pipeline bằng Simulate API

Không nên đợi tới lúc ghi dữ liệu production mới phát hiện processor sai field hoặc sai thứ tự. Simulate API chạy pipeline trên document mẫu và trả về kết quả đã biến đổi mà không index dữ liệu.

Chạy pipeline đã lưu với `verbose=true`:

```http
POST _ingest/pipeline/orders-normalize-v1/_simulate?verbose=true
{
  "docs": [
    {
      "_index": "orders-lab",
      "_id": "1001",
      "_source": {
        "order": {
          "id": "ORD-1001",
          "total": "125.50",
          "created_at": "2026-11-29T08:30:00Z"
        },
        "customer": {
          "name": "  Nguyen Van An  ",
          "email": "AN@example.com"
        },
        "raw_payload": "temporary source payload"
      }
    }
  ]
}
```

`verbose=true` yêu cầu response có output của từng processor. Điều này giúp xác định processor nào tạo field, processor nào thay đổi giá trị và bước nào phát sinh lỗi. Nếu không cần output trung gian, bỏ `verbose=true` để response gọn hơn.

Có thể mô phỏng một pipeline inline mà chưa lưu vào cluster:

```http
POST _ingest/pipeline/_simulate
{
  "pipeline": {
    "description": "Temporary normalization test",
    "processors": [
      {
        "trim": {
          "field": "customer.name"
        }
      }
    ]
  },
  "docs": [
    {
      "_source": {
        "customer": {
          "name": "  Nguyen Van An  "
        }
      }
    }
  ]
}
```

### 6.1. Kiểm thử cả dữ liệu hợp lệ và lỗi

Một bộ test pipeline nên có nhiều tình huống:

| Input | Điều cần xác nhận |
|---|---|
| Document đầy đủ, đúng kiểu | Các field được chuẩn hóa đúng |
| Thiếu field tùy chọn | Processor có điều kiện hoặc `ignore_missing` xử lý đúng |
| Chuỗi số không hợp lệ | `convert` đi vào handler hoặc làm request thất bại theo thiết kế |
| Ngày sai format | `date` đi vào handler hoặc reject document |
| Field có `null` | Điều kiện `if` không gây lỗi truy cập |
| Array/object có cấu trúc khác dự kiến | `foreach`, `json`, `grok` hoặc script có hành vi được kiểm soát |

Không chỉ test output cuối. Hãy kiểm tra output trung gian bằng verbose để xác minh thứ tự và phát hiện field bị ghi đè ngoài ý muốn.

### 6.2. Simulate không thay thế integration test

Simulate API không ghi document vào index. Nó rất phù hợp để kiểm tra logic processor, nhưng không chứng minh mapping đích chấp nhận toàn bộ output, ingest privilege đã đúng, hay index template/default/final pipeline được cấu hình chính xác.

Sau simulate, hãy thử index một document vào index lab với mapping giống production. Đọc lại document để kiểm tra kiểu dữ liệu và source cuối cùng.

## 7. Xử lý lỗi: ignore_failure và on_failure

Mặc định, nếu processor gặp lỗi, pipeline dừng tại bước đó và request index document thất bại. Elasticsearch có ba cách xử lý phổ biến:

- Bỏ qua lỗi của processor cụ thể bằng `ignore_failure`.
- Chạy handler tại processor bằng `on_failure`.
- Khai báo handler cấp pipeline để bắt lỗi từ processor không có handler riêng.

### 7.1. ignore_failure

`ignore_failure: true` bỏ qua lỗi processor đó và tiếp tục các processor còn lại. Cách này phù hợp khi bước xử lý mang tính tùy chọn và bỏ qua lỗi không làm document mất ý nghĩa.

```http
PUT _ingest/pipeline/orders-tolerant-v1
{
  "processors": [
    {
      "convert": {
        "field": "order.optional_score",
        "type": "double",
        "ignore_missing": true,
        "ignore_failure": true
      }
    },
    {
      "set": {
        "field": "ingest.processed",
        "value": true
      }
    }
  ]
}
```

`ignore_missing` và `ignore_failure` có mục đích khác nhau. `ignore_missing` xử lý trường hợp field không tồn tại hoặc null theo hỗ trợ của processor; `ignore_failure` xử lý exception khi processor thực thi. Bỏ qua lỗi không tự động ghi lại lý do thất bại, nên chỉ dùng khi mất bước đó vẫn an toàn.

### 7.2. Processor-level on_failure

Khai báo `on_failure` ngay trong processor để xử lý lỗi tại đúng bước:

```json
{
  "convert": {
    "field": "order.total",
    "type": "double",
    "on_failure": [
      {
        "set": {
          "field": "ingest.error.stage",
          "value": "convert-order-total"
        }
      },
      {
        "set": {
          "field": "ingest.error.message",
          "value": "{{{_ingest.on_failure_message}}}"
        }
      }
    ]
  }
}
```

Các processor trong `on_failure` chạy tuần tự. Sau khi handler hoàn tất, Elasticsearch tiếp tục các processor còn lại của pipeline, kể cả khi danh sách `on_failure` rỗng. Đây là điểm khác biệt quan trọng so với pipeline-level handler.

Trong failure handler có thể đọc metadata:

- `_ingest.on_failure_message`: thông báo lỗi.
- `_ingest.on_failure_processor_type`: loại processor gây lỗi.
- `_ingest.on_failure_processor_tag`: tag của processor gây lỗi.
- `_ingest.on_failure_pipeline`: pipeline đang xử lý khi lỗi xảy ra.

Các giá trị này chỉ có sẵn bên trong `on_failure`. Có thể dùng Mustache template để ghi chúng vào field audit:

```json
{
  "set": {
    "field": "ingest.error.details",
    "value": "Processor {{{_ingest.on_failure_processor_type}}} ({{{_ingest.on_failure_processor_tag}}}) failed: {{{_ingest.on_failure_message}}}"
  }
}
```

### 7.3. Pipeline-level on_failure

Nếu processor lỗi không khai báo `on_failure`, Elasticsearch dùng `on_failure` cấp pipeline làm fallback. Handler cấp pipeline chạy tuần tự, sau đó pipeline không chạy tiếp các processor còn lại trong danh sách chính.

```http
PUT _ingest/pipeline/orders-strict-v1
{
  "processors": [
    {
      "convert": {
        "field": "order.total",
        "type": "double",
        "tag": "convert-total"
      }
    },
    {
      "date": {
        "field": "order.created_at",
        "target_field": "@timestamp",
        "formats": ["ISO8601"],
        "tag": "parse-created-at"
      }
    },
    {
      "set": {
        "field": "ingest.status",
        "value": "processed"
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "field": "ingest.status",
        "value": "failed"
      }
    },
    {
      "set": {
        "field": "ingest.error.message",
        "value": "{{{_ingest.on_failure_message}}}"
      }
    },
    {
      "set": {
        "field": "ingest.error.processor",
        "value": "{{{_ingest.on_failure_processor_type}}}"
      }
    }
  ]
}
```

Nếu `convert` hoặc `date` lỗi, pipeline-level handler ghi trạng thái lỗi. Processor `set` cuối cùng trong danh sách chính không chạy, vì luồng chính đã dừng tại processor lỗi. Nếu cần tiếp tục xử lý sau một lỗi có thể phục hồi, đặt `on_failure` ở processor đó hoặc dùng `ignore_failure` với chủ đích.

Nếu các processor trong handler hoàn tất, document vẫn có thể được index với `ingest.status: failed`; handler chỉ đánh dấu lỗi và không tự động reject document. Nếu nghiệp vụ yêu cầu từ chối document, để exception truyền ra hoặc chủ động phát sinh lỗi trong handler bằng processor `fail`.

### 7.4. Phân biệt drop, fail và terminate

| Processor | Hành vi |
|---|---|
| `drop` | Loại document khỏi ingest mà không tạo lỗi |
| `fail` | Ném exception với message; thao tác index document thất bại nếu không được handler xử lý |
| `terminate` | Dừng các processor còn lại của pipeline hiện tại; document vẫn đi tiếp tới bước index nếu không có lỗi khác |

Ví dụ chỉ giữ event của môi trường production:

```json
{
  "drop": {
    "if": "ctx.environment == 'test'"
  }
}
```

Ví dụ reject document thiếu mã đơn:

```json
{
  "fail": {
    "if": "ctx.order == null || ctx.order.id == null",
    "message": "Required order.id is missing"
  }
}
```

Ví dụ dừng pipeline hiện tại khi document đã có cờ bỏ qua:

```json
{
  "terminate": {
    "if": "ctx.skip_enrichment == true",
    "tag": "skip-remaining-processors"
  }
}
```

`terminate` chỉ kết thúc pipeline hiện tại. Nếu pipeline hiện tại được gọi từ pipeline khác bằng processor `pipeline`, pipeline gọi bên ngoài vẫn có thể tiếp tục các processor của nó. `drop` là lựa chọn khi không muốn index document; `terminate` chỉ bỏ qua các bước còn lại và vẫn cho document tiếp tục theo luồng ghi.

## 8. Gọi pipeline con và tổ chức pipeline theo module

Khi nhiều dataset cần dùng chung bước chuẩn hóa, tách pipeline thành các phần nhỏ rồi gọi bằng processor `pipeline`.

Ví dụ pipeline con chuẩn hóa thông tin khách hàng:

```http
PUT _ingest/pipeline/customer-common-v1
{
  "description": "Common customer normalization",
  "processors": [
    {
      "trim": {
        "if": "ctx.customer != null && ctx.customer.name != null",
        "field": "customer.name"
      }
    },
    {
      "lowercase": {
        "if": "ctx.customer != null && ctx.customer.email != null",
        "field": "customer.email"
      }
    }
  ]
}
```

Pipeline cha gọi pipeline con trước khi tiếp tục:

```http
PUT _ingest/pipeline/orders-composed-v1
{
  "description": "Order pipeline composed from reusable pipelines",
  "processors": [
    {
      "pipeline": {
        "name": "customer-common-v1"
      }
    },
    {
      "set": {
        "field": "event.dataset",
        "value": "orders"
      }
    }
  ]
}
```

Processor `pipeline` chạy pipeline con ngay tại vị trí được khai báo. Khi pipeline con kết thúc thành công, pipeline cha tiếp tục processor tiếp theo. Có thể đặt `if` trên processor `pipeline` để chỉ gọi pipeline con khi document thỏa điều kiện; `ignore_missing_pipeline` có thể cho phép bỏ qua pipeline con chưa tồn tại trong một số trường hợp triển khai có chủ đích.

Tổ chức pipeline theo module giúp tái sử dụng logic, nhưng đừng chia quá nhỏ khiến khó lần theo thứ tự và failure path. Dùng tên pipeline rõ nghĩa và tag cho processor ở cả pipeline cha lẫn pipeline con.

## 9. Định tuyến và chọn index đích

Một số pipeline cần đưa document đến index hoặc data stream khác dựa trên nội dung. Có thể dùng `reroute` processor hoặc metadata `_index` trong các tình huống phù hợp.

Ví dụ định tuyến event theo dataset:

```http
PUT _ingest/pipeline/route-events-v1
{
  "processors": [
    {
      "reroute": {
        "if": "ctx.event != null && ctx.event.dataset == 'security'",
        "destination": "events-security"
      }
    }
  ]
}
```

`reroute` có thể định tuyến tới một index/data stream đích tường minh bằng `destination`, hoặc dùng `dataset`/`namespace` để định tuyến theo quy ước tên data stream. Khi processor này chạy, pipeline hiện tại dừng ngay: các processor còn lại và final pipeline của đích hiện tại bị bỏ qua. Nếu pipeline hiện tại được gọi từ processor `pipeline`, pipeline gọi bên ngoài cũng dừng. Document được xử lý theo pipeline của đích mới; chỉ một reroute được thực thi cho mỗi document trong một luồng. Vì vậy, cấu hình index template và pipeline cho đích mới, rồi kiểm thử cả đích cuối bằng Simulate API.

Một cách khác là dùng `set` để thay đổi metadata `_index` trong pipeline. Cần đặc biệt thận trọng vì thay đổi index đích có thể làm document đi vào mapping hoặc lifecycle policy khác. `index.final_pipeline` không được phép thay đổi `_index`; nếu cố thay đổi, request index sẽ thất bại.

Không dùng định tuyến để vượt qua tenant isolation hoặc authorization. Giá trị index đích phải được xác định từ logic server-side đáng tin cậy.

## 10. Thứ tự áp dụng request, default và final pipeline

Elasticsearch có ba cách chính để chọn pipeline cho một thao tác index:

1. **Request pipeline:** được chỉ định trên request hoặc action metadata của Bulk API.
2. **Default pipeline:** cấu hình bằng `index.default_pipeline`, chạy khi request không chỉ định pipeline riêng.
3. **Final pipeline:** cấu hình bằng `index.final_pipeline`, chạy sau request/default pipeline nếu luồng không bị kết thúc bởi processor `reroute`.

Với `index.default_pipeline`, thứ tự ưu tiên chọn pipeline request là:

1. `pipeline` trong metadata của từng action Bulk.
2. Query parameter `pipeline` của request index/bulk.
3. `index.default_pipeline` của index.

`_none` ở request có thể vô hiệu hóa default pipeline cho thao tác đó. Nếu index có final pipeline, final pipeline vẫn chạy sau request/default pipeline. Ngoại lệ cần nhớ: khi processor `reroute` thực thi, nó dừng pipeline hiện tại và bỏ qua final pipeline của đích ban đầu; document tiếp tục qua pipeline gắn với đích mới.

### 10.1. Cấu hình default và final pipeline

Tạo final pipeline trước:

```http
PUT _ingest/pipeline/orders-final-audit-v1
{
  "description": "Apply common audit fields to every order",
  "processors": [
    {
      "set": {
        "field": "ingest.finalized",
        "value": true
      }
    }
  ]
}
```

Sau đó cấu hình settings cho index lab:

```http
PUT /orders_lab
{
  "settings": {
    "index.default_pipeline": "orders-normalize-v1",
    "index.final_pipeline": "orders-final-audit-v1"
  },
  "mappings": {
    "properties": {
      "order": {
        "properties": {
          "id": {"type": "keyword"},
          "total": {"type": "double"},
          "created_at": {"type": "date"}
        }
      },
      "customer": {
        "properties": {
          "name": {"type": "text"},
          "email": {"type": "keyword"}
        }
      },
      "event": {
        "properties": {
          "ingested": {"type": "date"}
        }
      },
      "@timestamp": {"type": "date"},
      "ingest": {
        "properties": {
          "finalized": {"type": "boolean"},
          "error": {"type": "object"}
        }
      }
    }
  }
}
```

Ở ví dụ này, request không chỉ định pipeline nên Elasticsearch chạy `orders-normalize-v1`, sau đó chạy `orders-final-audit-v1`. Field `ingest.finalized` được thêm ở bước cuối.

### 10.2. Chỉ định pipeline ở request và Bulk API

Gọi pipeline trực tiếp:

```http
POST /orders_lab/_doc/1001?pipeline=orders-normalize-v1
{
  "order": {
    "id": "ORD-1001",
    "total": "125.50",
    "created_at": "2026-11-29T08:30:00Z"
  },
  "customer": {
    "name": "  Nguyen Van An  ",
    "email": "AN@example.com"
  }
}
```

Bulk action cũng có thể chỉ định pipeline riêng:

```http
POST /_bulk
{"index":{"_index":"orders_lab","_id":"1002","pipeline":"orders-normalize-v1"}}
{"order":{"id":"ORD-1002","total":"99.90","created_at":"2026-11-29T09:00:00Z"},"customer":{"name":"Tran Thi B","email":"B@example.com"}}
```

Bulk body là NDJSON; mỗi action/source phải nằm trên dòng riêng và request phải kết thúc bằng newline. Không pretty-print từng object thành nhiều dòng trong payload NDJSON.

Nếu muốn bỏ qua default pipeline cho một request:

```http
POST /orders_lab/_doc/1003?pipeline=_none
{
  "order": {
    "id": "ORD-1003",
    "total": "10.00",
    "created_at": "2026-11-29T10:00:00Z"
  }
}
```

Trong trường hợp index có `index.final_pipeline`, final pipeline vẫn được áp dụng. Đây là cách phân biệt default pipeline có thể được override với final pipeline luôn chạy theo cấu hình index.

### 10.3. Áp dụng pipeline qua index template và data stream

Với index được tạo tự động hoặc data stream, khai báo `index.default_pipeline` và `index.final_pipeline` trong index template hoặc component template. Nhờ vậy, backing index mới nhận cùng cấu hình khi rollover.

Không gắn pipeline chỉ vào một backing index cụ thể nếu mục tiêu là áp dụng cho toàn bộ data stream trong tương lai. Kiểm tra template nào có precedence cao nhất và settings cuối cùng của index được tạo.

## 11. Truy cập source, metadata và ingest metadata

Processor làm việc với ba nhóm dữ liệu khác nhau:

- **Source fields:** dữ liệu document mà ứng dụng gửi lên, ví dụ `customer.email` hoặc `order.total`.
- **Document metadata:** các giá trị như `_index`, `_id`, `_routing` và dynamic templates.
- **Ingest metadata:** thông tin nội bộ của quá trình ingest, truy cập qua namespace `_ingest`.

### 11.1. Đọc và ghi source fields

Có thể tham chiếu field bằng đường dẫn thông thường:

```json
{
  "set": {
    "field": "customer.normalized_email",
    "value": "{{{customer.email}}}"
  }
}
```

Có thể dùng tiền tố `_source.` trong một số field path để phân biệt source field với metadata. Không nhầm source field có tên bắt đầu bằng `_ingest` với ingest metadata; nếu source thực tế chứa key này, dùng đường dẫn `_source._ingest` để truy cập.

### 11.2. Sử dụng ingest timestamp

Pipeline có ingest metadata `_ingest.timestamp` mặc định, là thời điểm Elasticsearch nhận request index. Có thể copy timestamp này vào source để truy vấn và đo độ trễ:

```http
PUT _ingest/pipeline/add-event-ingested-v1
{
  "processors": [
    {
      "set": {
        "field": "event.ingested",
        "value": "{{{_ingest.timestamp}}}",
        "override": false
      }
    }
  ]
}
```

Ingest metadata không được index mặc định. Chỉ khi processor ghi giá trị vào source field như `event.ingested` thì field đó mới được lưu cùng document và có thể query/aggregate theo mapping tương ứng.

### 11.3. Tham chiếu document metadata

Processor có thể đọc/ghi metadata field như `_index` và `_routing`. Ví dụ, có thể gắn routing từ field đã được chuẩn hóa:

```json
{
  "set": {
    "field": "_routing",
    "value": "{{{customer.id}}}"
  }
}
```

Routing ảnh hưởng shard đích và cách truy vấn document. Chỉ thay đổi routing khi ứng dụng đã thiết kế query, update và delete nhất quán với giá trị đó. Không dùng routing như một cơ chế phân quyền.

## 12. Tích hợp ứng dụng Java và Spring

Ứng dụng có thể gọi Ingest API để quản lý pipeline, sau đó gửi document qua Index API hoặc Bulk API với pipeline đã cấu hình. Ví dụ dưới đây dùng Spring WebClient để giữ request REST dễ quan sát; trong ứng dụng production, có thể dùng Elasticsearch Java API Client phù hợp với phiên bản server.

Ví dụ dùng Java text blocks, yêu cầu Java 15 trở lên; các dự án Spring Boot hiện đại thường chạy Java 17 trở lên.

### 12.1. Tạo pipeline từ Java

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

String pipelineJson = """
{
  "description": "Normalize customer email before indexing",
  "processors": [
    {
      "lowercase": {
        "if": "ctx.customer != null && ctx.customer.email != null",
        "field": "customer.email"
      }
    },
    {
      "set": {
        "field": "event.ingested",
        "value": "{{{_ingest.timestamp}}}",
        "override": false
      }
    }
  ]
}
""";

WebClient elasticsearch = WebClient.builder()
    .baseUrl("http://localhost:9200")
    .build();

Mono<String> createPipeline = elasticsearch.put()
    .uri("/_ingest/pipeline/customer-normalize-v1")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(pipelineJson)
    .retrieve()
    .bodyToMono(String.class);
```

Đây là ví dụ minh họa request. Trong ứng dụng thật, cấu hình TLS, credentials, timeout, retry và connection pool qua cấu hình tập trung; không hard-code thông tin xác thực hoặc URL production trong source.

`Mono` là publisher lazy: request chỉ được thực thi khi publisher được subscribe hoặc được compose vào reactive chain của controller/service. Trong ứng dụng WebFlux, nên trả publisher cho tầng gọi thay vì tự subscribe và làm mất khả năng compose/backpressure.

### 12.2. Index document qua pipeline

```java
String orderJson = """
{
  "order": {
    "id": "ORD-2001",
    "total": "75.00"
  },
  "customer": {
    "email": "BUYER@example.com"
  }
}
""";

Mono<String> indexOrder = elasticsearch.post()
    .uri("/orders_lab/_doc/ORD-2001?pipeline=customer-normalize-v1")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(orderJson)
    .retrieve()
    .bodyToMono(String.class);
```

Nếu đã cấu hình `index.default_pipeline`, ứng dụng có thể gửi request index bình thường mà không cần lặp pipeline ID trong mọi request. Với Bulk API, cần tạo NDJSON đúng định dạng và bảo đảm mỗi action có pipeline phù hợp nếu dùng pipeline theo từng action.

### 12.3. Vai trò của Spring Data Elasticsearch

Spring Data Elasticsearch tập trung vào repository, entity mapping và thao tác dữ liệu. Ingest pipeline vẫn là cấu hình phía Elasticsearch. Có thể quản lý pipeline bằng Elasticsearch Java API Client hoặc REST client được cấu hình trong ứng dụng, rồi sử dụng repository/index operations để ghi dữ liệu vào index có default/final pipeline.

Đừng giả định annotation entity sẽ tự tạo toàn bộ ingest pipeline. Hãy quản lý định nghĩa pipeline như một artifact triển khai có version, kiểm thử bằng simulate và đồng bộ cùng mapping/index template.





## 13. Hiệu năng và vận hành

Mỗi processor bổ sung công việc cho luồng ingest. Nếu pipeline có nhiều bước parse, script hoặc enrich, CPU và latency tăng có thể tạo backlog ở write/ingest thread pool.

### 13.1. Các processor cần benchmark kỹ

- `grok` với pattern phức tạp có thể tốn CPU; chỉ parse các field cần thiết và kiểm tra pattern trên dữ liệu thực.
- `script` linh hoạt nhưng nên dùng khi built-in processors không đáp ứng được yêu cầu. Giữ script ngắn, tránh vòng lặp lớn và logic không cần thiết.
- `foreach` có chi phí tăng theo số phần tử trong array/object; giới hạn kích thước dữ liệu đầu vào.
- `enrich` có thể cần lookup dữ liệu tham chiếu; phù hợp hơn với dữ liệu ít thay đổi và cần benchmark theo tải thực.
- `inference` hoặc processor dựa trên model có chi phí riêng; đo throughput, latency và tài nguyên trước khi đưa vào pipeline đồng bộ.

Ưu tiên processor tích hợp như `set`, `rename`, `convert`, `date`, `lowercase` hoặc `remove` khi chúng đáp ứng yêu cầu. Chỉ thêm bước parse/enrich phức tạp khi có giá trị nghiệp vụ rõ.

### 13.2. Theo dõi ingest node và processor statistics

Xem thống kê ingest trên các node:

```http
GET _nodes/stats/ingest
```

Kết quả bao gồm số lần chạy, số lần thất bại và thời gian xử lý của pipeline/processor trên từng node. Dùng để phát hiện processor có failure rate cao hoặc thời gian thực thi bất thường.

Liệt kê các processor có sẵn trên cluster:

```http
GET _nodes/ingest?filter_path=nodes.*.ingest.processors
```

Nếu sử dụng processor từ plugin, plugin tương ứng phải được cài trên mọi node có thể thực thi pipeline. Thiếu plugin có thể khiến pipeline không được tạo hoặc không chạy được trên node cần xử lý.

### 13.3. Khi nào cần ingest node chuyên trách?

Nếu ingest chiếm nhiều CPU hoặc cạnh tranh tài nguyên với search/index workload, cân nhắc node có role riêng:

```yaml
node.roles: [ ingest ]
```

Chỉ dùng cấu hình này khi cluster có đủ các role bắt buộc ở những node khác. Nếu tự khai báo `node.roles`, Elasticsearch chỉ gán đúng các role trong danh sách; bỏ quên role ingest ở mọi node sẽ khiến pipeline không có nơi thực thi.

### 13.4. Pipeline definitions và cluster state

Pipeline được lưu trong cluster state và được phân phối trong cluster. Không tạo hàng nghìn pipeline có nội dung gần giống nhau nếu có thể dùng một pipeline chung với `if` hoặc pipeline processor để phân nhánh. Cập nhật pipeline cần được quản lý như thay đổi cấu hình cluster; triển khai đồng bộ với ứng dụng, mapping và index templates.

## 14. Phiên bản, bảo mật và triển khai

### 14.1. Quản lý version và cập nhật có điều kiện

Có thể gắn `version` và `_meta` vào định nghĩa pipeline để hệ thống triển khai theo dõi release, owner và schema tương ứng. Elasticsearch không tự hiểu ý nghĩa của số version trong nội dung pipeline; đây là metadata cho quy trình quản trị.

Khi cập nhật, API hỗ trợ `if_version` để chỉ thay pipeline nếu version hiện tại khớp giá trị mong đợi. Cách này giúp tránh ghi đè thay đổi của một hệ thống triển khai khác. Đọc lại pipeline sau update và ghi nhận version mới trong artifact/configuration management.

### 14.2. Quyền truy cập

Khi security được bật:

- Tạo/cập nhật/xóa pipeline cần cluster privilege `manage_pipeline`.
- Simulate pipeline cần quyền đọc pipeline phù hợp.
- Index document vẫn cần index privilege tương ứng với thao tác ghi.
- Không cấp quyền quản lý pipeline cho ứng dụng chỉ có nhiệm vụ ghi document nếu không cần.

Tách quyền deploy pipeline khỏi quyền ingest runtime giúp giảm nguy cơ một ứng dụng ghi dữ liệu tự thay đổi logic xử lý của toàn cluster.

### 14.3. Quy trình triển khai an toàn

Một quy trình triển khai có thể thực hiện theo thứ tự:

1. Quản lý pipeline definition trong source control.
2. Kiểm tra JSON, tên field, processor và thứ tự.
3. Chạy Simulate API với bộ document mẫu gồm dữ liệu đúng, thiếu field và sai format.
4. Kiểm tra output cuối và output trung gian.
5. Tạo hoặc cập nhật pipeline trên môi trường thử nghiệm.
6. Index vào index lab có mapping giống production.
7. Đo latency và failure rate bằng dữ liệu đại diện.
8. Cập nhật index template/default/final pipeline khi cần.
9. Theo dõi Bulk response, node ingest stats và lỗi sau rollout.
10. Có kế hoạch rollback pipeline version trước nếu output sai.

Khi thay đổi logic field, hãy kiểm tra tác động lên mapping, query, dashboard và downstream consumers. Pipeline có thể làm document mới khác schema so với document cũ trong cùng index.



## 15. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| Pipeline không chạy | Request không chỉ định pipeline và index không có default pipeline | Kiểm tra query parameter, Bulk metadata và index settings |
| Pipeline mặc định bị bỏ qua | Request chỉ định pipeline khác hoặc `_none` | Kiểm tra thứ tự ưu tiên pipeline |
| Index request báo pipeline không tồn tại | Default/final/request pipeline tham chiếu sai ID hoặc pipeline chưa deploy | Dùng `GET _ingest/pipeline` và kiểm tra thứ tự rollout |
| Processor báo field không tồn tại | Processor chạy trước bước parse/rename hoặc field tùy chọn bị thiếu | Sắp xếp lại processor, dùng `if` hoặc `ignore_missing` phù hợp |
| Convert thất bại | Giá trị nguồn không thể chuyển sang kiểu đích | Xác thực dữ liệu, dùng processor-level `on_failure` hoặc reject |
| Date processor thất bại | Format/timezone không khớp dữ liệu nguồn | Kiểm tra format thực tế và khai báo format đúng |
| Field bị ghi đè | `set` mặc định override giá trị cũ hoặc pipeline chạy nhiều lần | Cân nhắc `override: false`, thiết kế idempotent |
| Document bị loại không có lỗi | Có processor `drop` với điều kiện match | Kiểm tra điều kiện và tag của processor |
| Các processor sau không chạy | Lỗi không được xử lý hoặc `terminate` đã chạy | Kiểm tra `on_failure`, `ignore_failure`, `terminate` và verbose simulate |
| Pipeline chậm | Grok/script/foreach/enrich nặng hoặc dữ liệu quá lớn | Profile workload, giảm bước và kiểm tra node stats |
| Simulate thành công nhưng index thất bại | Mapping conflict, privilege hoặc index template không đúng | Thử index vào lab với mapping/setting giống đích |
| Bulk response có một số item lỗi | Pipeline có thể lỗi riêng trên từng document | Đọc `errors` và từng phần tử `items`, không chỉ nhìn HTTP status |

### 15.1. Phân biệt ingest failure và indexing failure

Ingest pipeline chạy trước khi document được index. `on_failure` trong pipeline xử lý lỗi phát sinh khi processor biến đổi document, ví dụ parse date hoặc convert number.

Nếu document đã qua pipeline nhưng thất bại khi index do mapping conflict hoặc lỗi ở shard, đó là lỗi indexing; ingest pipeline không thể bắt và xử lý lỗi này. Với data streams, có thể dùng failure store nếu phiên bản và cấu hình hỗ trợ để lưu document lỗi indexing rồi xử lý lại.

### 15.2. Checklist điều tra

1. Lấy pipeline đang áp dụng bằng `GET _ingest/pipeline/<id>`.
2. Xác nhận request thực tế dùng request/default/final pipeline nào.
3. Chạy `_simulate?verbose=true` với đúng document gây lỗi.
4. Kiểm tra tag và processor type trong failure metadata.
5. Kiểm tra kiểu dữ liệu và mapping của index đích.
6. Với Bulk API, kiểm tra `errors` và từng item trong response.
7. Xem `GET _nodes/stats/ingest` để so sánh count, failed và time.
8. Kiểm tra ingest role, plugin processor và quyền bảo mật.
9. Nếu dùng pipeline con, kiểm tra định nghĩa và thứ tự thực thi của từng pipeline.
10. Xác nhận thay đổi pipeline không làm document mới lệch schema mà consumer mong đợi.

## 16. Nguyên tắc thiết kế pipeline dễ bảo trì

- Mỗi processor nên có một mục đích rõ ràng.
- Dùng tag và description cho các bước có thể gây lỗi hoặc quan trọng với nghiệp vụ.
- Đặt processor theo quan hệ phụ thuộc dữ liệu, không theo thứ tự tùy ý.
- Dùng `if` cho field tùy chọn; dùng `ignore_missing` khi bỏ qua field thiếu là hợp lệ.
- Chỉ dùng `ignore_failure` nếu chấp nhận document tiếp tục mà không có kết quả của bước đó.
- Dùng `on_failure` để ghi lại nguyên nhân và quyết định rõ document có được index tiếp hay không.
- Không nhầm `drop`, `fail` và `terminate`; chúng có tác động khác nhau đến document.
- Giữ mapping đồng bộ với output của pipeline.
- Tránh script/grok/enrich phức tạp nếu built-in processor có thể giải quyết.
- Kiểm thử với dữ liệu thật và đo hiệu năng trước khi rollout.
- Quản lý pipeline, index template và mapping như các artifact có version.
- Không xem pipeline là ranh giới bảo mật hoặc thay thế validation ở application.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Ingest pipeline chạy ở giai đoạn nào?  
*Đáp án:* Sau khi Elasticsearch nhận thao tác ghi và trước khi document được index vào shard.

**Câu 2.** Một pipeline gồm thành phần cốt lõi nào?  
*Đáp án:* Mảng `processors`, cùng các metadata tùy chọn như `description`, `version`, `_meta` và handler `on_failure`.

**Câu 3.** Processor chạy theo thứ tự nào?  
*Đáp án:* Tuần tự theo thứ tự xuất hiện trong mảng `processors`; mỗi processor nhận output của bước trước.

**Câu 4.** `if` trong processor dùng để làm gì?  
*Đáp án:* Dùng biểu thức Painless trên `ctx` để quyết định có thực thi processor hay không.

**Câu 5.** `tag` có ích gì?  
*Đáp án:* Nhận diện processor trong debug, lỗi và thống kê.

**Câu 6.** `ignore_missing` khác `ignore_failure` như thế nào?  
*Đáp án:* `ignore_missing` xử lý field vắng mặt/null theo hỗ trợ của processor; `ignore_failure` bỏ qua exception phát sinh khi processor thực thi.

**Câu 7.** Processor-level `on_failure` có tiếp tục pipeline không?  
*Đáp án:* Có. Sau khi handler chạy xong, các processor tiếp theo trong pipeline chính vẫn được thực thi.

**Câu 8.** Pipeline-level `on_failure` khác gì?  
*Đáp án:* Nó là handler fallback cho processor không có handler riêng; sau handler, các processor còn lại trong danh sách chính không chạy.

**Câu 9.** `drop`, `fail` và `terminate` khác nhau thế nào?  
*Đáp án:* `drop` loại document không báo lỗi; `fail` ném exception; `terminate` dừng pipeline hiện tại nhưng document vẫn có thể được index.

**Câu 10.** Simulate API có index document thật không?  
*Đáp án:* Không. API chạy pipeline trên document mẫu và trả kết quả mô phỏng.

**Câu 11.** `verbose=true` trong Simulate API giúp gì?  
*Đáp án:* Trả output của từng processor để kiểm tra thứ tự và thay đổi trung gian.

**Câu 12.** Request pipeline được chọn theo thứ tự ưu tiên nào?  
*Đáp án:* Pipeline trong Bulk action metadata, sau đó query parameter của request, rồi `index.default_pipeline`.

**Câu 13.** `index.final_pipeline` chạy khi nào?  
*Đáp án:* Sau request/default pipeline và vẫn chạy ngay cả khi request không chỉ định pipeline.

**Câu 14.** `pipeline=_none` có tắt final pipeline không?  
*Đáp án:* Không. Nó có thể bỏ qua default pipeline của request; final pipeline vẫn được áp dụng nếu index cấu hình.

**Câu 15.** Vì sao mapping phải phù hợp với output pipeline?  
*Đáp án:* Pipeline chỉ biến đổi source; mapping vẫn quyết định kiểu dữ liệu được index. Sai kiểu có thể gây indexing failure.

**Câu 16.** Vì sao cần node role `ingest`?  
*Đáp án:* Ingest nodes thực thi processors. Cluster phải có ít nhất một node có role này.

**Câu 17.** Có thể dùng `on_failure` để xử lý mapping conflict sau ingest không?  
*Đáp án:* Không. Mapping conflict phát sinh ở bước index sau pipeline; cần xử lý bằng mapping/data validation hoặc failure store phù hợp.

## 18. Tài liệu tham khảo chính thức

1. [Elasticsearch ingest pipelines — khái niệm, tạo pipeline, default/final và lỗi](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines).
2. [Ingest processor reference — danh sách và cấu hình processor](https://www.elastic.co/docs/reference/ingest-processor).
3. [Create or update a pipeline API — định nghĩa, version và on_failure](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-put-pipeline).
4. [Simulate a pipeline API — kiểm thử document và verbose output](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-simulate).
5. [General index settings — index.default_pipeline và index.final_pipeline](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules).
6. [Pipeline processor — gọi pipeline lồng nhau](https://www.elastic.co/docs/reference/ingest-processor/pipeline-processor).
7. [Reroute processor — chuyển document sang index/data stream khác](https://www.elastic.co/docs/reference/ingest-processor/reroute-processor).
8. [Node roles — ingest role và node chuyên trách](https://www.elastic.co/docs/deploy-manage/distributed-architecture/clusters-nodes-shards/node-roles).
9. [Node statistics API — theo dõi ingest processor](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats).
10. [Bulk API — NDJSON và pipeline theo request/action](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk).
11. [Ingest error handling — processor failure và indexing failure](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/error-handling).

Đối chiếu tài liệu theo đúng phiên bản Elasticsearch đang triển khai, đặc biệt với processor mới, data stream reroute và failure store.

## 19. Dọn dữ liệu lab

Sau khi hoàn thành thực hành và không còn cần index lab, có thể xóa index:

```http
DELETE /orders_lab
```

Nếu các pipeline lab không còn được dùng, xóa riêng từng pipeline:

```http
DELETE _ingest/pipeline/orders-normalize-v1
DELETE _ingest/pipeline/orders-final-audit-v1
DELETE _ingest/pipeline/orders-tolerant-v1
DELETE _ingest/pipeline/orders-strict-v1
DELETE _ingest/pipeline/customer-common-v1
DELETE _ingest/pipeline/orders-composed-v1
DELETE _ingest/pipeline/route-events-v1
DELETE _ingest/pipeline/customer-normalize-v1
```

Chỉ chạy các lệnh xóa trên môi trường lab do bạn tạo. Lệnh xóa index sẽ xóa toàn bộ document trong index; lệnh xóa pipeline có thể làm các request còn tham chiếu pipeline đó thất bại.



