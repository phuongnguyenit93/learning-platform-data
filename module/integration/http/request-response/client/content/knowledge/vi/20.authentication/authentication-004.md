# OAuth 2.0 client credentials cho lời gọi giữa dịch vụ

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, thiết kế HTTP client tin cậy không dừng ở việc tạo URI, method, headers và body. Khi một service gọi một API được bảo vệ, client còn phải lấy và gửi đúng credential, giới hạn quyền truy cập, xử lý 401/403, quản lý thời hạn token, timeout, retry, connection pool và quan sát lỗi mạng mà không làm lộ bí mật.

Bài thuộc chương **Xác thực**, tập trung vào **OAuth 2.0 client credentials** cho các lời gọi **giữa dịch vụ (machine-to-machine, M2M)**. Trong luồng này, một ứng dụng bảo mật được credential của chính mình xin **access token** từ **Authorization Server**, sau đó gửi token cho **Resource Server** để gọi API. Đây **không** phải cơ chế đăng nhập người dùng, cũng không đồng nghĩa “có token là được truy cập mọi API”.

Các ví dụ dùng Java 17+, JDK HttpClient, Spring Boot 3.x/Spring Security 6.x với các phiên bản tương thích, Spring RestClient/WebClient và MockWebServer 4.12.x. Một số API phụ thuộc release train; trước khi đưa vào sản phẩm phải đối chiếu version thực và hợp đồng của hệ thống danh tính.

> **Điểm then chốt:** `client_credentials` là **OAuth grant type**. Client xác thực với **token endpoint**, nhận `access_token` có quyền và thời hạn giới hạn, rồi gọi protected API với `Authorization: Bearer <access_token>`. **Client secret không phải Bearer token**, và token không được tự chuyển tiếp sang một host hoặc tenant khác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt OAuth Client, Authorization Server (AS), Resource Server (RS), client identity và access token.
2. Nhận biết tình huống dùng client credentials thay vì authorization code/OIDC hoặc user delegation.
3. Tạo token request `POST` đúng định dạng `application/x-www-form-urlencoded`, có `grant_type=client_credentials` và client authentication.
4. Phân biệt `client_secret_basic`, `client_secret_post`, mTLS và `private_key_jwt`.
5. Đọc `access_token`, `token_type`, `expires_in` và `scope`; phân biệt scope với audience.
6. Bảo vệ Bearer token khỏi URL, log, redirect không an toàn và chuyển nhầm đến resource khác.
7. Cache token theo client registration/scope/resource và tránh **refresh storm** khi nhiều request đồng thời.
8. Giải thích khác biệt giữa lỗi token endpoint `invalid_client`/`invalid_scope` và resource server 401/403.
9. Xử lý 401 `invalid_token` có giới hạn, không tự retry POST tạo side effect.
10. Tích hợp OAuth2 Client với JDK HttpClient, Spring RestClient, WebClient và Feign.
11. Viết integration test bằng MockWebServer kiểm tra form/Basic, Bearer, token reuse và concurrency.
12. Vận hành an toàn với credential rotation, timeout/deadline, rate limit, quan sát và quyền tối thiểu.

## 2. Ba vai trò, hai HTTP exchanges và một ranh giới tin cậy

- **OAuth Client:** service chủ động gọi protected API, ví dụ `orders-integration`.
- **Authorization Server (AS):** xác thực client, kiểm tra grant và phát hành token, ví dụ `identity.partner.example`.
- **Resource Server (RS):** API nhận Bearer token và thực thi quyền truy cập, ví dụ `orders.partner.example`.

~~~mermaid
sequenceDiagram
    participant C as Service A - OAuth Client
    participant AS as Authorization Server
    participant RS as Service B - Resource Server
    C->>AS: POST /token, Basic client auth, grant_type=client_credentials
    AS->>AS: Xác thực client, kiểm tra scope/grant
    AS-->>C: 200 access_token + expires_in + token_type
    C->>RS: GET /v1/orders/A-42, Authorization: Bearer token
    RS->>RS: Kiểm tra issuer, audience, expiry, scope
    RS-->>C: 200 JSON hoặc 401/403
    Note over C: Tái sử dụng token còn hạn cho các request tiếp theo
~~~

**Exchange 1 — token acquisition:** client dùng credential của ứng dụng để xin token. Nó được gửi **chỉ đến Authorization Server đã tin cậy**.

**Exchange 2 — protected resource:** client dùng **access token** để gọi API đích. Resource Server **không cần nhận client secret** mà cần xác thực token và kiểm tra quyền.

### 2.1. Machine-to-machine không có user session

Với client credentials, access token thường đại diện cho **quyền đã cấp cho một ứng dụng/workload**, không có bước redirect trình duyệt, không có user nhập password và không có user consent tương tác ở thời điểm lấy token.

| Nhu cầu | Luồng phù hợp thường gặp | Lưu ý |
| --- | --- | --- |
| Job định kỳ truy vấn API kho | Client credentials | Quyền cấp cho service |
| Backend service A gọi backend B | Client credentials hoặc workload identity tương đương | Có scope/audience rõ |
| Ứng dụng web gọi API thay mặt user | Authorization code + PKCE/OIDC tùy mục tiêu | Có user/delegated context |
| Service A cần hành động thay user U | Delegated authorization/token exchange theo thiết kế | Không giả lập user bằng header tự tạo |
| SPA/mobile có mã phân phối công khai | Public-client flow phù hợp | Không nhúng client secret vào mã phát hành |
| Giao tiếp nội bộ dùng mTLS | Có thể bổ sung client authentication/token binding | mTLS không tự thay scope/authorization |

Một JWT phát hành theo client credentials có thể chứa `client_id` hoặc `sub` mang ý nghĩa **client**, không được tự suy ra một end-user identity. Nếu phía nghiệp vụ cần biết “ai đã duyệt thanh toán”, chỉ có service identity là chưa đủ.

## 3. Điều kiện trước khi bật client credentials

Client phải được đăng ký tại AS và được phép dùng `client_credentials`. Các cấu hình tối thiểu:

- `client_id`: định danh client.
- Phương thức xác thực client: ví dụ `client_secret_basic`.
- Secret/private key/certificate tương ứng, được bảo vệ.
- Grant type được cho phép: `client_credentials`.
- Phạm vi quyền: ví dụ `orders.read`.
- Token endpoint URI tin cậy, ví dụ `https://identity.partner.example/oauth2/token`.
- Resource API đích và audience/resource policy.
- Token lifetime, rotation, revocation và policy xử lý lỗi.

**Không** cho một user tùy ý nhập token URL/client secret rồi để service gửi chúng tới một host không tin cậy: đây là rủi ro rò credential và SSRF. Production nên dùng URL cấu hình cố định hoặc allowlist chặt chẽ, HTTPS có TLS hostname verification và không follow token endpoint redirect sang origin lạ.

## 4. Token request: POST form-urlencoded, không phải JSON

Một yêu cầu đúng theo OAuth 2.0 client credentials thường như sau:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.partner.example
Authorization: Basic BASE64_OF_FORM_ENCODED_ID_COLON_SECRET
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=orders.read
~~~

`BASE64_OF_FORM_ENCODED_ID_COLON_SECRET` chỉ là placeholder, không phải client secret thật. Với OAuth 2.0 HTTP Basic client authentication, client ID và secret được mã hóa theo quy tắc form encoding thích hợp rồi ghép thành cặp username/password để Base64. **Base64 không mã hóa bảo mật**, do đó token endpoint phải dùng TLS và ứng dụng phải tránh log header Basic.

### 4.1. Form encoding đặc biệt quan trọng

Dữ liệu gửi trong body:

~~~text
grant_type=client_credentials
scope=orders.read
~~~

Nếu xin nhiều scope, giá trị `scope` chứa danh sách cách nhau bởi dấu cách. Khi form-encode, dấu cách thường trở thành `+`:

