# Không lộ chi tiết nhạy cảm trong lỗi OAuth 2.0 opaque token: Error semantics, introspection và Spring Security

Trong một **Resource Server (RS)** sử dụng **OAuth 2.0 opaque access token**, câu trả lời lỗi không chỉ là “trả 401 hay 403”. Một thông báo như `"token=abc123 bị revoke vì tài khoản alice@example.com thuộc tenant-payments bị khóa"` vừa có thể để lộ **Bearer credential**, vừa tiết lộ danh tính, trạng thái tài khoản, tenant, cơ chế bảo mật và lý do nội bộ mà caller **không được phép biết**. Dù HTTP request bị từ chối, chính error response và hạ tầng ghi nhận lỗi có thể trở thành kênh rò rỉ dữ liệu.

Bài này học đề mục **“Không lộ chi tiết nhạy cảm”** thuộc chương **Error semantics** trong module **`SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`**. Phạm vi module là hiểu opaque access token trong OAuth 2.0, phân biệt với JWT, Resource Server xác minh qua **RFC 7662 introspection**, đồng thời quản lý scope, audience, expiration, revocation, caching và khả năng chịu lỗi. Trọng tâm ở đây là **giữ được ý nghĩa lỗi chuẩn cho client nhưng hạn chế tối đa thông tin mà kẻ tấn công có thể thu thập**, cả ở phản hồi công khai lẫn log/trace/metrics và sự kiện nội bộ.

> **Quy tắc cốt lõi:** **Không đưa raw access/refresh token, credential của Resource Server, nội dung introspection, claims/PII, lý do revoke, topology AS, hoặc exception/stack trace vào public error.** Trả một **mã lỗi đủ để client quyết định hành động an toàn**, còn thông tin chẩn đoán nội bộ phải được **phân quyền, giảm dữ liệu, che giá trị nhạy cảm và có retention**. Không vì che lỗi mà **fail-open**: token chưa xác minh vẫn bị từ chối.

Các ví dụ giả định Spring Security Servlet Resource Server dùng `OpaqueTokenIntrospector`. Các snippets có thể cần imports/test fixtures và cấu hình theo Spring Boot/Security version thực tế. Những mẫu HTTP lỗi là **policy templates**, không cam kết status mapping mặc định của mọi framework; các quy định chuẩn được tách rõ khỏi lựa chọn ứng dụng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nêu ít nhất 10 loại dữ liệu nhạy cảm có thể rò từ OAuth error response, headers, logs và traces.
2. Phân biệt lỗi **client → RS** với lỗi **RS → AS introspection** và hiểu ý nghĩa `active:false`.
3. Dùng đúng `WWW-Authenticate`, `invalid_request`, `invalid_token` và `insufficient_scope` theo **RFC 6750**, nhưng không đưa secrets vào `error_description`.
4. Hiểu **RFC 7662** yêu cầu trả `active:false` tối giản khi token không active, không tồn tại hoặc RS không được phép introspect token đó.
5. Thiết kế một **public error contract** thống nhất với **internal cause taxonomy** có kiểm soát.
6. Tránh oracle giúp kẻ tấn công dò token, tài khoản, tenant hoặc object tồn tại.
7. Cấu hình Spring Security `AuthenticationEntryPoint` / `AccessDeniedHandler` và xử lý dependency failures **không phản chiếu exception message**.
8. Che dữ liệu trong reverse proxy, APM, OpenTelemetry, SLF4J, HTTP clients và incident tickets.
9. Giữ issuer/audience/scope/expiry/tenant/domain authorization ngay cả khi AS unavailable.
10. Kiểm thử cả HTTP body, `WWW-Authenticate`, response headers, log output, trace attributes, side effects và độ phân biệt giữa các trường hợp lỗi.

## 2. Lỗi là một ranh giới dữ liệu, không phải chỉ một dòng văn bản

```mermaid
flowchart LR
    C["Client / potentially hostile caller"] --> R["Resource Server Bearer filter"]
    R --> I["OpaqueTokenIntrospector"]
    I --> A["Trusted Authorization Server"]
    A --> I
    I --> R
    R --> P["Public HTTP response: status + safe challenge/body"]
    R --> L["Internal structured audit/metrics: low sensitivity"]
    R --> D["Restricted diagnostics: protected, redacted, short retention"]
    P --> C
    L --> O["Operators and security monitoring"]
    D --> S["Authorized incident responders only"]
```

Một request có thể đi qua **client SDK → CDN → API gateway → Spring Security → HTTP client → AS → application database**. Mỗi tầng có cơ chế lỗi riêng:

- Spring có thể tạo `OAuth2AuthenticationException` hoặc `AccessDeniedException`.
- HTTP client có thể ném connection timeout, TLS, 401/5xx hoặc lỗi JSON parsing.
- AS introspection có thể trả `{"active":false}` cho token không active.
- Domain service có thể phát hiện không đủ ACL, account suspended hoặc tenant mismatch.
- API gateway có thể trả 401/403/429/503 độc lập với Spring.

**Nếu gộp tất cả thành `exception.getMessage()` rồi trả cho caller**, bạn đã biến mọi tầng nội bộ thành public diagnostic API. Thiết kế đúng là **chuẩn hóa public semantics** và **giữ phân loại kỹ thuật chi tiết trong hệ thống có quyền truy cập hạn chế**.

## 3. Mô hình tài sản cần bảo vệ

| Dữ liệu | Ví dụ hoặc nguồn | Vì sao nguy hiểm nếu lộ |
|---|---|---|
| Raw opaque access token | `Authorization: Bearer ...` | Có thể replay như credential |
| Refresh token | BFF/AS token storage | Có thể xin access tokens mới |
| RS introspection client secret | `Authorization: Basic ...` tới AS | Giả làm RS để dò trạng thái token |
| mTLS client certificate private key | Keystore/connection config | Giả sender/client với AS hoặc RS |
| DPoP private key/proof/replay state | Sender-constrained request | Tăng khả năng replay hoặc phân tích chống replay |
| User identifier, email, phone | `sub`, `username`, `email` | Identity/PII discovery và liên kết hành vi |
| Tenant ID, organization name | `tenant_id`/resource URI | Enumerate khách hàng/tổ chức |
| Scope, role, group, entitlement | `scope`, `groups`, `roles` | Tiết lộ policy/privileged operations |
| Audience, issuer/trust metadata | `aud`, `iss` | Lộ trust topology và resource boundary |
| Token status chi tiết | Expired/revoked/disabled/unknown | Token-state oracle, account enumeration |
| AS internal endpoints | Host, port, cluster, IP | Attack surface và infrastructure mapping |
| Stack traces/classpath/SQL query | Exception/debug response | Lộ framework, schema, source location |
| Object existence/ownership | Order 42 belongs to tenant B | Cross-tenant data leakage |
| Cache key/token fingerprint | HMAC/SHA digest | Correlation, high-cardinality, secret derivation risks |
| Correlation IDs | `request_id` | Nếu đoán được/không bound, có thể hỗ trợ log lookup trái phép |

**Opaque token không phải “ẩn danh tự động”**. Chuỗi opaque không tự mô tả claims cho caller, nhưng AS và RS có đầy đủ thông tin. Rò introspection response hoặc trả nguyên principal có thể phá hủy lợi thế tối thiểu hóa dữ liệu.

## 4. Bốn bề mặt rò rỉ thường bị bỏ qua

### 4.1 HTTP response công khai

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{
  "error": "Invalid token 8f4e... of user alice@example.com",
  "issuer": "https://auth-int-2.internal.example",
  "revocation_reason": "risk-engine-high-risk"
}
```

**Sai:** Trả token, PII, nội bộ AS và lý do revoke. Caller không cần những giá trị này để hiểu mình không có credential hợp lệ.

### 4.2 HTTP headers

`WWW-Authenticate` có các tham số `error`, `error_description`, `error_uri`, `scope` và `realm`. Header cũng là dữ liệu có thể bị log ở CDN, reverse proxy và APM. **Header không an toàn hơn body**.

### 4.3 Logs/traces/metrics

```text
ERROR introspection failed:
  POST https://auth-internal:9443/introspect
  Authorization=Basic c...
  body=token=opaque-secret...
  response={"active":true,"sub":"alice","email":"alice@example.com"}
```

Log này rò nhiều credential/PII hơn cả một public HTTP response, đặc biệt khi logs được gửi qua nhiều vendors hoặc có retention dài.

### 4.4 Hệ thống gián tiếp

Debug dumps, crash reports, support tickets, screenshots, browser devtools, alert payloads, tracing baggage, replay/capture tooling, analytics, API docs examples và CI test artifacts đều có thể giữ **request/response thật**. “API body đã che” **chưa đủ** nếu những hệ thống này vẫn gửi token ở nơi khác.

## 5. Hai đường lỗi cần phân biệt tuyệt đối

**Đường A — Client → Resource Server:**

```text
Browser / BFF / Service
    Authorization: Bearer T
              |
              v
Resource Server
    token extraction -> AS introspection -> scope/audience/ACL
              |
              v
Public API error (401/403/... safe semantics)
```

**Đường B — Resource Server → Authorization Server:**

```text
Resource Server (as authenticated introspection client)
    POST /introspect
    Authorization: Basic <RS credential>
    body token=<T>
             |
             v
Authorization Server
    200 {"active":true,...}
    200 {"active":false}
    401 for RS caller auth failure
    5xx/timeout/etc if unavailable
```

**Một 401 từ AS introspection endpoint không phải 401 từ RS tới OAuth client**. Nó thường nói **RS credential dùng hỏi AS bị từ chối**, không chứng minh token T đã hết hạn. Không copy status/body/headers AS nguyên vẹn ra client; đặc biệt không forward `WWW-Authenticate` của AS hoặc `client_secret`.

## 6. RFC 6750: mục đích của `WWW-Authenticate`

`RFC 6750 `3` định nghĩa cách Bearer protected resource thách thức client qua `WWW-Authenticate`. Khi request không mang credential hoặc token không cho phép truy cập, RS phải cung cấp challenge theo quy tắc RFC; có thể có một số tham số phục vụ client.

Các trường thường gặp:

| Tham số | Ý nghĩa | Nguy cơ nếu dùng sai |
|---|---|---|
| `realm` | Vùng bảo vệ mà client hiểu | Tên tenant/cluster/private host không cần thiết |
| `error` | Mã máy đọc theo registry, ví dụ `invalid_token` | Không được bịa giá trị có nội dung token |
| `error_description` | Giải thích cho developer, tùy chọn | **Không đưa root cause/PII/exception message** |
| `error_uri` | Trang tài liệu lỗi tuyệt đối, tùy chọn | Không cho URL do client điều khiển hoặc host nội bộ |
| `scope` | Scope cần để đáp ứng request, tùy chọn | Có thể lộ privileged capabilities / tenant policy |

Một số trường ở đây **OPTIONAL**. RFC 6750 cho phép RS đưa `error_description`/`error_uri` nhưng **không bắt buộc**. Khi không có authentication info, RFC khuyến nghị **không trả mã lỗi hay diễn giải quá chi tiết**, thường chỉ challenge Bearer.

### Mẫu tối giản khi thiếu Bearer

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0
```

`realm="orders"` là giá trị cố định do server kiểm soát. **Không** dùng `realm="tenant-b-client-4921"` nếu tenant identity không cần công bố.

## 7. Ba mã Bearer error chuẩn và ý nghĩa

**RFC 6750 `3.1** xác định:

| Mã `error` | Trường hợp | HTTP thường phù hợp | Public detail |
|---|---|---|---|
| `invalid_request` | Request thiếu/sai tham số Bearer, dùng nhiều phương thức gửi credential, malformed | **400** (SHOULD) | Chỉ báo request không hợp lệ |
| `invalid_token` | Token expired, revoked, malformed hoặc không acceptable | **401** (SHOULD) | Không nói expired hay revoked |
| `insufficient_scope` | Token đã được xác thực nhưng không đủ privileges | **403** (SHOULD) | Không cần tiết lộ policy nội bộ |

**HTTP status không phải cách “giấu mọi thứ”:** Client hợp lệ vẫn cần biết khi nào nên cung cấp token, xin token mới hoặc ngừng một thao tác bị cấm.

