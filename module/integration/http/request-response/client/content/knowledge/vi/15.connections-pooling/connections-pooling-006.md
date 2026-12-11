# Keep-alive, idle timeout, time-to-live và máy chủ đóng kết nối

## 1. Bối cảnh: tại sao một kết nối đã hoạt động tốt lại thất bại ở request kế tiếp?

Bài thuộc chương **Kết nối và pool** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Trong ứng dụng tích hợp dịch vụ, HTTP client phải chọn URI, method, header, xử lý phản hồi và xác thực, đồng thời kiểm soát **timeout, retry và vòng đời kết nối** để hoạt động ổn định trước những thay đổi của mạng và upstream.

Giả sử dịch vụ Orders dùng một HTTP client có connection pool để gọi Inventory API. Request thứ nhất trả 200 nhanh chóng. 40 giây sau, client lấy lại cùng một TCP connection để gửi request thứ hai nhưng gặp `Connection reset` hoặc `NoHttpResponseException`. Server không nhất thiết đã bị sự cố: có thể **server, reverse proxy, load balancer hoặc firewall đã chủ động đóng kết nối nhàn rỗi** trong lúc client còn giữ nó trong pool.

Để giải thích tình huống đó cần tách bốn khái niệm:

- **Keep-alive / persistent connection:** cho phép tái sử dụng một kết nối cho nhiều HTTP exchanges.
- **Idle timeout:** thời gian một connection *không được sử dụng* trước khi một phía có thể đóng nó.
- **Time-to-live (TTL) / max life time:** tuổi thọ tối đa của connection, thường tính từ lúc tạo, **không được gia hạn chỉ vì connection vừa phục vụ một request**.
- **Server closes connection:** server hoặc hop trung gian có quyền chấm dứt TCP/TLS connection, bất kể client muốn tái sử dụng bao lâu.

Sau bài này, bạn có thể phân biệt các timeout, hiểu trạng thái connection trong pool, cấu hình Apache HttpClient 5 và Reactor Netty phù hợp, nhận biết giới hạn của JDK HttpClient, thiết kế retry an toàn và kiểm thử tình huống kết nối bị đóng giữa hai request.

**Phạm vi:** HTTP/1.1, những khác biệt cơ bản của HTTP/2, Java 17+, Spring Framework/Spring Boot tương thích với Apache HttpClient 5 và Reactor Netty. Tên API cấu hình phụ thuộc phiên bản cụ thể; mã bên dưới chủ yếu minh họa các API phổ biến của Apache HttpClient 5.x và Reactor Netty 1.x.

## 2. Vòng đời một HTTP connection

Khi HTTP/1.1 dùng persistent connections và request/response có ranh giới body xác định, một TCP connection có thể phục vụ **nhiều HTTP requests lần lượt**. Một connection trong pool có trạng thái đại khái:

```mermaid
stateDiagram-v2
    [*] --> Connecting: Mở TCP/TLS mới
    Connecting --> Leased: Kết nối thành công
    Leased --> Idle: Response hoàn tất và release
    Idle --> Leased: Mượn lại cho request kế tiếp
    Idle --> Closed: Idle eviction / TTL / peer đóng
    Leased --> Closed: I/O error / peer đóng / không tái sử dụng
    Connecting --> Closed: Connect/TLS failure
    Closed --> [*]
```

Trong thực tế, một pool có thể đồng thời có:

| Trạng thái/chỉ số | Ý nghĩa |
|---|---|
| **Leased / active** | Connection đang được một exchange sử dụng, hoặc đang phục vụ stream tùy transport. |
| **Available / idle** | Connection đã trả về pool và có thể được cấp lại nếu còn hợp lệ. |
| **Pending** | Request đang chờ có connection rảnh hoặc có chỗ mở connection mới. |
| **Expired / evicted / closed** | Connection bị loại do tuổi thọ, nhàn rỗi, lỗi hoặc chính sách quản lý. |

Khi nhiều request cùng tới upstream, **connection pool** giúp giảm số lần mở TCP/TLS mới nhưng cũng trở thành tài nguyên phải giới hạn. Một pool có 20 connections và upstream phản hồi rất chậm có thể khiến request thứ 21 phải chờ, rồi hết `connection request timeout` dù server chưa hề trả HTTP 503.

### 2.1. Keep-alive không phải kết nối vĩnh viễn

HTTP/1.1 mặc định hỗ trợ persistent connections nếu các bên có thể xác định ranh giới thông điệp và không yêu cầu đóng kết nối. Đối với giao tiếp HTTP/1.1:

- `Connection: close` thông báo connection sẽ không được giữ lại cho các HTTP exchanges tiếp theo.
- `Connection: keep-alive` thường không cần thiết trong HTTP/1.1; có thể xuất hiện trong một số cấu hình/cơ chế tương thích, không phải lệnh đảm bảo server giữ socket mở mãi.
- `Keep-Alive: timeout=...` là thông tin gợi ý ở một số triển khai HTTP/1.x; **không phải hợp đồng bảo đảm** rằng mọi proxy/client/server sẽ dùng đúng giá trị đó.
- Khi body không thể được đóng khung độc lập và phải dựa vào việc đóng connection để xác định kết thúc, connection đó không thể tái sử dụng như một response có `Content-Length` hoặc chunked framing hợp lệ.

Một connection có thể bị đóng ngay sau một response dù request đã thành công. Điều này hoàn toàn khác với HTTP status 500.

### 2.2. HTTP/2 không dùng cùng mô hình header

HTTP/2 thường **multiplex nhiều streams trên một TCP/TLS connection**. Vì vậy không thể suy từ “20 connections” thành “chỉ tối đa 20 HTTP/2 requests đồng thời” theo cách của Classic HTTP/1.1. Concurrency còn chịu giới hạn concurrent streams và transport.

Trong HTTP/2:

- `Connection` và các hop-by-hop headers thuộc kiểu HTTP/1.1 không được dùng để điều khiển persistence theo cùng cách.
- Một server có thể gửi **GOAWAY** để thông báo không nhận streams mới trên connection đó. Client có thể mở connection mới cho các yêu cầu tiếp theo.
- Một stream HTTP/2 có thể bị reset mà không nhất thiết phải đóng toàn bộ TCP connection.
- Server/proxy vẫn có chính sách idle timeout, max connection age và graceful shutdown.

Bài này dùng Apache HttpClient 5 **Classic** làm ví dụ HTTP/1.1 chủ đạo. Với WebClient/Reactor Netty, behavior còn tùy cấu hình HTTP version và connector. Không sao chép các giả định về số sockets hoặc `Connection: close` của HTTP/1.1 sang HTTP/2.

### 2.3. TCP keepalive khác HTTP keep-alive

