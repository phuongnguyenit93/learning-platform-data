# Tái sử dụng kết nối và phân biệt một request với một connection

Trong ứng dụng tích hợp dịch vụ, “gọi API một lần” không có nghĩa HTTP client phải mở một kết nối mạng mới. **Request là một lần trao đổi HTTP mang ý định thực hiện thao tác; connection là kênh truyền tải có thể phục vụ nhiều request.** Phân biệt đúng hai vòng đời giúp cấu hình JDK `HttpClient`, Spring `RestClient`/`WebClient`, timeout, retry và giới hạn kết nối hợp lý.

Bài thuộc chương **Vòng đời lời gọi**, hướng tới thiết kế HTTP client tin cậy khi tích hợp các hệ thống khác nhau. Các ví dụ dùng tên miền `.example` để minh họa, không phải địa chỉ có thể gọi thật.

## 1. Request khác connection như thế nào?

Một **HTTP request** bao gồm method, URI, headers và body (nếu có). Server trả lại response với status, headers và body. Request được xem là hoàn tất khi client nhận/xử lý được kết quả hoặc kết thúc do lỗi/hủy/timeout.

Một **connection** là kênh giao tiếp ở tầng vận chuyển mà client sử dụng để truyền request và nhận response. Với HTTP/1.1 và HTTP/2 thông thường, connection dựa trên TCP, thường có thêm TLS với HTTPS. HTTP/3 sử dụng QUIC trên UDP, nên không thể đồng nhất mọi HTTP connection với một TCP socket.

| Tiêu chí | HTTP request | Connection |
| --- | --- | --- |
| Đại diện cho | Một thao tác HTTP và phản hồi liên quan | Một kênh truyền dữ liệu giữa các bên |
| Vòng đời | Tạo → gửi → nhận/đọc response → hoàn tất | Thiết lập → hoạt động/rảnh → được tái sử dụng → đóng |
| Tài nguyên | Headers, body, bộ nhớ xử lý, deadline | Socket/QUIC state, TLS, buffer, file descriptor, slot pool |
| Số lượng | Có thể hàng nghìn request/phút | Có thể chỉ cần một số connection nếu reuse hoặc multiplex |
| Khi lỗi | Retry có thể tạo attempt mới | Kênh lỗi có thể bị loại; attempt mới dùng kênh khác |
| Phân tích | Method, URI, status, latency, request ID | Active/idle connection, thời gian chờ pool, handshake |

Còn một tầng ý nghĩa nữa: **logical call** là mục tiêu nghiệp vụ, ví dụ kiểm tra tồn kho một mã hàng. Mỗi lần gửi HTTP thực tế là một **attempt**. Khi client retry, một logical call có thể sinh nhiều attempt; mỗi attempt có thể dùng connection cũ hoặc connection mới. Redirect tự động cũng có thể làm phát sinh request tới URI khác.

Ví dụ: dịch vụ tồn kho nhận một GET; client timeout sau khi đã gửi dữ liệu và retry. Lập trình viên thấy một lần gọi phương thức Java nhưng phía server có thể đã nhận **hai request**. Lỗi timeout không chứng minh attempt đầu chưa được xử lý.

## 2. Một connection phục vụ nhiều request

### HTTP/1.1: kết nối liên tục (keep-alive)

HTTP/1.1 hỗ trợ persistent connection theo mặc định. Client gửi request, đọc response xong rồi có thể gửi request khác qua cùng connection khi cả hai đầu còn cho phép reuse.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as HTTP server
    Note over C,S: Một kết nối TCP/TLS
    C->>S: GET /products/A
    S-->>C: 200 + body
    Note over C,S: Kết nối vẫn mở và rảnh
    C->>S: GET /products/B
    S-->>C: 200 + body
    Note over C,S: Reuse hoặc đóng theo chính sách
