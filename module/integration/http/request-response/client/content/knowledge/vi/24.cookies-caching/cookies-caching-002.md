# CookieManager, CookieStore hoặc CookieJar theo thư viện

## 1. Mục tiêu: quản lý cookie có trạng thái trong HTTP client

Trong chương **Cookie và cache** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, mục tiêu là thiết kế HTTP client tin cậy: xây URI, header, phương thức và response; xử lý xác thực, timeout, retry, kết nối và quan sát lỗi mạng. Một câu hỏi quan trọng là **cookie do upstream gửi trong response có được lưu và tự động gắn vào request tiếp theo hay không**.

Ví dụ một hệ thống đối tác đăng nhập bằng session cookie:

~~~http
POST /session/login HTTP/1.1
Host: portal.partner.example
Content-Type: application/json

{"account":"integration-user","password":"<fake-password>"}
~~~

~~~http
HTTP/1.1 200 OK
Set-Cookie: SESSION_ID=example-session-not-real; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json

{"state":"authenticated"}
~~~

Lần gọi sau cần gửi cookie nếu phiên hợp lệ và endpoint yêu cầu:

~~~http
GET /v1/reports/17 HTTP/1.1
Host: portal.partner.example
Cookie: SESSION_ID=example-session-not-real
Accept: application/json
~~~

Các giá trị trong ví dụ đều **giả**. Không dùng cookie/token thật trong mã, tài liệu, screenshot hay log.

Vấn đề: các thư viện không có cùng cơ chế và mặc định cookie. `java.net.CookieManager` quản lý trạng thái cho JDK HttpClient khi được gắn rõ; Apache HttpClient 5 có `CookieStore` và execution context; OkHttp dùng `CookieJar`; Spring RestClient/WebClient phụ thuộc underlying transport hoặc cookie được gắn thủ công.

### 1.1. Sau bài học, người học làm được gì?

1. Đọc đúng `Set-Cookie` và hiểu điều kiện gửi header `Cookie`.
2. Phân biệt cookie store, cookie acceptance policy, cookie selection và HTTP response cache.
3. Thiết lập JDK HttpClient với `CookieManager/CookieStore/CookiePolicy`.
4. Dùng Apache HttpClient 5 `BasicCookieStore` theo client hoặc theo execution context.
5. Dùng OkHttp `CookieJar` và triển khai một store in-memory có quy tắc rõ.
6. Hiểu cách Spring RestClient/WebClient tương tác với cookie và underlying connector.
7. Quyết định có nên tắt cookie khi tích hợp stateless APIs.
8. Cách ly cookie theo account, tenant, environment và origin; xử lý redirect, retry, logout, rotation.
9. Kiểm thử các trường hợp expiry, Domain/Path/Secure, 401/403 và rò phiên.

Ví dụ dùng Java 17+, JDK HttpClient, Spring Framework 6.1+, Apache HttpClient 5 và OkHttp 4.x/5.x với ghi chú về khác biệt phiên bản.

## 2. Cookie hoạt động trên HTTP như thế nào?

Cookie được tạo/cập nhật bởi server qua **response header `Set-Cookie`**, còn client gửi những cookie phù hợp trong **request header `Cookie`**.

~~~mermaid
sequenceDiagram
    participant App as Integration adapter
    participant Jar as Cookie store / policy
    participant Client as HTTP transport
    participant Server as Upstream
    App->>Client: POST /session/login
    Client->>Server: Login request
    Server-->>Client: 200 Set-Cookie: SESSION_ID=...
    Client->>Jar: Parse, validate, save cookie
    App->>Client: GET /reports/17
    Client->>Jar: Select cookies for scheme/host/path
    Jar-->>Client: SESSION_ID cookie
    Client->>Server: GET with Cookie header
    Server-->>Client: 200 report
~~~

Phải phân biệt **hai loại header**:

~~~http
# Response: server thiết lập một cookie và các thuộc tính.
Set-Cookie: SESSION_ID=abc123; Path=/; Secure; HttpOnly
~~~

~~~http
# Request: client gửi name=value của cookie phù hợp.
Cookie: SESSION_ID=abc123
~~~

Các thuộc tính `Path`, `Secure`, `HttpOnly` và `SameSite` **không** được gửi lại như các cặp cookie trong request header. Một response có thể chứa nhiều trường `Set-Cookie`; không nối nhiều trường lại bằng dấu phẩy như một header dạng danh sách thông thường, vì các thuộc tính như `Expires` có dấu phẩy trong ngày tháng.

### 2.1. Cookie có phải là xác thực không?

Cookie tự nó là cơ chế lưu trạng thái HTTP. Giá trị cookie có thể là:

- Session identifier dùng để truy cập một phiên đã xác thực.
- Cookie tùy chọn ngôn ngữ hoặc phân trang.
- CSRF token/double-submit token theo một giao thức riêng.
- Tracking identifier hoặc giá trị đo lường.
- Feature flag hoặc dữ liệu tùy biến.

Nếu `SESSION_ID` là bearer session identifier, ai biết giá trị đó có thể chiếm quyền truy cập cho đến khi session hết hạn hoặc bị thu hồi. Hãy xem **session cookie là secret**, tương tự Bearer token.

### 2.2. Cookie không phải HTTP cache

Cookie store lưu `name/value` gắn với domain, path, expiry và một số thuộc tính khác; HTTP cache lưu **representations/responses** cùng metadata như `ETag`, `Last-Modified`, `Cache-Control` và `Vary`. Hai tính năng khác nhau dù cùng nằm trong chương Cookie và cache.

## 3. Các thuộc tính cookie phải hiểu trước khi dùng thư viện

~~~http
Set-Cookie: SESSION_ID=example; Path=/v1; Secure; HttpOnly; SameSite=Strict; Max-Age=1800
~~~

| Thuộc tính | Mục đích | Điều cần lưu ý với Java HTTP clients |
| --- | --- | --- |
| Name/Value | Định danh và nội dung cookie | Có thể là credential, không log |
| Domain | Phạm vi hostname/domain được dùng | Không cho một origin tùy ý ghi cookie cho domain không liên quan |
| Path | Lọc URL path áp dụng | **Không phải cơ chế cách ly tenant hoặc authorization** |
| Secure | Chỉ gửi cookie trên kết nối secure theo semantics của client | Nên dùng HTTPS/TLS và không downgrade |
| HttpOnly | Giới hạn quyền truy cập từ JavaScript trong browser | **Không làm cookie bí mật với Java code hoặc logger** |
| SameSite | Giảm một số request cross-site do browser | Không giả định native HTTP clients tự áp chính sách browser |
| Max-Age | Tuổi thọ tính bằng giây; ≤0 thường là xóa | Cần kiểm expiry/eviction |
| Expires | Thời điểm hết hạn theo ngày HTTP | Max-Age có ưu tiên theo chuẩn browser khi cả hai có |
| Không có Max-Age/Expires | Session cookie | In-memory jar có thể mất khi process kết thúc |
| Partitioned | Cookie partition theo site trong một số browsers | Không giả định Java libraries hỗ trợ CHIPS |
| Prefix `__Host-`/`__Secure-` | Ràng buộc theo quy tắc browser | Kiểm tra library có áp chính sách này không |

**Quan trọng:** Cookie standards và hành vi thực tế của Java HTTP clients không hoàn toàn giống browser. Một số thư viện dùng RFC 6265 cookie matching nhưng không mô phỏng *site context* và SameSite. Phần còn lại phải do ứng dụng tự thiết kế, đặc biệt nếu HTTP client dùng thay browser để thực hiện hành động thay người dùng.

### 3.1. Host-only so với Domain cookie

~~~http
# Không có Domain: cookie gắn với origin host tạo nó.
Set-Cookie: SID=host-only; Path=/; Secure
~~~

~~~http
# Có Domain: có thể áp cho subdomains phù hợp.
Set-Cookie: SID=domain-wide; Domain=partner.example; Path=/; Secure
~~~

Hai loại có phạm vi khác nhau. Nếu sibling subdomain bị chiếm quyền, Domain cookie rộng có thể tạo nguy cơ cookie injection hoặc session confusion. Với integration riêng biệt, ưu tiên host-only khi upstream hỗ trợ và tách jar theo upstream.

### 3.2. Path lọc request, nhưng không bảo vệ danh tính

`Path=/finance` có thể khiến cookie được gắn cho `/finance/reports` nhưng không cho `/public`, tùy thuật toán matching. **Path không phải cơ chế security isolation**: cùng host có thể có nhiều ứng dụng và Java code có thể nhìn thấy cookie value dù không qua browser.

### 3.3. Secure và TLS

`Secure` giúp giới hạn việc gửi cookie trên HTTP không an toàn, nhưng không thay thế TLS validation. Không tắt hostname verification, không chuyển session cookie từ HTTPS sang HTTP qua redirect và không tự gắn thủ công cookie vào mọi request để “cho tiện”.

### 3.4. HttpOnly và SameSite không phải auth policy của client native

- `HttpOnly` kiểm soát quyền truy cập từ browser JavaScript, **không** bảo vệ cookie khỏi logging interceptor trong server-side Java.
- `SameSite=Lax/Strict/None` là semantics theo site/cross-site trong browser. Một batch client có thể không biết top-level site, navigation hoặc initiator; không được giả định nó sẽ thực thi SameSite như browser.
- `SameSite` không thay thế CSRF token hoặc authorization check.
- Cookie cần được kiểm scope ở server và bind vào session/principal; client không nên dùng cookie value làm cơ sở duy nhất để xác định quyền của một người dùng nội bộ.