**TCP `SO_KEEPALIVE`** là chức năng mức kernel để thăm dò kết nối TCP lâu không hoạt động, thường dùng khoảng thời gian hệ điều hành kiểm soát. Nó **không phải**:

- HTTP persistent connection policy;
- TTL của HTTP connection pool;
- request/read timeout;
- heartbeat nghiệp vụ;
- bảo đảm phát hiện dead socket nhanh theo SLA của ứng dụng.

Ngay cả khi bật TCP keepalive, khoảng probe mặc định của OS có thể dài hơn nhiều so với SLO 1–5 giây của HTTP call. Để giảm lỗi stale connection, phải dùng **quản lý idle/max lifetime của HTTP client và timeout đúng tầng**. TCP keepalive chỉ là một tín hiệu bổ trợ khi phù hợp.

## 3. Idle timeout: ai đếm thời gian nhàn rỗi?

Có **nhiều idle timeout độc lập** trên một đường HTTP. Ví dụ đường đi có thể là:

```mermaid
flowchart LR
    C[HTTP Client / Pool] --> P[Corporate proxy]
    P --> L[Load Balancer]
    L --> G[API Gateway]
    G --> S[Upstream server]
```

Mỗi hop có thể có chính sách riêng. Một connection TCP từ client tới load balancer **không nhất thiết là cùng connection** từ load balancer tới backend; từng phía có thể có pool và timer khác nhau.

| Timer | Bên kiểm soát | Mốc thường tính | Kết quả khi hết hạn |
|---|---|---|---|
| **Client pool max idle time** | HTTP client/connection manager | Từ lúc connection trở thành idle trong pool | Client loại connection rảnh; request sau dùng connection khác. |
| **Server keep-alive idle timeout** | HTTP server | Từ khi exchange trước hoàn tất và không có request mới | Server đóng connection idle, thường một cách có trật tự. |
| **Proxy/LB idle timeout** | Một hop trung gian | Theo mức hoạt động mà hop theo dõi, có thể khác mỗi chiều | Đóng socket hoặc xóa state; đôi khi không thông báo rõ cho client. |
| **TCP/network idle timeout** | NAT/firewall/network infrastructure | Từ gói tin cuối được quan sát theo quy tắc thiết bị | State bị loại; một socket phía client có thể trở thành half-open. |
| **Streaming/read inactivity timeout** | HTTP transport | Theo thời gian không nhận dữ liệu hoặc các giai đoạn I/O | Request đang thực thi có thể thất bại; **khác** pool idle. |

**Điểm phân biệt:** Một connection đang chuyển response body chậm vẫn có thể là **leased/active** trong pool. Pool `maxIdleTime` không phải công cụ để giới hạn thời gian của một request đang chạy; nó thường áp dụng khi connection *rảnh* hoặc được kiểm tra để tái sử dụng.

### 3.1. Ví dụ cụ thể: server đóng trước client

Giả sử server có idle timeout 30 giây và client giữ connection rảnh tối đa 90 giây:

```text
t=0s    GET /inventory trả 200, connection quay lại client pool
t=30s   Server thấy connection idle quá lâu và đóng
t=40s   Client mượn connection cũ, tưởng có thể reuse
        -> Có thể gặp EOF/connection reset, hoặc pool phát hiện và mở mới
```

Không phải mọi request lúc `t=40s` đều thất bại. Nếu client đã đọc được FIN, kiểm tra stale connection hoặc loại socket hỏng trước khi dùng, nó có thể **mở connection mới và thành công**. Sự cố thường phụ thuộc race condition giữa server đóng socket và client mượn lại.

Một chiến lược giảm rủi ro là đặt **max idle time của client ngắn hơn thời gian idle thấp nhất trên đường đi**, có khoảng đệm cho clock/scheduling/jitter. Ví dụ nếu biết upstream/proxy idle khoảng 60 giây, có thể bắt đầu đánh giá mức 20–30 giây cho client. Đây là giá trị **để thử và đo**, không phải chuẩn bắt buộc cho mọi môi trường.

### 3.2. Nếu server đóng sau khi client đã gửi request?

Có hai trường hợp quan trọng:

1. **Graceful close sau response:** Server trả HTTP response đầy đủ, gửi `Connection: close` (đối với HTTP/1.1) hoặc đóng sau khi truyền xong. Client nhận kết quả hợp lệ nhưng không được dùng lại connection.
2. **Close/reset giữa exchange:** Server/proxy đóng khi đang nhận request hoặc đang gửi response body. Client có thể nhận EOF, `SocketException`, `Connection reset`, `NoHttpResponseException` hoặc exception được framework bọc lại.

Ở trường hợp 2, response đã bắt đầu không có nghĩa body đã đọc đầy đủ. Với upload/POST, **không nhận được response không chứng minh request chưa có tác dụng phụ**. Cần idempotency hoặc đối soát trước khi retry.

## 4. Time-to-live (TTL): tuổi thọ tuyệt đối khác idle

**Connection TTL** (còn gọi `maxLifeTime` trong một số thư viện) thường giới hạn thời gian tồn tại của một connection tính từ lúc nó được tạo. Mỗi lần connection phục vụ một request thành công **không đặt lại đồng hồ TTL**.

Giả sử client được cấu hình:

- `maxIdleTime = 30s`;
- `maxLifeTime = 120s`.

| Thời điểm | Trạng thái | Kết luận |
|---|---|---|
| `t=0s` | Tạo connection và phục vụ request đầu | Tuổi thọ = 0. |
| `t=20s` | Request kết thúc, connection được release | Bắt đầu đếm idle từ lần release đó. |
| `t=45s` | Mượn lại sau 25 giây idle | Còn dưới maxIdle 30s và age 45s dưới TTL 120s. |
| `t=50s` | Trả connection về pool | Idle timer lại tính từ `t=50s`; **TTL vẫn tính từ `t=0s`**. |
| `t=85s` | Connection rảnh 35 giây | Quá maxIdle; nên bị loại trước khi reuse. |
| `t=125s` | Một connection giả định vẫn được sử dụng đều, không bao giờ idle quá 30 giây | Đã quá TTL 120s; không nên cấp lại theo chính sách tuổi thọ của pool. |

**Lưu ý:** Tùy implementation, TTL/max idle được kiểm tra khi **lease/release** hoặc bởi background eviction, không nhất thiết đóng socket chính xác ở giây 120. Một connection đang phục vụ request dài có thể tiếp tục cho đến khi exchange hoàn tất, rồi bị đóng khi release. Không dựa vào TTL như timer cưỡng chế hủy một request active.

### 4.1. Vì sao cần TTL khi đã có idle timeout?

