# Tách cookie giữa người dùng và tránh dùng phiên chung ngoài ý muốn

Một ứng dụng tích hợp dịch vụ sử dụng chung `HttpClient` để gọi `https://orders.partner.example/v1/cart`. Alice đăng nhập đối tác và nhận `Set-Cookie: SESSION=alice-session`. Bob đăng nhập sau đó và nhận cookie `SESSION=bob-session`, nhưng cả hai request đi qua **một cookie store dùng chung**. Lần tiếp theo Alice yêu cầu giỏ hàng, client có thể gửi phiên của Bob. HTTP request vẫn thành công, TLS vẫn hợp lệ và API vẫn có thể trả `200 OK` — chỉ có **dữ liệu và danh tính nghiệp vụ sai**.

Đó là **cross-user session leakage**: ứng dụng vô tình sử dụng credentials của người này khi xử lý yêu cầu của người khác. Lỗi không nhất thiết do race condition. Ngay cả khi các yêu cầu diễn ra tuần tự, một cookie store không được phân vùng vẫn có thể làm mất session trước đó.

Bài thuộc chương **Cookie và cache** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, bám mục tiêu thiết kế HTTP client tin cậy trên **Java 21**, **Spring Framework 6.1/Spring Boot 3.3**, **JDK HttpClient**, **Spring RestClient**, **Spring WebClient/Reactor Netty** và **Apache HttpClient 5**. Ta sẽ phân biệt transport/connection pool với cookie/session state, thiết kế phân vùng theo user/tenant, xử lý `Set-Cookie`, cache dữ liệu cá nhân hóa, timeout, retry, TLS/proxy, logging, concurrency và kiểm thử.

**Nguyên tắc:** Có thể tái sử dụng một HTTP transport hoặc connection pool cho nhiều request khi thư viện cho phép; **không tự động tái sử dụng danh tính đăng nhập**. Cookie mang phiên phải thuộc đúng chủ thể, đúng upstream và đúng vòng đời — hoặc không được lưu nếu hợp đồng API không yêu cầu.

## 1. Cookie là gì và tại sao liên quan tới danh tính?

HTTP không mặc định giữ trạng thái ứng dụng giữa các request. Server có thể trả `Set-Cookie` để client lưu, rồi gửi lại dưới dạng `Cookie` với các request tới phạm vi phù hợp.

Ví dụ:

```http
POST /v1/session HTTP/1.1
Host: orders.partner.example
Content-Type: application/json

{"username":"alice","password":"<redacted>"}
```

Response:

```http
HTTP/1.1 200 OK
Set-Cookie: SESSION=a1b2c3opaque; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json

{"status":"authenticated"}
```

Request sau đó của **cùng phiên Alice**:

```http
GET /v1/cart HTTP/1.1
Host: orders.partner.example
Cookie: SESSION=a1b2c3opaque
Accept: application/json
```

Cookie session thường là một loại **bearer credential**: người nắm giá trị hợp lệ có thể được server nhận diện là phiên đó. Không log, không gắn vào request tùy ý và không cho phép một caller khác tái sử dụng.

### 1.1. Phân biệt bốn khái niệm

| Thành phần | Nhiệm vụ | Có thể chia sẻ giữa nhiều users? |
|---|---|---|
| HTTP client/transport | TCP/TLS, gửi/nhận bytes, HTTP framing | **Có thể** khi thread-safe và cấu hình đúng |
| Connection pool | Tái sử dụng connections cho routes | **Có thể** theo giới hạn transport |
| Cookie jar/`CookieStore` | Lưu cookies tự gửi theo domain/path | **Không dùng chung cho những phiên user độc lập** |
| User session/identity | Principal, quyền, phiên đăng nhập | Phải đúng user/tenant/session |

**Một TCP connection không tự mang danh tính Alice/Bob.** Ngay cả HTTP/2 có nhiều streams trên một connection, headers và cookie vẫn phải được chọn riêng cho từng exchange.

### 1.2. Backend đa người dùng khác trình duyệt

Trình duyệt có profiles, sites và storage contexts để quản lý cookie theo ngữ cảnh. Backend Java thường tạo một `HttpClient` singleton để phục vụ hàng nghìn callers.

Nếu một `CookieManager` singleton nhận `Set-Cookie` của Alice và Bob, nó chỉ thấy thông tin cookie như name/domain/path/expiry — **không có userId hoặc tenantId** để chọn đúng phiên. Mặc định HTTP CookieManager không phải một session store đa người dùng.

## 2. Cơ chế rò phiên qua cookie store dùng chung

```mermaid
sequenceDiagram
    participant A as Alice
    participant B as Bob
    participant APP as IntegrationService
    participant J as Shared CookieStore
    participant P as Partner API
    A->>APP: Login Alice
    APP->>P: POST /session for Alice
    P-->>APP: Set-Cookie SESSION=alice
    APP->>J: Store SESSION=alice
    B->>APP: Login Bob
    APP->>P: POST /session for Bob
    P-->>APP: Set-Cookie SESSION=bob
    APP->>J: Store SESSION=bob same cookie scope
    A->>APP: GET /my-cart
    APP->>J: Read cookies for partner host
    J-->>APP: SESSION=bob
    APP->>P: GET /cart; Cookie SESSION=bob
    P-->>APP: HTTP 200 with Bob cart
    APP-->>A: Wrong user's data
```

Hai phiên có thể cùng scope:

```text
Name   = SESSION
Domain = orders.partner.example
Path   = /
Secure = true
```

Cookie matching dựa trên URI và thuộc tính cookie; không có các trường `Alice principal ID`, `Bob principal ID` hay `tenant ID`. Nếu cookie tên/domain/path trùng, một jar chung có thể thay thế/cạnh tranh giá trị.

**Synchronized hoặc thread-safe cookie store không sửa được lỗi này.** Nó chỉ giúp các truy cập đồng thời đúng về kỹ thuật, không tự thêm phân vùng danh tính.

### 2.1. Phiên service account chung có thể hợp lệ, nhưng không phải delegated identity

Một ứng dụng có thể đăng nhập đối tác bằng **service account** và dùng phiên chung cho mọi request. Điều đó có thể đúng khi:

- API contract thực sự dùng danh tính của **service**;
- backend **tự xác minh phân quyền của từng caller**;
- mọi tài nguyên upstream được xử lý bằng service account theo policy;
- backend không diễn giải response `/me` hay `/cart` như thể upstream đang biết Alice/Bob.

Nếu nghiệp vụ cần giỏ hàng **riêng mỗi user**, thì một upstream service session chung là sai mô hình dù không có race condition.

## 3. Những thuộc tính cookie cần biết

| Thuộc tính | Vai trò chính | Điểm liên quan isolation |
|---|---|---|
| Cookie name/value | Dữ liệu được gửi lại | Giá trị session phải coi là secret |
| `Domain` | Phạm vi hostnames được phép gửi | Không phân biệt users cùng domain |
| Không có `Domain` | Host-only cookie | Không tự mở scope sang sibling subdomains |
| `Path` | Phạm vi URI paths | Không phải security boundary tách người dùng |
| `Secure` | Chỉ gửi qua kênh secure thích hợp | Không được chuyển credential sang HTTP |
| `HttpOnly` | Hạn chế browser JavaScript đọc cookie | Không ngăn backend Java truy cập cookie |
| `SameSite` | Chính sách gửi cookie trong browser cross-site context | Không tự bảo vệ Java server-to-server calls |
| `Expires` / `Max-Age` | Thời hạn lưu/sử dụng cookie | Store phải xử lý expiry, Max-Age precedence |
| `Partitioned` | Phân vùng trong ngữ cảnh browser hỗ trợ | Không tự tạo per-user jar trong Java |
| Cookie deletion | Max-Age=0 hoặc expiry cũ | Chỉ xóa đúng partition và cookie scope |

### 3.1. Host-only và Domain

Response:

```http
Set-Cookie: SESSION=opaque-a; Path=/; Secure; HttpOnly
```

Không có `Domain`: cookie thường thuộc **chính host** đã đặt nó, ví dụ `api.partner.example`. Nếu server dùng:

```http
Set-Cookie: PREF=dark; Domain=partner.example; Path=/; Secure
```

Cookie có thể được gửi đến các subdomains được phép theo quy tắc cookie. Nhưng **không nên mở rộng session credential tới sibling subdomains** nếu upstream không chủ đích.

Một implementation cookie đúng cần xử lý host-only flag, domain matching, path matching, public suffix, Secure và expiry. Đừng coi `Domain=com` hoặc một domain public suffix là phạm vi hợp lệ.

### 3.2. Set-Cookie khác Cookie

Server có thể trả **nhiều field**:

```http
Set-Cookie: SESSION=a1; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: lang=vi; Path=/; Max-Age=3600
```

Client gửi lại dạng:

```http
Cookie: SESSION=a1; lang=vi
```

**Không gửi `Path`, `HttpOnly`, `Secure`, `SameSite` như cookie names.** Chúng là thuộc tính của `Set-Cookie`, không phải các cookie trong header request.

Không `split(",")` toàn bộ Set-Cookie headers: `Expires=Wed, 21 Oct 2030...` có dấu phẩy. Cũng không tách một cookie chỉ dựa vào ký tự dấu chấm phẩy rồi giả định toàn bộ semantics, vì cần giữ Domain, Path, Expires và duplicate names. Dùng cookie parser/store được kiểm chứng theo chuẩn.

### 3.3. HttpOnly và SameSite không phải cơ chế cách ly Java outbound

`HttpOnly` nhằm hạn chế script APIs của browser. `SameSite` kiểm soát gửi cookies trong các tình huống cross-site của browser.

Khi Java HTTP client chủ động gắn `Cookie`, browser policies trên **không tự biết caller này là Alice hay Bob**. Backend phải tự có authentication, authorization và session isolation.

### 3.4. Expiry, rotate và logout

Server có thể rotate:

```http
Set-Cookie: SESSION=new-value; Path=/; Secure; HttpOnly; Max-Age=900
```

Hoặc yêu cầu xóa:

```http
Set-Cookie: SESSION=; Path=/; Max-Age=0; Secure; HttpOnly
```

