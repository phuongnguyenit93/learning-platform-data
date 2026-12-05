# Dự án thực hành: Tạo OAuth 2.0 token introspection endpoint

**Chương:** Dự án thực hành  
**Bài học:** Tạo introspection endpoint  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong dự án này, bạn xây dựng một **Authorization Server (AS) có endpoint introspection cho opaque access token**, sau đó kết nối một Resource Server (RS) để xác minh token và kiểm tra quyền. Kết quả là một luồng end-to-end: AS phát hành token ngẫu nhiên, lưu trạng thái token, RS xác thực với AS, gửi token tới introspection endpoint, nhận quyết định `active` và chỉ truy cập API khi audience, scope, tenant, expiry và các policy liên quan đều hợp lệ.

Endpoint introspection là một phần của trust boundary. Nó không phải API tra cứu token công khai. Caller phải là một OAuth client/Resource Server đã được xác thực và được cấp quyền introspect. AS chỉ trả metadata mà caller được phép biết. Token không hợp lệ, hết hạn hoặc đã revoke thường được biểu diễn bằng HTTP 200 với `active:false`; lỗi xác thực caller, lỗi request và lỗi hạ tầng phải được phân loại riêng.

Bài dùng Spring Boot/Spring Security làm ví dụ triển khai. Với production, ưu tiên protocol endpoint được cung cấp bởi Authorization Server framework như Spring Authorization Server nếu phiên bản và profile đang dùng hỗ trợ. Khi framework quản lý endpoint, token store, client authentication và authorization service, hãy cấu hình extension points chính thức thay vì tự viết lại protocol. Phần controller/service dưới đây mô tả một implementation tham chiếu để hiểu các thành phần và hợp đồng cần có.

> **Mục tiêu hoàn thành:** có endpoint POST **/oauth2/introspect** chạy qua TLS, chỉ nhận caller đã xác thực, tra cứu opaque access token từ nguồn dữ liệu có thẩm quyền, tính trạng thái active đúng, trả JSON theo RFC 7662, bảo vệ metadata, xử lý revoke/expiry nhất quán và có test chứng minh token active/inactive cùng các lỗi caller/dependency.

Các client ID, issuer, host, token, tenant, database schema và thời gian trong bài là dữ liệu minh họa. Thay bằng giá trị của môi trường thực tế; không dùng secret/token production trong ví dụ hoặc test.

## 1. Kết quả và phạm vi dự án

### Sản phẩm cần xây dựng

1. **AS token endpoint hoặc token fixture issuer** tạo opaque access token ngẫu nhiên.
2. **Token state store** lưu digest của token cùng issuer, client, subject, scope, audience, expiry và revocation state.
3. **Introspection endpoint** nhận token qua form body, xác thực RS caller và trả trạng thái.
4. **RS client** gọi endpoint bằng client authentication đã đăng ký.
5. **Protected API** kiểm tra active, audience, scope và tenant/object policy.
6. **Test suite** kiểm tra happy path, inactive token, client authentication, metadata disclosure, expiry, revocation, lỗi DB và isolation.
7. **Operational signals** theo dõi latency, outcomes, rate limits và audit mà không log raw token.

### Không nằm trong phạm vi

- Xây dựng toàn bộ trang đăng nhập/consent UI.
- Thay thế OpenID Connect Provider hoặc identity provider.
- Phát hành JWT thay cho opaque token.
- Tự triển khai mật mã, TLS hoặc OAuth client authentication primitives.
- Dùng introspection để thay thế mọi authorization check ở domain service.

## 2. Kiến trúc tổng thể

```mermaid
flowchart LR
    C["OAuth Client"] -->|"Authorization / token grant"| T["AS Token Endpoint"]
    C -->|"Bearer opaque token"| G["API Gateway / Resource Server"]
    G -->|"POST /oauth2/introspect"| I["AS Introspection Endpoint"]
    I -->|"Read token state"| S[("Token State Store")]
    T -->|"Persist token digest + metadata"| S
    R["Revocation Endpoint"] -->|"Mark revoked"| S
    I --> A["Audit / Security Events"]
    T --> A
    R --> A
    G --> P["API Authorization Policy"]
    P --> D[("Business Data")]
```

### Luồng request

1. OAuth Client lấy access token từ AS theo grant được phép.
2. Client gửi access token trong Bearer Authorization header tới API.
3. RS trích xuất token, xác định issuer/tenant/resource context từ cấu hình tin cậy.
4. RS gọi introspection endpoint bằng **RS caller credential** và truyền access token trong form body.
5. AS xác thực RS caller và kiểm tra caller có quyền introspect.
6. AS tra cứu token state, kiểm tra expiry, revocation, grant/client state và policy liên quan.
7. AS trả `active` cùng metadata được phép tiết lộ.
8. RS kiểm tra audience, scope, tenant, sender constraint và object/business policy.
9. RS cho phép hoặc từ chối request.

### Hai credential khác nhau

- **Access token:** credential của OAuth Client dùng gọi protected API.
- **RS introspection credential:** credential của workload/RS dùng xác thực với AS để hỏi trạng thái token.

Không dùng access token của end user làm client secret cho introspection. Không dùng RS secret làm Bearer token gọi business API.

## 3. Hợp đồng endpoint theo RFC 7662

Endpoint ví dụ:

```text
POST https://id.example.com/oauth2/introspect
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-client-authentication>

token=<opaque-access-token>&token_type_hint=access_token
```

### Request parameters

| Parameter | Bắt buộc | Ý nghĩa |
|---|---|---|
| `token` | Có | Token cần introspect. |
| `token_type_hint` | Không | Gợi ý loại token, ví dụ `access_token`; chỉ là hint. |
| Extension parameters | Theo profile | Chỉ thêm khi có contract và security review. |

Request dùng `application/x-www-form-urlencoded`. Không đưa token vào URL query string vì URL thường xuất hiện trong access logs, browser history, proxy logs và monitoring. Endpoint chỉ nhận HTTPS/TLS trong môi trường production.

### Response

Token active có thể trả:

```json
{
  "active": true,
  "scope": "orders.read orders.cancel",
  "client_id": "support-portal",
  "sub": "user-482",
  "aud": ["api://orders"],
  "iss": "https://id.example.com",
  "iat": 1796470200,
  "exp": 1796472000,
  "token_type": "Bearer"
}
```

Token không active:

```json
{
  "active": false
}
```

Theo RFC 7662, `active` là Boolean bắt buộc. Các thuộc tính khác là metadata tùy chọn và chỉ nên được trả khi cần thiết, đúng authorization và không làm lộ thông tin nhạy cảm.

