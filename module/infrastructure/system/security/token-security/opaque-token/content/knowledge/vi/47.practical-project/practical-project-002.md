# Phát hành opaque token: xây dựng Authorization Server và luồng bảo vệ API hoàn chỉnh

## 1. Bài toán thực hành

Hãy xây dựng một hệ thống OAuth 2.0 nhỏ có thể **phát hành opaque access token**, lưu trạng thái token ở Authorization Server (AS), cho Resource Server (RS) xác minh bằng introspection và chỉ cho phép truy cập đúng resource/scope được cấp.

Một opaque token là bearer credential có giá trị bảo mật cao dù chuỗi của nó không chứa claims có thể đọc trực tiếp. RS không giải mã token để lấy `sub`, `scope` hay `exp`; RS gửi token tới introspection endpoint của AS, nhận kết quả `active` cùng metadata được phép sử dụng, sau đó kiểm tra audience, scope và policy của API.

Bài này thuộc chương **Dự án thực hành**, đề bài **Phát hành opaque token**, mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mô-đun tập trung vào cơ chế opaque access token trong OAuth 2.0, phân biệt với JWT, introspection, scope, audience, thời hạn, thu hồi, caching và resilience. Dự án kết hợp các phần đó trong một vertical slice có thể kiểm thử từ token request đến protected API.

### 1.1. Kết quả cần xây dựng

Một Client được đăng ký hợp lệ gọi token endpoint qua TLS và nhận opaque access token. Client dùng token trong `Authorization: Bearer` để gọi Orders API. RS gọi AS introspection bằng credential riêng của RS, kiểm tra token active, đúng audience và có scope cần thiết rồi mới xử lý request.

**Project target**

- Token endpoint phát hành reference/opaque access token.
- AS lưu authorization/token state và cung cấp introspection.
- RS xác thực token qua introspection.
- API phân biệt `401 invalid_token` với `403 insufficient_scope`.
- Token hết hạn hoặc bị revoke không còn được chấp nhận.
- Token response và logs không làm lộ credential.
- Retry, timeout, cache và AS outage có behavior bounded, fail-closed.

### 1.2. Phạm vi baseline và phần mở rộng

Để hoàn thành một vertical slice rõ ràng, baseline dùng **Client Credentials Grant** cho một confidential machine client. Grant này phù hợp để chứng minh issuance, client authentication, scope, audience, expiry và introspection mà không cần dựng giao diện đăng nhập người dùng.

Phần mở rộng có thể bổ sung Authorization Code Grant + PKCE cho user-facing client, refresh-token rotation, revocation UI và multi-tenant policy. Không dùng Resource Owner Password Credentials Grant; không tự xây cơ chế đăng nhập thay thế OAuth authorization flow.

Client Credentials không đại diện cho user. Token nên gắn với `client_id`/client principal và chỉ cấp scopes/resources mà client được phép sử dụng. Theo OAuth 2.0, refresh token thường không được phát hành cho Client Credentials Grant; không thêm refresh token vào baseline chỉ để tiện demo.

### 1.3. Giả định kỹ thuật

Ví dụ hướng tới Java 17+, Spring Boot 3.x, Spring Security 6.x và Spring Authorization Server tương thích với Spring Boot đang dùng. Cần chốt version cụ thể trong dự án thật; API builder, exception và cấu hình có thể thay đổi giữa các release.

Các giá trị `orders-api`, `orders.read`, `orders.write`, `orders-service`, URLs và token trong bài đều là ví dụ giả lập. Chúng không phải thông tin môi trường production.

## 2. Yêu cầu chức năng và phi chức năng

### 2.1. Yêu cầu chức năng

| ID | Yêu cầu | Điều kiện nghiệm thu |
|---|---|---|
| FR-01 | Đăng ký confidential client | AS nhận diện đúng client và auth method. |
| FR-02 | Xác thực client | Client credentials hợp lệ mới được gọi token endpoint. |
| FR-03 | Phát hành opaque AT | Token là high-entropy reference, không chứa readable claims. |
| FR-04 | Giới hạn grant | Chỉ grant type được đăng ký mới được phép. |
| FR-05 | Cấp scope | Scope cấp ra là subset của scope được phép. |
| FR-06 | Ràng buộc resource/audience | Token chỉ dành cho API/resource mà AS cho phép. |
| FR-07 | Thời hạn | Access token có TTL hữu hạn; AS và RS enforce expiry. |
| FR-08 | Persist authorization | AS lưu trạng thái đủ để introspection/revoke. |
| FR-09 | Introspection | RS caller đã xác thực mới được hỏi token state. |
| FR-10 | Resource validation | RS kiểm active, audience, scope và policy. |
| FR-11 | Revocation | Token/grant bị revoke sẽ trở inactive theo consistency policy. |
| FR-12 | Error semantics | Invalid token, insufficient scope và dependency failure được phân biệt. |
| FR-13 | Secret hygiene | Không log raw AT/RT, client secret hoặc Authorization header. |
| FR-14 | Resilience | Timeout, retry, breaker, bulkhead và cache đều bounded. |

### 2.2. Yêu cầu phi chức năng

- **Confidentiality:** bearer token và client secret chỉ đi qua TLS, không xuất hiện trong URL/log.
- **Integrity:** client registration, grant, scope, audience và token state không bị sửa trái phép.
- **Availability:** AS/token store có capacity, timeout và recovery plan.
- **Freshness:** expiry/revocation và positive cache TTL tuân theo security freshness budget.
- **Isolation:** client/resource/tenant không thể đọc hoặc dùng quyền của nhau.
- **Observability:** đo issuance, introspection, revoke, latency và failure mà không gắn token vào labels.
- **Auditability:** phát hành, revoke, client change và key rotation có audit event an toàn.

## 3. Kiến trúc tổng thể

```mermaid
flowchart LR
    C[Confidential OAuth Client] -->|1. Token request over TLS| AS[Authorization Server]
    AS -->|2. Opaque access token| C
    C -->|3. Bearer token| RS[Orders Resource Server]
    RS -->|4. Authenticated introspection| AS
    AS --> TS[(Authorization / Token Store)]
    AS --> POL[Client, scope and resource policy]
    RS --> AUTHZ[Audience + scope + API policy]
    AUTHZ --> API[Orders API]
    AS --> AUDIT[(Security audit / outbox)]
    RS --> OBS[Metrics / logs / traces]
```

### 3.1. Thành phần và trách nhiệm

| Thành phần | Trách nhiệm | Nguồn quyết định |
|---|---|---|
| OAuth Client | Xin token và gọi API | Client registration + grant được cấp |
| Token endpoint | Xác thực client/grant, issue token | AS policy |
| Authorization service/store | Persist token/grant state | AS authoritative state |
| Introspection endpoint | Trả trạng thái token cho RS được phép | AS token store/policy |
| RS authentication layer | Xác minh token và tạo principal | Trusted introspection result |
| RS authorization layer | Kiểm audience, scope, tenant/object policy | RS policy + principal |
| Secret manager/KMS | Bảo vệ client credentials và keys | Key access policy |
| Audit/outbox | Ghi event phát hành/revoke/rotation | Durable event contract |

### 3.2. Trust boundaries

- Client → AS: client authentication, TLS, grant validation và scope/resource policy.
- Client → RS: bearer credential qua TLS; token có thể bị replay nếu bị đánh cắp.
- RS → AS: RS phải authenticate bằng credential riêng; không gửi token introspection bằng public client identity.
- AS → database: least-privilege DB identity và transaction integrity.
- AS/RS → telemetry: redact credential và metadata nhạy cảm.

### 3.3. Ai được quyền quyết định?

AS là authority về token lifecycle: issued, active, expired, revoked, grant/client state. RS vẫn là authority về policy của API: route, method, resource ownership, object-level access và tenant isolation. `active=true` không tự động có nghĩa user/client được phép làm mọi hành động.

## 4. Chọn grant type cho project

### 4.1. Client Credentials Grant cho baseline

Token request ví dụ:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64(client_id:client_secret)>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read
```

AS cần xác minh:

1. Client tồn tại và đang enabled.
2. Client authentication method đúng với registration.
3. Client được phép dùng `client_credentials`.
4. Client có quyền xin scope `orders.read`.
5. Resource/audience đích thuộc allowlist/policy của client.
6. Grant không bị disable và policy version hiện hành được áp dụng.
7. TTL không vượt policy cho client/resource/risk tier.

### 4.2. Vì sao không tin scope do Client tự gửi?

Request `scope=orders.admin` chỉ là yêu cầu. AS phải giao với client allowlist, admin-granted permissions, resource policy và grant context. Client không thể tự nâng quyền bằng cách thêm tên scope.

Nếu scope bị bỏ qua, AS áp default scopes theo registration/policy đã duyệt. Không mặc định “không gửi scope” có nghĩa “cấp tất cả”.

### 4.3. Audience/resource restriction

Resource indicator có thể được gửi qua tham số `resource` theo RFC 8707, nhưng AS vẫn phải xác minh client được dùng resource đó. Không phản chiếu một URL tùy ý từ request thành audience claim.

Trong ví dụ, resource identifier được chuẩn hóa là `https://api.example.test/orders`. RS Orders chỉ chấp nhận token có audience tương ứng. Token dành cho Billing không được Orders API chấp nhận dù AS báo `active=true`.

### 4.4. Phần mở rộng Authorization Code + PKCE

Với user-facing client:

- Dùng Authorization Code Grant + PKCE.
- Xác minh redirect URI chính xác theo client registration.
- Kiểm `state` và OIDC `nonce` nếu có OpenID Connect.
- Gắn token với subject/user, client, consent và grant.
- Không đưa access token vào browser URL.
- Giới hạn scope/resource theo consent và policy.
- Bảo vệ code khỏi replay và yêu cầu PKCE verifier đúng.

Không dùng Client Credentials để giả lập user identity. Hai grant có actor và authorization semantics khác nhau.

## 5. Thiết kế opaque token handle

### 5.1. Token không mang claims đọc được

Một opaque token có thể là một chuỗi ngẫu nhiên như:

```text
ot1_q3j5Qx9hK6Yx4cT9u0vF3h8rV2mP7aL1dN5sB0wZkE
```

Ví dụ trên chỉ minh họa format. Prefix `ot1_` có thể biểu thị token/key format version; phần còn lại là random bytes được encode. Prefix không chứa subject, scope, audience hoặc expiry.

Token handle không phải JWT. Không parse nó thành ba segment, không base64-decode để tìm claims và không tin bất kỳ metadata nào do client tự diễn giải.

### 5.2. Entropy và random generator

Khuyến nghị tạo tối thiểu 256 bit entropy bằng cryptographically secure random generator. Với 32 random bytes, Base64URL không padding tạo khoảng 43 ký tự.

```java
private static final SecureRandom SECURE_RANDOM = new SecureRandom();

static String newOpaqueToken() {
    byte[] random = new byte[32]; // 256 bits
    SECURE_RANDOM.nextBytes(random);

    String handle = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(random);

    return "ot1_" + handle;
}
```

Không dùng `java.util.Random`, UUID làm bearer secret, timestamp, sequential ID, user ID, email hoặc giá trị dễ đoán. Không tái sử dụng token handle.

### 5.3. Prefix version và tính opaque

Prefix version không làm token thành JWT; token vẫn không tự mang authorization claims. Tuy nhiên format phải được xem là internal handle contract. Không đưa thông tin nhạy cảm hoặc quyền vào prefix.

