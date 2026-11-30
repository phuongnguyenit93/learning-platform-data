# Simulate API và kiểm thử pipeline bằng dữ liệu mẫu

## 1. Vì sao cần mô phỏng ingest pipeline?

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch hỗ trợ lập chỉ mục document, tìm kiếm toàn văn, Query DSL, relevance scoring, aggregation, vector search và tích hợp Java hoặc Spring Data Elasticsearch. Ingest pipeline là một phần của luồng tiếp nhận dữ liệu: nó biến đổi document trước khi document được ghi vào index.

Một pipeline có thể gồm nhiều processor như `set`, `rename`, `remove`, `convert`, `date`, `grok`, `script`, `geoip`, `enrich` hoặc `inference`. Các processor chạy theo thứ tự khai báo. Chỉ cần một processor xử lý sai field hoặc định dạng đầu vào, document có thể bị từ chối, bị thiếu dữ liệu hoặc được index với cấu trúc không mong muốn.

Nếu thử trực tiếp bằng cách ghi document vào index production, việc phát hiện lỗi có thể quá muộn. **Simulate API** cho phép chạy pipeline với dữ liệu mẫu và xem document sau khi biến đổi mà không index document mô phỏng vào Elasticsearch. Khi bật chế độ verbose, response còn cho biết kết quả sau từng processor.

Bài học này tập trung vào thiết kế bộ dữ liệu thử, mô phỏng pipeline trước khi triển khai, đọc kết quả từng bước, kiểm thử lỗi và xác nhận hành vi của pipeline gắn với index.

Sau bài học, người học có thể:

1. Phân biệt simulate một pipeline đã lưu và simulate định nghĩa pipeline inline.
2. Gửi nhiều document mẫu trong một request.
3. Dùng `verbose=true` để kiểm tra đầu ra sau từng processor.
4. Kiểm tra trường hợp thành công, thiếu field, sai định dạng và lỗi processor.
5. Kiểm thử `ignore_failure`, processor-level `on_failure` và pipeline-level `on_failure`.
6. Phân biệt `/_ingest/pipeline/{id}/_simulate` với API mô phỏng ingest ở cấp index.
7. Thiết kế bộ test có expected output và kiểm thử hồi quy.
8. Biết những gì simulate API xác nhận và những gì vẫn cần kiểm thử bằng index thử nghiệm.

## 2. Simulate API hoạt động như thế nào?

### 2.1. Mô phỏng pipeline đã lưu

Endpoint:

```http
POST /_ingest/pipeline/{pipeline_id}/_simulate
```

Ví dụ:

```http
POST /_ingest/pipeline/orders-normalize-v1/_simulate
{
  "docs": [
    {
      "_index": "orders-test",
      "_id": "order-001",
      "_source": {
        "order_id": "order-001",
        "amount": "125.50"
      }
    }
  ]
}
```

Elasticsearch tải định nghĩa pipeline có ID `orders-normalize-v1`, chạy pipeline đó trên từng document trong mảng `docs` và trả kết quả mô phỏng.

`_index` và `_id` là metadata tùy chọn trong mỗi phần tử document. `_source` là nội dung đầu vào bắt buộc. ID phải duy nhất trong cùng index khi được cung cấp.

### 2.2. Mô phỏng định nghĩa pipeline inline

Không cần lưu pipeline trước. Có thể gửi định nghĩa pipeline ngay trong request:

```http
POST /_ingest/pipeline/_simulate
{
  "pipeline": {
    "description": "Normalize an order document",
    "processors": [
      {
        "set": {
          "field": "ingest.checked",
          "value": true
        }
      },
      {
        "convert": {
          "field": "amount",
          "type": "double"
        }
      }
    ]
  },
  "docs": [
    {
      "_source": {
        "order_id": "order-001",
        "amount": "125.50"
      }
    }
  ]
}
```

Inline simulation phù hợp khi đang thiết kế hoặc sửa processor. Có thể thay đổi định nghĩa pipeline và chạy lại nhanh mà không tạo hay cập nhật pipeline dùng chung trong cluster.

Nếu request vừa có pipeline ID trên URL vừa có định nghĩa `pipeline` trong body, API sử dụng pipeline được chỉ định trên URL. Để tránh nhầm lẫn, chọn một cách khai báo trong mỗi request.

### 2.3. Simulate không index document

`_simulate` chạy các processor trên document mẫu và trả document đã biến đổi. Nó không ghi các document mẫu thành dữ liệu index. Vì vậy:

- Có thể thử nhiều biến thể input mà không tạo document rác trong index.
- Có thể quan sát field được thêm, đổi tên, chuyển kiểu hoặc xóa.
- Có thể kiểm tra nhánh `on_failure` và lỗi của processor.
- Có thể chạy lại cùng bộ input sau khi chỉnh pipeline.

Simulate không phải bằng chứng rằng toàn bộ quá trình indexing production chắc chắn thành công. Mapping validation, ingest node capacity, quyền truy cập tài nguyên phụ thuộc deployment và các hành vi gắn với index cần được kiểm tra bổ sung bằng API phù hợp hoặc index thử nghiệm.

### 2.4. Quyền gọi API

Tài liệu API hiện hành yêu cầu cluster privilege `read_pipeline` cho Simulate a pipeline API. Người dùng cần quyền phù hợp để đọc pipeline đã lưu; việc tạo/cập nhật pipeline cần quyền quản trị pipeline tương ứng.

Không cấp quyền quản trị pipeline cho tài khoản chỉ cần gửi document hoặc chạy tìm kiếm. Nên tách quyền phát triển pipeline, vận hành pipeline và quyền ingest dữ liệu.

## 3. Verbose mode: xem kết quả sau từng processor

### 3.1. Bật verbose

