# Ảnh hưởng CPU, luồng xử lý và thời gian khởi động tới lựa chọn requests hoặc limits

Khi triển khai ứng dụng Java lên Kubernetes, đặt `resources.requests.cpu: 250m` hoặc `resources.limits.cpu: "1"` không chỉ thay đổi một con số trong manifest. **CPU request** ảnh hưởng khả năng Pod được lập lịch và mức chia sẻ CPU khi node tranh chấp; **CPU limit** đặt trần sử dụng CPU theo cơ chế của kernel và có thể gây *CPU throttling*. Trong khi đó, JVM tự chọn số luồng GC/JIT và các thư viện Java có thể chọn kích thước thread pool theo số CPU chúng nhìn thấy. Những quyết định đó tác động tới throughput, p95/p99 latency và cả thời gian khởi động (*cold start*).

Bài thuộc chương **Ứng dụng Java** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Module trang bị cơ chế điều phối Kubernetes từ Pod, Deployment, Service tới networking, lưu trữ, scheduling, RBAC và autoscaling, với trọng tâm **trạng thái mong muốn** và **vận hành an toàn**. Trong bài này, ta dùng mô hình scheduler, cgroup, JVM và readiness để chọn request/limit có căn cứ, thử nghiệm khả năng scale và chẩn đoán sự cố Java dưới tải, thay vì sao chép một cấu hình CPU cố định cho mọi ứng dụng.

## 1. Hai quyết định khác nhau: request và limit

Kubernetes khai báo tài nguyên **cho từng container** trong Pod bằng `spec.containers[].resources`. Với CPU, đơn vị `1000m` (millicpu) tương đương **1 CPU** trong cách Kubernetes biểu diễn khả năng xử lý; `500m` là nửa CPU xét theo dung lượng sử dụng trung bình. Nó không nhất thiết là một nhân vật lý cố định hay một CPU được pin độc quyền.

| Thuộc tính | Cơ chế chính | Không có nghĩa là |
| --- | --- | --- |
| `requests.cpu` | Scheduler dùng tổng request để xét node có đủ **CPU allocatable chưa được yêu cầu**; ở runtime, request ảnh hưởng trọng số chia sẻ CPU khi có tranh chấp | CPU sẽ luôn rảnh đúng bằng request; container chỉ được chạy tối đa request; CPU vật lý được dành riêng trong mọi cấu hình |
| `limits.cpu` | Container bị giới hạn lượng CPU sử dụng theo thời gian bằng cgroup quota (thường qua CFS bandwidth control) | Container luôn được cấp đủ CPU bằng limit; giới hạn số Java thread; bảo đảm độ trễ thấp |
| Không đặt `limits.cpu` | Không có trần CPU kiểu quota ở mức container, nhưng vẫn chịu CPU thực có trên node và cơ chế chia sẻ/cgroup khác | Container được dùng CPU vô hạn hoặc không ảnh hưởng đến Pod khác |
| Không đặt `requests.cpu` | Scheduler có thể không tính CPU yêu cầu từ khai báo container; admission/LimitRange có thể cấp giá trị mặc định | Workload sẽ nhận CPU hợp lý hoặc HPA luôn tính được utilization |

Ví dụ:

```yaml
resources:
  requests:
    cpu: "750m"
    memory: "512Mi"
  limits:
    cpu: "2"
    memory: "1Gi"
```

Đây là đoạn nằm dưới **một container** trong Pod template, chưa phải manifest hoàn chỉnh. Scheduler tính **0,75 CPU** để đặt Pod; khi CPU sẵn có, container có thể sử dụng **tới khoảng 2 CPU** theo trần quota, dù request chỉ là 0,75. Nếu node đã bị nhiều Pod yêu cầu tài nguyên lấp đầy, Pod có thể `Pending` dù biểu đồ CPU thực tế của node lúc đó thấp. Đó là hành vi dự kiến: scheduler dựa chủ yếu trên **request/allocatable** để lập kế hoạch, không dùng riêng mức CPU utilization tức thời.

### Minh họa thời gian CPU và throttling

Giả sử container có `limits.cpu: 500m`, ứng dụng có nhiều luồng đang muốn dùng CPU. Về trực giác, quota cho phép container tiêu thụ trung bình khoảng **0,5 CPU-giây trong 1 giây thời gian thực**. Quota thường được thực thi theo các khoảng thời gian nhỏ, nên container có thể chạy nhanh trong một phần khoảng rồi bị tạm ngưng phần còn lại. Lúc này request tới ứng dụng phải **đợi** dù node có thể còn CPU nhàn rỗi.

```mermaid
flowchart LR
    A[Nhiều request HTTP đồng thời] --> B[Java worker threads]
    B --> C[JVM/JIT/GC cùng cần CPU]
    C --> D{Cgroup CPU quota còn?}
    D -->|Còn| E[Threads tiếp tục chạy]
    D -->|Hết| F[CPU throttling, chờ kỳ quota sau]
    F --> G[Response latency tăng, queue tích tụ]
    E --> H[Hoàn tất xử lý]
```

Trần CPU không làm JVM “chạy ít thread đi” một cách trực tiếp. Một process có thể có hàng trăm thread nhưng chỉ có một số thread đang *runnable* và cạnh tranh CPU. Nhiều runnable thread trên mức CPU có sẵn gây tranh chấp, chuyển ngữ cảnh và xếp hàng; quota thấp có thể khiến hiện tượng rõ hơn. Đặc biệt, **p99 latency** có thể xấu đi trước khi CPU usage trung bình trông đáng báo động.

### Một ngoại lệ phải biết: CPU Manager

Trong cluster dùng **CPU Manager `static` policy**, container thuộc Pod có QoS `Guaranteed` và yêu cầu **số CPU nguyên** phù hợp có thể được gán CPU độc quyền theo điều kiện của kubelet. Đây là cấu hình đặc biệt cho workload nhạy cảm CPU; không được suy ra từ một `requests.cpu: "1"` đơn lẻ. Để Pod có QoS `Guaranteed`, mọi container phải có cả request và limit cho **CPU và memory**, với request bằng limit cho từng loại. CPU pinning, NUMA và topology khi đó cần kiểm tra chính sách thực tế của node, không xem là cơ chế mặc định cho mọi Java Deployment.

