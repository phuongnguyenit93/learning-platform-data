# Graceful shutdown và thời hạn dừng của ứng dụng

Khi một ứng dụng **Spring Boot chạy Apache Tomcat nhúng** được triển khai lại, autoscaler thu hẹp số replica, máy chủ được bảo trì hoặc một container nhận tín hiệu kết thúc, tiến trình JVM không nên bị dừng ngay giữa một request đang ghi dữ liệu. Mặt khác, nếu chỉ chờ cho đến khi mọi kết nối tự đóng, một kết nối WebSocket sống hàng giờ hoặc một tác vụ nền bị treo có thể khiến ứng dụng không bao giờ thoát. **Graceful shutdown** là cách điều phối khoảng thời gian chuyển từ trạng thái đang phục vụ sang ngừng nhận công việc mới, hoàn tất hoặc xử lý an toàn công việc đang dở, giải phóng tài nguyên và kết thúc trong giới hạn đã định.

Bài thuộc chương **Spring Boot** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Trọng tâm là việc Spring Boot điều khiển vòng đời **Tomcat embedded**, phối hợp với Connector, Servlet, request/response, WebSocket, thread pool, JNDI hoặc database pool, cùng các môi trường triển khai như systemd, Docker và Kubernetes. Kỹ thuật tương tự có thể áp dụng cho ứng dụng Spring Boot dùng một web server khác, nhưng **cơ chế xử lý kết nối của Tomcat, Jetty, Undertow và Reactor Netty không hoàn toàn giống nhau**.

Trong các ví dụ, ứng dụng sử dụng Spring Boot có hỗ trợ cấu hình graceful shutdown (được giới thiệu từ nhánh Boot 2.3) và Tomcat tương thích với phiên bản Spring Boot được chọn. Spring Boot 2 thường gắn với Java EE/Servlet namespace javax; Spring Boot 3 và các nhánh Jakarta tương ứng dùng jakarta. Không trộn dependency Tomcat, Servlet API hoặc cấu hình từ các major versions khác nhau. **Hãy cấu hình chế độ shutdown tường minh thay vì suy đoán mặc định của một phiên bản.**

Mục tiêu của bài:

1. Giải thích chính xác graceful shutdown **bảo vệ điều gì** và không bảo đảm điều gì.
2. Hiểu đường đi từ SIGTERM/JVM shutdown đến Spring ApplicationContext và Tomcat Connector.
3. Cấu hình **server.shutdown** và **spring.lifecycle.timeout-per-shutdown-phase** đúng ý nghĩa.
4. Tính ngân sách shutdown giữa Spring, Kubernetes/systemd, proxy và công việc nền.
5. Thiết kế readiness, traffic drain, xử lý HTTP async, SSE, WebSocket và background jobs.
6. Kiểm thử việc dừng dưới tải, xác minh log/metrics và xây runbook sự cố production.

## 1. Graceful shutdown không đơn giản là gọi stop()

So sánh hai cách kết thúc:

| Tiêu chí | Dừng đột ngột | Graceful shutdown |
|---|---|---|
| Request đang chạy | Có thể bị ngắt trước khi trả response | Được tạo cơ hội hoàn thành trong thời hạn |
| Request mới | Có thể tiếp tục được gửi đến node trước khi nó biến mất | Cần ngừng nhận/định tuyến request mới có kiểm soát |
| Transaction và ghi dữ liệu | Có thể bị ngắt ở điểm chưa an toàn | Cần timeout, transaction semantics và xử lý retry/idempotency |
| WebSocket/stream dài hạn | Kết nối có thể rơi đột ngột | Có chiến lược đóng hoặc thông báo reconnect; không thể chờ vô hạn |
| Background worker | Có thể bị giết giữa job | Có chính sách ngừng nhận việc, hoàn tất hoặc bàn giao |
| Connection pools, thread pools | Kernel dọn sau khi process chết, nhưng ứng dụng không kịp phối hợp | Có cơ hội thực hiện lifecycle callbacks và giải phóng resources |
| Thời gian kết thúc | Thường nhanh nhưng gây gián đoạn | Có giới hạn, sau đó cần chính sách buộc dừng |

**Graceful shutdown không tự tạo exactly-once processing**, không thay thế database transactions và không bảo đảm tất cả request thành công. Một request có thể đã commit vào database nhưng client chưa nhận response trước khi mạng đứt; client retry có thể ghi trùng nếu operation không idempotent. Cần thiết kế các endpoint nhạy cảm với retry bằng idempotency key hoặc cơ chế nghiệp vụ tương đương.

### Bốn mục tiêu cần đồng thời đạt

- **Stop accepting:** ngừng tiếp nhận công việc mới vào instance chuẩn bị dừng.
- **Drain:** cho công việc đang chạy thời gian hoàn tất hoặc kết thúc an toàn.
- **Release:** đóng connectors, sessions, executors, database pools và các tài nguyên cần giải phóng.
- **Bound:** tiến trình vẫn phải kết thúc trong **shutdown budget** của hạ tầng.

Một cấu hình có thời gian chờ dài nhưng vẫn cho proxy gửi request mới vào node, hoặc không đóng producer công việc nền, **chưa phải một hệ thống graceful shutdown đầy đủ**.

## 2. Những sự kiện nào có thể bắt đầu shutdown?

Một ứng dụng Spring Boot có thể bước vào quy trình dừng khi:

- Process nhận **SIGTERM** và JVM thực thi các shutdown hooks đã đăng ký.
- Container runtime/Kubernetes yêu cầu container dừng.
- systemd gửi tín hiệu dừng khi stop/restart service.
- Code quản trị chủ động đóng Spring ApplicationContext bằng API hợp lệ.
- Một orchestration tool yêu cầu rolling update hoặc scale down.
- Spring Boot kết thúc sau tác vụ không chạy web server (mô hình CLI/batch khác).

Những trường hợp **không nên kỳ vọng graceful**:

- **SIGKILL**, ví dụ kill -9, hoặc container bị OOMKilled.
- Máy mất điện, kernel panic hoặc JVM crash cứng.
- Process bị container runtime/OS buộc kết thúc do hết thời gian grace.
- JVM bị halt trực tiếp theo cách bỏ qua shutdown hooks.
- Network partition làm một node không nhận được quyết định điều phối kịp thời.

Khi cần khả năng khôi phục sau các trường hợp trên, phải dựa thêm vào **durable messaging, database transactions, idempotency, lease/visibility timeout và health checks**. Không gán toàn bộ tính đúng đắn dữ liệu cho một shutdown callback có thể không được gọi.

## 3. Luồng shutdown từ hạ tầng đến Tomcat và Spring

~~~mermaid
flowchart TD
    X["SIGTERM / ApplicationContext.close()"] --> J["JVM/Spring shutdown lifecycle"]
    J --> S["Spring ApplicationContext bắt đầu đóng"]
    S --> L["LifecycleProcessor dừng các SmartLifecycle beans theo phase"]
    L --> T["Boot graceful web-server shutdown: Tomcat"]
    T --> N["Connector không nhận thêm request mới"]
    T --> D["Yêu cầu đang xử lý có cơ hội hoàn thành"]
    L --> B["Background consumers / schedulers / executors ngừng"]
    B --> R["Cleanup: clients, data sources, resources"]
    D --> Z["Tomcat stop/destroy, JVM exit"]
    R --> Z
    Z --> O{"Trong thời hạn hạ tầng?"}
    O -->|Có| OK["Exit bình thường"]
    O -->|Không| K["Bị buộc dừng; công việc dang dở cần recovery"]
~~~

Sơ đồ cho thấy **các trách nhiệm**, không phải mọi mũi tên đều thực hiện nối tiếp tuyệt đối. Spring xử lý các nhóm SmartLifecycle theo phase, bean có cùng phase có thể dừng song song, và những loại cleanup khác có trình tự riêng. Trong một số chế độ, shutdown của web server được đặt ở nhóm phase dừng sớm để hoàn tất requests trước khi các dependency bị đóng.

**Spring Boot điều phối web-server shutdown, còn code ứng dụng vẫn chịu trách nhiệm cho tài nguyên do nó tạo**. Một HttpClient, message consumer, thread pool hoặc job scheduler tự tạo sẽ không tự nhiên có đúng quy tắc drain chỉ vì đã bật graceful Tomcat.

### Thứ tự về mặt ý nghĩa

