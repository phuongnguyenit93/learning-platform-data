# Phân biệt kết nối đang dùng, nhàn rỗi và chờ cấp phát

Khi một ứng dụng Java gọi HTTP tới các dịch vụ bên ngoài, connection pool có thể báo `leased=20`, `available=0`, `pending=35`. Ba con số này không chỉ là chi tiết kỹ thuật: chúng giải thích vì sao request chưa được gửi, vì sao client hết thời gian chờ, và liệu tăng kích thước pool có thực sự giúp xử lý sự cố hay không.

Bài học thuộc chương **Kết nối và pool** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Mục tiêu là thiết kế HTTP client tin cậy từ URI, header, phản hồi và xác thực đến timeout, retry và quản lý kết nối. Ta thực hành với **Apache HttpClient 5 classic**, **Spring RestClient**, **Spring WebClient/Reactor Netty** và **JDK HttpClient trên Java 21**, đồng thời xem xét quan sát, sizing, bảo mật và kiểm thử mạng bất thường.

**Điểm mấu chốt:** `leased` và `available/idle` thường đếm **connection**, còn `pending` thường đếm **những yêu cầu đang đợi để được cấp connection**. Không cộng cả ba thành “tổng số socket đang mở”.

## 1. Vì sao HTTP client cần connection pool?

Một kết nối HTTPS mới có thể cần DNS, TCP connection, TLS handshake và nhiều lần trao đổi trước khi gửi được HTTP request. Nếu tạo kết nối mới cho mọi lời gọi, ứng dụng trả chi phí mạng và TLS lặp lại; nếu giữ kết nối quá lâu hoặc quá nhiều, ứng dụng lại tốn socket, file descriptor và memory.

Connection pool giúp:

- **Tái sử dụng** những connection còn hợp lệ sau một lần trao đổi HTTP.
- **Giới hạn capacity** theo tổng pool và theo route/upstream.
- **Xếp hàng chờ** khi tất cả kết nối được phép sử dụng đã bận.
- **Quản lý lifecycle**: kết nối idle, TTL, stale connection, đóng và shutdown.
- **Đo áp lực tải** của ứng dụng lên dịch vụ bên ngoài.

Nhưng pool cũng có khả năng làm một downstream chậm ảnh hưởng những request khác. Khi upstream mất 800 ms thay vì 100 ms để trả response, cùng một tốc độ request có thể đòi hỏi nhiều connection đồng thời hơn. Nếu capacity không tăng, số pending tăng; nếu capacity tăng quá mức, downstream có thể quá tải.

### Pool nằm ở đâu?

| HTTP client/Framework | Pool/transport | Cách quan sát |
|---|---|---|
| Apache HttpClient 5 classic | `PoolingHttpClientConnectionManager` | `PoolStats` gồm leased, available, pending, max |
| Spring RestClient/RestTemplate | `ClientHttpRequestFactory` và client bên dưới | Phụ thuộc Apache HC5, JDK hoặc transport đã chọn |
| Spring WebClient | `ClientHttpConnector` | Nếu dùng Reactor Netty, quan sát `ConnectionProvider` metrics |
| JDK `java.net.http.HttpClient` (Java 21) | Cơ chế connection reuse nội bộ của JDK | Không có public `getTotalStats()` như Apache HC5 |
| Spring Cloud OpenFeign | HTTP transport được cấu hình cho Feign | Phụ thuộc Apache/OkHttp/transport, không phải interceptor |

Một singleton `RestClient` không có nghĩa chỉ dùng một connection, và hai WebClient bean không đảm bảo có hai pool độc lập: chúng có thể chia sẻ connection provider.

## 2. Ba trạng thái cơ bản

### 2.1. Leased / active: connection đang được cấp cho công việc

Khi client cần gửi request, connection manager có thể cấp một connection phù hợp. Trong mô hình pool classic HTTP/1.1, connection đã được cấp thường ở trạng thái **leased** cho đến khi exchange được hoàn tất và giải phóng.

```text
leased = 12
  → khoảng 12 connection đang được giữ để phục vụ I/O
  → chưa sẵn sàng cấp lại cho những request đang đợi
```

Một connection leased có thể đang:

1. Gửi headers hoặc body request.
2. Chờ upstream xử lý.
3. Nhận headers/body response.
4. Giữ response stream mà caller chưa đọc hết hoặc đóng.

Leased không đồng nghĩa socket đang truyền dữ liệu liên tục. Một connection có thể leased và gần như không có lưu lượng mạng trong vài giây do server chưa trả response, client đang xử lý chậm hoặc stream chưa đóng.

**Leased cao chưa chắc là lỗi.** Với tải hợp lệ, phần lớn connection có thể đang bận. Cần nhìn thêm thời gian giữ connection, số pending, latency p95/p99 và tỷ lệ lỗi.

### 2.2. Available / idle: connection nhàn rỗi trong pool

Khi response đã được tiêu thụ/đóng và kết nối còn tái sử dụng được, manager có thể chuyển connection sang trạng thái **available** hoặc **idle**.

```text
available = 5
  → có 5 connection đang nhàn rỗi trong pool
  → một request sau có thể tái sử dụng thay vì tạo TCP/TLS mới
```

Một connection nhàn rỗi không đảm bảo còn sống mãi. Load balancer, NAT, firewall hoặc server có thể đóng socket idle; pool cần áp dụng TTL, max idle time, stale validation hoặc chính sách kết nối mới thích hợp.