Thêm query parameter `verbose=true`:

```http
POST /_ingest/pipeline/orders-normalize-v1/_simulate?verbose=true
{
  "docs": [
    {
      "_source": {
        "order_id": "order-001",
        "amount": "125.50"
      }
    }
  ]
}
```

Mặc định `verbose` là `false`. Khi bật `true`, response bổ sung `processor_results` cho mỗi document, bao gồm trạng thái và document sau từng processor. Điều này giúp xác định processor nào đã tạo ra giá trị sai hoặc bắt đầu gây lỗi.

Verbose làm response lớn hơn vì có thể chứa nhiều bản sao trung gian của document. Chỉ bật khi debug hoặc xây dựng test fixture; với batch lớn, hãy chia nhỏ để dễ đọc và tránh payload không cần thiết.

### 3.2. Cấu trúc response

Response thông thường có mảng `docs`. Mỗi phần tử mô tả một document được mô phỏng. Khi verbose bật, có thêm `processor_results`.

Ví dụ rút gọn:

```json
{
  "docs": [
    {
      "doc": {
        "_index": "orders-test",
        "_id": "order-001",
        "_source": {
          "order_id": "order-001",
          "amount": 125.5,
          "ingest": {
            "checked": true
          }
        }
      },
      "processor_results": [
        {
          "processor_type": "set",
          "status": "success"
        },
        {
          "processor_type": "convert",
          "status": "success"
        }
      ]
    }
  ]
}
```

Đây là response minh họa đã lược bỏ metadata phụ. Cấu trúc chi tiết và nội dung `doc` có thể khác theo phiên bản, processor và trạng thái xử lý.

Các status thường gặp trong processor results:

| Status | Ý nghĩa |
| --- | --- |
| `success` | Processor chạy thành công. |
| `error` | Processor gặp lỗi không được xử lý/khôi phục. |
| `error_ignored` | Lỗi được bỏ qua theo cấu hình xử lý lỗi. |
| `skipped` | Processor không chạy, ví dụ do điều kiện `if` không thỏa hoặc nhánh trước đó. |
| `dropped` | Document bị loại khỏi luồng bởi processor `drop`. |

Ngoài `processor_type`, kết quả có thể có `tag` nếu processor được gắn tag. Tag hữu ích khi một pipeline có nhiều processor cùng loại.

### 3.3. Dùng tag để xác định processor

Khi pipeline có nhiều `set`, `rename` hoặc `script`, hãy gắn tag có ý nghĩa:

```json
{
  "processors": [
    {
      "set": {
        "tag": "mark-source",
        "field": "ingest.source",
        "value": "partner-api"
      }
    },
    {
      "convert": {
        "tag": "normalize-amount",
        "field": "amount",
        "type": "double"
      }
    }
  ]
}
```

Tag không thay đổi dữ liệu đầu ra; nó giúp nhận diện processor trong log, response verbose và thông báo lỗi.

### 3.4. Đọc kết quả theo thứ tự pipeline

Khi verbose bật, kiểm tra tuần tự:

1. Document đầu vào có đúng cấu trúc không?
2. Processor đầu tiên có tạo field hoặc sửa giá trị đúng không?
3. Processor kế tiếp có nhận đúng output của bước trước không?
4. Field bị rename/remove có còn được processor sau tham chiếu không?
5. Khi một processor lỗi, các processor sau có bị bỏ qua hay pipeline chuyển sang `on_failure`?
6. Document cuối cùng có đúng contract mà index/application mong đợi không?

Không chỉ nhìn `_source` cuối cùng. Hai processor có thể tạo cùng kết quả cuối nhưng một bước trung gian vẫn có thể sai hoặc làm tăng chi phí xử lý.

## 4. Thiết kế bộ dữ liệu mẫu có chủ đích

### 4.1. Một document mẫu chưa đủ

Pipeline nhận dữ liệu từ nhiều producer thường gặp các biến thể:

- Field có mặt và đúng kiểu.
- Field là chuỗi nhưng đích cần số hoặc ngày.
- Field tùy chọn bị thiếu hoặc có giá trị `null`.
- Field có chuỗi rỗng hoặc khoảng trắng.
- Timestamp dùng định dạng khác nhau.
- Object lồng nhau không tồn tại.
- Dữ liệu sai định dạng hoặc ngoài miền hợp lệ.
- Document đã qua một pipeline trước đó và có thể được xử lý lặp lại.

Nếu chỉ mô phỏng một document lý tưởng, test sẽ không phát hiện được lỗi ở các trường hợp biên.

### 4.2. Ma trận test đề xuất

| Case | Dữ liệu đầu vào | Kỳ vọng |
| --- | --- | --- |
| Happy path | Đủ field, đúng định dạng | Tất cả processor chạy thành công, output đúng schema. |
| Optional field missing | Thiếu email hoặc ghi chú | Pipeline vẫn chạy nếu field được khai báo tùy chọn. |
| Empty value | Chuỗi rỗng hoặc chỉ có khoảng trắng | Chuẩn hóa hoặc từ chối theo quy tắc nghiệp vụ. |
| Type conversion | Số được gửi dưới dạng chuỗi | Chuyển kiểu thành công hoặc ghi nhận lỗi rõ ràng. |
| Invalid date | Ngày sai định dạng | Kích hoạt xử lý lỗi đã thiết kế. |
| Missing required field | Thiếu order ID hoặc amount | Dừng, cách ly hoặc gắn trạng thái lỗi theo yêu cầu. |
| Unexpected nested shape | `customer` là chuỗi thay vì object | Không để processor truy cập nested field sai cấu trúc. |
| Repeated input | Document được gửi lại | Kiểm tra pipeline có tạo field trùng hoặc biến đổi không idempotent. |
| Large input | Mảng/chuỗi lớn | Kiểm tra giới hạn payload, processor và thời gian xử lý. |

