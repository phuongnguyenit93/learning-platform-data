# Why a Success HTTP Status Is Not Enough to Prove Security Configuration Is Correct

## Learning Objectives

A test returning `200 OK` often creates the impression that the endpoint works properly. Yet when the goal is verifying security, a success status only shows that a particular request received a success response under the active test configuration. It does not prove that the request went through the right security filter chain, checked the right role/authority, or withheld data beyond the caller's permissions.

After this lesson, you will be able to:

- Explain why a test returning `2xx` can still miss authentication or authorization bugs.
- Identify cases where the filter chain is unattached, request matchers are wrong, multiple `SecurityFilterChain` beans are misordered, or a test slice loads incomplete configuration.
- Design allow/deny test pairs proving a policy actually takes effect.
- Verify method security through proxied Spring beans, response bodies, headers, and data side effects.
- Use `MockMvc` and `WebTestClient` to confirm tests actually pass through Servlet or Reactive security layers.
- Run negative controls proving tests fail if protection rules are removed or misconfigured.

This lesson belongs to the **SPRING_SECURITY_TESTING** module, focusing on verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications.

## 1. What Does a Success Status Prove?

Suppose `GET /api/admin/reports` is restricted to callers with `ROLE_ADMIN`. The following test receives `200 OK`:

~~~java
@Test
@WithMockUser(username = "mai", roles = "ADMIN")
void adminCanReadReports() throws Exception {
    mvc.perform(get("/api/admin/reports"))
        .andExpect(status().isOk());
}
~~~

The test proves that during this run, a mock user named `mai` with the corresponding authority received status `200` when calling that path. It does not answer critical questions:

- Is a user with `ROLE_USER` denied?
- Is an unauthenticated caller denied?
- Did `MockMvc` actually run the application's filter chain?
- Did the path match the intended `SecurityFilterChain`?
- Did a broader chain match earlier instead?
- Is the controller protected by method security if invoked via another path?
- Does the response contain data the caller is not allowed to see?

An endpoint configured as `permitAll()` still returns `200` for an admin. A test client without security filters attached can also invoke the controller and get `200`. Therefore, **an allow test is necessary but not sufficient** to prove a denial rule works.

### 1.1. A 2xx Code Does Not Reveal the Security Reason

~~~mermaid
flowchart TD
    T["Test sends request"] --> C{"Does test client attach security chain?"}
    C -->|No| H["Controller may return 2xx directly"]
    C -->|Yes| F["Security filter / WebFilter chain"]
    F --> M{"Are matcher and chain right?"}
    M -->|Wrong chain or permitAll| H
    M -->|Right| A{"Authentication valid?"}
    A -->|No| X["401 / redirect"]
    A -->|Yes| Z{"Authorization allows?"}
    Z -->|No| Y["403 / 404 per policy"]
    Z -->|Yes| H
    H --> O["Response 2xx"]
~~~

Many different paths can lead to the same success status. Looking only at `200` cannot distinguish whether the request was allowed by the right policy or because no policy was applied.

## 2. Root Causes of "False Green" Tests

### 2.1. Filter Chain Does Not Run in MockMvc

When building `MockMvc` manually with a builder, failing to integrate Spring Security lets tests invoke controllers while bypassing the filters under verification.

Example client setup requiring the security configurer:

~~~java
MockMvc mvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
~~~

With standard `@SpringBootTest` and `@AutoConfigureMockMvc`, Spring Boot integrates filters from the application context. However, test configuration might explicitly disable filters, such as `@AutoConfigureMockMvc(addFilters = false)`. In that case, a test receiving `200` does not prove the filter chain protected the request.

Inspect how the client is constructed and configured in the actual test context, rather than relying solely on the test class name.

### 2.2. Test Slice Does Not Load the Expected Security Configuration

`@WebMvcTest` targets the web layer and loads only part of the application context. Depending on project structure, security configuration may not be auto-loaded or may be overridden by a test configuration.

If the test slice lacks the `SecurityFilterChain` used in production, outcomes do not represent real policy. You can import the required configuration via `@Import(...)` or use `@SpringBootTest` when broader integration needs checking.

What must be verified is **which chain and security beans actually exist in the test context**. Never assume every `@WebMvcTest` drops security or every `@WebMvcTest` automatically loads exact production configuration.

### 2.3. Request Matcher Does Not Match the Real Path

Configuration example:

~~~java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated())
~~~

If the real endpoint lives at `/internal/admin/reports` or the application uses a different context path than the test assumes, the request may miss the `/api/admin/**` rule.

When a matcher does not match, the request falls through to subsequent rules. If the fallback rule is `authenticated()`, any logged-in user can reach the endpoint even though the design requires an admin.