Không nhầm:

- **Idle trong pool:** connection có thể tái sử dụng.
- **Leased nhưng không có dữ liệu:** connection vẫn đang được giữ.
- **TCP TIME_WAIT:** trạng thái socket ở hệ điều hành sau khi đóng; không phải available pool.
- **Socket đã đóng:** không còn là connection sẵn dùng.

Idle bằng 0 trong lúc traffic cao có thể bình thường. Idle cao lúc không có traffic cũng không nhất thiết sai, nhưng có thể tiêu tốn resource nếu giữ quá lâu.

### 2.3. Pending: yêu cầu đang chờ được cấp connection

Pending thường là số **yêu cầu thuê connection** đang nằm trong hàng đợi khi pool không thể cấp ngay tài nguyên phù hợp.

```text
max per route = 20
leased        = 20
available     =  0
pending       = 35

→ 20 connection đang được sử dụng hết
→ 35 request chờ được cấp connection
→ KHÔNG có nghĩa 55 TCP connections đã được mở
```

Request pending có thể chưa gửi một byte HTTP nào tới downstream. Nếu đợi quá thời gian acquisition timeout, request có thể kết thúc **trước giai đoạn kết nối hoặc gửi HTTP request**.

Pending thường tăng vì:

- Tốc độ request đến cao hơn tốc độ hoàn tất.
- Upstream xử lý chậm, làm connection bị giữ lâu.
- Max connections tổng/toàn route quá thấp so với tải thực.
- Stream hoặc response chưa đóng, làm connection không được trả lại.
- Retry diễn ra dồn dập, làm tăng số request tranh pool.
- Một endpoint tải file lớn chiếm connection trong lúc các request ngắn đang đợi.

**Pending không đếm socket.** Đây là queue demand, có thể vượt max connection nếu ứng dụng không giới hạn queue.

## 3. Vòng đời: từ acquire đến release

```mermaid
flowchart TD
    A["Request cần connection"] --> B{"Có idle connection phù hợp?"}
    B -->|"Có"| C["Lease lại connection"]
    B -->|"Không"| D{"Pool còn capacity?"}
    D -->|"Có"| E["Tạo connection mới"]
    D -->|"Không"| F["Pending acquire / chờ cấp"]
    F -->|"Có connection được trả"| C
    F -->|"Hết timeout / bị hủy"| G["Acquisition failure"]
    E -->|"Connect thành công"| H["Leased / active"]
    E -->|"Connect thất bại"| I["Connect/transport error"]
    C --> H
    H --> J["Gửi request, nhận response"]
    J -->|"Hoàn tất, còn dùng được"| K["Release → available/idle"]
    J -->|"Connection lỗi/hết hạn/không reuse"| L["Close/discard"]
    K -->|"Idle TTL/eviction"| L
    K --> B
```

Ba thao tác quan trọng là:

- **Acquire:** request xin quyền dùng một connection từ manager.
- **Connect:** thực sự mở một connection mới nếu chưa có connection phù hợp để tái sử dụng.
- **Release:** trả connection đủ điều kiện về pool sau khi xong response.

Acquire timeout khác connect timeout: request có thể đã chờ pool và thất bại trước khi TCP connection mới được tạo. Connect timeout lại khác response timeout: mở TCP thành công không bảo đảm server trả response nhanh.

## 4. Tổng pool và pool theo route

Apache HttpClient 5 thường cấu hình hai giới hạn:

- `maxConnTotal`: tổng connection tối đa của manager.
- `maxConnPerRoute`: số connection tối đa dành cho một route.

Route không chỉ là tên host; còn có thể phụ thuộc scheme, proxy và đường mạng. Ví dụ:

| Phạm vi | Max | Leased | Available | Pending |
|---|---:|---:|---:|---:|
| Tổng connection manager | 80 | 54 | 11 | 25 |
| Route Inventory | 20 | 20 | 0 | 25 |
| Route Pricing | 20 | 10 | 6 | 0 |
| Route Payment | 10 | 7 | 1 | 0 |

**Tổng leased 54/80 vẫn có thể đi kèm pending=25.** Inventory đã chạm giới hạn theo route, mặc dù manager còn capacity tổng cho các route khác.

Một invariant gần đúng trong snapshot nhất quán của pool connection truyền thống:

```text
leased ≥ 0
available ≥ 0
pending ≥ 0
leased + available ≤ max  (cùng phạm vi pool/route)
```

Pending không có quan hệ `pending ≤ max`, vì đó là số yêu cầu đợi. Các metric được scrape tại các thời điểm khác nhau có thể không tạo thành snapshot nguyên tử; không dùng chúng làm phép chứng minh chặt nếu mỗi gauge có timestamp khác.

### Khi available và pending cùng cao

Nếu tổng `available=10`, `pending=20`, nguyên nhân có thể là các connection idle thuộc **route khác**, không phù hợp với route đang đợi. Cần đọc stats theo route. Cũng có thể là trạng thái chuyển tiếp/metrics không đồng bộ hoặc transport dùng HTTP/2 có semantics khác.

Không kết luận ngay pool bị bug chỉ từ hai chỉ số này.

## 5. HTTP/1.1 so với HTTP/2: một connection có thể mang bao nhiêu request?

### HTTP/1.1

