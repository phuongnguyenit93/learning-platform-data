# Tương tác giữa gom lô, hàng đợi, thử lại và thời gian dừng

Đường xuất telemetry của OpenTelemetry có nhiều lớp đệm và nhiều thời điểm gửi dữ liệu. Java Agent hoặc OpenTelemetry SDK có thể gom span trong tiến trình ứng dụng; Collector tiếp tục gom dữ liệu bằng `batch` processor; exporter lại có sending queue và cơ chế retry riêng. Khi Collector hoặc backend chậm, các lớp này phối hợp để hấp thụ gián đoạn ngắn. Khi ứng dụng hoặc Collector dừng, mỗi lớp phải flush hoặc lưu phần dữ liệu còn chờ theo cách riêng.

Hiểu đúng mối quan hệ giữa batch, queue, retry và shutdown giúp tránh hai kỳ vọng sai: tăng queue không làm backend xử lý nhanh hơn, và bật retry không bảo đảm mọi telemetry luôn được giao đúng một lần. Với ứng dụng Java/Spring Boot, cần thiết kế cả phía SDK lẫn Collector, đo giới hạn bộ nhớ/đĩa và dành đủ thời gian dừng có kiểm soát.

## 1. Nhìn toàn bộ đường xuất

Một trace có thể đi qua nhiều lớp trước khi backend truy vấn được:

```mermaid
flowchart LR
    A[Spring Boot instrumentation] --> B[SDK BatchSpanProcessor]
    B --> C[OTLP exporter của ứng dụng]
    C --> D[Collector OTLP receiver]
    D --> E[Collector batch processor]
    E --> F[Exporter sending queue]
    F --> G[Retry / backoff]
    G --> H[Telemetry backend]
```

Mỗi lớp giải quyết một vấn đề khác nhau:

| Lớp | Vai trò | Dữ liệu thường được giữ ở đâu |
|---|---|---|
| SDK batch processor | Gom span/log trước khi exporter của ứng dụng gửi | Bộ nhớ của JVM |
| SDK metric reader | Thu thập metric theo chu kỳ rồi gửi | Aggregation state của SDK và bộ nhớ tiến trình |
| Collector `batch` processor | Gom telemetry đã nhận trước exporter | Bộ nhớ Collector |
| Exporter sending queue | Giữ request/batch đang chờ exporter gửi | Bộ nhớ hoặc storage extension tùy cấu hình |
| Retry | Gửi lại khi gặp lỗi tạm thời theo chính sách | Request đang được xử lý/queue; thời gian retry có giới hạn theo cấu hình |
| Shutdown/flush | Đẩy phần dữ liệu còn chờ trước khi tiến trình kết thúc | Phụ thuộc lifecycle và thời gian grace được cấp |

Không phải mọi tín hiệu đều dùng cùng cơ chế trong SDK: traces thường dùng `BatchSpanProcessor`, logs có thể dùng `BatchLogRecordProcessor`, còn metrics thường được thu thập qua `PeriodicMetricReader`. Ở Collector, cùng một exporter helper có thể cung cấp sending queue/retry cho nhiều signal, nhưng phải kiểm tra exporter component và phiên bản đang dùng.

## 2. Phân biệt batch processor và exporter sending queue

`batch` processor và sending queue không thay thế nhau.

- `batch` processor gom span, metric data point hoặc log record thành batch theo ngưỡng và timeout.
- Exporter sending queue giữ các lần gọi export đang chờ được xử lý bởi exporter consumers.
- Retry xử lý lỗi gửi tạm thời sau khi exporter thực hiện một lần gửi.

```mermaid
flowchart TD
    A[Receiver nhận telemetry] --> B[Batch processor]
    B --> C[Batch hoàn tất]
    C --> D[Exporter sending queue]
    D --> E[Exporter consumer]
    E --> F{Backend phản hồi?}
    F -->|Thành công| G[Hoàn tất request]
    F -->|Lỗi tạm thời| H[Retry theo backoff]
    H --> E
```

