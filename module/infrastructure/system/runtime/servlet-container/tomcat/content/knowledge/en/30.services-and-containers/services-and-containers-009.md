# Liveness, readiness và thời gian khởi động

Một Apache Tomcat có thể **đang chạy**, cổng HTTP có thể đã mở, nhưng ứng dụng web Java bên trong vẫn **chưa sẵn sàng nhận request thực**. Ngược lại, khi database chậm trong vài chục giây, ứng dụng có thể tạm thời không phục vụ được một số tác vụ nhưng tiến trình Tomcat vẫn khỏe và **không cần bị khởi động lại**. Nếu coi hai tình huống đó là một, health check dễ biến sự cố nhỏ thành vòng lặp restart hoặc làm hệ thống mất hết backend khả dụng.

Trong môi trường **dịch vụ và container** — Tomcat chạy dưới systemd, Docker, Kubernetes hoặc làm Embedded Tomcat trong Spring Boot — cần phân biệt ba câu hỏi độc lập:

1. **Liveness:** tiến trình/app còn có khả năng tiếp tục hoạt động, hay đã rơi vào tình trạng không tự phục hồi và cần restart?
2. **Readiness:** instance **ngay lúc này** có nên được load balancer gửi traffic nghiệp vụ mới tới không?
3. **Startup:** instance đã hoàn tất giai đoạn khởi tạo cần thiết để các cơ chế giám sát liên tục hoạt động bình thường chưa?

Bài học tập trung vào thiết kế health endpoints đúng ngữ nghĩa, chọn timeout và ngưỡng theo thời gian khởi động đo được, viết cấu hình Kubernetes probes, triển khai với Tomcat standalone hoặc Spring Boot, và khắc phục lỗi production như `CrashLoopBackOff`, readiness flap, probe 404/401, database outage hoặc restart hàng loạt.

> **Nguyên tắc vận hành:** `Running` không đồng nghĩa `Ready`. Readiness thất bại **không** mặc định là lý do restart. Liveness thất bại là tín hiệu mạnh dẫn tới restart nên phải kiểm tra nhẹ, ổn định và tránh phụ thuộc vào dịch vụ chung dễ hỏng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích ba loại probe và hệ quả của từng loại trong Kubernetes.
- Phân biệt liveness, readiness, startup, TCP socket đang mở, container Running, Pod Ready và business availability.
- Đọc chuỗi khởi động **JVM → Catalina → Connector → Host/Context → Servlet → dữ liệu/cache → nhận traffic**.
- Viết endpoint `/health/live`, `/health/ready`, `/health/startup` theo Jakarta Servlet mà không tạo `HttpSession`.
- Tính và hiệu chỉnh `periodSeconds`, `timeoutSeconds`, `failureThreshold`, `successThreshold` và `initialDelaySeconds`.
- Dùng `startupProbe` để tránh liveness giết tiến trình trong lúc Tomcat khởi động chậm.
- Viết manifest Kubernetes cho ứng dụng triển khai dưới context path cụ thể.
- Sử dụng các health groups `liveness`/`readiness` của Spring Boot Actuator đúng phiên bản/port/path.
- Tránh gọi DB, cache, DNS hoặc hệ thống external từ **liveness** theo cách gây cascading failure.
- Thiết kế readiness theo mức phục vụ nghiệp vụ, graceful drain và thời gian chờ rollout.
- Hiểu sự khác biệt giữa Docker `HEALTHCHECK`, systemd restart policy và Kubernetes probes.
- Điều tra CrashLoopBackOff, rollout treo, 503 từ Service, probe timeouts và overload.
- Kiểm thử cold start, cache warm-up, failure injection, readiness withdrawal và graceful shutdown trên lab.

## 1. Nhìn toàn bộ vòng đời một Tomcat container

~~~text
Container runtime tạo container
   |
   v
JVM main() / catalina.sh run
   |
   v
Catalina bootstrap: Server -> Service -> Engine -> Host
   |
   v
Deploy /orders web application (Context, listeners, filters, servlets)
   |
   v
Connector HTTP bind port; Context có thể chưa sẵn sàng
   |
   v
Khởi tạo DataSource, kiểm tra schema, cache warm-up, startup tasks
   |
   v
Ứng dụng đủ điều kiện xử lý nghiệp vụ -> READY
   |
   v
Traffic qua Service / Load balancer
   |
   v
SIGTERM / Pod termination / drain -> NOT READY -> stop/destroy
~~~

Thứ tự cụ thể của **Connector start** so với deploy Context, listener và các tác vụ riêng có thể khác theo Tomcat version/embedded bootstrap và cách ứng dụng tổ chức async startup. Sơ đồ thể hiện **những mốc cần quan sát**, không phải cam kết Connector luôn bind trước hay sau một lớp cụ thể. Đừng chọn “port mở” làm tín hiệu duy nhất cho việc dữ liệu, bảo mật và routes đã sẵn sàng.

### 1.1. Những trạng thái khác nhau

| Tín hiệu | Chứng minh được | Không chứng minh được |
|---|---|---|
| PID/JVM còn tồn tại | Process chưa chết | Servlet đã khởi tạo, không deadlock |
| Container `state.running=true` | Container đang chạy | Pod đã Ready, application đáp ứng SLO |
| Socket `:8080 LISTEN` | Connector/OS đang nghe cổng | Context `/orders` đã hoạt động, DB khả dụng |
| TCP probe thành công | Có listener nhận TCP connection | HTTP route đúng, auth không chặn, response nghiệp vụ tốt |
| `GET /orders/health/live` trả 204 | Liveness endpoint đã trả kết quả tốt | Checkout, database, payment hoạt động |
| `GET /orders/health/ready` trả 204 | Quy tắc readiness của **ứng dụng** đang thỏa | Toàn bộ đường ngoài Internet, LB/DNS đều khỏe |
| Pod condition `Ready=True` | Kubelet báo Pod phù hợp để nhận traffic theo probes/gates | Mọi client đều gọi thành công, không bị policy ở ingress |

Health endpoint tốt là **một hợp đồng có phạm vi rõ ràng**. Không nên hứa “mọi chức năng đều khỏe” chỉ bằng một HTTP 200.

## 2. Ba loại probe: hành vi trong Kubernetes

Kubelet định kỳ chạy probe bằng HTTP, TCP, exec hoặc gRPC tùy định nghĩa. Ba loại probe có mục đích và hành động khác nhau.

| Probe | Câu hỏi | Khi thất bại đủ ngưỡng | Chạy khi nào? |
|---|---|---|---|
| **`startupProbe`** | Khởi động đã thành công chưa? | Kubelet dừng/restart container theo chính sách Pod | Chỉ trong giai đoạn startup tới khi thành công |
| **`livenessProbe`** | Container còn sống/hồi phục được không? | Kubelet restart container theo policy | Định kỳ, **sau startupProbe thành công** nếu có |
| **`readinessProbe`** | Có nhận traffic mới ngay lúc này không? | Pod bị đánh dấu chưa Ready, thường rút khỏi Service traffic | Định kỳ, **sau startupProbe thành công** nếu có; tiếp tục suốt vòng đời |

**Điểm cần nhớ:** `startupProbe` **chặn việc thực hiện cả liveness và readiness** cho tới khi startup thành công. Không có `startupProbe`, readiness và liveness hoạt động độc lập: readiness chưa thành công **không** ngăn liveness kiểm tra hay restart container.

~~~text
Pod vừa chạy
  |
  +--> startupProbe configured?
          |
          +-- YES --> probe startup tới khi thành công
          |             | thành công
          |             v
          |        liveness + readiness định kỳ
          |
          +-- NO --> liveness + readiness theo lịch riêng

readiness FAIL --> ngừng/giảm routing qua Service, KHÔNG restart chỉ vì readiness
liveness FAIL  --> restart container sau ngưỡng
startup FAIL   --> restart nếu không hoàn tất trong startup budget
~~~

### 2.1. Trường hợp không cần livenessProbe phức tạp

Nếu ứng dụng khi gặp lỗi fatal sẽ **thoát process khác 0** một cách đáng tin, kubelet đã có cơ chế restart theo `restartPolicy` phù hợp (trong Deployment thông thường là `Always`). Một liveness check nhiều dependency có thể thêm rủi ro hơn lợi ích. Chỉ thêm liveness có ý nghĩa khi nó phát hiện được tình huống bị treo không thể tự hồi phục và việc restart thật sự giúp khôi phục.

### 2.2. Readiness không phải phép sửa backend

Khi readiness fail, Kubernetes đặt Pod `Ready=False` và Service EndpointSlice sẽ cập nhật trạng thái endpoint để không chọn Pod cho traffic thường. **Kubelet không sửa query, không restart DB và không tự hồi phục business logic.** Nếu tất cả Pods cùng thấy DB down và cùng NotReady, Service có thể không còn backend nào để route — dù mỗi JVM hoàn toàn sống khỏe.

### 2.3. Không có probes vẫn có hành vi mặc định

Kubernetes không bắt buộc phải khai báo đủ ba probes. Nếu **không có readinessProbe**, tình trạng container started thường được coi ready theo điều kiện Pod trừ các readiness gates/điều kiện khác; điều đó **không đảm bảo** ứng dụng đã warm-up xong. Nếu không có livenessProbe, kubelet không chạy liveness health check riêng nhưng vẫn nhận biết process exit/container failure.

## 3. Startup time: đo gì để đặt ngưỡng?

**Startup duration** phải được xác định từ mốc nào tới mốc nào. Những định nghĩa dễ bị trộn:

1. **Image pull/container create:** phụ thuộc registry, disk/network; diễn ra trước app JVM.
2. **JVM process start:** bắt đầu từ khi PID Java chạy.
3. **Tomcat initialized:** server/container components đã khởi tạo ở mức Catalina.
4. **HTTP listener ready:** port đã bind, nhưng có thể còn Context/initializer đang chạy.
5. **Ứng dụng live:** có thể phục hồi/đáp ứng health liveness.
6. **Ứng dụng ready:** đã đủ điều kiện nhận business traffic.
7. **First useful request latency:** có thể lớn hơn vì JIT, lazy beans, cache, DB pool warm-up.

StartupProbe thường cần một phép kiểm tra **khởi động đã tiến triển đủ** để các probes còn lại có thể đánh giá ổn định. Readiness có thể tiếp tục false sau đó, nếu service chưa sẵn sàng nhận traffic. Trong ứng dụng đơn giản, cùng một endpoint có thể được dùng cho startup và liveness, nhưng **không** mặc định startup = readiness = liveness.

