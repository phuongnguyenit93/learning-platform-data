# On_failure, ignore_failure và quản lý tài liệu lỗi

## 1. Vì sao ingest pipeline cần chiến lược xử lý lỗi?

Ingest pipeline biến đổi document trước khi Elasticsearch ghi document vào index. Một pipeline có thể parse log, chuẩn hóa timestamp, đổi kiểu dữ liệu, tách trường, làm giàu metadata hoặc loại bỏ dữ liệu không cần thiết.

Trong dữ liệu thực tế, đầu vào không luôn sạch:

- Một log có timestamp sai định dạng.
- Một trường bắt buộc bị thiếu.
- Nội dung không khớp pattern Grok.
- Giá trị số chứa ký tự không hợp lệ.
- Pipeline enrichment không tìm được dữ liệu tham chiếu.
- Một processor chạy được với phần lớn document nhưng thất bại với một số bản ghi ngoại lệ.

Nếu không thiết kế xử lý lỗi, một document lỗi có thể làm hỏng lần ghi của chính nó. Với Bulk API, các document khác trong cùng request vẫn có thể thành công, vì vậy ứng dụng phải đọc kết quả từng item.

Elasticsearch cung cấp ba cơ chế quan trọng:

- `ignore_failure`: bỏ qua lỗi của một processor và tiếp tục pipeline.
- `on_failure` ở processor: chạy các processor xử lý lỗi ngay tại processor đó.
- `on_failure` ở pipeline: xử lý lỗi chưa được xử lý trong pipeline.

Các cơ chế này có mục tiêu khác nhau. Bài này hướng dẫn cách chọn cơ chế, ghi nhận lỗi, mô phỏng tình huống thất bại và quản lý document lỗi bằng quarantine/dead-letter queue (DLQ).

Bài thuộc chương **Ingest pipeline** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Module học cách lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật và tích hợp Java/Spring Data Elasticsearch.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt lỗi processor, lỗi pipeline và lỗi ghi document.
2. Chọn đúng giữa `ignore_failure` và `on_failure`.
3. Xử lý lỗi ở phạm vi processor hoặc toàn pipeline.
4. Đọc metadata lỗi trong `_ingest`.
5. Dùng Simulate API để kiểm tra đường thành công và thất bại.
6. Phân tích lỗi ở từng item của Bulk API.
7. Thiết kế quarantine index hoặc DLQ ở tầng ứng dụng.
8. Phân loại lỗi có thể retry và lỗi dữ liệu không thể retry.
9. Tránh retry vô hạn, duplicate document và mất dấu lỗi.
10. Tích hợp pipeline và giám sát lỗi với Java/Spring.

## 2. Vòng đời xử lý một document

Một request ghi document có thể đi qua các giai đoạn:

```text
Index / Create / Bulk request
          |
          v
   Chọn ingest pipeline
          |
          v
    Chạy processors
          |
    +-----+-------------------+
    |                         |
    v                         v
 Thành công                 Processor lỗi
    |                         |
    |                 +-------+--------+
    |                 |                |
    |                 v                v
    |            ignore_failure     on_failure
    |                 |                |
    |                 v                v
    |             Tiếp tục         Chạy handler
    |                                  |
    +------------------+---------------+
                       |
                       v
               Mapping / validation
                       |
                       v
                 Ghi vào shard
                       |
                       v
                  Item response
```

Sơ đồ cho thấy ingest error handling chỉ kiểm soát lỗi phát sinh trong quá trình chạy processor. Sau khi pipeline hoàn tất, document vẫn có thể bị từ chối bởi mapping hoặc lỗi ghi shard.

### 2.1. Lỗi processor

Ví dụ processor `convert` không thể đổi chuỗi `"unknown"` thành kiểu số. Đây là lỗi trong lúc pipeline thực thi. Processor có thể:

- Bỏ qua lỗi bằng `ignore_failure`.
- Chạy handler cục bộ bằng `on_failure`.
- Để lỗi nổi lên pipeline để pipeline-level `on_failure` xử lý.

### 2.2. Lỗi pipeline

Pipeline thất bại khi một processor phát sinh lỗi không được bỏ qua hoặc xử lý tại chỗ, hoặc khi chính handler xử lý lỗi cũng thất bại. Pipeline-level `on_failure` có thể xử lý lỗi chưa được processor-level handler giải quyết.

### 2.3. Lỗi sau ingest

Một document có thể vượt qua ingest nhưng thất bại ở bước mapping hoặc ghi shard. Ví dụ field `price` được pipeline giữ dưới dạng chuỗi trong khi mapping yêu cầu `long`. Lỗi mapping không phải lỗi processor nên `on_failure` của ingest pipeline không bắt được.

Đây là ranh giới quan trọng khi thiết kế DLQ: phải kết hợp error handling trong pipeline với việc kiểm tra kết quả ghi từ Index/Bulk API.

## 3. Ba cơ chế xử lý lỗi

| Cơ chế | Phạm vi | Hành vi khi processor lỗi | Khi nên dùng |
|---|---|---|---|
| `ignore_failure: true` | Một processor | Bỏ qua lỗi và tiếp tục processor kế tiếp | Bước phụ trợ, dữ liệu tùy chọn |
| `on_failure` của processor | Một processor | Chạy handler tại chỗ rồi tiếp tục pipeline nếu handler thành công | Có thể fallback hoặc đánh dấu lỗi cục bộ |
| `on_failure` của pipeline | Toàn pipeline | Bắt lỗi processor chưa được xử lý ở cấp processor | Chuẩn hóa error metadata, route/quarantine hoặc fallback chung |

### 3.1. Thứ tự lựa chọn

Với mỗi processor, hãy quyết định rõ:

1. Lỗi có chấp nhận được không?
2. Nếu chấp nhận, có cần đánh dấu document để theo dõi không?
3. Nếu không chấp nhận, có thể khôi phục bằng giá trị fallback không?
4. Nếu không thể khôi phục, cần giữ nguyên payload và đưa vào quarantine/DLQ không?

