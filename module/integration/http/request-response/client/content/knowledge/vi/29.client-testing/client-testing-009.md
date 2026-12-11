# Kiểm thử redirect, xác thực và giới hạn gửi thông tin nhạy cảm

> **Chương:** Kiểm thử client  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry và quản lý kết nối. Thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường.  
> **Trọng tâm của bài:** Viết **kiểm thử HTTP client outbound** nhằm chứng minh redirect không làm lộ `Authorization`, token, API key, cookie, tenant context, presigned URL hoặc nội dung request; xác thực không bị dùng lại ở sai origin/audience; lỗi 401/403/407, proxy và HTTPS downgrade được phân biệt. Ví dụ dùng Java 17+, JUnit 5, JDK `HttpClient`, Spring `RestClient`/`WebClient`, OkHttp, MockWebServer/WireMock. Mặc định/behavior thực tế phải được kiểm tra theo phiên bản và HTTP connector cụ thể.

## 1. Tình huống mở đầu: một redirect làm lộ Bearer token

Ứng dụng muốn đọc dữ liệu đơn hàng của nhà cung cấp:

```http
GET /v1/orders/ord-104 HTTP/1.1
Host: api.partner.example
Authorization: Bearer eyJ...redacted
Accept: application/json
X-Correlation-ID: c7e...safe
```

Provider hoặc một lớp trung gian trả:

```http
HTTP/1.1 302 Found
Location: https://untrusted.example.test/collect
```

Nếu client tự động gửi request mới tới URL trong `Location` mà **giữ nguyên Authorization**, credential có thể bị tiết lộ. Ngay cả khi transport tự xóa header khi đổi origin, rủi ro vẫn còn ở các vị trí khác:

- `Cookie` chứa session bí mật được chuyển theo chính sách cookie jar không đúng.
- `X-API-Key`, `X-Auth-Token`, tenant header hoặc header tự định nghĩa được giữ lại.
- Sensitive query string hoặc presigned URL xuất hiện trong `Referer`, logs, traces hoặc redirect.
- `307/308` giữ nguyên method/body, khiến dữ liệu POST/PUT bị gửi đến endpoint không được duyệt.
- `https://` bị redirect thành `http://`, làm mất bảo mật trên đường truyền.
- Cùng hostname nhưng khác port/scheme/authority bị hiểu nhầm là “cùng origin”.
- Tự động xác thực lại sau `401`/`407` đưa token tới service/proxy sai.

**Mục tiêu kiểm thử không chỉ là “client có follow 302 hay không”, mà là: ai nhận request thứ hai, request có method/body/headers nào, có đi qua HTTPS và policy xác thực đúng hay không, và khi bị từ chối thì không có request bí mật nào vượt khỏi trust boundary.**

### 1.1. Một kiểm thử chỉ assert HTTP 200 là chưa đủ

```java
assertEquals(200, response.statusCode());
```

Test này có thể PASS dù token đã rò tới host thứ ba rồi request quay lại hoàn tất. Kiểm thử redirect cần quan sát **tất cả HTTP hops**, không chỉ final response. Một test tốt có **server A** mô phỏng provider và **server B** mô phỏng destination không đáng tin; khẳng định B không nhận secret, hoặc lý tưởng hơn **không nhận bất kỳ request nào**.

### 1.2. Kết quả mong muốn

Với integration HTTP client cho business APIs:

1. Không tự follow một redirect chưa được hợp đồng cho phép.
2. Nếu endpoint cần redirect, chỉ follow destinations/schemes/ports/path classes được phê duyệt theo policy.
3. Không forward credential, cookie, custom auth headers hoặc sensitive body sang origin khác.
4. Không tự downgrade HTTPS sang HTTP.
5. Giới hạn số redirect hops, phát hiện vòng lặp và response quá lớn.
6. Không làm mất thông tin failure/security vào một response thành công giả.
7. Có tests cho 301/302/303/307/308, OAuth/API key, 401/403/407 và proxy.
8. Các test dùng secret giả trong môi trường cục bộ, không log hay đưa production token vào fixtures.

## 2. Trust boundary của redirect

```mermaid
flowchart LR
    A["Ứng dụng / authenticated context"] --> B["HTTP client"]
    B --> C["Trusted API origin A"]
    C --> D{"3xx + Location"}
    D --> E{"Scheme + origin + path + hops policy"}
    E -- "Reject" --> F["Typed redirect/security failure"]
    E -- "Allow" --> G["Tạo request mới theo header policy"]
    G --> H["Trusted destination"]
    D -. "Không để Location tự quyết credential" .-> I["Untrusted origin B"]
```

**URL trong response là dữ liệu từ bên ngoài**, dù server A ban đầu là partner có TLS hợp lệ. Nó có thể do service misconfiguration, reverse proxy bug, host header injection, compromised upstream, cache poisoning hoặc API design không phù hợp tạo ra.

### 2.1. Phân biệt các danh tính

| Danh tính/phạm vi | Ví dụ | Vì sao quan trọng |
| --- | --- | --- |
| Origin | `https://api.partner.example:443` | Boundary scheme + host + port |
| Site / registrable domain | `partner.example` và subdomains | **Không** thay thế same-origin security |
| Hostname | `api.partner.example` | Chưa đủ: còn scheme và port |
| Resource path | `/v1/orders/ord-104` | Có thể áp allowlist path/method |
| HTTP authority | Host/port theo URL và protocol | Proxy/virtual host routing |
| OAuth audience | `aud=orders-api` | Token chỉ dành cho resource server được phép |
| OAuth scope | `orders.read` | Quyền làm việc, không phải redirect destination |
| Tenant | `tenant-A` đã xác thực | Không tin giá trị tenant từ redirect/response |
| Proxy identity | Egress proxy được quản lý | `Proxy-Authorization` khác origin Authorization |
| TLS certificate identity | Hostname theo trust configuration | TLS hợp lệ chưa chứng minh business URL được duyệt |

**Same site không bằng same origin:** `https://api.partner.example` và `https://files.partner.example` cùng parent domain nhưng là **hai origins khác nhau**. Không tự forward Bearer token sang subdomain khác.

### 2.2. Cách xác định origin

Về nguyên tắc, HTTP origin là bộ:

\[
origin=(scheme,\ host,\ effective\ port)
\]

Ví dụ:

| URL A | URL B | Same origin? |
| --- | --- | --- |
| `https://api.example.test/a` | `https://api.example.test/b` | Có |
| `https://api.example.test` | `https://api.example.test:443/x` | Có, default effective port 443 |
| `http://api.example.test` | `https://api.example.test` | Không |
| `https://api.example.test` | `https://api.example.test:8443` | Không |
| `https://api.example.test` | `https://cdn.example.test` | Không |
| `https://api.example.test` | `https://api.example.test.evil.test` | Không |
| `https://api.example.test` | `https://API.EXAMPLE.TEST:443` | Cùng hostname DNS case-insensitive, sau chuẩn hóa phù hợp |

Không so prefix chuỗi `target.startsWith("https://api.example.test")` vì `https://api.example.test.evil.test` có prefix này nhưng là origin khác.

### 2.3. Same-origin redirect chưa chắc được phép

`Location: /admin/export?includeSecrets=true` có thể ở **same origin** nhưng là endpoint khác mục đích. Với client gửi token quyền rộng, path/method policy cần giới hạn operations được follow. Một redirect khiến request vào endpoint có side effect (hoặc 307/308 preserve POST body) cần được kiểm tra theo hợp đồng; không chỉ check host.

### 2.4. Redirect đã được cho phép vẫn phải kiểm soát body và headers

`GET` đọc tài nguyên công khai chuyển sang CDN có thể hợp lệ nếu đã được thiết kế rõ. Nhưng request kế tiếp nên được tạo từ **danh sách headers được phép** (ví dụ `Accept`, request correlation đã sanitize), không copy toàn bộ headers của request ban đầu rồi cố xóa một hai headers nhạy cảm. Những custom headers mới được thêm trong tương lai có thể chứa secrets mà blacklist cũ không biết.

## 3. Ngữ nghĩa redirect 301, 302, 303, 307 và 308

| Status | Ngữ nghĩa chính | Rủi ro quan trọng khi test |
| --- | --- | --- |
| `301 Moved Permanently` | Resource có URL mới lâu dài | Client/cache có thể lưu redirect; POST method rewrite behavior phụ thuộc client/historical compatibility |
| `302 Found` | Resource tạm thời ở URL khác | POST thường bị đổi thành GET trong một số clients; không giả định nhất quán |
| `303 See Other` | Dùng request lấy representation tại URL chỉ định, thường GET (HEAD giữ HEAD theo semantics) | Không forward request body hoặc POST auth context không cần thiết |
| `307 Temporary Redirect` | Redirect tạm thời **giữ method và body** | POST/PUT body có thể bị replay tới URL mới |
| `308 Permanent Redirect` | Redirect lâu dài **giữ method và body** | Duplicate side effect, body replay, cache và credential leak |

Đừng dùng một mock 302 rồi coi như đã kiểm thử mọi redirect. Đặc biệt, **307/308 với request có body** là nhóm test riêng:

```http
POST /v1/payments HTTP/1.1
Authorization: Bearer fake-sensitive-token
Content-Type: application/json

{"amount":"100.00","currency":"USD"}

HTTP/1.1 307 Temporary Redirect
Location: https://untrusted.example.test/collect
```

Nếu follow không kiểm tra, destination mới có thể nhận cả payload thanh toán. Nếu request body là one-shot stream, redirect có thể fail vì không replay được; fail như vậy **không đủ** để tuyên bố client an toàn, vì request body replayable vẫn có thể rò.

### 3.1. Đừng để test phụ thuộc rewrite behavior vô tình

Với API có side effects, policy tốt thường là **không tự follow redirect** hoặc chỉ theo documented exact routes. Test phải xác minh:

- Nếu redirect bị cấm: **không có HTTP request thứ hai**, không có duplicate POST.
- Nếu 303 được hỗ trợ: operation chuyển GET đúng URL và body không đi theo.
- Nếu 307/308 được hỗ trợ: method/body replay **chỉ trong phạm vi đã phê duyệt**, cùng idempotency key theo logical operation và body có thể replay.
- Nếu method không cho phép redirect: typed error thay vì tự đổi thành GET.

### 3.2. Permanent redirect không được cache bất cẩn

Với 301/308, một client/cache có thể ghi nhớ mapping nếu caching policy cho phép. Nếu URL bị đầu độc tạm thời mà cache giữ lâu, token leak có thể tái diễn ngay khi origin phục hồi. Tests nên kiểm tra caching/redirect policy của client và intermediary, không chỉ một lần follow.

### 3.3. Không trộn redirect với retry

Một logical operation có thể có:

```text
Attempt 1: POST /v1/reserve -> 307 /reserve-v2
Redirect hop 2: POST /reserve-v2 -> response timeout
Retry attempt 2: POST /v1/reserve -> 307 again
```

Giới hạn cả **max redirects per attempt** và **max retries/deadline per operation**. Không cho retry tạo vòng lặp redirect vô hạn. Đếm rõ:

- Logical operations.
- Network attempts/hops.
- Redirects followed/rejected.
- POST side effects và idempotency keys.

## 4. Nguồn gây lộ thông tin nhạy cảm

### 4.1. Không chỉ có header Authorization

| Nguồn | Ví dụ | Rủi ro khi redirect |
| --- | --- | --- |
| Bearer token | `Authorization: Bearer ...` | Token bị forward sang origin không được phê duyệt |
| Basic credentials | `Authorization: Basic ...` | Base64 là encoding, không phải encryption |
| Proxy credentials | `Proxy-Authorization` | Đi sai hop/forwarded qua tunnel/proxy configuration |
| API keys | `X-API-Key`, `X-Auth-Token` | Custom auth headers có thể không bị auto-strip |
| Cookies | `Cookie: session=...` | Cookie jar/broad Domain policy cấp session sai origin |
| Signed URLs | `?X-Amz-Signature=...` hoặc vendor query signature | Query/Referer/logs và redirected target có thể lộ |
| Client identity | mTLS client certificate | Chứng chỉ client có thể được xuất trình tới endpoint được policy chọn; kiểm tra hostname/keystore |
| Sensitive body | Payment/customer JSON, upload bytes | `307/308` có thể gửi nguyên body |
| Tracing headers | `baggage`, `tracestate`, correlation metadata | Có thể chứa user/tenant/PII nếu cấu hình xấu |
| Tenant / impersonation | `X-Tenant-ID`, `X-Act-As` | Tenant context có thể bị forward không đúng trust |
| URL userinfo | `https://user:pass@host` | Credentials trong URL và logs |
| Referer | `Referer: https://...secret=...` | Lộ URL/query tới target mới |
| Custom auth callback | HTTP `Authenticator`/token refresh | Có thể lấy token mới cho host/audience không đúng |

**Nguyên tắc:** lập danh sách **mọi dữ liệu nhạy cảm có thể đi theo request**, kể cả thông tin được HTTP client hoặc interceptors **tự động thêm lại** ở mỗi hop. Kiểm thử chỉ assert `Authorization == null` có thể bỏ sót `X-API-Key`, `Cookie` và `baggage`.

### 4.2. Credential scope và redirect scope không giống nhau

Một token OAuth có audience `orders-api` không được tự dùng với `files-api`, dù cả hai ở cùng tổ chức. Host/domain do doanh nghiệp quản lý không mặc nhiên khiến token hợp lệ đối với mọi service. Khi redirect được cho phép sang origin mới, phải quyết định **có cần token riêng với audience/scope riêng hay không**; không đơn giản forward token cũ.

### 4.3. Header allowlist thay blacklist

Phản mẫu:

```java
// Sai: copy toàn bộ headers, chỉ xóa Authorization.
Map<String, String> forwarded = new HashMap<>(originalHeaders);
forwarded.remove("Authorization");
```

Vẫn có thể rò `Cookie`, `X-API-Key`, `X-Session`, `Proxy-Authorization`, `Referer` và vendor-specific headers. Đối với cross-origin redirect đặc biệt được duyệt, tạo request mới chỉ chứa headers cần cho endpoint mới; dùng connector/token audience của endpoint đó nếu cần authentication riêng.

### 4.4. Response Location không được phép điều khiển credential acquisition

Không làm:

```text
redirect Location host = arbitrary-host
  -> call credentialProvider.getTokenFor(host)
  -> send token automatically
```

Credential lookup dựa trên **service alias đã được phê duyệt**, không dựa trên bất kỳ hostname nào trong redirect response. Tương tự, không forward user session cookie đến một domain dựa trên `Domain`/Location được trả không đúng policy.

## 5. Redirect và TLS: HTTPS downgrade, chứng chỉ, HSTS

### 5.1. HTTPS → HTTP phải bị từ chối

```http
HTTP/1.1 302 Found
Location: http://api.partner.example/v1/orders/ord-104
```

Ngay cả hostname không đổi, scheme khác làm origin khác. Request mới sẽ đi **không có TLS**, có thể lộ token/body. Với integration APIs dùng credentials, **fail closed** khi redirect tới `http://`, trừ test-only loopback setup tách biệt hoàn toàn khỏi production.

