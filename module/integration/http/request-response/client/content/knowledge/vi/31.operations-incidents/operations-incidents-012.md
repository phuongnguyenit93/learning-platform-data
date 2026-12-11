# Graceful shutdown, nâng cấp thư viện và xác minh cấu hình thực tế

Một đợt triển khai phiên bản mới có thể đi qua health check rất đẹp nhưng vẫn làm rơi đơn hàng. Orders Service đang nhận `POST /orders`; trong lúc gọi Inventory bằng HTTP client, container nhận tín hiệu dừng. Nếu ứng dụng đóng connection pool hoặc event loop trước khi xử lý xong những request còn sống, client có thể ném lỗi I/O, retry sai hoặc để lại giao dịch có kết quả không rõ. Ở lần triển khai khác, một thư viện HTTP được nâng cấp khiến giá trị timeout, redirect, TLS hoặc mặc định pool thay đổi, nhưng dashboard vẫn hiển thị cấu hình *mong muốn* trong YAML cũ. Hai sự cố này gắn với cùng một nguyên tắc: **vòng đời client và cấu hình thực tế phải được quản lý, xác minh và thử dưới tải**.

Bài thuộc chương **Vận hành và sự cố** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**: thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và response đến xác thực, timeout, retry, quản lý kết nối, sử dụng JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử mạng bất thường. Chủ đề trực tiếp là **graceful shutdown, nâng cấp thư viện và xác minh cấu hình thực tế** của outbound HTTP clients.

> **Nguyên tắc:** Dừng tiếp nhận công việc mới → hoàn thành hoặc hủy có kiểm soát các công việc còn sống trong deadline → đóng response bodies, connection pools, schedulers, exporters theo thứ tự sở hữu → xác minh không còn active/pending resources. Khi nâng cấp thư viện, phải xác minh *effective runtime configuration* và kết quả kết nối thực bằng integration tests, chứ không suy từ một file cấu hình.

Các host `inventory.example`, `payments.example`, ID, secrets và thời gian trong ví dụ đều là giả định. Các đoạn Java nhắm đến JDK 21 và Spring Boot/Spring Framework với thư viện tương thích. **Các defaults của Spring Boot, Reactor Netty và Apache HttpClient thay đổi theo version**: đối chiếu tài liệu của phiên bản đã khóa trong artifact trước khi áp dụng.

## 1. Tình huống: rolling update làm rơi response của Orders

~~~mermaid
sequenceDiagram
    autonumber
    participant LB as Load balancer
    participant O as Orders Pod A
    participant I as Inventory
    participant DB as Orders DB
    LB->>O: POST /orders
    O->>I: Reserve stock (outbound HTTP)
    Note over O: SIGTERM / Pod terminating
    O->>O: Stop admission of new work
    I-->>O: 200 reserved
    O->>DB: Commit order
    DB-->>O: Commit OK
    O-->>LB: 201 Created
    O->>O: Close outbound HTTP resources
~~~

Đây là đường lý tưởng. Nếu connection pool bị dispose trước khi Inventory trả lời, hoặc process bị `SIGKILL` trước khi response gửi xong, caller có thể timeout dù server đã commit. Client của caller phải coi đây là **ambiguous outcome** và đối soát/idempotency theo contract. Graceful shutdown giảm rủi ro rơi request, **không bảo đảm exactly-once effect** và không làm rollback những thao tác đã commit ở downstream.

### 1.1. Bốn loại “đóng” cần phân biệt

| Thành phần | Vai trò | Shutdown đúng nghĩa |
| --- | --- | --- |
| Inbound HTTP server | Nhận requests từ người dùng/gateway | Stop accepting new requests, drain in-flight |
| Outbound HTTP client | Gọi Inventory/Payment | Không tạo call mới, hoàn tất/cancel in-flight, đóng pool |
| Background workers | Retry, queue consumer, scheduled tasks | Stop intake, drain/cancel jobs, checkpoint |
| Telemetry/DB/messaging | Xuất logs/traces, transaction, messages | Flush hoặc close sau khi producers kết thúc theo deadline |

**Graceful shutdown của Spring Boot web server không tự bảo đảm tất cả outbound clients và custom executors đã dừng đúng cách.** Nó chỉ là một phần của lifecycle; ownership của connection manager, raw Reactor Netty resources và jobs phải được thiết kế riêng.

### 1.2. Đầu ra mong đợi trong một đợt deploy

- Không cấp thêm inbound work cho instance đang draining, trừ requests đã chấp nhận trước boundary.
- In-flight request bình thường được hoàn tất khi còn deadline.
- Những requests vượt deadline có cancellation/timeout rõ ràng, không bị treo vô hạn.
- Body streaming đang mở được close/cancel; leased/pending connections được trả về pool.
- Không retry vô hạn khi service đang shutdown.
- Process kết thúc trước deadline của orchestrator; nếu buộc kill thì sự kiện được đo và điều tra.
- New instance phục vụ traffic với **runtime configuration đã được chứng minh**: TLS, proxy, connect/response/acquire timeouts, retries, pool, headers.

## 2. State machine của một instance

Một mô hình vận hành hữu ích:

~~~mermaid
flowchart TD
    A["STARTING"] -->|Initialization OK| B["READY"]
    B -->|Termination requested| C["DRAINING"]
    C -->|No in-flight work| D["CLOSING_RESOURCES"]
    C -->|Grace deadline exhausted| E["CANCEL_REMAINING"]
    E --> D
    D -->|Resources disposed| F["TERMINATED"]
    C -->|OS forced kill| G["FORCED_TERMINATION"]
    D -->|OS forced kill| G
~~~

State machine trên là **mô hình do ứng dụng định nghĩa**, không phải các trạng thái Spring Boot tự công bố dưới đúng tên ấy.

### 2.1. Admission và draining

Khi chuyển `READY → DRAINING`:

1. Ngừng tạo logical operations mới từ HTTP ingress/scheduler/queue consumer theo policy.
2. Thông báo orchestrator/load balancer không gửi **traffic mới**.
3. Giữ outbound HTTP client/connection pool còn hoạt động để requests đã nhận hoàn tất.
4. Ghi lại in-flight count, active/pending pool metrics và grace deadline.
5. Chờ tất cả tasks hoàn thành; nếu quá deadline thì cancel theo loại operation.

Lưu ý: một load balancer có thể còn vài request trên keep-alive connections trong khoảng propagation delay. Không giả định vừa đổi readiness là mọi hệ thống upstream đã ngừng gửi ngay lập tức.

### 2.2. Close resources chỉ khi không còn owners

**Sai thứ tự:** `dispose connection pool → wait for in-flight`. Những requests đang đợi response có thể bị hủy trước khi có cơ hội trả kết quả.

**Đúng nguyên tắc:** `stop intake → await in-flight/bounded cancellation → close response bodies → dispose pools/event loops → flush telemetry`. Thứ tự cụ thể có thể khác với Spring `SmartLifecycle` phases/bean destruction và phải được test. Nếu một job còn dùng client, owner của job phải dừng trước khi client được đóng.

### 2.3. Deadline là ngân sách toàn cục

Giả sử orchestrator cho 45 giây trước khi force kill. Một ngân sách **minh họa**:

| Pha | Budget | Điều kiện kết thúc |
| --- | ---: | --- |
| Ngừng nhận traffic/propagation | 5s | Readiness false, load balancer đang drain |
| In-flight HTTP work | 25s | Active requests xuống 0 |
| Cancel/cleanup | 10s | Active outbound calls, buffers, workers kết thúc |
| Flush logs/traces, process exit | 5s | Exit clean trước force kill |

Tổng = 45s, nhưng cần chừa margin cho scheduler/container overhead và xác nhận các phases có thể chồng lên nhau. Không đặt mỗi tầng timeout = 45s; nối tầng nối lớp có thể vượt tổng grace period.

## 3. Shutdown của HTTP server khác shutdown outbound client

Spring Boot graceful shutdown xử lý phần **inbound server**. Apache `CloseableHttpClient` hoặc JDK `HttpClient`, `ConnectionProvider` của Reactor Netty, scheduled retry executor và upload streams vẫn có lifecycle riêng.

### 3.1. Spring Boot server graceful shutdown

Một cấu hình Spring Boot minh họa:

~~~yaml
spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
server:
  shutdown: graceful
~~~

**Version note:** Spring Boot bản mới có thể bật graceful shutdown mặc định, còn các dòng 3.x trước đó yêu cầu `server.shutdown=graceful`. Đừng giả định default chỉ từ tên framework. Hãy kiểm version và [Spring Boot Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html), kiểm effective property, rồi gửi termination signal thực trong integration test.

`spring.lifecycle.timeout-per-shutdown-phase` là budget **mỗi phase** của `SmartLifecycle`; không tự biến thành deadline tổng của mọi client resources hay tổng `terminationGracePeriodSeconds`. Cần làm rõ phases, bean lifecycle và orchestration budget riêng.

### 3.2. Lưu ý embedded servers

Tomcat, Jetty và Reactor Netty có hành vi riêng khi ngừng nhận kết nối/requests; các phiên bản khác nhau có thể từ chối ở network layer hoặc trả status. Không viết test bắt buộc mọi server trả `503` cho request đến trong giai đoạn drain. Kiểm kết quả của actual server engine đang chạy và giữ các assertions nền tảng: **không tiếp nhận work mới trái policy, in-flight work được xử lý trong grace budget**.

### 3.3. Không dùng readiness như liveness

- **Readiness:** instance có nên nhận **traffic mới** hay không.
- **Liveness:** instance có cần restart vì hỏng không.
- **Startup probe:** cho thời gian startup dài mà không bị liveness giết nhầm.

Trong shutdown, readiness false là tín hiệu bình thường; không nên buộc liveness fail để lập tức giết process. Kubernetes có cơ chế Pod termination và EndpointSlices riêng; application readiness là một phần của admission policy, không thay termination lifecycle.

## 4. Kubernetes termination và ngân sách thời gian

Trong Kubernetes, khi Pod được đánh dấu terminating, EndpointSlices cập nhật điều kiện readiness; kubelet chạy `preStop` nếu có, gửi TERM/stop signal cho container runtime, đợi tối đa `terminationGracePeriodSeconds` rồi có thể gửi `SIGKILL`. Thứ tự và độ trễ tuyệt đối phụ thuộc runtime/orchestrator; **readiness removal và SIGTERM không phải sự kiện nguyên tử**.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: orders
          image: registry.example/orders:2026-12
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
~~~

Đây là **manifest minh họa**; probe groups, network security, ports, TLS và image cần điều chỉnh theo ứng dụng. `/actuator/health/readiness` và `/liveness` phải được Spring Boot cấu hình/expose phù hợp. Không tự public Actuator endpoints chứa sensitive runtime configuration.

### 4.1. PreStop không phải budget “miễn phí”

`preStop` nếu có chạy **trong cùng termination grace period**. Nếu preStop sleep 15s trên grace 20s, application chỉ còn phần budget rất nhỏ để drain. Nếu cần preStop delay để chờ gateway cập nhật endpoints, đo thời gian thực, dùng hạn mức nhỏ và bảo đảm SIGTERM xử lý được đúng lifecycle.

### 4.2. PID 1 và signal delivery

Trong container, shell wrapper không dùng `exec` có thể không chuyển SIGTERM đúng cho JVM. Khi JVM không thấy signal/application context không đóng, shutdown hook không chạy; kubelet hết grace period rồi kill process. Test bằng orchestration thật thay vì giả định Ctrl-C trong IDE là tương đương.

### 4.3. Bốn thời điểm cần đo

~~~text
T0 Pod terminating
T1 Endpoint no longer receives normal new traffic
T2 JVM receives TERM and starts drain
T3 Last in-flight response completes
T4 HTTP client pools/executors stopped, process exits
~~~

Theo dõi `T3−T2` (drain latency), `T4−T2` (shutdown duration), số requests thất bại giữa T0–T4 và forced kills. Không gắn một con số “graceful shutdown took 20s” vào metrics nếu không biết đó là thời gian của ingress drain hay outbound cleanup.

## 5. In-flight operations và rủi ro kết quả không rõ

Một request đang gửi `POST /payments` có thể nhận response `201` ngay trước shutdown. Nếu application commit order rồi process chết trước khi caller nhận `201`, caller thấy timeout/connection reset nhưng payment đã thành công.

**Không dùng graceful shutdown như bảo đảm exactly-once.** Một thiết kế đúng thường cần:

- Idempotency key cho thao tác ghi nếu API hỗ trợ.
- Reconciliation endpoint/operation status để kiểm kết quả sau timeout.
- Transactional outbox để không mất event giữa DB commit và message delivery.
- Retry budget và propagation of cancellation/deadline theo contract.
- Phân biệt lỗi `connect timeout`, `response timeout`, `pool acquire timeout` và `server 5xx`.

### 5.1. Chính sách cancel theo loại thao tác