Idle timeout chỉ phát hiện socket rảnh. Một connection có request liên tục và gần như không bao giờ nhàn rỗi có thể sống rất lâu. TTL giúp:

- Làm mới connection để giảm phụ thuộc vào socket lâu tuổi, khi chính sách vận hành yêu cầu.
- Cho phép các kết nối mới sử dụng kết quả DNS mới theo thời gian — **không bảo đảm DNS cache sẽ tự được refresh ngay**.
- Giảm khả năng client tiếp tục giữ connection tới backend cũ sau thay đổi hạ tầng, cùng với rollout/draining đúng cách.
- Giới hạn tuổi của một số trạng thái transport, tùy cách TLS/session/proxy hoạt động.

Đánh đổi: TTL quá thấp gây churn connection, thêm TCP/TLS handshake, tăng CPU/latency và có thể khiến nhiều pod cùng mở socket mới. TTL quá dài có thể trì hoãn khả năng thích nghi với thay đổi endpoint. Cần đo trước và sau khi chỉnh, không chọn “nhỏ nhất có thể” một cách máy móc.

### 4.2. Keep-alive duration của server khác TTL của client

Server cũng có thể có **max connection age**, số request tối đa trên connection hoặc chính sách recycle khác. Server không có nghĩa vụ giữ TCP connection đến hết TTL của client. Client TTL là giới hạn do phía client đặt; đó **không phải một lời hứa** từ đối tác.

Với HTTP/2, server có thể dùng GOAWAY/graceful drain để thay connection cũ, và client sẽ mở connection khác. Với HTTP/1.1, response `Connection: close` có thể phát tín hiệu server không cho reuse sau lần đó.

## 5. Stale connection, FIN, RST và race condition

Khi phía server đóng connection, client có thể quan sát được hoặc không tùy thời điểm:

```mermaid
sequenceDiagram
    participant C as Client pool
    participant N as TCP / network
    participant S as Server
    C->>S: GET /a
    S-->>C: 200 OK
    Note over C,S: Connection đang idle
    S-->>N: FIN (đóng có trật tự)
    N-->>C: FIN có thể đến trước khi reuse
    alt Client phát hiện đã đóng
        C->>C: Loại connection, tạo socket mới
    else Race khi client vừa mượn lại socket cũ
        C->>N: GET /b trên connection tưởng còn sống
        N-->>C: EOF / RST / lỗi I/O
    end
```

**FIN** thường thể hiện một phía đã kết thúc hướng truyền dữ liệu có trật tự. **RST** biểu thị reset TCP, có thể xuất hiện khi socket/state không còn hợp lệ hoặc thiết bị trung gian reset. Trong thực tế còn tình huống **silent drop**: NAT/firewall xóa mapping nhưng không gửi FIN/RST tới client. Khi đó socket phía client có thể vẫn trông như còn mở cho đến lần I/O tiếp theo và bị timeout.

### 5.1. Stale validation giảm xác suất, không xóa mọi race

Một số HTTP client/pool hỗ trợ **validate after inactivity**: nếu connection đã idle đủ lâu, kiểm tra xem connection có còn hợp lệ trước khi cấp lại. Điều này hữu ích khi server thường đóng socket idle.

Nhưng kiểm tra thành công **không đảm bảo** server sẽ không đóng ngay sau đó; vẫn có race giữa bước validation và bước gửi request. Vì vậy kiến trúc production cần kết hợp:

1. Client max idle phù hợp với server/proxy.
2. Validate-after-inactivity khi transport hỗ trợ.
3. TTL/eviction phù hợp và quản lý shutdown.
4. Connect/read/deadline timeout.
5. Retry có giới hạn **chỉ cho request an toàn**, với idempotency cho thao tác có side effect.

Không gọi mỗi lần connection reset là “lỗi load balancer” nếu chưa phân biệt server close bình thường, stale reuse, TLS, DNS và pool contention.

### 5.2. Graceful shutdown ở server cần phối hợp với client

Khi một backend instance chuẩn bị tắt:

- Ngừng nhận request mới theo readiness/discovery hoặc drain policy.
- Cho các request đang xử lý thời gian hoàn tất trong ngân sách shutdown.
- Thông báo không tái sử dụng connection khi giao thức hỗ trợ (ví dụ `Connection: close` cho HTTP/1.1, `GOAWAY` cho HTTP/2).
- Đóng socket khi phù hợp; không giữ connection vô hạn chỉ vì client còn mở.
- Client tiếp nhận sự kiện đóng và dùng connection khác cho các request tiếp theo.

Đây là trách nhiệm **hai phía**: client cấu hình pool tốt không thay thế được graceful draining của server, ingress và registry.

## 6. Các timeout nhìn giống nhau nhưng bảo vệ giai đoạn khác nhau

| Loại | Bắt đầu đếm khi nào? | Tác động khi hết hạn | Không dùng để làm gì |
|---|---|---|---|
| Connection acquire / pool lease timeout | Request đang chờ mượn connection | Lời gọi thất bại vì không mượn được connection kịp | Không đo server read timeout. |
| Connect timeout | Mở kết nối mới | Thất bại khi kết nối chưa thiết lập được theo giới hạn | Không bao phủ toàn bộ DNS, TLS, body và retry trong mọi transport. |
| Response/read timeout | Chờ phản hồi hoặc I/O theo semantics thư viện | Request đang chạy có thể thất bại | Không bảo đảm deadline tổng cho mọi chunk/attempt. |
| **Pool maxIdleTime** | Connection đã trở thành idle trong pool | Connection rảnh bị loại/không tái sử dụng | Không hủy một HTTP request active đã dùng connection. |
| **Connection TTL/maxLifeTime** | Connection được tạo | Connection quá tuổi bị loại theo chính sách pool | Không phải `readTimeout` hoặc deadline business. |
| Server/proxy idle timeout | Hop phía server/proxy không thấy hoạt động | Đóng socket/mapping | Client không điều khiển được chỉ bằng request timeout. |
| Deadline nghiệp vụ | Bắt đầu một operation | Dừng toàn bộ operation nếu không hoàn thành kịp | Không tự tồn tại chỉ nhờ đặt ba timeout ở client. |

**Ví dụ:** Một request đi qua pool wait 1 giây, connect/TLS 1 giây, response 2 giây rồi retry 2 lần có thể vượt 8 giây dù `readTimeout` chỉ 3 giây cho từng giai đoạn. Nếu SLA tổng là 4 giây, tầng nghiệp vụ phải áp dụng deadline 4 giây bao gồm cả queue, backoff và xử lý body.

**Không nhầm `idleTimeout` của network với tốc độ body:** Một server có thể gửi các chunk nhỏ đều đặn để giữ kết nối active rất lâu. Pool idle timeout không phát hiện loại slow response này. Cần response timeout và deadline end-to-end.

