# Kiểm tra timeout và retry của HTTP client, JDBC hoặc gRPC theo thư viện thực dùng

Một API Java gọi dịch vụ thanh toán và nhận `java.net.SocketTimeoutException: Read timed out` sau khoảng ba giây. Một kỹ sư đề nghị “tăng connect timeout lên 30 giây”; người khác đề nghị thêm retry năm lần. Cả hai giải pháp **chưa có cơ sở**: nếu TCP và TLS đã hoàn thành, đổi *connect timeout* không tác động vào thời gian chờ phản hồi. Nếu yêu cầu có tác dụng phụ (ví dụ ghi tiền) và đã thực thi thành công phía server nhưng response bị mất, retry không kiểm soát có thể **gây ghi trùng**, tăng tải và khiến sự cố nghiêm trọng hơn.

Một trường hợp khác: API báo `Connection is not available, request timed out after 30000ms` từ HikariCP. Database vẫn reachable bằng `nc`, nhưng Java thread không lấy được kết nối từ pool. Đây có thể là **pool acquisition timeout**, hoàn toàn không chứng minh TCP/5432 bị chặn. Ở gRPC, `DEADLINE_EXCEEDED` có thể xuất hiện do ngân sách request tổng đã hết trước hoặc sau khi gửi RPC, không đồng nghĩa DNS hay SYN timeout.

Bài nằm trong chương **Ứng dụng Java** thuộc module **NETWORK_TROUBLESHOOTING**. Hướng tiếp cận: **chốt triệu chứng và thư viện/version thật → tách các chặng DNS, IP/routing, TCP, TLS, HTTP/gRPC/JDBC → đo đúng timeout/retry và hàng đợi → đối chiếu packet capture/log/metrics → tìm nguyên nhân thay vì đổi cấu hình theo phỏng đoán**.

> **Phạm vi minh họa:** Mọi host `api.lab.test`, `db.lab.test`, địa chỉ `192.0.2.10`/`198.51.100.20`, service name và thông số cấu hình trong bài đều là dữ liệu giả lập. Ví dụ code phải được kiểm tương thích với **JDK, driver và version thư viện thực**, không sao chép trực tiếp thành policy production. Lệnh probe, debug JVM, packet capture, chỉnh timeout/retry hoặc chạy truy vấn DB có thể tạo tải và tiết lộ thông tin; chỉ dùng trên hệ thống được cấp phép, có kiểm soát mật khẩu/tokens, retention và owner.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Vẽ request Java qua **pool/queue → DNS → connect TCP → proxy/TLS → write → server processing → read/stream response** và xác định timeout thuộc chặng nào.
2. Phân biệt **connection acquisition timeout, connect timeout, socket/read timeout, write timeout, response timeout, request/call timeout, RPC deadline, SQL query timeout và transaction timeout**.
3. Nhận diện thư viện thật: `java.net.http.HttpClient`, Apache HttpClient 4/5, OkHttp, Spring `RestTemplate`/`WebClient`/Reactor Netty, JDBC driver/pool và gRPC Java; tránh xem một property là cấu hình chung cho tất cả.
4. Kiểm cấu hình timeout/retry **theo version, đơn vị, scope, mặc định và nguồn override**, không nhầm giây với mili giây hoặc timeout lease với TCP connect.
5. Giải thích vì sao tăng retry có thể tạo **retry storm, double-write, pool exhaustion, queue amplification, đè deadline và cascading failure**.
6. Thiết kế **end-to-end deadline budget** cho một lời gọi có nhiều downstream, backoff và jitter, chỉ retry request có tính an toàn/idempotency được chứng minh.
7. Dùng stack trace, exception cause chain, request ID, metrics, thread/JFR diagnostics, connection pool telemetry và PCAP để phân biệt **lỗi mạng, server chậm, client pool cạn hoặc policy TLS**.
8. Chẩn đoán đặc thù **JDBC/HikariCP/PostgreSQL/MySQL** và **gRPC DEADLINE_EXCEEDED/UNAVAILABLE/waitForReady/retry policy**.
9. Viết báo cáo có quan sát, bằng chứng, giới hạn, thay đổi có kiểm soát và hậu kiểm cả nghiệp vụ lẫn tải hệ thống.

## 2. Một request Java thực sự đi qua những chặng nào?

### 2.1. Pipeline logic

```text
Inbound HTTP request into Java service
         |
         v
Application call + concurrency controls
         |
         v
Get an existing pool connection OR wait for pool lease
         |
         +-- if new connection: DNS lookup -> choose IPv4/IPv6 address
         |                    -> routing -> TCP SYN/SYN-ACK/ACK
         |                    -> proxy CONNECT? -> TLS/mTLS handshake?
         |
         v
Write HTTP request / SQL query / gRPC frames
         |
         v
Load balancer / reverse proxy / network / DB or RPC server
         |
         v
Wait for first response byte / headers / stream frames
         |
         v
Read response body, complete RPC or consume JDBC result
         |
         v
Return connection to pool / release resources
```

Đây là *mô hình* chứ không phải một tiến trình tuần tự cố định. HTTP/2/gRPC có thể **multiplex nhiều streams trên cùng một TCP connection**, HTTP/1.1 có connection keep-alive, DNS có cache, connection pool có thể reuse socket, TLS có session resumption, proxy có thể mở thêm kết nối đến backend. Vì vậy:

- Request **đã dùng socket có sẵn** có thể không phát sinh DNS/TCP/TLS handshake mới.
- Một request bị pool queue 2 giây và network 100 ms sẽ xuất hiện “chậm 2,1 giây” dù ping/trace/tcpdump không cho thấy vấn đề.
- Một stream gRPC có thể sống lâu với nhiều response messages; timeout toàn RPC khác idle timeout hay keepalive.
- JDBC pool chờ lease có thể hết hạn trước khi driver được gọi, không có bất kỳ SYN mới nào gửi đến database.

### 2.2. Sơ đồ phân chia bằng chứng

| Chặng | Triệu chứng quan sát | Tín hiệu phân biệt |
|---|---|---|
| Thread/executor queue | Request chưa bắt đầu network call, thread waiting | Executor queue length, stack trace, trace spans |
| Connection pool acquisition | Không lấy được pool connection | Pool active/idle/pending, borrow timer |
| DNS | `UnknownHostException` hoặc resolve chậm | Resolver query/caches, A/AAAA, thời gian lookup |
| TCP connect | `ConnectException`, connect timed out/refused | SYN, SYN-ACK/RST, route/firewall/LB |
| Proxy tunnel | CONNECT response/timeout hoặc proxy auth | Proxy logs, CONNECT status, remote address |
| TLS/mTLS | `SSLHandshakeException`, verify failure | SNI/SAN/trust, handshake logs, cert validity |
| Request write | Block do socket backpressure, write timeout | Send buffer, write timer, TCP zero window |
| Wait for response | Read/response timeout | Server arrival/processing, TTFB, upstream delay |
| Response body streaming | Partial response rồi stall | Body read timestamps, chunk/frame intervals |
| Application/business | HTTP 4xx/5xx, SQL error, gRPC non-OK | Status, SQLSTATE, trace/request ID |
| Overall call | Deadline hết, cancellation | End-to-end span, inherited deadline, attempts |

**Không thể suy ra chặng từ một nhãn “timeout” trên dashboard**. Cần ít nhất error class/cause, library/version, phép đo từng giai đoạn và điểm kết thúc.

## 3. Từ điển timeout: cùng chữ nhưng khác đồng hồ

| Timeout | Đồng hồ bắt đầu gần đâu? | Thường bao phủ | Thường không bao phủ |
|---|---|---|---|
| **Pool acquire / lease** | Khi yêu cầu lấy connection từ pool | Thời gian chờ connection rảnh hoặc được tạo theo pool | Toàn bộ thời gian query/response sau khi mượn |
| **DNS resolution** | Khi resolver bắt đầu tìm tên | Query/cache/name lookup theo stack | Không nhất thiết bị chặn bởi connect timeout |
| **TCP connect** | Khi tạo TCP socket tới endpoint | Thời gian lập kết nối TCP mới | Reused connection, pool wait, HTTP server processing |
| **TLS handshake** | Khi bắt đầu thương lượng TLS | SSL/TLS handshake với peer | HTTP response body; tùy stack có timer riêng |
| **Socket/read timeout** | Khi chờ dữ liệu trên socket | Một thao tác đọc hoặc thời gian không nhận dữ liệu | Không phải luôn tổng thời gian của response |
| **Write timeout** | Khi cần gửi bytes | Một đợt ghi hoặc quá trình ghi | Thời gian server xử lý sau khi nhận |
| **Response timeout** | Khi đợi response theo ngữ nghĩa thư viện | First byte/headers hoặc khoảng chờ read | Không nhất thiết pool acquire hay toàn body |
| **Request/call timeout** | Khi gọi một API request/call | Nhiều chặng tính theo tổng wall clock | Giới hạn cụ thể phụ thuộc implementation |
| **gRPC deadline** | Thời điểm tuyệt đối/lượng thời gian còn của RPC | Ngân sách để RPC hoàn tất, có thể truyền xuống child RPC | Không tự đảm bảo backend ngừng xử lý khi bị cancel |
| **JDBC query timeout** | Khi statement được thực thi | Thời gian thực thi truy vấn theo driver | Chưa chắc cắt cứng mọi network/transaction phase |
| **Transaction timeout** | Khi transaction boundary bắt đầu | Ngân sách transaction ở layer framework/DB | Không đồng nghĩa timeout từng socket/borrow |

Các định nghĩa ở đây mang tính khái niệm. **Semantics cụ thể phải đọc theo thư viện, driver và phiên bản thực tế**. Một số read timeout đo khoảng trống giữa các lần đọc, nên response cứ gửi 1 byte trước khi timeout có thể kéo dài **vô hạn về tổng wall clock** nếu không có total call deadline. Một số request timeout chỉ kết thúc khi response body được tiêu thụ, số khác có điều kiện khác; đo thực nghiệm có kiểm soát để xác nhận.

### 3.1. Ví dụ ngân sách gây nhầm

```text
Overall user-facing budget:       2500 ms
Pool acquisition:                  800 ms
DNS:                               120 ms
TCP connect:                       350 ms
TLS handshake:                     300 ms
Server processing:                 900 ms
Response receive:                  200 ms

Nominal sequential sum:           2670 ms > 2500 ms
```

Các stage có thể cache/overlap/chỉ xảy ra ở connection mới; bảng chỉ minh họa rằng đặt **mỗi stage timeout 2 giây** không bảo đảm cả request chỉ chạy 2 giây. Nếu có ba attempts nối tiếp với 1,5 giây timeout/attempt và backoff, tổng có thể vượt SLO 2,5 giây. **Tổng deadline phải thắng các timeout thành phần**, và mỗi attempt cần biết lượng thời gian còn lại.

### 3.2. Timeout bằng 0 không có một nghĩa thống nhất

Trong nhiều Java networking APIs, `0` có thể nghĩa **không giới hạn** thay vì “fail ngay”; trong pool khác, 0 có thể bị từ chối hoặc mang nghĩa đặc biệt. Không đặt `0` vì tưởng “không đợi”. Cũng không trộn đơn vị: một driver dùng **seconds**, HikariCP dùng **milliseconds**, Reactor Netty/OkHttp code có thể dùng `Duration` hay `TimeUnit`, gRPC dùng `TimeUnit` hoặc deadline. Giá trị YAML/Env config không có đơn vị dễ gây sự cố lớn.

## 4. Retry là một cơ chế riêng, không phải cách tăng timeout

### 4.1. Một lần gọi có thể sinh nhiều network attempts

```text
Business operation "create payment"
     |
Attempt #1: call to payment API
     |-- request reaches server and commits payment
     |-- response packet lost -> client sees timeout
     |
Retry #2: call again
     |-- without idempotency key, server may commit again
     |
User sees error or duplicate charge
```

Không suy “client timeout nên server chắc chắn không xử lý”. TCP timeout, read timeout và gRPC `DEADLINE_EXCEEDED` có thể xảy ra **sau khi server đã nhận/thực thi**. Với thao tác ghi, áp dụng **idempotency key hoặc nghiệp vụ bảo đảm retry-safe**; nếu không thể chứng minh, không tự động retry chỉ dựa vào exception class.

### 4.2. Retry policy phải có đủ bảy thành phần

1. **Retryable condition:** lỗi/HTTP status/gRPC code/SQLSTATE cụ thể nào được phép retry?
2. **Operation safety:** GET thật sự read-only? POST có idempotency key? Transaction đã rollback chưa?
3. **Max attempts:** tính cả attempt đầu, không nhầm `maxRetries=3` với 3 attempts tổng.
4. **Backoff:** delay tăng có giới hạn, tránh tight-loop.
5. **Jitter:** ngẫu nhiên hóa delay để không đồng loạt retry.
6. **Global deadline:** đủ thời gian cho backoff + attempt tiếp theo không?
7. **Cancellation and observability:** client ngắt, executor đang dừng, traces theo attempt, retry count/latency.

### 4.3. Retry amplification

Giả sử service A gọi B, B gọi C, và **mỗi tầng retry ba attempts** cho một yêu cầu gốc. Trong tình huống mọi request thất bại, C có thể nhận tới `3 × 3 = 9` attempts cho một request ở A; nhiều tầng nữa tăng theo cấp số nhân. Khi C đang quá tải, retries góp phần đẩy queue/pool vào timeout dây chuyền. Chọn **một tầng chịu trách nhiệm retry**, có limits, jitter và overload signals; không bật retry vô hạn ở HTTP client + service mesh + LB + application cùng lúc.

### 4.4. Backoff không được vượt deadline

```text
Total deadline: 2200ms
Attempt #1: 0..800ms -> transient UNAVAILABLE
Backoff: 150ms + jitter
Attempt #2: 950..1800ms -> succeeds OR fails
Remaining budget: ~400ms
Attempt #3: would need 900ms + backoff -> SKIP
```

Đây là mô phỏng; retries nên được quản lý bằng **remaining budget** theo monotonic clock thay vì đặt timeout 800 ms bất kể call đã chạy bao lâu. Chú ý HTTP connect retry nội bộ/thư viện, load balancer retries và service mesh retries có thể **ẩn dưới một lần gọi application**.

## 5. Từ triệu chứng tới bằng chứng: trước hết xác nhận thư viện thực sự dùng

Một dự án Spring Boot có thể dùng `RestTemplate` nhưng request factory là **Apache HttpClient**, hoặc `WebClient` dùng Reactor Netty thay vì JDK HttpClient; JDBC datasource có thể là HikariCP, driver có thể là PostgreSQL hoặc MySQL. Kết luận dựa trên tên framework (**“Spring mặc định timeout 5 giây”**) thường sai.

### 5.1. Mẫu dữ liệu cần ghi