| Công việc | Hành động khi sắp hết grace period |
| --- | --- |
| GET idempotent đang đợi | Cancel/close khi deadline; caller có thể retry nếu hợp lệ |
| PUT/POST có idempotency key | Cancel client nhưng giữ durable intent/key để xác định outcome |
| POST không hỗ trợ idempotency | Không retry mù; đối soát state/compensation |
| Streaming download | Close stream, xóa file tạm, không publish partial artifact |
| Streaming upload | Stop publisher, close source, xác minh server có nhận bản hoàn chỉnh không |
| Long-running background task | Checkpoint/defer nếu thiết kế cho phép; dùng job ID/outbox |
| WebSocket/SSE | Draining/close protocol riêng, không áp một HTTP request timeout chung |

## 6. Vòng đời tài nguyên: ai sở hữu HTTP client?

Một client được dùng chung cho nhiều calls nên thường tồn tại theo **lifecycle ứng dụng**. Tạo client mới mỗi request có thể làm mất connection reuse, tăng DNS/TLS handshakes và tạo nhiều thread pools. Nhưng nếu service không đóng client/connection manager lúc shutdown thì event loops, sockets hoặc requests còn sống có thể giữ process lâu hơn grace period.

### 6.1. Sơ đồ ownership

~~~text
ApplicationContext
  + OrdersGateway
      + RestClient (API facade)
        + ClientHttpRequestFactory
          + Apache CloseableHttpClient
            + PoolingHttpClientConnectionManager
  + InventoryReactiveGateway
      + WebClient
        + ReactorClientHttpConnector
          + ConnectionProvider
          + LoopResources
  + RetryExecutor / JobConsumer
  + Tracer / Metrics / Exporter
~~~

**Quy tắc:** Một resource chỉ nên có **một owner lifecycle**. Không để một Gateway đóng shared provider đang dùng bởi hai gateways khác; không dùng resource do Spring Boot quản lý rồi tự dispose nó ở giữa request.

### 6.2. Đóng theo thứ tự phụ thuộc

1. Stop ingress/scheduler/queue consumer để không sinh calls mới.
2. Chờ in-flight gateways/retries hoàn tất hoặc bị cancel trong deadline.
3. Close streamed response bodies/request publishers.
4. Dispose/close HTTP client connection pools, event loop resources nếu thuộc ownership ứng dụng.
5. Flush logs/traces/metrics theo budget và close exporters.
6. Close application context và process exit.

Spring Bean destruction order và `SmartLifecycle` phases có thể khác sơ đồ ý tưởng; cần **kiểm bằng test termination thật** thay vì chỉ tin dependency wiring.

## 7. JDK HttpClient: shutdown có giới hạn trên JDK 21+

Từ **JDK 21**, `java.net.http.HttpClient` có các operations `shutdown()`, `awaitTermination(Duration)`, `shutdownNow()`, `isTerminated()` và `close()`. `shutdown()` yêu cầu ngừng nhận requests mới và cho requests đã gửi hoàn thành, **không chờ**. `close()` yêu cầu orderly shutdown **và chờ hoàn tất**, có thể block lâu nếu body publisher/subscriber còn mở. `shutdownNow()` là best effort để hủy operations, **không bảo đảm** mọi thread/network exchange kết thúc ngay.

### 7.1. Ví dụ bounded shutdown

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

public final class JdkClientLifecycle {
    private JdkClientLifecycle() {}

    public static boolean stop(
            HttpClient client, Duration grace)
            throws InterruptedException {

        client.shutdown(); // Ngừng tiếp nhận requests mới.

        if (client.awaitTermination(grace)) {
            return true;
        }

        client.shutdownNow(); // Best effort cancellation.
        return client.awaitTermination(Duration.ofSeconds(2));
    }
}
~~~

Code dùng API **JDK 21+**. Caller phải giới hạn tổng shutdown budget ở tầng application/orchestrator và xử lý `InterruptedException`: restore interrupt flag ở boundary phù hợp, ghi metrics và không báo clean shutdown nếu kết quả `false`. `shutdownNow()` không phải “force kill synchronous” và bản thân code không thể chứng minh mọi socket đã bị đóng.

### 7.2. Vì sao `client.close()` có thể làm ứng dụng treo?

~~~java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

// Nếu response.body() chưa được đóng hoặc đọc tới EOF:
client.close(); // Có thể chờ indefinitely / vượt grace period.
~~~

Theo JDK API, response body streaming như `ofInputStream()`, `ofLines()` hoặc `ofPublisher()` phải được read/cancel/close theo contract để orderly shutdown hoàn tất. Custom `BodySubscriber` không request data/cancel subscription cũng có thể làm client không kết thúc. Shutdown handler phải tìm đúng các response bodies đang được sở hữu và dọn trước khi chờ `awaitTermination`. <text inline weight="medium">Xem:</text> [JDK 21 HttpClient lifecycle](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html).

### 7.3. JDK 17 và JDK 21 không dùng chung một API shutdown

`shutdown()`/`awaitTermination()`/`close()` **không có trong public HttpClient API của JDK 17**. Một ví dụ build được trên JDK 21 sẽ không compile khi đặt `--release 17` nếu gọi các APIs mới. Trong JDK 17, cần thiết kế lifecycle với close/cancel bodies và quản lý executors/admission ở application layer; không copy `HttpClient.close()` của JDK 21 vào dự án Java 17 rồi tuyên bố hỗ trợ cả hai.

### 7.4. Không đóng JDK client sau mỗi method

~~~java
// ANTI-PATTERN: mỗi request tạo một HttpClient mới.
HttpClient client = HttpClient.newHttpClient();
return client.send(request, HttpResponse.BodyHandlers.ofString());
~~~

Tạo một singleton/application-scoped client theo destination policy, dùng lại cho nhiều calls và dừng nó khi application shutdown. Nếu nhiều downstream cần SSL/proxy/auth khác nhau, dùng nhiều client instances được sở hữu rõ, không dùng một mutable client global để đổi TLS/proxy giữa requests.

## 8. Apache HttpClient 5: close client sau khi drain

Với Apache HttpClient 5 Classic, `CloseableHttpClient` và `PoolingHttpClientConnectionManager` có lifecycle riêng. Một `CloseableHttpResponse` đang mở có thể giữ lease; đợi tất cả requests đang chạy và response bodies được consume/close **trước khi đóng client**.

### 8.1. Một cấu hình application-scoped

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(40)
                .setMaxConnPerRoute(10)
                .build();

CloseableHttpClient apacheClient = HttpClients.custom()
        .setConnectionManager(manager)
        .evictExpiredConnections()
        .build();
~~~

Mã chỉ minh họa sở hữu connection manager và client; timeout/pool sizing/phương thức auth/TLS phụ thuộc workload. Khi Spring quản lý `@Bean(destroyMethod="close")` của `CloseableHttpClient`, tránh gọi `close` ở request handler và tránh để nhiều beans cùng đóng một manager dùng chung.

### 8.2. Theo dõi pool trước khi close

~~~java
var stats = manager.getTotalStats();
System.out.printf(
        "leased=%d available=%d pending=%d max=%d%n",
        stats.getLeased(),
        stats.getAvailable(),
        stats.getPending(),
        stats.getMax());
~~~

Đọc `getStats(route)` khi cần phân biệt một hot route với total pool. Khi graceful shutdown:

1. Ngừng tạo calls mới vào client này.
2. Đợi current calls/response bodies hoàn tất trong deadline.
3. Nếu hết budget, cancel requests còn lại theo ownership.
4. Ghi snapshot leased/pending cuối.
5. `apacheClient.close()` một lần theo lifecycle owner.

Không suy rằng `close()` tự bảo đảm kết quả downstream đã thành công. Nếu body bị đóng giữa chừng, connection có thể bị loại thay vì reuse; đó là đúng nếu buộc phải cleanup.

### 8.3. Apache Classic khác Apache Async

`CloseableHttpAsyncClient` có `start()`, close/shutdown mechanics riêng; không dùng blocking Classic close example cho Async client. Nếu phiên bản/scope đổi Classic → Async trong đợt nâng cấp, cần test lại backpressure, event loop ownership, connection manager và cancellation. [Apache HttpClient connection management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html) mô tả hai kiểu manager khác nhau.

### 8.4. Shutdown khi lease còn bị giữ

Một client có max pool 1, request A giữ response body stream, còn B chờ lease: nếu cứ close manager rồi chờ B, B thường không thể tiếp tục. Thứ tự đúng là close/cancel response A, ngừng B hoặc hoàn tất B trong deadline, **sau đó** dispose manager. Tạo integration test với max pool 1 và fake slow server sẽ làm lộ race này.

## 9. Spring RestClient: facade và request factory ownership

`RestClient` là facade dùng `ClientHttpRequestFactory`; transport phía dưới có thể là JDK, Apache HttpClient 5 hoặc engine khác. **Không thể suy lifecycle, pooling hoặc timeout từ riêng tên `RestClient`.**

### 9.1. Application-owned Apache client

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;

@Configuration
public class OutboundClients {
    @Bean(destroyMethod = "close")
    CloseableHttpClient inventoryApacheClient() {
        var manager = PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(40)
                .setMaxConnPerRoute(10)
                .build();
        return HttpClients.custom()
                .setConnectionManager(manager)
                .build();
    }

    @Bean
    RestClient inventoryRestClient(
            CloseableHttpClient inventoryApacheClient,
            RestClient.Builder builder) {
        return builder
                .baseUrl("https://inventory.example")
                .requestFactory(
                        new HttpComponentsClientHttpRequestFactory(
                                inventoryApacheClient))
                .build();
    }
}
~~~

Đây là pattern bean ownership cho Apache HttpClient 5 tương thích với Spring Framework sử dụng HttpComponents 5. Nếu client được cấu hình thêm TLS, credentials, proxy và request timeouts thì phải quản lý chúng trong chính factory này. Dùng `RestClient.Builder` auto-configured khi Spring Boot có tracing/observation; không tạo builder riêng làm mất interceptors/observation. `CloseableHttpClient` là owner của manager do builder tạo theo cấu hình mặc định; nếu đặt `setConnectionManagerShared(true)` thì vòng đời manager phải được quản lý riêng, không dựa vào `client.close()`.

### 9.2. Bean lifecycle không bảo đảm thứ tự business drain

`@Bean(destroyMethod="close")` giúp Spring đóng resource khi context stop, nhưng nếu custom retry scheduler hoặc background worker còn dùng client, bean có thể bị close khi task đang chạy. Thiết kế một owner coordinator dừng producers trước, đợi current calls, rồi close transport ở bean destroy hook. Kiểm `SmartLifecycle` phase order theo phiên bản Spring.

### 9.3. Không trả response stream ra ngoài `exchange()`

~~~java
// SAI: callback kết thúc, response có thể đã đóng.
InputStream stream = client.get()
        .uri("/downloads/{id}", id)
        .exchange((request, response) -> response.getBody());
~~~

Thay bằng copy/consume body trong callback hoặc một API streaming có vòng đời sở hữu tường minh. Response bodies chưa đóng có thể khiến shutdown JDK/Apache client treo vì leases chưa được release.

## 10. Spring WebClient / Reactor Netty: global vs owned resources

`WebClient` có thể chạy trên Reactor Netty hoặc HTTP connector khác. Với Reactor Netty, phải phân biệt:

- **Global resources:** `HttpResources` chia sẻ event loops và connection pools trong process.
- **Custom ConnectionProvider:** pool do application tạo cho một dependency.
- **Custom LoopResources:** event loops do application tạo, có riêng shutdown lifecycle.
- **Spring-managed ReactorResourceFactory:** container quản lý global resources/loop resources theo ApplicationContext.

### 10.1. Custom provider với bounded pool

~~~java
import java.time.Duration;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider provider =
        ConnectionProvider.builder("inventory-outbound")
                .maxConnections(20)
                .pendingAcquireMaxCount(40)
                .pendingAcquireTimeout(Duration.ofSeconds(2))
                .disposeTimeout(Duration.ofSeconds(5))
                .metrics(true)
                .build();

HttpClient nettyClient = HttpClient.create(provider);
WebClient inventoryWebClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(nettyClient))
        .baseUrl("https://inventory.example")
        .build();
~~~

