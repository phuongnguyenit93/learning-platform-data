# Tải tăng đột biến và cơ chế tự bảo vệ luồng telemetry

Lưu lượng request của một ứng dụng Java/Spring Boot không phải lúc nào cũng ổn định. Một đợt flash sale, batch job, retry storm hoặc sự cố ở dependency có thể làm số traces, metrics và logs tăng nhanh trong vài phút. Nếu pipeline telemetry không có giới hạn, hàng đợi có thể chiếm hết memory, Collector bị OOM, backend bị quá tải hoặc việc export telemetry làm ảnh hưởng tới chính ứng dụng đang cần được bảo vệ.

Một pipeline an toàn phải chịu được burst ngắn, giới hạn tài nguyên khi quá tải và có hành vi suy giảm được dự đoán trước. Hàng đợi có giới hạn, batch, retry có thời hạn, persistent queue, sampling và load shedding phối hợp để hấp thụ dao động. Chúng không thể xử lý vô hạn một nguồn dữ liệu có tốc độ cao hơn năng lực tiêu thụ trong thời gian dài.

Trong module **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, ứng dụng Java/Spring Boot tạo telemetry, Collector tiếp nhận và xử lý, exporter gửi tới backend. Bài này trình bày cách bảo vệ từng chặng của luồng đó khi tải tăng đột biến, đồng thời giữ mức quan sát đủ để vận hành hệ thống.

## 1. Burst khác với tải cao kéo dài

Burst là một đợt tăng lưu lượng trong khoảng thời gian ngắn. Tải cao kéo dài xảy ra khi tốc độ dữ liệu đến liên tục vượt khả năng xử lý hoặc export.

| Tình huống | Đặc điểm | Cách ứng phó chính |
|---|---|---|
| Burst ngắn | Arrival rate tăng tạm thời rồi giảm | Batch, bounded queue, capacity headroom |
| Backend chậm vài phút | Collector nhận nhanh hơn exporter gửi | Queue, retry có giới hạn, persistent storage |
| Backend ngừng hoạt động lâu | Queue tiếp tục tăng tới giới hạn | Giới hạn thời gian retry, shed dữ liệu có chủ đích, khôi phục backend |
| Retry storm từ ứng dụng | Một request sinh nhiều lần gọi và nhiều spans | Kiểm soát retry nghiệp vụ, sampling và rate control |
| Cardinality bùng nổ | Số series hoặc index terms tăng nhanh | Giới hạn dimensions và loại bỏ attributes không cần thiết |
| Collector thiếu CPU/memory | Processor không theo kịp ingest | Memory limiter, batch tuning, scale và giảm tải |

Burst có thể được hấp thụ nếu hàng đợi và tài nguyên đủ lớn. Tăng queue chỉ trì hoãn thời điểm đầy khi tải vượt năng lực xử lý trong thời gian dài. Vì vậy cần phân biệt bài toán làm phẳng burst với bài toán thiếu capacity.

## 2. Mô hình arrival rate, service rate và backlog

Gọi:

- \(\lambda\): tốc độ telemetry đi vào, tính theo spans, records hoặc batches mỗi giây.
- \(\mu\): tốc độ một chặng có thể xử lý và chuyển tiếp.
- \(Q\): số phần tử đang chờ trong queue.

Khi \(\lambda \leq \mu\), queue có thể ổn định sau dao động ngắn. Khi \(\lambda > \mu\), backlog tăng theo chênh lệch tốc độ:

\[
\Delta Q \approx (\lambda-\mu)\times \Delta t
\]

Ví dụ Collector nhận 12.000 spans/s nhưng exporter chỉ gửi được 8.000 spans/s. Trong 60 giây, backlog tăng xấp xỉ:

\[
(12{,}000-8{,}000)\times60=240{,}000\text{ spans}
\]

Khi arrival rate giảm xuống 5.000 spans/s và exporter tiếp tục xử lý 8.000 spans/s, queue có thể giảm khoảng 3.000 spans/s. Thời gian drain backlog 240.000 spans trong điều kiện đó là khoảng 80 giây.

\[
\text{drain time}\approx\frac{Q}{\mu-\lambda}
\]

Các phép tính này là mô hình gần đúng. Batch size, kích thước payload, retry, nhiều pipeline và thời gian xử lý không đồng nhất khiến capacity thực tế cần được đo bằng tải đại diện.

## 3. Các chặng có thể nghẽn trong telemetry pipeline