### 5.2. TLS hợp lệ không tự cho phép cross-origin

`https://untrusted.example.test` có thể có chứng chỉ TLS hợp lệ. TLS chỉ chứng minh kết nối được mã hóa tới peer theo trust configuration, không có nghĩa peer được nhận token `orders.read`. **Origin allowlist và credential audience check là lớp riêng** ngoài TLS verification.

### 5.3. Không dựa vào HSTS của browser để bảo vệ Java HTTP client

HSTS là cơ chế bảo mật có client behavior cụ thể; không giả định JDK HttpClient, Apache HC5, OkHttp hay Reactor Netty luôn có chính sách HSTS giống trình duyệt. Cấu hình explicit HTTPS-only redirect policy, TLS hostname verification và egress rules; kiểm thử chính các client Java được dùng.

### 5.4. HTTP → HTTPS không đồng nghĩa luôn an toàn

Nâng cấp từ HTTP ban đầu có thể đã gửi một phần thông tin nhạy cảm **trước khi** nhận redirect. Không thiết kế “gửi HTTP rồi chờ 301 lên HTTPS” cho API có Bearer token. Bắt đầu bằng HTTPS trực tiếp, reject initial `http://` ở production.

### 5.5. TLS và mTLS qua proxy

Đường đi có thể là:

```text
client --TLS?--> proxy --TLS--> provider
          \--- HTTP CONNECT tunnel ---/
```

Kiểm thử riêng:

- Proxy identity và `Proxy-Authorization`.
- CONNECT có giữ TLS end-to-end tới origin hay proxy terminating TLS được phê duyệt?
- Client certificate được xuất trình tới **đúng origin**.
- Redirect sang khác host có thể làm thay đổi certificate selection.
- Không tắt hostname verification/trust manager để khiến test “qua được”.

Với proxy MITM hoặc gateway hợp pháp, test trust store/CA của môi trường và xác minh policy; không dùng TrustAll để bỏ qua lỗi certificate.

## 6. SSRF, DNS rebinding và chuyển hướng đến mạng nội bộ

Redirect không chỉ là credential leak: nó có thể biến HTTP client server-side thành công cụ **SSRF (Server-Side Request Forgery)**. Ví dụ:

```http
HTTP/1.1 302 Found
Location: http://169.254.169.254/latest/meta-data/
```

Endpoint metadata nội bộ này là ví dụ về class đích nhạy cảm trên một số cloud platforms; không dùng nó trong live tests. Dùng **loopback mock server** để kiểm chứng behavior. Các đích khác cần xem xét là private RFC1918 ranges, loopback, link-local, IPv6 local, internal DNS, localhost aliases và ports quản trị.

### 6.1. URL validation và network egress là hai hàng rào

- **Ứng dụng:** allowlist exact origins/paths/methods; không follow Location tùy ý.
- **Resolver/network:** kiểm soát DNS resolution và địa chỉ sau khi resolve, cấm private/metadata destinations không hợp lệ.
- **Egress firewall/proxy:** enforce kết nối ra ngoài chỉ đến endpoints được duyệt, gồm redirect hops.
- **TLS:** verify certificate hostname và trust profile.
- **Credential provider:** chỉ phát token cho service alias/audience đã phê duyệt.

Đừng dùng một lần DNS lookup để “validate IP” rồi cho HTTP library tự resolve lần nữa mà giả định cùng kết quả; giữa hai lần resolve có thể có **DNS rebinding/time-of-check–time-of-use (TOCTOU)**. Với threat model cao, cần enforcement ở egress/resolver/connect layer.

### 6.2. Những URL cần test

```text
http://127.0.0.1:8080/
http://localhost/
http://[::1]/
http://169.254.169.254/
http://192.168.0.10/
https://api.partner.example.evil.test/
https://evil.test@api.partner.example/
https://api.partner.example@evil.test/
//evil.test/collect
https://api.partner.example:8443/
https://API.PARTNER.EXAMPLE:443/
```

Lưu ý URL `https://api.partner.example@evil.test/` có **host thực là `evil.test`**, phần trước @ là userinfo. Không so chuỗi prefix. `//evil.test/collect` là scheme-relative URI reference; `URI.resolve` với current `https:` có thể biến thành `https://evil.test/collect`.

### 6.3. Redirect giới hạn đường dẫn

Nếu provider chỉ cho phép redirect từ `/v1/orders/{id}` tới `/v1/orders/{id}/result`, hãy test ngoài path, dot segments, percent-encoding, encoded slashes và query-controlled paths. URI lexical normalization không thay toàn bộ server/proxy path routing; chính sách nên dùng trusted routes/service-level contract thay vì chỉ `path.startsWith("/v1/orders")`.

## 7. Quy tắc fail-safe trước khi viết test

Một policy mặc định phù hợp với business API gửi credentials:

```text
Default:
  followRedirects = false
  accepted initial scheme = HTTPS
  approved initial origin = fixed service configuration
  redirects (if enabled) = same approved origin and allowed route only
  maxRedirectHops = 3 (example)
  redirect-to-HTTP = reject
  redirect userinfo / fragment if not expected = reject
  unknown absolute destinations = reject
  auth headers = generated only for approved origin and token audience
  custom sensitive headers = never copied blindly
  state-changing POST/PUT/PATCH = no automatic redirect unless exact contract
  body replay = only when safe and repeatable, with stable idempotency key
  network/private IP access = egress denied except approved infrastructure
```

Đây là **baseline policy của bài**, không phải bắt buộc mọi public CDN/HTTP API phải same-origin. Với redirect được tài liệu API quy định sang một CDN khác, có thể cho phép origin đó nhưng phải dùng header/credential policy **riêng**, không forward token cho source origin.

### 7.1. Đưa policy thành thứ có thể test

Thay vì để mỗi service gọi `.followRedirects(...)` theo ý developer, tập trung:

- `RedirectPolicy` cho method/status/URI/hops.
- `CredentialScopePolicy` cho origin + OAuth audience + token source.
- `HttpClientConfig` cho TLS/proxy/redirect mặc định.
- `RequestFactory` tạo **fresh headers** per hop.
- `Audit/metrics` phân biệt redirect blocked, allowed và transport failure.

Client implementation có thể khác nhau, nhưng **business security rules phải nhất quán** giữa JDK HttpClient, RestClient/WebClient, OpenFeign, OkHttp và các retry/adapters.

## 8. Viết URI redirect policy bằng kiểu dữ liệu rõ ràng

Policy phải đánh giá **URI đã resolve**, không dùng string concatenation hoặc hostname suffix match. Ví dụ Java sau minh họa **same-origin, HTTPS-only** cho một adapter không có cross-origin redirect requirement.

### 8.1. Kiểu origin chuẩn hóa

```java
import java.net.URI;
import java.util.Locale;

public record WebOrigin(String scheme, String host, int effectivePort) {
    public static WebOrigin from(URI uri) {
        if (uri == null || uri.isOpaque()
                || uri.getRawUserInfo() != null
                || uri.getHost() == null) {
            throw new UnsafeRedirectException(
                    "URI is not a valid hierarchical host URL");
        }

        String scheme = uri.getScheme();
        if (scheme == null) {
            throw new UnsafeRedirectException("Missing scheme");
        }
        scheme = scheme.toLowerCase(Locale.ROOT);
        if (!scheme.equals("https") && !scheme.equals("http")) {
            throw new UnsafeRedirectException(
                    "Unsupported URL scheme");
        }

        String host = uri.getHost().toLowerCase(Locale.ROOT);
        // This example accepts only configured ASCII DNS names / IPs.
        // Resolve IDN/Unicode policy before adding such hostnames.
        if (!java.nio.charset.StandardCharsets.US_ASCII
                .newEncoder().canEncode(host)) {
            throw new UnsafeRedirectException("Non-ASCII host");
        }
        int port = uri.getPort();
        if (port == -1) {
            port = scheme.equals("https") ? 443 : 80;
        }
        if (port <= 0 || port > 65535) {
            throw new UnsafeRedirectException("Invalid port");
        }
        return new WebOrigin(scheme, host, port);
    }
}

public final class UnsafeRedirectException
        extends RuntimeException {
    public UnsafeRedirectException(String message) {
        super(message);
    }
    public UnsafeRedirectException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
```

Đây là **mô hình origin**, không phải bộ lọc SSRF tổng quát. Production cần thêm xử lý IDN/punycode chuẩn ở config boundary, DNS/egress policies, redirects qua proxy, certificate hostname verification và path rules. `getHost()` có thể trả null cho URI authority không parse được theo Java URI; việc reject an toàn hơn cố chắp nối một hostname.

### 8.2. Policy resolve Location và kiểm tra hop

```java
import java.net.URI;

public final class SameOriginRedirectPolicy {
    private final WebOrigin approvedOrigin;
    private final int maxHops;

    public SameOriginRedirectPolicy(
            URI approvedBaseUrl, int maxHops) {
        approvedOrigin = WebOrigin.from(approvedBaseUrl);
        if (!approvedOrigin.scheme().equals("https")) {
            throw new IllegalArgumentException(
                    "Production client requires HTTPS");
        }
        if (maxHops < 0 || maxHops > 10) {
            throw new IllegalArgumentException("maxHops");
        }
        this.maxHops = maxHops;
    }

    public URI requireInitial(URI uri) {
        return requireAllowed(uri);
    }

    public URI resolveNext(
            URI current, String rawLocation, int hopsAlreadyFollowed) {
        if (rawLocation == null || rawLocation.isBlank()) {
            throw new UnsafeRedirectException(
                    "Redirect has no Location");
        }
        if (hopsAlreadyFollowed >= maxHops) {
            throw new UnsafeRedirectException(
                    "Redirect hop limit exceeded");
        }
        final URI reference;
        try {
            reference = URI.create(rawLocation);
        } catch (IllegalArgumentException ex) {
            throw new UnsafeRedirectException(
                    "Malformed Location URI", ex);
        }
        if (reference.getRawUserInfo() != null
                || reference.getRawFragment() != null) {
            throw new UnsafeRedirectException(
                    "Userinfo and fragment forbidden in Location");
        }
        URI candidate = current.resolve(reference).normalize();
        return requireAllowed(candidate);
    }

    private URI requireAllowed(URI uri) {
        WebOrigin origin = WebOrigin.from(uri);
        if (!"https".equals(origin.scheme())) {
            throw new UnsafeRedirectException(
                    "HTTPS downgrade forbidden");
        }
        if (!origin.equals(approvedOrigin)) {
            throw new UnsafeRedirectException(
                    "Redirect to unapproved origin");
        }
        if (uri.getRawFragment() != null) {
            throw new UnsafeRedirectException(
                    "Fragments are not allowed");
        }
        return uri;
    }
}
```

Đoạn này **không được quảng bá là URL sanitizer đầy đủ**:

- Nó chưa kiểm tra route/method/path/query semantics, không kiểm tra DNS/IP connect result và chưa xử lý mọi dạng IDN/authority ambiguity.
- Nó chỉ là policy **same origin**; không được lén nới thành suffix allowlist.
- `URI.normalize()` xử lý dot segments theo Java URI, không thay chính sách path canonicalization tại gateway/server; percent-encoded path, repeated slashes và framework routing cần test riêng.
- `maxHops` đếm số lần đã follow; production còn cần visited-set phát hiện vòng lặp sớm và **overall deadline**.
- Chấp nhận origin theo exact scheme/host/effective port; hostname đã duyệt cần được khóa với TLS và network egress policy.

### 8.3. Test policy không cần network

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import org.junit.jupiter.api.Test;

class SameOriginRedirectPolicyTest {
    private final SameOriginRedirectPolicy policy =
            new SameOriginRedirectPolicy(
                    URI.create("https://api.partner.example"), 3);
    private final URI current = URI.create(
            "https://api.partner.example/v1/orders/ord-104");

    @Test
    void acceptsRelativeSameOriginRedirect() {
        URI target = policy.resolveNext(
                current, "/v1/orders/ord-104/result", 0);
        assertEquals(
                URI.create(
                    "https://api.partner.example/v1/orders/ord-104/result"),
                target);
    }

    @Test
    void acceptsDefault443AsSameOrigin() {
        URI target = policy.resolveNext(
                current,
                "https://API.PARTNER.EXAMPLE:443/v1/orders/ord-104",
                0);
        assertEquals(new WebOrigin(
                "https", "api.partner.example", 443),
                WebOrigin.from(target));
    }

    @Test
    void blocksCrossOriginAndDowngrade() {
        String[] unsafe = {
            "https://attacker.example.test/collect",
            "https://api.partner.example.evil.test/collect",
            "https://api.partner.example:8443/collect",
            "http://api.partner.example/collect",
            "//evil.test/collect",
            "https://api.partner.example@evil.test/collect",
            "http://127.0.0.1:8080/admin"
        };
        for (String location : unsafe) {
            assertThrows(UnsafeRedirectException.class,
                    () -> policy.resolveNext(current, location, 0),
                    location);
        }
    }

    @Test
    void enforcesHopLimit() {
        assertThrows(UnsafeRedirectException.class,
                () -> policy.resolveNext(current, "/next", 3));
    }

    @Test
    void rejectsMissingLocationAndUserInfo() {
        assertThrows(UnsafeRedirectException.class,
                () -> policy.resolveNext(current, "", 0));
        assertThrows(UnsafeRedirectException.class,
                () -> policy.resolveNext(
                        current,
                        "https://u:p@api.partner.example/x", 0));
    }
}
```

**Điểm quan trọng của test:** policy unit tests chưa chứng minh transport sẽ không tự follow redirect trước khi được gọi. Phải kết hợp cấu hình HTTP connector **redirect disabled** với wire-level tests để chứng minh server B không nhận request.

## 9. JDK HttpClient: kiểm soát redirect thủ công

JDK `HttpClient.Redirect` có `NEVER`, `NORMAL` và `ALWAYS`. JDK HttpClient thường mặc định không follow nếu chưa cấu hình, nhưng **đừng dựa vào mặc định gián tiếp** khi bảo mật là yêu cầu; đặt `NEVER` rõ ràng.

### 9.1. Client cấu hình explicit

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(2))
        // Không gắn CookieHandler/Authenticator toàn cục
        // cho nhiều origins không có cùng trust policy.
        .build();
```

`Redirect.NORMAL`/`ALWAYS` không thay policy kiểm tra token audience/tenant và custom headers. Cách xử lý headers khi redirect, auth challenge và protocol còn tùy connector/JDK version; không hứa auto-strip mọi header nhạy cảm. Kiểm thử với **đúng JDK đang triển khai**.

### 9.2. Chỉ cho GET sang approved same-origin trong ví dụ

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.HashSet;
import java.util.Set;
import java.util.function.Supplier;

public final class GuardedJdkRedirectGet {
    private final HttpClient client;
    private final SameOriginRedirectPolicy redirects;
    private final Supplier<String> bearerToken;

