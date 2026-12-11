# Cấu hình HTTP version, redirect, proxy, cookie và authenticator

> **Chương:** JDK HttpClient  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường.  
> **Phạm vi thực hành:** `java.net.http.HttpClient` (có từ JDK 11), `HttpRequest`, `HttpResponse` cùng các API liên quan trong `java.net`.

## 1. Năm cấu hình quyết định đường đi và hành vi của HTTP client

Một request có thể đúng method, URI, header và JSON body nhưng vẫn thất bại vì client:

- Ưu tiên HTTP/2 trong khi một proxy hoặc endpoint chỉ hoạt động ổn định với HTTP/1.1.
- Tự theo redirect sang một host khác, làm sai hợp đồng API hoặc làm lộ credential.
- Không dùng proxy egress bắt buộc của môi trường triển khai.
- Không duy trì cookie giữa các request của một phiên đăng nhập có trạng thái.
- Không đáp ứng challenge xác thực của origin hoặc forward proxy, hoặc gửi nhầm credential giữa hai nơi.

Các yếu tố này không đứng riêng rẽ. Ví dụ, **redirect** có thể làm đổi origin, **proxy** có thể yêu cầu `407`, **cookie** có scope theo domain/path, còn **authenticator** chỉ có thể phản ứng khi máy chủ hoặc proxy yêu cầu một scheme mà nó hỗ trợ.

Mục tiêu của bài học là biết cấu hình các thành phần này đúng ranh giới và quan sát được hành vi thực tế, thay vì chỉ gọi `HttpClient.newHttpClient()` rồi tin rằng mọi môi trường đều có cấu hình giống nhau.

```mermaid
flowchart LR
    A["Ứng dụng / nghiệp vụ"] --> B["HttpRequest<br/>URI, method, headers, body"]
    B --> C["HttpClient<br/>version, redirects,<br/>proxy, cookies, authenticator"]
    C --> D{"Có proxy?"}
    D -- "Có" --> P["Forward proxy<br/>có thể hỏi 407"]
    D -- "Không" --> E["Origin / Gateway"]
    P --> E
    E --> F{"Có redirect?"}
    F -- "Có, policy cho phép" --> G["URI mới / origin có thể đổi"]
    G --> C
    F -- "Không" --> H["HttpResponse<br/>status, headers, body, version, URI"]
```

Kết thúc bài, bạn có thể:

1. Phân biệt **HTTP version mong muốn** và **HTTP version đã được dùng** trên kết nối thực tế.
2. Chọn `Redirect.NEVER`, `NORMAL` hoặc `ALWAYS` theo rủi ro của từng endpoint.
3. Cấu hình `ProxySelector`, hiểu ranh giới proxy so với origin và trường hợp `407`.
4. Quản lý `CookieManager` theo scope phiên, tenant và chính sách bảo mật.
5. Dùng `Authenticator` đúng cho Basic/challenge, phân biệt với bearer token.
6. Kiểm thử phối hợp các cấu hình trên cùng với timeout, retry và logging bằng server/proxy kiểm soát được.

## 2. Hai lớp cấu hình: HttpClient và HttpRequest

JDK HTTP client được xây bằng `HttpClient.newBuilder()` và dùng để gửi nhiều `HttpRequest`. Cần phân biệt cấu hình **thuộc client dùng chung** với dữ liệu **thuộc một request cụ thể**.

| Tầng | Ví dụ API | Phạm vi |
| --- | --- | --- |
| `HttpClient.Builder` | `version(...)` | Phiên bản HTTP ưu tiên theo mặc định cho các request |
| `HttpClient.Builder` | `followRedirects(...)` | Chính sách tự động theo redirect |
| `HttpClient.Builder` | `proxy(...)` | Quy tắc chọn proxy cho các đích |
| `HttpClient.Builder` | `cookieHandler(...)` | Cơ chế nhận/lưu/gửi cookie |
| `HttpClient.Builder` | `authenticator(...)` | Nguồn credential khi nhận HTTP authentication challenge |
| `HttpClient.Builder` | `connectTimeout(...)` | Giới hạn thời gian thiết lập kết nối mới |
| `HttpRequest.Builder` | `uri(...)`, `GET()`, `POST(...)` | Đích, phương thức và body của một request |
| `HttpRequest.Builder` | `version(...)` | Ưu tiên HTTP version cho request cụ thể |
| `HttpRequest.Builder` | `timeout(...)` | Timeout của request theo hợp đồng JDK |
| `HttpRequest.Builder` | `header(...)` / `setHeader(...)` | Header ứng dụng, ví dụ `Accept`, `Authorization`, correlation ID |
| `HttpResponse` | `statusCode()`, `version()`, `uri()`, `previousResponse()` | Quan sát kết quả, phiên bản thật, URI sau redirect và các response trước đó |

Sau `build()`, các thiết lập của `HttpClient` không được chỉnh sửa trực tiếp. Thay đổi proxy, cookie policy hoặc authenticator thường đòi hỏi tạo một client cấu hình mới hoặc thiết kế một đối tượng cấu hình động bên dưới nếu API hỗ trợ và đã kiểm thử. **Không tạo một client mới mỗi lần gọi API**: sử dụng lại client giúp tái sử dụng kết nối và tránh lãng phí tài nguyên.

Ví dụ khởi đầu:

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(2))
        .build();
```

Đoạn mã trên mới cấu hình ưu tiên HTTP/2, không tự chuyển hướng và connect timeout. Nó **chưa** cấu hình proxy, cookie, authenticator, request timeout, xử lý HTTP status, retry hay observability. Thiếu một cấu hình không nhất thiết là lỗi: với client stateless không dùng cookie, chủ động không có cookie handler có thể là lựa chọn tốt.

## 3. HTTP version: ưu tiên không phải lời hứa

### 3.1. Chọn HTTP/1.1 hoặc HTTP/2

JDK `HttpClient` cung cấp các giá trị `HttpClient.Version.HTTP_1_1` và `HttpClient.Version.HTTP_2`.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;

HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.test/v1/products"))
        .version(HttpClient.Version.HTTP_1_1)
        .GET()
        .build();
```

Trong ví dụ, client **ưu tiên HTTP/2** mặc định, còn request cụ thể **ưu tiên HTTP/1.1**. Nếu không gọi `HttpRequest.Builder.version(...)`, request sử dụng lựa chọn phù hợp từ client.

**`Version` là ưu tiên giao thức, không phải bộ đàm phán độc lập mà client luôn ép server phải dùng đúng phiên bản đã chọn.** HTTP/2 trên HTTPS thường được đàm phán trong TLS qua **ALPN**. Nếu server, proxy hoặc kết nối không hỗ trợ cách giao tiếp đó, JDK client có thể dùng HTTP/1.1. Đường HTTP không mã hóa có thể liên quan cơ chế nâng cấp h2c tùy phía nhận; không được giả định mọi server cho phép h2c.

JDK `HttpClient` không cung cấp lựa chọn `HTTP_3` trong enum `HttpClient.Version` của API đang học. Nếu hệ thống bắt buộc HTTP/3/QUIC, phải đánh giá transport khác có hỗ trợ phù hợp thay vì tự cho rằng `HTTP_2` có nghĩa HTTP/3.

### 3.2. Kiểm tra phiên bản thực tế trên response

