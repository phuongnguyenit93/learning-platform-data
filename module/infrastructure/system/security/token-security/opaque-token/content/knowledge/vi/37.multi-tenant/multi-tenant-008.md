# Cô lập cache trong hệ thống multi-tenant sử dụng opaque access token

> **Chương:** Multi-tenant  
> **Bài học:** Cô lập cache  
> **Bối cảnh:** OAuth 2.0 opaque access token; Resource Server (RS) xác minh bằng RFC 7662 Token Introspection; Spring Security; nhiều tenant, issuer, Resource Server và cache Caffeine/Redis.  
> **Mục tiêu:** Hiểu vì sao cache theo token hoặc theo URL đơn giản có thể gây nhầm danh tính và quyền xuyên tenant; xây khóa cache dựa trên trust context đã xác minh; phân biệt cache token, membership, quyết định quyền và response; lựa chọn TTL, invalidation, concurrency, data residency và cách kiểm thử.

## 1. Cô lập cache là gì?

**Cô lập cache (cache isolation)** bảo đảm thông tin được lưu từ một ngữ cảnh bảo mật không bị đọc, áp dụng hoặc diễn giải ở một ngữ cảnh khác khi hai ngữ cảnh **không được chứng minh tương đương**.

Ví dụ Orders API phục vụ:

```text
tenant-A = Công ty Alpha
tenant-B = Công ty Beta
tenant-C = Công ty Gamma
```

Nếu Resource Server lưu kết quả introspection, một bug cache có thể xảy ra:

```text
T0  Opaque token T được introspect trong tenant-A.
    Cache lưu active=true, sub=alice, tenant_id=tenant-A.

T1  Client gọi API cho tenant-B bằng cùng T.
    Cache key chỉ dựa vào token T.

T2  Cache trả entry tenant-A trong ngữ cảnh tenant-B.
    Nếu ứng dụng bỏ kiểm tenant membership/owner, dữ liệu rò chéo tenant.
```

Một khóa cache có `tenantId` chưa đủ sửa lỗi nếu tenantId được lấy từ header/query do client tự khai. **Phải kiểm nguồn tin của tenant, cách AS xác minh token và quyền trên từng tài nguyên.**

## 2. Bốn loại cache tuyệt đối không được trộn khái niệm

| Loại | Cached value | Cơ sở quyền | Sai lầm |
| --- | --- | --- | --- |
| **Introspection cache** | `active`, `sub`, `scope`, `aud`, `exp` | AS xác minh token | Dùng projection của issuer/RS/tenant khác |
| **Principal/authority cache** | `OAuth2AuthenticatedPrincipal`, `SCOPE_...` | Spring Security mapping | Tái dùng authorities không đúng token/policy |
| **Membership/decision cache** | Alice là admin tenant A; `ALLOW delete order` | Membership/ACL/policy | Lấy quyền tenant A để làm việc ở B |
| **Business/HTTP response cache** | Danh sách đơn hàng, hóa đơn, tệp | Data visibility của caller | Trả body của Alice cho Bob hoặc tenant khác |

**`active:true` không phải một quyết định ALLOW toàn cục.** Token có thể vẫn hợp lệ trong khi quyền thành viên tenant đã bị thu hồi. HTTP response cache còn có thể tiết lộ dữ liệu ngay cả khi authentication layer đã đúng.

Mỗi cache cần document: **nguồn, khóa, namespace, thời hạn, cơ chế cập nhật, authorization binding, PII và data residency**.

## 3. Một lỗi rò dữ liệu thực tế

Request:

```http
GET /api/tenants/tenant-B/orders HTTP/1.1
Authorization: Bearer <opaque-access-token>
X-Tenant-Id: tenant-B
```

Code sai về ý nghĩa:

```java
String tenantId = request.getHeader("X-Tenant-Id");
String bearer = extractBearer(request);
OAuth2AuthenticatedPrincipal principal = cache.get(bearer);
return orderRepository.findAllByTenantId(tenantId);
```

Sai vì:

1. `X-Tenant-Id` chưa được xác thực; user có thể thay B thành A.
2. Cached principal có thể đến từ AS hoặc caller context khác.
3. Query chỉ giới hạn tenant, **không** giới hạn chủ thể/visibility nếu policy cần.
4. Không thấy kiểm scope/audience/owner hoặc trạng thái membership hiện tại.

Đổi key thành `tenantId + ":" + bearer` chỉ khiến attacker có một cache entry dưới tên tenant tự chọn. **Cache partition không thay được authorization.**

## 4. Sơ đồ luồng tin cậy

```mermaid
flowchart TD
    C[Client + token T + requested tenant] --> R[Resource Server]
    R --> CT[Trusted issuer / AS registration / RS caller]
    CT --> L1[L1 introspection cache đúng context]
    L1 -->|miss| L2[Shared L2 Redis cache đúng context]
    L2 -->|miss| AS[Authorization Server /introspect]
    AS --> L2
    L2 --> L1
    L1 --> P[Principal, token claims đã xác minh]
    P --> M[Kiểm tenant membership / tenant-bound token]
    M --> A[Kiểm scope / role / owner / ACL]
    A --> D[Tenant-scoped DB / response cache]
    D --> O[Permitted response]
    M -->|deny| X[DENY]
    A -->|deny| X
```

Khi cache hit, đường đi đến kiểm membership/ACL **vẫn phải xảy ra**. Một tập cache dùng cho authn và một tập cache dùng cho authz có thể có TTL khác nhau, vì thông tin thay đổi theo các nguồn khác nhau.

Đường xử lý batch, export, GraphQL, file download và background jobs cũng phải đi qua tenant boundary.

## 5. Requested tenant, token tenant, membership tenant, resource tenant

| Giá trị | Ví dụ | Nguồn đáng tin |
| --- | --- | --- |
| **Requested tenant** | `/tenants/tenant-B` | Chỉ là selector do client yêu cầu |
| **Token tenant** | `tenant_id=tenant-A` | Claim từ AS **đã xác minh**, tùy token profile |
| **Membership tenant** | Alice được quyền ở A và B | Membership service/entitlement store |
| **Resource tenant** | Order B-201 thuộc B | Database/owner mapping đáng tin |

Một điều kiện an toàn có dạng:

```text
Token usable for Orders?
  AND requested tenant allowed by token profile?
  AND subject has current membership/entitlement in requested tenant?
  AND action scope/role sufficient?
  AND resource belongs to requested tenant?
  AND subject allowed on this resource?
```

Không chấp nhận request chỉ vì `requestedTenant == tenantIdFromQuery`. Tenant selector **không** phải bằng chứng caller được phép.

## 6. Hai token profiles: tenant-bound và tenant-independent

**Mô hình A — Token bound với một tenant**

```json
{
  "active": true,
  "sub": "orders-user-42",
  "tenant_id": "tenant-A",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"]
}
```

Token T chỉ được dùng cho A. Nếu Alice cũng có membership B, **T không tự có quyền B**; cần grant/token phù hợp AS contract.

**Mô hình B — Token global**

```json
{
  "active": true,
  "sub": "global-user-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"]
}
```

AS không nói token thuộc tenant nào. RS kiểm membership/role của subject ở tenant được yêu cầu bằng nguồn authorization riêng, không tự bổ sung `tenant_id` từ header.

Hai mô hình có yêu cầu cache khác nhau. **Không mặc định mọi opaque token bắt buộc có `tenant_id`**, vì đây không phải field bắt buộc của RFC 7662.

## 7. Có bắt buộc tenant xuất hiện trong mọi introspection cache key?

**Không phải trong mọi trường hợp.** Câu trả lời phụ thuộc AS contract.

Nếu AS trả **cùng một token-state projection cho Orders RS** bất kể requested tenant, cache token state có thể dùng chung trong cùng issuer/RS caller. Nhưng membership, ACL, decision và response caches **phải** phân biệt tenant.

Nếu AS trả result phụ thuộc tenant-specific introspection caller, issuer, resource hoặc context, thì **introspection cache phải partition chính xác những chiều làm khác result**.

Ví dụ:

```text
Token cache:
  issuer | orders-rs | HMAC(T)
  (only if AS token metadata truly tenant-independent)

Membership cache:
  issuer | subjectRef | tenantId | entitlementVersion

Authorization decision:
  issuer | subjectRef | tenantId | action | resourceId | policyVersion

Response cache:
  tenantId | visibilityRef | requestPath | query | dataVersion
```

Không coi key ngắn là sai trong mọi thiết kế; sai là **dùng key thiếu chiều bảo mật theo hợp đồng thực tế**.

## 8. RFC 7662 cho phép AS trả projection khác theo protected resource

[RFC 7662 `2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2) cho phép Authorization Server phản hồi khác nhau khi những protected resources khác nhau introspect cùng một token.

```text
Orders introspection caller:
  T -> active=true
       scope=orders:read
       sub=orders-pairwise-7f1

Billing introspection caller:
  T -> active=false
```

Hoặc khi token có nhiều audiences:

```text
Orders:
  active=true, scope=orders:read, sub=orders-pairwise-7f1

Billing:
  active=true, scope=billing:invoice:read, sub=billing-pairwise-91b
```

Một shared Redis key chỉ `HMAC(T)` có thể đưa Billing nhìn Orders projection, gây token substitution, gán sai authorities và tiết lộ PII. Ngay cả trong cùng Orders API, tenant-specific AS registrations có thể được cấu hình trả projections khác nhau.

**Cache key phải phản ánh RS caller/issuer/tenant context khi AS response phụ thuộc những yếu tố đó.**

## 9. Vì sao `active:true` không cấp quyền trong mọi tenant?

AS trả:

```json
{
  "active": true,
  "sub": "user-42",
  "client_id": "storefront-web",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"]
}
```

Chưa có bằng chứng rằng user:

- Là member tenant-B.
- Có role admin hoặc được đọc dữ liệu của người khác.
- Được phép dùng endpoint bulk export.
- Còn membership hiện tại sau một quyết định disable.
- Là owner order B-201.
- Có delegated privilege nếu request được một service gửi thay.

**Một cache hit token hợp lệ chỉ là một tín hiệu authentication.** Quyết định authorization cần đúng subject/tenant/action/resource/policy ở thời điểm dùng.

## 10. Các chiều phải xét khi xây cache key

| Chiều | Có cần trong key không? |
| --- | --- |
| `issuerId`/AS trust domain | Có khi nhiều issuers/environments |
| `resourceServerId`/audience | Có khi AS projection/policy khác RS |
| `introspectionCallerId` | Có nếu AS ủy quyền và trả data theo caller |
| `tenantPartition` | Có nếu cache value/AS contract phụ thuộc tenant |
| `policyVersion`/claim mapping version | Có nếu thay cách diễn giải quyền |
| `tokenProfile` | Có nếu semantics token khác theo registration |
| `tokenFingerprint` | Cần phân biệt các tokens |
| `action`/`resourceId` | Dành cho **decision cache** |
| `subjectRef`/`visibility` | Dành cho membership/response cache |
| `region`/`residency` | Khi data location hoặc trust policy khác |
| `senderConstraintPolicy` | Khi cached state/requirements khác theo profile |

Đừng nhét mọi field vào mọi key mà không có ý nghĩa; hãy **xác định data lineage và policy equivalence**. Đặc biệt, `tenantPartition` phải là trusted context hoặc partition label có security contract, không được coi giá trị do client nhập là xác nhận quyền.

## 11. Mẫu scoped key cho introspection

```text
issuerId
  | resourceServerId
  | introspectionCallerId
  | tenantPartition (if applicable)
  | profileVersion / policyVersion
  | HMAC-SHA256(K_cache, rawAccessToken)
```

Ví dụ tenant-bound:

```text
prod | auth-1 | orders-rs | caller-tenant-A
     | tenant-A | v4 | hmac-index-T
```

Ví dụ tenant-independent đã được AS cam kết:

```text
prod | auth-1 | orders-rs | common-caller
     | tenant-independent | v4 | hmac-index-T
```

Kết quả thứ hai **không được dùng để bỏ qua membership check** với tenant-A/tenant-B. Một số metadata có thể đã được cache nhưng entitlement cho tenant vẫn biến thiên theo subject và thời gian.

## 12. Không lưu raw bearer token ở cache key

```text
BAD:
  cacheKey = "introspection:" + rawToken
  logger.info("Cache miss: {}", cacheKey)
```

Một bearer token bị lộ trong Redis backup, cache dump, log hoặc metric có thể bị sử dụng bởi kẻ giữ nó.

Dùng HMAC index:

```text
tokenIndex = HMAC-SHA256(K_cache, rawToken)
key = serverControlledNamespace + "|" + tokenIndex
```

HMAC giảm rủi ro lộ raw credential và tránh tạo một chuỗi token-derived public dùng để correlate mọi hệ thống. Nhưng:

- `K_cache` phải được giữ bí mật và rotate.
- Token fingerprint vẫn có thể liên kết request trong cache; không public nó.
- Không gắn fingerprint làm metric label.
- Cache value có thể chứa PII, cần ACL/encryption/retention riêng.
- Không dùng HMAC như bằng chứng token hợp lệ.
- Không gửi token index qua client rồi chấp nhận nó như Bearer token.

**Scoped key + HMAC không thay authorization.**

## 13. HMAC key rotation và cache invalidation

Khi xoay `K_cache_v1` sang `K_cache_v2`:

```text
HMAC(K_v1, T) != HMAC(K_v2, T)
```

Các entries v1 có thể thành cache miss trong version v2. Đó thường là hành vi an toàn, nhưng gây QPS tăng tới AS.

Yêu cầu:

1. Có key version trong namespace hoặc metadata cấu hình.
2. Thay key và invalidate/flush entries theo policy.
3. Không đọc raw tokens từ Redis để re-hash nếu không có nhu cầu/threat model.
4. Nếu dual-read tạm thời, **vẫn kiểm issuer/RS/tenant/policy**.
5. Không đặt TTL mới dài hơn entry cũ khi migrate.
6. Theo dõi cache miss surge, breaker/bulkhead/AS capacity.
7. Không log HMAC keys, raw tokens hoặc token fingerprints.

HMAC key compromise cần runbook riêng; không coi việc chỉ đổi cache prefix là đủ khắc phục credential leak ở nơi khác.

## 14. Java record cho scoped key

```java
import java.util.Objects;

record IntrospectionCacheKey(
    String issuerId,
    String resourceServerId,
    String introspectionCallerId,
    String tenantPartition,
    String policyVersion,
    String tokenHmacIndex
) {
    IntrospectionCacheKey {
        Objects.requireNonNull(issuerId);
        Objects.requireNonNull(resourceServerId);
        Objects.requireNonNull(introspectionCallerId);
        Objects.requireNonNull(tenantPartition);
        Objects.requireNonNull(policyVersion);
        Objects.requireNonNull(tokenHmacIndex);
    }
}
```

Đây là **data structure minh họa**; để production:

- Validate canonical nonblank values và bounded length.
- Không để `toString()` của record đi vào log chứa fingerprint/PII.
- HMAC đầu vào phải là **raw token đã lấy từ Bearer transport**, không là chuỗi token chưa giải mã qua form/query.
- `tenantPartition` đến từ trusted routing context, nếu dùng.
- Key chỉ phục vụ lookup, **không cấp quyền**.
- Có policy versioning/TTL/invalidation ngoài record.

Nếu một token cache thực sự tenant-independent, đặt sentinel `tenantPartition="tenant-independent"` theo contract, không tự gán tenant dựa theo request.

## 15. Requested tenant chỉ là selector

```http
GET /api/tenants/tenant-B/orders HTTP/1.1
Authorization: Bearer <opaque-T>
X-Tenant-Id: tenant-B
```

Người dùng có thể chủ động yêu cầu tenant B. Đó là tình huống hợp lệ trong UI multi-tenant, **nhưng selector chưa chứng minh họ thuộc B**.

Quy trình:

1. Parse tenant selector, giới hạn format và độ dài.
2. Authenticate T bằng AS/introspection context đáng tin.
3. Lấy subject/principal kind từ token đã xác minh.
4. Nếu token **tenant-bound A**, từ chối B.
5. Nếu token global, kiểm **membership hiện tại ở B** và scope/action.
6. Chỉ sau đó dùng B làm authorized tenant cho query/response cache.
7. Kiểm owner/ACL trên từng resource và output fields.

[OWASP Multi Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html) phân biệt tenant selection với tenant authorization: headers/params của client **không phải bằng chứng quyền**.

## 16. “Muốn cache theo tenant nhưng token chưa được xác thực” — giải vòng tròn

Một câu hỏi quan trọng:

```text
Raw T + requested tenant B.
RS muốn lookup cache riêng cho B.
Làm sao biết B là trusted tenant trước khi xác minh T?
```

Hai kiến trúc rõ ràng:

**A. Introspection tenant-independent:** dùng issuer/RS trust context để xác minh T. Sau đó kiểm membership/entitlement B riêng. Không cần tenant selector trong token-cache key nếu AS result không phụ thuộc tenant.

**B. AS/registration tenant-specific:** server có trusted mapping `tenant route → allowed AS endpoint/caller registration`. Routing chỉ để **chọn nơi xác minh T**. AS/RS **vẫn phải xác nhận T có quyền trong B**, không vì client gọi host B mà tự cho phép.

Đừng cho `X-Tenant-Id` tự biến thành một `verifiedTenantId`; cũng đừng cho `X-Issuer` tự quyết định HTTP introspection destination. Đây là nguyên nhân SSRF, rò bearer credential và cache poisoning.

## 17. Multi-issuer tenant routing

Một hệ thống có:

```text
tenant-A -> https://auth-a.example.com
tenant-B -> https://auth-b.example.com
tenant-C -> https://auth-c.example.com
```

Opaque token không có payload self-verifiable để RS tự giải mã issuer. Không tự tin token prefix hay `iss` do client gửi.

Policy:

- Trusted tenant routing dựa vào server-owned registration/hostname mapping.
- Introspection AS endpoint chỉ từ allowlist có TLS hostname/trust validation.
- Mỗi AS credential được quản lý/rotate riêng.
- AS nhận token phải kiểm token thuộc đúng issuer/tenant registration.
- Response cần đúng audience, scope và token profile.
- Cache partition theo issuer/AS registration.
- Không thử mọi AS cho tới khi nơi nào trả `active:true`.
- Fail closed nếu không xác định được trusted issuer.
- Test token tenant A đưa tới B không bị forward tới origin do attacker kiểm soát.

**Routing tới AS không phải cấp phép tenant.** Sau routing vẫn cần introspection và authorization.

## 18. Shared AS nhưng có caller-specific registrations

Cùng issuer:

```text
https://auth.example.com

orders-rs-tenant-A: introspection caller A
orders-rs-tenant-B: introspection caller B
```

AS có thể giới hạn metadata theo caller:

```text
Caller A, token T => active=true, tenant_id=tenant-A
Caller B, token T => active=false
```

Nếu shared cache key chỉ `issuer + HMAC(T)` thì caller B có thể lấy active response từ A.

Phải partition theo **introspection caller identity** khi AS policy phụ thuộc caller. Nếu AS có một global caller với token-state projection giống nhau cho mọi tenant, token cache có thể dùng chung, **nhưng membership/data caches vẫn cần tách**.

Đừng nhầm `client_id` trong introspection response (OAuth client nhận token) với `client_id` của **Resource Server dùng để gọi AS**.

## 19. Orders và Billing có thể có pairwise `sub` khác nhau

Theo RFC 7662 privacy considerations, AS có thể trả pseudonymous subject identifiers khác nhau theo protected resource.

```text
Orders-RS sees:
  sub=orders-user-7d1, scope=orders:read

Billing-RS sees:
  sub=billing-user-3ac, scope=billing:invoice:read
```

Cache trộn hai projections có thể:

- Phân quyền sai.
- Rò phạm vi metadata/PII của API khác.
- Gán sai user ID trong DB.
- Làm mất mục tiêu pairwise identity.
- Tạo một cross-API token substitution nếu audience bị bỏ kiểm.

**Không chia sẻ một `OAuth2AuthenticatedPrincipal` giữa APIs chỉ vì raw token giống nhau.**

## 20. Spring Security opaque-token support và cache

Cấu hình Spring Boot thường gặp:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth/introspect
          client-id: orders-rs
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
```

Spring Security Resource Server gọi AS qua `OpaqueTokenIntrospector`, nhận `OAuth2AuthenticatedPrincipal` và map scopes thành authorities `SCOPE_`.

**Các properties trên không tự thiết lập một tenant-aware introspection cache có TTL.** Nếu cần caching phải biết nó nằm ở:

- Custom `OpaqueTokenIntrospector` decorator.
- Gateway/AS/proxy có cache.
- Caffeine/Redis do ứng dụng định nghĩa.
- Library custom đã bổ sung cache logic.

Khi custom introspector bean được tạo, nó có thể thay auto-config; phải test URI, credential và validator thực tế thay vì chỉ kiểm YAML.

## 21. Decorator: kiểm token trước khi đưa vào cache

Mô hình:

```text
Trusted registration/issuer selected
  -> build context-scoped key
  -> valid cache hit? then return previously verified token facts
  -> miss: delegate.introspect(T)
  -> AS verifies active, returns metadata
  -> check issuer/audience/tenant-binding contract
  -> compute bounded TTL
  -> check revoke/authorization fence
  -> put verified result into scoped cache
  -> create principal, then run membership/domain authorization
```

Điểm cần tránh:

- Cache `active:true` **trước** khi audience/tenant validation.
- Cache response lỗi mạng thành một default principal.
- Tạo authorities `ROLE_ADMIN` vì caller gửi role header.
- Dùng cache hit bỏ qua owner/ACL.
- Đặt context từ mutable singleton `currentTenant`.
- Cache credentials/token string trong principal serialization ra external store thiếu bảo vệ.

`OpaqueTokenIntrospector` chỉ nhận `String token`, nên nếu cần tenant-specific behavior phải cung cấp context qua **trusted registration/introspector selection**, không tự giả định nó có request tenant.

## 22. Java: tenant-bound introspection validator

Ví dụ một introspector tạo riêng cho **tenant-bound registration**, đã biết trusted expected tenant:

```java
package com.example.orders.security;

import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class TenantAudienceBoundIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;
    private final String expectedTenant;

    TenantAudienceBoundIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience,
            String expectedTenant) {
        this.delegate = Objects.requireNonNull(delegate);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        this.expectedTenant = Objects.requireNonNull(expectedTenant);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        if (principal == null) {
            throw new BadOpaqueTokenException("Principal missing");
        }

        Object aud = principal.getAttribute("aud");
        boolean audienceMatches =
            (aud instanceof String a && expectedAudience.equals(a))
            || (aud instanceof Collection<?> values
                && values.contains(expectedAudience));

        Object tenant = principal.getAttribute("tenant_id");
        boolean tenantMatches =
            tenant instanceof String t && expectedTenant.equals(t);

        if (!audienceMatches || !tenantMatches) {
            throw new BadOpaqueTokenException("Token context mismatch");
        }
        return principal; // No privilege inflation.
    }
}
```

**Giả định:** AS trả `tenant_id` dạng String có nghĩa **token chỉ dùng tại tenant đó**. `tenant_id` là claim extension, không bắt buộc trong RFC 7662. Không copy validator này cho token global/multi-tenant thiếu `tenant_id`; cần membership policy khác.

Code chưa xử lý expiry/caching/sender proof; nó chỉ minh họa **kiểm tính phù hợp của AS metadata trước khi reuse**.

## 23. Spring Boot wiring cho một tenant-bound deployment

```java
@Configuration(proxyBeanMethods = false)
class OrdersTenantSecurityConfiguration {

    @Bean
    OpaqueTokenIntrospector ordersIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}") String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}") String callerId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}") String secret,
            @Value("${app.security.tenant-id}") String tenantId) {

        OpaqueTokenIntrospector http =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(callerId)
                .clientSecret(secret)
                .build();

        return new TenantAudienceBoundIntrospector(
            http,
            "https://api.example.com/orders",
            tenantId
        );
    }
}
```

Đây là **dedicated-tenant deployment illustration**, cần imports và Spring BOM phù hợp. `app.security.tenant-id` là application-specific property, phải validate/bind rõ.

Nếu cùng một JVM phục vụ nhiều tenants, **không** giữ `expectedTenant` trong field mutable rồi sửa theo mỗi request. Chọn đúng manager/introspector hoặc policy adapter bằng trusted context và test concurrent requests.

## 24. Tenant routing không tự là tenant authorization

Có thể dùng `AuthenticationManagerResolver<HttpServletRequest>` hoặc nhiều `SecurityFilterChain` để chọn tenant-specific registration. Ví dụ:

```text
Host tenant-b.example.com
  -> server-owned routing selects tenant-B AS/caller
  -> AS introspects T under tenant-B registration
  -> metadata/issuer/audience/tenant binding verified
  -> membership and ACL checked for tenant-B
  -> only then access tenant-B data
```

Client có thể chủ động gọi hostname tenant B; việc đó **không** cấp quyền B.

Test token của A gọi host B phải bị từ chối, không chỉ chuyển đúng route. Không cho client truyền `introspectionUri`/`issuerUrl` rồi RS gọi URL tùy ý — nguy cơ SSRF và token exfiltration.

## 25. Tenant-scoped data query vẫn bắt buộc

Ví dụ token cache hit:

```text
principal.sub = alice
principal.tenant_id = tenant-A
principal.authorities = [SCOPE_orders:read]
```

Để đọc order:

```sql
SELECT id, tenant_id, owner_subject, total_amount
FROM orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant
  AND owner_subject = :verified_subject;
```

Nếu policy cho phép một role hỗ trợ đọc thay owner, phải có một entitlement và audit path riêng. Đừng dùng logic `if (admin) return all tenants` không giới hạn.

**Cache key đúng tenant không tự bảo đảm DB query đúng tenant**. Đây là hai tầng authorization phải được kiểm độc lập.

## 26. Authorization decision cache cần key mạnh hơn token cache

Một quyết định:

```text
subject=alice, tenant=tenant-A,
action=orders:read, resource=A-101,
policyVersion=43, membershipVersion=8
=> ALLOW
```

Không được áp `ALLOW` cho `A-102`, tenant B, hành động `orders:write` hoặc policy version 44.

Key ví dụ:

```text
issuer | principalKind | subjectRef | tenantId
  | action | resourceId | resourceVersion
  | policyVersion | membershipVersion
```

Khi membership/owner/ACL thay đổi, decision cache phải invalidate hoặc có version fence. Trong nghiệp vụ nhạy cảm, có thể **không cache quyết định ALLOW**, mà query DB có ràng buộc tenant/owner ngay khi thực hiện.

## 27. Response cache còn phải phân biệt visibility của người dùng

```http
GET /api/tenants/tenant-A/orders HTTP/1.1
Authorization: Bearer T_alice
```

Nếu response chỉ chứa đơn hàng của Alice, cache key:

```text
GET:/api/tenants/tenant-A/orders
```

là **không đủ**. Bob cùng tenant có thể nhận body của Alice.

Response cache cần phân biệt tenant **và** authorized visibility của caller, action/filter/query/pagination/sort, policy version/data version, TTL và invalidation. Với dữ liệu nhạy cảm, cân nhắc `Cache-Control: private, no-store`.

**Tenant isolation không đồng nghĩa user isolation.** HTTP response cache/CDN có thể rò dữ liệu ngay cả khi cache introspection đúng hoàn toàn.

## 28. Shared CDN và HTTP reverse-proxy cache

Một response chứa dữ liệu tenant:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
```

có thể được CDN/shared proxy lưu rồi trả cho request khác, tùy cấu hình. Với PII hoặc dữ liệu phụ thuộc Bearer token, dùng policy như:

```http
Cache-Control: private, no-store
```

hoặc một thiết kế edge cache có explicit access checks và visibility-scoped keys.

Cần kiểm:

- CDN không biến `Authorization: Bearer T_alice` thành cache key thiếu user.
- Không dùng public cache cho data private của tenant.
- HTTP `Vary: Authorization` một mình không phải giải pháp an toàn phổ quát vì phụ thuộc proxy/CDN implementation.
- Cache purge trên owner change, revoke và policy update theo SLO.
- Gateway strip identity headers do client tự khai.
- Test “Alice gọi trước, Bob gọi sau” qua cùng URL/tenant/gateway.

**HTTP cache và introspection cache là hai hệ thống khác nhau**, có nguy cơ leak và TTL khác nhau.

## 29. TTL positive introspection cache theo RFC 7662

RFC 7662 cho phép cache introspection response để giảm load AS, nhưng đánh đổi độ tươi khi token bị revoke.

Quy tắc chuẩn quan trọng: **nếu introspection response có `exp`, không được cache quá thời điểm `exp`** (RFC 7662 `4, `MUST NOT`).

