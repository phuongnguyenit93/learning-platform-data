# Testcontainers for Identity Providers in Token Integration Testing

## 1. Why Run a Real Identity Provider in Integration Tests?

A service protecting APIs with OAuth 2.0/OIDC typically relies on an Authorization Server (AS) or Identity Provider (IdP) for metadata, signing keys, access tokens, and authentication information. Unit tests can mock `JwtDecoder`, `OAuth2AuthorizedClientManager`, or the token endpoint, but mocks do not prove that the full protocol works properly when the service connects to a real IdP.

Bugs that typically surface only during integration:

- The issuer (`iss`) in the discovery document does not match the issuer configured on the resource server.
- Wrong JWKS URI, signing keys fail to load, or `kid` is not recognized.
- The token endpoint rejects client credentials, client secret, or scope.
- A token is issued, yet its audience (`aud`) is not intended for the API under test.
- The service accepts a JWT with a valid signature but omits audience, expiration, or scope checks.
- The IdP's realm/client/role configuration differs from the application's assumptions.
- The container has not finished starting yet, yet the test already sends requests.
- Tests pass on a developer's machine but fail in CI because Docker, ports, or networking differ.

**Testcontainers** lets tests spin up real dependencies in containers, configure endpoints dynamically, and clean up containers according to the test lifecycle. For this lesson, we use Keycloak as the OIDC IdP example; the principles also apply to other OAuth/OIDC-compatible IdPs if an appropriate image or test environment is available.

The goal is to verify the **IdP → token issuance → service/resource server token validation → API authorization** flow in an isolated, repeatable environment independent of the production IdP.

## 2. Testing Architecture and Boundaries to Verify

```mermaid
flowchart LR
    T[JUnit integration test] -->|Start / configure| C[Testcontainers]
    C --> K[Keycloak IdP]
    T -->|Token request| K
    K -->|Access token + discovery + JWKS| T
    T -->|Bearer token| S[Service under test]
    S -->|JWKS / discovery if configured| K
    S -->|Verify iss, aud, exp, scope| S
    S -->|Allow / reject| T
```

An integration test should verify these boundaries:

1. **Container lifecycle:** the IdP actually starts, is ready to accept requests, and is cleaned up after tests.
2. **OIDC discovery:** the service reaches the well-known endpoint; the issuer and endpoints are correct.
3. **Client authentication:** the test client authenticates against the token endpoint using the registered method.
4. **Token issuance:** the AS issues an access token with the expected type, audience, scope, and lifetime.
5. **JWT validation or introspection:** the resource server verifies the token using the IdP's real keys/metadata.
6. **Authorization:** endpoints allow operations only when scopes and policies are satisfied.
7. **Negative cases:** tokens with wrong issuer/audience, expired tokens, invalid signatures, missing scopes, or wrong client credentials are properly rejected.

Mocks remain useful for unit testing rare error handling or simulating timeouts. However, IdP integration tests must use **real tokens and metadata issued by the test IdP** to verify the contract across components.

## 3. Choosing an IdP and Configuring the Test Environment

Keycloak is a common choice because it runs standalone and supports OIDC discovery, authorization code, client credentials, service accounts, JWT access tokens, JWKS, and admin APIs. For another IdP, pick a vendor-supported image/tag and determine how to provision the corresponding realm/tenant/clients.

Principles:

- **Pin image versions:** choose a version approved by the testing team, e.g., `quay.io/keycloak/keycloak:26.0.7`; do not use `latest` because behavior can change unexpectedly.
- **Use a dedicated test realm:** e.g., `token-test`; do not import production data.
- **Create separate clients per purpose:** e.g., `orders-service` using client credentials and `web-test-client` using authorization code + PKCE if testing user flows.
- **Use synthetic credentials:** secrets valid only inside the test container/fixture; do not use production credentials.
- **Grant audience and scopes intentionally:** configure an audience mapper or client scope so the token actually carries the API's audience.
- **Keep test configuration in test resources:** do not include realm exports, test users, or client fixtures in production artifacts.
- **Do not expose admin ports to public networks:** Testcontainers should only expose required ports in the test environment.

Do not share a single realm across parallel test suites if tests mutate users, clients, roles, or keys. You can create a dedicated realm/container per class/suite, or use immutable fixture data with separate clients per test group.

## 4. Starting Keycloak with Testcontainers

