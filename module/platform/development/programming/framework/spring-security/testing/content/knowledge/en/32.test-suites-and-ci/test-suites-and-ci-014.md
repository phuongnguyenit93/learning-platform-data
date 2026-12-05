# Keeping CI Environments Independent of Production Accounts and Services

## 1. Why is this a mandatory requirement for a security test suite?

Consider a Spring Boot app with a login API, JWT resource protection, calls to an OAuth2 Identity Provider, and session/refresh token storage in Redis. On a developer workstation, the test author might be connected to a VPN with environment variables pointing to real services. When tests move to CI, an unconstrained configuration can cause a test to:

- Send passwords or client secrets to the production Identity Provider.
- Request access tokens using production accounts, create real sessions, or trigger MFA.
- Call endpoints that mutate real users' data.
- Use production Redis/databases to store sessions, authorized clients, or refresh tokens.
- Fetch JWKS/discovery from production, making tests network-dependent and causing unexpected failures when production changes.
- Leak secrets in CI logs when requests fail or test frameworks print headers.

The test suite might report **PASS** while still representing an environmental boundary incident. Conversely, when a production service has an outage, isolated tests should not fail if their goal is merely testing security filters, access permissions, or application logic.

This lesson belongs to the **Test Suites and CI** chapter of the **SPRING_SECURITY_TESTING** module: verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet/MockMvc and Reactive/WebTestClient with `@WithMockUser`, SecurityContext, and simulated JWT/OAuth2/OIDC. The focus is **ensuring tests and CI pipelines never require production accounts, keys, tokens, or services**, while still delivering sufficient evidence that security mechanisms work.

Learning objectives:

1. Establish the rule "CI has zero production write paths or login privileges".
2. Separate dummy credentials, test secrets, test signing keys, real test-environment tokens, and production credentials.
3. Use mock Authentication for its proper purpose; use decoder/IdP/JWKS/introspection stubs when testing real protocols.
4. Isolate databases, caches, sessions, cookies, OAuth2 authorized clients, and state between tests.
5. Place guardrails in Spring config, pipelines, credentials, and networks rather than relying on profile names alone.
6. Write tests checking HTTP 200/401/403 and failure modes when dependent services are unavailable.
7. Design a verification matrix to catch accidental production calls before merge or deploy.

## 2. Defining the boundary: what does "production-independent test" mean?

Tests are not independent if CI must log into real user accounts, borrow production private keys, use real refresh tokens, or require a live production token endpoint to finish routine unit/integration tests.

Tests are independent when:

- CI **holds no production credentials**, not even read-only accounts unless explicitly authorized for an isolated, approved test.
- Security tests use **dummy data, test environments, and controlled mock servers**; all writes target CI-dedicated resources only.
- Test-generated tokens, certificates, and signing keys are never trusted by production, and vice versa.
- Dependency URLs are declared explicitly via test config; missing environment variables **fail closed** rather than falling back to production defaults.
- Outbound Internet/internal service egress is restricted at the CI runner infrastructure level in case a test bypasses config.
- Steps genuinely verifying production compatibility live in **a separate pipeline or privileged environment** with strict bounds, observability, and approvals, never mixed into routine PR tests.

**Safety goal:** an untrusted pull request must be unable to extract production secrets or freely call production APIs simply by containing test code.

### 2.1. Layers to control

```mermaid
flowchart TD
    C["CI runner for PRs"] --> P["Spring profile ci + guardrails"]
    P --> T["MockMvc / WebTestClient"]
    T --> S["SecurityFilterChain / SecurityWebFilterChain"]
    S --> F["Authentication fixture or real decoder"]
    F --> I["Internal stub IdP / JWKS / introspection"]
    T --> DB["Dedicated Testcontainers database / cache"]
    T --> API["Partner API HTTP stub"]
    C --> E["Network egress policy: approved targets only"]
    E -. "Block production targets" .- X["Production IdP / database / API"]
    C -. "Contains zero production secrets" .- X
```

This diagram highlights **defense in depth**: a test profile is only one layer and cannot replace secret segregation, environment isolation, and egress blocking.

## 3. Mapping dependencies that could let CI touch production

| Component | Sign of accidental production use | Test replacement | How to verify the boundary |
| --- | --- | --- | --- |
| Database | JDBC URL taken from production env var | PostgreSQL Testcontainers or dedicated test DB | Assert host/database is test-owned; account lacks prod rights |
| Redis/session store | `spring.data.redis.host` points to real cluster | Redis Testcontainers or suitable in-memory impl | Per-test namespace/instance, TTL, and cleanup |
| OAuth2/OIDC issuer | `issuer-uri` is real IdP | Local issuer/JWKS stub, or mock Authentication | Confirm endpoints called are stubs or decoder uses test keys |
| JWT verification | Production public key/JWK set | Dedicated test RSA/EC key pair | Test-key-signed token passes; other keys rejected |
| Opaque token | Production introspection URL | Introspection HTTP stub | Test observes POST to stub; `active=false` rejected |
| OAuth2 Client | Real Client ID/secret, real token endpoint | Mock `OAuth2AuthorizedClientManager` or token endpoint stub | Zero OAuth2 grants sent to external hosts |
| Session/cookie | Cookies exported from a personal browser | Fresh `MockHttpSession`/`WebSession` and test cookies | Alice and Bob never share sessions |
| Email/SMS/MFA | Real SMTP/SMS provider | In-memory outbox, fake gateway, and test OTP verifier | Zero notifications sent to real users |
| Object storage | Production bucket | Container/local emulator or dedicated CI bucket | Prefixes/buckets/credentials scoped to tests |
| Partner HTTP API | Base URL with production default | `MockRestServiceServer`, WireMock, or `MockWebServer` | Verify outbound requests hit stub and zero real traffic |
| Observability | Tokens/logs shipped to production monitoring | Test collector or exporter disabled | Secrets scrubbed; no exporters pointing to production |

