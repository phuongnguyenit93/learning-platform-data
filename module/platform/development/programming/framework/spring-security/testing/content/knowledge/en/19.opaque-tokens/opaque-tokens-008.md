# Timeouts, HTTP Errors, and Invalid Introspection Responses

In the **Opaque token** chapter of the **SPRING_SECURITY_TESTING** module, learners need to verify what happens when an application protecting HTTP relies on **token introspection** but the external authentication service responds slowly, returns an HTTP error code, or sends data violating the contract. These are critical real-world scenarios: an API must never grant access simply because it cannot reach the introspection server, while also distinguishing a token **confirmed invalid** from an authentication system **temporarily unable to validate the token**.

The goal of this lesson is to build authentication and authorization test cases on both **Servlet/MockMvc** and **Reactive/WebTestClient**, using `spring-security-test`, `SecurityContext`, and test-only dummy tokens. Examples separately examine the impact of timeouts, HTTP 4xx/5xx, malformed JSON, and missing/invalid `active` fields. At the same time, the lesson clarifies when `opaqueToken()`/`mockOpaqueToken()` helpers are appropriate and when requests must pass through a real introspector.

## 1. Where does introspection sit in the authentication process?

An opaque access token is usually a string carrying no information that a resource server can decode and verify on its own like a JWT. Upon receiving a bearer token, the resource server sends it to the authorization server's **introspection endpoint**. Per RFC 7662, the introspection response includes an `active` boolean indicating whether the token is currently valid according to the issuing server. When `active: true`, the response may contain `sub`, `scope`, `client_id`, `exp`, `aud`, and other metadata for the resource server to build the principal and authorities.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant R as Resource server
    participant I as Introspection endpoint
    C->>R: GET /api/orders, Authorization: Bearer opaque-token
    R->>I: POST /introspect, token=opaque-token
    alt active=true, sufficient permissions
        I-->>R: 200 JSON {active: true, scope: ...}
        R-->>C: 200 OK
    else active=false
        I-->>R: 200 JSON {active: false}
        R-->>C: 401 Unauthorized (typical)
    else network error, timeout, or invalid response
        I--xR: Cannot obtain reliable introspection result
        R-->>C: Refuse to proceed; status per configured error handling
    end
