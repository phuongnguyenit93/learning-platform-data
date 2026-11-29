# Thu thập log, metric, trace và bằng chứng chẩn đoán JVM với quyền phù hợp

Một ứng dụng Java có thể vẫn ở trạng thái Pod `Running` trong khi người dùng gặp timeout, độ trễ tăng hoặc request thất bại. Kubernetes cung cấp bằng chứng về **container, node, scheduling và vòng đời Pod**; JVM cung cấp bằng chứng về **heap, garbage collection (GC), thread, CPU và bộ nhớ native**; còn log, metric và distributed trace giúp nối dấu hiệu kỹ thuật với **request thật**. Chẩn đoán đáng tin cậy cần kết hợp cả ba, thay vì kết luận từ một biểu đồ CPU hoặc một dòng exception.

Bài thuộc chương **Ứng dụng Java** của học phần **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Trong bối cảnh điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling, ta thực hành thu thập bằng chứng trên cluster theo nguyên tắc **trạng thái mong muốn và vận hành an toàn**. Ví dụ dùng ứng dụng `catalog` trong namespace `shop`, container `app`, Spring Boot/Micrometer và JVM HotSpot hiện đại; công cụ, endpoint và tên metric phải được đối chiếu với image/runtime thực tế trước khi áp dụng.

Sau bài này, người học có thể:

- Phân biệt log, metric, trace và bằng chứng chẩn đoán JVM; lập dòng thời gian cho một sự cố.
- Đọc Pod/Deployment/Events và thu log hiện tại hoặc log container trước lần restart mà không làm thay đổi workload.
- Sử dụng metric JVM, container và ứng dụng để phân biệt GC pressure, CPU throttling, bộ nhớ heap/native, thiếu thread hoặc nghẽn downstream.
- Kết nối request qua trace ID/span ID, hiểu sampling, mất context và giới hạn của tracing đối với phân tích CPU/heap.
- Chọn công cụ JVM (`jcmd`, thread dump, JFR, heap dump) theo mức rủi ro và điều kiện runtime.
- Thiết kế RBAC theo quyền tối thiểu, bảo vệ dữ liệu nhạy cảm trong log/dump và lưu bộ bằng chứng có thể tái hiện.

## 1. Bốn loại tín hiệu trả lời bốn câu hỏi khác nhau

| Nguồn | Câu hỏi chính | Bằng chứng điển hình | Giới hạn |
| --- | --- | --- | --- |
| **Log** | Trong một thời điểm, ứng dụng hoặc controller báo điều gì? | Exception, timeout, thao tác nghiệp vụ, Pod events | Có thể thiếu ngữ cảnh, bị sampling/truncation, chứa dữ liệu nhạy cảm |
| **Metric** | Mức độ và xu hướng vấn đề ra sao? | p95 latency, error rate, GC pause, heap used, CPU throttling | Số tổng hợp không tự xác định một request hoặc stack gây lỗi |
| **Trace** | Một request đi qua những service và dependency nào, mất thời gian ở đâu? | Span API → HTTP client → database, status/error, trace ID | Không mặc định ghi mọi request; không thay thế CPU profiler hoặc heap analysis |
| **JVM diagnostic** | JVM đang làm gì bên trong tiến trình? | Thread dump, JFR, heap dump, native-memory summary | Có thể tốn tài nguyên, chứa Secret/PII, yêu cầu quyền cao hơn |

```text
Client -> Ingress/Gateway -> Service -> Pod catalog (JVM)
                                      |
                         +------------+-------------+
                         |            |             |
                      Logs         Metrics       Traces
                         |            |             |
                         +------------+-------------+
                                      |
                            Nghi ngờ trong JVM?
                                      |
                          Thread dump / JFR / heap
                                      |
                             Giải thích nguyên nhân
```

Ví dụ p99 latency từ 150 ms tăng lên 2 giây có thể do GC pause, pool kết nối database hết chỗ, upstream lỗi hoặc node bị CPU throttling. Một log `Read timed out` không chứng minh database là nguồn gây lỗi; trace và metric pool kết nối mới giúp định vị. Một heap dump lớn cũng không giải thích trực tiếp lỗi DNS hay Service không có endpoint.

**Nguyên tắc ưu tiên:** bắt đầu bằng bằng chứng có sẵn, ít xâm lấn; chuyển sang chẩn đoán JVM trực tiếp khi giả thuyết đã đủ cụ thể. Không yêu cầu quyền `exec` chỉ để xem log hay metric.

## 2. Chuẩn bị trước sự cố: danh tính, thời gian và đường thu thập

Khi phát sinh incident, mỗi bằng chứng cần gắn với **cluster, namespace, workload, image, Pod UID, container, node và khoảng thời gian**. Tên Pod có thể đổi sau rolling update; một Pod mới cùng nhãn ứng dụng không phải tiến trình Java đã gây lỗi trước đó.

```bash
# Các lệnh chỉ đọc; thay cluster context và namespace theo môi trường thật.
kubectl config current-context
kubectl -n shop get deployment catalog -o wide
kubectl -n shop get pods -l app=catalog -o wide
kubectl -n shop get pods -l app=catalog \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase
kubectl -n shop get events --sort-by=.lastTimestamp
```

`app=catalog` là nhãn giả định; cần kiểm tra selector Deployment/Service thật để tránh đọc nhầm các Pod thuộc bản canary hoặc workload khác. Khi có nhiều replica, phải ghi nhận **Pod nào** bị ảnh hưởng; không mặc định log của Pod đầu tiên đại diện toàn hệ thống.

| Thông tin cần chốt | Vì sao quan trọng |
| --- | --- |
| Thời gian bắt đầu/kết thúc theo UTC | Nối log, metric, trace, event ở các hệ thống có múi giờ khác nhau |
| Git revision, image digest, thời gian rollout | Xác định lỗi xuất hiện sau thay đổi hay từ trước |
| Pod UID, container ID và restart count | Tránh trộn log của container cũ/mới hoặc Pod mới cùng tên gần giống |
| Node, zone, CPU/memory requests/limits | Đối chiếu lỗi với pressure/scheduling và contention |
| Trace ID hoặc request/correlation ID | Nối các bước trên đường đi request, khi hệ thống thực sự ghi/cấp các ID đó |
| Trạng thái downstream | DB, cache, queue, DNS, Service endpoint có thể là nút cổ chai ngoài JVM |

