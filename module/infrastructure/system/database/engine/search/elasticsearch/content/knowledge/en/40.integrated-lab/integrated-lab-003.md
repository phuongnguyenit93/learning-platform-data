# Thiết kế index cho nhật ký với ingest pipeline và data stream

Nhật ký ứng dụng thường được phát liên tục, có cấu trúc tương đối ổn định nhưng chứa nhiều giá trị thay đổi theo thời gian như timestamp, request path, HTTP status, client IP và thời gian xử lý. Nếu index trực tiếp từng dòng log mà không chuẩn hóa, dữ liệu có thể bị sai kiểu, thiếu timestamp, phát sinh mapping không kiểm soát hoặc khó truy vấn xuyên nhiều ngày.

Trong bài thực hành này, chúng ta xây dựng một luồng ingest log truy cập web bằng Elasticsearch Data Stream. Ingest pipeline sẽ phân tích dòng log, chuyển timestamp, tạo các field phục vụ tìm kiếm; composable index template định nghĩa mapping và gắn pipeline mặc định; ILM tự động rollover và xóa dữ liệu hết hạn. Cuối bài, chúng ta kiểm tra ingest, truy vấn, rollover, lỗi parse và các nguyên tắc vận hành.

## 1. Mục tiêu và kiến trúc bài lab

Sau khi hoàn thành, bạn có thể:

- Chọn tên data stream theo quy ước `logs-<dataset>-<namespace>`.
- Tạo ingest pipeline để parse access log và chuẩn hóa dữ liệu.
- Tạo composable index template cho data stream với mapping có kiểu rõ ràng.
- Gắn default ingest pipeline và lifecycle policy vào template.
- Tạo data stream, gửi log đơn lẻ và theo Bulk API.
- Truy vấn log theo thời gian, HTTP status, service và địa chỉ IP.
- Kiểm tra lỗi parse, rollover và retention.
- Hiểu giới hạn append-only của data stream và cách xử lý event sửa/xóa.

Kiến trúc luồng dữ liệu:

```mermaid
flowchart LR
    A[Web application] --> B[Raw access log]
    B --> C[Elasticsearch ingest pipeline]
    C --> D[Data stream: logs-app.access-prod]
    D --> E[Backing indices]
    E --> F[ILM rollover and retention]
    D --> G[Search and aggregation]
```

Data stream `logs-app.access-prod` có `type=logs`, `dataset=app.access` và `namespace=prod`. Có thể tạo stream tương tự cho `dev`, `staging` hoặc dataset khác mà vẫn dùng chung quy ước mapping khi phù hợp.

Bài lab dùng API của Elasticsearch và một ví dụ access log dạng Apache/Nginx. Các endpoint và cú pháp có thể khác đôi chút theo phiên bản; hãy dùng cùng một phiên bản Elasticsearch trong suốt lab và đối chiếu tài liệu đúng phiên bản khi triển khai production.

## 2. Chuẩn bị môi trường và dữ liệu đầu vào

Bạn cần một cluster Elasticsearch đang hoạt động, có quyền tạo ingest pipeline, index template, ILM policy và data stream. Trong môi trường production, các quyền này nên được cấp riêng cho tài khoản triển khai; tài khoản ingest runtime chỉ cần quyền ghi vào data stream.

Kiểm tra phiên bản và cluster health:

```http
GET /
GET /_cluster/health?pretty
GET /_cat/nodes?v
```

Nên dùng cluster có ít nhất một data node để chạy lab cơ bản. Nếu muốn thử replica allocation và node failure, cần nhiều data node phù hợp. Không cần tạo index thủ công vì data stream sẽ tạo backing index đầu tiên khi được khởi tạo.

### Quy ước dữ liệu

Ví dụ log đầu vào:

```text
203.0.113.10 - - [29/Nov/2026:10:30:00 +0700] "GET /products/1007 HTTP/1.1" 200 1520 12
```

Các thành phần theo thứ tự:

| Thành phần | Giá trị ví dụ | Field sau ingest |
|---|---|---|
| Địa chỉ client | `203.0.113.10` | `source.ip` |
| Thời gian request | `29/Nov/2026:10:30:00 +0700` | `@timestamp` |
| HTTP method | `GET` | `http.request.method` |
| Request path | `/products/1007` | `url.original` |
| HTTP version | `1.1` | `http.version` |
| Status code | `200` | `http.response.status_code` |
| Response bytes | `1520` | `http.response.body.bytes` |
| Thời gian xử lý (ms) | `12` | `event.duration_ms` |