**Important:** A "staging" service can still share databases, issuers, or signing keys with production if operational configuration is not truly isolated. Relying solely on names like `staging`/`test` is insufficient; verify real identities, credentials, endpoints, and permissions.

## 4. Three test tiers and simulation depth

You do not need a full-protocol Identity Provider for every test. Layer clearly so the suite stays fast yet provides real evidence:

| Tier | Test input | Actually executed components | Not yet proved |
| --- | --- | --- | --- |
| **Fast authorization test** | `@WithMockUser`, `with(user())`, `jwt()`, `mockJwt()` | Security filter chain and authorization over pre-populated Authentication | Passwords, JWT signatures, token exchanges |
| **Protocol integration test** | Test Basic credentials, real signed compact JWT, OAuth2/OIDC callback from IdP stub | Authentication filters/providers/decoders and protocol validation | Absolute compatibility with production IdP |
| **Isolated end-to-end test** | Real HTTP server, UI/browser test, local dependencies | HTTP stack, sessions/cookies, security, and test services | Production environment always matches test environment |

Keep many fast authorization tests alongside a focused set of protocol integration tests covering critical negative cases. **Never use `jwt()` results to claim the decoder verified signatures**; the `spring-security-test` helper pre-populated `Authentication` on the request.

### 4.1. Choosing helpers by goal

- `@WithMockUser` or `with(user(...))`: test `hasRole`, `hasAuthority`, and principal-using logic in Servlet.
- `jwt()`: test resource-server authorization with a simulated `JwtAuthenticationToken`.
- `oauth2Login()`/`oidcLogin()`: test post-login OAuth2/OIDC application behavior.
- `mockUser()`/`mockJwt()`/`mockOidcLogin()` on `WebTestClient`: equivalents in Reactive.
- Raw `Authorization: Bearer <signed JWT>`: test the real decoder.
- Real HTTP login/callback against a stub: test protocol, CSRF, `state`/`nonce`, and token exchange when configured.

## 5. Organizing CI configuration: zero fallback to production

Spring Boot supports dedicated profiles. Example of an **illustrative configuration file in documentation** (not an instruction to create files outside the assigned markdown files):

```yaml
# application-ci.yml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          # Integration tests inject jwk-set-uri via DynamicPropertySource.
          # Never set a production issuer-uri as a default.
  datasource:
    # JDBC URL is supplied by Testcontainers in integration tests.
    hikari:
      maximum-pool-size: 3
  main:
    banner-mode: "off"

app:
  external:
    # Unreachable fail-safe URL;
    # HTTP tests explicitly replace it with a stub URL.
    reports-base-url: "http://127.0.0.1:1"
  ci:
    strict-isolation: true
```

**Never copy verbatim to production:** the config above intentionally provides no credentials, issuers, or live JWKS URLs outside tests. In real tests, bind endpoints from active fixtures into beans/application context, such as dynamic ports from WireMock/Testcontainers.

Example test using the profile:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
@ActiveProfiles("ci")
class ReportsSecurityCiTest {
    @Autowired MockMvc mvc;

    @Test
    @WithMockUser(roles = "READER")
    void readerCanRead() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isOk());
    }
}
```

The example requires the endpoint and `SecurityFilterChain` loaded in context, with `READER` allowed on `GET /api/reports`. If the real app is a Bearer resource server requiring scopes, use `jwt()` or test-signed tokens rather than applying `@WithMockUser` mechanically.

### 5.1. Avoid "if env var is absent, default to production URL"

The following pattern is dangerous:

```java
String url = System.getenv().getOrDefault(
    "PAYMENTS_BASE_URL",
    "https://payments.production.example.invalid");
```

If the variable is missing in CI, the application attempts to contact the default address. While `.invalid` in the example is a safe placeholder hostname, **the pattern of falling back to production in real code is wrong**.

Replace with required config validated in CI; e.g., if the app requires a test endpoint, fail **before creating a network client** when absent:

```java
String baseUrl = environment.getRequiredProperty(
    "app.external.reports-base-url");
```

`getRequiredProperty` only guarantees the property is present, not that the endpoint is safe. Add URL/host validation and runner-level network egress blocking.

## 6. Failing closed with configuration guards in CI

In integration tests permitted to talk only to loopback HTTP stubs, you can add a guard like:

```java
import java.net.URI;
import java.util.Locale;
import java.util.Set;
import org.springframework.core.env.Environment;