```

Note the two different HTTP legs:

- **Client → Resource server:** where API tests assert statuses 401, 403, 2xx, or service errors.
- **Resource server → Introspection endpoint:** where 200/400/401/429/500/503 codes, timeouts, body, and headers are inspected. A `401` at the **introspection endpoint** may indicate invalid credentials of the *resource server* toward the authorization server; it **does not automatically mean** the client's bearer token is invalid.

A valid token introspection is typically HTTP 200 with JSON like:

```json
{
  "active": true,
  "sub": "fixture-reader",
  "scope": "orders.read",
  "client_id": "resource-api-test"
}
```

An inactive token is expressed per RFC 7662 by a successful HTTP 200 response containing `active: false`:

```json
{
  "active": false
}
```

Token values, client IDs, and principal names in this lesson are fixtures only; never use real access tokens, client secrets, cookies, or accounts taken from a deployed environment.

## 2. Classifying the errors to test

| Output from introspection endpoint | Proper interpretation | Safe behavior to verify |
| --- | --- | --- |
| HTTP 200, JSON `active: true`, matching scope | Token is active, returned metadata for authorization | Endpoint is allowed to execute if all other authn/authz conditions also pass |
| HTTP 200, JSON `active: false` | Authorization server confirms token is inactive | Do not create an authenticated principal; typically returns 401 at the API |
| HTTP 200, `active: true` but missing required scope | Identity exists, lacks permission for the resource | Typically returns 403 when principal is accepted but lacks authority |
| Unreachable, DNS failure, connection refused | Introspection is unavailable | Do not treat token as valid; return error matching operational policy |
| Connect timeout or read/response timeout | No reliable introspection result within the time budget | Do not execute protected endpoint; do not hang indefinitely |
| Introspection HTTP 400 or 401 | May be a malformed introspection request or resource server failed to authenticate to the endpoint | Do not treat as `active: false`; investigate URI/credential config and deny access |
| Introspection HTTP 429 | Endpoint is rate-limiting | Do not bypass authentication; may return temporary error and apply bounded retry/backoff at the right layer |
| Introspection HTTP 500/502/503/504 | Identity infrastructure server or gateway failure | Never default to granting access; record dependency failure and avoid turning outages into successes |
| HTTP 200, malformed JSON, empty body, or unexpected `Content-Type` | Cannot parse response per contract | Do not construct a principal from unverified data |
| HTTP 200, missing `active` or wrong type for `active` | Response does not match expected introspection shape | Never assume `active: true`; test the actual parser/validator and deny if unverifiable |

**Fail closed** means preventing requests from reaching protected business logic when authentication has not succeeded. Failing closed **does not require every failure to return the same 401 code**. An introspection timeout/5xx is a dependency outage, fundamentally different from a revoked-token response. An API may use dedicated exception handling to represent temporary failures, such as 503, as long as it refuses to execute the protected resource and honors its security contract.

### Why distinguish 401, 403, and introspection errors?

- **401 at the API:** request lacks an accepted bearer token; e.g., no token sent or introspection returned `active: false`.
- **403 at the API:** token was accepted and authenticated, but the principal lacks the authority to access the protected URL or method.
- **Dependency failure at the API:** resource server could not determine whether the token is valid because introspection timed out, returned 5xx, or sent invalid data. The status returned to the client depends on how `OpaqueTokenIntrospector`, filters, and exception handlers in your Spring Security version/configuration interact; test explicitly rather than hardcoding a presumed default.

Never "fix" timeouts by skipping introspection or letting all bearer tokens pass. If an introspection caching strategy exists, the cache must have explicit expiration, revocation, and failure policies; never automatically fall back to stale `active: true` entries when the authorization server is unreachable.

## 3. Testing levels in Spring Security

| Goal | Tool | Scope proven |
| --- | --- | --- |
| Check permissions of an authenticated principal | `MockMvc` with `opaqueToken()` or `WebTestClient` with `mockOpaqueToken()` | `hasAuthority` rules, `@PreAuthorize`, authority/claim checks at HTTP and app layers |
| Test `OpaqueTokenIntrospector` per response | HTTP stub/mock server or `MockRestServiceServer` attached to the introspection client | Handling `active`, payloads, HTTP status codes, bad data, and transport errors in the introspector |
| Test both filter chain and parser/introspector | `MockMvc`/`WebTestClient` sending `Authorization: Bearer ...` to app with real introspector pointing to stub | HTTP authentication/authorization and status codes when dependency fails |
| Test real timeouts | Stub with controlled delay + HTTP client configured with finite connect/read/response timeouts | Timeouts are enforced and requests fail within the expected wait bound |
| Integration test with authorization server | Isolated provider sandbox, test accounts/secrets | Integration contract, mTLS/client authentication if any; independent of production |

`SecurityMockMvcRequestPostProcessors.opaqueToken()` and `SecurityMockServerConfigurers.mockOpaqueToken()` create an **already-authenticated** opaque token state. They never send a POST introspection request, so they cannot test timeouts, HTTP 500s, or malformed JSON from the introspection endpoint. `@WithMockUser` is likewise only useful for post-authentication logic and does not trigger introspection. When the goal is to test real introspection errors, send a Bearer header and keep the path to the introspector active in the test configuration.

## 4. Servlet: configuring the resource server and testing authorization independently

Illustrative configuration for an API allowing only the `SCOPE_orders.read` authority:

```java
@Configuration
class OrderSecurityConfig {

