# Kiểm tra phục hồi sau mất mạng hoặc khởi động lại Collector

Một pipeline OpenTelemetry có nhiều ranh giới truyền dữ liệu: ứng dụng Java/Spring Boot gửi telemetry đến Collector, Collector xử lý rồi gửi đến backend. Mất mạng, backend quá tải hoặc Collector khởi động lại có thể làm chậm, mất hoặc gửi lặp dữ liệu. Muốn kiểm tra khả năng phục hồi, cần biết dữ liệu đang nằm ở đâu, hàng đợi nào có trạng thái bền vững, retry kéo dài bao lâu và thành phần nào xác nhận đã nhận dữ liệu.

Ở phía JVM, BatchSpanProcessor và các processor tương tự giữ dữ liệu trong bộ nhớ. OTLP exporter có thể retry một số lỗi tạm thời, nhưng queue của SDK không phải hàng đợi bền vững qua lần JVM dừng đột ngột. Ở phía Collector, sending queue có thể dùng bộ nhớ hoặc storage extension như **file_storage**; khi cấu hình và volume phù hợp, dữ liệu đã được enqueue có thể còn sau khi Collector restart. Persistent queue không bảo vệ dữ liệu còn nằm ở SDK, đang ở processor buffer hoặc chưa được ghi vào storage.

Bài này giải thích các điểm có thể mất dữ liệu, retry và queue ở từng chặng, cấu hình persistent sending queue, graceful shutdown, hành vi khi restart/scale Collector, khác biệt giữa traces/metrics/logs và quy trình fault-injection để xác nhận dữ liệu được phục hồi sau sự cố.

## Bản đồ các ranh giới tin cậy

~~~mermaid
flowchart LR
    A["Spring Boot JVM"] --> B["SDK batch / metric reader"]
    B --> C["OTLP exporter"]
    C --> D["Collector receiver"]
    D --> E["Processors / batch"]
    E --> F["Sending queue"]
    F --> G["Backend exporter"]
    G --> H["Telemetry backend"]
    F -. "persistent storage nếu cấu hình" .-> I["Disk / PVC"]
~~~

Mỗi chặng có cơ chế giữ dữ liệu và cách xác nhận riêng:

| Chặng | Cơ chế thường gặp | Khi tiến trình dừng hoặc mất kết nối |
|---|---|---|
| Instrumentation → SDK processor | Queue hoặc buffer trong JVM | Mất khi JVM crash hoặc bị kill trước khi flush |
| SDK → Collector | OTLP exporter, timeout và retry | Retry có giới hạn; queue SDK vẫn hữu hạn và nằm trong bộ nhớ |
| Collector receiver → processor | Dữ liệu trong lần xử lý hiện tại và batch buffer | Buffer chưa được gửi vào exporter queue có thể mất khi Collector crash |
| Collector exporter queue | In-memory queue hoặc persistent queue | In-memory queue mất khi process dừng; persistent queue có thể phục hồi từ storage |
| Collector → backend | Retry/backoff, queue và timeout | Có thể retry khi backend tạm thời lỗi; hết thời gian retry hoặc đầy queue có thể làm mất dữ liệu |
| Backend ingest → storage | ACK và cơ chế lưu trữ của backend | Collector chỉ biết kết quả mà endpoint trả về; cần kiểm tra backend ingest thực tế |

Không có một cài đặt retry duy nhất bảo đảm mọi dữ liệu được giao exactly-once. Nếu backend đã nhận request nhưng response bị mất trên mạng, exporter có thể gửi lại request. Hệ thống cần chấp nhận khả năng duplicate và dùng trace/span identity, metric timestamps hoặc cơ chế dedup của backend khi phù hợp.

## Phân biệt lỗi tạm thời và lỗi không thể retry

Exporter thường retry các lỗi được xem là tạm thời, ví dụ backend không sẵn sàng hoặc quá tải. Lỗi xác thực, cấu hình sai hay payload không hợp lệ cần sửa nguyên nhân; retry liên tục không làm request trở nên hợp lệ.

| Lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Network unavailable | DNS lỗi, connection refused, route bị mất | Retry có backoff; kiểm tra DNS, network policy và endpoint |
| Timeout | Backend phản hồi chậm hoặc packet bị mất | Kiểm tra latency, batch size, timeout và capacity |
| Backend tạm ngừng | HTTP 503, gRPC UNAVAILABLE | Retry trong giới hạn cấu hình và theo dõi queue |
| Quá tải/rate limit | HTTP 429, gRPC RESOURCE_EXHAUSTED | Giảm tốc độ, tăng capacity hoặc điều chỉnh retry/backoff |
| Authentication | HTTP 401/403, UNAUTHENTICATED | Sửa token, certificate, headers hoặc quyền |
| Request không hợp lệ | HTTP 400, INVALID_ARGUMENT | Sửa schema, attributes hoặc phiên bản tương thích |
| Partial success | Response báo một phần record bị từ chối | Kiểm tra rejected count và lý do; không xem là lỗi transport để retry toàn bộ |

Retry có thể được thực hiện ở SDK exporter và ở Collector exporter. Hai lớp này bảo vệ hai kết nối khác nhau: JVM đến Collector và Collector đến backend. Nếu Collector vẫn nhận được dữ liệu từ JVM nhưng backend mất mạng, persistent queue ở Collector có thể giữ dữ liệu đã enqueue trong khi JVM tiếp tục gửi.

## Queue ở phía Java/Spring Boot

Với traces, BatchSpanProcessor gom span vào queue trong bộ nhớ rồi gửi theo batch. Các giới hạn thường cần quan tâm gồm:

- maxQueueSize: số span tối đa đang chờ.
- maxExportBatchSize: số span tối đa trong một lần export.
- scheduleDelay: khoảng chờ trước lần export theo lịch.
- exportTimeout: thời gian tối đa chờ một lần export.

OpenTelemetry Java Agent/SDK có thể cấu hình các giá trị BatchSpanProcessor qua environment variables hoặc system properties, ví dụ:

~~~bash
OTEL_BSP_MAX_QUEUE_SIZE=8192
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=1024
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_EXPORT_TIMEOUT=30000
OTEL_EXPORTER_OTLP_TIMEOUT=10000
~~~

Tên biến và đơn vị phải được xác minh theo phiên bản Java Agent/SDK. Các giá trị ví dụ chỉ minh họa cách điều chỉnh queue và timeout; tăng queue làm tăng bộ nhớ JVM và không biến queue thành durable storage.

Khi Collector không truy cập được, OTLP exporter thử gửi lại những lỗi có thể retry theo chính sách exporter. Nếu sự cố kéo dài, queue của BatchSpanProcessor có thể đầy; span mới có thể bị loại bỏ. Khi exporter đã trả lỗi cuối cùng, BatchSpanProcessor không phải một hàng đợi lưu trữ bền vững để giữ batch đó vô thời hạn. Khi JVM bị kill đột ngột, mọi span còn trong queue bộ nhớ đều có thể mất.

Metrics thường được xuất theo chu kỳ qua PeriodicMetricReader hoặc qua MeterRegistry/exporter của Micrometer. Không nên giả định metrics có cùng queue và hành vi như BatchSpanProcessor. Khi export thất bại, cần kiểm tra reader/exporter cụ thể, interval, timeout, temporality và trạng thái aggregation. Logs dùng BatchLogRecordProcessor nếu ứng dụng thực sự đưa log event vào OpenTelemetry Logs pipeline; queue log cũng có giới hạn riêng.

Trong Spring Boot dùng Micrometer Tracing bridge OTel, cần xác định SDK/provider do Spring Boot, bridge hay Java Agent quản lý. Không tạo thêm một SDK thứ hai chỉ để tăng queue hoặc flush; cấu hình đúng cơ chế đang sở hữu provider.

## Queue và retry ở phía Collector

Collector exporter helper có thể dùng sending queue và retry policy. Nếu chỉ bật queue mặc định trong bộ nhớ, queue giúp tách tốc độ nhận khỏi tốc độ gửi nhưng không giữ dữ liệu qua process restart.