| Thuộc tính | Ví dụ giả lập | Vì sao cần |
|---|---|---|
| JDK/runtime | Java 21 LTS, vendor/patch | JVM resolver, TLS, HttpClient behavior |
| HTTP stack | `java.net.http.HttpClient` / Apache HC5 / OkHttp | Tên timeout khác nhau |
| Spring adapter | `RestTemplate` + `HttpComponentsClientHttpRequestFactory` | Underlying client mới quyết định semantics |
| JDBC | `HikariCP` + `org.postgresql.Driver` | Pool lease vs JDBC connect/socket/query |
| gRPC | `grpc-java` + Netty transport + service config | Deadline, channel, retry rules |
| Proxy/mesh | Envoy ingress/egress, corporate proxy, CONNECT | Thêm một hop/TLS negotiation |
| Source & destination | Pod/VM/namespace, resolved IP, source port | Đối chiếu 5-tuple và endpoint |
| Error | Fully qualified exception + nested cause + stack | Phân loại chặng lỗi |
| Latency & attempts | Total elapsed, time per attempt, backoff | Biết timeout nào vừa hết |
| Config effective | Property names, values, units và nguồn override | Không nhầm defaults/code/env |
| Outcome server | Request ID, DB backend PID, gRPC peer log | Chứng minh request có đến và xử lý? |

### 5.2. Checklist xác minh phiên bản và overrides

- Đọc dependency graph và runtime class **trên artifact đang chạy**; classpath có thể chứa hơn một HTTP/JDBC implementation.
- Ghi bản Spring Boot, Spring Framework, client/driver, grpc-java, JDBC pool và JDK. Một tên property có thể đổi hoặc bị deprecated ở phiên bản mới.
- Đối chiếu config code builder, Bean wiring, YAML/environment variables, system properties, framework auto-configuration và per-request overrides.
- Phân biệt giá trị **được khai báo trong repository** với giá trị **đang áp dụng ở process/POD**; hot reload, profiles, feature flags và env khác nhau giữa replicas.
- Nếu có proxy, sidecar, JDBC middlebox, load balancer hay gRPC channel load balancing, ghi thêm retry/timeout ở những tầng đó.
- Không in `System.getProperties()` hay toàn bộ environment vào ticket: có thể chứa secrets, tokens, proxy credentials và password.

## 6. JDK `java.net.http.HttpClient`: connect và request timeout khác nhau

### 6.1. Ví dụ Java 11+

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class JdkHttpTimeoutDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("https://api.example.test/health"))
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

        HttpResponse<String> response =
                client.send(request, HttpResponse.BodyHandlers.ofString());
        System.out.println(response.statusCode());
    }
}
```

Địa chỉ `api.example.test` chỉ dùng trong lab được cấp phép; ví dụ minh họa API, không phải endpoint live.

- `HttpClient.Builder.connectTimeout(...)`: ràng buộc thời gian tạo **TCP connection mới** trong logic implementation. Nếu client reuse connection, bước connect mới không diễn ra; không coi setting này là giới hạn response.
- `HttpRequest.Builder.timeout(...)`: timeout ở **cấp request**; khi vượt giới hạn có thể ném `java.net.http.HttpTimeoutException`. Chi tiết thời điểm xác định response hoàn tất, streaming body, HTTP/2 và retry nội bộ tùy JDK/BodyHandler, cần kiểm bằng thử nghiệm.
- `HttpConnectTimeoutException` là dạng timeout liên quan connect; khác `HttpTimeoutException` request nói chung.
- `send(...)` đồng bộ có thể bị `InterruptedException`; đừng nuốt interrupt hoặc retry vô hạn. `sendAsync(...)` thường hoàn thành `CompletableFuture` exceptionally; cần **unwrap `CompletionException`/`ExecutionException`** mới tìm đúng root cause.
- Client có thể tự xử lý proxy, redirect, authentication và connection reuse theo config; không khẳng định mọi request chỉ có đúng một TCP connection.

### 6.2. Phân loại lỗi từ JDK HTTP

| Exception / dấu hiệu | Phân tích ưu tiên |
|---|---|
| `UnknownHostException` trong cause | Resolver/cache, DNS A/AAAA, tên đích |
| `ConnectException: Connection refused` | TCP RST, listener, wrong IP/port, firewall active REJECT |
| `HttpConnectTimeoutException` | Connection establishment, route/SYN/return path |
| `HttpTimeoutException` không chuyên biệt connect | Ngân sách request, server/response, proxy, pool, TLS và body path |
| `SSLHandshakeException` | TLS SNI, certificate SAN/trust, ALPN, proxy |
| HTTP `429/503/504` có response | Đã có HTTP responder; tìm component trả status, Retry-After nếu có |
| `InterruptedException`/`CancellationException` | Caller cancellation, shutdown và propagation |

**Điểm quan trọng:** nếu JDK HttpClient kết nối đã tái sử dụng, tăng `connectTimeout` không thể sửa server treo ở thời điểm gửi request. Cần spans ở tầng client, socket/HTTP metrics và server logs.

### 6.3. Đo lỗi đồng bộ và async

Một cuộc gọi đồng bộ nên log **elapsed duration theo monotonic clock**, URI host/path đã redacted, HTTP method, attempt count, exception class/causes, remote endpoint khi xác định được. Với async, tính elapsed **từ lúc request được đưa vào pipeline và subscriber/async execution bắt đầu** theo thiết kế; không đo chỉ trong callback `whenComplete` rồi mất thời gian chờ trước đó. Không ghi body, Authorization headers hoặc URL query chứa tokens.

## 7. Apache HttpClient: phải phân biệt 4.x và 5.x

### 7.1. Tên “connection timeout” có thể đang chỉ pool lease

Apache HttpClient (cả họ 4.x và 5.x) thường có ít nhất ba mốc:

- **Connection request timeout / lease timeout:** đợi **connection từ connection manager/pool**. Khi pool cạn, timeout này có thể xảy ra mà không tạo TCP SYN mới.
- **Connect timeout:** thời gian lập connection mới tới remote peer; phiên bản 5.x có thay đổi API về vị trí đặt tham số (ví dụ `ConnectionConfig` trên connection manager trong các bản mới).
- **Socket/read/response timeout:** giới hạn chờ response theo loại request/connection. HttpClient 4.x thường có `socketTimeout`; 5.x có `responseTimeout` và socket config tùy layer. Không tự đồng nhất một setting của 4.x với của 5.x.

### 7.2. Apache HttpClient 4.x: mapping khái niệm

```java
// Apache HttpClient 4.x - minh họa API; xác nhận dependency/version.
// org.apache.http.client.config.RequestConfig
RequestConfig cfg = RequestConfig.custom()
        .setConnectionRequestTimeout(1000) // milliseconds, pool lease
        .setConnectTimeout(1500)           // milliseconds, new TCP connect
        .setSocketTimeout(3000)            // milliseconds, socket read
        .build();
```

Cấu hình này **không định nghĩa một wall-clock deadline = 3 giây cho cả call**. Thời gian chờ pool + DNS/connect + server/read + retries có thể cộng dồn và một số giai đoạn không bị chi phối bởi timer được nghĩ tới.

### 7.3. Apache HttpClient 5.x: ví dụ theo API phổ biến

```java
// Apache HttpClient 5.x classic - kiểu API của các bản 5.2+.
// Kiểm chính xác package/version và deprecations thực tế.
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connCfg = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(1))
        .build();

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setDefaultConnectionConfig(connCfg)
                .build();

RequestConfig reqCfg = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(1))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .build();

CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(reqCfg)
        .build();
```

Đây là **đoạn cấu hình minh họa**, cần import đúng artifact `httpclient5`, thư viện thực tế và close `client`/manager khi shutdown. Một số methods/overrides thay đổi hoặc deprecated giữa minor versions; kiểm tài liệu API của **bản đang chạy**. `responseTimeout` trong 5.x không mặc nhiên bao gồm mọi thời gian **pool lease, DNS, toàn bộ streaming body hoặc retries**. Cần dùng/request-level deadline ở tầng ứng dụng nếu SLO yêu cầu tổng thời gian.

### 7.4. Pool exhaustion không biểu hiện bằng packet loss

```text
Pool max connections per route: 20
Concurrent HTTP callers: 100
20 active connections wait on slow backend
80 waiting for connection lease
Pool lease timeout: 1000 ms

Symptoms:
  exceptions "Timeout waiting for connection from pool"
  no TCP SYN for the 80 waiting calls
  backend connections may be healthy but slow
```

Đo `leased/available/pending/max` của pool, leaks (response bodies không được đóng), response time và concurrency. Không tăng connect timeout hoặc mở security group khi caller còn chưa lấy được connection. Với Apache HC, response/entity consumption và connection release thay đổi theo API/classic/async mode; bảo đảm close theo contract thực.

## 8. OkHttp: connect/read/write/call timeout và retry nội bộ

### 8.1. Ví dụ cấu hình rõ ràng

```java
// OkHttp 4.x-style Builder API; kiểm version trước khi dùng.
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import java.time.Duration;

OkHttpClient client = new OkHttpClient.Builder()
        .connectTimeout(Duration.ofSeconds(1))
        .readTimeout(Duration.ofSeconds(2))
        .writeTimeout(Duration.ofSeconds(2))
        .callTimeout(Duration.ofSeconds(4))
        .retryOnConnectionFailure(false) // Ví dụ cố ý tắt khi đang kiểm attempt
        .build();

Request req = new Request.Builder()
        .url("https://api.example.test/health")
        .get()
        .build();

try (Response response = client.newCall(req).execute()) {
    System.out.println(response.code());
}
```

Trong OkHttp, **`callTimeout`** giới hạn toàn bộ call, bao gồm các giai đoạn như DNS, connect, ghi request, xử lý và đọc response trong phạm vi OkHttp định nghĩa; redirects/retries của **cùng call** phải nằm trong ngân sách ấy. Ngược lại, `readTimeout` có thể đo thời gian chờ **một thao tác đọc dữ liệu**, không phải tổng download time nếu server tiếp tục gửi từng phần.

`retryOnConnectionFailure` là chính sách phục hồi một số lỗi kết nối của OkHttp; trạng thái mặc định và retry behavior cụ thể cần xác minh theo version/config. Tắt trong ví dụ **không phải khuyến cáo cấu hình production**: dùng để cô lập attempt trong test có phép. Một application-level retry bên ngoài OkHttp sẽ tạo thêm calls và cần ngân sách riêng.

### 8.2. Connection pooling làm khó phân biệt lỗi

OkHttp `ConnectionPool` và HTTP/2 reuse có thể khiến 50 request chỉ dùng một TCP/TLS connection. Lúc server idle-close connection hoặc LB thay backend, thư viện có thể xử lý retry/route fallback theo policy; phải đo `DnsStart/End`, `ConnectStart/End`, `SecureConnectStart/End`, `RequestHeadersStart/End`, `ResponseHeadersStart/End` và call finish/fail qua **`EventListener`** nếu được cho phép. EventListener còn giúp nhận diện reused connection khi không có events connect cho một request.

Không bật debug body-level logging interceptor trên production để điều tra mạng; nó có thể lưu token, PII hoặc payload. Thay bằng metadata đã redacted và event timelines.

## 9. Spring `RestTemplate`: tên framework che underlying request factory

### 9.1. Hai RestTemplate có thể có timeout hoàn toàn khác

`RestTemplate` gọi qua `ClientHttpRequestFactory`. Factory có thể là `SimpleClientHttpRequestFactory` (JDK-based), `HttpComponentsClientHttpRequestFactory` (Apache HttpClient) hoặc một adapter khác tùy application wiring/version. Spring Boot profile/auto-configuration có thể tạo bean với factory riêng, và per-bean settings khác nhau.

Ví dụ đơn giản với factory JDK:

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

SimpleClientHttpRequestFactory factory =
        new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(1000); // milliseconds
factory.setReadTimeout(3000);    // milliseconds

RestTemplate template = new RestTemplate(factory);
```

Hai setting chỉ thuộc **factory cụ thể**. Nếu ứng dụng thực dùng Apache HttpClient pool, một cấu hình `SimpleClientHttpRequestFactory` ở bean **không được inject** hoàn toàn không giải thích timeout. Spring Framework 6.x có thay đổi adapter và API theo minor version; xác minh factory class thực tại runtime, không chỉ đọc ví dụ blog.

### 9.2. Exception bị Spring wrap

`RestClientException` / `ResourceAccessException` có thể bao một `SocketTimeoutException`, `ConnectException` hoặc `SSLException` từ underlying client. Cần đọc **cause chain**, không dừng ở `ResourceAccessException` và kết luận mọi lỗi là network. Một `HttpClientErrorException` có HTTP status **4xx**, một `HttpServerErrorException` có status **5xx**; cả hai chứng minh có HTTP response từ một responder, khác timeout không nhận response.

### 9.3. Vì sao tăng read timeout gây hiệu ứng ngược?

Nếu backend đang trả chậm vì database pool exhausted, tăng `readTimeout` từ 3 lên 30 giây có thể giữ **nhiều threads và connections** lâu hơn. Khi concurrency giữ nguyên, active connections tăng và pool/client queue dài thêm, khiến request khác timeout ở tầng khác. Trước khi tăng timeout cần xem **end-to-end SLO, concurrency limit, backend latency và cancellation**; chỉ tăng khi yêu cầu nghiệp vụ thực cho phép và có phép đo.

## 10. Spring `WebClient` và Reactor Netty: response timeout khác reactive timeout

### 10.1. Bốn đồng hồ có thể cùng tồn tại

1. **ConnectionProvider pending acquisition timeout:** chờ pooled channel/connection rảnh trong Reactor Netty.
2. **Netty TCP connect timeout:** lập socket mới, thường cấu hình `ChannelOption.CONNECT_TIMEOUT_MILLIS`.
3. **Reactor Netty `responseTimeout`:** giới hạn chờ response/read network theo semantics Reactor Netty, **không đồng nhất** với wall-clock duration của reactive publisher.
4. **Reactor Core `Mono.timeout(...)` hoặc `Flux.timeout(...)`:** timeout theo tín hiệu Publisher, thường từ subscription/chặng composition được đặt operator; một operator có thể đo idle gaps giữa emissions thay vì thời gian của toàn body theo cách người dùng tưởng. Phải biết nó được đặt **trước hay sau retry/repeat, pool acquisition và body processing**.

### 10.2. Ví dụ cấu hình Reactor Netty

```java
// Spring WebFlux + Reactor Netty: API phổ biến, xác minh version.
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

import java.time.Duration;

ConnectionProvider provider = ConnectionProvider.builder("downstream")
        .maxConnections(50)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .build();

HttpClient netty = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1500)
        .responseTimeout(Duration.ofSeconds(3));

WebClient webClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();

String body = webClient.get()
        .uri("https://api.example.test/health")
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(5))
        .block(); // Minh họa đơn giản; KHÔNG block trên Reactor event-loop.
```

Ở một ứng dụng WebFlux thật, **không dùng `block()` trong event-loop**: có thể gây starvation, queue timeout và deadlock. Ví dụ chỉ cho thấy cách gắn operator; pipeline production nên **return `Mono`** và để framework subscribe. ConnectionProvider cần được quản lý lifecycle đúng (dispose khi ứng dụng dừng theo design).

### 10.3. Thứ tự operators tạo ra hiệu ứng khác

```java
// Phác thảo điều kiện thứ tự, KHÔNG phải retry policy production.
Mono<String> source = webClient.get()
        .uri("https://api.example.test/health")
        .retrieve()
        .bodyToMono(String.class);

// Timeout đặt trước retry => mỗi subscription/attempt có timeout riêng.
Mono<String> perAttempt = source.timeout(Duration.ofSeconds(2))
        .retry(2);

// Timeout đặt sau retry => cả pipeline retry chịu một timer tổng tương đối.
Mono<String> outerBudget = source.retry(2)
        .timeout(Duration.ofSeconds(4));
```

