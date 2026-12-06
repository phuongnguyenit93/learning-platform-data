# Readiness, warm-up và thời gian dừng trong nền tảng điều phối

Một dịch vụ Java trong container có thể khởi động thành công nhưng chưa sẵn sàng nhận traffic. JVM có thể đã tạo process và mở cổng HTTP, trong khi ứng dụng còn đang nạp cấu hình, kết nối database, nạp cache, khởi tạo model hoặc thực hiện warm-up. Ngược lại, khi nền tảng điều phối yêu cầu dừng container, process cần ngừng nhận request mới, hoàn tất request đang chạy và giải phóng tài nguyên trong một khoảng thời gian có giới hạn.

Ba cơ chế cần phối hợp là:

- **Startup probe:** cho nền tảng biết ứng dụng đã hoàn tất giai đoạn khởi động hay chưa. Probe này bảo vệ ứng dụng khỏi bị liveness probe kết luận chết trong lúc startup còn hợp lệ.
- **Readiness probe:** cho biết instance có thể nhận traffic mới hay không. Readiness có thể thay đổi trong suốt vòng đời, chẳng hạn khi warm-up chưa xong, dependency thiết yếu mất kết nối hoặc ứng dụng đang drain.
- **Graceful shutdown:** xử lý tín hiệu dừng, ngừng nhận request mới, drain công việc đang chạy và thoát trước khi hết termination grace period.

Với JVM, thời gian startup và warm-up còn chịu ảnh hưởng của class loading, static initialization, JIT compilation, cache, connection pool và CPU quota. Vì vậy, probe cần phản ánh trạng thái phục vụ thực tế, còn thời gian dừng phải được tính từ thời gian drain và cleanup thực tế.

Bài học này giải thích vòng đời một Java container trong Kubernetes, cách thiết kế startup/readiness/liveness probes, chiến lược warm-up an toàn, cách xử lý SIGTERM và thời gian grace period, cùng quy trình đo kiểm để tránh traffic vào instance chưa sẵn sàng hoặc mất request khi rollout.

## 1. Vòng đời của một Java container

Một container Java không chuyển trực tiếp từ trạng thái process được tạo sang trạng thái phục vụ ổn định. Thường có nhiều giai đoạn:

1. Container runtime tạo container và khởi chạy entrypoint.
2. JVM khởi động, đọc flags, tạo runtime structures và nạp main class.
3. Ứng dụng khởi tạo framework, dependency injection, cấu hình và listener.
4. Ứng dụng kết nối dependency, tạo pool, nạp dữ liệu và chạy warm-up.
5. Readiness chuyển sang thành công; Service có thể gửi traffic mới tới instance.
6. Trong vận hành, readiness có thể chuyển về false nếu instance không còn nhận việc mới.
7. Khi rollout, scale-down hoặc xóa pod, nền tảng bắt đầu termination.
8. Ứng dụng drain request, đóng listener, kết thúc task và giải phóng resource.
9. JVM thoát trước deadline; nếu không, container runtime có thể gửi SIGKILL.

~~~mermaid
stateDiagram-v2
    [*] --> ContainerStarting
    ContainerStarting --> JVMStarting
    JVMStarting --> ApplicationInitializing
    ApplicationInitializing --> WarmingUp
    WarmingUp --> Ready: startup hoàn tất và readiness pass
    Ready --> NotReady: dependency / overload / drain
    NotReady --> Ready: điều kiện phục hồi
    Ready --> Terminating: rollout hoặc stop
    NotReady --> Terminating: rollout hoặc stop
    Terminating --> Draining: ngừng nhận request mới
    Draining --> Exited: task kết thúc và resource đóng
    Draining --> ForceKilled: hết grace period
    Exited --> [*]
    ForceKilled --> [*]
~~~

Các giai đoạn này có thể chồng lấp. Ví dụ, ứng dụng mở HTTP server sớm để trả health status trong khi vẫn warm-up. Điều đó hữu ích nếu startup probe và readiness probe phân biệt đúng trạng thái.

### 1.1. Process sống không có nghĩa instance sẵn sàng

JVM process có thể tồn tại và port đã listen nhưng:
- Database connection pool chưa được tạo.
- Cache bắt buộc chưa được nạp.
- Model hoặc rule set chưa load xong.
- Migration hoặc initialization chưa hoàn tất.
- Warm-up đang tiêu thụ CPU.
- Worker pool chưa sẵn sàng.
- Dependency thiết yếu đang unavailable.

Nếu readiness trả thành công quá sớm, Service có thể gửi traffic tới instance và tạo lỗi 5xx hoặc latency cao trong giai đoạn startup.

### 1.2. Instance không sẵn sàng không có nghĩa process đã chết

Một instance có thể cần tạm ngừng nhận traffic vì:
- Đang quá tải và cần admission control.
- Dependency thiết yếu mất kết nối.
- Đang thực hiện drain trước khi shutdown.
- Warm-up hoặc reload cấu hình chưa hoàn tất.
- Một subsystem chưa sẵn sàng nhưng JVM vẫn hoạt động.

Readiness là tín hiệu routing/admission. Liveness là tín hiệu về khả năng process tiếp tục tiến triển. Dùng liveness để xử lý mọi lỗi dependency có thể tạo restart loop và làm sự cố lan rộng.

## 2. Phân biệt startup, readiness và liveness probe

Ba probe trả lời ba câu hỏi khác nhau.

