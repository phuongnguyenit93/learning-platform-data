# Log toàn bộ token: anti-pattern nguy hiểm trong OAuth 2.0 opaque access token

**Log toàn bộ token** là anti-pattern bảo mật trong đó ứng dụng, gateway, HTTP client, reverse proxy, APM hoặc công cụ quan sát ghi nguyên giá trị access token, refresh token, ID token hay credential vào log, trace, metric, error report hoặc diagnostic artifact. Trong OAuth 2.0, access token thường là **Bearer credential**: bất kỳ bên nào sở hữu token và được resource server chấp nhận đều có thể sử dụng nó trong phạm vi quyền của token. Vì vậy, một dòng log vô tình chứa token có thể trở thành bản sao của credential đang hoạt động.

Với **opaque access token**, việc token không đọc được như JWT không làm nó bớt nhạy cảm. Chuỗi opaque vẫn là bearer secret; người lấy được nó có thể gửi lại tới resource server cho tới khi token hết hạn, bị thu hồi hoặc bị ràng buộc sender và proof không khớp. Với JWT, payload thường có thể Base64URL-decode để đọc claims; chữ ký bảo vệ tính toàn vẹn/xác thực nguồn chứ không che nội dung. Ghi toàn bộ JWT vì thế vừa làm lộ credential, vừa có thể làm lộ subject, audience, scope, tenant và dữ liệu nhận dạng.

Bài này thuộc chương **Anti-pattern token**, đề mục **Log toàn bộ token**, của module **`SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Module giúp hiểu cơ chế opaque access token trong OAuth 2.0, phân biệt với JWT, cách Resource Server (RS) xác minh hiệu lực thông qua introspection, và cách quản lý scope, audience, thời hạn, thu hồi, caching cùng khả năng chịu lỗi.

> **Nguyên tắc cốt lõi:** Không ghi raw access token, refresh token, ID token, authorization code, session cookie, client secret, Basic credential hoặc private key vào logs, traces, metrics, exception messages hay support tickets. **Redact tại nguồn, chỉ log các trường allowlist, và kiểm chứng bằng synthetic canaries xuyên suốt pipeline.**

**Phạm vi:** OAuth 2.0/OIDC, opaque và JWT access tokens, AS/RS, Spring Security/Spring Boot, reverse proxies, HTTP clients, tracing, metrics và log pipelines. Các code/config snippets là minh họa; điều chỉnh theo phiên bản framework và logging/APM stack thực tế. SPECIAL_NOTE của bài được truyền rỗng nên không có ràng buộc bổ sung.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao token là credential và log full token tạo ra credential copy.
2. Phân biệt rủi ro của opaque token, JWT, refresh token, ID token, authorization code và session cookie.
3. Nhận diện các vị trí dễ log token: app, Spring Security, HTTP client, AS introspection, gateway, WAF, mesh, APM, traces, metrics và crash reports.
4. Thiết kế structured logging theo allowlist, không dựa duy nhất vào regex redact.
5. Redact header, form body, JSON body, URL query, exception, stack trace và proxy access logs.
6. Chọn correlation ID hoặc token fingerprint có kiểm soát mà không biến log thành token vault.
7. Kiểm soát quyền truy cập, retention, export, backup và deletion của log data.
8. Viết Spring Boot logging code không đọc/ghi token value.
9. Kiểm thử bằng synthetic credentials và canary scans xuyên pipeline.
10. Xử lý incident khi token đã lọt vào log, gồm revoke, rotate, containment và evidence preservation.
11. Xây dựng policy production và checklist review để ngăn anti-pattern tái xuất hiện.

## 2. Vì sao token trong log là một credential bị sao chép?

OAuth 2.0 Bearer Token Usage (RFC 6750) mô tả việc client gửi access token trong HTTP Authorization header theo Bearer scheme. Bản chất bearer là **quyền sử dụng gắn với việc sở hữu token**; server không biết người gửi có phải người dự định ban đầu nếu không có sender-constraining mechanism phù hợp.

Một request điển hình:

```http
GET /api/orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <opaque-access-token>
```

Nếu logger ghi header đầy đủ, dữ liệu log đã chứa một credential copy. Người có quyền đọc log, bản export, snapshot, backup hoặc hệ thống APM có thể replay token tới API trong thời gian token còn hiệu lực.

### Chuỗi rủi ro

```mermaid
flowchart TD
    TOKEN["Bearer access token"]
    APP["Application logger"]
    PROXY["Gateway / proxy access log"]
    APM["APM / tracing exporter"]
    SIEM["Central log / SIEM"]
    BACKUP["Archive / backup / support export"]
    ATTACKER["Unauthorized log reader"]
    API["Protected Resource Server"]

    TOKEN --> APP
    TOKEN --> PROXY
    TOKEN --> APM
    APP --> SIEM
    PROXY --> SIEM
    APM --> SIEM
    SIEM --> BACKUP
    SIEM --> ATTACKER
    BACKUP --> ATTACKER
    ATTACKER --> API
```

1. Credential được ghi tại một thành phần.
2. Log được ship tới collector, SIEM, APM hoặc cloud storage.
3. Nhiều nhóm vận hành, support, vendor hoặc automation có thể đọc.
4. Log được giữ lâu hơn token lifetime và có thể được sao lưu/replicate.
5. Người đọc trái phép lấy token và thử sử dụng ở RS.
6. Token có thể tiếp tục hoạt động cho đến expiry/revocation; nếu là refresh token, cửa sổ rủi ro có thể dài hơn.

**Log không phải một kho credential được thiết kế để bảo vệ bearer secrets.** Log thường có nhiều bản sao, nhiều consumer, retention dài và quyền truy cập rộng hơn hệ thống phát hành token.

## 3. Opaque token không thể đọc được vẫn nguy hiểm

Một hiểu nhầm phổ biến là opaque token “không có claims bên trong nên có thể log”. Đây là sai.

| Thuộc tính | Opaque access token | JWT access token |
|---|---|---|
| Nội dung có thể tự đọc | Thường không có cấu trúc claims công khai | JWS payload thường Base64URL-decode được |
| Dùng lại khi bị lộ | Có thể replay nếu bearer và còn active | Có thể replay nếu bearer và còn active |
| Dữ liệu claims bị lộ qua token string | Ít hơn theo thiết kế | Có thể lộ sub, aud, scope, exp, custom claims |
| Chữ ký | Token reference có thể không chứa chữ ký công khai | JWS signature bảo vệ integrity/authenticity, không mã hóa payload |
| Thu hồi | AS state/introspection + cache policy | Tùy state/revocation strategy và lifetime |
| Logging raw token | **Không được** | **Không được** |

Opaque token chỉ giảm khả năng suy luận claims từ chính chuỗi token. Nó vẫn là credential. Không thể thay thế redaction bằng lý do “token random” hoặc “không decode được”.

JWT JWS không phải JWE. Nếu token được mã hóa theo JWE, payload có thể không đọc công khai nhưng credential vẫn nhạy cảm và có thể replay theo profile. **Không log token dù có/không có payload đọc được.**

## 4. Phân loại credential: không chỉ access token

Logging policy nên phân loại theo giá trị bảo mật, không chỉ tìm tên trường access_token.

| Dữ liệu | Vì sao nhạy cảm | Quy tắc logging |
|---|---|---|
| OAuth access token | Có thể truy cập API theo scope/audience | Không log raw value |
| Opaque access token | Bearer credential dù không đọc được | Không log raw value |
| JWT access token | Bearer credential và có thể lộ claims | Không log raw value |
| Refresh token | Có thể lấy access token mới, lifetime/rotation semantics riêng | Không log raw value |
| OIDC ID token | Chứa authentication claims; có thể bị lạm dụng nếu sai audience/client handling | Không log raw value |
| Authorization code | Credential dùng một lần để đổi token; có thể bị đánh cắp trước khi redeem | Không log raw value |
| Session cookie | Có thể chiếm phiên người dùng | Không log Cookie/Set-Cookie |
| Client secret | Xác thực OAuth client | Không log |
| HTTP Basic Authorization | Có thể chứa client ID và secret | Không log header |
| Private key / signing key | Có thể giả mạo chữ ký hoặc workload identity | Không log, không export |
| API key | Có thể cấp quyền API | Không log raw value |
| DPoP proof | Chứa proof/request metadata nhạy cảm và có thể hỗ trợ phân tích replay | Không log raw proof |
| mTLS private key | Identity secret | Không log/export |
| Password / OTP / recovery code | Authentication secret | Không log |
| HMAC signing key | Có thể tạo fingerprint giả hoặc giả mạo data | Không log |

**Đừng giả định ID token là access token**; chúng có contract khác nhau. Nhưng logging policy nên vẫn bảo vệ raw ID token vì chứa claims cá nhân và là security assertion dành cho client/RP.

## 5. Những anti-pattern logging thường gặp

### A. Log nguyên Authorization header

```java
// ANTI-PATTERN: never log the full Authorization header.
log.info("Incoming authorization: {}",
    request.getHeader("Authorization"));
