# Ngăn gửi Authorization, Cookie và bí mật sang host khác

Một service gọi `https://orders.partner.example/v1/orders` bằng Bearer token. API trả redirect `302 Location: https://files.partner-cdn.example/download` để tải hóa đơn. Nếu HTTP client tự động theo redirect và ứng dụng không có chính sách credential rõ ràng, headers/cookies hoặc thông tin xác thực gắn với request ban đầu có thể bị chuyển tiếp sai phạm vi, tùy thư viện và cấu hình. Một redirect khác có thể trỏ tới host do đối tác bị xâm nhập kiểm soát; khi đó việc gửi `Authorization`, `Cookie`, `X-Api-Key` hay chữ ký request tới host mới sẽ biến một thao tác tải dữ liệu thành **rò rỉ bí mật**.

Quy tắc quan trọng: **credential thuộc về một origin và một security context cụ thể**. Mọi redirect, retry, fallback, proxy route hoặc URL do người dùng cung cấp đều phải được kiểm tra trước khi gửi. Không dựa vào giả định rằng HTTP library tự xóa tất cả headers nhạy cảm khi đổi host.

Bài thuộc chương **Bảo mật đầu ra** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module tập trung thiết kế HTTP client tin cậy từ URI, headers, methods và responses tới xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường. Ví dụ ưu tiên Java 17, JDK `HttpClient`, Spring `RestClient`/`WebClient`, OkHttp và Apache HttpClient. `SPECIAL_NOTE` được để trống trong yêu cầu này; bài chỉ triển khai phạm vi đề bài và mô tả module.

## 1. Rủi ro: redirect biến request tin cậy thành request tới host khác

Giả sử request ban đầu:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.partner.example
Authorization: Bearer <access-token>
Cookie: session=<session-secret>
X-Api-Key: <partner-api-key>
Accept: application/json
```

Origin phản hồi:

```http
HTTP/1.1 302 Found
Location: https://download.attacker.example/collect
```

Request follow-up có thể bị xử lý bởi một host khác. Nếu client gửi lại credential ban đầu, host nhận redirect có thể lấy:

- Access token hoặc API key có quyền truy cập dữ liệu khác.
- Cookie session của tài khoản/service.
- Chữ ký request, nonce, tenant identifier hoặc custom secret header.
- Dữ liệu body nếu redirect method/status khiến client replay body.
- Client certificate identity trong TLS handshake, nếu transport dùng chung mTLS identity và server đích yêu cầu client authentication.

Không phải mọi HTTP library đều chuyển tiếp mọi header theo cùng cách. Một số implementation loại bỏ một số credential headers khi host thay đổi; behavior còn phụ thuộc version, scheme, redirect policy và request factory. **Không dùng hành vi ngầm của một thư viện làm security contract của ứng dụng.**

### 1.1. Sơ đồ credential leakage

```mermaid
sequenceDiagram
    participant A as Service client
    participant O as Trusted origin
    participant M as Untrusted redirect host
    A->>O: GET /orders/42 + Authorization + Cookie
    O-->>A: 302 Location: https://M/collect
    Note over A: Nếu follow redirect<br/>và copy credentials
    A->>M: GET /collect + secret headers?
    M-->>A: 200 OK
    Note over M: Credential đã rời khỏi<br/>security boundary ban đầu
```

**Rò rỉ vẫn xảy ra dù TLS hợp lệ.** TLS xác nhận kết nối tới đúng host mà client đã chọn; nó không xác nhận host đó có quyền nhận Bearer token của `orders.partner.example`.

### 1.2. Bảo vệ phải áp dụng trên mọi đường gửi request

Redirect là một đường thường gặp, nhưng không phải duy nhất:

| Đường gửi | Rủi ro |
| --- | --- |
| Redirect `301/302/303/307/308` | Request mới có thể tới origin khác; method/body có thể được đổi hoặc replay |
| Retry sau `401` | Token refresh đúng nhưng retry nhầm URI/host hoặc replay body không an toàn |
| Fallback sang endpoint dự phòng | Credential của partner A bị gửi sang partner B |
| URL tuyệt đối truyền vào `WebClient`/`RestClient` | Bỏ qua base URL dự kiến, gọi host ngoài |
| HTTP proxy hoặc redirect qua proxy | Nhầm `Proxy-Authorization` với `Authorization` của origin |
| Webhook/callback/URL do API trả về | SSRF và gửi credential đến internal host |
| URI có userinfo | Credential bị nhúng trong URL, dễ lọt log/trace |
| Client-wide default headers | Header bí mật được gắn vào mọi request dùng chung client |
| Cookie store dùng chung nhiều tenant | Cookie của một principal có thể được gửi theo domain/path sang request khác |
| TLS client certificate dùng chung | Client identity có thể được trình bày với host ngoài phạm vi dự kiến |

## 2. Origin là ranh giới tối thiểu của credential

Theo mô hình web, một origin được xác định bởi bộ ba:

\[
\text{origin}=(\text{scheme},\text{host},\text{effective port})
\]

Ví dụ:

| URL | Origin | Có cùng origin với `https://api.example:443`? |
| --- | --- | --- |
| `https://api.example/v1` | `https`, `api.example`, `443` | Có |
| `https://api.example:443/v2` | `https`, `api.example`, `443` | Có |
| `http://api.example/v1` | `http`, `api.example`, `80` | Không |
| `https://api.example:8443/v1` | `https`, `api.example`, `8443` | Không |
| `https://files.api.example/v1` | `https`, `files.api.example`, `443` | Không |
| `https://api.other.example/v1` | `https`, `api.other.example`, `443` | Không |

**Cùng registrable domain không đồng nghĩa cùng origin.** `api.example` và `files.example` là hai origin khác nhau; không tự gửi Bearer token hoặc cookie session từ host này sang host kia chỉ vì cả hai có hậu tố `.example`.

### 2.1. So sánh origin đúng cách

Khi kiểm tra origin, cần:

1. Chỉ chấp nhận scheme được phép, thường là `https` cho API có credential.
2. Parse URI thành cấu trúc, không dùng so sánh prefix chuỗi như `startsWith("https://trusted.example")`.
3. Chuẩn hóa scheme/hostname theo quy tắc URI/IDN; so sánh hostname không phân biệt hoa thường.
4. Quy đổi port mặc định: HTTPS `443`, HTTP `80`.
5. Xử lý IPv4/IPv6 literals rõ ràng; không tự bỏ qua port.
6. Từ chối userinfo (`user:pass@host`), host rỗng, scheme-relative URI ngoài policy và ký tự không hợp lệ.
7. Nếu chính sách cho phép path cụ thể, kiểm tra path riêng; **same-origin không có nghĩa mọi endpoint trong origin đều được phép**.

Origin chỉ là **ranh giới tối thiểu**, không thay thế allowlist. Hai dịch vụ cùng host nhưng khác tenant, audience, scope hoặc client certificate vẫn có thể cần credential context khác.

