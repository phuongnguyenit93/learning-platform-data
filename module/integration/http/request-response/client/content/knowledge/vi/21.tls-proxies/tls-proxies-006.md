# Proxy HTTP, HTTPS tunneling và ProxySelector

Một ứng dụng Java gọi `https://api.partner.example/v1/orders` từ mạng doanh nghiệp. Chính sách egress quy định mọi lưu lượng ra Internet phải đi qua `proxy.corp.example:3128`; riêng `*.svc.cluster.local` phải đi trực tiếp trong cụm. Request GET trong môi trường phát triển chạy tốt, nhưng khi triển khai thực tế lại gặp `407 Proxy Authentication Required`, `SSLHandshakeException`, `502 Bad Gateway` hoặc timeout ở bước mở tunnel. Một số người thử “sửa nhanh” bằng cách tắt xác minh chứng chỉ, bỏ proxy hoặc tự gửi `Proxy-Authorization` tới mọi host — cả ba cách đều có thể tạo lỗ hổng.

Bài này làm rõ **HTTP forward proxy**, **HTTPS qua HTTP CONNECT tunnel**, **proxy sử dụng TLS tới chính proxy**, và cách Java chọn tuyến đi bằng **`java.net.ProxySelector`**. Từ đó, người học có thể cấu hình JDK `HttpClient`, Spring `RestClient`/`WebClient`, OkHttp và Apache HttpClient 5 theo đúng ranh giới kết nối, xác thực, trust store, timeout, retry và quản lý tài nguyên.

Bài thuộc chương **TLS và proxy** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**: thiết kế HTTP client tin cậy từ URI, header, method, response, xác thực đến timeout, retry, connection pooling, quan sát và kiểm thử các tình huống mạng bất thường. Các ví dụ ưu tiên **Java 17** và dùng host/credential giả. Với tùy chọn proxy, authentication, TLS-to-proxy và request factory, **API và hành vi phải được kiểm tra theo phiên bản transport thực tế**; không suy ra mọi thư viện đều tự hỗ trợ cùng một loại proxy.

## 1. Bốn thành phần thường bị gọi chung là “proxy”

| Thành phần | Vai trò | Điểm cần phân biệt |
| --- | --- | --- |
| **Forward HTTP proxy** | Client chủ động gửi request qua một trung gian do client/công ty cấu hình | Client biết proxy và có thể xác thực proxy |
| **Reverse proxy / API gateway** | Đứng trước API server, nhận request như endpoint của origin | Client thường không biết bên trong có reverse proxy |
| **HTTP CONNECT tunnel** | Yêu cầu forward proxy mở kết nối TCP đến `host:port`, chuyển bytes hai chiều | Thường dùng để đưa **HTTPS** xuyên qua HTTP proxy |
| **HTTPS proxy** | Kết nối **client → proxy** được bảo vệ bởi TLS trước khi gửi lệnh proxy | Khác với HTTPS origin đi qua một HTTP proxy dạng CONNECT |

Khi nói “gọi HTTPS qua proxy”, có thể là **HTTPS tới origin qua HTTP proxy**, chứ **không có nghĩa** đường client → proxy đã được mã hóa. Ngược lại, “HTTPS proxy” thường chỉ proxy endpoint mà client thiết lập TLS tới proxy; nó có thể tiếp tục tạo một CONNECT tunnel để vào HTTPS origin.

### 1.1. Sơ đồ ba đường đi

```mermaid
flowchart LR
    subgraph A["A. HTTP qua forward proxy"]
        C1["HTTP client"] -->|"TCP, HTTP absolute-form"| P1["HTTP proxy"]
        P1 -->|"HTTP tới origin"| O1["HTTP origin :80"]
    end
    subgraph B["B. HTTPS qua HTTP CONNECT"]
        C2["HTTPS client"] -->|"TCP + CONNECT"| P2["HTTP proxy"]
        P2 -->|"TCP tunnel"| O2["HTTPS origin :443"]
        C2 -. "TLS end-to-end trong tunnel" .-> O2
    end
    subgraph C["C. HTTPS proxy rồi CONNECT"]
        C3["HTTPS client"] -->|"TLS tới proxy + CONNECT"| P3["HTTPS proxy"]
        P3 -->|"TCP tunnel"| O3["HTTPS origin :443"]
        C3 -. "TLS riêng tới origin" .-> O3
    end
```

Hình C chỉ áp dụng khi **client transport thật sự hỗ trợ TLS tới proxy**; `Proxy.Type.HTTP` trong Java **không tự diễn tả** một HTTPS-proxy URL và không chứng minh có TLS giữa client và proxy.

### 1.2. Nhìn theo từng chặng bảo mật

| Đường đi | Chặng client → proxy | Chặng proxy → origin | Proxy có thấy nội dung request? |
| --- | --- | --- | --- |
| HTTP qua HTTP proxy | HTTP không TLS | HTTP không TLS | Có thể thấy method, URI, headers, body |
| HTTPS origin qua HTTP CONNECT | CONNECT plaintext, sau đó bytes TLS | Bytes TLS tới origin | Thấy CONNECT host:port và metadata; **không** thấy HTTPS payload nếu TLS end-to-end không bị chặn |
| HTTPS origin qua HTTPS proxy + CONNECT | TLS đến proxy; trong tunnel lại có TLS đến origin | Bytes TLS tới origin | Thấy thông tin tunnel trong phiên TLS proxy; không giải mã được TLS origin thông thường |
| HTTPS bị proxy inspection/MITM | Thường CONNECT và các phiên TLS bị proxy chấm dứt/tạo lại | TLS riêng từ proxy tới origin | **Có thể thấy** HTTPS nội dung sau khi giải mã |

Đừng dựa vào việc port là `443` để kết luận end-to-end TLS còn nguyên. Khi doanh nghiệp cài CA interception, client có thể tin chứng chỉ do proxy cấp thay mặt origin; điều đó tạo ra **ranh giới tin cậy khác**, cần chính sách và kiểm toán riêng.

## 2. HTTP qua forward proxy: absolute-form request-target

Khi HTTP client gọi `http://api.partner.example/v1/orders?limit=10` qua một HTTP proxy, request gửi tới proxy thường dùng **absolute-form** thay vì đường dẫn tương đối:

```http
GET http://api.partner.example/v1/orders?limit=10 HTTP/1.1
Host: api.partner.example
Accept: application/json
```

Proxy dùng authority trong URI để xác định nơi chuyển tiếp; khi gửi trực tiếp tới origin, request thường có dạng:

```http
GET /v1/orders?limit=10 HTTP/1.1
Host: api.partner.example
Accept: application/json
```

**Absolute-form không phải URL redirect.** Đó là cách HTTP/1.1 biểu diễn request-target trên chặng client → HTTP proxy. Không tự set absolute-form trong `HttpRequest.Builder`; để HTTP transport thực hiện khi đã được cấu hình proxy.

### 2.1. Vì sao không gửi thông tin nhạy cảm qua HTTP?

Với HTTP không TLS, proxy và những thiết bị trên đường truyền có thể thấy/đổi dữ liệu. Nếu request mang Bearer token, API key, cookie phiên hoặc PII, **ưu tiên HTTPS tới origin** và bảo vệ cả đường đến proxy theo chính sách. Không dùng `http://` cho API sản xuất có thông tin nhạy cảm chỉ vì muốn “kiểm thử proxy dễ hơn”.

### 2.2. Header nào thuộc origin, header nào thuộc proxy?

| Header | Gửi cho ai | Ý nghĩa |
| --- | --- | --- |
| `Authorization: Bearer ...` | **Origin/resource server** | Truy cập API theo OAuth/Bearer |
| `Proxy-Authorization: ...` | **Proxy** | Xác thực với trung gian |
| `WWW-Authenticate` | Origin gửi khi cần xác thực origin | Đi kèm response `401` |
| `Proxy-Authenticate` | Proxy gửi khi cần xác thực proxy | Đi kèm response `407` |
| `Host` / `:authority` | Định danh origin của HTTP request | Không nhầm với hostname của proxy |

Không tái sử dụng `Authorization` làm header xác thực proxy hoặc nhét `Proxy-Authorization` vào một default-header interceptor gửi tới mọi origin. Cấu hình proxy credentials tại **proxy authenticator của transport** để tránh lộ sang upstream hoặc redirect.

## 3. HTTPS qua HTTP proxy: CONNECT và TLS handshake

Với URL `https://api.partner.example/v1/orders`, client thông thường không gửi HTTP GET plaintext tới proxy. Nó xin mở tunnel:

```http
CONNECT api.partner.example:443 HTTP/1.1
Host: api.partner.example:443
Proxy-Authorization: <proxy-credential-if-needed>
```

Proxy trả:

```http
HTTP/1.1 200 Connection Established
```

Sau đó client thực hiện **TLS handshake với HTTPS origin qua tunnel** rồi mới gửi HTTP request ở bên trong phiên TLS:

```text
Client                      HTTP proxy                   HTTPS origin
  |----- TCP to proxy --------->|                              |
  |----- CONNECT host:443 ----->|                              |
  |<---- 200 Established -------|------ TCP to host:443 ------>|
  |============= TLS handshake to origin through tunnel =======>|
  |============= encrypted GET /v1/orders =====================>|
  |<============ encrypted HTTP response ======================|
```

### 3.1. CONNECT có nghĩa là proxy đã chấp nhận đích, không phải HTTPS đã thành công

`HTTP/1.1 200 Connection Established` từ proxy chỉ xác nhận **đã thiết lập tunnel theo hợp đồng proxy**. Sau đó vẫn có thể thất bại ở:

1. Kết nối TCP proxy → origin.
2. TLS handshake, SNI, ALPN hoặc chính sách TLS.
3. Chứng chỉ origin không được trust / hostname mismatch.
4. mTLS origin yêu cầu client certificate nhưng client không có.
5. Response timeout hoặc body streaming sau khi TLS đã hoàn tất.

Vì vậy “CONNECT 200” **không đồng nghĩa** ứng dụng nhận HTTP `200` từ API origin. Hai mã `200` thuộc hai tầng giao thức khác nhau.