| Probe | Câu hỏi | Khi thất bại | Mục đích chính |
|---|---|---|---|
| Startup | Ứng dụng đã hoàn tất giai đoạn khởi động chưa? | Sau failureThreshold, kubelet restart container | Cho phép startup chậm trong giới hạn dự kiến |
| Readiness | Instance có thể nhận request mới không? | Đánh dấu endpoint không ready; không tự restart container | Điều khiển traffic |
| Liveness | Process có còn tiến triển và cần tiếp tục chạy không? | Sau failureThreshold, kubelet restart container | Phục hồi process bị treo hoặc không thể phục vụ |

### 2.1. Startup probe

Startup probe phù hợp khi thời gian khởi động biến động hoặc có thể dài. Khi startupProbe được cấu hình, Kubernetes trì hoãn việc thực thi liveness và readiness probes cho đến khi startup probe thành công.

Nếu startup probe thất bại đủ số lần liên tiếp theo failureThreshold, kubelet restart container. Do đó:
- Probe phải cho đủ thời gian startup hợp lệ.
- Endpoint startup phải phản ánh ứng dụng đã hoàn tất phần khởi tạo cần thiết.
- Không dùng startup probe để che một startup bị treo vô thời hạn.
- Warm-up quan trọng phải được đưa vào tiêu chí startup hoặc readiness một cách có chủ đích.

### 2.2. Readiness probe

Readiness probe xác định pod có thể nhận traffic từ Service hay không. Khi readiness thất bại, endpoint được đánh dấu không ready để ngừng nhận traffic mới theo cơ chế routing của nền tảng.

Readiness failure không tự động restart container. Đây là điểm khác biệt quan trọng với liveness.

Readiness có thể kiểm tra:
- Ứng dụng đã hoàn tất initialization.
- Warm-up bắt buộc đã xong.
- HTTP server có thể xử lý request.
- Các dependency thiết yếu đang đáp ứng theo chính sách của service.
- Ứng dụng chưa bước vào trạng thái draining.

Không nên đưa mọi dependency tùy chọn vào readiness. Nếu một hệ thống phụ trợ không thiết yếu bị lỗi và toàn bộ instance cùng chuyển NotReady, dịch vụ có thể mất toàn bộ capacity dù vẫn có thể phục vụ một phần chức năng.

### 2.3. Liveness probe

Liveness probe nên trả lời câu hỏi process có còn hoạt động theo cách có thể phục hồi hay không. Ví dụ:
- Event loop hoặc worker chính bị treo.
- Internal progress monitor không cập nhật trong thời gian dài.
- Server không thể xử lý health request do deadlock nội bộ.
- Process rơi vào trạng thái không thể tự phục hồi.

Không nên để liveness phụ thuộc trực tiếp vào database, remote API hoặc message broker. Khi dependency bên ngoài lỗi, restart tất cả application instances thường không sửa được dependency; nó còn làm tăng kết nối, retry và tải phục hồi.

### 2.4. Health endpoint nên nhẹ và có timeout

Health endpoint được gọi định kỳ bởi kubelet. Endpoint nên:
- Trả kết quả nhanh và ổn định.
- Không thực hiện query nặng.
- Không tạo kết nối mới tới mọi dependency mỗi lần probe.
- Không khóa các tài nguyên nghiệp vụ quan trọng.
- Có timeout ngắn và predictable.
- Không trả dữ liệu nhạy cảm.

Có thể dùng trạng thái dependency được cập nhật bất đồng bộ thay vì gọi đồng bộ tới mọi dependency trong mỗi probe. Cần tránh một health check tự tạo ra tải làm hệ thống quá tải.

## 3. Thiết kế endpoint health trong ứng dụng Java

Nên tách trạng thái khởi động, khả năng nhận traffic và khả năng tiếp tục chạy.

Một mô hình đơn giản:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

public final class ServiceLifecycle {
    private final AtomicBoolean startupComplete = new AtomicBoolean();
    private final AtomicBoolean ready = new AtomicBoolean();
    private final AtomicBoolean draining = new AtomicBoolean();

    public boolean isStartupComplete() {
        return startupComplete.get();
    }

    public boolean isReady() {
        return ready.get() && !draining.get();
    }

    public boolean isDraining() {
        return draining.get();
    }

    public void markStartupComplete() {
        startupComplete.set(true);
    }

    public void markReady() {
        if (!draining.get()) {
            ready.set(true);
        }
    }

    public void beginDrain() {
        draining.set(true);
        ready.set(false);
    }
}
~~~

HTTP handlers có thể ánh xạ:
- GET /health/startup: thành công khi startupComplete là true.
- GET /health/ready: thành công khi isReady là true.
- GET /health/live: thành công khi process vẫn có thể tiến triển.

Đây là ví dụ trạng thái tối giản. Ứng dụng thật cần cập nhật trạng thái theo lifecycle coordinator, startup failures, dependency policy và shutdown path. Không để readiness chuyển true trước khi các điều kiện phục vụ thiết yếu đã được xác nhận.

### 3.1. Trạng thái cần được cập nhật theo sự kiện

Ví dụ trình tự:
1. JVM bắt đầu.
2. HTTP health listener khởi động.
3. startupComplete vẫn false.
4. Framework nạp cấu hình và tạo bean.
5. Kết nối database và message broker theo chính sách.
6. Nạp cache/model bắt buộc.
7. Warm-up hoàn tất.
8. markStartupComplete và markReady.
9. Khi bắt đầu drain, beginDrain chuyển readiness về false.

Nếu startup thất bại, không đánh dấu ready. Hãy log nguyên nhân cụ thể và để startup probe thất bại theo policy hoặc để process kết thúc với trạng thái lỗi rõ ràng.

### 3.2. Không dùng một boolean cho mọi ý nghĩa

Nếu chỉ có một biến healthy, rất dễ nhầm:
- App đã startup.
- App có thể nhận traffic.
- App còn sống.
- App đang drain.
- Một dependency tạm unavailable.