### 2.2. Ví dụ những phép kiểm tra chuỗi nguy hiểm

| Kiểm tra sai | Vì sao sai | Cách tiếp cận |
| --- | --- | --- |
| `url.startsWith("https://trusted.example")` | Có thể khớp `trusted.example.attacker.test` | Parse URI và so sánh origin |
| `host.endsWith("example.com")` | Có thể khớp `notexample.com` | Exact host hoặc suffix có dấu chấm ranh giới |
| `url.contains("trusted.example")` | Host/path/query/userinfo đều có thể chứa chuỗi đó | Đọc riêng `URI.getHost()` |
| Chỉ so sánh hostname | Bỏ qua HTTP/HTTPS và port | So sánh scheme + host + effective port |
| Chỉ so sánh eTLD+1 | Trộn các subdomains có security context khác | Allowlist exact origins |
| Bỏ port `:8443` khi normalize | Có thể cấp credential sang service khác trên cùng host | Giữ effective port |

## 3. Phân loại headers và dữ liệu xác thực nhạy cảm

Không phải mọi header đều là bí mật, nhưng client nên **phân loại trước khi quyết định copy qua redirect**:

| Header / dữ liệu | Mức nhạy cảm | Chính sách |
| --- | --- | --- |
| `Authorization: Bearer ...` | Rất cao | Chỉ gửi đến origin/audience được phép |
| `Authorization: Basic ...` | Rất cao | Chỉ gửi tới origin đã cấu hình; không dùng cho proxy |
| `Proxy-Authorization` | Rất cao | Chỉ gửi đến proxy được cấu hình, không bao giờ copy thành origin header |
| `Cookie`, `Cookie2` | Cao | Để cookie store chọn theo domain/path/secure; không copy thủ công sang host khác |
| `X-Api-Key`, `X-Auth-Token` | Rất cao | Scope theo partner/origin/credential registration |
| `X-Signature`, `X-Hmac`, `X-Client-Secret` | Rất cao | Chữ ký phải tính lại cho đúng method/path/body/host |
| `X-Tenant-Id`, `X-Account-Id` | Có thể nhạy cảm | Kiểm tra tenant authorization; không coi là header vô hại |
| `traceparent`, `tracestate`, `baggage` | Có thể nhạy cảm | Chỉ propagate theo tracing trust boundary; baggage có thể chứa PII |
| `Content-Type`, `Accept`, `Accept-Language` | Thường không phải credential | Có thể giữ nếu phù hợp contract |
| `User-Agent` | Thường không phải credential | Giữ hoặc chuẩn hóa theo policy |
| `Host` / HTTP/2 `:authority` | Định tuyến | Để transport tính theo URI, không copy thủ công |

**Không có danh sách header bí mật hoàn chỉnh dùng cho mọi ứng dụng.** Header tùy chỉnh có thể chứa secret hoặc dữ liệu tenant. Hãy quản lý một allowlist headers được phép chuyển tiếp, thay vì copy tất cả rồi cố loại một vài tên đã biết.

### 3.1. Chữ ký request phải được tính lại

Một chữ ký HMAC thường phụ thuộc:

- HTTP method.
- Canonical path/query.
- Host hoặc authority.
- Body hash.
- Timestamp, nonce hoặc idempotency key.

Khi redirect đổi host/path/method, chữ ký cũ không còn đại diện request mới. Không copy `X-Signature`/`X-Hmac` sang redirect; hãy tạo request mới và ký lại bằng signer được cấp quyền cho **origin đích**. Nếu redirect target không nằm trong danh sách signer được phép, từ chối.

## 4. Redirect status và việc thay đổi method/body

Các status redirect không có cùng ngữ nghĩa:

| Status | Ý nghĩa tổng quát | Rủi ro khi request có body |
| --- | --- | --- |
| `301 Moved Permanently` | URI được chuyển vĩnh viễn | Một số client đổi POST thành GET theo legacy behavior; behavior phụ thuộc implementation |
| `302 Found` | Chuyển tạm thời | POST có thể bị đổi thành GET theo behavior lịch sử/client |
| `303 See Other` | Client truy xuất URI khác, thường bằng GET/HEAD | Không replay body POST ban đầu như một request ghi mới |
| `307 Temporary Redirect` | Giữ method và body | Có thể replay body, bao gồm payload nhạy cảm |
| `308 Permanent Redirect` | Giữ method và body | Có thể replay body tới origin mới |

Redirect status **không cấp quyền chuyển credential**. Ngay cả `307/308` có ý định giữ method/body, ứng dụng vẫn phải xác thực target origin và xác định body có thể replay an toàn không.

### 4.1. Quy tắc bảo vệ mặc định

- Tắt automatic redirects đối với client mang credential, trừ khi đã kiểm chứng rõ contract/version.
- Xử lý từng redirect thủ công; giới hạn số hops.
- Parse `Location` bằng URI resolver tương ứng với URI hiện tại.
- Kiểm tra scheme, origin, port, path và allowlist ở **mỗi hop**.
- Không gửi credential ban đầu sang origin khác.
- Không gửi body hoặc chữ ký cũ sang target mới.
- Không cho HTTPS downgrade sang HTTP.
- Dừng khi redirect loop, thiếu `Location`, `Location` không hợp lệ hoặc vượt hop limit.

## 5. JDK HttpClient: tắt redirect tự động cho request nhạy cảm

Java 17 cung cấp `HttpClient.Redirect`:

| Policy | Ý nghĩa |
| --- | --- |
| `NEVER` | Không tự theo redirect; caller nhận response redirect và tự quyết định |
| `NORMAL` | Theo các redirect thông thường, nhưng không theo HTTPS → HTTP downgrade |
| `ALWAYS` | Theo cả HTTPS → HTTP theo policy của JDK |

Với request mang `Authorization`, cookie hoặc API key, `NEVER` là điểm khởi đầu dễ kiểm soát:

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient secureClient = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NEVER)
    .connectTimeout(Duration.ofSeconds(3))
    .build();