## 2. Tại sao Java đặc biệt nhạy cảm với CPU mà container nhìn thấy?

Một ứng dụng Java gồm nhiều nguồn tiêu thụ CPU ngoài phần logic của request:

| Nguồn hoạt động | Tiêu thụ CPU khi nào? | Tác động tới sizing |
| --- | --- | --- |
| HTTP/request processing | Parse/serialize JSON, validation, mã hóa, nghiệp vụ, template | Phụ thuộc tải, concurrency và kích thước request |
| Garbage collection (GC) | Thu hồi vùng nhớ, scan object, concurrent/parallel work | Có thể tạo burst CPU và làm tăng pause hoặc độ trễ dưới quota thấp |
| JIT compiler | Phân tích và biên dịch hot methods khi warm-up | CPU tăng trong giai đoạn đầu hoặc khi tải thay đổi |
| Class loading/framework initialization | Quét class, dependency injection, proxy generation, reflection | Tăng CPU lúc startup, ảnh hưởng startup probe/readiness |
| Các thread pool | Executor, servlet workers, Kafka consumers, scheduler, ForkJoinPool, Netty event loops | Nhiều runnable thread cùng lúc có thể vượt khả năng CPU thực |
| TLS/compression/crypto | Handshake, nén, giải nén, ký/xác minh | Tăng CPU tại tầng giao tiếp ngay cả khi nghiệp vụ đơn giản |
| Logging và serialization | Format dữ liệu, ghi log, tracing | Có thể tạo nhiều CPU hơn dự kiến, nhất là lúc incident |

### `Runtime.availableProcessors()` và JVM container awareness

Các JDK hiện đại có cơ chế **container awareness** để đọc giới hạn cgroup và CPU set khi xác định số processor khả dụng cho JVM. Giá trị trả về bởi `Runtime.getRuntime().availableProcessors()` có thể ảnh hưởng tới:

- Số luồng GC hoặc luồng biên dịch JIT được JVM chọn theo ergonomics.
- Kích thước mặc định của một số executor, `ForkJoinPool.commonPool`, stream song song hoặc event-loop/worker pool của thư viện.
- Những thiết lập tự động theo số CPU ở framework, server, database client và job scheduler.

**Không giả định** mọi JDK 8/11/17/21 hoặc bản phân phối JVM áp dụng cùng một thuật toán cho CPU limit, CPU request, cgroup v1/v2 và cpuset. Mức hỗ trợ container đã thay đổi qua các bản JDK và các update; phiên bản JDK cũ có thể nhìn thấy CPU của host thay vì tài nguyên container, còn các bản mới có thể dựa trên các giới hạn cgroup khác nhau. Hãy kiểm tra **JDK build thật trong image đang chạy**, không chỉ số major version.

```java
public final class CpuView {
    public static void main(String[] args) {
        int processors = Runtime.getRuntime().availableProcessors();
        System.out.println("JVM availableProcessors=" + processors);
        System.out.println("ForkJoin common parallelism="
            + java.util.concurrent.ForkJoinPool.getCommonPoolParallelism());
    }
}
```

Đoạn Java chỉ minh họa: `availableProcessors()` là giá trị JVM dùng để đưa ra một số quyết định, **không phải chỉ số CPU utilization**, cũng không chứng minh ứng dụng có thể dùng bấy nhiêu CPU mà không bị throttling.

Khi cần đọc container awareness của JVM đang chạy, có thể dùng công cụ tương ứng image/JDK:

```bash
# Trong container có java và sử dụng JDK hỗ trợ cờ này:
java -XshowSettings:system -version

# Trên image JDK có jcmd và được phép attach tới process Java:
jcmd 1 VM.info
jcmd 1 VM.flags
```

`jcmd` thường **không có trong image JRE/distroless**, và PID của JVM không phải lúc nào cũng là `1`. `-XshowSettings:system` cũng phụ thuộc phiên bản; nếu không hỗ trợ, dùng cách quan sát khác. Không gắn debugger hay bật JVM diagnostics tốn CPU ngay lúc production đang quá tải nếu chưa đánh giá tác động.

### Có nên đặt `-XX:ActiveProcessorCount`?

Một số HotSpot JVM hỗ trợ `-XX:ActiveProcessorCount=N` để **ghi đè số processor mà JVM dùng cho các quyết định bên trong**, ví dụ:

```bash
# Minh họa khi đã đo và thật sự cần điều chỉnh ergonomics.
java -XX:ActiveProcessorCount=2 -jar app.jar
```

Cờ này **không tăng quota cgroup**. Khi `limits.cpu: 500m`, ép JVM nghĩ có 2 processor không cho process dùng được 2 CPU; nó có thể khiến GC/JIT hoặc thư viện tạo thêm concurrency và làm tăng tranh chấp. Ngược lại, ép xuống quá thấp có thể hạn chế parallelism dù container có headroom. Chỉ dùng sau khi đo thực tế, xác minh cờ của JDK và kiểm tra cả thành phần thư viện không tuân theo giá trị JVM.

## 3. Threads, concurrency và CPU: đừng đếm thread rồi chọn limit

Số luồng **không bằng** số CPU cần thiết. Một JVM với 200 thread có thể chỉ dùng 100m CPU nếu hầu hết thread chờ mạng; một JVM với 8 runnable thread có thể muốn 8 CPU khi tính toán số học liên tục. Vì vậy, khi sizing, phải phân biệt:

| Khái niệm | Câu hỏi đo lường | Ví dụ |
| --- | --- | --- |
| **Total threads** | JVM có bao nhiêu thread tồn tại? | 250 thread gồm scheduler, GC, HTTP và thread đang chờ |
| **Runnable threads** | Bao nhiêu thread đang cần CPU trong cùng thời điểm? | 12 runnable thread trên quota 2 CPU |
| **Blocked/waiting threads** | Có đang chờ lock, socket, database hay queue? | 180 thread chờ response từ DB |
| **Concurrency** | Có bao nhiêu request/task in-flight? | 100 HTTP requests đồng thời |
| **Throughput** | Mỗi giây hoàn thành bao nhiêu đơn vị công việc? | 800 requests/second |
| **Latency** | p50/p95/p99 và queue wait bao nhiêu? | p99 tăng lên 2 giây dưới tải |