```

Phần lớn HTTP client phổ biến không dựa vào HTTP/1.1 pipelining. Trong thiết kế capacity thông thường, một connection HTTP/1.1 xử lý một request đang chờ response tại một thời điểm; nhiều request đồng thời thường cần nhiều connection.

Không nên tự thêm `Connection: keep-alive` vào mọi request: HTTP/1.1 mặc định đã cho phép persistence. `Connection` là header đặc thù cho từng chặng và không được áp dụng kiểu đó cho HTTP/2/HTTP/3. Server, proxy hoặc client có quyền chủ động đóng khi idle, hết tuổi hoặc có lỗi, nên **keep-alive không phải lời hứa giữ socket mãi mãi**.

Để tái sử dụng, client phải xử lý hoặc giải phóng response body đúng cách. Nếu response chưa đọc hết và chưa đóng, connection có thể vẫn bận hoặc bị buộc đóng. Khi response được phân định bằng chính việc đóng connection, socket cũng không còn cho lần tiếp theo. Ngược lại, `Transfer-Encoding: chunked` trên HTTP/1.1 chỉ là một cách framing body, không đồng nghĩa phải đóng connection.

### HTTP/2: multiplex bằng các stream

HTTP/2 chia request và response thành các **stream** độc lập, cho phép nhiều stream đồng thời qua một connection. Các frame giữa các stream có thể xen kẽ, nên response thứ hai không nhất thiết phải chờ response thứ nhất kết thúc.

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server
    Note over C,S: Một connection, nhiều stream
    par Stream 1
        C->>S: GET /products/A
        S-->>C: Response A
    and Stream 3
        C->>S: GET /products/B
        S-->>C: Response B
    and Stream 5
        C->>S: GET /products/C
        S-->>C: Response C
    end
```

Multiplex không có nghĩa vô hạn request: số concurrent streams chịu giới hạn negotiated với peer, flow control, băng thông, tài nguyên server và các policy của client. HTTP/2 trên TCP vẫn chịu tác động của mất gói ở tầng TCP. HTTP/3 cũng multiplex nhưng dùng QUIC; cách cấu hình phụ thuộc client và phiên bản thư viện.

Do đó:

- Tạo **`HttpRequest` mới** không đồng nghĩa tạo socket mới.
- Reuse một **`HttpClient`** không bảo đảm chỉ dùng một socket; client có thể quản lý cả pool.
- Một connection HTTP/2 có thể mang **nhiều request đang hoạt động**.
- Retry có thể được gửi qua connection mới ngay cả khi logical call của ứng dụng không thay đổi.

## 3. Vòng đời kết nối và connection pool

```mermaid
flowchart TD
    A[Ứng dụng tạo HTTP request] --> B[Xác định URI, route, proxy, TLS]
    B --> C{Có connection phù hợp?}
    C -->|Có| D[Chọn connection hoặc stream]
    C -->|Không| E{Cho phép tạo thêm?}
    E -->|Có| F[DNS, TCP hoặc QUIC, TLS nếu cần]
    F --> D
    E -->|Không| G[Chờ pool hoặc timeout]
    G --> D
    D --> H[Gửi request và đọc response]
    H --> I{Body và kênh có thể reuse?}
    I -->|Có| J[Giữ trong pool cho lần sau]
    I -->|Không| K[Giải phóng và đóng/hủy]
```

Đây là mô hình khái niệm: với HTTP/2, client có thể mở stream mới trên connection đang hoạt động thay vì thuê độc quyền socket cho một request.

Một lời gọi thực tế có thể trải qua các bước:

1. **Chọn đích:** scheme, host, port, proxy và bảo mật TLS quyết định route phù hợp. Không thể mặc định các origin khác nhau chia sẻ connection, ngay cả khi IP trùng nhau.
2. **Tìm kết nối đang dùng được:** nếu pool có kênh phù hợp, client tái sử dụng; nếu không, mở mới hoặc xếp hàng theo giới hạn.
3. **Thiết lập nếu cần:** DNS lookup, TCP handshake, TLS handshake và thương lượng giao thức (ví dụ ALPN với HTTP/2 trên HTTPS). Reuse tránh phần lớn chi phí thiết lập ấy.
4. **Truyền request/response:** gửi headers/body, đọc status/headers/body; theo dõi timeout, hủy và lỗi mạng.
5. **Hoàn tất:** body được xử lý/đóng; connection được giữ lại khi còn tốt, hoặc loại khỏi pool khi lỗi, server đóng, timeout idle, quá tuổi.

Connection idle có thể bị proxy, NAT hoặc load balancer đóng trước khi client nhận biết. Khi reuse, client có thể thấy EOF/connection reset và phải xử lý lỗi đúng, chỉ retry khi hành động an toàn.

### Pool không đồng nghĩa số lượng request

Connection pooling có hai lợi ích: giảm chi phí tạo socket/handshake và giới hạn lượng kênh mạng đang tồn tại. Pool quá nhỏ làm request xếp hàng; pool quá lớn tiêu tốn file descriptor, bộ nhớ, cổng nguồn và có thể gây quá tải upstream.

Giả sử dependency nhận `300 request/giây`, mỗi request đang hoạt động trung bình `200 ms`. Theo định luật Little:

\[
L = \lambda W = 300 \times 0{,}2 = 60
\]

Trung bình khoảng **60 request đồng thời đang xử lý**. Với HTTP/1.1 thường cần lượng connection cùng bậc để phục vụ số request in-flight đó. Với HTTP/2 có thể cần ít connection hơn nhờ multiplex, tùy số stream tối đa, băng thông và policy. **60 không phải cấu hình pool khuyến nghị**: cần kiểm tra peak load, p95/p99, backlog và giới hạn dependency.


## 4. JDK `HttpClient`: dùng một client cho nhiều request

JDK `java.net.http.HttpClient` (Java 11 trở lên) được thiết kế để dùng chung cho nhiều lời gọi. Tạo instance mới cho mỗi request thường làm giảm khả năng tái sử dụng kết nối và tăng chi phí tài nguyên. Ngược lại, tạo **`HttpRequest` mới** trên cùng client là thao tác bình thường.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class CatalogGateway {
    // Client dùng chung cho nhiều request và nhiều thread.
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .version(HttpClient.Version.HTTP_2)
            .build();

    public String findProduct(String productId)
            throws IOException, InterruptedException {
        // Ví dụ giả định productId là path segment đã hợp lệ.
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://catalog.example/products/" + productId))
                .timeout(Duration.ofSeconds(4))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IOException("Catalog returned " + response.statusCode());
        }

        // Hiển thị giao thức thực tế; có thể là HTTP_1_1.
        System.out.println(response.version());
        return response.body();
    }
}
```

Hai lần gọi `findProduct("A")` và `findProduct("B")` tạo hai request riêng nhưng chia sẻ **một client quản lý connection**. Kết quả có thể reuse một connection hoặc chọn hai connection khác nhau, phụ thuộc giao thức, pool, route, trạng thái mạng và phản hồi server.

Những điểm cần nhớ:

- `.version(HttpClient.Version.HTTP_2)` đặt **giao thức ưu tiên**, không bảo đảm HTTP/2 được thương lượng. Kiểm tra `HttpResponse.version()` nếu cần biết giao thức thực sự.
- `connectTimeout` áp dụng khi client cần **thiết lập connection mới**, không chạy lại cho mọi request trên connection reuse.
- `HttpRequest.timeout` giới hạn thời gian chờ phản hồi theo hợp đồng của JDK; vẫn cần deadline nghiệp vụ và chính sách riêng cho việc xử lý body/stream kéo dài.
- `BodyHandlers.ofString()` gom body vào chuỗi; không nên dùng cho payload không có giới hạn kích thước. Với streaming, đọc/đóng luồng đúng cách để tránh giữ tài nguyên.
- Khi một request bị `InterruptedException`, tầng gọi phải chuyển tiếp hoặc bảo toàn interruption đúng cách; không nuốt tín hiệu ngắt.
- Không tạo client mới cho từng token người dùng chỉ để gắn header. Phần lớn bearer token nên đặt **trên request** và không lưu trong shared mutable header.

### Khi response body là stream

```java
HttpResponse<java.io.InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (java.io.InputStream body = response.body()) {
    byte[] prefix = body.readNBytes(256);
    // Tiếp tục đọc/giải mã nội dung khi stream còn mở.
}
```

Đóng stream giải phóng tài nguyên. Tuy nhiên, nếu body còn dữ liệu chưa tiêu thụ, client **không nhất thiết** có thể đưa connection về pool. Với trường hợp cần bỏ toàn bộ body có kiểm soát, cân nhắc `BodyHandlers.discarding()`. Luôn đặt giới hạn kích thước nội dung và timeout tương ứng.

### Bất đồng bộ vẫn tái sử dụng kết nối

```java
var futureA = client.sendAsync(requestA,
        HttpResponse.BodyHandlers.ofString());