final class CiEndpointGuard {
    private static final Set<String> LOOPBACK =
        Set.of("localhost", "127.0.0.1", "::1");

    private CiEndpointGuard() {}

    static URI requireLocalStub(Environment env, String key) {
        String configured = env.getRequiredProperty(key);
        URI uri = URI.create(configured);
        String host = uri.getHost();
        String scheme = uri.getScheme();

        if (host == null ||
            scheme == null ||
            !Set.of("http", "https").contains(
                scheme.toLowerCase(Locale.ROOT)) ||
            !LOOPBACK.contains(host.toLowerCase(Locale.ROOT)) ||
            uri.getUserInfo() != null) {
            throw new IllegalStateException(
                "CI dependency must use an explicit local stub: " + key);
        }
        return uri;
    }
}
```

Use inside tests or **CI-only** configuration beans:

```java
@Bean
@Profile("ci")
RestClient reportsClient(
        RestClient.Builder builder,
        Environment environment) {
    URI base = CiEndpointGuard.requireLocalStub(
        environment, "app.external.reports-base-url");
    return builder.baseUrl(base.toString()).build();
}
```

This guard is only an example for **loopback HTTP stubs**. Testcontainers using runtime-assigned hosts/ports or service containers on private networks may need a different allowlist. Never permit arbitrary hosts just for ending in `-test`; avoid overly naive domain-checking logic.

**Important limitation:** application-level config validation cannot stop a malicious pull request from deleting the guard or instantiating another HTTP client. CI must run with **zero production secrets and restricted network egress independent of PR code**.

## 7. Pipeline guardrails: a profile is not a security boundary

A secure architecture uses multiple layers:

1. **Runner identity:** zero access to production resources; CI-dedicated service account with least privilege.
2. **Secret store:** never inject production JWT keys, DB passwords, OAuth2 client secrets, or refresh tokens into PR jobs.
3. **Network:** egress allowlists/proxies/firewalls/container policies blocking production IPs, DNS/service hosts, and unnecessary metadata endpoints.
4. **Configuration:** require `ci` profile with no default production URLs; stub addresses supplied by the test harness.
5. **Data:** isolated databases, caches, buckets, and queues with cleanup and namespacing.
6. **Logs/artifacts:** scrub secrets; never store bearer tokens, cookies, ID Tokens, or private keys in build artifacts.
7. **Workflow trust:** PRs must not self-select production runners, secret environments, or write-scoped tokens.
8. **Approval:** tests touching real product systems belong in separate workflows with explicit permissions and approvals.

### 7.1. Why `SPRING_PROFILES_ACTIVE=ci` alone is insufficient

A profile is a configuration choice **inside code**. A PR author can edit code to ignore the profile or add a client calling another URL. Even in well-intentioned tests, a library might send telemetry or hit a discovery endpoint. Therefore environment variables cannot serve as strong isolation if the runner still possesses live secrets and network reachability.

**Infrastructure safety:** PR runners must hold neither production service accounts nor network routes to production. If an organization cannot enforce egress blocking, at minimum completely eliminate production credentials, isolate runners, and monitor out-of-allowlist requests — while acknowledging that is not equivalent to a firewall.

## 8. Example CI workflow requiring zero production accounts

GitHub Actions example using JDK 21 and Gradle, **supplying zero production secrets**:

```yaml
name: Spring Security tests

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    env:
      SPRING_PROFILES_ACTIVE: ci
      CI_TEST_MODE: "true"
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - name: Test SecurityFilterChain and protocols
        run: ./gradlew --no-daemon test
```

This workflow is an **illustrative skeleton** and does not itself create a network sandbox or enforce egress policy. Under high supply-chain requirements, pin GitHub Actions to reviewed commit SHAs instead of major version tags, and scope `GITHUB_TOKEN` with `permissions: contents: read` as shown. If using self-hosted runners, ensure PR runners are isolated with no production network/credential access.

**Never** grant `id-token: write` or production deploy secrets to jobs executing untrusted pull-request code. If a workflow must publish artifacts/deploy, move that to a trusted job and trigger with explicit permissions rather than passing secrets from test jobs onward.

### 8.1. Using CI OIDC federation safely

Some pipelines use OIDC federation to obtain short-lived tokens instead of long-lived stored secrets. This can work well for **test resource access** such as registries/build caches or isolated integration environments. Still, it does not make CI safe if the assumed role holds production privileges.

Trust conditions must bind tightly to repository, branch/environment, and trusted workflows; untrusted PRs must never assume production roles. Never share one role between testing and deployment when privilege scopes differ.

## 9. MockMvc: testing authorization without logging into real accounts

For Servlet, `@WithMockUser` or `SecurityMockMvcRequestPostProcessors.user` supplies simulated Authentication per case:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
    .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("ci")
class AuditAuthorizationCiTest {
    @Autowired MockMvc mvc;

    @Test
    void anonymousCannotSeeAudit() throws Exception {
        mvc.perform(get("/api/audit"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(username = "alice", roles = "AUDITOR")
    void auditorMaySeeAudit() throws Exception {
        mvc.perform(get("/api/audit"))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "bob", roles = "USER")
    void ordinaryUserGets403() throws Exception {
        mvc.perform(get("/api/audit"))
            .andExpect(status().isForbidden());
    }
}
```