Với ứng dụng I/O-bound, số kết nối đang mở có thể rất cao mà CPU thấp. Với workload CPU-bound như mã hóa, parsing nặng, image processing hoặc batch transform, thêm thread sau khi CPU đã bão hòa thường **không tăng throughput tương ứng**; đôi khi còn làm latency xấu hơn.

### Thread pool phải phù hợp loại workload

- **Servlet thread pool** (Tomcat/Jetty): quá nhiều worker đang xử lý CPU-bound khiến request tranh CPU; quá ít worker có thể làm hàng đợi tăng ngay cả khi CPU còn dư. Cần đo cả CPU, queue, active threads và latencies.
- **Netty/event loop hoặc reactive stack:** ít event loop không có nghĩa ít concurrency. Nếu chặn event loop bằng JDBC/blocking call hay xử lý CPU dài, một vài thread có thể gây tắc nghẽn lớn; cần tách blocking/CPU work đúng executor.
- **Executor và `CompletableFuture`:** pool mặc định có thể dựa trên `availableProcessors` hoặc cấu hình thư viện, nhưng không nên mặc định rằng mọi task sử dụng chung một pool.
- **Java virtual threads:** giúp biểu diễn nhiều tác vụ I/O đồng thời với chi phí thread thấp hơn ở những trường hợp phù hợp, **không tạo thêm CPU**; tác vụ CPU-bound vẫn cạnh tranh CPU thật và có thể gây throttling.
- **GC/compiler threads:** JVM tự chọn hoặc được cấu hình. Giảm/đổi thread GC/JIT không phải bước đầu tiên để chữa một request CPU quá thấp; phải xác định nguyên nhân bằng metrics và profiling.

```mermaid
flowchart TD
    A[p99 tăng khi tăng concurrent requests] --> B{CPU usage và throttling cao?}
    B -->|Có| C[Đo CPU request, limit, runnable threads, GC/JIT]
    C --> D[Thử tăng CPU headroom hoặc giảm CPU work]
    B -->|Không| E[Đo queue, thread pool, locks, downstream latency]
    E --> F[Thử tuning concurrency hoặc khắc phục dependency]
    D --> G[Load test lại throughput và p95/p99]
    F --> G
```

Đừng tự động nâng `maxThreads` từ 200 lên 1000 khi p99 đang xấu. Nếu CPU throttling là nguyên nhân, nhiều thread hơn có thể làm queue và lượng công việc đang dở phình ra. Nếu nguyên nhân là DB connection pool hoặc lock, tăng CPU limit có thể không cải thiện chút nào.

## 4. Thời gian khởi động Java là một loại tải CPU riêng

Java application thường có CPU profile theo thời gian **không đều**. Khi container vừa khởi động, JVM/classloader/framework, JIT, dependency injection, tạo connection, TLS, warm caches và đôi khi schema migration có thể cùng xuất hiện trước khi request đầu tiên tới. Sự kiện này chịu tác động của CPU request/limit theo cách khác với tải bình thường.

| Giai đoạn | Nguồn tiêu thụ CPU/thời gian | Rủi ro khi request/limit không phù hợp |
| --- | --- | --- |
| Image pull và tạo sandbox | Runtime, registry, volume, CNI | Không phải toàn bộ thời gian này là CPU của JVM; startup probe chưa bắt đầu khi container chưa chạy |
| JVM boot, class loading | JVM khởi tạo, nạp lớp, framework scan | Quota thấp hoặc node tranh CPU làm chậm khởi động |
| Warm-up/JIT | Biên dịch hot paths, caches, traffic đầu tiên | CPU burst có thể bị throttle; latency đầu tiên tăng dù Pod báo Ready |
| Kết nối phụ thuộc | DB migrations, DNS, authentication, secret store | Chậm do I/O, network hoặc dependency; tăng CPU không nhất thiết giải quyết |
| Steady state | Xử lý request, GC, background jobs | Chọn request/limit dựa trên load đại diện, không chỉ CPU lúc startup |
| Scale-out hoặc rolling update | Nhiều Pod mới khởi động gần nhau | Nhiều cold starts cùng tranh CPU; PDB/surge/capacity có thể làm rollout kéo dài |

Ví dụ một Pod có mức sử dụng bình thường `350m`, nhưng **10–30 giây đầu** có thể cần gần `1.5` CPU vì class loading/JIT. Đặt limit `500m` chỉ dựa trên steady-state CPU có thể kéo dài cold start đáng kể. Đặt request `100m` giúp Pod dễ scheduling nhưng không bảo đảm startup nhanh khi node đang đông. Ngược lại, đặt request `2` CPU cho mọi Pod để giải quyết một burst ngắn có thể làm cluster khó đặt Pod và tăng chi phí nhàn rỗi.

### Startup probe, readiness probe và liveness probe

Ba probe có mục tiêu khác nhau:

- **`startupProbe`**: cho ứng dụng có thời gian khởi động dài cơ hội hoàn thành khởi tạo; khi có startup probe, các kiểm tra liveness/readiness **chưa bắt đầu** trước khi startup probe thành công. Nếu startup probe thất bại quá ngưỡng, container có thể bị restart.
- **`readinessProbe`**: quyết định khi nào Pod được coi là sẵn sàng nhận traffic qua Service (với cơ chế EndpointSlice thông thường). Chỉ báo Ready khi ứng dụng xử lý được request theo hợp đồng của dịch vụ.
- **`livenessProbe`**: phát hiện tình trạng tiến trình cần restart vì không thể tự phục hồi. Probe quá gắt khi JVM khởi động/GC pause hoặc bị throttling có thể tạo **restart loop**, khiến recovery chậm hơn.

Ví dụ path của ứng dụng Spring Boot có **Spring Boot Actuator và Kubernetes probes được cấu hình**: `/actuator/health/liveness` và `/actuator/health/readiness`. Nếu ứng dụng không bật endpoints tương ứng hoặc đặt management port khác, hãy sửa path/port; không copy nguyên YAML này rồi mong mọi Java service có các URL đó.

