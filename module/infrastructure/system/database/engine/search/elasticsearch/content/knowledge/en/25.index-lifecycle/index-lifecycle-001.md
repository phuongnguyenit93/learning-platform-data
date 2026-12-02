# Data stream, backing index, @timestamp và dữ liệu append-only

**Data stream** là một lớp trừu tượng để ghi và tìm kiếm dữ liệu chuỗi thời gian trên nhiều index ẩn (backing indices). Ứng dụng gửi dữ liệu vào một tên stream ổn định; Elasticsearch tự định tuyến thao tác ghi đến backing index đang nhận ghi và thao tác đọc đến các backing index thuộc stream. Mô hình này phù hợp với log, event, metric và dữ liệu được sinh liên tục.

Bài học thuộc chương **Vòng đời dữ liệu** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung tập trung vào cấu trúc data stream, vai trò của backing index, write index, rollover, trường bắt buộc `@timestamp` và đặc tính append-only. Bài thực hành tạo index template, cấu hình mapping, tạo stream, index một lô event, tìm kiếm qua stream, kiểm tra backing indices và theo dõi lifecycle.

Data stream không phải một index lớn duy nhất. Nó là tên logic đứng trước nhiều index vật lý. Hãy gửi request vào tên stream, để Elasticsearch quản lý backing indices và tránh phụ thuộc vào tên index nội bộ.

## 1. Khi nào nên dùng data stream?

Data stream phù hợp khi dữ liệu có timestamp và phần lớn thao tác là ghi thêm document mới. Những ví dụ thường gặp:

- Log ứng dụng, access log, audit event.
- Event bảo mật, event nghiệp vụ và telemetry.
- Metric CPU, memory, network và thiết bị.
- Sự kiện IoT, cảm biến và quan sát hệ thống.
- Dữ liệu lịch sử chỉ được bổ sung, ít khi sửa tại chỗ.

Data stream đặc biệt hữu ích khi dữ liệu tăng liên tục và cần rollover, retention hoặc chuyển dữ liệu cũ sang tầng lưu trữ rẻ hơn.

| Đặc điểm workload | Data stream |
| --- | --- |
| Mỗi document có thời điểm xảy ra | Phù hợp |
| Chủ yếu ghi thêm event mới | Phù hợp |
| Đọc dữ liệu trên nhiều khoảng thời gian | Phù hợp |
| Muốn rollover backing index tự động | Phù hợp |
| Thường xuyên cập nhật cùng một document theo `_id` với semantics last-write-wins | Nên cân nhắc index alias có write index |
| Catalog hiện trạng, mỗi entity thường xuyên bị thay thế | Index thông thường hoặc alias thường phù hợp hơn |

Data stream được thiết kế cho dữ liệu append-only. Elasticsearch vẫn có API để cập nhật hoặc xóa khi cần, nhưng các thao tác đó là ngoại lệ và phải nhắm đúng backing index hoặc dùng update/delete by query.

### 1.1. Sơ đồ tổng quan

~~~mermaid
flowchart LR
    A["Producer / Agent"] --> B["Data stream name"]
    B --> C["Write index hiện tại"]
    C --> D["Rollover"]
    D --> E["Backing index mới"]
    C --> F["Backing index cũ"]
    E --> G["Search qua data stream"]
    F --> G
    C --> G
    H["ILM hoặc Data stream lifecycle"] --> F
    H --> C
~~~

Producer không cần tự chọn index theo ngày hoặc số generation. Nó chỉ ghi vào tên stream. Khi rollover xảy ra, write index mới được tạo và Elasticsearch chuyển hướng các lần ghi tiếp theo.

## 2. Data stream và backing indices

Một data stream gồm một hoặc nhiều backing indices ẩn, được Elasticsearch tạo và quản lý tự động. Mỗi backing index là một Elasticsearch index vật lý, có mappings, settings, shards, segments và dữ liệu riêng.

### 2.1. Write index

Với data stream thông thường:

- Backing index mới nhất là **write index**.
- Document mới được ghi vào write index.
- Search qua tên data stream đọc trên tất cả backing indices của stream.
- Khi rollover, Elasticsearch tạo backing index mới và backing index này trở thành write index.

Ví dụ stream `logs-myapp-prod` có ba backing indices:

| Backing index | Vai trò |
| --- | --- |
| Generation 000001 | Index cũ, chỉ đọc theo luồng ghi thông thường |
| Generation 000002 | Index cũ, chỉ đọc theo luồng ghi thông thường |
| Generation 000003 | Write index hiện tại |

Nếu ứng dụng gọi:

~~~http
POST /logs-myapp-prod/_doc
Content-Type: application/json

{
  "@timestamp": "2026-11-29T03:15:00Z",
  "message": "Payment request accepted",
  "service": {
    "name": "checkout"
  }
}
~~~

Elasticsearch định tuyến document đến write index hiện tại. Khi ứng dụng tìm kiếm:

~~~http
GET /logs-myapp-prod/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "message": "payment"
    }
  }
}
~~~

Search được thực hiện trên toàn bộ backing indices đang thuộc stream.

### 2.2. Tên backing index

Elasticsearch hiện dùng quy ước tên có dạng:

~~~text
.ds-<data-stream>-<yyyy.MM.dd>-<generation>
~~~

Ví dụ minh họa:

~~~text
.ds-logs-myapp-prod-2026.11.29-000003
~~~

Generation là số thứ tự tăng dần, thường có sáu chữ số và bắt đầu từ `000001`. Phần ngày trong tên là ngày tạo backing index, không phải bằng chứng rằng mọi document trong index đều xảy ra vào ngày đó.

Tên backing index là chi tiết triển khai. Một số thao tác như shrink hoặc restore có thể thay đổi tên; generation cũng có thể thay đổi mà không tạo index mới. Vì vậy:

- Không tự dựng tên backing index để ghi dữ liệu.
- Không parse ngày từ tên index để xác định event time.
- Không hard-code generation trong ứng dụng.
- Dùng API data stream để xem backing indices và trạng thái.

### 2.3. Rollover

Rollover tạo backing index mới và chuyển vai trò write index sang index đó. Điều kiện rollover có thể dựa trên tuổi index, kích thước primary shard hoặc số lượng document.

Ví dụ chính sách rollover:

- Rollover khi tuổi write index đạt 1 ngày.
- Hoặc khi primary shard đạt 30 GB.
- Hoặc khi đạt một ngưỡng số document được cấu hình.

Rollover không đồng nghĩa với xóa dữ liệu cũ. Index cũ vẫn thuộc data stream và vẫn có thể được search cho đến khi lifecycle policy xóa hoặc di chuyển nó.

Gọi rollover thủ công:

~~~http
POST /logs-myapp-prod/_rollover
~~~

Nếu không muốn tạo một backing index rỗng khi stream ít dữ liệu, có thể trì hoãn rollover đến lần index tiếp theo:

~~~http
POST /logs-myapp-prod/_rollover?lazy
~~~

Trong production, nên để ILM hoặc Data stream lifecycle quản lý rollover theo điều kiện đã đo từ throughput và kích thước shard. Manual rollover hữu ích cho thao tác vận hành có chủ đích hoặc kiểm thử.

### 2.4. Data stream thường và Time Series Data Stream

Không nên nhầm data stream thông thường với **Time Series Data Stream (TSDS)**:

| Đặc điểm | Data stream thông thường | TSDS |
| --- | --- | --- |
| Mục tiêu | Log, event, metric và dữ liệu append-only có timestamp | Metric time series |
| Write routing | Ghi vào write index mới nhất | Chọn backing index có time range chứa `@timestamp` |
| Trường bắt buộc | `@timestamp` | `@timestamp` và ít nhất một dimension |
| Mapping đặc biệt | Mapping phù hợp workload | Có dimension, metric, routing path và time-series mode |
| Document ID | Có thể dùng ID do ứng dụng cấp với create semantics | ID được Elasticsearch tạo từ dimensions và timestamp; không dùng custom ID |

TSDS tối ưu cho metric đến gần thời gian thực và theo thứ tự timestamp. Với log hoặc event thông thường, hãy bắt đầu bằng data stream tiêu chuẩn; chỉ chọn TSDS khi workload thực sự đáp ứng yêu cầu time-series dimensions và metric.

## 3. Vai trò của @timestamp

Mỗi document ghi vào data stream phải có field `@timestamp`. Field này phải được mapping thành `date` hoặc `date_nanos`.

Ví dụ:

~~~json
{
  "mappings": {
    "properties": {
      "@timestamp": {
        "type": "date"
      },
      "message": {
        "type": "match_only_text"
      }
    }
  }
}
~~~

Nếu index template không khai báo mapping cho `@timestamp`, Elasticsearch có thể tự tạo mapping `date` với định dạng mặc định. Dù vậy, nên khai báo tường minh để hợp đồng dữ liệu rõ ràng và tránh dynamic mapping không mong muốn.

### 3.1. Định dạng timestamp

Các dạng thường dùng:

~~~json
{
  "@timestamp": "2026-11-29T10:15:30.123Z"
}
~~~

ISO-8601 có timezone UTC là định dạng dễ đọc và ít gây nhầm lẫn. Elasticsearch cũng hỗ trợ epoch milliseconds nếu mapping format cho phép:

~~~json
{
  "@timestamp": 1795947330123
}
~~~

Hãy thống nhất đơn vị thời gian giữa producer và pipeline. Epoch seconds và epoch milliseconds khác nhau một nghìn lần; gửi sai đơn vị có thể làm event rơi vào thời điểm rất xa thực tế.

### 3.2. Event time và ingest time

Trong hệ thống log/event, cần phân biệt:

| Trường | Ý nghĩa |
| --- | --- |
| `@timestamp` | Thời điểm event thực sự xảy ra hoặc thời điểm nghiệp vụ được chọn làm chuẩn |
| `event.created` | Thời điểm event được tạo ở nguồn, nếu hệ thống phân biệt với thời điểm xảy ra |
| `event.ingested` | Thời điểm event được đưa vào hệ thống ingest |

Ví dụ event xảy ra lúc 10:00 nhưng đến Elasticsearch lúc 10:03:

~~~json
{
  "@timestamp": "2026-11-29T10:00:00Z",
  "event": {
    "ingested": "2026-11-29T10:03:00Z"
  },
  "message": "Order paid"
}
~~~

Độ trễ ingest có thể được tính bằng `event.ingested - @timestamp`. Nếu ghi thời điểm ingest vào `@timestamp` trong khi nguồn đã có event time, truy vấn theo khoảng thời gian sẽ phản ánh lúc nhận dữ liệu thay vì lúc sự kiện xảy ra.

### 3.3. Event đến muộn và dữ liệu backfill

Với data stream thông thường, document có `@timestamp` cũ vẫn được ghi vào write index hiện tại. `@timestamp` không tự khiến document được đưa vào backing index cũ.

Điều này có một số hệ quả:

- Backfill event lịch sử vẫn có thể ghi vào stream hiện tại.
- Search theo `@timestamp` vẫn tìm thấy event theo thời điểm nghiệp vụ.
- Tên backing index phản ánh thời điểm tạo index, không phản ánh khoảng thời gian event.
- Lifecycle retention của backing index không đồng nghĩa với retention chính xác theo timestamp của từng document.

TSDS có quy tắc time-bound routing riêng: document được đưa vào backing index có time range nhận được @timestamp đó. Nếu không có backing index nào còn nhận được timestamp, Elasticsearch mặc định từ chối document. Có thể bật past index creation để Elasticsearch tạo backing index lịch sử còn nằm trong eligible write window; timestamp ngoài cửa sổ này hoặc nằm trong tương lai vẫn bị từ chối. Đây là khác biệt quan trọng khi nạp metric trễ hoặc backfill.

## 4. Dữ liệu append-only và thao tác ghi

Data stream hướng đến mô hình ghi thêm. Index API phải dùng `op_type=create`; Bulk API chỉ hỗ trợ action `create`.

### 4.1. Ghi một document với ID tự sinh

~~~http
POST /logs-myapp-prod/_doc
Content-Type: application/json

{
  "@timestamp": "2026-11-29T10:15:30Z",
  "message": "User signed in",
  "user": {
    "id": "u-1042"
  }
}
~~~

Elasticsearch tự sinh `_id`. Cách này phù hợp khi mỗi request đại diện cho một event mới.

### 4.2. Ghi một document với ID do ứng dụng cấp

Data stream không chấp nhận dạng index request `PUT /<target>/_doc/<_id>`. Nếu cần chỉ định ID, dùng endpoint `_create`:

