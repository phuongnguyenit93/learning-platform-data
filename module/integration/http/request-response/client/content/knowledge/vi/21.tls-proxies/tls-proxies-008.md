# Phân biệt lỗi TLS, lỗi proxy và lỗi ứng dụng

Một HTTP client Java gọi `https://inventory.example.com/v1/stock` nhưng thất bại. Trong log có thể thấy `SSLHandshakeException`, `PKIX path building failed`, `407 Proxy Authentication Required`, `502 Bad Gateway`, `HttpTimeoutException` hoặc lỗi giải mã JSON. Nếu tất cả chỉ được gọi là “HTTP client error”, kỹ sư có thể sửa sai tầng: tăng timeout khi chứng chỉ sai, retry mãi khi proxy yêu cầu xác thực, hoặc tắt xác minh TLS để che giấu một lỗi cấu hình.

Bài thuộc chương **TLS và proxy** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, hướng đến thiết kế HTTP client tin cậy trên **Java 21**, **Spring Framework 6.1/Spring Boot 3.3**, **JDK HttpClient**, **Spring RestClient/WebClient** và **Apache HttpClient 5**. Ta sẽ phân biệt lỗi TLS, lỗi proxy và lỗi ứng dụng dựa trên **giai đoạn request, response thực nhận và điểm phát sinh**, kết hợp xử lý timeout, retry, bảo mật, quan sát và kiểm thử mạng bất thường.

**Nguyên tắc cốt lõi:** không phải mọi lỗi xảy ra khi gọi URL HTTPS đều là lỗi TLS; không phải mã `502` nào cũng chứng minh corporate proxy hỏng; và một lỗi handshake xảy ra trước HTTP thường **không có status code từ origin**.

## 1. Năm tầng để chẩn đoán outbound HTTP

Một request HTTPS trực tiếp thường đi qua:

```mermaid
flowchart TD
    A["Ứng dụng chuẩn bị URI, header, method"] --> B["DNS: resolve hostname"]
    B --> C["TCP connect:443"]
    C --> D["TLS handshake + kiểm chứng certificate/hostname"]
    D --> E["HTTP request và response"]
    E --> F["Đọc body, decode, validate nghiệp vụ"]
```

Nếu đi qua **HTTP forward proxy**, có thêm pha đàm phán proxy:

```mermaid
flowchart TD
    A["Java HTTP client"] --> B["Chọn proxy / bypass rule"]
    B --> C["TCP connect tới HTTP proxy"]
    C --> D["CONNECT origin.example.com:443"]
    D --> E{"Proxy cho tunnel?"}
    E -->|"407/403/502 hoặc lỗi mạng"| X["Proxy negotiation failure"]
    E -->|"200 Connection Established"| F["TLS handshake tới origin qua tunnel"]
    F --> G["HTTP request tới origin"]
    G --> H["HTTP response và decode"]
```

Sơ đồ giả định proxy chỉ chuyển tiếp tunnel. Nếu doanh nghiệp bật **TLS inspection**, TLS peer và chứng chỉ client nhận được có thể thuộc hệ thống trung gian đã được ủy quyền. Với **HTTPS proxy**, còn có một kết nối TLS riêng tới proxy **trước khi** CONNECT.

| Giai đoạn | Lỗi minh họa | Có HTTP status origin chưa? |
|---|---|---|
| DNS | `UnknownHostException` | Chưa |
| TCP connect | `ConnectException`, connect timeout | Chưa |
| HTTP proxy negotiation | `407`, CONNECT denied, tunnel error | Chưa; có thể có proxy response |
| TLS handshake | `SSLHandshakeException`, certificate error | Chưa, nếu TLS origin chưa hoàn tất |
| HTTP exchange | `400`, `401`, `429`, `500`, `503` | Có response từ một HTTP hop |
| Response body/codec | Reset giữa stream, JSON sai schema | Có thể đã nhận status |
| Logic nghiệp vụ | Không tìm thấy đơn hàng, validation fail | Phụ thuộc API contract |

**Cần hỏi ba câu:** đã tới giai đoạn nào? Có HTTP response không? Nếu có, hop nào gửi response?

## 2. TLS lỗi nghĩa là gì?

TLS đảm bảo bảo mật đường truyền và xác thực danh tính peer. HTTP client Java có thể từ chối tiếp tục nếu server certificate, phiên bản giao thức hoặc chính sách mTLS không tương thích.

Các lỗi TLS thường gặp:

| Dấu hiệu | Nguyên nhân có thể | Hành động phù hợp |
|---|---|---|
| `SSLHandshakeException` + `PKIX path building failed` | Không xây được trust chain tới CA tin cậy | Kiểm tra issuer, intermediate cert, truststore |
| `CertificateExpiredException` | Certificate hết hạn | Kiểm tra clock, rotate certificate đúng quy trình |
| `CertificateNotYetValidException` | Certificate chưa tới thời điểm hiệu lực | Kiểm tra thời gian hệ thống và chu kỳ phát hành |
| Hostname mismatch / SAN không khớp | Tên trong URL không thuộc danh tính certificate | Sửa hostname/certificate SAN, không tắt verify |
| `SSLProtocolException` | Giao thức TLS không tương thích hoặc record lỗi | Kiểm tra TLS versions/peer diagnostics |
| TLS alert `handshake_failure` | Không thể hoàn tất handshake vì nhiều nguyên nhân | Xem log hai phía, policy/cipher/client cert |
| TLS alert `certificate_required` | Peer muốn client certificate | Kiểm tra mTLS client keypair và đúng hop |
| SNI/ALPN negotiation failure | Không thống nhất virtual host/giao thức | Kiểm tra hostname, TLS routing, HTTP/1.1–HTTP/2 |
| `SSLException` sau handshake | TLS record, kết nối reset hoặc peer đóng | Phân biệt lỗi stream/transport và TLS session |

**Không kết luận certificate hết hạn chỉ vì exception là `SSLHandshakeException`.** Đó là một nhóm exception rộng. Phải xem cause chain, certificate details được phép ghi, SNI/hostname, truststore và log peer.

### 2.1. Truststore, keystore và mTLS

- **Truststore** chứa các trust anchors/CA để xác minh chứng chỉ **peer**.
- **Keystore chứa private key và certificate chain** giúp client chứng minh danh tính trong mTLS.
- **Proxy username/password** là HTTP proxy authentication, không phải TLS private key.
- **Origin bearer token** là credentials truy cập API, không phải chứng chỉ TLS.

