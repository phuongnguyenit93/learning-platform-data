# Keeping Mock Data Aligned with the Actual Runtime Contract

> **Chapter:** Data and Isolation  
> **Module:** `SPRING_SECURITY_TESTING`  
> **Goal:** Verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson focuses on designing fixtures, principals, JWT/OAuth2/OIDC payloads, data stores, and mock dependencies that **preserve the application's actual runtime contract**, so allow/deny checks never pass falsely or mask cross-user or cross-tenant access bugs.

## 1. Why Can "Easy-to-Use" Mocks Still Break Security Tests?

Suppose production receives a Bearer JWT with `sub = "alice"` and `scope = "invoices:read"`. The resource server maps the scope to the `SCOPE_invoices:read` authority. The controller uses `Authentication.getName()` to restrict queries by owner. A hasty test creates a user with `roles = "ADMIN"`, mocks the repository to return any invoice, and asserts only HTTP `200`. That test does not reflect what actually flows through the application at runtime:

- The test grants `ROLE_ADMIN`, whereas runtime uses `SCOPE_invoices:read`.
- The mock repository ignores owner or tenant conditions.
- `@WithMockUser` supplies a pre-built principal without running the Bearer filter or JWT decoder.
- The returned data could belong to another user, yet the test never checks it.

As a result, the test passes even when the real policy may be broken. **A useful test double must match the contract at the boundary being verified**, rather than merely supplying just enough data to avoid a `NullPointerException`.

### 1.1. A Contract Is More Than Method Signatures

| Part of the Contract | Runtime Example | Error-Prone Fixture | What Must Match |
| --- | --- | --- | --- |
| Identity | `sub` from JWT or `iss + sub` pair from OIDC | Using email/display name as user ID | Stable identifier key from the exact source |
| Principal type | `Jwt`, `OidcUser`, `OAuth2User`, custom principal | Always using default `@WithMockUser` | Exact type when code casts or reads claims |
| Authority | `SCOPE_invoices:read` | `roles = "invoices:read"` creates `ROLE_invoices:read` | Post-mapping value matching runtime |
| Claims | `aud` is a list, `exp` is an instant, `tenant_id` is a string | Making every claim a string or `Map<String, String>` | Claim types, names, and semantics |
| Data | Invoice belonging to `tenant-a` and `alice` | Repository returns `tenant-b` invoice regardless of filter | Association keys and query predicates |
| Token | Access token with expiry, scope, registration | Immortal token that never expires | Accurate timestamps and storage location |
| HTTP | Session cookie, CSRF, Bearer header, status | Calling controller directly, skipping filters | Preserve the filter chain and request shape under test |
| Reactive | `Mono/Flux`, per-subscription Reactor Context | Shared `Mono.just` and `ThreadLocal` `SecurityContextHolder` | Publisher, propagation, per-subscription state |

**Fixture realism has a scope.** If you are testing a `hasAuthority(...)` expression, you can supply a mock `Authentication` with the right authority; you do not necessarily need to boot a real IdP. But if you are testing the rule that converts claims into authorities, do not pre-populate authorities and claim the converter ran.

## 2. Choosing Test Boundaries to Know What Is Real and What Is Mocked

In `SPRING_SECURITY_TESTING`, the test suite can use `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mock JWT/OAuth2/OIDC helpers. Decide clearly what is being verified before mocking.

```mermaid
flowchart LR
    A["HTTP request"] --> B["Spring Security filter / WebFilter chain"]
    B --> C["Authentication:<br/>JWT, OAuth2, session, Basic"]
    C --> D["Authority / principal mapping"]
    D --> E["Controller / reactive handler"]
    E --> F["Service & method security"]
    F --> G["Repository / external API"]
    G --> H["Data: user, tenant, owner"]