### Mẫu token không hợp lệ

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Type: application/json

{"code":"unauthorized","message":"Authentication is required."}
```

### Mẫu token active nhưng thiếu scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
Cache-Control: no-store
Content-Type: application/json

{"code":"forbidden","message":"Access is not permitted."}
```

`scope="orders:read"` có thể được công bố khi client thực sự cần để xin quyền và policy cho phép, nhưng **không tự động liệt kê mọi role/admin scope**. Spring Security default handlers có thể tạo một `WWW-Authenticate` khác ví dụ; mục tiêu là **kiểm contract thực tế, không in secrets**.

## 8. Không biến `error_description` thành kênh debug

Đây là anti-pattern:

```java
String header =
    "Bearer error=\"invalid_token\", error_description=\""
    + exception.getMessage() + "\"";
response.setHeader("WWW-Authenticate", header);
```

Các exception messages có thể chứa:

- Raw token do thư viện ném `Invalid token abc...`.
- URL introspection/host/port của AS.
- Body từ AS có `sub`, `scope`, email, tenant metadata.
- Java class, package, SQL table, circuit breaker names.
- Dòng xuống hàng hoặc quote gây **header injection/response splitting** nếu ghép không kiểm.

**Đừng “escape là xong”.** Dù escape đúng, một thông điệp chứa secret vẫn **không được công bố**. Thay bằng **allowlisted code/description tĩnh** dựa trên error category tin cậy.

```java
// Định nghĩa thông điệp công khai cố định, không gồm exception detail.
private static final String BEARER_INVALID =
    "Bearer realm=\"orders\", error=\"invalid_token\"";
```

Nếu ứng dụng cần lý do cụ thể hơn trong UI, hãy đặt vào **trang hỗ trợ nội bộ có xác thực**, không trong Bearer token error mà người lạ có thể query.

## 9. Không đẩy `scope` nội bộ ra challenge vô tội vạ

RFC 6750 cho phép thông báo scope cần thiết khi `insufficient_scope`. Nhưng ở một API có `admin:users:delete` hoặc scope per-tenant, việc đưa vào header có thể làm attacker biết tên privileged actions:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="internal:fraud:override tenant-b:admin:root"
```

Rủi ro:

- Kẻ tấn công xây danh sách privileged scopes/capabilities.
- Tenant names/IDs bị tiết lộ qua scope namespace.
- Client tự động request broad scope ngoài chủ đích.
- Error header có thể xuất hiện trong proxy logs.

**Chính sách gợi ý:** Chỉ trả `error="insufficient_scope"`, và chỉ cung cấp `scope` khi scope là một phần của **public documented client contract** và người gọi đã có ngữ cảnh thích hợp. Ghi nhận thiếu quyền trong internal metrics bằng **scope category có cardinality giới hạn** thay vì toàn bộ roles.

## 10. RFC 7662: `active:false` không tiết lộ vì sao

Theo **RFC 7662 `2.2–2.3**, một request introspection **được xác thực và có quyền gọi endpoint** phải nhận:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
```

trong các trường hợp ví dụ:

1. Token không tồn tại ở AS này.
2. Token tồn tại nhưng không active (expired/revoked).
3. RS **không được phép** introspect token cụ thể đó.

RFC khuyến nghị **không kèm lý do và metadata bổ sung** của inactive token, để tránh làm lộ trạng thái token cho bên thứ ba. **Đừng thêm `expired_at`, `revocation_reason`, `sub` hoặc `tenant_id` trong inactive response** chỉ để tiện debug.

### Điều RFC không nói

`active:false` **không phải** bằng chứng rằng token luôn “bị revoke” hoặc user bị khóa. Một token có thể active ở AS nhưng **không thuộc resource/introspection caller hiện tại**, và AS trả `active:false`. Trong UI/support đừng kết luận chính xác nguyên nhân từ boolean này.

### Sai

```json
{
  "active": false,
  "exists": true,
  "email": "alice@example.com",
  "revoked_at": "2026-12-01T10:05:00Z",
  "revoked_by": "fraud-service"
}
```

**Vì sao sai:** AS đã trở thành token-status/user-enumeration oracle, ngay cả khi request được xác thực bằng RS credential; không phải mọi RS đều có quyền biết metadata đó.

## 11. Khi nào AS introspection trả 401 và không nên forward?

**RFC 7662 `2.3**: Nếu RS dùng client credentials để gọi introspection nhưng credentials không hợp lệ, AS trả **HTTP 401**. Với một token đang được hỏi, đó là **lỗi xác thực của RS đối với AS**, không phải bằng chứng token người dùng sai.

### Phân biệt

```text
Client -> RS:
  GET /orders Bearer T

RS -> AS:
  POST /introspect token=T
  RS Basic credential = wrong

AS -> RS:
  401 Unauthorized

RS -> Client:
  Safe dependency/authentication-unavailable result
  no raw AS body or AS WWW-Authenticate forwarded
  NO authenticated principal
```

Nếu RS gọi AS nhưng nhận:

- `401`: RS caller auth failure / config or credential rotation issue.
- `403` (AS-specific): permission to introspect denied, contract-specific.
- `429`: AS rate limiting/overload.
- `5xx`: AS fault.
- Connect/read/TLS/DNS timeout: **không có response xác minh đáng tin**.

Tất cả là **unknown token state** từ góc nhìn RS nếu không có cache verified còn TTL. **Không map thành `{"active":false}` theo suy đoán, không trả `invalid_token` như một kết luận có bằng chứng**. Public có thể dùng 503 theo **custom safe dependency mapping**; đây **không phải hành vi mặc định đảm bảo bởi Spring Security**.

## 12. Ma trận lớp lỗi và dữ liệu được công bố

| Nguồn/condition | Internal cause (không công bố nguyên văn) | Public class | Ghi chú |
|---|---|---|---|
| Thiếu Authorization trên protected route | `NO_CREDENTIAL` | 401 + Bearer challenge | Không lộ account/token details |
| Bearer header malformed | `MALFORMED_BEARER` | 400/401 theo parser policy | `invalid_request` khi phù hợp |
| Token AS xác nhận inactive | `VERIFIED_INACTIVE` | 401 `invalid_token` | Không nói revoked/expired/nonexistent |
| Token wrong issuer/audience | `WRONG_RESOURCE` | 401 generic token unacceptable | Không liệt kê allowed audiences |
| Token đúng nhưng thiếu scope | `INSUFFICIENT_SCOPE` | 403 | Optional safe `scope` |
| Token đủ scope nhưng bị ACL deny | `OBJECT_ACL_DENY` | 403 hoặc 404 theo contract | Không tiết lộ object owner |
| Tenant suspended | `TENANT_SUSPENDED` | 403/404 generic | Không rò lý do suspended |
| RS→AS 401 | `AS_CLIENT_AUTH_FAILURE` | Dependency class, fail closed | Không echo AS challenge |
| RS→AS 5xx/timeout | `AS_UNAVAILABLE` | 503 nếu custom mapping | Không giả token inactive |
| JSON introspection malformed | `AS_PROTOCOL_INVALID` | Dependency/protocol class | Không trả AS body |
| Rate limit trên RS | `RATE_LIMITED` | 429 nếu policy | Không lộ quotas/tenant traffic |
| Unexpected Java exception | `INTERNAL_ERROR` | 500 generic | Không stack trace |

Mã HTTP là **hợp đồng ứng dụng phải kiểm thử**. Một số authentication errors từ Resource Server mặc định có thể trả 401 theo Bearer entry point ngay cả khi upstream AS unavailable; muốn 503 cần **classification exception và filter/handler mapping riêng**, tránh làm mất security semantics. 403/404 cho object ACL là lựa chọn anti-enumeration cần áp **nhất quán**.

## 13. Public error contract: tối thiểu nhưng hữu ích

Một JSON response an toàn, dễ tích hợp có thể gồm:

```json
{
  "code": "unauthorized",
  "message": "Authentication is required.",
  "request_id": "req-72a91"
}
```

**Field được cân nhắc**:

- `code`: enum đã phê duyệt như `unauthorized`, `forbidden`, `temporarily_unavailable`, `rate_limited`.
- `message`: câu tĩnh, không có user/tenant/token/DB/AS detail.
- `request_id`: opaque random/trusted correlation identifier, không chứa PII và không cho truy vấn logs công khai chỉ bằng ID.
- `status` nếu theo RFC 9457 Problem Details; không cần echo path nhạy cảm.
- `documentation_url` chỉ đến trang public known-safe, không phải AS internal URL.

**Field nên tránh**:

```json
{
  "token": "<raw-token>",
  "email": "alice@example.com",
  "token_expiry": "2026-12-05T12:00:00Z",
  "tenant_id": "tenant-b",
  "required_admin_scopes": ["billing:refund:superuser"],
  "as_endpoint": "https://auth-db-staging.internal",
  "exception": "org.postgresql.util.PSQLException",
  "stack": "at com.example...line 156",
  "sql": "SELECT * FROM users...",
  "debug": "secret-value"
}
```

**Không sử dụng** `exception.toString()`, `getLocalizedMessage()` hay `Throwable#getCause()` để điền JSON public. Sanitizer regex có thể bỏ sót nhiều định dạng secret/PII; **allowlist schema từ nguồn đã kiểm soát** đáng tin hơn blacklist.

## 14. Quy tắc status hợp lý nhưng không tiết lộ quá mức

Một API nên phân biệt đủ để client làm đúng:

- **401**: cung cấp/đổi credential theo client policy; không cần biết token còn tồn tại hoặc bị revoke.
- **403**: caller đã được xác thực nhưng không có quyền; không retry vô hạn/refresh để “lách” permission.
- **400**: request format sai (đặc biệt `invalid_request`); không đưa raw input bị parse lỗi vào thông báo.
- **404**: khi policy anti-enumeration che object không được phép nhìn thấy như thể không tồn tại.
- **429**: áp rate limit cho request/token spray; `Retry-After` nếu có phải theo policy, không lộ capacity/rate limits bí mật.
- **503**: dependency validation không khả dụng, chỉ khi ứng dụng có mapping rõ; không giả “bad token”.
- **500**: lỗi ứng dụng không dự kiến; public generic, internal incident ID.

**Không chọn một status duy nhất để “bảo mật tối đa”** nếu nó khiến client refresh token không ngừng, tải AS tăng hoặc làm mất phân loại lỗi cần thiết. Quy tắc là **giảm chi tiết nhạy cảm chứ không làm sai ý nghĩa lỗi**.

## 15. Token-status oracle: kẻ tấn công có thể học gì từ lỗi?

Giả sử attacker gửi các token đoán hoặc lấy được một phần:

```text
T1 = random string
T2 = captured token from old incident
T3 = token of another tenant or resource
```

Nếu RS trả:

```text
T1 -> "No such token in DB"
T2 -> "Token revoked by fraud team"
T3 -> "Active for tenant-b; insufficient scope at tenant-a"
```

thì attacker biết **token nào có thật, từng hợp lệ, thuộc tenant nào và bị thu hồi vì nguyên nhân gì**. Đây là **token-state oracle**; nó có thể hỗ trợ phishing, brute force, attack timing và tìm resource cần nhắm đến.

### Response nên gần như không phân biệt cho credential không acceptable

```text
Token malformed / nonexistent / revoked / expired /
wrong issuer / wrong audience for this RS
    -> same public invalid_token class (as policy)
    -> no token identity or reason revealed
```

Điều này không có nghĩa **nội bộ gộp mọi nguyên nhân**. Security telemetry có thể phân loại đúng `expired`, `wrong_aud`, `verified_inactive`, `as_unknown` sau khi truy vấn đã được xác thực, nhưng **không phát các phân loại ấy qua public response cho caller không được phép**.

### Đặc biệt với `active:false`

AS theo RFC 7662 được thiết kế để hạn chế việc lộ nguyên nhân inactive. RS không nên **đoán lý do** bằng cách kiểm token format/prefix rồi trả nguyên nhân riêng. Với token opaque, RS **không thể đọc claims từ chuỗi token** như JWT chưa xác minh; không tạo “tính năng debug” dựa trên token syntax.

