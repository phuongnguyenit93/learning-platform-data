# Building a Matrix of Resources, Actions, Identities, and Permissions

> **Chapter:** Testing Strategies  
> **Module:** `SPRING_SECURITY_TESTING` — verifying authentication, authorization, and HTTP protection using `spring-security-test` for Servlet and Reactive applications. Examples use `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mock JWT/OAuth2/OIDC identities.

## 1. What Is a Security Matrix and What Problem Does It Solve?

In an application, a statement like “logged-in users can access it” is rarely enough to write security tests. **Which** user, **what** action, on **whose** resource, with **which** permission, and in **what** context are distinct questions.

A **security test matrix** is a table describing combinations of inputs and expected access decisions. Each row represents a reproducible test case.

```text
                     IDENTITY / PERMISSIONS
                     Anonymous   USER   REPORT_READ   ADMIN
RESOURCE    ACTION
/public      GET       ALLOW    ALLOW     ALLOW       ALLOW
/reports     GET       DENY     DENY      ALLOW       [per policy]
/orders/42   DELETE    DENY     [per owner/status/CSRF] ...
```

The sample table above is not detailed enough for `DELETE /orders/42` because the decision also depends on **owner**, **order status**, and **CSRF token**. A useful matrix turns these conditions into testable columns or variants rather than guessing them from a role.

The goal of this lesson is to help you:

- Identify the exact axes: **resource × action × identity × permission × context**.
- Distinguish role, authority, OAuth2 scope, and attributes like owner/tenant.
- Select allowed, denied, and boundary combinations without generating thousands of pointless tests.
- Translate matrix rows into test data and assertions for Servlet/Reactive.
- Verify rules at both the HTTP layer and the service layer, including **no data leakage** and **no side effects** when denied.

## 2. Five Axes That Form a Test Row

A matrix row typically answers five groups of questions:

| Axis | What Must Be Specified | Example |
|---|---|---|
| **Resource** | Path/API, object type, ID, owner, tenant | `/api/orders/42`, owner = `an`, tenant = `acme` |
| **Action** | HTTP method or business operation | `GET`, `POST`, `PATCH`, `DELETE`, `approveOrder` |
| **Identity** | Anonymous or authenticated, who the principal is, how authenticated | anonymous; `an` via session; partner with Bearer JWT |
| **Permission** | Role, authority, scope, and real mapping | `ROLE_ADMIN`, `ORDER_DELETE`, `SCOPE_partner.read` |
| **Context** | Owner, tenant, object status, CSRF, HTTP policy, timing | same tenant, `DRAFT` order, valid CSRF |

From there, define the **expected decision** and **assertions**:

```text
Case = (resource, action, identity, permissions, context)
     -> (decision, HTTP response, observable side effects)

Example:
("/api/orders/42", DELETE, "binh",
 ["ORDER_DELETE"], owner="an"; tenant="acme"; csrf=VALID)
 -> DENY, 403, order 42 remains unchanged
