# Handling Short-Lived Tokens Without Altering Communication Contracts

## 1. Problem: Tokens Change Continuously, While HTTP Contracts Must Stay Stable

Java/Spring applications commonly protect APIs using OAuth 2.0 Bearer tokens or JWTs. Access tokens are short-lived, sometimes lasting only a few minutes; upon expiration, consumers must obtain a new token or use a refresh token according to the appropriate grant flow. This creates a challenge for contract testing: if every Pact run records a live token into the contract, the Pact file contains time-varying data, expires quickly, and risks leaking credentials.

**An API's communication contract usually specifies that the consumer must send a valid Bearer credential with appropriate permissions; the concrete token string is short-lived runtime data.** Contracts should protect the stable parts of communication, while token issuance, expiration, refresh, and validation belong in their respective test layers.

We use two Spring Boot applications:

- `checkout-consumer`: calls the product API to check items before creating an order.
- `product-provider`: exposes `GET /products/{id}`, protected by an OAuth 2.0 Resource Server.
- `identity-provider`: issues access tokens to the consumer; in tests, it is replaced by fixtures or a controlled test server.

This lesson belongs to the **Test Data and Isolation** chapter of the practical contract testing module with Java/Spring, Pact, Pact Broker, and Spring Cloud Contract. We focus on keeping tokens out of Pact artifacts, creating stable authentication data for provider verification, testing token lifecycles without waiting for real tokens to expire, and preserving API security semantics.

After this lesson, you will be able to:

1. Distinguish runtime access tokens from the HTTP contract rules that contracts must protect.
2. Design consumer Pact tests using mock or non-secret sample tokens.
3. Verify the Authorization header without hard-coding a specific token value.
4. Configure provider verification so requests authenticate using valid test credentials.
5. Test expiry/refresh using a controllable clock and token provider.
6. Isolate token caches, identities, scopes, and data between tests.
7. Integrate authentication checks into CI/CD without leaking tokens in logs or the Pact Broker.

## 2. Separating Three Layers: API Contract, Token Issuance, and Security Enforcement

A request to the provider may look like:

```http
GET /products/sku-42 HTTP/1.1
Accept: application/json
Authorization: Bearer eyJ...<access-token>

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "available": true
}
```

There are three separate concerns:

| Layer | Responsibility | Appropriate Testing Approach |
|---|---|---|
| API interaction | Method, path, headers, status, body, matchers | Pact consumer tests and provider verification |
| Token acquisition/lifecycle | Fetching tokens, caching, expiry, refreshing, identity provider error handling | Unit/component tests for token clients; integration tests with test issuer or mock identity provider |
| Resource authorization | Valid issuer, audience, scope/role; endpoint permits or denies request | Spring Security integration tests and provider verification with controlled test principals/credentials |

`checkout-consumer` contract tests must verify that the client sends authentication headers per the API protocol and handles responses properly. They do not need to record live production tokens inside Pacts. A token can be reissued repeatedly with the same issuer, audience, and scope while its encoded string changes; the consumer is still fulfilling the same communication contract.

However, do not strip security entirely from testing. If an endpoint requires `products:read`, tests must still prove requests carry the right authority and the provider rejects unauthorized requests. We only separate **random secret values** from **stable authentication rules**.

### Access Tokens and Refresh Tokens

- **Access token:** credential sent to the resource server, typically in the `Authorization: Bearer ...` header; has a lifetime and permission scope.
- **Refresh token:** credential used with the authorization server to obtain new access tokens under permitted grant flows; never sent to API resource servers.
- **Client credentials flow:** services typically obtain new access tokens via client authentication when needed; refresh tokens are not necessarily used.
- **Authorization code flow:** applications may use refresh tokens depending on authorization server policy and configuration.

Never put refresh tokens, client secrets, or live access tokens into Pact files, Git-committed fixtures, or CI logs. Pact artifacts may be published to a Broker and shared across pipelines; treat everything inside them as readable by others.

## 3. What Belongs in the Contract vs. Runtime Data?