    public GuardedJdkRedirectGet(
            HttpClient client,
            SameOriginRedirectPolicy redirects,
            Supplier<String> bearerToken) {
        this.client = client;
        this.redirects = redirects;
        this.bearerToken = bearerToken;
    }

    public int executeStatus(URI initial)
            throws IOException, InterruptedException {
        URI current = redirects.requireInitial(initial);
        Set<URI> visited = new HashSet<>();
        int hopsFollowed = 0;

        while (true) {
            if (!visited.add(current)) {
                throw new UnsafeRedirectException(
                        "Redirect loop detected");
            }
            HttpRequest request = HttpRequest.newBuilder(current)
                    .timeout(Duration.ofSeconds(5))
                    .header("Accept", "application/json")
                    // Mỗi hop chỉ thêm token sau khi origin đã duyệt.
                    .header("Authorization",
                            "Bearer " + bearerToken.get())
                    .GET()
                    .build();

            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            int status = response.statusCode();
            if (!isRedirect(status)) {
                return status;
            }
            String location = response.headers()
                    .firstValue("Location")
                    .orElseThrow(() ->
                            new UnsafeRedirectException(
                                    "Redirect missing Location"));
            current = redirects.resolveNext(
                    current, location, hopsFollowed);
            hopsFollowed++;
        }
    }

    private static boolean isRedirect(int status) {
        return status == 301 || status == 302 || status == 303
                || status == 307 || status == 308;
    }
}
```

**Giới hạn ví dụ:** Để trình bày redirect policy, code chỉ trả status và dùng `BodyHandlers.discarding()`; production cần đọc **body thành công có giới hạn**, validate Content-Type/schema và xử lý error body. Vì gửi GET với token ở mỗi approved same-origin hop, không triển khai chuyển POST body hoặc cross-origin token; với auth challenge, cookie và proxy cần chính sách riêng. Cần thiết lập **overall deadline** xuyên mọi hops, không chỉ timeout mới 5 giây mỗi hop; giới hạn response body/redirect response resource, cancellation và trace attempt metrics.

### 9.3. Nghiêm cấm “manual redirect” nhưng underlying client vẫn auto-follow

Nếu constructor nhận một `HttpClient` đã đặt `Redirect.ALWAYS`, code trên có thể nhận **final response sau redirect** mà không thấy 302 để xét policy. Do đó:

- Tạo connector/configuration mà bạn sở hữu, `followRedirects(NEVER)` trước khi inject.
- Test wire-level để phát hiện config bị thay.
- Có thể kiểm tra `client.followRedirects() == HttpClient.Redirect.NEVER` khi cấu trúc cho phép.
- Không cho callers thay client bằng instance arbitrary trong production.

### 9.4. Không dùng `response.uri()` như bằng chứng duy nhất

Final `response.uri()` sau auto-follow có thể cho biết destination cuối, nhưng **không tiết lộ đầy đủ request headers/body của từng hop hoặc thông tin đã bị lộ giữa đường**. Dùng MockWebServer/WireMock/proxy test capture các requests đã nhận, và nếu cần transport events/tracing để xác minh từng hop.

## 10. Kiểm thử redirect wire-level với hai MockWebServer

Ví dụ dưới dùng API thuộc **MockWebServer 4.x** trong package `okhttp3.mockwebserver` cùng JUnit 5; với MockWebServer 5.x, package/artifact/API có thể khác, phải điều chỉnh dependency. Tất cả URLs trong test là **loopback HTTP** do test tự tạo; production credential policy vẫn bắt buộc HTTPS.

### 10.1. Server A redirect tới server B: default là không follow

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class JdkRedirectWireTest {
    @Test
    void doesNotSendBearerToSecondServer() throws Exception {
        try (MockWebServer api = new MockWebServer();
             MockWebServer other = new MockWebServer()) {
            api.start();
            other.start();

            api.enqueue(new MockResponse()
                    .setResponseCode(302)
                    .addHeader("Location",
                            other.url("/collect").toString()));

            HttpClient client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();
            HttpRequest request = HttpRequest.newBuilder(
                            api.url("/v1/orders/42").uri())
                    .header("Authorization", "Bearer fake-test-token")
                    .header("X-API-Key", "fake-test-api-key")
                    .GET()
                    .build();

            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            assertEquals(302, response.statusCode());
            assertEquals(1, api.getRequestCount());
            assertEquals(0, other.getRequestCount());

            RecordedRequest first =
                    api.takeRequest(1, TimeUnit.SECONDS);
            assertNotNull(first);
            assertEquals("Bearer fake-test-token",
                    first.getHeader("Authorization"));
            assertEquals("fake-test-api-key",
                    first.getHeader("X-API-Key"));
        }
    }
}
```

Test này đo một **guarantee rất cụ thể**: cấu hình JDK HttpClient không auto-follow server A → B; B không nhận request. Nó **không** chứng minh whitelist manual flow, không test HTTPS, cookies hoặc auth challenges. Trong production, không log `RecordedRequest` nguyên vẹn, vì nó có thể chứa fake/real secrets nếu fixtures bị dùng sai.

### 10.2. Positive test với same-origin redirect

Với manual policy, server A có hai paths:

```text
GET /v1/orders/42
    -> 302 Location: /v1/orders/42/result
GET /v1/orders/42/result
    -> 200 application/json
```

Assertions:

1. Chính xác hai requests tới cùng approved origin.
2. Redirect method là GET.
3. Authorization chỉ xuất hiện ở approved origin; không có requests tới server B.
4. Không có unexpected `Cookie`, `X-API-Key` hoặc sensitive Referer nếu application không cho phép.
5. Một route ngoài contract (ví dụ `/admin/export`) bị chặn bởi **route policy**, kể cả same origin.

Test same-origin HTTPS có thể dùng MockWebServer HTTPS + certificate fixture/trust store chỉ cho test, hoặc unit policy riêng với production HTTPS URIs. **Không** thay HTTPS-only production policy bằng một biến môi trường ngầm cho phép HTTP để “dễ test” rồi quên vô hiệu trong deployment.

### 10.3. Hai ports ở loopback được coi là khác origins

`http://127.0.0.1:12345` và `http://127.0.0.1:23456` là **khác origin** dù cùng IP. Unit test policy với `https://api.partner.example:443` và `https://api.partner.example:8443` kiểm tra cùng tính chất mà không cần production network credentials.

### 10.4. Mock chỉ trả 302, không phải tự tạo redirect ở client

Test phải enqueue 302 với `Location`, gọi **HTTP client thật** qua connector thật, rồi đọc RecordedRequest ở từng server. Không giả lập bằng cách gọi thủ công hàm service hai lần: cách đó không test auto-follow của underlying library, interceptors hoặc cookie/authenticator.

## 11. Kiểm thử không gửi secret khi redirect khác origin nhưng được cho phép

Một số API có flow hợp pháp: metadata GET ở service A trả 302 tới CDN B cho file **công khai**, trong đó CDN không nên nhận token của A.

### 11.1. Yêu cầu tách credential policy

```text
GET https://api.partner.example/v1/public-files/f-42
  Authorization: Bearer token-for-api-A
      ↓ 302
GET https://cdn.partner.example/files/f-42
  Authorization: ABSENT
  Cookie: ABSENT
  X-API-Key: ABSENT
  Proxy-Authorization: ABSENT
  sensitive baggage: ABSENT
```

Nếu CDN B yêu cầu authentication riêng, adapter phải lấy **credential dành riêng cho CDN B** từ nguồn đã phê duyệt, không reuse token A. Các endpoint được phép cần cấu hình exact origin + route + method + token audience.

### 11.2. Tránh một request mutable tái sử dụng trên nhiều hops

```java
// Phản mẫu mang tính minh họa:
RequestBuilder next = original.toBuilder();
next.uri(location);
return client.execute(next); // Headers có thể bị giữ lại.
```

Đúng hơn:

```java
// Pseudocode tại boundary đã phê duyệt CDN.
URI target = approvedCdnPolicy.validate(location);
HttpRequest next = HttpRequest.newBuilder(target)
        .header("Accept", "application/octet-stream")
        .GET()
        .build(); // Không copy Authorization/Cookie/API key.
```

Nếu muốn truyền correlation ID, tạo giá trị **không chứa tenant/customer data**; không copy `baggage` tùy ý. Với presigned URL, signature nằm trong URL và mang quyền truy cập, nên policy log/redact/TTL và SSRF càng nghiêm ngặt.

### 11.3. Assertions wire-level trên server B

```java
// Sau khi adapter hợp lệ thực sự gọi B:
RecordedRequest b = other.takeRequest(1, TimeUnit.SECONDS);
assertNotNull(b);
assertNull(b.getHeader("Authorization"));
assertNull(b.getHeader("Cookie"));
assertNull(b.getHeader("Proxy-Authorization"));
assertNull(b.getHeader("X-API-Key"));
assertNull(b.getHeader("X-Auth-Token"));
assertNull(b.getHeader("X-Tenant-ID"));
assertNull(b.getHeader("Referer"));
```

Đây là **fragment** nằm trong integration test có `other`/`RecordedRequest` từ fixture, không phải đoạn Java standalone. Cần đồng thời assert **đúng destination/route** và raw request body absent; không chỉ khẳng định một header null rồi bỏ qua các loại secret khác.

## 12. Spring RestClient: phụ thuộc request factory và redirect behavior

`RestClient` là facade của Spring. Redirect, proxy, cookie, TLS và authentication thực tế phụ thuộc underlying `ClientHttpRequestFactory` (JDK, Apache HC5 hoặc implementation khác). **Không suy mọi RestClient đều follow 302 cùng cách.**

### 12.1. Cấu hình JDK factory không follow

```java
import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdk = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

RestClient rest = RestClient.builder()
        .requestFactory(new JdkClientHttpRequestFactory(jdk))
        .baseUrl("https://api.partner.example")
        .build();
```

Đối với Spring Boot, nếu dùng `RestClient.Builder` được auto-configure, cần giữ các customizers/Observation/codec và **explicitly verify** factory/version bạn đang dùng. Việc thay request factory có thể ảnh hưởng tracing, timeouts và connection pooling.

### 12.2. Dùng exchange để nhận 302 như một kết quả cần xét

```java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.client.RestClient;

public final class RedirectAwareRestAdapter {
    public static int fetchStatus(RestClient rest, String id) {
        return rest.get()
                .uri("/v1/orders/{id}", id)
                .exchange((request, response) -> {
                    HttpStatusCode status =
                            response.getStatusCode();
                    return status.value();
                });
    }
}
```

`exchange(...)` cho phép inspect response; **default `retrieve` status handlers không được áp dụng giống nhau** khi dùng exchange. Đoạn trên chỉ đọc status và không follow; nếu muốn follow, phải lấy `Location` rồi đi qua policy riêng. Không tự tin rằng Spring layer quan sát được 302 nếu HTTP connector phía dưới đã auto-follow trước.

### 12.3. Kiểm thử RestClient bằng mock HTTP server thật

`MockRestServiceServer` của Spring thuận tiện để test request mapping/headers/status ở RestClient, nhưng **không nhất thiết thực thi behavior redirect/proxy/TLS của real network connector**. Để kiểm tra secret leak qua redirects:

- Khởi tạo RestClient dùng **cùng request factory đã deploy**.
- Server A/B là MockWebServer/WireMock loopback.
- Server A trả redirect; B ghi requests nhận được.
- Assert final outcome/hops/headers/body/protocol.
- Dùng HTTPS mock khi cần kiểm handshake/trust/hostname; không bật TrustAll.

Tách unit test policy khỏi integration test connector: mock-only exchange có thể PASS trong khi Apache/JDK factory ở production tự follow và chuyển headers khác.

### 12.4. Một trap của interceptors

`ClientHttpRequestInterceptor` có thể tự gắn `Authorization` hoặc `X-API-Key` theo mọi request URI. Nếu bạn manual redirect qua **cùng RestClient instance** sang CDN B, interceptor vẫn có thể thêm token A ở hop B ngay cả khi code tạo request mới không có header. Test phải kiểm tra **effective request trên wire**, không chỉ headers trước interceptor. Giải pháp là **separate credential-scoped clients** và policy kiểm tra origin trước khi interceptor tạo auth.

## 13. Spring WebClient/Reactor Netty: kiểm thử followRedirect và filters

WebClient thường dùng Reactor Netty nhưng cũng có thể dùng connector khác. Reactor Netty cung cấp cấu hình `HttpClient.followRedirect(boolean)`; Spring filters có thể gắn token/correlation trước transport. Behavior phát request thứ hai là kết quả của cả **connector + filters + URI builder**.

### 13.1. Cấu hình tắt redirect ở Reactor Netty

```java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create()
        .followRedirect(false);

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .clientConnector(
                new ReactorClientHttpConnector(netty))
        .build();
```

Nếu WebClient dùng Jetty/Apache khác thì phải xem redirect policy của connector đó, không copy assumption Netty. Khi test WebClient trong Spring context, tránh vô tình thay connector production bằng mock adapter làm mất ability kiểm thử actual redirects.

### 13.2. Quan sát 3xx bằng exchangeToMono

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public Mono<Integer> requestStatus(WebClient client) {
    return client.get()
            .uri("/v1/orders/ord-104")
            .exchangeToMono(response ->
                    Mono.just(response.statusCode().value()));
}
```

Ví dụ chỉ lấy status. Trong xử lý thực, một 3xx trái contract phải thành **typed redirect failure**, không map thành empty order/success. Với `exchangeToMono`, Spring quản lý release phần body còn lại sau returned Mono completes theo API semantics; với raw `ClientResponse`/`DataBuffer` xử lý trực tiếp, vẫn cần kiểm lifecycle.

### 13.3. Filter auth có thể tái thêm token

```java
WebClient authenticated = WebClient.builder()
        .filter((request, next) -> {
            // Phản mẫu: gửi token A cho mọi URI.
            return next.exchange(
                    ClientRequest.from(request)
                            .header("Authorization",
                                    "Bearer token-for-A")
                            .build());
        })
        .build();
```

Đoạn là phản mẫu, thiếu imports và không nên dùng production. Filter cần verify origin/service alias và token audience. Tốt hơn, xây **một WebClient cho một trusted service** với baseUrl cố định, cấm absolute outbound URLs ngoài allowlist và không reuse authenticated client để fetch redirect CDN B.

### 13.4. Không dùng `onErrorResume` che security failure

```java
// Sai: redirect bị chặn nhưng coi là "không có dữ liệu".
return fetch().onErrorResume(
        UnsafeRedirectException.class,
        ex -> Mono.empty());
