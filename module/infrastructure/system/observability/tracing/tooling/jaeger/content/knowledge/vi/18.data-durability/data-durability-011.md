# Dừng tiến trình, thoát có kiểm soát và dữ liệu còn nằm trong bộ đệm

Jaeger v2 và các thành phần OpenTelemetry thường xử lý trace theo luồng liên tục: ứng dụng tạo span, SDK gom batch, Collector nhận OTLP, processor có thể tiếp tục đệm dữ liệu, exporter gửi tới storage hoặc Kafka. Khi một tiến trình dừng, dữ liệu có thể đang nằm ở nhiều vị trí khác nhau. Nếu tiến trình bị kill đột ngột, các buffer trong RAM có thể mất trước khi được ghi xuống tầng bền vững. Nếu shutdown có kiểm soát, thành phần có cơ hội ngừng nhận việc mới, hoàn tất hoặc flush dữ liệu đang chờ và đóng kết nối.

Thoát có kiểm soát (graceful shutdown) không đồng nghĩa mọi span chắc chắn đã được lưu. Mức bảo đảm phụ thuộc vào thứ tự shutdown, timeout, queue, persistent storage, phản hồi của exporter và cách tầng kế tiếp xác nhận dữ liệu. Cần thiết kế và kiểm thử toàn tuyến để biết dữ liệu nào được flush, dữ liệu nào còn trong buffer và dữ liệu nào có thể mất.

## 1. Dữ liệu trace có thể nằm ở đâu?

Trước khi phân tích shutdown, hãy lập bản đồ các buffer trong đường đi:

~~~text
Ứng dụng
  |
  +-- SDK BatchSpanProcessor (RAM)
  |
  v
OTLP exporter / request đang gửi
  |
  v
Jaeger v2 / OpenTelemetry Collector
  |
  +-- receiver và processor đang xử lý
  +-- batch processor buffer (RAM)
  +-- exporter sending queue (RAM hoặc persistent queue)
  |
  +----------------------+----------------------+
  |                                             |
  v                                             v
Kafka producer/broker                    Storage backend
  |                                             |
  v                                             v
Consumer lag / offset                    Trace đã được ghi
~~~

Các vị trí này có semantics khác nhau:

| Vị trí dữ liệu | Dạng lưu | Điều gì xảy ra khi tiến trình dừng? |
|---|---|---|
| SDK batch buffer | Thường là RAM | Có thể mất nếu không ForceFlush/Shutdown thành công |
| OTLP request đang bay | Bộ nhớ client, network và server | Có thể timeout hoặc kết quả không rõ nếu kết nối bị ngắt |
| Collector batch processor | RAM | Có thể flush khi shutdown nếu component hỗ trợ và còn đủ thời gian |
| Exporter in-memory queue | RAM | Mất khi process/node dừng đột ngột |
| Persistent exporter queue | Đĩa/volume theo implementation | Có thể sống qua restart nếu volume và queue format còn nguyên |
| Kafka record đã được broker xác nhận | Broker storage | Có thể được consumer đọc lại trong retention |
| Consumer đang xử lý record | RAM của consumer | Có thể được phát lại tùy thời điểm commit offset |
| Storage backend đã xác nhận ghi | Backend storage | Được giữ theo durability và retention của backend |

Không được đánh đồng “đã gửi”, “đã nhận”, “đã enqueue”, “đã được broker xác nhận”, “đã ghi storage” và “đã truy vấn được”. Mỗi mốc là một mức tiến triển khác nhau.

## 2. Shutdown có kiểm soát khác gì process termination đột ngột?

Graceful shutdown là quá trình tiến trình nhận tín hiệu dừng và thực hiện các bước kết thúc theo thứ tự. Một tiến trình có thể ngừng nhận request mới, cho request đang chạy hoàn tất, flush batch, drain queue trong giới hạn timeout, đóng exporter và kết thúc.

Shutdown đột ngột xảy ra khi tiến trình không có cơ hội hoàn tất các bước đó, ví dụ:

- Bị SIGKILL.
- Bị OOM killer chấm dứt.
- Máy hoặc node mất điện.
- Container runtime hoặc host bị crash.
- Pod bị force delete hoặc node bị mất.
- Process bị terminate trước khi lifecycle handler chạy xong.

SIGTERM thường là tín hiệu yêu cầu kết thúc có kiểm soát trên Linux, nhưng việc nhận SIGTERM không tự bảo đảm ứng dụng đã flush dữ liệu. Chương trình phải có shutdown handler, thời gian thực thi đủ dài và các component phải hỗ trợ flush/shutdown đúng cách. SIGKILL không thể bị bắt để chạy cleanup handler.

| Tình huống | Có cơ hội flush? | Rủi ro chính |
|---|---|---|
| Graceful shutdown hoàn tất | Có, theo khả năng component | Timeout hoặc exporter vẫn còn lỗi |
| Graceful shutdown hết deadline | Chỉ một phần | Buffer/queue chưa drain hết |
| SIGTERM nhưng không có handler phù hợp | Không bảo đảm | Process thoát khi dữ liệu còn trong RAM |
| SIGKILL hoặc OOM kill | Không | Mất buffer trong bộ nhớ |
| Node/power failure | Không | Mất RAM và có thể cả dữ liệu local chưa bền vững |
| Restart sau khi queue persistent đã flush | Có thể phục hồi queue | Phụ thuộc volume, fsync và queue compatibility |

## 3. Thứ tự shutdown trong một pipeline tracing

Thứ tự dừng cần bảo toàn khả năng đẩy dữ liệu từ upstream xuống downstream. Một trình tự tổng quát:

1. Ngừng nhận traffic mới hoặc loại instance khỏi load balancer/readiness.
2. Chờ các request đang chạy hoàn tất trong một khoảng drain được giới hạn.
3. Ứng dụng gọi ForceFlush hoặc Shutdown cho tracing SDK theo API của ngôn ngữ.
4. Collector ngừng nhận telemetry mới.
5. Collector flush processor/batch và drain exporter queue theo khả năng component.
6. Exporter hoàn tất các request đang gửi hoặc lưu lại phần còn chờ trong persistent queue nếu được hỗ trợ.
7. Đóng connection và kết thúc process.

Trong hệ thống nhiều tầng, cần dừng theo hướng upstream trước, downstream sau. Nếu dừng storage hoặc Kafka trước khi Collector drain queue, Collector không thể export dữ liệu đang chờ. Nếu dừng Collector trước khi ứng dụng flush SDK, các batch còn ở ứng dụng không còn đích nhận.

Trình tự chính xác phụ thuộc cách triển khai. Có thể cần giữ Kafka và storage hoạt động trong suốt thời gian drain, đồng thời giữ OTLP receiver mở cho các ứng dụng đang shutdown. Không dùng một thứ tự chung cho mọi kiến trúc mà không xác định thành phần nào còn phát dữ liệu.

## 4. Flush ở OpenTelemetry SDK

Nhiều SDK dùng BatchSpanProcessor để gom span và export theo batch hoặc theo chu kỳ. Nếu ứng dụng kết thúc trước khi batch được export, span còn trong buffer có thể mất. API ForceFlush yêu cầu processor/exporter đẩy dữ liệu đã nhận tới tầng tiếp theo; Shutdown thường thực hiện cleanup và có thể bao gồm flush theo semantics của SDK.

Ứng dụng nên:

- Gọi shutdown API đúng của SDK khi ứng dụng dừng.
- Đặt timeout phù hợp với số span đang chờ và latency của Collector.
- Đảm bảo shutdown được gọi trước khi đóng network client hoặc event loop mà exporter cần.
- Không kết thúc process ngay sau khi khởi động flush bất đồng bộ.
- Ghi log kết quả flush/shutdown và timeout.

Ví dụ Java với OpenTelemetry SDK:

~~~java
import io.opentelemetry.sdk.OpenTelemetrySdk;
import java.time.Duration;

public final class TelemetryLifecycle {
  private final OpenTelemetrySdk openTelemetry;

  public TelemetryLifecycle(OpenTelemetrySdk openTelemetry) {
    this.openTelemetry = openTelemetry;
  }