Suppose the consumer needs to call `GET /products/{id}` with a Bearer token holding product read permissions. Elements that may belong in the contract:

- Request uses GET method and the right path.
- Authorization header uses Bearer credential format.
- Provider returns 200 and consumer-required JSON when credentials are valid.
- Provider returns 401 when tokens are missing or invalid, if the consumer handles that case.
- Provider returns 403 when credentials are valid yet lack permissions, if that behavior is part of the API the consumer relies on.

Things that should normally stay out of the contract:

- Specific access token strings issued by the identity provider.
- Production token `iat`, `exp`, `nbf` timestamps.
- JWT signatures or signing secrets.
- Client secrets, refresh tokens, or private keys.
- Token cache entries persisting across test runs.

| Property | Bind in Contract? | Reason |
|---|---|---|
| Authorization header has Bearer scheme | Yes, if required by API | This is the request shape the consumer must send |
| Exact token character string | Usually no | Changes on every issuance and expires |
| Required scope to read products | Can be expressed via security behavior/interactions | Scope is permission semantics, not a token value |
| JWT issuer/audience | Tested in security integration tests; in contract only if consumer depends on those semantics | Authentication policy, should not turn into a secret sample token |
| Specific token expiry timestamp | No | Runtime data |
| 401 on missing/invalid token | Can be a separate interaction | Consumer may need unauthorized handling |
| 403 on missing scope | Can be a separate interaction | Distinguishes authenticated from authorized |

A test token can appear as a **non-secret example value** in a Pact when a matcher requires a sample string. The key is never using a production token and never turning that sample string into a promise that the provider accepts only one fixed token.

## 4. Designing the Consumer So Tokens Can Change Without Changing the API Client

Do not let API-calling code mint JWTs itself or read secrets from a test file. Separate token retrieval from the HTTP client behind a small abstraction:

```java
public interface AccessTokenProvider {
    String getAccessToken();
}
```

The API client uses this provider to attach the header:

```java
public final class ProductClient {
    private final WebClient webClient;
    private final AccessTokenProvider tokenProvider;

    public ProductClient(
            WebClient webClient,
            AccessTokenProvider tokenProvider) {
        this.webClient = webClient;
        this.tokenProvider = tokenProvider;
    }

    public Mono<ProductDto> find(String id) {
        return webClient.get()
                .uri("/products/{id}", id)
                .headers(headers -> headers.setBearerAuth(
                        tokenProvider.getAccessToken()))
                .retrieve()
                .bodyToMono(ProductDto.class);
    }
}
```

In production, the `AccessTokenProvider` implementation can use Spring Security OAuth2 Client and `OAuth2AuthorizedClientManager` to fetch/renew tokens for the configured registration. In consumer Pact tests, substitute a test provider returning a non-secret sample token.

Test provider example:

```java
final class FixedTestAccessTokenProvider
        implements AccessTokenProvider {
    @Override
    public String getAccessToken() {
        return "contract-test-access-token";
    }
}
```

This token is purely a fixture. It is not a valid JWT and cannot call a real provider that verifies signatures. In consumer tests, the Pact mock server only needs to inspect the request sent by the client—method, path, headers, and response mapping.

### Keep the Production Client Real in Pact Tests

Pact tests should instantiate the real `ProductClient` pointed at the Pact mock server's base URL with `FixedTestAccessTokenProvider`. That way:

1. The client executes the exact request-building logic used in production.
2. Only the token provider dependency is swapped for a fixture.
3. Pact checks the actual request the client sends.
4. JSON responses deserialize into real DTOs.
5. No external identity provider calls are needed in every Pact test.

Do not replace `ProductClient` itself with a mock returning `ProductDto` directly; doing so skips HTTP serialization, headers, and request paths that contract tests exist to verify.

## 5. Matchers for the Authorization Header Instead of Fixed Token Equality

If a Pact records an exact `Authorization: Bearer contract-test-access-token`, provider verification could become tied to that sample string. That is a poor way to express short-lived credentials.

