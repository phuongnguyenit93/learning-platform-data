# Dedicated Keys, Tokens, Sessions, and Cookies for Each Independent Case

## 1. Why Is Independence a Security Requirement for the Test Suite?

Imagine two tests running together against a Spring Security application:

- Test A logs in as `alice`, receives a session cookie, and checks `GET /api/me`.
- Test B logs in as `bob` and verifies that Bob **cannot** view a resource belonging exclusively to Alice.

If Test B accidentally reuses A's session cookie, both tests may still return 200 and mislead the development team about how authorization works. The same failure appears when tests share a JWT signed with a temporary key, refresh tokens, CSRF tokens, remember-me cookies, `OAuth2AuthorizedClientService`, or a leftover `SecurityContext` from a previous case.

In the **SPRING_SECURITY_TESTING** module, we use `spring-security-test` to verify authentication, authorization, and HTTP security on Servlet with MockMvc as well as Reactive with WebTestClient. The goal of this lesson is to **isolate keys, tokens, sessions, and cookies along each test case's boundary**: whichever test needs state creates and owns that state; independent cases do not depend on one another's data.

After this lesson, you will be able to:

1. Distinguish identity-mocking fixtures from credentials actually verified by Spring Security.
2. Choose dedicated scopes for signing keys, JWTs, OAuth2 tokens, `HttpSession`, CSRF tokens, and cookies.
3. Use `MockMvc` to verify two sessions do not mix `Authentication`; understand the difference between `with(user(...))` and logging in through real filters.
4. Use `WebTestClient` with properly scoped mock users/JWTs, without inadvertently reusing a mutated client or another case's cookies.
5. Write tests for missing, invalid, expired, or untrusted-key-signed tokens without touching production secrets.
6. Detect test flakiness caused by Spring TestContext caching, static fixtures, stateful beans, test ordering, and parallel execution.

> Principle: **Every test case must account for the origin of the identity and credentials it uses.** A test may only use data from another step when it is an intentionally designed multi-step scenario occurring **within that same test**.

## 2. Mapping State That Needs Isolation

Independence does not mean everything must be recreated every second. We need to choose boundaries suited to the data, sensitivity level, and test objective.

| Data | Where It May Be Stored | Risk When Implicitly Shared | Recommended Fixture Scope |
| --- | --- | --- | --- |
| JWT signing key / test HMAC key | Decoder/encoder bean, file, or test variable | Case A's token unexpectedly validates under Case B's decoder | Per test or **intentionally** per context, matching encoder/decoder lifecycle |
| JWT access token | Request header, `Jwt` object, or HTTP client | Previous case's claims/roles/subject leak into the next case | Created per test/request |
| Refresh token | Authorized-client store, database, or cookie | Another case reuses access permissions and refresh state | Per-test principal + isolated store, or verified cleanup |
| OAuth2 authorized client | `OAuth2AuthorizedClientService`/repository | Token cache shared across principals/client registrations | Dedicated store per test or unique principal key with cleanup |
| Session | `HttpSession` / `WebSession` and session store | Alice's identity is used for Bob | New session for each user and each test |
| Session cookie | `JSESSIONID` cookie (Servlet) or WebFlux cookie resolver | HTTP client keeps sending old session ID | Separate cookie jar per test; never copy cookies arbitrarily |
| Remember-me cookie | Browser, remember-me store | Unintended re-login in another test | Obtain a fresh cookie from the login flow of the **same case** |
| CSRF token | Session/cookie and HTTP request | Another case's token causes POST test results to be wrong | Generated via the exact session's repository or per-request mutator |
| `SecurityContext` | Servlet request/session, Reactor Context, Spring Security Test | Leftover or reused Authentication | Scoped per test/request/subscription and cleared after each test |
| Clock / token expiry | Injected clock or timestamp in token | Tests fail once the clock passes expiration | Fixed/controllable clock scoped to the test |

### 2.1. Three Levels of Isolation

**Per request:** JWT/CSRF/headers/cookies are attached only to the single request under test. This level fits stateless authorization checks.

**Per test method:** One login session and a sequence of consecutive requests execute within the same `@Test`. Requests may intentionally share a session inside the test; the next test creates a new session.

**Per ApplicationContext:** Beans such as `JwtDecoder`, signing key fixtures, and a mock authorization server can be shared **if they are immutable or properly reset**. Spring TestContext commonly caches contexts across test classes; therefore a bean is not automatically isolated per method.

```mermaid
flowchart LR
    C["Spring Test ApplicationContext<br/>may be cached"] --> T1["Test A"]
    C --> T2["Test B"]
    T1 --> K1["Session A + Cookie A + JWT A"]
    T2 --> K2["Session B + Cookie B + JWT B"]
    K1 -. "Do not share credentials" .- K2
```

