# Testing an OIDC Principal with Claims Supporting Business Rules

In the **Integrated Practice** chapter of the **SPRING_SECURITY_TESTING** module, learners must build a test suite that not only confirms a user is signed in, but proves **the OIDC identity carries the right claims and those claims are properly enforced in business decisions**. A request holding a valid principal type that lacks `tenant_id`, has `email_verified=false`, or belongs to a different tenant must still be rejected. Conversely, a principal with valid claims but missing authority must not execute privileged actions.

This lesson combines `spring-security-test` with **Servlet/MockMvc** and **Reactive/WebTestClient**, covering constructing `OidcUser`, ID token/UserInfo, `SecurityContext`, claims, authorities, and verifying HTTP 200/401/403/404 alongside persistence side effects. The focus is **testing behavior after OIDC Login has authenticated**. The `oidcLogin()` and `mockOidcLogin()` helpers do not execute Authorization Code exchanges, call an OIDC Provider, or verify ID token signatures, `nonce`, `issuer`, or `audience`; those mechanisms require a dedicated integration suite with a provider stub.

## 1. End-to-End Problem: Tenant-Scoped Invoice Approval

Suppose an application manages invoices for multiple organizations. Users log in via **OpenID Connect (OIDC)** in a browser, then submit:

```http
POST /api/tenants/tenant-a/invoices/42/approve
Cookie: <session-cookie-from-browser>
X-CSRF-TOKEN: <csrf-token-from-page>
```

Strings in the HTTP example are placeholders only, not real sessions or tokens. Sample business contract:

1. The session holds an `OidcUser` principal produced by OIDC Login.
2. Spring Security permits the endpoint when `Authentication` carries the `PERM_invoices.approve` authority.
3. The ID token must contain an application-defined claim `tenant_id` as a non-blank string matching the tenant in the URL.
4. The ID token must carry `email_verified` as a true boolean equal to `true`; missing, wrong-typed, or `false` values are invalid for this action.
5. Invoices must be queried by **both ID and tenant**, preventing access to another organization's invoice simply by guessing its ID.
6. When valid, the invoice transitions from `DRAFT` to `APPROVED` and an outbox event is written in the **same transaction**. Every rejected case must leave stored data untouched.

The `tenant_id` claim is a **custom claim defined by contract with the Identity Provider**, not a standard OIDC claim guaranteed in every ID token. Requiring `email_verified` is likewise an **illustrative business rule**: a verified email does not replace permission or tenant ownership checks.

```mermaid
flowchart TD
    A[HTTP request with OIDC session] --> B[SecurityFilterChain / SecurityWebFilterChain]
    B --> C{Authenticated and holds PERM_invoices.approve?}
    C -- No --> D[401/redirect or 403; no DB write]
    C -- Yes --> E[Controller receives OidcUser]
    E --> F{ID token has valid tenant_id and email_verified?}
    F -- No --> G[403; no DB write]
    F -- Yes --> H{tenant_id matches tenant in URL?}
    H -- No --> I[404 or 403; no DB write]
    H -- Yes --> J[Service finds invoice by ID + tenant]
    J --> K{Invoice belongs to tenant and is DRAFT?}
    K -- No --> L[404 or 409; no new outbox]
    K -- Yes --> M[Transaction: approve + outbox]
    M --> N[200 + verify data post-commit]
```

## 2. Which Authentication and Principal Types to Use

After successful OIDC Login, Spring Security normally creates an `OAuth2AuthenticationToken` holding an `OidcUser` principal, such as `DefaultOidcUser`. This differs from a Resource Server accepting Bearer JWTs.

| Authentication Path | Typical Authentication | Typical Principal | Matching Test Helper |
| --- | --- | --- | --- |
| OIDC Login, session-backed web app | `OAuth2AuthenticationToken` | `OidcUser` | MockMvc `oidcLogin()`; WebFlux `mockOidcLogin()` |
| Standard OAuth2 Login, non-OIDC | `OAuth2AuthenticationToken` | `OAuth2User` | `oauth2Login()` / `mockOAuth2Login()` |
| API accepting Bearer JWT | `JwtAuthenticationToken` | `Jwt` | `jwt()` / `mockJwt()` |
| API accepting opaque bearer token | `BearerTokenAuthentication` | `OAuth2AuthenticatedPrincipal` | `opaqueToken()` / `mockOpaqueToken()` |
| Form/Basic username-password | `UsernamePasswordAuthenticationToken` | Usually `UserDetails` | `@WithMockUser` / `user(...)` / `mockUser()` |

Our sample application code expects `OidcUser.getIdToken()`. `@WithMockUser` creates only a plain username principal; `jwt()` creates a **resource server** `Jwt`, not an OIDC Login session. A test returning `200` by mocking authority with the wrong helper can hide a `ClassCastException` or `null` when the controller reads real claims.

### Three Data Groups on an OIDC Principal

| Group | Typical API | Used For |
| --- | --- | --- |
| ID token | `oidcUser.getIdToken()`, `getSubject()`, `getClaim("tenant_id")` | Identity and claims inside the ID token |
| UserInfo | `oidcUser.getUserInfo()` | Additional attributes if client/provider uses UserInfo |
| Authorities | `authentication.getAuthorities()` or `oidcUser.getAuthorities()` | `hasAuthority`, `hasRole`, method security rules |