```yaml
startupProbe:
  httpGet:
    path: /actuator/health/liveness
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 36
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Đoạn trên nằm dưới **một container**. `periodSeconds: 5` và `failureThreshold: 36` cho khoảng **180 giây thử startup** theo cách ước lượng; thời gian thực phụ thuộc lịch probe, timeout và các yếu tố khác. Đây **không** phải thời gian bảo vệ giai đoạn pull image hoặc scheduling trước khi container bắt đầu. Readiness không nên phụ thuộc quá mức vào một dịch vụ ngoài hệ thống nếu điều đó khiến mọi Pod đồng loạt `NotReady` khi downstream tạm lỗi; thiết kế health theo ý nghĩa nghiệp vụ, không chỉ sao chép framework mặc định.

### Cold start liên quan trực tiếp tới RollingUpdate và autoscaling

Khi Deployment rolling update với `maxSurge`, nhiều Pod có thể cold start đồng thời. Scheduler phải đặt được Pod mới theo **requests**, còn node cần CPU thật cho startup bursts. Nếu Pod mới không Ready, rollout bị kéo dài; nếu liveness giết Pod quá sớm, controller liên tục tạo lại mà không đạt trạng thái Available. Với HPA scale-out, sau khi tạo thêm Pod, chúng cũng cần thời gian khởi động trước khi chia tải.

Đối với Java, một phép đo capacity chỉ ở steady state dễ bỏ sót rủi ro lớn nhất lúc **triển khai phiên bản mới, hồi phục sau node failure hoặc tăng tải đột ngột**. Nên thử ít nhất cả cold start đơn lẻ lẫn nhiều Pod khởi động đồng thời trên node có tải nền đại diện.

## 5. Phương pháp chọn CPU requests và limits bằng số liệu

Không có một giá trị CPU chuẩn cho mọi Spring Boot, Quarkus, Micronaut hay Java batch. Quyết định tốt cần dữ liệu về **tải, concurrency, latency, throttling, startup và capacity của node**. Một quy trình đề xuất:

### Bước 1 — Xác định mục tiêu và mẫu tải

Đặt workload loại nào: HTTP latency-sensitive, message consumer, batch CPU-bound, job ngắn, hoặc service nhiều I/O. Ghi mục tiêu p95/p99 response time, throughput, SLO và thời gian Pod phải Ready sau deploy. Tải thử cần phản ánh kích thước payload, phân bố request, spike, kết nối database, TLS, logging, GC và cấu hình môi trường thật.

Ví dụ đối với `order-api`:

| Chỉ số | Giả định đo trong load test đại diện |
| --- | ---: |
| CPU trung bình mỗi Pod ở tải mục tiêu | `350m` |
| CPU p95 mỗi Pod theo cửa sổ đo đã chọn | `650m` |
| CPU burst ở cold start/JIT | Khoảng `1.6` CPU trong một số giai đoạn |
| Độ trễ p99 mục tiêu | Không quá `300ms` ở tải kiểm thử |
| Thời gian đạt Ready mục tiêu | Không quá `90s` trong điều kiện đã định |

Những số liệu này **chỉ để minh họa phương pháp**, không phải benchmark chuẩn cho Java. CPU p95 phụ thuộc cửa sổ lấy mẫu (15 giây, 1 phút, 5 phút) và số replica; chỉ nhìn CPU trung bình 5 phút có thể che đi burst ngắn hoặc throttling.

### Bước 2 — Chọn request theo steady-state và áp lực scheduling

Với ví dụ trên, có thể **thử nghiệm ban đầu** `requests.cpu: 750m` để chứa mức p95 quan sát và một phần headroom. Sau đó đánh giá khả năng xếp Pod lên node, ảnh hưởng của HPA và mức cạnh tranh khi nhiều Pod cùng tải. Đây **không phải công thức request = p95 + 15% áp dụng mọi nơi**. Nếu số replica dao động lớn, node có ít tài nguyên hoặc workload cần response time rất ổn định, có thể cần request cao hơn, điều chỉnh số replica hoặc cách phân bố Pod thay vì chỉ thay một con số.

Scheduler xét tổng request của các Pod hiện có so với **node allocatable**. Nếu mỗi Pod xin `750m`, bốn Pod đã chiếm `3` CPU request trong bài toán scheduling, chưa tính DaemonSet và workload khác. Nhưng khi cả bốn cùng cold start cần ~`1.6` CPU, nhu cầu tức thời có thể **vượt tổng request** và tranh chấp trên node. Vì thế phải thử capacity theo trường hợp xấu, nhất là khi node autoscaler chưa tạo node kịp.

### Bước 3 — Quyết định có đặt CPU limit hay không

Có ba lựa chọn cần thử dưới **chính sách cluster**:

| Lựa chọn | Lợi ích | Cái giá/rủi ro |
| --- | --- | --- |
| Request tương đối thực tế, **không đặt CPU limit** | Cho phép JVM dùng CPU nhàn rỗi để vượt qua burst và JIT/GC nhanh hơn; có thể giảm throttling | Có thể gây ảnh hưởng workload khác khi node quá tải; phải có request, capacity, giám sát và chính sách phù hợp |
| Request thực tế, limit cao hơn request | Giới hạn tối đa một Pod có thể chiếm CPU; vẫn có headroom khi không bị throttle | Nếu burst vượt limit, vẫn có thể gặp p99 spike, startup lâu và queue tích tụ |
| Request bằng limit | Trần CPU rõ ràng và đơn giản để quản lý | Dễ throttle ngay khi nhu cầu burst vượt mức; muốn bảo đảm QoS Guaranteed còn phải xét memory và mọi container |

Trong ví dụ này có thể bắt đầu kiểm thử `requests.cpu: 750m`, `limits.cpu: "2"`, rồi so với biến thể **không có CPU limit** trong cùng tải và capacity. Nếu một Pod bình thường dùng `350m`, burst `1.6` CPU và limit `2`, headroom có vẻ hợp lý; nhưng thực tế phải đo lại **throttling, p99 latency, GC, startup time và tác động lên các Pod khác**. Trần CPU không nên được chọn chỉ bằng tỉ lệ cố định 2x/3x request.

**Chính sách có thể can thiệp:** `LimitRange` của namespace có thể chèn request/limit mặc định, `ResourceQuota` có thể yêu cầu khai báo hoặc giới hạn tổng tài nguyên. Vì vậy, sau khi apply cần đọc **Pod spec thực tế** để xác nhận admission không thay đổi các giá trị được dự tính.

### Bước 4 — Đánh giá biến thể bằng load test và canary

Nên chạy ít nhất các ca sau, với cùng image, data set và phiên bản JVM:

1. Tải steady state ở mức bình thường và mức mục tiêu cao: throughput, CPU usage, p95/p99, GC pauses, memory, active threads, queue depth.
2. Burst traffic ngắn: mức CPU tức thời, throttling periods, biến động latency, error và retry.
3. Cold start một Pod và nhiều Pod song song: `containerStarted` tới `Ready`, CPU/JIT/GC, success của probes.
4. Node contention: chạy với các Pod khác sử dụng CPU như môi trường thật, không chỉ test trên node rảnh.
5. HPA scale-out và rolling update: thời gian replica mới Ready, PDB, maxSurge, scheduling, SLO.
6. Một Pod bị lỗi/evicted: các Pod còn lại chịu tải được không và Pod mới có hồi phục đúng thời gian không?

### Bước 5 — Tối ưu đồng thời request, replicas, pools và thuật toán

Nếu p99 vượt SLO, hãy xác định nút thắt trước khi tăng tài nguyên. Có thể cần giảm CPU work trên mỗi request, cache đúng chỗ, sửa query N+1, đổi serialization, khắc phục lock hoặc tối ưu pool. Khi tăng số replica, tổng CPU capacity tăng nhưng cũng tăng số JVM, bộ nhớ, connection tới DB và cold starts. **Thêm replicas không tự giảm CPU quota của từng Pod**, và một downstream giới hạn connections có thể thành bottleneck mới.

## 6. Ví dụ Deployment Java và HPA đi cùng nhau

Manifest dưới đây là **ví dụ hoàn chỉnh về resource sizing** cho `order-api` HTTP trong namespace đã tồn tại `shop`. Thay image, port, đường health và resource bằng giá trị đã đo, không triển khai nguyên trạng lên production. Các probes giả định ứng dụng có Actuator Kubernetes health probes như phần trước.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: shop
  labels:
    app: order-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: order-api
          image: registry.example.invalid/order-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "750m"
              memory: "512Mi"
            limits:
              cpu: "2"
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: order-api
  namespace: shop
spec:
  selector:
    app: order-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

`registry.example.invalid` là placeholder để tránh vô tình trỏ tới image thật. Container image còn cần JVM/app cụ thể, readiness probe thực và cấu hình Spring Boot health groups. **Memory request/limit** được đặt minh họa vì Java còn dùng heap, metaspace, thread stacks và native buffers; memory limit thấp có thể dẫn tới OOMKilled, một loại sự cố **khác CPU throttling**. Tính memory đầy đủ theo workload thực tế, không suy từ CPU request.

Ví dụ HPA dựa trên **CPU utilization**:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: order-api
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-api
  minReplicas: 3
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
```