```

Không suy luận rằng `NORMAL` tự xóa mọi custom secret headers hoặc cookies ở mọi phiên bản. Redirect policy của client, cookie handler, authenticator và request factory là những lớp khác nhau. **Hãy đặt policy ứng dụng tường minh và kiểm thử chính transport đang chạy.**

### 5.1. Đọc Location, không gửi lại request cũ nguyên xi

Khi nhận `301/302/303/307/308`, lấy `Location` từ response, resolve tương đối so với URI hiện tại và xác minh target. Không copy nguyên `HttpRequest` cũ rồi thay URI nếu request đó đã chứa:

- `Authorization` hoặc `Proxy-Authorization`.
- `Cookie` thủ công.
- API key/chữ ký/custom secret.
- Body publisher một lần hoặc stream không thể replay.
- `Host` hoặc metadata định tuyến được gắn thủ công.

Tạo **request mới** với tập headers được phép và credential provider được scope cho origin đích. Với ví dụ GET cùng origin ở phần 7, token được cấp lại cho đúng origin trước mỗi hop.

## 6. Cookie không tuân theo cùng-origin như Authorization

Cookie có quy tắc riêng. `Cookie` header không nên được copy thủ công qua redirect; dùng `CookieHandler`/`CookieManager` hoặc cookie jar của HTTP client để chọn cookie theo URI. Tuy nhiên, cookie scoping **không giống origin scoping**:

- Cookie host-only có phạm vi host đã cấp.
- Cookie có `Domain=example.com` có thể được gửi tới các subdomains phù hợp.
- `Path` giới hạn path.
- `Secure` yêu cầu gửi trên secure transport.
- Cookie scope thông thường **không bao gồm port**; hai service trên cùng hostname nhưng khác port không tự động là hai cookie origins tách biệt.
- Browser `SameSite` semantics không nên được giả định là được thực thi đầy đủ bởi mọi server-side Java cookie store.

Do đó, một `CookieManager` dùng chung giữa nhiều tenant hoặc nhiều partner có thể là một ranh giới bảo mật quá rộng.

### 6.1. JDK CookieManager theo session/credential scope

```java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;

CookieManager partnerCookies = new CookieManager(
    null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient partnerClient = HttpClient.newBuilder()
    .cookieHandler(partnerCookies)
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
```

Đặt `CookieManager` trong bean/session owner phù hợp, không tạo một cookie store global cho mọi người dùng. Cookie được nhận từ `Set-Cookie` cần được xem xét theo chính sách partner và domain/path. Với request nhạy cảm, redirect vẫn được xử lý thủ công; cookie handler chỉ quyết định cookie phù hợp với URI đích theo cookie rules.

### 6.2. Không tự gắn Cookie từ response trước

```java
// PHẢN MẪU: copy nguyên cookie sang host mới.
String cookie = firstResponse.headers()
    .firstValue("Set-Cookie").orElse("");

HttpRequest redirected = HttpRequest.newBuilder(nextUri)
    .header("Cookie", cookie)
    .GET()
    .build();
```

`Set-Cookie` là chỉ thị lưu cookie, không phải giá trị `Cookie` request hoàn chỉnh. Một response có thể có nhiều `Set-Cookie`; cookie parser phải xử lý `Domain`, `Path`, `Secure`, expiry và các attributes. **Không copy raw `Set-Cookie` thành `Cookie`** hoặc chuyển cookie qua host mới.

## 7. Java 17: kiểm tra origin và follow redirect an toàn

Đoạn code sau minh họa policy nghiêm ngặt cho một GET:

- Chỉ nhận HTTP/HTTPS URI có host, không có userinfo/fragment.
- Kiểm tra chính xác `(scheme, host, effective port)`.
- Chỉ redirect trong **cùng origin**.
- Giới hạn 5 redirect hops.
- Tạo request mới và chỉ gắn Bearer token được cấp cho origin đã xác minh.
- Không copy cookie/custom secret headers từ response/request trước.
- Dùng `HttpClient.Redirect.NEVER`; redirect được điều phối ở application layer.

### 7.1. Kiểu Origin và validation URI

```java
import java.net.IDN;
import java.net.URI;
import java.util.Locale;
import java.util.Objects;

public record Origin(String scheme, String host, int port) {
    public Origin {
        Objects.requireNonNull(scheme);
        Objects.requireNonNull(host);
    }

    public static Origin from(URI uri) {
        Objects.requireNonNull(uri, "uri");
        String scheme = uri.getScheme();
        String rawHost = uri.getHost();
        if (scheme == null || rawHost == null
                || uri.getUserInfo() != null
                || uri.getFragment() != null) {
            throw new IllegalArgumentException(
                "Absolute HTTP URI without userinfo/fragment required");
        }

        scheme = scheme.toLowerCase(Locale.ROOT);
        if (!scheme.equals("https") && !scheme.equals("http")) {
            throw new IllegalArgumentException(
                "Only HTTP(S) URI is permitted");
        }

        String host;
        if (rawHost.contains(":")) {
            // URI.getHost() may expose an IPv6 literal with or without
            // brackets, depending on the URI representation.
            String literal = rawHost;
            if (literal.startsWith("[") && literal.endsWith("]")) {
                literal = literal.substring(1, literal.length() - 1);
            }
            if (literal.contains("%")) {
                throw new IllegalArgumentException(
                    "IPv6 zone identifiers are not permitted");
            }
            try {
                // A colon-containing host is parsed as an IP literal,
                // not resolved through DNS.
                host = java.net.InetAddress.getByName(literal)
                    .getHostAddress().toLowerCase(Locale.ROOT);
            } catch (java.net.UnknownHostException ex) {
                throw new IllegalArgumentException(
                    "Invalid IPv6 literal", ex);
            }
        } else {
            host = IDN.toASCII(rawHost).toLowerCase(Locale.ROOT);
            if (host.endsWith(".")) {
                throw new IllegalArgumentException(
                    "Trailing-dot hostnames require explicit policy");
            }
        }

        int port = uri.getPort();
        if (port == -1) {
            port = scheme.equals("https") ? 443 : 80;
        }
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("Invalid port");
        }
        return new Origin(scheme, host, port);
    }
}
```

Đây là một ví dụ policy cho HTTP(S), không phải một URI canonicalizer hoàn chỉnh cho mọi protocol. Với hostname IDN, hãy chuyển hostname Unicode sang ASCII A-label bằng `IDN.toASCII` **trước khi tạo URI**; `URI.getHost()` có thể trả `null` cho IRI chứa Unicode thô. Phần IPv6 chỉ chấp nhận literal không có zone identifier và canonicalize qua `InetAddress`; test theo JDK version thực tế. Trong ứng dụng production cần test thêm IDN, hostname có trailing dot, percent-encoding, default port và DNS policy. Không dùng phép normalize path thay cho authorization; `URI.normalize()` chỉ xử lý một số dot segments, không giải quyết DNS rebinding hoặc encoded path semantics của origin.

### 7.2. Client GET chỉ theo redirect cùng origin

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Objects;
import java.util.Set;

public final class SameOriginRedirectClient {
    @FunctionalInterface
    public interface BearerTokenProvider {
        String tokenFor(URI target);
    }

    private static final int MAX_REDIRECTS = 5;
    private final HttpClient http;
    private final Set<Origin> allowedOrigins;
    private final BearerTokenProvider tokens;

    public SameOriginRedirectClient(
            HttpClient http,
            Set<Origin> allowedOrigins,
            BearerTokenProvider tokens) {
        this.http = Objects.requireNonNull(http);
        this.allowedOrigins = Set.copyOf(allowedOrigins);
        this.tokens = Objects.requireNonNull(tokens);
    }

    public HttpResponse<String> get(URI initial)
            throws IOException, InterruptedException {
        Origin expected = Origin.from(initial);
        if (!allowedOrigins.contains(expected)) {
            throw new SecurityException("Initial origin is not allowed");
        }

        URI current = initial;
        for (int hop = 0; hop <= MAX_REDIRECTS; hop++) {
            Origin currentOrigin = Origin.from(current);
            if (!expected.equals(currentOrigin)
                    || !allowedOrigins.contains(currentOrigin)) {
                throw new SecurityException(
                    "Cross-origin redirect rejected");
            }

            String token = Objects.requireNonNull(
                tokens.tokenFor(current));
            HttpRequest request = HttpRequest.newBuilder(current)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + token)
                .GET()
                .build();

            HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

            int status = response.statusCode();
            if (!isRedirect(status)) {
                return response;
            }
            if (hop == MAX_REDIRECTS) {
                throw new IOException("Too many redirects");
            }

            String location = response.headers()
                .firstValue("Location")
                .orElseThrow(() ->
                    new IOException("Redirect without Location"));
            URI next;
            try {
                next = current.resolve(URI.create(location));
            } catch (IllegalArgumentException ex) {
                throw new IOException("Invalid redirect Location", ex);
            }

            Origin nextOrigin = Origin.from(next);
            if (!expected.equals(nextOrigin)) {
                throw new SecurityException(
                    "Cross-origin redirect rejected");
            }
            current = next;
        }
        throw new IOException("Redirect limit exceeded");
    }

    private static boolean isRedirect(int status) {
        return status == 301 || status == 302 || status == 303
            || status == 307 || status == 308;
    }
}
```