`OidcUser.getClaims()` may expose merged claims from both the ID token and UserInfo depending on implementation. For sensitive claims used in authorization, **explicitly specify the trusted source**: our example deliberately reads `tenant_id` and `email_verified` **directly from the ID token**. Never rely implicitly on override precedence when the same claim name appears in both ID token and UserInfo. If your IdP contract treats UserInfo as primary, update the policy/adapter and add matching tests.

## 3. Creating an OIDC Fixture Principal with `oidcLogin()`

With MockMvc and Spring Security Test, `oidcLogin()` supplies an authenticated OIDC principal to the request:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;

RequestPostProcessor approverFromTenantA() {
    return oidcLogin()
        .idToken(token -> token
            .claim("sub", "fixture-oidc-sub-101")
            .claim("iss", "https://idp.test.invalid")
            .claim("tenant_id", "tenant-a")
            .claim("email_verified", true))
        .authorities(new SimpleGrantedAuthority(
            "PERM_invoices.approve"));
}
```

In this example, `idToken(...)` sets **mock principal content**, while `authorities(...)` supplies permissions directly. This test **does not prove** that a `GrantedAuthoritiesMapper` or custom `OidcUserService` actually translated group/role claims into `PERM_invoices.approve`. Test that mapping step separately whenever application permissions derive from claims.

In OIDC ID tokens, `sub` identifies the subject and `iss` the issuer. Even though the fixture sets `iss`, the helper **does not verify a trusted issuer**. `.test.invalid` URLs are synthetic placeholders, not network endpoints. Never use email as a unique identity key unless the contract guarantees uniqueness; across multiple issuers/tenants, business identity usually requires pairing issuer and subject.

### Varying One Claim Independently per Test Case

To build negative cases without duplicating boilerplate:

```java
RequestPostProcessor oidcPrincipal(
        Object tenantValue, Object verifiedValue, String authority) {
    return oidcLogin()
        .idToken(token -> {
            token.claim("sub", "fixture-oidc-sub-101");
            token.claim("iss", "https://idp.test.invalid");
            if (tenantValue != null) {
                token.claim("tenant_id", tenantValue);
            }
            if (verifiedValue != null) {
                token.claim("email_verified", verifiedValue);
            }
        })
        .authorities(new SimpleGrantedAuthority(authority));
}
```

Here `null` means **omit the claim from the fixture**, while values like `42` or the string `"true"` test **wrong claim type** failures. Never use `@WithMockUser` for OIDC cases because it carries no `OidcIdToken`.

## 4. HTTP Policy and CSRF Requirements of OIDC Login

A Servlet OIDC Login application typically relies on **sessions/cookies**, so state-changing actions must remain CSRF-protected. The test suite must never disable CSRF merely to make POSTs succeed.

```java
@Configuration
@EnableWebSecurity
class InvoiceWebSecurityConfig {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.POST,
                    "/api/tenants/*/invoices/*/approve")
                    .hasAuthority("PERM_invoices.approve")
                .requestMatchers("/login/**", "/oauth2/**", "/error")
                    .permitAll()
                .anyRequest().authenticated())
            .oauth2Login(Customizer.withDefaults())
            .exceptionHandling(ex -> ex.defaultAuthenticationEntryPointFor(
                new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED),
                request -> request.getRequestURI().startsWith("/api/")))
            .build();
    }
}
```

This is an **illustrative configuration** for Spring Security Servlet returning HTTP 401 for anonymous API calls while UI pages can still use OAuth2 Login redirects. The test context also needs a `ClientRegistrationRepository` holding a **mock OIDC client registration** or equivalent test configuration so `oauth2Login()` initializes; never point mock-principal authorization tests at a production IdP. Depending on Spring Security version and entry-point ordering, check which entry point is actually selected; if your system redirects API calls, align anonymous assertions with that contract.

**CSRF:** In the POST tests below, append `.with(csrf())` after `.with(oidcLogin(...))` when exercising authorization and business logic. Without a CSRF token, Spring Security may return **403 before evaluating claims or authorities**; a test reporting 403 for missing role while also missing CSRF produces misleading evidence. To prove a role/claim rule, satisfy all other filter conditions outside the target under test.

## 5. Controller Reading Claims with Explicit Type Checks

Endpoints should not blindly cast claims without an explicit type contract. Example:

```java
record InvoiceView(Long id, String tenantId, String status) {}

@RestController
class InvoiceApprovalController {

    private final InvoiceApprovalService approvals;

    InvoiceApprovalController(InvoiceApprovalService approvals) {
        this.approvals = approvals;
    }