HPA có thể ghi đè `spec.replicas` của Deployment. Khi dùng HPA, đừng để pipeline GitOps liên tục ép `replicas: 3` trở lại mà không có chính sách ownership tương ứng. `metrics-server` hoặc pipeline metrics phù hợp phải hoạt động để HPA có số liệu. Target CPU utilization được tính **theo CPU request** của Pod/container, không theo limit: với request `750m`, mục tiêu `70%` tương ứng mức CPU dùng trung bình khoảng `525m` mỗi Pod, trước các điều chỉnh điều khiển của HPA. Nếu request quá thấp, HPA có thể scale sớm; quá cao có thể scale chậm hoặc khiến Pod Pending vì thiếu capacity.

**Cold start và HPA:** HPA có logic xử lý metric bị thiếu hoặc Pod chưa Ready; các khoảng khởi tạo và cách dùng CPU metric phụ thuộc cấu hình controller. Vì vậy không khẳng định mọi CPU burst khi Pod vừa start sẽ khiến HPA tăng replica lập tức, cũng không dựa vào HPA để cứu một ứng dụng có startup probe/liveness sai. Khi muốn autoscale theo business load sớm hơn, có thể nghiên cứu RPS, queue length hoặc custom/external metrics với pipeline đáng tin cậy, kết hợp đúng startup behavior.

## 7. Quan sát CPU, throttling và thời gian khởi động

`kubectl top` là phép kiểm tra ban đầu hữu ích nếu cluster có Metrics Server, nhưng không đủ để giải thích latency ngắn hạn hoặc CPU throttling. Cần kết hợp metrics ở mức container, JVM và nghiệp vụ.

```bash
# Quan sát trạng thái và resource đã được API server chấp nhận.
kubectl -n shop get deployment order-api -o yaml
kubectl -n shop get pods -l app=order-api -o wide
kubectl -n shop describe pods -l app=order-api
kubectl -n shop top pods --containers
kubectl -n shop get hpa
kubectl -n shop describe hpa order-api
kubectl -n shop get events --sort-by=.lastTimestamp

# Timestamps giúp so sánh startup log với trạng thái probe/rollout.
kubectl -n shop logs deployment/order-api --timestamps --since=30m
kubectl -n shop rollout status deployment/order-api --timeout=120s
```

Lệnh đọc `get ... -o yaml` có thể chứa môi trường/config nhạy cảm qua metadata hoặc một số trường, nên không sao chép nguyên đầu ra lên ticket công khai. `rollout status` có thể hết timeout do Pod chưa Ready, PDB/scheduling/volume hoặc ứng dụng lỗi; timeout không tự chứng minh CPU limit là nguyên nhân.

### Prometheus và cgroup: đọc đúng loại metric

Nếu pipeline có cAdvisor/kubelet metrics được cấu hình, có thể xem các metric sau (tên nhãn và sự hiện diện thay đổi theo phiên bản/stack):

| Metric | Ý nghĩa | Lưu ý diễn giải |
| --- | --- | --- |
| `container_cpu_usage_seconds_total` | CPU time container tiêu thụ tích lũy | Dùng `rate()` để ra tốc độ tiêu thụ CPU, không so trực tiếp counter với request |
| `container_cpu_cfs_periods_total` | Số kỳ CPU quota được ghi nhận | Có thể không có hoặc khác theo cgroup/exporter; phải xác minh stack |
| `container_cpu_cfs_throttled_periods_total` | Số kỳ có throttling | Tỷ lệ kỳ bị throttle **không phải** phần trăm CPU time đã mất |
| `container_cpu_cfs_throttled_seconds_total` | Thời gian throttling cộng dồn theo cách exporter thu thập | Không đồng nhất trực tiếp với latency từng request hoặc CPU-seconds thiếu |
| JVM metrics (GC, threads, CPU, uptime) | Tần suất/pause GC, thread count, process CPU và warm-up | Tên metric phụ thuộc Micrometer/JMX/OpenTelemetry và cấu hình export |
| HTTP/queue metrics | p95/p99 latency, RPS, active requests, queue wait/depth | Cần liên hệ với CPU và downstream để tìm nguyên nhân |