`retry(2)` có thể tạo **hai resubscriptions** sau attempt đầu; đoạn này **không an toàn cho mọi operation** và không có backoff/jitter, chỉ minh họa operator order. Với HTTP POST, retry có thể ghi trùng. Trên streaming `Flux`, timeout operator có thể có semantics khoảng cách signal/stream; nếu cần deadline toàn tác vụ phải thiết kế **ngân sách tổng độc lập**.

### 10.4. Chẩn đoán pool starvation và event loop

Nếu WebClient trả `PoolAcquireTimeoutException` (hoặc wrapped exception theo Reactor Netty version), kiểm `pending/acquired/active connections`, pool max, server latency, số streams và consumer có subscribe/consume/release body đúng không. Nếu event loop CPU bị blocking, timers và network reads có thể bị trì hoãn **trong process** dù backend network tốt. Dùng JVM thread dumps, event-loop blocked warnings, Reactor Netty metrics/traces có quyền để phân biệt.

## 11. Feign, Spring Cloud và retry ở lớp annotation/framework

### 11.1. Interface gọn không nói underlying client nào

`@FeignClient` hoặc declarative HTTP client có thể đi qua JDK, Apache HttpClient, OkHttp và một LoadBalancer layer tùy wiring. Feign core và **Spring Cloud OpenFeign** có thể đặt **retryer mặc định khác nhau**; đừng giả định “Feign chắc tự retry IOException” nếu không biết bean `Retryer` đã inject và phiên bản.

Các property thường gặp theo một số bản Spring Cloud OpenFeign:

```yaml
# Sơ đồ cấu hình minh họa; xác minh tên property trong version thực dùng.
spring:
  cloud:
    openfeign:
      client:
        config:
          payment:
            connectTimeout: 1500
            readTimeout: 3000
```

Các số trên thường là **milliseconds** trong những implementation tương ứng, nhưng application config binding có thể khác theo version và custom `Request.Options`/beans. Trước khi diễn giải timeout 3 giây, xác định **named client `payment`**, underlying transport client, retryer, circuit breaker và LB retries. Cùng service có thể được gọi theo nhiều clients với timers khác nhau.

### 11.2. Resilience4j/Circuit Breaker/TimeLimiter không phải socket timeout

Một application dùng `TimeLimiter`, `Retry`, `Bulkhead` và `CircuitBreaker` có thể timeout hoặc từ chối request **trước khi TCP được thiết lập**:

| Thành phần | Kết quả có thể quan sát | Điều không được suy |
|---|---|---|
| Bulkhead/semaphore đầy | Call rejected, no socket | Firewall deny |
| Thread-pool queue dài | Lâu trước khi transport bắt đầu | TCP connect timeout |
| Circuit breaker open | Fail fast, no outbound traffic | Backend down tại thời điểm ấy |
| TimeLimiter expired | Caller nhận timeout/cancel | Tác vụ phía dưới chắc đã dừng |
| Retry interceptor | Nhiều attempts cho một logical call | Một request ID đồng nghĩa một TCP try |

Nếu timeout của `TimeLimiter` hết nhưng thread blocking JDBC/HTTP call **không bị interrupt hoặc driver không hủy ngay**, công việc có thể tiếp tục chạy, giữ connection và ảnh hưởng tải. Cần đo cancellation propagation/cleanup, không chỉ giảm timeout ngoài.

## 12. Java DNS, hostname cache, proxy và đa địa chỉ IP

### 12.1. Java có DNS caching riêng cần xem đúng property

`java.net.InetAddress` có thể lưu cache positive/negative DNS theo security properties và JDK/runtime config. Các thuộc tính bảo mật liên quan thường là:

- `networkaddress.cache.ttl`: positive DNS cache policy.
- `networkaddress.cache.negative.ttl`: caching của lookup thất bại.
- Một số runtime dùng legacy/implementation-specific properties, resolver tùy hệ điều hành hoặc custom DNS clients.

Đọc bằng Java khi được phép:

```java
import java.net.InetAddress;
import java.security.Security;
import java.util.Arrays;

System.out.println(Security.getProperty("networkaddress.cache.ttl"));
System.out.println(Security.getProperty("networkaddress.cache.negative.ttl"));

System.out.println(Arrays.toString(
        InetAddress.getAllByName("api.example.test")));
```

`null`/unspecified **không tự là “không cache”**; dùng JDK/vendor/security settings thật để xác định default. Những lời khuyên “đặt `-Dnetworkaddress.cache.ttl=0` là đủ” có thể sai vì đây là **security property**, không phải luôn một system property thường. Đừng đổi DNS TTL ngay trong production khi chưa xác định client implementation và impact tới resolver traffic.

### 12.2. DNS A/AAAA và Happy Eyeballs

Một FQDN có nhiều A/AAAA records; Java client, proxy hoặc underlying Netty/JDK resolver có thể **chọn IP family/backend khác nhau**, có hoặc không có address fallback theo thuật toán phiên bản. Khi chỉ một backend/IP family lỗi, `UnknownHostException` không phải triệu chứng duy nhất: DNS có thể trả đúng IP nhưng TCP SYN đi tới IPv6 route không được phép. Ghi **remote IP thực của connection**, không chỉ `nslookup` từ laptop ngoài container.

### 12.3. HTTP proxy, NO_PROXY và TLS termination

Một Java client có thể dùng corporate HTTP proxy, JVM proxy properties, `ProxySelector`, môi trường `HTTP_PROXY/NO_PROXY` (không phải mọi Java library tự đọc theo cùng cách), hoặc service mesh sidecar. `connect timeout` có thể đang kết nối **proxy IP**, không phải server backend; HTTPS có thể dùng CONNECT tunnel rồi TLS tới origin.

```text
Java application
    |
    | TCP to corporate proxy:3128
    v
HTTP CONNECT proxy
    |
    | CONNECT api.example.test:443
    v
Origin TLS/API
```

Khi log báo connect to `proxy.corp:3128` refused, kiểm proxy listener/allowlist và DNS proxy; không đổi SG phía API origin trước. Nếu HTTP CONNECT proxy trả 407/403, đó là **phản hồi policy/proxy**. Nếu TLS handshake fail sau CONNECT 200, chuyển sang certificate/SNI/trust chain. Dùng outbound socket/capture, proxy logs và per-client effective config.

## 13. TLS, mTLS và HTTP version: timeout sau TCP không phải route failure

### 13.1. Kết nối có thể fail ở ba lần xác thực khác nhau

- TLS từ Java app trực tiếp tới HTTPS upstream: JVM trust store, SNI, DNS SAN, protocol/cipher và certificate validity.
- TLS từ Java app tới gateway/mesh proxy: có thể terminate ở proxy; proxy mở **TLS/mTLS riêng** tới backend, app chỉ thấy 502/503.
- JDBC TLS/SSL tới database: driver có `sslmode`, trust validation, certificate chain và hostname verification riêng, không nhất thiết dùng cùng trust store như `java.net.http.HttpClient`.

Một `SSLHandshakeException: PKIX path building failed` có thể xảy ra khi CA/trust chain không khớp; tăng socket read timeout hoặc retry không làm certificate hợp lệ. Một handshake bị stall/packet loss có thể **timeout** mà không có verify error rõ ràng; cần log transport/capture để phân biệt.

### 13.2. HTTP/2 multiplexing và gRPC

HTTP/2 cho phép nhiều requests/streams trên một TCP connection. Nếu connection-level flow control window, event loop hoặc upstream read bị nghẽn, nhiều logical requests có thể chậm đồng thời; không suy mỗi deadline = một SYN riêng. Các libraries khác nhau sẽ quản lý **per-stream timeout**, connection idle timeout, PING/keepalive, LB stream draining và retry khác nhau.

### 13.3. Debug TLS an toàn

Java JSSE hỗ trợ debug flags như `-Djavax.net.debug=ssl,handshake` trong những runtime phù hợp. Đây là **bật logging mới**, không phải lệnh read-only; có thể tăng log volume và lộ certificate metadata/hostname, ảnh hưởng hiệu năng. Chỉ dùng khi đã được phê duyệt, giới hạn thời gian/instance và che thông tin nhạy cảm. Không bật logging HTTP request bodies, JDBC passwords hoặc TLS key logging để xử lý incident production thông thường.

## 14. Lỗi HTTP sau khi connect: ai trả `408/429/502/503/504`?

| Hiện tượng | Ai có thể sinh lỗi | Bằng chứng nên xem |
|---|---|---|
| HTTP `408 Request Timeout` | Server/proxy chờ request đến | Inbound logs, request body upload, client write behavior |
| HTTP `429 Too Many Requests` | Rate limiter/API/service | Response headers, quota, `Retry-After` |
| HTTP `502 Bad Gateway` | Gateway/proxy/upstream | Target health, upstream connection/TLS failure, request ID |
| HTTP `503 Service Unavailable` | LB/mesh/backend overload | Response flags, no healthy upstream, queue/pool |
| HTTP `504 Gateway Timeout` | Gateway/proxy timeout chờ upstream | LB/gateway timeout policy, server processing |
| `HttpTimeoutException` không có HTTP response | Java-side budget hết hoặc transport error | Client trace/cause + server record matching |

**HTTP 504 là một HTTP response**, khác client-side `HttpTimeoutException` khi không kịp nhận response. Một app thấy 504 từ gateway ở 30 giây còn Java request timeout 3 giây thường sẽ **fail phía Java trước** (nếu timer áp dụng cho call ấy); không thể khẳng định gateway đã tạo 504 chỉ vì request của người khác có 504.

Retry HTTP 429/503 theo `Retry-After` khi có thể **chỉ** nếu business operation retry-safe, budget cho phép và không gây overload. Không retry mọi 4xx hoặc POST có tác dụng phụ một cách mặc định.

## 15. JDBC: ít nhất bốn lớp timeout cùng tồn tại

### 15.1. Phân rã một `DataSource.getConnection()` và câu SQL

```text
HTTP request handler
   |
   | getConnection()
   v
HikariCP / DBCP / other DataSource
   |-- wait for free pooled connection ---------------- [pool acquire]
   |-- if create new physical connection:
   |       DNS, TCP connect, optional TLS, authentication [driver]
   v
JDBC Connection
   |
   | prepareStatement / executeQuery / executeUpdate   [SQL execute]
   v
Database server (locks, CPU, IO, query planner)
   |
   | read ResultSet rows / consume stream             [driver socket]
   v
commit/rollback and return connection to pool
```

Ở chặng pool lease, **`HikariPool - Connection is not available, request timed out after ...ms`** là bằng chứng rằng caller không nhận được connection theo hợp đồng pool trong thời gian đó. Nó **không trực tiếp chỉ rõ** nguyên nhân là DB connect thất bại, pool max thấp, DB query treo, resource leak hoặc transaction giữ connection quá lâu. Tìm active/idle/pending, connection creation errors và borrower stack traces.

### 15.2. Những timeout cần đặt cạnh nhau

| Cơ chế | API/thuộc tính điển hình | Phạm vi |
|---|---|---|
| Pool borrow/lease | Hikari `connectionTimeout` | Chờ lấy connection từ Hikari |
| Pool validation | Hikari `validationTimeout` | Thời gian xác nhận connection usable |
| Driver TCP connect | PostgreSQL `connectTimeout`; MySQL `connectTimeout` | Tạo physical connection tới DB |
| Driver login/auth | Driver `loginTimeout` hoặc `DriverManager.setLoginTimeout` | Login/protocol initialization theo driver |
| Driver socket read | PostgreSQL `socketTimeout`, MySQL `socketTimeout` | Blocked read khi giao tiếp DB |
| SQL query | `Statement.setQueryTimeout(seconds)` | Thời gian execute theo JDBC driver |
| JDBC network timeout | `Connection.setNetworkTimeout(executor, ms)` | Ngân sách network operations theo JDBC driver support |
| App transaction | Spring `@Transactional(timeout=...)` hoặc DB statement_timeout | Transaction/query budget, driver/ORM interpretation khác |
| Database lock timeout | DB property/`lock_timeout`/`innodb_lock_wait_timeout` | Chờ lock, không phải network |

Các timeout **không tự thay thế nhau**: một câu query đang chờ lock có thể khiến connection pool đầy; caller mới chỉ thấy Hikari acquisition timeout, nhưng root cause lại là **DB lock/backpressure**.

### 15.3. `DriverManager.setLoginTimeout` không phải tổng request deadline

`DriverManager.setLoginTimeout(seconds)` là API global về thời gian chờ lúc connect trong phạm vi driver hỗ trợ. Pool có thể gọi `Driver.connect` theo cách và cấu hình riêng; không nên chỉ đổi global DriverManager rồi nghĩ tất cả `DataSource` hay queries được giới hạn. Không dùng toàn JVM global setting làm workaround khi có nhiều datasources/tenants với yêu cầu khác nhau.

## 16. HikariCP: `connectionTimeout` là chờ pool, không phải TCP connect

### 16.1. Ví dụ cấu hình tối thiểu có đơn vị

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

HikariConfig cfg = new HikariConfig();
cfg.setJdbcUrl("jdbc:postgresql://db.lab.test:5432/app");
cfg.setUsername("app_user");
// Password/token được ứng dụng cấp từ secret manager có quyền, không hardcode.
cfg.setMaximumPoolSize(20);
cfg.setMinimumIdle(5);

cfg.setConnectionTimeout(2000L);   // 2,000 milliseconds: chờ getConnection()
cfg.setValidationTimeout(500L);    // 500 milliseconds: validation
cfg.setMaxLifetime(1_800_000L);    // 30 minutes: lifecycle, KHÔNG là timeout query

