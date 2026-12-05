# Combining Assertions on Status, Body, Headers, and Security State

> **Chapter:** Testing Strategies  
> **Module:** `SPRING_SECURITY_TESTING` — verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson uses `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mock JWT/OAuth2/OIDC identities.

## 1. Why Is a Status Code Alone Not Enough?

A security test often begins with an assertion like `status().isForbidden()` or `expectStatus().isUnauthorized()`. That is an important signal, yet it answers only part of the question: which status did the request receive?

For example, `GET /api/reports` returning `403` may be the right result when a user lacks `REPORT_READ`. Yet the exact same status can also appear because:

- A POST request was blocked by the CSRF filter before authorization rules ran.
- The user had sufficient permission, yet the URL matcher or HTTP method was wrong.
- A custom access-denied handler returned `403` for an unrelated business error.
- The controller or service already ran, read sensitive data, and then threw an error.
- The response body accidentally contained report data despite a `403` status.

A trustworthy test must combine multiple kinds of evidence:

1. **Status:** does the HTTP decision match the contract?
2. **Body:** does the response contain only permitted data and leak no forbidden data?
3. **Headers:** are challenge, redirect, cache policy, security headers, and CORS configured properly?
4. **Security state:** under which principal/authorities was the request processed; anonymous, authenticated, or denied?
5. **Side effects:** were the service, repository, gateway, or event publisher invoked when the request was blocked?

```text
Security test result
  = HTTP decision
  + response representation
  + protocol/security metadata
  + authenticated identity state
  + observable side effects
```

Not every test must assert every dimension. Choose assertions based on the risk and goal of each case. For a simple public endpoint, status and body may suffice. For an API holding personal data or write operations, also verify data, security state, and side effects.

## 2. Defining the Response Contract Before Writing Assertions

Suppose the reporting API has these rules:

- `GET /public/status` allows anonymous access.
- `GET /api/reports` requires authority `REPORT_READ`.
- `POST /api/reports/export` requires `REPORT_EXPORT` and valid CSRF on the session/cookie branch.
- `GET /partner/reports` requires a valid Bearer JWT with scope `reports.read`.
- The API uses an HTTP Basic or Bearer entry point returning `401` when unauthenticated; an authenticated principal lacking permission receives `403`.

A minimal contract:

| Scenario | Example Status | Body | Headers / Security State |
|---|---:|---|---|
| Anonymous hitting Basic-protected API | `401` | No report | `WWW-Authenticate: Basic`; unauthenticated |
| User with `REPORT_READ` | `200` | Report within allowed scope | Authenticated with the right principal |
| User missing `REPORT_READ` | `403` | No report content | Authenticated; preserves exact identity |
| Valid JWT missing scope | `403` | No partner data | Bearer authentication succeeded |
| Expired/bad-signature JWT | `401` | No data | Decoder rejects; no authenticated principal created |
| POST missing CSRF | `403` | No export confirmation | Token rejected; export does not run |
| Successful form login | Typically `302` | Usually no body needed | `Location` per config; session/cookie created |

Statuses and headers in the table are examples for the chosen configuration. Form login may redirect; APIs may use a different handler; resource-hiding apps may return `404` instead of `403`. Document the application's real contract rather than imposing one status across every system.

### One Response May Need Multiple Assertions

For an anonymous request hitting a Basic API, evidence can include:

- HTTP status is `401`.
- `WWW-Authenticate` header indicates a Basic challenge.
- Response contains no report data.
- Security context has no authenticated principal.
- Report-reading service is never invoked.

Each assertion protects a different property. Asserting `401` alone does not catch a leaking body or an invoked service.

## 3. Asserting the Status for the Right Denial Type

Common statuses:

| Status | Common Meaning | Question to Verify |
|---|---|---|
| `200 OK` | Read/processing succeeded | Right data, right principal, and right scope? |
| `201 Created` | Resource creation succeeded | Do Location/body identify the new resource? |
| `204 No Content` | Succeeded with no response body | Did the resource actually update properly? |
| `302 Found` | Redirect, common in form login | Is `Location` the right target page? |
| `401 Unauthorized` | No valid authentication yet | Is the challenge/redirect per the entry point? |
| `403 Forbidden` | Authenticated but disallowed, or rejected by CSRF | Was the rejecting layer identified properly? |
| `404 Not Found` | Does not exist or intentionally hides resource | Does it avoid disclosing resource existence? |
| `405 Method Not Allowed` | HTTP method not supported by endpoint | Does `Allow` header list valid methods? |
| `409 Conflict` | Business-state conflict | Does data stay unchanged after failed operation? |

`401` and `403` are not interchangeable across all contracts. An anonymous request may be redirected `302` in a form-login app. Another tenant's resource may return `404` to avoid leaking existence. A POST missing CSRF may return `403` before business permissions are evaluated.

### Example Status Assertions with MockMvc

```java
mvc.perform(get("/api/reports"))
    .andExpect(status().isUnauthorized());