```

### B. Log toàn bộ request/response body

```java
// ANTI-PATTERN: may print form fields, JSON credentials or tokens.
log.debug("Request body: {}", requestBody);
log.debug("Token endpoint response: {}", responseBody);
```

### C. Log introspection request/response

Introspection request thường mang raw token trong form field token; AS response có thể mang subject, scope, audience, client ID và expiry. Không log raw request form hoặc toàn bộ response JSON.

### D. Log exception message từ HTTP client

Một exception có thể chứa request URL, headers, body, query hoặc response snippets. Log stack trace không có nghĩa token chắc chắn an toàn.

### E. Log toàn bộ URL

Nếu token bị đưa vào query string, access log ghi request target có thể lưu credential. RFC 6750 khuyến nghị tránh truyền bearer token trong URI query vì nguy cơ lộ qua logs/history/referrer.

### F. Bật HTTP wiretap/verbose debug ở production

Wire logging có thể in header/body của HTTP exchange, gồm token endpoint, introspection và downstream calls. Không bật chỉ để đo latency.

### G. Dùng token làm metric label hoặc trace attribute

Token có high cardinality và là secret; metric backend không phải nơi chứa credential. Trace attributes cũng có thể được export ra nhiều hệ thống.

### H. Copy raw token vào ticket/chat

Paste token vào incident ticket, chat, screenshot hoặc email làm mở rộng blast radius và retention. Dùng synthetic token hoặc correlation ID đã được phê duyệt.

## 6. Vị trí rò rỉ token trong một hệ thống thực tế

| Lớp | Vị trí thường gặp | Dữ liệu cần bảo vệ |
|---|---|---|
| Browser/mobile | Console, network inspector export, crash report | Access/refresh/ID token, cookies |
| Client/BFF | HTTP interceptor, debug request/response | Authorization header, token response |
| API gateway | Access log, tracing, request capture | Authorization, query string, cookies |
| Reverse proxy | Request line, custom header fields | Query token, auth headers |
| WAF | Security event sample, body capture | Authorization, form/JSON token |
| Service mesh | Envoy access log, tap, proxy trace | Headers, payload capture |
| Spring Security | Custom filter, Authentication debug | Bearer value, principal details |
| RS application | Request logging, exception handler | Token, user claims, request body |
| RS HTTP client | Wiretap, interceptor, retry diagnostics | Introspection form body, Basic auth |
| AS | Token endpoint/introspection logs | Issued token, client secret, subject |
| APM/tracing | Auto-instrumented HTTP spans | Headers, URL, body, exception |
| Metrics | Labels/tags | Token, sub, email, unbounded IDs |
| SIEM/data lake | Ingested log events | Mọi raw secret từ upstream |
| Support tooling | Attachments, exports, screenshots | Token and personal data |
| Backup/archive | Snapshots, replicas, object storage | Historical copies of leaked secrets |

**Redaction phải xảy ra trước khi dữ liệu rời trust boundary của ứng dụng.** Một SIEM filter có thể giảm hiển thị nhưng không xóa bản raw đã được gửi từ source, collector hoặc backup.

## 7. Logging policy: allowlist trước, redaction sau

Một policy an toàn nên bắt đầu từ câu hỏi **“trường nào thực sự cần để vận hành?”** rồi chỉ cho phép những trường đã được duyệt. Không nên log mọi thứ rồi hy vọng một regex tìm ra mọi secret.

### Allowlist cho request event

| Trường | Có thể log? | Điều kiện |
|---|---|---|
| Event name | Có | Enum/constant do ứng dụng định nghĩa |
| Timestamp | Có | Đồng bộ clock; không chứa token |
| Internal request ID | Có | Random, bounded, không mang user input |
| Trace ID | Có | Theo policy tracing; không dùng làm metric label |
| Route template | Có | Ví dụ GET /api/orders/{id}, không raw query |
| HTTP method | Có | Enum/allowlist |
| Status code | Có | Số nguyên |
| Duration | Có | Milliseconds/seconds, không credential |
| Auth scheme | Có | Bearer/mTLS/DPoP theo enum |
| Token present | Có | Boolean; không log value |
| Trust path | Có | jwt_legacy/opaque theo server config |
| Auth outcome | Có | Enum bounded: active/inactive/unknown_timeout/caller_error |
| AS profile ID | Có điều kiện | Logical ID bounded, không endpoint URL hoặc secret |
| Client ID | Có điều kiện | Approved ID; xem classification/retention |
| Subject | Hạn chế | Không log raw PII; chỉ audit store được bảo vệ nếu thật sự cần |
| Scope | Hạn chế | Có thể tiết lộ quyền; dùng enum/categorical summary đã duyệt |
| Tenant ID | Hạn chế | Tránh log/label raw tenant ID; pseudonymize nếu cần và có policy |
| Token fingerprint | Mặc định không | Chỉ khi use case được duyệt, keyed HMAC, restricted retention |
| Raw Authorization header | **Không** | Không bao giờ |
| Raw token | **Không** | Không bao giờ |
| Request/response body | **Không mặc định** | Không log; nếu business payload cần audit thì schema riêng đã phân loại |
| Exception message tùy ý | **Không** | Có thể chứa URL, header, body hoặc token |
| Full URL/query string | **Không** | Query có thể chứa credentials/PII |

### Nguyên tắc allowlist

1. Chỉ serialize các field đã khai báo trong event schema.
2. Giá trị phải có type/range/length giới hạn.
3. Field mới không tự động xuất hiện trong log.
4. Không dùng object dump, phương thức toString của request, response, Authentication hay principal.
5. Route dùng template, không raw URI hoặc query.
6. User-controlled fields cần normalize/sanitize để ngăn CR/LF log injection.
7. Bounded enums tránh log cardinality và dữ liệu tùy ý.
8. Schema thay đổi cần security review và test redaction.

**Allowlist ngăn rò rỉ tốt hơn denylist** vì token có thể xuất hiện trong field mới, object lồng nhau, exception hoặc URL-encoded form mà regex không nhận diện.

## 8. Ví dụ logging an toàn trong ứng dụng Spring

### Anti-pattern: log header và exception message

```java
// NEVER do this in production.
log.warn("Authentication failed for header={} error={}",
    request.getHeader("Authorization"),
    exception.getMessage());
```

### Safe pattern: chỉ log metadata đã được chọn

```java
private static final Logger log =
    LoggerFactory.getLogger(AuthAuditLogger.class);