This snippet assumes `GET /api/audit` exists and `SecurityFilterChain` uses an HTTP Basic or Bearer entry point returning 401 for anonymous users, with rule `hasRole("AUDITOR")`. With form login, anonymous requests may get a 3xx redirect; assert based on **the entry point actually configured by the app**.

These three tests **need no production Alice/Bob accounts** and call neither real token endpoints nor authentication databases. At the same time, they **do not check passwords**; when testing Basic/form login, use `httpBasic("test-user", "test-password")`/`formLogin()` against a test `UserDetailsService`.

### 9.1. Using `jwt()` for a resource server when testing scope rules only

```java
mvc.perform(get("/api/reports")
    .with(jwt().jwt(jwt -> jwt.subject("ci-alice"))
        .authorities(new SimpleGrantedAuthority(
            "SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

This test only checks policy with simulated Authentication. It is not proof that the JWT has a valid signature, right issuer/audience, or that claims map to authorities via the real converter. To test those steps in CI, use a compact JWT **signed with a test key** and a real `JwtDecoder` bean in a local integration test.

## 10. Real JWTs without using production keys

For a JWT resource server, generate a test key pair inside a fixture or Spring test configuration. Expose only the **public key** to `NimbusJwtDecoder`, and use the test private key to sign tokens:

```java
KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
generator.initialize(2048);
KeyPair pair = generator.generateKeyPair();

RSAPublicKey publicKey = (RSAPublicKey) pair.getPublic();
RSAPrivateKey privateKey = (RSAPrivateKey) pair.getPrivate();

RSAKey jwk = new RSAKey.Builder(publicKey)
    .privateKey(privateKey)
    .keyID("ci-test-key")
    .build();

JwtEncoder encoder =
    new NimbusJwtEncoder(
        new ImmutableJWKSet<>(new JWKSet(jwk)));

NimbusJwtDecoder decoder =
    NimbusJwtDecoder.withPublicKey(publicKey).build();
decoder.setJwtValidator(
    JwtValidators.createDefaultWithIssuer(
        "https://issuer.ci.invalid"));
```

These classes belong to Spring Security OAuth2 JWT and Nimbus JOSE/JWK; `issuer.ci.invalid` is a fixture issuer with **no live service**. Mint a test token with the matching `iss`, sign with `NimbusJwtEncoder`, and send the Bearer string via MockMvc:

```java
Instant now = Instant.now();
JwtClaimsSet claims = JwtClaimsSet.builder()
    .issuer("https://issuer.ci.invalid")
    .subject("ci-alice")
    .issuedAt(now)
    .expiresAt(now.plusSeconds(300))
    .audience(List.of("reports-api"))
    .claim("scope", "reports.read")
    .build();

String compact = encoder.encode(
    JwtEncoderParameters.from(
        JwsHeader.with(SignatureAlgorithm.RS256)
            .keyId("ci-test-key")
            .build(),
        claims)).getTokenValue();

mvc.perform(get("/api/reports")
        .header(HttpHeaders.AUTHORIZATION, "Bearer " + compact))
    .andExpect(status().isOk());
```

**Prerequisites to run the example:** the Spring Test `ApplicationContext` must contain the matching test `JwtDecoder`, a `SecurityFilterChain` enabling `oauth2ResourceServer().jwt()`, `/api/reports`, and the matching scope rule. Do not treat disconnected code fragments as a complete runnable app.

Also add:

- Token signed with a **different test key** → 401.
- Token with wrong issuer → 401.
- Token expired well past clock skew → 401.
- Valid token lacking scope → 403.
- Token with wrong audience → 401 **if** the application configures an audience validator; `aud` is not automatically checked against API names by default.

**Do not persist test private keys long-term unless necessary.** If a key pair is generated randomly per test context, decoder and encoder must use **the exact same pair** for that context's lifetime. CI neither needs nor should ever load production private keys to test JWT validation.

## 11. JWKS, discovery, and OAuth2/OIDC: stub services, not conclusions

If the production resource server uses `issuer-uri` or `jwk-set-uri`, tests must distinguish:

1. **Mock Authentication:** uses `jwt()`/`mockJwt()`; zero JWKS requests.
2. **Local key decoder:** uses a real decoder with a test public key; verifies JWS without fetching JWKS.
3. **JWKS protocol integration:** real `JwtDecoder` calls a local JWKS HTTP stub, selects keys by `kid`, and caches/refreshes per config.

In CI, the JWKS endpoint should be a local HTTP stub. Example test configuration fragment:

```java
@DynamicPropertySource
static void jwtProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.security.oauth2.resourceserver.jwt.jwk-set-uri",
        () -> jwksStub.baseUrl() + "/.well-known/jwks.json");
}
```

`jwksStub` is an HTTP stub started before Spring builds the resource-server context; this snippet only illustrates injecting the fixture URL. Never let `jwk-set-uri` default back to production if stub startup fails.

A JWKS response should contain only **public JWKs** (no private exponents/secrets). Tests should verify tokens with matching `kid` succeed, while tokens signed with untrusted keys, wrong algorithms, or failing JWKS are rejected per policy.

### 11.1. OAuth2/OIDC Login

MockMvc supports:

```java
mvc.perform(get("/profile")
    .with(oidcLogin().idToken(token ->
        token.claim("sub", "ci-user-123"))))
    .andExpect(status().isOk());