### HTTP semantics cần giữ

| Tình huống | Response thường dùng | Ý nghĩa |
|---|---|---|
| Request hợp lệ, token active | HTTP 200 + `active:true` | AS xác nhận token active tại thời điểm lookup. |
| Request hợp lệ, token unknown/expired/revoked | HTTP 200 + `active:false` | Token decision là inactive. |
| Thiếu/sai request parameter | HTTP 400 | Request không hợp lệ. |
| RS caller chưa xác thực | HTTP 401 | Client authentication thất bại. |
| RS caller đã xác thực nhưng không được phép gọi endpoint | HTTP 403 | Caller thiếu permission. |
| Rate limit | HTTP 429 nếu deployment áp dụng | Caller vượt quota. |
| AS/database/network lỗi | HTTP 5xx hoặc timeout | Không có token decision đáng tin. |

**Không trả HTTP 401 cho mọi token inactive.** HTTP 401 tại endpoint này thường liên quan caller authentication. Một token inactive được biểu diễn trong response body bằng `active:false`, không phải bằng lỗi đăng nhập của RS caller.

## 4. Xác thực và phân quyền Resource Server caller

Introspection endpoint phải được bảo vệ. AS cần biết ai đang hỏi và có cho phép workload đó introspect hay không.

### Các phương thức client authentication

- **HTTP Basic với client ID/secret:** phổ biến với confidential client. Khi dùng OAuth Basic, client ID và secret được encode theo quy tắc form URL encoding trước khi Base64 theo RFC 6749.
- **Mutual TLS:** AS xác minh client certificate và map certificate identity tới client registration.
- **private_key_jwt:** Client ký assertion theo profile được AS hỗ trợ.
- **Phương thức khác:** chỉ khi AS/profile hỗ trợ và được security review.

Dùng TLS cho toàn bộ kết nối. Không tự viết password comparison, JWT signature validation hoặc certificate trust logic nếu framework/PKI đã cung cấp cơ chế chuẩn.

### Quyền gọi endpoint và quyền xem một token

Hai quyết định cần tách:

1. **Endpoint permission:** caller có quyền sử dụng introspection endpoint không?
2. **Token/resource permission:** caller có được biết trạng thái và metadata của token này không?

Một RS thường introspect token được cấp cho một OAuth Client khác. Vì vậy, không mặc định bắt `token.client_id == caller.client_id`. Thay vào đó, policy có thể kiểm audience/resource, tenant, RS registration và quyền introspection được cấp cho caller.

Nếu caller không được phép introspect token thuộc resource/tenant ngoài phạm vi, AS phải từ chối disclosure theo contract (ví dụ HTTP 403 với body tổng quát). Không trả metadata nhạy cảm; không nhầm quyền xem token với trạng thái active của token. Resource Server vẫn phải tự kiểm audience trong response được phép nhận.

Caller authorization failure là lỗi quyền truy vấn, không phải bằng chứng token đã hết hạn hoặc bị revoke. Trả 403 tổng quát, không kèm token metadata hay reason chi tiết. Vì token unknown có thể trả `active:false`, cần giới hạn quyền introspection theo workload, dùng token entropy cao và rate limit để giảm khả năng dò trạng thái. Nếu một AS profile chọn biểu diễn token ngoài phạm vi caller bằng `active:false` để che sự tồn tại, phải ghi rõ đó là semantics của profile và kiểm thử nhất quán.

### Ví dụ policy

```text
RS caller: orders-resource-server
Allowed resources: api://orders
Allowed tenants: tenant-001, tenant-002
Permission: token.introspect

Token target:
  audience: api://orders
  tenant: tenant-001

Decision:
  caller may introspect this token
```

Nếu caller không có quyền với resource đích, endpoint từ chối caller theo policy thay vì tiết lộ claims. Không lấy issuer/resource URL từ request do Client tự chọn.

## 5. Thiết kế opaque token an toàn

Opaque token nên là chuỗi ngẫu nhiên, khó đoán, được sinh bằng cryptographically secure random generator. Token không cần nhúng subject, scope, expiry hay tenant vào string.

Ví dụ định dạng minh họa:

```text
ot1_<base64url-encoded-random-bytes>
```

Prefix chỉ để nhận diện format/version, không chứa quyền. Không dùng UUID ngắn, timestamp, sequence ID, email hoặc user ID làm bearer token.

### Token entropy

- Dùng CSPRNG của nền tảng.
- Chọn entropy đủ lớn; 256 bit ngẫu nhiên là lựa chọn mạnh và đơn giản cho access token.
- Encode bằng Base64URL hoặc format an toàn tương đương.
- Không tái sử dụng token.
- Giới hạn độ dài request token để tránh request body abuse.
- Không đưa token vào URL, exception message, logs hoặc metrics.

### Token lookup

AS cần tra cứu token mà không lưu raw bearer credential. Một thiết kế phổ biến là lưu digest:

```text
digest = HMAC-SHA-256(token_lookup_key_version, raw_token)
lookup by (digest_key_version, digest)
```

Có thể dùng SHA-256 digest cho token ngẫu nhiên entropy cao; HMAC có lợi ích giảm khả năng correlate digest nếu database bị đọc trái phép nhưng cần quản lý key version/rotation. Chọn một cách, tài liệu hóa key lifecycle và benchmark lookup. Không tự tạo hash scheme yếu.

Khi rotate HMAC key, AS phải tiếp tục tra được token đã phát hành bằng key cũ. Có thể mang digest-key version trong prefix không bí mật của token (ví dụ phiên bản format), hoặc tính candidate digest bằng các key version còn hiệu lực. Chỉ retire key cũ sau khi mọi token tạo bằng key đó đã hết hạn/revoke và hết retention window cần thiết. Không đổi key mà quên migration lookup.

## 6. Token data model

Một access token record có thể chứa:

| Field | Type minh họa | Ý nghĩa |
|---|---|---|
| `token_id` | UUID/internal ID | ID nội bộ không gửi như bearer token. |
| `token_digest` | BYTEA/BINARY | Digest/HMAC của raw token. |
| `digest_key_version` | VARCHAR | Phiên bản HMAC key nếu dùng. |
| `token_type` | ENUM | `ACCESS` hoặc loại được AS quản lý. |
| `issuer` | VARCHAR | Issuer đã phát hành token. |
| `client_id` | VARCHAR | OAuth Client được cấp token. |
| `subject_id` | VARCHAR nullable | Subject nếu token đại diện user. |
| `tenant_id` | VARCHAR nullable | Tenant context nếu có. |
| `audiences` | JSON/relational | Resource identifiers được cấp. |
| `scopes` | JSON/relational/text | Tập scope được grant. |
| `issued_at` | TIMESTAMP | Thời điểm cấp. |
| `not_before` | TIMESTAMP nullable | Thời điểm bắt đầu hợp lệ nếu có. |
| `expires_at` | TIMESTAMP | Thời điểm hết hạn. |
| `revoked_at` | TIMESTAMP nullable | Thời điểm revoke. |
| `grant_id` | VARCHAR/UUID | Grant/session liên quan. |
| `sender_binding` | JSON nullable | Confirmation data như certificate/key thumbprint. |
| `status_version` | BIGINT | Version/epoch để đồng bộ state nếu dùng. |