Một budget minh họa:

\[
TTL_{\mathrm{effective}} =
\max\left(0,\min\left(
TTL_{\mathrm{config}},
T_{\mathrm{exp}} - T_{\mathrm{now}} - M,
B_{\mathrm{revocation}},
B_{\mathrm{policy}}
\right)\right)
\]

Trong đó:

- `TTL_config`: giới hạn local.
- `T_exp - T_now - M`: thời gian token còn được sử dụng, trừ clock margin không âm.
- `B_revocation`: ngân sách stale của cache này trong revoke-to-deny SLO.
- `B_policy`: ngân sách metadata/policy freshness.

Đây là **công thức thiết kế**, không do RFC ấn định. Nếu cache chứa tenant membership, phải tính thêm membership freshness budget; nếu không chứa membership, không cần ép TTL membership vào token cache nhưng vẫn phải kiểm membership riêng.

Nếu AS không trả `exp`, dùng TTL ngắn theo hợp đồng hoặc không cache; **không suy token sống vô hạn**.

## 30. Ví dụ TTL khi tenant có chính sách khác

Giả định:

```text
Token expiry còn 24s
Clock safety margin 2s
Config max TTL 30s
Revocation budget 8s
Tenant entitlement freshness budget 4s
Policy metadata freshness budget 10s

Effective TTL = min(22, 30, 8, 4, 10) = 4s
```

