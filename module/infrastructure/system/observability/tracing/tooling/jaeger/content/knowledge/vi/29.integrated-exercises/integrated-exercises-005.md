# Điều tra lỗi dây chuyền bằng trace, log và metric liên quan

Một request đi qua nhiều service có thể tạo ra lỗi dây chuyền: database phản hồi chậm, service phụ thuộc bắt đầu timeout, service gọi phía trên retry, hàng đợi request tăng và cuối cùng API gateway trả lỗi cho người dùng. Mỗi hệ thống quan sát chỉ cho thấy một phần của sự cố. Metric cho biết thời điểm và phạm vi ảnh hưởng; log ghi lại sự kiện cụ thể; distributed trace cho thấy quan hệ gọi và thời gian xử lý giữa các service.

Bài thực hành này kết hợp Jaeger v2 với hệ thống log và metrics để điều tra một sự cố xuyên nhiều service. Jaeger lưu và truy vấn trace; log và metric thường được lưu ở backend riêng như Loki/Elasticsearch và Prometheus. Ta liên kết chúng bằng Trace ID, Span ID, timestamp, service name, environment và exemplar hoặc liên kết từ dashboard. Không giả định Jaeger tự lưu log hay metric chỉ vì trace hiển thị được các thuộc tính tương ứng.

## 1. Mục tiêu của bài thực hành

Sau bài này, người học có thể:

- Xác định phạm vi và thời điểm bắt đầu của sự cố từ dashboard metrics.
- Tìm trace đại diện trong Jaeger Query/UI bằng service, operation, thời gian và trạng thái lỗi.
- Đọc waterfall, parent-child spans, duration, events và status để tìm đoạn xử lý bất thường.
- Mở log có cùng Trace ID/Span ID để biết exception, timeout hoặc retry cụ thể.
- Dùng PromQL hoặc dashboard metrics để kiểm chứng mức độ ảnh hưởng và saturation.
- Phân biệt triệu chứng ở service phía trên với nguyên nhân ở dependency phía dưới.
- Ghi lại giả thuyết, bằng chứng, nguyên nhân gốc và hành động khắc phục.

Điều tra phải dựa trên bằng chứng từ nhiều tín hiệu. Một span chậm chưa đủ chứng minh database là nguyên nhân; một log timeout chưa cho biết request đã chờ ở hop nào; một biểu đồ CPU cao không chứng minh CPU là bottleneck. Hãy nối các dữ kiện theo cùng khoảng thời gian và cùng request/trace.

## 2. Kịch bản lỗi dây chuyền

Ta dùng một hệ thống thương mại điện tử đơn giản gồm gateway, order service, inventory service và database:

~~~text
Client
  |
  v
API Gateway
  |
  v
Order Service
  |              \
  |               \--> Payment Service (không lỗi trong kịch bản)
  v
Inventory Service
  |
  v
Inventory Database
~~~

Trong giờ cao điểm, truy vấn database của Inventory Service chậm bất thường. Connection pool dần cạn, request chờ lấy connection lâu, sau đó timeout. Order Service có retry cho một số lỗi tạm thời; các lần retry làm tăng tải lên Inventory Service. Gateway phải chờ Order Service lâu hơn deadline của nó và bắt đầu trả HTTP 504. Người dùng chỉ nhìn thấy checkout thất bại, trong khi nguyên nhân bắt đầu ở database connection pool hoặc truy vấn inventory.

Các dấu hiệu có thể xuất hiện:

| Tín hiệu | Quan sát ban đầu | Câu hỏi cần trả lời |
|---|---|---|
| Metrics gateway | Tỷ lệ 5xx/504 tăng, p95 latency tăng | Lỗi bắt đầu ở gateway hay upstream? |
| Metrics order | Request duration và retry count tăng | Order đang chờ dependency nào? |
| Metrics inventory | Request rate tăng, timeout và connection pool wait tăng | Tăng tải do traffic thật hay retry? |
| Metrics database | Query latency, active connections hoặc pool wait tăng | Backend có đang bão hòa? |
| Logs | context deadline exceeded, connection acquire timeout, retry warnings | Lỗi nào xuất hiện đầu tiên? |
| Traces | Span inventory/database kéo dài, nhiều attempt hoặc lỗi ở child span | Hop nào chiếm critical path? |