```java
import java.net.http.HttpResponse;

// HttpResponse<String> response = client.send(
//         request, HttpResponse.BodyHandlers.ofString());
//
// System.out.println("HTTP version used: " + response.version());
// System.out.println("Final response URI: " + response.uri());
```

`response.version()` mới cho biết phiên bản HTTP được dùng cho **response nhận được**. Không kết luận từ `client.version()` rằng trên wire chắc chắn là HTTP/2. Khi có proxy/redirect, từng kết nối hoặc từng hop có thể dùng phiên bản HTTP khác nhau; `HttpResponse.version()` không phải báo cáo đầy đủ về mọi hop trung gian.

### 3.3. HTTP/2 không tự giải quyết tất cả vấn đề

HTTP/2 hỗ trợ multiplexing nhiều stream trên một kết nối theo điều kiện triển khai; điều này có thể giảm một số chi phí tạo kết nối. Nhưng:

- Giới hạn concurrent streams của server, cơ chế flow control, timeout và hành vi proxy vẫn ảnh hưởng thông lượng.
- Một kết nối HTTP/2 không bảo đảm độ trễ nhỏ hơn cho mọi workload; cần đo p95/p99 latency, timeout và lỗi khi tải tăng.
- Header không còn được biểu diễn thành các dòng text HTTP/1.1 đơn giản trên wire, nhưng ý nghĩa `Authorization`, `Cookie` và các field ứng dụng vẫn được giữ.
- Một số header thuộc kết nối trong HTTP/1.1 không hợp lệ trong HTTP/2; **không tự ép `Connection`, `Upgrade` hoặc `Host` thủ công để chọn phiên bản**.
- Không dùng cấu hình phiên bản để che giấu lỗi TLS, proxy authentication, redirect hoặc timeout.

### 3.4. Cách chẩn đoán lỗi chỉ xảy ra với HTTP/2

Khi cùng endpoint hoạt động với HTTP/1.1 nhưng lỗi với HTTP/2:

1. Ghi **HTTP version đã được đàm phán** ở phía client và, nếu có thể, trên gateway.
2. So sánh hành vi khi gọi thẳng origin và khi đi qua proxy/load balancer.
3. Kiểm tra TLS/ALPN, giới hạn stream, HTTP/2 GOAWAY/reset và chính sách idle timeout.
4. Thử ép ưu tiên `HTTP_1_1` trong test đối chứng, không mặc định dùng như biện pháp sửa lâu dài nếu chưa xác định nguyên nhân.
5. Kiểm tra request có header bị cấm hoặc không phù hợp với HTTP/2 hay không.

Không nên quy mọi lỗi `IOException` sang “HTTP/2 không hỗ trợ”: cùng ngoại lệ có thể xuất hiện khi DNS, TLS, proxy hoặc mạng bất ổn.

## 4. Redirect: tự động chuyển hướng có thể thay đổi ý nghĩa request

Khi origin trả mã chuyển hướng và `Location`, client có thể theo URI mới **nếu policy cho phép**. Đây là một thao tác giao thức hữu ích cho nội dung web nhưng cần xem xét cẩn thận ở các API có xác thực hoặc tác dụng phụ.

### 4.1. Ba chính sách của JDK

| `HttpClient.Redirect` | Hành vi ở mức chính sách | Khi nào cân nhắc |
| --- | --- | --- |
| `NEVER` | Không tự động theo redirect | API có credential, POST có side effect, yêu cầu kiểm soát host và status chặt |
| `NORMAL` | Theo redirect thông thường, **không** theo redirect từ HTTPS sang HTTP | Nội dung/endpoint có redirect đã biết, muốn tránh tự động hạ TLS sang plaintext |
| `ALWAYS` | Cho phép tự động theo redirect theo quy tắc client, bao gồm cả HTTPS → HTTP | Chỉ khi thực sự hiểu và chấp nhận rủi ro, thường không nên dùng mặc định cho API nhạy cảm |

Ví dụ:

```java
import java.net.http.HttpClient;

HttpClient cautious = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpClient browserLike = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NORMAL)
        .build();
```

`Redirect.NORMAL` chặn downgrade HTTPS → HTTP, nhưng **không đồng nghĩa mọi redirect đều an toàn**. Một URI HTTPS có thể chuyển sang một **host HTTPS khác**, không cùng audience với access token ban đầu. Cần xác định scope và policy credential, cookie, proxy trước khi tự động theo.

### 4.2. Mã redirect có thể tác động method và body

| HTTP status | Ý nghĩa chính | Điều cần kiểm tra ở client |
| --- | --- | --- |
| `301 Moved Permanently` | Tài nguyên có URI mới mang tính lâu dài | Một số hành vi tương thích có thể chuyển POST sang GET; kiểm tra method thực tế |
| `302 Found` | URI khác được dùng tạm thời | Với POST, client có thể đổi sang GET theo cách tương thích lịch sử |
| `303 See Other` | Hướng client tới một tài nguyên khác để truy vấn | Thường truy vấn URI mới bằng GET; HEAD có quy tắc riêng |
| `307 Temporary Redirect` | Chuyển tạm thời **giữ nguyên method và body** | POST có thể được phát lại sang đích mới; phải bảo vệ body và credential |
| `308 Permanent Redirect` | Chuyển lâu dài **giữ nguyên method và body** | Phải xem rủi ro phát lại và đích đã được cho phép chưa |

Chính sách redirect ở `HttpClient` phải được kiểm thử với đúng **status + method + BodyPublisher**; không suy luận chỉ từ tên policy. Khi phát lại body (đặc biệt 307/308), dữ liệu không thể tái phát hoặc stream một lần có thể dẫn đến lỗi. Một POST đã được đích cũ xử lý một phần trước khi redirect cũng cần xét **idempotency**.

### 4.3. Nhận biết redirect đã xảy ra

`HttpResponse.uri()` trả URI liên quan tới response cuối. Với redirect tự động, `HttpResponse.previousResponse()` giúp quan sát chuỗi response trước đó:

```java
import java.net.http.HttpResponse;

// HttpResponse<String> response = ...
//
// System.out.println("Final status: " + response.statusCode());
// System.out.println("Final URI: " + response.uri());
//
// for (var previous = response.previousResponse();
//      previous.isPresent();
//      previous = previous.get().previousResponse()) {
//     System.out.println("Prior status: "
//             + previous.get().statusCode());
// }
```

Không đánh giá thành công chỉ bằng status cuối. Một request từ `/api` chuyển qua nhiều URI và trả `200` có thể trái với yêu cầu “chỉ được gọi origin ban đầu”, ngay cả khi HTTP status cuối thành công. Header `Location` của response 3xx là metadata cần được xử lý theo **allowlist và hợp đồng**, không phải địa chỉ đáng tin mặc định.

### 4.4. Kiểm soát redirect thủ công

Khi dùng `Redirect.NEVER`, ứng dụng có thể tự kiểm tra:

1. Chỉ chấp nhận status redirect đã định nghĩa trong hợp đồng.
2. Đọc `Location`; nếu thiếu, không tự tạo đích.
3. Resolve URI tương đối từ URI response.
4. Chỉ cho phép scheme HTTPS và tập host/port đã kiểm chứng.
5. Chỉ gửi lại `Authorization`, `Cookie`, custom secret header và request body khi đã xác nhận đúng scope của credential và semantics method.
6. Giới hạn số hop, deadline tổng và chống vòng lặp.