~~~text
grant_type=client_credentials&scope=orders.read+orders.status
~~~

Không gửi JSON:

~~~json
{"grant_type":"client_credentials","scope":"orders.read"}
~~~

trừ khi nhà cung cấp có extension rõ ràng. Không nối trực tiếp chuỗi được nhập vào form vì các ký tự `&`, `=`, `+`, `%` mang ý nghĩa đặc biệt.

### 4.2. Các phương thức xác thực client không đồng nhất với grant

| Phương thức | Cách chứng minh client identity | Chú ý |
| --- | --- | --- |
| `client_secret_basic` | HTTP Basic tại token endpoint | Shared secret, dễ tích hợp, phải rotation |
| `client_secret_post` | `client_id` và `client_secret` trong form body | Chỉ dùng nếu AS đăng ký/cho phép; body logs có rủi ro |
| `private_key_jwt` | JWT assertion ký bằng private key của client | Cần kiểm soát `aud`, `exp`, `jti`, rotation |
| mTLS client authentication | Chứng chỉ client và private key trong TLS | Quản lý PKI, cert rotation, gateway termination |
| Workload identity/federated assertion | Assertion ngắn hạn từ platform được AS tin cậy | Phụ thuộc hệ thống danh tính |

Đừng tự gửi **đồng thời Basic và client_secret_post** để “tăng khả năng tương thích”. OAuth yêu cầu client dùng một phương thức client authentication phù hợp cho mỗi token request.

### 4.3. Không gửi secret cho Resource Server

Sai:

~~~http
GET /v1/orders/A-42 HTTP/1.1
Host: orders.partner.example
Authorization: Basic CLIENT_ID_AND_SECRET
~~~

Đúng khi resource API yêu cầu Bearer:

~~~http
GET /v1/orders/A-42 HTTP/1.1
Host: orders.partner.example
Authorization: Bearer ACCESS_TOKEN_FROM_AS
~~~

Client secret được dùng để **xin** access token; access token được dùng để **truy cập** API. Hai thông tin không hoán đổi cho nhau.

## 5. Token response và vòng đời token

Ví dụ response thành công:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "EXAMPLE_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "orders.read"
}
~~~

| Trường | Ý nghĩa | Xử lý |
| --- | --- | --- |
| `access_token` | Credential để gọi Resource Server | Giữ bí mật, không in token |
| `token_type` | Thường `Bearer` | Chỉ dùng kiểu token client hỗ trợ |
| `expires_in` | TTL tính bằng **giây** | Refresh trước expiry, có clock-skew margin |
| `scope` | Các quyền thực tế được cấp nếu trả về | Không giả định luôn bằng scope đã xin |
| `refresh_token` | Không thường phát hành cho client credentials | Đa số M2M xin token mới bằng client credentials |

Theo OAuth 2.0, refresh token **không nên** được phát trong client credentials flow thông thường. Việc “refresh” trong cách nói vận hành thường có nghĩa **xin một access token mới bằng cùng grant**, không phải gửi `grant_type=refresh_token`.

`Cache-Control: no-store` có mục đích ngăn HTTP caches lưu token response. Ứng dụng vẫn có thể cần giữ **access token trong bộ nhớ được bảo vệ** để tái sử dụng trong thời gian hợp lệ; không cache response nguyên bản tại proxy/CDN, logs hoặc nơi phân tích traffic.

### 5.1. JWT hay opaque access token?

Client **không được giả định** access token luôn là JWT. Nó có thể là:

- Một chuỗi opaque mà Resource Server kiểm tra qua introspection hoặc hạ tầng riêng.
- Một JWT có chữ ký mà Resource Server xác minh theo issuer và trust configuration.
- Một định dạng khác theo token_type/profile đã thỏa thuận.

Client chỉ cần giữ token cẩn thận và gửi theo yêu cầu. Việc client tự decode JWT **không chứng minh token hợp lệ**, vì Resource Server mới là bên phải kiểm tra chữ ký/audience/expiry/revocation/quyền.

### 5.2. Resource Server kiểm tra nhiều hơn “token không hết hạn”

Thông thường Resource Server cần kiểm tra:

- `iss`: issuer tin cậy.
- `aud`: audience đúng API/resource.
- `exp` và time-based claims với clock skew có kiểm soát.
- Chữ ký, thuật toán và key đã tin cậy nếu là JWT.
- Scope/authority cần cho method và endpoint.
- Tenant/client identity và policy authorization theo hệ thống.
- Sender constraint nếu token bị ràng buộc với mTLS/DPoP key.

**Scope khác audience:** `orders.read` mô tả *được làm gì*, còn audience xác định token *dành cho hệ thống nào*. Token có scope đúng nhưng audience sai vẫn phải bị từ chối. Không tái sử dụng token của Orders cho Payments chỉ vì cùng một client ID.

### 5.3. Resource indicator vs audience extension

OAuth có **Resource Indicators** (RFC 8707) với tham số `resource` nếu AS hỗ trợ. Một số nhà cung cấp dùng `audience` như extension riêng:

~~~text
grant_type=client_credentials
scope=orders.read
resource=https://orders.partner.example
~~~

Không giả định `audience` và `resource` là hai tham số chuẩn tương đương. Đọc tài liệu AS và xác minh claim `aud` của token với yêu cầu Resource Server.

## 6. Lưu token: cache theo registration, scope và resource

Mỗi request gọi `POST /token` lại có thêm round trip, tăng latency và tải Authorization Server. Với M2M, token thường nên **được dùng lại** khi còn hợp lệ.

Cache key phải bao gồm ít nhất identity/authorization context liên quan:

~~~text
(authorization_server, client_registration, scope, resource_or_audience, tenant)
~~~

Nếu một client cần token `orders.read` và token `payments.write`, không gộp chúng vào một biến static duy nhất rồi gửi qua mọi client. Với multi-tenant system, tenant boundary phải được kiểm soát chặt để tránh cấp token của tenant A cho request tenant B.

### 6.1. Caching phải có safety margin

Nếu token có `expires_in=3600`, không nên chờ đúng giây thứ 3600 rồi mới refresh vì còn network latency và clock skew. Ví dụ xem token “cần refresh” trước expiry 30 giây.

Nhưng token `expires_in=10` không nên luôn trừ 30 giây — nó sẽ bị coi là hết hạn ngay và làm AS chịu token storm. Margin có thể được giới hạn theo tỷ lệ TTL (ví dụ tối đa 30 giây hoặc khoảng 10% TTL), với chính sách riêng cho extremely short-lived tokens.

**Đơn vị:** `expires_in` là giây, không phải milliseconds.

### 6.2. Đo TTL bằng đồng hồ đơn điệu

Trong một JVM, đo thời gian đã trôi bằng `System.nanoTime()` thay vì hiệu hai giá trị wall-clock có thể bị chỉnh bởi NTP. Token issuer có thể có clock skew; cần đo thực tế và tạo margin, nhưng không tự bỏ qua `exp`/expiry khi AS đang lỗi.

Nếu token response **không có expires_in**, đừng đoán TTL 24 giờ. Cần policy theo contract của AS hoặc một cách kiểm chứng phù hợp; nếu không thể xác nhận, tránh caching không kiểm soát.

### 6.3. Single-flight: một lần refresh cho nhiều concurrent calls

~~~mermaid
sequenceDiagram
    participant T1 as Thread A
    participant T2 as Thread B
    participant C as Token cache
    participant AS as Authorization Server
    T1->>C: accessToken()
    T2->>C: accessToken()
    C->>C: Token hết hạn, chỉ một thread refresh
    C->>AS: POST /token (một lần)
    AS-->>C: Token mới
    C-->>T1: Cùng access token
    C-->>T2: Cùng access token
~~~

