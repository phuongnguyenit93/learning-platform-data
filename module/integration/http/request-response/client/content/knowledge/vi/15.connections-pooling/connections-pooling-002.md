# Giới hạn connection tổng, theo host và theo route

## 1. Bài toán: dùng connection pool để bảo vệ cả client lẫn upstream

Một ứng dụng tích hợp thường phải gọi đồng thời nhiều dịch vụ: catalog, thanh toán, vận chuyển, xác thực và các hệ thống của đối tác. Đối với mỗi HTTP call, client có thể cần DNS lookup, mở TCP connection, thực hiện TLS handshake, gửi request, chờ response và đọc response body. Việc mở connection mới liên tục gây tốn CPU, socket, TLS handshake và độ trễ. **Connection pooling** giữ những kết nối còn phù hợp để tái sử dụng.

Nhưng “có pool” không đồng nghĩa hệ thống đã an toàn trước tải cao. Hãy xét một ứng dụng có 200 request đến dịch vụ đối tác vốn chỉ chịu được 10 kết nối HTTP/1.1 cùng lúc:

- Pool không có giới hạn phù hợp có thể mở quá nhiều socket, gây cạn file descriptor hoặc làm upstream quá tải.
- Pool có giới hạn nhưng không hạn chế số request đang chờ có thể giữ hàng trăm thread/Mono cùng chờ connection.
- Pool có giới hạn **theo host** nhưng các host khác nhau cùng trỏ vào một cụm backend có thể vượt quota tổng của cụm.
- Pool có giới hạn **theo route** sẽ tính các đường đi qua proxy/tunnel theo khóa route; route không đồng nghĩa URL path.
- Giới hạn số TCP connection không thể thay thế giới hạn số **HTTP/2 streams**, số logical requests hay rate limit.

Bài học thuộc chương **Kết nối và pool** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Mục tiêu là thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, kết nối kiến thức URI, header, HTTP method, response, xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường.

**Sau bài học**, bạn có thể:

1. Phân biệt giới hạn connection **tổng**, **theo host**, **theo route**, giới hạn **idle** và giới hạn **lời gọi đồng thời**.
2. Tính số connection có thể được cấp theo hai cấp tổng/per-route và giải thích vì sao hàng đợi vẫn tăng khi còn một số slot tổng.
3. Cấu hình `PoolingHttpClientConnectionManager` của Apache HttpClient 5, gồm tổng connection, default per-route và override route cụ thể.
4. Hiểu khác biệt mô hình của Reactor Netty, OkHttp, JDK HttpClient và Spring HTTP clients.
5. Kết hợp pool caps với acquisition timeout, business deadline, backpressure, retry budget, resource cleanup và observability.
6. Kiểm thử có kiểm soát các tình huống nhiều host, proxy route, bão hòa pool và network failure.

**Phạm vi phiên bản:** ví dụ dùng Java 17, Spring Framework 6.x, Apache HttpClient 5.x, Reactor Netty 1.x, OkHttp 4.x/5.x và JDK HttpClient. Tên API/giá trị mặc định có thể thay đổi giữa các phiên bản, đặc biệt với HTTP/2; phải đối chiếu dependency thực tế trước khi triển khai.

## 2. Trước hết cần phân biệt năm loại giới hạn

| Khái niệm | Đơn vị đếm | Ý nghĩa | Không đồng nghĩa với |
|---|---|---|---|
| **Max total connections** | TCP/TLS connections hoặc pool entries theo transport | Số connection tối đa do **một connection manager** quản lý, trên các route trong phạm vi đó | Số call của toàn ứng dụng hoặc toàn cluster |
| **Max connections per route** | Connection thuộc một khóa `HttpRoute` | Số connection tối đa đi theo route cụ thể | Số URL path, số business endpoints |
| **Max connections per host** | Connection tới một remote host/destination theo cách library định nghĩa | Bảo vệ pool của một đích được xác định bởi hostname/port hoặc một host key khác | Total across hosts; quota theo IP/tenant |
| **Max idle connections** | Connection **nhàn rỗi** được giữ trong cache/pool | Chi phí tài nguyên khi không có request đang dùng socket | Giới hạn connection đang hoạt động |
| **Max concurrent requests/streams** | Logical HTTP call hoặc HTTP/2 stream | Khống chế lượng công việc đang chạy | Số TCP socket; request/giây |

**Kết luận quan trọng:** không nên lấy con số của một API rồi gán cho khái niệm khác. Ví dụ `ConnectionPool(5, ...)` của OkHttp chủ yếu nói về **5 kết nối idle được giữ**, không phải “chỉ cho 5 call chạy”. Ngược lại, `setMaxConnPerRoute(5)` của Apache HttpClient 5 là giới hạn connection theo một route đối với connection manager đó.

### 2.1. “Connection” là gì?

Với HTTP/1.1, một connection thông thường phục vụ một request/response đang hoạt động tại một thời điểm. Tái sử dụng xảy ra sau khi response body được tiêu thụ/đóng và kết nối đủ điều kiện keep-alive.

Với HTTP/2, nhiều request/response **streams** có thể đồng thời chia sẻ cùng một TCP/TLS connection. Do đó, 4 connection vẫn có thể vận chuyển nhiều hơn 4 HTTP request đồng thời. Concurrency còn phụ thuộc stream limit do server quảng bá và cách HTTP client triển khai pool HTTP/2.

Với HTTP/3, transport không còn là TCP/TLS theo nghĩa HTTP/1.1 và HTTP/2; những khái niệm về “socket/TCP connection” cần diễn giải theo QUIC của implementation. Bài học tập trung cấu hình phổ biến của HTTP/1.1 và HTTP/2.

### 2.2. “Total” của ai?

`maxTotal=50` thường chỉ áp dụng cho **một** connection manager hoặc pool instance, không cho:

- Nhiều bean client mỗi bean có pool riêng.
- Nhiều tiến trình JVM, container hoặc pod.
- Một load balancer/gateway trước nhiều dịch vụ.
- Nhiều thư viện HTTP client khác nhau dùng song song trong cùng ứng dụng.

Nếu có 5 pod, mỗi pod mở tối đa 50 connection, tổng lý thuyết có thể đạt **250 connection** tới upstream (chưa kể sidecar, proxy và các ứng dụng khác). Hạn mức toàn cụm đòi hỏi capacity planning và quota tại gateway, rate limiter, service mesh hoặc cơ chế điều phối dùng chung.

## 3. Host khác route thế nào?

### 3.1. Host trong URL

URI có những thành phần sau:

```text
https://api.example:443/catalog/books/42?lang=vi
^^^^^   ^^^^^^^^^^^ ^^^ ^^^^^^^^^^^^^^^^^ ^^^^^^^
scheme     hostname port       path           query
```

Một “host” ở tầng DNS/URL thường là hostname như `api.example`; trong nhiều pool, **đích từ xa (remote address)** thường là tổ hợp hostname và port. Library có thể dùng scheme hoặc các thuộc tính khác để quyết định connection có đủ điều kiện tái sử dụng hay không.

`/catalog/books` và `/billing/payments` trên cùng host, scheme, port có thể cùng cạnh tranh các connection của một destination. Nếu hệ thống dùng API gateway chung một hostname, quota “per host” có thể gộp nhiều dịch vụ nghiệp vụ không liên quan.

### 3.2. Route là đường vận chuyển HTTP

Trong Apache HttpClient 5, `HttpRoute` mô tả **đường kết nối** tới target host, có thể bao gồm:

- Target host: scheme/hostname/port.
- Proxy hoặc chuỗi proxy/hops khi có.
- Local bind address nếu có.
- Việc kết nối có secure/TLS không.
- Tunnel (ví dụ HTTP CONNECT qua proxy) và layering phù hợp.

**Route không phải HTTP endpoint path.** Các request tới `https://api.example/books/1` và `https://api.example/books/2` thường thuộc cùng direct route. Ngược lại, cùng target hostname có thể đi theo các route khác nhau nếu đường proxy hoặc local address khác nhau.

```mermaid
flowchart LR
    A["Ứng dụng HTTP client"] --> B{"Chọn network route"}
    B -->|"Direct"| C["https://catalog.example:443"]
    B -->|"HTTPS qua proxy"| D["proxy.internal:8080"]
    D --> E["CONNECT catalog.example:443"]
    B -->|"Direct"| F["https://billing.example:443"]
    C --> G["Route A: direct catalog"]
    E --> H["Route B: proxied catalog"]
    F --> I["Route C: direct billing"]
```