Nếu muốn token không có prefix, AS có thể thử HMAC digest với các key versions còn được hỗ trợ; cách này làm lookup tốn thêm phép tính và cần key retirement policy. Dù chọn cách nào, key version và token format cần được quản lý rõ.

### 5.4. Không để token lộ trong URL

Chỉ gửi bearer token qua `Authorization` header hoặc body theo giao thức được định nghĩa. Không dùng query parameter, path segment, referrer, analytics event hay browser history. TLS là bắt buộc cho token endpoint, introspection và protected API.

## 6. Lưu token state an toàn

Có hai hướng triển khai hợp lệ; chọn một authority rõ ràng.

### 6.1. Hướng A — Dùng Spring Authorization Server reference token

Với Spring Authorization Server, cấu hình access token format là `REFERENCE` để phát hành reference/opaque token. Dùng `OAuth2AuthorizationService` phù hợp (ví dụ JDBC implementation) làm persistence authority và dùng introspection support tương ứng của framework.

Lợi ích:

- Framework quản lý nhiều OAuth protocol details.
- Token format và authorization persistence tích hợp.
- Giảm tự viết grant processing, token endpoint và introspection.
- Có thể tập trung project vào client registration, policy, RS và tests.

Cần xác minh API/config đúng version Spring Authorization Server đang dùng. Không tự thêm bảng raw token riêng song song với framework authorization store nếu không có lý do và consistency contract.

### 6.2. Hướng B — Custom token store cho mục tiêu học tập

Nếu tự triển khai token issuance để học sâu, chỉ lưu HMAC digest/reference và metadata cần thiết; không lưu raw bearer token lâu dài.

Ví dụ schema PostgreSQL minh họa:

```sql
CREATE TABLE opaque_access_token (
    id UUID PRIMARY KEY,
    token_digest BYTEA NOT NULL,
    digest_key_version VARCHAR(32) NOT NULL,
    client_id VARCHAR(200) NOT NULL,
    subject_id VARCHAR(200),
    grant_id VARCHAR(200) NOT NULL,
    issuer VARCHAR(500) NOT NULL,
    audience JSONB NOT NULL,
    scope TEXT[] NOT NULL,
    issued_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    token_status VARCHAR(24) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT opaque_token_expiry CHECK (expires_at > issued_at),
    CONSTRAINT opaque_token_status CHECK (
        token_status IN ('ACTIVE', 'REVOKED', 'EXPIRED')
    )
);

CREATE UNIQUE INDEX uq_opaque_token_digest
    ON opaque_access_token(digest_key_version, token_digest);

CREATE INDEX ix_opaque_token_client
    ON opaque_access_token(client_id);

CREATE INDEX ix_opaque_token_expiry
    ON opaque_access_token(expires_at);
```

Đây là schema học tập, không phải schema mặc định của Spring Authorization Server. Điều chỉnh column types, indexing, partitioning, retention và foreign keys theo DB thật.

### 6.3. HMAC digest thay raw token

Có thể tính:

\[
digest = HMAC\text{-}SHA256(K_{version}, rawToken)
\]

AS nhận raw token từ introspection request, xác định key version theo handle prefix, tính digest rồi tra record. Database dump chỉ có digest; attacker không thể dùng digest như bearer token.

Ví dụ Java:

```java
static byte[] tokenDigest(SecretKey hmacKey, String rawToken)
        throws GeneralSecurityException {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(hmacKey);
    return mac.doFinal(rawToken.getBytes(StandardCharsets.US_ASCII));
}
```

- HMAC key nằm trong KMS/HSM/secret manager, không lưu cùng DB dump.
- Ghi key version trong record/handle để rotation có thể kiểm soát.
- Giữ old key chỉ trong thời gian cần lookup tokens còn hạn.
- Khi key compromise, revoke/rotate theo incident policy.
- Không log digest như public token identifier; nó vẫn là stable correlator.

### 6.4. Lưu gì và không lưu gì?

| Dữ liệu | Lưu? | Lý do |
|---|---|---|
| Raw access token | Không lưu lâu dài trong custom store | Bearer credential có thể bị replay. |
| HMAC digest | Có | Lookup record mà không giữ raw handle. |
| Key version | Có | Hỗ trợ rotation/lookup. |
| Client/grant/subject reference | Có, theo privacy policy | Xác định authority và lifecycle. |
| Scope/audience | Có | Introspection và authorization context. |
| Issued/expiry/revoked timestamps | Có | Enforce lifecycle. |
| Token status/version | Có | State transition và audit. |
| Client secret/private key | Không trong token row | Secret manager/KMS quản lý riêng. |
| Full Authorization header | Không | Tránh credential leak. |

### 6.5. Token record không phải grant record

Một grant có thể cấp nhiều access tokens qua thời gian. Token record cần tham chiếu grant; revoking grant/client có thể làm nhiều tokens inactive. Không gộp grant state vào một cột `active` đơn giản nếu cần revoke theo user consent, client, family hoặc resource.
## 7. Đăng ký Client và policy trước khi phát hành

Không phát hành token chỉ vì client gửi được `client_id` và `scope`. AS cần một registration được quản trị.

### 7.1. Client registration mẫu

| Field | Giá trị minh họa | Mục đích |
|---|---|---|
| client_id | `orders-service` | Định danh client. |
| authentication method | `client_secret_basic` | Xác thực confidential client. |
| grant type | `client_credentials` | Giới hạn flow được phép. |
| allowed scopes | `orders.read`, `orders.write` | Quyền client có thể yêu cầu. |
| allowed resources | `https://api.example.test/orders` | Resource/audience được phép. |
| access token TTL | 5 phút | Giảm thời gian replay nếu token lộ. |
| status | enabled | Client có thể xin token. |
| owner | Orders platform team | Accountability và rotation contact. |

Production có thể dùng `private_key_jwt` hoặc mTLS thay shared client secret tùy threat model. Nếu dùng client secret, lưu secret hash/secret manager theo framework contract; không commit plaintext vào source/config repository.

### 7.2. Spring Authorization Server: reference token format

Ví dụ cấu hình registration (API cần đối chiếu version):

```java
RegisteredClient ordersClient = RegisteredClient
    .withId(UUID.randomUUID().toString())
    .clientId("orders-service")
    .clientSecret(passwordEncoder.encode(secretFromSecretManager))
    .clientAuthenticationMethod(
        ClientAuthenticationMethod.CLIENT_SECRET_BASIC
    )
    .authorizationGrantType(AuthorizationGrantType.CLIENT_CREDENTIALS)
    .scope("orders.read")
    .scope("orders.write")
    .tokenSettings(TokenSettings.builder()
        .accessTokenFormat(OAuth2TokenFormat.REFERENCE)
        .accessTokenTimeToLive(Duration.ofMinutes(5))
        .build())
    .build();
```

Đăng ký client bằng provisioning/admin path được bảo vệ; không expose endpoint public cho phép bất kỳ ai tự tạo confidential client hoặc tự gán scope.

### 7.3. Authorization Server settings

Issuer phải ổn định, chính xác và dùng HTTPS trong môi trường triển khai:

```java
@Bean
AuthorizationServerSettings authorizationServerSettings() {
    return AuthorizationServerSettings.builder()
        .issuer("https://auth.example.test")
        .build();
}
```

Không lấy issuer từ `Host` header không tin cậy. Issuer/resource metadata phải đến từ cấu hình server-side được duyệt.

### 7.4. Persistence service

Spring Authorization Server dùng `OAuth2AuthorizationService` để lưu authorization/token state. JDBC implementation có thể phù hợp cho project chạy database. Chọn schema/migration đúng với version framework và test restart/reload.

Nếu dùng framework-managed reference token, đừng đồng thời triển khai custom HMAC token table như một authority thứ hai. Nếu cần custom digest lookup, thay persistence/introspection integration theo thiết kế rõ ràng và test transaction/rotation end-to-end.

### 7.5. Client secret rotation

- Dùng secret manager và versioned secret.
- Có overlap window nếu provider/framework hỗ trợ nhiều credential versions.
- Rollout client và AS theo trình tự đã kiểm chứng.
- Revoke credential cũ sau khi clients đã chuyển.
- Theo dõi AS 401/403 từ introspection caller riêng với invalid user token.
- Không log secret hoặc Basic Authorization header khi debug.

## 8. Luồng phát hành token từng bước

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Authorization Store

    C->>AS: POST /oauth2/token + client authentication
    AS->>AS: Authenticate client
    AS->>AS: Validate grant, scope and resource
    AS->>DB: Persist authorization and reference token
    DB-->>AS: Commit
    AS-->>C: access_token, token_type, expires_in, scope
    C->>C: Store token in protected memory/secret store
```

### 8.1. Nhận request đúng protocol

- Chỉ chấp nhận HTTPS.
- Token endpoint dùng HTTP POST.
- Form encoding theo OAuth token endpoint contract.
- Xác thực client theo authentication method đã đăng ký.
- Kiểm tra content type, request size và parameter duplication.
- Không nhận access token từ query string.
- Rate-limit theo client/IP/trust context phù hợp.

### 8.2. Authenticate Client trước khi cấp quyền

Với `client_secret_basic`, AS xác thực client qua HTTP Basic theo OAuth client authentication rules. Không chấp nhận client ID trong body rồi coi đó là authentication. Public clients không được bảo vệ bằng một shared secret nhúng trong app; dùng đúng public-client flow như Authorization Code + PKCE.

### 8.3. Validate grant

- Client tồn tại và đang enabled.
- Grant type được đăng ký.
- Client auth method khớp registration.
- Với authorization code: code tồn tại, chưa dùng, chưa hết hạn, redirect URI/PKCE hợp lệ.
- Với refresh token: token thuộc client/grant, chưa revoked/expired/used và đáp ứng rotation policy.
- Với client credentials: client có quyền xin token cho chính workload identity của nó.

### 8.4. Tính scope được cấp

Gọi `requestedScopes` là tập scope client yêu cầu; `allowedScopes` là tập AS policy cho client/resource. Nếu request bỏ trống scope, đặt `effectiveRequestedScopes` bằng default scopes đã được duyệt; nếu request có scope, đặt nó bằng tập scope được yêu cầu. Scope cấp ra phải là tập con được cho phép:

\[
grantedScopes \subseteq effectiveRequestedScopes \cap allowedScopes
\]

Nếu request có scope không hợp lệ, trả `invalid_scope` theo contract; không âm thầm cấp scope rộng hơn. Default scope cũng phải nằm trong allowlist cho client/resource.

### 8.5. Chọn audience/resource

AS xác định resource từ registration/grant/request đã validate. Một client có thể được phép gọi Orders nhưng không được gọi Admin. Resource indicator không phải quyền tự cấp; AS cần mapping allowlist và RS cần enforce audience.

### 8.6. Tính TTL

TTL có thể phụ thuộc client, grant, risk tier và resource. Ví dụ baseline 5 phút:

\[
expiresAt = issuedAt + accessTokenTTL
\]

Không để client tự gửi `expires_in` để quyết định lifetime. `issuedAt` và `expiresAt` được AS tạo bằng server clock đáng tin cậy.

### 8.7. Tạo token và persist

1. Generate token handle bằng CSPRNG.
2. Tạo token record/authorization object gắn client, grant, scope, audience, issuer và expiry.
3. Persist token state trong transaction.
4. Commit thành công rồi mới gửi token response.
5. Chỉ trả raw token đúng một lần trong response.
6. Không log raw token hoặc lưu vào audit event.

Nếu transaction thất bại, không trả một token mà AS không thể introspect. Nếu commit thành công nhưng response bị mất, Client có thể không nhận được token; đừng giả rằng retry token endpoint luôn idempotent. Hãy áp dụng semantics của grant/provider và lifetime ngắn.

### 8.8. Transaction và outbox

Nếu cần phát audit/revocation events, dùng transactional outbox hoặc một cơ chế đảm bảo event bền vững. Không commit token rồi publish event theo kiểu best-effort mà không có recovery. Event publish có thể retry idempotently; token issuance/refresh không được gộp vào retry policy chung.

## 9. Token endpoint response và cache headers

Một response thành công có dạng minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ot1_<random-opaque-value>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
```