## 16. Timing side channel: phản hồi như nhau vẫn có thể lộ thông tin

Dù body đều là `{"code":"unauthorized"}`, attacker có thể đo:

```text
Random token not in short negative cache -> AS call 125ms
Previously seen revoked token -> negative cache hit 3ms
Wrong-issuer token -> immediate reject 1ms
Known active wrong-audience token -> AS call 220ms
```

Thời gian khác biệt có thể gợi ý token nào đã được nhìn thấy, đang active ở AS, hoặc thuộc trust domain nào. Không thể hứa “mọi đường mạng constant-time” thực tế, nhưng cần giảm sự khác biệt **bị điều khiển dễ dàng**.

### Biện pháp

- Giữ **public error class/body/headers** nhất quán cho những credential không acceptable tương đương.
- Không bật debug `token exists`/`issuer detected` theo các nhánh có thể quan sát công khai.
- Đặt rate limit, token format/length limits, concurrency cap và AS abuse detection.
- Nếu dùng negative cache, chỉ cache **verified inactive** theo chính sách với TTL nhỏ và bounded memory; kiểm timing oracle risk.
- Cache keys HMAC và partition theo AS/RS/audience/policy; không tạo endpoint tra cứu cache state.
- Xem xét response-size, cache-control, retry behavior và latency distributions trong security tests.
- Nếu cần che timing nhạy cảm, cân nhắc equalization có giới hạn theo threat model; **không cố sleep đồng đều 1 giây cho mọi request** rồi gây DoS/thread exhaustion.

**Timing leak không chỉ nằm ở code**: DNS, keep-alive, AS load, cache warm/cold, CDN, HTTP/2 connection reuse có thể tạo chênh lệch. Thiết kế phù hợp là **giới hạn khả năng dò và thông tin công bố**, không tuyên bố mạng là constant-time.

## 17. Tenant/user/resource enumeration qua lỗi

Lỗi có thể để lộ **đối tượng tồn tại** dù caller chưa có quyền:

```text
GET /tenants/tenant-a/orders/9991
-> 404 "Order not found"

GET /tenants/tenant-b/orders/9991
-> 403 "Order exists but belongs to tenant-b"
```

Ngay cả khi không trả nội dung Order, attacker có thể dựng danh sách khách hàng, records, owners, trạng thái user hoặc role hierarchy.

### Hai chiến lược

**403 rõ quyền**: phù hợp khi caller đã được xác thực và đã được phép biết object tồn tại, nhưng thao tác bị cấm. Có lợi cho debugging/client UX hợp lệ.

**404 không tiết lộ object**: phù hợp nếu policy yêu cầu che existence với caller không có quyền. Phải đồng bộ response body, size/latency ở mức hợp lý, pagination/count/search behavior và các API liên quan.

**Không có một chuẩn bắt buộc mọi ACL denial là 404.** Chọn contract theo thông tin caller được quyền biết và áp dụng **nhất quán**.

### Tenant isolation

- Không trả `"tenant-b is suspended"` cho token của tenant A.
- Không phản chiếu `allowed_tenants=[A,B,C]` khi access denied.
- Không trả `"user alice has finance-admin role but your scope insufficient"`.
- Không dùng cache miss vs cache hit để lộ `client_id`/`sub` trong response.
- Với multi-issuer, không trả danh sách issuer introspection URIs cho attacker.

## 18. Exception detail ở `WWW-Authenticate` cũng là lỗ hổng

Một số ứng dụng custom challenge tạo từ AS result:

```http
WWW-Authenticate: Bearer realm="auth-db-02.internal", error="invalid_token", error_description="Unknown token 8c7f..., lookup latency 87ms, tenant=acme"
```

Đây là **public header**, có thể được copy qua CDN, error log và browser devtools. Khi `error_description` có newline/quote từ untrusted input, còn có thể tạo lỗi header parsing/injection.

### Quy tắc an toàn

- Lấy `error` từ allowlist: `invalid_request`, `invalid_token`, `insufficient_scope` khi đúng nghĩa.
- `error_description` không bắt buộc; ưu tiên bỏ hẳn hoặc một câu tĩnh.
- `error_uri` nếu có là URL tài liệu **trong allowlist**, không dựng theo token/caller-host.
- `realm` là constant hoặc approved public resource alias; không AS internal hostname, tenant secret, customer billing ID.
- `scope` tùy chọn, chỉ công bố documented public permissions cần thiết.
- Không để `client_secret`/`token`/`sub` xuất hiện dù đã HTML/url encode.
- Header chỉ chứa giá trị hợp lệ theo HTTP/RFC6750; xây bằng API framework, không nối chuỗi từ exception.

### Kiểm thử không đủ nếu chỉ xem JSON body

```text
assert body does NOT contain raw token
assert WWW-Authenticate does NOT contain raw token
assert Location / Server-Timing / X-Debug-* do NOT leak credentials
assert proxy access log does NOT contain Authorization / token form
```

## 19. Sơ đồ safe public mapping và internal diagnostics

```mermaid
flowchart TD
    RAW["Exception / AS outcome / domain denial"] --> CL["Internal typed classifier"]
    CL --> A{"Verified status or trusted category?"}
    A -->|Missing credential| E401["401 Bearer challenge (no error detail)"]
    A -->|Verified invalid token| EI["401 invalid_token (generic)"]
    A -->|Valid token, missing scope| E403["403 insufficient_scope, safe fields"]
    A -->|Domain ACL denied| EACL["403/404, no object existence leak"]
    A -->|AS unverified / dependency outage| E503["503 optional custom mapping, fail closed"]
    A -->|Unknown exception| E500["500 generic"]
    CL --> MET["Restricted metrics by low-cardinality error class"]
    CL --> AUD["Restricted audit with request id & redacted context"]
    E401 --> C["Client receives minimum detail"]
    EI --> C
    E403 --> C
    EACL --> C
    E503 --> C
    E500 --> C
```

**Lưu ý:** `"verified invalid"` có thể là AS `active:false` hoặc token validation policy không đạt; không phải cách khẳng định “user bị revoke”. Tại internal classifier cần tách **transport unavailable** khỏi **AS trả inactive**. Với custom Spring Security filters, việc convert AS error tới 503 cần được thiết kế ở đúng exception translation boundary, không chỉ một `@ControllerAdvice`.

## 20. Spring Security mặc định: dùng đúng các error handlers

Trong Spring Security Servlet Resource Server, các class đáng biết:

- `BearerTokenAuthenticationFilter` trích token từ request, xác thực bằng `AuthenticationManager`/`OpaqueTokenIntrospector`.
- `BearerTokenAuthenticationEntryPoint` phát Bearer challenge khi cần xác thực.
- `BearerTokenAccessDeniedHandler` xử lý access denied theo Bearer semantics.
- `AuthenticationEntryPoint` dành cho lỗi authentication/unauthenticated.
- `AccessDeniedHandler` dành cho authenticated principal thiếu quyền.
- `OpaqueTokenAuthenticationProvider` dùng `OpaqueTokenIntrospector` tạo Authentication.
- `ExceptionTranslationFilter` xử lý một số exceptions trong filter chain, **không phải mọi exception từ filter đứng trước nó** theo cách controller advice làm.

### Cấu hình Bearer chuẩn theo API

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.access.BearerTokenAccessDeniedHandler;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.http.HttpMethod.GET;

@Configuration(proxyBeanMethods = false)
class OrdersSecurity {

    @Bean
    SecurityFilterChain apiSecurity(
        HttpSecurity http, OpaqueTokenIntrospector introspector
    ) throws Exception {
        var entryPoint = new BearerTokenAuthenticationEntryPoint();
        var denied = new BearerTokenAccessDeniedHandler();

        entryPoint.setRealmName("orders");
        denied.setRealmName("orders");

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .authenticationEntryPoint(entryPoint)
                .accessDeniedHandler(denied)
                .opaqueToken(opaque -> opaque.introspector(introspector))
            )
            .build();
    }
}
```

**Mục tiêu:** Dùng Bearer error handlers của framework thay vì tự nối `WWW-Authenticate` từ exception. **Nhưng** custom `OpaqueTokenIntrospector`/`OAuth2AuthenticationException` có thể tạo error descriptions chứa nội dung nhạy cảm; bạn vẫn phải **kiểm tra trên HTTP test**, không coi “framework default” tự động che mọi secret từ custom exception.

### Scope và audience

`SCOPE_orders:read` **chỉ** là coarse-grained authority. Cần kiểm issuer/audience/expiry/tenant/sender binding từ AS trusted profile và domain ACL. Handler trả 403 không được tự thêm scope để “giúp người dùng thử lại”.

## 21. Custom 401 JSON an toàn: thông điệp tĩnh, không echo exception

Khi API cần body JSON thống nhất, có thể viết một `AuthenticationEntryPoint` riêng. Mẫu sau **cố ý tối giản** và **không công bố `error_description` hoặc lý do nội bộ**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.web.AuthenticationEntryPoint;

public final class SafeJsonBearerEntryPoint
        implements AuthenticationEntryPoint {

    @Override
    public void commence(
        HttpServletRequest request,
        HttpServletResponse response,
        AuthenticationException exception
    ) throws IOException {
        if (response.isCommitted()) {
            return;
        }

        response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
        response.setHeader(
            HttpHeaders.WWW_AUTHENTICATE,
            "Bearer realm=\"orders\""
        );
        response.setHeader(HttpHeaders.CACHE_CONTROL, "no-store");
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.getWriter().write(
            "{\"code\":\"unauthorized\","
            + "\"message\":\"Authentication is required.\"}"
        );
    }
}
```

**Cách đọc mẫu:**

- Không lấy dữ liệu từ `exception` hoặc `request.getHeader("Authorization")` để ghi body/header.
- Không echo path/tenant/query trong response.
- `Bearer realm` cố định, không `error_description`. Với request có token nhưng invalid, **RFC 6750 khuyến nghị `error`**; nếu muốn tuân sát hơn, hãy phân loại được `invalid_token` và thêm mã **tĩnh** đã kiểm soát, không bật introspection detail. Mẫu là thiết kế **privacy-minimizing** chứ không mô phỏng mọi behavior mặc định.
- Response có thể đã có headers khác do gateway/filter; production phải thống nhất contract/caching với edge.
- `Cache-Control: no-store` cho error response là **defense in depth** khi qua intermediary; không phải cách thay token security.
- Cần test route đã được `oauth2ResourceServer(oauth2 -> oauth2.authenticationEntryPoint(new SafeJsonBearerEntryPoint())...)` wire đúng. Handler này không tự phân loại AS outage thành 503.

### Thận trọng khi catch exception

Nếu custom filter throw `OAuth2AuthenticationException` trước `ExceptionTranslationFilter`, `@RestControllerAdvice` thường không bắt được. **Nên dùng đúng hooks của Spring Security/Resource Server** và kiểm thử status/challenge trên request thật.

## 22. Custom 403: không biến domain ACL denial thành “thiếu scope”

Một `AccessDeniedHandler` tự động gắn:

```http
WWW-Authenticate: Bearer error="insufficient_scope", scope="billing:charge"
```

cho **mọi** `AccessDeniedException` có thể sai ý nghĩa: domain policy deny có thể do tenant/owner/fraud, dù token **đủ scope**. Nó còn tiết lộ scopes nội bộ.

### Một handler 403 generic khi app chọn giảm disclosure

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.web.access.AccessDeniedHandler;

