# Gửi token qua query: anti-pattern làm lộ opaque Bearer token

## Mục tiêu học tập

Bài **“Gửi token qua query”** thuộc chương **“Anti-pattern token”** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** giải thích vì sao đưa access token vào query string của URL là một anti-pattern bảo mật, đặc biệt khi dùng **opaque access token** trong OAuth 2.0. Opaque token không tự bộc lộ claims khi nhìn chuỗi, nhưng vẫn là **Bearer credential**: bất kỳ ai lấy được token còn hiệu lực và dùng được cho đúng audience đều có thể thử replay token đó.

Sau bài này, người học có thể:

- Nhận diện access token trong query parameters như `?access_token=...`, `?token=...`, URL path, redirect, WebSocket/SSE URL và link chia sẻ.
- Giải thích các đường rò rỉ qua browser history, Referer, proxy/CDN/WAF/access logs, analytics, APM/tracing, crash reports, cache, screenshots và support tickets.
- Phân biệt OAuth 2.0 Bearer token transport theo RFC 6750 với những trường hợp legacy URI query parameter; hiểu vì sao query method không được khuyến nghị.
- Thiết kế client gửi token qua `Authorization: Bearer ...` header trên TLS.
- Xử lý browser EventSource/WebSocket khi API không cho custom Authorization header, tránh đưa access token dài hạn vào URL.
- Phân biệt access token với authorization code, OIDC ID token, refresh token, one-time ticket và pre-signed URL.
- Giảm thiểu tác động nếu URL đã chứa token: containment, redaction, revocation, cache purge, session recovery và audit.
- Xây dựng kiểm thử phát hiện token leakage ở Client, gateway, AS, RS, proxy, observability và telemetry pipeline.
- Thiết lập policy log redaction, referrer/cache controls, monitoring, runbook và checklist để ngăn anti-pattern tái xuất hiện.

> **Nguyên tắc:** URL là dữ liệu định tuyến và định danh tài nguyên thường được lưu, chia sẻ, ghi log hoặc chuyển tiếp. Access token là credential. Không đặt Bearer access token trong query string. Dùng Authorization header qua HTTPS/TLS; nếu một transport đặc biệt không thể gửi header, thiết kế một cơ chế session hoặc ticket ngắn hạn, giới hạn và dùng một lần theo threat model.

## 1. Gửi token qua query là gì?

### 1.1. Query string là phần nào của URL?

Một URL HTTP thường có cấu trúc:

~~~text
https://api.example.test/v1/orders?status=open&page=2
                                  ^^^^^^^^^^^^^^^^^^^^^
                                  query component
~~~

Query component bắt đầu sau dấu `?` và gồm các tham số `name=value`, phân tách bởi `&`. Ví dụ anti-pattern:

~~~http
GET /v1/orders?access_token=OPAQUE_TOKEN_VALUE HTTP/1.1
Host: api.example.test
~~~

Các biến thể cũng nguy hiểm:

~~~text
/v1/orders?token=OPAQUE_TOKEN_VALUE
/v1/orders?auth=OPAQUE_TOKEN_VALUE
/v1/orders?bearer=OPAQUE_TOKEN_VALUE
/v1/orders?credential=OPAQUE_TOKEN_VALUE
/v1/orders?accessToken=OPAQUE_TOKEN_VALUE
~~~

Đổi tên tham số không làm token an toàn hơn. Gateway, APM hoặc attacker có thể thấy toàn bộ URL dù parameter không mang tên `access_token`.

### 1.2. Opaque token không đồng nghĩa token vô hại

Opaque token thường là chuỗi ngẫu nhiên hoặc handle tham chiếu trạng thái ở Authorization Server. Người quan sát có thể không giải mã được `sub`, `scope` hay `aud` từ chuỗi. Tuy vậy:

- Token được gửi như Bearer credential.
- Kẻ có token có thể thử gửi lại tới Resource Server.
- AS có thể trả `active:true` nếu token chưa hết hạn/thu hồi và caller/context phù hợp.
- Token có thể cấp quyền đọc dữ liệu, ghi dữ liệu hoặc gọi API nhạy cảm.
- Token bị lộ vẫn là credential, kể cả chuỗi không giống JWT.

**Không thể dùng “opaque nên không đọc được claims” làm lý do để ghi token vào URL.** Confidentiality của metadata và khả năng replay là hai vấn đề khác nhau.

### 1.3. Anti-pattern điển hình

~~~javascript
// ANTI-PATTERN: Bearer access token nằm trong URL.
const url = new URL("https://api.example.test/v1/orders");
url.searchParams.set("access_token", accessToken);

const response = await fetch(url);
~~~

Một cách khác:

~~~java
// ANTI-PATTERN: credential được nối vào query string.
URI uri = UriComponentsBuilder
        .fromUriString("https://api.example.test/v1/orders")
        .queryParam("access_token", accessToken)
        .build()
        .toUri();

restClient.get().uri(uri).retrieve().body(String.class);
~~~

Cả hai ví dụ có thể hoạt động về mặt HTTP nhưng tạo thêm bề mặt rò rỉ. **HTTP 200 không chứng minh cách truyền credential an toàn.**

### 1.4. URL có thể đi xa hơn request bạn nghĩ

Một URL có thể được sao chép vào:

- Browser address bar và history.
- Bookmark, tab restore và session recovery.
- Reverse proxy, load balancer, ingress, CDN, WAF logs.
- Application access logs và exception messages.
- APM spans, distributed traces và request sampling.
- Analytics, product telemetry, click tracking.
- Referrer header khi trình duyệt tải tài nguyên hoặc chuyển trang.
- Screenshot, screen recording, browser sync và clipboard.
- Chat, ticket, email, paste service và support bundle.
- Cache key, cache metadata, observability query hoặc alert webhook.

HTTPS bảo vệ dữ liệu trên đường truyền giữa các điểm TLS, nhưng **không ngăn các endpoint, proxy hoặc phần mềm được ủy quyền ghi URL**.

## 2. Vì sao query string làm lộ Bearer token?

### 2.1. Browser history và URL persistence

Khi URL chứa token được mở trong browser:

- URL có thể được lưu trong history.
- Browser có thể restore tab/session sau crash hoặc restart.
- User có thể bookmark/chia sẻ URL.
- Browser sync có thể đồng bộ history sang thiết bị khác.
- Extension có quyền đọc URL có thể nhìn thấy query.
- URL có thể xuất hiện trên screenshot hoặc screen share.

Private/incognito browsing không phải cơ chế thay thế cho thiết kế credential an toàn; nó không ngăn server/proxy logs hoặc mọi extension/endpoint capture.

### 2.2. Referer leakage

Khi trang tại một URL có token tải tài nguyên hoặc điều hướng tới origin khác, browser có thể gửi header `Referer` theo Referrer Policy. Tùy policy/browser/context, URL nguồn có thể được chuyển tiếp một phần hoặc toàn bộ. Query string chứa token vì vậy có thể lộ tới:

- Analytics scripts và third-party pixels.
- Image/font/CDN hosts.
- External links được người dùng bấm.
- Error/reporting endpoints.
- Embedded widgets và tracking SDKs.

Referrer Policy có thể giảm một số đường truyền URL nhưng **không sửa nguồn gốc lỗi**: token vẫn ở URL, browser history và server-side logs.

### 2.3. Reverse proxy, gateway và access logs

Nhiều access log ghi request target hoặc full request line. Ví dụ cấu hình logging có thể capture:

~~~text
GET /v1/orders?access_token=OPAQUE_TOKEN_VALUE HTTP/1.1
~~~

Một request có thể đi qua CDN → WAF → load balancer → ingress → service mesh → application. Chỉ cần một hop ghi query string là token đã có thêm bản sao. Các hệ thống log thường có:

- Retention dài hơn access token lifetime.
- Nhiều nhóm vận hành có quyền đọc.
- Export sang SIEM/analytics/third-party storage.
- Backup/replication độc lập.
- Search indexing và incident attachments.

Redaction chỉ ở application cuối không xóa token đã ghi tại edge proxy trước đó.

### 2.4. APM, tracing và exception reporting

Instrumentation có thể capture:

- Full URL và query parameters.
- HTTP client request URI.
- Exception message bao gồm URL.
- Span attributes như `url.full`, `http.target` hoặc custom tags.
- SQL/cache key nếu ứng dụng đưa URL/token vào key.
- Breadcrumbs của browser monitoring SDK.

Không mặc định APM tự redact access token. Kiểm source SDK, instrumentation agent, collector processor và backend retention. Redaction tốt nhất bắt đầu **trước khi sensitive URL được tạo hoặc capture**, không chỉ che UI ở dashboard.

### 2.5. Cache và cache key

CDN/proxy/browser caches có thể dùng URL làm cache key. Nếu access token nằm trong query:

- Token trở thành một phần của cache key/metadata.
- Cache diagnostics hoặc purge reports có thể lưu URL.
- Misconfigured cache rules có thể cache response chứa dữ liệu cá nhân.
- Shared cache có thể trả nhầm response nếu cache key bỏ query hoặc bỏ auth context.
- Debugging tools có thể hiển thị URL nguyên vẹn.

Header `Cache-Control: no-store` cho response nhạy cảm là defense-in-depth, nhưng **không bảo đảm URL query không bị ghi log hoặc browser history**.

### 2.6. Redirect và URL propagation

Nếu endpoint nhận token query rồi trả redirect, hệ thống có thể:

- Chuyển tiếp query sang location mới.
- Tạo Location header có chứa credential.
- Ghi cả source URL và destination URL.
- Đưa token vào link tracking hoặc redirect allowlist.
- Bị open redirect abuse để gửi URL/token tới origin ngoài dự kiến.

Không redirect một URL chứa Bearer token; không đưa token vào URL rút gọn hoặc redirect service.

### 2.7. Log aggregation và quyền truy cập

Log có thể được sao chép sang nhiều hệ thống và nhiều vùng. Một token từng tồn tại trong URL có thể xuất hiện trong:

- Raw access logs.
- Parsed fields.
- Search indexes.
- Long-term archive.
- SIEM event payloads.
- Alert snapshots.
- Support exports.
- Backup và disaster recovery copies.

Vì vậy, **xóa token khỏi browser URL không xóa bản sao đã ghi**. Nếu đã lộ, phải coi là credential exposure và xử lý vòng đời token.

## 3. RFC 6750 và các cách truyền Bearer token

### 3.1. Authorization header là phương thức nên dùng

Ví dụ:

~~~http
GET /v1/orders?status=open HTTP/1.1
Host: api.example.test
Authorization: Bearer OPAQUE_TOKEN_VALUE
Accept: application/json
~~~

Client gửi access token trong `Authorization` header qua HTTPS. Query string chỉ chứa tham số chức năng như filter, paging hoặc resource identifiers không nhạy cảm.

RFC 6750 Section 2.1 mô tả Bearer token trong Authorization request header. Đây là phương thức phù hợp cho API clients thông thường.

### 3.2. RFC 6750 Section 2.3: URI query parameter là legacy option

RFC 6750 có mô tả URI Query Parameter method, nhưng **không khuyến nghị sử dụng** vì URL có khả năng bị log. Tài liệu yêu cầu cân nhắc những điểm yếu bảo mật của cách truyền này và ưu tiên Authorization header khi có thể.