Theo RFC 6749, `access_token` và `token_type` là thành phần response cốt lõi; `expires_in` được khuyến nghị, `scope` được trả khi scope cấp khác scope yêu cầu theo semantics của spec. Ví dụ vẫn trả scope để Client biết quyền thực tế.

### 9.1. `Cache-Control: no-store` và `Pragma: no-cache`

Token response chứa bearer credential. Gửi các cache headers theo RFC 6749 để ngăn intermediary/browser cache response. Reverse proxy, APM và HTTP client logging cũng cần cấu hình redact.

### 9.2. Token type

Với bearer access token, `token_type` là `Bearer`. Token là opaque/reference nhưng vẫn có bearer semantics; người nắm giữ token có thể dùng nó nếu không có sender constraint.

### 9.3. Không trả metadata thừa

Chỉ trả fields cần thiết theo protocol/client contract. Không trả raw token digest, DB ID, HMAC key version nếu không cần, internal policy debug, user PII hoặc full authorization record.

### 9.4. Không đưa token vào logs hoặc exception

Không log request body token response, `Authorization` request header, introspection form body hoặc HTTP client wire dump ở production. Log outcome, client alias, correlation ID và bounded error category.

## 10. Error semantics của token endpoint

| Lỗi | Ví dụ | Xử lý |
|---|---|---|
| `invalid_request` | Thiếu grant_type, duplicate parameter | Reject request. |
| `invalid_client` | Client auth sai | Không issue token; trả status/challenge theo OAuth contract. |
| `unauthorized_client` | Client không được phép dùng grant | Reject. |
| `unsupported_grant_type` | Grant type không hỗ trợ | Reject. |
| `invalid_scope` | Scope ngoài allowlist | Reject theo policy. |
| `invalid_grant` | Code/refresh token không hợp lệ | Reject; không retry mù. |

### 10.1. Không tiết lộ client existence

Response không nên tiết lộ nhiều hơn mức protocol cần thiết về client registry. Rate limit và audit các lần authentication failure; không ghi secret hoặc token.

### 10.2. Retry không sửa invalid_client

Nếu client secret sai, retry cùng request chỉ tạo thêm failures. Sửa secret rotation/configuration; không đưa `invalid_client` vào transient retry classifier.

### 10.3. Error response cũng cần cache policy

Không cache token endpoint error response có chứa thông tin auth context. Áp dụng no-store/no-cache theo OAuth token response handling.

## 11. Ví dụ gọi token endpoint bằng curl

Chỉ dùng credential giả trong môi trường local/test:

```bash
curl --fail-with-body \
  --request POST \
  --user 'orders-service:LOCAL_TEST_SECRET' \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'grant_type=client_credentials' \
  --data-urlencode 'scope=orders.read' \
  https://auth.example.test/oauth2/token
```

Không bật verbose wire logging trong production. Không đặt secret trong shell history/shared CI logs; dùng secret manager hoặc test-only environment variables.

### 11.1. Kiểm tra response

- HTTP 200.
- `token_type` là Bearer.
- `access_token` là chuỗi opaque, không phải JWT.
- `expires_in` phù hợp TTL policy.
- Scope không vượt request + allowlist.
- `Cache-Control: no-store` và `Pragma: no-cache`.
- Token chỉ được gửi qua TLS.

### 11.2. Không kiểm token bằng cách paste lên jwt.io

Opaque token không phải JWT. Không gửi bearer token thật vào public decoder, online tool, ticket, chat hoặc screenshot. Để kiểm, gọi introspection bằng test client đã được AS authorize.

## 12. Bảo vệ token phía Client

- Giữ access token trong memory/secure credential store phù hợp với loại client.
- Không đưa token vào localStorage nếu threat model browser XSS khiến token dễ bị đánh cắp; cân nhắc BFF/HttpOnly secure cookie architecture nếu phù hợp.
- Không commit token vào `.env`, source, mobile bundle hoặc test fixtures.
- Không share token giữa môi trường dev/staging/prod.
- Không gửi token đến resource host khác audience.
- Khi token gần expiry, client lấy token mới theo grant policy; Client Credentials có thể request access token mới bằng client auth.
- Đồng bộ token acquisition bằng single-flight để tránh burst.
- Không retry refresh token cũ nếu refresh rotation response bị mất, trừ khi AS contract có recovery semantics.
## 13. Introspection endpoint: xác minh opaque token

RS không đọc claims từ token handle. RS gửi token tới endpoint introspection bằng HTTP POST; AS xác thực RS caller trước khi tra token state.

### 13.1. Request mẫu

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64(orders-resource-server:RS_SECRET)>
Content-Type: application/x-www-form-urlencoded

token=ot1_<random-opaque-value>
```

Token trong ví dụ là placeholder. Không dùng token production trong tài liệu, screenshot hoặc test fixture.

### 13.2. Xác thực introspection caller

- RS là confidential resource server/client đã đăng ký.
- AS chỉ cho phép client có quyền introspect gọi endpoint.
- Credential của RS tách biệt hoàn toàn với user/client access token.
- Có thể dùng `client_secret_basic`, `private_key_jwt` hoặc mTLS theo threat model.
- Áp rate limit, network policy và audit cho introspection endpoint.
- Không trả token metadata cho caller không được authorize.

### 13.3. Response active

Response minh họa:

```json
{
  "active": true,
  "client_id": "orders-service",
  "scope": "orders.read",
  "aud": ["https://api.example.test/orders"],
  "iss": "https://auth.example.test",
  "iat": 1796472000,
  "exp": 1796472300,
  "token_type": "Bearer"
}
```

`active` là Boolean. Các thuộc tính khác chỉ trả khi có và khi AS policy cho phép chia sẻ với RS caller. Với Client Credentials, subject/user attribute có thể không tồn tại; không tự bịa `sub` là user ID.

### 13.4. Response inactive

```json
{
  "active": false
}
```

Unknown, expired, revoked hoặc token không được AS chấp nhận thường có thể trả `active=false` theo contract. Không tiết lộ chi tiết để caller phân biệt token nào từng tồn tại nếu không có lý do được duyệt.

### 13.5. Active không đồng nghĩa được phép gọi mọi API

AS xác nhận token state. RS phải tiếp tục kiểm tra audience/resource, scope, tenant, object ownership, method và business policy. Một token active dành cho Billing không được Orders API nhận.

### 13.6. Introspection response và privacy

Không trả email, full profile, PII hoặc grant metadata dư thừa nếu RS không cần. Introspection endpoint là một disclosure boundary; `active=true/false` tự nó cũng có thể tiết lộ token existence.

## 14. Resource Server: cấu hình opaque-token authentication

### 14.1. Cấu hình Spring Boot

Ví dụ application configuration (secret được inject từ secret manager):

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: RS_INTROSPECTION_SECRET_FROM_SECRET_MANAGER
```

Tên property và auto-configuration cần đối chiếu Spring Boot version đang dùng. Không commit secret thật vào YAML hoặc `.env` trong repository.

### 14.2. SecurityFilterChain

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(resourceServer ->
            resourceServer.opaqueToken(Customizer.withDefaults())
        );

    return http.build();
}
```

Đây là cấu hình minh họa. Bổ sung CORS/CSRF/session policy theo kiểu API và application architecture; không disable controls chỉ để làm test pass. API stateless có thể dùng `SessionCreationPolicy.STATELESS` nếu đúng design.

### 14.3. Authentication và authorization là hai bước

Opaque-token introspection tạo authenticated principal/authorities. Request matcher/method security mới quyết định principal có scope cần thiết không. Đừng gộp mọi lỗi thành “token invalid”.

### 14.4. Scope mapping

Spring Security thường biểu diễn scope thành authority có prefix `SCOPE_`, nhưng phải kiểm tra mapping thực tế trong version/adapter của project. Một scope `orders.read` được dùng như `SCOPE_orders.read`.

Không lấy scope từ request header hoặc query param. Scope authority phải xuất phát từ trusted AS response đã được validate.

### 14.5. Method-level authorization

```java
@PreAuthorize("hasAuthority('SCOPE_orders.read')")
public Order getOrder(String orderId) {
    return orderService.get(orderId);
}

@PreAuthorize("hasAuthority('SCOPE_orders.write')")
public Order createOrder(CreateOrder command) {
    return orderService.create(command);
}
```

Method security không thay object-level check. Ví dụ `orders.read` vẫn không cho phép client đọc mọi order của tenant khác nếu business policy yêu cầu ownership/tenant isolation.

## 15. Audience validation tại RS

### 15.1. Vì sao phải kiểm audience?

Scope trả lời “được làm loại hành động nào”; audience/resource trả lời “token dành cho API nào”. Nếu bỏ audience check, token phát hành cho service A có thể bị replay tại service B khi cả hai hiểu cùng scope string.

### 15.2. Quy tắc kiểm tra

RS Orders chỉ accept nếu `aud` chứa đúng resource identifier đã cấu hình:

`https://api.example.test/orders`

`aud` có thể được biểu diễn thành string hoặc collection tùy AS contract. Normalize type có kiểm soát; nếu thiếu hoặc sai type thì reject. Không dùng substring match hoặc hostname suffix match lỏng lẻo.

### 15.3. Custom introspector validation

Một wrapper có thể validate trusted metadata sau khi delegate introspection thành công. Pseudocode:

```java
OAuth2AuthenticatedPrincipal principal =
    delegate.introspect(rawToken);

Object aud = principal.getAttribute("aud");
if (!audienceMatches(aud, configuredOrdersAudience)) {
    throw new BadOpaqueTokenException("Audience mismatch");
}

Object issuer = principal.getAttribute("iss");
if (!configuredIssuer.equals(issuer)) {
    throw new BadOpaqueTokenException("Issuer mismatch");
}

return principal;
```

Đây là pseudocode; constructor, principal wrapper và exception type cần đối chiếu Spring Security version. `audienceMatches` phải so sánh exact canonical identifiers, hỗ trợ đúng string/array contract và reject malformed values.

### 15.4. Audience và resource registration

- AS chỉ cấp resource client được authorize.
- Mỗi RS có expected audience cố định trong server-side config.
- Không để Client tự chỉ định arbitrary audience.
- Không share token giữa resource domains nếu không có explicit policy.
- Test cross-audience denial.

## 16. Expiration và thời gian

### 16.1. TTL ngắn và có giới hạn

Ví dụ access token TTL 5 phút cho workload service. TTL thực tế phụ thuộc risk, call frequency, AS capacity, revocation SLA và client behavior. Không có một TTL duy nhất phù hợp mọi use case.

### 16.2. AS là authority về expiry

AS lưu `issued_at` và `expires_at`; introspection phải trả inactive khi token hết hạn theo server time. Không dùng client clock làm nguồn quyết định.

