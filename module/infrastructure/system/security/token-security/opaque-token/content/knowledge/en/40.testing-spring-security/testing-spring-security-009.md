# Testing Multiple Tenants

> **Chapter:** Testing Spring Security  
> **Lesson:** Test multiple tenants  
> **Context:** Multi-tenant SaaS system using OAuth 2.0 opaque access tokens, RFC 7662 introspection, Spring Security Resource Server, one or more Authorization Servers (AS), multiple Resource Servers (RS), multi-tenant authorization, and caching.  
> **Objective:** Build a test suite proving that **tokens, identities, scopes, issuers, audiences, memberships, ACLs, and data of tenant A cannot be used without authorization in tenant B**, even with the same token string or subject, when an AS fails, when a proxy routes incorrectly, or when a cache is stale.

## 1. Why test multiple tenants separately?

An application may pass all security tests with tenant A and still suffer data leaks when serving an additional tenant B.

For example:

```text
tenant-A: user-42, orderId=101, amount=100
tenant-B: user-42, orderId=101, amount=900
```

Having the same `sub=user-42` between two Authorization Servers **does not automatically mean the same user**. Having the same `orderId=101` does not mean the same resource. Having the same `SCOPE_orders:read` does not prove permission to access both tenants.

A test suite that only expects `200` for a request with a principal and `403` for a request missing a scope can miss:

- Tenant A's token used against tenant B's API.
- Client modifying `X-Tenant-Id` on its own to escalate privileges.
- AS client credentials/manager of A being used for B.
- `Principal`/authorities cache mixing tenants.
- SQL/query cache not binding to tenant.
- Singleton `currentTenant` overwritten by concurrent requests.
- Gateway attaching a trusted identity header from untrusted client data.
- Disabled tenant whose old manager still works.

The test suite must **intentionally create collisions and attack conditions**, not just check the happy path.

## 2. Two decision layers that must not be merged into one

**Authentication:** Is opaque token T usable according to the AS and the Resource Server's trust context?

**Tenant authorization:** Is that principal allowed to read/modify tenant B's resources with its current scope, membership, and ACL?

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

An `active:true` token is not enough to allow reading every tenant. Testing must pinpoint **which layer denied the request** so as not to confuse a `403` from CSRF with a `403` from tenant policy.

## 3. Define fixture variables accurately

| Variable | Source | Meaning |
| --- | --- | --- |
| `requestedTenant` | Path/subdomain/header specified by client | **Selector**, not yet authorized |
| `tokenTenant` | Claim from verified introspection | Tenant for which the token was issued in a tenant-bound profile |
| `membershipTenant` | Authoritative membership/entitlement store | Tenant the user/machine has access to at check time |
| `resourceTenant` | Database/owner mapping | Tenant that owns the resource |
| `routingTenant` | Trusted server registration/gateway mapping | Selects the appropriate AS/manager |
| `issuerId` | AS trust domain | Prevents issuer A/B collision |
| `resourceAudience` | API intended recipient | Prevents an Orders token from being used at Billing |
| `callerId` | RS credential calling introspection | AS may return caller-specific projection |

**A client-supplied tenant ID is not proof.** According to the [OWASP Multi Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html), permissions must be bound to the tenant and object, not merely by selecting the tenant in the URL.

## 4. Three token models lead to three different test suites

**Model A — Single AS, tenant-bound token:**

```json
{
  "active": true,
  "sub": "alice-A",
  "tenant_id": "tenant-A",
  "scope": "orders:read",
  "aud": ["https://api.example.test/orders"]
}
```

T_A is only for tenant A. B must deny.

**Model B — Single AS, global token:**

```json
{
  "active": true,
  "sub": "alice-global",
  "scope": "orders:read",
  "aud": ["https://api.example.test/orders"]
}
```

RS must check **membership separately** for the requested tenant. A token without `tenant_id` can be completely valid under the AS contract.

**Model C — Multiple AS:** tenant A uses AS-A, B uses AS-B. RS must select the right manager/credentials and must not trust any issuer URI provided by the client.

Do not invent an arbitrary `tenant_id` in tests to replace the membership policy of Model B. RFC 7662 does not require a `tenant_id` claim.

## 5. Ten invariants of a strong test suite

1. T_A does not access B's data without an explicit cross-tenant grant.
2. An unknown/invalid/expired token does not create an authenticated principal.
3. AS timeout/401 caller credential does not become `active:true`.
4. Requested tenant only selects the check context; it does not self-confirm membership.
5. Wrong issuer/audience is rejected even if the scope name is valid.
6. Object read/write always checks tenant, owner, or ACL according to the business model.
7. `403`/`404` has no protected data or side effects.
8. Cache only reuses results within trust contexts proven equivalent.
9. Concurrent A/B requests do not share mutable `SecurityContext`/tenant.
10. Responses/logs do not leak bearer tokens, AS client secrets, or other tenants' data.

Tests must **fail if one of the critical guards is intentionally removed**. This is a self-check on test quality, not merely counting green tests.

## 6. Design fixtures with intentional collisions

A good dataset:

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

Having the same `sub` and order ID across A/B forces the implementation to preserve **issuer/tenant scope** instead of relying on an ID that only looks unique.

Do not use real production tokens or secrets in tests; every `it-*` is purely a synthetic fixture.

## 7. Minimum table of positive and negative cases

| Token/actor | Target | Expected |
| --- | --- | --- |
| Alice/T_A-read | Alice/A Order | ALLOW after ACL |
| Alice/T_A-read | Bob/B Order | DENY |
| Alice/T_A-read | Carol/A Order | DENY unless permitted role |
| Alice/T_A-read | POST update order A | DENY if missing write scope |
| Bob/T_B-read | Bob/B Order | ALLOW |
| Bob/T_B-read | Alice/A Order | DENY |
| Alice/T_GLOBAL, member A/B | Own object per tenant | Per membership + owner |
| Worker-A machine token | User-only route | DENY |
| Unknown/revoked T | Any tenant | DENY |
| Support actor with explicit grant | Cross-tenant support route | Limited and audited ALLOW |

Include positive cases too: if every test expects `403`, a `denyAll` configuration could make the suite pass while the application no longer serves legitimate users.

## 8. Test pyramid suited to Spring Security

| Test type | Tool | What it actually tests |
| --- | --- | --- |
| Policy unit | JUnit/Mockito | Scope/membership/tenant/ACL logic |
| Authenticated MockMvc | `opaqueToken()` | Security authorization after a mock principal exists |
| HTTP filter unit/integration | Mock `OpaqueTokenIntrospector` | Bearer provider/filter, mapping from principal |
| AS HTTP contract | WireMock/MockWebServer | Introspection HTTP POST, Basic caller credentials, per-tenant AS response |
| DB/row isolation | Testcontainers or DB integration | `WHERE tenant_id`, RLS, connection scope |
| Gateway E2E | Public endpoint + test AS | Route/header/realm/gateway bypass |
| Concurrency/chaos | Parallel requests + fault injection | Tenant context leak, cache, rollback, outage |

Do not label a test using `with(opaqueToken())` as an "integration test" and then claim it tested caller credentials or AS failover: that helper **does not call the AS**.

## 9. What does `opaqueToken()` create in MockMvc?

Spring Security Test provides `SecurityMockMvcRequestPostProcessors.opaqueToken()`, creating a mock `BearerTokenAuthentication` along with `OAuth2AuthenticatedPrincipal`, token attributes, and authorities.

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

The code requires imports from Spring Security Test, Java collections, and Spring MVC Test, as well as the corresponding controller and data fixture.