Trong Apache classic HTTP/1.1 thông dụng, một connection được dùng cho một HTTP exchange tại một thời điểm. Keep-alive giúp **tái sử dụng tuần tự**:

```text
TCP/TLS connection #1:
    GET /stock/A -> response A -> release
    GET /stock/B -> response B -> release
```

Nếu A còn giữ response/connection, B thường phải lấy connection khác hoặc chờ pool. Vì vậy `leased connections` thường gần với số exchange đang chiếm connection.

### HTTP/2 multiplexing

Trong HTTP/2, một physical TCP/TLS connection có thể mang **nhiều stream HTTP đồng thời**:

```text
Physical HTTP/2 connection #1:
    Stream 1: GET /stock/A
    Stream 3: GET /stock/B
    Stream 5: GET /stock/C
    ...
```

Do đó, `active.connections=1` và `active.requests=30` có thể cùng đúng. Số physical connections không bằng số streams hoặc số method đang gọi. HTTP/2 còn có max concurrent streams, flow control và các giới hạn riêng.

**Không áp dụng máy móc định nghĩa `leased=number of requests` của pool HTTP/1.1 lên mọi transport HTTP/2.** Khi dùng Reactor Netty, JDK HttpClient hoặc Apache async với HTTP/2, cần xác nhận metric “active/pending” đếm physical connection, stream hay yêu cầu acquire theo version thực tế.

## 6. Pool sizing qua định luật Little

Định luật Little cho hệ thống ở trạng thái ổn định:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số yêu cầu trung bình đồng thời trong một giai đoạn.
- \(\lambda\): throughput trung bình, request/giây.
- \(W\): thời gian trung bình yêu cầu ở trong giai đoạn đó.

Giả sử Inventory nhận 100 request/giây, mỗi request giữ một HTTP/1.1 connection trung bình 200 ms:

\[
L = 100 \times 0{,}2 = 20
\]

Tức là nhu cầu trung bình đã gần 20 connection. Nếu pool max per route=20, burst, jitter mạng hoặc tail latency có thể tạo pending ngay cả khi hệ thống hoạt động bình thường.

Nếu downstream chậm từ 200 ms lên 800 ms:

\[
L = 100 \times 0{,}8 = 80
\]

Nhu cầu đồng thời trung bình có thể tăng lên 80 request. Tăng pool từ 20 lên 80 **không tự động là đúng** nếu downstream chỉ chịu được 20 request xử lý đồng thời: tăng số connection có thể làm service chậm hơn, gây queue ở phía server.

Giới hạn của ước lượng:

- Áp dụng cho **trung bình và trạng thái ổn định**; không dự đoán chính xác p99/burst.
- Phải đo **thời gian giữ connection**, không chỉ thời gian tính toán của server.
- Với HTTP/2, một physical connection có thể xử lý nhiều request.
- Nếu queue tăng không giới hạn, hệ không còn ở trạng thái ổn định.

Quyết định sizing cần đo throughput, thời gian giữ connection, pool occupancy, response latency và khả năng chịu tải của upstream.

## 7. Phân biệt ba timeout theo giai đoạn

| Timeout | Bảo vệ giai đoạn | Ví dụ |
|---|---|---|
| **Connection request/acquisition timeout** | Chờ pool cấp connection | Request #21 chờ lease 300 ms ở pool max=20 |
| **Connect timeout** | Thiết lập kết nối mới | TCP connect không hoàn tất trong 700 ms |
| **Response/read timeout** | Chờ phản hồi hoặc dữ liệu theo transport | Server đã nhận request nhưng không trả response |
| **Business deadline** | Tổng nhiều call, retry, backoff, JSON decode, DB | Luồng đặt hàng phải xong trong 1.500 ms |

Nếu request pending và hết timeout khi **chưa được cấp connection**, tăng connect timeout không có ích. Nếu đã có connection reused nhưng server xử lý chậm, connect timeout không giúp gì; cần response timeout và deadline toàn luồng.

HTTP `504 Gateway Timeout` là **HTTP response có status**, khác với local connect/acquisition/response timeout do HTTP client ném exception. Khi không có response, không tự gán `http.status_code=504`.

## 8. Apache HttpClient 5 classic: cấu hình pool

Một ví dụ Apache HC5 kết hợp giới hạn connection, TTL và timeout:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

public final class InventoryPoolFactory {

    public record Resources(
            PoolingHttpClientConnectionManager manager,
            CloseableHttpClient client) {}

    public static Resources create() {
        ConnectionConfig connection = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofMilliseconds(700))
                .setSocketTimeout(Timeout.ofSeconds(3))
                .setTimeToLive(TimeValue.ofMinutes(5))
                .build();

        PoolingHttpClientConnectionManager manager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setDefaultConnectionConfig(connection)
                        .setMaxConnTotal(80)
                        .setMaxConnPerRoute(20)
                        .build();

        RequestConfig requests = RequestConfig.custom()
                .setConnectionRequestTimeout(
                        Timeout.ofMilliseconds(300))
                .setResponseTimeout(Timeout.ofSeconds(2))
                .build();