mvc.perform(get("/api/reports")
        .with(user("binh").authorities(
            new SimpleGrantedAuthority("ORDER_READ"))))
    .andExpect(status().isForbidden());

mvc.perform(get("/api/reports")
        .with(user("an").authorities(
            new SimpleGrantedAuthority("REPORT_READ"))))
    .andExpect(status().isOk());
```

### Example Status Assertions with WebTestClient

```java
client.get().uri("/api/reports")
    .exchange()
    .expectStatus().isUnauthorized();

client.mutateWith(mockUser("binh")
        .authorities(new SimpleGrantedAuthority("ORDER_READ")))
    .get().uri("/api/reports")
    .exchange()
    .expectStatus().isForbidden();

client.mutateWith(mockUser("an")
        .authorities(new SimpleGrantedAuthority("REPORT_READ")))
    .get().uri("/api/reports")
    .exchange()
    .expectStatus().isOk();
```

Both snippet groups assume the corresponding security filter chain is loaded and active. `user()`/`mockUser()` mock identity to test authorization; they do not verify real passwords or tokens.

## 4. Asserting Body: Right Data and No Data Leakage

A success status does not guarantee a right body. A user with `REPORT_READ` might receive another tenant's report; a controller might serialize undisclosed internal fields. Conversely, a denial status whose body still contains sensitive data is also a security bug.

### 4.1. Verifying Success Bodies

Suppose the API returns JSON:

```json
{
  "reportId": "R-100",
  "tenant": "acme",
  "total": 125000,
  "currency": "VND"
}
```

MockMvc:

```java
mvc.perform(get("/api/reports/R-100")
        .with(user("an").authorities(
            new SimpleGrantedAuthority("REPORT_READ"))))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON))
    .andExpect(jsonPath("$.reportId").value("R-100"))
    .andExpect(jsonPath("$.tenant").value("acme"))
    .andExpect(jsonPath("$.total").value(125000))
    .andExpect(jsonPath("$.currency").value("VND"));
```

WebTestClient:

```java
client.mutateWith(mockUser("an")
        .authorities(new SimpleGrantedAuthority("REPORT_READ")))
    .get().uri("/api/reports/R-100")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON)
    .expectBody()
    .jsonPath("$.reportId").isEqualTo("R-100")
    .jsonPath("$.tenant").isEqualTo("acme")
    .jsonPath("$.total").isEqualTo(125000);
```

These assertions prove the returned content matches the fixture and contract. When data can vary, seed deterministic fixtures in the test rather than hardcoding environment-dependent values.

### 4.2. Verifying the Body Contains No Forbidden Data

For a user lacking permission, in addition to `403`, check that the response contains no confidential fields:

```java
mvc.perform(get("/api/reports/R-100")
        .with(user("binh").authorities(
            new SimpleGrantedAuthority("ORDER_READ"))))
    .andExpect(status().isForbidden())
    .andExpect(content().string(not(containsString("125000"))))
    .andExpect(jsonPath("$.customerEmail").doesNotExist());