Ví dụ PromQL **chỉ để minh họa** trong stack có các series tương ứng:

```promql
sum by (pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="shop",container="order-api"}[5m])
)
```

Đầu ra có đơn vị gần với **số CPU** sử dụng trung bình theo cửa sổ 5 phút: giá trị `0.75` xấp xỉ `750m` CPU. Với các burst 5–10 giây, cửa sổ 5 phút có thể làm mượt số liệu; cần thêm cửa sổ ngắn, tracing và latency histogram để thấy biến động.

```promql
sum by (pod) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="shop",container="order-api"}[5m])
)
/
clamp_min(
  sum by (pod) (
    rate(container_cpu_cfs_periods_total{
      namespace="shop",container="order-api"}[5m])
  ),
  1e-9
)
```

Đây là **tỷ lệ kỳ có throttling**, không phải CPU utilization và không đo trực tiếp bao nhiêu millisecond request đã mất. Một container nhiều thread có thể ghi nhận throttled time theo cách khiến so sánh với wall-clock không trực giác. Trên cgroup v2, CPU quota và thống kê có thể xem qua `cpu.max`, `cpu.stat` (ví dụ `nr_periods`, `nr_throttled`) ở đường cgroup thực tế; đường file phụ thuộc container runtime/cgroup namespace và quyền trên node. Không cố suy luận quota từ một cgroup path đoán trước.

### Theo dõi startup như một SLI độc lập

Nên định nghĩa thời gian khởi động từ **container Started** tới **Pod Ready** và đo thêm từ lúc Pod được tạo tới lúc Ready nếu muốn bao gồm scheduling, image pull, mount và network setup. Hai đại lượng khác nhau và có nguyên nhân khác nhau. Từ log ứng dụng, có thể đánh dấu JVM main start, framework initialization complete, migration complete, readiness enabled và thời điểm xử lý request đầu tiên.

Ví dụ quan sát trạng thái Pod:

```bash
kubectl -n shop get pods -l app=order-api \
  -o custom-columns=NAME:.metadata.name,PHASE:.status.phase,START:.status.startTime,NODE:.spec.nodeName

kubectl -n shop get pod <pod-name> \
  -o jsonpath='{.status.containerStatuses[0].state}{"\n"}{.status.conditions}{"\n"}'
```

`<pod-name>` là placeholder. `status.startTime` không phải lúc JVM bắt đầu chạy; muốn đo chính xác phải xem container state timestamps, readiness transition (qua events/telemetry) và ứng dụng. Nếu startup không ổn định, cần phân tách *image pull delay*, scheduling delay, CPU throttling, JIT warmup, DB migration và probe timeout.

## 8. CPU limit ảnh hưởng tới GC, JIT và tail latency như thế nào?

### Trường hợp GC/JIT cần CPU đồng thời với request threads

Khi JVM phải thực hiện GC hoặc JIT compilation trong lúc request vẫn đang chạy, tất cả cùng chia ngân sách CPU của container. Nếu container chạm trần quota, một số công việc bị chờ, khiến response time tăng ngay cả khi lượng request/second không đổi. Với concurrent GC, các luồng nền cũng cần CPU để theo kịp tốc độ cấp phát; thiếu CPU có thể làm hiệu quả thu gom giảm và tăng pause/pressure. Đó là lý do nên theo dõi cả **GC pause, allocation rate, CPU throttling và p99 latency**, thay vì chỉ `heap_used`.

**Không nhầm hai lỗi:** `OOMKilled` là kernel chấm dứt container vì memory limit/áp lực bộ nhớ theo điều kiện cụ thể; `CPU throttling` thông thường chỉ làm chậm CPU work, không trực tiếp giết container. Tuy nhiên, nếu throttling kéo dài làm probe timeout, kubelet **có thể restart container qua liveness/startup failure**, tạo biểu hiện như ứng dụng tự crash. Đây là quan hệ gián tiếp cần nhận biết trong `describe pod` và events.

### Vì sao trung bình CPU thấp vẫn có p99 cao?

Một ví dụ: CPU usage trung bình 5 phút là `0.4` CPU, limit là `0.5`, nhưng một burst 2 giây cần 2 CPU. Trong burst, quota ép workload chờ; sau đó 4 phút còn lại rảnh nên biểu đồ CPU trung bình thấp. Request đến đúng lúc burst vẫn gặp latency lớn. Vì vậy, **CPU usage thấp không phủ nhận throttling**, đặc biệt khi sampling window quá dài. Ngược lại, throttling xuất hiện không luôn đồng nghĩa nguyên nhân duy nhất của p99; cần so thời điểm với queue, downstream, GC và tracing.

Để kết luận, chạy **thử nghiệm A/B** với cùng tải và replica: giữ `requests.cpu` cố định, tăng hoặc bỏ `limits.cpu` theo chính sách node, sau đó so p99, throughput, throttled periods, GC và startup duration. Nếu cải thiện rõ rệt mà không gây ảnh hưởng Pod khác, trần CPU thấp có cơ sở là một nút thắt. Nếu không, tìm nguyên nhân thread contention, I/O hoặc dependency thay vì tiếp tục tăng limit.

## 9. Quan hệ với scheduler, HPA, PDB và vận hành an toàn

Sự lựa chọn CPU cho JVM không tồn tại độc lập với hệ thống điều phối:

| Thành phần Kubernetes | Liên hệ với CPU sizing Java | Điều cần kiểm tra |
| --- | --- | --- |
| **Scheduler** | Dựa vào request để đặt Pod; request quá cao khiến Pending dù node có CPU rảnh tức thời | `FailedScheduling`, node allocatable, requests của Pod, taint/affinity/topology |
| **HPA** | CPU utilization theo request, hoạt động qua metrics/controller | Requests hiện hành, target utilization, CPU startup, scaling events |
| **Cluster Autoscaler/Karpenter hoặc công cụ node scaling** | Pod Pending do requests/capacity có thể kích hoạt thay đổi node theo thiết kế | Thời gian bổ sung node, IP/zone/capacity, quota cloud, limits nhóm node |
| **PDB và drain** | Khi node bảo trì, Pod thay thế phải Ready trước khi ngân sách eviction phục hồi | Số replica khỏe, cold start duration, readiness, scheduling |
| **Deployment RollingUpdate** | `maxSurge` có thể tạo nhiều JVM khởi động đồng thời; `maxUnavailable` ảnh hưởng availability | Headroom CPU/node, rollout status, các Pod mới/throttle |
| **LimitRange/ResourceQuota** | Có thể áp default hoặc chặn Pod ngoài chính sách tài nguyên | Resource spec thực sau admission, quota/LimitRange và events |

Một hệ thống có `maxUnavailable: 0` vẫn có thể rollout chậm nếu các Pod mới đều cold start lâu. Một PDB bảo vệ đủ replica cũng có thể làm `kubectl drain` chờ khi Pod thay thế bị throttle và chưa Ready. Nâng `limits.cpu` riêng lẻ không chữa được tất cả nếu **số CPU thật trên các node** không đủ cho nhiều Pod khởi động đồng thời.

### Request, HPA và capacity phải được xem cùng nhau

Ví dụ HPA target 70%, Pod request `750m`; khi mỗi Pod dùng trung bình `650m`, mức utilization ~87%, HPA có thể muốn tăng replicas nếu metric và các điều kiện khác cho phép. Tuy nhiên, mỗi replica mới lại yêu cầu scheduler bố trí `750m` và trải qua cold start. Nếu cluster gần đầy và node autoscaler cần vài phút, request thực có thể dồn vào Pod cũ trong lúc Pod mới Pending. Kế hoạch capacity phải tính **thời gian tăng năng lực**, không chỉ maxReplicas.

Trong tình huống latency-sensitive, muốn giữ p99 trước spike, có thể cần `minReplicas` đủ lớn, headroom node, điều chỉnh HPA behavior hoặc autoscale theo tín hiệu sớm hơn. Nhưng duy trì Pod nhàn rỗi có chi phí; lựa chọn phải gắn với SLO, traffic và budget chứ không theo cảm tính.

## 10. Tình huống thực hành

### Tình huống A — Startup Java chậm sau khi giảm CPU limit

**Bối cảnh:** Spring Boot service thường Ready sau 25 giây. Sau khi giảm `limits.cpu` từ `2` xuống `500m`, Pod mất hơn 120 giây mới Ready. `kubectl top` trong steady state vẫn khoảng `300m`, nhưng rollout timeout và container thỉnh thoảng bị restart.

**Phân tích:** Startup có burst class loading/JIT/initialization vượt `500m`, gây quota throttling, kéo dài startup. Probe quá gắt có thể giết JVM trước khi nó hoàn tất. Số CPU trung bình sau khi Ready **không đại diện** nhu cầu cold start.

**Hướng xử lý:** So sánh timeline startup, metric throttling, JVM logs/GC và probe events. Thử tăng limit hoặc bỏ CPU limit theo chính sách, bảo đảm request/headroom và điều chỉnh startupProbe dựa trên đo thực. Sau đó kiểm thử nhiều Pod khởi động đồng thời, không chỉ một Pod trên node rảnh.

### Tình huống B — Rất nhiều thread nhưng CPU không cao

**Bối cảnh:** Java service có hơn 400 thread, p99 tăng và request queue dài. CPU chỉ dùng ~`200m` trên limit `2` CPU, không có throttling đáng kể. Nhiều thread trong thread dump đang chờ `SocketRead` hoặc lock.

**Phân tích:** Nút thắt có thể là database, network, external API, pool connection hoặc lock contention; số thread lớn **không chứng minh thiếu CPU**. Thêm CPU limit có thể không giảm được latency.

**Hướng xử lý:** Phân tích thread states, connection pool, downstream traces, queue metrics và số lượng connection. Sửa dependency/timeout/retry hoặc pool sizing theo chứng cứ. Load test lại sau khi sửa, chỉ tăng CPU khi đo thấy CPU bottleneck.

### Tình huống C — Request quá thấp làm HPA tăng replica nhưng node quá tải

**Bối cảnh:** Deployment có `requests.cpu: 100m`, `limits.cpu: "2"`, HPA target 70%. Một Pod thường dùng `400m`. HPA quan sát utilization cao và tăng replicas nhanh; scheduler dễ đặt nhiều Pod vì request nhỏ, nhưng khi tăng tải chúng tranh chấp CPU trên node và p99 vẫn xấu.

**Phân tích:** Request không phản ánh tài nguyên phục vụ steady state, làm kế hoạch scheduling/scale thiếu thực tế. HPA tăng số Pod không đồng nghĩa thêm CPU thật; khi nhiều Pod có limit cao cùng burst trên node, tổng nhu cầu có thể vượt năng lực node.

**Hướng xử lý:** Đo CPU theo tải đại diện, nâng request có căn cứ, kiểm tra node allocatable và autoscaler, đặt mục tiêu HPA mới phù hợp, kiểm thử scale-out với cold starts. Theo dõi tác động tới scheduling và chi phí sau thay đổi.

### Tình huống D — Liveness timeout do throttling, không phải JVM chết

**Bối cảnh:** Ở thời điểm traffic spike, Pod thường báo `Unhealthy` vì liveness probe timeout, sau đó restart. JVM không có exception trước đó; chart cho thấy quota throttling tăng đúng giai đoạn.

**Phân tích:** Khi CPU bị throttle, ứng dụng có thể phản hồi probe chậm, khiến kubelet đánh giá liveness sai. Restart làm mất warm caches/JIT state, làm cold start nặng hơn và tạo vòng lặp lỗi.

**Hướng xử lý:** Xác nhận probe target và timeout, metrics CPU/GC/JFR, tránh liveness phụ thuộc downstream, cấp đủ CPU headroom và startupProbe phù hợp. Thử dưới tải thực và xác minh readiness không đưa Pod nhận traffic trước khi sẵn sàng.

### Tình huống E — `availableProcessors()` khác mong đợi giữa hai JDK image