## 7. Cấu hình Apache HttpClient 5 Classic với idle eviction và TTL

Đây là lựa chọn thực tế khi ứng dụng Spring `RestClient` hoặc `RestTemplate` dùng **`HttpComponentsClientHttpRequestFactory`**. Apache HttpClient 5 Classic cung cấp các cấu hình rõ ràng cho pool, connection lifetime, validate-after-inactivity và eviction.

Ví dụ Spring Boot 3.x, Java 17+ và phiên bản Apache HttpClient 5.x tương thích:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class InventoryHttpClientConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient inventoryApacheClient() {
        ConnectionConfig connectionConfig = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(2))
                .setTimeToLive(TimeValue.ofMinutes(5))
                .setValidateAfterInactivity(TimeValue.ofSeconds(2))
                .build();

        var pool = PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(connectionConfig)
                .build();

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(1))
                .setResponseTimeout(Timeout.ofSeconds(5))
                .build();

        return HttpClients.custom()
                .setConnectionManager(pool)
                .setDefaultRequestConfig(requestConfig)
                .evictExpiredConnections()
                .evictIdleConnections(TimeValue.ofSeconds(25))
                .disableAutomaticRetries()
                .disableRedirectHandling()
                .build();
    }

    @Bean
    RestClient inventoryRestClient(
            RestClient.Builder bootBuilder,
            CloseableHttpClient inventoryApacheClient) {

        var factory = new HttpComponentsClientHttpRequestFactory(
                inventoryApacheClient);

        return bootBuilder
                .baseUrl("https://inventory.example.com")
                .requestFactory(factory)
                .build();
    }
}
```

**Đọc từng dòng quan trọng:**

- `setTimeToLive(5m)` trong `ConnectionConfig` giới hạn tuổi connection theo chính sách Apache; sử dụng liên tục không làm trẻ lại connection cũ.
- `setValidateAfterInactivity(2s)` giúp pool kiểm tra một connection sau một khoảng không hoạt động trước khi dùng lại, tùy implementation/phiên bản.
- `evictExpiredConnections()` và `evictIdleConnections(25s)` kích hoạt dọn những connection đã hết hạn hoặc idle quá lâu; với connection manager không shared, builder Apache có thể quản lý eviction worker trong vòng đời client. **Phải đóng client** để giải phóng worker/socket.
- `setConnectionRequestTimeout(1s)` giới hạn đợi connection từ pool; không đồng nghĩa server chậm 1 giây.
- `setConnectTimeout(2s)` dành cho mở connection mới; `setResponseTimeout(5s)` dành cho phản hồi/I/O theo semantics Apache.
- `setMaxConnTotal(80)`, `setMaxConnPerRoute(20)` bảo vệ số connections; **không thay thế concurrency limit** ở tầng ứng dụng.
- `disableAutomaticRetries()` được chọn để một tầng nghiệp vụ chịu trách nhiệm retry. Nếu bật lại retry nội bộ, phải đếm mọi attempt thực tế, tránh nhân số lần thử với Spring Retry/Resilience4j.
- `disableRedirectHandling()` giúp kiểm soát chặt việc gửi credential khi response yêu cầu chuyển sang host khác.

**Cảnh báo phiên bản:** `ConnectionConfig` và `PoolingHttpClientConnectionManagerBuilder` thuộc nhánh Apache HttpClient 5. Tên/khả năng của API TLS và eviction có thể thay đổi giữa các bản 5.x. Kiểm tra bản đã khóa; không nhập nhằng với package `org.apache.http.*` của Apache HttpClient 4.x.

### 7.1. Idle eviction không hứa đóng socket chính xác ở giây 25

Eviction thực hiện theo chu kỳ/điểm kiểm tra và khi connection thực sự rảnh. Do đó:

- Một connection idle 26 giây **có thể** đã bị dọn hoặc bị loại khi mượn, nhưng không nên assert thời điểm socket close chính xác đến mili giây.
- Một request đang stream dữ liệu 30 giây không nên bị coi là pool idle chỉ vì `idle eviction = 25s`.
- Nếu connection manager được đánh dấu *shared* giữa nhiều Apache clients, trách nhiệm đóng manager và hoạt động eviction phải được cấu hình rõ, không để hai client cùng ngầm sở hữu.
- Các con số 25 giây / 5 phút chỉ là ví dụ: cần so với server keep-alive timeout, proxy/LB và mục tiêu reuse.

### 7.2. Không dùng pool để che lỗi response chưa được đóng

Với HTTP/1.1, pool chỉ tái sử dụng tốt khi response body được **tiêu thụ hoặc đóng** theo hợp đồng. Nếu code giữ `InputStream` mà không đọc/đóng, connection có thể bị giữ ở trạng thái leased đến khi hết tài nguyên.

Khi dùng Spring `RestClient`/`RestTemplate` dạng bình thường, Spring xử lý response theo pipeline của nó. Với response streaming hoặc low-level API, hãy đảm bảo close stream và cleanup file tạm trên nhánh HTTP 404, timeout, cancel, lỗi ghi đĩa — không coi idle eviction là biện pháp chữa response leak.

## 8. Cấu hình Reactor Netty cho Spring WebClient

Spring `WebClient` dùng `ClientHttpConnector`, **không** dùng `HttpComponentsClientHttpRequestFactory` Classic. Với Reactor Netty, `ConnectionProvider` có các cấu hình riêng cho **maxIdleTime** và **maxLifeTime**.

```java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration(proxyBeanMethods = false)
public class InventoryWebClientConfiguration {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider inventoryConnectionProvider() {
        return ConnectionProvider.builder("inventory-pool")
                .maxConnections(40)
                .pendingAcquireTimeout(Duration.ofSeconds(1))
                .maxIdleTime(Duration.ofSeconds(25))
                .maxLifeTime(Duration.ofMinutes(5))
                .evictInBackground(Duration.ofSeconds(15))
                .build();
    }

    @Bean
    WebClient inventoryWebClient(
            WebClient.Builder bootBuilder,
            ConnectionProvider inventoryConnectionProvider) {

        HttpClient nettyClient = HttpClient
                .create(inventoryConnectionProvider)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2000)
                .responseTimeout(Duration.ofSeconds(5));

