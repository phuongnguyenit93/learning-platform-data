# Cô lập token store trong hệ thống OAuth 2.0 opaque token multi-tenant

Một nền tảng SaaS phục vụ nhiều tổ chức: **Tenant Alpha**, **Tenant Beta** và **Tenant Gamma**. Mỗi tổ chức có người dùng, dữ liệu nghiệp vụ, chính sách bảo mật và có thể có OAuth clients riêng. Ứng dụng nhận **opaque access token** để gọi các API Orders, Billing, Inventory. Đằng sau đó, một **Authorization Server (AS)** quản lý token state; các **Resource Server (RS)** gọi **OAuth 2.0 Token Introspection (RFC 7662)** để xác minh token còn hiệu lực, audience/scope/expiration rồi mới cho phép truy cập dữ liệu.

Giả sử token của Alpha:

```text
T_alpha = opq_synthetic_alpha_T
issuer  = https://auth.example
tenant  = alpha
aud     = https://api.orders.example
scope   = orders.read
```

Một request:

```http
GET /tenants/beta/orders/ord-456 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_synthetic_alpha_T
```

**Không được phép** trả dữ liệu Beta chỉ vì token `active:true` và có `orders.read`. Tệ hơn, nếu AS lookup nhầm phân vùng dữ liệu hoặc RS dùng chung cache key không đủ ngữ cảnh, response có thể bị gắn với principal/tenant khác. Vấn đề của bài này là **cô lập token store**: từ nơi AS lưu và tìm token, nơi RS cache introspection, cho tới nơi backend thực thi tenant authorization.

Bài thuộc chương **Multi-tenant**, mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Nội dung kết nối **opaque access token và JWT**, introspection, scope, audience, expiration, revocation, caching và khả năng chịu lỗi trong một kiến trúc tenant-aware; nhấn mạnh **không rò token/metadata giữa tenants**, **không tin tenant hint do client tự khai** và **fail closed** khi không xác minh được trust context.

> **Nguyên tắc:** **Tenant là một ranh giới bảo mật**, không phải một nhãn dùng để gom logs. Một token chỉ có thể cấp quyền sau khi AS/RS đã xác minh được **issuer**, **đúng tenant context**, **audience dự định**, **scope cụ thể**, **lifetime/revocation**, **holder proof nếu cần** và **quyền trên object/tenant thực tế**. Không một thành phần nào được suy tenant đáng tin chỉ từ prefix opaque token hoặc một HTTP header không được xác thực.

**Môi trường ví dụ:** Java 17+, Spring Boot 3.x / Spring Security 6.x, PostgreSQL, Redis, Kafka và KMS. Các endpoint, schema, bảng và service credentials đều là minh họa; khi triển khai phải xác nhận phiên bản framework và contract AS thực tế.

## 1. Khái niệm: tenant, issuer, resource, client và subject là những trục khác nhau

Trong OAuth 2.0, các định danh sau **không đồng nghĩa**:

| Khái niệm | Ví dụ | Câu hỏi nó trả lời |
| --- | --- | --- |
| **Tenant** | `alpha`, `beta` | Dữ liệu và chính sách thuộc tổ chức nào? |
| **Authorization Server / Issuer** | `https://auth.example` | Ai phát hành/quản lý token? |
| **Resource / Audience** | `https://api.orders.example` | Token nhằm cho API nào? |
| **OAuth client** | `dashboard-web` | Ứng dụng nào được cấp token? |
| **Resource Server** | `orders-api` | Ai nhận và thực thi access token? |
| **Subject** | `user-42` | User/service principal được cấp token là ai? |
| **Scope** | `orders.read` | Token được ủy quyền loại thao tác gì? |
| **Token instance** | `T_alpha` | Một bearer credential cụ thể có lifecycle riêng |

**Một issuer có thể phục vụ nhiều tenants**, và **một tenant có thể tin nhiều issuers** nếu kiến trúc cho phép. Nhiều người dùng khác tenant cũng có thể cùng chuỗi `sub=user-42`; một user có thể là thành viên nhiều tenant. Vì vậy đừng dùng `sub`, `client_id`, `aud` hoặc hostname làm synonym cho `tenant_id`.

### 1.1. Hai mô hình điển hình

**Mô hình A — AS dùng chung cho mọi tenant:**

```mermaid
flowchart TB
    C["Clients Alpha, Beta, Gamma"] --> AS["Shared Authorization Server"]
    AS --> DB["Shared token store<br/>partition / RLS / constraints"]
    AS --> RS["Shared Resource Server"]
    RS --> DATA["Tenant-scoped domain data"]
```

AS phải xác minh đúng tenant của mỗi token trong một kho chung. RS phải đối chiếu tenant từ **trusted introspection metadata** với tenant của operation.

**Mô hình B — mỗi tenant một AS realm/issuer:**

```mermaid
flowchart TB
    CA["Client Alpha"] --> AA["AS Alpha / realm Alpha"]
    CB["Client Beta"] --> AB["AS Beta / realm Beta"]
    AA --> DA["Token store Alpha"]
    AB --> DB["Token store Beta"]
    AA --> RS["Shared Resource Server<br/>tenant-aware issuer routing"]
    AB --> RS
    RS --> DOM["Tenant-scoped domain data"]
```

RS cần route introspection đến **đúng issuer đã cấu hình** và xác minh metadata tương ứng. Opaque token tự nó **không cung cấp một issuer claim có thể verify offline**.

### 1.2. Mô hình mối đe dọa

Mục tiêu của attacker:

- Dùng token của Alpha để truy cập đơn hàng Beta.
- Khiến cache key collide và nhận authorities/metadata từ tenant khác.
- Gửi token của tenant A đến introspection endpoint tenant B để học token state.
- Điều khiển RS gửi token/secret sang endpoint attacker (**SSRF**).
- Vượt quota của một tenant để làm suy giảm xác thực các tenants khác (**noisy neighbor**).
- Đọc token store qua query thiếu `tenant_id`, backup hoặc operator permissions.
- Dùng event revoke giả để từ chối dịch vụ tenant khác, hoặc suppress revoke event.
- Lợi dụng tenant migration, key rotation và region failover tạo cross-tenant mapping.
- Dùng một `client_id` hợp lệ nhưng sai tenant để lấy quyền.
- Bypass tenant filtering trong domain service dù OAuth token hợp lệ.

**Ranh giới cần bảo vệ:** API ingress, AS introspection authorization, token DB query, cache namespace, event bus, secret/KMS, background jobs và domain storage.

## 2. Invariants: điều kiện đúng phải luôn giữ

Định nghĩa đơn giản:

```text
TrustCtx = (issuer, tenant, resource, introspectionCaller, tokenProfile)

EligibleForResource(T, TrustCtx, request) requires:
    token metadata came from configured trusted AS
    active == JSON boolean true
    issuer/tenant binding validated under trusted contract
    resource is in allowed audience
    required scope is present (exact match)
    expiration/revocation policy is satisfied
    holder binding proof is verified when token is constrained
    domain authorization approves tenant/object/action
```

Với hai tenants A và B:

\[
\mathrm{Tenant}(T_A)=A
\land \mathrm{RequestTenant}=B
\Longrightarrow \mathrm{DENY}.
\]

Dù token có `orders.read` và `active:true`, **không được cấp quyền** trong Beta.

### 2.1. Token store isolation

Mỗi lookup phải xác định đúng một trust context:

\[
\mathrm{Lookup}(\mathrm{issuer},\mathrm{tenant},T)
\]

không được trả metadata của token có tenant khác.

Nếu token store hỗ trợ **global lookup** vì opaque token không biết tenant trước khi hỏi DB, kết quả phải trả về **tenant đã được AS xác minh**, và AS phải kiểm tra introspection caller có quyền nhìn token đó trước khi trả chi tiết; không được dùng client-provided `tenant_id` làm khóa xác thực duy nhất.

### 2.2. Isolation theo request

Trong một API request:

```text
Requested tenant:  beta (from validated resource context)
Token tenant:      alpha (from trusted AS introspection)
Result:            DENY
```

Một token mang quyền truy cập **nhiều tenant** chỉ hợp lệ nếu mô hình AS/RS **thiết kế và xác thực rõ** tập tenant grants; không tự chuyển từ single-tenant claim sang wildcard bằng `tenant=*`.

### 2.3. Cần kiểm tra ở nhiều tầng

| Tầng | Invariant |
| --- | --- |
| AS storage | Mọi token row gắn tenant/issuer; query isolation được enforce |
| AS introspection | Caller không đọc metadata token của tenant ngoài quyền |
| RS authentication | Token chỉ thành principal khi active và trusted |
| RS tenant authorization | Request tenant khớp permitted token tenant/grant |
| RS audience/scopes | Token đúng resource và operation |
| Cache | Positive/deny entries không reuse sai tenant/issuer |
| Revocation | Token revoke của A không vô tình revive/disable B |
| Domain data | Object truy vấn/ghi luôn gắn tenant đã xác minh |
| Audit | Logs/metrics không rò raw bearer token hoặc tenant PII không cần |

## 3. Opaque token không thể được parse để tin tenant

Không nên viết:

```java
// PHẢN VÍ DỤ:
String tenant = rawToken.substring(0, 5);
```

Opaque token là chuỗi mà RS **không được suy claims có quyền từ cấu trúc**. Token có thể là random string; AS có thể thay định dạng mà RS không biết. Một prefix tenant công khai, kể cả do AS thêm, chỉ là **routing hint** cho đến khi được xác nhận bởi nguồn có thẩm quyền.

### 3.1. Một số token có routing hint — dùng thế nào?

Một AS tự xây có thể phát:

```text
alpha.<random-secret>
```

Hệ thống có thể dùng `alpha` để chọn **candidate AS partition** nếu contract rõ. Nhưng:

- Attacker có thể chỉnh prefix.
- Prefix không chứng minh membership/authorization.
- Token vẫn phải được lookup/xác minh theo secret-bearing phần còn lại.
- AS phải so tenant đã lưu với tenant hint/context và caller permissions.
- Không được gửi raw token tới endpoint Internet do prefix chỉ định.

Routing hint được quản trị không bao giờ đồng nghĩa **authentication**.

### 3.2. Token type hint cũng không phải bằng chứng

RS gửi `token_type_hint=access_token` trong RFC 7662 để AS tối ưu tra cứu. Hint **không chứng minh** token là access token. Phải kiểm tra loại token theo AS store/response contract, để refresh token không bị dùng như access token tại RS.

## 4. Có bao nhiêu kiểu cô lập token store?

Ba lựa chọn thường gặp:

| Cách tổ chức | Isolation | Chi phí/độ phức tạp | Rủi ro chính |
| --- | --- | --- | --- |
| **Database/cluster riêng mỗi tenant** | Mạnh về mặt vận hành/hạ tầng nếu cấu hình đúng | Nhiều DB, connections, migrations, backups | Credentials/routing sai, quản trị tốn kém |
| **Schema/table partition riêng** | Ranh giới logic/vật lý một phần | Quản lý schema/migration theo tenant | Dynamic schema SQL injection, quyền DB rộng |
| **Shared tables với `tenant_id` + RLS** | Cô lập logic trong DB nếu policies/roles đúng | Hiệu quả vận hành, dễ scale chung | Query thiếu tenant, RLS bypass, privileged role |
| **Hybrid tiered isolation** | Enterprise/high-risk tenant dùng DB riêng | Phức tạp routing, migration, observability | Sai mapping khi chuyển tenant giữa tiers |

Không thể khẳng định DB-per-tenant tự động tuyệt đối an toàn: một admin/app credential có quyền vào mọi DB hoặc một router không được bảo vệ vẫn có thể gây rò.

### 4.1. Khi nên chọn DB-per-tenant

Phù hợp khi có một hoặc nhiều yêu cầu:

- Tenant yêu cầu boundary mạnh về compliance/region.
- Cần backup/restore, key rotation và data retention độc lập.
- Tenant có tải lớn cần tách tài nguyên.
- Cần dedicated encryption keys/operational lifecycle.
- Chấp nhận chi phí mở rộng database, schema migration và monitoring.

Cần tenant registry đáng tin:

```text
tenant alpha -> db-alpha.internal / secret-alpha / region A
tenant beta  -> db-beta.internal  / secret-beta  / region B
```

Registry là **control-plane security asset**; đừng cho client sửa JDBC URL/hostname từ request. Cross-tenant DB switching có thể là SSRF/credential exfiltration nếu URI lấy từ untrusted input.