Các trạng thái này có hành vi điều phối khác nhau. Mô hình rõ ràng giúp endpoint không trả thành công sai thời điểm.

## 4. Cấu hình probes trong Kubernetes

Ví dụ Deployment dưới đây dùng HTTP probes trên port 8080:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jvm-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: jvm-service
  template:
    metadata:
      labels:
        app: jvm-service
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: app
          image: registry.example.com/jvm-service:1.0.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Thông số chỉ là ví dụ, không phải giá trị tối ưu cho mọi dịch vụ. Cần chọn theo startup distribution, request latency và mục tiêu phục hồi.

### 4.1. Tính startup budget

Với ví dụ trên, startup probe chạy mỗi 5 giây và cho phép 36 lần thất bại liên tiếp. Đây là khoảng cửa sổ xấp xỉ ba phút, cộng thêm thời gian timeout và scheduling overhead theo cách kubelet thực thi probe.

Không coi phép nhân periodSeconds và failureThreshold là deadline chính xác tới từng mili giây. Dùng nó làm ngân sách thiết kế, sau đó xác minh bằng startup time thực tế và event timeline.

### 4.2. initialDelaySeconds không thay thế startup probe

initialDelaySeconds chỉ trì hoãn lần probe đầu tiên. Nếu startup duration biến động lớn, startup probe thường biểu đạt ý định rõ hơn vì nó có failure threshold riêng và bảo vệ liveness/readiness trong startup.

Không đặt initialDelaySeconds rất lớn chỉ để tránh restart mà không có endpoint startup xác thực ứng dụng đã tiến triển.

### 4.3. successThreshold và failureThreshold

- failureThreshold: số lần probe liên tiếp thất bại trước khi hành động tương ứng được áp dụng.
- successThreshold: số lần thành công liên tiếp cần để chuyển lại trạng thái thành công; với liveness/startup, Kubernetes yêu cầu successThreshold bằng 1.
- periodSeconds: khoảng cách giữa các lần probe.
- timeoutSeconds: thời gian tối đa cho một probe.
- terminationGracePeriodSeconds: thời gian dành cho container kết thúc, không phải probe timeout.

Readiness có thể dùng successThreshold lớn hơn 1 để tránh flapping khi service phục hồi không ổn định. Tuy nhiên, threshold cao làm chậm thời gian đưa instance trở lại phục vụ.

## 5. Warm-up của JVM và ứng dụng

JVM có thể chạy main method rất nhanh nhưng hiệu năng request đầu tiên vẫn thấp hơn sau khi hệ thống ổn định.

Warm-up có thể gồm:
- Class loading và linking.
- Static initialization.
- Dependency injection và framework metadata creation.
- JIT profiling và compilation.
- Tạo connection pool.
- Nạp cache, dictionary, model hoặc template.
- Khởi tạo TLS/session state.
- Tạo serializer, regex pattern hoặc query plan.
- Khởi tạo native library hoặc accelerator.

### 5.1. Class loading và initialization

Lần đầu dùng một class có thể kích hoạt loading, linking hoặc class initialization. Static initializer có thể đọc file, tạo object hoặc đăng ký resource. Nếu static initialization nặng, request đầu tiên đi qua class đó có thể chậm.

Không nên chuyển toàn bộ công việc sang static initializer nếu nó có I/O chậm hoặc side effect khó quản lý. Dùng lifecycle component có trạng thái, timeout và log rõ ràng để kiểm soát startup.

### 5.2. JIT warm-up

HotSpot thường bắt đầu thực thi bytecode bằng interpreter và thu thập profile. Các method đủ nóng có thể được biên dịch thành native code bởi JIT compiler.

Trong giai đoạn đầu:
- Một số method chưa được compile.
- Profile còn ít dữ liệu.
- Compilation có thể cạnh tranh CPU với request.
- Code có thể được tối ưu dần theo hành vi thực tế.
- Deoptimization có thể xảy ra khi giả định tối ưu không còn đúng.

Không có một số lần gọi cố định phù hợp cho mọi method. Warm-up nên dựa trên workload đại diện và đo p50/p95/p99, throughput, CPU và compilation activity. Không chạy vòng lặp giả chỉ để tăng invocation count nếu nó không đại diện đường đi production.

### 5.3. Warm-up không đồng nghĩa chờ JIT compile toàn bộ ứng dụng

Ứng dụng có nhiều code path hiếm. Chờ tất cả method được JIT compile có thể làm startup kéo dài mà không đem lại lợi ích thực tế.

Xác định critical paths:
- API thường được gọi.
- Serializer/deserializer phổ biến.
- Query và mapping chính.
- Code path tính toán quan trọng.
- Native libraries cần khởi tạo.

Readiness nên phản ánh khả năng đáp ứng SLO cho traffic dự kiến, không nhất thiết đợi toàn bộ code trong process nóng lên.

## 6. Thiết kế warm-up an toàn

Warm-up nên có mục tiêu, giới hạn thời gian và khả năng hủy.

### 6.1. Warm-up với workload đại diện

Ví dụ:
- Thực hiện một request nội bộ với payload không gây side effect.
- Compile template hoặc tạo serializer cho schema phổ biến.
- Nạp một phần cache bắt buộc.
- Mở một số connection pool tối thiểu.
- Chạy phép tính đại diện với dữ liệu an toàn.
- Xác minh native library có thể thực thi một thao tác cơ bản.

Không dùng production customer request làm warm-up nếu nó có thể ghi dữ liệu, gửi email, charge payment hoặc tạo message nghiệp vụ.

### 6.2. Warm-up phải có timeout

Mỗi bước nên có:
- Deadline riêng.
- Log start/end và duration.
- Retry policy có giới hạn.
- Error classification.
- Cancellation khi shutdown bắt đầu.
- Chính sách optional/required rõ ràng.