### 16.3. RS kiểm tra metadata theo contract

Nếu response có `exp`, RS có thể kiểm thêm để bảo vệ trước contract/config mismatch; dùng clock skew nhỏ và rõ ràng. Không kéo dài token lifetime vì RS clock lệch. AS vẫn phải là authority cho active state.

### 16.4. Cache TTL bị kẹp bởi exp

Nếu cache positive introspection snapshot:

\[
cacheNotAfter = \min(now + configuredCacheTTL,\ tokenExpiresAt)
\]

Còn phải áp revocation freshness budget. Không cache lâu hơn expiry hoặc policy freshness.

### 16.5. Clock synchronization

AS/RS/database nodes cần time synchronization. Monitor clock drift; timestamp validation và audit sẽ không đáng tin nếu clock lệch lớn. Dùng UTC cho persisted timestamps, monotonic clock cho duration/deadline.

## 17. Revocation và token lifecycle

### 17.1. Revoke một token

AS chuyển token state sang revoked (hoặc đánh dấu authorization token inactive) trong authoritative store. Introspection sau đó phải trả inactive. API revoke endpoint cần authenticate caller/grant và tuân theo RFC 7009 semantics.

### 17.2. Revoke grant/client

Disable client, revoke grant/consent hoặc revoke user session có thể ảnh hưởng nhiều tokens. Introspection cần kiểm cả token record lẫn parent grant/client status; chỉ nhìn token row `ACTIVE` là chưa đủ.

### 17.3. Consistency và propagation

Nếu AS dùng replicas/cache, define revoke-to-denial SLA. Revoke transaction nên commit trước khi báo thành công; invalidation/outbox event cần durable. RS positive cache TTL phải nằm trong revocation freshness budget.

### 17.4. Không dùng token endpoint để revoke

Issuance và revocation là operations khác nhau. Dùng revocation endpoint hoặc AS admin flow được bảo vệ. Không cho client tự sửa token state trong token request.

### 17.5. Token status là derived decision

Một token active chỉ khi tất cả điều kiện cần đều đúng:

- Record tồn tại và digest/handle lookup hợp lệ.
- Issuer/key version hợp lệ.
- Chưa hết hạn.
- Chưa revoked.
- Grant/session/client còn hợp lệ.
- Resource/scope policy chưa bị disable theo contract.
- Không bị security epoch/compromise fence loại bỏ.

## 18. Refresh token: phần mở rộng có rotation

Baseline Client Credentials không phát refresh token. Nếu thêm Authorization Code + PKCE cho user client, refresh token có thể được dùng để xin access token mới theo grant/policy.

### 18.1. Refresh token là credential riêng

Refresh token có lifetime, storage, audience/holder, rotation và revocation policy riêng. Không dùng access token làm refresh token và không dùng cùng DB field/TTL một cách mơ hồ.

### 18.2. Rotation

Mỗi refresh thành công consume token cũ và phát token mới. Lưu family/sequence/reuse marker; transaction phải atomic. Token cũ được dùng lại có thể là replay signal và làm revoke cả family theo policy.

### 18.3. Response bị mất sau commit

Client timeout không chứng minh AS chưa commit. Không blind retry refresh token cũ. Nếu provider có recovery/idempotency contract, dùng chính xác contract; nếu không, xử lý re-auth theo policy.

### 18.4. Client single-flight refresh

Nhiều API requests đồng thời phát hiện access token sắp hết hạn cần join cùng một refresh operation theo session/grant. Persist access/refresh pair atomically; không để một thread lưu R2 trong khi thread khác ghi đè lại R1.

### 18.5. Không cấp refresh token cho mọi grant

Chỉ cấp khi grant/AS policy cho phép. Với Client Credentials, thông thường client có thể xin access token mới bằng client authentication; không cần refresh token.

## 19. Cache introspection: tối ưu có giới hạn

### 19.1. Positive cache

Cache chỉ lưu verified active snapshot từ trusted AS. Key cần bind token fingerprint an toàn và trust context như issuer, audience/resource và RS identity nếu response phụ thuộc các yếu tố đó.

### 19.2. Negative cache

Chỉ cache negative khi AS xác nhận `active=false`; TTL ngắn, size bounded. Unknown token có thể bị negative-cache để giảm lookup abuse nhưng phải tránh phân biệt quá nhiều token existence.

### 19.3. Không cache dependency failure thành inactive

Timeout, HTTP 401 caller, 429, 5xx, TLS failure và malformed response không phải confirmed `active=false`. Không negative-cache các lỗi này.

### 19.4. Freshness

- Positive TTL không vượt token exp.
- Positive TTL không vượt revoke freshness budget.
- Revoke event có thể invalidate cache sớm.
- High-risk route có thể yêu cầu fresh introspection.
- Cache miss khi AS unavailable phải fail closed nếu không có eligible verified snapshot.

### 19.5. L1/L2 và single-flight

Local L1 cache nhanh nhưng phân tán giữa pods. L2 cache chia sẻ nhưng thêm consistency/dependency. Single-flight giảm duplicate same-token misses; vẫn cần bounded leaders, queue và retry budget cho unique tokens.

## 20. Resilience khi AS không sẵn sàng

### 20.1. Timeout

Đặt connect/response/overall deadline phù hợp API SLO. Không để introspection call block thread vô thời hạn.

### 20.2. Bounded retry

Chỉ retry transient network/AS status đã whitelist; có max attempts, exponential backoff, jitter, Retry-After và shared retry budget. Không retry `active=false`, invalid client, TLS trust failure hoặc malformed response.

### 20.3. Circuit breaker và bulkhead

- Breaker OPEN: fail fast, không gửi AS request.
- HALF_OPEN: chỉ vài probes có giới hạn.
- Bulkhead: cap concurrent introspection leaders/HTTP connections.
- Queue bounded; reject sớm khi hết capacity/deadline.
- Không giữ connection trong lúc backoff.

### 20.4. Fail closed

Nếu không có verified token result và không có cache snapshot còn eligible theo policy, không tạo principal và không cho request đi qua. Có thể trả 503 dependency unavailable theo API contract; không giả thành `active=false` hoặc `active=true`.

### 20.5. Không làm retry storm

Một logical operation có overall deadline; mỗi layer có retry owner rõ. Gateway, service mesh và RS client không được tự retry chồng nhau không kiểm soát. Đo HTTP attempts trên wire.
## 21. Phân chia package và trách nhiệm trong ứng dụng

Một layout minh họa:

```text
authorization-server/
  client/
    RegisteredClientProvisioningService
    ClientCredentialRotationService
  token/
    TokenEndpointPolicy
    AccessTokenIssuer
    TokenLifetimePolicy
    TokenHandleGenerator
    TokenDigestService
    TokenRevocationService
  introspection/
    IntrospectionController
    IntrospectionService
    IntrospectionResponseMapper
  persistence/
    AuthorizationRepository
    TokenRecordRepository
    OutboxRepository
  security/
    ClientAuthenticationConfig
    IntrospectionClientAuthorization
  audit/
    SecurityEventPublisher

resource-server/
  security/
    SecurityFilterChainConfig
    AudienceValidatingIntrospector
    ScopeAuthorityMapper
    AuthenticationFailureHandler
  orders/
    OrderController
    OrderService
    OrderAuthorizationPolicy
  observability/
    IntrospectionMetrics
```

Tên package là gợi ý, không phải bắt buộc. Tách protocol boundary khỏi domain policy để có thể test token issuance/introspection mà không khởi động toàn bộ business application.

### 21.1. AccessTokenIssuer

Chịu trách nhiệm orchestration:

1. Nhận authenticated client và validated grant context.
2. Tính granted scopes/resources.
3. Tính TTL theo policy.
4. Sinh opaque handle.
5. Persist authorization/token state.
6. Trả token response object sau commit.

Không tự đọc client ID từ body để tạo principal. Dùng client authentication result từ OAuth framework.

### 21.2. TokenLifetimePolicy

Tính TTL từ trusted policy. Ví dụ:

```java
Duration accessTokenTtl(
    RegisteredClient client,
    ResourcePolicy resource,
    GrantContext grant
) {
    Duration requested = resource.defaultAccessTokenTtl();
    Duration clientMaximum = clientPolicy.maximumTtl(client);
    Duration riskMaximum = riskPolicy.maximumTtl(grant);

    return min(requested, clientMaximum, riskMaximum);
}
```

Đây là pseudocode. Không cho Client yêu cầu TTL dài hơn policy. Với grant có session expiry, access token không được sống lâu hơn session/grant nếu policy yêu cầu.

### 21.3. ScopePolicy

- Chuẩn hóa scope theo cú pháp protocol.
- Reject scope ngoài client/resource allowlist.
- Áp default scope đã duyệt khi request bỏ trống.
- Không tự động thêm admin scope.
- Lưu granted scopes chính xác để introspection trả lại.
- Giữ policy version hoặc audit reference nếu cần giải thích quyết định.

### 21.4. ResourcePolicy

Resource identifier phải canonical, ổn định và được cấu hình server-side. So sánh exact identifier; không dùng substring URL, wildcard host hoặc redirect URI làm audience mặc định.

### 21.5. IntrospectionService

Chỉ trả active khi token, grant, client, issuer, expiry và security policy đều hợp lệ. Controller chỉ xử lý HTTP/authentication; domain service quyết định token state.

## 22. Custom issuance: transaction và digest lookup

Phần này dành cho hướng custom store ở mục 6.2. Nếu dùng Spring Authorization Server JDBC reference token, framework authorization service là authority; không copy đoạn SQL này vào song song mà chưa thiết kế migration/consistency.

### 22.1. Issue transaction

```text
BEGIN;

1. Lock/read validated client + grant policy.
2. Generate random opaque token handle.
3. Select active HMAC key version.
4. Compute HMAC-SHA-256 digest.
5. Insert token row with scope, audience, issuer, iat, exp.
6. Insert durable audit/outbox event (no raw token).
7. Commit.

Only after COMMIT:
8. Return raw handle in OAuth token response.
```

Nếu insert token thành công nhưng audit/outbox insert thất bại trong cùng transaction, rollback toàn bộ. Không trả token khi persistence chưa commit.

### 22.2. Unique constraint và collision

CSPRNG 256-bit collision là cực kỳ hiếm, nhưng unique constraint vẫn cần. Nếu digest unique conflict, generate handle mới trong transaction theo số lần giới hạn nhỏ; không loop vô hạn. Phân biệt collision với DB unavailable/constraint bug.

### 22.3. Digest key version

Token prefix có thể chứa format/key version selector như `ot1_`. Key version không phải secret. AS map prefix tới một active key; unknown/retired version trả inactive hoặc controlled error theo privacy contract. Không thử hàng trăm key versions vô hạn.

### 22.4. HMAC key rotation

1. Tạo key version mới trong KMS/HSM.
2. AS bắt đầu issue token mới bằng version mới.
3. Giữ old key chỉ để lookup tokens còn hạn và revoke state.
4. Chờ lifetime + operational grace window.
5. Xóa/retire old key sau khi không còn token record hợp lệ cần tra cứu.
6. Nếu key compromise, áp incident response và revoke tokens phụ thuộc key.

### 22.5. Cleanup expired records

Job cleanup có thể partition/batch-delete expired records sau retention window. Cleanup không được xóa audit evidence quá sớm hoặc làm mất parent grant/family state cần revoke. Cleanup job cần bounded batches, metrics và retry có giới hạn.

