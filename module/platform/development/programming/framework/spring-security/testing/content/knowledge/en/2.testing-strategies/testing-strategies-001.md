# Defining the Security Policy to Prove Before Choosing a Tool

> **Chapter:** Testing Strategies  
> **Scope:** Spring Security Testing — verifying authentication, authorization, and HTTP protection with `spring-security-test` on Servlet and Reactive applications.

## 1. Start from What Needs to Be Protected

When building security tests for a Spring Security application, the first question is not “should I use `MockMvc` or `WebTestClient`?”, nor is it “where should I put `@WithMockUser`?”. The first question is:

**For a specific identity, action, resource, and context, what must the system allow or deny, and what evidence proves that the decision is actually enforced?**

The answer forms the **security policy under test**. Testing tools are merely the means to feed those conditions into the system and observe the outcome.

After this lesson, you will be able to:

- Turn the security requirements of an API or web app into testable rules.
- Distinguish between **authentication**, **authorization**, **resource-level control**, and **HTTP request protection**.
- Build a test matrix covering allowed cases, denied cases, and error-prone boundaries.
- Choose the appropriate test layer among unit tests, `MockMvc`/`WebTestClient` tests, and real integration tests.
- Recognize the limitations of `@WithMockUser`, `jwt()`, `mockJwt()`, `oauth2Login()`, and `oidcLogin()`.

## 2. Write the Policy as a Verifiable Contract

A rule clear enough to test typically must specify the following components:

| Component | Question to Answer | Example |
|---|---|---|
| Subject | Who is sending the request? How were they authenticated? | Anonymous guest, user `an`, partner account using JWT |
| Action | What do they want to do? | `GET`, `POST`, `DELETE`, invoking a business method |
| Resource | Which target is affected? | `/api/reports`, order `42` |
| Context | What conditions influence the decision? | Authorities in `GrantedAuthority`, order owner, CSRF token, session type |
| Decision | Allow or deny? | `ALLOW` / `DENY` |
| Observable outcome | Where do we look to draw a conclusion? | HTTP status code, returned data, unmodified record, no sensitive data leaked |

This can be expressed concisely:

```text
Access decision = Policy(subject, action, resource, context)

Good test = set up the right inputs
          + invoke the path where security is enforced
          + verify the decision and observable effects
```

A statement like “logged-in users can view reports” is still ambiguous: every user, or only users with permission to read reports? A testable statement would be:

> An authenticated user who **does not have** the `REPORT_READ` authority must be denied on `GET /api/reports`; the response must not contain report content. A user with `REPORT_READ` is allowed access.

Here, `REPORT_READ` is an **authority**, not a role name. If the policy chooses `hasRole("ADMIN")`, Spring Security typically checks against the `ROLE_ADMIN` authority; therefore, you must explicitly record whether the policy uses a **role**, **authority**, or **OAuth2 scope**, rather than treating them as equivalent strings.

A useful principle is **deny by default**: routes, actions, or resources without defined access permissions should not automatically become public. However, you must verify the actual behavior of `SecurityFilterChain`/`SecurityWebFilterChain`, matcher ordering, and method-level controls instead of relying solely on the principle on paper.

## 3. Running Scenario: Order Management Application

Suppose the application has a web interface using session-based login and a partner integration branch authenticated via Bearer JWT. These are **two access surfaces with different protection mechanisms**; the Servlet code examples later only illustrate the web branch, whereas the JWT branch requires a separate resource server configuration.

Business rules:

- Unauthenticated guests can view the public catalog.
- Logged-in users can view **their own** profile information and create orders.
- Only users with the `REPORT_READ` authority can view reports.
- Only the order owner or a user with the `ADMIN` role can delete an order; permissions must be checked on **each specific order**, not just the URL.
- State-changing requests going through a session/cookie must carry a valid CSRF token according to the application's policy.
- Partner accounts must have a valid Bearer JWT with the `data.read` scope to read integration data.