Telemetry đi qua nhiều queue và điểm xử lý. Một chặng đầy có thể khiến dữ liệu bị chậm, bị từ chối hoặc bị drop ở chặng trước.

~~~mermaid
flowchart LR
    APP[Spring Boot app] --> SDK[SDK batch processor queue]
    SDK --> RX[Collector receiver]
    RX --> PROC[Collector processors]
    PROC --> EQ[Exporter sending queue]
    EQ --> BE[Telemetry backend]
    BE --> STORE[Storage and index]
~~~

| Chặng | Rủi ro khi burst | Cơ chế bảo vệ |
|---|---|---|
| SDK/Agent | Queue đầy, export chậm | Batch processor, queue limit, sampling |
| Network/receiver | Kết nối, request hoặc payload tăng | Connection limits, flow control, receiver capacity |
| Collector processors | CPU/memory tăng | Memory limiter, batch, giới hạn processor |
| Exporter queue | Backend chậm hoặc mất kết nối | Bounded sending queue, retry, persistent storage |
| Backend ingest | Ingest quota hoặc index quá tải | Tenant quota, rate limit, retention và capacity |
| Storage/query | Index, compaction hoặc query chậm | Cardinality control, retention, tiering |

Không nên chỉ theo dõi CPU của Collector. Một Collector có CPU thấp vẫn có thể có exporter queue đầy vì backend không nhận dữ liệu; ngược lại CPU cao có thể đến từ transform, tail sampling hoặc cardinality processing.

## 4. Bảo vệ ứng dụng bằng SDK batch processor

Ứng dụng không nên gửi mỗi span đồng bộ trên request thread. BatchSpanProcessor gom spans và export bất đồng bộ, giúp giảm số lần gọi exporter và tránh gắn trực tiếp thời gian chờ backend vào latency của request.

Batch processor có queue giới hạn. Khi tốc độ tạo spans vượt khả năng export đủ lâu, queue có thể đầy và spans mới có thể bị drop. Đây là hành vi bảo vệ tài nguyên: một pipeline telemetry không nên giữ vô hạn dữ liệu trong heap của ứng dụng nghiệp vụ.

Với OpenTelemetry Java SDK, các biến môi trường phổ biến để điều chỉnh BatchSpanProcessor gồm:

| Biến | Vai trò |
|---|---|
| OTEL_BSP_MAX_QUEUE_SIZE | Giới hạn số spans chờ export |
| OTEL_BSP_MAX_EXPORT_BATCH_SIZE | Số spans tối đa trong một export batch |
| OTEL_BSP_SCHEDULE_DELAY | Khoảng thời gian chờ trước lần export batch tiếp theo |
| OTEL_BSP_EXPORT_TIMEOUT | Thời hạn cho một lần export |

Tên và cách áp dụng cấu hình phụ thuộc SDK/version. Kiểm tra tài liệu đúng phiên bản Java SDK hoặc Java Agent đang chạy. Không đặt queue lớn chỉ để tránh drop trong một burst chưa đo; queue lớn làm tăng heap, GC pressure và thời gian tồn đọng dữ liệu.

Một batch lớn có thể tăng throughput và giảm số lần gọi exporter, nhưng cần nhiều memory hơn và có thể làm dữ liệu chờ lâu hơn. Một batch nhỏ giảm độ trễ chờ nhưng tăng overhead của network/export. Điều chỉnh queue size, batch size và schedule delay cùng nhau bằng benchmark.

Logs SDK có BatchLogRecordProcessor với queue và batch controls riêng; không dùng nhầm biến OTEL_BSP của spans để cấu hình log processor. Metrics thường được export theo chu kỳ qua MetricReader/PeriodicExportingMetricReader, nên cần theo dõi export interval, timeout và reader/exporter behavior tương ứng. Mỗi signal có thể có buffering và failure semantics khác nhau; kiểm tra đúng SDK và exporter đang chạy.

Với Java SDK, nhóm biến thường gặp cho log batching có prefix OTEL_BLRP, còn metrics periodic reader có các biến OTEL_METRIC_EXPORT_INTERVAL và OTEL_METRIC_EXPORT_TIMEOUT. Mức hỗ trợ phụ thuộc SDK/version và cách Java Agent cấu hình signal.