### 3.1. Vì sao cold start chậm hơn warm start?

- JVM classloading, verification, JIT compilation và CDS/lazy loading.
- Tomcat quét `WEB-INF/lib`, `web.xml`/annotations/ServletContainerInitializer tùy cấu hình.
- Spring application context và dependency injection/auto-configuration.
- Kết nối JDBC pool, DNS, TLS handshake tới service khác.
- Khởi tạo schema check, validation, migrations hoặc đọc cấu hình.
- Tải cache/index/reference data từ DB/object storage.
- CPU quota/throttling khi nhiều Pods cùng lên.
- Secrets/config mount/network/sidecars chưa sẵn sàng.
- Rolling deploy tạo spike DB connections và downstream requests.

Không chọn startup budget chỉ theo lần chạy **trên laptop sau khi cache đã nóng**. Dùng các lần khởi động mới trên môi trường gần production, bao gồm áp lực CPU/memory thực và dependency latency thực tế.

### 3.2. Các mốc đo cần log/tracing

~~~text
T0  JVM main entered
T1  Catalina/Tomcat init start
T2  Context /orders deployed and Servlet init complete
T3  Connector listening, health endpoint callable
T4  Essential startup tasks finished
T5  readiness success
T6  First business request within latency SLO
~~~

Đo `T5 - T0` theo p50/p95/p99 cho mỗi nhóm pod/version/instance type. Đồng thời đo `T3 - T0` vì probe HTTP không thể trả response khi Connector chưa mở, và `T6 - T5` để phát hiện “readiness xanh nhưng request đầu rất chậm”.

## 4. Probe mechanism: HTTP, TCP, exec, gRPC

| Cơ chế | Kiểm tra | Phù hợp | Rủi ro / lưu ý |
|---|---|---|---|
| HTTP GET | Status từ endpoint qua cổng | Health endpoint Tomcat/Boot có semantic rõ | Path/context/auth/Host/scheme sai; HTTP server overload |
| TCP socket | Kết nối được tới port | Dịch vụ TCP không có health API, smoke thô | Port mở không bảo đảm Servlet hoạt động |
| `exec` | Lệnh chạy **bên trong container** trả exit code 0 | Kiểm tra nội bộ hoặc khi không thể dùng network probe | Tốn CPU/process spawn, phải có shell/công cụ, permissions |
| gRPC | gRPC Health Checking Protocol qua service/port | Dịch vụ gRPC thực | Không tự áp dụng cho HTTP Servlet API |

Với Kubernetes HTTP probe, HTTP status **từ 200 đến dưới 400** được coi là thành công (theo tài liệu hiện hành); **4xx/5xx** là thất bại. Điều này có nghĩa một endpoint trả **302 redirect sang login** có thể vô tình được xem thành công: health check nên trả **204 No Content** hoặc 200 ngắn gọn trực tiếp, không redirect và không yêu cầu login browser flow.

### 4.1. Dùng đúng network namespace

Kubelet gửi HTTP GET tới **Pod IP** trên port được chỉ định (trừ khi cấu hình host đặc biệt). Nếu Tomcat chỉ bind `127.0.0.1` trong Pod, probe từ node tới Pod IP có thể thất bại dù `curl localhost` bên trong container thành công. Trong Kubernetes thường bind cổng backend trên interface thích hợp (ví dụ `0.0.0.0`) rồi giới hạn tiếp cận bằng Service, NetworkPolicy, firewall, auth; không dùng `0.0.0.0` làm địa chỉ client gọi.

### 4.2. Health check phải nhẹ

Một request kiểm tra không nên:

- Tạo session mới `JSESSIONID`, chạy Filter login/CSRF nặng hoặc tạo nhiều cookie.
- Scan DB hàng trăm rows, migrate schema hay lấy full thread dump.
- Gọi hàng loạt service bên ngoài với retries dài.
- Truyền stack traces, secrets hoặc heap metrics lớn trong response.
- Tạo nhiều log INFO/DEBUG trên mỗi lần kubelet gọi.

Kubelet quan tâm status, không cần body lớn. Một `204 No Content` là lựa chọn phù hợp với Servlet health endpoints không trả dữ liệu.

## 5. Liveness: kiểm tra cái gì, và không kiểm tra cái gì?

Liveness nên phản ánh **một thất bại bên trong instance mà restart có khả năng sửa**: event loop/critical executor bị deadlock không hồi phục, state machine nội bộ fatal, background service lõi kẹt vĩnh viễn, hoặc cơ chế tự giám sát xác định process đã mất khả năng tiến triển.

**Không nên** để liveness fail chỉ vì:

- DB đang bảo trì hoặc có network partition chung.
- Redis/cache chung chậm tạm thời.
- API thanh toán/downstream trả 503.
- Instance CPU cao ngắn hạn nhưng vẫn phục hồi.
- Cấu hình feature flag từ control plane tạm mất kết nối.
- Một nghiệp vụ tùy chọn không khả dụng.

Vì sao? Nếu 10 Tomcat pods cùng gọi DB trong liveness rồi DB down, **cả 10 pods có thể cùng restart**. Khi khởi động lại, mỗi pod còn tạo lại JDBC connections, cache warm-up, classloading/GC, khiến DB đang yếu nhận thêm tải — một **restart storm**.

### 5.1. Liveness check quá nhẹ có tác dụng không?

Một health Servlet chỉ trả 204 xác nhận Tomcat HTTP request path đang có thể xử lý probe. Nó không thể phát hiện mọi deadlock ở business executor hoặc DB. Nếu các requests xử lý qua một shared Executor đã bão hòa, chính probe cũng có thể xếp hàng và timeout rồi gây restart. Vì thế cần:

- Chọn ngưỡng `timeoutSeconds`/`failureThreshold` chịu được latency spike ngắn.
- Giám sát thread pool saturation và queue wait riêng.
- Tách liveness khỏi external dependency.
- Với app rất nhạy cảm, xem xét independent watchdog nhẹ hoặc dedicated management path, nhưng nhớ management-only port có thể xanh trong khi main Connector chết.

Không có liveness probe nào vừa “rẻ, không false positive” vừa phát hiện mọi kiểu failure. Định nghĩa nó theo failure modes **đã thử trên hệ thống thực**.

## 6. Readiness: tiêu chí sẵn sàng nhận traffic

Readiness thường cần kết hợp **trạng thái ứng dụng** và **năng lực tạm thời của instance**:

- Context đã start, routes và security filters cần thiết đã sẵn sàng.
- Các tác vụ khởi tạo bắt buộc đã hoàn thành.
- Cấu hình/secret cần thiết đã load thành công.
- Instance chưa vào trạng thái draining để shutdown.
- Nếu một dependency **thiết yếu cho mọi request** hoàn toàn mất khả năng dùng, có thể cân nhắc chuyển NotReady.
- Nếu backlog/connection pool cạn kéo dài và node không thể phục vụ thêm request, có thể tạm rút khỏi traffic.

Nhưng lựa chọn external dependency phải cẩn thận: nếu database chung lỗi, đánh dấu **mọi Pod NotReady** có thể biến lỗi DB thành “không có endpoint nào”, làm mất cả những chức năng vẫn có thể trả thông tin cache/fallback. Readiness không phải bản sao của dashboard “mọi dependency đều UP”.

### 6.1. Khác biệt giữa fail-closed và graceful degradation

| Tình huống | Readiness có thể nên | Vì sao? |
|---|---|---|
| App chưa load config bắt buộc | Fail | Chưa thể xử lý request đúng |
| Đang drain để rollout | Fail | Không nhận request mới |
| Một instance có corruption/critical pool chết | Fail | Chỉ instance này không còn phục vụ tốt |
| DB chung mất toàn bộ, app mọi route đều cần DB | Quyết định theo ingress/fallback/error contract | Rút hết Pod có thể tạo 503 từ Service, không sửa DB |
| Service email tùy chọn down | Pass nếu core vẫn hoạt động | Giữ chức năng chính khả dụng |
| Cache warming đang chạy nhưng có fallback DB | Có thể pass sau ngưỡng kiểm chứng | Không cần chờ cache 100% nếu SLO vẫn đạt |
| Một batch task nền fail, HTTP route vẫn tốt | Thường pass | Không trộn availability của batch và HTTP |

### 6.2. Readiness flap

Nếu readiness trả 200, rồi 503, rồi 200 liên tục sát ngưỡng, Pod có thể vào/ra Service liên tục. Việc này ảnh hưởng load balancing, session affinity và connection reuse. Cần điều tra căn nguyên, đo p95 probe latency, cân nhắc hysteresis/successThreshold và tránh readiness dựa trên metric biến động từng mili giây.

## 7. Tomcat standalone: không mặc định có health API cho nghiệp vụ

Tomcat có `Lifecycle`, JMX, `Manager`/`Host Manager` khi được triển khai riêng, nhưng **không nên dùng giao diện quản trị làm public liveness/readiness API**. Một servlet container có thể chạy bình thường trong khi WAR `/orders` chưa deploy hoặc Servlet init thất bại.

Thiết kế tốt là tạo **endpoint health nhỏ** trong chính application Context hoặc một component được quản lý có thể kiểm tra đúng application lifecycle:

~~~text
Tomcat connector :8080
   |
   +-- Context /orders
         +-- /health/startup
         +-- /health/live
         +-- /health/ready
         +-- /api/orders
~~~

URL ngoài container tương ứng (ví dụ):

~~~text
http://<pod-ip>:8080/orders/health/startup
http://<pod-ip>:8080/orders/health/live
http://<pod-ip>:8080/orders/health/ready
~~~

Nếu WAR deploy dưới root Context `/` (context path rỗng) thì các đường trên sẽ khác. Nếu sử dụng Tomcat 9 với `javax.servlet.*`, ví dụ Java Jakarta trong phần sau cần chuyển API/target version; Tomcat 10.1/11 dùng `jakarta.servlet.*`.

### 7.1. Không dùng port 8005/Manager thay cho health

Tomcat standalone có thể có shutdown listener theo cấu hình, nhưng nó **không phải HTTP health endpoint** và không nên expose. `/manager/status` có thể yêu cầu authentication/role, có dữ liệu nội bộ; không bật Manager public chỉ để kubelet gọi. Thay vào đó, triển khai WAR/controller health có policy truy cập private phù hợp và quan sát Tomcat JMX qua kênh quản trị riêng.

## 8. Ví dụ Servlet health tối giản, không tạo session