Express a stable rule instead: the header must use the Bearer scheme and carry a non-empty token value. Depending on your Pact JVM version, use a regex header matcher or equivalent. Conceptual example:

```text
Header:
  Authorization: "Bearer contract-test-access-token"

Matching rule:
  Authorization matches:
    ^Bearer [A-Za-z0-9._~-]+$
```

The string `contract-test-access-token` is only an example value for displaying the interaction; the matcher checks header shape. Exact matcher syntax varies across Pact JVM versions and DSLs; use the header matcher API supported by your project's Pact JVM version. Never omit the matcher and accidentally let Pact compare random tokens by exact value.

### Should Scope Be Included in the Authorization Header Matcher?

No. Scopes do not appear in a standardized Bearer HTTP header format. Scopes typically live inside claims or token metadata issued by the authorization server. The resource server verifies signature/issuer/audience and maps claims to authorities. If the consumer requires a specific scope, test token acquisition and provider authorization separately, or use provider states/fixtures representing a principal with that authority during verification.

## 6. Testing Token Acquisition and Refresh Separately from API Contracts

When `checkout-consumer` calls an identity provider for access tokens, that is a separate integration dependency. Do not turn every Pact interaction with `product-provider` into a call to a live identity provider.

Simple service structure:

```java
public interface TokenClient {
    Mono<TokenResponse> requestClientCredentialsToken();
}

public record TokenResponse(
        String accessToken,
        long expiresIn,
        String tokenType
) {}

public final class ClientCredentialsTokenProvider
        implements AccessTokenProvider {
    private final TokenClient tokenClient;
    // Token cache, expiry policy, and clock are injected.
}
```

Tests can be partitioned as:

| Test | Token Source | What Is Proven |
|---|---|---|
| Product consumer Pact test | Fixed test token provider | Client calls product API matching interaction |
| Token client contract/integration test | Mock/test identity provider | Token request, client auth, and token response handled accurately |
| Token cache unit test | Token response fixture and mock clock | Token caching, proactive refresh before expiry, avoiding excessive issuer calls |
| Resource server security test | JWT signed with test key or test issuer | Provider checks issuer/audience/expiry/scope and returns 401/403 properly |
| End-to-end auth test | Identity provider in test environment | Token issuance through resource server call works under realistic config |

If the identity provider is an API the consumer directly depends on, you can maintain a separate contract for the token endpoint. That contract should describe stable fields the client reads, such as `access_token`, `token_type`, and `expires_in`, plus required request parameters. **The access token value in the response must still be an example/matcher, not a real credential.**

Token endpoints may use form-encoded bodies, Basic authentication, or other client authentication mechanisms. Contracts must reflect actual configuration; do not assume every OAuth server behaves identically.

## 7. Handling Short-Lived Tokens with a Controllable Clock

A common testing mistake is fetching a real token, waiting several minutes for it to expire, and then testing refresh. Such tests are slow, time-dependent, and prone to flaking under CI load.

Inject `Clock` into the token cache to control time:

```java
public final class CachedAccessTokenProvider
        implements AccessTokenProvider {
    private final TokenClient tokenClient;
    private final Clock clock;
    private final Duration refreshSkew;

    private CachedToken cached;

    public CachedAccessTokenProvider(
            TokenClient tokenClient,
            Clock clock,
            Duration refreshSkew) {
        this.tokenClient = tokenClient;
        this.clock = clock;
        this.refreshSkew = refreshSkew;
    }

    // Pseudocode: synchronization/async and error handling depend on the application.
    public boolean shouldRefresh(CachedToken token) {
        return token == null
                || !clock.instant().plus(refreshSkew)
                        .isBefore(token.expiresAt());
    }

    @Override
    public String getAccessToken() {
        // Fetch a fresh token when cache is null or nearing expiry.
        // Never return an expired token to the API client.
        return cached.value();
    }
}

record CachedToken(String value, Instant expiresAt) {}
```