    @PostMapping("/api/tenants/{tenantId}/invoices/{invoiceId}/approve")
    InvoiceView approve(
            @PathVariable String tenantId,
            @PathVariable Long invoiceId,
            @AuthenticationPrincipal(errorOnInvalidType = true)
            OidcUser oidcUser) {

        if (oidcUser == null || oidcUser.getIdToken() == null) {
            throw new ResponseStatusException(
                HttpStatus.UNAUTHORIZED, "Missing OIDC principal");
        }

        Object rawTenant = oidcUser.getIdToken().getClaim("tenant_id");
        if (!(rawTenant instanceof String tokenTenant)
                || tokenTenant.isBlank()) {
            throw new ResponseStatusException(
                HttpStatus.FORBIDDEN, "Invalid tenant claim");
        }

        Object rawVerified =
            oidcUser.getIdToken().getClaim("email_verified");
        if (!Boolean.TRUE.equals(rawVerified)) {
            throw new ResponseStatusException(
                HttpStatus.FORBIDDEN, "Email not verified");
        }

        if (!tenantId.equals(tokenTenant)) {
            // Do not disclose details of other tenants' resources.
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Invoice not found");
        }

        return approvals.approve(invoiceId, tokenTenant,
            oidcUser.getSubject());
    }
}
```

`@AuthenticationPrincipal(errorOnInvalidType = true)` exposes **principal type mismatches** in tests. If `@WithMockUser` were used instead of `oidcLogin()`, the resolver would flag the type error; never "fix" that by turning off `errorOnInvalidType` or dropping validation. Initial authentication remains guarded by the Spring Security filter chain; the `null` check adds defense in depth if the controller is ever called outside the proper filter path.

**Do not substitute `email_verified` for an authority.** Even an email-verified user must still hold `PERM_invoices.approve` and belong to the right tenant. If sensitive authorization rules live in service/method security instead of the controller, tests must run through the **real bean/proxy** to prove the policy works.

## 6. Service Guarding Objects and Writing Side Effects in a Transaction

For integrated verification, use a real test data store rather than only mocking repositories and counting calls. Minimal entities and repositories:

```java
@Entity
class Invoice {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private String tenantId;
    private String status;

    protected Invoice() {}

    Invoice(String tenantId) {
        this.tenantId = tenantId;
        this.status = "DRAFT";
    }

    Long getId() { return id; }
    String getTenantId() { return tenantId; }
    String getStatus() { return status; }
    void markApproved() { status = "APPROVED"; }
}

@Entity
class InvoiceApprovalEvent {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private Long invoiceId;
    private String approverSubject;

    protected InvoiceApprovalEvent() {}

    InvoiceApprovalEvent(Long invoiceId, String subject) {
        this.invoiceId = invoiceId;
        this.approverSubject = subject;
    }
}

interface InvoiceRepository extends JpaRepository<Invoice, Long> {
    Optional<Invoice> findByIdAndTenantId(Long id, String tenantId);
}

interface InvoiceApprovalEventRepository
        extends JpaRepository<InvoiceApprovalEvent, Long> {
    long countByInvoiceId(Long invoiceId);
}
```

The service must be a Spring bean so `@Transactional` wraps the invoice update and outbox insert in one transaction:

```java
@Service
class InvoiceApprovalService {

    private final InvoiceRepository invoices;
    private final InvoiceApprovalEventRepository events;

    InvoiceApprovalService(InvoiceRepository invoices,
                           InvoiceApprovalEventRepository events) {
        this.invoices = invoices;
        this.events = events;
    }

    @Transactional
    public InvoiceView approve(
            Long invoiceId, String tenantId, String subject) {
        Invoice invoice = invoices.findByIdAndTenantId(
                invoiceId, tenantId)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Invoice not found"));

        if (!"DRAFT".equals(invoice.getStatus())) {
            throw new ResponseStatusException(
                HttpStatus.CONFLICT, "Invoice already processed");
        }

        invoice.markApproved();
        events.save(new InvoiceApprovalEvent(invoiceId, subject));
        return new InvoiceView(invoice.getId(),
            invoice.getTenantId(), invoice.getStatus());
    }
}
```

Filtering via `findByIdAndTenantId(...)` provides a separate layer of defense alongside controller claim/URL matching. Even if a caller knows another tenant's invoice ID, the query refuses access. When the transaction commits, JPA dirty checking updates the invoice and persists the event. Tests must re-read the database **after the request**, not just assert 200 or `verify(repository).save(...)`.

In real products, tenant constraints may require current membership, object-level permissions, or a policy engine. A `tenant_id` in an ID token can be **stale** if a user recently lost access; depending on risk, verify current membership server-side as well. Never treat a custom claim as a replacement for all access control.

## 7. Setting Up Servlet Integration Tests with an OIDC Principal

Use `@SpringBootTest` and `@AutoConfigureMockMvc` to load the security filter chain, controller, service, repositories, and test database:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OidcInvoiceIntegrationTest {

    @Autowired MockMvc mvc;
    @Autowired InvoiceRepository invoices;
    @Autowired InvoiceApprovalEventRepository events;

    private Invoice tenantAInvoice;
    private Invoice tenantBInvoice;

    @BeforeEach
    void seed() {
        events.deleteAll();
        invoices.deleteAll();
        tenantAInvoice = invoices.saveAndFlush(new Invoice("tenant-a"));
        tenantBInvoice = invoices.saveAndFlush(new Invoice("tenant-b"));
    }

    @AfterEach
    void clean() {
        events.deleteAll();
        invoices.deleteAll();
    }

    private void assertNoApproval() {
        assertEquals("DRAFT", invoices.findById(
            tenantAInvoice.getId()).orElseThrow().getStatus());
        assertEquals("DRAFT", invoices.findById(
            tenantBInvoice.getId()).orElseThrow().getStatus());
        assertEquals(0L, events.count());
    }
}
```