It tests **controller/method/domain authorization after authentication** very well. It **does not** call the introspection endpoint, check `active:false`, select an AS, verify expiry, or prove revocation.

## 10. Negative test: T_A must not access B via `opaqueToken()`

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

If policy uses `404` to hide order existence, the test must assert 404 **and prove that the ACL ran**. A `404` caused by a wrong URL is not proof.

This test does not prove at all that AS-B will reject raw token A. That belongs to the **HTTP AS contract test** in later sections.

## 11. Scope, tenant, and owner must be separated into three independent tests

With token `T_A`:

```text
Correct tenant + correct scope + own order -> ALLOW
Correct tenant + missing scope + own order -> DENY
Wrong tenant + correct scope -> DENY
Correct tenant + correct scope + other user's order -> DENY
Correct tenant + correct scope + nonexistent order -> 404
```

If you only run wrong tenant together with missing scope, `403` might come entirely from scope, missing a tenant check bug.

**Technique:** always create a **one-factor-at-a-time negative case**, along with a few combined cases to test defense in depth.

For `POST`, test CSRF configuration must be intentional: a 403 caused by missing CSRF does not prove that missing `SCOPE_orders:write` was checked.

## 12. Create `OAuth2AuthenticatedPrincipal` with accurate subject semantics

When the AS uses pairwise `sub` per tenant/RS, do not arbitrarily use email as the subject key:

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

`principal(...)` is suitable for testing custom principal name/attributes. It does not check whether the AS actually returns such a pairwise `sub`, because the principal is constructed directly in the test.

Also do not use the OAuth client's `client_id` as a subject/owner ID without an AS/domain contract.

## 13. `scope` attribute and `authorities` in mocks differ from the real parser

By default, Spring Security Resource Server maps `scope` from introspection to `SCOPE_...` authorities.

For example, the AS returns:

```json
{"active":true,"scope":"orders:read orders:write"}
```

Rule:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")
```

However, when using `opaqueToken().attributes(...)`, you are **supplying attributes for a mock Authentication**. It does not need to run `OpaqueTokenAuthenticationProvider` or the HTTP scope parser. To test authorities in a simulated principal, **declare `.authorities(...)` explicitly**.

To test real "AS scope string -> authorities" mapping, send a raw Bearer token, stub the AS response, and verify authorization.

## 14. MockMvc must use the Spring Security filter chain

A setup like:

```java
MockMvcBuilders.standaloneSetup(controller).build();
```

does not by default guarantee the full Spring Security filters.

Per the docs, with WebApplicationContext:

```java
@BeforeEach
void setup() {
    mvc = MockMvcBuilders.webAppContextSetup(context)
        .apply(springSecurity())
        .build();
}
```

Or Spring Boot:

```java
@SpringBootTest
@AutoConfigureMockMvc
class TenantSecurityIT {
    @Autowired MockMvc mvc;
}
```

Do not set `@AutoConfigureMockMvc(addFilters=false)` and claim you are testing the OAuth filter. Ensure you have at least:

- Test no token -> `401` on protected route.
- Test valid mock principal -> `2xx` if authorized.
- Test insufficient scope/tenant -> deny.
- Test that the denial cause does not come from CSRF/fallback route.

## 15. Test `@PreAuthorize` and Method Security through the proxy

Example service:

```java
@PreAuthorize("@tenantPolicy.canRead(authentication, #tenantId)")
public OrderDto getOrder(String tenantId, String orderId) {
    return repository.findAuthorizedOrder(tenantId, orderId);
}
```

Tests need:

- `@EnableMethodSecurity` active in the test context.
- Bean `tenantPolicy` exists and the policy is invoked.
- Call goes through the Spring proxy, not manually doing `new Service()` and calling directly.
- `#tenantId` binds to the right parameter name (e.g., compiler `-parameters`).
- No self-invocation bypassing AOP.
- Sufficient positive/negative cases.
- Database query/ACL remains correct even if the method rule is modified.

A unit test calling the `Service` class directly cannot prove `@PreAuthorize` is enforced.

## 16. Sample policy for tenant-bound tokens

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

**Assumption:** `tenant_id` is verified metadata from the AS, the token is tenant-bound, and there is no cross-tenant delegation; owner/ACL must be checked separately at the DB.

For global tokens without `tenant_id`, this policy is **incorrect**. The test suite must mock `MembershipService`/entitlements rather than faking `tenant_id` on global tokens.

## 17. Unit test policy with two tenants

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

Add tests for `tenant_id` missing/null/non-string, write-only scope, and wrong principal kind. This is a **policy unit test**; it does not test real token validity/expiry or the Spring filter.

## 18. Global tokens: test membership instead of token-tenant equality

A global token may omit `tenant_id`:

```json
{
  "active": true,
  "sub": "alice-global",
  "scope": "orders:read",
  "aud": ["https://api.example.test/orders"]
}
```

Test with a mock `MembershipService`:

- Alice is a member of A, not a member of B -> A may allow, B deny.
- Alice is a member of A/B but has read in A and limited role in B -> accurate per tenant.
- Alice is removed from A while the token is still active -> deny after freshness SLO.
- Membership lookup timeout -> fail closed, do not default to member=true.
- Same `sub` across different issuers -> membership key must include issuer.
- Cross-tenant support grant requires explicit actor/entitlement/audit/expiry.

**A cached active token does not automatically prove membership is still valid.** Token facts and authorization decisions have different freshness requirements.

## 19. Test the data layer with colliding object IDs across tenants

DB fixtures:

```text
(tenant-A, orderId=101, owner=alice-A, total=100)
(tenant-B, orderId=101, owner=bob-B,   total=900)
(tenant-A, orderId=202, owner=carol-A, total=300)
```

Example safe query:

```sql
SELECT id, tenant_id, owner_subject, total_amount
FROM orders
WHERE id = :orderId
  AND tenant_id = :authorizedTenant
  AND owner_subject = :trustedSubject;
```

Tests:

- Alice/A read A/101 -> total 100.
- Bob/B read B/101 -> total 900.
- Alice/A request B/101 -> deny/404, do not return 900.
- Alice/A request A/202 (Carol) -> deny.
- Mutation removing `tenant_id` from SQL -> test must fail.
- Query cache keyed only by order ID -> cross-tenant test must fail.

If the system uses PostgreSQL RLS, it must be tested with a **real** DB role/tenant session setting, not just a Mockito repository. And tenant context must be cleaned up on connection pool reuse.

## 20. Test the gateway and service boundary, not just the controller

A gateway could do:

```text
Client (Host tenant-b.example.test, Token A)
   -> Gateway routes to B
   -> Header X-Verified-Tenant: tenant-B
   -> Backend trusts header blindly
   -> ALLOW B data
```

E2E tests:

- Gateway strips untrusted client `X-Verified-*` headers.
- Backend verifies gateway peer/forwarded identity assertion or cannot be called directly.
- Host/path routing only selects AS/manager, **not** proof that token A has access to B.
- Token A entering tenant B is still rejected after routing.
- Gateway does not strip Bearer `WWW-Authenticate` on 401 errors.
- Do not forward inbound tokens to URLs outside the allowlist.
- Backend independently checks owner/tenant/ACL.
- No raw token in access logs/traces.

Do not conclude cross-tenant safety solely from MockMvc calling the service directly while **skipping the gateway trust boundary**.

## 21. `AuthenticationManagerResolver` in multi-tenant applications

Spring Security allows the Resource Server to choose an `AuthenticationManager` per request via `AuthenticationManagerResolver<HttpServletRequest>`. Each tenant can have a manager using `OpaqueTokenAuthenticationProvider` with its own introspector.

