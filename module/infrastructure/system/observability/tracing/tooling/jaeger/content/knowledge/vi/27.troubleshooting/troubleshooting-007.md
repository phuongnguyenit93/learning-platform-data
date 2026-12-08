# Span không được lưu do mapping, giới hạn tài liệu hoặc backend quá tải

Một trace có thể được ứng dụng gửi thành công qua OTLP nhưng một hoặc nhiều span không xuất hiện trong Jaeger. Nguyên nhân có thể nằm ở pipeline Collector, storage exporter hoặc backend lưu trữ. Với Elasticsearch/OpenSearch, các lỗi thường gặp gồm mapping conflict, mapping explosion, document quá lớn, bulk request vượt giới hạn, write queue bị đầy, disk watermark hoặc backend từ chối ghi vì quá tải.

Điều quan trọng là xác định span dừng ở lớp nào. Receiver chấp nhận OTLP không có nghĩa storage đã ghi bền vững. Bulk API có thể trả HTTP 200 nhưng từng item bên trong vẫn thất bại. Một lỗi mapping có thể chỉ ảnh hưởng những span chứa attribute cụ thể, trong khi phần lớn trace khác vẫn được lưu. Vì vậy, cần điều tra theo Trace ID, thời điểm, exporter logs và kết quả ghi từng document, thay vì chỉ nhìn tổng số request thành công.

## 1. Hiểu đường đi từ OTLP đến storage

Trong Jaeger v2, trace thường đi qua receiver và pipeline dựa trên OpenTelemetry Collector trước khi được ghi vào storage:

```text
Ứng dụng / OpenTelemetry SDK
          |
          | OTLP export
          v
Jaeger v2 OTLP receiver
          |
          v
Processors
  memory_limiter / attributes / batch
          |
          v
Storage exporter
          |
          | bulk hoặc write request
          v
Elasticsearch / OpenSearch / backend khác
          |
          v
Jaeger Query
```

Một số kiến trúc có OpenTelemetry Collector gateway, Kafka hoặc storage-writer riêng giữa receiver và backend. Khi đó phải kiểm tra từng hop. Tên exporter, metric và schema cấu hình phụ thuộc Jaeger v2 distribution cùng phiên bản component đang chạy; không mặc định mọi Jaeger v2 deployment đều dùng cùng một storage exporter.

Các mốc cần phân biệt:

| Mốc | Điều đã được xác nhận | Điều chưa được xác nhận |
|---|---|---|
| OTLP receiver trả success | Request đã được receiver/pipeline chấp nhận theo semantics của component | Span chưa chắc đã được export hoặc lưu |
| Processor hoàn tất | Span đã qua các processor trong pipeline | Exporter có thể chưa gửi hoặc đang queue |
| Exporter báo sent | Exporter đã gửi thành công theo phản hồi mà nó nhận được | Cần kiểm tra backend response và bulk item errors |
| Backend xác nhận item ghi | Document được backend chấp nhận theo write semantics của nó | Replication, refresh và durability còn tùy cấu hình backend |
| Jaeger Query tìm thấy trace | Dữ liệu đã đọc được qua Query path | Không chứng minh mọi span trong trace đều đã được lưu |

Nếu backend trả lỗi, exporter có thể retry, đưa request vào queue hoặc drop dữ liệu tùy component và cấu hình. Hãy kiểm tra log và metric của exporter để biết semantics thực tế; không suy luận từ một HTTP status duy nhất.

## 2. Nhận diện triệu chứng trước khi thay đổi cấu hình

Ghi lại thông tin của một trace bị thiếu:

- Trace ID và Span ID nếu có từ ứng dụng hoặc log.
- Service name, operation, environment và thời điểm gửi.
- Số span dự kiến và số span thực tế xuất hiện trong Jaeger.
- OTLP endpoint, protocol và Collector/Jaeger instance nhận request.
- Phiên bản Jaeger, Collector và Elasticsearch/OpenSearch.
- Index/alias được cấu hình cho trace storage tại thời điểm sự cố.
- Exporter error, backend response body và request ID nếu có.

Phân loại triệu chứng:

| Triệu chứng | Nhóm nguyên nhân cần kiểm tra |
|---|---|
| Mọi span mới đều không xuất hiện | Storage unavailable, exporter auth/network, queue hoặc backend overload |
| Chỉ span có một attribute cụ thể bị mất | Mapping conflict, kiểu dữ liệu không nhất quán hoặc document quá lớn |
| Span của service mới không ghi được sau rollout | Index template cũ, field mapping mới hoặc service/resource attributes mới |
| Bulk request trả thành công nhưng thiếu một số span | Bulk item-level failures hoặc partial write |
| Trace xuất hiện trễ rồi mới đầy đủ | Retry, queue backlog, Kafka lag, indexing/refresh delay |
| Span nhỏ ghi được nhưng span có nhiều event/attributes thất bại | Document size, field count, nested object hoặc payload limit |
| Ghi thất bại đồng thời với disk/heap/queue pressure | Backend overload hoặc cluster block |

Không kết luận storage làm mất span nếu SDK đã sampling/drop trước khi export hoặc Collector filter đã loại span. Kiểm tra receiver accepted/refused, processor drop và exporter sent/failed để phân biệt.

## 3. Mapping trong Elasticsearch/OpenSearch là gì?

Mapping mô tả cách backend hiểu các field trong document: kiểu dữ liệu, cách index, analyzer, cấu trúc object và các tùy chọn tìm kiếm. Trace storage chuyển span cùng metadata thành document hoặc cấu trúc lưu trữ tương ứng. Khi một field được tạo với kiểu dữ liệu không tương thích, backend có thể từ chối document mới.

Ví dụ, một service gửi attribute `http.status_code` dưới dạng số nguyên, nhưng một service khác gửi cùng key dưới dạng chuỗi:

```json
{
  "attributes": {
    "http.status_code": 200
  }
}
```

Một document khác có thể gửi:

```json
{
  "attributes": {
    "http.status_code": "OK"
  }
}
```

Nếu mapping đã xác định field đó là numeric, giá trị chuỗi có thể gây lỗi parsing. Ngược lại, nếu field được map là keyword/string thì giá trị số có thể được coercion hay bị từ chối tùy mapping và backend settings. Cần xem lỗi thực tế thay vì đoán.

Mapping conflict cũng xảy ra khi cùng một field lúc là scalar, lúc là object:

```json
{ "client": "mobile" }
```

```json
{ "client": { "name": "mobile", "version": "5.2" } }
```

Backend không thể dùng cùng một field path như vừa chuỗi vừa object trong một mapping thông thường. Hãy chuẩn hóa schema hoặc đổi tên field trước khi ghi.

## 4. Mapping conflict do kiểu attribute không nhất quán

OpenTelemetry attributes có thể đến từ nhiều ngôn ngữ và instrumentation libraries. Một service có thể gửi integer, service khác gửi string, hoặc cùng một key thay đổi kiểu sau khi nâng cấp thư viện.

Các trường hợp thường gặp:

- Integer so với string: `retry.count = 3` và `retry.count = "three"`.
- Boolean so với string: `cache.hit = true` và `cache.hit = "true"`.
- Timestamp/date so với text: một service gửi timestamp, service khác gửi tên trạng thái.
- Scalar so với object: `user` là chuỗi ở một nơi nhưng là object ở nơi khác.
- Array có phần tử không cùng kiểu hoặc cấu trúc thay đổi.
- Attribute được tái sử dụng với ý nghĩa khác giữa hai service.

Để khắc phục, thống nhất semantic meaning và kiểu dữ liệu trước khi export. Có thể dùng Collector attributes/transform processor để rename hoặc convert một số field khi component hỗ trợ; nhưng cần kiểm tra khả năng convert và semantics của processor đúng phiên bản. Nếu hai field có ý nghĩa khác nhau, dùng key riêng như `client.name` và `client.id` thay vì ép chúng vào một field.

Không chuyển tất cả attribute thành string một cách máy móc. Làm vậy có thể tránh một số conflict nhưng làm mất khả năng numeric range query, sort hoặc aggregation. Chuẩn hóa theo semantic conventions và use case truy vấn.

## 5. Mapping explosion và giới hạn số field

Mapping explosion xảy ra khi index liên tục phát sinh field mới. Nguồn phổ biến là attribute key động, ví dụ mỗi khách hàng hoặc mỗi request tạo một tên field riêng:

```text
customer_1001.region
customer_1002.region
customer_1003.region
...
```