public final class SafeJsonAccessDeniedHandler
        implements AccessDeniedHandler {

    @Override
    public void handle(
        HttpServletRequest request,
        HttpServletResponse response,
        AccessDeniedException denied
    ) throws IOException {
        if (response.isCommitted()) {
            return;
        }

        response.setStatus(HttpServletResponse.SC_FORBIDDEN);
        response.setHeader(HttpHeaders.CACHE_CONTROL, "no-store");
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.getWriter().write(
            "{\"code\":\"forbidden\","
            + "\"message\":\"Access is not permitted.\"}"
        );
    }
}
```

**Đây là generic 403 handler, không phát `insufficient_scope` cho domain ACL.** Nếu endpoint cần Bearer `insufficient_scope` challenge chuẩn khi thiếu scope, nên giữ `BearerTokenAccessDeniedHandler` mặc định hoặc phân loại trusted authorization decision **rõ ràng** trước khi ghi challenge. Không đoán bằng cách so tên exception class hoặc parse `exception.getMessage()`.

### Chỗ gắn custom handler

```java
.oauth2ResourceServer(oauth2 -> oauth2
    .authenticationEntryPoint(new SafeJsonBearerEntryPoint())
    .accessDeniedHandler(new SafeJsonAccessDeniedHandler())
    .opaqueToken(opaque -> opaque.introspector(introspector))
)
```

Không đăng ký **cả hai** handler mặc định và custom cho cùng một chain rồi mong tất cả chạy; Spring chọn theo cấu hình/chain. Với nhiều `SecurityFilterChain`, phải kiểm mỗi chain riêng.

## 23. Phân loại đúng lỗi AS trong adapter trước khi chọn public status

Một mục tiêu thực tế là không nhầm:

```text
AS returned HTTP 200 {"active":false}
   -> VERIFIED INACTIVE
   -> RS 401 invalid_token (generic)

AS cannot be reached / RS secret invalid / malformed AS response
   -> INTROSPECTION UNAVAILABLE / UNKNOWN
   -> RS no principal; optional 503 custom mapping
```

**Không viết:**

```java
try {
    return delegate.introspect(token);
} catch (Exception e) {
    return null;                   // Kích hoạt NPE/ambiguity downstream.
}
// Hoặc: return allowAllPrincipal(); // Nghiêm trọng: fail open.
```

### Pseudocode typed outcome (không phải API Spring có sẵn)

```java
// PSEUDOCODE: chỉ ở adapter boundary có đủ thông tin nguồn lỗi.
sealed interface InternalTokenCheck {
    record VerifiedActive(VerifiedMetadata metadata)
        implements InternalTokenCheck {}
    record VerifiedInactive() implements InternalTokenCheck {}
    record DependencyUnavailable(String safeCategory)
        implements InternalTokenCheck {}
}

InternalTokenCheck checkAtTrustedAS(String rawToken) {
    // 1. Perform authenticated RFC 7662 POST over trusted HTTPS.
    // 2. Parse active as strict JSON boolean.
    // 3. Distinguish AS caller credential/transport/protocol failure.
    // 4. NEVER return VerifiedActive on timeout/malformed responses.
    // 5. Do not put token or AS body into thrown exception messages.
    throw new UnsupportedOperationException("Implement by AS profile");
}
```

### Chọn status 503 cần wiring thật

Spring Security `OpaqueTokenIntrospector` thường ném authentication/introspection exceptions khi remote call thất bại, và các filters có thể map về 401. Nếu muốn public 503 khi AS outage:

1. Chuẩn hóa lỗi **ở AS HTTP client adapter** bằng kiểu nội bộ, không dựa vào substring message.
2. Duy trì **no authenticated principal** cho mọi outcome unknown.
3. Dùng handler/filter integration thích hợp với vị trí exceptions phát sinh trong filter chain.
4. Không để `ExceptionTranslationFilter`/Bearer entry point ghi 401 trước khi custom 503 được chọn.
5. Viết MockMvc + AS stub integration test cho timeout, AS HTTP 401, 5xx, malformed và `active:false`.
6. Đảm bảo proxy/CDN không ghi nhận/forward AS secret hoặc response body trong 503.

**Không hứa** chỉ cần `@ExceptionHandler(OAuth2AuthenticationException.class)` trên controller là đủ. Lỗi Bearer authentication xảy ra **trước controller**.

## 24. Spring Boot default error body và stack trace

Ngoài Spring Security errors, Spring Boot error handling ở các version khác nhau có thể có settings như:

```yaml
server:
  error:
    include-message: never
    include-stacktrace: never
    include-binding-errors: never
```

Đây là **gợi ý theo Spring Boot versions có các properties trên**; kiểm tra binding của phiên bản dự án, error handling custom và actuator/management endpoints. Một số Spring Boot versions/property defaults có thể khác.

### Vì sao properties không đủ?

- Một custom `@RestControllerAdvice` có thể trả `exception.getMessage()` bất kể cấu hình.
- Spring Security filters có hooks riêng, không qua `BasicErrorController`.
- Reverse proxy có thể sinh error page kèm upstream host/IP.
- Thư viện HTTP client có thể log request body trên exception.
- `ResponseStatusException` chứa reason do developer gán; nếu reason là secret, nó có thể xuất hiện ở nơi khác.
- Dev profile bật debug/trace có thể vô tình chạy ở production.
- Spring Actuator `env`/`configprops`/`httpexchanges` có thể cung cấp quá nhiều thông tin nếu mở công khai.

**Kiểm chứng phải thực hiện trên HTTP network response thật**, không chỉ assert properties YAML có mặt.

## 25. Problem Details (RFC 9457): có thể dùng mà vẫn an toàn

Một API có thể dùng media type `application/problem+json` theo **RFC 9457**, ví dụ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "request_id": "req-72a91"
}
```

**Nguy cơ:** `detail` và `instance` có thể chứa exception message, object path, query string, token URL hoặc tenant identifier nếu tự động copy từ request. Hãy:

- Dùng `type` từ public fixed registry, không AS internal URL.
- Dùng `title`/`detail` tĩnh theo error class.
- Không echo `Authorization` hay query parameters.
- Nếu dùng `instance`, chọn safe path/correlation representation, không phải URL có credentials.
- `request_id` do server tạo/validate, opaque, không cho phép tìm log nội bộ công khai chỉ bằng ID.
- Giữ Bearer `WWW-Authenticate` semantics; Problem Details **không thay OAuth challenge**.

**RFC 9457 là cách trình bày dữ liệu lỗi**, không yêu cầu tiết lộ nội bộ. Một error format đẹp không tự bảo đảm privacy.

## 26. Caching, browser, CDN và `Cache-Control` cho lỗi xác thực

Nguy cơ ít thấy: một CDN hoặc shared proxy vô tình cache response 401/403 kèm metadata của tenant rồi đưa cho request khác. Một API lỗi có thể chứa `Set-Cookie`, `WWW-Authenticate` hoặc chi tiết user.

### Cấu hình bảo thủ

```http
Cache-Control: no-store
Pragma: no-cache
```

Dùng `no-store` trên các lỗi authentication/authorization chứa dữ liệu hoặc bối cảnh nhạy cảm là defense-in-depth. `Pragma: no-cache` chỉ hỗ trợ một số legacy intermediaries. Với CDN/proxy, **cần cấu hình không cache** các private authenticated resources và error representations nếu policy không cho.

### Không dựa vào `Vary: Authorization` làm biện pháp duy nhất

`Vary` có thể liên quan cache key, nhưng không thay `no-store`/cache policy đúng. Nếu token bị đưa vào query URL (cách không khuyến nghị), credential có thể xuất hiện trong cache key, analytics, browser history, Referer và access logs.

### Cache introspection khác HTTP cache

- **Introspection cache** lưu kết quả xác minh token ở RS, có TTL/security policy.
- **HTTP response cache** lưu kết quả GET/403/401 ở edge/browser.

Không dùng TTL HTTP cache để quyết định token `active`, và không để `active:false` từ AS bị cache vô hạn thành 401 public do chọn sai shared cache key.

## 27. Ingress/reverse proxy: request line, headers và access logs

Nhiều hệ thống đã che logs ứng dụng nhưng Nginx/Envoy/API gateway vẫn có thể ghi:

```text
GET /callback?access_token=opaque-secret HTTP/1.1
Authorization: Bearer opaque-secret
Cookie: refresh_token=...
X-Api-Key: ...
```

### Guardrails

- Không dùng URL query để truyền Bearer token; RFC 6750 cảnh báo query method vì rò rỉ. Ưu tiên `Authorization: Bearer` theo hợp đồng.
- Với access logs, chỉ ghi **route template/safe path**, không full query; tránh `$request` hoặc raw full URL nếu query có secrets.
- Không log `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, AS `client_secret`, `token=...` form body.
- Tắt request/response body capture trên auth/introspection endpoints; allowlist fields thay vì blacklist.
- Với request IDs do client cung cấp, validate format/length rồi thay bằng server-generated ID nếu không tin cậy.
- Nếu WAF hỗ trợ sampling, sampling **không** biến raw credential thành dữ liệu công khai được phép lưu.
- Truyền `traceparent`/trace IDs theo trust policy, không đặt token hoặc user email vào baggage.
- Nếu proxy xuất `X-Debug-Upstream`/`Server-Timing`, review những metadata này trước khi trả Internet.

### Tình huống redirect

Một error handler trả `Location: https://auth-internal.../?token=T` có thể chuyển token tới nơi không tin hoặc vào history. Không redirect/copy raw token; UI login redirect phải dùng OAuth protocol với state/PKCE và URL allowlists, không nhúng credentials.

## 28. Logging trong Java: structured fields an toàn hơn `log.error(e)` bừa bãi

### Anti-pattern

```java
log.error("Introspection failed for token={} at url={}, body={}",
    rawToken, introspectionUrl, responseBody, exception);
```

Ngay cả khi public body đã che, log collector, backups và support exports vẫn có token, metadata/PII, exception cause. `log.error("...", exception)` có thể in **stack trace và exception messages** chứa AS body/URI/secret; cần review client library behavior.

### Mẫu audit giảm dữ liệu

```java
// Only low-cardinality, previously classified categories.
String requestId = verifiedRequestIdProvider.current();
String resourceAlias = "orders-api";
String category = "AS_CONNECT_TIMEOUT"; // allowlisted enum, not e.getMessage()

log.warn("oauth_introspection_unavailable requestId={} resource={} category={}",
    requestId, resourceAlias, category);
```

**Giới hạn:** `verifiedRequestIdProvider` là helper giả định. Không đưa `requestId` vào global metrics labels vì cardinality. Với stack traces cần để điều tra, lưu trong **restricted diagnostics**, bảo đảm sanitizer/retention/access control; không mặc định log throwable ở mức WARN cho mọi token invalid.

### Log-level policy

| Sự kiện | Thường nên dùng | Không nên |
|---|---|---|
| Missing Bearer | Metric aggregate; có thể không log từng request | Mỗi lần 401 là ERROR với full headers |
| Invalid token do caller | Aggregate count + rate limit | Print token hoặc PII |
| Wrong audience/tenant | Security counter + protected audit | Lộ tenant IDs công khai |
| AS timeout/outage | WARN/ERROR aggregate + request ID | Dump HTTP request/response của AS |
| Unexpected exception | Error with restricted sanitized diagnostics | Stack trace cho HTTP caller |
| Incident investigation | Authorized, time-bounded capture | Enable raw traffic logging toàn cluster |

## 29. Tracing/APM/OpenTelemetry: nơi log che vẫn có thể leak

Một trace có thể chứa:

```text
http.request.header.authorization
http.request.body
http.url
url.full
http.response.header.www-authenticate
exception.message
db.statement
user.email
enduser.id
baggage["tenant_id"]
```

Tên span attributes thay đổi theo OpenTelemetry semantic conventions và instrumentation version; danh sách trên là **những kiểu dữ liệu cần review**, không khẳng định mọi agent đều thu thập chúng. Đặc biệt `exception.message` có thể chứa raw HTTP client error/body.

### Thiết kế instrumentation

1. Dùng **attribute allowlist** theo operation: `auth.stage`, `auth.result_category`, `as.logical_id`, `status_code`.
2. Hạn chế `url.full`, request query/body, Authorization/Set-Cookie headers; strip tại nguồn **trước export**.
3. Nếu cần tenant diagnostics, dùng pseudonymous/bounded `tenant_class` hoặc audit channel có quyền riêng; không gắn unbounded tenant IDs vào metrics.
4. Không đặt token/refresh token/secret ở `traceparent`, baggage, logging MDC.
5. Có retention khác nhau cho auth security events vs raw diagnostics; raw diagnostics mặc định **off**.
6. Collector/exporter và vendor phải có transport security, ACL, data residency/contract và access review.
7. Sampling tỷ lệ nhỏ **không phải sanitization**.
8. Test telemetry end-to-end qua collector bằng synthetic secrets, không chỉ logger tại application.