// Ví dụ. Tạo/lưu DataSource theo lifecycle của application.
// Không tạo một HikariDataSource mới ở mỗi HTTP request.
HikariDataSource ds = new HikariDataSource(cfg);
```

HikariCP dùng milliseconds cho nhiều properties như `connectionTimeout`, `validationTimeout`, `maxLifetime`. `maxLifetime` là **tuổi tối đa của pooled connection** theo cơ chế retire/replacement, **không** giới hạn query 30 phút. `idleTimeout` và `keepaliveTime` cũng có semantics quản trị pool, không phải client-request deadline. Một số giá trị phải thỏa giới hạn tối thiểu/tương quan của Hikari phiên bản thật.

### 16.2. Những nguồn gây pool exhaustion

- **Connection leak:** code không close `Connection`/`ResultSet`/`Statement` theo contract, transaction giữ connection quá lâu.
- **Slow query/locks:** 20 active connections đều chờ lock/database CPU/IO.
- **Connection creation error:** DB/firewall/DNS/TLS khiến pool không bổ sung được idle connections khi cần.
- **Pool size không phù hợp:** 100 request đồng thời chờ 20 connections nhưng DB chỉ đáp ứng throughput thấp; tăng pool có thể làm DB tệ hơn.
- **App cancellation không giải phóng:** HTTP caller timeout nhưng JDBC thread vẫn thực thi; pool active giữ nguyên.
- **Long transaction:** ứng dụng gọi remote HTTP trong một DB transaction, giữ connection qua chặng network khác.
- **Database max connections:** pool min/max nhiều instances cộng lại vượt hạn mức DB, tạo login failures và queue.

### 16.3. Lấy số liệu trước khi tăng pool

| Metric Hikari (theo integration) | Câu hỏi |
|---|---|
| Active connections | Có bao nhiêu connections đang mượn? |
| Idle connections | Có connection trả về pool không? |
| Pending threads | Bao nhiêu callers đang chờ borrow? |
| Total/max connections | Có chạm max pool không? |
| Acquisition latency | Thời gian chờ borrow p50/p95/p99? |
| Usage duration | Connection giữ quá lâu do query/transaction? |
| Connection creation failures | Driver TCP/TLS/auth có lỗi không? |
| Timeout count | Acquisition timeout tăng vào lúc nào? |

Đo cùng thời gian trên **từng replica**. Một pod pool max=20 và 10 pods có thể tạo 200 DB connections; đừng tăng đồng loạt mà bỏ qua DB capacity. `connectionTimeout` quá lớn không sửa throughput; chỉ chuyển lỗi timeout thành queue dài hơn.

### 16.4. Giải phóng connection bằng `try-with-resources`

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

try (Connection connection = ds.getConnection();
     PreparedStatement stmt = connection.prepareStatement(
             "SELECT id FROM orders WHERE id = ?")) {
    stmt.setLong(1, 123L);
    stmt.setQueryTimeout(2); // seconds, driver dependent
    try (ResultSet rs = stmt.executeQuery()) {
        while (rs.next()) {
            long orderId = rs.getLong("id");
            // xử lý hữu hạn và đúng yêu cầu
        }
    }
}
// Connection.close() trả connection về pool (không đóng physical TCP mỗi lần).
```

**Cần phân biệt** close connection logical về pool với physical socket close: nếu Hikari pool hoạt động, mỗi `getConnection/close` không tương ứng mỗi SYN/FIN trên PCAP.

## 17. PostgreSQL JDBC: timeout đơn vị giây

### 17.1. Ví dụ JDBC URL để so field

```text
jdbc:postgresql://db.lab.test:5432/app?connectTimeout=3&socketTimeout=5&loginTimeout=4&tcpKeepAlive=true
```

Trong các phiên bản PostgreSQL JDBC (pgJDBC) thông dụng:

| Property | Đơn vị phổ biến | Mục đích |
|---|---|---|
| `connectTimeout=3` | **seconds** | TCP socket connect timeout cho connection mới |
| `socketTimeout=5` | **seconds** | Socket read timeout, có thể ảnh hưởng query/result reading |
| `loginTimeout=4` | **seconds** | Thời gian login/auth theo driver |
| `cancelSignalTimeout` | **seconds** theo driver | Timeout cho kênh request hủy truy vấn, không phải query deadline |
| `tcpKeepAlive` | Boolean | Bật TCP keepalive, không là deadline query |
| `sslmode` | Driver-specific enum | TLS encryption/verification policy, không là timeout |

Đọc **tài liệu pgJDBC version thực tế** và vị trí cấu hình `DataSource`, JDBC URL, app properties; mọi setting có thể bị override. Nếu `socketTimeout=5`, một read có thể timeout ở 5 giây, nhưng một statement dài hơn vẫn có thể liên tục trả rows và tiếp tục nếu không có query/transaction deadline.

### 17.2. Phân biệt Postgres `statement_timeout` và `lock_timeout`

```sql
-- Ví dụ SQL minh họa, KHÔNG chạy thay đổi production nếu chưa được phép.
-- PostgreSQL có thể được cấu hình theo role/session/statement.
SHOW statement_timeout;
SHOW lock_timeout;
```

`statement_timeout` quản lý thời gian statement phía server theo semantics PostgreSQL; `lock_timeout` là chờ khóa. Khi PostgreSQL tự hủy query do `statement_timeout`, client có thể nhận SQLSTATE `57014` (`query_canceled`) thay vì Java `SocketTimeoutException`. Nếu client socket read timeout **đến trước** DB statement_timeout, ứng dụng có thể mất response nhưng backend vẫn phải xử lý/hủy theo driver/server behavior; cần kiểm server logs và trạng thái transaction.

### 17.3. Query có dữ liệu không đồng nghĩa network tốt cho toàn transaction

Một SELECT trả một phần rows rồi timeout khi fetch tiếp có thể liên quan socket read stall, server cursor, network, JVM downstream consumption, transaction/backpressure hoặc driver fetch size. Cần đo **first row latency, rows delivered, total fetch time, connection reuse và server execution time**, không chỉ “query started”. Với auto-commit và cursor behavior, cách lấy ResultSet có thể thay đổi network round trips.

## 18. MySQL Connector/J: thời gian trong URL thường tính mili giây

### 18.1. Ví dụ tương tự nhưng đơn vị khác Postgres

```text
jdbc:mysql://db.lab.test:3306/app?connectTimeout=3000&socketTimeout=5000
```

Trong các bản MySQL Connector/J thông dụng, `connectTimeout` và `socketTimeout` là **milliseconds**, khác với `connectTimeout`/`socketTimeout` thường tính **seconds** trong pgJDBC. Đây là lỗi migrate rất nguy hiểm:

```text
Old pgJDBC:
  connectTimeout=3   -> 3 seconds

New MySQL Connector/J, copy same literal "3":
  connectTimeout=3   -> 3 milliseconds (nếu property được áp)
```

Một hệ thống có thể tạo ra connect timeout dày đặc chỉ vì copy số không đơn vị. Bất kỳ property nào thuộc driver khác phải được đọc **đúng tên/đơn vị/phiên bản của driver đang chạy**, không dùng một bảng chung cho mọi JDBC drivers.

### 18.2. JDBC exception khác DB error

- `Communications link failure` có thể bao network timeout, server disconnect, TLS, idle socket hoặc broken middlebox; đọc **nested cause** và DB/server logs.
- `SQLTransientConnectionException` có thể gợi ý lỗi tạm thời, nhưng **driver không bảo đảm operation retry-safe**.
- `SQLTimeoutException`/`SQLTransientException` là phân loại ở tầng API, không chứng minh packet bị firewall chặn.
- MySQL lock wait timeout/deadlock và server-side `max_execution_time` có semantics SQL riêng; đừng nhầm chúng với `socketTimeout`.

Khi retry một transaction ghi MySQL, cần biết server đã commit/rollback hay transaction vẫn active; thao tác có thể tạo side effects qua triggers/outbox/external services. Không tự retry nguyên transaction chỉ vì `CommunicationsException`.

## 19. SQL Server/Oracle JDBC và các driver khác: không đoán đơn vị

| Driver | Thuộc tính thường gặp | Điều phải xác minh |
|---|---|---|
| Microsoft JDBC Driver for SQL Server | `loginTimeout` (giây), `socketTimeout` (mili giây), `queryTimeout` (giây) trong các version thông dụng | JDBC URL/data source builder, driver version, cancel semantics, network/auth stage |
| Oracle JDBC Thin | `oracle.net.CONNECT_TIMEOUT`, `oracle.jdbc.ReadTimeout` | **Đơn vị và hỗ trợ tùy version/cú pháp**, timeout address attempts vs overall login |
| PostgreSQL pgJDBC | `connectTimeout`, `socketTimeout`, `loginTimeout` | Thường giây; so server statement_timeout |
| MySQL Connector/J | `connectTimeout`, `socketTimeout` | Thường mili giây |
| DB2/MariaDB/third-party | Driver-specific connect/socket/query properties | Không dùng values từ driver khác khi chưa kiểm |

Trong chuỗi kết nối HA có nhiều hosts/IPs, timeout per-host/per-attempt và tổng login timeout có thể tạo wall-clock dài hơn số tưởng tượng. JDBC pool có thể triển khai failover/connection retry trong driver; phải ghi **host nào, attempt nào, property nguồn nào và số lần kết nối thực**. Nếu driver có connection validation ping, nó cũng có timeout khác.

## 20. JDBC retry: phải hiểu transaction, SQLSTATE và hậu quả ghi trùng

### 20.1. Network timeout không có nghĩa transaction chưa commit

```text
Java client -> DB:
  BEGIN
  INSERT INTO payments(idempotency_key, amount) ...
  COMMIT

DB:
  COMMIT hoàn tất, WAL ghi thành công

Network:
  response của COMMIT bị mất/connection reset

Java:
  SQLException "I/O error" / timeout

Business status:
  UNKNOWN from client perspective until reconciled
```

**Không được tự retry INSERT/COMMIT như thể database chưa xử lý**. Với money movement/order creation, cần idempotency key/unique constraint, query trạng thái transaction bằng business ID hoặc outbox/saga semantics. DB rollback do deadlock/serialization failure có thể tạo điều kiện **retry toàn transaction** an toàn hơn, nhưng còn phải bảo đảm mọi side effects ngoài DB không thực hiện trùng.

### 20.2. SQLSTATE chỉ là manh mối, không phải giấy phép retry mọi thứ

| Mẫu lỗi | Có thể phản ánh | Cách suy luận an toàn |
|---|---|---|
| SQLSTATE class `08` | Connection exception | Xem statement đã được server nhận/commit chưa; không retry non-idempotent mù |
| SQLSTATE `40001` | Serialization failure trong nhiều RDBMS | Có thể retry **whole transaction** theo semantics DB/app và budget |
| SQLSTATE `40P01` (Postgres) | Deadlock detected | DB hủy transaction; retry có kiểm soát khi business-safe |
| SQLSTATE `57014` (Postgres) | Query canceled, có thể do statement timeout | Xem ai hủy và transaction state, không kết luận TCP |
| JDBC `SQLTimeoutException` | Timeout ở driver/statement | Cần driver documentation, nested causes và DB logs |
| SQLSTATE auth class `28` | Authentication/authorization failure | Không retry tight-loop; xem credentials/permission, tránh lộ secrets |
| SQLSTATE duplicate-key (driver-specific) | Unique constraint violation | Có thể là idempotency key đã xử lý, cần reconciliation |

`40001` chỉ nên retry nếu transaction được rollback và application biết toàn bộ operation được thực thi lại hợp lệ. Với isolation, triggers và external calls, cần thiết kế idempotency/outbox. Dùng backoff+jitter, giới hạn attempts, tránh retry trong một transaction đã bị đánh dấu rollback-only mà không tạo transaction mới.

### 20.3. Statement cancellation không phải “server dừng tức khắc”

`Statement.setQueryTimeout(seconds)` có thể khiến driver gửi cancellation hoặc throw khi thời gian vượt ngưỡng. Độ nhanh của cancel, việc socket đóng, session transaction state và server cleanup khác nhau theo driver/server. `Connection.setNetworkTimeout(executor, milliseconds)` là API JDBC khác, cũng phụ thuộc driver hỗ trợ; không hiểu nó như một QueryTimeout hoặc connection pool lease.

Nếu HTTP caller hết deadline nhưng query tiếp tục chạy, cần trace **cancel propagated? transaction rolled back? connection returned to pool?**. Đừng chỉ đo HTTP 504 rồi kết luận DB đã ngừng xử lý.

## 21. gRPC Java: deadline khác socket timeout và channel state

### 21.1. Deadline ở cấp RPC

gRPC thường không sử dụng một `readTimeout=3000` chung kiểu HTTP/1.1 client. **Deadline** là thời điểm RPC phải hoàn tất; client deadline có thể được biểu diễn bằng duration còn lại và truyền qua child RPC khi thiết lập đúng. Server sẽ được thông báo cancellation/expiry theo cơ chế framework, nhưng **ứng dụng server phải tôn trọng cancellation** và dừng các việc còn tiếp tục chạy.

### 21.2. Ví dụ Java gRPC unary call

```java
// Giả định channel và PaymentsGrpc được tạo theo protos/app đã triển khai.
import java.util.concurrent.TimeUnit;
import io.grpc.StatusRuntimeException;

PaymentsGrpc.PaymentsBlockingStub stub =
        PaymentsGrpc.newBlockingStub(channel)
                .withDeadlineAfter(1200, TimeUnit.MILLISECONDS);

try {
    PaymentReply reply = stub.getPayment(
            PaymentRequest.newBuilder().setId("p-123").build());
    System.out.println(reply.getStatus());
} catch (StatusRuntimeException ex) {
    System.out.println("gRPC status = " + ex.getStatus().getCode());
}
```

Đây là ví dụ API **khái niệm**: `PaymentsGrpc`, `PaymentRequest`, `PaymentReply` và `channel` do ứng dụng thực cung cấp, không phải classes JDK. Không log raw payment payload/headers/metadata. Dùng `withDeadlineAfter` trên stub tương ứng **cho RPC này**, thay vì đổi deadline toàn channel và tưởng mọi method có chung SLO.

### 21.3. `DEADLINE_EXCEEDED` không định vị lỗi mạng

`io.grpc.Status.Code.DEADLINE_EXCEEDED` có thể xảy ra khi:

- Deadline đã hết **trước khi RPC được truyền đi** do caller queue/executor.
- Không sẵn channel/connection, DNS resolver không tìm endpoint, TCP/TLS handshake kéo dài.
- Server chậm trong business logic/database, hoặc response stream chậm.
- Service mesh/LB upstream retry/queue khiến ngân sách bị tiêu thụ.
- Deadline được thừa kế từ incoming RPC, nên dù downstream stub đặt 5 giây, **parent chỉ còn 300 ms**.

**gRPC status code không phải packet-trace:** cần spans, child deadline/time remaining, peer endpoint và server access logs để biết RPC có đến server. `CANCELLED` có thể do caller chủ động cancel, không mặc nhiên nghĩa network timeout.

### 21.4. Client deadline và server deadline propagation

Với propagation được cấu hình/hỗ trợ, downstream request nên được giới hạn bởi **remaining deadline** của upstream. Ví dụ incoming call còn 800ms, service B không được dành độc lập 5s cho DB/HTTP và giữ backend work sau khi client đã bỏ cuộc. Nếu dùng manual executor/future, phải bảo đảm cancellation signal lan tới resource cleanup; nếu không, hiệu ứng “zombie requests” sẽ tiêu thụ pool lâu hơn user-facing timeout.

## 22. gRPC: `UNAVAILABLE`, `waitForReady`, retry và hedging

### 22.1. `UNAVAILABLE` không tự là retry-safe

`UNAVAILABLE` thường phản ánh trạng thái kênh/transport/upstream chưa phục vụ, ví dụ connection refused/reset, GOAWAY, DNS name resolver/balancer không có healthy backend, proxy 503. Nhưng một lỗi **UNAVAILABLE sau khi server đã xử lý** có thể khiến retry tạo side effects. **Retry gRPC chỉ bật khi method có semantic idempotent/safe**, hoặc có request-id/idempotency key và đủ deadline.

### 22.2. `waitForReady` không phải timeout

`waitForReady()` yêu cầu RPC chờ channel sẵn sàng khi connectivity tạm unavailable thay vì fail fast trong một số trạng thái theo gRPC semantics. Nó **không thay thế deadline**, không làm TCP/DNS tự sửa và không đảm bảo server đã commit/rollback. Một RPC wait-for-ready mà **không có deadline phù hợp** có thể chờ lâu, gây giữ tài nguyên/app queue. Luôn ghép với deadline và theo dõi queue/ready time.