### 22.6. Không dùng cache làm source of truth

Custom token database giữ authoritative state. Redis/L1 cache chỉ là derived verification snapshot; flush/rebuild không được thay đổi token issuance/revocation truth.

## 23. Custom introspection algorithm

Pseudocode cho custom HMAC digest store:

```text
introspect(rawToken, authenticatedRsClient):
    authorizeRsClient(authenticatedRsClient, "token.introspect")

    if rawToken is missing or exceeds maximum length:
        return inactiveResponse()

    version = parseAllowedHandleVersion(rawToken)
    if version is unknown or retired:
        return inactiveResponse()

    key = keyProvider.getLookupKey(version)
    digest = HMAC_SHA256(key, rawToken)

    record = tokenRepository.findByDigest(version, digest)
    if record does not exist:
        return inactiveResponse()

    now = trustedClock.instant()

    if record.revokedAt != null:
        return inactiveResponse()
    if now >= record.expiresAt:
        return inactiveResponse()
    if record.issuer != configuredIssuer:
        return inactiveResponse()
    if record.grant is disabled or revoked:
        return inactiveResponse()
    if record.client is disabled:
        return inactiveResponse()
    if record.securityEpoch != currentSecurityEpoch:
        return inactiveResponse()

    return activeResponse(allowlistedMetadata(record))
```

Đây là algorithm mô hình hóa. Trong triển khai thật, cần xử lý DB/KMS outage như dependency failure, không giả token inactive nếu không thể truy cập authoritative state. Response `active=false` dành cho kết quả token-state negative; dependency unavailable cần error path riêng.

### 23.1. Caller authorization trước token lookup

Authenticate/authorize RS caller trước khi tra token. Nếu caller sai credentials, trả lỗi introspection endpoint theo OAuth contract; không trả `active=false` cho mọi token để che lỗi caller.

### 23.2. Response allowlist

Chỉ map các field đã duyệt như `active`, `scope`, `client_id`, `sub` (nếu có), `aud`, `iss`, `iat`, `exp`, `token_type` và extension cần thiết. Không serialize nguyên DB entity.

### 23.3. Unknown token và timing

Không tạo response khác biệt quá chi tiết cho unknown, expired và revoked token nếu không cần. Hạn chế enumeration qua caller authorization, rate limit, response minimization và consistent error behavior. Không tuyên bố constant-time toàn bộ DB lookup nếu chưa chứng minh.

### 23.4. KMS/database failure

Nếu HMAC key provider hoặc token database unavailable, AS không thể xác minh token. Trả server/dependency failure; RS fail closed. Không trả `active=false` rồi cache negative như một token đã được kiểm tra.

## 24. Spring Authorization Server và Resource Server integration

### 24.1. Ưu tiên framework cho OAuth protocol

Với project thực tế, dùng Spring Authorization Server để quản lý token endpoint, client authentication, grant processing, reference token format và authorization persistence. Tự viết policy extension tại các điểm phù hợp, không tự implement toàn bộ RFC nếu không cần.

### 24.2. Reference token format

Registration có thể đặt `OAuth2TokenFormat.REFERENCE`. Kiểm tra generated access token không phải JWT và framework authorization service có thể tra cứu token sau khi restart.

### 24.3. Introspection endpoint authorization

Chỉ registered resource server/client được gọi introspection. Có thể phân quyền theo client registration, authentication method, network boundary và resource access. Không mở endpoint cho public clients.

### 24.4. RS opaque introspector

RS cấu hình opaque token support để gọi introspection endpoint. Nếu cần custom audience/issuer validation, bọc `OpaqueTokenIntrospector` bằng adapter riêng. Giữ nguyên lỗi invalid-token và phân biệt dependency failure.

### 24.5. Kiểm scope mapping thực tế

Tạo integration test chứng minh `scope=orders.read` trong introspection response tạo authority tương ứng mà SecurityFilterChain yêu cầu. Đừng chỉ kiểm một unit test của mapper; test qua real filter chain.

### 24.6. Không nhầm Authorization Server với OpenID Provider

OAuth access token cấp quyền gọi resource server. Nếu cần user authentication/ID token, đó là OpenID Connect layer. Client Credentials không tạo user login và không có ID token chỉ vì đã nhận access token.

## 25. Revocation endpoint và admin controls

### 25.1. RFC 7009 revocation

Client gửi token cần revoke tới revocation endpoint bằng TLS và xác thực theo contract. AS trả response theo semantics RFC 7009; không để response tiết lộ quá nhiều về token existence.

### 25.2. Revoke token, grant hoặc client

Admin workflow có thể disable client, revoke grant, revoke refresh family hoặc revoke token cụ thể. Ghi actor, reason code, timestamp, correlation ID và scope tác động; không ghi raw token.

### 25.3. Durable event

Nếu RS cache cần invalidate, phát event bền vững qua outbox/CDC/bus. Consumer idempotent, sequence-aware và có replay/reconciliation. Không dựa vào best-effort message publish duy nhất.

### 25.4. Revocation race

Nếu API request introspection active ngay trước revoke commit, request đó có thể đang chạy. Định nghĩa revoke-to-denial SLA, maximum in-flight duration và transaction boundary. Với action cực nhạy cảm, có thể cần authorization freshness/online check gần side effect.

### 25.5. Emergency kill switch

Có thể disable client/resource hoặc bump security epoch khi credential compromise. Cần dual control, audit, monotonic generation và runbook. Không để epoch rollback cùng database snapshot.
## 26. Integration test: chứng minh issuance đến protected API

Một project chỉ được xem là end-to-end khi test đi qua token endpoint, authorization store, introspection endpoint và real RS security filter chain. Unit test riêng của token generator không chứng minh API đã dùng đúng AS hoặc đúng audience.

### 26.1. Test environment

Dựng test environment với:

- AS thật trong test application context hoặc container.
- Database ephemeral có migration giống môi trường dự kiến.
- Một registered confidential client.
- RS application với opaque-token introspection trỏ tới AS test.
- Secret giả được inject qua test configuration.
- Clock có thể điều khiển hoặc test TTL ngắn.
- Không dùng production credentials/data.

### 26.2. Test phát hành thành công

1. Gọi token endpoint với client authentication hợp lệ.
2. Gửi `grant_type=client_credentials`.
3. Yêu cầu `orders.read`.
4. Chọn resource Orders đã allowlist.
5. Assert HTTP 200 và `token_type=Bearer`.
6. Assert access token không phải JWT.
7. Assert `expires_in` nằm trong TTL policy.
8. Assert no-store/no-cache headers.
9. Gọi protected GET API với token vừa nhận.
10. Assert RS introspection thành công và API trả expected response.

### 26.3. Test invalid client

Gửi sai client secret hoặc sai authentication method. Assert token endpoint từ chối; không có token record mới; không ghi raw secret/token vào logs. Không retry request này như transient failure.

### 26.4. Test scope boundary

- Client được phép `orders.read`, xin `orders.read`: success.
- Client không được phép `orders.admin`, xin `orders.admin`: reject `invalid_scope`.
- Token chỉ có `orders.read`, gọi GET: allow.
- Token chỉ có `orders.read`, gọi POST yêu cầu `orders.write`: 403.
- Token không có scope: áp default policy hoặc reject theo configuration, không cấp all scopes.

### 26.5. Test audience boundary

Issue token dành cho Billing. Gửi token đến Orders RS. Dù introspection trả active, RS phải reject audience mismatch. Assert không có business handler invocation.

### 26.6. Test expiry

Dùng controllable clock hoặc token TTL rất ngắn trong test. Sau expiry, introspection trả inactive và RS không tạo authenticated principal. Không dùng sleep dài trong test nếu có thể advance clock.

### 26.7. Test revocation

Issue token T, assert protected API success, revoke T, sau đó introspect T và gọi lại API. Assert inactive/401 theo contract và cache invalidation/freshness nằm trong SLA. Test cả revoke parent grant/client nếu project hỗ trợ.

### 26.8. Test AS outage

Khi AS introspection timeout/503:

- RS không tạo principal từ request mới.
- API không trả 200 protected response.
- Dependency error mapping theo contract.
- Retry attempts không vượt cap/deadline.
- Circuit breaker/bulkhead hoạt động theo cấu hình.
- Không negative-cache token như AS đã xác nhận inactive.
- Không fail-open.

## 27. Test matrix cho token issuance và validation

| # | Scenario | Expected token endpoint | Expected introspection / RS |
|---|---|---|---|
| 1 | Client auth hợp lệ, scope allowlisted | 200, opaque token | Active; RS allow đúng route. |
| 2 | Client secret sai | invalid_client | Không có user-token verdict. |
| 3 | Client disabled | unauthorized_client/contract error | Token cũ inactive theo policy. |
| 4 | Grant type không hỗ trợ | unsupported_grant_type | Không issue token. |
| 5 | Scope ngoài allowlist | invalid_scope | Không issue scope rộng hơn. |
| 6 | Resource không được phép | invalid_target/policy error theo contract | Không accept tại RS khác. |
| 7 | Missing scope | Default/reject theo policy | Không cấp all scopes. |
| 8 | Token handle duplicate collision | Generate handle mới bounded | Không trả token trùng. |
| 9 | DB insert fail | Server error | Không trả token chưa persist. |
| 10 | Commit thành công, response mất | Ambiguous client outcome | Không giả token endpoint idempotent. |
| 11 | Token active | Không áp dụng | active=true, metadata allowlisted. |
| 12 | Token unknown | Không áp dụng | active=false theo contract. |
| 13 | Token expired | Không áp dụng | Inactive; RS reject. |
| 14 | Token revoked | Không áp dụng | Inactive sau consistency SLA. |
| 15 | Parent grant revoked | Không áp dụng | Token của grant inactive. |
| 16 | Client disabled sau issue | Không áp dụng | Token inactive theo policy. |
| 17 | Wrong issuer | Không áp dụng | RS reject. |
| 18 | Wrong audience | Không áp dụng | RS reject dù active. |
| 19 | Missing audience | Không áp dụng | RS reject nếu resource binding required. |
| 20 | Scope insufficient | Không áp dụng | 403, không retry introspection. |
| 21 | AS caller credential sai | Không áp dụng | Dependency/config failure, alert. |
| 22 | AS 429 | Không áp dụng | Bounded retry/Retry-After hoặc fail closed. |
| 23 | AS 503 | Không áp dụng | Bounded retry rồi fail closed. |
| 24 | TLS trust failure | Không áp dụng | Fail closed, không trust-all. |
| 25 | Malformed introspection JSON | Không áp dụng | Protocol failure, không coerce active. |
| 26 | Redis stale positive entry | Không áp dụng | Invalidate/TTL policy ngăn token resurrection. |
| 27 | Cache TTL lớn hơn exp | Không áp dụng | Test phải fail; cache expiry bị clamp. |
| 28 | Revocation event duplicate | Không áp dụng | Consumer idempotent. |
| 29 | Revocation event gap | Không áp dụng | Alert/reconcile; không mở fail-open path. |
| 30 | AS restart | Không áp dụng | Authorization persistence vẫn lookup được. |
| 31 | RS restart | Không áp dụng | No stale in-memory principal/cache. |
| 32 | HMAC key version unknown | Không áp dụng | Controlled inactive/error, không thử vô hạn. |
| 33 | HMAC key unavailable | Không áp dụng | Dependency failure; fail closed. |
| 34 | Raw token in logs | Không áp dụng | Redaction test phát hiện violation. |
| 35 | Token in query string | Reject/never support | Gateway/access log không chứa token. |
| 36 | Cross-client token use | Theo policy | RS chỉ chấp nhận đúng audience/scope. |
| 37 | Cross-tenant object access | Không áp dụng | Business authorization deny. |
| 38 | Token expired trong cache | Không áp dụng | Không dùng cache quá exp. |
| 39 | Retry storm | Không áp dụng | Attempts/budget bounded. |
| 40 | Full end-to-end | 200 for valid request | Protected API allow/deny đúng toàn bộ policy. |