Verify the exact HTTP method, path, servlet path, context path, and all matchers in configuration. Tests must call the exact URL exposed in production.

### 2.4. Multiple SecurityFilterChain Beans and Selection Order

An application may define multiple `SecurityFilterChain` beans—for instance, one for APIs, one for form login, and one for actuator endpoints. Spring picks the first chain whose matcher matches the request.

If a broad chain such as `/**` is ordered before a chain meant for `/api/admin/**`, requests can be handled by the broad chain and never reach the intended chain.

Check:

- `@Order` on each chain.
- `securityMatcher(...)` used to select the chain.
- `requestMatchers(...)` inside the chain used to make access decisions.
- Which chain actually applies to the test's URL and HTTP method.

Do not spot a `hasRole("ADMIN")` rule somewhere in configuration and assume the endpoint is protected.

### 2.5. Overly Broad permitAll or Fallback Rules

A rule like:

~~~java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").permitAll()
    .requestMatchers("/api/admin/**").hasRole("ADMIN"))
~~~

can prevent the later admin rule from ever applying, because the broader matcher matched first. Matcher order within the same chain matters: specific rules must come before broader catch-all rules.

An admin-only test will still get `200` and miss the bug. Regular-user and anonymous tests are needed to confirm denial policies.

### 2.6. @WithMockUser Pre-Creates Authentication

`@WithMockUser` establishes an authenticated security context for the test. It does not check username/password, call a login endpoint, or validate a JWT/OIDC token.

Therefore, this test:

~~~java
@Test
@WithMockUser(roles = "ADMIN")
void adminCanReadReports() throws Exception {
    mvc.perform(get("/api/admin/reports"))
        .andExpect(status().isOk());
}
~~~

does not prove the login flow works. It is useful for testing permissions of an authenticated principal. To test credentials, send credentials through a real authentication mechanism such as HTTP Basic or form login in the test context.

### 2.7. Method Security Is Disabled or Bypasses the Proxy

A service may carry an annotation:

~~~java
@PreAuthorize("hasRole('ADMIN')")
public Report readSensitiveReport() {
    return repository.loadSensitiveReport();
}
~~~

yet configuration may omit `@EnableMethodSecurity`. Or a test may manually instantiate `new ReportService(...)`, causing calls to bypass Spring's proxy/interceptor.

An HTTP controller test may still return `200` if the URL chain only requires authentication while method security is inactive. Test the injected Spring bean directly with an unauthorized principal and verify it is denied.

Additional note: internal calls via `this.readSensitiveReport()` within the same bean can bypass the proxy. Tests should exercise the real call paths that need protection.

## 3. Allow/Deny Pairs Are the Minimum Evidence

To test an admin endpoint, at least three cases are needed:

1. Authenticated admin: allowed.
2. Authenticated regular user: denied for lacking the role.
3. Anonymous caller: denied for lacking authentication.