Structure pattern:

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

When configuring the Resource Server with `authenticationManagerResolver(...)`:

```java
http.securityMatcher("/api/tenants/**")
    .authorizeHttpRequests(auth -> auth
        .anyRequest().authenticated())
    .oauth2ResourceServer(oauth -> oauth
        .authenticationManagerResolver(tenantManagerResolver));
```

**The resolver only chooses how to verify the token.** If URL B is chosen by the client, AS-B and RS must still verify that T_A does not have permission for B. Do not dynamically open introspection URLs from untrusted `X-Issuer`/`Host`.

## 22. Example resolver based on trusted tenant registration

**Illustrative** pattern using an allowlist of managers without accepting AS endpoints from the client:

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

The `extractKnownTenantRoute` spot **must be implemented** according to the real router; the code is not yet complete and runnable.

Separate tests:

- Route A -> managerA, route B -> managerB.
- Unknown/disabled tenant -> fail closed; **never** fall back to managerA.
- `X-Issuer` header pointing to an attacker URL -> cannot create a dynamic manager.
- Invalid/ambiguous host/path canonicalization -> reject.
- Same T_A on route B -> AS-B rejects or RS checks tenant binding to deny.
- Tenant registration rotation -> does not retain old manager permissions outside policy.

**Do not use the `resolve` result as a signal that the user is allowed into the requested tenant.**

## 23. Test resolver selection independently of HTTP

With a test subclass having a deterministic route parser:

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

`TestTenantManagerResolver` and `requestFor` are **test helpers** you must implement yourself; they are not Spring Security classes. The goal of this test is manager selection; it does not yet verify the token/AS.

After the selection test, an integration test passing token A through manager B and proving DENY is **mandatory**. If you only verify that manager B was selected, user A could still slip through due to a buggy AS/B policy.

## 24. Use WireMock as two Authorization Servers

An integration suite simulating two AS endpoints:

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

**Note:** `app.security.*` are test-specific/application properties. There must be real custom config reading them and creating `managerA`/`managerB`; merely declaring `DynamicPropertySource` **does not automatically** configure Spring Boot multi-AS.

The example requires JUnit, WireMock, and Spring Test/Boot imports, as well as managing server lifecycle/context caching when tests run in parallel. Do not share a single AS test server across multiple test classes if dynamic ports and context caching cause state leakage.

## 25. WireMock stubs distinguish Basic caller credentials and token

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

AS-B with the same token A:

```java
asB.stubFor(post(urlEqualTo("/introspect"))
    .withBasicAuth("orders-rs-B-test", "b-test-secret")
    .withRequestBody(containing("token=it-A-read"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"active\":false}")));
```

For T_B, create a stub `active:true, tenant_id=tenant-B` on AS-B.

**This is an illustrative tenant-specific AS contract.** A real AS might check tenant by a different token; do not assume two independent ASes always respond as above. Tests of AS caller responses must match the implemented behavior, but the **security invariant** remains that T_A must not be ALLOWED at B.

## 26. Raw Bearer through MockMvc differs from `opaqueToken()`

Test the HTTP filter chain:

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

If AS-B returns HTTP 200 `active:false`, the Resource Server typically returns `401` per Bearer invalid-token semantics. In an application with a tenant-bound validator on AS-A itself, route B may return `401` or another denial per contract — but **no data**.

Additional tests:

- `asA.verify(0, postRequestedFor(...T_A...))` if route B must only select AS-B.
- Verify AS-B Basic ID is B (WireMock `withBasicAuth`).
- Verify the token is in the `application/x-www-form-urlencoded` body, not the query string.
- AS-B receive count matches if the app does not cache.
- No protected order data or side effects.

If the test only uses `with(opaqueToken())`, **there is no AS request to verify**.

## 27. Negative test for AS caller using wrong credentials

Suppose registration B is configured with A's Basic secret:

```http
POST /introspect HTTP/1.1
Authorization: Basic <orders-rs-A-test:a-test-secret>
Content-Type: application/x-www-form-urlencoded

token=it-B-read
```

AS-B may return HTTP 401 `invalid_client`.

Tests:

- AS-B actually receives the **wrong caller identity** and rejects it.
- RS fails closed; does not create a "last known good" principal.
- Internal category is **introspection caller credential failure**, not defaulting to user token revoked.
- Do not leak Basic header/upstream AS error publicly.
- If the API publishes public `503 AUTH_INTROSPECTION_UNAVAILABLE`, there must be implementation mapping at the security filter boundary; **Spring does not automatically guarantee a public 503**.
- Test that rotation of B's credentials does not affect A.
- Metrics/correlation ID allows investigating config issues.

**AS HTTP 401 is not equivalent to AS HTTP 200 `active:false`.** This is a common trap in multi-tenant test suites.

## 28. Test global tokens with A/B membership

A shared issuer issues T_GLOBAL:

```json
{
  "active": true,
  "sub": "alice-global",
  "scope": "orders:read",
  "aud": ["https://api.example.test/orders"]
}
```

Membership service returns:

```text
(A, alice-global) -> member=true, role=viewer
(B, alice-global) -> member=false
```

Mock membership behavior:

```java
when(membership.isAllowed("issuer-main", "alice-global",
        "tenant-A", "orders:read"))
    .thenReturn(true);

when(membership.isAllowed("issuer-main", "alice-global",
        "tenant-B", "orders:read"))
    .thenReturn(false);
```

Request A may return 200 after owner/ACL; request B must deny. Verify `membership.isAllowed` was called with **tenant B** and did not use A's result.

Another test: Alice has B viewer membership, but order B is owned by Bob -> deny. **Membership does not replace owner/ACL.**

## 29. Test identity collision across issuers

AS-A and AS-B both return `sub=user-42`, but they are two different users.

If the membership cache key is only:

```text
membership:user-42
```

then tenant A permissions could be used for subject B.

Key design:

```text
issuer/trust-domain | subject | tenant | action | policyVersion
```

Tests:

1. Give Alice user-42 at issuer A role=admin in A.
2. Give Bob user-42 at issuer B role=viewer in B.
3. Call A admin route -> ALLOW per policy.
4. Call B admin route -> DENY.
5. Reverse the order (B before A) -> still correct.
6. Cache hit count must not elevate B's role.
7. Resource-specific pairwise `sub` must not be merged into one global identity without trusted mapping.

Do not use only distinct usernames in tests, because then a bug missing the issuer in the key is hard to detect.

## 30. Test audience restriction in both tenants

Token B may be active at the AS, but `aud` is only Billing:

```json
{
  "active": true,
  "tenant_id": "tenant-B",
  "scope": "orders:read",
  "aud": ["https://api.example.test/billing"]
}
```

Orders B **must reject** if the audience policy requires Orders. Tests:

- Wrong audience with **valid scope**.
- Right audience with **missing scope**.
- Same AS token with multi-audience array per AS policy.
- Missing/malformed `aud` when required.
- Similar audience URI like `orders-admin` must not match via `startsWith`.
- AS caller projection omitting audience under an AS caller-specific contract: test per security design, do not arbitrarily skip validation.

**Default Spring Boot opaque token configuration does not automatically turn `app.expected-audience` into a validator.** You must test the custom `OpaqueTokenIntrospector`/AS policy actually executing.

## 31. Java decorator checking audience and tenant-bound claim

A fail-closed example for a **tenant-bound profile**:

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