### 3.2. Proxy nhìn được gì?

Trong mô hình CONNECT với TLS end-to-end, proxy thông thường nhìn thấy authority của `CONNECT`, IP của proxy/origin, lưu lượng theo thời gian và kích thước; một số thông tin TLS handshake có thể quan sát được tùy giao thức/công nghệ bảo vệ. **Nó không tự giải mã JSON, Bearer token hoặc path bên trong HTTPS request** khi không chấm dứt TLS origin.

Nếu proxy thực hiện TLS interception bằng CA được client tin cậy, nó có thể xem/sửa nội dung HTTPS; điều đó phải là quyết định bảo mật có kiểm soát, không phải side effect của việc thêm certificate lạ vào JVM truststore.

### 3.3. HTTP/2 có dùng được qua CONNECT không?

Sau khi tunnel hình thành, TLS client ↔ origin có thể thương lượng **ALPN h2** và dùng HTTP/2 bên trong, nếu JDK/client, origin và proxy cho phép vận hành kiểu đó. Proxy HTTP/1.1 không cần hiểu nội dung HTTP/2 đã mã hóa trong tunnel. Nhưng proxy có thể từ chối CONNECT, ngắt idle tunnel, chặn một vài port hoặc timeout các luồng dài; hành vi phải được kiểm thử.

Không mặc định rằng mọi proxy hỗ trợ **HTTP/2 CONNECT** trên chặng client → proxy. Đó là một cơ chế khác với HTTP/1.1 `CONNECT` kinh điển.

## 4. HTTPS proxy không giống HTTPS tunneling

Một số môi trường cung cấp proxy endpoint dạng `https://proxy.corp.example:8443`: client phải thiết lập **TLS tới chính proxy**, xác minh chứng chỉ proxy, sau đó gửi HTTP requests hoặc `CONNECT` bên trong phiên TLS đó. Đối với HTTPS origin qua CONNECT, lúc này có thể tồn tại **hai phiên TLS độc lập**:

- **TLS client → proxy:** bảo vệ kết nối tới proxy và xác thực proxy server.
- **TLS client → origin bên trong tunnel:** bảo vệ nội dung resource API và xác thực origin.

Không lấy `new Proxy(Proxy.Type.HTTP, address)` trong JDK rồi suy ra client đã hỗ trợ “HTTPS proxy”. `ProxySelector` của Java biểu diễn **route/endpoint** bằng `Proxy.Type.HTTP`, `SOCKS` hoặc `DIRECT`; nó không mang một thuộc tính chung quy định transport phải bọc TLS đến proxy. Khả năng HTTPS-to-proxy phải được xác nhận riêng ở version của OkHttp/Apache/Reactor/JDK đang triển khai.

### 4.1. Nếu corporate proxy chặn SSL để inspection

Khi ứng dụng nhận một chứng chỉ có issuer là corporate inspection CA thay vì CA của origin, **không tự gọi `trustAll` hoặc tắt hostname verification**. Việc bổ sung corporate CA vào trust configuration là một thay đổi **mô hình tin cậy**: proxy có thể đóng vai origin và thấy request contents. Chỉ triển khai theo chính sách tổ chức, kiểm tra giới hạn CA, audit và rủi ro với dữ liệu nhạy cảm/mTLS.

Certificate pinning (khi hệ thống dùng) có thể không tương thích với TLS interception; không gỡ pinning một cách tùy tiện chỉ vì proxy gây lỗi.

## 5. Java ProxySelector: trách nhiệm và vòng đời

`java.net.ProxySelector` là abstraction chọn danh sách proxy candidates cho một URI. Hai method cốt lõi:

```java
import java.io.IOException;
import java.net.Proxy;
import java.net.ProxySelector;
import java.net.SocketAddress;
import java.net.URI;
import java.util.List;

public abstract class ProxySelectorSketch extends ProxySelector {
    @Override
    public List<Proxy> select(URI uri) {
        // Trả về các proxy options hoặc Proxy.NO_PROXY.
        throw new UnsupportedOperationException("illustration");
    }

    @Override
    public void connectFailed(
            URI uri, SocketAddress address, IOException error) {
        // Chỉ báo một thất bại kết nối proxy theo contract.
    }
}
```

Đây là class phác thảo, **không** phải selector dùng production. Các nguyên tắc cần hiểu:

- `select(uri)` được gọi khi HTTP stack muốn quyết định route; trả danh sách `java.net.Proxy` (không phải danh sách hostname String).
- `Proxy.NO_PROXY` thể hiện **đi trực tiếp**, không phải “proxy nào đó không cần auth”.
- `Proxy.Type.HTTP` thường dùng cho forward HTTP proxy và CONNECT tunnel cho HTTPS origin.
- `Proxy.Type.SOCKS` là SOCKS proxy, có ngữ nghĩa và hỗ trợ tùy HTTP client; không tự thay được HTTP proxy.
- `connectFailed(uri, address, error)` **không** phải callback cho mọi `401`/`407`/`503` hoặc mọi lỗi TLS. Việc transport có gọi method này hay không còn phụ thuộc implementation.
- Việc trả **nhiều proxy candidates** không bảo đảm mọi HTTP client sẽ thử hết theo cùng thứ tự; phải kiểm chứng failover behavior và security policy.

### 5.1. Selector không làm nhiệm vụ authorization hoặc SSRF filtering

`ProxySelector` quyết định **đi qua tuyến nào**, không xác minh user có quyền gọi một destination hay không. Nếu URI nhận từ input không tin cậy, cần allowlist scheme/host/port, bảo vệ DNS rebinding và internal IP access ở tầng adapter/egress policy. Đặc biệt:

- `Proxy.NO_PROXY` với host nội bộ phải là chính sách rõ, không phải fallback mặc định khi gặp lỗi proxy.
- Bypass suffix phải có **ranh giới hostname**: `host.endsWith(".corp.example")` an toàn hơn `host.endsWith("corp.example")` để tránh khớp `evilcorp.example`.
- So sánh host case-insensitive và xử lý IDN, IPv6, trailing dot, host rỗng theo policy trước khi cho phép truy cập.
- Proxy có thể tự thực hiện DNS resolution; vì vậy DNS nội bộ nhìn từ client và từ proxy có thể cho kết quả khác nhau. Không dựa vào một kiểm tra DNS cục bộ duy nhất như bảo đảm tuyệt đối chống SSRF.

## 6. JDK HttpClient: cấu hình HTTP proxy cố định

Với Java 17, `java.net.http.HttpClient.Builder.proxy(ProxySelector)` cho phép chỉ định lựa chọn proxy cho client. Một ví dụ cơ bản:

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

ProxySelector selector = ProxySelector.of(
    InetSocketAddress.createUnresolved(
        "proxy.corp.example", 3128));

HttpClient http = HttpClient.newBuilder()
    .proxy(selector)
    .connectTimeout(Duration.ofSeconds(3))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.partner.example/v1/orders"))
    .timeout(Duration.ofSeconds(7))
    .header("Accept", "application/json")
    .GET()
    .build();

HttpResponse<String> response = http.send(
    request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() != 200) {
    throw new IllegalStateException(
        "Partner HTTP " + response.statusCode());
}
```

Đoạn này nằm trong method có `throws IOException, InterruptedException` hoặc xử lý exception thích hợp. `ProxySelector.of(...)` tạo selector cho proxy cố định, phù hợp với tình huống phải qua cùng một proxy và **không cần bypass**. Đối với URI `https://...`, HTTP transport thường thực hiện `CONNECT` nếu đó là HTTP proxy. Không tự sinh `CONNECT` bằng `HttpRequest.newBuilder`.

**Không nên:** tạo `HttpClient.newBuilder().proxy(...)` trong mỗi vòng request, thay proxy mặc định toàn JVM trong callback, hoặc gán `System.setProperty("https.proxyHost",...)` sau khi nhiều clients đã khởi chạy. Tạo HTTP client theo cấu hình/partner một lần và tái sử dụng, để connection pool/transport có vòng đời ổn định.

### 6.1. Timeout khi có proxy

`connectTimeout` giới hạn phần kết nối theo semantics của HTTP client; không nên suy ra nó **luôn** giới hạn mọi giai đoạn `CONNECT`, TLS handshake, pool acquisition, đọc headers và body. `HttpRequest.timeout` đặt một giới hạn mức request, còn hệ thống vẫn cần overall business deadline nếu có retry/fan-out.

Nếu proxy accept TCP rất nhanh nhưng không trả lời `CONNECT`, chỉ nhìn `connectTimeout=3s` là không đủ căn cứ kết luận request sẽ luôn thoát trong 3 giây. Phải test stalled CONNECT bằng proxy stub và đặt request deadline hữu hạn.

## 7. Custom ProxySelector: HTTPS/HTTP qua proxy, host nội bộ đi thẳng

Giả sử chính sách: mọi HTTP và HTTPS calls tới Internet qua `proxy.corp.example:3128`, còn `localhost`, `127.0.0.1` và các subdomain thuộc `svc.cluster.local` đi trực tiếp.

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Proxy;
import java.net.ProxySelector;
import java.net.SocketAddress;
import java.net.URI;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public final class PartnerProxySelector extends ProxySelector {
    private final SocketAddress proxyAddress =
        InetSocketAddress.createUnresolved(
            "proxy.corp.example", 3128);

    @Override
    public List<Proxy> select(URI uri) {
        Objects.requireNonNull(uri, "uri");
        String scheme = uri.getScheme();
        String host = uri.getHost();
        if (scheme == null || host == null) {
            throw new IllegalArgumentException(
                "Absolute URI with host required");
        }

        if (!scheme.equalsIgnoreCase("http")
                && !scheme.equalsIgnoreCase("https")) {
            throw new IllegalArgumentException(
                "Only http and https are supported");
        }

        String normalized = host.toLowerCase(Locale.ROOT);
        boolean direct = normalized.equals("localhost")
            || normalized.equals("127.0.0.1")
            || normalized.endsWith(".svc.cluster.local");

        if (direct) {
            return List.of(Proxy.NO_PROXY);
        }
        return List.of(
            new Proxy(Proxy.Type.HTTP, proxyAddress));
    }

    @Override
    public void connectFailed(
            URI uri, SocketAddress address, IOException error) {
        // Chỉ ghi metric với host/route template đã được phép.
        // KHÔNG tự động đổi sang DIRECT khi proxy thất bại.
    }
}
```

Sử dụng:

```java
HttpClient client = HttpClient.newBuilder()
    .proxy(new PartnerProxySelector())
    .followRedirects(HttpClient.Redirect.NEVER)
    .connectTimeout(Duration.ofSeconds(3))
    .build();