### 4.1. Dependencies

With Gradle, use the Testcontainers BOM to manage aligned versions across modules. Conceptual example:

```kotlin
dependencies {
    testImplementation(platform("org.testcontainers:testcontainers-bom:<approved-version>"))
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:testcontainers")

    testImplementation("org.junit.jupiter:junit-jupiter")
}
```

Replace `<approved-version>` with the project-selected version aligned with other Testcontainers dependencies. Check the documentation for the version in use since module coordinates/APIs can change between major versions. Do not mix different Testcontainers versions in the same test runtime.

### 4.2. Declaring the Container

Java example using `GenericContainer`:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import org.testcontainers.utility.MountableFile;

@Testcontainers
class IdentityProviderIntegrationTest {

    private static final String REALM = "token-test";

    @Container
    static final GenericContainer<?> IDP =
        new GenericContainer<>(
            DockerImageName.parse("quay.io/keycloak/keycloak:26.0.7")
        )
        .withEnv("KC_BOOTSTRAP_ADMIN_USERNAME", "test-admin")
        .withEnv("KC_BOOTSTRAP_ADMIN_PASSWORD", "test-admin-password")
        .withCopyFileToContainer(
            MountableFile.forClasspathResource("keycloak/realm-test.json"),
            "/opt/keycloak/data/import/realm-test.json"
        )
        .withCommand("start-dev", "--import-realm")
        .withExposedPorts(8080)
        .waitingFor(
            Wait.forHttp(
                "/realms/" + REALM + "/.well-known/openid-configuration"
            )
            .forPort(8080)
            .forStatusCode(200)
        );

    static String issuerUri() {
        return "http://" + IDP.getHost() + ":"
            + IDP.getMappedPort(8080) + "/realms/" + REALM;
    }

    @Test
    void identityProviderIsReady() {
        // Test the discovery document with an HTTP client.
    }
}
```

This is an illustrative example of the Testcontainers/JUnit API; realm import and commands must match the pinned Keycloak version. `KC_BOOTSTRAP_ADMIN_USERNAME` and `KC_BOOTSTRAP_ADMIN_PASSWORD` are admin credentials **for the test container only**. Keycloak imports realms from `/opt/keycloak/data/import` when started with `--import-realm`.

The wait strategy checks the realm's discovery endpoint rather than just sleeping for a fixed period. When discovery returns HTTP 200, tests have a firmer basis to proceed; you still need to inspect the discovery contents and actual issuer.

`getHost()` and `getMappedPort(8080)` retrieve the container's dynamic host/port. Do not hardcode `localhost:8080`, as Testcontainers typically maps container ports to different host ports.

### 4.3. Starting Containers with the Right Lifecycle

A static `@Container` usually keeps one container shared across tests in a class and is cleaned up by the extension after the class. If tests need independent realm state per method, consider separate container instances or resetting data safely.

Do not start a fresh container for every test method unnecessarily: that slows down the suite and increases Docker load. Conversely, do not share a container across different test suites if they can mutate the same realm/clients/keys.

In CI, the Docker daemon must be available and security tests should actually run. If you allow skipping tests when Docker is absent on a developer's machine, ensure the pipeline enforces a job that runs these tests; never let the entire integration suite be silently skipped.

## 5. Importing Realm, Clients, and Service Accounts for Tests

### 5.1. Realm Fixture

A fixture file might live at:

```text
src/test/resources/
  keycloak/
    realm-test.json
```

Abbreviated example of key fields:

```json
{
  "realm": "token-test",
  "enabled": true,
  "clients": [
    {
      "clientId": "orders-service",
      "enabled": true,
      "protocol": "openid-connect",
      "publicClient": false,
      "clientAuthenticatorType": "client-secret",
      "secret": "test-only-secret",
      "serviceAccountsEnabled": true,
      "standardFlowEnabled": false,
      "directAccessGrantsEnabled": false
    }
  ]
}
```

This is an **illustrative fragment**, not a complete realm export for every Keycloak version. Real configurations may require client scopes, audience mappers, role mappings, or user fixtures depending on the tests. The secret in the fixture is used only with the IdP container created for tests.

For client credentials, `serviceAccountsEnabled` must be enabled. If tests need a specific scope such as `orders.read`, configure the corresponding client scope/mapper and assign it to the client per the Keycloak version in use. If tests require `aud=api://orders`, add an appropriate audience mapper; do not assume tokens automatically contain this audience just because the client ID is `orders-service`.

