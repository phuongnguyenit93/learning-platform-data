# Hạn mức chống lạm dụng nguồn tiếp nhận và tài nguyên xử lý

OpenTelemetry giúp quan sát ứng dụng Java/Spring Boot, nhưng bản thân telemetry cũng tiêu thụ tài nguyên. Mỗi request có thể tạo nhiều spans, log records và metric measurements; các payload lớn, attributes có cardinality cao hoặc traffic bất thường có thể làm tăng CPU, memory, network, disk queue và chi phí backend. Nếu Collector nhận dữ liệu không giới hạn, một client lỗi hoặc độc hại có thể làm cạn tài nguyên của cả pipeline observability và ảnh hưởng đến dịch vụ nghiệp vụ.

Giải pháp cần nhiều lớp hạn mức: giới hạn request và quota tại ingress, giới hạn kích thước OTLP message, kiểm soát memory/queue ở Collector, giới hạn lượng telemetry được tạo ở SDK và giới hạn concurrency trong ứng dụng. Sampling, rate limiting và backpressure giải quyết các vấn đề khác nhau; không nên dùng một cơ chế thay thế cho tất cả.

## 1. Xác định tài nguyên và đường tiếp nhận cần bảo vệ

Một pipeline telemetry có thể tiêu thụ tài nguyên ở nhiều nơi:

```mermaid
flowchart LR
    A[HTTP / message request] --> B[Spring Boot instrumentation]
    B --> C[SDK batch queues]
    C --> D[OTLP network]
    D --> E[Collector receiver]
    E --> F[Processors and queues]
    F --> G[Exporter]
    G --> H[Backend]
```

Các tài nguyên cần bảo vệ:

| Tầng | Tài nguyên | Dạng lạm dụng hoặc quá tải |
|---|---|---|
| Ingress/API gateway | Connections, CPU, memory, request buffers | Request flood, header/body quá lớn, nhiều kết nối đồng thời |
| Spring Boot | Threads, heap, executor queues, DB pool, broker consumers | Request chậm, fan-out quá lớn, tạo span/log không giới hạn |
| OpenTelemetry SDK/agent | Span queues, metric aggregations, log processors | Quá nhiều spans/events/attributes, cardinality cao |
| OTLP receiver | Network, decode CPU, request memory | Message lớn, batch dày, nhiều client gửi đồng thời |
| Collector processors | Heap, CPU, state, temporary buffers | Transform/filter tốn kém, tail sampling state tăng, regex/pathological payload |
| Collector exporter queues | RAM/disk, retry workers, connections | Backend chậm hoặc outage kéo dài |
| Backend | Ingestion, indexing, storage, query capacity | Volume vượt quota, quá nhiều time series hoặc index fields |

Giới hạn chỉ ở một tầng có thể đẩy áp lực sang tầng kế tiếp. Ví dụ, tăng queue của Collector giúp giữ thêm dữ liệu khi backend chậm nhưng cũng làm tăng memory/disk usage. Vì vậy cần đặt budget cho toàn đường đi và xác định hành vi khi mỗi budget bị chạm.

## 2. Phân biệt rate limiting, sampling, queue và backpressure

Các cơ chế thường được nhắc cùng nhau nhưng mục tiêu khác nhau:

| Cơ chế | Kiểm soát điều gì? | Hành vi điển hình |
|---|---|---|
| Rate limiting/quota | Số request hoặc lượng dữ liệu một client/tenant được gửi trong một khoảng thời gian | Từ chối hoặc trì hoãn request vượt quota |
| Sampling | Tỷ lệ traces được ghi nhận/xuất | Giữ một phần trace theo policy |
| Filtering | Loại telemetry record thỏa điều kiện | Drop một số span/log/metric record |
| Queue/buffer | Chênh lệch tạm thời giữa tốc độ nhận và tốc độ gửi | Giữ dữ liệu đến khi có thể xử lý hoặc queue đầy |
| Backpressure | Báo cho upstream giảm tốc hoặc ngừng gửi tạm thời | Từ chối, block hoặc làm chậm producer tùy giao thức/component |
| Resource limiter | Mức CPU/memory/queue/disk mà process được phép sử dụng | Từ chối dữ liệu hoặc kích hoạt overflow policy |