```

Các imports của đoạn dùng `client` gồm `java.net.http.HttpClient` và `java.time.Duration`; đây là mã được đặt trong configuration/bean. Số port, host và suffix chỉ là ví dụ. Nếu tổ chức **cấm DIRECT tới Internet**, selector không được trả `Proxy.NO_PROXY` như một phương án dự phòng khi proxy lỗi.

### 7.1. Vì sao không dùng `contains("internal")` hoặc suffix tùy tiện?

Ví dụ:

| Host | `host.endsWith(".svc.cluster.local")` | Có bypass? |
| --- | --- | --- |
| `orders.svc.cluster.local` | True | Có |
| `svc.cluster.local` | False | Không, trừ khi thêm chính xác host này |
| `evilorders.svc.cluster.local.attacker.example` | False | Không |
| `orders.svc.cluster.local.` | False | Không nếu chưa chuẩn hóa trailing dot |
| `127.0.0.1` | Không nằm trong suffix; match exact | Có |
| `127.0.0.2` | Không match exact | Không, dù cũng là loopback IPv4 |
| `[::1]` | Hành vi normalize IPv6 cần kiểm tra | Không được mặc định allow |

Trong production, policy bypass thường bao gồm IPv4/IPv6 ranges, short hostnames, FQDN và cloud private endpoints. `ProxySelector` dựa trên hostname string **không tự implement CIDR filtering an toàn**; kết hợp allowlist egress, DNS policy và kiểm thử cụ thể. Không dựa vào proxy bypass để kiểm soát hoàn toàn truy cập metadata endpoints hoặc hệ thống nội bộ.

### 7.2. Có nên trả proxy rồi DIRECT làm fallback?

```java
// PHẢN MẪU nếu policy bắt buộc toàn bộ egress qua proxy:
return List.of(
    new Proxy(Proxy.Type.HTTP, proxyAddress),
    Proxy.NO_PROXY);
```

Nếu client thử candidate thứ hai khi proxy đầu tiên không kết nối được, request có thể **đi thẳng ra Internet**, bỏ qua firewall/audit/DLP và chuyển credential ra một đường khác. Failover chính xác còn phụ thuộc transport, nhưng chỉ riêng việc đưa `DIRECT` vào candidates đã làm policy yếu đi. Với egress proxy bắt buộc, chọn **fail closed** hoặc failover qua proxy dự phòng được quản lý.

## 8. ProxySelector của JVM: system properties và biến môi trường

Một số ứng dụng không gắn selector rõ ràng mà dùng default:

```java
ProxySelector systemSelector = ProxySelector.getDefault();
HttpClient client = HttpClient.newBuilder()
    .proxy(systemSelector)
    .build();
```

Đây chỉ là ví dụ minh họa; selector mặc định có thể được thay qua `ProxySelector.setDefault(...)`, thông số JVM hoặc chính sách hệ điều hành. **Không** giả định nó đọc đúng các biến môi trường `HTTP_PROXY`, `HTTPS_PROXY` và `NO_PROXY` như cURL hoặc Python. Hành vi khác nhau theo JVM, nền tảng, thư viện và cách ứng dụng khởi tạo.

### 8.1. Các JVM properties thường gặp

```text
-Dhttp.proxyHost=proxy.corp.example
-Dhttp.proxyPort=3128
-Dhttps.proxyHost=proxy.corp.example
-Dhttps.proxyPort=3128
-Dhttp.nonProxyHosts=localhost|127.*|*.svc.cluster.local
```

Ở JDK networking truyền thống, `http.nonProxyHosts` cũng thường được dùng cho HTTPS; không giả định `https.nonProxyHosts` là property được mọi Java stack hỗ trợ. Dấu `|` trong property cần được **quote/escape đúng trong shell**; ví dụ trên liệt kê từng property, không phải lệnh shell copy-paste hoàn chỉnh.

Nếu dùng `-Djava.net.useSystemProxies=true`, JVM có thể tham khảo proxy settings của hệ điều hành tùy nền tảng/implementation; những tùy chọn này thường cần được xác lập trước khi networking stack khởi tạo. **PAC/WPAD không tự được bảo đảm hỗ trợ** chỉ vì ứng dụng dùng `ProxySelector`; thư viện hoặc môi trường có thể cần một PAC-aware selector riêng.

### 8.2. Vì sao nên dùng config tường minh?

- Có thể **cố định route** theo một đối tác, không phụ thuộc biến môi trường không kiểm soát.
- Dễ test proxy/bypass và tránh cross-tenant route changes.
- Không cần gọi `System.setProperty` hoặc `ProxySelector.setDefault` trong mỗi HTTP request.
- Có thể phân biệt proxy bắt buộc với direct-only endpoints.
- Dễ audit các credentials, certificate và timeout của từng network boundary.

Khi đưa vào container/Kubernetes, kiểm tra đúng giá trị mà **JVM thực sự nhận**; environment `HTTPS_PROXY` do deployment đưa vào không bảo đảm JDK `HttpClient` tự dùng nếu không có code/property bridge phù hợp.

## 9. Proxy authentication: 407 không phải 401

Proxy yêu cầu credential có thể trả:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-egress"
```

Ngược lại, resource origin từ chối Bearer token có thể trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

Không coi `407` là access token của đối tác hết hạn. Refresh OAuth token khi proxy trả `407` không giải quyết việc thiếu **proxy credentials** và còn có thể tạo refresh storm không liên quan.

### 9.1. JDK HttpClient Authenticator giới hạn ở proxy

```java
import java.net.Authenticator;
import java.net.InetSocketAddress;
import java.net.PasswordAuthentication;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;

String proxyHost = "proxy.corp.example";
int proxyPort = 3128;
String proxyUser = proxySecretProvider.username();
char[] proxyPassword = proxySecretProvider.passwordCopy();

Authenticator proxyOnly = new Authenticator() {
    @Override
    protected PasswordAuthentication getPasswordAuthentication() {
        if (getRequestorType() != RequestorType.PROXY) {
            return null;
        }
        if (!proxyHost.equalsIgnoreCase(getRequestingHost())
                || getRequestingPort() != proxyPort) {
            return null;
        }
        return new PasswordAuthentication(
            proxyUser, proxyPassword);
    }
};

HttpClient client = HttpClient.newBuilder()
    .proxy(ProxySelector.of(
        InetSocketAddress.createUnresolved(
            proxyHost, proxyPort)))
    .authenticator(proxyOnly)
    .connectTimeout(Duration.ofSeconds(3))
    .build();
```

`proxySecretProvider` là abstraction lấy secret từ một nguồn bảo mật do ứng dụng định nghĩa; không phải API có sẵn của JDK. Sử dụng code này trong configuration/bean và **không log** `proxyUser`/password/`Proxy-Authorization`. Đời sống `char[]` chứa secret cần được quản lý theo secret manager/lifecycle của ứng dụng, không đặt thành global constant.

**Giới hạn quan trọng:**

1. `Authenticator` được gọi khi transport thực hiện cơ chế xác thực tương ứng; không phải guarantee mọi proxy challenge/scheme đều được xử lý tự động.
2. Một số JDK mặc định **hạn chế Basic authentication khi thiết lập HTTPS tunnel** qua `CONNECT` bằng chính sách `jdk.http.auth.tunneling.disabledSchemes` hoặc tương đương theo version. Nếu gặp `407` khi CONNECT, kiểm tra policy, proxy auth scheme được hỗ trợ và JDK trước; **không mặc định khuyên tắt bảo vệ** hoặc đẩy Basic credentials qua đường không được bảo vệ.
3. Basic credentials gửi tới **HTTP proxy không mã hóa** có thể lộ trên chặng client → proxy; cần đánh giá trust network/HTTPS proxy và yêu cầu an ninh của doanh nghiệp.
4. Proxy auth phải được scope theo đúng **proxy host và port**, không trả secret cho mọi challenge hoặc origin.
5. Có thể cần SPNEGO/Negotiate, mTLS hoặc scheme đặc thù của proxy; ví dụ Basic không đại diện mọi triển khai.

### 9.2. Không đặt Proxy-Authorization vào origin request một cách thủ công

```java
// PHẢN MẪU: trộn credential của proxy vào request dữ liệu.
HttpRequest request = HttpRequest.newBuilder(originUri)
    .header("Proxy-Authorization", "Basic <redacted>")
    .GET()
    .build();
```

Thậm chí JDK có thể hạn chế header này trong một số bối cảnh, và việc tự thêm khiến khó phân biệt request trực tiếp, proxy route, CONNECT hay redirect. Sử dụng proxy authentication facility của transport; nếu phải dùng custom behavior, xác minh **credential chỉ đi tới proxy** bằng integration test ở đúng protocol.

## 10. Spring RestClient và Apache HttpClient 5: proxy theo HTTP transport