Hoặc instrumentation chuyển toàn bộ key từ một map không kiểm soát thành document fields. Số lượng field tăng làm mapping lớn, tăng heap/cluster-state pressure và cuối cùng có thể chạm giới hạn field của backend. Khi vượt giới hạn, backend thường từ chối field mới hoặc document tùy cấu hình và phiên bản.

Phân biệt **field cardinality** với **mapping field count**:

- Field count là số tên field được khai báo trong mapping.
- Cardinality là số giá trị khác nhau của một field.

Một field `user.id` có hàng triệu giá trị khác nhau có thể gây vấn đề cardinality/aggregation, nhưng không nhất thiết tạo hàng triệu mapping fields. Ngược lại, một attribute map sinh hàng nghìn tên key khác nhau làm mapping field count tăng nhanh.

Kiểm tra mapping và field count:

```http
GET /jaeger-*/_mapping
GET /jaeger-*/_field_caps?fields=*
```

Tên index prefix có thể khác theo storage config. API `_field_caps` có thể trả dữ liệu lớn trên index rộng; giới hạn phạm vi theo index/time window nếu backend hỗ trợ. Dùng monitoring/API phù hợp để đếm mapping fields thay vì tải toàn bộ mapping vào terminal trong production.

## 6. Kiểm tra index template và alias

Jaeger storage thường phụ thuộc index mapping/template được tạo trước hoặc được quản lý theo quy trình triển khai. Nếu template không được áp dụng cho index mới, backend có thể dynamic-map field theo document đầu tiên; các document sau với kiểu khác sẽ lỗi.

Kiểm tra:

1. Alias/index hiện tại mà Jaeger exporter ghi vào.
2. Index mới nhất được tạo có template dự kiến không.
3. Template pattern có khớp index prefix và rollover naming không.
4. Template priority có bị template khác ghi đè không.
5. Mapping của index cũ và index mới có khác nhau không.
6. Job bootstrap/init Jaeger storage có chạy thành công không.
7. Quyền của identity storage exporter có đủ để ghi document nhưng không bị nhầm với quyền quản trị template.

Ví dụ kiểm tra index template trong Elasticsearch/OpenSearch (API cụ thể có thể khác theo phiên bản):

```http
GET /_index_template
GET /_index_template/jaeger*
GET /_cat/aliases?v
GET /_cat/indices/jaeger-*?v
```

Nếu deployment dùng legacy template API hoặc custom index management, kiểm tra API tương ứng. Không áp dụng template Jaeger từ một release khác mà chưa xác nhận schema tương thích; field names và index layout có thể thay đổi giữa phiên bản storage.

## 7. Mapping đã tạo thường không thể đổi kiểu trực tiếp

Trong Elasticsearch/OpenSearch, một field đã được index với kiểu dữ liệu nhất định thường không thể đổi sang kiểu không tương thích bằng một update mapping đơn giản. Ví dụ field numeric không thể chuyển trực tiếp thành object trong cùng index.

Quy trình xử lý an toàn thường là:

1. Xác định field gây conflict và mapping hiện tại.
2. Xác định schema đúng cần dùng cho dữ liệu mới.
3. Cập nhật index template cho index tương lai.
4. Chọn cách tạo index mới/rollover có mapping đúng.
5. Nếu cần giữ dữ liệu cũ, lập kế hoạch reindex hoặc transform sang index mới.
6. Kiểm tra alias/read path của Jaeger có trỏ đến đúng index set.
7. Chỉ xóa index cũ sau khi đã xác minh backup, retention và khả năng rollback.

Đừng xóa index production chỉ để mapping được tạo lại. Điều đó có thể làm mất lịch sử trace và phá vỡ khả năng điều tra. Reindex có thể tốn thời gian, disk và CPU; thực hiện theo quy trình backend, với snapshot và cửa sổ vận hành phù hợp.

## 8. Dynamic mapping và kiểm soát attribute

Dynamic mapping tiện lợi khi document có field mới, nhưng không phù hợp với attribute keys không được kiểm soát. Có thể giảm rủi ro bằng cách:

- Chuẩn hóa resource/span attribute keys theo semantic conventions.
- Dùng allowlist cho field được phép index/search.
- Rename key động thành một field ổn định và giữ giá trị ở dạng phù hợp.
- Dùng cấu trúc map/flattened nếu backend và Jaeger query model hỗ trợ.
- Dùng `dynamic: false` hoặc mapping policy phù hợp cho vùng dữ liệu không cần index, sau khi xác nhận tác động tìm kiếm.
- Giới hạn số field mới và cảnh báo mapping growth.

Lưu ý: `dynamic: false` có thể giữ field trong `_source` nhưng không tạo field indexable theo cách người dùng mong đợi. Điều này có thể làm attribute không tìm được bằng Query filter. Chọn policy dựa trên truy vấn cần hỗ trợ; không tắt dynamic mapping toàn index mà chưa thử nghiệm.

Collector transform/attributes processor có thể lọc hoặc chuẩn hóa một số attribute trước storage. Trước khi drop field, đánh giá liệu field đó có cần cho incident response, compliance hoặc correlation không. Ghi lại lý do và owner của policy.

## 9. Document quá lớn và giới hạn payload

Một span có thể chứa nhiều attributes, events, links, exception stack trace hoặc giá trị text lớn. Khi chuyển thành storage document, payload có thể vượt giới hạn của backend, proxy hoặc exporter. Các giới hạn cần phân biệt:

| Giới hạn | Nằm ở đâu | Dấu hiệu |
|---|---|---|
| OTLP request/message size | SDK, receiver hoặc gRPC/HTTP server | Client export lỗi trước khi pipeline xử lý đầy đủ |
| Collector batch/request size | Processor hoặc exporter | Batch quá lớn, request bị từ chối hoặc chia lô không như dự kiến |
| Proxy/load balancer body size | Ingress/gateway giữa Collector và backend | HTTP 413 hoặc connection reset |
| Bulk request size | Elasticsearch/OpenSearch HTTP endpoint | Bulk request bị từ chối dù một document riêng có thể hợp lệ |
| Document/field limits | Backend mapping/indexing | Một item cụ thể thất bại vì document quá lớn, field/nested limit hoặc parse error |
| Storage-specific limits | Backend/plugin | Error code hoặc exception riêng của backend |

HTTP 413 thường gợi ý request body vượt giới hạn ở một lớp HTTP. Nhưng bulk API có thể nhận toàn bộ request và trả HTTP 200 trong khi một item bị lỗi do mapping hoặc document-level constraints. Hãy xem response body/item status, không chỉ status code của HTTP request.

## 10. Vì sao một span có thể tạo document quá lớn?

Các nguồn phổ biến:

- Exception stack trace dài hoặc lặp lại nhiều lần.
- Request/response body được ghi nhầm thành span attribute.
- SQL statement hoặc query parameter có nội dung lớn.
- Baggage hoặc attribute chứa JSON lồng nhiều cấp.
- Span events quá nhiều hoặc event chứa payload lớn.
- Array/list được ghi toàn bộ vào attribute.
- Binary/base64 data hoặc nội dung log được gắn vào span.
- Một trace có quá nhiều span khiến bulk batch tổng thể lớn, dù từng span riêng vẫn bình thường.

Tracing nên lưu metadata cần cho correlation và chẩn đoán, không phải thay thế hệ thống log hoặc object storage. Thay vì gắn toàn bộ request body, lưu một request ID hoặc object reference an toàn; thay vì lưu toàn bộ SQL có dữ liệu nhạy cảm, lưu operation/template và các thuộc tính đã redact.

Không chia một span thành nhiều span giả chỉ để né document limit. Hãy giảm hoặc chuẩn hóa payload tại instrumentation/Collector, đồng thời giữ lại những thuộc tính cần thiết để phân tích.

## 11. Bulk API có thể thành công một phần

Elasticsearch/OpenSearch Bulk API xử lý nhiều action trong một request. Một HTTP response thành công không đồng nghĩa mọi item thành công. Response có thể có cờ `errors: true` và danh sách item với status/error riêng.

Ví dụ minh họa:

```json
{
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "jaeger-span-2026.12.09",
        "status": 201
      }
    },
    {
      "index": {
        "_index": "jaeger-span-2026.12.09",
        "status": 400,
        "error": {
          "type": "mapper_parsing_exception",
          "reason": "failed to parse field"
        }
      }
    }
  ]
}
```