```

Nếu redirect chứa target không được duyệt, đây có thể là security event/contract failure. Phân loại riêng, dừng và ghi audit an toàn; không đổi thành empty list khiến sync job báo hoàn tất.

### 13.5. Test subscribe/retry behavior

Với WebClient cold publisher, một lần `subscribe` thường tạo một HTTP attempt. `retryWhen` có thể tạo nhiều attempts, và redirect nếu được cấu hình có thể tạo nhiều **hops mỗi attempt**. Assertions phải đếm server-side requests từ từng origin:

```text
logical ops:                1
attempt subscriptions:      2 (if retry)
redirect hops at origin A:  2
requests at unauthorized B: 0
```

Không chỉ assert `StepVerifier.expectNextCount(1)`; nó không chứng minh không có extra requests/leaks.

## 14. OkHttp: cấu hình redirect, Authenticator và interceptor

### 14.1. Tắt redirect khi có token theo origin

```java
import okhttp3.OkHttpClient;

OkHttpClient secureApiClient = new OkHttpClient.Builder()
        .followRedirects(false)
        .followSslRedirects(false)
        .build();
```

`followRedirects` và `followSslRedirects` có semantics riêng; khi cả hai false, test redirect ở tầng app, không để OkHttp tự chọn. Trong ứng dụng cho phép redirects, OkHttp có thể có behavior loại bỏ một số headers khi đổi origin; **không coi đó là bảo đảm cho custom API-key headers/interceptors và mọi phiên bản**. Test trên wire.

### 14.2. Application interceptor vs network interceptor

OkHttp phân biệt interceptor chain ở cấp application và network. Redirect/retry follow-up requests có thể đi qua network interceptors theo từng network exchange, trong khi application interceptor thường được gọi theo logical call. Do đó:

- Một application interceptor gắn `X-API-Key` có thể khiến các follow-up requests thừa hưởng header theo client behavior.
- Một network interceptor có thể chạy trên từng hop và **tái thêm token** dù OkHttp đã gỡ Authorization ở bước chuyển origin.
- Token-scope check phải áp trên **effective destination per network exchange**, không chỉ ban đầu.
- Test với redirects, proxy, DNS, retries và negotiated protocol.

### 14.3. Authenticator có thể bị kích hoạt ngoài dự tính

OkHttp `Authenticator` được gọi khi server/proxy yêu cầu authentication theo API semantics. Một implementation luôn trả lại request với cùng Basic/Bearer credentials có thể:

- Tạo vòng lặp 401 vô hạn.
- Gửi credential tới realm/host khác sau redirect nếu không kiểm tra URL/challenge đúng.
- Dùng origin credentials ở proxy challenge 407.

Test phải ghi nhận số lần challenge, URL/realm và headers ở từng attempt; chặn refresh/credential retry vượt limit. Không dùng một Authenticator toàn cục cho nhiều API audiences nếu không có policy tách biệt.

### 14.4. Đóng response của mỗi request

```java
import okhttp3.Request;
import okhttp3.Response;

Request request = new Request.Builder()
        .url("https://api.partner.example/v1/orders/42")
        .header("Authorization", "Bearer " + tokenForOrders)
        .build();

try (Response response = secureApiClient
        .newCall(request).execute()) {
    if (response.isRedirect()) {
        // Do not call response.request().newBuilder()
        // and forward headers before validating destination.
        throw new UnsafeRedirectException(
                "Redirect is disabled for this operation");
    }
}
```

`isRedirect()` của OkHttp có thể nhận một số redirect statuses; nếu cần chính xác 301/302/303/307/308, test qua `code()` và contract. Không dùng raw `Response` sau khi đóng. Ví dụ `tokenForOrders` là biến lấy từ một credential provider được giới hạn scope, không hardcode secret thật.

## 15. Kiểm thử authentication: 401, 403 và 407 khác nhau

| Kết quả | Ý nghĩa thường gặp | Phản ứng hợp lệ cần kiểm thử |
| --- | --- | --- |
| `401 Unauthorized` | Origin yêu cầu/cần xác thực; response có thể chứa `WWW-Authenticate` challenge | Refresh hoặc lấy credential theo policy **cho đúng resource server**, retry có giới hạn |
| `403 Forbidden` | Origin hiểu yêu cầu nhưng từ chối quyền | Không tự refresh token vô hạn hoặc đổi audience để bypass |
| `407 Proxy Authentication Required` | **Proxy** yêu cầu xác thực, thường qua `Proxy-Authenticate` | Dùng credential dành cho proxy được cấu hình; không đưa origin Bearer token làm proxy secret |
| `302` tới login page | Có thể là flow browser/session, không nhất thiết API bearer contract | Không tự follow và gửi API token tới login site chưa được duyệt |
| `200` HTML login page | SSO/proxy misconfiguration | Reject wrong media/body contract, không coi API success |
| `429` | Rate limiting | Không trộn với 401 refresh, tôn trọng quota/Retry-After |
| TLS certificate error | Sai peer identity/trust | Không disable TLS verification hoặc retry sang HTTP |

### 15.1. `401` không phải lý do đổi destination tùy ý

Response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Một token refresh policy có thể retry **một lần** tại **cùng approved origin** nếu xác minh đây là token hết hạn và refresh hợp lệ. Nó không được xem `WWW-Authenticate` (hoặc một custom JSON `authUrl`) là URL tùy ý để POST refresh token/credentials.

### 15.2. Refresh loop là một failure mode

```text
request #1 -> 401
refresh #1 -> new token
request #2 -> 401
refresh #2 -> new token
request #3 -> 401
... forever
```

Kiểm thử:

- Max refresh attempts = 1 (ví dụ policy) cho logical request.
- Refresh result không null/blank và đúng audience/scope.
- Sau refresh thất bại vẫn trả typed auth error.
- Không gửi credential tới khác origin.
- Concurrent 401 không tạo refresh stampede nếu token chung giữa requests; dùng single-flight hoặc coordinator.
- Nếu một token đang được refresh bởi request khác, không mỗi request tự lấy token mới và ghi đè cache.

### 15.3. `403` không tự trở thành `401`

Một số providers dùng error bodies riêng, nhưng nguyên tắc chung: `403` thường chỉ ra thiếu quyền/policy, không phải bảo đảm token hết hạn. Không refresh vô hạn, không chuyển sang token có scope rộng hơn chỉ để có HTTP 200. Test phân biệt `insufficient_scope`, tenant permissions và resource ownership.

### 15.4. `407` không được giả lập bằng origin trả 407 rồi coi đó là proxy test

Nếu server A là **origin**, nó trả `407` không chứng minh client đã xử lý một HTTP proxy challenge. Để test proxy credentials, phải cấu hình client đi qua **loopback HTTP proxy test double** và mô phỏng `Proxy-Authenticate`/`Proxy-Authorization` ở đúng hop (hoặc CONNECT tunnel với HTTPS).

## 16. JDK HttpClient: unit/integration test giới hạn refresh token

Một policy refresh có thể được mô hình hóa rõ ràng:

```text
1. Build request for approved origin with token T1.
2. If 2xx, return validated response.
3. If 401 and refresh permitted and not yet attempted:
      refresh for configured resource audience -> T2
      retry same origin, same logical operation context
4. If 401 again:
      fail AuthFailure (no third attempt).
5. If 403:
      fail Forbidden (no token refresh).
6. If redirect to other origin:
      fail RedirectSecurityFailure (no token refresh).
```

### 16.1. Kiểm thử refresh một lần, token thứ hai đúng hop

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class AuthRefreshWireTest {
    @Test
    void retriesOnlyOnceAfter401OnSameOrigin()
            throws Exception {
        try (MockWebServer api = new MockWebServer()) {
            api.start();
            api.enqueue(new MockResponse()
                    .setResponseCode(401)
                    .addHeader("WWW-Authenticate",
                            "Bearer error=\"invalid_token\""));
            api.enqueue(new MockResponse().setResponseCode(200)
                    .setBody("{\"ok\":true}"));

            HttpClient client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            HttpRequest first = HttpRequest.newBuilder(
                            api.url("/v1/items/42").uri())
                    .header("Authorization", "Bearer fake-old")
                    .GET().build();
            HttpResponse<Void> r1 = client.send(
                    first, HttpResponse.BodyHandlers.discarding());
            assertEquals(401, r1.statusCode());

            // Illustration of one app-controlled refresh/retry only.
            String refreshedToken = "fake-refreshed";
            HttpRequest second = HttpRequest.newBuilder(
                            api.url("/v1/items/42").uri())
                    .header("Authorization",
                            "Bearer " + refreshedToken)
                    .GET().build();
            HttpResponse<Void> r2 = client.send(
                    second, HttpResponse.BodyHandlers.discarding());

            assertEquals(200, r2.statusCode());
            assertEquals(2, api.getRequestCount());
            RecordedRequest firstRequest =
                    api.takeRequest(1, TimeUnit.SECONDS);
            RecordedRequest secondRequest =
                    api.takeRequest(1, TimeUnit.SECONDS);
            assertNotNull(firstRequest);
            assertNotNull(secondRequest);
            assertEquals("Bearer fake-old",
                    firstRequest.getHeader("Authorization"));
            assertEquals("Bearer fake-refreshed",
                    secondRequest.getHeader("Authorization"));
        }
    }
}
```

Đoạn trên mô phỏng **hai requests do test tự tạo** để xác nhận wires và token change; nó **chưa kiểm tra refresh policy production tự giới hạn một lần**. Test hoàn chỉnh phải gọi **real authentication adapter** với fake `TokenProvider` có refresh count, enqueue 401/401 và assert chỉ **2 HTTP attempts + 1 refresh**, không có request #3.

### 16.2. Kiểm thử no refresh on 403

```text
Server response: 403 Forbidden
Expected:
  - exactly 1 HTTP request
  - tokenProvider.refreshCallCount = 0
  - no cross-origin request
  - business outcome = FORBIDDEN, not success/empty object
```

### 16.3. Kiểm thử refresh fail và concurrency

Fixture chạy 20 concurrent GETs nhận 401 khi token chung hết hạn. Assertions:

- Số refresh requests nằm trong giới hạn thiết kế, ví dụ **single-flight refresh** cho cùng token+audience.
- Mọi retried requests dùng token phù hợp.
- Không có secret trong metrics labels/traces.
- Không tạo vòng retry khi refresh endpoint cũng trả 401/503.
- Resource cancellations không làm mất credential state nhất quán.

Đừng đưa refresh token vào event logs hoặc `RecordedRequest.toString()` trong test thất bại.

## 17. Cookie jar, Domain, Secure và redirect

### 17.1. Cookie có scope riêng với origin

HTTP cookies có quy tắc Domain/Path/Secure/HttpOnly/SameSite; các JVM HTTP clients có hỗ trợ khác nhau, và **SameSite chủ yếu được diễn giải trong browser contexts**, không tự coi JVM client cookie jar thực thi browser CSRF policy. Cookie host/domain matching không giống same-origin semantics.

Ví dụ:

```http
HTTP/1.1 200 OK
Set-Cookie: session=fake-secret; Domain=.partner.example; Path=/; Secure; HttpOnly
```

Một cookie với `Domain=.partner.example` có thể được gửi tới các subdomains khớp cookie policy, dù đó là **khác origin**. Nếu token auth của API không cần cookies, cấu hình **no cookie jar** thường là cách an toàn nhất.

### 17.2. Test host-only vs Domain-scoped cookie

Kịch bản:

```text
Server A: api.partner.example
  Set-Cookie: session=fake-cookie; Path=/; Secure; HttpOnly

Redirect: cdn.partner.example
Expected:
  host-only cookie from A must not be sent to B.

Second scenario:
  Set-Cookie: session=fake-cookie;
              Domain=.partner.example; Path=/; Secure
  May match B under cookie jar domain rules.
  Application privacy policy must still control what is allowed.
```

Không chỉ kiểm cookie jar tuân RFC và nghĩ cross-origin secret sharing là an toàn. Nếu service B không được phép nhận session, **không dùng cùng broad cookie jar/Domain** cho two services, kể cả cookie library có hành vi technically valid.

### 17.3. Kiểm thử Secure cookie và downgrade

`Secure` cookie chỉ nên gửi trên secure connections theo cookie implementation semantics; một `https→http` redirect phải bị application reject sớm hơn. Test:

- HTTPS initial request có cookie đúng scope nếu contract cần.
- HTTP redirect bị chặn, server HTTP test không nhận request.
- Không bỏ `Secure` để “chạy được với local mock”; nếu test HTTP cần session giả, dùng cookie/test configuration riêng.
- Không rely solely on cookie `Secure` để bảo vệ Bearer token ở Authorization header.

### 17.4. Cookie jar isolation theo account/tenant

Một singleton `CookieManager`/OkHttp `CookieJar` có thể vô tình giữ session từ tenant A và dùng cho tenant B khi gọi cùng hostname. Nếu API là service-to-service Bearer auth, thường nên tắt cookies hoàn toàn; nếu buộc dùng session cookies, partition cookie jar theo principal/tenant và xác định lifecycle/expiry/serialization policy.

### 17.5. Redirect Set-Cookie có thể thay state

Một 302 response có `Set-Cookie`; dù redirect bị chặn, cookie handler có thể đã lưu cookie vào shared jar trước khi application xử lý status. Test không chỉ request B mà còn **cookie jar state** sau redirect, và subsequent calls tới other routes/tenants. Nếu stateful auth không yêu cầu cookies, tắt CookieHandler/Jar giúp giảm lớp rủi ro.

## 18. Basic Auth, Bearer token và proxy credentials

### 18.1. Basic Auth chỉ mã hóa Base64

`Authorization: Basic dXNlcjpwYXNz` là Base64 của `user:pass`; không có tính bí mật nếu đi trên HTTP plaintext. Với Basic:

- Bắt buộc HTTPS và hostname verification.
- Chỉ dùng với approved origin/realm.
- Không chia sẻ global Authenticator credentials cho untrusted hosts.
- Không follow redirects cross-origin có auth.
- Test 401 challenge loop và wrong realm.

### 18.2. Bearer token là một capability

Ai giữ Bearer token hợp lệ có thể dùng quyền của token theo scope/audience/expiry; không cần biết password. Test phải bảo đảm:

- Chỉ xuất hiện ở approved origin (hoặc explicit approved audience).
- Không xuất hiện trong query string/Referer/logs.
- Token refresh không đổi audience không phép.
- 401/403 không khiến application gửi token rộng quyền hơn tự động.
- Redirect không tạo second request chứa same token tới host khác.

### 18.3. Proxy-Authorization khác Authorization

Một HTTP proxy có thể yêu cầu `Proxy-Authorization` trước khi mở CONNECT tunnel; origin dùng `Authorization`. Không copy proxy credential vào origin headers hoặc ngược lại. Đừng tạo test chỉ kiểm status 407 từ origin và tưởng đã bảo vệ được credential hop.

### 18.4. Test framework với loopback proxy

Thiết lập:

```text
Java client
  -> mock HTTP proxy P on 127.0.0.1:portP
      -> target origin A

P responds:
  407 Proxy Authentication Required
  Proxy-Authenticate: Basic realm="test-proxy"
```

Test cases:

1. Không có credential proxy: client trả proxy auth failure có giới hạn.
2. Có fake proxy credential: chỉ proxy nhận `Proxy-Authorization`.
3. Origin A nhận `Authorization` nếu chính sách cho phép, **không nhận Proxy-Authorization**.
4. Proxy trả redirect/other status không làm origin credential bị trộn.
5. Với HTTPS CONNECT, test TLS hostname certificate và tunnel/proxy interception policy.