Ví dụ:

```text
Origin URL:
  https://inventory.example.com

Certificate SAN:
  DNS:stock.internal.example
  DNS:warehouse.internal.example

Trust chain: hợp lệ
Hostname match: KHÔNG

Kết luận: không được chấp nhận identity của peer,
dù CA có thể đáng tin cậy.
```

Giải pháp đúng là dùng endpoint hostname có trong certificate hoặc cấp lại certificate có SAN phù hợp. **Không chuyển sang trust-all hoặc tắt hostname verification.**

### 2.2. TLS inspection trong mạng doanh nghiệp

Một corporate proxy có thể giải mã và kiểm tra HTTPS theo chính sách được phê duyệt. Khi đó proxy tạo chứng chỉ tương ứng tên origin, ký bằng CA nội bộ, rồi tạo TLS session tới client.

Điều cần kiểm tra:

1. Proxy có được tổ chức ủy quyền TLS inspection cho route này không?
2. Chứng chỉ mà Java nhận được do CA nào cấp?
3. CA doanh nghiệp đã được phép nằm trong truststore của ứng dụng chưa?
4. SAN vẫn khớp origin hostname không?
5. Có mTLS end-to-end tới origin cần **bypass** inspection không?
6. Có certificate pinning hoặc policy bảo mật khiến inspection không phù hợp không?

**Nhập tùy tiện một CA vào truststore là mở rộng vùng tin cậy**, không phải một thao tác “sửa lỗi mạng” vô hại.

## 3. Lỗi proxy: khi nào request bị chặn trước TLS tới origin?

Proxy có thể xử lý authentication, domain allowlist, route, quota hoặc mở CONNECT tunnel. Một lỗi ở proxy không nhất thiết chứng minh origin đang lỗi.

Ví dụ HTTPS qua HTTP proxy:

```http
CONNECT inventory.example.com:443 HTTP/1.1
Host: inventory.example.com:443
```

Nếu thành công, proxy có thể trả:

```http
HTTP/1.1 200 Connection Established
```

**Đây là 200 của CONNECT, không phải HTTP 200 từ API tồn kho.** Sau thông điệp này, client mới bắt đầu TLS handshake tới origin thông qua tunnel.

Khi proxy yêu cầu xác thực:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
```

HTTP 407 yêu cầu credentials dành cho proxy. Không gửi origin bearer token vào Proxy-Authorization và cũng không lấy proxy password thay thế cho `Authorization` của origin.

### 3.1. Những lỗi proxy cần phân biệt

| Dấu hiệu | Ý nghĩa có thể | Kiểm tra |
|---|---|---|
| TCP connect refused tới proxy host | Proxy service/port unreachable | Host, port, firewall, proxy DNS |
| `407 Proxy Authentication Required` | Proxy credentials/challenge không hợp lệ hoặc thiếu | Authenticator, scheme, secret rotation |
| `403` trong CONNECT | Proxy policy không cho kết nối | ACL, hostname/port, bypass |
| `502` từ proxy | Proxy không lấy được response upstream hợp lệ | Proxy logs, DNS/route/TLS phía proxy |
| `504` từ proxy/gateway | Trung gian hết thời gian chờ upstream | Gateway latency/timeouts, origin |
| Proxy đóng tunnel đột ngột | TCP reset/EOF | Proxy limits, idle timeout, network |
| Proxy redirect tới portal | Captive proxy/policy | Endpoint route và trusted network |
| Host nội bộ đi sai qua proxy | Bypass/no_proxy không đúng | ProxySelector/route planner |

**Một HTTP 502 không đủ chứng minh lỗi corporate proxy.** CDN, API gateway hoặc reverse proxy của origin cũng có thể trả 502. Cần route, hop/source và access logs/tracing.

### 3.2. CONNECT 407 có thể không thành HttpResponse trong app

Các HTTP clients thường xử lý CONNECT như một bước nội bộ. Nếu CONNECT bị 407/403/502, tầng gọi `send(...)` hoặc `retrieve()` **có thể nhận exception về tunnel/proxy negotiation**, không có response object với status tương ứng từ origin.

Do đó classifier không thể chỉ kiểm tra:

```java
if (response.statusCode() == 407) {
    // Không bao phủ mọi trường hợp lỗi CONNECT.
}
```

Cần nhận diện exception/cause hoặc telemetry ở tầng transport, và nếu có thì ghi **proxy status riêng với origin response status**.

### 3.3. HTTP proxy và HTTPS proxy không giống nhau

- **HTTP proxy:** kết nối client–proxy thường là TCP HTTP không được TLS bảo vệ; HTTPS origin thông thường đi qua CONNECT rồi TLS tới origin.
- **HTTPS proxy:** client có thể phải thiết lập TLS **tới proxy** trước khi CONNECT; sau đó thêm TLS tới origin.
- **TLS-inspecting proxy:** có thể chấm dứt và khởi tạo lại TLS; trust boundary và peer identity thay đổi.

Với HTTPS proxy, có thể có **hai lỗi TLS ở hai hop khác nhau**. Khi điều tra, phải biết đang xác minh certificate của proxy hay của origin.

## 4. Lỗi HTTP/ứng dụng phát sinh sau khi nào?

Nếu HTTP response đã đến ứng dụng, kết nối transport có thể đã hoạt động đủ để nhận status. HTTP status biểu diễn kết quả của một HTTP hop theo hợp đồng, không phải tên của exception TCP/TLS.

| HTTP status | Thường hiểu như | Hướng xử lý |
|---|---|---|
| `400 Bad Request` | Request sai cú pháp/contract | Sửa URI, query, headers, body |
| `401 Unauthorized` | Authentication cho resource HTTP không đạt | Kiểm tra origin token/credentials |
| `403 Forbidden` | Không được phép | Kiểm tra quyền/policy; xác định hop |
| `404 Not Found` | Resource không tìm thấy | Xem contract và định danh |
| `409 Conflict` | Trạng thái nghiệp vụ xung đột | Điều phối state/idempotency |
| `412 Precondition Failed` | Điều kiện như If-Match không đúng | Kiểm tra concurrency/ETag |
| `422 Unprocessable Content` | Body có nghĩa nhưng không xử lý được | Validation schema/nghiệp vụ |
| `429 Too Many Requests` | Bị rate limit | Xem Retry-After/quota/deadline |
| `500 Internal Server Error` | Server error | Giám sát upstream, retry có điều kiện |
| `502 Bad Gateway` | Gateway/proxy gặp lỗi upstream | Chẩn đoán hop nguồn |
| `503 Service Unavailable` | Tạm không sẵn sàng | Backoff và Retry-After |
| `504 Gateway Timeout` | Gateway không nhận được upstream response kịp | Không gọi là local client timeout |

### 4.1. Origin 401 và proxy 407

- **401** liên quan authentication của HTTP resource tại origin hoặc một gateway đứng trước resource.
- **407** liên quan proxy authentication, thường kèm `Proxy-Authenticate`.
- **Authorization** và **Proxy-Authorization** là hai header khác scope.

Nếu Inventory API trả 401 sau TLS thành công, làm mới origin OAuth token theo policy có thể phù hợp. Nếu proxy CONNECT trả 407, refresh bearer token Inventory thường **không** giải quyết gì.

### 4.2. Lỗi ứng dụng có thể xảy ra với status 200

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"SKU-100","available":"unknown"}
```