Trong mô hình này, một quota `per-route` trên manager có thể áp dụng **riêng** cho A, B và C mặc dù hai route đầu cùng target hostname. Đồng thời, cả ba route cạnh tranh cùng `maxTotal` của manager.

### 3.3. Vì sao IP và host không đủ để định nghĩa quota?

- Hai hostname trỏ cùng IP có thể bị tính thành **hai destination/route**; quota mỗi host không tự giới hạn tổng tải tới backend IP đó.
- DNS round-robin có thể đưa một hostname đến nhiều IP; tùy library, chúng vẫn có thể dùng cùng khóa pool logic.
- Proxy chung có thể trở thành nút thắt mặc dù pool nhìn thấy nhiều target routes khác nhau.
- HTTP/2 connection coalescing có thể tái sử dụng một connection cho nhiều origin nếu thỏa điều kiện TLS, certificate, DNS/route và implementation. Không tự giả định một connection chỉ phục vụ một hostname.
- Một API gateway có nhiều endpoint trên một origin có thể cần **bulkhead per business service** khác với giới hạn per origin.

Từ đó, cần làm rõ yêu cầu là giới hạn **socket tới route**, **request tới upstream logical service** hay **request/giây theo quota của đối tác** trước khi chọn cấu hình.

## 4. Hai mức giới hạn cùng hoạt động thế nào?

Một pool hỗ trợ total và per-route sẽ chỉ cấp thêm connection khi còn dung lượng theo **cả hai** điều kiện. Với route `r`, mô hình giản lược:

\[
C_{\mathrm{total}} \le M_{\mathrm{total}}
\]

\[
C_r \le M_r
\]

Trong đó `C` là số connection thuộc phạm vi đang tính, `M` là giới hạn cấu hình. Phần connection idle vẫn có thể được pool giữ và tính vào dung lượng quản lý; khi cần, pool có thể loại bỏ idle connection phù hợp chính sách để cấp cho route khác. Cách chọn connection, eviction và fairness phụ thuộc implementation.

**Lưu ý:** các bất đẳng thức mô tả ý định của pool có chính sách **STRICT**. Một số thư viện như Apache có policy `LAX` với đặc tính giới hạn linh hoạt hơn; không suy ra hard cap tuyệt đối nếu cố ý chọn chế độ LAX.

### 4.1. Ví dụ: giới hạn per-route chặn trước giới hạn tổng

Cấu hình:

- `maxTotal = 20`.
- `defaultMaxPerRoute = 6`.
- Có 15 call tới route Catalog, 10 call tới Billing và 6 call tới Shipping.
- Minh họa HTTP/1.1, mỗi call giữ một connection trong lúc xử lý, và ban đầu pool không có idle connection.

| Route | Số call cần chạy | Tối đa connection theo route | Connection hoạt động khi đã cấp đủ | Call đang chờ tối thiểu |
|---|---:|---:|---:|---:|
| Catalog | 15 | 6 | 6 | 9 |
| Billing | 10 | 6 | 6 | 4 |
| Shipping | 6 | 6 | 6 | 0 |
| **Tổng** | **31** | — | **18** | **13** |

Dù giới hạn total là 20 và mới dùng 18 connection, Catalog/Billing vẫn phải chờ vì mỗi route đã chạm giới hạn 6. **Hai slot global còn trống không phải quyền tăng thêm cho route đã đầy**.

Nếu request tới một route thứ tư xuất hiện, nó có thể tận dụng dung lượng global còn trống, tùy trạng thái pool và scheduling.

### 4.2. Ví dụ: giới hạn total chặn trước giới hạn route

Cấu hình:

- `maxTotal=10`.
- `defaultMaxPerRoute=8`.
- Catalog và Billing đều có 8 HTTP/1.1 call.

Nếu Catalog đã giữ 8 connection, Billing chỉ còn có thể được cấp 2 connection dù giới hạn riêng của Billing là 8. Sáu call Billing còn lại phải chờ. Đây là sự cạnh tranh **ngang giữa các route** cho nguồn tài nguyên global.

Quản trị viên cần xem cả số **pending per-route** lẫn **pending total**. Tăng per-route không hữu ích khi total đã bão hòa; tăng total cũng không hữu ích khi route cụ thể đã chạm per-route limit.

### 4.3. Override route cụ thể

Một số upstream chậm hoặc có quota nhỏ hơn các dịch vụ khác. Có thể đặt default per-route 12 nhưng route thanh toán chỉ 4 connection. Khi đó:

- Route Payment được giữ ở 4 connection dù global còn trống.
- Các route khác vẫn có thể dùng đến default 12 trong ngân sách total.
- Nếu Payment trả response chậm, các call Payment chờ, nhưng không chiếm hết socket trong pool bằng cách tăng số connection vô hạn.

Để bảo vệ downstream theo logical request thật, vẫn cần admission/concurrency limit riêng ở tầng nghiệp vụ, đặc biệt nếu HTTP/2 có multiplexing.

## 5. Vòng đời connection trong pool và các loại hàng đợi

```mermaid
flowchart TD
    A["Ứng dụng phát HTTP call"] --> B["Admission limit / bulkhead tùy chọn"]
    B --> C["Yêu cầu lease/acquire connection"]
    C --> D{"Có connection idle thích hợp?"}
    D -->|Có| E["Reuse connection"]
    D -->|Không| F{"Còn capacity total và per-route?"}
    F -->|Có| G["DNS / TCP / TLS tạo connection mới"]
    F -->|Không| H["Pool pending acquire queue"]
    H --> I{"Được cấp trước acquire timeout?"}
    I -->|Có| E
    I -->|Không| J["Pool acquisition timeout/error"]
    G --> K["Trao đổi HTTP"]
    E --> K
    K --> L["Nhận và tiêu thụ/đóng response body"]
    L --> M{"Connection còn healthy và reusable?"}
    M -->|Có| N["Release về pool idle"]
    M -->|Không| O["Đóng connection"]
    N --> P["Idle TTL/eviction"]
```

Có thể tồn tại **nhiều hàng đợi nối tiếp**, không được nhầm lẫn:

1. Hàng đợi business/worker executor.
2. Hàng đợi admission/bulkhead theo logical request.
3. Hàng đợi chờ lease connection của pool.
4. Hàng đợi tác vụ trên event loop hoặc HTTP/2 stream availability, tùy implementation.
5. Hàng đợi xử lý bên phía server.

Một request “chậm” có thể **chưa hề đi ra mạng** vì đang chờ connection. Do đó chỉ tăng `connectTimeout` sẽ không sửa được một `connectionRequestTimeout` quá ngắn, hoặc một upstream đã bão hòa.

### 5.1. Leased, available và pending

Trong Apache HttpClient classic pool, các chỉ số thường có ý nghĩa:

- **Leased:** connection đang được cấp cho caller để sử dụng.
- **Available:** connection đang rảnh và có thể tái sử dụng nếu phù hợp.
- **Pending:** yêu cầu chờ được cấp connection.
- **Max:** giới hạn đã cấu hình cho phạm vi đo.

Với HTTP/1.1 classic, leased thường gần với số network exchanges đang giữ connection, nhưng không bằng số service requests end-to-end nếu còn queue/retry. Với HTTP/2/reactive pool, cần xem thêm stream concurrency; không áp cùng giả định 1 connection = 1 call.

### 5.2. Khi response không được đóng

Trong blocking client, connection có thể tiếp tục bị giữ nếu response body chưa được đọc hoặc đóng. Đó là nguyên nhân phổ biến khiến `leased` cao và `available` thấp dù upstream đã gửi status/headers.

Đúng hơn, xử lý response trong scope có cleanup:

```java
// Response handler tự động bảo đảm release tài nguyên response.
int status = httpClient.execute(
    new HttpGet("https://catalog.example/api/books"),
    response -> {
        int code = response.getCode();
        HttpEntity entity = response.getEntity();
        if (entity != null) {
            EntityUtils.consume(entity);
        }
        return code;
    }
);
```

Đây là ví dụ về lifecycle chỉ lấy status rồi giải phóng body, **không** phải mẫu bỏ qua dữ liệu nghiệp vụ. Với Apache HttpClient 5, các overload `execute(request, responseHandler)` giúp tự động giải phóng response; `executeOpen(...)` là API dành cho trường hợp đặc biệt khi application cần giữ response mở và phải tự quản lý đóng nó. Với Spring `RestClient`/`RestTemplate`, các response extractors thông thường xử lý lifecycle; nhưng custom streaming/callback vẫn phải giải phóng tài nguyên đúng cách.