        return bootBuilder
                .baseUrl("https://inventory.example.com")
                .clientConnector(
                        new ReactorClientHttpConnector(nettyClient))
                .build();
    }
}
```

| Cấu hình Reactor Netty | Vai trò |
|---|---|
| `maxConnections(40)` | Giới hạn số connections của pool theo chính sách provider; không mặc định giới hạn tổng các publisher đang chờ. |
| `pendingAcquireTimeout(1s)` | Giới hạn thời gian chờ lấy connection khi pool bận. |
| `maxIdleTime(25s)` | Giới hạn thời gian connection nằm idle trước khi được coi là không còn đủ điều kiện reuse. |
| `maxLifeTime(5m)` | Giới hạn tuổi connection từ lúc tạo, kể cả khi nó từng được dùng nhiều lần. |
| `evictInBackground(15s)` | Cấu hình quét pool định kỳ để loại những connection đủ điều kiện bị evict. |
| `CONNECT_TIMEOUT_MILLIS` | Timeout TCP connect cho kết nối mới. |
| `responseTimeout(5s)` | Timeout cho phản hồi/I/O theo Reactor Netty; không phải deadline tổng mọi retry. |

**Không đánh đồng `maxIdleTime` với thời gian tối đa của một `Flux`:** Stream đang hoạt động có thể phát dữ liệu liên tục; muốn giới hạn tổng download cần `timeout`/deadline nghiệp vụ và quản lý body/resource. Nếu downstream hủy publisher, connector sẽ cố gắng giải phóng exchange; socket có thể được tái sử dụng, đóng hoặc stream bị reset tùy thời điểm/giao thức.

**Tích hợp Boot:** Dùng builder do Boot cung cấp để giữ customizer/observation tương thích. Tuy nhiên `clientConnector(...)` tường minh có thể ghi đè connector mặc định, do đó cần xác minh TLS, proxy, mTLS, metrics và việc dùng tài nguyên được quản lý. Provider do ứng dụng tạo phải có lifecycle shutdown rõ ràng.

### 8.1. HTTP/2 cần hiểu giới hạn theo stream

Nếu connector thương lượng HTTP/2, một connection có thể phục vụ nhiều streams. `maxConnections` không tự mô tả tổng số concurrent requests. Đồng thời server có thể gửi GOAWAY hoặc reset stream theo chính sách. Khi sizing, cần đo số streams, connections thực, pending requests và throughput, không chỉ đếm socket như HTTP/1.1.

## 9. JDK HttpClient: tái sử dụng client, nhưng không giả định có mọi nút điều khiển pool

JDK `java.net.http.HttpClient` hỗ trợ connection reuse nội bộ. API công khai của JDK cung cấp connect timeout khi tạo client và timeout cho một request; **không có bộ cấu hình chuẩn tương đương đầy đủ với Apache `setValidateAfterInactivity`, TTL, idle eviction hoặc Reactor Netty `maxIdleTime`** trong public builder phổ biến.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(
            URI.create("https://inventory.example.com/stock/SKU-42"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() != 200) {
    throw new IOException(
            "Inventory returned HTTP " + response.statusCode());
}
```

Nên dùng **một `HttpClient` chia sẻ** cho nhiều requests thay vì khởi tạo client mới mỗi lần, để tận dụng connection reuse, TLS session và tài nguyên I/O. Đừng cố tự gửi `Connection: keep-alive` như một “lệnh bảo đảm pool sẽ reuse”; việc client cho phép/không cho phép header hop-by-hop và HTTP version còn phụ thuộc implementation.

Một số bản JDK có system properties hoặc hành vi nội bộ liên quan tới keep-alive, nhưng không nên xây thiết kế đa phiên bản dựa trên cấu hình không thuộc public API mà chưa có kiểm chứng. Nếu ứng dụng cần **TTL/maxIdle/validate/pool lease timeout tùy chỉnh sâu**, cân nhắc Apache HttpClient 5 hoặc một transport khác có API chính thức phù hợp.

### 9.1. Timeout của JDK và timeout vòng đời

`connectTimeout` không thay thế response timeout, không giới hạn số attempt retry của ứng dụng và có thể không áp dụng khi request dùng kết nối đã tồn tại. `HttpRequest.Builder.timeout` giới hạn request theo semantics JDK; với body streaming được trả ra và đọc tiếp, vẫn phải quản lý riêng việc tiêu thụ stream, đóng tài nguyên và deadline end-to-end.

Một `IOException` vì connection reset không phải HTTP 503. Với `send()`, `InterruptedException` là tín hiệu điều khiển hủy của thread gọi: truyền tiếp nếu API cho phép, hoặc restore interrupt flag bằng `Thread.currentThread().interrupt()` khi chuyển đổi lỗi; không retry một request sau khi đã nhận tín hiệu hủy.

## 10. Server, proxy và load balancer đóng kết nối: ai có quyền quyết định?

Giả sử mô hình triển khai:

```text
Service A --(pool A->LB)--> Load Balancer --(pool LB->B)--> Service B
```

Một request có thể liên quan **hai TCP connections độc lập**. Nếu B đóng kết nối idle tới LB, client A có thể không thấy socket của mình bị đóng ngay. Nếu LB đóng kết nối phía A, A có thể nhìn thấy EOF/RST ở lần reuse tiếp theo.

Các cấu hình vận hành thường gặp ở upstream/proxy gồm:

- **HTTP server keep-alive timeout**: server giữ connection sau response bao lâu khi idle.
- **Upstream keepalive/connection pooling**: proxy giữ socket tới backend bao lâu.
- **Listener/connection idle timeout** của load balancer.
- **Maximum connection age / maximum requests per connection** nếu hỗ trợ.
- **Read/write timeout** khi có một exchange đang hoạt động.
- **Graceful shutdown/drain timeout** khi instance bị đưa khỏi phục vụ.

Tên property của Tomcat, Jetty, Netty, Nginx, Envoy, cloud LB không hoàn toàn tương đương. Ví dụ tên `keepalive_timeout` ở một reverse proxy có thể điều khiển **phía client-facing**, trong khi pool upstream có cấu hình khác. Hãy xác định **hop và chiều kết nối** trước khi so sánh các giá trị.

### 10.1. Chọn max idle theo hop ngắn nhất

Nếu bạn biết:

- Load balancer phía client idle timeout: 60 giây.
- API gateway phía sau idle timeout: 45 giây.
- Server B idle timeout: 30 giây.

**Không tự động lấy 30 giây cho pool A** nếu kết nối A trực tiếp là kết nối tới LB và LB có cơ chế tách TCP connections. Thay vào đó, phải xác định **đường kết nối nào pool A thực sự đang giữ** và các hop có khả năng đóng chính socket đó. Giá trị 30 giây ở B ảnh hưởng chủ yếu tới pool LB→B nếu hai bên terminate TCP riêng.

Dẫu vậy, một LB có thể đóng kết nối client-facing vì trạng thái upstream hoặc chính sách riêng; do đó cách chắc chắn là **kiểm chứng** bằng packet capture/metrics/test môi trường, không suy từ sơ đồ khái niệm.