This snippet focuses on refresh policy; real implementations must fetch a new token before returning, synchronize concurrent requests needing refresh, and handle errors from the token endpoint. `refreshSkew` acts as a buffer so tokens do not expire in transit between client send and provider validation.

For example, a token has `expires_in = 300` seconds. The app can refresh when remaining lifetime drops below a buffer sized to system latency. Do not hard-code one number across every environment; base it on issuer-granted TTL, network latency, and operational policy.

### Testing Expiry Without Sleep

Use `Clock.fixed` or `Clock.offset` to control time:

```java
Instant issuedAt = Instant.parse("2026-12-12T10:00:00Z");
Clock initialClock = Clock.fixed(
        issuedAt, ZoneOffset.UTC);

Clock afterExpiry = Clock.fixed(
        issuedAt.plusSeconds(301), ZoneOffset.UTC);
```

A test can:

1. Return a token fixture valid for 300 seconds.
2. Call the API once and verify the token is cached.
3. Keep the initial clock to confirm subsequent requests reuse the valid token.
4. Switch the clock past the TTL/refresh window.
5. Verify the token provider calls the issuer fixture for a fresh token.
6. Verify the API client sends the new token.

Never use `Thread.sleep` to wait for tokens to expire. Never rely on the CI OS clock for deterministic test outcomes.

### Reading Expiry from a Trustworthy Source

When the token endpoint returns `expires_in`, clients should rely on that response per the agreed protocol. When using JWTs, the `exp` claim is verified by the resource server after validating the signature and required claims. Do not simply decode a JWT payload on the consumer and trust its contents without verification; unverified JWT claims do not prove token validity.

## 8. Provider Verification: Minting Valid Tokens in the Test Environment

Consumer Pact tests can use sample tokens because requests hit only a mock server. Provider verification, however, runs against a real resource server—so if Spring Security validates JWT signatures, an unsigned sample token receives 401. Three common approaches exist:

### Approach A: Use a Test Issuer / JWT Signed with a Test-Only Key

The test environment configures the resource server to trust a dedicated test public key. Provider verification mints a token with appropriate issuer, audience, expiry, and scopes, signed by the test private key. Never use production private keys or real account tokens.

Advantage: exercises Spring Security's real JWT validation path. Ensure test keys/issuers are accepted strictly in the test profile and never packaged into production.

### Approach B: Run an Emulated Identity Provider in the Integration Environment

Start a test issuer or mock OAuth server capable of issuing tokens, then configure provider tests to validate against that issuer. Useful when testing both token acquisition and the resource server together. Trade-off: adds another moving part to the test environment requiring port/data isolation.

### Approach C: Test the Authentication Adapter Separately, Swap Identity in Provider Contract Tests

If Pact provider verification focuses on payload/HTTP interactions, configure a test authentication adapter supplying deterministic principals/scopes. Note that this test profile alters the authentication path; dedicated security integration tests must still prove the production Resource Server configuration validates tokens properly. Never accidentally disable security filters and claim authentication was tested.

### Provider Verification Skeleton with Test Target

```java
@Provider("product-provider")
@PactBroker
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ProductProviderPactTest {
    @LocalServerPort
    int port;

    @BeforeEach
    void configure(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product sku-42 exists for a reader")
    void prepareAuthorizedProduct() {
        // Seed product in test database.
        // Configure fixture/principal with products:read under test profile.
    }
}
```

This is a test skeleton, not a complete token setup. With a JWT Resource Server, configure a test issuer/public key and supply credentials to verification requests. You can use a Pact verification request filter to replace the Pact's sample token with a valid test token if your Pact JVM version supports it. Replacing credentials must preserve request semantics and matchers; never edit the Pact artifact to embed production tokens.

When targeting a real HTTP server on a random port, `@WithMockUser` or MockMvc post-processors do not apply to external HTTP requests sent by Pact. They only affect security contexts within their respective test executions. To test bearer auth over real HTTP, supply credentials that the test Resource Server actually accepts.

## 9. Provider States and Scopes: Testing Authorization Without Storing Tokens