```

A resource is **the target object**, not merely a URL string. Two requests `GET /api/orders/42` and `GET /api/orders/43` can match the same route while hitting two resources with different owners. Testing only URL patterns easily misses unauthorized object access bugs (*Broken Object Level Authorization*, BOLA/IDOR).

Actions must also be explicit: a resource might allow `GET` while forbidding `DELETE`. Some systems expose business operations like `approveOrder` or `refundPayment` with separate permissions even on similar update endpoints.

### Precisely Distinguishing Four Identity-Related Concepts

**Authentication** tells whether a request represents a valid principal. **Authorization** decides what that principal may do.

Role, authority, and scope are related but not identical:

- `roles = "ADMIN"` in `@WithMockUser` typically grants authority `ROLE_ADMIN` to match `hasRole("ADMIN")`.
- `authorities = "REPORT_READ"` grants the exact string `REPORT_READ`, matching `hasAuthority("REPORT_READ")`.
- OAuth2 scope `partner.read` in a resource server is typically mapped to `SCOPE_partner.read`; applications can customize the converter.
- `ownerId`, `tenantId`, or order status are **object/context attributes**, and do not automatically appear as an authority.

The matrix must capture these differences. “Has ADMIN permission” is an imprecise description if the code checks `hasAuthority("ADMIN")` while the test supplies `ROLE_ADMIN`.

## 3. Building the Resource Catalog and Business Contract

Consider an order management application with three communication channels:

1. **Session- or cookie-based Web/API:** staff and customers access orders and reports; state-changing requests are subject to CSRF protection.
2. **Partner API using Bearer JWT:** partners read authorized data via an OAuth2 resource server.
3. **Public resources:** product catalog accessible to everyone.

Illustrative rules:

| Resource | Action | Allow Rule | Additional Conditions |
|---|---|---|---|
| `/public/catalog` | `GET` | Everyone | Do not disclose private data |
| `/api/me` | `GET` | Authenticated principal | Return only the principal's data |
| `/api/reports` | `GET` | Has `REPORT_READ` authority | Report data within granted scope |
| `/api/orders` | `POST` | Authenticated user | Valid CSRF for session/cookie; valid payload |
| `/api/orders/{id}` | `GET` | Order owner or `ROLE_ADMIN` | Order belongs to accessible tenant |
| `/api/orders/{id}` | `DELETE` | Order owner or `ROLE_ADMIN` | Valid CSRF; order in `DRAFT` status |
| `/partner/data` | `GET` | Valid JWT with scope `partner.read` | Data belongs only to granted partner/tenant |
| Other routes | Depends on action | Deny per default policy | Exceptions only when explicitly declared |

This is an **example contract**, not a universal default for every Spring Security project. In another system, admins might still be tenant-scoped, owners might not be allowed to delete, or the policy might return `404` instead of `403` to hide resource existence.

Establish clear HTTP assumptions up front:

- The example API branch returns **`401` when unauthenticated**, **`403` when authenticated without permission**, and `200`/`201`/`204` on success.
- Typical form-login apps may return **`302`** redirecting to the login page for anonymous users; in that case, update matrix expectations accordingly.
- For an operation permitted by authorization yet blocked by **business state** (`SETTLED`/`CLOSED`), pick e.g. `409 Conflict`; do not lump every business rule failure into `403`.
- For state-changing operations via session/cookie, CSRF is a precondition independent of permissions.
- `GET /partner/data` goes through a resource server with an appropriate JWT decoder and scope mapping; when using mock JWT helpers, we are testing authorization logic, not real token verification.

An accurate matrix starts from agreed business decisions. Without agreeing on “can an admin cross tenant boundaries?”, there is no solid basis to mark `ALLOW` or `DENY`.

## 4. Building the Identity Catalog and Sample Fixtures

To keep the test count meaningful, create **identities that differ at the exact points the policy distinguishes**:

| Code | Sample Identity | Authentication | Permissions / Attributes |
|---|---|---|---|
| `I0` | Anonymous guest | None | No authorities |
| `I1` | `an` — customer | Session | `ROLE_USER`; tenant `acme` |
| `I2` | `binh` — customer | Session | `ROLE_USER`; tenant `acme` |
| `I3` | `chi` — customer | Session | `ROLE_USER`; tenant `beta` |
| `I4` | `lan` — report staff | Session | `ROLE_USER`, `REPORT_READ`; tenant `acme` |
| `I5` | `admin` — administrator | Session | `ROLE_ADMIN`; tenant scope per chosen policy |
| `I6` | `partner-r` — partner | Bearer JWT | Scope `partner.read`, tenant `acme` |
| `I7` | `partner-w` — partner | Bearer JWT | Scope `partner.write`, **missing** `partner.read` |
| `I8` | Expired principal / invalid credentials | Bad credentials | Must not authenticate successfully |

Create sample resources with just enough variation:

| Sample Resource | Owner | Tenant | Status |
|---|---|---|---|
| Order `42` | `an` | `acme` | `DRAFT` |
| Order `43` | `binh` | `acme` | `DRAFT` |
| Order `44` | `an` | `acme` | `CLOSED` |
| Order `50` | `chi` | `beta` | `DRAFT` |

These records intentionally isolate two boundaries:

- **Ownership:** `an` and `binh` share a tenant, yet only one owns order `42`.
- **Tenant:** `an` and `chi` are in different tenants even though both have `ROLE_USER`.

If you only create two users in different tenants, a `403` test cannot tell whether the system blocked due to ownership or tenant. Create data pairs differing by **one key variable** so results are explainable.

In particular, tenant/owner in the matrix must reflect **a trusted data source**. Tests should probe cases where a user modifies `ownerId` or `tenantId` in the request; the system must not trust those fields to bypass permissions unless verified server-side.

## 5. A Sufficiently Detailed HTTP Test Matrix

Conventions:

- `ALLOW` = process request; `DENY` = deny access.
- `C+` = valid CSRF token; `C−` = missing or invalid token.
- `—` = condition irrelevant to this scenario.
- Symbols `I0`…`I8` and order IDs refer to the two tables above.
- All other inputs (payload, session, claims, profile) are valid, except the factor intentionally varied by that test row.

### 5.1. Public Access, Authentication, and Authority-Based Permissions

| ID | Resource + Action | Identity | Permissions / Context | Decision | Expected HTTP | Additional Assertions |
|---|---|---|---|---|---|---|
| `M01` | `GET /public/catalog` | `I0` | — | ALLOW | `200` | Public data only |
| `M02` | `GET /api/me` | `I0` | — | DENY | `401` | No account data |
| `M03` | `GET /api/me` | `I1` | `ROLE_USER` | ALLOW | `200` | Returns `an`'s data |
| `M04` | `GET /api/reports` | `I0` | — | DENY | `401` | No report leaked |
| `M05` | `GET /api/reports` | `I1` | Missing `REPORT_READ` | DENY | `403` | No report leaked |
| `M06` | `GET /api/reports` | `I4` | Has `REPORT_READ` | ALLOW | `200` | Report within allowed scope |
| `M07` | `POST /api/reports` | `I4` | C+ if API requires CSRF | DENY | `403` | Must not accidentally allow other methods |

`M07` assumes the application **denies undeclared methods via security policy** before controller handling. If the application lets the request pass security and the controller returns `405 Method Not Allowed`, the expectation should be recorded as `405`; that case cannot substitute for testing authorization on actually supported methods.

A critical case is `M05`: if the rule is mistakenly changed from `hasAuthority("REPORT_READ")` to `authenticated()`, `M06` may still pass, whereas `M05` must fail.

### 5.2. Permissions by Resource, Tenant, and Status

| ID | Resource + Action | Subject | Scenario | Decision | Expected HTTP | Additional Assertions |
|---|---|---|---|---|---|---|
| `M08` | `GET /api/orders/42` | `I1` = `an` | Order owner, same tenant | ALLOW | `200` | Exact data for order `42` |
| `M09` | `GET /api/orders/42` | `I2` = `binh` | Same tenant, different owner | DENY | `403` | No order data leaked |
| `M10` | `GET /api/orders/50` | `I1` = `an` | Different tenant, different owner | DENY | `403` | No data from tenant `beta` leaked |
| `M11` | `GET /api/orders/42` | `I5` = `admin` | Has `ROLE_ADMIN` | ALLOW | `200` | Exact data and admin scope |
| `M12` | `DELETE /api/orders/42` | `I2` = `binh` | Different owner; C+ | DENY | `403` | Order `42` still exists |
| `M13` | `DELETE /api/orders/42` | `I1` = `an` | Order owner, `DRAFT`; C+ | ALLOW | `204` | Order `42` is deleted |
| `M14` | `DELETE /api/orders/44` | `I1` = `an` | Order owner, but `CLOSED`; C+ | BUSINESS DENY | `409` | Order `44` unchanged |

`M14` proves business-state boundaries; `M12` proves authorization. Two different kinds of denial may need distinct mechanisms and HTTP status codes. If the project intentionally models status as part of the authorization policy, `M14` may use `403`, provided the design is consistent and tested as such.

`M11` assumes the admin role may access orders in an authorized tenant. To verify whether an admin can cross tenants, add a row with `I5` accessing order `50` with the expectation matching actual policy.

### 5.3. CSRF, Tokens, Scopes, and Real Authentication

| ID | Resource + Action | Identity | Condition | Decision | Expected HTTP | Additional Assertions |
|---|---|---|---|---|---|---|
| `M15` | `POST /api/orders` | `I1` | C−; valid payload | DENY | `403` | No order created |
| `M16` | `POST /api/orders` | `I1` | C+; valid payload | ALLOW | `201` | New order owner is `an` |
| `M17` | `GET /partner/data` | `I0` | No Bearer token | DENY | `401` | Appropriate challenge present |
| `M18` | `GET /partner/data` | `I7` | Only `partner.write` | DENY | `403` | No partner data leaked |
| `M19` | `GET /partner/data` | `I6` | `partner.read` and right tenant | ALLOW | `200` | Returns only `acme` data |
| `M20` | `GET /partner/data` | `I8` | Expired JWT / bad signature / wrong issuer | DENY | `401` | Decoder rejects token |
| `M21` | `GET /partner/data` | `I6` | Right scope, but requests `beta` data | DENY | `403` | Does not access another tenant |

**`M20` must be tested through a real decoder/validator.** Using `jwt()` or `mockJwt()` from `spring-security-test` simulates an already-accepted `Authentication` or JWT and does not verify signature, expiry, or issuer. Therefore, M20 cannot be satisfied by a test using only those helpers.

**`M15` and `M16` apply to the cookie/session branch with CSRF protection.** For a pure Bearer-token resource server sent explicitly via the `Authorization` header, CSRF requirements depend on how the application uses credentials and configures security; do not automatically apply session rules to every API.

## 6. From a Full Matrix to a Lean, Effective Test Suite

With 8 principals × 5 resources × 4 HTTP methods × 3 statuses × 2 CSRF states, mechanical multiplication produces 960 combinations. Many are meaningless: public `GET` does not need CSRF, JWT scopes do not directly apply to a session-only controller, or an endpoint does not support `DELETE`.

Build the matrix in three steps:

1. **List real routes and rules:** resources, supported actions, authentication mechanisms, required permissions, and related data.
2. **Partition equivalence classes:** e.g., sufficient/missing permission; same/different owner; same/different tenant; valid/missing CSRF. If two principals trigger the exact same policy branch, pick one representative.
3. **Add high-risk boundaries:** path ID belonging to a different owner, same role in a different tenant, undeclared HTTP method, closed order state, wrong JWT issuer, spoofed claims.

For every rule to have strong evidence, include at least:

- One **allowed case** with all conditions valid.
- One **unauthenticated case** if the endpoint requires identity.
- One **authenticated-without-permission case**.
- One **resource-attribute-changed case** such as owner or tenant while keeping identity and permissions unchanged.
- One **invalid HTTP/context condition case**, such as missing CSRF on a write operation.
- One **denied case asserting no side effects** if the request mutates state.

You do not need to run every row at every test layer. For large combinations, apply **pairwise/covering array** techniques to shrink test count only after keeping critical cases; never let combinatorial reduction drop high-risk denial cases.

A coverage rule more useful than line coverage is: **If a matcher is changed from a narrow permission to `authenticated()`, which test turns red?** If there is no answer, negative coverage for overly broad access is missing.

## 7. Turning Each Row into a Test Specification

Each matrix row must fully describe inputs and evidence:

```text
CASE M12
  Resource:         order 42, owner=an, tenant=acme, status=DRAFT
  Action:           DELETE /api/orders/42
  Authentication:   session user=binh
  Authorities:      [ROLE_USER]
  Context:          binh.tenant=acme, CSRF=valid
  Expected:         HTTP 403
  Data assertion:   order 42 still exists, unchanged
  Control assertion: no order-deleted domain event emitted