Ví dụ kiểm tra **same-origin** làm điểm khởi đầu (không thay thế allowlist DNS/IP/SSRF của ứng dụng):

```java
import java.net.URI;

static int effectivePort(URI uri) {
    if (uri.getPort() >= 0) return uri.getPort();
    if ("https".equalsIgnoreCase(uri.getScheme())) return 443;
    if ("http".equalsIgnoreCase(uri.getScheme())) return 80;
    return -1;
}

static boolean sameOrigin(URI a, URI b) {
    return a.getScheme() != null
            && b.getScheme() != null
            && a.getHost() != null
            && b.getHost() != null
            && a.getScheme().equalsIgnoreCase(b.getScheme())
            && a.getHost().equalsIgnoreCase(b.getHost())
            && effectivePort(a) == effectivePort(b);
}
```

Hai host name giống nhau không tự bảo đảm server/IP đáng tin trong mọi tình huống; ứng dụng có rủi ro SSRF còn phải xét DNS rebinding, proxy egress và địa chỉ nội bộ. **Đừng biến một redirect không tin cậy thành request mới kèm bearer token.**

## 5. Proxy: định tuyến kết nối không đồng nghĩa đổi URI API

Nhiều hệ thống doanh nghiệp không cho phép ứng dụng gọi Internet trực tiếp. Kết nối outbound phải qua **forward proxy** để áp egress policy, audit hoặc caching. `ProxySelector` quyết định proxy cần dùng cho một URI.

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant C as JDK HttpClient
    participant P as Forward proxy
    participant O as Origin API
    A->>C: HttpRequest https://api.example.test/orders
    C->>P: Chọn proxy + thiết lập kết nối
    opt HTTPS qua HTTP proxy
        C->>P: CONNECT api.example.test:443
        P-->>C: HTTP 200 (tunnel established)
        C->>O: TLS trong tunnel
    end
    C->>O: HTTP request đến origin
    O-->>C: HTTP response
    C-->>A: HttpResponse
```

Sơ đồ minh họa đường HTTP proxy thường gặp. Trên thực tế, proxy có thể từ chối CONNECT, đòi xác thực `407`, bị giới hạn destination hoặc có chính sách TLS inspection. **HTTP client cần kiểm thử đúng hạ tầng triển khai**, không suy ra từ test trên laptop gọi thẳng.

### 5.1. Proxy cố định với ProxySelector.of

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient viaProxy = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.corp.example", 3128)))
        .connectTimeout(Duration.ofSeconds(3))
        .build();
```

`ProxySelector.of(...)` phù hợp khi muốn dùng một HTTP proxy cố định cho các destination mà selector này xử lý. Nó **không tự tạo quy tắc bỏ qua proxy cho localhost, dịch vụ nội bộ hoặc môi trường test**. Nếu cần direct cho vài host, hãy cung cấp selector có quy tắc rõ hoặc tạo client riêng cho từng nhóm downstream.

Đừng nhầm URL của proxy với URI request: một request vẫn dùng `https://api.example.test/v1/orders`; proxy là trung gian chọn ở tầng kết nối. Việc gọi tới một proxy có thể làm thay đổi chẩn đoán DNS/TLS, nhưng không biến proxy thành server nghiệp vụ mà client muốn truy cập.

### 5.2. ProxySelector có điều kiện

Ví dụ đơn giản: đi trực tiếp khi gọi địa chỉ loopback trong test, còn các host khác qua proxy. **Đây chỉ là chính sách minh họa**, không phải giải pháp egress bảo mật hoàn chỉnh.

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Proxy;
import java.net.ProxySelector;
import java.net.SocketAddress;
import java.net.URI;
import java.util.List;

ProxySelector selector = new ProxySelector() {
    private final Proxy corporate = new Proxy(
            Proxy.Type.HTTP,
            new InetSocketAddress("proxy.corp.example", 3128));

    @Override
    public List<Proxy> select(URI uri) {
        String host = uri.getHost();
        if (host != null &&
                ("localhost".equalsIgnoreCase(host)
                || "127.0.0.1".equals(host))) {
            return List.of(Proxy.NO_PROXY);
        }
        return List.of(corporate);
    }

    @Override
    public void connectFailed(URI uri, SocketAddress address,
                              IOException cause) {
        // Đưa vào metrics/log đã loại bỏ thông tin nhạy cảm.
        // Không log toàn bộ URI query hoặc credential.
    }
};
```

Khi vận hành production, phải xem cả IPv6 loopback (`::1`), DNS resolution, host nội bộ và địa chỉ IP bị cấm theo **chính sách egress thật**, không mở rộng ví dụ theo cách tạo bypass proxy trái ý. Nếu cần định tuyến linh hoạt, hãy phối hợp với người quản trị mạng và kiểm thử hành vi thực tế.

### 5.3. Dùng proxy hệ thống hay khai báo riêng?

JDK có `ProxySelector.getDefault()` và các cấu hình mạng/JVM liên quan; phạm vi và giá trị mặc định phụ thuộc môi trường và cách chạy ứng dụng. Khi cần sử dụng selector của môi trường, có thể truyền nó vào client một cách tường minh nếu không null:

```java
import java.net.ProxySelector;
import java.net.http.HttpClient;

ProxySelector systemSelector = ProxySelector.getDefault();
HttpClient.Builder builder = HttpClient.newBuilder();
if (systemSelector != null) {
    builder.proxy(systemSelector);
}
HttpClient client = builder.build();
```

Không dựa vào suy đoán rằng biến môi trường `HTTP_PROXY`/`HTTPS_PROXY` luôn được JDK đọc giống lệnh `curl`. Các Java system properties và cấu hình proxy được hỗ trợ khác nhau tùy API/môi trường; cần đo bằng test thực tế và tài liệu runtime đang dùng.

Với một số triển khai hoặc cơ chế proxy phức tạp (PAC, SOCKS, proxy mTLS đặc thù), khả năng của JDK `HttpClient` có giới hạn; không cho rằng mọi loại proxy trong `java.net.Proxy` đều được transport hỗ trợ như nhau. JDK HTTP client chủ yếu sử dụng HTTP proxy theo khả năng API của nó. Nếu yêu cầu vượt khả năng này, đánh giá một transport phù hợp và nêu rõ chi phí dependency/bảo trì.

### 5.4. Tách lỗi proxy và lỗi origin

| Triệu chứng | Nơi có thể xảy ra | Hành động ban đầu |
| --- | --- | --- |
| `407 Proxy Authentication Required` | Forward proxy | Kiểm tra proxy credential, `Proxy-Authenticate` và chính sách CONNECT |
| `401 Unauthorized` | Thường từ origin/gateway bảo vệ tài nguyên | Kiểm tra `WWW-Authenticate`, bearer token hoặc auth của API |
| `403 Forbidden` | Proxy hoặc origin tùy nơi phát sinh | Xác định hop trả status, policy mạng và auth |
| `502` / `503` / `504` | Proxy/gateway hoặc upstream | Correlate log/trace, timeout, backend health |
| Connect timeout tới proxy | Kết nối TCP tới proxy không thành công đúng hạn | Kiểm tra địa chỉ proxy, firewall, DNS và routing |
| TLS handshake lỗi sau CONNECT | Thiết lập TLS tới origin qua tunnel hoặc TLS inspection | Kiểm tra trust store, tên host, CA, egress policy |

Không tự biến mọi `407` thành `401`: đó là hai cơ chế xác thực với **bên nhận credential khác nhau**.

## 6. Cookie: trạng thái phiên ở tầng HTTP cần scope rõ ràng

Cookie là một cơ chế cho phép server gửi `Set-Cookie`, và client gửi `Cookie` trong những request sau phù hợp với chính sách domain/path/expiry và thuộc tính cookie.

```http
HTTP/1.1 200 OK
Set-Cookie: session=opaque-session-id; Path=/; Secure; HttpOnly
```

Sau đó, trên một kết nối HTTPS và phạm vi phù hợp:

```http
GET /v1/profile HTTP/1.1
Host: accounts.example.test
Cookie: session=opaque-session-id
```

Không phải HTTP client nào cũng tự lưu cookie. Với JDK, chỉ định một `CookieHandler` — thường là `CookieManager` — khi ứng dụng có nhu cầu.

### 6.1. Cấu hình CookieManager

```java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;