An interaction may require the caller to hold `products:read`. The contract can describe behavior with valid credentials, while provider verification prepares the appropriate principal/authorization.

Provider states should express business conditions and required permissions:

- `product sku-42 exists for a reader`: product exists, principal has read scope.
- `product sku-42 exists for a writer only`: product exists, principal lacks read scope.
- `product sku-42 does not exist for a reader`: valid principal, resource missing.

Separating cases verifies:

| Request | Token | Expected Outcome | Meaning |
|---|---|---|---|
| GET product | Missing | 401 | Unauthenticated |
| GET product | Expired/invalid | 401 | Credential rejected |
| GET product | Valid, missing `products:read` | 403 | Authenticated but unauthorized |
| GET product | Valid, has `products:read` | 200 or 404 per state | Authorized; outcome depends on resource |

Do not lump every case into a single successful Pact interaction. If the consumer needs to handle 401/403, create separate interactions or separate security tests with explicit provider states. Avoid provider states that flip a global flag bypassing all of Spring Security without real security tests guarding it.

## 10. Isolating Token Caches and Data Between Tests

A common failure mode is a token cache or authorized-client store shared across multiple tests. Test A fetches a read-scoped token; Test B needs a write-scoped token yet accidentally receives the cached token. Another test expires a token, making execution order change outcomes.

Isolation principles:

1. Create separate token providers/caches per test or per explicitly configured application context.
2. Never share static mutable caches across tests.
3. If using Spring OAuth2 Authorized Client Service, clear test client registration/principal entries after each test as needed.
4. Partition caches by client registration, principal, audience, and scope; never reuse tokens across wrong contexts.
5. Use a simulated clock instead of altering the system clock or waiting for real tokens to expire.
6. Mint dedicated test tokens per test suite using test keys and TTLs suited to suite runtime.
7. Never write tokens into assertion messages, HTTP wire logs, Pact files, or CI artifacts.

Example test using an independent token provider:

```java
@Test
void sendsBearerHeaderToProductApi() {
    AccessTokenProvider tokenProvider =
            () -> "contract-test-token-001";

    ProductClient client = new ProductClient(
            webClientPointingToPactMockServer,
            tokenProvider);

    // Invoke client and assert Pact interaction was exercised.
}
```

In real test suites, fixtures can supply distinct tokens per test to catch unintended cache sharing. Token fixtures must remain fake data—never tokens from a production identity provider.

## 11. Preventing Token Leaks Through Pacts, Logs, and CI

Pact Broker and Maven repositories may be accessible to many people and runners. If a real token is written into a Pact, it can persist in artifact history far longer than the token's TTL. An expired token does not make that storage safe: logs, refresh tokens, or related credentials may remain valid.

Protective rules:

- Use fake tokens or non-secret example values in consumer Pact tests.
- Never commit access tokens, refresh tokens, client secrets, private keys, or passwords to Git.
- Disable/redact Authorization headers in HTTP wire logging and exception logs.
- Never print tokens on assertion failures; log only header presence, scheme, or auth status.
- Never upload Pacts/traces containing real credentials as CI artifacts.
- Supply test signing keys from a secret store when tests mint JWTs; restrict permissions and lifespan.
- If real credentials leak, treat it as a secret incident: revoke/rotate at the issuer, assess stored artifacts/logs, and revoke access.

Safe log example:

```text
request.method=GET
request.path=/products/sku-42
authorization.scheme=Bearer
authorization.present=true
authorization.value=[REDACTED]
response.status=200
```

Do not log long token prefixes "for easier debugging" unless there is an explicit security justification. Scheme, presence, and status usually suffice to verify whether headers were attached.

## 12. 401, 403, and Refresh: Do Not Retry Blindly

When calling an API, a token may expire between issuance and provider verification. Consumers must distinguish:

- **401 Unauthorized:** token missing, expired, bad signature, invalid issuer/audience, or rejected.
- **403 Forbidden:** token valid, yet principal lacks sufficient permissions per Resource Server policy.

