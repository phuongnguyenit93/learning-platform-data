# Dual issuance: phát hành song song JWT access token và opaque access token khi migration

Một Authorization Server (AS) đang phát hành **JWT access token** có thể cần chuyển sang **opaque access token** để Resource Server (RS) xác minh trạng thái qua RFC 7662 introspection. Trong giai đoạn chuyển đổi, một số client/RS vẫn cần JWT, trong khi hệ mới cần opaque token. **Dual issuance** là chiến lược AS có khả năng phát hành cả hai dạng credential theo một migration policy được kiểm soát, để các hệ thống chuyển đổi theo từng bước.

Đây là một thay đổi lớn hơn việc thay chuỗi token. JWT thường cho phép RS xác minh chữ ký và claims tại chỗ; opaque token cần gọi AS (hoặc dùng kết quả introspection cache còn hợp lệ). Hai mô hình khác nhau về **trust boundary, thu hồi, caching, khả năng sẵn sàng, telemetry, quyền introspection và hành vi khi AS gặp sự cố**. Nếu phát hành cả hai token mà không ràng buộc rõ client, audience, scope, lifetime và resource, tổ chức có thể vô tình tạo thêm bearer credentials, mở rộng blast radius hoặc cho phép token sai loại đi vào API.

Bài **“Dual issuance”** thuộc chương **“Migration”** của mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mô-đun học cơ chế opaque access token trong OAuth 2.0, phân biệt với JWT và cách RS xác minh hiệu lực qua introspection, đồng thời quản lý scope, audience, expiration, revocation, caching và resilience. Bài này tập trung vào **phát hành song song có kiểm soát**, kiến trúc tương thích trong giai đoạn chuyển tiếp, triển khai theo từng cohort, kiểm thử, giám sát, cutover và rollback.

> **Nguyên tắc quan trọng:** Dual issuance **không phải một trường response chuẩn của OAuth 2.0 để trả hai access tokens**. OAuth 2.0 token response chuẩn có một trường `access_token`; các response extension có thể được định nghĩa nhưng cần client contract rõ ràng. Một thiết kế an toàn phải quy định token nào dành cho resource nào, client nào được nhận, RS nào chấp nhận, và cách thu hồi cả hai. **Không coi JWT và opaque token là hai chuỗi có thể thay thế tùy ý cho nhau.**

**Phạm vi ví dụ:** OAuth 2.0, RFC 6749/7662/8707/9068, Java 17, Spring Boot 3.x và Spring Security 6.5+. Các token, client, endpoint, issuer và dữ liệu trong bài là giả lập. Tên `legacy` chỉ JWT access token cũ, `opaque` chỉ access token mới. API custom/extension trong ví dụ là **hợp đồng ứng dụng minh họa**, không phải API mặc định của Spring Security hoặc một yêu cầu bắt buộc của RFC.

## 1. Dual issuance là gì?

**Dual issuance** là khả năng AS phát hành **hai token representations khác nhau** trong một migration period, thường là:

- **Legacy JWT access token:** dành cho client/RS chưa chuyển sang introspection hoặc còn phụ thuộc vào JWT claims/signature.
- **New opaque access token:** dành cho client/RS đã sẵn sàng gọi introspection và áp dụng policy mới.

Hai token có thể đại diện cho **cùng authorization context** (subject/client/grant/scope/resource) nhưng phải có **credential identity, lifetime, audience binding và trạng thái quản lý riêng**.

```mermaid
flowchart TD
    C[OAuth Client / Token Request] --> A[Authorization Server]
    A --> P[Migration Policy]
    P --> L[Legacy JWT Issuer]
    P --> O[Opaque Token Issuer]
    L --> JT[JWT Access Token]
    O --> OT[Opaque Access Token]
    JT --> R1[Legacy Resource Server]
    OT --> R2[Opaque Resource Server]
    R2 --> I[AS Introspection Endpoint]
    I --> S[(AS Token / Grant State)]
```

**Không bắt buộc** AS phải trả cả hai token cho mọi client. Policy có thể:

1. Chỉ phát JWT cho cohort legacy.
2. Chỉ phát opaque token cho cohort đã migrate.
3. Phát cả hai cho một số client/test cohort theo hợp đồng custom, với resource và usage tách biệt.
4. Phát token theo từng request/resource, để client lấy token phù hợp cho từng API.

### 1.1. Dual issuance khác dual validation

Hai khái niệm thường bị nhầm:

| Khái niệm | Hành vi của AS | Hành vi của RS |
|---|---|---|
| **Dual issuance** | Có thể phát hành JWT và opaque token | Không nhất thiết chấp nhận cả hai |
| **Dual validation** | Có thể chỉ phát một token theo policy | RS tạm thời chấp nhận JWT cũ và opaque mới |
| **Dual consumption** | Client nhận/lưu hai credential | Client thực sự chọn token đúng cho từng resource |
| **Single-format cutover** | AS chỉ phát format mới | RS đã ngừng chấp nhận format cũ |

Một tổ chức có thể cần **dual validation** mà không cần dual issuance cùng một response. Ví dụ, AS chuyển cohort client sang opaque dần, còn RS hỗ trợ JWT cũ và opaque mới trong thời gian rollout.

### 1.2. Dual issuance không có nghĩa “mọi request được cấp hai bearer tokens”

Nếu AS phát cả hai token cho mọi request, mỗi authorization grant có thể tạo thêm một bearer credential có thể bị đánh cắp/replay. Điều này làm tăng:

- Số credential phải lưu, truyền, redact và revoke.
- Cơ hội client gửi nhầm token tới API.
- Khó khăn đồng bộ scope, audience, lifetime và grant status.
- Chi phí introspection/cache và token-store.
- Số tình huống incident cần điều tra.

Chỉ dual-issue khi **có một yêu cầu tương thích cụ thể**, có owner, thời hạn và tiêu chí kết thúc.

## 2. OAuth 2.0 token response chuẩn chỉ có một `access_token`

RFC 6749 mục 5.1 định nghĩa token response với các trường tiêu chuẩn như:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT_REDACTED",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

Đây là **một access token** trong trường `access_token`. `token_type`, `expires_in` và `scope` mô tả token response theo contract.

### 2.1. Có thể thêm extension response parameters, nhưng client phải biết contract

OAuth cho phép extension response parameters theo quy tắc của protocol. Một AS có thể định nghĩa response custom như:

```json
{
  "access_token": "OPAQUE_AT_REDACTED",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "legacy_access_token": "JWT_AT_REDACTED",
  "legacy_token_type": "Bearer",
  "legacy_expires_in": 300
}
```

Đây là **custom extension**, không phải OAuth 2.0 dual-token response tiêu chuẩn. Client OAuth generic có thể **bỏ qua response fields không nhận biết**. Do đó:

- Client phải được nâng cấp để hiểu custom field và chọn token đúng.
- Phải định nghĩa token type, expiry, scope, resource/audience và refresh/revocation semantics cho từng token.
- Phải version hóa contract và test backward compatibility.
- Không đặt hai token vào cùng một chuỗi hoặc nối bằng dấu phân cách.
- Không giả sử một `expires_in` áp dụng cho cả hai nếu lifetime khác nhau.

### 2.2. Mẫu response extension có metadata rõ ràng hơn

Nếu tổ chức thực sự cần một response custom, có thể thiết kế cấu trúc tách token:

```json
{
  "access_token": "OPAQUE_AT_REDACTED",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "legacy_token": {
    "access_token": "JWT_AT_REDACTED",
    "token_type": "Bearer",
    "expires_in": 300,
    "resource": "https://legacy.example.test/orders"
  },
  "migration": {
    "contract_version": 1,
    "legacy_usage_until": "2030-03-01T00:00:00Z"
  }
}
```

Đây vẫn là **response schema do hệ thống tự định nghĩa**. `migration` metadata không thay thế validation ở RS và không được client dùng làm nguồn tin cậy để tự quyết định authorization. RS phải kiểm tra token theo policy phía server.

### 2.3. Những cách làm sai

- Trả JWT trong `access_token` và opaque token trong `refresh_token`: sai semantics, vì `refresh_token` là credential dùng với AS token endpoint.
- Trả hai token nhưng chỉ một `expires_in`, không quy định token nào được mô tả.
- Đổi `token_type` thành `JWT+Bearer` để ám chỉ cả hai: không phải cách chuẩn.
- Nhét token thứ hai vào `scope`, `id_token` hoặc một claim không liên quan.
- Trả cả hai token cho mọi client mà không kiểm tra client capability.
- Để client tự chọn `audience` hoặc token format từ header không đáng tin.

## 3. Những pattern triển khai dual issuance

Không có một pattern duy nhất cho mọi hệ thống. Hãy chọn theo số lượng clients, resource servers, khả năng AS và mức độ tương thích cần duy trì.

### 3.1. Pattern A — Phát token theo từng client cohort (khuyến nghị mặc định)

```mermaid
flowchart TD
    C1[Legacy Client] --> T1[Token Request]
    C2[Modern Client] --> T2[Token Request]
    T1 --> P[AS Migration Policy]
    T2 --> P
    P -->|Legacy cohort| J[Issue JWT AT]
    P -->|Migrated cohort| O[Issue Opaque AT]
    J --> R1[Legacy RS]
    O --> R2[Opaque RS + Introspection]
```

AS vẫn có thể hỗ trợ cả hai format trên toàn hệ thống, nhưng **mỗi token request chỉ nhận một format** theo registration/policy. Ưu điểm:

- Giữ token response chuẩn.
- Client chỉ lưu một AT cho mỗi resource request.
- Dễ xác định cohort, owner và rollback.
- Giảm nguy cơ client gửi nhầm token.

Đây thường là cách bắt đầu migration an toàn nếu mục tiêu là chuyển client dần từ JWT sang opaque.

### 3.2. Pattern B — Phát token theo resource/audience

Một client có thể gọi nhiều APIs với resource boundaries khác nhau:

```text
Client
  -> token request for resource=orders
  -> opaque AT for Orders API

Client
  -> token request for resource=legacy-reporting
  -> JWT AT for Legacy Reporting API
```