Đồng hồ ở node, JVM, collector và backend quan sát cần được đồng bộ; dùng timestamp có timezone (ưu tiên UTC trong evidence), nhận biết thời gian lấy mẫu và thời gian tiếp nhận log. Khi truy vấn một sự cố bắt đầu lúc 10:00, nên xem cả khoảng trước và sau sự cố, cùng những thay đổi rollout, node drain và autoscaling.

### 2.1. Chọn một bản ghi sự cố có thể truy vết

Một bản ghi chẩn đoán tối thiểu nên ghi: mã incident, cluster/namespace, khoảng UTC, release/image, Pod/container, triệu chứng SLO, các truy vấn metric, các trace ID đại diện, log được lọc, giả thuyết, kết quả từng phép kiểm tra, quyền tạm thời đã dùng và quyết định xử lý. Không gom toàn bộ Secret hoặc dump nhạy cảm vào ticket.

## 3. Thu log: ứng dụng, container trước restart và sự kiện Kubernetes

### 3.1. Ứng dụng Java nên ghi log ra stdout/stderr

Trong Kubernetes, ứng dụng container thường ghi log ra **stdout/stderr**, để container runtime/kubelet và hệ thống thu thập log đọc được. Tránh chỉ ghi vào file bên trong container vì file có thể biến mất khi Pod bị thay, đầy ephemeral storage hoặc không được collector thu thập. Với Java, có thể dùng SLF4J/Logback/Log4j2 hoặc framework tương đương; cần chuẩn hóa định dạng và mức log cho từng môi trường.

Ví dụ một log JSON hữu ích, đã loại bỏ dữ liệu cá nhân:

```json
{
  "timestamp": "2026-11-29T03:15:22.481Z",
  "level": "WARN",
  "service": "catalog",
  "environment": "prod",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "operation": "getCatalog",
  "dependency": "inventory-service",
  "duration_ms": 1500,
  "error_type": "UpstreamTimeout",
  "message": "Yêu cầu tới dependency vượt deadline"
}
```

`trace_id` và `span_id` trong ví dụ là giá trị minh họa theo định dạng W3C; chỉ hữu ích khi logging/tracing thực tế đã thiết lập propagation. Với Java, có thể đưa trace/span vào **MDC** hoặc logging context thông qua OpenTelemetry instrumentation hay tích hợp framework. Cần bảo đảm context được truyền qua executor, `CompletableFuture`, reactive pipeline và message consumer; nếu không log của tác vụ bất đồng bộ có thể thiếu ID hoặc gắn nhầm request.

Nên ghi thông tin có ích cho điều tra như service, tên operation, loại lỗi, duration, dependency và mã lỗi; không ghi token, cookie, authorization header, mật khẩu, full request body chứa dữ liệu nhạy cảm hoặc toàn bộ object nghiệp vụ. Stack trace nên được gắn vào **log event có cấu trúc**, tránh hàng nghìn dòng trùng lặp làm mất tín hiệu và tăng chi phí lưu trữ.

### 3.2. Các lệnh `kubectl logs` an toàn để bắt đầu

```bash
# Liệt kê và chọn đúng Pod trước khi đọc log.
kubectl -n shop get pods -l app=catalog -o wide

# catalog-xxxxx là placeholder, thay bằng tên Pod thật.
kubectl -n shop logs pod/catalog-xxxxx -c app \
  --since=30m --tail=500 --timestamps

# Container đã restart trong cùng Pod: log instance trước, nếu còn được lưu.
kubectl -n shop logs pod/catalog-xxxxx -c app \
  --previous --timestamps --tail=500

kubectl -n shop describe pod catalog-xxxxx
kubectl -n shop get events --sort-by=.lastTimestamp
```

`--previous` chỉ đọc log của **instance container trước** trong Pod đó nếu runtime/kubelet còn giữ; không hồi sinh log của Pod đã bị xóa hoặc dữ liệu đã bị rotate. `kubectl logs` thường chỉ lấy log trên node hoặc từ container runtime, không phải kho lịch sử dài hạn. Với incident xảy ra nhiều giờ/ngày trước, ưu tiên hệ thống log tập trung có retention và truy vấn theo Pod UID/container ID.

`kubectl describe pod` cung cấp **Events, last termination reason, exit code, resource requests/limits, probes, node**; đọc cẩn thận vì object metadata/event có thể chứa thông tin riêng tư. Không đưa nguyên output lên nơi công khai khi chưa kiểm tra nội dung nhạy cảm.

### 3.3. Phân biệt Java exception và lỗi vòng đời container

| Dấu hiệu | Ý nghĩa có thể xảy ra | Cần kiểm tra thêm |
| --- | --- | --- |
| Stack trace `java.lang.OutOfMemoryError` | JVM báo không cấp phát được loại memory nào đó | Loại OOME, heap/metaspace/direct memory, JVM flags, GC, native memory |
| Pod `lastState.terminated.reason=OOMKilled` | Container bị kill do vượt giới hạn memory cgroup hoặc cơ chế OOM liên quan | Memory limit, usage, node pressure, container events; có thể không kịp in OOME |
| Exit code 137 | Tiến trình bị SIGKILL; **không tự chứng minh** OOM | Reason, events, thao tác quản trị, node/runtime |
| `CrashLoopBackOff` | Kubernetes đang trì hoãn restart container liên tục | Log `--previous`, liveness/startup probe, cấu hình JVM, dependency |
| `ImagePullBackOff` | Không kéo được image | Registry, image digest/tag, credentials, network; không phải lỗi JVM |
| Pod `Pending` | Chưa được xếp chỗ hoặc chưa khởi tạo xong | Scheduling events, quota, node affinity, volume |

Đặc biệt, **OOMKilled không nhất thiết tạo Java heap dump**: nếu kernel kill container vì vượt memory limit, JVM có thể không có cơ hội chạy handler `OutOfMemoryError`. Phải xem cả memory của container và thành phần native JVM, không chỉ heap histogram.

## 4. Đọc metric theo ba lớp: người dùng, JVM và container

Metric cần có **đơn vị, thời gian đo, label ổn định và đường scrape/export an toàn**. Phân biệt metric ứng dụng (HTTP/DB/queue), metric tiến trình JVM (heap/GC/thread), và metric cgroup/node (CPU/memory/throttling/eviction).

