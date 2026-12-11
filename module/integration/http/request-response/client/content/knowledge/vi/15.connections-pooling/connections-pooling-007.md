# Dọn kết nối hết hạn và xử lý stale connection

Một ứng dụng tích hợp gọi API đối tác qua HTTPS, trung bình vài trăm request mỗi giây. Ban ngày mọi thứ hoạt động bình thường; sau một khoảng ít truy cập, request đầu tiên bất ngờ gặp `Connection reset` hoặc `NoHttpResponseException`, còn request tiếp theo thường thành công. Người vận hành tăng thời gian chờ và số kết nối trong pool nhưng lỗi vẫn lặp lại. Nguyên nhân có thể là một **kết nối đang nằm trong pool đã bị server, load balancer hoặc thiết bị mạng đóng trong lúc nhàn rỗi**; client chưa biết điều đó và thử dùng lại.

Bài thuộc chương **Kết nối và pool** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**: thiết kế HTTP client tin cậy từ URI, headers, method, response và xác thực đến timeout, retry, connection management, quan sát và kiểm thử các sự cố mạng. Trọng tâm là **dọn kết nối hết hạn (expired/idle eviction), phát hiện và xử lý stale connection**, đồng thời bảo toàn an toàn nghiệp vụ khi phải thử gửi lại request.

Các ví dụ Java sử dụng Apache HttpClient 5, Spring RestClient, OkHttp, Reactor Netty/WebClient và JDK HttpClient. API cấu hình có thể thay đổi theo phiên bản; phải đối chiếu dependency và runtime đang triển khai. Các giá trị thời gian, giới hạn pool trong bài là **ví dụ để phân tích**, không phải con số chuẩn dùng cho mọi hệ thống.

## 1. Vì sao tái sử dụng kết nối vừa hữu ích vừa có rủi ro?

Mỗi kết nối mới có thể phải qua DNS, TCP handshake, TLS handshake, xác thực proxy và thương lượng HTTP. **Keep-alive/connection pooling** cho phép nhiều request tái sử dụng kết nối, giảm độ trễ và áp lực CPU/socket. Đổi lại, client phải quản lý một tập kết nối tồn tại lâu hơn vòng đời của request.

```mermaid
flowchart LR
    R["HTTP request mới"] --> P{"Pool có kết nối dùng được?"}
    P -->|Có| B["Lease/reuse connection"]
    P -->|Không| N["Tạo TCP/TLS connection"]
    B --> X["Gửi request"]
    N --> X
    X --> Y{"Response đã tiêu thụ,<br/>kết nối còn có thể tái sử dụng?"}
    Y -->|Có| I["Trả về pool: idle"]
    Y -->|Không| C["Đóng/loại connection"]
    I --> P
```

Khi response được đóng/tiêu thụ đúng cách, transport mới có điều kiện xác định kết nối có thể quay về pool. Nếu ứng dụng bỏ quên response body hoặc giữ stream quá lâu, kết nối có thể vẫn đang **leased/in use**, dù nghiệp vụ tưởng request đã xong.

Một socket nằm trong pool không có nghĩa là socket đó sẽ luôn hoạt động. Server có thể đóng kết nối sau idle timeout; NAT/firewall có thể bỏ trạng thái; load balancer có thể thay backend; server có thể gửi tín hiệu graceful shutdown; client có thể chỉ phát hiện sự cố khi thử đọc/ghi tiếp.

## 2. Phân biệt idle, expired, stale và broken

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Idle connection** | Kết nối không đang phục vụ request và có thể đang chờ trong pool | Response GET đã đọc/đóng, socket được giữ để sử dụng lần sau |
| **Idle time** | Thời gian kết nối không được dùng | Socket nhàn rỗi 48 giây |
| **Max idle time / idle eviction** | Chính sách client loại kết nối nhàn rỗi quá lâu | Quá 40 giây không dùng thì đóng |
| **TTL / max connection lifetime** | Tuổi tối đa của kết nối tính từ lúc tạo, bất kể đã được dùng lại bao nhiêu lần | Kết nối tạo từ 5 phút trước sẽ không được tiếp tục tái sử dụng khi hết hạn |
| **Expired connection** | Kết nối đã vượt TTL, hạn keep-alive hoặc chính sách hết hạn của pool | Kết nối quá tuổi 5 phút |
| **Stale connection** | Socket vẫn có vẻ còn trong pool nhưng phía đối diện hoặc mạng đã làm nó không còn sử dụng được | LB âm thầm xóa trạng thái idle; request kế tiếp gặp reset |
| **Broken/closed connection** | Kết nối đã có lỗi/được xác định không dùng tiếp | Read EOF, reset, write failure |
| **Leased/active connection** | Kết nối đang được dùng/giữ bởi một request hoặc stream | Download dài chưa đóng body |
| **Pending acquire** | Request đang chờ lấy kết nối vì pool đạt giới hạn | 100 request tranh 20 connections |

**Idle không đồng nghĩa stale**: một kết nối mới idle 1 giây thường vẫn tốt. **Expired không đồng nghĩa đã gặp lỗi mạng**: pool có thể chủ động loại kết nối hết hạn ngay trước khi nó được dùng. **Stale không nhất thiết đã quá TTL**: LB có thể đóng một kết nối mới tạo cách đây 30 giây dù TTL là 5 phút.

### 2.1. Vì sao stale connection vẫn nằm trong pool?

```mermaid
sequenceDiagram
    participant C as HTTP client / pool
    participant L as Load balancer / NAT
    participant S as API server
    C->>L: TCP/TLS connection và GET
    L->>S: Forward request
    S-->>C: HTTP 200 và response hoàn tất
    Note over C: Socket chuyển về trạng thái idle
    Note over L: Idle timeout hoặc network state bị xóa
    L--xC: FIN/RST có thể đến muộn hoặc không đến client
    Note over C: Pool vẫn thấy connection khả dụng
    C->>L: Tái sử dụng connection cho request mới
    L--xC: EOF / reset / broken pipe
    Note over C: Loại connection lỗi; request có thể thất bại
```

FIN/RST được nhận và xử lý đúng có thể cho phép client loại kết nối mà không làm request thất bại. Khó khăn nằm ở trường hợp **trạng thái lỗi chưa được phát hiện**, hoặc lỗi xảy ra *giữa lúc kiểm tra socket và lúc gửi request*. Đây là một cuộc đua thời gian tự nhiên của hệ thống phân tán.

## 3. Những đồng hồ thời gian dễ bị nhầm

Giả sử:

- API gateway đóng connection khi **idle 60 giây**.
- Client giữ connection idle tối đa **45 giây**.
- TTL của connection là **5 phút**.
- Pool xem xét eviction theo cơ chế nền của thư viện.
- HTTP request có response timeout riêng theo SLA.

```mermaid
flowchart TD
    A["Connection tạo lúc t=0"] --> B["GET xong t=2s"]
    B --> C["Idle từ t=2s"]
    C --> D{"Có request tái sử dụng?"}
    D -->|Có trước idle limit| E["Reset idle-age theo hành vi pool"]
    D -->|Không; vượt 45s idle| F["Client loại idle connection"]
    E --> G{"Đã vượt TTL 5 phút?"}
    G -->|Có| H["Không tái sử dụng connection hết hạn"]
    G -->|Không| C
    F --> I["Request sau mở connection mới"]
    H --> I
```