1. Hạ tầng chuyển instance sang trạng thái không nên nhận traffic mới, hoặc bắt đầu quy trình drain.
2. Spring Boot/embedded Tomcat bắt đầu dừng nhận và xử lý yêu cầu mới theo cơ chế của version.
3. Những request đang chạy được phép tiếp tục cho đến khi xong hoặc hết thời gian.
4. Spring tiếp tục dừng các lifecycle components; các bean có cleanup được xử lý theo lifecycle.
5. Tiến trình thoát. Nếu chưa thoát trước grace period của OS, OS/runtime có thể kết thúc cưỡng bức.

Trong production, **độ trễ lan truyền của load balancer và Kubernetes endpoints** có thể khiến request mới vẫn tới node ngay sau khi nó bắt đầu đóng. Vì vậy chỉ bật graceful trong JVM mà không có traffic-drain strategy vẫn có thể gây connection refused/502 ở thời điểm rollout.

## 4. Hai property trung tâm của Spring Boot

Ví dụ application.yml:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Hoặc application.properties:

~~~properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
~~~

| Thuộc tính | Ý nghĩa | Điểm phải hiểu đúng |
|---|---|---|
| server.shutdown | Chọn chế độ dừng web server, ví dụ graceful hoặc immediate theo phiên bản | Không tự điều phối external load balancer hay mọi background worker |
| spring.lifecycle.timeout-per-shutdown-phase | Khoảng thời gian chờ cho **mỗi phase** của các SmartLifecycle beans khi dừng | Không phải timeout tổng của cả JVM/process |

Giá trị 30s chỉ là ví dụ. Một endpoint xử lý trong 1 giây không nhất thiết cần 30 giây; một hệ thống nhận batch dài 5 phút không thể cứ tăng timeout rồi bỏ qua termination deadline của Kubernetes. Hãy chọn timeout dựa trên SLO, p99 latency, loại công việc, resource dependency và giới hạn bên ngoài.

### “Per shutdown phase” là điểm dễ nhầm

Nếu có nhiều nhóm SmartLifecycle phase cần chờ, **tổng thời gian Spring dừng có thể vượt 30 giây** khi timeout-per-shutdown-phase=30s. Sau đó còn có bean destruction, log flushing, JVM exit và các bước khác. Cũng có những thành phần trả callback sớm, nên thực tế có thể ngắn hơn ngưỡng.

**Không được viết phép so sánh đơn giản “Kubernetes terminationGracePeriodSeconds = 30 vì Boot timeout = 30s”**. Phải tính thêm khoảng chờ preStop, deregistration, nhiều phases, cleanup và safety margin.

### Không nên chỉ dùng @PreDestroy để chờ mọi thứ

@PreDestroy có ích cho cleanup một resource cụ thể, nhưng không phải một cơ chế tổng quát để ngừng nhận job mới và đợi nhiều jobs đang chạy có deadline. Với thành phần cần coordinated drain, cân nhắc **SmartLifecycle**, khả năng ngừng consumer và backpressure rõ ràng.

## 5. Timeline minh họa và những loại timeout khác nhau

~~~text
T = 0s     Kubernetes bắt đầu terminate Pod / systemd stop
T = 0..5s  preStop và endpoint propagation (nếu thiết kế có)
T = 5s     SIGTERM tới JVM
T = 5..30s Tomcat và các SmartLifecycle components drain
T = 30..35s Cleanup và process exit
T = 40s    Ví dụ thời hạn kết thúc do hạ tầng cấp
~~~

Timeline là **mô hình thiết kế**, không phải thời gian bảo đảm của mọi hệ thống. Trên Kubernetes, preStop nằm **trong** termination grace period; sự lan truyền EndpointSlice/kube-proxy/ingress có độ trễ biến thiên, không có con số cố định 5 giây. Ở systemd, timeout stop của service có semantics và tín hiệu riêng.

Một cách lập ngân sách bảo thủ:

~~~text
T_termination_budget
  > T_preStop + T_drain_app_max + T_cleanup + T_margin
~~~

Nhưng nếu Spring có nhiều shutdown phases, cần dùng **tổng giới hạn thực tế của các phases**, không thay bằng một timeout-per-shutdown-phase đơn lẻ. Nếu một giai đoạn được thực hiện song song, không cộng đôi thời gian; phải quan sát actual timeline và lấy worst case hợp lý.

### Timeout của request không phải timeout của shutdown

- **server connection timeout** không phải deadline cho mọi Servlet request.
- **Read timeout của JDBC/HTTP client** ảnh hưởng thời gian giữ tài nguyên khi gọi downstream.
- **Transaction timeout** điều khiển phạm vi nghiệp vụ/database tương ứng.
- **spring.lifecycle.timeout-per-shutdown-phase** là ngân sách lifecycle của Spring phase.
- **terminationGracePeriodSeconds** / **TimeoutStopSec** là ngân sách bên ngoài mà runtime/OS cấp.

Một truy vấn database treo 120 giây có thể vượt thời hạn drain 30 giây dù tất cả HTTP Connector settings trông hợp lý. Thiết kế timeouts phải **cùng một mô hình deadline** thay vì cài ngẫu nhiên ở từng lớp.

## 6. Tomcat xử lý HTTP request thế nào khi bắt đầu dừng?

Khi Spring Boot điều phối graceful shutdown cho embedded Tomcat, mục tiêu là **ngừng chấp nhận yêu cầu mới** và cho các requests đang xử lý cơ hội hoàn tất trong khoảng thời gian đã cấp. Cơ chế cụ thể có thể liên quan tới việc pause/stop Connector và xử lý các connections hiện có; cần kiểm tra bản Tomcat và Spring Boot thực tế.

Phân biệt những đối tượng sau:

| Đối tượng | Có thể xảy ra khi shutdown | Cách kiểm chứng |
|---|---|---|
| TCP connection chưa được mở | Không thể kết nối được, có thể nhận connect refused/timeout tại client/proxy | Upstream connect errors, socket state |
| HTTP request mới trên TCP connection cũ | Có thể bị từ chối/đóng tùy protocol và thời điểm | Test HTTP/1.1 keep-alive, HTTP/2 |
| HTTP request đã vào Servlet | Có cơ hội trả response nếu kết thúc trong grace period | Status/body và request ID |
| Request vừa đến trong lúc Connector pause | Có race giữa routing, accept và shutdown | Access log, proxy retries, 502/503 |
| Async Servlet request | Không nhất thiết kết thúc khi worker thread rời Servlet method | Async completion/timeout listener |
| WebSocket/SSE | Có vòng đời vượt request-response truyền thống | Session close, reconnect, streaming timeout |

Đừng giả định **mọi request được gửi sau SIGTERM đều phải trả 503**. Tùy Tomcat/proxy và thời điểm, client có thể gặp connection reset, EOF, 503 hoặc một request hoàn thành bình thường. Bài test graceful shutdown đúng phải quan sát cả **network behavior và tính đúng đắn nghiệp vụ**, không chỉ một HTTP status.

### Keep-alive và HTTP/2

HTTP/1.1 keep-alive cho phép nhiều requests trên một TCP connection; HTTP/2 multiplex nhiều streams đồng thời. “Ngừng accept TCP connections mới” không tự nói rõ có tiếp nhận **request mới trên connection cũ** không. Điều đó phụ thuộc Connector/protocol handler và cách graceful được triển khai trong phiên bản đang dùng. Kiểm thử client thực đang dùng HTTP/1.1, HTTP/2 và proxy termination để biết node đã thật sự ngừng nhận công việc mới hay chưa.

### Servlet request kết thúc không đồng nghĩa transaction thành công

Một Servlet có thể đã gửi một phần body hoặc đã commit database transaction khi shutdown bắt đầu. Nếu client bị mất kết nối ở bước cuối, không thể dựa vào HTTP timeout để biết dữ liệu đã được ghi hay chưa. Thiết kế thanh toán, tạo đơn và gửi email cần idempotency key, transaction boundary và cơ chế truy vấn trạng thái sau retry.

## 7. Spring lifecycle phases và SmartLifecycle

Trong Spring ApplicationContext, **SmartLifecycle** cung cấp hook cho start/stop theo phase. Những beans có phase cao hơn thường được **dừng trước** những beans có phase thấp hơn; trong cùng phase, lifecycle processor có thể phối hợp nhiều callbacks. Bean thực hiện stop(Runnable callback) phải gọi callback khi thực sự hoàn tất bước dừng của nó, để Spring biết có thể tiếp tục.