Không triển khai kiểu “mỗi thread thấy expiry đều gọi token endpoint” vì khi 100 requests tới cùng lúc có thể tạo 100 lần xin token. Single-flight giúp giảm tải AS trong **một instance**; nếu hệ thống có 20 replicas thì vẫn có thể xảy ra 20 refresh gần thời điểm nhau. Khi số replicas lớn, kiểm tra quota/backoff/jitter mà không mở rộng phạm vi chia sẻ token quá mức cần thiết.

## 7. Java 17: ClientCredentialsTokenProvider đầy đủ

Ví dụ đồng bộ dưới đây dùng JDK `java.net.http.HttpClient` và Jackson Databind để parse JSON thật. Nó có:

- Token request POST form-urlencoded.
- HTTP Basic client authentication.
- Timeout/không follow redirect.
- Kiểm tra token response.
- Cache trong RAM với safety margin theo TTL.
- `volatile` + `synchronized` để single-flight refresh.
- Invalidation chỉ khi token cũ còn là token hiện tại.

**Giới hạn:** Đây là ví dụ giảng dạy; với ứng dụng Spring, Spring Security OAuth2 Client thường là lựa chọn thích hợp hơn vì có manager/authorized-client service. Mẫu Java dưới đây chưa bao gồm distributed cache, complete RFC challenge parser, body size cap trước khi đọc và hệ thống metric/rotation đầy đủ.

### 7.1. Implementation

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;
import java.util.Objects;
import java.util.concurrent.TimeUnit;

public final class ClientCredentialsTokenProvider {
    private final HttpClient http;
    private final URI tokenUri;
    private final String clientId;
    private final String clientSecret;
    private final String scope;
    private final ObjectMapper mapper = new ObjectMapper();

    private volatile CachedToken cached;

    private record CachedToken(
            String value, long createdNanos, long freshNanos) {
        boolean fresh() {
            return System.nanoTime() - createdNanos < freshNanos;
        }
    }

    public ClientCredentialsTokenProvider(
            HttpClient http, URI tokenUri,
            String clientId, String clientSecret, String scope) {
        this.http = Objects.requireNonNull(http);
        this.tokenUri = Objects.requireNonNull(tokenUri);
        this.clientId = Objects.requireNonNull(clientId);
        this.clientSecret = Objects.requireNonNull(clientSecret);
        this.scope = scope == null ? "" : scope;

        // Chỉ HTTPS production hoặc HTTP loopback cho unit tests.
        String scheme = tokenUri.getScheme();
        String host = tokenUri.getHost();
        boolean https = "https".equalsIgnoreCase(scheme);
        boolean loopback = "http".equalsIgnoreCase(scheme)
                && ("localhost".equalsIgnoreCase(host)
                    || "127.0.0.1".equals(host)
                    || "::1".equals(host));
        if (!https && !loopback) {
            throw new IllegalArgumentException(
                    "Token URI must be HTTPS");
        }
    }

    public String accessToken()
            throws IOException, InterruptedException {

        CachedToken current = cached;
        if (current != null && current.fresh()) {
            return current.value();
        }

        synchronized (this) {
            // Refresh thread khác có thể đã cập nhật cache.
            current = cached;
            if (current != null && current.fresh()) {
                return current.value();
            }

            CachedToken replacement = fetchToken();
            cached = replacement;
            return replacement.value();
        }
    }

    public synchronized void invalidateIfSame(String usedToken) {
        if (cached != null && cached.value().equals(usedToken)) {
            cached = null;
        }
    }