Các biến log batching tương ứng thường gồm OTEL_BLRP_MAX_QUEUE_SIZE, OTEL_BLRP_MAX_EXPORT_BATCH_SIZE, OTEL_BLRP_SCHEDULE_DELAY và OTEL_BLRP_EXPORT_TIMEOUT. Cấu hình metric export interval/timeout điều khiển chu kỳ đọc và export metrics; nó không phải queue size cho từng span. Đừng áp dụng một giá trị chung cho cả ba signal nếu tải và yêu cầu độ trễ khác nhau.

## 5. Sampling ở ứng dụng để giảm tải từ sớm

Head sampling ở SDK/Agent quyết định trace ngay khi bắt đầu. Khi trace không được chọn, spans của trace đó không cần đi qua toàn bộ pipeline export. Đây là cách giảm tải sớm nhất cho Collector và backend.

Các cách chọn trace có thể gồm:

- Parent-based ratio sampling để giữ quyết định từ trace cha.
- Giữ một tỷ lệ trace đại diện cho lưu lượng bình thường.
- Ưu tiên một số nguồn hoặc operation có giá trị điều tra cao nếu policy và sampler hỗ trợ.
- Dùng metrics để theo dõi tổng thể thay vì cố giữ mọi trace.

Sampling ratio thấp làm giảm số trace lưu trữ nhưng cũng có thể bỏ qua lỗi hiếm hoặc latency bất thường. Nếu sampler chỉ quyết định ở đầu trace, nó chưa biết request sẽ kết thúc với lỗi hay vượt SLO. Hãy cân nhắc điều tra lỗi và chi phí trước khi chọn ratio.

Head sampling giúp giảm tải ở ứng dụng/đường truyền, nhưng không thay thế bounded queue. Burst vẫn có thể làm tăng số spans được chọn, đặc biệt khi request rate tăng mạnh.

## 6. Tail sampling và chi phí trước điểm quyết định

Tail sampling ở Collector quyết định giữ trace sau khi nhận đủ dữ liệu hoặc hết thời gian chờ. Nó có thể giữ các trace lỗi, chậm hoặc có thuộc tính cần điều tra, nhưng Collector phải tiếp nhận và giữ trạng thái trace trong lúc chờ quyết định.

Trong burst:

- Số trace đồng thời tăng, làm tăng memory của tail sampler.
- Nhiều spans đến cùng lúc có thể làm tăng CPU và queue.
- Nếu spans của cùng trace đến các Collector khác nhau, sampler có thể thiếu dữ liệu.
- decision_wait dài hơn giúp nhận thêm spans nhưng giữ state lâu hơn.

Tail sampling giảm lượng dữ liệu gửi tiếp tới trace backend; nó không loại bỏ chi phí nhận OTLP và xử lý trước sampler. Dùng head sampling ở upstream để giảm lượng nền, sau đó tail sampling khi cần giữ chọn lọc lỗi/trace chậm, nếu kiến trúc và chi phí cho phép.

Khi scale gateway có tail sampling, cần định tuyến spans theo Trace ID hoặc cơ chế tương đương để các spans của một trace được gom về cùng sampler. Không tăng replica đơn thuần nếu điều đó làm phân tán trace.

## 7. Bounded queue và backpressure

Mỗi queue phải có giới hạn rõ ràng. Bounded queue bảo vệ memory, giúp hệ thống có ngưỡng quá tải xác định và tạo tín hiệu để điều chỉnh capacity.

Backpressure là cơ chế khiến chặng upstream giảm tốc hoặc nhận biết rằng downstream không thể tiếp nhận thêm. Tùy giao thức và exporter, tín hiệu có thể là flow control, request bị từ chối hoặc lỗi export có thể retry. Không phải mọi SDK và receiver đều truyền backpressure ngược tới request thread của ứng dụng.

Khi queue đầy, hành vi có thể là:

- Từ chối batch mới.
- Trả lỗi để sender retry nếu lỗi được xem là retryable.
- Drop dữ liệu khi retry không còn khả năng hoặc queue của SDK đã đầy.
- Ghi nhận số lượng refused/dropped telemetry để cảnh báo.

Không dùng queue vô hạn. Queue vô hạn biến burst thành memory leak có độ trễ; khi hệ thống chạm giới hạn memory, Collector hoặc ứng dụng có thể bị OOM và mất nhiều dữ liệu hơn.

## 8. Memory limiter bảo vệ Collector