  public void stopTelemetry() {
    openTelemetry.getSdkTracerProvider()
        .forceFlush()
        .join(Duration.ofSeconds(10));
    openTelemetry.close();
  }
}
~~~

Đây là ví dụ minh họa API lifecycle; cách xử lý kết quả, timeout và việc đóng SDK cần theo phiên bản OpenTelemetry Java SDK đang dùng. Trong ứng dụng thực tế, đặt lời gọi trong lifecycle hook của framework và bảo đảm lỗi/timeout được ghi nhận. Nếu framework đã quản lý SDK shutdown, tránh gọi cleanup lặp lại theo cách gây race.

ForceFlush chỉ yêu cầu đẩy dữ liệu đã được SDK nhận tới exporter. Nó không chứng minh storage Jaeger đã ghi bền vững nếu exporter chỉ nhận vào queue hoặc Collector xác nhận trước khi ghi storage.

## 5. Shutdown của Jaeger v2 và OpenTelemetry Collector

Jaeger v2 dựa trên kiến trúc component/pipeline của OpenTelemetry Collector. Khi process nhận tín hiệu kết thúc, host có thể gọi shutdown cho các component theo lifecycle do distribution và component framework triển khai. Một số processor/exporter có khả năng flush hoặc drain; một số buffer chỉ tồn tại trong RAM.

Trước khi triển khai, xác minh:

- Jaeger v2 image/tag đang dùng xử lý SIGTERM như thế nào.
- Receiver ngừng nhận request ở thời điểm nào.
- Batch processor có flush phần còn lại khi shutdown không.
- Exporter có chờ request đang chạy hoặc drain queue không.
- Sending queue là in-memory hay persistent.
- Persistent storage extension có đóng an toàn và giữ dữ liệu qua restart không.
- Shutdown timeout tổng và timeout từng component.
- Log/metric nào cho biết shutdown hoàn tất hay còn dữ liệu chưa export.

Không suy ra behavior của Jaeger v2 chỉ từ cấu hình Collector khác phiên bản. Kiểm tra tài liệu và source/component version được đóng gói trong image đang triển khai. Nếu image là custom distribution, xác nhận component và lifecycle behavior của chính build đó.

### Batch processor

Batch processor giữ span trong bộ nhớ cho tới khi đạt batch size hoặc timeout. Khi shutdown, component có thể cố gắng gửi batch cuối. Nếu thời gian shutdown ngắn hơn thời gian exporter cần, hoặc downstream không khả dụng, batch có thể không được gửi thành công.

### Exporter queue

Exporter queue tách việc nhận request khỏi việc gửi. Khi queue ở RAM, process crash có thể làm mất toàn bộ phần chưa export. Khi queue persistent, dữ liệu có thể còn sau restart nếu queue được flush xuống volume và component có thể mở lại cùng queue state.

### Memory limiter

Memory limiter có thể từ chối dữ liệu khi vượt ngưỡng để bảo vệ process. Nếu shutdown diễn ra trong lúc memory pressure, một số span có thể đã bị từ chối trước khi bắt đầu drain. Flush không khôi phục được span đã bị từ chối hoặc drop.

## 6. Timeout shutdown và thời gian drain

Thời gian drain cần đủ dài để hoàn tất request đang chạy, flush batch và xử lý queue trong giới hạn thực tế. Nếu đặt timeout quá ngắn, process có thể bị orchestration system kill trước khi cleanup hoàn tất. Nếu đặt quá dài, rollout và failover có thể bị trì hoãn.

Có thể ước lượng thời gian drain ban đầu:

\[
\text{Drain time} \approx
\frac{\text{pending bytes}}{\text{effective export bytes/sec}}
+ \text{flush overhead}
+ \text{retry allowance}
\]

Đây chỉ là ước lượng. Throughput thực tế thay đổi theo backend latency, compression, batch size, network và concurrency. Dùng số đo trong điều kiện peak hoặc backend chậm để chọn timeout.

Các timeout cần phối hợp:

- Application shutdown timeout.
- SDK ForceFlush/Shutdown timeout.
- HTTP/gRPC exporter request timeout.
- Collector shutdown timeout.
- Exporter retry budget và queue drain behavior.
- Kubernetes terminationGracePeriodSeconds hoặc systemd stop timeout.
- Deadline của tầng quản lý rollout.

Timeout ở lớp ngoài phải đủ để lớp trong hoàn tất. Nếu Kubernetes chỉ cho 30 giây nhưng Collector có thể drain tối đa 60 giây, Collector sẽ bị kill trước khi hết thời gian nội bộ.

## 7. Kubernetes: SIGTERM và terminationGracePeriodSeconds

Khi Kubernetes kết thúc Pod, kubelet thường gửi SIGTERM tới process trong container và chờ terminationGracePeriodSeconds. Nếu process chưa thoát khi grace period hết, kubelet có thể gửi SIGKILL. Giá trị mặc định thường là 30 giây nếu Pod không khai báo khác; hãy cấu hình rõ theo workload.

Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger-v2
spec:
  replicas: 3
  selector:
    matchLabels:
      app: jaeger-v2
  template:
    metadata:
      labels:
        app: jaeger-v2
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: jaeger
          image: jaegertracing/jaeger:2
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
~~~

Đây là ví dụ về thời gian grace period, không phải manifest production hoàn chỉnh. Image tag phải được pin theo phiên bản đã kiểm thử; tên image và cổng cần khớp distribution thực tế. Nếu container có nhiều process, kiểm tra PID 1 và cách tín hiệu được chuyển tới process Jaeger. Entrypoint hoặc shell wrapper không forward SIGTERM có thể khiến handler không chạy đúng.

### Readiness và ngừng nhận traffic

Readiness probe nên chuyển instance khỏi endpoint Service khi nó bắt đầu drain, để traffic mới được phân phối sang replica còn khỏe. Tuy nhiên, readiness false không tự chờ các request đang chạy hoàn tất. Ứng dụng hoặc proxy cần hỗ trợ connection draining và có giới hạn thời gian.

PreStop hook có thể dùng để báo ứng dụng bắt đầu drain trước khi kubelet gửi SIGTERM, nhưng hook tiêu thụ cùng termination grace period. Không đặt sleep dài tùy tiện; hãy tính thời gian hook vào ngân sách shutdown.

### Rolling update

Với Deployment nhiều replica:

- Duy trì đủ replica sẵn sàng trong lúc một pod drain.
- Dùng readiness và maxUnavailable/maxSurge phù hợp.
- Kiểm tra PodDisruptionBudget cho voluntary disruptions.
- Theo dõi exporter queue và ingest rate trong rollout.
- Không scale xuống nhiều replica cùng lúc nếu mỗi replica giữ queue in-memory lớn.
- Đảm bảo Collector/Jaeger không mất endpoint nhận dữ liệu trước khi SDK flush xong.

## 8. Systemd và process manager

Ngoài Kubernetes, Jaeger/Collector có thể chạy như service trên VM hoặc bare metal. systemd gửi SIGTERM theo cấu hình stop behavior và chờ giới hạn trước khi force kill. Kiểm tra:

- ExecStart gọi trực tiếp process hay shell wrapper.
- SIGTERM có được forward tới đúng process.
- TimeoutStopSec có đủ thời gian drain.
- KillSignal và KillMode có phù hợp process tree.
- Service restart có giữ persistent queue volume hay không.
- Shutdown logs có ghi nhận flush hoàn tất.

Ví dụ unit fragment:

~~~ini
[Service]
ExecStart=/usr/local/bin/jaeger --config=/etc/jaeger/config.yaml
KillSignal=SIGTERM
TimeoutStopSec=90s
Restart=on-failure
~~~

Đây là ví dụ cấu trúc. Tên binary, tham số và cấu hình service phụ thuộc bản cài. Không chỉnh TimeoutStopSec mà không kiểm tra timeout bên trong process; systemd có thể force kill khi hết giới hạn.

## 9. Kafka: flush producer và drain consumer

Nếu pipeline dùng Kafka, shutdown có ít nhất hai vai trò:

**Producer:** trước khi dừng, cần flush các record còn trong producer buffer và chờ acknowledgement theo cấu hình. Nếu process thoát trước flush, record chưa được broker xác nhận có thể mất.

**Consumer:** cần dừng nhận công việc mới, hoàn tất record đang xử lý, ghi Jaeger storage thành công rồi commit offset theo semantics đã chọn. Nếu commit trước storage write, crash có thể làm mất record. Nếu commit sau storage write, crash ở giữa có thể khiến record được xử lý lại.

Trình tự consumer an toàn thường là:

1. Ngừng nhận assignment mới hoặc bắt đầu shutdown theo consumer API.
2. Hoàn tất hoặc hủy có kiểm soát công việc đang xử lý.
3. Ghi batch span vào storage và chờ kết quả.
4. Commit offset sau mốc xử lý đã định nghĩa.
5. Rời consumer group và đóng kết nối.

Hành vi chính xác phụ thuộc Kafka receiver và commit mode. Không giả định Jaeger v2 Kafka receiver tự động thực hiện đúng một trình tự cụ thể nếu chưa xác minh phiên bản component. Kiểm thử restart khi consumer đang xử lý một record để xác nhận record được replay hoặc không bị mất.

## 10. Persistent queue và volume

Persistent queue có thể giữ dữ liệu qua restart nếu component hỗ trợ và queue state được lưu trên volume bền vững. Để có ý nghĩa:

- Đường dẫn queue phải trỏ tới persistent volume, không phải filesystem tạm.
- Volume phải được giữ lại khi Pod thay thế.
- Quyền truy cập và dung lượng phải đủ.
- Component phải flush queue state theo semantics đã tài liệu hóa.
- Phiên bản mới phải đọc được queue format cũ hoặc có migration rõ.
- Một replica không được đồng thời mở cùng queue file nếu backend không hỗ trợ multi-writer.
- Cần theo dõi disk usage và queue backlog.

Ví dụ PVC:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: jaeger-queue
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
  storageClassName: fast-ssd
~~~

PVC này chỉ minh họa việc cấp volume. Cần mount vào đúng đường dẫn queue theo exporter/component hỗ trợ. Không gắn cùng một queue directory vào nhiều replica để chia sẻ queue nếu implementation không hỗ trợ. Mỗi replica thường cần queue state riêng và volume có lifecycle tương ứng.

Persistent queue không thay thế Kafka hoặc storage replication. Nó bảo vệ một số buffer tại một process; nó không bảo vệ khỏi volume mất, disk đầy, node failure cùng volume hoặc lỗi xảy ra trước khi request được ghi vào queue.

## 11. Dữ liệu nào có thể mất trong shutdown?

| Dữ liệu đang ở trạng thái | Graceful shutdown | SIGKILL/node failure |
|---|---|---|
| SDK batch chưa export | Có thể flush nếu SDK shutdown hoàn tất | Có thể mất |
| OTLP request đang xử lý | Có thể hoàn tất hoặc trả lỗi | Kết quả có thể không rõ |
| Batch processor buffer | Có thể flush nếu component hỗ trợ | Có thể mất |
| In-memory exporter queue | Có thể drain nếu đủ thời gian | Có thể mất |
| Persistent exporter queue | Có thể giữ lại phần chưa gửi | Có thể phục hồi nếu volume/queue state còn tốt |
| Kafka record đã được broker xác nhận | Không phụ thuộc process producer nữa | Vẫn còn theo replication/retention |
| Kafka record consumer đã commit trước storage | Có nguy cơ mất nếu chưa ghi storage | Không được replay trong group bình thường |
| Kafka record chưa commit | Có thể được xử lý lại | Thường được replay khi consumer group tiếp tục |
| Trace storage đã xác nhận ghi | Theo durability backend | Theo durability backend |

Bảng này là mô hình khái quát. Kết quả cụ thể phụ thuộc component, offset mode, queue implementation, backend và failure domain. Hãy kiểm thử trên đúng image/configuration thay vì coi bảng là bảo đảm của một phiên bản cụ thể.

## 12. Thiết kế drain cho ứng dụng instrumented