### Ràng buộc database

- Unique index trên digest key version + digest.
- Index theo grant/client/tenant nếu cần cho revoke và administration.
- Không index hoặc expose raw token.
- Dùng UTC timestamps và precision nhất quán.
- Lưu revocation state bền vững; không chỉ giữ trong process memory.
- Có transaction semantics rõ cho issue/revoke.
- Có retention/cleanup job cho expired records theo data policy.

## 7. Ví dụ schema SQL

Schema sau minh họa PostgreSQL. Điều chỉnh type, index và partitioning theo volume/DB thực tế.

```sql
CREATE TABLE oauth_access_token (
    token_id UUID PRIMARY KEY,
    digest_key_version SMALLINT NOT NULL,
    token_digest BYTEA NOT NULL,
    issuer VARCHAR(512) NOT NULL,
    client_id VARCHAR(200) NOT NULL,
    subject_id VARCHAR(300),
    tenant_id VARCHAR(200),
    audiences JSONB NOT NULL,
    scopes TEXT NOT NULL,
    issued_at TIMESTAMPTZ NOT NULL,
    not_before TIMESTAMPTZ,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    grant_id UUID,
    sender_binding JSONB,
    status_version BIGINT NOT NULL DEFAULT 1,
    CONSTRAINT uq_access_token_digest
      UNIQUE (digest_key_version, token_digest)
);

CREATE INDEX ix_access_token_expiry
    ON oauth_access_token (expires_at);

CREATE INDEX ix_access_token_grant
    ON oauth_access_token (grant_id);

CREATE INDEX ix_access_token_client_tenant
    ON oauth_access_token (client_id, tenant_id);
```

Không đưa `token_digest` vào metric labels hoặc application logs. Database backup, access control, encryption at rest và retention cần theo data classification.

## 8. Quy tắc xác định token active

Một token không active chỉ vì database có record. AS phải đánh giá trạng thái theo policy.

Một biểu thức tham khảo:

\[
Active =
KnownToken
\land CorrectTokenType
\land IssuerValid
\land NotRevoked
\land NotExpired
\land NotBeforeSatisfied
\land GrantAndClientValid
\]

Không phải deployment nào cũng dùng tất cả điều kiện này. Hãy định nghĩa rõ `active` có bao gồm trạng thái user/tenant/client disabled, grant revoked hoặc sender-binding status hay không. Không thay đổi semantics âm thầm giữa các phiên bản.

### Điều kiện inactive thường gặp

- Token không tồn tại trong issuer/token store này.
- Token đã hết hạn.
- Token đã bị revoke.
- Token chưa tới `not_before`.
- Token không phải loại token endpoint này được phép introspect.
- Grant/session đã bị revoke theo policy.
- Client bị disable nếu AS policy quy định token của client đó không còn active.
- Tenant/subject bị disable nếu deployment yêu cầu trạng thái đó ảnh hưởng active decision.

### Clock handling

- Đồng bộ AS/DB bằng time service được quản lý.
- So sánh expiry bằng UTC Instant/DB timestamp, không parse locale string.
- Dùng safety margin phù hợp cho clock skew.
- Không kéo dài expiry bằng cache.
- Không coi missing expiry là sống vô hạn nếu AS contract yêu cầu lifetime hữu hạn.

## 9. Luồng xử lý trong service

Một request introspection nên đi qua các bước theo thứ tự:

1. Framework xác thực RS caller.
2. Kiểm tra caller có quyền dùng endpoint.
3. Validate `token` parameter và giới hạn kích thước.
4. Parse `token_type_hint` như một hint, không phải bằng chứng loại token.
5. Tính digest của raw token.
6. Tra cứu trong issuer/token store đúng.
7. Kiểm tra caller có quyền introspect token/resource context theo registration.
8. Tính trạng thái active từ source of truth.
9. Nếu token inactive, trả response tối thiểu `active:false`.
10. Nếu token active và caller được phép xem, lọc metadata theo disclosure policy.
11. Ghi audit event đã redacted.
12. Trả JSON và cache directives phù hợp.

### Pseudocode

```text
function introspect(request, authenticatedCaller):
    requireCallerAuthentication(authenticatedCaller)
    requireEndpointPermission(authenticatedCaller)

    token = requireNonBlank(request.token)
    enforceMaximumTokenLength(token)

    hint = parseOptionalTokenTypeHint(request.token_type_hint)
    digest = tokenDigester.digest(token)

    record = tokenRepository.findByDigest(digest)
    if record is absent:
        auditInactiveLookup(authenticatedCaller, reason="not_found")
        return { active: false }

    if not callerMayInspect(authenticatedCaller, record.resource, record.tenant):
        throw genericForbiddenWithoutMetadata()

    now = clock.instant()
    if not tokenStatePolicy.isActive(record, now):
        auditInactiveLookup(authenticatedCaller, reason="inactive")
        return { active: false }

    metadata = disclosurePolicy.filter(record, authenticatedCaller)
    auditActiveLookup(authenticatedCaller, metadataSummary)
    return { active: true, ...metadata }
```

Audit reason nên được kiểm soát. Không trả reason chi tiết như “token expired at…” hoặc subject information cho caller nếu điều đó không cần thiết.

## 10. Active response và metadata disclosure

`active:true` không có nghĩa AS phải trả mọi cột trong token record. Chỉ trả metadata RS cần để thực thi authorization.