Batch processor tối ưu cách đóng gói dữ liệu. Sending queue điều phối các request chờ gửi và tách tốc độ nhận khỏi tốc độ export trong một khoảng thời gian. Retry giúp xử lý một số lỗi tạm thời. Không thành phần nào làm backend có năng lực xử lý lớn hơn.

Nếu `batch` tạo payload quá lớn, queue sẽ chứa các request lớn hơn và exporter có thể gặp giới hạn message size. Nếu batch quá nhỏ, queue có thể chứa nhiều request hơn, tăng overhead. Vì vậy cần tune batch size cùng queue capacity, exporter concurrency, timeout và giới hạn backend.

## 3. Hai tầng batch trong ứng dụng Java/Spring Boot và Collector

Ứng dụng Java có thể gom span trước khi gửi OTLP. Collector lại có thể gom dữ liệu sau khi nhận. Hai tầng batching cộng dồn độ trễ và sử dụng bộ nhớ ở hai tiến trình khác nhau.

Ví dụ phía Java Agent/SDK có thể cấu hình batch span processor bằng các thuộc tính như:

```bash
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_MAX_QUEUE_SIZE=2048
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_EXPORT_TIMEOUT=30000
```

Các giá trị trên là ví dụ theo đơn vị millisecond cho timeout/delay của Java SDK autoconfiguration; xác minh tên property và support theo phiên bản agent/SDK đang triển khai. Khi SDK queue đầy, span mới có thể bị drop theo cơ chế processor thay vì chặn vô hạn luồng request.

Collector có thể tiếp tục gom dữ liệu:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    send_batch_size: 512
    send_batch_max_size: 1024
    timeout: 1s
```

Ở đây `send_batch_size` là ngưỡng kích hoạt gửi, còn `send_batch_max_size` giới hạn số phần tử tối đa của một batch; các giá trị này không phải giới hạn byte. Một span có nhiều attributes/events/links hoặc một log body lớn vẫn có thể làm payload lớn.

Khi chẩn đoán telemetry chậm, đo thời gian ở từng tầng. Giảm `batch.timeout` của Collector không giải quyết được dữ liệu còn nằm trong SDK queue của ứng dụng; tăng `OTEL_BSP_SCHEDULE_DELAY` lại có thể làm trace xuất muộn hơn trước khi Collector nhận được.

## 4. Exporter sending queue trong Collector

Nhiều exporter của Collector dùng exporter helper với cấu hình `sending_queue` và `retry_on_failure`. Sending queue cho phép receiver/pipeline đưa request vào hàng đợi trong khi exporter consumers gửi dữ liệu tới backend.

Ví dụ cấu hình OTLP exporter:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true
    sending_queue:
      enabled: true
      num_consumers: 10
      queue_size: 5000
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s
```

Ví dụ minh họa exporter helper config. Cấu trúc chính xác, default và đơn vị `queue_size` phụ thuộc Collector version và exporter component. Ở nhiều phiên bản, queue size mặc định được tính theo số request/batch; các phiên bản mới có thể hỗ trợ chọn sizer như requests, items hoặc bytes. Kiểm tra schema của binary đang chạy trước khi áp dụng.

`num_consumers` xác định số worker gửi đồng thời. Tăng consumers có thể tăng throughput nếu backend và network đủ sức, nhưng cũng tăng số request đồng thời và tải backend. Không đặt giá trị cao chỉ để làm queue giảm nhanh nếu backend đã là bottleneck.

## 5. Queue capacity là bộ đệm thời gian, không phải năng lực xử lý

Queue giúp hấp thụ chênh lệch tạm thời giữa tốc độ nhận và tốc độ gửi. Nếu Collector nhận 1.000 batch mỗi giây nhưng exporter chỉ gửi được 700 batch mỗi giây, queue tăng khoảng 300 batch mỗi giây trong giai đoạn đó.

Ước lượng đơn giản thời gian lấp đầy queue:

\[
T_{fill} \approx \frac{Q}{R_{in}-R_{out}}
\]

Trong đó:

- `Q` là số slot queue còn trống.
- `R_in` là tốc độ request/batch được đưa vào queue.
- `R_out` là tốc độ request/batch được xử lý thành công.
- Công thức chỉ có ý nghĩa khi `R_in > R_out` và các tốc độ dùng cùng đơn vị.

Ví dụ queue còn 6.000 slot, tốc độ vào 1.000 batch/giây và tốc độ ra 700 batch/giây thì queue có thể đầy sau khoảng 20 giây nếu chênh lệch giữ nguyên. Tăng queue lên 60.000 slot kéo dài thời gian hấp thụ lên khoảng 200 giây, nhưng không giải quyết được việc backend thiếu 300 batch/giây năng lực xử lý.

Queue lớn hơn cũng cần nhiều bộ nhớ hoặc dung lượng đĩa hơn và có thể làm telemetry nằm chờ lâu hơn. Hãy sizing theo thời gian outage cần hấp thụ, tốc độ dữ liệu, kích thước batch và ngân sách tài nguyên.

## 6. Backpressure khi queue đầy

Khi queue đầy, hành vi phụ thuộc cấu hình exporter helper và phiên bản Collector. Một số cấu hình có thể block lời gọi enqueue để tạo backpressure; cấu hình khác có thể từ chối/dropped request. Cần kiểm tra option `block_on_overflow` nếu component/version hỗ trợ và hiểu tác động tới receiver pipeline.

Hai hướng đều có đánh đổi:

- **Block khi overflow:** tạo áp lực ngược lên các tầng trước và có thể làm receiver xử lý chậm. Điều này có thể giảm tốc độ nhận nhưng làm tăng latency hoặc gây timeout upstream.
- **Không block khi overflow:** pipeline tiếp tục nhận nhanh hơn nhưng request mới có thể bị drop khi queue đã đầy.

Không có lựa chọn nào tự động bảo đảm dữ liệu không mất. Với traces/metrics/logs, cần quyết định mức ưu tiên và hành vi khi hệ thống quá tải. Nếu chọn block, kiểm tra xem receiver có thể truyền backpressure tới client hay chỉ giữ thêm dữ liệu trong bộ nhớ ở tầng trước.

Đặt `memory_limiter` sớm trong pipeline để bảo vệ Collector. Tuy nhiên, memory limiter có thể từ chối telemetry khi vượt ngưỡng; nó là cơ chế bảo vệ tiến trình, không phải storage bền vững.

## 7. Retry và exponential backoff

Retry phù hợp với lỗi tạm thời như backend quá tải, connection reset hoặc service tạm unavailable. Exporter helper có thể thử lại với khoảng chờ tăng dần, thường có giới hạn trên và thời gian retry tối đa.

```yaml
retry_on_failure:
  enabled: true
  initial_interval: 5s
  max_interval: 30s
  max_elapsed_time: 300s
```

Các tham số:

- `initial_interval`: thời gian chờ ban đầu trước lần retry.
- `max_interval`: giới hạn khoảng chờ giữa các lần retry.
- `max_elapsed_time`: tổng thời gian retry tối đa cho request theo semantics của exporter helper; khi hết thời gian, request có thể bị loại bỏ.

Đây là cấu hình ví dụ; retry behavior còn phụ thuộc status code, lỗi transport, exporter và phiên bản. Không giả định mọi lỗi đều được retry. Lỗi cấu hình như endpoint sai, TLS certificate không hợp lệ hoặc credentials bị từ chối thường cần sửa nguyên nhân thay vì chỉ tăng retry duration.

## 8. Retry có thể tạo duplicate

Giả sử Collector gửi một batch tới backend. Backend đã nhận và ghi dữ liệu, nhưng kết nối bị đứt trước khi Collector nhận được phản hồi thành công. Collector không thể biết chắc backend đã commit hay chưa. Nếu retry cùng batch, backend có thể nhận lại dữ liệu.