## 4. So sánh nhanh: CookieManager, CookieStore, CookieJar

| Client/transport | Cấu hình hoặc interface | Trạng thái tự động khi chưa cấu hình | Phạm vi lưu trữ |
| --- | --- | --- | --- |
| JDK `java.net.http.HttpClient` | `Builder.cookieHandler(CookieManager)` | Không có CookieHandler nếu không cấu hình | Store thuộc manager được gắn |
| JDK `CookieManager` | `CookieStore + CookiePolicy` | Manager mặc định dùng in-memory store + `ACCEPT_ORIGINAL_SERVER` | Manager/store instance |
| Apache HttpClient 5 classic | `CookieStore`, `BasicCookieStore`, `HttpClientContext` | Cookie management thường được bật trong classic client | Default store của client hoặc per-context store |
| OkHttp | `CookieJar` | `CookieJar.NO_COOKIES` | Jar được cấu hình vào client |
| Spring `RestClient` | Underlying `ClientHttpRequestFactory` | Phụ thuộc JDK/HC5/Jetty/... và version/Boot settings | Transport/context |
| Spring `WebClient` | `defaultCookie`, `cookies(...)`, connector | Không có jar chuẩn chung do `WebClient` tự sở hữu | Manual hoặc connector implementation |

**Đừng nhầm một singleton HTTP client với một session cookie jar an toàn cho mọi người dùng.** Nhiều calls có thể chia sẻ TCP/TLS connection pool nhưng không nên chia sẻ HTTP session state khi danh tính khác nhau.

### 4.1. Ba trách nhiệm khác nhau

1. **Acceptance:** cookie trong response có nên được lưu? Chính sách xét origin, domain, size, expiry và rủi ro.
2. **Storage:** cookie được cất ở đâu, có TTL, replace/delete, lock và persistence không?
3. **Selection:** cookie nào phù hợp với request target và được đưa vào `Cookie`?

Không phải mọi thư viện tách ba trách nhiệm thành ba interface. Chẳng hạn `CookieJar` của OkHttp gộp policy + persistence, còn Java `CookieManager` tách `CookiePolicy` và `CookieStore`.

## 5. Quyết định đầu tiên: có cần cookie không?

Không phải API nào cũng cần trạng thái session.

### 5.1. API stateless: ưu tiên **không lưu cookie**

Với một JSON API dùng OAuth2 Bearer token, API key hoặc mTLS mà không yêu cầu session cookie, nên cân nhắc **tắt cookie management**. Lợi ích:

- Không tự học cookie mới từ những response ngẫu nhiên.
- Tránh “dính” session sau các lần gọi khác nhau.
- Giảm dữ liệu có thể rò qua redirect hoặc log.
- Dễ chạy parallel requests và load balance.
- Giảm yêu cầu cleanup, persistence và debugging.

Nếu upstream dùng cookie để load balancing, CSRF hoặc session affinity, cần xem hợp đồng trước khi tắt. Một số API có thể dùng token **và** cookie cho các mục đích riêng.

### 5.2. API stateful: cookie jar là dependency nghiệp vụ

Khi upstream yêu cầu login rồi duy trì session:

~~~mermaid
flowchart TD
    A["Tạo cookie context riêng cho principal"] --> B["POST login"]
    B --> C["Nhận Set-Cookie phù hợp"]
    C --> D["Lưu vào jar / manager"]
    D --> E["GET/POST với Cookie header từ jar"]
    E --> F{"Session valid?"}
    F -- "Có" --> G["Tiếp tục trong bounded lifetime"]
    F -- "401/403/expired" --> H["Đánh dấu session invalid"]
    H --> I["Clear jar và re-auth theo policy"]
    F -- "Logout" --> J["Revoke server-side + clear local jar"]
~~~

Không tạo `CookieJar` toàn cục nếu một HTTP service đang đại diện cho hàng trăm người dùng độc lập. Khi thay identity, session cookies phải được cô lập hoặc xóa có kiểm soát.

## 6. JDK HttpClient: gắn CookieManager đúng cách

JDK HttpClient có phương thức `HttpClient.Builder.cookieHandler(CookieHandler)`. `CookieManager` thực thi `CookieHandler` và sử dụng `CookieStore` để giữ cookies đã được chấp nhận.

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;
import java.time.Duration;

CookieManager sessionCookies = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(sessionCookies)
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(3))
        .build();
~~~

`null` ở tham số store tạo **default in-memory CookieStore**. `ACCEPT_ORIGINAL_SERVER` là chính sách chấp nhận cookie thuộc original server; không được coi nó là sandbox chống SSRF hoặc kiểm soát tenant. CookieManager được gắn ở builder, không cần thay global default.

### 6.1. Gửi login và các request tiếp theo

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

URI loginUri = URI.create(
        "https://portal.partner.example/session/login");

HttpRequest login = HttpRequest.newBuilder(loginUri)
        .timeout(Duration.ofSeconds(8))
        .header("Content-Type", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(
                "{\"account\":\"demo\",\"password\":\"fake-password\"}"))
        .build();

HttpResponse<String> first = client.send(
        login, HttpResponse.BodyHandlers.ofString());

if (first.statusCode() != 200) {
    throw new IllegalStateException("Login rejected");
}

// Request tiếp theo cùng client dùng CookieManager đã gắn.
HttpRequest next = HttpRequest.newBuilder(
        URI.create("https://portal.partner.example/v1/reports"))
        .timeout(Duration.ofSeconds(8))
        .GET()
        .build();

HttpResponse<String> second = client.send(
        next, HttpResponse.BodyHandlers.ofString());
~~~

Điều kiện: upstream thực sự gửi `Set-Cookie` được CookieManager chấp nhận; request sau phải phù hợp scope, cookie còn hạn và transport không chuyển sang origin khác. **Không chắc chắn cookie sẽ được gửi chỉ vì cả hai request dùng cùng HttpClient**: chính sách CookieManager và attributes quyết định.

### 6.2. Không cấu hình thì sao?

~~~java
HttpClient noCookies = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

// Không gắn CookieHandler vào builder.
assert noCookies.cookieHandler().isEmpty();
~~~

Đối với JDK HttpClient, khi không gắn cookie handler, `cookieHandler()` trả `Optional.empty()`. Không có cơ chế nhận `Set-Cookie` và tự replay cookie theo một manager vô hình. Caller vẫn có thể gắn header `Cookie` thủ công, nhưng đó là trách nhiệm riêng và có thể bỏ qua matching policy.

### 6.3. Vì sao không gọi CookieHandler.setDefault toàn JVM?

~~~java
// Không khuyến nghị trong ứng dụng có nhiều integration clients:
CookieHandler.setDefault(new CookieManager());
~~~

`CookieHandler.setDefault` thiết lập global handler cho một số URLConnection handlers; **không phải** cách cấu hình mỗi JDK HttpClient một session riêng. Thay trạng thái toàn JVM có thể ảnh hưởng code khác và test chạy song song. Gắn manager qua builder để phạm vi lưu cookie rõ ràng.

## 7. CookieStore trong JDK: truy vấn, xóa và vòng đời

`java.net.CookieStore` là interface có các thao tác như `add`, `get`, `getCookies`, `getURIs`, `remove` và `removeAll`.

~~~java
import java.net.CookieStore;
import java.net.HttpCookie;
import java.net.URI;

CookieStore store = sessionCookies.getCookieStore();

for (HttpCookie cookie : store.getCookies()) {
    // Chỉ dùng metadata an toàn; không in cookie.getValue().
    System.out.println(
            "cookieName=" + cookie.getName()
                    + ", secure=" + cookie.getSecure()
                    + ", expired=" + cookie.hasExpired());
}

boolean cleared = store.removeAll(); // Logout / reset session local.
~~~

**Lưu ý vận hành:** `getCookies()` trả các cookies trong store; không nên dùng việc in toàn bộ `HttpCookie` object hoặc raw header để debug, vì `toString()` có thể chứa tên và giá trị nhạy cảm.

### 7.1. CookieStore không phải CredentialStore

CookieStore lưu cookies chứ không lưu username/password hoặc OAuth tokens một cách có ngữ nghĩa. Một session cookie có thể là bearer credential, nên persistence phải chịu yêu cầu secret storage: encryption at rest, ACL, TTL, audit, revoke và cleanup.

### 7.2. In-memory store có tồn tại sau restart không?

JDK default CookieStore ở `CookieManager(null, ...)` là in-memory, thường chỉ sống theo vòng đời manager/JVM. Nó không tự được lưu vào database hay disk. Nếu business cần giữ session qua process restart, phải tự thiết kế persistent CookieStore hoặc re-login. Persistent session cookie tăng rủi ro lộ thông tin xác thực và phải có chính sách rõ.

### 7.3. Không gọi removeAll trên jar dùng chung cho người dùng khác

Nếu một shared manager giữ cookie của user A và B, `removeAll()` khi A logout sẽ làm B mất session. Đây là dấu hiệu architecture chưa phân tách state. Tốt hơn, quản lý jar per principal/session hoặc mapping có ownership rõ; một principal chỉ được clear store của chính mình.