Mỗi case nên có ID, input JSON, expected output hoặc expected failure, và lý do nghiệp vụ. Bộ test này có thể được lưu cùng source code ứng dụng hoặc hệ thống CI.

## 5. Thực hành: mô phỏng pipeline chuẩn hóa đơn hàng

### 5.1. Xác định contract đầu vào và đầu ra

Giả sử hệ thống nhận order từ partner API. Input có thể chứa:

| Field đầu vào | Quy tắc |
| --- | --- |
| `order_id` | Bắt buộc, giữ nguyên. |
| `customer.email` | Tùy chọn; chuyển thành `customer_email` chữ thường. |
| `amount` | Bắt buộc; chuyển thành số `double`. |
| `created_at` | Bắt buộc; parse theo ISO 8601 và đưa vào `@timestamp`. |
| `raw_payload` | Chỉ phục vụ debug lúc nhận dữ liệu; xóa sau khi xử lý thành công. |

Pipeline cũng đánh dấu nguồn ingest và loại event. Nếu processor lỗi, pipeline-level `on_failure` sẽ ghi lại processor gây lỗi và thông báo lỗi để có thể điều tra.

### 5.2. Tạo pipeline inline để thử trước

Gửi định nghĩa pipeline cùng bộ dữ liệu mẫu trong một request:

```http
POST /_ingest/pipeline/_simulate?verbose=true
{
  "pipeline": {
    "description": "Normalize partner order events",
    "processors": [
      {
        "set": {
          "tag": "mark-ingest-source",
          "field": "ingest.source",
          "value": "partner-api"
        }
      },
      {
        "set": {
          "tag": "mark-event-type",
          "field": "event.type",
          "value": "order_created",
          "override": false
        }
      },
      {
        "rename": {
          "tag": "flatten-customer-email",
          "field": "customer.email",
          "target_field": "customer_email",
          "ignore_missing": true
        }
      },
      {
        "lowercase": {
          "tag": "normalize-email",
          "field": "customer_email",
          "ignore_missing": true
        }
      },
      {
        "convert": {
          "tag": "normalize-amount",
          "field": "amount",
          "type": "double",
          "ignore_missing": true
        }
      },
      {
        "date": {
          "tag": "parse-order-time",
          "field": "created_at",
          "target_field": "@timestamp",
          "formats": [
            "ISO8601"
          ],
          "timezone": "UTC"
        }
      },
      {
        "remove": {
          "tag": "remove-raw-payload",
          "field": "raw_payload",
          "ignore_missing": true
        }
      }
    ],
    "on_failure": [
      {
        "set": {
          "tag": "record-pipeline-error",
          "field": "ingest.pipeline_error",
          "value": "{{ _ingest.on_failure_message }}"
        }
      },
      {
        "set": {
          "tag": "record-failed-processor",
          "field": "ingest.failed_processor",
          "value": "{{ _ingest.on_failure_processor_type }}"
        }
      }
    ]
  },
  "docs": [
    {
      "_index": "orders-test",
      "_id": "order-001",
      "_source": {
        "order_id": "order-001",
        "customer": {
          "email": "ALICE@EXAMPLE.COM"
        },
        "amount": "125.50",
        "created_at": "2026-11-28T09:30:00Z",
        "raw_payload": {
          "source_version": "v1"
        }
      }
    },
    {
      "_index": "orders-test",
      "_id": "order-002",
      "_source": {
        "order_id": "order-002",
        "amount": 49.9,
        "created_at": "2026-11-28T10:15:00+07:00"
      }
    },
    {
      "_index": "orders-test",
      "_id": "order-003",
      "_source": {
        "order_id": "order-003",
        "customer": {
          "email": "BOB@EXAMPLE.COM"
        },
        "amount": "one hundred",
        "created_at": "2026-11-28T11:00:00Z"
      }
    },
    {
      "_index": "orders-test",
      "_id": "order-004",
      "_source": {
        "order_id": "order-004",
        "amount": "80.00",
        "created_at": "yesterday"
      }
    }
  ]
}
```

Request chứa bốn document:

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| `order-001` | Đầy đủ, email viết hoa, amount là chuỗi số | Email chuyển chữ thường; amount thành số; timestamp được parse; `raw_payload` bị xóa. |
| `order-002` | Thiếu email tùy chọn, amount là số | Pipeline vẫn thành công; không phát sinh email giả. |
| `order-003` | Amount không thể chuyển sang double | Processor convert lỗi; pipeline-level `on_failure` ghi thông tin lỗi. |
| `order-004` | Timestamp sai định dạng | Date processor lỗi; pipeline-level `on_failure` ghi thông tin lỗi. |

### 5.3. Đọc output dự kiến

Với `order-001`, document cuối cần có các thay đổi:

```json
{
  "order_id": "order-001",
  "customer_email": "alice@example.com",
  "amount": 125.5,
  "created_at": "2026-11-28T09:30:00Z",
  "@timestamp": "2026-11-28T09:30:00.000Z",
  "ingest": {
    "source": "partner-api"
  },
  "event": {
    "type": "order_created"
  }
}
```

Định dạng hiển thị timestamp cụ thể có thể khác theo processor và phiên bản. Điều cần kiểm tra là giá trị thời gian được parse đúng thời điểm và timezone, không phải so khớp một chuỗi output tùy ý.

Với `order-002`, pipeline không tạo `customer_email` vì field nguồn không tồn tại và `rename`/`lowercase` đã được cấu hình `ignore_missing: true`. `amount` vẫn phải có kiểu số.