Configuration example:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/admin/**").hasRole("ADMIN")
            .anyRequest().authenticated())
        .httpBasic(Customizer.withDefaults())
        .build();
}
~~~

Test example:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class AdminEndpointSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(username = "mai", roles = "ADMIN")
    void adminCanReadReport() throws Exception {
        mvc.perform(get("/api/admin/reports"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.reportName").value("monthly"));
    }

    @Test
    @WithMockUser(username = "linh", roles = "USER")
    void regularUserCannotReadReport() throws Exception {
        mvc.perform(get("/api/admin/reports"))
            .andExpect(status().isForbidden());
    }

    @Test
    void anonymousCannotReadReport() throws Exception {
        mvc.perform(get("/api/admin/reports"))
            .andExpect(status().isUnauthorized());
    }
}
~~~

This example assumes the endpoint returns JSON with a `reportName` field and HTTP Basic is the entry point for anonymous requests. With form login, anonymous callers may receive `302 Redirect`; adjust assertions to match the application configuration.

If you delete `hasRole("ADMIN")` and leave only `authenticated()`, the admin test stays green while the regular-user test fails. That denial test demonstrates the suite can catch privilege-escalation bugs.

### 3.1. Denial Tests Must Keep Other Conditions Valid

For POST requests when CSRF is enabled, the regular-user test must send a valid CSRF token if the goal is testing roles:

~~~java
mvc.perform(post("/api/admin/reports/export")
        .with(user("linh").roles("USER"))
        .with(csrf()))
    .andExpect(status().isForbidden());
~~~

If `csrf()` is omitted, `403` may come from the CSRF filter before the role check runs. The test would stay green even if the authorization rule were removed.

Similarly, when testing JWT scopes, distinguish tests using `jwt().authorities(...)` (passing authorities directly) from tests using claims and the converter. You cannot use direct-authority tests to claim the converter maps claims properly.

## 4. A Passing Test Must Check the Right Endpoint and Data

Even when the filter chain runs and the admin is allowed, `200` status alone is not enough to prove the response is safe.

For instance, an endpoint might return both admin data and internal fields:

~~~json
{
  "reportName": "monthly",
  "total": 120,
  "internalNotes": "confidential",
  "databaseQuery": "select ..."
}
~~~

If the contract permits returning only the report name and total, the success test must assert the expected content and the absence of sensitive fields:

~~~java
mvc.perform(get("/api/admin/reports")
        .with(user("mai").roles("ADMIN")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.reportName").value("monthly"))
    .andExpect(jsonPath("$.total").value(120))
    .andExpect(jsonPath("$.internalNotes").doesNotExist())
    .andExpect(jsonPath("$.databaseQuery").doesNotExist());
~~~

This is part of the security contract: having permission to call an endpoint does not mean receiving every internal piece of data.

Depending on the endpoint, you can also check:

- Proper `Content-Type`.
- `Cache-Control` suited to sensitive data.
- Cookie and session flags per policy.
- No stack traces, tokens, secrets, or debug info.
- Response does not expose resources belonging to another tenant.

## 5. Testing Side Effects to Confirm Complete Security Behavior

An endpoint returning `403` can still cause side effects if the application writes data before checking permissions or executes another code path. For state-changing operations, inspect data after the request.

Example:

~~~java
@Test
@WithMockUser(username = "linh", authorities = "orders:read")
void readerCannotApproveAndOrderRemainsPending() throws Exception {
    orders.save(Order.pending("ORD-42"));

    mvc.perform(post("/api/orders/ORD-42/approve")
            .with(csrf()))
        .andExpect(status().isForbidden());

    assertThat(orders.findById("ORD-42").orElseThrow().getStatus())
        .isEqualTo(OrderStatus.PENDING_REVIEW);

    verify(orderEventPublisher, never())
        .publish(any(OrderApproved.class));
}
~~~

This example assumes repository, event publisher, and fixtures are configured in the test. Beyond database state, verify side effects relevant to your architecture:

- No business record or approval history written.
- No `OrderApproved` event created in the outbox.
- No confirmation email sent.
- No payment or downstream service called.
- No quota or balance updated.

A security audit event logging the denied access attempt may still be allowed. Distinguish audit events from forbidden business events so assertions do not reject legitimate monitoring.

## 6. Reactive: 2xx Can Also Come from a Client Missing the WebFilter Chain

In WebFlux, `WebTestClient` must be wired to the application's security WebFilter chain if the goal is testing HTTP security.

Example:

~~~java
@BeforeEach
void setUp() {
    client = WebTestClient
        .bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .build();
}
~~~

If you build the client with `bindToController(...)` without adding security filters, the test can invoke the handler directly and get `200` even though production requires authentication.

For WebFlux applications, test pairs should include both a user with the role and a user without the role:

~~~java
@Test
void adminCanReadAudit() {
    client.mutateWith(mockUser("mai").roles("ADMIN"))
        .get().uri("/api/admin/audit")
        .exchange()
        .expectStatus().isOk();
}

@Test
void regularUserCannotReadAudit() {
    client.mutateWith(mockUser("linh").roles("USER"))
        .get().uri("/api/admin/audit")
        .exchange()
        .expectStatus().isForbidden();
}
~~~

These two tests assume `SecurityWebFilterChain` protects `/api/admin/**` with `hasRole("ADMIN")` and the client applied `springSecurity()`.

When the client calls a server on a real port, a mock principal in the test process is not transmitted over the network. In that case, send credentials/tokens over HTTP so the server authenticates them itself.

## 7. Test Slices and Test Contexts: Verify Which Configuration Is Running

To avoid false-green tests, identify exactly which components a test initializes.

| Test Type | What to Check |
| --- | --- |
| `@WebMvcTest` | Is the security configuration imported; which filter chain is present; are filters enabled? |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | Is the application's real chain active; does any config disable filters? |
| Manual `MockMvc` | Was `springSecurity()` applied? |
| Context-bound `WebTestClient` | Were `springSecurity()` and the intended WebFilter chain applied? |
| `WebTestClient.bindToController(...)` | Was security config intentionally added to the client; if not, the test checks only the handler. |
| Method security test | Is `@EnableMethodSecurity`/Reactive equivalent active; are we calling a proxied bean or a manually created object? |

No single test annotation guarantees all security configuration is loaded. Treat the test context itself as part of what needs verification.

## 8. Negative Controls: Proving Tests Turn Red When Rules Are Removed

A valuable test suite must be sensitive to security changes. A simple check is running a **negative control** in a development environment or experimental branch:

1. Run the suite with `hasRole("ADMIN")` enabled. Admin is allowed; regular user is denied.
2. Temporarily replace the rule with `authenticated()` or `permitAll()` in the local experiment.
3. Re-run the tests.
4. Confirm the regular-user or anonymous test fails.
5. Restore the right configuration and confirm the suite turns green again.

This is a technique for checking test sensitivity. Never make such a change in production. If the denial test still passes after removing the rule, check whether the request is being blocked by CSRF, the wrong endpoint, mock setup, or another filter.

The same principle applies to:

- Removing `springSecurity()` from the test client to verify the test detects missing filters.
- Removing `@EnableMethodSecurity` to see whether bean-calling tests detect the inactive annotation.
- Widening a specific matcher to confirm regular-user tests detect over-exposed routes.
- Swapping a scope converter for one returning wrong authorities to confirm mapping/integration tests catch the bug.

## 9. Assertion Matrix: What Must Be Proven?

| Category | Allowed Case | Denied Case |
| --- | --- | --- |
| Authentication | Valid credentials/token create the right principal. | Anonymous, wrong password, or invalid token is rejected. |
| URL authorization | Admin or matching scope can call the endpoint. | Caller lacking role/scope cannot call it. |
| Method security | Authorized principal invokes proxied bean successfully. | Unauthorized principal triggers `AccessDeniedException` or Reactive error. |
| HTTP contract | Expected status, body, headers, and no excess data. | Expected status/error body, no sensitive info leaked. |
| Side effects | Expected updates/events/downstream calls per business logic. | Zero unauthorized business side effects. |
| Test wiring | Intended filter chain/WebFilter chain runs. | Negative control catches removed chain or rule. |

With mock JWT/OAuth2/OIDC, explicitly state that the test verifies authorization after establishing a mock principal. When you need to prove JWT signatures, introspection, or login protocols, add tests traversing real authentication.

## 10. Checklist for Reviewing a Test That Only Asserts 200

When reviewing a security test containing only `status().isOk()`, inspect it in order:

1. Identify the endpoint's policy: public, authenticated, role, authority, or scope.
2. Confirm the URL and HTTP method in the test match the real endpoint.
3. Confirm the expected filter chain or WebFilter chain is attached to the test client.
4. Confirm the mock principal holds the right role/authority; if testing real auth, send credentials/tokens via the real mechanism.
5. Add unauthorized-user and anonymous cases if the endpoint is not public.
6. Inspect response body, headers, and sensitive data.
7. For write operations, check database, events/outbox, and downstream calls.
8. Run a negative control to ensure tests fail if protection rules are removed.

Not every endpoint needs every assertion. A public endpoint does not need an anonymous-denial test; instead, confirm it does not accidentally leak private data. Assertion scope should follow the endpoint contract.

## 11. Comprehensive Hands-On Exercise

Create `GET /api/admin/reports` restricted to `ROLE_ADMIN` and `POST /api/orders/{id}/approve` requiring the `orders:approve` authority.

1. Write an admin test receiving `200` and asserting the body contains only allowed fields.
2. Write a regular-user test receiving `403` and an anonymous test receiving `401` or redirect per entry point.
3. Verify the test client runs the intended security filter chain; try constructing a `MockMvc` without `springSecurity()` to observe the difference.
4. For POST, add a CSRF token to authorization tests to eliminate CSRF filter causes.
5. Call the service via a Spring bean with `@WithMockUser` to verify method security.
6. Verify after the denied request: order state unchanged, no approval event created, and notification service not called.
7. If using WebFlux, build a `WebTestClient` test pair and confirm the client applied `springSecurity()`.
8. Temporarily relax the admin rule in a test experiment; confirm the regular-user test fails, then restore the configuration.
9. Document what each test proves and which parts still require real credential/token tests.

**Completion criteria:** not just a passing allow test. The suite must catch mis-exposed endpoints, bypassed filter chains, inactive method security, and excessive response payloads or side effects.

## 12. Key Takeaways

A `200` status is only part of the evidence. It does not tell you whether the request traversed the right filter chain, whether matchers picked the right rule, whether method security executed, or whether the response leaked privileged data.

A trustworthy test suite pairs allow and deny cases, verifies test wiring, checks responses and appropriate side effects, and stays sensitive to removed security rules. Use `MockMvc` for Servlet, `WebTestClient` with the matching security configurer for Reactive, and invoke protected Spring beans for method security.

Conclusions must rest on evidence that **the policy was enforced properly and a change weakening the policy makes tests fail**, not merely on a single success status.