Nếu DTO yêu cầu available là integer, JSON có thể không map được hoặc vi phạm contract. Lúc này TLS và HTTP routing đã hoạt động, nhưng **body/contract** không hợp lệ.

Không retry network vô điều kiện khi decode lỗi; đó có thể là lỗi bền vững của schema hoặc upstream payload.

## 5. Lỗi DNS và TCP là nhóm riêng

Không nên gộp DNS/TCP failure vào TLS hoặc proxy chỉ vì URL là HTTPS.

### DNS failure

Java có thể ném `UnknownHostException` nếu không phân giải được hostname cần thiết. Nhưng khi đi qua proxy:

- Client thường phân giải **hostname proxy** để mở TCP tới nó.
- Proxy có thể là bên phân giải hostname origin.
- Một lỗi DNS origin phía proxy có thể được biến thành 502/exception từ proxy, không phải UnknownHostException phía client.

Cần kiểm tra **hop nào thực sự DNS-resolve**.

### TCP connect failure

`ConnectException` có thể báo connection refused hoặc lỗi thiết lập TCP. Nếu đang kết nối tới proxy, đó là network route tới proxy; nếu direct, đó là route tới origin.

Không nhầm connect timeout với:

- Proxy CONNECT timeout.
- TLS handshake timeout.
- HTTP response timeout.
- HTTP `504 Gateway Timeout` do gateway trả.

Không tăng `connectTimeout` khi certificate chain không được tin cậy: handshake sẽ tiếp tục thất bại.

## 6. Cây quyết định phân loại lỗi theo phase

```mermaid
flowchart TD
    A["HTTP client call thất bại"] --> B{"Đã có HTTP response từ API/gateway?"}
    B -->|"Có"| C{"Có status và body?"}
    C -->|"401/403/400/422"| D["HTTP auth/authorization/contract"]
    C -->|"429/5xx"| E["HTTP rate limit/server/gateway"]
    C -->|"2xx nhưng decode sai"| F["Decode / application contract"]
    C -->|"Khác"| G["Xử lý theo API contract"]
    B -->|"Không"| H{"Lỗi ở phase nào?"}
    H -->|"DNS / TCP"| I["Network route/connect"]
    H -->|"Proxy CONNECT/auth"| J["Proxy negotiation"]
    H -->|"TLS handshake"| K["TLS certificate/identity/protocol"]
    H -->|"Local timeout"| L["Acquire/connect/handshake/response"]
    H -->|"Body stream / reset"| M["Transport I/O; có thể đã thấy headers"]
    H -->|"Không rõ"| N["UNKNOWN; cần thêm evidence"]
```

Một phân loại tốt cần:

1. Ưu tiên **HTTP response đã quan sát** khi có status.
2. Giữ **cause chain**, không chỉ message đầu tiên.
3. Biết **proxy route** và phase thất bại nếu transport có instrumentation.
4. Không gán `http.status_code` khi request thất bại trước HTTP.
5. Phân biệt **local timeout** và HTTP 408/504.
6. Không quy kết source chỉ dựa vào status 502/504.

Với streaming response, client có thể đã nhận status 200 rồi lỗi reset giữa body. Nên lưu **status 200 đã thấy và body I/O failure**, không ghi là response 200 hoàn chỉnh.

## 7. Java 21 JDK HttpClient: gọi trực tiếp và qua proxy

### 7.1. HTTPS trực tiếp

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(700))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://inventory.example.com/v1/stock"))
        .timeout(Duration.ofSeconds(2))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());

System.out.println("Status = " + response.statusCode());
```

Nếu `send()` ném exception trước khi trả `HttpResponse`, không thể đọc status từ biến `response`. Chẳng hạn SSL handshake failure thường xảy ra trước khi HTTP exchange origin bắt đầu.

### 7.2. HTTPS qua HTTP proxy

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient proxyClient = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.corp.internal", 3128)))
        .connectTimeout(Duration.ofMillis(700))
        .build();
```

Cấu hình minh họa proxy cố định; không bao gồm authentication, proxy bypass, truststore hoặc mTLS. Khi origin URL dùng HTTPS và HTTP proxy, client thường thực hiện CONNECT trước TLS origin.

Không giả định JDK HttpClient, curl, Apache HC5 và Reactor Netty tự hiểu `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY` giống nhau. Kiểm tra proxy selector/route planner được **client thật** sử dụng.

### 7.3. Chọn đúng nguồn credentials

- Origin bearer token dùng cho Inventory API trong HTTP request gửi tới origin.
- Proxy credentials dùng để vượt proxy authentication.
- TLS truststore chứa CA tin cậy.
- mTLS client keystore chứa private key/certificate của client.

Không truyền proxy password trong URI query, không log `Authorization` hoặc `Proxy-Authorization`, không gửi origin token sang một proxy không được tin cậy. Khi doanh nghiệp có TLS inspection, cần xem lại chính sách vì proxy có thể xem nội dung ứng dụng sau khi chấm dứt TLS.

## 8. Java exception taxonomy và cause chain