### 10.2. DNS và load balancing khi connection được giữ rất lâu

Một HTTP client có thể đã resolve DNS từ lúc mở connection. Khi DNS record thay đổi, **connection đang tồn tại vẫn tới socket/đích cũ**; chỉ các connection mới cần resolve lại theo policy. TTL của pool có thể thúc đẩy việc tạo connection mới, nhưng DNS cache của JVM/OS và load balancer vẫn có các timer riêng.

Nếu backend rollout bằng DNS thay đổi, hãy kết hợp graceful draining, connection lifetime hợp lý, DNS caching và readiness/health checks. Đừng giảm pool TTL xuống 1 giây rồi giả định mọi request sẽ ngay lập tức chuyển tới IP mới.

## 11. Retry khi server đóng kết nối: an toàn và không an toàn

### 11.1. GET có thể retry nhưng phải có giới hạn

Với GET đọc dữ liệu (không có side effect theo hợp đồng), nếu connection stale bị reset **trước khi nhận response**, một retry trên connection mới thường là lựa chọn khả thi. Nhưng vẫn cần:

1. Chỉ retry lỗi thuộc whitelist (một số connection reset/EOF/timeout, HTTP 429/503 tùy policy), **không retry mọi `Exception`**.
2. Giới hạn số attempts và tổng deadline; có backoff/jitter khi phù hợp.
3. Không retry sau cancellation/interrupt.
4. Ghi metric reason/attempt và số HTTP requests thực tế.
5. Không dùng retry để che một cấu hình idle timeout sai gây lỗi trên phần lớn request sau thời gian rảnh.

**Chú ý:** Thư viện HTTP có thể có retry **nội bộ** khi xác định một request là replayable. Không nên đồng thời bật nhiều tầng retry mà không nắm tổng số attempts.

### 11.2. POST/PUT có side effect không thể suy từ việc socket bị đóng

Ví dụ:

```mermaid
sequenceDiagram
    participant C as Payment client
    participant S as Payment server
    C->>S: POST /payments
    S->>S: Commit giao dịch
    S--xC: Socket đóng trước khi client nhận response
    Note over C: Không biết POST đã thành công hay chưa
    C->>S: Retry không có idempotency key
    S->>S: Có thể tạo giao dịch thứ hai
```

Nếu upstream đã commit nhưng client chỉ thấy `Connection reset`, retry có thể tạo trùng. Cần **idempotency key được server hỗ trợ**, trạng thái request bền vững hoặc cơ chế tra cứu/reconcile kết quả. Không vì “đổi sang connection mới” hoặc “đổi server instance” mà POST bỗng an toàn.

`PUT` được định nghĩa idempotent ở cấp semantics HTTP nhưng còn phụ thuộc cách ứng dụng triển khai và body có thể phát lại. Một upload từ `InputStream` chỉ đọc một lần có thể không thể retry sau lỗi, dù method là PUT. Xác thực hợp đồng API và khả năng tái tạo body trước khi quyết định.

### 11.3. Khi response body đang đọc dở

Một `200 OK` đã nhận headers nhưng socket bị đóng trước khi chuyển hết body không thể được coi là kết quả đầy đủ. Với JSON/CSV/file lớn:

- Phát hiện dữ liệu bị cắt ngắn bằng HTTP framing/decoder, checksum hoặc validation.
- Không công bố file `.part` như artifact hoàn chỉnh.
- Đóng stream và dọn file tạm khi lỗi/cancel.
- Nếu hỗ trợ download resume, phải dùng Range/ETag/If-Range đúng hợp đồng, không tự nối các phần từ nhiều version tài nguyên.

Khi dùng Spring `RestTemplate.execute` hoặc JDK `BodyHandlers.ofInputStream()`, chú ý lỗi có thể xảy ra **trong vòng đọc body**, không chỉ ở lệnh gửi request ban đầu.

## 12. Observability: nhận biết pool ổn, stale race hay upstream chậm

Những metric hữu ích:

| Metric/trace | Diễn giải |
|---|---|
| Pool leased, idle/available, pending | Phân biệt connection reuse và tắc nghẽn chờ pool. |
| Tổng connections created/closed/evicted nếu có | Nhận biết churn khi TTL/idle quá thấp. |
| Connection reuse rate / TCP/TLS handshake rate | Đo giá trị keep-alive và chi phí mở connection mới. |
| Connection request timeout | Request không mượn được connection kịp; khác response timeout. |
| Connect, TLS, read/response timeout | Định vị giai đoạn thất bại. |
| Connection reset, EOF, stale reuse, retry attempts | Phát hiện race giữa client reuse và server/proxy close. |
| Thời gian idle trước lần reuse thất bại | Gợi ý có ngưỡng đóng idle ổn định ở upstream. |
| Request latency p50/p95/p99 và throughput | Đo tác động của pool sizing, kết nối mới và retry. |
| HTTP status, method, endpoint template, upstream | Phân biệt HTTP 503 thực từ server và lỗi transport. |
| Số file/stream chưa đóng và unfinished downloads | Phát hiện response leak khiến pool leased tăng dần. |

**Cách đọc một vài mẫu hình:**

- **Leased cao + pending cao:** pool bão hòa hoặc requests đang giữ response lâu; kiểm tra upstream latency và stream leak.
- **Handshake rate rất cao + latency tăng:** maxIdle/TTL quá thấp hoặc server đóng socket quá thường xuyên.
- **Reset xảy ra chủ yếu sau 60–65 giây không có traffic:** nghi ngờ upstream/LB idle timeout khoảng đó, cần chứng minh bằng test và metric.
- **Reset xảy ra ngay cả khi đang chuyển body:** không chỉ là idle policy; xem lỗi upstream, gateway, mạng, load shedding và shutdown.
- **HTTP 503 tăng đồng thời với pending pool:** có thể có hai nguyên nhân độc lập; không gộp vào một loại lỗi.

Chỉ gắn các label cardinality thấp như upstream, HTTP method, route template, outcome. Không dùng raw request ID, URL chứa token, file path nhạy cảm hoặc từng IP:port thay đổi liên tục làm nhãn metric không giới hạn. Instance cụ thể có thể nằm trong trace/log có chính sách truy cập và retention phù hợp.

## 13. Kiểm thử local: server chủ động đóng connection sau response

Một ví dụ dễ tái hiện **graceful connection close** dùng JDK `HttpServer`. Server trả 200 và header `Connection: close` (HTTP/1.1), còn client thực hiện hai GET bằng cùng một `HttpClient`.