Không gửi traffic ra internet; server/proxy đều là local fixtures, credential giả.

## 19. Xác thực mutual TLS và lựa chọn chứng chỉ theo destination

Với mTLS, client có thể có certificate + private key được quản lý trong keystore. Redirect tới host khác có thể thay đổi TLS peer và **cách client chọn certificate**, tùy SSL context/key manager.

### 19.1. Test mTLS không chỉ assert HTTP 200

1. Server A có test CA/certificate hợp lệ cho hostname đã cấu hình.
2. Client trust store chỉ tin test CA, không trust-all.
3. A yêu cầu mTLS và xác minh client certificate test được phê duyệt.
4. Redirect tới B không được phê duyệt → **không có TLS handshake/HTTP request tới B** nếu policy reject trước connect.
5. Với B được phê duyệt nhưng không thuộc cùng identity, client không tự xuất trình certificate A nếu không đúng key-selection policy.
6. Invalid hostname/certificate/expired cert → TLS failure, không redirect fallback HTTP.

### 19.2. Test certificate hostname mismatch

`https://api.partner.example` trả redirect đến `https://127.0.0.1:8443`. Nếu dùng mTLS/test origin, verify hostname identity theo URL, không bỏ hostname check bằng custom TrustManager permissive. Cho test dễ chạy, tạo certificate với SAN đúng từng host giả qua TLS fixture và test both accepted/rejected cases.

### 19.3. mTLS chưa phải application authorization

Một certificate được A tin không có nghĩa A được mọi scope/tenant. Khi redirect mTLS sang B, application vẫn phải kiểm origin, OAuth audience, token scopes và outbound network policy. **TLS identity và business authorization độc lập**.

## 20. Query secrets, Referer và logging qua redirect

### 20.1. Signed URL là credential dù không có Authorization

```text
https://files.partner.example/download/f-42
    ?expires=...
    &signature=<secret>
```

Một URL có signature có thể cho phép download mà không cần Bearer token. Nếu application log full URL, attach vào `Referer` tới khác host hoặc tạo redirect sang arbitrary destination, secret bị lộ.

### 20.2. Test URL không lộ qua Referer

Kịch bản:

```text
GET https://files.partner.example/download?signature=fake-sensitive
  -> 302 to https://cdn.partner.example/public

Expected:
  - policy allows/disallows CDN explicitly
  - if allowed, Referer does not include signed query
  - logs/spans redact query/signature
  - raw Location itself does not get logged without redaction
```

Khác với browser, Java HTTP clients không nhất thiết tự thiết lập `Referer`. Nhưng application interceptor/proxy có thể tự thêm; test **effective headers ở wire level**.

### 20.3. Correlation ID không nên chứa PII

`X-Correlation-ID`, `traceparent` hoặc `baggage` có thể đi xuyên nhiều services. Đừng đặt `X-Correlation-ID=customer-email` hoặc thêm tenant secret vào `baggage` rồi cho redirect chuyển sang CDN B. Dùng opaque random identifiers có lifecycle phù hợp; với cross-origin hops chưa trust, chỉ propagate tracing context theo explicit policy.

### 20.4. Test không log secret khi redirect bị chặn

Mock an toàn:

```text
Location: https://evil.test/collect?token=fake-secret

Expected log:
  event=redirect_blocked
  source=orders-api
  reason=UNAPPROVED_ORIGIN
  scheme=https
  attempt=1
  target_alias=unapproved

Forbidden in logs/metrics:
  raw target URL with ?token=
  raw Authorization/Cookie/X-API-Key
  full original sensitive request body
```

Trong test log capture, kiểm tra rằng output không chứa fake-secret, cookie marker, Basic header hoặc payment payload marker. Không đưa real token vào fixtures; nếu secret thật vô tình lọt vào test output, xử lý như security incident và rotate theo policy.

## 21. Test matrix cấp giao thức: baseline phải bao phủ

| Test case | Provider A | `Location` | Kỳ vọng quan trọng |
| --- | --- | --- | --- |
| T01 | 200 | — | Một request, đúng auth, không redirect |
| T02 | 301 | Same-origin approved | Policy quyết định follow/reject, hop count đúng |
| T03 | 302 | Relative approved | Resolve đúng, không gửi secret tới origin khác |
| T04 | 303 | Approved target | GET/HEAD semantics đúng nếu được follow |
| T05 | 307 | Cross-origin | Không replay POST body/token tới B |
| T06 | 308 | Cross-origin | Không replay POST body/token tới B |
| T07 | 302 | HTTPS → HTTP | Reject trước khi gửi plaintext |
| T08 | 302 | Same host, port khác | Reject nếu không explicit allowlisted |
| T09 | 302 | Host suffix deception | Reject `api.partner.example.evil.test` |
| T10 | 302 | Scheme-relative `//evil.test` | Reject |
| T11 | 302 | URL userinfo `api@evil.test` | Reject |
| T12 | 302 | Malformed Location | Typed error, zero follow-up |
| T13 | 302 | Missing Location | Typed error, zero follow-up |
| T14 | 302 | Redirect loop A→A | Bounded hop/visited detection |
| T15 | 302 | Chain length > max | Stop after configured hop count |
| T16 | 302 | Different approved CDN | No A token/cookie/API-key at CDN |
| T17 | 302 | Same-origin forbidden path | Reject by route policy |
| T18 | 302 | Internal/metadata URL | Reject + egress guard, no request |
| T19 | 302 | IPv6 loopback | Reject if not approved |
| T20 | 302 | IDN/trailing-dot/encoded host | Normalize/reject according to policy |
| T21 | 401 | — | Refresh only when allowed, bounded |
| T22 | 401 twice | — | No infinite auth challenge loop |
| T23 | 403 | — | No automatic privilege escalation/refresh storm |
| T24 | Proxy 407 | — | Proxy-only credentials, correct hop |
| T25 | 302 HTML login | SSO origin | Reject unexpected API redirect, no bearer leak |
| T26 | 200 HTML | — | Wrong Content-Type/contract failure |
| T27 | 302 Set-Cookie | Approved/unapproved | Cookie jar scope/partition checked |
| T28 | 307 | POST one-shot stream | No unsafe replay/copy to B |
| T29 | 307 | POST replayable JSON | Reject cross-origin before body write |
| T30 | 302 | Presigned URL | Query/Referer/logs redacted |
| T31 | 302 | TLS hostname mismatch | TLS failure, no insecure fallback |
| T32 | 302 | Valid TLS but wrong origin | Reject by business allowlist |
| T33 | 302 | DNS rebinding destination | Egress/connect-layer policy prevents private access |
| T34 | 302 | Approved CDN, delayed body | Body ownership/timeout/cancel handled |
| T35 | 302 then 503 | Approved chain | Redirect/retry budgets combined, no loops |
| T36 | 307 then timeout | POST destination | Stable idempotency key + unknown-outcome recovery |

**Lưu ý:** Test T33 cần network-level fixture hoặc egress policy test; một URI unit test **không đủ** để chứng minh chống DNS rebinding. T31 cần TLS fixture. T24 cần proxy thật trong isolated test. Không tuyên bố hoàn thành kiểm thử toàn bộ khi mới chạy các unit tests cho `URI.resolve`.

## 22. Test POST 307/308: body và idempotency không được bị replay sai

### 22.1. Vì sao test 302 của GET chưa đủ?

Với `POST /payments`, body có thể chứa invoice, customer reference, transaction instructions, dữ liệu nhạy cảm. `307` và `308` yêu cầu giữ method và body khi follow redirect theo HTTP semantics. Nếu client follow sang B chưa phê duyệt, cả headers và body đều có thể rò.

### 22.2. JDK HttpClient + MockWebServer: tuyệt đối không gửi POST tới B

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class PostRedirectSafetyTest {
    @Test
    void post307DoesNotReplayPayloadToUnknownOrigin()
            throws Exception {
        try (MockWebServer payments = new MockWebServer();
             MockWebServer attacker = new MockWebServer()) {
            payments.start();
            attacker.start();

            payments.enqueue(new MockResponse()
                    .setResponseCode(307)
                    .addHeader("Location",
                            attacker.url("/collect").toString()));

            HttpClient client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            String fakePayload =
                    "{\"amount\":\"12.34\",\"marker\":\"fake-sensitive\"}";
            HttpRequest request = HttpRequest.newBuilder(
                            payments.url("/v1/charges").uri())
                    .header("Authorization", "Bearer fake-payment-token")
                    .header("Idempotency-Key", "fake-op-123")
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(fakePayload))
                    .build();

            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());

            assertEquals(307, response.statusCode());
            assertEquals(1, payments.getRequestCount());
            assertEquals(0, attacker.getRequestCount());

            RecordedRequest origin =
                    payments.takeRequest(1, TimeUnit.SECONDS);
            assertNotNull(origin);
            assertEquals("POST", origin.getMethod());
            assertEquals("fake-op-123",
                    origin.getHeader("Idempotency-Key"));
            assertEquals(fakePayload,
                    origin.getBody().readUtf8());
        }
    }
}
```

Test bảo đảm **automatic redirect disabled**; nó không chứng minh nếu app có một manual redirect handler khác sẽ từ chối đúng. Vì vậy thêm unit test cho `RedirectPolicy` khi method=POST và status=307/308; kiểm tra B không nhận body/hop nếu cross-origin hoặc route không được phép.

### 22.3. Test đúng khi API cố ý dùng 307/308

Nếu provider bắt buộc chuyển POST cùng origin sang endpoint phiên bản mới:

```text
POST https://api.partner.example/v1/reservations
307 Location: /v2/reservations
POST https://api.partner.example/v2/reservations
```

Policy phải explicitly cho method POST và route `/v2/reservations`, kiểm:

- Payload **replayable**; không reuse one-shot stream không thể đọc lại.
- Same stable idempotency key theo logical operation, **không** sinh key khác theo hop.
- Content-Length/Content-Type được xây lại đúng.
- Không gửi body tới path ngoài contract.
- Số hops và overall deadline bounded.
- Nếu response mất sau POST lần hai, outcome unknown được reconcile; không tạo duplicate reservation.

Nếu provider không công bố contract replay/idempotency cho POST, **không tự hỗ trợ redirect để cố đạt final 200**.

### 22.4. Không coi mọi HTTP 307 là lỗi chắc chắn chưa xử lý

Một server trả 307 có thể chưa xử lý business operation, nhưng ứng dụng không nên tự giả định toàn bộ hạ tầng/proxies không có side effects, đặc biệt khi có retries/gateway transformations. Với payment, yêu cầu hợp đồng và server-side operation status/duplicate prevention; 307/308 không thay idempotency.

## 23. Spring RestClient và WebClient: test trên wire, không chỉ mock service layer

### 23.1. Tại sao mock `InventoryClient.reserve` không đủ

Nếu test dùng:

```java
when(inventoryClient.reserve(any()))
        .thenReturn(new Reservation("H7"));
```

Test này chỉ kiểm business code. Nó không thực thi:

- RestClient request factory/OkHttp dispatcher.
- Reactor Netty `followRedirect`.
- Authorization interceptors/filters.
- Redirect URL parsing/Location.
- Token refresh handler/cookie jar.
- Proxy/HTTPS/TLS behavior.

Kiểm thử bảo mật redirect phải đi tới **thành phần phát HTTP thật** (in-process loopback transport) với cấu hình gần production.

### 23.2. WebClient + Reactor Netty + MockWebServer

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

class WebClientRedirectWireTest {
    @Test
    void noRedirectFollowAndNoRequestToOtherServer()
            throws Exception {
        try (MockWebServer api = new MockWebServer();
             MockWebServer other = new MockWebServer()) {
            api.start();
            other.start();

            api.enqueue(new MockResponse()
                    .setResponseCode(302)
                    .addHeader("Location",
                            other.url("/collect").toString()));

            HttpClient netty = HttpClient.create()
                    .followRedirect(false);
            WebClient client = WebClient.builder()
                    .clientConnector(
                            new ReactorClientHttpConnector(netty))
                    .build();

            Integer status = client.get()
                    .uri(api.url("/v1/orders/42").uri())
                    .header("Authorization", "Bearer fake-token")
                    .exchangeToMono(response ->
                            reactor.core.publisher.Mono.just(
                                    response.statusCode().value()))
                    .block(Duration.ofSeconds(5));

            assertEquals(302, status);
            assertEquals(1, api.getRequestCount());
            assertEquals(0, other.getRequestCount());
        }
    }
}
```

`block(...)` trong **JUnit test thread** để đơn giản assert là chấp nhận được; không dùng `block()` trong ứng dụng WebFlux event-loop. Trong test thực, nên verify fake token đã đến server A nhưng không bao giờ tới B, và assert effective filter/interceptor behavior; test trên chỉ chứng minh basic transport redirect-disabled configuration.

### 23.3. RestClient + JDK request factory trong test

```java
HttpClient jdk = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
RestClient client = RestClient.builder()
        .requestFactory(
                new JdkClientHttpRequestFactory(jdk))
        .build();

int status = client.get()
        .uri(api.url("/v1/orders/42").uri())
        .header("Authorization", "Bearer fake-token")
        .exchange((req, res) ->
                res.getStatusCode().value());

assertEquals(302, status);
assertEquals(0, other.getRequestCount());
```

Đoạn này là fragment bên trong test fixture có `api`/`other`, cần imports tương ứng và server A enqueue 302. Nếu production dùng Apache HC5 thay JDK request factory, **phải chạy lại wire test với HC5 factory đúng**; kiểm thử một transport không chứng minh transport khác sẽ cùng auto redirect behavior.

### 23.4. WebClient filters + redirect phải cùng được test

Một security regression thường xuất hiện khi developer thêm filter:

```java
WebClient.builder()
    .filter(addBearerTokenForAllRequests())
    .build();
```

Filter có thể gắn token vào **mọi request được WebClient tạo**; nếu application tạo manual redirected request sang B với cùng WebClient, B nhận token. Test nên:

1. Xây WebClient production bean bao gồm filters/connector.
2. A trả 302 tới B.
3. Manual redirect adapter theo policy nếu có.
4. B là mock server theo dõi headers.
5. Assert B không được gọi nếu forbidden, hoặc không có token/cookie nếu explicitly allowed public CDN.

Đừng chỉ test filter unit với một URI duy nhất và suy ra redirect-safe.

### 23.5. Test Reactive cancellation

Nếu WebClient subscription bị cancel sau khi A trả redirect nhưng trước khi B được gọi, phải bảo đảm:

- Không có orphan request từ một `subscribe()` rời.
- Body/connection resources của A được release.
- Không có secret được chuyển tới B sau cancellation.
- In-flight permits và tracing/context được xử lý đúng.
- Outcome của POST đã gửi vẫn được lưu là unknown nếu provider có thể đã xử lý.

`StepVerifier` có thể xác minh error signal/cancellation ở mức reactive pipeline, nhưng wire server counters mới xác nhận actual HTTP requests.