Với `order-003` hoặc `order-004`, processor lỗi khiến các processor tiếp theo trong nhánh chính không tiếp tục. Pipeline-level `on_failure` được chạy để thêm `ingest.pipeline_error` và `ingest.failed_processor`. Document không nên được xem là hợp lệ chỉ vì API trả response mô phỏng; ứng dụng cần quyết định cách cách ly hoặc xử lý lại.

### 5.4. Tìm lỗi bằng processor_results

Vì request đã bật `verbose=true`, kiểm tra `processor_results` riêng cho từng document:

- `order-001`: các processor chính phải có status thành công.
- `order-002`: processor `rename` và `lowercase` có thể được đánh dấu bỏ qua vì field không tồn tại; các processor còn lại phải chạy.
- `order-003`: xem tag `normalize-amount` và error của `convert`.
- `order-004`: xem tag `parse-order-time` và error của `date`.

Đừng dựa vào thứ tự document trong response nếu ứng dụng đã thay đổi bộ input. Dùng `_id` để đối chiếu kết quả với test case.

### 5.5. Lưu pipeline sau khi kết quả đạt yêu cầu

Sau khi inline simulation đạt expected output, lưu cùng định nghĩa bằng API create/update pipeline:

```http
PUT /_ingest/pipeline/orders-normalize-v1
{
  "description": "Normalize partner order events",
  "processors": [
    {
      "set": {
        "tag": "mark-ingest-source",
        "field": "ingest.source",
        "value": "partner-api"
      }
    },
    {
      "set": {
        "tag": "mark-event-type",
        "field": "event.type",
        "value": "order_created",
        "override": false
      }
    },
    {
      "rename": {
        "tag": "flatten-customer-email",
        "field": "customer.email",
        "target_field": "customer_email",
        "ignore_missing": true
      }
    },
    {
      "lowercase": {
        "tag": "normalize-email",
        "field": "customer_email",
        "ignore_missing": true
      }
    },
    {
      "convert": {
        "tag": "normalize-amount",
        "field": "amount",
        "type": "double",
        "ignore_missing": true
      }
    },
    {
      "date": {
        "tag": "parse-order-time",
        "field": "created_at",
        "target_field": "@timestamp",
        "formats": [
          "ISO8601"
        ],
        "timezone": "UTC"
      }
    },
    {
      "remove": {
        "tag": "remove-raw-payload",
        "field": "raw_payload",
        "ignore_missing": true
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "tag": "record-pipeline-error",
        "field": "ingest.pipeline_error",
        "value": "{{ _ingest.on_failure_message }}"
      }
    },
    {
      "set": {
        "tag": "record-failed-processor",
        "field": "ingest.failed_processor",
        "value": "{{ _ingest.on_failure_processor_type }}"
      }
    }
  ]
}
```

Sau khi lưu, đọc lại định nghĩa và mô phỏng pipeline theo ID:

```http
GET /_ingest/pipeline/orders-normalize-v1

POST /_ingest/pipeline/orders-normalize-v1/_simulate?verbose=true
{
  "docs": [
    {
      "_index": "orders-test",
      "_id": "order-001",
      "_source": {
        "order_id": "order-001",
        "customer": {
          "email": "ALICE@EXAMPLE.COM"
        },
        "amount": "125.50",
        "created_at": "2026-11-28T09:30:00Z"
      }
    }
  ]
}
```

Đây là bước xác nhận pipeline đã lưu có cùng hành vi với định nghĩa inline. Khi pipeline đã được lưu, những thay đổi source phải được review và kiểm thử lại trước khi client tiếp tục gửi dữ liệu.

## 6. Kiểm thử lỗi: ignore_failure và on_failure

### 6.1. Phân biệt ba cách xử lý lỗi

Processor có thể thất bại do field không tồn tại, sai kiểu, dữ liệu không parse được, dependency bên ngoài lỗi hoặc điều kiện nghiệp vụ không được đáp ứng. Elasticsearch cung cấp nhiều cách điều khiển:

| Cơ chế | Hành vi | Khi phù hợp |
| --- | --- | --- |
| `ignore_failure: true` | Bỏ qua lỗi của processor và tiếp tục pipeline; không tự ghi lại nguyên nhân cho document. | Lỗi có thể chấp nhận và field thật sự tùy chọn. |
| Processor-level `on_failure` | Chạy danh sách processor xử lý lỗi ngay tại processor đó; nếu xử lý thành công, pipeline có thể tiếp tục với processor kế tiếp trong luồng chính. | Cần fallback hoặc gắn cờ lỗi cho riêng một bước. |
| Pipeline-level `on_failure` | Chạy khi processor trong pipeline lỗi và không được xử lý ở cấp processor; pipeline chính dừng tại lỗi, chuyển sang nhánh xử lý chung. | Cần chuẩn hóa việc ghi lỗi, cách ly hoặc đánh dấu document thất bại. |

Không dùng `ignore_failure` cho field bắt buộc như order ID, amount hoặc timestamp nếu việc bỏ qua sẽ tạo document sai nghiệp vụ. Một document được index không có nghĩa là dữ liệu của nó hợp lệ.

### 6.2. Processor-level on_failure

Ví dụ date processor ghi cờ lỗi riêng và xóa field nguồn không hợp lệ:

```json
{
  "date": {
    "tag": "parse-optional-event-time",
    "field": "event_time",
    "target_field": "@timestamp",
    "formats": [
      "ISO8601"
    ],
    "on_failure": [
      {
        "set": {
          "field": "ingest.date_parse_failed",
          "value": true
        }
      },
      {
        "set": {
          "field": "ingest.date_error",
          "value": "{{ _ingest.on_failure_message }}"
        }
      },
      {
        "remove": {
          "field": "event_time",
          "ignore_missing": true
        }
      }
    ]
  }
}
```