Sampling không giới hạn request đến ứng dụng; rate limiting không quyết định trace nào có giá trị chẩn đoán; queue không tạo thêm năng lực xử lý; backpressure không bảo đảm dữ liệu sẽ được lưu bền vững. Cần kết hợp các cơ chế theo failure mode cụ thể.

## 3. Đặt quota ở ingress trước khi request tiêu thụ tài nguyên sâu

API gateway, ingress controller hoặc reverse proxy là vị trí phù hợp để giới hạn traffic từ client. Tại đây có thể áp dụng:

- Requests per second/minute theo API key, client identity hoặc tenant đã xác thực.
- Burst allowance để hấp thụ đột biến ngắn mà không cho phép traffic tăng vô hạn.
- Concurrent request limit theo route hoặc upstream service.
- Maximum request body size và header size.
- Connection limits, idle timeout, request timeout và maximum stream duration.
- Quota riêng cho endpoint tốn kém hoặc endpoint có thể tạo nhiều downstream calls.
- Giới hạn riêng cho telemetry ingestion endpoint nếu endpoint OTLP được expose qua gateway.

Ưu tiên quota theo danh tính đã xác thực hoặc tenant principal. Giới hạn chỉ theo IP có thể không công bằng khi nhiều người dùng chung NAT, và có thể bị né tránh bởi client phân tán. Nếu chưa có identity đáng tin cậy, IP/network-level limit vẫn hữu ích như lớp bảo vệ thô, nhưng không thay thế quota theo client.

Khi vượt quota, gateway thường trả HTTP `429 Too Many Requests` cho HTTP API; với gRPC có thể dùng status phù hợp như `RESOURCE_EXHAUSTED`. Response nên có thông tin retry phù hợp nếu client được phép thử lại. Không retry vô hạn hoặc retry ngay lập tức vì có thể tạo retry storm.

## 4. Bảo vệ OTLP receiver bằng giới hạn transport và message

Collector OTLP receiver là điểm nhận dữ liệu từ Java agent, SDK và các Collector khác. Hãy giới hạn network exposure và kích thước request theo protocol.

Ví dụ cấu hình gRPC receiver với giới hạn kích thước message:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        max_recv_msg_size_mib: 16
      http:
        endpoint: 0.0.0.0:4318
```

`max_recv_msg_size_mib` là giới hạn nhận message của gRPC receiver trong các phiên bản hỗ trợ trường này. HTTP body limit có thể được kiểm soát ở reverse proxy/gateway; các trường và khả năng giới hạn trực tiếp trong OTLP HTTP receiver phụ thuộc Collector version. Hãy kiểm tra schema của đúng binary thay vì sao chép một field không được phiên bản hỗ trợ.

Các kiểm soát bổ sung:

- Chỉ bind receiver vào interface cần thiết; tránh expose cổng OTLP trực tiếp ra Internet.
- Dùng TLS/mTLS hoặc authentication extension phù hợp với trust boundary.
- Giới hạn số kết nối, HTTP/2 streams và request body ở gateway.
- Đặt timeout cho handshake, request và upstream forwarding.
- Chỉ cho phép workload/service account cần thiết truy cập receiver.
- Tách endpoint ingestion nội bộ khỏi endpoint health/debug/diagnostic.

Giới hạn message size ngăn một payload đơn lẻ quá lớn nhưng không giới hạn tổng request rate. Một client vẫn có thể gửi hàng nghìn message nhỏ; cần quota hoặc rate limit ở lớp ingress.

## 5. Dùng memory_limiter sớm trong Collector pipeline

`memory_limiter` processor giúp Collector tránh vượt quá memory budget. Nó kiểm tra mức sử dụng memory theo chu kỳ và có thể từ chối dữ liệu khi vượt soft limit để giảm áp lực lên process. Đây là lớp bảo vệ quan trọng khi nhiều receiver hoặc pipeline cùng dùng một Collector.

Ví dụ:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1800
    spike_limit_mib: 300

  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

Các con số chỉ minh họa. `limit_mib` cần thấp hơn memory limit của container/host để chừa headroom cho runtime, networking, exporter và các allocation không được processor tính giống nhau. `spike_limit_mib` tạo khoảng cách giữa soft limit và hard limit theo semantics của phiên bản processor. `memory_limiter` thường nên được đặt đầu pipeline để phát hiện áp lực sớm.

Khi memory vượt ngưỡng, processor có thể trả lỗi về upstream để tạo backpressure. Nếu upstream không retry hoặc retry policy không phù hợp, dữ liệu vẫn có thể bị mất. Memory limiter không phải per-tenant quota và không ngăn một tenant tiêu thụ phần lớn budget trước tenant khác.

## 6. Batch giúp kiểm soát overhead, không phải rate limiter

Batch processor gom nhiều record trước khi export để giảm số request và chi phí network. Các tham số thường dùng:

- `timeout`: thời gian tối đa chờ trước khi gửi batch.
- `send_batch_size`: ngưỡng kích hoạt gửi batch theo số record.
- `send_batch_max_size`: giới hạn kích thước batch theo số record trong các phiên bản hỗ trợ.

`send_batch_size` không nhất thiết là hard maximum nếu `send_batch_max_size` không được đặt. Batch processor cũng không giới hạn tổng số record nhận mỗi giây; nó chỉ thay đổi cách gom và gửi dữ liệu. Một batch quá lớn có thể làm tăng peak memory và OTLP message size.

Hãy chọn batch size dựa trên payload thực tế, message size limit của receiver/backend, network MTU/throughput và memory budget. Với log body hoặc span attributes lớn, giới hạn kích thước từng record trước khi batch.

## 7. Giới hạn exporter queue và retry

Exporter sending queue hấp thụ chênh lệch tạm thời giữa tốc độ xử lý và tốc độ backend. Queue cần có capacity hữu hạn để không tiêu thụ vô hạn memory hoặc disk.

Ví dụ cấu hình queue và retry:

```yaml
exporters:
  otlp:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      queue_size: 1000
    retry_on_failure:
      enabled: true
      initial_interval: 2s
      max_interval: 30s
      max_elapsed_time: 5m