Response này là ví dụ rút gọn, không phải schema cố định của mọi backend. Một số exporter chỉ log lỗi tóm tắt hoặc gộp lỗi; cần bật log đủ chi tiết trong staging để xác định item/field gây lỗi mà không ghi dữ liệu nhạy cảm. Nếu exporter chỉ nhận HTTP status, kiểm tra cách storage client diễn giải `errors` và item response.

## 12. Các lỗi backend thường gặp và ý nghĩa

| Lỗi/status thường thấy | Khả năng | Điều cần xác minh |
|---|---|---|
| `mapper_parsing_exception` | Giá trị không khớp mapping hoặc cấu trúc field thay đổi | Field path, expected type, actual value type |
| `strict_dynamic_mapping_exception` | Mapping không cho phép field mới | Template dynamic policy và attribute keys |
| `Limit of total fields [N] has been exceeded` | Mapping field count chạm giới hạn | Field growth, dynamic keys và index template |
| `document_parsing_exception` | Document có field/value không hợp lệ | Lỗi parsing cụ thể và payload đã redact |
| `entity_too_large` hoặc HTTP `413` | Request/document vượt giới hạn một lớp | Xác định proxy, HTTP server, bulk request hay backend |
| HTTP `429` / `rejected_execution_exception` | Backend quá tải hoặc queue/thread pool đầy | Write queue, CPU, heap, indexing pressure |
| `circuit_breaking_exception` | Backend bảo vệ bộ nhớ khỏi request tiêu thụ quá mức | Heap, request size, aggregation/bulk và concurrency |
| `cluster_block_exception` | Index/cluster đang bị block, có thể do disk watermark hoặc read-only state | Disk watermarks, index blocks và cluster health |
| HTTP `503` / timeout | Node/service không sẵn sàng hoặc request vượt deadline | Node health, network, load balancer và backend logs |

Tên exception và status có thể khác giữa Elasticsearch/OpenSearch version. Dùng nguyên văn backend error làm bằng chứng; không map mọi HTTP 400 thành mapping conflict hoặc mọi HTTP 429 thành thiếu CPU.

## 13. Phát hiện backend quá tải

Backend overload thường biểu hiện bằng sự kết hợp của queue growth, rejection, latency và tài nguyên:

- Write thread-pool queue hoặc indexing pressure tăng.
- Rejected write/bulk count tăng.
- Bulk latency và storage exporter retry tăng.
- Heap pressure/GC kéo dài hoặc circuit breaker trip.
- CPU saturation, disk I/O cao hoặc disk gần watermark.
- Shard allocation/recovery kéo dài.
- Node rời cluster, replica unavailable hoặc cluster health chuyển vàng/đỏ.
- Kafka consumer lag tăng vì storage writer không thể ghi kịp.

Không chỉ nhìn CPU. Disk I/O hoặc heap pressure có thể là giới hạn dù CPU chưa cao. Một cluster có thể trả 429 khi thread pool queue đầy; retry dồn dập sẽ làm tình hình tệ hơn nếu không có backoff và capacity.

## 14. Kiểm tra cluster health, node và write queue

Với Elasticsearch/OpenSearch, các API sau hữu ích nếu operator có quyền đọc:

```http
GET /_cluster/health
GET /_cat/nodes?v
GET /_cat/indices/jaeger-*?v
GET /_cat/shards/jaeger-*?v
GET /_cat/thread_pool/write?v
GET /_nodes/stats/jvm,process,fs,thread_pool,indices
```

Index prefix và API endpoint phụ thuộc storage configuration/backend version. Một số phiên bản dùng thread pool names hoặc indexing pressure metrics khác nhau. Không gọi API quản trị liên tục với tần suất cao; dùng Prometheus exporter/monitoring integration để theo dõi dài hạn.

Kiểm tra tối thiểu:

1. Cluster có node nào rời hoặc đang join/recover không.
2. Primary/replica shard có unassigned không.
3. Disk có vượt high/flood-stage watermark không.
4. Write queue và rejected count có tăng không.
5. Heap/GC có kéo dài không.
6. Index có bị read-only block không.
7. Có bulk request lớn hoặc concurrent write tăng đột biến không.