RFC 8707 Resource Indicators hỗ trợ chỉ định resource trong token request nếu AS triển khai extension đó. AS có thể áp policy phát format phù hợp **theo resource registration**. Mỗi response vẫn trả một access token.

Không mặc định mọi AS hỗ trợ RFC 8707; kiểm tra metadata, endpoint contract và registration.

### 3.3. Pattern C — Hai token trong custom response

```text
One custom token response:
  access_token = opaque
  legacy_access_token = JWT
```

Chỉ dùng khi có **lý do tương thích mạnh**, client/server đều được nâng cấp, và schema extension được version hóa. Phải định nghĩa:

- Token nào là primary/canonical.
- Mỗi token gắn resource/audience nào.
- Token nào dùng cho endpoint nào.
- Scope có giống nhau hay hẹp hơn?
- Expiration/refresh/revocation có độc lập không?
- Nếu một token được phát hành thành công nhưng token kia thất bại, response/transaction xử lý thế nào?
- Client cũ bỏ qua extension thì vẫn dùng token chuẩn ra sao?

Rủi ro chính: client có thể gửi JWT vào opaque-only RS hoặc ngược lại, và hai credential cùng quyền có thể tăng attack surface.

### 3.4. Pattern D — Hai token requests độc lập

Client gọi token endpoint hai lần với **resource/client/policy rõ ràng**, mỗi response nhận một AT. Đây không phải một atomic dual-issuance operation. Có thể có:

- Hai lifetimes khác nhau.
- Hai scopes khác nhau.
- Hai grant/consent checks.
- Một request thành công, request kia thất bại.
- Hai refresh/re-authorization flows khác nhau.

Client phải xử lý partial success và không dùng token từ resource này cho resource kia.

### 3.5. Chọn pattern

| Tiêu chí | Cohort | Resource-specific | Custom dual response | Hai token requests |
|---|---|---|---|---|
| Giữ token response chuẩn | **Có** | **Có** | Không, cần extension | **Có** |
| Một response có hai AT | Không | Không | Có | Không |
| Client cũ tương thích | Tốt nếu policy giữ format cũ | Tốt theo resource | Chỉ khi bỏ qua extension và token chính tương thích | Thường tốt |
| Token/resource isolation | Theo cohort | **Rõ nhất** | Phải định nghĩa rõ | Rõ nếu request tách |
| Partial success | Không áp dụng trong một response | Theo từng request | Phải định nghĩa transaction semantics | Có |
| Complexity | Thấp–vừa | Vừa | Cao | Vừa |

**Khuyến nghị:** Ưu tiên cohort hoặc resource-specific issuance. Chỉ chọn custom dual response nếu client contract thật sự cần hai token trong cùng một lần giao tiếp.

## 4. Authorization context của hai token phải được so sánh rõ

Nếu AS phát JWT và opaque token từ cùng một grant, đừng giả định chúng tương đương chỉ vì cùng `sub`. Cần so sánh:

| Thuộc tính | Legacy JWT | New opaque AT | Yêu cầu migration |
|---|---|---|---|
| Issuer | `iss` legacy issuer | AS issuer/introspection context | Cùng trust domain hoặc explicit mapping |
| Subject | `sub` | `sub` từ introspection | Mapping ổn định, không chỉ dựa chuỗi ID |
| Client | `client_id`/claim | `client_id` metadata | Cùng client registration hoặc mapping |
| Audience | `aud` | `aud` từ introspection | Không rộng hơn resource cần |
| Scope | `scope`/authorities | `scope` metadata | Không cấp rộng hơn legacy policy |
| Expiration | `exp` | `exp` hoặc AS token state | Lifetime theo policy riêng |
| Revocation | JWT thường khó revoke tức thời nếu stateless | AS state/introspection | Không giả định đồng nhất |
| Token ID | `jti` có thể có | Opaque identifier nội bộ | Không dùng làm public metric label |
| Sender binding | `cnf`/profile nếu có | `cnf`/introspection metadata nếu có | Giữ nguyên PoP controls |

### 4.1. Least privilege khi phát hành hai format

Một quy tắc an toàn là **opaque token không được có scope/audience rộng hơn JWT legacy chỉ vì migration tiện lợi**. Nếu muốn thu hẹp quyền, làm rõ behavior với client và test endpoint.

Ví dụ:

```json
{
  "legacy_jwt": {
    "aud": "https://api.example.test/orders",
    "scope": "orders:read orders:write",
    "expires_in": 900
  },
  "new_opaque": {
    "aud": "https://api.example.test/orders",
    "scope": "orders:read",
    "expires_in": 600
  }
}
```

Đây là policy có thể hợp lệ nếu business chấp nhận việc client mới chỉ có read access. Nhưng không được âm thầm phát opaque token thiếu scope rồi quy lỗi cho introspection; migration contract cần thông báo quyền thay đổi.

### 4.2. Không đồng nhất subject chỉ bằng `sub`

Hai issuer có thể dùng cùng `sub=123` cho hai principal khác nhau. Nếu legacy và new issuer khác nhau, mapping cần namespace:

```text
principal_key = issuer_alias + subject_namespace + subject_id
```

Không gộp account hoặc tenant chỉ vì hai token có cùng subject string. Nếu AS giữ cùng issuer nhưng thay format, cần xác minh semantics của `sub` vẫn ổn định.

## 5. Mô hình dữ liệu issuance: grant chung, token records riêng

AS nên quản lý **authorization grant** và **access-token representations** theo cách không làm lẫn identity/trạng thái.

```mermaid
erDiagram
    AUTHORIZATION_GRANT ||--o{ ACCESS_TOKEN_RECORD : issues
    OAUTH_CLIENT ||--o{ AUTHORIZATION_GRANT : owns
    RESOURCE ||--o{ ACCESS_TOKEN_RECORD : targets
    AUTHORIZATION_GRANT {
      string grant_id
      string client_id
      string subject_ref
      string state
      datetime created_at
      datetime revoked_at
    }
    ACCESS_TOKEN_RECORD {
      string token_record_id
      string grant_id
      string format
      string resource_id
      string scope_set
      datetime issued_at
      datetime expires_at
      string state
    }
```

Đây là **mô hình logic minh họa**, không phải schema chuẩn OAuth. Một grant có thể cấp nhiều AT theo resource, nhưng mỗi AT phải có:

- Token record/identifier riêng.
- Format (`jwt` hoặc `opaque`) và issuance policy version.
- Audience/resource và scope đã được phê duyệt.
- Issued-at/expiry, trạng thái active/revoked.
- Sender binding nếu có.
- Link đến grant/session để áp dụng revocation policy.

### 5.1. Không dùng cùng một token identifier cho hai representations

JWT có thể có `jti`; opaque token có thể được tra cứu bằng HMAC digest/record ID. Không tái sử dụng cùng `jti` hoặc raw token value cho cả hai dạng. Nếu cần correlation nội bộ, AS có thể gắn **grant ID hoặc issuance operation ID** trong event store riêng, nhưng không đưa nó vào bearer response hoặc metric labels tùy tiện.

### 5.2. Trạng thái grant và token phải được định nghĩa

Ví dụ:

```text
Grant G1:
  state = ACTIVE

Token J1:
  format = JWT
  state = ACTIVE
  expires_at = T+15m

Token O1:
  format = OPAQUE
  state = ACTIVE
  expires_at = T+10m
```

Nếu grant G1 bị revoke, AS cần quy định ảnh hưởng lên J1/O1 và refresh token family. O1 có thể được RS từ chối ngay qua introspection; J1 **không tự mất hiệu lực ở một RS chỉ verify chữ ký offline**, trừ khi RS còn có revocation mechanism, introspection hoặc denylist. Vì vậy migration không được tuyên bố hai token có cùng revocation latency nếu validation paths khác nhau.

### 5.3. Transactional issuance và partial failure

Nếu custom dual response yêu cầu tạo cả J1 và O1:

1. AS xác thực client/grant/consent một lần theo policy.
2. AS tính scope/resource/lifetime riêng cho từng representation.
3. AS tạo records/claims trong transaction hoặc có trạng thái issuance operation có thể reconcile.
4. Chỉ trả response khi các token cần thiết đã được tạo và trạng thái nhất quán.
5. Nếu một token tạo thành công, token kia thất bại, AS phải revoke token đã tạo hoặc trả partial-result contract được định nghĩa trước.

**Không trả HTTP 200 với một nửa response nhưng client nghĩ cả hai token đã có.** Nếu hệ thống không có transaction xuyên token store/issuer, dùng operation state/idempotency để dọn orphan tokens.

## 6. Policy chọn format: server-side, explicit và auditable

AS không nên để client tự gửi `format=jwt`/`format=opaque` rồi được cấp tùy ý. Client request có thể là một input, nhưng **quyền chọn format phải nằm trong policy phía AS**.

Một policy record có thể gồm:

```yaml
client_id: orders-web-v2
resource: https://api.example.test/orders
allowed_formats:
  - opaque
default_format: opaque
legacy_format_allowed: false
policy_version: 12
rollout_cohort: opaque_wave_3
expires_at: 2030-03-01T00:00:00Z
```

Đây là cấu hình ví dụ, không phải field chuẩn OAuth. AS cần kiểm tra client registration, grant type, resource, consent, environment và rollout policy trước khi phát hành.

### 6.1. Thứ tự ưu tiên quyết định

```text
trusted AS policy
  -> client registration capabilities
  -> requested resource (if supported/authorized)
  -> grant/scope/consent decision
  -> issuance format and lifetime
```

**Không** dùng:

- `X-Token-Format: jwt` do public client tự gửi làm quyết định cuối.
- Arbitrary URL/issuer trong header để chọn token issuer.
- Client-supplied `aud` để mở rộng resource.
- Query parameter `legacy=true` không được policy kiểm soát.
- User-agent/browser version làm bằng chứng đủ để nhận legacy token.

### 6.2. Feature flags phải có phạm vi

Flag `opaque_issuance_enabled` cần có:

- Owner và expiry date.
- Scope theo client/resource/environment/cohort.
- Default deny/legacy behavior đã định nghĩa.
- Audit khi thay đổi.
- Kill switch có giới hạn, không cho phép mọi client tự bật JWT.
- Telemetry để biết client nào còn yêu cầu legacy format.