```

If the denial response has an empty body or error JSON, assertions must fit the real contract. Do not apply JSONPath to a non-JSON response. Checking that a known secret string does not appear can help, though verifying the error schema/representation and critical sensitive fields is better.

A worthwhile denial test should check:

- No names, emails, account numbers, report content, or unauthorized tenant data.
- No metadata allowing inference of a hidden resource, if policy requires hiding it.
- Error responses contain no stack traces, SQL, tokens, or internal configuration details.

Avoid overly broad assertions like “body is not empty” for every error response; error messages can be helpful while still needing to leak no sensitive information.

### 4.3. Verifying Right Subject and Data Scope

If principal `an` belongs to tenant `acme`, the returned body must belong to that tenant. A `200` status test that skips checking tenant can miss IDOR/BOLA or tenant-isolation bugs.

Create at least two records in different tenants and explicitly assert the returned resource. If the API returns a list, check that every element lies within the permitted scope, not just the first element.

## 5. Asserting Headers: Challenges, Redirects, and Security Policy

Headers are part of the HTTP contract. Some headers tell the client how to proceed, some restrict browser behavior, and some reflect security policy.

| Header | When to Check | Notes |
|---|---|---|
| `WWW-Authenticate` | API requiring Basic/Bearer authentication | Challenge must match configured mechanism |
| `Location` | Form login or redirect | Target URL matches contract |
| `Content-Type` | JSON, HTML, problem response | Format matches body |
| `Cache-Control` | Responses containing sensitive data | Verify cache policy per config |
| `X-Content-Type-Options` | Browser hardening | E.g., `nosniff` if config requires |
| `X-Frame-Options` | Clickjacking protection | May be `DENY`/`SAMEORIGIN` or CSP frame-ancestors |
| `Strict-Transport-Security` | HTTPS deployment | Check only on HTTPS requests with HSTS enabled |
| `Content-Security-Policy` | Browser content policy | Check application-specific directives |
| `Access-Control-Allow-Origin` | CORS response/preflight | Granted only to allowed origins |
| `Allow` | Unsupported method | Lists methods permitted by endpoint |

Do not assert a header merely because it appears in Spring Security defaults. Headers may be customized or disabled by profile; HSTS also depends on the request being recognized as HTTPS.

### 5.1. Basic Challenge for Anonymous Requests

```java
mvc.perform(get("/api/reports"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
        HttpHeaders.WWW_AUTHENTICATE,
        startsWith("Basic")));
```

For Bearer APIs, the challenge may carry scheme `Bearer` and parameters like `error` depending on the case. Assert the required contract parts rather than comparing the entire header string if parameter ordering is not guaranteed.

### 5.2. Form Login Redirects

```java
mvc.perform(get("/admin/reports"))
    .andExpect(status().is3xxRedirection())
    .andExpect(redirectedUrlPattern("**/login"));
```

This example fits a form-login app whose entry point redirects anonymous users to the login page. If the app uses a context path or custom login URL, adjust the matcher to match the contract. For REST APIs, redirecting to an HTML login page may be wrong if clients expect `401`.

### 5.3. Security Headers

```java
mvc.perform(get("/public/status"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "X-Content-Type-Options", "nosniff"));
```

Keep this assertion only if the header is an application configuration requirement. For HSTS, send the request over HTTPS or simulate a secure-marked request appropriately; plain HTTP requests are insufficient to conclude HSTS is broken if configured only for secure requests.

### 5.4. CORS Preflight

A browser preflight is typically `OPTIONS` with `Origin` and `Access-Control-Request-Method`. Tests should check both an allowed origin and a forbidden origin:

```java
mvc.perform(options("/api/reports")
        .header(HttpHeaders.ORIGIN, "https://console.example.test")
        .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
        "https://console.example.test"));
```

This example assumes that origin is declared as allowed and CORS configuration is applied to the security chain. For disallowed origins, assert the absence of a matching allow-origin header; status may depend on CORS configuration and how the server handles preflight. CORS does not replace authorization: a non-browser client can still call the API, so permission rules must be tested separately.

## 6. Asserting the Request's Security State

An authorization test needs to know which principal and authorities the request is executing under. Asserting status alone is sometimes not enough to tell at which step a request was rejected.

### 6.1. SecurityMockMvcResultMatchers

`spring-security-test` provides matchers for the request's authentication state:

- `authenticated()`: the request was processed under a valid authentication in the test.
- `unauthenticated()`: the request was not authenticated.
- You can chain username, roles, or authorities matchers to verify the principal per contract.

Example:

```java
mvc.perform(get("/api/reports")
        .with(user("an").authorities(
            new SimpleGrantedAuthority("REPORT_READ"))))
    .andExpect(status().isOk())
    .andExpect(authenticated().withUsername("an")
        .withAuthorities(
            new SimpleGrantedAuthority("REPORT_READ")));

mvc.perform(get("/api/reports"))
    .andExpect(status().isUnauthorized())
    .andExpect(unauthenticated());
```

For a user lacking permission:

```java
mvc.perform(get("/api/reports")
        .with(user("binh").authorities(
            new SimpleGrantedAuthority("ORDER_READ"))))
    .andExpect(status().isForbidden())
    .andExpect(authenticated().withUsername("binh")
        .withAuthorities(
            new SimpleGrantedAuthority("ORDER_READ")));