    private CachedToken fetchToken()
            throws IOException, InterruptedException {

        // OAuth 2.0 Basic: form-encode các thành phần riêng.
        String encodedId = URLEncoder.encode(
                clientId, StandardCharsets.UTF_8);
        String encodedSecret = URLEncoder.encode(
                clientSecret, StandardCharsets.UTF_8);

        String basic = Base64.getEncoder().encodeToString(
                (encodedId + ":" + encodedSecret)
                        .getBytes(StandardCharsets.UTF_8));

        String form = "grant_type=client_credentials";
        if (!scope.isBlank()) {
            form += "&scope=" + URLEncoder.encode(
                    scope, StandardCharsets.UTF_8);
        }

        HttpRequest request = HttpRequest.newBuilder(tokenUri)
                .timeout(Duration.ofSeconds(4))
                .header("Authorization", "Basic " + basic)
                .header("Content-Type",
                        "application/x-www-form-urlencoded")
                .header("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(form))
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

        // Không ghi Basic header hoặc token response body vào log.
        if (response.statusCode() != 200) {
            throw new IOException(
                    "Token endpoint HTTP " + response.statusCode());
        }

        String body = response.body();
        if (body == null || body.length() > 16_384) {
            throw new IOException("Invalid token response size");
        }
        // Giới hạn này ở sau khi buffer body. Production nên
        // giới hạn bytes sớm hơn bằng HTTP body handler phù hợp.

        JsonNode root = mapper.readTree(body);
        JsonNode token = root.path("access_token");
        JsonNode type = root.path("token_type");
        JsonNode ttl = root.path("expires_in");

        if (!token.isTextual() || token.textValue().isBlank()
                || !type.isTextual()
                || !"Bearer".equalsIgnoreCase(type.textValue())
                || !ttl.isIntegralNumber()) {
            throw new IOException("Malformed OAuth token response");
        }

        long expiresIn = ttl.longValue();
        // Một policy giới hạn TTL minh họa; cần theo AS contract.
        if (expiresIn < 2 || expiresIn > 604_800) {
            throw new IOException("Unexpected token expires_in");
        }

        long safety = Math.min(30L, Math.max(1L, expiresIn / 10));
        long usableSeconds = expiresIn - safety;

        return new CachedToken(
                token.textValue(),
                System.nanoTime(),
                TimeUnit.SECONDS.toNanos(usableSeconds));
    }
}
~~~

### 7.2. Ý nghĩa của từng ranh giới

**`accessToken()`** luôn trả một Bearer token đã được kiểm tra về hình thức và TTL. Khi cache còn fresh, không có HTTP call tới AS. Khi cache hết hạn, một thread giữ monitor và gọi AS; các threads khác chờ rồi dùng cache vừa cập nhật.

**`invalidateIfSame(usedToken)`** giúp tránh race: một HTTP 401 dùng token cũ `A` không được xóa token mới `B` do thread khác đã refresh.

**`expires_in`** không phải wall-clock expiration tuyệt đối; provider dùng monotonic elapsed time. Ví dụ giả định AS trả `expires_in` là số nguyên và yêu cầu tối thiểu 2 giây. Nếu provider không trả TTL theo cách này, phải bổ sung chính sách theo contract thay vì cache vô hạn.

**Token URI** phải HTTPS trên production; HTTP chỉ chấp nhận ở loopback phục vụ test. Trong ứng dụng thật còn cần allowlist hostname, TLS hostname verification, certificate trust, proxy policy và token endpoint redirect policy.

**Đừng lưu client secret trong source.** Chuyển secret vào constructor từ Spring config/secret manager, không in `toString`, không log exception kèm full request headers.

### 7.3. Khởi tạo HTTP client và provider

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient tokenHttp = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

ClientCredentialsTokenProvider provider =
        new ClientCredentialsTokenProvider(
                tokenHttp,
                URI.create("https://identity.partner.example/oauth2/token"),
                System.getenv("PARTNER_CLIENT_ID"),
                System.getenv("PARTNER_CLIENT_SECRET"),
                "orders.read");
~~~

Environment variables chỉ là nguồn cấu hình minh họa; platform secret manager, workload identity hoặc mounted secret có thể phù hợp hơn tùy hạ tầng. Ứng dụng nên **fail fast** nếu một biến bắt buộc bị thiếu, thay vì thử gọi AS bằng giá trị null.

## 8. Gắn Bearer token vào JDK HttpClient resource request

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient resourceHttp = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

String accessToken = provider.accessToken();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://orders.partner.example/v1/orders/A-42"))
        .timeout(Duration.ofSeconds(3))
        .header("Authorization", "Bearer " + accessToken)
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = resourceHttp.send(
        request, HttpResponse.BodyHandlers.ofString());

int status = response.statusCode();
if (status == 200) {
    String orderJson = response.body();
    // Parse và validate theo JSON contract.
} else {
    // Phân loại 401/403/404/429/5xx; không retry mù.
}
~~~

Tại Resource Server, chỉ gửi **Bearer token**, không gửi `client_secret`. Với token của Orders, không dùng cùng token đó cho Payments trừ khi **audience/scope/contract** cho phép.

### 8.1. Không tự gửi token tới destination tùy ý

Một HttpClient có thể gọi nhiều hosts. Nếu phương thức nhận URI từ người dùng hoặc từ response `Location`, phải kiểm tra:

- Scheme HTTPS; không downgrade sang HTTP.
- Host và port trong allowlist.
- Redirect cross-origin không mang Authorization header sang host ngoài.
- DNS/proxy/SSRF policy.
- Credential và audience đúng cho resource cụ thể.

Việc gắn Bearer vào một request mà không kiểm tra destination có thể biến HTTP client thành **credential exfiltration primitive**. Với service-to-service, nên tạo client wrapper riêng từng upstream.

## 9. Hai lớp quyền: scope và audience

Một ví dụ:

~~~text
client_id = inventory-worker
requested_scope = orders.read
resource/audience = https://orders.partner.example
~~~

Client có thể nhận token hợp lệ nhưng vẫn bị từ chối khi:

- Scope thiếu `orders.write` cho POST/PUT.
- Audience dành cho Resource Server khác.
- Issuer không thuộc các identity providers mà Resource Server tin cậy.
- Token đã hết hạn, bị thu hồi hoặc sai chữ ký.
- Client hoặc tenant không được phép truy cập đơn cụ thể.

**Scope là điều kiện cần, không luôn đủ.** Resource Server vẫn phải thực thi per-object/tenant authorization. Không chỉ kiểm tra token có chuỗi `orders.read` rồi cho truy cập mọi order.

### 9.1. Không tăng scope chỉ để sửa 403

HTTP 403 `insufficient_scope` thường yêu cầu **quyết định cấp quyền** mới ở hệ thống danh tính và resource policy. Không tự thêm `payments.write` vào token request để vượt qua lỗi nếu client chưa được cấp quyền. Với multi-tenant, scope rộng có thể làm tăng blast radius khi token bị lộ.

### 9.2. Opaque vs JWT: client không cần tự parse quyền từ token

Nếu ứng dụng client cần biết được cấp scope nào, ưu tiên trường `scope` của token response (nếu có) và contract. Client không nên quyết định “token hợp lệ” chỉ bằng việc Base64-decode JWT payload mà không kiểm tra chữ ký. RS chịu trách nhiệm xác minh token; client chỉ cần gửi credential theo đúng định dạng và policy.

## 10. Token errors và resource errors khác nhau

### 10.1. Lỗi token endpoint

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
~~~

| Lỗi token request | Nguyên nhân thường gặp | Chính sách |
| --- | --- | --- |
| `invalid_request` | Sai form/missing param | Sửa request, không retry y nguyên |
| `invalid_client` | ID/secret/cert/assertion không hợp lệ | Sửa credential/rotation/config |
| `unauthorized_client` | Client không được phép dùng grant | Sửa registration/quyền |
| `unsupported_grant_type` | AS không hỗ trợ grant | Sửa hợp đồng |
| `invalid_scope` | Scope không hợp lệ/vượt quyền | Sửa registration/scope |
| HTTP 429 | AS rate-limited | Respect `Retry-After`, backoff và deadline |
| HTTP 503 | AS không sẵn sàng | Retry có giới hạn nếu policy cho phép |
| TLS trust/hostname error | Lỗi trust/cấu hình | Không retry liên tục; điều tra bảo mật |

Token request failure là lỗi **Authorization Server/upstream identity**. Đừng gắn nó vào circuit breaker hoặc dashboard “Orders API HTTP 503” chỉ vì Orders request phía ngoài thất bại.

### 10.2. Lỗi protected resource

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
~~~

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.write"
~~~

| Resource result | Ý nghĩa điển hình | Hành động |
| --- | --- | --- |
| 200/201/204 | API trả kết quả hợp lệ | Xử lý body/status theo contract |
| 400/415 | URI/body/Content-Type sai | Sửa request, không refresh token |
| 401 `invalid_token` | Token bị từ chối | Có thể invalidate/reacquire **một lần** cho GET |
| 401 thiếu Authorization | Token interceptor chưa chạy | Sửa wiring, không retry vô hạn |
| 403 `insufficient_scope` | Thiếu quyền | Điều tra grant/scope/authorization |
| 404 | Không tìm thấy tài nguyên hoặc policy che thông tin | Không tự giả định token hết hạn |
| 409/412/422 | Conflict/business semantics | Không refresh y nguyên |
| 429 | Quota bị vượt | Rate limiter/backoff/Retry-After |
| 502/503/504 | Resource/gateway lỗi | Retry có budget khi operation an toàn |
| Read timeout/reset sau POST | Kết quả chưa xác định | Idempotency/status query/reconciliation |

**401 không luôn do expiration**: audience/issuer sai, chữ ký không tin cậy hoặc token revoked cũng có thể khiến 401. **403 không phải refresh signal chung**: xin token mới với cùng scope có thể trả lại token tương đương, không giải quyết thiếu quyền.

## 11. Chính sách 401 invalid_token có giới hạn

Với **GET idempotent**, một chiến lược thận trọng:

1. Lấy token từ cache, gửi GET.
2. Nếu response 200, xử lý bình thường.
3. Nếu 401 và `WWW-Authenticate` thực sự báo `invalid_token` theo contract, xem xét invalidation.
4. Gọi `invalidateIfSame(tokenDaDung)` để tránh xóa token mới của thread khác.
5. Acquire token lại và phát **cùng GET tối đa một lần** nếu còn total deadline.
6. Nếu vẫn 401, dừng và báo lỗi xác thực; không lặp vô hạn.
7. Không dùng cùng nhánh này cho POST payment nếu chưa bảo đảm idempotency/đối soát.

~~~java
// Pseudocode đặt trong method orchestration.
String used = provider.accessToken();
HttpResponse<String> first = sendSafeGetWithToken(used);

if (first.statusCode() == 401
        && hasBearerInvalidTokenChallenge(first.headers())) {
    provider.invalidateIfSame(used);
    String newToken = provider.accessToken();
    return sendSafeGetWithToken(newToken);  // Tối đa 1 retry.
}
return first;
~~~

`sendSafeGetWithToken` và `hasBearerInvalidTokenChallenge` là helpers do ứng dụng định nghĩa, **không phải API JDK**. Phải parse `WWW-Authenticate` theo grammar của header, hỗ trợ multiple challenges và không chỉ tìm substring `"token"`. Không retry 401 do incorrect audience/issuer hoặc registration cho tới khi điều tra.

### 11.1. Token refresh không giải quyết POST timeout

Nếu `POST /payments` đã gửi body rồi response bị mất, server có thể **đã commit thanh toán**. Xin token mới chỉ thay credential, **không** trả lời payment có thành công hay chưa. Caller nên ghi `OUTCOME_UNKNOWN`/`PENDING_VERIFICATION` và truy vấn trạng thái theo operation ID, hoặc retry chỉ khi đối tác thực thi idempotency key đúng contract.

### 11.2. Retry-After thuộc lỗi nào?

AS hoặc RS có thể trả 429/503 và `Retry-After`. Header có thể là số giây hoặc HTTP-date. Một retry policy phải giới hạn max attempts, backoff/jitter, rate limit và **total business deadline**. Nếu server yêu cầu chờ lâu hơn deadline, dừng/defer; không retry sớm trái chỉ dẫn chỉ để đủ số attempts.

## 12. Spring Boot/Spring Security OAuth2 Client

Trong ứng dụng Spring, thường nên dùng **Spring Security OAuth2 Client** thay vì tự triển khai mọi chi tiết token cache/authorized client. Cấu hình phụ thuộc phiên bản Boot/Security; ví dụ sau dành cho Spring Boot 3.x với Spring Security 6.x tương thích.

Dependency thông dụng:

~~~text
org.springframework.boot:spring-boot-starter-oauth2-client
~~~

### 12.1. Client registration

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          partner-orders:
            provider: partner-identity
            client-id: ${PARTNER_CLIENT_ID}
            client-secret: ${PARTNER_CLIENT_SECRET}
            authorization-grant-type: client_credentials
            client-authentication-method: client_secret_basic
            scope:
              - orders.read
        provider:
          partner-identity:
            token-uri: https://identity.partner.example/oauth2/token
~~~

Trong deployment, `${PARTNER_CLIENT_ID}`/`${PARTNER_CLIENT_SECRET}` phải được cấp bằng secret manager/config an toàn. Với Spring Boot, có thể dùng environment property placeholders được resolve tại runtime, không commit giá trị bí mật thật. Mỗi registration phải gắn với một client identity/scope/audience policy cụ thể.

**Đừng dùng annotation của user login/authorization code một cách máy móc.** Service gọi API không có servlet user session cần một authorized-client manager phù hợp với service context.

### 12.2. Manager cho background service, không cần HTTP request inbound

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.AuthorizedClientServiceOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;

@Configuration(proxyBeanMethods = false)
public class PartnerOauthConfig {