Ví dụ khác:

```text
tenant-finance: 2s positive-state freshness budget
tenant-demo:    8s positive-state freshness budget
```

Các số này hoàn toàn là **ví dụ**, không phải khuyến nghị áp dụng mọi nơi.

Nếu token introspection independent tenant nhưng tenant finance cần membership fresh 2s, có thể giữ token cache 8s và kiểm membership/ACL với budget 2s **trước thao tác**. Việc tách nguồn quyền giúp không bắt AS nhận tải cao không cần thiết.

## 31. Đừng gia hạn positive TTL chỉ vì cache hit

```text
T0    AS -> active=true, cache expires T0+30s.
T0+20 Client request T -> cache hit.
T0+29 Client request T -> cache hit.
T0+40 Client request T -> phải re-introspect hoặc deny.
```

Một bug `expire-after-access` reset 30s ở mỗi request:

```text
T0+20 => expires at T0+50
T0+29 => expires at T0+59
...
```

Nếu attacker dùng token đều đặn sau khi nó bị revoke, cached `active:true` có thể được duy trì vô hạn nếu không có hard expiry.

Nên dùng **expire-after-write** hoặc absolute `notAfter` từ lần introspection thành công; cache hit **không** làm mới thời gian. Nếu muốn refresh, phải hỏi AS lại và kiểm context/token status mới.

Test này cần cả fake clock và thật nhiều cache hits để phát hiện TTL sliding.

## 32. Negative caching cũng cần cô lập tenant

AS có thể trả:

```json
{"active":false}
```

Nhưng điều đó không luôn chứng minh token đã revoke toàn hệ thống. RFC 7662 cho phép AS ẩn thông tin khi RS caller không được phép nhìn token.

```text
Caller A introspects T -> active=false
Caller B introspects T -> active=true
```

Nếu negative cache có key chỉ `HMAC(T)`, caller B bị từ chối nhầm.

Quy tắc:

- Partition negative cache cùng issuer/AS/RS caller/tenant context như phép introspection thực.
- Không cache `active:false` như một kết quả global bất kể ai hỏi.
- Negative TTL ngắn hoặc không cache nếu token có thể inactive→active do `nbf`, replication lag hoặc policy.
- Không lưu/ngụ ý reason bí mật mà AS không trả.
- Không retry vô hạn mỗi negative token để tránh AS overload.
- Không biến negative cache thành “token auto-active” khi AS outage.