| Lớp | Metric/tín hiệu thường gặp | Điều có thể kết luận hoặc cần tránh |
| --- | --- | --- |
| Người dùng/API | RPS, error rate, p95/p99 latency, request timeout | Xác định mức ảnh hưởng; không tự cho biết JVM hay DB gây ra |
| JVM heap | `jvm_memory_used_bytes{area="heap"}`, `jvm_memory_max_bytes` khi có | Heap usage tăng; cần xem sau GC, allocation rate, pool; `max` có thể không xác định cho một số vùng |
| JVM GC | `jvm_gc_pause_seconds_count`, `_sum`, histogram nếu exporter hỗ trợ | Độ thường xuyên và tổng thời gian pause; cần quan sát p99 pause và throughput |
| JVM threads | `jvm_threads_live_threads`, thread states, executor/pool queue | Nghi ngờ cạn thread hoặc blocked/waiting; phải kết hợp thread dump |
| JVM/process CPU | `process_cpu_usage` hoặc metric tương đương | CPU tiến trình; cần so với CPU quota/usage của container |
| Container CPU | CPU usage rate, `container_cpu_cfs_throttled_periods_total` (nếu collector hỗ trợ) | Phát hiện contention/throttling; không mặc định JVM code là nút thắt |
| Container memory | `container_memory_working_set_bytes`, RSS/cgroup usage | Xem tổng memory vượt heap do native/direct/metaspace/thread stacks |
| Kubernetes | Pod restarts, OOMKilled, Pod Ready, node pressure | Phân biệt lỗi vòng đời, rollout và hạ tầng |

Tên metric thực tế phụ thuộc Micrometer/Prometheus registry, OpenTelemetry Java instrumentation, exporter và phiên bản. Không mặc định mọi metric ở bảng trên sẽ hiện diện hoặc cùng label ở cluster hiện tại. Nên bắt đầu bằng danh mục metric được collector cung cấp, sau đó viết query theo hệ thống thực.

### 4.1. Spring Boot, Micrometer và endpoint metric

Với Spring Boot, Micrometer có thể xuất metric qua Actuator khi cài dependency registry phù hợp. Đây là cấu hình **minh họa**:

```yaml
# application.yml của ứng dụng Spring Boot có Actuator + Prometheus registry
management:
  server:
    port: 9001
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
```

Endpoint như `/actuator/prometheus` và `/actuator/health/readiness` chỉ hoạt động khi dependency, phiên bản Spring Boot và cấu hình phù hợp. Tách cổng quản trị khỏi cổng HTTP công khai có thể giảm phạm vi lộ dữ liệu, nhưng **một cổng khác không tự tạo bảo mật**. Cần áp dụng `NetworkPolicy` khi CNI hỗ trợ, Service/ServiceMonitor phù hợp, xác thực hoặc cơ chế thu thập bảo vệ, tránh public Ingress tới metrics/diagnostic endpoints. Không công khai `env`, `heapdump`, `threaddump` hoặc actuator endpoints nhạy cảm chỉ vì cần điều tra.

Ví dụ query PromQL khi backend có metric theo tên Micrometer Prometheus tương ứng:

```promql
# Tốc độ request trung bình theo status, tùy label thật của ứng dụng
sum by (status) (rate(http_server_requests_seconds_count{application="catalog"}[5m]))

# Tốc độ tăng tổng thời gian pause GC, đơn vị giây pause / giây thời gian
sum(rate(jvm_gc_pause_seconds_sum{application="catalog"}[5m]))

# Heap đã dùng theo Pod (kiểm tra label area/pod trong collector thực tế)
sum by (pod) (jvm_memory_used_bytes{application="catalog",area="heap"})
```

Các dòng bắt đầu bằng `#` trong code block là chú thích giải thích query, không phải query sử dụng nguyên dạng trong mọi giao diện. Cần xác nhận nhãn `application`/`pod` có thật; exporter có thể đặt `job`, `service`, `instance` hoặc `k8s_pod_name` thay thế. Nếu muốn tính p95/p99 latency bằng `histogram_quantile`, phải **bật và xác minh histogram buckets** cho metric thích hợp; metric counter/timer không tự bảo đảm có `_bucket`.

### 4.2. `kubectl top` và dữ liệu giám sát lịch sử

```bash
kubectl -n shop top pod --containers
kubectl top nodes
kubectl -n shop get hpa
kubectl -n shop describe hpa
```

`kubectl top` phụ thuộc Metrics Server và quyền truy cập metrics API. Đây là **ảnh chụp** CPU/memory phục vụ quản trị và autoscaling, không phải hồ sơ GC, JFR hay toàn bộ lịch sử cgroup. Khi CPU hoặc memory thay đổi theo spike ngắn, cần hệ thống time-series có resolution và retention phù hợp để so với log/trace cùng thời điểm. Nếu `kubectl top` không chạy, đừng kết luận Pod không tiêu thụ tài nguyên; kiểm tra đường metric và quyền.

### 4.3. Đọc metric theo một giả thuyết, không theo một ngưỡng cố định

Ví dụ nếu latency tăng đồng thời với tổng GC pause/time tăng và heap sau GC duy trì cao, giả thuyết là memory pressure/GC. Nếu latency tăng, GC ổn nhưng CPU throttling tăng, hãy xem CPU limits và tải node. Nếu cả CPU/GC ổn trong khi request trace chờ database 1,5 giây, khả năng cao bottleneck nằm ở connection pool/downstream. Việc chỉnh `-Xmx` hoặc tăng replica khi chưa xác định cổ chai có thể làm trạng thái tệ hơn.

## 5. Distributed trace cho ứng dụng Java

Trace biểu diễn đường đi của một request qua các **span** có thời gian bắt đầu, kết thúc, thuộc tính và liên kết nhân quả. Ví dụ:

```text
Trace 4bf92f... (request GET /catalog/42)
  |
  +-- Gateway /catalog/42                 1800 ms
      |
      +-- catalog HTTP handler            1750 ms
          |
          +-- inventory HTTP client       1500 ms
          |
          +-- mapping/serialization         35 ms
```

Đường trên gợi ý phần lớn thời gian ở dependency `inventory`, nhưng cần kiểm tra có retry/connection-wait hay không, status của span và metric/lỗi phía dependency. Span duration không nhất thiết bằng CPU time; nhiều thời gian là chờ I/O, mutex hoặc queue. Với request async, thứ tự span và tổng thời gian có thể không cộng tuyến tính vì có nhánh chạy song song.