Chúng ta giữ nguyên dòng đầu vào trong field `message` để có thể điều tra khi parse thất bại. Pipeline sẽ tạo thêm field có kiểu phù hợp cho truy vấn và aggregation.

## 3. Tạo ILM policy cho rollover và retention

Log thường tăng liên tục, vì vậy không nên lưu toàn bộ dữ liệu trong một index duy nhất. Data stream quản lý các backing index và có thể rollover khi đạt ngưỡng dung lượng hoặc tuổi. Index Lifecycle Management (ILM) giúp tự động rollover và xóa backing index hết hạn.

Tạo policy với ví dụ: rollover khi primary shard đạt 30 GB hoặc index đạt 1 ngày; xóa sau 30 ngày kể từ thời điểm index vào phase delete.

```http
PUT /_ilm/policy/logs-app-retention
Content-Type: application/json

{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "30gb",
            "max_age": "1d"
          }
        }
      },
      "delete": {
        "min_age": "30d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
```

Đây là chính sách minh họa. Ngưỡng thực tế phải dựa trên tốc độ ingest, kích thước document, số primary shard, dung lượng lưu trữ, yêu cầu truy vấn và retention nghiệp vụ. `max_primary_shard_size` là ngưỡng của từng primary shard, không phải tổng dung lượng toàn data stream. Phase delete sẽ xóa backing index theo vòng đời của nó; hãy xác nhận cách tính tuổi và yêu cầu lưu trữ trước khi áp dụng.

Kiểm tra policy:

```http
GET /_ilm/policy/logs-app-retention
```

Nếu môi trường chưa bật ILM hoặc phiên bản không hỗ trợ cấu hình đang dùng, điều chỉnh policy theo khả năng phiên bản. Không gắn policy chưa tồn tại vào template trong một môi trường triển khai có kiểm soát.

## 4. Tạo ingest pipeline để parse access log

Ingest pipeline chạy các processor trên document trước khi document được lập chỉ mục. Pipeline dưới đây gắn metadata chuẩn, dùng Grok phân tích chuỗi log, chuyển timestamp sang `@timestamp`, và gắn tag khi parse lỗi.

```http
PUT /_ingest/pipeline/logs-app-access-v1
Content-Type: application/json

{
  "description": "Parse web access logs for the app.access data stream",
  "processors": [
    {
      "set": {
        "field": "event.dataset",
        "value": "app.access"
      }
    },
    {
      "set": {
        "field": "event.kind",
        "value": "event"
      }
    },
    {
      "set": {
        "field": "event.category",
        "value": ["web"]
      }
    },
    {
      "set": {
        "field": "service.name",
        "value": "storefront",
        "override": false
      }
    },
    {
      "grok": {
        "field": "message",
        "patterns": [
          "%{IP:source.ip} - - \\[%{HTTPDATE:log.timestamp}\\] \"%{WORD:http.request.method} %{URIPATHPARAM:url.original} HTTP/%{NUMBER:http.version}\" %{NUMBER:http.response.status_code:long} (?:%{NUMBER:http.response.body.bytes:long}|-) %{NUMBER:event.duration_ms:long}"
        ],
        "ignore_missing": true,
        "on_failure": [
          {
            "append": {
              "field": "tags",
              "value": "_grokparsefailure"
            }
          },
          {
            "set": {
              "field": "error.message",
              "value": "{{ _ingest.on_failure_message }}"
            }
          }
        ]
      }
    },
    {
      "date": {
        "if": "ctx.log != null && ctx.log.timestamp != null",
        "field": "log.timestamp",
        "target_field": "@timestamp",
        "formats": ["dd/MMM/yyyy:HH:mm:ss Z"],
        "locale": "ENGLISH",
        "timezone": "UTC",
        "on_failure": [
          {
            "append": {
              "field": "tags",
              "value": "_dateparsefailure"
            }
          },
          {
            "set": {
              "field": "error.message",
              "value": "{{ _ingest.on_failure_message }}"
            }
          }
        ]
      }
    },
    {
      "remove": {
        "field": "log.timestamp",
        "ignore_missing": true
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "field": "error.message",
        "value": "{{ _ingest.on_failure_message }}"
      }
    },
    {
      "append": {
        "field": "tags",
        "value": "_ingest_failure"
      }
    }
  ]
}
```