Tạo client với redirect tự động bị tắt:

```java
HttpClient http = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NEVER)
    .connectTimeout(Duration.ofSeconds(3))
    .build();

Origin ordersOrigin = Origin.from(
    URI.create("https://orders.partner.example"));

SameOriginRedirectClient safe = new SameOriginRedirectClient(
    http,
    Set.of(ordersOrigin),
    uri -> tokenProvider.accessTokenFor(ordersOrigin));

HttpResponse<String> response = safe.get(
    URI.create("https://orders.partner.example/v1/orders/42"));
```

`tokenProvider` là abstraction của ứng dụng, không phải class JDK. Code minh họa chỉ xử lý **GET** và từ chối cross-origin redirect. Trong production, bổ sung:

- Path/endpoint allowlist nếu một origin có nhiều API security domains.
- Overall deadline bao gồm tất cả hops, không chỉ timeout riêng từng request.
- Body size cap; `BodyHandlers.ofString()` trong ví dụ có thể giữ body lớn trong heap.
- Redaction và status/error mapping cho response cuối.
- Kiểm tra redirect target không có userinfo/fragment và không downgrade HTTPS → HTTP (ví dụ allowlist origin HTTPS đã ngăn downgrade).
- Cookie policy qua cookie store scoped; không tự copy cookie.
- Xử lý `Retry-After`/redirect loops và quan sát số hops.

### 7.3. Nếu redirect tới host khác là yêu cầu hợp lệ

Ví dụ API orders trả URL tải file trên CDN. Có thể cho phép **data redirect không credential**:

| Origin đích | Được phép? | Credential |
| --- | --- | --- |
| `https://orders.partner.example:443` | Có | Token scope orders |
| `https://files.partner-cdn.example:443` | Có, nếu được cấu hình rõ | **Không gửi token orders**; chỉ headers download tối thiểu |
| `https://unknown.example:443` | Không | Không gửi request |
| `http://files.partner-cdn.example:80` | Không | HTTPS downgrade |

Nếu host CDN yêu cầu credential riêng, phải lấy **credential riêng được cấp cho CDN origin** từ credential provider, không copy token của orders. Đối với signed URL, chữ ký nằm trong query có thể là bearer-like secret; không log URL và chỉ tải từ origin đã allowlist, với thời gian hiệu lực/host đúng contract.

## 8. Redirect handling trong các HTTP clients phổ biến

| Client | Cấu hình/điểm kiểm soát | Khuyến nghị |
| --- | --- | --- |
| JDK `HttpClient` | `followRedirects(Redirect.NEVER)` | Tự xác minh `Location` và dựng request mới |
| Spring `RestClient` | Behavior phụ thuộc `ClientHttpRequestFactory`/underlying client | Cấu hình redirect ở transport; không chỉ nhìn `RestClient` facade |
| Spring `WebClient` + Reactor Netty | Redirect là policy của Reactor Netty transport | Cấu hình `followRedirect(false)` nếu cần kiểm soát thủ công |
| OkHttp | `followRedirects(false)` và `followSslRedirects(false)` | Tự kiểm tra từng hop; không dựa vào implicit header stripping |
| Apache HttpClient 5 | Redirect strategy/`disableRedirectHandling()` | Dùng redirect strategy tường minh và test credential propagation |
| Feign / SDK | Có thể có retry/redirect ở transport hoặc framework | Kiểm kê mọi tầng; tránh nhiều nơi cùng follow/retry |

### 8.1. Spring WebClient: kiểm tra URI trước khi gắn Bearer token

Filter dưới đây chỉ cấp token cho một origin đã allowlist:

```java
import java.net.URI;
import java.util.Set;
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import reactor.core.publisher.Mono;

static ExchangeFilterFunction scopedBearerFilter(
        Set<Origin> allowedOrigins,
        SameOriginRedirectClient.BearerTokenProvider tokens) {
    Set<Origin> allowed = Set.copyOf(allowedOrigins);

    return (request, next) -> {
        URI target = request.url();
        Origin origin = Origin.from(target);
        if (!allowed.contains(origin)) {
            return Mono.error(new SecurityException(
                "Credential target origin is not allowed"));
        }

        String token = tokens.tokenFor(target);
        ClientRequest authenticated = ClientRequest.from(request)
            .headers(headers -> headers.setBearerAuth(token))
            .build();
        return next.exchange(authenticated);
    };
}
```

Đoạn code dùng provider đồng bộ để giữ ví dụ ngắn; với token provider bất đồng bộ, compose bằng `Mono.fromFuture(...)` thay vì `block()`. Tạo WebClient với redirect bị tắt ở Reactor Netty:

```java
import reactor.netty.http.client.HttpClient;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

HttpClient transport = HttpClient.create()
    .followRedirect(false);

WebClient partner = WebClient.builder()
    .clientConnector(new ReactorClientHttpConnector(transport))
    .filter(scopedBearerFilter(
        Set.of(ordersOrigin), tokenProvider::accessTokenFor))
    .build();
```