```

Test names can directly reflect the policy:

```text
M12_otherOwnerCannotDeleteEvenWithValidCsrf
M13_ownerCanDeleteDraftOrderWithValidCsrf
M14_ownerCannotDeleteClosedOrder
M18_partnerWithoutReadScopeCannotRead
```

Why include “valid CSRF” in `M12`? Because if CSRF is missing, the filter may return `403` before the ownership rule is invoked. Then the test stays green even if the ownership rule is deleted. To prove authorization, keep **all other conditions valid** and vary only the permission factor under test.

For denial tests, assert more than just status. For instance:

- `M09`: check the body does not contain `an`'s shipping address or phone number.
- `M12`: confirm order `42` still exists, status field is unchanged, and no deletion event is emitted.
- `M21`: confirm no data from tenant `beta` is returned even when the token has a valid read scope.

## 8. Turning the Matrix into Servlet Tests with MockMvc

`MockMvc` turns matrix rows into Servlet requests. The example below assumes the app exposes `GET /api/reports` with a `SecurityFilterChain` requiring `REPORT_READ`, an API config returning `401` when unauthenticated, and a controller returning `200` when allowed.

To test the application's real filter chain, use `@SpringBootTest` + `@AutoConfigureMockMvc` (or `@WebMvcTest` + properly imported security configuration for slice testing).

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReportAccessMatrixTest {

    @Autowired MockMvc mvc;

    static Stream<Arguments> authenticatedCases() {
        return Stream.of(
            Arguments.of(
                "M05",
                "an",
                List.of("ROLE_USER"),
                403
            ),
            Arguments.of(
                "M06",
                "lan",
                List.of("ROLE_USER", "REPORT_READ"),
                200
            )
        );
    }

    @ParameterizedTest(name = "{0}: expected HTTP {3}")
    @MethodSource("authenticatedCases")
    void reportAccessFollowsAuthorityMatrix(
            String caseId,
            String username,
            List<String> authorityNames,
            int expectedStatus) throws Exception {

        GrantedAuthority[] granted = authorityNames.stream()
            .map(SimpleGrantedAuthority::new)
            .toArray(GrantedAuthority[]::new);

        mvc.perform(get("/api/reports")
                .with(user(username).authorities(granted)))
            .andExpect(status().is(expectedStatus));
    }

    @Test
    void m04_anonymousCannotReadReport() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isUnauthorized());
    }
}
```