Với **Tomcat 10.1/11** và Jakarta Servlet API, tạo file `HealthServlet.java` bên trong application WAR:

~~~java
package com.example.orders.health;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;

@WebServlet(urlPatterns = "/health/*", loadOnStartup = 1)
public final class HealthServlet extends HttpServlet {

    // Trạng thái chỉ mang tính minh họa trong MỘT JVM.
    // Production nên sử dụng bean/lifecycle service quản lý rõ ràng.
    public static final class State {
        private static final AtomicBoolean STARTED = new AtomicBoolean(false);
        private static final AtomicBoolean READY = new AtomicBoolean(false);
        private static final AtomicBoolean FATAL = new AtomicBoolean(false);

        private State() {}

        public static void startupCompleted() {
            STARTED.set(true);
        }

        public static void acceptTraffic() {
            if (STARTED.get() && !FATAL.get()) {
                READY.set(true);
            }
        }

        public static void beginDrain() {
            READY.set(false);
        }

        public static void fatalFailure() {
            READY.set(false);
            FATAL.set(true);
        }
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        final String path = request.getPathInfo();
        final boolean ok;

        if ("/startup".equals(path)) {
            ok = State.STARTED.get();
        } else if ("/live".equals(path)) {
            ok = !State.FATAL.get();
        } else if ("/ready".equals(path)) {
            ok = State.READY.get() && !State.FATAL.get();
        } else {
            response.sendError(HttpServletResponse.SC_NOT_FOUND);
            return;
        }

        response.setHeader("Cache-Control", "no-store");
        response.setStatus(ok
                ? HttpServletResponse.SC_NO_CONTENT
                : HttpServletResponse.SC_SERVICE_UNAVAILABLE);
    }
}
~~~

Đoạn trên là **ví dụ API/lifecycle minh họa**, không phải production health subsystem hoàn chỉnh. Các phương thức `startupCompleted()` và `acceptTraffic()` phải được gọi từ **phần bootstrap thực sự** sau khi các việc bắt buộc hoàn tất; `beginDrain()` khi chuẩn bị ngừng nhận traffic; `fatalFailure()` chỉ cho lỗi bên trong instance được định nghĩa rõ.

**Cảnh báo:** `@WebServlet` chỉ được quét khi WAR/Context triển khai với annotation processing phù hợp. Nếu tạo Embedded Tomcat bằng `Tomcat.addContext()` ở chế độ programmatic không scanning, cần đăng ký Servlet bằng `Tomcat.addServlet()` và mapping qua `Context` tường minh. Không giả định annotation tự hoạt động trong mọi mode.

### 8.1. Vì sao không tạo HttpSession?

Endpoint `/health/*` không gọi `request.getSession()`, không lấy user cookie và không tạo session mới. Tuy nhiên, **Filter/framework bên ngoài Servlet** có thể làm điều đó. Kiểm tra thực tế bằng `curl -i` xem có `Set-Cookie: JSESSIONID` hoặc redirect login hay không. Health traffic có thể rất lớn trên hàng trăm replicas; tạo session mỗi probe là lãng phí heap và tăng GC.

### 8.2. Có nên gọi database trong code này?

Không trong **liveness**. Với readiness, có thể tích hợp thông tin dependency có deadline ngắn và cache kết quả theo cơ chế riêng, nhưng đừng làm một `SELECT 1` + ba HTTP calls mỗi khi kubelet GET `/health/ready` nếu việc đó tạo tải lớn, đặc biệt khi DB đang yếu. Trạng thái dependency nên được cập nhật bởi health monitor riêng rồi health endpoint **đọc trạng thái đã tính**, với TTL/hysteresis có thiết kế.

### 8.3. Liveness thật sự của process không chỉ là boolean

Trong ví dụ, `State.FATAL` mặc định false nên `/health/live` trả 204 khi Servlet thread chạy được. Điều này **không** phát hiện mọi deadlock hoặc memory leak. Trước production phải xác định failure modes, ngưỡng, status codes và cleanup. Nếu Tomcat không nhận request do hết worker threads, liveness cũng timeout; đó có thể là overload tạm thời chứ không phải deadlock fatal.

## 9. Định thời probe: period, timeout, threshold và startup budget

Các trường phổ biến của Kubernetes Probe:

| Thuộc tính | Vai trò | Điểm cần nhớ |
|---|---|---|
| `initialDelaySeconds` | Chờ trước lần probe đầu tiên | Không phải bảo đảm webapp sẽ ready sau khoảng này |
| `periodSeconds` | Khoảng thời gian giữa các lần thử theo lịch kubelet | Mặc định 10 giây; readiness có thể được probe nhanh hơn khi NotReady |
| `timeoutSeconds` | Timeout mỗi lần probe | Mặc định 1 giây, quá ngắn với node đang CPU-throttled có thể gây false negative |
| `failureThreshold` | Số lần thất bại liên tiếp trước khi coi probe fail | Mặc định 3; liveness/startup fail đủ số dẫn tới restart |
| `successThreshold` | Số lần thành công liên tiếp để chuyển thành success | Mặc định 1; **liveness và startup phải là 1** |
| `terminationGracePeriodSeconds` ở probe | Grace period khi liveness/startup gây termination (nếu hỗ trợ) | Không khai báo ở readiness; đừng nhầm Pod-level grace |

Các giá trị và ràng buộc phải đối chiếu với **API server/Kubernetes version thực tế**. Không dùng YAML probe field mà cluster không hỗ trợ rồi chỉ nhìn thông báo Helm deploy thành công.

### 9.1. Cách tính gần đúng thời gian cho startupProbe

Giả sử sau cold boot trong môi trường test:

~~~text
Từ JVM start đến startup endpoint pass:
  p50 = 34 giây
  p95 = 91 giây
  p99 = 126 giây
  worst-case hợp lệ từng quan sát = 152 giây
~~~

Chọn:

~~~yaml
startupProbe:
  httpGet:
    path: /orders/health/startup
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 36
~~~

Ngân sách **xấp xỉ**:

\[
36 \times 5\ \text{s} = 180\ \text{s}.
\]

Đây là **cách lập ngân sách sơ bộ**, không phải cam kết kubelet giết đúng tại giây 180: còn lịch probe, lần đầu, timeout, start time và độ trễ node. Lập kế hoạch có margin cho image/container startup, CPU throttling và những thay đổi deployment hợp lệ; nếu workload thường cần 12 phút, phải giải thích nghiệp vụ và có tối ưu riêng, không che bằng startupProbe kéo dài vô hạn.

### 9.2. Vì sao liveness nên ngắn hơn startup budget?

Nếu cold start hợp lệ kéo dài tới 150 giây, không nên nâng liveness failure budget lên 150 giây **suốt vòng đời** chỉ để không bị kill lúc khởi động. Với `startupProbe`, sau khi app được coi started, liveness có thể dùng ngưỡng ngắn hơn để phát hiện deadlock/treo thực:

~~~yaml
livenessProbe:
  httpGet:
    path: /orders/health/live
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

Ngưỡng khoảng ba lần đo liên tiếp giúp không restart do **một** spike. Chọn threshold theo lịch sử p99 probe latency và failure mode, không dùng con số 3 như tiêu chuẩn bắt buộc cho mọi hệ thống.

### 9.3. Đặt readiness successThreshold để giảm flap

~~~yaml
readinessProbe:
  httpGet:
    path: /orders/health/ready
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
  successThreshold: 2
~~~

Trong ví dụ, cần hai lần success liên tiếp để trở lại ready **sau khi đã fail**. Điều này giúp giảm đảo trạng thái khi ngưỡng dao động, nhưng cũng kéo dài thời gian phục hồi traffic; nên đo trước/sau canary.

## 10. Manifest Kubernetes tham khảo cho Tomcat WAR /orders

Giả sử container image đã được build hợp lệ, Tomcat lắng nghe `0.0.0.0:8080`, ứng dụng WAR deploy dưới Context `/orders` và **cả ba health endpoints thực sự tồn tại**. Đây là **manifest lab**, không phải deploy-ready production config:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: tomcat-orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: tomcat-orders
  template:
    metadata:
      labels:
        app: tomcat-orders
    spec:
      terminationGracePeriodSeconds: 50
      containers:
        - name: tomcat
          image: registry.example.invalid/tomcat-orders:REPLACE_WITH_APPROVED_TAG
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 384Mi
            limits:
              cpu: "1"
              memory: 768Mi
          startupProbe:
            httpGet:
              path: /orders/health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          livenessProbe:
            httpGet:
              path: /orders/health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /orders/health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
---
apiVersion: v1
kind: Service
metadata:
  name: tomcat-orders
spec:
  selector:
    app: tomcat-orders
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

**Bắt buộc thay** image, CPU/memory budgets, path/port và các ngưỡng bằng cấu hình phù hợp với hệ thống đã được kiểm chứng. Domain `registry.example.invalid` chỉ là placeholder, không phải registry để pull. Nếu WAR deploy tên `ROOT.war` hoặc `Context path=""`, phải bỏ prefix `/orders` khỏi đường probe. `containerPort: 8080` **không** tự đổi Connector port bên trong Tomcat.

### 10.1. Diễn tiến dự kiến của manifest

~~~text
Pod container started
  |
  +--> startupProbe /orders/health/startup -> 503 / connection refused
  |        (liveness và readiness chưa được chạy)
  |
  +--> startup complete -> startupProbe 204
  |
  +--> liveness /orders/health/live -> 204
  |
  +--> readiness /orders/health/ready -> 503 nếu còn warm-up/drain
  |        Pod Ready=False, Service không chọn làm backend thường
  |
  +--> readiness -> 204, đạt successThreshold
           Pod Ready=True theo các Pod conditions khác
           Service có thể route request
~~~

Sự chuyển trạng thái không luôn tức thì: controller/EndpointSlice/LB có độ trễ cập nhật, một số client có keep-alive connections, và readiness gates/containers khác cũng có thể ảnh hưởng Pod Ready. **Không** coi readiness fail là đảm bảo tuyệt đối rằng ngay lập tức **không còn** request mới tới instance.

### 10.2. Lưu ý readiness có thể được thăm dò nhanh hơn period

Kubernetes có thể thực hiện readiness probes dày hơn `periodSeconds` khi container chưa ready để phục hồi nhanh. Do đó, đừng dựa vào công thức `số replicas / periodSeconds` như **trần tuyệt đối** của số request health. Nếu endpoint dùng DB, cần rate limiting/caching và đo traffic thật từ kubelet/ingress/monitoring.