    @Bean
    OAuth2AuthorizedClientManager partnerAuthorizedClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService authorizedClients) {

        var manager =
                new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                        registrations, authorizedClients);

        manager.setAuthorizedClientProvider(
                OAuth2AuthorizedClientProviderBuilder.builder()
                        .clientCredentials()
                        .build());

        return manager;
    }
}
~~~

`OAuth2AuthorizedClientManager` có nhiệm vụ authorize/re-authorize một client registration. Với client credentials, truyền một `principal` ổn định như `orders-integration` để làm khóa authorized-client storage. Principal trong ngữ cảnh này **không đại diện người dùng đang đăng nhập**.

Không tạo manager/authorized-client-service mới cho mỗi HTTP request. Khi có nhiều tenants với credentials riêng, phải thiết kế storage/key phân tách đúng tenant và không chia sẻ token sai scope.

### 12.3. Gắn token vào Spring RestClient

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.web.client.RestClient;

@Bean("ordersRestClient")
RestClient ordersRestClient(
        OAuth2AuthorizedClientManager manager) {

    return RestClient.builder()
            .baseUrl("https://orders.partner.example")
            .requestInterceptor((request, body, execution) -> {
                var authorization =
                        OAuth2AuthorizeRequest
                                .withClientRegistrationId("partner-orders")
                                .principal("orders-integration")
                                .build();

                OAuth2AuthorizedClient authorized =
                        manager.authorize(authorization);

                if (authorized == null) {
                    throw new IllegalStateException(
                            "OAuth2 authorization unavailable");
                }

                request.getHeaders().setBearerAuth(
                        authorized.getAccessToken().getTokenValue());

                return execution.execute(request, body);
            })
            .build();
}
~~~

Đoạn `@Bean` là **method cần đặt trong class @Configuration**, không phải Java source file độc lập. Đây là cách minh họa truyền token qua interceptor không phụ thuộc một tiện ích auto-injection cụ thể của release mới hơn.

Sử dụng:

~~~java
OrderView order = ordersRestClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .body(OrderView.class);
~~~

`OrderView` và `ordersRestClient` là các kiểu/bean ứng dụng. REST client vẫn cần được cấu hình pool/timeout, error handling, destination allowlist và observation. **Không** dùng bearer interceptor này cho một RestClient có thể gửi tới URL tùy ý; redirect cross-origin cũng cần chặn/kiểm soát để tránh rò token.

### 12.4. Tác động của token acquisition đến latency

Khi token còn hạn, manager có thể lấy lại authorized client đã lưu. Khi token cần cấp mới, interceptor có thể kích hoạt **HTTP call tới Authorization Server trước khi gửi GET Orders**. Phải đo riêng:

- Thời gian chờ token manager/cache.
- Thời gian xin token từ AS.
- Thời gian lấy connection/sent request tới Orders.
- Thời gian đọc/decode Orders response.
- Tổng deadline của nghiệp vụ.

Không gán lỗi AS 503 vào breaker Orders và không giả định 100 requests đồng thời chỉ tạo một token call nếu authorized-client storage/provider không được kiểm thử single-flight theo version.

## 13. Spring WebClient/reactive OAuth2 Client

Spring WebClient non-blocking không nên gọi một token provider đồng bộ bằng `HttpClient.send(...)` trên Reactor Netty event loop. Spring Security cung cấp reactive authorized-client manager và filter function phù hợp.

### 13.1. Reactive service-style manager

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.registration.ReactiveClientRegistrationRepository;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientService;

@Configuration(proxyBeanMethods = false)
public class ReactivePartnerOauthConfig {

    @Bean
    ReactiveOAuth2AuthorizedClientManager reactivePartnerManager(
            ReactiveClientRegistrationRepository registrations,
            ReactiveOAuth2AuthorizedClientService authorizedClients) {

        var manager =
                new AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager(
                        registrations, authorizedClients);

        manager.setAuthorizedClientProvider(
                ReactiveOAuth2AuthorizedClientProviderBuilder.builder()
                        .clientCredentials()
                        .build());

        return manager;
    }
}
~~~

### 13.2. WebClient filter theo registration

~~~java
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.web.reactive.function.client.ServerOAuth2AuthorizedClientExchangeFilterFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

ServerOAuth2AuthorizedClientExchangeFilterFunction oauthFilter =
        new ServerOAuth2AuthorizedClientExchangeFilterFunction(
                reactivePartnerManager);

WebClient ordersWebClient = WebClient.builder()
        .baseUrl("https://orders.partner.example")
        .filter(oauthFilter)
        .build();

Mono<OrderView> order = ordersWebClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .attributes(ServerOAuth2AuthorizedClientExchangeFilterFunction
                .clientRegistrationId("partner-orders"))
        .retrieve()
        .bodyToMono(OrderView.class);
~~~

Đây là **fragment** giả định `reactivePartnerManager` đã được inject và `OrderView` là DTO. Cách gắn `clientRegistrationId` tường minh giúp giảm nguy cơ lấy nhầm token của client registration khác.

**Reactive retry:** `retryWhen` có thể resubscribe HTTP source. Nếu AS token cache miss và nhiều subscriptions retry đồng thời, có thể xảy ra refresh storm. Chính sách phải bao cả resource retry, token acquisition budget và cancellation. Không block event loop bằng `Thread.sleep` hoặc đồng bộ hóa giữ lock trong khi gọi network.

## 14. Spring Cloud OpenFeign: RequestInterceptor và phạm vi sử dụng

Với Feign, một `RequestInterceptor` có thể thêm Bearer token trước mỗi request:

~~~java
import feign.RequestInterceptor;
import org.springframework.context.annotation.Bean;

import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;