### 5.2. Realm Import and Fixture Verification

Once the IdP is ready, tests should verify essential settings via the OIDC/token endpoints or Admin API during fixture setup:

- Realm has the right name and is enabled.
- Client has the right ID, is enabled, and uses the right authentication method.
- Service account is enabled if testing client credentials.
- Audience mapper issues the right API audience.
- Client scopes/roles are granted with the right scope.
- Test users and clients have only the minimum necessary permissions.
- No production credentials or users are in the realm import.

Do not let tests silently create a client with broad admin privileges just to "make the test pass"; doing so hides real permission configuration bugs.

## 6. Verifying OIDC Discovery and JWKS

### 6.1. Discovery Document

OIDC discovery is typically accessed at:

```http
GET /realms/token-test/.well-known/openid-configuration HTTP/1.1
Host: <testcontainers-host>:<mapped-port>
```

The document returns endpoints and metadata, for example:

```json
{
  "issuer": "http://<host>:<mapped-port>/realms/token-test",
  "authorization_endpoint": "http://<host>:<mapped-port>/realms/token-test/protocol/openid-connect/auth",
  "token_endpoint": "http://<host>:<mapped-port>/realms/token-test/protocol/openid-connect/token",
  "jwks_uri": "http://<host>:<mapped-port>/realms/token-test/protocol/openid-connect/certs",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public"]
}
```

The document above is an abbreviated example. Tests should read the actual JSON and verify:

- Successful HTTP status.
- `issuer` matches the issuer configured on the resource server exactly.
- `token_endpoint` and `jwks_uri` are under the expected host/realm.
- Required endpoints are supported.
- No configuration points back to an internal hostname/port unreachable from the test JVM.

### 6.2. Issuer Must Match Exactly

A common pitfall is discovery returning the issuer:

```text
http://localhost:49152/realms/token-test
```

while the application configures:

```text
http://keycloak:8080/realms/token-test
```

Both URLs may point to the same container in different network contexts, but they are **not the same issuer string**. The resource server checks `iss` against its configured value and can reject the token.

When the service and IdP run in two different network environments:

- If the service runs in the test JVM on the host, use the host and mapped port reachable from the JVM.
- If the service also runs inside the Docker network, use the configured network alias and container port; the IdP must advertise the exact URL the service uses as its issuer.
- If configuring Keycloak hostname/frontend URL, ensure the discovery document and `iss` claim agree with the URL used by the verifier.
- Do not "fix" the error by disabling issuer validation.

### 6.3. JWKS

`jwks_uri` returns public keys so the resource server can verify JWT signatures. Tests can verify the endpoint works and contains a key matching the `kid` in the JWT header. Do not hardcode a test public key in the resource server if the goal is to test real JWKS integration.

The JWKS cache may hold keys for a period; key rotation tests need to verify explicitly how the verifier refreshes upon encountering a new `kid` and how it behaves when an old key is removed. Do not assume every library re-fetches JWKS immediately after a single failure.

## 7. Obtaining a Real Access Token from the Token Endpoint

For a service account, the test sends a client credentials grant:

```http
POST /realms/token-test/protocol/openid-connect/token HTTP/1.1
Host: <testcontainers-host>:<mapped-port>
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <test-client-credentials>

grant_type=client_credentials&scope=orders.read
```

A successful response may include:

```json
{
  "access_token": "<test-access-token>",
  "expires_in": 300,
  "token_type": "Bearer",
  "scope": "orders.read"
}
```

Do not log the `access_token` value. When using HTTP Basic, client ID and secret must be `application/x-www-form-urlencoded` encoded before concatenating and Base64-encoding per RFC 6749; do not concatenate raw strings if credentials contain special characters.

Java example using `HttpClient` (simplified):