Requires imports and a compatible Spring Security BOM. **Scope:** demo for a token bound to a single tenant. If a global token lacks `tenant_id`, use a membership policy instead of pinning a fixed expected tenant.

`OpaqueTokenIntrospector.introspect(String token)` itself does not carry the request tenant selector. Multi-tenant routing should select the **right trusted delegate/manager registration**.

## 32. Test decorator condition-by-condition with Mockito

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

Also test missing `tenant_id`, wrong type, wrong/missing audience, valid context, allowed multi-audience, and no invented authorities.

**A Mockito decorator test only proves validator logic**; it does not prove the bean is selected properly by Spring on the route. You must have a MockMvc + raw Bearer + AS stub or Spring context wiring test.

## 33. Multiple `SecurityFilterChain`: first-match trap

An application may separate APIs with multiple chains:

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

This is an illustrative structure for **only two A/B routes**, requiring imports and avoiding bean-name conflicts. `securityMatcher` selects the chain; `requestMatchers` authorizes inside the chain; **first matching chain wins**.

Tests must detect if an `/api/**` chain placed before `/api/b/**` causes B to use A's introspector or realm. Verify unknown `/api/c/**` is denied rather than falling outside all of Spring Security.

## 34. `securityMatcher` vs. `requestMatchers` in tests

Two configurations often confused:

```java
http.securityMatcher("/api/tenants/**")
    .authorizeHttpRequests(auth -> auth
        .requestMatchers("/api/tenants/tenant-A/**")
            .hasAuthority("SCOPE_orders:read")
        .anyRequest().denyAll());
```

- `securityMatcher` decides **whether the filter chain runs**.
- `requestMatchers` decides **the policy within the selected chain**.
- An unmatched chain can leave requests unprotected by Security if a fallback is missing.
- Alternate routes/encoded paths/versioned aliases must land on the right chain.
- Do not place a broad `anyRequest().authenticated()` chain before tenant-specific chains and assume isolation.

Tests must include edge paths too:

```text
/api/tenants/tenant-A/orders
/api/tenants/tenant-B/orders
/api/v2/tenants/tenant-B/orders
/api/tenants/tenant-A-admin/orders
/api/tenants/tenant-A/orders/
/internal/tenants/tenant-B/export
/actuator/...
```

A new route left unprotected by policy is a major bug even if old A/B routes all pass.

## 35. Test CSRF/CORS without falsifying authz results

In a Servlet application, a `POST` may return 403 due to CSRF before scope is checked. If a test expects 403 because tenant B is not allowed to write, you must:

- Configure CSRF appropriately for a **Bearer-only stateless API** or
- Use `with(csrf())` in MockMvc tests when CSRF is enabled, then check scope/tenant.
- Keep a separate test for CSRF failure.
- Verify the authorization component was called/AS stub has an active token.
- Test that a positive POST with sufficient scope can succeed.
- Ensure no side effects on denies.

CORS preflight `OPTIONS` may be blocked by the browser without going through the same Bearer flow; test HTTP responses and CORS headers separately. **CORS is a browser access policy, not tenant authorization.**

## 36. Test 401/403/404 responses for the right reason

Matrix:

| Cause | Typical public status | Evidence to test |
| --- | --- | --- |
| No token | 401 + `WWW-Authenticate: Bearer` | Security chain ran |
| AS 200 `active:false` | 401 invalid_token | AS stub was called |
| Token A hidden at AS-B caller | 401/deny | Did not obtain projection A |
| Token right tenant, missing scope | 403 insufficient_scope | Authenticated + scope guard ran |
| Token right scope, wrong membership | 403/404 policy | Membership check ran |
| Token right tenant, wrong owner | 403/404 policy | DB/ACL owner check ran |
| AS 401 wrong caller secret | Service failure; fail closed | Do not treat as user token revoked |
| AS timeout/503 | Dependency failure policy; fail closed | No principal/no data |

**Do not assume Spring Security automatically publishes a public 503 when the AS times out.** If the API wants `503 AUTH_INTROSPECTION_UNAVAILABLE`, it needs a custom classifier/handler at the security filter boundary and integration tests.

Any 403/404 test must also rule out the case where a route/CSRF blocked the request before the intended policy.

## 37. Introspection cache can mix A/B projections

RFC 7662 allows the AS to respond differently depending on the protected-resource caller. In a multi-tenant system:

```text
A caller introspects T -> active=true, tenant_id=A
B caller introspects T -> active=false
```

A cache key like:

```text
HMAC(rawToken)
```

may omit `issuer/AS registration`, `introspectionCallerId`, `resourceId`, `trustedTenantPartition`, and `policyVersion` when the response varies along these dimensions.

An illustrative key:

```text
issuer | resourceServer | introspectionCaller
  | tenantPartition-if-value-depends-on-tenant
  | policyVersion | HMAC-SHA256(secret, rawToken)
```

**Nuance:** if AS token facts are truly tenant-independent within the same AS/RS caller, a token-state cache can be reused, but **membership/decision/response caches must still be separated per tenant**. Tests must know the contract rather than mechanically demanding tenant in every token cache key.

## 38. Test cache poisoning and cross-tenant hits

A negative test sequence:

```text
1. AS-A returns active:true for T with tenant=A.
2. RS caches it in scoped namespace A.
3. AS-B returns active:false for same T.
4. Request B with T must not reuse A value.
5. Cache hit/miss counter verifies B query was isolated.
6. Reverse order: request B first, then A; results unchanged.
7. Change policyVersion and issuerId; cache must not reuse old context.
```

Additional tests:

- Identical `sub` across two issuers.
- Same token bytes across two isolated test AS environments.
- Cache values containing pairwise `sub` from Orders/Billing.
- Redis role/ACL preventing one app from reading another namespace when policy requires.
- No raw token in Redis keys/logs.
- L1 and L2 caches using the same context key.
- Single-flight futures not shared across A/B.

**A cache key containing a tenant taken directly from an untrusted header still does not prove permission.** Context selection and authorization must stay separate.

## 39. Test TTL, `exp`, and stale tenant membership

According to RFC 7662 `4, if an introspection response contains `exp`, **it must not be cached past `exp`**.

Using a fake `Clock`:

```text
T0 token T_A active, exp=T0+20s.
   Positive token cache TTL=5s.
   Membership cache TTL=2s.