Đặt idle limit của client **ngắn hơn** ngưỡng server/LB đã biết là một cách giảm việc client dùng socket đã bị phía kia đóng. Ví dụ 45 giây so với 60 giây cho khoảng đệm 15 giây. Tuy nhiên:

1. Khoảng đệm phải xét jitter, đồng hồ, proxy nhiều tầng và chính sách thực tế; không coi 45/60 là quy tắc phổ quát.
2. Có thể tồn tại **nhiều idle timeout**: load balancer, ingress, upstream server, NAT, firewall và client.
3. Eviction nền thường là **best effort** theo chu kỳ, không bảo đảm đúng mili giây thứ 45 thì socket đã biến mất.
4. Một kết nối có thể bị đóng bất ngờ **ngay sau khi validation thành công**; cleanup không thể bảo đảm 0 lỗi.
5. HTTP/2 có multiplexed streams và những tín hiệu như GOAWAY, nhưng vẫn bị ảnh hưởng bởi shutdown, idle timeout và thiết bị mạng.

### 3.1. Năm loại thời gian khác nhau

| Cơ chế | Bắt đầu đo từ đâu? | Kết thúc/giới hạn điều gì? | Không thay thế |
| --- | --- | --- | --- |
| **Connection TTL** | Lúc connection được tạo | Tuổi tối đa được giữ để tái sử dụng | Idle timeout, read timeout |
| **Max idle time** | Lúc connection không còn active | Thời gian nằm nhàn rỗi trong pool | TTL |
| **Connection acquisition timeout** | Request bắt đầu chờ một connection rảnh | Thời gian chờ lease từ pool | TCP connect timeout |
| **Connect timeout** | Bắt đầu thiết lập kết nối mới | Chờ TCP/transport connect theo implementation | Chờ pool, phản hồi HTTP |
| **Read/response timeout** | Giai đoạn nhận response/đọc dữ liệu theo transport | Chờ server/body | TTL/eviction |
| **Overall deadline** | Khi bắt đầu ý định nghiệp vụ | Toàn bộ request, queue, retry và backoff | Không được thay bằng một timeout cục bộ |

Nếu pool hết slot, request có thể **chờ acquisition** trước khi bắt đầu TCP connect; tăng connect timeout sẽ không giải quyết vấn đề. Nếu socket stale bị phát hiện khi đọc response, việc tăng read timeout có thể chỉ làm request thất bại muộn hơn. Cần đo đúng giai đoạn chờ.

### 3.2. `Keep-Alive` không phải phép bảo đảm

Trong HTTP/1.1, persistent connection thường là mặc định nếu không có chỉ thị đóng. Header `Connection: close` hoặc `Keep-Alive: timeout=...` có thể ảnh hưởng việc giữ kết nối tùy server và client. Không nên giả định mọi transport tuân thủ cùng một cách hay tất cả header đều áp dụng qua proxy.

Với HTTP/2, không dùng `Connection: keep-alive` theo logic hop-by-hop HTTP/1.1 để “ép tái sử dụng”; HTTP/2 có cơ chế quản lý connection/stream riêng. PING/health checking cũng không miễn trừ nhu cầu xử lý reset hoặc GOAWAY.

## 4. Bốn cơ chế bổ trợ nhau

| Cơ chế | Khi hoạt động | Giúp được gì? | Giới hạn |
| --- | --- | --- | --- |
| **Evict expired** | Theo lịch hoặc trước lúc lease | Không dùng connection đã vượt TTL/expiry | Không dự đoán được mọi đóng kết nối từ mạng |
| **Evict idle** | Trong lần quét pool, hoặc khi pool tự quyết định | Loại connection ít dùng, giảm stale và footprint | Có thể tốn thêm handshake/TLS khi tải trở lại |
| **Validate after inactivity** | Trước khi tái sử dụng connection đã idle lâu | Phát hiện một số socket đã chết | Không phát hiện mọi sự cố; có chi phí và race |
| **Fail-fast + retry có điều kiện** | Khi lỗi vẫn xảy ra trong request | Khôi phục một số sự cố thực sự tạm thời | Không an toàn cho mọi POST/PATCH và body streaming |

Không có một thông số “staleTimeout” duy nhất giải quyết tất cả. Chính sách tốt là **giảm nguy cơ tái sử dụng socket hỏng, phát hiện nhanh khi hỏng và chỉ thử lại nếu an toàn**.

### 4.1. Thứ tự xử lý hợp lý khi mượn connection

```mermaid
flowchart TD
    A["Request cần connection"] --> B{"Pool còn kết nối rảnh?"}
    B -->|Không| C["Chờ pool / tạo connection mới<br/>trong hạn mức"]
    B -->|Có| D{"Hết TTL hoặc quá idle policy?"}
    D -->|Có| E["Loại connection cũ"] --> C
    D -->|Không| F{"Library có stale check<br/>sau inactivity?"}
    F -->|Có| G{"Kết nối có vẻ hợp lệ?"}
    G -->|Không| E
    G -->|Có| H["Thử gửi request"]
    F -->|Không| H
    C --> H
    H --> I{"I/O thành công?"}
    I -->|Có| J["Đọc/đóng response;<br/>quyết định reuse"]
    I -->|Không| K["Loại broken connection,<br/>phân loại lỗi"]
    K --> L{"Có được retry?"}
    L -->|Có, còn deadline| M["Lần thử mới / connection khác"]
    L -->|Không| N["Trả lỗi có ngữ cảnh"]
```

**Validation không khóa được tương lai của socket.** Một socket được coi là hợp lệ lúc `t0` vẫn có thể bị LB đóng ngay tại `t0 + 1ms`. Phải thiết kế adapter để lỗi I/O còn lại không dẫn tới xử lý nghiệp vụ sai.

## 5. Apache HttpClient 5: cấu hình TTL, stale check và eviction

Apache HttpClient 5 cung cấp `PoolingHttpClientConnectionManager` và cấu hình quản lý connection tương đối tường minh. Đây là lựa chọn thường gặp phía dưới **Spring RestClient/RestTemplate** khi ứng dụng cần giới hạn pool, proxy và TLS nâng cao.

Ví dụ dùng Apache HttpClient **5.x** (package `org.apache.hc.*`), **không phải 4.x** (package `org.apache.http.*`):

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connectionConfig = ConnectionConfig.custom()
    .setTimeToLive(TimeValue.ofMinutes(5))
    .setValidateAfterInactivity(TimeValue.ofSeconds(2))
    .build();

PoolingHttpClientConnectionManager pool =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setMaxConnTotal(100)
        .setMaxConnPerRoute(20)
        .setDefaultConnectionConfig(connectionConfig)
        .build();

RequestConfig requestConfig = RequestConfig.custom()
    .setConnectionRequestTimeout(Timeout.ofSeconds(2))
    .setResponseTimeout(Timeout.ofSeconds(5))
    .build();

