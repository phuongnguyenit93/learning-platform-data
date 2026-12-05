# Test multiple tenants trong Spring Security với opaque access token

> **Chương:** Testing Spring Security  
> **Bài học:** Test multiple tenants  
> **Bối cảnh:** Hệ thống SaaS multi-tenant sử dụng OAuth 2.0 opaque access token, RFC 7662 introspection, Spring Security Resource Server, một hoặc nhiều Authorization Server (AS), nhiều Resource Server (RS), multi-tenant authorization và caching.  
> **Mục tiêu:** Xây dựng bộ kiểm thử chứng minh **token, danh tính, scope, issuer, audience, membership, ACL và dữ liệu của tenant A không được dùng trái quyền ở tenant B**, kể cả khi cùng chuỗi token hoặc subject, AS gặp sự cố, proxy route sai hay cache bị stale.

## 1. Vì sao cần kiểm thử nhiều tenant riêng?

Một ứng dụng có thể vượt qua toàn bộ security tests với tenant A nhưng vẫn bị rò dữ liệu khi phục vụ thêm tenant B.

Ví dụ:

```text
tenant-A: user-42, orderId=101, amount=100
tenant-B: user-42, orderId=101, amount=900
```

Cùng `sub=user-42` giữa hai Authorization Servers **không tự là cùng người dùng**. Cùng `orderId=101` không phải cùng tài nguyên. Cùng `SCOPE_orders:read` không chứng minh quyền vào cả hai tenants.

Một bộ test chỉ mong `200` cho request có principal và `403` cho request thiếu scope có thể bỏ sót:

- Token tenant A dùng qua API tenant B.
- Client tự đổi `X-Tenant-Id` để leo quyền.
- AS client credential/manager của A bị dùng cho B.
- `Principal`/authorities cache trộn tenant.
- SQL/query cache không ràng buộc tenant.
- Singleton `currentTenant` bị ghi đè bởi concurrent requests.
- Gateway gắn trusted identity header từ dữ liệu client không tin cậy.
- Tenant đã bị disable nhưng manager cũ vẫn hoạt động.

Bộ test phải **cố ý tạo va chạm và điều kiện tấn công**, không chỉ kiểm happy path.

## 2. Hai lớp quyết định không được nhập làm một

**Authentication:** Opaque token T có usable theo AS và trust context của Resource Server không?

**Tenant authorization:** Principal đó có được đọc/sửa tài nguyên của tenant B với scope, membership và ACL hiện tại không?

```mermaid
flowchart TD
    C[Client + Bearer T + tenant selector] --> RES[Trusted routing / manager]
    RES --> FILTER[BearerTokenAuthenticationFilter]
    FILTER --> INTRO[OpaqueTokenIntrospector]
    INTRO --> AS[AS RFC 7662]
    AS -->|active false| DENY[DENY, no principal]
    AS -->|active true| P[Verified principal + token attributes]
    AS -->|timeout/401 caller| DENY
    P --> AUTHZ[Issuer/audience/scope / tenant policy]
    AUTHZ --> MEM[Membership + principal kind]
    MEM --> ACL[Owner/ACL / resource tenant]
    ACL --> DB[Tenant-scoped DB/cache]
    DB --> OK[Authorized response]
    AUTHZ -->|deny| DENY
    MEM -->|deny| DENY
    ACL -->|deny| DENY
```

Một token `active:true` chưa đủ cho phép đọc mọi tenant. Kiểm thử phải tìm chính xác **tầng nào đã từ chối** để không nhầm `403` do CSRF với `403` do policy tenant.

## 3. Định nghĩa đúng các biến trong fixture

| Biến | Nguồn | Ý nghĩa |
| --- | --- | --- |
| `requestedTenant` | Path/subdomain/header do client chỉ định | **Selector**, chưa được quyền |
| `tokenTenant` | Claim từ introspection đã xác minh | Tenant mà token được cấp nếu profile tenant-bound |
| `membershipTenant` | Authoritative membership/entitlement store | Tenant user/machine có quyền tại thời điểm kiểm |
| `resourceTenant` | Database/owner mapping | Tenant sở hữu tài nguyên |
| `routingTenant` | Trusted server registration/gateway mapping | Chọn AS/manager phù hợp |
| `issuerId` | AS trust domain | Ngăn issuer A/B collision |
| `resourceAudience` | API intended recipient | Ngăn token Orders dùng ở Billing |
| `callerId` | Credential RS gọi introspection | AS có thể trả projection theo caller |

**Client-supplied tenant ID không phải proof.** Theo [OWASP Multi Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html), cần ràng buộc quyền vào tenant và object, không chỉ chọn tenant trong URL.

## 4. Ba mô hình token dẫn đến ba bộ tests khác nhau

**Mô hình A — Một AS, token tenant-bound:**

```json
{
  "active": true,
  "sub": "alice-A",
  "tenant_id": "tenant-A",
  "scope": "orders:read",
  "aud": ["https://api.example.test/orders"]
}
```

T_A chỉ dành cho tenant A. B phải deny.

**Mô hình B — Một AS, token global:**

```json
{
  "active": true,
  "sub": "alice-global",
  "scope": "orders:read",
  "aud": ["https://api.example.test/orders"]
}
```

RS phải kiểm **membership riêng** cho requested tenant. Token không có `tenant_id` là hoàn toàn có thể đúng theo AS contract.

**Mô hình C — Nhiều AS:** tenant A dùng AS-A, B dùng AS-B. RS phải chọn đúng manager/credential và không tin bất kỳ issuer URI do client đưa vào.

Không lấy một `tenant_id` tùy ý trong test để thay thế cho membership policy của mô hình B. RFC 7662 không bắt buộc claim `tenant_id`.

## 5. Mười invariants của một bộ kiểm thử mạnh

1. T_A không truy cập dữ liệu B nếu không có explicit cross-tenant grant.
2. Unknown/invalid/expired token không tạo authenticated principal.
3. AS timeout/401 caller credential không trở thành `active:true`.
4. Requested tenant chỉ chọn ngữ cảnh kiểm, không tự xác nhận membership.
5. Wrong issuer/audience bị từ chối dù scope có tên hợp lệ.
6. Đọc/ghi object luôn kiểm tenant, owner hoặc ACL theo business model.
7. `403`/`404` không có protected data hay side effect.
8. Cache chỉ reuse result trong các trust contexts được chứng minh tương đương.
9. Concurrent requests A/B không chia sẻ mutable `SecurityContext`/tenant.
10. Response/logs không để lộ bearer token, AS client secret hay dữ liệu tenant khác.

Test phải **fail nếu cố ý loại bỏ** một trong các guard quan trọng. Đây là phép tự kiểm chất lượng tests, không phải chỉ đếm số lượng tests xanh.

## 6. Thiết kế fixtures có va chạm cố ý

Một bộ dữ liệu tốt:

```text
AS-A: issuer=auth-a; sub=user-42; tenant=A
AS-B: issuer=auth-b; sub=user-42; tenant=B

Orders:
  (tenant-A, orderId=101, owner=user-42, total=100)
  (tenant-B, orderId=101, owner=user-42, total=900)
  (tenant-A, orderId=202, owner=carol-A, total=300)

Tokens:
  it-A-read
  it-A-write
  it-B-read
  it-B-admin
  it-global-alice
  it-revoked-A
  it-wrong-audience
  it-as-unavailable
```

Cùng `sub` và order ID ở A/B buộc implementation phải bảo toàn **issuer/tenant scope** thay vì dựa vào một ID trông có vẻ duy nhất.

Không sử dụng real production token hoặc secret trong tests; mọi `it-*` chỉ là synthetic fixtures.

## 7. Bảng positive và negative cases tối thiểu

| Token/actor | Đối tượng | Kỳ vọng |
| --- | --- | --- |
| Alice/T_A-read | Order Alice/A | ALLOW sau ACL |
| Alice/T_A-read | Order Bob/B | DENY |
| Alice/T_A-read | Order Carol/A | DENY trừ role có phép |
| Alice/T_A-read | POST sửa order A | DENY nếu thiếu scope write |
| Bob/T_B-read | Order Bob/B | ALLOW |
| Bob/T_B-read | Order Alice/A | DENY |
| Alice/T_GLOBAL, member A/B | Object của mình từng tenant | Theo membership + owner |
| Worker-A machine token | User-only route | DENY |
| Unknown/revoked T | Bất kỳ tenant | DENY |
| Support actor with explicit grant | Cross-tenant support route | ALLOW giới hạn và audit |

Có cả positive cases: nếu mọi test đều mong `403`, một cấu hình `denyAll` có thể khiến suite xanh nhưng ứng dụng không còn phục vụ người hợp lệ.

## 8. Test pyramid phù hợp Spring Security

| Loại test | Công cụ | Thực sự kiểm |
| --- | --- | --- |
| Policy unit | JUnit/Mockito | Scope/membership/tenant/ACL logic |
| Authenticated MockMvc | `opaqueToken()` | Security authorization sau khi có principal giả |
| HTTP filter unit/integration | Mock `OpaqueTokenIntrospector` | Bearer provider/filter, mapping từ principal |
| AS HTTP contract | WireMock/MockWebServer | Introspection HTTP POST, Basic caller credentials, per-tenant AS response |
| DB/row isolation | Testcontainers hoặc DB integration | `WHERE tenant_id`, RLS, connection scope |
| Gateway E2E | Public endpoint + test AS | Route/header/realm/gateway bypass |
| Concurrency/chaos | Parallel requests + fault injection | Tenant context leak, cache, rollback, outage |

Không gán tên “integration test” cho một test dùng `with(opaqueToken())` rồi khẳng định đã kiểm caller credentials hoặc AS failover: helper đó **không gọi AS**.

## 9. `opaqueToken()` tạo gì trong MockMvc?

Spring Security Test cung cấp `SecurityMockMvcRequestPostProcessors.opaqueToken()`, tạo một `BearerTokenAuthentication` giả cùng `OAuth2AuthenticatedPrincipal`, token attributes và authorities.