### 5.1. Instrumentation bằng OpenTelemetry Java

Ứng dụng có thể dùng OpenTelemetry SDK và instrumentation bằng code, hoặc **OpenTelemetry Java agent** để tự động instrument các framework được hỗ trợ. Ví dụ nguyên tắc cấu hình (giả định image đã chứa file agent tương thích với JDK):

```yaml
env:
  - name: JAVA_TOOL_OPTIONS
    value: "-javaagent:/opt/otel/opentelemetry-javaagent.jar"
  - name: OTEL_SERVICE_NAME
    value: "catalog"
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: "deployment.environment.name=staging,service.version=1.4.2"
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: "http://otel-collector.observability.svc.cluster.local:4317"
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: "grpc"
```

Đây chỉ là **đoạn `env` của Pod**, không phải manifest Deployment đầy đủ. File `/opt/otel/opentelemetry-javaagent.jar` cần có thật trong image hoặc được mount qua cơ chế phù hợp; collector DNS/port/transport cũng phải được cấu hình và cấp quyền mạng. Nếu ứng dụng đã có `JAVA_TOOL_OPTIONS` để điều chỉnh JVM thì phải **ghép các tùy chọn**, không vô tình ghi đè. Tên/thuộc tính cấu hình agent phụ thuộc version OpenTelemetry đang dùng; kiểm thử overhead và độ tương thích trước rollout production.

### 5.2. Context propagation, sampling và bảo vệ dữ liệu

- Sử dụng `traceparent`/`tracestate` theo W3C Trace Context khi các service và gateway được cấu hình tương thích. Không mặc định trace tự vượt qua message broker, scheduler hoặc custom executor mà không có instrumentation.
- Trong ứng dụng Java, liên kết log với trace/span thông qua context/MDC đúng request; tránh giữ giá trị trong thread-local rồi làm rò sang request tiếp theo khi dùng thread pool.
- Tracing thường có **sampling** để giới hạn chi phí và dữ liệu nhạy cảm. Không tìm thấy trace của một request **không chứng minh** request không xảy ra; đối chiếu log và metric.
- Với lỗi hiếm, có thể xem xét tail-based sampling ở collector nếu hạ tầng cho phép, nhưng phải cân nhắc độ trễ/bộ nhớ và chính sách lưu trữ.
- Không đưa body nhạy cảm, access token, cookie hoặc SQL parameters chứa PII vào span attributes. Áp dụng giới hạn cardinality cho tag như user ID/order ID; ưu tiên mã tương quan an toàn.

**Trace không thay thế JVM profiler.** Khi một span Java xử lý CPU trong 800 ms, JFR/profiling mới có thể chỉ ra method và allocation hotspot; khi span chờ DB, cần trace/metrics downstream thay vì heap dump.

## 6. Quy trình chẩn đoán JVM có thứ tự rủi ro

Chỉ sau khi đã chọn đúng Pod/container/JVM process và có giả thuyết đủ cụ thể mới tăng mức thu thập. Với production, cần cân nhắc quyền truy cập, memory/disk headroom, thời gian thu thập và nguy cơ dữ liệu nhạy cảm. Công cụ `jcmd` thường đi kèm **JDK**, có thể không tồn tại trong image JRE tối giản hoặc distroless.

| Mức độ | Công cụ | Dùng khi nào | Rủi ro và điều kiện |
| --- | --- | --- | --- |
| Thấp | Log, Events, `kubectl top`, Prometheus, traces đã có | Triage ban đầu, xem xu hướng và phạm vi ảnh hưởng | Quyền đọc vẫn có thể chạm dữ liệu nhạy cảm; chú ý retention |
| Thấp–trung bình | `jcmd VM.flags`, `GC.heap_info` | Kiểm tra JVM flags/heap tình trạng tức thời | Cần attach/JDK tương thích, đúng PID và quyền |
| Trung bình | `jcmd Thread.print -l` | Nghi deadlock, cạn worker thread, blocking | Dump chứa stack/tên thread, đôi khi thông tin nhạy cảm; chi phí tùy số thread |
| Trung bình | JFR có thời lượng và cấu hình giới hạn | Chẩn đoán CPU, allocation, GC, lock, I/O theo thời gian | Có overhead/dung lượng file; dữ liệu JFR cần được bảo vệ |
| Cao | Heap dump, class histogram lớn, native profiling chuyên sâu | Nghi memory leak/retained objects khi tín hiệu khác chưa đủ | Có thể pause ứng dụng, tốn disk/memory, chứa dữ liệu nghiệp vụ/Secret |

### 6.1. Xác định JVM/PID đúng trong container

```bash
# Chọn Pod cụ thể sau khi kiểm tra danh sách và Pod UID.
kubectl -n shop get pods -l app=catalog -o wide

# Chỉ chạy nếu image chứa jcmd và Pod được chọn là catalog-xxxxx.
kubectl -n shop exec pod/catalog-xxxxx -c app -- jcmd -l

# Tham số 1 bên dưới chỉ đúng nếu Java thực sự chạy với PID 1.
kubectl -n shop exec pod/catalog-xxxxx -c app -- jcmd 1 VM.flags
kubectl -n shop exec pod/catalog-xxxxx -c app -- jcmd 1 GC.heap_info
```

Không mặc định Java luôn có PID 1: entrypoint có thể khởi chạy bằng shell, init process hoặc sidecar khác namespace. `jcmd -l` cũng có thể không hiện tiến trình do user/attach permissions hoặc runtime giới hạn. Khi Java PID khác 1, thay đúng PID từ kết quả xác minh. `jcmd` thường yêu cầu quyền cùng user/nhóm phù hợp với tiến trình JVM; nếu Pod có securityContext hạn chế, **không nâng quyền container bằng cách tùy tiện bật `privileged`**.

### 6.2. Thread dump để tìm trạng thái chờ và deadlock

```bash
# Nếu Java PID là 1; thay tên Pod và PID theo điều kiện thật.
kubectl -n shop exec pod/catalog-xxxxx -c app -- \
  jcmd 1 Thread.print -l
```