Memory limiter processor theo dõi memory của Collector và từ chối tạm thời dữ liệu khi vượt ngưỡng cấu hình. Điều này giúp Collector có cơ hội giải phóng memory thay vì tiếp tục nhận dữ liệu cho tới khi process bị OOM.

Các tham số thường gặp:

| Tham số | Ý nghĩa |
|---|---|
| check_interval | Chu kỳ kiểm tra memory |
| limit_mib | Ngưỡng memory của Collector |
| spike_limit_mib | Phần headroom cho spike ngắn |

Ví dụ cấu hình minh họa:

Đây là fragment của Collector configuration; receiver và exporter tương ứng phải được khai báo trong cấu hình đầy đủ.

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1500
    spike_limit_mib: 300
  batch:
    timeout: 5s
    send_batch_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
~~~

Đặt memory_limiter sớm trong pipeline để bảo vệ các processor phía sau. Giới hạn phải được tính cùng với memory limit của container và phần memory dành cho runtime, queue, exporter và các thành phần khác. Không đặt limit_mib bằng đúng memory limit của pod; Collector cần headroom để hoạt động và phản ứng trước khi container bị kill.

Ví dụ trên không phải sizing mặc định cho mọi workload. Chọn giá trị theo memory limit, payload size, số pipeline và benchmark của Collector version đang triển khai.

Trong memory_limiter, limit_mib là ngưỡng hard limit theo cấu hình; spike_limit_mib tạo khoảng đệm để processor phản ứng trước khi chạm giới hạn. Cần để container memory limit cao hơn ngưỡng Collector dự kiến sử dụng, chừa chỗ cho runtime và các allocations ngoài phần heap mà limiter theo dõi. Kiểm tra semantics cụ thể của Collector version.

## 9. Batch processor làm phẳng lưu lượng

Batch processor gom nhiều telemetry records trước khi chuyển tiếp. Nó giảm số lần export và có thể tăng hiệu quả network/backend khi receiver nhận nhiều request nhỏ.

Hai tham số thường được điều chỉnh:

- timeout: thời gian tối đa chờ batch trước khi gửi.
- send_batch_size: ngưỡng số phần tử kích hoạt gửi batch; không phải lúc nào cũng là giới hạn cứng tối đa.

Một số phiên bản còn hỗ trợ send_batch_max_size để giới hạn batch tối đa. Hãy kiểm tra schema của đúng Collector version.

Batch quá nhỏ làm tăng số lần export và overhead. Batch quá lớn làm tăng memory, độ trễ chờ và kích thước payload. Khi có burst, batch có thể gom dữ liệu thành các đợt gửi hiệu quả hơn, nhưng không làm tăng năng lực tiêu thụ bền vững của backend.

Đặt memory_limiter trước batch để hạn chế memory trước khi batch processor giữ thêm dữ liệu. Thứ tự processor phải được khai báo rõ trong từng pipeline.

## 10. Exporter sending queue và retry có giới hạn

Exporter queue tách tốc độ xử lý của Collector khỏi tốc độ nhận của backend. Khi backend chậm trong thời gian ngắn, queue có thể giữ các batch để gửi sau. Retry giúp xử lý lỗi tạm thời như timeout hoặc backend unavailable.

Retry cần có backoff và giới hạn thời gian. Nếu retry vô thời hạn trong khi backend ngừng hoạt động, queue sẽ đầy và dữ liệu mới không còn chỗ. Khi đó cần một policy rõ ràng: giữ trong giới hạn, từ chối upstream hoặc drop theo mức ưu tiên đã định.

Ví dụ cấu hình exporter helper minh họa:

~~~yaml
exporters:
  otlp:
    endpoint: telemetry-backend.example.internal:4317
    tls:
      insecure: false
    sending_queue:
      enabled: true
      queue_size: 1000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 5m
~~~

Đây là cấu hình minh họa; khả năng và tên tham số phụ thuộc exporter, distribution và phiên bản Collector. queue_size thuộc queue của exporter helper, không nên mặc định hiểu là số spans. Hãy kiểm tra đơn vị và semantics của component cụ thể trước khi quy đổi capacity.

Không bật retry vô hạn mà không có queue limit. Không đặt max_elapsed_time dài hơn thời gian dữ liệu còn có giá trị điều tra nếu backend retention hoặc SLA yêu cầu giới hạn khác.

## 11. Persistent queue giúp vượt qua restart