        CloseableHttpClient client = HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requests)
                .evictExpiredConnections()
                .evictIdleConnections(TimeValue.ofSeconds(30))
                .build();

        return new Resources(manager, client);
    }
}
```

Các giá trị mang tính minh họa. Ý nghĩa:

- `setMaxConnTotal(80)` giới hạn tổng connection.
- `setMaxConnPerRoute(20)` giới hạn mỗi route, không phụ thuộc total còn dư.
- `setConnectionRequestTimeout(300ms)` giới hạn thời gian chờ pool cấp lease.
- `setConnectTimeout(700ms)` áp dụng khi mở connection mới.
- `setResponseTimeout(2s)` là chính sách chờ response của request.
- `setSocketTimeout(3s)` là timeout I/O socket mặc định, không phải deadline của toàn nghiệp vụ.
- `setTimeToLive(5 phút)` hạn chế tuổi connection.
- `evictIdleConnections(30s)` dọn connection nhàn rỗi lâu, không ngắt request đang leased chỉ vì dùng lâu.

Không tạo client/manager mới trên mỗi HTTP request. Tạo một lần cho phạm vi adapter/ứng dụng và đóng chúng có kiểm soát khi shutdown.

### TTL không thay thế response timeout

Connection TTL là tuổi tối đa của connection để được duy trì/tái sử dụng theo manager; nó không có nghĩa một HTTP operation không thể kéo dài quá TTL. Response timeout là quy tắc chờ phản hồi. Idle timeout chỉ nhắm vào connection **không còn được thuê**, vì thế không giải quyết một request body stream đang giữ leased connection quá lâu.

## 9. Đọc PoolStats: leased, available, pending, max

Apache HC5 expose `PoolStats` từ connection manager:

```java
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.pool.PoolStats;

public final class PoolInspector {
    public static void snapshot(
            PoolingHttpClientConnectionManager manager) {
        PoolStats stats = manager.getTotalStats();
        System.out.printf(
                "leased=%d available=%d pending=%d max=%d%n",
                stats.getLeased(),
                stats.getAvailable(),
                stats.getPending(),
                stats.getMax());
    }
}
```

Ví dụ:

```text
leased=12 available=8 pending=0 max=80
leased=20 available=0 pending=26 max=80
leased=9  available=11 pending=0 max=80
```

Ở snapshot thứ hai, total `max=80` nhưng leased mới 20. Vì sao pending=26? Có thể Inventory đã chạm **max per route=20**; total stats không giải thích tất cả. Hãy tra stats của route thực tế:

```java
// route là org.apache.hc.client5.http.HttpRoute
// phù hợp với scheme/target/proxy mà transport đang dùng.
PoolStats routeStats = manager.getStats(route);

int leased = routeStats.getLeased();
int available = routeStats.getAvailable();
int pending = routeStats.getPending();
int maximum = routeStats.getMax();
```

Biến `route` trong ví dụ được cung cấp từ cấu hình route phù hợp, không phải code hoàn chỉnh. Trong thực tế route có thể liên quan proxy, TLS tunnel và target; không mặc định mọi connection tới một hostname thuộc cùng route.

**Cần đo cả total và per-route**, nhất là khi một client gọi nhiều upstream.

### Khi nào các số liệu gợi ý sự cố?

| Snapshot/xu hướng | Điều có thể xảy ra | Kiểm tra tiếp |
|---|---|---|
| Leased cao, pending thấp, p95 tốt | Tải bình thường | Theo dõi, không vội tăng pool |
| Leased=max, pending cao, latency tăng | Pool saturation | Tách upstream bottleneck và client resource leak |
| Leased=max lâu dù traffic thấp | Stream/response chưa đóng | Audit code paths và connection release |
| Available cao, pending cao | Khác route hoặc metrics không đồng bộ | Xem route stats và timestamps |
| Idle cao khi traffic thấp | Pool giữ nhiều socket | TTL/idle eviction/resource cost |
| Pending tăng sau retry | Retry amplification | Giới hạn attempt, jitter, bulkhead |
| Leased thấp nhưng request timeout cao | Có thể chậm ngoài pool hoặc transport khác | DNS/connect/response/body decoding/CPU |

Không lấy một snapshot đơn lẻ làm kết luận chắc chắn. Cần đo xu hướng và tương quan với throughput, thời gian giữ connection và error counts.

## 10. Vòng đời response body quyết định việc release connection

Một HTTP response chưa được tiêu thụ hoặc đóng có thể giữ connection ở trạng thái leased. Điều này đặc biệt quan trọng khi dùng streaming response hoặc API trả resource trực tiếp.

Ví dụ API classic với response handler:

```java
import java.io.IOException;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.core5.http.io.entity.EntityUtils;

public final class InventoryGateway {
    private final CloseableHttpClient http;

    public InventoryGateway(CloseableHttpClient http) {
        this.http = http;
    }