Nếu warm-up không thể hoàn tất, instance nên ở NotReady hoặc startup failure tùy mức độ quan trọng. Không để warm-up chạy vô hạn trong background nhưng readiness vẫn true.

### 6.3. Tránh tạo load spike khi rollout

Nếu nhiều pod mới cùng warm-up:
- Tất cả có thể mở connection pool cùng lúc.
- Cache có thể cùng tải dữ liệu từ một backend.
- JIT warm-up có thể làm CPU node tăng đột biến.
- Model download hoặc decompression có thể tạo I/O burst.

Dùng rollout strategy, maxSurge, startup pacing, concurrency limit hoặc warm-up queue để phân tán tải. Warm-up cũng cần tôn trọng capacity của dependency.

### 6.4. Không dùng readiness để tạo một vòng warm-up vô hạn

Readiness thất bại chỉ ngăn instance nhận traffic qua các endpoint được điều phối. Nó không tự làm warm-up tiến triển. Nếu warm-up chờ một request chỉ có thể đến từ Service, có thể tạo deadlock logic.

Dùng internal task hoặc endpoint riêng có quyền kiểm soát để warm-up; readiness chỉ phản ánh kết quả.

## 7. Tối ưu startup và warm-up

### 7.1. Đo startup phases

Ghi timestamp cho các mốc:
- Process start.
- JVM main entered.
- HTTP listener ready.
- Framework context initialized.
- Dependency connections established.
- Cache/model loaded.
- Warm-up complete.
- Readiness true.
- First production request.
- Stable latency reached.

Từ đó phân biệt startup duration với warm-up duration và thời gian tới first useful response.

### 7.2. Dùng JFR khi cần

JFR có thể hỗ trợ phân tích:
- Class loading.
- Compilation.
- CPU samples.
- Allocation.
- Thread activity.
- GC pauses.
- File/network I/O nếu event được bật.
- Application custom events cho từng warm-up phase.

Bắt recording trong startup window để thấy CPU và allocation tăng ở bước nào. Kiểm tra event metadata và recording settings của JDK thực tế; không mặc định mọi event đều bật trong profile mặc định.

### 7.3. Class Data Sharing

Class Data Sharing (CDS) và AppCDS có thể giảm chi phí class loading và startup cho một số workload bằng cách chia sẻ class metadata đã được archive phù hợp.

CDS không loại bỏ:
- Static initialization của ứng dụng.
- Kết nối dependency.
- Nạp cache/model.
- JIT warm-up.
- Native library initialization.

Đo startup trước và sau khi bật CDS trên đúng JDK/build. Archive phải tương thích với runtime và classpath/module path mà nó được tạo cho.

### 7.4. JDK và framework startup modes

Framework có thể hỗ trợ lazy initialization, ahead-of-time processing, generated metadata hoặc native image. Mỗi chiến lược có trade-off:
- Lazy initialization giảm startup nhưng chuyển chi phí sang request đầu tiên.
- Eager initialization tăng startup nhưng làm readiness ổn định hơn.
- Native image có thể giảm startup nhưng thay đổi runtime behavior, footprint và build pipeline.
- CDS giảm một phần chi phí class metadata nhưng không xử lý dependency warm-up.

Chọn theo latency objective và deployment frequency, không chỉ theo startup benchmark đơn lẻ.

## 8. Readiness khi dependency gặp sự cố

Readiness cần thể hiện khả năng phục vụ theo contract của service.

### 8.1. Dependency thiết yếu và tùy chọn

Ví dụ:
- Nếu dịch vụ không thể xử lý bất kỳ request nào khi database chính down, readiness có thể chuyển false.
- Nếu cache chỉ là tối ưu và ứng dụng có fallback, cache outage không nhất thiết làm instance NotReady.
- Nếu một API phụ trợ down nhưng chỉ một route bị ảnh hưởng, có thể dùng per-route degradation thay vì đánh dấu toàn pod NotReady.

Readiness toàn pod là tín hiệu thô. Không biến nó thành một dashboard trạng thái của mọi dependency.

### 8.2. Tránh readiness flapping

Nếu readiness đổi true/false liên tục do dependency chập chờn:
- Service endpoints thay đổi liên tục.
- Connection distribution và load balancing dao động.
- Pod có thể không nhận đủ traffic để phục hồi.
- Observability trở nên khó đọc.

Dùng hysteresis, failure/success thresholds, timeout và circuit breaker phù hợp. Không giữ Ready khi service chắc chắn không thể nhận request mới, nhưng cũng không phản ứng quá nhạy với một lỗi transient đơn lẻ.

### 8.3. Readiness và circuit breaker khác nhau

Circuit breaker kiểm soát lời gọi tới một dependency hoặc operation cụ thể. Readiness điều khiển khả năng nhận traffic mới của cả instance.

Một dependency breaker mở không nhất thiết làm toàn pod NotReady. Có thể trả fallback hoặc degraded response cho một nhóm chức năng. Chỉ đánh dấu NotReady khi instance không thể đáp ứng phần traffic mà nó được kỳ vọng nhận.

## 9. Graceful shutdown trong Kubernetes

Khi pod bị xóa hoặc Deployment thay thế pod cũ, Kubernetes thực hiện quy trình termination. Ứng dụng cần chuẩn bị cho một khoảng thời gian có giới hạn.