```

| Primary Goal | Can Be Mocked | Should Remain Real |
| --- | --- | --- |
| Controller uses the right principal | Authenticated principal via `@WithMockUser`, `jwt()`, `oidcLogin()` | Argument resolution, controller, and HTTP security chain |
| HTTP authorization | Identity with exact authorities | Request matchers, `SecurityFilterChain`/`SecurityWebFilterChain` |
| Mapping JWT claims → authorities | JWT claims matching the contract | The converter under test |
| Verifying JWT, `kid`, and JWKS | Test IdP/JWKS HTTP server, test private key | Bearer filter and `JwtDecoder`/`ReactiveJwtDecoder` |
| OIDC account mapping | IdP responses or `OidcUserService` delegate | Service mapping issuer–subject pair and local roles |
| Query tenant isolation | Database seeded with multiple tenants | Query/criteria and data constraints in repository |
| How service passes tenant/owner to repository | Mock repository with strict argument matching | Controller, service, principal extraction |
| Reactive identity propagation | Principal placed into Reactor Context for test | `Mono/Flux` pipeline, security context access, business logic |

Do not mock the exact component the test intends to prove. To test `JwtAuthenticationConverter`, do not use `jwt().authorities(...)` as proof of the converter. To test a tenant-isolated query, do not mock the repository with `thenReturn(invoice)` regardless of inputs.

## 3. Separating Identity, Permissions, and Data Ownership

A straightforward design for an invoice API:

- JWT has `sub = alice` and scope `invoices:read`.
- User store or claims mapping provides `tenantId = tenant-a`.
- Invoice `inv-a` belongs to `tenant-a` and owner `alice`; `inv-b` belongs to `tenant-b` and owner `bob`.
- A user may only read an invoice if authenticated, holding the required permission, and the data lies within their allowed scope.

Do not collapse three questions into one: **right user**, **right permission**, and **right record**.

```mermaid
flowchart TD
    A["GET /api/invoices/inv-a"] --> B{"Valid Authentication?"}
    B -->|No| C["401 or redirect"]
    B -->|Yes| D{"Has SCOPE_invoices:read?"}
    D -->|No| E["403 Forbidden"]
    D -->|Yes| F{"Record matches tenant and owner?"}
    F -->|No| G["404 Not Found<br/>or 403 policy"]
    F -->|Yes| H["200 OK + permitted invoice"]
```

Returning `404` for out-of-scope records reduces the risk of disclosing ID existence; some applications choose `403` per their API contract. Pick one policy, document it clearly, and test consistently. Never allow a test to return cross-tenant data and ignore it just because the status is `200`.

## 4. Servlet Example: MockMvc and Repository Mocks Preserving Query Predicates

### 4.1. Model and Query Contract

```java
public record Invoice(
    String id,
    String tenantId,
    String ownerId,
    long amountInCents
) {}

public interface InvoiceStore {
    Optional<Invoice> findVisible(
        String invoiceId, String tenantId, String ownerId);
}
```

The contract of `findVisible(...)` is to **return an invoice only if ID, tenant, and owner all match**. To test code calling the service, you can mock this interface; however, to prove the real SQL/criteria executes accurately, you need a separate repository integration test over data with contrasting records.

Service design:

```java
@Service
public class InvoiceService {
    private final InvoiceStore store;

    public InvoiceService(InvoiceStore store) {
        this.store = store;
    }

    public Optional<Invoice> findVisible(
            String invoiceId, String tenantId, String ownerId) {
        return store.findVisible(invoiceId, tenantId, ownerId);
    }
}
```

To avoid wrong assumptions about JWTs, suppose the app uses a tenant verification layer:

```java
public interface TenantResolver {
    String resolveTenant(Authentication authentication);
}

@RestController
@RequestMapping("/api/invoices")
class InvoiceController {
    private final InvoiceService service;
    private final TenantResolver tenants;

    InvoiceController(InvoiceService service, TenantResolver tenants) {
        this.service = service;
        this.tenants = tenants;
    }