```java
// Ví dụ gRPC Java: sẵn sàng có thể chờ nhưng deadline vẫn có giới hạn.
MyServiceGrpc.MyServiceBlockingStub stub =
        MyServiceGrpc.newBlockingStub(channel)
                .withWaitForReady()
                .withDeadlineAfter(1500, TimeUnit.MILLISECONDS);
```

### 22.3. Retry policy trong gRPC có thể đến từ service config

Tùy `grpc-java` version/channel configuration, gRPC có thể áp transparent retry, explicit retry policy và hedging trong các điều kiện nhất định. Một cấu hình retry có thể mô tả `maxAttempts`, `initialBackoff`, `maxBackoff`, `backoffMultiplier`, `retryableStatusCodes`, có thể kèm throttling. **Phải xác minh service config thực sự được client nhận/bật**, không chỉ nhìn bản JSON được commit.

```json
{
  "methodConfig": [
    {
      "name": [{ "service": "lab.Payments", "method": "GetPayment" }],
      "timeout": "2s",
      "retryPolicy": {
        "maxAttempts": 3,
        "initialBackoff": "0.1s",
        "maxBackoff": "1s",
        "backoffMultiplier": 2.0,
        "retryableStatusCodes": ["UNAVAILABLE"]
      }
    }
  ]
}
```

Ví dụ **service config minh họa** cho method có semantics read-only; cú pháp/feature availability khác theo client/version và method service-name phải trùng proto. `maxAttempts=3` ở đây **bao gồm attempt đầu** trong cấu hình retry gRPC, không phải “3 retries thêm”. Deadline toàn RPC vẫn chi phối attempts. Không áp retry policy này lên `CreatePayment` hay streaming call mà chưa chứng minh replay safe.

### 22.4. Hedging tạo yêu cầu song song

**Hedging** có thể gửi nhiều attempts khi attempt đầu chậm; nó giảm tail latency trong một số hệ nhưng tăng tải và rủi ro duplicate side effects. Dùng cho RPC thực sự idempotent, có cancellation và quota, không bật đồng thời hedging+application retries tùy tiện. Một server có thể đã xử lý attempt đã bị caller cancel; ghi request/attempt IDs để quan sát.

### 22.5. gRPC streaming: cần biết deadline của cả stream

Một bidirectional stream dài có thể giữ connection hàng phút/hàng giờ; deadline toàn RPC, keepalive ping, idle timeout, flow control và proxy max stream duration là các cơ chế **khác nhau**. Một client chỉ nhận dữ liệu từng phút có thể cần stream liveness policy, không thể đặt unary deadline 2s rồi kỳ vọng stream bền. Đo `last message received`, stream start/end, channel connectivity, HTTP/2 GOAWAY và peer/gateway logs.

## 23. Sắp xếp retry layers: chọn một owner chịu trách nhiệm

### 23.1. Bảng đặt timeout/retry theo ranh giới

| Ranh giới | Timeout/giới hạn chính | Ai nên chịu retry? |
|---|---|---|
| Ingress LB/gateway | HTTP request timeout, upstream timeout | Thường chỉ retry khi method/response policy an toàn |
| Java controller | User-facing deadline/budget | Owner điều phối tổng |
| Java HTTP client | Request/call timeout, connect/read | Theo business semantics, tránh chồng framework |
| Resilience4j | TimeLimiter, Retry, Bulkhead | Có thể làm owner retry duy nhất |
| Service mesh proxy | Per-try timeout/attempts | Phải phối hợp để không nhân retry |
| JDBC pool/driver | Pool lease, connect/socket/query | Không tự retry transaction non-idempotent |
| gRPC channel/stub | Deadline, waitForReady, service config retry | Method-specific retry idempotent |
| DB server | Statement/lock timeout và transaction | Server có thể tự abort, app phải handle transaction state |

### 23.2. Thứ tự thời hạn

```text
External client deadline: 2,500 ms
  Ingress budget: 2,300 ms
    Java service total budget: 2,000 ms
      Downstream call budget: 1,500 ms
        Per-attempt cap: <= remaining budget
        Backoff/jitter: within remaining budget
      Final mapping/cleanup: reserve 200-400 ms
```

Đây là **một budget minh họa**, không có con số duy nhất hợp mọi hệ thống. Thông thường **inner timeout nhỏ hơn outer timeout** để tầng trong fail có cấu trúc trước khi tầng ngoài đóng connection; nhưng phải cân nhắc network RTT, TLS handshake, DB workload, p99, retry count và tài nguyên trong giờ cao điểm.

### 23.3. Retry storm khi xảy ra sự cố liên miền

Giả sử DNS IPv6 mới trỏ tới backend unreachable. 500 Java callers mỗi giây thử connect 2 giây, tự retry ba lần, mesh thử lại hai lần: số attempts tối đa có thể **gấp sáu lần logical rate** (nếu không có gating/sampling), đồng thời tăng socket TIME_WAIT/conntrack state và queue. Điều này có thể khiến ngay cả IPv4 backend tốt bị ảnh hưởng. **Giải pháp ưu tiên có thể là sửa DNS/route/health** và kiểm retry owner, không tăng tất cả timeout từ 2 lên 30 giây.

## 24. Thu log, spans và metrics: đo theo đúng mốc thời gian

### 24.1. Một transaction có thể gồm nhiều attempts nhưng chỉ một request ID

```text
TraceId = trace-123
  ingress span             0..2500ms
    app controller span     5..2450ms
      pool acquisition     10..910ms     (900ms)
      HTTP downstream #1   920..1520ms   (600ms -> timeout)
      backoff              1520..1640ms  (120ms)
      HTTP downstream #2   1640..2330ms  (690ms -> HTTP 503)
      app fallback         2330..2450ms
```

Một biểu đồ HTTP client p95=700ms có thể bỏ qua **900ms chờ pool** và **120ms backoff**, nên người dùng vẫn thấy 2,5s. Ghi ít nhất:

- **Logical request ID** và attempt index, cùng trace/span IDs hoặc correlation field.
- Source process/pod, JVM/driver/library/version, remote host/IP:port sau DNS/LB.
- Thời gian **queue/pool borrow, DNS, connect, TLS, request write, response headers, body, backoff**, khi stack cho phép.
- **Total monotonic elapsed**, effective timeout/deadline và remaining budget.
- Exception **fully qualified class + cause chain**, HTTP/gRPC status/SQLSTATE/DB error code.
- Retry decision reason, expected idempotency/side-effect risk, whether request reached server.
- Server-side arrival timestamp, request ID, response generation/commit/DB backend PID (nếu được phép).

### 24.2. Đừng chỉ xem trung bình

| Metric | Tín hiệu |
|---|---|
| End-to-end latency p50/p95/p99 | Tail latency hay tăng đồng đều? |
| HTTP/gRPC attempts per logical request | Có retry amplification? |
| DNS failure/latency | DNS spike trùng sự cố? |
| TCP connect latency/refused/timeout | Route, listener, LB/SG/NetworkPolicy |
| TLS handshake latency/failure | Cert/trust/proxy/CPU saturation |
| Pool active/idle/pending/acquire duration | Acquisition starvation |
| HTTP response time-to-first-byte | Server/proxy xử lý chậm |
| gRPC code distribution | DEADLINE_EXCEEDED/UNAVAILABLE ở nguồn nào |
| JDBC SQLSTATE/query/lock duration | DB transaction vs network |
| Executor queue/thread utilization | App có bị thread starvation? |
| Retry attempts/backoff/circuit-open | Retry loop gây khuếch đại? |
| Open sockets/conntrack/TIME_WAIT | Resource pressure khi có burst/fallback |

Thu cùng **time window và đơn vị**. Không so timestamp từ client lệch clock với server rồi suy network negative latency; durations nên đo monotonic clock, wall-clock dùng cho ghép log UTC.

### 24.3. Log an toàn, không in headers nhạy cảm

Đủ để định vị thường chỉ cần `method, URL host/path redacted, remote IP, status, exception class, attempt, elapsed, traceId`. Không log `Authorization`, `Cookie`, JDBC URL chứa password, OAuth tokens, private cert/key hoặc request/response body có PII. Thread dumps và JFR có thể chứa stack, SQL fragments, URLs và metadata nhạy cảm; bảo vệ quyền đọc/lưu trữ.

## 25. JVM và hệ điều hành: công cụ đối chứng read-only có giới hạn

### 25.1. Trên host Linux/Pod đã có quyền

```bash
# Ghi nơi chạy lệnh và thời gian đồng bộ
date -Is
hostname

# DNS và route từ CHÍNH source network namespace
getent ahosts api.lab.test
ip route get 192.0.2.10

# TCP endpoints hiện có, permission dependent
ss -tnp

# Socket summaries nếu cần
ss -s

# Lưu ý: curl/nc tạo traffic mới, chỉ dùng khi được phép.
curl --connect-timeout 2 --max-time 5 -v https://api.lab.test/health

# Nếu DB endpoint được phép thử TCP
nc -vz -w 2 db.lab.test 5432
```

`curl` là một client khác JVM: nó có thể dùng DNS cache khác, trust store khác, proxy config khác, IPv4/IPv6 address selection khác, HTTP version khác. **curl thành công không chứng minh Java HttpClient/JDBC/gRPC pipeline tốt**; nó chỉ làm đối chứng của một path mạng ở thời điểm test. Với gRPC, curl HTTP/1.1 không kiểm method/deadline/gRPC trailers.

### 25.2. Packet capture: xác định SYN và return path

```bash
# Chỉ trên interface/host có quyền; tên eth0 và IP là minh họa.
sudo tcpdump -ni eth0 -tttt -c 120 \
  'tcp and host 192.0.2.10 and port 443'

# Tại database, lọc đúng host/source và port nếu được phép
sudo tcpdump -ni eth0 -tttt -c 120 \
  'tcp and port 5432'
```

Khi có NAT/LB/sidecar, IP đích/cổng quan sát tại Pod, node và backend có thể khác (source=proxy IP, destination=targetPort). Hãy lấy actual 5-tuple từ trace/runtime, không áp cùng BPF filter cho mọi hop. PCAP có thể chứa payload, TLS SNI và PII; giới hạn số packets/retention, không bật capture production ngoài phê duyệt.

### 25.3. Đọc packet nhưng không gán nhầm timeout

| TCP observation | Lý do khả dĩ | Còn phải kiểm |
|---|---|---|
| SYN đi, không có SYN-ACK/RST | Route, firewall drop, return path, LB/NAT | Capture source/destination, cloud flow logs |
| SYN tới server, server trả RST | Port không listen, active REJECT | Server socket, OS firewall, targetPort |
| SYN/SYN-ACK/ACK đủ | TCP đã kết nối ở path đo | TLS, HTTP, server processing |
| TLS alert ngay sau handshake | Cert/trust/SNI/protocol | JSSE/proxy logs, peer certificate metadata |
| TCP tốt, server không trả HTTP headers | Server queue/app/DB, proxy | Request ID and server spans |
| Response body gửi từng chunk chậm | Read/stream timeout interpretation | Timestamps per read, call budget |
| Không có SYN mới nhưng client timeout | Reused connection, pool acquisition, app queue | Pool/HTTP2/channel metrics |
| FIN/RST sau idle | LB idle timeout, conn reuse/keepalive, server close | Connection-age/reuse, retries |

**Không tái dựng tuyệt đối từ một capture point.** TCP offload/GRO/TSO, interface selection, dropped captured packets, iptables/eBPF, TLS encryption và HTTP/2 multiplexing có thể che một số chi tiết. Đặc biệt, TLS 1.3 có handshake messages mã hóa nên PCAP passive không luôn cho thấy certificate.

### 25.4. JVM thread state, JFR và metrics

```bash
# Chỉ trong phạm vi được phép và với PID Java thật.
# Attach có thể gây pause/overhead và lộ stack/metadata.
jcmd <pid> Thread.print
jcmd <pid> JFR.check
```

`jcmd`/JFR có thể giúp phân biệt threads chờ `HikariPool.getConnection`, HTTP pool, blocking socket read, executor queue hoặc deadlock. **Thread WAITING không tự nghĩa network timeout**, nhiều non-blocking clients chạy trên event-loop và callback không hiện như một socket read per request. Đọc server/Netty pool metrics/traces kèm theo. Không tự chạy `JFR.start`/heap dump/full diagnostic collection trên production khi chưa duyệt.

### 25.5. Kubernetes sidecar và proxy là chặng riêng

Nếu Java app trong Pod, hãy xác định **Pod network namespace**, sidecar, egress proxy, Service ClusterIP, EndpointSlice, targetPort và policies. Một Pod toolbox `curl` từ namespace khác có thể không bị cùng egress policy/identity; không dùng nó làm đối chứng tuyệt đối. Logs Envoy/gateway có thể trả `UF/UH/NR/UT` hoặc HTTP 503/504, nhưng các flags chỉ gợi ý. Cần **upstream transport failure reason, endpoint health và request ID** để phân biệt TLS trust với không có endpoint.

## 26. Quy trình chẩn đoán theo thời gian và lỗi thực

### 26.1. Bước 1 — Khóa sự cố vào một flow

```text
Logical call: GET /orders/123 from service checkout
Client: Java 21, Spring WebClient/Reactor Netty version X
Destination FQDN: orders.shop.svc.cluster.local:8080
Resolved address during failure: 10.96.42.10 -> Pod 10.244.2.17:8080
Event: 2026-12-08T03:10:15Z
Observed: reactive TimeoutException at 2,000 ms
Attempts: 1 (source instrumentation)
Expected budget: 2,500 ms total
```

Xác nhận runtime thư viện/connection factory. Một stack trace trong Spring có thể che `TimeoutException` từ Reactor operator, Hikari pool hoặc gRPC status; **chưa thấy cause chain thì chưa chẩn đoán**.

### 26.2. Bước 2 — Phân loại error trước lệnh mạng

1. **Pool acquisition**: pending tăng, không có SYN mới → pool/slow response/connection leak/concurrency.
2. **DNS**: UnknownHostException, negative cache, A/AAAA sai → DNS/resolver/caching.
3. **TCP connect**: SYN timeout/refused → route/firewall/listener/LB/return path.
4. **TLS**: handshake/verify error → SNI/SAN/CA, mTLS policy, proxy.
5. **Response/read**: socket đã connected, server slow/no headers/body stall → app/DB/proxy/flow control.
6. **Overall deadline**: đủ các giai đoạn nhưng total exceeded → budget/call orchestration.
7. **Application status**: HTTP/gRPC/SQL response hợp lệ nhưng không thành công → logic/auth/overload.

### 26.3. Bước 3 — Vẽ chuỗi timeout/retry effective

```text
User deadline -> ingress proxy -> app executor -> HTTP client pool
  -> DNS/TCP/TLS -> downstream app -> JDBC pool -> DB query
  -> downstream HTTP/gRPC response -> app output

At each boundary:
  actual timeout value + unit + scope + version
  retry attempts/owners
  cancellation behavior
  generated status/error
```

Nếu caller hết hạn ở `2s` nhưng downstream JDBC còn `30s`, điều quan trọng là **downstream work có được cancel và release connection không**. Nếu proxy retry 3 lần và Java retry 3 lần, xem attempts multiplication trước khi tăng pool.

### 26.4. Bước 4 — Đối chứng cùng nguồn và nhiều đích