Pipeline có các điểm đáng chú ý:

- `event.dataset`, `event.kind`, `event.category` và `service.name` tạo metadata nhất quán cho log.
- Grok chuyển chuỗi `message` thành các field có cấu trúc. Các hậu tố `:long` yêu cầu chuyển status, bytes và duration thành số nguyên.
- Date processor đọc timezone có trong chuỗi log và ghi thời gian chuẩn vào `@timestamp`.
- `on_failure` giữ lại document và gắn tag lỗi để có thể tìm kiếm, điều tra. Trong production, có thể chọn chính sách nghiêm ngặt hơn như đưa document lỗi vào DLQ ở tầng consumer.
- Field `event.duration_ms` là field tùy chỉnh theo đơn vị millisecond. Không gán trực tiếp nó vào ECS `event.duration`, vốn biểu diễn nanosecond.

Nếu log thực tế có format khác, hãy tạo Grok pattern phù hợp và kiểm thử trên mẫu đại diện. Không dùng một pattern giả định cho mọi ứng dụng. Có thể thêm nhiều pattern theo thứ tự, hoặc dùng `dissect` khi log có cấu trúc phân tách ổn định và cần hiệu năng parse tốt hơn.

### Kiểm thử pipeline trước khi tạo data stream

Dùng `_simulate` để xem document sau xử lý:

```http
POST /_ingest/pipeline/logs-app-access-v1/_simulate
Content-Type: application/json

{
  "docs": [
    {
      "_source": {
        "@timestamp": "2026-11-29T03:30:00Z",
        "message": "203.0.113.10 - - [29/Nov/2026:10:30:00 +0700] \"GET /products/1007 HTTP/1.1\" 200 1520 12"
      }
    },
    {
      "_source": {
        "@timestamp": "2026-11-29T03:31:00Z",
        "message": "not a valid access log"
      }
    }
  ]
}
```

Document đầu tiên cần tạo được `source.ip`, `http.request.method`, `url.original`, `http.response.status_code`, `http.response.body.bytes`, `event.duration_ms` và timestamp đã parse. Document thứ hai cần giữ `message` và có tag `_grokparsefailure`. Nếu output không như mong đợi, sửa pipeline trước khi đưa dữ liệu vào stream.

## 5. Tạo composable index template cho data stream

Data stream cần một index template có `data_stream` object và mapping cho field `@timestamp`. Template cũng là nơi gắn default pipeline, ILM policy và các settings dùng chung cho backing index.

Tạo template:

```http
PUT /_index_template/logs-app-access-template
Content-Type: application/json

{
  "index_patterns": ["logs-app.access-*"],
  "priority": 500,
  "data_stream": {},
  "template": {
    "settings": {
      "index.default_pipeline": "logs-app-access-v1",
      "index.lifecycle.name": "logs-app-retention",
      "number_of_shards": 1,
      "number_of_replicas": 1
    },
    "mappings": {
      "dynamic": false,
      "_meta": {
        "schema_version": 1,
        "owner": "application-platform"
      },
      "properties": {
        "@timestamp": { "type": "date" },
        "message": { "type": "match_only_text" },
        "event": {
          "properties": {
            "id": { "type": "keyword" },
            "kind": { "type": "keyword" },
            "dataset": { "type": "keyword" },
            "category": { "type": "keyword" },
            "type": { "type": "keyword" },
            "duration_ms": { "type": "long" }
          }
        },
        "service": {
          "properties": {
            "name": { "type": "keyword" },
            "version": { "type": "keyword" },
            "environment": { "type": "keyword" }
          }
        },
        "source": {
          "properties": {
            "ip": { "type": "ip" }
          }
        },
        "http": {
          "properties": {
            "version": { "type": "keyword" },
            "request": {
              "properties": {
                "method": { "type": "keyword" }
              }
            },
            "response": {
              "properties": {
                "status_code": { "type": "short" },
                "body": {
                  "properties": {
                    "bytes": { "type": "long" }
                  }
                }
              }
            }
          }
        },
        "url": {
          "properties": {
            "original": { "type": "keyword", "ignore_above": 2048 }
          }
        },
        "log": {
          "properties": {
            "level": { "type": "keyword" }
          }
        },
        "error": {
          "properties": {
            "message": { "type": "match_only_text" }
          }
        },
        "tags": { "type": "keyword" },
        "labels": { "type": "flattened" },
        "tenant": {
          "properties": {
            "id": { "type": "keyword" }
          }
        },
        "host": {
          "properties": {
            "name": { "type": "keyword" }
          }
        }
      }
    }
  }
}
```

