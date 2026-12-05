# Explicitly Documenting What Is Mocked and Which Protocol Layers Require Separate Verification

## 1. Why Can a "Green" Security Test Still Miss Critical Vulnerabilities?

Suppose a Java application uses Spring Security and exposes an API restricted to callers holding the `reports.read` scope. The team writes a MockMvc test using `jwt()`, injects authority `SCOPE_reports.read`, and observes HTTP 200. That test proves authorization rules against a **pre-prepared Authentication**, yet it has not proved that the access token signature, issuer, audience, or expiration were checked.

Similarly, `oidcLogin()` can attach an `OidcUser` to the request without redirecting a browser to the identity provider, exchanging an authorization code, or verifying an ID Token. A test using `with(csrf())` can prove the CSRF filter accepts a valid token on a mock request, yet does not prove a real browser receives the right cookie and submits the token in a form.

Therefore, **explicitly documenting what is mocked and which protocol layers require separate verification** is a reliability requirement for the test suite, not merely a style convention for comments. If a team looks only at 200/403 outcomes without knowing which steps were skipped, tests can create a false sense of security.

This lesson sits in the **Specialized Mechanisms** chapter of the **SPRING_SECURITY_TESTING** module, focusing on verifying authentication, authorization, and HTTP security with `spring-security-test` on Servlet and Reactive stacks. Core tools include MockMvc, WebTestClient, `@WithMockUser`, SecurityContext, and mocked JWT/OAuth2/OIDC; this lesson specifically extends that evaluation framework to protocols and mechanisms such as Bearer JWT, opaque tokens, OAuth2/OIDC login, CSRF, sessions, SAML 2.0, X.509/mTLS, and WebAuthn.

After this lesson, you will be able to:

1. Pinpoint the "cut point" in the security pipeline where a test replaces real behavior with a mock or fixture.
2. State precisely which claims can validly be drawn from `jwt()`, `opaqueToken()`, `oauth2Login()`, `oidcLogin()`, and Reactive mutators.
3. Build a matrix for adding dedicated protocol tests covering signatures, timestamps, state, nonce, callbacks, certificates, cookies, and replay.
4. Write authorized and denied tests without mistaking those results for real token or login-session verification.
5. Record test evidence and limitations in test descriptions, coverage reports, or review notes.
6. Structure complementary unit, HTTP integration, protocol integration, and E2E layers instead of trying to turn every test into E2E.

## 2. Three Concepts That Must Stay Distinct

### 2.1. Mocking Authentication

Mocking Authentication means **supplying an existing identity or authorities** to the system under test. For example:

```java
mvc.perform(get("/api/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

With MockMvc integrated with Spring Security, `jwt()` attaches a mocked `JwtAuthenticationToken` to the request. It is well suited for answering: "When a caller holds this permission, how do HTTP policies and business handlers behave?" It does not answer: "Does an externally submitted compact JWT pass the decoder, signature verification, and token validators?"

### 2.2. Protocol Verification

Protocol verification tests the technical steps that turn **untrusted external input** into an accepted Authentication. For example:

- JWT: parsing the compact token and verifying the JWS signature, issuer, audience, `exp`, `nbf`, algorithm, and right key.
- Opaque token: calling the introspection endpoint, reading `active`, scope, and expiration, and handling HTTP errors.
- OAuth2/OIDC login: performing the authorization redirect, binding `state`, handling the callback, exchanging the code, and verifying the ID Token/nonce/issuer/audience per flow.
- SAML: checking response/assertion, signature, time conditions, recipient/destination, InResponseTo, and replay resistance.
- X.509/mTLS: executing the TLS handshake, trust chain, and client certificate policy.
- WebAuthn: verifying challenge, origin, RP ID, credential, and assertion signature.

An integration test using a **controlled mock** IdP/JWKS/introspection server can still run real protocol validation steps. "Mocking the partner server" is fundamentally different from "mocking the authentication outcome."

### 2.3. Authorization Testing

After authentication succeeds, the system must decide which principal is allowed to perform which action:

- `hasRole("ADMIN")`, `hasAuthority("SCOPE_reports.read")`.
- `@PreAuthorize`/`@PostAuthorize`, owner/tenant checks.
- CSRF and path-specific HTTP protection policies.
- Permitted access, `401`/`403` rejections, or redirects via `AuthenticationEntryPoint`.

A test can examine authorization thoroughly while **never testing authentication**, or vice versa. Every conclusion must belong strictly to the layer that actually executed.

## 3. Trust-Boundary Map Across Test Types

```mermaid
flowchart LR
    U["HTTP caller / browser<br/>untrusted input"] --> P["Protocol input<br/>header, cookie, callback"]
    P --> V["Authentication validation<br/>decoder / provider / filter"]
    V --> A["Authentication + authorities"]
    A --> Z["Authorization<br/>SecurityFilterChain / method"]
    Z --> B["Controller / business logic"]
    M["spring-security-test<br/>mockUser, jwt, oidcLogin..."] -. "Skips P and V; supplies A" .-> A
    F["IdP/JWKS/introspection stub"] -. "Supplies protocol data<br/>while V still runs for real" .-> V