Java `import` statements are omitted: `get()`, `user()`, and `status()` come from their respective test libraries; `Arguments`, `ParameterizedTest`, and `MethodSource` belong to JUnit Jupiter; `SimpleGrantedAuthority` and `GrantedAuthority` belong to Spring Security. `caseId` links failure reports back to the matrix row; in a real project, include the ID in the test display name or log output.

Building `GrantedAuthority[]` from exact strings avoids confusing roles with authorities. If code checks `hasRole("ADMIN")`, the corresponding row needs `ROLE_ADMIN`, not `ADMIN`.

**Sanity-checking test reliability:** if the real controller does not exist or returns `404`, `M06` must turn red. If `MockMvc` is configured with `addFilters = false`, `M05` cannot prove the filter chain. If a service is mocked in `@WebMvcTest`, do not conclude that real service permissions executed.

### Matrix Rows Testing CSRF for POST/DELETE

For the session branch with CSRF enabled, Servlet provides `csrf()` in `SecurityMockMvcRequestPostProcessors`:

```java
mvc.perform(post("/api/orders")
        .with(user("an").roles("USER"))
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"sku\":\"SKU-1\",\"quantity\":1}"))
    .andExpect(status().isForbidden());

mvc.perform(post("/api/orders")
        .with(user("an").roles("USER"))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"sku\":\"SKU-1\",\"quantity\":1}"))
    .andExpect(status().isCreated());
```