## 8. CookiePolicy của JDK: không dùng ACCEPT_ALL để “chữa” lỗi

Có sẵn ba policy phổ biến:

| Policy | Mục đích | Phù hợp với |
| --- | --- | --- |
| `CookiePolicy.ACCEPT_ALL` | Chấp nhận mọi cookie vượt qua xử lý nội bộ | Lab có kiểm soát; thường không hợp production |
| `CookiePolicy.ACCEPT_NONE` | Không nhận cookies từ response | Stateless integration |
| `CookiePolicy.ACCEPT_ORIGINAL_SERVER` | Chỉ chấp nhận cookie của original server theo policy JDK | Session integration cần kiểm origin |

Ví dụ stateless rõ ràng:

~~~java
CookieManager rejectCookies = new CookieManager(
        null, CookiePolicy.ACCEPT_NONE);

HttpClient clientWithoutAutoCookies =
        HttpClient.newBuilder()
                .cookieHandler(rejectCookies)
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
~~~

Nếu không cần handler, có thể đơn giản **không gắn** CookieManager. Cấu hình `ACCEPT_NONE` hữu ích khi muốn bày tỏ policy ở tầng JDK nhưng **không ngăn** code khác tự thêm raw `Cookie` header.

### 8.1. Policy tùy chỉnh

Có thể dùng một `CookiePolicy` chỉ chấp nhận cookie tại một origin:

~~~java
import java.net.CookiePolicy;
import java.net.HttpCookie;
import java.net.URI;

CookiePolicy vendorOnly = (URI uri, HttpCookie cookie) ->
        "https".equalsIgnoreCase(uri.getScheme())
        && "portal.partner.example".equalsIgnoreCase(uri.getHost());

CookieManager manager = new CookieManager(null, vendorOnly);
~~~

Đây chỉ là một ví dụ về **acceptance callback**. Nó không thay thế kiểm Domain/Path của cookie, origin allowlist tại request, TLS validation, redirect policy hoặc egress policy. CookiePolicy kiểm khi **lưu**, trong khi an toàn của việc **gửi** cookie còn phụ thuộc CookieManager và target thực tế.

### 8.2. Những rủi ro còn lại

- Một cookie quá rộng Domain/Path được chấp nhận có thể áp cho request khác ngoài dự định.
- Client khác có thể dùng cùng manager instance và nhìn chung session.
- `ACCEPT_ORIGINAL_SERVER` không biết nguyên tắc isolation multi-tenant của ứng dụng.
- Không có một switch duy nhất khiến Java CookieManager tự thực thi browser SameSite, Partitioned hoặc các chính sách CSRF.

## 9. JDK CookieStore: thêm cookie thủ công để test, không tự viết Cookie header

Trong unit test có thể tạo `HttpCookie` và đưa vào store:

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.HttpCookie;
import java.net.URI;

CookieManager manager = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

URI origin = URI.create(
        "https://portal.partner.example/session");

HttpCookie fake = new HttpCookie(
        "SESSION_ID", "fake-cookie-for-test");
fake.setPath("/");
fake.setSecure(true);
fake.setHttpOnly(true);
fake.setMaxAge(300); // Seconds.

manager.getCookieStore().add(origin, fake);

// CookieManager phải chọn cookie cho URI phù hợp;
// không tự ghép header bằng String concatenation.
~~~

Ví dụ trên **chỉ minh họa API CookieStore**. Một cookie không có Domain được thêm thủ công có semantics khác cookie đã được parse từ một response; test đầy đủ nên tạo `Set-Cookie` từ HTTP test server thật và để `CookieManager.put` thực hiện acceptance.

### 9.1. Vì sao không copy raw Set-Cookie thành Cookie?

Sai:

~~~java
// Sai: Cookie request không chứa Path/Secure/HttpOnly,
// và phải được lọc theo target + expiry.
request.header("Cookie",
        response.headers()
                .firstValue("Set-Cookie")
                .orElse(""));
~~~

Request header `Cookie` không được gửi nguyên toàn bộ `Set-Cookie`; hơn nữa raw values có thể áp sang path/host ngoài scope hoặc chứa dữ liệu nhạy cảm. Cần dùng cookie parser/store/library đúng protocol.

### 9.2. Cookie trùng tên có thể tồn tại

Một cookie `SID` tại `Path=/` và một cookie `SID` tại `Path=/admin` có thể cùng tồn tại với path khác nhau; request có thể chứa nhiều cookie cùng tên theo thứ tự do implementation quyết định. Không dùng `Map<String,String>` chỉ theo name làm store chung nếu muốn mô phỏng đầy đủ semantics. Một thao tác xóa/replace phải xét cookie identity phù hợp, thường gồm name, domain và path.

### 9.3. Xóa cookie đúng cách

Server có thể thu hồi bằng:

~~~http
Set-Cookie: SESSION_ID=; Path=/; Max-Age=0; Secure; HttpOnly
~~~

Tuy nhiên path/domain khi xóa phải phù hợp cookie cũ; nếu server xóa với Path khác, một session cookie khác có thể còn tồn tại. Client cũng nên clear local jar khi logout/re-auth/thu hồi phiên theo lifecycle đã định nghĩa.

## 10. Apache HttpClient 5: CookieStore của classic client

Apache HttpClient 5 có interface `org.apache.hc.client5.http.cookie.CookieStore` và implementation `BasicCookieStore`. Đây **không phải** interface `java.net.CookieStore` của JDK, dù cùng tên.

Các import tiêu biểu:

~~~java
import org.apache.hc.client5.http.cookie.CookieStore;
import org.apache.hc.client5.http.cookie.BasicCookieStore;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.classic.methods.HttpGet;
~~~

### 10.1. Default store gắn với một client

~~~java
CookieStore cookies = new BasicCookieStore();

try (CloseableHttpClient client = HttpClients.custom()
        .setDefaultCookieStore(cookies)
        .disableRedirectHandling()
        .build()) {

    HttpGet request = new HttpGet(
            "https://portal.partner.example/v1/reports");

    Integer status = client.execute(
            request,
            response -> {
                // Response handler cần tiêu thụ/đóng entity
                // đúng API của HttpClient version đang dùng.
                return response.getCode();
            });
}
~~~

Lưu ý: với response handler, Apache classic client quản lý response lifecycle theo execution contract; nếu cần đọc entity thì đọc **trong handler**. Không return raw response để dùng tùy ý sau khi handler kết thúc.

`setDefaultCookieStore` sẽ dùng store đó khi context không cung cấp store riêng. Nếu client này đại diện cho một upstream service account duy nhất, đó có thể là lựa chọn phù hợp. **Không dùng một default store chung cho nhiều users hoặc tenants**.

### 10.2. Tắt quản lý cookie cho API stateless

~~~java
CloseableHttpClient stateless = HttpClients.custom()
        .disableCookieManagement()
        .disableRedirectHandling()
        .build();
~~~

`disableCookieManagement()` vô hiệu automatic cookie handling của Apache HTTP execution chain. Nó không có nghĩa bạn không thể cố tình thêm raw `Cookie` header bằng application code; chính sách code review cần cấm điều đó khi không hợp contract.

### 10.3. Cookie spec/policy theo phiên bản

Apache HC5 có `StandardCookieSpec` và `RequestConfig` để cấu hình cookie spec tùy version. Không sử dụng các constants của Apache HttpClient 4.x như thể chúng chắc chắn tương thích HC5. Đối với cookie bất thường của provider, cần xem spec/tài liệu đúng dependency version, test và không hạ policy xuống mức quá rộng chỉ để response được chấp nhận.

## 11. Apache HttpClientContext: tách CookieStore theo logical session

Một application có thể tái sử dụng **một HTTP transport** nhưng chọn cookie store khác nhau theo một principal đã xác thực.

~~~java
import org.apache.hc.client5.http.cookie.BasicCookieStore;
import org.apache.hc.client5.http.cookie.CookieStore;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.protocol.HttpClientContext;

CookieStore sessionA = new BasicCookieStore();
CookieStore sessionB = new BasicCookieStore();

try (CloseableHttpClient client = HttpClients.custom()
        .disableRedirectHandling()
        .build()) {

    HttpClientContext ctxA = HttpClientContext.create();
    ctxA.setCookieStore(sessionA);

    HttpClientContext ctxB = HttpClientContext.create();
    ctxB.setCookieStore(sessionB);

    // Với các request tuần tự, ctxA đại diện session A,
    // ctxB đại diện session B.
    int aStatus = client.execute(
            new HttpGet(
                    "https://portal.partner.example/v1/overview"),
            ctxA,
            response -> response.getCode());

    int bStatus = client.execute(
            new HttpGet(
                    "https://portal.partner.example/v1/overview"),
            ctxB,
            response -> response.getCode());
}
~~~

Các request cần thực sự được login/nhận Set-Cookie trước khi cookie xuất hiện trong store; ở đây chỉ minh họa **scope của context**.

**Quan trọng với concurrency:** `HttpClientContext` chứa nhiều execution attributes mutable, không nên dùng cùng một context instance cho nhiều exchanges đang chạy song song. Có thể tạo context **mới cho từng exchange** rồi gắn cùng `CookieStore` của một session nếu cần chạy concurrent requests. `BasicCookieStore` có contract thread-safe, nhưng nghiệp vụ login/logout/refresh session vẫn có race và cần điều phối theo principal.

