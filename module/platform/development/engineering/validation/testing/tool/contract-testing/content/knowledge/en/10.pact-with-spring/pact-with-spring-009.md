# Handling Test Authentication and Spring Security Filters

## 1. Problem: Valid HTTP Contract Yet Requests Are Blocked by Spring Security

A Pact consumer test may already have produced a contract for the request:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json
Authorization: Bearer pact-token-with-read-scope

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

Yet when `inventory-service` runs provider verification with Pact JVM and Spring Boot, the verifier may receive only `401 Unauthorized`, `403 Forbidden`, or a redirect response. In that moment, the JSON contract is not necessarily wrong: the request may have been intercepted by **security filters** before reaching the controller.

Trustworthy contract verification must clarify **which boundary is being tested**:

- If the consumer calls an endpoint requiring a bearer token, the contract test must express how valid test credentials are passed.
- If the Spring Boot provider is genuinely responsible for authentication/authorization, provider verification should pass through the relevant filter chain and test at least the security branches the consumer relies on.
- If authentication happens exclusively at an API gateway outside the provider, recognize that as a separate boundary; never assume testing the controller directly protects gateway policies.
- Test tokens, users, roles, and scopes must be isolated from production accounts and real identity systems.

In module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, the practical goal is contract testing with Pact JVM/Pact Broker and Java/Spring, data isolation, version tracking, and CI/CD automation. This lesson belongs to the **Pact with Spring** chapter and focuses on **keeping provider verification consistent with Spring Security without arbitrarily disabling security**.

After this lesson, learners should be able to:

1. Explain the path of a Pact request through the Spring Security filter chain before the controller.
2. Distinguish `401`, `403`, and business `404` codes in Pact reports.
3. Select a test credential strategy: dummy tokens parsed by a test decoder, mock identities via MockMvc, or isolated test issuers/keys.
4. Configure provider verification with `@SpringBootTest`, `HttpTestTarget`, `@State`, and `verifyInteraction()`.
5. Explain why `@WithMockUser`, `permitAll`, or `addFilters=false` can emit misleading signals during real HTTP verification.
6. Separate responsibilities among consumer Pact tests, provider verification, security tests, and end-to-end testing.

## 2. Which Layers Does a Request Pass Through?

In a Spring Boot application with Spring Security, requests do not jump directly from the HTTP server to the controller. They traverse a filter chain including bearer-token filters, security context setup, exception handling, and authorization. Exact configuration determines which filters actually run.

~~~mermaid
flowchart TD
    A["Pact JVM verifier"] --> B["HttpTestTarget: Spring Boot HTTP server"]
    B --> C["Servlet FilterChain / Spring Security"]
    C --> D{"Valid credentials present?"}
    D -->|No / invalid| E["Authentication entry point: usually 401"]
    D -->|Yes| F["SecurityContext and authorities"]
    F --> G{"Authorized for endpoint?"}
    G -->|No| H["Access denied: usually 403"]
    G -->|Yes| I["DispatcherServlet / Controller"]
    I --> J["Service + test database / fixture"]
    J --> K["HTTP response"]
    E --> L["Pact compares response per interaction"]
    H --> L
    K --> L
~~~

This is a conceptual diagram; exact filters, entry points, and responses depend on the Spring Security version, authentication mechanism, request matchers, and custom exception handling.

**Why distinguish them?** When Pact expects `200` yet receives `401`, instead of hastily editing the JSON contract or provider state, verify whether the request sent `Authorization`, whether the decoder accepted the token, and which filter chain guards the endpoint.

## 3. Authentication, Authorization, and HTTP Status Codes

**Authentication** establishes who the caller is or whether credentials are accepted. **Authorization** determines whether an authenticated identity is permitted to perform an action.

| Scenario | Illustrative Condition | Typical Expected Response for Bearer-Protected API |
|---|---|---|
| Missing token | No `Authorization`, endpoint requires auth | `401 Unauthorized` |
| Invalid/expired token | Token fails decoder/validation | `401 Unauthorized` |
| Valid token, missing scope | Authenticated, yet lacks `inventory.read` | `403 Forbidden` |
| Token has read scope, SKU in stock | Access permitted, controller executes | `200 OK` |
| Token has read scope, SKU absent | Access permitted, yet data does not exist | `404 Not Found` |

These statuses represent **reference behavior for common resource server configs**, not universal invariants for every app. Some systems use custom `AuthenticationEntryPoint`, `AccessDeniedHandler`, gateways, or resource-hiding policies producing different statuses/bodies. Align on real API behavior before writing Pacts.