`disposeTimeout` là thời gian cho pending acquires trong quá trình provider disposal theo [Reactor Netty Connection Provider](https://projectreactor.io/docs/netty/release/reference/http-client.html). **Nó không phải grace period cho toàn bộ HTTP business requests**, và khi dispose bắt đầu thì new acquires có thể fail fast. Chỉ dispose sau khi các operations cần provider đã drain hoặc bị cancel có kiểm soát.

### 10.2. Dispose custom provider

~~~java
import java.time.Duration;

// Chỉ gọi khi đã stop consumers và drain in-flight calls.
provider.disposeLater()
        .block(Duration.ofSeconds(8)); // Bounded wait at shutdown boundary.
~~~

Tránh gọi `block()` trên Reactor Netty event loop; thao tác này nên chạy trong lifecycle thread phù hợp. Nếu `block` timeout, ghi lại failure và tiếp tục shutdown theo policy. `disposeLater` bắt đầu disposal theo API; không phải “giữ nguyên provider cho tới khi có subscriber”.

### 10.3. Đừng dispose global resources giữa chừng

~~~java
// RỦI RO: ảnh hưởng tất cả clients dùng global Reactor Netty resources.
HttpResources.disposeLoopsAndConnections();
~~~

Nếu service có nhiều WebClient dùng default global `HttpResources`, đóng nó khi một gateway bean stop sẽ phá client khác. Trường hợp Spring application context có thể restart trong cùng JVM (WAR/container), Spring có `ReactorResourceFactory` để liên kết global resources với ApplicationContext; xem [WebClient Configuration and Resources](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html).

### 10.4. Reactive cancellation phải chạm xuống connector

Một `Mono`/`Flux` chỉ cần bị cancel thì caller không còn quan tâm output, nhưng nếu custom callback giữ `DataBuffer`, stream hoặc retry task riêng, resource vẫn có thể bị giữ. Test phải chứng minh pending/active connections giảm và request tiếp theo có thể chạy. **`subscription.dispose()` hoặc `Mono.timeout()` một mình không chứng minh pool đã sạch.**

## 11. Retry, timeout và shutdown: cắt vòng lặp đúng lúc

Một lời gọi có `maxAttempts=5` và backoff dài có thể kéo dài vượt thời gian shutdown. Nếu cứ retry khi process đã vào `DRAINING`, retry scheduler tiếp tục tạo work mới sau khi ingress ngừng.

### 11.1. Policy khi draining

| Trạng thái | Lần gọi mới | Retry một call đang chạy |
| --- | --- | --- |
| READY | Cho phép theo quota | Cho phép theo retry contract |
| DRAINING, còn budget | Không nhận logical operation mới | Chỉ cho tiếp tục nếu trong remaining deadline và safe |
| DRAINING, budget sắp hết | Reject/defer | Cancel hoặc dừng retry; persist durable intent nếu cần |
| CLOSING_RESOURCES | Reject | Không được tạo connection acquire mới |
| TERMINATED | Không | Không |

Đừng tự tăng `connectTimeout=10s` hoặc `maxAttempts=10` vì “shutdown hay timeout”. Điều đó có thể làm thêm requests vượt grace period và tăng ambiguous outcomes.

### 11.2. Budget propagation

~~~text
Pod remaining shutdown grace = 18s
Current user request remaining deadline = 9s
Inventory request configured timeout = 12s

Effective per-attempt budget <= min(18s - cleanupMargin, 9s, 12s)
~~~

Một operation có deadline riêng, còn pod grace period chỉ là giới hạn ngoài. Không áp dụng 18s như một quyền được chạy thêm khi caller đã timeout sau 9s. Retry policy phải tính cả backoff và connection acquire time.

### 11.3. Không hủy không kiểm soát một request đã commit

Hủy outbound request tới Payment khi response sắp tới có thể để lại payment đã thực hiện nhưng Orders không nhận phản hồi. Kết hợp idempotency key, operation status/reconciliation hoặc audit process; sau restart không tự “retry POST lại” nếu chưa biết kết quả.

## 12. Dữ liệu observability cho shutdown

Những metrics/logs cần theo dõi:

| Signal | Phân tích gì? | Labels an toàn |
| --- | --- | --- |
| `application.shutdown.duration` | Tổng thời gian shutdown | service, environment, outcome |
| `application.shutdown.inflight` | Requests/jobs còn sống | operation category |
| `http.client.active` | Outbound in-flight calls | dependency alias, method |
| `http.client.pool.leased` | Connections leased | dependency/route template |
| `http.client.pool.pending` | Pending acquire | dependency |
| `http.client.pool.acquire.timeout` | Pool starvation | dependency |
| `http.client.cancelled` | Cancel trong shutdown | reason=deadline/draining |
| `http.client.errors` | Transport errors sau termination | type, dependency |
| `application.shutdown.forced` | Forced kills | service, version |
| `observability.exporter.dropped` | Telemetry bị rơi khi flush | signal type |

Đây là **tên metric minh họa**, không phải danh sách Micrometer/OpenTelemetry meters có sẵn. Map tên thật của runtime/registry, tránh label raw URI, trace ID, customer ID, token hoặc request body.

### 12.1. Structured event minh họa

~~~json
{
  "event": "shutdown_drain_complete",
  "service": "orders",
  "release": "orders-2026.12.11.1",
  "instance": "orders-pod-a",
  "drainDurationMs": 8250,
  "inflightAtStart": 17,
  "inflightAtEnd": 0,
  "outboundPoolPending": 0,
  "result": "graceful"
}
~~~

Logs nên có release identifier, process/instance ID và event time; không cần log credentials, raw configuration values, bearer tokens hoặc tenant-level business data. Khi có `SIGKILL`, process không có cơ hội gửi log “forced kill”; suy ra từ orchestrator termination events/exit status và correlated telemetry.

## 13. Tại sao nâng cấp HTTP library là một thay đổi vận hành?

Nâng `httpclient5`, `reactor-netty-http`, Spring Boot hoặc JDK có thể thay đổi behavior mà không cần sửa business code:

| Lĩnh vực | Ví dụ rủi ro khi nâng cấp | Cách kiểm |
| --- | --- | --- |
| Dependency graph | BOM chọn một Netty version khác | Resolved runtime dependency tree |
| Default pool | Max connections, pending acquire, eviction thay đổi | Pool metrics + concurrent load test |
| Timeout | Default/semantics connect, response, read-idle thay đổi | Fault-injected slow server |
| TLS | Supported versions/ciphers/truststore behavior khác | TLS handshake integration test |
| ALPN/HTTP/2 | Negotiate HTTP/2 thay vì 1.1 hoặc ngược lại | `HttpResponse.version()`/transport logs |
| Proxy | ProxySelector, HTTP CONNECT, auth behavior khác | Local proxy capture |
| Retry/redirect | Behavior khi 307/308, 429/503 hoặc body publisher khác | Multi-hop mocked tests |
| Headers | Compression, transfer-encoding, default user-agent | Wire-level capture |
| Connection reuse | Eviction/keep-alive/idle TTL khác | Multi-request pool tests |
| Reactive buffers | Ref-count/discard/cancel semantics khác | Leak detector + cancellation tests |
| Instrumentation | Client observation/spans bị duplicate hoặc mất | Parent trace/metrics tests |
| Shutdown | API và event loop disposal behavior khác | SIGTERM/drain test |

Nâng cấp dependency không đơn giản là “code vẫn compile”. **Compatibility** gồm source/binary API, behavior, transport protocol, operational metrics và security posture.

### 13.1. Phân loại thay đổi

1. **Patch upgrade:** vẫn có nguy cơ regression; chạy focused tests về TLS/timeouts/pool.
2. **Minor upgrade:** kiểm new defaults, deprecations, HTTP/2 behavior và API migration notes.
3. **Major upgrade:** lập migration plan và compatibility matrix toàn diện; không giả định tính tương thích tự động.
4. **JDK upgrade:** kiểm APIs mới, TLS providers, ALPN, default networking và JVM flags.
5. **Spring Boot upgrade:** kiểm curated dependency versions từ BOM, actuator/tracing và request factory selection.

Không chọn version bằng “mới nhất” một cách mù; xác nhận JDK, Spring Framework/Boot, Reactor Netty, Apache HttpClient, Netty native transports và OpenTelemetry/agent đang tương thích.

## 14. Dependency management: nguồn sự thật là resolved runtime classpath

Spring Boot BOM quản lý một bộ versions tương thích; nếu build tự override một transitive dependency, có thể phá tested dependency set. [Spring Boot Build Systems](https://docs.spring.io/spring-boot/reference/using/build-systems.html) nhấn mạnh curated dependency versions. Điều đó không có nghĩa không được override vì security fix, mà nghĩa là **phải đánh giá và test** khi override.

### 14.1. Khai báo dự định không phải runtime đã resolve

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    // Dependency versions có thể được quản lý bởi Spring Boot BOM.
}
~~~

Một application có nhiều HTTP clients và transport vì cả MVC/WebFlux cùng nằm trên classpath. Điều này có thể ảnh hưởng `RestClient` request factory mặc định, Reactor Netty connector, test bootstrapping và auto configuration. **Không đoán** transport chỉ từ tên starter; inspect runtime bean/request factory thực.

### 14.2. Commands để điều tra dependency graph

~~~bash
# Chạy thủ công trong dự án phù hợp khi được phép:
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency httpclient5 --configuration runtimeClasspath
./gradlew dependencyInsight --dependency reactor-netty-http --configuration runtimeClasspath
./gradlew dependencyInsight --dependency netty-handler --configuration runtimeClasspath
~~~

~~~bash
# Maven tương đương:
mvn dependency:tree -Dverbose
mvn dependency:tree -Dincludes=org.apache.httpcomponents.client5:httpclient5
mvn dependency:tree -Dincludes=io.projectreactor.netty:reactor-netty-http
~~~

Các lệnh là **hướng dẫn cho người học**, không phải bước worker đang chạy trong repo này. Chúng có thể phụ thuộc plugin/build system/version thực. Ghi lại **runtime resolved versions**, không chỉ danh sách `implementation` trực tiếp. Với Gradle, dùng dependency locks/verification metadata khi phù hợp; với Maven, sử dụng dependency management/Enforcer/BOM theo convention dự án.

### 14.3. Inventory khi upgrade

~~~text
Release artifact digest:
JDK vendor/version:
Spring Boot/Spring Framework:
Spring WebClient/Reactor Netty/Netty:
Apache HttpClient 5/Core 5:
OpenTelemetry/Micrometer/agent:
Native DNS/TLS transport libraries:
Active profiles:
Config source revision:
~~~

Ghi lại những thông tin này dưới metadata release/audit được kiểm soát, tránh ghi secrets hoặc toàn bộ environment variables. Nếu artifact có dependency overrides, ghi vì sao, scope và kế hoạch gỡ override.

### 14.4. SBOM và security advisories

Sử dụng SBOM (CycloneDX/SPDX), vulnerability scanning và vendor advisories để xác định vấn đề trong Netty, Apache HttpClient, TLS/HTTP parsing hoặc các transitive libs. **CVSS score không tự động cho biết rủi ro thực tế của hệ thống**; đánh giá exploit preconditions, reachability, exposed endpoints, fixes và regression risk. Không trì hoãn bản vá critical chỉ vì “patch version thường an toàn”; đồng thời không kéo một core Netty jar ngoài BOM mà bỏ qua compatibility tests.

## 15. Upgrade playbook: trước – trong – sau

### 15.1. Trước nâng cấp

- Chốt version hiện tại, runtime classpath, JDK, client engine và config snapshot.
- Chốt kỳ vọng về connect timeout, response timeout, pool limits, retries, TLS/ALPN, proxy, authentication, redirects và shutdown.
- Đọc release notes/migration guide/advisory cho từng library; phân loại change impact.
- Soạn dependency lock/SBOM diff và rollback artifact.
- Chuẩn bị mock HTTP servers/proxies/TLS endpoints, đo metric baseline trên traffic thật.
- Đặt deployment gate cho error rate, p95/p99 latency, pending/leased, resets, TLS failures, graceful drain duration.

### 15.2. Trong nâng cấp

1. Thay đổi **một nhóm dependencies liên quan** trong một branch/build có thể tái tạo.
2. Xác minh resolved runtime versions và loại bỏ duplicate/overridden jars ngoài ý muốn.
3. Chạy compatibility, fault-injection và integration test matrix.
4. Ghi new effective configuration snapshot trên canary.
5. Deploy canary ít traffic; so sánh **cùng workload**, không so một giờ cao điểm với giờ thấp điểm rồi kết luận.
6. Nếu metrics/rules pass, tăng traffic dần trong giới hạn policy.

### 15.3. Sau nâng cấp

- Xác nhận phiên bản đang chạy bằng artifact digest/build info, không chỉ tag.
- Xác nhận actual transport/HTTP version/TLS/proxy settings và request paths.
- Đối chiếu error rate, latency, connection churn, pool pending, retry amplification, shutdown faults.
- Ghi quyết định ship/rollback có evidence; archive config snapshot và SBOM diff.
- Xóa overrides không còn cần và cập nhật runbooks/alerts/dashboard nếu metric names thay đổi.

## 16. Tại sao đọc application.yaml chưa đủ?

Giả sử repo có:

~~~yaml
outbound:
  inventory:
    connect-timeout: 700ms
    response-timeout: 3s
    max-connections: 40
    pending-acquire-timeout: 500ms
~~~

Đây là **các property do ứng dụng tự định nghĩa**, không phải Spring Boot built-in names. Nếu không có `@ConfigurationProperties`/binding code và không áp giá trị vào Apache/Reactor/JDK builder, file này **không thay đổi hành vi thực** của HTTP client.

### 16.1. Bốn lớp “cấu hình”

~~~mermaid
flowchart TD
    A["Desired configuration: YAML, env, CLI, defaults"] --> B["Resolved Environment + bound properties"]
    B --> C["Constructed HTTP client/connector/SSL/proxy/pool"]
    C --> D["Observed network behavior: timeout, TLS, route, HTTP version"]
    B --> E["Actuator /env, /configprops"]
    C --> F["Client descriptors + runtime metrics"]
    D --> G["Integration probe and packet/Mock server evidence"]
~~~

| Lớp | Chứng minh được | Chưa chứng minh |
| --- | --- | --- |
| Desired configuration | Team dự định giá trị nào | Bản đang chạy đã nhận giá trị? |
| Resolved/bound properties | Spring `Environment`/`@ConfigurationProperties` nhận giá trị nào | Builder có thực sự dùng chúng? |
| Constructed client | Object/connector được tạo với policy nào | Server có negotiate theo dự định? |
| Network-observed behavior | Timeout, TLS, proxy, redirects và protocol thực tế | Config source nào dẫn tới kết quả nếu không ghi provenance |

**Đích đến vận hành là đối chiếu cả bốn lớp.** Một screenshot `application-prod.yaml` hay response `/actuator/env` riêng lẻ không đủ chứng minh timeout đang có hiệu lực ở outbound connection.

### 16.2. Spring property source precedence

Spring Boot cho phép `application.yaml`, profile-specific files, env variables, JVM system properties, command-line options, config imports và nhiều nguồn khác. Nguồn ưu tiên cao hơn có thể override file cấu hình. Ví dụ:

~~~yaml
# application.yaml
outbound:
  inventory:
    response-timeout: 3s
~~~

~~~text
# Một nguồn override ở deploy:
OUTBOUND_INVENTORY_RESPONSETIMEOUT=5s
~~~

Giá trị runtime có thể là **5s**, nếu property binder của ứng dụng đã dùng nó đúng cách. Với Spring relaxed binding, dấu gạch nối bị bỏ khi chuyển tên property canonical sang environment variable (ví dụ `response-timeout` → `RESPONSETIMEOUT`). Xác minh từ [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) và xem thứ tự nguồn cấu hình đúng version. Không đoán dựa trên env var naming hoặc một file local duy nhất.

### 16.3. `@ConfigurationProperties` cho contract tường minh

~~~java
import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(
        prefix = "outbound.inventory",
        ignoreUnknownFields = false)
public record InventoryHttpProperties(
        URI baseUrl,
        Duration connectTimeout,
        Duration responseTimeout,
        int maxConnections,
        Duration pendingAcquireTimeout) {

    public InventoryHttpProperties {
        if (baseUrl == null || !"https".equals(baseUrl.getScheme())) {
            throw new IllegalArgumentException("HTTPS baseUrl required");
        }
        if (connectTimeout == null || connectTimeout.isNegative()
                || connectTimeout.isZero()) {
            throw new IllegalArgumentException(
                    "Positive connectTimeout required");
        }
        if (responseTimeout == null || responseTimeout.isNegative()
                || responseTimeout.isZero()) {
            throw new IllegalArgumentException(
                    "Positive responseTimeout required");
        }
        if (maxConnections < 1) {
            throw new IllegalArgumentException(
                    "maxConnections must be positive");
        }
        if (pendingAcquireTimeout == null
                || pendingAcquireTimeout.isNegative()
                || pendingAcquireTimeout.isZero()) {
            throw new IllegalArgumentException(
                    "Positive pendingAcquireTimeout required");
        }
    }
}
~~~

Record có constructor validation và là **application-specific config**. Cần enable binding bằng `@ConfigurationPropertiesScan` hoặc `@EnableConfigurationProperties(InventoryHttpProperties.class)`; constructor validation không chứng minh HTTP client builder đã dùng values này. Không dùng `baseUrl` tự do từ user input: outbound allowlist/SSRF policy vẫn cần enforcement.

### 16.4. Bind rồi phải wire vào builder

~~~java
ConnectionProvider provider =
        ConnectionProvider.builder("inventory")
                .maxConnections(props.maxConnections())
                .pendingAcquireTimeout(
                        props.pendingAcquireTimeout())
                .build();

HttpClient http = HttpClient.create(provider)
        .option(
                io.netty.channel.ChannelOption.CONNECT_TIMEOUT_MILLIS,
                Math.toIntExact(props.connectTimeout().toMillis()))
        .responseTimeout(props.responseTimeout());
~~~

Đây là minh họa Reactor Netty; client instance được tạo **một lần cho dependency**, không cho mỗi request. Vì responseTimeout có thể là phase-specific, ứng dụng vẫn cần total deadline. Đoạn này chưa thiết lập pending queue cap, TLS settings, DNS, proxy hoặc read-idle: kiểm đầy đủ policy thay vì coi năm dòng builder là một cấu hình production hoàn chỉnh.

## 17. Actuator: hữu ích nhưng không phải toàn bộ bằng chứng

Spring Boot Actuator có `env` và `configprops` để điều tra configuration property sources và values đã bind. Hai endpoints được **sanitization** và có rủi ro rò rỉ metadata/secret nếu mở quyền sai; không public cho Internet chỉ để debug.

### 17.1. Các endpoints có tác dụng gì?

| Actuator | Mục đích | Giới hạn |
| --- | --- | --- |
| `/actuator/env` | Environment properties, nguồn/cấu hình hiệu lực | Không chứng minh transport builder đã tiêu thụ |
| `/actuator/configprops` | Beans `@ConfigurationProperties` đã bind | Không chứng minh network behavior; output có thể sanitized |
| `/actuator/conditions` | Auto-configuration conditions matched/unmatched | Không chứng minh mọi custom factory đúng |
| `/actuator/beans` | Bean instances/types | Không tự tiết lộ safe pool/timeouts |
| `/actuator/health/readiness` | Readiness state | Không đại diện cho mọi HTTP dependency |
| `/actuator/metrics` | Meter names/data khi available | Không tự chứng minh TLS/proxy behavior |

Expose qua authenticated management path với RBAC, TLS, IP allowlist, logs/audit và `show-values` policy an toàn. Không bật `management.endpoint.env.show-values=ALWAYS` trên Internet hoặc để lộ key/truststore password. Xem [Spring Boot Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

### 17.2. Đừng coi sanitized values là “đã mất config”

Một Actuator field hiển thị masked/sanitized không có nghĩa bean nhận null hoặc hệ thống chưa lấy secret. Để kiểm secret được áp dụng, dùng behavior test/truststore fingerprint/certificate diagnostics **không log nội dung secret**; không bật full value exposure để chữa lỗi.

### 17.3. Nếu không dùng Spring Boot

JDK HttpClient hoặc Apache client thuần không có Actuator. Hãy tạo một **sanitized runtime client descriptor** ở điểm xây client, lưu loại transport, mã version, timeout durations, max connections, selected proxy/TLS policy alias, và kiểm nó bằng integration test. Descriptor là dữ liệu từ constructor, vẫn cần network-observed behavior để xác nhận handshake/timeout thực.

## 18. Xác minh transport nào đang được dùng thật

Một service có thể dùng đồng thời:

- `RestClient` backed by Apache HttpComponents `HttpComponentsClientHttpRequestFactory`.
- `RestClient` backed by JDK `JdkClientHttpRequestFactory`.
- `WebClient` backed by Reactor Netty `ReactorClientHttpConnector`.
- Custom JDK `java.net.http.HttpClient` cho một dependency riêng.
- Feign/OkHttp client được gọi từ một module khác trong cùng process.

Hai clients có cùng `baseUrl` nhưng pool, proxy/TLS configuration hoặc redirect policy khác nhau. **Không dựa vào HTTP client interface để suy transport thực tế.**

### 18.1. Runtime descriptor không chứa secrets

~~~java
public record OutboundClientDescriptor(
        String dependencyAlias,
        String facadeType,
        String transportType,
        String proxyPolicy,
        String tlsPolicy,
        long connectTimeoutMs,
        long responseTimeoutMs,
        int maxConnections,
        int pendingAcquireMaxCount,
        String configRevision) {}
~~~

Tạo descriptor **trong chính factory xây transport**, sau khi bound properties đã validate và được áp vào builder. Khi client rebuild, gắn descriptor mới vào release metadata. Không dùng nó như một nơi lưu user, password, proxy credentials, private keys, raw hostname nội bộ nhạy cảm hoặc toàn bộ truststore content.

Ví dụ log minh họa:

~~~json
{
  "event": "outbound_client_config_applied",
  "dependency": "inventory",
  "facade": "WebClient",
  "transport": "ReactorNetty",
  "connectTimeoutMs": 700,
  "responseTimeoutMs": 3000,
  "maxConnections": 40,
  "pendingAcquireMaxCount": 80,
  "tlsPolicy": "internal-mtls-v3",
  "proxyPolicy": "direct-internal",
  "configRevision": "sha256:config-revision-example"
}
~~~

**Descriptor vẫn chưa phải network proof**. Một library có thể ignore một property, default khác, hoặc caller dùng client khác. Kết hợp bean wiring assertions, fake-server tests và observations như các phần tiếp theo.

### 18.2. Factory nào tạo RestClient?

Nếu dùng Spring Boot auto-configured `RestClient.Builder`, tránh tự thay bằng `RestClient.create()` trong một gateway vì có thể mất observations/interceptors/request factory đã cấu hình. Trong integration test, thay vì chỉ assert `RestClient` bean tồn tại, dùng local server/proxy để kiểm:

1. Request đi qua đúng transport factory đã cấu hình.
2. Timeout ngắn có hiệu lực đối với slow downstream.
3. TLS/cert validation không bị disable.
4. Header/traceparent/correlation propagation hoạt động.
5. Connection pool stats của **đúng manager** đổi khi thực hiện call.

Khi transport factory không expose public getter, dùng custom wiring/factory bean test hoặc instrumented fake connector. Không dùng Java reflection mở private fields của framework như cơ chế quan sát production.

## 19. JDK HttpClient: introspection và on-wire verification

JDK `HttpClient` cho phép truy vấn một số effective builder-level options:

~~~java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(700))
        .followRedirects(HttpClient.Redirect.NEVER)
        .proxy(ProxySelector.of(
                new InetSocketAddress("127.0.0.1", 8888)))
        .version(HttpClient.Version.HTTP_2)
        .build();

assert client.connectTimeout()
        .orElseThrow().equals(Duration.ofMillis(700));
assert client.followRedirects() == HttpClient.Redirect.NEVER;
assert client.proxy().isPresent();
assert client.version() == HttpClient.Version.HTTP_2;
~~~

**Giới hạn:** các getters cho biết cấu hình của object. `client.version() == HTTP_2` là preferred HTTP protocol, **không phải protocol thực được negotiate**. Khi gửi request:

~~~java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
System.out.println(response.version()); // HTTP_1_1 hoặc HTTP_2
~~~

Nếu kết nối HTTPS, kiểm TLS session khi được cung cấp:

~~~java
response.sslSession().ifPresent(session -> {
    System.out.println(session.getProtocol());
    System.out.println(session.getCipherSuite());
});
~~~

Không dump private key, truststore password, session secrets hoặc mọi headers. TLS session negotiated protocol/cipher **không chứng minh truststore/hostname validation có an toàn**; cần negative tests với certificate không tin cậy/hostname mismatch.

### 19.1. Request timeout không đồng nhất với connect timeout

~~~java
var client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(700))
        .build();