```

This tests **post-login** behavior; it never calls a production IdP. To test the real protocol, use a test authorization server or HTTP stub providing:

- Local issuer/discovery metadata and JWKS.
- Authorization redirects containing `state` and `nonce` where applicable.
- Callbacks with `code` and `state` bound to the right session.
- Token endpoint returning test access/ID tokens signed with test keys.
- Positive and negative cases for wrong state, wrong nonce, and bad signatures/issuers/audiences.
- UserInfo endpoint tests if used by the app, matching `sub`.

Token endpoints and callbacks must use **client IDs/secrets with zero production value**. Stubbing the IdP lets tests genuinely exercise the application's filters and providers, yet **does not prove** permanent compatibility with a changing production IdP.

## 12. OAuth2 Client and outbound tokens: never request tokens with a real client in PRs

When a service calls a partner API via `OAuth2AuthorizedClientManager`, unit tests should mock token issuance when the behavior under test is **how the app uses the token**:

```java
OAuth2AuthorizedClientManager manager =
    mock(OAuth2AuthorizedClientManager.class);

when(manager.authorize(any(OAuth2AuthorizeRequest.class)))
    .thenReturn(testAuthorizedClient);
```

`testAuthorizedClient` is a fixture holding an `OAuth2AuthorizedClient` with a dummy `OAuth2AccessToken` and test registration. Use `MockRestServiceServer` with `RestClient` or `ExchangeFunction` with `WebClient` to verify outbound requests:

- Exact URL/path/method and `Authorization: Bearer ...` header.
- Zero real network traffic.
- Downstream 401/403/5xx handling per policy.
- Aborting the API call when the manager returns `null`/throws or Reactive manager returns `Mono.empty()`.

To verify **real token issuance/refresh**, run the real `OAuth2AuthorizedClientProvider`/manager against a **local token endpoint stub**, test `ClientRegistration`, and test authorized-client store. Never place production client secrets in pipelines just to get "realistic-looking" tokens.

## 13. Outbound HTTP: controlled stubs instead of production APIs

A fast strategy for `RestClient` (Spring Framework 6.1+) is `MockRestServiceServer`:

```java
@Test
void downstreamCallUsesTestTransport() {
    RestClient.Builder builder = RestClient.builder()
        .baseUrl("https://partner.example.invalid");

    MockRestServiceServer remote =
        MockRestServiceServer.bindTo(builder).build();
    RestClient http = builder.build();

    remote.expect(requestTo(
            "https://partner.example.invalid/api/reports"))
        .andExpect(method(HttpMethod.GET))
        .andRespond(withSuccess(
            "{\"status\":\"ready\"}",
            MediaType.APPLICATION_JSON));

    String body = http.get().uri("/api/reports")
        .retrieve().body(String.class);

    assertThat(body).contains("ready");
    remote.verify();
}
```

**Why this example is safe:** `MockRestServiceServer` intercepts requests from the bound builder; zero sockets open to `example.invalid`. If another service constructs its own HTTP client outside that builder, its requests are **not** automatically mocked; inject clients via constructors and test every code path.

In tests with loopback HTTP stubs, use random ports and inject URLs via `@DynamicPropertySource`/constructors rather than collision-prone fixed ports or production URLs. With Reactive `WebClient`, mock `ExchangeFunction` or run a local HTTP stub. Never verify only a Mockito interaction without asserting the outbound request itself.

## 14. Isolating databases, caches, and sessions with Testcontainers

When tests verify Spring Security sessions, remember-me, OAuth2 authorized-client persistence, or data-backed ACLs, use CI-dedicated datastores.

PostgreSQL Testcontainers example (when the project has added the matching test dependencies):

```java
@Testcontainers
@SpringBootTest
@ActiveProfiles("ci")
class SecurityRepositoryIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("security_ci")
            .withUsername("ci_user")
            .withPassword("ci_password_only");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url",
            postgres::getJdbcUrl);
        properties.add("spring.datasource.username",
            postgres::getUsername);
        properties.add("spring.datasource.password",
            postgres::getPassword);
    }
}
```

Testcontainers requires an appropriate Docker/container runtime; the example never asks learners to connect to a real database. Every suite must manage leftover data: separate schemas, transactions where appropriate, cleanup, or dedicated containers when isolation outweighs speed.

**Warning:** `@Transactional` rollback on the test thread may not roll back mutations executed on another HTTP request thread, on an async executor, in Redis, or on a queue. Never treat rollback as proof all security state was cleaned. For Redis, OAuth2 authorized-client repositories, session stores, and remember-me tokens, use isolated namespaces/instances and explicit cleanup.

### 14.1. Never put production data into fixtures

Never copy production account dumps into CI; if realistic data is needed, use synthetic data or data processed under an approved data-protection policy containing zero real password hashes, tokens, sessions, or PII. Authorization tests only need simulated principals with explicitly modeled authorities and ownership.

## 15. Sessions, cookies, and CSRF: independent across cases

Session tests must distinguish two concerns:

- **Testing authorization:** `with(user(...))` or `@WithMockUser` sets `SecurityContext` for the request.
- **Testing real login/sessions:** executes configured form/Basic authentication, captures the test session/cookie, and reuses it within that scenario.

With Servlet:

```java
@Test
void twoUsersDoNotShareTestSession() throws Exception {
    MockHttpSession alice = Sessions.forUser("alice");
    MockHttpSession bob = Sessions.forUser("bob");

    mvc.perform(get("/api/me").session(alice))
        .andExpect(jsonPath("$.username").value("alice"));
    mvc.perform(get("/api/me").session(bob))
        .andExpect(jsonPath("$.username").value("bob"));
}
```

`Sessions.forUser(...)` here is a **project-supplied test helper** building a `MockHttpSession` and valid `SecurityContext` for the active security-context repository; it is not a built-in Spring Security API. To test real form login, extract the `MockHttpSession` from the login response instead of fabricating it.

For CSRF, `with(csrf())` (Servlet) and `mutateWith(csrf())` (Reactive) supply a test token on the request; they do not prove the browser cookie/header flow works. If the app uses a session/cookie-backed CSRF repository, protocol tests must fetch tokens from the matching session/cookie and test wrong/missing tokens against the real repository.

Never let a static `MockHttpSession`, `WebSession`, cookie jar, OAuth2 `state`, `nonce`, refresh token, or `OAuth2AuthorizedClient` live across independent tests. Test A must never have to run before test B.

## 16. WebFlux: isolating Reactor Context and `WebTestClient`

In Reactive, test setup can use:

```java
WebTestClient baseClient = WebTestClient
    .bindToApplicationContext(context)
    .apply(SecurityMockServerConfigurers.springSecurity())
    .configureClient()
    .build();