## 6. Apache HttpClient 5: cấu hình total và per-route rõ nhất

Apache HttpClient 5 là ví dụ trực quan vì `PoolingHttpClientConnectionManager` quản lý cả total và per-route. Nó phù hợp khi ứng dụng Spring `RestClient` hoặc `RestTemplate` dùng `HttpComponentsClientHttpRequestFactory`.

### 6.1. Tạo manager với giới hạn nghiêm ngặt

```java
import java.time.Duration;

import org.apache.hc.client5.http.HttpRoute;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.http.HttpHost;
import org.apache.hc.core5.pool.PoolConcurrencyPolicy;
import org.apache.hc.core5.util.Timeout;

PoolingHttpClientConnectionManager manager =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setPoolConcurrencyPolicy(PoolConcurrencyPolicy.STRICT)
        .setMaxConnTotal(60)
        .setMaxConnPerRoute(12)
        .build();

// Override riêng cho route đi thẳng tới partner.example:443.
HttpRoute partnerRoute = new HttpRoute(
    new HttpHost("https", "partner.example", 443)
);
manager.setMaxPerRoute(partnerRoute, 4);

RequestConfig requestConfig = RequestConfig.custom()
    .setConnectionRequestTimeout(Timeout.ofSeconds(1))
    .setResponseTimeout(Timeout.ofSeconds(3))
    .build();

CloseableHttpClient apacheClient = HttpClients.custom()
    .setConnectionManager(manager)
    .setDefaultRequestConfig(requestConfig)
    .build();
```

**Ý nghĩa từng tham số:**

- `setPoolConcurrencyPolicy(STRICT)` yêu cầu policy tuân thủ nghiêm giới hạn pool, thay vì kỳ vọng mọi policy đều là hard cap.
- `setMaxConnTotal(60)` đặt ngân sách connection tổng cho manager.
- `setMaxConnPerRoute(12)` đặt mặc định tối đa 12 connection mỗi route.
- `setMaxPerRoute(partnerRoute, 4)` override route cụ thể còn 4.
- `setConnectionRequestTimeout(1s)` giới hạn thời gian **chờ lease từ pool**, khác với TCP connect timeout.
- `setResponseTimeout(3s)` điều chỉnh response timeout theo semantics của Apache HTTP client; không phải tổng business deadline.

Code trên **chưa** đặt connect timeout/TLS handshake timeout; phải thêm vào `ConnectionConfig`/`SocketConfig`/`TlsConfig` hoặc transport config tương ứng phiên bản đang dùng. Không dùng `responseTimeout` để thay thế tổng deadline gồm queue, redirects, retries và business processing.

### 6.2. Override theo đúng route thực, đặc biệt khi dùng proxy

Giả sử request thật đi qua proxy nội bộ. Route từ `new HttpRoute(new HttpHost("https","partner.example",443))` là **direct route**; nó không nhất thiết khớp route mà client tạo khi dùng HTTP CONNECT proxy.

Vì vậy, override phải dùng **`HttpRoute` tương đương đường đi thực tế** (target, proxy, tunnel, TLS và các thuộc tính khác) hoặc cấu hình per-route resolver nếu phiên bản hỗ trợ. Nếu cấu hình sai route, request có thể vẫn sử dụng default per-route 12 và override “4” không hề có hiệu lực.

Kiểm tra bằng:

- HTTP route nhận từ route planner / cấu hình proxy.
- Pool stats theo route đang thực sự xuất hiện.
- Stub/proxy test gửi nhiều request và quan sát số leased connections.
- So sánh route từ metrics với route dùng trong `setMaxPerRoute`.

### 6.3. Đưa vào Spring RestClient

Trong Spring, nên quản lý connection manager và underlying HttpClient theo **vòng đời ứng dụng**, không tạo mới trong từng method:

```java
@Configuration(proxyBeanMethods = false)
class HttpClientConfig {

    @Bean(destroyMethod = "close")
    CloseableHttpClient apacheHttpClient() {
        PoolingHttpClientConnectionManager manager =
            PoolingHttpClientConnectionManagerBuilder.create()
                .setPoolConcurrencyPolicy(
                    PoolConcurrencyPolicy.STRICT)
                .setMaxConnTotal(60)
                .setMaxConnPerRoute(12)
                .build();

        manager.setMaxPerRoute(
            new HttpRoute(
                new HttpHost("https", "partner.example", 443)),
            4);

        RequestConfig requestConfig = RequestConfig.custom()
            .setConnectionRequestTimeout(
                Timeout.ofSeconds(1))
            .setResponseTimeout(
                Timeout.ofSeconds(3))
            .build();

        return HttpClients.custom()
            .setConnectionManager(manager)
            .setDefaultRequestConfig(requestConfig)
            .build();
    }

    @Bean
    RestClient catalogRestClient(
            CloseableHttpClient apacheHttpClient) {
        return RestClient.builder()
            .baseUrl("https://catalog.example")
            .requestFactory(
                new HttpComponentsClientHttpRequestFactory(
                    apacheHttpClient))
            .build();
    }
}
```

Các import Spring cần có: `@Configuration`, `@Bean`, `RestClient` và `HttpComponentsClientHttpRequestFactory`. Đây là cấu hình minh họa: project nên đặt các bean/qualifier và lifecycle ownership rõ, không tạo thêm bean `CloseableHttpClient` có chính sách trùng một cách vô tình.

**Vòng đời:** bean `CloseableHttpClient` được đóng khi Spring context dừng, qua đó đóng các tài nguyên do HTTP client/connection manager này sở hữu. Không gọi `apacheHttpClient.close()` sau mỗi API request.

### 6.4. Dùng chung manager cho RestTemplate hoặc OpenFeign

`RestTemplate` và `RestClient` chỉ điều phối HTTP API; giới hạn connection nằm ở **request factory/backend**. Nếu hai client Spring dùng cùng `CloseableHttpClient`/manager, chúng có thể cùng chia sẻ global/per-route quota của manager đó.

Với OpenFeign, hành vi phụ thuộc transport Feign đang được chọn. Nếu dùng Apache HttpClient 5 theo integration chính thức và đã cấu hình cùng connection manager, giới hạn đến từ manager đó. Nếu chuyển sang OkHttp hoặc client mặc định khác, các con số `setMaxConnTotal` của Apache không tự áp dụng.

**Không** cấu hình maxTotal ở một bean Apache rồi giả định mọi HTTP call trong JVM đều đi qua bean ấy.

### 6.5. Quan sát pool stats

```java
import org.apache.hc.core5.pool.PoolStats;

PoolStats total = manager.getTotalStats();

int leased = total.getLeased();
int available = total.getAvailable();
int pending = total.getPending();
int max = total.getMax();

PoolStats partner = manager.getStats(partnerRoute);
```

Các counter là snapshot khi đọc, có thể thay đổi ngay sau đó. Nên dùng metrics/gauges theo host/route có giới hạn cardinality và time-series để chẩn đoán thay vì chỉ đọc một lần lúc lỗi.

Mẫu phân tích:

- `leased` gần `max`, `pending` tăng: **pool saturation** hoặc response body đang bị giữ lâu.
- `available` cao ở route khác, `pending` cao ở route đối tác: có thể **per-route cap** gây chờ, không phải thiếu capacity toàn cục.
- `leased` không giảm sau khi response đã xử lý: kiểm tra body cleanup và call không hoàn tất.
- Pool nhiều connection nhưng upstream 503: có thể downstream quá tải; tăng total có thể làm xấu thêm.

## 7. Reactor Netty: maxConnections thường áp dụng theo remote host

Spring `WebClient` dùng Reactor Netty có pool qua `ConnectionProvider`. Trong reference của Reactor Netty 1.x, shared provider tạo fixed pool **cho từng remote host**, thông thường hiểu là hostname + port. Vì vậy, `maxConnections(20)` thường là **20 connection cho mỗi pool/destination**, không phải hard cap 20 TCP connection across mọi hostname được provider quản lý.

### 7.1. Cấu hình ConnectionProvider