```

`queue_size` trong exporter helper thường biểu diễn số request/batch queue, không phải số byte payload. Một batch lớn và một batch nhỏ có thể chiếm cùng một slot nhưng dùng memory rất khác nhau. Cần đo cả queue occupancy lẫn memory/disk thực tế. Cấu hình queue/retry và đơn vị của từng trường phụ thuộc Collector version.

Khi queue đầy, exporter có thể từ chối enqueue hoặc kích hoạt hành vi overflow được hỗ trợ; không giả định mọi exporter đều block hoặc drop theo cùng cách. Retry có giới hạn thời gian không thể cứu dữ liệu nếu backend outage dài hơn retry window và queue hết capacity. Nếu cần durability qua restart, xem xét persistent storage như một quyết định riêng.

## 8. Giới hạn số lượng telemetry được tạo trong Java SDK

Collector không phải nơi duy nhất có thể kiểm soát lượng telemetry. Ứng dụng nên hạn chế số spans, events, links và attributes ngay tại SDK.

Ví dụ biến môi trường cho OpenTelemetry Java SDK/autoconfigure:

```bash
OTEL_BSP_MAX_QUEUE_SIZE=4096
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_EXPORT_TIMEOUT=10000
OTEL_SPAN_ATTRIBUTE_COUNT_LIMIT=64
OTEL_SPAN_EVENT_COUNT_LIMIT=32
OTEL_SPAN_LINK_COUNT_LIMIT=32
OTEL_ATTRIBUTE_VALUE_LENGTH_LIMIT=1024
```

Các giá trị là ví dụ để minh họa cách đặt giới hạn, không phải khuyến nghị mặc định. Tên property và khả năng hỗ trợ có thể khác giữa Java agent, SDK autoconfigure và phiên bản SDK. Kiểm tra tài liệu của runtime thực tế.

Giới hạn span attributes/events/links giúp tránh một request tạo span với hàng nghìn thuộc tính hoặc event. Tuy nhiên, giới hạn count không thay thế giới hạn value length; một attribute đơn lẻ vẫn có thể chứa chuỗi rất lớn nếu không có giới hạn độ dài.

## 9. Sampling để kiểm soát lượng traces

Head sampling quyết định ghi nhận trace ngay khi bắt đầu hoặc theo parent context. Đây là cách giảm lượng spans được tạo/export từ ứng dụng và giảm network/Collector load.

Ví dụ sampler theo tỷ lệ:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Tỷ lệ `0.10` minh họa việc giữ khoảng 10% trace mới theo sampler tương ứng; hành vi cụ thể phụ thuộc parent-based decision và phiên bản SDK. Không nên áp dụng cùng một tỷ lệ thấp cho mọi service mà không xem xét trace continuity và nhu cầu giữ lỗi.

Sampling không phải rate limiting. Một client vẫn có thể gửi request ở tốc độ rất cao; SDK có thể sample ít trace nhưng ứng dụng vẫn chịu chi phí xử lý request và instrumentation trước khi sampler quyết định. Nếu dùng tail sampling ở Collector, không head-sample mất các trace cần đánh giá trước khi chúng đến Collector.

## 10. Kiểm soát metric cardinality

Metric cardinality tăng khi attributes có quá nhiều giá trị khác nhau. Những key như user ID, order ID, session ID, request ID hoặc raw URL có thể tạo hàng triệu time series.

Nên:

- Dùng route template như `/orders/{id}` thay vì raw path `/orders/ORD-84219`.
- Dùng enum/tập giá trị nhỏ cho `error.type`, `payment.result` hoặc `deployment.ring`.
- Không đưa Trace ID, Span ID hoặc business IDs vào metric labels.
- Dùng traces/logs để điều tra từng request; dùng exemplars nếu backend hỗ trợ liên kết metric với trace mẫu.
- Dùng SDK Views/aggregation và cardinality limit nếu SDK/version hỗ trợ.
- Theo dõi số lượng time series mới, active series và dropped measurements ở backend.

Collector filter có thể loại một số metric records, nhưng không tự động biến metric cardinality cao thành thấp nếu vẫn giữ attributes động. Cần sửa schema và instrumentation tại nguồn.

## 11. Hạn mức concurrency trong Spring Boot

Một request có thể tạo nhiều spans và gọi nhiều downstream services. Nếu số request đồng thời không giới hạn, thread pool, connection pool và telemetry queues có thể tăng cùng lúc.

Các giới hạn ứng dụng nên xem xét:

- Maximum concurrent requests theo server/route.
- Bounded executor queue cho `@Async`, scheduled jobs và background workers.
- Bulkhead/semaphore cho downstream client calls.
- HTTP connection pool max size, connection acquisition timeout và response timeout.
- Database connection pool max size và query timeout.
- Message consumer concurrency và số message in-flight.
- Giới hạn fan-out hoặc số child tasks tạo từ một request.
- Giới hạn request body/header size và pagination/batch size.

Ưu tiên bounded queues thay vì unbounded executor queues. Khi quá tải, hệ thống nên từ chối sớm hoặc giảm tốc theo policy rõ ràng thay vì tích lũy request vô hạn. Điều này bảo vệ cả business path lẫn instrumentation chạy cùng request.

## 12. Không để telemetry làm chậm business request

Instrumentation nên dùng batch/asynchronous export phù hợp. Tránh gọi exporter đồng bộ trong request thread hoặc tự gửi một OTLP request cho mỗi span/log record.

Các nguyên tắc:

- Dùng BatchSpanProcessor hoặc pipeline batching tương ứng.
- Đặt giới hạn queue và batch size.
- Không serialize toàn bộ request/response body chỉ để thêm vào span.
- Không tạo span cho vòng lặp từng item nếu có thể dùng một span tổng hợp và attributes có giới hạn.
- Tránh log stack trace lặp lại với mỗi retry ở mức volume lớn.
- Không thực hiện network lookup hoặc expensive computation chỉ để tạo attributes.
- Đảm bảo shutdown/flush có timeout, không giữ request thread chờ backend observability.

Khi exporter lỗi, instrumentation không nên làm request nghiệp vụ thất bại ngoài chính sách đã thiết kế. Tuy nhiên, queue đầy hoặc memory pressure vẫn có thể khiến telemetry bị drop; cần expose metrics để biết điều đó đang xảy ra.

## 13. Rate limit theo tenant và tránh noisy neighbor

Trong multi-tenant platform, quota toàn Collector không ngăn một tenant chiếm phần lớn năng lực. Nếu cần fairness, quota nên gắn với identity/tenant đã được xác thực ở gateway hoặc ingestion service.

Thiết kế có thể gồm:

1. Xác thực client/service account ở ingress.
2. Xác định tenant từ claim đã xác minh, không lấy trực tiếp từ untrusted baggage hoặc span attribute.
3. Áp dụng token bucket hoặc quota theo tenant, signal và endpoint.
4. Ghi nhận quota exceeded bằng metrics/logs có cardinality kiểm soát.
5. Cung cấp quota riêng cho tenant ưu tiên hoặc workload quan trọng nếu hợp đồng dịch vụ yêu cầu.
6. Có global emergency limit để bảo vệ cluster khi tổng lưu lượng vượt capacity.

Collector core không mặc định cung cấp một hệ thống quota per-tenant hoàn chỉnh cho mọi receiver và signal. `memory_limiter` bảo vệ memory của process; `filter` loại record theo điều kiện; cả hai không thay thế API gateway quota. Nếu cần per-tenant fair sharing, dùng gateway/service có rate-limit policy hoặc một component chuyên biệt đã được đánh giá và kiểm thử.

## 14. Cô lập tài nguyên giữa pipeline và workload

Một pipeline logs có volume lớn không nên làm cạn tài nguyên dành cho traces quan trọng. Có thể tách receiver, Collector pool hoặc deployment theo workload:

- Tách telemetry ingestion public khỏi internal service-to-service ingestion.
- Tách high-volume logs khỏi traces/metrics nếu cần resource isolation.
- Dùng replica/resource requests/limits phù hợp với từng Collector pool.
- Đặt queue và exporter riêng theo backend hoặc mức ưu tiên.
- Giới hạn processor tốn CPU như regex/transform trên dữ liệu không tin cậy.
- Dùng network policy để giới hạn workload nào được gửi đến từng receiver.

Chia pipeline trong cùng một Collector không tạo isolation tuyệt đối về CPU/heap; các pipeline vẫn chia sẻ process và nhiều tài nguyên chung. Nếu yêu cầu isolation nghiêm ngặt, tách thành deployment/pool riêng.

## 15. Theo dõi việc chạm hạn mức

Một giới hạn không có metric/alert sẽ khó vận hành. Theo dõi:

- Request rate, 429/RESOURCE_EXHAUSTED, concurrent connections và request size ở gateway.
- Accepted/refused telemetry ở receiver.
- Collector memory usage, CPU, process restarts và GC pressure.
- Memory limiter refusals, processor errors và dropped data.
- Exporter queue size/capacity, enqueue failures, retries và send failures.
- Batch size, export latency và backend ingestion lag.
- SDK span queue drops, export errors và số span/trace được tạo.
- Metric active series/cardinality và số datapoints bị loại.
- Spring Boot thread pool, executor queue, HTTP/DB pool utilization và rejected tasks.

Tên internal metrics và labels thay đổi theo Collector/SDK version. Xác minh metric có trong binary đang chạy, tránh dựng alert dựa trên tên metric của phiên bản khác.

Alert nên có nhiều ngưỡng: cảnh báo sớm khi queue hoặc memory tăng nhanh, cảnh báo nghiêm trọng khi gần capacity, và cảnh báo mất dữ liệu khi dropped/refused counters tăng. Không chỉ cảnh báo khi process đã crash.

## 16. Quy trình đặt hạn mức

Một quy trình thực tế:

1. Đo baseline: requests/sec, spans/request, log bytes/request, metric series và OTLP payload size.
2. Xác định peak traffic và burst duration theo từng tenant/workload.
3. Đặt request/header/body/concurrency limits ở ingress và Spring Boot.
4. Chọn OTLP message size phù hợp với payload và memory budget.
5. Đặt memory limiter dưới container memory limit, chừa headroom cho runtime.
6. Chọn batch size, exporter queue và retry window theo outage cần chịu đựng.
7. Đặt sampling/span limits và metric cardinality policy.
8. Kiểm tra fairness giữa tenants và tách pool nếu cần isolation.
9. Chạy load test, burst test và backend outage test.
10. Điều chỉnh theo metrics thực tế và ghi lại lý do của từng hạn mức.

Không chọn một con số chỉ dựa trên ví dụ tài liệu. Hạn mức phải phản ánh capacity, SLO, dữ liệu trung bình/đỉnh và mức mất telemetry có thể chấp nhận.

## 17. Kiểm thử quá tải và hành vi phục hồi

Kiểm thử nên bao gồm:

- Gửi request rate cao hơn quota và xác nhận gateway từ chối đúng client/tenant.
- Gửi OTLP message lớn hơn giới hạn và xác nhận receiver/gateway xử lý đúng.
- Tăng concurrency đến ngưỡng Spring Boot và xác nhận queue/thread không tăng vô hạn.
- Tạo spans với số lượng attributes/events lớn để xác nhận SDK limits hoạt động.
- Tạo metric attributes có cardinality cao để kiểm tra guardrail và alert.
- Làm Collector memory tăng đến soft limit để quan sát backpressure/refusal.
- Làm backend chậm để quan sát exporter queue và retry.
- Làm queue đầy để xác nhận overflow behavior và dropped-data metrics.
- Khởi động lại Collector/ứng dụng để kiểm tra shutdown và queue behavior.
- Xác nhận business request vẫn đáp ứng policy khi telemetry bị giới hạn hoặc drop.

Dùng dữ liệu giả lập và môi trường thử nghiệm. Không tạo load test trực tiếp trên backend production nếu chưa có kế hoạch và quota riêng.

## 18. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ tăng queue khi backend chậm | Memory/disk tăng đến khi cạn tài nguyên | Đặt queue hữu hạn, retry window và capacity plan |
| Dùng sampling thay rate limit | Request flood vẫn tiêu thụ CPU/business resources | Rate limit tại ingress; sampling chỉ giảm telemetry |
| Dùng memory_limiter như quota per tenant | Một tenant vẫn có thể chiếm phần lớn Collector | Quota theo authenticated tenant ở gateway |
| Đặt batch size quá lớn | Peak memory và OTLP message size tăng | Giới hạn batch max size và payload từng record |
| Không giới hạn span attributes/value length | Một span có thể chứa payload rất lớn | Đặt span limits và chỉ ghi trường cần thiết |
| Đưa IDs động vào metric labels | Cardinality tăng mạnh | Dùng route template, enum, aggregation và exemplar |
| Unbounded executor trong Spring Boot | Thread/queue tăng vô hạn khi downstream chậm | Bounded queue, bulkhead và timeout |
| Retry vô hạn hoặc không có backoff | Retry storm và queue không drain | Giới hạn retry duration, backoff và alert |
| Expose OTLP receiver công khai không có quota | Dễ bị gửi spam hoặc payload quá lớn | Network restriction, authentication, gateway quotas và size limits |
| Chỉ theo dõi CPU, không theo dõi drops | Mất telemetry mà không phát hiện sớm | Alert queue, refused, dropped và export failures |

## Checklist triển khai

- [ ] Xác định resource budget cho ingress, Spring Boot, SDK, Collector và backend.
- [ ] Rate limit theo client/tenant đã xác thực ở gateway.
- [ ] Giới hạn request/header/body size, connections và concurrency.
- [ ] Không expose OTLP receiver ra Internet nếu không có bảo vệ phù hợp.
- [ ] Đặt OTLP message size limits theo protocol và version.
- [ ] Đặt `memory_limiter` sớm trong Collector pipelines.
- [ ] Cấu hình batch size và exporter queue hữu hạn.
- [ ] Thiết kế retry/backoff và overflow behavior rõ ràng.
- [ ] Đặt SDK span queue, attribute/event/link count và value length limits.
- [ ] Dùng sampling để kiểm soát traces, không thay thế rate limiting.
- [ ] Giữ metric cardinality thấp; không dùng ID động làm labels.
- [ ] Dùng bounded executors, connection pools, bulkheads và timeouts trong Spring Boot.
- [ ] Tách Collector pool nếu cần resource isolation giữa workload.
- [ ] Theo dõi accepted/refused/dropped, queue, memory, latency và quota violations.
- [ ] Load test, burst test và backend outage test trước khi rollout.

Chống lạm dụng telemetry cần đặt hạn mức ở đúng tầng: ingress kiểm soát ai được gửi và gửi bao nhiêu; Spring Boot giới hạn request/concurrency; SDK kiểm soát lượng spans, attributes và metric cardinality; Collector giới hạn memory, batch và exporter queue; backend áp dụng ingestion/storage quotas. Rate limiting, sampling, queue và backpressure có vai trò riêng. Khi xác định capacity và hành vi lúc vượt ngưỡng, hệ thống vừa bảo vệ được tài nguyên observability vừa giữ cho request nghiệp vụ tiếp tục hoạt động theo SLO đã chọn.