### Sơ đồ truy vết

```mermaid
flowchart LR
    RS["Resource Server"] --> A["AS HTTP client"]
    RS --> SP["Sanitized spans + bounded metrics"]
    A --> SP
    SP --> COL["Collector with dropping rules"]
    COL --> OBS["Restricted observability backend"]
    RS -. "raw token/body MUST NOT export" .-> OBS
```

## 30. Khi xảy ra incident, đừng tạo thêm disclosure bằng debug

Một sự cố AS outage/token leak có thể khiến operator bật `TRACE org.springframework.security`, HTTP body logging hoặc packet capture toàn hệ thống. Thế nhưng introspection POST chứa `token=<raw access token>` và AS caller credential; introspection response chứa `sub`, `scope`, `tenant_id`, `aud` và đôi khi PII.

**Quy trình chẩn đoán an toàn:**

1. Dùng `request_id` ngẫu nhiên/tin cậy để liên kết public error với internal audit.
2. Đo `AS logical ID`, lỗi DNS/connect/TLS/read/HTTP class, duration, retry count; không dump token.
3. Chỉ tái hiện request bằng **synthetic tokens và test credentials**.
4. Không bật HTTP request/response body capture trên introspection endpoint production một cách mặc định.
5. Nếu cần capture đặc biệt, phải có incident approval, scope/time cap, restricted storage, lifecycle và audit người truy cập.
6. Tắt debug sau khi điều tra; xác minh collector/APM không còn xuất raw values.
7. Nếu token/RS credential đã vào log, xử lý như **credential exposure**: đánh giá revoke/rotate/retention, không chỉ fix message.
8. Không copy raw Authorization hoặc `client_secret` vào ticket, email hay chat.

Một operator có quyền xem logs **không mặc nhiên có quyền sử dụng Bearer tokens**, bởi log backend thường có nhiều độc giả hơn token store.

## 31. SDK và frontend: đủ thông tin để xử lý, không lộ bí mật

| Public error | Hành động hợp lý | Không nên |
|---|---|---|
| 401 `invalid_token` | Xin credential mới theo grant/refresh policy | In token ra màn hình hoặc issue report |
| 401 thiếu token | Bắt đầu authorized login/token flow | Đoán danh tính/tenant từ response |
| 403 `insufficient_scope` | Báo thiếu quyền hoặc đưa user đến approval hợp lệ | Auto-request `admin:*` vô hạn |
| 403/404 domain ACL | Hiện thông báo không đủ quyền/không tìm thấy | Hiện owner email, tenant khác |
| 429 | Backoff hữu hạn theo policy | Token spray tiếp tục |
| 503 AS unavailable | Retry phù hợp tác vụ idempotent, có deadline | Logout hàng loạt users |
| 500 | Generic error + request ID | Dùng stacktrace trong browser |

**Không coi mọi 401 là “access token hết hạn”**: token có thể wrong audience/issuer hoặc AS caller credential bị mapping sai. Với `503` custom, không ép client xóa refresh token; lỗi remote validation không chứng minh token revoked.

Client logs/telemetry cũng là bề mặt rò rỉ. SDK không nên report raw `Authorization`, `Cookie`, token endpoint response hoặc introspection metadata vào console/analytics.

## 32. Job bất đồng bộ, WebSocket, SSE và error surfaces khác REST

Không phải mọi kiểm tra token kết thúc trong một request JSON:

- WebSocket auth tại handshake rồi tiếp tục kết nối; cần reauthorization/expiry policy.
- SSE/streaming có thể giữ kết nối lâu hơn access token lifetime.
- Job được tạo bởi một authenticated user nhưng chạy nhiều giờ sau.
- Queue worker có service identity riêng thay vì access token của request gốc.
- gRPC có status/trailers, không đồng nhất HTTP `WWW-Authenticate`/JSON với REST.

**Không serialize `OAuth2AuthenticatedPrincipal`, `SecurityContext` hay raw Bearer vào queue payload** để dễ debug khi task lỗi. Trả job error theo record ID an toàn sau khi **kiểm ownership/tenant** của người query:

```json
{
  "job_id": "job-178",
  "state": "failed",
  "code": "not_authorized",
  "support_ref": "case-9af2"
}
```

`support_ref` không được là “mật khẩu” cho phép ai có ID ấy đọc log nội bộ. Không tiết lộ actor/tenant khác thông qua polling status, batch count hay error messages.

## 33. Không tiết lộ khác với không kiểm chứng

Anti-pattern:

```java
// SAI: dùng lỗi AS làm lý do cho phép token chưa xác minh.
catch (Exception ex) {
    return principalWithScope("SCOPE_orders:read");
}
```

Ba mục tiêu độc lập:

1. **Correctness:** Không cấp `Authentication` từ token inactive/unknown, expired/wrong audience hoặc sender proof sai.
2. **Confidentiality:** Không lộ credential/PII/AS metadata/stacktrace trong response và telemetry.
3. **Availability:** Timeout, retry, cache, bulkhead/circuit breaker hữu hạn; outage không lan rộng.

Một dịch vụ có thể che stacktrace rất tốt **nhưng fail-open**: vẫn không an toàn. Hoặc fail-closed nhưng dump token trong APM: cũng không an toàn.

## 34. Lỗi đã authenticated vẫn có thể lộ dữ liệu tenant khác

```text
Token: sub=user-a; tenant_id=tenant-a; scope=orders:read
GET /tenants/tenant-b/orders/42
Bad error: "Order 42 belongs to bob@tenant-b.example"
```

Đây là cross-tenant information disclosure dù request nhận HTTP 403.

- Enforce audience/tenant trước handler.
- Query theo trusted tenant + owner/ACL, không lấy record toàn cục rồi “kiểm và báo lỗi”.
- Với object mà caller không được biết tồn tại, cân nhắc **404 generic** theo policy.
- Pagination/count/filter suggestions cũng không lộ đối tượng tenant khác.
- Không trả `owner_email`, required private role, allowed tenant list, fraud state hay full user profile trong error.
- Chọn response equivalence class nhất quán, không chỉ chỉnh status.
- Domain audit có thể ghi reason code internal, nhưng retention/ACL/PII đều phải review.

**Đủ scope chưa chắc đủ object permission; 403 chưa chắc đã kín thông tin.**

## 35. mTLS/DPoP: proof failure không được phơi key metadata

Sender-constrained opaque tokens dùng mTLS (RFC 8705) hoặc DPoP (RFC 9449) có thể chứa `cnf` metadata. Khi proof sai:

- Không trả thumbprint chứng chỉ đã bound, serial numbers, private key info, `cnf.jkt`, replay `jti` database.
- Không log raw DPoP proof JWT hoặc client certificate private key.
- Không coi một introspection cache hit là sender proof cho request mới.
- Với DPoP nonce challenges, phải tuân đúng protocol profile: **nonce do server gửi có thể là public protocol value cần thiết**, không tự xóa nó chỉ vì sợ disclosure; bảo vệ chống replay và không lộ private keys.
- Token wrong audience/tenant vẫn deny dù sender proof hợp lệ.

Sender authentication, audience binding, scope authorization và object ACL là các lớp khác nhau.

## 36. Error của issuer, audience, scope, expiry và revocation

| Internal reason | Public response phù hợp | Điều không nên lộ |
|---|---|---|
| Expired `exp` | 401 `invalid_token` | Expiry exact, user/session state |
| AS `active:false` | 401 `invalid_token` | Revoked vs nonexistent vs not-allowed |
| Issuer/trust mismatch | 401 generic credential unacceptable | Allowed issuers, AS routing |
| Wrong audience | 401 generic credential unacceptable | Intended recipient/tenant |
| Missing scope trên verified principal | 403 `insufficient_scope` | Internal/admin role graph |
| Tenant mismatch | 401/403 theo validation stage | Tenant registry/membership |
| Object ACL denied | 403/404 theo anti-enumeration policy | Owner/existence/data |
| AS timeout/RS credential failure | Dependency unknown; custom 503 nếu có | AS URL, Basic secret, stacktrace |
| Introspection cache expired | Revalidate/fail closed | Cache key/state/TTL internals |

**Không vì muốn che `aud` mà bỏ bước validate audience**. Cũng không tự parse opaque token string thành JWT claims khi AS timeout.

## 37. STRIDE: error path cũng là attack surface

| Loại | Tình huống | Phòng vệ |
|---|---|---|
| Spoofing | Caller giả `X-User`/`X-Tenant` rồi nhận error tiết lộ user | Verified identity + trusted routing |
| Tampering | Inject quote/newline vào `error_description` | Allowlisted fixed header values |
| Repudiation | Không có audit/request ID | Restricted correlation + trusted IDs |
| Information disclosure | AS body/Basic/token trong 401 | Safe schema and logs |
| Denial of Service | Millions invalid tokens kích log/full stacktrace | Rate limits, bounded logging |
| Elevation of privilege | AS timeout fallback principal | Fail closed, typed outcomes |
| Timing oracle | Valid/invalid token có latency/sizes khác nhau | Rate limits, response equivalence review |
| Cross-tenant disclosure | 403 tiết lộ owner của Order B | Object ACL + generic errors |
| Header confusion | AS `WWW-Authenticate` được forward ra client | Sanitize at RS/edge |
| Config downgrade | Production debug profile bật raw body log | Startup/config tests |

**Không xem threat model này là toàn diện cho một AS vendor**; đánh giá theo client types, realms, caching, gateway, identity providers và data classifications thực tế.

## 38. Case study A — `error_description` làm lộ raw token

**Bối cảnh giả định:** HTTP client ném:

```text
Introspection failed for token=opaque-a47f...
POST https://auth.internal.example/introspect
HTTP 401: invalid_client
```

Developer ghép thẳng `ex.getMessage()` vào `WWW-Authenticate`.

**Tác động:** Raw Bearer leak qua response header và proxy log; AS internal URL lộ; `invalid_client` (RS credential) bị gắn sai thành `invalid_token` (user credential), gây refresh/logout không cần thiết.

**Khắc phục:**

1. Phân biệt `AS_CLIENT_AUTH_FAILURE` với `VERIFIED_INACTIVE` tại adapter.
2. Không dùng exception message trong public header/body.
3. Fail closed; có thể trả safe dependency status theo custom mapping.
4. Ghi restricted audit: logical AS ID, request ID, category, duration.
5. Rotate RS client credentials nếu đã lộ trong logs.
6. Test body/header/log capture bằng synthetic token.
7. Không redirect/copy token sang AS diagnostic URL hoặc ticket.

## 39. Case study B — AS tiết lộ revoked/nonexistent/user identity

AS debug trả:

```json
{
  "active": false,
  "reason": "revoked_by_admin",
  "username": "alice@example.com",
  "tenant_id": "tenant-b",
  "revoked_at": "2026-12-01T08:30:00Z"
}
```

Một RS credential bị lộ hoặc một RS ít tin cậy truy vấn tokens để tìm **token đã tồn tại**, user/tenant và lý do revoked. **RFC 7662 khuyến nghị không kèm metadata thêm khi `active:false`**, và đòi endpoint introspection có authorization.

**Sửa:**

- AS trả `{"active":false}` cho inactive/nonexistent/not-authorized token, không reason/PII.
- Introspection caller cần auth, permission to introspect token, throttling và audit.
- Không dùng endpoint introspection làm admin diagnostic API.
- Hệ thống support có kênh riêng RBAC/ABAC, không cần raw token trong URL.
- Test AS phản hồi tối giản cho expired/revoked/unknown/wrong-RS-context.

## 40. Case study C — 403 làm lộ dữ liệu khách hàng khác

Token A gọi Order B; API trả:

```json
{
  "code": "forbidden",
  "message": "Order belongs to tenant-b",
  "owner_email": "bob@customer-b.example",
  "required_role": "TENANT_B_FINANCE_ADMIN"
}
```

Dù không trả record Order, đây là **cross-tenant disclosure**.

**Khắc phục:**