var request = HttpRequest.newBuilder(target)
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();
~~~

`client.connectTimeout()` thuộc client, `request.timeout()` thuộc HTTP request. Khi dùng streaming response body, cần chú ý lifecycle consume/body read/cancellation; không coi request timeout là một total deadline bất biến bao trùm mọi custom streaming operation trong mọi JDK/handler.

### 19.2. Một sai lầm trong Spring RestClient

~~~text
application.yaml: outbound.inventory.connect-timeout=700ms

RestClient.builder().baseUrl(...).build()
  -> custom ClientHttpRequestFactory chưa sử dụng 700ms

Actual connection: timeout theo factory/default
~~~

Đó là lý do phải kiểm **HTTP request factory** và thực hiện connect fault test, không chỉ nhìn `Environment`.

## 20. Kiểm chứng TLS, hostname và truststore

Một đợt nâng cấp JDK/Netty/Apache có thể thay TLS provider, ALPN, cipher suites, certificate parsing hoặc truststore default. Một kết nối thành công tới production chưa chứng minh chính sách verification đúng.

### 20.1. Bộ test TLS

| Test endpoint | Kỳ vọng |
| --- | --- |
| Server certificate được CA test tin cậy, SAN đúng hostname | Handshake thành công |
| SAN không khớp hostname | Kết nối thất bại theo hostname verification policy |
| Self-signed/unknown CA | Fail closed |
| Expired certificate | Fail closed |
| Server chỉ hỗ trợ protocol/cipher bị cấm | Fail closed |
| mTLS server yêu cầu client certificate | Chỉ client có keystore/cert hợp lệ mới thành công |
| Server có ALPN HTTP/2 | Protocol được negotiate/ghi nhận đúng |
| Proxy CONNECT tới HTTPS | Tunnel và TLS verification vẫn đúng |

Các certificates/keys dùng **fixture test**; không sử dụng production secrets trong CI. Không bỏ TLS verification để xử lý lỗi sau upgrade: `trust-all` hoặc `hostnameVerifier=(host,session)->true` biến regression test thành false positive.

### 20.2. Truststore là một policy, không phải password để log