If two tests have different requirements for key or decoder configuration, or both mutate a singleton bean, you must **split the application context**, use per-test fixture injection, or perform controlled resets. Never assume giving tests different names suffices to separate state.

## 3. Mock Authentication Is Not the Same as Real Credentials

`spring-security-test` lets you inject a mock `Authentication` into a request or Reactor Context to test the **authorization** layer without logging in or decoding tokens:

| Technique | What It Simulates | What It Does **Not** Automatically Prove |
| --- | --- | --- |
| `@WithMockUser` | User and roles/authorities in the test security context | Password, session login, cookies, and tokens |
| `with(user("alice"))` (MockMvc) | `SecurityContext` for a mock request | That `UserDetailsService`/`PasswordEncoder` verified a password |
| `with(jwt())` (MockMvc) | A pre-built `JwtAuthenticationToken` | Signature, issuer, audience, `exp`, and JWK decoder |
| `mockJwt()` (WebTestClient) | JWT Authentication for a mock Reactive request | Decoder/JWKS, token endpoint |
| `oauth2Login()` / `oidcLogin()` | OAuth2/OIDC logged-in principal | Authorization code flow and ID Token verification |
| `with(csrf())` / `mutateWith(csrf())` | Valid CSRF token for a mock request | Full browser cookie lifecycle |

In a test using `with(jwt())`, the fixture could contain an expired `exp` claim and the request would still reach authorization; the helper installs a mock `Authentication` and does **not** force a decoder to check `exp`. If you need to assert that a real token is rejected, send a raw bearer token through a resource server configuration backed by a real decoder.

### 3.1. Pick the Test Goal Before Creating Data

- **Testing 403 on missing role:** use a mock `Authentication` with an explicit authority set; no need to sign a JWT.
- **Testing 401 on invalid JWT signature:** must use a compact JWT token and a real decoder, not `with(jwt())`.
- **Testing remember-me cookie:** requires a cookie produced by the remember-me filter/service (or a fixture matching the configured format), not `with(user())`.
- **Testing sessions do not mix identities:** create two distinct sessions and ensure each request carries the right one.
- **Testing session-bound CSRF:** obtain the CSRF token and cookie/session using the same repository policy, never mixing an arbitrary token from another case.

## 4. Creating Dedicated JWT Fixtures per Request