CloseableHttpClient apacheClient = HttpClients.custom()
    .setConnectionManager(pool)
    .setDefaultRequestConfig(requestConfig)
    .evictExpiredConnections()
    .evictIdleConnections(TimeValue.ofSeconds(45))
    .build();
```

### 5.1. Ý nghĩa từng cấu hình

| Thiết lập | Ví dụ | Cách hiểu |
| --- | --- | --- |
| `setMaxConnTotal(100)` | Tổng tối đa 100 connections | Giới hạn pool, không phải 100 threads |
| `setMaxConnPerRoute(20)` | Tối đa 20 connections cho một route | Tránh một upstream chiếm mọi slot |
| `ConnectionConfig.setTimeToLive(5m)` | TTL 5 phút | Không tiếp tục tái sử dụng connection quá tuổi |
| `setValidateAfterInactivity(2s)` | Nếu rảnh đủ lâu, kiểm tra khi lease | Giảm reuse một số stale socket; không bảo đảm tuyệt đối |
| `evictExpiredConnections()` | Đóng expired connections | Tránh giữ socket hết hạn trong pool quá lâu |
| `evictIdleConnections(45s)` | Đóng connections idle quá 45 giây | Cần đặt dựa trên chính sách upstream |
| `setConnectionRequestTimeout(2s)` | Chờ connection lease tối đa 2 giây | Bảo vệ khi pool đầy; khác với TCP connect |
| `setResponseTimeout(5s)` | Chờ response theo Apache RequestConfig | Không phải deadline end-to-end có retry |

**Chú ý phiên bản:** API `ConnectionConfig` và builder của Apache HC5 thay đổi giữa các minor version; phải xác nhận đúng tổ hợp dependency của dự án. `setResponseTimeout` khác với một “read toàn bộ body phải xong sau đúng 5 giây” trong mọi transport; cần kiểm thử response chậm/streaming. Ví dụ chưa khai báo riêng connect timeout của TCP; phải cấu hình tại request factory/connection layer đang dùng theo version.

### 5.2. Một pool lớn hơn không tự sửa stale connection

Nếu mỗi connection nhàn rỗi bị LB đóng sau 60 giây, mở 500 connections thay vì 50 chỉ tạo thêm nhiều socket có thể stale. Tăng `maxConnTotal` có ích khi có chứng cứ **pool pending** là nút thắt, không phải khi lỗi chủ yếu do reuse sau idle.

### 5.3. Vai trò của validation after inactivity

Apache HC5 có thể kiểm tra connection nếu nó đã idle quá ngưỡng `validateAfterInactivity` trước khi tái sử dụng. Ngưỡng nhỏ như 2 giây **không có nghĩa cứ 2 giây pool sẽ ping tất cả connections**. Đây là mốc quyết định *khi lease có cần validation*; chi phí và cách xác minh phụ thuộc implementation.

Đặt ngưỡng quá thấp có thể tăng kiểm tra không cần thiết; quá cao có thể bỏ qua stale socket. Đánh giá theo độ ổn định mạng, tốc độ reuse và số lỗi sau idle. Không cấu hình “validate mỗi request” chỉ vì một lỗi hiếm gặp mà chưa đo ảnh hưởng tải.

### 5.4. Quản lý vòng đời và thread dọn pool

Khi sử dụng các tiện ích `evictExpiredConnections`/`evictIdleConnections` của `HttpClients.custom()`, client có thể sở hữu công việc nền phục vụ eviction. Phải **đóng `CloseableHttpClient` theo vòng đời ứng dụng** để giải phóng connection manager và công việc phụ trợ; không tạo một client + eviction thread mới cho mỗi request.

Nếu cấu hình **shared connection manager**, một số cơ chế eviction/đóng của builder sẽ khác hoặc không có hiệu lực vì client không sở hữu pool. Hãy xác định ai sở hữu và ai đóng manager; đừng để hai module đóng chung một pool trong khi module kia còn request.

### 5.5. Quan sát tình trạng pool

```java
import org.apache.hc.core5.pool.PoolStats;

PoolStats stats = pool.getTotalStats();
int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int max = stats.getMax();

// Xuất gauges an toàn theo tên client/đối tác, không theo raw URL.
```

Với adapter có nhiều route, có thể quan sát per-route khi implementation cung cấp API phù hợp. `pending > 0` kéo dài và `leased` gần `max` là dấu hiệu áp lực pool; còn lỗi reset tập trung sau idle với `pending ≈ 0` lại gợi ý kiểm tra stale/idle policy trước.

## 6. Gắn Apache HttpClient 5 vào Spring RestClient

Spring RestClient là API **đồng bộ**. Nó có thể sử dụng `HttpComponentsClientHttpRequestFactory` để tái sử dụng transport Apache HC5 đã cấu hình.

Ví dụ Spring Boot:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerRestClientConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient partnerApacheClient() {
        ConnectionConfig config = ConnectionConfig.custom()
            .setTimeToLive(TimeValue.ofMinutes(5))
            .setValidateAfterInactivity(TimeValue.ofSeconds(2))
            .build();

        PoolingHttpClientConnectionManager manager =
            PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(config)
                .build();

        return HttpClients.custom()
            .setConnectionManager(manager)
            .evictExpiredConnections()
            .evictIdleConnections(TimeValue.ofSeconds(45))
            .build();
    }

    @Bean("partnerRestClient")
    RestClient partnerRestClient(
            RestClient.Builder builder,
            CloseableHttpClient partnerApacheClient) {

        var factory =
            new HttpComponentsClientHttpRequestFactory(partnerApacheClient);
        factory.setConnectionRequestTimeout(2_000);

        return builder
            .requestFactory(factory)
            .baseUrl("https://api.partner.example")
            .build();
    }
}
```

Ví dụ dựa trên Spring Framework/Boot và Apache HC5 tương thích. Phần timeout cụ thể của `HttpComponentsClientHttpRequestFactory` có thể thay đổi theo bản Spring; kiểm tra API version. Mã trên đặt pool/TTL/eviction; **chưa giải quyết đầy đủ connect timeout, TLS/mTLS, proxy, overall deadline và per-partner retry**. Những chính sách đó vẫn phải được thiết kế trong ứng dụng.

`CloseableHttpClient` là bean sở hữu manager trong ví dụ; Spring gọi `close()` khi dừng context. Không đóng bean này ở cuối một method GET, và không đóng nó trong khi request khác vẫn đang chạy. Khi ứng dụng có nhiều đối tác, cân nhắc pool riêng hay pool dùng chung dựa trên yêu cầu cô lập quota, TLS/proxy và vòng đời.

**Đừng coi `RestClient` tự dọn socket theo những thông số vừa đặt nếu ứng dụng thực tế vẫn đang dùng request factory khác.** Hãy dùng integration test/metrics để xác nhận HTTP transport đã được wire vào đúng client.

## 7. OkHttp: max idle connections không phải max total connections

OkHttp có `ConnectionPool` để giữ những connection có thể tái sử dụng. Ví dụ:

```java
import java.util.concurrent.TimeUnit;
import okhttp3.ConnectionPool;
import okhttp3.OkHttpClient;

ConnectionPool pool =
    new ConnectionPool(10, 45, TimeUnit.SECONDS);

OkHttpClient client = new OkHttpClient.Builder()
    .connectionPool(pool)
    .connectTimeout(2, TimeUnit.SECONDS)
    .readTimeout(5, TimeUnit.SECONDS)
    .callTimeout(8, TimeUnit.SECONDS)
    .build();
```

Ở constructor trên:

- `10` là **số kết nối idle tối đa mà pool giữ**, **không phải** trần tuyệt đối của mọi kết nối đang active.
- `45 giây` là thời gian giữ một connection idle trước khi nó trở thành ứng viên dọn.
- OkHttp có cơ chế cleanup nội bộ; không cần viết một scheduled job gọi `evictAll()` liên tục.
- `connectTimeout`, `readTimeout` và `callTimeout` bảo vệ các giai đoạn khác nhau; không được hiểu là thời gian connection tồn tại trong pool.

### 7.1. Đóng response để connection thực sự được giải phóng

```java
import okhttp3.Request;
import okhttp3.Response;

Request request = new Request.Builder()
    .url("https://api.partner.example/v1/orders/42")
    .get()
    .build();

try (Response response = client.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IllegalStateException(
            "Unexpected partner HTTP " + response.code());
    }
    String body = response.body() == null
        ? "" : response.body().string();
    // Phân loại body rỗng theo hợp đồng API.
}
```

Đọc `response.body().string()` chỉ phù hợp body nhỏ, có giới hạn. Với download lớn, phải đọc theo stream và đóng `Response` khi xong. Không đóng response có thể giữ connection leased/không tái sử dụng, làm tăng số socket, độ trễ và lỗi pool dưới tải.

### 7.2. `evictAll()` dùng lúc nào?

```java
int total = pool.connectionCount();
int idle = pool.idleConnectionCount();

// Chỉ gọi trong tình huống có chủ đích, ví dụ shutdown/debug.
pool.evictAll();
```

`ConnectionPool.evictAll()` loại **các kết nối đang idle**, không phải lệnh hủy an toàn mọi request đang in-flight. Nó không nên được gọi sau mỗi request hoặc khi vừa thấy một `503`; làm vậy triệt tiêu connection reuse, tăng TLS handshake và có thể làm quá tải đối tác. Việc dọn tự động theo idle limit thường thích hợp hơn.

### 7.3. OkHttp retry on connection failure

OkHttp có `retryOnConnectionFailure(...)` để xử lý một số tình huống phục hồi kết nối, thường được bật theo mặc định ở các phiên bản phổ biến. **Đây không phải retry policy nghiệp vụ tổng quát** cho `429`, `503` hoặc POST tạo thanh toán.

Việc OkHttp có thể tự khôi phục một số kết nối hỏng có thể làm số request quan sát ở tầng mạng khác với số lần ứng dụng gọi `newCall(...)`. Khi thêm Resilience4j/Spring Retry phía ngoài, phải đo **tổng số attempt** ở stub server và đảm bảo thao tác có idempotency phù hợp.

## 8. Reactor Netty và Spring WebClient

Với **WebClient sử dụng Reactor Netty**, `ConnectionProvider` quản lý pool và các chính sách như idle time, max life time, số kết nối, thời gian chờ acquisition.

Ví dụ:

```java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider provider =
    ConnectionProvider.builder("partner-orders")
        .maxConnections(80)
        .pendingAcquireMaxCount(160)
        .pendingAcquireTimeout(Duration.ofSeconds(2))
        .maxIdleTime(Duration.ofSeconds(45))
        .maxLifeTime(Duration.ofMinutes(5))
        .evictInBackground(Duration.ofSeconds(15))
        .build();

HttpClient transport = HttpClient.create(provider)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
    .responseTimeout(Duration.ofSeconds(5));

WebClient client = WebClient.builder()
    .clientConnector(new ReactorClientHttpConnector(transport))
    .baseUrl("https://api.partner.example")
    .build();
```

Đoạn mã minh họa Reactor Netty 1.x API được sử dụng với Spring Boot 3.x; kiểm tra đúng version. `maxConnections` thường áp dụng theo connection pool/remote endpoint mà provider quản lý, không thay cho giới hạn RPS, và `pendingAcquireMaxCount` hạn chế số request đang chờ lease.

### 8.1. Phân biệt hai ngưỡng thời gian

`maxIdleTime(45s)` giới hạn thời gian rảnh; `maxLifeTime(5m)` giới hạn tổng tuổi. Một connection vừa được reuse liên tục có idle rất nhỏ nhưng vẫn có thể vượt max life time. Ngược lại, một connection mới tạo 50 giây trước đã idle 46 giây có thể bị loại vì idle limit dù chưa gần TTL.

`evictInBackground(15s)` cho phép dọn kết nối theo chu kỳ nền khi API/runtime hỗ trợ. Không hiểu nó là bảo đảm tất cả socket bị dọn đúng sau 15 giây hay là một request health check gửi đến đối tác mỗi 15 giây.

### 8.2. WebClient reactive vẫn cần kiểm soát response và tài nguyên

```java
import reactor.core.publisher.Mono;

Mono<OrderDto> result = client.get()
    .uri("/v1/orders/{id}", "42")
    .retrieve()
    .bodyToMono(OrderDto.class);
```

Thông thường, pipeline sẽ xử lý body và quản lý tài nguyên khi subscribe. Nhưng nếu dùng `exchangeToMono`/`exchangeToFlux`, cần tiêu thụ hoặc release body theo đúng API; nếu giữ một `Flux<DataBuffer>` mà không release buffer trong đường xử lý đặc biệt, có thể tạo memory leak/bottleneck dù connection pool đã cấu hình tốt.

`ConnectionProvider` tùy chỉnh nên được quản lý theo vòng đời ứng dụng và **dispose có trật tự** khi không còn request dùng pool. Không tạo provider mới cho từng request; cũng không tùy tiện dispose global Reactor Netty resources đang được nhiều WebClient sử dụng.

### 8.3. Không gọi `block()` trên event-loop để đợi connection

WebClient là reactive, nhưng gọi `block()` trên Netty event loop có thể gây deadlock/thread starvation. Nếu ứng dụng có nhu cầu đồng bộ, chọn ranh giới imperative hợp lý hoặc dùng `RestClient` và thread pool được giới hạn. Số `maxConnections` lớn không sửa được lỗi block event loop.

## 9. JDK HttpClient: giới hạn API công khai và keep-alive nội bộ

`java.net.http.HttpClient` có cơ chế tái sử dụng kết nối nội bộ. Tuy nhiên, với **JDK 11** API public không cung cấp trực tiếp các phương thức giống `PoolingHttpClientConnectionManager.setValidateAfterInactivity(...)` hoặc `evictIdleConnections(...)` để tùy chỉnh từng client.

```java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .version(HttpClient.Version.HTTP_2)
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(java.net.URI.create(
        "https://api.partner.example/v1/orders/42"))
    .timeout(Duration.ofSeconds(8))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString());
```