Xóa/rotate cần thực hiện trong **đúng partition user/tenant/upstream**. Không xóa cookie của Bob khi Alice logout. Một cookie name có thể có nhiều variants theo domain/path; không chỉ lưu một chuỗi `SESSION` trên toàn hệ thống.

## 4. Xác định mô hình identity trước khi chọn cookie store

| Outbound identity | Use case | Session/cookie policy |
|---|---|---|
| Stateless service credentials | Inventory API dùng client-credentials token | Không cần cookie jar nếu không có contract stateful |
| Per-user delegated token | OAuth của Alice/Bob | Gắn đúng access token theo request |
| Per-user upstream login | Partner chỉ hỗ trợ cookie-authenticated login | Partition theo user session + tenant + partner |
| Per-tenant upstream account | Mỗi doanh nghiệp có account đối tác | Partition theo tenant + upstream account |
| Global service account | Một service login phục vụ backend | Chỉ dùng khi upstream identity đúng là service |
| Browser cookie forwarding | Inbound có cookie từ người dùng | Chỉ forward theo hợp đồng/allowlist đã kiểm chứng |
| Anonymous/public data | GET catalog | Không gửi cookie không cần thiết |

**Đừng gắn một header `X-User-Id: alice` vào request nhưng vẫn gửi session cookie của Bob rồi kỳ vọng upstream tự chuyển identity.** Với cookie-authenticated service, cookie mới là principal được server xử lý.

### 4.1. Khóa phân vùng theo ngữ cảnh thực

```java
public record UpstreamSessionKey(
        String tenantId,
        String principalId,
        String localSessionId,
        String upstreamServiceId) {}
```

Những yêu cầu:

- `tenantId` được xác minh qua authorization, không lấy trực tiếp từ query chưa kiểm tra.
- `principalId` đến từ authenticated principal.
- `localSessionId` phân biệt nhiều lần login/thiết bị/rotation nếu contract yêu cầu.
- `upstreamServiceId` là logical service có allowlist, không phải URL tùy ý.
- Khi cần, key còn phải phân biệt upstream account/credential version hoặc auth scope.
- Không dùng **raw session cookie** làm cache key hoặc metric label.

Partition chỉ theo userId vẫn có thể sai nếu cùng user đang có **nhiều phiên độc lập** với quyền và vòng đời khác nhau.

## 5. Bốn cách tổ chức client và phiên

### Cách A — Không có cookie jar

Nếu API chỉ dùng token, không tự động nhận/lưu Set-Cookie. Một shared client với per-request Authorization thích hợp thường đơn giản và ít trạng thái nhất.

### Cách B — Shared transport + per-request cookies từ session vault

Tạo HTTP client/connection pool dùng chung, nhưng cookie lookup qua **session vault phân vùng** và gắn `Cookie` chỉ cho đúng request; response Set-Cookie được lưu vào cùng partition.

Ưu điểm: tái sử dụng pool, identity rõ, dễ audit. Hạn chế: phải có cookie parser/serializer hợp chuẩn, encryption, expiry, host/path/Secure và session concurrency policy.

### Cách C — Per-session CookieManager và HttpClient

Mỗi user session dùng cookie manager/HTTP client khác nhau. Dễ hiểu, nhưng hàng trăm nghìn sessions có thể tạo quá nhiều clients, connection pools và OS/network resources. Chỉ phù hợp khi số active sessions được giới hạn, có TTL và cleanup.

### Cách D — Per-request CookieStore trong execution context

Một số HTTP transports, ví dụ Apache HC5, cho phép chọn CookieStore qua execution context. Có thể reuse transport nhưng truyền session cookie store theo **từng exchange** nếu API/adapter thực sự cho phép. Không lấy user từ static field/ThreadLocal bị thay đổi ngầm.

| Cách | Tách user sessions | Pool overhead | Rủi ro |
|---|---|---|---|
| Singleton CookieManager mọi user | **Không** | Thấp | Cross-user leakage |
| Stateless auth, không lưu cookie | Có theo credential per-request | Thấp | Scope token phải đúng |
| Shared transport + partitioned vault | Có nếu lookup/serialization đúng | Thấp | Tự quản cookie semantics |
| Per-session HttpClient/CookieManager | Có khi lifetime đúng | Cao nếu nhiều sessions | Resource explosion |
| Per-request CookieStore via context | Có khi context truyền đúng | Thấp/trung bình | Integration/context bugs |
| ThreadLocal cookie trên singleton | **Không đáng tin** | Thấp | Context leak và race |

**Trong backend đa người dùng, mặc định ưu tiên không dùng cookie jar nếu không cần; nếu cần, tách cookie/session theo người dùng, tenant và upstream trước khi reuse transport.**

## 6. JDK HttpClient Java 21: một CookieManager chung là anti-pattern

`HttpClient.Builder.cookieHandler(CookieHandler)` có thể gắn `CookieManager` vào client. Từ đó client có thể tự nhận Set-Cookie và gửi Cookie cho URI phù hợp.

### 6.1. Mẫu sai: singleton CookieManager

```java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;

CookieManager sharedJar = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient sharedClient = HttpClient.newBuilder()
        .cookieHandler(sharedJar)
        .build();

// Alice login: sharedJar lưu SESSION=alice.
// Bob login:   sharedJar lưu SESSION=bob.
// Alice GET:   có thể dùng SESSION=bob.
```

`CookiePolicy.ACCEPT_ORIGINAL_SERVER` không tự phân vùng theo principal. Nó chỉ quyết định chính sách cookie theo domain/URI/server. **Một cookie manager thread-safe vẫn có thể rò phiên về mặt logic.**

### 6.2. API stateless: không cấu hình cookieHandler

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient serviceClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(500))
        .followRedirects(HttpClient.Redirect.NEVER)
        // Không gắn cookieHandler nếu API không cần.
        .build();
```

Với API yêu cầu access token, truyền token có **đúng audience, scope và identity** theo từng request:

```java
HttpRequest request = HttpRequest.newBuilder(trustedUri)
        .header("Authorization", "Bearer " + appropriateAccessToken)
        .header("Accept", "application/json")
        .GET()
        .build();
```

`appropriateAccessToken` phải đến từ policy credential được ủy quyền, không là global mutable token của user cuối cùng. HTTP client không có cookieHandler vẫn có thể có code khác gắn Cookie thủ công; audit cả interceptor/request builder.

### 6.3. Khi dùng per-session CookieManager

```java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;