### 10.3. Ngưỡng tài nguyên ở manifest không phải khuyến nghị mặc định

`cpu: 1` và `memory: 768Mi` được viết để minh họa container quotas; ứng dụng WAR có heap, metaspace, direct buffers, thread stacks và startup memory riêng. Nếu memory limit quá thấp, JVM có thể OOMKilled trước khi startupProbe pass. Tăng `failureThreshold` không khắc phục thiếu bộ nhớ; cần phân tích peak RSS/heap/GC và CPU throttling khi warm-up.

## 11. Đường dẫn probe phải khớp Context/Host/port thật

Một HTTP request tới Tomcat đi qua ba tầng:

~~~text
PodIP:8080              -> Connector
/orders                 -> Servlet Context path
/health/ready           -> Servlet mapping trong Context
~~~

Nếu thêm reverse proxy rewrite `/api` thành `/orders` cho user, **kubelet thường đi trực tiếp tới Pod IP**, bỏ qua proxy public. Health probe path phải khớp URL **tại backend**, không nhất thiết public URL. Nếu có `spring.mvc.servlet.path`, Manager app, virtual host hoặc dedicated port, phải tính tất cả các lớp.

### 11.1. Những lỗi đường dẫn phổ biến

| Path probe khai báo | Backend thực | Kết quả có thể |
|---|---|---|
| `/health/ready` | WAR nằm dưới `/orders` | 404; Pod NotReady |
| `/orders/health/ready` | WAR `ROOT.war` | 404; prefix thừa |
| `/actuator/health/readiness` trên main port | Actuator ở management port khác | 404/connection refused |
| `/orders/health/live` | Security bắt login | 302/401/403, probe không đúng semantics |
| `/orders/health/live` qua HTTP | Connector thực là HTTPS | TLS/protocol error |
| `:8080` | Container bind `127.0.0.1` | Kubelet không vào được qua Pod IP |
| `Host` header không khớp Tomcat virtual Host | App ở Host khác | Context mismatch/404 |

### 11.2. HTTP 302 có thể là false positive

Nếu Spring Security/Filter chuyển request `/health/live` sang `/login` bằng 302, kubelet có thể chấp nhận mã 3xx là success hoặc đi theo một số redirects tùy điều kiện. **Đây không phải health thành công.** Cần cấu hình security để health endpoint được truy cập **từ mạng probe được phép** và trả 200/204 trực tiếp; không tắt xác thực cho cả `/manager`/`/actuator/**` hoặc mọi route để chữa 401.

## 12. Spring Boot Actuator trên Embedded Tomcat

Nếu ứng dụng dùng Spring Boot với Embedded Tomcat, thường **không cần tự viết cả ba Servlet health**. Spring Boot Actuator có `ApplicationAvailability`, `LivenessState` và `ReadinessState`; cung cấp các health groups:

~~~text
/actuator/health/liveness
/actuator/health/readiness
~~~

Khi deploy dưới Kubernetes, probes có thể được bật theo môi trường; cũng có thể bật tường minh:

~~~yaml
# Ví dụ Spring Boot Servlet application (thêm actuator dependency).
management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

Để có Actuator, ứng dụng cần **`spring-boot-starter-actuator`** tương ứng version được Boot BOM quản lý và exposure/security phù hợp. Chỉ cấu hình YAML ở app không có Actuator dependency **không** tạo tự động health endpoints.

### 12.1. Trạng thái Spring Boot theo lifecycle

| Giai đoạn | LivenessState | ReadinessState | Ý nghĩa |
|---|---|---|---|
| Đang khởi tạo | `BROKEN` | `REFUSING_TRAFFIC` | Đừng nhận business traffic, HTTP health có thể chưa gọi được |
| App context đã initialized, còn startup tasks | `CORRECT` | `REFUSING_TRAFFIC` | Process có thể sống, nhưng chưa ready |
| Đã ready | `CORRECT` | `ACCEPTING_TRAFFIC` | Cho phép route traffic |
| Graceful shutdown | Thường `CORRECT` | `REFUSING_TRAFFIC` | Ngừng nhận request mới, hoàn tất request cũ |

Đây là mô hình theo tài liệu Boot; thời điểm HTTP Connector thực sự nhận request thay đổi theo bootstrap/shutdown. Trong giai đoạn đầu, HTTP probe có thể nhận `connection refused` thay vì response `503`, và đó vẫn có thể là hành vi hợp lệ để startupProbe chờ.

### 12.2. Health groups trên main server port

Nếu dùng Actuator ở cùng main port và `server.servlet.context-path=/orders`, đường probe thường là:

~~~text
http://<pod-ip>:8080/orders/actuator/health/liveness
http://<pod-ip>:8080/orders/actuator/health/readiness
~~~

Tuy nhiên, cấu hình `management.endpoints.web.base-path` hoặc dedicated `management.server.port` có thể đổi đường đi. Phải xác minh bằng request **từ cùng network path như kubelet**, thay vì lấy URL từ tài liệu rồi dùng ngay.

### 12.3. Actuator ở port riêng có thể báo xanh giả

Giả sử app chính ở `8080` và Actuator management ở `9001`. Port 9001 có thể nhận request probe trong khi thread pool/Connector HTTP chính ở 8080 không nhận traffic. Boot khuyến nghị cân nhắc expose health groups trên **main server port**:

~~~yaml
management:
  server:
    port: 9001
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
~~~

Theo tài liệu Spring Boot, các group này có additional paths mặc định:

~~~text
/livez
/readyz
~~~

Trên servlet application có Context path `/orders`, URL ở **main app port** thường cần prefix Context:

~~~text
http://<pod-ip>:8080/orders/livez
http://<pod-ip>:8080/orders/readyz
~~~

Chúng không biến thành `/orders/actuator/health/...` trên port 8080 nếu đang dùng additional-path; dùng đúng một path đã kiểm tra. Nếu application có URL prefix khác do proxy/Servlet mapping, test thực tế trước khi rollout.

### 12.4. Liveness không thêm dependency chung

Spring Boot không tự đưa tất cả HealthIndicators như database/cache vào `liveness`/`readiness` groups. **Đừng** thêm toàn bộ indicators vào liveness để “kiểm tra đủ”. Nếu database chung mất kết nối, mọi Tomcat pods có thể đồng loạt thất bại liveness và restart; lỗi hạ tầng bên ngoài sẽ bị khuếch đại.

Readiness có thể thêm `customCheck` nếu chức năng đó là điều kiện bắt buộc để phục vụ, nhưng cần hiểu trường hợp mọi replicas cùng chuyển NotReady. Có thể chọn readiness dựa trên trạng thái ứng dụng và dùng các endpoint riêng cho báo động DB/downstream, thay vì bắt orchestration rút hết Pods khi một dependency dùng chung có vấn đề.

## 13. Cấu hình Boot mẫu: startup, readiness và graceful shutdown

Một `application.yml` minh họa Spring Boot/Embedded Tomcat:

~~~yaml
server:
  port: 8080
  address: 0.0.0.0
  servlet:
    context-path: /orders
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s

management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
~~~

Manifest Kubernetes dùng với config này có thể gọi:

~~~yaml
startupProbe:
  httpGet:
    path: /orders/livez
    port: http
  periodSeconds: 5
  failureThreshold: 36
  timeoutSeconds: 2
livenessProbe:
  httpGet:
    path: /orders/livez
    port: http
  periodSeconds: 10
  failureThreshold: 3
  timeoutSeconds: 2
readinessProbe:
  httpGet:
    path: /orders/readyz
    port: http
  periodSeconds: 5
  failureThreshold: 2
  timeoutSeconds: 2
~~~

Startup dùng `/livez` là mô hình Spring Boot docs gợi ý: trước khi app bật Connector, HTTP probe chưa vào được; sau khi LivenessState chuyển `CORRECT` và endpoint phản hồi, startupProbe thành công. Readiness vẫn có thể fail cho tới khi application availability chuyển `ACCEPTING_TRAFFIC`.

**Quan trọng:** Spring Boot 3.x/4.x có thể khác nhau về dependency name, package hoặc đặc tính auto-configuration; luôn đọc docs **nhánh Boot đang dùng**. `spring.lifecycle.timeout-per-shutdown-phase` chỉ giới hạn một phase shutdown của Boot; nó không đặt Kubernetes Pod grace period và không bảo đảm request rất dài sẽ được chạy hết.

## 14. Tomcat standalone trên systemd: process restart khác readiness

Một Tomcat standalone chạy trực tiếp trên Linux có thể do **systemd** giám sát thay vì Kubernetes. Ví dụ fragment service unit:

~~~ini
[Unit]
Description=Apache Tomcat Servlet Container
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=tomcat
Group=tomcat
WorkingDirectory=/opt/tomcat
Environment=JAVA_HOME=/usr/lib/jvm/java-21
Environment=CATALINA_BASE=/var/lib/tomcat
ExecStart=/opt/tomcat/bin/catalina.sh run
Restart=on-failure
RestartSec=5
TimeoutStopSec=60

[Install]
WantedBy=multi-user.target
~~~

Đoạn trên là **ví dụ để hiểu ownership lifecycle**, không phải file unit production copy-paste: đường dẫn, version JDK, `CATALINA_BASE`, quyền file/log/JDK, JVM opts, sandboxing systemd và cách dừng process phải được kiểm tra trong môi trường thực. `Type=simple` nói rằng systemd theo dõi process, **không bảo đảm Context/DB đã ready** ngay lúc unit ở trạng thái active.

### 14.1. systemd restart policy không phải liveness check HTTP

`Restart=on-failure` giúp restart nếu process exit do failure; nó không tự phát hiện `/orders/health/ready` trả 503 hay một Servlet deadlock mà JVM vẫn sống. Nếu muốn systemd watchdog/`Type=notify`, app phải có tích hợp `sd_notify` tương ứng và phát `READY=1`/watchdog heartbeats đúng protocol; chỉ thêm `Type=notify` vào unit mà không có bên gửi notify sẽ khiến startup bị timeout hoặc service không báo ready.

### 14.2. Dịch vụ đứng sau Nginx/HAProxy

Nếu không dùng Kubernetes, load balancer vẫn nên có **HTTP readiness check** tới một URL business-neutral, ví dụ `GET /orders/health/ready` và ngừng route traffic vào instance fail. Cần hiểu health check interval/failure threshold của LB, khả năng drain keep-alive/WebSocket và thời gian cập nhật upstream. Liveness/restart có thể do supervisor khác đảm nhận. Đừng mặc định LB probe và systemd restart có cùng nhiệm vụ.