Flag không phải authorization control thay thế client registration. Khi flag service lỗi, policy cần **fallback đã phê duyệt**, không mặc định cấp token có quyền rộng hơn.

## 7. Resource Server trong thời gian dual-format

Một RS có thể thuộc một trong ba trạng thái:

1. **JWT-only legacy:** verify JWT theo issuer, signature, algorithm, audience, expiry và claims.
2. **Opaque-only migrated:** gọi introspection, xác minh `active`, audience, scope, expiry, tenant và sender binding.
3. **Dual-validation bridge:** chấp nhận JWT cũ và opaque mới trong thời gian giới hạn.

### 7.1. Không dùng “thử JWT, lỗi thì introspect” như policy mặc định

Một anti-pattern:

```text
receive Bearer token
  try JWT decode/verify
  if any exception:
      send token to introspection endpoint
```

Cách này tạo **fallback mơ hồ**:

- JWT malformed/signature invalid có thể bị gửi sang AS như opaque token, tạo request amplification.
- Token sai issuer/audience có thể được xử lý bởi validator khác ngoài ý định.
- Lỗi cấu hình JWT (JWKS outage, key rotation) bị nhầm là opaque token.
- Kẻ tấn công có thể tìm parser/fallback differences.
- Metrics và incident diagnosis khó phân biệt token format với validation failure.

**Tách rõ authentication strategy theo trusted route/resource/client policy**. Nếu một RS phải hỗ trợ cả hai, dùng resolver/provider rõ ràng và validate nghiêm từng format. Format detection chỉ là routing hint; **không phải bằng chứng token hợp lệ**.

### 7.2. Matrix validation

| Token | JWT-only RS | Opaque-only RS | Dual-validation RS |
|---|---|---|---|
| JWT hợp lệ, đúng aud | Accept | Reject | Accept theo JWT validator |
| JWT sai signature | Reject | Reject | Reject; không fallback để cứu |
| JWT sai issuer/aud | Reject | Reject | Reject |
| Opaque active, đúng aud | Reject | Accept | Accept qua introspection |
| Opaque inactive | Reject | Reject | Reject |
| Opaque introspection timeout | Không áp dụng | Fail closed | Fail closed cho opaque path |
| JWT expired | Reject | Reject | Reject |
| Opaque active nhưng thiếu scope | Reject/403 theo JWT policy | Reject/403 | Reject/403 |
| Token format không nhận biết | Reject | Reject | Reject |

**Không bao giờ chấp nhận token chỉ vì một validator khác thất bại.** Dual-validation chỉ là hỗ trợ hai validation paths được cấu hình rõ, không phải “accept if any component throws”.

### 7.3. Một RS dual-validation cần hai trust configurations

JWT validator:

- Trusted issuer(s), public keys/JWKS URI, allowed algorithms.
- Audience/resource allowlist.
- `exp`, `nbf`, `iat`/clock skew theo policy.
- Scope/authority mapping.
- Revocation mechanism nếu yêu cầu.

Opaque introspector:

- Fixed trusted introspection endpoint.
- RS client authentication credential.
- Strict `active` parsing.
- Audience/scope/expiry/tenant mapping.
- Timeout/retry/cache/fail-closed behavior.

Hai paths cần có **metrics và alert riêng** để biết traffic còn đi theo legacy hay new path.

## 8. Spring Security: tổ chức hai validation paths có kiểm soát

Với Spring Security, một ứng dụng có thể có nhiều `SecurityFilterChain` với `securityMatcher`/`@Order` để áp security policy theo route/resource. Mỗi chain có thể cấu hình Resource Server JWT hoặc opaque token tương ứng.

### 8.1. Ví dụ route tách riêng theo resource

```java
package com.example.api.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class MigrationSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain legacyReports(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/api/legacy-reports/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/legacy-reports/**")
                    .hasAuthority("SCOPE_reports:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(resource -> resource
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain orders(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/api/orders/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(resource -> resource
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(99)
    SecurityFilterChain denyUnmatched(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll())
            .build();
    }
}
```

Đây là **mẫu minh họa**. Cấu hình JWT decoder và opaque introspector cần được cung cấp qua properties/beans đúng môi trường. Nếu có browser/session endpoints hoặc actuator, phải có chains riêng với policy tương ứng. **Default deny** giúp route không khớp chain không vô tình được mở.

### 8.2. Nếu cùng một endpoint phải nhận cả hai format

Chỉ làm khi migration yêu cầu. Một authentication manager resolver có thể chọn validator theo **trusted request context** (route, issuer registration, client/resource mapping) và sau đó chạy đúng provider. Tránh tin token prefix hoặc header do client tự đặt.

Pseudo-flow:

```text
request -> trusted resource route
        -> configured allowed token profiles
        -> strict format routing
        -> JWT validator OR opaque introspector
        -> common authorization policy
```

Nếu dùng format shape để phân luồng (JWT có dấu chấm), vẫn phải:

- Reject malformed JWT ở JWT path, không tự gửi sang AS.
- Giới hạn opaque token length/charset theo AS contract.
- Không để token do attacker tạo kích hoạt nhiều remote introspection attempts.
- Dùng rate limit/timeouts và fixed AS endpoint.
- Test token parser ambiguity và error translation.

### 8.3. Không dùng `permitAll()` để giải quyết rollout

Khi một RS chưa nhận opaque token, cần sửa chain/issuer/introspector policy, không cho phép anonymous requests để tránh lỗi 401. **Migration compatibility không được hạ authentication requirement.**

## 9. Token issuance: hai representation cần policy tương đương nhưng state độc lập

Nếu dual issue cùng authorization context, AS cần tính **authorization decision một lần** nhưng tạo **token representations riêng**.

```text
Input:
  authenticated client
  authorized grant
  subject and tenant context
  requested resource
  approved scopes

Decision:
  validate grant/consent/client policy
  compute effective audience/scope/lifetime

Issue:
  legacy JWT AT (only if allowed)
  opaque AT (only if allowed)

Record:
  format, resource, scope, issuedAt, exp, grant reference, state
```

### 9.1. Không sao chép nguyên claims của JWT vào opaque response một cách máy móc

Opaque introspection response chỉ cần metadata cần thiết cho RS theo contract. Không trả toàn bộ internal claims, refresh metadata, personal data hoặc policy reasons nếu RS không cần. Tối thiểu hóa data giúp giảm exposure.

### 9.2. Hai lifetime có thể khác nhau

Ví dụ:

| Token | TTL | Lý do |
|---|---:|---|
| Legacy JWT | 5 phút | Giảm thời gian tồn tại của stateless token trong migration |
| Opaque AT | 10 phút | AS có revocation state và cache policy được kiểm soát |

Hoặc opaque TTL ngắn hơn nếu business yêu cầu. **Không bắt buộc opaque luôn sống lâu hơn/ít hơn JWT**; chọn theo threat model, AS capacity, cache TTL, refresh flow và UX.

### 9.3. Clock skew và `exp`

JWT RS kiểm tra `exp` theo clock/clock skew của validator. Opaque RS có thể nhận `exp` trong introspection response hoặc dựa vào AS `active` decision. Nếu cả hai format cần cùng expiry semantics, đồng bộ:

- Clock NTP giữa AS/RS.
- Precision/units (epoch seconds vs milliseconds).
- Allowed skew.
- Cache positive TTL không vượt `exp`.
- Tests tại `exp - ε`, `exp`, `exp + ε`.

Không so timestamp string hoặc milliseconds với epoch seconds mà không normalize.

## 10. Refresh token trong dual issuance

**Refresh token không phải một access-token representation thứ ba** và không nên bị dùng làm nơi chứa JWT/opaque token thứ hai. RT được AS dùng để cấp AT mới theo grant/session policy.

### 10.1. Một RT có thể xin nhiều format không?

Có thể nếu AS policy cho phép, nhưng phải có **explicit client/resource/format authorization**. Ví dụ:

```text
RT family R1
  refresh request for orders resource + migrated client policy
  -> opaque AT O2

RT family R1
  refresh request for legacy-reporting resource + legacy policy
  -> JWT AT J2
```

Đây là flow logic minh họa; AS phải kiểm tra RT/client binding, rotation, reuse detection, scope/resource restriction và grant state.

### 10.2. Không phát hai RT độc lập chỉ để “đi kèm hai AT”

Hai refresh tokens tạo thêm lifecycle/revocation/reuse detection phức tạp. Nếu client dùng một RT family cho grant, hãy giữ RT semantics rõ ràng và để AS quyết định format theo từng refresh request. Chỉ cấp nhiều RT khi có một thiết kế multi-client/session cụ thể và đã được review.

### 10.3. Refresh token rotation/reuse detection

Trong giai đoạn migration:

- RT cũ có thể được dùng bởi client version cũ.
- RT mới có thể tạo opaque AT trong cohort mới.
- Reuse detection có thể revoke cả token family/grant.
- Hai clients dùng chung RT trái thiết kế có thể gây false positive/revocation.
- Rollback format không được khôi phục RT đã bị rotate/revoke.

Test concurrent refresh requests, replay/reuse, partial response và revocation của grant trên cả hai token formats.

## 11. Revocation: điểm khó nhất khi JWT và opaque cùng tồn tại

Opaque AT thường có thể bị vô hiệu hóa ở AS và RS nhìn thấy qua introspection **sau khi cache/invalidation window kết thúc**. JWT access token được validate offline có thể tiếp tục được chấp nhận đến `exp`, trừ khi RS dùng revocation/denylist/introspection mechanism bổ sung.

### 11.1. Revocation matrix

| Sự kiện | Opaque AT | Legacy JWT AT offline |
|---|---|---|
| AT revoke tại AS | Introspection có thể trả `active:false` | Không tự thay đổi chữ ký/claims |
| Grant revoke | AS có thể đánh inactive mọi opaque AT liên quan | JWT RS cần mechanism để nhận biết |
| Client secret rotate | Không tự revoke AT; chỉ ảnh hưởng caller/client auth | Không tự revoke JWT |
| Signing key retire | Không tự ảnh hưởng opaque token lookup | JWT verification có thể fail khi RS không còn trust key |
| `exp` tới hạn | AS/RS từ chối | RS từ chối theo clock policy |
| AS outage | RS không có fresh verdict nếu cache miss | JWT offline có thể vẫn verify |