Queue trong memory mất dữ liệu khi Collector process hoặc pod bị restart. Persistent queue có thể ghi dữ liệu chờ gửi xuống disk để tiếp tục export sau khi process khởi động lại, nếu exporter và storage extension hỗ trợ cơ chế đó.

Ví dụ minh họa với file storage extension:

~~~yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

exporters:
  otlp:
    endpoint: telemetry-backend.example.internal:4317
    sending_queue:
      enabled: true
      storage: file_storage
    retry_on_failure:
      enabled: true
      max_elapsed_time: 5m

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
~~~

Persistent queue cần volume bền vững được mount vào đúng đường dẫn. Nếu pod dùng ephemeral filesystem, queue vẫn mất khi pod bị thay thế. Dùng một queue directory riêng cho từng replica trừ khi storage implementation xác nhận hỗ trợ chia sẻ; không cho nhiều Collector cùng ghi một file queue tùy tiện.

Disk không phải tài nguyên vô hạn. Theo dõi dung lượng, IOPS, lỗi ghi, compaction và thời gian backlog. Đặt quota hoặc alert trước khi volume đầy. Khi disk đầy, persistent queue không còn bảo vệ được exporter.

Persistent queue có thể tăng khả năng phục hồi qua restart, nhưng không phải cơ chế đảm bảo exactly-once. Retry sau khi lỗi có thể tạo tình huống gửi lại; backend và pipeline cần chấp nhận semantics delivery phù hợp.

## 12. Xác định policy khi queue đầy

Khi queue đầy, hệ thống cần chọn hành vi phù hợp với giá trị của từng loại telemetry:

| Tín hiệu | Ưu tiên thường gặp | Cách suy giảm có thể cân nhắc |
|---|---|---|
| Traces lỗi hoặc latency cao | Cao cho điều tra sự cố | Giữ qua sampling policy, route tới pipeline ưu tiên |
| Traces thành công thông thường | Trung bình | Giảm head sampling ratio trong thời gian quá tải |
| Metrics RED/SLO và health | Cao | Giữ metric quan trọng, giảm dimensions không cần |
| Metrics debug chi tiết | Thấp hơn | Giảm collection frequency hoặc loại metric phụ |
| Logs ERROR/WARN | Cao | Giữ có giới hạn và tránh log storm |
| Logs DEBUG/TRACE | Thấp trong production | Tắt hoặc drop khi vượt budget |

Collector không tự bảo đảm ưu tiên theo severity hay giá trị nghiệp vụ trong một queue dùng chung. Nếu cần isolation, tách receiver/pipeline/exporter hoặc destination theo policy. Xác định rõ queue nào dành cho tín hiệu nào và cách chúng chia sẻ CPU, memory, disk.

Không drop tất cả telemetry khi quá tải mà không có chỉ báo. Ghi nhận số lượng refused/dropped theo signal và phát cảnh báo bằng kênh độc lập nếu có thể.

## 13. Load shedding có chủ đích

Load shedding là loại bỏ một phần công việc khi hệ thống không thể xử lý tất cả mà vẫn bảo vệ phần quan trọng. Với telemetry, có thể áp dụng theo nhiều lớp:

1. Giảm head sampling ratio cho trace bình thường.
2. Giữ trace lỗi hoặc trace vượt latency threshold nếu sampler hỗ trợ.
3. Tắt debug instrumentation hoặc giảm event detail tạm thời.
4. Loại bỏ attributes không cần thiết và dimensions cardinality cao.
5. Giảm tần suất metric ít quan trọng.
6. Drop logs mức DEBUG/TRACE trước khi drop ERROR.
7. Giới hạn payload hoặc record quá lớn theo policy.

Load shedding phải được kiểm thử trước. Nếu policy chỉ được bật trong incident mà chưa từng chạy ở staging, có thể vô tình loại bỏ dữ liệu cần thiết hoặc tạo một dạng tải mới cho Collector.

Giữ một bộ telemetry tối thiểu cho sức khỏe hệ thống: request rate, error rate, latency, queue occupancy, memory, exporter failures và dropped/refused counts. Khi pipeline telemetry quá tải, chính các tín hiệu tối thiểu này giúp xác định tình trạng.

## 14. Retry storm và vòng lặp khuếch đại tải

Retry ở ứng dụng nghiệp vụ và retry của exporter là hai lớp khác nhau. Khi dependency chậm, ứng dụng có thể retry request; mỗi attempt có thể sinh thêm spans và logs. Đồng thời Collector retry export vì backend chậm. Hai lớp retry cùng lúc có thể khuếch đại tải.