Phân biệt các trạng thái thread: `RUNNABLE` có thể đang chạy hoặc chờ native I/O tùy platform; `BLOCKED` có thể tranh monitor; `WAITING`/`TIMED_WAITING` có thể là trạng thái bình thường của thread pool. Một dump đơn lẻ khó phân biệt chờ hợp lệ với kẹt kéo dài; lấy **nhiều mẫu cách nhau có kiểm soát** rồi đối chiếu metric executor/DB pool và trace. Không suy rằng mọi thread `WAITING` đều là deadlock.

Thread dump có thể chứa tên thread, stack frames và một số giá trị do thư viện ghi vào; kiểm tra và phân loại độ nhạy trước khi chia sẻ. Với hệ thống nhiều replica, cần lấy bằng chứng từ **Pod có request lỗi hoặc queue bị nghẽn**, không chạy dump hàng loạt đồng thời gây áp lực cluster.

### 6.3. Java Flight Recorder (JFR): thu trong khoảng giới hạn

Với JDK/HotSpot hỗ trợ JFR và được phép chẩn đoán, có thể ghi profile trong một khoảng ngắn:

```bash
# Chỉ trên Pod được phép debug, với Java PID xác minh là 1.
kubectl -n shop exec pod/catalog-xxxxx -c app -- \
  jcmd 1 JFR.start name=incident settings=profile \
  duration=60s filename=/tmp/catalog-incident.jfr

# Quan sát trạng thái ghi (nếu tiến trình còn chạy).
kubectl -n shop exec pod/catalog-xxxxx -c app -- \
  jcmd 1 JFR.check
```

`settings=profile` có thể thu thêm event và gây overhead so với cấu hình JFR nhẹ hơn. Kiểm tra JDK distribution/version, disk trống, quota `ephemeral-storage`, thời lượng capture và permission trước khi chạy. Chỉ lưu file sau khi có xác nhận ghi hoàn tất; nếu ứng dụng đang quá tải nặng, việc profiling có thể làm triệu chứng trầm trọng hơn.

Để lấy file về **kho chẩn đoán được ủy quyền**, khi container có `tar` và quyền đọc file phù hợp:

```bash
kubectl -n shop cp catalog-xxxxx:/tmp/catalog-incident.jfr \
  ./catalog-incident.jfr -c app
```

`kubectl cp` cần công cụ thích hợp trong container (thường là `tar`) và quyền đối với file, không phải luôn sử dụng được trên image distroless. File JFR có thể chứa tên method, stack, endpoint hoặc thông tin vận hành nhạy cảm; không upload lên dịch vụ công khai hoặc đính kèm ticket không hạn chế quyền. Sau khi bảo quản an toàn, cần xóa bản tạm theo runbook và kiểm chứng không phá hủy bằng chứng cần giữ.

### 6.4. Heap dump và Native Memory Tracking: chỉ khi thực sự cần

```bash
# Chỉ là ví dụ thao tác RỦI RO CAO: phải có phê duyệt và kiểm tra dung lượng.
kubectl -n shop exec pod/catalog-xxxxx -c app -- \
  jcmd 1 GC.heap_dump /tmp/catalog-heap.hprof

# Native Memory Tracking chỉ có dữ liệu nếu được bật lúc JVM khởi động.
kubectl -n shop exec pod/catalog-xxxxx -c app -- \
  jcmd 1 VM.native_memory summary
```

Heap dump thường kích hoạt hoạt động của JVM tốn thời gian, có thể làm ứng dụng pause và sinh file **rất lớn**, chứa object như token, dữ liệu người dùng, cache, session, SQL parameters. Không lấy heap dump tự động trên mọi Pod đang tải cao. Đánh giá trước: file có thể lớn cỡ heap đang sử dụng; `emptyDir`/root filesystem có đủ chỗ không, CPU và latency còn headroom không, có Pod dự phòng không, nên chuyển traffic hoặc thực hiện ở canary/staging không. Một số JVM có cách lấy dump live/all khác nhau; tham khảo tài liệu JDK tương ứng.

`VM.native_memory summary` chỉ hữu ích nếu **Native Memory Tracking (NMT)** đã được bật khi JVM khởi động (ví dụ `-XX:NativeMemoryTracking=summary` với HotSpot có hỗ trợ). Bật NMT có overhead và thường cần **khởi động lại JVM** qua rollout được kiểm soát; không tự ý thay `JAVA_TOOL_OPTIONS` trên production chỉ để chẩn đoán tức thời. Nếu heap thấp nhưng container memory cao, còn xem direct buffers, metaspace, thread stacks, code cache, JNI/native libraries và page cache; NMT cũng không đo mọi loại memory do hệ điều hành cấp theo cùng cách.

### 6.5. Image không có JDK tool: chọn đường an toàn

Một image dùng JRE/distroless có thể không có `sh`, `ps`, `jcmd` hoặc `tar`. Không cần vì thế sửa Deployment production bằng cách đưa JDK debug đầy đủ vào container lâu dài. Một số lựa chọn tùy chính sách:

- Thu thêm metric/trace/JFR **từ ứng dụng đã chuẩn bị trước** qua cơ chế hợp lệ và có giới hạn; ưu tiên trước khi thay Pod.
- Triển khai bản canary/staging tái hiện sự cố với image có công cụ debug, cùng cấu hình/lưu lượng an toàn; không coi kết quả tái hiện là bằng chứng tuyệt đối cho Pod production.
- Dùng **ephemeral debug container** khi cluster hỗ trợ, đã có quyền đối với `pods/ephemeralcontainers`, được admission/security policy cho phép, runtime hỗ trợ target process namespace và image debug được phê duyệt. Việc nhìn thấy JVM/process và attach thành công còn phụ thuộc namespace, user/permission và mức tương thích JDK; ephemeral container không tự có file của container đích hay quyền đặc biệt.
- Nếu sự cố nặng, phối hợp SRE/security để tạo evidence theo runbook incident thay vì tắt seccomp, cho quyền `privileged` hoặc copy Secret ra ngoài.

Ví dụ hình thức lệnh **chỉ để tham khảo, không chạy khi chưa được phê duyệt**:

```bash
kubectl -n shop debug -it pod/catalog-xxxxx \
  --target=app --image=eclipse-temurin:21-jdk -- /bin/sh
```

Lệnh này chỉnh sửa Pod bằng việc thêm ephemeral container (không phải lệnh đọc). Image, tag, CPU architecture và mức hỗ trợ runtime phải được kiểm duyệt, và target JVM có thể vẫn không attach được. Ephemeral container được ghi trong Pod spec và không đơn giản bị gỡ riêng sau khi kết thúc; xem chính sách bảo mật và lưu lượng của cluster trước khi dùng.