```

Key point: a `403` request can still carry a valid authentication. The `authenticated()` assertion distinguishes “authenticated yet denied” from “no identity”. This matcher checks security state inside the test request; it does not prove passwords or JWT signatures were verified for real if the principal was created via a helper.

### 6.2. SecurityContext in Servlet

In Servlet, `SecurityContextHolder` typically supplies the context during request processing; persisting context across requests/sessions depends on `SecurityContextRepository` and application configuration.

Do not inspect a static/thread-local variable outside the request lifecycle and conclude session persistence works. Instead:

- Use `authenticated()`/`unauthenticated()` for the authentication state of the current request.
- When testing sessions, perform a real login, retain the session/cookie, and send a follow-up request.
- When testing logout, send a logout request per configuration and verify the old session can no longer access protected endpoints.

### 6.3. SecurityContext in Reactive

WebFlux uses `ReactiveSecurityContextHolder` and the Reactor context. Do not assume ThreadLocal-based `SecurityContextHolder` reflects the principal inside a Reactive pipeline.

A profile endpoint might read the principal from the reactive context to return the display username:

```java
@RestController
class CurrentUserController {

    @GetMapping("/api/me")
    Mono<Map<String, String>> me() {
        return ReactiveSecurityContextHolder.getContext()
            .map(context -> Map.of(
                "username",
                context.getAuthentication().getName()));
    }
}
```

Test with `WebTestClient`:

```java
client.mutateWith(mockUser("an")
        .authorities(new SimpleGrantedAuthority("REPORT_READ")))
    .get().uri("/api/me")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.username").isEqualTo("an");
```

This illustrates how a handler consumes the security context; in real applications, do not expose all authorities or sensitive claims on an endpoint just for testing. Verify the principal inside the service/handler or via a publicly designed profile response.

## 7. Asserting Cookies, Sessions, and Redirects in a Login Journey

With form login, status `302` alone does not prove the user logged in successfully. Verify:

- Redirect points to the right destination page.
- Security context holds the expected principal.
- Session/cookie is created as configured.
- A subsequent request using that session accesses protected resources.
- Logout or session expiration causes subsequent requests to lose authentication.

A Servlet example using the default `/login` endpoint and default `username`/`password` parameters; adapt to actual configuration:

```java
MvcResult login = mvc.perform(post("/login")
        .param("username", "an")
        .param("password", "correct-password")
        .with(csrf()))
    .andExpect(status().is3xxRedirection())
    .andExpect(authenticated().withUsername("an"))
    .andReturn();

MockHttpSession session =
    (MockHttpSession) login.getRequest().getSession(false);

assertThat(session).isNotNull();

mvc.perform(get("/admin/reports").session(session))
    .andExpect(status().isOk())
    .andExpect(authenticated().withUsername("an"));
```

This snippet assumes login succeeds, CSRF is enabled, session-based security context is configured, and user `an` has access to `/admin/reports`. If the app uses a stateless session policy or custom security context repository, carrying identity across requests will differ.

Session cookies can be asserted via response cookies when testing against a real HTTP server or supporting container. Do not hardcode cookie name `JSESSIONID` if the app renames it or uses a different session cookie. What matters is that the cookie/session is genuinely reused on the next request.

To test logout, send a request to the logout endpoint with the active session and a CSRF token if logout requires it; then use the old session/cookie to access a protected resource and verify the request is no longer authenticated. A test that asserts only the redirect after logout without probing the old session has not proved the session was invalidated.

## 8. Asserting CSRF Alongside Permissions and Side Effects

CSRF is an independent request condition. When testing permissions on POST/DELETE on a session/cookie branch, supply a valid token so permission is the sole varying variable. When testing CSRF, keep user and authority sufficient so the request could proceed if the token were valid.

Servlet:

```java
@Test
@WithMockUser(username = "an", authorities = "REPORT_EXPORT")
void authorizedExportWithCsrfSucceeds() throws Exception {
    mvc.perform(post("/api/reports/export")
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"format\":\"CSV\"}"))
        .andExpect(status().isAccepted())
        .andExpect(header().string("X-Export-Status", "queued"));
}