Ví dụ:

~~~mermaid
flowchart TD
    R[Dependency chậm] --> A[Application retries]
    A --> T[More spans and logs]
    T --> C[Collector queues fill]
    C --> E[Exporter retries]
    E --> B[Backend vẫn chậm]
    B --> R
~~~

Giảm khuếch đại bằng:

- Exponential backoff và jitter cho retry nghiệp vụ.
- Giới hạn số lần retry và tổng thời gian retry.
- Circuit breaker hoặc bulkhead cho dependency khi phù hợp.
- Không log toàn bộ stack trace lặp lại ở mỗi attempt nếu không cần.
- Không tạo thêm custom span trùng với client instrumentation của từng attempt.
- Giới hạn retry của exporter và theo dõi queue saturation.

Không dùng telemetry exporter retry như cơ chế retry request nghiệp vụ. Hai lớp có mục tiêu, timeout và hậu quả khác nhau.

## 15. Tách pipeline để một tín hiệu không chiếm hết tài nguyên

Traces, metrics và logs có đặc tính dữ liệu khác nhau. Traces có thể tăng theo request rate và fan-out; logs có thể bùng nổ do exception loop; metrics thường ít record hơn nhưng cardinality cao có thể làm backend tốn nhiều tài nguyên.

Tách pipeline theo signal hoặc theo nhóm ưu tiên giúp:

- Cấu hình batch, queue và exporter độc lập.
- Áp dụng sampling cho traces mà không ảnh hưởng metrics.
- Giữ logs ERROR trong khi giảm DEBUG.
- Dùng backend hoặc tenant khác nhau.
- Đặt quota và cảnh báo riêng cho từng luồng.

Một pipeline riêng không tự tạo ra isolation nếu tất cả vẫn dùng chung một queue, cùng memory limit hoặc cùng exporter destination. Cần xác định ranh giới tài nguyên thực tế và tránh để debug stream chiếm toàn bộ capacity dành cho tín hiệu vận hành.

## 16. Scale Collector theo bottleneck

Collector gateway có thể scale ngang khi nhiều replica có thể xử lý độc lập. Tuy nhiên, trước khi tăng replica cần xác định bottleneck:

| Dấu hiệu | Hướng xem xét |
|---|---|
| CPU cao, queue chưa đầy | Tăng CPU hoặc giảm processor cost |
| Memory cao, nhiều trace đồng thời | Điều chỉnh memory limit, sampling hoặc tail sampler capacity |
| Exporter queue tăng, backend chậm | Tăng backend capacity hoặc điều chỉnh retry/queue |
| Receiver refused tăng | Kiểm tra Collector capacity và backpressure upstream |
| Network bão hòa | Kiểm tra payload size, compression và topology |
| Disk queue tăng liên tục | Backend không theo kịp; cần xử lý throughput, không chỉ tăng disk |

Autoscaling chỉ có tác dụng khi hệ thống downstream có thể tiếp nhận năng lực mới. Tăng Collector replicas trong khi backend đã chạm ingest quota có thể làm backend quá tải hơn.

CPU là tín hiệu hữu ích nhưng không đủ. Kết hợp CPU, memory, queue occupancy, exporter failures, receiver refused và throughput để quyết định scale.

Với tail sampling hoặc stateful processors, scale cần giữ routing/affinity theo Trace ID. Nếu không, trace có thể bị phân tán giữa replicas và kết quả sampling không đầy đủ.

## 17. Kubernetes: readiness, shutdown và disruption

Khi Collector chạy trên Kubernetes, deployment cần có:

- Readiness probe để chỉ nhận traffic khi Collector sẵn sàng.
- Liveness probe không quá nhạy để tránh restart liên tục khi backend tạm thời chậm.
- Resource requests/limits phù hợp với benchmark.
- Graceful termination đủ thời gian flush batch và queue.
- Rolling update giữ đủ replicas trong lúc thay pod.
- PodDisruptionBudget nếu cần giới hạn số pod bị gián đoạn cùng lúc.
- Persistent volume cho queue nếu cần sống qua pod replacement.

Readiness của Collector không nên phụ thuộc hoàn toàn vào backend nếu thiết kế cho phép queue và retry khi backend tạm ngừng. Nếu probe đánh dấu mọi pod unready chỉ vì backend chậm, ứng dụng có thể mất toàn bộ receiver endpoint trong khi Collector vẫn có khả năng tiếp nhận có giới hạn.