| Field | Có thể dùng cho | Lưu ý |
|---|---|---|
| `active` | Quyết định token state | Bắt buộc; Boolean. |
| `scope` | RS authorization | Chuỗi scope phân tách bằng dấu cách theo contract. |
| `client_id` | Xác định OAuth Client đã được cấp token | Không phải RS caller ID. |
| `sub` | Subject identifier | Chỉ trả nếu caller cần và được phép. |
| `aud` | Resource server validation | Dùng exact audience semantics. |
| `iss` | Issuer validation/context | Không để Client chọn issuer tùy ý. |
| `exp` | Expiry validation | Unix timestamp theo contract. |
| `iat` | Issue time | Có thể hữu ích cho policy/audit. |
| `nbf` | Not-before | Kiểm nếu được trả. |
| `token_type` | Token usage context | Ví dụ Bearer. |
| `jti` | Token identifier nếu có | Không thay raw token; hạn chế disclosure. |
| `cnf` | Sender constraint | Chỉ khi profile và RS cần. |

### Không trả mặc định

- Email, phone, address hoặc profile đầy đủ.
- Password, refresh token, client secret hoặc private key.
- Database primary key không cần thiết.
- Internal risk score hoặc fraud signals ngoài policy.
- Admin notes, session secrets, device fingerprint không cần cho RS.
- Claims của tenant/resource khác.

### Response inactive nên tối giản

Response inactive thường chỉ cần:

```json
{
  "active": false
}
```

Không trả thêm subject, client ID, expiry hay reason nếu token inactive. Điều này hạn chế thông tin rò rỉ và đơn giản hóa RS logic.

## 11. Spring Boot controller tham chiếu

Ví dụ dưới đây giả định một **client-authentication filter/provider** đã xác thực RS caller và đặt `IntrospectionClientPrincipal` vào SecurityContext. Đoạn controller không tự xác thực Basic secret; production phải dùng OAuth Authorization Server framework hoặc một authentication provider đã được review.

### Principal và response DTO

```java
import java.util.Set;

public record IntrospectionClientPrincipal(
        String clientId,
        Set<String> permittedAudiences,
        Set<String> permittedTenants,
        Set<String> permissions) {

    public boolean mayCallIntrospection() {
        return permissions.contains("token.introspect");
    }
}
```

```java
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record IntrospectionResponse(
        boolean active,
        String scope,
        @JsonProperty("client_id") String clientId,
        @JsonProperty("token_type") String tokenType,
        @JsonProperty("sub") String subject,
        @JsonProperty("aud") List<String> audience,
        @JsonProperty("iss") String issuer,
        @JsonProperty("iat") Long issuedAt,
        @JsonProperty("nbf") Long notBefore,
        @JsonProperty("exp") Long expiresAt) {

    public static IntrospectionResponse inactive() {
        return new IntrospectionResponse(
            false, null, null, null, null, null, null, null, null, null);
    }
}
```

### Controller

```java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
public class TokenIntrospectionController {

    private final TokenIntrospectionService service;

    public TokenIntrospectionController(TokenIntrospectionService service) {
        this.service = service;
    }

    @PostMapping(
        path = "/oauth2/introspect",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<IntrospectionResponse> introspect(
            @RequestParam("token") String token,
            @RequestParam(value = "token_type_hint", required = false)
                String tokenTypeHint,
            @AuthenticationPrincipal IntrospectionClientPrincipal caller) {

        if (caller == null || !caller.mayCallIntrospection()) {
            throw new IntrospectionCallerForbiddenException();
        }

        IntrospectionResponse response =
            service.introspect(token, tokenTypeHint, caller);

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .header(HttpHeaders.PRAGMA, "no-cache")
            .body(response);
    }
}
```

Điểm cần chú ý:

- Endpoint nhận form-urlencoded, không nhận token trong URL.
- Controller chỉ chạy sau client authentication filter.
- Caller thiếu permission endpoint được xử lý như caller authorization failure.
- Token unknown/expired/revoked trả response inactive theo contract.
- `Cache-Control: no-store` và `Pragma: no-cache` ngăn response introspection bị cache ngoài ý muốn.
- Không log parameter `token` hoặc dump request body.

Đây là các đoạn tham chiếu, không phải một ứng dụng hoàn chỉnh có thể copy nguyên trạng. Cần thêm exception mapping, validation, client authentication provider, repository, migrations, TLS và integration tests.

## 12. Service và repository tham chiếu

### Domain model

```java
import java.time.Instant;
import java.util.List;
import java.util.Set;
import java.util.UUID;

public record AccessTokenRecord(
        UUID tokenId,
        String issuer,
        String tokenType,
        String clientId,
        String subjectId,
        String tenantId,
        List<String> audiences,
        Set<String> scopes,
        Instant issuedAt,
        Instant notBefore,
        Instant expiresAt,
        Instant revokedAt,
        UUID grantId,
        boolean clientEnabled,
        boolean grantActive) {
}
```

### Repository contract

```java
import java.util.Optional;

public record TokenDigest(short keyVersion, byte[] value) {}

public interface TokenDigester {
    TokenDigest digest(String rawToken);
}

public interface AccessTokenRepository {
    Optional<AccessTokenRecord> findByDigest(short keyVersion, byte[] digest);
}
```

Implementation có thể dùng JPA/JDBC/R2DBC. Query phải dùng prepared statements/parameter binding, index digest và chỉ lấy các cột cần thiết. Không concatenate raw token vào SQL.

### Token state policy

```java
import java.time.Clock;
import java.time.Instant;

public final class TokenStatePolicy {

    private final Clock clock;

    public TokenStatePolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isActive(AccessTokenRecord token) {
        Instant now = clock.instant();

        if (!"ACCESS".equals(token.tokenType())) {
            return false;
        }
        if (!token.clientEnabled() || !token.grantActive()) {
            return false;
        }
        if (token.revokedAt() != null) {
            return false;
        }
        if (token.expiresAt() == null || !token.expiresAt().isAfter(now)) {
            return false;
        }
        if (token.notBefore() != null && token.notBefore().isAfter(now)) {
            return false;
        }
        return true;
    }
}
```

Đây là policy ví dụ. Nếu AS có thêm subject/tenant disable, sender binding hoặc risk state thì bổ sung vào policy và test. Nếu deployment không dùng một field, không giả vờ field đó tồn tại.

### Service