### 4.2. Shared DB có thể an toàn, nhưng không chỉ bằng WHERE

Sai:

```sql
SELECT *
FROM token_records
WHERE token_lookup = :digest;
```

Nếu digest không unique across tenant hoặc query bị join sai, có thể đọc metadata ngoài tenant. Tối thiểu cần **composite identity** và tốt hơn là **DB-level RLS**/least privilege:

```sql
SELECT issuer_id, tenant_id, token_lookup,
       subject_id, client_id, audience, scopes,
       expires_at, revoked_at
FROM token_records
WHERE issuer_id = :issuer_id
  AND tenant_id = :tenant_id
  AND token_lookup = :token_digest;
```

Nhưng với AS token store dùng **global token routing**, query theo tenant chỉ khả thi nếu AS đã có **trusted tenant selection**. Không tự gán tenant từ HTTP request chưa được verify rồi coi kết quả lookup thất bại là kết luận toàn cục.

## 5. Mẫu schema PostgreSQL cho token store nhiều tenant

Một schema minh họa:

```sql
CREATE TABLE token_records (
    issuer_id       uuid         NOT NULL,
    tenant_id       uuid         NOT NULL,
    token_lookup    bytea        NOT NULL,
    token_ref       uuid         NOT NULL,
    token_kind      text         NOT NULL
        CHECK (token_kind IN ('access_token', 'refresh_token')),
    subject_id      text,
    client_id       text         NOT NULL,
    audience        jsonb        NOT NULL,
    scopes          text[]       NOT NULL DEFAULT '{}',
    issued_at       timestamptz  NOT NULL,
    expires_at      timestamptz  NOT NULL,
    revoked_at      timestamptz,
    state_version   bigint       NOT NULL DEFAULT 0,

    PRIMARY KEY (issuer_id, tenant_id, token_lookup),
    UNIQUE (issuer_id, tenant_id, token_ref),

    CHECK (expires_at > issued_at)
);

CREATE INDEX ix_token_tenant_expiry
    ON token_records (issuer_id, tenant_id, expires_at);

CREATE INDEX ix_token_tenant_client
    ON token_records (issuer_id, tenant_id, client_id);
```

**Ví dụ này không phải schema chuẩn OAuth**: trường `audience` JSONB và `scopes` PostgreSQL text[] được chọn để minh họa query/model; production phải có validation/normalization, cryptographic token lookup, grant relation và audit policy. Một bảng token store **không tự bảo đảm** semantics của RT/AT/client credentials/grant family.

### 5.1. Composite key là ranh giới quan trọng

Khóa:

```text
(issuer_id, tenant_id, token_lookup)
```

giúp tránh query tình cờ trộn tokens cùng fingerprint giữa issuers/tenants. Nó cần được sử dụng **nhất quán** ở:

- Primary/unique indexes.
- Câu `UPDATE revoked_at`.
- Câu `DELETE`/retention job.
- Foreign keys tới grants/sessions.
- Audit event correlation.
- Batch export/migration.
- Cache key generator.
- Backup/restore mapping.

Một repository method nhận `token_lookup` duy nhất trong một hệ tenant-aware là một dấu hiệu cần review.

### 5.2. SQL update revoke phải scope chặt

```sql
UPDATE token_records
SET revoked_at = now(),
    state_version = state_version + 1
WHERE issuer_id = :issuer_id
  AND tenant_id = :tenant_id
  AND token_lookup = :token_lookup
  AND token_kind = 'access_token'
  AND revoked_at IS NULL;
```

Không:

```sql
-- PHẢN VÍ DỤ: thiếu tenant/issuer; có thể revoke nhầm.
UPDATE token_records
SET revoked_at = now()
WHERE client_id = :client_id;
```

Nếu muốn revoke **mọi tokens của client trong một tenant**, phải là một operation khác được authorize, có tenant scope rõ, và phân tích blast radius.

### 5.3. Token reference có unique scope

`token_ref` nên unique ít nhất trong `issuer_id,tenant_id` và không tái sử dụng cho token instance mới. Nếu revoke event dùng token_ref mà không mang tenant/issuer, consumer có thể invalidate nhầm. Event nên chứa **trusted issuer+tenant+token_ref+version**, không dùng `sub` chung chung.

## 6. PostgreSQL Row-Level Security (RLS): lớp bảo vệ thứ hai

Giả sử AS vận hành shared token table. Sau khi xác định tenant **từ trusted AS security context**, transaction đặt tenant context để PostgreSQL policy lọc:

```sql
ALTER TABLE token_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE token_records FORCE ROW LEVEL SECURITY;

CREATE POLICY token_tenant_isolation
ON token_records
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
)
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);
```

**Ý nghĩa:** Khi `app.tenant_id` thiếu, phép so với `NULL` không trả true nên row không được truy cập dưới policy trên. Tuy nhiên, đây chỉ là **một mô hình RLS sử dụng custom session setting**, có những rủi ro cần nói rõ.

### 6.1. Quan trọng: không phải custom GUC là không giả mạo được

`app.tenant_id` trong PostgreSQL là một custom runtime setting có thể được thay đổi bởi SQL session có khả năng thực thi `SET`/`set_config`. Nếu app role có SQL injection hoặc một service khác dùng cùng DB role, attacker có thể thay tenant setting. Vì vậy:

- **Không xem RLS dựa custom GUC là crypto-proof tenant identity**.
- Đưa tenant ID từ **trusted server-side context**, không từ `X-Tenant-Id` chưa xác thực.
- Áp parameterized queries và ngăn SQL injection.
- Cấp DB role theo least privilege, tránh superuser/`BYPASSRLS`.
- Xem xét **per-tenant DB roles**, signed contexts/security-definer patterns hoặc stronger isolation cho mức rủi ro cao.
- Kiểm tra quyền owner/bypass: `FORCE ROW LEVEL SECURITY` làm owner chịu policy, nhưng privileged roles vẫn có thể bypass theo PostgreSQL semantics.
- Test nhiều đường truy cập trực tiếp DB, batch jobs và migrations.

### 6.2. Set tenant context chỉ trong transaction

Pseudocode:

```sql
BEGIN;

-- app sets this only after resolving a trusted tenant context.
SELECT set_config('app.tenant_id', :verified_tenant_id, true);

SELECT token_ref, expires_at, revoked_at
FROM token_records
WHERE issuer_id = :issuer_id
  AND tenant_id = :verified_tenant_id
  AND token_lookup = :digest;

COMMIT;
```

Tham số thứ ba `true` của `set_config` nghĩa là setting có **transaction-local scope**. Trong connection pool, dùng session-level `SET` mà quên reset có thể khiến request Beta dùng connection còn `app.tenant_id=alpha`.

### 6.3. RLS với connection pool

Test bắt buộc:

```text
Request A: set tenant alpha, run query, commit.
Same pooled connection reused.
Request B: set tenant beta, run query, commit.

Expected:
  No alpha setting leaks into request B.
  Missing tenant context yields no rows.
  SQL errors/rollback do not leave stale context.
```

Không chỉ test happy path; phải test exception, rollback, reusing connection sau timeout và async processing.

### 6.4. Admin và background jobs

Job cleanup, analytics hoặc incident response có thể cần cross-tenant access. Hãy:

- Có **service identity/role riêng** cho global operations.
- Require explicit authorization/audit/scope.
- Không bật `BYPASSRLS` cho app runtime role.
- Không để user-facing path gọi “admin query” chỉ vì tenant context trống.
- Với tenant deletion, test cascade operations và backup boundaries.
- Có two-person review/approval cho bulk revoke/export khi policy đòi.

**Không** dùng logic “tenant ID null = tất cả tenants” trong repository authentication path.

## 7. Token lookup secret: không lưu bearer token thô

AS token store phải có cách tìm token T mà hạn chế hậu quả DB dump. Opaque token thường là random high-entropy credential; **lưu HMAC digest** có thể giúp tránh DB chứa raw access token.

### 7.1. Token lookup fingerprint

Pseudocode:

```text
tokenLookupDigest = HMAC-SHA256(
    key = tenantScopedLookupKey,
    message = rawOpaqueToken
)

store:
  issuer_id
  tenant_id
  token_lookup = tokenLookupDigest
  token_ref
  metadata / active state
```

**HMAC không phải mã hóa hồi phục**. Khi AS cần lookup, AS tính lại digest trên raw token nhận ở introspection/revocation endpoint rồi query matching row.

### 7.2. Nhưng làm sao tìm tenant trước khi tính per-tenant HMAC?

Đây là câu hỏi kiến trúc cốt lõi. Nếu opaque token là chuỗi random thuần túy và AS có 100.000 tenants, AS **không thể biết tenant** từ token trước lookup mà không có nguồn routing bổ sung.

Các phương án:

1. **Trusted tenant context từ caller/issuer/realm:** AS biết endpoint/realm/client registration đã authenticated và token thuộc tenant nào. Tính per-tenant HMAC cho partition đó. Token thuộc tenant khác không match.
2. **Global secret-keyed locator:** AS tính `HMAC(globalLocatorKey,T)` để tra một bảng mapping `locator -> tenant_id,issuer_id` có kiểm soát quyền, sau đó xác minh token state trong đúng tenant partition. Locator là identifier nội bộ, không phải bằng chứng authorization.
3. **Token format routing hint do AS sở hữu:** Ví dụ prefix nonsecret chỉ chọn candidate partition, rồi AS xác minh toàn bộ token bằng stored digest và tenant binding.
4. **Dedicated per-tenant AS endpoint:** AS tenant A có sẵn tenant registry từ endpoint/service identity; không cần đoán từ token.
5. **Cấu trúc globally indexed token store:** AS dùng digest tra row có tenant metadata đáng tin; sau đó kiểm soát introspection caller.

**Không quét mọi tenant bằng một loop introspection network** hoặc gửi raw token tới hàng chục AS endpoints chỉ để “tìm issuer” — đó là nguy cơ token leakage, enumeration, quota exhaustion và SSRF.

### 7.3. Global locator không được tạo bypass

Một global mapping chỉ cho biết token candidate thuộc tenant nào. Sau khi tìm, AS vẫn phải:

- Check token kind: AT, không phải RT.
- Check issuer/tenant/registration.
- Check expiration/revocation/grant state.
- Check introspection caller được phép nhìn token tenant.
- Chỉ trả metadata tối thiểu theo AS–RS trust policy.

Nếu caller Billing-Beta gửi một token của Alpha, **không được trả PII Alpha** chỉ vì global locator tìm ra row.

### 7.4. Token lookup HMAC key rotation

Nếu per-tenant key đổi `v2 -> v3`:

- Lưu key version cùng lookup record hoặc xây dual-key lookup trong transition.
- Không phá kết nối giữa token và revoke event/reference.
- Khi rehash không cần plaintext token lưu trữ nếu không có; có thể giữ old key cho tới khi tokens expire hoặc yêu cầu reissue/invalidating existing tokens.
- Không log token trong migration batch.
- Không dùng cùng một secret cho lookup digest, encryption DEK và AS OAuth client secret.
- Có incident response nếu lookup HMAC key bị lộ.

HMAC digest còn có nguy cơ correlation nếu dùng làm public label. Bảo vệ ACL/retention và dùng `token_ref` synthetic cho audit nếu phù hợp.

## 8. Token store encryption và isolation của secrets

Encryption-at-rest của volume/DB là lớp tối thiểu; với tenant có yêu cầu cao, có thể cần encryption theo tenant:

```text
KMS tenant master key / KEK
    -> envelope encryption of tenant DEK
       -> encrypt tenant-sensitive token metadata/secrets
```

### 8.1. Tách ba loại khóa

| Khóa/secret | Mục đích | Không nên dùng thay cho |
| --- | --- | --- |
| Token lookup HMAC key | Tạo deterministic lookup digest | Encryption DEK, client secret |
| Tenant data encryption key (DEK) | Mã hóa sensitive metadata | HMAC lookup key |
| KMS KEK / tenant key | Bảo vệ DEK | OAuth access token |
| Introspection caller secret | RS xác thực với AS | Key mã hóa dữ liệu |
| OAuth client secret/private key | Client xác thực với AS | Token hashing/cache key |
| Cache HMAC key | Tạo fingerprint không lộ raw token trong RS cache | AS token lookup key nếu không có contract |

Không cần bắt buộc **mỗi token một key**; mức cô lập được quyết định bởi threat model, KMS throughput, lifecycle và compliance. **Per-tenant KEK/DEK** giảm blast radius khi đúng cách, nhưng không cứu được ứng dụng bị cấp quyền giải mã tất cả tenants.