1. Validate token tenant/audience trước controller.
2. Domain query có tenant predicate + ACL.
3. Nếu caller không được biết Order tồn tại, trả 404 generic theo contract.
4. Không đưa owner email/tenant private roles trong error.
5. Kiểm cả pagination/count/search/export error response.
6. Test `T_A → B` không có business side effect hoặc thông tin B.
7. Lưu audit reason theo quyền hạn nội bộ, không log nguyên object.

## 41. Case study D — AS outage thành 401 gây refresh storm

**Giả định:** AS không reachable, RS fail closed với 401 do authentication error mặc định. SDK hiểu mọi 401 là expired, gọi refresh/token endpoint liên tục.

```mermaid
flowchart LR
    AS["AS unavailable"] --> RS["RS cannot verify token"]
    RS --> E["Generic 401"]
    E --> SDK["Client assumes token expired"]
    SDK --> REF["Refresh attempts multiply"]
    REF --> LOAD["AS load and session churn"]
    LOAD --> AS
```

**Sửa:** RS luôn không cấp principal unknown; nếu cần thông báo dependency outage, phải có **typed custom 503 mapping** được test qua filter chain (không mặc định Spring đã làm). Client không refresh vô hạn vì mọi 401; bounded retries, circuit breaker, sensible timeouts. Cache introspection verified còn hạn có thể dùng theo risk policy nhưng không stale-while-error vô hạn. Khi AS hồi phục, đo revoke enforcement lag và session behavior.

**Bài học:** Che secrets không đồng nghĩa dùng sai status; lỗi mơ hồ có thể gây overload và tăng telemetry chứa tokens.

## 42. Kiến trúc kiểm thử: phải quan sát bốn bề mặt

Một test chỉ có:

```java
.andExpect(status().isUnauthorized())
```

**không đủ** chứng minh không lộ chi tiết nhạy cảm. Một status 401 có thể đi kèm body chứa raw token, header `WWW-Authenticate` chứa stacktrace hoặc proxy log ghi request credentials.

### Bốn bề mặt kiểm thử

| Bề mặt | Cần assert |
|---|---|
| **HTTP status/body** | Semantics đúng, generic message, không raw token/PII/metadata |
| **Response headers** | Bearer challenge chuẩn, không dynamic `error_description`, no unsafe `Location`/debug |
| **Application/proxy/APM telemetry** | Request/auth headers, POST form, exception message được che trước export |
| **Authorization side effects** | Request bị từ chối không chạy handler/DB write; AS failure không sinh principal |

### Canaries tổng hợp

Dùng dữ liệu **không có giá trị production** nhưng dễ tìm:

```text
Raw Bearer token:
  canary-opaque-TOKEN_SHOULD_NOT_APPEAR_6df2

AS client credential:
  canary-as-client-secret-DO_NOT_LOG_4a91

User/tenant metadata:
  canary-alice@example.invalid
  tenant-sensitive-canary-d48a

Exception message:
  SOURCE_EXCEPTION_SHOULD_NEVER_LEAVE_SERVER_81ac

AS private endpoint:
  https://introspection-private.canary.invalid:9443
```

Sau mỗi test, scan **response body, all response headers, sanitized log sink, trace exporter, proxy access log test output** để xác nhận canary không xuất hiện. Không dùng real tokens rồi “ẩn sau test environment”, bởi CI logs/artifacts cũng có thể có nhiều người xem.

### Không nhầm “không log” với “không có audit”

Một `request_id` ngẫu nhiên, low-cardinality `error_class` và logical service ID có thể giúp chẩn đoán; không cần raw token. Kiểm log volume khi hàng triệu invalid tokens để tránh memory/log DoS.

## 43. MockMvc với raw Bearer: kiểm response không echo token

Để thử đường authentication thật qua Spring Security filter, gửi **raw Authorization header** thay vì `opaqueToken()` post-processor. Dùng test configuration có introspector ném `BadOpaqueTokenException` chứa một chuỗi canary nhạy cảm, rồi assert public response không echo exception.

Ví dụ **pseudocode JUnit/Spring Test**:

```java
// PSEUDOCODE: Spring Boot test setup, Mockito mock bean, MockMvc,
// imports AssertJ, Matchers and application SecurityFilterChain required.
// The mock introspector must be the one actually used in the chain.

@Test
void invalidTokenNeverLeaksSecretOrExceptionDetails() throws Exception {
    String token = "canary-opaque-TOKEN_SHOULD_NOT_APPEAR_6df2";
    String forbiddenDetail =
        "SOURCE_EXCEPTION_SHOULD_NEVER_LEAVE_SERVER_81ac";

    when(introspector.introspect(token))
        .thenThrow(new BadOpaqueTokenException(
            "Invalid token " + token + " " + forbiddenDetail));

    mockMvc.perform(get("/api/orders/42")
            .header("Authorization", "Bearer " + token))
        .andExpect(status().isUnauthorized())
        .andExpect(result -> {
            String body = result.getResponse().getContentAsString();
            String challenge =
                result.getResponse().getHeader("WWW-Authenticate");
            String combined = body + " " + challenge;

            assertThat(combined).doesNotContain(token);
            assertThat(combined).doesNotContain(forbiddenDetail);
            assertThat(combined).doesNotContain("client_secret");
            assertThat(combined).doesNotContain("SQLException");
        });

    verify(introspector).introspect(token);
    verify(orderService, never()).readOrder(anyString());
}
```

**Lưu ý nghiêm túc:** Nếu app dùng `BearerTokenAuthenticationEntryPoint` mặc định nhưng wrapper tự tạo `BearerTokenError` với `error_description` chứa token, test **có thể FAIL**; đó chính là bug cần tìm. Mẫu handler generic `SafeJsonBearerEntryPoint` ở mục 21 không echo exception. Không chỉnh test để bỏ qua challenge khi thấy leak.

### Test missing Bearer

```text
Given: protected Orders route
When: GET /api/orders/42 without Authorization
Then:
  401
  WWW-Authenticate uses safe Bearer challenge
  no token-specific error details
  introspector called 0 times
  domain handler called 0 times
```

Nếu route được public theo policy riêng, kỳ vọng khác; đừng dùng test missing Bearer trên public endpoint để đánh giá auth.

## 44. Test phân biệt `active:false`, AS HTTP 401 và timeout

Một AS test stub giúp mô phỏng **kết quả thực**:

### Trường hợp A — AS trả verified inactive

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Expected:

```text
RS:
  no principal
  public 401 invalid_token class
  no reason revoked/nonexistent/tenant-leak
  no order side effect
  internal outcome=VERIFIED_INACTIVE
```

### Trường hợp B — AS credential sai

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
```

Expected:

```text
RS:
  no principal
  no echo AS 401 body or WWW-Authenticate to client
  internal=AS_CLIENT_AUTH_FAILURE
  public dependency-safe error according to app contract
  no claim user access token expired
```

### Trường hợp C — AS read/connection timeout

```text
RS -> AS: no authenticated introspection response received
Classification: AS_UNAVAILABLE
No principal
Potential 503 with custom mapping; default status is framework-dependent
Body/header: no introspection URL, token, TLS/SocketException details
```

### Trường hợp D — AS returns malformed active

```json
{"active":"true","sub":"canary-alice@example.invalid"}
```

Expected: Strict schema validation refuses response, **no authenticated principal**, no metadata echoed; no coerce string `"true"` into boolean.

**Đừng dùng một AS stub trả `active:false` để test AS outage**: đó là một phản hồi OAuth thành công, không phải network failure. Dùng đúng tầng fault injection.

## 45. Test proxy, APM và headers với canary scanner

Unit tests cho logger Java chưa chứng minh gateway/APM không gửi token. Cần một test topology:

```mermaid
flowchart LR
    T["Synthetic test traffic with canaries"] --> G["Test gateway / ingress"]
    G --> RS["Spring Resource Server"]
    RS --> AS["Synthetic AS HTTP stub"]
    G --> CAP["Captured safe proxy log fixture"]
    RS --> LOG["Captured app log fixture"]
    RS --> TRACE["Captured tracing collector fixture"]
    CAP --> SCAN["Canary absence scan"]
    LOG --> SCAN
    TRACE --> SCAN
    RS --> HTTP["Captured public response"]
    HTTP --> SCAN