Spring `RestClient` là facade blocking: việc gọi `RestClient.builder().baseUrl(...).build()` không tự bảo đảm client đang dùng đúng proxy hoặc TLS settings. Proxy route được quyết định bởi **`ClientHttpRequestFactory`/underlying HTTP client**. Với Apache HttpClient 5, có thể gắn một HTTP proxy và pool dùng chung như sau:

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.impl.routing.DefaultProxyRoutePlanner;
import org.apache.hc.core5.http.HttpHost;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerProxyRestConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient partnerApacheClient() {
        PoolingHttpClientConnectionManager pool =
            PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .build();

        HttpHost proxy = new HttpHost(
            "http", "proxy.corp.example", 3128);

        return HttpClients.custom()
            .setConnectionManager(pool)
            .setRoutePlanner(
                new DefaultProxyRoutePlanner(proxy))
            .build();
    }

    @Bean("partnerRestClient")
    RestClient partnerRestClient(
            RestClient.Builder builder,
            CloseableHttpClient partnerApacheClient) {
        return builder
            .baseUrl("https://api.partner.example")
            .requestFactory(
                new HttpComponentsClientHttpRequestFactory(
                    partnerApacheClient))
            .build();
    }
}
```

**Điều ví dụ chứng minh:** một `CloseableHttpClient` và connection manager thuộc vòng đời bean, được đóng khi ứng dụng shutdown. Apache route planner chọn proxy; với HTTPS destination, transport có thể tạo CONNECT tunnel. Spring `RestClient` gọi API như bình thường; **không cần** thêm `CONNECT` method vào ứng dụng.

**Điều ví dụ chưa đủ cho production:** config connect/response/connection-acquisition timeouts, proxy credentials, TLS/mTLS, bypass policy, retry strategy, pool eviction, Observation/metrics và overall deadline. `DefaultProxyRoutePlanner` là lựa chọn proxy cố định, **không tự áp dụng bypass hostname như phần 7**. Nếu cần bypass, chọn route planner dựa trên selector hoặc custom planner có policy và test; không gọi `Proxy.NO_PROXY` ở code service theo cảm tính.

### 10.1. Apache HC5 với SystemDefaultRoutePlanner

Trong một số cấu hình HC5, có thể cung cấp `ProxySelector` cho route planner:

```java
import org.apache.hc.client5.http.impl.routing.SystemDefaultRoutePlanner;
import org.apache.hc.client5.http.impl.classic.HttpClients;

CloseableHttpClient client = HttpClients.custom()
    .setRoutePlanner(
        new SystemDefaultRoutePlanner(
            new PartnerProxySelector()))
    .build();
```

`CloseableHttpClient` và `PartnerProxySelector` là các lớp đã có từ ví dụ trước; đoạn này minh họa ý tưởng **giao route selection cho selector**. Hãy xác minh loại route planner và API trong đúng version HC5 của dự án. Dù tên là `SystemDefaultRoutePlanner`, bạn có thể truyền một selector tường minh khi API hỗ trợ; không bắt buộc phải sửa global JVM proxy selector.

### 10.2. Đừng nhầm response của proxy với response của origin

Khi proxy không mở được tunnel, library có thể báo exception lúc thiết lập route chứ **không trả một `ResponseEntity` `502` của origin**. Khi HTTP forward proxy tự tạo response `502`, tầng ứng dụng có thể nhận HTTP status nhưng nguồn là proxy, không phải API business; phải dựa vào proxy logs/tracing/contract để phân biệt, không chỉ nhìn status.

**Không tự retry mọi `502`/`504` hoặc exception khi gửi POST:** nếu tunnel đã mở và request đã đến origin trước lúc kết nối bị mất, kết quả phía server có thể không xác định.

## 11. Dùng lại JDK HttpClient làm transport cho RestClient

Nếu ứng dụng đã có `java.net.http.HttpClient` với selector, trust configuration và timeout được kiểm định, Spring Framework 6.1+ cung cấp `JdkClientHttpRequestFactory` để nối vào `RestClient`:

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkTransport = HttpClient.newBuilder()
    .proxy(ProxySelector.of(
        InetSocketAddress.createUnresolved(
            "proxy.corp.example", 3128)))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

RestClient rest = RestClient.builder()
    .baseUrl("https://api.partner.example")
    .requestFactory(
        new JdkClientHttpRequestFactory(jdkTransport))
    .build();

String body = rest.get()
    .uri("/v1/orders/{id}", "order-42")
    .retrieve()
    .body(String.class);
```

`RestClient` vẫn là **blocking facade** trong ví dụ; `JdkClientHttpRequestFactory` sử dụng transport JDK và chính sách proxy đã cung cấp. Không suy ra HTTP call đã chuyển thành non-blocking chỉ vì underlying JDK client có API `sendAsync`.

Khi Spring Boot đã auto-configure builder, nên dùng bean `RestClient.Builder` do Boot quản lý để giữ Observation/interceptor/config thực tế, **không** trộn một factory cấu hình tay với bean khác rồi nghĩ mọi request đang dùng cùng proxy. Integration test cần xác minh request đi qua route dự kiến.

## 12. OkHttp: ProxySelector hoặc HTTP proxy cố định

OkHttp hỗ trợ HTTP proxy tường minh và `java.net.ProxySelector`; một client nên được khởi tạo **một lần** và dùng chung connection pool/dispatcher. Ví dụ proxy cố định:

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Proxy;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

Proxy proxy = new Proxy(
    Proxy.Type.HTTP,
    InetSocketAddress.createUnresolved(
        "proxy.corp.example", 3128));

OkHttpClient http = new OkHttpClient.Builder()
    .proxy(proxy)
    .connectTimeout(3, TimeUnit.SECONDS)
    .readTimeout(5, TimeUnit.SECONDS)
    .callTimeout(8, TimeUnit.SECONDS)
    .build();

Request request = new Request.Builder()
    .url("https://api.partner.example/v1/orders")
    .get()
    .build();

try (Response response = http.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IOException(
            "Unexpected HTTP " + response.code());
    }
    String json = response.body() == null
        ? "" : response.body().string();
    processJson(json);
}
```

`processJson` là method nghiệp vụ, đoạn code đặt trong method có xử lý/khai báo `IOException`. Khi destination là HTTPS, OkHttp dùng cơ chế tunneling tương ứng với HTTP proxy theo khả năng của transport.

Nếu muốn policy bypass theo URI:

```java
OkHttpClient http = new OkHttpClient.Builder()
    .proxySelector(new PartnerProxySelector())
    .build();
```

Đừng cấu hình **cả** `proxy(proxy)` và `proxySelector(selector)` rồi mặc định selector sẽ được hỏi mọi request; explicit proxy có thể có ưu tiên và bypass selector. Chọn **một** chủ sở hữu route policy và test đúng cấu hình thực.

### 12.1. Proxy authenticator của OkHttp

`OkHttpClient.Builder.proxyAuthenticator(...)` dùng xử lý challenge từ proxy, tách khỏi `authenticator(...)` của origin. Với Basic proxy auth, application có thể tạo credential khi proxy yêu cầu, nhưng phải:

- Chỉ áp dụng cho proxy đã được allowlist và được phép dùng Basic.
- Không đẩy raw username/password vào logs/trace.
- Có giới hạn retry khi proxy vẫn trả `407`; không tạo vòng authentication vô hạn.
- Nhớ rằng Basic gửi qua HTTP proxy không tự được TLS bảo vệ trên chặng client → proxy.
- Test `Proxy-Authorization` chỉ đến proxy, không lọt vào origin.

Trong các tình huống `407` cho CONNECT, một vài proxy yêu cầu preemptive auth hoặc flow challenge khác; behavior phụ thuộc HTTP library và policy. Không viết interceptor tự gắn `Proxy-Authorization` vào mọi request như một giải pháp chung.

### 12.2. Pool, CONNECT và timeout

`OkHttpClient` có connection pool; với HTTPS qua proxy, connection/tunnel được tạo và quản lý theo route, TLS settings và destination. `ConnectionPool(maxIdleConnections, keepAliveDuration, ...)` kiểm soát **idle connections**, không phải max concurrent active HTTP calls. Nếu proxy chậm/đứt, chỉ tăng số idle connections không giúp vượt `407` hoặc TLS trust error.

`callTimeout` giới hạn tổng thời gian call theo semantics của OkHttp, bao gồm nhiều bước kết nối/đọc và các retry/redirect nội bộ nếu xảy ra. Với SLA nghiệp vụ có nhiều calls, vẫn cần **overall deadline** của operation và kiểm soát retry bên ngoài.

## 13. Reactor Netty và Spring WebClient: cấu hình proxy cho connector

`WebClient` chỉ mô tả API reactive. Proxy cần được cấu hình trên HTTP connector/transport, chẳng hạn Reactor Netty `HttpClient`.

```java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import reactor.netty.transport.ProxyProvider;

ConnectionProvider pool = ConnectionProvider.builder(
        "partner-proxy-http")
    .maxConnections(80)
    .pendingAcquireMaxCount(160)
    .pendingAcquireTimeout(Duration.ofSeconds(2))
    .build();

HttpClient transport = HttpClient.create(pool)
    .proxy(proxy -> proxy
        .type(ProxyProvider.Proxy.HTTP)
        .host("proxy.corp.example")
        .port(3128)
        .nonProxyHosts(
            "localhost|127\\.0\\.0\\.1|.*\\.svc\\.cluster\\.local")
        .connectTimeoutMillis(3000))
    .responseTimeout(Duration.ofSeconds(5));

WebClient web = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .clientConnector(new ReactorClientHttpConnector(transport))
    .build();

Mono<String> result = web.get()
    .uri("/v1/orders/{id}", "order-42")
    .retrieve()
    .bodyToMono(String.class);