T0+1s Admin removes Alice from tenant A.
T0+2s Membership cache expires -> deny even if T_A is active.
T0+5s Token cache expires -> AS may still say active.
T0+20s No cache may accept T_A past exp.
```

Tests:

1. A token cache hit does not reset TTL on every access.
2. Membership downgrade/revocation is not masked by the token cache.
3. Positive cache TTL is capped by `exp`.
4. AS outage + expired cache -> fail closed.
5. Invalidation events reach all pods within SLO.
6. Negative `active:false` cache does not mix callers.
7. Raw token is not exposed in cache metrics/logs.

**Active token and active tenant membership are two independent facts.** Freshness of both must be tested.

## 40. Race when a stale response writes the principal back after revocation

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

A cache that only calls `invalidate(key)` can suffer a race: an in-flight `active:true` arrives later and writes it back.

Tests must **actively control ordering** with latches/fake AS responses instead of waiting for random races. With Redis, fence check+put must be atomic by design; if using a local map, tests must also preserve semantics across multi-pod deployments.

Every stale result must be blocked **before the cache write and before allowing the request to access data**. Epoch/tombstone is an AS-dependent extension architecture, not a required RFC 7662 field.

## 41. Concurrent requests: do not use a mutable singleton `currentTenant`

Typical bug:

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

Two requests:

```text
Thread A: set currentTenant=tenant-A
Thread B: set currentTenant=tenant-B
Thread A: reads currentTenant=tenant-B
Thread A: queries B data using Alice's A principal
```

Tests must run **concurrently**, not sequentially A then B:

- Use `CountDownLatch`/`CyclicBarrier` or an executor to synchronize at the intersection point.
- Intentionally use the same object ID across A/B.
- Validate response body, DB row, tenant ID, and principal provenance.
- Never accept any B output in request A even if HTTP 200.
- Check cleanup of ThreadLocal/`SecurityContextHolder` after the request.
- If using request-scoped beans, ensure no static field caches the principal.
- Also test timeout/cancellation, async callbacks, and thread reuse.

**A `@RepeatedTest` running sequentially does not replace an ordering-controlled concurrency test.**

## 42. L1/L2 cache, single-flight, and cache restore

One deployment:

```text
Orders Pod-A -> Caffeine L1 -> Redis L2 -> AS-A/AS-B
Orders Pod-B -> Caffeine L1 -> Redis L2 -> AS-A/AS-B
```

Tenant isolation tests must include:

1. Both L1 and L2 use the full trust-context key.
2. An L2 entry verified with 2 seconds remaining, when moved to L1, **must not be granted a fresh 30 seconds**.
3. `expire-after-access` does not extend positive state indefinitely.
4. Per-tenant cache quota/eviction does not degrade another tenant's availability beyond budget.
5. Single-flight uses a key scoped by issuer/RS/caller/tenant if projections differ, not just a token fingerprint.
6. Service A's Redis user/ACL cannot read B's namespace when the threat model requires it.
7. Restoring an old Redis snapshot does not resurrect revoked tokens or lose the epoch fence.
8. AS outage + expired L1/L2 = fail closed.
9. Negative `active:false` from AS-A is not misreused at B.
10. Do not store raw access tokens in Redis keys/logs; use a protected HMAC fingerprint.

**Proper cache isolation does not by itself grant tenant access.** Token facts may be tenant-independent per the AS contract; even then, membership/decision/response caches must remain tenant-separated.

## 43. Test PostgreSQL Row-Level Security if present

With PostgreSQL RLS, a query with correct filter logic but the wrong DB session can leak a tenant. Illustrative example:

```sql
CREATE POLICY tenant_order_policy ON orders
USING (tenant_id = current_setting('app.current_tenant', true))
WITH CHECK (tenant_id = current_setting('app.current_tenant', true));
```

This is a **policy example** requiring matching column types, role ownership, RLS enablement, FORCE RLS, and lifecycle/transaction contracts. `current_setting` returns text; if tenant is a UUID, it must be cast/validated.

Integration tests against a real database:

- The application's role is governed by the RLS policy, not superuser/bypassrls.
- Connection A `SET LOCAL app.current_tenant='tenant-A'` inside the transaction -> only A rows.
- Connection B with tenant B -> only B rows.
- Pool reuse after transaction A does not retain A's context when running B.
- Missing tenant context -> no rows/deny, do not default to all.
- Wrong-tenant `INSERT/UPDATE` writes are blocked by `WITH CHECK`.
- Async/batch operations also set the context properly.
- RLS queries and the application still check owner/ACL per business policy.

**Do not assert RLS safety from H2/in-memory mocked repositories.** Use Testcontainers PostgreSQL or an equivalent test environment running the real engine.

## 44. Hibernate/JPA tenant discriminator and query cache

If using Hibernate multi-tenancy, schema-per-tenant, or a discriminator, also test:

- `CurrentTenantIdentifierResolver` obtains the tenant from the **authorized context**, not merely a request header.
- `MultiTenantConnectionProvider` chooses the right connection/schema/database.
- Same primary key in tenant A/tenant B does not return the wrong row.
- L2 cache/query cache partitions properly by tenant identity and visibility, per the version/config in use.
- EntityManager/session is not shared across requests from different tenants.
- Transaction rollback/connection pool cleanup does not cause session B to use schema A.
- Native queries, Criteria/JPQL, and reporting queries do not bypass the tenant discriminator.
- Background jobs do not implicitly use a default tenant/global schema.
- Bulk updates/deletes do not omit the tenant predicate.

A mocked repository unit test will not detect connection/schema routing bugs. You need **integration tests with transactions, real queries, and same-ID data**.

## 45. Event consumers, async, and scheduled jobs also need tenant context tests

A flow may transition from HTTP to a message queue:

```text
HTTP request tenant-A
  -> Orders service
  -> publishes order.created event
  -> async worker consumes event
  -> Billing/analytics update
```

Risks:

- Event contains a client-supplied `tenant_id` unverified by the server.
- Async worker reuses another request's `SecurityContext`.
- Scheduled job chooses default tenant B when payload lacks a tenant.
- A dead-letter replay sends event A through consumer B.
- A service token with global privileges is used on behalf of a user without business authorization.
- Event logs/error bodies leak raw access tokens.

Tests:

1. Producer emits events **only after** authentication/authorization and transaction success.
2. Event carries the canonical tenant ID and correlation/actor context per schema, **without raw access tokens**.
3. Consumer verifies event source/workload identity and tenant ownership.
4. Parallel A/B consumers do not mix records.
5. Retry/dedup/idempotency does not create cross-tenant side effects.
6. Dead-letter replay/restore preserves the tenant boundary.
7. Messages with missing/unknown tenant must fail closed or be quarantined.

**Do not assume a user SecurityContext propagates safely across a queue.** An explicit machine/delegation trust contract is required.

## 46. Machine principals and cross-tenant support access

Not every opaque token has a user `sub`. With client credentials:

```json
{
  "active": true,
  "client_id": "orders-reconciler-A",
  "scope": "orders:reconcile",
  "aud": ["https://api.example.test/orders"],
  "tenant_id": "tenant-A"
}
```

Tests:

- Machine token A only calls machine endpoints/tenant A per contract.
- Machine token cannot automatically read user orders like a user.
- `client_id` is not treated as an owner user ID.
- A service credential with "admin" scope in A does not by default have rights in B.
- Dedicated cross-tenant support routes have explicit entitlement, actor, approval, time-limited grant, and audit.
- Revoked support grants stop working even while the access token remains active if grant state must be checked dynamically.
- Do not take admin roles from a client-sent `X-Role` header.
- Break-glass actions still maintain subject/workload provenance and no hidden global bypass.

**Legitimate cross-tenant access requires its own policy**, not an `isAdmin` flag stripping all tenant predicates.

## 47. WebFlux differs from Servlet in multi-tenant testing

| Servlet/MVC | Reactive/WebFlux |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `MockMvc` | `WebTestClient` |
| `AuthenticationManagerResolver<HttpServletRequest>` | `ReactiveAuthenticationManagerResolver<ServerWebExchange>` per contract |
| `SecurityContextHolder`/request | Reactive `SecurityContext` |
| Servlet thread pool | Reactor subscriber/context |

In WebFlux:

- Do not use a mutable `ThreadLocal currentTenant` to decide permissions across asynchronous stages.
- Test `flatMap`/`publishOn`/`subscribeOn` concurrency with interleaved A/B requests.
- `onErrorResume` on introspection timeout **must not** create a default principal.
- Reactive cache keys and in-flight `Mono` instances must not be shared across mismatched trust contexts.
- `WebTestClient` must execute the right `SecurityWebFilterChain` and test the remote AS HTTP contract if introspection is the goal.
- RLS/DB access may use R2DBC/Reactive transactions, requiring appropriate tenant context propagation.
- Cancellation must not write responses after commit or retain identity for the next subscriber.

**Do not use passing Servlet tests as proof that WebFlux is right**; keep the shared invariants, but test on the actual stack.

## 48. DPoP/mTLS-bound opaque tokens require sender binding tests

With RFC 9449 DPoP, a token may carry `cnf.jkt`. An AS returning `active:true` **does not** prove the current request carries a valid DPoP proof.

Tests:

- Token for the right tenant missing a DPoP proof -> deny.
- Wrong proof key, `htu`, `htm`, `ath` -> deny.
- Replayed `jti` or wrong nonce -> deny per DPoP profile.
- Proof from request A cannot be used at B/another URI/method when binding requires it.
- Introspection cache hits still verify the proof **on every request**.
- Do not log DPoP proof JWTs or private keys.

With RFC 8705 mTLS-bound tokens:

- Current client certificate must match `cnf.x5t#S256`.
- Wrong cert/unauthenticated termination -> deny.
- Forwarded-certificate headers from untrusted clients are stripped.
- Gateway TLS termination trust contract is tested end-to-end.