**Bối cảnh:** Cùng Deployment `requests.cpu: 750m` và `limits.cpu: "2"`, image JDK cũ tạo nhiều compiler/worker threads hơn image JDK mới; hành vi GC và startup khác nhau dù CPU quota không đổi.

**Phân tích:** JVM/container awareness và các tùy chọn ergonomics thay đổi giữa bản JDK và build; thư viện cũng có thể tính default thread count dựa trên `availableProcessors()`. Khác biệt không nhất thiết là lỗi kubelet hoặc HPA.

**Hướng xử lý:** Ghi chính xác vendor/build JDK, đọc container metrics, `availableProcessors`, JVM flags và thread counts. Thử cùng image/traffic, quyết định có cần cấu hình pool hay `ActiveProcessorCount` sau khi có dữ liệu. Không ép giá trị processor lớn hơn quota để “bù CPU”.

## 11. Checklist trước khi triển khai production

| Hạng mục | Tiêu chí đạt |
| --- | --- |
| Tải mẫu | Có load test đại diện steady state, peak/burst, đồng thời và cold start |
| CPU request | Phù hợp CPU usage, áp lực tranh chấp CPU trên node, scheduler và khả năng scale-out |
| CPU limit | Có lý do đặt hoặc không đặt; p99/GC/startup đã được thử với throttling thực tế |
| JVM | Ghi vendor/build JDK, container awareness, `availableProcessors`, GC/JIT và worker-pool settings |
| Probes | `startupProbe`, `readinessProbe`, `livenessProbe` phản ánh hợp đồng ứng dụng và không tạo restart loop |
| Memory | Heap/native/thread stacks/GC đã được tính riêng để tránh OOM, không suy từ CPU |
| HPA | CPU utilization target hiểu theo request; metrics pipeline và scale behavior hoạt động |
| Node capacity | Đủ chỗ cho surge, canary, bảo trì node và nhiều Pod cold start đồng thời |
| Điều phối | RollingUpdate/PDB/topology, Service readiness và scheduler vẫn đạt SLO |
| Observability | Có CPU usage, throttling, p95/p99, GC, threads, startup duration và lỗi ứng dụng |
| Thay đổi | Có baseline, manifest revision, canary, rollback và người chịu trách nhiệm khi SLO giảm |

### Các ngộ nhận cần tránh

- **“CPU request 500m bảo đảm luôn có 500m CPU rảnh.”** Request là tín hiệu scheduler/chia CPU khi tranh chấp, không phải quyền sở hữu CPU vật lý cố định.
- **“CPU limit 1 nghĩa là JVM chỉ tạo một thread.”** JVM có thể có rất nhiều thread; quota chỉ giới hạn CPU time được tiêu thụ.
- **“Thấy CPU trung bình 300m thì đặt limit 300m là đủ.”** Burst, GC/JIT và cold start có thể cần CPU cao trong thời gian ngắn.
- **“Không đặt CPU limit thì Pod được dùng CPU vô hạn.”** Pod vẫn bị giới hạn bởi CPU node, cạnh tranh và policy tài nguyên.
- **“Tăng thread pool sẽ tăng throughput.”** Nếu CPU-bound hoặc throttled, nhiều thread hơn có thể làm latency tệ hơn.
- **“Tăng CPU limit sẽ chữa mọi p99 spike.”** Queue, lock, I/O, DB, GC và network có thể là nguyên nhân thực.
- **“Pod Running nghĩa là sẵn sàng nhận request.”** Readiness, EndpointSlice và ứng dụng mới quyết định khả năng phục vụ.
- **“HPA target 70% nghĩa là 70% của CPU limit.”** Với CPU resource metric utilization, mẫu số là request.
- **“Mọi JDK đọc cgroup giống nhau.”** Phải kiểm tra build và phiên bản JVM, nhất là khi đổi image.

### Câu hỏi tự kiểm tra

1. `requests.cpu: 750m` và `limits.cpu: "2"` ảnh hưởng khác nhau thế nào tới scheduling và thời gian CPU thực tế?
2. Vì sao một Java container có CPU usage trung bình thấp vẫn có p99 latency cao do throttling?
3. Khác biệt giữa tổng số thread, runnable threads và số CPU mà JVM có thể sử dụng là gì?
4. `Runtime.availableProcessors()` ảnh hưởng những quyết định mặc định nào của JVM/framework? Vì sao cần xác minh JDK build?
5. Khi Pod Java khởi động chậm, cần tách yếu tố image pull, scheduling, JVM/JIT, DB và probe như thế nào?
6. `startupProbe` bảo vệ gì và vì sao `livenessProbe` quá nghiêm ngặt có thể gây restart loop?
7. Nếu HPA target CPU utilization 70% và request 750m, mức sử dụng CPU trung bình nào gần tương ứng với target?
8. Tại sao tăng CPU request có thể khiến Pod Pending dù node chưa dùng hết CPU tức thời?
9. Khi nào nên thử bỏ CPU limit, và những rủi ro noisy-neighbor nào phải theo dõi?
10. Với Deployment Java có nhiều Pod cold start đồng thời trong rolling update, vì sao chỉ load test steady state là chưa đủ?

### Tài liệu tham khảo chính thức

- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): request, limit, scheduler và CPU throttling.
- [Kubernetes — CPU Management Policies](https://kubernetes.io/docs/tasks/administer-cluster/cpu-management-policies/): CPU Manager, static policy và điều kiện CPU độc quyền.
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): cách probe ảnh hưởng vòng đời container/Pod.
- [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): CPU utilization theo request và xử lý metric của Pod chưa sẵn sàng.
- [Kubernetes — Assign CPU Resources to Containers and Pods](https://kubernetes.io/docs/tasks/configure-pod-container/assign-cpu-resource/): thử nghiệm request/limit và quan sát CPU.
- [OpenJDK — JEP 8146115: Improve Docker Container Detection and Resource Configuration Usage](https://openjdk.org/jeps/8146115): bối cảnh container awareness của HotSpot.
- [OpenJDK — JEP 444: Virtual Threads](https://openjdk.org/jeps/444): tính chất concurrency của virtual threads, không đồng nghĩa tăng năng lực CPU.
- [Spring Boot — Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes): Actuator liveness và readiness dành cho Kubernetes.