    public String readStockJson(String uri) throws IOException {
        return http.execute(new HttpGet(uri), response -> {
            int status = response.getCode();
            if (status != 200) {
                throw new IOException("Inventory HTTP " + status);
            }
            if (response.getEntity() == null) {
                throw new IOException("Inventory body missing");
            }
            return EntityUtils.toString(response.getEntity());
        });
    }
}
```

Response handler của classic client quản lý tiêu thụ/đóng response theo cơ chế API để giải phóng connection. Đây chỉ là ví dụ vòng đời; production cần lưu HTTP status/error metadata theo loại domain error, giới hạn kích thước body, kiểm tra `Content-Type` và JSON schema.

**Anti-pattern:** lấy một `CloseableHttpResponse` hoặc `InputStream` rồi return sớm mà không đóng. Khi nhiều request cùng làm vậy, leased có thể không giảm, available=0 và pending tăng dù server đã trả dữ liệu.

```text
Request A trả headers nhưng caller vẫn giữ stream mở
Pool max=1, leased=1
Request B cùng route → pending=1
B chờ quá acquisition timeout → local acquire error
```

**Không sửa bằng cách tăng acquisition timeout vô hạn.** Phải kiểm tra code có release resource không; sau đó mới đánh giá pool size và SLA.

### Đọc hết body không luôn có nghĩa connection tái sử dụng được

Khi server gửi `Connection: close` hoặc đường truyền bị reset, connection có thể bị đóng/discard sau response dù ứng dụng đã đọc đúng. Vì vậy `available` không nhất thiết tăng sau mỗi request; điều quan trọng là **leased được release** và resource được quản lý đúng.

Với response gzip/chunked/streaming và decoder tùy chỉnh, phải hiểu rõ ai sở hữu stream, ai đóng khi lỗi/cancellation và liệu client có thể reuse connection sau đó không.

## 11. Kết nối Apache HC5 pool với Spring RestClient

Spring Framework 6.1 `RestClient` là facade đồng bộ; muốn tận dụng Apache HC5 pool, gắn `HttpComponentsClientHttpRequestFactory` vào RestClient.

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class RestInventoryConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient inventoryApacheClient() {
        return InventoryPoolFactory.create().client();
    }

    @Bean
    RestClient inventoryRestClient(
            RestClient.Builder bootBuilder,
            CloseableHttpClient inventoryApacheClient) {

        return bootBuilder
                .baseUrl("https://inventory.example.com")
                .requestFactory(
                        new HttpComponentsClientHttpRequestFactory(
                                inventoryApacheClient))
                .build();
    }
}
```

Mẫu trên minh họa cách nối transport. Nếu cần đo `PoolStats`, hãy sở hữu **cùng instance manager** qua bean/holder có lifecycle rõ, không tạo manager khác chỉ để đọc metrics.

RestTemplate cũng có thể dùng factory Apache HC5 tương tự. Không gọi `setRequestFactory(...)` trên một shared RestTemplate đang chạy nhiều request để “đổi pool” theo host.

Một `RestClient` dùng chung có thể đồng thời phục vụ nhiều request. Số connection leased/idle/pending được quyết định bởi **Apache HTTP client/manager**, không phải chỉ bằng số RestClient beans.

## 12. Reactor Netty và WebClient: active, idle, pending acquire

Với Spring WebClient dùng Reactor Netty, `ConnectionProvider` quản lý và đo connection pool. Ví dụ:

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider pool =
        ConnectionProvider.builder("inventory-pool")
                .maxConnections(40)
                .pendingAcquireMaxCount(80)
                .pendingAcquireTimeout(Duration.ofMillis(300))
                .maxIdleTime(Duration.ofSeconds(30))
                .maxLifeTime(Duration.ofMinutes(5))
                .metrics(true)
                .build();

HttpClient transport = HttpClient.create(pool)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 700)
        .responseTimeout(Duration.ofSeconds(2));

WebClient inventory = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
```

| API | Ý nghĩa |
|---|---|
| `maxConnections(40)` | Giới hạn connection theo connection provider/strategy |
| `pendingAcquireMaxCount(80)` | Giới hạn **số pending acquires**, không phải mở thêm 80 sockets |
| `pendingAcquireTimeout(300ms)` | Thời gian tối đa chờ cấp connection |
| `maxIdleTime(30s)` | Chính sách dành cho connection nhàn rỗi |
| `maxLifeTime(5 phút)` | Giới hạn tuổi connection |
| `metrics(true)` | Bật metrics pool nếu cấu hình registry hỗ trợ |
| Netty `CONNECT_TIMEOUT_MILLIS` | Giới hạn mở connection mới |
| Netty `responseTimeout` | Giới hạn chờ response theo transport semantics |

Trong Reactor Netty, tên metric có thể gặp là:

```text
reactor.netty.connection.provider.active.connections
reactor.netty.connection.provider.idle.connections
reactor.netty.connection.provider.pending.connections
reactor.netty.connection.provider.max.connections
reactor.netty.connection.provider.max.pending.connections
```

Tên thực được xuất ra phụ thuộc phiên bản Reactor Netty, registry và cách Micrometer/Prometheus biến đổi tên. Không giả định mọi dashboard có cùng tên; kiểm tra các metric đang được đăng ký thật.

**Quan trọng:** khi HTTP/2 hoạt động, một physical connection có thể mang nhiều streams. Đừng coi `active connections` bằng số concurrent HTTP requests.

### Lifecycle của custom provider

Nếu ứng dụng tự tạo `ConnectionProvider`, cần dispose khi application context dừng, ví dụ:

```java
import org.springframework.context.annotation.Bean;
import reactor.netty.resources.ConnectionProvider;

@Bean(destroyMethod = "dispose")
ConnectionProvider inventoryConnectionProvider() {
    return ConnectionProvider.builder("inventory-pool")
            .maxConnections(40)
            .pendingAcquireMaxCount(80)
            .build();
}
```

Không gọi `dispose()` trong phương thức `getStock()`; request khác có thể đang dùng pool. Nếu không có lý do rõ ràng để tự quản lý resources, ưu tiên để Spring Boot quản lý default Reactor Netty resources và lifecycle.

Idle eviction có thể được kiểm tra khi connection được mượn lại hoặc qua cơ chế dọn nền nếu đã bật; không giả định `maxIdleTime=30s` là cam kết socket bị đóng đúng tại mili giây thứ 30.

## 13. JDK HttpClient: reuse nhưng không expose PoolStats giống Apache

Java 21 `java.net.http.HttpClient` có connection reuse nội bộ khi phù hợp. Tuy nhiên API public không cung cấp `getLeased()`/`getAvailable()`/`getPending()` tương đương Apache HC5 manager.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(700))
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://inventory.example.com/v1/stock"))
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());
```