Một trình tự thường gặp:
1. Pod được đánh dấu đang termination và deletion grace period bắt đầu.
2. EndpointSlice/controller cập nhật trạng thái endpoint; endpoint terminating thường không còn được đánh dấu ready cho traffic mới.
3. Nếu có preStop hook, kubelet chạy hook trong grace period.
4. Sau hook, container runtime gửi stop signal, thường là SIGTERM.
5. JVM nhận SIGTERM và bắt đầu shutdown sequence.
6. Ứng dụng drain request và đóng tài nguyên.
7. Nếu hết grace period mà process chưa thoát, runtime có thể gửi SIGKILL.

Các bước cập nhật endpoint và dừng container diễn ra bất đồng bộ giữa nhiều thành phần. Không giả định mọi load balancer đã ngừng gửi traffic trước khi SIGTERM tới ứng dụng. Thiết kế ứng dụng để chịu được một khoảng traffic propagation overlap.

### 9.1. Endpoint removal không phải barrier đồng bộ

Khi pod bắt đầu termination, EndpointSlice có thể đánh dấu endpoint terminating và ready=false. Tuy nhiên, controller, kube-proxy, ingress, service mesh và external load balancer có thời gian cập nhật riêng.

Vì vậy:
- Ứng dụng nên chuyển readiness false khi bắt đầu drain.
- Server nên từ chối hoặc đóng kết nối mới theo policy.
- Request đã được gửi tới pod trong khoảng propagation cần được xử lý an toàn.
- Client cần retry có backoff và idempotency khi thích hợp.

### 9.2. preStop hook

preStop hook chạy trước khi container nhận stop signal từ kubelet/runtime theo quy trình termination. Thời gian chạy hook tiêu thụ trong termination grace period.

Hook có thể:
- Gọi endpoint nội bộ để đánh dấu draining.
- Yêu cầu server ngừng nhận request mới.
- Chờ một khoảng propagation ngắn nếu có lý do đo được.

Không dùng preStop để thực hiện toàn bộ shutdown dài nếu JVM shutdown hook cũng sẽ làm việc đó. Chia rõ:
- preStop: báo ứng dụng bắt đầu drain.
- SIGTERM handler/shutdown coordinator: hoàn tất drain và cleanup.

Nếu preStop chạy quá lâu, thời gian còn lại cho JVM giảm. Tránh sleep cố định dài nếu không có bằng chứng cần thiết.

### 9.3. terminationGracePeriodSeconds

Giá trị này là ngân sách thời gian để container kết thúc. Giá trị mặc định phổ biến của pod là 30 giây nếu không override, nhưng cần kiểm tra manifest thực tế.

Chọn grace period dựa trên:
- Thời gian drain p99 của request đang chạy.
- Thời gian đóng server/listener.
- Thời gian shutdown executor.
- Thời gian commit/rollback transaction.
- Thời gian flush log/telemetry.
- Thời gian đóng client pool và native resources.
- Thời gian preStop hook.
- Safety margin.

Nếu thời gian cần thiết vượt grace period, process có thể bị force kill và mất công việc chưa hoàn tất.

## 10. SIGTERM và JVM shutdown hooks

Trên Linux, SIGTERM thường là tín hiệu yêu cầu process kết thúc. JVM xử lý bằng shutdown sequence và chạy các shutdown hooks đã đăng ký, trừ khi process bị kill bằng SIGKILL hoặc gặp fatal termination không cho phép cleanup.

### 10.1. Đăng ký shutdown hook

Ví dụ đơn giản:

~~~java
public final class Main {
    public static void main(String[] args) {
        Runtime.getRuntime().addShutdownHook(
            new Thread(() -> {
                System.out.println("Shutdown requested");
                // Gọi lifecycle coordinator để drain và đóng resource.
            }, "application-shutdown")
        );

        startApplication();
    }
}
~~~

Đây chỉ là ví dụ minh họa. Ứng dụng production nên có một shutdown coordinator rõ ràng, tránh nhiều hook độc lập đóng các resource có dependency lẫn nhau.

### 10.2. Shutdown hook không phải nơi xử lý vô hạn

Shutdown hook cần:
- Có deadline.
- Log bước bắt đầu/kết thúc và duration.
- Không chờ vô hạn một dependency đã lỗi.
- Không tạo thread không kiểm soát.
- Không phụ thuộc vào service đã bị đóng trước đó.
- Xử lý interruption và exception.
- Hoàn tất trước grace period.

Nếu hook bị treo, JVM không tự động bỏ qua hook khi deadline ứng dụng mong muốn đã hết. Platform cuối cùng có thể gửi SIGKILL khi grace period kết thúc.

### 10.3. SIGKILL không chạy hook

SIGKILL không thể bị bắt hoặc bỏ qua. Khi runtime gửi SIGKILL:
- JVM dừng ngay.
- Shutdown hooks không chạy.
- Buffered logs có thể chưa flush.
- JFR recording có thể chưa được dump hoàn chỉnh.
- Transaction chưa commit có thể cần recovery.
- Temporary files có thể còn lại.

Vì vậy, shutdown phải có thể bị gián đoạn và hệ thống phải có recovery/idempotency.

### 10.4. Entrypoint phải chuyển signal tới JVM

Trong container, Java nên là process nhận stop signal. Shell wrapper có thể làm signal không được forward đúng nếu chạy Java như child process mà không dùng exec hoặc không có signal forwarding.

Ví dụ entrypoint shell:

~~~sh
#!/bin/sh
exec java $JAVA_OPTS -jar /app/service.jar
~~~

Dùng dạng exec để thay shell process bằng JVM. Nếu cần wrapper để chuẩn bị config, wrapper phải forward signal đúng và chờ child process. Với container có nhiều process, cân nhắc init process phù hợp để reap child processes.

Tránh viết command shell ghép biến không an toàn khi JAVA_OPTS có quoting phức tạp; production launcher nên xử lý arguments rõ ràng.

## 11. Quy trình drain request đang chạy