~~~http
PUT /logs-myapp-prod/_create/event-0001
Content-Type: application/json

{
  "@timestamp": "2026-11-29T10:16:00Z",
  "message": "Invoice generated",
  "invoice_id": "inv-0001"
}
~~~

`_create` đảm bảo thao tác chỉ tạo mới. Nếu ID đã tồn tại trong cùng target, request nhận lỗi conflict thay vì ghi đè document.

### 4.3. Bulk create

~~~http
POST /logs-myapp-prod/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"create":{}}
{"@timestamp":"2026-11-29T10:17:00Z","message":"Request started","request_id":"r-001"}
{"create":{}}
{"@timestamp":"2026-11-29T10:17:01Z","message":"Request completed","request_id":"r-001","status":200}
{"create":{"_id":"event-0004"}}
{"@timestamp":"2026-11-29T10:18:00Z","message":"Cache refreshed","cache":"product"}
~~~

Bulk request dùng action `create`. Không dùng action `index` cho data stream. Khi xử lý response, phải kiểm tra `errors` và từng item; HTTP request thành công không có nghĩa tất cả item đều được index thành công.

### 4.4. Trùng ID và idempotency

Vì chỉ tạo mới, request lặp lại cùng `_id` có thể trả HTTP 409 conflict. Đây là hành vi hữu ích để phát hiện producer gửi trùng event, nhưng ứng dụng cần xác định semantics:

- Nếu event là bất biến và trùng ID nghĩa là duplicate, ghi nhận conflict như duplicate có thể chấp nhận.
- Nếu cùng ID phải cập nhật trạng thái mới nhất, data stream không phải lựa chọn lý tưởng.
- Nếu producer retry sau timeout, cần idempotency key và xử lý conflict có chủ đích.
- Không coi conflict là lỗi có thể bỏ qua mà không đo đếm; duplicate rate có thể chỉ ra vấn đề ở queue hoặc producer.

### 4.5. Update và delete là ngoại lệ

Không gửi update hoặc delete document trực tiếp vào tên data stream như một index thông thường. Khi cần thay đổi dữ liệu đã ghi, Elasticsearch hỗ trợ:

- `update_by_query` và `delete_by_query` nhắm vào tên data stream.
- Update/delete API nhắm trực tiếp backing index chứa document.

Ví dụ update theo query:

~~~http
POST /logs-myapp-prod/_update_by_query
Content-Type: application/json

{
  "query": {
    "term": {
      "request_id": "r-001"
    }
  },
  "script": {
    "source": "ctx._source.reviewed = true"
  }
}
~~~

Để cập nhật một document cụ thể trực tiếp trong backing index, cần biết tên backing index và `_id`. Khi muốn bảo vệ khỏi ghi đè thay đổi đồng thời, lấy `_seq_no` và `_primary_term` từ search response rồi dùng optimistic concurrency control.

~~~http
GET /logs-myapp-prod/_search
Content-Type: application/json

{
  "seq_no_primary_term": true,
  "query": {
    "term": {
      "request_id": "r-001"
    }
  }
}
~~~

Response trả về `_index`, `_id`, `_seq_no` và `_primary_term`. Dùng đúng `_index` của hit để gọi update hoặc delete API. Không suy ra tên backing index bằng cách tự nối chuỗi.

### 4.6. Khi nào nên dùng index alias?

Nếu workload cần ghi lặp cùng `_id` và mong đợi last-write-wins, index alias có write index có thể phù hợp hơn:

| Yêu cầu | Lựa chọn |
| --- | --- |
| Ghi event bất biến, chỉ tạo mới | Data stream |
| Log/event tăng liên tục, search theo thời gian | Data stream |
| Cần rollover và retention tự động cho event | Data stream |
| Cập nhật entity hiện trạng thường xuyên theo `_id` | Index hoặc alias |
| Muốn kiểm soát index vật lý và write index theo ứng dụng | Index alias |

Data stream vẫn có thể cập nhật/xóa khi cần, nhưng nếu update là thao tác chủ đạo, mô hình alias/index sẽ đơn giản hơn.

## 5. Index template là điều kiện để tạo data stream

Data stream cần một index template khớp tên stream và có cấu hình `data_stream`. Template cung cấp mappings và settings cho backing index đầu tiên và các backing index được tạo sau rollover.

Một template composable có thể chứa trực tiếp cấu hình hoặc kết hợp component templates. Component template hữu ích khi muốn tái sử dụng mapping và settings giữa nhiều stream.

### 5.1. Mapping cho event

~~~json
{
  "properties": {
    "@timestamp": {
      "type": "date"
    },
    "message": {
      "type": "match_only_text"
    },
    "service": {
      "properties": {
        "name": {
          "type": "keyword"
        }
      }
    },
    "log": {
      "properties": {
        "level": {
          "type": "keyword"
        }
      }
    },
    "request_id": {
      "type": "keyword"
    },
    "duration_ms": {
      "type": "long"
    }
  }
}
~~~

Mapping tường minh giúp các backing index cùng generation dùng schema thống nhất. Nếu cùng một field bị dynamic mapping thành các kiểu khác nhau giữa các index, query trên toàn stream có thể gặp xung đột field type.

### 5.2. Tạo index template

Ví dụ template cho stream `logs-myapp-prod`:

~~~http
PUT /_index_template/logs-myapp-template
Content-Type: application/json

{
  "index_patterns": [
    "logs-myapp-*"
  ],
  "data_stream": {},
  "priority": 501,
  "template": {
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "message": {
          "type": "match_only_text"
        },
        "service": {
          "properties": {
            "name": {
              "type": "keyword"
            }
          }
        },
        "log": {
          "properties": {
            "level": {
              "type": "keyword"
            }
          }
        },
        "request_id": {
          "type": "keyword"
        },
        "duration_ms": {
          "type": "long"
        }
      }
    }
  },
  "_meta": {
    "description": "Template for MyApp log data streams"
  }
}
~~~

`data_stream: {}` bật chế độ data stream cho template. `index_patterns` phải khớp tên stream. Priority 501 được dùng trong ví dụ để ưu tiên template tùy chỉnh so với các built-in templates hiện hành; trong cluster thực tế, hãy kiểm tra các template đang tồn tại và chọn priority không xung đột.

### 5.3. Component templates