CookieManager cookies = new CookieManager();
cookies.setCookiePolicy(CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(cookies)
        .build();
```

`CookieManager` dùng `CookieStore` để ghi nhận cookie theo response và áp policy khi chấp nhận chúng. Cookie store mặc định phù hợp với phiên chạy trong bộ nhớ; **không mặc định tồn tại qua lần khởi động lại ứng dụng**. Nếu cần lưu trữ lâu dài hoặc mã hóa cookie ở trạng thái nghỉ, phải thiết kế riêng.

### 6.2. Chọn chính sách nhận cookie

| `CookiePolicy` | Ý nghĩa tổng quát | Cân nhắc |
| --- | --- | --- |
| `ACCEPT_NONE` | Từ chối lưu cookie nhận được | Phù hợp khi API dùng bearer/token và không cần stateful session |
| `ACCEPT_ORIGINAL_SERVER` | Chấp nhận cookie phù hợp chính sách origin theo `CookieManager` | Điểm khởi đầu thường dùng cho phiên có cookie |
| `ACCEPT_ALL` | Chấp nhận rộng hơn | Tăng phạm vi rủi ro; không nên chọn chỉ để “cookie hoạt động” |

Cookie policy quyết định việc **chấp nhận**, trong khi cookie domain/path/expiry/Secure ảnh hưởng việc **gửi** cookie. Khi API dùng cả redirect và cookie, kiểm thử cookie được gửi tới host/path nào sau chuyển hướng.

### 6.3. Cookie không nên chia sẻ bừa bãi giữa tenant và user

Một `HttpClient` cùng `CookieManager` có thể phục vụ nhiều request. Nếu ứng dụng xử lý nhiều người dùng hoặc tenant, một cookie jar dùng chung có thể khiến session của người này xuất hiện trong request của người khác **khi cùng phạm vi domain/path**.

Nên cân nhắc:

- **API stateless:** không cấu hình cookie handler nếu không cần; ưu tiên auth rõ ràng cho mỗi request.
- **Một tài khoản kỹ thuật chuyên dụng:** có thể dùng một cookie jar riêng cho đúng credential/đúng downstream.
- **Nhiều user/tenant:** tách cookie jar hoặc client theo security principal/tenant phù hợp, quản lý lifecycle và giới hạn tài nguyên; không dùng một global jar chung.
- **Test isolation:** tạo CookieManager mới cho mỗi test hoặc dọn cookie store; tránh test trước làm ảnh hưởng test sau.

### 6.4. Những điều JDK CookieManager không phải trình duyệt

Cookie trên trình duyệt liên quan nhiều quy tắc về `SameSite`, `HttpOnly`, chính sách third-party và môi trường web. `CookieManager` của JDK không phải một browser với đầy đủ cơ chế bảo vệ và điều hướng. Không mặc định nó thực thi toàn bộ hành vi trình duyệt, đặc biệt khi yêu cầu CSRF, SameSite hoặc chính sách cookie mới.

`Secure` cho biết cookie chỉ nên được gửi qua kênh bảo mật thích hợp; `HttpOnly` chủ yếu giới hạn truy cập cookie từ script trình duyệt, **không thay thế bảo vệ cookie bên trong ứng dụng Java**. Nếu cookie là credential, không log nguyên giá trị, không gửi sang đích khác và không lưu chúng vào nơi thiếu kiểm soát truy cập.

## 7. Authenticator: đáp ứng HTTP authentication challenge

`java.net.Authenticator` là cơ chế cung cấp `PasswordAuthentication` khi client gặp một challenge xác thực phù hợp, ví dụ từ server `401` hoặc HTTP proxy `407`. Không nên nhầm nó với **bộ quản lý OAuth access token** cho các API dùng Bearer.

### 7.1. 401 và 407 yêu cầu hai nguồn credential khác nhau

```mermaid
sequenceDiagram
    participant C as HttpClient
    participant P as Forward proxy
    participant S as Origin
    C->>P: CONNECT hoặc HTTP request
    P-->>C: 407 Proxy Authentication Required
    C->>C: Authenticator tìm proxy credential
    C->>P: Thử lại theo challenge của proxy
    P->>S: Kết nối/forward tới origin
    S-->>C: 401 Unauthorized (nếu origin cũng yêu cầu auth)
    C->>C: Authenticator tìm origin credential, nếu được phép
    C->>S: Request được xác thực theo challenge origin
    S-->>C: HTTP response
```

Sơ đồ có tính khái niệm: HTTP client có thể thiết lập TLS tunnel, nhận challenge và thử lại theo các bước transport khác nhau. Authenticator **không mặc định nhận được token OAuth từ identity provider**, và một challenge không bảo đảm xác thực sẽ thành công.

| Nguồn challenge | Status | Header challenge | Header credential gửi tới |
| --- | --- | --- | --- |
| Origin / resource server | `401` | `WWW-Authenticate` | `Authorization` |
| Forward proxy | `407` | `Proxy-Authenticate` | `Proxy-Authorization` |

Sự khác biệt này quan trọng khi HTTP client vừa đi qua forward proxy của công ty vừa gọi API có Bearer token. **Không lấy token của origin đưa vào proxy credential hoặc ngược lại.**

### 7.2. Ví dụ Authenticator chỉ cho một proxy đã biết

```java
import java.net.Authenticator;
import java.net.PasswordAuthentication;

final class CorporateProxyAuthenticator extends Authenticator {
    private final String username;
    private final char[] password;

    CorporateProxyAuthenticator(String username, char[] password) {
        this.username = username;
        this.password = password.clone();
    }

    @Override
    protected PasswordAuthentication getPasswordAuthentication() {
        if (getRequestorType() == Authenticator.RequestorType.PROXY
                && "proxy.corp.example".equalsIgnoreCase(
                        getRequestingHost())) {
            return new PasswordAuthentication(username, password);
        }
        return null;
    }
}
```

Đây là ví dụ minh họa việc **giới hạn nơi được cấp credential**. Với production còn cần xác minh port, scheme/challenge, cơ chế quay vòng secret và chính sách lưu mật khẩu. Một `PasswordAuthentication` có thể phục vụ các scheme do JDK hỗ trợ theo challenge, nhưng không bảo đảm mọi scheme đều khả dụng trong mọi môi trường. Đặc biệt, một số môi trường JVM hạn chế việc dùng Basic khi xác thực HTTP proxy tunnel; **không vô hiệu hóa hạn chế bảo mật chỉ để qua được lỗi 407** mà chưa đánh giá rủi ro.

Đoạn code giữ một bản sao `char[]` nhằm tránh phụ thuộc mảng ban đầu; vẫn cần quy trình quản lý secret và hủy vòng đời phù hợp. Đừng in username/password và đừng đưa password vào exception hoặc log.

### 7.3. Cấu hình proxy và authenticator cùng HttpClient

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.corp.example", 3128)))
        .authenticator(new CorporateProxyAuthenticator(
                proxyUsername, proxyPassword))
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

`proxyUsername` và `proxyPassword` trong ví dụ là biến được cấp từ cơ chế lưu secret của ứng dụng; chúng chưa được khai báo để nhấn mạnh rằng **không hard-code credential**. Nếu muốn đưa đoạn code vào một file Java cụ thể, hãy khai báo/lấy hai biến này từ cấu hình bí mật có kiểm soát.

### 7.4. Bearer token không tương đương Authenticator

API OAuth/Bearer thường nhận:

```http
Authorization: Bearer <access-token>
```

Trong JDK:

```java
import java.net.URI;
import java.net.http.HttpRequest;

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.test/v1/orders"))
        .header("Authorization", "Bearer " + accessToken)
        .GET()
        .build();
```

`accessToken` là giá trị do credential/token provider đã xác thực cung cấp. `Authenticator` không tự động thực hiện quy trình cấp, refresh hoặc đổi token OAuth. Với Bearer, ứng dụng thường phải đưa header vào **đúng request** và chủ động xử lý `401` theo hợp đồng token provider.

Không đặt access token của tenant A làm header mặc định cho client dùng chung cho tenant B. Nếu có redirect, chỉ gửi token sang URI đã được kiểm tra đúng **scheme/authority/audience**. Với Basic authentication, tuyệt đối không dùng HTTP plaintext trên mạng không tin cậy: Base64 trong `Authorization: Basic ...` chỉ là mã hóa biểu diễn, không bảo vệ bí mật.

### 7.5. Authenticator không thay thế retry policy

Khi server yêu cầu xác thực, transport có thể thực hiện các bước challenge/response. Điều đó **không** tương đương “được tự do phát lại mọi request có side effect”. Với body stream không thể replay, việc thử lại có thể thất bại. Với POST tạo giao dịch, vẫn cần idempotency theo hợp đồng, nhất là khi caller không nhận được response do lỗi mạng.

Nếu auth thất bại nhiều lần, tránh tiếp tục gửi credential vô hạn. Ghi status, mã lỗi và correlation ID đã kiểm tra, không ghi toàn bộ challenge hoặc secret nếu chứa thông tin nhạy cảm.

## 8. Ví dụ cấu hình tổng hợp có kiểm soát

Đoạn mẫu Java 11+ sau minh họa cách phối hợp **HTTP version, redirect, cookie, proxy, authenticator** trong cùng một client dành riêng cho một downstream.

```java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.URI;
import java.time.Duration;

public final class PartnerHttpClient {
    private final HttpClient http;

    public PartnerHttpClient(String proxyUser, char[] proxyPassword) {
        CookieManager cookieManager = new CookieManager();
        cookieManager.setCookiePolicy(CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        this.http = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                // Chọn NEVER để ứng dụng kiểm tra Location thủ công.
                .followRedirects(HttpClient.Redirect.NEVER)
                .proxy(ProxySelector.of(new InetSocketAddress(
                        "proxy.corp.example", 3128)))
                .cookieHandler(cookieManager)
                .authenticator(new CorporateProxyAuthenticator(
                        proxyUser, proxyPassword))
                .connectTimeout(Duration.ofSeconds(3))
                .build();
    }

    public HttpResponse<String> fetch(long id, String bearerToken)
            throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://partner.example.test/api/orders/" + id))
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + bearerToken)
                .GET()
                .build();

        return http.send(request, HttpResponse.BodyHandlers.ofString());
    }
}
```

**Giải thích:**

- HTTP/2 là **ưu tiên**; quan sát `response.version()` để biết kết quả thật.
- `NEVER` cho phép caller kiểm tra `3xx` và `Location` trước khi quyết định gửi tiếp.
- Proxy được chọn tường minh; cấu hình hiện tại có nghĩa **tất cả endpoint mà client này gọi sẽ đi qua proxy**, trừ khi thay bằng selector có điều kiện.
- Cookie jar thuộc riêng instance `PartnerHttpClient`. Không dùng một instance cho nhiều tenant/user không cùng phạm vi phiên.
- Authenticator trong ví dụ **chỉ** cung cấp proxy credential. Bearer token dành cho origin được đặt ở từng request.
- `connectTimeout` áp cho việc thiết lập kết nối mới; `HttpRequest.timeout` giới hạn request theo API JDK. Deadline của một workflow gồm redirect thủ công, retry và nhiều lời gọi **phải được quản lý ở tầng cao hơn**.
- `HttpResponse<String>` là kết quả thô; tầng adapter cần map 2xx/3xx/4xx/5xx và transport exceptions về hợp đồng nghiệp vụ.

**Đây là ví dụ cấu hình, không phải hướng dẫn chạy trực tiếp:** các host `*.example.test` là giả định. Cần cung cấp proxy/credential thật qua secret management, thực thi chính sách trust/TLS, giới hạn body, status mapping, monitoring và test mạng bất thường trước khi dùng production.

### 8.1. Khi nào nên tạo nhiều HttpClient?

Không có một quy tắc “chỉ một HttpClient cho toàn ứng dụng”. Nên:

- Tái sử dụng **một HttpClient** cho nhóm lời gọi có cùng proxy, cookie jar, authenticator, TLS và redirect policy.
- Tạo client riêng khi **security principal, tenant, proxy tuyến, cookie store hoặc trust policy** khác nhau và không thể tách an toàn ở request level.
- Tránh tạo client mới theo từng request chỉ để truyền Bearer token — thông tin này nên ở `HttpRequest`.
- Đặt vòng đời client/transport theo vòng đời component, kiểm soát connection reuse, idle connections và shutdown/resource cleanup theo JDK đang sử dụng.

Ở các JDK mới hơn, `HttpClient` có thể cung cấp thêm API quản lý lifecycle/shutdown so với JDK 11; đừng sao chép API của phiên bản mới vào dự án cũ mà không kiểm tra phiên bản runtime. Bài này sử dụng API nền tảng có mặt từ JDK 11.

## 9. Tương tác giữa redirect, cookie, proxy và authenticator

### 9.1. Một request có thể qua nhiều quyết định

Giả sử ứng dụng gọi `https://api.partner.test/login` qua proxy của công ty:

1. `ProxySelector` quyết định dùng forward proxy.
2. Proxy yêu cầu `407`, `Authenticator` được gọi cho **proxy** nếu có challenge mà client xử lý.
3. Proxy cho phép tunnel, client thực hiện TLS với endpoint theo trust policy.
4. Origin trả `200` và `Set-Cookie`, `CookieManager` cân nhắc lưu cookie.
5. Request tiếp theo tới URI phù hợp có thể kèm `Cookie` từ cookie jar.
6. Origin trả `302 Location: /home`; nếu redirect policy cho phép, client có thể gọi URI mới.
7. Nếu URI mới đổi host, scope cookie và Authorization phải được đánh giá lại; **cùng dùng HTTPS không bảo đảm credential phù hợp**.

### 9.2. Ma trận các quyết định dễ nhầm

| Hiện tượng | Điều không nên kết luận | Điều cần kiểm tra |
| --- | --- | --- |
| `version(HTTP_2)` nhưng response là `HTTP_1_1` | “HttpClient sai cấu hình” | Server, ALPN, proxy/h2c và negotiated response version |
| `NORMAL` theo 302 đến host HTTPS khác | “NORMAL đã bảo vệ mọi credential” | Redirect host allowlist, audience token, cookie scope |
| `407` trước khi có TLS tới origin | “API đích từ chối bearer token” | Xác thực **proxy**, CONNECT, realm, policy mạng |
| `401` sau khi đã qua proxy | “Proxy cần mật khẩu khác” | Origin auth scheme và Bearer token/scope |
| Cookie không được gửi trong request sau | “CookieManager không hoạt động” | Domain, Path, Secure, expiry, policy, jar và URI đích |
| Cookie gửi sai user/tenant | “HTTP client làm sai session” | CookieManager bị chia sẻ giữa các principal |
| POST gặp 307/308 | “Redirect chỉ là đổi URL” | Body được phát lại, side effect, retry/idempotency |
| Sau redirect nhận 200 | “Request đến đúng origin ban đầu” | `response.uri()` và `previousResponse()` |
| Timeout xảy ra khi theo redirect | “Origin chưa xử lý request trước đó” | Phân biệt các attempt/hop và outcome unknown |
| Log chứa `Cookie`/`Authorization` | “Chỉ là header thông thường” | Redaction ở client, gateway, APM và proxy |