### 27.1. Assert side effects, không chỉ status code

Ví dụ audience mismatch trả 401 là chưa đủ; assert controller/service không chạy và database không bị thay đổi. Scope insufficient trả 403 nhưng không được tạo order. Invalid client không được tạo authorization record.

### 27.2. Test actual request path

Gửi raw Bearer token qua HTTP test client tới route được bảo vệ. Điều này xác minh filter order, introspector, converter, scope authority và error handler cùng hoạt động.

### 27.3. Test restart persistence

Issue token, restart AS/test context, introspect token. Nếu reference token chỉ hoạt động trước restart thì persistence service/schema chưa đúng.

### 27.4. Test concurrent issuance

Gửi nhiều token requests song song bằng client hợp lệ. Assert unique token handles, không duplicate authorization IDs, DB constraint giữ integrity và rate limit bảo vệ AS.

## 28. Kiểm thử thủ công bằng curl

### 28.1. Lấy token

```bash
curl --request POST \
  --user 'orders-service:LOCAL_TEST_SECRET' \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'grant_type=client_credentials' \
  --data-urlencode 'scope=orders.read' \
  https://auth.example.test/oauth2/token
```

Lưu token vào biến môi trường test hoặc secret store tạm thời; không ghi token vào command history hoặc output artifact.

### 28.2. Gọi API

```bash
curl --request GET \
  --header "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/api/orders
```

Đây là ví dụ local shell. Không bật shell tracing (`set -x`) khi token đang có trong environment.

### 28.3. Kiểm negative scope

Dùng token chỉ có `orders.read` gọi một POST route yêu cầu `orders.write`. Kỳ vọng 403; token vẫn có thể active. Không yêu cầu Client xin lại token chỉ vì một route scope thiếu nếu không có grant policy change.

### 28.4. Kiểm token hết hạn/revoked

Dùng token test TTL ngắn hoặc revoke endpoint test. Kỳ vọng request tiếp theo bị reject trong revoke freshness SLA. Không paste token vào online tools để “xem payload”.

### 28.5. Kiểm tra headers

Xem status, content type, cache headers và Bearer challenge. Không in raw token vào shared terminal transcript hoặc CI logs. Nếu cần inspect response, redact field `access_token`.

## 29. Observability và audit

### 29.1. Metrics đề xuất

| Metric | Loại | Mục đích |
|---|---|---|
| `oauth_token_issued_total` | Counter | Số token được issue. |
| `oauth_token_issue_failures_total` | Counter | Phân loại issue failures. |
| `oauth_introspection_requests_total` | Counter | Introspection volume. |
| `oauth_introspection_duration_seconds` | Histogram | AS latency. |
| `oauth_introspection_active_total` | Counter | Active verdicts. |
| `oauth_introspection_inactive_total` | Counter | Inactive verdicts. |
| `oauth_introspection_dependency_errors_total` | Counter | Timeout/429/5xx/KMS/DB failures. |
| `oauth_token_revocations_total` | Counter | Revoke activity. |
| `oauth_revocation_propagation_seconds` | Histogram | Revoke-to-denial delay. |
| `oauth_introspection_cache_hits_total` | Counter | Cache effectiveness. |
| `oauth_introspection_cache_stale_rejections_total` | Counter | Stale snapshot bị reject. |
| `oauth_introspection_retry_attempts_total` | Counter | Retry amplification. |
| `oauth_introspection_breaker_state` | Gauge | Circuit state. |

### 29.2. Labels bounded

Dùng allowlisted labels như `as_alias`, `grant_type`, `outcome`, `status_class`, `resource_alias` và `environment`. Không dùng raw token, HMAC digest, subject/email, Authorization header, arbitrary tenant ID hoặc full URL path chứa object ID.

### 29.3. Audit events

Audit issuance/revoke/client changes/key rotation với:

- Event ID và timestamp UTC.
- Actor/client alias đã xác minh.
- Operation và result.
- Grant/resource/scope policy reference theo privacy rules.
- Correlation ID.
- Reason code và approval reference nếu cần.

Không ghi access token, refresh token, client secret, private key hoặc introspection body.

### 29.4. Alerts

- Tỷ lệ invalid_client tăng sau secret rotation.
- AS 429/5xx/timeout tăng.
- Introspection p95/p99 vượt SLO.
- Revocation propagation vượt freshness budget.
- Cache stale admission hoặc fail-open invariant violation.
- Token issuance bất thường theo client/grant/resource.
- HMAC/KMS/database unavailable.
- Audit/outbox lag hoặc event sequence gap.

### 29.5. Security telemetry khác business telemetry

Không dùng token fingerprint làm user tracking key. Nếu cần correlation điều tra, dùng audit ID hạn chế truy cập và retention phù hợp; metric labels phải bounded và aggregate.
## 30. Threat model và security controls

### 30.1. Threat actors

- Attacker đánh cắp bearer token từ client memory, logs hoặc proxy.
- Attacker mạo danh confidential client bằng client secret bị lộ.
- Attacker chiếm RS credential và dùng introspection để enumerate token state.
- Insider có quyền đọc/sửa token store hoặc client registration.
- Attacker gửi token spray để làm cạn AS/database.
- Attacker khai thác cache stale, replication lag hoặc revoke race.
- Compromised workload identity truy cập secret manager/KMS.
- Misconfigured operator vô tình cấp scope/audience quá rộng.

### 30.2. Threat và control mapping

| Threat | Tác động | Control chính | Evidence |
|---|---|---|---|
| Token theft/replay | Unauthorized API access | TLS, secure client storage, short TTL, sender constraint khi phù hợp | Token leakage test |
| Client secret theft | Client impersonation | Secret manager, rotation, least privilege | Secret access review |
| Introspection enumeration | Token existence disclosure | Authenticate RS, caller authorization, rate limit, minimal response | Unauthorized caller test |
| Scope escalation | Excess privilege | AS allowlist, granted-scope subset, RS scope check | Negative scope test |
| Audience confusion | Cross-API replay | Resource binding, exact audience check | Cross-audience test |
| Token record tampering | False active/privilege | DB least privilege, transaction, audit | DB role/integrity test |
| Stale positive cache | Revoked token accepted | Bounded TTL, invalidation, freshness SLO | Revoke-to-denial test |
| AS overload | Auth outage | Timeout, bounded retry, breaker, bulkhead | Chaos/load test |
| Key compromise | Forged lookup/trust | KMS/HSM, key version, rotation, incident fence | Key recovery drill |
| Log leakage | Credential exposure | Redaction, access control, retention | Sentinel test |
| Tenant mix-up | Cross-tenant data access | Trusted mapping, audience and object checks | Tenant isolation test |
| Refresh replay | Family compromise | Rotation, reuse detection, atomic persistence | Refresh reuse test |

### 30.3. Bearer semantics và sender constraint

Opaque format không tự chống replay. Ai lấy được bearer token có thể sử dụng nó trong thời hạn và phạm vi token. Nếu threat model yêu cầu sender constraint, đánh giá mTLS-bound access token hoặc DPoP theo RFC tương ứng. RS phải kiểm proof/binding theo đúng protocol; không chỉ thêm một custom header.

### 30.4. Introspection endpoint là privileged API

Endpoint này có thể tiết lộ active state và metadata. Yêu cầu authenticated RS caller, least privilege, TLS, request limits, safe error responses, audit và abuse monitoring. Không public introspection cho bất kỳ client nào.

### 30.5. Token entropy không thay thế authorization

Token khó đoán không ngăn một client hợp lệ bị cấp scope quá rộng. Cần policy authorization độc lập cho client, grant, scope, resource và tenant.

## 31. Cấu hình môi trường và deployment

### 31.1. Tách cấu hình theo environment

Mỗi environment cần issuer, DB, secret manager, client registration và resource identifier riêng. Không copy opaque token hoặc client secret từ production sang staging.

### 31.2. Secrets

- Inject client secret/RS introspection credential từ secret manager.
- Dùng workload identity để workload lấy secret.
- Hạn chế quyền đọc theo service/environment.
- Rotate theo runbook, có audit.
- Không truyền secret qua command line/log.
- Không đưa secret vào Docker image hoặc source control.

### 31.3. Database

- Dùng TLS connection và least-privilege DB user.
- Migration được review và chạy theo deployment pipeline.
- Index digest/token lookup, expiry và client/grant queries theo workload.
- Backup/encryption/restore có diễn tập.
- Không cho RS truy cập trực tiếp token database; RS gọi introspection.

### 31.4. Network

- Public Client chỉ truy cập endpoints cần thiết.
- Introspection endpoint chỉ nhận traffic từ trusted RS/network boundary và vẫn authenticate caller.
- Token endpoint có rate limit và abuse controls.
- TLS certificate/hostname verification luôn bật.
- Không dùng trust-all hoặc disable hostname verification để chữa lỗi môi trường.

### 31.5. Deployment order

1. Deploy DB schema/compatible migration.
2. Provision issuer/resource/client registration.
3. Deploy AS với token persistence và introspection.
4. Verify AS health, token issue và introspection synthetic probes.
5. Provision RS introspection credentials.
6. Deploy RS audience/scope validation và default-deny routes.
7. Canary Client issuance + protected API.
8. Verify revoke, expiry và AS outage behavior.
9. Expand traffic theo capacity gates.

Không mở protected traffic trước khi AS/RS contract và negative tests pass.

### 31.6. Rollback

Rollback binary không được rollback token/revocation state hoặc key epoch một cách mù quáng. Schema cần backward compatibility; nếu rollback code không đọc schema hiện tại, dừng rollout và dùng migration strategy đã duyệt. Không restore stale positive cache để giảm lỗi.

## 32. Runbook vận hành khi issuance hoặc introspection lỗi

1. **Phân loại endpoint:** token endpoint, introspection endpoint, protected API hay database/KMS dependency.
2. **Kiểm status/error category:** invalid_client, invalid_scope, active=false, 429, 5xx, timeout hay TLS/protocol error.
3. **Kiểm client registration:** enabled status, grant type, auth method, scope/resource allowlist.
4. **Kiểm secret version:** client và AS/RS đang dùng đúng version hay không.
5. **Kiểm issuer/resource config:** endpoint, TLS hostname, audience identifier và policy version.
6. **Kiểm AS dependency:** DB pool, KMS, replication lag, outbox và thread/connection capacity.
7. **Kiểm retry behavior:** attempts per logical operation, retry ratio, deadline, retry budget.
8. **Bật load shedding nếu cần:** rate-limit client/route, không bỏ authentication.
9. **Kiểm circuit breaker/bulkhead:** fail fast khi AS quá tải, không tạo queue vô hạn.
10. **Kiểm cache freshness:** positive entry expiry, revoke invalidation, stale snapshot và cache namespace.
11. **Probe synthetic token:** active, inactive, expired, revoked, wrong audience và insufficient scope.
12. **Kiểm RS filter path:** raw Bearer request qua real protected endpoint.
13. **Nếu revoke bị chậm:** kiểm outbox/CDC/event gap và cache invalidation.
14. **Nếu key compromise:** rotate/revoke credential, fence token generation theo incident policy.
15. **Mở traffic từ từ:** canary, monitor p95/p99, 401/403/429/503 và AS load.
16. **Ghi incident:** timeline, affected client/resource, revocation gap, data exposure và remediation.
17. **Thêm regression test:** tái hiện chính xác failure đã xảy ra.
18. **Review policy:** cập nhật TTL/scope/audience/secret/retry/cache theo evidence.