Graceful shutdown không chỉ là đóng process. Nó cần ngừng nhận việc mới và cho công việc hiện tại cơ hội hoàn tất.

### 11.1. Các bước drain

1. Đánh dấu instance draining và readiness false.
2. Ngừng nhận request mới tại server hoặc ingress nội bộ.
3. Giữ xử lý request đã bắt đầu trong thời hạn cho phép.
4. Ngừng nhận task mới vào executor/queue.
5. Chờ in-flight requests và background tasks hoàn tất.
6. Hủy task quá deadline theo policy.
7. Commit hoặc rollback transaction đúng semantics.
8. Flush telemetry/logging trong thời gian giới hạn.
9. Đóng database/HTTP/message clients và native resources.
10. Thoát JVM.

### 11.2. HTTP keep-alive và HTTP/2

Ngừng nhận connection mới không nhất thiết ngăn request mới trên connection đã mở:
- HTTP/1.1 keep-alive có thể tái sử dụng connection.
- HTTP/2 có thể có nhiều stream đồng thời.
- WebSocket và gRPC stream có thể sống lâu.
- Client có thể retry trong lúc endpoint đang bị rút khỏi Service.

Server cần có chính sách:
- Ngừng accept connection mới.
- Đóng idle keep-alive connections.
- Dùng GOAWAY hoặc graceful shutdown semantics cho HTTP/2/gRPC khi framework hỗ trợ.
- Đặt deadline cho stream dài.
- Trả response phù hợp khi request mới tới trong drain window.

Không cắt mọi connection ngay lập tức nếu mục tiêu là hoàn tất request đang chạy. Cũng không cho phép connection sống vô hạn vượt grace period.

### 11.3. Background tasks và message consumers

Với message consumer:
- Tạm dừng polling hoặc nhận message mới.
- Hoàn tất message đang xử lý trong deadline.
- Commit offset/ack chỉ sau khi xử lý thành công theo semantics.
- Nack/requeue hoặc để broker redeliver khi task bị hủy.
- Đảm bảo handler idempotent để xử lý lại an toàn.

Với scheduled jobs:
- Không bắt đầu job mới sau khi drain.
- Cho job đang chạy hoàn tất hoặc checkpoint.
- Lưu progress bền vững nếu job dài.
- Tránh hai instance cùng chạy một job do rollout overlap nếu chưa có coordination.

### 11.4. ExecutorService shutdown

Một pattern Java cơ bản:

~~~java
executor.shutdown();
if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
    executor.shutdownNow();
    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
        log.warn("Executor did not terminate before deadline");
    }
}
~~~

Thời gian ví dụ phải nằm trong tổng shutdown budget. shutdown() ngừng nhận task mới nhưng chờ task đã submit; shutdownNow() chỉ yêu cầu interrupt các task đang chạy và trả về task chưa bắt đầu. Nó không đảm bảo mọi task dừng ngay.

Task cần hỗ trợ interruption hoặc cancellation. Không nuốt InterruptedException; khôi phục interrupt status hoặc propagate theo contract.

## 12. Virtual threads trong shutdown

Virtual threads giúp quản lý nhiều task blocking, nhưng không làm biến mất trách nhiệm lifecycle.

Khi shutdown:
- Ngừng submit virtual threads mới.
- Theo dõi task đang chạy và task chờ.
- Cancel task vượt deadline.
- Đóng resource mà task đang dùng theo thứ tự an toàn.
- Đảm bảo interruption được xử lý.
- Không giữ application alive vô hạn bằng task hoặc thread không kết thúc.

Virtual threads daemon/non-daemon semantics và executor ownership cần được hiểu theo API đang dùng. Không dựa vào việc virtual threads rẻ để tạo task không giới hạn hoặc bỏ qua cancellation.

Nếu dùng ExecutorService.newVirtualThreadPerTaskExecutor(), đóng executor hoặc gọi shutdown theo lifecycle. Với các task còn chạy, dùng awaitTermination/deadline phù hợp và đảm bảo task có thể kết thúc khi dependency chậm.

## 13. Tính shutdown budget

Giả sử terminationGracePeriodSeconds là 60 giây. Một ngân sách ví dụ:

| Giai đoạn | Ngân sách minh họa |
|---|---:|
| preStop đánh dấu drain và propagation | 5 giây |
| Ngừng nhận request mới | 2 giây |
| Drain request đang chạy | 35 giây |
| Dừng consumers/executors | 8 giây |
| Đóng clients, telemetry và resource | 5 giây |
| Safety margin | 5 giây |
| Tổng | 60 giây |

Đây là phép chia ngân sách minh họa. Các giai đoạn có thể chạy song song, nhưng không được cộng thời gian giả định mà bỏ qua critical path thực tế.

### 13.1. Deadline phải được truyền xuống từng bước

Nếu toàn bộ shutdown có deadline T:
- Mỗi bước cần biết thời gian còn lại.
- Không cấp timeout 30 giây cho ba bước nối tiếp trong grace period 60 giây.
- Không retry vô hạn khi dependency không phản hồi.
- Dừng chờ trước khi platform gửi SIGKILL.
- Giữ safety margin cho JVM và container runtime.

Dùng một monotonic deadline (ví dụ dựa trên System.nanoTime) để tính thời gian còn lại, tránh sai lệch do wall clock thay đổi.

### 13.2. Shutdown phải chịu được restart đột ngột

Không thể đảm bảo mọi process đều có thời gian graceful shutdown. Node có thể mất điện, kernel có thể kill process, host có thể crash hoặc runtime có thể force kill.

Thiết kế bền vững cần:
- Transaction boundaries rõ.
- Message processing idempotent.
- Durable checkpoints.
- Lease/lock có expiration.
- Recovery khi process chết giữa chừng.
- Không chỉ dựa vào shutdown hook để bảo toàn dữ liệu.