From there, build the security contract matrix. The following HTTP status codes are **expectations of the example design**: the web/API branch uses `401` for requests lacking authentication and `403` for authenticated requests lacking permission. If the application uses form login, anonymous requests may be redirected with `302` to the login page; that should be an expectation explicitly documented in its own contract.

| ID | Input Condition | Request | Outcome to Prove |
|---|---|---|---|
| P01 | Not logged in | `GET /public/products` | Allowed, `200` and public product list |
| P02 | Not logged in | `GET /api/me` | Authentication required, `401` |
| P03 | User `an` authenticated | `GET /api/me` | `200`; data belongs to `an`, not another account |
| P04 | Authenticated, **missing** `REPORT_READ` | `GET /api/reports` | `403`; no report content received |
| P05 | Authenticated, **has** `REPORT_READ` | `GET /api/reports` | Allowed; returns only reports permitted for viewing |
| P06 | Authenticated, **no CSRF token**, on session branch | `POST /api/orders` | `403`; no new order created |
| P07 | Authenticated, **valid CSRF token**, valid payload | `POST /api/orders` | Allowed to create order, e.g., `201`; order owner is the logged-in user |
| P08 | Subject does not own order `42`, lacks `ROLE_ADMIN` | `DELETE /api/orders/42`, with valid CSRF | Denied by ownership policy; order is not deleted |
| P09 | Owner of order `42` or user with `ROLE_ADMIN`, valid CSRF | `DELETE /api/orders/42` | Allowed to delete if other business conditions are met |
| P10 | No Bearer JWT | `GET /partner/data` | `401` from the resource server branch |
| P11 | Valid JWT but missing `SCOPE_data.read` | `GET /partner/data` | `403` |
| P12 | Valid JWT with `SCOPE_data.read` | `GET /partner/data` | Allowed; returns only authorized partner data |

This table does not bind us to writing `@WithMockUser` or `jwt()`. It binds the **behavior** that must be proved. As a result, the same contract can be tested on Servlet with `MockMvc` or on Reactive with `WebTestClient`, provided the policies in both systems are genuinely identical.

### Beyond Just “Allowed” and “Denied”

For each rule, add boundary cases:

1. **Unauthenticated:** no session, no Authorization header, or invalid login credentials.
2. **Authenticated but lacking permission:** user exists, but authority/role/scope does not satisfy the condition.
3. **Sufficient permission:** allowed to access the right resource and right data.
4. **Right permission but wrong resource:** user has general action permission but tries to access someone else's resource (preventing IDOR/BOLA).
5. **Right permission but wrong context:** missing CSRF token, wrong HTTP method, resource in a state that disallows the operation, or expired session.
6. **Discrepancies across routes:** similar paths, different HTTP methods, different path parameters, or a new route missing a matcher.

Denied cases must also verify **no side effects**. Seeing `403` alone is not enough if the system already wrote data before returning the error response.

## 4. Separating Four Categories of Claims to Prove

### 4.1. Authentication: Does the System Know Who Is Sending the Request?

Authentication answers “who is this subject?” and “is the identity proof valid?”. Typical scenarios include:

- Missing identity: must trigger the authentication challenge specified by the contract (`401` or login redirect).
- Successful login: `SecurityContext` holds the expected principal and authorities.
- Invalid/expired credentials: must not become a valid user.
- Bearer token with bad signature, expired, wrong issuer, or wrong audience: must be handled by the real token verification layer **if the application requires these constraints**.

**Important limitation:** `@WithMockUser` and the `user()` request post-processor inject a mock identity into the test context. They are great for verifying authorization, but they **do not** prove that the password encoder, login endpoint, or real-world authentication mechanism works. Similarly, `spring-security-test`'s `jwt()` on Servlet and `mockJwt()` on Reactive **do not verify real JWT signatures**. If the goal is to test JWT verification, there must be another test that goes through a real decoder/validator or an equivalent integration setup.

### 4.2. Authorization: Is the Right Identity Allowed to Perform This Action?

Authorization answers “who can do what to which resource?”. Separate at least two levels:

- **HTTP request level:** does `authorizeHttpRequests` (Servlet) or `authorizeExchange` (Reactive) protect URLs/methods according to the right rules?
- **Method and object level:** do `@PreAuthorize`, `@PostAuthorize`, or the service layer properly enforce ownership, tenant, and record attributes?

For example, someone with `ORDER_READ` permission is not automatically allowed to read **every** order. If the rule requires matching owner, the test must use at least two resources with different owners. Changing the ID from `42` to `43` is an important policy test case, even though both requests are `GET /api/orders/{id}`.

In method security, the mock principal must represent the exact way application code accesses identity: `Authentication#getName()`, custom principal, JWT subject, or a specific claim. You cannot claim verification succeeded if the test uses a different principal type that causes the real check branch not to run.

### 4.3. HTTP Protection: A Request with Valid Identity Can Still Be Dangerous

An authenticated and authorized request can still be rejected because of HTTP policy:

- **CSRF:** applies to potentially state-changing operations on systems relying on automatically sent credentials such as cookies/sessions; test both missing/invalid tokens and valid tokens. Spring Security enables CSRF protection by default in many Servlet configurations. For purely stateless Bearer token APIs, disabling CSRF must be a justified design decision, not an unexamined default.
- **CORS:** which origins, methods, and headers are allowed by browsers? Test `OPTIONS` preflight when the application exposes a CORS policy. CORS **does not replace server-side authorization**.
- **Security headers and transport:** test the headers actually required, such as `Content-Security-Policy` and `X-Content-Type-Options`; HTTPS/HSTS require a suitable environment to verify. Do not impose every header as a requirement for every application.
- **Session/logout:** can a session after logout or expiration still be used for protected resources? Are session fixation protection and concurrent session limits required?
- **Denial protection:** does `401`/`403` leak sensitive data, or can a failed request cause side effects?

**Note on check ordering:** on a `POST` missing a CSRF token, the CSRF filter may return `403` before reaching authorization rules. Therefore, to prove “an unauthenticated guest cannot create an order”, you must supply a valid CSRF token in the authentication test case; and to prove “missing CSRF is blocked”, you must create an authenticated subject and omit the CSRF token.

### 4.4. Configuration and Coverage Gaps

An endpoint may work properly in a controller yet fall outside the security filter chain due to a misconfigured matcher. Situations to review include:

- Ordering of `SecurityFilterChain`/`SecurityWebFilterChain` beans and specific matchers vs. broad matchers.
- Whether each HTTP method has the same policy or different ones.
- Which protection scope covers management, actuator, upload/download, WebSocket handshake, or static resource endpoints.
- Whether the test setup loads the real filter chain or bypasses filters to make tests “pass easily”.

Contract testing cannot replace a holistic review of actual existing routes. Whenever a new endpoint appears, its policy must be decided and corresponding tests added.

## 5. Turning Business Requirements into Test Cases

A practical approach is to write each rule in **Given – When – Then – Evidence** form:

```text
POLICY P04 — Only users with REPORT_READ may view reports

Given:
  Authenticated principal an
  Authorities = [ORDER_READ]
  Does not have REPORT_READ

When:
  GET /api/reports

Then:
  HTTP 403
  No report data in the response body

Evidence:
  The request passes through the application's real Spring Security filter chain
  Controller/repository does not leak data in the denied branch
```

For a rule, there should be a **control pair**: a case lacking permission that is denied and a case with sufficient permission that is allowed. If both return `403`, the system may be blocking for another configuration reason (such as CSRF, wrong route, or wrong principal) rather than proving the intended authorization rule.

When preparing fixtures, pin down assumptions that affect the outcome: principal, authorities, record owner, data state, HTTP method, CSRF, claims, and where the security configuration is loaded from. A test must fail if a rule is unintentionally loosened—for example, replacing `hasAuthority("REPORT_READ")` with `authenticated()`.

## 6. Choosing the Test Layer After Defining the Policy