Đây là tình huống giả lập để học quy trình. Trong hệ thống thực tế, nguyên nhân có thể là lock contention, storage I/O, network, DNS, connection pool misconfiguration, một deployment mới hoặc một dependency khác.

## 3. Vai trò của trace, log và metric

| Tín hiệu | Cung cấp thông tin gì? | Câu hỏi điển hình |
|---|---|---|
| Trace | Quan hệ parent-child, thứ tự gọi, duration từng span, lỗi gắn với request | Request bị chậm ở service/hop nào? |
| Log | Thông điệp chi tiết, exception, retry attempt, SQL error code, request context | Thành phần đã gặp sự kiện gì và vì sao? |
| Metric | Xu hướng theo thời gian, tỷ lệ, phân vị, số lượng và saturation | Bao nhiêu request bị ảnh hưởng, bắt đầu lúc nào, tài nguyên nào cạn? |

Trace thường có độ chi tiết theo từng request nhưng không nhất thiết đại diện cho toàn bộ traffic do sampling. Log có thể ghi chi tiết sự kiện nhưng dễ thiếu quan hệ xuyên service nếu không có context. Metric tổng hợp được toàn bộ traffic nhưng không giải thích một request cụ thể. Kết hợp cả ba giúp vừa thấy bức tranh toàn cục vừa theo được request đại diện.

## 4. Chuẩn bị correlation giữa ba tín hiệu

Trước khi điều tra, xác nhận ứng dụng có truyền trace context và ghi ID vào log. OpenTelemetry SDK thường dùng W3C Trace Context (traceparent, tracestate) để truyền Trace ID và Span ID qua HTTP/gRPC hoặc message propagation.

Các trường nên có trong structured logs:

| Trường | Ý nghĩa |
|---|---|
| service.name hoặc service | Tên service phát log |
| trace_id | Trace ID đang xử lý |
| span_id | Span hiện tại |
| trace_flags | Sampling/trace flags nếu ứng dụng ghi |
| request_id | ID request nghiệp vụ hoặc gateway nếu có |
| timestamp | Thời điểm có timezone hoặc UTC rõ ràng |
| severity | Mức độ log |
| deployment.environment.name | Môi trường chạy |

Tên field cụ thể tùy logging framework và backend. Một số hệ thống dùng traceId, spanId, trace_id hoặc nested object. Hãy thống nhất schema và cấu hình log backend để có thể tìm kiếm theo ID.

Ví dụ log JSON đã rút gọn:

~~~json
{
  "timestamp": "2026-12-09T08:14:22.481Z",
  "severity": "ERROR",
  "service": "inventory-service",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "req-7f31",
  "message": "Timed out acquiring database connection",
  "pool_active": 40,
  "pool_max": 40
}
~~~

Ví dụ chỉ minh họa cấu trúc. Không ghi access token, cookie, request body, dữ liệu cá nhân hoặc SQL literal nhạy cảm vào log chỉ để tiện correlation. Trace ID và Span ID nên được log từ active context, không tự sinh một ID khác không liên quan.

## 5. Chuẩn bị metrics có thể đối chiếu

Các service nên expose RED metrics (Rate, Errors, Duration) và các chỉ số saturation cho dependency:

- Request rate theo service/route/status class.
- Error rate và timeout count.
- Duration histogram để tính p50/p95/p99.
- Retry attempts và retry exhaustion.
- Connection pool active/idle/waiters/timeouts.
- Database query latency, active connections, lock wait hoặc queue nếu có.
- CPU, memory, throttling, restart và network errors.