Nếu disk watermark kích hoạt read-only block, giải phóng disk và xử lý block theo hướng dẫn backend sau khi nguyên nhân đã được giải quyết. Không chỉ xóa block trong khi disk vẫn đầy; backend có thể block lại và nguy cơ mất dữ liệu tiếp tục.

## 15. Phân biệt mapping failure với overload

Mapping failure thường gắn với một field/value hoặc nhóm document nhất định; overload thường ảnh hưởng rộng theo thời gian và tải. Tuy nhiên, cả hai có thể xảy ra cùng lúc.

| Bằng chứng | Mapping/document issue | Backend overload |
|---|---|---|
| HTTP/item error | 400 parsing/mapping, strict dynamic field | 429, 503, timeout, rejection |
| Phạm vi | Một field, một service hoặc payload cụ thể | Nhiều service/đa số request trong cùng khoảng thời gian |
| Tương quan tải | Có thể xảy ra cả khi tải thấp | Thường tăng khi traffic/queue/resource pressure tăng |
| Tài nguyên backend | Có thể bình thường | CPU/heap/disk/queue thường bất thường |
| Cách xử lý | Chuẩn hóa schema/template hoặc giảm payload | Giảm áp lực, khôi phục capacity, backoff và xử lý backlog |

Một mapping conflict không tự hết khi tăng replica. Ngược lại, tăng field limit không giải quyết write queue bị đầy. Xác định exception và metric tương ứng trước khi thay đổi.

## 16. Điều tra một span cụ thể từ Collector đến backend

Quy trình đề xuất:

1. Lấy Trace ID, Span ID, service name và timestamp từ ứng dụng.
2. Kiểm tra SDK export result và sampling decision.
3. Kiểm tra Collector receiver accepted/refused spans.
4. Kiểm tra processor filter/drop và memory limiter.
5. Kiểm tra exporter sent/failed spans, queue size và retry logs.
6. Tìm backend bulk response hoặc error log cùng thời điểm.
7. Nếu bulk có partial errors, xác định item status, index và field path gây lỗi.
8. Kiểm tra mapping của index đích và template đã áp dụng.
9. Kiểm tra document/request size nếu lỗi liên quan payload limit.
10. Kiểm tra write queue, rejection, heap, disk và cluster health nếu backend overload.
11. Sau khi sửa, gửi một trace canary có attribute kiểm soát và xác minh đủ span qua Query.

Không ghi toàn bộ span payload hoặc exception body có dữ liệu nhạy cảm vào ticket/chat. Dùng Trace ID, error type, field path và một giá trị giả/đã redact để mô tả lỗi.

## 17. Remediation cho mapping conflict và mapping explosion

Thực hiện theo thứ tự:

1. Xác định field path, mapping hiện tại và kiểu dữ liệu thực tế từ các producer.
2. Xác định semantic meaning chuẩn của field.
3. Chuẩn hóa instrumentation hoặc Collector transform để tất cả producer gửi cùng kiểu.
4. Rename các field có ý nghĩa khác nhau thay vì tái sử dụng key.
5. Cập nhật index template cho index mới/rollover.
6. Nếu index hiện tại không thể đổi kiểu, lập kế hoạch index mới và reindex dữ liệu cần giữ.
7. Thử với canary service và document mẫu trước khi rollout toàn bộ.
8. Theo dõi mapping field count và lỗi parsing sau thay đổi.

Chỉ tăng `index.mapping.total_fields.limit` khi đã xác định field growth là có chủ đích, mapping được kiểm soát và backend đủ tài nguyên. Tăng giới hạn mà vẫn để dynamic keys không kiểm soát chỉ trì hoãn lỗi và có thể làm cluster-state/heap pressure nặng hơn.

## 18. Remediation cho document quá lớn

Ưu tiên giảm dữ liệu không cần thiết tại nguồn hoặc Collector:

- Không gắn request/response body lớn vào span attributes.
- Rút gọn stack trace hoặc chỉ giữ exception fields cần cho điều tra.
- Giới hạn số event/attribute và kích thước từng giá trị.
- Redact hoặc bỏ dữ liệu nhạy cảm trước khi export.
- Dùng reference/request ID thay cho payload nguyên bản.
- Chuẩn hóa JSON/map sâu thành một số field có ý nghĩa.
- Chọn OTLP batch size phù hợp với giới hạn request của receiver/proxy/backend.