So call **tốt** và **xấu** trong cùng JVM/Pod/time window, giữ source IP, proxy/TLS mode, HTTP method, service/DB host, app workload. Nếu chỉ một endpoint IP lỗi, DNS backend selection/route/LB target có thể là biến. Nếu mọi endpoints lỗi khi pool pending cao, đó có thể là client-side resource starvation. Nếu chỉ sau rollout driver version mới lỗi, xem property units và effective connection factory.

### 26.5. Bước 5 — Đưa ra kết luận có giới hạn

- **Quan sát:** Java call mất 2s, cause=`PoolAcquireTimeoutException`; pool pending 80, max 20.
- **Suy luận:** Caller chưa lấy được connection, chưa chứng minh outbound TCP failure.
- **Bằng chứng bổ sung:** Server latency p99 8s, 20 connections leased liên tục; DB locks hoặc leaked response bodies.
- **Kết luận phù hợp:** Pool queue từ downstream slow consumption/capacity.
- **Cần làm tiếp:** Tracing connection utilization, leak audit, server queue và backpressure.
- **Không làm:** Tăng connect timeout, tắt TLS validation, retry vô hạn hoặc mở security group.

## 27. Sơ đồ quyết định: từ exception đến phép đo tiếp theo

```mermaid
flowchart TD
    A["Java HTTP/JDBC/gRPC call failed or timed out"] --> B["Identify actual library/version, source, deadline, attempts"]
    B --> C{"Where was time spent?"}
    C -->|"Pool/queue"| D["Pool active/idle/pending, executor, blocked threads"]
    C -->|"DNS"| E["Resolver, Java cache, A/AAAA, selected remote IP"]
    C -->|"TCP connect"| F["Route, SYN/SYN-ACK/RST, firewall/LB, return path"]
    C -->|"TLS"| G["SNI/SAN, trust store, TLS hop, client identity"]
    C -->|"Response/read"| H["Server arrival, TTFB, DB locks, proxy, stream"]
    C -->|"Total deadline"| I["Call budget, backoff, attempts, cancellation"]
    C -->|"HTTP/gRPC/SQL code"| J["Responder identity, status, SQLSTATE, business semantics"]
    D --> K{"Any request actually reached downstream?"}
    E --> K
    F --> K
    G --> K
    H --> K
    I --> K
    J --> K
    K -->|"No"| L["Investigate client/pool/DNS/route/proxy before backend"]
    K -->|"Yes"| M["Correlate server request ID, operation outcome, reply path"]
    L --> N{"Retry safe and within budget?"}
    M --> N
    N -->|"No or unknown"| O["Do not retry writes; reconcile committed outcome"]
    N -->|"Yes"| P["Bounded retry + jitter + one owner + deadline"]
    O --> Q["Incident evidence, controlled change, regression"]
    P --> Q
    Q --> R["Verify latency, error rate, pool load and no duplicate writes"]
```

**Sơ đồ là công cụ khoanh vùng, không tự xác nhận nguyên nhân.** Một lỗi có thể đi qua nhiều chặng: DNS chọn backend IPv6 unreachable rồi HTTP client retry qua IPv4, sau đó JDBC pool cạn do downstream tăng tải. Kết luận phải dựa trên **attempt-level evidence**, không gán một nhãn cho toàn bộ logical call.


## 28. Case study A — Tăng JDK connect timeout không chữa được read timeout

**Bối cảnh giả lập:** Java `HttpClient` dùng reused HTTP/2 connection đến `inventory`. Khoảng 5% request mất 3 giây và ném `HttpTimeoutException`. Team thấy `connectTimeout=1s` nên tăng lên 10s, không cải thiện.

```text
Request-level timeout: 3000ms
Reused HTTP/2 connection: true
TCP connect events for failed request: none
Client sends request headers/data: 10:00:00.100
Server receives request:          10:00:00.115
Server processing + DB lock:       ~4,000ms
Client request timeout:           10:00:03.100
```

**Giải thích:** `connectTimeout` không được kích hoạt khi socket đã reuse. Lỗi hiện tại ở **response/server processing vượt request budget**, có thể kèm DB lock. Cần JDK HttpClient request event timing, server request ID, DB lock/queue metrics; không sửa route/firewall hoặc tăng connect timeout.

**Biện pháp:** owner xử lý downstream lock hoặc điều chỉnh SLO/budget có dữ liệu, cancellation và giới hạn concurrency. Hậu kiểm request p99, số request timed out, DB lock duration và retry amplification; xác nhận không có threads/tasks tiếp tục làm sau khi caller cancel.

## 29. Case study B — Apache HttpClient pool lease timeout, không có SYN mới

**Bối cảnh:** 100 Java threads cùng gọi một downstream qua Apache HttpClient pool max 20 per route. Các response body không được consume/close đúng contract, khiến connection giữ mãi; sau 1s các callers ném lỗi chờ pool.

| Tín hiệu | Dữ liệu giả lập |
|---|---|
| Pool leased | 20/20 liên tục |
| Pool available | 0 |
| Pool pending | 80 |
| Connection request timeout | 1000ms |
| New SYN cho 80 callers | Không có |
| Endpoint health | Healthy từ client đối chứng |
| Exception | Timeout waiting for connection from pool |

**Kết luận:** caller fail tại **connection acquisition**, trước DNS/TCP. Cần kiểm release entity/body và active slow requests; chưa có lý do kết luận SG chặn hoặc upstream port đóng.

**Biện pháp:** sửa lifecycle close/consume, kiểm concurrency/backpressure và pool sizing dựa vào throughput, không mở pool gấp 10 lần khi server không chịu nổi. Hậu kiểm active/pending/lease latency, memory và requests served.

## 30. Case study C — WebClient `Mono.timeout` che thời gian chờ pool

**Bối cảnh:** Service dùng Reactor Netty `responseTimeout(3s)` và `Mono.timeout(2s)` đặt ngoài toàn pipeline. Một burst khiến pool pending 1,9s; request chưa gửi đi đã hết 2s tổng và `TimeoutException` được phát ra, dù backend thường trả trong 100ms.

```text
t=0ms     subscribe / enter reactive pipeline
t=0..1900 pending for pool channel
t=1900    channel allocated
t=1900..2000 DNS/TCP/headers start or reused channel
t=2000    outer Mono timeout fires
Backend app: no matching request or only a partial attempt
```

**Kết luận:** Reactive **overall timeout** bị tiêu ở pool waiting; không phải server “read timeout 3s”. Kiểm pool pending, timeout operator location, event-loop health, cancellation và connection reuse. Đặt `Mono.timeout` ngoài `retryWhen` khác với đặt trong từng attempt.

**Hậu kiểm:** đo total p99, pending acquire, no zombie tasks, event-loop not blocked và số requests tới backend; không tăng responseTimeout như một cách chữa việc queue dài.

## 31. Case study D — OkHttp `callTimeout` bao gồm redirects và retry

**Bối cảnh:** OkHttp client có `connectTimeout=1s`, `readTimeout=2s`, `callTimeout=4s`. Request GET ban đầu nhận redirect từ `api.lab.test` sang vùng khác, DNS/TLS cho vùng mới chậm và call tổng hết 4s.

```text
DNS/connect origin A:  600ms
HTTP 302 redirect:     200ms
DNS/connect origin B: 1100ms
Server response B:    1500ms
Body consume:          800ms
Sum (illustrative):   4200ms > callTimeout 4000ms
```

**Kết luận:** một call gồm **nhiều chặng và route/redirect**, không phải mỗi connect được 4s. OkHttp EventListener/duration + redirect chain và final remote IP phân biệt vấn đề. `retryOnConnectionFailure` (nếu bật) có thể thêm attempts nhưng vẫn chịu call deadline.

**Hậu kiểm:** giảm redirect không cần thiết, tối ưu backend hoặc budget theo SLO, giữ TLS verification và giới hạn attempts; không chỉ thay connect timeout 1s→10s.

## 32. Case study E — RestTemplate bean thực dùng Apache, config Simple factory bị bỏ qua

**Bối cảnh:** Developer thêm `SimpleClientHttpRequestFactory#setReadTimeout(3000)` vào một bean `RestTemplate` mới, nhưng ứng dụng gọi qua bean có `HttpComponentsClientHttpRequestFactory` và Apache HC5 `responseTimeout=30s`. Trong production request chạy lâu hơn dự kiến.

**Bằng chứng phân biệt:**

```text
Application injected RestTemplate:
  requestFactory=HttpComponentsClientHttpRequestFactory
  underlying client=Apache HttpClient 5
  effective response timeout=30s

Newly configured but unused bean:
  SimpleClientHttpRequestFactory readTimeout=3s

Log:
  app call duration > 3s, no client timeout at 3s
```

**Kết luận:** cấu hình **không gắn vào transport đang dùng**, chứ không phải JVM “bỏ qua timeout” hay firewall có lỗi. Kiểm DI bean wiring, active profiles, named clients và actual request factory. **Hậu kiểm:** test có kiểm soát backend delayed-response, effective timeout theo version, rollback/scope giữa clients, tránh sửa shared bean ngoài chủ đích.

## 33. Case study F — HikariCP 30 giây là pool timeout, không phải Postgres socket timeout

**Bối cảnh:** Application nhận lỗi `HikariPool - Connection is not available, request timed out after 30000ms`. Một kiểm tra `nc db:5432` trả TCP connect tốt; network team được yêu cầu mở firewall.

```text
Hikari maximumPoolSize=10
Hikari connectionTimeout=30000ms
Active connections=10
Idle connections=0
Pending callers=75
DB queries:
  long-running transaction waiting on row lock
No new TCP SYN for the 75 pending requests
```

**Kết luận:** lỗi trực tiếp là không mượn được connection trong 30 giây; **root cause sâu** có thể là transaction/lock giữ cả 10 connections. Cần thread dump, app spans, pool active/pending/usage duration, pg_stat_activity/lock metrics do DBA cung cấp và transaction logs.

**Hành động:** sửa query/lock/transaction policy hoặc giới hạn concurrency; không tăng Hikari connectionTimeout lên 5 phút hoặc poolSize lên 500 một cách mù quáng. Hậu kiểm CPU/DB locks, pool acquisitions và HTTP latency.

## 34. Case study G — Copy timeout PostgreSQL sang MySQL sai đơn vị

**Bối cảnh:** Migrating service JDBC từ PostgreSQL sang MySQL. Property `connectTimeout=3` được copy nguyên sang Connector/J; connection burst giờ cao điểm ném connect timeout gần tức thì.

| Driver | Property | Đơn vị phổ biến | Hệ quả của literal `3` |
|---|---|---|---|
| PostgreSQL pgJDBC | `connectTimeout=3` | Seconds | TCP connect budget ~3s |
| MySQL Connector/J | `connectTimeout=3` | Milliseconds | TCP connect budget ~3ms |

**Kết luận:** đổi driver nhưng giữ **numeric literal không đơn vị**, dẫn tới timeout cực ngắn nếu property thực sự được áp. Cần xác nhận driver class/version/JDBC URL effective và compare packet/elapsed, không chỉ ước lượng. **Không** copy literal `socketTimeout=5` sang MySQL: có thể biến 5 giây thành 5 ms.

**Hậu kiểm:** dùng values đúng đơn vị theo driver docs, xác minh connect latency p99, login/TLS và datasource pool; tránh chấp nhận timeouts lớn vô hạn để che network instability.

## 35. Case study H — JDBC COMMIT có thể thành công dù client nhận socket timeout

**Bối cảnh:** Java mở transaction thanh toán, commit rồi chờ acknowledgment. Network connection bị cắt sau khi DB commit; driver ném `SQLException`/I/O exception. Một retry interceptor tự động chạy lại toàn hàm và ghi payment lần hai.

```text
Attempt 1:
  BEGIN
  INSERT payment id=p-123
  COMMIT   -> server persisted successfully
  ACK lost -> Java I/O timeout

Attempt 2 (automatic retry):
  INSERT new payment id=p-124
  COMMIT   -> duplicate business action
```

**Điểm mấu chốt:** trạng thái operation từ góc nhìn client là **ambiguous**, không phải “chưa thành công”. Retry theo exception mà không có idempotency khiến duplicate side effect.

**Hướng xử lý:** idempotency key ổn định qua retries, unique constraint, reconciliation API, transaction/outbox design. Không retry write khi không biết server commit status. Hậu kiểm chính xác **một kết quả nghiệp vụ**, kể cả lúc cưỡng bức mất response trong lab được phép.

## 36. Case study I — gRPC `DEADLINE_EXCEEDED` do parent chỉ còn 200ms

**Bối cảnh:** Service A nhận RPC deadline 1s; mất 800ms trong local queue/DB trước khi gọi service B. B stub có `withDeadlineAfter(5s)`, nhưng deadline được propagate/inherited thành **200ms remaining** cho downstream.

```text
A incoming deadline:       1000ms
A waits queue/DB:           800ms
A -> B remaining budget:    200ms
B normal p99 latency:       350ms
RPC status:                 DEADLINE_EXCEEDED
B receives request:         yes, may still be processing after client expires
```

**Không kết luận:** network TCP timeout 200ms hay B cần tăng deadline 5s→30s. Cần end-to-end trace, context deadline, B server arrival/finish và cancellation handling. Thời hạn caller trên cùng call **có thể chi phối** timeout riêng trong stub.

**Hậu kiểm:** giảm queue/work tại A, dự trữ downstream budget, ngắt abandoned work, giữ caller SLO và không phát sinh duplicate effects.

## 37. Case study J — gRPC `UNAVAILABLE` bị retry nhiều tầng

**Bối cảnh:** Một gRPC `GetPayment` read-only có explicit gRPC service-config retry 3 attempts. Java service còn wrap một retry interceptor 3 attempts; sidecar proxy cũng retry 2 attempts cho upstream unavailable. Khi backend down, metric logical traffic 200 RPS nhưng backend attempts spikes.

```text
Logical business calls:         200 / second
App-level attempts:              up to 3
gRPC retry attempts per call:     up to 3 including first
Mesh attempts per upstream call:  up to 2

Theoretical multiplier: 3 * 3 * 2 = 18
Potential backend attempts: up to 3600/s (before budgets/circuit breaks)
```

Con số là **upper-bound minh họa**, không phải observed RPS; transparent retries, cancellation, circuit breakers, throttling và deadlines có thể giảm. **Root cause hệ thống có thể chuyển từ backend unavailable sang retry storm** gây bão hòa connection/CPU.

**Hành động:** chọn một tầng retry có ownership/visibility, giới hạn attempts/backoff+jitter, giảm tải khi backend unhealthy, không retry write RPC vô điều kiện. Hậu kiểm attempt/logical ratio, backend CPU/queue, request p99 và recovery behavior.

## 38. Case study K — LB idle timeout làm reused HTTP socket hỏng

**Bối cảnh:** Java HTTP client reuse keep-alive socket đã idle 90 giây; LB ở giữa đã đóng state sau 60 giây. Request kế tiếp gặp RST/EOF ngay lúc gửi/đọc, nhưng request mới qua fresh connection hoạt động.