Một số chi tiết dễ mắc lỗi:

- getPhase() không phải timeout tính theo giây.
- stop(Runnable callback) không được bỏ quên callback dù cleanup thất bại.
- Không chặn vô hạn bên trong stop; cần deadline và recovery policy.
- Dependency destruction theo Spring bean lifecycle có thể xảy ra sau các SmartLifecycle phases; thiết kế thứ tự sao cho **database/pool vẫn còn hoạt động khi request đang drain**.
- Không cho background producer tiếp tục tạo job mới trong khi consumer và resource pools đang tắt.

### Ví dụ một worker nhận job trong cùng JVM

Đoạn Java sau minh họa cách một service nhỏ dùng SmartLifecycle để **ngừng nhận job mới, chờ công việc đã gửi và báo hoàn tất**. Giới hạn 15 giây là chính sách cho worker riêng, không phải timeout của Tomcat Connector.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.context.SmartLifecycle;
import org.springframework.stereotype.Component;

@Component
public final class BackgroundJobGate implements SmartLifecycle {
    private final AtomicBoolean running = new AtomicBoolean(false);
    private final ExecutorService workers = Executors.newFixedThreadPool(4);

    public boolean submit(Runnable task) {
        if (!running.get()) {
            return false;
        }
        try {
            workers.execute(task);
            return true;
        } catch (RejectedExecutionException rejected) {
            return false;
        }
    }

    @Override
    public void start() {
        running.set(true);
    }

    @Override
    public void stop(Runnable callback) {
        running.set(false);
        workers.shutdown(); // Không nhận thêm nhiệm vụ vào pool.

        Thread waiter = new Thread(() -> {
            try {
                if (!workers.awaitTermination(15, TimeUnit.SECONDS)) {
                    // Chỉ interrupt khi công việc hỗ trợ hủy an toàn;
                    // job durable phải được phép chạy lại ở node khác.
                    workers.shutdownNow();
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                workers.shutdownNow();
            } finally {
                callback.run();
            }
        }, "background-job-drain");
        waiter.setDaemon(true);
        waiter.start();
    }

    @Override
    public void stop() {
        running.set(false);
        workers.shutdown();
    }

    @Override
    public boolean isRunning() {
        return running.get();
    }

    @Override
    public int getPhase() {
        return 0;
    }
}
~~~

**Giới hạn của ví dụ:** Task queue do Executors.newFixedThreadPool tạo mặc định không bị giới hạn số phần tử, nên ví dụ này **không đủ an toàn để dùng nguyên dạng production**. Nên dùng bounded queue, backpressure, tracking và metrics. shutdownNow yêu cầu interrupt hợp tác và **không bảo đảm job đã kết thúc hoặc dữ liệu đã rollback**; nếu job có side effects, phải dùng durable queue, idempotency và lease/retry policy. Cờ running trong ví dụ là cơ chế nhận việc đơn giản, không phải hàng rào nguyên tử tuyệt đối giữa submit và stop; kiểm tra race trong test.

Với ứng dụng có nhiều managed executors/schedulers, ưu tiên thành phần và cấu hình task execution mà Spring quản lý thay vì tự viết toàn bộ quản trị threads. Nếu dùng own ExecutorService, code chủ sở hữu vẫn phải thiết kế startup, stop, timeout, metric và close của executor.

### Phân biệt stop và close

SmartLifecycle.stop dùng để **phối hợp giai đoạn dừng**, còn các callback như @PreDestroy/DisposableBean thường dùng để release resources trong phase hủy bean. Một component vừa tiêu thụ messages vừa sở hữu connection có thể cần ngừng nhận messages trước, đợi xử lý, sau đó mới đóng connection. Nếu đóng database pool từ @PreDestroy của một bean khi các request cần nó vẫn đang chạy, có thể gây lỗi ngay trong graceful period.

## 8. @PreDestroy: sử dụng đúng phạm vi

Ví dụ cleanup một external client được tạo trong bean:

~~~java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
public final class MyExternalClientHolder {
    private final MyExternalClient client;

    public MyExternalClientHolder(MyExternalClient client) {
        this.client = client;
    }