| Exception | Khả năng liên quan | Lưu ý |
|---|---|---|
| `SSLHandshakeException` | TLS handshake/certificate/mTLS | Không đủ để biết nguyên nhân cụ thể |
| `SSLPeerUnverifiedException` | TLS peer identity | Có thể liên quan xác minh peer |
| `SSLProtocolException` | TLS protocol | Cần thêm alert/log |
| `SSLException` | TLS khác | Có thể bọc bởi IOException |
| `UnknownHostException` | DNS | Có thể là proxy hostname |
| `ConnectException` | TCP connect | Xác minh hop đang connect |
| `HttpConnectTimeoutException` | JDK connect timeout | Là subtype của HttpTimeoutException |
| `HttpTimeoutException` | JDK request timeout | Không phải HTTP 504 |
| `SocketTimeoutException` | Socket I/O timeout | Xác định pha từ transport |
| `IOException` | Transport/proxy/stream rộng | Không tự gán TLS |
| `InterruptedException` | Caller/task interrupt | Restore interrupt và dừng |

**Bẫy thứ tự:** `HttpConnectTimeoutException` là subtype của `HttpTimeoutException`; SSL exception cũng là IOException. Phải bắt cụ thể trước tổng quát.

Ví dụ JDK:

```java
import java.io.IOException;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;
import javax.net.ssl.SSLHandshakeException;

try {
    HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

    handleHttpStatusAndBody(response);

} catch (SSLHandshakeException ex) {
    throw new TlsFailure("TLS handshake failed", ex);

} catch (HttpConnectTimeoutException ex) {
    throw new TransportFailure("Connect timed out", ex);

} catch (HttpTimeoutException ex) {
    throw new TransportFailure("Request timed out", ex);

} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new TransportFailure("Operation interrupted", ex);

} catch (IOException ex) {
    throw new TransportFailure("Network I/O failed", ex);
}
```

`TlsFailure`, `TransportFailure` và `handleHttpStatusAndBody` là các thành phần ứng dụng tự định nghĩa. Code minh họa thứ tự catch, không phải một chương trình hoàn chỉnh độc lập.

### 8.1. Cause chain có thể bị framework bọc

Một Spring client có thể ném `ResourceAccessException` chứa `SSLHandshakeException` ở cause sâu hơn. Reactor Netty có thể ném exception riêng cho proxy connect. Không kiểm tra chỉ một message ở top-level rồi dừng.

Một classifier tối thiểu:

```java
import java.net.ConnectException;
import java.net.UnknownHostException;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;
import javax.net.ssl.SSLException;
import javax.net.ssl.SSLHandshakeException;

enum FailureKind {
    TLS_HANDSHAKE, TLS_OTHER, DNS,
    CONNECT_TIMEOUT, REQUEST_TIMEOUT,
    TCP_CONNECT, OTHER_TRANSPORT
}

static FailureKind classify(Throwable error) {
    for (Throwable cause = error;
            cause != null; cause = cause.getCause()) {

        if (cause instanceof SSLHandshakeException) {
            return FailureKind.TLS_HANDSHAKE;
        }
        if (cause instanceof SSLException) {
            return FailureKind.TLS_OTHER;
        }
        if (cause instanceof HttpConnectTimeoutException) {
            return FailureKind.CONNECT_TIMEOUT;
        }
        if (cause instanceof HttpTimeoutException) {
            return FailureKind.REQUEST_TIMEOUT;
        }
        if (cause instanceof UnknownHostException) {
            return FailureKind.DNS;
        }
        if (cause instanceof ConnectException) {
            return FailureKind.TCP_CONNECT;
        }
    }
    return FailureKind.OTHER_TRANSPORT;
}
```

Classifier này chỉ là bước đầu, **chưa tự phân biệt proxy 407, gateway 502, response body errors hay cancellation**. Trong production, cần bổ sung phase/route/response status, kiểm tra cause-chain không có vòng lặp, và unit/integration test với exception thật của phiên bản HTTP transport.

## 9. Spring RestClient: HTTP response error khác transport error

Spring Framework 6.1 `RestClient.retrieve()` theo mặc định có cơ chế xử lý status 4xx/5xx thành exception HTTP, còn vấn đề I/O thường xuất hiện qua `ResourceAccessException` hoặc wrapper phù hợp.

```java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

public final class InventoryGateway {
    private final RestClient client;

    public InventoryGateway(RestClient client) {
        this.client = client;
    }

    public StockDto getStock(String sku) {
        try {
            return client.get()
                    .uri("/v1/stock?sku={sku}", sku)
                    .retrieve()
                    .body(StockDto.class);

        } catch (RestClientResponseException ex) {
            // Có HTTP status thật từ một HTTP hop.
            throw new InventoryHttpFailure(
                    ex.getStatusCode().value(), ex);

        } catch (ResourceAccessException ex) {
            // DNS/TCP/TLS/proxy tunnel/timeout có thể nằm trong cause.
            throw new InventoryTransportFailure(ex);
        }
    }
}
```

`StockDto` và các exception là loại ứng dụng tự định nghĩa. Khi dùng `exchange(...)` hoặc `onStatus(...)` tùy chỉnh, flow/exception có thể khác.

**Không tự gán status 503 cho mọi `ResourceAccessException`.** Nếu lỗi TLS xảy ra trước HTTP response, không có HTTP status origin.

### 9.1. Apache HttpClient 5 qua HTTP proxy

Một cấu hình minh họa Spring Boot 3.3:

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.http.HttpHost;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class InventoryClientConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient inventoryApacheClient() {
        return HttpClients.custom()
                .setProxy(new HttpHost(
                        "http", "proxy.corp.internal", 3128))
                .build();
    }

    @Bean
    RestClient inventoryRestClient(
            RestClient.Builder builder,
            CloseableHttpClient inventoryApacheClient) {
        return builder
                .baseUrl("https://inventory.example.com")
                .requestFactory(
                        new HttpComponentsClientHttpRequestFactory(
                                inventoryApacheClient))
                .build();
    }
}
```

Mẫu chưa có proxy auth, bypass, TLS/mTLS, timeouts hoặc pool tuning. Chúng phải được cấu hình theo bảo mật/khả năng upstream. Nếu một số destination đi trực tiếp, không áp proxy toàn cục cho client đó mà không xét route planner hoặc tách client phù hợp.

Lỗi CONNECT trong Apache HC5 có thể được bọc/biểu diễn theo transport version. Hãy test thực tế rằng `407`/`403` trong CONNECT không bị log thành HTTP response 401 từ origin.

## 10. Spring WebClient và Reactor Netty

Với `retrieve()`, Spring WebClient thường tạo `WebClientResponseException` khi HTTP response có status lỗi, và `WebClientRequestException` cho những vấn đề lúc thực hiện request (transport, tunnel, DNS, TLS, timeout...).

```java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.core.publisher.Mono;