@Test
@WithMockUser(username = "an", authorities = "REPORT_EXPORT")
void missingCsrfIsRejectedAndExportIsNotQueued() throws Exception {
    mvc.perform(post("/api/reports/export")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"format\":\"CSV\"}"))
        .andExpect(status().isForbidden());

    verifyNoInteractions(exportService);
}
```

This example assumes an accepted export returns `202 Accepted` and header `X-Export-Status`. If the real handler returns a different status, update per contract. The denied case verifies the service is never called, catching bugs where requests travel too far before rejection.

Reactive uses `mutateWith(csrf())` for requests with a valid token. For missing-token cases, omit the CSRF helper:

```java
client.mutateWith(mockUser("an")
        .authorities(new SimpleGrantedAuthority("REPORT_EXPORT")))
    .post().uri("/api/reports/export")
    .bodyValue(Map.of("format", "CSV"))
    .exchange()
    .expectStatus().isForbidden();
```

Also verify side effects using mock collaborators or integration data. A `403` status alone does not guarantee the export queue received no command if application code has misordered processing.

## 9. JWT: Status, Body, Headers, and Authentication State

For a Bearer resource server, assertions should distinguish:

| Scenario | Status | Header | Security State | Body |
|---|---:|---|---|---|
| No token | `401` | Bearer challenge per config | Unauthenticated | No data |
| Bad-signature/expired token | `401` | Challenge/error per handler | No authenticated principal | No information leaked |
| Valid token missing scope | `403` | Possibly no new challenge | Authenticated with insufficient authorities | No data |
| Valid token with right scope | `200` | Right Content-Type | Authenticated with mapped scopes | Data within scope |

Mock JWT test:

```java
mvc.perform(get("/partner/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk())
    .andExpect(authenticated());

mvc.perform(get("/partner/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.write"))))
    .andExpect(status().isForbidden())
    .andExpect(authenticated());