    @Bean
    SecurityFilterChain orderSecurityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

This is a Servlet configuration using Spring Security 6 lambda DSL style. An `OpaqueTokenIntrospector` must be provided (via suitable Boot configuration or a custom bean). With `spring-security-test`, fast tests check policies without depending on the introspection endpoint:

```java
@Test
void aReaderWithScopeCanAccessOrders() throws Exception {
    mockMvc.perform(get("/api/orders")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read"))))
        .andExpect(status().isOk());
}

@Test
void aReaderWithoutScopeIsForbidden() throws Exception {
    mockMvc.perform(get("/api/orders")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_profile.read"))))
        .andExpect(status().isForbidden());
}
```

These snippets are test methods in a class that already has `MockMvc`, a controller at `GET /api/orders`, the security filter chain, and matching static imports. `opaqueToken()` comes from `SecurityMockMvcRequestPostProcessors`. These tests can verify 200/403, but **cannot prove that a request waiting on introspection times out**.

To test that, create a separate integration test sending a bearer token like a real client:

```java
mockMvc.perform(get("/api/orders")
        .header(HttpHeaders.AUTHORIZATION,
            "Bearer fixture-token-inactive"))
    .andExpect(status().isUnauthorized());
```

The 401 assertion is meaningful when the test's introspector actually receives `fixture-token-inactive` and returns `active: false` per RFC 7662. Never add `opaqueToken()` to this same request: doing so bypasses the very path you want to verify.

## 5. Building an HTTP stub for introspection to reproduce each response

An HTTP stub such as MockWebServer or WireMock lets you control **status, content type, body, and latency** precisely. Below are responses you can enqueue on a mock server in tests, independent of real accounts and tokens:

```java
// HTTP 200: token is active and has the order-reading scope.
new MockResponse()
    .setResponseCode(200)
    .addHeader("Content-Type", "application/json")
    .setBody("""
        {"active":true,"sub":"fixture-reader","scope":"orders.read"}
        """);

// HTTP 200: token has been revoked or is invalid.
new MockResponse()
    .setResponseCode(200)
    .addHeader("Content-Type", "application/json")
    .setBody("{\"active\":false}");

// HTTP 503: introspection service is temporarily unavailable.
new MockResponse()
    .setResponseCode(503)
    .addHeader("Content-Type", "application/json")
    .setBody("{\"error\":\"temporarily_unavailable\"}");

// HTTP 200: JSON violates contract (active is not a boolean).
new MockResponse()
    .setResponseCode(200)
    .addHeader("Content-Type", "application/json")
    .setBody("{\"active\":\"true\"}");
```

The examples use `okhttp3.mockwebserver.MockResponse` (a test dependency). These are **independent fixtures**; when running, `server.enqueue(response)` exactly one response before the request under test. Do not enqueue four responses in one test and assume every request gets the first response. Avoid running tests in parallel if they share a server queue without isolation.

### Wiring the application to dummy URLs and credentials

Example **test profile** configuration when using Spring Boot's opaque-token resource server properties:

```properties
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=http://127.0.0.1:9999/introspect
spring.security.oauth2.resourceserver.opaquetoken.client-id=fixture-resource-client
spring.security.oauth2.resourceserver.opaquetoken.client-secret=fixture-secret-only
```

Port `9999` is illustrative only; in real tests, bind the dynamic port from the mock server via `@DynamicPropertySource` or equivalent configuration to avoid port conflicts. `client-secret` here is a dummy test string granting no access to any deployed authorization server. If the application declares its own `OpaqueTokenIntrospector` bean, verify that the bean actually reads the URI and credentials from test configuration; setting properties while the bean still hits a production URL means the test is not isolated.

### Checking that the HTTP introspection request was sent properly

Beyond API status, capture the request on the mock server and verify key traits of the **HTTP request to the introspection endpoint**:

1. Method is `POST` to the configured mock URI.
2. Body is `application/x-www-form-urlencoded` and has parameter `token` containing the exact fixture string.
3. The resource server authenticates itself to the endpoint using the mechanism configured in the test (typically HTTP Basic; some systems use another client authentication method).
4. Never log or snapshot raw token values, secrets, or `Authorization` headers in test output; for diagnostics, log only header presence/name or masked values.
5. When introspection rejects or fails to return a trustworthy result, the protected controller **must not execute**.

Never assert against a Basic string containing a real `client-secret`; use only fixture credentials and compare carefully within the test environment. For introspection APIs using client authentication other than HTTP Basic, reproduce the provider's exact contract rather than assuming all systems match.

## 6. Timeouts: distinguishing connect waits from response-read waits

There are at least two timeout types to test when a resource server calls introspection:

- **Connect timeout:** the client cannot establish a TCP connection within the time limit. This differs from `connection refused`, where the peer immediately rejects the connection.
- **Read/response timeout:** the connection is established, but the server does not send a response (or finish sending it) within the configured limit.

Different HTTP clients may also have overall request timeouts, DNS timeouts, or connection-pool wait times. Do not configure only one timeout property and assume all waiting sources are bounded.

With a Servlet introspector using `RestTemplate`, you can build a dedicated `RestOperations` for tests with fixture credentials and finite timeouts:

```java
RestTemplate restTemplate = new RestTemplateBuilder()
    .basicAuthentication("fixture-resource-client", "fixture-secret-only")
    .connectTimeout(Duration.ofMillis(200))
    .readTimeout(Duration.ofMillis(300))
    .build();

OpaqueTokenIntrospector introspector =
    new NimbusOpaqueTokenIntrospector(
        "http://127.0.0.1:9999/introspect", restTemplate);
```

This example uses Spring Boot 3 and Spring Security 6 APIs where a constructor takes `RestOperations`; builder/implementation names can vary across versions. On newer versions or custom introspectors, apply the corresponding timeout policy to the actual HTTP client used by the bean. Do not configure timeouts on a `RestTemplate` that is not wired into the introspector and assume they take effect.

To reproduce a **read timeout**, the mock server can delay the body longer than the configured read timeout:

```java
MockResponse delayed = new MockResponse()
    .setResponseCode(200)
    .addHeader("Content-Type", "application/json")
    .setBody("{\"active\":true,\"scope\":\"orders.read\"}")
    .setBodyDelay(2, TimeUnit.SECONDS);

server.enqueue(delayed);
```

With `readTimeout = 300 ms`, this test aims to trigger a timeout before the client receives the full body. To test a server sending zero response bytes, use the mock server's header/response delay option. OS scheduling, DNS, thread scheduling, and HTTP client internals can introduce timing jitter; assert "no access granted" and the exception/status matching **configured policy**, and keep completion-time bounds wide enough to avoid flaky tests. Never use `Thread.sleep()` as a basis for validating token state.

### What must the test check on timeout?

With a syntactically valid bearer token whose introspection times out:

1. The request does not return 2xx for the protected resource.
2. The controller/service serving the resource is never called; no data writes or side effects occur from the unauthenticated request.
3. The timeout is recorded as a dependency failure, not turned into an `authenticated` identity with default permissions.
4. If the application defines mapping timeout errors to HTTP 503, the test explicitly asserts **503**. If using default mapping, assert the actual status/exception rather than mistakenly labeling every timeout as 401.
5. There is no infinite retry loop. If retries exist, retry only under a designed bounded policy and test it separately; an introspection outage must not multiply connections indefinitely.

## 7. HTTP 4xx/5xx errors from the introspection endpoint

Do not test only HTTP 500. Split diagnostics into at least three error groups:

**400/401:** Can result from a wrong introspection URL, malformed request body, or invalid resource server client authentication. In that case, the user's token **has not been successfully introspected**. Do not conclude it was revoked solely because a 401 came back on the server-to-server channel.

**429:** The endpoint is rate-limiting. Retrying immediately across many concurrent requests can amplify load. `Retry-After` may be respected if the system has an appropriate policy, combined with backoff and resource bounds. During the error window, do not let unauthenticated requests pass.

**500/502/503/504:** Identity infrastructure server/gateway failure. Verify consistent error responses, redacted logging, time bounds, and that the controller does not run. From a user's perspective, a temporary error code can reflect the cause better than "invalid token," though the exact mapping must be defined and tested in the application.

Example test matrix at the HTTP stub and application layers:

| Introspection stub | Mandatory assertion | Optional assertion if specified by application |
| --- | --- | --- |
| 400 | No principal granted, controller not executed | API error code and internal diagnostics for bad introspection request |
| 401 | Not conflated with `active: false`, no access granted | Alert on bad client authentication or introspection config |
| 429 | Business logic not executed, no infinite retries | Backoff and 503 / retry contract |
| 500 or 503 | Fail closed | Resource server 5xx status if an exception handler is configured |
| 200, `active: false` | No valid authentication | Resource server 401 |

Choose one fixed token fixture and vary **one** response factor per test. Changing token, URL, client credentials, and body simultaneously makes failures hard to diagnose.

## 8. Invalid JSON responses: syntax errors and semantic errors

An HTTP 200 response can still violate the contract. Key fixtures include:

```text
Empty body

{"active":          // JSON missing closing braces

{"active":"true"}   // active has wrong type: string instead of boolean

{"scope":"orders.read"} // missing active

[]                  // not a JSON object for introspection

{"active":null}     // active does not have a usable boolean value
```

Never build a principal based on "HTTP 200 means success" or "the `scope` field is present." Validate `active` against the contract and test parse/validation errors using the exact parser of your introspector. If the API receives `active: true` while other fields have invalid types, tests must prove the application does not grant authorities beyond verified data.

Some responses may be RFC-valid yet insufficient for **application-specific policy**. For instance, introspection returns `active: true` without `scope`; if the endpoint requires `SCOPE_orders.read`, the token may authenticate yet lack permission, resulting in 403. That differs from malformed JSON or missing `active`, which lacks enough data to verify token status. Keep tests for **validation**, **authentication**, and **authorization** distinct.

Depending on the Spring Security version and implementation (`NimbusOpaqueTokenIntrospector`, reactive implementation, or custom introspector), malformed types can raise different exceptions and map to different final HTTP responses. Tests should assert the key invariant of **denying access**, plus specific assertions matching the application's contract. For parser failures, do not silently rewrite the error into `active: false` if doing so masks data corruption issues.

## 9. Reactive: `WebTestClient` and `ReactiveOpaqueTokenIntrospector`

On WebFlux, the corresponding flow is `SecurityWebFilterChain` → bearer token authentication → `ReactiveOpaqueTokenIntrospector` → `Authentication` → authorization rules. For authorization tests with a mocked identity, `spring-security-test` provides `mockOpaqueToken()`:

```java
webTestClient.mutateWith(mockOpaqueToken()
        .authorities(new SimpleGrantedAuthority("SCOPE_orders.read")))
    .get().uri("/api/orders")
    .exchange()
    .expectStatus().isOk();

webTestClient.mutateWith(mockOpaqueToken()
        .authorities(new SimpleGrantedAuthority("SCOPE_profile.read")))
    .get().uri("/api/orders")
    .exchange()
    .expectStatus().isForbidden();
```

`mockOpaqueToken()` is a utility on `SecurityMockServerConfigurers` that creates a mocked authenticated principal in `WebTestClient`. It **does not trigger an introspection request**. When testing `active: false`, timeouts, or 5xx errors from introspection, wire a real `ReactiveOpaqueTokenIntrospector` pointing to an HTTP stub and send the Bearer header:

```java
webTestClient.get()
    .uri("/api/orders")
    .headers(headers -> headers.setBearerAuth("fixture-token-inactive"))
    .exchange()
    .expectStatus().isUnauthorized();
```

The command above expects 401 when the HTTP stub returns valid JSON `{"active":false}` and the resource server is configured for opaque tokens. For timeouts, the WebClient/HTTP client backing introspection must be configured with a finite **response timeout**, or a controlled timeout operator suited to reactive pipelines. Never use blocking operations to simulate a timeout inside a `Mono` on the event loop; simulate failures or delays using Reactor Test/HTTP stubs and assert no path grants access.

If building `WebTestClient` manually from the application context, enable the corresponding Spring Security integration, e.g., `.apply(springSecurity())`, so the filter chain participates. A green test when security filters are bypassed is a false positive.

## 10. Checking API responses and controlled error observability

A strong security test checks more than status codes. For every introspection failure scenario, confirm **the request never touches protected business logic** (e.g., via a mock/spy service or a counter in the test fixture). At the same time, keep errors diagnosable without exposing credentials or tokens:

| Information safe to record | Information to avoid logging verbatim |
| --- | --- |
| Error category: `connect_timeout`, `read_timeout`, `introspection_5xx`, `invalid_json` | Raw access token in headers or introspection POST body |
| Downstream HTTP status and rounded response duration | `Authorization: Basic ...`, client secret, refresh token |
| Test dependency/host name, non-sensitive correlation ID | Full SecurityContext or responses containing personal data |
| Retry count / circuit breaker transitions per policy | Production token snapshots in error reports or CI artifacts |

When simulating timeouts or HTTP 500s, never hit staging/production introspection services. Use local stubs, fixtures with no real access, and dynamic URIs so tests reproduce cleanly on other machines and in CI. Block unintended outbound calls if the test suite risks loading misconfigured network settings.

## 11. Practice exercise: building an introspection failure test suite

Suppose `GET /api/orders` requires `SCOPE_orders.read`. Create a minimal test endpoint, a `SecurityFilterChain` and an equivalent `SecurityWebFilterChain`, plus an HTTP mock server serving `/introspect` for each suite.

1. Send token `fixture-reader` to an introspection stub returning HTTP 200 with `active:true`, `scope:orders.read`. Verify the API returns 200 and the controller is invoked exactly once.
2. Change `scope` to `profile.read` while keeping `active:true`. Verify 403 and that the controller does not run.
3. Return HTTP 200 with `active:false`. Verify 401 and that the controller does not run.
4. Simulate a connect timeout and a read timeout longer than the configured limits. Verify the request terminates per the timeout policy, does not return 2xx, does not execute business logic, and does not retry infinitely.
5. Return HTTP 400, 401, 429, 500, and 503 in turn from the introspection endpoint. Record the exact status/exception of the application; verify none of the cases grant access and causes are classified properly.
6. Test an empty body, malformed JSON, missing `active`, wrong type for `active`, and wrong type for permission metadata. Do not treat HTTP 200 as guaranteeing a valid token.
7. Write a pair of `opaqueToken()`/`mockOpaqueToken()` tests for roles/scopes and a pair of tests sending real Bearer headers through the introspector. Explain which tests verify authorization and which verify authentication and transport.
8. Run the tests in CI with no real tokens, client secrets, or network access to a deployed authorization server. Inspect logs and test reports to confirm no sensitive data is exposed.

### Completion criteria

- Evidence that HTTP 200 from introspection with `active:true` and sufficient permissions allows the request, while `active:false` or insufficient permissions are blocked with 401/403.
- Tests proving timeouts, HTTP errors, and invalid JSON all **fail closed**. If the application specifies an error code for dependency failures, the test verifies that exact code.
- Separate fixtures for Servlet/MockMvc and Reactive/WebTestClient, with checks confirming security filters are actually wired into each test client.
- No real accounts, access tokens, client secrets, or deployed introspection endpoints in source or test artifacts.
- Learners can distinguish two events: the authorization server confirming **the token is inactive** vs. the resource server **being unable to complete introspection**.

## Takeaways

**Opaque token introspection** introduces an external HTTP dependency directly on the resource server's authentication path. `active:false` is a conclusion about the token, whereas timeouts, 4xx/5xx responses, or invalid payloads are failures to obtain or validate that conclusion. With `spring-security-test`, use `opaqueToken()`/`mockOpaqueToken()` to test post-authentication permissions; use bearer headers, a real introspector, and an HTTP stub to test introspection failures. In every case, until authentication succeeds, protected APIs must refuse to execute business logic, while the application classifies failures and returns HTTP statuses consistent with its configured policy.