```java
HttpClient http = HttpClient.newHttpClient();

String tokenEndpoint = issuerUri()
    + "/protocol/openid-connect/token";

String form = "grant_type=client_credentials"
    + "&scope=orders.read";

String encodedClientId = URLEncoder.encode(
    "orders-service", StandardCharsets.UTF_8
);
String encodedSecret = URLEncoder.encode(
    "test-only-secret", StandardCharsets.UTF_8
);
String basicValue = Base64.getEncoder().encodeToString(
    (encodedClientId + ":" + encodedSecret)
        .getBytes(StandardCharsets.UTF_8)
);

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create(tokenEndpoint))
    .header("Content-Type", "application/x-www-form-urlencoded")
    .header("Authorization", "Basic " + basicValue)
    .POST(HttpRequest.BodyPublishers.ofString(form))
    .build();

HttpResponse<String> response = http.send(
    request, HttpResponse.BodyHandlers.ofString()
);

assertEquals(200, response.statusCode());
// Parse JSON to extract access_token; do not print the response body to logs.
```

The illustrative snippet requires corresponding JDK imports (`java.net.http`, `java.net`, `java.nio.charset`, `java.util`, and a JSON library for parsing). In real tests, encapsulate this into a helper returning tokens to tests and mask sensitive data if assertions fail.

After receiving a token, inspect metadata/claims using the verifier or test resource server. Decoding a JWT to inspect its payload is only for test debugging; **decoding does not verify the signature** and cannot substitute for the verification step.

## 8. Connecting the Service Under Test to the IdP Container

If the service uses Spring Security Resource Server with JWT, you can configure the issuer URI from Testcontainers:

```java
@DynamicPropertySource
static void securityProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.security.oauth2.resourceserver.jwt.issuer-uri",
        IdentityProviderIntegrationTest::issuerUri
    );
}
```

The class name in the method reference must match the actual test class. For tests using `@Container`, ensure the container is ready before Spring initializes beans needing issuer metadata; use a lifecycle pattern appropriate for your Spring/Testcontainers version. You can start the container explicitly in static setup if extension ordering evaluates properties too early.

The resource server should check issuer and audience. In Spring Security, an audience validator can be added to the JWT decoder, for example:

```java
OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
    jwt.getAudience().contains("api://orders")
        ? OAuth2TokenValidatorResult.success()
        : OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", "Unexpected audience", null)
        );

OAuth2TokenValidator<Jwt> defaults =
    JwtValidators.createDefaultWithIssuer(issuerUri());

jwtDecoder.setJwtValidator(
    new DelegatingOAuth2TokenValidator<>(
        defaults,
        audienceValidator
    )
);
```

This snippet illustrates validator configuration, not the full bean setup. Besides issuer/audience, the resource server must check expiration/token type per profile and convert `scope` into authorities properly. If using opaque tokens, configure the introspection endpoint/client authentication and validate audience/tenant/active status per the IdP contract instead of applying a JWT decoder.

Do not disable the security filter chain in integration tests just to "call endpoints easily"; tests must traverse the exact authentication/authorization path the application uses.

## 9. Recommended Integration Test Suite

### 9.1. Discovery and Token Issuance Tests

| Test | Action | Expected Result |
| --- | --- | --- |
| T1 — IdP ready | GET realm OIDC discovery | HTTP 200, valid JSON |
| T2 — Issuer consistency | Compare discovery issuer with resource server configured issuer | Exact match |
| T3 — JWKS | GET `jwks_uri`, read key set | Valid keys present; key ID can be matched against JWT |
| T4 — Client credentials | Request token using valid client fixture | AS returns access token |
| T5 — Invalid client | Use wrong secret | AS rejects; no token issued |
| T6 — Disabled client | Disable client or service account in fixture | AS rejects per configuration |
| T7 — Scope | Request permitted scope and disallowed scope | Token only has AS-permitted rights or request is rejected |
| T8 — Audience mapper | Request token for Orders API | Token has `api://orders` audience per contract |

### 9.2. Resource Server and Authorization Tests

| Test | Input | Expected Result |
| --- | --- | --- |
| T9 — Valid token | Token issued by test IdP with right issuer/audience/scope | API allows if business policy passes |
| T10 — Wrong issuer | Token from another issuer | `401 Unauthorized` |
| T11 — Wrong audience | Valid token intended for another API | `401 Unauthorized` or token error per contract |
| T12 — Missing scope | Right audience, but lacks endpoint-required scope | `403 Forbidden` |
| T13 — Expired token | Expired token | `401 Unauthorized` |
| T14 — Tampered signature | Modified payload/header keeping old signature | `401 Unauthorized` |
| T15 — Malformed token | Malformed bearer token | Rejected safely; no 500 |
| T16 — Wrong token type | ID token sent as access token | Rejected per token profile/policy |
| T17 — Tenant mismatch | Tenant A token on tenant B route/context | Rejected by tenant binding |
| T18 — Resource permission | Right scope, but user/service lacks permission on the record | `403` or generic response per policy |