## 15. Docker HEALTHCHECK so với Kubernetes probes

Dockerfile có thể định nghĩa một health check:

~~~dockerfile
# Fragment bổ sung vào Dockerfile lab đã có Java/Tomcat và curl.
# Lệnh này chỉ đúng nếu image có /bin/sh và curl.
HEALTHCHECK --interval=15s --timeout=3s --start-period=120s --retries=3 \
  CMD curl --fail --silent --show-error \
      http://127.0.0.1:8080/orders/health/ready || exit 1
~~~

Docker HEALTHCHECK báo trạng thái `healthy/unhealthy` theo Docker semantics, nhưng **Docker Engine không tự restart mọi container chỉ vì HEALTHCHECK chuyển unhealthy** trong mọi chế độ vận hành. Restart policy thường dựa vào process exit. Docker Compose, Swarm, Kubernetes hoặc platform của cloud có thể áp dụng những chính sách riêng.

### 15.1. Vì sao Docker HEALTHCHECK không thay Kubernetes startupProbe?

Kubelet chủ yếu hành động theo cấu hình `startupProbe`/`livenessProbe`/`readinessProbe` trong Pod spec, không tự biến Dockerfile HEALTHCHECK thành ba loại probe đó. Docker `--start-period` có semantics riêng, **không tương đương** từng trường Kubernetes `failureThreshold`/`periodSeconds`. Khi chuyển từ Docker Compose sang Kubernetes, cần thiết kế lại mapping theo failure modes thực tế.

### 15.2. Tránh cài curl chỉ để health

Image production tối giản có thể không có shell/curl, đặc biệt distroless. Trong Kubernetes, HTTP GET probe từ kubelet **không yêu cầu curl bên trong image**. Không mở rộng attack surface bằng cách cài thêm cả bộ công cụ quản trị vào image chỉ để có command health; chọn HTTP probe ngoài container nếu phù hợp.

## 16. Graceful shutdown: readiness, EndpointSlice và SIGTERM

Khi rolling deployment hoặc scaling down, một Pod có thể bị đánh dấu **Terminating**. Kubernetes cập nhật EndpointSlice, đặt condition `ready=false` cho terminating endpoints để load balancer tránh gửi traffic thường. Cùng lúc, kubelet chạy `preStop` (nếu có) rồi gửi TERM signal; **thời gian grace period bắt đầu trước khi preStop chạy**.

~~~text
kubectl rollout / Pod deletion / scale down
       |
       v
Pod termination started
       |--> EndpointSlice terminating / ready=false (lan truyền bất đồng bộ)
       |--> kubelet chạy preStop nếu khai báo
       |
       v
SIGTERM tới JVM (PID 1 trong container)
       |
       v
Tomcat/Boot graceful shutdown
       |--> ngừng nhận business traffic mới
       |--> hoàn thành/đóng in-flight work theo time budget
       |--> cleanup JDBC pool, threads, sessions, logs
       |
       v
JVM exits
       |
       +--> nếu quá grace: runtime có thể SIGKILL
~~~

`readinessProbe` fail do app drain cũng có thể giúp loại instance khỏi traffic khi chủ động ngừng nhận request. Nhưng khi Pod đang bị xóa, EndpointSlice termination condition **đã có ý nghĩa**, không nhất thiết phải đợi readinessProbe chạy một lần để đánh dấu rời Service. Dù vậy, việc loại endpoint khỏi Service không bảo đảm mọi ingress/client keep-alive đã ngừng request ngay lập tức.

### 16.1. Một preStop có giới hạn, không lạm dụng sleep

Ví dụ minh họa nếu nền tảng cần một khoảng propagation nhỏ:

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: tomcat
      image: registry.example.invalid/tomcat-orders:REPLACE
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 5"]
~~~

Khi dùng đoạn này, image **phải có** `/bin/sh` và `sleep`. Lệnh `sleep 5` chỉ cho hệ thống thời gian cập nhật routing; bản thân nó **không gọi ứng dụng chuyển NotReady hoặc ngừng nhận request**. Có thể thay bằng một hook được thiết kế an toàn để bắt đầu drain rồi chờ. Không dùng sleep dài thiếu đo đạc: nó **ăn vào tổng `terminationGracePeriodSeconds`**.

### 16.2. Tính tổng thời gian shutdown

Ví dụ giả định:

~~~text
preStop/drain propagation:          5 giây
Tomcat graceful wait requests:     30 giây
Cleanup/log flush/DB pools:        10 giây
Safety margin:                     10 giây
-------------------------------------------
terminationGracePeriodSeconds >=  55 giây (ước tính)
~~~

Không phải mọi giai đoạn tuần tự hoàn toàn; đây là cách lập budget dễ hiểu. Nếu request dài 120 giây nhưng Pod grace chỉ 60 giây, request có nguy cơ bị cắt. Cần chọn timeouts, hợp đồng retry/idempotency và session storage phù hợp, chứ không chỉ tăng Pod grace vô hạn.

### 16.3. PreStop không thay thế xử lý SIGTERM

PreStop có thể bị lỗi/không chạy trong một số sự cố, process có thể bị `SIGKILL` do OOM hoặc node chết. Ứng dụng phải:

- Tránh công việc không idempotent ở shutdown hook.
- Đảm bảo không làm mất dữ liệu giao dịch chỉ ở session RAM.
- Trả pooled DB connections, đóng executors và drain streaming/WebSocket phù hợp.
- Log mốc shutdown để hậu kiểm.
- Có supervisor/termination budget đủ để hoàn tất phần việc hợp lý.

## 17. Thời gian khởi động: tối ưu trước khi tăng failureThreshold

Nếu p99 startup tăng từ 50 giây lên 150 giây sau release, tăng startupProbe budget từ 180 lên 360 giây có thể tránh restart tức thì, nhưng **không giải quyết nguyên nhân**. Cần tìm nơi thời gian tăng:

| Giai đoạn chậm | Quan sát | Hướng xử lý |
|---|---|---|
| Download container image | Pod Pending/ContainerCreating lâu | Registry, image size, layer caching, image pull policy |
| JVM/Tomcat bootstrap | CPU cao, classloading/JIT, thread dumps | Profile startup, size dependencies, CPU request/limit |
| WAR/Context deployment | Annotation scanning/JAR scanning, SCI/Servlet init | Kiểm soát libs/scanning, tránh initializer không cần thiết |
| Spring context initialization | Bean graph, auto-configuration, eager tasks | Startup tracing, tránh network calls không bound |
| DB pool creation | Connection opens chậm, DB connection limits | Connection budget theo fleet, warm-up staggered |
| Schema migration | Lock/migration lâu, nhiều replicas chạy cùng | Dedicated migration job, khóa/coordination và rollout |
| Cache warm-up | DB/Redis/object storage tải nhiều | Batching, preload/cache policy, progressive readiness |
| Insufficient CPU/RAM | CPU throttling, GC/heap, OOMKilled | Correct resources và JVM heap/native budgets |
| External dependency | DNS timeout, TLS/retry kéo dài | Finite timeouts, backoff, phù hợp offline/degraded startup |

### 17.1. Annotation/JAR scanning: tối ưu có kiểm soát

Tomcat deploy WAR và Servlet annotations/SCIs có thể quét libraries; có cấu hình `JarScanner`/`JarScanFilter`. Nhưng **đừng tắt quét toàn bộ** chỉ để startup nhanh hơn: bạn có thể làm mất ServletContainerInitializer, WebSocket hoặc framework discovery, khiến app “started” nhưng chức năng không chạy. Profile đúng thư viện gây tốn thời gian, lọc theo danh sách được kiểm chứng và test WAR startup + routes.

### 17.2. Lazy init và false readiness

Spring lazy bean initialization hoặc Servlet lazy load-on-first-request có thể giảm thời gian đến HTTP 200, nhưng chuyển phần chi phí sang **request người dùng đầu tiên**. Nếu readiness pass trước khi các handler bắt buộc sẵn sàng, p95/p99 lúc canary nhận traffic sẽ xấu. Chỉ chọn lazy init khi có warm-up đáng tin, timeouts và test first-request latency; đo `time-to-first-useful-response` chứ không chỉ JVM uptime.

### 17.3. Startup tasks và DB migrations

Chạy database migration trong **mỗi pod startup** có thể khiến rollout đồng thời tạo lock contention/DDL conflicts. Với nhiều Tomcat replicas, cân nhắc một migration Job được điều phối riêng trước rollout hoặc một chiến lược migration an toàn có lock và backward compatibility. `startupProbe` không thay thế migration coordination; kéo dài failureThreshold cũng không làm DDL an toàn hơn.

## 18. Không đưa tất cả dependency health vào liveness

Mô hình sai:

~~~text
liveness = Tomcat alive
           AND database SELECT 1
           AND Redis PING
           AND payment API HTTP 200
           AND object storage reachable
~~~

Giả sử DB chung mất 40 giây. Liveness thất bại trên mọi instance, kubelet restart cùng lúc, rồi startup lại mở connections khiến DB càng khó phục hồi. Kết quả có thể là:

~~~text
Shared DB outage
     |
     +--> all Tomcat liveness FAIL
             |
             +--> all Pods restarted
                     |
                     +--> connection storm / cache warm-up
                             |
                             +--> DB phục hồi chậm hơn
                                     |
                                     +--> repeat...
~~~

Đường đúng hơn:

- **Liveness:** app/process tiến triển được, không phụ thuộc DB chung.
- **Readiness:** phản ánh khả năng phục vụ traffic hiện tại theo contract, có thể cân nhắc một số dependency thật sự thiết yếu.
- **Dedicated dependency health/metrics:** cảnh báo DB/cache/payment ngoài orchestration restarts.
- **Bulkhead/timeouts/circuit breaker:** tránh một dependency treo làm cạn Servlet threads.
- **Business fallback:** nếu một chức năng có thể giảm cấp nhưng vẫn trả kết quả hợp lệ, đừng rút cả app khỏi Service chỉ vì dependency tùy chọn lỗi.

### 18.1. Cẩn thận với “readiness phụ thuộc DB”

Nếu mọi route đều cần DB và DB đã down, readiness của mọi Pods có thể chuyển false là hợp lý theo một số SLO/fail-closed policies. Nhưng phải hiểu hệ quả: Service không còn healthy endpoints, user có thể nhận 503 từ ingress thay vì response lỗi cụ thể từ app. Nếu một số route như catalog cache vẫn phục vụ được, một readiness chung phụ thuộc DB có thể làm mất cả phần khỏe. Lựa chọn cần dựa trên traffic mix, SLO, failover model và khả năng degrade, không phải “cứ check SELECT 1”.