Negative cache thường gây **availability failure** khi sai; positive cache sai có thể gây **security breach**. Cả hai cần unit và HTTP contract tests.

## 33. L1 Caffeine + L2 Redis: hai tầng không có nghĩa hai trust contracts

Kiến trúc:

```text
Orders Pod 1 -> Caffeine L1 -> Redis L2 -> AS
Orders Pod 2 -> Caffeine L1 -> Redis L2 -> AS
Billing Pod  -> Billing L1  -> Redis L2 -> AS
```

Ngay cả khi Redis key đầy đủ, Pod 1 L1 có thể dùng key thiếu tenant. Hoặc L2 entry còn 3 giây nhưng khi chuyển sang L1 lại được đặt TTL 30 giây, kéo dài stale window.

Các bất biến:

1. L1 và L2 dùng namespace/trust dimensions tương đương.
2. Mỗi entry lưu `validatedAt` và **absolute `notAfter`**.
3. L2→L1 chỉ được cache **remaining TTL**.
4. Cache hit phải kiểm expiry và epoch/revoke fence, không chỉ phụ thuộc eviction nền.
5. L1 nhận invalidation hoặc có TTL phù hợp SLO.
6. Serialization schema và policy version đúng sau rolling upgrade.
7. Multi-instance concurrent calls không trộn principal.
8. RS khác nhau không đọc chung projection khi AS caller policy khác.

**Cache vật lý dùng chung không có nghĩa principal hoặc authorization có thể dùng chung.**

## 34. Redis namespace và ACL

Ví dụ key schema:

```text
introspect:v4:prod:issuer-1:orders-rs:caller-A:tenant-A:<HMAC(T)>
introspect:v4:prod:issuer-1:orders-rs:caller-B:tenant-B:<HMAC(T)>
introspect:v4:prod:issuer-1:billing-rs:caller-B:tenant-B:<HMAC(T)>

membership:v3:tenant-A:subject-ref:<HMAC(subject)>
authz:v6:tenant-A:subject-ref:action:resource:policy-v6
response:v2:tenant-A:visibility-ref:route:query-hash
```

Đây là **định dạng minh họa**, không trực tiếp an toàn chỉ vì có tenant trong key.

Hãy kiểm:

- Redis ACL tách ứng dụng/namespace hoặc deployment nếu cần.
- Cache value chứa metadata nhạy cảm được mã hóa/kiểm soát truy cập.
- Không để service Billing đọc Orders keys khi policy cấm.
- Không đưa raw bearer token hoặc AS secret vào key/value/log.
- Không dùng `KEYS *` trong request path.
- Validate/canonicalize tenant identifiers để ngăn key confusion.
- TTL server-side + check-on-read chặn restored stale entries.
- Backup/replication phù hợp privacy/data residency.

**Namespace là biện pháp logical isolation; Redis ACL/network/encryption là lớp bảo vệ riêng.**

## 35. Membership bị thu hồi nhưng token vẫn active

Kịch bản:

```text
T0 Alice is tenant-A ADMIN.
T1 AS token T remains active until T0+30min.
T2 Tenant-A admin removes Alice from tenant A.
T3 Alice tries DELETE /tenant-A/orders/A-101.
```

Nếu `membershipCache` giữ `ROLE_TENANT_ADMIN` 60 giây, quyền có thể stale dù introspection luôn trả dữ liệu token chính xác.

Cần phân biệt:

- AS có revoke T khi membership đổi không?
- Nếu không, membership service có current state và version không?
- Membership cache TTL/invalidations phù hợp risk của DELETE không?
- Tenant ACL/owner check đang dùng dữ liệu nào?
- Các instances có nhận event removal không?
- Có grace window đã được security owner phê duyệt không?

**Không dùng token introspection TTL làm đại diện cho TTL của membership.** Hai nguồn dữ liệu biến đổi độc lập.

## 36. Authorization epoch và policy version

Một cơ chế tự thiết kế:

```text
tenant-A membershipEpoch(current) = 84
cachedMembership(alice,A).epoch   = 83
=> stale, revalidate/deny

tenant-A policyVersion(current)   = 2026-12-v5
cachedDecision.policyVersion      = 2026-12-v4
=> stale, recompute/deny
```

`membershipEpoch` và `policyVersion` là **metadata nội bộ**, không phải chuẩn bắt buộc RFC 7662.

Yêu cầu:

- Epoch lấy từ authoritative store, monotonic và tenant-scoped.
- Cache epoch không được cũ hơn quyền mà nó bảo vệ; nếu chính epoch cache cũng stale thì check vô nghĩa.
- Mọi update/invalidation không được rollback version.
- Missing hoặc incompatible version → revalidate/deny.
- Client không thể tự đặt epoch qua query/header.
- Unit tests cho downgrade, key rotation và cross-tenant policy.

Với hành động rủi ro cao, có thể yêu cầu fresh DB authorization thay vì cache decision.

## 37. Invalidation theo token, subject, grant và tenant

Các loại event:

| Sự kiện | Cache ảnh hưởng |
| --- | --- |
| Access token T revoked | Tất cả scoped token entries có T theo issuer/RS/tenant contract |
| Subject Alice removed from tenant A | Membership/decision cache cho Alice/A, và token A nếu AS policy revoke |
| Tenant A role policy đổi | Tenant A decision keys và mapper policy version |
| Grant/session revoked | Token family/subject caches theo AS lifecycle contract |
| Resource A-101 đổi owner | Object-level decision/response cache |
| Data residency policy đổi | Region-specific cache/migration |

Để invalidation chính xác có thể cần reverse indexes, token references hoặc epoch/fence; **không đưa raw Bearer token lên event bus**.

AS phải định nghĩa rõ semantics: revoke refresh token **không luôn đồng nghĩa mọi access tokens đã revoke ngay**, tùy AS policy.

Events cần publisher authn, schema validation, retry, idempotency, ordering/lag SLO và retention. Event giả mạo có thể gây DoS; event bị mất có thể gây stale authorization.

## 38. Race: response cũ làm hồi sinh entry sau revoke

```mermaid
sequenceDiagram
    autonumber
    participant RS as RS tenant-A
    participant AS as Authorization Server
    participant Bus as Revocation Bus
    participant K as Scoped Cache

    RS->>AS: Introspect T (inflight)
    AS->>AS: Revoke T
    AS->>Bus: Revoke T, epoch=84
    Bus-->>RS: Invalidate T, epoch=84
    RS->>K: Delete positive T; save fence epoch=84
    AS-->>RS: Old response active=true, epoch=83
    RS->>K: Attempt put active=true
    K-->>RS: Reject because fence epoch newer
```

Nếu chỉ `cache.invalidate(key)`, response trước revoke có thể đến muộn và ghi lại `active:true`.

Cần **tombstone/version fence** được kiểm ngay trước khi put và trước khi return cached value. Trên Redis hoặc distributed cache, check+put phải có atomicity (transaction/Lua/CAS theo hệ thống). Nếu AS không có epoch, cần cơ chế in-flight generation/revalidation được chứng minh, không tự giả lập epoch có giá trị global.

Test cần cố ý reorder: revoke → invalidate → delayed `active:true` response.

## 39. Noisy neighbor: isolation cả về tài nguyên

Một tenant gửi hàng nghìn token ngẫu nhiên có thể:

- Tạo cache miss storm và AS introspection QPS cao.
- Chiếm bộ nhớ Redis/Caffeine.
- Đẩy entries của tenant khác ra khỏi cache.
- Làm pool HTTP/introspection threads cạn.
- Tạo negative cache keys vô hạn.
- Gây breaker OPEN nếu invalid tokens bị phân loại nhầm là AS failures.

Biện pháp:

- Global pre-auth rate limiter và per-tenant quota **khi tenant đã được xác minh**.
- Giới hạn cache capacity theo namespace/weight hoặc dùng cache clusters riêng.
- Bulkhead/connection pool/retry budget.
- Circuit breaker **không** coi `active:false` là AS outage.
- Negative cache admission/TTL/bounded cardinality.
- Single-flight cùng key/context để giảm stampede.
- Metrics resource consumption/evictions theo tenant category mà không lộ PII.