## 14. Rolling update và disruption trong Kubernetes

Deployment rollout có thể tạo pod mới trước khi pod cũ dừng hoặc ngược lại tùy strategy.

Các cấu hình thường gặp:
- maxSurge: số pod bổ sung được phép tạo trong rollout.
- maxUnavailable: số pod có thể unavailable trong rollout.
- minReadySeconds: thời gian pod phải Ready liên tục trước khi được xem là available.
- progressDeadlineSeconds: deadline theo dõi rollout progress.
- PodDisruptionBudget: giới hạn disruption tự nguyện trong một số tình huống.

Các giá trị cần được chọn cùng readiness và warm-up behavior. Nếu readiness quá sớm, rollout có thể chuyển traffic vào pod chưa warm. Nếu readiness quá chậm, rollout có thể thiếu capacity hoặc vượt progress deadline.

### 14.1. minReadySeconds

minReadySeconds giúp yêu cầu pod ở trạng thái Ready liên tục trong một khoảng trước khi Deployment xem là available. Nó không thay thế readiness probe và không warm-up ứng dụng.

Dùng nó khi cần xác nhận instance giữ ổn định sau khi readiness chuyển true. Chọn giá trị dựa trên thời gian quan sát lỗi startup hoặc warm-up regression.

### 14.2. PodDisruptionBudget

PDB bảo vệ availability trong một số voluntary disruptions, ví dụ drain node hoặc thao tác eviction tự nguyện. Nó không phải cơ chế bảo vệ khỏi mọi node failure, OOM kill hoặc mọi dạng rollout.

PDB không thay thế:
- Replicas đủ lớn.
- Readiness chính xác.
- Graceful shutdown.
- Capacity planning.
- Retry và idempotency.

### 14.3. PreStop và rollout capacity

Nếu preStop chờ lâu, pod cũ vẫn tiêu thụ resource trong khi pod mới đã được tạo. Với maxSurge cao, rollout có thể làm peak memory/CPU tăng.

Đo thời gian warm-up và drain thực tế, sau đó chọn maxSurge, maxUnavailable, grace period và resource requests/limits sao cho node có đủ capacity cho overlap.

## 15. Quan sát startup, readiness và shutdown

Không chỉ log “Application started” hoặc “Shutdown initiated”. Cần đo từng giai đoạn.

### 15.1. Startup metrics

- Process start to JVM main.
- JVM main to HTTP listener.
- Framework initialization duration.
- Dependency initialization duration.
- Cache/model load duration.
- Warm-up duration.
- Time to startup probe success.
- Time to readiness true.
- First request latency và stable latency.

### 15.2. Shutdown metrics

- Termination signal received timestamp.
- Readiness false timestamp.
- Drain started/completed.
- In-flight request count.
- Longest request remaining.
- Executor active/pending tasks.
- Consumer pause and completion.
- Client pool close duration.
- Shutdown hook duration.
- Process exit timestamp.
- Remaining grace period at exit.

### 15.3. JFR và application events

JFR có thể giúp phân tích CPU, allocation, GC, thread và I/O trong startup/warm-up. Có thể bổ sung custom events:
- StartupPhase.
- WarmupTask.
- DependencyConnect.
- ReadinessTransition.
- DrainStarted.
- DrainCompleted.
- ShutdownResourceClose.

Event nên ghi duration, phase name và kết quả bounded. Không ghi token, request body hoặc dữ liệu nhạy cảm. Kiểm tra overhead và recording settings của JDK thực tế.

## 16. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Hướng sửa |
|---|---|---|
| Readiness trả success ngay khi port listen | Traffic tới instance chưa warm | Chỉ ready sau critical initialization |
| Dùng liveness kiểm tra database | Restart loop khi DB outage | Tách dependency readiness và process liveness |
| Không có startup probe cho startup dài | Liveness restart app khi startup hợp lệ | Dùng startup probe với budget đo được |
| Warm-up không có timeout | Pod ở NotReady vô hạn | Deadline, cancellation và failure policy |
| Warm-up đồng loạt trên mọi replica | Backend/CPU surge | Pacing, rollout limits và concurrency control |
| preStop sleep quá lâu | Giảm thời gian drain còn lại | Hook ngắn, đo propagation và tính grace budget |
| Chỉ dựa vào endpoint removal | Traffic có thể còn tới pod trong propagation window | App-level draining và server shutdown |
| Shutdown hook chờ vô hạn | Container bị SIGKILL | Deadline theo từng resource |
| Shell wrapper không forward signal | JVM không nhận SIGTERM đúng cách | exec JVM hoặc dùng init/forwarder phù hợp |
| Executor vẫn nhận task khi shutdown | Công việc mới kéo dài termination | Ngừng admission trước khi drain |
| Đóng database pool trước khi request hoàn tất | Request đang chạy lỗi | Drain request trước, đóng client sau |
| Không xử lý HTTP/2/gRPC streams | Stream bị cắt hoặc shutdown kéo dài | GOAWAY/graceful shutdown và deadline |
| Giả định SIGTERM luôn tới | SIGKILL/host failure vẫn xảy ra | Idempotency và durable recovery |

## 17. Ví dụ quy trình triển khai

Một service Java xử lý HTTP và message events có thể dùng trình tự:

**Startup**
1. Container chạy JVM bằng exec entrypoint.
2. JVM khởi tạo framework và HTTP health listener.
3. startup probe kiểm tra endpoint startup.
4. Ứng dụng kết nối database và broker.
5. Cache bắt buộc được nạp; warm-up chạy với timeout.
6. Readiness chuyển true.
7. Service bắt đầu gửi traffic mới.