Ví dụ legacy:

~~~http
GET /resource?access_token=OPAQUE_TOKEN_VALUE HTTP/1.1
Host: api.example.test
~~~

Không nên hiểu rằng RFC mô tả một cách truyền đồng nghĩa với việc cách đó an toàn hoặc được khuyến nghị cho API mới. Với thiết kế mới, dùng Authorization header.

### 3.3. Request body không phải lựa chọn mặc định để thay header

RFC 6750 cũng mô tả form-encoded body method trong các điều kiện giới hạn, gồm HTTP POST và content type `application/x-www-form-urlencoded`. Đây không phải lý do để tùy tiện đặt token trong JSON body hoặc query string.

Thứ tự lựa chọn thực tế:

1. Authorization Bearer header cho HTTP API thông thường.
2. Một session/cookie BFF được thiết kế an toàn cho browser khi phù hợp.
3. Một credential exchange/ticket riêng, ngắn hạn và giới hạn cho transport đặc biệt không gửi được header.
4. Body method chỉ khi thật sự cần và đáp ứng điều kiện/protocol contract; vẫn cần TLS, no-store và redaction.

Không gửi cùng một token qua nhiều phương thức trong cùng request. Tránh để proxy/SDK tự chuyển token từ header sang query.

### 3.4. HTTPS là bắt buộc nhưng chưa đủ

TLS bảo vệ token trên đường truyền, nhưng URL vẫn có thể được lưu tại browser, server, proxy, cache, telemetry và log. Dùng HTTPS **không biến query token thành an toàn**.

### 3.5. Query parameter không chỉ là access_token

Các alias sau đều cần được phát hiện và xử lý như credential khi chứa token:

~~~text
?access_token=
?token=
?bearer=
?auth=
?authorization=
?session=
?jwt=
?credential=
~~~

Không tự động redaction mọi tham số `token` bằng một regex quá rộng nếu gây hỏng log/search; thay vào đó xây allowlist/denylist có review, nhưng **không được bỏ sót aliases đang dùng**. Ưu tiên xóa nguồn tạo token query.

## 4. Phân biệt access token với các giá trị khác trong URL

### 4.1. OAuth authorization code trong redirect

Authorization Code flow thường redirect browser về redirect URI với `code` và `state` trong query:

~~~text
https://client.example.test/callback?code=AUTHORIZATION_CODE&state=RANDOM_STATE
~~~

Authorization code không phải access token. Tuy vậy, code cũng là credential ngắn hạn, một lần và cần được bảo vệ:

- Dùng Authorization Code + PKCE.
- Kiểm tra `state`/OIDC `nonce` theo protocol.
- Exact redirect URI matching.
- Không log code/state.
- Redeem code ở backend/Client đúng contract.
- Không đặt access token hoặc refresh token trong redirect URL.

### 4.2. OIDC ID token

ID token xác nhận thông tin authentication cho OIDC Client; access token cấp quyền gọi Resource Server. Không thay access token query bằng ID token query. ID token cũng chứa dữ liệu nhạy cảm và không nên đưa vào URL.

### 4.3. Refresh token

Refresh token có thể có lifetime dài hơn access token và dùng để lấy token mới. Đưa refresh token vào URL còn nguy hiểm hơn: exposure window lớn và có thể tạo access token mới cho attacker. Không truyền refresh token trong query, không đưa vào browser links hoặc analytics.

### 4.4. Opaque token vs JWT

JWT dễ nhận ra cấu trúc header/payload; opaque token có thể không có cấu trúc đọc được. Nhưng cả hai có thể là Bearer access token. **Anti-pattern nằm ở transport và nơi credential bị lưu**, không nằm ở khả năng decode.

### 4.5. One-time ticket

Một one-time ticket không tự động an toàn nếu đặt trong query. Nó vẫn có thể bị log/Referer/history leak. Nếu transport bắt buộc phải dùng URL, ticket cần:

- Không phải access token/refresh token gốc.
- Single-use, atomic consume.
- TTL rất ngắn.
- Audience/resource/path bound.
- Scope tối thiểu.
- Không đổi được thành token dài hạn nếu thiếu proof bổ sung.
- Redaction tại mọi proxy/log/trace.
- No-referrer/no-store và không redirect ra ngoài.
- Replay/race tests.

Ưu tiên cookie/session hoặc secure handshake nếu có thể; one-time ticket là biện pháp ngoại lệ có threat review, không phải pattern chung cho API.

### 4.6. Pre-signed URL

Một pre-signed URL có thể là capability credential: ai sở hữu URL có thể truy cập resource trong thời hạn/quyền được ký. Nó không phải OAuth access token, nhưng cũng có rủi ro leakage qua history/log/referrer. Giới hạn method/object/expiry, redaction, no-store và tránh chia sẻ công khai. Không dùng pre-signed URL để thay OAuth authorization cho các API tổng quát.

## 5. Cách gửi access token đúng

### 5.1. Browser fetch: Authorization header

~~~javascript
const response = await fetch("https://api.example.test/v1/orders?status=open", {
  method: "GET",
  headers: {
    "Authorization": "Bearer " + accessToken,
    "Accept": "application/json"
  },
  cache: "no-store",
  credentials: "omit"
});

if (response.status === 401) {
  // Xử lý invalid_token hoặc authentication challenge theo contract.
}
~~~

Ví dụ dùng header và URL không chứa token. `cache: "no-store"` là lựa chọn cho fetch cache behavior của browser; nó không thay server-side cache policy hoặc TLS.

### 5.2. Java/Spring RestClient

~~~java
String result = restClient.get()
        .uri("https://api.example.test/v1/orders?status=open")
        .headers(headers -> headers.setBearerAuth(accessToken))
        .retrieve()
        .body(String.class);
~~~

Đảm bảo HTTP client không log Authorization header, request body hoặc token qua wiretap/debug logging. Không đưa token vào URI builder, exception context hay metric tag.

### 5.3. Java WebClient

~~~java
Mono<OrderPage> result = webClient.get()
        .uri("https://api.example.test/v1/orders?status=open")
        .headers(headers -> headers.setBearerAuth(accessToken))
        .retrieve()
        .bodyToMono(OrderPage.class);
~~~

Nếu dùng OAuth2 Client Manager/authorized client support, ưu tiên mechanism tích hợp của Spring Security thay tự ghép header và tự quản lý refresh token. Cấu hình logging/redaction vẫn cần kiểm tra ở connector và HTTP client.

### 5.4. cURL

~~~bash
curl --fail-with-body \
  --header "Authorization: Bearer ${ACCESS_TOKEN}" \
  --header "Accept: application/json" \
  "https://api.example.test/v1/orders?status=open"
~~~

Đừng dùng `-v`/trace trong production khi chúng có thể in Authorization header. Tránh paste command có token thật vào shell history, CI logs hoặc ticket. Dùng environment/secret manager phù hợp và hạn chế credential exposure của process environment theo OS threat model.

### 5.5. Server-to-server

Service A gọi Service B qua TLS:

~~~http
POST /v1/orders HTTP/1.1
Host: orders.internal.example.test
Authorization: Bearer OPAQUE_ACCESS_TOKEN
Content-Type: application/json
Accept: application/json

{"sku":"SKU-100","quantity":2}
~~~

Token nằm trong header; body chỉ chứa dữ liệu business. Resource Server vẫn phải introspect/validate đúng issuer, audience, scope, exp, tenant và policy.

### 5.6. Không đặt token trong URI khi redirect

Sai:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.test/callback?access_token=OPAQUE_TOKEN_VALUE
~~~

Đúng hơn: Client lấy token qua token endpoint response theo OAuth flow; BFF lưu credential server-side hoặc Client giữ token trong secure storage phù hợp; API request sau đó gửi Authorization header. Không biến redirect URI thành nơi vận chuyển access token.

## 6. Browser-specific transports: SSE, WebSocket và cookie

### 6.1. Server-Sent Events với EventSource

Native browser `EventSource` không cung cấp API chuẩn để đặt tùy ý Authorization header. Điều này thường khiến developer muốn thêm access token vào URL:

~~~javascript
// ANTI-PATTERN
const events = new EventSource(
  "/events?access_token=" + encodeURIComponent(accessToken)
);
~~~

Các lựa chọn tốt hơn:

1. Dùng `fetch()` với Authorization header và đọc streaming response bằng ReadableStream nếu ứng dụng có thể xử lý SSE framing.
2. Dùng Backend-for-Frontend (BFF) với server-side OAuth token; browser gọi endpoint same-origin bằng session cookie.
3. Dùng một ticket ngắn hạn, single-use, audience/path-bound nếu không có phương án khác và security review chấp thuận.

Không gửi long-lived access token trong EventSource URL chỉ vì API native thiếu header support.

### 6.2. Fetch streaming

Ví dụ khái niệm:

~~~javascript
const response = await fetch("/events", {
  headers: {
    "Authorization": "Bearer " + accessToken,
    "Accept": "text/event-stream"
  },
  cache: "no-store"
});

if (!response.ok || !response.body) {
  throw new Error("Event stream unavailable");
}

const reader = response.body.getReader();
// Parse SSE frames incrementally; handle reconnect and cancellation.
~~~

Ứng dụng cần parser SSE đúng chuẩn (line endings, event/data/id/retry, UTF-8, reconnect policy) và xử lý abort/backpressure. Đừng viết parser đơn giản rồi bỏ qua frame boundaries hoặc reconnect semantics.

### 6.3. WebSocket browser API

Native WebSocket constructor không cho đặt tùy ý Authorization header. Tránh workaround:

~~~javascript
// ANTI-PATTERN
const socket = new WebSocket(
  "wss://api.example.test/ws?access_token=" + accessToken
);
~~~

Lựa chọn:

- BFF/session cookie cho same-site browser apps; cookie phải `Secure`, `HttpOnly`, `SameSite` phù hợp và có CSRF/origin protections.
- Xác thực qua first message sau khi upgrade **chỉ khi** server chưa cho phép subscribe/read/write trước khi xác thực; payload và frames không được log.
- Một one-time handshake ticket với TTL ngắn, atomic consume, audience/path binding và replay tests, nếu threat model chấp nhận.
- Với native/non-browser clients có thể dùng Authorization header nếu WebSocket library hỗ trợ.

Không dùng access token dài hạn trong query để vượt giới hạn của browser API.

### 6.4. Cookie không tự động là lời giải hoàn hảo

Cookie có thể phù hợp cho BFF/browser session:

~~~http
Set-Cookie: __Host-session=RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Cookie chứa **session identifier của BFF**; OAuth access/refresh tokens được giữ server-side. BFF gọi downstream API bằng Authorization header.

Nếu browser tự gửi cookie đến server, xem xét:

- CSRF (SameSite không thay threat analysis).
- Origin/Referer checks theo policy.
- Session fixation và rotation.
- Secure/HttpOnly/Path/Domain/host prefix.
- Session expiry/logout/revocation.
- XSS: HttpOnly giảm khả năng đọc cookie nhưng không ngăn script đã chạy thực hiện hành động dưới session.
- Cross-site embedding/third-party cookie restrictions.