**Không có** builder method chuẩn `maxIdleConnections(...)` hay `evictStaleConnections(...)` ở JDK HttpClient tương tự OkHttp/Apache HC5. Một số phiên bản JDK có system properties **đặc thù implementation** liên quan keep-alive, nhưng phạm vi và cách áp dụng cần kiểm tra tài liệu phiên bản; tránh biến chúng thành hợp đồng code portable hoặc tùy biến “per partner” khi thực tế chúng tác động toàn tiến trình.

Đối với các bản JDK mới hơn, API quản lý vòng đời của `HttpClient` đã phát triển so với JDK 11; không sao chép hướng dẫn `close()/shutdown()` từ phiên bản mới vào source target JDK 11 nếu phương thức chưa tồn tại.

Khi cần kiểm soát eviction/stale validation thật tường minh, cân nhắc transport cung cấp API pool phù hợp thay vì thao tác lên internals của JDK qua reflection. **Dù chọn library nào**, request đã gửi có thể gặp reset đột ngột; xử lý lỗi và retry an toàn vẫn cần thiết.

## 10. HTTP/1.1 so với HTTP/2: stale không biến mất

| Đặc tính | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Tái sử dụng kết nối | Nhiều request tuần tự/điều phối qua keep-alive, tùy client | Nhiều streams có thể đồng thời trên một TCP/TLS connection |
| Hết idle timeout | Có thể đóng socket được giữ trong pool | Cũng có thể đóng connection nếu không có traffic/keepalive |
| Server shutdown | FIN/RST hoặc đóng connection | Có thể dùng `GOAWAY` để ngừng nhận stream mới, rồi đóng |
| Lỗi trên một connection | Ảnh hưởng request sử dụng socket đó | Có thể ảnh hưởng nhiều stream đang hoạt động |
| Số TCP connections cần thiết | Phụ thuộc concurrency/limits | Có thể ít hơn nhờ multiplexing, tùy max concurrent streams |
| TTL và eviction | Cần có chính sách phù hợp | Vẫn cần quản lý tuổi và thay connection khi thích hợp |

Không thể tính concurrency của HTTP/2 chỉ bằng “một request = một TCP connection”. Một pool có 10 TCP connections HTTP/2 có thể phục vụ nhiều hơn 10 requests đồng thời nếu giới hạn stream và transport cho phép. Ngược lại, pool có nhiều socket idle không chứng minh upstream xử lý nhanh.

Nếu load balancer phát `GOAWAY`, client phù hợp có thể tạo connection mới cho request/stream tiếp theo; nhưng việc GOAWAY hoặc mất socket giữa chừng vẫn có các quy tắc riêng về request nào đã được xử lý. Không tự retry thao tác không idempotent chỉ vì nhìn thấy lỗi connection.

## 11. Stale connection khác với pool exhaustion

Hai nhóm lỗi thường bị trộn trong incident report:

| Dấu hiệu | Stale/reuse sau idle | Pool exhaustion |
| --- | --- | --- |
| Khi xuất hiện | Request đầu sau khoảng idle, deploy/restart upstream | Đỉnh tải hoặc downstream chậm kéo dài |
| Exception thường gặp | EOF, reset, broken pipe, no response; đôi khi premature close | Chờ lease quá hạn, pending acquire timeout |
| Pool metrics | Có idle/available, pending thấp; lỗi sau reuse | Leased gần max, pending cao, time-to-acquire tăng |
| Thử request ngay sau đó | Thường thành công trên connection mới (không bảo đảm) | Có thể tiếp tục chờ vì thiếu slot |
| Điều chỉnh đầu tiên | Kiểm tra upstream idle timeout, eviction, validation | Kiểm tra leak, latency, max per route, concurrency/backpressure |
| Sai lầm phổ biến | Tăng số connection hoặc tăng response timeout | Evict mọi idle socket sau mỗi request |

Một **response body chưa đóng** gây tình trạng connection bị giữ lâu. Nó có thể biểu hiện như “pool thiếu kết nối” mà không liên quan stale sau idle. Trước khi tăng pool, hãy kiểm tra lifecycle của `Response`, streaming download và callback reactive.

### 11.1. Khả năng xảy ra lỗi khác

Không phải mọi `Connection reset` đều bắt nguồn từ stale pool. Các nguyên nhân khác gồm:

- Server crash, deploy/rolling restart hoặc overload giữa request.
- Load balancer thay backend hoặc chủ động reset các connection đang active.
- NAT table cạn, firewall policy, proxy lỗi hoặc network flap.
- TLS certificate rotation hoặc handshake mismatch trên **kết nối mới**.
- Server đóng khi nhận header/body sai hợp đồng.
- Client hủy request/timeout, khiến một phía quan sát reset.

Vì vậy cần đối chiếu **thời điểm reuse, idle duration, connect/TLS events, status có/không, pool metrics và log gateway**. Không kết luận từ một dòng exception.

## 12. Retry khi reuse thất bại: an toàn là ranh giới bắt buộc

Stale connection thường được nhắc đến cùng gợi ý “retry một lần”. Gợi ý đó **chỉ an toàn nếu có đủ ngữ cảnh**.

```mermaid
flowchart TD
    A["Socket bị lỗi lúc gửi/đọc"] --> B{"Có biết request đã<br/>được server xử lý chưa?"}
    B -->|Chắc chắn chưa gửi HTTP request| C["Có thể mở connection mới;<br/>kiểm tra deadline"]
    B -->|Đã gửi hoặc không biết| D{"Hợp đồng retry an toàn?"}
    D -->|GET/HEAD safe, lỗi tạm thời| E["Retry có giới hạn"]
    D -->|POST/PATCH có idempotency key/đối soát| F["Theo contract chống trùng"]
    D -->|Không| G["Không tự gửi lại;<br/>trả trạng thái chưa xác định"]
    C --> H["Bảo đảm budget và không chồng retry"]
    E --> H
    F --> H
```

### 12.1. Reset khi gửi POST không chứng minh chưa commit

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Payment API
    C->>S: POST /payments (idempotency-key K)
    S->>S: Commit giao dịch
    S--xC: Response bị mất vì connection reset
    Note over C: Client chỉ quan sát IOException;<br/>không biết giao dịch đã được tạo
    C->>S: Tra cứu/đối soát theo K nếu API hỗ trợ
    S-->>C: Trạng thái thực của giao dịch