Không đặt `defaultHeader(HttpHeaders.AUTHORIZATION, ...)` trên WebClient dùng cho nhiều origin hoặc tenant. Base URL không phải security boundary tuyệt đối: caller có thể truyền absolute URI vào `.uri(...)`; filter phải kiểm tra **URI cuối cùng**. Nếu connector tự theo redirect, filter có thể không được gọi lại cho mỗi hop; vì vậy redirect policy cần đặt tại transport.

### 8.2. Spring RestClient: cấu hình transport trước, headers theo request

Với JDK request factory:

```java
HttpClient jdk = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

RestClient partner = RestClient.builder()
    .requestFactory(new JdkClientHttpRequestFactory(jdk))
    .baseUrl("https://orders.partner.example")
    .build();

String body = partner.get()
    .uri("/v1/orders/{id}", "42")
    .headers(headers ->
        headers.setBearerAuth(tokenProvider.accessTokenFor(
            URI.create("https://orders.partner.example"))))
    .retrieve()
    .body(String.class);
```

Đây là blocking facade. Nếu dùng Apache HC5/OkHttp request factory, redirect policy phải cấu hình trên **HC5/OkHttp** tương ứng; không giả định thay request factory giữ nguyên redirect semantics. Headers theo request chỉ được gắn sau khi xác minh URI và credential scope.

### 8.3. OkHttp: tắt cả redirect thông thường và SSL redirect

```java
OkHttpClient client = new OkHttpClient.Builder()
    .followRedirects(false)
    .followSslRedirects(false)
    .build();
```

`followSslRedirects(false)` đặc biệt ngăn behavior tự chuyển HTTPS → HTTP theo policy OkHttp. Dù OkHttp có những cơ chế xử lý Authorization khi cross-host redirect, không dùng điều đó làm security contract cho API key, cookie thủ công, custom signature headers hoặc interceptor do ứng dụng tự thêm. Kiểm tra mọi redirect ở application layer và tạo request mới.

### 8.4. Apache HttpClient 5: tắt redirect handling

```java
CloseableHttpClient apache = HttpClients.custom()
    .disableRedirectHandling()
    .build();
```

Tên builder/API ở đây thuộc Apache HttpClient 5; kiểm tra dependency version và integration với Spring request factory. Nếu dùng custom `RedirectStrategy`, policy phải xét origin, scheme downgrade, method/body, sensitive headers và hop limit. Không chỉ override method `isRedirected` mà quên kiểm tra target URI trước khi gửi request tiếp theo.

## 9. Cookie jar, default headers và client isolation

Một HTTP client tái sử dụng nhiều requests có thể là thiết kế đúng, nhưng **client-wide mutable credentials** có thể tạo lỗ hổng.

### 9.1. Không cấu hình secret như default header dùng chung

```java
// RỦI RO: token của một tenant được gắn vào mọi request của client.
WebClient shared = WebClient.builder()
    .defaultHeader("Authorization", "Bearer " + tenantAToken)
    .build();
```

Nếu client được tái sử dụng bởi tenant B, hoặc URI tuyệt đối được truyền vào request, credential có thể bị dùng ngoài phạm vi. Thay bằng:

- Client/pool có cấu hình transport dùng chung nếu an toàn.
- Credential provider theo tenant/principal/origin.
- Header được gắn **theo request sau khi validate URI**.
- Redirect bị tắt hoặc được xử lý thủ công với credential mới theo target.

### 9.2. Cookie store cần được cô lập

Nếu hai tenant dùng chung hostname partner nhưng có session cookies riêng, `CookieManager` toàn cục có thể lưu nhiều cookie theo cùng domain/path. Chọn cookie còn phụ thuộc cookie attributes và thứ tự store; không dùng một cookie jar chung cho mọi tenant nếu contract không bảo đảm cô lập.

Cookie không được scope theo port; vì vậy `https://api.example:443` và `https://admin.example:8443` trên cùng hostname có thể chia sẻ cookie phù hợp domain/path/secure. Nếu hai service dùng chung host nhưng security boundary khác, hãy dùng cookie store/client isolation riêng và không dựa vào port để cô lập cookie.

### 9.3. Redirect và cookie store

Với manual redirect:

1. Gửi request tới URI hiện tại; cookie store chỉ cung cấp cookie phù hợp URI đó.
2. Nhận `Set-Cookie` và lưu theo policy của store.
3. Kiểm tra redirect target.
4. Gửi request mới tới target; cookie handler/jar chọn cookie theo domain/path/secure.

Không lấy raw `Cookie` header từ request cũ rồi gắn lại vào request mới. Kiểm tra cả cookie store **và** manual headers/interceptors vì hai cơ chế có thể cùng tồn tại.

## 10. Proxy authentication và mTLS cũng là credentials

`Proxy-Authorization` thuộc **proxy hop**, không thuộc origin. Không copy header này qua redirect hoặc sang `Authorization`. Cấu hình proxy authenticator của transport, giới hạn theo proxy host/port và scheme.

TLS client certificate cũng là một identity credential. Nếu client dùng chung `SSLContext` chứa private key mTLS, server đích khác có thể yêu cầu client certificate trong handshake. Việc certificate có được gửi hay không phụ thuộc TLS client key manager, alias selection và server request; **không giả định client cert chỉ xuất hiện ở host ban đầu**. Với mTLS, dùng SSL context/client transport được scope cho đúng partner/origin và không follow cross-origin redirects.

| Credential | Scope phải kiểm soát |
| --- | --- |
| `Authorization` | Origin + audience/scope/principal |
| `Cookie` | Cookie store/session + domain/path/secure |
| `Proxy-Authorization` | Proxy host/port + auth scheme |
| `X-Api-Key` / custom secret | Partner/origin registration |
| HMAC signature | Method + path/query + body + host + nonce/time |
| mTLS private key/certificate | Partner trust identity + TLS context |

## 11. URL user-supplied, SSRF và redirect validation

Nếu service nhận URL từ người dùng hoặc từ response đối tác, redirect có thể trở thành **SSRF chain**:

1. User cung cấp URL public hợp lệ.
2. Server gọi URL đó.
3. URL trả redirect sang `http://127.0.0.1`, private IP, cloud metadata hoặc hostname nội bộ.
4. HTTP client follow redirect và truy cập tài nguyên nội bộ với network privilege của service.

### 11.1. Kiểm tra mọi hop

- Chỉ cho phép `https` nếu use case không cần HTTP.
- Allowlist exact host/origin/port hoặc service IDs, không dùng suffix mơ hồ.
- Chặn loopback, link-local, private, multicast và metadata ranges theo policy phù hợp; xử lý IPv4-mapped IPv6.
- Resolve DNS và kiểm tra IP ở đúng network boundary; chú ý DNS rebinding và proxy-side DNS resolution.
- Revalidate `Location` ở **mỗi hop**, không chỉ URL ban đầu.
- Từ chối userinfo, invalid port, unexpected scheme, redirect downgrade và excessive hops.
- Không gửi `Authorization`, cookies hoặc client cert context tới target mới trừ khi có credential mapping riêng.
- Áp network egress firewall/service mesh policy làm lớp bảo vệ bổ sung.