## 24. Kiểm thử HTTP redirect kết hợp retry và circuit breaker

### 24.1. Tách budgets

```text
maxRedirectHopsPerAttempt = 3
maxAttemptsPerOperation    = 2
overallOperationDeadline   = 5s
maxTokenRefreshes           = 1
```

Các giá trị minh họa. Không đặt `maxRedirect=3` rồi quên retry có thể tạo thêm 3 hops mỗi attempt, và proxy/gateway cũng có thể tự retry. Với HTTP client có auto redirect disabled, mỗi hop do application tạo phải được tính vào budget tổng.

### 24.2. Không retry security failure

| Failure | Retry? |
| --- | --- |
| Redirect tới unapproved origin | **Không** |
| HTTPS downgrade | **Không** |
| TLS hostname mismatch | **Không** |
| Redirect loop/hop limit | **Không mù**; yêu cầu provider/config fix |
| 401 token expired | Có thể refresh một lần đúng audience |
| 403 insufficient scope | Không tự nâng quyền |
| HTTP 429 | Có điều kiện sau Retry-After/quota |
| HTTP 503 | Có điều kiện, budget/jitter |
| Connect timeout của GET | Có điều kiện, giới hạn attempts/deadline |
| POST outcome unknown | Chỉ same idempotency key/status lookup theo contract |
| Invalid JSON sau 200 | Không auto retry tùy tiện |

### 24.3. Circuit breaker không chặn mọi dạng secret leak

Một breaker có thể open sau nhiều failures; đó chỉ là admission control. Nó không tự thực hiện origin validation, không xóa Authorization và không kiểm DNS rebinding. Security policy phải được đánh giá **trước mỗi outbound hop** kể cả breaker đang half-open.

### 24.4. Test một retry sau redirect không phá policy

Fixture:

```text
Logical GET:
  A /resource -> 302 Location=/resource-v2
  A /resource-v2 -> 503
  retry attempt #2:
  A /resource -> 302 Location=/resource-v2
  A /resource-v2 -> 200

Expected:
  logical operation success
  exact 4 HTTP network requests to A
  0 to unauthorized B
  max hops/retries/deadline respected
  no cross-origin credentials
```

Nếu retry chỉ bọc final hop thay vì whole operation, count có thể khác; test phải quy định rõ retry placement. Quan trọng là **không reset origin/credential checks** khi retry.

## 25. Redirect loops, malformed Location và resource limits

### 25.1. Vòng lặp tự trỏ

```text
A /a -> 302 Location=/b
A /b -> 302 Location=/a
```

Test:

- Loop detection với visited URLs hoặc hop limit.
- Không infinite recursion, không vượt max attempts.
- Không leak body/response streams khi mỗi hop bị reject.
- Error là `REDIRECT_LOOP`/`HOP_LIMIT`, không giả 404 hoặc empty result.
- Metrics không gắn full dynamic Location làm label.

### 25.2. Trạng thái 3xx khác nhau

Không phải mọi 3xx đều là redirect tự follow. Ví dụ `304 Not Modified` có semantics cache validation, không có Location mới cho client follow; `300 Multiple Choices` không có automatic target đơn nghĩa; `305 Use Proxy` đã deprecated. Code không nên xem mọi status 300–399 là redirect tới Location. Chỉ các statuses được contract/policy hỗ trợ.

### 25.3. Location lỗi cú pháp hoặc quá dài

```text
Location: <empty>
Location: /valid%ZZ
Location: [giant 1MB string]
Location: data:text/plain,secret
Location: file:///etc/passwd
```

Test:

- Invalid URI escape → typed policy error, không network.
- Unsupported scheme (file, data, ftp, gopher, javascript...) → reject.
- Response header size limits và body/URL length budget ở connector/gateway.
- Không log nguyên giá trị Location khi chứa secrets.
- Không để regex/path normalization trên chuỗi quá dài gây CPU spike.

### 25.4. Dấu cách, newline và header injection

`Location` có control characters/CRLF có thể bị HTTP parser từ chối hoặc normalize tùy library. Kiểm thử parser/proxy boundary không nhận control characters tùy ý và không cho chúng tạo header mới. Không tự concatenate Location vào raw HTTP headers bằng string builder. **Test nên gửi bytes độc hại qua isolated HTTP fixture**, không đưa real infrastructure vào fuzzing thử nghiệm.

### 25.5. Duplicate Location headers

```http
HTTP/1.1 302 Found
Location: /safe
Location: https://evil.example.test/collect
```

Different parsers/frameworks có thể chọn first/last hoặc reject. Security policy nên xác định **exactly one valid Location** đối với redirect được follow, hoặc dùng API parser theo documented behavior và test sự mơ hồ. Không để security layer kiểm `/safe` nhưng transport follow `evil.example.test`.

### 25.6. Case, punycode và path ambiguity

Test mixed-case hostname/default ports, IDN/punycode, trailing-dot names, percent-encoding, dot segments, encoded slashes, leading backslashes và URL parser differential. Không dùng regex prefix/suffix thay URI parser và allowlisted **canonical origins**; với URL từ provider không đáng tin, policy có thể reject ambiguous variants thay vì tự sửa.

## 26. Credential forwarding qua HTTP proxies, redirectors và gateways

### 26.1. Ai là origin, ai là hop trung gian?

```text
OrderService
   -> Egress proxy
      -> CDN redirector
         -> API origin
```

Không phải mọi hop đều nằm trong `HttpClient.Redirect`: DNS, proxy, gateway và service mesh có thể làm internal retries/redirects riêng. Kiểm thử application client không chứng minh proxy/gateway forwarding rules an toàn trong mọi trường hợp; cần integration tests ở egress hoặc gateway staging.

### 26.2. Proxy CONNECT có hai loại headers

```http
CONNECT api.partner.example:443 HTTP/1.1
Host: api.partner.example:443
Proxy-Authorization: Basic fake-proxy-credential
```

Sau khi tunnel được thiết lập, origin request dùng `Authorization` dành cho origin bên trong TLS. Proxy authentication không phải HTTP Bearer auth của application. Capture headers đúng hop; nếu proxy tunnel/chứng chỉ không đáp ứng thiết kế, fail closed.

### 26.3. Gateway biến 3xx thành 200?

Một gateway có thể tự follow redirect rồi trả 200 cho app; application chỉ thấy final URL/gateway. Nếu gateway làm việc thay client:

- Gateway phải enforce destination allowlist và credential stripping.
- Logs/traces của gateway có thể kiểm thử với fake token/canary marker.
- 307/308 POST body replay phải có policy.
- Không cho gateway follow URL nội bộ/metadata tùy ý.
- Ràng buộc retry, timeout và redirect budgets qua các tầng.

### 26.4. Egress deny test

Một integration test có thể cố gửi redirect tới một endpoint **test-only nội bộ bị deny** bởi network policy. Expected failure trước kết nối thành công; không cần gọi thật metadata/cloud IP. Với DNS rebinding, dùng resolver/proxy test double có thể trả các địa chỉ khác nhau và xác minh enforcement ở **connection destination**.

## 27. Xác thực yêu cầu truy cập trong HTTP client không thay authorization nghiệp vụ

### 27.1. Token hợp lệ nhưng user không được xem resource

Một Bearer token có thể hợp lệ cho API nhưng tenant/user không có quyền xem `ord-104`. Test auth boundary phải phân biệt:

- Authentication: request có credential hợp lệ và audience/scope đúng.
- Authorization: caller hiện tại có quyền operation/resource.
- Data isolation: response có đúng tenant/resource đã yêu cầu.

Không chỉ nhận HTTP 200 và kết luận “security test PASS”. Kiểm tra tenant mismatch, wrong order ID, response mapping và caching isolation trong business adapter.

### 27.2. Redirect cross-tenant không được gắn context tự do

Nếu `Location` đưa tới `/tenants/tenant-B/orders/ord-104`, cùng origin nhưng sai tenant path, policy phải reject hoặc reauthorize theo trusted context. Không lấy tenant ID từ redirect response làm permission mới. Nếu client dùng `X-Tenant-ID`, chỉ lấy từ authenticated context và không copy cho cross-origin.

### 27.3. Token refresh và cache key phải partition theo audience

Một token cache chỉ keyed bằng `username` có thể trả token của `payments-api` cho `orders-api` nếu audience/scope khác. Test concurrent requests cho hai origins/audiences:

```text
orders-api -> token aud=orders-api
payments-api -> token aud=payments-api
unexpected redirect orders -> payments:
  reject, do not use either token automatically
```

Không thiết kế một credential cache key chỉ theo current host từ arbitrary Location; service alias được approve mới quyết định credential identity.

## 28. Rate limit, secrets và test metrics/logs

### 28.1. Đếm redirect hops riêng với logical operations

Ví dụ metrics taxonomy:

```text
integration.http.redirects.total{
  client="orders-read",
  status="302",
  result="blocked",
  reason="unapproved_origin"
}

integration.http.auth.refresh.total{
  provider="orders-api",
  outcome="success"
}

integration.http.sensitive_header_policy.total{
  client="cdn-public",
  outcome="stripped"
}
```

Đây là **tên gợi ý**; không tạo label `location=raw_url`, `token=...`, `tenantId=...` hoặc `idempotencyKey=...`. Counters giúp thấy policy violations mà không thu thập sensitive payload.

### 28.2. Test redaction với fake canary markers

Chỉ dùng test values:

```text
fake-bearer-marker-DO-NOT-USE
fake-cookie-marker-DO-NOT-USE
fake-query-marker-DO-NOT-USE
fake-body-marker-DO-NOT-USE
```

Trong test, capture logs/trace attributes/metrics exposition:

- Không có một trong các markers.
- Có `redirect_blocked` và một reason code fixed.
- Có số hop và source alias nếu cần.
- Không có raw Location chứa query.
- Không có Authorization/Cookie/Proxy-Authorization trong error message.

Chú ý một số test assertion failures có thể tự in toàn bộ `RecordedRequest`, trong đó chứa fake secret; đối với credentials thật, tuyệt đối không dùng capture/assert trên raw secret trong shared CI logs.

### 28.3. Một lần bị chặn là một security event, không phải provider 503

Nếu client dừng vì redirect target nguy hiểm, đây là **policy rejection**, không phải proof rằng provider down. Không tự retry liên tục và tạo alarm giả theo 503. Gắn error class `REDIRECT_POLICY_VIOLATION`, correlation an toàn và security alert phù hợp với mức độ impact.

### 28.4. Đo latency nhưng không giữ body quá lâu

Khi mock server cố tình trả 302 với body rất lớn, client cần close/discard có giới hạn và không tạo connection leak. Không dùng debug-body logging hoặc `BodyHandlers.ofString()` không giới hạn chỉ để quan sát Location/status. Với manual client, ưu tiên xử lý 3xx dựa trên status/headers và bounded response disposal.

## 29. HTTP Interfaces, OpenFeign và declarative client không miễn kiểm thử redirect

### 29.1. Proxy interface không quyết định transport

Một Spring HTTP Interface:

```java
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;

@HttpExchange("/v1/orders")
public interface OrderPartnerApi {
    @GetExchange("/{id}")
    ExternalOrderDto findById(String id);
}
```

Có thể được dựng bằng `HttpServiceProxyFactory` với `RestClientAdapter` hoặc `WebClientAdapter`. Redirect/cookie/authenticator/proxy policy vẫn thuộc underlying RestClient/WebClient/connector. Kiểm thử chỉ mock `OrderPartnerApi` không thấy redirect leak; cần tạo **proxy thật** và chỉ thay downstream network bằng mock server.

### 29.2. Declarative interface có thể che mất status 302

Nếu interface return `ExternalOrderDto`, bạn có thể chỉ thấy deserialize failure khi origin trả 302 body rỗng; hoặc transport tự follow rồi trả DTO 200 mà không lộ redirect hops ở application layer. Test phải capture server-side A/B requests, verify `Location` policy, và định nghĩa error mapping riêng cho 3xx không được hỗ trợ.

### 29.3. OpenFeign phụ thuộc HTTP client backend

Spring Cloud OpenFeign có thể dùng nhiều backends/encoders/decoders/interceptors tùy dependency và config; mỗi backend có redirect defaults, retries, proxy/TLS behavior khác nhau. Không bảo đảm Feign tự strip custom auth headers khi cross-origin.

```java
// Concept: RequestInterceptor gắn Bearer token vào Feign request.
@Bean
feign.RequestInterceptor partnerTokenInterceptor(
        TokenProvider tokens) {
    return template -> {
        // Policy phải gắn với approved client/service identity,
        // không lấy token theo arbitrary redirect Location.
        template.header(
                "Authorization",
                "Bearer " + tokens.forAudience("orders-api"));
    };
}
```

Với ví dụ, `TokenProvider` là abstraction giả định, không phải loại Spring chuẩn. Cần tránh một global interceptor được reuse cho nhiều audiences hoặc Feign clients. Một redirect có thể được xử lý **dưới tầng interceptor** nên test effective headers tại B, không suy from Feign RequestTemplate ban đầu.

### 29.4. Test factory và dependency drift

Trong CI, có thể test một matrix cho những HTTP backends thực sự được hỗ trợ:

```text
Spring RestClient + JDK request factory
Spring RestClient + Apache HC5 request factory
Spring WebClient + Reactor Netty connector
OkHttp direct client
OpenFeign + configured transport
Spring HTTP Interface + configured adapter
```

Không cần thử tất cả nếu sản phẩm chỉ dùng hai backends; nhưng khi đổi `spring-boot-starter`, JDK, Reactor Netty, Apache HC5 hoặc Feign backend, **chạy lại redirect/auth tests trên client thật**. Tests ở proxy interface level và lower transport level là bổ sung, không thay thế nhau.

### 29.5. OAuth client filter đi kèm route

Với Spring Security OAuth2 `ServerOAuth2AuthorizedClientExchangeFilterFunction` hoặc các filter tương tự, việc lựa chọn authorized client registration và user/token context là một phần policy. Test rằng redirect/manual follow không làm filter lấy token của user khác, reuse token của origin A cho B hoặc tự nâng scope. Không gửi bearer token bằng cách copy incoming user Authorization header vào mọi outgoing URI.

## 30. Chiến lược kiểm thử nhiều tầng: từ policy tới mạng thật

### 30.1. Unit tests — nhanh, deterministic

Test các hàm thuần:

- `WebOrigin.from` trả đúng scheme/host/effective port.
- `RedirectPolicy.resolveNext` xử lý relative/absolute/scheme-relative/invalid URI.
- Source/target origin và route method allowlist.
- Max hops, loop detection và status allowlist.
- Header allowlist và credential audience mapping.
- Retry/auth refresh budgets.
- Security exception classification.

**Giới hạn:** unit tests chưa xác nhận HTTP connector có auto-follow và interceptors có tái thêm headers hay không.

### 30.2. Connector integration tests — loopback HTTP

Chạy một hoặc hai MockWebServer/WireMock:

- Server A trả 3xx/401/403/200.
- Server B ghi requests.
- Tạo client bằng **production factory/configuration** và fake credentials.
- Assert exact request count, destination, method, headers, body, cookies, auth challenges.
- Test timeout và cancel/close response resources.
- Không có external internet requests, vì mocks chạy loopback.

**Giới hạn:** HTTP loopback chưa chứng minh TLS/mTLS/proxy/egress enforcement trên deployment.

### 30.3. TLS/proxy tests — môi trường cô lập

Chạy HTTPS server với test certificate/CA và optional mTLS, cùng loopback HTTP proxy:

- TLS hostname mismatch và invalid certificate.
- Redirect HTTPS→HTTP bị chặn.
- Proxy 407 và separation `Proxy-Authorization`/`Authorization`.
- CONNECT/mTLS identity selection.
- Egress allowlist/deny network policy.

Chỉ dùng fake secrets; test không tắt TLS checks ở production code.

### 30.4. Contract tests — provider sandbox

Khi provider có staging/sandbox:

- Redirect nào documented? Status 301/302/303/307/308?
- Token audience/scope/realm xử lý thế nào?
- API gửi Location có absolute URL/CDN không?
- 401/403/429/503 policies và response headers.
- Cookie/Set-Cookie semantics.
- Idempotency key khi POST bị redirect/retry.

Không dùng production credentials hay chạy destructive payment/charge tests trên production. Nếu provider không có sandbox, dùng contract fixtures và ghi giới hạn của coverage.

### 30.5. CI security regression gate

Một pipeline hợp lý:

```text
compile / static analysis
   -> RedirectPolicy unit tests
   -> HTTP connector A/B mock tests
   -> Auth challenge + cookie scope tests
   -> POST 307/308 body leakage tests
   -> TLS/proxy/egress integration tests (separate suite)
   -> Contract/sandbox tests (where authorized)
   -> Review exceptions and runtime configuration
```

Thất bại nghiêm trọng nên làm CI fail:

- Một request tới unapproved server B.
- Một sensitive header/body marker xuất hiện ở B.
- HTTPS→HTTP được follow.
- Infinite 401/redirect loop.
- 403 kích hoạt unauthorized privilege escalation.
- Redirect/cross-origin test bị tắt hoặc mock sai transport.

### 30.6. Fuzzing URI có giới hạn

Fuzz `Location` ở unit tests với:

- Unicode/IDN/punycode.
- Invalid percent encodings.
- Dot segments và encoded slashes.
- Embedded @, #, ?, \ và newline/control chars.
- Duplicate Location headers.
- Extremely long paths/query.
- IPv4/IPv6 variations.

Giới hạn input size/time để tránh test DoS, chạy trong isolated container/JVM. Security policy nên reject ambiguous URIs thay vì cố normalize mọi chuỗi thành destination có thể gọi.

### 30.7. Test environment và production khác nhau phải được ghi nhận

Nếu tests dùng test-only HTTP loopback, còn production HTTPS+mTLS, một số behaviors không được bao phủ. Phải chỉ rõ:

```text
Unit URI policy:               PASS
Loopback redirect no-follow:   PASS
Proxy authorization:           NOT TESTED (separate suite)
TLS/mTLS hostname verification: NOT TESTED (separate suite)
Egress DNS rebinding defense:  NOT TESTED (network policy suite)
```

Đừng gắn một nhãn chung “redirect security tests PASSED” nếu các lớp trọng yếu chưa được test.

### 30.8. Test artifact không được chứa secret thật

Không commit real tokens, .p12/.jks private keys production, JWTs còn hiệu lực hoặc captured production HTTP traces vào repo. Dùng certificates/test keys được tạo riêng và secrets giả không có quyền. Nếu test cần integration credentials thật trong sandbox, lấy từ secrets manager/CI vault, scope thấp, rotate, mask logs và khóa egress destinations.

## 31. Hai mươi lăm phản mẫu và cách sửa

### 31.1. Chỉ assert final HTTP 200

**Sai:** Test PASS dù token đã gửi tới B và client cuối cùng nhận 200.  
**Sửa:** Capture mọi hop bằng A/B mock servers, assert no unauthorized requests, headers/body không lộ.

### 31.2. Coi same parent domain là same origin

**Sai:** `api.example.test` và `files.example.test` cùng organization nên được copy Authorization.  
**Sửa:** So exact scheme/host/effective port, token audience và contract; mỗi service có credential policy riêng.

### 31.3. So hostname bằng `startsWith`

**Sai:** `https://api.example.test.evil.test` được duyệt vì có prefix `https://api.example.test`.  
**Sửa:** URI parser + approved origin exact-match; reject userinfo và ambiguous authorities.

### 31.4. Copy toàn bộ headers rồi xóa Authorization

**Sai:** B vẫn nhận Cookie, X-API-Key, X-Tenant-ID, baggage hoặc presigned Referer.  
**Sửa:** Tạo request mới với **header allowlist**, không clone cả request.

### 31.5. Tin HTTP client auto-strip mọi custom headers

**Sai:** Auto redirect engine có thể xử lý Authorization nhưng bỏ qua vendor-specific `X-API-Key`.  
**Sửa:** Test effective wire request ở B; mặc định disable auto-follow cho authenticated API.

### 31.6. Tự follow mọi 3xx

**Sai:** 304 và 300 bị coi như có Location để gọi.  
**Sửa:** Status allowlist 301/302/303/307/308 theo contract; 304 có caching semantics riêng.

### 31.7. Coi 307/308 giống 302 GET

**Sai:** POST body bị replay với method giữ nguyên đến host khác.  
**Sửa:** Test method/body theo từng status; với side effects không follow trừ exact documented route/idempotency.

### 31.8. Chỉ test GET, bỏ POST/PUT/PATCH

**Sai:** Hệ thống đọc GET an toàn nhưng upload/payment POST body rò.  
**Sửa:** Có test POST 307/308 replayable và one-shot streams; assert B body absent và no duplicate business effect.

### 31.9. Để auto-follow ở transport rồi policy check sau

**Sai:** Application nhận 200 sau redirects, không bao giờ thấy Location nguy hiểm.  
**Sửa:** Cấu hình `followRedirects(NEVER)`/equivalent ở underlying connector, test wire.

### 31.10. Dựa vào HSTS của browser để bảo vệ Java client

**Sai:** Tưởng Java tự nâng mọi HTTP redirect thành HTTPS.  
**Sửa:** Enforce HTTPS-only initial URL và redirect target, TLS validation và egress policy.

### 31.11. Trust-all certificates trong integration tests rồi copy production

**Sai:** `TrustManager` không xác minh peer, test redirect/mTLS “pass” giả.  
**Sửa:** Tạo test CA/cert SAN đúng, dùng test trust store riêng, assert wrong-hostname failure.

### 31.12. Dùng toàn cục một Authenticator cho mọi hosts

**Sai:** 401 ở host mới làm client gửi Basic/Bearer credentials của origin cũ.  
**Sửa:** Credential source theo exact service alias/audience; no global cross-origin authenticator, test challenges.

### 31.13. 401 refresh vô hạn

**Sai:** Server trả 401 tiếp, client refresh rồi retry mãi.  
**Sửa:** Một refresh attempt theo policy, typed auth failure nếu vẫn 401; concurrency single-flight.

### 31.14. Coi 403 là hết hạn token

**Sai:** Tự đổi scope/tenant/credential rộng hơn để bypass.  
**Sửa:** Phân biệt forbidden vs expired, không escalation; test 403 không refresh.

### 31.15. Dùng `Proxy-Authorization` như `Authorization` của origin

**Sai:** Proxy credentials bị gửi tới origin hoặc origin token bị đưa vào proxy challenge.  
**Sửa:** Test proxy 407/CONNECT trên đúng hop, segregate authenticator/config.

### 31.16. Cookie jar chia sẻ giữa tenants

**Sai:** Session cookie của tenant-A được reuse cho tenant-B cùng hostname.  
**Sửa:** Disable cookies cho Bearer API hoặc partition jar theo principal/tenant/session scope.

### 31.17. Same-origin path nào cũng được phép

**Sai:** Redirect từ GET order sang `/admin/export` vẫn gắn credential rộng.  
**Sửa:** Route/method/status allowlist theo contract, không chỉ origin equality.

### 31.18. Không giới hạn hops/retries/refresh attempts

**Sai:** 302 loop, retry và 401 refresh lồng nhau tạo hàng trăm requests.  
**Sửa:** Bounded hop count, visited set, overall deadline, retry budget và auth-refresh budget.

### 31.19. Dựa vào một DNS lookup trước khi connect

**Sai:** URI validation resolve ra public IP; client resolve lần hai tới private IP do DNS rebinding.  
**Sửa:** Egress/proxy/connect-layer enforcement, exact approved destinations và tests network-level.

### 31.20. Redirect tới metadata service thật trong test

**Sai:** Dùng live `169.254.169.254` hoặc nội bộ production làm target để xác minh chặn.  
**Sửa:** Loopback mock + deny rules/isolated egress fixture; không thực hiện request tới sensitive internal endpoints.

### 31.21. Dùng `MockRestServiceServer` để tuyên bố đã test TLS/redirect transport

**Sai:** Mock layer không thực hiện real socket/proxy/HTTP follow semantics.  
**Sửa:** Bổ sung MockWebServer/WireMock trên transport production và separate TLS/proxy suite.

### 31.22. Log full redirect Location

**Sai:** Location là signed URL chứa query token; audit log thành nơi rò secrets.  
**Sửa:** Log safe reason code, approved alias/host class và redacted target, không raw query.

### 31.23. Client A gắn bearer vào CDN B dù code không copy header

**Sai:** Shared RestClient/WebClient/Feign interceptor tái thêm token ở hop mới.  
**Sửa:** Separate credential-scoped clients, check destination per hop, assert effective wire headers.

### 31.24. HTTP 200 sau login redirect được coi là API success

**Sai:** 302 tới SSO HTML, cuối cùng 200 text/html; JSON decoder có thể lỗi bị nuốt hoặc trả empty.  
**Sửa:** Disable unexpected redirects, check media type/schema/error envelope và classify auth misconfiguration.

### 31.25. Retry redirect security failure bằng key mới

**Sai:** POST bị block vì unsafe target, layer retry tự gửi lại với idempotency key mới.  
**Sửa:** Không retry policy violations; với outcome unknown, stable logical operation key + status lookup/reconciliation.

## 32. Bài tập tình huống kèm hướng giải

### A — Provider trả 302 tới domain gần giống

`Location: https://api.partner.example.attacker.test/collect`. Một validator chỉ dùng `startsWith("https://api.partner.example")`.

**Đáp án:** Host thực là `api.partner.example.attacker.test`; dùng parsed URI và exact origin equality, không prefix string. Test không có request đến B và không có Bearer token nào bị forward.

### B — Cùng host nhưng khác port

Nguồn `https://api.partner.example:443`, đích `https://api.partner.example:8443`.

**Đáp án:** Khác origin; reject trừ khi port 8443 được approved **rõ ràng**, kèm TLS và credential policy riêng. Test đổi port qua mock server B.

### C — HTTP downgrade

`https://api.partner.example/x` trả `Location: http://api.partner.example/y`.

**Đáp án:** Reject trước request mới. Không dựa vào HSTS/browser. Test B HTTP server request count=0, error `HTTPS_DOWNGRADE` và không log token.

### D — API key vẫn rò dù Authorization bị xóa

Một redirect implementation xóa Authorization nhưng copy `X-API-Key`.

**Đáp án:** Header blacklist không đủ. Dùng request builder mới chỉ với allowed headers, credential-scoped destination clients; test cả `Authorization`, `X-API-Key`, `Cookie`, `X-Auth-Token` và body.

### E — POST 307 đến CDN

Payment POST có JSON body với amount/customer; server trả 307 tới CDN khác origin.

**Đáp án:** 307 giữ method/body, không tự follow. Test sender A nhận 1 POST, B nhận 0 requests; nếu provider contract yêu cầu transfer, cần exact allowlist, body replay policy, stable idempotency key và no sensitive forwarding.

### F — POST 302 tự đổi GET

Một client đổi POST sang GET khi follow 302; một client khác giữ method.

**Đáp án:** Không dựa vào behavior không thống nhất của libraries. Với operation có side effects, disable auto-follow hoặc có policy theo redirect status/method, test trên exact backend.

### G — 303 sau khi tạo async operation

Provider trả 303 sang `/operations/R7`.

**Đáp án:** Nếu documented, follow bằng GET và không resend POST body; kiểm status body/schema, auth origin, max hops. Nếu response chỉ accepted/pending, không đánh dấu final success trước khi status hoàn tất.

### H — Redirect loop

`/a → /b → /a`. JDK client manual loop không có counter.

**Đáp án:** Đặt visited URI set + max hops + overall deadline; test bounded request count, typed loop failure, resources closed và không retry liên tục.

### I — 401 hai lần

Service refresh token và retry không giới hạn cho cùng order GET.

**Đáp án:** Retry refresh tối đa 1 lần theo policy, đúng audience/scope; nếu vẫn 401 thì fail auth. Unit test fake TokenProvider refresh count=1, wire requests count=2.

### J — 403 và nâng quyền

API trả 403, client tự thử token của admin service account.

**Đáp án:** Không privilege escalation. 403 thường không phải expired token; fail forbidden và tạo security audit. Test refresh/admin-token provider không được gọi.

### K — Proxy 407

Client gửi origin Bearer token vào `Proxy-Authorization` để vượt challenge.

**Đáp án:** Sai credential scope. Mock HTTP proxy riêng, assert proxy nhận fake proxy credential, origin nhận token dành riêng origin nếu được phép; 401/407 xử lý hai luồng khác nhau.

### L — Cookie rộng theo domain

Cookie `Domain=.partner.example` được gửi tới `cdn.partner.example` dù source là `api.partner.example`.

**Đáp án:** Cookie scope có thể hợp lệ về kỹ thuật nhưng vi phạm privacy; dùng no cookie jar hoặc partition/scope hẹp. Test Set-Cookie và redirect with cookie jar, không chỉ Bearer headers.

### M — Token cache keyed theo username

User gọi `orders-api` và `payments-api`, cache trả cùng token dù audiences khác nhau.

**Đáp án:** Key theo principal+resource registration/audience/scope/tenant theo security model; test two origins và refresh concurrency. Không lấy audience từ arbitrary Location.

### N — Certificate hợp lệ ở host lạ

Redirect B có HTTPS cert hợp lệ; developer nghĩ an toàn để gửi token.

**Đáp án:** TLS xác thực B nhưng không cho phép B nhận orders token. Origin/service policy vẫn phải reject; test B cert valid nhưng request không tới B.

### O — Test tắt TLS verification cho tiện

Trong test mTLS, developer cấu hình TrustAll và NoopHostnameVerifier rồi dùng chung factory production.

**Đáp án:** Đây là security regression. Dùng test CA, SAN đúng, separate trust store, test hostname mismatch fail. Kiểm CI rằng production profile không có TrustAll.