### 9.3. Operational and Key Lifecycle Tests

- **JWKS key rotation:** issue a token with a new key, verify the verifier recognizes the new `kid` after refresh; confirm old-key acceptance duration per policy.
- **Container restart:** test discovery/JWKS/token endpoints after restarting the IdP; do not use stale endpoints/ports.
- **Client secret rotation:** test token requests with the new secret and rejection of the old secret after applying rotation in fixtures.
- **Clock skew:** test tokens near `exp`/`nbf` boundaries per clock policy; avoid long `Thread.sleep` waits.
- **AS unavailable:** resource server handles JWKS/introspection load failures per failure policy; do not default to accepting unverified tokens.
- **Parallel tests:** tests do not contend on realms/clients/users or wipe each other's state.
- **Cleanup:** containers stop after the suite and leave no stray test resources or ports behind.

It is not necessary to run every key rotation/revocation test on every commit if costly; you can split into smoke integration and security regression suites, provided critical cases execute periodically in CI.

## 10. Testing Authorization Code + PKCE When User Flows Exist

Client Credentials only verifies service identity. If the application also supports user login via OIDC, add tests for Authorization Code + PKCE:

1. Create a public client or confidential client depending on application type and enable Standard Flow in the test realm.
2. Generate a random `code_verifier` and S256 `code_challenge`.
3. Navigate to the authorization endpoint with `response_type=code`, `client_id`, `redirect_uri`, `scope=openid`, and the challenge.
4. Log in with a dedicated test user fixture.
5. Receive the authorization code via the test harness redirect URI.
6. Exchange the code at the token endpoint with `code_verifier`.
7. Check the ID token for the client, access token for the API, and relevant claims.
8. Attempt reused code, wrong verifier, wrong redirect URI, and mismatched state; these cases must be rejected.

ID tokens and access tokens have different audiences and purposes. Tests must prove the API does not accept an ID token merely because it is a JWT signed by the same IdP.

Do not use Direct Access Grants / Resource Owner Password Credentials just to simplify login tests if the system does not intend to support that flow. Test the exact flow used by the production application.

## 11. Common Testcontainers Pitfalls

| Error | Cause | Resolution |
| --- | --- | --- |
| Container not ready | Waiting only for process start or fixed `sleep` | Use a readiness check against the real discovery/token endpoint |
| Port unreachable | Hardcoded container port | Use `getHost()` and `getMappedPort()` |
| `issuer` mismatch | Discovery advertises a different hostname/port than resource server | Use one consistent URL and check exact issuer |
| Realm not imported | Wrong import path, realm name, or command | Check startup logs and realm discovery |
| Token missing audience | Audience mapper/client scope not configured | Configure mapper and inspect actual claims |
| Token missing scope | Client scope/role not attached or scope disallowed | Check realm fixture and AS policy |
| Tests pass when security is disabled | Tests call controller directly or mock filter chain | Send HTTP requests through the server/security filter chain |
| Intermittent JWKS errors | Caching/key rotation/parallel tests | Pin image, isolate realms, and check `kid`/refresh policy |
| Passes locally, fails in CI | Different Docker daemon, architecture, image pull, or network | Standardize Docker runner, pin images, and capture container logs |
| Using `latest` | Image changes between runs | Pin tested version or digest |
| Test data leaking to other environments | Fixtures contain real credentials or realms | Use only synthetic credentials and isolated test realms |

### 11.1. Avoiding Thread.sleep

Example to avoid:

```java
IDP.start();
Thread.sleep(10_000);
callTokenEndpoint();
```

A fast machine might be ready before 10 seconds, whereas slow CI might still not be ready. Sleeping slows down tests and does not verify that the actual service is healthy.

Use a wait strategy with a timeout, check a readiness endpoint, and report container logs upon timeout. If readiness requires multiple steps (realm import then discovery), wait on the specific endpoint representing the required state.

### 11.2. Do Not Mask Errors with Infinite Retries

Bounded retries help with transient errors. However, if the issuer is wrong, client secret is wrong, or realm failed to import, infinite retries only hang the test. Retry only identified transient errors, set an overall timeout, and print safe diagnostic metadata.