```

These two cases prove authorization under pre-built authorities. They do not prove signature, issuer, audience, or expiration. To test invalid tokens, send a Bearer token through the real decoder and assert `401` along with appropriate body/headers.

If the response includes a standard OAuth2 error, assert the error code per contract while avoiding brittle coupling to unstable implementation details. Never echo raw tokens or sensitive claims into error bodies or logs.

## 10. Asserting Side Effects and Data State

For data-mutating operations, response status is only half the contract. A denied request must leave data and related systems in a safe state.

Example `DELETE /api/orders/42` denied because the user is not the order owner:

```java
@Test
@WithMockUser(username = "binh", authorities = "ORDER_DELETE")
void anotherOwnerCannotDeleteOrder() throws Exception {
    // Fixture: order 42 belongs to an.
    mvc.perform(delete("/api/orders/42")
            .with(csrf()))
        .andExpect(status().isForbidden());

    assertThat(orderRepository.findById(42L)).isPresent();
    verifyNoInteractions(orderDeletionGateway);
}
```

This is an integration test example; the repository must be seeded with an order owned by `an`, while the mocked gateway verifies no external deletion command is dispatched. If business logic uses an event publisher or queue, inspect the corresponding collaborator.

Types of side effects to consider:

- Records are not created, deleted, or updated when the request is denied.
- No domain events, messages, or webhooks are emitted.
- No payment/refund/export gateway is called.
- Counters are not incremented and false “success” audit entries are not written.
- No file/download stream is returned before permission checks complete.

In transactional tests, remember that assertions inside the same transaction may miss certain commit/flush issues. Choose a persistence-verification strategy aligned with how the application writes data.

## 11. Assertion Combination Table by Case Type

| Case | Status | Body | Headers | Security State | Side Effects |
|---|---|---|---|---|---|
| Anonymous hitting Basic API | `401` | No report | `WWW-Authenticate` Basic | Unauthenticated | Service not called |
| Authorized user reading report | `200` | Right report/tenant | JSON content type | Authenticated with right user/authority | Service called |
| User lacking permission | `403` | No sensitive data | Per error contract | Authenticated, lacking authority | Service not called |
| Expired JWT | `401` | Error leaks no token | Bearer challenge per config | No authenticated principal | Controller/service does not run |
| Successful form login | `302` | Usually empty | Right `Location` | Authenticated | Session/cookie created |
| POST missing CSRF | `403` | Error per contract | Possible cache headers | Principal may still be authenticated | Export/refund does not run |
| Resource in wrong tenant | `403`/`404` | Does not leak resource | Per contract | Authenticated right user | Does not read/write across tenants |
| Unsupported method | `405` | Error per contract | `Allow` | May be authenticated | Business handler does not run |

Not every test needs all five columns. The table serves as a checklist so high-risk evidence is not forgotten. Pick the minimal assertions sufficient to distinguish causes.

## 12. Avoiding Brittle Assertions and False Conclusions

**Comparing an entire error body verbatim** can break tests when messages are localized or reworded. Prefer asserting error codes/schemas and the absence of sensitive data.

**Hardcoding default headers** can couple tests to profiles or framework versions. Assert values specified in the application's contract; for HTTPS-only headers, use a secure request.

**Checking status alone** misses body leaks, wrong principals, cross-tenant responses, or executed side effects.

**Using the `authenticated` matcher with a mock principal and claiming login succeeded** overreaches. The matcher proves authentication state within the test request; whether credentials were verified for real depends on how the principal was constructed.

**Inspecting `SecurityContext` via ThreadLocal after a request finishes** can fail because the context is cleared at lifecycle end. Use matchers inside the request or send a follow-up request with a real session/cookie.

**Using the same `403` assertion for every cause** leaves unclear whether the test checks authorization, CSRF, tenant policy, or business state. Craft fixtures so only one condition is intentionally wrong, and assert security state and side effects as well.

**Asserting HSTS in plain HTTP tests** can cause false failures. HSTS applies over HTTPS; tests need a secure-marked request or an appropriate HTTPS setup.

**CORS is not authorization.** An accepted preflight does not mean a user has permission to read data. CORS tests and authority tests must be independent.

## 13. Workflow for Writing a Multi-Dimensional Security Test

When adding endpoint `GET /api/invoices/{id}`, follow these steps:

1. **Record the contract:** what anonymous receives; which owner and authority are allowed; which status denies wrong-tenant users.
2. **Create fixtures:** two invoices with different owners/tenants, an authorized principal, and an unauthorized principal.
3. **Choose identity setup:** use `@WithMockUser`/`user()` to test authorization; use real login/credentials when authentication is the target.
4. **Assert status:** matching entry point, access-denied handler, and contract.
5. **Assert body:** exact invoice when allowed; no invoice data when denied.
6. **Assert headers:** challenge, content type, cache/security headers, or CORS if required.
7. **Assert security state:** right authenticated principal and authorities; anonymous requests have no authenticated principal.
8. **Assert side effects:** queries do not run when blocked; writes do not mutate data.
9. **Check control pairs:** authorized user allowed; unauthorized user denied; vary a single variable to explain the difference.

Test names can capture the full contract:

```text
anonymousRequest_returns401AndNoReport
reportReader_returns200WithExpectedTenantData
authenticatedUserWithoutReportAuthority_returns403
wrongBasicPassword_returns401AndUnauthenticated
forbiddenDelete_doesNotChangeOrder
formLogin_successRedirectsAndPersistsSession
expiredJwt_returns401WithoutCallingService
```

## 14. Exercise: Completing Assertions for a Payment API

The application exposes these endpoints:

- `GET /api/payments/{id}`: same-tenant users with `PAYMENT_READ` may view.
- `POST /api/payments/{id}/refund`: same-tenant users with `PAYMENT_REFUND` may refund when payment is in `SETTLED` status; web sessions enable CSRF.
- `GET /partner/payments`: Bearer JWT requires scope `payments.read`.
- The API returns a custom JSON error schema with a correlation ID in the header.

**Tasks:**

1. Write the anonymous payment-read case: assert status, challenge header, no payment data in body, and service not invoked.
2. Write the authorized user case: assert status, content type, payment ID, tenant, and security principal.
3. Write the authenticated user lacking `PAYMENT_READ` case: assert `403`, no account numbers leaked in body, principal still authenticated, and service not invoked.
4. Write the refund missing CSRF case: assert `403` and payment remains `SETTLED`; then add a case lacking permission with valid CSRF to prove authorization separately.
5. Write the valid/missing JWT scope cases: assert status and body; explain why `mockJwt()` does not prove signature/expiration.
6. Write the expired-token case through a real decoder: assert `401`, body matching error schema, no data, and refund/report service does not run.
7. Verify the correlation ID is preserved in the response per contract; do not assert a fixed random value if the system generates a new ID per request.

**Completion criteria:** Every test must answer: is the status right, is the body right/non-leaking, which headers belong to the contract, which principal/authorities does the request carry, and did the system perform any side effects? Combining that evidence makes the test suite fully describe how Spring Security protects an HTTP request rather than merely recording a status number.