Để có queue bền vững, dùng storage extension và gắn storage đó vào sending queue. Ví dụ minh họa với OTLP/HTTP exporter:

~~~yaml
extensions:
  file_storage/queue:
    directory: /var/lib/otelcol/queue

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlphttp/backend:
    endpoint: https://telemetry.example.net
    sending_queue:
      enabled: true
      storage: file_storage/queue
      queue_size: 10000
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 10m

service:
  extensions: [file_storage/queue]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/backend]
~~~

Đây là cấu hình mẫu cần đối chiếu với Collector distribution/version thực tế. file_storage/queue phải được khai báo trong mục extensions và được bật trong service.extensions; sending_queue.storage tham chiếu đúng ID extension. queue_size và các tùy chọn queue có thể có semantics hoặc đơn vị khác theo phiên bản exporter helper; xác minh tài liệu component trước khi tính capacity.

max_elapsed_time giới hạn thời gian exporter tiếp tục retry một request. Khi đặt giới hạn hữu hạn như ví dụ, request có thể bị loại khỏi queue nếu backend không phục hồi trong cửa sổ đó. Đặt thời gian rất dài hoặc vô hạn cũng có rủi ro: queue có thể đầy, disk tăng đến giới hạn và Collector không còn nhận thêm dữ liệu. Chọn thời gian dựa trên mục tiêu phục hồi, dung lượng disk và khả năng backend xử lý backlog.

### Persistent queue cần storage bền vững

file_storage ghi queue vào thư mục trên filesystem. Để dữ liệu còn sau khi pod/container bị thay thế:

- Mount thư mục storage lên persistent volume hoặc disk có vòng đời dài hơn container.
- Bảo đảm Collector có quyền đọc/ghi và dung lượng dự phòng.
- Dùng đường dẫn riêng, ổn định cho từng Collector instance.
- Không để nhiều Collector process cùng ghi vào một thư mục storage nếu component không hỗ trợ mô hình đó.
- Bảo vệ disk chứa telemetry theo yêu cầu mã hóa, quyền truy cập và retention.
- Kiểm tra quy trình backup, restore và nâng cấp Collector theo hướng dẫn của version.

Nếu storage nằm trên filesystem tạm của container, queue có thể sống qua process restart trong cùng container nhưng mất khi container bị recreate hoặc chuyển node. Persistent queue cũng không bảo vệ dữ liệu trước khi record được enqueue, hoặc khi disk hỏng, hết dung lượng hay storage không thể mount.

Ước lượng dung lượng cần dựa trên tốc độ dữ liệu thực tế sau serialization, không chỉ số spans. Một phép tính sơ bộ:

\[
\text{Disk cần} \approx \text{Bytes/giây} \times \text{Thời gian outage} \times \text{Hệ số dự phòng}
\]

Ví dụ, nếu exporter tạo khoảng 2 MB/giây và cần chịu outage 15 phút, lượng payload thô là khoảng 1.8 GB trước overhead, metadata, compaction và khoảng trống an toàn. Hãy đo queue growth trong staging để chọn dung lượng volume và giới hạn queue. Khi nhiều signal hoặc exporter có queue riêng, tính tổng dung lượng của tất cả queue.

## Batch processor và vị trí dữ liệu đang chờ

Collector batch processor gom record trước khi chuyển đến exporter. Batch đang nằm trong bộ nhớ processor chưa nhất thiết đã được ghi vào persistent sending queue. Nếu Collector crash ngay lúc đó, batch buffer có thể mất. Vì vậy, cần phân biệt:

1. Record đã được receiver chấp nhận.
2. Record đang nằm trong processor hoặc batch buffer.
3. Record đã được exporter queue nhận.
4. Record đã được ghi vào persistent storage.
5. Backend đã phản hồi xác nhận.

Persistent sending queue chỉ cải thiện độ bền kể từ thời điểm record được ghi bền vững vào queue storage. Nó không tạo transaction xuyên suốt từ JVM đến backend. Giảm kích thước batch có thể giảm lượng dữ liệu nằm trong processor buffer, nhưng batch quá nhỏ làm tăng số request và overhead. Chọn batch timeout/size bằng đo tải thực tế.