var futureB = client.sendAsync(requestB,
        HttpResponse.BodyHandlers.ofString());

var combined = futureA.thenCombine(futureB,
        (a, b) -> a.body() + "\n" + b.body());
```

`requestA` và `requestB` là hai `HttpRequest` đã tạo trước. Chúng có thể chạy đồng thời: HTTP/1.1 thường cần nhiều connection nếu các lời gọi cùng in-flight, còn HTTP/2 có thể dùng nhiều stream chung một connection. Dùng `CompletableFuture` không làm request “miễn phí”; vẫn cần giới hạn concurrency, backlog và deadline.

## 5. Spring `RestClient`: tái sử dụng ở tầng request factory

`RestClient` là HTTP client đồng bộ, nhưng connection pooling và timeout thực tế do **request factory/transport** quyết định. Khi cần kiểm soát transport, hãy cấu hình factory một lần và chia sẻ `RestClient`, thay vì tạo một client mới cho mỗi lượt gọi.

Ví dụ với Spring Framework 6.1+ và JDK `HttpClient`:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient sharedClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(sharedClient);
factory.setReadTimeout(Duration.ofSeconds(4));

RestClient restClient = RestClient.builder()
        .baseUrl("https://catalog.example")
        .requestFactory(factory)
        .build();

String product = restClient.get()
        .uri("/products/{id}", "A-123")
        .retrieve()
        .body(String.class);
```

Tạo `sharedClient` và `restClient` trong cấu hình Spring và tái sử dụng ở các service. Mỗi lần gọi `restClient.get()...` sinh request mới; không mặc định sinh pool mới.

Nếu dùng Apache HttpComponents thay vì JDK transport, hãy cấu hình pooling bằng manager của Apache, ví dụ giới hạn tổng và giới hạn từng route. Không giả định các tùy chọn của `PoolingHttpClientConnectionManager` sẽ tự áp dụng cho `JdkClientHttpRequestFactory`. Tương tự, khi cần xử lý status lỗi, phân biệt việc ánh xạ `4xx/5xx` với việc đóng và giải phóng response.

## 6. Spring `WebClient`: pool, pending acquire và connector

`WebClient` cung cấp API reactive. Nếu sử dụng Reactor Netty làm HTTP connector, `ConnectionProvider` điều phối các connection. Ví dụ sau minh họa cách đặt giới hạn rõ ràng; không coi các con số này là cấu hình production mặc định.

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("catalog-pool")
        .maxConnections(80)
        .pendingAcquireMaxCount(160)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .maxIdleTime(Duration.ofSeconds(30))
        .build();

HttpClient transport = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
        .responseTimeout(Duration.ofSeconds(4));

WebClient webClient = WebClient.builder()
        .baseUrl("https://catalog.example")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();