### 11.1. Session store không đồng nghĩa connection pool

- TCP/TLS connection có thể được reuse nếu route, security settings và pooling policy tương thích.
- Cookie được chọn dựa trên HTTP request context, không phải connection identity.
- Hai users không được share cookie state, dù dùng chung một transport/pool.
- Với mTLS principal/proxy policy khác nhau, cần cân nhắc tách transport/connection pool.
- Nếu transport hoặc authentication scheme cache có state riêng, cần đánh giá thêm trước khi dùng chung giữa identities.

### 11.2. Thiết kế provider theo principal

~~~java
interface SessionStoreProvider {
    CookieStore forAuthorizedPrincipal(PrincipalId principal);
    void invalidate(PrincipalId principal);
}
~~~

`PrincipalId` là đối tượng đã được authentication/authorization layer xác minh, **không phải** string user/tenant do caller tự khai. Store provider cần concurrency controls, TTL/eviction, quota và cleanup khi logout. Trong ứng dụng multi-node, mỗi instance có thể cần re-login hoặc backend store dùng chung, tùy contract và chính sách secrets.

## 12. OkHttp: CookieJar giữ policy và persistence

OkHttp dùng interface `okhttp3.CookieJar`:

~~~java
public interface CookieJar {
    void saveFromResponse(
            HttpUrl url, List<Cookie> cookies);

    List<Cookie> loadForRequest(HttpUrl url);
}
~~~

- `saveFromResponse` được gọi khi OkHttp nhận cookie từ response và cho phép implementation quyết định lưu.
- `loadForRequest` trả các cookie phù hợp với URL request, chưa hết hạn.
- OkHttp dùng `Cookie.matches(HttpUrl)` để kiểm domain, path và secure scheme theo API.
- `CookieJar.NO_COOKIES` không nhận/lưu cookies.

Mặc định OkHttp không tự có persistent browser-like cookie jar. Nếu không cấu hình jar khác, hành vi là không nhận cookie tự động. Không nhầm OkHttp `Cache` (disk HTTP response cache) với `CookieJar`.

### 12.1. Tắt cookies một cách hiển thị rõ ràng

~~~java
import okhttp3.CookieJar;
import okhttp3.OkHttpClient;

OkHttpClient stateless = new OkHttpClient.Builder()
        .cookieJar(CookieJar.NO_COOKIES)
        .followRedirects(false)
        .build();
~~~

### 12.2. Gắn jar cho một phiên riêng

~~~java
CookieJar sessionJar = new SessionMemoryCookieJar();

OkHttpClient sessionClient = new OkHttpClient.Builder()
        .cookieJar(sessionJar)
        .followRedirects(false)
        .build();
~~~

Không tạo một jar per HTTP request nếu cần duy trì session; cần giữ cùng jar qua login và các calls tiếp theo **của cùng principal**. Không dùng jar singleton toàn ứng dụng khi requests đại diện nhiều tenants.

## 13. OkHttp: ví dụ CookieJar in-memory có kiểm expiry và matching

Một implementation tối thiểu cần lưu cookies và thay cookie cũ có cùng identity. Dùng `Cookie.matches(url)` của OkHttp, không tự viết một hàm so substring hostname.

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import okhttp3.Cookie;
import okhttp3.CookieJar;
import okhttp3.HttpUrl;

public final class SessionMemoryCookieJar
        implements CookieJar {

    private final List<Cookie> stored =
            new ArrayList<>();

    @Override
    public synchronized void saveFromResponse(
            HttpUrl url,
            List<Cookie> incoming) {

        long now = System.currentTimeMillis();
        stored.removeIf(c -> c.expiresAt() <= now);

        for (Cookie cookie : incoming) {
            // Thay bản cũ theo name, domain, path.
            stored.removeIf(old ->
                    old.name().equals(cookie.name())
                    && old.domain().equals(cookie.domain())
                    && old.path().equals(cookie.path()));

            if (cookie.expiresAt() > now) {
                stored.add(cookie);
            }
        }
    }

    @Override
    public synchronized List<Cookie> loadForRequest(
            HttpUrl url) {

        long now = System.currentTimeMillis();
        stored.removeIf(c -> c.expiresAt() <= now);

        List<Cookie> result = new ArrayList<>();
        for (Cookie cookie : stored) {
            if (cookie.matches(url)) {
                result.add(cookie);
            }
        }
        return List.copyOf(result);
    }

    public synchronized void clear() {
        stored.clear();
    }
}
~~~

### 13.1. Vì sao đây mới là ví dụ học tập?

- Dùng `synchronized` để bảo vệ danh sách mutable trước requests đồng thời.
- Lọc expiry trước khi chọn cookies.
- Dựa vào OkHttp `Cookie.matches(url)` cho domain/path/secure matching.
- Không ghi value ra log.
- Có thao tác clear để logout/reset session.

Nhưng nó **chưa phải cookie store production hoàn chỉnh**:

1. Không có giới hạn số lượng cookies, kích thước cookie, quota theo domain và chính sách eviction.
2. Không có persistence/TTL lifecycle của whole session và auto re-authentication.
3. Không lọc theo allowlist upstream/tenant trong `saveFromResponse`, ngoài parser/policy của OkHttp.
4. Không mô phỏng browser SameSite/Partitioned rules.
5. Không bảo vệ cookie state khỏi một caller khác nếu cùng jar bị chia sẻ sai.
6. Không triển khai tracing/audit/credential rotation.
7. Một implementation production phải kiểm hành vi đổi host/domain, duplicate cookies và proxy/redirect theo chính dependency version.

Với hàng chục nghìn cookies hoặc tốc độ cao, dùng collection/expiration strategy có cấu trúc hơn, nhưng tránh tự sáng chế một browser cookie spec thiếu kiểm thử.

### 13.2. Không dùng Map chỉ theo tên cookie

Hai cookies cùng name nhưng Domain/Path khác nhau vẫn là hai cookies khác scope. `Map<String, Cookie>` keyed by `name` sẽ làm mất một cookie hoặc trả sai path. Identity trong ví dụ dùng `name+domain+path`, còn matcher dùng API thư viện.

### 13.3. Logout

~~~java
// Sau khi gửi logout/revoke đến server theo contract:
sessionJar.clear();
~~~

Clear jar chỉ xóa local state. Nếu session token đã bị lộ, **server-side revocation** vẫn cần thiết khi upstream hỗ trợ; clear local không vô hiệu hóa bản sao token ở nơi khác.

## 14. Spring RestClient: cookie behavior đến từ request factory

`RestClient` là facade của Spring. Tự nó cung cấp request builders và message conversion, còn network/cookie handling do `ClientHttpRequestFactory` thực hiện. Vì vậy **không có câu trả lời “RestClient mặc định luôn lưu cookie” cho mọi transport**.

Ví dụ dùng JDK HttpClient với CookieManager rõ ràng:

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

CookieManager cookies = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient jdk = HttpClient.newBuilder()
        .cookieHandler(cookies)
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

RestClient partner = RestClient.builder()
        .baseUrl("https://portal.partner.example")
        .requestFactory(
                new JdkClientHttpRequestFactory(jdk))
        .build();
~~~

Đây là một session client dành cho **một principal/identity**. Login qua `partner.post().uri("/session/login")...`, rồi request tiếp theo qua cùng RestClient sẽ dùng cookie handling của JDK transport nếu upstream Set-Cookie được chấp nhận.

### 14.1. RestClient dùng Apache HC5

Có thể tạo `CloseableHttpClient` của Apache với `setDefaultCookieStore(store)` hoặc `disableCookieManagement()`, rồi truyền vào `HttpComponentsClientHttpRequestFactory`. Khi Spring Boot tự chọn request factory, dependency trên classpath hoặc cấu hình Boot có thể thay transport. Hãy kiểm tra **factory thực ở production**, không suy từ API RestClient.

~~~java
import org.apache.hc.client5.http.cookie.BasicCookieStore;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;

var store = new BasicCookieStore();
var apache = HttpClients.custom()
        .setDefaultCookieStore(store)
        .disableRedirectHandling()
        .build();

RestClient client = RestClient.builder()
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apache))
        .baseUrl("https://portal.partner.example")
        .build();
~~~

Tầng ứng dụng chịu trách nhiệm quản lý lifecycle của `apache` cùng RestClient, không đóng transport sau mỗi request. Không share `store` qua nhiều principals.

### 14.2. Không coi `baseUrl` là origin security boundary

Một URI tuyệt đối trong method call có thể bypass base URL. Nếu client mang session cookie, chỉ expose API nội bộ nhận resource ID hoặc route đã định nghĩa, kiểm origin và disable/cẩn trọng redirect. Cookie matcher có thể lọc theo domain nhưng không phải là SSRF defense.

### 14.3. Spring Boot version-specific settings

Các phiên bản Spring Boot mới có cấu hình chung cho cookie handling của HTTP clients, nhưng property names/semantics có thể khác Boot 3.x. **Không copy một property từ tài liệu Boot 4 vào ứng dụng Boot 3 rồi cho rằng đã tắt cookie.** Dùng request factory/connector rõ ràng, hoặc đối chiếu reference của **đúng Boot minor version** và integration tests.