```

Đoạn minh họa đặt trong nơi cấu hình có `import reactor.core.publisher.Mono;`. Tên `nonProxyHosts` và cú pháp regex phải được kiểm tra theo **Reactor Netty version**; mẫu `|` trong Java String ở đây là các nhánh regex, không phải cú pháp `http.nonProxyHosts` của JVM. Đừng copy thẳng `*.svc.cluster.local` từ Java system property vào đây mà mặc định được hiểu tương tự.

### 13.1. Cấu hình một lần, dispose một lần

`ConnectionProvider` trong ví dụ là tài nguyên dài hạn, nên đăng ký bean có destroy lifecycle hoặc có một owner duy nhất. Không tạo `ConnectionProvider.builder(...).build()` trong mỗi request hoặc trong `retryWhen` callback; điều đó tạo nhiều pool, làm mất connection reuse và khó shutdown.

Khi đóng ứng dụng, đợi hoặc hủy những resource calls còn active theo policy, rồi dispose provider **do chính ứng dụng sở hữu**. Không dispose global Reactor Netty resources từ một HTTP adapter khi các WebClients khác vẫn dùng.

### 13.2. Proxy không thay thế backpressure

Một `WebClient` có proxy vẫn có thể phát hàng nghìn requests đồng thời. Kết nối tới proxy, số CONNECT tunnels, HTTP/2 streams tới origins, pending pool acquisitions và upstream quota đều có giới hạn. Dùng concurrency limit/bulkhead, timeout và retry budget; **không** giải quyết proxy overload bằng cách tạo thêm một `WebClient` hoặc connection provider cho từng request.

### 13.3. SOCKS proxy không giống HTTP CONNECT

Reactor Netty/OkHttp và một số transports hỗ trợ SOCKS proxies theo version/config. SOCKS có handshake/định tuyến khác, không dùng HTTP `CONNECT` và `407 Proxy Authentication Required` theo cách HTTP proxy. Kiểm chứng DNS resolution (remote/local), proxy authentication, TLS to origin và allowlist theo đúng SOCKS client. Không thay `ProxyProvider.Proxy.HTTP` thành SOCKS rồi giữ nguyên chẩn đoán `CONNECT 407`.

## 14. TLS, truststore, SNI và mTLS trong một đường proxy

Với HTTPS origin qua HTTP CONNECT, phân tách các lớp:

```mermaid
flowchart TD
    A["Client muốn https://api.partner.example"] --> B["TCP tới HTTP proxy"]
    B --> C["CONNECT api.partner.example:443"]
    C --> D{"Proxy đồng ý?"}
    D -->|407/403/502/timeout| E["Lỗi proxy/tunnel, chưa có HTTPS response"]
    D -->|200 Established| F["TLS handshake tới origin qua tunnel"]
    F --> G{"Certificate/hostname/<br/>mTLS/ALPN hợp lệ?"}
    G -->|Không| H["TLS failure, KHÔNG tắt verification"]
    G -->|Có| I["HTTPS request encrypted tới origin"]
    I --> J["HTTP status, headers, body của origin"]
```

### 14.1. Ba hostname có thể khác nhau

| Tên | Dùng khi nào | Cần kiểm tra |
| --- | --- | --- |
| **Proxy hostname** `proxy.corp.example` | TCP/TLS tới proxy, proxy auth scope | DNS/proxy IP, proxy cert nếu HTTPS proxy |
| **CONNECT target authority** `api.partner.example:443` | Proxy quyết định mở tunnel | Host/port egress policy, không nhận từ input tùy ý |
| **TLS origin hostname/SNI** `api.partner.example` | TLS handshake và verify origin certificate | SAN/hostname match, trust chain, mTLS nếu cần |

Với HTTP proxy không TLS trên chặng client → proxy, việc xác minh certificate của origin vẫn diễn ra **sau CONNECT**. Nếu lỗi `SSLHandshakeException`, cần xác định TLS handshake thất bại ở **proxy TLS** hay **origin TLS**, bởi cách sửa truststore khác nhau.

### 14.2. Truststore không phải nơi tắt lỗi

Các lỗi cần phân biệt:

- `PKIX path building failed`: trust chain không được xây theo truststore hiện hành; có thể thiếu CA origin hoặc corporate interception CA, hoặc server gửi chain sai.
- `No subject alternative DNS name matching ...`: certificate hostname không khớp origin; không bỏ hostname verification.
- `certificate_expired`: certificate hết hạn hoặc clock lệch; không retry HTTP mù quáng.
- `handshake_failure`: có thể do TLS protocol/ciphers, SNI, mTLS, proxy inspection hoặc lỗi cấu hình khác.
- `unknown_ca`/`bad_certificate` phía server: có thể liên quan client certificate trong mTLS; cần kiểm tra key material, certificate chain và quyền.

**Không dùng `TrustManager` chấp nhận mọi certificate** hoặc `HostnameVerifier` trả `true` chỉ vì request qua proxy. Những cách đó khiến attacker/proxy không được phép có thể giả mạo API, lấy Bearer token hoặc sửa payload.

### 14.3. mTLS qua CONNECT

Khi partner yêu cầu mTLS, client phải cung cấp client certificate/khóa riêng **trong TLS handshake tới origin**. Proxy HTTP CONNECT thông thường chỉ chuyển bytes và không cần biết private key của client. Nếu corporate proxy **TLS interception**, mTLS end-to-end có thể không tương thích: proxy chấm dứt TLS và không thể tự thay client certificate của origin khi không có ủy quyền thích hợp.

Giải pháp là thiết kế trust/egress policy được phê duyệt (ví dụ bypass TLS inspection cho mTLS partner), không chuyển private key sang proxy hoặc vô hiệu xác thực mà không có đánh giá an toàn.

### 14.4. Redirect có thể phá boundary bảo mật

Nếu API trả `302 Location: https://other.example/...`, HTTP client có thể chuyển sang một origin khác nếu redirects được bật. Không gửi Bearer token, cookies, proxy credentials hoặc client cert context tới origin không được phép. Kiểm thử:

- Host/scheme/port khi redirect, đặc biệt HTTPS → HTTP (downgrade).
- Authorization propagation khi đổi origin.
- Bypass/ProxySelector có chọn lại tuyến cho URI mới không.
- Redirect của POST có làm đổi method/body không, và có an toàn replay không.

Với tích hợp server-to-server nhạy cảm, để `HttpClient.Redirect.NEVER` rồi xử lý redirect theo allowlist là điểm xuất phát an toàn.

## 15. Timeout theo giai đoạn, retry và deadline khi qua proxy

Một request proxied có thêm một chặng mạng và có thể thêm một handshake:

```text
Queue/Executor
  -> acquire connection/pool slot
  -> DNS + TCP connect tới proxy
  -> [TLS tới proxy nếu dùng HTTPS proxy]
  -> CONNECT authority (với HTTPS origin)
  -> TCP proxy tới origin
  -> TLS tới origin
  -> gửi request, chờ response headers
  -> đọc/giải mã response body
  -> đóng response / trả connection đúng pool
```

Không phải HTTP library nào cũng expose timer độc lập cho từng bước. Tuy nhiên, cấu hình và quan sát nên phân biệt:

| Timeout | Đối tượng | Vấn đề cần nhớ |
| --- | --- | --- |
| Executor/queue wait | Công việc chờ worker | Không tự chấm dứt I/O khi worker đã chạy |
| Pool acquire | Chờ connection/stream slot | Proxy pool và per-route limits có thể gây nghẽn |
| TCP connect | Client → proxy | Không nhất thiết bao trùm chờ CONNECT response |
| Proxy handshake/CONNECT | Proxy trả `200`/`407`/`502` | Cần request/handshake timeout hữu hạn |
| TLS handshake | TLS tới proxy và/hoặc origin | Không tắt verify để “giảm timeout” |
| Response/read | Chờ headers/body | Proxy có thể idle-close, stream bị ngắt |
| Total request/call | Một network call gồm các giai đoạn được library định nghĩa | Có thể khác overall business deadline |
| Overall deadline | Toàn logical operation, retry/backoff/fan-out | Ngừng gửi attempt mới khi hết hạn |

### 15.1. Không retry mọi lỗi CONNECT

Một đường CONNECT thất bại trước khi gửi HTTPS application bytes có thể an toàn để thử lại **nếu error classification xác nhận như vậy**; nhưng nhiều exception không chứng minh client đã hay chưa gửi request qua tunnel. Sau khi TLS thành công và request được gửi, socket reset có thể để lại **unknown remote outcome**.

| Trường hợp | Có thể retry? | Điều kiện |
| --- | --- | --- |
| Proxy TCP connect tạm thời không thành công | Có thể | Retry budget, proxy dự phòng, deadline, không fallback DIRECT trái policy |
| Proxy trả `407` | Không retry tràn lan | Sửa/chọn proxy authentication theo challenge |
| Proxy trả `403` do egress policy | Không | Xin policy/allowlist hợp lệ |
| Proxy trả `502`/`504` trong lúc mở tunnel | Có thể có điều kiện | Xác định đã đến bước nào, method/replayability |
| Origin TLS cert/hostname sai | Không | Sửa trust/certificate/SNI, không tắt TLS |
| GET qua tunnel bị reset | Có thể | Request safe/replayable, giới hạn attempts và deadline |
| POST thanh toán bị reset sau gửi body | Không mặc định | Idempotency key hoặc đối soát kết quả |
| HTTP `429`/`503` có `Retry-After` | Có thể | Tôn trọng server hint; phân biệt nguồn response |
| Caller hủy request | Không | Ngừng attempts mới, cleanup transport |

Nếu có retry ở proxy/service mesh, ở Apache/OkHttp transport và tại Spring/Resilience4j, số attempts có thể **nhân nhau**. Chọn một retry owner cấp ứng dụng, kiểm kê transport recovery và đo requests thực. Không chuyển từ proxy lỗi sang `Proxy.NO_PROXY` chỉ để tăng tỷ lệ success cục bộ.

### 15.2. 407/502 không được biến thành 401/503 “cho tiện”

`407` yêu cầu xác thực proxy, `401` yêu cầu xác thực origin. Tương tự, `502` do proxy tạo ra phản ánh một hop hạ tầng, không thể khẳng định origin đã trả HTTP `502`. Nếu HTTP client ném `IOException` trước khi có origin response, lưu outcome `failed_transport`/`failed_proxy_tunnel`; **không bịa HTTP status của origin**. Với Spring, ghi nhận cả cause chain và route metadata đã redact.

## 16. Quan sát một đường proxy không làm lộ bí mật

Các phép đo hữu ích:

| Chỉ số | Hỏi điều gì? |
| --- | --- |
| `http_client_requests_total{partner,route,outcome}` | Có bao nhiêu logical resource calls? |
| `proxy_connect_attempts_total{proxy,outcome}` | Có bao nhiêu attempts tạo tunnel? |
| `proxy_connect_duration_seconds` | Chờ tunnel/CONNECT mất bao lâu? |
| `proxy_auth_challenge_total` | Proxy thường xuyên trả 407 hay không? |
| `proxy_route_selected_total{route_policy}` | Qua proxy, bypass hay proxy dự phòng? |
| `tls_handshake_failures_total{peer,category}` | Lỗi origin hay proxy TLS? |
| `http_pool_leased/pending/idle` | Pool/connection có bị nghẽn? |
| `http_attempts_total` | Có retry ẩn hoặc failover nhân lưu lượng? |
| `request_deadline_exceeded_total` | Logical request vượt SLA? |
| `connection_reuse_ratio` (nếu đo được) | Có tái sử dụng connection/tunnel phù hợp? |

Đây là **tên metrics minh họa**, không phải các metric mặc định được bảo đảm bởi mọi client. Nếu transport không expose riêng `CONNECT duration`, cần thêm network tracing/proxy logs hoặc instrumentation có kiểm soát thay vì điền số suy đoán.

### 16.1. Log một lần gọi HTTPS qua CONNECT

```text
partner=orders
method=GET
route=/v1/orders/{id}
target_scheme=https
proxy_policy=mandatory
proxy_name=corp-egress
route_selected=http_proxy
connect_tunnel=attempted
connect_tunnel_result=established
tls_peer=origin
origin_http_status=503
request_outcome=http_error
retry_attempt=1
trace_id=<trace-id>
```

Mỗi field chỉ được ghi khi có dữ kiện thực. Nếu `CONNECT` bị trả 407, **không** ghi `origin_http_status=407`. Không log `Proxy-Authorization`, `Authorization`, client secret, Bearer token, cookies, raw query string hoặc HTTP body để debug handshake. Dùng route template và proxy alias nội bộ thay cho URL chứa data nhạy cảm.

### 16.2. Các tín hiệu cần theo dõi khi sự cố xảy ra

- `407` tăng đồng loạt sau credential rotation của proxy: kiểm tra proxy auth scope, secret deployment và client library policy.
- `CONNECT 200` nhưng TLS failure tăng: kiểm tra origin SNI, trust, certificate chain, mTLS hoặc TLS interception.
- Chỉ một hostname báo tunnel `403`/`502`: kiểm tra proxy egress ACL, DNS nhìn từ proxy và port policy.
- `HTTP 503` sau khi TLS hoàn tất: phân biệt origin/gateway, có thể liên quan tải thực.
- Pool pending tăng kèm tunnel creation latency: xem giới hạn connection/route, idle reuse, HTTP/2 và proxy capacity.
- Tỷ lệ direct bypass tăng không dự kiến: có nguy cơ policy hoặc selector bị thay đổi/đọc sai NO_PROXY.

Trong production, **tương quan client trace với proxy access logs** thường đáng tin cậy hơn suy đoán từ exception message mà không biết request đã ở giai đoạn nào.

## 17. Kiểm thử HTTP forward proxy bằng JUnit 5 và MockWebServer

Với HTTP origin (không TLS), có thể dùng một `MockWebServer` đóng vai trò **proxy stub**: nó nhận request từ Java client và trả response trực tiếp, không thật sự forward đến origin. Test này cho phép kiểm tra `ProxySelector` và **absolute-form request-target** mà không truy cập Internet.

### 17.1. Test request HTTP thực sự tới proxy

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class JdkHttpForwardProxyTest {
    @Test
    void sendsAbsoluteFormRequestToHttpProxy() throws Exception {
        MockWebServer proxy = new MockWebServer();
        proxy.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("from-proxy-stub"));
        proxy.start();

        try {
            HttpClient client = HttpClient.newBuilder()
                .proxy(ProxySelector.of(
                    new InetSocketAddress(
                        "127.0.0.1", proxy.getPort())))
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(2))
                .build();

            HttpRequest request = HttpRequest.newBuilder(
                    URI.create(
                        "http://origin.example.test/v1/items?limit=2"))
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            assertEquals("from-proxy-stub", response.body());

            RecordedRequest recorded = proxy.takeRequest(
                3, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertTrue(recorded.getRequestLine().startsWith(
                "GET http://origin.example.test/v1/items?limit=2 "));
            assertEquals(1, proxy.getRequestCount());
        } finally {
            proxy.shutdown();
        }
    }
}
```

**Test chứng minh:** HTTP request đi tới proxy stub, và request-line dùng absolute-form cho URI đích. Vì proxy stub tự trả `200`, **test không chứng minh** proxy đã mở kết nối tới origin, không kiểm tra HTTPS TLS và không đại diện logic DLP/firewall thực.

Tên `origin.example.test` là giả và **không cần phân giải DNS trên máy test** nếu HTTP client đã gửi HTTP request đến HTTP proxy đúng route. Nếu test gặp lỗi DNS của origin trước khi proxy nhận request, cần xem lại client/proxy selector hoặc transport behavior thay vì sửa file hosts thật của máy.

### 17.2. Test bypass chính xác và proxy cho external host

Một `ProxySelector` khác có thể được test hoàn toàn bằng JUnit mà không mở socket. Ví dụ selector ở phần 7:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.Proxy;
import java.net.URI;
import org.junit.jupiter.api.Test;

class PartnerProxySelectorTest {
    private final PartnerProxySelector selector =
        new PartnerProxySelector();

    @Test
    void bypassesOnlyExplicitInternalHosts() {
        assertEquals(
            Proxy.NO_PROXY,
            selector.select(
                URI.create("https://orders.svc.cluster.local/api"))
                .get(0));
        assertEquals(
            Proxy.NO_PROXY,
            selector.select(
                URI.create("http://localhost:8080/health"))
                .get(0));

        assertEquals(
            Proxy.Type.HTTP,
            selector.select(
                URI.create("https://api.partner.example/orders"))
                .get(0).type());
        assertEquals(
            Proxy.Type.HTTP,
            selector.select(
                URI.create(
                    "https://svc.cluster.local.attacker.example/"))
                .get(0).type());
    }

    @Test
    void neverAddsDirectAsFallbackForExternalHost() {
        var routes = selector.select(
            URI.create("https://api.partner.example/"));
        assertEquals(1, routes.size());
        assertNotEquals(Proxy.NO_PROXY, routes.get(0));
    }
}
```

Đây là test **lựa chọn tuyến**, không xác minh network transport có thực thi tunnel thành công. Bổ sung network test với cả một proxy stub và một direct server giả để đo request count khi bypass nếu dự án có logic bypass phức tạp.

### 17.3. Integration test cho direct và proxy trong cùng client

Ví dụ dưới đây dùng một selector độc lập chỉ để test policy: `127.0.0.1` đi DIRECT; URI external giả đi qua proxy.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Proxy;
import java.net.ProxySelector;
import java.net.SocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.List;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class ProxyBypassIntegrationTest {
    @Test
    void routesLocalDirectAndExternalThroughProxy() throws Exception {
        MockWebServer directServer = new MockWebServer();
        MockWebServer proxyServer = new MockWebServer();
        directServer.enqueue(new MockResponse()
            .setResponseCode(200).setBody("DIRECT"));
        proxyServer.enqueue(new MockResponse()
            .setResponseCode(200).setBody("PROXY"));
        directServer.start();
        proxyServer.start();

        try {
            SocketAddress proxyAddress = new InetSocketAddress(
                "127.0.0.1", proxyServer.getPort());
            ProxySelector selector = new ProxySelector() {
                @Override
                public List<Proxy> select(URI uri) {
                    if ("127.0.0.1".equals(uri.getHost())) {
                        return List.of(Proxy.NO_PROXY);
                    }
                    return List.of(
                        new Proxy(Proxy.Type.HTTP, proxyAddress));
                }

                @Override
                public void connectFailed(
                        URI uri, SocketAddress addr,
                        IOException error) {
                    // Test không có fallback DIRECT.
                }
            };

            HttpClient http = HttpClient.newBuilder()
                .proxy(selector)
                .version(HttpClient.Version.HTTP_1_1)
                .build();

            var direct = http.send(
                HttpRequest.newBuilder(
                        URI.create("http://127.0.0.1:"
                            + directServer.getPort() + "/inside"))
                    .GET().build(),
                HttpResponse.BodyHandlers.ofString());
            var proxied = http.send(
                HttpRequest.newBuilder(
                        URI.create(
                            "http://origin.example.test/outside"))
                    .GET().build(),
                HttpResponse.BodyHandlers.ofString());

            assertEquals("DIRECT", direct.body());
            assertEquals("PROXY", proxied.body());
            assertEquals(1, directServer.getRequestCount());
            assertEquals(1, proxyServer.getRequestCount());
        } finally {
            directServer.shutdown();
            proxyServer.shutdown();
        }
    }
}
```

Test chứng minh **cùng một JDK HttpClient** có thể chọn DIRECT hoặc proxy theo URI và không cần tạo client mới trong từng call. Nó không chứng minh proxy failover, SOCKS behavior hoặc HTTPS trust.

## 18. Test HTTPS CONNECT: phân biệt envelope và TLS end-to-end

Để test HTTPS qua HTTP proxy thực sự, có hai mức:

1. **Handshake envelope test:** proxy stub nhận `CONNECT host:443` và trả `407`/`403` hoặc giữ im lặng. Kiểm tra JDK đã gửi đúng CONNECT target và xử lý lỗi có deadline. Không cần HTTPS origin thật.
2. **Full tunnel + TLS test:** proxy test chấp nhận CONNECT, nối bytes hai chiều tới HTTPS test origin; origin trả certificate có test CA, hoặc certificate sai để kiểm tra validation. Đây mới kiểm chứng đầy đủ CONNECT → TLS → encrypted HTTP.

### 18.1. Test ghi nhận CONNECT khi proxy từ chối

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class HttpsConnectProbeTest {
    @Test
    void httpsRequestStartsWithConnectToOriginAuthority()
            throws Exception {
        MockWebServer proxy = new MockWebServer();
        proxy.enqueue(new MockResponse()
            .setResponseCode(407)
            .addHeader("Proxy-Authenticate",
                "Basic realm=\"test-proxy\"")
            .setBody("auth required"));
        proxy.start();

        try {
            HttpClient client = HttpClient.newBuilder()
                .proxy(ProxySelector.of(
                    new InetSocketAddress(
                        "127.0.0.1", proxy.getPort())))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
            HttpRequest request = HttpRequest.newBuilder(
                    URI.create(
                        "https://secure.partner.example/v1/orders"))
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

            try {
                // Khi CONNECT bị từ chối, một số JDK/transport
                // ném IOException thay vì trả HttpResponse 407.
                client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            } catch (IOException expectedForRejectedTunnel) {
                // Kiểm tra tín hiệu trên proxy thay vì ép một kiểu lỗi.
            }

            RecordedRequest probe = proxy.takeRequest(
                3, TimeUnit.SECONDS);
            assertNotNull(probe);
            assertTrue(probe.getRequestLine().startsWith(
                "CONNECT secure.partner.example:443 "));
        } finally {
            proxy.shutdown();
        }
    }
}
```