void recordDecision(
        String requestId,
        String routeTemplate,
        String authType,
        String outcome,
        boolean tokenPresent,
        long elapsedMillis) {

    log.info(
        "authn_decision requestId={} route={} authType={} outcome={} " +
        "tokenPresent={} elapsedMs={}",
        safeId(requestId),
        safeRoute(routeTemplate),
        safeEnum(authType),
        safeEnum(outcome),
        tokenPresent,
        Math.max(0L, elapsedMillis)
    );
}
```

Đoạn code chỉ minh họa một event logger. Các hàm safeId, safeRoute, safeEnum phải được ứng dụng định nghĩa theo allowlist, giới hạn độ dài và reject/sanitize ký tự điều khiển. Không truyền request, response, Authentication hoặc token vào logger.

### Một event có thể trông như thế này

```json
{
  "event": "authn_decision",
  "request_id": "req-7c3e2a",
  "route": "GET /api/orders/{id}",
  "auth_type": "opaque",
  "outcome": "verified_active",
  "token_present": true,
  "elapsed_ms": 18
}
```

Event này hỗ trợ điều tra latency và kết quả xác thực mà không lưu credential hoặc claims cá nhân.

### Đo thời gian

Dùng monotonic clock như System.nanoTime() để đo elapsed duration; không trừ wall-clock timestamps nếu NTP/time adjustment có thể làm sai khoảng thời gian. Ghi duration dạng số và unit rõ.

## 9. Redaction tại nguồn: các field và protocol cần bảo vệ

### HTTP headers

Mặc định không log value của:

- Authorization
- Proxy-Authorization
- Cookie
- Set-Cookie
- X-Api-Key và custom API-key headers
- Các custom headers mang assertion, bearer credential hoặc session secret

Nếu cần xác nhận header có mặt, chỉ log boolean hoặc enum scheme; không log substring, prefix hay suffix của credential.

### URL/query parameters

Không truyền bearer token trong URI query. Nếu hệ thống legacy buộc có query parameter, redaction phải xử lý trước khi access log, trace, WAF event và proxy export ghi request target.

Tên field thường gặp cần bảo vệ:

- access_token, token, refresh_token, id_token
- code, authorization_code
- client_secret, client_assertion, assertion
- api_key, key, password, otp, session

Không chỉ dựa vào exact lowercase key; HTTP/form/JSON field names có thể khác casing, alias hoặc nested structure. **Thiết kế đúng là không log query/body đầy đủ**, không phải xây một regex khổng lồ.

### Request/response bodies

- Token endpoint request/response không log body.
- Introspection request body có form field token nên không log body.
- Introspection response có active, sub, scope, aud, client ID, exp và custom metadata; không log toàn JSON.
- Refresh/revocation/token-exchange request/response có credentials/assertions; không log raw body.
- Business payload cần audit phải dùng schema audit riêng, bỏ fields không cần thiết và phân loại PII.

### Redaction ở nhiều lớp

1. **Application source:** allowlist event schema, không serialize credential objects.
2. **HTTP client:** tắt wiretap/body logging; scrub headers ở instrumentation nếu cần.
3. **Gateway/proxy/WAF:** không ghi Authorization/Cookie/body; bỏ query secrets khỏi request target logs.
4. **Service mesh:** không capture auth headers/payload; kiểm access-log format.
5. **APM/tracing:** disable capture sensitive headers/body; sanitize attributes và exception.
6. **Collector:** defense-in-depth redaction trước fan-out.
7. **SIEM/data lake:** policy/access/retention và alert phát hiện canary.
8. **Backup/export:** bảo vệ bản sao; redaction muộn không sửa được bản raw đã lưu.

## 10. Vì sao regex redact không đủ?

Regex có thể là defense-in-depth nhưng không phải lớp bảo vệ chính:

- Opaque token có thể không khớp pattern JWT hoặc prefix quen thuộc.
- Token có thể URL-encoded, form-encoded, JSON-escaped, Base64 hoặc nằm trong exception.
- Header có nhiều casing/alias và custom schemes.
- Framework có thể dump object bằng phương thức toString không theo format dự đoán.
- Stack trace có thể chứa nested exception message hoặc request URI.
- Token có thể xuất hiện trong query, response, retry diagnostics, event attributes.
- Regex có thể che nhầm dữ liệu hợp lệ hoặc bỏ sót token mới.

**Ưu tiên không tạo log chứa credential.** Redaction filter ở collector/proxy chỉ là lớp thứ hai. Kiểm thử phải chứng minh raw secret không được phát ra ngay từ source logger.

### Redact hay drop?

- Nếu event không cần body/header để vận hành, **drop field**.
- Nếu cần biết auth header tồn tại, ghi boolean.
- Nếu cần protocol diagnosis, ghi HTTP status, safe error category và latency.
- Nếu cần correlation, dùng request ID hoặc AS-issued audit reference.
- Nếu một diagnostic payload không thể bảo đảm redaction, không export payload đó.

## 11. Token fingerprint: khi nào cần và vì sao phải cẩn trọng?

Một số hệ thống muốn biết nhiều request có dùng cùng token hay không mà không lưu raw token. Có thể cân nhắc **keyed HMAC fingerprint**:

\[
F = \operatorname{HMAC\_SHA256}(K_{\text{log}}, T)
\]

Trong đó T là raw token, K_log là secret key riêng cho mục đích correlation. Fingerprint không dùng để authenticate request.

### Ưu tiên theo thứ tự

1. Internal request ID cho từng request.
2. AS-issued token record/reference ID nếu contract cho phép và không phải credential.
3. Correlation ID có scope/retention ngắn.
4. Keyed HMAC fingerprint chỉ khi có use case đã duyệt.

### Nếu thực sự cần HMAC fingerprint

- HMAC key tách biệt token storage, encryption, signing keys và client secrets.
- Không dùng plain SHA-256 của raw token như mặc định; keyed HMAC giảm khả năng offline correlation/dictionary testing nếu token entropy thấp hoặc format predictable.
- Rotate HMAC key; định nghĩa cách xử lý fingerprints giữa key versions.
- Truncate có kiểm soát theo collision/risk analysis; không tùy tiện chọn quá ngắn.
- Chỉ lưu trong restricted security audit logs, không metric labels.
- Giới hạn retention và quyền truy cập; fingerprint vẫn là pseudonymous/correlatable data.
- Không cho API dùng fingerprint để xác thực, revoke hay lookup token tùy tiện.
- Không log cả fingerprint lẫn raw token “để đối chiếu”.

**Thông thường, không cần fingerprint token.** Request ID + AS audit event ID đủ cho đa số điều tra mà không tạo định danh ổn định theo credential.

## 12. Structured logging và log injection

Structured logging JSON giúp kiểm soát schema nhưng không tự động an toàn. Một field do caller kiểm soát có thể chèn newline, escape sequences, huge string hoặc dữ liệu nhạy cảm.

### Quy tắc

- Event name và outcome dùng enum do server định nghĩa.
- Route dùng template đã resolve, không raw path/query.
- Request/correlation ID có format và max length rõ.
- Không dùng untrusted header làm logger field trực tiếp.
- Sanitize CR, LF, tab, control chars và Unicode confusables theo policy.
- Giới hạn field size và event size.
- Không log object graph, exception arbitrary message hoặc HTTP exchange object.
- Không ghi credential vào MDC/baggage; MDC thường được kế thừa qua thread/task và tự động export.
- Không đưa subject/email/tenant vào metric labels.
- Test CRLF/log forging và oversized input.


## 13. Introspection HTTP client: không log form token hoặc credential của RS

Trong opaque-token architecture, RS gọi AS qua RFC 7662. Request thường mang token ở form body và RS caller authentication ở header. Đây là nơi dễ rò rỉ nhất khi bật HTTP debug.

```http
POST /oauth2/introspect
Authorization: Basic <resource-server-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>
```

### Không làm

- Log request object bằng toString.
- Log body publisher/form map.
- Log Authorization/Basic header.
- Bật wiretap để dump raw bytes.
- Log toàn bộ AS response JSON.
- Ghi request/response vào retry diagnostics.
- Log raw exception từ HTTP transport nếu exception giữ request/response.

### Nên làm

- Chỉ log AS logical profile ID, attempt number, status class, elapsed time và safe outcome.
- Không log token form parameter.
- Không log Basic/mTLS/private_key_jwt credential.
- Tắt body/header wire logging ở production.
- Nếu cần debug protocol, dùng synthetic token trong test environment.
- Ghi lỗi theo typed category: connect_timeout, read_timeout, caller_auth_error, rate_limited, server_error, malformed_response.
- Không dùng exception message làm metric label hoặc log field.
- Đặt overall deadline và retry count bounded; telemetry không chứa request payload.

### Pseudocode safe instrumentation

```java
long started = System.nanoTime();
try {
    IntrospectionResult result = introspector.introspect(token);

    safeLog.info(
        "introspection_complete profile={} outcome={} durationMs={}",
        "orders-as",
        result.active() ? "active" : "inactive",
        elapsedMillis(started)
    );

    return result;
} catch (IntrospectionDependencyException ex) {
    safeLog.warn(
        "introspection_failed profile={} errorType={} durationMs={}",
        "orders-as",
        safeErrorCode(ex),
        elapsedMillis(started)
    );
    throw ex;
}
```

Đây là pseudocode về **logging boundary**, không phải một implementation đầy đủ của introspector. Hàm safeErrorCode chỉ trả enum do ứng dụng định nghĩa, không lấy ex.getMessage(), request body, headers hoặc nested HTTP response. Nếu cần stack trace, dùng wrapper đã loại bỏ credential-bearing objects và kiểm bằng canary tests.

## 14. Spring Security: logging Authentication mà không lộ token

Một Authentication object có thể chứa principal, authorities và credential. Không dump toàn object.

### Anti-pattern

```java
// ANTI-PATTERN: toString() may include credentials or sensitive principal data.
log.debug("Authentication={}", authentication);
```

### Safe pattern

```java
void logAuthenticationOutcome(
        String requestId,
        String route,
        Authentication authentication,
        String outcome) {

    String authType = authentication == null
        ? "anonymous"
        : authentication.getClass().getSimpleName();

    int authorityCount = authentication == null
        ? 0
        : authentication.getAuthorities().size();

    log.info(
        "authn_result requestId={} route={} authType={} " +
        "authorityCount={} outcome={}",
        safeId(requestId),
        safeRoute(route),
        safeEnum(authType),
        authorityCount,
        safeEnum(outcome)
    );
}
```

Không log getCredentials(), bearer token, principal object, toàn bộ authorities nếu chúng chứa custom/tenant data nhạy cảm, hoặc toàn bộ details. Authority count thường đủ cho metric vận hành; audit chi tiết cần một schema riêng, access-controlled và được duyệt.

### Authentication failure

```java
catch (AuthenticationException ex) {
    log.warn(
        "authentication_rejected requestId={} errorType={}",
        safeId(requestId),
        ex.getClass().getSimpleName()
    );
    throw ex;
}
```

Không nối ex.getMessage() hoặc serialize exception. Nếu cần phân biệt invalid token, AS timeout và caller credential error, map exception types thành bounded safe outcome codes tại adapter boundary.

## 15. Spring Boot và logging configuration

Không có một cấu hình redaction duy nhất phù hợp mọi logging stack. Hãy kiểm source logger, encoder, appenders, HTTP instrumentation, collector và exporter.

### Nguyên tắc cấu hình

- Production log level không bật raw HTTP wire logging.
- Không bật request/response body logging cho token endpoint/introspection.
- Không capture Authorization, Proxy-Authorization, Cookie, Set-Cookie hoặc client-secret headers trong APM.
- Không capture form body của token/introspection/revocation endpoint.
- Không đưa raw URI/query vào access log nếu query có thể chứa sensitive fields.
- Tắt diagnostic dump của OAuth token response.
- Không để exception handler trả/ghi raw AS response.
- Chỉ cho phép fields đã được security review trong structured JSON encoder.
- Không giả định log level org.springframework.security DEBUG luôn lộ token hoặc luôn an toàn; hành vi tùy version, component và custom logger. Không bật DEBUG production-wide khi chưa kiểm output.

### Ví dụ policy trong YAML (không phải config hoàn chỉnh)

```yaml
logging:
  level:
    root: INFO
    org.springframework.security: INFO
    # Do not enable HTTP wire/body logging in production.