Mono<StockDto> getStock(WebClient client, String sku) {
    return client.get()
            .uri("/v1/stock?sku={sku}", sku)
            .retrieve()
            .bodyToMono(StockDto.class)
            .onErrorMap(WebClientResponseException.class, ex ->
                    new InventoryHttpFailure(
                            ex.getStatusCode().value(), ex))
            .onErrorMap(WebClientRequestException.class, ex ->
                    new InventoryTransportFailure(ex));
}
```

Các loại StockDto/Inventory... là ứng dụng tự định nghĩa. Nếu dùng `exchangeToMono` với status handler riêng, semantics phải dựa trên code thực.

### 10.1. Reactor Netty với HTTP proxy

```java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.transport.ProxyProvider;

HttpClient transport = HttpClient.create()
        .proxy(spec -> spec
                .type(ProxyProvider.Proxy.HTTP)
                .host("proxy.corp.internal")
                .port(3128));

WebClient inventoryClient = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
```

Đoạn này chưa bao gồm proxy credentials, bypass, SSL context, timeout và connection pool. Khi CONNECT không thành công, lỗi có thể đi qua transport exception thay vì WebClientResponseException(407). Không retry mọi WebClientRequestException, bởi lỗi TLS trust hoặc proxy authentication có thể cần sửa cấu hình.

## 11. Timeout có thể phát sinh ở nhiều giai đoạn

```text
Caller
  1) Chờ semaphore/bulkhead
  2) Chờ connection pool cấp slot
  3) DNS và TCP connect tới proxy/origin
  4) Proxy authentication và CONNECT tunnel
  5) TLS handshake
  6) Gửi HTTP request
  7) Chờ HTTP response headers/body
  8) Decode JSON, validate, xử lý nghiệp vụ
```

| Timeout | Ý nghĩa | Không đồng nghĩa |
|---|---|---|
| Bulkhead wait | Chờ admission permit | Connect timeout |
| Connection acquisition | Chờ connection pool | HTTP 504 |
| TCP connect | Mở TCP tới hop được chọn | TLS trust failure |
| Proxy tunnel | Chờ CONNECT negotiation | HTTP response origin |
| TLS handshake | Chờ TLS negotiation | Kết quả application |
| Response/read | Chờ response hoặc dữ liệu | Server rollback |
| Business deadline | Tổng nhiều attempts/steps | Một timer đơn lẻ của transport |

Không mặc định `connectTimeout` của mọi HTTP client bao gồm cả TLS handshake. Phạm vi phụ thuộc transport/version và cách cấu hình riêng.

**Ví dụ:**

- Proxy TCP không kết nối được: `ConnectException` tới proxy.
- Proxy CONNECT 200, TLS chain sai: lỗi TLS.
- TLS thành công, API trả 503: HTTP error.
- API trả 200, JSON sai: contract/decode error.
- Local request timeout: exception không có HTTP status, trừ khi response đã quan sát trước đó.

## 12. Cấu hình TLS an toàn và ngăn rò credentials

### 12.1. Không tắt xác minh TLS

Những cách “sửa” sai:

- Trust tất cả X.509 certificates.
- Tắt hostname validation.
- Cho phép TLS/cipher yếu không phù hợp policy.
- Hạ từ HTTPS xuống HTTP không có chấp thuận.
- Copy truststore/CA chưa xác minh nguồn từ Internet.
- Ghi private key, proxy password hoặc bearer token vào log.
- Retry tự động với client insecure sau khi client bảo mật bị lỗi.

Các cách trên có thể tạo **kết nối thành công tới peer không được xác thực**. Với API thanh toán hoặc dữ liệu người dùng, hậu quả là lộ token và payload.

### 12.2. JVM truststore

Các JVM properties thường gặp:

```text
-Djavax.net.ssl.trustStore=/secure/config/corporate-trust.p12
-Djavax.net.ssl.trustStoreType=PKCS12
```

Nếu cần password, lấy từ secret manager, tránh đặt plaintext trong source hoặc command line bị ghi lại. Phải xác định thời điểm SSLContext/client được tạo; đổi system properties sau khi HTTP client đã chạy không đảm bảo client có cấu hình TLS mới.

### 12.3. mTLS và hai TLS hops

Khi client kết nối tới **HTTPS proxy** rồi tunnel tới **origin HTTPS**, có thể có hai phiên TLS riêng. Nếu origin yêu cầu mTLS, client certificate cho origin phải được gửi trong **đúng session**. TLS inspection có thể không tương thích mTLS end-to-end, cần bypass hoặc kiến trúc được duyệt.

Không sửa lỗi `certificate_required` bằng cách nhập thêm username/password proxy. Cần xác định peer TLS nào yêu cầu client certificate.

### 12.4. SSRF, redirect và proxy bypass

Nếu URI có thể được người dùng điều khiển, phải kiểm soát scheme, host, port, redirect và DNS rebinding theo threat model. Proxy không tự đảm bảo chống SSRF. Cần allowlist origin, không tự chuyển bearer token sang host khác khi redirect.

Đặc biệt kiểm thử `localhost`/mạng nội bộ có thực sự bypass proxy theo cấu hình thư viện hay không.

## 13. Retry: lỗi nào nên và không nên thử lại?

| Tình huống | Mặc định | Lý do |
|---|---|---|
| PKIX/certificate expired/hostname mismatch | **Không retry** | Cấu hình/bảo mật thường không tự sửa sau vài giây |
| Proxy 407 | **Không retry mù** | Phải sửa credentials/challenge scheme |
| Proxy deny CONNECT 403 | **Không** | Policy chặn đích |
| HTTP 400/422 | **Không** | Request/contract lỗi |
| HTTP 401/403 | Thường không; token refresh có giới hạn riêng | Không biến lỗi auth thành retry storm |
| HTTP 429 | Có thể | Tôn trọng Retry-After/quota/deadline |
| HTTP 502/503/504 với GET safe | Có thể | Backoff/jitter/max attempts |
| Connect reset/timeout với GET safe | Có thể | Có thể là lỗi transient |
| Local timeout sau POST Payment | Không tự retry | Remote outcome có thể UNKNOWN |
| JSON schema mismatch | Thường không | Payload/contract cần sửa |
| Cancellation do caller | Không | Caller không cần kết quả |
| Local pool acquire timeout | Không retry dồn dập | Có thể làm nghẽn pool hơn |

**HTTP 502 hoặc 504 không chứng minh server chưa nhận/commit POST.** Gateway có thể đã chuyển request vào origin rồi mất response. Nếu muốn retry tác vụ có side effect, dùng idempotency key cố định cho cùng một ý định giao dịch theo contract và cơ chế đối soát.

Backoff phải có cap, jitter và max attempts. Nếu có `Retry-After`, không gửi trước thời gian server yêu cầu; nếu deadline không đủ, dừng retry.

## 14. Error model có cấu trúc

Một cách thiết kế error taxonomy ở adapter:

```java
public enum FailureKind {
    DNS,
    TCP_CONNECT,
    PROXY_AUTH_REQUIRED,
    PROXY_TUNNEL,
    TLS_TRUST,
    TLS_IDENTITY,
    TLS_NEGOTIATION,
    CONNECT_TIMEOUT,
    RESPONSE_TIMEOUT,
    HTTP_AUTH,
    HTTP_RATE_LIMIT,
    HTTP_GATEWAY_OR_SERVER,
    HTTP_CONTRACT,
    RESPONSE_BODY_IO,
    DECODE,
    CANCELLED,
    UNKNOWN
}