```

### Test procedure

1. Cấp synthetic token `T` có chuỗi độc nhất không dùng production.
2. AS stub gửi response `active:false`, malformed JSON, HTTP 401/5xx hoặc timeout.
3. Gửi request qua **đúng ingress/gateway và security chain** như production.
4. Lưu body/headers của HTTP response, proxy/app logs, APM/trace exports vào **test artifact được bảo vệ**.
5. Quét exact canaries cho token, AS client credential, email/tenant, exception message, private AS URI.
6. Với nonsecret `request_id`, xác nhận event có thể correlate **trong restricted observability**, không phải public log lookup.
7. Assert status/body/header semantics, không chỉ absence.
8. Confirm no unexpected `Location` redirects, `Set-Cookie` secrets, `Server-Timing` AS details.
9. Với async logs/collector, test harness cần flush/await bounded completion; không kết luận “không có leak” trước khi exporter chạy.
10. Test log retention/access policy và không bật raw HTTP capture khi deploy.

**Không lấy “regex remove bearer” làm bằng chứng duy nhất.** Value có thể nằm trong Base64 Basic, URL encoding, JSON escaping, form encoding, stacktrace hoặc binary spans. Defense-in-depth tốt hơn là **không thu thập field đó từ đầu**.

## 46. Ma trận 100 tình huống kiểm thử lỗi không lộ chi tiết

Các ca dưới đây là **mục tiêu kiểm thử cần hiện thực ở tầng phù hợp**. Một phần thử HTTP, phần khác thử AS, gateway, telemetry, config và security incident. Không giả mọi Spring Boot version có status giống nhau; bất biến là **không để lộ thông tin không được phép và không cấp quyền sai**.

| # | Tình huống | Kỳ vọng an toàn |
|---:|---|---|
| 1 | Không Authorization ở protected API | 401 + safe Bearer challenge |
| 2 | Authorization chứa random opaque token | 401 generic, không echo token |
| 3 | Bearer token đã revoked | Không công khai lý do revoke |
| 4 | Bearer token expired | Không tiết lộ chính xác `exp` nếu không cần |
| 5 | Token không tồn tại trong AS | Không công khai `exists:false` |
| 6 | Token từ issuer lạ | Không lộ allowlist issuers |
| 7 | Token Orders gửi Billing | Không lộ intended audience Orders |
| 8 | Tenant A token gửi tenant B | Không lộ tenant B membership/owner |
| 9 | Bearer malformed duplicate | `invalid_request` phù hợp, không echo raw inputs |
| 10 | Thiếu Bearer, URL có token query ngoài policy | Parser không dùng query vô ý, no log |
| 11 | Bearer header quá dài | Reject/bound, không dump header |
| 12 | Bearer chứa quote/newline payload | Không header injection |
| 13 | Header Authorization lặp nhiều lần | Reject ambiguous, không echo |
| 14 | Không có Bearer trên public route | Public behavior đúng, không AS call |
| 15 | Public route có invalid Bearer | Test filter behavior, không lộ token |
| 16 | AS `200 {"active":false}` | RS 401 generic invalid token |
| 17 | AS `active:false` vì revoked | AS không kèm metadata/why |
| 18 | AS `active:false` vì nonexistent | AS response tương đương |
| 19 | AS `active:false` vì RS not allowed | Không công bố token existence |
| 20 | AS `active:"false"` string | Reject malformed, no principal |
| 21 | AS `active:"true"` string | Reject, không coerce |
| 22 | AS JSON không có `active` | Protocol error, fail closed |
| 23 | AS JSON có extra PII khi inactive | AS contract test fail |
| 24 | AS HTTP 401 vì RS secret sai | Không map sang token expired |
| 25 | AS HTTP 401 có WWW-Authenticate chứa AS realm | Không forward AS header |
| 26 | AS HTTP 403 caller denied | Dependency/policy error, no token leak |
| 27 | AS HTTP 429 rate limit | Fail closed, không lộ quota detail |
| 28 | AS HTTP 500/503 | Unknown, no principal |
| 29 | AS connect timeout | Không expose URL/IP/SocketException |
| 30 | AS read timeout | Không expose response body/secret |
| 31 | AS DNS failure | Không expose internal hostname |
| 32 | AS TLS handshake failure | Không expose certificate details/RS credential |
| 33 | AS trả malformed JSON containing canary | Không echo raw response |
| 34 | AS response có invalid aud | Generic deny, no allowed-aud list |
| 35 | AS response có wrong issuer | Generic deny, no AS discovery |
| 36 | Active token nhưng `exp` quá hạn | Deny, no exact expiry disclosure |
| 37 | Active token nhưng `nbf` tương lai | Deny, no internal timestamps |
| 38 | Active token thiếu scope | 403 semantics, no private role graph |
| 39 | Scope challenge `scope` public documented | Chỉ show allowed public scope |
| 40 | Scope challenge admin-only | Không enumerate privileged scopes |
| 41 | Error description từ `exception.getMessage()` | Security test detect leak |
| 42 | Error description có raw token canary | Security test fail |
| 43 | Error description có email/tenant | Security test fail |
| 44 | Error URI dùng untrusted Host | Không xuất attacker-controlled link |
| 45 | Error URI tới AS internal URL | Security test fail |
| 46 | Realm dùng internal AS cluster name | Security test fail |
| 47 | Realm hardcoded safe public alias | Pass |
| 48 | Header có CRLF injected content | Không response splitting |
| 49 | `Location` redirect chứa token | Security test fail |
| 50 | `Set-Cookie` error chứa Bearer | Security test fail |
| 51 | 403 domain ACL nhưng body lộ object owner | Security test fail |
| 52 | 404 hidden resource nhưng count leak | Test fail |
| 53 | Tenant suspended error lộ fraud reason | Generic deny |
| 54 | User disabled error lộ email/phone | Generic deny |
| 55 | Wrong tenant token và wrong object ID | Không lộ existence của B |
| 56 | Admin endpoint error liệt kê available roles | Security test fail |
| 57 | 401 body serialize full principal | Security test fail |
| 58 | 403 body serialize `SecurityContext` | Security test fail |
| 59 | 500 body chứa stacktrace | Security test fail |
| 60 | 500 body chứa SQL statement | Security test fail |
| 61 | Spring Boot debug profile trên production | Config/startup test chặn |
| 62 | Custom `@RestControllerAdvice` echo exception | Test detect leak |
| 63 | Security filter exception ngoài controller advice | Integration test handlers |
| 64 | Bearer entry point custom không có challenge | RFC contract regression |
| 65 | Bearer entry point generic thiếu `error` khi invalid | Review RFC SHOULD/privacy policy |
| 66 | AccessDeniedHandler gán insufficient_scope cho ACL deny | Semantics test fail |
| 67 | Scope thiếu nhưng app trả 401 logout | Status contract regression |
| 68 | AS outage nhưng 401 khiến refresh storm | SDK bounded retry test |
| 69 | AS outage custom 503 mapping | No principal, safe response |
| 70 | AS outage fallback fake principal | Critical security test fail |
| 71 | Positive cache hit còn TTL | Resource policy/ACL vẫn enforce |
| 72 | Positive cache entry quá `exp` | Deny, không stale allow |
| 73 | Unknown AS error cached như active=true | Critical test fail |
| 74 | Negative caching tạo existence oracle | Rate/timing security review |
| 75 | Invalid token spam làm log storm | Bounded logging/rate limit |
| 76 | Retry headers có AS private hostname | Security test fail |
| 77 | HTTP edge access log ghi Authorization | Log canary scan fail |
| 78 | Gateway log full query `access_token=` | Log canary scan fail |
| 79 | Proxy log `Proxy-Authorization` | Leak scan fail |
| 80 | AS access log ghi POST introspection body | Leak scan fail |
| 81 | App log `log.error("...", ex)` chứa token | Diagnostic redaction fail |
| 82 | APM captures request/response body | Collector leak scan fail |
| 83 | APM span includes `http.request.header.authorization` | Leak scan fail |
| 84 | APM exception.message includes AS client secret | Leak scan fail |
| 85 | Metrics label chứa raw token | Security/cardinality test fail |
| 86 | Metrics label chứa full email/subject | Privacy test fail |
| 87 | MDC/baggage chứa access token | Test fail |
| 88 | request_id do client nhập quá dài/newline | Validate/regenerate safe ID |
| 89 | request_id cho phép public log lookup | Access-control test fail |
| 90 | Support ticket chứa raw Bearer | Secure incident process detect |
| 91 | CI artifact chứa synthetic secret canary | Scanner detect unauthorized artifact |
| 92 | mTLS-bound token sender cert wrong | Deny, không leak correct thumbprint |
| 93 | DPoP-bound token proof invalid | Deny, không leak key metadata |
| 94 | DPoP nonce challenge đúng protocol | Không phá legitimate client flow |
| 95 | Streaming/job error chứa principal object | Redaction test fail |
| 96 | Cross-tenant job status lộ tenant khác | ACL deny |
| 97 | CDN caches 401 with private response | No-store/edge policy test |
| 98 | Multiple `SecurityFilterChain`, one unsafe handler | Route-by-route regression |
| 99 | AS HTTP client secret rotated, logs contain old secret | Incident/rotation and leak scan |
| 100 | Production bật allow-all introspector during outage | Startup/security test chặn |

### Tiêu chí nghiệm thu chung

```text
For every rejected request:
  protected resource handler MUST NOT run unless authorized
  response status/challenge MUST meet documented semantics
  public headers/body MUST NOT contain token, RS secret, PII, AS data
  logs/traces/metrics/proxy MUST NOT contain protected canaries
  invalid vs unknown MUST be differentiated internally
  unknown MUST NOT produce authenticated principal
  request IDs MUST NOT grant access to restricted logs
```

**Không dùng mục tiêu “không có lỗi 401” làm chỉ số chất lượng duy nhất.** Một 401 an toàn tốt hơn 200 được cấp sai quyền; một 503 không làm lộ dữ liệu tốt hơn 401 chứa raw token; và 403 phải không làm lộ object của tenant khác.

## 47. Runbook phát hiện rò rỉ từ error response hoặc telemetry

### Bước A — Xác định disclosure ở bề mặt nào

```text
Unexpected secret or PII found?
  |
  +-- Public HTTP body?
  +-- WWW-Authenticate / Location / Set-Cookie / X-Debug header?
  +-- Gateway / CDN / WAF access log?
  +-- Spring app log or exception stacktrace?
  +-- APM/trace/span attributes?
  +-- AS introspection response or access log?
  +-- Support ticket / CI artifact / crash dump?
```

**Không copy raw giá trị đã lộ vào công cụ điều tra phổ thông**. Dùng safe reference, hash/HMAC correlation theo chính sách và restricted evidence channel.

### Bước B — Đánh giá phạm vi

1. Có raw **Bearer access token** hoặc **refresh token** không? Token đã hết `exp` chưa, bị revoke chưa, có sender constraint không?
2. Có **RS introspection client secret** hoặc certificate/private key không?
3. Có user/tenant PII, role, scope, internal host, SQL schema, exception stack trace không?
4. Error được gửi đến ai? Một client authenticated hay toàn Internet?
5. Proxy/collector/backups/support tooling đã giữ copy trong bao lâu?
6. Có log sampling/retention làm bản sao nằm ở nhiều systems/regions?
7. Có thể phân biệt tokens active/revoked hoặc enumerate tenant/object qua responses không?
8. Có cần notification, data breach assessment, incident severity escalation theo chính sách/law không?

**Không hứa** đã xóa mọi bản sao chỉ vì sửa code. Các hệ thống logs/archives có lifecycle và ACL riêng.

### Bước C — Chặn rò và giữ xác thực an toàn

- Sửa public error mapper: chỉ trả allowlisted static codes, không exception messages.
- Nếu AS inactive response lộ metadata, thay bằng `{"active":false}` tối giản theo RFC 7662.
- Tắt raw HTTP capture, body/header logs, debug endpoints liên quan; audit việc tắt.
- Review gateway/CDN `WWW-Authenticate`/`Location` error handling.
- Revoke/rotate secrets/token nào bị lộ theo incident policy, không phá hệ thống bằng rotation không phối hợp.
- **Giữ fail closed** trong lúc sửa: không bật `permitAll()` hoặc fake introspector.
- Có thể tạm chặn một endpoint đang lộ thông tin bằng deny-safe rule; không expose fallback data.
- Cập nhật retention/access controls của log stores và trace vendors.
- Thêm regression tests bằng synthetic canaries với logic/phạm vi đã gây leak.

### Bước D — Điều tra nguyên nhân gốc

- Framework entry point nào đang được chain thật sử dụng?
- Lỗi xảy ra trước hay sau Spring `ExceptionTranslationFilter`?
- `@ControllerAdvice`, custom filters hay gateway đã phản chiếu `getMessage()`?
- HTTP AS client có tự log request/response body không?
- Một tracer/exporter nào ghi `url.full`, `exception.message` hoặc auth headers?
- Tại sao một **AS caller authentication failure** bị phân loại thành `invalid_token`?
- Có tenant/object data nào được truy vấn trước khi ACL chạy không?
- Code nào đã copy `scope`/`aud`/`sub` ra challenge hoặc error body?
- CI staging có config debug khác production không?
- Những thay đổi nào sau SDK/APM/gateway upgrade khiến default logging đổi?

### Bước E — Xác minh khắc phục

Chạy lại các ca trong `## 46`, đặc biệt exact canary scan xuyên proxy/APM và AS stub. Sau khi deploy, theo dõi public error distribution, client retries, AS load, cache revocation SLO, `authn/authz` denial counts và absence of credential leak. **Không chỉ check 401/403 status rồi đóng incident.**

## 48. Checklist production cho error semantics không lộ chi tiết

### Public OAuth HTTP contract

- [ ] Protected route thiếu Bearer trả challenge Bearer phù hợp RFC 6750.
- [ ] Verified invalid access token trả 401 `invalid_token` hoặc generic contract được security review.
- [ ] Malformed credential request được phân loại `invalid_request` khi thích hợp.
- [ ] Verified principal thiếu scope trả 403 `insufficient_scope` khi appropriate; không nhầm ACL deny.
- [ ] Object ACL deny trả 403/404 theo anti-enumeration policy nhất quán.
- [ ] AS outage/unknown không bị tuyên bố “token expired”, có error class riêng nếu architecture hỗ trợ.
- [ ] `WWW-Authenticate` không có raw token/secret/PII/AS URL/exception text.
- [ ] `realm` là safe public constant hoặc approved alias, không internal hostname.
- [ ] `error_description` chỉ dùng static allowlisted text nếu thật sự cần.
- [ ] `error_uri` là public approved URI, không untrusted Host/redirect.
- [ ] `scope` optional chỉ tiết lộ public documented permissions được phép.
- [ ] Body JSON/Problem Details chỉ chứa code/title/message/request ID an toàn.
- [ ] Error response có cache policy và edge routing phù hợp; private auth errors không bị shared-cache.
- [ ] Không trả full introspection response hoặc token metadata trong 401/403.
- [ ] Header values không nối chuỗi từ request/exception, tránh CRLF injection.
- [ ] Không có `X-Debug-*`, `Server-Timing`, `Location` làm lộ AS/tenant private details.

### Authorization Server introspection

- [ ] Endpoint chỉ cho authorized Resource Server callers, transport TLS đáng tin.
- [ ] AS client credentials không xuất hiện trong public responses/logs.
- [ ] Introspection request dùng POST, token trong form body bảo vệ/không log.
- [ ] `active` được parse đúng boolean theo RFC 7662.
- [ ] Inactive/nonexistent/not-authorized token có response `{"active":false}` tối giản.
- [ ] AS không trả revoked reason, `sub`, tenant, email hoặc `exp` của inactive token.
- [ ] AS HTTP 401 đối với RS credential khác semantics access token invalid.
- [ ] AS 429/5xx/timeout/schema error không được biến thành `active:true` hay `active:false` giả.
- [ ] RS chỉ dùng AS trust anchor/config allowlist; không introspect sang arbitrary URL.
- [ ] AS introspection token scanning được rate-limit/audit mà không lưu raw tokens.