## 19. Health check và hiệu năng: self-inflicted overload

Tưởng tượng một hệ thống có 200 pods, mỗi pod bị probe cứ 2 giây, và mỗi readiness gọi một query DB. **Chỉ riêng readiness** có thể tạo khoảng 100 queries/s trong điều kiện đều đặn, chưa kể liveness, startup, ingress/LB/monitoring và retry bursts.

Lượng probe thực tế có thể tăng khi Pod NotReady, kubelet retry theo lịch riêng, và test harness/monitoring cũng gọi endpoint. Một health endpoint truy cập DB gây vòng xoáy:

1. DB chậm → health endpoint chậm.
2. Health timeouts → NotReady/Restart nếu liveness cũng phụ thuộc DB.
3. Nhiều pods retry startup và mở lại JDBC connections.
4. DB càng chậm; probes tăng tải khi hệ thống cần giảm tải.

Thiết kế:

- Kết quả readiness có thể được cache ngắn/hysteresis với thời gian stale tối đa có chủ đích.
- External check chạy qua background monitor có deadline và concurrency limit.
- Probe endpoint trả phản hồi tối thiểu từ trạng thái đã tính, không truy vấn lớn.
- Không log INFO mỗi lần health; dùng counters/histograms và sampling.
- Phân biệt health metric và synthetic business transaction checks; synthetic transaction nên chạy tần suất thấp, không chi phối liveness.

### 19.1. Nếu main Connector quá tải?

Probe HTTP cùng Connector có thể bị queue trong Tomcat worker pool, chậm rồi fail dù JVM còn sống. Điều này **có thể** phản ánh không còn năng lực phục vụ user, nhưng restart toàn Pod không nhất thiết tốt hơn giảm tải/bulkhead/backpressure. Đo `currentThreadsBusy`, request executor queue, JDBC waiters, DB locks và CPU throttling. Nếu liveness fail do quá tải tạm thời, điều chỉnh root cause/traffic management chứ không tăng mọi threshold một cách mù quáng.

## 20. Memory, GC và OOMKilled khi khởi động

Một startupProbe không thể cứu process bị OOMKilled trước khi health endpoint hoạt động. Những khoản tiêu thụ bộ nhớ của Tomcat:

- Java heap khi classloading, object graph, caches.
- Metaspace cho WAR/library classes.
- Thread stacks/native allocations.
- Direct buffers, TLS/native memory.
- JSP compilation/temp files nếu dùng JSP.
- Serialized sessions hoặc session restore.
- JDBC/HTTP client pool và startup work queues.

Nếu `kubectl describe pod` ghi `OOMKilled` hoặc `ExitCode 137`, phân biệt memory limit/container OOM với probe-triggered kill. `CrashLoopBackOff` là trạng thái backoff sau nhiều lần restart, **không phải nguyên nhân gốc**. Xem `lastState.terminated.reason`, events, `kubectl logs --previous`, GC/JVM logs và memory peak.

### 20.1. CPU throttling có thể biến startup hợp lệ thành timeout

JVM classloading/JIT và Spring bean initialization có thể tốn CPU đột biến. Nếu pod được cấp quota nhỏ, startup duration p99 sẽ dài hơn môi trường dev không giới hạn. Chọn `resources.requests`/`limits` có căn cứ; đo CPU throttling, node contention và bootstrap tracing. Đừng chỉ mở `startupProbe.failureThreshold` đến hàng nghìn để che CPU starvation.

## 21. Rolling deployment, availability và startup budget

Trong một Deployment, rollout thông thường tạo Pods phiên bản mới, chờ chúng đạt Ready rồi mới giảm số replicas cũ theo cấu hình chiến lược. Startup duration dài ảnh hưởng trực tiếp tới **thời gian rollout** và khả năng giữ đủ capacity khi nâng phiên bản.

~~~text
Version A pods (đang phục vụ)
      |
      +---- rollout version B
                 |
                 +-- New Pod B1 STARTING / NOT READY
                 +-- New Pod B2 STARTING / NOT READY
                 |
                 +-- Khi B1 READY, controller có thể giảm A theo strategy
                 |
                 +-- Khi B2 READY, tiếp tục rollout
~~~

### 21.1. startupProbe không thay readinessProbe

StartupProbe chỉ bảo vệ giai đoạn khởi động khỏi liveness restart sớm; nó **không** nói rằng pod đủ khả năng nhận business traffic. Ví dụ:

~~~text
JVM start:              0 giây
HTTP live endpoint:    25 giây
Required cache warm:   65 giây
readiness success:     70 giây
~~~

Trong thiết kế này, startupProbe có thể pass ở 25 giây và readiness tiếp tục fail tới 70 giây. Nếu chỉ có startupProbe mà không có readinessProbe, Pod có thể được xem ready quá sớm theo các điều kiện khác — làm user requests đến khi cache/route chưa sẵn sàng.

### 21.2. Khi rollout bị treo

Không đoán “Kubernetes bị lỗi” khi `kubectl rollout status` không tiến triển. Các khả năng:

- Image pull không thành công hoặc registry/auth lỗi.
- Process crash sau startup vì config/secret sai.
- StartupProbe path hoặc port sai, app chưa bao giờ pass.
- Startup mất lâu hơn budget và bị kill theo chu kỳ.
- Readiness fail do app state, dependencies hoặc callback init chưa hoàn tất.
- Một sidecar/readiness gate khác vẫn NotReady.
- Deployment `maxUnavailable`/`maxSurge`/resource quota không cho tạo đủ capacity.
- PVC/storage/network policy chặn webapp readiness.

Đo trạng thái theo **Pod events/last termination reason/endpoint status**, không chỉ log app cuối cùng. Việc tăng `progressDeadlineSeconds` có thể cần nếu startup hợp lệ dài, nhưng không nên dùng để giấu bug deployment.

### 21.3. N-1 capacity và probe-triggered removal

Ngay cả khi một pod NotReady, các pod còn lại phải đủ năng lực phục vụ tải đang đến. Nếu mỗi Tomcat đang chạy sát trần threads/JDBC pool, rút một pod khỏi Service có thể đẩy pod còn lại quá tải → readiness fail tiếp → toàn cụm mất backend. Cần **capacity headroom**, admission control, bounded retries và readiness hysteresis; probe chỉ là tín hiệu routing, không tạo công suất mới.

## 22. Quan sát liveness/readiness/startup bằng dữ liệu

Giám sát ít nhất ba nhóm: **trạng thái probes**, **khả năng phục vụ request** và **nguyên nhân nội bộ**:

| Lớp | Metrics/logs/sự kiện | Giúp trả lời |
|---|---|---|
| Kubernetes | Pod Ready, restartCount, lastState reason, probe failures, events | Pod bị rút khỏi traffic hay đang restart? |
| EndpointSlice/Service | Endpoints conditions, ready/serving/terminating | Có backend sẵn sàng được chọn không? |
| Tomcat Connector | `currentThreadsBusy`, `connectionCount`, request/error count | Request probe có bị queue/timeout do threads không? |
| Tomcat Context | Lifecycle state, failed Context deploy, Servlet init errors | WAR đã deploy thật chưa? |
| JVM | Startup duration, CPU throttling, heap/RSS, GC, thread dump/JFR | Chậm do classloading, GC hay CPU? |
| Application | startup milestones, readiness transitions, required task outcomes | Vì sao app còn REFUSING_TRAFFIC? |
| JDBC/DB | Pool active/wait, query p95, connection creation errors | Dependency có làm chậm init hay business traffic? |
| Proxy/LB | 502/503/504, upstream connect/read latency, backend choice | Lỗi đến từ proxy hay Tomcat? |
| Release | Image digest, WAR version, config hash, startup probe version | Lỗi có bắt đầu sau rollout không? |

### 22.1. Không coi restartCount là nguyên nhân gốc

`restartCount=12` nói container đã restart nhiều lần, không giải thích **vì sao**. Phân tích theo:

- `Liveness probe failed` trong Events.
- `Startup probe failed` và ngưỡng khởi động.
- `OOMKilled`, exit code 137.
- Process exit khác 0 do exception/config.
- SIGTERM do rollout/scale-down thông thường.
- Node disruption/preemption.

Một pod có `RestartCount=0` nhưng `Ready=False` liên tục cũng là incident, không nên bị bỏ qua chỉ vì dashboard restartCount xanh.

### 22.2. SLO từ người dùng vẫn là mục tiêu

Readiness đúng giúp LB tránh backend chưa chuẩn bị, nhưng vẫn phải đo:

- Goodput/success rate ở client hoặc ingress.
- HTTP p95/p99, 502/503/504.
- Number of ready replicas và available capacity.
- Time-to-ready p50/p95/p99 cho từng release.
- Số readiness flips/probe failures, service error window.
- Thời gian rollout và số session/request bị gián đoạn khi drain.

`/health/ready` trả 204 không có nghĩa checkout SLO đang đạt; probe thường bỏ qua authentication, DB contention theo endpoint và payload lớn. Dùng **synthetic business transactions** riêng với tần suất phù hợp nếu cần kiểm tra hành vi người dùng, không nhét toàn bộ vào liveness.

## 23. Bảng triệu chứng và nguyên nhân có thể