### 11.2. Đừng tạo false equivalence về logout

Nếu logout/revoke grant cần chặn ngay:

- Opaque path: kiểm tra introspection/cache invalidation SLA.
- JWT path: dùng token denylist/revocation event/introspection hoặc lifetime rất ngắn theo risk.
- Nếu legacy JWT không có revocation mechanism, **nói rõ cửa sổ còn hiệu lực đến exp**.
- Khi incident yêu cầu, có thể buộc migration cutover/revoke legacy clients sớm hơn.

### 11.3. Đồng bộ grant state

AS cần đảm bảo cả hai token representations liên kết đến cùng grant/session lifecycle nếu đó là semantics mong muốn. Nếu token store opaque biết grant revoked nhưng JWT issuer đã phát token stateless không có grant linkage ở RS, **một bên có thể bị revoke còn bên kia vẫn được chấp nhận**.

## 12. Caching và availability khi dual validation

Dual validation tạo hai kiểu cache:

| Cache | Key/state | Rủi ro |
|---|---|---|
| JWT JWKS cache | Issuer + key set + `kid` | Key rotation/unknown `kid` refresh storm |
| Opaque introspection cache | Issuer/caller/resource + token fingerprint | Stale `active:true`, negative cache lag |
| Client token cache | Client + resource + scope + format | Gửi nhầm format/audience hoặc token hết hạn |
| AS issuance policy cache | Client/resource/cohort policy version | Client tiếp tục nhận legacy format sau cutoff |

### 12.1. Opaque positive cache

Cache `active:true` chỉ trong TTL phù hợp, **không vượt `exp`** nếu AS trả trường đó. Nếu AS revoke token trong lúc cache còn positive, RS có thể tiếp tục chấp nhận đến khi cache hết hạn trừ khi có invalidation đáng tin.

### 12.2. JWT JWKS cache

Khi JWT signing key rotate, RS cần refresh trusted JWKS theo policy. Không fetch arbitrary `jku`/`x5u` từ token header nếu không có allowlist; tránh SSRF và key substitution. Unknown `kid` có thể tạo refresh storm nếu attacker gửi hàng loạt JWT giả.

### 12.3. Không dùng cache để che migration bug

Nếu RS đang accept JWT legacy do stale config sau khi cohort đã chuyển opaque, dashboard cache/JWKS hit có thể làm traffic migration trông bình thường. Theo dõi **format acceptance counts** và client cohort riêng; đặt cutoff và test old-token rejection.

## 13. Migration roadmap: chuyển từng cohort, không bật toàn hệ một lần

Một lộ trình thường có sáu giai đoạn:

```mermaid
flowchart TD
    A[Inventory and baseline] --> B[AS dual-format capability]
    B --> C[RS opaque path and tests]
    C --> D[Canary cohort]
    D --> E[Progressive rollout]
    E --> F[Legacy issuance freeze]
    F --> G[Legacy token drain]
    G --> H[Disable JWT validation and retire keys]
```

### 13.1. Giai đoạn 0 — Inventory và baseline

Thu thập:

- Client registrations, grant types và token endpoint consumers.
- JWT issuers, signing keys/JWKS caches, audience/scope mappings.
- Resource Servers, gateways, batch jobs và third-party integrations.
- Token TTL, refresh behavior, revocation expectations.
- Traffic theo client/resource/issuer và lỗi authentication.
- Các clients đang parse JWT claims trực tiếp (không chỉ gửi bearer).
- Các downstream services nhận JWT qua header nội bộ.

**Đừng chỉ nhìn access logs của gateway**; có thể còn cron jobs, message consumers hoặc mobile app versions cũ.

### 13.2. Giai đoạn 1 — Chuẩn bị AS

1. Tạo opaque issuance path và token store/introspection policy.
2. Định nghĩa client/resource/cohort policy.
3. Đảm bảo AS xác thực RS introspection caller riêng.
4. Chuẩn hóa audience, scope, subject và tenant mapping.
5. Test token state, expiration, revocation và grant linkage.
6. Nếu cần custom dual response, version hóa contract và client capability.
7. Giữ legacy issuance ổn định cho đến khi opaque path được xác nhận.

### 13.3. Giai đoạn 2 — Chuẩn bị RS

- Cấu hình fixed introspection endpoint, caller credential, TLS.
- Áp audience/scope/tenant/object authorization.
- Cấu hình timeout/retry/cache/fail-closed.
- Đo introspection latency, active/inactive/error và cache metrics.
- Test AS outage, caller HTTP 401/403/429/5xx, malformed response.
- Không dùng `permitAll()` hoặc mock principal để bỏ qua authentication.

### 13.4. Giai đoạn 3 — Canary cohort

Chọn **một client/resource ít rủi ro**, có owner, test plan và rollback path:

```text
cohort = orders-web-internal
resource = https://api.example.test/orders
issuance_format = opaque
rollout_percent = 1 (illustrative)
legacy_issuance = disabled for this cohort
```

Percent rollout là ví dụ; cohort có thể được chọn theo client ID/registration. **Không dùng random request-level percentage** nếu client cache AT: cùng client có thể nhận format khác nhau liên tục và khó xử lý token lifecycle.

### 13.5. Giai đoạn 4 — Progressive rollout

Mở rộng theo nhóm:

1. Internal/test clients.
2. Một số production service-to-service clients.
3. Web/mobile cohorts đã cập nhật secure storage và token handling.
4. Partner clients có contract/support window rõ.
5. Các client cuối cùng có dependency legacy.

Sau mỗi wave, kiểm tra error rate, introspection capacity, audience/scope denials, latency, revocation behavior và token leakage signals.

### 13.6. Giai đoạn 5 — Freeze và drain legacy

- Ngừng phát JWT cho cohort đã chuyển.
- Đặt deadline phát hành legacy cuối cùng.
- Chờ legacy JWT đã cấp hết TTL (hoặc revoke qua cơ chế hỗ trợ).
- Xác minh không còn traffic JWT hợp lệ.
- Tắt JWT validation cho resource/cohort đã đủ điều kiện.
- Chỉ sau đó mới retire signing key/issuer config theo key lifecycle.

**Không xóa JWKS/verification keys ngay khi ngừng issuance** nếu còn JWT hợp lệ được RS chấp nhận hoặc downstream còn dùng. Retire theo `exp`, revocation, caches và rollout realities.

## 14. Cohort selection và feature flag an toàn

Một client cohort nên được xác định bởi **stable server-side identity**, không phải header/client hint không xác thực.

### 14.1. Cohort attributes

| Attribute | Ví dụ | Nguồn tin cậy |
|---|---|---|
| OAuth client registration | `orders-web-v2` | AS client registry |
| Resource/API | Orders API | AS resource policy/RS config |
| Environment | production | Deployment/config policy |
| Client capability | opaque-introspection-v1 | Registration/contract |
| Migration wave | wave-3 | Approved rollout config |
| Allowed format | opaque | AS policy |
| Cutoff time | fixed UTC timestamp | Change record |

### 14.2. Không phân cohort theo thông tin dễ giả mạo

Tránh dùng:

- `User-Agent` làm client identity.
- `X-Client-Version` tự khai báo làm quyền nhận legacy token.
- `X-Tenant-ID` để chọn AS/token format.
- IP address duy nhất làm identity của client.
- Arbitrary query parameter `?use_opaque=true`.

Các thông tin đó có thể hỗ trợ telemetry sau normalization, nhưng **không thay client authentication/registration**.

### 14.3. Flag evaluation phải deterministic

Với cùng client/resource/policy version, các token requests trong một cohort nên có kết quả ổn định. Nếu rollout theo percentage, dùng stable bucketing dựa registration identity đã xác thực, không random mỗi request. Ghi policy version/decision reason trong audit (không log token).

### 14.4. Kill switch không được bật lại legacy cho mọi người

Nếu opaque AS outage, không tự động chuyển toàn bộ clients sang JWT issuance trừ khi:

- Legacy JWT path vẫn được bảo vệ và supported.
- Cohort được allowlist.
- Scope/audience/expiry/revocation requirements vẫn đáp ứng.
- Security owner chấp thuận risk, có expiry cho rollback flag.

**Không biến availability incident thành downgrade vĩnh viễn.**

## 15. Client migration: token cache phải key theo resource và format

Một client có thể nhận hai loại AT trong giai đoạn dual issuance. Cache không nên chỉ lưu một trường `accessToken` cho toàn app nếu có nhiều resources.

### 15.1. Token cache model

```text
TokenCacheKey:
  issuer
  client registration
  resource/audience
  normalized scope set
  token profile (legacy-jwt | opaque)

TokenCacheEntry:
  access token (secret)
  token type
  expires-at
  granted scopes
  resource
  issuance policy version
  sender-binding key reference (if any)
```

Không lưu raw AT vào logs, analytics hoặc crash reports. Mobile/web client phải dùng secure storage phù hợp platform; browser applications cần xét XSS threat model và không thể giữ confidential client secret.

### 15.2. Client phải gửi đúng token đến đúng API

Ví dụ:

```text
GET /api/orders
Authorization: Bearer <OPAQUE_AT_FOR_ORDERS>

GET /api/legacy-reports
Authorization: Bearer <JWT_AT_FOR_REPORTS>
```

Không gửi cả hai token trong hai Authorization headers, không gửi token thứ hai qua custom header để “fallback”. Không forward AT đến downstream service nếu audience không cho phép.

### 15.3. Refresh và token replacement

- Khi AT opaque hết hạn, client gọi refresh flow theo policy và lưu token mới atomically.
- Nếu refresh response chỉ trả opaque token, bỏ legacy AT theo đúng lifecycle/TTL policy.
- Nếu response custom dual token, client cần xử lý hai expiry riêng và không ghi đè nhầm cache entry.
- Khi refresh thất bại, không tiếp tục gửi token cũ vô hạn.
- Khi RT rotation xảy ra, serialize concurrent refresh calls để tránh reuse detection.

### 15.4. Client rollback

Rollback client binary không nhất thiết rollback AS policy. Nếu client version cũ không hiểu opaque token, AS cần có cohort compatibility policy có hạn, hoặc giữ API client contract tương thích. **Không tự cấp JWT legacy cho bất kỳ request nào chỉ vì client báo parse error**.