## 7. JVM memory và CPU trong giới hạn container

Trong Kubernetes, CPU/memory `requests` giúp scheduler lập lịch, còn `limits` ảnh hưởng giới hạn cgroup thực tế. Java hiện đại thường nhận diện container limits, nhưng phải kiểm tra JDK/vendor/flags cụ thể. Chỉ kiểm tra `-Xmx` là thiếu: RSS/container memory còn có metaspace, JIT code cache, thread stacks, direct buffer, JNI và những phần ngoài heap.

```yaml
# Đoạn resources/env minh họa bên trong một container app.
resources:
  requests:
    cpu: 300m
    memory: 512Mi
  limits:
    cpu: "1"
    memory: 768Mi
env:
  - name: JAVA_TOOL_OPTIONS
    value: "-XX:MaxRAMPercentage=60.0"
```

Với HotSpot hỗ trợ `MaxRAMPercentage`, ví dụ hướng tới giới hạn heap xấp xỉ **60% bộ nhớ JVM nhìn thấy** theo cơ chế sizing, không khẳng định heap cuối đúng `768Mi × 60%` trong mọi môi trường. Flag không giới hạn toàn bộ native memory và không thay memory limit cgroup. Phần headroom cho metaspace, stack, direct buffers, agent và native libraries cần được đo; giá trị 60% chỉ là ví dụ, **không phải khuyến cáo cố định cho mọi Java service**.

| Triệu chứng | Câu hỏi cần phân biệt | Bằng chứng mạnh hơn một giá trị tức thời |
| --- | --- | --- |
| `OOMKilled` dù heap used thấp | Có direct/native memory, nhiều thread, memory spikes hoặc container khác trong Pod? | cgroup usage/RSS, lastState, JVM flags, NMT nếu có, timeline trước kill |
| `OutOfMemoryError: Java heap space` | Heap cap thấp hay retained objects tăng bất thường? | Heap after GC, allocation rate, GC pause, class histogram/heap dump khi được phép |
| `OutOfMemoryError: Metaspace` | Classloader/metaspace có tăng qua các lần deploy/plugin? | Metaspace metrics, class loading, dump/JFR thích hợp |
| Latency tăng với CPU throttling | CPU limit có quá thấp hay code CPU-bound? | throttled periods, CPU usage/limit, profile/JFR, p95/p99 |
| Nhiều thread nhưng CPU thấp | Thread đang chờ lock, socket, DB pool hay queue? | Thread dump nhiều mẫu, executor metrics, dependency spans |
| GC pause kéo dài | Allocation/retention hay cấu hình heap/collector không phù hợp? | Time series pause, heap after GC, CPU, JFR GC events |

### 7.1. Đừng để liveness probe làm quá tải nặng thêm

Với Java khởi động chậm hoặc GC pause, liveness quá nhạy có thể restart ứng dụng liên tục và giảm số replica phục vụ. Dùng `startupProbe` cho thời gian khởi động, `readinessProbe` xác nhận khả năng nhận request mới và `livenessProbe` cho tình trạng thực sự cần restart. Không chuyển mọi lỗi downstream thành liveness failure vì cả cluster có thể restart hàng loạt khi DB dùng chung gặp lỗi.

## 8. Quyền phù hợp: xem bằng chứng khác với thao tác lên tiến trình

**Least privilege** ở Kubernetes là cấp đúng verb, resource và namespace cho nhiệm vụ cụ thể; không dùng `cluster-admin` chỉ để xem stack trace. Thu log có thể cần `get pods/log`, còn `kubectl exec`, `kubectl debug` hoặc `port-forward` có rủi ro cao hơn vì người dùng có thể đọc token/filesystem trong container hoặc tạo tác động đối với ứng dụng.

| Nhu cầu | Quyền Kubernetes thường liên quan | Rủi ro |
| --- | --- | --- |
| Xem Pod/Deployment/ReplicaSet/Events | `get/list/watch` đối với tài nguyên tương ứng | Lộ metadata, annotations, trạng thái hạ tầng |
| Đọc container logs | `get` đối với `pods/log` | Log có thể chứa PII, token hoặc stack mang dữ liệu nhạy cảm |
| Thực hiện lệnh trong Pod | `create` trên `pods/exec` | Có thể đọc file, env/mounted Secret hoặc sửa trạng thái tiến trình |
| Thêm ephemeral debug container | `update` đối với `pods/ephemeralcontainers`, và quyền đọc liên quan | Thay Pod, image debug, truy cập process namespace theo cấu hình |
| Port-forward đến endpoint trong Pod | `create` trên `pods/portforward` (và một số quyền đọc để chọn Pod) | Bỏ qua một số đường ingress thông thường; có thể chạm endpoints nội bộ |
| Đọc metrics qua Metrics API | Quyền trên nhóm `metrics.k8s.io` theo cấu hình cluster | Có thể lộ hoạt động hoặc tiêu thụ tài nguyên của workload khác |