```java
import com.sun.net.httpserver.HttpServer;

import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

public final class ServerCloseDemo {

    public static void main(String[] args) throws Exception {
        AtomicInteger count = new AtomicInteger();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/ping", exchange -> {
            byte[] body = ("call-" + count.incrementAndGet())
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set("Content-Type", "text/plain");
            exchange.getResponseHeaders().set("Connection", "close");
            try {
                exchange.sendResponseHeaders(200, body.length);
                try (var out = exchange.getResponseBody()) {
                    out.write(body);
                }
            } finally {
                exchange.close();
            }
        });

        server.start();

        try {
            URI uri = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/ping");

            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .connectTimeout(Duration.ofSeconds(2))
                    .build();

            for (int i = 1; i <= 2; i++) {
                HttpRequest req = HttpRequest.newBuilder(uri)
                        .timeout(Duration.ofSeconds(3))
                        .GET()
                        .build();
                HttpResponse<String> response = client.send(
                        req, HttpResponse.BodyHandlers.ofString());

                if (response.statusCode() != 200
                        || !response.body().equals("call-" + i)) {
                    throw new AssertionError("Unexpected response");
                }
            }
            System.out.println("PASS: two successful calls");
        } finally {
            server.stop(0);
        }
    }
}
```

Điều test minh họa:

- Server có thể hoàn tất response rồi yêu cầu **không reuse connection**.
- Hai request vẫn có thể thành công vì HTTP client mở connection mới khi cần.
- **Không nên assert rằng client chắc chắn đã reuse cùng một socket**: server đã yêu cầu đóng, và JDK/HTTP transport tự quyết định mở socket khác.
- `Connection: close` là ví dụ **HTTP/1.1**; không dùng mẫu này để kiểm chứng HTTP/2.

Chương trình dùng module `jdk.httpserver` của JDK; với ứng dụng Java module hóa, cần khai báo yêu cầu module phù hợp. Đây là test cho **graceful close** chứ chưa phải test **silent idle timeout/stale connection race**.

### 13.1. Test stale idle connection cần máy chủ/proxy kiểm soát socket

Với lỗi chỉ xuất hiện khi socket bị đóng sau thời gian idle, test nên dùng MockWebServer, WireMock hỗ trợ fault injection, proxy thử nghiệm như Toxiproxy, hoặc một local TCP server cho phép đóng socket bất ngờ. Thiết kế:

1. Tạo một client/pool có cấu hình rõ ràng, gửi GET đầu để mở và release connection.
2. Cho test server/proxy chủ động đóng connection khi idle (graceful FIN hoặc forced reset), trong khi client vẫn có thể giữ socket rảnh.
3. Gửi GET thứ hai **sau thời gian idle định trước**.
4. Ghi nhận số TCP connections mới, response success/failure, exception/cause và số attempts thực nhận.
5. Lặp lại với client maxIdle ngắn hơn thời gian đóng của server; so sánh tỷ lệ stale reuse và handshake rate.
6. Thử đóng socket **ngay giữa lúc** client mượn lại: chứng minh chính sách retry idempotent, không đòi kết quả luôn giống nhau ở một race condition.

**Không dùng một `Thread.sleep(...)` rồi khẳng định chắc chắn sẽ có `Connection reset`.** Client có thể thấy FIN và loại connection trước khi reuse, hoặc HTTP library có cơ chế tự recovery cho GET. Để có test quyết định hơn, cần fault injection chính xác tại tầng socket/proxy và kiểm tra cả kết quả cuối lẫn số request upstream nhận.

### 13.2. Ma trận kiểm thử cần có cho production

| Tình huống | Kỳ vọng cần chứng minh |
|---|---|
| Gửi 100 GET liên tiếp tới cùng host | Có connection reuse khi được phép; handshake rate giảm. |
| Server gửi `Connection: close` sau response 200 | Request thành công nhưng socket không được giữ để reuse. |
| Server đóng idle trước client | Client phát hiện/stale check hoặc lỗi được xử lý theo policy; không retry vô hạn. |
| NAT/proxy silent drop | Request thất bại hoặc timeout có giới hạn; quan sát giai đoạn lỗi đúng. |
| Client maxIdle thấp hơn upstream idle | Tỷ lệ lỗi stale reuse giảm, đánh đổi thêm connection churn. |
| TTL ngắn nhưng requests tới liên tục | Connection được thay mới theo chính sách lifetime, không trở thành socket vĩnh cửu. |
| HTTP/2 GOAWAY hoặc stream reset | Client xử lý kết nối/stream đúng theo connector; không nhầm header HTTP/1.1. |
| Response file bị cắt giữa body | Không công bố file dở; xóa temp và giữ nguyên lỗi. |
| POST đã commit nhưng response mất | Không nhân đôi tác vụ nếu thiếu idempotency. |
| Pool per-route quá nhỏ so với concurrency | Pending/lease timeout được ghi nhận, không nhầm với HTTP 503. |
| Server graceful shutdown/rolling deployment | Request active có cơ hội hoàn tất; request mới tránh node đang drain. |
| TLS certificate/proxy cấu hình sai | Không tắt xác minh TLS chỉ để vượt test; báo lỗi transport rõ ràng. |
| Shutdown ứng dụng khi còn request | Pool/eviction worker/connection được giải phóng có kiểm soát. |

## 14. Chọn thông số ban đầu và đánh đổi

Một hệ thống thường phải cân bằng ba mục tiêu: **reuse hiệu quả**, **ít stale connection** và **không giữ tài nguyên quá lâu**.

Giả sử phép đo ở môi trường vận hành cho thấy load balancer đóng connection client-facing khoảng 60 giây idle, ứng dụng có nhiều requests ngắn theo burst:

| Thông số thí điểm | Giá trị minh họa | Vì sao chỉ là điểm bắt đầu |
|---|---|---|
| Client max idle | 20–30 giây | Ngắn hơn idle 60 giây đã đo, có đệm; đánh đổi handshake nhiều hơn. |
| Client TTL | 2–5 phút | Làm mới connection định kỳ; không đặt thấp hơn nhu cầu thực tế một cách máy móc. |
| Validate after inactivity (nếu hỗ trợ) | 1–5 giây | Giảm reuse socket stale; kiểm tra overhead/tính hiệu quả. |
| Max connections per route | Theo concurrency/SLO thực tế | Pool quá nhỏ gây pending, quá lớn có thể dồn tải sang upstream. |
| Connect/response timeout | Theo latency distribution của upstream | Không dùng một giá trị chung cho mọi endpoint/download. |
| Deadline toàn tác vụ | Theo SLO nghiệp vụ | Phải trừ cả pool wait, handshake, body và retry. |