`dynamic: false` ngăn field ngoài hợp đồng tự động tạo mapping mới. Các field chưa khai báo vẫn có thể còn trong `_source`, nhưng không được lập chỉ mục để truy vấn. `labels` dùng `flattened` cho metadata linh hoạt, tránh tạo hàng nghìn mapping con khi tên label thay đổi.

`number_of_shards` và `number_of_replicas` ở đây là ví dụ cho lab. Chọn số primary shard dựa trên lượng dữ liệu và kích thước shard dự kiến; replica phụ thuộc yêu cầu availability và số data node. Không nên tạo quá nhiều shard nhỏ.

Priority `500` giúp template ứng dụng cụ thể được ưu tiên so với nhiều template tổng quát có priority thấp hơn. Trước khi triển khai, kiểm tra các index template hiện có để tránh pattern overlap ngoài dự kiến:

```http
GET /_index_template/logs-app-access-template
POST /_index_template/_simulate_index/logs-app.access-prod
```

Simulation cần cho thấy template mong muốn được chọn, mapping có `@timestamp` và setting pipeline/ILM đúng. Nếu template khác có priority cao hơn hoặc component template xung đột, điều chỉnh pattern/priority trước khi tạo data stream.

## 6. Tạo data stream và kiểm tra backing index

Sau khi policy, pipeline và template đã tồn tại, tạo data stream:

```http
PUT /_data_stream/logs-app.access-prod
```

Kiểm tra:

```http
GET /_data_stream/logs-app.access-prod
GET /_cat/indices/.ds-logs-app.access-prod-*?v
GET /_ilm/explain/.ds-logs-app.access-prod-*
```

Elasticsearch tạo backing index đầu tiên với tên nội bộ có dạng `.ds-<data-stream-name>-<date>-000001`. Không ghi trực tiếp vào backing index trong ứng dụng; hãy ghi qua tên data stream. Rollover sẽ tạo backing index tiếp theo và data stream tự trỏ thao tác ghi đến write index hiện tại.

Data stream yêu cầu document có `@timestamp` hợp lệ. Trong bài lab, pipeline sẽ chuyển timestamp từ log sang field này; request mẫu vẫn gửi một timestamp dự phòng để bảo đảm document có giá trị nếu parse không thành công. Với dữ liệu production, cần quyết định rõ cách xử lý event thiếu hoặc timestamp không hợp lệ: cách ly vào DLQ, dùng timestamp nhận ingest kèm tag lỗi, hoặc từ chối message. Không âm thầm thay timestamp sai bằng thời gian hiện tại nếu điều đó làm sai ý nghĩa dữ liệu.

## 7. Gửi log vào data stream

Gửi một document:

```http
POST /logs-app.access-prod/_doc
Content-Type: application/json

{
  "@timestamp": "2026-11-29T03:30:00Z",
  "event": {
    "id": "evt-000001"
  },
  "service": {
    "name": "storefront",
    "version": "2.4.1",
    "environment": "prod"
  },
  "tenant": {
    "id": "tenant-7"
  },
  "message": "203.0.113.10 - - [29/Nov/2026:10:30:00 +0700] \"GET /products/1007 HTTP/1.1\" 200 1520 12"
}
```

Data stream được thiết kế cho dữ liệu append-only. `POST /<data-stream>/_doc` tạo event mới; không dùng data stream như một index trạng thái cần cập nhật document thường xuyên. Nếu log có correction, hãy phát một event hiệu chỉnh mới với ID và thời gian nghiệp vụ rõ ràng. Nếu bắt buộc sửa hoặc xóa document cũ, cần thao tác trên backing index theo quy trình quản trị được kiểm soát và tài liệu phiên bản tương ứng.