```java
ConnectionProvider partnerProvider =
    ConnectionProvider.builder("partner-http")
        .maxConnections(12)
        .pendingAcquireMaxCount(24)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .maxIdleTime(Duration.ofSeconds(20))
        .maxLifeTime(Duration.ofMinutes(5))
        .build();

HttpClient nettyHttpClient = HttpClient.create(partnerProvider)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 800)
    .responseTimeout(Duration.ofSeconds(3));

WebClient partnerClient = WebClient.builder()
    .baseUrl("https://partner.example")
    .clientConnector(
        new ReactorClientHttpConnector(nettyHttpClient))
    .build();
```

Ý nghĩa:

- `12` là capacity active connections **cho pool của đích** trong cấu hình thường dùng của Reactor Netty.
- `24` là số yêu cầu acquire **được xếp hàng** khi pool của đích đã chạm capacity.
- Chờ acquire tối đa 1 giây, sau đó thất bại nếu chưa có slot.
- `maxIdleTime` và `maxLifeTime` hỗ trợ tránh giữ connection quá lâu.
- Connect và response timeout là hai giai đoạn network khác acquire timeout.

**Không** viết rằng một `ConnectionProvider` với `maxConnections(12)` bảo đảm tổng mọi host luôn không quá 12. Nếu WebClient gọi ba remote addresses và mỗi đích được cấp tới 12 connection, mức tổng có thể lớn hơn 12.

### 7.2. Spring lifecycle cho provider tự tạo

Đoạn ví dụ ở trên minh họa cơ chế. Trong ứng dụng thực, provider tự tạo cần được giải phóng khi không còn client sử dụng. Ví dụ khi đặt provider trong Spring bean:

```java
@Bean(destroyMethod = "dispose")
ConnectionProvider partnerConnectionProvider() {
    return ConnectionProvider.builder("partner-http")
        .maxConnections(12)
        .pendingAcquireMaxCount(24)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .build();
}
```

Đưa bean này vào connector/WebClient dùng chung. **Không dispose provider sau từng request** vì các HTTP exchanges khác có thể còn đang dùng. Nếu muốn Spring quản lý cả event loops và provider ở cấp ApplicationContext, dùng `ReactorResourceFactory` với global/non-global policy phù hợp và kiểm chứng sự tương tác với Spring Boot auto-configuration.

### 7.3. HTTP/2 có pool và stream semantics riêng

Với HTTP/2, Reactor Netty có cơ chế quản lý HTTP/2 connection và stream khác HTTP/1.1. Nó có thể mở nhiều stream trên một connection và có các tham số cấp HTTP/2 như max concurrent streams.

Do đó:

- `maxConnections=12` không đơn giản tương đương “tối đa 12 request đang chạy”.
- Tổng connection thấp **không chứng minh** concurrency thấp.
- Stream limit do peer quảng bá có thể gây chờ hoặc buộc mở connection khác theo implementation.
- Muốn hard cap 12 logical calls tới partner cần thêm bulkhead/admission logic, không chỉ config provider.

### 7.4. Giới hạn theo logical upstream

Nếu ba tên miền `a.partner.example`, `b.partner.example`, `c.partner.example` thực chất được tính chung quota đối tác, nên áp **một quota ở service adapter** bao phủ cả ba hostname. Per-destination connection cap không tự hiểu cấu trúc nghiệp vụ đó.

Tương tự, nếu một gateway hostname phục vụ catalog và billing với SLO khác nhau, per-host pool cap một mình có thể khiến billing bị nghẽn do catalog. Xem xét bulkhead per logical service hoặc các connection providers riêng có owner rõ.

## 8. OkHttp: ConnectionPool và Dispatcher không phải maxTotal/perRoute

OkHttp là một trường hợp rất dễ nhầm trong các cuộc thảo luận về “max connection per host”.

### 8.1. ConnectionPool kiểm soát idle retention

```java
ConnectionPool connectionPool =
    new ConnectionPool(8, 5, TimeUnit.MINUTES);

OkHttpClient okHttpClient = new OkHttpClient.Builder()
    .connectionPool(connectionPool)
    .build();
```

`8` biểu thị **số connection nhàn rỗi tối đa được giữ**, không phải “tối đa tám connection đang active” hay “tối đa tám requests”. Khi tải tăng, OkHttp có thể mở thêm active connections theo nhu cầu và điều kiện transport.

### 8.2. Dispatcher giới hạn asynchronous calls

```java
Dispatcher dispatcher = new Dispatcher();
dispatcher.setMaxRequests(40);
dispatcher.setMaxRequestsPerHost(8);

OkHttpClient client = new OkHttpClient.Builder()
    .connectionPool(connectionPool)
    .dispatcher(dispatcher)
    .build();
```

Các con số trên giới hạn số **asynchronous calls được xếp lịch chạy** qua `enqueue()` trong phạm vi dispatcher, bao gồm tổng và theo hostname. Chúng **không phải** giới hạn số connection active và không áp cùng cách lên các call đồng bộ `execute()`.

Ví dụ: nếu 50 thread tự gọi `execute()` tới cùng hostname, `maxRequestsPerHost=8` **không tự động ngăn** 50 logical calls chạy đồng thời. Cần concurrency gate ở tầng application hoặc chọn transport/architecture có quota thích hợp.

`maxRequestsPerHost` theo hostname URL trong logic dispatcher, không theo Apache `HttpRoute`. Hostname khác nhau trỏ cùng backend có thể không chia sẻ per-host call cap. Với HTTP/2, nhiều async calls có thể chia sẻ connection; giới hạn dispatcher vẫn là giới hạn **calls**, không phải stream/socket cap.

### 8.3. Nếu cần hard max total active connections?

OkHttp không cung cấp một cặp cấu hình trực tiếp tương đương `PoolingHttpClientConnectionManager.setMaxConnTotal` và `setMaxConnPerRoute` cho mọi call. Nếu yêu cầu nghiệp vụ là “không bao giờ cho quá N request cùng tới đối tác”, dùng semaphore/bulkhead bao quanh **cả sync lẫn async paths** (với lifecycle release đúng), hoặc chọn HTTP client/backend phù hợp với hard connection cap.

Đừng cố biến `maxIdleConnections` thành biện pháp bảo vệ concurrency.

## 9. JDK HttpClient: keep-alive pool size không phải hard active cap

JDK `java.net.http.HttpClient` là lựa chọn tích hợp sẵn ở Java hiện đại:

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(800))
    .version(HttpClient.Version.HTTP_2)
    .build();
```

Ứng dụng nên tái sử dụng `HttpClient` thay vì tạo mới cho mỗi lời gọi.

Một thuộc tính triển khai OpenJDK/Oracle phổ biến là:

```text
jdk.httpclient.connectionPoolSize
```

Theo tài liệu Java SE, đây là giới hạn số connection được giữ trong **HTTP/1.1 keep-alive cache**. Giá trị `0` thường có nghĩa không giới hạn cache; nó **không** mang nghĩa “max active TCP connections toàn tiến trình = 0”, cũng không phải cấu hình per-route như Apache.

Không đặt:

```text
-Djdk.httpclient.connectionPoolSize=5
```

rồi khẳng định JDK HttpClient sẽ giới hạn 5 HTTP requests đồng thời. Với `sendAsync()` hoặc nhiều thread `send()`, cần giới hạn concurrency ở tầng caller nếu đó là yêu cầu. Các JVM system properties mang tính implementation-specific còn có thể có semantics/điểm đọc khác nhau theo version; không xem đây là API chuẩn để điều tiết tải trong runtime.

## 10. So sánh nhanh giữa các HTTP client

| Thư viện/cấu hình | “Tổng connection” | “Theo host/route” | Hàng đợi chờ | Ghi nhớ |
|---|---|---|---|---|
| Apache HttpClient 5 `PoolingHttpClientConnectionManager` | `setMaxConnTotal` trong manager, dùng STRICT cho hard cap | `setMaxConnPerRoute` và `setMaxPerRoute(HttpRoute, n)` | Chờ lease, giới hạn bằng connection-request timeout | Route gồm target/proxy; không phải path |
| Reactor Netty `ConnectionProvider` | `maxConnections` thường **per remote-destination pool**, không phải tổng mọi host | Remote host/address key (thường hostname+port) | `pendingAcquireMaxCount`, `pendingAcquireTimeout` | Với HTTP/2 có stream semantics riêng |
| OkHttp `ConnectionPool` | `maxIdleConnections` **chỉ idle** | Không phải hard active per-route cap | Không thay thế admission | Dispatcher giới hạn async calls, không phải connections |
| OkHttp `Dispatcher` | `maxRequests` cho async calls | `maxRequestsPerHost` theo hostname async | Queued async calls, không mặc định bounded admission | `execute()` không bị gate như `enqueue()` |
| JDK `HttpClient` | Không có cặp public pool cap tương đương Apache trong builder | Không có API per-route tương đương trong builder | Phải kiểm soát caller nếu cần hard quota | `connectionPoolSize` nói về HTTP/1.1 idle cache |
| Spring `RestClient` / `RestTemplate` | Phụ thuộc `ClientHttpRequestFactory` | Phụ thuộc backend | Phụ thuộc backend | Spring API không tự là pool manager |
| Spring `WebClient` | Phụ thuộc `ClientHttpConnector` | Phụ thuộc Reactor Netty/Jetty/... | Phụ thuộc backend/reactive pipeline | Non-blocking không có nghĩa unbounded concurrency an toàn |
| Spring Cloud OpenFeign | Phụ thuộc Feign `Client` backend | Phụ thuộc backend | Phụ thuộc backend | Declarative interface không áp quota vật lý |

Các dòng mô tả phạm vi phổ biến, **không phải quy tắc tuyệt đối cho mọi phiên bản/transport**. Đối với các framework bọc client, phải xác định backend cụ thể trước khi đặt SLO hoặc đo metrics.

## 11. Cần hard quota cho logical calls: thêm admission/bulkhead

Nếu hợp đồng của Partner API nói “không quá 6 yêu cầu đồng thời trên một application instance”, giới hạn socket không đủ trong HTTP/2 hoặc khi có retry. Hãy đặt quota trước khi thực hiện HTTP call.

### 11.1. Ví dụ blocking bằng hai Semaphore

```java
public final class PartnerGateway {
    private final RestClient restClient;
    private final Semaphore globalSlots =
        new Semaphore(24, true);
    private final Semaphore partnerSlots =
        new Semaphore(6, true);