static HttpClient newClientForOneSession() {
    CookieManager perSessionCookies = new CookieManager(
            null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

    return HttpClient.newBuilder()
            .cookieHandler(perSessionCookies)
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
}
```

Mỗi user session cần manager riêng **và** client thực sự gắn vào manager đó. Không tạo một client mới mỗi HTTP request. Khi phiên hết hạn/logout, xóa cookie và đóng client theo lifecycle; cân đối connection pools, memory và threads.

**Tách transport và cookie state** bằng session vault/per-request headers thường scale tốt hơn khi có rất nhiều sessions, nhưng tăng trách nhiệm tuân thủ cookie semantics.

## 7. Kiến trúc shared transport + cookie vault có phân vùng

Khi có rất nhiều sessions, nên cân nhắc giữ cookie/session state ở một lớp riêng thay vì tạo cả HTTP client cho từng user.

```mermaid
flowchart TB
    A["Request Alice"] --> V["Authenticated user/tenant context"]
    B["Request Bob"] --> V
    V --> S["UpstreamSessionVault"]
    S --> SA["Partition Alice / tenant / partner"]
    S --> SB["Partition Bob / tenant / partner"]
    SA --> HA["Cookie header Alice"]
    SB --> HB["Cookie header Bob"]
    HA --> H["Shared stateless HTTP transport / pool"]
    HB --> H
    H --> P["Partner API"]
    P --> SC["Response Set-Cookie"]
    SC --> S
```

Điều kiện để an toàn:

1. Lấy user/tenant/session từ **authentication và authorization context đã kiểm chứng**.
2. Cookie vault dùng partition key gồm đúng principal, tenant, local session và upstream identity.
3. Cookie lookup áp dụng host-only/Domain/Path/Secure/expiry trước khi gửi.
4. Một HTTP request chỉ gắn cookies của partition tương ứng.
5. Response Set-Cookie được cập nhật về **partition đã phát request**, không phải một mutable “current user” global.
6. Cookie rotation, deletion, session logout và revocation xử lý theo đúng partition.
7. Vault dùng secret storage, encryption-at-rest khi cần, quyền truy cập tối thiểu, TTL và quota.
8. HTTP client không còn cookie store **ẩn** tự chèn thêm cookies ngoài vault.
9. Redirect và retry không làm mất identity hoặc gửi cookies sang host lạ.
10. Logs/metrics chỉ ghi metadata an toàn, không có cookie values.

### 7.1. API khái niệm cho vault

```java
import java.net.URI;
import java.util.List;
import java.util.Optional;

public record UpstreamSessionContext(
        String tenantId,
        String principalId,
        String localSessionId,
        String upstreamServiceId) {}

public interface UpstreamSessionVault {
    Optional<String> cookieHeaderFor(
            UpstreamSessionContext context,
            URI trustedTarget);

    void recordSetCookie(
            UpstreamSessionContext context,
            URI trustedResponseOrigin,
            List<String> setCookieFields);

    void revoke(UpstreamSessionContext context);
}
```

Đây là **interface ứng dụng tự định nghĩa**, không có sẵn trong JDK/Spring. Implementation không nên:

```java
// SAI: một cookie toàn ứng dụng, không lưu user/tenant/scope.
static volatile String lastCookie;

// SAI: chỉ lấy text trước dấu ;,
// không lưu Domain/Path/expiry và không parse header đầy đủ.
static String unsafeParse(String setCookie) {
    return setCookie.split(";")[0];
}
```

Thay vào đó dùng cookie parser/store theo chuẩn, giới hạn accepted cookie names/domains và ngữ cảnh được phép. Giá trị Cookie header trả ra phải là cặp names/values thích hợp **cho URI mục tiêu cụ thể**, không phải raw Set-Cookie.

### 7.2. Lấy đúng identity từ inbound context

Không dùng request parameter `?userId=alice` làm bằng chứng user là Alice. Cần:

- Xác minh inbound JWT/session hoặc security principal.
- Xác minh quyền truy cập tenant đã yêu cầu.
- Chọn logical partner endpoint từ cấu hình allowlist.
- Tạo immutable `UpstreamSessionContext` và truyền xuống gateway.
- Không phụ thuộc vào field singleton hoặc ThreadLocal có thể đổi giữa các requests.
- Nếu upstream session hết hạn, chỉ refresh/login cho partition đó.

Với service-account mode, sử dụng một identity rõ là `SERVICE` thay vì giả một danh tính user.

## 8. JDK HttpClient: gắn Cookie trên từng request

Ví dụ dùng một transport **không có CookieHandler**, còn cookie được lấy từ vault.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class PartnerCartGateway {
    private final HttpClient transport;
    private final UpstreamSessionVault vault;
    private final URI origin =
            URI.create("https://orders.partner.example/");

    public PartnerCartGateway(
            HttpClient transport,
            UpstreamSessionVault vault) {
        this.transport = transport;
        this.vault = vault;
    }

    public String getCartJson(UpstreamSessionContext context)
            throws IOException, InterruptedException {

        URI uri = origin.resolve("/v1/cart");

        HttpRequest.Builder builder = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "application/json")
                .GET();

        vault.cookieHeaderFor(context, uri)
                .ifPresent(value -> builder.header("Cookie", value));

        HttpResponse<String> response = transport.send(
                builder.build(), HttpResponse.BodyHandlers.ofString());

        vault.recordSetCookie(
                context, uri,
                response.headers().allValues("Set-Cookie"));

        if (response.statusCode() != 200) {
            throw new IOException(
                    "Partner cart HTTP " + response.statusCode());
        }

        return response.body();
    }
}
```

**Giả định không thể bỏ qua:**

- `transport` được xây dựng mà **không gắn shared cookie manager**; không có interceptor khác tự thêm Cookie.
- `context` là identity đã xác minh của caller, không tự đặt từ query.
- `vault.cookieHeaderFor` kiểm tra đầy đủ cookie scope và chỉ trả về Cookie header hợp lệ, không CR/LF injection.
- `vault.recordSetCookie` không tin bất kỳ header nào từ host không được allowlist, không tự áp cookie của redirect host lạ.
- Tùy contract, `Set-Cookie` ở 401/403/5xx cần policy rõ; không mù quáng nhận mọi update.
- `ofString()` phù hợp response JSON nhỏ được giới hạn; không dùng cho file lớn hoặc body vô hạn.
- Redirects nên bị tắt hoặc được kiểm soát chặt; `HttpClient.Redirect.NEVER` có thể được đặt khi xây transport.
- Ghi lỗi/cancellation không được làm cookie của request khác bị thay đổi.

### 8.1. HttpRequest.Builder phải sống theo request

Không chia sẻ mutable `HttpRequest.Builder` singleton rồi set Cookie cho Alice và Bob. Hai threads có thể chỉnh headers của cùng builder, tạo race. Chọn immutable session context và tạo request builder mới cho mỗi call.

### 8.2. CookieHandler không có tham số user

`CookieHandler.get(URI, requestHeaders)` và `put(URI, responseHeaders)` không nhận `principalId`. Vì vậy một `CookieManager` thông thường không có cơ chế tự chọn cookie của user từ authentication context. Muốn dùng chung transport + cookies riêng, cần vault và request-local cookie header hoặc một transport extension được thiết kế rõ ràng.

## 9. Spring RestClient: đừng gắn cookie người dùng vào default headers

Spring `RestClient` có thể tái sử dụng sau khi cấu hình; tuy nhiên cookie state có thể đến từ nhiều nguồn:

- `RestClient.Builder.defaultHeader(...)`.
- Custom `ClientHttpRequestInterceptor`.
- Underlying JDK HttpClient CookieHandler.
- Apache HC5 default CookieStore.
- Per-request `headers(...)`.
- Một singleton field chứa session ID được cập nhật theo caller.

### 9.1. Mẫu sai: cookie Alice trong RestClient chung

```java
// SAI trong multi-user service:
RestClient shared = RestClient.builder()
        .baseUrl("https://orders.partner.example")
        .defaultHeader("Cookie", "SESSION=" + aliceSession)
        .build();

// Bob dùng chung client cũng mang session Alice.
```

Một interceptor singleton với field mutable kiểu `currentSessionCookie` cũng sai; các request có thể interleave và sử dụng phiên của nhau.

### 9.2. Mẫu đúng hơn: Cookie per request

```java
import java.net.URI;
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.RestClient;

public final class PartnerCartRestGateway {
    private final RestClient client;
    private final UpstreamSessionVault vault;

    public PartnerCartRestGateway(
            RestClient client,
            UpstreamSessionVault vault) {
        this.client = client;
        this.vault = vault;
    }

    public CartDto getCart(UpstreamSessionContext context) {
        URI uri = URI.create(
                "https://orders.partner.example/v1/cart");

        return client.get()
                .uri(uri)
                .headers(headers -> vault.cookieHeaderFor(context, uri)
                        .ifPresent(cookie -> headers.set(
                                HttpHeaders.COOKIE, cookie)))
                .retrieve()
                .body(CartDto.class);
    }
}
```

`CartDto` là DTO ứng dụng, còn vault là interface đã mô tả. Mẫu chỉ gắn outbound cookie; để nhận `Set-Cookie` do upstream rotate, cần xử lý response headers đúng partition qua `exchange(...)` hoặc một interceptor có context rõ.

**Per-request header không đủ nếu request factory vẫn sử dụng một cookie jar dùng chung khác.** Audit request factory, interceptors và default headers thực tế.

### 9.3. Đọc Set-Cookie với RestClient.exchange

```java
return client.get()
        .uri(uri)
        .headers(h -> vault.cookieHeaderFor(context, uri)
                .ifPresent(c -> h.set(HttpHeaders.COOKIE, c)))
        .exchange((request, response) -> {
            List<String> setCookies = response.getHeaders()
                    .get(HttpHeaders.SET_COOKIE);

            vault.recordSetCookie(
                    context,
                    uri,
                    setCookies == null ? List.of() : setCookies);

            if (!response.getStatusCode().is2xxSuccessful()) {
                throw new IOException(
                        "Partner HTTP " +
                        response.getStatusCode().value());
            }

            return objectMapper.readValue(
                    response.getBody(), CartDto.class);
        });
```

Ví dụ giả định có `objectMapper` và import `List`, `IOException`, `HttpHeaders`, `CartDto`. `exchange(...)` cho caller xử lý status/headers và response body trong callback. Với API JSON nhỏ, có thể decode như trên nhưng vẫn phải đặt byte budget/JSON limits.

**Lifecycle:** Spring RestClient `exchange(ExchangeFunction)` mặc định đóng response sau callback. Không trả `response.getBody()` cho caller đọc sau callback. Nếu dùng response interceptor, quản lý cùng context và resource cleanup.

### 9.4. @RequestHeader và declarative clients

Với Spring HTTP Interface hoặc OpenFeign, có thể truyền Cookie hoặc session identity **theo method argument**, chẳng hạn:

```java
@GetExchange("/v1/cart")
CartDto getCart(@RequestHeader(HttpHeaders.COOKIE) String cookie);
```

Đây là ví dụ Spring HTTP Interface. Nó minh họa **request-local header**; phải đảm bảo header được sinh từ vault đúng principal, không lấy raw Cookie header không tin cậy từ client rồi forward bừa. Đồng thời kiểm tra interceptor/configuration scope của từng declarative client.

## 10. Spring WebClient/Reactor Netty: cookies request-local

Spring WebClient hỗ trợ cấu hình cookies ở từng request:

```java
public Mono<CartDto> getCart(
        UpstreamSessionContext context,
        String sessionCookieValue) {

    return webClient.get()
            .uri("/v1/cart")
            .cookies(cookies ->
                    cookies.add("SESSION", sessionCookieValue))
            .retrieve()
            .bodyToMono(CartDto.class);
}
```

`sessionCookieValue` phải lấy từ vault tương ứng và là **giá trị cookie**, không phải toàn header `Set-Cookie`. Đoạn code minh họa một cookie duy nhất, chỉ thích hợp khi upstream contract biết chính xác tên cookie cần gửi. Với nhiều cookie và domain/path scope, vault phải chọn và serialize đúng.

### 10.1. Mẫu sai: defaultCookie của WebClient chung

```java
// SAI nếu client được dùng cho nhiều user sessions:
WebClient shared = WebClient.builder()
        .baseUrl("https://orders.partner.example")
        .defaultCookie("SESSION", aliceSession)
        .build();

// Mọi user dùng shared client sẽ nhận default cookie Alice.
```

Tương tự `RestClient.defaultHeader`, WebClient `defaultCookie` là cấu hình của client, không có nghĩa “giữ cookie của người đang gọi”.

### 10.2. Truyền context tường minh trong reactive pipeline

Reactive processing có thể đổi thread. Không phụ thuộc vào `ThreadLocal<CurrentUser>` hay mutable singleton field để quyết định cookie của user.

Cấu trúc tốt là:

```java
Mono<CartDto> getCart(UpstreamSessionContext context) {
    return Mono.defer(() -> {
        String value = sessionVault.sessionValueFor(
                context, partnerOrigin, "SESSION");

        return webClient.get()
                .uri("/v1/cart")
                .cookies(c -> c.add("SESSION", value))
                .retrieve()
                .bodyToMono(CartDto.class);
    });
}
```

`sessionValueFor` là helper do ứng dụng định nghĩa; nó phải kiểm tra scope/expiry và origin. `Mono.defer` cho phép lookup tại thời điểm subscription, nhưng không thay thế kiểm soát identity: tham số `context` vẫn phải bất biến và có nguồn xác thực đáng tin.

Nếu dùng Reactor Context hoặc Micrometer context propagation để mang identity, phải kiểm thử qua `publishOn`, `flatMap`, retries và cancellation. Không tạo một reactive stream dùng chung giữa nhiều users có cookie được đóng trong closure của user trước đó.

### 10.3. Đọc Set-Cookie trong WebClient

Có thể xử lý response bằng `exchangeToMono(...)`:

```java
return webClient.get()
        .uri("/v1/cart")
        .cookies(c -> c.add("SESSION", sessionValue))
        .exchangeToMono(response -> {
            List<String> received = response.headers()
                    .asHttpHeaders().get(HttpHeaders.SET_COOKIE);

            sessionVault.recordSetCookie(
                    context, partnerOrigin,
                    received == null ? List.of() : received);

            if (response.statusCode().isError()) {
                return response.releaseBody().then(
                        Mono.error(new IllegalStateException(
                                "Partner HTTP " +
                                response.statusCode().value())));
            }

            return response.bodyToMono(CartDto.class);
        });
```

Nếu status khác 2xx nhưng không thuộc 4xx/5xx (ví dụ 3xx), cần xử lý theo contract/redirect policy; ví dụ nêu cách thu Set-Cookie và body. Không tự động tin Set-Cookie từ một redirect origin không được allowlist.

**Không giả định WebClient/Reactor Netty luôn có browser-like cookie jar tự lưu/khôi phục cookies.** Điều đó phụ thuộc connector và các handlers/customizations. Đặt explicit policy cho việc gửi/nhận cookies.

## 11. Apache HttpClient 5: CookieStore mặc định và context

Apache HttpClient 5 classic có cấu hình default CookieStore ở HTTP client. Mẫu nguy hiểm:

```java
CookieStore sharedStore = new BasicCookieStore();

CloseableHttpClient apache = HttpClients.custom()
        .setDefaultCookieStore(sharedStore)
        .build();

// Dùng apache chung cho Alice/Bob:
// cookie jar vẫn shared, không có principal partition.
```

Nếu Apache HTTP client được dùng qua Spring `HttpComponentsClientHttpRequestFactory`, việc RestClient facade không trực tiếp nhìn thấy CookieStore **không có nghĩa nó không tồn tại**.

### 11.1. Request execution context có thể chứa cookie store riêng

Ở Apache HC5, một `HttpClientContext` có thể được cấu hình CookieStore:

```java
import org.apache.hc.client5.http.cookie.CookieStore;
import org.apache.hc.client5.http.protocol.HttpClientContext;

CookieStore aliceStore = ...; // Store thuộc phiên Alice.
HttpClientContext context = HttpClientContext.create();
context.setCookieStore(aliceStore);

// Sau đó truyền context rõ ràng vào HTTP execution
// cho đúng request thuộc Alice.
```

Đoạn trên minh họa điểm mở rộng, không phải một lời gọi execute hoàn chỉnh. Phải bảo đảm context có hiệu lực trên đúng request, không bị interceptor khác thay, và Alice/Bob không cùng dùng store.

Spring `HttpComponentsClientHttpRequestFactory` có cơ chế tạo HTTP context theo request trong các version liên quan, nhưng cần xác minh cách **truyền identity từng exchange** vào context factory. Đừng giải bằng cách đặt user trong một ThreadLocal rò rỉ.

### 11.2. Connection pool chung không đồng nghĩa cookie jar chung

Apache connection manager có thể reuse connections cho cùng route. CookieStore thuộc request/session context. Khi tách chúng, application có thể tận dụng pool mà vẫn bảo vệ identity — với điều kiện các request headers, auth credentials và cache entries đều đúng user/tenant.

Các bộ đệm HTTP/TLS hoặc connection pooling không được coi như nơi lưu phiên nghiệp vụ.

## 12. Có nên forward cookie browser sang upstream?

**Mặc định: không forward toàn bộ inbound Cookie header tới mọi outbound service.**

Một inbound request có thể mang cookies dành cho chính website của bạn:

```http
GET /my-orders HTTP/1.1
Host: app.example.com
Cookie: APPSESSID=secret-app; preference=dark; csrf=token
```

Nếu backend copy nguyên:

```java
// SAI:
outboundHeaders.set(
        HttpHeaders.COOKIE,
        inboundRequest.getHeader(HttpHeaders.COOKIE));
```

Sẽ có các nguy cơ:

- Gửi credential của `app.example.com` sang `orders.partner.example`.
- Lộ cookies không liên quan hoặc CSRF token.
- Bên nhận hiểu nhầm cookie names giống nhau.
- Vô tình vượt browser domain isolation: Java gửi header do chính bạn tạo, không có browser tự ngăn.
- Cookie policy phụ thuộc redirect/URI và TLS inspection.
- Không có audit về cookie nào được phép forward.

### 12.1. Khi forwarding được phép

Chỉ forward khi upstream contract **rõ ràng yêu cầu delegated cookie** và hệ thống có trust/security model:

1. Cookie name nằm trong allowlist.
2. Origin HTTPS hostname/port/path nằm trong allowlist.
3. Principal và tenant xác thực trước khi forward.
4. Cookie thật sự dành cho upstream, không phải APPSESSID nội bộ.
5. Không đi qua redirect ngoài origin được phép.
6. Không log cookie; credentials có hạn sử dụng và revocation.
7. Có kiểm thử cross-user, cross-tenant, proxy và TLS.
8. Cân nhắc token exchange/OAuth delegation thay vì forward browser cookie.

Ngay cả khi browser cookie có `HttpOnly; SameSite=Strict`, backend vẫn có khả năng gửi nó qua HTTP client. Browser attributes không thay thế server-side security policy.

### 12.2. Cookie fixation và session rotation

Nếu một upstream cho phép client tự chọn session ID hoặc không rotate session khi login, có rủi ro **session fixation**. Backend không nên nhận cookie session raw do user gửi rồi dùng như credential upstream mà không verify/normalize theo contract.

Khi upstream rotate session cookie sau login hoặc privilege elevation, cập nhật đúng partition. Nếu Bob logout, không làm mất phiên Alice; nếu Alice logout, không giữ lại bản cookie cũ trong cache/connection logic.

## 13. Cross-user leakage qua cache còn nguy hiểm hơn qua cookies

Ngay cả khi outbound Cookie header đã được phân vùng, dữ liệu cá nhân hóa vẫn có thể rò qua **cache key sai**.

Ví dụ:

```java
// SAI: resourceId giống nhau giữa các user,
// nhưng response phụ thuộc upstream session.
@Cacheable(cacheNames = "cart", key = "#cartId")
public CartDto getCart(String cartId, UpstreamSessionContext context) {
    return partnerGateway.getCart(cartId, context);
}
```

Alice yêu cầu cartId=`current`, cache trả `CartDto` của Alice. Bob yêu cầu cartId=`current`, cache key trùng và nhận bản của Alice **dù outbound cookie của Bob đã đúng**.

### 13.1. Cache key phải phản ánh mọi ranh giới phân quyền

Một model key minh họa:

```java
public record CartCacheKey(
        String tenantId,
        String principalId,
        String localSessionId,
        String upstreamServiceId,
        String resourceId,
        long authorizationVersion) {}
```

**Chỉ cache nếu hợp đồng cho phép** và nếu key thật sự bao gồm mọi yếu tố làm response khác nhau. Có thể còn cần locale, query options, scope/role/permission version, data version hoặc upstream account identity.

Không lưu **raw Cookie header, session token hoặc Authorization** vào cache key hiển thị trong logs/Redis diagnostics. Dùng opaque/pseudonymous identity partition với access controls và lifecycle phù hợp.

### 13.2. Cache-Control, private, no-store và Vary

| HTTP directive/header | Ý nghĩa trong caching | Giới hạn |
|---|---|---|
| `Cache-Control: private` | Response dành cho private cache, không cho shared HTTP cache lưu theo semantics chuẩn | Không bắt custom application cache tự hiểu |
| `Cache-Control: no-store` | Cache tuân chuẩn không được lưu response/request được chỉ định | Không tự xóa dữ liệu đã leak khỏi app cache |
| `Cache-Control: no-cache` | Có thể store nhưng phải revalidate trước khi reuse theo semantics | **Không đồng nghĩa không lưu** |
| `Vary: Cookie` | Cache phân biệt request theo Cookie header | Không phải bảo đảm authorization end-to-end |
| `Vary: Authorization` | Cache key có thể phụ thuộc Authorization | Không tự giải quyết privacy trong custom cache |
| `ETag`/`If-None-Match` | Conditional revalidation | Chỉ revalidate trong đúng user/tenant scope |
| `Set-Cookie` | Server thay cookie | **Không tự khiến response không cache được** trong mọi hoàn cảnh |

**Phân biệt HTTP caching và application caching.** Spring Cache, Redis, Caffeine hoặc custom Map thường **không tự thực thi** các HTTP Cache-Control directives. Chính ứng dụng phải thiết kế scope, TTL, authorization checks, invalidate-on-logout và versioning.

### 13.3. Khi nào không cache?

Nên cân nhắc `no-store` và bỏ application cache đối với:

- User profile hoặc dữ liệu nhạy cảm.
- Session establishment/refresh/logout.
- Cart hoặc account balances có quyền truy cập thay đổi.
- Payment/transaction outcome chưa hoàn tất.
- Response chứa Set-Cookie session hoặc secret.
- Nội dung chịu compliance yêu cầu không lưu.

Nếu cache bắt buộc để tối ưu, phải có mô hình identity, key, TTL, permission invalidation, encryption và audit. Không dùng một cache key chỉ gồm path như `GET /me` cho mọi users.

## 14. An toàn TLS, proxy, redirect và SSRF khi dùng cookies

Cookie là credential, vì vậy bảo mật kênh và định tuyến phải chặt:

1. Chỉ gửi session cookie qua HTTPS nếu contract yêu cầu `Secure`.
2. Giữ certificate chain và hostname verification; không trust-all để “fix” PKIX.
3. Không cho URL của outbound request được caller chọn tùy ý (SSRF). Dùng allowlist scheme/host/port.
4. Không copy Cookie header sang Location redirect tới host khác.
5. Nếu proxy TLS-inspect, xác định trust boundary và chính sách dữ liệu được phép.
6. Không gửi `Proxy-Authorization` thay cho Cookie/Authorization của origin.
7. Phân biệt cookie dùng cho origin với credentials xác thực corporate proxy.
8. Nếu một request đổi hostname hoặc HTTP→HTTPS, kiểm tra lại cookie scope; không tự gắn từ vault của host cũ.
9. Không log cookie trong wire-level debug, HTTP interceptors, tracing baggage hoặc exception messages.
10. Không chấp nhận Set-Cookie từ error/redirect origin không được tin cậy hoặc không đúng contract.

### 14.1. Cookie không tạo authorization

Ngay cả khi cookie đúng của Alice được gắn vào request, backend vẫn phải kiểm tra Alice có quyền truy cập `cartId`/tenant được yêu cầu không. Không coi việc “cookie hợp lệ” tự chứng minh permission của hành động trong application của bạn.

### 14.2. Sai khác giữa proxy và origin không xóa danh tính

Một HTTP proxy có thể multiplex hoặc reuse TCP connections. Điều đó không tự thay `Cookie` header. Khi có cross-user leakage, kiểm tra cookie store, request interceptor, proxy forwarding và upstream/session logic; không quy kết ngẫu nhiên do keep-alive.

Nếu proxy/gateway có cache, phải kiểm tra cache personalization và request headers, không chỉ cookie jar phía Java.

## 15. Concurrency: request context không được phụ thuộc vào thread hiện tại

Ngay cả khi cookie vault phân vùng đúng, lỗi vẫn xảy ra nếu gateway **chọn sai partition lúc gửi hoặc lúc nhận Set-Cookie**.

### 15.1. ThreadLocal trong servlet thread pool

Một cách làm dễ sai:

```java
// ANTI-PATTERN: interceptor đọc currentUser
// từ một ThreadLocal được set/clear không chắc chắn.
String principal = CURRENT_USER.get();
String cookie = cookiesByUser.get(principal);
request.getHeaders().set("Cookie", cookie);
```

Rủi ro:

- Request thread có thể được pool tái sử dụng; nếu thiếu cleanup, context cũ bám lại.
- Công việc được dispatch sang executor khác có thể không mang ThreadLocal đúng.
- Code asynchronous hoặc `CompletableFuture` có thể chạy trên worker khác.
- Exception path không dùng finally có thể để lại identity sai.
- Một interceptor singleton bị mutate theo user sẽ phát sinh race ngoài ThreadLocal.

Nếu framework có cơ chế security context propagation rõ ràng thì có thể sử dụng, nhưng **bắt buộc test**. Đối với HTTP gateway đa người dùng, cách dễ audit hơn là **truyền `UpstreamSessionContext` bất biến như tham số**.

### 15.2. Virtual threads Java 21

Virtual thread-per-task tránh việc cùng platform thread tiếp tục xử lý task mới, nhưng **không tự biết user identity** và không tự truyền mọi ThreadLocal qua executor. Cookie store dùng chung vẫn dùng chung dù calls nằm trên virtual threads riêng.

```java
try (var executor =
        java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()) {

    var alice = executor.submit(
            () -> cartGateway.getCartJson(aliceContext));

    var bob = executor.submit(
            () -> cartGateway.getCartJson(bobContext));

    String aliceBody = alice.get();
    String bobBody = bob.get();
}
```

Điểm an toàn nằm ở `aliceContext` và `bobContext` được truyền rõ + vault partitioning, **không phải vì virtual thread có phép màu tách phiên**.

### 15.3. Reactive WebClient/Reactor Context

Trong Reactor, một pipeline có thể đổi thread khi dùng `publishOn`, `subscribeOn` hoặc operators bất đồng bộ. Không lưu `currentCookie` trong mutable singleton để dùng cho tất cả subscriptions.

Nên giữ immutable context ngay từ method boundary:

```java
Mono<CartDto> loadCart(UpstreamSessionContext context) {
    return Mono.defer(() ->
            outboundGateway.fetchCartFor(context));
}
```

Nếu dùng Reactor Context, cần đảm bảo context được gắn đúng subscription; test cả concurrent subscriptions, retry, timeout và cancellation. Không reuse một `Mono` đã capture Alice credentials để phục vụ Bob.

### 15.4. Cache và async jobs phải mang cùng context

Một scheduled job không có inbound user principal. Nó phải dùng **service account identity được cấu hình riêng** hoặc một explicit delegated identity được ủy quyền, không dựa vào “last logged-in user”.

Khi đẩy task vào queue/background worker, session context cần được truyền theo contract bảo mật, nhưng không ghi cookie raw vào queue payload; có thể truyền opaque session reference với expiry và tenant checks, rồi vault resolve lúc thực thi.

## 16. Đồng thời cập nhật cookie: identity đúng chưa đủ

Một user có thể gọi nhiều requests cùng lúc tới cùng upstream session.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant V as Alice cookie partition
    participant P as Partner API
    A->>V: Read SESSION=old
    B->>V: Read SESSION=old
    A->>P: GET /profile SESSION=old
    B->>P: Refresh session SESSION=old
    P-->>B: Set-Cookie SESSION=new
    B->>V: Save SESSION=new
    P-->>A: Late Set-Cookie SESSION=old
    A->>V: Potential stale overwrite
```

Nếu upstream rotate cookie và responses về không theo thứ tự request, một update cũ có thể đè update mới. Đây là **lost update/stale rotation** trong **cùng partition**, khác với cross-user leakage nhưng cũng gây lỗi xác thực.

Giải pháp tùy contract:

- Gắn generation/version của session state khi bắt đầu attempt.
- Dùng compare-and-set hoặc cập nhật có điều kiện khi response về.
- Serialize login/refresh trong một partition khi upstream yêu cầu.
- Không serialize tất cả users qua một global lock.
- Kiểm tra expiry/rotation semantics, không dùng “last response wins” mù quáng.
- Không giữ cookies của một login session đã bị revoke khi response cũ đến muộn.

### 16.1. Cookie deletion phải khớp scope

Một response:

```http
Set-Cookie: SESSION=; Path=/; Max-Age=0
```

không có nghĩa xóa mọi cookie tên SESSION ở mọi domain/path hoặc mọi user. Cookie matching/update cần xác định partition, name, domain/host-only và path theo semantics. Không gọi `removeAll()` trên cookie store chung để logout một người.

### 16.2. Cookie name prefix không giải quyết user isolation

Cookies tên `__Host-SESSION` có các ràng buộc được browsers hiện đại áp dụng (ví dụ Secure, Path=/, không có Domain). Prefix `__Secure-` cũng liên quan Secure. Chúng có thể giúp hạn chế cookie scoping/fixation, nhưng **không tạo ra userId partition** trong backend.

Không giả định mọi Java cookie implementation tự kiểm tra đầy đủ các prefix và modern attributes giống trình duyệt. Nếu contract dùng các prefix này, test parser/policy của chính client.

## 17. Vòng đời upstream session: tạo, rotate, hết hạn, logout

Một session vault cần state machine rõ:

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> ACTIVE: Upstream login succeeded
    ACTIVE --> ACTIVE: Scoped Set-Cookie update
    ACTIVE --> REFRESHING: Expiring / auth challenge
    REFRESHING --> ACTIVE: Verified new session cookie
    REFRESHING --> EXPIRED: Refresh failed or deadline
    ACTIVE --> REVOKED: User logout / admin revoke
    ACTIVE --> EXPIRED: Max-Age / expiry
    EXPIRED --> ACTIVE: Explicit reauthentication
    REVOKED --> [*]
```

Các thao tác cần khác nhau:

| Sự kiện | Xử lý bắt buộc |
|---|---|
| Login thành công | Tạo partition của đúng principal/session và lưu Set-Cookie hợp lệ |
| Login thất bại | Không lưu credential/Set-Cookie lỗi ngoài policy |
| Cookie rotate | Cập nhật đúng partition, chống stale response |
| Local session expiry | Xóa/không còn cấp cookies cho request mới |
| Upstream cookie expiry | Dừng gửi cookie hết hạn, refresh/login khi được phép |
| User logout | Revoke local partition và upstream session nếu upstream hỗ trợ |
| User đổi tenant | Không tái sử dụng tenant cũ |
| User đổi account | Tạo partition mới, không forward credential cũ |
| Account permission revoke | Invalidate cached personalized responses và session theo policy |
| Credential compromise | Revoke, rotate secret, audit |
| Service shutdown | Đóng clients, cleanup storage/queues và không log secrets |

**Logout local không tự bảo đảm upstream session bị vô hiệu ở phía đối tác.** Nếu API có logout/revoke endpoint, gọi và xử lý failure theo contract. Nếu không, dựa vào expiry và kiểm soát credential storage, đồng thời quản lý rủi ro còn hiệu lực tới hết TTL.

### 17.1. Lưu trữ cookies như secrets

- Mã hóa at rest nếu persistent storage/Redis theo threat model.
- Áp RBAC/tenant boundary cho vault.
- Có TTL dựa trên cookie expiry và local session TTL, lấy thời hạn chặt hơn khi cần.
- Giới hạn số cookies, mỗi cookie size và tổng bytes để chống storage exhaustion.
- Không in cookie raw trong exceptions, traces, metrics, support tickets hoặc audit event.
- Không lưu cookie trong URL/query parameter.
- Có quy trình revoke/rotate và quan sát bất thường.
- Sử dụng immutable session references trong logs, tránh identifier có thể suy ngược bí mật.

### 17.2. Xử lý fail closed khi không biết context

Nếu request không có verified identity, expired session hoặc tenant mismatch, **đừng fallback sang một CookieManager shared** hoặc dùng last-known cookie. Trả lỗi xác thực/authorization/session expired có cấu trúc, hoặc dùng rõ **service identity** khi được nghiệp vụ cho phép.

**Không có cookie an toàn thường tốt hơn cookie nhầm người.**

## 18. Timeout, retry và cookie rotation

Một HTTP attempt có thể:

- Timeout trước khi server xử lý.
- Timeout sau khi server login và phát Set-Cookie nhưng response bị mất.
- Nhận Set-Cookie rồi hỏng khi decode body.
- Nhận HTTP 302 với Set-Cookie trên response redirect.
- Nhận 401/403 có thể yêu cầu refresh hoặc session invalidation.
- Bị caller cancel trong lúc network call đang chạy.

### 18.1. Không coi timeout là logout hoặc login thành công

Khi POST login bị response timeout, có thể upstream đã tạo session nhưng caller không nhận cookie. Đừng tự dùng cookie của user trước đó. Cần quy trình login retry có giới hạn, credential scope đúng và idempotency/single-flight khi upstream hỗ trợ.

### 18.2. Retry phải giữ nguyên đúng session context

Nếu GET cart bị 503:

1. Kiểm tra operation được phép retry.
2. Đóng/tiêu thụ response trước khi retry.
3. Giữ nguyên `UpstreamSessionContext` của request gốc.
4. Lấy cookie mới từ **cùng partition** nếu session rotation đã xảy ra, không từ global last-cookie.
5. Respect maxAttempts, backoff/jitter, Retry-After, rate limits và business deadline.
6. Tránh retry POST có side effects nếu remote outcome không rõ và không có idempotency contract.

### 18.3. 401 cần policy riêng, không lấy phiên user khác

Một response 401 có thể liên quan:

- Upstream cookie hết hạn.
- User chưa đăng nhập upstream.
- Cookie bị revoke.
- Login không thành công.
- Wrong identity/cookie leak.

**Không “fix” 401 bằng cách dùng service admin cookie chung** nếu operation yêu cầu delegated user identity. Có thể refresh/re-login cho **chính partition**, với giới hạn attempts, và trả lỗi tương ứng nếu user không còn được phép.

### 18.4. Set-Cookie trên redirect

Một số login flows dùng HTTP 302/303 và Set-Cookie trước khi điều hướng. Nếu HTTP client tự follow redirects, cần biết có nhận/lưu đúng Set-Cookie ở intermediate response hay không. Nếu xử lý thủ công, luôn validate Location, scheme/host allowlist và cookie scope.

**Không forward Cookie header sang cross-origin redirect** theo cách copy thủ công không kiểm soát.

## 19. Caching với session cookies: ba tầng khác nhau

```mermaid
flowchart LR
    U["Alice / Bob"] --> A["Application in-memory/Redis cache"]
    A --> H["HTTP client / reverse proxy caches"]
    H --> C["CDN / gateway / origin"]
```

**Mỗi tầng cache có thể có key và policy khác nhau.** Sửa vault mà bỏ qua một Redis cache key chỉ gồm URI vẫn để lại lỗ hổng rò data.

### 19.1. Shared HTTP cache

Nếu response phụ thuộc vào session cookie, upstream thường nên dùng cache policy phù hợp, chẳng hạn:

```http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Vary: Cookie
Content-Type: application/json
```

`Cache-Control: private` hạn chế shared HTTP cache lưu response, `no-store` yêu cầu cache tuân chuẩn không lưu; dùng cả hai có thể dư thừa nhưng minh họa ý định bảo vệ dữ liệu riêng tư. `Vary: Cookie` có thể làm key phân biệt request headers, nhưng **không thay thế auth/authorization hoặc no-store**.

Không mặc định việc có `Set-Cookie` làm response **không thể cache** trong mọi trường hợp. Chọn Cache-Control rõ ràng.

### 19.2. Redis/Caffeine/Spring Cache

Custom application cache thường không tự đọc Cache-Control. Ví dụ unsafe:

```java
@Cacheable(cacheNames = "profile", key = "'/v1/me'")
public Profile profile(UpstreamSessionContext context) {
    return gateway.loadProfile(context);
}
```

Mọi user cùng cache key. Nếu cache thật sự cần, key phải chứa tenant/principal/session hoặc scope/version đủ để không trộn phân quyền; TTL và invalidate khi logout/revoke.

Một key data type có thể là:

```java
public record PersonalizedCacheKey(
        String tenantId,
        String principalId,
        String sessionRef,
        String upstreamServiceId,
        String operation,
        String resourceId,
        long accessPolicyVersion) {}
```

Đừng đưa raw cookie/header Authorization vào cache key có thể bị log/quan sát ngoài phạm vi được phép. Nếu permissions/resource visibility thay đổi mà key không thay đổi, vẫn có rủi ro trả stale authorized data. Với dữ liệu rất nhạy cảm, **không cache** có thể an toàn hơn.

### 19.3. Browser cache không phải backend cache

Cookie `SameSite` hay `HttpOnly` là browser controls, không kiểm soát Redis cache của server. HTTP `Cache-Control` không tự xóa dữ liệu cũ đã bị lưu vào application cache. Bảo vệ identity/cache phải được thiết kế riêng cho từng tầng.

## 20. Observability: chứng minh đúng phiên mà không log credential

Những trường nên quan sát:

| Trường/metric gợi ý | Ví dụ | Giải thích |
|---|---|---|
| `downstream.service` | partner-orders | Logical upstream |
| `operation` | get-cart | URI template/use case |
| `request.identity.kind` | delegated-user/service | Phân biệt mô hình |
| `session.partition.ref` | Opaque ID đã được phép log | Tương quan đúng partition |
| `tenant.ref` | Pseudonymized/controlled | Phân vùng nếu cần |
| `cookie.names` | Allowlisted names only | Phát hiện wrong policy, không lưu values |
| `cookie.jar.mode` | none/per-request/per-session | Audit transport |
| `session.refresh.count` | 1 | Phát hiện login storm |
| `session.rotation.count` | 2 | Quan sát phiên mới |
| `http.status_code` | 200/401/503 | HTTP status thật |
| `response.cache.hit` | true/false | Audit cache |
| `cache.partition.ref` | Controlled short ID | Phát hiện cross-user cache |
| `retry.attempt` | 1,2,3 | Retry budget |
| `proxy.route` | approved-egress | Route, không phải credential |

Đây là schema đề xuất, không phải mọi metric Spring/Micrometer/OpenTelemetry tự động sinh. **Không log session cookie values, Set-Cookie raw, Cookie request header, Authorization, Proxy-Authorization, mật khẩu hoặc private keys**.

### 20.1. Điều tra một incident Alice thấy dữ liệu Bob

Thu thập dữ liệu đã redaction:

1. Incoming principal/tenant/session reference có đúng Alice không?
2. Upstream session partition key nào được resolve?
3. Outbound request sử dụng cookie source nào: explicit vault, default headers hay hidden cookie jar?
4. Response status/Set-Cookie có update nhầm partition không?
5. Cache layer nào hit; key đã bao gồm identity/version chưa?
6. Có redirect/proxy/gateway cache gây biến đổi request không?
7. Có retries/async tasks dùng context stale không?
8. Nếu xác nhận leak, revoke affected sessions, invalidate cache và áp dụng incident response theo chính sách.

Không lấy giá trị cookie thật từ log để “tái hiện” vì điều đó tiếp tục lan truyền secrets. Dùng test credentials và request correlation có kiểm soát.

## 21. Integration test thực tế: hai CookieManager không chia sẻ phiên

Một test đơn giản có thể dùng JDK `HttpServer` để mô phỏng login và endpoint `/me`. Mỗi user tạo một `CookieManager` riêng; test kiểm tra hai giá trị `SID` không bị lẫn nhau. Đây là **test cách ly jar**, không phải test quy trình xác thực production.

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class CookieIsolationJdkTest {

    @Test
    void separateCookieJarsKeepAliceAndBobApart() throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/login", exchange -> {
            // Chỉ test fixture: query được kiểm soát bởi test.
            String query = exchange.getRequestURI().getRawQuery();
            String user = query.substring("user=".length());

            exchange.getResponseHeaders().add(
                    "Set-Cookie",
                    "SID=" + user + "; Path=/; HttpOnly");

            respond(exchange, "logged-in");
        });

        server.createContext("/me", exchange -> {
            String cookie = exchange.getRequestHeaders()
                    .getFirst("Cookie");
            respond(exchange, cookie == null ? "" : cookie);
        });

        server.start();

        URI base = URI.create(
                "http://127.0.0.1:" +
                server.getAddress().getPort());

        try (HttpClient alice = isolatedClient();
             HttpClient bob = isolatedClient()) {

            get(alice, base.resolve("/login?user=alice"));
            get(bob, base.resolve("/login?user=bob"));

            String aliceCookie = get(
                    alice, base.resolve("/me"));
            String bobCookie = get(
                    bob, base.resolve("/me"));

            assertTrue(aliceCookie.contains("SID=alice"));
            assertFalse(aliceCookie.contains("SID=bob"));

            assertTrue(bobCookie.contains("SID=bob"));
            assertFalse(bobCookie.contains("SID=alice"));

        } finally {
            server.stop(0);
        }
    }

    private static HttpClient isolatedClient() {
        CookieManager jar = new CookieManager(
                null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        return HttpClient.newBuilder()
                .cookieHandler(jar)
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    private static String get(HttpClient client, URI uri)
            throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder(uri)
                .GET().build();

        return client.send(request,
                HttpResponse.BodyHandlers.ofString()).body();
    }

    private static void respond(
            HttpExchange exchange, String value)
            throws IOException {

        byte[] body = value.getBytes(StandardCharsets.UTF_8);
        exchange.sendResponseHeaders(200, body.length);

        try (OutputStream output = exchange.getResponseBody()) {
            output.write(body);
        }
    }
}
```

Test dùng **HTTP trên loopback** với cookie giả `SID=alice/bob` để kiểm tra isolation của JDK cookie store; không dùng mô hình này để truyền session thật. Production phải dùng HTTPS/TLS verification, cookie Secure, cookie expiry, proxy policy và authorization.

**Điều quan trọng trong test:** tách `CookieManager` mới giúp Alice/Bob không cùng một store. Nó chưa chứng minh chiến lược tạo client per-session đủ khả năng scale. Với shared transport + vault, thay test này bằng assertions rằng **đúng user context được gắn vào request và Set-Cookie lưu đúng partition**.

### 21.1. Negative test bằng một CookieManager dùng chung

Để tái hiện rủi ro, trong một test fixture riêng hãy cho Alice/Bob cùng dùng một client có shared CookieManager, đăng nhập lần lượt rồi kiểm tra Cookie header gửi trong request Alice. Với name/domain/path giống nhau, jar có thể giữ phiên mới nhất hoặc trạng thái không đúng identity. Không được viết test assertion cố định về thứ tự response như một guarantee khi có concurrency; mục tiêu là chứng minh **không có per-user partition** và phát hiện mismatch.

Không dùng test này để thử với tài khoản production: tất cả session values phải là test secrets được tạo tại chỗ.

### 21.2. Test shared transport + vault

Khi dùng mô hình vault, đặt HTTP mock server ghi lại đúng request headers nhưng **không log raw cookie vào build logs**. Test có thể thu raw header trong memory test process rồi so sánh, sau đó loại bỏ. Các assertions:

1. Alice request mang chính token/cookie của Alice.
2. Bob request mang chính token/cookie của Bob.
3. Alice request **không** mang cookie Bob.
4. Bob request **không** mang cookie Alice.
5. Alice Set-Cookie response được ghi vào Alice partition.
6. Bob Set-Cookie response được ghi vào Bob partition.
7. Khi Alice logout, Bob vẫn dùng session bình thường.
8. Khi Alice đổi tenant/session, không sử dụng giá trị của tenant/session cũ.
9. Shared HTTP client không có hidden cookie jar bổ sung.
10. Custom Redis/Spring cache không trả response Alice cho Bob.

## 22. Ma trận kiểm thử cách ly người dùng, cookies và cache

| Tình huống | Cách dựng test | Kỳ vọng |
|---|---|---|
| Alice login rồi Bob login | Cùng partner origin/cookie name | Không ghi đè cross-user partition |
| Bob login rồi Alice GET | Sequential | Alice vẫn có cookie/identity Alice |
| Alice và Bob GET đồng thời | Barrier/latch | Request header không bị trộn |
| 100 users concurrent | Bounded load test | Không cross-user leakage |
| Same user, hai thiết bị | Hai local session IDs | Không nhầm nếu contract cần hai sessions |
| Same user, hai tenants | Khác tenantId | Không tái sử dụng cookie tenant cũ |
| Service account vs user account | Hai identity kinds | Không fallback từ delegated sang service |
| Set-Cookie rotation | Response mới | Đúng partition, cookie cũ không được gửi |
| Late stale response | Race refresh vs GET | Không overwrite session version mới |
| Set-Cookie Max-Age=0 | Logout từ upstream | Xóa đúng cookie scope/partition |
| Cookie expiry | Fake clock hoặc TTL điều khiển | Không gửi cookie hết hạn |
| Cookies trùng name khác Path | Partner trả nhiều cookies | Chọn đúng theo request path |
| Host-only cookie | Gọi sibling hostname | Không forward |
| Domain cookie | Test subdomain matching hợp lệ | Không vượt phạm vi |
| Secure cookie | Thử HTTP target trong test | Không gửi qua HTTP |
| Public suffix | Malformed Domain | Reject theo policy |
| Response có nhiều Set-Cookie | Hai fields riêng | Parse đầy đủ, không gộp dấu phẩy |
| Expires có dấu phẩy | Timestamp hợp lệ | Không split header sai |
| Cookie size/count quá lớn | Flood Set-Cookie | Bounded store/validation |
| Redirect same origin | 302/303 được phép | Cookie scope vẫn đúng |
| Redirect foreign origin | Location sang host lạ | Không gửi cookie hoặc token |
| Proxy CONNECT | HTTPS qua proxy | Giữ origin cookie scope |
| Shared RestClient defaultHeader | Bật anti-pattern test | Fail policy/security test |
| Shared WebClient defaultCookie | Bật anti-pattern test | Fail policy/security test |
| Apache HC5 default CookieStore | Shared client test | Phát hiện thiếu partition |
| Reactor context switch | publishOn/subscribeOn | Cookie vẫn đúng principal |
| Virtual threads | Concurrent per-task calls | Không phụ thuộc ThreadLocal |
| Cache key chỉ có URI | /me hoặc /cart/current | Phát hiện cross-user cache |
| Cache key gồm identity | Alice/Bob khác nhau | Không reuse entries |
| Cache invalidation | Logout/revoke | Entry cá nhân hóa không còn phục vụ |
| HTTP 401 + refresh | Một user hết hạn | Chỉ refresh partition đó |
| HTTP 503 + retry | Backoff/attempt 2 | Giữ original session context |
| Login timeout | Không có Set-Cookie response | Không mượn cookie người khác |
| Failed transport response | IOException/timeout | Không mutate session ngẫu nhiên |
| Logging/tracing | Kiểm log output | Không có Cookie/Set-Cookie secrets |

### 22.1. Test phải kiểm tra cả đúng data, không chỉ đúng cookie header

Một endpoint có thể trả dữ liệu cá nhân hóa từ **cache của API gateway** hoặc application layer mặc dù outbound Cookie đã đúng. Vì vậy response body test nên chứa `ownerId`/tenant được mô phỏng và assert:

```java
assertEquals("alice", aliceResponse.ownerId());
assertEquals("bob", bobResponse.ownerId());
```

Đồng thời assert cache key hoặc lookup path có identity. Một test chỉ kiểm tra HTTP 200 sẽ **không phát hiện** leak.

### 22.2. Test concurrency deterministic

Dùng `CountDownLatch`, `CyclicBarrier` hoặc mock server có request barrier để cho Alice/Bob cùng login, cùng refresh, rồi trả response theo **thứ tự đảo ngược**. Kiểm tra vault không dùng một mutable field `lastCookie` để nhận Set-Cookie.

Không phụ thuộc vào `Thread.sleep(100)` để tạo race; test như vậy dễ flaky và khó tái hiện.

### 22.3. Test cancellation và delayed response

Nếu Alice logout trong khi một outbound request Alice còn chạy và sau đó server trả Set-Cookie mới, vault **không được hồi sinh** phiên đã revoke. Cần generation check hoặc trạng thái revoked.

Tương tự, retry diễn ra sau khi local session đã hết hạn phải dừng/kiểm tra lại quyền, không tự giữ cached cookie qua logout.

## 23. Checklist review trước khi triển khai

- [ ] Đã xác định outbound identity là service, per-user hay per-tenant.
- [ ] Nếu không cần cookies, không bật cookie jar chỉ vì ví dụ có CookieManager.
- [ ] Không có singleton CookieManager/CookieStore chứa cookies của nhiều user sessions.
- [ ] Shared client/connection pool không tự thêm cookie từ hidden jar.
- [ ] Mọi cookie vault entry có tenant/principal/session/upstream partition.
- [ ] Không lấy userId/tenantId chưa xác thực từ request parameters để lookup cookie.
- [ ] Không sử dụng một mutable currentUser/currentCookie field trong interceptor singleton.
- [ ] Request-local Cookie header/cookies chỉ lấy từ đúng session partition.
- [ ] Phân tích đúng Cookie vs Set-Cookie, Domain, Path, Secure, expiry và deletion.
- [ ] Không tự parse Set-Cookie bằng split comma hoặc split semicolon đơn giản.
- [ ] Session token và cookie raw được coi là secrets, không xuất hiện trong log/trace.
- [ ] `HttpOnly`/`SameSite` không bị coi là server-to-server isolation.
- [ ] TLS certificate và hostname verification luôn bật, proxy route được phép.
- [ ] Cookie credential không bị forward sang redirect host lạ hoặc HTTP không an toàn.
- [ ] Cookie forwarding từ inbound browser có allowlist/contract rõ.
- [ ] Không dùng một shared service account session khi nghiệp vụ đòi delegated user identity.
- [ ] Cookie rotation/expiry/logout và response đến muộn được xử lý đúng generation.
- [ ] Một người logout không ảnh hưởng session của người khác.
- [ ] Khi local session revoke, responses cũ không thể tạo lại cookie phiên đó.
- [ ] Error/retry flow giữ đúng context, không fallback sang cookie bất kỳ.
- [ ] POST login/operation có side effects có retry/idempotency policy rõ.
- [ ] Cache key cho user data có đúng identity, scope và version.
- [ ] HTTP cache policies cho personalized data phù hợp (private/no-store khi cần).
- [ ] Redis/Caffeine/Spring Cache không mặc nhiên dựa vào Cache-Control mà bỏ qua key.
- [ ] Unit tests và integration tests bao gồm Alice/Bob, tenants, expiry, redirect.
- [ ] Load test xác minh không có memory/session-store bùng nổ.
- [ ] Monitoring phát hiện session leak/401 storm/cache hit sai partition mà không log credentials.

## 24. Sai lầm thiết kế thường gặp

| Anti-pattern | Rủi ro | Cách sửa |
|---|---|---|
| Một CookieManager cho mọi users | Alice dùng phiên Bob | Partition theo session/user |
| Cho rằng CookieManager thread-safe là đủ | Sai logic identity | Phân vùng và test |
| Singleton interceptor có `currentCookie` mutable | Race, rò credentials | Request-local header |
| Tạo một HttpClient mỗi request | Resource overhead | Shared transport + vault hoặc per-session bounded |
| Chỉ partition theo URI | Cùng partner host nhưng nhiều users | Identity/session key |
| Chỉ partition theo userId | Các thiết bị/tenant bị trộn | Thêm tenant/local session |
| Dùng service account chung cho /me | Tất cả users có chung account | Delegated identity hoặc tách contract |
| Forward toàn inbound Cookie header | Rò APPSESSID sang partner | Allowlist cookie + trusted origin |
| Gửi Set-Cookie nguyên vào Cookie | Sai header, lộ attributes | Parse/serialize đúng |
| Split Set-Cookie theo dấu phẩy | Hỏng Expires | Parser hỗ trợ header fields |
| Bỏ qua Secure/Domain/Path | Gửi credentials sai host/scheme | Validate cookie matching |
| Dựa vào HttpOnly/SameSite để cách ly backend | Không có browser policy trên Java | Explicit server-side checks |
| WebClient defaultCookie của Alice | Mọi caller mang Alice cookie | Request-local cookies |
| Apache HC5 default CookieStore chung | Cookie jar bị chia sẻ | Per-session context/store |
| ThreadLocal currentUser trong reactive code | Context mất/đổi thread | Explicit context/Reactor context |
| Chỉ khóa Map của CookieStore | Logic cross-user vẫn sai | Identity partition |
| Response cũ overwrite cookie mới | Session rollback | Generation/CAS hoặc serialize refresh |
| Logout chỉ xóa UI session | Upstream cookie còn sống | Vault revoke và upstream logout |
| Retry 401 bằng admin cookie chung | Privilege escalation | Refresh đúng user partition |
| Cache key chỉ URI | Trả dữ liệu Alice cho Bob | Cache key có identity/scope hoặc no-store |
| Tin `Set-Cookie` có nghĩa không cache | Shared cache có thể vẫn lưu | Cache-Control/explicit app policy |
| Log raw Cookie header | Session hijacking | Redaction và opaque references |
| Chỉ test status 200 | Không thấy dữ liệu sai người | Assert ownerId/tenant và cookie |
| Không test concurrent login | Không phát hiện race | Barrier/fault injection |
| Không giới hạn số sessions | Memory/connection exhaustion | TTL/quota/eviction policy |

## 25. Tình huống tổng hợp: OrderService kết nối ba upstreams

Một ứng dụng Spring Boot 3.3 phục vụ nhiều tenants:

- **Partner Orders:** yêu cầu login cookie cho từng end user.
- **Inventory:** dùng stateless service token cho các lệnh đọc stock.
- **Payment:** dùng mTLS/service credential và idempotency key; không dùng browser cookie.

Thiết kế:

```mermaid
flowchart TB
    A["Alice request tenant T1"] --> AUTH["Authentication + authorization"]
    B["Bob request tenant T1"] --> AUTH
    AUTH --> O["OrderService"]
    O --> C["PartnerCookieGateway"]
    O --> I["InventoryGateway"]
    O --> P["PaymentGateway"]
    C --> V["Partitioned Session Vault"]
    V --> T["Shared HTTP transport, request-local Cookie"]
    T --> PO["Partner Orders API"]
    I --> IT["Stateless service token + no cookie jar"]
    IT --> IA["Inventory API"]
    P --> PT["mTLS + idempotency key"]
    PT --> PA["Payment API"]
    O -.-> K["Per-user / per-tenant cache policy"]