Runtime snapshot nên ghi alias/config revision/truststore digest công khai theo policy, **không** log private key hay password. Khi có CertificateException, kiểm certificate chain/SAN, intermediate CAs, clock skew, proxy interception, TLS provider và truststore location/version đúng process. Đừng tự tải CA từ HTTP URL trong lúc incident rồi trust ngay.

### 20.3. Server-name/redirect/SSRF

TLS hostname verification có thể pass nhưng request vẫn đi tới host không được phép nếu URI lấy từ input không kiểm. Thiết kế destination allowlist và redirect policy per dependency; sau upgrade, kiểm SSRF egress policy vẫn có hiệu lực với DNS changes, HTTP redirects và proxy. TLS là một lớp, không phải toàn bộ outbound security.

## 21. Kiểm chứng proxy và DNS routing

Trong enterprise, outbound HTTP call có thể đi:

~~~text
Orders -> direct Inventory (private network)
Orders -> forward proxy -> external Payments
Orders -> service mesh sidecar -> Inventory
~~~

Nếu `HTTPS_PROXY`/`HTTP_PROXY`/`NO_PROXY` hoặc JVM properties/ProxySelector bị thay khi nâng cấp image, request có thể bất ngờ đi qua proxy hoặc bypass proxy. **Không giả định mọi Java library tự động đọc biến môi trường theo cùng một cách.** JDK, Apache và Reactor Netty có proxy configuration riêng.

### 21.1. Local proxy integration test

1. Dựng local fake HTTP proxy có request capture.
2. Dựng target test server, cấu hình client proxy explicitly.
3. Gửi HTTP call; assert proxy thấy request theo protocol contract.
4. Với HTTPS, assert `CONNECT` và TLS handshake tới target vẫn verify certificate.
5. Gửi request tới no-proxy destination; assert proxy **không** thấy request đó.
6. Mô phỏng proxy `407 Proxy Authentication Required` và verify error handling.
7. Kiểm không forward `Proxy-Authorization` tới origin server.

Đừng ghi proxy credentials trong debug log hoặc đưa vào query string. Kiểm DNS ở client-side vs proxy-side theo routing architecture; một số proxies resolve host name ở phía proxy, không phải client.

### 21.2. DNS failover khác pool lifecycle

HTTP clients có thể giữ keep-alive connections đến IP cũ sau khi DNS record đổi. DNS TTL/connection TTL/maxIdleTime và service discovery phải được thiết kế cùng nhau; không giả định mỗi request sẽ resolve DNS lại. Khi rolling update downstream:

- Kiểm traffic có chuyển sang pods mới sau khi pods cũ drain không.
- Kiểm stale connections và connection resets.
- Kiểm pool maxLifeTime/idle eviction đủ để chuyển backend dần.
- Không đặt TTL cực ngắn gây reconnect/TLS churn quá mức.

## 22. Verify effective timeouts bằng faults, không bằng ngủ đoán

Một test đơn lẻ `Thread.sleep(3000)` rồi assert client timeout sau 3 giây dễ flaky. Sử dụng fake HTTP server/proxy với các pha rõ ràng:

| Fault | Phase mong đợi | Tham số cần kiểm |
| --- | --- | --- |
| Blackhole/unroutable destination trong test network | Connect | Connect timeout/bulkhead |
| Server nhận request rồi không gửi headers | Waiting headers | Response/request deadline |
| Server gửi headers rồi drip body chậm | Reading body | Read-idle/overall deadline |
| Pool max 1, request A giữ body | Waiting lease | Pending acquire timeout |
| TLS server không hoàn tất handshake | TLS phase | Handshake timeout, deadline |
| Proxy không trả CONNECT | Proxy tunnel | Proxy/connect deadline |
| Server trả 429 + Retry-After | Retry scheduler | Retry budget/backoff |
| Server trả 503 rồi 200 | Resilience semantics | Attempts, status handling |

### 22.1. Mỗi timeout phải có evidence

~~~text
Configured in YAML: 700ms
Bound property: 700ms
Builder applied: CONNECT_TIMEOUT_MILLIS=700
Test: blackhole connect terminated within bounded upper test deadline
Observed error classification: connect timeout
~~~

Đây là **ví dụ kỳ vọng**, không phải một số liệu đã đo. Deadline test nên có margin và phân biệt lỗi network/platform khác với lỗi timeout. Không kiểm exact elapsed time tới từng mili-giây trên shared CI runner; dùng upper bound hợp lý + fault chứng minh phase bị chặn.

### 22.2. Cần một overall deadline

Một operation có thể mất 400ms pending acquire, 600ms connect, 2s response, rồi retry 3 lần với backoff. Mỗi timeout riêng đều pass nhưng tổng vượt SLA. Budget phải được propagate từ caller và giảm qua retries, không reset thành full SLA sau mỗi lần thử. Trong draining state, budget còn bị giới hạn bởi remaining shutdown grace.

### 22.3. Cẩn thận khi thay transport

`responseTimeout` của Reactor Netty, `responseTimeout` của Apache Classic và `HttpRequest.timeout` của JDK không mặc định có **cùng timing semantics**. Khi migrate transport, test các faults theo pha, không chỉ copy numeric values rồi tuyên bố behavioral parity.

## 23. Admission gate: dừng nhận outbound operations mới một cách nguyên tử

Một shutdown flag dạng `volatile boolean draining` kết hợp `inFlight++` rời rạc có thể tạo race: thread A đã kiểm flag `false`, thread B chuyển draining và thấy active=0, đóng client; sau đó A mới tăng active và bắt đầu HTTP call trên client đã đóng. Dùng một **atomic admission gate** cho các logical operations mà component sở hữu.

### 23.1. Java gate dùng lock và condition

~~~java
import java.time.Duration;
import java.util.concurrent.Callable;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

public final class OutboundAdmissionGate {
    private final ReentrantLock lock = new ReentrantLock();
    private final Condition noInflight = lock.newCondition();
    private boolean draining;
    private int inFlight;

    public <T> T execute(Callable<T> call) throws Exception {
        lock.lock();
        try {
            if (draining) {
                throw new IllegalStateException("Gateway is draining");
            }
            inFlight++;
        } finally {
            lock.unlock();
        }

        try {
            return call.call();
        } finally {
            lock.lock();
            try {
                inFlight--;
                if (inFlight == 0) {
                    noInflight.signalAll();
                }
            } finally {
                lock.unlock();
            }
        }
    }

    public boolean drain(Duration timeout)
            throws InterruptedException {
        long remaining = timeout.toNanos();
        lock.lockInterruptibly();
        try {
            draining = true;
            while (inFlight > 0 && remaining > 0) {
                remaining = noInflight.awaitNanos(remaining);
            }
            return inFlight == 0;
        } finally {
            lock.unlock();
        }
    }