```

Đây chỉ là log-level example. **Đặt root INFO không tự redacts token** nếu một custom logger vẫn ghi Authorization header hoặc HTTP body. Redaction phải được thực hiện ở code và instrumentation.

### Review mọi dependency upgrade

Sau khi nâng Spring Boot, Spring Security, HTTP client, tracing agent hoặc logging encoder:

- Kiểm xem auto-instrumentation có bắt đầu capture headers/body mới không.
- Kiểm exception class/message có đổi và chứa request details không.
- Chạy synthetic credential canary.
- Kiểm output thật từ app, proxy, trace exporter và collector.
- Không coi config cũ là bằng chứng redaction vẫn hoạt động.

## 16. Gateway, reverse proxy và service mesh

Application logger có thể an toàn nhưng gateway vẫn ghi full request line hoặc headers. Kiểm **mọi hop** trước khi traffic tới RS.

### Access log nên chứa

- Timestamp, route template, method, status, duration.
- Upstream service/profile đã được allowlist.
- Internal request/correlation ID.
- Safe auth outcome nếu gateway thực sự xác minh token.
- Bounded client/network class theo policy.

### Không ghi

- Authorization, Proxy-Authorization, Cookie, Set-Cookie.
- Request/response body của token, introspection, refresh, revocation endpoints.
- Full query string khi có thể chứa token.
- Custom identity headers chưa xác thực.
- TLS private key, client secret hoặc mTLS key material.
- Raw WAF payload samples chứa bearer credentials.

### Query string và access log

Nếu access log ghi request target, query parameter có thể lọt vào log. Ưu tiên route/path template hoặc normalized path **không query**. Việc redact tên parameter ở collector chỉ là defense-in-depth; application không nên truyền token qua query ngay từ đầu.

### Service mesh

- Kiểm Envoy access log format, tap, admin dump và tracing config.
- Không capture Authorization header hoặc body.
- Không bật debug proxy toàn cluster trong production.
- Nếu gateway inject identity headers, strip caller-supplied values trước khi set trusted values.
- Bảo vệ hop gateway→RS bằng mTLS/network policy; RS chỉ tin header từ trusted gateway.
- Không dùng header identity để thay introspection nếu chưa có authenticated trust contract.
- Kiểm rolling update vì sidecar config có thể khác giữa pods.

## 17. APM, distributed tracing và OpenTelemetry

Tracing thường tự động instrument HTTP clients/servers. Điều này hữu ích để tìm latency, nhưng span có thể chứa URL, headers, exception attributes và body nếu instrumentation mở rộng.

### Safe span attributes

| Attribute | Ghi nhận? | Điều kiện |
|---|---|---|
| http.request.method | Có | Standard semantic attribute |
| http.response.status_code | Có | Numeric |
| server.route | Có | Route template |
| duration | Có | Numeric |
| auth.scheme | Có điều kiện | Bounded enum |
| auth.outcome | Có | Bounded enum |
| oauth.as_profile | Có điều kiện | Logical profile ID |
| cache.result | Có | hit/miss/expired |
| Authorization header | **Không** | Never capture |
| token form body | **Không** | Never capture |
| sub/email/raw tenant | **Không mặc định** | PII/re-identification risk |
| raw URL query | **Không** | May contain credential |
| exception.message | Hạn chế | Có thể chứa URL/body/token |
| token fingerprint | Mặc định không | Restricted audit only if approved |

### Trace baggage và MDC

Baggage/MDC có thể được propagate qua nhiều thread, service hoặc exporter. Không đặt access token, refresh token, subject/email hay raw tenant context vào baggage để “tiện debug”. Baggage không phải secret store.

### Sampling không phải redaction

Sampling giảm số spans được lưu, nhưng span được giữ vẫn có thể chứa credential. **Sanitize trước khi span được export**, không dựa vào xác suất sampling để bảo vệ token.

## 18. Metrics: không dùng token làm label

Metrics có đặc điểm retention dài, query rộng và cardinality cao. Không gắn raw token hoặc stable token fingerprint vào labels.

### Metric labels an toàn hơn

- rs profile: orders-api, billing-api.
- as profile: main-as, partner-as (bounded config IDs).
- outcome: active, inactive, unknown_timeout, caller_auth_error, protocol_error.
- cache result: hit, miss, expired.
- auth type: opaque, jwt_legacy.
- timeout stage: pool, connect, tls, read, overall.
- route template: bounded route name.

### Không dùng làm label

- access token/refresh token/ID token.
- sub, email, phone, username.
- raw tenant ID nếu số lượng không bounded.
- request ID, trace ID, session ID.
- full URL, query, exception message.
- HMAC token fingerprint.

Một label tưởng “ẩn danh” vẫn có thể link một người/token qua thời gian. Dùng **Counter/Timer outcome enums** và histogram latency thay vì identity labels.

### Metric ví dụ

```text
oauth_introspection_attempts_total{
  rs="orders-api",
  as_profile="main-as",
  outcome="timeout"
}