### 32.1. Không dùng fail-open làm mitigation

Nếu AS unavailable, không permit request vì token “trông giống token” hoặc vì cache đã stale. Chỉ dùng verified snapshot còn eligible theo policy; nếu không có evidence, fail closed.

### 32.2. Phân biệt 401 và 503

- Token confirmed invalid/inactive: authentication failure, thường 401 với Bearer error invalid_token.
- Scope thiếu: authorization failure, thường 403 với insufficient_scope.
- AS dependency unavailable: service/dependency failure, có thể 503 theo API contract.
- RS caller authentication tới AS thất bại: internal configuration/dependency error, không kết luận user token invalid.

### 32.3. Sau incident

Kiểm tra log/trace xem bearer token hoặc client secret có bị ghi không; revoke token/credential bị ảnh hưởng, xóa/redact copies theo retention policy và kiểm tra cache invalidation.

## 33. Kế hoạch triển khai dự án theo milestone

| Milestone | Công việc | Đầu ra |
|---|---|---|
| M0 — Design | Chốt grant, clients, resources, scopes, TTL, issuer, trust boundaries | Architecture + threat model |
| M1 — AS registration | Provision client, auth method, grant/scope/resource policy | Registered client |
| M2 — Token issuance | Configure reference token, persistence, token response | Token endpoint hoạt động |
| M3 — Introspection | Authenticate RS caller, introspect active/inactive | Introspection contract |
| M4 — RS integration | Opaque introspector, audience/scope checks, default deny | Protected Orders API |
| M5 — Lifecycle | Expiry, revoke, grant/client disable | Lifecycle tests |
| M6 — Resilience | Timeout, bounded retry, cache, breaker, bulkhead | Failure behavior |
| M7 — Security | Redaction, audit, key/secret rotation, tenant boundary | Security evidence |
| M8 — Release | Load/chaos tests, canary, runbook, sign-off | Release-ready project |

### 33.1. Definition of Done

- Token chỉ được issue cho authenticated/authorized client.
- Scope và audience không vượt policy.
- Token handle có entropy cao và không chứa readable claims.
- Token state được persist trước khi response trả về.
- Introspection chỉ phục vụ authenticated RS caller.
- RS enforce audience, scope và business authorization.
- Expiry/revocation có integration test.
- AS outage không fail-open.
- Logs/metrics không chứa raw token/secret.
- Restart giữ authorization state.
- Runbook và owner được xác định.
- Acceptance tests được chạy trên đúng dependency versions.
## 34. Checklist code review và release readiness

### 34.1. OAuth protocol và Client registration

1. Issuer cố định và được cấu hình server-side?
2. Token endpoint chỉ qua HTTPS?
3. Confidential client được authenticate đúng method?
4. Public client không dùng shared secret nhúng trong app?
5. Grant type được allowlist theo registration?
6. Client disabled không thể xin token mới?
7. Scope yêu cầu được intersect với allowed policy?
8. Resource/audience được chọn từ allowlist?
9. Client Credentials không bị dùng để giả user identity?
10. Authorization Code extension dùng PKCE và exact redirect URI?

### 34.2. Token generation và persistence

11. Token handle dùng CSPRNG?
12. Entropy tối thiểu 256 bit?
13. Token không chứa subject/scope/audience/expiry readable?
14. Token không phải JWT bị giả dạng?
15. Custom store không giữ raw bearer token lâu dài?
16. HMAC key nằm ngoài database?
17. Key version/rotation có lifecycle rõ?
18. Token digest có unique constraint/index?
19. Token record gắn grant/client/resource?
20. Expiry và state được persist theo transaction?
21. Commit thành công trước khi trả token?
22. Audit/outbox event không chứa raw token?
23. Cleanup expired record không xóa state cần revoke/audit?
24. Framework reference store và custom store không trở thành hai authorities song song?

### 34.3. Introspection và Resource Server

25. Introspection caller được authenticate?
26. Chỉ RS được authorize mới gọi được endpoint?
27. Response metadata được allowlist?
28. Unknown/revoked/expired token không trả active?
29. AS DB/KMS outage không giả thành active=false?
30. RS kiểm issuer và audience theo exact match?
31. RS kiểm scope ở route/method boundary?
32. RS vẫn kiểm tenant/object ownership?
33. Token active không đồng nghĩa permitAll?
34. Dependency unavailable khác invalid_token?
35. Wrong audience bị reject dù active=true?
36. Insufficient scope trả 403 theo contract?

### 34.4. Lifecycle và resilience

37. TTL có maximum policy?
38. Expiry dùng trusted server time?
39. Revocation có durable state/event?
40. Revoke-to-denial SLA được đo?
41. Positive cache TTL bị kẹp bởi exp/freshness?
42. AS errors không negative-cache?
43. Retry có max attempts và overall deadline?
44. Retry classifier whitelist transient errors?
45. Retry budget/circuit breaker/bulkhead được kiểm?
46. Refresh rotation single-use và atomic nếu có?
47. Old refresh token không bị blind retry?
48. AS outage không fail-open?
49. Restart AS vẫn tra token state được?
50. Restore/DR không resurrect revoked tokens?

### 34.5. Observability, privacy và release

51. Không log raw access/refresh token?
52. Không log client secret/private key?
53. Metrics labels bounded và không chứa token fingerprint?
54. Issuance/introspection/revocation có audit?
55. AS 401 caller được tách khỏi user invalid token?
56. Có dashboard p95/p99, active/inactive, dependency error?
57. Có alert revoke propagation/cache freshness?
58. Có load/chaos test unique-token và hot-token burst?
59. Có runbook outage, secret rotation và revoke incident?
60. Security owner sign-off trước khi mở production traffic?

### 34.6. Tiêu chí PASS

Project chỉ PASS khi token issuance, introspection, audience/scope authorization, expiry/revocation, persistence, error semantics và operational controls cùng được chứng minh bằng integration tests/evidence. Một token endpoint trả HTTP 200 không đủ chứng minh project an toàn.

## 35. Câu hỏi tự kiểm tra và đáp án

**1. Opaque access token là gì?**  
Bearer/reference token có handle không mang claims đọc trực tiếp; RS hỏi AS qua introspection để xác minh trạng thái và metadata.

**2. Opaque token có tự an toàn hơn JWT không?**  
Không. Nó giảm việc lộ claims trong handle nhưng vẫn là credential có thể bị replay nếu bị đánh cắp.

**3. Ai quyết định token active?**  
AS authoritative state theo RFC 7662 và contract của hệ thống.

**4. RS có cần kiểm audience sau active=true không?**  
Có. Active không chứng minh token dành cho đúng resource/API.

**5. Scope khác audience thế nào?**  
Scope mô tả quyền/hành động; audience/resource xác định API/resource được phép nhận token.

**6. Client có thể tự cấp scope bằng request parameter không?**  
Không. Request scope chỉ là yêu cầu; AS phải intersect với client/grant/resource policy.

**7. Vì sao dùng Client Credentials cho baseline project?**  
Nó minh họa machine-to-machine issuance mà không cần user login; không được dùng để đại diện user.

**8. Vì sao không phát refresh token cho Client Credentials?**  
Client có thể xin access token mới bằng client authentication; OAuth 2.0 nói refresh token thường không nên được phát hành cho grant này.

**9. Vì sao token cần entropy cao?**  
Opaque handle là bearer secret; entropy cao làm guessing/brute force không khả thi.

**10. Có nên lưu raw opaque token trong DB?**  
Custom store thường chỉ lưu HMAC digest/reference và metadata; framework store phải theo security model/documentation của framework.

**11. HMAC digest giúp gì?**  
Giúp tra token record mà không giữ raw bearer value; key phải được quản lý riêng và versioned.

**12. Vì sao không dùng UUID làm access token?**  
UUID thông thường không phải lựa chọn entropy/security contract đủ rõ cho bearer credential; dùng CSPRNG với entropy được xác định.

**13. Token response cần cache headers nào?**  
RFC 6749 yêu cầu no-store và no-cache directives để tránh cache bearer response.

**14. Introspection request dùng HTTP method nào?**  
HTTP POST theo RFC 7662.

**15. RS xác thực introspection bằng credential nào?**  
Credential riêng của RS/client đã đăng ký; không dùng access token của user làm caller authentication.

**16. AS trả HTTP 200 active=false có retry không?**  
Không. Đây là token-state negative result hợp lệ.

**17. AS HTTP 401 có nghĩa access token người dùng invalid không?**  
Không nhất thiết; có thể RS caller credentials sai. Phải giữ error category riêng.

**18. AS timeout có nên tạo principal từ token handle không?**  
Không. Nếu không có verified result hoặc eligible verified snapshot, fail closed.

**19. Vì sao cần transaction khi issue token?**  
Để token record, grant linkage và durable event commit nhất quán trước khi trả bearer credential.

**20. Nếu DB commit thành công nhưng token response mất thì sao?**  
Client có outcome ambiguity; không giả token endpoint idempotent. Tuân thủ grant/provider semantics và TTL/rotation policy.

**21. Vì sao cần audience validation ở RS?**  
Ngăn token được issue cho một API bị replay tại resource server khác.

**22. Scope thiếu nên trả gì?**  
Thường là 403 insufficient_scope theo Bearer/API contract; token vẫn có thể active.

**23. Khi nào token inactive?**  
Unknown, expired, revoked hoặc không thỏa lifecycle/security policy của AS.

**24. Positive cache TTL bị giới hạn bởi gì?**  
Không vượt token expiry và revocation freshness budget.

**25. Có negative-cache AS timeout không?**  
Không. Timeout là dependency failure, không phải confirmed inactive token.

**26. Refresh token rotation có rủi ro gì?**  
Retry refresh token cũ sau khi AS đã consume có thể bị phát hiện reuse và revoke family.

**27. Vì sao cần single-flight refresh?**  
Nhiều API calls đồng thời chỉ nên join một refresh operation cho cùng grant/session.

**28. Có thể để service mesh và RS client cùng retry không?**  
Chỉ khi upper-bound và semantics được kiểm soát; thường nên chỉ định retry owner để tránh multiplication.

**29. Những metric nào quan trọng?**  
Logical issuance/introspection operations, HTTP attempts, latency, active/inactive, dependency errors, retry ratio và revoke propagation.

**30. Definition of Done quan trọng nhất là gì?**  
Token chỉ được chấp nhận khi AS xác minh active, RS xác minh đúng audience/scope và business policy, đồng thời lifecycle/resilience không tạo fail-open.

## 36. Bài thực hành theo cấp độ

### 36.1. Lab A — Register một confidential client

Tạo client Orders với client authentication, client_credentials grant, scopes orders.read/orders.write và Orders resource. Kiểm thử client disabled, secret sai và grant không được phép.