    @GetMapping("/{id}")
    ResponseEntity<Invoice> read(
            @PathVariable String id, Authentication authentication) {
        String ownerId = authentication.getName();
        String tenantId = tenants.resolveTenant(authentication);

        return service.findVisible(id, tenantId, ownerId)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

Key point: `TenantResolver` is a **trusted application component**, and must not arbitrarily take the tenant from a client-controlled header without checking membership. The code example shows the verification point; the resolver implementation may combine a verified JWT claim with DB membership or an authenticated session.

### 4.2. SecurityFilterChain for GET

```java
@Configuration
class InvoiceApiSecurity {
    @Bean
    SecurityFilterChain invoiceFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/api/invoices/**")
                .hasAuthority("SCOPE_invoices:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults()))
            .build();
    }
}
```

These examples use only `GET` to avoid mixing CSRF checks with read permissions. When adding `POST`/`PATCH`/`DELETE`, test CSRF according to the real authentication mechanism (session cookie vs. Bearer-only API) and the application's configured policy—never disable CSRF just to make tests pass.

### 4.3. MockMvc with Realistic Principal and Data Relationships

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class InvoiceSecurityMvcIT {

    @Autowired MockMvc mvc;
    @MockitoBean InvoiceStore store;
    @MockitoBean TenantResolver tenants;

    @Test
    void aliceCanReadOnlyHerInvoice() throws Exception {
        Invoice allowed =
            new Invoice("inv-a", "tenant-a", "alice", 4500);
        when(tenants.resolveTenant(any(Authentication.class)))
            .thenReturn("tenant-a");
        when(store.findVisible("inv-a", "tenant-a", "alice"))
            .thenReturn(Optional.of(allowed));

        mvc.perform(get("/api/invoices/inv-a")
                .with(jwt()
                    .jwt(jwt -> jwt.subject("alice"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_invoices:read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("inv-a"))
            .andExpect(jsonPath("$.tenantId").value("tenant-a"))
            .andExpect(jsonPath("$.ownerId").value("alice"));

        verify(store).findVisible(
            "inv-a", "tenant-a", "alice");
    }

    @Test
    void aliceCannotReadBobsInvoice() throws Exception {
        when(tenants.resolveTenant(any(Authentication.class)))
            .thenReturn("tenant-a");
        when(store.findVisible("inv-b", "tenant-a", "alice"))
            .thenReturn(Optional.empty());

        mvc.perform(get("/api/invoices/inv-b")
                .with(jwt()
                    .jwt(jwt -> jwt.subject("alice"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_invoices:read"))))
            .andExpect(status().isNotFound());

        verify(store).findVisible(
            "inv-b", "tenant-a", "alice");
    }
}
```

`@MockitoBean` is available from Spring Framework 6.2+; older Spring Boot versions can use `@MockBean`. Static imports include `SecurityMockMvcRequestPostProcessors.jwt`, `MockMvcRequestBuilders.get`, `MockMvcResultMatchers.status/jsonPath`, and Mockito `when/verify/any`.

Both cases above keep the real filter chain and verify the controller passes the right `invoiceId`, `tenantId`, and `ownerId`. **They do not test the implementations of `TenantResolver` or `InvoiceStore`** because both beans are mocked. Each contract needs separate tests if those are data-leakage risk points.

Avoid the following pattern:

```java
// Dangerous in data isolation tests:
when(store.findVisible(anyString(), anyString(), anyString()))
    .thenReturn(Optional.of(
        new Invoice("inv-b", "tenant-b", "bob", 9000)));
```

This fixture ignores all query conditions and can distort the meaning of an authorization test. A mock using `anyString()` is fine when parameters are irrelevant to the test goal; when verifying isolation, **arguments are part of the policy** and must match strictly.

## 5. Testing Persistence Separately: Do Not Mock Away Isolation Predicates

The unit-style test in section 4 proves the controller passes the right parameters. It does not know whether the repository actually filters by tenant/owner. To test persistence:

1. Seed at least contrasting records: `inv-a` for Alice/`tenant-a`, `inv-b` for Bob/`tenant-a`, and `inv-c` for Bob/`tenant-b`.
2. Call the repository with the same invoice ID but wrong owner or wrong tenant.
3. Assert only the qualifying record is returned.
4. Verify the query applies in the DB, not merely in the controller after fetching every record.

Suppose the app has a Spring Data JPA repository and an `invoices` table:

```java
public interface JpaInvoiceRepository
        extends JpaRepository<InvoiceEntity, String> {

    Optional<InvoiceEntity> findByIdAndTenantIdAndOwnerId(
        String id, String tenantId, String ownerId);
}
```

Example repository test (assuming the entity has matching constructors/getters):

```java
@DataJpaTest
class InvoiceRepositoryIsolationIT {

    @Autowired TestEntityManager em;
    @Autowired JpaInvoiceRepository invoices;

    @Test
    void dataQueryNeverReturnsOtherTenantOrOwner() {
        em.persist(new InvoiceEntity(
            "inv-a", "tenant-a", "alice", 4500L));
        em.persist(new InvoiceEntity(
            "inv-b", "tenant-a", "bob", 9000L));
        em.persist(new InvoiceEntity(
            "inv-c", "tenant-b", "bob", 7200L));
        em.flush();
        em.clear();

        assertTrue(invoices.findByIdAndTenantIdAndOwnerId(
            "inv-a", "tenant-a", "alice").isPresent());
        assertTrue(invoices.findByIdAndTenantIdAndOwnerId(
            "inv-a", "tenant-a", "bob").isEmpty());
        assertTrue(invoices.findByIdAndTenantIdAndOwnerId(
            "inv-c", "tenant-a", "bob").isEmpty());
    }
}
```

The repository snippet is an **auxiliary illustration**: the app needs an `InvoiceEntity`, schema, and JPA dependencies if used. If production uses R2DBC or Reactive MongoDB, replace it with the matching repository test on the right data engine; do not use a JPA slice to infer reactive query behavior.

Repository tests against a real database or test container catch queries missing a tenant criterion. In-memory H2 can differ from PostgreSQL/MySQL on data types, collation, constraints, row-level security, and SQL syntax. When security depends on database-specific features, run a test on a production-compatible engine.

### 5.1. Data Modeling and Tenant Rules

If the system uses row-level security, tenant filters, soft deletes, or composite unique constraints `(tenant_id, external_id)`, fixtures must seed all those fields. Creating just one valid record cannot detect a query missing a tenant filter; you need at least one **contrasting record matching all other fields**.

Also test soft-deleted records, disabled accounts, expired memberships, and ownership transfers. Those conditions are part of the data security contract, not decorative fixture details.

## 6. Authentication Data: Roles Are Not Scopes

`@WithMockUser(roles = "READER")` creates the authority `ROLE_READER`, whereas:

```java
@WithMockUser(authorities = "SCOPE_invoices:read")
```

sets the exact authority `SCOPE_invoices:read`. If the app protects an endpoint with `hasAuthority("SCOPE_invoices:read")`, the two setups are not equivalent.

In MockMvc:

```java
@Test
void scopeIsRequiredNotArbitraryRole() throws Exception {
    mvc.perform(get("/api/invoices/inv-a")
            .with(user("alice").roles("READER")))
        .andExpect(status().isForbidden());
}
```

In WebFlux:

```java
client.mutateWith(
        SecurityMockServerConfigurers.mockUser("alice")
            .roles("READER"))
    .get()
    .uri("/api/invoices/inv-a")
    .exchange()
    .expectStatus().isForbidden();
```

These snippets assume a real endpoint requiring `SCOPE_invoices:read` and an active filter chain. They test the **authorization rule**, not the origin of the scope.

### 6.1. JWT Claims and Authority Converters Are Two Separate Contracts

In many Spring Security Resource Server setups, `JwtGrantedAuthoritiesConverter` maps the `scope` or `scp` claim into authorities prefixed with `SCOPE_`. Claim names, delimiters, and prefixes are configurable. Never assume:

- Claim `roles=["ADMIN"]` automatically produces `ROLE_ADMIN` without a matching converter.
- Claim `scope="invoices:read"` automatically becomes `ROLE_READER`.
- A test calling `.authorities(...)` proved the code reads real scopes.
- A JWT containing `tenant_id` automatically checks membership.

Example testing the converter directly:

```java
@Test
void convertsScopeClaimToExpectedAuthority() {
    Jwt jwt = Jwt.withTokenValue("test-token")
        .header("alg", "RS256")
        .subject("alice")
        .claim("scope", "invoices:read invoices:write")
        .build();

    JwtGrantedAuthoritiesConverter converter =
        new JwtGrantedAuthoritiesConverter();

    Set<String> authorityNames = converter.convert(jwt)
        .stream()
        .map(GrantedAuthority::getAuthority)
        .collect(Collectors.toSet());

    assertTrue(authorityNames.contains(
        "SCOPE_invoices:read"));
    assertTrue(authorityNames.contains(
        "SCOPE_invoices:write"));
}
```

Here `Jwt` is built in the test; it is **not signed or decoded**. The test verifies the converter's behavior for the given claim. For an app's custom converter, inject and test **that exact converter** instead of instantiating another default object.

## 7. JWT/OAuth2/OIDC Fixtures Must Match Data Types and Structure

A mock claim with the right name but wrong type can pass controller tests and break at runtime. Below are fields to keep aligned with the provider and library contract.

| Data | Types / Semantics to Watch | Common Test Mistakes |
| --- | --- | --- |
| `sub` | Stable subject identifier string scoped to the issuer | Substituting email or display name |
| `iss` | Exact provider issuer | Using staging host instead of production while skipping validation |
| `aud` | Audience may be a list of values | Putting a random string and skipping audience checks |
| `iat`, `exp`, `nbf` | Instants with timezone and clock skew | Writing timestamps as local date-time strings |
| `scope` or `scp` | Space-delimited string or list, depending on provider | Attaching roles directly in tests, skipping parsing |
| `tenant_id` | May be a custom claim, not proof of membership by itself | Trusting headers/claims without running app policy |
| OIDC `id_token` | Verified claims with subject/issuer and ID Token data | Creating only `OAuth2User` without `OidcUser` |
| OIDC UserInfo | May not be returned; has separate claim policies | Assuming `getUserInfo()` is always non-null |
| OAuth2 authorized client | Registration ID, principal name, access token, nullable refresh token, expiry | Using the same token for every user or registration |
| Principal in `SecurityContext` | `UserDetails`/`Jwt`/`OidcUser`/custom depending on auth | Controller casting from default `@WithMockUser` |

### 7.1. Testing HTTP-Layer Allow/Deny with JWTs

```java
@Test
void jwtSubjectAndScopeMustMatchExpectedContract()
        throws Exception {
    mvc.perform(get("/api/invoices/inv-a")
            .with(jwt()
                .jwt(builder -> builder
                    .subject("alice")
                    .claim("scope", "invoices:read")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_invoices:read"))))
        .andExpect(status().isOk());
}
```

This illustrative case needs the repository/tenant resolver setup from section 4 to return valid data. `.authorities(...)` **explicitly grants the authority** and does not invoke the converter. This works well when testing controller/authorization logic with an already-authenticated JWT principal; it does not prove `JwtDecoder`, claim-to-authority mapping, or tenant membership.

To test real Bearer JWTs, sign a token with a test private key, expose public JWKS on a stub IdP, and send:

```http
GET /api/invoices/inv-a HTTP/1.1
Authorization: Bearer <test-signed-jwt>
```

Keep the app's filter chain, decoder, and validators active. Assert `401` for invalid signatures or invalid issuer/audience/timestamps per policy, `403` for authenticated tokens lacking scope, and `200` only when the data is also within allowed scope. Avoid calling `jwt()` and concluding token signatures were verified.

### 7.2. OIDC Fixtures: Subjects Have Issuers, Roles Have Sources

In OIDC Login, `OidcUser` exposes `getIdToken()`, `getUserInfo()`, `getSubject()`, and `getAuthorities()`. If the app maps to internal accounts, the linking key should be the **`issuer + subject` pair**, not a display email. A minimal test builder can produce an ID Token:

```java
static OidcIdToken testOidcToken(
        String issuer, String subject) {
    Instant now = Instant.now();
    return new OidcIdToken(
        "mock-id-token",
        now.minusSeconds(10),
        now.plusSeconds(600),
        Map.of(
            "iss", issuer,
            "sub", subject,
            "aud", List.of("example-client"),
            "iat", now.minusSeconds(10).getEpochSecond(),
            "exp", now.plusSeconds(600).getEpochSecond()));
}
```

This is a fixture for **post-authentication** tests, not a real signed ID Token. You can pass an `OidcUser` built from this token to `oidcLogin().oidcUser(...)` in MockMvc or `mockOidcLogin().oidcUser(...)` in WebTestClient. If a controller expects a custom principal with `localUserId`, use that exact custom principal type and write separate tests for the mapping service.

Seed two providers sharing `sub = "42"` with different `iss` values and verify they do not map to the same local account. Add cases where email changes without breaking the link, the internal user is disabled, internal roles are revoked, and the provider returns no UserInfo.

### 7.3. OAuth2 Client/Token Fixtures Must Track Registration

When the app acts as an OAuth2 client calling downstream APIs, `OAuth2AuthorizedClient` is typically stored by `registrationId` and `principalName`. A fixture putting one access token in a singleton and attaching it to every request can hide cross-user bugs. With `authorization_code`, a refresh token may exist; with `client_credentials`, a fresh access token is usually re-acquired via the grant rather than relying on a refresh token.

Test cases to cover:

- Two users sharing the same registration with different tokens, verifying tokens are never mixed.
- Same user across two registrations/scopes, verifying the token is picked from the right source.
- Expiring/expired token, verifying the manager applies clock skew/provider refresh and updates storage.
- Missing or revoked refresh token, verifying failure handling and that expired tokens are not sent downstream.

If the goal is refresh logic, keep the real `OAuth2AuthorizedClientManager` and stub the token endpoint rather than mocking away the manager. The principal fixture must match the name used to look up the authorized client.

## 8. Isolating Test Data Across Runs

Even when individual fixtures match the contract, tests can flake or leak data if they share state:

| Shared State | Risk | Isolation Strategy |
| --- | --- | --- |
| Static in-memory repository | Test B sees Test A's records | Instantiate separately or reset explicitly |
| Shared database | Records/tenants from prior case remain | Transaction rollback when appropriate, truncate/clean fixtures, or separate schema |
| `SecurityContextHolder` | Worker `ThreadLocal` retains old principal | Clean up in `finally`, use proper framework propagation |
| Reactor Context | Detached subscriptions carry wrong context | Compose publishers, scope context per subscription |
| `OAuth2AuthorizedClientService` | Previous user/registration token stays stored | Dedicated store or clear by exact key |
| MockWebServer / IdP stub | Queued responses drift across tests | Instantiate stub per test, reset dispatcher and request count |
| JWKS decoder cache | Test rotates key yet decoder holds old key | Isolate decoder/cache or explicitly test TTL policy |
| Mock beans | Prior test's stubbing/interactions affect next test | Reset per lifecycle or use dedicated mocks |
| Clock, UUID, random fixtures | Cases are not reproducible | Use controlled deterministic clocks and stable test IDs |

### 8.1. Do Not Overuse `@Transactional` as a Universal Reset Button

For many synchronous JPA slice tests, `@Transactional` with post-test rollback isolates the DB. However, do not assume rollback covers `@Async` tasks, transactions on separate threads, real HTTP servers, or reactive subscriptions with different transaction lifecycles. For R2DBC, use transaction mechanics and cleanup suited to the Reactive stack.

When a test runs an HTTP server on a random port, the test transaction on the JUnit thread is usually not the same transaction serving requests on server threads. Explicitly verify cleanup after each case. With DB row-level security, reset connection-pool session variables/tenant context as well, not just row data.

### 8.2. Every Test Needs Contrasting Data

A well-isolated fixture never has just one user and one invoice. At a minimum, include:

```text
tenant-a:
  alice -> inv-a (allowed)
  bob   -> inv-b (same tenant, different owner)

tenant-b:
  alice -> inv-c (same username, different tenant)
  carol -> inv-d (different tenant and different owner)
```

Contrasting pairs catch checks that enforce `ownerId` while forgetting tenant, enforce tenant while forgetting owner, or read the wrong request's `Authentication.getName()`. In systems allowing duplicate display names across users, tests should also use subject/local IDs independent of display names.

## 9. Reactive: Fixtures Must Travel with Reactor Context and Real Publishers

WebFlux stores `SecurityContext` in Reactor Context, so tests relying on `ThreadLocal` `SecurityContextHolder` cannot be ported verbatim. Tests on a `Mono` that never subscribe will not observe data access occurring at subscription time.

Example secured service:

```java
public interface ReactiveInvoiceStore {
    Mono<Invoice> findVisible(
        String invoiceId, String tenantId, String ownerId);
}

@Service
class ReactiveInvoiceService {
    private final ReactiveInvoiceStore store;
    private final TenantDirectory tenantDirectory;

    ReactiveInvoiceService(
            ReactiveInvoiceStore store,
            TenantDirectory tenantDirectory) {
        this.store = store;
        this.tenantDirectory = tenantDirectory;
    }

    @PreAuthorize("hasAuthority('SCOPE_invoices:read')")
    Mono<Invoice> read(String id) {
        return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .flatMap(auth ->
                tenantDirectory.resolveTenant(auth)
                    .flatMap(tenant ->
                        store.findVisible(
                            id, tenant, auth.getName())));
    }
}

public interface TenantDirectory {
    Mono<String> resolveTenant(Authentication authentication);
}
```

For `@PreAuthorize` to apply, `@EnableReactiveMethodSecurity` is required and the service must be invoked through the intercepted Spring bean. Internal `this.read(...)` calls or manual `new` instantiation bypass the proxy. Test both service methods and the HTTP chain when the goal is end-to-end verification.

### 9.1. StepVerifier Checking Exact Owner and Tenant

```java
@SpringBootTest
class ReactiveInvoiceIsolationIT {
    @Autowired ReactiveInvoiceService service;

    @MockitoBean ReactiveInvoiceStore store;
    @MockitoBean TenantDirectory tenants;

    @Test
    @WithMockUser(
        username = "alice",
        authorities = "SCOPE_invoices:read")
    void onlyMatchingTenantAndOwnerCanBeRequested() {
        Invoice invoice =
            new Invoice("inv-a", "tenant-a", "alice", 4500);
        when(tenants.resolveTenant(any(Authentication.class)))
            .thenReturn(Mono.just("tenant-a"));
        when(store.findVisible("inv-a", "tenant-a", "alice"))
            .thenReturn(Mono.just(invoice));

        StepVerifier.create(service.read("inv-a"))
            .expectNext(invoice)
            .verifyComplete();

        verify(store).findVisible(
            "inv-a", "tenant-a", "alice");
    }

    @Test
    @WithMockUser(username = "bob", roles = "VIEWER")
    void missingScopeNeverTouchesRepository() {
        StepVerifier.create(service.read("inv-a"))
            .expectError(AccessDeniedException.class)
            .verify();

        verifyNoInteractions(store, tenants);
    }
}
```

This example assumes `@EnableReactiveMethodSecurity` is enabled with Spring TestContext/Reactor Context integration. In method security tests, `@WithMockUser` suffices to verify roles/authorities at the service layer; it is not a real verified JWT/OIDC token. Critically, use `StepVerifier` to **subscribe** and assert `onNext`/`onError`/`onComplete`.

### 9.2. WebTestClient: Testing HTTP Requests and Per-Subscription Identity

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(SecurityMockServerConfigurers.springSecurity())
    .configureClient()
    .build();
```

With a GET handler protecting invoices, a mock JWT request:

```java
client.mutateWith(
        SecurityMockServerConfigurers.mockJwt()
            .jwt(jwt -> jwt
                .subject("alice")
                .claim("tenant_id", "tenant-a")
                .claim("scope", "invoices:read"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_invoices:read")))
    .get()
    .uri("/api/invoices/inv-a")
    .exchange()
    .expectStatus().isOk();
```

This is a **test fragment**: it requires the WebFlux handler, `SecurityWebFilterChain`, service, and matching fixture store/tenant directory as in prior examples. `mockJwt()` supplies a mock principal and authorities without running `ReactiveJwtDecoder`. To verify claim-to-authority conversion or JWT signatures, add tests with the real converter/decoder.

Testing isolation across Alice/Bob/anonymous requests can use distinct `mockUser()` or `mockJwt()` mutators per request. Avoid writing a mutable `Authentication` into a static field and reusing it across subscriptions. When a scheduler reuses worker threads, the fresh Reactor Context must be the source of identity—never leftover `ThreadLocal` state.

## 10. Realistic Test Data Does Not Mean Testing Only the Happy Path

A "production-like" fixture needs the edge and failure variants the real system encounters:

- JWT missing tenant claim or with the wrong type, or subject not matching a local account.
- Sufficient authority yet expired or revoked tenant membership.
- OIDC ID Token with valid subject yet disabled local user.
- Repository returning empty because the record belongs to another owner even though the ID exists.
- OAuth2 client with expired access token or rejected refresh token.
- Valid login yet `POST` missing CSRF when the app uses cookies/sessions.
- Principal changing across two consecutive requests on the same worker/scheduler.
- JSON requests missing required attributes, null values, or out-of-range values that runtime validators must reject.
- Paginated or list responses containing items across multiple tenants, not just a single record.

### 10.1. Minimum Matrix for HTTP Tests

| Authentication | Authority | Data | Additional Condition | Typical Outcome |
| --- | --- | --- | --- | --- |
| Missing | — | Any | GET requiring login | `401` or redirect per entry point |
| Present | Missing `SCOPE_invoices:read` | Any | GET | `403` |
| Present | Valid scope | Matching owner and tenant | GET | `200` + exact ID/owner |
| Present | Valid scope | Different owner | GET | `404` or `403` per contract |
| Present | Valid scope | Different tenant | GET | Never returns cross-tenant data |
| Present | Valid write role | Valid record | POST missing CSRF in session-based app | `403`, no side effects |
| Present | Wrong write role | Valid record | POST with valid CSRF | `403`, no side effects |
| Present | Valid write role | Valid record | POST with valid CSRF | `2xx`, scoped side effects |
| Invalid JWT | May self-declare scope | Any | Real decoder/validator | `401` |

Status codes can depend on entry-point type and API contract; do not hardcode `401` for OAuth2 login apps that redirect. What must be proven is **no unauthorized data exposure or side effects**.

### 10.2. Assertions Matter More Than Running Without Exceptions

Never assert only `status().isOk()`. For data isolation tests, also verify:

1. Response contains no records belonging to another user/tenant.
2. Repository/query was invoked with the right tenant and owner, or the real DB returns empty for out-of-scope records.
3. No side effects occur on denial (`verifyNoInteractions(...)` or inspecting DB/events).
4. No sensitive tokens, cookies, or claims leak in returned DTOs.
5. Subsequent tests or concurrent requests never inherit the previous test's identity or state.

These assertions act as **security invariant checks** rather than mere API smoke checks.

## 11. Designing Standardized Fixture Builders to Avoid Arbitrary Data

Instead of scattering inconsistent `Map.of(...)` literals across tests, create a factory controlling types and field names:

```java
final class IdentityFixtures {
    private IdentityFixtures() {}

    static Jwt invoiceReader(String subject, String tenantId) {
        Instant now = Instant.now();
        return Jwt.withTokenValue("unit-test-token")
            .header("alg", "RS256")
            .subject(subject)
            .issuer("https://idp.example.test/tenant-a")
            .audience(List.of("invoice-api"))
            .issuedAt(now.minusSeconds(10))
            .expiresAt(now.plusSeconds(600))
            .claim("tenant_id", tenantId)
            .claim("scope", "invoices:read")
            .build();
    }
}
```

The factory keeps JWT shape consistent in **post-authentication** tests. It does not sign tokens; never send the string `unit-test-token` in a Bearer header expecting a real decoder to accept it. When you need signature testing, create a separate factory issuing real JWS tokens signed with a test-only key.

To increase reliability:

- Name fixtures after **role and state**, such as `aliceReaderTenantA()`, `bobViewerTenantB()`, rather than `validUser()`.
- Provide controlled overrides for negative cases, such as `expiredJwt()`, `missingTenantClaim()`.
- Keep relationships consistent across users, memberships, invoices, and authorized clients.
- Use a fixed or controllable `Clock` when testing time boundaries instead of computing non-deterministic times throughout the suite.
- Separate mock-principal fixtures from real signed JWS fixtures; helper names should reflect the level of assurance.
- Never embed production tokens, secrets, or private keys in source files or test snapshots.

### 11.1. When to Use Strict Mocking?

Mockito strict stubbing catches unused stubs or unexpected calls, but **does not automatically enforce** data policies. Security tests need explicit assertions on arguments and results. Avoid slapping `lenient()` onto mock stores/tenant resolvers if doing so masks boundary violations.

With real data, test fixture builders do not replace unique constraints, foreign keys, row-level security, and transaction semantics. Add matching integration tests.

## 12. Lab Exercise

Build an invoice API where `GET /api/invoices/{id}` requires `SCOPE_invoices:read`, with tenant and owner enforcement. Implement the following test levels:

1. **Controller / Servlet HTTP:** Keep `SecurityFilterChain`, use `MockMvc.with(jwt())` with matching subject/authority. Mock `InvoiceStore` with exact arguments; verify `200`, `403`, and that another user's invoice is never exposed.
2. **Converter:** Create properly typed JWT claims and verify `JwtGrantedAuthoritiesConverter` or the app's real converter produces the expected authorities. Do not use `authorities(...)` to substitute for converter output.
3. **Data:** Seed Alice/Bob in the same tenant and the same username in another tenant. Verify the real repository restricts both owner and tenant, even when the exact invoice ID is known.
4. **OIDC:** Seed two issuers sharing the same subject; map them to two independent local accounts. Verify a custom `OidcUser` has contract-compliant ID Token/UserInfo and local roles from the right source.
5. **Reactive:** Use `@EnableReactiveMethodSecurity`, `StepVerifier`, and `WebTestClient.apply(springSecurity())`. Verify real publishers, `ReactiveSecurityContextHolder`, and zero side effects when lacking permissions.
6. **Real HTTP:** Send a real signed JWT in the Bearer header to a test decoder/JWKS; verify invalid signature, expired, or wrong-issuer tokens alongside valid tokens.
7. **State isolation:** Run two users sequentially and concurrently, resetting repositories/mocks/token stores; verify no principal, token, tenant, or data leaks between tests.
8. **Negative fixtures:** Try missing `tenant_id`, wrong scope type, expired authorized client, locked user, soft-deleted invoice, and POST missing CSRF per app configuration.

**Acceptance criteria:** for each test, the learner can explain **which data is mocked, which contract is preserved, which component runs for real, and which security invariant is being proven**. The test suite must contain contrasting data and tenant/owner assertions, not just passing tests with one user and one record.

**Key takeaway:** Mocks do not need to replicate all of production, but **interactions crossing the boundary under test must preserve runtime types, states, and semantics**. Mock just enough to isolate the unit under test while keeping real the filters, authorization rules, queries, and mappers being verified. Contract-faithful test data with cross-user/cross-tenant cases and clean per-test teardown provides far stronger evidence than a suite of `200 OK` tests that never inspect returned data.