### 8.2. KMS policies

- AS service identity chỉ được truy cập keys của tenants nó phục vụ theo design.
- Keys có `tenant_id`/environment scoping và audit.
- Có quy trình rotate, disable, destroy theo retention và legal hold.
- Không cho client chọn arbitrary key ARN từ HTTP header.
- Không lưu plaintext DEK/keys trong logs, config dump hoặc JWT.
- Tránh biến KMS outage thành “accept token without verification”.

### 8.3. Tenant deletion và crypto-shredding

Xóa một tenant phải xét token state, refresh tokens, token references, caches, grants, encryption keys, backups, audit logs và legal retention. **Không xóa KEK/DEK trước khi kiểm tra legal holds**. Nếu crypto-shredding dùng để làm metadata không thể đọc, phải chắc chắn token verifier không còn active state thay thế qua cache hoặc replicated DB.

## 9. AS introspection endpoint phải cô lập tenant

Một request introspection của RS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <ALPHA_ORDERS_RS_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_synthetic_alpha_T&token_type_hint=access_token
```

AS phải xác thực caller identity và xác định:

```text
caller = orders-rs-alpha
allowedIssuer = auth-primary
allowedTenant = alpha
allowedResources = [https://api.orders.example]
```

Đây là một **policy ví dụ**: AS có thể có RS caller đa tenant được ủy quyền, nhưng quyền rộng đó phải explicit, hạn mức và audit.

### 9.1. Cross-tenant caller không được làm token oracle

Nếu caller `orders-rs-alpha` introspect token Beta:

```text
AS finds token belongs to beta
caller may introspect alpha only
=> no detailed metadata of beta may be disclosed
```

AS có thể trả `{"active":false}` theo contract để giảm lộ state cho caller không được phép, hoặc trả error caller authorization đúng profile. **Không khẳng định mọi implementation trả HTTP 403**; điều quan trọng là không tiết lộ metadata outside trust boundary.

### 9.2. HTTP 200 không đủ

RFC 7662 có response:

```json
{"active": false}
```

RS phải deny. Không suy “AS answered successfully” = “token valid”.

### 9.3. Active metadata tenant-aware

Một response **extension contract** do AS/RS thống nhất:

```json
{
  "active": true,
  "client_id": "dashboard-web-alpha",
  "sub": "usr-42",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000,
  "tenant_id": "alpha",
  "issuer_id": "auth-primary"
}
```

**`tenant_id` và `issuer_id` ở JSON trên là application-specific fields**, không phải các trường bắt buộc trong RFC 7662. Với mô hình per-tenant issuer, RS có thể xác minh tenant bằng trusted AS endpoint/caller mapping mà không cần field tên này, nhưng vẫn cần đối chiếu operation/resource context.

### 9.4. Không chấp nhận tên field gần giống

Một AS có thể dùng `tenant`, `org_id`, `tid` hoặc realm ID. Không tự merge mọi field tùy tiện, càng không cho client gửi `X-Tenant-Id` thay thế claim. Xây **typed adapter và schema validation** theo đúng AS contract, reject ambiguous/conflicting tenant values.

### 9.5. Không trả toàn bộ danh sách tenant memberships không cần thiết

Nếu RS Alpha chỉ cần xác minh token có được phép gọi Orders Alpha, AS nên minimize metadata, không trả mọi nhóm/tenants mà subject tham gia trừ khi policy yêu cầu. Đặc biệt tránh metadata với emails, user directories và cross-tenant entitlements trong introspection response.

## 10. Routing issuer trước introspection: tránh confused deputy

Một RS có thể phục vụ:

```text
alpha.orders.example -> configured AS Alpha
beta.orders.example  -> configured AS Beta
```

Nhưng HTTP `Host` header và forwarded headers có thể bị client kiểm soát nếu edge không sanitize. **Không lấy AS URL trực tiếp từ request**, ví dụ:

```java
// PHẢN VÍ DỤ nguy hiểm:
String url = request.getHeader("X-Introspection-Url");
webClient.post().uri(url).bodyValue(rawToken);
```

Làm vậy có thể gửi cả raw access token và RS caller secret tới attacker (**SSRF và token exfiltration**).

### 10.1. Trusted tenant registry

Cần một mapping cấu hình:

```text
verified virtual host / trusted route ID
    -> tenant ID
    -> configured issuer/realm
    -> fixed introspection endpoint
    -> per-tenant RS caller credentials
    -> expected audience
    -> security policy/cache namespace
```

**Verified route** phải xuất phát từ gateway/router được quản trị, kiểm tra allowed hosts và trust proxy boundary; không phải bất kỳ hostname string nào client gửi được tin làm quyền truy cập.

### 10.2. Tenant hint không được nâng quyền

Giả sử client có token Alpha nhưng yêu cầu path Beta. Route Beta có thể dùng như **candidate tenant** để chọn AS Beta từ allowlist; sau introspection AS Beta không tìm ra token, hoặc token metadata Beta không khớp. **Phải DENY**. Không fallback thử AS Alpha rồi trả Beta data.

### 10.3. Single shared AS

Nếu AS dùng chung và global token lookup, RS có thể introspect token ở shared endpoint đã pin, nhận trusted `tenant_id`, rồi so với requested tenant. Đó là cách tránh cần đoán tenant của opaque token trước lookup:

```text
Bearer T
  -> configured shared AS
  -> trusted introspection: tenant_id=alpha
  -> requested resource tenant=beta
  -> DENY
```

### 10.4. Không gửi token tới tất cả issuers

Sai:

```text
for each tenant AS:
    POST raw token to /introspect
    if any responds active=true:
        allow
```

Điều này vừa tạo token leakage vừa có thể **mix-up issuer/tenant**, rate-limit storm, latency cao và chính sách cấp quyền không xác định. Khi issuer không thể được resolve đáng tin, **fail closed**, hoặc thiết kế lại AS routing/token locator.

### 10.5. SSO / nhiều issuers trong cùng tenant

Một tenant có thể hỗ trợ nhiều external identity providers để **đăng nhập**, nhưng OAuth access token cho API thường vẫn nên được quản lý/chuẩn hóa bởi AS của resource ecosystem. **Đừng gửi opaque access token tới mọi upstream IdP** chỉ vì user đăng nhập bằng một IdP; token issuance/issuer identity phải có nguồn xác minh rõ.

## 11. Authorization: tenant_id là điều kiện độc lập với scope

Một response:

```json
{
  "active": true,
  "sub": "usr-42",
  "tenant_id": "alpha",
  "scope": "orders.read",
  "aud": "https://api.orders.example"
}
```

Và request:

```http
GET /tenants/beta/orders/ord-456 HTTP/1.1
Authorization: Bearer opq_synthetic_alpha_T
```

RS phải kiểm tra:

```text
active == true
expected audience == Orders
scope includes exact orders.read
token tenant == beta?     NO -> DENY
```

**Không dùng mỗi `hasAuthority("SCOPE_orders.read")` để chứng minh tenant Beta.** Scope là khả năng thao tác; tenant và object ownership là ranh giới dữ liệu.

### 11.1. Principal/authority cần namespace rõ

Một số ứng dụng ánh xạ:

```text
token scope: orders.read
Spring authority: SCOPE_orders.read
```

Không nên tự tạo:

```text
SCOPE_* 
ROLE_SUPERADMIN
TENANT_ALL
```

dựa trên thiếu `tenant_id`, sai schema hoặc fallback. Tenant-scoped domain role (ví dụ `tenant:alpha:billing.approver`) phải đến từ nguồn được kiểm chứng và không tự động trở thành global role.

### 11.2. Object-level authorization

Code service phải query theo cả tenant và object:

```sql
SELECT id, tenant_id, owner_id, status
FROM orders
WHERE tenant_id = :verified_request_tenant
  AND id = :order_id;
```

Không:

```sql
SELECT *
FROM orders
WHERE id = :order_id;
```

rồi dựa vào việc token có scope. **BOLA/IDOR** là lỗi phổ biến khi token authentication đúng nhưng domain query không cô lập tenant.

### 11.3. Subject ID phải namespaced

Nếu `sub=usr-42` ở hai tenants hoặc hai AS issuers, một cache user profile chỉ key bằng `sub` có thể trả nhầm profile. Dùng:

```text
(issuer, tenant_id, subject_id)
```

với semantics issuer/tenant rõ theo AS/identity contract. Tương tự cho ACL cache.

## 12. Cô lập introspection cache ở Resource Server

Với Redis cache tại RS, **cùng chuỗi raw token** không được dẫn tới một principal của tenant khác hoặc AS khác. Tối thiểu key cần context:

```text
cacheKey = (
    trustedIssuerId,
    verifiedOrSelectedTenantContext,
    targetResourceId,
    introspectionCallerTrustProfile,
    HMAC-SHA256(cacheKeySecret, rawToken)
)
```

### 12.1. Selected tenant khác verified tenant

Trước khi introspect, RS có thể chỉ biết **candidate tenant** từ verified route. Nó có thể dùng candidate tenant để chọn một cache **namespace**, nhưng **positive cache entry chỉ được tạo sau khi metadata xác minh tenant khớp candidate**.

Nếu RS dùng **shared AS** và sau introspection mới biết tenant, có thể key theo trusted issuer/caller/token fingerprint rồi lưu verified tenant attribute; khi đọc cache phải **đối chiếu requested tenant** trước khi grant. Cấu trúc key có tenant field không tự ngăn caller cố tình khai tenant khác nếu lookup policy sai.

### 12.2. Cache key không chứa raw token

Sử dụng HMAC fingerprint thay raw Bearer T:

```text
fingerprint = HMAC(cacheSecret, rawAccessToken)
positive:issuer:tenant:resource:caller:fingerprint
```

Cache store vẫn là security-sensitive data. HMAC fingerprint giảm rủi ro accidental disclosure trong diagnostics, nhưng **không đồng nghĩa nó an toàn để đưa vào public metrics labels**; correlation/privacy và high cardinality vẫn có vấn đề.

### 12.3. Cross-tenant collision qua token only key

Sai:

```java
// PHẢN VÍ DỤ:
@Cacheable(cacheNames = "introspection", key = "#token")
public OAuth2AuthenticatedPrincipal introspect(String token) { ... }
```

Thiếu:

- Trusted issuer/tenant.
- Resource audience và caller context.
- TTL không vượt `exp`.
- Revocation events/deny markers.
- Prevent stale-write race.
- Metadata validation.
- Safe key representation.

Một cache hit “đúng token string” không tự chứng minh quyền dùng token trong request tenant hiện tại.

### 12.4. L1/L2 + shared Redis

```mermaid
flowchart TB
    REQ["Request to tenant Alpha"] --> RS["Orders RS"]
    RS --> L1["L1 memory cache<br/>tenant-scoped"]
    L1 --> L2["L2 Redis<br/>issuer/tenant/resource namespace"]
    L2 --> AS["Trusted AS introspection"]
    AS --> L2
    L2 --> RS
    RS --> DENY["Authoritative deny lookup"]
    DENY --> DOMAIN["Tenant-scoped domain authorization"]
```

Nếu Redis deny marker đã cập nhật nhưng L1 chứa `active:true` cũ, RS không được bypass deny theo mức consistency của security SLO. Event broadcast tới pods hoặc shared deny lookup phải đủ mạnh.

### 12.5. Positive TTL không vượt `exp`

Theo metadata `exp`:

\[
TTL_{\mathrm{positive}} =
\max(0,\min(TTL_{\mathrm{configured}},exp-now-skew)).
\]

`exp` optional theo RFC 7662; nếu thiếu, dùng policy hữu hạn theo AS–RS contract hoặc không cache. **Không dùng sliding TTL** được refresh trên mọi cache hit khiến revoked token mãi active nếu attacker liên tục gọi API.

### 12.6. Negative cache và outage

- `active:false` của đúng AS: có thể negative-cache TTL ngắn trong đúng tenant context.
- AS HTTP 401 vì RS caller secret sai: **không** negative-cache token revoked.
- AS HTTP 503/timeouts: **không** tự tạo principal `active:true` hoặc negative-cache vĩnh viễn.
- Token spraying từ tenant A: rate limit/negative-cache bounded, tránh làm đầy memory ảnh hưởng B.

## 13. Redis namespace, ACL và memory protection

Cache namespace có thể biểu diễn:

```text
oauth:pos:issuerA:tenantAlpha:orders:<fp>
oauth:deny:issuerA:tenantAlpha:<tokenRef>
oauth:pos:issuerA:tenantBeta:orders:<fp>
oauth:deny:issuerA:tenantBeta:<tokenRef>
```

Ví dụ string chỉ để minh họa; production phải encode/normalize tenant IDs và chống delimiter ambiguity. Đừng đưa untrusted tenant string vào Redis key khiến key collision hoặc injection.

### 13.1. Không chỉ phân vùng theo prefix

Một Redis role có `~oauth:*` có thể đọc/ghi mọi tenant. Nếu threat model đòi tenant-specific isolation, cần:

- ACL key patterns thực sự tách tenant.
- Dedicated Redis DB/cluster/instance cho sensitive tenants khi cần.
- App service identities với least privilege.
- Network isolation và TLS.
- Restrict Redis administrative operations và Lua/script privileges.
- Encrypt sensitive metadata và hạn retention.
- Quan sát memory/evictions theo tenant.

**Prefix chỉ là naming convention**, không tự là security boundary.

### 13.2. Deny markers quan trọng hơn positive cache

Positive entries có thể bị evict để giảm hiệu năng. Nhưng nếu Redis LRU/eviction làm mất **trusted revoke marker**, một token còn cache active ở L1 có thể được chấp nhận lại. Cần:

- Durable deny state hoặc replayable event log.
- TTL marker đủ dài theo token lifetime/AS finality.
- Separate memory/eviction policy.
- Atomic deny-wins transitions.
- Quarantine/reconciliation khi lost deny state.
- Test Redis failover/eviction.

### 13.3. Tenant noisy neighbor

Tenant Gamma gửi nhiều random Bearer tokens, gây:

```text
10,000 distinct invalid tokens / second
    -> 10,000 cache misses
    -> 10,000 AS introspection POSTs
    -> Redis negative-cache cardinality explosion
    -> Alpha/Beta authentication latency spikes
```

Giải pháp:

- Rate limits per tenant/caller/path và per-issuer/global.
- Bounded negative cache size/TTL.
- Bulkhead/connection pool quota cho AS calls.
- Circuit breaker đo AS dependency failures, không count `active:false` là outage.
- Global retry budget và jitter khi AS 429/5xx.
- Separate AS/Redis capacity tiers nếu high-risk tenant yêu cầu.
- Không để client chọn `tenant=alpha` để thoát quota của chính nó.

## 14. Revocation trong multi-tenant: trạng thái phải có scope

AS revoke token T theo RFC 7009. Với event bus nội bộ, một event minh họa:

```json
{
  "event_id": "evt-alpha-910",
  "event_type": "ACCESS_TOKEN_REVOKED",
  "issuer": "auth-primary",
  "tenant_id": "alpha",
  "token_ref": "tokref-a-19",
  "state_version": 41,
  "committed_at": "2030-01-01T10:00:00Z"
}
```

Đây là **schema nội bộ**, không phải format chuẩn bắt buộc của RFC 7009. Event phải được tạo sau authoritative commit, producer được authenticate và consumer có quyền theo issuer/tenant.

### 14.1. Không revoke nhầm tenant Beta

Nếu event cho Alpha:

```text
(issuer=auth-primary, tenant=alpha, token_ref=tokref-a-19)
```

Nó không được xóa một Beta cache key có `token_ref` giống nhau. Event identity và cache key phải bao gồm issuer/tenant và generation/version nếu tokenRef có thể collide. Không dùng một `token_ref` global mà không xác định scope.

### 14.2. Deny-wins tránh stale introspection response

```mermaid
sequenceDiagram
    autonumber
    participant RS as Alpha Orders RS
    participant AS as Authorization Server
    participant E as Revocation Consumer
    participant C as Shared Cache

    RS->>AS: Introspect T_alpha
    AS->>AS: Read active=true
    Note over AS: Revoke T_alpha committed
    E->>C: Mark deny(alpha,T_alpha), evict positive
    AS-->>RS: Delayed active=true response
    RS->>C: Conditional positive write
    C-->>RS: REJECT - authoritative deny wins
    RS-->>RS: DENY T_alpha
```

Chỉ `DEL positive` không đủ: response `active:true` đang in-flight có thể ghi lại cache sau event. Cần atomic conditional write hoặc generation fence, kể cả cache L1/L2.

### 14.3. Tenant-specific invalidation và deny store

Có thể dùng:

```text
denyKey = (issuer, tenant, tokenRef)
activeKey = (issuer, tenant, resource, caller, tokenFingerprint)
```

Nếu token **multi-tenant authorized** theo AS contract, một revoke token instance có thể cần invalidate **mọi authorized tenant contexts** nơi token được cache. Không giả định token luôn thuộc đúng một tenant nếu product có thiết kế cross-tenant delegation; cần model scope và mappings rõ.

### 14.4. Token family/RT revocation

Thu hồi refresh token **không bảo đảm** mọi access token đang tồn tại lập tức inactive nếu AS không có policy đó. Với BFF logout all tenants/sessions, cần AS grant/family revocation semantics, token inventory hoặc trusted grant epoch. Không chỉ xóa one AT cache rồi tuyên bố user đã logout tất cả.

### 14.5. Event bus consumer groups

Nếu nhiều RS có local positive caches, Kafka consumer group chỉ phân phối một record tới một member trong group. Phải chọn broadcast per RS/pod **hoặc** shared authoritative deny lookup mà mọi RS consult. Khi consumer lag/gap vượt bound, mark cache namespace untrusted, revalidate hoặc fail closed.

### 14.6. Deny marker TTL

Marker phải còn đến khi token không thể hợp lệ nữa, xét `exp`, maximum lifetime, AS replication lag, in-flight responses và token reference reuse. Old event không được shorten marker TTL bằng một Redis `SET EX` mới; version/tombstone logic phải so sánh trong cùng atomic boundary.

## 15. Cô lập revocation theo tenant ở những operations không trực tiếp liên quan token

Một security admin có thể yêu cầu:

```text
Revoke all tokens of tenant alpha
```

Đây là một thao tác **rộng và nguy hiểm**, không giống revoke một token. Cần:

- Caller authorization với tenant boundary, có audit.
- Dry-run/count và approval với scope lớn theo policy.
- AS authoritative tenant security epoch hoặc bulk token revoke.
- Cache namespace flush/fence đúng issuer+tenant.
- Không xóa token Beta vì shared prefix/Redis pattern.
- Kế hoạch AS introspection stampede sau flush.
- Verify hiệu lực tại mọi RS/region.
- Không coi việc disable tenant DB là cách thay cho revoke token mà không đảm bảo API deny.

### 15.1. Tenant security epoch

Một extension contract có thể:

```json
{
  "active": true,
  "tenant_id": "alpha",
  "tenant_security_epoch": 17,
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

Nếu AS đã tăng authoritative epoch của Alpha lên 18, RS có thể deny tokens có epoch 17. Nhưng **tenant_security_epoch** là claim extension phải có contract và state freshness; client không được cung cấp epoch qua header. Epoch nên được thiết kế per issuer+tenant, không ảnh hưởng Beta.

### 15.2. Cleanup và retention

Khi token hết `exp`, cleanup job phải lọc đúng tenant; revoke record retention đủ để chặn response cũ và phục vụ audit theo policy. Khi purge một tenant, không xóa shared HMAC keys hoặc global locator rows thuộc tenants khác.

---

## 16. Spring Security: tenant-bound introspector trong một Resource Server

Một Spring MVC Resource Server thường dùng `OpaqueTokenIntrospector` để tạo principal từ opaque access token. Mặc định resource server xác minh token dựa trên introspection response; **ứng dụng multi-tenant vẫn cần check tenant/audience theo AS contract**. Đặc biệt, một principal có `SCOPE_orders.read` không tự chứng minh được quyền trên tenant Beta.

### 16.1. Hai cách triển khai: per-deployment và shared RS

| Mô hình | Tenant resolution | Gợi ý |
| --- | --- | --- |
| **Một RS deployment phục vụ một tenant** | Tenant ID/issuer từ immutable server config | Wrapper xác minh token tenant khớp deployment |
| **Một RS phục vụ nhiều tenant** | Trusted route/realm registry hoặc shared AS metadata | Authentication manager/introspector selection theo route, sau đó compare verified tenant |
| **Một shared AS nhiều tenants** | AS tự resolve token và trả trusted tenant metadata | RS dùng một trusted AS client, policy tenant theo request |
| **Nhiều AS tenant riêng** | Trusted tenant registry chọn fixed issuer endpoint | Per-tenant credentials + prebuilt managers |
| **Service-to-service đa tenant** | Caller identity + explicit delegation/tenant entitlement | Không dựa user session hoặc client-supplied tenant header |

Ở mô hình thứ hai, **không đặt `tenant_id` của request vào một singleton mutable field** của introspector. Một request Alpha và request Beta đồng thời có thể làm biến tenant ghi đè nhau, gây cross-tenant authentication.

### 16.2. Decorator xác minh tenant và audience

Ví dụ Java triển khai **single-tenant deployment**. Delegate phải là một introspector chuẩn đã xác minh `active`; ví dụ không tự xây HTTP request.

```java
package example.orders.security;

import java.time.Clock;
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class TenantBoundOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedTenant;
    private final String expectedAudience;
    private final Clock clock;

    public TenantBoundOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedTenant,
            String expectedAudience,
            Clock clock
    ) {
        this.delegate = delegate;
        this.expectedTenant = expectedTenant;
        this.expectedAudience = expectedAudience;
        this.clock = clock;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate performs a trusted RFC 7662 request and rejects
        // active=false and protocol/authentication errors.
        OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

        Object tenant = principal.getAttribute("tenant_id");
        if (!(tenant instanceof String tenantString)
                || !expectedTenant.equals(tenantString)) {
            throw invalid();
        }

        Object audience = principal.getAttribute("aud");
        if (!audienceIncludes(audience, expectedAudience)) {
            throw invalid();
        }

        // Demo AS–RS contract requires exp, although RFC 7662
        // defines exp as optional. Production should validate
        // NumericDate precisely against its own schema.
        Object expires = principal.getAttribute("exp");
        if (!(expires instanceof Number exp)
                || exp.longValue()
                    <= clock.instant().getEpochSecond()) {
            throw invalid();
        }

        // Route-level and domain-level authorization are separate.
        return principal;
    }

    private static boolean audienceIncludes(
            Object rawAudience,
            String expected
    ) {
        if (rawAudience instanceof String value) {
            return expected.equals(value);
        }

        if (rawAudience instanceof Collection<?> values) {
            return !values.isEmpty()
                && values.stream().allMatch(String.class::isInstance)
                && values.contains(expected);
        }

        return false;
    }

    private static BadOpaqueTokenException invalid() {
        return new BadOpaqueTokenException(
            "Access token is not valid for this tenant/resource"
        );
    }
}
```

**Các giới hạn phải hiểu:**

1. `tenant_id` là **custom introspection metadata** trong ví dụ; RFC 7662 không bắt buộc field này. Với tenant-specific issuer, mapping đã verify từ AS endpoint có thể thay thế field nếu contract bảo đảm.
2. Delegate phải nhận credentials của RS đúng quyền, fixed AS HTTPS endpoint, kiểm tra `active`; không tự return principal từ HTTP 200.
3. Không lấy `expectedTenant` từ `X-Tenant-Id` chưa xác thực. Nó là trusted config của single-tenant deployment.
4. `exp` optional theo RFC 7662; ví dụ này **chủ động bắt buộc `exp`** theo AS–RS contract. Nếu AS không trả, nên chọn policy rõ thay vì bỏ mặc định.
5. `Number.longValue()` chỉ minh họa. Production phải kiểm tra NumericDate, overflow, giá trị không nguyên và clock skew có kiểm soát.
6. `aud` hỗ trợ string/list đúng contract; không so prefix hostname.
7. Scope chưa được kiểm tra ở đây: Spring route/method security phải yêu cầu `SCOPE_orders.read` hoặc authority tương ứng.
8. Tenant ownership của order chưa được kiểm tra ở đây: domain layer kiểm tra object-level authorization.
9. Nếu token DPoP/mTLS-bound, cần holder proof verification bên ngoài đoạn code này.
10. Không tự cache principal được tạo từ một delegate không đúng issuer/tenant.

### 16.3. `SecurityFilterChain` cho API Bearer-only

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurityChain(
            HttpSecurity http,
            OpaqueTokenIntrospector tenantBoundIntrospector
    ) throws Exception {

        return http
            // Only for a stateless API that accepts Bearer tokens.
            // Reassess CSRF if browser cookies/sessions are involved.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(tenantBoundIntrospector)
                )
            )
            .build();
    }
}
```

**Không vô hiệu CSRF một cách máy móc** nếu app còn dùng session cookies. Cấu hình minh họa dành cho API Bearer stateless. Cũng không mặc định `/actuator/health` nên public trong mọi môi trường; thiết kế exposure theo deployment.

### 16.4. Service-specific tenant security properties

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-rs-alpha
          client-secret: ${ORDERS_ALPHA_INTROSPECTION_SECRET}

app:
  security:
    tenant:
      id: alpha
      expected-audience: https://api.orders.example
      expected-issuer: auth-primary
      require-exp: true
    introspection-cache:
      max-positive-ttl: 10s
      require-revocation-fence: true
```