Nếu cần giới hạn concurrency với JDK HttpClient, có thể đặt bulkhead/semaphore ở adapter. **Đó là admission control của ứng dụng, không phải API quan sát internal pool.**

```java
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class BoundedInventoryClient {
    private final HttpClient client;
    private final Semaphore permits = new Semaphore(20, true);

    public BoundedInventoryClient(HttpClient client) {
        this.client = client;
    }

    public HttpResponse<String> call(HttpRequest request)
            throws IOException, InterruptedException {
        if (!permits.tryAcquire(300, TimeUnit.MILLISECONDS)) {
            throw new IllegalStateException(
                    "Inventory admission limit reached");
        }
        try {
            return client.send(
                    request, HttpResponse.BodyHandlers.ofString());
        } finally {
            permits.release();
        }
    }
}
```

`tryAcquire(300ms)` không phải “JDK pool acquisition timeout”; đó là **thời gian chờ permit của semaphore**. Nếu caller nhận streaming response như `BodyHandlers.ofInputStream()` và tiếp tục giữ stream sau khi `send()` trả về, cần giữ permit đến lúc stream thật sự được đóng nếu muốn giới hạn cả vòng đời đọc body.

## 14. Retry và pending: vòng khuếch đại tải

Khi downstream chậm, connection giữ leased lâu hơn; pool đầy; pending tăng; request hết acquisition timeout. Nếu adapter lại retry ngay mọi acquisition timeout, nó có thể làm queue dài hơn.

```mermaid
flowchart TD
    A["Upstream chậm"] --> B["Leased lâu hơn"]
    B --> C["Pool chạm max"]
    C --> D["Pending tăng"]
    D --> E["Acquisition timeout"]
    E --> F["Retry không giới hạn"]
    F --> C
    F --> A
```

Biện pháp:

1. Giới hạn retry attempts và backoff có jitter.
2. Giới hạn pending queue và request concurrency.
3. Không retry khi business deadline sắp hết.
4. Tôn trọng `Retry-After`/quota khi upstream trả `429` hoặc `503`.
5. Không xếp nhiều tầng retry (proxy, SDK, service) mà không có một tổng ngân sách.
6. Áp dụng bulkhead/circuit breaker khi thích hợp.

Với `POST /payments`, response timeout xảy ra **sau khi gửi request** có thể nghĩa là upstream đã thực hiện thanh toán. Không tạo idempotency key mới chỉ vì connection được release hoặc request bị timeout. Đối soát trạng thái theo hợp đồng trước khi retry.

Ngược lại, **acquisition timeout trước khi có connection và chưa gửi request** có bằng chứng rõ hơn rằng attempt đó chưa thực hiện HTTP I/O; nhưng retry vẫn phải xét deadline và quota.

## 15. Quan sát pool để tìm bottleneck

Một dashboard hữu ích nên có:

| Metric/thuộc tính | Ý nghĩa | Lưu ý |
|---|---|---|
| `pool.leased` / `active.connections` | Connection đang sử dụng | Không đồng nghĩa bytes/giây |
| `pool.available` / `idle.connections` | Connection nhàn rỗi | Không phải TCP TIME_WAIT |
| `pool.pending` | Request chờ được cấp | Là queue demand, không phải sockets |
| `pool.max.total` / `max.route` | Giới hạn capacity | Cần xem cả tổng và route |
| `pool.acquire.duration` | Thời gian chờ lease | P95/p99 giúp thấy queue |
| `pool.acquire.timeout.count` | Số timeout trước khi gửi | Phân biệt response timeout |
| `http.client.duration` | Độ trễ mỗi operation | Nên tag theo endpoint template |
| `http.status_code` | Status thực nhận | Không tự gắn 504 cho local timeout |
| `failure.kind` | ACQUIRE/CONNECT/RESPONSE/TLS/DECODE | Chẩn đoán đúng tầng |
| `retry.attempts` | Số lần thử | Tìm retry storm |
| `request.inflight` | Request nghiệp vụ đang chạy | Khác số physical connections |

Tránh metric label chứa raw URL, SKU, order ID, access token hoặc customer ID. Dùng route/endpoint template và downstream service name có cardinality thấp. Khi cần log chẩn đoán, giữ trace/request ID an toàn, elapsed time, HTTP status nếu có và exception cause.

Một cảnh báo hữu ích có thể xét **pending kéo dài + leased/max per-route cao + p95 acquisition duration tăng** thay vì chỉ cảnh báo “leased > 10”.

### Quy trình chẩn đoán ngắn

1. Xác định scope metrics: total, per route, HTTP/1.1 hay HTTP/2.
2. Kiểm tra p95/p99 của upstream và thời gian giữ connection.
3. So sánh leased/max và pending theo thời gian.
4. Audit response body lifecycle/stream đóng đúng không.
5. Kiểm tra burst, retry, fan-out, virtual threads hoặc request queue.
6. Xác minh upstream có capacity nhận nhiều connection hơn không.
7. Chỉ sau đó mới điều chỉnh max, timeout, idle TTL hoặc tách pool.