```

Với POST thanh toán, gửi lại một body giống hệt **không tự chống trùng**. Phải có idempotency key được server hỗ trợ hoặc endpoint kiểm tra trạng thái theo mã ý định; không tự sinh key mới khi retry cùng nghiệp vụ.

### 12.2. Ma trận retry gắn với phương thức và lỗi

| Tình huống | Có thể retry? | Điều kiện |
| --- | --- | --- |
| GET sau reuse gặp reset, không có response | Thường có thể | Số lần hữu hạn, lỗi thật sự tạm thời, còn deadline |
| HEAD gặp network failure | Thường có thể | Không vi phạm quota và chính sách upstream |
| PUT cùng payload, cùng URI | Có thể theo semantics idempotent | Xét `If-Match`, lost update và body replay |
| DELETE nhận reset rồi `404` ở lần sau | Theo hợp đồng | “Đã vắng mặt” có thể là trạng thái hoàn tất, nhưng không luôn vậy |
| POST tạo thanh toán sau reset | Không mặc định | Idempotency key/đối soát |
| PATCH cộng thêm số lượng | Không mặc định | Chỉ khi hợp đồng chống trùng/phép toán idempotent |
| Body upload stream một lần | Có thể không | Phải tái tạo nguồn bytes đúng trước retry |
| `503` có `Retry-After` | Không tự động | Tôn trọng budget, method, server contract |
| TLS hostname/certificate mismatch | Thường không | Lỗi cấu hình cố định không giải quyết bằng retry |

**Retry budget phải bao gồm các tầng:** transport có thể tự khôi phục kết nối, HTTP client retry, Resilience4j/Spring Retry và service wrapper. Nếu mỗi tầng tự retry ba lần, tổng số attempt thực có thể tăng đáng kể. Cần test với HTTP stub và metrics về request attempts.

### 12.3. Thời gian budget đầu-cuối

Giả sử nghiệp vụ có deadline 3 giây, không thể dùng connect timeout 2 giây, response timeout 5 giây rồi dự kiến retry ba lượt và vẫn hứa hoàn tất trong 3 giây. Thiết kế phải tính:

\[
T_{\mathrm{total}}\approx T_{\mathrm{queue}}+
\sum_{i=1}^{n}(T_{\mathrm{connect},i}+T_{\mathrm{response},i})
+\sum_{i=1}^{n-1}T_{\mathrm{backoff},i}.
\]

Đây là một mô hình phân tích đơn giản; trong thực tế các giai đoạn timeout có thể chồng lấn và có TLS/DNS/body streaming. Quan trọng là đặt **deadline tổng** và dừng khi không còn ngân sách.

## 13. Quan sát pool và tìm nguyên nhân theo dữ liệu

Đo những chỉ số có ý nghĩa:

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Pool | `leased/active` | Connections đang bận |
| Pool | `available/idle` | Connections có thể được lấy lại |
| Pool | `pending acquire` | Request chờ connection slot |
| Pool | `max connections per route` | Giới hạn pool hiện tại |
| Timing | Time to acquire connection | Phân biệt chờ pool với TCP connect |
| Timing | DNS/connect/TLS/TTFB/body time | Khoanh vùng nguyên nhân latency |
| Eviction | Idle/expired/closed counts nếu library hỗ trợ | Đánh giá chính sách dọn kết nối |
| Failure | EOF, reset, broken pipe, timeout | Phân loại lỗi transport |
| Reuse | Connection reused/new nếu instrument được | Liên hệ lỗi với reuse sau idle |
| Business | Retry attempt, HTTP method, outcome | Đếm số lần thử và tác dụng nghiệp vụ |

Ví dụ log đã chuẩn hóa:

```text
partner=shipping-api
method=GET
route=/v1/orders/{id}
attempt=1
connection_reused=true
idle_before_reuse_ms=55780
pool_pending=0
transport_error=connection_reset
http_status=absent
elapsed_ms=95
trace_id=<trace-id>
```

Các trường `connection_reused` và `idle_before_reuse_ms` chỉ dùng nếu transport/`EventListener` thực sự cung cấp hoặc instrumentation đáng tin cậy. **Không tự tạo dữ liệu quan sát giả** khi library không expose event. Khi lỗi không có HTTP response, để `http_status` vắng mặt, không bịa `500` hay `503`.

### 13.1. Dấu hiệu phải điều tra

1. Tỷ lệ reset tăng sau 60 giây không có traffic, nhưng giảm khi pool dọn idle ở 45 giây.
2. Connection acquisition latency tăng vào giờ cao điểm trong khi `leased≈max` và `pending` lớn: xử lý pool exhaustion, không chỉ stale.
3. Tần suất TLS handshake tăng mạnh sau khi giảm idle limit từ 5 phút còn 1 giây: chính sách dọn quá tích cực.
4. Request timeout tăng khi server chậm nhưng pool pending thấp: kiểm tra upstream latency/body, không chỉ số kết nối.
5. Memory/file descriptors tăng dù nhiều request đã kết thúc: tìm response/stream leak hoặc pool/client bị tạo lặp.

### 13.2. Cardinality và bảo mật

Không dùng raw URI chứa order ID/customer ID, token hoặc query nhạy cảm làm metric label. Dùng route template như `/v1/orders/{id}` và partner identifier có tập giá trị hữu hạn. Không log `Authorization`, cookie, private key hoặc toàn bộ response body chỉ để điều tra stale connection.

## 14. Quy trình xử lý sự cố theo từng bước

**Tình huống:** ứng dụng nhận 1% lỗi connection reset khi traffic quay lại sau một khoảng yên ắng.

1. **Xác định lỗi ở tầng nào.** Có HTTP status không? Nếu có `503` thật thì đó là HTTP response, không đồng nhất với reset trước response.
2. **Đo tương quan idle.** Lỗi thường xuất hiện sau bao lâu không dùng socket? Có xảy ra trên connection mới hay chỉ connection reused?
3. **Lập bản đồ topology.** Client → corporate proxy → ingress/LB → service mesh → upstream: thiết bị nào có idle timeout? Kiểm tra cấu hình thực tế, không chỉ giả định.
4. **Kiểm tra response lifecycle.** Có body/stream chưa đóng, callback không tiêu thụ, connection leased quá lâu hoặc client được tạo mỗi request?
5. **Kiểm tra transport được wire.** Thông số eviction/TTL có nằm trên client đang thực sự gọi đối tác không?
6. **Đặt idle limit có khoảng đệm phù hợp.** Ví dụ LB xác nhận 60 giây, thử client idle eviction 45 giây; đo đổi lại handshake rate và latency.
7. **Cân nhắc validation after inactivity** nếu library hỗ trợ và bằng chứng cho thấy nó giảm reused stale socket.
8. **Thử tải và khoảng nghỉ có kiểm soát.** Mô phỏng server/LB đóng idle TCP; theo dõi exception, request attempts và server-side writes.
9. **Kiểm tra retry policy.** GET có thể retry một lần với deadline; POST có side effect chỉ khi được phép theo hợp đồng.
10. **Phát hành từng bước.** So sánh error rate, pool pending, handshake latency, tài nguyên và request trùng; có rollback plan.

**Không dùng giải pháp vội vàng:** “tắt hoàn toàn keep-alive”, “đặt tất cả timeout lên 5 phút” hoặc “retry mọi request 10 lần”. Những cách này có thể che lỗi hiện tại bằng latency cao hơn, connection churn hoặc dữ liệu nghiệp vụ trùng.

## 15. Kiểm thử stale connection bằng HTTP stub và network fault injection

Mock Java thuần trả `IOException` từ một method HTTP client **không đủ** để kiểm chứng pool thực sự loại expired/stale connections. Cần ít nhất một HTTP/HTTPS server stub thật, tốt hơn nữa có proxy kiểm soát được TCP connection và idle timeout.

### 15.1. Một test đơn vị nhỏ về dọn idle trong OkHttp

Test này minh họa **chủ động evict idle** và kiểm tra resource lifecycle. Nó **không chứng minh** đã mô phỏng được một socket stale do load balancer đóng âm thầm.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.util.concurrent.TimeUnit;
import okhttp3.ConnectionPool;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class ConnectionPoolEvictionTest {
    @Test
    void manualEvictionRemovesIdleConnections() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("OK"));
        server.start();

        ConnectionPool pool =
            new ConnectionPool(5, 2, TimeUnit.MINUTES);
        OkHttpClient client = new OkHttpClient.Builder()
            .connectionPool(pool)
            .build();

        try {
            Request request = new Request.Builder()
                .url(server.url("/health"))
                .get()
                .build();

            try (Response response = client.newCall(request).execute()) {
                assertEquals(200, response.code());
                assertEquals("OK", response.body().string());
            }

            // Mọi response đã đóng; evictAll chỉ loại kết nối idle.
            pool.evictAll();
            assertEquals(0, pool.idleConnectionCount());
        } finally {
            pool.evictAll();
            server.shutdown();
        }
    }
}
```