### 9.3. Kiểm soát rò rỉ credential khi thay host

Ví dụ origin A trả:

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
```

Nếu request ban đầu có `Authorization: Bearer ...`, ứng dụng cần xác định có được phép gọi `other.example.test` hay không và **không tự chuyển credential đi** khi chưa có quy tắc tin cậy rõ ràng. Những header như `Cookie`, `X-API-Key`, `X-Tenant-ID` hoặc custom signature cũng có thể chứa thông tin nhạy cảm.

**Khuyến nghị thực dụng:** đối với API có credential và side effect, dùng `Redirect.NEVER` làm mặc định ban đầu; chỉ bật `NORMAL` hoặc follow thủ công sau khi đã biết chính sách redirect của nhà cung cấp và đã test cross-origin.

## 10. Xử lý lỗi liên quan đến các cấu hình

Các lỗi HTTP status và lỗi transport cần tách riêng:

| Tình huống | Dấu hiệu tại client | Hướng xử lý |
| --- | --- | --- |
| Origin yêu cầu xác thực | `401` + `WWW-Authenticate` khi phù hợp | Kiểm tra scheme, token, audience, quyền; không retry vô hạn |
| Origin từ chối quyền | `403` | Kiểm tra policy, scope, tenant; không tự thay auth |
| Proxy yêu cầu xác thực | `407` + `Proxy-Authenticate` | Kiểm tra `ProxySelector`, proxy credential và restrictions |
| Redirect bị chặn do `NEVER` | Response `301`/`302`/`307`/`308` được trả cho caller | Đánh giá `Location`, method/body và allowlist |
| Redirect loop | Client có thể ngừng theo redirect hoặc lỗi tùy cơ chế | Có giới hạn hop và log lịch sử redirect |
| DNS/connect timeout | `IOException`/ngoại lệ liên quan, không có HTTP response hợp lệ | Kiểm tra proxy routing, DNS, firewall, deadline |
| TLS handshake/certificate | Ngoại lệ TLS/SSL | Kiểm tra CA, hostname, mTLS, TLS inspection; không tắt verification |
| Cookie hết hạn hoặc bị server từ chối | Có thể nhận `401`, `302` tới login hoặc response API riêng | Kiểm tra cookie jar/scope/session protocol |
| HTTP/2 stream/reset lỗi | Transport exception hoặc lỗi trên một stream | So sánh version, tải, proxy, server logs |
| Timeout sau POST/redirect | Caller không có kết quả chắc chắn | Xử lý outcome unknown, idempotency/đối soát |

Đối với `send()`, JDK thường **trả `HttpResponse` cho các mã 4xx/5xx**, không ném ngoại lệ chỉ vì HTTP status. Ngược lại, không nhận được response do timeout/reset/TLS không được quy về “server trả 500”.

## 11. Kiểm thử cấu hình bằng HttpServer và proxy có kiểm soát

Một unit test chỉ xác minh `HttpClient.newBuilder().version(...)` đã được gọi không chứng minh phiên bản đã đàm phán. Nên có integration test để quan sát **response thật**, redirect chain, cookie trên request tiếp theo và challenge xác thực.

### 11.1. Ma trận kiểm thử đề xuất

| Kiểm thử | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| HTTP/2 preference với server HTTP/1.1 | JDK `HttpServer` chỉ phục vụ HTTP/1.1 | Client có thể fallback và `response.version()` phản ánh HTTP/1.1 |
| Server HTTP/2 trên TLS | Test server hỗ trợ ALPN/h2 | `response.version()` cho biết kết quả đàm phán, không chỉ builder preference |
| Redirect.NEVER | Server trả `302 Location` | Caller thấy 302 và `Location`, không follow |
| Redirect.NORMAL | Server trả `302` đến endpoint HTTPS hợp lệ | Chỉ follow nếu policy cho phép; ghi URI cuối |
| Redirect HTTPS → HTTP | Server trả `Location` xuống HTTP | `NORMAL` không tự follow downgrade |
| Redirect 307/308 với POST | Server trả Location tới endpoint khác | Kiểm tra method/body, side effect, replay và auth scope |
| Redirect sang host không tin cậy | Server trả Location external | Không chuyển bearer token/custom secret ngoài chính sách |
| Proxy bắt buộc | Đường đi chỉ mở qua proxy test | Request đến đúng proxy; không bypass ngoài ý muốn |
| Bypass localhost | Selector cho phép loopback trực tiếp | Local test không đi qua proxy công ty |
| Proxy trả 407 | Proxy mock có `Proxy-Authenticate` | `Authenticator` cấp đúng proxy credential hoặc báo lỗi có cấu trúc |
| Origin trả 401 | Server có `WWW-Authenticate` | Không gửi nhầm proxy credential cho origin |
| Cookie được set rồi gửi lại | `Set-Cookie` và request tiếp theo cùng scope | `CookieManager` lưu và gửi cookie phù hợp |
| Cookie khác path/domain/expiry | Nhiều endpoint và cookie với thuộc tính khác nhau | Không gửi cookie vượt scope |
| Hai user chung host | Hai cookie jars tách biệt | Không lẫn cookie phiên |
| Redirect và cookie | Set-Cookie trước redirect | Cookie follow theo đúng domain/path/Secure và policy |
| Thất bại TLS/proxy/DNS | Fault injection | Lỗi transport được phân loại riêng với 401/407 |
| Body/error lớn | Server gửi dữ liệu dài hoặc chậm | Giới hạn body và deadline được tôn trọng |
| Logging | Test secret giả trong Authorization/Cookie | Không log/tracing nguyên credential |

### 11.2. Integration test Java 11+ cho redirect và cookie

Đoạn test dưới dùng `com.sun.net.httpserver.HttpServer` (module `jdk.httpserver`) cùng JUnit Jupiter. Nó không yêu cầu Internet hay proxy thật; HTTP chỉ dùng trên **loopback trong test**, không phải cấu hình bảo mật cho production.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.sun.net.httpserver.HttpServer;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class JdkClientConfigurationTest {
    @Test
    void followsRedirectAndKeepsCookieWithinScope() throws Exception {
        AtomicReference<String> seenCookie = new AtomicReference<>();
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/session", exchange -> {
            byte[] body = "ready".getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().add(
                    "Set-Cookie", "sid=test-only; Path=/; HttpOnly");
            exchange.sendResponseHeaders(200, body.length);
            try (var out = exchange.getResponseBody()) {
                out.write(body);
            }
        });

        server.createContext("/begin", exchange -> {
            exchange.getResponseHeaders().set("Location", "/target");
            exchange.sendResponseHeaders(302, -1);
            exchange.close();
        });

        server.createContext("/target", exchange -> {
            seenCookie.set(exchange.getRequestHeaders().getFirst("Cookie"));
            byte[] body = "ok".getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(200, body.length);
            try (var out = exchange.getResponseBody()) {
                out.write(body);
            }
        });

        server.start();
        try {
            URI base = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort());

            CookieManager cookies = new CookieManager();
            cookies.setCookiePolicy(CookiePolicy.ACCEPT_ORIGINAL_SERVER);
            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_2)
                    .followRedirects(HttpClient.Redirect.NORMAL)
                    .cookieHandler(cookies)
                    .build();

            client.send(
                    HttpRequest.newBuilder(base.resolve("/session"))
                            .GET().build(),
                    HttpResponse.BodyHandlers.discarding());

            HttpResponse<String> result = client.send(
                    HttpRequest.newBuilder(base.resolve("/begin"))
                            .GET().build(),
                    HttpResponse.BodyHandlers.ofString());

            assertEquals(200, result.statusCode());
            assertEquals("/target", result.uri().getPath());
            assertTrue(result.previousResponse().isPresent());
            assertEquals(302,
                    result.previousResponse().orElseThrow().statusCode());
            assertEquals("ok", result.body());
            assertTrue(seenCookie.get() != null
                    && seenCookie.get().contains("sid=test-only"));
            // HttpServer ở đây chỉ hỗ trợ HTTP/1.1:
            assertEquals(HttpClient.Version.HTTP_1_1, result.version());
        } finally {
            server.stop(0);
        }
    }
}
```