**Tăng pool không luôn sửa lỗi**: nếu downstream có tối đa 20 worker, tăng max từ 20 lên 200 chỉ có thể dồn nhiều tải xuống server và tăng tail latency.

## 16. Kiểm thử ba trạng thái bằng tình huống có kiểm soát

### 16.1. Ma trận kiểm thử

| Tình huống | Thiết lập | Kỳ vọng |
|---|---|---|
| Keep-alive bình thường | Nhiều GET tuần tự | Connection được reuse khi hợp lệ |
| Max per-route=1 | Request A giữ response/body | Leased=1 khi A đang giữ |
| Request B đến cùng route | A vẫn giữ connection | B pending, chưa được gửi |
| B chờ quá acquisition timeout | Pool vẫn max | B thất bại trước khi gửi HTTP |
| A đóng body đúng | Hoàn tất response | Leased giảm, pending có thể được cấp |
| A quên đóng stream | Giữ response mở có chủ đích trong test | Pool starvation, pending tăng |
| Server `Connection: close` | Server không cho keep-alive | Connection discard, không xuất hiện idle reuse |
| Peer đóng idle socket | Load balancer/server đóng sau idle | Client phát hiện stale, xử lý có kiểm soát |
| Connect stall | Proxy/network fault injection | Connect timeout, không nhầm acquire |
| Server accept rồi trì hoãn headers | Handler phản hồi chậm | Response timeout |
| Gateway trả `504` | Response hoàn chỉnh HTTP 504 | Phân loại HTTP error có status |
| Per-route exhaustion | Route A đầy, B còn quota | Phân biệt route stats |
| Total exhaustion | Nhiều route chiếm hết total | Các route có thể cùng pending |
| Retry storm | Lỗi tạm thời, retry dồn dập | Queue giới hạn, không tăng vô hạn |
| Cancellation | Hủy request khi đang chờ/stream | Pool không giữ resource vô hạn |
| HTTP/2 concurrent streams | Nhiều streams trên connection | Không đồng nhất request với physical connection |
| Shutdown khi in-flight | Dừng ứng dụng có request đang chạy | Giải phóng resources đúng lifecycle |

### 16.2. Kịch bản Apache pool max=1

Dùng HTTP mock server điều khiển response body bằng latch:

1. Khởi tạo connection manager `maxConnTotal=1` và `maxConnPerRoute=1`.
2. Request A tới `/slow-body`; server trả headers nhưng cố ý giữ phần còn lại của body.
3. Client A giữ response stream mở có kiểm soát; quan sát `getTotalStats().getLeased()` gần 1 ở đúng thời điểm.
4. Request B tới cùng route; chưa có connection rảnh nên `getPending()` có thể tăng lên 1.
5. Giữ A quá acquisition timeout của B; B phải báo lỗi acquire, và mock server **không nhận request B**.
6. Đóng response A trong `finally`; gửi C để xác nhận pool hoạt động trở lại.
7. Kiểm tra không leak, không có pending kéo dài.

Không hard-code rằng `available=1` ngay sau khi A đóng: connection có thể đã được B/C mượn ngay hoặc bị server đóng. Quan trọng là tài nguyên được giải phóng đúng và request sau có thể tiến lên.

Dùng latch/barrier thay vì chỉ `Thread.sleep()` để tránh flaky tests; cleanup phải chạy kể cả khi assertion thất bại.

### 16.3. Tách acquisition, connect và response timeout khi test

- **Acquisition timeout:** pool max=1 và connection đang bị giữ; B chưa kịp gửi request.
- **Connect timeout:** cần mạng/proxy tạo **connect stall thực sự**. Handler ngủ sau khi accept TCP không kiểm tra loại timeout này.
- **Response timeout:** server nhận request rồi giữ response headers/body lâu hơn ngưỡng.
- **HTTP 504:** mock trả HTTP status 504; đây **không phải** exception timeout local.
- **TLS failure:** HTTPS mock có certificate không tin cậy; không tắt certificate verification trong production để qua test.

Đây là các failure mode khác nhau và cần các test khác nhau.

## 17. Tình huống tổng hợp: Inventory, Pricing và Payment

Một `OrderService` tích hợp ba đối tác:

| Route | Leased | Available | Pending | Max per route |
|---|---:|---:|---:|---:|
| Inventory | 20 | 0 | 45 | 20 |
| Pricing | 4 | 8 | 0 | 20 |
| Payment | 7 | 1 | 0 | 10 |

Inventory đang chạm max per route và có queue lớn. Không có bằng chứng từ bảng này rằng toàn bộ HTTP client đang thiếu tổng connections. Cách xử lý:

1. Kiểm tra response latency và thời gian giữ connection của Inventory.
2. Xem có stream response, batch fan-out hay retry dồn dập không.
3. Xác nhận hoạt động qua HTTP/1.1 hay HTTP/2 và metrics đếm đúng đối tượng.
4. Nếu Inventory thực sự có throughput capacity lớn hơn, cân nhắc tăng per-route max **trong giới hạn cho phép** và đo p95/p99.
5. Nếu downstream đã quá tải, giảm concurrency, thêm backoff/bulkhead/cache hợp lệ thường tốt hơn tăng pool.
6. Giữ policy Payment riêng; khi `POST` bị timeout, dùng idempotency/đối soát, không retry như GET Inventory.