**Operation**
1. Readiness phản ánh khả năng nhận traffic.
2. Liveness chỉ theo dõi internal progress.
3. Metrics ghi warm-up, queue wait, dependency health và latency.
4. Nếu dependency thiết yếu lỗi, readiness chuyển false theo policy.

**Termination**
1. Pod được đánh dấu terminating; endpoint routing bắt đầu cập nhật.
2. preStop gọi endpoint nội bộ để bắt đầu drain.
3. Ứng dụng chuyển readiness false và ngừng nhận việc mới.
4. Kubelet/runtime gửi SIGTERM.
5. Shutdown coordinator chờ request và message đang xử lý.
6. Executor và clients đóng theo thứ tự.
7. JVM thoát trước grace deadline.
8. Nếu process không thoát đúng hạn, runtime có thể force kill; recovery phải xử lý công việc dở dang.

## 18. Quy trình kiểm thử lifecycle

1. **Đo baseline startup:** cold start, warm start, time to listener, time to ready và first-request latency.
2. **Kiểm tra startup probe:** mô phỏng startup chậm nhưng hợp lệ; xác nhận không bị liveness restart sớm.
3. **Kiểm tra readiness:** giữ warm-up chưa xong; xác nhận pod không nhận traffic.
4. **Kiểm tra dependency outage:** xác nhận readiness/liveness có hành vi đúng policy và không restart loop.
5. **Kiểm tra warm-up overload:** rollout nhiều replica; quan sát backend connections, CPU và cache load.
6. **Kiểm tra drain:** gửi request dài, bắt đầu pod deletion và xác nhận request hoàn tất trong grace period.
7. **Kiểm tra connection reuse:** thử HTTP keep-alive, HTTP/2, gRPC hoặc WebSocket nếu có.
8. **Kiểm tra background task:** xác nhận consumer dừng nhận việc mới và xử lý task đang chạy theo policy.
9. **Kiểm tra SIGTERM:** xác nhận JVM nhận signal và shutdown hook/coordinator chạy.
10. **Kiểm tra force kill:** thử deadline hết trong môi trường test; xác nhận recovery/idempotency.
11. **Kiểm tra rollout:** đo available replicas, maxSurge, maxUnavailable và peak resources.
12. **Kiểm tra node drain:** xác nhận PDB, grace period và application drain phối hợp đúng.
13. **Lưu timeline:** startup, readiness, termination, drain, exit, probes và events cùng timestamp.

Không chỉ kiểm tra pod có trạng thái Ready hoặc Terminated. Cần chứng minh request mới chỉ vào instance sẵn sàng và request đang chạy có cơ hội hoàn tất trong giới hạn đã định.

## 19. Ghi nhớ

- Startup probe xác nhận startup hoàn tất; readiness điều khiển traffic; liveness phát hiện process không còn tiến triển.
- Readiness failure không tự restart container; liveness/startup failure đủ ngưỡng có thể khiến kubelet restart.
- Startup probe trì hoãn liveness và readiness cho đến khi startup probe thành công.
- Port listen hoặc JVM main chạy không đồng nghĩa ứng dụng đã warm-up và sẵn sàng.
- Warm-up có thể gồm class loading, static initialization, JIT, connection pool, cache, model và native library.
- JIT warm-up cần workload đại diện; không cần đợi mọi method được compile.
- Warm-up phải có deadline, cancellation và failure policy; tránh đồng loạt gây tải lên dependency.
- Readiness chỉ kiểm tra dependency thiết yếu theo service contract; liveness không nên phụ thuộc remote services.
- Khi termination bắt đầu, endpoint removal có độ trễ; ứng dụng cần app-level draining và chịu được traffic propagation overlap.
- preStop chạy trong termination grace period và làm giảm thời gian còn lại cho JVM.
- SIGTERM thường kích hoạt JVM shutdown hooks; SIGKILL không thể bắt và không chạy cleanup.
- Container entrypoint nên chuyển signal tới JVM, thường bằng exec.
- Drain phải ngừng admission, hoàn tất request/task đang chạy, rồi mới đóng clients và native resources.
- HTTP keep-alive, HTTP/2, gRPC, WebSocket và message consumers cần shutdown semantics riêng.
- Tính terminationGracePeriodSeconds theo critical path thực tế và safety margin.
- Rolling update, maxSurge, maxUnavailable, minReadySeconds và PDB phải phối hợp với warm-up/drain.
- Thiết kế idempotency và recovery vì graceful shutdown không thể bảo đảm khi host crash hoặc SIGKILL.
- Đo startup, readiness, warm-up, drain và process exit bằng metrics/log/JFR; kiểm thử bằng workload đại diện.

Khi triển khai Java trên nền tảng điều phối, readiness phải phản ánh đúng khả năng nhận traffic, warm-up phải hoàn tất theo một ngân sách có kiểm soát và shutdown phải kết thúc trong grace period. Tách ba mục tiêu này giúp rollout giữ đủ capacity, giảm request lỗi trong startup và tránh mất công việc khi container bị thay thế hoặc dừng.

## Tài liệu tham khảo

- Kubernetes Liveness, Readiness and Startup Probes: https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/
- Kubernetes Pod Lifecycle and termination: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/
- Kubernetes Container Lifecycle Hooks: https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/
- Kubernetes Deployments and rolling updates: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- Kubernetes PodDisruptionBudget: https://kubernetes.io/docs/concepts/workloads/pods/disruptions/
- Java Runtime shutdown hooks: https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Runtime.html
- Java ExecutorService: https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/ExecutorService.html
- Java Flight Recorder: https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/package-summary.html
- JEP 158 — Unified JVM Logging: https://openjdk.org/jeps/158