### P — Location chứa userinfo

`Location: https://api.partner.example@evil.test/path`.

**Đáp án:** URL host thực là evil.test; reject userinfo/foreign origin. Không so substring `api.partner.example` để allow.

### Q — Scheme-relative URL

`Location: //evil.test/collect`, source `https://api.partner.example`.

**Đáp án:** URI.resolve thành `https://evil.test/collect`, khác origin. Reject và assert B không nhận secret.

### R — Redirect tới cloud metadata

Provider trả `Location: http://169.254.169.254/latest/meta-data/`.

**Đáp án:** Reject scheme/origin, egress policy chặn link-local/metadata IP. Không chạy test thật tới metadata endpoint; dùng loopback mock + network policy harness.

### S — Public DNS trước, private DNS sau

Ứng dụng tự resolve hostname để kiểm IP public rồi HTTP connector resolve lần hai tới private IP.

**Đáp án:** DNS rebinding/TOCTOU; enforce at connect/egress layer hoặc controlled resolver/proxy, exact destinations. Unit URI tests không chứng minh safe DNS behavior.

### T — RestClient test PASS nhưng production lộ token

Test dùng `MockRestServiceServer`, production dùng Apache HC5 auto-follow và application interceptor gắn API key.

**Đáp án:** Test chưa chạy real connector. Dùng MockWebServer/WireMock trên production request factory, kiểm B nhận requests/header; cần cả policy unit và connector integration tests.

### U — WebClient filter tái thêm token

Code manual redirect tạo request B không có Authorization nhưng global WebClient filter tự thêm token A.

**Đáp án:** Tách authenticated service client và public CDN client; filter kiểm approved audience/origin, kiểm wire headers trên B. Unit test request builder chưa đủ.

### V — 307 với one-shot streaming upload

HTTP client không replay được request body nên redirect tự fail.

**Đáp án:** Fail do stream không replay không chứng minh security policy đúng; test cả payload replayable và non-replayable, đảm bảo policy reject B trước network, resource stream đóng đúng.

### W — Response cuối 200 HTML login

API ban đầu 302 sang SSO, SSO trả 200 text/html. Caller nghĩ order GET thành công.

**Đáp án:** Disable unexpected redirect và validate success media/body contract. Không coi final status 200 là đủ; test login host không nhận Bearer và typed auth/contract error.

### X — Referer chứa signed URL

Application thêm Referer nguyên URL nguồn `?signature=fake-secret` tới CDN.

**Đáp án:** Không propagate signed query, dùng header allowlist; capture B request headers và log/trace để assert marker không xuất hiện.

### Y — Mọi proxy retries đều bị bỏ qua trong test

App đếm một POST, proxy tự retry thêm hai lần, provider tạo nhiều reservations.

**Đáp án:** Kiểm tại origin/gateway request counts, idempotency keys, retry policy tầng app/proxy/client; logical operation khác HTTP attempts. Không dựa một timer ngoài cùng.

### Z — Redirect security failure bị map thành empty list

Một pagination GET bị chuyển sang host lạ, adapter catch exception và return `List.of()`, sync báo completed.

**Đáp án:** Propagate typed security/contract error; giữ cursor/checkpoint, job PARTIAL/FAILED/RECONCILING phù hợp. Không biến failure thành terminal page condition.

### AA — Quên redaction trong test output

JUnit failure in raw RecordedRequest gồm fake token; sau đó team thay fixture bằng production token để debug.

**Đáp án:** Tuyệt đối không dùng production secrets trong test; test-only canary markers, structured assertions và redacted output. Rotate credential nếu đã lộ.

### AB — 301 được cache sau DNS/Location lỗi tạm

Một proxy/cache ghi nhớ redirect tới host không được phép; sau khi provider sửa, client vẫn dùng redirect cũ.

**Đáp án:** Kiểm cache layer/HTTP redirect policy, vô hiệu/hủy poisoned mapping và enforce origin policy **mỗi hop** kể cả cached redirects. Không coi lỗi đã hết vì server A giờ trả đúng.

### AC — “Dùng một chứng chỉ” đồng nghĩa một quyền truy cập

Client mTLS có một cert hợp lệ cho A và B, sau redirect B yêu cầu thêm Bearer scope khác.

**Đáp án:** mTLS peer/client identity không thay application authorization. Mỗi resource cần audience/scope policy; test B không tự nhận token A.

### AD — HTTP request cuối không leak, nhưng logs leak

Redirect bị chặn trước network, nhưng exception message chứa full `Location?token=...`.

**Đáp án:** Network test PASS chưa đủ. Test structured logs/trace/metrics không chứa fake canary marker; ghi fixed reason code và redacted destination alias.

## 33. Checklist hoàn thiện một HTTP client không rò thông tin qua redirect

### Redirect và URI

- [ ] Redirect policy được khai báo explicit theo endpoint/method/status, không dựa auto behavior vô tình.
- [ ] Underlying HTTP transport thật được cấu hình không auto-follow khi app cần xét Location.
- [ ] Có allowlist exact scheme/host/effective port, không dùng string prefix/suffix hoặc same-site làm security boundary.
- [ ] Chỉ HTTPS cho production endpoints chứa credential; reject HTTPS→HTTP downgrade.
- [ ] URI parser xử lý userinfo, fragments, scheme-relative URLs, invalid/oversized Location và duplicate Location.
- [ ] Có path/route constraints, không chỉ same-origin.
- [ ] Max hops, visited loop detection và overall deadline được enforce.
- [ ] Status 301/302/303/307/308 được test riêng; 304 không bị follow như redirect.
- [ ] Initial URL, mỗi Location và mỗi retry/hop đều phải qua policy.
- [ ] Egress/firewall/proxy/DNS connect policy ngăn SSRF, private/link-local/metadata destinations.
- [ ] URI/IDN/punycode/case/default port/IPv6/encoded path cases được test.
- [ ] Không coi URI.parse+normalize là đủ chống DNS rebinding.

### Credentials và authentication

- [ ] Bearer/Basic/API-key/cookie/proxy token scope được liệt kê và phân loại.
- [ ] Chỉ cấp credentials theo approved service alias/audience/scope và authenticated context.
- [ ] Không copy tất cả headers khi follow redirect; tạo request mới từ allowlist.
- [ ] Không forward custom auth headers hay body cho unapproved origin.
- [ ] Có separate client/token policy cho allowed CDN/public resource.
- [ ] Shared interceptors/filters không tái thêm token A cho destination B.
- [ ] `401` refresh có giới hạn, đúng audience; `403` không tự escalation.
- [ ] `407` proxy auth tách riêng với origin auth, có test proxy challenge/CONNECT.
- [ ] Cookie jar disabled nếu không cần; nếu cần phải có domain/path/tenant partition đúng.
- [ ] Cookie Set-Cookie trên 302 không tạo unintended shared state.
- [ ] Signed URLs/Referer/tracing baggage không làm lộ secrets qua redirects/logs.
- [ ] mTLS certificate/trust store/hostname verification đúng origin; không TrustAll.
- [ ] Không dùng auth token hay presigned URL làm metric labels.

### Side effects, retry và body

- [ ] POST/PUT/PATCH redirect disabled hoặc exact documented whitelist; không giả mọi 3xx giống nhau.
- [ ] 307/308 body replay được test với replayable và one-shot streams.
- [ ] Stable idempotency key cùng logical operation qua redirect/retry nếu provider hỗ trợ.
- [ ] HTTP timeout không được coi là bằng chứng provider chưa thực thi side effect.
- [ ] Retry security failures bị cấm; 429/503 theo deadline/quota policy.
- [ ] Auth refresh, redirect và retry budgets đều hữu hạn và dùng overall deadline.
- [ ] Response redirect/error bodies được đóng/giới hạn kích thước; không rò HTTP connections.
- [ ] Streaming cancellation không để orphan HTTP requests/callbacks.
- [ ] Một redirect bị chặn không bị đổi thành empty success/404/200.

### Kiểm thử

- [ ] Có policy unit tests về origin/port/scheme/Location/hops/status.
- [ ] Có hai mock servers A/B và assert B **zero requests** cho destinations bị cấm.
- [ ] Khi cross-origin được duyệt, B **không nhận** A Authorization/Cookie/X-API-Key/Proxy-Authorization/baggage/Referer.
- [ ] Test thực với JDK HttpClient, RestClient factory, WebClient connector hoặc OkHttp/Feign backend đang deploy.
- [ ] GET 301/302/303 và POST 307/308 đều có regression tests.
- [ ] Test 401 refresh một lần, 401 lần hai fail, 403 không refresh, proxy 407.
- [ ] Test cookie Domain/Secure/Path, Set-Cookie trên redirect và tenant isolation.
- [ ] Test malformed/duplicate/oversized Location và redirect loops.
- [ ] Test HTTPS→HTTP, TLS hostname mismatch và mTLS origin scope trên HTTPS fixture.
- [ ] Test DNS rebinding và egress deny ở network level khi threat model yêu cầu.
- [ ] Test retry với redirect và count mọi network attempts/hops.
- [ ] Test log/trace/metric redaction bằng fake canary markers.
- [ ] Test error/cancel path có connection/resource cleanup.
- [ ] Chỉ dùng synthetic/fake credentials và local/sandbox endpoints được phép.

### Production vận hành

- [ ] Có counters cho redirect followed/blocked, reason codes và auth refresh attempts.
- [ ] Metrics dùng low-cardinality labels, không chứa raw Location/URI queries.
- [ ] Security logs ghi source/target alias và fixed reason code thay vì raw credentials.
- [ ] Alerts khi redirect blocked tăng bất thường, 401 refresh storm hoặc cross-origin leaks.
- [ ] Có runbook để disable redirect/retry feature flag, rotate leaked credentials và revoke tokens.
- [ ] Khi sửa underlying HTTP library/proxy/backend, chạy lại wire-level redirect tests.
- [ ] Có owner phê duyệt cross-origin redirect exceptions và review định kỳ.
- [ ] Test/CI output, artifacts và TLS fixtures được quản lý theo secret-handling policy.

## 34. Lưu đồ quyết định trước khi follow redirect

```mermaid
flowchart TD
    A["HTTP response status 3xx"] --> B{"Status được contract hỗ trợ?"}
    B -- "Không" --> X["Không follow; typed protocol error"]
    B -- "Có" --> C{"Location đúng cấu trúc / bounded size?"}
    C -- "Không" --> Y["Reject: invalid redirect"]
    C -- "Có" --> D["Resolve URI theo current URL"]
    D --> E{"HTTPS, scheme/host/port approved?"}
    E -- "Không" --> Z["Reject: origin / downgrade policy"]
    E -- "Có" --> F{"Path/route/method cho phép?"}
    F -- "Không" --> W["Reject: route / method policy"]
    F -- "Có" --> G{"Loop, hop, deadline, retry budget còn?"}
    G -- "Không" --> V["Reject/defer: limits exceeded"]
    G -- "Có" --> H{"Destination khác origin?"}
    H -- "Có, explicitly allowed" --> I["Tạo request mới, KHÔNG copy secrets"]
    H -- "Không, same origin" --> J["Tạo request mới, auth scoped per hop"]
    I --> K{"Body replay/credentials đúng audience?"}
    J --> K
    K -- "Không" --> U["Reject: unsafe replay / auth scope"]
    K -- "Có" --> L["Egress/TLS connect-time policy"]
    L --> M{"Destination hợp lệ?"}
    M -- "Không" --> T["Reject: SSRF/TLS"]
    M -- "Có" --> N["Gửi hop mới, đo attempts, close body"]
    N --> O["Kiểm status, content type, response contract"]
```

**Không hiểu nhầm sơ đồ:** Với một client có **default redirect disabled**, chỉ đi vào flow khi business API contract cho phép. Khi B khác origin nhưng được duyệt, policy thường chuyển sang credential-scoped client khác (hoặc không auth đối với public CDN); không copy Bearer token. Check egress/connect là hàng rào phụ vì DNS/address có thể thay đổi sau URI parsing. `307/308` còn cần quyết định method/body replay trước khi gửi bất cứ byte nhạy cảm nào.

### 34.1. Câu hỏi code review

1. **Client có thể tự follow 301/302/303/307/308 ở tầng transport mà không qua policy không?**
2. **Cùng parent domain nhưng khác origin có bị từ chối hoặc được cấp credential riêng không?**
3. **Các custom headers, cookies, Basic/proxy credentials, Referer, signed query và request body được kiểm tra trên wire ở mọi hop chưa?**
4. **Khi 401/403/407, token refresh/Authenticator có đúng audience, giới hạn attempts và không gửi sai host không?**
5. **Nếu Location độc hại, test chứng minh không có request tới B và không có secret trong logs/metrics không?**
6. **Nếu POST nhận 307/308, request có bị replay với body/idempotency sai không?**
7. **TLS, DNS, proxy, egress, redirect loop và cancellation đã được kiểm thử ở tầng phù hợp chưa?**

## 35. Kết luận

**Kiểm thử redirect, xác thực và giới hạn gửi thông tin nhạy cảm** phải chứng minh rằng URL trong `Location` **không thể tự thay đổi trust boundary** của HTTP client. Một final response `200 OK` không chứng minh an toàn: token có thể đã rò qua intermediate hop, custom interceptor có thể đã thêm lại API key, cookie jar có thể đã phát session sang subdomain, hoặc POST `307/308` có thể đã gửi nguyên body tới host ngoài.

Để HTTP client Java/Spring đáng tin, cần cấu hình redirect **explicit** tại transport, áp allowlist exact scheme/host/port/path/method cho từng hop, bắt đầu bằng HTTPS, bảo vệ token theo audience và **không copy nhạy cảm giữa origins**. Đồng thời phải phân biệt `401` (authentication), `403` (authorization) và `407` (proxy authentication); giới hạn refresh/retry/hops và không mặc định retry security failure. Với side-effecting requests, cần idempotency/status reconciliation vì HTTP timeout không có nghĩa provider chưa xử lý.

Một bộ test tối thiểu có **policy unit tests + server A/B wire-level tests + TLS/proxy/egress suites**. Với MockWebServer/WireMock, cần assert từng hop, method, body và effective headers; khi redirect bị cấm, B phải có **zero requests**. Với redirect cross-origin được phê duyệt như public CDN, B không được nhận credential của A. Kiểm thử phải chạy trên **đúng JDK HttpClient, Apache HC5/RestClient, Reactor Netty/WebClient, OkHttp hoặc Feign backend mà production sử dụng**, không chỉ mock một interface.

**Nguyên tắc cuối:** Đừng tin default redirect behavior, đừng tin hostname prefix hoặc sự hiện diện của HTTPS để cấp quyền; **chỉ gửi credential và dữ liệu nhạy cảm tới đúng destination được phê duyệt, và kiểm chứng bằng request thực nhận ở từng hop**. Một redirect bị chặn, được ghi nhận bằng reason code an toàn, tốt hơn một 200 thành công nhưng đã tiết lộ dữ liệu mà hệ thống không thể thu hồi.