Khi nhiều data stream dùng chung schema, có thể tách mapping:

~~~http
PUT /_component_template/myapp-event-mappings
Content-Type: application/json

{
  "template": {
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "message": {
          "type": "match_only_text"
        },
        "service": {
          "properties": {
            "name": {
              "type": "keyword"
            }
          }
        }
      }
    }
  }
}
~~~

Sau đó tham chiếu component template trong composable index template bằng `composed_of`. Có thể tách component settings, mappings và aliases theo trách nhiệm để tái sử dụng, nhưng phải kiểm tra thứ tự merge và kết quả cuối cùng.

### 5.4. Kiểm tra template trước khi tạo stream

Simulate template cho tên stream:

~~~http
POST /_index_template/_simulate_index/logs-myapp-prod
~~~

Kiểm tra mapping kết quả, settings, lifecycle và template nào được áp dụng. Việc simulate giúp phát hiện template pattern bị overlap hoặc mapping bị ghi đè trước khi tạo backing index.

### 5.5. Thay đổi template sau khi stream đã tồn tại

Thay đổi index template chỉ ảnh hưởng index được tạo sau đó, chẳng hạn backing index mới khi rollover. Các backing index hiện hữu không tự động nhận toàn bộ mapping/settings mới.

Với mapping có thể bổ sung, dùng put mapping API trên các index cần cập nhật theo kế hoạch. Với thay đổi field type không tương thích, thường phải tạo index mới và reindex. Luôn kiểm tra tất cả backing indices nếu search trên stream cần schema nhất quán.
## 6. Tạo data stream hoàn chỉnh

Quy trình tạo data stream thủ công thường gồm:

1. Xác định tên stream và naming convention.
2. Tạo lifecycle policy nếu dùng ILM.
3. Tạo component templates nếu muốn tái sử dụng cấu hình.
4. Tạo index template có `data_stream: {}` và mapping `@timestamp`.
5. Kiểm tra template bằng simulate API.
6. Tạo data stream hoặc gửi indexing request đầu tiên vào tên stream.
7. Xác minh backing index và mapping được tạo đúng.

Trong hệ thống dùng Fleet, Elastic Agent hoặc Logstash, các integration có thể tạo data stream và template tự động. Khi đó cần kiểm tra cấu hình do integration quản lý trước khi tự tạo template trùng pattern.

### 6.1. Tạo data stream

Sau khi template `logs-myapp-template` đã tồn tại:

~~~http
PUT /_data_stream/logs-myapp-prod
~~~

Tên `logs-myapp-prod` khớp với pattern `logs-myapp-*`. Elasticsearch tạo data stream và backing index đầu tiên.

Có thể tạo stream tự động bằng indexing request đầu tiên nếu tên khớp template. Tạo rõ ràng trước giúp tách bước cấu hình khỏi bước nạp dữ liệu và thuận tiện kiểm tra quyền.

### 6.2. Nạp event bằng Bulk API

~~~http
POST /logs-myapp-prod/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"create":{}}
{"@timestamp":"2026-11-29T10:00:00Z","message":"Checkout started","service":{"name":"checkout"},"log":{"level":"INFO"},"request_id":"req-100","duration_ms":12}
{"create":{}}
{"@timestamp":"2026-11-29T10:00:01Z","message":"Payment authorized","service":{"name":"payment"},"log":{"level":"INFO"},"request_id":"req-101","duration_ms":85}
{"create":{}}
{"@timestamp":"2026-11-29T10:00:03Z","message":"Payment gateway timeout","service":{"name":"payment"},"log":{"level":"ERROR"},"request_id":"req-102","duration_ms":3000}
~~~

Sau khi bulk:

- Kiểm tra `errors` trong response.
- Đọc `items` để xác định document nào thất bại.
- Xác nhận `@timestamp` có giá trị hợp lệ.
- Kiểm tra mapping của field mới.
- Tránh thêm field cùng tên với kiểu khác trong các producer khác nhau.

### 6.3. Kiểm tra data stream và backing index

~~~http
GET /_data_stream/logs-myapp-prod
~~~

Response cho biết data stream, generation và các backing indices. Có thể dùng stats API:

~~~http
GET /_data_stream/logs-myapp-prod/_stats?human=true
~~~

Các API này giúp quan sát stream mà không phải suy ra tên backing index từ ngày hoặc generation.

## 7. Search và truy vấn dữ liệu qua tên stream

Ứng dụng đọc dữ liệu bằng tên data stream. Elasticsearch gửi search request đến các backing indices thuộc stream.

### 7.1. Lọc theo khoảng thời gian

~~~http
GET /logs-myapp-prod/_search
Content-Type: application/json

{
  "query": {
    "range": {
      "@timestamp": {
        "gte": "2026-11-29T00:00:00Z",
        "lt": "2026-11-30T00:00:00Z"
      }
    }
  },
  "sort": [
    {
      "@timestamp": {
        "order": "desc"
      }
    }
  ]
}
~~~

Với dữ liệu event, filter theo `@timestamp` giúp thu hẹp khoảng thời gian cần đọc. Dùng khoảng nửa mở [gte, lt) cho truy vấn theo ngày giúp tránh trùng biên giữa hai khoảng liền kề.

### 7.2. Tổng hợp theo thời gian

~~~http
GET /logs-myapp-prod/_search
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
    "events_over_time": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1h"
      }
    },
    "errors_by_service": {
      "terms": {
        "field": "service.name"
      },
      "aggs": {
        "error_count": {
          "filter": {
            "term": {
              "log.level": "ERROR"
            }
          }
        }
      }
    }
  }
}
~~~

Data stream không thay đổi cách viết Query DSL thông thường. Tên stream hoạt động như target cho search; mapping của các backing indices cần tương thích để query và aggregation hoạt động ổn định.

### 7.3. Tìm kiếm theo stream và theo backing index

Thông thường, dùng tên stream:

~~~http
GET /logs-myapp-prod/_search
~~~

Chỉ nhắm backing index trực tiếp khi có thao tác vận hành cụ thể cần index đó, ví dụ sửa một document đã xác định hoặc kiểm tra một generation. Tránh để ứng dụng nghiệp vụ lưu backing index name vì rollover sẽ thay đổi write index.

## 8. Quản lý vòng đời backing indices