Giảm batch size có thể khắc phục bulk request quá lớn do tổng hợp nhiều document, nhưng không giải quyết một document/span đơn lẻ vượt giới hạn. Nếu một span riêng quá lớn, cần giảm payload span. Đừng tăng giới hạn proxy/backend trước khi xác định request nào vượt giới hạn và tác động bộ nhớ của việc tăng.

## 19. Remediation khi backend quá tải

Khi đã chứng minh backend là bottleneck:

- Khôi phục node unhealthy và xử lý shard allocation/recovery.
- Kiểm tra disk capacity, watermark và I/O throughput.
- Giảm burst bằng batch/queue phù hợp, backoff và rate control.
- Scale data nodes hoặc indexing capacity dựa trên benchmark và backend guidance.
- Kiểm tra shard count/size, replica và rollover policy.
- Tối ưu index mapping để giảm field và indexing overhead.
- Tách read/query load khỏi write path nếu kiến trúc hỗ trợ.
- Kiểm soát consumer concurrency để không đẩy nhiều write hơn backend có thể xử lý.
- Theo dõi retry queue và Kafka retention để backlog không hết hạn trước khi xử lý.

Không tắt replica, durability hoặc authentication để tăng throughput một cách tùy tiện. Không retry không giới hạn khi backend trả 429/503; dùng exponential backoff, giới hạn queue và cảnh báo queue gần đầy. Nếu cần sampling/rate reduction trong incident, ghi rõ mức mất coverage và thời gian áp dụng.

## 20. Khả năng phục hồi và replay dữ liệu

Nếu pipeline dùng Kafka hoặc persistent exporter queue, dữ liệu có thể replay sau khi backend phục hồi, nhưng chỉ khi record vẫn còn trong retention và offset/queue state chưa bị loại bỏ. Cần kiểm tra:

- Consumer offset/commit semantics.
- Kafka retention và dung lượng còn lại.
- Dead-letter queue hoặc failed request handling nếu có.
- Exporter retry/queue capacity và persistence.
- Duplicate behavior khi replay sau khi backend đã ghi một phần.
- Cách xác định khoảng thời gian/partition cần replay.

Không tự reset consumer offset hoặc replay toàn topic trên production mà chưa có kế hoạch. Replay có thể ghi duplicate, tạo tải đột biến và làm backend quá tải lần nữa. Nếu exporter không hỗ trợ DLQ, cần xác định liệu lỗi document có bị drop hay retry; không giả định message được lưu lại tự động.

## 21. Các truy vấn kiểm tra mẫu

### Xem mapping của index

```http
GET /jaeger-span-*/_mapping
```

### Tìm field capabilities

```http
GET /jaeger-span-*/_field_caps?fields=service.name,span.name,attributes.*
```

### Xem index và shard

```http
GET /_cat/indices/jaeger-span-*?v
GET /_cat/shards/jaeger-span-*?v
```

### Xem template

```http
GET /_index_template
```

### Xem write thread pool và node pressure

```http
GET /_cat/thread_pool/write?v
GET /_nodes/stats/jvm,fs,thread_pool,indices
```

Các tên index như `jaeger-span-*` chỉ là ví dụ. Jaeger storage có thể dùng index prefix và schema khác; xác minh index thực tế từ cấu hình và alias. Dùng account read-only có phạm vi phù hợp, không dùng admin credential trong ứng dụng hoặc dashboard.

## 22. Bài thực hành: tái hiện và xử lý lỗi mapping trong staging

Thực hiện trong một cluster staging có thể khôi phục:

1. Ghi lại mapping/template và index prefix hiện tại.
2. Tạo một service canary gửi span với attribute `demo.status` có kiểu số.
3. Gửi một document thử nghiệm khác dùng cùng key nhưng kiểu chuỗi trong index test riêng, không dùng index production.
4. Quan sát backend bulk item error và lưu error type/field path.
5. Kiểm tra mapping để xác nhận kiểu field đã được cố định.
6. Chuẩn hóa attribute ở instrumentation hoặc Collector transform thành một kiểu thống nhất.
7. Tạo index test mới với template phù hợp và gửi lại trace canary.
8. Xác minh trace ID và span xuất hiện đầy đủ trong Jaeger Query.
9. Thử thêm nhiều key động trong index test để quan sát mapping growth; không tăng field limit trong bài thực hành.
10. Tạo span có payload lớn trong môi trường test và xác định giới hạn phát sinh ở SDK, receiver, proxy, bulk hay backend.
11. Khôi phục index test và ghi lại cách phát hiện, nguyên nhân và biện pháp.