Distinguishing `401` and `403` matters greatly if the consumer has distinct handling logic:

- `401`: clear session, prompt re-login, or refresh credentials per policy.
- `403`: display insufficient-permissions notice, avoiding infinite token-refresh loops.
- `404`: handle non-existent SKU, without confusing it with access errors.

If the consumer does **not** distinguish these errors in its API usage, do not add extra interactions just to inflate test counts. Yet if code branches differ, those responses are a **meaningful part of the contract**.

## 4. Define the Test Boundary Before Modifying Spring Security

The same `GET /v1/inventory/SKU-42` request can cross several layers:

~~~text
order-service
    |
    | HTTPS + bearer token
    v
API gateway / reverse proxy (may authenticate externally)
    |
    | HTTP/mTLS/service credential
    v
inventory-service (Spring Security)
    |
    v
InventoryController
~~~

Ask:

1. Does the Pact describe the interface **the consumer sees** or the provider's internal HTTP endpoint?
2. Must the consumer send `Authorization`, or does the gateway inject identity headers?
3. Does the controller enforce its own scope/role policy, or rely entirely on the gateway?
4. Does provider verification hit Spring Boot directly at `localhost:randomPort` or through a test gateway?
5. Are there multiple `SecurityFilterChain` beans with different request matchers?

If the consumer contract says `/api/inventory/...` while the provider verifier calls `/v1/inventory/...` directly, paths may mismatch due to gateway rewriting. Do not arbitrarily strip prefixes to turn tests green; identify the real public API surface promised to consumers and cover remaining responsibilities with complementary tests.

## 5. An Illustrative Spring Security Configuration

Suppose `inventory-service` is a Spring Boot resource server using JWT. The stock lookup endpoint requires authority `SCOPE_inventory.read`.