Test dùng OkHttp/MockWebServer cùng phiên bản API tương thích và JUnit 5. Cần tránh giả định pool luôn có đúng một connection idle trước `evictAll()`: server có thể đóng hoặc transport có thể quyết định không giữ socket. Điều cần xác nhận là sau thao tác dọn, không còn **idle** connection trong pool.

### 15.2. Recipe để tái hiện stale connection có kiểm soát

Khi cần test gần với sự cố thực tế, dùng HTTP proxy thử nghiệm (ví dụ Toxiproxy hoặc một TCP proxy có điều khiển) nằm giữa client và HTTP server:

1. Cho client gửi GET đầu qua proxy, nhận `200`, đóng response và đưa connection vào pool.
2. Để connection idle, rồi yêu cầu proxy **đóng socket đang idle** theo cách không báo trước bằng HTTP `Connection: close`.
3. Cho client gửi GET thứ hai sau khoảng idle nhưng trước khi chính sách eviction loại socket.
4. Quan sát: transport có phát hiện socket chết trước khi gửi không? Có tự mở connection mới không? Caller có nhận exception không?
5. Lặp với idle eviction ngắn hơn thời gian proxy đóng socket.
6. Lặp khi proxy đóng kết nối **giữa lúc server đang xử lý request**, để kiểm tra retry/khả năng trạng thái server không xác định.

Đo không chỉ “request cuối cùng có thành công” mà cả số connection mở, số HTTP request server nhận, latency, pool pending và exception thực.

### 15.3. Ma trận kiểm thử khuyến nghị

| Test | Mô phỏng | Kỳ vọng |
| --- | --- | --- |
| Connection reuse bình thường | Nhiều GET liên tiếp, server keep-alive | Không mở connection mới vô ích |
| Expired TTL | Connection giữ lâu hơn max lifetime | Pool không tái sử dụng connection đã hết hạn |
| Idle eviction | Connection idle vượt giới hạn | Socket idle được loại theo cơ chế cleanup |
| Stale sau LB idle close | Proxy đóng TCP khi không có traffic | Client không treo; loại stale, lỗi được phân loại |
| Validation after inactivity | Lease connection sau khoảng idle đã cấu hình | Giảm nguy cơ reuse socket hỏng, không hứa tuyệt đối |
| Race sau validation | Proxy reset ngay sau bước kiểm tra | Caller vẫn xử lý I/O failure an toàn |
| Acquire timeout | Max connections thấp, nhiều request chậm | Pending có giới hạn và báo lỗi đúng tầng |
| Response body không đóng | Stream bị giữ mở | Test phát hiện connection không được trả về pool |
| Request `GET` sau reset | Fault tạm thời, còn deadline | Retry hữu hạn nếu policy cho phép |
| POST đã commit, response mất | Stub lưu giao dịch rồi reset | Không tạo giao dịch trùng khi thiếu idempotency |
| `429`/`503` có HTTP response | Stub trả status, có thể có `Retry-After` | Giữ HTTP status, phân biệt với stale socket |
| HTTP/2 GOAWAY / stream reset | Server dừng nhận stream mới | Library xử lý connection rotation theo semantics |
| TLS certificate không hợp lệ | HTTPS stub với trust sai | Không bỏ hostname/certificate validation |
| Rotating DNS/upstream instance | Backend thay đổi | Không giữ connection cũ vô hạn; policy theo topology |
| Shutdown ứng dụng | Nhiều request còn chạy | Dừng nhận mới, drain/hủy theo contract, đóng pool đúng owner |
| Load test kết hợp idle + burst | Nghỉ rồi tăng concurrency đột biến | Không bão handshake/retry, pending có giới hạn |

### 15.4. Test nào nên dùng ở tầng nào?

- **Unit test:** kiểm tra lựa chọn cấu hình, exception mapping, retry budget và logic idempotency.
- **HTTP stub integration test:** xác minh client thật dùng correct request factory/connection provider, mở/đóng response và xử lý status.
- **Fault-injection test:** mô phỏng FIN/RST, silent close, proxy idle timeout, half-close, reset giữa body.
- **Staging/load test:** kiểm chứng hiệu quả với TLS, load balancer, service mesh và giới hạn upstream của topology thực.

Không chạy fault injection hoặc cố ý reset mạng trên hệ thống production của đối tác nếu không được phép. Test nên cô lập hoàn toàn, dùng dữ liệu giả và endpoint kiểm thử.

## 16. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi `idle` và `expired` là cùng một khái niệm | Đặt sai TTL, dọn nhầm connection đang dùng | Phân biệt tuổi kết nối và thời gian không hoạt động |
| Nghĩ có TTL thì không thể có stale socket | Vẫn bị reset trước TTL | Thêm idle policy, validation và xử lý lỗi |
| Đặt client idle timeout dài hơn LB không có lý do | Reuse connection đã bị LB đóng | Kiểm tra ngưỡng upstream, thêm khoảng đệm |
| Đặt idle timeout cực ngắn | Bão TCP/TLS handshake và latency | Đo trade-off, không tắt reuse vô tội vạ |
| Xem stale validation là bảo đảm tuyệt đối | Không xử lý race sau validation | Luôn phân loại I/O failure tại request |
| Dùng `Connection: close` cho mọi request | Mất keep-alive/pooling, tăng chi phí | Chỉ dùng để chẩn đoán ngắn hạn khi cần |
| Tăng pool vô hạn khi thấy `Connection reset` | Tăng socket/resource và stale surface | Đo pending/leased, tìm nguyên nhân thực |
| Không đóng response/stream | Giữ connection leased, tạo pool exhaustion | Đọc/đóng đúng với streaming và callback |
| Tạo client/pool mới trên mỗi request | Không tái sử dụng, leak thread/socket | Reuse client theo đối tác và lifecycle |
| Dùng `evictAll()` mỗi khi gặp HTTP `503` | Churn connection, không sửa server overload | Phân loại HTTP status và network error riêng |
| Dùng `readTimeout` thay idle eviction | Request lỗi chậm hơn nhưng stale vẫn tồn tại | Cấu hình đúng loại timeout |
| Retry POST sau reset vô điều kiện | Tạo đơn/thanh toán trùng | Idempotency key/đối soát |
| Bật retry ở nhiều tầng mà không đo attempts | Request bùng nổ khi outage | Một chính sách có budget tổng |
| Dùng max idle của OkHttp như max active | Không khống chế concurrency thật | Dispatcher/limit riêng cho workload |
| Dispose pool khi app vẫn còn request chạy | Lỗi mạng tự gây ra | Drain và shutdown theo owner |
| Chỉ mock exception trong test | Không biết pool có thật sự dọn socket | HTTP stub + fault injection trên transport thật |