## 16. RS migration: common authorization policy sau hai authentication paths

Trong dual validation, mỗi validator tạo Authentication theo kiểu riêng:

- JWT path thường map claims từ verified JWT.
- Opaque path map attributes từ introspection principal.

Nếu business policy phụ thuộc `SCOPE_orders:read`, `tenant_id`, `sub` hoặc roles, hãy **chuẩn hóa mapping** để authorization không vô tình thay đổi khi đổi format.

### 16.1. Authority mapping parity

| Input | JWT path | Opaque path | Common authority |
|---|---|---|---|
| Scope `orders:read` | JWT scope claim | Introspection `scope` | `SCOPE_orders:read` |
| Scope `orders:write` | JWT scope claim | Introspection `scope` | `SCOPE_orders:write` |
| Client ID | Verified claim | AS metadata | Trusted client attribute |
| Tenant | Verified claim/policy | AS metadata | Server-validated tenant context |
| Subject | Verified `sub` | Introspection principal name/attribute | Stable principal namespace |

Không map `ROLE_ADMIN` từ client-controlled custom claim không có validation. Scope strings phải được normalize/parse đúng theo AS contract.

### 16.2. Attribute name/type parity

Một JWT có thể có:

```json
{
  "sub": "customer-123",
  "tenant_id": "tenant-blue",
  "scope": "orders:read"
}
```

Opaque introspection response có thể trả:

```json
{
  "active": true,
  "sub": "customer-123",
  "tenant_id": "tenant-blue",
  "scope": "orders:read",
  "aud": ["https://api.example.test/orders"]
}
```

RS cần xác minh **kiểu dữ liệu**: `aud` có thể là string hoặc array theo AS contract/profile; `scope` có thể string; `exp` epoch seconds. Không dùng `toString()` chung cho mọi claim rồi cấp quyền nếu type sai.

### 16.3. Tenant và object-level authorization không được bỏ

Hai token có cùng `tenant_id` không có nghĩa user có quyền mọi object trong tenant. Sau authentication, RS vẫn phải enforce owner/ACL/relationship checks. Migration tests cần kiểm tra object-level policy trên cả JWT và opaque paths.

## 17. Security controls: chống downgrade và token confusion

Dual issuance làm tăng số token formats và paths. Cần phòng:

1. **Downgrade:** client ép AS phát JWT legacy dù registration đã chuyển opaque.
2. **Confused audience:** JWT/opaque token của Payments được dùng ở Orders.
3. **Cross-format fallback:** JWT signature invalid bị gửi sang introspection để thử may mắn.
4. **Token substitution:** response extension bị client/proxy sửa hoặc map sai token field.
5. **Replay:** cả hai token là bearer credentials có thể bị đánh cắp.
6. **Scope drift:** một format có quyền rộng hơn format kia ngoài policy.
7. **Issuer confusion:** cùng `sub` nhưng khác issuer/namespace.
8. **Revocation gap:** opaque bị revoke nhưng JWT offline vẫn được chấp nhận.
9. **Cache confusion:** cache key thiếu issuer/resource/format context.
10. **Telemetry leak:** raw tokens trong format migration logs.

### 17.1. AS phải kiểm tra format entitlement

Client không được chọn `legacy` nếu policy đã freeze legacy issuance. Một request custom field `token_format=jwt` có thể bị bỏ qua hoặc reject theo contract, nhưng **không được override allowlist**.

### 17.2. RS không suy quyền từ token format

JWT không mặc nhiên “trusted hơn” opaque; opaque không mặc nhiên “an toàn hơn” JWT. Cả hai cần issuer, audience, expiry, scope và policy validation đúng. **Token format chỉ quyết định cách xác minh**, không quyết định quyền.

### 17.3. Cả hai token đều phải được xử lý như secrets

- Redact cả JWT và opaque token khỏi logs/traces.
- Không đưa JWT claims raw hoặc opaque token fingerprint vào metric labels.
- Giữ TLS và secure storage.
- Sender-constrained tokens cần proof validation mỗi request.
- Hạn chế token copy giữa services/queues.

## 18. Dual issuance và downstream propagation

Một API gateway/RS có thể nhận token từ client rồi gọi downstream service. Khi chuyển format:

```text
Client -> Orders API -> Inventory API
```

**Không forward nguyên AT đến Inventory** nếu token không có audience phù hợp. Có thể:

- Dùng token exchange (nếu AS hỗ trợ và policy cho phép).
- Xin AT riêng cho Inventory resource.
- Dùng service identity/client credentials cho workload-to-workload call theo mô hình đã thiết kế.

### 18.1. Không biến opaque token thành JWT nội bộ tự phát

RS không nên decode/derive claims từ opaque token, rồi tự ký JWT “nội bộ” bằng một shared key không có trust model. Nếu cần internal token, định nghĩa issuer, audience, signing keys, lifetime, revocation và authorization policy riêng.

### 18.2. Gateway dual validation

Nếu gateway validate JWT cũ và opaque mới, nó cần:

- Fixed AS introspection endpoint/caller credential.
- JWT issuer/JWKS trust config.
- Per-route audience/scope.
- Header sanitation: xóa client-supplied identity headers trước khi set trusted metadata.
- Không để route legacy trở thành bypass tới opaque-only backend.
- Log format outcome bằng enum không chứa token.

### 18.3. Gateway không thay RS authorization

Backend vẫn cần bảo vệ direct/internal access hoặc enforce trust từ gateway bằng mTLS/workload identity và authorization policy. Không tin header `X-Authenticated-User` nếu bất kỳ client nào có thể gửi trực tiếp.

## 19. Telemetry: đo issuance, acceptance và migration progress riêng nhau

Trong dual issuance, một metric access-token-issued tổng quát không cho biết traffic đang dùng format nào. Nên tách ít nhất ba nhóm:

1. **AS issuance:** số JWT/opaque token được phát hành theo policy/cohort/resource.
2. **RS acceptance:** số request được xác thực qua JWT path hoặc opaque path.
3. **Migration completion:** số client registrations/cohorts đã ngừng cần legacy format.

### 19.1. Metrics đề xuất

| Metric | Type | Event boundary |
|---|---|---|
| oauth_access_tokens_issued_total | Counter | AS hoàn tất issue AT |
| oauth_token_issuance_failures_total | Counter | AS issuance operation thất bại theo error class |
| oauth_rs_authentication_total | Counter | RS hoàn tất authentication theo format/result |
| oauth_jwt_validation_errors_total | Counter | JWT validator reject theo bounded reason |
| oauth_opaque_introspection_verdicts_total | Counter | RS nhận HTTP 200 có boolean active hợp lệ |
| oauth_opaque_introspection_errors_total | Counter | AS caller/transport/protocol errors |
| oauth_legacy_token_acceptance_total | Counter | RS chấp nhận JWT legacy |
| oauth_legacy_token_rejection_total | Counter | RS reject JWT legacy |
| oauth_migration_policy_decisions_total | Counter | AS chọn format/cohort decision |
| oauth_token_validation_duration_seconds | Histogram | Duration theo validation path |

Tên metrics là **đề xuất**, không tự có trong Spring Security. Đặt một instrumentation point cho mỗi event để tránh đếm trùng.

### 19.2. Labels có cardinality thấp

Ví dụ:

```text
oauth_access_tokens_issued_total{
  resource_server="orders-api",
  token_format="opaque",
  cohort="opaque-wave-3",
  environment="prod"
}
```

Không gắn raw token, sub, email, tenant ID tùy ý, session ID, JWT jti, token hash hoặc refresh token vào labels. client_alias chỉ nên dùng nếu danh sách được allowlist và cardinality budget rõ.

### 19.3. Không suy migration complete từ issuance count

AS ngừng phát JWT hôm nay không có nghĩa mọi JWT đã biến mất. Client có thể giữ token đến expiration; RS cache, batch jobs và downstream queues có thể còn dùng token cũ. Chỉ đánh dấu cohort complete khi:

- Legacy issuance đã freeze.
- Legacy token TTL/drain window đã qua hoặc token bị revoke theo policy.
- RS không còn chấp nhận legacy format cho cohort đó.
- Client/resource owners xác nhận không còn dependency.
- Metrics/logs/audit không còn legacy traffic trong cửa sổ đủ dài.

### 19.4. Dashboard cần tách ba đường

```text
AS:
  issued{format="jwt"}
  issued{format="opaque"}
  issuance_failures

RS:
  accepted{format="jwt"}
  accepted{format="opaque"}
  rejected{format="jwt"}
  rejected{format="opaque"}

Migration:
  active legacy cohorts
  frozen legacy cohorts
  completed cohorts
```

Nếu opaque issuance tăng nhưng opaque acceptance không tăng, kiểm tra client storage, route mapping, AS response contract và RS introspection errors. Nếu JWT acceptance vẫn còn sau cutoff, điều tra token drain/cache/downstream propagation trước khi retire keys.

### 19.5. PromQL: tỷ lệ RS acceptance theo format

```promql
sum by (resource_server, token_format) (
  rate(oauth_rs_authentication_total{result="accepted"}[5m])
)
```

Đây là **số lần authentication được chấp nhận/giây**, không phải số token duy nhất hoặc số client đã migrate. Nếu mỗi API request được xác thực một lần, nó gần với request traffic; nếu cache/single-flight/middleware thay đổi boundary, phải điều chỉnh metric contract.

### 19.6. Cảnh báo legacy usage sau cutoff

```promql
sum by (resource_server, cohort) (
  rate(oauth_legacy_token_acceptance_total[10m])
) > 0
```

Alert này chỉ có ý nghĩa khi cohort đã chính thức freeze/cutoff và label cohort được lấy từ trusted policy. Trong quá trình drain bình thường, legacy acceptance vẫn có thể hợp lệ đến hết TTL. Không alert toàn hệ chỉ vì có JWT traffic.

## 20. Migration SLO và tiêu chí go/no-go

Không dùng một chỉ số “opaque token issuance percentage” làm tiêu chí duy nhất. Go/no-go cần gồm:

| Dimension | Go condition |
|---|---|
| **Security parity** | Scope/audience/tenant/object tests pass cho cả paths |
| **Authentication correctness** | Inactive/invalid tokens reject, AS outage fail closed |
| **Availability** | Introspection latency/error rate trong budget |
| **Revocation** | Opaque revoke-to-denial đạt SLO; JWT legacy gap được chấp nhận/document |
| **Client compatibility** | Client cache/refresh/response parsing đã test |
| **Observability** | Format counters và error classes có dữ liệu đáng tin |
| **Operations** | On-call/runbook/secret rotation/AS capacity sẵn sàng |
| **Rollback** | Có đường quay lại không vi phạm security policy |

### 20.1. Ví dụ tiêu chí canary

```text
Canary duration: 30 minutes (illustrative)
Minimum sample: 1,000 authenticated requests
Opaque introspection availability: >= 99.9%
P99 introspection latency: within agreed service budget
Unexpected 401/403 increase: below approved threshold
No cross-audience acceptance
No fail-open during AS fault injection
No raw token in telemetry
```

Các số là ví dụ, phải điều chỉnh theo baseline và SLO thực tế. **Một canary có ít traffic không đủ chứng minh availability**; synthetic probes và fault tests bổ sung bằng chứng.

### 20.2. No-go conditions

Không mở rộng cohort khi:

- RS chưa enforce audience/scope đúng với opaque introspection.
- AS trả active:true nhưng token metadata mapping chưa rõ.
- Introspection secret rotation chưa kiểm chứng.
- Cache positive TTL vượt token expiration.
- JWT và opaque token có quyền khác nhau ngoài chủ đích.
- Client có thể downgrade tự do về JWT.
- Một RS route không xác định được validator nào đang chạy.
- Không có rollback/revoke plan cho custom dual response partial failure.

## 21. Kiểm thử dual issuance từ AS đến client

Test không chỉ xác minh token response JSON có hai fields. Cần chứng minh **authorization context, lifecycle và behavior ở RS** đúng.

### 21.1. AS issuance tests

| Case | Input/policy | Expected |
|---|---|---|
| Legacy cohort | JWT allowed, opaque disabled | Chỉ JWT được phát |
| Migrated cohort | Opaque allowed, JWT disabled | Chỉ opaque được phát |
| Dual-response cohort | Cả hai allowed, custom contract | Cả hai được tạo theo schema riêng |
| Client không có entitlement | Yêu cầu JWT legacy | Reject/ignore theo contract; không bypass |
| Resource không được phép | Client yêu cầu resource khác | Không phát token cho resource đó |
| Scope vượt grant | Yêu cầu orders:admin | Không nâng quyền |
| Partial issuance failure | JWT success, opaque fail | Revoke/compensate hoặc partial contract rõ |
| Idempotent retry | Cùng issuance operation replay | Không tạo orphan/duplicate credentials ngoài policy |
| Grant revoked | Request issue/refresh | Reject |
| RT reuse | Reuse detected | Revoke family theo policy |

### 21.2. Token response compatibility tests

- Legacy client nhận response chuẩn và không bị custom fields làm hỏng parser.
- Generic OAuth client bỏ qua extension fields theo contract.
- Client migrated parse đúng opaque token field.
- Custom client parse cả hai token, expiry, resource và scopes riêng.
- Không nhầm refresh token thành access token thứ hai.
- Response chứa Cache-Control: no-store theo token endpoint contract.
- Response/logging/proxy không lưu raw token.
- Partial response không khiến client tin token chưa phát hành là usable.

### 21.3. RS validation tests

- JWT hợp lệ chỉ vào JWT validator được cấu hình.
- JWT sai signature/issuer/audience bị reject, không fallback introspection.
- Opaque token gọi đúng AS introspection endpoint.
- active:false bị reject.
- AS HTTP 401/403/429/5xx/timeout không tạo principal.
- Opaque active:true nhưng wrong audience bị reject.
- Opaque active:true thiếu scope bị 403.
- Wrong tenant/object ownership bị reject.
- Token từ Payments không được dùng ở Orders.
- Unknown token format bị reject.
- Dual-validation path có default deny cho route không khớp.

### 21.4. Revocation and expiry tests

- Revoke grant ảnh hưởng opaque và JWT theo documented semantics.
- JWT offline acceptance window không vượt lifetime/revocation contract đã công bố.
- Opaque positive cache không vượt expiration.
- Revocation invalidation/cache TTL đạt SLA.
- Refresh token rotation không tái cấp legacy JWT sau cutoff.
- Old JWT đã hết TTL bị reject.
- Old JWT còn sống sau issuance freeze vẫn xử lý theo drain policy.

## 22. Integration test với Spring Security và AS stub

Một test RS thực tế cần gửi **Bearer header thật qua filter chain**, để introspection HTTP xảy ra. MockMvc.with(opaqueToken()) tạo Authentication giả và không chứng minh AS dual issuance/validation.

### 22.1. Pseudocode integration fixtures

```text
AS stub:
  POST /oauth2/introspect
  RS caller credential = test-only orders-rs
  AT_OPAQUE_ACTIVE -> 200 {"active":true, "aud": ".../orders",
                           "scope":"orders:read"}
  AT_OPAQUE_INACTIVE -> 200 {"active":false}
  AT_JWT_STRING -> 200 {"active":false}

JWT test issuer:
  JWT_VALID_ORDERS -> signature valid, aud Orders, scope read
  JWT_INVALID_SIGNATURE -> reject
  JWT_WRONG_AUDIENCE -> reject
```

Tên trên là **test aliases**, không phải raw production tokens. JWT fixtures có thể được tạo bởi test signing key riêng, không commit production private keys.

### 22.2. Test không cross-fallback

```text
Given:
  request to JWT-only route
  Authorization = Bearer malformed.jwt.value

When:
  JWT decoder rejects signature/format

Then:
  request denied
  AS introspection stub receives no request
```

Case ngược:

```text
Given:
  request to opaque-only route
  Authorization = Bearer AT_OPAQUE_INACTIVE

Then:
  AS introspection is called once
  response active=false
  no authenticated principal
  controller is not invoked
```

### 22.3. Test filter-chain selection

| Request | Route | Token | Expected chain |
|---|---|---|---|
| GET | /api/legacy-reports/1 | Valid JWT | JWT chain |
| GET | /api/orders/1 | Active opaque | Opaque chain |
| GET | /api/orders/1 | Valid JWT | Reject |
| GET | /api/legacy-reports/1 | Active opaque | Reject |
| GET | /api/unmapped/1 | Any token | Deny fallback |

Nếu hai chain overlap matcher, thứ tự có thể làm request rơi vào chain không dự kiến. Test phải assert **đúng introspector/decoder được gọi**, không chỉ HTTP status.

### 22.4. CSRF và stateless Bearer API

POST/PUT/DELETE có thể bị 403 vì CSRF trước khi scope check nếu app dùng cookie/session. Với Bearer-only stateless API, cấu hình CSRF theo threat model và test riêng; không nhầm CSRF failure với token format migration failure. Không tắt CSRF toàn ứng dụng chỉ để làm migration tests pass.

## 23. Load, performance và capacity planning

JWT validation thường chủ yếu dùng CPU/cache chữ ký và JWKS. Opaque validation thêm network dependency, AS capacity và token store lookup. Dual period có thể **tăng tổng cost** nếu cả hai token được issue và clients tiếp tục gọi hai resource/token paths.

### 23.1. Ước lượng introspection QPS

Ví dụ:

```text
Private API requests:             20,000 req/s
Requests requiring authentication: 100%
Positive cache hit ratio:            90%
Negative cache hit ratio:             2%
Single-flight savings:                3%

Fresh introspection calls are approximately
  20,000 × (1 - 0.90 - 0.02 - 0.03)
  = 1,000 calls/s
```

Đây là phép tính minh họa đơn giản. Trong thực tế, cache hit ratio và single-flight overlap có thể không cộng tuyến tính; hãy load test theo request distribution, token cardinality và burst.

### 23.2. AS capacity

Đánh giá:

- HTTP connection pool/concurrency limits.
- DB/Redis token lookup QPS và indexes.
- HMAC/KMS operation rate nếu token store dùng key service.
- AS replication/consistency và failover.
- Retry budget/backoff/circuit breaker.
- Rate limit per trusted RS caller.
- Introspection p95/p99 và timeout budget.
- Cache memory/cardinality và eviction.

### 23.3. Không cache active quá lâu để giảm QPS

Kéo dài positive cache làm giảm AS load nhưng tăng revocation window. Chọn TTL theo **revocation SLO và expiration**, không theo mục tiêu QPS đơn thuần. Nếu AS không đủ capacity, scale/index/connection pool/async architecture hoặc giảm unnecessary API authentication calls theo thiết kế; không đánh đổi revocation mà không có risk approval.

### 23.4. So sánh dual period với steady state

Trong dual period:

- AS có thể ký JWT và lưu opaque token.
- Client có thể giữ hai token caches.
- RS có hai validation stacks.
- Metrics/logging phải phân biệt formats.
- Support team cần xử lý hai error patterns.

Đừng để temporary migration architecture trở thành trạng thái vĩnh viễn mà không có owner/budget.

## 24. Cutover checklist: tắt legacy issuance và validation

Trước khi tắt JWT:

1. Tất cả clients trong scope đã được migrate/retire.
2. Legacy issuance đã freeze ở AS.
3. Đã qua lifetime dài nhất của JWT legacy cuối cùng hoặc có revocation plan được kiểm chứng.
4. Không còn batch/queue/downstream dependency dùng JWT cũ.
5. RS không còn chấp nhận JWT ở routes đã chuyển.
6. JWKS cache/unknown-kid behavior đã xử lý.
7. Client refresh flow chỉ xin format mới.
8. Metrics không còn legacy acceptance trong cửa sổ đủ dài.
9. Incident/support owners xác nhận không còn partner/client phụ thuộc.
10. AS/RS config, runbooks và docs được cập nhật.

### 24.1. Signing key retirement

Không xóa public verification key khỏi JWKS ngay sau khi ngừng phát JWT nếu còn token hợp lệ. Xác định:

- Thời điểm cuối cùng legacy JWT được phát.
- Max JWT TTL + clock skew.
- Cache TTL/refresh behavior ở mọi RS.
- Revocation/denylist semantics.
- Downstream/partner token retention.