These examples assume a valid endpoint and payload, user permission to create orders, and CSRF enabled for this branch. To fully prove `M15`/`M16`, tests should check order count before/after, the new order's owner, or the repository as needed.

### Matrix Rows Testing Owner and Tenant

Test `M12` can follow the structure below. Record `42` with owner `an` and status `DRAFT` must be seeded in the fixture; the test inspects the created data accurately.

```java
@Test
void m12_otherOwnerCannotDeleteEvenWithValidCsrf() throws Exception {
    // Fixture: order 42 owner=an, tenant=acme, status=DRAFT.
    mvc.perform(delete("/api/orders/{id}", 42L)
            .with(user("binh").roles("USER"))
            .with(csrf()))
        .andExpect(status().isForbidden());

    assertThat(orderRepository.existsById(42L)).isTrue();
}
```

This is an **integration snippet**: `orderRepository` and the fixture must exist in the project; the snippet merely demonstrates request setup and assertions. Also verify key fields remain unchanged if the request could partially mutate data before denial. For tests wrapped in a transaction, watch flush/commit timing so DB assertions remain trustworthy.

**Do not** let the client send `ownerId = "an"` and use that field directly to pretend “is owner”. The request subject must come from a trusted `Authentication`; the real owner comes from the persisted resource.

## 9. Translating the Matrix to WebTestClient in Reactive