Data stream cung cấp một tên logic; lifecycle policy quyết định backing index được rollover, chuyển tầng lưu trữ hoặc xóa khi nào. Hai cơ chế thường gặp là **Index Lifecycle Management (ILM)** và **Data stream lifecycle**.

| Tiêu chí | ILM | Data stream lifecycle |
| --- | --- | --- |
| Phạm vi | Index và backing index của data stream | Data stream |
| Mục tiêu | Điều khiển phases, tiers và index actions | Rollover, retention, downsampling và searchable snapshots |
| Phases | Hot, warm, cold, frozen, delete | Cấu hình lifecycle đơn giản hơn, không dùng phase model như ILM |
| Elastic Stack có version | Có | Có |
| Elasticsearch Serverless | Không có ILM | Có |
| Cấu hình | Policy gắn vào backing index qua index template | Lifecycle cấu hình ở data stream hoặc template |

Chọn một cơ chế quản lý cho backing index. Nếu một backing index có cả ILM policy và data stream lifecycle, setting `index.lifecycle.prefer_ilm` quyết định bên nào quản lý; mặc định là ưu tiên ILM. Tránh cấu hình hai bộ lifecycle mà không có chủ đích.

### 8.1. ILM policy với rollover và retention

Ví dụ policy cho log:

~~~http
PUT /_ilm/policy/logs-myapp-policy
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
~~~

Policy yêu cầu rollover khi điều kiện kích hoạt đạt ngưỡng. Trong ILM, `min_age` của các phase sau hot được tính từ thời điểm rollover, không phải đơn giản từ lúc index được tạo. Vì vậy `delete.min_age: 30d` có nghĩa backing index đã rollover sẽ đủ tuổi theo mốc rollover trước khi đi vào delete phase; không diễn giải đây là thời điểm chính xác từng document tròn 30 ngày tuổi.

Gắn policy vào index template:

~~~http
PUT /_index_template/logs-myapp-ilm-template
Content-Type: application/json

{
  "index_patterns": [
    "logs-myapp-ilm-*"
  ],
  "data_stream": {},
  "priority": 501,
  "template": {
    "settings": {
      "index.lifecycle.name": "logs-myapp-policy"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "message": {
          "type": "match_only_text"
        },
        "service": {
          "properties": {
            "name": {
              "type": "keyword"
            }
          }
        }
      }
    }
  }
}
~~~

Data stream tự quản lý write index và rollover. Với data stream, không cần cấu hình `index.lifecycle.rollover_alias` như mô hình index alias truyền thống.

Tạo stream có tên khớp pattern:

~~~http
PUT /_data_stream/logs-myapp-ilm-prod
~~~

Backing index đầu tiên và các backing index được tạo sau rollover sẽ nhận ILM policy từ template.

### 8.2. Data stream lifecycle với retention

Data stream lifecycle phù hợp khi muốn cấu hình retention đơn giản theo data stream. Ví dụ template cho một nhóm stream khác:

~~~http
PUT /_index_template/audit-events-template
Content-Type: application/json

{
  "index_patterns": [
    "audit-events-*"
  ],
  "data_stream": {},
  "priority": 501,
  "template": {
    "lifecycle": {
      "data_retention": "30d"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "event.action": {
          "type": "keyword"
        },
        "user.id": {
          "type": "keyword"
        }
      }
    }
  }
}
~~~

Tạo stream:

~~~http
PUT /_data_stream/audit-events-prod
~~~

Retention đảm bảo dữ liệu được giữ ít nhất trong khoảng thời gian cấu hình. Elasticsearch có thể xóa backing index sau thời hạn đó khi lifecycle poll chạy; đây không phải cam kết rằng index sẽ biến mất đúng tại giây hết hạn. Lifecycle tính tuổi trên backing index đã rollover để bảo đảm dữ liệu trong index có đủ thời gian lưu giữ.

### 8.3. ILM và Data stream lifecycle không giống nhau

- ILM điều khiển từng backing index qua phases và có thể di chuyển index giữa data tiers.
- Data stream lifecycle cấu hình ở mức data stream và tập trung vào các nhu cầu phổ biến như rollover, retention, downsampling và searchable snapshots.
- ILM dùng được trong Elastic Stack có version; Serverless dùng Data stream lifecycle thay cho ILM.
- Nếu một backing index đã được ILM quản lý, các bước lifecycle của Data stream lifecycle mặc định không điều khiển index đó khi `index.lifecycle.prefer_ilm` là true.

Hãy kiểm tra tính năng có sẵn trên deployment và version thực tế trước khi chọn policy.

### 8.4. Kiểm tra lifecycle

Với ILM:

~~~http
GET /logs-myapp-ilm-prod/_ilm/explain
~~~

Với Data stream lifecycle:

~~~http
GET /logs-myapp-prod/_lifecycle/explain
~~~

Để xem cấu hình lifecycle ở cấp data stream:

~~~http
GET /_data_stream/audit-events-prod/_lifecycle
~~~

Đọc trạng thái, bước đang chạy, thời gian rollover, retention hiệu lực và thông báo lỗi. Nếu index không tiến triển, kiểm tra điều kiện rollover, shard allocation, giới hạn số shard và lỗi action thay vì chỉ tăng thời gian chờ.
## 9. Time Series Data Stream (TSDS)

TSDS là biến thể data stream chuyên cho metric time series. Mỗi document đại diện một quan sát của một chuỗi thời gian; một chuỗi được xác định bởi tổ hợp dimension và timestamp. Document TSDS phải có @timestamp, một hoặc nhiều dimension fields và một hoặc nhiều metric fields.

Ví dụ:
- host.name xác định máy chủ.
- cpu.core xác định lõi CPU.
- @timestamp xác định thời điểm đo.
- cpu.usage chứa metric thay đổi theo thời gian.

### 9.1. Dimension và metric

Dimension là field nhận diện chuỗi, thường giữ nguyên trong các điểm đo của cùng một thực thể. Metric là field chứa giá trị đo thay đổi theo thời gian.

Ví dụ mapping minh họa:

~~~json
{
  "properties": {
    "@timestamp": {
      "type": "date"
    },
    "host.name": {
      "type": "keyword",
      "time_series_dimension": true
    },
    "cpu.core": {
      "type": "integer",
      "time_series_dimension": true
    },
    "cpu.usage": {
      "type": "half_float",
      "time_series_metric": "gauge"
    }
  }
}
~~~