Vì vậy, retry không tạo bảo đảm exactly-once. Tùy giao thức, backend và cách ingest, có thể có semantics gần at-least-once trong thời gian retry, nhưng vẫn có khả năng mất dữ liệu khi hết retry hoặc queue hỏng, và có thể có duplicate khi phản hồi bị mất.

Hãy kiểm tra khả năng idempotency/deduplication của backend nếu duplicate gây vấn đề. Với traces, trace/span IDs giúp nhận diện bản ghi cùng định danh nhưng backend không nhất thiết loại trùng theo cách ứng dụng mong đợi. Với metrics, retry/aggregation semantics và temporality cần được giữ nguyên; không tự cộng lại cùng delta payload. Với logs, event identity hoặc timestamp/body có thể hỗ trợ điều tra nhưng không phải khóa deduplication phổ quát.

## 9. Persistent queue và file storage extension

Sending queue trong bộ nhớ có thể mất dữ liệu khi Collector process bị kill hoặc node mất. Với exporter hỗ trợ persistent queue, có thể dùng storage extension như `file_storage` để lưu queue xuống đĩa.

Ví dụ:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/queue

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true
    sending_queue:
      enabled: true
      storage: file_storage
      queue_size: 10000
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Ví dụ yêu cầu `file_storage` extension được khai báo và bật trong `service.extensions`, đồng thời exporter phải hỗ trợ sending queue dùng storage. Đường dẫn phải nằm trên volume có quyền ghi và có đủ dung lượng. Trong Kubernetes, dùng PersistentVolumeClaim nếu cần giữ queue qua việc thay Pod; `emptyDir` thường không giữ dữ liệu khi Pod bị thay thế trên node khác hoặc bị xóa.

Persistent queue giảm nguy cơ mất dữ liệu khi Collector restart hoặc backend ngừng tạm thời, nhưng không phải bảo đảm tuyệt đối. Dữ liệu vẫn có thể mất nếu disk đầy/hỏng, volume bị xóa, queue vượt capacity, retry hết hạn hoặc cấu hình không flush/sync như mong đợi. Kiểm tra durability semantics của storage extension và exporter version.

## 10. Queue persistence trong Kubernetes

Nếu Collector chạy dạng Deployment, pod replacement thường tạo Pod mới. Để persistent queue tồn tại qua replacement, volume cần có lifecycle phù hợp và được gắn lại cho đúng Collector replica. Một PVC dùng chung giữa nhiều replica không mặc nhiên an toàn; file storage thường cần storage directory riêng cho mỗi instance, trừ khi component/documentation nêu rõ hỗ trợ chia sẻ.

Các lựa chọn thường gặp:

| Storage | Khi Pod bị thay thế | Đặc điểm |
|---|---|---|
| Memory queue | Mất khi process/Pod mất | Đơn giản, không có durability qua restart |
| `emptyDir` | Có thể sống qua container restart trong cùng Pod; mất khi Pod bị xóa | Hữu ích cho một số restart ngắn, không phải persistent qua reschedule |
| PVC riêng cho từng replica | Có thể giữ dữ liệu qua Pod replacement nếu volume được reattach và còn nguyên | Cần quản lý capacity, access mode và identity |
| Shared filesystem | Phụ thuộc filesystem và hỗ trợ của storage extension | Không giả định nhiều Collector có thể dùng chung một thư mục queue |

Thiết kế StatefulSet/volume claim hoặc cách gắn volume theo replica tùy topology. Đặt disk request/limit, theo dõi dung lượng và kiểm tra quyền filesystem. Khi rollout, bảo đảm Pod mới không mount nhầm queue directory đang được Pod cũ sử dụng đồng thời.

## 11. Retry window và dung lượng queue phải được thiết kế cùng nhau