Khi date processor không parse được event_time, các processor trong on_failure được chạy. Nếu nhánh này thành công, processor tiếp theo của pipeline chính tiếp tục. Nếu nhánh on_failure cũng lỗi, lỗi đó có thể lan ra ngoài và pipeline-level handler hoặc caller phải xử lý.

Hãy mô phỏng cả ba trường hợp: ngày hợp lệ, ngày không hợp lệ và thiếu field. Nếu thiếu field được phép, thêm ignore_missing: true vào processor date; nếu thiếu field là lỗi nghiệp vụ, giữ strict behavior và kiểm thử nhánh lỗi.

### 6.3. Pipeline-level on_failure

Pipeline-level on_failure nằm cùng cấp với processors trong định nghĩa pipeline. Ví dụ:

```json
{
  "processors": [
    {
      "convert": {
        "tag": "convert-required-amount",
        "field": "amount",
        "type": "double"
      }
    },
    {
      "date": {
        "tag": "parse-required-time",
        "field": "created_at",
        "target_field": "@timestamp",
        "formats": [
          "ISO8601"
        ]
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
        "field": "ingest.failed_processor",
        "value": "{{ _ingest.on_failure_processor_type }}"
      }
    },
    {
      "set": {
        "field": "ingest.error_message",
        "value": "{{ _ingest.on_failure_message }}"
      }
    }
  ]
}
```

Metadata _ingest.on_failure_processor_type, _ingest.on_failure_processor_tag, _ingest.on_failure_message và _ingest.on_failure_pipeline có thể được dùng trong nhánh lỗi để ghi nhận nguồn gốc. Chỉ lưu các thông tin cần thiết; không đưa secret hoặc dữ liệu nhạy cảm vào error message nếu không có chính sách bảo vệ phù hợp.

### 6.4. Dùng if để bỏ qua processor theo điều kiện

Processor có thể có điều kiện if bằng Painless:

```json
{
  "set": {
    "if": "ctx.containsKey('customer') && ctx.customer instanceof Map && ctx.customer.containsKey('email')",
    "field": "customer_email",
    "value": "{{{customer.email}}}"
  }
}
```

Khi điều kiện không thỏa, processor được bỏ qua. Dùng verbose để phân biệt processor bị skip với processor chạy thành công nhưng không làm thay đổi document.

Điều kiện phải an toàn với field có thể thiếu hoặc sai kiểu. Không truy cập ctx.customer.email trước khi xác nhận customer tồn tại và là object/map.

## 7. Simulate pipeline và simulate ingest ở cấp index

### 7.1. Hai API giải quyết hai phạm vi khác nhau

Elasticsearch có hai API dễ nhầm:

| API | Mục tiêu | Phạm vi |
| --- | --- | --- |
| `POST /_ingest/pipeline/{id}/_simulate` | Chạy một pipeline cụ thể với document mẫu | Pipeline ID hoặc pipeline inline; verbose có thể xem kết quả từng processor. |
| `POST /_ingest/{index}/_simulate` | Mô phỏng ingest vào một index | Chạy default/final pipeline gắn với index, xét reroute và các pipeline tiếp theo theo luồng mô phỏng; không ghi document. |

API thứ hai hữu ích khi cần kiểm tra cấu hình index template, default pipeline hoặc final pipeline và hành vi reroute. Nó không phải endpoint thay thế cho pipeline _simulate trong mọi phiên bản.

API này có query parameter `pipeline` để chỉ định pipeline thay cho default pipeline của index trong lần mô phỏng. Nếu cần kiểm tra đúng cấu hình mặc định của index, không truyền tham số override này.

### 7.2. Điều kiện phiên bản của simulate ingest API

API mô phỏng ingest ở cấp index được giới thiệu trong Elasticsearch 8.12. Tài liệu theo phiên bản 8 mô tả tính năng này ở trạng thái technical preview; tài liệu hiện hành có thể vẫn đánh dấu experimental tùy phiên bản. Hãy kiểm tra trạng thái hỗ trợ trong tài liệu đúng với cluster đang chạy trước khi phụ thuộc vào API này trong quy trình production.

### 7.3. Ví dụ mô phỏng default và final pipeline của index

Giả sử index orders-simulate-test đã có default/final pipeline trong index settings hoặc được chọn từ template. Có thể gửi:

```http
POST /_ingest/orders-simulate-test/_simulate
{
  "docs": [
    {
      "_id": "order-101",
      "_source": {
        "order_id": "order-101",
        "amount": "250.00",
        "created_at": "2026-11-28T12:00:00Z"
      }
    },
    {
      "_id": "order-102",
      "_source": {
        "order_id": "order-102",
        "amount": "invalid",
        "created_at": "2026-11-28T12:30:00Z"
      }
    }
  ]
}
```

Response trả document sau các pipeline được chạy, danh sách executed_pipelines và thông tin lỗi nếu có. Với reroute processor, API mô phỏng có thể đi theo index đích và các pipeline liên quan như luồng ingest thật, nhưng vẫn không index document.

### 7.4. Mapping validation và giới hạn của mô phỏng

Simulate ingest cấp index có thể phản ánh thêm mapping và một số lỗi xảy ra ở giai đoạn indexing, tùy phiên bản và API options. Dù vậy, cần phân biệt:

- Pipeline simulation kiểm tra logic processor và document transformation.
- Index-level simulation giúp kiểm tra đường ingest gắn với index, pipeline và mapping theo khả năng API của version.
- Index thử nghiệm xác nhận hành vi thực tế khi document được ghi, refresh, search và aggregation.

Với thay đổi ảnh hưởng mapping, data stream, routing, alias hoặc template, nên có bước integration test trên index dùng riêng. Không dùng một lần _simulate để thay thế mọi kiểm thử end-to-end.

## 8. Đối chiếu pipeline với mapping trên index thử nghiệm