oauth_authentication_decisions_total{
  rs="orders-api",
  auth_type="opaque",
  outcome="verified_inactive"
}

oauth_introspection_duration_seconds_bucket{
  rs="orders-api",
  as_profile="main-as",
  le="0.25"
}
```

Các metric names trên là ví dụ custom instrumentation, không khẳng định Spring Security tự tạo chúng. Metric giúp biết dependency behavior mà không cần log token value.


## 19. Error response và audit event: không phản chiếu credential

Một số API trả lỗi xác thực và log error body. Cả hai phải giữ thông tin đủ cho client/operations mà không phản chiếu token.

### Response contract

| Tình huống | Public response | Log/audit outcome |
|---|---|---|
| Missing Bearer token | 401/challenge theo contract | missing_credential |
| Verified inactive/expired token | 401, challenge an toàn | verified_inactive |
| Valid token, insufficient scope | 403/challenge theo RFC 6750 và policy | insufficient_scope |
| Wrong audience/issuer | Deny theo API contract, thông điệp không tiết lộ trust internals | resource_policy_denied |
| AS introspection timeout | Dependency unknown; map theo contract, có thể 503 | unknown_timeout |
| AS HTTP 401 do RS credential sai | Public error an toàn, không đổ lỗi user token | introspection_caller_auth_error |
| AS 429/5xx | Dependency/rate-limit failure theo contract | as_throttled/as_server_error |
| Malformed introspection response | Dependency protocol error | introspection_protocol_error |

Không echo:

- Raw Bearer token hoặc một phần token.
- Introspection form body/response JSON.
- RS client ID + secret pair nếu policy phân loại nhạy cảm.
- Internal AS URL/host/region nếu không cần public.
- Stack trace, Java exception message hoặc HTTP client diagnostics.
- Subject/email/tenant/resource details không cần cho caller.

### WWW-Authenticate

Challenge có thể mang scheme và error code phù hợp, ví dụ invalid_token hoặc insufficient_scope theo RFC 6750. Không đưa raw token vào error description, realm tùy tiện có thông tin nội bộ, hoặc toàn bộ AS response. Không biến AS timeout thành invalid_token nếu chưa có bằng chứng token inactive; client có thể logout/refresh sai cách.

### Audit khác debug log

Security audit có thể cần ghi **ai (principal reference), làm gì, với resource nào, kết quả nào, khi nào**. Nhưng audit event vẫn không cần raw token. Dùng identity reference/pseudonym được phê duyệt, resource classification, decision code, request ID và protected audit storage.

## 20. Log storage, access control và retention

Ngay cả log đã redacted vẫn có thể chứa PII, security posture, internal service names và behavioral data. Cần bảo vệ log platform như một hệ thống dữ liệu quan trọng.

### Access control

- Least privilege theo nhóm vận hành/security/support.
- Tách production log access khỏi developer/test access.
- MFA/SSO và audit việc truy cập log.
- Hạn chế export/download và chia sẻ link public.
- Tách tenant/customer access theo policy nếu log multi-tenant.
- Dùng break-glass access có lý do, approval và audit.
- Vendor/APM access phải có contract, scope, region và retention review.
- Service accounts/automation chỉ đọc index/fields cần thiết.

### Encryption và data lifecycle

- TLS khi gửi log tới collector/remote storage.
- Encryption at rest và quản lý key riêng.
- Retention theo mục đích: operational logs, security audit, incident evidence có thời hạn khác nhau.
- Deletion/expiry áp dụng cả replicas, index snapshots và backups theo khả năng platform.
- Không giữ raw token trong archive “để forensic”; forensic dùng metadata đã redacted và evidence reference.
- Data residency/cross-region replication cần được duyệt.
- Log pipeline có thể chứa dữ liệu nhạy cảm; áp dụng classification tương ứng.

### Log access cũng là quyền bảo mật

Một operator đọc được log không có nghĩa họ được phép impersonate người dùng. **Không để log trở thành đường cấp quyền thứ hai**. Nếu token lọt vào log, phải coi người có quyền đọc log có khả năng đã sở hữu credential đó.

## 21. Retention: log thường sống lâu hơn token

Giả sử access token hết hạn sau 10 phút, nhưng log retention là 30 ngày và backup giữ 90 ngày. Token có thể không replay được sau expiry, nhưng log vẫn có thể lộ:

- Subject, client, tenant, scope, audience, thời gian hoạt động.
- Refresh token có thể sống lâu hơn access token.
- Client secrets/private key có thể còn giá trị sau token expiry.
- Session cookies có thể vẫn active nếu session chưa bị revoke.
- Credential bị lộ khi còn hiệu lực có thể đã bị sử dụng trước khi hết hạn.

### Quy tắc

1. Không dựa vào token expiration để cho phép log raw token.
2. Không giữ secret trong logs rồi hy vọng retention ngắn.
3. Nếu phát hiện leak, kiểm cả backup, replica, archive, exports và vendor copies.
4. Có quy trình purge/expire theo data governance và incident policy.
5. Log redaction phải xảy ra **trước fan-out** để mọi downstream copies đều sạch.
6. Nếu purge không thể bảo đảm, coi dữ liệu lịch sử là compromised exposure và đánh giá credential rotation/revocation.

## 22. Kiểm thử redaction: synthetic canary xuyên suốt pipeline

Không đủ khi unit test chỉ kiểm logger method. Token có thể rò ở proxy, HTTP client, APM agent hoặc collector.

### Canary test

Tạo synthetic marker rõ ràng, ví dụ:

```text
ACCESS_CANARY_45_ANTI_PATTERN_X9
REFRESH_CANARY_45_ANTI_PATTERN_Y7
CLIENT_SECRET_CANARY_45_ANTI_PATTERN_Z3
COOKIE_CANARY_45_ANTI_PATTERN_C4
```

Chỉ dùng trong test environment. Cho marker đi qua các flow:

1. Client gửi Bearer tới protected API.
2. RS gửi synthetic token tới AS introspection stub.
3. Client gọi token endpoint/refresh trong test AS.
4. Gateway/proxy/WAF access logging.
5. Spring Security filter và application error handler.
6. HTTP client timeout/401/429/5xx và retry path.
7. Distributed tracing/APM instrumentation.
8. Metrics exporter và logs collector.
9. Error report/crash report nếu có.
10. Support/debug export test.

Sau khi pipeline ingest xong, scan toàn bộ output bằng canary string. **Không tìm thấy canary raw** ở bất kỳ log/trace/metric/response/ticket artifact nào là điều kiện bắt buộc. Đồng thời kiểm các safe fields vẫn có đủ thông tin vận hành.

### Unit test logger

Có thể dùng test appender/captured output để xác minh:

- Không có raw Authorization header.
- Không có synthetic access/refresh/client secret.
- Không có request/response form body.
- Exception message không chứa token.
- Event JSON chỉ có allowlisted fields.
- CRLF input không tạo event giả.
- Field length/cardinality bounded.

### Integration test

Unit tests không chứng minh proxy/APM đã redacted. Cần gửi request synthetic qua **toàn bộ route thật của test environment** và kiểm các sink đã bật. Đặt alert nếu canary xuất hiện trong log/trace/metric. Không dùng credential thật để test scanner.

## 23. Quy trình incident khi token đã bị log

Nếu phát hiện raw token trong logs, hãy coi đó là **credential exposure** cho tới khi chứng minh được mức độ thấp hơn. Không copy token vào ticket để chia sẻ incident.

### Bước 1 — Contain source

- Xác định service, route, logger, proxy, HTTP client hoặc APM source đã ghi token.
- Tắt/bỏ field/body capture tại source.
- Deploy redaction/allowlist fix.
- Nếu log pipeline vẫn ingest raw, cô lập index/stream hoặc hạn chế truy cập ngay.
- Dừng export/sync sang vendor hoặc archive nếu có thể làm an toàn.

### Bước 2 — Xác định credential class và scope

- Access token, refresh token, ID token, authorization code, cookie, client secret hay private key?
- AS/issuer, client/resource profile và environment nào?
- Token lifetime, expiry, scope, audience, tenant và sender binding.
- Có thể replay từ log reader/network/APM vendor không?
- Có bao nhiêu copies: app, proxy, collector, SIEM, backup, support exports?
- Ai và service account nào có quyền đọc các sinks đó?

**Không cần lưu raw token trong incident report.** Dùng internal incident reference, AS token record ID hoặc protected correlation mechanism nếu có.

### Bước 3 — Revoke/rotate

- Access token: revoke token hoặc token family nếu AS hỗ trợ; invalidate caches theo policy.
- Refresh token: revoke refresh token/family, rotate và kiểm reuse.
- Authorization code: đảm bảo đã dùng/hết hạn; revoke liên quan nếu AS hỗ trợ.
- Client secret: rotate credential và rollout RS/client registrations.
- Private/signing key: thực hiện key compromise procedure, rotate trust và xem xét signed artifacts.
- Session cookie: invalidate session/session family.
- OIDC ID token: xử lý RP session/account state theo OIDC/application incident policy; không giả nó là access token.

### Bước 4 — Điều tra misuse

- Review AS token usage/audit events trong khoảng leak.
- Review RS access logs đã redacted, resource access và unusual client/network pattern.
- Xác định token có được sử dụng ngoài expected caller/resource/region không.
- Kiểm downstream tokens có được exchange/forward từ credential lộ không.
- Review refresh activity, token family rotation và new sessions.
- Preserve evidence đã redacted; giới hạn người truy cập incident evidence.

### Bước 5 — Contain historical copies

- Xác định retention/replication của logs, APM, SIEM, backups và vendor.
- Xóa/expire raw fields nếu platform hỗ trợ và policy cho phép.
- Nếu không thể xóa backup immutable, ghi rõ exposure window, access controls và expiry.
- Yêu cầu vendor purge theo contract khi phù hợp.
- Không tạo thêm bản copy bằng screenshot, email, spreadsheet hoặc ticket attachment.

### Bước 6 — Verify and close

- Canary test xác nhận source và downstream sinks đã sạch.
- Confirm revoke/rotation có hiệu lực trên mọi RS/regions.
- Confirm stale cache và token exchange descendants được xử lý.
- Confirm không còn log raw token trong retry/exception/debug path.
- Ghi timeline, scope, impact, containment, remediation và owner.
- Thêm regression test, alert và review checklist.

**Không kết luận incident đóng chỉ vì token hiện tại đã hết hạn.** Phải đánh giá credential copies, refresh/session descendants, access trong exposure window và secret types khác.

## 24. Case study A — Opaque token lộ trong AS introspection debug log

**Bối cảnh giả định:** RS bật DEBUG cho HTTP client để điều tra latency. Request body form của RFC 7662 được ghi vào log collector:

```text
POST /oauth2/introspect
Authorization: Basic [REDACTED]
token=opaque-access-token-value
```

### Hậu quả

- Opaque token không chứa claims đọc được, nhưng vẫn có thể replay như Bearer.
- Log được ship tới SIEM và APM.
- Nhóm support có quyền đọc index rộng hơn quyền introspection của RS.
- Token vẫn active trong một phần exposure window.
- Log retention dài hơn token lifetime.

### Cách xử lý

1. Tắt body/wire logging tại HTTP client source.
2. Revoke synthetic/affected token hoặc family theo AS capabilities.
3. Review token use trong exposure window.
4. Hạn chế và purge copies theo incident/data policy.
5. Thêm canary vào introspection stub test.
6. Thêm kiểm tra upgrade HTTP client/tracing config.

**Bài học:** Opaque chỉ ẩn nội dung token, không bảo vệ quyền sử dụng khi token bị lộ.


## 25. Case study B — JWT access token lộ trong gateway access log

**Bối cảnh giả định:** Gateway access log lưu full request line và Authorization header. JWT được ghi nguyên chuỗi; payload có subject, audience, scope và custom tenant claim.

### Rủi ro kép

1. Token là Bearer credential có thể replay.
2. Claims có thể được Base64URL-decode, làm lộ dữ liệu và cấu trúc quyền.
3. Log copies được gửi tới SIEM, data lake và external APM.
4. Một team support tải export để debug, tạo thêm bản copy.
5. JWT expiry ngắn không loại bỏ nguy cơ replay trước expiry hoặc lộ dữ liệu claims lịch sử.

### Cách sửa

- Gateway access log chỉ ghi route template, status, latency và request ID.
- Không log Authorization/Cookie hoặc full query.
- Redact tại proxy trước collector/fan-out.
- Tắt request capture ở WAF/APM cho auth headers.
- Review mọi copies đã xuất và revoke affected JWT nếu có thể.
- Giữ signature/issuer/audience/expiry checks; không chuyển sang opaque chỉ để che payload.
- Canary test một JWT synthetic có marker claims và token string.

**Bài học:** Chuyển sang opaque không thay thế logging hygiene; cả hai token types đều phải được bảo vệ.

## 26. Case study C — Exception message vô tình chứa form body

**Bối cảnh giả định:** HTTP client nhận AS 500. Exception message chứa request URI, form fields và response snippet. Catch block log toàn exception:

```java
// ANTI-PATTERN: transport exception may retain request/response details.
catch (Exception ex) {
    log.error("Introspection failed", ex);
}
```

### Vì sao dễ bỏ sót?

- Developer không trực tiếp gọi logger với token.
- Token nằm sâu trong nested exception/cause.
- Logback encoder in stack trace và exception message.
- APM thu exception event song song.
- Retry wrapper tạo thêm event copies.

### Cách sửa

- Dùng typed adapter exception với safe error code, không giữ raw request/body trong message.
- Log exception class/category và request ID.
- Chỉ log stack trace nếu exception type đã được kiểm không chứa credentials; nếu không, sanitize wrapper hoặc không export stack trace.
- Redact tại HTTP client instrumentation và APM exception capture.
- Test cả exception message, cause chain, stack trace và retry path bằng canary.

**Bài học:** Không cần trực tiếp log token để token lọt vào logs; một exception có thể làm điều đó thay bạn.

## 27. Case study D — Token fingerprint thành metric label

**Bối cảnh giả định:** Đội vận hành không muốn log raw token nên hash token rồi gắn hash vào Prometheus label để theo dõi từng token.

### Vấn đề

- Một label gần như unique mỗi token làm cardinality tăng mạnh.
- Stable hash tạo khả năng correlate cùng token giữa services/time.
- Nếu token entropy thấp hoặc format predictable, plain hash có thể hỗ trợ dictionary testing.
- Metrics được query rộng và retention dài.
- Fingerprint không phải credential thay thế, nhưng vẫn là dữ liệu có thể link.

### Cách sửa

- Xóa fingerprint khỏi metric labels.
- Dùng bounded outcome, AS/RS profile, cache result, route template.
- Dùng request ID cho từng request.
- Nếu thật sự cần correlate token, đánh giá keyed HMAC trong restricted audit stream với key rotation/retention/access controls.
- Không bao giờ dùng fingerprint làm token authentication/revocation API.
- Thêm cardinality budget test và schema allowlist.

**Bài học:** “Hash token” không tự biến dữ liệu thành vô hại; metrics không phải nơi theo dõi identity của từng credential.

## 28. Case study E — Refresh token trong support ticket

**Bối cảnh giả định:** Client gặp lỗi refresh. Nhân viên support yêu cầu người dùng gửi request/response dump; dump chứa refresh token và client details. Ticket được chia sẻ cho nhiều nhóm và vendor.

### Hậu quả

- Refresh token có thể đổi lấy access token mới và kéo dài compromise.
- Ticket attachment có retention và access scope khác hệ thống auth.
- Người dùng có thể gửi lại nhiều lần trong thread/email.
- Revoking một access token hiện tại chưa chắc vô hiệu refresh token family.

### Cách sửa

- Hướng dẫn support thu thập request ID, client app version, timestamp, HTTP status và safe error code.
- Không yêu cầu token dump, HAR có Authorization header hoặc screenshot chứa credentials.
- Nếu đã nhận, hạn chế ticket access, remove attachment theo policy và xử lý credential exposure.
- Revoke refresh token/family, đánh giá sessions/access tokens descendants.
- Cung cấp diagnostic mode tạo sanitized report tự động.
- Thêm support playbook và form validation ngăn upload credential artifacts.

**Bài học:** Quy trình support cũng thuộc security boundary. Người dùng không nên phải chia sẻ token để nhận trợ giúp.

## 29. Threat model cho logging token

| Mối đe dọa | Đường rò rỉ | Hậu quả | Kiểm soát |
|---|---|---|---|
| Bearer replay | Raw access token trong log | Truy cập API trái phép | Source allowlist, no raw token, revoke |
| Refresh takeover | Refresh token trong support dump | Mint access token mới | Redaction, family revoke/rotation |
| JWT claims disclosure | JWT payload trong trace | Lộ sub/aud/scope/tenant | Không log token, minimize claims |
| ID token privacy leak | ID token trong crash report | Lộ authentication claims | Secure client logging, no token dump |
| Authorization code theft | Code trong query/access log | Redeem code trong window | Không log query, PKCE/client binding |
| Session hijack | Cookie/Set-Cookie logs | Chiếm phiên | Header redaction |
| Client impersonation | Basic/client secret trong wiretap | AS client impersonation | Disable wire logs, secret rotation |
| Signing key compromise | Private key trong dump/log | Forged tokens/assertions | Key custody, no key export/log |
| Exception propagation | Nested exception message | Token leak ngoài ý muốn | Safe typed errors, canary tests |
| APM auto-capture | HTTP headers/body spans | Vendor/log access compromise | Attribute/header/body allowlist |
| Proxy request-target leak | Query string logging | Token/PII exposure | Route template/no query |
| Metric cardinality abuse | Token/user labels | DoS và identity correlation | Bounded labels |
| Log injection | CRLF/untrusted fields | Forged audit records | Sanitize/length limits |
| Over-retention | Backup/archive copies | Exposure kéo dài | Retention/purge lifecycle |
| Excessive log access | Broad SIEM permissions | Insider misuse | RBAC, MFA, access audit |
| Vendor copy | APM/export integrations | Third-party exposure | Contract, scope, retention, deletion |
| Redaction after fan-out | Raw event đã replicate | Không thể xóa mọi bản sao | Redact at source |
| False confidence in hash | Raw token hash as label | Correlation/cardinality leak | HMAC restricted or no fingerprint |
| Debug-mode regression | Verbose HTTP logging after upgrade | Credential dump | Config review + canary CI |
| Incident ticket sharing | Token in chat/email/attachment | Wider blast radius | Support playbook, no credential requests |

## 30. Policy logging an toàn cho OAuth services

Một policy có thể được chuẩn hóa thành các điều khoản:

1. **Credential prohibition:** Không ghi raw access/refresh/ID token, authorization code, session cookie, client secret, private key, API key, password hoặc proof.
2. **Header allowlist:** Authorization, Proxy-Authorization, Cookie, Set-Cookie và custom secret headers không được capture.
3. **Body prohibition:** Không log token endpoint, introspection, refresh, revocation, token exchange bodies/responses.
4. **URL policy:** Không truyền bearer token qua query; access logs không ghi query raw.
5. **Structured event allowlist:** Chỉ event schema đã duyệt, typed fields và bounded values.
6. **Exception policy:** Không log arbitrary exception messages/HTTP objects có thể chứa request data.
7. **Tracing policy:** Không export credential-bearing headers/body/baggage/attributes.
8. **Metrics policy:** Không dùng token, fingerprint, subject, email hoặc unbounded tenant/request IDs làm labels.
9. **Correlation policy:** Ưu tiên request ID và AS audit reference; HMAC fingerprint chỉ theo approval.
10. **Redaction order:** Sanitize ở source trước khi collector/fan-out; downstream filter là defense-in-depth.
11. **Storage policy:** Least privilege, encryption, retention, deletion, backup/vendor review.
12. **Incident policy:** Credential leak triggers containment, revoke/rotate, misuse analysis và copy inventory.
13. **Testing policy:** Synthetic canary scan cho logs/traces/metrics/responses và dependency upgrades.
14. **Change control:** Bất kỳ bật DEBUG, wiretap, request capture hoặc schema mới đều cần review.

## 31. Checklist production

### Application và Spring Security

- [ ] Không log Authorization header hoặc token value.
- [ ] Không dump Authentication, principal, credentials hoặc security context.
- [ ] Không log raw exception message từ introspector/HTTP client.
- [ ] Không log token endpoint/introspection request hoặc response body.
- [ ] HTTP client wiretap/body logging tắt ở production.
- [ ] Spring Security DEBUG không bật production-wide nếu chưa kiểm output.
- [ ] Error handler không echo token/AS response/secret.
- [ ] Event schema dùng allowlist, enum và bounded fields.
- [ ] MDC/baggage không chứa token, subject/email hoặc raw tenant.
- [ ] Không dùng object toString để serialize request/response.

### Gateway, proxy, mesh và APM

- [ ] Authorization/Proxy-Authorization/Cookie/Set-Cookie được loại khỏi access logs.
- [ ] Request target không ghi query raw khi có sensitive parameters.
- [ ] WAF không lưu raw body sample có credentials.
- [ ] Service mesh tap/admin dump/debug capture được kiểm soát.
- [ ] APM không capture auth headers/token bodies.
- [ ] Exception spans không export raw request/response.
- [ ] Trace sampling không được coi là redaction.
- [ ] Identity headers do gateway inject được strip/overwrite caller values.
- [ ] Redaction xảy ra trước collector/fan-out.
- [ ] Dependency upgrades chạy canary scan.

### Metrics và audit

- [ ] Metric labels không chứa token/fingerprint/sub/email/request ID.
- [ ] Labels dùng bounded AS/RS/outcome/route/cache/timeout enums.
- [ ] Không dùng token fingerprint như authentication/revocation key.
- [ ] Security audit ghi decision/reference cần thiết, không raw token.
- [ ] Audit subject reference được phân loại và giới hạn quyền/retention.
- [ ] Log injection và oversized fields có tests.
- [ ] Structured logging schema có owner/version và review.

### Storage, access và retention

- [ ] Log access theo least privilege, SSO/MFA và audit.
- [ ] Production log access tách khỏi dev/test access.
- [ ] Export/download/share controls được áp dụng.
- [ ] TLS in transit và encryption at rest được bật.
- [ ] Retention được định nghĩa theo data classification.
- [ ] Backup/replica/archive/vendor copies nằm trong deletion/incident plan.
- [ ] Break-glass access có approval và audit.
- [ ] Vendor/APM scope, region, retention và purge được review.

### Testing và incident readiness

- [ ] Synthetic access/refresh/client-secret/cookie canaries không xuất hiện trong bất kỳ sink nào.
- [ ] Unit tests capture application logs.
- [ ] Integration tests đi qua app, gateway, AS stub, APM và collector.
- [ ] Exception/cause/stack trace/retry paths được scan.
- [ ] URL-encoded/form/JSON/header casing được kiểm.
- [ ] Có incident runbook cho token leak.
- [ ] Có quy trình revoke access/refresh family và rotate client secrets/keys.
- [ ] Có inventory nơi log được replicate/export.
- [ ] Có support playbook không yêu cầu token dump/HAR raw.
- [ ] Regression canary chạy sau framework/agent/config upgrades.

## 32. 30 câu hỏi tự kiểm tra

**1. Vì sao log full access token nguy hiểm?**

Vì bearer token là credential; người lấy được có thể replay tới resource server trong phạm vi quyền và thời gian còn hiệu lực.

**2. Opaque token không decode được có thể log không?**

Không. Opaque token vẫn là bearer credential; không đọc được claims không làm mất khả năng replay.

**3. JWT JWS signature có mã hóa payload không?**

Không. JWS signature bảo vệ integrity/authenticity; payload thường Base64URL-decode được. JWE mới là dạng mã hóa.

**4. Refresh token có cần bảo vệ như access token không?**

Có, thường còn nhạy cảm hơn vì có thể mint access tokens mới theo refresh policy.

**5. ID token có phải access token không?**

Không. OIDC ID token dành cho client/RP authentication contract; access token dành cho resource access.

**6. Những header nào không được log raw?**

Authorization, Proxy-Authorization, Cookie, Set-Cookie và mọi custom header mang API key/session/assertion/secret.

**7. Introspection request có thể chứa token ở đâu?**

Thường ở form field token trong POST body; không log raw form body.

**8. Vì sao AS response cũng không nên log toàn bộ?**

Nó có thể chứa subject, client ID, scope, audience, expiry, tenant và custom metadata nhạy cảm.

**9. Regex redaction có đủ không?**

Không. Token có thể nằm trong encoded body, exception, URL, object dump hoặc field mới. Phòng ngừa bằng allowlist và không log body/header.

**10. Log safe event nên chứa gì?**

Request ID, route template, method, status, duration, auth type, bounded outcome và profile ID đã duyệt.

**11. Có thể log token prefix/suffix để debug không?**

Không mặc định. Partial token vẫn tạo correlation và có thể hỗ trợ reconstruction/dictionary analysis; dùng request ID/AS audit reference.

**12. Token fingerprint HMAC có luôn an toàn không?**

Không. Nó vẫn là pseudonymous correlatable data, cần key riêng, rotation, restricted access, retention và approval.

**13. Có nên dùng plain SHA-256 token làm metric label không?**

Không. Có cardinality và linkability risk; metric labels phải bounded, không identity/token-derived.

**14. Vì sao exception message có thể làm lộ token?**

HTTP client exception có thể giữ request URL, headers, form body hoặc response snippet trong message/cause.

**15. Log stack trace có an toàn không?**

Không mặc định. Stack trace/cause có thể chứa exception message hoặc object data; cần safe exception design và canary test.

**16. APM auto-instrumentation có rủi ro gì?**

Có thể capture Authorization headers, URL query, request/response body, exception và baggage.

**17. Sampling trace có thay redaction không?**

Không. Span được sample vẫn có thể chứa secret; sanitize trước khi export.

**18. Vì sao redaction phải ở source?**

Vì raw data có thể đã được gửi tới collector, SIEM, vendor, replica và backup trước khi downstream filter chạy.

**19. Có thể ghi raw URL trong access log không?**

Không nếu query có thể chứa token/PII; ưu tiên route template hoặc path đã loại query.

**20. Có thể log toàn bộ Authentication object không?**

Không. Object có thể chứa credentials, principal, authorities và details nhạy cảm.

**21. Khi cần xác nhận token có gửi hay không thì log gì?**

Boolean token_present hoặc auth_scheme enum; không log value/prefix/suffix.

**22. Audit event có cần raw token không?**

Không. Dùng request ID, AS audit reference, identity reference đã duyệt, resource classification và decision code.

**23. Log retention ngắn có làm raw token logging chấp nhận được không?**

Không. Credential có thể bị đọc/replay ngay trong exposure window; backups/replicas có thể sống lâu hơn.

**24. Khi phát hiện token đã lọt log, bước đầu là gì?**

Contain source và hạn chế access/egress của sink, sau đó phân loại credential và revoke/rotate theo policy.

**25. Access token leak xử lý khác refresh token leak thế nào?**

Refresh token leak thường yêu cầu revoke token family/rotation và đánh giá access tokens descendants; không chỉ revoke một access token.

**26. Nếu ID token lộ, có nên revoke như access token không?**

Không áp dụng máy móc. Xử lý theo OIDC RP session, account state và incident policy; vẫn phải coi claims là dữ liệu nhạy cảm.

**27. Có nên yêu cầu người dùng gửi HAR chứa Authorization header để support không?**

Không. Yêu cầu request ID, timestamp, app version, status và sanitized diagnostics.

**28. Vì sao canary phải đi qua gateway/APM/collector?**

Vì unit logger test không chứng minh proxy, HTTP client, agent hoặc vendor exporter không capture credential.

**29. Khi nào được bật wiretap/debug?**

Chỉ trong môi trường kiểm soát với synthetic credentials, giới hạn truy cập/retention và approval; không bật raw token logging production.

**30. Điều kiện tối thiểu để coi logging policy đạt là gì?**

Không raw credential ở mọi sink; allowlist tại source; access/retention controls; canary tests xuyên pipeline; incident revoke/rotate procedure được diễn tập.

## Ghi nhớ

**Log toàn bộ token là một anti-pattern nghiêm trọng vì nó nhân bản credential vào hệ thống có nhiều người đọc, nhiều bản sao và retention dài.** Opaque token không đọc được vẫn có thể replay; JWT có thể vừa replay vừa làm lộ claims; refresh token, authorization code, cookie, client secret và private key cũng phải được bảo vệ.

**Thiết kế log từ allowlist, không từ object dump.** Ghi request ID, route template, status, duration, auth type, outcome và AS profile đã duyệt. Không ghi Authorization/Cookie headers, form/JSON body của token/introspection, full URL query, Authentication object, arbitrary exception message, token fingerprint làm metric label hoặc credential trong MDC/baggage. Redact tại source trước khi collector và APM nhận dữ liệu; regex chỉ là defense-in-depth.

**Kiểm chứng bằng synthetic canaries và xử lý leak như credential exposure.** Canary phải đi qua app, HTTP client, AS stub, gateway, proxy, mesh, tracing, metrics, SIEM và support export. Nếu raw token đã lọt log, contain source, revoke/rotate credential phù hợp, review misuse, xử lý mọi copies/backup/vendor và thêm regression tests. Không đóng incident chỉ vì token đã hết hạn.

### Tài liệu tham khảo

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential handling, Authorization header và tránh URI query transmission.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Introspection request/response và Resource Server caller authorization.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token, refresh token, authorization code và token endpoint.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke token và related state.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): credential handling và OAuth security guidance.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token và UserInfo semantics.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive data exclusion, log integrity, access and retention.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle, storage and rotation.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): server-side authorization and least privilege.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque introspection and authentication integration.
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html): logging system configuration and structured logging integration.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/): HTTP span attributes and semantic conventions.
- [OpenTelemetry — Collector](https://opentelemetry.io/docs/collector/): processing/export pipeline and telemetry handling.
- [Prometheus — Instrumentation Practices](https://prometheus.io/docs/practices/instrumentation/): metric design and cardinality considerations.
- [Micrometer — Meter Concepts](https://docs.micrometer.io/micrometer/reference/concepts/meters.html): counters, timers, tags and meter design.

**Ghi chú kỹ thuật:** Tên logger, auto-instrumentation, header/body capture và exception content thay đổi theo Spring Boot/Security, HTTP client, proxy, APM agent và exporter versions. Ví dụ trong bài là design patterns, không phải config drop-in cho mọi hệ thống. Hãy kiểm output thực trong test environment với synthetic credentials sau mỗi upgrade. Bài hoàn tất **soạn nội dung STEP 4**; chưa thay thế **Content QA chuyên môn STEP 6**.