Không nên bật `ignore_failure` hàng loạt chỉ để pipeline không báo lỗi. Điều đó có thể làm document thiếu trường quan trọng nhưng vẫn được index như dữ liệu hợp lệ.

## 4. Dùng ignore_failure cho bước không bắt buộc

`ignore_failure` nhận giá trị boolean. Khi đặt `true`, lỗi của processor đó được bỏ qua và pipeline tiếp tục với processor kế tiếp.

Ví dụ parse trường `optional_tag`. Trường này không bắt buộc, nên dữ liệu sai có thể bị bỏ qua:

```http
PUT _ingest/pipeline/catalog-optional-tag
{
  "processors": [
    {
      "convert": {
        "tag": "convert-optional-tag",
        "field": "optional_tag",
        "type": "integer",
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

Nếu `optional_tag` thiếu, `ignore_missing` làm processor bỏ qua theo cấu hình. Nếu field có giá trị nhưng convert thất bại, `ignore_failure` cho phép pipeline tiếp tục.

### 4.1. Khi nào phù hợp?

- Enrichment phụ không ảnh hưởng tính đúng đắn cốt lõi.
- Trường mô tả tùy chọn có thể thiếu.
- Một phép chuẩn hóa bổ sung có thể thất bại mà document vẫn dùng được.
- Pipeline có logic khác để xử lý hoặc bỏ qua field tùy chọn.

### 4.2. Rủi ro của việc bỏ qua im lặng

Nếu processor thất bại nhưng pipeline vẫn index document:

- Field đích có thể không tồn tại hoặc giữ giá trị ban đầu.
- Downstream query/aggregation có thể thấy dữ liệu không đồng nhất.
- Không có dấu hiệu rõ ràng để phân biệt document đã xử lý đầy đủ và document bị bỏ qua một bước.

Với bước tùy chọn nhưng cần đo chất lượng, hãy thêm cờ hoặc bộ đếm ở ứng dụng. Nếu cần ghi nhận ngay trong document, cân nhắc processor-level `on_failure` thay vì bỏ qua hoàn toàn.

### 4.3. Không dùng ignore_failure cho validation bắt buộc

Không dùng `ignore_failure` cho các trường như tenant ID, document ID, trạng thái thanh toán hoặc timestamp nghiệp vụ bắt buộc nếu downstream phụ thuộc vào chúng. Hãy để document lỗi thất bại rõ ràng hoặc chuyển sang quarantine với lý do.

## 5. Dùng on_failure ở cấp processor

Processor-level `on_failure` cho phép xử lý lỗi gần nơi phát sinh. Các processor trong handler chạy khi processor chính thất bại. Nếu handler hoàn tất, pipeline có thể tiếp tục với processor kế tiếp.

Ví dụ chuyển lỗi convert thành trạng thái cần kiểm tra:

```http
PUT _ingest/pipeline/catalog-price-guard
{
  "processors": [
    {
      "convert": {
        "tag": "convert-price",
        "field": "price",
        "type": "long",
        "on_failure": [
          {
            "set": {
              "field": "ingest.error.message",
              "value": "{{ _ingest.on_failure_message }}"
            }
          },
          {
            "set": {
              "field": "ingest.error.processor",
              "value": "{{ _ingest.on_failure_processor_type }}"
            }
          },
          {
            "set": {
              "field": "ingest.status",
              "value": "needs_review"
            }
          }
        ]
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

Nếu convert thành công, các processor trong `on_failure` không chạy. Nếu convert thất bại, handler ghi thông tin lỗi và đánh dấu document. Processor `set` tiếp theo vẫn được chạy sau khi handler thành công.

### 5.1. Vì sao cần tag?

`tag` giúp nhận diện processor trong error metadata. Trong pipeline lớn, nhiều processor có thể cùng loại, ví dụ nhiều `date` hoặc `convert`. Tag như `parse-event-time` hoặc `convert-price` giúp log và dashboard dễ phân tích.

### 5.2. Fallback giá trị

Nếu có giá trị mặc định hợp lệ, handler có thể gán fallback:

```json
{
  "set": {
    "field": "priority",
    "value": 0
  }
}
```

Chỉ dùng fallback khi giá trị mặc định đúng theo nghiệp vụ. Không thay một giá tiền sai thành 0 hoặc một ngày sai thành thời điểm hiện tại chỉ để tránh lỗi.

### 5.3. Handler cũng có thể thất bại

Nếu processor trong `on_failure` thất bại, pipeline vẫn có thể thất bại. Vì vậy handler cần ngắn, đơn giản và dùng các processor ít phụ thuộc dữ liệu đầu vào. Tránh gọi enrichment hoặc parse phức tạp bên trong error handler nếu chính các bước đó có thể gặp lại lỗi tương tự.

## 6. Dùng on_failure ở cấp pipeline

Pipeline-level `on_failure` là handler chung cho lỗi processor không được xử lý tại chỗ.

Ví dụ:

```http
PUT _ingest/pipeline/orders-normalize
{
  "processors": [
    {
      "date": {
        "tag": "parse-created-at",
        "field": "created_at",
        "formats": ["ISO8601"]
      }
    },
    {
      "convert": {
        "tag": "convert-total",
        "field": "total",
        "type": "double"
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
        "value": "{{ _ingest.on_failure_message }}"
      }
    },
    {
      "set": {
        "field": "ingest.error.processor_type",
        "value": "{{ _ingest.on_failure_processor_type }}"
      }
    },
    {
      "set": {
        "field": "ingest.error.processor_tag",
        "value": "{{ _ingest.on_failure_processor_tag }}"
      }
    },
    {
      "set": {
        "field": "ingest.error.pipeline",
        "value": "{{ _ingest.on_failure_pipeline }}"
      }
    }
  ]
}
```

Khi processor thất bại mà không có handler cục bộ hoặc ignore, pipeline-level handler ghi trạng thái và thông tin lỗi. Nếu handler chạy thành công, document tiếp tục đến bước ghi index. Đây là chiến lược **ghi nhận lỗi nhưng vẫn giữ document trong index đích**; chỉ phù hợp khi ứng dụng chấp nhận document ở trạng thái failed/quarantine trong cùng index.

### 6.1. Processor-level và pipeline-level phối hợp

Giả sử processor convert price có handler riêng:

- Nếu convert thất bại, processor-level `on_failure` chạy.
- Nếu handler cục bộ thành công, lỗi đó đã được xử lý; pipeline tiếp tục.
- Pipeline-level `on_failure` dành cho lỗi khác chưa được xử lý tại processor.

Thiết kế như vậy cho phép xử lý riêng một số field tùy chọn và vẫn có một nơi ghi nhận lỗi tổng quát.

### 6.2. Pipeline handler không phải transaction rollback

Không giả định mọi thay đổi document trước khi processor thất bại sẽ tự động được rollback. Hãy thiết kế pipeline sao cho handler có thể xác định field nào đã được tạo và field nào còn thiếu. Với bước biến đổi có nhiều side effect hoặc dữ liệu quan trọng, hãy giữ bản raw payload riêng trước khi biến đổi.

## 7. Đọc metadata lỗi trong _ingest

Trong error handler, Elasticsearch cung cấp metadata để mô tả lỗi:

| Metadata | Ý nghĩa |
|---|---|
| `_ingest.on_failure_message` | Thông điệp lỗi |
| `_ingest.on_failure_processor_type` | Loại processor gây lỗi |
| `_ingest.on_failure_processor_tag` | Tag của processor nếu được khai báo |
| `_ingest.on_failure_pipeline` | Pipeline liên quan đến lỗi |
| `_ingest.timestamp` | Thời điểm ingest |

Có thể đưa metadata vào field document bằng Mustache template trong processor `set`. Các giá trị này là metadata trong ngữ cảnh ingest; không phải field tự động có sẵn trong document sau khi index.

### 7.1. Không nhầm metadata với payload

`_ingest.on_failure_message` chỉ có ý nghĩa trong ngữ cảnh xử lý lỗi. Nếu muốn tra cứu, thống kê hoặc gửi DLQ sau khi index, phải copy giá trị cần thiết sang field thường như `ingest.error.message`.

### 7.2. Không ghi lỗi quá nhiều hoặc quá nhạy cảm

Thông điệp lỗi có thể chứa một phần dữ liệu đầu vào hoặc tên field. Không đưa token, secret, password hoặc payload nhạy cảm vào error message, log hoặc quarantine index. Hạn chế quyền đọc error index và đặt retention phù hợp.

## 8. Chọn hành vi sau khi lỗi

Một pipeline có thể chọn một trong các hành vi:

| Hành vi | Kết quả | Khi nên dùng |
|---|---|---|
| Ignore | Tiếp tục mà không xử lý lỗi riêng | Lỗi tùy chọn, có thể bỏ qua |
| Mark and continue | Ghi trạng thái/lý do rồi index | Document vẫn hữu ích nhưng cần review |
| Fallback | Gán giá trị mặc định hợp lệ rồi tiếp tục | Có fallback đúng nghiệp vụ |
| Quarantine | Đưa document lỗi sang vùng lưu riêng | Không muốn dữ liệu lỗi vào index chính |
| Fail request | Để item thất bại và trả lỗi cho caller | Dữ liệu bắt buộc phải hợp lệ |

Đừng chọn hành vi chỉ dựa trên việc muốn giảm số lỗi hiển thị. Chọn theo khả năng sử dụng dữ liệu sau ingest và mức độ rủi ro khi dữ liệu sai.

## 9. Kiểm thử pipeline bằng Simulate API

Simulate API cho phép chạy pipeline trên document mẫu mà không ghi vào index. Dùng nó để kiểm tra cả trường hợp thành công và thất bại trước khi gắn pipeline vào ingestion production.

### 9.1. Mô phỏng pipeline đã lưu

```http
POST _ingest/pipeline/orders-normalize/_simulate?verbose=true
{
  "docs": [
    {
      "_source": {
        "order_id": "o-100",
        "created_at": "2026-05-10T10:00:00Z",
        "total": "125000.50"
      }
    },
    {
      "_source": {
        "order_id": "o-101",
        "created_at": "not-a-date",
        "total": "unknown"
      }
    }
  ]
}
```

`verbose=true` giúp xem kết quả sau từng processor. Kiểm tra:

- Document hợp lệ có `created_at` và `total` được chuẩn hóa.
- Document lỗi có `ingest.status` là `failed`.
- Error metadata đã được copy vào các field dự kiến.
- Pipeline có tiếp tục tới các processor tiếp theo như mong muốn không.

### 9.2. Mô phỏng pipeline inline

Có thể truyền định nghĩa pipeline trực tiếp để thử nghiệm:

```http
POST _ingest/pipeline/_simulate
{
  "pipeline": {
    "processors": [
      {
        "convert": {
          "tag": "convert-quantity",
          "field": "quantity",
          "type": "integer",
          "on_failure": [
            {
              "set": {
                "field": "ingest.error.message",
                "value": "{{ _ingest.on_failure_message }}"
              }
            }
          ]
        }
      }
    ]
  },
  "docs": [
    {
      "_source": {
        "quantity": "12"
      }
    },
    {
      "_source": {
        "quantity": "twelve"
      }
    }
  ]
}
```

Inline simulate phù hợp khi đang thiết kế pipeline. Khi pipeline ổn định, lưu bằng Put Pipeline API và kiểm thử lại theo ID đã lưu.

### 9.3. Ma trận test tối thiểu

| Input | Kỳ vọng |
|---|---|
| Field hợp lệ | Processor thành công |
| Field thiếu và `ignore_missing: true` | Bỏ qua processor |
| Field sai nhưng `ignore_failure: true` | Pipeline tiếp tục, không có handler riêng |
| Field sai với processor-level `on_failure` | Handler cục bộ chạy |
| Processor không có handler cục bộ thất bại | Pipeline-level handler chạy |
| Handler thất bại | Pipeline/request thất bại |
| Document hợp lệ nhưng sai mapping đích | Ingest có thể thành công, bước index thất bại |

Simulate kiểm tra logic ingest, không chứng minh mapping/index write sẽ thành công. Cần thêm integration test ghi vào index có mapping thực tế.

## 10. Ranh giới của on_failure: ingest, mapping và storage

`on_failure` không phải bộ bắt mọi lỗi của thao tác index. Cần phân biệt các giai đoạn:

| Giai đoạn | Ví dụ | Ingest on_failure có bắt được? |
|---|---|---|
| Processor execution | Grok không match, convert không hợp lệ, date parse thất bại | Có, nếu lỗi không bị ignore/handle trước đó |
| Error handler execution | Processor trong on_failure cũng thất bại | Handler có thể làm pipeline thất bại |
| Mapping parse | Chuỗi không chuyển được thành kiểu mapping đích | Không |
| Shard/write | Primary shard unavailable, disk watermark hoặc lỗi ghi | Không |
| Request construction | Bulk NDJSON sai cấu trúc hoặc request thiếu metadata | Không phải lỗi processor |

Vì vậy, pipeline-level on_failure có thể ghi nhận lỗi parse/transform nhưng không thay thế việc đọc Bulk response. Ứng dụng phải quan sát từng item và xử lý lỗi ghi sau ingest riêng.

### 10.1. Pipeline mặc định và pipeline cuối

Index có thể cấu hình `index.default_pipeline` để áp dụng pipeline mặc định. Request có thể chỉ định pipeline rõ ràng. `index.final_pipeline` chạy như pipeline cuối theo cấu hình index và không thể bị request bỏ qua bằng cách chọn pipeline khác.

Khi debug, kiểm tra pipeline nào thực sự chạy và thứ tự pipeline. Tránh vô tình chạy cùng một bước chuẩn hóa hai lần giữa default, request-level và final pipeline.

### 10.2. Bảo toàn payload gốc

Nếu pipeline ghi đè field nguồn trước khi gặp lỗi, thông tin ban đầu có thể khó phục hồi. Với luồng quan trọng, cân nhắc lưu raw payload ở hệ thống nguồn hoặc field riêng được bảo vệ, đồng thời giữ correlation ID để truy vết.

## 11. Quarantine document lỗi

Quarantine là vùng lưu riêng cho document không thể đưa vào index nghiệp vụ ở trạng thái hợp lệ. Mục tiêu là giữ lại payload và thông tin lỗi để người vận hành có thể sửa, phân tích hoặc replay sau này.

Có hai cách phổ biến:

1. Pipeline handler đổi target index sang quarantine khi ingest processor thất bại.
2. Ứng dụng đọc Bulk item failure rồi ghi record lỗi vào DLQ riêng.

Hai cách có thể phối hợp. Cách thứ hai bao phủ cả lỗi xảy ra sau ingest như mapping hoặc shard write.

### 11.1. Route từ pipeline-level on_failure

Ví dụ pipeline ghi nhận lỗi và đổi target index:

```http
PUT _ingest/pipeline/orders-route-failure
{
  "processors": [
    {
      "date": {
        "tag": "parse-order-date",
        "field": "created_at",
        "formats": ["ISO8601"]
      }
    },
    {
      "convert": {
        "tag": "convert-order-total",
        "field": "total",
        "type": "double"
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "field": "ingest.original_index",
        "value": "{{{_index}}}"
      }
    },
    {
      "set": {
        "field": "ingest.failure.message",
        "value": "{{ _ingest.on_failure_message }}"
      }
    },
    {
      "set": {
        "field": "ingest.failure.processor",
        "value": "{{ _ingest.on_failure_processor_type }}"
      }
    },
    {
      "set": {
        "field": "ingest.failure.tag",
        "value": "{{ _ingest.on_failure_processor_tag }}"
      }
    },
    {
      "set": {
        "field": "ingest.failure.pipeline",
        "value": "{{ _ingest.on_failure_pipeline }}"
      }
    },
    {
      "set": {
        "field": "_index",
        "value": "orders-quarantine"
      }
    }
  ]
}
```

Khi processor thất bại và handler hoàn tất, document được chuyển tới index quarantine theo target index đã đặt. Tạo trước `orders-quarantine` với mapping phù hợp và cấp quyền ghi cho ingest role. Kiểm thử hành vi đổi `_index` trên đúng phiên bản cluster và pipeline chain của hệ thống.

### 11.2. Quarantine index cần mapping riêng

Quarantine thường cần giữ payload không đồng nhất. Có thể dùng mapping có kiểm soát:

```http
PUT /orders-quarantine
{
  "mappings": {
    "dynamic": true,
    "properties": {
      "ingest": {
        "properties": {
          "original_index": { "type": "keyword" },
          "failure": {
            "properties": {
              "message": { "type": "text" },
              "processor": { "type": "keyword" },
              "tag": { "type": "keyword" },
              "pipeline": { "type": "keyword" }
            }
          }
        }
      },
      "source_event_id": { "type": "keyword" },
      "correlation_id": { "type": "keyword" },
      "failed_at": { "type": "date" }
    }
  }
}
```

Với payload tùy ý, cân nhắc giữ raw payload dưới một object có mapping phù hợp hoặc lưu ở durable object storage và chỉ lưu reference. Tránh để document lỗi tạo hàng nghìn field động không kiểm soát.

### 11.3. Giới hạn của pipeline quarantine

Pipeline quarantine chỉ xử lý được lỗi đã đi vào handler. Nếu handler thất bại, mapping của quarantine index không tương thích, hoặc shard quarantine không ghi được, item vẫn thất bại. Ứng dụng phải kiểm tra Bulk response và có DLQ bền vững ở ngoài luồng ghi chính cho trường hợp đó.

## 12. Dead-letter queue ở tầng ứng dụng

DLQ là nơi lưu lại item không thể xử lý thành công để sửa và phát lại sau. DLQ có thể là một index riêng, message broker, database hoặc object storage. Chọn nơi lưu dựa trên độ bền, dung lượng, khả năng replay và quyền truy cập.

Một DLQ record nên có:

| Field | Ý nghĩa |
|---|---|
| `source_system` | Hệ thống phát sinh |
| `source_event_id` | ID ổn định của event gốc |
| `target_index` | Index dự kiến ghi |
| `document_id` | ID document |
| `raw_payload` hoặc `payload_ref` | Payload gốc hoặc reference |
| `pipeline_id` | Pipeline được gọi |
| `pipeline_version` | Version/revision logic ingest |
| `error_type` | Loại lỗi |
| `error_reason` | Thông tin lỗi đã được lọc dữ liệu nhạy cảm |
| `http_status` | Status của item nếu có |
| `attempt_count` | Số lần thử |
| `first_failed_at` | Thời điểm lỗi đầu tiên |
| `last_attempt_at` | Lần thử gần nhất |
| `correlation_id` | ID truy vết end-to-end |
| `state` | pending, retrying, resolved hoặc discarded |

DLQ phải đủ thông tin để tái tạo request, nhưng không được biến thành nơi lưu trữ secret hoặc dữ liệu nhạy cảm không cần thiết.

### 12.1. Tại sao cần DLQ ở ứng dụng?

Pipeline-level on_failure có thể xử lý lỗi processor rồi ghi vào quarantine. Nhưng mapping error, shard error, timeout hoặc lỗi khi ghi chính quarantine index có thể xảy ra sau đó. Ứng dụng nhìn thấy các lỗi item này qua Bulk response.

DLQ ở ứng dụng là nơi cuối cùng bảo đảm item thất bại không bị mất khi request nguồn đã được xác nhận xử lý.

### 12.2. Quy trình xử lý

```text
Bulk request
    |
    v
Đọc response từng item
    |
    +----------------------+
    |                      |
    v                      v
Item thành công       Item thất bại
    |                      |
    v                      v
ACK source         Phân loại error
                           |
              +------------+-----------+
              |                        |
              v                        v
        Retryable                 Permanent
              |                        |
              v                        v
       Retry có giới hạn          Ghi DLQ
              |                        |
              v                        v
        Thành công?                Review/fix
              |                        |
              v                        v
          ACK source                 Replay
```

Không ACK hoặc xóa message nguồn trước khi biết item đã được index thành công hoặc đã được lưu bền vững vào DLQ.

## 13. Phân loại lỗi và chính sách retry

Không phải lỗi nào cũng nên retry.

| Nhóm lỗi | Ví dụ | Hành động |
|---|---|---|
| Dữ liệu không hợp lệ | Ngày sai format, số không parse được, thiếu field bắt buộc | Không retry nguyên trạng; quarantine/DLQ và sửa dữ liệu |
| Pipeline definition | Processor sai cấu hình, pipeline không tồn tại | Dừng retry, sửa cấu hình rồi replay |
| Mapping conflict | Chuỗi không phù hợp kiểu field hoặc object/scalar conflict | Sửa mapping hoặc transform, rồi replay |
| Tạm thời ở cluster | Rejected execution, shard relocation, node unavailable | Retry có backoff và giới hạn |
| Hạ tầng/network | Timeout, connection reset, gateway unavailable | Retry idempotent; xác định kết quả có thể đã commit hay chưa |
| Quota/resource | Disk watermark, circuit breaker, thread pool queue đầy | Giảm tốc độ, xử lý nguyên nhân rồi retry |
| Authorization | Credential hết hạn hoặc thiếu quyền | Sửa credential/role; không retry liên tục khi chưa đổi điều kiện |

### 13.1. Exponential backoff và jitter

Một chính sách retry thường dùng:

```text
delay = min(max_delay, base_delay * 2^attempt) + random_jitter
```

Ví dụ: tăng dần khoảng chờ 1s, 2s, 4s, 8s rồi giới hạn ở mức tối đa. Jitter giúp nhiều worker không cùng retry tại một thời điểm sau khi cluster phục hồi.

Giới hạn số lần retry và thời gian giữ message. Khi vượt ngưỡng, chuyển DLQ để người vận hành xem xét.

### 13.2. Không retry lỗi dữ liệu vô hạn

Nếu `created_at` chứa `yesterday-ish` nhưng pipeline chỉ chấp nhận ISO8601, retry cùng payload sẽ thất bại lặp lại. Cần sửa dữ liệu hoặc thay logic parser trước khi replay.

### 13.3. Xử lý timeout không rõ kết quả

Khi client timeout, server có thể đã ghi document nhưng response bị mất. Nếu retry bằng ID ngẫu nhiên, có thể tạo duplicate. Dùng ID ổn định từ nguồn hoặc idempotency key; chọn thao tác index/create phù hợp semantics nghiệp vụ.

## 14. Bulk API: phải kiểm tra từng item

Bulk API xử lý nhiều thao tác trong một request. Một số item có thể thành công trong khi item khác thất bại. HTTP status của toàn request không đủ để kết luận tất cả item thành công.

Ví dụ:

```http
POST /_bulk?pipeline=orders-normalize
{"index":{"_index":"orders","_id":"o-100"}}
{"order_id":"o-100","created_at":"2026-05-10T10:00:00Z","total":"125000.50"}
{"index":{"_index":"orders","_id":"o-101"}}
{"order_id":"o-101","created_at":"not-a-date","total":"unknown"}
{"index":{"_index":"orders","_id":"o-102"}}
{"order_id":"o-102","created_at":"2026-05-11T10:00:00Z","total":"500.00"}
```

Đọc response:

- Trường top-level `errors` cho biết có ít nhất một item thất bại.
- Mảng `items` có kết quả theo từng thao tác.
- Mỗi item có status, index, ID và error nếu thất bại.
- Một item được pipeline-level on_failure đánh dấu rồi index vào quarantine có thể vẫn là item thành công về mặt ghi; cần kiểm tra field trạng thái hoặc target index để phân biệt dữ liệu nghiệp vụ và quarantine.

### 14.1. Ví dụ phân loại response

| Item | Kết quả | Hành động |
|---|---|---|
| `o-100` | Ghi vào orders thành công | ACK |
| `o-101` | Processor failure không được handler xử lý | Lưu DLQ, sửa payload/pipeline |
| `o-102` | Ghi thành công | ACK |

Nếu pipeline route `o-101` sang quarantine và thao tác ghi quarantine thành công, response item có thể báo thành công. Ứng dụng vẫn phải đọc metadata trạng thái hoặc index đích để ghi nhận đây là document lỗi đã được cách ly.

### 14.2. Không chỉ kiểm tra errors

Khi `errors` là true, duyệt từng item để biết item nào lỗi. Không gửi lại toàn bộ Bulk request theo cách mù quáng; những item đã thành công có thể bị ghi lại hoặc tạo side effect lần nữa.

Khi `errors` là false, vẫn nên kiểm tra trạng thái nghiệp vụ nếu pipeline có chiến lược mark-and-continue hoặc quarantine routing.

## 15. Tích hợp Java API Client

Java API Client trả về Bulk response có cờ lỗi tổng thể và danh sách item. Ứng dụng cần giữ mapping giữa ID nguồn và payload để có thể ghi DLQ đúng document.

Ví dụ:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.BulkResponse;
import java.io.IOException;
import java.util.List;
import java.util.Map;

public class OrderIngestService {
    private final ElasticsearchClient client;
    private final FailedDocumentStore failedDocumentStore;

    public OrderIngestService(
            ElasticsearchClient client,
            FailedDocumentStore failedDocumentStore) {
        this.client = client;
        this.failedDocumentStore = failedDocumentStore;
    }

    public void ingest(
            List<OrderEvent> events,
            Map<String, OrderEvent> payloadById) throws IOException {

        BulkResponse response = client.bulk(b -> {
            b.pipeline("orders-normalize");
            for (OrderEvent event : events) {
                b.operations(op -> op.index(index -> index
                    .index("orders")
                    .id(event.id())
                    .document(event)
                ));
            }
            return b;
        });

        if (response.errors()) {
            for (var item : response.items()) {
                if (item.error() != null) {
                    OrderEvent original = payloadById.get(item.id());
                    failedDocumentStore.store(
                        item.id(),
                        item.index(),
                        item.status(),
                        item.error().type(),
                        item.error().reason(),
                        original
                    );
                }
            }
        }
    }
}
```

Đây là ví dụ minh họa luồng bulk. Với batch nhiều event, tạo operations từ toàn bộ batch và giữ map ID → payload gốc. Bảo đảm thao tác ghi DLQ là durable trước khi ACK message nguồn. Nếu DLQ cũng lỗi, giữ message ở nguồn hoặc chuyển sang cơ chế lưu bền khác; không bỏ payload.

### 15.1. Phân biệt lỗi đã quarantine và lỗi item thất bại

Nếu pipeline tự route document sang quarantine index, Bulk item có thể thành công vì document đã được ghi vào một index. Ứng dụng cần kiểm tra target index hoặc trạng thái failure đã được gắn để cập nhật số liệu quarantine.

Nếu processor failure không được xử lý, mapping error hoặc shard write error làm item thất bại, lưu item vào DLQ ứng dụng. Không suy ra mọi lỗi từ `response.errors()`; cũng không suy ra mọi item thành công đều là dữ liệu nghiệp vụ hợp lệ.

## 16. Tổ chức Spring service và worker replay

Trong ứng dụng Spring Boot, tách trách nhiệm để luồng ingest và luồng phục hồi có thể kiểm thử độc lập:

- `IngestPipelineService`: chọn pipeline và gửi Index/Bulk request.
- `BulkResponseHandler`: duyệt từng item và phân loại lỗi.
- `FailedDocumentRepository`: lưu DLQ bền vững.
- `RetryPolicy`: quyết định lỗi nào được retry và lịch backoff.
- `ReplayWorker`: đọc DLQ, chạy lại sau khi pipeline/mapping được sửa.
- `IngestMetrics`: ghi metrics và correlation ID.

Ví dụ cấu trúc service:

```java
@Service
public class FailedDocumentReplayService {
    private final FailedDocumentRepository repository;
    private final RetryPolicy retryPolicy;
    private final OrderIngestService ingestService;

    public FailedDocumentReplayService(
            FailedDocumentRepository repository,
            RetryPolicy retryPolicy,
            OrderIngestService ingestService) {
        this.repository = repository;
        this.retryPolicy = retryPolicy;
        this.ingestService = ingestService;
    }

    public void replayPending() {
        for (FailedDocument failed : repository.findPendingBatch()) {
            if (!retryPolicy.canReplay(failed)) {
                repository.markNeedsReview(failed.id());
                continue;
            }

            try {
                ingestService.replay(failed);
                repository.markResolved(failed.id());
            } catch (Exception error) {
                repository.recordAttempt(
                    failed.id(),
                    error.getClass().getSimpleName(),
                    retryPolicy.nextAttemptAt(failed)
                );
            }
        }
    }
}
```

Skeleton này minh họa trách nhiệm. Trong implementation, replay phải cập nhật attempt count theo cách atomic, dùng lease/lock hoặc claim state để nhiều worker không xử lý cùng một record đồng thời. Chỉ đánh dấu resolved sau khi xác nhận item đích thành công hoặc đã được cách ly theo chính sách.

### 16.1. Version hóa pipeline

Pipeline có thể thay đổi sau khi DLQ đã lưu nhiều document. Lưu pipeline ID và version/revision trong DLQ record. Khi replay, quyết định rõ:

- Dùng pipeline hiện tại sau khi đã sửa.
- Dùng pipeline version tương thích với event cũ.
- Chuyển payload qua bước migration trước khi replay.

Không replay tự động toàn bộ DLQ bằng pipeline mới nếu schema nguồn đã thay đổi mà chưa đánh giá tác động.

### 16.2. Idempotency và duplicate

Dùng ID document ổn định hoặc event ID để replay không tạo duplicate. Nếu mỗi lần retry tạo ID mới, cùng một event có thể được index nhiều lần.

Phân biệt `index` và `create`: `index` ghi đè document cùng ID, còn `create` thất bại nếu ID đã tồn tại. Chọn theo semantics nghiệp vụ và xử lý trường hợp timeout không rõ kết quả.

## 17. Quan sát và vận hành ingest failure

Không chỉ đếm số request lỗi. Theo dõi cả tỷ lệ thành công, thời gian xử lý, loại processor lỗi và tuổi của DLQ.

Có thể xem ingest node statistics:

```http
GET _nodes/stats/ingest
```

Thông tin thống kê thường gồm số lần chạy, thời gian xử lý, số đang chạy và số thất bại theo pipeline/processor. Cấu trúc chi tiết tùy phiên bản Elasticsearch.

### 17.1. Metrics nên thu thập

| Metric | Ý nghĩa |
|---|---|
| `ingest_documents_total` | Tổng document gửi ingest |
| `ingest_processor_failures_total` | Số processor failure |
| `ingest_pipeline_failures_total` | Số pipeline failure |
| `ingest_quarantine_total` | Số document được route vào quarantine |
| `bulk_item_failures_total` | Số Bulk item thất bại sau khi xử lý |
| `dlq_pending_total` | Số record đang chờ xử lý |
| `dlq_oldest_age_seconds` | Tuổi của record DLQ cũ nhất |
| `dlq_replay_attempts_total` | Số lần replay |
| `dlq_replay_resolved_total` | Số record đã phục hồi |
| `ingest_latency_seconds` | Thời gian xử lý ingest |

Các metric ví dụ là tên ở tầng ứng dụng, không phải tên metric mặc định của Elasticsearch.

### 17.2. Alert cần thiết

- Tỷ lệ pipeline failure tăng đột ngột.
- Processor cụ thể thất bại liên tục sau khi deploy pipeline mới.
- DLQ pending vượt ngưỡng hoặc oldest age quá cao.
- Quarantine index tăng bất thường.
- Retry rate tăng nhưng resolved rate không tăng.
- Ingest latency hoặc Bulk item rejection tăng.

### 17.3. Log có thể truy vết

Ghi ít nhất:

- Correlation ID và source event ID.
- Document ID và target index.
- Pipeline ID/version.
- Processor type/tag nếu có.
- Error type và error reason đã được làm sạch.
- Attempt count và quyết định retry.

Không log toàn bộ raw payload nếu payload có thông tin cá nhân, bí mật hoặc dữ liệu nghiệp vụ nhạy cảm. Dùng reference tới kho lưu an toàn nếu cần điều tra.

## 18. Bảo mật và quản lý vòng đời quarantine/DLQ

Quarantine index và DLQ thường chứa payload lỗi chưa được chuẩn hóa. Chúng có thể chứa dữ liệu nhạy cảm hoặc dữ liệu chưa qua validation, vì vậy cần bảo vệ như dữ liệu nguồn.

- Chỉ cấp quyền đọc quarantine cho nhóm vận hành được ủy quyền.
- Tách quyền ghi DLQ khỏi quyền đọc DLQ nếu phù hợp.
- Không cấp quyền replay trực tiếp cho người dùng cuối.
- Đặt retention và chính sách xóa rõ ràng.
- Mã hóa dữ liệu theo yêu cầu nền tảng.
- Redact secret và field nhạy cảm khỏi error message.
- Theo dõi ai xem, tải xuống, sửa hoặc replay record.
- Kiểm tra payload trước khi replay vào index nghiệp vụ.

Không dùng quarantine làm kho lưu trữ lâu dài thay thế hệ thống nguồn. Xác định thời hạn xử lý, quy trình giải quyết và quy tắc discard có audit.

## 19. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Pipeline không dừng dù convert thất bại | Processor có `ignore_failure: true` | Kiểm tra xem lỗi có thực sự cần fail hay không; bỏ ignore nếu field bắt buộc. |
| Pipeline-level on_failure không chạy | Processor đã được ignore hoặc xử lý bằng handler cục bộ | Kiểm tra cấu hình ở đúng processor và thứ tự pipeline. |
| Document được index nhưng thiếu field | Handler đánh dấu rồi tiếp tục, hoặc lỗi bị ignore | Định nghĩa trạng thái quarantine/review và lọc khỏi truy vấn nghiệp vụ. |
| Error message không được lưu | Không copy `_ingest` metadata vào field document | Dùng `set` trong handler để lưu metadata cần thiết. |
| on_failure handler cũng thất bại | Handler phụ thuộc field thiếu hoặc processor phức tạp | Rút gọn handler, dùng field ổn định và test riêng. |
| Mapping error không vào pipeline on_failure | Mapping chạy sau ingest | Đọc Bulk item error và xử lý ở application DLQ. |
| Bulk HTTP thành công nhưng có item lỗi | Bulk xử lý từng operation độc lập | Kiểm tra top-level `errors` và từng `items`. |
| Replay tạo duplicate | ID mới được tạo mỗi lần retry | Dùng event ID/document ID ổn định và thao tác idempotent. |
| DLQ tăng liên tục | Lỗi dữ liệu cố định hoặc pipeline version sai | Phân loại permanent/transient, sửa nguyên nhân trước replay. |
| Quarantine index cũng thất bại | Mapping, permission hoặc shard của quarantine có vấn đề | Tạo mapping/permission trước, kiểm tra response và có DLQ bền khác. |
| Retry gây quá tải cluster | Nhiều worker retry cùng lúc | Exponential backoff, jitter, giới hạn concurrency và batch size. |
| Error log chứa dữ liệu nhạy cảm | Log nguyên payload hoặc error message | Redact field, hạn chế quyền và dùng payload reference an toàn. |

## 20. Checklist trước khi phát hành pipeline

**Thiết kế xử lý lỗi**

- Processor nào được phép ignore?
- Processor nào cần handler cục bộ?
- Pipeline có catch-all on_failure không?
- Handler có thể thất bại không?
- Có giữ được raw payload/correlation ID?
- Document mark-and-continue có bị truy vấn như dữ liệu hợp lệ không?

**Kiểm thử**

- Đã simulate input hợp lệ và input sai?
- Đã bật verbose để kiểm tra từng processor?
- Đã kiểm thử processor-level và pipeline-level on_failure?
- Đã test handler failure?
- Đã integration test mapping và shard write?
- Đã test Bulk request có cả item thành công và thất bại?

**Quarantine/DLQ**

- Quarantine index có mapping và permission phù hợp?
- DLQ có giữ payload/reference, error type, pipeline version và correlation ID?
- Có retry limit, backoff và jitter?
- Replay có idempotent?
- Có xử lý khi DLQ store bị lỗi?
- Có trạng thái pending/retrying/resolved/discarded?

**Vận hành và bảo mật**

- Có metrics processor/pipeline failure?
- Có alert DLQ backlog và oldest age?
- Payload lỗi có thể chứa secret/PII không?
- Quyền đọc và replay có được giới hạn?
- Có retention, audit và quy trình discard?

## 21. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — So sánh ignore_failure và on_failure

Tạo pipeline convert `quantity` sang integer. Gửi ba document: giá trị hợp lệ, field thiếu và giá trị không thể convert. Chạy ba biến thể:

1. Không cấu hình handler.
2. Dùng `ignore_failure`.
3. Dùng processor-level `on_failure`.

So sánh kết quả simulate và giải thích field nào được giữ lại.

### Bài tập 2 — Pipeline-level error handler

Tạo pipeline parse `created_at` và convert `total`. Cố ý làm sai từng field. Ghi `ingest.error.message`, processor type/tag và pipeline name. Xác định lỗi nào đã được handler cục bộ xử lý và lỗi nào đi tới pipeline handler.

### Bài tập 3 — Quarantine route

Tạo index quarantine có mapping phù hợp. Dùng pipeline-level on_failure để ghi metadata và đổi `_index`. Xác nhận document lỗi được ghi vào quarantine, còn document hợp lệ đi vào index chính.

### Bài tập 4 — Bulk item failures

Gửi một Bulk request có ba item: một thành công, một lỗi ingest chưa xử lý và một lỗi mapping. Đọc từng item response và lưu hai item lỗi vào DLQ. Không replay item đã thành công.

### Bài tập 5 — Retry và idempotency

Mô phỏng một lỗi tạm thời và một lỗi dữ liệu cố định. Thiết kế backoff có jitter, retry limit và trạng thái DLQ. Replay bằng ID ổn định, sau đó chứng minh không tạo duplicate.

### Bài tập 6 — Monitoring

Thu thập ingest node stats, số quarantine, DLQ pending và oldest age. Tạo cảnh báo khi pipeline failure tăng hoặc DLQ tồn đọng quá lâu.

### Câu hỏi

1. `ignore_failure` khác processor-level `on_failure` thế nào?
2. Pipeline-level `on_failure` bắt những lỗi nào?
3. Vì sao mapping error không được ingest `on_failure` bắt?
4. Khi nào nên mark-and-continue?
5. Vì sao handler cần đơn giản và ít phụ thuộc input?
6. Các trường metadata `_ingest.on_failure_*` có tự được lưu vào document không?
7. Simulate API khác integration test ghi index thật ở điểm nào?
8. Vì sao phải đọc từng Bulk item?
9. Khi nào route document vào quarantine index?
10. DLQ cần giữ những metadata nào để replay?
11. Lỗi nào không nên retry nguyên trạng?
12. Exponential backoff và jitter giải quyết vấn đề gì?
13. Vì sao cần ID ổn định khi replay?
14. Quarantine/DLQ cần bảo vệ như thế nào?

## 22. Tài liệu tham khảo chính thức

- [Ingest pipelines](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines): cấu trúc và cách vận hành pipeline.
- [Handling pipeline failures](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines#handling-pipeline-failures): `ignore_failure` và `on_failure`.
- [Simulate pipeline API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-simulate): mô phỏng pipeline.
- [Put pipeline API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-put-pipeline): tạo và cập nhật pipeline.
- [Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk): xử lý nhiều thao tác và đọc item response.
- [Ingest node stats](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats): theo dõi thống kê node, bao gồm ingest.
- [Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java): tích hợp Bulk API từ Java.

**Ghi nhớ:** `ignore_failure` bỏ qua lỗi của một processor; processor-level `on_failure` xử lý lỗi ngay tại chỗ; pipeline-level `on_failure` bắt lỗi processor chưa được xử lý. Ingest handler không bắt mapping hoặc shard-write failure, vì vậy phải đọc từng Bulk item. Giữ payload gốc, ghi metadata lỗi, quarantine hoặc DLQ theo chính sách, retry có giới hạn với backoff và jitter, dùng ID ổn định khi replay và bảo vệ DLQ như dữ liệu nguồn.