**Sender binding tests must not be reduced to `opaqueToken()` with a `cnf` attribute**: the helper does not verify proofs/certificates.

## 49. Error responses and privacy in cross-tenant testing

A tenant A caller requests a tenant B object. The API may use:

- `403 Forbidden` for domain denial.
- `404 Not Found` to **hide existence** per security policy.

Regardless of status:

- Do not include `owner=Bob`, `tenant=B`, invoice IDs, or private metadata in public bodies when unauthorized.
- Do not leak raw tokens/AS client secrets/introspection responses into responses/logs.
- `WWW-Authenticate: Bearer` must be accurate on authentication failures.
- Do not treat `active:false` and AS HTTP 401 caller credential errors as the same cause.
- Problem Details `status` matches the actual HTTP status if using RFC 9457.
- HTTP 404 due to a nonexistent route **does not** prove the owner/tenant guard.
- Error response cache/CDN must not reuse the wrong tenant/user context.
- Internal audit distinguishes policy denials from AS outages while maintaining PII access controls.

**A `status=404` test without provenance assertions is a very easy false positive to run into.**

## 50. Fuzz tenant selectors and paths

Attack inputs:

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

Tests:

- Canonicalize path/host per trusted gateway/route contract.
- Reject ambiguous/unknown tenants; do not fall back to A.
- Host/proxy headers follow trust policies; user input does not construct AS HTTP endpoints.
- Do not forward Bearer tokens to arbitrary `X-Issuer` (SSRF/token exfiltration).
- Do not bypass `securityMatcher` via encoded paths/version aliases.
- Do not construct Redis cache keys with unvalidated tenant IDs containing path separators/control characters.
- No header injection or excessive length allocation.
- Do not use A's secret when routing to B.

Fuzz inputs need sandboxing/timeouts; never send real tokens to external targets.

## 51. Mutation testing: a test must fail when a guard is removed

A suite can be all green simply because code always returns 403/404. Try **negative controls**:

| Simulated mutation | Which test must fail? |
| --- | --- |
| Remove `tenant_id` from SQL WHERE | Same order ID A/B integration |
| Remove membership check | Global token, non-member B |
| Remove audience validator | Billing token -> Orders route |
| Change unknown tenant resolver to managerA | Unknown tenant negative test |
| Share one AS credential for A/B | WireMock Basic caller verification |
| Remove `securityMatcher` fallback | Unknown API route test |
| Cache key only `HMAC(T)` | Per-caller projection A/B test |
| Use mutable singleton currentTenant | Parallel A/B race test |
| AS timeout -> fake authenticated principal | AS outage fail-closed test |
| Remove owner/ACL | Same-tenant other-owner negative test |
| Remove `exp` bound | Cache hard-expiry fake Clock test |
| Remove DPoP proof check | Bound-token proof negative test |

If these mutations do not make tests fail, fix the test setup/assertions. **Tests must prove the exact property being protected**, not just "hit an endpoint and got 403".

## 52. Test isolation and cleanup to avoid false positives

A multi-tenant test suite can become flaky when sharing singletons/caches/AS stubs:

- Reset WireMock stubs and request journals before each test.
- Do not leave catch-all `active:true` stubs from previous tests.
- If tests run in parallel, separate WireMock ports/contexts or serialize shared fixtures.
- Prevent Spring Test context caching from pointing to a stopped AS mock server.
- Reset/migrate DB fixtures and Redis namespaces by test-run ID.
- Ensure transactions roll back properly, **except tests needing commits to check async/invalidation**.
- Create distinct token names for AS A/B; test intentional same-token collisions only under controlled tests.
- Do not let `@WithMockUser` or default request `opaqueToken()` silently turn an unauthorized test into authenticated.
- Verify no-token baseline and positive A/B baselines.
- Test that stubs matched the right HTTP AS call (Basic identity, form token, expected URI).
- Clock injection/fake schedulers must not be shared across tests with conflicting times.
- Assert no protected read/write on denial, not merely HTTP status.

**"All tests passed" can be the result of bad fixtures and nonexistent routes**, not proper security.

## 53. Test strategy: CI gates and time tiers

Suggested pipeline:

| Stage | Tests | When to run |
| --- | --- | --- |
| Unit | Resolver allowlist, tenant policy, scope, membership, key generation | Every commit |
| Spring MVC | `opaqueToken()` positive/negative tenant/owner cases | Every commit |
| HTTP introspection | Raw Bearer + AS-A/AS-B WireMock + caller credentials | Every PR/build |
| DB isolation | PostgreSQL Testcontainers, same PK, tenant RLS/schema | Every PR/build |
| Gateway contract | Public route, identity headers, 401/403/404 | Before release |
| Cache integration | Redis L1/L2, expiry, revocation, cross-projection | Before release |
| Concurrency | Concurrent tenant switch, service context cleanup | Scheduled/PR security suite |
| Chaos/load | AS outage, rotation, replica skew, noisy neighbor | Periodic staging |

**Mandatory release gates:** token A to B deny, token B to A deny, matching tenant/owner allow, wrong owner deny, missing scope deny, wrong issuer/audience deny, AS unavailable fail closed, unmixed cache contexts.

**You do not need 100% of tests on every commit**, but never deploy security changes without running negative integration tests capable of catching bypasses.

## 54. Matrix of 84 multi-tenant test scenarios