`spring.security.oauth2.resourceserver.opaquetoken.*` là các Boot-style properties. **`app.security.*` là schema do ứng dụng tự định nghĩa**, chỉ có tác dụng nếu bạn tạo validated `@ConfigurationProperties` và wiring nó vào introspector/cache/tenant authorization.

### 16.5. Tránh bean tự phụ thuộc

Sai:

```java
// PHẢN VÍ DỤ:
@Bean
OpaqueTokenIntrospector introspector(
        OpaqueTokenIntrospector introspector) {
    return new TenantBoundOpaqueTokenIntrospector(
        introspector, "alpha",
        "https://api.orders.example",
        Clock.systemUTC()
    );
}
```

Bean có thể tạo circular reference hoặc inject sai delegate. Nên tạo delegate rõ tên/qualifier từ trusted AS URI+credentials rồi wrapper có qualifier khác, kiểm tra wiring trong integration tests.

## 17. Shared Resource Server có nhiều tenant: không giữ mutable tenant context

Với một Spring MVC app phục vụ cả Alpha và Beta, nên có **prebuilt manager per trusted tenant** hoặc dùng một shared AS introspector rồi so tenant metadata theo request trong một request-scoped authorization policy.

### 17.1. Trusted tenant resolution từ request path

Ví dụ API:

```http
GET /tenants/alpha/orders/ord-123 HTTP/1.1
Authorization: Bearer T
```

`alpha` trong path là **requested tenant**, không chứng minh token thuộc Alpha. Security pipeline có thể lấy nó như một route selector, nhưng phải đối chiếu:

```text
requestedTenant = validated route parameter "alpha"
verifiedTenant = AS introspection metadata / trusted issuer context

if requestedTenant != verifiedTenant:
    DENY
```

Nếu user có multi-tenant grants được AS xác minh, có thể check tập permitted tenant IDs theo **schema explicit** thay vì một tenant duy nhất. Không biến path parameter thành quyền.

### 17.2. AuthenticationManagerResolver cho per-tenant AS

Spring Security Servlet hỗ trợ phân giải `AuthenticationManager` theo request trong OAuth Resource Server configuration. Mẫu kiến trúc:

```text
HTTP request
  -> trusted route registry resolves candidateTenant = alpha
  -> map["alpha"] -> prebuilt AuthenticationManager
       -> OpaqueTokenAuthenticationProvider
          -> Alpha-configured OpaqueTokenIntrospector
              -> fixed HTTPS AS endpoint and Alpha RS credentials
              -> strict tenant/audience validator
  -> Authentication
  -> domain authorization checks requested tenant/object
```

**Pseudocode wiring** (API chính xác cần kiểm tra theo Spring Security version):

```java
// PSEUDOCODE: registry and resolver must be constructed by app.
AuthenticationManagerResolver<HttpServletRequest> resolver =
    request -> {
        String candidate = trustedTenantRouteRegistry.resolve(request);

        AuthenticationManager manager =
            prebuiltTenantManagers.get(candidate);

        if (manager == null) {
            throw new AuthenticationServiceException(
                "Unknown tenant route"
            );
        }

        return manager;
    };

// In a servlet resource server security configuration:
// http.oauth2ResourceServer(oauth2 ->
//     oauth2.authenticationManagerResolver(resolver)
// );
```

Không sử dụng `request.getHeader("X-Tenant-Id")` như security authority. Nếu ở gateway cần thông báo resolved tenant, phải strip client headers, có authenticated forwarding path, whitelist và verify tenant grant.

### 17.3. Chặn unknown tenant bằng deny, không fallback global

Sai:

```text
if tenant not found:
    use default global AS admin introspector
```

Unknown tenant, sai host hoặc lỗi registry nên **fail closed**. Một wildcard fallback có thể gửi token tới wrong AS và làm rò metadata.

### 17.4. Shared AS cùng issuer cho nhiều tenant

Có thể không cần đổi AS endpoint mỗi request:

```text
All tenants -> https://auth.example/oauth2/introspect
Trusted AS -> active, tenant_id, aud, scope, exp
RS route   -> requested tenant alpha
RS check   -> exact match verified tenant
```

Trong trường hợp này, resolver từng tenant có thể đơn giản hóa; nhưng AS caller permissions và metadata visibility vẫn phải được đánh giá. Một shared introspection credential có quyền đọc mọi tenant là **đặc quyền lớn**, nên cân nhắc per-service/tenant constrained callers nếu AS hỗ trợ.

## 18. WebFlux: tenant binding phải nhất quán trong reactive context

Reactive Resource Server thường dùng `ReactiveOpaqueTokenIntrospector`, `ServerHttpSecurity` và `SecurityWebFilterChain`. Multi-tenant routing có thể dùng resolver phù hợp WebFlux hoặc custom authentication pipeline theo version.

### 18.1. Tránh `ThreadLocal` cho tenant

Sai:

```java
// PHẢN VÍ DỤ trong reactive pipeline:
TenantContextHolder.setCurrentTenant("alpha");
return reactiveIntrospector.introspect(token);
```

Reactive work có thể chuyển threads/schedulers. Một `ThreadLocal` không được propagate đúng có thể làm context biến mất hoặc bị dùng nhầm.

Có thể dùng:

- Immutable context parameter truyền tới validator/repository.
- Reactor Context theo contract được kiểm thử.
- Prebuilt per-tenant reactive authentication manager.
- Request-scoped authenticated tenant context sau introspection.
- Explicit tenant key trong DB/cache APIs.

**Không đọc tenant từ Reactor Context nếu nó được set từ untrusted HTTP header mà chưa validate.**

### 18.2. Không `block()` trên event loop

```java
// PHẢN VÍ DỤ:
OAuth2AuthenticatedPrincipal principal =
    reactiveDelegate.introspect(token).block();
```

Dùng non-blocking WebClient/Redis SDK hoặc bounded blocking boundary nếu bắt buộc. Blocking khiến tenant A có thể chiếm event loop và làm timeout tenant B.

### 18.3. Reactive tenant-aware flow

```text
candidateTenant = trustedRouteRegistry.select(exchange)

return configuredDelegate(candidateTenant).introspect(token)
    .flatMap(principal -> validateTenantAndAudience(
         principal, candidateTenant
    ))
    .flatMap(principal -> denyGateAndFreshCachePolicy(
         principal, candidateTenant
    ))
    .flatMap(principal -> domainTenantPolicy(
         principal, requestedObject
    ))
```

Đây là **pseudocode**, không phải Spring API runnable. Bảo vệ thứ tự: **không tạo allowed principal từ cache/method policy trước khi tenant verified**.

## 19. Tenant-aware data access: authentication đúng vẫn có thể leak data

Một RS có thể xác thực token Alpha chính xác nhưng repository lại query sai:

```java
// PHẢN VÍ DỤ:
return ordersRepository.findById(orderId);
```

Nếu `orderId` global và order thuộc Beta, route có thể trả dữ liệu Beta khi code quên authorization.

### 19.1. Tối thiểu query luôn scope tenant

```java
// Pseudocode repository API.
Optional<Order> findByTenantIdAndId(
    String verifiedTenantId,
    String orderId
);
```

`verifiedTenantId` phải được lấy sau khi xác minh token và đối chiếu request target; không truyền nguyên `tenantId` từ untrusted HTTP parameter vào repository rồi tưởng đã enforce quyền.

### 19.2. Có multi-tenant user membership

Một user có thể hợp lệ với Alpha và Beta. Khi đó:

```text
User identity:
  subject_id = usr-42

Tenant membership:
  alpha -> read orders
  beta  -> no access to billing
```

Đừng gộp role vào global `ROLE_ADMIN` rồi cho phép mọi tenant. Domain entitlements phải scoped:

```text
(role, tenant_id, object/action, policy_version)
```

Nếu membership bị revoke nhưng token còn active, domain authorization phải cập nhật từ authoritative entitlements/ACL store; **không chỉ đợi token expire**.

### 19.3. Confused deputy qua service-to-service calls

Orders Alpha có thể gọi Inventory Beta thay mặt client. Nó không được dùng service account global để bypass tenant policy nếu operation yêu cầu user-specific tenant grant. Xem xét **token exchange (RFC 8693)** để nhận token phù hợp resource/audience và delegation context, hoặc service identity + explicit tenant entitlement được policy chấp nhận.

**Reusing inbound access token** cho downstream API khác có thể vi phạm audience isolation. Không gửi token Alpha đến Inventory Beta chỉ vì hai API cùng dùng AS.

## 20. Không biến token store thành tenant enumeration oracle

Một attacker có thể đo phản hồi introspection:

```text
token random, tenant alpha -> 10 ms, active:false
token random, tenant beta  -> 120 ms, 404/403
token leaked Beta -> metadata Beta shown to Alpha caller
```

Nếu AS trả khác nhau quá chi tiết, attacker có thể suy token tồn tại, tenant, user hoặc AS topology.

### 20.1. Bảo vệ metadata cross-tenant

- AS xác thực và ủy quyền introspection caller.
- Không trả `sub`/email/scope của tenant khác.
- Dùng error semantics theo RFC/AS contract để giảm enumeration.
- Không tiết lộ tenant IDs chi tiết qua response không được phép.
- Rate limit token guessing/spraying.
- Cân nhắc response timing uniformity cho profile rủi ro cao (không mặc nhiên hứa constant-time toàn hệ thống).
- Logs/metrics không chứa raw token trong query/body.
- Tránh error message như “Token belongs to tenant beta” gửi cho caller Alpha.

### 20.2. Prefix hints có thể tạo information leak

Nếu token chứa tên tenant ở đầu, nó có thể làm lộ organization identity trong logs/client. Nếu thiết kế token có routing hint, dùng **opaque, nonsecret, non-PII tenant routing ID** khi có thể, không gắn email/customer name vào token.

### 20.3. Token string không được xuất hiện trong URLs

```http
POST /oauth2/introspect HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <RS_CREDENTIAL>

token=opq_synthetic_token
```

Không:

```text
GET /introspect?token=opq_SECRET
```

Dù dùng POST body đúng chuẩn, wire logging/proxies vẫn có thể log body. Redact cả success và error paths.

## 21. Tenant-specific quota, fairness và khả năng chịu lỗi

Một AS shared phục vụ 10.000 tenants có thể gặp:

- Tenant Alpha có 100 RPS.
- Tenant Beta có 50 RPS.
- Tenant Gamma gửi 20.000 invalid Bearer tokens/s.

Không áp rate limits/fairness, Gamma có thể gây connection exhaustion/AS overload, ảnh hưởng xác thực của Alpha/Beta.

### 21.1. Bulkhead per tenant

```text
Issuer-wide AS outgoing connections: bounded
Tenant Alpha introspection concurrency: bounded
Tenant Beta introspection concurrency: bounded
Tenant Gamma introspection concurrency: bounded
Global retry budget: bounded
```

Một policy có thể phân tenant priority/capacity, nhưng phải tránh việc caller tự chọn tenant khác để vượt quota. Trusted route/caller identity cùng AS metadata là cơ sở attribution.

### 21.2. Circuit breaker per issuer vs tenant

AS shared hỏng toàn bộ: breaker per issuer hợp lý. Nếu tenant Beta có dedicated AS endpoint/DB bị chậm, breaker per tenant/realm có thể giới hạn ảnh hưởng. Cần metrics phân biệt:

- AS dependency 5xx/timeouts.
- Token `active:false` (không phải dependency failure).
- RS caller 401/403 credential/policy.
- Tenant routing failures.
- Cache/Redis outages.
- KMS decrypt failures.
- Tenant quota exceeded.