| Triệu chứng | Giả thuyết ưu tiên | Bằng chứng/lệnh cần xem |
|---|---|---|
| Pod `Running` nhưng `Ready=False` | Readiness 503/timeout/404 hoặc readiness gate fail | `kubectl describe pod`, probe events, endpoint test |
| `CrashLoopBackOff` sau 2 phút mỗi lần | StartupProbe budget không đủ hoặc app crash | Events, lastState, `logs --previous`, startup timeline |
| StartupProbe 404 | Sai Context path/Servlet mapping | WAR name, request URL, Tomcat deploy logs |
| Liveness 302/401 | Security redirect/auth filter sai | `curl -i`, filter chain, headers |
| Health 200 qua localhost, fail qua Pod IP | `server.address=127.0.0.1` hoặc Connector bind loopback | `ss -ltnp` trong Pod namespace |
| Probe TLS handshake fail | Kubelet gọi HTTP vào HTTPS port hoặc ngược lại | Probe `scheme`, Connector SSL configuration |
| Readiness 503 khi DB down toàn cụm | Dependency health quá rộng | DB status, group policy, pods Ready count |
| Liveness fail cùng lúc DB timeout | Liveness phụ thuộc DB | Endpoint code/Actuator health group membership |
| Liveness fail sau CPU spike | Worker threads queue/CPU throttle/GC pause | JFR/GC logs, thread dumps, CPU metrics |
| Pod OOMKilled trước khi health startup | Memory limit không đủ, leak/peak startup | `lastState`, memory peak/heap, image/JDK opts |
| Rollout `ProgressDeadlineExceeded` | New pods không Ready hoặc resource/strategy bottleneck | Deployment events, `kubectl rollout status` |
| Pod Ready nhưng 502 qua ingress | Service targetPort, proxy/network policy, no upstream | Ingress logs, Pod IP connectivity, EndpointSlice |
| Graceful shutdown vẫn có 5xx | LB propagation delay, requests in flight, SIGKILL sớm | Endpoint condition timeline, termination grace, access logs |
| `/actuator/health/readiness` 404 | Chưa có Actuator, wrong path/port/context | Dependency, management port, probe config |
| Management health xanh nhưng app chính chết | Different management Connector/port still alive | Main-port additional paths, main thread pool |
| Readiness ra/vào liên tục | Metric sát threshold, flaky dependency/too-short timeout | Time series, frequency, hysteresis |
| Probe tải cao trong database | Endpoint check quá nặng/tần suất quá lớn | DB query logs, health call rate, caching |

## 24. Runbook điều tra khi probe fail

**Không bắt đầu bằng `kubectl delete pod`** trừ khi có tình huống khẩn cấp và kế hoạch phục hồi rõ. Xóa pod làm mất thread state/log buffers và thường chỉ tạo một pod mới với cùng lỗi.

### 24.1. Lệnh chỉ đọc trong môi trường được cấp quyền

~~~bash
# Thay <namespace>, <pod-name>, <deployment-name> bằng giá trị thật.
kubectl -n <namespace> get pods -o wide
kubectl -n <namespace> describe pod <pod-name>
kubectl -n <namespace> logs <pod-name> -c tomcat --timestamps

# Log từ container instance trước nếu đã restart và log còn khả dụng.
kubectl -n <namespace> logs <pod-name> -c tomcat --previous --timestamps

# Xem rollout/version; các lệnh dưới chỉ đọc trạng thái.
kubectl -n <namespace> rollout status deployment/<deployment-name>
kubectl -n <namespace> get deployment <deployment-name> -o wide
kubectl -n <namespace> get endpointslice -l kubernetes.io/service-name=tomcat-orders
~~~

Các placeholder trong dấu `<...>` là ví dụ, **không** phải shell redirection: phải thay trước khi chạy. Kubernetes RBAC có thể không cho `logs`/`describe` hoặc dữ liệu đã bị log rotation; không cố dùng cluster-admin để vượt ranh giới được giao.

### 24.2. Xác định probe nào fail và hành động nào đã xảy ra

1. Ghi timestamp UTC, pod UID, node, container ID, image digest, release version.
2. Đọc `Events` để thấy thông báo `Startup probe failed`, `Liveness probe failed` hay `Readiness probe failed`.
3. Nếu container restart: xem `lastState`, exit code, `OOMKilled`, `logs --previous`.
4. Nếu không restart nhưng NotReady: kiểm tra readiness HTTP status và Pod readiness gates.
5. Kiểm tra `startupProbe` có tồn tại và thực sự gating liveness/readiness không.
6. Đối chiếu port/scheme/path/Host với Tomcat Context và application route.
7. Nếu probe timeouts, đo main Connector threads, CPU/GC, NodePressure và network.
8. Nếu 503 hợp lệ, đọc tín hiệu application đang drain/warm-up/dependency state.
9. Chỉ sau khi có chứng cứ mới cân nhắc sửa probe thresholds, app logic, DB capacity hay readiness policy.

### 24.3. Kiểm tra endpoint từ đúng vị trí

~~~bash
# Chỉ trong lab hoặc môi trường được phép, từ namespace của container,
# giả sử image có curl:
curl --silent --show-error --include \
  http://127.0.0.1:8080/orders/health/ready
~~~

Test localhost không đủ khi kubelet kết nối tới Pod IP. Nếu container không có curl (distroless), dùng công cụ debug đã được tổ chức cho phép qua pod/service network hoặc `kubectl port-forward` cho smoke test, nhưng hiểu rằng **port-forward có đường mạng khác** với kubelet/Ingress và không chứng minh network policy của production Pod-to-Pod. Không để credentials trong command/history/logs.

### 24.4. Đọc timeline thay vì chỉ chụp một metric

~~~text
11:00:00   Pod container started
11:00:06   JVM/Tomcat bootstrap log
11:00:33   Context /orders started
11:00:35   startupProbe passes
11:00:35   readiness 503 (cache still warming)
11:01:12   readiness 204
11:01:20   Pod Ready=True
11:01:23   First user request routed
~~~

Các mốc là **giả lập**. Nếu Pod mất 80 giây sau readiness pass mới nhận request, có thể do EndpointSlice/LB rollout/capacity; nếu readiness 204 trước cache warm completion, có thể do application logic không phản ánh readiness thật. Ghép log JVM, kubelet, controller và gateway trong cùng timezone.

## 25. Bài thực hành A — startupProbe bảo vệ Tomcat khởi động chậm

**Môi trường:** cụm Kubernetes lab riêng có quyền triển khai ứng dụng test, ít nhất hai replicas khi test failover, WAR/Boot service có health endpoints như mục 8 hoặc 13. Không dùng namespace production, dữ liệu thật hoặc dịch vụ dùng chung không có phép.

### Pha A — baseline cold start

1. Deploy ứng dụng lab và xác minh `/orders/health/live`, `/orders/health/ready`, `/orders/health/startup` trong đúng Context.
2. Ghi thời gian từ `ContainerStarted` tới startup pass và readiness pass.
3. Đọc `kubectl describe pod` và events để biết probe timings.
4. Gửi một request nghiệp vụ thử nghiệm qua Service sau Pod Ready.
5. Đo p95 startup qua nhiều lần chạy **có chủ đích**, không chỉ một lần cache nóng.

### Pha B — mô phỏng startup lâu

1. Trong **application lab**, thêm startup task giả lập `sleep 70s` hoặc cơ chế warm-up mô phỏng và vẫn **không báo startup complete** trước khi task thật hoàn tất.
2. Nếu liveness fail sớm khi **không có startupProbe**, ghi nhận vì sao Pod restart trước khi app kịp init.
3. Bật `startupProbe` với `failureThreshold * periodSeconds` đủ cho 70 giây cộng margin.
4. Quan sát trong lúc startup pending: liveness/readiness chưa chạy, Pod chưa phục vụ traffic.
5. Khi startup pass, readiness tiếp tục chịu trách nhiệm chặn traffic nếu app còn warm-up.
6. Hạ ngưỡng startup trong lab xuống không đủ để kiểm chứng container bị restart do probe timeout; sau đó **khôi phục cấu hình hợp lý**.

### Pha C — ghi bảng kết quả

| Kịch bản | Startup thời gian thực | Startup budget | Restart count | Readiness đầu tiên | Kết luận |
|---|---:|---:|---:|---|---|
| Baseline | ... | ... | ... | ... | ... |
| Slow init, không startupProbe | ... | N/A | ... | ... | ... |
| Slow init, có startupProbe | ... | ... | ... | ... | ... |
| Startup budget cố ý quá ngắn | ... | ... | ... | ... | ... |

Không lấy thời gian restarts làm phép tính đơn giản `period * threshold` một cách chính xác tuyệt đối: scheduling, timeout và runtime cũng ảnh hưởng.

## 26. Bài thực hành B — DB outage, readiness và graceful drain

**Mục tiêu:** thấy được readiness tách khỏi liveness và kiểm chứng ứng dụng không tự restart hàng loạt khi downstream chung lỗi.

1. Dùng một dependency database **giả lập** hoặc instance DB riêng của lab, không đụng môi trường shared/prod.
2. Bảo đảm `/health/live` không gọi DB; readiness có một rule đã định nghĩa rõ cho tình huống DB không phục vụ.
3. Trong lab, đưa DB giả lập vào trạng thái unavailable trong 20–30 giây.
4. Ghi `Ready` pods, liveness status, restartCount, Service endpoints, HTTP errors/goodput.
5. Kiểm tra không có restart storm do liveness check DB.
6. Khôi phục DB; quan sát readiness recovery/hysteresis và thời gian EndpointSlice cập nhật.
7. Bắt đầu graceful termination của **một pod lab** theo quy trình rollout, quan sát `ready=false`, in-flight request completion và SIGTERM/Pod grace.
8. So sánh `terminationGracePeriodSeconds` với thời gian request dài nhất có phép trong lab; không tạo công việc tài chính/đơn hàng thật.
9. Ghi lại thời điểm proxy/Service ngừng chọn pod đang Terminating và những request còn tiếp tục do connection reuse.
10. Tổng kết cơ chế thực sự làm hệ thống giữ SLO: đủ replicas, bounded retries, idempotency, DB recovery và readiness policy.

### 26.1. Các câu hỏi kiểm tra nhận thức

- DB down có luôn khiến readiness fail không? **Tùy hợp đồng nghiệp vụ và degrade policy.**
- DB down có nên khiến liveness fail không? **Thông thường không**, vì restart Tomcat không sửa DB.
- StartupProbe pass có nghĩa Pod đã nhận user traffic chưa? **Chưa chắc**, readiness vẫn có thể fail.
- Pod Ready=True có nghĩa user p99 luôn tốt không? **Không**, đó là điều kiện routing theo probe.
- Readiness fail có restart container không? **Không chỉ vì readiness**, trừ khi process/probe khác cũng dẫn tới restart.
- Kubelet xoá Pod khỏi Endpoints ngay khi app gọi `beginDrain()`? **Không tức thời**, phụ thuộc probe/Pod termination/controller propagation.

## 27. Runbook ứng phó incident production

### 27.1. Khi tất cả Pods đồng loạt NotReady

1. Xác định thay đổi gần nhất: image, config, DB, DNS, ingress, Context path, Secrets.
2. Kiểm tra Pod process có sống không và lỗi từ **readiness** hay **startup/liveness**.
3. Xem dependency chung nào đang fail; nếu DB đang down, đánh giá fallback và không restart mọi Tomcat chỉ để thử.
4. Xác minh health endpoint không cần user authentication/session và không gọi DB quá nặng.
5. Bảo vệ capacity còn lại, áp dụng admission/load shedding theo runbook được phép.
6. Giữ bằng chứng, ghi timeline; khôi phục dependency hoặc rollback config đúng nguyên nhân.