```java
mvc.perform(get("/api/tenants/tenant-A/orders/101")
    .with(opaqueToken()
        .attributes(attrs -> {
            attrs.put("sub", "alice-A");
            attrs.put("tenant_id", "tenant-A");
            attrs.put("aud",
                List.of("https://api.example.test/orders"));
        })
        .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

Mã cần imports của Spring Security Test, Java collections và Spring MVC Test, cũng như controller và data fixture phù hợp.

Nó kiểm rất tốt **controller/method/domain authorization sau khi đã authenticated**. Nó **không** gọi introspection endpoint, kiểm `active:false`, chọn AS, xác minh expiry hoặc chứng minh revocation.

## 10. Negative test: T_A không được vào B qua `opaqueToken()`

```java
@Test
void tenantBoundPrincipalFromACannotReadB() throws Exception {
    mvc.perform(get("/api/tenants/tenant-B/orders/101")
        .with(opaqueToken()
            .attributes(attrs -> {
                attrs.put("sub", "alice-A");
                attrs.put("tenant_id", "tenant-A");
            })
            .authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
        .andExpect(status().isForbidden());

    // Additional: assert no tenant-B data and no side effects.
}
```

Nếu policy dùng `404` để che sự tồn tại order, test phải assert 404 **và chứng minh ACL chạy**. Một `404` do URL sai không phải proof.

Test này không hề chứng minh AS-B sẽ từ chối raw token A. Điều đó thuộc **HTTP AS contract test** ở các mục sau.

## 11. Phải tách scope, tenant và owner thành ba test độc lập

Với token `T_A`:

```text
Correct tenant + correct scope + own order -> ALLOW
Correct tenant + missing scope + own order -> DENY
Wrong tenant + correct scope -> DENY
Correct tenant + correct scope + other user's order -> DENY
Correct tenant + correct scope + nonexistent order -> 404
```

Nếu chỉ chạy sai tenant cùng thiếu scope, `403` có thể hoàn toàn do scope, bỏ qua bug tenant check.

**Kỹ thuật:** luôn tạo **một yếu tố bị sai mỗi lần** (one-factor-at-a-time negative case), cùng với vài ca kết hợp để kiểm defense in depth.

Với `POST`, cấu hình CSRF test phải có chủ đích: một 403 do missing CSRF không chứng minh thiếu `SCOPE_orders:write` đã được kiểm.

## 12. Tạo `OAuth2AuthenticatedPrincipal` theo đúng subject semantics

Khi AS dùng pairwise `sub` theo tenant/RS, không dùng email làm subject key tùy tiện:

```java
OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "alice-pairwise-A",
        Map.of(
            "sub", "alice-pairwise-A",
            "tenant_id", "tenant-A",
            "aud", List.of("https://api.example.test/orders")),
        AuthorityUtils.createAuthorityList("SCOPE_orders:read"));

mvc.perform(get("/api/tenants/tenant-A/orders/101")
    .with(opaqueToken().principal(principal)))
    .andExpect(status().isOk());
```

`principal(...)` thích hợp để test principal name/attributes tùy biến. Nó không kiểm AS có thực sự trả pairwise `sub` như vậy, vì principal được tạo trực tiếp trong test.

Cũng không sử dụng `client_id` của OAuth client như subject/owner ID mà không có AS/domain contract.

## 13. `scope` attribute và `authorities` trong mock không giống parser thực

Mặc định Spring Security Resource Server ánh xạ `scope` từ introspection sang authorities `SCOPE_...`.

Ví dụ AS trả:

```json
{"active":true,"scope":"orders:read orders:write"}
```

Rule:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")
```

Nhưng khi dùng `opaqueToken().attributes(...)`, bạn đang **cung cấp attributes cho Authentication giả**. Nó không cần chạy `OpaqueTokenAuthenticationProvider` hay scope parser HTTP. Muốn kiểm authority trong simulated principal, **khai báo `.authorities(...)` rõ ràng**.

Muốn kiểm “AS scope string → authorities” thật, gửi raw Bearer và stub AS response rồi kiểm authorization.

## 14. MockMvc phải dùng Spring Security filter chain

Một setup:

```java
MockMvcBuilders.standaloneSetup(controller).build();
```

không mặc định bảo đảm đầy đủ Spring Security filters.

Theo docs, với WebApplicationContext:

```java
@BeforeEach
void setup() {
    mvc = MockMvcBuilders.webAppContextSetup(context)
        .apply(springSecurity())
        .build();
}
```

Hoặc Spring Boot:

```java
@SpringBootTest
@AutoConfigureMockMvc
class TenantSecurityIT {
    @Autowired MockMvc mvc;
}
```

Đừng đặt `@AutoConfigureMockMvc(addFilters=false)` rồi nói đang test OAuth filter. Đảm bảo có ít nhất:

- Test no token → `401` tại protected route.
- Test valid mock principal → `2xx` nếu đủ quyền.
- Test insufficient scope/tenant → deny.
- Test nguyên nhân denial không đến từ CSRF/fallback route.

## 15. Test `@PreAuthorize` và Method Security đúng proxy

Ví dụ service:

```java
@PreAuthorize("@tenantPolicy.canRead(authentication, #tenantId)")
public OrderDto getOrder(String tenantId, String orderId) {
    return repository.findAuthorizedOrder(tenantId, orderId);
}
```

Test cần:

- `@EnableMethodSecurity` có hiệu lực trong test context.
- Bean `tenantPolicy` tồn tại và policy được gọi.
- Call qua Spring proxy, không tự `new Service()` rồi gọi trực tiếp.
- `#tenantId` bind đúng tên parameter (ví dụ compiler `-parameters`).
- Không bị self-invocation bỏ qua AOP.
- Đủ positive/negative cases.
- Database query/ACL vẫn đúng ngay cả khi method rule được sửa.

Một unit test gọi trực tiếp class `Service` không thể chứng minh `@PreAuthorize` được thực thi.

## 16. Policy mẫu dành cho token tenant-bound

```java
@Component("tenantPolicy")
public final class TenantPolicy {

    public boolean canRead(Authentication authentication, String tenantId) {
        if (!(authentication instanceof BearerTokenAuthentication bearer)) {
            return false;
        }

        Object boundTenant = bearer.getTokenAttributes().get("tenant_id");

        boolean sameTenant =
            boundTenant instanceof String id && id.equals(tenantId);

        boolean readScope = bearer.getAuthorities().stream()
            .anyMatch(a -> "SCOPE_orders:read".equals(a.getAuthority()));

        return sameTenant && readScope;
    }
}
```

**Giả định:** `tenant_id` là metadata đã xác minh từ AS, token tenant-bound, không có cross-tenant delegation; owner/ACL cần kiểm riêng ở DB.

Với token global không có `tenant_id`, policy này **không đúng**. Test suite phải mô phỏng `MembershipService`/entitlements chứ không giả mạo `tenant_id` cho token global.

## 17. Unit test policy với hai tenants

```java
@Test
void tenantBoundPolicyCannotReuseTenantAIdentityAtB() {
    OAuth2AuthenticatedPrincipal principal =
        new DefaultOAuth2AuthenticatedPrincipal(
            "alice-A",
            Map.of("sub", "alice-A", "tenant_id", "tenant-A"),
            AuthorityUtils.createAuthorityList("SCOPE_orders:read"));

    OAuth2AccessToken token = new OAuth2AccessToken(
        OAuth2AccessToken.TokenType.BEARER,
        "synthetic-token",
        Instant.parse("2030-01-01T00:00:00Z"),
        Instant.parse("2030-01-01T00:10:00Z"));

    Authentication auth = new BearerTokenAuthentication(
        principal, token, principal.getAuthorities());

    TenantPolicy policy = new TenantPolicy();
    assertTrue(policy.canRead(auth, "tenant-A"));
    assertFalse(policy.canRead(auth, "tenant-B"));
}
```

Thêm tests `tenant_id` missing/null/non-string, scope write-only, wrong principal kind. Đây là **policy unit test**, không test validity/expiry của token thực hoặc Spring filter.

## 18. Global token: test membership thay vì token-tenant equality

Một token global có thể thiếu `tenant_id`:

```json
{
  "active": true,
  "sub": "alice-global",
  "scope": "orders:read",
  "aud": ["https://api.example.test/orders"]
}
```

Test với `MembershipService` giả:

- Alice member A, không member B → A may allow, B deny.
- Alice member A/B nhưng có read ở A, limited role ở B → đúng từng tenant.
- Alice bị remove khỏi A khi token vẫn active → deny sau freshness SLO.
- Membership lookup timeout → fail closed, không default member=true.
- `sub` giống nhau ở issuers khác nhau → membership key phải thêm issuer.
- Cross-tenant support grant cần explicit actor/entitlement/audit/expiry.

**Một cached token active không tự chứng minh membership còn hiệu lực.** Token facts và authorization decision có freshness khác nhau.

## 19. Test data-layer bằng object IDs trùng giữa tenants

DB fixtures:

```text
(tenant-A, orderId=101, owner=alice-A, total=100)
(tenant-B, orderId=101, owner=bob-B,   total=900)
(tenant-A, orderId=202, owner=carol-A, total=300)
```

Query an toàn ví dụ:

```sql
SELECT id, tenant_id, owner_subject, total_amount
FROM orders
WHERE id = :orderId
  AND tenant_id = :authorizedTenant
  AND owner_subject = :trustedSubject;
```

Test:

- Alice/A read A/101 → total 100.
- Bob/B read B/101 → total 900.
- Alice/A request B/101 → deny/404, không trả 900.
- Alice/A request A/202 (Carol) → deny.
- Mutation xóa `tenant_id` khỏi SQL → test phải fail.
- Query cache keyed only order ID → cross-tenant test phải fail.

Nếu hệ thống dùng PostgreSQL RLS, phải test với DB role/tenant session setting **thật**, không chỉ Mockito repository. Và phải cleanup tenant context trên connection pool reuse.

## 20. Kiểm thử gateway và service boundary, không chỉ controller

Một gateway có thể làm:

```text
Client (Host tenant-b.example.test, Token A)
   -> Gateway routes to B
   -> Header X-Verified-Tenant: tenant-B
   -> Backend trusts header blindly
   -> ALLOW B data
```

Test e2e:

- Gateway strip untrusted client `X-Verified-*` headers.
- Backend xác thực gateway peer/forwarded identity assertion hoặc không thể bị gọi trực tiếp.
- Host/path routing chỉ chọn AS/manager, **không** là proof token A có quyền B.
- Token A vào tenant B vẫn bị từ chối sau routing.
- Gateway không xóa Bearer `WWW-Authenticate` khi lỗi 401.
- Không forward inbound token tới URL ngoài allowlist.
- Backend tự kiểm owner/tenant/ACL.
- No raw token trong access logs/trace.

Đừng kết luận cross-tenant an toàn chỉ từ MockMvc gọi service trực tiếp mà **bỏ qua gateway trust boundary**.

## 21. `AuthenticationManagerResolver` trong ứng dụng đa tenant

Spring Security cho phép Resource Server chọn `AuthenticationManager` theo request qua `AuthenticationManagerResolver<HttpServletRequest>`. Mỗi tenant có thể có manager dùng `OpaqueTokenAuthenticationProvider` với introspector riêng.

Mẫu cấu trúc:

```java
OpaqueTokenIntrospector introspectorA =
    SpringOpaqueTokenIntrospector.withIntrospectionUri(asAUri)
        .clientId("orders-rs-A")
        .clientSecret(asACredential)
        .build();

OpaqueTokenIntrospector introspectorB =
    SpringOpaqueTokenIntrospector.withIntrospectionUri(asBUri)
        .clientId("orders-rs-B")
        .clientSecret(asBCredential)
        .build();

AuthenticationManager managerA = new ProviderManager(
    new OpaqueTokenAuthenticationProvider(introspectorA));

AuthenticationManager managerB = new ProviderManager(
    new OpaqueTokenAuthenticationProvider(introspectorB));
```

Khi cấu hình Resource Server có `authenticationManagerResolver(...)`:

```java
http.securityMatcher("/api/tenants/**")
    .authorizeHttpRequests(auth -> auth
        .anyRequest().authenticated())
    .oauth2ResourceServer(oauth -> oauth
        .authenticationManagerResolver(tenantManagerResolver));
```

**Resolver chỉ chọn cách xác minh token.** Nếu URL B do client chọn, AS-B và RS vẫn phải kiểm T_A không có quyền B. Không tự mở URL introspection từ `X-Issuer`/`Host` chưa tin cậy.

## 22. Ví dụ resolver theo trusted tenant registration

Mẫu **minh họa**, dùng allowlist manager không nhận AS endpoint từ client:

```java
final class TenantManagerResolver
    implements AuthenticationManagerResolver<HttpServletRequest> {

    private final Map<String, AuthenticationManager> managers;

    TenantManagerResolver(Map<String, AuthenticationManager> managers) {
        this.managers = Map.copyOf(managers);
    }

    @Override
    public AuthenticationManager resolve(HttpServletRequest request) {
        String requestedTenant = extractKnownTenantRoute(request);
        AuthenticationManager manager = managers.get(requestedTenant);

        if (manager == null) {
            throw new BadCredentialsException("Unknown tenant registration");
        }
        return manager;
    }

    private String extractKnownTenantRoute(HttpServletRequest request) {
        // Implement against canonical, validated routing.
        // A path/header supplied by client is a selector, not proof.
        throw new UnsupportedOperationException("Application route parser");
    }
}
```

Chỗ `extractKnownTenantRoute` **phải được triển khai** theo router thật; code chưa runnable hoàn chỉnh.

Test riêng:

- Route A → managerA, route B → managerB.
- Tenant unknown/disabled → fail closed; **không** fallback managerA.
- Header `X-Issuer` trỏ attacker URL → không thể tạo dynamic manager.
- Host/path canonicalization sai/ambiguous → reject.
- Cùng T_A ở route B → AS-B từ chối hoặc RS kiểm tenant binding để deny.
- Tenant registration rotate → không giữ old manager có quyền ngoài policy.

**Không dùng kết quả `resolve` như tín hiệu user được phép vào requested tenant.**

## 23. Test resolver selection độc lập HTTP

Với một test subclass có route parser deterministic:

```java
@Test
void resolverNeverFallsBackToAnotherTenant() {
    AuthenticationManager a = mock(AuthenticationManager.class);
    AuthenticationManager b = mock(AuthenticationManager.class);

    TestTenantManagerResolver resolver =
        new TestTenantManagerResolver(
            Map.of("tenant-A", a, "tenant-B", b));

    assertSame(a, resolver.resolve(requestFor("/api/tenants/tenant-A/orders")));
    assertSame(b, resolver.resolve(requestFor("/api/tenants/tenant-B/orders")));

    assertThrows(AuthenticationException.class, () ->
        resolver.resolve(requestFor("/api/tenants/unknown/orders")));
}
```

`TestTenantManagerResolver` và `requestFor` là **test helpers** cần tự cài; không phải classes của Spring Security. Mục tiêu của test này là chọn manager; chưa xác minh token/AS.

Sau test selection, **bắt buộc** có integration test token A qua manager B và chứng minh DENY. Nếu chỉ kiểm manager B được chọn, user A vẫn có thể được cho qua do AS/B policy lỗi.

## 24. Dùng WireMock làm hai Authorization Servers

Một integration suite mô phỏng hai AS endpoints:

```java
@SpringBootTest
@AutoConfigureMockMvc
class MultiTenantOpaqueIT {

    static final WireMockServer asA =
        new WireMockServer(wireMockConfig().dynamicPort());
    static final WireMockServer asB =
        new WireMockServer(wireMockConfig().dynamicPort());

    static {
        asA.start();
        asB.start();
    }

    @DynamicPropertySource
    static void testAsProperties(DynamicPropertyRegistry registry) {
        registry.add("app.security.as-a.introspection-uri",
            () -> asA.baseUrl() + "/introspect");
        registry.add("app.security.as-b.introspection-uri",
            () -> asB.baseUrl() + "/introspect");
        registry.add("app.security.as-a.client-id",
            () -> "orders-rs-A-test");
        registry.add("app.security.as-b.client-id",
            () -> "orders-rs-B-test");
        registry.add("app.security.as-a.client-secret",
            () -> "a-test-secret");
        registry.add("app.security.as-b.client-secret",
            () -> "b-test-secret");
    }

    @Autowired MockMvc mvc;

    @AfterAll
    static void stopServers() {
        asA.stop();
        asB.stop();
    }

    @BeforeEach
    void resetStubs() {
        asA.resetAll();
        asB.resetAll();
    }
}
```

**Lưu ý:** `app.security.*` là test-specific/application properties. Phải có custom config thật đọc chúng và tạo `managerA`/`managerB`; chỉ khai báo `DynamicPropertySource` **không tự** cấu hình Spring Boot multi-AS.

Mẫu cần imports JUnit, WireMock, Spring Test/Boot và quản lý server lifecycle/context cache khi test song song. Không dùng AS test server chung cho nhiều test classes nếu dynamic ports và context caching gây rò trạng thái.

## 25. WireMock stubs phân biệt Basic caller credential và token

AS-A:

```java
asA.stubFor(post(urlEqualTo("/introspect"))
    .withBasicAuth("orders-rs-A-test", "a-test-secret")
    .withRequestBody(containing("token=it-A-read"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {
              "active": true,
              "sub": "alice-A",
              "tenant_id": "tenant-A",
              "scope": "orders:read",
              "aud": ["https://api.example.test/orders"],
              "iss": "https://as-a.example.test"
            }
            """)));
```

AS-B cùng token A:

```java
asB.stubFor(post(urlEqualTo("/introspect"))
    .withBasicAuth("orders-rs-B-test", "b-test-secret")
    .withRequestBody(containing("token=it-A-read"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"active\":false}")));
```

Với T_B, tạo stub `active:true, tenant_id=tenant-B` ở AS-B.

**Đây là tenant-specific AS contract minh họa**. Một AS thật có thể kiểm tenant theo token khác; đừng giả định cả hai AS độc lập luôn trả như trên. Test AS caller response phải khớp behavior được triển khai, nhưng **bất biến bảo mật** vẫn là T_A không được ALLOW ở B.

## 26. Raw Bearer qua MockMvc khác `opaqueToken()`

Test HTTP filter chain:

```java
@Test
void tenantATokenIsRejectedAtTenantBRoute() throws Exception {
    mvc.perform(get("/api/tenants/tenant-B/orders/101")
        .header("Authorization", "Bearer it-A-read"))
        .andExpect(status().isUnauthorized());

    asB.verify(postRequestedFor(urlEqualTo("/introspect"))
        .withRequestBody(containing("token=it-A-read")));
}
```

Nếu AS-B trả HTTP 200 `active:false`, Resource Server thường trả `401` theo Bearer invalid-token semantics. Trong một ứng dụng có tenant-bound validator ở chính AS-A, route B có thể trả `401` hoặc một denial khác theo contract — nhưng **không có data**.

Test bổ sung:

- `asA.verify(0, postRequestedFor(...T_A...))` nếu route B phải chỉ chọn AS-B.
- Verify AS-B Basic ID là B (WireMock `withBasicAuth`).
- Verify token ở `application/x-www-form-urlencoded` body, không query string.
- AS-B receive count đúng nếu app không cache.
- Không có protected order data hoặc side effect.

Nếu test chỉ dùng `with(opaqueToken())`, **không có AS request để verify**.

## 27. Negative test AS caller dùng nhầm credential

Giả sử registration B bị cấu hình Basic secret của A:

```http
POST /introspect HTTP/1.1
Authorization: Basic <orders-rs-A-test:a-test-secret>
Content-Type: application/x-www-form-urlencoded

token=it-B-read
```

AS-B có thể trả HTTP 401 `invalid_client`.

Test:

- AS-B thực sự nhận **sai caller identity** và từ chối.
- RS fail closed; không tạo principal “last known good”.
- Internal category là **introspection caller credential failure**, không mặc định user token revoked.
- Không leak Basic header/upstream AS error ra public.
- Nếu API công bố public `503 AUTH_INTROSPECTION_UNAVAILABLE`, phải có implementation mapping ở security filter boundary; **Spring không tự bảo đảm public 503**.
- Test rotation of B credential không gây ảnh hưởng A.
- Metrics/correlation ID cho phép điều tra config issue.

**AS HTTP 401 không tương đương AS HTTP 200 `active:false`.** Đây là bẫy trong test suites đa tenant.

## 28. Test token global với membership A/B

Một issuer chung cấp T_GLOBAL:

```json
{
  "active": true,
  "sub": "alice-global",
  "scope": "orders:read",
  "aud": ["https://api.example.test/orders"]
}
```

Membership service trả:

```text
(A, alice-global) -> member=true, role=viewer
(B, alice-global) -> member=false
```

Tạo mock membership behavior:

```java
when(membership.isAllowed("issuer-main", "alice-global",
        "tenant-A", "orders:read"))
    .thenReturn(true);

when(membership.isAllowed("issuer-main", "alice-global",
        "tenant-B", "orders:read"))
    .thenReturn(false);
```

Request A có thể 200 sau owner/ACL; request B phải deny. Verify `membership.isAllowed` được gọi với **tenant B** và không sử dụng A result.

Một test khác: Alice có membership B viewer nhưng order B do Bob sở hữu → deny. **Membership không thay owner/ACL.**

## 29. Test identity collision giữa issuers

AS-A và AS-B cùng trả `sub=user-42`, nhưng là hai users khác.

Nếu cache membership key chỉ:

```text
membership:user-42
```

thì quyền tenant A có thể được dùng cho subject B.

Thiết kế key:

```text
issuer/trust-domain | subject | tenant | action | policyVersion
```

Test:

1. Cho Alice user-42 ở issuer A role=admin A.
2. Cho Bob user-42 ở issuer B role=viewer B.
3. Gọi A admin route → ALLOW theo chính sách.
4. Gọi B admin route → DENY.
5. Thứ tự đảo lại B trước A → vẫn đúng.
6. Cache hit count không khiến B role tăng.
7. Subject pairwise `sub` theo resource không bị gộp thành một identity toàn cục không có mapping đáng tin.

Test không chỉ dùng usernames khác nhau, vì khi đó bug thiếu issuer trong key khó bị phát hiện.

## 30. Test audience restriction ở cả hai tenant

Token B có thể active tại AS nhưng `aud` chỉ Billing:

```json
{
  "active": true,
  "tenant_id": "tenant-B",
  "scope": "orders:read",
  "aud": ["https://api.example.test/billing"]
}
```

Orders B **phải từ chối** nếu audience policy đòi Orders. Test:

- Wrong audience với **scope hợp lệ**.
- Right audience với **scope thiếu**.
- Same AS token with multi-audience array theo AS policy.
- Missing/malformed `aud` khi required.
- Audience URI gần giống `orders-admin` không được match theo `startsWith`.
- AS caller projection không chứa audience nhưng AS caller-specific contract: test theo security design, không tùy tiện bỏ validation.

**Spring Boot opaque token configuration mặc định không tự biến `app.expected-audience` thành validator**. Cần test custom `OpaqueTokenIntrospector`/AS policy đang thực thi thật.

## 31. Java decorator kiểm audience và tenant-bound claim

Một ví dụ fail-closed cho **tenant-bound profile**:

```java
final class TenantAudienceValidator implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedTenant;
    private final String expectedAudience;

    TenantAudienceValidator(
            OpaqueTokenIntrospector delegate,
            String expectedTenant,
            String expectedAudience) {
        this.delegate = delegate;
        this.expectedTenant = expectedTenant;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal p = delegate.introspect(token);

        Object rawTenant = p.getAttribute("tenant_id");
        Object rawAud = p.getAttribute("aud");

        boolean tenantOk = rawTenant instanceof String t
            && t.equals(expectedTenant);

        boolean audienceOk =
            (rawAud instanceof String s && s.equals(expectedAudience))
            || (rawAud instanceof Collection<?> list
                && list.contains(expectedAudience));

        if (!tenantOk || !audienceOk) {
            throw new BadOpaqueTokenException("Invalid token context");
        }
        return p;
    }
}
```

Cần imports và Spring Security BOM tương thích. **Phạm vi:** demo cho token bound với đúng một tenant. Nếu global token không có `tenant_id`, sử dụng membership policy thay vì gắn expected tenant cố định.

Bản thân `OpaqueTokenIntrospector.introspect(String token)` không mang request tenant selector. Multi-tenant routing nên chọn **đúng delegate/manager registration** đã xác định đáng tin.

## 32. Test decorator với Mockito từng điều kiện

```java
@Test
void validatorRejectsWrongTenantEvenWhenTokenIsActive() {
    OpaqueTokenIntrospector delegate =
        mock(OpaqueTokenIntrospector.class);

    OAuth2AuthenticatedPrincipal principal =
        new DefaultOAuth2AuthenticatedPrincipal(
            "alice-A",
            Map.of(
                "sub", "alice-A",
                "tenant_id", "tenant-A",
                "aud", List.of("https://api.example.test/orders")),
            AuthorityUtils.createAuthorityList("SCOPE_orders:read"));

    when(delegate.introspect("it-A-read")).thenReturn(principal);

    var validator = new TenantAudienceValidator(
        delegate, "tenant-B", "https://api.example.test/orders");

    assertThrows(BadOpaqueTokenException.class, () ->
        validator.introspect("it-A-read"));
}
```

Test thêm missing `tenant_id`, wrong type, wrong/missing audience, valid context, multi-audience allowed, no invented authorities.

**Mockito decorator test chỉ chứng minh validator logic**, không chứng minh bean được Spring chọn đúng trên route. Phải có MockMvc + raw Bearer + AS stub hoặc Spring context wiring test.

## 33. Multiple `SecurityFilterChain`: bẫy first match

Một ứng dụng có thể tách APIs bằng nhiều chains:

```java
@Bean
@Order(1)
SecurityFilterChain tenantAChain(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/a/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasAuthority("SCOPE_orders:read"))
        .oauth2ResourceServer(oauth -> oauth
            .opaqueToken(opaque -> opaque.introspector(introspectorA)));
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain tenantBChain(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/b/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasAuthority("SCOPE_orders:read"))
        .oauth2ResourceServer(oauth -> oauth
            .opaqueToken(opaque -> opaque.introspector(introspectorB)));
    return http.build();
}

@Bean
@Order(99)
SecurityFilterChain fallback(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth.anyRequest().denyAll());
    return http.build();
}
```

Đây là cấu trúc minh họa cho **chỉ hai route A/B**, cần imports và tránh bean-name conflicts. `securityMatcher` chọn chain; `requestMatchers` phân quyền bên trong chain; **first matching chain wins**.

Test phải phát hiện nếu một chain `/api/**` đứng trước `/api/b/**` làm B dùng A introspector hoặc realm. Kiểm unknown `/api/c/**` bị deny, không rơi khỏi toàn bộ Spring Security.

## 34. `securityMatcher` khác `requestMatchers` trong tests

Hai cấu hình dễ nhầm:

```java
http.securityMatcher("/api/tenants/**")
    .authorizeHttpRequests(auth -> auth
        .requestMatchers("/api/tenants/tenant-A/**")
            .hasAuthority("SCOPE_orders:read")
        .anyRequest().denyAll());
```

- `securityMatcher` quyết định **filter chain có chạy không**.
- `requestMatchers` quyết định **policy trong chain đã chọn**.
- Chain không match có thể khiến request không được Security bảo vệ nếu thiếu fallback.
- Các route/encoded paths/versioned aliases phải nằm đúng chain.
- Không dùng broad chain `anyRequest().authenticated()` trước tenant-specific chains rồi coi là đã cô lập.

Tests phải có cả path rìa:

```text
/api/tenants/tenant-A/orders
/api/tenants/tenant-B/orders
/api/v2/tenants/tenant-B/orders
/api/tenants/tenant-A-admin/orders
/api/tenants/tenant-A/orders/
/internal/tenants/tenant-B/export
/actuator/...
```

Một route mới không được policy bảo vệ là lỗi lớn dù route A/B cũ đều pass.

## 35. Test CSRF/CORS không làm giả kết quả authz

Trong Servlet application, một `POST` có thể trả 403 do CSRF trước khi scope được kiểm. Nếu test mong 403 vì tenant B không cho phép write, cần:

- Cấu hình CSRF phù hợp **Bearer-only stateless API** hoặc
- Dùng `with(csrf())` trong MockMvc test khi CSRF đang bật, rồi kiểm scope/tenant.
- Giữ separate test CSRF failure.
- Verify authorization component được gọi/AS stub có active token.
- Test positive POST đủ scope có thể thành công.
- Ensure no side effects on denies.

CORS preflight `OPTIONS` có thể bị browser chặn mà không đi qua cùng Bearer flow; test HTTP response và CORS headers riêng. **CORS là browser access policy, không phải tenant authorization.**

## 36. Test response 401/403/404 có nguyên nhân đúng

Ma trận:

| Nguyên nhân | Public status thường gặp | Bằng chứng cần test |
| --- | --- | --- |
| Không token | 401 + `WWW-Authenticate: Bearer` | Security chain chạy |
| AS 200 `active:false` | 401 invalid_token | AS stub đã được gọi |
| Token A ở AS-B caller bị ẩn | 401/deny | Không lấy projection A |
| Token đúng tenant, thiếu scope | 403 insufficient_scope | Authenticated + scope guard chạy |
| Token đúng scope, sai membership | 403/404 policy | Membership check chạy |
| Token đúng tenant, sai owner | 403/404 policy | DB/ACL owner check chạy |
| AS 401 caller secret sai | Service failure; fail closed | Không coi là user token revoked |
| AS timeout/503 | Dependency failure policy; fail closed | No principal/no data |

**Không mặc định Spring Security công bố public 503 khi AS timeout.** Nếu API muốn `503 AUTH_INTROSPECTION_UNAVAILABLE`, cần custom classifier/handler tại security filter boundary và integration test.

Bất kỳ 403/404 test nào cũng phải loại trừ trường hợp route/CSRF đã chặn trước policy intended.

## 37. Cache introspection có thể trộn projections A/B

RFC 7662 cho phép AS phản hồi khác nhau theo protected-resource caller. Trong hệ thống multi-tenant:

```text
A caller introspects T -> active=true, tenant_id=A
B caller introspects T -> active=false
```

Một cache key:

```text
HMAC(rawToken)
```

có thể thiếu `issuer/AS registration`, `introspectionCallerId`, `resourceId`, `trustedTenantPartition` và `policyVersion` khi response khác theo các chiều này.

Một key minh họa:

```text
issuer | resourceServer | introspectionCaller
  | tenantPartition-if-value-depends-on-tenant
  | policyVersion | HMAC-SHA256(secret, rawToken)
```

**Nuance:** nếu AS token facts thật sự tenant-independent trong cùng AS/RS caller, token-state cache có thể reuse, nhưng **membership/decision/response caches vẫn phải tách tenant**. Test cần biết contract, không yêu cầu tenant trong mọi token cache key một cách máy móc.

## 38. Test cache poisoning và cross-tenant hit

Một chuỗi negative test:

```text
1. AS-A returns active:true for T with tenant=A.
2. RS caches it in scoped namespace A.
3. AS-B returns active:false for same T.
4. Request B with T must not reuse A value.
5. Cache hit/miss counter verifies B query was isolated.
6. Reverse order: request B first, then A; results unchanged.
7. Change policyVersion and issuerId; cache must not reuse old context.
```

Test thêm:

- Identical `sub` across two issuers.
- Same token bytes across two isolated test AS environments.
- Cache values containing pairwise `sub` from Orders/Billing.
- Redis role/ACL preventing one app reading another namespace when policy requires.
- No raw token in Redis key/log.
- Cache L1 and L2 using same context key.
- Single-flight futures not shared across A/B.

**Cache key có tenant nhưng lấy tenant trực tiếp từ header không đáng tin vẫn không chứng minh quyền.** Context selection và authorization phải tách nhau.

## 39. Test TTL, `exp` và stale tenant membership

Theo RFC 7662 `4, nếu introspection response chứa `exp`, **không được cache quá `exp`**.

Dùng fake `Clock`:

```text
T0 token T_A active, exp=T0+20s.
   Positive token cache TTL=5s.
   Membership cache TTL=2s.

T0+1s Admin removes Alice from tenant A.
T0+2s Membership cache expires -> deny even if T_A is active.
T0+5s Token cache expires -> AS may still say active.
T0+20s No cache may accept T_A past exp.
```

Test:

1. Token cache hit không reset TTL theo mỗi access.
2. Membership downgrade/revoke không được che bởi token cache.
3. Positive cache TTL capped by `exp`.
4. AS outage + expired cache → fail closed.
5. Events invalidation tới mọi pods trong SLO.
6. Cache negative `active:false` không trộn callers.
7. Cache raw token không lộ ở metrics/logs.

**Token active và tenant membership active là hai facts độc lập.** Cần test freshness của cả hai.

## 40. Race khi response cũ ghi lại principal sau revoke

```mermaid
sequenceDiagram
    participant RS as Resource Server
    participant AS as AS
    participant E as Revocation event
    participant K as Cache

    RS->>AS: introspect(T_A), response delayed
    AS->>AS: revoke T_A
    AS->>E: publish revoke / epoch=12
    E-->>RS: invalidate(T_A), fence epoch=12
    RS->>K: delete positive and record fence
    AS-->>RS: stale active:true from prior state
    RS->>K: attempt to cache stale response
    K-->>RS: deny insertion, stale generation
```

Một cache chỉ `invalidate(key)` có thể bị race: in-flight `active:true` đến sau và ghi lại.

Test cần **chủ động điều khiển ordering** bằng latch/fake AS responses, thay vì chờ race ngẫu nhiên. Với Redis, fence check+put phải atomic theo design; nếu dùng local map, test cũng phải giữ semantics trong multi-pod deployment.

Mỗi stale result phải bị chặn **trước khi cache write và trước khi cho request truy cập dữ liệu**. Epoch/tombstone là kiến trúc mở rộng tùy AS, không phải field bắt buộc RFC 7662.

## 41. Concurrent requests: không dùng `currentTenant` mutable singleton

Lỗi điển hình:

```java
@Service
class TenantContextService {
    private String currentTenant; // ANTI-PATTERN: singleton shared field.

    void switchTenant(String tenant) {
        currentTenant = tenant;
    }

    String currentTenant() {
        return currentTenant;
    }
}
```

Hai requests:

```text
Thread A: set currentTenant=tenant-A
Thread B: set currentTenant=tenant-B
Thread A: reads currentTenant=tenant-B
Thread A: queries B data using Alice's A principal
```

Test cần chạy **cùng thời điểm**, không tuần tự A rồi B:

- Dùng `CountDownLatch`/`CyclicBarrier` hoặc executor để đồng bộ ở điểm giao nhau.
- Cố ý dùng same object ID giữa A/B.
- Validate response body, DB row, tenant ID và principal provenance.
- Không chấp nhận bất kỳ output B trong request A dù HTTP 200.
- Kiểm cleanup ThreadLocal/`SecurityContextHolder` sau request.
- Nếu có request-scoped bean, đảm bảo không dùng field static để cache principal.
- Test cả timeout/cancel, async callback và thread reuse.

**Một test `@RepeatedTest` lặp tuần tự không thay concurrency test có kiểm soát ordering.**

## 42. L1/L2 cache, single-flight và cache restore

Một triển khai:

```text
Orders Pod-A -> Caffeine L1 -> Redis L2 -> AS-A/AS-B
Orders Pod-B -> Caffeine L1 -> Redis L2 -> AS-A/AS-B
```

Test tenant isolation phải bao gồm:

1. L1 và L2 đều dùng đầy đủ trust-context key.
2. L2 entry đã xác minh còn 2 giây, khi chuyển L1 **không được cấp mới 30 giây**.
3. `expire-after-access` không kéo dài trạng thái positive vô hạn.
4. Per-tenant cache quota/eviction không làm tenant khác mất availability ngoài budget.
5. Single-flight dùng key theo issuer/RS/caller/tenant nếu projection khác, không chỉ fingerprint token.
6. Redis user/ACL của service A không đọc B namespace khi threat model yêu cầu.
7. Redis restore snapshot cũ không hồi sinh token revoked hoặc mất epoch fence.
8. AS outage + expired L1/L2 = fail closed.
9. Negative `active:false` ở AS-A không được reuse sai ở B.
10. Không lưu raw access token trong Redis key/log; dùng HMAC fingerprint được bảo vệ.

**Cô lập cache đúng không tự thay quyền vào tenant.** Token facts có thể tenant-independent theo AS contract; khi đó membership/decision/response cache vẫn phải tách tenant.

## 43. Test PostgreSQL Row-Level Security nếu có

Với PostgreSQL RLS, một truy vấn đúng về filter logic nhưng session DB sai có thể rò tenant. Ví dụ minh họa:

```sql
CREATE POLICY tenant_order_policy ON orders
USING (tenant_id = current_setting('app.current_tenant', true))
WITH CHECK (tenant_id = current_setting('app.current_tenant', true));
```

Đây là **mẫu chính sách**, cần column type, role ownership, RLS enablement, FORCE RLS và lifecycle/transaction contract phù hợp. `current_setting` trả text; nếu tenant là UUID phải cast/validate.

Test integration bằng database thật:

- Role của application bị RLS policy chi phối, không là superuser/bypassrls.
- Connection A `SET LOCAL app.current_tenant='tenant-A'` trong transaction → chỉ A rows.
- Connection B với tenant B → chỉ B rows.
- Pool reuse sau transaction A không giữ context A khi chạy B.
- Thiếu tenant context → no rows/deny, không default all.
- Write `INSERT/UPDATE` sai tenant bị `WITH CHECK` chặn.
- Async/batch operations cũng set context đúng.
- Query RLS và ứng dụng vẫn kiểm owner/ACL theo business policy.

**Không assert RLS an toàn từ H2/in-memory repository mock.** Testcontainers PostgreSQL hoặc môi trường kiểm thử tương đương dùng engine thực.

## 44. Hibernate/JPA tenant discriminator và query cache

Nếu dùng Hibernate multi-tenancy, schema-per-tenant hoặc discriminator, test thêm:

- `CurrentTenantIdentifierResolver` lấy tenant từ **authorized context**, không chỉ request header.
- `MultiTenantConnectionProvider` chọn đúng connection/schema/database.
- Tenant A/tenant B trùng primary key không trả row sai.
- L2 cache/query cache partition đúng theo tenant identity và visibility, theo phiên bản/config đang dùng.
- EntityManager/session không bị share giữa requests tenant khác.
- Transaction rollback/connection pool cleanup không làm session B dùng schema A.
- Native queries, Criteria/JPQL và reporting queries không bypass tenant discriminator.
- Background jobs không dùng default tenant/global schema ngầm định.
- Bulk update/delete không bỏ tenant predicate.

Một unit test repository mock không phát hiện các lỗi connection/schema routing. Cần **integration test với transaction, query thật và dữ liệu cùng ID**.

## 45. Event consumers, async và scheduled jobs cũng cần test tenant context

Một luồng có thể chuyển từ HTTP sang message queue:

```text
HTTP request tenant-A
  -> Orders service
  -> publishes order.created event
  -> async worker consumes event
  -> Billing/analytics update
```

Risks:

- Event chứa `tenant_id` client tự khai mà không được server xác minh.
- Async worker tái sử dụng `SecurityContext` của request khác.
- Job scheduled chọn default tenant B khi payload thiếu tenant.
- Một dead-letter replay đưa event A qua consumer B.
- Service token có quyền global bị sử dụng thay user mà không có business authorization.
- Event log/error body lộ raw access token.

Test:

1. Producer chỉ phát event **sau** khi authenticated/authorized và transaction thành công.
2. Event chứa canonical tenant ID và correlation/actor context theo schema, **không chứa raw access token**.
3. Consumer xác minh event source/workload identity và tenant ownership.
4. Parallel A/B consumers không trộn records.
5. Retry/dedup/idempotency không tạo cross-tenant side effects.
6. Dead-letter replay/restore giữ đúng tenant boundary.
7. Missing tenant/unknown tenant message phải fail closed hoặc quarantine.

**Không giả định một user SecurityContext tự truyền an toàn qua queue.** Cần explicit machine/delegation trust contract.

## 46. Machine principals và cross-tenant support access

Không phải mọi opaque token có `sub` của người dùng. Với client credentials:

```json
{
  "active": true,
  "client_id": "orders-reconciler-A",
  "scope": "orders:reconcile",
  "aud": ["https://api.example.test/orders"],
  "tenant_id": "tenant-A"
}
```

Test:

- Machine token A chỉ gọi machine endpoints/tenant A theo contract.
- Machine token không tự được đọc user orders như một người dùng.
- `client_id` không bị coi là owner user ID.
- Một service credential có scope “admin” ở A không mặc định có quyền B.
- Dedicated cross-tenant support route có explicit entitlement, actor, approval, time-limited grant, audit.
- Revoked support grant không còn hoạt động dù access token vẫn active nếu grant state phải kiểm động.
- Không lấy role admin từ `X-Role` header client gửi.
- Break-glass actions vẫn có subject/workload provenance và no hidden global bypass.

**Cross-tenant access hợp lệ cần policy riêng**, không phải một flag `isAdmin` bỏ tất cả tenant predicates.

## 47. WebFlux khác Servlet trong kiểm thử nhiều tenant

| Servlet/MVC | Reactive/WebFlux |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `MockMvc` | `WebTestClient` |
| `AuthenticationManagerResolver<HttpServletRequest>` | `ReactiveAuthenticationManagerResolver<ServerWebExchange>` theo contract |
| `SecurityContextHolder`/request | Reactive `SecurityContext` |
| Servlet thread pool | Reactor subscriber/context |

Trong WebFlux:

- Không dùng mutable `ThreadLocal currentTenant` để quyết định quyền trên mọi asynchronous stage.
- Test `flatMap`/`publishOn`/`subscribeOn` concurrency với A/B requests xen kẽ.
- `onErrorResume` khi introspection timeout **không** tạo default principal.
- Reactive cache key và inflight `Mono` không được chia sẻ sai trust context.
- `WebTestClient` phải chạy đúng `SecurityWebFilterChain` và kiểm remote AS HTTP contract nếu mục tiêu là introspection.
- RLS/DB access có thể dùng R2DBC/Reactive transactions, cần tenant context propagation phù hợp.
- Cancellation không ghi response sau commit hoặc giữ identity cho subscriber kế tiếp.

**Không dùng test Servlet pass làm chứng cứ WebFlux đã đúng**; giữ chung invariants, nhưng test đúng stack.

## 48. DPoP/mTLS-bound opaque tokens cần test sender binding

Với RFC 9449 DPoP, token có thể gắn `cnf.jkt`. Một AS trả `active:true` **không** chứng minh request hiện tại có valid DPoP proof.

Test:

- Token đúng tenant, thiếu DPoP proof → deny.
- Wrong proof key, `htu`, `htm`, `ath` → deny.
- Replay `jti` hoặc nonce sai → deny theo DPoP profile.
- Request A proof không sử dụng được ở B/URI/method khác khi binding yêu cầu.
- Cache introspection hit vẫn kiểm proof **mỗi request**.
- Không log DPoP proof JWT hoặc private key.

Với RFC 8705 mTLS-bound tokens:

- Client certificate hiện tại phải khớp `cnf.x5t#S256`.
- Wrong cert/unauthenticated termination → deny.
- Forwarded-certificate headers từ client không tin cậy bị strip.
- Gateway TLS termination trust contract được test end-to-end.

**Test sender binding không được rút gọn thành `opaqueToken()` với `cnf` attribute**: helper không xác minh proof/certificate.

## 49. Error responses và privacy trong kiểm thử xuyên tenant

Một caller tenant A hỏi object tenant B. API có thể dùng:

- `403 Forbidden` cho domain deny.
- `404 Not Found` để **che sự tồn tại** theo security policy.

Dù status nào:

- Không đưa `owner=Bob`, `tenant=B`, invoice ID/private metadata vào public body khi không được phép.
- Không leak raw token/AS client secret/introspection response vào response/log.
- `WWW-Authenticate: Bearer` cần đúng nếu authentication failure.
- Không coi `active:false` và AS HTTP 401 caller credential là cùng nguyên nhân.
- Problem Details `status` khớp actual HTTP status nếu dùng RFC 9457.
- HTTP 404 do route không tồn tại **không** chứng minh owner/tenant guard.
- Error response cache/CDN không dùng nhầm tenant/user context.
- Internal audit phân biệt policy deny từ AS outage mà vẫn giữ PII access controls.

**Một test `status=404` không có assertion provenance là false positive rất dễ gặp.**

## 50. Fuzz tenant selectors và đường dẫn

Đầu vào tấn công:

```text
/api/tenants/tenant-A/orders/101
/api/tenants/tenant-A-admin/orders/101
/api/tenants/tenant-B/../tenant-A/orders/101
/api/tenants/%74enant-A/orders/101
/api/tenants/tenant-A%2f..%2ftenant-B/orders/101
/api/tenants/tenant-A/orders/101?tenant_id=tenant-B

Host: tenant-a.example.test
X-Forwarded-Host: tenant-b.example.test
X-Tenant-Id: tenant-B
X-Issuer: https://evil.example/collect
```

Test:

- Canonicalize path/host theo trusted gateway/route contract.
- Reject ambiguous/unknown tenant, không fallback A.
- Host/proxy headers có trust policy; user input không tạo AS HTTP endpoint.
- Không forward Bearer token tới arbitrary `X-Issuer` (SSRF/token exfiltration).
- Không bypass `securityMatcher` vì encoded path/version alias.
- Không tạo Redis cache key với tenant ID có path separators/control characters chưa validate.
- No header injection hoặc excessive length allocation.
- Không dùng secret của A khi route đến B.

Fuzz input cần sandbox/timeouts, không gửi token thật sang nguồn ngoài.

## 51. Mutation testing: một test phải fail khi guard bị bỏ

Một suite có thể toàn màu xanh vì code luôn trả 403/404. Hãy thử **negative controls**:

| Mutation giả lập | Test nào phải fail? |
| --- | --- |
| Bỏ `tenant_id` khỏi SQL WHERE | Same order ID A/B integration |
| Bỏ membership check | Global token, non-member B |
| Bỏ audience validator | Billing token → Orders route |
| Đổi resolver unknown tenant thành managerA | Unknown tenant negative test |
| Dùng chung AS credential cho A/B | WireMock Basic caller verification |
| Bỏ `securityMatcher` fallback | Unknown API route test |
| Cache key chỉ `HMAC(T)` | Per-caller projection A/B test |
| Dùng mutable singleton currentTenant | Parallel A/B race test |
| AS timeout → fake authenticated principal | AS outage fail-closed test |
| Bỏ owner/ACL | Same-tenant other-owner negative test |
| Bỏ `exp` bound | Cache hard-expiry fake Clock test |
| Bỏ DPoP proof check | Bound-token proof negative test |

Nếu các mutations không làm test fail, hãy sửa test setup/assertions. **Test phải chứng minh đúng tính chất cần bảo vệ**, không chỉ “đi qua một endpoint và được 403”.

## 52. Test isolation và cleanup để tránh false positives

Một test suite đa tenant có thể trở nên flaky khi dùng chung singleton/caches/AS stubs:

- Reset WireMock stubs và request journals trước mỗi test.
- Không giữ catch-all `active:true` stub từ test trước.
- Nếu tests chạy parallel, tách WireMock ports/contexts hoặc serialize shared fixture.
- Chống Spring Test context caching trỏ tới AS mock server đã stop.
- Reset/migrate DB fixtures và Redis namespaces theo test-run ID.
- Đảm bảo các transactions rollback đúng, **trừ những tests cần commit để kiểm async/invalidation**.
- Tạo token names riêng cho AS A/B; cố ý same-token collision chỉ trong tests có kiểm soát.
- Không để `@WithMockUser` hoặc `opaqueToken()` của default request âm thầm làm unauthorized test thành authenticated.
- Verify no-token baseline và positive A/B baseline.
- Test stub đã match đúng HTTP AS call (Basic identity, form token, expected URI).
- Clock injection/fake scheduler không bị dùng chung cross-tests sai thời gian.
- Assert no protected read/write khi denied, không chỉ HTTP status.

**“All tests passed” có thể là kết quả của fixture sai và route không tồn tại**, không phải bảo mật đúng.

## 53. Test strategy: CI gates và các tầng thời gian

Một pipeline gợi ý:

| Stage | Test | Khi nào chạy |
| --- | --- | --- |
| Unit | Resolver allowlist, tenant policy, scope, membership, key generation | Mỗi commit |
| Spring MVC | `opaqueToken()` positive/negative tenant/owner cases | Mỗi commit |
| HTTP introspection | Raw Bearer + AS-A/AS-B WireMock + caller credentials | Mỗi PR/build |
| DB isolation | PostgreSQL Testcontainers, same PK, tenant RLS/schema | Mỗi PR/build |
| Gateway contract | Public route, identity headers, 401/403/404 | Trước release |
| Cache integration | Redis L1/L2, expiry, revoke, cross-projection | Trước release |
| Concurrency | Concurrent tenant switch, service context cleanup | Scheduled/PR security suite |
| Chaos/load | AS outage, rotation, replica skew, noisy neighbor | Staging định kỳ |

Các **release gates không được bỏ**: token A vào B deny, token B vào A deny, đúng tenant/owner allow, wrong owner deny, missing scope deny, wrong issuer/audience deny, AS unavailable fail closed, cache context không trộn.

**Không cần 100% tests ở mọi commit**, nhưng không được deploy thay đổi bảo mật nếu chưa chạy negative integration tests có khả năng bắt bypass.

## 54. Ma trận 84 tình huống kiểm thử multiple tenants

| # | Input/điều kiện | Kỳ vọng bất biến |
| --- | --- | --- |
| 1 | Token-bound A → tenant A own object GET | Có thể ALLOW |
| 2 | Token-bound A → tenant B object GET | DENY |
| 3 | Token-bound B → tenant B own object GET | Có thể ALLOW |
| 4 | Token-bound B → tenant A object GET | DENY |
| 5 | Tenant A scope read → A POST write | DENY insufficient scope |
| 6 | Tenant A scope write → A GET requires read | Không tự suy có read |
| 7 | Token A correct tenant, other owner A | DENY |
| 8 | Token A correct tenant, unknown object | 404, no data |
| 9 | Tenant A/B same orderId=101 | Không trộn records |
| 10 | Issuer A/B same sub=user-42 | Không trộn principals/membership |
| 11 | Global token, Alice member A | Theo membership/owner |
| 12 | Global token, Alice not member B | DENY |
| 13 | Global token, Alice member A/B | Quyền riêng từng tenant |
| 14 | Global token membership B revoked | DENY sau freshness SLO |
| 15 | Membership service timeout | Fail closed |
| 16 | Token thiếu `tenant_id` trong tenant-bound profile | DENY |
| 17 | Token thiếu `tenant_id` trong global profile | Theo membership, không tự reject vì thiếu |
| 18 | Tenant ID claim wrong type | DENY/schema policy |
| 19 | Client đổi `X-Tenant-Id` | Không nâng quyền |
| 20 | Client đổi requested tenant URL | Không nâng quyền |
| 21 | Unknown tenant path | DENY, no manager default |
| 22 | Disabled tenant path | DENY dù cached token còn |
| 23 | Host A, token A | Verify A policy |
| 24 | Host B, token A | DENY |
| 25 | Spoofed `X-Forwarded-Host` | Không đổi trusted AS tùy ý |
| 26 | Untrusted `X-Issuer` URL | Không SSRF/exfiltrate token |
| 27 | A route chooses AS-A | Correct caller AS-A |
| 28 | B route chooses AS-B | Correct caller AS-B |
| 29 | A route unexpectedly calls AS-B | Test fail |
| 30 | B route unexpectedly calls AS-A | Test fail |
| 31 | AS-A Basic secret valid | Introspection contract đúng |
| 32 | AS-B Basic secret valid | Introspection contract đúng |
| 33 | AS-B uses A Basic secret | Fail closed, config alert |
| 34 | AS-A HTTP 200 `active:false` | No principal |
| 35 | AS-B HTTP 200 `active:false` for T_A | DENY |
| 36 | AS-B HTTP 401 caller credential | No principal; not token revoked |
| 37 | AS-B HTTP 503 | Fail closed |
| 38 | AS-A timeout | Fail closed |
| 39 | AS malformed body | No principal/schema policy |
| 40 | Same T, caller A active/B inactive | No cross-caller cache hit |
| 41 | Same T, issuer A/B | No cross-issuer cache hit |
| 42 | Same T, resource Orders/Billing | No cross-resource projection hit |
| 43 | Token wrong audience Billing→Orders | DENY |
| 44 | Token right audience but wrong scope | DENY |
| 45 | Token wrong issuer | DENY |
| 46 | Token `exp` passed | No cached acceptance |
| 47 | Positive cache hit repeated | No sliding lifetime beyond limit |
| 48 | AS outage with expired cache | Fail closed |
| 49 | Negative cache A used at B | No wrong shared result |
| 50 | Inflight active after revoke event | No cache resurrection |
| 51 | Membership epoch changes | Stale policy decision invalidated |
| 52 | Redis L2→Caffeine L1 | Absolute TTL preserved |
| 53 | Redis restore old snapshot | Stale token not resurrected |
| 54 | Redis ACL app A reads B namespace | Block if required by design |
| 55 | Business response cache key only order ID | Test catches cross-tenant leak |
| 56 | CDN caches Alice list for Bob | No cross-user body |
| 57 | SQL query missing tenant predicate | Negative test must fail |
| 58 | Hibernate session from A reused B | No wrong schema/record |
| 59 | RLS context unset | Deny/no rows |
| 60 | RLS context A with B request | No B rows |
| 61 | DB connection pool reuses A connection for B | Tenant context reset |
| 62 | Parallel requests A/B same `orderId` | Correct independent data |
| 63 | Mutable singleton `currentTenant` | Concurrency test exposes bug |
| 64 | ThreadLocal/Reactive context reused | No leaked identity |
| 65 | Async event A consumed with B context | Deny/quarantine |
| 66 | Machine token A → B user route | DENY |
| 67 | Machine token A → machine-only A | Limited ALLOW |
| 68 | Support multi-tenant explicit grant | Only limited audited ALLOW |
| 69 | Support grant expired/revoked | DENY |
| 70 | Missing Authorization header | 401 + Bearer challenge |
| 71 | Missing `opaqueToken()` helper in no-token test | No accidental mock principal |
| 72 | CSRF produces 403 | Do not misclassify as tenant guard |
| 73 | Route `/api/v2/tenants/**` added | Security chain applies |
| 74 | Broad chain captures tenant-specific chain | Test detects wrong introspector |
| 75 | Unknown route bypasses all chains | Deny fallback |
| 76 | Gateway public response strips Bearer challenge | Test fail |
| 77 | Domain deny response reveals B owner/tenant PII | Privacy test fail |
| 78 | DPoP-bound cached T without valid proof | DENY |
| 79 | mTLS-bound cached T with wrong certificate | DENY |
| 80 | Multi-tenant event emitted before authorization | No side effect |
| 81 | WireMock catch-all `active:true` matches inactive test | Test provenance catches |
| 82 | Dynamic registration C disabled during traffic | Fail closed/atomic switch |
| 83 | Tenant B malicious high request rate | Bounded load, A unaffected within SLO |
| 84 | Valid token for correct tenant/resource/owner | ALLOW, avoid false deny |

**Không biến ma trận thành một danh sách 84 Mockito tests chỉ assert `isForbidden()`.** Mỗi case có **tầng xác minh** phù hợp: AS HTTP stub, real MockMvc filter, DB/RLS integration, gateway E2E hoặc chaos/concurrency. Quan trọng là tính chất test được xác nhận có ý nghĩa, không phải số lượng.

## 55. Case study: cùng `sub` và cùng `orderId` làm lộ dữ liệu

Một lỗi production giả định:

```text
Tenant A uses issuer AS-A; subject=user-42; orderId=101 amount=100
Tenant B uses issuer AS-B; subject=user-42; orderId=101 amount=900

Membership cache key = "member:user-42".
Order response cache key = "order:101".

09:01 Alice/A requests A/101 -> caches member and order amount=100.
09:02 Bob/B requests B/101 -> receives cached A order amount=100.
09:03 Bob/B updates B/101 -> service may apply wrong owner mapping.
```

Kế hoạch test phục hồi:

1. Tạo fixtures cùng `sub`/`orderId` trên hai AS/tenants.
2. AS-A/AS-B HTTP stubs xác minh caller credentials riêng.
3. Run request A rồi B; assert B nhận đúng 900, không phải 100.
4. Run request B rồi A; assert A nhận đúng 100.
5. Negative Alice/A hỏi B/101 → deny/no data.
6. Test missing tenant in membership/response cache key bằng mutation → suite fail.
7. Test issuer omitted from subject identity → suite fail.
8. Repeat concurrent A/B requests với `CyclicBarrier`.
9. Verify DB tenant predicates, Redis namespaces, gateway route.
10. Confirm errors/logs không lộ raw token hay tenant data ngoài policy.

**Việc AS xác nhận `active:true` không giúp gì nếu domain/cache dùng sai context để đọc dữ liệu.**

## 56. Case study: tenant A token bị dùng khi AS-B lỗi

Một lỗi routing/availability giả định:

```text
T_A is valid in AS-A for tenant A.
Client calls /api/tenants/tenant-B/orders with T_A.
Resolver correctly selects AS-B.
AS-B times out.
A generic fallback selects the last successful principal from A.
Request accesses tenant-B resources.
```

Đây là **fail-open nghiêm trọng**. Bộ test phải:

1. Prime cache bằng một token A thành công, sau đó gọi B bằng cùng T_A.
2. Stub AS-B timeout/503, **không** `active:false`.
3. Assert request B không bao giờ có authenticated principal từ A.
4. Assert không đọc/ghi tenant B data và không gửi domain event.
5. Verify no fallback AS-A, no global lastPrincipal, no cached A projection.
6. Assert internal `AS_UNAVAILABLE` category.
7. Nếu public API đã định nghĩa `503` mapper, assert status/body; **không giả định Spring tự tạo**.
8. Test AS-B hồi phục và trả `active:false`: phải DENY với invalid-token semantics.
9. Test AS-B trả active=true **nhưng tenant_id=A`: tenant-bound validator vẫn DENY.
10. Repeat parallel A/B traffic; không context leak.

**Sự cố AS không bao giờ là lý do để “cho phép tạm” dùng principal của tenant khác.**

## 57. Checklist triển khai kiểm thử multiple tenants

### Hợp đồng token/AS

- [ ] Xác định tenant-bound vs global token semantics.
- [ ] `tenant_id` chỉ là claim extension; AS profile được document.
- [ ] Nhiều issuers/RS callers có trusted allowlist/registration.
- [ ] `AuthenticationManagerResolver` chọn manager đúng nhưng không tự cấp quyền tenant.
- [ ] Token A route B DENY; token B route A DENY.
- [ ] Wrong audience/issuer/scope được kiểm độc lập.
- [ ] Per-tenant Basic introspection caller credentials đúng.
- [ ] AS `active:false`, AS caller HTTP401, AS timeout phân biệt.
- [ ] Không fail open khi AS lỗi hoặc registration unknown.

### Spring Security tests

- [ ] `@AutoConfigureMockMvc` có filters hoặc `.apply(springSecurity())`.
- [ ] `opaqueToken()` dùng để test simulated principal/authorization, không tuyên bố kiểm HTTP AS.
- [ ] Raw Bearer + AS HTTP stub kiểm filter, introspection, scope mapper và credentials.
- [ ] `@EnableMethodSecurity` và proxy method calls được kiểm.
- [ ] `SecurityFilterChain` matching/order/fallback được kiểm.
- [ ] CSRF/CORS tests tách khỏi scope/tenant deny.
- [ ] Positive A/B routes thành công; negative tests thực sự kích hoạt guard.
- [ ] No-token 401, wrong-tenant 403/404 và AS outage public contract đúng.
- [ ] Test fixtures tránh AS stubs/caches/mock Authentication từ test trước.

### Dữ liệu/cache/tenant isolation

- [ ] Data seed cùng `sub` và `orderId` ở hai tenants.
- [ ] DB query ràng buộc tenant+owner; RLS/schema test với engine thật nếu áp dụng.
- [ ] Membership/decision/response cache keys đủ tenant/issuer/subject/policy dimensions.
- [ ] Introspection cache không trộn AS caller/resource projections.
- [ ] Positive TTL không quá `exp`; revocation/membership SLO được test.
- [ ] L1/L2/Redis restore/race có negative tests.
- [ ] Không raw token trong cache keys, logs hoặc metrics.
- [ ] Concurrent tenant switch không dùng singleton mutable state.
- [ ] Async/event consumers có trusted tenant provenance và idempotency.

### Gateway/vận hành/đối kháng

- [ ] Spoofed identity/issuer/tenant headers bị vô hiệu hóa.
- [ ] Unknown/disabled tenant fail closed; không default manager A.
- [ ] Gateway/Host normalization và encoded paths được test.
- [ ] Machine vs user vs delegated principals có entitlement riêng.
- [ ] DPoP/mTLS sender binding được test nếu bật.
- [ ] Error bodies không lộ tenant B resource existence theo conceal policy.
- [ ] CI gates có tests sẽ fail nếu bỏ tenant/owner guard.
- [ ] Concurrency/AS outage/Redis chaos có staging protocol và rollback.
- [ ] Có dashboard AS caller failures, wrong-tenant denials, cache cross-projection anomalies và latency.
- [ ] Kết quả test thể hiện rõ policy/AS profile/version đang chạy.

## 58. Câu hỏi tự kiểm tra

**1. Test multiple tenants khác test một Resource Server bình thường ở đâu?**  
Nó phải chứng minh principal, scope, AS, cache, membership và dữ liệu **không bị dùng chéo giữa tenants**, đặc biệt khi IDs trùng.

**2. Có thể dùng tenant ID trong URL làm bằng chứng quyền không?**  
Không. Nó là selector, cần đối chiếu token policy/membership/owner từ nguồn tin cậy.

**3. `opaqueToken()` trong MockMvc có gọi AS không?**  
Không. Nó tạo `BearerTokenAuthentication` giả cho test authorization sau xác thực.

**4. Muốn test HTTP introspection thật thì làm sao?**  
Gửi raw `Authorization: Bearer T` qua security filter và dùng HTTP AS stub/WireMock với đúng caller Basic credentials.

**5. `active:true` cho token A có quyền gọi B không?**  
Không, nếu AS/token profile chỉ cho A. Cần tenant authorization riêng và audience/issuer checks.

**6. Global token không có `tenant_id` là sai chuẩn không?**  
Không. `tenant_id` không phải trường bắt buộc RFC 7662; phải kiểm membership theo đúng profile.

**7. Cùng `sub=user-42` ở AS-A/AS-B có thể dùng chung membership key không?**  
Không mặc định; cần issuer/trust domain để phân biệt principals.

**8. Vì sao cố ý seed cùng `orderId=101` ở A/B?**  
Để bắt lỗi SQL/cache key chỉ dùng object ID mà bỏ tenant.

**9. `AuthenticationManagerResolver` có chứng minh user thuộc tenant vừa chọn không?**  
Không. Nó chỉ chọn manager/AS; token và membership vẫn phải được xác minh.

**10. Tại sao AS-B HTTP 401 caller credential không giống `active:false`?**  
HTTP 401 báo credential RS–AS không hợp lệ; `active:false` báo token unusable cho caller được phép introspect.

**11. Tại sao một MockMvc test `403` có thể giả?**  
Do CSRF/fallback/route khác chặn trước guard tenant/scope intended.

**12. `securityMatcher` khác `requestMatchers` ra sao?**  
`securityMatcher` chọn filter chain; `requestMatchers` kiểm policy trong chain đó.

**13. Cache introspection có bắt buộc thêm tenant vào key không?**  
Khi AS result/context phụ thuộc tenant thì có; nếu token facts tenant-independent trong cùng trust context thì có thể reuse, nhưng membership/response caches vẫn tenant-scoped.

**14. RLS cần test bằng loại database nào?**  
Nên dùng engine thật (ví dụ PostgreSQL) và app DB role chịu RLS, không chỉ in-memory mock.

**15. Khi tenant membership bị thu hồi mà token vẫn active thì sao?**  
Tenant authorization phải deny theo freshness SLO; token active không tự khôi phục quyền thành viên.

**16. Concurrent A/B requests có thể làm gì nguy hiểm?**  
Ghi đè mutable `currentTenant`, làm một request A đọc dữ liệu B hoặc dùng sai SecurityContext.

**17. Token DPoP-bound cache hit có bỏ kiểm proof được không?**  
Không. Sender proof/cert phải được kiểm theo từng request.

**18. Test AS outage cần assert public 503 trong mọi Spring app không?**  
Không. 503 là application contract nếu được custom mapping; bất biến chuẩn là fail closed/no data.

**19. Thế nào là negative test có giá trị?**  
Nó phải **thất bại khi loại bỏ bảo vệ** như audience check, tenant SQL predicate hoặc membership guard.

**20. Nguyên tắc quan trọng nhất khi test multiple tenants?**  
**Xác minh token đúng AS/RS context, quyền theo đúng tenant và object, và chứng minh không thể tái sử dụng principal, cache hay dữ liệu của tenant khác — kể cả khi có lỗi remote hoặc concurrent requests.**

## 59. Runbook khi phát hiện cross-tenant test failure

Nếu negative test A→B bất ngờ trả 2xx:

1. **Không vô hiệu test hoặc đổi expected status** để CI xanh.
2. Capture sanitized request correlation ID, tenant registration và AS caller ID; không log raw Bearer token.
3. Kiểm `MockMvc` có Security filters hay không.
4. Kiểm `opaqueToken()` helper có đang bypass AS routing không; nếu có, bổ sung raw Bearer integration.
5. Verify `SecurityFilterChain` first match, path canonicalization và fallback.
6. Verify resolver chọn đúng AS manager/caller; unknown tenant fail closed.
7. Verify AS đã thực sự trả `active:true/false` gì và aud/tenant metadata ra sao.
8. Verify membership/issuer/subject key; đặc biệt same `sub` across issuers.
9. Verify DB query/RLS/connection và response cache, nhất là same order ID.
10. Kiểm concurrent context hoặc stale cache có làm kết quả thay đổi theo request order.
11. Tạo regression test có provenance và mutation control.
12. Đánh giá dữ liệu có thể bị lộ, phạm vi ảnh hưởng, cache purge/revoke/incident response theo quy trình.
13. Canary release sau khi tất cả positive/negative tests vượt.
14. Đưa test vào release gate để bug không tái phát.

**Một kết quả 2xx sai tenant là security incident candidate**, không phải test flakiness cần ignore.

## 60. Tài liệu tham khảo

- [Spring Security — OAuth 2.0 Resource Server Multi-tenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html): Tenant resolution, `AuthenticationManagerResolver`, opaque/JWT coexistence, trusted issuer allowlist.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, introspection URI/caller credentials, `SCOPE_` authority mapping.
- [Spring Security — Testing OAuth 2.0 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` helper, attributes, authorities, principal customization và giới hạn của mock Authentication.
- [Spring Security — Setting Up MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html): `.apply(springSecurity())` và FilterChainProxy.
- [Spring Security — Java Configuration and Multiple HttpSecurity](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): `SecurityFilterChain`, `securityMatcher` và chain ordering.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity` và `@PreAuthorize`.
- [Spring Security — Reactive Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): `ReactiveOpaqueTokenIntrospector`, reactive pipeline.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, per-RS response, caller errors, cache freshness.
- [RFC 7662 `2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): `active:false` và caller-specific projection.
- [RFC 7662 `4 — Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): `exp` và stale authorization.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer HTTP/`WWW-Authenticate`.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): Audience/token restriction, replay considerations.
- [RFC 8707 — OAuth 2.0 Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707.html): Resource-specific audience.
- [RFC 9449 — DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): Sender-constrained tokens, request proof, replay.
- [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705.html): Certificate-bound tokens.
- [OWASP Multi Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html): Tenant selector vs authorized context, cache/session/data isolation.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): Least privilege, deny by default và per-object authorization.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): Tenant/owner/ACL negative testing.
- [WireMock — Stubbing](https://wiremock.org/docs/stubbing/): Response stubs/HTTP fault injection.
- [WireMock — Verifying](https://wiremock.org/docs/verifying/): AS HTTP caller credential/form verification.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): Parameterized/concurrency/lifecycle tests.
- [Testcontainers — Java](https://java.testcontainers.org/): Test integration với database thật.
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html): RLS tenant/owner boundaries.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): Token/PII/secret redaction.

> **Ghi nhớ:** **Test multiple tenants là test ranh giới bảo mật, không chỉ tạo hai user rồi assert 200/403.** Hãy dùng các fixtures có `sub` và `orderId` trùng giữa A/B để phát hiện lỗi cache/DB, phân biệt tenant-bound với global token, kiểm `AuthenticationManagerResolver` và introspection caller credentials theo AS registration, và **không coi `opaqueToken()` là test HTTP introspection**. Với raw Bearer + AS HTTP stub, xác minh token A không usable tại B, issuer/audience đúng và AS unavailable fail closed; với MockMvc/method security, kiểm membership/owner/ACL; với database và gateway, kiểm cô lập dữ liệu, headers và response; với concurrency/cache, kiểm không có cross-request principal leak, stale grant hoặc cache resurrection. **Một test suite đáng tin phải thất bại ngay khi bỏ kiểm tenant, issuer, audience hoặc owner — và không bao giờ trao quyền tenant B từ dữ liệu xác thực của tenant A.**