**Không mở circuit breaker vì attacker gửi nhiều inactive tokens**; đó là auth decision đúng, không phải AS outage.

### 21.3. Retry không được khuếch đại tenant attack

Chỉ retry lỗi tạm thời như 429/503/network errors theo policy với bounded attempts, backoff, jitter, total deadline và global budget. Không retry `active:false`/wrong audience/tenant/AS caller 401/TLS trust failure.

### 21.4. AS outage và cache

Nếu cache positive của Alpha còn fresh theo TTL, đúng tenant/audience và trusted revocation channel, hệ thống có thể áp documented degradation policy. Nếu cache expired hoặc deny store untrusted, **không chấp nhận stale active** để giữ availability. Với Beta có high-risk requirement, có thể luôn fail closed khi không xác minh được.

### 21.5. Tenant isolation cũng là resource isolation

Ngay cả khi DB rows đã tách, CPU, DB connection pool, Redis memory và event consumer throughput có thể là tài nguyên dùng chung. “Cô lập token store” cần kế hoạch hạn chế noisy-neighbor để một tenant không làm mất khả năng xác thực các tenants khác.

## 22. Tenant move, merge, split và region migration

Tenant có thể được chuyển từ shared DB sang dedicated DB hoặc sang region mới.

### 22.1. Tenant migration là security operation

Ví dụ:

```text
alpha:
  old token-store shard = shared-eu-01
  new token-store shard = dedicated-eu-alpha
```

Nếu một RS/AS replica vẫn route Alpha tới old shard, token state có thể khác nhau:

```text
old shard: T active=true
new shard: T revoked
```

Không chỉ chuyển row rồi đổi DNS; cần:

- Trusted registry version/epoch.
- Quiesce hoặc dual-read/write protocol với ordering.
- Reconciliation của token/grant/revoke state.
- Cache namespace/version rotation hoặc flush.
- Outbox event cursors mới/cũ.
- Vùng failover và routing consistency.
- Tenant keys/KMS permissions.
- Test rollback không “revive” revoked tokens.

### 22.2. Không có giai đoạn không kiểm chứng

Trong migration, nếu lookup fail và code fallback “find token anywhere”, có thể truy vấn nhầm tenant hoặc rò metadata. Fallback phải chỉ tới **trusted old/new shard của cùng tenant**, với exact issuer/tenant/token identity và quyền phù hợp; nếu không chắc, fail closed.

### 22.3. Merge hai tenants

Merge Alpha và Beta là thay đổi quyền lớn. Không tự đổi `tenant_id` của mọi token Beta thành Alpha và cho token cũ truy cập dữ liệu mới. Nên xem xét reissue tokens, AS grant migrations, client consent/entitlements và explicit transition policies.

### 22.4. Split tenant

Khi tách Alpha thành Alpha-A và Alpha-B, token cũ `tenant_id=alpha` không tự được dùng ở cả hai tenants mới. Cần quyết định explicit token replacement/expiry/deny và object ownership migration.

### 22.5. Multi-region backup/restore

Restore database token store từ backup cũ có thể mang lại token `active:true` đã revoke sau thời điểm snapshot. Cần replay revoke log hoặc authoritative state reconciliation trước khi phục vụ traffic. Không reset deny marker/security epoch theo bản backup cũ mà không kiểm tra.

## 23. Tenant offboarding và token lifecycle

Khi tenant Beta bị khóa/hủy:

```text
tenant beta status = OFFBOARDING / SUSPENDED / DELETED
```

Cần thiết kế các bước:

1. Ngăn token issuance/refresh mới theo policy.
2. Thu hồi AT/RT/active grants của tenant theo AS capability.
3. Phát trusted tenant-wide revoke/epoch advance nếu hệ thống có cơ chế này.
4. Invalidate positive caches tại tất cả RS/gateway.
5. Đảm bảo domain APIs check tenant active state.
6. Ngừng background jobs/service credentials của Beta.
7. Xử lý retention/backups/audit theo compliance.
8. Rotate/destroy keys theo lifecycle được phê duyệt.
9. Xác minh Beta không truy cập được sau offboarding.
10. Không tác động Alpha/Gamma ngoài phạm vi.

**Xóa tenant database** mà không revoke tokens có thể khiến một RS sử dụng cached metadata cho đến TTL, nên domain tenant status gate vẫn quan trọng.

### 23.1. Không dùng cache TTL dài để “đợi tự hết”

Nếu security contract nói tenant suspended ngay, positive TTL 30 phút có thể vi phạm. Có thể cần tenant status fence/global epoch lookup và event invalidation như với token revoke.

### 23.2. Credential reuse sau xóa tenant

Nếu một tenant slug/ID có thể được tái sử dụng cho customer mới, token/cache marker cũ có thể bị hiểu nhầm. Nên dùng **immutable tenant ID không tái sử dụng**, version/namespace rõ ràng và tenant activation generation.

## 24. Multi-tenant audit và observability

Monitoring cần thấy:

| Metric / event | Mục đích | An toàn dữ liệu |
| --- | --- | --- |
| `introspection_requests_total` | Số calls theo issuer/tenant tier | Không chứa token |
| `introspection_active_false_total` | Invalid token attempts | Không xem như AS outage |
| `introspection_as_caller_auth_failures` | Credential mismatch/rotation | Không log secret |
| `tenant_routing_failed_total` | Unknown/ambiguous tenant | Không leak endpoint secrets |
| `tenant_mismatch_denied_total` | Token tenant ≠ requested tenant | Bảo vệ tenant names theo policy |
| `audience_mismatch_denied_total` | Wrong resource token | Không ghi toàn bộ claims |
| `token_cache_cross_tenant_guard_total` | Positive cache rejected by context | Không dùng raw token labels |
| `token_cache_hit_ratio` | Cache efficiency | Theo tier/region, tránh per-token cardinality |
| `tenant_quota_rejected_total` | Noisy-neighbor protection | Attribution từ trusted context |
| `revocation_event_lag_seconds` | Consumer freshness theo issuer/tenant partition | Không chứa token |
| `revoke_to_deny_seconds` | Security correctness | Synthetic probes/secure IDs |
| `kms_errors_total` | Tenant key access issues | Redact key material |
| `tenant_migration_security_fence_total` | Registry epoch/migration gating | Audit privileged transition |

### 24.1. Log ví dụ (synthetic)

```json
{
  "operation": "oauth.introspection",
  "issuerAlias": "auth-primary",
  "tenantAlias": "alpha",
  "resourceAlias": "orders",
  "callerAlias": "orders-rs-alpha",
  "result": "TENANT_MATCH",
  "cache": "MISS",
  "latencyMs": 42,
  "traceId": "synthetic-trace-42",
  "rawAccessToken": "REDACTED",
  "clientSecret": "REDACTED"
}
```

Tenant alias có thể là PII/business-sensitive khi logs được chia sẻ; phân quyền log, retention và export theo tenancy policy. Không lưu subject email, token hoặc bearer-secret trong metrics labels.

### 24.2. Audit những thao tác nhạy cảm

- Cấu hình issuer/tenant mapping.
- Thay đổi AS caller permissions.
- Token store DB shard assignment.
- Token lookup HMAC key rotation.
- Per-tenant KMS key policy/rotation.
- Bulk revocation/grant epoch.
- Tenant suspension/activation/offboarding.
- Cross-tenant admin introspection.
- Tenant migration và backup restore.
- Redis deny marker deletion.
- Event consumer offset reset.
- Break-glass emergency access.

Một audit event phải có actor identity, scope, reason/reference và kết quả, nhưng không chứa raw credential. Với global tenant admin, có thể yêu cầu dual control theo policy.

## 25. Phân biệt lỗi vận hành với token bị revoke

| Kết quả | Diễn giải | Phản ứng |
| --- | --- | --- |
| AS HTTP 200 `active:true` và tenant đúng | Token có thể qua bước tenant auth | Tiếp tục aud/scope/domain checks |
| AS HTTP 200 `active:false` | Token không active hoặc không visible theo AS policy | Deny, không retry để tìm AS trả active |
| AS HTTP 200 active true nhưng wrong tenant | Cross-tenant mismatch | Deny, alert nếu bất thường |
| AS HTTP 200 active true nhưng wrong audience | Token dành cho RS khác | Deny |
| AS HTTP 401 | RS caller secret bị từ chối | Fail closed, vận hành sửa credential |
| AS HTTP 403 | RS caller thiếu quyền introspect | Fail closed, sửa authz policy |
| AS HTTP 429 | Quota/rate limit | Bounded backoff theo deadline |
| AS HTTP 503/timeout | AS dependency unavailable | Không ALLOW nếu không có fresh verified cache |
| Tenant registry unavailable | Không chọn issuer/trust context | Fail closed |
| Tenant DB permission denied | RLS/DB role vấn đề | Không fallback global admin |
| Redis cache unavailable | Không biết cached state/deny | Online authoritative check hoặc fail closed |
| KMS tenant key denied/unavailable | Không thể tra state an toàn | Không skip decryption/tenant gate |
| Tenant suspended | Business security state | Deny theo tenant status policy |
| Revoke event lag/gap | Positive cache không chắc đủ mới | Bypass/revalidate/fail closed |

### 25.1. HTTP status ở Resource Server

- Token inactive: thường `401 invalid_token` theo Bearer semantics.
- Token active nhưng thiếu scope: thường `403 insufficient_scope`.
- Token active sai tenant: có thể trả 403 hoặc policy xử lý tránh enumeration; **không tiết lộ “token của Alpha” cho client Beta**.
- AS/registry/secret store lỗi: không được cấp principal; có thể dùng `503` với custom exception handling đã kiểm thử.
- Unknown tenant route: thường 404/400/403 tùy API design; quan trọng là fail closed và không trả internal topology.

Không khẳng định một custom `RuntimeException` sẽ tự map đúng 503 trong Spring Security; cần integration tests.

## 26. Threat scenarios và cách phòng thủ

### 26.1. Cross-tenant cache poisoning

Attacker khiến RS lưu metadata của token Alpha dưới key Beta bằng cách gửi request với `tenant_id=beta` rồi hệ thống dùng key từ header trước introspection. Sau đó một request Beta hit cache Alpha và nhận scope.

Phòng thủ:

- Cache key từ trusted context, không chỉ client hint.
- Cache value chứa verified tenant và issuer.
- Lookup kiểm tra tenant ở read path.
- Write chỉ sau introspection metadata match.
- Test request A/B song song với cùng token.

### 26.2. Confused deputy với introspection client

Orders-Beta có credential AS có thể introspect mọi tenants, nên attacker điều khiển nó truy vấn token Alpha và nhận metadata. Cách khắc phục:

- AS caller tenant/resource permissions tối thiểu.
- RS kiểm tra tenant/request match.
- Redact metadata của tenant khác.
- Audit cross-tenant caller access.

### 26.3. SQL tenant context leak qua connection pool

Transaction A set tenant Alpha. Exception xảy ra, context session không reset. Transaction B dùng cùng connection và đọc Alpha token rows.

Cách khắc phục:

- Transaction-local `set_config(..., true)`.
- Explicit tenant predicates.
- RLS.
- Connection pool reuse tests.
- Role separation và SQL injection hardening.

### 26.4. Redis `KEYS *` / wildcard delete

Tenant admin thao tác `DEL oauth:pos:*` trên shared Redis ảnh hưởng mọi tenants. Cách khắc phục: không cho tenant-facing code thực thi wildcard deletes hoặc Redis admin ops, có scoped operations, ACLs và separate clusters nếu cần.

### 26.5. Bulk revoke giả

Attacker gửi event `TENANT_SUSPENDED tenant=beta` tới broker không auth, khiến Beta bị deny. Cần authenticated producer, event authorization, issuer/tenant scope, version, idempotency và protected control plane.

### 26.6. Token spraying / quota hijack

Attacker tạo invalid tokens nhưng tự khai `X-Tenant-Id=alpha` để chuyển chi phí sang Alpha. Rate limiting cần nguồn attribution tin cậy, thêm anonymous/IP/edge quota trước authentication, và per-trust-context AS call budgets. Không chấp nhận user-supplied tenant ID là duy nhất để tính quota.

### 26.7. Token exchange confused deputy

Orders service dùng quyền client credentials toàn cầu để đổi token Alpha thành token Billing-Beta mà không có user/tenant grant. Cần AS resource/tenant policy rõ, transaction-level authorization, audience-scoped tokens, và audit delegation chain.

### 26.8. Region restore làm token revoked sống lại