### Gửi nhiều log bằng Bulk API

```http
POST /logs-app.access-prod/_bulk
Content-Type: application/x-ndjson

{"create":{}}
{"@timestamp":"2026-11-29T03:31:00Z","event":{"id":"evt-000002"},"service":{"name":"storefront"},"message":"198.51.100.22 - - [29/Nov/2026:10:31:00 +0700] \"GET /health HTTP/1.1\" 200 64 3"}
{"create":{}}
{"@timestamp":"2026-11-29T03:32:00Z","event":{"id":"evt-000003"},"service":{"name":"storefront"},"message":"192.0.2.40 - - [29/Nov/2026:10:32:00 +0700] \"POST /checkout HTTP/1.1\" 503 128 250"}
```

Bulk body phải kết thúc bằng newline. Với data stream, thao tác Bulk phải dùng action `create`. Đọc `errors` và response của từng item; một request HTTP thành công vẫn có thể chứa item lỗi do mapping, pipeline hoặc shard availability.

### Kiểm tra kết quả ingest

```http
GET /logs-app.access-prod/_search
Content-Type: application/json

{
  "size": 10,
  "sort": [
    { "@timestamp": "desc" }
  ],
  "query": {
    "match_all": {}
  }
}
```

Kiểm tra `_source` có các field parse đúng và mapping không có field ngoài ý muốn. Nếu vừa ghi xong nhưng search chưa thấy document, xét refresh interval trước khi kết luận ingest thất bại.

## 8. Truy vấn log và aggregation

Khi dữ liệu đã được chuẩn hóa, có thể lọc theo thời gian, dataset, status code, service và tenant.

### Tìm lỗi HTTP 5xx trong 15 phút gần nhất

```http
GET /logs-app.access-prod/_search
Content-Type: application/json

{
  "size": 50,
  "query": {
    "bool": {
      "filter": [
        { "term": { "event.dataset": "app.access" } },
        { "term": { "service.name": "storefront" } },
        { "range": { "@timestamp": { "gte": "now-15m" } } },
        { "range": { "http.response.status_code": { "gte": 500 } } }
      ]
    }
  },
  "sort": [
    { "@timestamp": "desc" }
  ]
}
```

Các điều kiện trong `filter` không cần tính relevance score, phù hợp với dashboard và truy vấn giám sát.

### Đếm request theo HTTP status

```http
GET /logs-app.access-prod/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "range": {
      "@timestamp": {
        "gte": "now-24h"
      }
    }
  },
  "aggs": {
    "requests_by_status": {
      "terms": {
        "field": "http.response.status_code",
        "size": 20
      }
    },
    "avg_duration_ms": {
      "avg": {
        "field": "event.duration_ms"
      }
    },
    "bytes_by_service": {
      "terms": {
        "field": "service.name"
      },
      "aggs": {
        "total_response_bytes": {
          "sum": {
            "field": "http.response.body.bytes"
          }
        }
      }
    }
  }
}
```

### Kiểm tra parse failure

```http
GET /logs-app.access-prod/_search
Content-Type: application/json

{
  "query": {
    "term": {
      "tags": "_grokparsefailure"
    }
  },
  "sort": [
    { "@timestamp": "desc" }
  ]
}
```

Theo dõi tỷ lệ parse failure theo pipeline version và service. Nếu tỷ lệ tăng sau một lần deploy, có thể format log ở ứng dụng đã thay đổi hoặc pattern chưa bao phủ một trường hợp mới.

## 9. Kiểm thử lỗi ingest và xử lý log không hợp lệ

Gửi các trường hợp đầu vào khác nhau:

| Dữ liệu | Kết quả mong đợi |
|---|---|
| Access log đúng format | Grok thành công, tạo field và timestamp |
| HTTP status không phải số | Grok thất bại hoặc field conversion lỗi; tag lỗi xuất hiện |
| Timestamp sai format | Date processor gắn `_dateparsefailure` |
| Thiếu `message` | Grok bỏ qua theo `ignore_missing`; document được đánh giá theo validation policy |
| IP không hợp lệ | Grok không match hoặc mapping từ chối field `source.ip` |
| Document thiếu `@timestamp` và pipeline không tạo được | Data stream từ chối document |
| Field mới không có trong mapping | `_source` có thể giữ field nhưng field không được lập chỉ mục do `dynamic: false` |