Not every 401 can be solved by refreshing. A token might have the wrong audience or signature; refreshing and retrying endlessly creates loops. On 403, obtaining a new token rarely helps if scopes/roles have not changed.

A sensible retry policy:

1. Retry refresh at most once when the response indicates an expired/invalid token error the client can recover from.
2. Obtain a fresh token and retry only when the operation is safe or idempotency-protected.
3. Never retry infinitely; enforce attempt caps and timeouts.
4. For order-creating POSTs, do not resend blindly if the request may already have been processed; use idempotency keys or query status before retrying.
5. On 403, surface an authorization error instead of refreshing continuously.

Contract tests can describe 401/403 when the consumer depends on handling them. Retry/refresh logic itself should be tested separately on the token provider and client policy using response fixtures, mock clocks, and deterministic invocation counts.

## 13. Test Allocation Matrix for Short-Lived Tokens

| Scenario | Responsible Test | What Must Be Proven |
|---|---|---|
| Client attaches Bearer header to Product API | Consumer Pact test | Header sent per matcher; independent of real token value |
| Consumer fetches access token from issuer | Token client integration/contract test | Token request and response handled accurately |
| Valid token is cached | Token provider unit test | Issuer is not called unnecessarily |
| Token near expiry | Unit test with clock | Refreshes before safety threshold |
| Expired token | Unit/security integration test | Old token rejected; client fetches new token per policy |
| Token lacks scope | Provider security test | 403 per API policy |
| Bad signature/issuer/audience | Resource Server integration test | 401; authentication not bypassed |
| Provider response with valid token | Pact provider verification | Real interaction satisfies contract |
| Parallel test runs | Isolation test | No cross-test token/cache/principal bleed |
| CI Pact publish and logs | Pipeline/security check | Artifacts and logs contain no real secrets |

A fast test suite does not need to boot an identity provider for every Pact interaction. Yet at least one set of security integration tests must prove the resource server genuinely validates credentials under production-like configuration.

## 14. Common Failures and How to Investigate

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Pact consumer test fails because token differs per run | Exact-match Authorization header | Use non-secret fixture and Bearer header matcher |
| Provider verification returns 401 while consumer Pact passes | Sample token rejected by test Resource Server | Supply test JWT/test issuer or request filter swapping in valid test token |
| First test passes, next test gets 401 | Shared token cache or order-dependent clock/expiry | Isolate caches, inject clock, reset authorized-client store |
| CI occasionally fails due to token expiry | Real short-TTL token used while suite runs slowly | Use test issuer/token fixtures and suitable TTLs; never rely on live tokens |
| 403 treated like expired token | Authentication and authorization conflated | Separate 401/403 policies, inspect scopes/authorities |
| Retried request creates duplicate orders | Non-idempotent POST retried | Use idempotency keys and check state before retrying |
| Pact Broker artifact contains credential | Real token written into Pact | Halt artifact distribution, revoke/rotate secret, audit logs/artifacts |
| `@WithMockUser` passes yet HTTP provider verification gets 401 | Test security context does not apply to external HTTP requests | Supply test credentials accepted by the Resource Server |
| Fresh token still rejected | Wrong audience/issuer/scope/key or clock skew | Inspect verified claims, issuer metadata, key rotation, and clocks |

When investigating, never ask to print the full token. Record request ID, verified issuer, audience/scopes without leaking credentials, expiration timestamp, and error code. If tokens must be compared, use safe fingerprints per internal policy rather than logging token strings.

## 15. Integrating Token Tests into CI/CD

A pipeline can be layered as follows:

```mermaid
flowchart TD
    A[Consumer commit] --> B[Unit tests: token cache and clock]
    B --> C[Token client tests with test issuer]
    C --> D[Consumer Pact test with fixture token]
    D --> E[Publish Pact without real credential]
    F[Provider commit] --> G[Start Spring Resource Server]
    G --> H[Configure test issuer or test signing key]
    E --> I[Pact Broker]
    I --> J[Provider verification with valid test identity]
    H --> J
    J --> K[Publish verification result]
    K --> L[can-i-deploy for target environment]
```