### 27.2. Khi Pods liên tục CrashLoopBackOff

1. Kiểm tra last termination reason: `OOMKilled`, exit code, probe failure hoặc process exception.
2. Nếu startupProbe fail: kiểm tra path, address, port, SSL, WAR deploy, startup timing và CPU quota.
3. Nếu liveness fail sau startup: lấy thread dumps/JFR/GC/CPU/JMX có tác động thấp trước khi restart khi có thể.
4. Nếu OOM: điều tra native memory/heap/threads và limits; tăng probe budget không sửa OOM.
5. Nếu error ngay khi init: xác minh secrets/JDBC/schema/config, không che bằng restart liên tục.
6. Sau sửa, rollout canary và theo dõi startup p95/p99, Ready replicas, errors và restarts.

### 27.3. Khi Pod Ready nhưng user vẫn thấy 502/504

1. Phân biệt proxy có nhận backend endpoints không; `Ready=True` không chứng minh ingress route đúng.
2. Kiểm tra Service `targetPort`, Pod listen address và network policies.
3. Đọc Connector busy threads, request queues, JDBC waits, DB locks và downstream timeouts.
4. Nếu health được phục vụ từ management port khác, test health path **qua main Connector**.
5. Kiểm tra retry amplification/timeout mismatch ở proxy và app; đừng sửa bằng tăng tất cả threads/probe timeouts.
6. Giữ đúng semantics: 502/504 ở proxy có thể không xuất hiện trong Tomcat access log.

## 28. Những anti-pattern cần tránh

| Anti-pattern | Hậu quả | Thay thế tốt hơn |
|---|---|---|
| Dùng cùng một `/health` gọi DB cho cả liveness và readiness | DB down gây restart storm | Liveness nội bộ nhẹ; readiness theo business contract |
| Chỉ dùng TCP port check cho readiness | Port mở dù Context/Servlet chưa phục vụ được | HTTP endpoint ứng dụng có state rõ |
| Không có readiness, chỉ có startupProbe | Startup pass nhưng cache/tasks chưa xong vẫn nhận traffic | Readiness suốt lifecycle |
| Tăng liveness initialDelay lên vài phút để che cold start | Deadlock sau startup bị phát hiện rất muộn | StartupProbe có ngân sách riêng |
| Đặt `timeoutSeconds=1` trên Pod CPU-throttled mà chưa đo | False negatives và restart | Đo probe latency và đặt timeout hợp lý |
| Đặt `failureThreshold=1` ở mọi liveness | Restart do một spike tạm thời | Ngưỡng theo failure budget |
| Cho readiness đổi trạng thái theo CPU từng giây | Flapping, đẩy tải qua lại giữa pods | Hysteresis + admission control |
| Expose `/manager`/JMX ra public để lấy health | Tăng rủi ro quản trị/bảo mật | Health endpoint riêng, network policy |
| Health endpoint tạo session/login cookie | Heap/session churn, probe redirect | Endpoint no-session, 204/200 ngắn gọn |
| Health URL không có Context path | Pod luôn NotReady/CrashLoop | Test backend URL thực trước rollout |
| Health qua cổng Actuator riêng, app chính không nhận HTTP | False healthy | Main-port additional paths nếu phù hợp |
| Thấy `CrashLoopBackOff` liền xóa Pod | Lặp lỗi, mất bằng chứng | Đọc events/lastState/previous logs |
| Tăng startup budget liên tục để sửa OOM | Không giải quyết thiếu memory | Điều tra heap/native/GC/resources |
| Sleep preStop dài hơn grace period | Không còn thời gian drain/Tomcat shutdown | Budget preStop + graceful + cleanup |
| Đánh dấu tất cả Pods NotReady khi một service tùy chọn lỗi | Mất cả chức năng khỏe | Phân loại dependency bắt buộc, degrade |
| Probe làm SQL/HTTP calls nặng cho mỗi request | Tạo thêm tải đúng lúc downstream yếu | Cache health state, deadline, low-cost checks |
| Gọi `/health/ready` trả 200 vì PID còn sống | Cho traffic vào app chưa warm | Separate ready flag từ lifecycle thật |
| Cho tất cả replicas migrate DB lúc startup | Lock contention, rollout block | Điều phối migration riêng/leader strategy |
| Đo localhost thay cho Pod IP | Bỏ sót bind/network policy | Kiểm thử từ network path tương ứng kubelet |
| Chỉ nhìn HTTP probe 204, không nhìn client SLO | Readiness xanh nhưng user 504 | Kết hợp proxy, Tomcat, DB và synthetic traffic |

## 29. Checklist trước khi đưa health probes lên production

- [ ] Đã viết rõ **khái niệm liveness/readiness/startup** và hành động mong đợi cho từng trạng thái.
- [ ] Không đặt database/cache/downstream chung vào liveness theo cách gây restart cả fleet.
- [ ] StartupProbe có budget dựa trên **cold-start p95/p99** và đủ margin được đo.
- [ ] Liveness timeout/failureThreshold chịu được spike ngắn nhưng vẫn phát hiện kẹt thực.
- [ ] Readiness có state lifecycle, không chỉ trả 200 khi port mở.
- [ ] Endpoint health chạy nhẹ, không tạo `HttpSession`, không redirect login và không lộ secrets.
- [ ] HTTP status thành công trả 200/204 trực tiếp, thất bại 503, không chỉ status 200 kèm JSON `"DOWN"`.
- [ ] Probe path bao gồm đúng Tomcat Context path, Spring MVC path/Actuator path nếu có.
- [ ] Port và scheme đúng Connector, app bind địa chỉ Pod IP có thể truy cập được khi dùng HTTP kubelet probe.
- [ ] Nếu dùng Host-based virtual hosting, probe `Host` header đã được thiết kế rõ.
- [ ] Có kiểm tra TLS/forwarded headers ở ingress, không dựa health response qua management port làm bằng chứng main port khỏe.
- [ ] Nếu dùng Spring Boot, Actuator health groups/liveness/readiness được bật với dependency/security và đúng port.
- [ ] Nếu dùng Tomcat standalone, không dùng shutdown port/Manager webapp công khai làm health API.
- [ ] Phân biệt Docker HEALTHCHECK, systemd process restart và Kubernetes probes.
- [ ] Tính đúng `successThreshold`/`failureThreshold` và không dùng các giá trị không được API chấp nhận.
- [ ] Không bật probe-level termination grace trên readiness.
- [ ] Pod grace đủ cho preStop, graceful shutdown, inflight work và cleanup có margin.
- [ ] Khi Pod terminating, hiểu EndpointSlice `ready=false` và thời gian lan truyền LB không tức thời.
- [ ] Hệ thống có capacity khi N-1 replicas, chính sách session/connection draining và retry có giới hạn.
- [ ] Readiness không phụ thuộc tất cả dịch vụ tùy chọn và không rút cả fleet trong sự cố chung không cần thiết.
- [ ] Metrics có time-to-ready, probe latency/failures, restarts, OOMKilled, Pod Ready và client SLO.
- [ ] Đã thử image pull cold start, CPU throttling, DB timeout, Pod kill và graceful rollout trên staging/lab.
- [ ] Có runbook khi health endpoint 404/401/302, pod NotReady hoặc CrashLoopBackOff.
- [ ] Có canary và rollback nếu restart count/readiness flap/client errors tăng.
- [ ] Không cấp quyền quản trị/cluster-admin hay log session tokens trong quá trình probe diagnostics.

## 30. Tổng kết

- **Liveness** trả lời “instance có cần restart không?”, **readiness** trả lời “có nên nhận traffic mới không?”, và **startupProbe** bảo vệ khoảng thời gian khởi tạo hợp lệ trước khi liveness/readiness định kỳ được chạy.
- Tomcat process đang chạy hoặc Connector port mở **không chứng minh** Context, Servlet, Spring beans, cache và nghiệp vụ đã ready.
- `startupProbe` thất bại đủ ngưỡng dẫn tới restart; `livenessProbe` thất bại đủ ngưỡng cũng dẫn tới restart; `readinessProbe` thất bại làm instance bị đánh dấu không sẵn sàng cho Service traffic nhưng **không tự restart** container.
- Startup budget nên dựa trên thời gian khởi động **đã đo**, có margin; không dùng timeout lớn để che CPU/memory, Java classloading, schema migration hoặc lỗi init.
- Liveness phải nhẹ và **không gắn trực tiếp vào sức khỏe một dependency chung**. Readiness có thể xét dependency thiết yếu nhưng phải hiểu tác động nếu tất cả replicas cùng bị rút khỏi Service.
- Spring Boot Actuator cung cấp liveness/readiness health groups; với management port riêng, kiểm tra thêm đường trên **main Connector** để tránh báo xanh giả.
- Đường health HTTP phải khớp **IP/port, scheme, Context path và servlet mapping** mà kubelet thực sự gọi. Không dùng localhost/container shell như bằng chứng duy nhất.
- Khi terminate Pod, cần hiểu EndpointSlice, preStop, SIGTERM và `terminationGracePeriodSeconds`; readiness không thay thế graceful shutdown.
- Quan sát **client SLO, capacity của các replicas còn lại, Pod events, restart causes, Tomcat Executor, DB và CPU/GC** để biết probes thực sự đang giúp hay đang tạo lỗi mới.

## Tài liệu tham khảo

- [Kubernetes — Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)
- [Kubernetes — Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Spring Boot — Actuator Endpoints, Kubernetes Probes and Application Availability](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html)
- [Spring Boot — Application Events and Listeners](https://docs.spring.io/spring-boot/reference/features/spring-application.html)
- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — The Context Container](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Jakarta Servlet 6.1 — HttpServlet API](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/httpservlet)
- [Dockerfile Reference — HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck)
- [systemd.service Reference](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)

Một cấu hình probe đúng không chỉ làm dashboard chuyển xanh. Nó phải giúp hệ thống **không đón traffic quá sớm, không restart vô ích và có đủ thời gian thoát ra an toàn** khi một Tomcat instance bị lỗi hoặc được thay thế. Phân biệt rõ ba tín hiệu và kiểm thử theo đúng network path, cold-start latency và failure modes của ứng dụng là cách xây dựng availability có thể đo được trong production.