    public boolean isDraining() {
        lock.lock();
        try {
            return draining;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Đây là **một primitive cho synchronous logical operations**, không phải cơ chế Spring Boot tự cung cấp. `drain` chuyển state khi giữ lock và chờ các operations đã được admit; không có cửa sổ giữa check flag và increment. Nó **không** tự cancel tasks quá deadline, không kiểm business operation đã commit, không quản lý các HTTP calls bypass gate, và không đủ cho reactive `Mono` tạo ra rồi subscribe sau khi method trả về.

### 23.2. Lỗi phổ biến khi áp dụng gate cho Reactor

~~~java
// SAI: chỉ bao lúc tạo publisher (lazy), inFlight sớm về 0.
Mono<Order> mono = gate.execute(
        () -> webClient.get().uri("/orders/42")
                .retrieve().bodyToMono(Order.class));
~~~

Với reactive pipeline, **admission/exit phải gắn với subscription lifecycle**, không phải lúc tạo publisher. Sử dụng reactive operator/lifecycle hook phù hợp (`defer`, `doFinally`, `usingWhen` hoặc một custom filter được kiểm thử), xử lý **complete/error/cancel** và không để retry resubscription tạo work sau draining. Nếu chọn automatic instrumentation từ framework, xác minh nó áp dụng cho tất cả request paths.

### 23.3. Grace period không tự cancel

`gate.drain(Duration.ofSeconds(10))` trả `false` nếu còn in-flight sau 10s, nhưng những calls có thể đang chạy. Owner phải tiếp tục:

1. Ghi số in-flight còn lại và identifiers an toàn.
2. Cancel futures/subscriptions có quyền sở hữu.
3. Đóng response bodies còn mở.
4. Cho một cleanup deadline nhỏ hơn remaining shutdown grace.
5. Đóng client/connection manager sau khi tasks đã ngừng hoặc chấp nhận forced shutdown theo policy.

Đừng gọi `client.close()` blocking vô hạn sau khi gate đã báo timeout; điều đó đánh bại bounded shutdown.

## 24. Runbook: xác minh một instance thực sự drain thành công

### 24.1. Trước khi phát TERM

Ghi baseline: service version/artifact digest, active profiles/config revision, active requests, outbound active/leased/pending, CPU/heap/native memory, pool acquire errors, 5xx/timeouts, open streams, queue lag và retry backlog.

### 24.2. Trong quá trình drain

1. Ngừng admission của instance theo ingress/orchestrator policy.
2. Đánh dấu readiness false, xác nhận gateway dần rút endpoints.
3. Phát TERM qua cơ chế đúng của môi trường, không giả lập bằng đóng browser connection.
4. Đo active in-flight requests giảm; không có new logical operations sau boundary.
5. Kiểm các call Inventory/Payment đã admit còn được phép hoàn tất trong deadline.
6. Theo dõi response resets/499/502/503 theo **ngữ nghĩa của từng proxy** (499 có thể là code không chuẩn của một số proxies).
7. Kiểm outbound pool pending/leased giảm, reactive subscriptions/streams được release.
8. Xác nhận process exit trước forced kill.

### 24.3. Sau khi Pod/process kết thúc

Kiểm:

- Event/exit reason cho biết grace hay forced termination.
- Tỷ lệ requests bị cancel/timeout trong window có vượt SLO không.
- In-flight operations nào có outcome chưa rõ; xử lý qua idempotency/reconciliation.
- Không còn background workers của process cũ (nếu process đã exit).
- Không có double-commit hoặc duplicate side effects do retry/restart.
- New instances đã ready và pool metrics/transport config đúng release.

### 24.4. Không coi “Pod exited 0” là bằng chứng đầy đủ

Một process có exit code 0 vẫn có thể rơi requests nếu đóng HTTP clients sớm, mất event trước commit hoặc chờ không đủ để load balancer drain. Ghép **request-level evidence** và **client lifecycle metrics** với container exit status.

## 25. Incident playbooks theo triệu chứng

### 25.1. Sự cố A: nhiều 502/connection reset khi rolling update

**Triệu chứng:** p99 latency tăng, upstream proxy ghi connection reset khi pod đang Terminating.

Kiểm lần lượt:

1. Termination timeline: Pod mark Terminating, readiness false, SIGTERM, process exit.
2. `terminationGracePeriodSeconds` có đủ cho preStop + Spring phases + cleanup?
3. Request/response đang xử lý có bị cắt ngay khi client pool close?
4. Spring server `server.shutdown` effective value ở đúng running release?
5. Có retry worker/async callback tiếp tục gọi HTTP sau gateway đóng?
6. Ingress/keep-alive connections còn được gửi tới Pod trong propagation delay?
7. Có timeout upstream thấp hơn drain window làm caller tự cancel sớm?

**Khắc phục:** chỉnh admission, lifecycle ordering và timeout budget; chỉ mở rộng grace period nếu cần thực tế và được orchestration hỗ trợ. Không tăng graceful timeout vô hạn để che hung request streams.

### 25.2. Sự cố B: sau nâng cấp, pool pending tăng dù app.yaml không đổi

**Giả thuyết:** resolved Reactor/Apache version mới có default khác; config binding không wire; response body leak hoặc HTTP/2 negotiation đổi.

Kiểm:

- Runtime dependency tree và actual client transport.
- Pool total/per-route max, leased, pending, wait-time p95/p99.
- Response streams/`DataBuffer` đang được consume/close/cancel?
- `pendingAcquireTimeout` ở Reactor Netty có đúng giá trị thực không?
- Một destination đang hot hay toàn bộ pool cạn?
- Changes trong connection TTL/idle eviction, HTTP version, retry attempts.

**Không** chỉ tăng `maxConnections` cho tới khi pending biến mất. Nếu body leak, số leased sẽ tiếp tục tăng theo capacity.

### 25.3. Sự cố C: TLS handshake fail trên canary

**Triệu chứng:** `SSLHandshakeException`/certificate path building error chỉ trên image/JDK mới.

Kiểm:

1. JVM vendor/version, truststore location/CA chain revision, JVM system properties.
2. Certificate SAN, expiration, intermediate CAs, system clock.
3. SNI/hostname gửi đúng cho destination, không bị proxy đổi target.
4. TLS protocol/cipher support giữa client và downstream.
5. Client certificate/keystore nếu mTLS.
6. ALPN/HTTP/2 negotiation; kiểm local TLS fixture với cert hợp lệ/không hợp lệ.

**Không** sửa tạm bằng trust-all hoặc disable hostname verification. Rollback hoặc cập nhật truststore/cert/provider có kiểm chứng.

### 25.4. Sự cố D: `NoSuchMethodError` sau upgrade

**Triệu chứng:** code compile thành công nhưng lúc runtime gọi Netty/Apache/Spring thì xảy ra `NoSuchMethodError`, `ClassNotFoundException` hoặc `LinkageError`.

Kiểm runtime dependency graph, BOM overrides, duplicate jars, shaded dependencies và deployment artifact thực. Chọn một bộ versions compatible, rebuild/retest artifact; không copy một jar từ máy developer lên production để chữa classpath.

### 25.5. Sự cố E: trace mất hoặc duplicate sau library upgrade

Kiểm OpenTelemetry Java agent, Micrometer tracing, Spring Boot auto-configured `RestClient.Builder`/`WebClient.Builder`, propagators (W3C/B3), context transfer qua threads và instrumentation owner. Một Java agent mới cộng manual `SpanKind.CLIENT` filter cũ có thể sinh duplicate spans. Tracing failure không đồng nghĩa HTTP client failed; kiểm network separately.

### 25.6. Sự cố F: pod không dừng, bị SIGKILL

Kiểm stuck streaming response bodies, pending `HttpClient.close()` JDK 21, event loop disposed không đúng owner, executor chưa shutdown, background jobs không dừng, exporter flush chưa bounded và shutdown hooks có signal nhận đúng không. Dùng thread dump/metrics trong môi trường staging khi còn process; sau SIGKILL chỉ còn container logs/diagnostic artifacts đã thu thập trước.

## 26. Canary, rollback và go/no-go gates

Một canary chỉ nên được so với baseline nếu cùng loại request, region, dependency health và load level. Ví dụ release plan:

~~~text
Stage 0: test CI, local fake network, staged TLS, shutdown drill
Stage 1: canary một instance hoặc 1% traffic
Stage 2: 10% traffic sau gate pass
Stage 3: 50% traffic sau gate pass
Stage 4: full rollout + postdeploy observation
~~~

Tỷ lệ trên là **ví dụ**, không phải quy định cho mọi SLO. Nên có **automatic rollback/stop signal** dựa trên metrics có threshold được thỏa thuận trước và quan sát đủ requests để có ý nghĩa.

### 26.1. Release gates

| Gate | Điều kiện pass | Nếu fail |
| --- | --- | --- |
| Dependency compatibility | Versions resolved/locks/SBOM as approved | Stop build |
| Effective config | Bound + applied + network behavior đúng | Block deploy |
| TLS/proxy | Positive/negative handshake/route tests pass | Block deploy |
| HTTP correctness | Status/error/redirect/retry semantics đúng | Block deploy |
| Pool | No leak, pending/acquire latency within budget | Block deploy |
| Shutdown | In-flight drain/cancellation trong grace; không forced kill | Block deploy |
| Canary error rate | Không vượt error budget threshold đã định | Rollback/hold |
| Canary latency | p95/p99 không suy giảm vượt threshold | Rollback/hold |
| Connection churn | Không tăng bất thường do pool/config change | Investigate |
| Auth/privacy | Không mất TLS, tokens, headers, egress policies | Immediate rollback |
| Trace/metrics | Không mất hoàn toàn visibility khi rollout | Hold nếu chặn diagnosis |

### 26.2. Rollback cũng có thể rủi ro

Rollback app artifact không luôn rollback configuration/truststore/schema/proxy changes. Phải kiểm rollback matrix:

- Old artifact có compatible database schema/config format?
- Old HTTP library có hoạt động với truststore/cipher policy mới?
- Proxy ACL/client certificate rotation có còn cho phép old release?
- Outbound idempotency/reconciliation state có tồn tại qua versions?
- Nếu rolling back giữa in-flight writes, có cách xác định outcomes?

Không rollback một migration không backward-compatible mà chưa có kế hoạch khôi phục. Ưu tiên *expand/contract* và dual compatibility cho schema/config.

## 27. Unit test admission gate: không đóng client khi còn in-flight

Test trước hết chứng minh state transition nguyên tử trong phần 23, không cần network:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class OutboundAdmissionGateTest {
    @Test
    void drainWaitsForInFlightAndRejectsNewWork()
            throws Exception {

        OutboundAdmissionGate gate = new OutboundAdmissionGate();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try (var executor = Executors.newFixedThreadPool(2)) {
            var active = executor.submit(() ->
                    gate.execute(() -> {
                        started.countDown();
                        assertTrue(release.await(
                                2, TimeUnit.SECONDS));
                        return "ok";
                    }));

            assertTrue(started.await(2, TimeUnit.SECONDS));

            var draining = executor.submit(() ->
                    gate.drain(Duration.ofSeconds(3)));

            long deadline = System.nanoTime()
                    + Duration.ofSeconds(2).toNanos();
            while (!gate.isDraining()
                    && System.nanoTime() < deadline) {
                TimeUnit.MILLISECONDS.sleep(5);
            }
            assertTrue(gate.isDraining());
            assertThrows(IllegalStateException.class,
                    () -> gate.execute(() -> "new-work"));
            assertFalse(draining.isDone());

            release.countDown();
            assertEquals("ok", active.get(2, TimeUnit.SECONDS));
            assertTrue(draining.get(2, TimeUnit.SECONDS));
        }
    }
}
~~~

Ví dụ yêu cầu **JDK 19+** vì `ExecutorService` được dùng trong try-with-resources; có thể sửa thành `shutdownNow()` trong `finally` cho JDK 17. Đây chỉ là test lock/admission, **không chứng minh Spring lifecycle, TCP draining hay database outcome**. Test thực tế cần dọn tasks trong `finally` kể cả assertion thất bại: nếu latch `release` không được mở, `ExecutorService.close()` có thể chờ tới task timeout. Sắp đặt test helper cleanup để không làm CI treo.

### 27.1. Test đường drain timeout

~~~text
1. Gate có một call giữ bằng CountDownLatch.
2. Gọi drain với budget 100ms.
3. Assert drain trả false.
4. Assert request mới bị reject.
5. Release call cũ.
6. Assert in-flight về 0.
7. Không đóng underlying client cho tới khi owner đã cleanup/cancel.
~~~

Test không dùng `Thread.sleep` dài để giả định call đang chạy; đợi latch từ action đang thực hiện và poll state có deadline.

### 27.2. Test reactive subscription

Với `WebClient`, phải test:

- Publisher tạo trước drain nhưng subscribe sau drain → **reject** theo policy.
- Subscription đã bắt đầu trước drain → còn được hoàn tất/cancel trong budget.
- `doFinally`/resource cleanup chạy sau `ON_COMPLETE`, `ON_ERROR` và `CANCEL`.
- Retry resubscription sau drain không tự tạo logical work mới.
- Sau cancellation, Reactor Netty provider active/pending trở về baseline.

Unit test tạo `Mono` nhưng không subscribe **không đủ**. Dùng `StepVerifier`, fake upstream và latches để mô phỏng cancellation/timing.

## 28. Integration test shutdown với fake Inventory

Dùng local MockWebServer/WireMock/test HTTP server:

~~~mermaid
sequenceDiagram
    participant Test as Test Driver
    participant App as Orders App
    participant Mock as Mock Inventory
    Test->>App: POST /orders (A)
    App->>Mock: GET /slow
    Mock-->>App: 200 headers, slow body
    Test->>App: Trigger draining / TERM
    Note over App: New logical requests rejected
    Test->>App: POST /orders (B)
    App-->>Test: Not admitted / gateway rerouted
    Mock-->>App: Remaining body
    App-->>Test: A completes within grace
    Note over App: Close clients/pools
    Test->>Test: Assert process exit and resource cleanup
~~~

### 28.1. Hai mức test không thay thế nhau

1. **ApplicationContext lifecycle test:** đóng context rồi kiểm beans, clients, executors đã stop đúng. Không bắt buộc có Kubernetes signal/EndpointSlice.
2. **Process/orchestrator integration test:** chạy application thật như subprocess/container, phát SIGTERM/Pod deletion, đo readiness, in-flight responses, exit time, termination events. Mức này mới chứng minh signal handling và runtime lifecycle.

Một test `context.close()` pass **không** chứng minh container image có PID 1 truyền SIGTERM hoặc readiness traffic drain đúng.

### 28.2. MockServer test đường client

~~~java
// Pseudocode cho một integration test có orchestrator riêng:
mockInventory.enqueue(
        slowResponseWithHeadersThenBody());

var operationA = sendPostOrdersAsync();
awaitInventoryRequestArrived();

triggerAppShutdown();
assertNewLogicalOperationsNotAdmitted();

releaseInventoryResponseBody();
assertOrderACompletesWithinGrace();
assertNoNewOutboundRequestsAfterDrainBoundary();
assertAppTerminatesCleanly();
~~~

Các helpers trên **là pseudocode**, không phải thư viện Java có sẵn. Đặt deterministic latches tại mock server và test driver để tránh scheduling race. Khi một application restart sau `SIGKILL`, test thêm idempotency/reconciliation để phát hiện ambiguous outcome của operation A.

### 28.3. Kiểm close order bằng fake resources

Tạo fake `RetryScheduler`, `OutboundGateway` và `ConnectionProvider` ghi state transitions:

~~~text
stopAdmission
awaitInFlight
cancelRemaining (optional)
closeResponseBodies
disposeConnectionProvider
flushTelemetry
contextTerminated
~~~

Assert không có `acquireConnection` sau `disposeConnectionProvider`, không có scheduler callbacks sau cancel và `awaitInFlight` thực sự chờ active calls. Sau đó chạy một integration test với transport thật để kiểm event loop/pool.

## 29. Regression matrix cho nâng cấp thư viện

Một matrix tối thiểu cần bao quát behavior, version và failure modes:

| # | Kịch bản | Before/after assertions |
| ---: | --- | --- |
| 1 | Dependency resolution | Spring/Apache/Reactor/Netty versions được pin đúng |
| 2 | Application startup | Không `NoSuchMethodError`/`LinkageError` |
| 3 | Spring REST client wiring | Actual request factory/transport đúng |
| 4 | Spring WebClient wiring | Actual connector và provider đúng |
| 5 | JDK connect timeout | Fault connect trong test được giới hạn |
| 6 | Apache pool lease timeout | Pending waiter timeout đúng |
| 7 | Reactor pending acquire | Bound queue/max/pending timeout |
| 8 | Response headers delay | Response/request deadline đúng |
| 9 | Read body idle | Body stream không treo vô hạn |
| 10 | Body exceeds byte cap | Bị reject/cancel, không OOM |
| 11 | TLS trusted chain/SAN valid | Handshake OK |
| 12 | TLS untrusted/expired/SAN wrong | Fail closed |
| 13 | mTLS client cert valid/invalid | Chỉ trusted identity pass |
| 14 | ALPN HTTP/2 | Negotiate protocol theo capability |
| 15 | HTTP/1.1 keep-alive | Reuse/lease lifecycle đúng |
| 16 | HTTP/2 stream cancel | Không giữ stream slot vô hạn |
| 17 | Proxy HTTP route | Proxy capture đúng |
| 18 | HTTPS CONNECT | Tunnel và TLS validation đúng |
| 19 | `NO_PROXY` route | Không đi proxy theo policy |
| 20 | Proxy `407` | Auth/error semantics không leak |
| 21 | Redirect same-origin | Policy cho phép hoặc từ chối đúng |
| 22 | Redirect cross-origin | Không forward credentials/headers trái policy |
| 23 | Retry 503 → 200 | Attempts/budget/backoff đúng |
| 24 | Retry POST ambiguous outcome | Idempotency/operation status đúng |
| 25 | Invalid JSON/4xx/5xx | Error mapping và body cleanup đúng |
| 26 | JDK streaming InputStream | Close/cancel và follow-up request OK |
| 27 | RestClient exchange body | Không trả stream sau callback |
| 28 | WebClient DataBuffer cancel | Buffers được release, không native memory leak |
| 29 | Apache pool max 1 | Pending→release→follow-up success |
| 30 | Reactor provider max 1 | Cancel/dispose không giữ pending |
| 31 | Executor change | Request context/traceparent không mất |
| 32 | Active request + SIGTERM | Complete trước grace nếu đủ budget |
| 33 | Request mới sau drain | Không được nhận bởi old instance |
| 34 | Hung body + grace deadline | Bounded cancellation/forced outcome |
| 35 | Graceful JDK client shutdown | Không block vô hạn do body chưa close |
| 36 | Apache close | Leased/pending về baseline |
| 37 | Reactor global resources | Không bị dispose bởi một unrelated gateway |
| 38 | Telemetry exporter down | Business flow không bị hỏng vì exporter nếu policy vậy |
| 39 | Runtime config override | Applied value khớp effective property |
| 40 | Truststore/proxy config change | Observed behavior phản ánh thay đổi |
| 41 | Canary metrics | Error, latency, acquire timeout không regression |
| 42 | Rollback compatibility | Old artifact/config/schema tương thích |
| 43 | Build artifact digest | Deploy đúng version đã test |
| 44 | Shutdown after repeated releases | Không leak event loops/threads |

### 29.1. Test nào phù hợp unit, integration, staging?

| Tầng | Mục tiêu |
| --- | --- |
| Unit | Config validation, admission gate, timeout budget math, retry policy |
| Component | Factory wiring, request factory selection, custom interceptors |
| Integration | Real JDK/Apache/Reactor transport + fake HTTP/TLS/proxy |
| Process | Spring Boot context/OS signals/bean lifecycle |
| Staging | Kubernetes EndpointSlice/readiness/TERM, rolling updates, sidecars |
| Canary | Metrics từ traffic thực, SLO, rollback |

Không cần cho mọi test chạy trên production; ưu tiên tái tạo có kiểm soát ở CI/staging và chỉ quan sát canary bằng telemetry có giới hạn.

### 29.2. Test phải dùng đúng version artifact

Nếu CI chạy JDK 21 nhưng production image dùng JDK 17, test shutdown APIs có thể pass trong CI mà artifact production không tương thích. Pin toolchain/runtime versions, kiểm `java -version` hoặc build metadata **của image chạy thật**, và so artifact digest giữa staging/canary/production. Nếu library có native Netty transport khác theo OS/architecture, thêm test matrix phù hợp nền tảng đó.

## 30. Anti-patterns và cách sửa

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đóng outbound pool ngay khi SIGTERM | In-flight requests thất bại | Stop admission → drain → dispose |
| Chỉ đổi readiness false rồi tin traffic ngừng lập tức | Race với gateway propagation/keep-alive | Test orchestrator thật, grace budget có margin |
| Coi liveness là readiness | Restart Pod đang drain | Phân biệt probes |
| Đặt `preStop` quá lâu | Không còn budget cho application drain | Đo preStop trong tổng termination grace |
| Dùng shell PID 1 không forward SIGTERM | JVM không chạy shutdown lifecycle | Dùng `exec`/runtime signal handling đúng |
| Cho retry scheduler tiếp tục chạy khi draining | Work mới dùng client đã đóng | Stop schedulers, bound retries và deadline |
| Tự tăng mọi timeout khi shutdown | Vượt grace, force kill | Remaining budget và cancel policy |
| Đóng shared client mỗi HTTP request | Socket churn, mất pool reuse | Application-scoped owner |
| Không đóng client/providers khi context kết thúc | Thread/event-loop/connection leak | Bean lifecycle có ownership rõ |
| Dispose global Reactor HttpResources ở một gateway | Phá mọi WebClient khác | Spring-managed resources hoặc own provider |
| Chờ `HttpClient.close()` JDK 21 khi InputStream còn mở | Shutdown treo | Consume/cancel/close bodies, bounded shutdown |
| Gọi JDK 21 shutdown API trong project Java 17 | Compile fail | Kiểm JDK target/toolchain trước |
| Dùng Apache Classic close logic cho Async client | Lifecycle không khớp | Dùng đúng client/manager API |
| Chỉ kiểm `application.yaml` | Properties có thể bị override/bỏ qua | Resolve/bind/apply/observe |
| Chỉ kiểm `/actuator/env` | Không biết builder có dùng config | Factory descriptor + behavioral test |
| Public `/actuator/env` để debug | Lộ secrets/metadata | RBAC/TLS/sanitization |
| Bật `show-values=ALWAYS` trong prod | Secret leak | Giữ sanitization và dùng behavior tests |
| Log full environment/proxy password/truststore | Rò secrets | Sanitized allowlisted descriptor |
| Cho rằng client yêu cầu HTTP/2 nghĩa là đã negotiate HTTP/2 | Sai protocol behavior | Assert response negotiated version |
| Cho rằng TLS handshake OK đồng nghĩa hostname verify đúng | Có thể trust-all | Negative TLS SAN/untrusted tests |
| Disable TLS verification khi upgrade fail | Mở lỗ hổng MITM | Sửa cert/truststore/host, rollback |
| Dùng `HTTPS_PROXY` và tin mọi client đọc giống nhau | Route bypass/khác nhau | Explicit proxy policy và local proxy tests |
| Một `ConnectionProvider` mới cho mỗi request | Resource churn, khó dispose | Reuse theo dependency/lifecycle |
| Tăng max connections che body leak | Saturation quay lại | Đóng body, đo leased/pending |
| Đặt `maxAttempts` cao trên draining Pod | Retry kéo dài qua kill deadline | Cut retries theo remaining budget |
| Coi cancel client là rollback Payment | Duplicate side effects | Idempotency/reconciliation |
| Nâng một Netty jar riêng ngoài Boot BOM không test | Binary incompatibility | Audit runtime graph, migrate có kiểm soát |
| Tin version trong build file thay runtime graph | Transitive override bị bỏ sót | Resolved dependencies + artifact digest |
| Chỉ chạy unit tests khi nâng TLS/HTTP client | Miss wire-protocol regression | Fake TLS/proxy/network tests |
| Không có rollback artifact/config | Cannot revert incident | Versioned rollout + compatibility plan |
| Canary so metrics từ hai traffic profiles khác nhau | False regression/false pass | Baseline normalized theo workload |
| Chỉ xem exit code 0 | Mất request không được phát hiện | Correlate request-level outcomes + shutdown timeline |
| Kiểm “graceful” bằng `context.close()` duy nhất | Không test PID1/TERM/Kubernetes | Process/orchestrator integration |
| Gắn trace ID, tenant/user ID vào metric labels | Cardinality/PII leak | Route/dependency/status labels hữu hạn |
| Ghi lỗi “timeout” chung cho mọi phase | Sửa nhầm thông số | Phân biệt acquire/connect/headers/read/overall |

### 30.1. Checklist code review về lifecycle

- [ ] Một owner chịu trách nhiệm cho mỗi shared HTTP client/manager/provider?
- [ ] New logical operations bị reject khi draining với atomic admission?
- [ ] Background schedulers/queue consumers dừng phát work mới?
- [ ] In-flight work được chờ với deadline nhỏ hơn termination grace?
- [ ] Retry policy tôn trọng remaining operation/shutdown budget?
- [ ] Response bodies/stream publishers được consume/close/cancel đủ success/error/cancel?
- [ ] Shared Reactor Netty global resources không bị đóng bởi unrelated gateway?
- [ ] JDK target version khớp APIs sử dụng, đặc biệt `HttpClient.shutdown()`?
- [ ] Apache Classic/Async close được dùng đúng loại?
- [ ] Telemetry flush có budget, không chặn JVM exit vô hạn?
- [ ] Có test process SIGTERM và forced deadline?
- [ ] Outcome ambiguous của POST/PUT có idempotency/reconciliation policy?

### 30.2. Checklist code review về upgrade

- [ ] Có baseline versions, dependency graph, JDK vendor và artifact digest?
- [ ] Release notes/migration/security advisories đã được đọc?
- [ ] Spring Boot BOM/overrides được kiểm và khóa đúng runtime classpath?
- [ ] Không có duplicate/conflicting transitive versions?
- [ ] Có focused tests cho TLS, proxy, HTTP/2, timeout, retry, body handling?
- [ ] Có load test pool concurrency/cancellation và no resource leak?
- [ ] Có tracing/metrics compatibility tests, không duplicate spans?
- [ ] Có effective config snapshot cho canary và previous release?
- [ ] Có rollback artifact/config/schema compatibility?
- [ ] Có go/no-go metrics và stop criteria theo SLO?

### 30.3. Checklist review cấu hình hiệu lực

- [ ] Đã phân biệt YAML desired với bound properties?
- [ ] `@ConfigurationProperties` đã được enable và validate?
- [ ] Đã áp values vào **đúng transport builder**?
- [ ] Đã xác định RestClient request factory/WebClient connector thực?
- [ ] Đã kiểm actual connect/response/pending/overall timeouts theo pha?
- [ ] Đã kiểm TLS/truststore/hostname/proxy bằng positive và negative tests?
- [ ] Đã kiểm HTTP version thực được negotiate?
- [ ] Đã đo pool leased/pending/max, retry attempts và connection churn?
- [ ] Đã xác nhận origin của config override mà không log secrets?
- [ ] Actuator endpoints có RBAC và sanitization đúng?
- [ ] Canary đang chạy đúng artifact/config revision đã test?

## 31. Bài thực hành: rolling upgrade không làm rơi outbound requests

**Đề bài:** Một Orders API gọi Inventory qua `RestClient` backed by Apache HttpClient 5 và một workflow khác gọi Fraud API bằng `WebClient`/Reactor Netty. Chuẩn bị một đợt nâng cấp HTTP libraries, chứng minh cấu hình runtime đúng, thực hiện rolling update có request đang xử lý, và chứng minh cả clients dừng/khởi động lại an toàn.

### 31.1. Input fixture

~~~yaml
# Application-specific configuration, không phải Spring Boot built-in:
outbound:
  inventory:
    base-url: https://inventory.example
    connect-timeout: 700ms
    response-timeout: 3s
    max-connections: 10
    pending-acquire-timeout: 500ms
  fraud:
    base-url: https://fraud.example
    connect-timeout: 900ms
    response-timeout: 4s
    max-connections: 8
    pending-acquire-timeout: 700ms
~~~

~~~yaml
# Spring Boot server lifecycle (verify version/default):
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
~~~

~~~yaml
# Kubernetes fixture:
terminationGracePeriodSeconds: 45
~~~

Các values là **bài tập**, không phải production recommendation. Sinh certificate/TLS proxy fixtures được kiểm soát; không trỏ `inventory.example` vào production. Không tắt TLS verification để test dễ pass.

### 31.2. Chặng A — Baseline

1. Đọc resolved runtime dependency graph (không chỉ build declarations).
2. Ghi version JDK, Spring Boot/Framework, Apache HttpClient/Core, Reactor Netty/Netty và Micrometer/OpenTelemetry.
3. Ghi artifact digest và config revision; kiểm profile đang active.
4. Ghi sanitized client descriptors từ factories.
5. Chạy 50 requests baseline: success, 503 retry, slow response, TLS handshake, proxy.
6. Ghi p95/p99 latency, leased/pending, acquire errors, connection reuse và transport errors.

**Bằng chứng:** baseline artifact/config identity và metrics traceable.

### 31.3. Chặng B — Verify effective configuration

1. Override `outbound.inventory.response-timeout` từ 3s thành 1s bằng một deploy config source được phép.
2. Xác nhận `Environment`/`@ConfigurationProperties` nhận 1s.
3. Xác nhận client factory apply 1s vào đúng engine.
4. Fake Inventory chậm response headers hơn 1s; assertion theo timeout phase đúng.
5. Verify proxy route, TLS trusted/untrusted cert và negotiated HTTP version.
6. Kiểm `/actuator/env`/`configprops` chỉ qua management plane và vẫn sanitized.
7. Gỡ override, xác minh original behavior phục hồi.

**Bằng chứng:** bốn lớp desired → bound → constructed → observed nhất quán. Một bean bind đúng nhưng network timeout vẫn theo default thì bài tập chưa đạt.

### 31.4. Chặng C — Drain under load

1. Dựng fake Inventory gửi body chậm; khởi động 5 HTTP operations.
2. Đợi tất cả operations được admit.
3. Mark instance `DRAINING`/signal TERM theo test level.
4. Gửi thêm 2 logical operations; assert bị reject/reroute theo admission policy.
5. Release fake Inventory responses; assert 5 requests đầu có cơ hội complete trước grace.
6. Đo in-flight count về 0.
7. Verify Apache leased/pending → 0 và Reactor provider dispose đúng ownership.
8. Verify telemetry flush có deadline; process exits clean.

**Bằng chứng:** request-level status, shutdown timeline, pool metrics và no new calls after drain.

### 31.5. Chặng D — Forced expiration

1. Giữ một response body stream mở vượt grace budget.
2. Kích hoạt drain, chờ timeout.
3. Assert cancellation/cleanup phát sự kiện, đóng stream/connection.
4. Nếu request là POST ghi dữ liệu, xác định outcome bằng idempotency/status endpoint sau restart.
5. Assert không retry mù tạo duplicate side effect.
6. Ghi forced termination nếu orchestrator thực sự kill Pod.

**Bằng chứng:** failure **có kiểm soát** và recovery path, không nhất thiết mọi request phải thành công.

### 31.6. Chặng E — Upgrade và canary

1. Nâng versions theo BOM/compatibility plan đã chọn.
2. Chạy full regression matrix phần 29.
3. Deploy canary với đúng artifact digest đã test.
4. So actual config descriptor/timed faults với previous release.
5. So p95/p99, error rate, TLS resets, pool pending, retry attempts, shutdown duration.
6. Nếu vượt gate, rollback có xét config/schema compatibility.
7. Ghi quyết định cuối cùng cùng evidence và unresolved risks.

### 31.7. Mẫu báo cáo nghiệm thu

| Hạng mục | Expected | Observed | Kết quả |
| --- | --- | --- | --- |
| JDK/Apache/Reactor/Spring runtime versions | Khớp approved versions | *(điền)* | PASS/FAIL |
| Artifact digest/config revision | Khớp CI artifact | *(điền)* | PASS/FAIL |
| `Environment`/configprops binding | Giá trị đúng | *(điền)* | PASS/FAIL |
| Actual request factory/connector | Đúng engine | *(điền)* | PASS/FAIL |
| Network-observed connect timeout | Phase đúng | *(điền)* | PASS/FAIL |
| Network-observed response timeout | Phase đúng | *(điền)* | PASS/FAIL |
| Pool max/acquire wait | Đúng giới hạn | *(điền)* | PASS/FAIL |
| TLS trusted/untrusted tests | Pass/fail đúng | *(điền)* | PASS/FAIL |
| Proxy/CONNECT/no-proxy routes | Đúng policy | *(điền)* | PASS/FAIL |
| Negotiated HTTP version | Đã quan sát | *(điền)* | PASS/FAIL |
| Ready → Draining | Không nhận work mới | *(điền)* | PASS/FAIL |
| In-flight operations | Complete/cancel trong deadline | *(điền)* | PASS/FAIL |
| Apache pool/Netty provider cleanup | No resources stuck | *(điền)* | PASS/FAIL |
| JDK streaming body shutdown | Không block vô hạn | *(điền)* | PASS/FAIL |
| Ambiguous POST outcome | Reconciled, no duplicate | *(điền)* | PASS/FAIL |
| Process SIGTERM/Pod lifecycle | Graceful exit trước deadline | *(điền)* | PASS/FAIL |
| Canary metrics | Không vượt SLO gates | *(điền)* | PASS/FAIL |
| Rollback readiness | Artifact/config compatible | *(điền)* | PASS/FAIL |

### 31.8. Tiêu chí đạt

**Đạt** nếu chứng minh bằng test/evidence: runtime config không chỉ nằm trong file, HTTP client dùng đúng transport/timeouts/TLS/proxy, graceful drain không đóng pool trước khi work còn sống, requests mới không đi vào instance đang draining, các operations quá deadline được cleanup đúng ownership, process exit trong grace budget, và release mới không làm xấu error/latency/pool metrics vượt ngưỡng.

**Không đạt** nếu chỉ thay `server.shutdown=graceful` rồi chụp log “JVM exited 0”; hoặc nếu Actuator hiển thị `response-timeout: 3s` nhưng không có bất kỳ network test nào chứng minh actual connector đang dùng timeout đó.

## 32. Câu hỏi tự kiểm tra

1. Graceful shutdown ở inbound server khác shutdown outbound HTTP client ở điểm nào?
2. Vì sao một Pod đã nhận SIGTERM vẫn có thể còn một số in-flight outbound HTTP calls?
3. Nêu các states STARTING, READY, DRAINING, CLOSING_RESOURCES và TERMINATED.
4. Vì sao việc stop admission phải diễn ra trước khi dispose connection pool?
5. Một readiness probe false có đồng nghĩa load balancer ngừng gửi mọi keep-alive requests ngay không?
6. Liveness probe có nên fail chỉ vì instance đang draining bình thường không?
7. `terminationGracePeriodSeconds` của Kubernetes dùng để làm gì?
8. `preStop` có được tính vào tổng grace period không?
9. Vì sao shell entrypoint không forward SIGTERM có thể phá graceful shutdown?
10. Spring Boot `server.shutdown` có những giá trị chính nào và default có cố định xuyên versions không?
11. `spring.lifecycle.timeout-per-shutdown-phase` là timeout tổng hay per-phase?
12. Embedded Tomcat, Jetty và Reactor Netty có nhất thiết cùng response status khi từ chối request mới không?
13. Graceful shutdown có bảo đảm không có giao dịch ghi bị ambiguous outcome không?
14. Vì sao một POST payment bị timeout trong lúc shutdown vẫn có thể đã commit?
15. Khi nào cần idempotency key, reconciliation và transactional outbox?
16. Vì sao client mới cho mỗi request có thể làm tăng TLS handshakes và connection churn?
17. Thế nào là “một owner lifecycle” cho `CloseableHttpClient` hoặc `ConnectionProvider`?
18. Vì sao một WebClient gateway không được dispose shared global `HttpResources` của tất cả gateways?
19. JDK 21 bổ sung những lifecycle APIs nào cho `java.net.http.HttpClient`?
20. `HttpClient.shutdown()` khác `HttpClient.close()` như thế nào?
21. `HttpClient.shutdownNow()` có bảo đảm tất cả network tasks kết thúc tức thì không?
22. `awaitTermination(Duration)` trả `false` có ý nghĩa gì?
23. Vì sao `HttpClient.close()` có thể bị treo nếu `BodyHandlers.ofInputStream()` chưa close/consume?
24. JDK 17 có hỗ trợ `HttpClient.shutdown()`/`close()` như JDK 21 không?
25. Apache Classic `CloseableHttpResponse` cần được đóng trước hay sau manager disposal?
26. `PoolingHttpClientConnectionManager.getTotalStats()` cho biết những trạng thái gì?
27. Vì sao cần cả pool stats theo route và total pool?
28. Apache Classic và Async có giống nhau hoàn toàn về shutdown API không?
29. Vì sao không thể suy `RestClient` dùng JDK hay Apache chỉ từ tên interface?
30. Một `RestClient.Builder` do Spring Boot auto-configured mang thêm những customizations nào có thể bị mất nếu tự thay bằng builder mới?
31. `ClientHttpRequestFactory` thuộc lifecycle owner nào trong ứng dụng?
32. Vì sao `RestClient.exchange()` không được trả một InputStream sống ra ngoài callback?
33. `ConnectionProvider.disposeTimeout` của Reactor Netty có phải deadline của toàn bộ business operation không?
34. Sự khác nhau giữa `ConnectionProvider.disposeLater()` và đóng toàn bộ `HttpResources`?
35. Vì sao không nên gọi Reactor `block()` từ Netty event-loop thread?
36. Trong DRAINING, retry policy cần tôn trọng hai loại remaining deadline nào?
37. Vì sao một retry scheduler vẫn hoạt động sau drain có thể làm client lỗi “disposed”?
38. `service.name`, release ID và config revision giúp điều tra shutdown như thế nào?
39. Làm sao xác định process bị forced SIGKILL nếu process không kịp ghi log?
40. Vì sao nâng cấp thư viện HTTP có thể làm thay đổi TLS, ALPN hoặc HTTP/2 mà không sửa business code?
41. Spring Boot BOM quản lý những gì và khi nào việc override versions cần review đặc biệt?
42. Runtime dependency graph khác khai báo `implementation` trong build file thế nào?
43. Lệnh Maven hoặc Gradle nào có thể giúp tìm actual `reactor-netty-http` version?
44. Vì sao `NoSuchMethodError` chỉ xuất hiện runtime dù code compile thành công?
45. SBOM giúp phát hiện và xử lý rủi ro security dependencies ra sao?
46. Vì sao không chọn một bản vá thư viện chỉ dựa vào CVSS score?
47. Bốn lớp của effective configuration trong bài là những lớp nào?
48. Vì sao YAML chứa `outbound.inventory.response-timeout=3s` có thể không ảnh hưởng client nào?
49. `@ConfigurationProperties` giúp gì và vẫn chưa chứng minh được điều gì?
50. Biến môi trường `OUTBOUND_INVENTORY_RESPONSETIMEOUT` có thể override property nào qua relaxed binding?
51. Nguồn cấu hình nào có thể override `application.yaml` theo Spring Boot property precedence?
52. `/actuator/env` và `/actuator/configprops` giúp debug gì, có giới hạn gì?
53. Vì sao không nên bật `show-values=ALWAYS` trên một Actuator endpoint public?
54. Có thể chứng minh client thực sự dùng TLS policy đúng mà không log truststore password không?
55. Vì sao một configured HTTP/2 preference không chứng minh HTTP/2 đã được negotiate?
56. JDK `HttpResponse.version()` và `sslSession()` cung cấp dữ liệu quan sát nào?
57. Những TLS negative tests nào giúp chứng minh hostname verification vẫn bật?
58. Vì sao trust-all TLS là một cách “sửa” incident nguy hiểm?
59. `HTTPS_PROXY` và `NO_PROXY` có được mọi Java HTTP library xử lý giống nhau không?
60. Test proxy cần kiểm những gì với HTTP CONNECT và Proxy-Authorization?
61. DNS thay IP backend có bảo đảm client bỏ mọi keep-alive connections cũ tức thì không?
62. Pool maxLifeTime và idle eviction liên quan gì tới failover/rolling update?
63. Pool acquire timeout, connect timeout, response header timeout và read-idle timeout xảy ra ở các pha nào?
64. Vì sao copy cùng một số timeout từ JDK sang Apache/Reactor Netty có thể thay đổi behavior?
65. Atomic admission gate cần phòng race nào giữa state check và in-flight increment?
66. Vì sao gate synchronous không thể chỉ bao thời điểm tạo reactive `Mono`?
67. Những terminal signals nào cần release reactive resource ownership?
68. Vì sao gate `drain()` trả false không đồng nghĩa requests đã được cancel?
69. Một test `context.close()` có chứng minh Kubernetes SIGTERM và EndpointSlice drain đúng không?
70. Một SIGTERM integration test cần đo các mốc thời gian và resources nào?
71. Vì sao test shutdown phải kiểm cả requests đã admit và requests đến sau draining?
72. Trong canary, các chỉ số nào cho thấy regression pool exhaustion?
73. Vì sao phải so traffic baseline và canary theo cùng loại workload?
74. Rollback application artifact có luôn rollback tương thích truststore/config/database schema không?
75. Exit code 0 có chứng minh không mất response của user không?
76. Khi timeout xảy ra ở client nhưng downstream đã commit, làm sao xác định outcome?
77. Một rollout đạt cần những bằng chứng gì về version, config, network behavior và shutdown?
78. Khi nào nên ngừng rollout ngay dù p95 latency chưa tăng (ví dụ TLS/credential/privacy)?
79. Vì sao phải giới hạn retry attempts khi Pod đang trong termination grace?
80. Một incident runbook hiệu quả cần phân biệt những loại lỗi transport nào trước khi thay timeout?

## 33. Tài liệu tham khảo chính thức

- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): lifecycle embedded servers, `server.shutdown` và `spring.lifecycle.timeout-per-shutdown-phase`; kiểm đúng bản Spring Boot đang chạy.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): nguồn property, precedence, relaxed binding, `@ConfigurationProperties`, config imports và profiles.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): `env`, `configprops`, `conditions`, management exposure và sanitization.
- [Spring Boot — Build Systems / Dependency Management](https://docs.spring.io/spring-boot/reference/using/build-systems.html): Spring Boot BOM và curated dependency versions.
- [Spring Boot — Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes): liveness/readiness và integration với Kubernetes.
- [Kubernetes — Termination of Pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/): `terminationGracePeriodSeconds`, `preStop`, stop signal, EndpointSlices và forced kill.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): container states, readiness và lifecycle.
- [JDK 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): `shutdown`, `shutdownNow`, `awaitTermination`, `close`, streaming body caveats và proxy/version getters.
- [JDK 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): actual HTTP version và SSL session.
- [JDK 21 — HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html): per-request timeout và URI/method semantics.
- [Apache HttpClient 5 — Connection Management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html): Classic/Async pool managers, per-route limits và connection reuse.
- [Apache HttpClient 5 — API Documentation](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/): `CloseableHttpClient`, `PoolingHttpClientConnectionManager`, `RequestConfig`.
- [Spring Framework — RestClient / REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient, request factories, `retrieve()` và `exchange()`.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html): connector selection, global Reactor Netty resources và `ReactorResourceFactory`.
- [Reactor Netty — HTTP Client Connection Provider](https://projectreactor.io/docs/netty/release/reference/http-client.html): `ConnectionProvider`, `disposeLater`, pool metrics, pending queue và timeout.
- [Reactor Netty — Reference Guide](https://projectreactor.io/docs/netty/release/reference/): TLS, proxy, logging, resource management và client lifecycle.
- [OpenTelemetry — HTTP Span Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): HTTP client spans, error statuses và observability fields.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): outbound security, auth, TLS và API protections.
- [CycloneDX Specification](https://cyclonedx.org/specification/overview/): SBOM formats để theo dõi dependency graph trong supply chain.
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`, `dependencyInsight` và resolved graph.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): tra transitive dependencies và effective runtime versions.

**Kết luận:** Vận hành HTTP client tin cậy đòi hỏi ba bằng chứng phối hợp: **(1) lifecycle đúng** — dừng nhận work mới, drain/cancel in-flight trong deadline và đóng response/pool/event loops theo owner; **(2) nâng cấp có kiểm soát** — quản lý versions bằng BOM/dependency graph, chạy regression matrix và canary/rollback gates; **(3) cấu hình thật được xác minh** — không chỉ nhìn YAML hay Actuator, mà kiểm bound properties, chính client được xây và network-observed TLS/proxy/HTTP version/timeouts. Graceful shutdown giúp giảm request resets nhưng không biến timeout thành rollback giao dịch; các writes có kết quả không rõ vẫn cần idempotency/reconciliation. Một release chỉ nên được coi là an toàn khi đáp ứng kiểm thử về công năng, tài nguyên, bảo mật và các ngưỡng vận hành **trên đúng artifact/config đang chạy**.