**Không áp dụng các con số này khi chưa đo:** server/proxy idle timer có thể thấp hơn, cao hơn hoặc không cố định. Lưu lượng request, HTTP/2 multiplexing, proxy termination, số replicas và TLS handshake cost sẽ thay đổi điểm tối ưu.

Một nguyên tắc sizing thực tế: nếu throughput là 100 requests/giây và latency trung bình của một HTTP/1.1 call khoảng 200 ms, mức concurrent connections bận trung bình có thể xấp xỉ `100 × 0,2 = 20` theo quan hệ giữa throughput, latency và concurrency. Nhưng p99, burst, số route, thời gian đọc body và retries làm mức đỉnh cao hơn. Không dùng phép tính trung bình này làm cấu hình pool cuối cùng mà không load test.

## 15. Bài thực hành

**Bối cảnh:** Dịch vụ Payment Gateway gọi Inventory bằng Spring RestClient + Apache HttpClient 5. Đường đi qua cloud load balancer; kiểm tra mạng cho thấy LB thường đóng connection idle sau khoảng 45 giây. Ứng dụng có:

- 50 GET/giây khi cao điểm, nhưng có khoảng nghỉ giữa các burst.
- HTTP 503 thỉnh thoảng khi upstream quá tải.
- POST tạo reservation có tác dụng phụ.
- Deadline nghiệp vụ 3 giây cho GET; request file export có deadline khác.

Hãy thực hiện:

1. Giải thích vì sao request đầu sau một khoảng nghỉ có thể thất bại dù request trước thành công, và phân biệt FIN/RST/silent drop.
2. Cấu hình Apache pool có `maxConnTotal`, `maxConnPerRoute`, TTL, idle eviction, validate-after-inactivity, connection request timeout, connect timeout và response timeout. Không tạo client mới mỗi request.
3. Chọn client maxIdle để thử nghiệm **ngắn hơn** idle timeout của LB, sau đó load test để đo handshake rate, p95/p99, reset/EOF và số idle connections; điều chỉnh theo dữ liệu.
4. Viết network test với HTTP/1.1 `Connection: close`, kế tiếp fault-injection server/proxy chủ động reset connection idle mà không dựa vào timing mơ hồ.
5. Phân loại HTTP 503, no-response, connection reset, pool lease timeout và TLS handshake failure. Ghi log/correlation ID nhưng không ghi Authorization hoặc body chứa PII.
6. Đặt chính sách retry GET giới hạn bằng deadline 3 giây và backoff; không retry POST không có idempotency key được upstream hỗ trợ.
7. Thử đóng server trong rolling deployment; đảm bảo response đang bay được xử lý phù hợp và pool loại connection đã đóng.
8. Kiểm chứng không rò response streams/file tạm khi tải file lớn hoặc server reset giữa body.
9. So sánh phương án Apache Classic với WebClient/Reactor Netty và JDK HttpClient: API idle/TTL công khai khác nhau ra sao? Khi nào không nên phụ thuộc vào pool knobs nội bộ?

**Tiêu chí đạt:** Có phân biệt rõ idle và TTL; connection có thể bị server/proxy đóng trước thời gian client dự định; không dùng TTL thay request timeout; connection leak được phát hiện; retry chỉ khi an toàn, có hạn mức; số liệu test chứng minh thay đổi pool cải thiện vận hành mà không làm tăng connection churn quá mức.

## 16. Những sai lầm thường gặp

- **“HTTP/1.1 phải gửi `Connection: keep-alive` mới reuse được.”** Sai: persistent connection là hành vi thông thường của HTTP/1.1 trong điều kiện phù hợp; header không bảo đảm socket được giữ mãi.
- **“Bật TCP `SO_KEEPALIVE` là hết lỗi idle timeout.”** Sai: TCP keepalive và HTTP pool idle/TTL là những lớp khác nhau.
- **“Client TTL 5 phút nên server phải giữ socket 5 phút.”** Sai: server/proxy có quyền đóng sớm hơn.
- **“Idle eviction 30 giây sẽ hủy request tải file 60 giây.”** Sai: leased/active không đồng nghĩa idle trong pool.
- **“Validation thành công nên connection chắc chắn không reset.”** Sai: vẫn có race giữa validation, request và server close.
- **“Không có HTTP response nghĩa request chưa tới server.”** Sai, đặc biệt với POST đã commit.
- **“Retry mọi connection reset là an toàn.”** Sai: phải xét idempotency, request body có phát lại được không, deadline/cancellation.
- **“Pool nhỏ quá thì chỉ cần tăng maxConnections vô hạn.”** Sai: có thể dồn quá tải sang upstream và tăng số socket.
- **“Thêm `Connection: close` vào HTTP/2 để tránh stale.”** Sai: HTTP/2 không dùng header đó theo cách HTTP/1.1.
- **“Giữ response stream mở không ảnh hưởng pool.”** Sai: connection có thể bị giữ leased và gây cạn tài nguyên.
- **“Đổi DNS thì connection cũ lập tức tới IP mới.”** Sai: socket đang mở vẫn gắn với điểm đích đã kết nối.
- **“Chỉ test bằng mock Spring là đủ.”** Sai: mock transport không tạo TCP sockets, không chứng minh reuse, FIN/RST, TLS hay idle eviction.

## 17. Tổng kết và câu hỏi tự kiểm tra

- **HTTP keep-alive** giúp tái sử dụng connection, giảm TCP/TLS handshakes, nhưng không buộc server giữ socket mãi.
- **Pool idle timeout** đo thời gian connection rảnh; **TTL/maxLifeTime** đo tuổi connection kể từ khi tạo. Chúng không thay thế **read timeout** hoặc **deadline nghiệp vụ**.
- **Server/proxy/LB có thể đóng connection trước client**. FIN, RST, silent drop và race khi reuse có thể tạo lỗi I/O dù request trước đó thành công.
- **Apache HttpClient 5** và **Reactor Netty** có các cấu hình pool idle/TTL/eviction công khai; JDK `HttpClient` có API công khai khác, không nên giả định tương đương.
- Độ tin cậy không đến từ một timer duy nhất: cần pool sizing, đúng vòng đời response, timeout, retry an toàn, idempotency và kiểm thử socket thật.

**Câu hỏi tự kiểm tra:** Nếu server idle 30 giây còn client maxIdle 90 giây, request thứ hai ở giây 40 có nhất thiết lỗi không? Vì sao TTL 2 phút khác với idle timeout 30 giây khi liên tục có request? Vì sao một pool với idle eviction rất ngắn có thể làm p95 chậm hơn? HTTP/2 GOAWAY khác `Connection: close` của HTTP/1.1 thế nào? Nếu POST đã gửi xong nhưng connection reset trước response, vì sao phải đối soát hoặc dùng idempotency thay vì retry ngay?