    @PreDestroy
    public void close() {
        client.close();
    }
}
~~~

Ở đây MyExternalClient là **kiểu minh họa**, không phải class có sẵn trong Spring. Với Spring Boot 2/Java EE tương ứng, annotation package có thể là javax.annotation hoặc dependency phù hợp. Nếu muốn code biên dịch phải thay bằng client cụ thể hoặc một interface đã định nghĩa.

### Những điều @PreDestroy không làm

1. Không tự gửi readiness = false tới Kubernetes.
2. Không chặn proxy tiếp tục điều phối requests tới Pod.
3. Không chờ tất cả HTTP requests hoặc background jobs khi chưa có coordination riêng.
4. Không bảo đảm chạy khi JVM nhận SIGKILL hoặc host mất điện.
5. Không tự quản rollback một transaction đã thực thi một phần bên ngoài database.

Nếu resource đóng sau khi request drain hoàn tất, @PreDestroy có thể rất hợp lý. Nếu việc dừng đòi hỏi nhiều pha (pause intake → await tasks → close client), hãy tổ chức bằng SmartLifecycle hoặc lifecycle manager tương đương, có test timeout/exception.

## 9. Database transactions và các dependency dùng chung

Đối với HTTP request đang chạy, nhiều service cần:

- JDBC Connection/JPA EntityManager.
- Kafka/RabbitMQ/NATS client hoặc producer.
- Redis/cache client.
- HTTP/gRPC client gọi downstream.
- Executor để xử lý callback và log/tracing pipeline.

Một request chỉ có thể hoàn thành nếu **những dependency cần thiết vẫn sống đến thời điểm request kết thúc**. Vì vậy thứ tự dừng sai có thể phá graceful shutdown:

~~~text
T=0    Request /pay đang xác thực giao dịch
T=1    Spring bắt đầu graceful drain
T=2    Database pool bị đóng sớm
T=3    Request /pay ném lỗi khi commit
T=4    Client retry và có nguy cơ trạng thái khó xác minh
~~~

Một trình tự hợp lý thường là:

1. Node không nhận công việc mới.
2. Cho requests và các job đã nhận hoàn tất hoặc bàn giao theo policy.
3. Ngừng background consumers/producers đúng thứ tự.
4. Đóng pool và resources sau khi không còn người dùng hợp lệ.

Điều này **không chứng minh mọi dependent bean tự có đúng phase**. Hãy kiểm tra các Spring lifecycle beans, custom components, frameworks và version đang dùng. Một startup hook, @PreDestroy hoặc listener tự viết cũng có thể làm hỏng thứ tự.

### Deadline ở client phải nhỏ hơn shutdown budget phù hợp

Nếu một REST request gọi downstream HTTP với read timeout 90 giây nhưng còn 20 giây drain, khả năng request kết thúc bình thường thấp khi downstream bị treo. Có thể dùng deadline tương tác, circuit breaker, fallback và idempotency để giảm chi phí dừng. Tuy nhiên không áp một timeout 20 giây cho mọi nghiệp vụ chỉ vì deployment window có 20 giây; một workflow dài nên được tách thành **durable asynchronous job** với khả năng resume.

## 10. Tác vụ nền: scheduler, message consumer, batch và queue

Graceful shutdown của **web server** không có nghĩa một ứng dụng Spring Boot đã tự dừng an toàn mọi công việc không xuất phát từ HTTP. Những tác vụ cần chú ý:

- @Scheduled jobs và thread pool scheduling.
- @Async và các Executor/TaskExecutor.
- Kafka/RabbitMQ consumers, listeners và handlers.
- Spring Batch jobs.
- Job chạy trong application-managed threads.
- Periodic sync, polling từ database, file watcher, cache refresh.

Với mỗi loại, phải định nghĩa rõ:

| Câu hỏi | Quyết định bắt buộc |
|---|---|
| Khi nào dừng nhận task mới? | Khi bắt đầu drain hay trước SIGTERM bằng readiness? |
| Job đã nhận có cần hoàn tất trước exit? | Chờ có deadline, hay bàn giao để node khác retry? |
| Nếu job xử lý dở bị kill? | Có checkpoint, idempotency, transactional outbox hoặc lease? |
| Khi nào xác nhận message đã xử lý? | Chỉ ack/commit khi side effect thành công theo semantics |
| Nếu task lâu hơn shutdown budget? | Cancel an toàn, requeue, checkpoint hoặc externalize |
| Ai còn giữ connection cần để hoàn tất? | Đảm bảo resources sống tới cuối work, rồi mới close |

Một consumer có thể **pause polling**, đợi các message đã nhận xử lý xong rồi commit offsets/ack theo API framework. Đừng ack ngay khi message vừa vào queue trong JVM nếu ứng dụng có thể chết trước khi xử lý. Với Spring Batch, xem restartability, JobRepository và checkpoint; tránh dùng SIGTERM handler để “đánh dấu mọi job thành COMPLETED” khi thực tế chưa hoàn thành.

### @Scheduled có thể tự kích hoạt task mới trong lúc drain

Nếu scheduled tasks vẫn chạy khi application đã ngừng nhận HTTP traffic, CPU/RAM và database connections có thể tiếp tục bị chiếm. Chọn cơ chế **pause scheduler, bounded workers và await termination** đúng thứ tự. Đối với đồng bộ dữ liệu chạy nhiều phút, thiết kế lock/lease hoặc phân phối job sang worker chuyên dụng thay vì tăng mọi shutdown timeout vô hạn.

## 11. Servlet async, DeferredResult và long polling

Một endpoint async có thể trả control về Tomcat worker thread trước khi request được đánh dấu hoàn thành. Ví dụ:

~~~java
@GetMapping("/reports/slow")
public DeferredResult<String> report() {
    DeferredResult<String> result = new DeferredResult<>(20_000L);
    reportService.calculateAsync(result); // Ví dụ: worker quản lý riêng.
    return result;
}
~~~

Đây là đoạn minh họa của Spring MVC; cần class/imports và service implementation thực để biên dịch. **Việc method controller đã return DeferredResult không có nghĩa HTTP response đã hoàn tất**. Request vẫn có lifecycle async; nếu shutdown bắt đầu, cần biết async processing sẽ complete, timeout hay bị cancel.

### Những quy tắc cần thiết

1. Đặt deadline cho xử lý async và response.
2. Có callback timeout/error và giải phóng resources.
3. Không sinh task nền không quản lý sau khi server ngừng nhận request mới.
4. Đảm bảo worker thread pool và downstream clients còn sống trong drain.
5. Phân biệt client disconnect với application completion.
6. Có metric **active async requests**, không chỉ số Tomcat busy threads.

Một HTTP request 60 giây với shutdown phase 30 giây không tự được “kéo dài” bởi server.shutdown=graceful; thời hạn phải phù hợp, hoặc nghiệp vụ phải chuyển sang một mô hình có thể tiếp tục sau restart.

## 12. Server-Sent Events, streaming và WebSocket

Streaming và WebSocket làm rõ giới hạn của graceful HTTP shutdown:

| Loại | Vòng đời | Vì sao cần chính sách riêng? |
|---|---|---|
| REST request ngắn | Thường kết thúc sau milliseconds/seconds | Có thể chờ hết request thông thường |
| Long polling | Request chờ sự kiện hoặc timeout | Có thể giữ request lâu hơn grace period |
| SSE | Một HTTP response stream kéo dài | Kết nối có thể tồn tại hàng phút/giờ |
| WebSocket | HTTP Upgrade rồi giao thức 2 chiều | Không còn là request-response HTTP thông thường |
| gRPC/HTTP2 streaming | Nhiều streams và deadline riêng | Có thể cần GOAWAY/drain chính sách theo tầng |

**Không giả định cấu hình Spring Boot graceful tự gửi một WebSocket close frame hợp lệ hoặc chờ mọi WebSocket session đóng sạch**. Với một live chat hoặc dashboard dùng WebSocket, hãy có chính sách:

1. Đánh dấu instance draining, không nhận đăng ký session mới.
2. Khi có thể, gửi thông báo application-level server-shutting-down đến sessions hiện tại.
3. Đóng session theo WebSocket close protocol với mã/lý do phù hợp khi đến deadline.
4. Client reconnect với exponential backoff + jitter và lấy lại state/offset sau reconnect.
5. Dùng session stickiness, pub/sub hoặc shared state phù hợp khi session chuyển node.

Với SSE, có thể gửi event hướng dẫn reconnect, đóng stream có chủ đích và để client dùng Last-Event-ID hoặc offset nếu hệ thống hỗ trợ. Nếu người dùng có một thao tác không thể gián đoạn, hãy lưu state vào storage bền vững thay vì giữ kết quả duy nhất trong memory của node sắp dừng.

### Cẩn trọng với drain storm

Nếu cả cụm 100 Pods đồng loạt đóng hàng nghìn WebSocket sessions, clients có thể reconnect cùng lúc, tạo CPU/TLS/DB spike ở các Pods còn lại. Rolling update cần giới hạn **maxUnavailable/maxSurge**, connection admission, backoff và capacity dự phòng. Chỉ thêm 60 giây timeout không đủ khi thiết kế reconnect thiếu backpressure.

## 13. Kubernetes: terminationGracePeriodSeconds bắt đầu khi nào?

Khi Pod bị yêu cầu kết thúc, Kubernetes bước vào quá trình termination. **Khoảng termination grace period được tính từ lúc Pod bắt đầu terminate**, không phải chỉ từ thời điểm Java nhận SIGTERM. Nếu container có lifecycle preStop hook và hook này chạy, **thời gian hook tiêu thụ một phần của cùng ngân sách đó**. Sau hook, container runtime gửi tín hiệu dừng phù hợp cho process; nếu tiến trình chưa thoát khi hết hạn, có thể bị kill cưỡng bức.

Một timeline minh họa:

~~~text
Pod deletion starts      T = 0s
preStop hook             T = 0..5s
SIGTERM arrives          T ~= 5s
Spring graceful drain    T ~= 5..28s
Bean/resource cleanup    T ~= 28..33s
Process exited           T ~= 33s
Kubernetes grace period  T = 40s (deadline)
~~~

Thời gian thực có độ trễ và race do kubelet/container runtime, EndpointSlice/proxy/ingress updates, termination ordering của sidecars và tình trạng node. Hook có thể bị cắt ngắn hoặc thất bại; **không dựa vào một con số sleep cố định để bảo đảm mọi load balancer đều đã cập nhật**.

### Ví dụ Kubernetes Deployment được giới hạn phạm vi

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 50
      containers:
        - name: app
          image: registry.example.com/orders-api:1.0.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
~~~

Đây là **một phần manifest minh họa**, không có đầy đủ resources requests/limits, Service, securityContext, volumes, security policy, startupProbe hay constraints. Các endpoint /readyz và /livez **phải được ứng dụng thực sự expose** đúng trên port 8080. Image còn cần có shell và sleep cho preStop exec; distroless images có thể không có. Chờ 5 giây chỉ là một lựa chọn cần đo và có thể không cần nếu deployment đã xử lý draining đúng cách.

**Đừng copy giá trị terminationGracePeriodSeconds=50** như ngưỡng chung. Hãy tính từ workload, shutdown phases, preStop, pool cleanup, proxy propagation và performance dưới peak traffic. Nếu process dùng SIGKILL hoặc PID 1 không chuyển SIGTERM đúng cách, mọi thông số trong Spring Boot sẽ không còn tác dụng.

## 14. Readiness, endpoint propagation và preStop

Trong Kubernetes, readiness probe quyết định Pod có được coi là sẵn sàng nhận traffic qua Service hay không. Khi bắt đầu shutdown, ứng dụng/Pod cần được rút khỏi nhóm endpoint phục vụ request mới, nhưng quá trình lan truyền quyết định đến kube-proxy, ingress, gateway hoặc external load balancer **không tức thời tuyệt đối**.

Spring Boot Actuator có hệ thống ApplicationAvailability với trạng thái readiness/liveness và health groups cho probes. Tùy phiên bản/cấu hình, endpoint có thể được expose ở management port riêng hoặc thêm path trên **main application port**.

Ví dụ application.yml dành cho ứng dụng có Spring Boot Actuator và tính năng probes tương thích:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
~~~

Với các phiên bản hỗ trợ add-additional-paths, Actuator có thể cung cấp các additional paths như /livez và /readyz ở **main server port**. Phải xác minh URL, security và Actuator version thực tế, không suy từ YAML rằng mọi bản Boot sẽ có cùng paths hoặc tự mở chúng.

### Vì sao nên probe cổng chính?

Nếu management server chạy trên một port khác và có connection pool riêng, management readiness có thể trả 200 trong khi **main Tomcat Connector không nhận request**. Nếu có thể, hãy kiểm tra readiness trực tiếp qua main server port hoặc thêm additional paths được framework hỗ trợ.

### Readiness không tự giải quyết propagation race

Một chiến lược điều phối có thể gồm:

1. Đánh dấu instance không nhận traffic mới trước khi gửi SIGTERM nếu hệ thống điều phối cho phép.
2. Đợi tín hiệu rút endpoint lan truyền trong giới hạn đã đo được, không bằng sleep tùy tiện.
3. Gửi SIGTERM để Spring bắt đầu graceful HTTP drain.
4. Cho các request đang xử lý cơ hội hoàn tất trong ngân sách.
5. Đóng resources, hoàn tất shutdown và theo dõi connections/errors sau rollout.

Một preStop sleep đôi khi được dùng để giảm lỗi khi endpoint removal và load balancer cập nhật chậm, nhưng **thời gian preStop đã ăn vào grace period** và không bảo đảm mọi cache/route đã hết request. Nếu có shutdown API riêng để đánh dấu readiness false, phải bảo mật endpoint đó, tránh cho user bên ngoài gây từ chối dịch vụ. Kubernetes còn có cơ chế quản lý terminating endpoints; hành vi cụ thể của Service/LB phụ thuộc phiên bản và triển khai.

## 15. Ví dụ tính shutdown budget cho Kubernetes

Giả sử khi đo dưới tải thật có:

| Thành phần | Ước lượng worst-case đã kiểm thử |
|---|---:|
| preStop và routing propagation buffer | 6 giây |
| HTTP request drain | 18 giây |
| Background job handoff / lifecycle khác | 8 giây |
| Cleanup database/client/log buffers | 4 giây |
| Safety margin | 8 giây |

Tổng khoảng dự phòng:

~~~text
6 + 18 + 8 + 4 + 8 = 44 giây
~~~

Nếu các bước có thể chồng lấp an toàn, tổng thực tế có thể nhỏ hơn; nếu Spring có thêm shutdown phases hoặc timeout bất thường, tổng có thể lớn hơn. Đặt ví dụ terminationGracePeriodSeconds=50 chỉ hợp lý khi **các giả định đã được kiểm tra**. Không chọn 50 chỉ vì property Spring là 30s.

Một kịch bản cấu hình tương ứng:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 25s
~~~

Kubernetes:

~~~yaml
spec:
  terminationGracePeriodSeconds: 50
~~~

Timeout per phase 25s **không giới hạn toàn bộ quá trình là 25 giây**, còn termination grace 50s là giới hạn bên ngoài. Nên quan sát actual shutdown duration và xác minh không vượt deadline ngay cả khi request p99 hoặc downstream latency tăng lúc node rời cụm.

## 16. Docker: tín hiệu có tới JVM không?

Docker thường gửi tín hiệu dừng đến **PID 1 trong container** trước khi tiến trình bị kill nếu hết thời gian chờ. Nếu script entrypoint chạy Java như một child process mà không forward tín hiệu, JVM có thể **không nhận SIGTERM**.

Ví dụ shell entrypoint phù hợp hơn:

~~~sh
#!/bin/sh
set -eu
exec java -jar /app/orders-api.jar
~~~

Từ khóa exec thay thế process shell bằng Java, giúp Java trở thành PID 1 của container trong mô hình đơn giản. Nếu cần init để reap child processes hoặc nhiều processes, phải chọn init/supervisor biết chuyển tín hiệu và quản lý lifecycle. Không nghĩ rằng docker stop luôn kích hoạt Spring shutdown hooks bất kể entrypoint.

### Kiểm tra trên môi trường cho phép

~~~bash
# Với container thử nghiệm:
docker stop --time 50 orders-api

# Xem log và exit status sau khi dừng.
docker logs --tail 200 orders-api
docker inspect orders-api --format '{{.State.ExitCode}}'
~~~

Đây là lệnh dừng thật một container; **chỉ thực hiện trên container test hoặc theo runbook đã phê duyệt**, không áp dụng tùy tiện vào production. Docker stop timeout và Kubernetes terminationGracePeriodSeconds là hai cơ chế ở các lớp khác nhau, không nên cho rằng cấu hình một nơi tự thay cấu hình nơi kia.

## 17. systemd: TimeoutStopSec và trạng thái service

Trên VM/Linux, Spring Boot executable JAR có thể được quản lý bởi systemd. systemd có thời hạn cho việc stop service, **độc lập với Spring Boot**.

Ví dụ unit file:

~~~ini
[Unit]
Description=Orders API (Spring Boot + embedded Tomcat)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=orders
Group=orders
WorkingDirectory=/opt/orders
ExecStart=/usr/bin/java -jar /opt/orders/orders-api.jar
KillSignal=SIGTERM
TimeoutStopSec=60s
Restart=on-failure

[Install]
WantedBy=multi-user.target
~~~

Đây là ví dụ giáo dục, chưa có security hardening, environment/secrets, resource quotas, logging và service dependencies đầy đủ. TimeoutStopSec=60s cho service cơ hội dừng trong một khoảng, sau hạn systemd có thể gửi tín hiệu mạnh hơn theo cấu hình KillMode/FinalKillSignal. **Đừng để systemd stop timeout thấp hơn worst-case drain và cleanup** nếu cần cho requests hoàn tất.

### Kiểm tra đúng unit trước khi thử dừng

~~~bash
systemctl status orders-api.service
journalctl -u orders-api.service --since "2026-11-28 10:00:00" --no-pager
systemctl show orders-api.service -p TimeoutStopUSec -p KillSignal
~~~

Đây là các lệnh quan sát. Chỉ dừng khi trong môi trường test hoặc quy trình bảo trì cho phép:

~~~bash
sudo systemctl stop orders-api.service
~~~

Nếu node còn trong upstream pool của reverse proxy khi service bắt đầu stop, cần phối hợp **deregister/traffic drain** trước. systemd không tự báo cho mọi load balancer hoặc session router. Một application chạy cùng VM với proxy cũng cần hiểu connection reuse và xử lý upstream failures.

## 18. Multi-node rolling update và load balancer

Trong cụm nhiều replicas, một node có thể được drain trong khi những node khác tiếp tục phục vụ, **nếu capacity và routing đã sẵn sàng**.

~~~mermaid
sequenceDiagram
    participant LB as Load balancer
    participant A as Old Tomcat A
    participant B as Healthy Tomcat B
    participant D as Deployment
    D->>A: Mark terminating / readiness false
    LB->>B: Route new traffic to healthy instances
    D->>A: SIGTERM after preStop if configured
    Note over A: In-flight requests drain
    A->>A: Spring cleanup + process exit
    A-->>D: Exit
    D->>LB: Rollout continues
~~~

Không được suy từ maxUnavailable: 0 rằng **không bao giờ có 502/503**. Một node có thể rời pool muộn, workload có thể vượt capacity những node còn lại, hoặc network/proxy connection pools vẫn giữ upstream cũ. Cần đo HTTP error budget và phân phối lưu lượng trước, trong và sau rollout.

### Session state và websocket sessions

Nếu HttpSession chỉ lưu trên heap của một Tomcat instance, client chuyển node có thể mất session. Graceful shutdown **không tự đồng bộ HttpSession**. Cân nhắc external session store, replication theo kiến trúc, stateless authentication hoặc application-level recovery. WebSocket sessions không thể dịch nguyên TCP socket sang node mới; client cần reconnect, lấy lại state/offset và có backoff.

### Proxy retries có thể tạo thao tác trùng

Khi upstream cũ bị rút, proxy đôi khi retry ở instance mới. Với GET idempotent có thể phù hợp; với POST tạo đơn/thanh toán có side effects, retry khi không biết bản cũ đã commit hay chưa có thể gây duplicate. Thử các trường hợp network disconnect giữa commit và response; dùng idempotency key hoặc workflow status phù hợp, không coi retry tự động là một phần an toàn mặc định của graceful.

## 19. Readiness, liveness và startup không thay thế nhau

| Probe | Câu hỏi | Trong khi drain |
|---|---|---|
| Readiness | Node có nên nhận traffic mới? | Nên chuyển không sẵn sàng hoặc rút khỏi tuyến |
| Liveness | Process đã hỏng đến mức cần restart? | Không nên cố tình fail để drain |
| Startup | Ứng dụng đã khởi động xong để áp dụng các probes khác? | Không phải công cụ shutdown |
| Application-level smoke test | Đường nghiệp vụ có làm việc đúng? | Có thể dùng để xác minh sau rollout |

Nếu readiness bị gắn với mọi downstream dependency và một database ngắn hạn lỗi trên tất cả Pods, hạ tầng có thể rút toàn bộ endpoints. Hãy quyết định những dependency nào là điều kiện bắt buộc để phục vụ traffic, và không đặt network-dependent checks vào liveness một cách thiếu kiểm soát.

Spring Boot có ApplicationAvailability với các trạng thái như ReadinessState.ACCEPTING_TRAFFIC và REFUSING_TRAFFIC, có thể được xuất qua Actuator readiness health group. Một quy trình chủ động drain có thể chuyển state trước khi ngừng server **nếu ứng dụng và orchestrator hỗ trợ**, nhưng phải kiểm soát ai được phép kích hoạt, mốc SIGTERM và HTTP probe path còn hoạt động.

**Không tạo một API công khai cho phép user tùy ý đặt readiness=false.** Nếu cần quản trị, phải có authentication/authorization, audit và hạn chế network; tránh biến endpoint drain thành cơ chế từ chối dịch vụ.

## 20. Log và metrics cần có khi dừng

Nên quan sát một chuỗi mốc nhất quán:

~~~text
shutdown.requested_at
readiness.refusing_traffic_at
webserver.drain_started_at
active_http_requests
active_async_requests
active_websocket_sessions
background_jobs_in_flight
background_jobs_handed_off
webserver.drain_completed_at
beans.cleanup_completed_at
process.exited_at
~~~

Đây là **tên sự kiện/metric gợi ý tự instrument**, không phải bộ metric mặc định mà mọi Spring Boot/Tomcat version tự phát. Khi Pod thoát, chỉ số cục bộ có thể mất; cần central logging/metrics để phân tích sau sự cố. Không ghi access token, JSESSIONID hoặc dữ liệu nhạy cảm vào lifecycle logs.

Ví dụ log minh họa:

~~~text
2026-11-28T10:00:00Z INFO shutdown state=STARTING node=orders-2
2026-11-28T10:00:01Z INFO readiness state=REFUSING_TRAFFIC
2026-11-28T10:00:06Z INFO tomcat drain=STARTED activeRequests=17
2026-11-28T10:00:22Z INFO tomcat drain=COMPLETE activeRequests=0
2026-11-28T10:00:25Z INFO shutdown state=COMPLETE elapsedMs=25000
~~~

Những dòng trên không phải output nguyên văn của framework. Đặt trên cùng timeline: p95/p99 latency, 502/503, upstream connection failures, Tomcat busy/current threads, active jobs, WebSocket reconnects, JVM CPU/GC, Pod reason/exit status, readiness transition và thời điểm endpoint removal. Một log COMPLETE **không thể xuất hiện sau SIGKILL**, nên đừng dùng việc không thấy nó làm bằng chứng Spring callback chưa từng chạy.

## 21. Thử graceful shutdown bằng một request chậm

Trong staging, tạo endpoint test phản hồi sau khoảng thời gian cố định. **Không deploy endpoint ngủ trên worker thread vào production mà thiếu bảo vệ**.

~~~java
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@Profile("shutdown-test")
@RestController
public class ShutdownTestController {
    @GetMapping("/test/slow")
    public String slow() throws InterruptedException {
        Thread.sleep(8_000L); // Chỉ sử dụng trong test.
        return "completed";
    }
}
~~~

Với Spring Boot profile shutdown-test và:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
~~~

Thí nghiệm cần:

1. Khởi động đúng process Java trên staging.
2. Gửi GET /test/slow và **xác nhận request đã vào controller** bằng log/metric/barrier.
3. Gửi SIGTERM đúng Java PID khi request chưa hoàn tất.
4. Đo HTTP response/body, client error và thời gian process exit.
5. Thử request mới trong cửa sổ drain, ghi HTTP status hoặc network error thực.
6. Thử với HTTP/1.1 keep-alive, HTTP/2 và proxy phù hợp môi trường.

Mô hình shell test:

~~~bash
# Chỉ chạy trên staging với đúng Java process thử nghiệm.
curl --silent --show-error \
  --max-time 20 \
  --output /tmp/slow-result.txt \
  --write-out 'code=%{http_code} elapsed=%{time_total}s\n' \
  http://127.0.0.1:8080/test/slow &
client_pid=$!

# Đồng bộ trước: biết request đã bắt đầu ở server.
# JAVA_TEST_PID phải được test harness xác nhận, không tự đoán PID.
kill -TERM "$JAVA_TEST_PID"
wait "$client_pid"
~~~

Đây là **phác thảo**, không phải script hoàn chỉnh để copy vào production. Nếu SIGTERM được gửi trước khi request thật sự vào Tomcat, test không chứng minh graceful đã xử lý in-flight request. Nên viết test harness có synchronization, log marker hoặc barrier.

### Thử request lâu hơn grace period

Thay thời gian xử lý bằng 60 giây khi phase timeout chỉ 20 giây. Quan sát khi hết hạn: request kết thúc thành công, timeout hay bị cắt; transaction hoặc side effect đã commit chưa; process có thoát trong budget bên ngoài không. Bài test happy path 8 giây không đủ chứng minh long-running requests an toàn.

## 22. Ma trận kiểm thử trên Kubernetes

| Test | Tình huống | Điều kiện kiểm tra |
|---|---|---|
| Rolling update | Thay image khi có traffic | Duy trì SLO, replicas còn lại đủ capacity |
| Scale down | Giảm replicas | In-flight requests có cơ hội hoàn tất và process exit đúng hạn |
| Slow HTTP | Request dài đang chạy | Deadline, HTTP status và dữ liệu đúng |
| SSE/long polling | Có streams đang mở | Disconnect/reconnect đúng policy |
| WebSocket | Có sessions trước termination | Reconnect với backoff, không mất state không thể khôi phục |
| Background job | Consumer xử lý message | Commit/ack hoặc handoff đúng semantics |
| Downstream timeout | DB/API giả lập chậm | Shutdown không chờ vô hạn |
| SIGKILL/OOM test | Process bị ngắt không có callback | Recovery/idempotency hoạt động |
| Load balancer lag | Gửi traffic khi Pod rút | Upstream route mới đúng, retries không khuếch đại |
| Multi-phase shutdown | Nhiều SmartLifecycle beans | Tổng thời gian nằm trong external grace |

Không chỉ xem Deployment rollout success mà kết luận không có gián đoạn. Cần đo **5xx, request IDs, duplicate/lost operations, active jobs, drain duration và thời điểm endpoint removal**.

### Đo request mới sau readiness false

Trong cửa sổ chuyển tiếp, ingress/proxy có thể tiếp tục dùng TCP connection cũ hoặc routing cache. Theo dõi số **requests mới được nhận sau mốc REFUSING_TRAFFIC** trên đúng Pod. Nếu không giảm về mức kỳ vọng sau propagation interval, kiểm tra stale upstream connections/EndpointSlice/LB thay vì chỉ tăng thời hạn Spring.

## 23. Bảng chẩn đoán lỗi shutdown

| Quan sát | Giả thuyết chính | Xác minh |
|---|---|---|
| JVM thoát gần như ngay | Graceful chưa bật/không được hỗ trợ hoặc signal không đi qua Spring | Boot version, server.shutdown, exit logs |
| In-flight request bị cắt sớm | Proxy/client timeout, dependency đóng sớm, JVM bị kill | Trace cả client/proxy/Tomcat |
| Pod bị kill trước khi cleanup xong | preStop dài, nhiều phases, external grace ngắn | terminationGracePeriodSeconds và timeline |
| Readiness 200 nhưng main port không nhận request | Management port khác application port | Probe trên main server port |
| Readiness false nhưng request vẫn tới | Endpoint propagation/connection reuse | Ingress routing, TCP connections |
| 502/503 tăng khi scale down | Capacity còn lại thiếu hoặc retry sai | CPU, p99, maxSurge/maxUnavailable |
| Process giữ mãi WebSocket/SSE | Long-lived resources chưa đóng | Session metrics, close/reconnect code |
| Background workers giữ JVM | Thread/executor không dừng, callback không gọi | SmartLifecycle, thread dump, queue metrics |
| Job lặp sau restart | Ack sớm, retry không idempotent | Message semantics và business IDs |
| OOMKilled không có log shutdown | Kernel SIGKILL, hooks không chạy | Pod reason, memory.events |
| Tăng timeout-per-phase vẫn bị kill | Tổng shutdown vượt thời hạn ngoài | systemd/Kubernetes budget |

Lỗi upstream prematurely closed connection tại proxy không tự chứng minh Tomcat bỏ qua graceful. Phải xác định **lớp cắt kết nối trước tiên** và kiểm tra mọi timeouts theo cùng timeline.

## 24. Tình huống A: request thanh toán bị ngắt trong rollout

**Bối cảnh:** Một POST /payments dùng 12 giây gọi dịch vụ bên thứ ba. Trong rolling update, client nhận 502 sau 5 giây và retry; có thể xuất hiện giao dịch trùng.

~~~text
Proxy timeout               5s
Payment call                12s
Spring shutdown phase       30s
Kubernetes grace period     45s
~~~

**Phân tích:** Dù Tomcat cho request đang chạy thêm 30 giây, **client/proxy có thể cắt ở 5 giây**. Retry có thể đến sau khi downstream đã commit; graceful shutdown không bảo đảm exactly-once.

Hướng xử lý: dùng idempotency key và API tra trạng thái giao dịch; đo timeout của proxy/client/downstream; giữ resources sống tới khi request hoàn tất; thử tình huống SIGTERM sau commit nhưng trước response. Với nghiệp vụ lâu, cân nhắc trả accepted/job ID và xử lý bằng durable worker thay vì chờ HTTP tới 12 giây trong mọi trường hợp.

## 25. Tình huống B: preStop ăn hết shutdown budget

**Bối cảnh:** Pod có terminationGracePeriodSeconds=30, preStop shell sleep 25 giây, Boot graceful phase 30 giây. Trong giờ cao điểm, Kubernetes kill JVM khi một số requests chưa hoàn thành.

**Nguyên nhân:** Khoảng thời gian preStop **nằm trong termination grace period**, không được cộng thêm bên ngoài. Khi SIGTERM tới sau 25 giây, chỉ còn rất ít thời gian cho HTTP drain, lifecycle cleanup và process exit.

Hướng xử lý:

1. Đo propagation lag thực của LB/ingress, không đặt sleep theo cảm tính.
2. Tính worst-case drain và các SmartLifecycle phases.
3. Giảm preStop khi có thể, cải thiện readiness/endpoint routing và mở rộng external grace period có căn cứ.
4. Kiểm tra SIGTERM tới đúng JVM (PID 1/entrypoint).
5. Test lại trong điều kiện request p99 và peak concurrency, không chỉ lúc idle.

Không thay preStop sleep thành 0 và tuyên bố đã sửa nếu load balancer còn route requests tới node rời cụm quá lâu; cả **routing lag và shutdown duration** đều phải được giải quyết.

## 26. Tình huống C: WebSocket giữ kết nối suốt nhiều giờ

**Bối cảnh:** Ứng dụng chat chạy Spring Boot với embedded Tomcat. Mỗi node giữ vài nghìn WebSocket sessions. Khi scale down một Pod, một phần người dùng mất liên lạc và gửi lại tin nhắn đã phát trước đó.

**Những giả thuyết cần kiểm tra:**

- WebSocket có vòng đời dài hơn một HTTP request; drain của Connector không tự giải quyết mọi session dài hạn.
- Ứng dụng không gửi thông điệp hướng dẫn reconnect hoặc close frame có chủ đích.
- Client reconnect đồng loạt, không có backoff/jitter.
- Tin nhắn/chỉ số thứ tự chỉ tồn tại trong heap của node cũ.
- Session affinity khiến client phụ thuộc một node, nhưng deployment không có shared recovery state.

**Hướng xử lý:**

1. Đo active WebSocket sessions và số sessions đóng/mở theo thời gian.
2. Thêm trạng thái node draining để không tiếp nhận session mới.
3. Trước deadline, gửi thông điệp ở tầng ứng dụng hoặc WebSocket close theo chính sách để client reconnect.
4. Đặt exponential backoff và jitter ở client, hạn chế reconnect storm.
5. Giữ state/tin nhắn/offset ở storage hoặc event log có thể truy cập từ node mới.
6. Nếu cần exactly-once-like trải nghiệm, dùng message IDs/deduplication và xác nhận tại tầng nghiệp vụ.
7. Kiểm tra rolling update nhiều Pods mà vẫn giữ p99 và CPU/TLS headroom.

Không tăng terminationGracePeriodSeconds lên vài giờ chỉ để chờ mọi WebSocket tự đóng; không có hạn cuối sẽ làm rollout, scale down và quản lý lỗi rất khó dự đoán.

## 27. Tình huống D: consumer tiếp tục nhận message khi web server đã dừng

**Bối cảnh:** Service vừa có REST API vừa tiêu thụ Kafka messages. Khi scale down, HTTP đã drain, nhưng Kafka consumer vẫn đang poll, nhận thêm work và một số jobs bị hủy khi Pod đến hạn kill.

**Phân tích:** server.shutdown=graceful chủ yếu điều phối **web-server request lifecycle**. Consumer, scheduler hoặc Executor thuộc ứng dụng còn cần chính sách dừng, offset/ack, handoff và checkpoint riêng.

**Hướng xử lý:**

1. Đo consumer lag, in-flight messages, active thread/queue count tại các mốc shutdown.
2. Dùng lifecycle của Kafka/RabbitMQ/Spring integration để ngừng nhận thêm message.
3. Đợi jobs đã nhận hoàn thành trong thời hạn hoặc cho phép retry từ durable queue.
4. Chỉ commit/ack khi side effects đã đạt yêu cầu; tránh ack ngay khi vừa nhận rồi để memory queue mất khi SIGKILL.
5. Đảm bảo database/http client pools còn sống trong lúc worker drain.
6. Test SIGTERM, SIGKILL và restart với message IDs để phát hiện duplicate/lost actions.

**Bài học:** trạng thái “HTTP đã hết request” không chứng minh ứng dụng đã hết công việc. Trong một service đa vai trò, capacity và shutdown budget phải tính cả HTTP, messaging và background jobs.

## 28. Tình huống E: Kubernetes OOMKilled ngay trước shutdown

**Bối cảnh:** Replica Tomcat đang có nhiều HTTP/WebSocket connections. Trong rolling update, node cũ bị OOMKilled thay vì thoát trong grace period. Không có log Spring shutdown COMPLETE.

**Khả năng gây lỗi:**

- RSS/native memory cộng Java heap vượt cgroup memory limit.
- Tăng retry/reconnect hoặc logging khi drain khiến memory/CPU tăng.
- Dữ liệu chưa flush và buffers/queues dồn lên khi downstream chậm.
- Kernel/cgroup đã kill trước khi JVM kịp hoàn tất shutdown hooks.

**Hướng xử lý:**

1. Xác nhận Pod reason OOMKilled, exit status và cgroup memory.events/host events nếu có.
2. Đọc process RSS, JVM heap/GC, direct buffers, thread count và active connections **trước thời điểm chết** từ monitoring tập trung.
3. Kiểm tra spike khi Pod được rút: retries, WS reconnect, queue depth, event fan-out.
4. Thêm admission control, bounded queues, workload headroom hoặc scale có căn cứ.
5. Kiểm thử tình huống node bị kill cứng để xác nhận durable recovery và idempotency.

Graceful không phải lời giải cho OOMKilled: process không thể bảo đảm callback hoàn tất khi OS buộc dừng. Không tăng -Xmx như phản xạ khi container memory đã chạm giới hạn; điều đó có thể làm ít headroom native hơn.

## 29. Runbook production: dừng node an toàn

### Trước khi thay đổi

Ghi service, cluster/region, image/build commit, số replicas, active connections, p95/p99 latency, 5xx rate, active jobs và trạng thái readiness. Xác nhận các node khác còn đủ CPU/RAM/FD/network headroom để nhận traffic chuyển sang.

**Không** thử kill trực tiếp JVM production để kiểm tra property graceful khi có thể dùng staging và rolling deployment đã kiểm soát.

### Bước 1 — Kiểm tra cấu hình và signal path

- Boot/Tomcat/JDK version, embedded hay external Tomcat.
- server.shutdown có thực sự là graceful không?
- spring.lifecycle.timeout-per-shutdown-phase và số SmartLifecycle phases.
- Kubernetes terminationGracePeriodSeconds, preStop, readiness/liveness paths.
- Docker entrypoint/PID1 signal forwarding, systemd TimeoutStopSec nếu dùng VM.
- Proxy/LB timeout, endpoint propagation và client retries.

### Bước 2 — Đo timeline tại một instance canary

~~~text
T0    Pod/service marked for termination
T1    Readiness false / upstream removal initiated
T2    SIGTERM received by JVM
T3    Tomcat graceful shutdown begins
T4    HTTP in-flight requests drained or timed out
T5    Background jobs handed off / completed
T6    Spring bean cleanup ends
T7    Process exit observed
~~~

Nếu T7 vượt deadline do orchestrator đặt, giảm công việc phải dừng đồng bộ, điều chỉnh budget và sửa background tasks thay vì tăng mọi timeout tùy tiện. Nếu T1 → T2 quá ngắn trong hệ có chậm propagation, xem routing strategy/preStop. Nếu T2 không xuất hiện, xem process supervision/entrypoint.

### Bước 3 — Phân tích request bị lỗi

1. Dùng request ID/trace ID và pod name, không chỉ timestamp chung.
2. Xem client timeout, upstream retry, status và actual response.
3. Xác minh request đã vào Tomcat trước hay sau thời điểm drain.
4. Kiểm tra database transaction, downstream calls, executor, async completion.
5. Với request side effect, xác định commit/idempotency state trước khi phát lại.
6. Với WebSocket/SSE, kiểm tra close/reconnect và số sự kiện bị thiếu/trùng.

### Bước 4 — Giảm tác động

Tùy nguyên nhân và change policy: tạm dừng rollout, giữ đủ healthy replicas, rollback phiên bản vừa deploy, giảm tốc độ drain, điều chỉnh LB routing hoặc tăng shutdown budget có kiểm chứng. Có thể rút một node lỗi khỏi traffic và sau đó restart có kiểm soát; không đồng loạt terminate mọi replicas khi ứng dụng có long-lived connections.

### Bước 5 — Xác nhận sau khắc phục

- Các request ngắn và vừa trong hạn hoàn tất bình thường qua vài lần rollout.
- New request acceptance trên instance draining giảm như kỳ vọng.
- 502/503, connection resets và p99 không tăng quá SLO.
- Không mất/nhân đôi jobs có side effects.
- WebSocket reconnect hoạt động và không gây CPU/RAM spike.
- Process thoát trước external deadline với headroom.
- Không cần SIGKILL thường xuyên để kết thúc rollout.
- Monitoring và logs giữ được đủ dữ liệu sau khi Pod/VM instance biến mất.

## 30. Checklist cấu hình và kiểm chứng trước production

1. Xác nhận embedded Tomcat được Spring Boot quản lý; không tự tạo thêm Tomcat instance ngoài framework.
2. Xác nhận nhánh Spring Boot có hỗ trợ graceful shutdown và cấu hình server.shutdown tường minh.
3. Hiểu spring.lifecycle.timeout-per-shutdown-phase là ngân sách **mỗi phase**, không phải tổng thời gian JVM.
4. Tính termination budget từ preStop, drain, phases, cleanup, routing delay và margin.
5. Đặt terminationGracePeriodSeconds hoặc TimeoutStopSec lớn hơn tổng yêu cầu theo các test thực tế.
6. Kiểm tra SIGTERM tới đúng process Java; tránh shell wrapper không forward signals.
7. Readiness rút traffic khi node chuẩn bị dừng; liveness không bị dùng làm công cụ drain.
8. Nếu có management port riêng, kiểm thử health/probes trên main application port.
9. Đo endpoint propagation delay qua ingress/Service/LB; preStop chỉ dùng khi cần và có cơ sở.
10. Đảm bảo có capacity ở các replicas còn lại khi rolling update/scale down.
11. Kiểm thử request đang chạy và request mới trong lúc Connector drain.
12. Kiểm thử HTTP/1.1 keep-alive, HTTP/2 hoặc giao thức thực mà ứng dụng phục vụ.
13. Xác định timeout thực của proxy/client/downstream; bảo đảm chúng tương thích deadline.
14. Giữ data source/external client resources sống tới khi in-flight work không còn cần chúng.
15. Mỗi SmartLifecycle.stop(Runnable) phải có callback và bounded completion.
16. Kiểm tra SmartLifecycle phase ordering của consumers, producers và dependencies.
17. Các Executor, schedulers và message consumers có pause/stop + retry/handoff policy.
18. Không ack/commit job trước khi đáp ứng processing semantics.
19. Tác vụ dài cần checkpoint/idempotency hoặc durable queue thay vì chờ JVM vô hạn.
20. Có async Servlet/SSE/WebSocket completion/timeout/close strategy riêng.
21. Client WS có reconnect backoff/jitter và khôi phục state sau node replacement.
22. Session state không phụ thuộc duy nhất heap của node chuẩn bị thoát nếu cần chuyển node.
23. Request nghiệp vụ có side effects có idempotency key hoặc quy trình phát hiện kết quả đã commit.
24. Đo shutdown timeline, active requests/jobs, Pod reason, LB errors và process exit.
25. Chạy staging tests cho SIGTERM và forced SIGKILL/OOM recovery.
26. Kiểm thử rolling update, scale down, rollback và peak traffic với request IDs.
27. Có alert nếu shutdown duration sát external grace hoặc tăng forced kills.
28. Bảo vệ endpoint quản trị drain/readiness; không làm lộ secrets trong log.
29. Chỉ thay một nhóm cấu hình mỗi lần và ghi lại tiêu chí rollback.
30. Xác nhận sau rollout rằng cả latency, error budget và tính đúng đắn nghiệp vụ vẫn đạt.

## 31. Tài liệu tham khảo

- Spring Boot — Graceful Shutdown: https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html
- Spring Boot — Application Availability: https://docs.spring.io/spring-boot/reference/features/spring-application.html#features.spring-application.application-availability
- Spring Boot Actuator — Kubernetes Probes: https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes
- Spring Framework — SmartLifecycle API: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/SmartLifecycle.html
- Spring Framework — DefaultLifecycleProcessor API: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/support/DefaultLifecycleProcessor.html
- Apache Tomcat 10.1 — HTTP Connector Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 — Monitoring and Management: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Kubernetes — Pod Termination: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination
- Kubernetes — Container Lifecycle Hooks: https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/
- Kubernetes — Deployment Rolling Update: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- systemd — systemd.service: https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html
- Docker — docker container stop: https://docs.docker.com/reference/cli/docker/container/stop/

Đây là các đường dẫn để đối chiếu **tài liệu đúng version đang triển khai**, không phải xác nhận mọi tính năng, default, property hoặc endpoint có mặt trong tất cả Spring Boot/Tomcat/Kubernetes versions. Khi dùng Boot 2.x, 3.x hoặc các phiên bản mới hơn, cần kiểm tra namespace Servlet, lifecycle behavior, Actuator probe paths và cách Connector xử lý request mới/đang chạy trên protocol thực. Trước khi đưa cấu hình vào production, kiểm chứng ở staging/canary với proxy và container runtime thực tế.

## Kết luận

**Graceful shutdown trong Spring Boot + embedded Tomcat là một quy trình có giới hạn thời gian, không phải một cờ bảo đảm mọi request đều thành công.** Cấu hình server.shutdown=graceful cho Tomcat cơ hội dừng nhận request mới và chờ in-flight requests; spring.lifecycle.timeout-per-shutdown-phase điều phối thời gian theo từng phase của Spring lifecycle. Nhưng hiệu quả cuối cùng còn phụ thuộc **tín hiệu SIGTERM đến đúng JVM, readiness/LB rút traffic, Kubernetes/systemd cấp đủ termination budget, và ứng dụng tự quản lý background jobs, async requests, WebSocket và external resources**.

Khi quá trình dừng vượt hạn hoặc request bị ngắt, hãy đối chiếu timeline từ client/proxy tới Tomcat, ApplicationContext, container và downstream. Thiết kế deadline, idempotency và handoff/recovery cho trường hợp process bị SIGKILL hay OOMKilled; không chỉ kéo dài mọi timeout. Một dịch vụ production có graceful shutdown tốt là dịch vụ **dừng có dự đoán được, không nhận công việc mới sai thời điểm, hoàn tất hoặc bàn giao công việc dở an toàn, giải phóng tài nguyên và giữ chất lượng phục vụ khi cụm thay đổi**.