    public PartnerGateway(RestClient restClient) {
        this.restClient = restClient;
    }

    public BookDto loadBook(String id) {
        if (!globalSlots.tryAcquire()) {
            throw new BulkheadFullException("all-upstreams");
        }

        boolean partnerAcquired = false;
        try {
            partnerAcquired = partnerSlots.tryAcquire();
            if (!partnerAcquired) {
                throw new BulkheadFullException("partner");
            }

            return restClient.get()
                .uri("/api/books/{id}", id)
                .retrieve()
                .body(BookDto.class);
        } finally {
            if (partnerAcquired) {
                partnerSlots.release();
            }
            globalSlots.release();
        }
    }
}
```

`BookDto` và `BulkheadFullException` là kiểu do ứng dụng định nghĩa. `tryAcquire()` ở đây **từ chối sớm**, không tạo hàng đợi chờ. Nếu muốn chờ có hạn, dùng `tryAcquire(timeout, TimeUnit)` và xử lý interrupt, deadline cũng như thứ tự acquire để tránh giữ slot global vô ích.

**Đặc biệt:** mọi code path phải đi qua cùng gateway. Nếu một controller khác gọi trực tiếp RestClient bỏ qua semaphore, quota không còn bao phủ toàn ứng dụng. Đây là giới hạn theo **logical calls ở một JVM**, không tự gom tất cả pod.

### 11.2. Ví dụ reactive: acquire ở thời điểm subscription

Trong reactive code, không acquire permit ngay lúc **tạo Mono** rồi release khi subscription kết thúc, vì publisher có thể chưa bao giờ được subscribe hoặc có nhiều lần subscribe. Dùng `Mono.defer`:

```java
private final Semaphore partnerSlots =
    new Semaphore(6, true);