## Phục hồi khi mất mạng giữa ứng dụng và Collector

Khi JVM không kết nối được Collector:

- SDK exporter thử retry các lỗi tạm thời trong chính sách được hỗ trợ.
- BatchSpanProcessor tiếp tục giữ span trong queue bộ nhớ cho đến khi queue đầy hoặc batch được lấy ra để export.
- Queue SDK có giới hạn; ứng dụng có thể mất telemetry khi outage dài hoặc JVM dừng.
- Persistent queue ở Collector chưa thể giúp vì record chưa đến Collector.

Các biện pháp:

- Đặt Collector agent/sidecar gần ứng dụng để giảm phụ thuộc network giữa service và gateway.
- Giữ timeout và retry hợp lý; tránh để exporter retry quá lâu gây cản trở shutdown.
- Điều chỉnh queue size dựa trên lưu lượng, thời gian outage cần chịu và heap JVM.
- Theo dõi export failure, queue saturation và dropped spans/logs.
- Nếu yêu cầu chịu outage dài hơn, cân nhắc một lớp agent có storage bền vững ở gần ứng dụng, nhưng phải đánh giá component và semantics của nó.

Không coi tăng OTEL_BSP_MAX_QUEUE_SIZE là giải pháp durable. Queue này nằm trong heap; JVM crash, OOM kill hoặc node mất điện vẫn làm mất dữ liệu chưa export.

## Phục hồi khi Collector mất mạng đến backend

Khi Collector vẫn nhận OTLP nhưng backend không truy cập được:

1. Receiver tiếp tục nhận telemetry nếu Collector còn capacity.
2. Processor chuyển batch đến exporter.
3. Sending queue tích lũy request đang chờ.
4. Exporter retry lỗi tạm thời theo backoff.
5. Khi backend phục hồi, exporter gửi backlog theo tốc độ consumer và capacity đích.

Trong giai đoạn backlog drain, lưu lượng gửi có thể cao hơn lưu lượng mới. Nếu backend không đủ capacity, queue tiếp tục tăng hoặc lại bị rate limit. Cần theo dõi queue size, queue capacity, retry và send latency; giới hạn tốc độ hoặc tăng capacity backend nếu cần.

Nếu queue đầy, hành vi có thể là block hoặc từ chối enqueue tùy cấu hình và phiên bản. Khi đó receiver có thể trả lỗi về ứng dụng, làm SDK retry và tạo áp lực ngược. Kiểm tra block_on_overflow, queue sizing và exporter helper docs của version đang dùng; không giả định queue luôn tự mở rộng.

Queue capacity cũng không đồng nghĩa với dung lượng disk còn trống. Queue có thể chạm giới hạn số request trước khi volume đầy, hoặc volume có thể đầy do dữ liệu khác trước khi queue đạt giới hạn. Theo dõi đồng thời queue size, queue capacity và filesystem free space.

## Phục hồi sau khi Collector khởi động lại

Có ba trường hợp khác nhau:

| Trường hợp | Dữ liệu có thể còn | Điều cần xác minh |
|---|---|---|
| Collector restart bình thường, in-memory queue | Queue trong RAM mất | Graceful shutdown có flush được phần đang xử lý không |
| Collector restart với file_storage queue trên disk bền vững | Request đã ghi vào persistent queue có thể được nạp lại | Storage extension được bật, đúng thư mục và volume còn nguyên |
| Pod bị recreate trên node khác, dùng filesystem tạm | Queue trên container filesystem có thể mất | Storage có PVC/disk bền vững và được attach lại không |

Khi Collector nhận SIGTERM, runtime có cơ hội dừng receiver, hoàn tất hoặc flush dữ liệu đang xử lý và đóng component theo lifecycle. Thời gian shutdown cần đủ cho hoạt động này. Khi process bị SIGKILL, OOM kill hoặc node mất điện, không có bảo đảm graceful flush.