## 15. Spring WebClient: defaultCookie khác cookie jar

WebClient cung cấp:

~~~java
WebClient client = WebClient.builder()
        .baseUrl("https://portal.partner.example")
        .defaultCookie("locale", "vi")
        .build();
~~~

`defaultCookie` thêm **một giá trị cấu hình cố định** vào requests nếu request chưa có cookie cùng tên; nó không có nghĩa WebClient tự đọc `Set-Cookie` từ response rồi cập nhật `defaultCookie`.

Cookie của từng request:

~~~java
Mono<String> response = client.get()
        .uri("/v1/profile")
        .cookie("theme", "dark")
        .retrieve()
        .bodyToMono(String.class);
~~~

Đọc cookies do upstream trả qua `ClientResponse.cookies()`:

~~~java
Mono<String> body = client.get()
        .uri("/session/status")
        .exchangeToMono(res -> {
            var cookies = res.cookies();
            // Nếu cần, đưa qua tầng quản lý phiên có validation.
            // Không log raw ResponseCookie value.
            return res.bodyToMono(String.class);
        });
~~~

### 15.1. WebClient có tự duy trì session cookie không?

**Không nên giả định.** WebClient không định nghĩa một `CookieJar` dùng chung, tự động lưu và replay cho mọi connector. Với Reactor Netty mặc định thông dụng, không có một browser-like persistent cookie jar tự động được tạo chỉ nhờ gọi `WebClient.builder()`.

Muốn tự động lưu cookie, có hai hướng:

- Chọn connector/HTTP client hỗ trợ cookie handler/store và cấu hình nó cụ thể, theo version.
- Xây tầng quản lý session theo identity với cookie parser/matcher đã được kiểm thử, tự gắn cookie hợp lệ cho request.

Không nên lưu `ResponseCookie.toString()` rồi nhét vào request `Cookie`. Request cookie chỉ gồm name/value phù hợp; cần scope/expiry/security filters.

### 15.2. WebClient dùng JDK ClientHttpConnector

Với Spring Framework có `JdkClientHttpConnector`, bạn có thể gắn một JDK HttpClient đã cấu hình CookieManager:

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;
import org.springframework.http.client.reactive.JdkClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

CookieManager manager = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient jdk = HttpClient.newBuilder()
        .cookieHandler(manager)
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

WebClient webClient = WebClient.builder()
        .baseUrl("https://portal.partner.example")
        .clientConnector(
                new JdkClientHttpConnector(jdk))
        .build();
~~~

Khi dùng connector đó, cookie handling được ủy nhiệm cho JDK HttpClient. Phải test thực tế với Spring/JDK version và hiểu lifecycle/cancellation/redirects. Nếu ứng dụng chủ yếu dùng Reactor Netty vì non-blocking characteristics và Reactor integrations, đổi connector có thể có trade-offs.

### 15.3. Reactive concurrency và identity

Không dùng một singleton `WebClient.defaultCookie("SESSION_ID", keyAtStartup)` để giữ cookie đăng nhập cho nhiều người. Giá trị này cố định và có thể bị gửi sai account. Nếu một reactive service phải đại diện nhiều users, tạo session state per authorized principal và chọn cookie theo subscription/operation; tránh `ThreadLocal` vì một Reactor chain có thể đổi thread.

## 16. Redirects, cookies và origin isolation

Một HTTP response có thể trả:

~~~http
HTTP/1.1 302 Found
Location: https://other.example/path
Set-Cookie: SID=example; Path=/; Secure; HttpOnly
~~~

Khi automatic redirects bật, các behavior cần xác minh:

1. Transport có lưu Set-Cookie từ response 302 trước khi follow hay không?
2. Cookie có được gắn đúng scheme/host/path cho redirect target hay không?
3. Raw `Cookie` hoặc Authorization header do application gắn thủ công có bị forward sai origin hay không?
4. Redirect có đổi method/body (301/302/303/307/308) không?
5. Host sau redirect có được allowlist và DNS/IP policy kiểm soát không?
6. User/session store có bị dùng cho target thuộc trust boundary khác không?

Với integration mang cookie xác thực, **ưu tiên tắt auto-follow redirects**. Nếu contract yêu cầu redirect, xử lý từng hop với origin allowlist và cookie matching ở hop mới. Có thể không gửi Cookie sang target khác ngay cả khi Domain attribute có vẻ cho phép, nếu app policy nghiêm hơn.

### 16.1. Cookie matching không chống SSRF

Một attacker-controlled URL có thể gây request đến network internal, dù không có Cookie header. CookieJar chỉ quyết định state nào được gửi, không cấp quyền cho socket dial. Cần validate scheme/host/port, DNS-to-connect/egress và redirect policy riêng.

### 16.2. Tránh copy inbound Cookie sang outbound

Sai:

~~~java
// Không forward toàn bộ cookie browser/user sang hệ thống khác!
outbound.headers(h ->
        h.set("Cookie", inbound.getHeader("Cookie")));
~~~

Inbound cookie thuộc browser/webapp origin khác. Không chuyển nó sang partner API, trừ khi có một protocol delegation được thiết kế, kiểm quyền và scope đầy đủ.

## 17. Cookie, Bearer token, API key và session fixation

Một HTTP client có thể đồng thời gửi Bearer token, API key, mTLS certificate và cookie. Những credential này có **nguồn gốc và scope khác nhau**.

| Hình thức | Điểm cần bảo vệ |
| --- | --- |
| Session cookie | Jar isolation, expiry, CSRF/session fixation, revoke |
| Bearer token | Audience/scope, expiry, rotation, log redaction |
| API key | Header scope, secret store, per-upstream configuration |
| mTLS | Certificate/private key và transport identity |
| HMAC signing | Shared secret, canonical bytes, timestamp/nonce |
| Proxy credentials | Không forward sang origin server |

### 17.1. Session fixation và cookie injection

Nếu upstream không tạo session ID mới sau login hoặc chấp nhận cookie quá rộng từ subdomain không tin cậy, có thể tạo session fixation/cookie tossing. Client không tự sửa lỗi server này, nhưng có thể:

- Không nhận cookies từ origins không được phép.
- Tách cookie jar per partner và per principal.
- Yêu cầu session ID rotation sau authentication theo contract.
- Không gửi sẵn một session cookie lấy từ user input.
- Xác minh session thuộc đúng principal sau login.
- Logout/revoke và clear local store khi identity thay đổi.

### 17.2. Không “dùng thử” cookies khác nhau để né 401/403

401/403 có thể do expired session, thiếu scope, CSRF token, account khóa hoặc upstream lỗi cấu hình. Không retry vô hạn và không dùng cookie của tenant khác để “chữa” lỗi. Nếu session được xác nhận expired, quy trình re-login một lần có synchronization/budget và không lặp lại side effect thiếu idempotency.

## 18. Cookie store khác HTTP response cache

Đây là điểm quan trọng trong chương **Cookie và cache**: cookie jar lưu **trạng thái cần gắn vào request**, còn HTTP response cache lưu **representation** đã nhận và metadata để dùng lại.

| Tiêu chí | Cookie store | HTTP response cache |
| --- | --- | --- |
| Lưu dữ liệu | Cookie name/value, domain/path/expiry | Response status, headers/body và cache metadata |
| Dữ liệu đầu vào | Response `Set-Cookie` | Cacheable HTTP responses |
| Cách sử dụng | Sinh request `Cookie` khi scope phù hợp | Trả cached representation hoặc revalidate |
| Thời hạn | `Max-Age` và `Expires` của cookie | `Cache-Control`, freshness, validators |
| Isolation | Theo origin và logical session/tenant | Theo request cache key, `Vary` và private/shared rules |
| Nguy cơ | Session ID gửi sai host/user | Nội dung của user A trả cho user B |

### 18.1. CookieJar của OkHttp không phải OkHttp Cache

~~~java
OkHttpClient client = new OkHttpClient.Builder()
        .cookieJar(sessionCookieJar)
        // .cache(new Cache(directory, maxBytes)) là tính năng khác.
        .build();
~~~

Một cookie jar hoạt động bình thường không tạo disk cache, và bật disk cache không tự tạo cookie session. JDK HttpClient `CookieManager` cũng không tự thêm general-purpose HTTP response cache. Apache HttpClient 5 có chức năng caching tách riêng khỏi `BasicCookieStore`. RestClient/WebClient kế thừa behavior từ transport, proxy và tầng caching mà ứng dụng cấu hình.

### 18.2. Cảnh báo response cache cá nhân hóa

~~~http
GET /v1/profile HTTP/1.1
Host: portal.partner.example
Cookie: SID=fake-A
~~~

Nếu một response chứa dữ liệu của A bị shared cache trả cho B, đó là rò thông tin ngay cả khi cookie jar của A/B vẫn được cô lập. Với endpoint session-sensitive, yêu cầu upstream có cache directives phù hợp, ví dụ:

~~~http
Cache-Control: private, no-store
~~~

`Vary: Cookie` giúp cache phân biệt variants dựa trên Cookie header nhưng **không thay thế access control** và không đủ nếu shared cache có key sai, policy sai hoặc nội dung rất nhạy cảm. Không tự suy rằng response có `Set-Cookie` mặc nhiên không được cache trong mọi hoàn cảnh: phải đánh giá HTTP caching semantics thực tế.