baseClient.mutateWith(SecurityMockServerConfigurers
        .mockUser("alice").roles("READER"))
    .get().uri("/api/me")
    .exchange()
    .expectStatus().isOk();

baseClient.mutateWith(SecurityMockServerConfigurers
        .mockUser("bob").roles("READER"))
    .get().uri("/api/me")
    .exchange()
    .expectStatus().isOk();
```

This code requires a WebFlux application context, `SecurityWebFilterChain`, and real endpoint. Each request starts from the unauthenticated `baseClient`; never store a `WebTestClient` pre-mutated for Alice in a static field used by Bob.

When testing Reactive methods directly with `@WithMockUser`, `ReactorContextTestExecutionListener` (and the security context listener) populates `Authentication` in Reactor Context within the TestContext. For pure Reactor unit tests, attach context directly:

```java
Mono<String> username = ReactiveSecurityContextHolder.getContext()
    .map(ctx -> ctx.getAuthentication().getName())
    .contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(
            testAuthentication));

StepVerifier.create(username)
    .expectNext("ci-alice")
    .verifyComplete();
```

`testAuthentication` is a fixture created right inside the test. Never rely on ThreadLocal-based `SecurityContextHolder` as a default source across schedulers.

**Protocol integration on WebFlux:** to verify JWT signatures, configure a real `ReactiveJwtDecoder` and send a Bearer header containing a test-signed compact JWT. Never use `mockJwt()` and conclude the decoder/JWKS works. When `WebTestClient.bindToServer()` hits a real HTTP server, in-process simulated authentication does not cross the socket anyway.

## 17. Protecting CI secrets and artifacts

In security tests, sensitive data most commonly surfaces in:

- Tokens in `Authorization`, `JSESSIONID`/remember-me cookies, `state`/`nonce`, client secrets in token-endpoint requests.
- MockMvc/WebTestClient HTTP debug logs, WireMock logs, request dumps on assertion failures.
- Gradle test reports, JUnit XML, HTML, build artifacts, screenshots, and browser test traces.
- Exception messages when authentication providers/JWKS/introspection return errors.

Key safeguards:

1. **Use dummy secrets and fake tokens** rather than real accounts/keys; still avoid logging whole tokens to cultivate safe habits.
2. Redact `Authorization`, `Cookie`, `Set-Cookie` headers and `client_secret`/`refresh_token` fields before logging.
3. Never enable `MockMvcResultHandlers.print()` or `WebTestClient` request dumps across suites with real credentials unless robust redaction is active.
4. Restrict artifact retention, access scope, and contents; never upload directories containing key files or session state.
5. CI secret scanners and policy checks help catch mistakes, yet never replace segregated credential design.

When debugging a JWT test, log non-sensitive claims, a truncated `jti`, or a test correlation ID. Never write compact JWTs, private JWKs, full certificate private keys, or session cookies into public issues.

## 18. Risks from untrusted pull requests

A PR from a fork or untrusted branch can edit the test script itself to print environment variables, call external endpoints, or flip `CI_TEST_MODE`. Therefore:

- Run PRs on least-privilege runners with zero production secrets and zero cloud roles holding write permissions outside tests.
- Never use privileged workflows to check out and execute PR code without a clear review process.
- Never combine `pull_request_target` with directly executing PR code using privileged tokens.
- If runners need Docker/Testcontainers, explicitly assess Docker socket privileges and container escape risks; never treat default containers as strong security boundaries.
- Never mount kubeconfigs, SSH keys, VPN secrets, prod service accounts, or cloud metadata credentials into PR runners.
- Never let PR workflows arbitrarily select secret/deployment-protected GitHub Environments.

This policy protects both **production safety** and **test-result integrity**. A CI job lacking permission to contact production cannot accidentally alter real data when test code has a bug.

## 19. Production-independence verification matrix

| Goal | Positive | Mandatory negative | Evidence independent of production |
| --- | --- | --- | --- |
| HTTP authorization | Simulated user with right authority → 200 | Anonymous → 401/redirect; missing authority → 403 | `@WithMockUser`/`jwt()`, no real accounts |
| JWT signature | Test-key-signed token → valid | Wrong key/issuer/expiry → 401 | Local keys/decoder or JWKS stub |
| JWT scope | `reports.read` → 200 | Wrong scope → 403 | No production tokens |
| OAuth2/OIDC post-login | `oidcLogin()` reads claims properly | Insufficient principal/role blocked | No production IdP |
| OAuth2/OIDC protocol | Valid state/nonce/callback | Wrong/missing state, nonce, signature | Stub IdP/JWKS/Token |
| Opaque introspection | `active=true` with sufficient scope | `active=false`, wrong scope, timeout | Introspection stub, no real client |
| Outbound HTTP | Client sends right header/method | Downstream 401/5xx, simulated timeout | `MockRestServiceServer`/HTTP stub |
| Session/cookie | Login test user and read resource | Expired session/logout/cross-user | Isolated session store |
| CSRF | POST with valid token allowed | Missing/invalid token rejected | Test repository, cookie/session fixture |
| Persistence | Store tokens/sessions in CI datastore | Zero data leaks across tests | Testcontainers/isolated namespace |
| No-prod egress | Stub URLs/ports per fixture | Missing URL/production attempt blocked by guard/policy | Runner/network policy + audit |
| Logs | Errors and artifacts hold zero secrets | Intentional markers/dummy tokens not logged raw | Redaction tests + review |

### 19.1. Test guarding against fallback to production

A test can verify the guard itself:

```java
@Test
void ciRejectsExternalBaseUrl() {
    MockEnvironment env = new MockEnvironment()
        .withProperty(
            "app.external.reports-base-url",
            "https://api.production.example.invalid");

    assertThatThrownBy(() ->
        CiEndpointGuard.requireLocalStub(
            env, "app.external.reports-base-url"))
        .isInstanceOf(IllegalStateException.class);
}