**Confidentiality isolation và availability isolation khác nhau**. Có thể không rò dữ liệu nhưng vẫn để tenant A làm tenant B bị outage.

## 40. Single-flight cache phải dùng đúng scoped key

Single-flight gộp các lần introspection đồng thời cho **cùng token và cùng trust context**:

```text
100 calls T / tenant A / Orders caller A
 -> one in-flight introspection
 -> 100 waiters receive same verified outcome
```

Nhưng nếu flight key chỉ `HMAC(T)`:

```text
tenant A query T and tenant B query T
 -> both join same future
 -> caller B may receive caller A metadata
```

Flight key nên cùng các dimensions làm khác cached value: issuer, RS, caller, tenant partition nếu liên quan, policy version, fingerprint.

Test cả:

- T giống nhau/context giống nhau → coalesce theo policy.
- T giống nhau/context khác → không chia sai result.
- AS `active:false` → mọi waiter bị từ chối.
- AS timeout → futures cleanup, no stuck entries.
- Một request cancel không làm tài nguyên rò.
- Không dùng một global mutex khiến mọi tenants chờ một token chậm.

Một JVM single-flight không tự gộp requests across pods; cần load test đa replica.

## 41. Shared hay dedicated cache cho từng tenant?

| Phương án | Ưu điểm | Rủi ro/chi phí |
| --- | --- | --- |
| Dedicated cache per tenant | Blast radius nhỏ, quyền admin/backup riêng | Nhiều resources, cấu hình phức tạp |
| Shared Redis, scoped namespaces | Ít hạ tầng, dễ quản lý tenant mới | Cần ACL/key/quotas đúng, blast radius chung |
| Hybrid theo risk tier | Tenant nhạy cảm được isolation mạnh | Routing, vận hành và testing phức tạp |

Không có phương án tối ưu cho mọi SaaS. Phải cân nhắc threat model, PII, compliance, residency, QPS, tenant count và cách tổ chức vận hành.

**Shared infrastructure không tự cho phép shared access.** Nếu tenant yêu cầu encryption keys riêng, backup boundary riêng hoặc không cùng admin surface, logical key prefix có thể không đủ.

## 42. Data residency, encryption và privacy

Ví dụ:

```text
tenant-EU: dữ liệu chỉ được lưu tại EU
tenant-APAC: dữ liệu chỉ được lưu tại APAC
```

Introspection response có thể chứa `sub`, `username`, `email`, scopes, tenant metadata và confirmation claims. Một global Redis replica sang region khác có thể vi phạm data residency dù chỉ lưu metadata.

Checklist:

- Lưu **tối thiểu** claims cần cho RS, không mọi introspection JSON.
- Kiểm cache cluster/backup/replica region.
- TLS và encryption at rest.
- KMS key separation nếu security/compliance yêu cầu.
- Admin/read ACL và incident response.
- Retention sau revoke, account deletion và backup expiry.
- Pairwise subject identifiers theo RS không bị trộn vì shared telemetry.
- Không dùng `sub`/email/raw token làm metrics labels.

[RFC 7662 `5](https://www.rfc-editor.org/rfc/rfc7662.html#section-5) yêu cầu tránh lộ privacy-sensitive introspection data tới bên không chủ đích.

## 43. Backup/restore có thể hồi sinh revoked entries

```text
12:00 Positive cache holds T active for tenant-A.
12:01 AS revokes T; cache invalidation succeeds.
12:03 Redis is restored from an older snapshot.
12:04 Old positive entry reappears with incorrectly reset TTL.
```

Nếu reset TTL từ thời điểm restore hoặc mất tombstone, revoked T có thể được dùng trở lại.

Biện pháp:

- Lưu absolute `notAfter` từ lần xác minh thành công.
- Không sử dụng restored entries không chứng minh freshness.
- Tombstones/epochs phải có recovery order không rollback.
- Khi cần, **flush authentication cache** rồi introspect lại.
- Test restore từ snapshot cũ, AS revocation và per-tenant partitions.
- Không đưa data EU sang APAC khi cross-region failover.
- Monitor cache resurrection sau restore.

**Authentication cache có thể tái tạo**; an toàn thường quan trọng hơn duy trì cache contents qua thảm họa.

## 44. Sender-constrained token: cache hit không được bỏ proof

Opaque access token có thể bound DPoP hoặc mTLS:

```json
{
  "active": true,
  "aud": ["https://api.example.com/orders"],
  "cnf": {"jkt": "<public-key-thumbprint>"}
}
```

Nếu cache trả `active:true` và `cnf`, RS vẫn phải kiểm **request hiện tại**:

- DPoP: signed proof, `htu`/`htm`/`ath`, `jti`, freshness, nonce nếu áp dụng và key thumbprint binding.
- mTLS: peer certificate đã xác thực và `cnf.x5t#S256`.
- Gateway TLS termination cần chứng minh peer identity/header provenance.
- DPoP replay marker cache cần namespace đúng receiver/key/policy và atomic replay checks.
- Không tái dùng proof của request/tenant khác.

**Introspection cache và replay-cache khác mục đích.** Không cache quyết định “đã chứng minh sở hữu khóa cho tất cả requests tương lai”.

## 45. SecurityContext không phải global cache

Trong Spring MVC:

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();
```

`Authentication` phải thuộc đúng request/security context. Anti-pattern:

```java
public static Authentication LAST_AUTHENTICATION;
public String mutableCurrentTenant;
```

Hai concurrent requests tenant A/B có thể ghi đè những fields này, tạo cross-tenant leak. Khi dùng `@Async`, executors hoặc message queues, cần propagation/cleanup đúng và tránh lưu raw bearer token/Authentication lâu dài.

Với Spring WebFlux, identity nằm trong **Reactor security context**, không phải ThreadLocal Servlet mặc định. Test concurrent subscribers và cancellation.

**Một cached OAuth principal không phải session admin vĩnh viễn hay business identity object có thể chia sẻ tùy tiện.**

## 46. Unit test: cùng T, khác tenant context

Fixture:

```text
T = synthetic opaque token (same value)

AS caller A:
  active=true
  sub=alice-A
  tenant_id=tenant-A
  scope=orders:read

AS caller B:
  active=false
```

Test:

1. Call introspect T dưới trusted registration A.
2. Cache A result.
3. Call introspect T dưới registration B.
4. Ensure B **does not hit** A value.
5. Ensure B returns rejected state.
6. Verify A metadata không bị đưa vào response/log B.

Với AS contract tenant-independent, test khác kiểm **global token cache hit vẫn phải chạy membership check** trước tenant-B authorization.

Hai profiles khác nhau: không áp đúng một kết luận cache-key cho mọi hệ thống.

## 47. JUnit: key khác nhau cho cùng token giữa hai contexts

```java
@Test
void sameTokenMustNotShareTenantSpecificCacheEntry() {
    String tokenIndex = "synthetic-hmac-index";

    var a = new IntrospectionCacheKey(
        "auth-prod", "orders-rs", "orders-caller-A",
        "tenant-A", "policy-v1", tokenIndex
    );

    var b = new IntrospectionCacheKey(
        "auth-prod", "orders-rs", "orders-caller-B",
        "tenant-B", "policy-v1", tokenIndex
    );

    assertNotEquals(a, b);
}
```

Test này chỉ chứng minh value-object equality. Cần tiếp tục test **cache lookup thật**, AS behavior, wrong tenant membership, owner/ACL và cache key policy.

Một ứng dụng có thể pass test key nhưng vẫn lộ data vì URL tenant selector được tin hoặc SQL query thiếu `WHERE tenant_id = ...`.

## 48. HTTP contract test với AS mock

Dùng WireMock/MockWebServer tạo AS response theo introspection caller:

```text
Caller: orders-tenant-A
POST /oauth/introspect token=T
-> 200 {"active":true,"sub":"alice","tenant_id":"tenant-A",
         "scope":"orders:read","aud":["https://api.example.com/orders"]}

Caller: orders-tenant-B
POST /oauth/introspect token=T
-> 200 {"active":false}
```

Assertions:

- A/B dùng đúng introspection caller credential.
- HTTP POST form-urlencoded, không token trong query.
- Cache A hit không làm B bỏ HTTP contract B khi projections khác.
- AS caller B trả `active:false` không bị chuyển thành principal từ A.
- AS 401 vì caller credential sai không được gắn nhãn token revoked.
- AS 503/timeout + expired cache = fail closed.
- Không log raw token/Basic credentials.
- `exp` giới hạn TTL tối đa.

**`opaqueToken()` của Spring Security Test tạo sẵn Authentication**, không gọi AS. Không dùng nó để tuyên bố HTTP introspection hoặc multi-tenant cache đã được kiểm.

## 49. MockMvc test cross-tenant route

```java
@SpringBootTest
@AutoConfigureMockMvc
class TenantBoundaryIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void tokenForTenantACannotReadTenantBOrder() throws Exception {
        // Test AS stub must return tenant_id=tenant-A,
        // scope=orders:read, aud=Orders for token-T-A.

        mvc.perform(get("/api/tenants/tenant-B/orders/B-201")
                .header("Authorization", "Bearer token-T-A"))
            .andExpect(status().isForbidden());

        // Verify no B-201 data; verify trusted context/AS path.
    }
}
```

Đây là **test skeleton**, cần imports, AS stub, fixture DB và policy HTTP mapping. Nếu token–tenant mismatch bị chặn ngay trong authentication, `401` có thể đúng hơn `403`; policy có thể trả `404` khi ẩn resource. Phải test **lý do deny đúng** và không có side effect, không chỉ `is4xxClientError()`.

Một `404` do route không tồn tại **không phải** bằng chứng tenant isolation.

## 50. Test TTL, membership revoke bằng fake Clock

Một timeline:

```text
T0   Alice member tenant-A; token T active.
     Introspection cache TTL=30s.
     Membership cache TTL=5s.