~~~java
@Configuration
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/v1/inventory/**")
                .hasAuthority("SCOPE_inventory.read")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
            );

        return http.build();
    }
}
~~~

This is an **illustrative configuration** using modern Spring Security; it requires `spring-boot-starter-security`, OAuth2 Resource Server/Jose for JWT, a `JwtDecoder`, and appropriate imports. Applications with multiple filter chains, custom authentication converters, or specialized rules must supply their own setup.

Pay attention to:

- `hasAuthority("SCOPE_inventory.read")` checks the **authority**, not raw text inside `Authorization`.
- In common JWT resource server setups, `scope` claims become authorities prefixed with `SCOPE_`. If an app uses a custom converter, mappings may differ.
- `hasRole("ADMIN")` normally expects authority `ROLE_ADMIN`; `role` and `scope` are not interchangeable automatically.
- `anyRequest().authenticated()` only requires authentication for endpoints without explicit rules; specific business rules must be declared explicitly.

**Never set `permitAll()` across the whole API just to let Pact verification pass filters.** Doing so can leave a `200` test green while masking a critical security regression.

## 6. Tokens in Pact Consumer Interactions

Pact consumer tests must invoke the **real HTTP client** against the Pact Mock Server. For bearer-authenticated APIs, configure the client to send appropriate test credentials so the mock observes the request.

Example interaction:

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact authenticatedInventory(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 exists with five units")
        .uponReceiving("an authorized inventory lookup")
        .method("GET")
        .path("/v1/inventory/SKU-42")
        .headers(Map.of(
            "Accept", "application/json",
            "Authorization", "Bearer pact-token-with-read-scope"
        ))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .booleanValue("available", true)
            .integerType("quantity", 5))
        .toPact();
}
~~~

This is the **Pact DSL declaration**, not a full JUnit class. Select APIs and imports matching your Pact JVM/JUnit version. The consumer test must call the real client—such as `client.getInventory("SKU-42")`—and assert it decodes SKU, quantity, and availability.

`pact-token-with-read-scope` here is a **harmless test string**, not a real JWT. If the provider guards the API with a real JWT decoder, this string will be rejected. For provider verification to succeed while still traversing the security chain, use a **test authentication mechanism restricted to the test environment**.

### Should Tokens Be Saved in Pact Files?

Store only **dummy credentials with zero access to real systems**. Pact files may be:

- Committed in source repositories or published to Pact Broker.
- Visible in build artifacts, logs, reports, or CI diffs.
- Accessible across multiple teams.

Therefore, never embed production bearer tokens, refresh tokens, passwords, or real private keys as examples. If the contract only constrains header format rather than a specific token value, consider an appropriate header matcher while still validating what the consumer sends. Switching to a regex never makes publishing a real token safe.

## 7. Three Security Testing Strategies with Pact and Spring

No single option fits every project.

| Strategy | How It Works | What It Tests | What It Misses / Limitations |
|---|---|---|---|
| **A. Test JWT decoder** | Keeps the security chain, swaps decoder for a test implementation accepting dummy tokens | Authentication/authorization filters, scope mapping, HTTP status, and controller | Does not test cryptographic JWT signatures or real OIDC issuers |
| **B. MockMvc security tests** | Uses MockMvc and `spring-security-test` to inject mock principals/authorities into requests | MVC filters, routes, authorization rules within matching test context | Not identical to an HTTP socket; may bypass token decoding |
| **C. Isolated test issuer/JWK** | Runs a fake identity provider/JWK endpoint or issues JWTs signed by test keys | Closer to production: signatures, issuers, audiences, expirations per config | Complex and slower setup; risk of time/infra flakiness |

**Goal-based recommendation:** if Pact tests protect HTTP contracts and `200/401/403` branches, Strategy A is usually easiest to control. To prove Spring Security policies independently, add MockMvc tests. If the critical boundary is signature/issuer verification, use Strategy C or suitable integration tests.

Never claim a fake JWT decoder test proves the system verifies cryptographic signatures accurately. It proves only the layers the test actually executes.

## 8. Strategy A: Keep the Filter Chain, Replace `JwtDecoder` in Tests Only

Suppose production Spring Security maintains the `SecurityFilterChain` from section 5. Instead of switching endpoints to `permitAll`, Pact provider verification can register a `JwtDecoder` **scoped strictly to the test context**.

### Test Decoder Accepting Harmless Tokens

~~~java
@TestConfiguration
class ContractJwtDecoderConfig {

    @Bean
    @Primary
    JwtDecoder contractJwtDecoder() {
        return token -> {
            final String scope;
            if ("pact-token-with-read-scope".equals(token)) {
                scope = "inventory.read";
            } else if ("pact-token-without-read-scope".equals(token)) {
                scope = "profile.read";
            } else {
                throw new BadJwtException("Rejected test token");
            }

            return Jwt.withTokenValue(token)
                .header("alg", "RS256")
                .subject("contract-consumer")
                .claim("scope", scope)
                .issuedAt(Instant.parse("2026-01-01T00:00:00Z"))
                .expiresAt(Instant.parse("2030-01-01T00:00:00Z"))
                .build();
        };
    }
}
~~~

This example uses Spring Security OAuth2 Resource Server/Jose classes and Spring Boot's `@TestConfiguration`; compatible imports, dependencies, and Spring versions are required. Token strings returned by the test decoder **are not signed JWTs**, even though the sample header shows `alg=RS256`. The test decoder deliberately skips signature verification inside the test JVM only. Never deploy this decoder to production.

How it works:

1. The HTTP request still enters the resource server's `BearerTokenAuthenticationFilter` (when that bearer chain is active).
2. The filter extracts the token from `Authorization` and calls `JwtDecoder.decode(...)`.
3. The test decoder accepts `pact-token-with-read-scope` and constructs a `Jwt` with scope `inventory.read`.
4. The application's authorities converter turns `scope` into an authority (by default `SCOPE_inventory.read`).
5. The authorization filter permits the GET request per section 5's policy.
6. The controller and business data execute for real; Pact compares the HTTP response with the interaction.

With `pact-token-without-read-scope`, the caller is authenticated yet lacks permission to read stock; the response is typically `403`. With any token outside the defined values, the decoder throws a JWT error causing authentication failure, typically `401`.

### Scoping the Test Configuration

In the test class, load this configuration with:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import(ContractJwtDecoderConfig.class)
class InventoryProviderPactTest {
    // Pact verification in the next section.
}
~~~

`ContractJwtDecoderConfig` must live in the test source set or a test-only configuration under strict control. `@Primary` prioritizes the test decoder when multiple beans exist, yet still verify the app actually uses that bean rather than a custom filter/decoder bypassing it. If the app wires `JwtDecoder` differently, adjust **test wiring** rather than altering production security policy.

Never place a test decoder inside production component-scanned packages without safeguards. In real projects, maintain a strict test/prod boundary (test source sets, `@Import`, or tightly managed test profiles).

## 9. Combining with `@SpringBootTest` and Pact Provider Verification

An illustrative Spring Boot/JUnit 5 provider test:

~~~java
@Provider("inventory-service")
@PactFolder("pacts")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import(ContractJwtDecoderConfig.class)
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryTestFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 exists with five units")
    void availableSku() {
        fixture.replaceSku("SKU-42", 5);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPactInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

This is an **integration skeleton**, not a finished project. `InventoryTestFixture` is a project-written helper, `@PactFolder("pacts")` is an illustrative local pact source; for Pact Broker, configure source, selectors/versions, and credentials matching your Pact JVM version. Supply Spring/Pact/JUnit imports and dependencies for your exact version when implementing.

What happens when the test runs:

1. JUnit/Pact creates an invocation for the selected interaction.
2. `@BeforeEach` binds the HTTP target to the Spring app listening on a random port.
3. `@State` prepares the SKU in the test database.
4. `verifyInteraction()` sends a request carrying `Authorization: Bearer pact-token-with-read-scope` as specified in the pact.
5. The request traverses the Spring Security filter chain and test decoder.
6. Granted read scope, the request reaches the real controller.
7. The provider returns real status/headers/JSON; Pact applies matching rules.

**Never inject tokens into response bodies or provider states just to dodge authentication.** States set up business data; request credentials belong to the interaction and security setup.

## 10. Three Pact Interactions Protecting `200`, `401`, and `403`

Suppose `order-service` genuinely distinguishes these three scenarios. Interactions should express distinct requests:

### Case 1: Read Permission Present → `200`

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact authorizedLookup(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 exists with five units")
        .uponReceiving("inventory lookup with read permission")
        .method("GET")
        .path("/v1/inventory/SKU-42")
        .headers(Map.of(
            "Authorization", "Bearer pact-token-with-read-scope",
            "Accept", "application/json"
        ))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .booleanValue("available", true)
            .integerType("quantity", 5))
        .toPact();
}
~~~

### Case 2: No Token Sent → `401`

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact missingAuthorization(PactDslWithProvider builder) {
    return builder
        .uponReceiving("inventory lookup without credentials")
        .method("GET")
        .path("/v1/inventory/SKU-42")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(401)
        .toPact();
}
~~~

### Case 3: Valid Token Missing Scope → `403`

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact forbiddenLookup(PactDslWithProvider builder) {
    return builder
        .uponReceiving("inventory lookup with insufficient permission")
        .method("GET")
        .path("/v1/inventory/SKU-42")
        .headers(Map.of(
            "Authorization", "Bearer pact-token-without-read-scope",
            "Accept", "application/json"
        ))
        .willRespondWith()
        .status(403)
        .toPact();
}
~~~

All three snippets show individual interaction definitions; when assembling a real test class, include JUnit Pact extensions and test methods calling the real HTTP client or client config. For `401`/`403` tests, filters usually reject requests **before the controller**; a stock provider state is not strictly necessary if responses do not depend on data. If an application queries the DB before authorization, that design warrants review.

If the API defines a JSON error body or specific `WWW-Authenticate` header that the consumer reads, describe and verify those exact fields. Avoid locking down entire framework-generated error bodies when the consumer does not rely on them: framework messages, whitespace, and auxiliary headers can change across Spring upgrades without breaking consumers.

### A Green `401` Test Does Not Prove Every Forged Token Is Rejected

One interaction checks only a specific case (e.g., missing `Authorization`). It does not check tampered signatures, rogue issuers, wrong audiences, or session hijacking. Those properties require dedicated security/integration tests. Let Pact protect **the representative interface branches consumers actually depend on**.

## 11. Why Doesn't `@WithMockUser` Solve HTTP Provider Verification?

`spring-security-test` supplies `@WithMockUser` and MockMvc request post-processors. They work well when tests run inside a Spring test context where security state attaches to the mock request.

Example with MockMvc:

~~~java
@Test
@WithMockUser(authorities = "SCOPE_inventory.read")
void permitsAuthorizedRead() throws Exception {
    mockMvc.perform(get("/v1/inventory/SKU-42"))
        .andExpect(status().isOk());
}
~~~

This is an **MVC security test example**, requiring `MockMvc`, `spring-security-test`, a suitable app/fixture, and the filter chain registered in MockMvc. `@WithMockUser` populates `SecurityContext` for tests via Spring Security Test mechanics.

Yet when using:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
~~~

and Pact `HttpTestTarget` sends HTTP over a socket to the server, requests execute on a **separate server thread**. `@WithMockUser` on the JUnit test thread does not magically turn into an `Authorization` header on Pact's HTTP request. Simply placing `@WithMockUser` on a provider test will still result in `401`.

Integrations supporting MockMvc-based Pact provider verification can use a MockMvc target. In that case, ensure MockMvc registers Spring Security filters and requests carry the intended identity. Never assume `@WithMockUser` snippets from MVC tests copy over directly to HTTP verifiers.

## 12. `@AutoConfigureMockMvc(addFilters = false)`: Why Caution Is Essential

In some Spring tests, authors write:

~~~java
@AutoConfigureMockMvc(addFilters = false)
~~~

This typically tells MockMvc not to apply servlet filters registered with that MockMvc instance, including security filters. It can make sense for **controller unit/slice tests** when security policies are verified elsewhere.

However, if the contract includes `401` and `403`, disabling filters stops tests from hitting authentication and authorization:

| Test Configuration | Likely Outcome | What Is Missing |
|---|---|---|
| MockMvc with security filters | `401`/`403`/`200` per policy | Suitable for checking filters/routes if configured properly |
| MockMvc `addFilters=false` | Requests reach controller without auth | Proves nothing about access control |
| Real HTTP target with Spring Security active | Requests pass server filter chain | Requires suitable test token/decoder/issuer |
| Production chain switched to `permitAll` | `200` tests easily pass | Can hide breaking security regressions |

Disable filters **deliberately** only when test scope is strictly mapping/serialization, documenting that separate tests protect security. Never call a filter-disabled test proof that an endpoint is properly secured.

## 13. CSRF: A `403` Error Is Not Always Missing Scope

Spring Security provides **Cross-Site Request Forgery (CSRF)** protection, especially vital for apps using browser session/cookie authentication. State-changing requests like `POST`, `PUT`, or `DELETE` may be rejected if a CSRF token is missing, depending on security config.

Suppose Pact provider verification runs:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Authorization: Bearer pact-token-with-write-scope

{"sku":"SKU-42","quantity":1}
~~~

Receiving `403` has at least two potential causes:

1. Caller is authenticated yet **lacks the authority** to create orders.
2. Request was blocked by the **CSRF filter** before the controller because a CSRF token was missing per app policy.

### Should CSRF Be Disabled?

For a genuinely stateless API relying solely on bearer tokens in `Authorization` rather than browser-sent cookies/sessions, disabling CSRF on that API slice is a commonly considered design:

~~~java
http.csrf(csrf -> csrf.disable());
~~~

However, **never apply this globally just to make Pact `POST` tests pass**. If the application also serves a cookie-based UI or multiple security chains, disabling CSRF too broadly creates vulnerabilities. A better design separates `SecurityFilterChain` beans or scopes CSRF exemptions based on architectural review.

If an API requires real CSRF tokens, Pact interactions and test targets must handle tokens per that flow. With MockMvc, `spring-security-test` offers `.with(csrf())`; with a socket HTTP target, send real tokens/cookies per the flow. Never assume a mock principal bypasses CSRF checks.

### Steps to Triage a `403` Error

- Check which filter/handler generated the response.
- Inspect HTTP method, authentication type, and presence of cookies/sessions.
- Check the authentication's actual scopes/roles.
- Check CSRF token requirements on the matching chain.
- Compare Pact request headers and sent tokens.

A `403` status alone **is insufficient information** to immediately conclude "the user lacks permission."

## 14. `FilterChain` Ordering and Multiple Security Rule Sets

Large Spring apps often define multiple `SecurityFilterChain` beans, for example:

- Stateless `/v1/**` API using bearer JWTs.
- `/admin/**` UI using session/form login.
- `/actuator/health` health endpoint permitted by policy.

Spring Security picks a chain by request matcher and order. If the API filter chain is skipped or a broad rule intercepts the request first, provider verification may receive a `302` redirect, HTML login page, `401`, or `403` instead of JSON.

Checkpoints when seeing "non-API-like" responses:

1. Do request path/casing/HTTP method match the security matcher?
2. Is the API chain ordered appropriately?
3. Is a custom filter intercepting before bearer authentication?
4. Does an exception handler turn security errors into HTML?
5. Does a gateway add/strip prefixes causing the request to match a different chain?

Never change a response body matcher from JSON to HTML just because tests receive a login page. Fix the security/target routing to hit the actual API contract.

## 15. Provider State Data and Test Identity Are Separate Responsibilities

A Pact provider state may set up:

~~~java
@State("SKU-42 exists with five units")
void setupInventory() {
    inventoryFixture.replaceSku("SKU-42", 5);
}
~~~

This state **only prepares business conditions**. It does not forge a bearer token, populate `SecurityContext`, or skip filters. Authentication must arrive via the request and test security configuration.

However, when authorization depends on database records (e.g., tenant, order owner, subscription), provider state must also establish the right **data relationships**:

~~~text
Test identity:
  subject = contract-consumer
  tenant  = TENANT-A

Provider state:
  order ORD-42 belongs to TENANT-A

Request:
  GET /v1/orders/ORD-42
  Authorization: Bearer <test credential mapped to TENANT-A>

Expected:
  200, order ORD-42
~~~

If `order ORD-42` belongs to `TENANT-B` while the token carries `TENANT-A`, the response may be denied by tenant policy—completely unrelated to JSON schemas. When testing ownership-based authorization, explicitly align principal claims and fixture data.

### Avoid "Implicit" Data from Live Systems

Traps:

- Relying on test users seeded manually in a prior run.
- Using live real tokens that unexpectedly expire.
- Granting admin rights to every principal so all interactions pass.
- Sharing a staging database mutated by other tests/teams.
- Using `@Transactional` on the JUnit thread where uncommitted data is invisible to the HTTP server thread.

Use a dedicated test database, reproducible fixtures, and harmless tokens. With tenant-scoped authorization data, every interaction must build complete preconditions without leaking into other interactions.

## 16. Test Tokens Should Not Randomly Expire Over Time

A real JWT contains `exp` (expiration), `nbf` (not before), and possibly issuer/audience claims. If a test pastes a token copied yesterday, the Pact suite may pass today and break tomorrow once the token expires.

Goal-appropriate approaches:

| Test Objective | Suggested Approach | Limitation |
|---|---|---|
| Prove filters and scope-based permissions | Test decoder with fixed identifier tokens, active only in test context | Does not check signatures |
| Verify signature and issuer validation | Issue JWTs signed with isolated test keys/test issuer | Requires JWK/clock/validation config |
| Test expired tokens | Independent test with fixed time/controlled clock or intentionally expired token | Avoid accidentally expiring tokens |
| Test full OAuth/OIDC login | Integration/end-to-end tests with test identity provider | Infrastructure-heavy; beyond Pact response matchers |

If the provider uses mTLS or API keys instead of JWTs, the same principle applies: create controllable test identities, never use production secrets, and identify the exact filter/handshake under test. Never overhaul the authentication mechanism just to make a Pact sample run easily.

## 17. Headers, Dynamic Tokens, and Matching Rule Limits

Pact provides matching rules for request headers and responses. Example:

~~~text
Authorization: Bearer pact-token-with-read-scope
~~~

When the consumer test sends this header via Pact Mock Server, the pact file records the example value. If dynamic tokens are needed, header matchers, generators, or provider-side request filter hooks may be required depending on Pact JVM version.

**Common misconception:** a regex like `^Bearer .+$` only protects header **syntax**; it does not check whether a token has a valid signature, is unexpired, or holds authority `inventory.read`. Authentication itself must be executed by Spring Security or a dedicated component in the test environment.

### Adding Headers on the Provider Verifier Side

Some Pact JVM setups support a **request filter hook** during provider verification to inject/modify headers before sending requests. This can supply dynamic test tokens when avoiding hardcoded tokens inside Pacts.

Yet exercise extreme care:

- If the hook **automatically injects a valid token onto every request**, an interaction expecting `401` due to a missing token **stops testing that condition**.
- If the hook replaces a low-privilege token with an admin token, a `403` interaction can turn into `200`, breaking contracts or causing confusing failures.
- If tokens are injected after consumer request matchers checked them, both sides may be running **two different requests** undocumented in the workflow.
- Exact request filter APIs and annotations vary across Pact JVM/JUnit versions; use only APIs present in your project's dependencies.

For this lesson's examples, declaring three explicit tokens/conditions inside interactions illustrates behavior clearly. When dynamic signed tokens are required, separate injection policies by interaction type and manage test credentials via CI secrets or a test issuer.

## 18. Spring Cloud Contract and Similar Security Concerns

Spring Cloud Contract uses a contract DSL, generating provider tests and consumer stubs. Although it does not use `PactVerificationContext.verifyInteraction()`, the security questions stay similar:

- Do provider-generated tests run on MockMvc or real HTTP?
- Do Spring Security filters participate in the request path?
- Do contract requests carry auth headers and corresponding error status codes?
- Do consumer stubs help test client handling of `401/403`, or only the `200` path?
- Do mock identity mechanisms preserve vital authorization policies?

A stub returning `200` does not prove the real provider passes authentication. Likewise, a provider test with disabled filters does not prove an endpoint is secured. Whether using Pact JVM or Spring Cloud Contract, **the realism of the request path** determines evidence scope.

If an organization uses both tools, establish the authoritative contract source at each boundary and prevent conflicting auth expectations across two contract systems.

## 19. Diagnosing Spring Security Failures in Pact Verification

| Symptom | Possible Cause | Investigation Step |
|---|---|---|
| `Expected 200, got 401` | Missing header, invalid token, wrong decoder, endpoint requires auth | Inspect Pact request, `Authorization`, decoder, and security chain |
| `Expected 200, got 403` | Missing scope/role or CSRF | Check authorities, chain, HTTP method, CSRF |
| `Expected JSON, got HTML` | Form login/redirect, wrong filter chain, or default error page | Check status/`Location`/`Content-Type` and matchers |
| `Expected 401, got 200` | Endpoint set to `permitAll`, unwanted token injected, filters disabled | Check test security config and hooks |
| `Expected 403, got 200` | Test principal over-privileged or wrong rule | Check `SCOPE_`/`ROLE_` and authorization matchers |
| `401` despite `@WithMockUser` | Pact uses socket HTTP target rather than MockMvc request context | Supply credentials over HTTP or change test strategy |
| `403` on POST only | CSRF or missing write permission | Distinguish CSRF filter from authorization filter |
| Intermittent `401` | Expired JWT, test issuer unavailable, clock skew | Pin credentials/clock or use test decoder |
| `404` after valid auth | Wrong route or provider state | Verify target URL, controller mapping, fixture/tenant |
| `500` after principal resolved | Business logic, DB, principal cast, or claim mapper failure | Check app logs; do not blame Pact |
| Pact file leaks credentials | Real token used as example | Revoke leaked real credentials and switch to harmless tokens |
| CI passes yet prod auth breaks | Only mocked decoder or bypassed real gateway/issuer | Add integration/security tests for uncovered boundaries |

Never change a response matcher from `200` to `401` just because the test currently lacks credentials. That turns a test-setup bug into a wrong "new definition" of the interface real consumers require.

### Analyzing a Specific Failure

Suppose logs show:

~~~text
Pact interaction: an authorized inventory lookup
Expected status: 200
Actual status:   403
Request: GET /v1/inventory/SKU-42
Authorization: Bearer <redacted>
~~~

An investigation sequence:

1. Confirm the test app actually uses `ApiSecurityConfig` with rule `SCOPE_inventory.read`.
2. Check whether the request example and test decoder inject `scope=inventory.read` into `Jwt`.
3. Check whether the authority converter emits `SCOPE_inventory.read` or a different prefix.
4. For ordinary GETs, verify no custom filter or tenant rule blocks access.
5. Check whether the path hits the intended security chain and Spring controller mapping.
6. Only after confirming the request passes authentication/authorization, inspect fixtures and JSON.

In logs or CI reports, **redact bearer tokens**, even test tokens if organizational policy protects sensitive-looking strings; printing credentials is unnecessary for diagnosing status codes.

## 20. Integrating Pact Broker and CI/CD Safely

When consumer and provider have separate pipelines, a sound flow is:

~~~mermaid
flowchart TD
    A["Consumer Pact test with dummy credentials"] --> B["Generate pact with meaningful 200/401/403 interactions"]
    B --> C["Publish pact with consumer version/branch"]
    C --> D["Provider CI fetches relevant pacts"]
    D --> E["Run Spring Boot test + SecurityFilterChain"]
    E --> F["Load test JwtDecoder / isolated test identity"]
    F --> G["Prepare provider state when needed"]
    G --> H["verifyInteraction() over HTTP target"]
    H --> I{"Status, headers, body match?"}
    I -->|No| J["Investigate auth/permission/CSRF/fixture/matcher"]
    I -->|Yes| K["Publish verification tagged with provider version"]
    K --> L["Evaluate can-i-deploy and record deployment"]
~~~

Pipeline requirements:

- Test credentials hold privileges only in test environments; never call production identity systems.
- Test decoder/issuer configs stay enclosed in test source sets or test profiles with no path into production.
- Never commit real secrets, private keys, refresh tokens, or production JWTs into Pact files/Broker.
- Verification results must attach to the **exact provider version** tested.
- The Broker must contain Pacts for relevant consumers/versions if the pipeline uses compatibility gates.
- Maintain separate security/integration tests for signatures, issuers, audiences, expirations, mTLS, gateways, or boundaries outside Pact scope.
- When changing Spring Security policies affecting consumer-observed statuses or headers, rerun both provider verification and security tests.

A passing verification using a dummy decoder **does not prove** the production resource server connects properly to the live identity provider. That is why contract testing is one layer in a testing strategy, not an umbrella replacing all integration/security tests.

## 21. Exercise: Protecting Three Security Branches of the Inventory API

Suppose `order-service` reads stock from `inventory-service`. Spring Security requires `SCOPE_inventory.read` for `GET /v1/inventory/{sku}`.

Design three scenarios:

| Scenario | Credential | Provider State | Expected Response |
|---|---|---|---|
| Successful stock lookup | `pact-token-with-read-scope` | `SKU-42` exists with quantity 5 | `200`, stock JSON |
| Unauthenticated / missing credential | No `Authorization` | Does not need to depend on SKU if filter blocks before controller | `401` |
| Authenticated yet unauthorized | `pact-token-without-read-scope` | Does not need to depend on SKU if filter blocks before controller | `403` |

**Practice tasks:**

1. Write three Pact consumer interactions and tests calling the real HTTP client, asserting success/error branches the consumer actually uses.
2. Write `SecurityFilterChain` requiring authority `SCOPE_inventory.read` on the GET endpoint.
3. Create a `@TestConfiguration` with a test `JwtDecoder` accepting only the two dummy token strings and assigning distinct scopes.
4. Use `@SpringBootTest(RANDOM_PORT)`, `HttpTestTarget`, `@TestTemplate`, `PactVerificationInvocationContextProvider`, `@State`, and `verifyInteraction()` to verify all three interactions.
5. Intentionally change `hasAuthority("SCOPE_inventory.read")` to `permitAll()` in an experiment branch. Which interactions should fail? Why?
6. Try `@WithMockUser` on the HTTP-target test while omitting `Authorization`. Why should you not expect the server request to pick up that principal automatically?
7. Switch an interaction to `POST` with session/cookie auth and CSRF enabled. Explain why a `403` is not necessarily missing scope.
8. Pick a supplementary test to validate real JWT signature/issuer verification using isolated test keys without production tokens.
9. Outline the pact/verification publishing pipeline and why version/deployment metadata must be accurate to use `can-i-deploy`.

### Sample Provider Verification Method

~~~java
@TestTemplate
@ExtendWith(PactVerificationInvocationContextProvider.class)
void verifyPactInteraction(PactVerificationContext context) {
    context.verifyInteraction();
}
~~~

For the exercise to succeed, prove **real Pact requests traverse the filter chain**, not merely that a JSON deserializer works or Mock Server returns `200`.

## 22. Project Adoption Checklist

- [ ] Determined whether the Pact describes a gateway API or the Spring provider's direct HTTP endpoint.
- [ ] Real consumer sends `Authorization` or credentials per agreement.
- [ ] Pact files contain zero production tokens, passwords, or secrets.
- [ ] Provider verifier points to the running Spring Boot test instance.
- [ ] The Spring Security filter chain under test is genuinely active in tests.
- [ ] With an HTTP target, do not expect `@WithMockUser` to inject headers or principals into server threads.
- [ ] If using a test decoder, it loads in tests only with zero path into production.
- [ ] Test tokens cover sufficient permissions, insufficient permissions, and invalid credentials.
- [ ] `401`/`403` interactions are not corrupted by request filters auto-attaching privileged tokens.
- [ ] Provider states prepare independent business/tenant data without mixing in credential issuance.
- [ ] `403` errors are triaged across authorization, CSRF, or filters per configuration.
- [ ] Did not disable all security filters or set endpoints to `permitAll` just to pass tests.
- [ ] Matching rules protect status/headers/body that consumers truly depend on.
- [ ] Supplementary tests cover cryptographic JWT validation, gateways, and boundaries outside Pact.
- [ ] CI runs provider verification and publishes results tagged with the exact provider version.

## 23. Summary

**Test authentication in Pact with Spring must be realistic enough to traverse the security layer under test, yet isolated enough to avoid depending on production identity providers and secrets.** For HTTP provider verification, requests pass through `SecurityFilterChain` before the controller; missing or bad tokens typically yield `401`, valid tokens lacking permissions typically yield `403`, and authorized requests reach business logic.

Keep critical authorization policies intact, supply test identities via a test-only `JwtDecoder` or equivalent isolated test auth infrastructure, and express the response cases consumers truly handle. Pact JVM checks HTTP contracts; Spring Security handles authentication/authorization; provider states prepare business data; Pact Broker and CI/CD track results by version. **Never trade security for a green contract test**, and never mistake a mocked filter in tests for proof of full production security.