In CI:

1. Consumer Pact tests use token fixtures or non-secret sample tokens, verifying headers and response contracts.
2. Token lifecycle tests use mock clocks, test issuers, and dedicated test credentials.
3. Provider verification uses valid test-environment tokens with controlled issuer/audience/scopes.
4. Publish Pacts and verification results under immutable application versions.
5. Evaluate deployment compatibility via Pact Broker data.
6. Redact Authorization headers and keep secrets out of Pact artifacts and logs.

If the pipeline needs a private key to sign test JWTs, keep that key test-only, retrieve it from a secret store, and configure only the test resource server to trust it. Never copy production private keys into CI. After tests complete, destroy or clean up tokens/caches/fixtures per runner lifecycle.

## 16. Hands-On Exercise with the Product API

On `checkout-consumer` and `product-provider`, perform the following:

1. Decouple `AccessTokenProvider` from `ProductClient`; have the production implementation use Spring's OAuth2 Client mechanism.
2. Write a Pact consumer test calling the real client against the mock server using fixture token `contract-test-access-token`.
3. Configure a matcher for the Authorization header enforcing the Bearer scheme instead of exact token value matching.
4. Confirm the generated Pact file contains no real access tokens, refresh tokens, or secrets.
5. Write token cache tests using `Clock.fixed`: valid cached tokens are reused; near-expiry tokens trigger refresh.
6. Write tests for the token endpoint using a test issuer/mock server; verify `expires_in`, token type, and issuance errors.
7. Configure provider verification with a test JWT/test issuer genuinely accepted by Spring Resource Server.
8. Create a provider state with an existing product and a principal holding `products:read`; verify a 200 response.
9. Write dedicated tests for missing token (401) and missing scope (403).
10. Run tests in parallel or reordered sequence to confirm token caches and provider states do not leak across tests.
11. Inspect CI logs/artifacts to confirm Authorization values are not recorded.

### Results Tracking Table

| Check | Expected Result | Actual Result |
|---|---|---|
| Consumer sends Bearer header | Pact interaction matches | Record PASS/FAIL |
| Token value changes across issuances | Pact content still enforces same header rule | Record PASS/FAIL |
| Valid token | Uses cached token appropriately | Record PASS/FAIL |
| Expired/near-expiry token | Refreshes per policy without sleep | Record PASS/FAIL |
| Provider receives valid test token | 200 per provider state | Record PASS/FAIL |
| Missing token | 401 | Record PASS/FAIL |
| Missing scope | 403 | Record PASS/FAIL |
| Parallel test execution | No cross-test token or fixture bleed | Record PASS/FAIL |
| Pact/logs/artifacts | Contain no real credentials | Record PASS/FAIL |

Do not mark PASS merely because consumer Pact tests ran against the mock server. Provider verification and security tests must run against controlled authentication configurations to prove their respective layers.

## 17. Self-Assessment

You have mastered this topic when you can explain:

- Why short-lived access tokens are runtime data rather than immutable values to record in Pacts.
- Which Bearer header and API behaviors contracts should protect, and which test layers cover token acquisition/expiry/refresh.
- Why consumer Pact tests can use fixture tokens while provider verification with a real Resource Server requires valid test credentials.
- How to use a mock clock to test expiry without waiting or sleeping.
- Why 401 and 403 must be handled differently.
- How to isolate token caches, provider states, issuers, and scopes across tests.
- How to prevent real tokens from leaking through Pact Broker, logs, and CI artifacts.

**Core takeaway:** preserve communication contracts by verifying Bearer headers and stable API behavior; treat short-lived tokens as replaceable runtime fixtures; and test issuance, expiry, refresh, and authorization in dedicated layers. When tokens are not hard-coded into Pacts and test data is isolated, contract tests remain stably repeatable while still protecting the security boundaries of Java/Spring applications.