Persistent queue có thể phục hồi những request đã được ghi bền vững. Những record đang ở receiver, processor buffer, batch buffer hoặc in-flight request chưa commit vào queue có thể mất hoặc được gửi lại tùy thời điểm và cơ chế retry. Vì vậy, kiểm thử cả graceful restart lẫn crash đột ngột.

## Graceful shutdown trong Kubernetes và Spring Boot

Kubernetes gửi tín hiệu kết thúc và chờ trong terminationGracePeriodSeconds trước khi cưỡng bức dừng container. Thời gian này cần đủ cho:

- Ứng dụng ngừng nhận request mới và hoàn tất request đang xử lý.
- SDK flush batch span/log và kết thúc provider theo lifecycle.
- Collector dừng nhận dữ liệu, xử lý phần đang chờ và đóng exporter.
- Sidecar/agent hoàn tất truyền dữ liệu nếu thứ tự shutdown được điều phối.

Ví dụ cấu hình thời gian chờ ở Pod:

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
~~~

Giá trị 60 giây chỉ là ví dụ; chọn theo thời gian flush/export và kích thước backlog. Nếu dùng Spring Boot graceful server shutdown:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
~~~

Graceful HTTP shutdown cho request ứng dụng thời gian hoàn tất. Nó không tự chứng minh mọi telemetry provider đã flush thành công. Với SDK do ứng dụng tự quản lý, gọi forceFlush/close theo lifecycle và chờ kết quả trong giới hạn thời gian. Với Java Agent hoặc auto-configuration, để đúng thành phần sở hữu SDK quản lý shutdown; tránh tạo provider thứ hai.

Nếu dùng sidecar Collector, kiểm tra thứ tự dừng ứng dụng và sidecar. Ứng dụng dừng trước khi Collector ngừng nhận dữ liệu giúp SDK còn cơ hội flush. Tuy nhiên, cơ chế termination của Kubernetes không nên được coi là bảo đảm tuyệt đối về thứ tự giữa nhiều container; thiết kế readiness, preStop và thời gian grace theo cách triển khai thực tế.

## Khác biệt phục hồi giữa traces, metrics và logs

Các signal không có cùng hành vi khi mất dữ liệu:

| Signal | Buffer/aggregation thường gặp | Rủi ro khi outage |
|---|---|---|
| Traces | Span được gom trong BatchSpanProcessor; sampling xảy ra trước export | Span bị loại ở sampling không thể khôi phục; queue đầy hoặc JVM crash làm mất span chưa export |
| Metrics | MetricReader thu thập aggregation theo interval; data point có temporality | Một lần export thất bại có thể làm mất khoảng delta; cumulative point sau có thể vẫn thể hiện tổng nếu stream tiếp tục và backend xử lý reset đúng |
| Logs | BatchLogRecordProcessor hoặc appender/bridge riêng | Queue log đầy hoặc logging pipeline không được nối với OTel làm mất record; stdout/file pipeline có vòng đời riêng |

Với delta metrics, mất một export interval có thể làm mất phần thay đổi của khoảng đó nếu không có cơ chế replay. Với cumulative metrics, điểm sau có thể chứa tổng từ start time nhưng chỉ khi stream tiếp tục và backend nhận đúng start time/reset semantics. Không suy luận rằng metrics tự phục hồi hoàn toàn sau outage.

Sampling cũng ảnh hưởng đến kiểm tra traces. Head sampling có thể loại span trước khi đưa vào processor; tail sampling ở Collector cần đủ span của trace trong cửa sổ quyết định. Khi kiểm thử export reliability, phân biệt dữ liệu không được sample với dữ liệu bị mất trong đường truyền.

## Retry, duplicate và xác nhận ingest

Retry giúp vượt qua lỗi tạm thời nhưng không tạo exactly-once delivery. Một tình huống điển hình:

1. Collector gửi batch đến backend.
2. Backend ghi dữ liệu thành công.
3. Response bị mất trên mạng.
4. Collector không biết request đã được nhận và gửi lại.
5. Backend có thể nhận duplicate nếu không có cơ chế dedup.

Vì vậy:

- Dùng Trace ID và Span ID để nhận diện span khi đối chiếu.
- Kiểm tra metric timestamp, Resource và data point attributes để phát hiện duplicate series/points.
- Với logs, dùng timestamp, trace context và event identity nếu ứng dụng có cung cấp.
- Không xem HTTP 200 đơn thuần là bằng chứng mọi record đã được ingest; kiểm tra partial success response và rejected count.
- Đối chiếu số record gửi, nhận, từ chối và lưu ở backend.

Collector exporter retry policy thường có exponential backoff và giới hạn thời gian. Nếu retry hết hạn hoặc request bị từ chối vĩnh viễn, dữ liệu có thể bị loại khỏi queue và cần cảnh báo. Đặt retry vô hạn không thay thế capacity planning vì queue và disk vẫn hữu hạn.

## Theo dõi chỉ số độ tin cậy

Theo dõi cả JVM và Collector để xác định dữ liệu đang mất ở đâu.

Ở ứng dụng:

- Exporter failure và timeout.
- Số span/log bị drop do queue đầy nếu SDK cung cấp metric/log tương ứng.
- Heap usage và GC pause.
- Tốc độ tạo span/log so với tốc độ export.
- Thời gian shutdown và kết quả flush.

Ở Collector:

- Số spans/metrics/log records nhận và export.
- Exporter send failures, retry và refused records.
- Sending queue size/capacity và enqueue failures.
- Batch processor activity và memory limiter refusals.
- Disk usage, file storage errors và thời gian drain backlog.
- Receiver refused data và exporter latency.

Tên internal telemetry metrics của Collector thay đổi theo version và component. Các họ metric thường cần tìm gồm exporter queue size/capacity, enqueue failures, send failures, sent records và receiver refused records. Xác minh tên thực tế qua endpoint internal metrics của đúng Collector version thay vì sao chép dashboard cũ.

Đặt cảnh báo cho queue gần đầy, queue tăng liên tục, disk sắp đầy, exporter lỗi kéo dài, receiver từ chối dữ liệu và backlog không giảm sau khi backend phục hồi. Một queue có thể đang hoạt động bình thường trong outage ngắn; xu hướng tăng liên tục mới là dấu hiệu cần hành động.

## Quy trình kiểm tra phục hồi

Thực hiện trong staging với backend thử nghiệm và marker riêng để không làm nhiễu telemetry production:

1. **Baseline:** ghi nhận tốc độ phát span/metric/log, queue size, số record đến backend và độ trễ export.
2. **Mất kết nối JVM → Collector:** chặn network trong thời gian xác định; quan sát SDK retry, queue saturation và dropped data.
3. **Khôi phục kết nối:** mở network; xác nhận exporter tiếp tục gửi và Collector nhận dữ liệu mới.
4. **Mất kết nối Collector → backend:** giữ receiver hoạt động nhưng chặn egress; quan sát sending queue và retry.
5. **Phục hồi backend:** mở egress; xác nhận backlog drain và tốc độ gửi không làm backend quá tải.
6. **Graceful restart:** gửi SIGTERM/restart Collector; xác nhận queue persistent được mở lại và dữ liệu chờ tiếp tục được gửi.
7. **Crash test:** kill process hoặc xóa pod test để mô phỏng dừng đột ngột; xác định phần dữ liệu mất ở các ranh giới RAM/disk.
8. **Storage test:** kiểm tra PVC còn gắn sau khi pod được schedule lại; thử disk gần đầy trong môi trường cô lập.
9. **Retry exhaustion:** cấu hình backend trả 401/403 hoặc lỗi payload; xác nhận lỗi được cảnh báo và không tạo vòng retry vô ích.
10. **Duplicate check:** so sánh marker và identity ở backend để phát hiện request được gửi lại.

Với mỗi thử nghiệm, ghi lại thời điểm bắt đầu/kết thúc, lỗi được tạo, queue size, số record phát, số record nhận và số record thiếu/trùng. Định nghĩa trước mức mất dữ liệu chấp nhận được và thời gian phục hồi mục tiêu.