// Fragment trong class cấu hình riêng cho @FeignClient:
@Bean
RequestInterceptor partnerBearer(
        OAuth2AuthorizedClientManager manager) {

    return template -> {
        var authorized = manager.authorize(
                OAuth2AuthorizeRequest
                        .withClientRegistrationId("partner-orders")
                        .principal("orders-integration")
                        .build());

        if (authorized == null) {
            throw new IllegalStateException(
                    "No OAuth2 authorized client");
        }

        template.header("Authorization",
                "Bearer " + authorized.getAccessToken()
                        .getTokenValue());
    };
}
~~~

Không đưa bean `RequestInterceptor` vào Spring component scan chung nếu chỉ intended cho **một** Feign client: cấu hình Feign có thể trở thành global và gửi token của Orders sang Payments. Đặt config đúng phạm vi theo `@FeignClient(configuration=...)` và kiểm tra effective interceptors của phiên bản đang dùng.

**Feign Retryer không phải OAuth refresh.** Feign core và Spring Cloud OpenFeign có defaults retry khác nhau; 401 cần policy xác thực riêng, còn POST đã gửi body không được retry mù khi response mất.

## 15. AS và Resource Server có timeout/bulkhead khác nhau

Khi một token hết hạn, client có thể phải gọi AS trước khi gọi business API. Nếu AS bị lỗi/giới hạn QPS, toàn bộ nghiệp vụ có thể thất bại dù Resource Server hoạt động bình thường.

| Tài nguyên | Authorization Server | Resource Server |
| --- | --- | --- |
| HTTP pool | Pool/connection budget riêng nếu cần | Pool per-upstream |
| Concurrent calls | Giới hạn refresh / single-flight | In-flight bulkhead theo nghiệp vụ |
| Timeout | Token acquisition budget | Connect/read/body budget |
| Retry | Chỉ lỗi transient/429/503 có giới hạn | Phân loại status và idempotency |
| Circuit breaker | Theo health AS | Theo health resource API |
| Rate limit | Token endpoint quota | Request/operation quota |
| Metrics | Token latency/errors/cache hit | Resource latency/status/retries |

**Business deadline** phải bao gồm cả token acquisition, resource request, backoff và retry. Ví dụ SLA 5 giây nhưng token request timeout 4 giây và resource read timeout 4 giây thì dễ vượt SLA nếu không có deadline chung.

Không retry `invalid_client` hoặc `invalid_scope` liên tục: chúng thường là lỗi config/quyền không tự hồi phục. Với 429/503 và `Retry-After`, respect chỉ dẫn và deadline, đừng gây AS stampede.

## 16. Kiểm thử thực tế với MockWebServer

Dùng `com.squareup.okhttp3:mockwebserver:4.12.0` (test scope), JUnit 5 và Jackson Databind. Tất cả credentials ở đây đều **giả**; HTTP không mã hóa chỉ chạy trên `127.0.0.1` phục vụ test.

### 16.1. Một token request cho hai GET

~~~java
import static org.junit.jupiter.api.Assertions.*;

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

class ClientCredentialsTest {

    @Test
    void tokenIsCachedAndUsedOnlyAsBearerOnResource()
            throws Exception {

        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"access_token\":\"fake-A\","
                            + "\"token_type\":\"Bearer\","
                            + "\"expires_in\":3600}"));

            server.enqueue(new MockResponse()
                    .setResponseCode(200).setBody("order-1"));
            server.enqueue(new MockResponse()
                    .setResponseCode(200).setBody("order-2"));

            HttpClient http = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            var provider = new ClientCredentialsTokenProvider(
                    http,
                    URI.create(server.url("/token").toString()),
                    "test-client", "test-secret", "orders.read");

            for (int i = 1; i <= 2; i++) {
                String token = provider.accessToken();

                HttpRequest req = HttpRequest.newBuilder(
                        URI.create(
                                server.url("/v1/orders/" + i).toString()))
                        .timeout(Duration.ofSeconds(2))
                        .header("Authorization", "Bearer " + token)
                        .GET()
                        .build();

                var response = http.send(
                        req, HttpResponse.BodyHandlers.ofString());
                assertEquals(200, response.statusCode());
                assertEquals("order-" + i, response.body());
            }

            assertEquals(3, server.getRequestCount());

            RecordedRequest tokenReq =
                    server.takeRequest(1, TimeUnit.SECONDS);
            RecordedRequest get1 =
                    server.takeRequest(1, TimeUnit.SECONDS);
            RecordedRequest get2 =
                    server.takeRequest(1, TimeUnit.SECONDS);

            assertNotNull(tokenReq);
            assertNotNull(get1);
            assertNotNull(get2);

            assertEquals("POST", tokenReq.getMethod());
            assertEquals("/token", tokenReq.getPath());
            assertTrue(tokenReq.getHeader("Authorization")
                    .startsWith("Basic "));
            assertEquals(
                    "application/x-www-form-urlencoded",
                    tokenReq.getHeader("Content-Type"));

            String form = tokenReq.getBody().readUtf8();
            assertTrue(form.contains("grant_type=client_credentials"));
            assertTrue(form.contains("scope=orders.read"));

            assertEquals("Bearer fake-A",
                    get1.getHeader("Authorization"));
            assertEquals("Bearer fake-A",
                    get2.getHeader("Authorization"));
            assertFalse(get1.getHeader("Authorization")
                    .startsWith("Basic "));
        } finally {
            server.shutdown();
        }
    }
}
~~~

Test chứng minh **1 token POST + 2 resource GET**, đúng client auth ở token endpoint, đúng Bearer header cho API và không gửi secret theo request resource. Chỉ kiểm tra status 200 không đủ; phải đọc `RecordedRequest` để kiểm tra method/headers/form.

### 16.2. Kiểm tra Base64 của Basic

Khi muốn test chính xác ký tự đặc biệt, kiểm tra client ID/secret có dấu hai chấm, dấu cộng và Unicode. Test nên:

1. Đọc header Basic tại token endpoint.
2. Bỏ prefix `Basic ` và Base64-decode.
3. Tách đúng phần username/password đã **form-encoded**.
4. So sánh với `URLEncoder.encode(clientId, UTF_8)` và `URLEncoder.encode(clientSecret, UTF_8)`.
5. Không in secret thật ra stdout khi assertion fail.

Ví dụ fragment:

~~~java
String header = tokenReq.getHeader("Authorization");
assertNotNull(header);
assertTrue(header.startsWith("Basic "));

String decoded = new String(
        java.util.Base64.getDecoder().decode(
                header.substring("Basic ".length())),
        java.nio.charset.StandardCharsets.UTF_8);

String expected =
        java.net.URLEncoder.encode("a:b+ç",
                java.nio.charset.StandardCharsets.UTF_8)
        + ":"
        + java.net.URLEncoder.encode("s:e+c",
                java.nio.charset.StandardCharsets.UTF_8);

assertEquals(expected, decoded);
~~~

Đây là fragment sử dụng `tokenReq` giả định test khởi tạo provider với đúng ID/secret ở `expected`; không phải Java class độc lập. Dữ liệu chỉ là fake secret test.

### 16.3. Test single-flight dưới tải concurrent

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.util.ArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class TokenConcurrentTest {

    @Test
    void eightCallersTriggerOnlyOneRefresh() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        var executor = Executors.newFixedThreadPool(8);

        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"access_token\":\"fake-A\","
                            + "\"token_type\":\"Bearer\","
                            + "\"expires_in\":3600}"));

            var provider = new ClientCredentialsTokenProvider(
                    HttpClient.newHttpClient(),
                    URI.create(server.url("/token").toString()),
                    "test-client", "test-secret", "orders.read");

            CountDownLatch start = new CountDownLatch(1);
            ArrayList<Future<String>> futures = new ArrayList<>();

            for (int i = 0; i < 8; i++) {
                futures.add(executor.submit(() -> {
                    start.await();
                    return provider.accessToken();
                }));
            }

            start.countDown();
            for (var future : futures) {
                assertEquals("fake-A",
                        future.get(3, TimeUnit.SECONDS));
            }

            assertEquals(1, server.getRequestCount());
        } finally {
            executor.shutdownNow();
            server.shutdown();
        }
    }
}
~~~