| Dữ kiện | Quan sát |
|---|---|
| DNS/TCP new connections | Kết nối mới tới backend thành công |
| Failed requests | Chỉ trên reused idle connections |
| LB idle timeout | 60s theo config được owner xác nhận |
| Client pool keep-alive reuse | Có socket idle >60s |
| Packet trace | RST/FIN/EOF khi dùng lại socket cũ |
| Retry | GET có thể khôi phục; POST cần idempotency |

**Kết luận phù hợp:** mismatch giữa **client pool reuse/keepalive và LB idle state**, không phải firewall deny mọi TCP connection. Cần ghép connection age, LB logs, server close semantics và source reuse state. Không sửa bằng cách bật retry mọi POST hoặc đặt connect timeout dài; owner xét idle eviction, keepalive/ping policy, connection health và balanced timeout budgets.

## 39. Case study L — JVM DNS cache giữ IP backend cũ sau failover

**Bối cảnh:** DNS của `api.lab.test` đã chuyển từ `192.0.2.10` sang `192.0.2.11`. `dig` từ bastion thấy IP mới; một số Java Pods tiếp tục kết nối IP cũ bị timeout, trong khi Pods vừa restart hoạt động.

```text
Bastion DNS:
  api.lab.test -> 192.0.2.11

Affected Java process:
  cached resolution -> 192.0.2.10
  tries TCP -> SYN timeout

New Java process:
  resolves -> 192.0.2.11
  TCP/TLS/HTTP 200
```

**Kết luận:** có cơ sở nghi **Java/resolver caching stale** nếu đo được remote IP thực, DNS cache behavior, TTL/security properties và thời điểm failover. Chỉ thấy `dig` mới không xác nhận JVM cũng resolve mới. Custom Netty/JDK resolver và `networkaddress.cache.ttl` có semantics/version khác.

**Hành động:** owner xem DNS TTL, lifecycle connections/client pools, resolver settings và failover design. Không tự set TTL=0 toàn fleet làm DNS QPS đột biến. Hậu kiểm remote IP selection, request errors và resolver load.

## 40. Case study M — TLS trust lỗi nhưng HTTP retry che exception gốc

**Bối cảnh:** Downstream HTTPS rotate intermediate CA. Java TLS trust store chưa trust chain mới; một HTTP library trả `SSLHandshakeException: PKIX path building failed`, nhưng outer retry layer lặp 5 lần rồi ném generic “request timeout”.

```text
Attempt 1: TCP handshake OK -> TLS certificate verify failed
Attempt 2: TCP handshake OK -> TLS verify failed
...
Attempt 5: same SSLHandshakeException
Outer TimeLimiter: total 10s -> generic TimeoutException
```

**Kết luận:** TLS certificate/trust-chain mismatch là lỗi gốc có tính **deterministic**; retry không làm CA trusted. Log final exception generic phải được ghép nested causes **từng attempt**. Không dùng `trustAll`/`HostnameVerifier always true` hay `curl -k` để tuyên bố khắc phục.

**Hậu kiểm:** verify peer cert/SNI/SAN/cert validity từ đúng JVM/truststore theo quyền, không có TLS handshake retries thừa, business call thành công và nguồn chưa được trust vẫn bị từ chối.

## 41. Case study N — JDBC query timeout khác TCP socket read timeout

**Bối cảnh:** PostgreSQL query bị row lock 12 giây. Java `Statement.setQueryTimeout(3)`, pgJDBC `socketTimeout=30`. Caller nhận SQLSTATE `57014` sau khoảng 3 giây (driver gửi query cancellation hoặc DB timeout policy), còn TCP connection vẫn có thể hoạt động.

```text
TCP:
  Established to PostgreSQL :5432

DB:
  Query waiting for lock
  Driver cancel / server query timeout at ~3s
  SQLSTATE 57014

JDBC socketTimeout=30s:
  Not the timer that caused this 3s query cancellation
```

**Kết luận:** SQL statement/lock budget, không phải TCP connect/read outage. Kiểm DB `pg_stat_activity`, lock wait, statement_timeout và driver cancellation semantics theo DBA; không tăng Hikari pool hoặc mở SG. Khi cancel fails, driver/network may still be unhealthy, nên kiểm connection validation/transaction state sau exception.

## 42. Case study O — Tăng timeout làm nghẽn threads và pool sâu hơn

**Bối cảnh:** Java HTTP server có 200 worker threads. Downstream p99 tăng từ 500ms lên 8s; team tăng read timeout 2s→30s, giữ retry 3 attempts và pool max 30. Sau thay đổi, incoming requests pending tăng, JVM memory và active connections cao hơn, nhiều requests của upstream bị 504.

| Chỉ số | Trước | Sau tăng timeout |
|---|---:|---:|
| Downstream service latency p99 | 8s | 8s (chưa sửa gốc) |
| Java worker occupied duration | ~2s mỗi failed call | Có thể lên ~30s |
| Pool pending | Vừa phải | Rất cao |
| App throughput | Giảm | Giảm sâu hơn |
| End-to-end errors | Timeout nhanh | Gateway 504 + queue exhaustion |

Các số chỉ minh họa logic, **không phải dữ liệu đo thật**. **Nguyên nhân vận hành có thể là overload/queue**, không phải cần timeout lớn hơn. Thu throughput, queue, active/pending pool, downstream saturation, retry ratio và timeout stage; áp backpressure/circuit breaking/limits theo owner, ưu tiên sửa bottleneck. Hậu kiểm giảm p99/error và không tạo retry storm, không chỉ “ít SocketTimeoutException hơn”.

















## 43. Ba mươi ngộ nhận phải tránh khi kiểm timeout và retry Java

1. **“Connect timeout 1 giây nghĩa toàn request tối đa 1 giây.”** Nó thường chỉ giới hạn tạo connection mới.
2. **“Không thấy SYN nghĩa request không lỗi.”** Caller có thể chờ pool, reuse socket hoặc capture sai interface.
3. **“Socket read timeout 3 giây nghĩa toàn download tối đa 3 giây.”** Một số stacks đo từng lần đọc hoặc idle gap.
4. **“Tăng connect timeout sẽ sửa read timeout.”** Đó là hai chặng khác nhau.
5. **“HTTP 504 và Java HttpTimeoutException là một.”** 504 là HTTP response từ responder; exception có thể không có response.
6. **“HTTP 403 chứng minh firewall chặn TCP.”** Có HTTP responder, cần xem AuthZ/WAF/app.
7. **“RestTemplate luôn dùng cùng request factory.”** Bean/DI và underlying transport thực mới quyết định.
8. **“Apache HttpClient 4/5 và Reactor Netty có read timeout giống nhau.”** APIs/semantics và phiên bản khác.
9. **“Feign luôn tự retry IOException.”** Feign core, Spring Cloud OpenFeign và Retryer bean khác nhau.
10. **“Hikari connectionTimeout là TCP connect timeout.”** Nó là chờ lấy connection từ pool.
11. **“Hikari maxLifetime=30 phút giới hạn SQL query 30 phút.”** Đây là tuổi pooled connection.
12. **“Pool lớn hơn chắc giảm mọi timeout.”** Pool quá lớn có thể quá tải DB và tăng lock contention.
13. **“Mỗi Connection.close() gửi TCP FIN.”** Pool thường trả connection logical về pool.
14. **“JDBC connectTimeout=3 luôn là 3 giây.”** pgJDBC và MySQL Connector/J dùng đơn vị khác.
15. **“Statement.setQueryTimeout(3) luôn cắt socket hard-stop đúng 3s.”** Cancellation/driver/DB khác nhau.
16. **“Transaction timeout giống socket timeout.”** Transaction và network là các tầng khác.
17. **“SQLSTATE 08 nghĩa server chưa commit, cứ retry INSERT.”** Commit outcome có thể ambiguous.
18. **“SQLSTATE 40001 cho phép replay side effects ngoài DB.”** External side effects cần idempotency riêng.
19. **“Client timeout nghĩa server chắc chắn chưa nhận request.”** Server có thể đã commit nhưng response mất.
20. **“Ba lần retry nghĩa ba attempts tổng.”** `maxRetries` và `maxAttempts` có ý nghĩa khác.
21. **“Retry POST/payment an toàn sau timeout.”** Cần idempotency key hoặc reconciliation.
22. **“Backoff không cần jitter.”** Nhiều clients không jitter dễ thundering herd.
23. **“Retry app và retry mesh không ảnh hưởng nhau.”** Chúng nhân attempts và tiêu chung budget.
24. **“gRPC DEADLINE_EXCEEDED chứng minh TCP connect timeout.”** Deadline có thể hết do queue/server.
25. **“gRPC UNAVAILABLE nghĩa retry mọi RPC đều safe.”** Method semantics/commit outcome mới quyết định.
26. **“waitForReady tự bảo đảm RPC hoàn tất.”** Nó có thể chờ, vẫn cần deadline.
27. **“gRPC keepalive là request deadline.”** Keepalive khác thời hạn business RPC.
28. **“dig trên bastion thấy IP mới thì JVM hết DNS cache cũ.”** Resolver/cache/source khác.
29. **“TLS trust lỗi cứ tắt hostname verification cho nhanh.”** Che lỗi và tạo rủi ro bảo mật.
30. **“Ít SocketTimeoutException hơn nghĩa khách hàng ổn hơn.”** Tăng timer có thể tăng queue, 504 và duplicate writes.

## 44. Hai mươi lăm bài luyện tập kèm đáp án

**Bài 1.** JDK HttpClient có `connectTimeout=1s` và `HttpRequest.timeout=3s`. Reused socket, request fail sau 3s. Tăng connectTimeout lên 10s có giúp không?

*Đáp án:* Không có cơ sở; connect timer chỉ liên quan connection mới, request đã reuse. Kiểm request/response timing và server processing.

**Bài 2.** `HttpConnectTimeoutException` và `HttpTimeoutException` khác nhau ở đâu?

*Đáp án:* HttpConnectTimeoutException liên quan connect và kế thừa HttpTimeoutException; lỗi request timeout chung không tự là connect failure.

**Bài 3.** Apache HC4 có `connectionRequestTimeout=1000`, `connectTimeout=1500`, `socketTimeout=3000`. Timer nào kiểm pool lease?

*Đáp án:* `connectionRequestTimeout`; không phải TCP connect hoặc tổng call duration.

**Bài 4.** Apache HC5 pool leased=max, pending=70, không có SYN mới. Điều tra gì trước?

*Đáp án:* Pool acquisition/slow response/leaks và release response body; không mở firewall.

**Bài 5.** OkHttp `readTimeout=2s`, `callTimeout=5s`; backend gửi chunk mỗi 1s trong 7s. Có thể fail tổng 5s?

*Đáp án:* Có, nếu callTimeout của bản đang dùng bao gồm body consumption; read operations riêng chưa chắc quá 2s.

**Bài 6.** WebClient `source.timeout(2s).retry(2)` có bảo đảm tổng 2s không?

*Đáp án:* Không. Timeout trước retry có thể áp cho mỗi resubscription, nhiều attempts cộng thời gian; cần outer deadline.

**Bài 7.** `source.retry(2).timeout(4s)` khác gì so với bài 6?

*Đáp án:* Timeout ngoài có thể giới hạn pipeline retry tổng, tùy signal/stream semantics. Vẫn cần idempotency và backoff.

**Bài 8.** RestTemplate Simple factory timeout 3s được tạo nhưng app bean dùng HttpComponents factory timeout 30s. Root cause?

*Đáp án:* Cấu hình không áp vào request factory thực; kiểm bean wiring/runtime client.

**Bài 9.** PostgreSQL `connectTimeout=3` và MySQL `connectTimeout=3` có cùng thời hạn?

*Đáp án:* Không. pgJDBC thường seconds, Connector/J thường milliseconds; kiểm driver/version.

**Bài 10.** Hikari `Connection is not available, request timed out after 30000ms` chứng minh TCP timeout 30s?

*Đáp án:* Không. Đó là pool lease timeout; kiểm active/idle/pending và driver connection creation.

**Bài 11.** Hikari `maxLifetime=1800000` là gì?

*Đáp án:* Tuổi tối đa pooled connection theo chính sách lifecycle, không phải query timeout.

**Bài 12.** `Statement.setQueryTimeout(2)`, JDBC `socketTimeout=30`, query bị cancel sau 2s. Mâu thuẫn?

*Đáp án:* Không. SQL query cancel timer và socket read timeout khác nhau.

**Bài 13.** PostgreSQL SQLSTATE `57014` thường báo điều gì?

*Đáp án:* Query canceled, có thể do statement timeout/user/driver cancel; không tự kết luận network firewall.

**Bài 14.** Một transaction ghi đã COMMIT, response mất, JDBC ném IOException. Retry raw INSERT có an toàn không?

*Đáp án:* Không. Commit outcome từ client ambiguous; cần idempotency/reconciliation và unique business key.

**Bài 15.** SQLSTATE `40001` thường có thể retry ở phạm vi nào?

*Đáp án:* **Whole transaction** đã rollback khi business-safe, với bounded attempts và kiểm side effects ngoài DB.

**Bài 16.** gRPC `DEADLINE_EXCEEDED` sau 200ms dù stub đặt 5s, parent còn 200ms. Điều nào ưu tiên?

*Đáp án:* Deadline propagation/remaining budget và queue ở upstream; không mặc định network connect timeout.

**Bài 17.** `withWaitForReady()` có thay `withDeadlineAfter(...)` không?

*Đáp án:* Không. waitForReady có thể xếp chờ khi channel chưa sẵn; vẫn cần deadline để giới hạn tài nguyên.

**Bài 18.** gRPC service-config `maxAttempts=3` và application retries 3 attempts. Tổng lý thuyết ở backend tối đa bao nhiêu nếu không có tầng khác?

*Đáp án:* Tới 9 attempts cho một logical call, trước khi xét throttle, cancellation, deadlines và các giới hạn khác.

**Bài 19.** gRPC `UNAVAILABLE` của một lệnh CreatePayment có tự đủ điều kiện retry?

*Đáp án:* Không. Phải bảo đảm idempotency key/operation semantics và kiểm khả năng server đã ghi trước khi mất response.

**Bài 20.** `dig` trên bastion trả IP mới, JVM vẫn mở kết nối IP cũ. Giả thuyết?

*Đáp án:* Java/custom resolver DNS cache stale, reused connection hoặc proxy cache; cần remote IP thực, cache TTL và runtime context.

**Bài 21.** Java exception `SSLHandshakeException: PKIX path building failed`; tăng read timeout 3→30s là fix?

*Đáp án:* Không. Cần trust chain/issuer/active JVM truststore/SNI/SAN và đúng TLS hop.

**Bài 22.** Client socket reuse bị RST sau 90s idle, LB timeout 60s, fresh connection tốt. Điều tra?

*Đáp án:* Mismatch pool idle/reuse vs LB idle state, keepalive/eviction/retry safe. Không khẳng định mọi TCP bị firewall chặn.

**Bài 23.** Reactive `Mono.timeout` xảy ra lúc pool pending=100, không có outbound SYN. Bị timeout ở đâu?

*Đáp án:* Có thể là caller tổng deadline trong pool acquisition/queue; cần event timeline, pool metrics và cancellation.

**Bài 24.** HTTP caller timeout 2s nhưng JDBC SQL còn chạy 30s. Rủi ro và phép đo?

*Đáp án:* Orphaned/zombie work giữ DB connection, pool pending tăng; đo cancellation propagation, DB active query, connection release và queue.