Template cho TSDS cần cấu hình index mode và routing path phù hợp:

~~~json
{
  "index_patterns": [
    "metrics-myapp-*"
  ],
  "data_stream": {},
  "priority": 501,
  "template": {
    "settings": {
      "index": {
        "mode": "time_series",
        "routing_path": [
          "host.name",
          "cpu.core"
        ]
      }
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "host.name": {
          "type": "keyword",
          "time_series_dimension": true
        },
        "cpu.core": {
          "type": "integer",
          "time_series_dimension": true
        },
        "cpu.usage": {
          "type": "half_float",
          "time_series_metric": "gauge"
        }
      }
    }
  }
}
~~~

Đây là cấu hình rút gọn để minh họa các thành phần cốt lõi. TSDS có thêm ràng buộc về dimension, metric, routing và time range; hãy xác minh toàn bộ mapping theo phiên bản Elasticsearch đang chạy.

### 9.2. Time-bound backing indices

Mỗi backing index của TSDS có khoảng @timestamp được phép nhận. Elasticsearch định tuyến document đến backing index có time range chứa timestamp. Một document có thể được ghi vào backing index cũ hơn write index mới nhất nếu backing index đó vẫn tồn tại, còn writable và time range phù hợp.

Mặc định, nếu không có backing index nào nhận được timestamp, Elasticsearch từ chối document. Cluster có thể bật past index creation để tự tạo backing index lịch sử trong eligible write window. Timestamp ngoài cửa sổ được phép hoặc nằm trong tương lai vẫn bị từ chối. Khi nạp dữ liệu lịch sử hoặc event đến muộn, cần kiểm tra time range, look-ahead/look-back time, retention và chính sách rollover của TSDS.

### 9.3. Khi nào chọn TSDS?

Chọn TSDS khi:

- Dữ liệu chủ yếu là metric.
- Producer gửi dữ liệu gần thời gian thực và theo thứ tự timestamp.
- Mỗi document có dimension nhận diện chuỗi.
- Có metric field với kiểu phù hợp.
- Muốn dùng time-bound routing và tối ưu lưu trữ cho metric.

Không cần TSDS chỉ vì document có timestamp. Log, trace và business event thường phù hợp với data stream thông thường.

## 10. Ingest pipeline và timestamp

Data stream luôn yêu cầu @timestamp. Nếu nguồn đã cung cấp thời điểm event, giữ giá trị nguồn đó. Nếu nguồn không có timestamp và nghiệp vụ chấp nhận thời điểm ingest làm mốc, có thể thêm timestamp bằng ingest pipeline.

### 10.1. Thêm thời điểm ingest

~~~http
PUT /_ingest/pipeline/logs-myapp-add-ingest-time
Content-Type: application/json

{
  "description": "Add ingestion time when the producer did not send it",
  "processors": [
    {
      "set": {
        "field": "@timestamp",
        "value": "{{_ingest.timestamp}}",
        "override": false
      }
    },
    {
      "set": {
        "field": "event.ingested",
        "value": "{{_ingest.timestamp}}",
        "override": true
      }
    }
  ]
}
~~~

Processor đầu tiên chỉ điền @timestamp nếu producer chưa gửi field này. Processor thứ hai ghi nhận thời điểm ingest. Hãy map event.ingested thành date trong template nếu cần query hoặc sort theo field đó.

### 10.2. Gắn pipeline vào template

~~~json
{
  "template": {
    "settings": {
      "index.default_pipeline": "logs-myapp-add-ingest-time"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "event": {
          "properties": {
            "ingested": {
              "type": "date"
            }
          }
        }
      }
    }
  }
}
~~~

Pipeline được gọi trong quá trình ingest theo setting của index. Khi thay đổi pipeline, kiểm tra template và backing index mới để bảo đảm cấu hình được áp dụng như dự kiến.

Không dùng ingest timestamp để che giấu việc producer không gửi event time nếu báo cáo nghiệp vụ cần thời điểm xảy ra thật. Hãy chọn timestamp có ý nghĩa rõ ràng và tài liệu hóa semantics của nó.

## 11. Tích hợp ứng dụng Java

Khi dùng Java API Client, target của request là tên data stream. Vì data stream yêu cầu create semantics, hãy đặt opType thành Create rõ ràng nếu dùng Index API và không dựa vào default của client.

Ví dụ record:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.time.Instant;

public record LogEvent(
    @JsonProperty("@timestamp") Instant timestamp,
    String message,
    String requestId
) {}
~~~

Index một event:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.OpType;
import co.elastic.clients.elasticsearch.core.IndexResponse;

LogEvent event = new LogEvent(
    Instant.parse("2026-11-29T10:20:00Z"),
    "Checkout completed",
    "req-200"
);

IndexResponse response = client.index(i -> i
    .index("logs-myapp-prod")
    .opType(OpType.Create)
    .document(event)
);
~~~

Nếu cần ID do ứng dụng cấp, đặt id("event-200") và vẫn giữ opType(OpType.Create). Nếu ID đã tồn tại, xử lý conflict theo idempotency policy của ứng dụng.

Với Spring Data Elasticsearch, hãy kiểm tra request semantics của phiên bản đang dùng trước khi dùng repository save cho data stream. Repository save thường được thiết kế cho thao tác lưu/cập nhật entity; data stream yêu cầu create-only. Nếu cần create semantics chắc chắn, dùng API client với OpType.Create hoặc abstraction của Spring Data có cấu hình create tương ứng.

## 12. Quyền truy cập và vận hành

Data stream là target logic cho quyền index. Cấp quyền trên data stream sẽ áp dụng tương ứng cho backing indices của stream. Hãy tách quyền producer, reader và operator.

| Vai trò | Quyền thường cần |
| --- | --- |
| Producer ghi event | Quyền tạo document; quyền auto-configure nếu luồng ingest cần tự tạo index hoặc field |
| Reader | Quyền đọc/search trên data stream |
| Operator | Quyền xem metadata, rollover và lifecycle |
| Template administrator | Quyền quản lý index templates và lifecycle policy |

Dùng quyền tối thiểu cần thiết. Producer thông thường không cần quyền xóa data stream hoặc thay đổi lifecycle policy.

### 12.1. Các API vận hành hữu ích