Queue capacity và `max_elapsed_time` cùng ảnh hưởng khả năng chịu outage. Nếu retry window dài nhưng queue nhỏ, queue có thể đầy trước khi retry kết thúc. Nếu queue lớn nhưng retry window ngắn, request có thể hết hạn và bị drop dù còn chỗ lưu.

Khi sizing, ước lượng:

1. Tốc độ request/batch vào exporter.
2. Kích thước trung bình và p95 của mỗi batch.
3. Outage duration cần hấp thụ.
4. Tốc độ drain khi backend phục hồi.
5. Số consumers và năng lực backend.
6. Dung lượng memory/disk dành riêng cho queue.
7. Retry duration và timeout của exporter.

Nếu nhận 400 batch/giây và cần hấp thụ outage 120 giây, số slot tối thiểu theo ước lượng đơn giản là 48.000 batch, chưa tính burst và khoảng trống an toàn. Nếu mỗi batch trung bình 256 KiB, dung lượng dữ liệu logic xấp xỉ 12 GiB trước overhead của storage/index/metadata. Không dùng con số này như cấu hình trực tiếp; đo payload thật và kiểm tra đơn vị queue size của version đang dùng.

Sau khi backend phục hồi, queue cần thời gian drain. Nếu backend chỉ xử lý đúng bằng tốc độ dữ liệu mới đến, queue sẽ không giảm. Muốn xóa backlog, năng lực export phải lớn hơn tốc độ ingest trong một khoảng thời gian.

## 12. Shutdown của ứng dụng Java/Spring Boot

Khi Spring Boot dừng, SDK cần cơ hội flush span/log batch và metric reader/provider. Với SDK do ứng dụng sở hữu, gọi `forceFlush()` rồi `shutdown()` trong lifecycle hook hoặc bean destruction có kiểm soát. Không đóng provider từ từng service; cần một thành phần duy nhất sở hữu lifecycle.

Ví dụ khái niệm:

```java
@PreDestroy
public void stopTelemetry() {
    tracerProvider.forceFlush().join(10, TimeUnit.SECONDS);
    meterProvider.forceFlush().join(10, TimeUnit.SECONDS);
    loggerProvider.forceFlush().join(10, TimeUnit.SECONDS);

    tracerProvider.shutdown().join(10, TimeUnit.SECONDS);
    meterProvider.shutdown().join(10, TimeUnit.SECONDS);
    loggerProvider.shutdown().join(10, TimeUnit.SECONDS);
}
```

Đây là ví dụ cho ứng dụng tự sở hữu các provider. Nếu Java Agent hoặc Spring Boot starter quản lý SDK, để cơ chế đó thực hiện shutdown hook theo thiết kế của nó; không tự đóng provider mà ứng dụng không sở hữu. Trong code thực tế, xử lý kết quả/timeout của `CompletableResultCode` và tránh chặn shutdown vô hạn.

Với Java Agent, kiểm tra phiên bản agent và cơ chế shutdown hook được hỗ trợ. Nếu JVM bị kill bằng `SIGKILL`, crash hoặc hết thời gian grace trước khi hook hoàn tất, dữ liệu trong SDK memory queue có thể mất.

## 13. Shutdown của Collector

Collector cũng cần thời gian dừng để hoàn tất request đang xử lý, flush batch và đóng exporter/storage. Khi nhận `SIGTERM`, hành vi shutdown phụ thuộc Collector version, component và cấu hình queue. Queue persistent có thể giữ request chờ qua restart; queue memory không có bảo đảm đó.

Trong Kubernetes, `terminationGracePeriodSeconds` xác định khoảng thời gian Pod được phép kết thúc sau khi bắt đầu termination trước khi kubelet buộc dừng container. Giá trị phải đủ cho:

- Load balancer/service ngừng gửi traffic mới tới Pod đang terminate.
- Receiver dừng nhận hoặc drain request đang hoạt động theo cơ chế hỗ trợ.
- Processor/exporter hoàn tất các batch đang xử lý.
- Exporter queue flush phần có thể gửi trong thời gian cho phép.
- File storage hoàn tất thao tác cần thiết.