public Mono<BookDto> loadBook(String id) {
    return Mono.defer(() -> {
        if (!partnerSlots.tryAcquire()) {
            return Mono.error(
                new BulkheadFullException("partner"));
        }

        return partnerWebClient.get()
            .uri("/api/books/{id}", id)
            .retrieve()
            .bodyToMono(BookDto.class)
            .doFinally(signal -> partnerSlots.release());
    });
}
```

`doFinally` chạy trên completion, error hoặc cancellation. Mỗi subscription sẽ có lần acquire/release riêng. Tại production, cân nhắc fairness, scheduler, rate limiter phi blocking, metrics và context propagation; semaphore Java có thể phù hợp với `tryAcquire` không chặn nhưng không thay giải pháp reactive admission đầy đủ.

### 11.3. Concurrency limit không thay rate limit

Nếu upstream giới hạn **100 request/giây** thay vì 6 request đang chạy, cần rate limiter theo đơn vị thời gian. Sáu HTTP/2 streams có thể hoàn thành rất nhanh và gửi hàng nghìn request/giây. Ngược lại, một rate limiter 100 request/giây không chắc giới hạn dưới 6 concurrent requests nếu latency rất cao.

Một hệ thống tin cậy có thể cần **ba hàng rào**:

- Rate limit theo hợp đồng đối tác.
- Concurrency/bulkhead theo logical request.
- Connection pool caps và acquire timeouts theo tài nguyên transport.

Các hàng rào có mục đích khác nhau; không cấu hình một hàng rào rồi coi như đã giải quyết hai hàng rào còn lại.

## 12. Chọn các con số thế nào?

Không có “maxTotal=100 là tốt nhất” cho mọi dịch vụ. Nên bắt đầu từ thông số thật:

1. **Nhu cầu lưu lượng:** requests/giây, burst, số route/host, concurrent callers.
2. **Latency:** p50, p95, p99 theo từng upstream và endpoint.
3. **Năng lực upstream:** giới hạn connection, concurrent requests, request rate, maximum streams.
4. **Tài nguyên local:** file descriptors, ephemeral ports, memory, thread pool, event-loop CPU.
5. **Kiểu protocol:** HTTP/1.1, HTTP/2 và mức multiplexing.
6. **Vòng đời body:** streaming, download lớn, SSE và thời gian giữ connection.
7. **Retry và redirects:** tăng số attempts/exchanges so với logical operations.

### 12.1. Little's Law cho ước lượng ban đầu

Với một hệ thống ổn định, quan hệ trung bình:

\[
L = \lambda \times W
\]

Trong đó:

- `L` là lượng công việc đồng thời trung bình ở phạm vi đo.
- `\lambda` là throughput trung bình (request/giây).
- `W` là thời gian trung bình một request tồn tại trong phạm vi đó (giây).

Ví dụ một upstream nhận 120 request/giây và mỗi call mất trung bình 0,15 giây, cần trung bình khoảng:

\[
120 \times 0{,}15 = 18 \text{ request đồng thời}
\]

Con số **18** là mức concurrency trung bình, **không tự động là 18 TCP connection**. HTTP/1.1 có thể gần hơn HTTP/2, còn phần queue và retry ảnh hưởng độ trễ thực. Cần load test với burst và p95/p99; không chọn cap chỉ bằng trung bình.

### 12.2. Tăng pool không chắc làm hệ thống nhanh hơn

Giả sử upstream bắt đầu chậm khi trên 10 concurrent requests. Tăng per-route từ 10 lên 30 có thể:

- Tăng throughput khi trước đó upstream còn capacity và bottleneck thực sự ở pool.
- **Hoặc** khiến server queue lâu hơn, tăng p99, 503 và retry storm nếu upstream đã đầy.

Dùng biểu đồ **throughput so với concurrency**, latency tail và error rate để xác định ngưỡng tối ưu. Khi thấy response latency tăng nhanh nhưng throughput không tăng, thường nên **giới hạn admission** thay vì cứ nâng maxTotal.

### 12.3. Chọn total và per-route có chủ đích

Nếu có ba upstream với nhu cầu peak lần lượt 10, 8 và 4 kết nối HTTP/1.1, có thể khởi đầu thử:

- Global total trong khoảng tổng nhu cầu có thêm headroom hợp lý theo tài nguyên local.
- Default per-route không vượt năng lực upstream yếu nhất nếu chưa override.
- Override riêng cho đối tác có quota nhỏ.
- Connection request timeout ngắn hơn business deadline tổng.
- Bounded admission limit để không để thread chờ vô hạn trong pool.
- Kiểm thử khi một upstream tê liệt và hai upstream còn lại khỏe.

Không dùng riêng tổng nhu cầu của mọi pod để đặt limit mỗi pod. Hãy tính **quota per instance** theo số replica và khả năng autoscaling.

## 13. Timeout phân tầng và phản hồi khi pool bão hòa

### 13.1. Bốn thời gian thường bị nhầm

| Giai đoạn | Timeout cần xem | Nếu hết hạn |
|---|---|---|
| Chờ pool lease/acquire | `connectionRequestTimeout` hoặc `pendingAcquireTimeout` | Request có thể chưa mở socket/gửi HTTP |
| TCP connect | Connect timeout | Thất bại ở thiết lập kết nối |
| TLS handshake | TLS/handshake timeout tùy transport | Không thiết lập được kênh bảo mật |
| Nhận response headers/body | Response/read timeout | Server/network chậm hoặc body bị gián đoạn |
| Tổng nghiệp vụ | Business deadline/call timeout | Có thể gồm queue, retry, decode và công việc khác |

Một error “timeout” phải được ghi kèm **giai đoạn** nếu có thể. Retry một lần bị pending acquire do pool bão hòa có thể làm thêm request tiến vào hàng đợi và khiến hệ thống khó phục hồi hơn.

### 13.2. Ví dụ tính deadline

Giả sử yêu cầu nghiệp vụ phải xong trong 4 giây. Nếu mỗi attempt được phép:

- Chờ pool tối đa 2 giây.
- Connect tối đa 2 giây.
- Chờ response tối đa 3 giây.
- Retry thêm hai lần.

Thì tổng thời gian tối đa lý thuyết có thể vượt xa 4 giây nếu không có **deadline chung** ở adapter/service. Cần phân bổ ngân sách theo remaining time:

- Không enqueue/acquire call mới khi deadline đã hết.
- Cắt ngắn timeout của attempt theo remaining budget khi transport hỗ trợ.
- Giới hạn retry/backoff trong deadline.
- Hủy công việc không còn giá trị, đồng thời nhớ rằng cancel **không chứng minh** server đã rollback thao tác ghi.

### 13.3. Pool acquire failure không phải HTTP 503

Khi pool từ chối vì đầy pending queue hoặc timeout acquire, có thể **không nhận được HTTP response**. Đây là lỗi **client-side resource saturation**, cần phân biệt với status 503 do upstream thực sự trả.

Không tự gán 503 vào metrics cho mọi lỗi pool. Giữ outcome như `pool_acquire_timeout` hoặc `pool_pending_limit`; tầng API bên ngoài có thể ánh xạ sang HTTP response phù hợp nhưng log/traces cần giữ nguyên nguyên nhân nội bộ.

## 14. Idle timeout, TTL và connection bị server đóng

Giới hạn số connection chỉ là một nửa của bài toán. Một connection idle quá lâu có thể đã bị proxy/load balancer đóng. Client giữ socket tưởng còn sống sẽ gặp reset/premature close khi tái sử dụng.

Các chính sách liên quan:

- **Max idle time:** thời gian một connection được phép nằm nhàn rỗi.
- **Max lifetime/TTL:** tuổi thọ tối đa của connection kể từ khi tạo, bất kể có bận hay không.
- **Validate after inactivity/stale check:** kiểm tra lại connection idle trước khi reuse theo khả năng transport.
- **Keep-alive policy:** duration server và client cho phép kết nối sống tiếp.
- **Idle eviction:** dọn các connection idle/expired theo chính sách.

**Không** đặt idle timeout dài hơn rất nhiều so với idle timeout chắc chắn của load balancer rồi kỳ vọng pool reuse luôn thành công. Nhưng cũng đừng đặt quá thấp làm tăng TCP/TLS handshakes không cần thiết. Hãy đo `new connections/sec` và reuse ratio khi thay chính sách.

Một connection đang phục vụ response body không bị “giải phóng” chỉ vì đến max idle time: **idle** chỉ bắt đầu khi connection không được lease phục vụ trao đổi theo semantics của transport. TTL/eviction có những giới hạn riêng đối với connection active cần xem tài liệu backend.

## 15. Vòng đời và chia sẻ pool trong ứng dụng Spring

### 15.1. Một hoặc vài HTTP client dùng chung theo policy

Trong Spring:

- `RestClient`/`RestTemplate` nên dùng cùng request factory nếu muốn chia sẻ Apache pool.
- `WebClient` nên dùng connector/resource factory được quản lý rõ bởi ApplicationContext hoặc Boot.
- OpenFeign cần xác minh HTTP backend thực sự, không dựa vào annotation `@FeignClient` để suy pool.
- JDK `HttpClient` và `OkHttpClient` nên được tái sử dụng qua các method, không tạo mới theo từng request.

Nếu cần cô lập tài nguyên cho một upstream có quota nhỏ hoặc streaming dài hạn, có thể tạo pool **riêng** cho upstream đó; nhưng tổng nhiều pool có thể vượt ngân sách socket của tiến trình nếu không hoạch định.

### 15.2. Shutdown và redeploy

Khi ApplicationContext dừng:

1. Ngừng nhận việc HTTP mới.
2. Cho inflight requests có cơ hội hoàn tất hoặc hủy theo graceful shutdown deadline.
3. Đóng underlying client/connection provider do context **sở hữu**.
4. Không đóng tài nguyên dùng chung nếu còn context/client khác sử dụng.
5. Đảm bảo restart tạo resources hợp lệ, không giữ reference đến pool đã dispose.

Với Reactor Netty global resources, gọi dispose khi một WebClient “không còn dùng nữa” có thể làm hỏng các client khác. Với Apache `CloseableHttpClient` do bean sở hữu, cấu hình `destroyMethod="close"` tại đúng bean rất quan trọng. Không tạo container-owned và manually-owned lifecycle mâu thuẫn nhau.

### 15.3. Response body và leak

Tất cả nhánh thành công, 4xx, 5xx, parse error, cancellation và streaming phải quản lý body/tài nguyên đúng cách. Dù pool có per-route cap lớn, nếu connection không được release thì `leased` vẫn tăng, các caller mới bị queue và timeout.

Theo dõi thời gian giữ connection và review những đoạn code:

- Trả `InputStream` ra khỏi scope đã đóng response.
- Gọi raw Feign `Response` nhưng không close.
- Không consume/discard body trong custom WebClient exchange.
- Đọc body lỗi để log rồi quên release/đọc lại.
- Có callback xử lý CPU lâu giữ slot connection.

## 16. Quan sát và vận hành: metric nào thật sự chứng minh pool đã ổn?

### 16.1. Apache HC5 PoolStats

| Metric | Nguồn | Ý nghĩa |
|---|---|---|
| `http.pool.leased` | `getTotalStats().getLeased()` | Connection đang cấp phát |
| `http.pool.available` | `getTotalStats().getAvailable()` | Connection idle sẵn có |
| `http.pool.pending` | `getTotalStats().getPending()` | Yêu cầu đang chờ lease |
| `http.pool.max` | `getTotalStats().getMax()` | Max của manager |
| `http.pool.route.pending` | `getStats(route).getPending()` | Bão hòa một route cụ thể |
| `http.pool.route.max` | `getStats(route).getMax()` | Giới hạn route đang áp dụng |

Lấy snapshot có tag upstream/route **được định danh ổn định**, không gắn raw query/path ID làm metric label.

### 16.2. Reactor Netty

Các metric phổ biến của `ConnectionProvider` khi bật Micrometer:

- `reactor.netty.connection.provider.active.connections`.
- `reactor.netty.connection.provider.idle.connections`.
- `reactor.netty.connection.provider.pending.connections`.
- `reactor.netty.connection.provider.pending.connections.time`.
- `reactor.netty.connection.provider.max.connections`.

Tên/nhãn metric phụ thuộc version; HTTP/2 cần thêm metric streams/request concurrency để không đánh đồng socket và work.

### 16.3. Quan sát end-to-end

Ngoài pool, phải có:

- HTTP request rate, p50/p95/p99 và error rate theo upstream.
- Số logical requests đang xử lý và admission rejected.
- Connect/TLS/response timeout, pool acquisition timeout phân biệt.
- Retry count/attempts, retry budget đã tiêu thụ.
- Connection create/close rate, reuse ratio nếu instrument được.
- JVM thread count, event-loop CPU, socket/file descriptor pressure.
- Upstream 429, 503 và Retry-After.
- Trace ID/correlation ID để liên hệ từ ingress đến outbound call.

Không log token, cookie, URL chứa thông tin cá nhân hoặc raw body nhạy cảm. Metric labels phải có cardinality thấp; per-route metric nên map sang tên service/route template ổn định, không đưa tenant ID động vào label.

### 16.4. Cách đọc dashboard

| Triệu chứng | Giả thuyết đầu tiên | Điều cần kiểm chứng |
|---|---|---|
| Pending tăng, leased tổng sát max | Global pool bão hòa | Max total, số call đang giữ connection, upstream latency |
| Pending một route tăng, total vẫn còn chỗ | Per-route cap | Route stats, key đúng route proxy/direct |
| Available lớn nhưng pending route tăng | Idle connection thuộc route khác, reuse không phù hợp hoặc policy | Per-route stats, route mapping, eviction |
| TCP connections thấp nhưng concurrency cao | HTTP/2 multiplexing | Stream concurrency và request metrics |
| Timeout sau tăng maxTotal | Upstream đã quá tải hoặc response body bị giữ | p99, 429/503, leased duration, retry |
| Số socket tăng sau deploy | Nhiều pool/client instance | Bean lifecycle, thread/connection count, shutdown |
| Pool acquire timeout nhưng upstream không thấy request | Chờ tại client | Admission + lease queue + timeout |
| Nhiều request cùng IP vượt quota | Host aliases/proxy route khác | Logical upstream grouping, gateway limits |

## 17. Phân tích ba sự cố phổ biến

### 17.1. Global còn trống nhưng một route timeout

**Bối cảnh:** Apache HC5 có `maxTotal=40`, `maxPerRoute=5`. Partner API bị chậm, 50 caller đồng thời.

**Quan sát:** `getTotalStats().getLeased()` chỉ 8, còn Partner route `getStats(route).getLeased()=5` và `getPending()` cao.

**Nguyên nhân có khả năng:** partner route đã chạm quota; remaining global slots không giúp riêng route đó.

**Xử lý:** xác minh năng lực thực của Partner API trước khi tăng per-route. Nếu server chỉ chịu 5 concurrent requests, cần admission/bulkhead để từ chối/chờ có hạn thay vì tăng connection. Nếu server còn headroom, điều chỉnh per-route và kiểm thử p95/p99, error rate.

### 17.2. Hai hostname cùng backend phá quota đối tác

**Bối cảnh:** một đối tác có hai hostname `api-a.partner.example` và `api-b.partner.example`, nhưng chung một gateway có limit 10 concurrent requests.

**Quan sát:** mỗi hostname có tối đa 10 connections nhưng gateway nhận được nhiều hơn 10 requests đồng thời và trả 429/503.

**Nguyên nhân:** per-host/per-destination quota không biết hai hostname thuộc cùng logical upstream.

**Xử lý:** tạo một logical partner bulkhead chung (10 hoặc thấp hơn), rate limiter theo quota và pool caps theo nhu cầu mạng. Nếu triển khai nhiều pod, giới hạn toàn cụm tại gateway/đối tác hoặc distributed quota; semaphore per pod không đủ.

### 17.3. Pool đầy nhưng server đã gửi response rất nhanh

**Bối cảnh:** Apache client gọi GET download file và đọc từng phần. Headers về sớm, nhưng application xử lý stream 30 giây; nhiều call mới chờ acquire.

**Nguyên nhân:** connection đang **leased** cho body streaming, không được release khi mới nhận headers.

**Xử lý:** streaming có giới hạn concurrency riêng, tiêu thụ/đóng body, không làm CPU-heavy operation trên đường đọc mạng và dùng deadline phù hợp. **Không** giả định cứ nhận status 200 là connection đã trở về pool.

## 18. Kiểm thử giới hạn connection có tính quyết định

Một test tốt phải quan sát **connection thực sự**, không chỉ số HTTP requests đã thành công. Có thể dùng MockWebServer, WireMock, stub server với TCP connection instrumentation hoặc Apache pool stats. Test tầng Spring mock thuần không đủ chứng minh TCP pool.

### 18.1. Ma trận test

| Test | Cấu hình / cách giả lập | Điều cần xác minh |
|---|---|---|
| Per-route cap HTTP/1.1 | MaxTotal=10, PerRoute=2, server giữ body | Không quá 2 connection leased cho route; pending tăng |
| Global cap | MaxTotal=3, PerRoute=3, hai route | Tổng leased không vượt 3 khi STRICT |
| Override per-route | Default=6, partner override=1 | Partner chỉ nhận 1 connection concurrent |
| Direct vs proxied route | Cùng target, một nhánh qua proxy | Route keys khác; override khớp route thực |
| Hai URL paths cùng origin | `/books` và `/orders` | Cùng route cap nếu cùng direct target/proxy policy |
| Hai host aliases cùng IP | DNS/stub phù hợp | Không giả định per-host cap = per-IP cap |
| Connection reuse | Hai request tuần tự có close body | Có thể dùng lại socket khi keep-alive hợp lệ |
| Body chưa đóng | Giữ response body | Leased tăng và pending acquire có thể xuất hiện |
| Acquire timeout | Server giữ connection, timeout thấp | Lỗi tại client khi chưa có connection |
| Pending max count | Queue đầy | Additional acquisition bị từ chối theo policy |
| Idle eviction | Connection rảnh lâu | Connection được dọn theo idle/TTL policy |
| HTTP/2 multiplexing | HTTP/2 server với nhiều streams | Số request có thể vượt số TCP connection |
| Retry storm | 503 cùng nhiều caller | Attempt budget, pending và latency được kiểm soát |
| Shutdown/restart | Spring context đóng rồi tạo lại | Không còn pool/socket leak |
| Proxy reset | Proxy cắt idle connection | Recovery/error classification đúng |

### 18.2. Test per-route bằng latch, không sleep cố định

Kịch bản test đề xuất:

1. Dựng HTTP/1.1 stub server có khả năng chặn xử lý request qua `CountDownLatch`.
2. Tạo Apache manager `STRICT` với `maxTotal=8`, `maxPerRoute=2`.
3. Dùng `ExecutorService` chạy 5 GET cùng một route, **đọc/đóng response sau khi latch được mở**.
4. Chờ cho đến khi server xác nhận hai request đã đến (có deadline bảo vệ test).
5. Kiểm tra `manager.getStats(route).getLeased()` không vượt 2; kiểm tra `getPending()` dương trong giai đoạn chờ.
6. Giải phóng một response; đợi request tiếp theo được phục vụ và xác minh không tạo connection vượt cap.
7. Đóng toàn bộ response, client và executor, assert `pending` về 0 sau khi hoàn tất trong một khoảng chờ hợp lý.

**Không** dùng `Thread.sleep(100)` làm bằng chứng giới hạn đã hoạt động. CPU/CI scheduling, network jitter và connection reuse có thể khiến test flake. Dùng latch, polling condition có deadline và thống kê server/pool ở đúng mốc.

### 18.3. Phân biệt ba nhóm phép thử

- **Unit test gateway:** fake HTTP outcome, xác minh bulkhead semaphore và retry policy.
- **Integration test client/transport:** HTTP stub thật, pool stats, timeout, connection count và cleanup.
- **Load test:** nhiều route, burst, HTTP/2, upstream saturation, autoscaling, SLO p95/p99.

Chỉ unit test code tính toán `maxTotal` mà không có HTTP traffic thật không chứng minh pool thực thi các giới hạn dự kiến. Ngược lại, chỉ đo số request thành công không chứng minh socket reuse hoặc đường proxy route đúng.

## 19. Những hiểu lầm cần tránh

1. **“Max total = tối đa request của toàn JVM.”** Sai nếu các client dùng pool khác nhau hoặc HTTP/2 multiplexing.
2. **“Per-route = per URL path.”** Sai: Apache route là đường mạng tới target/proxy.
3. **“Per-host = per IP.”** Sai: hostname aliases có thể trỏ cùng backend.
4. **“Max idle = max active.”** Sai, đặc biệt với OkHttp/JDK keep-alive cache.
5. **“Một connection = một request.”** Không đúng với HTTP/2.
6. **“Global còn hai slot thì route đang đầy vẫn chạy thêm hai request.”** Không, per-route cap vẫn áp dụng.
7. **“Nâng maxTotal là cách sửa mọi pending timeout.”** Không nếu per-route đầy hoặc upstream chậm.
8. **“Nâng maxPerRoute là cách tốt khi server trả 503.”** Có thể làm quá tải nặng hơn.
9. **“Pool acquire timeout là connect timeout.”** Không: acquire xảy ra trước khi thiết lập/ký gửi request trên connection.
10. **“Connection limit tự chặn requests/giây.”** Không: rate limit khác concurrency.
11. **“OkHttp Dispatcher giới hạn active TCP connections.”** Không, nó điều phối async calls.
12. **“OkHttp Dispatcher giới hạn luôn execute().”** Không như các call enqueue.
13. **“jdk.httpclient.connectionPoolSize=5 giới hạn 5 active calls.”** Sai: property liên quan HTTP/1.1 keep-alive cache.
14. **“Reactor maxConnections=20 là total của mọi host.”** Không phải trong mô hình per-remote-host pool phổ biến.
15. **“Có pool là có bounded request queue.”** Không nhất thiết; admission phải được thiết kế riêng.
16. **“Connection đã được release khi nhận response headers.”** Sai nếu body vẫn giữ socket.
17. **“Hết timeout POST có nghĩa server chưa thực hiện.”** Sai; cần idempotency và đối soát.
18. **“Một pod đặt quota 20 thì 20 pod vẫn tổng 20.”** Sai; quota per instance nhân theo số replica.
19. **“Tất cả Spring RestClient dùng cùng pool.”** Chỉ khi request factories/backends được chia sẻ tương ứng.
20. **“Tạo pool mới mỗi request giúp tải cân bằng hơn.”** Thường gây phân mảnh tài nguyên và phá reuse.

## 20. Checklist trước khi triển khai production

- [ ] Xác định transport thật: Apache HC5, Reactor Netty, OkHttp, JDK hay backend khác.
- [ ] Phân biệt max total connections, per route, per host, max idle và logical request concurrency.
- [ ] Với Apache HC5, đặt `maxTotal`, default per-route và override route đặc biệt nếu cần.
- [ ] Nếu yêu cầu hard cap, kiểm tra pool concurrency policy (ví dụ STRICT).
- [ ] Xác minh `HttpRoute` chính xác nếu có proxy/tunnel/local bind.
- [ ] Không nhầm route với HTTP path hoặc logical service name.
- [ ] Với Reactor Netty, hiểu `maxConnections` theo remote-destination pool và bounded pending acquire.
- [ ] Với OkHttp, không dùng maxIdleConnections như active cap; hiểu Dispatcher async-only.
- [ ] Với JDK HttpClient, không dùng keep-alive cache property làm concurrency throttle.
- [ ] Có admission/bulkhead theo logical upstream và rate limiter khi contract yêu cầu.
- [ ] Hạn chế queue/pending và đặt acquisition timeout theo business deadline.
- [ ] Có connect/TLS/read/response timeout riêng, cùng ngân sách tổng bao gồm retry.
- [ ] Retry có giới hạn và chính sách idempotency cho POST/PATCH/DELETE theo hợp đồng.
- [ ] Response body luôn được tiêu thụ/đóng, kể cả status lỗi, cancellation và streaming.
- [ ] Có policy idle TTL/keep-alive tương thích load balancer/proxy.
- [ ] Không tạo client/connection manager mới theo từng request.
- [ ] Resource shutdown thuộc đúng ApplicationContext/bean owner; không dispose shared pool sớm.
- [ ] Theo dõi leased/available/pending/max per-route và tổng; HTTP/2 cần stream metrics.
- [ ] Theo dõi logical concurrency, latency p95/p99, 429/503, retries và rejected admissions.
- [ ] Test bằng HTTP stub thật cho hai host, route proxy, body chậm, acquire timeout và reuse.
- [ ] Test tải khi nhiều pod cùng dùng upstream chung; tổng quota có được tuân thủ?
- [ ] Không ghi secrets, tenant IDs động hoặc URL chứa PII thành metric labels.

## 21. Câu hỏi tự kiểm tra

1. Giải thích vì sao `setMaxConnTotal(50)` và `setMaxConnPerRoute(10)` của Apache là hai mức giới hạn khác nhau.
2. Nếu global đang dùng 18/20 connection nhưng một route đã dùng 6/6, có thể cấp thêm connection cho route đó không?
3. Route của Apache khác path URL ra sao? Proxy CONNECT làm cấu hình per-route phức tạp hơn thế nào?
4. Hai hostname cùng IP có chắc chia sẻ một giới hạn per-host không?
5. Với HTTP/2, tại sao 5 TCP connections có thể phục vụ nhiều hơn 5 concurrent requests?
6. `ConnectionPool(8, 5, TimeUnit.MINUTES)` của OkHttp đặt giới hạn nào? Vì sao không phải hard active connection cap?
7. `Dispatcher.maxRequestsPerHost` có áp trực tiếp cho call `execute()` không?
8. `jdk.httpclient.connectionPoolSize` nói về loại connection nào? Vì sao không nên dùng như max active connections?
9. Với Reactor Netty `maxConnections(12)`, ba remote hosts có thể khiến tổng connection của provider vượt 12 không?
10. Khi pool pending tăng nhưng available connection tổng vẫn còn, những nguyên nhân nào cần kiểm tra?
11. `connectionRequestTimeout` khác `connectTimeout` ra sao?
12. Vì sao response body chưa được đóng có thể gây pool exhaustion?
13. Tại sao business deadline cần bao gồm pool acquire, connect, response và retry?
14. Tại sao phải có bulkhead logical request riêng khi kết nối hỗ trợ HTTP/2 multiplexing?
15. Một ứng dụng có 8 pod, mỗi pod maxTotal=30. Tổng số connection có thể lên bao nhiêu nếu mọi pod cùng gọi một upstream?
16. Mô tả một test dùng latch để chứng minh `maxPerRoute=2` và không phụ thuộc timing cứng.
17. Nếu upstream liên tục trả 503, tăng per-route từ 10 lên 100 có thể gây tác dụng phụ gì?
18. Khi nào nên tách connection provider riêng cho một upstream, và khi nào nên chia sẻ?
19. Hãy liệt kê các metric cần hiển thị để phân biệt pool saturation với server latency cao.
20. Vì sao chỉ thử một GET 200 không đủ xác minh giới hạn connection và lifecycle?

## 22. Tài liệu tham khảo

- **Apache HttpComponents Client 5 — Connection management:** tổng connection và per-route cap, idle expiry/TTL và pooling manager. https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html
- **Apache HttpClient 5 — PoolingHttpClientConnectionManagerBuilder:** `setMaxConnTotal`, `setMaxConnPerRoute`, pooling concurrency policy. https://hc.apache.org/components/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManagerBuilder.html
- **Apache HttpClient 5 — HttpRoute:** target, proxy, secure, tunnel và local address. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/HttpRoute.html
- **Reactor Netty — HTTP Client Reference, Connection Pool:** per-remote-host connection provider, pending queue, timeout, HTTP/2 và metrics. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **Reactor Netty — ConnectionProvider Javadoc:** `maxConnections`, `pendingAcquireMaxCount`, resource ownership và disposal. https://docs.spring.io/projectreactor/reactor-netty/docs/current/api/reactor/netty/resources/ConnectionProvider.html
- **OkHttp — Connections:** connection reuse, HTTP/1.1 và HTTP/2. https://square.github.io/okhttp/features/connections/
- **OkHttp — API ConnectionPool và Dispatcher:** idle connection retention, asynchronous call scheduling và per-host calls. https://square.github.io/okhttp/
- **Java SE — java.net.http module properties:** `jdk.httpclient.connectionPoolSize` dành cho HTTP/1.1 keep-alive cache; các implementation properties. https://docs.oracle.com/en/java/javase/24/docs/api/java.net.http/module-summary.html
- **Spring Framework — REST Clients:** `RestClient`, `RestTemplate`, `ClientHttpRequestFactory` và lựa chọn HTTP backend. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient Configuration:** Reactor Netty resources và connector lifecycle. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html
- **RFC 9113 — HTTP/2:** multiplexing, stream lifecycle và concurrency. https://www.rfc-editor.org/rfc/rfc9113
- **RFC 9110 — HTTP Semantics:** kết nối, HTTP representation và phương thức an toàn/idempotent. https://www.rfc-editor.org/rfc/rfc9110

**Ghi nhớ:** Giới hạn **tổng**, **theo host** và **theo route** kiểm soát *tài nguyên connection theo phạm vi pool*, không tự động kiểm soát *toàn bộ logical requests hoặc request rate*. Muốn HTTP client tin cậy, cần đo đúng phạm vi từng giới hạn, tách HTTP/1.1 khỏi HTTP/2, cấp phép công việc bằng admission/bulkhead, đặt timeout nhiều tầng, đóng body đúng cách và kiểm thử nhiều host/route dưới tải thật.