```

| Level | Test entry point | What can be concluded | What cannot yet be concluded |
| --- | --- | --- | --- |
| **L0 — Pure unit** | Call classes/methods directly with Java objects | Mapping or policy function works on fixtures | HTTP filters, entry points, protocols |
| **L1 — Mock Authentication + HTTP** | MockMvc/WebTestClient with `jwt()`, `mockUser()`, etc. | Security chain enforces permissions/routes given an Authentication | Real tokens, TLS, login callbacks |
| **L2 — Raw protocol input + real validators** | Real Bearer JWT, form credentials, real session/cookies | Authentication filter/decoder/provider validates inputs under test config | Production IdP, public network, proxy/TLS if not exercised |
| **L3 — Stubbed protocol endpoints** | Mock JWKS/IdP/introspection/SAML peer over HTTP | Integrates protocol parser, request/response, and error handling | Absolute compatibility with production systems |
| **L4 — E2E over real infrastructure** | Browser/HTTP server, TLS, test IdP environment | Deployed steps in that environment interoperate properly | Every future config, version, or outage |

**No single level is "universally superior."** L1 is fast, deterministic, and essential for covering many permission branches; L2/L3 guard the boundaries L1 skips; L4 catches environment discrepancies but costs more and is harder to diagnose.

## 4. Test Documentation Rule: Setup → Mocked → Verified → Unverified

A complete test description should state:

1. **Entry point:** direct service call, MockMvc/WebTestClient mock server, or real HTTP server?
2. **Identity source:** `@WithMockUser`, `jwt()`, real decoder, form login, IdP callback, or TLS certificate?
3. **Real components executed:** which filter chain, authentication manager, decoder, converter, repository, validator, or controller?
4. **Evidence:** status, `WWW-Authenticate`, `Location`, body, principal, authorities, callback state, or requests sent to which stub endpoint?
5. **Limits:** which credentials/signatures/cookies/TLS/remote identity flows did not run?
6. **Complementary tests:** name or suite covering those remaining limits.

Example review note:

> Test `readerCanOpenReport`: MockMvc traverses SecurityFilterChain, uses `jwt()` setting `SCOPE_reports.read`. Verified 200 and report body. **Does not test** JWT parsing, signature, issuer, audience, or expiry. Suite `JwtResourceServerIntegrationTest` uses raw Bearer headers and the real `JwtDecoder` to verify those steps.

This phrasing takes longer than a single assertion line, yet prevents misrepresenting what the test suite actually guarantees.

## 5. Servlet: Mock JWT for Permission Checks, Never Confuse with Signature Checks

Example security policy:

```java
@Configuration
class ReportsSecurity {
    @Bean
    SecurityFilterChain security(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("SCOPE_reports.read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
```

The controller needs a real route, e.g., `GET /api/reports/today` returning `"ready"`. With `@SpringBootTest` and `@AutoConfigureMockMvc`, test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

class ReportsAuthorizationTest {
    @Autowired MockMvc mvc;

    @Test
    void scopeAllowsReport() throws Exception {
        mvc.perform(get("/api/reports/today")
                .with(jwt().jwt(token -> token.subject("alice"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_reports.read"))))
            .andExpect(status().isOk());
    }

    @Test
    void unrelatedScopeIsForbidden() throws Exception {
        mvc.perform(get("/api/reports/today")
                .with(jwt().jwt(token -> token.subject("bob"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_profile"))))
            .andExpect(status().isForbidden());
    }
}
```

To run the test class, load it via a Spring TestContext configured with `ReportsSecurity`, the decoder bean required by the resource server setup, and route `/api/reports/today`. The class above presents **test methods** and primary imports rather than the entire application codebase.

**Proof scope:** route/authority enforcement. `jwt().authorities(...)` supplies the mapped authorities directly, so it does not prove the real converter maps the `scope` claim into `SCOPE_*`. To test mapping, drop the authority override and exercise the real converter, or test the converter directly with matching claims.

### 5.1. Real JWT Integration: Differs at the Input

In integration tests, send a **raw compact token**:

```java
String compactJwt = testJwtSigner.sign(
    "alice", "reports.read", "reports-api");

mvc.perform(get("/api/reports/today")
        .header(HttpHeaders.AUTHORIZATION,
            "Bearer " + compactJwt))
    .andExpect(status().isOk());
```

`testJwtSigner` in this example is a test fixture using a dedicated RSA private key or HMAC key; the real `JwtDecoder` bean in the context must use the matching trust configuration. Never replace the `JwtDecoder` bean with Mockito in tests verifying signatures.

Additional tests required:

| Input | Component that must run | Typical expectation |
| --- | --- | --- |
| Validly signed JWT, valid issuer/audience/expiry, right scope | Decoder + converters + authorization | 200 |
| Missing Bearer | Entry point | 401, typically with Bearer challenge |
| JWT with invalid signature | JWS validation | 401 |
| JWT with wrong `iss` | Configured issuer validator | 401 |
| JWT with wrong `aud` | **Application-configured audience validator** | 401 |
| JWT expired past clock skew | Timestamp validator | 401 |
| Valid JWT lacking scope | Converter + authorization | 403 |

**Note:** having an `aud` claim in a token does not guarantee the resource server checks audience unless the application has configured a matching validator. Design cases around your real contract rather than assuming the framework enforces every claim by default.

## 6. Opaque Bearer Tokens: Mocking Principal vs. Calling the Introspection Endpoint

On Servlet, Spring Security Test provides `opaqueToken()` to place a mocked `BearerTokenAuthentication` onto the request, serving a role analogous to `jwt()` with an opaque principal:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;

mvc.perform(get("/api/reports/today")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

This test does not prove the application actually sends an HTTP request to the introspection endpoint, uses proper client credentials, or handles `active: false`, timeouts, or network errors.

An opaque token integration test requires:

1. Configuring `SecurityFilterChain` with `oauth2ResourceServer(oauth2 -> oauth2.opaqueToken(...))`.
2. Configuring a **real `OpaqueTokenIntrospector`** pointing to an HTTP stub server; never mock `introspect(...)` with Mockito.
3. Sending `Authorization: Bearer test-opaque-token` over HTTP/MockMvc.
4. Having the HTTP stub receive the introspection POST and validate request parameters per contract.
5. Returning `active: true` with sufficient/insufficient scopes, `active: false`, error responses, and controlled timeouts.
6. Asserting 200/403/401 and behavior when introspection is unavailable; **never fail open**.

```mermaid
sequenceDiagram
    participant T as HTTP test
    participant R as Resource server
    participant I as Real OpaqueTokenIntrospector
    participant S as HTTP introspection stub
    T->>R: Authorization: Bearer opaque-token
    R->>I: introspect(token)
    I->>S: HTTP POST introspection
    S-->>I: active, sub, scope ...
    I-->>R: Authenticated principal or error
    R-->>T: 200/401/403 per policy
```

**Never assume every introspection error returns 401.** A system may map network dependency errors to 5xx/503 per its error-handling policy. What is mandatory is that the token **is never accepted as a valid Authentication** without proper validation evidence.

## 7. OAuth2 Login: Login Mocks Prove Only Post-Login Behavior

With Spring Security OAuth2 Login, `oauth2Login()` establishes a logged-in state to test downstream authorization, such as controllers expecting `OAuth2AuthenticationToken`/`OAuth2User`:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.oauth2Login;

mvc.perform(get("/account")
        .with(oauth2Login()
            .attributes(attributes -> {
                attributes.put("sub", "alice-42");
                attributes.put("name", "Alice");
            })))
    .andExpect(status().isOk());
```

**Verified:** Once an OAuth2 User Authentication exists, the controller and access rules behave properly with the supplied attributes. **Unverified:** Authorization redirect, `state`, authorization code, PKCE, token endpoint, client secret, redirect URI, token/claim checks, or authorized-client persistence in the real flow.

To verify the OAuth2 Authorization Code protocol:

| Step | Test stimulus | Evidence to assert |
| --- | --- | --- |
| Start authorization | Anonymous access to protected route or `/oauth2/authorization/{registrationId}` | Valid redirect, right provider/client, `state` |
| State isolation | Initiate login A and B independently | Distinct states; reject swapped callbacks |
| PKCE when required | Authorization redirect | `code_challenge`/method; token exchange sends matching `code_verifier` |
| Callback | `code` + `state` matching session/repository | Request accepted by OAuth2 login filter |
| Token exchange | HTTP stub IdP returns token response | Client sends matching grant/code/redirect URI and client auth |
| Callback errors | Wrong/missing state, bogus code, token endpoint error | Rejected; no authenticated session created |
| Post-login | Access protected endpoint | Right principal, authorities, and post-login session/redirect |

The HTTP IdP stub can return controlled responses while tests still execute **the real OAuth2 login filters and authorization request repository**. Never mock only `OAuth2AuthorizedClientService` and conclude the state/PKCE flow is verified.

### 7.1. Watch Out for URLs Containing Random State

When inspecting redirects, do not compare the entire URL against a hardcoded `state` (or `nonce`); parse `Location`, verify host/path/client/redirect URI against an allowlist, confirm `state` is non-empty, and correlate it in the callback.

Do not configure tests to auto-follow redirects when verifying that a `302` occurs at the expected point. A client that silently follows redirects to a login page can produce a final 200 status and mask an incorrect redirect target.

## 8. OIDC Login: Mocked ID Token Claims Are Not a Valid ID Token

OIDC adds an identity layer atop OAuth2. MockMvc provides `oidcLogin()` to create a mocked `OidcUser` and `OidcIdToken`:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.oidcLogin;

mvc.perform(get("/profile")
        .with(oidcLogin().idToken(token ->
            token.claim("sub", "user-123")
                .claim("preferred_username", "alice"))))
    .andExpect(status().isOk());
```

This suits controllers reading `OidcUser`, `sub`, or authorities. Yet it provides **insufficient evidence** that the application:

- Retrieved the token from a real token endpoint and decoded the JWS.
- Verified the ID Token signature/JWK of the right issuer.
- Checked `iss`, `aud`, `azp` where applicable, expiration, and OIDC validation rules.
- Matched `nonce` against the value generated prior to authorization.
- Handled `at_hash`/`c_hash` in flows/responses that require them.
- Called the UserInfo endpoint properly and reconciled `sub` between UserInfo and the ID Token when UserInfo is used.

**Dedicated protocol verification:** execute the authorization-code/OIDC flow through a controlled test IdP providing signed ID Tokens and matching discovery/JWKS/UserInfo responses. Test ID Tokens with the wrong issuer, audience, nonce, or signature, plus UserInfo with a mismatched subject; assert **no authenticated session is created** when identity conditions fail.

Do not treat `email`, `preferred_username`, or `name` as immutable identifiers without an application contract. In OIDC, `iss + sub` is generally a more stable identifier pair for an issuer's principal; test against account mixing when different providers return identical display names.

## 9. Form Login, HTTP Basic, Sessions, and Remember-Me: Different Boundaries

### 9.1. `@WithMockUser` Does Not Verify Passwords

```java
@Test
@WithMockUser(username = "alice", roles = "USER")
void authenticatedUserCanRead() throws Exception {
    mvc.perform(get("/api/me"))
        .andExpect(status().isOk());
}
```

The principal/role set is created by the test listener, **not** by a user submitting a password. To test HTTP Basic, send the Basic header through the filter/`AuthenticationManager`:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.httpBasic;

mvc.perform(get("/api/me")
        .with(httpBasic("alice", "correct-test-password")))
    .andExpect(status().isOk());

mvc.perform(get("/api/me")
        .with(httpBasic("alice", "wrong-password")))
    .andExpect(status().isUnauthorized());
```

Both tests require a real `UserDetailsService` and `PasswordEncoder` in the test context with intentional test credentials; `httpBasic()` only writes the header while security filters handle authentication.

### 9.2. Form Login Must Also Verify Cookies/Sessions

`formLogin()` is a request builder that submits a form to the login endpoint; it is not `with(user())`:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestBuilders.formLogin;

MvcResult login = mvc.perform(formLogin()
        .user("alice").password("correct-test-password"))
    .andExpect(status().is3xxRedirection())
    .andReturn();

MockHttpSession session =
    (MockHttpSession) login.getRequest().getSession(false);
assertThat(session).isNotNull();

mvc.perform(get("/api/me").session(session))
    .andExpect(status().isOk());
```

This pattern assumes the app enables form login and session-based authentication; ensure form submission honors real CSRF/config and redirects per the chosen success handler. Next, test wrong passwords, session-fixation handling, logout invalidation, and replaying an old session/cookie against protected endpoints.

**Never** pass `with(user("alice"))` on a post-logout request to prove logout failed; the helper injects a fresh Authentication for that request. In real browser tests, verify `Set-Cookie`, `HttpOnly`, `Secure`, `SameSite`, and corresponding CSRF constraints.

### 9.3. Remember-Me Requires Real Cookie Signing/Lookup

A fake `remember-me` cookie with value `"alice"` does not prove the system restores sessions securely. Protocol tests for remember-me should let the real remember-me filter/service issue the cookie, discard the login session, and send the cookie in a fresh request. Test tampered cookies, expiration, key changes, or revocation per your implementation. Some setups persist tokens in a database; keep the test data store isolated so users never collide.

## 10. CSRF: `csrf()` Tests the Filter, Not the Full Browser Flow

MockMvc offers:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;

mvc.perform(post("/api/notes")
        .with(user("alice").roles("WRITER"))
        .with(csrf())
        .contentType(MediaType.TEXT_PLAIN)
        .content("hello"))
    .andExpect(status().isOk());
```

This test shows Spring Security accepts a **CSRF token generated by the test helper** on a mock request, provided endpoint, authentication, and policy match. It does not confirm a cookie-backed `CsrfTokenRepository`, browser form, token masking, or JavaScript client sending the header properly in a real user flow.

To test the real CSRF lifecycle:

1. Send a GET in a new session/cookie jar so the app issues a token or returns it per the configured contract.
2. Read the corresponding `Set-Cookie`/form field/response header while preserving the scenario's cookie jar.
3. Send a POST with that cookie/session and valid CSRF token → allowed when authorized.
4. Test missing token, tampered token, or a token from another session **when the repository binds to session** → rejected.
5. Verify a 403 due to CSRF differs from a 403 due to missing authority using two control cases.

Cookie CSRF repositories and session CSRF repositories have different contracts; never assume every token from session A is rejected in session B. To test cross-session behavior, verify the real repository and how clients submit tokens.

## 11. SAML 2.0: A Mocked Principal Differs from a Verified Assertion

A SAML Service Provider app processes an Identity Provider's response/assertion, typically with XML signatures, validity timestamps, audience restrictions, destination/recipient, and correlation with the authentication request. In controller/service tests, you can supply a pre-built `Saml2Authentication` if you only want to test how the app handles post-login users and attributes.

**What is mocked here:** SAML authentication outcome, principal, and authorities. **What remains unverified:** XML signature verification, canonicalization, certificate trust, `InResponseTo`, `Destination`, `Recipient`, `NotBefore`/`NotOnOrAfter`, audience, replay protection, and session creation.

You do not need full SAML XML in every authorization test. Instead:

| Goal | Appropriate test approach |
| --- | --- |
| Controller displays name/roles from SAML principal | Authentication fixture with selected attributes |
| Assertion signed by a trusted IdP | Real SAML authentication provider/resolver with test metadata/certificate |
| Response modified after signing | Mutated signed response → rejected |
| Expired assertion | Real conditions/subject-confirmation time validation |
| Response meant for another SP | Audience/destination/recipient mismatch → rejected |
| Request/response correlation | Matching/mismatched `InResponseTo`, matching session/repository |
| Replay protection | Resubmit response/assertion and verify per the app's implemented replay protection |

When using a test IdP, generate **test-only** certificates/keys and stable assertion timestamps. If the app lacks a replay cache, never write "tested replay protection" merely because the signature was valid; explicitly define how assertion reuse is prevented and test that mechanism.

## 12. X.509 and mTLS: A Request Attribute Is Not a Real TLS Handshake

On Servlet, a test can simulate a certificate present on the request (for example using Spring Security MockMvc Test's `x509()` where supported) to test how `X509AuthenticationFilter` extracts the subject or maps users. Yet a mock request **opens no TLS socket** and does not prove the TLS stack validated the client certificate.

Separate two concerns:

- **Application-level X.509 mapping:** the filter reads the certificate attribute, extracts the principal via configured regex/mapping, looks up the user, and attaches Authentication.
- **Transport-level mTLS:** the server requires a client certificate, validates the certificate chain, truststore, expiry, EKU/usage per policy, hostname/endpoint, and certificate revocation if enabled; a reverse proxy may perform TLS termination.

Testing the mTLS protocol requires an embedded server or test proxy running HTTPS with a test truststore, clients with/without certificates, and trusted/untrusted certificates. Handshake failures can happen **before** a request ever reaches the controller; not every TLS error surfaces as HTTP 401.

If production TLS terminates at a proxy that forwards identity via headers, test the **proxy → app trust boundary**. Never trust an `X-Client-Cert` header sent directly by an external caller; verify the proxy strips/overwrites that header or the app accepts it only over a trusted channel.

## 13. WebAuthn/Passkeys and MFA: An Existing Authentication Does Not Prove Challenge Verification

Login mechanisms not relying solely on passwords typically span multiple steps and temporary state:

**WebAuthn/passkeys** require challenges, relying party ID (RP ID), origin, credential ID, public key, assertion signature, user verification/presence per policy, and sign counter or clone-detection checks appropriate to the authenticator type.

**MFA/step-up authentication** may demand second-factor verification bound to the current session, challenge TTL, attempt limits, action/risk binding, and marking the session as elevated.

If a test only writes:

```java
mvc.perform(get("/payments/approve")
        .with(user("alice").authorities(
            new SimpleGrantedAuthority("MFA_VERIFIED"))))
    .andExpect(status().isOk());
```

it only proves **authorization given `MFA_VERIFIED`**. It does not prove an authenticator signed a challenge, a TOTP/OTP was valid, or a step-up token was securely minted.

Protocols requiring separate tests:

| Protocol | Positive case | Mandatory negative cases to consider |
| --- | --- | --- |
| WebAuthn | Assertion signed by registered credential, right challenge/origin/RP ID | Wrong challenge, origin, RP ID, signature, or credential ID |
| WebAuthn registration | Create new credential per RP policy | Invalid attestation/credential data, duplicate credential, user presence/verification policy |
| OTP/TOTP | Valid code within configured time window | Wrong code, replay, brute-force/rate limit, expired TTL |
| Step-up/MFA | User marked at right level **after** challenge completes | No MFA yet, state from another session, expired, downgrade |
| Recovery code | Valid code usable once only | Reusing code, code belonging to another user |

Never assume the framework ships all rate-limiting, replay, or anti-cloning policies by default; much of that behavior depends on application implementation and configuration.

## 14. Reactive/WebFlux: Same Principles, Different Test Helpers

In WebFlux, use `WebTestClient` and security WebFilters. The mock server must apply `springSecurity()`:

```java
WebTestClient baseClient =
    WebTestClient.bindToApplicationContext(context)
        .apply(SecurityMockServerConfigurers.springSecurity())
        .configureClient()
        .build();
```

Common mutators:

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockOAuth2Login;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockOidcLogin;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;

baseClient.mutateWith(mockUser("alice").roles("USER"))
    .get().uri("/api/me")
    .exchange()
    .expectStatus().isOk();

baseClient.mutateWith(mockJwt()
        .authorities(new SimpleGrantedAuthority(
            "SCOPE_reports.read")))
    .get().uri("/api/reports")
    .exchange()
    .expectStatus().isOk();

baseClient.mutateWith(mockOidcLogin())
    .get().uri("/profile")
    .exchange()
    .expectStatus().isOk();
```

These sample requests require corresponding controllers/routes, `SecurityWebFilterChain`, and test context; the snippet shows how to **attach a mocked identity per request**, not a standalone runnable test class. `mockOAuth2Login()` can be used similarly when a controller expects `OAuth2User` instead of `OidcUser`.

**In Reactive, mocked Authentication lives in the Reactor Context** of the request/subscription. Never inspect ThreadLocal `SecurityContextHolder` as proof that a publisher has a principal. When testing method security directly with `@WithMockUser`, ensure proper TestContext listeners such as `ReactorContextTestExecutionListener`, or populate context explicitly via `contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))`.

### 14.1. Want to Test Real Tokens in WebFlux?

Use the **real `ReactiveJwtDecoder`**, sign a compact JWT with a test fixture, and send it:

```java
baseClient.get().uri("/api/reports")
    .headers(headers -> headers.setBearerAuth(
        compactJwtSignedByTestKey))
    .exchange()
    .expectStatus().isOk();
```

Do not use `mockJwt()` in this case. When `WebTestClient.bindToServer()` connects to a real HTTP server, mock-authentication mutators **cannot** send an Authentication from the test process to the server over a socket; only real HTTP credentials reach the server.

## 15. Custom Authentication Filters/Providers: Test Your Own Boundaries

Applications may add `OncePerRequestFilter`, `AuthenticationConverter`, `AuthenticationProvider`, or reactive `AuthenticationWebFilter` to support API keys, signed webhooks, HMAC requests, tenant headers, or internal SSO mechanisms.

A common mistake is always mocking the final output:

```java
when(customAuthenticationProvider.authenticate(any()))
    .thenReturn(authenticatedUser);
```

That may validate business behavior, yet **never verifies the credential converter, signature, or replay policy**. Identify each boundary:

1. **Extraction:** does the filter read credentials from the right header/cookie/query? Does it reject missing/malformed inputs?
2. **Canonicalization:** for signed requests, does the app sign/verify the exact method, URI, body, timestamp, and charset?
3. **Validation:** signature/key verification algorithm, credential store, nonce, and expiration?
4. **Context:** is Authentication populated and cleared properly per request/Reactor subscription?
5. **Authorization:** are authority/tenant/owner checks enforced?
6. **Failure path:** do error responses leak no tokens/secrets and never fail open?

With an HMAC webhook, for example, a test that merely sets `X-Signature: valid` and mocks the verifier tests **post-authentication handling**, not cryptography. Add tests that sign real requests with a test key and mutate body/timestamp/nonce to confirm altered requests are rejected.

## 16. Building a Claim-to-Evidence Matrix per Mechanism

Never write simply "Authentication test = PASS." The table below clarifies exact coverage.

| Mechanism | Mocked tests to include | Protocol integration tests required when using that mechanism |
| --- | --- | --- |
| Username + password | `@WithMockUser`, `with(user())`, `mockUser` in WebFlux | Real `formLogin()`/Basic, password encoder, account lock, login success/failure |
| Session/cookie | Request with mocked user, role/owner checks | Login/logout, session fixation, cookie flags, invalidation, timeout |
| CSRF | `with(csrf())` or `mutateWith(csrf())`, negative missing-token case | GET issues token, POST with cookie/session, bad/missing token, cookie repository |
| JWT resource server | `jwt()`/`mockJwt()` with explicit claims/authorities | Raw JWT, signature, issuer, audience, timestamps, converter, JWKS if used |
| Opaque bearer | `opaqueToken()`/`mockOpaqueToken()` | Real HTTP introspection, active/scope/error/timeout |
| OAuth2 Login | `oauth2Login()`/`mockOAuth2Login()` | Redirect, state, PKCE, callback, code exchange, session |
| OIDC Login | `oidcLogin()`/`mockOidcLogin()` | OAuth2 flow + ID Token/nonce/JWKS/UserInfo validation |
| SAML 2.0 | Authenticated principal fixture | Signed XML, metadata, conditions, InResponseTo, destination, replay |
| X.509/mTLS | Mocked request certificate/identity mapping | TLS handshake, trust chain, certificate validation, proxy boundary |
| WebAuthn | User with mocked credential/authority | Challenge, RP/origin, public-key signature, credential state |
| MFA/step-up | Authority/claim representing assurance level | Challenge TTL, rate limit, session binding, replay/elevation |
| Custom API key/HMAC | Mocked provider/verifier in unit tests | Actual header parsing, signature/secret, nonce/timestamp, failure modes |

**This table is not meant to force a project to implement every mechanism.** Pick only the rows your system actually uses, and document clearly why the remaining items do not apply.

## 17. Writing Assertions Matched to the Security Layer

### 17.1. What Does a 200 Prove?

A 200 on a protected endpoint is meaningful only if:

- The endpoint genuinely exists and is covered by the right security chain.
- Tests prove anonymous or unauthorized requests are rejected.
- Identity is supplied at the intended layer (mock or real credentials).
- Controller/service returns data scoped to the right principal, tenant, owner, or scope.

If a `permitAll()` rule intercepts the request earlier, a token might not even be needed to get 200. Positive tests must be paired with negative controls.

### 17.2. 401, 403, and Redirects Have Different Root Causes

| Response | Typical meaning | Testing trap |
| --- | --- | --- |
| 401 + `WWW-Authenticate` | No valid Authentication for Basic/Bearer | Never use a mock user to test invalid passwords/JWTs |
| 403 | Authenticated yet unauthorized; or blocked by CSRF | Do not blindly assume missing role |
| 302/3xx + `Location` | Browser sent to login / OAuth2 authorization | Assert destination and state, not just status |
| TLS handshake failure | Client certificate rejected by TLS | Do not necessarily expect an HTTP 401 response |
| 5xx/503 | Dependent authentication service failed per error policy | Never convert dependency outages into authenticated success |

With OAuth2/OIDC/SAML, testing the redirect does not prove the callback succeeded, and a succeeding callback test does not prove all negative cases are blocked. Write tests **stage by stage** and assert state after each stage.

### 17.3. Name Tests After What They Actually Prove

Prefer:

```java
readerWithMockJwtCanAccessReports()
signedJwtWithWrongIssuerIsRejectedByDecoder()
oidcUserAttributesAreMappedToDomainPrincipal()
oidcCallbackWithWrongStateDoesNotCreateSession()
invalidClientCertificateFailsTlsHandshake()
```

Avoid:

```java
jwtIsSecure()        // Too broad: unclear which layer was tested.
oauth2Works()        // Fails to name redirects, tokens, or user mapping.
authenticationTest() // Fails to name credentials and expected behavior.
```

Test names and reports reflecting the exact trust boundary make reviews, debugging, and security requirement traceability much easier.

## 18. Test Data, Isolation, and Preventing False Positives

The more protocol steps involved, the easier it is for state to leak across tests:

- JWT signing keys and decoder trust roots must match; never use production private keys.
- Refresh/access tokens, `OAuth2AuthorizedClientService`, and principal names must be created and cleaned up within the right scope.
- `state`, `nonce`, PKCE verifiers, SAML request IDs, WebAuthn challenges, and MFA session state must be **per-flow** where required.
- Alice's and Bob's sessions/cookie jars must never mix; login tests should keep the full request sequence inside one `@Test`.
- Responses from HTTP stubs should use controlled timestamps; expiry tests must not rely on long `Thread.sleep` calls.
- Spring TestContext can cache beans across tests: resetting a mock does not automatically clear sessions, Redis, databases, or JWKS caches.
- Never print JWTs, refresh tokens, client secrets, signing keys, or certificate private keys to CI logs.
- Mechanisms with replay caches must be tested with distinct request IDs/nonces and intentional reuse cases.

### 18.1. Cross-User / Cross-Flow Tests Are a Critical Guardrail

A successful login flow for Alice **does not** prove Bob is denied access to Alice's data. Likewise, an OAuth2 callback with valid state **does not** prove session A's state cannot be reused in session B. Add negative cross-user/cross-flow cases aligned with your real threat model.

Never create two order-dependent `@Test` methods like "A logs in first, B checks the cookie next." When multiple steps are needed, keep the sequence inside a single test with clear setup and teardown.

## 19. Template for Documenting Test Coverage Boundaries

For each test group, keep a compact record. Example:

| Field | Example content |
| --- | --- |
| **Group name** | `ReportsJwtAuthorizationMockMvcTest` |
| **Level** | L1 — mocked Authentication via `jwt()` |
| **Entry point** | MockMvc + real SecurityFilterChain |
| **Mocked data** | `JwtAuthenticationToken` with `SCOPE_reports.read` |
| **Verified** | Route `/api/reports` returns 200 with sufficient scope; 403 when missing scope |
| **Unverified** | Compact JWT parsing, JWS signature, issuer, audience, exp, JWKS |
| **Evidence** | Test cases and status/body |
| **Complementary tests** | `ReportsJwtProtocolIntegrationTest`: real Bearer JWT with real decoder |
| **Conclusion scope** | "Authorization matches Authentication fixture," not "Full JWT protocol verified" |

For OIDC, the corresponding fields might be:

| Field | Example content |
| --- | --- |
| **Group name** | `ProfileOidcPrincipalTest` |
| **Level** | L1 — `oidcLogin()` |
| **Mocked data** | `OidcUser`, ID Token claims, and authorities |
| **Verified** | Domain mapper uses `iss` + `sub`, returns right user profile |
| **Unverified** | OIDC redirect, state, nonce, token exchange, signature, UserInfo |
| **Complementary tests** | `OidcAuthorizationCodeFlowIT` with IdP/JWKS/UserInfo stubs |

If the suite lacks complementary tests yet, mark the status as **unverified** or **residual risk**; never upgrade it to "PASS" based solely on a higher-level mock test.

## 20. Practice Exercises

**Exercise 1 — Classify tests.** Given `with(user())`, `with(jwt())`, `with(oidcLogin())`, `mockJwt()`, an HTTP header with a genuinely signed Bearer JWT, and form login with session. Build a table identifying the Authentication fixture type, real security layer, and which protocol steps are bypassed.

**Exercise 2 — JWT: mock vs. real decoder.** Write two tests targeting the same report endpoint: one using `jwt()` with the right scope, and one sending an RSA-signed JWT through `JwtDecoder`. Add wrong signature, wrong issuer, expired, and missing scope cases; explain why the mock test cannot replace these.

**Exercise 3 — Opaque tokens.** Write an `opaqueToken()` test for authorization, then use an HTTP introspection stub and the real introspector to test `active=true`, `active=false`, wrong scope, and service errors.

**Exercise 4 — OAuth2/OIDC.** Use `oauth2Login()` and `oidcLogin()` to test controller principal mapping. Then build an integration flow with an IdP stub: redirect, `state`/PKCE, callback, ID Token/nonce, and UserInfo. Document which test owns each check.

**Exercise 5 — Cookies and CSRF.** On an app with form login/session and CSRF enabled, compare `@WithMockUser`, `formLogin()`, and `with(csrf())`. Run a browser-like flow using a real cookie jar in tests and test missing/invalid tokens.

**Exercise 6 — SAML or mTLS.** Pick the mechanism your project actually uses. Write one post-Authentication principal mapping test and one negative protocol test: invalid SAML signature/conditions or an untrusted TLS certificate. Avoid claiming both tests cover the same layer.

**Exercise 7 — MFA/WebAuthn.** Inject a mocked `MFA_VERIFIED` authority to test policy, then design separate challenge/signature or TOTP/replay tests. Never claim "MFA works" when you only added a GrantedAuthority to a mock request.

**Exercise 8 — Traceability report.** For a real endpoint, fill out the template in section 19 and document at least one remaining verification gap. Propose an L2/L3 test with isolated fixtures to close that gap.

**Completion criteria:** learners can explain *what was mocked*, *what was verified for real*, and *which tests still need to be added*. The suite includes at least one **allowed** case, one **authorization-denied** case, and **credential/protocol rejection** cases matching the deployed mechanism, without lumping every outcome under a single "authentication test" label.

## 21. References

- [Spring Security — Testing with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): integrating SecurityFilterChain into Servlet HTTP tests.
- [Spring Security — Testing OAuth2 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `jwt()`, `opaqueToken()`, `oauth2Login()`, and `oidcLogin()`.
- [Spring Security — Testing HTTP Basic](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/http-basic.html): building HTTP Basic requests for authentication filters.
- [Spring Security — Testing Form Login](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/form-login.html): `formLogin()` and form submission lifecycle.
- [Spring Security — Testing CSRF](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): `with(csrf())`.
- [Spring Security — JWT Resource Server (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): decoder, signatures, and validation.
- [Spring Security — Opaque Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection.
- [Spring Security — OAuth2 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html): authorization-code login flow.
- [Spring Security — SAML 2.0 Login](https://docs.spring.io/spring-security/reference/servlet/saml2/login/index.html): SP, IdP, assertion validation.
- [Spring Security — X.509](https://docs.spring.io/spring-security/reference/servlet/authentication/x509.html): client-certificate authentication.
- [Spring Security — Testing WebFlux Authentication](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): `mockUser()`.
- [Spring Security — Testing OAuth2 on WebTestClient](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()`, `mockOAuth2Login()`, `mockOidcLogin()`.
- [Spring Security — WebFlux Testing Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `springSecurity()` and `WebTestClient`.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization code and state.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID Token, nonce, UserInfo, and OIDC validation.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credentials and challenges.
- [Web Authentication: WebAuthn Level 3](https://www.w3.org/TR/webauthn-3/): challenge, origin, RP ID, and credential validation.