Ví dụ tên metric có thể khác theo instrumentation. PromQL dưới đây giả định ứng dụng expose http_server_request_duration_seconds với các label service_name, http_route và http_response_status_code:

~~~promql
# Request rate của từng service trong 5 phút
sum by (service_name) (
  rate(http_server_request_duration_seconds_count[5m])
)

# Tỷ lệ HTTP 5xx theo service
sum by (service_name) (
  rate(http_server_request_duration_seconds_count{http_response_status_code=~"5.."}[5m])
)
/
sum by (service_name) (
  rate(http_server_request_duration_seconds_count[5m])
)

# p95 latency theo service và route
histogram_quantile(
  0.95,
  sum by (le, service_name, http_route) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

Đây là ví dụ theo metric histogram phổ biến, không phải tên metric đảm bảo có sẵn trong mọi Jaeger v2 deployment. Xác minh metric names và labels từ Prometheus trước khi sử dụng. Không đưa Trace ID, Span ID, user ID hoặc request ID vào metric labels vì cardinality có thể tăng không kiểm soát; dùng log/trace để tìm request cụ thể.

## 6. Đồng bộ thời gian và chọn cửa sổ điều tra

Trace, log và metric cần có timestamp đáng tin cậy. Đồng bộ đồng hồ node/container bằng NTP hoặc cơ chế thời gian của hạ tầng. Lưu timestamp ở UTC hoặc kèm timezone rõ ràng. Nếu các máy lệch đồng hồ, thứ tự log giữa service có thể gây hiểu nhầm và span có thể trông như bắt đầu trước parent.

Khi sự cố xảy ra:

1. Ghi nhận thời điểm alert đầu tiên và thời điểm người dùng báo lỗi.
2. Chọn một cửa sổ trước và sau thời điểm đó, ví dụ 10 phút trước đến 15 phút sau.
3. Xác định timezone của dashboard và log backend.
4. Dùng cùng time range để tìm trace và log.
5. Mở rộng cửa sổ nếu cần tìm baseline trước sự cố.

Đừng chỉ tìm đúng phút có alert. Trace có thể đến storage trễ do queue hoặc indexing; log có thể được ship trễ; metric scrape cũng có chu kỳ. Cần xem cả ingestion/indexing delay và timestamp event thực tế.

## 7. Bước một: xác định phạm vi bằng metrics

Bắt đầu từ dashboard tổng quan:

- Gateway request rate có tăng bất thường không?
- Error ratio bắt đầu tăng ở thời điểm nào?
- p95/p99 latency của gateway và các service phía sau thay đổi ra sao?
- Chỉ một route checkout bị ảnh hưởng hay tất cả route?
- Inventory Service có request rate cao hơn baseline không?
- Database pool wait/active connections có chạm giới hạn không?
- Có deployment, autoscaling hoặc traffic shift đúng thời điểm đó không?

Một ví dụ diễn biến:

| Thời điểm UTC | Gateway 5xx | Order p95 | Inventory p95 | DB pool active/max |
|---|---:|---:|---:|---:|
| 08:00 | 0,2% | 180 ms | 90 ms | 18/40 |
| 08:10 | 0,3% | 190 ms | 95 ms | 20/40 |
| 08:14 | 3,8% | 1.9 s | 1.5 s | 40/40 |
| 08:16 | 8,1% | 3.2 s | 2.8 s | 40/40 |
| 08:22 | 1,1% | 700 ms | 420 ms | 27/40 |

Số liệu chỉ là dữ liệu giả lập. Nó gợi ý DB pool và Inventory cùng suy giảm trước hoặc cùng lúc với Order/Gateway. Chưa đủ để kết luận database là nguyên nhân; cần mở trace và log để xác định thứ tự và loại wait.

## 8. Bước hai: tìm trace đại diện trong Jaeger

Mở Jaeger UI/Query và chọn cùng environment, time range đã xác định. Tìm trace theo một trong các cách:

- Service api-gateway hoặc order-service với operation checkout.
- Khoảng thời gian có error ratio tăng.
- Duration lớn hơn baseline.
- Error status hoặc tag thể hiện HTTP 5xx/timeout nếu instrumentation có ghi.
- Trace ID lấy từ log gateway hoặc request ID đã được ánh xạ.

Nếu tìm bằng service và time range, bắt đầu với limit nhỏ và duration filter hợp lý. Chọn một trace có đủ các span từ gateway đến Inventory. Sau đó tìm thêm vài trace cùng triệu chứng để kiểm tra sự cố có lặp lại hay chỉ xảy ra với một request đặc biệt.

Trace search không thấy kết quả chưa chứng minh request không được instrument. Có thể trace bị sampling, exporter lỗi, pipeline drop, storage indexing trễ, retention đã xóa hoặc filter/timezone sai. Nếu có Trace ID trong log nhưng Jaeger không tìm thấy, điều tra ingest/storage trước khi kết luận ứng dụng không tạo trace.

## 9. Bước ba: đọc waterfall và tìm critical path

Mở trace detail và kiểm tra:

1. Root span bắt đầu ở gateway hay service nào.
2. Các child spans đại diện cho HTTP/gRPC calls, database calls hoặc messaging.
3. Span nào chiếm phần lớn duration của root request.
4. Có gap thời gian trước khi child span bắt đầu hay không.
5. Span có status Error, exception event hoặc timeout attribute không.
6. Có retry attempts lặp lại hoặc nhiều child spans cùng operation không.
7. Parent-child relationship có liên tục qua service boundary không.

Ví dụ waterfall của request chậm:

~~~text
api-gateway  -------------------------------------------  3.4 s
  order-service  ---------------------------------------  3.2 s
    inventory-client  ---------------------------------  2.9 s
      inventory-service  ------------------------------  2.8 s
        db.connection.acquire  -------------------------  1.7 s
        db.query.select_stock  -----------               0.9 s
    payment-client  ---                                   0.1 s
~~~

Trong ví dụ, phần lớn thời gian ở inventory path. Span db.connection.acquire chiếm 1,7 giây, trong khi query thực tế mất 0,9 giây. Điều này gợi ý chờ connection pool là thành phần đáng điều tra trước; chỉ nhìn tổng database query duration có thể bỏ lỡ nguyên nhân.

Không cộng duration của mọi span một cách máy móc. Span có thể chạy song song hoặc lồng nhau; tổng duration của child spans có thể lớn hơn root span. Tìm critical path và thời gian chờ trên đường phụ thuộc quyết định thời gian phản hồi.

## 10. Đọc span attributes, events và status

Kiểm tra các thuộc tính có giá trị chẩn đoán:

| Nhóm | Ví dụ thuộc tính | Câu hỏi |
|---|---|---|
| HTTP | http.request.method, http.route, http.response.status_code | Request nào bị lỗi? |
| RPC | rpc.system, rpc.method, rpc.response.status_code | Lời gọi service nào thất bại? |
| Database | db.system, db.operation.name, server.address | Dependency database nào được gọi? |
| Error | span status, exception event/type | Span thất bại hay chỉ chậm? |
| Retry | retry attempt, peer/service hoặc custom bounded attribute | Có nhiều lần gọi lại không? |
| Runtime | pool wait, queue depth, timeout class nếu được instrument | Thời gian bị tiêu thụ ở đâu? |

Tên semantic conventions thay đổi theo phiên bản OpenTelemetry và loại instrumentation. Một số field là custom attributes. Hãy kiểm tra dữ liệu thực tế thay vì giả định mọi span đều có đủ field.

Span status ERROR thể hiện instrumentation đánh dấu lỗi; một span chậm không nhất thiết có status Error. Ngược lại, exception có thể được log nhưng span status chưa được đặt. Kết hợp status, event, duration và log để tránh bỏ sót.

## 11. Bước bốn: mở log theo Trace ID và Span ID

Khi đã có Trace ID, mở log backend và tìm đúng ID trong cùng time window. Ví dụ truy vấn khái niệm trong log explorer:

~~~text
trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
AND service = "inventory-service"
~~~

Nếu log backend dùng field nested hoặc tên khác, chuyển query theo schema thực tế. Có thể lọc thêm span_id để tập trung vào một operation cụ thể. Khi nhiều log cùng trace, sắp xếp theo timestamp và kiểm tra severity.

Ví dụ chuỗi log:

~~~text
08:14:22.410 order-service INFO    calling inventory
08:14:22.417 inventory-service INFO request accepted
08:14:24.118 inventory-service WARN connection pool wait exceeded threshold
08:14:25.219 inventory-service ERROR timed out acquiring database connection
08:14:25.230 order-service WARN retrying inventory call attempt=2
08:14:25.880 api-gateway ERROR upstream deadline exceeded
~~~

Đây là dữ liệu giả lập. Nó cho thấy pool wait và timeout xuất hiện trước retry/gateway error. Nếu log không có Trace ID, dùng request ID hoặc timestamp/service/route để khoanh vùng nhưng mức chắc chắn thấp hơn. Cải thiện instrumentation để log lấy Trace ID/Span ID từ active context.

## 12. Bước năm: kiểm tra metrics ở service và dependency

Sau khi trace chỉ ra Inventory path, quay lại dashboard ở cùng time range để xác minh xu hướng:

- Inventory request rate có tăng vì traffic thật hay retry?
- Inventory error/timeout ratio có tăng trước Order/Gateway không?
- Connection pool active có chạm max không?
- Pool waiters và acquire timeout có tăng không?
- Database query p95 có tăng cùng thời điểm không?
- DB CPU, disk I/O, lock wait hoặc connection count có bất thường không?
- Có thay đổi deployment, pool size, query plan hoặc traffic pattern không?

Ví dụ PromQL minh họa cho pool utilization nếu ứng dụng expose db_client_connections_usage với label state:

~~~promql
sum by (service_name) (
  db_client_connections_usage{state="used"}
)
/
sum by (service_name) (
  db_client_connections_max
)
~~~

Metric name và label ở đây là ví dụ; thay bằng metric của connection pool thực tế (HikariCP, database client hoặc custom instrumentation). Nếu có metric pending/idle, hiển thị riêng để biết pool cạn hay chỉ có mức sử dụng cao.

Metrics giúp trả lời liệu trace được chọn có đại diện cho một xu hướng rộng hơn hay không. Nếu một trace có pool wait nhưng toàn bộ pool metrics bình thường, hãy xem xét request riêng lẻ, tenant hot key, transaction lâu hoặc một replica bị lệch tải.

## 13. Tìm nguyên nhân gốc thay vì dừng ở triệu chứng

Trong kịch bản này, gateway 504 là triệu chứng ở lớp ngoài cùng. Order retry là phản ứng với dependency chậm. Inventory timeout là triệu chứng ở service trung gian. Connection pool wait và database query latency là bằng chứng gần nguyên nhân hơn.

Một chuỗi giả thuyết cần kiểm chứng:

1. Database query/lock hoặc connection acquisition chậm.
2. Connection pool giữ hết connection trong thời gian dài.
3. Inventory requests xếp hàng và timeout.
4. Order Service retry, làm tăng số request đến Inventory.
5. Gateway chờ upstream vượt deadline và trả 504.

Mỗi bước cần bằng chứng riêng. Kiểm tra DB logs/slow query/lock metrics; pool metrics; Inventory logs và trace spans; retry count của Order; gateway upstream timing. Nếu bước đầu không được chứng minh, không ghi database là root cause chỉ dựa trên correlation.

Các nguyên nhân thay thế có thể là:

- Pool size quá nhỏ so với concurrency bình thường.
- Connection không được trả về do leak.
- Transaction giữ connection quá lâu.
- Lock contention hoặc query plan thay đổi.
- Network giữa Inventory và database bị mất gói/latency.
- Một replica Inventory bị lỗi hoặc không cân bằng tải.
- Retry policy quá nhanh, thiếu backoff/jitter hoặc retry cả lỗi không retryable.
- Deadline giữa gateway, order và inventory không được phân bổ nhất quán.

## 14. Dùng exemplar hoặc liên kết từ metrics sang trace

Nếu metrics pipeline hỗ trợ exemplars, histogram bucket có thể mang Trace ID của một quan sát đại diện. Người vận hành có thể nhảy từ điểm latency trên dashboard đến trace liên quan mà không phải tìm thủ công.

Một luồng liên kết thường là:

~~~text
Prometheus histogram / exemplar
            |
            | Trace ID
            v
      Jaeger trace detail
            |
            | Trace ID / Span ID
            v
       Log explorer
~~~

Exemplar không có ở mọi metric/client và không thay thế sampling strategy. Cần cấu hình Prometheus, instrumentation và Grafana datasource/linking phù hợp. Nếu không có exemplar, dashboard vẫn có thể tạo link Jaeger dựa trên Trace ID được lưu ở exemplar hoặc log, nhưng không nên tạo metric label theo Trace ID.

## 15. Phân biệt lỗi dây chuyền với nhiều lỗi độc lập

Nhiều service cùng báo lỗi trong một khoảng thời gian không có nghĩa chúng cùng một nguyên nhân. Dùng trace và timeline để kiểm tra quan hệ phụ thuộc:

| Quan sát | Gợi ý |
|---|---|
| Lỗi xuất hiện ở service downstream trước, upstream sau đó timeout | Có thể là lỗi dây chuyền theo dependency |
| Nhiều service không có quan hệ gọi nhau cùng lỗi tại cùng thời điểm | Có thể là shared infrastructure hoặc sự cố độc lập |
| Chỉ một route và một dependency có latency tăng | Tập trung vào critical path của route đó |
| Lỗi bắt đầu ngay sau deployment ở một service | Kiểm tra thay đổi code/config trước khi quy cho hạ tầng |
| Một trace có lỗi nhưng metrics tổng thể bình thường | Có thể là request cá biệt, tenant hoặc dữ liệu đặc biệt |
| Metrics lỗi tăng nhưng trace không có span lỗi | Kiểm tra sampling, instrumentation status và propagation |

Đối chiếu deployment events, autoscaling, feature flags, config changes và dependency health. Timeline chung giúp xác định tương quan; trace cho biết đường gọi; log cung cấp sự kiện cụ thể.

## 16. Sampling và giới hạn khi điều tra

Không phải mọi request đều có trace được lưu. Head sampling có thể bỏ qua trace ngay tại SDK; Collector processors hoặc tail sampling có thể loại trace sau khi nhận; exporter/storage có thể drop khi quá tải. Vì vậy:

- Một trace không xuất hiện trong Jaeger không chứng minh request không xảy ra.
- Trace có thể thiếu span nếu một service không instrument, propagation đứt hoặc span bị drop.
- Error sampling policy cần được thiết kế để giữ trace lỗi/chậm quan trọng.
- Tail sampling cần gom đủ span của trace và có memory/decision-wait phù hợp.
- Dùng logs và metrics để xác nhận sự cố ngay cả khi trace bị sampling.
- Trace canary nên có sampling rule bảo đảm được giữ lại.

Khi điều tra, ghi rõ trace là sampled hay unsampled nếu có thể biết. Nếu chỉ tìm thấy một vài trace, đừng suy rộng số liệu latency từ mẫu không đại diện mà không đối chiếu histogram metrics.

## 17. Quy trình điều tra theo thứ tự

1. Nhận alert hoặc báo cáo; ghi route, environment, thời điểm và mức độ ảnh hưởng.
2. Mở dashboard metrics để xác định service/route có error rate hoặc p95 tăng đầu tiên.
3. Chọn time window thống nhất và tìm trace đại diện trong Jaeger.
4. Đọc waterfall, tìm critical path, span chậm, span lỗi và retry.
5. Sao chép Trace ID/Span ID và tìm log liên quan ở backend log.
6. Kiểm tra metrics saturation của service/dependency được trace chỉ ra.
7. So sánh một trace lỗi, một trace chậm và một trace bình thường nếu có.
8. Lập giả thuyết và liệt kê bằng chứng cần có để xác nhận hoặc bác bỏ.
9. Kiểm tra deployment/config/infra events trong cùng timeline.
10. Xác định root cause và các yếu tố khuếch đại như retry, timeout hoặc queueing.
11. Áp dụng biện pháp giảm tác động theo runbook; theo dõi metrics và trace sau thay đổi.
12. Ghi lại timeline, bằng chứng, tác động, nguyên nhân và follow-up.

## 18. Bài thực hành: điều tra checkout timeout xuyên nhiều service

Thực hiện trong môi trường staging có dữ liệu giả:

### Chuẩn bị

1. Chạy các service api-gateway, order-service, inventory-service và database thử nghiệm.
2. Instrument HTTP/RPC và database client bằng OpenTelemetry SDK.
3. Bật W3C Trace Context propagation giữa các service.
4. Cấu hình OTLP export đến Jaeger v2 receiver.
5. Cấu hình structured logs chứa Trace ID/Span ID và gửi đến log backend.
6. Expose RED metrics, pool metrics và database metrics cho Prometheus.
7. Xác nhận một request checkout bình thường tạo trace đầy đủ và log có cùng Trace ID.

### Tạo tình huống lỗi có kiểm soát

1. Trong staging, tăng latency hoặc tạo lock contention trên database test theo kịch bản đã định.
2. Gửi request checkout với tải giới hạn; không tạo tải không kiểm soát.
3. Quan sát pool active/waiters, Inventory latency/error ratio, Order retry count và Gateway 5xx.
4. Ghi lại thời điểm metric đầu tiên thay đổi.

### Điều tra

1. Dùng Jaeger Search tìm trace của api-gateway trong cửa sổ sự cố.
2. Chọn trace có duration cao hoặc error status.
3. Đọc waterfall và ghi duration từng hop.
4. Mở span Inventory/database và xác định thời gian chờ connection so với query execution.
5. Sao chép Trace ID và tìm log của Order, Inventory cùng timestamp.
6. Đối chiếu retry attempt, timeout và database/pool metrics.
7. So sánh với một trace thành công trước khi tạo lỗi.
8. Viết giả thuyết root cause và bằng chứng xác nhận.

### Khôi phục và xác minh

1. Khôi phục database test hoặc bỏ cấu hình gây chậm.
2. Theo dõi pool wait, request latency, retry và gateway error ratio trở về baseline.
3. Gửi request canary và xác nhận trace cùng log correlation hoạt động.
4. Ghi lại biện pháp giảm tác động và biện pháp phòng ngừa.

Kết quả đạt yêu cầu khi người học chỉ ra được span/hop làm tăng critical path, tìm được log cùng Trace ID, chứng minh được bằng metrics và phân biệt nguyên nhân gốc với retry/504 ở lớp phía trên.

## 19. Mẫu ghi nhận kết quả điều tra

Có thể dùng mẫu sau trong incident ticket:

| Trường | Nội dung cần ghi |
|---|---|
| Incident window | Thời gian bắt đầu/kết thúc, timezone |
| Environment/route | Production/staging, API/operation bị ảnh hưởng |
| User impact | Tỷ lệ lỗi, latency, số request hoặc nhóm người dùng bị ảnh hưởng |
| Representative Trace IDs | Một trace lỗi, một trace chậm, một trace bình thường nếu có |
| Critical path | Service/span chiếm thời gian chính và duration |
| Correlated logs | Trace ID, Span ID, error type, timestamp và request ID |
| Metrics evidence | Error ratio, p95/p99, retry, pool, DB/CPU/disk/queue |
| Change timeline | Deployment, config, traffic shift hoặc infra event |
| Root cause | Nguyên nhân được chứng minh và bằng chứng |
| Contributing factors | Retry policy, timeout, pool sizing, saturation hoặc thiếu instrumentation |
| Mitigation | Hành động giảm tác động và thời điểm |
| Follow-up | Owner, deadline và biện pháp phòng ngừa |

Không đưa token, payload nhạy cảm hoặc dữ liệu cá nhân vào incident ticket. Dùng Trace ID/Span ID và link Jaeger được bảo vệ theo quyền truy cập.

## 20. Các sai lầm thường gặp

- Chỉ xem log: dễ bỏ lỡ quan hệ parent-child và thời gian chờ giữa service.
- Chỉ xem trace: một trace sampled không đại diện toàn bộ traffic và có thể thiếu log detail.
- Chỉ xem CPU: bottleneck có thể nằm ở connection pool, lock, network, disk hoặc queue.
- Coi gateway 504 là root cause: gateway thường chỉ báo upstream không kịp deadline.
- Cộng duration mọi span: span song song/lồng nhau làm tổng không bằng wall-clock latency.
- Tin HTTP 200 là thành công nghiệp vụ: response có thể rỗng hoặc chứa lỗi được biểu diễn trong payload.
- Dùng Trace ID làm metric label: gây cardinality cao; hãy dùng log/exemplar.
- Không đồng bộ clock: làm sai thứ tự timeline và gây nhầm lẫn.
- Giả định Jaeger lưu cả log và metric: cần backend và pipeline riêng, liên kết qua context/exemplar.
- Không kiểm tra sampling: trace không thấy có thể đã bị drop trước storage.

## 21. Checklist production

- [ ] Các service truyền W3C Trace Context xuyên HTTP/RPC/message boundary.
- [ ] Structured logs có Trace ID và Span ID từ active context.
- [ ] Timestamp log/trace/metric có timezone rõ ràng và clock được đồng bộ.
- [ ] Dashboard có RED metrics theo service/route và saturation của dependency.
- [ ] Jaeger Query có thể tìm trace theo service, thời gian và trạng thái.
- [ ] Log backend hỗ trợ tìm theo Trace ID/Span ID.
- [ ] Metrics có exemplar/link sang trace nếu nền tảng hỗ trợ.
- [ ] Sampling policy giữ đủ trace lỗi/chậm quan trọng theo mục tiêu.
- [ ] Không dùng Trace ID/Span ID làm metric labels.
- [ ] Có dashboard và runbook cho retry, timeout, pool, queue và database.
- [ ] Có trace canary xác minh ingest, storage, Query và log correlation.
- [ ] Incident ticket ghi rõ bằng chứng, timeline, root cause và contributing factors.
- [ ] Dữ liệu nhạy cảm được redact trong span, log và dashboard.
- [ ] Bài thực hành lỗi dây chuyền đã được diễn tập trong staging.

Điều tra lỗi dây chuyền hiệu quả cần kết hợp ba góc nhìn: metrics xác định thời điểm và phạm vi, trace xác định đường đi và critical path, log giải thích sự kiện cụ thể tại từng span. Bắt đầu từ tín hiệu tổng hợp, chọn trace đại diện trong Jaeger, dùng Trace ID/Span ID tìm log và quay lại metrics để kiểm chứng saturation hoặc dependency failure. Khi bằng chứng cùng chỉ về một hop và một khoảng thời gian, đội vận hành có thể phân biệt root cause với timeout/retry ở lớp phía trên, giảm thời gian chẩn đoán và ghi lại được bài học có thể tái sử dụng.

## Tài liệu tham khảo

- [Jaeger v2 - APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2 - Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/)
- [OpenTelemetry - Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry - Logs data model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)
- [OpenTelemetry - Semantic conventions](https://opentelemetry.io/docs/specs/semconv/)
- [Prometheus - Histograms](https://prometheus.io/docs/practices/histograms/)
- [Grafana - Configure trace to logs](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/)