public record OutboundFailure(
        String downstream,
        String operation,
        FailureKind kind,
        Integer originHttpStatus,
        Integer proxyConnectStatus,
        String safeMessage,
        String traceId) {}
```

Không phải cứ có `502` là có căn cứ điền `proxyConnectStatus=502`; chỉ điền nếu instrumentation thật sự nhận status trong CONNECT. Với HTTP response sau TLS, giữ status dưới tên phản ánh đúng source đã biết hoặc dùng `observedHttpStatus` khi source hop chưa chắc chắn.

Một error object hữu ích nên phân biệt:

- **Phase:** DNS / CONNECT / PROXY_TUNNEL / TLS_HANDSHAKE / HTTP / BODY / DECODE.
- **Source hop:** CLIENT / EXPLICIT_PROXY / API_GATEWAY / ORIGIN / UNKNOWN.
- **Có HTTP response không?** Có status/headers/body theo contract?
- **Có thể retry không?** Theo operation, idempotency và deadline chứ không chỉ theo Kind.
- **Remote outcome có chắc không?** Đặc biệt với POST có tác dụng phụ.

Không xuất raw exception message cho người dùng cuối nếu chứa internal hostname, URI nhạy cảm hoặc certificate detail không cần thiết.

## 15. Observability: log đúng phase và giữ nguồn gốc

Những chiều metrics/traces cần có:

| Field (minh họa) | Ví dụ | Mục đích |
|---|---|---|
| `downstream.service` | inventory | Đối tác logical |
| `operation` | get-stock | Use case |
| `http.request.method` | GET | Safe/idempotent |
| `url.template` | /v1/stock?sku={sku} | Không lộ SKU |
| `proxy.name` | corporate-egress | Route logic |
| `failure.phase` | tls_handshake | Chẩn đoán đúng pha |
| `failure.kind` | TLS_TRUST | Phân loại |
| `exception.type` | SSLHandshakeException | Class quan sát |
| `observed.http.status` | 503 nếu có | Status thật |
| `proxy.connect.status` | 407 nếu thật sự ghi nhận | Tách proxy và origin |
| `duration.ms` | 800 | Timeout/latency |
| `retry.attempt` | 1,2,3 | Retry amplification |
| `tls.peer.issuer` | ApprovedCorpCA | Trust root khi được phép ghi |

Tên field là schema gợi ý, không phải mọi metrics Java/Spring/OTel tự sinh. Không ghi raw Authorization, Proxy-Authorization, cookies, secret key, customer identifier hoặc body thanh toán. Kiểm soát cardinality bằng tên service/operation/URI template.

### Một bản ghi chẩn đoán tốt

```text
Operation: inventory.getStock
Route: Java → HTTP proxy → origin HTTPS
Failure phase: TLS handshake after CONNECT
Exception: SSLHandshakeException
Origin HTTP status: unavailable
CONNECT response: 200 (được xác minh từ transport logs)
Hypothesis: Java truststore thiếu approved enterprise CA
Next step: đối chiếu certificate chain/SAN/truststore
Do NOT: trust-all hoặc retry liên tục
```

**Phân biệt sự kiện quan sát với giả thuyết.** Nếu chưa ghi nhận CONNECT 200, không ghi như sự thật.

## 16. Các tình huống thực tế

### A. Java gặp PKIX nhưng curl trả 200

```text
Java: SSLHandshakeException: PKIX path building failed
curl: HTTP/1.1 200 OK
```

Khả năng: JVM và curl dùng trust roots khác nhau; curl đi qua route khác; hoặc có cấu hình bỏ xác minh TLS (không nên). So sánh cùng origin hostname, proxy route, issuer/SAN, thời gian và CA store thực tế. Không kết luận thư viện Java lỗi chỉ vì curl chạy được.

### B. Proxy trả 407 khi gọi HTTPS

```text
CONNECT inventory.example.com:443
→ 407 Proxy Authentication Required
→ TLS origin chưa bắt đầu
```

Sửa proxy authentication đúng mechanism và secret; đừng refresh origin OAuth token hoặc nhập certificate mới để xử lý 407.

### C. CONNECT 200 rồi SSLHandshakeException

```text
CONNECT → 200 Connection Established
TLS → SSLHandshakeException
```

Proxy tunnel đã được mở, lỗi nằm ở TLS handshake sau đó (hoặc TLS inspection peer). Kiểm tra truststore, certificate SAN, hostname, SNI, mTLS và TLS protocol.

### D. TLS thành công, HTTP 503 kèm Retry-After

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
```

Đây là HTTP response; với GET safe có thể retry theo policy sau thời gian server chỉ định khi còn deadline. Không sửa CA/truststore.

### E. Payment POST mất response sau khi đã gửi

```text
POST /payments → client đã gửi
Proxy/gateway không trả response, client timeout
Local outcome: UNKNOWN
```

Không giả định Payment chưa tạo giao dịch. Lưu idempotency key và đối soát bằng payment ID/operation ID, tránh gửi lại như một giao dịch mới.