### 8.1. Ví dụ Role chỉ đọc dành cho người xem incident

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: java-observer
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["pods", "pods/log", "events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["events.k8s.io"]
    resources: ["events"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: java-observer-binding
  namespace: shop
subjects:
  - kind: Group
    name: platform-java-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: java-observer
  apiGroup: rbac.authorization.k8s.io
```

Tên group `platform-java-observers` là ví dụ; cluster cần xác thực nhóm đó thật sự từ identity provider. Role trên **không** cấp `pods/exec`, `pods/ephemeralcontainers` hoặc quyền đọc Secret. Đây là ví dụ RBAC để xem Pod/log/Event và workload trong namespace, chưa bao gồm quyền đọc Node, Metrics API hoặc backend observability. Quyền đọc log vẫn cần chính sách retention, audit và phân loại dữ liệu.

### 8.2. Quyền chẩn đoán nâng cao: tách vai trò và giới hạn thời gian

Nếu thực sự cần thread dump/JFR trong production, người được phê duyệt có thể được cấp quyền `create` trên `pods/exec` tại namespace mục tiêu **qua một Role riêng**, có theo dõi truy cập, thời hạn/điều kiện cấp quyền rõ và thu hồi sau incident. Ví dụ đoạn **chỉ khai báo rule** (không ghép vào Role quan sát mặc định):

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods/exec"]
    verbs: ["create"]
```

Không đồng nhất quyền `pods/exec` với chỉ được chạy `jcmd`: RBAC không giới hạn nội dung câu lệnh shell bên trong container. Nếu muốn hạn chế đến đúng ứng dụng/đúng loại chẩn đoán, cần kết hợp broker công cụ hoặc quy trình thu thập được kiểm soát, admission/security policy, audit và thiết kế service account/namespace. Với truy cập tạm thời, phải ghi rõ **ai, incident nào, Pod UID nào, thời điểm và vì sao**.

Trước khi dùng quyền hiện tại, kiểm tra:

```bash
kubectl auth can-i get pods -n shop
kubectl auth can-i get pods/log -n shop
kubectl auth can-i create pods/exec -n shop
kubectl auth can-i update pods/ephemeralcontainers -n shop
kubectl auth can-i create pods/portforward -n shop
```

`kubectl auth can-i` cho biết kết quả authorization theo danh tính/context hiện tại; quyền ở backend log/metric/tracing, quyền mạng và filesystem là **các lớp kiểm soát riêng**. Không dùng impersonation trừ khi danh tính thực sự có quyền impersonate và hoạt động đã được phê duyệt. Những thao tác `exec`/debug/port-forward nên có mục tiêu điều tra cụ thể và thời gian tồn tại ngắn.

### 8.3. Audit và dữ liệu nhạy cảm trong evidence

Log có thể chứa PII, JFR ghi hoạt động runtime, heap dump có thể chứa cả token và dữ liệu người dùng đang nằm trong object. Vì vậy áp dụng nguyên tắc **data minimization**: thu đúng Pod/khoảng thời gian, lọc dữ liệu không cần thiết, mã hóa khi lưu/truyền, kiểm soát người tải xuống, ghi audit, xác định retention và xóa bản tạm theo quy trình. Không lưu heap dump vào Git hoặc gửi qua chat công khai. Nếu dữ liệu chẩn đoán chứa credential bị lộ, cần quy trình thông báo và rotate phù hợp.

## 9. Runbook điều tra Java service chậm hoặc restart

Runbook này giả định có quyền quan sát namespace `shop`; các bước dùng JVM diagnostic yêu cầu quyền bổ sung và phê duyệt riêng. Mục tiêu là **thu bằng chứng đủ để quyết định**, không phải thu càng nhiều càng tốt.

### Bước 1 — Chốt tác động và phạm vi

Ghi thời điểm UTC, endpoint bị lỗi, tỷ lệ request lỗi, p95/p99 latency, số Pod/zone, image digest và thời điểm rollout/HPA. Nếu sự cố đang lan rộng, ưu tiên ổn định lưu lượng bằng quy trình incident của đội vận hành; việc thu dump không được chặn hành động giảm ảnh hưởng tới người dùng.

### Bước 2 — Kiểm tra Kubernetes trước JVM

```bash
kubectl config current-context
kubectl -n shop get deployment catalog -o wide
kubectl -n shop get pods -l app=catalog -o wide
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl -n shop get hpa
kubectl -n shop top pod --containers
```

Kiểm tra `desired`/`updated`/`availableReplicas`, Pod restarts, reason, node pressure, CPU/memory requests và limits. `Pending`, `ImagePullBackOff`, failed readiness và Service không có endpoint khỏe có thể giải thích lỗi mà **không cần** vào JVM.

### Bước 3 — Thu log và nối với trace

Đọc log hiện tại/`--previous` ở đúng Pod, chọn trace ID đại diện cho một request lỗi, đọc span downstream và log ứng dụng cùng khoảng thời gian. Tìm error class, duration, retry storm, timeout hoặc tình trạng pool, nhưng tránh quy kết nguyên nhân chỉ từ tên exception. Nếu log tập trung hoặc trace backend không có dữ liệu, ghi nhận **khoảng trống bằng chứng**, không giả định không có lỗi.

### Bước 4 — Đặt và kiểm tra giả thuyết bằng metric

| Giả thuyết | Bằng chứng ưu tiên |
| --- | --- |
| Heap/GC gây latency | Heap after GC, pause time/count, allocation rate, JFR GC events nếu cần |
| CPU limit throttling | cgroup CPU usage, throttled periods, CPU limits, latency timeline |
| Hết connection/thread pool | Active/waiting queue, DB connections, thread states, trace waiting spans |
| Lỗi downstream | Trace dependency latency/status, retries, connection errors, metric dependency |
| Probe/restart không phù hợp | Pod events, startup/liveness failures, logs `--previous`, thời gian cold start |

Nếu metric và trace đã đủ chứng minh nguyên nhân, không cần JFR/heap dump. Nếu chưa, chuyển sang mức thu thập phù hợp theo bảng rủi ro ở mục 6.

### Bước 5 — Chẩn đoán JVM có chọn lọc và giữ bằng chứng

Xác nhận Pod UID/PID, JDK/tool, quyền và ngân sách tài nguyên. Ưu tiên `jcmd VM.flags`/`GC.heap_info` hoặc thread dump ngắn; JFR thu có thời hạn nếu cần xem hoạt động qua thời gian; heap dump là phương án rủi ro cao. Lưu output/file vào kho được phê duyệt, kèm thời điểm, hash, người thu, lý do và bảo vệ quyền đọc. Ghi rõ nếu capture thất bại vì image không có JDK hoặc RBAC, không dùng quyền rộng như đường tắt.

### Bước 6 — Xác minh xử lý và đóng incident

Sau khi thay đổi ứng dụng/JVM flags, requests/limits, DB pool hoặc rollout, kiểm tra Pod ready, restart rate, HPA behavior và **SLO người dùng** qua một khoảng thời gian đủ dài. So log/metric/trace trước–sau, ghi cấu hình/commit đã đổi, quyết định rollback và khoảng trống cần cải thiện (ví dụ chưa có GC metric, không thể nối log-trace hoặc thiếu quyền diagnostic hợp lệ).

## 10. Bốn tình huống chẩn đoán điển hình

### 10.1. Java `OutOfMemoryError` và Pod `OOMKilled` bị nhầm lẫn

Một Pod có limit 768Mi, JVM heap được đặt gần 700Mi, còn có metaspace, agent, direct buffers và thread stacks. Pod restart với `OOMKilled` dù metric heap trước đó trông chưa đầy. **Cách suy luận:** giới hạn cgroup áp cho tổng memory; JVM heap không phải tất cả. Kiểm tra `lastState.terminated.reason`, container working set/RSS, JVM flags, peak memory và log trước restart. Điều chỉnh heap/native headroom theo đo đạc, tìm leak/buffer không giới hạn; **không** chỉ tăng memory limit một cách mù quáng. Nếu cần dump, cân nhắc tái hiện trong staging vì process bị OOMKilled có thể không kịp ghi dump.

### 10.2. API chậm nhưng CPU Java thấp, GC bình thường

Trace cho thấy 1,5/1,8 giây nằm ở span gọi `inventory`, trong khi metric JVM heap/GC ổn. Thread dump có nhiều thread chờ socket hoặc connection pool. **Cách suy luận:** CPU thấp không chứng minh ứng dụng khỏe; nó có thể đang chờ downstream. Kiểm tra pool saturation, timeout, retry và lỗi service phụ thuộc; áp dụng timeout, bulkhead/backpressure theo thiết kế. Tăng HPA replica API khi DB/pool đã kẹt có thể làm tình hình nặng hơn.

### 10.3. CPU usage không cao nhưng latency tăng vì throttling

Pod có CPU limit thấp, mỗi request dùng CPU burst ngắn. Metric CPU trung bình có vẻ vừa phải nhưng `container_cpu_cfs_throttled_periods_total` tăng mạnh cùng p99 latency. **Cách suy luận:** CPU quota có thể cắt burst, khiến request xếp hàng. Đối chiếu CPU request/limit, cgroup metrics, tải node và JFR/profile; thử chỉnh limit/request hoặc scale có kiểm soát, kiểm tra SLO. Throttling metric đơn lẻ không đủ kết luận mọi latency là do CPU.

### 10.4. `CrashLoopBackOff` sau rollout Java

Sau cập nhật image, Pod mới fail liveness trước khi JVM/Spring khởi động xong; log trước restart báo thời gian warm-up và `kubectl describe` có probe failures. **Cách suy luận:** phân biệt lỗi khởi động thật với probe đặt quá gấp. Kiểm tra startupProbe, liveness/readiness, image/ConfigMap/Secret reference, memory và dependency. Sửa probe theo thời gian startup thực tế hoặc rollback nếu bản mới lỗi; không xóa health checks để che vấn đề hoặc sửa JVM flags không có bằng chứng.

## 11. Checklist và câu hỏi tự luyện

| Câu hỏi trước khi kết luận | Điều kiện nên có |
| --- | --- |
| Đã xác định Pod/container và thời điểm UTC chưa? | Cluster, namespace, Pod UID, image và khoảng thời gian rõ |
| Có log cũ khi restart không? | Kiểm tra `--previous`/central logs, biết giới hạn retention |
| Metric gồm cả ứng dụng, JVM và cgroup không? | Có request SLO, GC/heap/thread và CPU/memory container khi khả dụng |
| Trace có nối request xuyên service được không? | Biết trace/span ID, sampling và giới hạn instrumentation |
| Lỗi thực sự nằm trong JVM chưa? | Đã loại trừ scheduling, network, Service endpoint và downstream rõ ràng |
| Đã chọn công cụ theo mức rủi ro chưa? | Không lấy heap dump khi metric/log/trace đã đủ |
| Quyền thu thập có tối thiểu và được phê duyệt không? | Role đọc riêng, exec/debug chỉ khi cần, có audit/expiry |
| Evidence có thể chia sẻ an toàn không? | Loại bỏ PII/Secret, mã hóa, lưu đúng kho, có retention |
| Xử lý đã cải thiện trải nghiệm người dùng chưa? | So sánh SLO, logs, metrics và traces trước/sau |

### Câu hỏi thực hành

1. Pod trả `OOMKilled` nhưng log không có `OutOfMemoryError`. Điều này có mâu thuẫn không? Nêu ít nhất bốn vùng memory ngoài Java heap có thể góp phần vào container memory.
2. Khi Pod đã restart ba lần, `kubectl logs` và `kubectl logs --previous` cung cấp thông tin gì, và tại sao cần backend log tập trung để điều tra sự cố cũ?
3. Một trace cho thấy 90% thời gian chờ database. Nên đo gì tiếp theo trước khi chạy JFR hoặc heap dump? Vì sao tăng số replica có thể không giải quyết lỗi?
4. Metrics Server báo CPU thấp, nhưng request latency có spike. Phân biệt CPU throttling, GC pause và lock contention bằng những metric/bằng chứng nào?
5. `jcmd` không có trong image distroless. Nêu ba phương án thay thế và điều kiện quyền/bảo mật cho ephemeral debug container.
6. Quyền `get pods/log` khác quyền `create pods/exec` ở điểm nào? Vì sao RBAC không thể bảo đảm người có quyền `exec` chỉ được chạy `jcmd`?
7. Khi cần lấy heap dump trên production, bạn phải kiểm tra những rủi ro nào về dung lượng, latency, PII, encryption và retention?
8. Log của request có `trace_id` nhưng trace backend không tìm thấy. Có thể kết luận request không tồn tại không? Nêu vai trò của sampling, collector outage và context propagation.

### Tài liệu tham khảo

- [Kubernetes: Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/) — container stdout/stderr, logging pipeline và giới hạn lưu trữ.
- [Kubernetes: Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — Pod diagnostics, exec và ephemeral containers.
- [Kubernetes: Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests/limits, CPU và memory cgroup.
- [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — quyền trên resource và subresource.
- [OpenTelemetry Java Instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/) — Java agent, context propagation và telemetry.
- [Oracle JDK `jcmd` Reference](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html) — thread dump, JFR, heap và các lệnh chẩn đoán hỗ trợ theo JDK.

**Tiêu chí hoàn thành:** với một sự cố Java trên Kubernetes, người vận hành xác định được Pod và thời điểm bị ảnh hưởng, kết nối log–metric–trace với trạng thái container và JVM, chọn đúng mức chẩn đoán theo rủi ro, thu bằng chứng có quyền tối thiểu và chứng minh việc xử lý đã phục hồi SLO. Đích đến là **chẩn đoán có bằng chứng và an toàn**, không phải thực thi nhiều lệnh debug nhất có thể.