Không đặt raw OAuth access token vào cookie rồi mặc định nó an toàn; thiết kế cookie session và token custody riêng.

### 6.5. One-time handshake ticket có điều kiện

Nếu WebSocket/SSE integration bắt buộc dùng URL và không thể dùng cookie/BFF hoặc fetch header, một ticket chuyên biệt có thể giảm hậu quả:

~~~text
Browser -> authenticated backend:
    POST /stream-tickets
    Authorization: Bearer <access token>

Backend:
    validates token and intended stream permission
    creates random one-time ticket:
      TTL <= very short policy window
      audience = stream-gateway
      path = /ws
      scope = stream:connect
      single-use atomic consume
    returns ticket

Browser -> stream gateway:
    wss://stream.example.test/ws?ticket=<ONE_TIME_TICKET>
Gateway:
    consumes ticket once before granting access
~~~

Ticket vẫn có thể xuất hiện trong URL logs/history; vì vậy chỉ dùng khi đã redacted URL tại edge, có TTL rất ngắn, consume atomic, no-referrer/no-store và không redirect. Ticket không được là access token dài hạn hoặc có quyền gọi API khác. Nếu ticket bị lộ sau khi consume, replay phải thất bại.

### 6.6. CORS không làm query token an toàn

CORS quyết định browser JavaScript có được đọc response hay không theo policy. CORS không xóa URL khỏi access logs, không ngăn mọi request được gửi, không bảo vệ browser history và không làm Bearer token trong query thành bí mật. Đừng xem `Access-Control-Allow-Origin` là biện pháp token redaction.

## 7. Defense-in-depth cho browser và HTTP responses

### 7.1. Referrer Policy

Đặt policy hạn chế referrer cho pages có authentication context, ví dụ:

~~~http
Referrer-Policy: no-referrer
~~~

Policy này giảm nguy cơ URL nguồn được gửi trong Referer. Nó **không** ngăn browser history, proxy access logs, URL screenshots hoặc token đã bị capture trước đó. Không dùng nó làm lý do tiếp tục truyền token qua query.

### 7.2. Cache-Control

Với responses chứa dữ liệu nhạy cảm hoặc auth callback, cân nhắc:

~~~http
Cache-Control: no-store
Pragma: no-cache
~~~

Điều này giúp giảm lưu response vào HTTP caches theo semantics tương ứng; nó không xóa URL/query khỏi logs hoặc browser history. Cấu hình CDN/service worker/application cache phải được xem xét riêng.

### 7.3. OAuth callback URL

Authorization code callback có thể cần query params theo protocol. Sau khi backend/Client xử lý code/state:

- Validate state và redeem code một lần với PKCE.
- Không log raw callback URL.
- Redirect tới clean URL không còn code/state.
- Áp dụng no-referrer và no-store cho callback page.
- Không tải third-party scripts trước khi consume/clean callback.
- Không đưa access token/refresh token vào callback URL.

Dùng `history.replaceState()` ở SPA có thể làm sạch address bar sau khi đọc callback, nhưng **không xóa** proxy/server logs hoặc browser/network telemetry đã ghi.

### 7.4. Redirect và open redirect

- Không tạo Location header từ URL chưa kiểm soát chứa token.
- Không cho phép redirect arbitrary host từ tham số user-controlled.
- Không chuyển query string nhạy cảm qua redirect chain.
- Không dùng URL shortener/tracking redirect cho credential.
- Validate allowlisted redirect URIs theo OAuth/OIDC contract.
- Xử lý authorization code callback độc lập với access-token transport.

### 7.5. Service worker và browser extensions

Service worker có thể intercept request/response và cache theo URL. Browser extensions có thể có quyền đọc tab/URL. Cần:

- Không cache credential-bearing URLs.
- Không gửi token qua analytics scripts.
- Review permissions của extension trong môi trường quản trị.
- Không đưa raw token vào service worker cache key.
- Clear sensitive app data/session khi logout theo policy.
- Không coi `private/incognito` là security boundary.

## 8. Proxy, CDN và logging: chặn rò rỉ ở nguồn

### 8.1. Đường đi phổ biến

~~~mermaid
flowchart LR
    B["Browser / Client"] --> CDN["CDN / WAF"]
    CDN --> LB["Load balancer"]
    LB --> ING["Ingress / Gateway"]
    ING --> MESH["Service mesh"]
    MESH --> RS["Resource Server"]
    RS --> APM["APM / tracing"]
    CDN -.-> LOG["Central log / SIEM"]
    LB -.-> LOG
    ING -.-> LOG
    MESH -.-> LOG
    RS -.-> LOG
    APM -.-> LOG
~~~

Nếu query có token, mọi hop có thể trở thành nơi copy credential. Redaction cần được kiểm từng lớp, không chỉ ở application.

### 8.2. Những field cần review

| Layer | Field/feature dễ capture query | Hành động |
|---|---|---|
| Nginx/Ingress | Request line, `$request_uri`, `$request` | Tránh log full request target; dùng path-only field có kiểm chứng. |
| Apache | Request line và query format | Không ghi query chứa credentials. |
| Load balancer | URL/request path attributes | Review access log schema và export. |
| CDN/WAF | Full URI, query strings, security event samples | Redact/omit credential params tại edge. |
| Service mesh | HTTP target/path, span attributes | Disable body/URL capture nhạy cảm hoặc sanitize. |
| Application | Request URI, exception, controller params | Không log raw URI/token. |
| APM | Full URL, breadcrumbs, HTTP spans | Redact tại instrumentation source. |
| Analytics | Page URL/campaign params | Không gửi auth callback/token URLs. |
| SIEM | Parsed query params | Filter, retention/access controls và purge. |

### 8.3. Nginx log format minh họa

Trong Nginx, `$request` và `$request_uri` có thể chứa query string; `$uri` thường là normalized path không gồm query. Một log format giảm nguy cơ:

~~~nginx
log_format safe_api '$remote_addr $request_method $uri $server_protocol '
                    '$status $body_bytes_sent $request_time';

access_log /var/log/nginx/api_access.log safe_api;
~~~

Đây là **ví dụ**, không phải cấu hình universal. Kiểm thử access log thực tế, error logs, upstream logs, WAF/CDN logs và mọi module bổ sung; biến khác có thể vẫn chứa full URL. Không bật debug logging để “xem cho chắc” trên production khi token có thể xuất hiện.

### 8.4. Apache và các proxy khác

Trong Apache, format request-line có thể chứa query string; cấu hình access log cần chọn path-only fields và tránh ghi query. Với Envoy, ingress controllers, cloud load balancers và CDN, field names/log schemas khác nhau. Thực hiện test bằng một synthetic marker credential và tìm marker trong **mọi** sinks được phép; không dùng token production thật để kiểm thử redaction.

### 8.5. Application logging

Sai:

~~~java
log.info("Calling resource URL: {}", request.getRequestURI());
log.debug("Authorization request: {}", request);
log.warn("Request failed: {}", exception.getMessage());
~~~

Các object/exception có thể chứa URI, headers hoặc query. Đúng hơn:

~~~java
log.info("Resource request failed: method={}, route={}, status={}, traceId={}",
        method, routeTemplate, status, safeTraceId);
~~~

Log route template như `/v1/orders/{orderId}` nếu policy cho phép; không log raw URL, Authorization header, token, token fingerprint hoặc arbitrary query values. Exception messages phải được sanitize trước khi log.

### 8.6. Redaction phải chạy trước mọi export

Nếu collector nhận raw span/log rồi mới mask trên dashboard, raw credential vẫn có thể tồn tại trong queue, disk buffer, retry storage và backend ingestion. Ưu tiên:

1. Không tạo URL chứa token.
2. Không capture sensitive headers/body/query tại SDK/source.
3. Sanitize tại gateway/agent trước export.
4. Collector processor defense-in-depth.
5. Backend access/retention controls.
6. Purge/backups/incident procedure khi đã leak.

## 9. Thiết kế Client và backend không tạo token query

### 9.1. Tách resource URL khỏi credential

API URL nên mô tả tài nguyên/query nghiệp vụ:

~~~text
GET /v1/orders?status=open&page=2
~~~

Credential nằm riêng trong header:

~~~http
Authorization: Bearer OPAQUE_ACCESS_TOKEN
~~~

Không ghép token vào URL bằng string concatenation, URL builder, template, redirect helper hoặc SDK wrapper. Tạo API client abstraction có method nhận token ở header để developer không phải tự dựng request.

### 9.2. Một API client wrapper an toàn hơn

~~~java
public final class OrdersApiClient {
    private final RestClient restClient;

    public OrdersApiClient(RestClient restClient) {
        this.restClient = restClient;
    }

    public String listOrders(String accessToken, String status) {
        return restClient.get()
                .uri(builder -> builder
                        .path("/v1/orders")
                        .queryParam("status", status)
                        .build())
                .headers(headers -> headers.setBearerAuth(accessToken))
                .retrieve()
                .body(String.class);
    }
}
~~~

Wrapper vẫn cần:

- Chỉ nhận token từ trusted token provider/authorized client.
- Không log token hoặc request object.
- URI query chỉ gồm allowlisted business parameters.
- HTTP client dùng TLS và hostname verification.
- Timeouts, retries và redirect policy rõ.
- Không tự forward Authorization header sang untrusted redirect host.
- Không dùng raw URL làm metric label.

### 9.3. Disable automatic redirects hoặc kiểm soát credential forwarding

Một số HTTP clients có behavior redirect khác nhau đối với Authorization header. Cần kiểm:

- 301/302/303/307/308 semantics.
- Có forward Authorization header sang host khác không?
- Có giữ body/method không?
- Có log original và redirected URI không?
- Có cho redirect tới arbitrary domain không?

Chỉ follow allowlisted same-origin redirects theo contract; không forward credential sang origin khác. Với OAuth callback, validate redirect URI độc lập.

### 9.4. Không truyền token qua message broker/job URL

Anti-pattern:

~~~json
{
  "job": "generate-report",
  "callback_url": "https://worker.example.test/run?access_token=OPAQUE_TOKEN"
}
~~~

Đưa token vào queue payload có thể lưu trong broker disk, dead-letter queues, tracing và replay tooling. Thay vào đó:

- Gửi job ID hoặc opaque reference không phải credential.
- Worker lấy service identity/token riêng qua workload identity/client credentials.
- Nếu phải delegate user authorization, dùng token exchange/delegation theo policy thay copy bearer token vào URL.
- Giới hạn queue payload, retention và DLQ access.
- Không serialize Authorization headers vào job metadata.

### 9.5. Không truyền token trong image/document links

Không nhúng token vào:

- Download link trong email.
- QR code.
- PDF/document URL.
- Chat/Slack/Teams links.
- Analytics event properties.
- Browser bookmark.
- Mobile deep link.
- Password reset/activation URL.

Nếu cần link truy cập một tài nguyên, dùng authenticated session, short-lived single-purpose link/ticket có scope tối thiểu và threat review; đừng tái sử dụng OAuth access token.

### 9.6. URL parameters vẫn có thể chứa dữ liệu nhạy cảm khác

Không phải mọi query parameter đều là Bearer credential, nhưng PII, email, account number, search terms và personal identifiers cũng có thể lộ qua history/log/referrer. Minimize query data, tránh PII khi có lựa chọn an toàn hơn, áp dụng retention/access policy. Không nhầm “không phải token” với “không nhạy cảm”.