Sau đó retire private signing key và public JWK theo key management policy. Giữ audit metadata, không giữ private key active chỉ để rollback tiện.

### 24.2. Disable legacy validator

Sau cutoff:

- JWT legacy đến opaque-only endpoint phải reject.
- RS không fallback sang JWT nếu introspection lỗi.
- Gateway không tự rewrite token format.
- Alert legacy acceptance phải không còn traffic hợp lệ.
- Config fallback chain vẫn default deny.

### 24.3. Xóa code cũ có kiểm soát

Sau khi migration hoàn tất, loại bỏ:

- Legacy issuer/decoder nếu không còn consumer.
- Feature flags hết hạn.
- Custom dual-response extension nếu không còn client.
- Metrics labels/series legacy không cần thiết sau retention window.
- Unused JWKS endpoints/keys theo lifecycle.
- Compatibility adapters và fallback paths.

Giữ lại **audit trail, migration decision records và runbooks** theo retention policy; không xóa evidence cần thiết cho compliance/security.

## 25. Rollback: quay lại format cũ có giới hạn và có expiry

Rollback trong migration dual issuance **không đồng nghĩa cho phép mọi client lấy JWT trở lại**. Một rollback plan phải nêu:

- Cohort/resource cụ thể bị ảnh hưởng.
- Lý do rollback và evidence.
- Legacy JWT path còn được AS/RS bảo vệ hay không.
- JWT signing key và issuer trust còn active/hợp lệ không.
- Token lifetime/revocation risk có được chấp nhận không.
- Ai phê duyệt và thời điểm rollback flag tự hết hạn.
- Điều kiện để quay lại opaque path.

### 25.1. Rollback matrix

| Sự cố | Hành động có thể phù hợp | Điều không được làm |
|---|---|---|
| Opaque introspection latency cao | Pause rollout, scale AS, tune timeout/cache theo SLO | Fail-open hoặc cache active vô hạn |
| RS mapping scope sai | Pause cohort, sửa mapper, retest | Nới mọi scope để tránh 403 |
| Client không parse custom response | Chuyển cohort về response contract tương thích nếu an toàn | Phát hai token cho mọi client |
| AS opaque token store lỗi | Fail closed, restore AS dependency | Coi mọi opaque token là active |
| JWT signing key compromise | Revoke/retire key và affected tokens theo incident | Bật lại JWT legacy dùng key bị compromise |
| Opaque client secret rotation lỗi | Fix caller credential theo runbook | Cho anonymous access hoặc bỏ introspection |
| Wrong audience acceptance | Stop traffic/cutoff, fix validation | Mở rộng audience để “chữa” |

### 25.2. Rollback flag có TTL

Một migration rollback flag nên có:

```yaml
client_cohort: orders-web-internal
resource: https://api.example.test/orders
allowed_format: jwt
reason: opaque_introspection_dependency_incident
approved_by: security-change-owner
created_at: 2030-02-01T10:00:00Z
expires_at: 2030-02-01T12:00:00Z
```

Đây là record minh họa. Không lưu bearer token hoặc client secret trong flag. Flag phải được AS kiểm tra server-side; khi hết hạn, policy tự trở về default đã định nghĩa.

### 25.3. Rollback không khôi phục quyền đã thu hẹp

Nếu opaque token mới đã được phát với scope hẹp hơn theo policy, không cấp JWT cũ có scope rộng hơn chỉ để client hoạt động lại mà không có authorization review. **Format rollback không phải scope escalation.**

### 25.4. Rollback khi legacy đã bị retire

Nếu JWT signing key hoặc client cohort đã chính thức retired, rollback có thể đòi một migration mới: key registration, RS trust update, client release và audit. Không tái kích hoạt private key đã bị compromise hoặc token issuer đã bị loại khỏi trust.

## 26. Runbook: opaque issuance hoặc introspection lỗi trong rollout

### 26.1. Xác định lỗi ở AS issuance hay RS validation

| Triệu chứng | Tầng cần kiểm tra |
|---|---|
| Token endpoint không phát opaque AT | AS issuance policy/token store |
| Token response thiếu extension field | Response contract/client version |
| Client nhận opaque AT nhưng API trả 401 | RS introspection/caller auth/token active |
| AS HTTP 401 tại introspection | RS caller credential/client registration |
| AS HTTP 200 active:false | AT inactive/unknown/not visible theo AS policy |
| AS HTTP 200 active:true nhưng RS 403 | Audience/scope/tenant/local policy |
| JWT vẫn được accept sau cutoff | RS route/config/cache/downstream |
| Client gửi JWT đến opaque-only route | Client token cache/resource mapping |

### 26.2. Các bước điều tra

1. Xác định cohort, resource, AS/RS region và thời điểm bắt đầu.
2. Xem token format theo **trusted AS/RS metrics**, không log token.
3. Kiểm tra AS issuance policy version và client registration capabilities.
4. Kiểm tra RS filter chain/decoder/introspector thực sự được gọi.
5. Phân loại AS HTTP status với active:false riêng.
6. Kiểm tra audience/scope mapping và token expiry.
7. Kiểm tra introspection cache/TTL/invalidation.
8. Kiểm tra client token cache đang chọn resource/format nào.
9. Kiểm tra deploy/secret rotation/JWKS update có trùng thời điểm không.
10. Dùng synthetic token/AS stub để tái hiện, không lấy token production của user làm fixture.

### 26.3. Quyết định

- **Pause** nếu nguyên nhân chưa rõ hoặc có dấu hiệu cross-audience/fail-open.
- **Rollback cohort hẹp** nếu legacy path vẫn an toàn và được phê duyệt.
- **Emergency cutoff** nếu legacy key/token bị compromise hoặc token confusion đang bị khai thác.
- **Không** bật legacy issuance toàn hệ chỉ vì một RS lỗi.

### 26.4. Sau khắc phục

Chạy lại positive/negative matrix, kiểm tra metrics và synthetic revocation, xác nhận không còn token path bypass. Ghi lại cohort/policy version đã rollback và deadline kết thúc.

## 27. Runbook: legacy JWT acceptance vẫn còn sau cutoff

Đây là dấu hiệu migration chưa hoàn tất hoặc có route/validator ngoài inventory.

### 27.1. Nguồn có thể

- Một RS pod chưa nhận config mới.
- Một SecurityFilterChain matcher không đúng hoặc chain order sai.
- Gateway/edge route trỏ nhầm service.
- Downstream service tự verify JWT độc lập.
- Client hoặc batch job giữ token cũ trong cache/queue.
- JWT validation cache/JWKS config còn bật.
- Một issuer alias/legacy registration khác chưa freeze.
- Token được mint bởi một AS khác nhưng cùng format.

### 27.2. Cách kiểm tra

1. So sánh acceptance metric theo resource server/region/cohort.
2. Xác minh token issuer alias và deployment version từ trusted telemetry.
3. Kiểm tra filter chain selection và fallback chain.
4. Rà soát service-to-service traffic và asynchronous consumers.
5. Kiểm tra AS issuance logs sau cutoff, không ghi token.
6. Dùng JWT test token đã hết hạn/issuer bị retire để xác minh reject.
7. Xác minh mọi replicas đã nạp policy mới.

### 27.3. Không retire signing key quá sớm để ép hệ thống

Nếu có traffic JWT hợp lệ còn TTL, xóa key ngay có thể gây downtime và che lấp inventory gap. Xác định owner/consumer trước, rồi drain/revoke theo policy. Nếu có compromise, thực hiện emergency key revocation theo incident severity.

## 28. Threat model cho giai đoạn dual issuance

Migration mở thêm các attack surfaces:

| Threat | Tác động | Kiểm soát |
|---|---|---|
| Downgrade request | Ép lấy JWT legacy | AS entitlement/allowlist |
| Token confusion | Gửi sai format/resource | Route policy và strict validator |
| JWT signature bypass | Accept JWT không verify | Strict signature/issuer/algorithm |
| Introspection abuse | Dùng RS caller để enumerate | Caller authorization, rate limit, response privacy |
| Replay of either token | Credential theft | Short TTL, secure storage, PoP binding nếu áp dụng |
| Revocation gap | Legacy JWT còn hiệu lực | Short lifetime/denylist/introspection |
| Audience confusion | Cross-API access | Audience allowlist cho cả hai formats |
| Scope drift | Một format quyền rộng hơn | Policy parity tests |
| Refresh race/reuse | Revoke family ngoài ý muốn | Serialize refresh và rotation handling |
| Custom response tampering | Client dùng token field sai | TLS, schema version, token/resource binding |
| Cache key collision | Reuse verdict sai context | Key theo issuer/caller/resource/policy |
| Issuer confusion | Gộp principal khác nhau | Issuer namespace và trusted mapping |
| Logging leakage | Bearer credentials bị lộ | Redaction headers/body/traces |
| AS outage | Không xác minh opaque token mới | Fail closed, HA, bounded cache |
| Legacy key compromise | JWT giả được ký | Key revocation, affected token response |

### 28.1. Dữ liệu token response là dữ liệu bí mật

Nếu custom response trả hai AT, response body có **hai bearer secrets**. Kiểm tra:

- API gateway body logging.
- HTTP client debug logs.
- Mobile crash reports.
- Browser network HAR exports.
- Reverse proxy caching.
- Support tickets/screenshots.
- Analytics instrumentation.

Không giả định Cache-Control: no-store tự bảo vệ mọi downstream logs hoặc client storage.

### 28.2. DPoP/mTLS vẫn phải giữ sender binding

Nếu một format có sender-constrained token và format kia là bearer thuần, migration không được vô tình hạ cấp sender protection. Nếu AS chỉ bind một token trong custom dual response, phải nêu rõ token nào có binding và RS kiểm tra thế nào. Token bound với key/certificate cũ không tự hợp lệ với key mới.

## 29. Privacy và telemetry trong migration

JWT có claims nhìn được sau base64url decode; opaque token thì không. Nhưng **cả hai đều nhạy cảm**:

- JWT claims có thể lộ subject, tenant, email, role hoặc internal identifiers.
- Opaque token là bearer credential, có thể replay.
- Introspection response có metadata định danh và authorization.
- Custom dual response tăng số credentials trong logs/caches.