Ví dụ cấu hình Pod:

```yaml
spec:
  terminationGracePeriodSeconds: 120
  containers:
    - name: collector
      image: otel/opentelemetry-collector-contrib:<pinned-version>
```

`<pinned-version>` là placeholder; pin image tag/digest tương thích với config và Operator. Giá trị 120 giây chỉ minh họa. Chọn grace period dựa trên thời gian drain đo được, exporter timeout, retry/queue behavior và yêu cầu rollout của cluster.

Không giả định tăng `terminationGracePeriodSeconds` tự động flush toàn bộ queue. Nó chỉ cấp thêm thời gian cho tiến trình dừng; Collector vẫn cần có cơ chế shutdown phù hợp và backend phải có khả năng nhận dữ liệu.

## 14. Phối hợp rollout và autoscaling

Khi rollout Collector Deployment, Kubernetes thay thế Pod theo chiến lược rollout. Nếu Pod bị terminate trước khi queue được drain hoặc storage được giữ đúng cách, dữ liệu có thể mất. Nếu scale down nhiều replica cùng lúc, nhiều queue có thể đồng thời cần drain.

Các nguyên tắc:

- Dùng readiness probe để chỉ nhận traffic khi Collector đã sẵn sàng.
- Xác định cách ngừng route traffic tới Pod trước khi dừng tiến trình.
- Cấp `terminationGracePeriodSeconds` phù hợp với drain time.
- Dùng persistent storage nếu cần giữ queue qua Pod replacement.
- Không gắn một queue directory dùng chung cho nhiều replica nếu storage component không hỗ trợ.
- Rollout từng bước và theo dõi backlog trước/sau mỗi Pod replacement.
- Tránh scale down mạnh khi backend đang chậm và queue còn lớn.
- Kiểm tra PDB và rollout strategy để cân bằng availability với drain.

Autoscaling chỉ dựa trên CPU có thể phản ứng muộn khi bottleneck là backend hoặc queue. Nên theo dõi queue occupancy, export latency, retry và dropped data để điều chỉnh capacity có cơ sở.

## 15. Delivery semantics và giới hạn bảo đảm

Không nên mô tả toàn bộ đường xuất OpenTelemetry là exactly-once. Các tầng có thể có semantics khác nhau:

| Cơ chế | Điều có thể hỗ trợ | Giới hạn |
|---|---|---|
| SDK batch queue | Gom span/log trước khi export | Thường là memory queue; có thể drop khi đầy hoặc process chết |
| Collector batch processor | Gom dữ liệu trước exporter | Buffer trong memory; không phải durable queue |
| Exporter sending queue | Hấp thụ chênh lệch tốc độ và giữ request chờ | Capacity hữu hạn; queue đầy có thể block/drop |
| Retry | Thử gửi lại khi gặp lỗi tạm thời | Retry có giới hạn; có thể tạo duplicate nếu backend đã nhận nhưng ACK bị mất |
| Persistent queue | Giữ queue qua một số restart/outage | Phụ thuộc storage, disk, sync, capacity và lifecycle |
| Graceful shutdown | Tăng cơ hội flush dữ liệu đang chờ | Không bảo đảm khi crash, SIGKILL, timeout hoặc backend không sẵn sàng |

Thiết kế thực tế thường hướng tới giảm mất dữ liệu trong các lỗi dự kiến và chấp nhận khả năng duplicate có kiểm soát. Nếu nghiệp vụ cần bảo đảm giao dịch bền vững, không dùng telemetry pipeline thay cho message broker hoặc event store của nghiệp vụ.