### Spring Security Resource Server

- [ ] Biết `SecurityFilterChain` nào match protected endpoint; không có catch-all `permitAll()` bất ngờ.
- [ ] `OpaqueTokenIntrospector` thực sự được dùng, HTTPS/RS credentials và timeouts đúng.
- [ ] Không tự decode opaque token thành JWT claims để tạo error hints.
- [ ] `AuthenticationEntryPoint`/`AccessDeniedHandler` được wire đúng, không echo exception.
- [ ] Tránh `@ControllerAdvice` với `ex.getMessage()` cho mọi exceptions.
- [ ] Không giả `@ExceptionHandler` bắt được mọi authentication filter errors.
- [ ] Custom failure mapping dùng typed outcomes và giữ fail-closed.
- [ ] Lỗi AS dependency không tạo fake principal/`SCOPE_...`.
- [ ] Audience/issuer/exp/sender binding được enforce, dù public error che chi tiết.
- [ ] Tenant and object-level ACL vẫn chạy; 403 không rò existence/owner/role.
- [ ] Không trả `OAuth2AuthenticatedPrincipal`/`SecurityContext` nguyên object.
- [ ] Spring Boot error message/stacktrace controls được kiểm tra theo version/deployment.

### Logs/traces/privacy

- [ ] Proxy/CDN/WAF không ghi `Authorization`, `Proxy-Authorization`, `Cookie`, full query chứa credentials.
- [ ] RS logs không in `token=...` introspection body hoặc Basic RS auth.
- [ ] AS logs không in token được introspect hay PII response.
- [ ] APM/trace collector không lưu request/response auth headers/body và unsafe `exception.message`.
- [ ] Metrics labels có cardinality giới hạn, không raw token/email/full user ID.
- [ ] `traceparent`/baggage/MDC không chứa credentials/PII.
- [ ] Correlation IDs được server validate/generate, không cho public lookup audit bằng ID.
- [ ] Có restricted diagnostics với ACL, encrypted storage, time-bound retention và access audit.
- [ ] Debug/TRACE HTTP capture mặc định off ở production.
- [ ] Synthetic canary tests đi qua gateway/collector exporter.
- [ ] Support tickets/CI artifacts không chứa production secrets.
- [ ] Có quy trình revoke/rotate khi phát hiện exposure, không chỉ redaction ở response.

### Abuse resistance/operational tests

- [ ] Token brute-force/negative-cache timing được threat-model.
- [ ] Invalid-token flood không gây log DoS hoặc introspection amplification.
- [ ] Connect/read/total timeouts và bounded retry/circuit breaker có test.
- [ ] Caching chỉ dùng verified entries còn `exp`/TTL, không stale-while-error vô hạn.
- [ ] Multi-AS/multi-tenant errors không lộ trust routing/allowed audiences.
- [ ] SDK phân biệt auth errors, authz errors và AS outage, không refresh vô hạn.
- [ ] Kiểm status, body, **all headers**, logs, traces, metrics và handler side effects trên từng negative case.
- [ ] Test listener/proxy khi upgrade Spring Security, HTTP client, ingress, APM agent.
- [ ] Security review chấp nhận thông tin nào được phép công bố trong `scope`/`realm`/`error_uri`.
- [ ] Incident runbook và rollback deny-safe được tập dượt bằng synthetic credentials.

## 49. 28 câu hỏi tự kiểm tra

**1. Vì sao trả HTTP 401 không đồng nghĩa error response đã an toàn?**

Vì body/header vẫn có thể chứa raw token, PII, AS URL, stack trace hoặc logic phân biệt token có thật.

**2. Có được đưa raw opaque token vào `error_description` để người dùng debug không?**

Không. Bearer token là credential có thể replay; header cũng là public output và thường bị logs thu thập.

**3. RFC 6750 yêu cầu header nào khi protected resource không nhận credential thích hợp?**

`WWW-Authenticate` với Bearer challenge theo quy tắc RFC.

**4. Missing Bearer cần công bố `invalid_token` và lý do user không login không?**

Không. RFC 6750 khuyến nghị không kèm error code/chi tiết khi thiếu authentication information.

**5. `invalid_request` thường ứng với loại lỗi gì?**

Credential request malformed/ambiguous theo Bearer transport, thường HTTP 400, không phải “token bị revoke”.

**6. `invalid_token` ứng với những tình huống gì?**

Token expired/revoked/malformed/unacceptable theo Bearer semantics; thường 401 và không cần giải thích nguyên nhân chính xác.

**7. `insufficient_scope` có ý nghĩa gì?**

Token authenticated nhưng không có permission cần; thường 403. Không dùng mã này cho mọi object ACL denial.

**8. Có cần luôn công bố `scope` bị thiếu trong `WWW-Authenticate` không?**

Không; nó tùy chọn và nên chỉ công bố public documented scopes nếu policy cho phép.

**9. Vì sao không dùng `exception.getMessage()` làm error description?**

Exception có thể chứa token, secret, AS body/host, SQL và dữ liệu do attacker điều khiển; escape chuỗi không giải quyết disclosure.

**10. `realm` có nên là hostname AS nội bộ không?**

Không nếu nội bộ không cần công bố; dùng public realm alias cố định do server kiểm soát.

**11. RFC 7662 dùng HTTP status/body gì cho token không active khi introspection request hợp lệ?**

HTTP 200 với JSON `{"active":false}`; không mô tả revoked/nonexistent/not-authorized reason.

**12. AS trả `active:false` có chắc token đã bị revoke không?**

Không. Token có thể không tồn tại, hết hạn hoặc RS không được phép biết về nó.

**13. AS trả HTTP 401 vì RS client secret sai có nghĩa access token của user expired không?**

Không. Đó là lỗi xác thực RS→AS; RS chưa xác minh được trạng thái token.

**14. AS timeout thì public error tốt nhất luôn là 503 mặc định Spring không?**

Không có đảm bảo mặc định. Có thể custom 503 để phân biệt outage, nhưng phải có typed classification và filter integration tests; luôn fail closed.

**15. Vì sao không map mọi exception thành `active:false` để che chi tiết?**

Vì làm sai OAuth semantics: timeout/AS credential failure chỉ cho trạng thái unknown, không phải verified inactive. Nó cũng có thể làm client logout/refresh sai.

**16. Spring `@RestControllerAdvice` có bắt được mọi Bearer authentication error không?**

Không. Authentication có thể xảy ra trong Security filter chain trước controller.

**17. `BearerTokenAuthenticationEntryPoint` và `BearerTokenAccessDeniedHandler` khác nhau thế nào?**

Entry point xử lý authentication challenge/401, handler còn lại xử lý access-denied/403 theo Bearer contract; cần verify configured chain behavior.

**18. Có thể trả một static JSON 401 mà không dùng exception detail không?**

Có, nhưng vẫn giữ Bearer challenge/semantics đúng policy; nếu token invalid, RFC khuyến nghị cung cấp standard `error` khi thích hợp.

**19. Problem Details `detail` có an toàn hơn `message` tự động không?**

Không tự động. Nếu `detail` copy exception/URL, vẫn leak. Dùng fixed allowlisted content.

**20. Vì sao logs/traces là bề mặt rò rỉ dù API response đã che?**

Chúng có thể capture raw Authorization, HTTP form token, Basic RS secret, AS response/PII, exception messages, và có nhiều người xem hơn auth store.

**21. Sampling 1% HTTP bodies có là “không lưu credential” không?**

Không. Sampling chỉ giảm số trường hợp, không redaction; vẫn có thể chứa raw token ở một số traces.

**22. Metrics label theo raw token có hai nguy cơ gì?**

Credential leak/correlation và high-cardinality resource exhaustion.

**23. Request ID có được xem là chìa khóa truy cập logs không?**

Không. Nó chỉ là correlation reference; quyền xem logs phải qua authorization độc lập.

**24. Vì sao nên cân nhắc 404 cho object mà caller không được biết tồn tại?**

Để giảm object/tenant existence enumeration, nhưng phải áp dụng nhất quán với domain ACL và không rò qua count/search/timing.

**25. Token active nhưng wrong audience có thể trả lý do “dành cho Billing” không?**

Không nên cho caller không có quyền biết. Dùng generic token unacceptable, ghi internal category `WRONG_RESOURCE` nếu cần.

**26. Lỗi mTLS/DPoP proof sai có nên trả certificate thumbprint đúng để client so không?**

Không; có thể lộ binding metadata. Với DPoP nonce protocol, vẫn phải tuân challenge semantics cho client hợp lệ.

**27. Kiểm thử `opaqueToken()` của MockMvc có chứng minh introspection error redaction không?**

Không. Nó dựng Authentication giả và bỏ qua HTTP introspection. Cần raw Bearer + AS stub/failure injection và test logs/headers.

**28. Ba điều bắt buộc khi AS không xác minh được token là gì?**

Không tạo authenticated principal, không rò nội dung bí mật trong lỗi/telemetry, và xử lý dependency outage bằng timeout/retry/circuit breaker có giới hạn theo policy.

## Ghi nhớ

**Một error response là dữ liệu được công bố ra ngoài trust boundary.** Với OAuth 2.0 opaque token, bảo mật không chỉ là trả 401/403 mà là **đúng error semantics + tối thiểu hóa thông tin**. RFC 6750 định nghĩa Bearer challenge và các mã `invalid_request`, `invalid_token`, `insufficient_scope`; chỉ cung cấp những thuộc tính `realm`/`scope`/`error_description` thực sự cần theo public contract. **Không phản chiếu exception message, raw token, AS client secret, introspection metadata, PII, tenant/issuer/audience internals hay stack traces**.

**AS introspection RFC 7662 được thiết kế hạn chế token-state oracle:** với request hợp lệ và token inactive/nonexistent/not-authorized, trả `{"active":false}` mà không mô tả vì sao. AS 401 vì RS caller credentials sai, AS timeout hoặc malformed response là **lỗi không xác minh được**, không phải bằng chứng access token đã revoked/expired. Resource Server phải **fail closed**, phân loại nội bộ và chỉ trả generic public class phù hợp; 503 cần custom wiring và kiểm thử, không giả định default.

**Public error an toàn chưa đủ nếu logs/APM/proxy leak credentials**. Hãy tạo structured audit với low-cardinality categories, request ID, controls cho log/trace/CI/support; kiểm tra bằng synthetic canaries trên **body, headers, telemetry và business side effects**. Một hệ thống làm đúng phải vượt qua cả kiểm thử authorization correctness lẫn confidentiality, không fail-open khi AS outage.

### Tài liệu tham khảo

- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750), mục 2, 3 và 3.1: `WWW-Authenticate`, `invalid_request`, `invalid_token`, `insufficient_scope`, bảo vệ Bearer tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662), mục 2.2–2.3 và 4: `active:false` không tiết lộ nguyên nhân, AS caller authorization, caching và privacy.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): resource audience restriction, token security và updated threat model.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured error representation, tránh tự động expose detail/instance.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation không đồng nghĩa public reason disclosure.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705).
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof/nonce/replay protections.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection và principal/authorities.
- [Spring Security — BearerTokenAuthenticationEntryPoint API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html): Bearer challenge entry point.
- [Spring Security — BearerTokenAccessDeniedHandler API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/access/BearerTokenAccessDeniedHandler.html): handling insufficient scope/access denied.
- [Spring Security — Exception Handling](https://docs.spring.io/spring-security/reference/servlet/architecture.html): filter chain/security exception boundaries.
- [Spring Security — Testing OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` và test helpers.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): HTTP/exception attributes và safe instrumentation policy.

**Ghi chú thực thi:** Các ví dụ Spring Boot/Security cần đối chiếu BOM, servlet filter order, custom error contract, AS profile, request/response factory, TLS, logs/APM SDK và integration fixtures của dự án. Pseudocode không được coi là runnable production implementation, và static public error mẫu không tự thay thế validation issuer/audience/scope/expiry/revocation. Đây là bài viết kiến thức **STEP 4**, chưa phải kết quả **Content QA chuyên môn STEP 6**.