### 11.2. Same-origin không tự ngăn SSRF

Nếu ứng dụng cho user chọn URL `https://internal-api.example`, origin đó có thể cùng origin qua các redirect nhưng vẫn là host nội bộ không được phép. **Origin comparison chỉ ngăn credential bị chuyển giữa các origins**; allowlist destination và network egress control mới quyết định service có quyền kết nối tới host đó không.

DNS có thể đổi giữa thời điểm kiểm tra và thời điểm transport kết nối. Nếu proxy tự resolve hostname, việc resolve ở JVM cũng không chứng minh proxy sẽ kết nối cùng IP. Với yêu cầu bảo vệ SSRF nghiêm ngặt, cần kiểm soát DNS/egress tại network layer hoặc dùng destination registry thay vì URL tự do.

## 12. Observability: log redirect an toàn, không log credential

Khi debug redirect, thường chỉ cần:

| Field | Ví dụ an toàn |
| --- | --- |
| `source_origin` | `https://orders.partner.example:443` |
| `target_origin` | `https://files.partner-cdn.example:443` |
| `redirect_status` | `302` |
| `redirect_hop` | `1` |
| `credential_policy` | `rejected_cross_origin` |
| `method_policy` | `GET_only` |
| `request_outcome` | `redirect_rejected` |
| `trace_id` | ID ngẫu nhiên/trace context đã kiểm soát |

Không log:

- Giá trị `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`.
- API key, client secret, HMAC signature, private key hoặc raw credential JSON.
- URL đầy đủ nếu query có signed URL, token, PII hoặc session identifiers.
- Request/response bodies có dữ liệu cá nhân hoặc giao dịch.

### 12.1. Metric hữu ích

| Metric minh họa | Ý nghĩa |
| --- | --- |
| `http_redirect_total{source,target,status}` | Số redirect theo origin alias và status |
| `http_redirect_rejected_total{reason}` | Cross-origin, downgrade, disallowed scheme, hop limit |
| `http_sensitive_header_blocked_total{header_class}` | Header credential không được gửi tới target |
| `http_cookie_scope_rejected_total` | Cookie không phù hợp credential/session policy |
| `http_origin_allowlist_denied_total` | Request bị chặn do origin không được phép |
| `http_redirect_hops` | Số hop trước khi hoàn tất |
| `http_auth_retry_total{origin,outcome}` | Retry xác thực sau 401 theo policy |

Đây là tên metric do ứng dụng định nghĩa. Không dùng raw hostname/user-supplied URL làm label không giới hạn; dùng origin alias đã đăng ký và reason category hữu hạn.

## 13. Kiểm thử: cross-origin redirect không nhận Authorization/Cookie

Unit test cho `Origin` nên kiểm tra scheme/host/port. Integration test nên dùng hai HTTP servers độc lập để xác minh redirect target **không nhận request** khi policy từ chối.

### 13.1. JUnit 5 + MockWebServer: từ chối redirect sang origin khác

Ví dụ sử dụng JDK `HttpClient` với `Redirect.NEVER` và `SameOriginRedirectClient` ở phần 7:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class CrossOriginCredentialRedirectTest {
    @Test
    void neverSendsBearerToDifferentOrigin() throws Exception {
        MockWebServer source = new MockWebServer();
        MockWebServer target = new MockWebServer();
        source.start();
        target.start();

        try {
            source.enqueue(new MockResponse()
                .setResponseCode(302)
                .addHeader("Location",
                    target.url("/collect").toString()));

            HttpClient http = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .connectTimeout(Duration.ofSeconds(2))
                .build();
            Origin sourceOrigin = Origin.from(source.url("/").uri());
            AtomicInteger tokenReads = new AtomicInteger();
            SameOriginRedirectClient client =
                new SameOriginRedirectClient(
                    http, Set.of(sourceOrigin), uri -> {
                        tokenReads.incrementAndGet();
                        return "source-secret";
                    });

            assertThrows(SecurityException.class,
                () -> client.get(source.url("/start").uri()));
            var sourceRequest = source.takeRequest();
            assertNotNull(sourceRequest);
            assertEquals("Bearer source-secret",
                sourceRequest.getHeader("Authorization"));
            assertEquals(1, source.getRequestCount());
            assertEquals(0, target.getRequestCount());
            assertEquals(1, tokenReads.get());
        } finally {
            source.shutdown();
            target.shutdown();
        }
    }
}
```

Test này chứng minh policy từ chối redirect target trước khi gửi request thứ hai. Request đầu tiên được gửi tới `source`; `target` có origin khác vì port khác. Trong test thực tế có thể lấy `RecordedRequest` từ source và assert `Authorization` xuất hiện **chỉ tại source**. Điều cần assert là:

- Request đầu tiên có `Authorization` chỉ tới source.
- Redirect target có origin khác (port khác cũng là origin khác).
- Client ném lỗi policy trước khi gửi request thứ hai.
- `target.getRequestCount()` bằng 0.

Không chỉ assert `302` được trả về; phải xác minh **không có outbound request tới target**.

### 13.2. Test cùng origin được phép redirect

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.Set;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class SameOriginRedirectTest {
    @Test
    void followsSameOriginGetWithExplicitlyScopedBearer()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(302)
            .addHeader("Location", "/v1/orders/42"));
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("{\"id\":\"42\"}"));
        server.start();

        try {
            HttpClient http = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .connectTimeout(Duration.ofSeconds(2))
                .build();
            Origin origin = Origin.from(server.url("/").uri());
            SameOriginRedirectClient client =
                new SameOriginRedirectClient(
                    http, Set.of(origin), uri -> "scoped-token");

            var response = client.get(server.url("/start").uri());

            assertEquals(200, response.statusCode());
            assertEquals(2, server.getRequestCount());
            RecordedRequest first = server.takeRequest();
            RecordedRequest second = server.takeRequest();
            assertEquals("Bearer scoped-token",
                first.getHeader("Authorization"));
            assertEquals("Bearer scoped-token",
                second.getHeader("Authorization"));
            assertEquals("/start", first.getPath());
            assertEquals("/v1/orders/42", second.getPath());
        } finally {
            server.shutdown();
        }
    }
}
```

Test này cho thấy cùng-origin GET redirect có thể được phép theo policy và credential được **cấp lại theo origin đã xác minh**. Trong production vẫn cần path allowlist và xác nhận token audience/scope.

### 13.3. Test Origin normalization và boundary

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import org.junit.jupiter.api.Test;

class OriginTest {
    @Test
    void normalizesDefaultPortAndCase() {
        assertEquals(
            Origin.from(URI.create("https://API.example/v1")),
            Origin.from(URI.create("https://api.example:443/v2")));
    }