The tests below live **inside this test class**, using `oidcPrincipal(...)` from section 3. The database can be H2 when SQL behavior is engine-independent, or Testcontainers matching the production database engine to verify transactions/constraints; you also need schema/migrations and a **test-profile** OIDC `ClientRegistrationRepository`. Avoid putting `@Transactional` on the entire test class when proving requests committed: with synchronous MockMvc, the test thread's transaction can let you read **uncommitted** changes. Seeding, cleanup, and post-request reads should run in independent transactions.

These tests wipe all rows in the schema, so they are suitable only for a **dedicated, unshared database with no parallel execution on the same schema**. In parallel CI, use isolated schemas/databases or clean up by per-test fixture IDs. Never point tests like this at staging or production.

## 8. Happy Path: Valid Principal, Claims, Authority, CSRF, and Data

```java
@Test
void verifiedApproverFromSameTenantCanApprove() throws Exception {
    mvc.perform(post(
            "/api/tenants/{tenantId}/invoices/{invoiceId}/approve",
            "tenant-a", tenantAInvoice.getId())
            .with(oidcPrincipal(
                "tenant-a", Boolean.TRUE, "PERM_invoices.approve"))
            .with(csrf()))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(tenantAInvoice.getId()))
        .andExpect(jsonPath("$.tenantId").value("tenant-a"))
        .andExpect(jsonPath("$.status").value("APPROVED"));

    assertEquals("APPROVED", invoices.findById(
        tenantAInvoice.getId()).orElseThrow().getStatus());
    assertEquals("DRAFT", invoices.findById(
        tenantBInvoice.getId()).orElseThrow().getStatus());
    assertEquals(1L, events.countByInvoiceId(
        tenantAInvoice.getId()));
    assertEquals(0L, events.countByInvoiceId(
        tenantBInvoice.getId()));
}
```

This outcome provides multi-layer evidence: the security filter accepts the authorized principal and valid CSRF; the controller receives `OidcUser` and inspects claims; the service queries only the matching tenant's invoice; and the transaction updates the exact row while creating one outbox event. **A lone `200` assertion proves none of these**.

In real tests, also query `approverSubject` on the event and assert it equals the mock `sub` to ensure audit records store the stable subject rather than display name or email. Never dump raw ID tokens or sensitive UserInfo into events just for diagnostics.

## 9. Negative Cases: Varying Exactly One Condition at a Time

### 9.1. Authenticated Principal Lacking Authority

```java
@Test
void verifiedUserWithoutApproveAuthorityIsForbidden()
        throws Exception {
    mvc.perform(post(
            "/api/tenants/{tenantId}/invoices/{invoiceId}/approve",
            "tenant-a", tenantAInvoice.getId())
            .with(oidcPrincipal(
                "tenant-a", Boolean.TRUE, "PERM_invoices.read"))
            .with(csrf()))
        .andExpect(status().isForbidden());

    assertNoApproval();
}
```

This is an **authorization** 403, not CSRF, because the test supplied a valid CSRF token. This test must fail if `hasAuthority("PERM_invoices.approve")` is accidentally changed to `permitAll()` without an equivalent policy elsewhere.

### 9.2. Missing or Wrong-Typed Tenant Claim

```java
@Test
void missingTenantClaimCannotApprove() throws Exception {
    mvc.perform(post(
            "/api/tenants/{tenantId}/invoices/{invoiceId}/approve",
            "tenant-a", tenantAInvoice.getId())
            .with(oidcPrincipal(
                null, Boolean.TRUE, "PERM_invoices.approve"))
            .with(csrf()))
        .andExpect(status().isForbidden());

    assertNoApproval();
}

@Test
void numericTenantClaimCannotApprove() throws Exception {
    mvc.perform(post(
            "/api/tenants/{tenantId}/invoices/{invoiceId}/approve",
            "tenant-a", tenantAInvoice.getId())
            .with(oidcPrincipal(
                42, Boolean.TRUE, "PERM_invoices.approve"))
            .with(csrf()))
        .andExpect(status().isForbidden());

    assertNoApproval();
}
```

If the controller wrote `(String) user.getIdToken().getClaim("tenant_id")` without type checking, the integer case would throw `ClassCastException` and return HTTP 500. The tests above enforce **controlled rejection** under the 403 contract.

### 9.3. Unverified Email, Missing Claim, or Wrong Type

```java
@ParameterizedTest
@ValueSource(strings = {"unverified", "missing", "wrong-type"})
void invalidEmailVerificationIsForbidden(String caseName)
        throws Exception {
    Object verified = switch (caseName) {
        case "unverified" -> Boolean.FALSE;
        case "missing" -> null;
        case "wrong-type" -> "true";
        default -> throw new IllegalArgumentException(caseName);
    };

    mvc.perform(post(
            "/api/tenants/{tenantId}/invoices/{invoiceId}/approve",
            "tenant-a", tenantAInvoice.getId())
            .with(oidcPrincipal(
                "tenant-a", verified, "PERM_invoices.approve"))
            .with(csrf()))
        .andExpect(status().isForbidden());

    assertNoApproval();
}
```