```

### 25.1. Alice và Bob gọi Partner Orders

1. Inbound security layer xác minh user/tenant.
2. Gateway tạo immutable session context.
3. Vault lấy cookie ứng với đúng principal và partner origin.
4. Outbound request gắn Cookie riêng.
5. Set-Cookie response ghi về đúng partition.
6. Cache personalized cart theo identity/scope hoặc không cache.
7. Logout/revoke chỉ ảnh hưởng phiên tương ứng.

### 25.2. Inventory không cần cookie

Dùng service token với scope phù hợp, **không bật CookieManager**. Response chung chỉ cache nếu dữ liệu thật sự không phụ thuộc user/tenant hoặc nếu cache key phản ánh policy. Không dùng session của Partner Orders để gọi Inventory.

### 25.3. Payment dùng danh tính riêng

Payment mTLS xác minh cả server và client; idempotency key gắn với ý định thanh toán. Không forward cookie browser hoặc session Partner Orders tới Payment. Nếu response timeout sau POST, remote outcome có thể UNKNOWN: dùng reconciliation/partner contract, không retry mù với operation ID mới.

### 25.4. Test failure isolation

Khi Bob login/refresh sai hoặc cookie hết hạn:

- Alice vẫn dùng Partner Orders bình thường.
- Inventory vẫn dùng service credentials.
- Payment không bị tác động bởi session vault Partner Orders.
- Cache không trả giỏ hàng Bob cho Alice.
- Metrics hiển thị lỗi thuộc đúng upstream/session partition mà không lộ secret.

**Tách danh tính trước, tối ưu connection pooling sau.** Một shared HTTP connection có thể an toàn; một shared user cookie jar thì không.

## 26. Câu hỏi tự kiểm tra

1. HTTP cookie thường được server gửi bằng header nào và client gửi lại bằng header nào?
2. Vì sao session cookie được xem như bearer credential?
3. CookieManager mặc định dựa vào những thuộc tính nào để match cookies?
4. Tại sao Domain và Path không đủ để phân biệt Alice và Bob?
5. Thread-safe CookieStore có bảo đảm tách danh tính user không?
6. Chia sẻ một connection pool có đồng nghĩa chia sẻ session cookie không?
7. Thế nào là lỗi cross-user session leakage?
8. Vì sao hai login tuần tự cũng có thể lộ phiên với shared cookie jar?
9. Service account cookie dùng chung khi nào có thể hợp lệ?
10. Vì sao service identity không tương đương delegated user identity?
11. HttpOnly của browser có ngăn Java backend đọc cookie không?
12. SameSite có tự bảo vệ một Java HTTP client khỏi gửi sai Cookie không?
13. Host-only cookie và Domain cookie khác nhau thế nào?
14. Secure cookie cần được đối xử thế nào khi origin chuyển sang HTTP?
15. Vì sao không split Set-Cookie header bằng dấu phẩy?
16. Set-Cookie attributes có được gửi nguyên trong Cookie request header không?
17. Vì sao partition key đôi khi cần cả tenantId, userId và localSessionId?
18. Có những chiến lược nào để tách CookieStore khỏi shared transport?
19. Vì sao không nên tạo HttpClient mới cho mỗi request trong hệ có nhiều users?
20. `CookiePolicy.ACCEPT_ORIGINAL_SERVER` có thêm per-user partition không?
21. RestClient defaultHeader Cookie với Alice có an toàn cho Bob không?
22. WebClient defaultCookie và request-local cookies khác nhau thế nào?
23. Tại sao Spring RestClient per-request header chưa đủ nếu Apache HC5 có shared CookieStore?
24. HttpClientContext của Apache HC5 có thể giúp chia CookieStore như thế nào?
25. Một WebClient Mono có thể mất ThreadLocal context khi publishOn không?
26. Virtual threads có tự tách cookie jars cho users không?
27. Vì sao Set-Cookie từ response phải lưu về partition của request ban đầu?
28. Response cũ đến muộn sau refresh có thể gây rủi ro gì?
29. Làm sao chống một response đến sau logout hồi sinh session đã revoke?
30. Cookie deletion Max-Age=0 phải tác động đúng scope nào?
31. Vì sao không forward toàn bộ inbound browser Cookie header tới partner?
32. Cookie 401 hoặc refresh failure nên xử lý thế nào để không dùng admin session thay user?
33. Timeout sau POST login có chứng minh server không tạo phiên không?
34. HTTP cache và application cache có cùng hiểu Cache-Control không?
35. Vì sao cache key chỉ có URI /me là không an toàn?
36. Vary: Cookie có thay thế authorization và no-store không?
37. Có nên dùng raw session cookie làm Redis cache key hoặc metric label không?
38. Test nào phát hiện Alice response chứa Bob ownerId dù HTTP 200?
39. Test concurrent login cần điều khiển race bằng gì thay Thread.sleep?
40. Cách phân tách Orders, Inventory và Payment giúp tránh cross-service cookie leakage như thế nào?

## 27. Tài liệu tham khảo

- **RFC 6265 — HTTP State Management Mechanism:** [RFC 6265](https://www.rfc-editor.org/rfc/rfc6265), định dạng Set-Cookie/Cookie, Domain, Path, expiry và matching.
- **RFC 6265bis và browser cookie updates:** theo dõi tài liệu IETF HTTP State Management Mechanism cập nhật khi kiểm thử SameSite, prefix và Partitioned semantics; không suy rằng Java cookie API hỗ trợ mọi browser extension.
- **RFC 9110 — HTTP Semantics:** [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110), HTTP methods, status, Authorization, caching-related semantics.
- **RFC 9111 — HTTP Caching:** [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111), Cache-Control, private/no-store, Vary và shared cache.
- **Java SE 21:** [CookieManager](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/CookieManager.html), [CookieStore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/CookieStore.html), [CookieHandler](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/CookieHandler.html).
- **Java SE 21:** [HttpCookie](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/HttpCookie.html), [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpClient.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html).
- **Spring Framework 6.1:** [REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html), RestClient/WebClient, per-request headers và response lifecycle.
- **Spring Framework:** [WebClient.Builder](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/web/reactive/function/client/WebClient.Builder.html), default cookies; [WebClient.RequestHeadersSpec](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/web/reactive/function/client/WebClient.RequestHeadersSpec.html), request-local cookies.
- **Apache HttpClient 5:** Apache HttpComponents HttpClient 5 CookieStore và HttpClientContext APIs; kiểm tra đúng version HC5 đang sử dụng với Spring Boot 3.3.
- **OWASP:** Session Management Cheat Sheet và Cross-Site Request Forgery Prevention Cheat Sheet, về quản lý session IDs, cookie scope và nguy cơ gửi sai credentials.

Trước khi sao chép code, kiểm tra Java 21/Spring 6.1/Apache HC5/Reactor Netty dependency versions, upstream cookie contract, HTTP proxy/TLS routing và session store security của hệ thống thực tế. Bài này hoàn thành phần ghi nội dung kỹ thuật STEP 4; QA chuyên môn tách riêng ở STEP 6.

**Ghi nhớ:** **Shared HTTP transport không đồng nghĩa shared user session.** CookieManager/CookieStore theo mặc định chỉ biết URI/domain/path/expiry, **không biết Alice, Bob, tenant hay local login session**. Không dùng một cookie jar singleton cho những phiên user độc lập; nếu API không cần cookie thì đừng lưu cookie. Nếu phải dùng cookie authentication, truyền **identity tường minh**, phân vùng cookie vault theo principal/tenant/session/upstream, gắn Cookie theo từng request và lưu Set-Cookie về đúng partition. Đồng thời kiểm soát **TLS, redirects, browser-cookie forwarding, expiry, logout, rotation races, cache keys, retry, logging và concurrency tests**. Thành công HTTP 200 không có giá trị nếu response thuộc sai người dùng.