// Mono mô tả phép gọi; subscription thực sự mới kích hoạt request.
var result = webClient.get()
        .uri("/products/{id}", "A-123")
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(5));
```

Giải thích các giới hạn:

- `maxConnections` giới hạn connection trong pool. Với HTTP/2, một connection có thể chứa nhiều stream; vì vậy giới hạn connection **không tương đương** giới hạn số request đang chạy.
- `pendingAcquireMaxCount` và `pendingAcquireTimeout` kiểm soát hàng đợi chờ lấy connection/slot theo hành vi transport. Hết giới hạn có thể gây lỗi dù upstream vẫn khỏe.
- `maxIdleTime` đặt điều kiện loại connection rảnh quá lâu; thời điểm evict thực tế tùy cơ chế của provider.
- `responseTimeout` giới hạn chờ dữ liệu/phản hồi ở tầng Reactor Netty; `Mono.timeout` áp hạn thời gian ở tầng reactive. Đây không nhất thiết là cùng một loại timeout.
- ConnectionProvider tạo thủ công cần được quản lý lifecycle và dispose khi ứng dụng dừng. Với ứng dụng Spring, ưu tiên đăng ký và chia sẻ qua cấu hình phù hợp; không tạo provider mới trong mỗi request.
- Đừng gọi `block()` trên luồng event-loop của WebFlux. Blocking công việc xử lý không cải thiện reuse mà có thể chiếm luồng cần thiết cho I/O.

Cấu hình `WebClient` không tự bảo đảm HTTP/2; giao thức thực tế tùy transport, server và cấu hình. Phải xác minh khi đo concurrency hoặc thiết kế capacity.

## 7. Connect timeout không phải request timeout

Các giới hạn thời gian liên quan đến các **bước khác nhau** trong vòng đời lời gọi:

| Giới hạn | Giai đoạn chịu ảnh hưởng | Ví dụ |
| --- | --- | --- |
| Connect timeout | Tạo connection mới đến đích | TCP chưa kết nối được |
| Pool acquisition timeout | Chờ pool cung cấp connection/slot | Pool đang bận, request phải xếp hàng |
| Read/response timeout | Chờ server gửi dữ liệu hoặc phản hồi theo định nghĩa của transport | Server ngừng đáp ứng |
| Request timeout/deadline | Thời gian được phép của lời gọi ở tầng API/nghiệp vụ | Tất cả bước cộng lại vượt SLA |
| Idle timeout/max lifetime | Khi connection rảnh hoặc tồn tại quá lâu | Pool loại kênh cũ để mở kênh mới |

Một request dùng lại connection có thể bỏ qua hoàn toàn bước connect nên **connect timeout không giúp bảo vệ** trường hợp server nhận request nhưng đứng yên. Ngược lại, request có thể timeout khi đang chờ pool, trước khi dữ liệu được gửi đi.

Giả sử SLA tổng của một API là `800 ms`. Chờ pool `300 ms`, tạo connection `200 ms` và nhận response `500 ms` sẽ vượt ngân sách, dù mỗi phần riêng lẻ chưa chạm timeout. Cần tính deadline tổng, truyền thời gian còn lại cho các bước liên quan và dành biên cho response cuối cùng.

Tên gọi `readTimeout`, `responseTimeout` và `request.timeout` có nghĩa chính xác khác nhau tùy thư viện. Luôn kiểm tra tài liệu API transport đang dùng, không giả định cấu hình có thể sao chép máy móc giữa JDK, Apache HttpClient và Reactor Netty.

### Retry sau lỗi connection

Retry tạo một **HTTP attempt mới**. Attempt đó có thể dùng lại connection khác trong pool hoặc tạo connection mới; không nên yêu cầu client gắn retry với socket trước đó.

- Với `GET` an toàn/idempotent, có thể cân nhắc retry có giới hạn, backoff + jitter khi gặp lỗi tạm thời.
- Với `POST` tạo đơn hoặc thanh toán, timeout sau khi gửi có thể để lại trạng thái chưa biết. Dùng idempotency key **được server hỗ trợ**, hoặc tra cứu trạng thái nghiệp vụ trước khi gửi lại.
- Không tự retry vô hạn khi pool cạn, vì điều đó có thể làm backlog tăng và gây thêm áp lực lên dependency.


## 8. Pooling chịu ảnh hưởng từ DNS, proxy, TLS và bảo mật

Pooling không chỉ là “giữ socket mở”. Khi quyết định một kênh có phù hợp để gửi request kế tiếp, client phải xét đích, cơ chế mạng và trạng thái bảo mật:

1. **Origin và route:** scheme, host, port và proxy thường ảnh hưởng đến phân nhóm connection. HTTP/2 connection coalescing giữa các origin (khi được hỗ trợ) có quy tắc chứng chỉ và quyền sử dụng cụ thể; không suy đoán rằng hai hostname trỏ cùng IP thì dùng chung connection.
2. **Proxy và TLS:** HTTPS qua proxy có thể sử dụng tunnel `CONNECT`. Một TLS connection gắn với các tham số bảo mật đã thương lượng; thay đổi proxy, chứng chỉ hoặc yêu cầu client certificate có thể tác động tới khả năng reuse.
3. **Authorization và cookie:** cùng connection có thể vận chuyển request của những người dùng khác nhau. Token/cookie cần được gắn vào đúng **request**, không đặt trong biến mutable toàn cục dễ bị request khác ghi đè. Không ghi credentials vào log mạng.
4. **DNS thay đổi:** connection đã mở tiếp tục kết nối tới endpoint hiện tại ngay cả khi DNS record đổi. Pool có thể giữ kênh đến node cũ đến khi đóng hoặc bị evict. Khi rollout hoặc cân bằng tải, phải hiểu connection lifetime và chính sách DNS của transport.
5. **Load balancer, NAT và firewall:** có thể đóng connection idle trước khi client dự kiến. Client cần chịu được reset/EOF và kết nối lại; không thể dựa vào keep-alive để tránh mọi sự cố.
6. **Protocol framing:** trên HTTP/1.1, `Content-Length` hay chunked framing hỗ trợ xác định điểm kết thúc body mà không bắt buộc đóng socket. HTTP/2 dùng frame riêng, không dùng `Transfer-Encoding: chunked`.

Trên hệ thống có nhiều tenant, việc dùng chung một transport còn cần phân biệt **cấu hình kết nối được phép chia sẻ** (host, proxy, TLS identity) với **dữ liệu riêng của từng request** (token, correlation ID, idempotency key). Khả năng reuse tuyệt đối không được đánh đổi bằng rò rỉ thông tin xác thực.

## 9. Đo đúng: request, attempt, connection và stream

Một dashboard chỉ hiển thị “20 active connections” không đủ để kết luận có 20 request đang hoạt động. Trên HTTP/2, 20 connection có thể chở nhiều stream đồng thời. Ngược lại, hàng trăm connection idle có thể vẫn tồn tại khi lưu lượng request gần bằng không.

| Metric | Đơn vị hoặc phạm vi | Giúp phát hiện |
| --- | --- | --- |
| Request throughput | Logical calls/giây hoặc HTTP attempts/giây, phải ghi rõ | Lưu lượng nghiệp vụ, retry storm |
| HTTP latency p50/p95/p99 | Mỗi attempt hoặc logical call | Độ trễ phía dependency, deadline |
| Active/idle connection | Connection hiện có | Pool bị chiếm, reuse hoặc idle dư thừa |
| Pending acquire count/time | Số yêu cầu chờ pool và thời gian chờ | Pool quá nhỏ hoặc body giữ kênh lâu |
| New connection/handshake rate | Số kết nối mới/giây | Churn do tạo client mới hoặc server đóng idle |
| HTTP/2 active stream | Số stream đồng thời nếu transport cung cấp | Giới hạn multiplex và mức tải thực |
| Connection reset, EOF, timeout | Sự kiện mạng | Kênh stale, proxy/NAT hoặc upstream bất thường |
| Retry count | Attempts cho mỗi logical call | Lỗi lặp, chính sách retry quá mức |

Liên kết request bằng trace/correlation ID qua các hop; lưu metric với URI **dạng template** (ví dụ `/products/{id}`) để tránh cardinality cao. Công cụ như OpenTelemetry, Micrometer, metric Reactor Netty hoặc hệ thống monitoring transport có thể cung cấp tín hiệu, nhưng tên metric và mức chi tiết phụ thuộc phiên bản/cấu hình.

**Ví dụ điều tra:** API đột nhiên timeout, nhưng phía server vẫn đáp ứng nhanh khi nhận được request. Nếu `pending acquire time` tăng cùng lúc, cần kiểm tra giới hạn pool, response body chưa giải phóng hoặc số request tăng đột biến. Nếu handshake rate tăng mạnh và connection gần như không idle, kiểm tra việc tạo client mỗi lượt, timeout idle không tương thích hoặc proxy thường xuyên đóng kênh.

## 10. Những hiểu nhầm và hậu quả

| Hiểu nhầm | Thực tế và hướng sửa |
| --- | --- |
| “Mỗi GET tạo TCP socket riêng” | HTTP/1.1 có thể reuse theo thời gian; HTTP/2 có thể multiplex cùng lúc |
| “Một singleton HttpClient nghĩa là chỉ một connection” | Client thường quản lý nhiều connection/route khi cần |
| “Đã reuse thì không cần timeout” | Reused connection có thể bị reset hoặc server không phản hồi |
| “Tăng maxConnections chắc chắn cải thiện hiệu năng” | Có thể làm upstream quá tải, tăng cổng nguồn/bộ nhớ/file descriptor |
| “Đọc status là đã trả connection về pool” | Body streaming có thể vẫn giữ kênh; cần xử lý/đóng đúng |
| “HTTP/2 một connection thì không bao giờ chờ” | Giới hạn stream, flow control, băng thông và hàng đợi vẫn tồn tại |
| “Timeout nghĩa là server chưa xử lý gì” | Request có thể đã xử lý, chỉ response bị mất |
| “WebClient tạo request ngay khi định nghĩa Mono” | Mono HTTP thường lazy; subscription mới kích hoạt, retry/resubscribe có thể tạo attempt mới |

## 11. Thực hành kiểm chứng reuse trong môi trường thử nghiệm

Tạo HTTP server thử nghiệm có thể quan sát địa chỉ/remote port phía client và protocol thực tế. Lưu ý: proxy và HTTP/2 có thể làm số đo khác cách hiểu trực giác, nên chỉ dùng socket ID như **một tín hiệu**, kết hợp với metric của transport.

**Kịch bản A — hai request tuần tự.** Tạo **một** JDK `HttpClient`, gửi hai GET cùng origin và đọc hết body. Quan sát thời gian phản hồi, số lần handshake, version thương lượng và connection server ghi nhận. Kỳ vọng có cơ hội reuse khi server giữ connection, nhưng test **không được yêu cầu tuyệt đối một socket**, vì server có quyền đóng.

**Kịch bản B — 100 request đồng thời.** Dùng `sendAsync` với concurrency limit, rồi so sánh HTTP/1.1 và HTTP/2 nếu test server hỗ trợ đúng giao thức. Đo connection active, p95 latency và stream. Xác nhận `response.version()` trước khi suy luận HTTP/2; cấu hình “prefer HTTP/2” không đủ.

**Kịch bản C — streaming response và pool cạn.** Cho server trả body lớn hoặc chậm. Một biến thể cố tình giữ body stream không đóng; biến thể còn lại đọc/đóng hợp lệ. So sánh pending acquire, active connections và timeout. Dọn tài nguyên sau thử nghiệm; không dùng kịch bản cố tình rò rỉ trong môi trường production.

**Kịch bản D — server/proxy đóng idle connection.** Cho server chủ động đóng kết nối sau một thời gian rảnh. Gửi request tiếp theo, xác minh client xử lý EOF/reset/kết nối lại và áp dụng retry chỉ với thao tác phù hợp.

**Kịch bản E — tải vượt sức chứa pool.** Thiết lập pool nhỏ, tạo nhiều request chậm và xem request nào chờ slot, request nào timeout. Kiểm tra hệ thống có giới hạn pending queue và không mở vô hạn kết nối hay không.

Có thể dùng MockWebServer hoặc WireMock để mô phỏng phản hồi chậm/lỗi; với HTTP/2 cần test server và TLS/ALPN (hoặc h2c nếu được thư viện hỗ trợ) được cấu hình thích hợp. Ưu tiên xác minh **hành vi có thể quan sát**: số attempt, tài nguyên được giải phóng, timeout và retry, thay vì kiểm tra một thứ tự socket cố định.

### Bài tập tình huống

Ứng dụng xử lý `500 request/giây` tới API thanh toán. P95 phản hồi là `400 ms`, client sử dụng HTTP/1.1, vừa thêm một interceptor tự tạo client mới mỗi lần gọi. Sau triển khai, số TCP connection và TLS handshake tăng vọt; người dùng thỉnh thoảng gặp timeout.

Hãy trả lời:

1. Vì sao interceptor tạo client mỗi lượt có thể là nguyên nhân làm reuse giảm, dù method và endpoint không thay đổi?
2. Từ lưu lượng và độ trễ, có thể suy ra chính xác pool size cần dùng không? Vì sao p95 không thay thế thời gian trung bình trong định luật Little?
3. Tại sao không thể retry mọi POST thanh toán khi gặp timeout?
4. Metric nào phân biệt timeout vì **chờ connection** với timeout vì **server phản hồi chậm**?

Gợi ý: chia sẻ client/transport ở tầng cấu hình, đo active/idle/pending pool, kết nối mới và latency. Dùng số liệu thời gian trung bình để ước lượng concurrency trung bình, rồi thử tải có burst để chọn giới hạn. POST cần idempotency key do server hỗ trợ hoặc cơ chế tra cứu giao dịch. So sánh pending acquire time với response time và các loại timeout.

## 12. Checklist khi thiết kế HTTP client tin cậy

- **Tái sử dụng client, request factory và pool** ở phạm vi phù hợp với ứng dụng; tạo request riêng cho mỗi thao tác.
- Phân biệt **logical call, HTTP attempt, connection và HTTP/2 stream** khi tính tải và thiết kế retry.
- Xác nhận giao thức đang dùng; hiểu khác biệt giữa persistent HTTP/1.1 và multiplex HTTP/2.
- Cấu hình **connect, pool acquire, read/response và deadline tổng** phù hợp với transport cụ thể.
- Đọc hoặc giải phóng response body; với streaming phải quản lý thời điểm đóng.
- Giới hạn **pool size, concurrency, pending queue và payload size**, đồng thời theo dõi các metric tương ứng.
- Xử lý đúng khi connection bị đóng hoặc reset; không coi timeout là bằng chứng chưa phát sinh side effect.
- Gắn token theo request và quản lý DNS, proxy, TLS, connection lifetime khi triển khai thay đổi.

### Tài liệu tham khảo

- [JDK HttpClient API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — client dùng chung, `send`, `sendAsync` và phiên bản giao thức.
- [JDK HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — chiến lược nhận/giải phóng body.
- [Spring REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `RestClient` và request factories.
- [Spring WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — HTTP reactive client.
- [Reactor Netty HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connection pool và timeout.
- [RFC 9112 – HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) và [RFC 9113 – HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — connection reuse và HTTP/2 streams.