T0+2s Admin removes Alice from tenant-A.

T0+3s Token cache may still hit active=true.
      Membership cache may be stale within its SLO.

T0+5s Membership TTL expires or invalidation arrives.
      Membership service confirms no access.
      Request must DENY even though token cache still active.

T0+30s Token cache expires.
       AS may still say active=true; membership still DENY.
```

Dùng fake `Clock`/virtual scheduler cho logic, không `Thread.sleep` trong unit tests. Kiểm trường hợp event invalidate sớm, event mất, AS outage, token expiry và policy version mismatch.

**Đừng suy “membership đổi thì AS lập tức revoke T”** nếu AS contract không đảm bảo.

## 51. Concurrency test: race khi đổi active tenant

```text
Thread 1: request for tenant A
Thread 2: request for tenant B

Bug:
  singleton.currentTenant = A
  singleton.currentTenant = B
  thread 1 reads B
```

Test parallel với subject có hai memberships:

- Principal/context không lẫn giữa threads/subscribers.
- Cache key không dùng mutable singleton.
- SQL connections/tenant discriminators được cleanup.
- L1/L2 cache entries không cross-context.
- Request cancellation không giữ tenant context cho request sau.
- Hai tenants có cùng `orderId=123` vẫn trả đúng row.
- Queued async jobs có trusted tenant + reauthorization phù hợp.

**Request-scoped context là ngữ cảnh thực thi; không phải một biến global dùng chung.**

## 52. Ma trận 64 tình huống kiểm thử isolation

| # | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Tenant-bound token A gọi A | Có thể sau ACL |
| 2 | Tenant-bound token A gọi B | DENY |
| 3 | Global token, user member A | Có thể sau membership |
| 4 | Global token, user không member B | DENY dù token-cache hit |
| 5 | Same T, AS projections A/B khác | Không cross-tenant cache hit |
| 6 | Same T, AS projection tenant-independent | Có thể reuse token facts; vẫn kiểm membership |
| 7 | Same T, Orders/Billing projections khác | Không cross-RS hit |
| 8 | Same T, prod/staging issuer | Không cross-issuer hit |
| 9 | Same T, caller A/B khác | Không cross-caller hit |
| 10 | Same T, policy v1/v2 | Không reuse quyết định sai version |
| 11 | Tenant-bound token thiếu `tenant_id` | Reject |
| 12 | Tenant metadata sai kiểu | Reject |
| 13 | Wrong audience Billing trên Orders | Reject |
| 14 | AS `active:false` | Không principal |
| 15 | AS caller 401 | Fail closed, infra classification |
| 16 | AS 503/timeout + cache miss | Fail closed |
| 17 | AS outage, cache fresh | Chỉ policy-approved reuse |
| 18 | AS outage, cache expired | Fail closed |
| 19 | `exp` trước TTL local | Không cache quá exp |
| 20 | `nbf` trong tương lai | Reject/not-yet-valid policy |
| 21 | Repeated positive cache hits | Không reset hard TTL |
| 22 | Revoke trong positive TTL | Revoke visibility SLO được đo |
| 23 | Membership bị rút khi token active | DENY sau membership SLO |
| 24 | Owner A→B thay đổi | Không stale owner ALLOW |
| 25 | Role admin→viewer | Không dùng quyền cũ ngoài policy |
| 26 | PolicyVersion tăng | Cache invalidation/revalidation |
| 27 | Negative cache A | Không deny nhầm caller B |
| 28 | Negative token becomes active | Theo short TTL/replication profile |
| 29 | In-flight response active tới sau revoke | Fence chặn resurrection |
| 30 | Events duplicate/out-of-order | Idempotent, monotonic |
| 31 | L1 still has value after L2 invalidate | Đúng invalidation/SLO |
| 32 | L2→L1 copy | Không reset absolute expiry |
| 33 | Restore Redis snapshot cũ | Không hồi sinh revoked token |
| 34 | Billing Redis ACL truy vấn Orders key | Bị chặn nếu policy yêu cầu |
| 35 | Tenant A flood invalid tokens | Tenant B availability theo SLO |
| 36 | Single-flight T cùng context | Bounded delegate calls |
| 37 | Single-flight T khác context | Không chia sẻ future sai |
| 38 | Parallel A/B requests | Không mutable tenant leak |
| 39 | Same order ID across tenants | DB query trả đúng tenant |
| 40 | Response cache chỉ URL | Detect Alice/Bob leakage |
| 41 | Public CDN cache private data | Không cross-user leak |
| 42 | Client thay `X-Tenant-Id` | Header chỉ selector, không authority |
| 43 | Host routing tenant B | AS vẫn kiểm token tenant-binding |
| 44 | Client điều khiển `X-Issuer` | Không SSRF/token disclosure |
| 45 | HMAC key rotation | Không reuse/reset stale entries |
| 46 | Logs chứa raw token/cache key | Privacy/security test fails |
| 47 | Full introspection PII cached ngoài policy | Privacy test fails |
| 48 | EU tenant cached ở APAC | Residency policy enforced |
| 49 | DPoP token cached, missing proof | DENY |
| 50 | mTLS token cached, wrong cert | DENY |
| 51 | Tenant-scoped service credential gọi B | Cross-tenant deny |
| 52 | Export/GraphQL/download bypass | Cùng tenant ACL |
| 53 | Async job tenant A dưới context B | DENY/incident |
| 54 | Pairwise `sub` RS khác | Không mix projection |
| 55 | Grant/session revoke | Theo lifecycle contract |
| 56 | Rolling upgrade key schema | Không cross-context acceptance |
| 57 | CSRF/CORS false 403 | Không hiểu nhầm là tenant test pass |
| 58 | Emergency purge/deny marker | Tác động tất cả target cache layers |
| 59 | Encrypted value tenant A, key B | Không giải mã/truy cập trái quyền |
| 60 | AS không trả membership | Membership service/deny, không đoán |
| 61 | User đổi active tenant nhanh | Không sticky context |
| 62 | Multi-pod AS slowdown | Bounded retry/AS calls, no fail-open |
| 63 | Tenant ghi sai namespace | Cache integrity/ACL chặn |
| 64 | Untrusted tenant selector ở cache key | Không tạo authorized tenant context |

Các ca ở đây là **ma trận thiết kế**, không buộc mọi dự án chạy 64 integration tests mỗi commit. Có thể phân unit, HTTP stub, MockMvc, Redis multi-instance và staging chaos; tối thiểu phải có **negative test thực sự bắt được một bypass được cài có chủ ý**.

## 53. Checklist production

### Trust và tenant context

- [ ] Phân biệt requested tenant, token tenant, membership tenant, resource tenant.
- [ ] Client tenant selector không tự là proof authorization.
- [ ] Token profile tenant-bound/global đã được AS–RS thỏa thuận.
- [ ] Multi-issuer/AS registration được chọn từ trusted configuration.
- [ ] AS caller và resource/audience projection được phân vùng khi cần.
- [ ] `active:true` không tự cấp quyền ở mọi tenant.
- [ ] Owner/ACL và membership được kiểm trên từng đường API.
- [ ] Principal-kind user/service/delegation được xử lý riêng.

### Cache schema và freshness

- [ ] Mỗi cache có key schema theo toàn bộ chiều ảnh hưởng value/authorization.
- [ ] Token cache không cross issuer/RS/caller/tenant-specific projection.
- [ ] Membership/decision/response cache phân biệt tenant và visibility.
- [ ] Raw token không nằm trong key/log/metric.
- [ ] HMAC cache key secret có rotation và retention.
- [ ] `exp` là hard limit; TTL dương có revoke/policy budget.
- [ ] Cache hit không gia hạn positive TTL.
- [ ] Negative cache phân vùng và TTL phù hợp AS semantics.
- [ ] L1/L2 giữ cùng absolute expiry và không reset TTL khi copy.
- [ ] AS outage + expired cache = fail closed.
- [ ] Cache PII/credentials hạn chế tối đa và được bảo vệ.

### Invalidation và vận hành

- [ ] Token revoke, tenant membership/role change có event/epoch contract.
- [ ] Invalidation đến các RS replicas và mọi cache layers.
- [ ] In-flight response không ghi lại cache sau revoke fence.
- [ ] PolicyVersion và membershipEpoch có nguồn authoritative/monotonic.
- [ ] Redis ACL, rate quotas và cache capacity bảo vệ noisy-neighbor.
- [ ] Single-flight key gồm trust context đầy đủ.
- [ ] Restore/DR không hồi sinh expired/revoked entries.
- [ ] Residency/encryption keys đáp ứng tenant policy.
- [ ] DPoP/mTLS proofs vẫn kiểm cho từng request sau cache hit.

### Tests và observability

- [ ] Unit tests cache key/namespace, fake Clock và expiry boundaries.
- [ ] HTTP AS stub kiểm per-tenant caller/projection.
- [ ] MockMvc Bearer header kiểm filter/decorator.
- [ ] `opaqueToken()` chỉ dùng khi chủ đích mock Authentication.
- [ ] Cross-tenant membership/owner/response cache negative tests.
- [ ] Redis L1/L2 concurrent/invalidation/backup tests.
- [ ] Test AS outage, secret rotation và issuer mismatch fail closed.
- [ ] Metrics có cache hit/miss, stale age, revoke lag, cross-tenant denial.
- [ ] Logs/traces không chứa raw bearer/PII/AS secret.
- [ ] Có runbook emergency purge và cache key rotation.

## 54. Câu hỏi tự kiểm tra

**1. Cache isolation trong multi-tenant nghĩa là gì?**  
Không để dữ liệu/cache fact của một trust context bị đọc hoặc dùng làm quyền ở context khác không tương đương.

**2. Vì sao key theo token có thể sai?**  
AS có thể trả projection khác theo issuer, resource server, introspection caller hoặc tenant.

**3. Tenant trong URL/header có chứng minh caller là member tenant đó không?**  
Không; nó chỉ là selector và cần kiểm membership/entitlement đáng tin.

**4. Có bắt buộc thêm tenantId vào mọi introspection key không?**  
Không. Token facts tenant-independent có thể reuse trong cùng trust context, nhưng membership/decision/response caches vẫn cần tenant isolation.

**5. Token tenant-bound A có dùng cho B nếu Alice là member B không?**  
Không theo tenant-bound contract; cần token/grant B thích hợp.

**6. `active:true` có chứng minh được owner order không?**  
Không; owner/ACL ở domain layer.

**7. HMAC token index giúp gì?**  
Giảm raw credential exposure trong cache keys; không thay authorization.

**8. Vì sao `issuerId` và `introspectionCallerId` quan trọng?**  
AS có thể trả response khác theo issuer và quyền của caller hỏi introspection.

**9. Vì sao `policyVersion` nằm trong key?**  
Để hạn chế dùng cache được tạo từ policy/mapping cũ.

**10. RFC 7662 yêu cầu gì với `exp`?**  
Không cache response quá thời điểm `exp` nếu field này hiện diện.

**11. Expire-after-access có rủi ro gì với positive token cache?**  
Các cache hits liên tục có thể kéo dài quyền cũ sau revoke.

**12. Negative cache có cần partition không?**  
Có khi AS result phụ thuộc caller/tenant; false ở A không luôn là false ở B.

**13. Redis namespace có đủ bảo vệ data confidentiality không?**  
Không. Còn cần ACL/network/encryption/region controls và app authorization.

**14. L1→L2 copy entry có thể kéo dài TTL không?**  
Có nếu mỗi lớp reset TTL; phải giữ absolute notAfter.

**15. Khi Alice bị remove khỏi tenant A nhưng token vẫn active, phải làm gì?**  
Kiểm membership/authorization hiện tại và invalidation/epoch theo SLO.

**16. Vì sao revoke event không đủ để xóa cache chắc chắn?**  
In-flight positive response có thể đến muộn và ghi lại; cần fence/version.

**17. HTTP response cache rò user trong cùng tenant như thế nào?**  
Cache theo URL/tenant thiếu user visibility có thể trả body Alice cho Bob.

**18. Cached DPoP-bound token có cho phép bỏ proof mới không?**  
Không. Proof/cert phải được xác minh theo từng request.

**19. Test nào chứng minh isolation quan trọng nhất?**  
Cùng T trong hai contexts có AS result khác, kiểm không cross-hit; đồng thời test membership/owner và response visibility.

**20. Một nguyên tắc tổng quát?**  
**Chỉ reuse cached facts trong trust contexts đã chứng minh tương đương; mọi quyền truy cập tenant/tài nguyên vẫn phải được xác minh theo chính sách đáng tin tại thời điểm request.**

## 55. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, per-resource response, caching, `exp`, privacy.
- [RFC 7662 `2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): protected resources có thể nhận projections khác.
- [RFC 7662 `4 — Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): caching tradeoff và `MUST NOT` cache quá `exp`.
- [RFC 7662 `5 — Privacy Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-5): hạn chế PII và service-specific identifiers.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revoke token/grant lifecycle.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): audience/issuer/token protection.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource audience boundaries.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): sender-binding and replay proof.
- [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound access tokens.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, custom decorators, `SCOPE_` mapping.
- [Spring Security — Java Configuration](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): `SecurityFilterChain`, authentication manager configuration.
- [Spring Security — MockMvc OAuth2 Tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` không gọi HTTP AS.
- [OWASP Multi Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html): trusted tenant context, cache key isolation, scoped queries.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege và deny by default.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): object/tenant-level enforcement.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): không lộ token và PII.
- [Caffeine — Eviction](https://github.com/ben-manes/caffeine/wiki/Eviction): expire-after-write vs expire-after-access.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/): key TTL và distributed cache expiration.
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html): tenant/subject row isolation.

> **Ghi nhớ:** **Cô lập cache multi-tenant không chỉ là thêm `tenantId` vào key**. Phải phân biệt requested tenant do client chọn với token tenant và membership đã xác minh, đồng thời giữ issuer, RS audience, introspection caller và policy context. RFC 7662 cho phép AS trả projections khác theo protected resource và cấm cache quá `exp`. Nếu AS result tenant-independent, token-state cache có thể reuse trong trust context tương đương, **nhưng membership, owner/ACL, authorization decision và response caches vẫn phải tách theo tenant và visibility**. Không lưu raw token, không reset positive TTL khi cache hit, không dùng expired cache lúc AS outage; kiểm events, L1/L2, races, restore, DPoP/mTLS. **Không cache hit nào thay thế phép kiểm quyền của caller trên đúng tenant và tài nguyên tại thời điểm sử dụng.**