| Test Layer | Strongest Evidence | Cannot Prove by Itself |
|---|---|---|
| Unit test for policy/authorization service | Ownership, tenant, role, state logic, and complex conditional branches | Matchers, filter chain, HTTP status, CSRF, token decoder |
| Servlet test with `MockMvc` + Spring Security filters | Matchers, request authorization, `401`/`403`, CSRF, principal handling, HTTP mapping | Full network/proxy infrastructure; real token verification if using mock `jwt()` |
| Reactive test with `WebTestClient` + `springSecurity()` | `SecurityWebFilterChain`, reactive security context, matchers, `mockUser()`/`mockJwt()`, HTTP contract | Real token signature if using mock tokens; full deployment architecture |
| Integration test using the real stack | Wiring of decoder/provider/configuration, cross-layer behavior, persistence, and side effects | Does not automatically cover every role × resource × endpoint pair |

This is not a hierarchy where “higher-level tests are always better”. Choose the layer based on **the bugs each requirement needs to catch**:

- Complex “owner or admin” logic with many branches? Write unit tests for the rule plus a few HTTP tests to prove the rule is actually wired into the request path.
- Want to prove `GET /api/reports` requires `REPORT_READ`? Send requests through Spring Security using `MockMvc` or `WebTestClient`.
- Want to prove expired or bad-signature JWTs are blocked? Test with a real decoder/validator using purposefully crafted valid and invalid tokens.
- Want to prove a denied `DELETE` does not delete the record? Verify data state after the request via an integration test with an appropriate repository/DB.

With `@WebMvcTest` or `@WebFluxTest`, verify that the required security configuration is brought into the slice via appropriate auto-configuration/imports. With `@SpringBootTest`, verify that the real filter chain is enabled and no test configuration silently permits all requests. In particular, `@AutoConfigureMockMvc(addFilters = false)` defeats the goal of testing filter-based security.

## 7. Servlet Example: Turning Rules into MockMvc Tests

Below is an **illustrative configuration** for the HTTP Basic + CSRF branch of the example application. HTTP Basic is chosen so unauthenticated requests return `401`; Spring Security enables CSRF protection by default. Controllers returning `200` and `201` respectively are assumed to exist.