## 12. Data and Credential Safety in Integration Tests

Test environments still require security discipline:

- Use synthetic secrets/users valid only within the test container.
- Do not read or reuse production credentials, realm exports, signing keys, or tokens.
- Do not commit private keys or issued tokens; if fixtures need test keys, generate test-only keys and restrict permissions.
- Do not write Authorization headers, client assertions, access tokens, refresh tokens, or passwords to logs on assertion failures.
- Do not expose Keycloak admin ports or container ports broadly to external networks.
- Use dedicated realms, tenants, and synthetic data; avoid real PII.
- Delete temporary data and stop containers after the suite.
- Keep Docker images pinned and control image sources; do not pull arbitrary images from untrusted registries.

If using Testcontainers reuse mode to speed up runs, understand that container state may persist across runs. Do not reuse a realm with mutable state without safely resetting it; do not let credentials or test data survive beyond the intended lifecycle.

## 13. Integrating into CI/CD

A testing pipeline can be structured as:

```mermaid
flowchart TD
    A[Compile + unit tests] --> B[Start Docker runner]
    B --> C[Start IdP Testcontainer]
    C --> D[OIDC discovery + token issuance]
    D --> E[Resource server integration tests]
    E --> F[Negative security tests]
    F --> G[Collect sanitized reports]
    G --> H[Stop containers + cleanup]
```

Conditions to guarantee:

1. CI runners have a properly configured Docker daemon or Testcontainers Cloud/remote runtime.
2. Image tags/digests and Testcontainers dependencies are pinned.
3. Cache images if needed to optimize time, without bypassing version checks.
4. Tests use dynamic ports and do not depend on a pre-installed service on the runner.
5. If the IdP container fails to start, the job must fail explicitly with appropriate logs; never mark a security suite as passed when tests were skipped.
6. Run negative tests for issuer/audience/scope/signature and verify endpoints actually traverse the security chain.
7. Report artifacts contain only safe metadata; do not attach tokens, passwords, private keys, or full sensitive responses.
8. Set timeouts for container startup and test suites; ensure cleanup runs even when tests fail.

You do not need to run an IdP container for every test method. Using one container per class/suite with an immutable realm fixture is usually efficient; tests that mutate state must isolate or explicitly reset it.

## 14. IdP Test Acceptance Checklist

Before treating the integration suite as valid, verify:

- [ ] IdP is a real version-pinned container; mocks are not substituted for the components being verified.
- [ ] Test realm/clients/service accounts/users are created from explicit fixtures.
- [ ] Discovery endpoint and issuer are verified for exact match.
- [ ] JWKS is fetched from IdP metadata and verifies signatures.
- [ ] Token endpoint actually issues access tokens to valid clients.
- [ ] Tokens carry the expected audience/scopes; tests do not just decode payloads.
- [ ] API tests traverse the real security filter chain/resource server.
- [ ] Wrong issuer, wrong audience, expired tokens, signature tampering, and missing scopes are all rejected.
- [ ] OIDC ID tokens are not confused with access tokens.
- [ ] Container readiness, port mapping, lifecycle, parallelism, and cleanup are tested.
- [ ] Sensitive credentials/responses are masked from logs and CI artifacts.
- [ ] CI enforces running the security integration suite with Docker available.

## 15. Takeaways and References

**Testcontainers for identity providers** verifies the real contract between the application and the AS/IdP in a reproducible environment. Tests are valuable when the container is genuinely ready, realms/clients are properly configured, discovery/JWKS/token endpoints work, the service verifies issuer/audience/scope, and invalid tokens are rejected. Containers are test infrastructure only; they do not replace proper authorization policy design.

References:

- [Testcontainers for Java — Documentation](https://java.testcontainers.org/): container APIs, JUnit integration, wait strategies, and lifecycle.
- [Testcontainers — Generic Container](https://java.testcontainers.org/features/creating_container/): creating containers from Docker images and runtime configuration.
- [Keycloak — Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/): realms, clients, service accounts, client scopes, and audience mappers.
- [Keycloak — Securing Applications and Services Guide](https://www.keycloak.org/docs/latest/securing_apps/): OIDC endpoints, adapters/integration, and resource servers.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): discovery metadata and issuer.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client credentials, token endpoint, and client authentication.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and token structure.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): validating JWT issuer/audience and token context.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and validation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource when requesting access tokens.