@Test
void ciAcceptsLocalStub() {
    MockEnvironment env = new MockEnvironment()
        .withProperty(
            "app.external.reports-base-url",
            "http://127.0.0.1:18080");

    assertThat(CiEndpointGuard.requireLocalStub(
        env, "app.external.reports-base-url").getHost())
        .isEqualTo("127.0.0.1");
}
```

These two tests verify the guard's behavior; **they do not prove network egress is blocked**. Only an independent network mechanism can constrain all code paths, including code that skips the guard.

## 20. Common mistakes that break CI isolation

**1. Setting `SPRING_PROFILES_ACTIVE=ci` while still passing production secrets.** Profiles do not stop another client from reading secrets; remove real privileges from runners.

**2. Hardcoding the production issuer URI to test JWT authorization.** `jwt()` needs no IdP; decoder tests use local test keys or a JWKS stub.

**3. Asking a production account for a token to check HTTP 200.** Causes side effects, rate limits, and MFA/IdP dependencies. Use mock auth or local flows.

**4. Sharing one OAuth2 client secret between CI and production.** If PR/CI leaks the secret, the boundary collapses. Use dedicated test client registrations, secrets, audiences, and redirect URIs.

**5. Sharing one signing key between tests and production.** If the test key leaks, real servers would trust test tokens. Separate trust roots; CI public keys must never enter production JWKS trust configs.

**6. Testcontainers misconfigured with a production DB URL.** The container starts while Spring DataSource still picks a higher-precedence production env var. Assert the real DataSource bean URL and block network egress.

**7. MockMvc/WebTestClient tests still calling real REST clients.** Inbound mock servers do not automatically mock outbound HTTP; use `MockRestServiceServer`, fake `ExchangeFunction`, or network stubs.

**8. Changing only the host while keeping real credentials.** Secrets still get sent to stubs or logged. Use test credentials everywhere and scrub outputs.

**9. One test depending on data created by an earlier test.** Reordering or parallelism causes flakiness and state leaks across tests. Create and clean up state per scenario.

**10. Using `@DirtiesContext` to wipe everything.** The context cache refreshes while external Redis, databases, session stores, and queues do not reset automatically; clean them directly.

**11. Omitting negative tests when the IdP/JWKS is unavailable.** Can hide fail-open logic or unsafe exceptions. Simulate timeouts/5xx on stubs and confirm requests are denied.

**12. Enabling HTTP debug logging with Authorization headers.** CI logs and artifacts can capture tokens. Redact and use dummy data.

**13. Running PR jobs on self-hosted runners with production access.** PR code runs on machines holding VPN/secrets even if tests do not intend to use them. Move to isolated runners or drop privileges.

**14. Sharing "staging" with production data/keys.** Different environment names do not equal security isolation.

**15. Every test mocks providers with zero protocol integration.** The suite is fast yet misses wrong-key JWT decoders or wrong-state OAuth2 callbacks. Add a focused suite running real verification components against local stubs.

## 21. Workflow for bringing a Spring Security test suite to CI

### Before wiring the pipeline

1. Inventory every endpoint, database, cache, IdP, OAuth2 client, and monitoring exporter the app could reach during tests.
2. Set **default test endpoints to fail closed**, never inheriting production configs.
3. Separate credentials, signing keys, session stores, and issuer trust configurations.
4. Define each test's goal: mock authorization vs. protocol integration.
5. Add negative tests for anonymous callers, insufficient authorities, and invalid credentials.

### When configuring the CI job

1. Use least-privilege runners with zero production secrets, restricted networking, and no automatic production OIDC/cloud roles.
2. Install compatible dependencies/JDKs and run tests without production network access.
3. Start Testcontainers/stubs on random ports and await health/readiness before Spring context connection.
4. Inject test endpoints and credentials explicitly; fail if missing.
5. Check logs and test reports for bearer tokens, cookies, or private keys.

### After tests finish

1. Clean up test data, authorized-client state, session/Redis keys, and containers.
2. Retain test results while discarding credentials/secrets.
3. Report what was mocked, what ran real verification, and any unverified gaps.
4. Move to integration against real partner/IdP services only in a dedicated workflow and approved environment.

## 22. Practice exercises

**Exercise 1 — Map production dependencies.** For a Spring Security demo app, list JDBC, Redis, OAuth2 issuer/JWKS, partner APIs, and SMTP. Every dependency must have a CI replacement and a check confirming no production connection.

**Exercise 2 — MockMvc without real accounts.** Write three tests for a protected endpoint: anonymous, simulated user with sufficient role, and simulated user lacking role. Explain why `@WithMockUser` does not prove password login.

**Exercise 3 — Signed test JWTs.** Generate a test-only RSA key pair and real `JwtDecoder`, sending compact Bearer JWTs via MockMvc. Add wrong-signature, expired, wrong-issuer/audience, and missing-scope cases; prove zero production JWKS is needed.

**Exercise 4 — OAuth2 Client isolation.** Use Mockito to mock `OAuth2AuthorizedClientManager`, returning an authorized client fixture. Verify outbound HTTP with `MockRestServiceServer` and the branch where the manager returns no token. Then build a token-endpoint stub test using the real provider.

**Exercise 5 — OIDC login with an IdP stub.** Compare `oidcLogin()` (post-login) with the Authorization Code flow including `state`/`nonce`, callback, and ID Token from an IdP stub; list the protocol steps verified.

**Exercise 6 — Dedicated database.** Spin up PostgreSQL/Redis Testcontainers for session or authorized-client store tests. Prove zero data leaks between two independent tests and that the application context never reads a production URL.

**Exercise 7 — CI profile and guard.** Write `CiEndpointGuard` or an equivalent config validator, testing that loopback/stub URLs pass and out-of-allowlist URLs fail. Add a runner-level egress constraint and distinguish the two protection layers.

**Exercise 8 — Reactive.** Use `WebTestClient` with `mockUser()`, `mockJwt()`, and a real `ReactiveJwtDecoder` test. Verify 200/401/403 without using a production IdP or someone else's cookies.

**Exercise 9 — Safe pipeline.** Create a read-only PR workflow with zero production secrets and local test services. Document what the workflow does not yet guarantee, such as real egress blocking or runner isolation.

**Exercise 10 — Fail-safe failure testing.** Shut down the JWKS/introspection stub or return controlled error responses. Confirm the system never builds a valid `Authentication` from unverified tokens and sends no requests to production.

A complete exercise must prove both **HTTP security correctness and production independence**: allow/deny cases exist; tokens/credentials are test-created; zero production accounts/secrets/endpoints are used; state is isolated; and protocols requiring real verification use local fixtures or controlled test environments.

## 23. References

- [Spring Security — Testing MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): attaching security filters and request post-processors.
- [Spring Security — Testing OAuth2 in MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `jwt()`, `opaqueToken()`, `oauth2Login()`, and `oidcLogin()`.
- [Spring Security — Testing WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `WebTestClient` and `springSecurity()`.
- [Spring Security — Reactive OAuth2 Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()`, OAuth2/OIDC mock principals.
- [Spring Security — JWT Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): `JwtDecoder` and validators.
- [Spring Security — OAuth2 Client Core](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html): `OAuth2AuthorizedClientManager`/service/repository.
- [Spring Framework — MockRestServiceServer](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html): testing HTTP clients without real requests.
- [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): profiles and environment configuration.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@SpringBootTest`, MockMvc/WebTestClient, and test lifecycles.
- [Testcontainers — Spring Boot](https://java.testcontainers.org/modules/databases/): running dedicated test databases instead of external resources.
- [GitHub Actions — Security Hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions): least privilege, secrets, and workflow trust boundaries.
- [GitHub Actions — OpenID Connect](https://docs.github.com/en/actions/concepts/security/openid-connect): federation and scoped short-lived credentials.
- [Spring Framework — TestContext Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): context caching and isolation boundaries.