Tiêu chí nghiệm thu nên cụ thể theo signal và theo ranh giới. Ví dụ: queue persistent được nạp lại sau restart; backlog giảm về baseline sau khi backend phục hồi; số marker duy nhất ở backend nằm trong mức sai lệch đã định; không có queue hoặc disk tăng liên tục; cảnh báo phát khi retry/queue vượt ngưỡng. Nếu chấp nhận duplicate, ghi rõ cách backend deduplicate hoặc cách truy vấn loại bản sao.

## Runbook khi phát hiện telemetry bị gián đoạn

| Bước | Hành động | Dấu hiệu cần tìm |
|---|---|---|
| 1 | Xác định signal và khoảng thời gian bị thiếu | Chỉ traces, metrics, logs hay cả ba |
| 2 | Kiểm tra trạng thái JVM và Collector | Restart count, OOM, readiness, termination reason |
| 3 | Kiểm tra kết nối theo từng hop | DNS, TCP/TLS, endpoint, auth và proxy |
| 4 | Kiểm tra SDK export | Retry/timeout, queue full, dropped spans/logs |
| 5 | Kiểm tra Collector receiver/processor | Refused records, memory limiter, batch buffer |
| 6 | Kiểm tra exporter queue/storage | Queue backlog, disk usage, file_storage errors |
| 7 | Khôi phục backend/network | Theo dõi retry và tốc độ drain |
| 8 | Đối chiếu dữ liệu | Record count, trace identity, metric timestamps, log marker |
| 9 | Điều chỉnh capacity | Queue, disk, backend ingest rate và số Collector |
| 10 | Lưu bằng chứng và cập nhật cảnh báo | Thời gian gián đoạn, dữ liệu mất/trùng và nguyên nhân gốc |

Không xóa thư mục file_storage để “reset” queue khi chưa xác định dữ liệu còn trong đó. Thao tác này có thể xóa backlog chưa được gửi. Trước khi can thiệp, xác nhận tình trạng backend, sao lưu theo quy trình vận hành và phối hợp với người sở hữu dữ liệu.

## Checklist thiết kế và nghiệm thu

- Xác định các ranh giới nơi telemetry có thể bị mất: SDK, network, Collector processor, exporter queue và backend.
- Đặt timeout/retry phù hợp cho SDK exporter và Collector exporter.
- Hiểu giới hạn queue của BatchSpanProcessor và BatchLogRecordProcessor.
- Theo dõi metric reader interval, temporality và hành vi export metrics.
- Dùng persistent sending queue khi yêu cầu phục hồi Collector restart.
- Mount file_storage lên volume có vòng đời đủ dài; không dựa vào container filesystem tạm.
- Tính dung lượng queue theo lưu lượng, kích thước payload và thời gian outage mục tiêu.
- Đặt giới hạn retry có chủ đích và cảnh báo khi queue đầy hoặc retry hết hạn.
- Bảo đảm shutdown grace đủ cho flush; không xem graceful HTTP shutdown là telemetry flush.
- Kiểm tra riêng traces, metrics và logs; lưu ý delta metrics và sampling.
- Chấp nhận khả năng duplicate khi retry sau response bị mất; kiểm tra identity/dedup ở backend.
- Thử mất mạng, backend 429/503, auth lỗi, graceful restart, crash và disk pressure trong staging.
- Đối chiếu số record gửi/nhận/từ chối và xác nhận backlog đã drain.

Phục hồi đáng tin cậy cần nhiều lớp phối hợp. SDK queue giúp hấp thụ gián đoạn ngắn nhưng nằm trong bộ nhớ; retry giúp gửi lại khi lỗi tạm thời; persistent sending queue giúp Collector giữ request đã enqueue qua restart nếu storage thực sự bền vững. Các lớp này không bảo vệ dữ liệu ở mọi ranh giới và không bảo đảm exactly-once. Chỉ khi kiểm tra riêng đường JVM → Collector, Collector → backend, graceful shutdown, storage và kết quả ingest của từng signal, nhóm vận hành mới biết hệ thống phục hồi đến đâu và còn mất hoặc gửi lặp dữ liệu ở đâu.