**Bài 25.** Sau khi tăng read timeout 2s→30s, p99 người dùng xấu hơn và 504 tăng. Kết luận trước tiên?

*Đáp án:* Có thể tăng queue/thread/pool occupancy gây overload. Xem toàn pipeline và retry amplification; không tăng timer thêm mà chưa có root-cause evidence.

### 44.1. Bài tổng hợp: ba timeout tên giống nhau

```text
HTTP client pool lease: 1000ms
TCP connect:            1500ms
HTTP response timeout:  3000ms
Application budget:     2500ms
Backend processing:     5000ms
```

*Hỏi:* Nếu caller chờ pool 800ms, kết nối reused, backend cần 5s, lỗi xuất hiện đầu tiên có thể đến từ đâu?

*Đáp án:* Nếu application budget 2,5s thực được áp cho toàn call, nó có thể hết trước response timeout 3s và backend 5s. Không đủ dữ liệu để chắc loại exception; cần biết timer implementation và vị trí đặt. `connectTimeout` không tham gia khi reuse.

### 44.2. Bài tổng hợp: retry payment mà response bị mất

Một service dùng gRPC `CreatePayment`, network reset sau server commit; status client `UNAVAILABLE`. Application gắn retry 3 attempts, không có idempotency key. Có thể trả lời “retry giúp tăng availability” không?

*Đáp án:* Không. Server có thể đã commit, retry tạo duplicate payment. Tạm ngăn replay tự động của write chưa idempotent, truy lại trạng thái bằng business identifier, thiết kế idempotency key và reconciliation; dùng retry bounded cho operations được chứng minh safe.


## 45. Mẫu biên bản sự cố timeout và retry có thể tái kiểm

Bảng sau dùng **số liệu giả lập** để dạy cách lập luận; không phải kết quả từ một hệ thống Java production cụ thể. Phải ghi **mã lỗi thực**, nơi đồng hồ bắt đầu/kết thúc, cách xác định underlying library và liệu server đã thực thi business operation hay chưa.

| Trường cần điền | Ví dụ tình huống |
|---|---|
| Incident ID / owner | `INC-JAVA-NET-011`, Checkout + Platform + DB |
| Thời gian/UTC | `2026-12-08T03:10:15Z` đến `03:20:00Z` |
| Source/JVM | Pod `checkout-abc`, Java 21 LTS, namespace `shop` |
| HTTP client | Spring `WebClient` + Reactor Netty, version xác nhận ở artifact |
| JDBC | HikariCP + PostgreSQL JDBC, phiên bản đã ghi |
| gRPC | `grpc-java` qua Netty channel, method và version cụ thể |
| Business operation | `GET /orders/123`; read-only |
| Remote route | `orders.shop.svc.cluster.local:8080` → endpoint Pod được chọn |
| DNS/remote IP | A/AAAA từ process source, remote IP thực khi fail |
| Client timeout | `Mono.timeout(2s)` ở ngoài request publisher |
| HTTP transport config | Reactor Netty responseTimeout 3s; connectTimeout 1.5s |
| Pool config | Max 50, pendingAcquireTimeout 1s |
| Hikari config downstream | MaxPoolSize 20, connectionTimeout 2s |
| Error | `java.util.concurrent.TimeoutException` từ outer Reactor operator |
| Cause chain | Không có ConnectException/SSLHandshakeException trong attempt này |
| Client timeline | Pending 1.8s, channel borrow hoàn tất 1.8s; timeout 2.0s |
| Attempts | 1 attempt; không có gRPC/HTTP proxy retry cho request này |
| TCP packet trace | Không có new SYN vì connection reused hoặc caller chưa gửi |
| Server access logs | Không có request ID tại backend trong cửa sổ kiểm |
| Source pool metrics | Pending tăng mạnh, active=max và idle=0 |
| Server metrics | Bình thường với traffic đã nhận, chưa kết luận lỗi network |
| Quan sát | Caller hết total reactive budget trong lúc đợi pool |
| Giả thuyết đã giảm ưu tiên | Route/firewall/TLS, vì không có connect attempt tương ứng |
| Root cause theo phạm vi đo | Client-side connection acquisition/queue pressure |
| Còn thiếu | Chưa phân loại nguồn giữ 50 connections, có thể slow upstream/leak |
| Proposed change | Owner kiểm release body, concurrency/backpressure và downstream p99 |
| Security constraint | Không log bearer token, không tắt TLS verification |
| Rollback | Thay đổi giới hạn nhỏ, rollback khi p99/5xx xấu hơn |
| Hậu kiểm | Acquisition latency, total p99, retries, no duplicate writes |

### 45.1. Một kết luận có bằng chứng phù hợp

> Trong cửa sổ 03:10–03:20Z, Pod `checkout-abc` chạy Spring WebClient/Reactor Netty nhận `TimeoutException` gần 2 giây, trùng với `Mono.timeout(2s)` được đặt ngoài downstream call. Pool pending lên 80, active connections đạt mức 50, idle=0; attempt trace cho thấy phần lớn thời gian được tiêu trước khi có response headers, và backend không ghi nhận request ID của một số calls. Đối chứng trên connection đã sẵn có tới cùng downstream vẫn hoạt động. **Đối với các calls đã kiểm, dấu hiệu phù hợp client-side pool acquisition/queue pressure hơn là DNS/TCP connect timeout**. Chưa đủ dữ liệu xác định vì sao 50 connections bị giữ lâu; cần kiểm response body lifecycle, slow consumers, downstream p99 và cancellation. Không đề xuất tăng connect/read timeout hoặc retry trước khi có bằng chứng.

Nếu chỉ biết “TimeoutException sau 2 giây” mà **không có pool metrics/traces/remote endpoint**, phải ghi “**chưa xác định chặng**” và liệt kê dữ kiện cần lấy, không tự tạo kết luận về pool.

### 45.2. Biên bản cho JDBC có thể commit ambiguous

> Java gửi transaction thanh toán và nhận I/O error khi chờ COMMIT response. Database server logs cho thấy transaction identifier đã commit, nhưng caller chưa nhận acknowledgment. **Không retry create-payment một cách không idempotent**; application cần xác minh trạng thái bằng idempotency key/unique business ID trước khi quyết định tiếp. Bằng chứng cần bao gồm DB transaction ID, write-ahead log/transaction state theo owner và correlated trace ID (không chứa số tài khoản/thẻ hay SQL secrets).

Một “test lại cùng câu INSERT” trên production có thể ghi thêm dữ liệu thật; không dùng nó làm phép thử kết nối.

### 45.3. Mẫu để gửi cho chủ dịch vụ và nhóm mạng

```text
INCIDENT_ID:          <id>
TIME_UTC:            <event time range and clock sync>
SOURCE:              <pod/process/JDK version/namespace>
BUSINESS_OPERATION:  <method/path/RPC/SQL class; redacted>
CLIENT_LIBRARY:      <JDK/HC4/HC5/OkHttp/WebClient/JDBC driver/grpc-java>
CLIENT_VERSION:      <dependency and runtime class>
CONNECTOR_FACTORY:   <Spring request factory / HTTP transport / DB pool>
DESTINATION:         <FQDN, resolved IP, port, IPv4/IPv6, proxy hop>
TIMEOUTS:            <property name=value UNIT and scope>
RETRIES:             <library/middleware owners, max attempts, jitter>
TOTAL_BUDGET:        <deadline inherited + remaining budget>
ATTEMPT_TIMELINE:    <queue, pool, DNS, connect, TLS, write, TTFB, body>
ERROR:               <exception FQCN, nested cause, HTTP/gRPC/SQL code>
SOURCE_NETWORK:      <route/socket state, trace, PCAP refs if permitted>
POOL_METRICS:        <leased/idle/pending; acquisition p99>
DESTINATION_LOG:     <request ID and actual operation outcome>
SECURITY_POLICY:     <TLS/authn/authz requirements>
OBSERVATION:         <facts vs inferences>
UNCERTAINTY:         <what was not captured>
PROPOSED_CHANGE:     <owner, approval, rollback>
REGRESSION:          <latency/errors/attempts and business idempotency>
```

**Bảo mật:** không gửi nguyên headers Authorization/Cookie, DB passwords, pool credentials, bearer/JWT, PII, payment payload, truststore private keys hay thread/heap dump chứa secrets tới ticket chung. Thu dữ liệu đúng scope/retention, có thể che IP/hostname nội bộ khi gửi ngoài doanh nghiệp nhưng vẫn giữ quan hệ source/dest/5-tuple trong hệ thống kiểm soát.

### 45.4. Ma trận hồi quy khi thay timeout/retry

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Logical call thành công trên fast backend | Không tăng p50/p99 do config mới |
| Slow-but-allowed backend | Timeout/response phù hợp SLO, không treo resources |
| Completely unavailable upstream | Retry bounded, circuit/backoff hoạt động, không storm |
| Failure before request is sent | Có thể retry nếu safe và budget cho phép |
| Response lost after server commit | Không có duplicate business operation |
| DNS A/AAAA đổi endpoint | Resolution/reconnect đúng, không flood resolver |
| TLS cert/trust lỗi cố định | Không retry vô ích, không bỏ verify |
| HTTP 429/503 | Tôn trọng policy, Retry-After khi phù hợp, không vượt budget |
| JDBC pool saturated | Pending và acquisition latency đo được, không tăng quá tải DB |
| DB lock/deadlock | Query/transaction cancellation và retry whole transaction nếu safe |
| gRPC DEADLINE_EXCEEDED | Cả parent/child deadlines, cancellation cleanup đúng |
| Service mesh + Java retries | Attempts/logical request được kiểm soát |
| Source not permitted | Firewall/NetworkPolicy/AuthZ vẫn chặn theo thiết kế |
| Rollout/rollback | Metrics ở replicas cũ/mới phân biệt, rollback đã thử theo quy trình |

## 46. Checklist cuối bài và tổng kết

- [ ] Chốt **logical operation, source/JVM, destination hostname/IP, port, protocol, UTC và trace ID** trước khi thay config.
- [ ] Xác nhận runtime **JDK, HTTP/JDBC/gRPC libraries và versions**, Spring RequestFactory/connector, pool/driver thật.
- [ ] Ghi **effective value + unit + scope** cho từng timeout và nguồn override/config/Bean.
- [ ] Phân biệt **pool acquisition** với DNS, TCP connect, TLS handshake và response read.
- [ ] Phân biệt **per-read/response timeout** với **end-to-end request/call deadline**.
- [ ] Xác minh connection **new hay reused**, HTTP/1.1 hay HTTP/2 multiplex, proxy/LB/mesh route.
- [ ] Không tự quy một `HttpTimeoutException` là TCP timeout khi không có SYN/timing.
- [ ] Đọc **nested exception causes**, HTTP status, gRPC status, SQLSTATE và DB server code đúng lớp.
- [ ] Trên JDK HttpClient, đã tách `HttpClient.connectTimeout` và `HttpRequest.timeout`.
- [ ] Với Apache HC4/HC5, đã tách `connectionRequestTimeout`, `connectTimeout`, `socketTimeout/responseTimeout` theo version.
- [ ] Với OkHttp, đã kiểm `callTimeout`, `readTimeout`, `writeTimeout`, `connectTimeout` và internal retry behavior.
- [ ] Với RestTemplate, đã kiểm **factory bean thực** và underlying transport, không chỉ config một Bean không được inject.
- [ ] Với WebClient, đã kiểm Reactor Netty `pendingAcquireTimeout`, TCP connect, `responseTimeout` và vị trí `Mono.timeout/retryWhen`.
- [ ] Với Feign/Resilience4j, đã kiểm retry/time limiter/circuit/bulkhead owners và feature flags/beans.
- [ ] Kiểm DNS từ **chính process/source**, Java cache/security properties và remote IP thực theo A/AAAA.
- [ ] Tách HTTPS origin/proxy/mesh TLS hop và certificate SAN/SNI/trust khi SSLException.
- [ ] Trên HikariCP, đã đo active/idle/pending, acquisition latency, usage duration, validation/connect errors.
- [ ] Với pgJDBC/MySQL, đã kiểm **đơn vị seconds vs milliseconds** trước khi copy connection properties.
- [ ] Với JDBC, đã phân biệt statement timeout, driver socketTimeout, networkTimeout, transaction/DB lock timeout.
- [ ] Với SQL write, đã phân loại **commit outcome unknown** và bảo đảm idempotency trước khi retry.
- [ ] Với gRPC, đã đo inherited/remaining deadline, channel connectivity, `waitForReady`, per-method retry config.
- [ ] Không retry mọi `UNAVAILABLE`, `DEADLINE_EXCEEDED`, HTTP 5xx hoặc SQL connection error khi operation có side effects.
- [ ] Đã ghi attempts cả trong thư viện, service mesh, LB, interceptors và app để tránh **retry amplification**.
- [ ] Retry có max attempts, backoff, jitter, budget, cancellation cleanup và guard chống overload.
- [ ] Đã đối chiếu server request IDs/DB transaction outcome, không suy timeout nghĩa server chưa xử lý.
- [ ] Khi không có SYN mới, đã xem pool queue/HTTP2 reuse trước khi đổ lỗi network.
- [ ] Nếu packet TCP tốt nhưng TLS/HTTP/SQL lỗi, đã chuyển đúng tầng điều tra.
- [ ] Nếu bật debug logs, PCAP, jcmd/JFR, đã có quyền và giới hạn dữ liệu/overhead/retention.
- [ ] Không ghi private keys, tokens, passwords, SQL sensitive payload hoặc request body vào log.
- [ ] Đã định lượng **p95/p99, retries/logical call, queue, pool, DB load và user-facing SLO**.
- [ ] Không tăng timeout hoặc max pool chỉ để giảm số exception mà không đánh giá throughput/backpressure.
- [ ] Biên bản có **quan sát → giả thuyết → bằng chứng → kết luận có giới hạn → change owner/rollback**.
- [ ] Sau thay đổi, đã kiểm fast/slow backend, unavailable upstream, TLS reject, timeout budget, nguồn bị cấm, không duplicate writes và no retry storm.

### Ghi nhớ

**Không tồn tại một giá trị “Java timeout” áp dụng cho mọi HTTP client, JDBC và gRPC.** Cùng từ `connectionTimeout` có thể nghĩa **chờ pool** trong HikariCP, **TCP connect** trong HTTP client/driver, với các **đơn vị và phạm vi khác nhau**. `readTimeout` không nhất thiết là thời gian tổng của call. gRPC dùng **deadline** và có thể kế thừa ngân sách còn lại từ parent. Retry là một luồng xử lý mới có thể sinh tác dụng phụ, chứ không phải cách “kéo dài timeout” miễn phí.

Quy trình chẩn đoán đáng tin là **định danh thư viện/version/Bean đang chạy → ghi timeout/retry hiệu lực và đơn vị → đo từng chặng pool, DNS, TCP, TLS, write/read, backend → ghép logs/traces/PCAP → chứng minh outcome phía server → chỉnh budget/retry theo idempotency và SLO → hậu kiểm latency, tải, bảo mật và không ghi trùng**. Không thay cấu hình mạng hay timeout theo phỏng đoán khi chưa xác định được **đồng hồ nào hết trước và request thực đã tới đâu**.