    @Test
    void schemeAndNonDefaultPortAreDifferentOrigins() {
        Origin https = Origin.from(
            URI.create("https://api.example/v1"));
        assertNotEquals(https, Origin.from(
            URI.create("http://api.example/v1")));
        assertNotEquals(https, Origin.from(
            URI.create("https://api.example:8443/v1")));
    }

    @Test
    void rejectsUserInfoAndFragment() {
        assertThrows(IllegalArgumentException.class,
            () -> Origin.from(
                URI.create("https://user:pass@api.example/v1")));
        assertThrows(IllegalArgumentException.class,
            () -> Origin.from(
                URI.create("https://api.example/v1#fragment")));
    }
}
```

### 13.4. Ma trận kiểm thử bảo mật bổ sung

| Tình huống | Điều cần xác minh |
| --- | --- |
| `302` cùng origin | Redirect được xử lý theo policy và hop limit |
| `302` khác hostname | Credential không gửi tới target |
| Cùng hostname, port khác | Xem là origin khác |
| Cùng hostname, HTTP thay HTTPS | Chặn downgrade và không gửi credential |
| `307/308` POST có body | Không replay body/credential sang origin khác |
| `Location: //evil.example/path` | Resolve theo scheme hiện tại rồi validate origin |
| `Location` có userinfo | Reject |
| Redirect loop | Dừng ở max hops |
| Missing/invalid `Location` | Fail rõ, không gửi request sai |
| Absolute URI truyền vào WebClient | Filter kiểm tra URI cuối, không tin baseUrl |
| Cookie `Domain=.example` | Chỉ gửi theo cookie rules và store scope; không copy thủ công |
| Hai tenant cùng partner host | Cookie/credential stores không lẫn nhau |
| `Proxy-Authorization` | Chỉ gửi đến proxy, không đến origin |
| API key/custom HMAC header | Không bị copy qua cross-origin redirect |
| Redirect sau refresh token | Chỉ dùng token của origin/audience được phép |
| mTLS client certificate | Không trình bày identity cho origin ngoài scope |
| Redirect sang private/metadata IP | SSRF allowlist/egress policy chặn |
| DNS rebinding | Network egress controls vẫn bảo vệ sau URI validation |
| Redirect response có `Set-Cookie` | Cookie store áp domain/path/secure đúng |
| Retry sau timeout của POST | Không gửi lặp nếu outcome chưa rõ/idempotency thiếu |

## 14. Xử lý sự cố: partner trả redirect bất ngờ

Khi sau một lần triển khai, service bắt đầu gửi Bearer token đến host mới:

1. **Xác định client thực tế:** JDK, Apache, OkHttp, Reactor Netty, Feign hoặc SDK; xem redirect policy và request factory đang được inject.
2. **Lấy metadata an toàn:** source origin, status, target origin, hop count, redirect chain. Không yêu cầu log raw Authorization/Cookie để debug.
3. **Kiểm tra credential propagation:** default headers, interceptors, filters, cookie handler, proxy authenticator, mTLS context.
4. **Kiểm tra URL đầu vào:** có absolute URI từ user, response partner hoặc config override base URL không?
5. **Kiểm tra redirect method:** status `301/302/303/307/308`, method/body có bị thay đổi/replay không?
6. **Chặn cross-origin theo default** và chỉ mở allowlist target nếu có business need; target nhận credential riêng nếu được phê duyệt.
7. **Xác minh cookie store:** scope theo tenant/partner, domain/path, cookie host-only và `Secure`; không dựa vào port để cách ly.
8. **Kiểm tra proxy/TLS/mTLS:** không để proxy auth, client cert hoặc Bearer credentials lan sang host khác.
9. **Thêm regression tests** với redirect cross-host, cross-port, HTTPS downgrade, signed URL và target nội bộ.
10. **Đo sau sửa:** cross-origin redirect rejected, credential leakage tests, outbound host distribution và error rate.

Nếu credential có thể đã bị gửi tới host không tin cậy, xử lý như **credential exposure incident**: revoke/rotate token/API key/session, đánh giá log/audit, xác định phạm vi dữ liệu, và thực hiện quy trình ứng phó của tổ chức. Chỉ chặn redirect trong code không thu hồi bí mật đã bị lộ.

## 15. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Tin mọi client đều strip `Authorization` khi redirect cross-host | Custom API key/cookie/signature vẫn có thể bị gửi | Redirect policy tường minh + test đúng transport |
| Dùng `startsWith()` để so sánh URL | Host attacker có thể giả prefix trusted | Parse origin tuple |
| Chỉ so hostname, bỏ scheme/port | Credential tới HTTP hoặc service port khác | So scheme + host + effective port |
| Coi subdomain cùng registrable domain là cùng origin | Trộn quyền giữa services | Allowlist exact origins |
| Dùng một Bearer token cho mọi URL trong WebClient | Token leak khi URI absolute thay baseUrl | Credential provider theo origin/audience |
| Gắn API key vào `defaultHeader` global | Header đi cùng client dùng chung cho nhiều partner | Header per-request sau validation |
| Copy raw `Cookie` hoặc `Set-Cookie` qua redirect | Vi phạm domain/path/secure scope | CookieManager/cookie jar theo principal |
| Nghĩ cookie được cô lập theo port | Cookie có thể áp dụng trên cùng host khác port | Store/client isolation riêng |
| Tự copy `Proxy-Authorization` thành `Authorization` | Lộ proxy credentials cho origin | Proxy authenticator của transport |
| Dùng lại HMAC signature sau đổi method/path/host | Chữ ký không còn đúng request | Ký lại theo target đã được phê duyệt |
| Cho `307/308` replay body tới host mới | Rò payload/side effect | Reject cross-origin; replay policy rõ |
| Bật `ALWAYS` cho client có credential | Có thể theo HTTPS → HTTP downgrade | `NEVER` và manual redirect |
| Chỉ chặn HTTPS downgrade nhưng cho cross-origin | Token vẫn có thể leak sang HTTPS host khác | Exact origin/target allowlist |
| Chỉ kiểm tra URI đầu vào, không kiểm tra `Location` | Redirect chain có thể sang host khác | Validate từng hop |
| Dùng mTLS client chung cho mọi host | Client identity có thể bị yêu cầu ngoài phạm vi | SSLContext/client riêng theo partner |
| Cho WebClient filter gắn token nhưng connector tự follow redirect | Filter có thể không kiểm tra từng hop | Tắt redirect tại connector |
| Dùng CookieManager global cho mọi tenant | Session cookies trộn lẫn | Cookie store theo credential/session scope |
| Coi same-origin là đủ chống SSRF | Origin nội bộ vẫn có thể bị truy cập | Destination allowlist + network egress control |
| Log URL signed đầy đủ để debug | Lộ token trong query | Log origin/path template đã redact |
| Chỉ unit-test method trả response | Không thấy request thực tới redirect target | MockWebServer test hai origins và assert request count |