### 18.3. ETag và Last-Modified không phải cookie

`ETag` và `If-None-Match` dùng kiểm tra representation, còn `Set-Cookie` và `Cookie` dùng duy trì HTTP state. Một server có thể trả cả hai nhưng không nên dùng ETag làm session identifier hoặc coi `304 Not Modified` là sự kiện đăng nhập.

## 19. Vòng đời session: login, refresh, logout, revoke

~~~mermaid
stateDiagram-v2
    [*] --> UNAUTHENTICATED
    UNAUTHENTICATED --> LOGGING_IN: Start login
    LOGGING_IN --> ACTIVE: Set-Cookie accepted + verified
    LOGGING_IN --> FAILED: Login rejected
    ACTIVE --> ACTIVE: Subsequent valid requests
    ACTIVE --> EXPIRED: Cookie expired / session invalid
    ACTIVE --> LOGGING_OUT: Logout requested
    EXPIRED --> LOGGING_IN: Re-auth within budget
    LOGGING_OUT --> CLOSED: Server revoke + local clear
    FAILED --> UNAUTHENTICATED: Policy-controlled retry
    CLOSED --> [*]
~~~

CookieStore không tự biết server đã revoke một session. Nó chỉ lưu những cookie đã nhận và xóa theo expiry/caller operations. Một quy trình re-login/logout đúng phải gắn với trạng thái nghiệp vụ.

| Sự kiện | Local jar/store | Hành vi tiếp theo |
| --- | --- | --- |
| Login thành công | Lưu cookie hợp lệ | Cho request cùng principal dùng |
| Upstream refresh cookie | Update theo cookie identity | Request mới dùng state mới |
| Cookie hết hạn | Không chọn cookie expired | Re-auth nếu được phép |
| HTTP 401 do session expired | Invalidate trạng thái đúng principal | Single-flight re-auth giới hạn |
| HTTP 403 do thiếu scope | Không coi chắc chắn là expired | Báo authz error |
| Logout | Clear store thuộc principal | Revoke server-side nếu hỗ trợ |
| Credential bị lộ | Local clear chưa đủ | Server revoke/rotate, điều tra |
| Process restart | In-memory jar mất | Login lại hoặc restore bảo mật |
| Tenant đổi account | Không reuse jar cũ | Tạo context/store phù hợp |

### 19.1. Khi nhiều request đồng thời login

Nếu 20 request cùng bị 401 và tất cả tự login, upstream có thể phát 20 session cookies và mỗi response ghi đè session trước đó. Dùng **single-flight refresh theo principal** hoặc một state machine có synchronization. Nếu upstream chỉ cho một phiên/account cùng lúc, cần kiểm soát cụ thể.

### 19.2. Cookie mới không làm retry POST an toàn

POST đã được server xử lý nhưng response bị mất có remote outcome **unknown**. Re-login rồi retry ngay với một session cookie mới vẫn có thể tạo tác vụ/giao dịch trùng. Retry phải dựa trên idempotency, reconciliation, deadline và bản chất phương thức HTTP.

## 20. Concurrency, giới hạn bộ nhớ và persistence của jar

CookieStore/CookieJar là state mutable, nên có thể xuất hiện:

- Concurrent request A chọn cookie đúng lúc B nhận Set-Cookie cập nhật.
- Logout xảy ra khi một request đang gửi body.
- Response tới muộn ghi đè cookie của lần login mới.
- Nhiều sessions cùng dùng singleton field `currentCookie`.
- Store tăng vô hạn khi upstream trả cookie mới mỗi response.
- Cookie persist sau restart dù server đã đổi session policy.

### 20.1. Tách thread-safety khỏi session correctness

| Lớp | Cần kiểm tra |
| --- | --- |
| `BasicCookieStore` Apache HC5 | Được tài liệu hóa thread-safe; vẫn không biết business identity |
| Custom `CookieJar` | Synchronization, replacement, expiry và matching |
| `HttpClientContext` | Không reuse một mutable execution context cho calls đồng thời |
| Session registry | Principal → store, TTL/eviction/access checks |
| Login refresh | Lock/single-flight để không phát lại concurrent login |
| Logout | Invalidate đúng principal và xử lý calls in-flight |
| Persistent store | Atomic updates, encryption, permissions và backup policy |

### 20.2. Resource budgets

Không chấp nhận số cookie/dung lượng cookie không giới hạn chỉ vì upstream đã trả response. Áp các giới hạn có chủ đích:

1. Max cookies per session/origin; max name/value/header length.
2. Session TTL và idle expiry.
3. Expired-cookie cleanup, eviction theo principal.
4. Quota active sessions per tenant.
5. Không tự persist mọi `Set-Cookie` từ error/redirect.
6. Không cho `Cookie` request header tăng đến mức gây 431 hoặc gateway rejection.
7. Metrics chỉ dùng metadata và các labels cardinality thấp.

### 20.3. Persistent cookies là secrets at rest

Nếu phải giữ session qua restart, cần encryption at rest, ACL, rotation key mã hóa, audit và cơ chế revoke trên mọi replicas. Tránh serialize raw cookies vào config snapshots, crash dumps, tickets hoặc log. Với service-to-service APIs, re-login sau restart thường đơn giản và ít rủi ro hơn persist một bearer session ID không cần thiết.

## 21. Những edge cases Domain, Path, expiry và redirect

### 21.1. Host-only và Domain

Cookie nhận từ `api.partner.example` không có Domain là host-only và không tự sang sibling host `files.partner.example`. Cookie có `Domain=partner.example` có thể áp cho subdomains nếu được chấp nhận. Ứng dụng có thể dùng **origin allowlist chặt hơn** matching mặc định để hạn chế cookie injection hoặc rò session.

### 21.2. Path không phải startsWith tùy tiện

Cookie `Path=/reports` có thể phù hợp `/reports/17` nhưng không đồng nghĩa phù hợp `/reports-old`. Đừng dùng một phép so chuỗi tiền tố thô để thay thế matching algorithm của library.

### 21.3. Case, IDN và IPv6

Hostname DNS không phân biệt chữ hoa/chữ thường; cookie value thường phân biệt case. Nếu có IDN/punycode, IPv6 literal, trailing dot hoặc hostname normalization khác nhau, hãy test parser/transport thực. Không tự lowercase cookie value hoặc tin raw hostname substring.

### 21.4. Expires và Max-Age

`Max-Age=0` thường xóa cookie. Một cookie không có `Max-Age/Expires` là session cookie theo semantics hiện đại, nhưng jar native có thể giữ đến khi process kết thúc. Nếu cả Max-Age và Expires có mặt, browsers ưu tiên Max-Age; **parser JDK/Apache/OkHttp có khác biệt theo version**, nên phải test đúng dependency/upstream. Không dùng đồng hồ tắt bật tùy ý trong production để “fix” expiry.

### 21.5. Redirect và Secure

Khi HTTPS chuyển sang HTTP, `Secure` cookie không nên được gửi. Nhưng nếu application tự copy raw `Cookie` header, nó có thể bỏ qua matching. Tắt auto redirects khi upstream mang session credentials, hoặc kiểm toàn bộ hop, host, scheme và không forward cookie sai scope.

## 22. Phân loại lỗi và cookie retry policy

| Tình huống | Nhóm | Hành động |
| --- | --- | --- |
| HTTP 401 | AUTHENTICATION | Xác minh session invalid theo contract; re-auth giới hạn |
| HTTP 403 | AUTHORIZATION / CSRF | Không retry vô hạn, kiểm quyền/token |
| HTTP 302 đến trang login | SESSION_EXPIRED khả dĩ | Không auto-follow ngoài allowlist |
| HTTP 429 | RATE_LIMIT | Retry-After, quota và deadline |
| HTTP 503 | UPSTREAM_ERROR | Retry backoff có giới hạn |
| DNS/TCP/TLS lỗi | TRANSPORT | Chưa nhận HTTP status, không gán 401 giả |
| POST timeout sau body | UNKNOWN_REMOTE_OUTCOME | Idempotency/reconciliation |
| Set-Cookie xoá cookie | SESSION_UPDATE | Update đúng jar dù response là lỗi |
| Cookie expired ở client | LOCAL_SESSION_EXPIRED | Re-login theo policy |
| Người dùng logout | CANCEL/LOGOUT | Clear jar, không retry bằng credential cũ |

Cookie store có thể được cập nhật giữa hai attempts. Nếu transport tự retry ở tầng dưới và application có một re-auth workflow riêng, cần hiểu attempt nào dùng cookie nào; một logical operation có thể phát nhiều network exchanges. Ghi version/state của session **không bí mật** khi cần chẩn đoán, không log value.

## 23. Unit tests JDK CookieManager/CookieStore