## 23. Bài thực hành: phân biệt backend overload với mapping lỗi

Trong staging, tạo hai tình huống riêng biệt:

**Tình huống A — Mapping conflict**

- Gửi một attribute có kiểu không nhất quán giữa hai trace thử.
- Xác nhận lỗi tập trung ở document chứa field đó.
- Kiểm tra mapping và bulk item response.
- Chuẩn hóa kiểu dữ liệu rồi xác minh trace mới ghi được.

**Tình huống B — Backend overload có kiểm soát**

- Tạo tải tăng dần trong giới hạn đã định.
- Theo dõi write queue, rejection, latency, heap và disk.
- Xác nhận exporter retry/queue hoạt động theo cấu hình.
- Dừng tải và quan sát backlog drain sau khi backend phục hồi.

Kết quả đạt yêu cầu khi người học giải thích được vì sao tình huống A cần sửa schema/template, còn tình huống B cần phục hồi capacity và điều tiết tải. Không thực hiện stress test, cố tình làm đầy disk hoặc thay đổi mapping production để tái hiện lỗi.

## 24. Checklist production

- [ ] Có thể lần theo Trace ID từ SDK đến receiver, processor, exporter và backend.
- [ ] Theo dõi receiver accepted/refused và exporter sent/failed spans.
- [ ] Có log hoặc metric nhận diện bulk partial failures.
- [ ] Index template và alias được kiểm tra khi rollout Jaeger/storage version.
- [ ] Attribute keys và kiểu dữ liệu được chuẩn hóa giữa service.
- [ ] Mapping field growth và field limit có cảnh báo.
- [ ] Dynamic mapping không nhận key động không kiểm soát.
- [ ] Document size, OTLP request size và bulk request size được phân biệt.
- [ ] Span không chứa request body, SQL hoặc payload lớn không cần thiết.
- [ ] Backend write/read queue, rejection, heap, disk và shard health được giám sát.
- [ ] Retry/backoff/queue có giới hạn và có cảnh báo backlog.
- [ ] Có kế hoạch reindex/rollover và backup trước khi thay mapping.
- [ ] Replay/Kafka offset chỉ được thao tác theo runbook đã kiểm chứng.
- [ ] Có trace canary xác minh đủ span sau khi backend phục hồi.
- [ ] Error logs và ticket không chứa dữ liệu nhạy cảm.
- [ ] Đã diễn tập mapping conflict, document-too-large và overload trong staging.

Span không được lưu có thể do mapping conflict, mapping explosion, document vượt giới hạn hoặc backend quá tải. Cách xử lý phụ thuộc bằng chứng: lỗi parsing/item-level thường yêu cầu chuẩn hóa attribute và template; lỗi kích thước cần giảm payload hoặc điều chỉnh giới hạn đúng lớp; 429, rejection, circuit breaker và disk block cần phục hồi capacity cùng điều tiết tải. Luôn theo dõi cả receiver, exporter và backend response, vì OTLP success hoặc bulk HTTP 200 không tự chứng minh mọi span đã được ghi. Sau khi khắc phục, dùng trace canary để xác minh đầy đủ đường đi đến Jaeger Query.

## Tài liệu tham khảo

- [Jaeger v2 - Storage configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 - Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [OpenTelemetry Collector - Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [OpenTelemetry Collector - Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [Elasticsearch - Mapping](https://www.elastic.co/guide/en/elasticsearch/reference/current/mapping.html)
- [Elasticsearch - Mapping limits](https://www.elastic.co/guide/en/elasticsearch/reference/current/mapping-settings-limit.html)
- [Elasticsearch - Bulk API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-bulk.html)
- [Elasticsearch - Cluster health API](https://www.elastic.co/guide/en/elasticsearch/reference/current/cluster-health.html)
- [OpenSearch - Mapping](https://docs.opensearch.org/latest/field-types/)
- [OpenSearch - Bulk API](https://docs.opensearch.org/latest/api-reference/document-apis/bulk/)