```java
public class TokenIntrospectionService {

    private final AccessTokenRepository repository;
    private final TokenDigester digester;
    private final TokenStatePolicy statePolicy;
    private final IntrospectionDisclosurePolicy disclosurePolicy;
    private final IntrospectionAudit audit;
    private final CallerAuthorizationPolicy callerPolicy;

    public TokenIntrospectionService(
            AccessTokenRepository repository,
            TokenDigester digester,
            TokenStatePolicy statePolicy,
            IntrospectionDisclosurePolicy disclosurePolicy,
            IntrospectionAudit audit,
            CallerAuthorizationPolicy callerPolicy) {
        this.repository = repository;
        this.digester = digester;
        this.statePolicy = statePolicy;
        this.disclosurePolicy = disclosurePolicy;
        this.audit = audit;
        this.callerPolicy = callerPolicy;
    }

    public IntrospectionResponse introspect(
            String rawToken,
            String tokenTypeHint,
            IntrospectionClientPrincipal caller) {

        if (rawToken == null || rawToken.isBlank()
                || rawToken.length() > 8192) {
            throw new InvalidIntrospectionRequestException();
        }

        TokenDigest digest = digester.digest(rawToken);
        var optional = repository.findByDigest(
            digest.keyVersion(), digest.value());

        if (optional.isEmpty()) {
            audit.inactiveLookup(caller.clientId(), "not_found");
            return IntrospectionResponse.inactive();
        }

        AccessTokenRecord token = optional.get();

        if (!callerPolicy.mayInspect(caller, token)) {
            throw new IntrospectionCallerForbiddenException();
        }

        if (!statePolicy.isActive(token)) {
            audit.inactiveLookup(caller.clientId(), "inactive");
            return IntrospectionResponse.inactive();
        }

        IntrospectionResponse response =
            disclosurePolicy.toResponse(token, caller);

        audit.activeLookup(caller.clientId(), token.tokenId());
        return response;
    }
}
```

Đây là các thành phần tham chiếu; interface phụ trợ như `TokenDigester`, `IntrospectionDisclosurePolicy`, `IntrospectionAudit` và `CallerAuthorizationPolicy` cần được định nghĩa theo dự án. Caller policy phải kiểm tra audience/resource và tenant theo registration. Nếu policy yêu cầu caller có quyền trên tất cả audiences, dùng all-match; nếu chỉ introspect một target resource, xác định resource đó từ trusted route/caller context, không lấy từ header do Client tự khai.

Ví dụ service không dùng `tokenTypeHint` để quyết định trạng thái. Repository được cấu hình theo issuer của AS này; không nhận issuer URL từ request. Nếu dùng hint để chọn lookup path, vẫn phải kiểm tra token type thực tế trong record. Disclosure policy chuyển scope set thành chuỗi phân tách bằng dấu cách và chỉ serialize claims được caller phép xem.

Trong production, nên tách `TokenStatePolicy`, `CallerAuthorizationPolicy`, `MetadataDisclosurePolicy`, `TokenDigester` và audit adapter thành các thành phần có test riêng. Không để một service method khổng lồ trộn protocol, database, security và logging.

## 13. Client authentication trong Spring Security

Client authentication phải xảy ra trước khi controller được gọi. Với Spring Authorization Server, dùng client registration, registered authentication method và endpoint configurer/provider mà framework hỗ trợ. Framework sẽ quản lý parsing credential, client lookup, secret encoder, certificate mapping và authentication result.

Nếu xây custom AS:

- Có một filter chain riêng cho `/oauth2/introspect`.
- Chỉ chấp nhận authentication method được đăng ký cho client.
- Dùng secret encoder/credential verifier đã được quản lý.
- Không chấp nhận client ID/secret trong query string.
- Không cho phép anonymous caller.
- Không lấy `client_id` từ request body làm identity đã xác thực.
- Map authenticated principal vào client registration/permission.
- Kiểm client enabled, credential expiry và allowed authentication method.
- Rate limit theo client identity sau khi xác thực; có lớp pre-auth limit theo network để chống abuse.

### HTTP Basic lưu ý

RFC 6749 Section 2.3.1 yêu cầu encode client identifier và client password bằng application/x-www-form-urlencoded trước khi ghép `client_id:client_secret` và Base64. Một số ký tự đặc biệt có thể khiến cách tự tạo header Basic sai. Dùng OAuth client library/framework thay vì tự ghép chuỗi.

### Không dùng user Bearer authentication thay thế

RS caller cần được nhận diện là workload/client được phép introspect. Nếu endpoint chỉ chấp nhận user Bearer token, một end user có thể tìm cách gọi endpoint và truy vấn trạng thái token khác. Tách client authentication khỏi access token đang được kiểm tra.

## 14. Security filter chain và CSRF

Endpoint là machine-to-machine API, không phải browser form. Có thể cấu hình stateless security chain riêng và chỉ áp dụng CSRF exception/disable cho đúng endpoint nếu không dùng cookie/session authentication ở chain đó. Không disable CSRF toàn ứng dụng theo ví dụ rút gọn.

Các yêu cầu:

- Endpoint bắt buộc authenticated client.
- Session creation policy stateless.
- HTTPS bắt buộc tại ingress/application.
- Chỉ POST và form-urlencoded.
- Giới hạn request body và parameter size.
- Không bật CORS wildcard; thường không cần browser CORS cho endpoint này.
- Không redirect tới login page.
- Không cho static error page hoặc proxy trả HTML thay JSON.
- Security headers và network policy theo platform baseline.

## 15. Xử lý request lỗi và exception mapping

Tách protocol errors khỏi token decision:

| Lỗi | Ví dụ | Xử lý |
|---|---|---|
| `invalid_request` | Thiếu `token`, body malformed, parameter quá dài | HTTP 400 theo contract. |
| `invalid_client` | Basic secret sai, mTLS identity không hợp lệ | HTTP 401; không tra token. |
| Caller forbidden | Caller không có quyền gọi endpoint | HTTP 403 hoặc OAuth error mapping đã định nghĩa. |
| Token inactive | Unknown, expired, revoked | HTTP 200 với `active:false`. |
| Rate limit | Client vượt quota | HTTP 429 theo deployment contract. |
| Token store unavailable | DB timeout/connection failure | HTTP 5xx; không trả `active:false` giả. |
| Internal error | Serialization bug, unexpected exception | HTTP 500; không leak stack trace. |

### Không biến DB error thành inactive

Nếu DB timeout và service catch mọi exception rồi trả `active:false`, RS sẽ coi mọi token là không hợp lệ, che mất outage và tạo false denial. Nếu catch exception rồi trả `active:true`, đó là fail-open. Hãy trả dependency error và để RS fail closed theo contract.

## 16. Revocation và consistency

Revocation endpoint hoặc administrative action phải cập nhật token state trong nguồn dữ liệu có thẩm quyền.

```sql
UPDATE oauth_access_token
SET revoked_at = CURRENT_TIMESTAMP,
    status_version = status_version + 1
WHERE token_id = :token_id
  AND revoked_at IS NULL;
```

### Transactional rules