Ứng dụng nên có một lifecycle rõ:

1. Chuyển readiness sang trạng thái không nhận request mới.
2. Ngừng nhận công việc nền mới hoặc ngừng lấy message từ queue.
3. Chờ request đang chạy hoàn tất trong deadline.
4. ForceFlush tracing SDK.
5. Chờ exporter hoàn tất hoặc trả lỗi/timeout.
6. Shutdown tracer provider và exporter.
7. Đóng các dependency mà instrumentation cần.
8. Thoát process.

Nếu đóng HTTP client hoặc executor trước khi SDK flush, exporter có thể không gửi được batch cuối. Nếu ứng dụng có worker xử lý Kafka/message queue, dừng lấy message mới trước, chờ worker đang chạy hoàn tất, sau đó flush trace được tạo trong các worker đó.

Không chờ vô hạn. Nếu flush thất bại, log trace count hoặc lỗi nếu SDK cung cấp, ghi nhận deadline và kết thúc theo chính sách. Một shutdown bị treo có thể khiến orchestrator force kill và làm mất nhiều dữ liệu hơn.

## 13. Chọn shutdown timeout theo outage và throughput

Giả sử Collector có 200 MB pending queue và throughput export thực tế khi backend bình thường là 20 MB/s. Thời gian drain lý thuyết tối thiểu khoảng 10 giây, chưa tính retry, latency và batch overhead. Nếu backend đang lỗi, throughput có thể gần 0 và không có timeout hữu hạn nào bảo đảm drain toàn bộ queue.

Vì vậy, cần định nghĩa:

- Thời gian tối đa chấp nhận cho rollout.
- Dung lượng queue có thể drain trong khoảng đó.
- Phần queue còn lại có thể giữ trên persistent volume hay không.
- Khi backend unavailable, process nên chờ, thoát và giữ queue, hay bị thay thế.
- Alert khi queue không giảm trước khi bắt đầu rollout.

Đặt termination grace period dựa trên phép đo peak và failure test. Không dùng timeout cực dài để che queue backlog kéo dài; cần xử lý throughput, storage availability và autoscaling.

## 14. Chẩn đoán span bị mất sau restart

Khi một trace không xuất hiện sau khi ứng dụng hoặc Collector restart:

1. Lấy trace ID, span ID và thời điểm phát sinh.
2. Xác nhận SDK có tạo span và exporter đã gọi ForceFlush/Shutdown chưa.
3. Kiểm tra SDK exporter errors và timeout trong log.
4. Kiểm tra OTLP receiver có nhận request cuối cùng không.
5. Xác định span đang ở batch processor, exporter queue hay Kafka.
6. Kiểm tra shutdown signal, grace period và thời điểm SIGKILL nếu có.
7. Nếu queue persistent, xác minh volume được mount lại và queue backlog còn tồn tại.
8. Nếu Kafka, kiểm tra record, consumer lag và committed offset.
9. Kiểm tra storage exporter write result.
10. Tìm theo trace ID trong Jaeger và mở rộng time range nếu cần.

Các dấu hiệu:

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Mất span cuối trước khi ứng dụng thoát | SDK batch chưa flush | Kiểm tra lifecycle hook và ForceFlush |
| Mất batch khi Collector restart | Batch/in-memory queue chưa drain | Kiểm tra shutdown timeout và queue type |
| Queue persistent trở về rỗng sau rollout | Volume không được giữ hoặc đường dẫn thay đổi | Kiểm tra PVC mount và queue directory |
| Pod bị SIGKILL sau SIGTERM | Grace period ngắn hoặc process không thoát | So sánh thời gian drain và termination grace |
| Kafka lag tăng sau khi consumer restart | Consumer chưa xử lý kịp hoặc rebalance | Kiểm tra lag, partition assignment và throughput |
| Record không replay dù storage thiếu | Offset đã commit trước storage write | Kiểm tra commit semantics và offset history |
| Trace có trong storage nhưng UI chưa thấy | Index/query visibility delay | Kiểm tra backend refresh, query service và time range |
| Trace thiếu một số span | Partial success, sampling hoặc processor drop | Kiểm tra refused/dropped spans và pipeline metrics |