| Mục đích | API |
| --- | --- |
| Xem data stream và backing indices | GET /_data_stream/name |
| Xem thống kê | GET /_data_stream/name/_stats |
| Tìm kiếm | GET /name/_search |
| Rollover thủ công | POST /name/_rollover |
| Xem ILM | GET /name/_ilm/explain |
| Xem Data stream lifecycle | GET /name/_lifecycle/explain |
| Reindex vào data stream | POST /_reindex với destination op_type=create |

Không gọi delete index trên write index đang hoạt động. Nếu cần xóa toàn bộ stream, dùng API quản lý data stream và hiểu rằng thao tác đó xóa stream cùng backing indices của nó.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Không tạo được data stream | Không có index template khớp tên hoặc template thiếu data_stream | Simulate index template và kiểm tra pattern |
| Document bị từ chối vì thiếu timestamp | Document không có @timestamp | Kiểm tra producer và ingest pipeline |
| Timestamp bị parse error | Định dạng hoặc đơn vị thời gian không đúng | Kiểm tra date mapping, timezone và epoch unit |
| Field type conflict khi search | Các backing indices có mapping khác nhau | Xem mapping từng index và chuẩn hóa template |
| Bulk trả errors: true | Có item bị lỗi, ví dụ thiếu timestamp hoặc duplicate ID | Đọc từng phần tử trong items |
| HTTP 409 khi create | _id đã tồn tại | Xác định duplicate hay retry hợp lệ |
| Không thể update bằng target stream | Data stream không hỗ trợ index-style update trực tiếp | Dùng update by query hoặc backing index |
| Rollover không xảy ra | Policy chưa gắn, ngưỡng chưa đạt hoặc lifecycle đang lỗi | Kiểm tra ILM explain hoặc lifecycle explain |
| Retention chưa xóa index đúng ngày mong đợi | Tuổi được tính theo rollover/generation time và lifecycle chạy theo chu kỳ | Kiểm tra effective retention và lifecycle status |
| Event lịch sử nằm trong backing index mới | Data stream thông thường ghi vào write index hiện tại | Query theo @timestamp, không suy luận từ tên index |
| TSDS từ chối event cũ | Không có backing index nào nhận time range của timestamp | Kiểm tra time-bound index range và backfill plan |
| Search thiếu dữ liệu cũ | Backing index đã đóng hoặc đã bị lifecycle xóa | Kiểm tra data stream metadata và retention policy |

### 13.1. Kiểm tra template và mapping

~~~http
POST /_index_template/_simulate_index/logs-myapp-prod
~~~

~~~http
GET /logs-myapp-prod/_mapping
~~~

Nếu một field có mapping không nhất quán, xác định index nào tạo ra kiểu không mong muốn. Sửa template chỉ ảnh hưởng backing index tương lai; với index đã tồn tại, cần cập nhật mapping nếu được phép hoặc tạo index mới và reindex.

### 13.2. Kiểm tra lifecycle bị lỗi

Với ILM:

~~~http
GET /logs-myapp-ilm-prod/_ilm/explain
~~~

Với Data stream lifecycle:

~~~http
GET /logs-myapp-prod/_lifecycle/explain
~~~

Đọc error, phase, action, step và thời gian chờ. Những nguyên nhân phổ biến gồm thiếu disk space, shard allocation không thành công, giới hạn shard, snapshot repository không sẵn sàng hoặc policy có action không phù hợp với version/deployment.

## 14. Lab thực hành từ đầu đến cuối

Lab sử dụng data stream logs-lab-app-prod để lưu log ứng dụng. Thực hiện theo thứ tự trong Kibana Dev Tools hoặc gửi request bằng REST client.

### Bước 1. Tạo template

~~~http
PUT /_index_template/logs-lab-app-template
Content-Type: application/json

{
  "index_patterns": [
    "logs-lab-app-*"
  ],
  "data_stream": {},
  "priority": 501,
  "template": {
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "message": {
          "type": "match_only_text"
        },
        "service": {
          "properties": {
            "name": {
              "type": "keyword"
            }
          }
        },
        "log": {
          "properties": {
            "level": {
              "type": "keyword"
            }
          }
        },
        "request_id": {
          "type": "keyword"
        },
        "duration_ms": {
          "type": "long"
        }
      }
    }
  }
}
~~~

### Bước 2. Simulate template

~~~http
POST /_index_template/_simulate_index/logs-lab-app-prod
~~~

Xác nhận kết quả có data_stream mode và mapping @timestamp là date.

### Bước 3. Tạo stream

~~~http
PUT /_data_stream/logs-lab-app-prod
~~~

### Bước 4. Ghi event

~~~http
POST /logs-lab-app-prod/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"create":{}}
{"@timestamp":"2026-11-29T08:00:00Z","message":"Application started","service":{"name":"api"},"log":{"level":"INFO"},"request_id":"lab-001","duration_ms":18}
{"create":{}}
{"@timestamp":"2026-11-29T08:01:00Z","message":"Database connection ready","service":{"name":"api"},"log":{"level":"INFO"},"request_id":"lab-002","duration_ms":35}
{"create":{}}
{"@timestamp":"2026-11-29T08:02:00Z","message":"Request failed","service":{"name":"checkout"},"log":{"level":"ERROR"},"request_id":"lab-003","duration_ms":1200}
~~~

### Bước 5. Search event

~~~http
GET /logs-lab-app-prod/_search
Content-Type: application/json

{
  "query": {
    "range": {
      "@timestamp": {
        "gte": "2026-11-29T08:00:00Z",
        "lt": "2026-11-29T09:00:00Z"
      }
    }
  },
  "sort": [
    {
      "@timestamp": {
        "order": "asc"
      }
    }
  ]
}
~~~

Kết quả phải có ba event trong khoảng thời gian đã chọn.

### Bước 6. Đếm lỗi theo service

~~~http
GET /logs-lab-app-prod/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "log.level": "ERROR"
    }
  },
  "aggs": {
    "errors_by_service": {
      "terms": {
        "field": "service.name"
      }
    }
  }
}
~~~

Kết quả mong đợi có một event lỗi từ service checkout.

### Bước 7. Xem backing index

~~~http
GET /_data_stream/logs-lab-app-prod
~~~

Ghi nhận tên backing index, generation và write index. Dùng stream name cho thao tác đọc/ghi tiếp theo.

### Bước 8. Rollover thủ công