Một test có thể mô phỏng `Set-Cookie` và hỏi manager chọn cookies cho URI nào. Dùng cookie giả, không dùng session thực.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class JdkCookieManagerTest {
    @Test
    void storesAndSelectsCookie() throws Exception {
        CookieManager manager = new CookieManager(
                null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        URI login = URI.create(
                "https://portal.partner.example/session/login");

        manager.put(login, Map.of(
                "Set-Cookie",
                List.of("SID=fake; Path=/; Secure; HttpOnly")));

        assertTrue(manager.getCookieStore()
                .getCookies().stream()
                .anyMatch(c -> "SID".equals(c.getName())));

        var requestCookies = manager.get(
                URI.create(
                        "https://portal.partner.example/reports"),
                Map.of());

        assertTrue(requestCookies.values().stream()
                .flatMap(List::stream)
                .anyMatch(v -> v.contains("SID=fake")));
    }

    @Test
    void acceptNoneRejectsSetCookie() throws Exception {
        CookieManager manager = new CookieManager(
                null, CookiePolicy.ACCEPT_NONE);

        manager.put(
                URI.create("https://portal.partner.example/login"),
                Map.of("Set-Cookie",
                        List.of("SID=fake; Path=/; Secure")));

        assertTrue(manager.getCookieStore()
                .getCookies().isEmpty());
    }
}
~~~

Tùy JDK và cookie version, cách serialize header có thể chứa quoting/version metadata khác; test nên ưu tiên semantics và xác minh bằng HTTP test server thay vì chỉ assert nguyên chuỗi. Cần test thêm logout `removeAll()`, Secure cookie không gửi qua HTTP, host/path matching và hai managers khác nhau không chia sẻ state.

## 24. Kiểm thử OkHttp CookieJar và Apache CookieStore

### 24.1. OkHttp: kiểm Domain/Path/Secure bằng Cookie.matches

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import okhttp3.Cookie;
import okhttp3.HttpUrl;
import org.junit.jupiter.api.Test;

@Test
void cookieJarRespectsScope() {
    SessionMemoryCookieJar jar =
            new SessionMemoryCookieJar();

    HttpUrl origin = HttpUrl.get(
            "https://portal.partner.example/login");

    Cookie cookie = Cookie.parse(origin,
            "SID=fake; Path=/reports; Secure; HttpOnly");
    assertNotNull(cookie);

    jar.saveFromResponse(origin, List.of(cookie));

    assertEquals(1, jar.loadForRequest(HttpUrl.get(
            "https://portal.partner.example/reports/17")).size());

    assertTrue(jar.loadForRequest(HttpUrl.get(
            "https://portal.partner.example/other")).isEmpty());

    assertTrue(jar.loadForRequest(HttpUrl.get(
            "http://portal.partner.example/reports/17")).isEmpty());

    assertTrue(jar.loadForRequest(HttpUrl.get(
            "https://unrelated.example/reports/17")).isEmpty());

    jar.clear();
    assertTrue(jar.loadForRequest(origin).isEmpty());
}
~~~

Đây là ví dụ API Java của OkHttp với các phiên bản hỗ trợ `HttpUrl.get(String)` và `Cookie.parse(HttpUrl,String)`. Hãy kiểm API theo dependency version, đặc biệt khi đổi từ OkHttp 4 sang OkHttp 5/Kotlin. Bổ sung tests Max-Age=0, same name different paths, concurrent save/load và số cookie vượt quota.

### 24.2. Apache HC5: kiểm tách context A/B

Một integration test đáng tin cậy:

1. Tạo `BasicCookieStore A` và `BasicCookieStore B`.
2. Tạo `HttpClientContext A/B`, mỗi context gắn đúng store.
3. Dùng chung `CloseableHttpClient`/connection pool.
4. Request login A được test server trả `Set-Cookie: SID=A`.
5. Request login B được test server trả `Set-Cookie: SID=B`.
6. A gọi `/whoami` nhận SID=A, B nhận SID=B.
7. Logout A clear A, B vẫn giữ SID=B.
8. Test chạy concurrent với **context riêng cho từng exchange**, không dùng chung mutable context object giữa threads.

### 24.3. Test chỉ gọi store API là chưa đủ

Test `store.getCookies()` chứng minh data đã nằm trong store; nó chưa chứng minh transport gắn request `Cookie` đúng lúc hoặc xử lý Set-Cookie trên 302. Dùng HTTP server nội bộ và connector thật để kiểm request headers đã được gửi, nhất là nếu project dùng Spring request factory hoặc proxy.

## 25. Ma trận integration tests chống rò cookie

| Nhóm | Case | Kết quả cần đạt |
| --- | --- | --- |
| JDK HttpClient | Không gắn CookieHandler | Không auto-replay cookie |
| JDK HttpClient | CookieManager + response Set-Cookie | Request sau cùng session nhận cookie |
| JDK | `CookiePolicy.ACCEPT_NONE` | Không lưu cookies response |
| JDK | `CookieStore.removeAll()` | Request mới không còn session cũ |
| Apache HC5 | `setDefaultCookieStore` | Stateful calls khi được phép |
| Apache HC5 | `disableCookieManagement` | Không auto cookie |
| Apache HC5 | Context A/B | SID không bị trao đổi |
| OkHttp | `NO_COOKIES` | Không tự giữ Set-Cookie |
| OkHttp | `SessionMemoryCookieJar` | Cookie matching đúng URL |
| Spring RestClient | JDK request factory có manager | Hành vi cookie của underlying JDK |
| Spring RestClient | Apache request factory | Hành vi store theo HC5 |
| Spring WebClient | `defaultCookie` | Cookie cấu hình, không tự cập nhật từ response |
| Spring WebClient | JDK connector có handler | Hành vi cookie theo JDK |
| Domain | Host-only cookie | Không gửi sibling host |
| Domain | Domain cookie hợp lệ | Chỉ gửi targets trong policy |
| Path | `/reports` so với `/reports-old` | Không match theo substring sai |
| Secure | HTTPS → HTTP | Secure cookie không được gửi |
| Expiry | Max-Age=0 hoặc cookie expired | Không dùng cookie hết hạn |
| Duplicate name | Hai cookies khác path | Không mất cookie do map keyed name |
| Redirect | 302 sang host khác | Không rò cookie/Authorization |
| Redirect | 302 kèm Set-Cookie | Cookie handling đúng contract |
| Concurrency | Login 2 accounts trên shared transport | Tách store/principal |
| Re-auth | 20 calls cùng 401 | Single-flight, không login storm |
| Logout | Clear A, không ảnh hưởng B | Per-principal isolation |
| Storage | Hàng nghìn cookies lớn | Store quota/eviction |
| Logging | HTTP debug headers | Cookie/Set-Cookie redact |
| Caching | Response cá nhân hóa A/B | Không dùng response A cho B |
| Restart | Process restart | In-memory state mất/re-login |
| Retry | POST timeout | Không replay mù side effect |

### 25.1. Hai HTTP servers test redirect

Tạo server A trả 302 Location sang server B. Cho A thiết lập một session cookie; xác minh khi auto-redirect bị tắt, B không nhận request. Nếu có follow thủ công, phải kiểm origin/hop/cookie scope và không gửi Cookie/Authorization sai. Chỉ dùng local test servers hoặc môi trường test được kiểm soát.

### 25.2. Test concurrency không chỉ chạy tuần tự

Một singleton `currentSessionId` có thể chạy đúng trong test tuần tự nhưng sai khi A và B đồng thời login. Stress test có fake credentials tách biệt, đồng bộ barrier để tạo race, và xác minh SID A/B không trộn nhau. Các request chạy cùng connection pool được phép; HTTP session state vẫn cần cô lập.

## 26. Logging, metrics và tracing không làm lộ session cookies

Một event có cấu trúc an toàn:

~~~json
{
  "event": "outbound_session_request",
  "dependency": "portal-partner",
  "operation": "listReports",
  "cookieHandling": "APACHE_COOKIE_STORE",
  "sessionState": "ACTIVE",
  "httpStatus": 200,
  "attempt": 1,
  "durationMillis": 83,
  "refreshTriggered": false
}
~~~

Không chứa cookie value, raw Cookie/Set-Cookie, full request/response headers hoặc URI query có token.

### 26.1. Danh sách header cần redact

~~~text
Cookie
Set-Cookie
Authorization
Proxy-Authorization
X-API-Key
X-Session-Token
~~~

Kiểm tra Feign FULL/HEADERS, Apache wire logs, OkHttp logging interceptors, Spring client filters, reverse proxy, APM/tracing và test reports. Không chỉ dựa vào mặc định masking khi production bật debug.

### 26.2. Metrics có ích

- `outbound_session_logins_total` theo dependency/outcome.
- `outbound_session_expirations_total` theo dependency.
- `outbound_session_refresh_attempts_total` theo result/reason.
- `outbound_session_active` theo dependency.
- `outbound_cookie_store_entries` theo client class/trust boundary.
- `outbound_cookie_rejections_total` theo policy reason.
- `outbound_auth_errors_total` theo status/dependency.
- `outbound_redirect_blocks_total` theo reason.

Không dùng raw cookie value, user ID, tenant ID có cardinality cao hoặc raw session ID làm metric labels. Nếu cần correlation, tạo opaque internal trace ID với access/retention phù hợp, không lấy substring/hash của secret làm public identifier.

## 27. Bài tập tổng hợp: ba upstream, ba chính sách cookie

Một ứng dụng tích hợp:

- **Catalog:** stateless JSON API qua Bearer token, không cần cookie.
- **Portal:** mỗi tenant phải login và nhận `SESSION_ID` qua Set-Cookie.
- **Billing:** mTLS + API key; server có thể trả cookies phục vụ browser UI nhưng integration không cần.

Thiết kế:

1. Catalog dùng JDK HttpClient không gắn CookieManager hoặc Apache `disableCookieManagement()`.
2. Portal dùng một cookie store mỗi authorized tenant/principal.
3. Billing không nhận/lưu cookie và không dùng Cookie header của Portal.
4. Portal login qua origin cố định và lưu cookie qua handler của thư viện, không copy raw Set-Cookie.
5. Cả A và B có thể dùng chung connection pool nhưng session cookie phải tách biệt.
6. Test Domain/Path/Secure, response 302, Max-Age=0 và session expiry.
7. Khi A logout, clear A và revoke server-side theo contract; B không ảnh hưởng.
8. Khi nhiều calls nhận 401, re-auth một lần theo principal, có retry budget.
9. HTTP 403 do thiếu quyền không biến thành vòng lặp login vô hạn.
10. POST timeout sau body phải có idempotency/reconciliation trước retry.
11. Response cache của Portal không để dữ liệu tenant A xuất hiện ở tenant B.
12. Không dùng production credentials trong unit/integration tests.
13. Cookie/Set-Cookie phải được redact ở application, client, proxy, CI và APM.
14. Nếu cần persistent store, thiết kế encryption, TTL, audit và revoke đa replica.
15. Viết runbook “session expired”, “cookie mismatch”, “cookie leak” và “re-auth storm”.

**Tiêu chí đạt:** Cookie đúng được gắn đúng request/identity; stateless clients không học cookies ngoài ý định; logout/expiry hoạt động; redirect và cache không làm rò dữ liệu; trạng thái session có thể quan sát mà không lộ credential.

## 28. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Nghĩ JDK HttpClient luôn tự có cookie jar | Session không được duy trì | Gắn `cookieHandler(manager)` khi cần |
| Dùng `CookieHandler.setDefault` toàn JVM | State ảnh hưởng các clients khác | Handler per HTTP client |
| Dùng `ACCEPT_ALL` khi cookie bị reject | Mở rộng phạm vi không cần | Review origin, domain, policy |
| Dùng `ACCEPT_NONE` nhưng tự thêm Cookie | Policy bị bypass trong app code | Không raw Cookie ở stateless clients |
| Dùng chung CookieManager cho nhiều tenants | Cross-user leakage | Per-principal store |
| Dùng một Apache default store cho mọi user | Cookie bị trộn | HttpClientContext/store theo session |
| Reuse mutable HttpClientContext concurrent | Execution state race | Context riêng cho exchange |
| Nhầm Apache CookieStore và java.net.CookieStore | Import/semantics sai | Đúng thư viện |
| Nghĩ OkHttp tự persist cookies | Không giữ session như mong đợi | CookieJar có chủ sở hữu |
| Lưu cookie bằng Map chỉ theo name | Mất domain/path/expiry | Cookie identity đầy đủ |
| Nghĩ WebClient.defaultCookie là session jar | Không học Set-Cookie | Connector hoặc session layer phù hợp |
| Coi Spring baseUrl là allowlist bảo mật | Absolute URI/redirect sai origin | Fixed API + origin policy |
| Copy raw Set-Cookie sang Cookie | Header sai/credential leak | Parser/store |
| Auto-redirect tùy ý | SSRF hoặc cookie rò qua host lạ | Disable/validate từng hop |
| Coi HttpOnly hoặc SameSite là Java auth | Bỏ authorization/CSRF policy | Server-side security |
| Clear local cookie nhưng không revoke | Session đã lộ vẫn hợp lệ | Server logout/revoke |
| Bật HTTP cache chung không cô lập | Response A dùng cho B | No-store/private, cache rules |
| Log Cookie/Set-Cookie | Session secret bị lộ | Redact và structured logging |
| Không có cookie quotas | Memory/DoS | Count/size/TTL/eviction |
| Retry POST sau timeout không kiểm tra | Side effect trùng | Idempotency và reconciliation |

## 29. Checklist trước production

1. Upstream có cần session cookie không hay stateless Bearer/mTLS/API key đã đủ?
2. Đã xác định thực sự đang dùng JDK, Apache, OkHttp hay connector Spring nào chưa?
3. Với JDK, CookieManager đã gắn đúng HttpClient và accept policy chưa?
4. Với Apache HC5, store/context có scope đúng principal không?
5. Với OkHttp, CookieJar có expiry, matching, clear, quota và concurrency chưa?
6. Với WebClient, không nhầm defaultCookie với auto-managed jar chứ?
7. Có tách cookie state giữa users, tenants, upstreams và environments không?
8. Scheme/host/port/path, redirects và SSRF policy có được giới hạn không?
9. Cookie Secure/HttpOnly/expiry có được xử lý theo library semantics không?
10. Đã hiểu native client không tự áp toàn bộ browser SameSite/CSRF rules chưa?
11. Có xử lý nhiều Set-Cookie headers, duplicate cookie names/path và Max-Age=0 chưa?
12. Store có TTL/eviction/capacity limits không?
13. Khi logout, clear đúng session và revoke server-side nếu được hỗ trợ không?
14. Login refresh có concurrency control, tránh auth storms không?
15. Retry HTTP 401/403 và timeout có budget/idempotency không?
16. Connection pool dùng chung không đồng nghĩa session jar dùng chung chứ?
17. HTTP cache có chống cross-user response leakage và đúng Cache-Control/Vary không?
18. Debug, proxy, tests và tracing có redact Cookie/Set-Cookie không?
19. Có integration tests Domain/Path/Secure/expiry/redirect/two-user concurrency không?
20. Có runbook cookie compromise, session expiry và persistence outage không?

## 30. Tài liệu chính thức và tiêu chuẩn

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): Set-Cookie, Cookie, Domain, Path, Expires, Max-Age, Secure, HttpOnly và matching.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): headers, redirects và authentication semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): Cache-Control, Vary, shared/private cache.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session fixation, renewal, expiry, cookie attributes và logout.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): SameSite và CSRF defenses.
- [Java 21 — CookieManager](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/CookieManager.html): CookiePolicy và CookieStore.
- [Java 21 — CookieStore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/CookieStore.html): interface lưu cookies.
- [Java 21 — HttpCookie](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/HttpCookie.html): cookie attributes và expiry.
- [Java 21 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): `cookieHandler` và redirects.
- [Apache HC5 — Getting Started](https://hc.apache.org/httpcomponents-client-5.7.x/getting-started.html): execution context và cookie store.
- [Apache HC5 — BasicCookieStore](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/cookie/BasicCookieStore.html): store và threading.
- [Apache HC5 — HttpClientBuilder](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/HttpClientBuilder.html): setDefaultCookieStore/disableCookieManagement.
- [OkHttp — CookieJar Javadoc](https://javadoc.io/static/com.squareup.okhttp3/okhttp/3.12.13/okhttp3/CookieJar.html): saveFromResponse/loadForRequest/NO_COOKIES.
- [Spring Framework — REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient/request factory.
- [Spring WebFlux — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html): defaultCookie và connector.
- [Spring Boot — Calling REST Services](https://docs.spring.io/spring-boot/reference/io/rest-client.html): transport defaults và version-specific settings.

Cần kiểm tài liệu **đúng dependency version**. Cookie parsers, attributes mới như SameSite/Partitioned và default behavior giữa JDK/Apache/OkHttp/connector/browser có thể khác nhau; tránh dựa vào một ví dụ mà chưa test transport thực của dự án.

## 31. Ghi nhớ

1. **Set-Cookie là response header, Cookie là request header.** Không copy Set-Cookie nguyên xi vào Cookie.
2. **CookieManager = CookiePolicy + CookieStore**, còn OkHttp `CookieJar` kết hợp selection/storage/policy.
3. **JDK HttpClient cần gắn CookieHandler** nếu muốn tự duy trì session.
4. **Apache HC5 dùng default store hoặc context store** để chọn đúng session và có thể reuse transport.
5. **OkHttp mặc định không lưu cookie qua CookieJar riêng**, khi cần phải cấu hình rõ.
6. **Spring RestClient/WebClient phụ thuộc request factory/connector**, `defaultCookie` không phải jar tự cập nhật.
7. **Cookie scope và expiry cần tôn trọng**, nhưng không thay TLS, authorization, redirect hoặc SSRF protection.
8. **Share connection pool không có nghĩa share cookie jar:** tách state theo principal/tenant/upstream.
9. **HttpOnly/SameSite không tự tạo browser security policy trên native Java clients.**
10. **Cookie store khác HTTP response cache**; response cá nhân hóa không được trả chéo tenants.
11. **Logout cần xóa state và có thể phải revoke server-side**; retry POST cần idempotency.
12. **Kiểm thử cả store API và HTTP requests thực** với Domain/Path/Secure, redirects, concurrency và redaction.

Quản lý cookie đúng không chỉ là giữ `SESSION_ID` để gửi lại. Một HTTP client tin cậy phải **chọn đúng cookie cho đúng request, giữ session trong đúng ranh giới danh tính, phân biệt cookie với HTTP response cache và quản lý đầy đủ vòng đời login–logout**. Khi CookieManager, CookieStore hoặc CookieJar được chọn và cấu hình theo đúng thư viện, ứng dụng có thể tái sử dụng kết nối mà không đánh đổi tính bảo mật của phiên người dùng.