| # | Input/condition | Expected invariant |
| --- | --- | --- |
| 1 | Token-bound A -> tenant A own object GET | May ALLOW |
| 2 | Token-bound A -> tenant B object GET | DENY |
| 3 | Token-bound B -> tenant B own object GET | May ALLOW |
| 4 | Token-bound B -> tenant A object GET | DENY |
| 5 | Tenant A read scope -> A POST write | DENY insufficient scope |
| 6 | Tenant A write scope -> A GET requires read | Do not infer read permission |
| 7 | Token A right tenant, other owner A | DENY |
| 8 | Token A right tenant, unknown object | 404, no data |
| 9 | Tenant A/B same orderId=101 | No mixed records |
| 10 | Issuer A/B same sub=user-42 | No mixed principals/membership |
| 11 | Global token, Alice member A | Per membership/owner |
| 12 | Global token, Alice not member B | DENY |
| 13 | Global token, Alice member A/B | Separate permissions per tenant |
| 14 | Global token membership B revoked | DENY after freshness SLO |
| 15 | Membership service timeout | Fail closed |
| 16 | Token missing `tenant_id` in tenant-bound profile | DENY |
| 17 | Token missing `tenant_id` in global profile | Per membership, do not reject just for missing |
| 18 | Tenant ID claim wrong type | DENY/schema policy |
| 19 | Client alters `X-Tenant-Id` | No privilege escalation |
| 20 | Client alters requested tenant URL | No privilege escalation |
| 21 | Unknown tenant path | DENY, no default manager |
| 22 | Disabled tenant path | DENY even if cached token remains |
| 23 | Host A, token A | Verify A policy |
| 24 | Host B, token A | DENY |
| 25 | Spoofed `X-Forwarded-Host` | Does not arbitrarily change trusted AS |
| 26 | Untrusted `X-Issuer` URL | No SSRF/token exfiltration |
| 27 | A route chooses AS-A | Correct caller AS-A |
| 28 | B route chooses AS-B | Correct caller AS-B |
| 29 | A route unexpectedly calls AS-B | Test fail |
| 30 | B route unexpectedly calls AS-A | Test fail |
| 31 | AS-A Basic secret valid | Valid introspection contract |
| 32 | AS-B Basic secret valid | Valid introspection contract |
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
| 43 | Token wrong audience Billing->Orders | DENY |
| 44 | Token right audience but wrong scope | DENY |
| 45 | Token wrong issuer | DENY |
| 46 | Token `exp` passed | No cached acceptance |
| 47 | Repeated positive cache hits | No sliding lifetime beyond limit |
| 48 | AS outage with expired cache | Fail closed |
| 49 | Negative cache A used at B | No wrong shared result |
| 50 | In-flight active after revoke event | No cache resurrection |
| 51 | Membership epoch changes | Stale policy decision invalidated |
| 52 | Redis L2->Caffeine L1 | Absolute TTL preserved |
| 53 | Redis restore old snapshot | Stale token not resurrected |
| 54 | Redis ACL app A reads B namespace | Blocked if required by design |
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
| 66 | Machine token A -> B user route | DENY |
| 67 | Machine token A -> machine-only A | Limited ALLOW |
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

**Do not turn the matrix into a list of 84 Mockito tests that only assert `isForbidden()`.** Each case has its appropriate **verification layer**: AS HTTP stub, real MockMvc filter, DB/RLS integration, gateway E2E, or chaos/concurrency. What matters is the meaningful property verified, not the count.

## 55. Case study: same `sub` and same `orderId` leaking data

A hypothetical production bug:

```text
Tenant A uses issuer AS-A; subject=user-42; orderId=101 amount=100
Tenant B uses issuer AS-B; subject=user-42; orderId=101 amount=900

Membership cache key = "member:user-42".
Order response cache key = "order:101".

09:01 Alice/A requests A/101 -> caches member and order amount=100.
09:02 Bob/B requests B/101 -> receives cached A order amount=100.
09:03 Bob/B updates B/101 -> service may apply wrong owner mapping.
```

Remediation test plan:

1. Create fixtures with the same `sub`/`orderId` across two ASes/tenants.
2. AS-A/AS-B HTTP stubs verifying separate caller credentials.
3. Run request A then B; assert B receives 900, not 100.
4. Run request B then A; assert A receives 100.
5. Negative Alice/A asks for B/101 -> deny/no data.
6. Test removing tenant from membership/response cache key by mutation -> suite fails.
7. Test omitting issuer from subject identity -> suite fails.
8. Repeat concurrent A/B requests with `CyclicBarrier`.
9. Verify DB tenant predicates, Redis namespaces, and gateway routes.
10. Confirm errors/logs do not expose raw tokens or out-of-policy tenant data.

**Having the AS confirm `active:true` does not help if the domain/cache uses the wrong context to read data.**

## 56. Case study: tenant A token used when AS-B fails

A hypothetical routing/availability bug:

```text
T_A is valid in AS-A for tenant A.
Client calls /api/tenants/tenant-B/orders with T_A.
Resolver correctly selects AS-B.
AS-B times out.
A generic fallback selects the last successful principal from A.
Request accesses tenant-B resources.
```

This is a **critical fail-open**. The test suite must:

1. Prime the cache with a successful token A, then call B with the same T_A.
2. Stub AS-B timeout/503, **not** `active:false`.
3. Assert request B never obtains an authenticated principal from A.
4. Assert no reads/writes to tenant B data and no domain events emitted.
5. Verify no fallback to AS-A, no global lastPrincipal, no cached A projection.
6. Assert internal `AS_UNAVAILABLE` category.
7. If the public API defines a `503` mapper, assert status/body; **do not assume Spring creates it automatically**.
8. Test AS-B recovering and returning `active:false`: must DENY with invalid-token semantics.
9. Test AS-B returning active=true **but tenant_id=A`: tenant-bound validator still DENIES.
10. Repeat parallel A/B traffic; no context leak.

**An AS outage is never a reason to "temporarily allow" using another tenant's principal.**

## 57. Multi-tenant testing implementation checklist

### Token/AS contracts

- [ ] Define tenant-bound vs. global token semantics.
- [ ] `tenant_id` is only an extension claim; AS profile is documented.
- [ ] Multiple issuers/RS callers have a trusted allowlist/registration.
- [ ] `AuthenticationManagerResolver` chooses the right manager but does not automatically grant tenant permissions.
- [ ] Token A route B DENY; token B route A DENY.
- [ ] Wrong audience/issuer/scope tested independently.
- [ ] Per-tenant Basic introspection caller credentials are accurate.
- [ ] AS `active:false`, AS caller HTTP 401, and AS timeout are distinguished.
- [ ] No fail open when an AS fails or registration is unknown.

### Spring Security tests

- [ ] `@AutoConfigureMockMvc` has filters enabled or `.apply(springSecurity())`.
- [ ] `opaqueToken()` is used to test simulated principal/authorization, not claimed to test HTTP AS.
- [ ] Raw Bearer + AS HTTP stub tests filter, introspection, scope mapper, and credentials.
- [ ] `@EnableMethodSecurity` and proxy method calls are tested.
- [ ] `SecurityFilterChain` matching/order/fallback are tested.
- [ ] CSRF/CORS tests are separated from scope/tenant denials.
- [ ] Positive A/B routes succeed; negative tests actually trigger guards.
- [ ] No-token 401, wrong-tenant 403/404, and AS outage public contracts are accurate.
- [ ] Test fixtures avoid leaked AS stubs/caches/mock Authentication from prior tests.

### Data/cache/tenant isolation

- [ ] Data seeded with same `sub` and `orderId` across both tenants.
- [ ] DB queries bind tenant+owner; RLS/schema tested against a real engine if applicable.
- [ ] Membership/decision/response cache keys include sufficient tenant/issuer/subject/policy dimensions.
- [ ] Introspection cache does not mix AS caller/resource projections.
- [ ] Positive TTL does not exceed `exp`; revocation/membership SLOs are tested.
- [ ] L1/L2/Redis restore/race conditions have negative tests.
- [ ] No raw tokens in cache keys, logs, or metrics.
- [ ] Concurrent tenant switching does not use mutable singleton state.
- [ ] Async/event consumers have trusted tenant provenance and idempotency.

### Gateway/operations/adversarial

- [ ] Spoofed identity/issuer/tenant headers are neutralized.
- [ ] Unknown/disabled tenants fail closed; do not default to manager A.
- [ ] Gateway/Host normalization and encoded paths are tested.
- [ ] Machine vs. user vs. delegated principals have separate entitlements.
- [ ] DPoP/mTLS sender binding is tested if enabled.
- [ ] Error bodies do not leak tenant B resource existence per conceal policy.
- [ ] CI gates include tests that fail if tenant/owner guards are removed.
- [ ] Concurrency/AS outage/Redis chaos have staging protocols and rollback.
- [ ] Dashboards exist for AS caller failures, wrong-tenant denials, cache cross-projection anomalies, and latency.
- [ ] Test results clearly reflect the policy/AS profile/version running.

## 58. Self-check questions

**1. How does multi-tenant testing differ from testing a normal Resource Server?**  
It must prove that principals, scopes, ASes, caches, memberships, and data **cannot be used across tenants**, especially when IDs collide.

**2. Can a tenant ID in the URL be used as proof of permission?**  
No. It is a selector that must be cross-checked against token policy/membership/owner from a trusted source.

**3. Does `opaqueToken()` in MockMvc call the AS?**  
No. It creates a mock `BearerTokenAuthentication` for testing post-authentication authorization.

**4. How do you test real HTTP introspection?**  
Send raw `Authorization: Bearer T` through the security filter and use an HTTP AS stub/WireMock with the proper caller Basic credentials.

**5. Does `active:true` for token A allow calling B?**  
No, if the AS/token profile only permits A. Separate tenant authorization and audience/issuer checks are required.

**6. Is a global token without `tenant_id` non-compliant?**  
No. `tenant_id` is not a required RFC 7662 field; membership must be checked per the right profile.

**7. Can the same `sub=user-42` at AS-A/AS-B share a membership key?**  
Not by default; issuer/trust domain is required to distinguish principals.

**8. Why intentionally seed the same `orderId=101` in A/B?**  
To catch bugs where SQL/cache keys only use the object ID and omit the tenant.

**9. Does `AuthenticationManagerResolver` prove the user belongs to the selected tenant?**  
No. It only selects the manager/AS; the token and membership must still be verified.

**10. Why is AS-B HTTP 401 caller credential not the same as `active:false`?**  
HTTP 401 indicates invalid RS-AS credentials; `active:false` indicates an unusable token for an authorized introspection caller.

**11. Why can a MockMvc `403` test be a false positive?**  
Because CSRF/fallback/another route blocked the request before the intended tenant/scope guard.

**12. How does `securityMatcher` differ from `requestMatchers`?**  
`securityMatcher` selects the filter chain; `requestMatchers` enforces policy inside that chain.

**13. Must an introspection cache always include tenant in its key?**  
Yes when the AS result/context depends on the tenant; if token facts are tenant-independent within the same trust context they may be reused, though membership/response caches remain tenant-scoped.

**14. What database type should be used to test RLS?**  
A real engine (such as PostgreSQL) and an app DB role subject to RLS, not just an in-memory mock.

**15. What happens when tenant membership is revoked while the token is still active?**  
Tenant authorization must deny within the freshness SLO; an active token does not restore membership rights.

**16. What dangerous thing can concurrent A/B requests do?**  
Overwrite a mutable `currentTenant`, causing request A to read B's data or use the wrong SecurityContext.

**17. Can a DPoP-bound token cache hit skip proof verification?**  
No. Sender proof/cert must be verified on every request.

**18. Must AS outage tests assert a public 503 in every Spring app?**  
No. 503 is an application contract if custom-mapped; the standard invariant is fail closed/no data.

**19. What makes a negative test valuable?**  
It must **fail when protections are removed** such as audience checks, tenant SQL predicates, or membership guards.

**20. What is the single most important principle when testing multiple tenants?**  
**Verify the token against the right AS/RS context, enforce permissions by exact tenant and object, and prove that another tenant's principal, cache, or data can never be reused — even under remote failures or concurrent requests.**

## 59. Runbook when a cross-tenant test failure is detected

If an A->B negative test unexpectedly returns 2xx:

1. **Do not disable the test or change the expected status** just to turn CI green.
2. Capture a sanitized request correlation ID, tenant registration, and AS caller ID; never log raw Bearer tokens.
3. Check whether `MockMvc` has Security filters enabled.
4. Check whether the `opaqueToken()` helper is bypassing AS routing; if so, add raw Bearer integration tests.
5. Verify `SecurityFilterChain` first match, path canonicalization, and fallback.
6. Verify the resolver selects the right AS manager/caller; unknown tenants fail closed.
7. Verify what `active:true/false` and aud/tenant metadata the AS actually returned.
8. Verify membership/issuer/subject keys, especially same `sub` across issuers.
9. Verify DB queries/RLS/connections and response caches, especially same order IDs.
10. Check whether concurrent contexts or stale caches alter results depending on request order.
11. Write a regression test with provenance and mutation controls.
12. Assess potentially exposed data, blast radius, and cache purge/revocation/incident response per process.
13. Canary release once all positive/negative tests pass.
14. Add the test to the release gate so the bug cannot regress.

**A wrong-tenant 2xx result is a security incident candidate**, not test flakiness to ignore.

## 60. References

- [Spring Security — OAuth 2.0 Resource Server Multi-tenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html): Tenant resolution, `AuthenticationManagerResolver`, opaque/JWT coexistence, trusted issuer allowlist.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, introspection URI/caller credentials, `SCOPE_` authority mapping.
- [Spring Security — Testing OAuth 2.0 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` helper, attributes, authorities, principal customization, and limits of mock Authentication.
- [Spring Security — Setting Up MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html): `.apply(springSecurity())` and FilterChainProxy.
- [Spring Security — Java Configuration and Multiple HttpSecurity](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): `SecurityFilterChain`, `securityMatcher`, and chain ordering.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity` and `@PreAuthorize`.
- [Spring Security — Reactive Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): `ReactiveOpaqueTokenIntrospector`, reactive pipeline.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, per-RS response, caller errors, cache freshness.
- [RFC 7662 `2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): `active:false` and caller-specific projection.
- [RFC 7662 `4 — Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): `exp` and stale authorization.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer HTTP/`WWW-Authenticate`.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): Audience/token restriction, replay considerations.
- [RFC 8707 — OAuth 2.0 Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707.html): Resource-specific audience.
- [RFC 9449 — DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): Sender-constrained tokens, request proof, replay.
- [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705.html): Certificate-bound tokens.
- [OWASP Multi Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html): Tenant selector vs authorized context, cache/session/data isolation.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): Least privilege, deny by default, and per-object authorization.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): Tenant/owner/ACL negative testing.
- [WireMock — Stubbing](https://wiremock.org/docs/stubbing/): Response stubs/HTTP fault injection.
- [WireMock — Verifying](https://wiremock.org/docs/verifying/): AS HTTP caller credential/form verification.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): Parameterized/concurrency/lifecycle tests.
- [Testcontainers — Java](https://java.testcontainers.org/): Integration tests with real databases.
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html): RLS tenant/owner boundaries.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): Token/PII/secret redaction.

> **Remember:** **Multi-tenant testing is security-boundary testing, not just creating two users and asserting 200/403.** Use fixtures with colliding `sub` and `orderId` across A/B to catch cache/DB bugs, distinguish tenant-bound from global tokens, test `AuthenticationManagerResolver` and introspection caller credentials per AS registration, and **do not treat `opaqueToken()` as an HTTP introspection test**. With raw Bearer + AS HTTP stubs, verify token A is unusable at B, issuer/audience are valid, and AS unavailability fails closed; with MockMvc/method security, verify membership/owner/ACL; with databases and gateways, verify data, header, and response isolation; with concurrency/caches, verify no cross-request principal leaks, stale grants, or cache resurrection. **A trustworthy test suite must fail immediately whenever tenant, issuer, audience, or owner checks are removed — and must never grant tenant B access from tenant A authentication data.**