### 29.1. Log fields được phép

Ví dụ event:

```json
{
  "event": "oauth_token_validation",
  "request_id": "req-test-44",
  "resource_server": "orders-api",
  "token_format": "opaque",
  "issuer_alias": "primary-as",
  "cohort": "opaque-wave-3",
  "outcome": "accepted",
  "reason_code": "none"
}
```

Không log raw AT, RT, Authorization header, JWT full payload, private key, client secret, full introspection response hoặc arbitrary user/tenant IDs.

### 29.2. Không dùng token format để che thông tin nhạy cảm

Opaque token không hiển thị claims cho client nhưng AS/RS vẫn xử lý subject/tenant metadata. Dùng data minimization, RBAC, retention và audit giống như với JWT claims. Không expose internal migration cohort/policy details cho public clients nếu không cần.

### 29.3. Metric labels bounded

Dùng enum format jwt|opaque, result accepted|rejected|error, resource server alias và cohort allowlist. Không đưa token fingerprint, subject, email, tenant ID tùy ý hoặc request ID vào Prometheus labels.

## 30. Những hiểu lầm thường gặp về dual issuance

**“OAuth 2.0 token response chuẩn có hai access_token fields.”** Sai. Response chuẩn có một access_token; hai token cần custom extension hoặc request/resource flows riêng.

**“Dual issuance và dual validation là một.”** Sai. AS phát hành cả hai không có nghĩa mọi RS phải nhận cả hai.

**“Có thể đặt JWT vào refresh_token field để giữ tương thích.”** Sai. Refresh token có semantics riêng.

**“Client cũ sẽ tự hiểu custom legacy_access_token field.”** Sai. Client generic thường bỏ qua extension không nhận biết.

**“Hai token cùng grant chắc chắn có cùng scope/audience/exp.”** Sai. Phải tính và kiểm tra từng representation.

**“Cùng sub nghĩa cùng user.”** Không nếu issuer/namespace khác.

**“Opaque token active nghĩa API được phép.”** Sai. RS còn kiểm tra audience/scope/tenant/object policy.

**“JWT signature hợp lệ nghĩa token chưa bị revoke.”** Không. RS offline có thể không biết grant đã revoke.

**“Khi JWT validator lỗi, cứ thử introspection.”** Nguy hiểm. Có thể che lỗi signature/issuer hoặc tạo remote request amplification.

**“Khi introspection lỗi, cứ thử JWT.”** Nguy hiểm. Đây là downgrade/fallback không có trust policy.

**“Một opaque token có thể gửi đến mọi RS vì cùng AS phát hành.”** Sai. Audience/resource và caller policy vẫn giới hạn.

**“Dual issuance làm revocation dễ cho cả hai token.”** Không. JWT offline có thể vẫn được chấp nhận đến exp.

**“Tắt JWT issuance là có thể xóa ngay signing key.”** Sai. Cần drain/expire/revoke mọi JWT còn hợp lệ.

**“Opaque luôn an toàn hơn JWT.”** Sai. Security phụ thuộc validation, storage, scope, audience, revocation, key handling và threat model.

**“Dual issuance không tăng attack surface vì chỉ thêm một response field.”** Sai. Nó thêm bearer credential và lifecycle/telemetry paths.

**“Nếu AS trả cả hai token, client có thể tự chọn token nào tiện.”** Sai. Resource/format binding phải được xác định.

**“Rollback luôn bật lại JWT cho mọi client.”** Sai. Chỉ cohort được allowlist, có expiry và risk approval.

**“AS HTTP 401 nghĩa access token user expired.”** Không mặc định; có thể là RS caller credential.

**“Custom response đã có token_type Bearer một lần thì mô tả cả hai token.”** Không nếu token profiles/metadata khác; contract cần mô tả riêng.

**“Opaque token không cần được redact vì không decode được.”** Sai. Nó vẫn là bearer secret.

## 31. Checklist production cho Dual issuance

1. Xác định rõ mục tiêu migration và vì sao cần dual issuance.
2. Phân biệt dual issuance, dual validation và dual consumption.
3. Ưu tiên issuance theo client cohort hoặc resource-specific.
4. Nếu trả hai AT trong một response, có custom schema/version và client contract rõ.
5. Không dùng refresh_token field làm access token thứ hai.
6. Client cũ xử lý response extension đúng theo RFC/client library behavior.
7. Mỗi token có resource/audience/scope/expiry riêng.
8. AS chọn format theo trusted server-side policy.
9. Không cho client/header tự override legacy entitlement.
10. Mỗi token representation có record/identifier riêng.
11. Grant revocation semantics cho cả JWT và opaque được document.
12. Biết rõ JWT offline revocation gap và lifetime tối đa.
13. Token response không được cache ở proxy/client intermediary.
14. Token issuance partial failure có compensation/idempotency.
15. Refresh token rotation/reuse detection được test.
16. Client token cache key theo issuer/client/resource/scope/format.
17. Client lưu bearer credentials an toàn và không log.
18. RS routes có validator explicit.
19. JWT validator enforce issuer/signature/algorithm/audience/expiry.
20. Opaque introspector enforce AS caller auth, active, audience/scope/expiry.
21. Không fallback JWT khi opaque introspection lỗi hoặc ngược lại.
22. Default deny cho routes không match filter chain.
23. Scope/authority mapping parity được test.
24. Subject mapping namespace theo issuer khi cần.
25. Tenant/object-level authorization giữ nguyên.
26. DPoP/mTLS sender binding không bị hạ cấp.
27. Opaque cache positive TTL không vượt expiration.
28. JWKS cache/key rotation được quản lý độc lập.
29. Introspection timeout/retry/rate limits có budget.
30. AS capacity được load test trước mở rộng cohort.
31. Metrics phân biệt issuance, JWT acceptance, opaque verdicts và local denials.
32. Labels bounded, không raw tokens/PII.
33. AS HTTP 401/403/429/5xx tách khỏi active:false.
34. Canary cohort có owner, sample size và duration.
35. Feature flags deterministic và có expiry.
36. Rollback chỉ áp cho cohort được phê duyệt.
37. Không bật lại legacy JWT key đã compromise.
38. Có synthetic expiry/revocation probes.
39. Cutoff legacy issuance có deadline.
40. Legacy token drain tính cả max TTL, clock skew và cache.
41. Không retire signing key trước khi token cũ hết hiệu lực/revoke.
42. RS không còn accept legacy sau cutoff.
43. Gateway/downstream services đã inventory.
44. AS/RS multi-region policy và issuer mapping nhất quán.
45. Client support/partner communications đã hoàn tất.
46. Runbook xử lý AS outage, response mismatch, cross-format confusion.
47. Test malformed JWT không bị gửi sang introspection.
48. Test opaque token không vào JWT-only route.
49. Test token từ resource khác bị reject.
50. Test active:false không tạo principal hoặc protected side effect.
51. Test wrong audience/scope/tenant trên cả hai paths.
52. Test custom response partial failure.
53. Test cache/retry/single-flight accounting.
54. Test telemetry không lộ raw JWT/opaque token.
55. Dashboard có legacy issuance/acceptance và opaque acceptance.
56. Alert legacy usage sau cutoff.
57. AS/RS security configuration có version/audit.
58. Feature flags và compatibility adapters có owner/retirement date.
59. Rollback không khôi phục revoked grant/RT hoặc compromised key.
60. Migration completion được xác nhận bởi metrics, owners và tests, không chỉ issuance count.

## 32. Kết luận

**Dual issuance** là một chiến lược migration để AS hỗ trợ cả JWT access token cũ và opaque access token mới trong một giai đoạn có giới hạn. Nó giúp client/RS chuyển đổi từng bước, nhưng đồng thời tạo thêm bearer credentials, token lifecycle, validation paths, cache behaviors và các tình huống revocation khác nhau. OAuth 2.0 token response chuẩn chỉ có một trường access_token; nếu cần trả cả hai trong cùng response, đó là **custom extension** phải được version hóa, client hiểu rõ và test backward compatibility. Trong nhiều hệ thống, phát token theo client cohort hoặc resource/audience trong các request riêng đơn giản và an toàn hơn.

Thiết kế tốt bắt đầu bằng **policy phía AS**, grant/token records riêng, audience/scope/lifetime rõ ràng và RS validation theo trusted route/resource. Không thử validator còn lại khi một token validation thất bại; không để JWT legacy vượt cutoff; không cho opaque token đi vào API sai audience; không bỏ qua introspection khi AS outage. Cần hiểu rằng opaque revocation qua introspection và JWT offline validation có **revocation latency khác nhau**, vì vậy logout/grant revoke không thể được mô tả giống nhau nếu không có cơ chế bổ sung.

Migration chỉ hoàn tất khi **issuance legacy đã freeze, token cũ đã drain/revoke, client/RS không còn dependency, legacy acceptance dừng, signing keys được retire đúng vòng đời và rollback flags đã hết hạn**. Kết hợp canary, metrics theo format, fault tests, synthetic revocation và runbooks sẽ giúp dual issuance là một giai đoạn chuyển tiếp có thể kiểm soát, thay vì hai hệ token cùng tồn tại vô thời hạn.

## 33. Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): token endpoint, mục 5.1 về access token response, extension response parameters và client behavior.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer token presentation, invalid_token, insufficient_scope và security considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token/grant revocation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): active, RS caller authorization, token metadata và caching.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource-specific token requests và audience restriction.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): JWT access token claims/validation profile.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth security best practices, token replay and downgrade risks.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained proof and token binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS and certificate-bound token validation.
- [Spring Security 6.5 — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/jwt.html): JWT decoder, issuer/JWK validation and configuration.
- [Spring Security 6.5 — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): introspection, OpaqueTokenIntrospector and opaque principal mapping.
- [Spring Security 6.5 — Multiple HttpSecurity Instances](https://docs.spring.io/spring-security/reference/6.5/servlet/configuration/java.html): multiple SecurityFilterChain instances, ordering and matchers.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): metric names, units and bounded labels.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, rates and time windows.
- [OWASP — OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth implementation and token security recommendations.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): protecting bearer tokens and client credentials.