## 17. Bài tập tình huống

**Tình huống 1:** Load balancer có idle timeout 90 giây, client giữ idle 3 phút. Cứ sau một đợt nghỉ dài request GET đầu tiên bị reset, GET kế tiếp thành công. Đề xuất thay đổi gì?

**Gợi ý:** Đo idle duration và xác nhận LB thực sự đóng TCP ở mốc 90 giây. Thử max idle của client **ngắn hơn 90 giây với khoảng đệm hợp lý**, bật stale validation nếu transport hỗ trợ, kiểm thử ngay cả khi có race. GET có thể retry hữu hạn trong tổng deadline; theo dõi handshake rate để tránh dọn quá tích cực.

**Tình huống 2:** Pool có max 20 connections, leased=20, pending=120, thời gian chờ lease tăng lên 5 giây. Cấu hình eviction có phải thứ đầu tiên nên sửa?

**Gợi ý:** Không. Đây là dấu hiệu pool saturation hoặc request/response giữ connection quá lâu. Kiểm tra upstream latency, body chưa đóng, concurrency/rate limit và acquisition timeout; tăng pool chỉ sau khi hiểu quota downstream.

**Tình huống 3:** OkHttp được cấu hình `ConnectionPool(10, 45, SECONDS)`. Liệu cùng lúc có tối đa 10 request đang dùng kết nối?

**Gợi ý:** Không. `10` là giới hạn **số idle connections được giữ** trong cấu hình này, không phải trần số request đang chạy hoặc tổng active socket. Cần giới hạn concurrency ở dispatcher/ứng dụng.

**Tình huống 4:** Apache HC5 có `validateAfterInactivity(2s)` nhưng đôi lúc vẫn gặp reset. Có phải cấu hình sai?

**Gợi ý:** Chưa chắc. Validation không phải bằng chứng socket sẽ sống tới lúc gửi/đọc; proxy có thể đóng ngay sau check. Cần kiểm tra điều kiện test, metrics reuse và thiết kế lỗi I/O/retry an toàn.

**Tình huống 5:** API POST thanh toán trả timeout sau khi upload toàn bộ body, nhưng application code muốn retry vì nghi socket stale. Nên làm gì?

**Gợi ý:** Không retry tự động chỉ theo suy đoán. Server có thể đã commit. Dùng idempotency key do server hỗ trợ hoặc tra cứu/đối soát trạng thái. Giới hạn retry theo hợp đồng và deadline.

**Tình huống 6:** Hệ thống chuyển từ HTTP/1.1 sang HTTP/2, số TCP connections giảm nhưng request đồng thời tăng. Có nên đặt `maxConnections` bằng tổng request đồng thời?

**Gợi ý:** Không nhất thiết. HTTP/2 multiplex nhiều stream trên một connection; giới hạn stream và implementation quyết định concurrency thực. Đo utilization, queue, response latency và upstream capacity trước khi chỉnh.

**Tình huống 7:** Team thấy `Connection reset` và bật `Connection: close` cho mọi request; tỷ lệ reset giảm nhưng CPU TLS và p99 tăng gấp đôi. Vì sao?

**Gợi ý:** Không còn connection reuse; mỗi request mở TCP/TLS mới, tạo thêm CPU và latency. Giải pháp đúng là quản lý idle/expired/reuse và lỗi còn lại, không vô hiệu hóa pooling trừ khi có đánh đổi được chấp thuận.

## 18. Checklist trước khi vận hành production

### Pool và vòng đời

- [ ] Đã xác định HTTP transport thật dưới JDK HttpClient, Apache HC5, OkHttp, RestClient hoặc WebClient.
- [ ] Một HTTP client/pool được tái sử dụng theo đối tác và được shutdown theo đúng owner.
- [ ] Đã phân biệt TTL, max idle, stale validation, acquisition timeout, connect/read timeout và deadline tổng.
- [ ] Đã xác minh idle timeout của server, load balancer, proxy và NAT quan trọng; có khoảng đệm hợp lý.
- [ ] Có eviction expired/idle theo khả năng library và kiểm thử rằng nó hoạt động trên client thật.
- [ ] Không giả định validation after inactivity sẽ ngăn được mọi race và reset.
- [ ] Có giới hạn pool/per-route, pending acquire, concurrency và rate limit phù hợp downstream.
- [ ] Response body/stream được tiêu thụ hoặc đóng đúng lúc, không rò leased connections.
- [ ] Không coi HTTP/2 là miễn nhiễm stale/GOAWAY; dùng stream-level semantics phù hợp.

### Độ tin cậy và observability

- [ ] Phân biệt `Connection reset`/EOF/timeout không có response với HTTP `429`/`503` có status.
- [ ] Có retry budget, overall deadline, backoff và giới hạn số attempt qua mọi tầng.
- [ ] Với POST/PATCH có side effect, đã có idempotency contract hoặc đối soát trước retry.
- [ ] Request body có thể replay thực sự; stream/hot publisher không được gửi lại tùy tiện.
- [ ] Có metrics leased/idle/pending/connection acquire và phân loại lỗi theo route template, không raw URI.
- [ ] Đã benchmark trade-off giữa tỷ lệ stale reset và chi phí TCP/TLS handshake khi giảm idle timeout.
- [ ] Có unit, integration và fault-injection test cho expired, stale, LB idle close, reset giữa body và shutdown.
- [ ] Kế hoạch thay đổi config có rollout/rollback; không thử phá kết nối production khi chưa được phép.
- [ ] Telemetry không lộ token, cookie, private key, customer ID hoặc payload nhạy cảm.

**Ghi nhớ:** **Dọn expired connection** ngăn giữ connection quá tuổi; **idle eviction** làm giảm thời gian socket nhàn rỗi có thể bị phía mạng đóng; **stale validation** phát hiện được một số socket hỏng trước khi tái sử dụng. Không cơ chế nào bảo đảm tuyệt đối vì mạng có thể ngắt kết nối bất kỳ lúc nào. HTTP client tin cậy phải vừa quản lý pool/timeout hợp lý, vừa đóng response đúng cách, đo được lỗi reuse và chỉ **retry khi hợp đồng nghiệp vụ cho phép**.