- Revoke phải commit trước khi AS báo hoàn tất theo contract.
- Introspection read phải nhìn thấy revoke trong freshness SLA.
- Nếu dùng read replica, consistency/replication lag phải đáp ứng revoke policy.
- Không cho phép restore snapshot cũ làm token đã revoke active trở lại.
- Grant/session revoke cần xác định tất cả access tokens liên quan.
- Event invalidation có thể giảm propagation delay nhưng không thay thế TTL/freshness bound.
- Audit commit timestamp và event delivery timestamp để đo revoke-to-deny.

### Race condition

Một introspection read có thể thấy active ngay trước khi revoke commit, rồi response tới RS sau đó. Nếu RS cache response, cần TTL bound, invalidation generation hoặc consistency mechanism để giới hạn stale decision. Không tuyên bố revoke tức thời nếu hệ thống có propagation window.

## 17. Cache directives và response privacy

RFC 7662 khuyến nghị introspection response có cache directives ngăn caching ngoài ý muốn. Một response thường dùng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache
```

Không dựa vào cache mặc định của proxy, CDN, Gateway hoặc browser. Không cho phép shared cache lưu introspection response.

Nếu một deployment có custom RS-side cache riêng, đó là policy tối ưu hóa tách biệt và phải được thiết kế theo AS contract, token expiry, revocation freshness, issuer/tenant isolation và security approval. Custom cache không được ghi đè `no-store` nếu AS contract yêu cầu không lưu.

## 18. Audit, logging và privacy

Audit cần trả lời ai đã introspect, vào lúc nào, từ RS nào, outcome gì và resource/tenant nào; không cần lưu raw token.

### Log fields phù hợp

- Request/correlation ID.
- Authenticated RS client alias.
- Issuer/resource alias.
- Tenant alias có bounded cardinality.
- Outcome: active, inactive, invalid_client, forbidden, rate_limited, unavailable.
- Latency và dependency status.
- Reason code nội bộ đã được kiểm soát.
- Timestamp UTC.
- Policy/config version.

### Không log

- Raw access/refresh token.
- Authorization header/Basic header.
- Client secret/private key.
- Full request/response body.
- Subject email/phone hoặc PII không cần thiết.
- Token digest/fingerprint như metric label.
- Stack trace có thể chứa request parameter.

Nếu cần correlate token trong incident, dùng internal event ID hoặc keyed fingerprint có access control và retention riêng. Fingerprint cũng là dữ liệu có thể correlate, không phải dữ liệu vô danh.

## 19. Rate limiting và chống token enumeration

Introspection endpoint có thể bị abuse để đoán token, làm tăng database load hoặc dò metadata. Biện pháp:

- Token entropy cao và không dự đoán được.
- Xác thực caller trước khi lookup token.
- Rate limit theo RS client, tenant/resource và global capacity.
- Giới hạn token parameter/body size.
- Bounded concurrency và request timeout.
- Không trả reason chi tiết cho token inactive.
- Không phân biệt response body giữa token unknown và token revoked nếu điều đó làm lộ trạng thái.
- Monitor active/inactive ratio, unusual token miss rate và caller behavior.
- Có quota/bulkhead để một RS không chiếm toàn bộ AS.

Không dùng raw token hoặc subject ID cardinality cao làm metrics labels.

Nếu caller được xác thực nhưng không có quyền với resource/tenant của token đã tìm thấy, trả lỗi caller authorization tổng quát và không tiết lộ metadata. Không trả lý do chi tiết như token thuộc tenant nào; đồng thời không cho caller thử nhiều issuer hoặc endpoint tùy ý.

## 20. Multi-tenant và nhiều Resource Server

Một AS có thể phục vụ nhiều tenant và nhiều RS. Caller authentication phải được gắn với resource/tenant permissions.

### Isolation checklist

- Issuer được resolve từ trusted configuration.
- Không cho Client gửi URL introspection tùy ý.
- RS caller chỉ được introspect resource/audience được cấp.
- Tenant context được xác minh server-side.
- Cache key, nếu có, namespace theo issuer/tenant/RS/resource.
- Token A không được thử với issuer B chỉ vì lookup thất bại.
- Metadata response không chứa claims tenant khác.
- Audit phân biệt RS caller và OAuth Client sở hữu token.

### Vì sao không dùng một shared RS credential?

Một credential dùng cho mọi RS làm tăng blast radius. Nếu có thể, đăng ký identity riêng theo RS/service hoặc theo trust boundary. Permission tối thiểu cho từng caller giúp AS giới hạn metadata disclosure và điều tra sự cố.

## 21. Kiểm thử unit cho active decision

Dùng fixed `Clock` để test expiry deterministically. Ví dụ:

```java
@Test
void expiredTokenIsInactive() {
    Clock clock = Clock.fixed(
        Instant.parse("2026-12-05T03:00:00Z"),
        ZoneOffset.UTC);

    TokenStatePolicy policy = new TokenStatePolicy(clock);

    AccessTokenRecord token = tokenFixture()
        .withExpiresAt(Instant.parse("2026-12-05T02:59:59Z"));

    assertFalse(policy.isActive(token));
}
```

Fixture builder ở đây là pseudocode; tạo builder/constructor phù hợp với domain model thực tế.

### Unit test matrix

| ID | Token state | Kỳ vọng |
|---|---|---|
| U01 | Token tồn tại, active, chưa hết hạn | Active. |
| U02 | Digest không tồn tại | Inactive. |
| U03 | `revoked_at` đã có | Inactive. |
| U04 | `expires_at` bằng/nhỏ hơn now | Inactive. |
| U05 | `not_before` ở tương lai | Inactive. |
| U06 | Client disabled theo policy | Inactive. |
| U07 | Grant/session revoked | Inactive. |
| U08 | Token audience ngoài caller permission | Caller authorization failure; không disclosure. |
| U09 | Tenant ngoài caller permission | Caller authorization failure; không disclosure. |
| U10 | Token type không phải access token | Inactive/unsupported theo contract. |
| U11 | Raw token null/blank/quá dài | Request error. |
| U12 | Database throws timeout | Dependency error, không active/inactive giả. |

## 22. Kiểm thử endpoint bằng MockMvc/integration test

Dùng synthetic token và RS test client. Không dùng token production. Test qua toàn bộ filter chain để xác minh caller authentication, authorization, content type và response headers.

### Endpoint test matrix

| ID | Request | Expected |
|---|---|---|
| I01 | Authenticated RS, valid active token | 200, `active:true`. |
| I02 | Authenticated RS, unknown token | 200, `active:false`. |
| I03 | Authenticated RS, expired token | 200, `active:false`. |
| I04 | Authenticated RS, revoked token | 200, `active:false`. |
| I05 | No caller credential | 401. |
| I06 | Invalid RS secret/certificate | 401. |
| I07 | Authenticated caller without endpoint permission | 403. |
| I08 | Caller asks token for unauthorized audience | 403, no metadata. |
| I09 | Missing `token` parameter | 400. |
| I10 | Malformed/oversized body | 400/413 per edge policy. |
| I11 | Wrong content type | 415. |
| I12 | Database unavailable | 5xx; never `active:false`. |
| I13 | Response headers | `Cache-Control: no-store`, `Pragma: no-cache`. |
| I14 | Inactive response | No subject/scope/client metadata. |
| I15 | Active response | Only allowed claims disclosed. |
| I16 | Token supplied in URL | Rejected/not supported; no token in access logs. |
| I17 | Rate limit exceeded | 429 per contract. |
| I18 | Tenant A caller asks tenant B token | 403, no cross-tenant metadata. |

### Ví dụ assertion

```java
mockMvc.perform(post("/oauth2/introspect")
        .with(authenticatedIntrospectionClient("orders-rs"))
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .param("token", syntheticActiveToken)
        .param("token_type_hint", "access_token"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.active").value(true))
    .andExpect(header().string(
        HttpHeaders.CACHE_CONTROL, containsString("no-store")));
```

Tên helper `authenticatedIntrospectionClient` là test utility do dự án cung cấp; không phải API built-in của Spring Security.

## 23. Contract test với Resource Server

AS và RS cần chia sẻ một contract versioned:

- Endpoint URL và issuer identity.
- Caller authentication method và credential rotation process.
- Request method/content type/required parameters.
- Response schema và data types.
- `active:false` semantics.
- Scope string parsing và audience representation.
- Error mapping 400/401/403/429/5xx.
- Cache directives.
- Timeout/rate limit behavior.
- Metadata disclosure policy.
- Revocation freshness expectations.

Contract test nên chạy trong CI của AS và RS, dùng token fixtures synthetic và test caller identities. Không để RS dựa vào field chưa được AS cam kết.

## 24. Chạy thử local bằng synthetic token

Ví dụ request minh họa; `RS_BASIC_AUTH_HEADER` và `SYNTHETIC_OPAQUE_TOKEN` phải được tạo bởi test environment/secret manager. Không đặt secret thật vào command line hoặc shell history.

```bash
curl --fail-with-body \
  --request POST \
  --url "https://localhost:8443/oauth2/introspect" \
  --header "Authorization: Basic $RS_BASIC_AUTH_HEADER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "token=$SYNTHETIC_OPAQUE_TOKEN" \
  --data-urlencode "token_type_hint=access_token"
```

Trong production, không bật verbose/trace nếu có nguy cơ in Authorization header hoặc body. Chỉ chạy từ network được phép và dùng certificate validation đúng. Nếu dùng mTLS, cấu hình client certificate từ secret manager/PKI integration, không truyền private key dạng text trong command.

### Kết quả mong đợi

Token synthetic active:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": ["api://orders"],
  "exp": 1796472000
}
```

Token synthetic đã revoke:

```json
{
  "active": false
}
```

## 25. Triển khai và vận hành

### Configuration

Tách cấu hình khỏi code:

- Issuer identifier.
- Introspection endpoint path.
- Client authentication method.
- Client registration/permission.
- Token store connection.
- Digest/HMAC key reference và key version.
- Request size/timeout.
- Rate limit/concurrency.
- Metadata disclosure policy.
- Audit sink.
- TLS trust and certificate configuration.

Secrets chỉ lấy từ secret manager hoặc workload identity platform. Không commit secret vào YAML/Helm values công khai, source code hoặc image.

### Health checks

- Liveness chỉ chứng minh process sống.
- Readiness kiểm dependency cần thiết để nhận introspection traffic.
- Synthetic check dùng test client/token riêng.
- Không dùng token user thật làm health check.
- Health endpoint không tiết lộ token store schema, secrets, client registrations hay internal topology.

### Observability

| Metric | Mục đích |
|---|---|
| Introspection requests/sec | Load tổng và theo RS alias. |
| Latency p50/p95/p99 | Hiệu năng endpoint. |
| Outcome counts | active/inactive/invalid_client/forbidden/rate_limited/unavailable. |
| Token store lookup latency | Database path. |
| DB pool wait/timeout | Connection saturation. |
| Revocation propagation lag | Freshness sau revoke. |
| Rate limit rejects | Abuse/noisy caller. |
| Response size | Metadata disclosure/regression. |
| 4xx/5xx ratio | Protocol/caller/dependency failures. |

Labels chỉ dùng bounded aliases. Không dùng token, subject, email, raw tenant ID không giới hạn hoặc digest làm label.

## 26. Failure modes và resilience

| Failure | AS behavior | RS behavior |
|---|---|---|
| Unknown token | 200 `active:false` | Reject token. |
| Token expired/revoked | 200 `active:false` | Reject token. |
| RS caller credential invalid | 401 | Alert/configure RS credential; không refresh user token. |
| RS caller forbidden | 403 | Correct registration/permission; fail closed. |
| AS database timeout | 5xx | Dependency failure; no principal. |
| AS overloaded | 429/503 theo policy | Bounded backoff, deadline, circuit breaker; fail closed. |
| Response malformed | 5xx/protocol error | Fail closed; alert. |
| Network/TLS failure | No response | Fail closed; fix trust/network. |
| Revocation replication lag | Consistency incident | Enforce freshness contract; avoid stale reads. |

### Retry policy

- Không retry `active:false`.
- Không retry 401/403 như thể token user sai; sửa caller identity/permission.
- Retry 429/503 chỉ khi policy cho phép, có backoff/jitter, bounded attempts và còn deadline.
- Không tạo retry ở nhiều tầng cùng lúc.
- Không retry POST introspection vô hạn khi AS quá tải.
- Không mở circuit breaker rồi tự accept token.

## 27. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Public endpoint không authentication | Token metadata disclosure/oracle. | Bắt buộc authenticated RS client. |
| Dùng user Bearer làm caller identity | End user có thể gọi introspection. | Client authentication riêng. |
| Chỉ kiểm token record tồn tại | Token expired/revoked vẫn active. | State policy đầy đủ. |
| Không kiểm audience/tenant caller permission | Cross-resource/tenant disclosure. | Caller authorization theo resource context. |
| Lưu raw token trong DB/log | Credential leak. | Digest/HMAC lookup, redaction. |
| Trả full subject profile | PII over-disclosure. | Metadata minimization. |
| Token inactive trả HTTP 401 | RS nhầm với invalid_client. | 200 + `active:false`. |
| DB timeout trả active:false | Che outage, false denial. | Dependency error riêng. |
| DB timeout trả active:true | Fail-open. | Không tạo principal khi thiếu evidence. |
| Không trả no-store | Proxy/shared cache lưu response. | Cache-Control/Pragma directives. |
| GET token qua URL | Token lọt vào logs/history. | POST form body. |
| Client ID lấy từ request body | Spoofable identity. | Lấy từ authenticated principal. |
| Không rate limit | Token guessing/DoS. | Per-client/global quota và bounded concurrency. |
| Revoke read từ replica stale | Token đã revoke vẫn active. | Consistent read/freshness SLA. |
| Gộp scope và audience | Token dùng nhầm API. | Validate riêng từng điều kiện. |

## 28. Definition of Done

Dự án chỉ hoàn thành khi các tiêu chí sau được chứng minh:

### Protocol

- [ ] Endpoint dùng POST và form-urlencoded.
- [ ] `token` là required; `token_type_hint` là optional hint.
- [ ] Response JSON có Boolean `active`.
- [ ] Token inactive được trả theo body contract.
- [ ] HTTP status phân biệt request, caller auth và dependency errors.

### Security

- [ ] HTTPS/TLS bắt buộc.
- [ ] Chỉ authenticated RS/client được introspect.
- [ ] Caller authorization giới hạn theo resource/tenant.
- [ ] Không lưu raw token.
- [ ] Không log token, secrets hoặc full request body.
- [ ] Metadata được lọc theo caller permission.
- [ ] Response có no-store/no-cache directives.
- [ ] Rate limiting và request-size limits được cấu hình.

### State correctness

- [ ] Expiry, not-before, revocation, grant/client state được kiểm theo policy.
- [ ] Token store read có consistency phù hợp.
- [ ] Revoke-to-deny được đo và đáp ứng SLA.
- [ ] Unknown, expired và revoked token đều được test.
- [ ] Restore/failover không làm token đã revoke active trở lại.

### RS integration

- [ ] RS caller credential khác access token.
- [ ] RS parse scope exact và kiểm audience.
- [ ] Tenant/object policy vẫn được thực thi.
- [ ] Timeout/5xx không tạo principal.
- [ ] Synthetic active/inactive end-to-end tests pass.

### Operations

- [ ] Dashboard và alert có bounded labels.
- [ ] Audit redaction và retention đã được review.
- [ ] Secret/certificate rotation có quy trình.
- [ ] Runbook cho 401/403/429/5xx/DB/replication đã có owner.
- [ ] Capacity/rate limit đã được load test.

## 29. Bài tập mở rộng

1. Thêm mTLS authentication cho RS caller và test certificate rotation.
2. Thêm token exchange/downscoping và xác minh scope/audience đầu ra.
3. Thêm grant-level revocation, bảo đảm mọi access token liên quan chuyển inactive.
4. Thêm tenant disable event và kiểm tra introspection phản ánh trạng thái theo SLA.
5. Thêm sender-constrained token metadata và kiểm proof ở RS.
6. Thêm durable revocation event stream cùng idempotent consumers.
7. Thử nghiệm database failover và chứng minh token revoked không active lại.
8. Load test với nhiều RS clients, đo p99, DB pool, rate limit và retry amplification.
9. Thêm response metadata disclosure policy riêng theo resource.
10. So sánh framework-managed introspection endpoint với custom implementation và ghi rõ trade-offs.

## 30. Câu hỏi ôn tập

**1. Introspection endpoint dùng để làm gì?**  
Cho Resource Server đã được xác thực hỏi Authorization Server về trạng thái và metadata của access token, đặc biệt với opaque token mà RS không tự đọc claims từ token string.

**2. Vì sao endpoint cần client authentication?**  
Vì introspection response có thể tiết lộ subject, scope, audience và trạng thái token. Chỉ RS/client được cấp quyền mới được truy vấn.

**3. Vì sao token truyền trong POST body?**  
Để tránh token xuất hiện trong URL query, access logs, browser history và các hệ thống telemetry thường ghi URL.

**4. `token_type_hint` có quyết định token type không?**  
Không. Đây chỉ là hint để AS tối ưu lookup. AS phải xác định token type từ trạng thái/contract thực tế.

**5. `active:false` khác HTTP 401 thế nào?**  
`active:false` là token decision cho request introspection hợp lệ. HTTP 401 thường là RS caller authentication failure.

**6. Vì sao không trả mọi claims khi active?**  
RS chỉ cần metadata để authorize. Trả quá nhiều làm lộ PII và thông tin của resource/tenant khác.

**7. Vì sao không lưu raw opaque token?**  
Raw token là bearer credential. Nếu database/log bị lộ, attacker có thể dùng trực tiếp token. Digest/HMAC giảm hậu quả của data disclosure.

**8. Vì sao không bắt token client_id phải bằng RS caller client_id?**  
OAuth Client lấy token và RS introspection caller thường là hai client khác nhau. Authorization phải dựa trên resource/tenant permissions, không đồng nhất hai identity.

**9. Khi database unavailable, có trả `active:false` không?**  
Không. AS không có bằng chứng để kết luận token inactive. Phải trả dependency error; RS fail closed.

**10. Vì sao response cần `Cache-Control: no-store`?**  
Để ngăn response nhạy cảm bị cache ngoài ý muốn và giữ trạng thái introspection được kiểm tra theo contract.

**11. Token có record trong DB có đủ để active không?**  
Không. Cần kiểm expiry, revocation, not-before, grant/client state và policy liên quan.

**12. Cần kiểm gì ngoài scope ở RS?**  
Issuer, audience, expiry, tenant, object ownership, business rules và sender proof nếu áp dụng.

**Ghi nhớ cốt lõi:** Introspection endpoint là một API bảo mật giữa AS và RS. AS phải xác thực caller, giới hạn quyền truy vấn, tra cứu token state có consistency, trả `active` đúng semantics và chỉ tiết lộ metadata cần thiết. RS phải phân biệt token inactive với caller authentication failure và dependency outage. Khi hoàn thành, hãy chứng minh bằng synthetic tests rằng token active được nhận, token expired/revoked bị từ chối, caller sai bị chặn, metadata không bị lộ và lỗi database không tạo ra quyết định authorization giả.

## 31. Tài liệu tham khảo chính thức

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Authorization Server — Protocol Endpoints](https://docs.spring.io/spring-authorization-server/reference/protocol-endpoints.html)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [PostgreSQL — Indexes](https://www.postgresql.org/docs/current/indexes.html)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP API Security Top 10](https://owasp.org/API-Security/)