**Không khẳng định mọi JDK đều trả cùng exception class/status khi CONNECT thất bại.** Mục tiêu test là xác nhận **proxy nhận CONNECT** tới đúng authority và client không tự gửi plaintext GET tới HTTPS origin. Để test timeout chính xác, dựng proxy có kiểm soát trì hoãn response và dùng một deadline đủ rộng cho CI, không chỉ dựa vào sleep mong manh.

### 18.2. Test full tunnel HTTPS bằng môi trường có kiểm soát

Một bài integration/fault-injection test đúng cần:

- **HTTPS test origin** có server certificate ký bởi test CA (không dùng certificate production trong test).
- **HTTP proxy stub** hỗ trợ CONNECT và byte tunneling hai chiều, không terminate TLS origin.
- JDK/OkHttp/Apache test client chỉ trust **test CA được cấp cho thử nghiệm**, không dùng trust-all.
- GET qua tunnel nhận JSON body từ origin; origin thấy đúng `Host`/path/Bearer header.
- Proxy logs thấy `CONNECT host:port` nhưng **không** thấy path, Bearer token hoặc JSON của HTTPS request end-to-end.
- Với certificate **sai hostname hoặc không được trust**, client từ chối handshake; không có success response.
- Khi proxy đột ngột close tunnel sau khi origin nhận request, client phân loại transport failure và không tự retry POST có side effect.

Với HTTPS proxy thật, cần bổ sung một TLS handshake **client → proxy** và verify proxy certificate riêng, sau đó kiểm tra tunnel TLS tới origin. Không tự suy ra Test `CONNECT 407` ở phần 18.1 đã xác minh HTTPS-proxy support.

### 18.3. Ma trận test lỗi proxy/TLS thực tế

| Test case | Expected outcome |
| --- | --- |
| HTTP URL + HTTP proxy | Request-line absolute-form, proxy nhận một request |
| HTTPS URL + HTTP proxy | CONNECT target đúng host:port trước TLS |
| Proxy `407` | Xác thực proxy hoặc lỗi proxy; không refresh OAuth resource token |
| Proxy `403` | Egress policy reject; không bypass DIRECT |
| Proxy `502` trước tunnel | Proxy/tunnel failure được phân loại riêng |
| Proxy accept TCP nhưng không trả CONNECT | Request deadline hữu hạn, không treo vô hạn |
| Proxy TCP connection refused | Connect failure; proxy retry budget theo policy |
| Proxy dự phòng khả dụng | Chỉ failover giữa những proxy được phép, không tự thêm DIRECT |
| HTTPS origin cert hostname mismatch | TLS failure, không được bypass verification |
| HTTPS origin cert untrusted | TLS failure, test truststore-scoped |
| HTTPS origin mTLS requirement | Client certificate đúng mới được chấp nhận |
| TLS interception CA không được trust | Client từ chối giả mạo origin |
| Origin trả `401` sau CONNECT thành công | Resource auth error, không phải proxy `407` |
| Origin trả `429`/`503` | Giữ status/Retry-After, retry an toàn có budget |
| Proxy ngắt idle tunnel | Client recover tùy policy, đo stale connections |
| POST gửi đủ body rồi tunnel reset | Outcome unknown; idempotency/đối soát |
| Bypass host nội bộ | DIRECT chỉ cho hostname/IP đã allowlist |
| Redirect đổi host | Không gửi token/proxy credentials sang origin lạ |
| User-supplied URI | SSRF allowlist trước route selection |
| NO_PROXY/`http.nonProxyHosts` khác transport | Test đúng actual Java library, không giả định giống cURL |
| HTTP/2 qua CONNECT | ALPN/stream behavior được đo, không suy từ số sockets |
| Hàng nghìn GET đồng thời qua proxy | Pool acquire/queue, RPS/quota và latency có giới hạn |

## 19. Playbook xử lý sự cố ở môi trường doanh nghiệp

Giả sử một request `https://api.partner.example/v1/orders` chạy trực tiếp trong máy phát triển nhưng thất bại từ cluster sản xuất. Thực hiện theo thứ tự:

### Bước 1. Kiểm tra ứng dụng thật sự dùng proxy nào

Xác định HTTP client implementation và request factory: JDK `HttpClient`, Apache HC5, OkHttp, WebClient/Reactor Netty hay một SDK nội bộ. Kiểm tra selector/policy **đã được inject vào instance thực tế**, thay vì chỉ nhìn code xây một bean không ai sử dụng.

Phân biệt:

- Explicit `ProxySelector.of(...)` và custom selector.
- JVM `-Dhttps.proxyHost`, `-Dhttp.nonProxyHosts` và `ProxySelector.getDefault()`.
- Container environment `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` — có thực được Java transport sử dụng không?
- Gateway/sidecar/service mesh tự định tuyến outbound.

### Bước 2. Xác định lỗi xảy ra **trước hay sau CONNECT**

Nếu không có TCP connection đến proxy, xem DNS/proxy hostname, firewall và connect timeout. Nếu proxy trả `407` hoặc `403`, đó là auth/policy. Nếu đã có `CONNECT 200` nhưng SSL handshake thất bại, tập trung vào **TLS origin hoặc TLS interception**. Nếu TLS thành công và origin trả `503`, xem downstream/route/retry.

Đừng đọc một `SSLHandshakeException` chung rồi lập tức thêm mọi certificate vào global truststore; phải xác định **peer nào** không được trust và vì sao.

### Bước 3. Kiểm tra host, port và DNS ở đúng nơi

Với CONNECT, proxy có thể tự resolve hostname origin. DNS trên pod và DNS trên proxy có thể khác. Proxy cũng có thể chặn các ports như `8443` dù `443` được phép. Kiểm tra egress ACL và **CONNECT target host:port**, không chỉ thử ping origin từ một máy khác.

### Bước 4. Kiểm tra credential đúng tầng

- `407` → proxy auth scheme, proxy credential scope, policy của JDK/tunneling.
- `401` từ API sau TLS → origin authentication, Bearer token.
- `403` từ API → origin authorization/scope.
- `403` từ proxy trong CONNECT → proxy egress ACL.

Vì `403`/`502` đôi khi được sinh ở nhiều hop, cần xem headers/logs/trace và route phase; status code một mình không chứng minh ai đã phát response.

### Bước 5. Thử lỗi có kiểm soát trước khi đổi cấu hình sản xuất

Test HTTP forward-proxy absolute-form, `CONNECT 407`, stalled tunnel, invalid origin certificate, redirect cross-origin và proxy outage qua stub. Giữ **TLS verification** và network boundary đúng. Nếu cần thay truststore hoặc mTLS policy, thay trong phạm vi adapter được phép và thực hiện theo change management.

### Bước 6. Quan sát lại sau sửa

So sánh:

- Số requests routed qua proxy/direct và số CONNECT attempts.
- Tỷ lệ 407/502, TLS failures, timeout theo giai đoạn.
- p95/p99 connect/tunnel/overall request latency.
- Pool pending/in-flight connections, executor queue và retry amplification.
- Kết quả shutdown/reuse khi proxy drop idle connections.

**Tránh “sửa” bằng cách bật fallback DIRECT hoặc tắt verify certificate.** Các thay đổi đó có thể làm request thành công nhưng vi phạm chính sách egress và bảo mật.

## 20. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Coi HTTP forward proxy là reverse proxy | Debug sai điểm cấu hình | Xác định ai chọn tuyến và ai là origin |
| Coi HTTPS qua CONNECT là HTTPS proxy | Tin rằng chặng tới proxy có TLS dù không có | Phân biệt TLS-to-proxy với TLS-to-origin |
| Tự gửi `GET https://...` plaintext đến proxy thay CONNECT | Hỏng giao thức và lộ dữ liệu | Để HTTP transport tạo tunnel |
| Coi `CONNECT 200` là origin HTTP `200` | Bỏ qua TLS/HTTP lỗi phía sau | Quan sát từng giai đoạn |
| Tự thêm `Proxy-Authorization` vào mọi request | Có thể lộ credential, sai scope | Dùng proxy authenticator đúng layer |
| Thấy `407` thì refresh OAuth token | Gọi token endpoint vô ích | Xác thực proxy, không phải resource |
| Thấy `401` thì đổi proxy password | Không sửa được origin auth | Phân biệt `WWW-Authenticate` và `Proxy-Authenticate` |
| Tin `HTTP_PROXY/NO_PROXY` luôn được JDK dùng | Route sai khi deploy | Kiểm tra effective selector/system properties |
| Thay `System.setProperty` trong request handler | Racy global config, ảnh hưởng tenant khác | Client/selector config cố định |
| Dùng `contains("internal")` để bypass | Khớp host độc hại | Exact/suffix boundary + allowlist |
| Thêm `Proxy.NO_PROXY` sau proxy như fallback | Bỏ qua egress controls | Fail closed hoặc proxy dự phòng |
| Tắt TLS certificate/hostname verification | MITM, lộ token và dữ liệu | Sửa trust/chain/SNI đúng nguồn |
| Import mọi corporate CA không đánh giá | Mở rộng trust boundary | Review interception policy, scoped trust |
| Dùng `connectTimeout` như overall deadline | CONNECT/TLS/body có thể chờ lâu | Layered timeout + total deadline |
| Retry mọi lỗi `CONNECT` hoặc reset | Có thể replay POST đã commit | Safe/idempotent policy và đối soát |
| Tạo HTTP client/proxy pool trong mỗi vòng lặp | Socket/thread churn, mất reuse | Shared client/pool theo partner |
| Đóng shared connection pool sau một call | Phá các calls đồng thời | Response/stream per-call cleanup |
| Dùng `ConnectionPool.maxIdle` như max in-flight | Saturation khó dự đoán | Đo active/pending/HTTP2 streams |
| Log raw proxy credentials, Bearer, query/body | Lộ bí mật, PII | Redact, route template và trace ID |
| Chỉ mock service method mà không kiểm tra request qua proxy | Không phát hiện selector/wire-format sai | MockWebServer proxy + full tunnel TLS test |