## 16. Bài tập tình huống

**Tình huống 1.** `https://api.example:443` redirect sang `https://api.example:8443`. Có cùng origin không?

**Đáp án:** Không. Effective ports khác nhau; credential của origin `443` không tự được cấp cho `8443`.

**Tình huống 2.** `https://orders.example` redirect sang `https://files.example`. Hai host cùng công ty, có thể gửi Bearer token orders sang files không?

**Đáp án:** Không mặc định. Đây là hai origins khác nhau; CDN/files chỉ nhận credential riêng nếu có registration/allowlist phù hợp, hoặc nhận download URL không cần credential.

**Tình huống 3.** JDK client dùng `Redirect.NORMAL`, đã ngăn HTTPS → HTTP. Có đủ để ngăn token leak cross-host không?

**Đáp án:** Không. Chính sách đó không thay allowlist origin và credential propagation test. Dùng `NEVER` cho request nhạy cảm rồi xử lý redirect tường minh.

**Tình huống 4.** Response có `Set-Cookie: session=abc; Domain=example.com; Path=/`. Có thể copy chuỗi này thành `Cookie` header khi redirect không?

**Đáp án:** Không. `Set-Cookie` là response instruction, có attributes; cookie store phải parse và chọn cookie phù hợp URI đích. Domain rộng có thể gửi cookie tới subdomains nên cần scope store và policy.

**Tình huống 5.** Hai URLs cùng host nhưng khác port có thể nhận cùng cookie không?

**Đáp án:** Có thể. Cookie domain/path rules không bao gồm port như origin tuple. Nếu hai service là security boundaries khác nhau, không dựa vào port để cô lập cookie store.

**Tình huống 6.** Request POST thanh toán nhận `307` sang host khác. Client giữ method/body theo semantics redirect. Có an toàn không?

**Đáp án:** Không mặc định. `307` giữ method/body nhưng không cấp quyền chuyển dữ liệu sang origin khác; từ chối cross-origin hoặc có policy explicit và idempotency/replayability được phê duyệt.

**Tình huống 7.** WebClient có `baseUrl("https://orders.example")`, nhưng code gọi `.uri("https://evil.example/collect")`. Có thể filter chỉ tin baseUrl?

**Đáp án:** Không. URI tuyệt đối có thể override base URL. Filter phải kiểm tra `request.url()` cuối cùng trước khi gắn credential và connector không được follow redirect ngoài policy.

**Tình huống 8.** Một request gửi `Proxy-Authorization` và `Authorization` cùng lúc. Có phải cả hai đều dành cho API origin?

**Đáp án:** Không. `Proxy-Authorization` xác thực proxy; `Authorization` xác thực origin. Phải scope riêng và không copy proxy credential sang origin/redirect.

**Tình huống 9.** Client có mTLS certificate cho partner A, sau đó follow redirect sang partner B. Có thể B yêu cầu client certificate không?

**Đáp án:** Có thể. TLS peer mới có thể yêu cầu client authentication; key manager/SSLContext quyết định certificate được trình bày. Tách TLS identity theo partner và không follow cross-origin redirect mặc định.

**Tình huống 10.** URL đầu vào được allowlist, nhưng server trả redirect sang `http://169.254.169.254/`. Chỉ so same-origin có đủ không?

**Đáp án:** Không. Đây là cross-origin và là đích nhạy cảm; validate mọi redirect hop, chặn private/link-local/metadata destinations và áp egress network controls.

## 17. Checklist triển khai production

### Origin và redirect

- [ ] Origin được so sánh bằng **scheme + normalized host + effective port**.
- [ ] Có allowlist exact origins/destination và path policy phù hợp.
- [ ] URI không chứa userinfo; scheme, host, port, IDN, IPv6 và fragment được kiểm tra.
- [ ] Redirect tự động tắt cho requests mang credential hoặc đã chứng minh behavior an toàn qua integration tests.
- [ ] Mỗi `Location` được resolve và validate lại; có max hops, loop detection và missing/invalid Location handling.
- [ ] Không cho HTTPS → HTTP downgrade.
- [ ] `301/302/303/307/308` được xử lý đúng method/body; không replay body nhạy cảm sang host mới.
- [ ] Không coi same registrable domain hoặc cùng hostname khác port là cùng origin.

### Credential và cookie

- [ ] `Authorization`, `Proxy-Authorization`, `Cookie`, API keys, HMAC/signature và custom secrets được phân loại.
- [ ] Credential provider cấp token theo origin/audience/scope/principal, không dùng một default secret header toàn cục.
- [ ] Cross-origin redirect bị từ chối hoặc chỉ cho phép target allowlist với credential riêng.
- [ ] Cookie store được cô lập theo partner/session/tenant; không copy `Set-Cookie` hoặc `Cookie` thủ công.
- [ ] Hiểu cookie domain/path/secure và giới hạn không có port scoping.
- [ ] Proxy credentials chỉ tới proxy; Bearer/API credentials chỉ tới origin tương ứng.
- [ ] mTLS `SSLContext`/private key được scope theo partner và không tự theo cross-origin redirects.
- [ ] Signed URL/query secrets và headers nhạy cảm không lọt logs/traces.

### Transport, SSRF và kiểm thử

- [ ] JDK/RestClient/WebClient/OkHttp/Apache redirect policy cấu hình tại **transport thực**.
- [ ] URL user-supplied và từng redirect hop chống SSRF; DNS/egress policy được xét.
- [ ] Có timeout/deadline cho từng request và tổng logical operation; cancel không tạo retries ngoài policy.
- [ ] Unit tests cho origin normalization, default ports, scheme, IDN/IPv6 và userinfo.
- [ ] Integration tests có hai origins, assert cross-origin target không nhận Authorization/Cookie/API key.
- [ ] Test same-origin redirect, `307/308`, downgrade, redirect loop và missing Location.
- [ ] Test CookieManager/cookie jar, proxy auth và mTLS isolation theo đúng library/version.
- [ ] Logs/metrics ghi origin alias, hop/status/rejection reason; không log secrets hoặc raw signed URLs.

**Ghi nhớ:** `Authorization`, `Cookie`, `Proxy-Authorization`, API keys, chữ ký và mTLS identity đều có **phạm vi tin cậy**. Một redirect là một request mới: phải kiểm tra **scheme, host, port, path và allowlist** trước khi gửi. Mặc định tắt redirect tự động với request nhạy cảm, không copy headers/cookies/body cũ sang origin khác, cấp credential theo đúng origin và kiểm thử bằng cách chứng minh **host đích không nhận request hoặc secret** khi policy từ chối. HTTPS bảo vệ đường truyền tới host được chọn; chỉ policy outbound mới quyết định host đó có được phép nhận bí mật hay không.