```java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class WebSecurityConfig {

    @Bean
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/public/products").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/reports")
                    .hasAuthority("REPORT_READ")
                .requestMatchers(HttpMethod.GET, "/api/me").authenticated()
                .requestMatchers(HttpMethod.POST, "/api/orders").authenticated()
                .requestMatchers(HttpMethod.DELETE, "/api/orders/**")
                    .authenticated()
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

The `authenticated()` rule for `DELETE /api/orders/**` only provides initial protection. Owner or admin control **must be enforced additionally** in service/method security, such as a method protected by `@PreAuthorize` or an `AuthorizationManager` that has access to order data. Checking `authenticated()` alone does not prove P08.

To test the real HTTP path with filters enabled, use `@SpringBootTest` and `@AutoConfigureMockMvc`. The following example omits `import` statements for brevity and uses static imports from `MockMvcRequestBuilders`, `MockMvcResultMatchers`, `SecurityMockMvcRequestPostProcessors`, and JUnit 5:

```java
@SpringBootTest
@AutoConfigureMockMvc
class WebSecurityPolicyTest {

    @Autowired
    MockMvc mvc;

    @Test
    void p02_anonymousCannotReadProfile() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(username = "an", authorities = "ORDER_READ")
    void p04_userWithoutReportPermissionIsForbidden() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "an", authorities = "REPORT_READ")
    void p05_userWithReportPermissionMayRead() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isOk());
    }

    @Test
    void p06_authenticatedPostWithoutCsrfIsForbidden() throws Exception {
        mvc.perform(post("/api/orders")
                .with(user("an"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"A-1\",\"quantity\":1}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void p07_authenticatedPostWithCsrfMayCreateOrder() throws Exception {
        mvc.perform(post("/api/orders")
                .with(user("an"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"A-1\",\"quantity\":1}"))
            .andExpect(status().isCreated());
    }
}
```

Test `p07` only achieves `201` if the controller, input payload, and order creation business logic are valid. In a real project, you should also check the response body or created record and ensure `ownerId` is derived from the authenticated identity rather than trusting a client-supplied `ownerId`. For `p06`, check that the repository order count did not increase to confirm the request was blocked before writing data.

`@WithMockUser(username = "an", authorities = "REPORT_READ")` fits well because what needs to be proved is the **authority**. When you need to vary the identity per request or simulate multiple users in one test, use `.with(user("an").authorities(...))`. If the configuration uses `hasRole("ADMIN")`, you can use `@WithMockUser(roles = "ADMIN")`; in that case, the effective authority is `ROLE_ADMIN`.

### JWT/OAuth2/OIDC: Mock Only What Is Necessary

For a separate resource server branch configured to require `SCOPE_data.read`, `spring-security-test` provides a convenient path on Servlet:

```java
mvc.perform(get("/partner/data")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_data.read"))))
    .andExpect(status().isOk());

mvc.perform(get("/partner/data")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_data.write"))))
    .andExpect(status().isForbidden());
```

These two cases prove the **scope rule** when requests go through the right security branch of the application; they **do not** prove that a JWT's signature, expiration, issuer, or audience was validated. For OAuth2 login you can use `oauth2Login()`, and for OpenID Connect login you can use `oidcLogin()` to supply a mock authentication/principal and claims for authorization testing. Testing login redirects, OAuth2 authorization code flow, OIDC discovery, or a real token validator must be designed separately if required by the policy.

When using JWT, explicitly document the mapping between scopes and authorities: a Spring Security resource server typically converts scope `data.read` to authority `SCOPE_data.read`, though applications can customize the converter. Tests must reflect the configured converter.

## 8. Reactive Example: The Same Contract on WebTestClient

WebFlux applications use `SecurityWebFilterChain` and a reactive security context. When binding `WebTestClient` to the application context to test the filter chain in-process, you must apply the Spring Security configuration to the test client. The example assumes a Reactive application with route `GET /api/reports` protected by `REPORT_READ`:

```java
@SpringBootTest(properties = "spring.main.web-application-type=reactive")
class ReactiveSecurityPolicyTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void p04_userWithoutReportPermissionIsForbidden() {
        client.mutateWith(mockUser("an")
                .authorities(new SimpleGrantedAuthority("ORDER_READ")))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void p05_userWithReportPermissionMayRead() {
        client.mutateWith(mockUser("an")
                .authorities(new SimpleGrantedAuthority("REPORT_READ")))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isOk();
    }
}
```

The `springSecurity()`, `mockUser()`, and `mockJwt()` helpers in this context belong to `SecurityMockServerConfigurers` and `SecurityMockServerRequestPostProcessors` from `spring-security-test`, which differ from the request post-processor types used for Servlet. For state-changing requests on a Reactive app with CSRF enabled, use `mutateWith(csrf())` from the Reactive API. For a Reactive resource server, use `mutateWith(mockJwt().authorities(...))` to test scope rules.

If `WebTestClient` actually sends HTTP requests over the network to a **running server**, mock request post-processors only work under mock exchange testing and cannot be considered proof of authentication over real HTTP. To test login, a JWT decoder, or network behavior, send real credentials/tokens to the server and verify the outcome.

## 9. Designing Assertions That Catch Bugs

For a security contract, verify in priority order:

1. **Access decision:** does the status/redirect/challenge match the contract? For instance, `401` for an API request missing authentication, `403` for a user lacking permission.
2. **No information leakage:** a denied response must not contain sensitive fields, order details, or report data.
3. **No state change:** a denied operation must not write/delete data, emit business events, or call external services if that is a constraint to guarantee.
4. **Allowed outcome is correct:** not just `2xx`; right principal, right record, right tenant, right privileges, and right returned data.
5. **Security execution path:** the test must go through the real filter chain and, if relevant, method security; do not use stubs or configurations that accidentally bypass the policy.

For example, P08/P09 should have at least two orders in the same state but with different `ownerId` values. Log in as the same user and attempt to delete their own order and someone else's order. Only differing outcomes provide meaningful evidence of ownership enforcement.

Do not hardcode `403` as the expectation for every denial scenario: an application might intentionally return `404` to avoid disclosing resource existence, or `302` when using form login. What matters is **which behavior the policy defines** and whether the system enforces it consistently.

## 10. Test Patterns That Give a False Sense of Security

| Common Pitfall | Why It Fails to Prove the Policy | How to Improve |
|---|---|---|
| Only testing that an admin user gets `200` | Every other user might also be allowed | Add authenticated-without-permission and anonymous cases |
| Using `@WithMockUser` to “prove login/JWT is valid” | Authentication was mocked | Test login/decoder with real authentication inputs at the integration layer |
| Only asserting `403` when CSRF is missing | May prove CSRF, does not prove role rules | Supply a valid CSRF token in authorization tests |
| Only testing URLs, skipping owner/tenant | Easy to miss IDOR/BOLA | Create resources with different owners and verify access is denied |
| Using `addFilters = false` or mocks that bypass security | Requests never pass through the guards under test | Load and keep the security filter chain in tests |
| Only asserting status, not data/side effects | Response might leak data or action might still occur | Inspect body, repository, and events when needed |
| Grouping all endpoints under `authenticated()` | Fine-grained permissions lose effect | Build a matrix for each action and its corresponding permission |
| Using `roles = "ADMIN"` when policy requires authority `ADMIN` | `ROLE_ADMIN` and `ADMIN` are different | Use the exact role/authority/scope defined by the contract |

A useful test must be able to **turn red** when a specific security guard is removed. Ask yourself: “If a developer deletes `hasAuthority("REPORT_READ")` from the rule, which test will fail?” If there is no clear answer, coverage of that policy is still incomplete.

## 11. Workflow for Applying This to a New Endpoint

When adding `PATCH /api/orders/{id}/address`, you do not need to pick a test framework immediately. First:

1. **List assets and risks:** shipping addresses contain personal data; users might try to change the address of someone else's order.
2. **Record subjects and permissions:** authenticated user; only the order owner or support staff with explicit permission may update; delivered orders cannot have their address changed.
3. **Lock down HTTP conditions:** uses PATCH; if cookie session-based, requires valid CSRF; if Bearer API, applies the designed token and scope requirements.
4. **Define outcomes:** owner of an in-progress order can update; others are denied and data remains unchanged; missing identity is challenged; delivered orders are not updated even by the owner.
5. **Choose test layers:** unit tests for the “owner + order status” rule; `MockMvc`/`WebTestClient` for authentication, authorization, CSRF, and HTTP response; integration tests to verify data is not modified.
6. **Record test cases in the matrix:** every meaningful combination of identity, permission, owner, order status, and CSRF has an expected decision.

This workflow keeps tests anchored to business requirements, even if the project migrates from `MockMvc` to `WebTestClient` or from sessions to JWT.

## 12. Self-Check

**Exercise:** An endpoint `GET /api/invoices/{id}` requires a logged-in user and allows them to view only invoices belonging to their own account; administrators can view all invoices. Write at least five test cases, each with *Given – When – Then*:

- An anonymous guest accesses an invoice.
- The invoice owner accesses their own invoice.
- Another user accesses that invoice.
- A user with `ROLE_ADMIN` accesses any account's invoice.
- A user with `ROLE_USER` spoofs `accountId` in the URL/query/body.

Each case must state the HTTP outcome per the system contract and, for denied cases, assert that no invoice data is leaked. Then identify which tests can use `@WithMockUser`/`mockUser()` and which tests need a real authentication environment to prove token/session validity.

**Completion criterion:** Before writing a single line of `MockMvc` or `WebTestClient`, you can explain precisely **who**, **does what**, **to which resource**, **under what conditions**, **is allowed or denied**, and **what will be observed**. Once the answers are clear, choosing `spring-security-test` and how to construct mock authentication becomes a well-grounded engineering decision.