Với pipeline production, cần quyết định rõ có lưu log parse failure trong cùng data stream hay tách riêng sang data stream lỗi. Lưu chung giúp điều tra nhưng cần tag, dashboard và retention phù hợp. Tách riêng giúp cách ly payload bất thường, nhưng consumer phải bảo đảm việc ghi sang nơi lỗi không làm mất message nguồn.

Một phương án là dùng `on_failure` của ingest pipeline để gắn metadata lỗi rồi ghi vào stream chính. Nếu muốn pipeline thất bại để ứng dụng đưa message vào DLQ, hãy bỏ qua hoặc điều chỉnh các `on_failure` đang nuốt lỗi; cần thử nghiệm để xác minh hành vi HTTP response và Bulk item response. Không giả định processor thất bại sẽ tự động tạo một document trong DLQ.

## 10. Rollover và kiểm tra lifecycle

ILM theo dõi backing index và tự rollover khi đạt điều kiện policy. Data stream tiếp tục nhận ghi qua tên logic mà ứng dụng đang sử dụng.

Kiểm tra data stream và backing index:

```http
GET /_data_stream/logs-app.access-prod
GET /_cat/indices/.ds-logs-app.access-prod-*?v&s=index
GET /_ilm/explain/.ds-logs-app.access-prod-*
```

Trong lab, có thể thử rollover thủ công:

```http
POST /logs-app.access-prod/_rollover?dry_run
```

Dry run cho biết điều kiện rollover có đạt hay không. Có thể gọi rollover thực tế trong môi trường lab để xác minh backing index mới được tạo:

```http
POST /logs-app.access-prod/_rollover
```

Không cần rollover thủ công trong production nếu ILM đã quản lý đúng. Sau rollover, gửi thêm document qua data stream và xác minh document mới đi vào write backing index. Truy vấn qua data stream vẫn tìm được document ở các backing index còn trong retention.

Nếu ILM không chạy như mong đợi, kiểm tra policy có gắn vào template không, backing index có đang ở phase nào, cluster có health hoặc permission issue không và rollover conditions đã đạt chưa. Không tự xóa backing index cũ để ép retention; dùng policy và quy trình lưu trữ đã được phê duyệt.

## 11. Data stream, document ID và tính append-only

Data stream phù hợp với event bất biến như log, metric hoặc security event. Mỗi event được thêm vào stream; các backing index được rollover theo lifecycle. Ứng dụng nên coi một log đã ghi là một sự kiện lịch sử.

Field `event.id` hữu ích để truy vết một sự kiện, nhưng không tự bảo đảm deduplication toàn data stream. `_id` chỉ duy nhất trong phạm vi shard/index; sau rollover, cùng `_id` có thể xuất hiện trong backing index khác. Nếu cần chống gửi trùng, hãy dùng idempotency ở publisher/consumer hoặc kho deduplication có thời hạn lưu phù hợp. Không dựa vào `_id` của data stream như một khóa duy nhất vĩnh viễn qua mọi backing index.

Khi cần sửa dữ liệu, ưu tiên phát event hiệu chỉnh mới có liên kết tới event gốc, ví dụ `event.id`, `event.action` và `related.event`. Cách này giữ lịch sử thay đổi và phù hợp mô hình append-only. Nếu có yêu cầu xóa vì chính sách dữ liệu, phải xác định backing index chứa document và quy trình xóa có kiểm soát, đồng thời xét snapshot và retention.

## 12. Mở rộng template và nhiều dataset

Khi ứng dụng có nhiều loại log, hãy dùng dataset riêng để tránh trộn schema không liên quan:

| Data stream | Dataset | Nội dung |
|---|---|---|
| `logs-app.access-prod` | `app.access` | HTTP access log |
| `logs-app.error-prod` | `app.error` | Application error log |
| `logs-payment.transaction-prod` | `payment.transaction` | Log giao dịch thanh toán |

Có thể dùng component template để tái sử dụng mapping chung như `@timestamp`, `service.name`, `host.name`, `event.id` và `labels`. Mỗi dataset bổ sung field chuyên biệt. Hãy tránh một template quá rộng với mapping động cho mọi field vì log có thể chứa key tùy ý, dẫn đến mapping explosion.