Đây là một concurrency test trên socket loopback, không chỉ mock `accessToken()`. Nó cho thấy single-flight trong **một provider instance**. Khi có 20 pods, mỗi pod vẫn có thể refresh riêng; cần budget AS phù hợp. Trong CI quá tải, tăng timeout latches/future hợp lý thay vì phụ thuộc `Thread.sleep(50)` để “đợi concurrency”.

### 16.4. Test các loại lỗi

| Kịch bản | Response mock | Điều cần xác minh |
| --- | --- | --- |
| Token `invalid_client` | 401 JSON | Không trả cached token rỗng, không retry mù |
| Token `invalid_scope` | 400 JSON | Sửa registration/scope |
| Token 429 | 429 + Retry-After | Không tạo refresh storm |
| Token 503 | 503 | AS metrics/circuit breaker riêng |
| Thiếu `token_type` | 200 JSON thiếu field | Reject response sai |
| Token type không phải Bearer | 200 `token_type=MAC` | Không gắn token như Bearer |
| Sai `expires_in` | 200 negative/string | Không cache sai |
| Token response quá lớn | 200 body lớn | Size limit và memory safety |
| Redirect token endpoint | 302 tới host ngoài | Không gửi secret sang origin lạ |
| Resource 401 invalid_token | 401 WWW-Authenticate | Invalidate đúng token, retry GET có giới hạn |
| Resource 403 insufficient_scope | 403 | Không refresh liên tục |
| Resource 404 | 404 | Không tự coi là token expired |
| POST timeout sau body | Server đã ghi transaction | Không retry mù, phải đối soát |

### 16.5. Test token expiration không phụ thuộc sleep dài

Để kiểm tra khi gần expiry, có thể refactor provider nhận một **monotonic ticker** injectable. Test dùng fake ticker:

- Token có TTL 120 giây và margin 12 giây.
- Sau 100 giây fake elapsed, cache vẫn được dùng.
- Sau 109 giây, provider reacquire token mới.
- Khi reacquire lỗi, không publish token không hợp lệ.

Không dùng sleep hàng phút trong unit test; timing trong CI sẽ flaky. Cũng nên kiểm tra refresh race: thread nhận 401 của token `A` không được invalidate token `B` do thread khác vừa lấy.

## 17. Security hardening và secret rotation

### 17.1. HTTPS và destination control

Token endpoint và resource endpoint phải đi qua TLS phù hợp. Không tắt certificate validation để “sửa” handshake failure. Dùng TLS hostname verification, CA trust store được quản trị, proxy policy và destination allowlist.

**Tắt hoặc kiểm soát redirect tự động** đặc biệt khi request chứa `Authorization`. Một redirect từ Orders API sang domain không đáng tin không được nhận bearer token. Tương tự, token POST không được mang client secret sang một host do Location hoặc user input chỉ định.

### 17.2. Quản lý shared secret

- Không commit `client_secret`/private key vào repo.
- Dùng secret manager/credential injection theo deployment.
- Không truyền secret qua query string hoặc command-line args dễ lộ trong process list.
- Có rotation schedule và emergency revoke plan.
- Nếu AS cho phép overlap, triển khai secret mới trước khi thu hồi secret cũ.
- Xác nhận các replicas được rollout trước khi revoke.
- Theo dõi `invalid_client` spikes sau rotation.
- Access token đã cấp có thể tiếp tục hợp lệ đến expiry hoặc khi bị revoke theo policy AS; đổi secret **không luôn làm token cũ mất hiệu lực ngay**.

### 17.3. Sender-constrained tokens

Bearer token thường có tính chất “ai sở hữu token thì có thể sử dụng trong phạm vi hợp lệ”. Khi rủi ro token theft cao, cân nhắc **mTLS-bound access tokens** hoặc **DPoP** nếu AS/RS hỗ trợ. Phân biệt:

- mTLS xác thực client với AS.
- Access token bị ràng buộc với certificate/key tại RS.

Hai khái niệm liên quan nhưng không tự tương đương. Nếu dùng proxy/service mesh, cần bảo vệ TLS termination, certificate forwarding và các trust headers.

### 17.4. Không log token hoặc Basic credentials

Tránh bật full request/response logging trên token endpoint và protected API. Không ghi:

- `Authorization: Basic ...`.
- `Authorization: Bearer ...`.
- Raw token response hoặc `access_token`.
- Client secret, private key, JWT nguyên bản.
- URL chứa token hoặc secret.
- Error messages chứa header/body nhạy cảm.

Có thể log **registration name, AS/RS logical names, status class, OAuth error code đã chuẩn hóa, thời gian token acquisition, cache hit/miss**; không thêm token/secret vào metric labels.

## 18. Observability và phân tích sự cố

| Chỉ số | Nguồn | Ý nghĩa |
| --- | --- | --- |
| `oauth.token.acquire.duration` | Client/AS | Token endpoint đang chậm không? |
| `oauth.token.acquire.errors` | Client/AS | `invalid_client`, 429, 503 |
| `oauth.token.cache.hit` | Token manager | Có xin token quá thường xuyên? |
| `oauth.token.refresh.count` | Cache/provider | Có refresh storm không? |
| `oauth.token.singleflight.wait` | Local cache | Có nhiều callers chờ cùng refresh? |
| `http.client.duration` | Resource client | Orders/Payments API chậm? |
| `http.client.status_class` | Resource client | 401/403/429/5xx tăng? |
| `http.client.attempts` | Retry owner | Có retry amplification? |
| `pool.pending` | HTTP transport | Pool bị nghẽn trước khi gửi? |
| `bulkhead.rejected` | Admission controller | In-flight quá tải? |
| `oauth.registration.errors` | Config/AS | Scope/client auth sai? |

Các tên metric là **mẫu đề xuất**, không khẳng định Spring/Micrometer tạo sẵn tất cả. Tag nên có cardinality thấp: `registration=partner-orders`, `grant_type=client_credentials`, `downstream=orders`, `status=401`. Không dùng access token, client secret, raw URL chứa PII, user ID hay transaction ID làm metric labels.

### 18.1. Bốn tình huống vận hành

**AS 503, RS vẫn khỏe:** request có token cached còn hạn có thể tiếp tục; request cần token mới sẽ lỗi. Không kết luận Orders API chết.

**Resource 401 tăng sau rotation:** kiểm tra issuer/audience/token cache/interceptor; không tự retry token vô hạn. Có thể token của các replicas đang cũ.

**Resource 403 tăng sau deploy:** xem scope, permission, tenant mapping và grant policy. Không tùy tiện tăng quyền.

**Token POST tăng gấp QPS resource:** nghi refresh storm/cache key sai hoặc tất cả requests đều xin token mới. Đo cache hit và concurrency trước khi tăng connection pool.

## 19. Những nhầm lẫn thường gặp

**“Client credentials đại diện user.”** Sai; nó đại diện client/workload và quyền của ứng dụng.

**“Bearer token chính là client secret.”** Sai; client secret dùng tại token endpoint, access token dùng tại resource API.

**“POST /token gửi JSON theo mặc định.”** Không theo OAuth 2.0 client credentials chuẩn; dùng form-urlencoded.

**“Base64 Basic đã mã hóa bí mật.”** Sai; Base64 không bảo vệ credential nếu header bị lộ.

**“Access token luôn là JWT.”** Không. Token có thể opaque; RS phải xác minh.

**“Scope và audience là một.”** Sai; scope mô tả quyền, audience là API đích.

**“Có orders.read thì dùng được ở mọi API.”** Không; issuer/audience/tenant/resource policy vẫn phải đúng.

**“Mỗi GET nên lấy một token mới.”** Không; cache token còn hiệu lực, giới hạn refresh.