## 15. Kiểm thử graceful shutdown và crash recovery

Kiểm thử trong staging với trace có trace ID đã biết. Tạo workload liên tục, sau đó dừng từng thành phần theo nhiều kịch bản:

| Kịch bản | Cách kiểm thử | Điều cần quan sát |
|---|---|---|
| Ứng dụng graceful stop | Gửi SIGTERM hoặc gọi lifecycle shutdown | SDK flush, số span còn thiếu |
| Ứng dụng bị kill | SIGKILL sau khi tạo span | Mức mất dữ liệu từ SDK RAM buffer |
| Collector graceful stop | Dừng Collector với queue có backlog | Batch flush, exporter drain, shutdown duration |
| Collector force kill | SIGKILL khi queue có dữ liệu | Phần in-memory mất và persistent queue còn |
| Storage unavailable khi shutdown | Làm backend từ chối ghi | Retry, timeout và queue persistence |
| Kafka producer shutdown | Dừng producer khi có batch chưa ack | Flush result và record tồn tại |
| Kafka consumer shutdown | Dừng consumer giữa xử lý record | Offset commit và replay |
| Kubernetes rollout | Cập nhật Deployment với grace period đã định | Readiness drain, SIGTERM, SIGKILL và trace loss |
| Volume remount | Restart Pod dùng persistent queue | Queue có mở lại và tiếp tục export không |

Mỗi lần chạy nên so sánh:

- Số span được tạo.
- Số span SDK báo export.
- Số span receiver chấp nhận/từ chối.
- Queue depth trước và sau shutdown.
- Số record Kafka được xác nhận/đọc/commit.
- Số span storage ghi thành công.
- Số span tìm được theo trace ID.

Đừng chỉ kiểm tra process đã thoát với exit code 0. Một tiến trình có thể thoát sạch nhưng đã drop span trước đó; cần đối soát dữ liệu qua các mốc.

## 16. Checklist trước khi rollout hoặc scale down

Trước khi dừng ứng dụng hoặc Jaeger/Collector:

- Đã xác định mọi buffer và tầng xác nhận dữ liệu.
- Readiness/traffic draining được kích hoạt trước khi đóng receiver.
- Ứng dụng gọi ForceFlush/Shutdown theo SDK lifecycle.
- Các request/worker đang chạy được drain có giới hạn.
- Batch processor và exporter queue có behavior shutdown đã xác minh.
- Downstream Kafka/storage vẫn sẵn sàng trong thời gian drain.
- Shutdown timeout của SDK, Collector và orchestrator tương thích.
- Persistent queue dùng PVC hoặc storage bền vững phù hợp.
- Kafka producer flush và consumer offset semantics đã được kiểm thử.
- Có metric/log cho pending queue, export failures và shutdown timeout.
- PodDisruptionBudget và rollout strategy giữ đủ capacity.
- Có kịch bản phục hồi nếu process bị SIGKILL hoặc node mất.
- Trace ID mẫu được đối soát sau restart.

## 17. Kết luận

Dừng tiến trình an toàn đòi hỏi hiểu dữ liệu đang nằm ở SDK buffer, Collector batch, exporter queue, Kafka hay storage. Graceful shutdown tạo cơ hội flush và drain, nhưng chỉ bảo đảm trong giới hạn component hỗ trợ, timeout và trạng thái downstream. SIGKILL, OOM hoặc node failure có thể làm mất buffer trong RAM; persistent queue chỉ bảo vệ phần dữ liệu đã được ghi bền vững lên volume và còn tương thích sau restart.

Với Jaeger v2, hãy thiết kế shutdown theo thứ tự upstream trước, downstream sau; phối hợp readiness, SDK ForceFlush, Collector shutdown, exporter queue, Kafka offset và storage availability. Đặt grace period theo số đo, quan sát pending data và kiểm thử cả graceful stop lẫn crash recovery. Chỉ đối soát trace ID sau khi restart mới xác nhận được pipeline đã giữ lại dữ liệu đến mốc nào.