Điểm học được:

- `version(HTTP_2)` đặt **ưu tiên**, không bắt `HttpServer` trở thành HTTP/2.
- `Redirect.NORMAL` theo 302 cùng origin trong test; `previousResponse()` cho biết status 302 trước đó.
- Cookie jar có thể gửi `sid` trong request tiếp theo cùng phạm vi; test xác minh header thật tại server.
- Không cần bật proxy trong test này; muốn kiểm thử proxy phải chạy một **mock HTTP proxy riêng** và xác nhận request/CONNECT, status 407.

### 11.3. Test Authenticator Basic với challenge có kiểm soát

Một test bổ sung nên cấu hình origin cục bộ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="test"
```

Sau đó gắn một `Authenticator` chỉ trả `PasswordAuthentication` khi `getRequestorType() == SERVER` và `getRequestingHost()` là loopback. Khi client nhận challenge, kiểm tra rằng lần thử tiếp theo mang credential đúng **cho origin test**, không chuyển credential proxy và dừng nếu xác thực sai.

Không sử dụng HTTP Basic trên mạng thật không bảo vệ chỉ vì ví dụ loopback chạy được. Để kiểm thử `407`, cần một **proxy HTTP thử nghiệm** có challenge `Proxy-Authenticate`; máy chủ origin trả 401 **không thay thế** được kiểm thử proxy authentication.

### 11.4. Test bất thường: proxy reset, redirect loop và cookie leak

Hãy giả lập:

1. Proxy trả 407 ba lần vì mật khẩu sai — client không được thử vô hạn.
2. Proxy cho CONNECT nhưng cắt tunnel khi handshake — trả transport failure, không tự bịa `HTTP 500`.
3. Server A trả 302 sang host B với bearer token ban đầu — verify client/chính sách ứng dụng không làm lộ token.
4. Hai URI redirect qua lại — dừng theo giới hạn và deadline.
5. Session A và session B cùng domain nhưng khác tenant — không lẫn cookie.
6. 307 sau POST dùng body stream không lặp được — đảm bảo lỗi được xử lý hoặc không cho redirect tự động.
7. Server chỉ hỗ trợ HTTP/1.1 — request mong HTTP/2 vẫn xử lý đúng hoặc có đường fallback hợp lệ.

Lưu ý các test phụ thuộc mạng thực có thể không ổn định. Dùng địa chỉ local, server/proxy test có kịch bản xác định và thời gian chờ phân biệt đủ rõ, không phụ thuộc sự cố Internet ngẫu nhiên.

## 12. Quan sát và bảo mật khi cấu hình JDK HttpClient

Một cấu hình chạy tốt trên máy phát triển nhưng lỗi production thường liên quan **đường đi thực tế**, không chỉ Java API. Khi điều tra, nên ghi:

| Thuộc tính | Vì sao hữu ích? | Cách ghi an toàn |
| --- | --- | --- |
| HTTP version của response | Xác minh fallback/negotiation | Ghi `HTTP_1_1` hoặc `HTTP_2`, không suy từ config |
| Final URI origin (đã chuẩn hóa) | Xem request có redirect không | Chỉ ghi scheme + host + route template; che query nhạy cảm |
| Redirect count/status | Chẩn đoán loop và đổi method | Đếm `previousResponse()` hoặc tracing theo hop |
| Proxy route | Phân biệt direct và proxy | Ghi tên route/proxy alias, không ghi proxy credential |
| Proxy auth challenge | Phân biệt `407` với `401` | Ghi mã trạng thái và realm đã lọc nếu được phép |
| Cookie jar identity | Phát hiện chia sẻ sai giữa tenant | Ghi nhãn logic an toàn, **không ghi Cookie/Set-Cookie** |
| Connect/request timeout | Phân loại điểm chậm | Ghi cấu hình và elapsed time, không log secret |
| Retry/attempt count | Phát hiện retry amplification | Dùng số attempt hữu hạn |
| Correlation/trace ID | Nối log giữa các hop | ID đã kiểm tra độ dài và ký tự; tránh làm metric label |
| HTTP status và exception | Phân biệt response lỗi và transport | Không biến `IOException` thành một status giả |

### 12.1. Không tắt TLS verification để “sửa proxy”

Nếu HTTPS qua proxy thất bại do certificate chain hoặc hostname verification, **không** thay bằng một `SSLContext` tin tất cả chứng chỉ trong production. Cần kiểm tra CA, trust store, chứng chỉ proxy TLS inspection, SNI và policy egress. Một bản sửa cho test localhost không được truyền sang môi trường thật.

### 12.2. Không log Authorization, Cookie, Proxy-Authorization

Cả ba loại credential có thể xuất hiện trong request HTTP nhưng thuộc các scope khác nhau:

- `Authorization` dành cho tài nguyên ở origin.
- `Proxy-Authorization` dành cho HTTP proxy.
- `Cookie` có thể chứa session token do origin cấp.

Chúng phải được che trong log, trace, HTTP debug dumps, exception và telemetry. Khi thiết lập request/response logging ở interceptor hoặc lớp wrapper, dùng allowlist header được phép ghi thay vì log tất cả rồi hy vọng bộ lọc sau đó che đúng.

### 12.3. Đặt timeout ở đúng tầng

`HttpClient.Builder.connectTimeout(...)` chỉ giới hạn việc tạo **kết nối mới** trong ngữ cảnh API. `HttpRequest.Builder.timeout(...)` giới hạn một request theo JDK. Nhưng workflow có thể gồm DNS, kết nối proxy, CONNECT, TLS, redirect, retry, polling và xử lý JSON. **Deadline tổng của nghiệp vụ** phải được quản lý riêng để không cho nhiều attempt cộng dồn vượt ngân sách.

Nếu mỗi attempt có 5 giây timeout và client thử lại ba lần, tổng thời gian có thể dài hơn 15 giây khi cộng backoff và xử lý; đừng báo “timeout của nghiệp vụ là 5 giây” chỉ vì từng request có `timeout(Duration.ofSeconds(5))`.

## 13. Tình huống thực hành

### Tình huống A — API trả 301 và Bearer token

Ứng dụng gọi `https://orders.example.test/v1/orders` với bearer token và tự động theo redirect sang `https://legacy.example.test/v1/orders`.