**“expires_in đo bằng milliseconds.”** Sai; nó đo bằng giây.

**“Client credentials bắt buộc có refresh_token.”** Không; thường xin access token mới bằng chính grant.

**“401 luôn nghĩa token hết hạn.”** Không; có thể issuer/audience/signature/config sai.

**“403 có thể sửa bằng refresh token như 401.”** Thường không; thiếu scope/quyền cần sửa grant policy.

**“Token endpoint lỗi thì Orders API bị lỗi.”** Chưa chắc; AS và RS là hai upstream riêng.

**“Một interceptor Bearer dùng toàn cục cho mọi URL là an toàn.”** Sai; có thể rò token qua redirect/SSRF/dynamic URI.

**“Spring có OAuth2 starter thì RestClient tự đính token cho mọi call.”** Không mặc nhiên; cần authorized-client manager/interceptor hoặc integration phù hợp.

**“WebClient retryWhen tự refresh token đúng mọi 401.”** Không; retry subscription khác với OAuth reauthorization.

**“Refresh token rồi retry POST mất response sẽ không trùng.”** Sai; server có thể đã commit side effect trước khi response mất.

**“Client secret rotation làm tất cả token cũ lập tức bị vô hiệu.”** Không nhất thiết; phụ thuộc AS/revocation/TTL.

**“Không log body là đủ để không lộ token.”** Chưa đủ; Authorization headers, URLs, exceptions và traces cũng có thể lộ secret.

## 20. Checklist triển khai production

- [ ] Dùng client credentials cho confidential M2M workload, không cho public client giữ secret.
- [ ] Phân biệt client identity với end-user delegation.
- [ ] Định nghĩa AS và RS endpoints theo allowlist, chỉ HTTPS production.
- [ ] Không follow token endpoint redirect không được kiểm soát.
- [ ] Dùng đúng `grant_type=client_credentials` và form-urlencoded request.
- [ ] Client authentication đúng registration: Basic, mTLS hoặc signed assertion.
- [ ] Không gửi đồng thời nhiều phương thức client authentication.
- [ ] Không gửi `client_secret` tới Resource Server.
- [ ] Bearer token chỉ gắn cho đúng destination/audience.
- [ ] Scope được cấp ở mức tối thiểu, tách read/write khi cần.
- [ ] RS kiểm tra issuer, audience, expiry, signature/introspection, scope và tenant authorization.
- [ ] Token cache key chứa đủ registration/scope/resource/tenant.
- [ ] TTL tính bằng giây, refresh sớm với safety margin hợp lý.
- [ ] Cache thread-safe và có single-flight.
- [ ] Không dùng token đã hết hạn như fallback chung khi AS lỗi.
- [ ] Secret lưu trong secret manager/env injection được bảo vệ, có rotation/revocation plan.
- [ ] Tách token endpoint timeout/breaker/metrics khỏi resource API.
- [ ] Business deadline bao gồm token acquisition, resource call và retries.
- [ ] Phân biệt `invalid_client`/`invalid_scope` với AS 429/503.
- [ ] 401 invalid_token chỉ refresh/retry có giới hạn cho operation phù hợp.
- [ ] 403 insufficient_scope không refresh vô hạn.
- [ ] POST side effect cần idempotency/reconciliation khi mất response.
- [ ] Reactive pipelines không block event loop khi xin token/retry.
- [ ] Test token request Basic/form, Bearer header, caching và concurrency.
- [ ] Test 401/403, invalid_client, scope mismatch, redirect, rotation.
- [ ] Không log Basic, Bearer, token response, private key hoặc credential trong tracing/metrics.

## 21. Bài tập thực hành

1. Vẽ sequence diagram AS/RS/client cho `GET /v1/orders/A-42` và giải thích credential nào đi tới endpoint nào.
2. Gửi token POST với `grant_type=client_credentials` và scope `orders.read` dưới dạng form; giải thích vì sao JSON khác chuẩn.
3. Test Basic auth khi client ID/secret có dấu hai chấm, dấu cộng và Unicode.
4. Cấu hình hai registrations `orders.read` và `payments.write`; thiết kế cache key tránh dùng nhầm audience.
5. Chạy MockWebServer: một token POST cấp token phục vụ hai resource GET, kiểm tra số request.
6. Thêm giả lập expiry qua fake monotonic clock để test refresh mà không dùng sleep hàng phút.
7. Bật 20 concurrent callers vào một provider và xác nhận single-flight.
8. Mô phỏng token endpoint `invalid_client`/`invalid_scope`, kiểm tra ứng dụng không retry vô hạn.
9. Mô phỏng AS 429/503, thêm retry budget/backoff/Retry-After.
10. Tạo Spring Boot OAuth2 client registration + service-style manager và RestClient interceptor.
11. Tạo reactive manager + WebClient OAuth filter; kiểm tra không block event loop.
12. Tạo Feign RequestInterceptor scoped riêng cho Orders, xác minh không gửi token sang client khác.
13. Mô phỏng resource 401 invalid_token, invalidate token đã dùng, reacquire đúng một lần cho GET.
14. Mô phỏng resource 403 insufficient_scope, không refresh mù.
15. Kiểm tra redirect sang host khác không truyền Authorization.
16. Giả lập POST payment mất response sau commit; giải thích vì sao token mới không sửa được kết quả nghiệp vụ chưa xác định.
17. Thiết kế secret rotation có overlap giữa nhiều replicas và dashboard theo dõi auth failures.

### Câu hỏi tự kiểm tra

**1.** Khi nào nên dùng client credentials?  
**Đáp án:** Khi một confidential client/service cần gọi API bằng danh tính và quyền của chính ứng dụng, không có user tương tác trực tiếp.

**2.** Client secret và access token khác nhau thế nào?  
**Đáp án:** Client secret dùng xác thực với Authorization Server; access token dùng tại Resource Server để xin quyền truy cập.

**3.** Vì sao token request là form-urlencoded?  
**Đáp án:** Đó là định dạng theo OAuth 2.0 token endpoint client credentials grant; JSON chỉ khi provider có extension riêng.

**4.** `expires_in=3600` nghĩa là gì?  
**Đáp án:** Token còn hiệu lực trong khoảng 3600 giây theo response, không phải milliseconds.

**5.** Có bắt buộc refresh token trong client credentials không?  
**Đáp án:** Không; thường client xin token mới bằng client credentials khi access token hết hạn.

**6.** Token luôn là JWT có thể tự decode không?  
**Đáp án:** Không; access token có thể opaque. Resource Server chịu trách nhiệm xác minh token theo contract.

**7.** Scope khác audience thế nào?  
**Đáp án:** Scope chỉ loại quyền; audience chỉ tài nguyên/API nhận token.

**8.** Vì sao cần single-flight refresh?  
**Đáp án:** Để nhiều luồng cùng gặp cache miss/expiry không đồng loạt tạo token requests gây AS overload.

**9.** 401 và 403 nên xử lý giống nhau không?  
**Đáp án:** Không. 401 có thể do token thiếu/invalid; 403 thường liên quan authorization/scope. Phải dựa vào WWW-Authenticate và contract.

**10.** Sau khi làm mới token, có thể retry POST payment bị timeout ngay không?  
**Đáp án:** Không. Server có thể đã commit. Cần idempotency do server hỗ trợ hoặc status query/reconciliation.

> **Ghi nhớ:** `client_credentials` cho phép một **confidential service** dùng danh tính của chính mình lấy **access token** từ Authorization Server và gọi Resource Server bằng **Bearer token**. Quyền phải giới hạn bởi **scope/audience/issuer**, token cần **cache và single-flight** đúng vòng đời, client secret phải được bảo vệ/rotation, còn **timeout, retry và idempotency** phải tách biệt giữa token endpoint và API nghiệp vụ.