Do not coerce `"true"` strings into booleans merely because they look alike, unless an **identity contract explicitly defines that coercion** and controls the source. OIDC `email_verified` in this policy must be an actual boolean.

### 9.4. Tenant A Principal Attempting to Read/Approve Tenant B's Invoice

```java
@Test
void sameClaimAndPathButForeignInvoiceIsNotFound()
        throws Exception {
    mvc.perform(post(
            "/api/tenants/{tenantId}/invoices/{invoiceId}/approve",
            "tenant-a", tenantBInvoice.getId())
            .with(oidcPrincipal(
                "tenant-a", Boolean.TRUE, "PERM_invoices.approve"))
            .with(csrf()))
        .andExpect(status().isNotFound());

    assertNoApproval();
}

@Test
void pathTenantDifferentFromIdTokenTenantIsRejected()
        throws Exception {
    mvc.perform(post(
            "/api/tenants/{tenantId}/invoices/{invoiceId}/approve",
            "tenant-b", tenantBInvoice.getId())
            .with(oidcPrincipal(
                "tenant-a", Boolean.TRUE, "PERM_invoices.approve"))
            .with(csrf()))
        .andExpect(status().isNotFound());

    assertNoApproval();
}
```

These two tests catch **two distinct flaws**: (1) tenant claim matches the URL yet the invoice ID belongs to another tenant; (2) tenant claim mismatches the URL tenant. Status 404 follows the illustrative resource-hiding policy; projects may choose 403 if their contract specifies it, yet must never approve another tenant's invoice.

### 9.5. Missing CSRF and Anonymous Requests

```java
@Test
void authenticatedRequestWithoutCsrfIsForbidden()
        throws Exception {
    mvc.perform(post(
            "/api/tenants/{tenantId}/invoices/{invoiceId}/approve",
            "tenant-a", tenantAInvoice.getId())
            .with(oidcPrincipal(
                "tenant-a", Boolean.TRUE, "PERM_invoices.approve")))
        .andExpect(status().isForbidden());

    assertNoApproval();
}

@Test
void anonymousWithCsrfStillCannotApprove() throws Exception {
    mvc.perform(post(
            "/api/tenants/{tenantId}/invoices/{invoiceId}/approve",
            "tenant-a", tenantAInvoice.getId())
            .with(csrf()))
        .andExpect(status().isUnauthorized());

    assertNoApproval();
}
```

Anonymous returning 401 assumes the API authentication entry point configured in section 4. If the app uses an OIDC login redirect for anonymous APIs, assert 302/redirect per contract. Having a **CSRF token does not mean logged in**; conversely, an OIDC-authenticated user still needs a CSRF token in session/cookie setups.

## 10. Repeated Calls and Preventing Duplicate Events

After a successful approval, a second valid request must not emit another `APPROVED` event for the same invoice if business rules allow only one processing:

```java
@Test
void repeatApprovalDoesNotDuplicateEvent() throws Exception {
    String url =
        "/api/tenants/tenant-a/invoices/"
            + tenantAInvoice.getId() + "/approve";

    mvc.perform(post(url)
            .with(approverFromTenantA())
            .with(csrf()))
        .andExpect(status().isOk());

    mvc.perform(post(url)
            .with(approverFromTenantA())
            .with(csrf()))
        .andExpect(status().isConflict());

    assertEquals("APPROVED", invoices.findById(
        tenantAInvoice.getId()).orElseThrow().getStatus());
    assertEquals(1L, events.countByInvoiceId(
        tenantAInvoice.getId()));
}
```

Here the contract returns 409 on the second call. If an API defines repeat calls as idempotent returning 200/204, still verify no duplicate event is persisted. Under concurrent requests, Java-only status checks can suffer race conditions; use locking/`@Version`/unique constraints or proper transaction isolation, and write dedicated concurrency tests.

## 11. ID Token and UserInfo: Verifying the Trusted Claim Source

An `OidcUser` may or may not include UserInfo. Do not assume UserInfo is always populated. To illustrate data sources, consider a profile display endpoint:

```java
@GetMapping("/ui/profile")
Map<String, String> profile(
        @AuthenticationPrincipal OidcUser oidcUser) {
    OidcUserInfo userInfo = oidcUser.getUserInfo();
    String displayName = userInfo != null
        ? userInfo.getPreferredUsername()
        : null;
    return Map.of(
        "subject", oidcUser.getSubject(),
        "displayName",
        displayName != null ? displayName : oidcUser.getSubject());
}
```

Test with UserInfo:

```java
mvc.perform(get("/ui/profile")
        .with(oidcLogin()
            .idToken(token -> token.claim("sub", "fixture-sub-10"))
            .userInfoToken(info -> info.claim(
                "preferred_username", "fixture-reader"))))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.displayName").value("fixture-reader"));
```