### 8.1. Vì sao cần kiểm tra cả mapping?

Pipeline simulation kiểm tra việc processor biến đổi document. Nhưng một document sau biến đổi vẫn có thể bị từ chối khi index vì:

- Giá trị không phù hợp mapping của field.
- Field mới không được phép do `dynamic: strict`.
- Kiểu dữ liệu xung đột với mapping đã tồn tại.
- Timestamp hoặc số vẫn ở dạng chuỗi sai định dạng.
- Kích thước field vượt giới hạn hoặc có lỗi ở bước indexing.

Vì vậy, khi pipeline đã đạt kết quả mong đợi, hãy kiểm tra tiếp trên index thử nghiệm có mapping tương tự production.

### 8.2. Tạo final pipeline để đánh dấu bước cuối

Ví dụ final pipeline thêm cờ sau khi default pipeline chuẩn hóa document:

```http
PUT /_ingest/pipeline/orders-final-audit-v1
{
  "description": "Mark order after all normalizations",
  "processors": [
    {
      "set": {
        "tag": "mark-final-ingest",
        "field": "ingest.final_processed",
        "value": true
      }
    }
  ]
}
```

### 8.3. Tạo index thử nghiệm với default và final pipeline

```http
PUT /orders-lab-sim-008
{
  "settings": {
    "index.default_pipeline": "orders-normalize-v1",
    "index.final_pipeline": "orders-final-audit-v1"
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "customer": {
        "properties": {
          "email": {
            "type": "keyword"
          }
        }
      },
      "customer_email": {
        "type": "keyword"
      },
      "amount": {
        "type": "double"
      },
      "created_at": {
        "type": "date"
      },
      "@timestamp": {
        "type": "date"
      },
      "event": {
        "properties": {
          "type": {
            "type": "keyword"
          }
        }
      },
      "ingest": {
        "properties": {
          "source": {
            "type": "keyword"
          },
          "pipeline_error": {
            "type": "text"
          },
          "failed_processor": {
            "type": "keyword"
          },
          "final_processed": {
            "type": "boolean"
          }
        }
      }
    }
  }
}
```

Index này dùng mapping nghiêm ngặt để phát hiện field ngoài schema. Các object lồng nhau customer, event và ingest được khai báo rõ. Trong môi trường học tập, tạo index chỉ khi tên chưa tồn tại; nếu đã tồn tại, chọn tên khác.

### 8.4. Mô phỏng đường ingest của index

API index-level simulation chạy pipeline mặc định và pipeline cuối của index:

```http
POST /_ingest/orders-lab-sim-008/_simulate
{
  "docs": [
    {
      "_id": "order-201",
      "_source": {
        "order_id": "order-201",
        "customer": {
          "email": "CAROL@EXAMPLE.COM"
        },
        "amount": "275.00",
        "created_at": "2026-11-28T14:00:00Z"
      }
    }
  ]
}
```

Kiểm tra response:

- `executed_pipelines` phải liệt kê default pipeline và final pipeline theo thứ tự đã chạy.
- `customer_email` phải ở dạng chữ thường.
- `amount` phải là số.
- `@timestamp` phải được tạo.
- `ingest.final_processed` phải là `true`.

Nếu API index-level simulation chưa được hỗ trợ hoặc chưa ổn định trên version đang dùng, dùng pipeline `_simulate` để test processor và index thử nghiệm để kiểm tra mapping/default/final pipeline.

### 8.5. Index document thật vào index lab

Sau khi mô phỏng đạt yêu cầu, ghi một document thành công vào index lab:

```http
PUT /orders-lab-sim-008/_doc/order-201?refresh=wait_for
{
  "order_id": "order-201",
  "customer": {
    "email": "CAROL@EXAMPLE.COM"
  },
  "amount": "275.00",
  "created_at": "2026-11-28T14:00:00Z"
}
```

Do index có `index.default_pipeline` và `index.final_pipeline`, không cần chỉ định query parameter pipeline trong request. Đọc document đã index:

```http
GET /orders-lab-sim-008/_doc/order-201
```

So sánh `_source` thực tế với kết quả simulate. Đây là bước xác nhận end-to-end rằng pipeline và mapping phối hợp đúng.

### 8.6. Kiểm tra mapping rejection sau pipeline

Thử một document có amount sai định dạng:

```http
PUT /orders-lab-sim-008/_doc/order-invalid?refresh=wait_for
{
  "order_id": "order-invalid",
  "amount": "not-a-number",
  "created_at": "2026-11-28T15:00:00Z"
}
```

Default pipeline ghi thông tin lỗi ở pipeline-level `on_failure`, nhưng giá trị amount gốc vẫn không phải số. Với mapping `double`, indexing có thể bị từ chối. Đây là ví dụ cho thấy pipeline-level error handling không tự biến dữ liệu không hợp lệ thành dữ liệu hợp lệ.

Trong hệ thống thật, cần quyết định rõ một trong các hướng: từ chối request, ghi sang dead-letter index/queue, hoặc giữ document lỗi ở vùng quarantine với schema phù hợp. Không nên để document sai âm thầm đi vào index phục vụ truy vấn nghiệp vụ.

## 9. Biến simulate thành regression test

### 9.1. Quản lý fixture và expected output

Lưu bộ document mẫu thành fixture có version cùng pipeline. Mỗi fixture nên có:

- ID test case và mô tả tình huống.
- Input `_source`.
- Expected output hoặc expected error.
- Processor/tag được kỳ vọng chạy hoặc bị skip.
- Điều kiện version/deployment nếu pipeline dùng processor phụ thuộc môi trường.

Khi sửa pipeline, chạy lại toàn bộ fixture thay vì chỉ chạy case vừa gây lỗi. Một thay đổi nhỏ như rename field có thể ảnh hưởng nhiều processor phía sau.