Tenant Alpha được restore từ backup trước revoke; AS replica mới thấy token active trong khi event consumer đã xử lý revocation. Cần replay authoritative revoke events/epoch, deny markers và một migration/failover fence trước khi cho traffic.

### 26.9. Log và analytics cross-tenant disclosure

Một support dashboard có thể hiển thị introspection metadata của Beta cho analyst Alpha qua shared logs. Không log raw token, minimize metadata, tenant-aware log access policies và phân vùng/trust level khi cần.

## 27. Ma trận kiểm thử cô lập token store

Các test phải bao phủ **AS token store**, **RS authentication/cache**, **domain authorization**, **revocation**, **multi-region** và **vận hành**.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 01 | Token Alpha introspect bằng caller Alpha | Metadata trong đúng contract |
| 02 | Token Alpha introspect bằng caller Beta không có quyền | Không lộ metadata Alpha |
| 03 | Token Alpha gọi Orders Alpha | Pass auth nếu aud/scope/exp đúng |
| 04 | Token Alpha gọi Orders Beta | Deny tenant mismatch |
| 05 | Token Alpha gọi Billing Alpha nhưng aud Orders | Deny wrong audience |
| 06 | Token Alpha có `orders.read`, request cần `orders.write` | Deny missing scope |
| 07 | `orders.readall` so với `orders.read` | Exact-match deny |
| 08 | AS trả HTTP 200 `active:false` | Deny |
| 09 | AS trả `active:"true"` string | Reject invalid schema |
| 10 | AS trả `tenant_id` number sai contract | Reject |
| 11 | AS không có tenant metadata khi contract bắt buộc | Fail closed |
| 12 | AS trả contradictory `tenant` và `tenant_id` | Reject/contract test |
| 13 | Token đúng tenant nhưng exp quá hạn | Deny |
| 14 | Token có `exp` milliseconds nhầm seconds | Strict schema test |
| 15 | Token chỉ có RT nhưng được trình như Bearer AT | Reject token type |
| 16 | `token_type_hint=access_token` nhưng thực tế RT | Hint không cấp quyền |
| 17 | Opaque token prefix bị sửa thành Beta | Không tự cấp Beta rights |
| 18 | X-Tenant-Id do client gửi Beta | Không tin làm authority |
| 19 | X-Introspection-Url do client gửi malicious host | SSRF guard |
| 20 | Unknown tenant host/route | Fail closed, no global fallback |
| 21 | Host header spoofed | Trusted ingress/route validation |
| 22 | X-Forwarded-Host spoofed | Header trust boundary |
| 23 | AS-A token gửi AS-B bằng fallback iteration | Không spray token |
| 24 | Two issuers issue same token string | Cache/lookup namespaces riêng |
| 25 | Two tenants have same `sub` | User principal không mix |
| 26 | Two tenants same `client_id` | Client registration isolation |
| 27 | DB query thiếu tenant predicate | RLS/validation chặn |
| 28 | RLS tenant context không set | Query deny/no rows |
| 29 | RLS context alpha query Beta rows | No cross-tenant results |
| 30 | Connection reused Alpha rồi Beta | No leaked session context |
| 31 | Transaction rollback sau set_config | Tenant context reset |
| 32 | App DB role có BYPASSRLS | Security config test chặn |
| 33 | SQL injection cố thay app.tenant_id | Prevention/role separation |
| 34 | Admin query không audit | Privileged access policy chặn |
| 35 | Token store lookup key chỉ là digest | Composite issuer/tenant key required |
| 36 | Token_ref trùng giữa tenants | Scoped uniqueness/correlation |
| 37 | Global token locator tìm row Alpha từ Beta caller | Caller policy không lộ Alpha |
| 38 | Missing per-tenant HMAC lookup key | Fail closed, no plaintext fallback |
| 39 | Key rotation v2→v3 | Old tokens theo policy, no cross-tenant |
| 40 | HMAC key dùng lại làm DEK | Security design check chặn |
| 41 | Tenant Alpha KMS key decrypt Beta data | KMS policy deny |
| 42 | KMS unavailable | Không bypass encryption |
| 43 | AS stores raw AT in logs | Redaction test chặn |
| 44 | Token raw trong Redis cache key | Security review chặn |
| 45 | Positive cache key chỉ theo token string | Test phát hiện cross-context reuse |
| 46 | Positive cache value thiếu verified tenant | Read-path validation chặn |
| 47 | Candidate tenant Beta, AS metadata Alpha | Deny, không write Beta cache |
| 48 | Same token string ở Alpha/Beta shards | Không collision |
| 49 | Multi-audience token | Resource-scoped authorization |
| 50 | Cache TTL vượt `exp` | Cap/deny |
| 51 | Cache sliding TTL trên mỗi hit | Test chặn indefinite allow |
| 52 | AS thiếu `exp` | Bounded TTL hoặc no cache |
| 53 | Tenant Beta cache hit khi Alpha caller không được phép | Caller-context isolation |
| 54 | AS HTTP 401 caller credential sai | Không coi token revoked |
| 55 | AS HTTP 503 + expired cache | Fail closed |
| 56 | AS HTTP 429 rate limit | Bounded backoff/deadline |
| 57 | Invalid token spraying từ Gamma | Gamma không làm cạn Alpha/Beta budgets |
| 58 | Unknown tenant attempts tăng | Edge anonymous quota/reject |
| 59 | Circuit breaker count `active:false` như outage | Test phát hiện classifier sai |
| 60 | L1 Alpha principal stored in Beta namespace | Cross-tenant guard deny |
| 61 | Redis ACL của Alpha đọc Beta namespace | ACL deny |
| 62 | Redis wildcard delete của tenant admin | Không có quyền |
| 63 | Redis LRU xóa deny marker | Durable deny safety test |
| 64 | Revoke Alpha T | Only intended token(s) become inactive |
| 65 | Revoke Alpha tokenRef collides Beta | Không revoke Beta |
| 66 | Revocation event forged Beta | Consumer rejects |
| 67 | Revocation event v42 rồi delayed v41 | v42 wins |
| 68 | Old active response tới sau Alpha revoke | No resurrection |
| 69 | Event tới trước token-ref mapping | Tombstone/fencing wins |
| 70 | Tenant-wide revoke epoch Alpha | Không ảnh hưởng Beta |
| 71 | RT revoked nhưng AT vẫn active theo AS policy | Không suy mọi AT revoked |
| 72 | Refresh race mint AT sau logout | Family policy test |
| 73 | DPoP-bound token thiếu proof | Deny dù cache active |
| 74 | DPoP `jti` replay | Deny |
| 75 | mTLS-bound token wrong cert | Deny |
| 76 | Tenant Alpha subject có membership Beta hợp lệ | Explicit multi-tenant grant check |
| 77 | Tenant Alpha scope đúng nhưng order của Beta | Domain object authorization deny |
| 78 | Tenant membership vừa bị revoke | Domain policy deny |
| 79 | Global `ROLE_ADMIN` vô tình áp mọi tenants | Tenant-scoped role test |
| 80 | Internal worker service account gọi cross tenant | Explicit delegation policy |
| 81 | Token exchange tạo downstream Billing token | Correct aud + tenant binding |
| 82 | Shared AS response chứa PII tenants khác | Data minimization test |
| 83 | Introspection timing tiết lộ token exists | Evaluate enumeration risk |
| 84 | Auth error nêu “Token belongs to Alpha” cho Beta caller | Redaction/no disclosure |
| 85 | Tenant migration chuyển DB shard | Registry version, no stale fallback |
| 86 | Migration rollback đưa lại revoked token | Reconciliation/fence |
| 87 | Cross-region restore từ backup cũ | Replay revoke/security epoch |
| 88 | Tenant ID reused cho customer mới | Immutable ID/generation guard |
| 89 | Tenant offboarding chỉ xóa DB | Token caches/AS state still denied |
| 90 | Tenant suspension trong shared RS | Domain tenant status gate deny |
| 91 | Browser BFF logout chỉ xóa cookie | AT revocation policy kiểm tra |
| 92 | AS caller secret rotation một tenant thất bại | Không ảnh hưởng tenant khác ngoài shared dependency |
| 93 | Broker consumer lag ở Beta | Beta cache degraded policy |
| 94 | Redis replica stale deny state | Consistency policy fail closed |
| 95 | Shared AS outage | Không fail open cho tất cả tenants |
| 96 | Rate limit attribution dựa X-Tenant-Id giả | Security test chặn |
| 97 | SQL export không filter tenant | Export authorization/data scope |
| 98 | Tenant Alpha support operator xem Beta audit | Access control deny |
| 99 | Cache fingerprint key leak | Rotate/flush theo tenant/issuer |
| 100 | End-to-end synthetic replay token Alpha ở Beta | Deny ổn định trên mọi region |

**Đặc biệt kiểm thử các kết quả âm**: chỉ có `active:true` không đủ; phải thử wrong tenant, wrong issuer, wrong resource, wrong scope, expired, revoked, forged headers, cross-tenant cache hit và AS caller auth failures. Dùng synthetic tokens/fixtures, không dùng production bearer tokens trong public test tools.

## 28. Kiểm thử chi tiết với request và introspection mock

### 28.1. Đường hợp lệ Alpha

```http
GET /tenants/alpha/orders/ord-a-1 HTTP/1.1
Authorization: Bearer opq_synthetic_alpha_T
```

AS mock trả:

```json
{
  "active": true,
  "tenant_id": "alpha",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "sub": "usr-42",
  "exp": 1893456000
}
```

Dùng fake `Clock` phù hợp với `exp` fixture. Khi order thuộc Alpha và principal có quyền, expected 200.

### 28.2. Token Alpha truy cập Beta

Cùng Bearer nhưng path đổi:

```http
GET /tenants/beta/orders/ord-b-2 HTTP/1.1
Authorization: Bearer opq_synthetic_alpha_T
```

Expected: **DENY**, dù `active:true` và scope đúng. Test không được phụ thuộc message tiết lộ tenant Alpha.

### 28.3. Cross-tenant cache collision

```text
1. Warm positive cache for T_alpha, tenant Alpha.
2. Send request for Beta using T_alpha.
3. Force same raw token string/collision in fake AS test partition.
4. Assert Beta never receives Alpha cached principal.
5. Assert no Beta positive entry is written.
```

### 28.4. AS caller isolation

```text
Given:
  orders-rs-alpha credential only allows Alpha.
When:
  caller introspects Beta token.
Then:
  no sensitive Beta metadata is returned.
  no active Beta principal reaches Alpha RS.
```

Đây là kiểm thử **AS boundary**, không chỉ Spring Security filter chain.

### 28.5. RLS connection pooling

```text
1. Open transaction for Alpha with trusted context.
2. Query token_records and verify Alpha rows only.
3. Commit and return connection to pool.
4. Reuse same connection for Beta.
5. Verify Beta rows only, never Alpha.
6. Repeat after exception, rollback, timeout.
```

### 28.6. Revocation race

```text
A: Begin introspection T_alpha; AS prepares active=true.
B: AS commits revoke(T_alpha); event adds deny marker.
A: Delayed active response arrives.
Expected: atomic positive write fails; T_alpha remains denied.

Also:
  T_beta (different tenant, same token_ref in test)
  must remain unaffected.
```

### 28.7. Concurrent tenant requests

Chạy Alpha/Beta requests đồng thời với fake AS responses xen kẽ. Nếu một singleton lưu mutable `currentTenant` và bị race, test sẽ phát hiện principal của A được dùng cho B. Use immutable context and prebuilt managers.

### 28.8. Migration/failover

Trong tenant migration, cho old shard active, new shard revoked để thử split-brain. RS/AS phải theo authoritative migration epoch và **không dùng fallback old shard** để phục hồi quyền token đã revoke.

## 29. Runbook khi xảy ra nghi vấn cross-tenant token leak

Dấu hiệu:

- User Alpha truy cập được object Beta.
- AS logs cho thấy caller Alpha introspect token Beta.
- Redis cache entry key Beta chứa `sub` Alpha.
- Không rõ request có đi qua trusted tenant resolver hay không.
- Hệ thống trả tenant metadata khác nhau theo cache hit/miss.
- KMS/DB role có quyền rộng bất ngờ.

Các bước xử lý:

1. **Khoanh vùng** route/tenant/issuer/token instance chịu ảnh hưởng.
2. **Chặn đường khai thác** bằng deny route hoặc tenant-specific fail closed; không bật `permitAll`.
3. **Revoke tokens có nguy cơ lộ** tại AS theo phạm vi được xác định; cân nhắc grants/families nếu cần.
4. **Invalidate related caches** ở gateway, RS L1/L2, shared Redis và stale AS response paths.
5. **Đảm bảo không revive** token đã revoke do in-flight responses.
6. **Rà soát AS introspection caller permissions** và tenant registry mapping.
7. **Kiểm tra RLS/DB roles**: tenant predicates, pooled connection context và privileged bypass.
8. **Kiểm tra Redis keys/ACLs và cache key generator**.
9. **Kiểm tra event fanout/consumer offsets**: tenant scope và partition lag.
10. **Kiểm tra log/traces** để xác định có lộ raw token, Basic secret hoặc PII không.
11. **Rotate compromised secrets** theo loại: RS caller, HMAC lookup, KMS, OAuth client; không rotate bừa keys không liên quan.
12. **Khôi phục tenant isolation** bằng các negative integration tests.
13. **Đánh giá dữ liệu đã bị đọc/ghi**, domain ACL và audit evidence theo incident process.
14. **Làm root-cause review** và bổ sung fail-closed guard trước cache/DB.
15. **Xác minh tất cả regions/deployments** đã nhận fix và không có stale config.
16. **Theo dõi tái phát** bằng tenant mismatch/cross-tenant metrics, không log raw bearer token.

### 29.1. Khi token của Alpha dùng được tại Beta

Ưu tiên kiểm tra:

```text
A. Is route tenant correctly resolved?
B. Does AS response contain trusted tenant metadata?
C. Did RS compare exact tenant before creating Authentication?
D. Did cache lookup use issuer/resource/tenant context?
E. Was wrong principal reused from another tenant?
F. Did domain DB query omit tenant predicate?
G. Is there an alternate auth path bypassing the filter?
```

Không chỉ sửa một `WHERE tenant_id` ở domain query nếu cache đã mix principals: phải sửa mọi trust boundary bị lỗi.

### 29.2. Khi một tenant khiến AS chung quá tải

- Áp anonymous/edge rate limit trước introspection.
- Giới hạn AS call concurrency per tenant/caller/issuer.
- Kiểm tra token spraying và negative-cache cardinality.
- Cấu hình retry budget và breaker đúng.
- Nếu cần, di chuyển tenant lớn sang dedicated tier có registry/migration epoch.
- Đừng dừng toàn bộ tenants nếu có scoped containment được bảo vệ.

### 29.3. Khi tenant route/KMS registry lỗi

Không fallback sang default global tenant hoặc default secret. Request không xác minh được tenant nên fail closed, có thể trả dependency error theo API policy. Restore trusted registry từ nguồn được quản trị và test no cross-tenant access.

### 29.4. Khi tenant sắp bị offboard

Đảm bảo AS ngừng cấp và refresh token, revoke theo grant/session scope, phát event invalidation, chặn domain APIs, khóa service accounts và kiểm tra data/secret retention. Xác minh tokens cũ không sống lại sau region failover.

## 30. Thực hành xây dựng cô lập token store

### Bài 1 — Định danh trust context

Vẽ sơ đồ AS/RS, liệt kê tenant/issuer/resource/caller/subject. Đánh dấu nơi nào có dữ liệu trusted và nơi nào chỉ có client hint.

### Bài 2 — Token store schema

Tạo bảng `token_records` với composite `issuer_id,tenant_id,token_lookup`. Viết SQL lookup/update revoke có tenant predicate; test cố tình bỏ predicate để đánh giá RLS.

### Bài 3 — RLS transaction isolation

Dùng transaction-local `set_config`, app DB role least privilege và connection pool test Alpha→Beta→Alpha. Verify missing tenant context deny.

### Bài 4 — Token locator

Mô phỏng shared AS với globally keyed token locator; lookup tenant từ opaque T nhưng chỉ trả chi tiết nếu AS caller được phép. Không dùng untrusted prefix làm xác thực.

### Bài 5 — Introspection caller policy

Tạo callers `orders-rs-alpha` và `orders-rs-beta` với permissions riêng. Test caller Alpha không nhận metadata của Beta token.

### Bài 6 — Resource audience

Tạo token Alpha có `aud=Orders`; gọi Billing Alpha và kiểm tra deny, dù tenant đúng.

### Bài 7 — Tenant-bound Spring introspector

Dùng `TenantBoundOpaqueTokenIntrospector` và AS mock, kiểm tra mismatch tenant và audience. Gắn vào `SecurityFilterChain`, kiểm tra `SCOPE_orders.read`.

### Bài 8 — Cache namespacing

Cache cùng token string synthetic trong hai issuer/tenant contexts. Verify không có cache hit cross-context; kiểm tra TTL và HMAC fingerprint.

### Bài 9 — Revoke + event

AS revoke Alpha token, consumer xử lý `issuer+tenant+token_ref` và ghi deny marker. Beta token có same tokenRef synthetic phải không bị ảnh hưởng.

### Bài 10 — Race late response

Giữ `active:true` response sau khi AS đã revoke, rồi release. Cache write phải bị deny-wins chặn.

### Bài 11 — Noisy neighbor

Gamma gửi synthetic invalid token burst trong staging. Verify quota/bulkhead ngăn làm AS Alpha/Beta timeout, và không fail open.

### Bài 12 — KMS policy

Kiểm tra AS Alpha có thể decrypt Alpha metadata nhưng không được gọi KMS key Beta khi không có quyền.

### Bài 13 — Tenant migration

Chuyển Alpha từ shared DB sang dedicated DB với migration generation, kiểm tra token revoked không active lại sau rollback/restore.

### Bài 14 — Domain BOLA

Token Alpha đúng scope nhưng order Beta; repository và domain ACL phải từ chối ngay cả khi authentication đã thành công.

### Bài 15 — Observability và runbook

Báo cáo tenant-mismatch denials, AS caller violations, cache cross-tenant guard, revoke-to-deny và migration events. Đảm bảo log không có raw Bearer, Basic secret hoặc customer PII vượt quyền.

## 31. Checklist production

1. **Tenant là security boundary** được định nghĩa rõ.
2. Tách tenant, issuer, resource, OAuth client, subject và token instance.
3. Không suy tenant từ opaque token prefix chưa xác minh.
4. Không dùng `X-Tenant-Id` chưa xác thực làm authorization.
5. Có trusted issuer/tenant route registry; không SSRF qua AS URI.
6. Không gửi Bearer token tới mọi issuers để tìm token.
7. AS có token identity và tenant binding authoritative.
8. DB token store có composite issuer+tenant+token key.
9. Mọi query/update/delete revoke có tenant scope.
10. Dùng RLS/DB roles phù hợp risk model.
11. Đừng coi custom PostgreSQL GUC là không thể giả mạo.
12. Set tenant context trong transaction và test pool reuse.
13. Runtime app role không có BYPASSRLS/superuser.
14. Admin/batch cross-tenant operations có role/audit riêng.
15. Không dùng tenant null = all tenants trong auth path.
16. Token lookup bằng secret-keyed digest hoặc giải pháp bảo vệ phù hợp.
17. AS phải giải quyết routing trước khi dùng tenant-scoped HMAC.
18. Không brute-force introspect token qua nhiều AS.
19. KMS/DEK và lookup HMAC keys có scope/rotation riêng.
20. Không reuse OAuth client secret làm data encryption key.
21. Tenant-specific introspection caller permissions nếu AS hỗ trợ.
22. Caller tenant A không nhận PII/token state của B ngoài policy.
23. Kiểm tra `active` boolean và token type thật.
24. Kiểm tra audience exact đúng resource.
25. Kiểm tra scope exact, không substring/prefix matching.
26. Kiểm tra trusted tenant metadata/grants.
27. `exp` optional theo RFC 7662; policy phải rõ.
28. Domain object/tenant ACL vẫn độc lập với token authentication.
29. Tránh global `ROLE_ADMIN` không tenant scope.
30. Cache positive key gắn issuer/tenant/resource/caller + token HMAC.
31. Không log/store raw bearer token trong cache diagnostics.
32. Positive TTL không vượt `exp`, không sliding vô hạn.
33. Negative-cache và AS errors có policy riêng.
34. Redis prefixes không thay ACL/cluster isolation.
35. Deny marker không bị LRU/replication làm mất không kiểm soát.
36. Revoke event có issuer+tenant+token reference+version.
37. Trusted producer/consumer authentication và idempotency.
38. Deny-wins atomic với in-flight introspection.
39. Marker lifetime phù hợp token validity/AS finality.
40. Tenant-wide revoke phải có scope/approval/audit.
41. Refresh token revoke không tự là AT revoke nếu AS không bảo đảm.
42. WebFlux không dùng ThreadLocal tenant context sai ngữ cảnh.
43. WebFlux không `block()` trên event loop.
44. Không dùng mutable singleton `currentTenant`.
45. Không auto-fallback unknown tenant sang admin/default issuer.
46. Có quota/bulkhead/fairness hạn noisy-neighbor.
47. Retry chỉ lỗi transient, bounded; không retry token inactive.
48. Có incident runbook cross-tenant leak.
49. Tenant migration/backup có security epoch/registry fencing.
50. Tenant offboarding bao gồm AT/RT/caches/grants/service accounts.
51. Testing gồm SQL/RLS, AS policy, HTTP cache, domain BOLA.
52. Testing đa replica/region và late response revoke race.
53. Không log PII/Basic secrets/raw tokens vào tracing/metrics.
54. Giám sát tenant mismatch/issuer mismatch và cross-tenant cache hits.
55. Có checklist revalidation sau framework/AS version upgrade.
56. Không coi metadata `tenant_id` là RFC 7662 bắt buộc.
57. Sender-constrained DPoP/mTLS tokens phải verify proof trên request.
58. AS outage/registry outage không thành allow mặc định.
59. Tách positive cache freshness và deny marker durability.
60. Báo cáo security isolation từ test thực, không chỉ code review.

**Kết luận:** **Cô lập token store** trong hệ thống **OAuth 2.0 opaque token multi-tenant** không được giải quyết chỉ bằng việc thêm `tenant_id` vào bảng. Một kiến trúc an toàn phải có **AS token identity và storage partition rõ ràng, DB-level least privilege/RLS khi phù hợp, protected token lookup, tenant-aware introspection caller authorization, trusted tenant routing, exact audience/scope/expiry checks và domain object authorization**. RS cache phải tách **issuer/tenant/resource/caller/token instance**, còn revocation phải dùng **trusted tenant-scoped events, deny-wins và reconciliation**. Khi thiếu bằng chứng tin cậy về tenant hoặc token, phải **fail closed**. Tiêu chí hoàn thành là **không có đường truy cập nào cho phép token/metadata của tenant Alpha được dùng để đọc, ghi hay cấp quyền trong Beta**, kể cả lúc cache hit, AS outage, token revoke, migration và multi-region failover.

### Tài liệu tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** roles, grants, client authentication và scopes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer token handling và error semantics.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoke AT/RT theo AS policy.
- **RFC 7662 — OAuth 2.0 Token Introspection:** protected endpoint, `active`, `scope`, `aud`, `exp`.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegation/downstream token exchange.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience isolation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof/key binding và replay prevention.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth hardening và token leakage prevention.
- **RFC 9701 — OAuth 2.0 Token Introspection with JWT Response:** signed introspection response profile khi AS hỗ trợ.
- **Spring Security Reference — OAuth 2.0 Resource Server / Opaque Tokens:** `OpaqueTokenIntrospector`, principal và authorities.
- **Spring Security Reference — Multitenancy:** tenant/issuer resolution và `AuthenticationManagerResolver` patterns.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** `ReactiveOpaqueTokenIntrospector` và WebFlux.
- **PostgreSQL documentation — Row Security Policies:** `ENABLE/FORCE ROW LEVEL SECURITY`, `BYPASSRLS` và role behavior.
- **PostgreSQL documentation — Configuration / Functions:** `set_config`, transaction-local settings và connection pools.
- **Redis documentation — ACL, scripting and eviction policies:** cache isolation/atomicity và deny marker risks.
- **Apache Kafka documentation — Consumer groups, offsets and delivery semantics:** trusted revocation fan-out/replay.
- **OWASP API Security Top 10:** Broken Object Level Authorization (BOLA), broken authentication và resource consumption.
- **OWASP Logging Cheat Sheet:** không rò raw tokens, secrets và tenant-sensitive data trong logs/traces.
- **OWASP Secrets Management Cheat Sheet:** tenant KMS/HMAC/AS caller credentials lifecycle.