Add a test with only an ID token and no UserInfo to verify the fallback. Authorization in the invoice controller still reads `tenant_id` **from the ID token**; thus, adding `tenant_id` only in UserInfo without the ID token claim **must be rejected** under the current policy. This guards against accidental changes to the trusted claim source.

If a real Identity Provider supplies `tenant_id` solely via UserInfo, define a clear contract for the trusted source, mapping, and refresh behavior; then rewrite tests to match the **official design** rather than stuffing claims into every fixture just to make tests pass.

## 12. Authorities Do Not Self-Generate Correctly Just Because Claims Exist

In real OIDC Login, authorities may be derived or mapped by `OidcUserService`, `GrantedAuthoritiesMapper`, group/realm role mappings, or an application permission service. Example contract:

```json
{
  "sub": "fixture-oidc-sub-101",
  "tenant_id": "tenant-a",
  "email_verified": true,
  "groups": ["invoice-approvers"]
}
```

Suppose the app maps `invoice-approvers` to `PERM_invoices.approve`. A test using `oidcLogin().authorities(PERM_invoices.approve)` **bypasses this transformation**. Layer tests cleanly:

| Goal | How to Test |
| --- | --- |
| Do URL rules block users lacking `PERM_invoices.approve`? | `oidcLogin().authorities(...)` with and without permission |
| Does controller/service check `tenant_id` and `email_verified`? | `oidcLogin().idToken(...)` with valid/invalid claims |
| Does the mapper convert `groups` into authorities properly? | Unit/integration test of the **real mapper**, passing `OidcUserAuthority`/claim fixtures per production API |
| Does Spring Security apply the mapper in real OIDC Login? | OIDC Provider stub + authorization code callback + session test |
| Does the JWT ID token have valid issuer/audience/signature? | Provider stub signing ID tokens with test keys + real decoder/validators |

Specifically, OIDC login **is not** a Resource Server JWT flow. `jwt()`/`mockJwt()` for Bearer JWT APIs do not prove `OidcUserService` or `GrantedAuthoritiesMapper` works during OAuth2 Login.

## 13. Reactive/WebTestClient with `mockOidcLogin()`

In **WebFlux**, Spring Security uses `SecurityWebFilterChain` and the matching `OidcUser` principal, while handlers return `Mono` or `Flux`. To test an authenticated state:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOidcLogin;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

webTestClient.mutateWith(mockOidcLogin()
        .idToken(token -> token
            .claim("sub", "fixture-reactive-oidc")
            .claim("tenant_id", "tenant-a")
            .claim("email_verified", true))
        .authorities(new SimpleGrantedAuthority(
            "PERM_invoices.approve")))
    .mutateWith(csrf())
    .post()
    .uri("/api/tenants/tenant-a/invoices/42/approve")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.status").isEqualTo("APPROVED");
```

This snippet is a **Reactive test skeleton**: it requires a real WebFlux app with an endpoint returning `Mono<InvoiceView>`, `ReactiveInvoiceApprovalService`, an OIDC Login security chain, and a database fixture with unapproved invoice `42`. Never run Servlet controllers or blocking JPA directly on the WebFlux event loop.

The reactive controller/service can validate claims before calling the repository:

```java
@PostMapping("/api/tenants/{tenantId}/invoices/{invoiceId}/approve")
Mono<InvoiceView> approve(
        @PathVariable String tenantId,
        @PathVariable String invoiceId,
        @AuthenticationPrincipal(errorOnInvalidType = true)
        OidcUser oidcUser) {

    Object tenant = oidcUser.getIdToken().getClaim("tenant_id");
    Object verified = oidcUser.getIdToken().getClaim("email_verified");
    if (!(tenant instanceof String allowedTenant)
            || allowedTenant.isBlank()
            || !Boolean.TRUE.equals(verified)) {
        return Mono.error(new ResponseStatusException(
            HttpStatus.FORBIDDEN));
    }
    if (!tenantId.equals(allowedTenant)) {
        return Mono.error(new ResponseStatusException(
            HttpStatus.NOT_FOUND));
    }
    return approvals.approve(invoiceId, allowedTenant,
        oidcUser.getSubject());
}
```

Here `approvals` is a reactive service/repository abstraction using an appropriate transactional pipeline (such as `TransactionalOperator` or reactive `@Transactional`) to persist the invoice and outbox in one transaction. HTTP tests should verify repositories using `StepVerifier`:

```java
StepVerifier.create(reactiveInvoices.findById(invoiceId))
    .assertNext(invoice ->
        assertEquals("APPROVED", invoice.getStatus()))
    .verifyComplete();

StepVerifier.create(reactiveEvents.countByInvoiceId(invoiceId))
    .expectNext(1L)
    .verifyComplete();
```

Rejected requests need matching tests: missing authority (403), missing `tenant_id` (403), `email_verified=false` (403), wrong tenant (403/404 per contract), missing CSRF (403), and anonymous (401/redirect per entry point). **Read data back via subscribed publishers**, not merely creating a `Mono` and calling `assertNotNull`.

When constructing `WebTestClient` manually from an application context, use:

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();
```

With `bindToServer()` targeting a live server, `mockOidcLogin()` **does not transmit principals over a socket**. Perform login against a provider stub, retain cookies/session/CSRF properly, and send real HTTP requests. A bare `bindToController(...)` test cannot prove `SecurityWebFilterChain` is enforced.