WebFlux applications use `SecurityWebFilterChain` and the Reactor security context. With `WebTestClient` bound to the application context, apply `springSecurity()` to add security test support:

```java
@SpringBootTest(properties = "spring.main.web-application-type=reactive")
class ReactiveReportMatrixTest {

    @Autowired ApplicationContext context;
    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void m05_missingReportAuthorityIsForbidden() {
        client.mutateWith(mockUser("an")
                .authorities(new SimpleGrantedAuthority("ROLE_USER")))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void m06_reportReaderIsAllowed() {
        client.mutateWith(mockUser("lan")
                .authorities(
                    new SimpleGrantedAuthority("REPORT_READ")))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isOk();
    }
}
```

`springSecurity()` and `mockUser()` here are APIs from `SecurityMockServerConfigurers` and `SecurityMockServerRequestPostProcessors`. To test CSRF requests in Reactive, use `mutateWith(csrf())`; to mock JWT, use `mutateWith(mockJwt())`.

The same matrix concept applies to both Servlet and Reactive, though request-building helpers differ. Verify that test code uses the right helper set for the stack and that the app loads the corresponding chain/filter.

If `WebTestClient` is bound **to a live server over the network** via `bindToServer()`, do not use mock authentication on the client as a substitute for real HTTP credentials. Send an actual `Authorization` header or real cookie/token to prove the path through the authentication mechanism.

## 10. JWT/OAuth2/OIDC: Adding Claims, Scopes, and Identity Types to the Matrix

With token-based security, identity cannot be described by username alone. You may need fields such as:

| Field | Example | Purpose in Policy |
|---|---|---|
| `sub` | `partner-r` | Principal identifier |
| `iss` | `https://idp.example.test` | Token must come from a trusted issuer |
| `aud` | `orders-api` | Token was issued for the intended API |
| `exp` | Future timestamp | Token is not expired |
| `scope`/`scp` | `partner.read` | Grants read permission |
| `tenant_id` | `acme` | Restricts data by tenant |
| Authentication type | Bearer JWT, OAuth2 login, OIDC login | Identifies which security branch applies |

Two **test groups must be kept distinct**:

**Group A — Authorization based on already-accepted identity/claims.** Use mock JWT/OAuth2/OIDC to vary scopes, principal, claims, and authorities and verify whether policy allows or denies. On Servlet use `jwt()`, `oauth2Login()`, `oidcLogin()`; on Reactive use `mockJwt()`, `mockOAuth2Login()`, `mockOidcLogin()`. These helpers provide mock authentication; they do not run the full real token-issuance or login flow.

**Group B — Real authentication/validation.** Send real, badly signed, expired, invalid-issuer/audience, or missing tokens over HTTP into a real decoder/validator and check rejection. This requires appropriate fixtures and resource server configuration; Group A helpers cannot prove Group B.

Example verifying rows `M18`/`M19` on Servlet, assuming token scopes are mapped to authority `SCOPE_partner.read`:

```java
mvc.perform(get("/partner/data")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_partner.write"))))
    .andExpect(status().isForbidden());

mvc.perform(get("/partner/data")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_partner.read"))))
    .andExpect(status().isOk());
```

Reactive equivalent:

```java
client.mutateWith(mockJwt()
        .authorities(
            new SimpleGrantedAuthority("SCOPE_partner.read")))
    .get().uri("/partner/data")
    .exchange()
    .expectStatus().isOk();
```

To prove that claim `tenant_id` maps correctly to a resource-access rule, populate the claim per the application's real converter and policy, or unit-test the converter directly if that is the application's responsibility. Supplying authorities manually with `jwt().authorities(...)` **skips the claim-to-authority mapping problem**.

For OAuth2 login and OIDC login, beyond scopes you must test the claims/attributes the app actually relies on, such as internal user ID or granted groups. If a rule relies on OIDC `preferred_username` or `groups`, do not assume a mock principal with only `username`/`ROLE_USER` is sufficient.

## 11. Checking the Matrix Across Multiple Protection Layers

A system may have at least three decision points:

| Layer | Responsibility | What Tests Should Prove |
|---|---|---|
| Request security | `SecurityFilterChain` / `SecurityWebFilterChain` | Method and route require the right authentication/authority |
| Method security | `@PreAuthorize` / `@PostAuthorize`; Reactive equivalents | Service-level rules enforce through a Spring-managed bean/proxy |
| Business/data authorization | Check owner, tenant, record status | Cannot read/write another owner's resource or cross tenants |

For instance, the security chain might let any authenticated user call `DELETE /api/orders/{id}`, leaving the ownership rule to the service. In that case, a slice test mocking the service does not prove ownership. You need an integration test through the real service and repository (or a unit test of the policy plus an integration check for wiring).

A denied `DELETE` request must verify **the data-layer outcome**. Status `403` may be right yet insufficient if a change was persisted before the error occurred, or an external event was emitted.

With WebFlux, method security typically relies on the reactive context. When code uses `Mono`/`Flux`, pay attention to the subject carried in the corresponding Reactor context; a unit test setting `ThreadLocal`-based `SecurityContextHolder` does not guarantee the same semantics inside a Reactive pipeline.

## 12. Keeping the Matrix Synced with Code and Avoiding Duplication

A matrix loses value if it stays only in a document and is not updated when endpoints are added or permissions change. You can store a contract as data for a test runner to read and execute; illustrative compact representation:

```yaml
cases:
  - id: M05
    method: GET
    path: /api/reports
    principal: an
    authorities: [ROLE_USER]
    expectedStatus: 403

  - id: M06
    method: GET
    path: /api/reports
    principal: lan
    authorities: [ROLE_USER, REPORT_READ]
    expectedStatus: 200

  - id: M18
    method: GET
    path: /partner/data
    authentication: mock-jwt
    authorities: [SCOPE_partner.write]
    expectedStatus: 403
```

This example is purely an **illustrative format for managing test cases**, not a Spring Security configuration. In real development, write a converter from data to requests and handle attributes like owner, tenant, token, CSRF, and side effects explicitly.

Rules for maintaining the matrix:

- **Give every row a stable ID** to trace test failures back to policy.
- **Do not conflate distinct error causes**: distinguish `401` for missing authentication, `403` for missing permission, and `409` for business state.
- **Do not duplicate tests varying only usernames** if two users hit the same branch, unless username/tenant is a variable under test.
- **Require authenticated-without-permission denial cases** on authority-protected endpoints to catch accidental privilege widening.
- **Update sample fixtures** when adding new owner/tenant fields; stale test data missing fields can fail for the wrong reason.
- **Review matcher and chain ordering changes** when multiple security filter chains exist; a path can route to the wrong chain if a broad matcher takes precedence.

Regarding metrics, avoid claiming “100% coverage” merely because every endpoint has at least one test. Policy coverage is far more meaningful when each rule has **allowed case + denied case + critical boundary cases**.

## 13. End-to-End Example of Building a Matrix from Scratch

New requirement:

> Only an invoice owner with `INVOICE_READ` or support staff with `ROLE_SUPPORT` in the right tenant may view an invoice. Only staff with `INVOICE_REFUND` in the same tenant may refund an invoice in `PAID` status; refund operations from the web require a valid CSRF token.