Ngược lại, readiness không được báo healthy khi Collector không thể nhận dữ liệu hoặc memory đã ở trạng thái nguy hiểm. Chọn probe theo vai trò của Collector: agent gần ứng dụng và gateway tập trung có thể có tiêu chí khác nhau.

Graceful shutdown cần được thử nghiệm khi queue đang có dữ liệu. Xác nhận thời gian termination, flush timeout và persistent queue behavior của phiên bản Collector đang dùng.

## 18. Tự giám sát telemetry pipeline

Pipeline cần có telemetry riêng để phát hiện khi chính nó bị nghẽn. Theo dõi tối thiểu:

- Receiver accepted và refused telemetry theo signal.
- Exporter sent, failed và retry counts.
- Sending queue size, capacity và thời gian chờ.
- Collector process memory, CPU và runtime health.
- Disk usage, disk I/O và persistent queue errors.
- Batch size, export latency và request failures.
- Backend ingest rate, quota và rejection.
- SDK dropped spans hoặc exporter errors nếu ứng dụng expose được.

Collector có internal telemetry metrics và health endpoints tùy distribution/version. Tên metric và cấu hình expose có thể thay đổi; kiểm tra endpoint metrics của đúng bản build và xác nhận dashboard dùng metric đang thực sự được phát.

Không chỉ gửi toàn bộ self-telemetry qua chính pipeline đang được giám sát. Khi Collector hoặc backend quá tải, kênh giám sát cũng có thể mất. Giữ một kênh health tối thiểu hoặc monitoring hạ tầng độc lập để biết Collector đã down, pod OOM hoặc disk đầy.

## 19. Cảnh báo theo triệu chứng, không chỉ theo CPU

Các cảnh báo nên phản ánh nguy cơ mất telemetry và ảnh hưởng tới ứng dụng:

| Cảnh báo | Ý nghĩa |
|---|---|
| Queue occupancy tăng liên tục | Downstream không theo kịp arrival rate |
| Queue gần capacity | Nguy cơ drop/refuse dữ liệu |
| Receiver refused tăng | Collector đang từ chối ingest |
| Exporter failures kéo dài | Backend hoặc network không nhận dữ liệu |
| SDK dropped spans tăng | Ứng dụng không export hết spans |
| Collector memory sát limit | Nguy cơ memory limiter liên tục từ chối hoặc OOM |
| Persistent volume gần đầy | Queue không còn chỗ lưu |
| Backend ingest quota/rejection tăng | Cần giảm volume hoặc tăng capacity |

Đặt ngưỡng theo baseline và thời gian kéo dài. Một spike ngắn của queue có thể bình thường nếu queue nhanh chóng drain; queue tăng liên tục hoặc không giảm sau khi burst kết thúc là dấu hiệu thiếu throughput.

## 20. Kiểm thử overload và recovery

Không nên đợi production có sự cố mới biết queue hoạt động ra sao. Kiểm thử có kiểm soát trong môi trường staging:

1. Tạo tải nền ổn định và đo baseline.
2. Tăng request rate theo từng bậc để tạo burst.
3. Tạo fan-out hoặc lỗi có kiểm soát để mô phỏng retry/log storm.
4. Giới hạn throughput backend hoặc tạm dừng backend trong một khoảng ngắn.
5. Theo dõi SDK queue, Collector memory, exporter queue và refused/dropped counts.
6. Khôi phục backend và đo thời gian drain backlog.
7. Restart một Collector replica khi queue còn dữ liệu để kiểm tra persistence và graceful shutdown.
8. Tăng tải vượt capacity có chủ đích để xác nhận load shedding hoạt động.
9. Xác nhận request latency và error rate của ứng dụng vẫn trong giới hạn chấp nhận.
10. Lặp lại với traces, metrics và logs riêng để xác định tín hiệu nào gây áp lực lớn nhất.

Đặt tiêu chí thành công trước khi thử nghiệm: không OOM, request SLO được bảo vệ, queue có giới hạn, drop/refused được đo, backend recovery có thời gian drain chấp nhận được và telemetry quan trọng còn đủ để điều tra.

## 21. Runbook khi telemetry pipeline bị quá tải

Khi cảnh báo queue hoặc dropped telemetry xuất hiện:

1. Xác định signal và pipeline bị ảnh hưởng: traces, metrics hay logs.
2. So sánh arrival rate, export rate và queue growth.
3. Kiểm tra backend health, quota, latency và network.
4. Kiểm tra Collector CPU/memory, receiver refused và exporter failures.
5. Nếu backend chậm, giữ retry có giới hạn và xác nhận queue còn capacity.
6. Nếu burst vẫn tiếp tục, áp dụng sampling hoặc load shedding đã được phê duyệt.
7. Giảm log DEBUG/TRACE hoặc attributes không cần trước khi làm mất tín hiệu ERROR/SLO.
8. Scale Collector chỉ khi downstream có thể tiếp nhận thêm dữ liệu.
9. Khi backend hồi phục, theo dõi tốc độ drain và tránh tạo retry storm mới.
10. Sau incident, đối chiếu dropped/refused counts và điều chỉnh capacity hoặc policy.

Không tăng queue hoặc timeout một cách mù quáng trong incident. Thay đổi đó có thể chỉ kéo dài thời gian trước khi hệ thống đầy và làm recovery khó dự đoán hơn.

## 22. Cân bằng độ bền dữ liệu và chi phí

Mỗi cơ chế bảo vệ có chi phí:

| Cơ chế | Lợi ích | Chi phí/đánh đổi |
|---|---|---|
| SDK bounded queue | Bảo vệ heap ứng dụng, hấp thụ burst ngắn | Có thể drop khi queue đầy |
| Head sampling | Giảm tải sớm cho app/network/Collector | Có thể bỏ trace lỗi hiếm |
| Tail sampling | Giữ trace theo kết quả cuối cùng | Tốn memory/CPU và cần routing theo trace |
| Collector batch | Giảm số lần export | Tăng memory và độ trễ chờ |
| Exporter queue | Tách ingest khỏi backend throughput | Tốn memory hoặc disk |
| Persistent queue | Sống qua restart và outage ngắn | Tốn disk/IOPS, cần quản lý volume |
| Retry | Phục hồi lỗi tạm thời | Có thể kéo dài backlog và tạo tải khi backend hồi phục |
| Load shedding | Bảo vệ pipeline và tín hiệu quan trọng | Mất một phần dữ liệu theo policy |
| Scale out | Tăng throughput xử lý | Tăng chi phí và có thể không giúp khi backend là bottleneck |

Không có cấu hình tối ưu cho mọi hệ thống. Chọn mức durability theo giá trị điều tra, thời gian outage cần chịu đựng, ngân sách disk/memory và khả năng backend. Traces lỗi hoặc telemetry phục vụ SLO có thể cần ưu tiên hơn dữ liệu debug có thể tái tạo.

## 23. Checklist thiết kế cơ chế tự bảo vệ

1. Đo arrival rate bình thường, burst peak và export throughput của từng signal.
2. Xác định bounded queue ở SDK, Collector và exporter; không dùng queue vô hạn.
3. Đặt SDK batch processor và sampling phù hợp để bảo vệ ứng dụng.
4. Đặt memory_limiter sớm trong Collector pipeline và batch ở vị trí phù hợp.
5. Cấu hình exporter queue, retry backoff và max elapsed time có giới hạn.
6. Chọn persistent queue khi cần vượt qua restart/outage và có disk budget.
7. Tách pipeline hoặc quota khi cần ưu tiên traces, metrics và logs.
8. Có load shedding đã kiểm thử cho debug và dữ liệu ít quan trọng.
9. Scale theo bottleneck và bảo đảm downstream có capacity.
10. Bảo đảm routing/affinity khi dùng tail sampling hoặc stateful processor.
11. Expose self-telemetry và có kênh giám sát độc lập.
12. Kiểm thử overload, backend outage, restart và recovery trong staging.

Với **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, tự bảo vệ luồng telemetry là giới hạn tốc độ và tài nguyên ở từng chặng, hấp thụ burst bằng queue/batch, phục hồi lỗi tạm thời bằng retry có thời hạn và loại bỏ có chủ đích dữ liệu ít quan trọng khi cần. Head sampling giảm tải sớm; tail sampling giữ trace có giá trị nhưng cần capacity và routing đúng; persistent queue giúp vượt qua một số lần restart nhưng không thay thế việc xử lý backlog. Đo queue, refused/dropped data và backend throughput trong overload test giúp bảo vệ ứng dụng Java/Spring Boot mà vẫn giữ được telemetry thiết yếu.