**Câu hỏi:**

1. `Redirect.NORMAL` có chặn redirect này chỉ vì đổi hostname không?
2. Nên làm gì trước khi gửi lại token?
3. Làm sao xác minh request thực sự đến URI nào?

**Gợi ý:** `NORMAL` chủ yếu ngăn downgrade từ HTTPS sang HTTP, không tự quyết định audience của token. Cần allowlist và chính sách token; có thể dùng `NEVER` để xét `Location` thủ công. Xem `HttpResponse.uri()` và chuỗi `previousResponse()`; log phiên bản/redirect ở mức không lộ dữ liệu nhạy cảm.

### Tình huống B — 407 trên production, 200 trên laptop

Laptop gọi trực tiếp thành công. Môi trường staging dùng forward proxy và gặp `407 Proxy Authentication Required`.

**Câu hỏi:**

1. Có nên sửa Bearer token API để xử lý 407?
2. ProxySelector nên được kiểm tra thế nào?
3. Authenticator cần phân biệt proxy với origin bằng API nào?

**Gợi ý:** Không đổi bearer token để sửa 407. Xác minh request đi qua proxy, challenge `Proxy-Authenticate` và proxy credential; dùng `getRequestorType()` để phân biệt `PROXY` với `SERVER` và giới hạn host/port. Kiểm tra chính sách Basic/CONNECT và TLS, không tắt bảo mật để chữa nhanh.

### Tình huống C — Cookie phiên của hai tenant bị lẫn

Một singleton `HttpClient` có `CookieManager` dùng chung cho 2.000 tenant. Hai tenant gọi cùng host `accounts.partner.test`, sau đó server nhận nhầm cookie phiên.

**Câu hỏi:** Nên thay cookie policy hay thiết kế vòng đời client/jar?

**Gợi ý:** Vấn đề cốt lõi là **chia sẻ cookie store giữa những security principal**. Tách jar/client theo scope có kiểm soát hoặc chuyển sang auth stateless nếu upstream hỗ trợ. Chỉ đổi `ACCEPT_ALL` thành `ACCEPT_ORIGINAL_SERVER` không giải quyết xung đột khi cùng origin/path.

### Tình huống D — HTTP/2 bị reset khi đi qua gateway

Với request ưu tiên HTTP/2, tỷ lệ stream reset tăng cao. Nếu ưu tiên HTTP/1.1, lỗi biến mất trong môi trường test.

**Câu hỏi:** Có thể kết luận mã Java sai không?

**Gợi ý:** Chưa. Cần quan sát `response.version()` trên các request thành công, kiểm tra ALPN, HTTP/2 ở từng hop, giới hạn stream, idle timeout và logs gateway. Đối chứng HTTP/1.1 là bằng chứng hữu ích, chưa phải nguyên nhân gốc.

### Tình huống E — Redirect 307 sau POST

Client gửi POST tạo đơn, origin trả `307 Temporary Redirect`. Client tự phát lại POST sang URI mới nhưng body là stream chỉ đọc một lần. Caller nhận lỗi và retry lại toàn bộ yêu cầu.

**Câu hỏi:** Rủi ro là gì?

**Gợi ý:** `307` yêu cầu giữ method/body khi theo redirect, trong khi body publisher có thể không phát lại được. Retry mù có thể tạo giao dịch trùng nếu request đầu đã tác động một phần. Cần kiểm soát redirect, sử dụng body có thể tái phát khi hợp đồng cho phép và dùng idempotency/đối soát cho thao tác có side effect.

## 14. Checklist triển khai

- [ ] Đã xác định JDK version chạy thật và biết `HttpClient.Version` là ưu tiên, không phải kết quả đàm phán.
- [ ] Đã kiểm tra `response.version()` với server/gateway thực tế và so sánh HTTP/1.1 vs HTTP/2 khi cần.
- [ ] Đã chọn `Redirect.NEVER`/`NORMAL`/`ALWAYS` dựa trên yêu cầu an ninh và API, không chọn theo cảm giác.
- [ ] Đã xét ảnh hưởng của redirect 301/302/303/307/308 đối với method, body và idempotency.
- [ ] Đã giới hạn redirect host/scheme/port, kiểm tra `Location` và không chuyển credential tới đích ngoài allowlist.
- [ ] Đã cấu hình `ProxySelector`, quy tắc bypass, proxy egress và kiểm tra từ môi trường triển khai thật.
- [ ] Đã phân biệt origin `401` với proxy `407`, `Authorization` với `Proxy-Authorization`.
- [ ] `Authenticator` chỉ trả credential đúng host/port/role và theo challenge được phép; bearer token được quản lý riêng.
- [ ] Đã quyết định có cần cookie hay không; nếu có thì `CookieManager` và `CookiePolicy` phù hợp hợp đồng.
- [ ] Cookie jar không bị chia sẻ sai giữa user/tenant; test Domain, Path, Secure, expiry và redirect.
- [ ] Đã đặt connect timeout, request timeout và deadline tổng, có giới hạn retry/backoff.
- [ ] Đã xử lý riêng HTTP 3xx/4xx/5xx với lỗi transport, timeout, TLS, reset và outcome unknown.
- [ ] Đã kiểm thử proxy `407`, redirect loop, cross-host redirect, HTTP version fallback, cookie persistence và isolation.
- [ ] Không log bearer token, cookie, proxy credentials, query nhạy cảm; metrics không tạo high cardinality từ ID.
- [ ] Không tắt TLS/hostname verification hoặc mở rộng proxy bypass thiếu kiểm soát để giải quyết lỗi tạm thời.

**Ghi nhớ:** `HttpClient.version(...)` chọn **giao thức mong muốn**, `followRedirects(...)` quyết định **có chuyển URI tự động hay không**, `proxy(...)` quyết định **đường kết nối**, `cookieHandler(...)` quản lý **trạng thái phiên**, còn `authenticator(...)` cung cấp credential khi có **HTTP authentication challenge**. Một HTTP client tin cậy phải xác minh **kết quả thực tế trên wire**, giới hạn đường đi và credential theo trust boundary, đồng thời kiểm thử các tình huống kết hợp thay vì coi năm cấu hình là độc lập.