~~~http
POST /logs-lab-app-prod/_rollover
~~~

Xem lại metadata:

~~~http
GET /_data_stream/logs-lab-app-prod
~~~

Xác nhận generation tăng và backing index mới trở thành write index. Search trên tên stream vẫn phải trả về ba event đã ghi ở generation trước.

### Bước 9. Ghi event sau rollover

~~~http
POST /logs-lab-app-prod/_doc
Content-Type: application/json

{
  "@timestamp": "2026-11-29T09:00:00Z",
  "message": "Application health check passed",
  "service": {
    "name": "api"
  },
  "log": {
    "level": "INFO"
  },
  "request_id": "lab-004",
  "duration_ms": 7
}
~~~

Document mới được ghi vào write index mới. Search qua tên stream phải trả về cả event cũ và event mới.

### Bước 10. Thử duplicate ID

Gửi hai lần request _create cùng một ID. Lần đầu thành công; lần sau nhận conflict. Giải thích vì sao đây là hành vi phù hợp với append-only và xác định ứng dụng nên ghi nhận duplicate như thế nào.

### Bước 11. Kiểm tra lifecycle

Nếu lab đã gắn ILM hoặc Data stream lifecycle, gọi API explain tương ứng. Kiểm tra policy đã được áp dụng cho backing index mới sau rollover chưa. Nếu chưa, xem template pattern và settings của backing index.

## 15. Checklist thiết kế data stream

Trước khi đưa data stream vào production:

- [ ] Workload chủ yếu ghi event mới và có timestamp.
- [ ] Đã quyết định dùng data stream thường hay TSDS.
- [ ] Tên stream và index template pattern được thống nhất.
- [ ] Template có data_stream và priority không xung đột.
- [ ] @timestamp được map thành date hoặc date_nanos.
- [ ] Producer gửi timestamp đúng timezone và đơn vị.
- [ ] Event time và ingest time có semantics riêng.
- [ ] Mapping field được khai báo đủ để tránh dynamic type conflict.
- [ ] Producer dùng create semantics; duplicate ID được xử lý.
- [ ] Bulk client kiểm tra errors và từng item.
- [ ] Đã chọn ILM hoặc Data stream lifecycle phù hợp deployment.
- [ ] Rollover thresholds dựa trên kích thước shard và throughput thực tế.
- [ ] Retention được tính đúng theo rollover/generation time.
- [ ] Có cảnh báo cho lifecycle error và shard allocation.
- [ ] Reader dùng tên data stream thay vì backing index name.
- [ ] Có quy trình backfill và xử lý event đến muộn.
- [ ] Có kế hoạch cập nhật/xóa document ngoại lệ.
- [ ] Quyền producer, reader và operator được tách riêng.

## 16. Bài tập tự kiểm tra

1. Data stream giải quyết vấn đề gì khi lưu log và event tăng liên tục?
2. Backing index là gì và vì sao ứng dụng không nên tự quản lý tên của nó?
3. Write index thay đổi khi nào?
4. Search qua tên data stream đọc dữ liệu từ những index nào?
5. Vì sao mọi document trong data stream phải có @timestamp?
6. @timestamp cần mapping thành những kiểu dữ liệu nào?
7. Phân biệt event time và ingest time. Khi nào nên lưu cả hai?
8. Với data stream thông thường, event có timestamp cũ được ghi vào backing index nào?
9. TSDS khác data stream thông thường ở write routing như thế nào?
10. Vì sao data stream chỉ hỗ trợ create semantics cho Index API và Bulk API?
11. Làm thế nào ghi document có ID do ứng dụng cấp?
12. Khi gặp HTTP 409 lúc create, producer nên xử lý thế nào?
13. Khi nào dùng update by query hoặc thao tác trực tiếp trên backing index?
14. Vì sao index template phải có data_stream?
15. Template thay đổi có tự cập nhật backing indices hiện tại không?
16. Phân biệt ILM và Data stream lifecycle.
17. Vì sao min_age của ILM delete phase không phải thời điểm chính xác từng document đủ tuổi?
18. Khi nào nên dùng index alias thay cho data stream?
19. Những bước nào cần kiểm tra khi rollover không xảy ra?
20. Thiết kế data stream cho audit log có event time, ingest time, retention 90 ngày và duplicate detection.

## 17. Tổng kết

Data stream là lớp quản lý dữ liệu append-only trên nhiều backing indices. Ứng dụng ghi và tìm kiếm qua một tên stream ổn định; Elasticsearch định tuyến ghi vào write index và đọc trên toàn bộ backing indices. Rollover tạo write index mới, còn ILM hoặc Data stream lifecycle quản lý vòng đời backing indices cũ.

Mỗi document phải có @timestamp được map thành date hoặc date_nanos. Hãy phân biệt event time với ingest time, chuẩn hóa timezone và đơn vị timestamp. Data stream thông thường ghi event mới vào write index hiện tại ngay cả khi event có timestamp cũ; TSDS có quy tắc time-bound routing riêng và yêu cầu dimension/metric phù hợp.

Vì data stream hướng đến append-only, Index API và Bulk API dùng create semantics. Nếu workload thường xuyên cập nhật cùng một ID theo kiểu last-write-wins, hãy cân nhắc index alias có write index. Cuối cùng, khai báo index template trước khi tạo stream, kiểm tra mapping trên mọi generation, chọn một lifecycle manager phù hợp và theo dõi rollover, retention cùng lỗi ingest trong vận hành.

### Tài liệu tham khảo

- [Elasticsearch – Data streams](https://www.elastic.co/docs/manage-data/data-store/data-streams)
- [Elasticsearch – Set up a data stream](https://www.elastic.co/docs/manage-data/data-store/data-streams/set-up-data-stream)
- [Elasticsearch – Use a data stream](https://www.elastic.co/docs/manage-data/data-store/data-streams/use-data-stream)
- [Elasticsearch – Data stream lifecycle](https://www.elastic.co/docs/manage-data/lifecycle/data-stream)
- [Elasticsearch – Create a data stream with a lifecycle](https://www.elastic.co/docs/manage-data/lifecycle/data-stream/tutorial-create-data-stream-with-lifecycle)
- [Elasticsearch – Index lifecycle management](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management)
- [Elasticsearch – Time series data streams](https://www.elastic.co/docs/manage-data/data-store/data-streams/time-series-data-stream-tsds)