**Đầu ra:** Client registration và negative tests.

### 36.2. Lab B — Phát hành reference token

Cấu hình Spring Authorization Server reference token format, token TTL ngắn và persistent authorization service. Gọi token endpoint bằng test client.

**Đầu ra:** Token response đã redact và evidence token không phải JWT.

### 36.3. Lab C — Kiểm tra persistence qua restart

Issue token, restart AS và introspect lại. Nếu token mất trạng thái, kiểm tra JDBC service, schema/migration và transaction.

**Đầu ra:** Persistence integration test.

### 36.4. Lab D — Tích hợp Orders Resource Server

Cấu hình opaque-token introspection, GET orders yêu cầu orders.read, POST yêu cầu orders.write và default deny. Gọi API bằng token thật trong test environment.

**Đầu ra:** Real filter-chain integration tests.

### 36.5. Lab E — Audience isolation

Tạo Billing token và Orders token. Gửi chéo qua hai RS; assert wrong audience bị reject ngay cả khi AS báo active.

**Đầu ra:** Cross-resource negative tests.

### 36.6. Lab F — Expiry và revocation

Issue token, advance test clock tới expiry, revoke token trước expiry và kiểm introspection. Đo revoke-to-denial khi có cache.

**Đầu ra:** Lifecycle tests và freshness measurement.

### 36.7. Lab G — Custom HMAC store

Trong nhánh học tập riêng, generate 256-bit handle, lưu HMAC digest, lookup bằng key version và rotate HMAC key. Không chạy song song với framework store như hai authorities.

**Đầu ra:** Digest/key-rotation test suite.

### 36.8. Lab H — Resilience game day

Giả lập AS 429/503/timeout, KMS unavailable, DB pool exhausted và cache cold start. Kiểm max attempts, deadline, retry budget, breaker, bulkhead và fail-closed behavior.

**Đầu ra:** Chaos report và retry metrics.

### 36.9. Lab I — Secret rotation

Rotate client secret và RS introspection credential qua secret manager. Verify overlap/rollout, old credential rejection và alert phân loại đúng.

**Đầu ra:** Rotation runbook + audit evidence.

### 36.10. Lab J — Full release rehearsal

Chạy test matrix, load test hot/unique tokens, verify redaction, backup/restore và canary traffic. Có security owner review.

**Đầu ra:** Release checklist được sign-off.

## 37. Ma trận kiểm thử mở rộng: tình huống 41–100

Bảng ở mục 27 có 40 scenario nền. Bảng này bổ sung 60 scenario để đạt 100 test cases, bao phủ concurrency, persistence, privacy, lifecycle, cache, deployment và recovery.

| # | Nhóm | Tình huống | Kết quả bắt buộc |
|---|---|---|---|
| 41 | Client | Client secret hết hạn/rotate | Secret version mismatch được phát hiện; không issue token. |
| 42 | Client | Client authentication method không khớp | Reject theo protocol; audit safe. |
| 43 | Client | Public client gửi shared secret giả | Không coi body/client ID là authentication. |
| 44 | Client | Client request scope ngoài allowlist | invalid_scope; không widen permission. |
| 45 | Client | Client xin resource không đăng ký | Reject; không phản chiếu arbitrary resource thành audience. |
| 46 | Client | Client bị disable sau khi token được issue | Token cũ inactive theo policy. |
| 47 | Client | Client registration bị sửa scope | Policy change có audit và ảnh hưởng đúng grant. |
| 48 | Client | Nhiều token requests đồng thời | Unique handles và bounded rate. |
| 49 | Client | Token endpoint nhận duplicate parameter | invalid_request; không ambiguity. |
| 50 | Client | Token endpoint nhận request quá lớn | Reject trước khi tốn tài nguyên không cần thiết. |
| 51 | Handle | Random generator được thay bằng Random | Security review/test fail. |
| 52 | Handle | Entropy thấp hơn policy | Release gate fail. |
| 53 | Handle | Token handle chứa subject/scope | Privacy/design review fail. |
| 54 | Handle | Token được gửi trong URL | Gateway/test phát hiện; không hỗ trợ. |
| 55 | Handle | Token raw xuất hiện trong logs | Redaction test fail. |
| 56 | Handle | Digest collision/unique conflict | Generate handle mới bounded; không loop vô hạn. |
| 57 | Handle | Unknown token version prefix | Controlled inactive/contract response. |
| 58 | Handle | HMAC key version retired | Token không được accept ngoài key lifecycle policy. |
| 59 | Handle | HMAC key unavailable | Dependency failure; fail closed. |
| 60 | Handle | DB dump bị lộ | Không có raw bearer token; key độc lập. |
| 61 | Persistence | DB transaction rollback | Không trả token response. |
| 62 | Persistence | Outbox insert fail | Token + event transaction rollback theo design. |
| 63 | Persistence | AS restart sau issue | Token state vẫn tra được. |
| 64 | Persistence | Schema migration backward incompatible | Deployment gate dừng. |
| 65 | Persistence | DB replica lag | Introspection consistency policy được enforce. |
| 66 | Persistence | Duplicate revoke event | Idempotent state transition. |
| 67 | Persistence | Revocation event sequence gap | Alert/reconcile; không assume complete. |
| 68 | Persistence | Cleanup job xóa grant state quá sớm | Retention/integrity test fail. |
| 69 | Persistence | Token record thiếu issuer | Reject; không assume configured issuer. |
| 70 | Persistence | Token record thiếu audience | Reject khi resource binding required. |
| 71 | Introspection | Public client gọi endpoint | 401/403 theo caller auth contract. |
| 72 | Introspection | RS credential hết hạn | Dependency/config alert, không user invalid token. |
| 73 | Introspection | RS caller không có quyền introspect | Deny và audit. |
| 74 | Introspection | Response active field sai type | Protocol failure; không coerce. |
| 75 | Introspection | Response metadata có PII dư thừa | Response allowlist/redaction fail. |
| 76 | Introspection | Response chứa active=true nhưng issuer sai | RS reject. |
| 77 | Introspection | Response active=true nhưng audience sai | RS reject. |
| 78 | Introspection | Response active=true nhưng exp quá khứ | Reject theo contract/current time. |
| 79 | Introspection | AS trả 200 active=false | Một request; không retry. |
| 80 | Introspection | AS trả 401 cho RS caller | Dừng retry; config failure category. |
| 81 | RS | Scope đúng, audience đúng | Protected route allow. |
| 82 | RS | Scope thiếu | 403; controller không chạy. |
| 83 | RS | Audience khác | Reject; controller không chạy. |
| 84 | RS | Issuer khác | Reject. |
| 85 | RS | Unknown route | Default deny. |
| 86 | RS | Tenant ID do client tự gửi | Không dùng làm trusted authorization context. |
| 87 | RS | Cross-tenant order ID | Object authorization deny. |
| 88 | RS | DPoP/mTLS-bound token không có proof đúng | Reject nếu sender constraint được bật. |
| 89 | RS | Method GET/POST scope mapping | Mỗi method yêu cầu đúng authority. |
| 90 | RS | AS outage không có eligible cache | Fail closed/dependency unavailable. |
| 91 | Cache | Positive TTL dài hơn exp | Cache entry bị clamp hoặc test fail. |
| 92 | Cache | Revoke event đến khi entry còn sống | Invalidate theo SLA. |
| 93 | Cache | AS timeout bị negative-cache | Test fail. |
| 94 | Cache | Redis restore stale positive snapshot | Flush/namespace rotate hoặc revalidate. |
| 95 | Cache | L1 cache còn sót sau restart/deploy | No stale principal reuse. |
| 96 | Cache | Cache key không bind audience | Cross-resource cache collision test fail. |
| 97 | Cache | Cache key dùng raw token | Security/privacy test fail. |
| 98 | Cache | Single-flight leader timeout | Future/permit cleanup, waiter outcome đúng. |
| 99 | Cache | Unique-token spray | Bounded leaders/queue/retry budget. |
| 100 | Release | Full end-to-end canary | Issue, introspect, authorize, revoke, expire và outage probes đều pass. |

### 37.1. Cách chạy matrix

Nhóm test theo unit, integration, contract, load, chaos và E2E. Dùng test-only clients/keys/tokens; không đưa production bearer credentials vào test artifacts. Ghi expected call counts và side effects, không chỉ HTTP status.

## 38. Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, grants, token endpoint, access token và refresh token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token presentation, invalid_token và insufficient_scope.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint và lifecycle semantics.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): authenticated introspection, active state và metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client auth và sender-constrained token.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof và replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth threat mitigation và modern security practices.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, response status và cache semantics.
- [Spring Authorization Server Reference](https://docs.spring.io/spring-authorization-server/reference/): registered clients, token settings, authorization service và protocol endpoints.
- [Spring Security — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque token introspection integration.
- [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): authorities, authorization managers và method security.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret storage, access, rotation và lifecycle.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): redaction và sensitive data exclusion.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): cryptographic key/data storage.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny-by-default và object-level authorization.
- [PostgreSQL Documentation — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html): atomic commit/rollback.
- [PostgreSQL Documentation — Indexes](https://www.postgresql.org/docs/current/indexes.html): index selection and lookup performance.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key lifecycle and protection.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): access control, audit, identification and contingency controls.

**Ghi chú triển khai:** Các schema, token prefix, TTL, metrics, Java snippets và test examples trong bài là mô hình thực hành. Cần đối chiếu Spring Boot/Spring Security/Spring Authorization Server versions, database engine, KMS/secret manager, grant semantics và API error contract thực tế. Không coi ví dụ custom HMAC store là schema mặc định của Spring Authorization Server. Chưa chạy build/test trên repository trong STEP 4.

## 39. Kết luận: phát hành token là một quyết định cấp quyền có trạng thái

Phát hành opaque access token không chỉ là tạo một chuỗi ngẫu nhiên rồi trả về Client. AS phải xác thực client/grant, tính scope được cấp, ràng buộc resource/audience, áp lifetime, persist authorization state và chỉ trả token sau khi transaction thành công. RS phải xác minh token qua introspection, sau đó kiểm audience, scope và business authorization của từng request.

Một triển khai thực hành tốt cần giữ các nguyên tắc sau:

1. **Token là bearer credential:** tạo bằng CSPRNG với entropy cao, bảo vệ qua TLS và không log.
2. **AS là authority:** token state, grant, client, expiry và revocation được quyết định ở AS.
3. **Scope không do Client tự cấp:** AS chỉ grant quyền đã allowlist/approved.
4. **Audience giới hạn resource:** RS kiểm exact resource identifier, không chỉ tin active=true.
5. **Persistence trước response:** token không được trả khi authorization state chưa commit.
6. **Reference token và custom store có authority rõ:** không tạo hai nguồn token state cạnh tranh.
7. **Introspection có kiểm soát:** chỉ RS caller được authenticate/authorize mới nhận metadata.
8. **Lifecycle hoàn chỉnh:** expiry, revoke, client/grant disable và refresh rotation được kiểm thử.
9. **Resilience có giới hạn:** timeout, retry budget, cache freshness, breaker và bulkhead không được tạo fail-open.
10. **Evidence trước release:** integration tests đi qua real filter chain, negative tests, audit, metrics, runbook và security sign-off.

**Project hoàn tất khi Client nhận được opaque token đúng policy, RS chỉ chấp nhận token active dành cho đúng audience/scope, và token hết hạn hoặc bị revoke không còn truy cập được trong freshness objective đã cam kết.**