**Step 1: Choose resources and actions.** `GET /api/invoices/{id}` and `POST /api/invoices/{id}/refund`.

**Step 2: Create representative identities.** Anonymous; owner in same tenant with `INVOICE_READ`; owner lacking authority; support in same tenant; support in different tenant; refund staff with `INVOICE_REFUND`; refund staff lacking permission.

**Step 3: Create fixtures.** Invoice `101` owned by `an`, tenant `acme`, status `PAID`; invoice `102` same tenant but owned by `binh`; invoice `201` in tenant `beta`; invoice `103` in `acme` but `REFUNDED`.

**Step 4: Record mandatory rows.**

| ID | Case | Expected Outcome |
|---|---|---|
| `I01` | Anonymous reads `101` | `401`, no data |
| `I02` | `an` + `INVOICE_READ` reads `101` | `200`, right invoice |
| `I03` | `an` missing `INVOICE_READ` reads `101` | `403` |
| `I04` | `binh` + `INVOICE_READ` reads `101` | `403` due to different owner |
| `I05` | Support in same tenant reads `101` | `200` per policy |
| `I06` | Support in different tenant reads `101` | `403` |
| `I07` | Refund staff with permission, right tenant, `PAID` invoice, C+ | Refunded, data updated accurately |
| `I08` | Refund staff missing `INVOICE_REFUND`, C+ | `403`, invoice unchanged |
| `I09` | Refund staff with permission, different tenant, C+ | `403`, invoice unchanged |
| `I10` | Refund staff with permission, same tenant, missing CSRF | `403`, invoice unchanged |
| `I11` | Refund staff with permission, same tenant, invoice already `REFUNDED`, C+ | Status error per contract, no second refund |

**Step 5: Allocate tests sensibly.** Test owner/tenant and status rules with unit tests; test HTTP matchers, authenticated/anonymous, authorities, and CSRF with `MockMvc` or `WebTestClient`; test repository and refund effects with integration tests; use an HTTP/browser journey with a real session if the product requires verifying cookies, CSRF tokens, and login end-to-end.

**Step 6: Mentally simulate an intentional bug.** If the same-tenant condition is removed, `I06`/`I09` must fail. If `hasAuthority("INVOICE_READ")` becomes `authenticated()`, `I03` must fail. If CSRF is disabled, `I10` must fail. If the status check is dropped, `I11` must fail. That is how matrix quality is evaluated by the bugs tests can catch.

## 14. Practice Exercise and Completion Criteria

**Exercise:** A Spring Security application exposes:

- `GET /api/documents/{id}`: document owner with `DOCUMENT_READ` may view; administrators with `ROLE_ADMIN` and matching tenant may view.
- `PATCH /api/documents/{id}`: document owner with `DOCUMENT_EDIT` may edit if the document is in `DRAFT` status; session requests require CSRF.
- `GET /partner/documents`: Bearer JWT partners require scope `documents.read` and may view only their corresponding tenant.

Build a matrix of at least **12 rows**, including: anonymous, authenticated lacking permission, same/different owner, same/different tenant, valid/invalid status, missing/valid CSRF, JWT missing scope, JWT with right scope but wrong tenant, and real expired token. Each row must specify the HTTP status per the system contract, observable data, and appropriate test layer.

Then write a data-driven test using `MockMvc` or `WebTestClient` for the “has/lacks `DOCUMENT_READ`” pair and an integration test proving a denied document edit leaves the database unchanged. For the expired-token case, explain how a real decoder processes the token instead of constructing a mock authentication.

**Self-check criteria:** Does the matrix clearly answer all six questions: which resource, which action, which identity, which permission, which condition, and which observable outcome? If a permission rule is loosened, which test turns red? If an ownership/tenant rule is dropped, which test turns red? If CSRF is disabled or the JWT decoder is misconfigured, which test catches it?

A good matrix is a **verifiable specification** of the security policy. It connects business requirements to allowed, denied, and boundary test cases, whether the system runs on Servlet with `MockMvc` or Reactive with `WebTestClient`.