Mẫu cấu hình khởi đầu **chỉ để minh họa**:

```text
Inventory:
  max per route:          20
  acquire timeout:       250 ms
  connect timeout:       600 ms
  response timeout:    1.200 ms
  retry: GET có giới hạn, backoff + jitter

Payment:
  max per route:          10
  acquire timeout:       200 ms
  connect timeout:       700 ms
  response timeout:    2.000 ms
  retry: phải theo idempotency contract
  timeout outcome: UNKNOWN, cần đối soát
```

Chọn số thật theo SLA, tải p95/p99, quota và capacity upstream; deadline nghiệp vụ còn phải tính cả thời gian chờ queue, retries, serialization và DB.

## 18. Những sai lầm thường gặp

1. **Cộng `leased + available + pending` thành số connections.** Pending là yêu cầu chờ.
2. **Coi leased đồng nghĩa đang truyền mạng.** Nó có thể chỉ đang giữ stream.
3. **Coi idle giống TCP TIME_WAIT.** Đây là hai tầng khác nhau.
4. **Chỉ xem total stats.** Route có thể cạn trước khi tổng pool đầy.
5. **Bỏ qua multiplexing HTTP/2.** Một connection có thể xử lý nhiều streams.
6. **Tăng pool khi chưa đo downstream.** Có thể làm upstream quá tải.
7. **Quên đóng response body.** Pool sẽ xuất hiện trạng thái starvation.
8. **Tăng connect timeout để chữa pending.** Acquire có thể chưa tới connect.
9. **Dùng idle TTL để giới hạn request đang chạy.** Idle không phải leased.
10. **Không giới hạn pending queue.** Backlog gây tăng latency và memory.
11. **Retry mọi timeout ngay lập tức.** Có thể tạo vòng khuếch đại tải.
12. **Đóng shared client/pool mỗi request.** Phá lifecycle, connection reuse.
13. **Dùng JDK HttpClient rồi giả định có PoolStats public.** API không tương đương Apache.
14. **Không kiểm tra release sau cancellation.** Resource có thể bị giữ bất thường.
15. **Coi HTTP 504 là acquire timeout.** HTTP status và lỗi client khác nhau.
16. **Dùng số request để suy ra physical connections trong HTTP/2.** Sai đơn vị đo.

## 19. Câu hỏi tự kiểm tra

1. Leased/active, available/idle và pending đếm những đối tượng gì?
2. Vì sao pending=50 không có nghĩa mở thêm 50 TCP sockets?
3. Khi max per route=20, leased=20, pending=10, request thứ 21 chờ ở đâu?
4. Idle connection có chắc còn sống khi được dùng lại không?
5. Khi response stream chưa đóng, vì sao connection có thể vẫn leased?
6. Max total khác max per route ở điểm nào?
7. Vì sao tổng pool còn capacity nhưng một route vẫn pending?
8. `PoolingHttpClientConnectionManager.getTotalStats()` có các trường gì?
9. HTTP/2 multiplexing làm thay đổi cách liên hệ request và physical connection ra sao?
10. Pending acquisition timeout khác connect timeout và response timeout như thế nào?
11. Idle timeout, connection TTL và response timeout có vai trò khác nhau ra sao?
12. Tính \(L=\lambda W\) như thế nào khi tải 100 rps và connection hold time 200ms?
13. Vì sao tăng max connections không phải luôn là cách sửa pending cao?
14. Tại sao Java 21 HttpClient không expose PoolStats như Apache classic?
15. Semaphore bao quanh JDK HTTP call giới hạn điều gì?
16. Với response streaming, thời điểm release permit nên là lúc nào?
17. Khi gateway trả 504, vì sao không được ghi nhận như local connect timeout?
18. Khi request B pending acquire và chưa được gửi, upstream đã nhận B chưa?
19. Timeout của POST thanh toán có cho biết server rollback không?
20. Ai có trách nhiệm đóng custom Reactor Netty ConnectionProvider?
21. Vì sao handler mock ngủ sau khi accept connection không kiểm tra connect timeout?
22. Test nào chứng minh response được release và request tiếp theo có thể chạy?
23. Những metric nào hữu ích để chẩn đoán pool saturation?
24. Vì sao tránh dùng raw URI/customer ID làm nhãn metric?
25. Khi nào cần tách pool hoặc bulkhead theo upstream?

**Ghi nhớ:** **Leased/active** biểu thị connection đang được sử dụng hoặc giữ cho HTTP exchange; **available/idle** là connection nhàn rỗi có thể tái sử dụng; **pending** là yêu cầu đang đợi pool cấp connection. Apache HttpClient 5 classic cho phép quan sát bằng `PoolStats` ở cấp tổng/theo route; Reactor Netty dùng `ConnectionProvider` và metrics; JDK HttpClient không có API PoolStats public tương đương. Cần cấu hình acquisition/connect/response timeout đúng giai đoạn, đóng response đúng lifecycle, kiểm soát concurrency/retry, hiểu HTTP/2 multiplexing và kiểm thử các trạng thái qua HTTP transport thật. Khi các chỉ số này được đọc đúng, pool trở thành công cụ bảo vệ hệ thống tích hợp thay vì hàng đợi che giấu lỗi.