### 9.2. Kiểm tra theo nhiều tầng

| Tầng kiểm tra | API/cách làm | Điều cần xác nhận |
| --- | --- | --- |
| Processor | Inline `/_simulate?verbose=true` | Field thay đổi đúng sau từng bước. |
| Pipeline đã lưu | `/{id}/_simulate?verbose=true` | Pipeline trong cluster giống bản đã kiểm thử. |
| Index ingest path | `/_ingest/{index}/_simulate` khi version hỗ trợ | Default/final pipeline, reroute và mapping behavior. |
| End-to-end | Index thử nghiệm + GET/Search | Document thực tế được ghi đúng mapping và có thể truy vấn. |
| Regression | Chạy fixture sau mỗi thay đổi | Không làm hỏng case đã hoạt động. |

### 9.3. So sánh output có kiểm soát

Khi so sánh expected output:

- So sánh field nghiệp vụ và kiểu dữ liệu.
- Chuẩn hóa timestamp về cùng timezone/precision nếu processor tạo format khác nhau.
- Bỏ qua metadata sinh tự động không thuộc contract.
- Kiểm tra field đã bị xóa thật sự, không chỉ có giá trị rỗng.
- Với negative case, xác nhận đúng processor/tag gây lỗi và đúng nhánh `on_failure`.
- Không chỉ kiểm tra HTTP status; đọc nội dung từng document trong response.

### 9.4. Test tính idempotent

Nếu hệ thống có thể gửi lại cùng event, hãy kiểm tra pipeline có thể chạy lặp mà không làm dữ liệu biến dạng:

- `set` có ghi đè field do upstream cung cấp hay không.
- `rename` có xử lý khi field nguồn đã bị rename ở lần trước không.
- `append` có thêm phần tử trùng khi chạy lại không.
- `split` hoặc `foreach` có tạo cấu trúc lồng nhau không mong muốn không.
- `date` có parse lại được giá trị đã chuẩn hóa không.
- `remove` có an toàn khi field đã bị xóa không.

Idempotence phụ thuộc processor và thiết kế logic. Không giả định mọi pipeline đều an toàn khi chạy lại cùng document.

### 9.5. Dùng nhiều document trong một request

Simulate API nhận mảng `docs`, nên có thể gom các fixture để giảm số request. Tuy nhiên:

- Giữ số lượng document và kích thước payload ở mức dễ đọc, dễ debug.
- Dùng `_id` khác nhau để đối chiếu kết quả.
- Tách bộ test theo nhóm chức năng khi một pipeline có quá nhiều processor.
- Với processor phụ thuộc external service hoặc inference, kiểm soát số request và chi phí model.
- Khi một fixture lỗi, dùng verbose hoặc chạy riêng fixture đó để khoanh vùng.

Không dùng một batch cực lớn như load test hiệu năng. Simulate chủ yếu phục vụ kiểm thử logic; benchmark throughput cần workload và môi trường riêng.

## 12. Troubleshooting khi simulate

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| API báo pipeline không tồn tại | Sai ID hoặc pipeline chưa được lưu | Dùng GET pipeline để kiểm tra ID; hoặc gửi định nghĩa inline trong body. |
| Inline simulation báo thiếu pipeline | Thiếu trường `pipeline` hoặc `docs` | Kiểm tra body có định nghĩa pipeline và mảng docs. |
| Response không có processor_results | Chưa bật verbose | Thêm query parameter `verbose=true`. |
| Processor bị skipped | Điều kiện if không thỏa hoặc field tùy chọn không tồn tại | Kiểm tra input và điều kiện; phân biệt skip với success. |
| Processor bị error | Sai kiểu, thiếu field bắt buộc hoặc format không hợp lệ | Dùng tag và verbose để tìm đúng bước; sửa fixture hoặc processor. |
| Pipeline dừng trước processor cuối | Processor lỗi và không có handler phù hợp | Kiểm tra processor-level/pipeline-level on_failure và vị trí lỗi. |
| Output thiếu field sau rename | Field nguồn không tồn tại hoặc tên đích sai | Xác minh cấu trúc nested và target_field; kiểm tra ignore_missing. |
| Output có field lỗi nhưng không index được | Pipeline đã ghi lỗi nhưng mapping vẫn không chấp nhận giá trị gốc | Tách quarantine hoặc sửa dữ liệu; error handler không tự đổi kiểu dữ liệu sai. |
| Index-level simulate báo API không hỗ trợ | Cluster version cũ hoặc endpoint còn experimental | Kiểm tra version và trạng thái hỗ trợ; dùng pipeline simulate cùng index thử nghiệm. |
| Simulate chậm | Batch lớn, script nặng, enrich/inference hoặc dependency chậm | Giảm batch, tách test theo nhóm và đo processor tốn thời gian. |
| Output khác với index thực tế | Mapping, default/final pipeline, template hoặc reroute chưa được kiểm tra cùng đường đi | Dùng index-level simulate nếu hỗ trợ và integration test trên index lab. |
| Chạy lại pipeline làm dữ liệu đổi thêm | Processor không idempotent như append, split hoặc script cộng dồn | Thiết kế điều kiện chạy, reset field hoặc logic chống lặp. |

### 12.1. Kiểm tra dependency của processor

Simulate không ghi document vào index, nhưng các processor vẫn được thực thi. Một số processor có thể đọc dữ liệu enrich, gọi inference endpoint, sử dụng model hoặc tiêu thụ tài nguyên ingest node. Vì vậy:

- Dùng endpoint/model và dữ liệu test phù hợp với môi trường thử nghiệm.
- Không gửi hàng loạt fixture lớn vào model inference chỉ để kiểm tra logic đơn giản.
- Đảm bảo enrich policy và dữ liệu tham chiếu đã được tạo/cập nhật nếu processor cần chúng.
- Kiểm tra plugin processor có mặt trên các node cần thiết.
- Không xem simulate là thao tác hoàn toàn miễn phí chỉ vì nó không lưu document.

### 12.2. Dùng error_trace khi cần thêm chi tiết

Khi cần stack trace cho lỗi, một số API hỗ trợ query parameter `error_trace=true`. Chỉ bật khi điều tra vì response có thể dài và chứa thông tin nội bộ. Không đưa stack trace đầy đủ vào log hoặc error message trả cho người dùng cuối nếu không cần thiết.

## 13. Checklist trước khi release pipeline

### Thiết kế và input contract

1. Đã định nghĩa field bắt buộc, tùy chọn và kiểu dữ liệu chưa?
2. Đã có fixture cho happy path, missing field, null, empty string và malformed input chưa?
3. Đã kiểm tra nested object có thể thiếu hoặc sai kiểu chưa?
4. Đã kiểm tra timezone, date format và numeric conversion chưa?
5. Có giới hạn kích thước document, array và chuỗi đầu vào không?

### Processor và lỗi

1. Processor có chạy đúng thứ tự và đúng field path không?
2. Processor có tag dễ nhận diện khi debug không?
3. `ignore_failure` có chỉ dùng cho lỗi thật sự có thể bỏ qua không?
4. Processor-level `on_failure` có fallback đúng và cho pipeline tiếp tục như mong muốn không?
5. Pipeline-level `on_failure` có ghi đủ loại lỗi và processor gây lỗi không?
6. Document lỗi có bị cách ly hoặc từ chối theo đúng nghiệp vụ không?
7. Processor nào có thể drop, reroute hoặc gọi pipeline khác đã được kiểm tra chưa?

### Simulate và mapping

1. Đã thử inline pipeline trước khi lưu chưa?
2. Đã bật verbose và kiểm tra processor_results chưa?
3. Đã chạy lại cùng fixture với pipeline đã lưu chưa?
4. Đã kiểm tra default/final pipeline và reroute khi cần chưa?
5. Mapping của index đích có chấp nhận toàn bộ output không?
6. Đã có integration test trên index dùng riêng chưa?

### Vận hành và regression

1. Fixture và expected output có được version cùng pipeline không?
2. Có regression test sau mỗi thay đổi không?
3. Đã kiểm tra idempotence khi retry hoặc replay event chưa?
4. Đã đo chi phí processor nặng như enrich, inference và script chưa?
5. Có theo dõi lỗi ingest, throughput và thời gian xử lý sau release không?
6. Có kế hoạch rollback pipeline hoặc quay lại phiên bản trước không?

## 14. Bài tập củng cố

1. **Inline simulation:** tạo pipeline gồm set, rename và convert; mô phỏng ba document trong cùng một request.
2. **Verbose:** bật verbose, gắn tag cho từng processor và xác định output sau mỗi bước.
3. **Optional field:** thử document thiếu email và document có email null; so sánh ignore_missing với điều kiện if.
4. **Type error:** gửi amount không phải số. Quan sát processor_results và viết expected failure.
5. **Date parsing:** thử timestamp ISO8601, timestamp có offset và chuỗi sai định dạng. Kiểm tra thời điểm UTC sau parse.
6. **Processor-level on_failure:** tạo date processor ghi cờ lỗi và cho processor sau tiếp tục. Xác nhận status trong verbose response.
7. **Pipeline-level on_failure:** tạo pipeline có convert bắt buộc và handler ghi failed_processor/error_message. Giải thích vì sao processor sau không chạy.
8. **Stored pipeline:** lưu pipeline sau inline simulation, rồi gọi simulate bằng pipeline ID. So sánh output.
9. **Index simulation:** nếu version hỗ trợ, tạo index có default/final pipeline và kiểm tra executed_pipelines.
10. **Mapping validation:** mô phỏng document sau pipeline rồi index vào mapping strict. Xác định lỗi nào thuộc pipeline và lỗi nào thuộc mapping.
11. **Idempotence:** chạy cùng fixture hai lần với append, rename và remove. Đánh giá processor nào cần bảo vệ chống chạy lặp.
12. **Regression:** xây dựng bộ fixture 5–10 document và quy trình chạy lại sau mỗi lần cập nhật pipeline.

**Tiêu chí hoàn thành:** người học có thể mô phỏng pipeline inline và pipeline đã lưu, đọc verbose processor_results, kiểm thử nhiều input và nhánh lỗi, phân biệt pipeline simulation với index-level simulation, đồng thời xác nhận output bằng mapping và index thử nghiệm.

## 15. Tài liệu tham khảo chính thức

- [Elastic — Simulate a pipeline API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-simulate)
- [Elastic — Simulate data ingestion API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-simulate-ingest)
- [Elastic — Ingest pipelines](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines)
- [Elastic — Error handling in ingest pipelines](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/error-handling)
- [Elastic — Create or update a pipeline API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-put-pipeline)
- [Elastic — Ingest processor reference](https://www.elastic.co/docs/reference/ingest-processor)
- [Elastic — Reroute processor](https://www.elastic.co/docs/reference/ingest-processor/reroute-processor)
- [Elastic — Troubleshoot ingest pipelines](https://www.elastic.co/docs/troubleshoot/elasticsearch/troubleshoot-ingest-pipelines)

Simulate API đã ổn định từ các phiên bản Elasticsearch cũ; index-level simulate ingest có điều kiện phiên bản và trạng thái hỗ trợ riêng. Hãy kiểm tra tài liệu đúng version, dùng fixture có expected output, kiểm tra mapping của index đích và chạy integration test trước khi release pipeline.