### F. Gateway trả 504 so với client timeout

```text
Case 1: HTTP/1.1 504 Gateway Timeout
        → Có HTTP response thật

Case 2: Java HttpTimeoutException
        → Local request timeout, không có status origin
```

Không tự gán `http.status_code=504` trong Case 2.

## 17. Ma trận integration test và fault injection

| Test | Setup | Điều xác minh |
|---|---|---|
| Self-signed server cert | Mock HTTPS với test CA không tin | TLS trust failure |
| Cert hết hạn | Test cert expired | TLS validation failure |
| Wrong hostname SAN | Host không khớp cert | TLS identity failure |
| Không chung TLS protocol | Client/server versions khác nhau | TLS negotiation failure |
| Thiếu client cert với mTLS | HTTPS server yêu cầu certificate | TLS/mTLS failure |
| mTLS hợp lệ | Client keystore + server truststore đúng | HTTP exchange thành công |
| Proxy trả 407 CONNECT | Mock proxy auth | Proxy failure, không tự cho origin status |
| Proxy chặn CONNECT | 403/deny | Proxy policy failure |
| Proxy không tới được origin | CONNECT 502 | Proxy/gateway failure |
| Proxy TCP connect refused | Port proxy không có listener | TCP failure tới proxy |
| Proxy DNS không hợp lệ | Hostname proxy sai | DNS failure phía client |
| Origin không resolve phía proxy | Proxy không tới origin | Gateway/proxy error hoặc tunnel exception |
| HTTPS proxy cert sai | TLS tới proxy fail | TLS failure ở proxy hop |
| TLS inspection CA không được tin | Proxy phát certificate thay | Trust failure |
| Bypass localhost | Chạy server local và proxy | Không gửi localhost qua proxy |
| Origin HTTP 401 | Server trả 401 | Origin auth error |
| Origin HTTP 429/503 | Có Retry-After | HTTP status + deadline policy |
| Gateway HTTP 504 | Trả response hoàn chỉnh | HTTP 504, không local timeout |
| Server trì hoãn headers | Accept TCP rồi sleep/latch | Response timeout, không connect timeout |
| TLS peer trì hoãn handshake | Nhận TCP, không hoàn tất TLS | TLS handshake timeout/failure theo transport |
| JSON response 200 sai schema | DTO không map được | Decode/contract error |
| Reset khi đang đọc body | Trả headers + nửa body | Body I/O failure |
| Rotate certificate | Thay cert khi mở connection mới | Validate CA/hostname đúng |
| HTTP/2 ALPN khác nhau | Server chỉ hỗ trợ version cụ thể | Kiểm chứng negotiation/fallback |
| Payment POST commit rồi mất response | Mock ghi giao dịch rồi reset | Remote unknown + idempotency |

### 17.1. Test không được tắt TLS verification

Tạo test CA và test certificate có SAN đúng/sai theo kịch bản. Đưa test CA vào truststore test cho trường hợp thành công; không trust-all cho toàn bộ test vì như vậy bạn **không còn kiểm chứng TLS identity/trust**.

Dùng mock proxy có thể ghi CONNECT count/status; đảm bảo không lưu Proxy-Authorization hoặc bearer token trong test snapshots.

### 17.2. Test timeout đúng giai đoạn

Handler HTTP nhận TCP rồi ngủ trước headers **không** test connect timeout; nó test response timeout. Muốn test connect timeout cần fault injection tại TCP connect. Muốn test TLS handshake timeout cần server nhận TCP nhưng không hoàn thành TLS. Muốn test proxy CONNECT timeout cần proxy không hoàn tất negotiation. Muốn test pool acquisition timeout phải giữ hết connection slots.

### 17.3. Test leak và cleanup

Khi HTTPS stream trả headers nhưng bị reset giữa body, adapter phải đóng/release response, không giữ HTTP pool leased vĩnh viễn. Với WebClient xử lý DataBuffer thủ công, kiểm tra release đúng contract. Với JDK BodyHandlers.ofInputStream, caller phải đóng InputStream.

## 18. Quy trình xử lý sự cố dành cho on-call

1. **Ghi nhận operation/trace:** downstream name, HTTP method, URI template, proxy route (không secret).
2. **Có response không?** Status, headers và body status thật; phân biệt CONNECT với response origin.
3. **Đọc cause chain:** SSL, proxy, DNS, TCP, timeout hay decode.
4. **Xác định hop:** client→proxy, proxy→origin, TLS với proxy, TLS với origin hay gateway.
5. **So cấu hình:** DNS/port, ProxySelector/bypass, truststore, client keystore, TLS policy, token.
6. **Xem thay đổi gần đây:** certificate rotation, secret rotation, proxy/firewall change, deploy.
7. **Xác định retry eligibility:** GET/HEAD safe khác POST Payment có side effect.
8. **Khắc phục đúng tầng:** sửa certificate/proxy credentials/route/contract, không tắt TLS verification.
9. **Test đúng phiên bản:** JVM 21, Apache HC5, Reactor Netty hoặc request factory thực chạy.
10. **Giám sát sau sửa:** số TLS failures, proxy 407, HTTP 5xx, timeout, retry attempts và latency.

Không phải mọi sự cố đều cần tăng timeout; thường giải quyết đúng giai đoạn sẽ nhanh và an toàn hơn.

## 19. Tình huống tổng hợp: OrderService gọi Inventory, Pricing, Payment

Ba outbound adapters được cấu hình riêng:

```mermaid
flowchart TB
    O["OrderService"] --> I["Inventory Gateway"]
    O --> P["Pricing Gateway"]
    O --> M["Payment Gateway"]
    I --> IP["Corporate HTTP proxy + TLS trust policy"]
    P --> PD["Direct HTTPS + HTTP retry policy"]
    M --> PM["Private route + mTLS + idempotency"]
    IP --> IA["Inventory API"]
    PD --> PA["Pricing API"]
    PM --> MA["Payment API"]
```

Giả sử cùng lúc có:

- **Inventory:** TLS handshake thất bại vì CA của proxy kiểm tra TLS chưa được truststore phù hợp tin cậy.
- **Pricing:** HTTP 503 với Retry-After sau khi TLS thành công.
- **Payment:** POST đã gửi, client nhận local timeout và chưa biết kết quả remote.

Hướng xử lý:

1. Inventory: xác minh proxy route, issuer/SAN, CA được phép; không retry PKIX hoặc trust-all.
2. Pricing: GET safe có thể retry có giới hạn và tuân Retry-After, deadline.
3. Payment: không retry với idempotency key mới; trạng thái UNKNOWN và đối soát.
4. Log riêng TLS failures, HTTP statuses và remote-outcome uncertainty.
5. Không chia sẻ một policy toàn cục kiểu `catch(Exception) retry()` cho cả ba.
6. Test các route/truststore/mTLS riêng và bảo đảm bearer/proxy credentials không bị gửi sai hop.

**Một HTTP client tin cậy phải biết “nên sửa TLS, proxy hay ứng dụng” trước khi quyết định có retry hay không.**

## 20. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| Gọi mọi HTTPS failure là TLS | Sai root cause | Xem phase và response |
| Coi mọi HTTP 502 là corporate proxy | Sai nguồn gốc | Xem hop/trace/gateway |
| Coi 407 như 401 | Gửi nhầm credentials | Tách proxy và origin auth |
| Coi CONNECT 200 là API success | Đọc nhầm status | Chờ TLS + origin HTTP response |
| PKIX failure thì trust-all | Mất security boundary | Sửa CA chain/truststore |
| Tắt hostname verification | Rủi ro MITM | Cấp cert SAN/hostname đúng |
| Nhập proxy password vào Authorization | Lộ secret cho origin | Dùng proxy-specific auth |
| Chỉ kiểm tra exception.message | Bỏ qua cause chain/wrapper | Typed classification và phase |
| Gán HTTP 504 cho local timeout | Sai metrics | Status absent khi không có response |
| Tăng connect timeout để chữa PKIX | Không giải quyết trust | Kiểm tra certificate |
| Retry 407 vô hạn | Auth storm | Fail fast và sửa credentials |
| Retry POST response timeout vô điều kiện | Có thể thanh toán trùng | Idempotency/reconciliation |
| Tin curl và JVM cùng truststore | Chẩn đoán sai | So runtime/proxy/roots |
| Không test proxy bypass | Local route đi sai proxy | ProxySelector tests |
| Không kiểm tra TLS inspection | Hiểu sai peer certificate | Xác định trust boundary |
| Log raw tokens và error body | Lộ bí mật | Redact/security logging |
| Test server ngủ và gọi connect timeout | Test sai pha | Fault injection ở TCP |
| Không đóng response stream khi lỗi | Pool starvation | Release/close resources |

## 21. Câu hỏi tự kiểm tra

1. Một request HTTPS đi qua những pha nào trước khi giải mã JSON?
2. Với HTTPS qua HTTP proxy, CONNECT xảy ra trước hay sau TLS tới origin?
3. HTTP CONNECT 200 khác API HTTP 200 như thế nào?
4. Vì sao SSLHandshakeException thường không có HTTP origin status?
5. SSLHandshakeException có luôn nghĩa certificate expired không?
6. PKIX path building failed gợi ý kiểm tra những gì?
7. Truststore khác client keystore ở đâu?
8. Vì sao certificate CA hợp lệ vẫn có thể bị hostname mismatch?
9. TLS inspection proxy làm thay đổi peer identity như thế nào?
10. HTTPS proxy có thể tạo hai TLS handshakes ra sao?
11. HTTP 401 khác 407 ở đối tượng và credentials nào?
12. Vì sao Java client có thể không đưa ra HttpResponse(407) khi CONNECT bị từ chối?
13. Một HTTP 502 có khẳng định là corporate proxy lỗi không?
14. HTTP 504 khác HttpTimeoutException như thế nào?
15. Proxy DNS khác origin DNS khi dùng CONNECT như thế nào?
16. Vì sao connectTimeout không luôn giới hạn toàn TLS/HTTP exchange?
17. Vì sao không được gửi origin bearer token vào Proxy-Authorization?
18. mTLS failure có thể xảy ra ở hop nào khi có HTTPS proxy?
19. Vì sao WebClientRequestException thường khác WebClientResponseException?
20. Spring ResourceAccessException có thể chứa SSLHandshakeException trong cause chain không?
21. Nếu status 200 nhưng JSON sai schema thì phân loại gì?
22. Khi nào retry HTTP 503/429 là hợp lý?
23. Vì sao không retry TLS trust failure một cách tự động?
24. Nếu Payment POST bị timeout sau gửi, client có chắc remote không thu tiền không?
25. Test nào chứng minh CONNECT 407 xảy ra trước khi origin nhận request?
26. Vì sao handler ngủ sau TCP accept không test connect timeout?
27. Cần quan sát metadata nào để phân biệt phase và source hop?
28. Vì sao không gắn http.status_code=504 khi chỉ có local timeout?
29. Proxy bypass/redirect sai có thể gây rủi ro gì?
30. Ba gateway Inventory, Pricing và Payment cần những policy khác nhau nào?

## 22. Tài liệu tham khảo

- **RFC 9110:** [HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), mô tả CONNECT, 401, 407, 502, 503, 504 và Retry-After.
- **RFC 9112:** [HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112), định dạng HTTP/1.1 messages.
- **RFC 8446:** [TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446), TLS handshake, alert và session.
- **Java SE 21:** [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [ProxySelector](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/ProxySelector.html), [Authenticator](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/Authenticator.html).
- **Java SE 21 TLS:** [SSLHandshakeException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLHandshakeException.html), [SSLContext](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLContext.html).
- **Spring Framework 6.1:** [REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html), gồm RestClient/WebClient và status handling.
- **Apache HttpClient 5:** Tài liệu proxy, route planner, credentials và TLS theo version đang dùng.
- **Reactor Netty:** [HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html), cấu hình proxy, SSL, connection pool và timeout.

**Ghi nhớ:** **TLS errors** phát sinh khi thương lượng/bảo vệ kết nối TLS hoặc xác minh peer thất bại; **proxy errors** phát sinh khi chọn route, CONNECT, authentication/policy hoặc kết nối trung gian gặp vấn đề; **application/HTTP errors** liên quan response status/body/contract sau khi trao đổi HTTP. DNS, TCP, timeout và decode là những nhóm riêng. Chẩn đoán bằng **phase, response presence và source hop**, không tắt TLS verification, không trộn proxy/origin credentials, retry theo idempotency/deadline và kiểm thử cả proxy tunnel, certificate trust, mTLS, response và lỗi mạng bất thường.