Nếu có môi trường `dev`, `staging`, `prod`, namespace giúp tách dữ liệu và quyền truy cập. Cần thống nhất quy ước tên để dashboard, data view, ILM, quyền security và pipeline tự động có thể áp dụng theo pattern.

## 13. Bảo mật và vận hành ingest

Một pipeline log có thể chứa IP, URL, user identifier, header hoặc thông tin nhạy cảm. Hãy lọc hoặc che dữ liệu không cần thiết trước khi index; không ghi access token, cookie, password hoặc authorization header vào `message` hay `labels`.

Các nguyên tắc vận hành:

- Dùng TLS giữa shipper, application và Elasticsearch.
- Tách quyền quản trị pipeline/template khỏi quyền ghi data stream.
- Giới hạn quyền ghi theo pattern `logs-app.access-*` hoặc data stream tương ứng.
- Giới hạn kích thước message và kiểm tra encoding trước ingest.
- Theo dõi ingest processor failures, indexing rejections, bulk latency và queue lag.
- Đặt retention theo yêu cầu pháp lý/nghiệp vụ và kiểm tra snapshot có phù hợp retention hay không.
- Quản lý thay đổi pipeline và template bằng version control, review và rollout có kiểm soát.

Nếu pipeline thay đổi logic parse, có thể tạo phiên bản mới như `logs-app-access-v2`, kiểm thử `_simulate`, cập nhật template và xác minh backing index mới dùng pipeline đúng. Thay đổi `index.default_pipeline` trong template chỉ ảnh hưởng index được tạo sau đó; backing index hiện hữu có thể cần cập nhật setting theo quy trình được hỗ trợ. Hãy kiểm tra rõ hành vi với data stream đang chạy.

## 14. Bài tập mở rộng

Sau khi lab cơ bản hoạt động, thử các yêu cầu sau:

1. Thêm parser cho log có status `-` hoặc response bytes không tồn tại.
2. Bổ sung `user_agent.original` và phân tích user agent bằng processor phù hợp.
3. Tạo data stream riêng cho application error và dùng pipeline parse JSON.
4. Dùng component template để chia mapping chung và mapping riêng theo dataset.
5. Tạo namespace `staging` và giới hạn quyền để service staging không ghi vào `prod`.
6. Thử log có timestamp sai và thiết kế chính sách DLQ hoặc quarantine.
7. Đo ingest throughput khi tăng bulk size, concurrency và số primary shard.
8. Thay pipeline version và xác minh index mới dùng pipeline mới trong khi dữ liệu cũ vẫn truy vấn được.
9. Tạo dashboard đếm request theo status, latency percentile và top URL.
10. Kiểm thử rollover và retention trên dữ liệu tổng hợp, xác minh backing index cũ được xử lý đúng phase.

## 15. Checklist hoàn thành lab

- [ ] Cluster health và quyền API đáp ứng bài lab.
- [ ] ILM policy được tạo và đọc lại đúng.
- [ ] Ingest pipeline được tạo và `_simulate` thành công với log hợp lệ.
- [ ] Log sai format được gắn tag lỗi và giữ lại nội dung gốc.
- [ ] Index template có `data_stream`, mapping `@timestamp`, default pipeline và ILM policy.
- [ ] Template simulation chọn đúng template cho `logs-app.access-prod`.
- [ ] Data stream được tạo và có backing index.
- [ ] Ingest đơn lẻ và Bulk API thành công; đã đọc kết quả từng item.
- [ ] Truy vấn theo thời gian, status và aggregation trả kết quả đúng.
- [ ] Rollover tạo backing index mới và data stream tiếp tục nhận ghi.
- [ ] Đã hiểu append-only, giới hạn `_id` và cách chống duplicate ở tầng ứng dụng.
- [ ] Quyền truy cập, dữ liệu nhạy cảm và retention đã được xem xét.

Kết quả của bài thực hành là một data stream log có schema rõ ràng, pipeline xử lý đầu vào nhất quán và lifecycle tự động. Khi giữ `@timestamp` đúng, kiểm soát mapping, theo dõi parse failure và để ứng dụng ghi qua tên data stream, hệ thống có thể tiếp nhận log liên tục, truy vấn xuyên các backing index và quản lý vòng đời dữ liệu có thể dự đoán.