## 16. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Queue tăng liên tục | Backend xử lý chậm hơn tốc độ nhận | Đo `R_in/R_out`, tăng backend capacity hoặc giảm ingest không cần thiết |
| Queue đầy và dữ liệu drop | Capacity nhỏ, outage dài hoặc exporter chậm | Sizing queue, retry window và storage cùng nhau |
| Tăng queue nhưng latency vẫn cao | Backlog lớn hoặc backend không drain đủ nhanh | Đo queue age và throughput; tăng khả năng xử lý thực tế |
| Export request thất bại liên tục | Endpoint, TLS, auth hoặc backend lỗi kéo dài | Sửa nguyên nhân; không chỉ tăng retry |
| Duplicate telemetry sau retry | Backend đã nhận dữ liệu nhưng ACK bị mất | Kiểm tra idempotency/dedup và semantics backend |
| Dữ liệu mất khi Collector restart | Chỉ dùng memory queue hoặc volume không bền | Cấu hình persistent queue và volume lifecycle phù hợp |
| PVC đầy | Outage kéo dài, queue không drain hoặc capacity thiếu | Alert disk usage, đặt quota và có chính sách overflow |
| Ứng dụng dừng nhưng thiếu span cuối | SDK chưa flush hoặc JVM bị kill trước shutdown hook | Tăng shutdown grace và kiểm tra SDK lifecycle |
| Collector Pod bị SIGKILL | Drain vượt termination grace period | Đo drain time và cấu hình grace phù hợp |
| Rollout làm mất backlog | Pod cũ bị thay trước khi queue được giữ/drain | Persistent volume, rollout tuần tự và readiness/drain |
| Queue còn backlog lâu sau phục hồi | Backend chỉ xử lý ngang tốc độ ingest | Cấp throughput dư để drain backlog |

## 17. Kiểm thử độ tin cậy bằng fault injection

Chỉ quan sát khi mọi hệ thống khỏe không đủ để đánh giá reliability. Cần kiểm thử các lỗi có thể xảy ra trong môi trường staging:

1. Tạo trace, metric và log với marker/ID thử nghiệm có thể truy vấn.
2. Tạm dừng backend trong thời gian ngắn; xác nhận queue tăng và retry hoạt động.
3. Khôi phục backend; xác nhận queue drain và dữ liệu tới backend.
4. Kéo dài outage tới gần `max_elapsed_time`; xác nhận hành vi hết retry và alert.
5. Làm queue đầy có kiểm soát; xác nhận block/drop behavior và tác động tới receiver.
6. Restart Collector khi queue còn dữ liệu; so sánh memory queue với persistent queue.
7. Restart Pod có PVC; xác nhận volume gắn lại đúng replica và queue được đọc lại.
8. Gửi `SIGTERM` cho ứng dụng Java; xác nhận SDK flush/shutdown hoàn tất trong grace period.
9. Terminate Collector Pod trong lúc export; xác nhận drain và storage behavior.
10. Mô phỏng backend nhận request nhưng phản hồi bị mất nếu môi trường test hỗ trợ; kiểm tra duplicate.
11. Đo queue occupancy, queue age, export latency, retry, drop, memory và disk.

Sau mỗi test, so sánh số telemetry tạo ở ứng dụng với số nhận ở Collector và số query được ở backend. Tách rõ dữ liệu chưa export, dữ liệu bị drop, dữ liệu bị lọc/sampling và dữ liệu đã nhận nhưng chưa ingest/index.

## 18. Theo dõi reliability của đường xuất

Theo dõi tối thiểu các nhóm chỉ số sau:

- Receiver accepted/refused và tốc độ telemetry vào.
- Exporter queue size/capacity và tuổi của phần tử chờ nếu có.
- Export success/failure, request latency, retry và timeout theo exporter.
- Số phần tử bị dropped bởi SDK, processor, queue hoặc exporter.
- Memory/RSS, CPU và disk usage của Collector.
- Persistent queue storage usage, read/write errors và volume health.
- Thời gian drain khi backend phục hồi hoặc khi Pod terminate.
- Shutdown/flush timeout và số lần rollout kết thúc không graceful.