## 14. Testing Method Security, SecurityContext, and Authenticated Principals

Policies are sometimes also declared on services alongside URL rules. Example bean with a dedicated guarded method:

```java
@Service
class ApprovalPermissionProbe {
    @PreAuthorize("hasAuthority('PERM_invoices.approve')")
    public boolean canApprove() {
        return true;
    }
}
```

Enable `@EnableMethodSecurity` on Servlet or `@EnableReactiveMethodSecurity` on Reactive. Services must be **Spring beans invoked through proxies**; instances created with `new` or self-invocations `this.method()` can bypass the method interceptor. Tests must verify a same-tenant principal lacking the authority cannot invoke the guarded method. If the project places `@PreAuthorize` on `InvoiceApprovalService.approve(...)` from section 6, keep the real service bean instead of mocking the guarded method. Also, when both URL and method rules check the same authority, removing one rule alone can still be caught by the remaining rule; design mutation checks to distinguish each layer rather than assuming a single 403 proves both rules.

In Servlet, `SecurityContextHolder` binds to the handling thread; inside a controller, you can inspect `Authentication` for type safety:

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();
if (authentication == null
        || !(authentication.getPrincipal() instanceof OidcUser)) {
    throw new IllegalStateException("Expected OIDC principal");
}
```

This illustrates **observing context inside a request**, not inspecting `SecurityContextHolder` on the JUnit thread after filters have cleared it. In Reactive, the principal lives in the **Reactor Context** and is observed via `ReactiveSecurityContextHolder.getContext()`:

```java
Mono<String> currentOidcSubject() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getPrincipal)
        .cast(OidcUser.class)
        .map(OidcUser::getSubject);
}
```

When testing Reactive services directly, subscribe with `StepVerifier` and attach the right `Authentication` type to the publisher. Never infer Reactor context from a thread-local outside the subscription. If a service reads claims from `OidcUser`, `@WithMockUser` causes a type mismatch even when usernames and roles match.

## 15. Proving Suite Strength with Controlled Mutations

Once the suite is green, try breaking one condition **on a scratch branch only** and verify the matching test turns red:

| Experimental Change | Which Test Must Catch It? |
| --- | --- |
| Remove `hasAuthority("PERM_invoices.approve")` from HTTP security chain | Missing-authority test must fail |
| Remove `email_verified` check | False/missing/wrong-type tests must fail |
| Read `tenant_id` from request body/URL instead of ID token | Wrong-tenant test must fail |
| Replace `findByIdAndTenantId` with `findById` | Foreign-tenant invoice ID test must fail |
| Move outbox event write outside transaction | Rollback/side-effect test must catch mid-flow failures |
| Drop CSRF requirement for cookie/session POST | Missing-CSRF POST test must fail |
| Swap `OidcUser` for `UserDetails` while asserting username | OIDC claim principal test must fail |
| Drop signature/nonce verification in real login flow | **Dedicated provider-stub test** must fail; `oidcLogin()` will not catch it |

Never commit intentional security regressions. The value of mutation checks is proving **assertions target the actual rule** rather than passing coincidentally due to another filter (especially CSRF 403 before authorization).

## 16. Distinguishing Mock OIDC Principal Tests from Real Login Flow Tests

`oidcLogin()` and `mockOidcLogin()` are ideal for verifying:

- Whether controllers receive `OidcUser` and read ID token/UserInfo properly.
- Whether tenant, email verification, ownership, and group/authority policies apply correctly post-authentication.
- CSRF, HTTP 401/403/404/200, and DB side effects of the endpoint.

They **do not** verify:

- Authorization endpoint redirects, `state`, PKCE, callbacks, and authorization code exchange.
- Whether `nonce` in the ID token matches the login session.
- ID token JWS signature, issuer `iss`, audience `aud`, expiration `exp`, or JWKS rotation.
- Real UserInfo HTTP responses, access/refresh tokens, and login-created sessions.
- Real claim-to-authority mapping inside providers/services if tests inject authorities via `.authorities(...)`.

To test those steps, spin up a **local OIDC provider stub** exposing issuer, authorization endpoint, token endpoint, and JWKS using test keys; run real login redirects/callbacks per configuration while retaining session and CSRF tokens in the test client. Write positive/negative cases for `state`, `nonce`, `iss`, `aud`, signatures, missing claims, and mappers. Never use production IdPs or real users in CI integration suites.

For `tenant_id`, ensure the identity provider policy **actually issues and validates** that claim in the source trusted by the app, rather than relying on test fixtures accepting arbitrary key/value pairs. When tenant membership changes rapidly, also test revocation/refresh or server-side membership checks per business requirements.

## 17. Recommended Integrated Test Matrix

| Scenario | Fixture / Test Path | HTTP per Sample Contract | Data |
| --- | --- | --- | --- |
| Valid OIDC principal, role, CSRF, and tenant | `oidcLogin().idToken(...).authorities(...)` | 200 | Invoice A `APPROVED`, one event |
| Missing approve permission | Valid OIDC claims, different authority | 403 | Unchanged |
| Missing `tenant_id` | OIDC principal without tenant claim | 403 | Unchanged |
| Wrong-typed `tenant_id` | Claim is number/object | 403 | Unchanged |
| `email_verified=false` | Boolean false claim | 403 | Unchanged |
| Missing `email_verified` or `"true"` string | Missing/wrong-typed claim | 403 | Unchanged |
| Claim tenant mismatches path tenant | Tenant A principal, tenant B URL | 404 | Unchanged |
| Guessed invoice ID from another tenant | Tenant A URL/claim, invoice B ID | 404 | Unchanged |
| Missing CSRF | Valid OIDC principal, no CSRF on POST | 403 | Unchanged |
| Anonymous with CSRF | No OIDC principal attached | 401 or redirect per entry point | Unchanged |
| Re-approving same invoice | Two valid requests | 200 then 409 per contract | One event |
| With/without UserInfo | `userInfoToken(...)` vs. ID token only | Displays per fallback | Never grant privilege from UserInfo alone |
| Reactive claims/authorities | `mockOidcLogin()` + `csrf()` | 200/403/404 | Verified via `StepVerifier` |
| Invalid OIDC `nonce`/signature/issuer | Provider stub + real callback | No authenticated session created | No action executed |

Status codes 401/403/404/409 and email verification policies represent our **sample contract**. When an application intentionally adopts other statuses, update tests to match; the invariant remains **zero unauthorized business mutations and zero cross-tenant data leakage**.

## 18. Hands-On Exercise: Building a Complete OIDC Claim-to-Business-Policy Suite

Build the invoice approval endpoint as shown above with a fixture OIDC Identity Provider, a security chain requiring `PERM_invoices.approve`, and an isolated test database containing invoices for two tenants.

1. **Define the contract:** list the sources of `sub`, `tenant_id`, `email_verified`, and the approve authority. Document which claims are custom and what happens when any claim is absent.
2. **Write the Servlet happy path:** populate the principal with `oidcLogin()`, add CSRF and authority. Assert HTTP 200, expected body, only the matching tenant's invoice changes status, and one outbox event is saved.
3. **Isolate denial causes:** keep CSRF valid while varying authority, tenant claim, and email verification one at a time; each must be rejected with zero database changes.
4. **Test resource ownership:** a tenant A principal targeting tenant B's invoice ID must be denied even when the URL says tenant A.
5. **Test CSRF and anonymous:** requests lacking CSRF must fail; anonymous requests with CSRF must still be denied.
6. **Verify principal types:** explain why `@WithMockUser`, `jwt()`, and `oauth2Login()` cannot replace `oidcLogin()` when code requires `OidcUser.getIdToken()`.
7. **Test UserInfo separately:** add display name or a trusted UserInfo claim per contract; verify fallback when UserInfo is absent.
8. **Test authority mappers:** if OIDC groups map to authorities, test the production mapper directly instead of relying solely on `.authorities(...)`.
9. **Repeat in Reactive:** use `mockOidcLogin()`, `WebTestClient`/`csrf()`, reactive repositories, and `StepVerifier` for side effects.
10. **Add real login tests:** have a provider stub sign ID tokens with test keys; test valid/invalid `state`, `nonce`, issuer/audience/signatures, and callbacks. Never use deployment tokens or secrets.
11. **Run mutations:** drop a claim check or tenant query filter on a test branch; at least one negative test must turn red.
12. **Wire into CI:** isolate per-test seed/cleanup, avoid production data, never log raw ID tokens, authorization codes, or session cookies; verify the whole suite including parallel execution.

### Completion Criteria

- Tests use the **exact `OidcUser` from OIDC Login** for code requiring ID tokens and UserInfo, never substituting plain username principals.
- Every required business claim is verified for **presence, type, and value**, including missing and wrong-type cases.
- Authority `PERM_invoices.approve` is tested independently of `tenant_id` and `email_verified` claims.
- Suite includes both allow and deny cases asserting **both HTTP responses and DB/outbox state**.
- CSRF is verified in the session-cookie context of OIDC Login; missing-permission tests are never masked by CSRF errors.
- Cross-tenant/IDOR protections are proven at both URL-claim comparison and tenant-scoped database queries.
- OIDC helpers are clearly separated from real signature/nonce/issuer/mapper tests, with dedicated provider-stub coverage where needed.
- Servlet and Reactive tests are isolated, rely on non-sensitive fixture data/credentials, and reproduce deterministically in CI.

## Takeaways

**A type-matching `OidcUser` alone is not enough; claims and authorities must serve the exact business rules.** In **SPRING_SECURITY_TESTING**, use `oidcLogin()` or `mockOidcLogin()` to verify post-authentication OIDC principals, explicitly define the trusted source of `tenant_id` and `email_verified`, test authorities independently of claims, and pair 200/401/403/404 assertions with side-effect checks. Never treat `@WithMockUser` or `jwt()` as an OIDC principal; never treat a mock ID token carrying `iss`/`sub` as proof of login callback or signature verification. Only when unauthorized, cross-tenant, and invalid-claim requests **are stopped before touching persistence** does the integrated suite truly guard the trust boundary between OIDC identity and business operations.