## 10. Legacy exception: nếu chưa thể loại bỏ query token ngay

### 10.1. Trường hợp legacy thực sự tồn tại

Một integration cũ có thể:

- Chỉ hỗ trợ link download và không có header customization.
- Dùng EventSource/WebSocket browser API.
- Có thiết bị embedded không hỗ trợ Authorization header.
- Bị giới hạn bởi vendor callback protocol.
- Đã phát hành client SDK không thể nâng cấp tức thời.

Đây là **exception cần giảm thiểu và có thời hạn**, không phải pattern cho API mới. Lập owner, migration deadline, risk acceptance và telemetry để biết còn bao nhiêu consumers.

### 10.2. Điều kiện tối thiểu cho ngoại lệ

Nếu threat review xác định query ticket/credential là không thể tránh trong một boundary hẹp:

- Không dùng refresh token hoặc long-lived access token.
- Dùng ticket riêng, entropy cao, single-use, atomic consume.
- TTL ngắn nhất đáp ứng handshake; không dùng expiry dài để thuận tiện.
- Bind audience, endpoint/path, method hoặc session/client context.
- Scope tối thiểu, không cho gọi API khác.
- Không redirect ticket sang host khác.
- Redact query tại CDN/WAF/LB/ingress/mesh/application/APM/SIEM.
- Referrer Policy `no-referrer` và response `Cache-Control: no-store`.
- Rate-limit ticket issuance/consume và chống brute-force.
- Replay, race, duplicate consume và clock-skew tests.
- Expiry/revoke/incident handling có owner.
- Sunset date, exception review định kỳ.

Ngay cả khi đáp ứng các điều kiện này, URL vẫn là bề mặt leakage; ticket chỉ giảm blast radius.

### 10.3. Không “bọc” access token bằng Base64 hoặc URL encoding

Các cách sau **không** bảo vệ credential:

~~~text
?token=BASE64(access_token)
?token=URLENCODE(access_token)
?token=HEX(access_token)
?token=ROT13(access_token)
~~~

Base64/URL encoding/hex/ROT13 là biến đổi biểu diễn, không phải encryption hoặc proof-of-possession. Attacker lấy URL có thể decode/replay.

### 10.4. Hash/HMAC trong URL cũng cần đánh giá

Nếu URL chứa HMAC/signed token, giá trị đó có thể là bearer capability: ai có URL có thể dùng. HMAC bảo đảm integrity/authenticity của dữ liệu ký, **không** giữ bí mật token và không ngăn replay. Signed URL phải giới hạn object/method/expiry và được bảo vệ khỏi logs/history/referrer như credential.

### 10.5. Không dùng IP binding như biện pháp duy nhất

IP binding có thể gây false rejects sau NAT/mobile network changes và không ngăn token bị dùng từ cùng mạng/proxy. Có thể là một risk signal, không thay TLS, audience/scope, expiry/revocation, rate limiting hoặc sender-constrained token design.

## 11. Redaction policy cho observability

### 11.1. Thiết kế allowlist thay vì capture mọi thứ rồi xóa sau

Một HTTP span/log thường chỉ cần:

- HTTP method.
- Route template, không phải full URL.
- Status code.
- Service/route/resource name đã duyệt.
- Duration/size ở mức không nhạy cảm.
- Correlation ID an toàn.
- Outcome/error class bounded.
- Trusted environment/region.

Tránh ghi:

- Raw URL/full query.
- Authorization/Cookie/Set-Cookie headers.
- Request/response bodies chứa tokens.
- Token fingerprint per request.
- Full exception message từ HTTP client.
- Raw subject, email, user ID hoặc tenant ID nếu không có policy.
- Redirect Location có credentials.

### 11.2. OpenTelemetry attributes

Không gắn access token vào span attributes/baggage. Các field như `url.full` hoặc `url.query` có thể chứa query; cần disable/sanitize theo instrumentation version và semantic convention đang dùng. Không giả định collector UI mask đã xóa raw span trong exporter queue/backend.

### 11.3. Correlation ID an toàn

Dùng random request ID/trace ID được sinh bởi gateway/service. Không tạo correlation ID bằng:

- Prefix access token.
- Token hash/HMAC cố định.
- User email.
- Session cookie.
- Authorization code.

Correlation ID chỉ để nối events, không phải credential hoặc proof of identity.

### 11.4. Test redaction bằng synthetic marker

Tạo test credential rõ ràng như `SYNTHETIC_SECRET_DO_NOT_LOG_123` trong môi trường test, gửi qua mọi path cần kiểm, rồi tìm marker trong:

- Proxy access/error logs.
- Application logs.
- APM spans.
- Collector debug/queue.
- Metrics labels.
- SIEM events.
- Alert webhooks.
- Browser telemetry.
- Test reports.

Test đạt khi marker **không xuất hiện** ở bất kỳ sink không được phép nào. Không dùng token thật để kiểm tra redaction.

### 11.5. Redaction không nên phá debug usefulness

Thay full URL bằng route template và allowlisted query keys:

~~~text
method=GET
route=/v1/orders
query_keys=status,page
status=401
error_class=invalid_token
trace_id=7b8d... (random correlation ID)
~~~

Không ghi query values nhạy cảm. Với query parameter business không nhạy cảm, vẫn cần data classification và cardinality controls.

## 12. Nếu token đã bị đưa vào URL: incident response

### 12.1. Xem là credential exposure

Nếu một access token đã xuất hiện trong URL có thể truy cập bởi logs/history/third-party telemetry, coi nó là credential đã bị lộ cho những nơi có thể đọc dữ liệu. Không cần chứng minh attacker đã replay mới bắt đầu containment.

### 12.2. Các bước containment

1. **Ngừng phát sinh thêm:** sửa Client/API/redirect để token không còn được thêm vào query.
2. **Xác định scope:** Client, issuer, audience, token lifetime, thời gian exposure, URL routes, regions.
3. **Revoke credentials bị ảnh hưởng:** qua AS token revocation/grant/session policy phù hợp.
4. **Bảo vệ caller credentials:** nếu introspection Client secret/cert cũng lộ, rotate theo incident plan.
5. **Giảm access:** khóa log/trace exports và dashboard liên quan; không xóa evidence tùy tiện.
6. **Redact/purge:** áp dụng retention/legal controls cho logs, APM, SIEM, caches, backups và exported copies.
7. **Đo revoke propagation:** xác minh các RS/regions thực sự từ chối token, không chỉ AS commit.
8. **Kiểm replay:** audit theo safe correlation, IP/risk context và resource actions; không log lại token.
9. **Khôi phục Client:** issue credentials mới, clear browser/session state theo policy, tránh refresh storm.
10. **Post-incident:** root cause, data exposure scope, tests, owners và deadline deprecate legacy transport.

### 12.3. Không gửi token vào ticket để hỏi “token này còn active không?”

Dùng AS admin/introspection tool có quyền phù hợp và test identity giả lập; không paste Bearer token vào chat, email, ticket, issue tracker hoặc external website. Nếu cần điều tra token cụ thể, dùng restricted workflow có audit, secret handling và access controls.

### 12.4. Purge có giới hạn

Xóa một log file không đảm bảo token đã biến mất khỏi:

- Replicated object storage.
- Search index.
- SIEM hot/cold storage.
- APM trace archives.
- Queue retry/dead-letter.
- Backups/snapshots.
- Exports và attachments.

Xác định data lineage, retention, backup expiry và legal hold; ghi nhận nơi không thể purge tức thời và biện pháp hạn chế truy cập. Đừng tuyên bố “đã xóa sạch” khi chỉ che trên dashboard.

### 12.5. Token revoke không thay credential rotation

Nếu chỉ access token lộ, revoke đúng token/grant theo policy. Nếu refresh token hoặc Client secret bị lộ, cần xử lý family/Client credentials riêng. Nếu HMAC key/private key bị lộ, áp dụng key compromise procedure. Không dùng một thao tác revoke access token để kết luận toàn bộ credential set an toàn.

## 13. Phòng ngừa ở code review và CI

### 13.1. Static search patterns

Có thể tìm các pattern phổ biến trong code:

~~~text
queryParam("access_token"
searchParams.set("access_token"
?access_token=
?token=
?bearer=
new EventSource(...access_token
new WebSocket(...access_token
UriComponentsBuilder...queryParam(...token
accessToken + "&"
"access_token=" +
~~~

Đây là heuristic, có thể có false positives/negatives. Không chỉ grep literal `access_token` vì developer có thể dùng tên alias hoặc URL builder động.

### 13.2. Lint rules và API design

- API client library chỉ expose token qua Authorization header helper.
- Prohibit methods nhận full URL đã có token.
- Tách typed `AccessToken` khỏi `URI`/`String` builder để khó nối nhầm.
- Review code tạo EventSource/WebSocket/redirect.
- Ban logging raw request/response objects trong auth paths.
- Add secret scanner/log scanner cho CI artifacts.
- Contract tests assert URI không chứa token parameter.
- Security unit tests cho redirect/cookie/referrer/cache behavior.

### 13.3. Unit test bảo đảm URI sạch

~~~java
@Test
void accessTokenIsSentOnlyInAuthorizationHeader() {
    MockWebServer server = new MockWebServer();
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("{\"ok\":true}"));

    String fakeToken = "SYNTHETIC_OPAQUE_TOKEN";
    client.callOrders(server.url("/v1/orders").uri(), fakeToken);

    RecordedRequest request = server.takeRequest();

    assertEquals("/v1/orders", request.getPath());
    assertEquals("Bearer " + fakeToken,
            request.getHeader("Authorization"));
    assertFalse(request.getPath().contains(fakeToken));
}
~~~

Đây là ví dụ với MockWebServer; chỉnh method/test framework theo Client thực. Thêm assertion request logs/traces không chứa fake token.

### 13.4. Integration test tại gateway

Gửi synthetic marker query token qua gateway test stack và assert:

- Gateway rejects hoặc route theo legacy policy đã được phê duyệt.
- Access logs không ghi marker.
- APM spans không ghi marker.
- Redirect Location không chứa marker.
- CDN/WAF/SIEM exports không có marker.
- RS không chấp nhận query token ngoài legacy exception.
- Authorization header path hoạt động bình thường.

### 13.5. CI policy không nên chỉ block tên `access_token`

Một scanner tốt cần kiểm nhiều aliases và sinks nhưng phải tránh false positives với tài liệu test. Cách tiếp cận:

- Rules theo source (token provider/credential type).
- Rules theo sink (URI builder, redirect, logging, analytics).
- Taint analysis nếu có.
- Unit/contract tests với synthetic marker.
- Allowlist exception có owner/expiry.
- Scan build logs/test reports/artifacts.
- Review khi thêm new HTTP client, tracing agent hoặc proxy.

## 14. Enforce policy tại Resource Server

### 14.1. Chỉ nhận Bearer token từ Authorization header

Resource Server nên xác định rõ token transport được hỗ trợ. Với API HTTP thông thường:

- Nhận `Authorization: Bearer <token>`.
- Không bật URI query parameter transport.
- Không bật form body transport nếu không có use case được review.
- Reject request có credential ở nhiều nơi.
- Không log raw header/query.
- Không chấp nhận custom token header tùy tiện nếu chưa có protocol contract.

### 14.2. Spring Security: khóa URI query parameter transport

Ví dụ Servlet Resource Server:

~~~java
@Bean
SecurityFilterChain apiSecurity(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector) throws Exception {

    DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
    resolver.setAllowUriQueryParameter(false);
    resolver.setAllowFormEncodedBodyParameter(false);

    http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .bearerTokenResolver(resolver)
            .opaqueToken(opaque -> opaque
                .introspector(introspector)));

    return http.build();
}
~~~

Đây là ví dụ Spring Security Servlet; kiểm phiên bản API, các SecurityFilterChains khác, public routes, CSRF/CORS và exception handling trong ứng dụng thực. `DefaultBearerTokenResolver` có behavior mặc định theo version; cấu hình explicit giúp reviewer thấy URI query/body transport không được bật.

### 14.3. Reject query token kể cả khi header cũng có

RFC 6750 khuyến cáo không dùng nhiều phương thức transport cho cùng một request. Một policy nghiêm có thể:

~~~text
if request contains access_token query parameter:
    reject as unsupported credential transport
else:
    resolve Bearer from Authorization header only
~~~

Nếu query có business parameter tên `token` không liên quan OAuth, cần phân biệt bằng API contract; không log giá trị. Với legacy exception có expiry, tách route/gateway riêng, không bật global query resolver.

### 14.4. Đừng tự viết resolver quá permissive

Custom resolver không nên:

- Đọc `access_token` từ header, query, body, cookie và arbitrary JSON cùng lúc.
- Chấp nhận token từ path segment.
- Tự trim/normalize token bytes.
- Chọn issuer dựa vào token chưa verify.
- Fallback sang query nếu header malformed.
- Bỏ qua duplicate credentials.
- Log raw request khi parse lỗi.

Mỗi transport được hỗ trợ cần contract, validation, redaction và test riêng.

### 14.5. Không nhầm query parameter với Authorization challenge

Khi Bearer token thiếu/invalid, RS có thể trả 401 và `WWW-Authenticate: Bearer ...` theo RFC 6750. Không đưa token vào challenge/response body để “giúp Client debug”. Error descriptions phải bounded và không chứa credential.

## 15. Gateway, CDN và API policy

### 15.1. Chặn token query tại edge

Edge gateway có thể reject request nếu thấy tham số token transport không được hỗ trợ. Policy minh họa:

~~~text
Protected API routes:
    allow Authorization: Bearer
    reject query parameter access_token
    reject duplicate token transport
    never log query values or Authorization
    never redirect a token-bearing URL
    preserve TLS and upstream hostname validation
~~~

Đừng chỉ block đúng một spelling; kiểm aliases đã tồn tại trong integration. Nhưng tránh block query keys business không liên quan nếu không có evidence.

### 15.2. Reject trước khi request tới nhiều logging hops

Nếu token query đã đi qua CDN/WAF và load balancer, application-level reject quá muộn để ngăn leakage tại edge. Chặn ở **earliest trusted edge** sau khi xác định contract; đồng thời đảm bảo edge logs không ghi raw URI trước khi policy chạy.

### 15.3. Không rewrite query token thành Authorization header ở gateway

Một số đội nghĩ có thể nhận query token ở edge rồi move sang header trước khi forward. Việc này vẫn để token xuất hiện trong URL ở browser, CDN/WAF/access logs trước rewrite. Rewrite không loại bỏ browser history/referrer và upstream logs. Dùng header từ Client ngay từ đầu.

### 15.4. Cache policy cho protected responses

Với API response chứa dữ liệu theo identity:

- Cấu hình cache theo auth context hoặc bypass shared caching theo policy.
- Không cache response chỉ dựa URL nếu body phụ thuộc Authorization header.
- Kiểm `Vary: Authorization` semantics nếu có cache cần phân biệt, nhưng không xem nó là giải pháp mặc định cho credential leakage.
- Ưu tiên `Cache-Control: private, no-store` cho response rất nhạy cảm theo policy.
- Kiểm CDN cache rules không bỏ qua Authorization/query.
- Test cross-user cache poisoning/data disclosure.

Không dựa `no-store` để ngăn token query trong access logs; đó là hai control khác nhau.

### 15.5. Error pages và redirects

Gateway/WAF error page không được echo full request URL, query params hoặc headers. Không đưa raw request target vào HTML, JSON error detail, Location header hoặc troubleshooting link. Tạo safe correlation ID và log route/status/reason bounded.

## 16. Phân biệt HTTP access token query với các trường hợp khác

### 16.1. Business query parameters

Các query như `status=open`, `page=2`, `sort=created_at` thường là input nghiệp vụ. Chúng không tự động là credential, nhưng có thể chứa PII/sensitive search terms. Validate/allowlist, encode đúng, hạn chế logs và cardinality.

### 16.2. OAuth authorization code callback

Query parameter `code` trong Authorization Code redirect là một phần của flow; nó không phải access token. Code cần one-time redemption, PKCE, state, redirect URI binding và log/referrer controls. Sau khi redeem, clean callback URL và redirect tới page không chứa code.

### 16.3. OIDC response mode

OIDC/OAuth response mode có thể đưa authorization response parameters vào query hoặc form_post tùy flow/profile. Không tự suy rằng vì `code` ở query nên access token cũng được phép nằm query. Token endpoint trả access token trong response body theo protocol, Client giữ nó và gửi đến RS qua Authorization header.

### 16.4. URL fragment không phải cách thay thế

Một số legacy implicit-flow responses từng đặt token trong URI fragment (`#access_token=...`). Fragment thường không được gửi trong HTTP request target tới server, nhưng vẫn có thể lộ ở browser history, scripts/extensions, screenshots và client-side telemetry. Không chuyển từ query sang fragment để “sửa” anti-pattern; dùng Authorization Code + PKCE theo OAuth/OIDC best practice.

### 16.5. GraphQL và API query parameters

GraphQL GET requests có thể đặt query/variables trong URL. Không đặt access token trong variables hoặc query text. Gửi Authorization header; với mutations/sensitive operations, dùng POST theo API contract và cache policy. Query variables cũng có thể chứa PII, nên không log raw query string.

### 16.6. Webhook callback URLs

Webhook registration có thể lưu callback URL trong database, admin screens và delivery logs. Không append access token vào callback URL. Dùng webhook signing secret/signature, mTLS hoặc dedicated authentication scheme theo contract; rotate secrets và redact payloads.

### 16.7. Download URLs

Nếu cần tải file cho browser không có Authorization header support, BFF có thể xác thực user/session rồi stream file. Nếu dùng pre-signed URL, coi URL là bearer capability có scope object/method/time hạn chế; không reuse OAuth access token, không log URL và tránh third-party redirects.

## 17. Security review: threat model cho query token

### 17.1. Assets

- Opaque access tokens và refresh tokens.
- AS introspection caller credentials.
- User/tenant data mà token cấp quyền truy cập.
- Session identifiers và one-time tickets.
- Authorization code/PKCE transaction data.
- Audit/telemetry containing request metadata.

### 17.2. Threat actors và exposure points

| Actor/point | Cơ hội | Tác động |
|---|---|---|
| Shared device/browser profile | History, sync, tab restore. | Token replay bởi người dùng khác. |
| Browser extension/XSS | Đọc URL/page state hoặc thực hiện request. | Token theft/authorized actions. |
| Third-party analytics | Referer/page URL capture. | Cross-origin leakage. |
| CDN/proxy/log reader | Full request URI trong logs. | Replay, broad data exposure. |
| APM/SIEM user | Search full URL/traces. | Credential access ngoài cần thiết. |
| Support ticket recipient | Link/screenshot/paste. | Credential disclosure. |
| Cache misconfiguration | URL-key/response reuse. | Token leakage hoặc data cross-user. |
| Redirect/open redirect | Query forwarded to untrusted host. | Credential exfiltration. |
| Malicious insider | Search/exports/backups. | Unauthorized replay. |

### 17.3. Attack path minh họa

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User browser
    participant API as Resource Server
    participant LOG as Proxy/APM logs
    participant X as Untrusted reader
    participant AS as Authorization Server

    U->>API: GET /orders?access_token=opaque
    API->>LOG: Request URI captured
    LOG-->>X: URL appears in searchable logs
    X->>API: Replay Bearer token in Authorization header
    API->>AS: Introspection
    AS-->>API: active=true
    API-->>X: Protected resource response
~~~

Sơ đồ minh họa credential replay; attacker không cần giải mã opaque token. Hậu quả phụ thuộc token lifetime, audience, scopes, sender constraints, network controls và AS revocation.

### 17.4. Impact analysis

- Confidentiality: đọc dữ liệu được cấp quyền.
- Integrity: tạo/cập nhật/xóa tài nguyên nếu scope cho phép.
- Availability: gọi API gây tải hoặc tiêu hao quota.
- Privacy: liên kết subject/session/resource access qua logs.
- Lateral movement: token có nhiều audiences/scopes có thể mở rộng phạm vi ảnh hưởng.
- Persistence: refresh token hoặc long-lived ticket có thể kéo dài khả năng truy cập.
- Compliance: credential exposure trong log/archive có thể tạo nghĩa vụ incident response.

### 17.5. Risk factors làm blast radius tăng

- Long access-token lifetime.
- Broad scopes hoặc nhiều audiences.
- Token không sender-constrained.
- Shared logs nhiều người truy cập.
- Long retention/backup replication.
- Không có revoke/incident runbook.
- AS/RS caches giữ active state lâu.
- Không có rate limiting/anomaly detection.
- Không có tenant/resource isolation.

### 17.6. Controls theo thứ tự ưu tiên

1. **Eliminate:** không tạo URL chứa access token.
2. **Prevent:** chỉ nhận Authorization header, typed API clients, static/contract tests.
3. **Contain:** TLS, least privilege, short lifetime, narrow audience/scope, sender constraints khi phù hợp.
4. **Limit propagation:** no-referrer, no-store, no redirect, no query logs, source redaction.
5. **Detect:** synthetic marker scans, SIEM detections, unusual token replay signals.
6. **Respond:** revoke, rotate, purge copies theo policy, verify last RS rejection.
7. **Learn:** CI rules, SDK fixes, owners và exception sunset.

## 18. Case study A: token leak qua access log dù API dùng HTTPS

### 18.1. Bối cảnh

Một dashboard cũ gọi download API bằng URL:

~~~text
https://files.example.test/export?access_token=OPAQUE_TOKEN
~~~

Client gọi HTTPS; team nghĩ TLS bảo vệ token. Nginx access log mặc định ghi request line, CDN cũng bật full URI logging. Log được export sang central SIEM và giữ 90 ngày.

### 18.2. Sự cố

- Một support engineer tìm lỗi download và mở full URL trong log.
- URL được paste vào ticket để hỏi team khác.
- Token vẫn active trong 8 phút.
- Một service khác có cùng audience được gọi bằng token đó.
- AS introspection trả active:true vì token chưa revoked và caller/resource policy cho phép.

### 18.3. Root cause

TLS chỉ bảo vệ transport. Token bị copy vào proxy/CDN logs; quyền truy cập log rộng hơn quyền truy cập API. Redaction ở application không có tác dụng vì edge đã ghi request URI.

### 18.4. Xử lý

1. Stop Client query transport.
2. Revoke impacted token/grant và đo propagation tại mọi RS.
3. Lock down log access, preserve evidence theo incident policy.
4. Redact/purge logs, SIEM indexes, ticket attachments và backups theo retention.
5. Thay Nginx/CDN log format để chỉ giữ route/path, không giữ query values.
6. Test synthetic marker không xuất hiện trong mọi sink.
7. Migrate Client sang Authorization header.
8. Add code review/CI rule ngăn query transport.

### 18.5. Bài học

**HTTPS không ngăn URL bị ghi lại sau TLS termination.** Credential transport phải an toàn ngay từ Client; edge logging cần defense-in-depth.

## 19. Case study B: Referrer đưa token sang analytics domain

### 19.1. Bối cảnh

Một web page mở:

~~~text
https://app.example.test/report?token=OPAQUE_TOKEN
~~~

Page tải analytics script và ảnh từ third-party domain. Referrer Policy không được cấu hình rõ; analytics endpoint nhận URL nguồn.

### 19.2. Hậu quả

- Token xuất hiện trong browser history.
- Browser gửi Referer chứa URL theo policy/browser behavior.
- Analytics logs ghi URL và query.
- Dữ liệu được export sang vendor workspace và retention dài.
- Team ban đầu chỉ tìm token trong application logs nên không thấy exposure.

### 19.3. Cách sửa

- Loại access token khỏi URL.
- Dùng Authorization header hoặc BFF session.
- Set Referrer Policy `no-referrer` như defense-in-depth.
- Không tải third-party scripts trên auth callback/sensitive pages trước khi clean URL.
- Clean OAuth callback query sau khi consume code/state.
- Redact page URL/query trong analytics SDK và collector.
- Revoke tokens đã exposure, kiểm replay và data copies.

### 19.4. Bài học

Referrer Policy giảm một số leak paths, nhưng **không thay thế việc không đưa credential vào URL**.

## 20. Case study C: WebSocket query workaround tạo token replay

### 20.1. Bối cảnh

Một browser app dùng WebSocket API không thể đặt Authorization header. Developer nối access token vào query string để gateway nhận trước khi upgrade. Gateway access logs ghi full URL.

### 20.2. Sự cố

- Token được giữ trong browser history/tab restore.
- Gateway logs được chia sẻ rộng trong incident.
- Người đọc log có thể replay token tới REST API cùng audience vì token không bị giới hạn chỉ WebSocket.
- Team nghĩ token “chỉ dùng cho WebSocket” nhưng scope/audience thực tế rộng hơn.

### 20.3. Cách sửa

- Dùng BFF same-origin session cookie nếu phù hợp.
- Hoặc tạo one-time ticket chuyên biệt, single-use, TTL ngắn, audience/path-bound.
- Chỉ authorize WebSocket handshake sau khi ticket/session hợp lệ.
- Không cho ticket truy cập REST API.
- Redact URL ở gateway/CDN/APM.
- Kiểm Origin/CSRF/session binding theo browser threat model.
- Test replay, duplicate consume, race, expiry và log redaction.

### 20.4. Bài học

Browser API limitation không biện minh cho việc đặt access token dài hạn vào query. Nếu phải dùng ticket URL, phải giới hạn quyền và vòng đời để ticket không trở thành access token thứ hai.

## 21. Runbook: khi phát hiện access token trong URL

### 21.1. Phân loại nhanh

| Triệu chứng | Khả năng | Kiểm tra |
|---|---|---|
| URL query có `access_token` | Client query transport hoặc legacy SDK. | Client code/config và request sample synthetic. |
| URL có `token`/`auth` alias | Token được đổi tên parameter. | Contract, source/sink scan, API route. |
| Token chỉ thấy trong CDN logs | Edge log capture full URI. | CDN/WAF fields, retention/export. |
| Token xuất trong Referer | Third-party resource/navigation. | Referrer Policy, page scripts, outgoing requests. |
| Token xuất trong APM span | Full URL/query capture. | SDK instrumentation, collector processors. |
| Token trong WebSocket URL | Browser header limitation workaround. | BFF/session/one-time ticket design. |
| Token trong EventSource URL | Native EventSource không hỗ trợ custom header. | Fetch streaming/BFF/ticket. |
| API trả 401 dù query token đúng | RS chỉ nhận Authorization header hoặc query parsing disabled. | Bearer resolver/contract. |
| API trả 200 khi query token | Legacy query transport đang bật. | Disable policy, test all validators. |
| Token xuất hiện sau redirect | Location/query forwarding. | Redirect chain/open redirect. |
| Token xuất hiện trong support ticket | URL được paste/screenshot. | Incident scope, access controls, revoke. |
| CORS blocked nhưng token query vẫn logged | CORS không ngăn request/leakage. | Edge logs và browser network flow. |

### 21.2. Quy trình xử lý 16 bước

1. **Stop source:** sửa Client/API/redirect để token không còn được thêm vào query.
2. **Classify credential:** access token, refresh token, authorization code, session cookie hay one-time ticket.
3. **Determine exposure window:** thời điểm tạo, TTL, thời điểm xuất hiện và nơi được lưu.
4. **Identify issuer/audience:** AS, Resource Servers, scopes, tenant và grant context.
5. **Revoke impacted tokens:** token/grant/family theo policy; nếu refresh token lộ, xử lý riêng.
6. **Check sender constraints:** DPoP/mTLS binding có giảm khả năng replay không; không giả định.
7. **Verify rejection:** test mọi RS/regions và cache paths; đo last relevant RS rejection.
8. **Contain logs:** khóa quyền đọc/export các log, traces, dashboards có URL nhạy cảm.
9. **Find copies:** CDN/WAF/LB/ingress/mesh/app/APM/SIEM/analytics/queues/tickets/backups.
10. **Redact/purge:** theo retention/legal hold, ghi rõ nơi purge chưa thể hoàn tất.
11. **Check replay:** audit requests/actions theo correlation IDs an toàn, không ghi lại token.
12. **Rotate related credentials:** RS introspection caller secret/cert, refresh family hoặc signing/HMAC keys nếu có evidence.
13. **Deploy fix:** Authorization header/BFF/session/ticket pattern được review.
14. **Run leakage tests:** synthetic marker không xuất hiện ở forbidden sinks.
15. **Restore Client:** issue new credentials/session và tránh refresh/login storm.
16. **Post-incident:** root cause, affected users/resources, control gaps, owners, deadline và verification.

### 21.3. Khi token query vẫn được API chấp nhận

- Kiểm BearerTokenResolver và custom authentication filters.
- Kiểm gateway rewrites query token thành header.
- Kiểm legacy SDK/route còn query support.
- Xác định consumers thực sự trước khi disable để tránh outage không kiểm soát.
- Tạo migration deadline/owner.
- Tắt query acceptance tại earliest trusted edge khi đã sẵn sàng.
- Giữ Authorization header path và regression tests.
- Không đồng thời bật fallback nhiều transports.

### 21.4. Khi token xuất hiện trong Referer/analytics

- Dừng third-party capture trên auth/sensitive pages.
- Chuyển token ra khỏi URL.
- Set Referrer Policy phù hợp, nhưng coi là defense-in-depth.
- Redact page URL/query tại analytics SDK/collector.
- Revoke credential đã exposure.
- Kiểm vendor exports/retention/backup và quyền đọc.
- Không chỉ xóa event khỏi dashboard rồi kết luận đã xử lý.

### 21.5. Khi token xuất hiện trong proxy/APM logs

- Xác định TLS termination và mọi hop đã thấy URI.
- Tìm synthetic/known correlation trong allowed log indexes; không copy raw token ra ngoài.
- Lock down raw log access.
- Disable query capture tại source/edge.
- Redact collectors và downstream sinks.
- Purge theo data retention/security policy.
- Kiểm logs sau deploy bằng synthetic marker.
- Nếu logs đã được export, xử lý bản sao ở vendor/backup theo incident plan.

### 21.6. Khi legacy WebSocket/SSE buộc dùng URL

- Dừng sử dụng raw access/refresh token ngay.
- Chọn BFF/session cookie hoặc fetch streaming có Authorization header nếu có thể.
- Nếu cần ticket, giới hạn single-use, TTL, audience/path/method, scope.
- Consume atomically trước subscribe/data access.
- Redact query tại edge; no-referrer/no-store.
- Kiểm Origin/CSRF/session binding.
- Test replay, concurrent consume, expiry, reconnect và logs.
- Đặt exception owner/sunset date; review định kỳ.

### 21.7. Khi token query đã vào support ticket

- Không quote/copy token sang ticket khác hoặc chat.
- Hạn chế ticket visibility và exports.
- Revoke token/grant theo exposure assessment.
- Redact attachment/comment theo support platform policy.
- Kiểm email notifications và integrations đã nhận nội dung.
- Xác định backup/retention của ticket system.
- Ghi safe incident ID thay credential.

## 22. Checklist phòng ngừa query token

### 22.1. Client và API contract

- [ ] OAuth Client coi access token là opaque Bearer credential.
- [ ] Token chỉ được gửi qua Authorization header trên HTTPS cho HTTP API thông thường.
- [ ] Không nối token vào URI/query/path/fragment/redirect URL.
- [ ] Không đưa token vào analytics, browser bookmark, QR, email, chat hoặc ticket.
- [ ] Client wrapper nhận typed token và set header, không expose token-to-URI helper.
- [ ] Redirect policy không forward Authorization sang untrusted origin.
- [ ] Access token expiry lấy từ trusted response metadata, không decode JWT access token.
- [ ] Refresh token không xuất hiện trong URL hoặc logs.
- [ ] Authorization code callback được xử lý bằng PKCE/state và clean URL.
- [ ] OIDC ID token không bị dùng thay access token.

### 22.2. Browser/SSE/WebSocket

- [ ] EventSource không dùng access_token query; dùng fetch streaming/BFF/ticket design.
- [ ] WebSocket browser không nối long-lived access token vào query.
- [ ] Cookie session BFF có Secure/HttpOnly/SameSite và CSRF/origin controls.
- [ ] One-time ticket (nếu có) single-use/atomic, TTL ngắn, audience/path-bound.
- [ ] Ticket không dùng được như access token cho REST APIs.
- [ ] Referrer Policy phù hợp, đặc biệt auth callback/sensitive pages.
- [ ] Auth callback không tải third-party scripts trước khi consume/clean code.
- [ ] Service worker không cache credential-bearing URLs.
- [ ] CORS không bị coi là token leakage protection.
- [ ] Browser history/tab restore/extension threat được đánh giá.

### 22.3. Server, gateway và proxy

- [ ] RS chỉ nhận token transport được policy cho phép.
- [ ] URI query parameter support disabled trừ exception có expiry.
- [ ] Duplicate/multiple token transport bị reject.
- [ ] Gateway không rewrite query token thành header như giải pháp bảo mật.
- [ ] CDN/WAF/LB/ingress logs không capture query credentials.
- [ ] Nginx/Apache/Envoy logs dùng route/path-only theo config đã test.
- [ ] Error pages/redirect Location không echo full sensitive URL.
- [ ] Shared cache không dùng URL-only key cho identity-dependent response.
- [ ] HTTPS/TLS và hostname verification được bật.
- [ ] Open redirect không thể chuyển token-bearing URL ra external host.

### 22.4. Observability, incident và governance

- [ ] Application logs không ghi raw URI, Authorization/Cookie hoặc exception có token.
- [ ] APM/OTel không capture URL query/full URL chứa credentials.
- [ ] Redaction diễn ra trước collector export và có defense-in-depth.
- [ ] SIEM/analytics/ticket/webhook exports được kiểm.
- [ ] Synthetic marker tests cover mọi sinks.
- [ ] Access logs có retention/RBAC/audit phù hợp.
- [ ] Incident runbook có revoke/rotate/purge/replay verification.
- [ ] Revoke commit được xác minh tới last relevant RS reject.
- [ ] Legacy exception có owner, scope, expiry, review và sunset.
- [ ] CI/static checks tìm query token sources/sinks và test URI sạch.

## 23. Ma trận kiểm thử query-token leakage

**Quy ước:** Tất cả test dùng synthetic marker, test environment và credentials giả. Expected behavior mặc định là query Bearer token bị reject/không được hỗ trợ; exception chỉ được test trên route đã được review và có sunset date. Không ghi raw marker vào report artifact.

### 23.1. Detection và HTTP transport

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **QT001** | `?access_token=...` trên protected API. | Reject; không introspect query value. |
| **QT002** | `?token=...` alias. | Không dùng làm Bearer credential. |
| **QT003** | `?bearer=...` alias. | Reject/ignore theo API contract. |
| **QT004** | `?auth=...` alias. | Không lấy làm OAuth token. |
| **QT005** | `?accessToken=...` camelCase. | Không parse thành credential. |
| **QT006** | Token nằm path segment. | Không resolve từ path. |
| **QT007** | Token nằm URI fragment. | Không dùng fragment làm auth transport. |
| **QT008** | Token nằm Authorization header. | Được xử lý theo Bearer contract. |
| **QT009** | Header và query cùng có token. | Reject ambiguous/multiple transport. |
| **QT010** | Header malformed, query token hợp lệ. | Không fallback sang query. |
| **QT011** | Header absent, query token hợp lệ. | Reject; no principal. |
| **QT012** | Query token URL-encoded. | Không decode rồi chấp nhận. |
| **QT013** | Token Base64-encoded trong query. | Không decode để authenticate. |
| **QT014** | Token hex/ROT13 trong query. | Không biến đổi rồi chấp nhận. |
| **QT015** | Query parameter trùng lặp. | Reject ambiguity; no first/last wins. |
| **QT016** | Token param viết hoa/thường khác nhau. | Policy aliases được test; không bypass bằng case. |
| **QT017** | Query param rỗng. | Không tạo empty principal/introspection call. |
| **QT018** | Query param quá dài. | Bounded reject; no excessive memory/logging. |
| **QT019** | Query token gửi HTTP không TLS. | Không gửi/không chấp nhận Bearer credential. |
| **QT020** | Valid opaque token trong header. | API path thành công nếu policy cho phép. |

### 23.2. Browser, redirect và Referer

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **QT021** | Browser mở URL có access token query. | Không có feature/client nào tạo URL này. |
| **QT022** | Tab restore sau crash. | Không có access token trong persisted URL. |
| **QT023** | Bookmark/share URL. | Link không chứa credential. |
| **QT024** | Third-party image tải từ auth page. | Referer không chứa credentials; token không nằm URL. |
| **QT025** | Analytics script capture page URL. | Sensitive query bị loại ở source. |
| **QT026** | External link navigation. | No-referrer policy và clean URL. |
| **QT027** | Referrer Policy missing. | CI/config test phát hiện trên sensitive pages. |
| **QT028** | OAuth callback có authorization code. | Code one-time/PKCE/state; không access token. |
| **QT029** | SPA gọi history.replaceState sau callback. | URL sạch; test không coi đây là purge logs. |
| **QT030** | OIDC ID token bị nối vào query. | Reject design; no token in URL. |
| **QT031** | Refresh token trong query. | Security test FAIL; revoke/contain. |
| **QT032** | Open redirect giữ nguyên query. | Reject unsafe redirect; no token forwarding. |
| **QT033** | 302 Location echo query. | No credential in Location. |
| **QT034** | Browser extension có URL access. | Threat model và permissions review. |
| **QT035** | Service worker cache URL chứa token. | No credential-bearing URL/cache key. |
| **QT036** | Incognito mode được dùng làm mitigation. | Review FAIL nếu coi đây là security control. |
| **QT037** | URL xuất hiện trong screenshot. | No token in URL; incident path nếu đã leak. |
| **QT038** | URL paste vào ticket/chat. | Secret scanner/redaction và revoke workflow. |
| **QT039** | Browser network telemetry capture full URL. | Sensitive URL không tồn tại; instrumentation redacted. |
| **QT040** | CORS block response khi query token đã gửi. | Test chứng minh CORS không được coi là protection. |

### 23.3. Proxy, gateway, logs và APM

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **QT041** | Nginx log dùng `$request_uri`. | Config review FAIL nếu query credential được ghi. |
| **QT042** | Nginx log dùng `$request`. | Không capture request line chứa query token. |
| **QT043** | Nginx path-only `$uri` format. | Synthetic marker absent from logs. |
| **QT044** | Apache request-line log. | Query credential redacted/omitted. |
| **QT045** | CDN full URI logging. | Redact/omit query secrets at edge. |
| **QT046** | WAF security event sample. | No raw token in event payload. |
| **QT047** | Load balancer access log. | No query credential. |
| **QT048** | Ingress upstream request log. | No token query/header capture. |
| **QT049** | Service mesh HTTP target span. | URL query sanitized/omitted. |
| **QT050** | Application logs request URI. | Route template only, no query values. |
| **QT051** | Exception message includes full URL. | Sanitized before log/export. |
| **QT052** | APM `url.full` attribute. | No credential-bearing URL. |
| **QT053** | OTel `url.query` attribute. | No credential values. |
| **QT054** | Trace baggage includes token. | Reject instrumentation/design. |
| **QT055** | Collector processor redacts after SDK capture. | Test upstream queue/buffer; source redaction required. |
| **QT056** | SIEM parsed field stores query token. | No marker in indexed fields. |
| **QT057** | Alert webhook contains full URL. | Redacted alert payload. |
| **QT058** | CI build logs show cURL command. | No real token/secret in command output. |
| **QT059** | Debug wiretap logs Authorization header. | Disabled/redacted in production. |
| **QT060** | Log archive backup contains old token. | Retention/ACL/purge incident process. |

### 23.4. API clients và browser-specific transports

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **QT061** | Java RestClient request. | Bearer header only; URI clean. |
| **QT062** | Java WebClient request. | Bearer header only; URI clean. |
| **QT063** | Browser fetch. | Authorization header; no query token. |
| **QT064** | cURL API request. | Header transport; no verbose credential logging. |
| **QT065** | Client auto-follow cross-origin redirect. | No Authorization forwarding to untrusted origin. |
| **QT066** | EventSource native URL. | No access token query; use alternative. |
| **QT067** | Fetch streaming SSE. | Header auth and correct stream parsing. |
| **QT068** | WebSocket browser query token. | Reject anti-pattern. |
| **QT069** | WebSocket BFF session cookie. | Secure/HttpOnly/SameSite/CSRF/Origin controls pass. |
| **QT070** | WebSocket first-message auth. | No subscription/action before auth; payload redacted. |
| **QT071** | One-time stream ticket. | Single-use atomic consume. |
| **QT072** | Ticket replay. | Second consume denied. |
| **QT073** | Ticket expiry. | Expired ticket rejected. |
| **QT074** | Ticket used on wrong path/audience. | Reject. |
| **QT075** | Ticket used for REST API. | Reject; no cross-resource use. |
| **QT076** | Ticket duplicated concurrently. | At most one consume succeeds. |
| **QT077** | Ticket URL logged at CDN. | Synthetic marker absent. |
| **QT078** | Pre-signed URL leaked. | Scope/object/method/expiry limits; revoke/expire path. |
| **QT079** | GraphQL GET query includes access token. | Reject; token only in header. |
| **QT080** | Queue job payload contains callback access token. | Contract test FAIL; use worker identity/reference. |

### 23.5. Resource Server policy, incident và CI

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **QT081** | Spring resolver query support explicit false. | Query token rejected. |
| **QT082** | Form-body token transport enabled unexpectedly. | Config test detects drift. |
| **QT083** | Custom resolver accepts header/query/cookie simultaneously. | Security test FAIL. |
| **QT084** | Gateway rewrites query token into header. | Architecture review FAIL; client must send header. |
| **QT085** | Query token is accepted by legacy route. | Exception owner/expiry and edge redaction required. |
| **QT086** | Exception sunset date passes. | Route rejects query credential. |
| **QT087** | Token query appears in browser history. | Incident exposure workflow starts. |
| **QT088** | Token query appears in APM. | Incident/revoke/redaction process. |
| **QT089** | Token query appears in shared logs. | Lock down access and identify copies. |
| **QT090** | Token query copied to support ticket. | Revoke and sanitize ticket/export. |
| **QT091** | AS revoke committed. | Verify every relevant RS rejects token. |
| **QT092** | RS positive cache still active after revoke. | Measure last rejection; invalidate within SLO. |
| **QT093** | Token sender-constrained with DPoP/mTLS. | Proof validation still required; query remains disallowed. |
| **QT094** | Static scanner finds query builder. | CI flags source-to-sink path. |
| **QT095** | Scanner only searches `access_token` literal. | Test alias bypass; broaden rules. |
| **QT096** | Typed AccessToken passed to URI builder. | Compile/lint/design rule prevents misuse. |
| **QT097** | Synthetic marker sent through all sinks. | No forbidden sink contains marker. |
| **QT098** | Production bearer used for redaction test. | Test process FAIL; use synthetic credential. |
| **QT099** | No samples in leakage dashboard. | No-data/telemetry alert, not zero-leak proof. |
| **QT100** | Query-token legacy exception remains without owner. | Migration governance FAIL; assign owner/sunset. |

### 23.6. Điều kiện nghiệm thu

- Query token bị phát hiện/reject theo policy trên protected routes.
- Authorization header path hoạt động bình thường.
- Không có token trong browser history/referrer/redirect/log/APM/analytics/queue/ticket.
- EventSource/WebSocket có phương án được security review.
- Synthetic marker tests bao phủ toàn bộ logging/telemetry sinks.
- Incident response chứng minh revoke propagation và purge/access restrictions.
- Legacy exceptions có owner, expiry, risk acceptance và sunset plan.
- Không có raw Bearer token hoặc refresh token trong test artifacts.

## 24. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Opaque token không đọc được nên URL an toàn.” | Opaque vẫn là Bearer credential có thể replay. |
| “HTTPS mã hóa URL nên không ai thấy token.” | TLS không ngăn browser/proxy/server logs ghi URL sau termination. |
| “Chỉ application log mới cần redact.” | CDN/WAF/LB/ingress/mesh/APM/SIEM có thể ghi trước application. |
| “Đổi tên access_token thành token là đủ.” | Mọi aliases vẫn có thể lộ credential. |
| “Base64/URL encode làm token query an toàn.” | Encoding không phải encryption hoặc proof-of-possession. |
| “Referrer Policy sửa được query token.” | Nó chỉ giảm một số Referer paths; history/logs vẫn tồn tại. |
| “Cache-Control no-store xóa URL khỏi logs.” | No-store điều khiển caching response, không xóa request URL. |
| “CORS ngăn token bị gửi.” | CORS chủ yếu điều khiển browser response access; không phải credential transport security. |
| “Fragment tốt hơn query cho access token.” | Fragment vẫn có thể lộ client-side; không thay header. |
| “Authorization code ở query nghĩa access token cũng được.” | Code là credential khác, one-time/PKCE-bound; access token không đặt query. |
| “Refresh token có thể để trong URL vì user không thấy.” | Refresh token thường có quyền/lifetime lớn hơn, exposure nguy hiểm hơn. |
| “EventSource không có header nên phải query token.” | Dùng fetch streaming, BFF session hoặc ticket ngắn hạn được review. |
| “WebSocket URL ticket có thể là access token thật.” | Dùng one-time, narrow ticket nếu bắt buộc; không long-lived API token. |
| “Signed URL không phải credential.” | Signed URL thường là bearer capability; ai có URL có thể dùng. |
| “Gateway rewrite query thành header là an toàn.” | URL đã qua browser/history/edge logs trước rewrite. |
| “Một log dashboard đã mask thì raw token đã biến mất.” | Queue, archives, exports và backups có thể vẫn giữ raw value. |
| “Xóa URL khỏi browser history là đủ.” | Không xóa proxy/server/analytics logs hoặc copies. |
| “Token đã revoke ở AS nghĩa mọi RS đã deny.” | Cần xác minh cache/replica/invalidation và last RS reject. |
| “Query token chỉ nguy hiểm với JWT.” | Opaque Bearer token cũng replay được. |
| “Một token chỉ dùng cho WebSocket thì không gọi REST.” | Audience/scope có thể rộng hơn assumption; enforce binding. |
| “Cookie tự động an toàn hơn query.” | Cookie cần Secure/HttpOnly/SameSite/CSRF/session controls. |
| “No-referrer và no-store là đủ.” | Defense-in-depth; eliminate token from URL first. |
| “Chỉ cần block access_token literal.” | Aliases, encoding, dynamic builders và parameter pollution cần test. |
| “Cần log full URL để debug.” | Log route template, status, bounded reason và safe correlation ID. |
| “Có thể gửi production token cho support.” | Dùng restricted tooling/test credentials; không paste Bearer vào tickets. |
| “Nếu chưa thấy replay thì không cần revoke.” | Credential exposure cần containment theo risk; không chờ attacker chứng minh. |
| “One-time ticket không thể leak.” | Ticket trong URL vẫn có thể bị log; TTL/single-use chỉ giảm blast radius. |
| “IP binding thay được sender constraints.” | IP thay đổi/NAT và không ngăn replay trong cùng network. |
| “Opaque token hash có thể dùng làm correlation ID.” | Stable fingerprint có privacy/linkability/cardinality risk. |
| “SSE/WebSocket exception có thể giữ mãi.” | Exception cần owner, expiry, review và sunset. |

## 25. Câu hỏi tự kiểm tra và bài thực hành

### 25.1. Câu hỏi khái niệm

1. Query string trong URL là phần nào và vì sao thường xuất hiện trong logs?
2. Opaque access token khác JWT ở khả năng đọc claims, nhưng giống nhau ở rủi ro Bearer replay ra sao?
3. RFC 6750 Section 2.1 mô tả transport nào?
4. RFC 6750 Section 2.3 mô tả URI query parameter method và vì sao không khuyến nghị?
5. Vì sao HTTPS không ngăn URL chứa token xuất hiện trong proxy access logs?
6. Phân biệt Authorization header, form body và URI query transport.
7. Vì sao không nên gửi cùng token qua nhiều transport trong một request?
8. Những nơi nào trong browser có thể lưu URL?
9. Referer leakage hoạt động ra sao?
10. Vì sao CORS không phải biện pháp bảo vệ token query?
11. Cache-Control no-store giải quyết điều gì và không giải quyết điều gì?
12. Referrer Policy no-referrer giảm rủi ro nào và còn rủi ro nào?
13. Authorization code query callback khác access-token query như thế nào?
14. Vì sao ID token và refresh token không được đưa vào URL?
15. Signed/pre-signed URL có thể là bearer capability ra sao?

### 25.2. Câu hỏi về browser và transport đặc biệt

16. Native EventSource không cho đặt custom Authorization header nên có các lựa chọn nào?
17. Fetch streaming khác EventSource ở khả năng gửi header ra sao?
18. Browser WebSocket API có hạn chế gì về custom headers?
19. Vì sao không nên nối access token dài hạn vào WebSocket URL?
20. BFF cookie session cần những thuộc tính bảo mật nào?
21. HttpOnly cookie có ngăn XSS thực hiện action dưới session không?
22. Khi nào one-time handshake ticket có thể được cân nhắc?
23. Ticket phải bind vào audience/path/method thế nào?
24. Vì sao ticket single-use cần atomic consume?
25. Nếu ticket đã bị log, TTL ngắn có giảm blast radius nhưng không xóa leak như thế nào?
26. Vì sao IP binding không phải control duy nhất?
27. Service worker có thể làm lộ token URL ra sao?
28. Browser extension và tab sync tạo thêm exposure paths nào?
29. Redirect 301/302/307/308 có thể ảnh hưởng Authorization header ra sao?
30. Vì sao không được forward Authorization sang untrusted redirect origin?

### 25.3. Câu hỏi về proxy và observability

31. Nêu các proxy/logging hops thường thấy giữa Client và RS.
32. Trong Nginx, vì sao cần phân biệt `$request`, `$request_uri` và `$uri`?
33. Vì sao chỉ redaction ở application là quá muộn?
34. Những OTel attributes nào có thể chứa URL/query?
35. Vì sao collector UI mask không bảo đảm raw data đã bị xóa?
36. Correlation ID an toàn nên được sinh từ đâu?
37. Vì sao không dùng token HMAC fingerprint làm metric label?
38. Synthetic marker test giúp chứng minh điều gì?
39. Những sinks nào phải kiểm khi test redaction?
40. Vì sao không dùng production bearer token để kiểm log redaction?
41. Làm sao giữ debug usefulness mà không log raw URL?
42. Vì sao access logs, APM traces, SIEM và backups có retention/access khác nhau?
43. Cache key có thể chứa query token theo cách nào?
44. Shared cache có thể gây cross-user data disclosure khi auth context bị bỏ qua ra sao?
45. Vì sao no-store không thay cache key/Authorization-aware policy?

### 25.4. Câu hỏi về Resource Server và incident

46. Spring Security BearerTokenResolver cần cấu hình gì để không nhận URI query token?
47. Vì sao custom resolver nhận header/query/cookie/body cùng lúc nguy hiểm?
48. Nếu header malformed nhưng query token đúng, RS nên làm gì?
49. Nếu AS trả active:false, khác timeout/503 thế nào?
50. Vì sao fail closed không đồng nghĩa chuyển mọi error thành invalid_token?
51. Khi phát hiện token trong URL, bước containment đầu tiên là gì?
52. Vì sao phải đo AS revoke commit tới last relevant RS reject?
53. Token leak trong logs có thể tồn tại ở những copies nào sau khi xóa file gốc?
54. Khi nào cần rotate refresh token family hoặc introspection caller credentials?
55. Vì sao không paste token vào ticket để hỏi còn active không?

### 25.5. Bài thực hành A — tìm leak path

Một request đi qua Browser → CDN → WAF → Nginx → Gateway → RS → APM. URL có query access token, mỗi layer có access logs và APM spans. Hãy vẽ data flow, xác định mọi sink có thể lưu token, đề xuất redaction ở source/edge/collector và tạo synthetic marker test chứng minh không có marker trong forbidden sinks.

### 25.6. Bài thực hành B — sửa Client

Refactor đoạn anti-pattern:

~~~javascript
const url = new URL("/api/orders", location.origin);
url.searchParams.set("access_token", token);
url.searchParams.set("status", "open");
const response = await fetch(url);
~~~

Yêu cầu: Authorization header, URL chỉ chứa business query, cache policy phù hợp, không log token, test URI sạch và xử lý 401/403 khác nhau.

### 25.7. Bài thực hành C — EventSource/WebSocket

Một browser app cần realtime events. EventSource/WebSocket không hỗ trợ custom Authorization header theo API đang dùng. So sánh fetch streaming, BFF session cookie và one-time ticket; đánh giá CSRF/Origin, single-use, TTL, audience/path binding, logs/referrer và reconnect semantics. Chọn phương án phù hợp với threat model.

### 25.8. Bài thực hành D — incident response

Synthetic opaque token xuất hiện trong CDN logs và support ticket, còn sống 6 phút, audience là orders-api, scope orders:read. Hãy lập containment timeline: stop source, revoke, verify all RS, lock down logs, locate exports/backups, purge theo retention, check replay, reissue credentials và regression tests.

### 25.9. Bài thực hành E — kiểm thử edge redaction

Dùng marker `SYNTHETIC_SECRET_DO_NOT_LOG_123` gửi qua query trên test stack. Kiểm CDN, WAF, Nginx, gateway, application, APM, collector, SIEM và alert webhook. Tạo báo cáo chỉ nêu pass/fail và component owner, không chứa marker raw. Nếu một sink nhận marker, xác định source capture và remediation.

**Ghi nhớ:** **Gửi token qua query là anti-pattern vì URL có thể được lưu, chia sẻ, chuyển tiếp và ghi log ở nhiều lớp.** Opaque token vẫn là Bearer credential; không cần decode để replay. Với HTTP API thông thường, dùng **Authorization: Bearer** qua TLS, giữ URL cho resource/business parameters và redaction tại mọi telemetry boundary. SSE/WebSocket cần BFF/session hoặc ticket riêng, ngắn hạn, single-use và có threat review khi thật sự bắt buộc. Nếu token đã lộ, revoke/rotate theo credential bị ảnh hưởng, xác minh mọi Resource Server đã reject và xử lý copies trong logs/archives/backups. No-referrer/no-store/CORS không thay thế việc loại token khỏi URL.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 6819 — OAuth 2.0 Threat Model and Security Considerations](https://www.rfc-editor.org/rfc/rfc6819)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [W3C — Referrer Policy](https://www.w3.org/TR/referrer-policy/)
- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Referrer-Policy)
- [MDN — Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Cache-Control)
- [MDN — EventSource](https://developer.mozilla.org/en-US/docs/Web/API/EventSource)
- [MDN — WebSocket](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket)
- [OWASP — Information Exposure Through Query Strings in URL](https://owasp.org/www-community/vulnerabilities/Information_exposure_through_query_strings_in_url)
- [OWASP Cheat Sheet Series — Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP Cheat Sheet Series — REST Security](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
- [Spring Security Reference — Bearer Token Resolution](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/)