## 21. Bài tập tình huống

**Tình huống 1.** Client Java gọi `http://api.example.test/a?b=1` qua HTTP proxy. Trong request-line, proxy thấy dạng nào?

**Đáp án:** Với HTTP/1.1 forward proxy thường là `GET http://api.example.test/a?b=1 HTTP/1.1` (absolute-form). Khi gọi trực tiếp tới origin, request-target thường là `/a?b=1` (origin-form).

**Tình huống 2.** Client gọi `https://orders.example.test` qua HTTP proxy. Proxy trả `200 Connection Established`. Có nghĩa client đã nhận JSON success của API?

**Đáp án:** Chưa. Proxy chỉ đã thiết lập tunnel; sau đó còn TLS handshake, certificate verification và HTTP request/response bên trong TLS.

**Tình huống 3.** Môi trường yêu cầu mọi Internet egress qua proxy. Custom selector trả `[proxy, Proxy.NO_PROXY]` để “tăng khả năng thành công”. Rủi ro là gì?

**Đáp án:** Client có thể thử DIRECT khi proxy lỗi, bỏ qua audit, egress restriction hoặc DLP. Chính sách bắt buộc proxy phải fail closed hoặc chỉ failover giữa proxy candidates được phép.

**Tình huống 4.** Java trả `407 Proxy Authentication Required`, ứng dụng làm mới OAuth Bearer token của origin rồi gửi lại request. Có đúng không?

**Đáp án:** Không. `407` là proxy authentication; OAuth token của origin không giải quyết. Cần kiểm tra proxy credential/auth scheme, JDK tunneling policy và scope proxy host/port.

**Tình huống 5.** Client kết nối HTTP proxy thành công, `CONNECT` trả `200`, rồi ném `SSLHandshakeException: PKIX path building failed`. Có nên tắt trust manager?

**Đáp án:** Không. Phải xác định certificate chain của TLS peer sau tunnel — origin hoặc interception proxy — và trust policy hợp lệ, sửa truststore/cert chain đúng phạm vi. Không dùng trust-all.

**Tình huống 6.** Trong Kubernetes có `HTTPS_PROXY` và `NO_PROXY` nhưng JDK `HttpClient` vẫn đi DIRECT. Vì sao?

**Đáp án:** Không phải mọi JDK/HTTP stack đều tự đọc các env vars như cURL. Kiểm tra effective `ProxySelector`, `http/https.proxyHost`, default selector/system policy và cách HTTP client được dựng.

**Tình huống 7.** Team dùng OkHttp `ConnectionPool(10, 45, SECONDS)` qua proxy và nghĩ chỉ có tối đa 10 concurrent HTTP calls. Có chính xác?

**Đáp án:** Không. Đây là tối đa **idle** connections được giữ theo cấu hình, không phải giới hạn mọi calls in-flight. Dùng dispatcher/limiter/pool metrics theo transport, xem thêm HTTP/2 multiplexing.

**Tình huống 8.** Proxy trả `403` khi client CONNECT `api.example.test:8443` nhưng `443` vẫn dùng được. Vì sao?

**Đáp án:** Có thể proxy egress ACL chỉ cho phép CONNECT một số ports hoặc authorities. Kiểm tra proxy policy, target host:port và logs; không tự dùng port khác hoặc direct bypass nếu chưa được cho phép.

**Tình huống 9.** Proxy đóng tunnel sau khi server đã nhận một POST thanh toán, client chỉ thấy socket reset. Có thể retry ngay với idempotency key mới?

**Đáp án:** Không. Outcome phía server chưa chắc chắn; có thể đã commit. Dùng idempotency key ổn định cho cùng ý định và tra cứu/đối soát theo contract trước khi replay.

**Tình huống 10.** Corporate proxy TLS inspection khiến mTLS origin thất bại. Cách xử lý hợp lệ?

**Đáp án:** Phối hợp đội security/network để thiết lập route không intercept TLS cho origin mTLS, hoặc giải pháp được ủy quyền tương thích contract. Không giao private key bừa bãi, bỏ pinning hay tắt xác minh certificate chỉ để request chạy.

**Tình huống 11.** ProxySelector dùng `host.endsWith("corp.example")` để bypass. Một hostname `evilcorp.example` có thể bị đi thẳng không?

**Đáp án:** Có. Dùng so sánh exact root host hoặc hậu tố có dấu chấm ranh giới như `host.endsWith(".corp.example")`, sau khi normalize/validate hostname; kết hợp egress policy vì suffix matching một mình chưa đủ.

**Tình huống 12.** Ứng dụng dùng một `RestClient` với Apache HC5 proxy, nhưng một đoạn code khác lại tự tạo `RestClient.create()`. Tại sao chỉ một số request đi qua proxy?

**Đáp án:** Các instances có thể dùng `ClientHttpRequestFactory` khác nhau. Cần inject đúng bean, kiểm tra HTTP transport thực và test count tại proxy thay vì chỉ nhìn cấu hình đã được khai báo.

## 22. Checklist triển khai production

### Routing và phân tách proxy

- [ ] Đã xác định **HTTP forward proxy**, **HTTPS qua HTTP CONNECT**, **HTTPS proxy** hoặc SOCKS đúng theo kiến trúc thực.
- [ ] Route policy per partner có owner; proxy host/port, bypass/direct và failover được duyệt.
- [ ] Custom `ProxySelector` trả proxy đúng cho HTTP/HTTPS và chỉ bypass host/IP được phép.
- [ ] Không có `Proxy.NO_PROXY` làm fallback cho Internet nếu proxy là bắt buộc.
- [ ] `HTTP_PROXY/HTTPS_PROXY/NO_PROXY`, JVM properties và selector thực được kiểm thử theo transport.
- [ ] Không gọi `ProxySelector.setDefault`/`System.setProperty` trong request handler gây race toàn JVM.
- [ ] URI có allowlist scheme/host/port; redirects và DNS/bypass không mở SSRF.

### TLS, credentials và bảo mật

- [ ] HTTPS origin có trust chain, hostname validation, SNI/ALPN và mTLS đúng contract.
- [ ] Nếu dùng HTTPS proxy, xác minh **TLS tới proxy** và **TLS tới origin** đúng peers/version.
- [ ] Không dùng trust-all hoặc hostname verifier luôn true; corporate interception có phê duyệt.
- [ ] Phân biệt `407 Proxy-Authenticate` với `401 WWW-Authenticate` và `403` theo tầng phát sinh.
- [ ] Proxy credential chỉ gửi đến proxy host/port hợp lệ; Bearer của origin không rò qua redirect/origin khác.
- [ ] Client secret, proxy password, access token, cookie, query và body nhạy cảm không xuất hiện trong logs.
- [ ] Không tắt JDK Basic tunneling protections hoặc TLS checks mà không có đánh giá bảo mật.

### Timeout, tải và retry

- [ ] Timeout hữu hạn cho connect, CONNECT/tunnel, TLS/read và overall logical operation.
- [ ] HTTP client, connection pool, executor và proxy selector được tái sử dụng theo ownership.
- [ ] Có limits cho in-flight HTTP calls, pool pending/acquire, rate và retry budget.
- [ ] Retry chỉ với lỗi tạm thời và operation an toàn/idempotent/replayable.
- [ ] Không retry POST side-effect sau tunnel reset nếu chưa có key/đối soát.
- [ ] Proxy failure không tự kích hoạt DIRECT bypass; failover chỉ đến proxy dự phòng được phép.
- [ ] Response body/stream được đóng, connection trả pool, hủy I/O theo transport khi caller cancel.

### Kiểm thử và quan sát

- [ ] Unit test `ProxySelector.select` cho HTTP, HTTPS, bypass, suffix trick và không-DIRECT fallback.
- [ ] Test HTTP forward proxy thật bằng stub, assert absolute-form request-line.
- [ ] Test HTTPS CONNECT envelope với proxy 407/403 và timeout.
- [ ] Test HTTPS full tunnel với origin TLS thật, truststore test-scoped, certificate mismatch và mTLS.
- [ ] Test proxy auth không làm lộ `Proxy-Authorization` vào origin.
- [ ] Test timeout/reset/stale tunnel, redirect, resource 401/429/503, POST unknown outcome.
- [ ] Test cấu hình của **client/factory thực đang được ứng dụng inject**, không chỉ unit test builder.
- [ ] Có proxy route, CONNECT duration, auth challenge, TLS error, pool pending và retry attempts metrics.
- [ ] Load/fault test xác minh shutdown, resource reuse và không tạo connection/retry storm khi proxy lỗi.

**Ghi nhớ:** **HTTP proxy** định tuyến request, còn **HTTPS qua proxy** thường mở một **CONNECT tunnel** rồi thực hiện **TLS end-to-end tới origin**. `HTTPS proxy` là vấn đề TLS trên **chặng client → proxy**, không được đánh đồng với HTTPS origin qua HTTP proxy. Trong Java, `ProxySelector` quyết định **đi qua proxy hay DIRECT**, không thay việc kiểm tra URI, chứng chỉ hay authorization. Cấu hình proxy tại transport thật, phân biệt rõ `407` và `401`, bảo vệ credential, đặt deadline hữu hạn, không fallback DIRECT trái policy và kiểm thử cả **request-line HTTP** lẫn **CONNECT/TLS behavior** trước khi đưa vào production.