Tên internal metrics và cách biểu diễn thay đổi theo Collector version/distribution. Kiểm tra telemetry nội bộ của binary đang chạy và exporter component thực tế; không sao chép tên metric từ một release khác mà chưa xác minh.

Tạo alert cho queue gần đầy, retry kéo dài, disk sắp đầy, export failure tăng và dropped telemetry. Một backend dashboard trống không đủ để xác định lỗi ở SDK, Collector receiver, exporter queue hay backend ingest.

## 19. Quy trình thiết kế và vận hành

Một quy trình triển khai reliability có thể đi theo các bước:

1. **Đo tải:** xác định telemetry items/giây, batch size, payload bytes và burst.
2. **Cấu hình SDK:** chọn batch queue/reader interval phù hợp, theo dõi drop ở phía ứng dụng.
3. **Cấu hình Collector batch:** cân bằng `send_batch_size`, `send_batch_max_size` và timeout.
4. **Cấu hình sending queue:** chọn capacity, consumers và overflow behavior theo exporter/version.
5. **Cấu hình retry:** đặt backoff và `max_elapsed_time` theo outage objective.
6. **Cấu hình persistence:** chọn storage extension và volume nếu cần giữ queue qua restart.
7. **Sizing tài nguyên:** tính memory/disk theo throughput, batch bytes và outage duration.
8. **Thiết kế shutdown:** xác định ai sở hữu SDK lifecycle, flush timeout và Collector termination grace.
9. **Kiểm thử fault:** backend outage, queue full, restart, Pod replacement và ACK loss.
10. **Giám sát:** alert queue, retry, export failures, drop, disk, memory và drain time.
11. **Canary rollout:** triển khai theo nhóm nhỏ, so sánh loss/duplicate và rollback khi cần.

## 20. Checklist production

- [ ] Đã phân biệt SDK batch queue, Collector batch processor và exporter sending queue.
- [ ] Batch size/timeout được tune theo latency, throughput và payload.
- [ ] Queue capacity được sizing theo outage duration và tốc độ chênh lệch.
- [ ] Queue size unit và config schema được xác minh theo Collector version.
- [ ] `num_consumers` phù hợp với backend capacity.
- [ ] Retry có backoff, giới hạn thời gian và alert khi hết retry.
- [ ] Đã hiểu block/drop behavior khi queue overflow.
- [ ] Persistent queue dùng storage extension và volume có lifecycle phù hợp.
- [ ] Disk capacity, permission, monitoring và failure behavior đã được kiểm tra.
- [ ] Ứng dụng flush/shutdown SDK theo đúng lifecycle owner.
- [ ] Collector có termination grace đủ cho drain đã đo.
- [ ] Rollout/autoscaling không loại Pod còn backlog mà chưa xử lý storage.
- [ ] Đã đánh giá khả năng duplicate và không tuyên bố exactly-once.
- [ ] Đã fault-test backend outage, queue full, restart và shutdown.
- [ ] Có dashboard/alert cho queue, retry, export failure, drop, memory và disk.

## 21. Nguyên tắc thiết kế

Batch processor gom dữ liệu để giảm overhead; exporter sending queue hấp thụ chênh lệch tạm thời giữa tốc độ nhận và tốc độ gửi; retry xử lý lỗi tạm thời theo backoff và giới hạn thời gian; persistent storage giúp giữ queue qua một số restart; graceful shutdown cấp thời gian để flush phần dữ liệu còn chờ. Đây là các cơ chế bổ trợ nhau, không phải các tên gọi khác nhau của cùng một hàng đợi.

Hãy sizing batch, queue, consumers, retry window và storage theo throughput, payload size, outage duration và năng lực backend. Phối hợp SDK shutdown của Java/Spring Boot với Collector termination grace, kiểm tra volume lifecycle trong Kubernetes và theo dõi từng điểm có thể drop dữ liệu. Retry có thể tạo duplicate, queue có capacity hữu hạn và persistent storage không bảo đảm exactly-once; reliability cần được xác minh bằng fault testing và số liệu vận hành thực tế.