When you only need to check resource server permissions in MockMvc, declare the subject, tenant, claims, and authorities right on the request:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class TenantAuthorizationTest {
    @Autowired MockMvc mvc;

    @Test
    void tenantAReaderCanReadItsReport() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/reports")
                .with(jwt()
                    .jwt(token -> token.subject("alice")
                        .claim("tenant_id", "tenant-a"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_reports.read"))))
            .andExpect(status().isOk());
    }

    @Test
    void unrelatedScopeCannotReadReports() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/reports")
                .with(jwt()
                    .jwt(token -> token.subject("bob")
                        .claim("tenant_id", "tenant-a"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_profile"))))
            .andExpect(status().isForbidden());
    }
}
```

This test assumes the application already has a `GET /api/tenants/{tenant}/reports` controller and a real security policy checking the required authority. **Important:** `tenant_id` on the token does not automatically enforce tenant-level permissions. To prove tenant A cannot read tenant B's data, there must be an authorization rule/method security check comparing the path tenant against the principal's tenant/permissions, accompanied by a dedicated negative test.

### 4.1. Do You Need a Brand-New JWT String for Every Mock Request?

With `with(jwt())`, what matters is that **each request receives an `Authentication` object with the claims and authorities matching its scenario**. The helper does not send a compact bearer token through `JwtDecoder`. Therefore, identical mock token values are not evidence of a caching bug if the test uses mock `Authentication`. Conversely, in integration tests going through a decoder/token store, generate distinct `jti` and token values when testing revocation, replay protection, or caching.

Do not place a mutable `JwtAuthenticationToken` in a static field and mutate its authorities/claims between tests. Use a factory that creates a fresh object or the `jwt()` DSL directly at the request site.

## 5. When Verifying Signatures: Key and JWT Must Belong to the Same Fixture

Testing a JWT that is **truly signed and decoded** requires a mutually trusting encoder/decoder pair. You can generate a random RSA key pair dedicated to the test:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPublicKey;
import java.security.interfaces.RSAPrivateKey;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.*;

final class SignedJwtFixture {
    private final JwtEncoder encoder;
    private final JwtDecoder decoder;

    SignedJwtFixture() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        KeyPair pair = generator.generateKeyPair();

        RSAPublicKey publicKey = (RSAPublicKey) pair.getPublic();
        RSAPrivateKey privateKey = (RSAPrivateKey) pair.getPrivate();
        String kid = UUID.randomUUID().toString();

        RSAKey jwk = new RSAKey.Builder(publicKey)
            .privateKey(privateKey)
            .keyID(kid)
            .build();

        encoder = new NimbusJwtEncoder(
            new ImmutableJWKSet<>(new JWKSet(jwk)));

        NimbusJwtDecoder nimbusDecoder =
            NimbusJwtDecoder.withPublicKey(publicKey).build();
        nimbusDecoder.setJwtValidator(
            JwtValidators.createDefaultWithIssuer(
                "https://issuer.example.test"));
        decoder = nimbusDecoder;
    }

    String tokenFor(String username, Instant now) {
        JwtClaimsSet claims = JwtClaimsSet.builder()
            .issuer("https://issuer.example.test")
            .subject(username)
            .issuedAt(now)
            .expiresAt(now.plusSeconds(300))
            .id(UUID.randomUUID().toString())
            .audience(List.of("reports-api"))
            .claim("scope", "reports.read")
            .build();

        return encoder.encode(
            JwtEncoderParameters.from(
                JwsHeader.with(SignatureAlgorithm.RS256).build(),
                claims)).getTokenValue();
    }

    JwtDecoder decoder() {
        return decoder;
    }
}
```

**Core idea:** each `SignedJwtFixture` instance owns both the signing key and the decoder. No production private key is needed, no secret PEM files are written to disk, and a token minted by another fixture will be invalid because the decoder does not trust its public key.

To keep the example concise, the decoder above checks default validations and the issuer. `audience("reports-api")` **is not automatically enforced** unless the application also configures an `OAuth2TokenValidator<Jwt>` checking `aud`. If the authorization policy requires a specific audience, configure the validator and test the wrong-audience case. Similarly, systems supporting multiple issuers/JWK rotation require dedicated integration setups.

A simple test proving key independence:

```java
import org.junit.jupiter.api.Test;
import java.time.Instant;

import static org.assertj.core.api.Assertions.*;

class JwtKeyIsolationTest {

    @Test
    void tokenSignedByOneFixtureIsNotTrustedByAnother()
            throws Exception {
        SignedJwtFixture fixtureA = new SignedJwtFixture();
        SignedJwtFixture fixtureB = new SignedJwtFixture();

        String compactJwt =
            fixtureA.tokenFor("alice", Instant.now());

        assertThat(fixtureA.decoder().decode(compactJwt)
            .getSubject()).isEqualTo("alice");

        assertThatThrownBy(() ->
            fixtureB.decoder().decode(compactJwt))
            .isInstanceOf(JwtException.class);
    }
}
```

This test verifies **the exact key pair** at the decoder layer. To verify HTTP 401 on the resource server, configure the application context's `JwtDecoder` with the corresponding fixture's public key, then send:

```java
mvc.perform(get("/api/reports")
        .header("Authorization", "Bearer " + compactJwt))
    .andExpect(status().isOk());
```

This block is just one **step** in an integration test: it requires the endpoint, a security chain enabling `oauth2ResourceServer().jwt()`, an injected decoder, and an appropriate authority converter. For requests signed with an untrusted key or expired tokens, expect 401 per that configuration's Bearer entry point.

### 5.1. Do Not Generate a New Key per Request While the Decoder Keeps the Old Key

If the application uses a singleton `JwtDecoder` in a cached `ApplicationContext` while tests generate a new signing key for each method, subsequent methods' tokens naturally fail to decode. That is a **fixture lifecycle bug**, not a Spring Security validation bug.

Two sensible designs:

- **One immutable key pair per context**, while test methods still mint individual tokens with distinct `sub`/`jti`/`exp`; only split the context when changing the trust root.
- **One key pair per test**, where each test constructs a synchronized encoder and decoder, or creates a dedicated context so the matching decoder is injected.

Do not apply `@DirtiesContext` indiscriminately just to get random keys; it is expensive. Use it when a test intentionally mutates singleton config or context state that cannot be safely reset.

## 6. Distinguishing Fresh, Expired, Bad-Signature, and Revoked Tokens

Do not lump every rejected token into one generic fixture. Failures stem from different sources:

| Case | Proper Fixture | Evidence to Verify |
| --- | --- | --- |
| Valid | Trusted key, valid issuer/audience/scope, unexpired `exp` | Decodes cleanly; HTTP allowed per authority |
| Expired | Real token with `exp` before evaluation time | Decoder rejects, typically HTTP 401 |
| Before `nbf` | Token with not-before in the future | Token validator rejects if configured |
| Invalid signature | Signed with private key not matching decoder | Decoder rejects |
| Wrong issuer | `iss` not in allowlist | Issuer validator rejects |
| Wrong audience | `aud` differs from resource server | App-configured validator rejects |
| Missing scope | Valid token lacking required authority | Authenticated request typically returns HTTP 403 |
| Revoked | JTI/opaque token marked revoked in store | Requires app revocation/introspection mechanism and test state |

A validly signed JWT **does not automatically know it was revoked** unless the system implements a revocation list, introspection, or an equivalent mechanism. Testing expired JWTs and revoked JWTs verify two different contracts.

### 6.1. Time in Fixtures

Use an injectable `Clock` or generate tokens relative to `Instant.now()` at test time. Avoid hardcoded timestamps like "date X in the future" because eventually the sample token expires and tests start failing unrelated to code changes.

When testing token expiration in an integration environment, account for the clock skew tolerated by `JwtTimestampValidator` or the configured decoder. Place `exp` far enough from the current time or control the validator's clock if policy permits. Do not use long `Thread.sleep` calls to wait for token expiration in unit tests.

## 7. Servlet: Each Test Owns Its Own `MockHttpSession`

In Servlet applications, a session is identified on the client via a session ID, typically transmitted in the `JSESSIONID` cookie. In MockMvc tests, `MockHttpSession` lets you simulate a session per request; when testing **session isolation**, instantiate separate sessions and never store them in a shared static field.

Example creating two distinct `SecurityContext` instances attached to two sessions:

```java
import java.util.List;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.authentication
    .UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;

final class Sessions {
    private Sessions() {}

    static MockHttpSession forUser(String username) {
        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(
            new UsernamePasswordAuthenticationToken(
                username,
                "test-only",
                List.of(new SimpleGrantedAuthority("ROLE_USER"))));

        MockHttpSession session = new MockHttpSession();
        session.setAttribute(
            HttpSessionSecurityContextRepository
                .SPRING_SECURITY_CONTEXT_KEY,
            context);
        return session;
    }
}
```

A controller to observe the principal:

```java
@RestController
class IdentityController {
    @GetMapping("/api/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("username", authentication.getName());
    }
}
```

With a `SecurityFilterChain` requiring `/api/me` to be authenticated and using an `HttpSession`-backed security-context repository, test:

```java
@Test
void sessionsKeepAliceAndBobSeparate() throws Exception {
    MockHttpSession alice = Sessions.forUser("alice");
    MockHttpSession bob = Sessions.forUser("bob");

    assertThat(alice.getId()).isNotEqualTo(bob.getId());

    mvc.perform(get("/api/me").session(alice))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("alice"));

    mvc.perform(get("/api/me").session(bob))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("bob"));

    mvc.perform(get("/api/me").session(alice))
        .andExpect(jsonPath("$.username").value("alice"));
}
```

This example **manually places `SecurityContext` into the session**; it does not prove password login or session-fixation protection. It is a clear check that the repository and application code do not mix users when receiving two different sessions.

If the application configures `SessionCreationPolicy.STATELESS`, or a `SecurityContextRepository` that does not read context from the session, you cannot expect this code to authenticate users via session. In that case, use appropriate JWT/Basic test requests rather than forcing session fixtures onto a stateless architecture.

## 8. Sessions Created by Real Login: Keep Cookie/Session Within the Same Test

When the goal is to test form login, let the authentication filter create the session and reuse that session within **the same case**:

```java
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestBuilders.formLogin;

@Test
void loginSessionIsUsedOnlyWithinThisScenario() throws Exception {
    MvcResult login = mvc.perform(formLogin()
            .user("alice")
            .password("secret"))
        .andExpect(status().is3xxRedirection())
        .andReturn();

    MockHttpSession session =
        (MockHttpSession) login.getRequest().getSession(false);
    assertThat(session).isNotNull();

    mvc.perform(get("/api/me").session(session))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("alice"));
}
```

Prerequisites: the application has form login configured, valid test user/password, and session-based security. `formLogin()` is a request builder provided by Spring Security Test; depending on CSRF/handler configuration, the test must satisfy the form submission requirements. On default Spring Security, the `formLogin()` builder supplies appropriate login parameters, but do not use it to mimic a different OIDC flow.

The next test wanting to log in Bob must **perform a fresh login**, not reuse the `MockHttpSession` obtained from Alice's test. When using a real HTTP client with an automatic cookie jar, create a separate client/cookie store per test or clear the cookie jar between cases.

### 8.1. Session Fixation and Logout

To verify session fixation protection, start with a pre-login session and compare IDs before and after according to the policy the application uses (change session ID, migrate session, or create a new session). Do not claim every configuration preserves or always changes the ID. When testing logout, perform logout on the logged-in session, then attempt to call a protected endpoint with the old session/cookie and assert authentication is required.

Testing logout with `with(user("alice"))` on each request cannot prove the cookie/session was invalidated: the helper still attaches a fresh `Authentication` to the new request even if the old session was invalidated.

## 9. Scenario-Specific Cookies: Regular, Session, and Remember-Me Cookies

Cookies are client-side HTTP data. Not every cookie is a credential, but if a cookie is a session/remember-me token, it carries security significance.

| Cookie | Function | What to Verify |
| --- | --- | --- |
| `JSESSIONID` | Carries Servlet session identifier | Reuse only within an intentional login/session scenario |
| Reactive session cookie | `WebSession` ID via resolver | Never accidentally reuse another user's cookie |
| `remember-me` | Restores Authentication when session is gone | Accept only valid cookies from the exact config/key/store |
| `XSRF-TOKEN` or app-configured CSRF cookie | Provides CSRF token to browser client | Header/request token matches repository policy |
| `tenant` / `locale` | Application data | Never automatically treat unverified cookie values as access rights |

MockMvc can send a cookie for **a single request**:

```java
import jakarta.servlet.http.Cookie;

mvc.perform(get("/api/preferences")
        .cookie(new Cookie("locale", "vi-VN")))
    .andExpect(status().isOk());
```

The `locale` cookie does not create an `Authentication`. Do not pass `new Cookie("remember-me", "alice")` and assume the user is authenticated: real remember-me cookies typically have signatures/tokens and specific validation rules. To test this flow, log in with `remember-me` enabled, read `Set-Cookie` from the response, discard the old session, and make a request carrying the cookie issued in that same scenario.

For `Secure`, `HttpOnly`, and `SameSite` flags, inspect `Set-Cookie` from a real response or a configuration-faithful mock response; do not infer those flags solely from `Cookie#getValue()` being correct. `SameSite` is not consistently present as a property in every version of the `jakarta.servlet.http.Cookie` API; you may need to assert on the header string.

## 10. CSRF: Token Must Accompany the Matching Case's Session/Cookie

A CSRF token is typically bound to a session or a dedicated repository. A token from session A should not automatically be accepted as a valid token for session B. To test **authorization** on a POST endpoint, `spring-security-test` offers a mutator creating a valid CSRF fixture for the request:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;

@Test
void writerNeedsCsrfForPost() throws Exception {
    mvc.perform(post("/api/notes")
            .with(user("alice").roles("WRITER"))
            .contentType("text/plain")
            .content("draft"))
        .andExpect(status().isForbidden());

    mvc.perform(post("/api/notes")
            .with(user("alice").roles("WRITER"))
            .with(csrf())
            .contentType("text/plain")
            .content("draft"))
        .andExpect(status().isOk());
}
```

This example requires `SecurityFilterChain` with CSRF enabled and an existing `POST /api/notes` endpoint returning 200 for valid requests. `with(csrf())` verifies security filters in MockMvc using the appropriate repository for the test request, but **is not enough to prove the browser receives/stores/returns the CSRF cookie properly**.

To test tokens against **real sessions**, run within one test:

1. Create session A and obtain a CSRF token from the application's token-issuing mechanism for A.
2. Send POST with token and session A; expect allowed if Authentication and permissions are also valid.
3. Create another session B; send token A along with session B, expecting rejection **per the actual repository and configuration**.
4. Obtain a valid token B for B and retry; expect allowed.

Note: step 3 is not an invariant rule for every CSRF repository. For example, some `CookieCsrfTokenRepository` setups do not bind tokens directly to a server-side session the way `HttpSessionCsrfTokenRepository` does. When testing session-CSRF boundaries, pick a repository with that property and assert against the real contract. If the token lives in a cookie, check both the cookie, the header, and the cookie/header binding mechanism rather than just a raw token string.

**Never disable CSRF merely to make POST tests pass.** If a real API is stateless using Bearer tokens in headers and no browser-auto-sent credentials, the CSRF policy may differ; that is a threat-model decision, not a test-fixing shortcut.

## 11. WebTestClient: Isolating Reactive SecurityContext and Cookies

In WebFlux, `ReactiveSecurityContextHolder` uses **Reactor Context** rather than Servlet sessions or `ThreadLocal`. `WebTestClient` with Spring Security Test provides mutators to set `Authentication` for simulated requests:

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;

WebTestClient baseClient =
    WebTestClient.bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .build();

baseClient.mutateWith(mockUser("alice").roles("READER"))
    .get().uri("/api/whoami")
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class).isEqualTo("alice");

baseClient.mutateWith(mockUser("bob").roles("READER"))
    .get().uri("/api/whoami")
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class).isEqualTo("bob");
```

This snippet assumes the WebFlux app has a `/api/whoami` route reading the principal from Reactor Context and an appropriate `SecurityWebFilterChain`. `mutateWith(...)` creates a customized `WebTestClient`; here each request starts from **a user-free `baseClient`**, avoiding keeping a client bound to Alice as a shared variable across tests.

Mock JWT example:

```java
baseClient.mutateWith(mockJwt()
        .jwt(jwt -> jwt.subject("alice")
            .claim("tenant_id", "tenant-a"))
        .authorities(new SimpleGrantedAuthority(
            "SCOPE_reports.read")))
    .get().uri("/api/tenants/tenant-a/reports")
    .exchange()
    .expectStatus().isOk();
```

`mockJwt()` does not emit a real bearer string to send to an HTTP server in another process. It only works inside the appropriate Reactive mock infrastructure. To test a real server, send a signed `Authorization: Bearer <compact JWT>` header and configure the decoder to validate that token.

### 11.1. Session Cookies in WebFlux

In Reactive web applications, session cookies are managed via `WebSessionIdResolver`; a common cookie name may be `SESSION`, but **do not hardcode it if the app customized the resolver**. A valid session scenario:

```java
// After a request that ACTUALLY creates a WebSession in the app:
var issued = client.get().uri("/test/session-start")
    .exchange()
    .expectStatus().isOk()
    .returnResult(String.class);

var sessionCookie = issued.getResponseCookies()
    .getFirst("SESSION");
assertThat(sessionCookie).isNotNull();

client.get().uri("/api/me")
    .cookie("SESSION", sessionCookie.getValue())
    .exchange()
    .expectStatus().isOk();
```

This example is only a **lifecycle pattern**: it requires a `/test/session-start` route that genuinely creates/stores a `WebSession` and a security setup associating that session with a valid `Authentication`. Creating an empty session alone will not automatically authenticate the second request. Other tests must create their own sessions; do not store `sessionCookie` in a static field. If the app uses stateless JWTs, do not turn JWT tests into pointless session tests.

## 12. OAuth2/OIDC: Authorized Clients, Access Tokens, and State Also Have Lifecycles

In OAuth2 Client, an `OAuth2AuthorizedClient` can hold an access token and refresh token, stored by registration ID and principal name via `OAuth2AuthorizedClientService` or a repository. If multiple tests share the same `InMemoryOAuth2AuthorizedClientService` instance and reuse the same principal, authorized-client state from a previous case can leak into the next.

To isolate:

- Use a mock `OAuth2AuthorizedClientManager` if the goal is only a service fetching a token and calling an outbound API; have each test return a fresh `OAuth2AuthorizedClient`.
- Use an **isolated per-test** `OAuth2AuthorizedClientService`/repository when testing storage or refresh behavior.
- If sharing a bean per context, ensure each test uses a unique client registration + principal key or cleans up with `removeAuthorizedClient(registrationId, principalName)`.
- Never store real access/refresh tokens in YAML test fixtures, log files, or CI snapshots.
- For mock OIDC logins, use `oidcLogin()` or `mockOidcLogin()` to set a dedicated principal and claims; they do **not** verify authorization codes, nonces, or ID Token signatures.

Example principal name fixture:

```java
String principalForThisTest =
    "test-" + UUID.randomUUID();
OAuth2AuthorizeRequest authorizeRequest =
    OAuth2AuthorizeRequest.withClientRegistrationId("reports")
        .principal(principalForThisTest)
        .build();
```

Random principal names can suit independent cache tests, but **must not arbitrarily replace the principal in business tests that expect a real user ID or `Authentication` principal**. To test how the manager caches tokens per user, use the same principal within one case to observe a cache hit, then a different user to observe isolation.

### 12.1. Authorization Code and `state`

The OAuth2 authorization code flow stores request state (such as `state` and PKCE verifier) across a session/cookie/repository. Testing two initiated authorization flows must produce distinct states and never swap states across callbacks. A callback using `state` from flow A with session B must be rejected if the app uses a session-bound state repository.

Never hardcode one fixed `state` across the entire suite and conclude OAuth2 login CSRF protection works. For real-flow tests, use a mock authorization server, capture the redirect/`state` issued within **the same scenario**, and test both valid callbacks and mismatched/missing-state callbacks.

## 13. Spring TestContext Caching and Singleton State

Spring Test commonly **reuses the `ApplicationContext`** across tests with equivalent configurations to save startup time. Thus an injected bean does not imply a fresh instance per `@Test`.

Examples of state leakage sources:

```java
// Patterns to avoid if state is mutated across tests:
static MockHttpSession sharedSession;
static String sharedAccessToken;
static Map<String, OAuth2AuthorizedClient> sharedClients =
    new HashMap<>();
```

Or a singleton test bean remembering the last user/token without resetting in `@AfterEach`. When JUnit runs tests in a different order or in parallel, outcomes become non-deterministic.

**Preferred solutions in order:**

1. **Avoid shared mutable fixtures.** Create tokens/cookies/sessions per test or in `@BeforeEach`.
2. **Separate data and storage keys.** Use distinct principal IDs, session IDs, and JTIs when behavior requires state.
3. **Perform verified resets.** Remove authorized clients, sessions, Redis keys, cookie jars, or test data when the case finishes.
4. **Replace beans with per-context mocks** when isolating dependencies, resetting mocks via the active Spring Test/Mockito mechanism.
5. Use `@DirtiesContext` **only when necessary**, such as when a test intentionally alters singleton configuration that cannot be restored. It slows tests down by rebuilding the context.

For databases, `@Transactional` can roll back test transactions, but does not guarantee rolling back operations committed on other threads/requests, external HTTP services, Redis, message queues, or out-of-transaction caches. For security state in those systems, use dedicated key namespaces and per-test cleanup.

### 13.1. Test Ordering and Parallel Execution

An independent test must pass when:

- Run entirely on its own.
- Run with the entire class in a different order.
- Re-run multiple times.
- Run in parallel, **if** the suite is configured for concurrency and fixtures share no mutable state.

Do not use `@TestMethodOrder` to mask dependencies between cases. If a scenario requires "login → call API → logout", run all three steps inside **the same method** instead of splitting them into three order-dependent `@Test` methods.

## 14. SecurityContext: Clean Up in the Right Place

With `@WithMockUser`, Spring Security Test listeners normally set up and clear the test `SecurityContext` according to the lifecycle, so there is no need for a manual static holder:

```java
@Test
@WithMockUser(username = "alice", roles = "USER")
void aliceCanRead() {
    // SecurityContext is managed by this test's fixture.
}
```

If a test **manually** calls `SecurityContextHolder.setContext(...)` or uses a custom `TestSecurityContextHolder`, clean up properly in `@AfterEach` so the principal does not linger into the next test. Beware: Spring Test cleanup does not mean it automatically deletes **server-side HTTP sessions**, database tokens, or client cookie jars that you created manually.

In Reactive code, `Authentication` travels in the subscription's **Reactor Context**. Use `contextWrite(ReactiveSecurityContextHolder.withAuthentication(auth))` on the publisher under test instead of storing the user in a static variable or `ThreadLocal` and hoping every scheduler sees it:

```java
Mono<String> name =
    ReactiveSecurityContextHolder.getContext()
        .map(ctx -> ctx.getAuthentication().getName())
        .contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(auth));

StepVerifier.create(name)
    .expectNext("alice")
    .verifyComplete();
```

`auth` is the `Authentication` fixture created for the test. For a new publisher/case, attach a new `Authentication` if it represents a different identity. Never call `subscribe()` manually to detach a pipeline and lose the context; prefer `StepVerifier` to control subscriptions and error signals.

## 15. Test Suite to Catch Cross-User State Leakage

At a minimum, include a **cross-user negative case** alongside normal cases.

| Scenario | Dedicated Data | Required Assertion |
| --- | --- | --- |
| Alice / Bob in Servlet | `MockHttpSession` A and B | `/api/me` returns the exact name for each session |
| Alice / Bob in Reactive | Separate `mockUser` per request | `/api/whoami` does not reuse principal |
| Reader / Admin | Distinct authorities | Reader gets 403, Admin is allowed |
| Token signed with key A / decoder B | Two distinct key pairs | Decoding is rejected |
| Expired JWT | `exp` intentionally before now | Real decoder rejects; mock JWT is not valid proof |
| Session-bound CSRF | Session A/B and valid/invalid tokens | Invalid token blocked per real repository |
| Fake remember-me cookie | Invalid cookie | Does not re-authenticate merely because cookie name matches |
| Logout | Old session/cookie after logout | Cannot re-access protected endpoint |
| OAuth2 cache | Distinct registrations/principals | Authorized clients do not mix tokens |
| Reordered execution | No static mutable state | Outcomes remain unchanged |

### 15.1. Control Checks Are Essential

Asserting only that Alice receives 200 and Bob receives 200 is not enough to prove isolation. Both requests could have been served under the same `Authentication`. Assert the **specific identity** or that returned resources belong to the right user, and verify Bob attempting to access Alice's resource is denied.

Example:

```java
mvc.perform(get("/api/users/alice/private")
        .session(Sessions.forUser("bob")))
    .andExpect(status().isForbidden());
```

This snippet is only valid when the application has a real endpoint and an **authorization rule checking ownership**, not just `authenticated()`. Security tests must match the existing policy rather than assuming Spring Security infers ownership from the path.

## 16. Common Pitfalls When Isolating Fixtures

**1. Sharing the same JWT string across all tests.** Easily ties tests to a fixed `exp` and hides differences in `sub`/scope. Build explicit claims per test; if real tokens are needed, sign with a fixture matching the decoder.

**2. Generating a new key per test while the decoder still belongs to an old cached context.** Tokens get rejected unexpectedly. Align encoder/decoder lifecycles; isolate the context when changing the trust root.

**3. Attaching `with(jwt())` and concluding expired tokens are rejected.** The helper bypasses the decoder; send a raw bearer JWT through a real resource server.

**4. Using a static `MockHttpSession`.** The previous case's user can linger into the next case. Create separate sessions and store them in local variables.

**5. Reusing Login A's session in Test B.** Leads to false positives or false negatives for `Authentication`. Have each test log in separately unless writing a single multi-step scenario.

**6. Reusing a `WebTestClient` already mutated with Alice.** Later requests may still carry Alice's `Authentication` fixture. Always start from a user-free base client and bind local variables per test.

**7. Setting the `remember-me` cookie to an arbitrary value.** Cookies are protected by specific formats and validation rules; matching the name alone does not make it valid.

**8. Using another session's CSRF token and assuming every repository must return 403.** Behavior depends on the `CsrfTokenRepository` type and how cookies/headers attach to the request; design tests around the real policy.

**9. Hardcoding an OAuth2 `state` and sharing it across callbacks.** Masks CSRF protection bugs in the authorization flow. Each authorization request needs an intentional state and session/repository.

**10. Resetting only Mockito while forgetting the database/cache.** `reset(mock)` does not remove tokens saved in `OAuth2AuthorizedClientService`, Redis, or session stores.

**11. Putting `@DirtiesContext` on every method.** Slow and does not reliably clean external systems. Prefer per-method test fixtures, namespaces, and explicit cleanup first.

**12. Execution-order dependency.** A "prepare user" test creating data for an "assert access" test means the two tests are not independent. Merge them into one scenario or use idempotent fixture setup.

**13. Logging full JWTs/refresh tokens/secrets for debugging.** Risks leaking credentials through CI. Use dummy data, log sanitized IDs/correlation IDs, and mask token values.

**14. Using the same principal name when testing multi-user OAuth2 caches.** Authorized clients may be keyed by principal name; model user boundaries accurately.

**15. Confusing 401 and 403 due to cookies/CSRF.** An invalid session cookie can lead to unauthenticated; missing role leads to 403; missing CSRF can also yield 403. Create control cases to pinpoint which mechanism caused the rejection.

## 17. Lab Exercises

**Exercise 1 — Independent Sessions.** Create two `MockHttpSession` instances, attach Alice/Bob contexts, and assert `GET /api/me` returns the corresponding user. Add a request where Bob accesses Alice's resource and verify it is blocked by an ownership rule.

**Exercise 2 — Per-Request Mock JWT.** With MockMvc and `with(jwt())`, test roles and tenants using two independent principals. Explain why the helper does not verify signature, expiry, or audience.

**Exercise 3 — Real Signed JWT.** Create two distinct RSA `SignedJwtFixture` instances. Sign a token with A and decode it via decoders A/B; add expired and wrong-issuer tokens. To assert HTTP 401, wire decoder A into a resource-server context and send a real bearer token.

**Exercise 4 — CSRF/Session.** With a session-backed repository, create sessions A/B, retrieve each session's valid token, and perform POSTs. Verify the same user with a wrong CSRF token is denied, while a valid token is permitted.

**Exercise 5 — Remember-Me.** Let a real app issue a remember-me cookie during the login flow. Discard the session, send the cookie from that same case, and try a tampered cookie. Document that the outcome is verified by the remember-me filter/service, not `with(user())`.

**Exercise 6 — WebTestClient.** Create a secured base client, use `mutateWith(mockUser("alice"))` and `mutateWith(mockUser("bob"))` across two separate requests. Assert the Reactive `SecurityContext` and access rights per user; never store the mutated client in a static field.

**Exercise 7 — OAuth2 Authorized Client Store.** Create an isolated store or distinct principal per test. Save/retrieve tokens for Alice then Bob, verifying they never mix; clean up state after the test if using a shared repository.

**Exercise 8 — Re-run / Randomize Order.** Run each test alone, run the whole class, and when the suite supports concurrency, run in parallel. Remove shared mutable fixtures and ensure results stay constant.

**Acceptance criteria:** a test accurately documents the origin of its key/token/session/cookie, is independent of preceding/following tests, includes at least one blocked cross-user case, and distinguishes **authorization mocking** from **real credential/session validation**.

## 18. References

- [Spring Security — Testing MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): integrating MockMvc with Spring Security.
- [Spring Security — Testing HTTP Authorization](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authorization.html): `with(user(...))` and HTTP authorization.
- [Spring Security — Testing JWT](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `jwt()` and simulated OAuth2/OIDC in Servlet.
- [Spring Security — Testing WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `WebTestClient` and `springSecurity()`.
- [Spring Security — Reactive OAuth2 Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()` and mock OAuth2/OIDC.
- [Spring Security — Testing with CSRF](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): creating CSRF fixtures with MockMvc.
- [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): sessions, SecurityContext, and lifecycle.
- [Spring Security — OAuth2 Client Core](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html): authorized clients, repositories, and services.
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): Spring Test ApplicationContext caching scope.
- [Spring Security — JWT Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): verifying bearer JWTs with a decoder.
