# Distinguishing OAuth2 Application Testing from Full-Protocol Conformance Certification

An OAuth2 test suite can pass thousands of green cases while the application still mishandles a critical step in the **Authorization Code + PKCE** flow. Conversely, an application that has successfully integrated with one Identity Provider (IdP) is not necessarily compliant with every requirement in the OAuth 2.0 specification, OpenID Connect, or a security profile such as FAPI 2.0. These two kinds of evidence answer **different questions**.

In the **Real OAuth2 Flows** chapter of the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection on Spring Security Servlet and Reactive applications using `spring-security-test`, `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and JWT/OAuth2/OIDC mock tools. This lesson shows how to use each testing tier properly, interpret `PASS` results accurately, design real OAuth2 flow tests with a controllable authorization server, and understand when an independent conformance/certification test suite is needed.

> **Important rule:** `oauth2Login()`/`oidcLogin()` in tests create a logged-in user to test the application. They **do not execute the full OAuth2/OIDC flow**. A test with real redirects, authorization code exchange, and token validation proves only the branches that test actually ran; it **does not produce full-protocol conformance certification**.

## 1. Three Questions to Separate Before Writing Tests

Consider a reporting system with a **Sign in with Organization** button. The application uses Spring Security to redirect the user to an authorization server, receive a `code`, fetch tokens, establish a session, and call a resource server.

### Question A — Is the Application Logic Correct?

Examples:

- When the principal has the `REPORT_VIEWER` authority, `/api/reports` returns the right data.
- When the principal lacks permission, the application returns `403` and does not modify data.
- When `OidcUser` has `sub=alice` and `email_verified=false`, the application does not grant admin rights.
- When `OAuth2AuthorizedClient` has scope `reports.read`, the service uses the corresponding token to call the API and never mixes tokens across principals.

You can verify these with controller/service tests using `@WithMockUser`, `.with(oauth2Login())`, `.with(oidcLogin())`, `.with(oauth2Client())`, `.with(jwt())`, or in WebFlux with the `mock...()` variants.

Valid conclusion: *"Given the security context and mocked data set up as above, the application enforces policy A/B."* There is no proof yet that the authorization server authenticated the user, issued a token, or checked PKCE.

### Question B — Does the Real OAuth2/OIDC Integration Flow Work Properly?

Examples:

- The browser is redirected to the authorization endpoint with `client_id`, `redirect_uri`, `response_type=code`, `scope`, `state`, and PKCE when needed.
- The callback uses the exact initiated transaction/session; invalid `state` is rejected.
- The authorization code is exchanged at the token endpoint using the appropriate client authentication and `code_verifier`.
- The JWT ID token/access token is validated against the right issuer, audience, signature, timestamps, and nonce when applicable.
- Spring Security establishes the session, principal, authorities, and stores `OAuth2AuthorizedClient` matching the successful transaction.
- Failed logins, forged callbacks, reused codes, token errors, or missing permissions are safely rejected.

To answer this question, requests must run **through the real filters and client/provider**, using a test authorization server or simulated HTTP endpoints returning protocol-compliant responses, while observing requests/responses across boundaries. This is an **application integration test or E2E test**.

### Question C — Does an Implementation Comply with a Standard Profile and Qualify for Certification?

For example: an **OpenID Connect Relying Party**, **OpenID Provider**, or **OAuth2 Client/Authorization Server under FAPI 2.0** seeking evaluation against the corresponding test suite of the chosen profile.

This question requires formal profile criteria, a conformance test suite matching the role, implementation scope, negative cases, review procedures, and submission of results if certification is desired. Integrating against a single IdP or writing custom tests does not replace this.

| Verification Tier | Subject | Primary Question | Valid Conclusion |
|---|---|---|---|
| Unit/component | Services, converters, controllers | Is principal, scope, and permission handling right? | Application logic is right for the fixture |
| Spring MVC/WebFlux security test | Endpoints + filters applied with a mock principal | Is HTTP authorization right once authenticated? | Request rules work under the test config |
| OAuth2 integration test | Client/filters + authorization/token/JWKS/userinfo endpoints | Does the configured flow run properly against a test provider? | The tested flow and asserted invariants hold |
| E2E against target IdP | Browser + app + IdP + resource server | Do both sides' deployments interact properly in the tested environment? | Cross-system integration works in the tested scenario |
| Profile conformance test | Specific role/protocol evaluated by a prescribed test suite | Are the requirements of the **selected profile** met? | Conformance result for that profile and test version |
| Formal certification | Implementation submitted and approved under a certification body's process | Does it satisfy specific certification conditions? | Claim certified only after completing the process |

There is no valid inference: `all unit tests PASS` ⇒ `OAuth2 compliant`; or `IdP X login PASS` ⇒ `OIDC/FAPI certified`.

## 2. Understanding Protocol Roles Accurately

Within a single system, "OAuth2 application" can refer to multiple roles:

| Role | Typical Responsibility | Boundaries to Test |
|---|---|---|
| **OAuth2 Client** | Initiates authorization, sends token requests, manages access/refresh tokens | Redirects, code exchange, token storage, outbound Bearer |
| **Authorization Server (AS)** | Authenticates/grants authorization, issues and manages tokens | PKCE, redirect URI, client binding, code reuse, token endpoint |
| **Resource Server (RS)** | Protects APIs and validates tokens/authorities | Signatures or introspection, issuer/audience, scopes, resource ownership |
| **OpenID Connect Relying Party (RP)** | Logs users in based on ID token/UserInfo | `sub`, `iss`, `aud`, nonce, session, identity mapping |
| **OpenID Provider (OP)** | Provides identity capabilities per OIDC | Discovery, ID token, UserInfo, user authentication, and supported profiles |

One Spring Boot application can play **multiple roles**: acting as an OAuth2 Client logging in with an IdP, while also acting as a Resource Server for internal APIs. Testing client login does not automatically test the resource server's decoder; testing an API JWT does not automatically prove code exchange or OIDC callbacks.

**Example:** `GET /api/private` with `.with(jwt().authorities(...))` proves authority matching on the API, but does not prove the login flow with Google/Keycloak/an organization IdP. Conversely, logging in successfully via an IdP does not yet prove every API in the system enforces resource-ownership authorization.

## 3. Identifying `spring-security-test` Tools and Where They Stop

In a Servlet application:

```java
// Simulate a principal with a role.
mockMvc.perform(get("/api/reports")
        .with(user("alice").roles("REPORT_VIEWER")))
    .andExpect(status().isOk());

// Simulate completed OAuth2 login.
mockMvc.perform(get("/api/me")
        .with(oauth2Login()
                .attributes(attrs ->
                        attrs.put("sub", "alice"))))
    .andExpect(status().isOk());

// Simulate a logged-in OIDC principal.
mockMvc.perform(get("/api/me/oidc")
        .with(oidcLogin()
                .idToken(idToken ->
                        idToken.claim("sub", "alice"))))
    .andExpect(status().isOk());

// Simulate a resource server JWT authentication.
mockMvc.perform(get("/api/reports")
        .with(jwt().authorities(
                new SimpleGrantedAuthority(
                        "SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

Typical static imports:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oauth2Login;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;
```

Examples using `.with(...)` are **request post-processors**. They create an authentication or authorized client for testing, bypassing the part of the protocol used to obtain that state. The illustrative endpoints must exist and permission policies must match the fixture for assertions to run.

With WebFlux:

```java
client.mutateWith(mockOAuth2Login()
        .attributes(attrs -> attrs.put("sub", "alice")))
    .get()
    .uri("/api/me")
    .exchange()
    .expectStatus().isOk();

client.mutateWith(mockOidcLogin()
        .idToken(idToken -> idToken.claim("sub", "alice")))
    .get()
    .uri("/api/me/oidc")
    .exchange()
    .expectStatus().isOk();

client.mutateWith(mockJwt()
        .authorities(new SimpleGrantedAuthority(
                "SCOPE_reports.read")))
    .get()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isOk();
```

Corresponding static imports from `SecurityMockServerConfigurers`: `mockOAuth2Login`, `mockOidcLogin`, and `mockJwt`. These examples apply to a `WebTestClient` **bound to a Spring Security test server/application context**; they do not inject a mocked security context into a remote server running elsewhere.

### What Is Proved vs. Not Proved

| Test Command | What It Proves | What It Does Not Prove |
|---|---|---|
| `@WithMockUser` | Rules against a mock-user `Authentication` | OAuth2 redirect, code exchange, token validation |
| `oauth2Login()` | Controller/filter receives `OAuth2User` and app processes attributes/authorities | Off-network login, IdP, PKCE, `state`, token endpoint |
| `oidcLogin()` | Controller/filter receives `OidcUser`, app reads ID token/UserInfo fixture | Real ID token signature, nonce, issuer, audience |
| `oauth2Client()` | App reads a pre-prepared `OAuth2AuthorizedClient` | Token endpoint actually issuing/refreshing tokens |
| `jwt()` | Authorization given a pre-built `JwtAuthenticationToken` | JWT decoder, signature, validators, issuer, audience |
| `mockOAuth2Login()`/`mockOidcLogin()` | Same in WebFlux tests | Real redirect/token validation protocol |
| `mockJwt()` | Reactive authorization | Whether an HTTP token is valid |

All of the test layers above are completely valid and belong in CI. What needs fixing is **how tests are named and what conclusions are drawn**. Name a test `oidcUserWithUnverifiedEmailIsDenied` rather than `allOidcSecurityIsCompliant` if the test only evaluates one claim.

## 4. Application Example: Testing Post-Login Authorization Decisions

Suppose an application has `/api/profile/subject` reading the `sub` claim from the OIDC principal. Minimal illustrative code for Spring MVC:

```java
@RestController
@RequestMapping("/api/profile")
class ProfileController {

    @GetMapping("/subject")
    Map<String, String> subject(
            @AuthenticationPrincipal OidcUser user) {
        return Map.of("subject", user.getSubject());
    }
}
```

Configuration requiring authentication:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http)
        throws Exception {

    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/profile/**")
                .authenticated()
            .anyRequest().denyAll())
        .oauth2Login(Customizer.withDefaults())
        .build();
}
```

MVC Test:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ProfileAuthorizationIT {

    @Autowired
    MockMvc mockMvc;

    @Test
    void loggedInOidcUserSeesOwnSubject() throws Exception {
        mockMvc.perform(get("/api/profile/subject")
                    .with(oidcLogin()
                        .idToken(token ->
                            token.claim("sub", "alice"))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.subject")
                        .value("alice"));
    }
}
```

Key imports:

```java
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.security.config.Customizer;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;
```

The configuration above illustrates an application that already has a corresponding `ClientRegistration` to initialize OAuth2 login. If no `ClientRegistrationRepository` exists yet, configure an appropriate test client; an `oidcLogin()` test does not replace ApplicationContext loading requirements.

The `200`, `{"subject":"alice"}` result proves that the controller reads claims from **a mocked principal**. It does not prove that `alice` ever logged in via an IdP, that the ID token has a valid signature, or that the callback had a valid `state`/`nonce`.

### An Application-Layer Negative Case

Suppose business policy only lets users with `email_verified=true` view billing history. The service should check that attribute and object-level permissions per internal contract:

```java
boolean allowed =
        Boolean.TRUE.equals(
                oidcUser.getIdToken()
                        .getClaim("email_verified"))
        && billingService.canView(
                oidcUser.getSubject(), invoiceId);
```

Use two OIDC fixtures:

```java
// Simulated input for unverified email.
.with(oidcLogin()
    .idToken(t -> t.claim("email_verified", false)))

// Simulated input for verified email.
.with(oidcLogin()
    .idToken(t -> t.claim("email_verified", true)))
```

Tests must assert allowed/denied business outcomes and DB state. Neither fixture **proves** that an IdP signed the `email_verified` claim or that the application validates ID tokens in the wild.

## 5. Authorization Code + PKCE: Steps Absent from Mock Login

An OAuth2/OIDC web application flow typically includes:

```mermaid
sequenceDiagram
    participant U as Browser
    participant C as Spring OAuth2 Client
    participant A as Authorization Server
    participant R as Resource Server
    U->>C: GET /private
    C-->>U: 302 /oauth2/authorization/org
    U->>C: GET /oauth2/authorization/org
    C-->>U: 302 /authorize?...state...PKCE...
    U->>A: /authorize (login / consent)
    A-->>U: 302 callback?code=...&state=...
    U->>C: GET /login/oauth2/code/org?code&state
    C->>A: POST /token (code, redirect_uri, client auth, verifier)
    A-->>C: access token / ID token / refresh token
    C->>C: Validate response, build principal, create session
    C-->>U: 302 /private or target URL
    U->>C: GET /private with session
    C->>R: Authorization: Bearer access_token
    R-->>C: Data or error per scope/token
    C-->>U: Business response
```

Not every application calls a resource server immediately after login; the diagram illustrates a full case. When testing an OAuth2 Client, the critical branches lie in **redirect**, **callback**, **token endpoint**, **user identity mapping**, **token storage**, and **outbound API calls**.

If a test starts with:

```java
mockMvc.perform(get("/private").with(oidcLogin()));
```

then the entire segment from `/authorize` through `/token` in the diagram has been **replaced by a fixture**. That is intentional and good when testing business logic; it is also why you must never use this test to conclude that the entire protocol is implemented correctly.

## 6. Testing Redirect Initiation with Real Spring Configuration

Before testing callbacks, you can verify how the real application builds the authorization request.

```java
@SpringBootTest
@AutoConfigureMockMvc
class OAuth2RedirectIT {

    @Autowired
    MockMvc mockMvc;

    @Test
    void startsAuthorizationCodeFlow() throws Exception {
        MvcResult result =
                mockMvc.perform(
                        get("/oauth2/authorization/org"))
                    .andExpect(status().is3xxRedirection())
                    .andReturn();

        String location =
                result.getResponse().getRedirectedUrl();

        assertThat(location).isNotBlank();
        URI redirect = URI.create(location);

        assertThat(redirect.getScheme())
                .isEqualTo("https");
        assertThat(redirect.getRawQuery())
                .contains("response_type=code")
                .contains("client_id=")
                .contains("state=")
                .contains("redirect_uri=");
    }
}
```

The example assumes `registrationId=org`, and that this endpoint is handled by `OAuth2AuthorizationRequestRedirectFilter` and a valid configured client registration. Spring MVC can produce the redirect to the IdP's authorization endpoint **without making any HTTP call to the IdP** in this test. When a project uses a different scheme for a local simulated IdP, replace the `https` expectation with the scheme validly defined in the test environment.

Additional imports:

```java
import java.net.URI;
import org.springframework.test.web.servlet.MvcResult;
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;
```

The test above proves **initial redirect configuration**, not that a server receives the request or that callbacks are processed. To increase the value of the test:

- Parse query parameters structurally to check the **values** of `client_id`, `redirect_uri`, `scope`, and `response_type`, not merely their presence.
- Capture `state` from the first initiation, trigger a second initiation, and verify they differ by design; never hardcode `state` values.
- If the application uses PKCE, verify `code_challenge` and `code_challenge_method=S256` are present, and prove the matching `code_verifier` only appears in the token request. Do not assume every confidential client enables PKCE automatically without configuration.
- Verify that the callback/redirect URI matches the URI registered with the IdP per configuration; never turn a user-controlled parameter into an open redirect.
- If the application supports multiple IdPs, verify each registration uses its corresponding authorization/token endpoint and issuer without mixing transactions across providers.

According to [OAuth 2.0 Security Best Current Practice, RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html), public clients must use PKCE for authorization codes; confidential clients are recommended to use PKCE, and authorization servers must support PKCE. The same document specifies protecting callbacks against CSRF, exact redirect URI matching (with defined exceptions), and preventing mix-up when interacting with multiple authorization servers. **A redirect containing PKCE parameters does not yet prove the token endpoint verifies `code_verifier`.**

## 7. Testing Callbacks and Code Exchange with a Test Authorization Server

This is a fundamentally different level from `.with(oauth2Login())`. You simulate the **HTTP protocol** at the IdP boundary while letting Spring Security code run for real. You can use a local authorization server or a loopback HTTP stub/JWKS server matching the features the application needs.

### 7.1. Recommended Test Flow

1. Load the application's real `ClientRegistration` config with issuer/authorization/token/UserInfo/JWKS URLs pointed at the test endpoints.
2. Create a simulated HTTP session/browser that preserves cookies and state across requests.
3. Call `/oauth2/authorization/org`, capture the redirect, and extract `state`, `redirect_uri`, PKCE challenge, and other parameters.
4. Have the browser send the authorization request to the test authorization server.
5. The test server issues an authorization code **bound to the transaction** and redirects the browser back to the callback with `code` and `state`.
6. Invoke the callback on Spring Security with the exact initiated session; monitor the token request reaching the test server.
7. The test server validates code, client binding, redirect URI, and PKCE per policy and returns the token response.
8. If using OIDC, the client fetches JWKS/metadata or uses preconfigured data, validates the ID token, nonce, issuer/audience, and fetches UserInfo if required by the application.
9. Assert that session/principal/authorities/authorized client were created; call a protected endpoint to prove login works after the callback.
10. Run isolated negative cases: wrong state, wrong/expired/reused code, token endpoint error, ID token wrong signature/wrong nonce, conflicting userinfo, narrowed permissions.

**The observation target** is requests and responses flowing through the application's actual filters, converters, and managers. Do not construct an `OAuth2AuthenticationToken` manually for the final step when trying to verify real code exchange, because doing so removes the exact piece under test.

### 7.2. Where Is an HTTP Stub Evidence?

When using `MockWebServer`, WireMock, or a standalone authorization server in a container, you can inspect the HTTP request to the token endpoint:

```text
POST /oauth2/token
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code
&code=code-for-current-session
&redirect_uri=https%3A%2F%2Fclient.example.invalid%2Flogin%2Foauth2%2Fcode%2Forg
&code_verifier=<matching verifier if using PKCE>
```

In this example, the client authentication method (HTTP Basic, `private_key_jwt`, mTLS, etc.) depends on the selected `ClientRegistration` and profile. Do not force sending `client_secret` in the body if policy uses another method.

If the stub blindly returns new tokens **without checking `code_verifier`**, a positive test proves Spring sends a request containing that field, yet does not prove the authorization server enforces PKCE. When testing PKCE end-to-end, the test authorization server must reject a wrong verifier, or an appropriate conformance suite must evaluate the authorization server.

### 7.3. Minimum Error Responses to Test

| Variant | Fault Source | Expectation at Spring Client | What Can Be Proved |
|---|---|---|---|
| Callback with wrong `state` | Browser/test | Rejected; no new authenticated session created | Client verifies state/transaction binding |
| Callback without initiated session | Browser/test | Does not accept a code lacking a transaction | Client does not trust codes in isolation |
| Token endpoint returns `invalid_grant` | Test AS | Login fails; no valid authorized client saved | Code-exchange error handling |
| Token endpoint timeout | Test AS | Controlled error handling; does not treat login as succeeded | Network failure handling |
| ID token signed by another key | Test OP | OIDC login rejected | Client verifies signatures |
| ID token wrong `iss`/`aud` | Test OP | OIDC login rejected | Client verifies issuer/audience |
| ID token wrong nonce when flow uses nonce | Test OP | OIDC login rejected | Client validates transaction nonce |
| UserInfo `sub` mismatches ID token | Test OP | Does not mis-link users | Client cross-checks OIDC identity |
| Token response missing required fields | Test AS | Rejects malformed response | Client handles response structure |

Do not claim a single wrong-`state` test proves full CSRF protection without testing session binding, multiple tabs, replay, and alternative callback origins. Likewise, a single wrong-nonce test does not prove full OIDC ID token validation.

### 7.4. OAuth2 Is Not Identical to OIDC

**OAuth2** primarily specifies authorization for issuing tokens to clients. **OIDC** adds a user identity authentication layer via ID tokens and requirements such as `sub`, ID token validation, flow-dependent nonce, UserInfo, and discovery. Therefore:

- A `.with(oauth2Login())` test does not automatically test OIDC ID tokens.
- A `.with(oidcLogin())` test only supplies a mocked `OidcUser`; it does not call a real issuer/JWKS.
- A valid JWT access token is not by default a valid **ID token** for logging in.
- A valid ID token is not by default an **access token** accepted by a resource server.

When a system uses OIDC, write dedicated test cases for **linking users by `(issuer, subject)`**, avoiding treating email as a sole unique identifier when policy forbids it; emails can change or be unverified.

## 8. Distinguishing Client Application Testing from Authorization Server Testing

Suppose a Spring OAuth2 Client application sends the right code verifier and logs in successfully against a test authorization server. That does not prove the target authorization server:

- always rejects mismatched `redirect_uri` values;
- binds authorization codes to the right client/redirect URI;
- blocks authorization code reuse;
- enforces PKCE at the token endpoint for every public client;
- protects refresh tokens and detects rotation/reuse per profile;
- fully enforces consent and scope policies.

Those responsibilities belong to the **AS**, not to the client's controllers.

Example OAuth2 Client test:

```java
// Only verifies that the client sends code_verifier in the token request.
// Does not yet verify whether the AS actually rejects a wrong verifier.
assertThat(tokenRequestBody)
        .contains("grant_type=authorization_code")
        .contains("code_verifier=");
```

A test for an Authorization Server must create two transactions with different code challenges, send the wrong verifier to the token endpoint, and verify that the server **rejects** per protocol; then verify codes cannot be exchanged illicitly. This tests the **token-issuing party** and cannot be replaced by `.with(oauth2Login())`.

### Same Vulnerability, Two Responsible Parties

| Vulnerability | Client-Side Test | Authorization Server-Side Test |
|---|---|---|
| PKCE | Client emits challenge/verifier bound to transaction | Server validates verifier, prevents downgrade and injection |
| `redirect_uri` | Client sends registered URI, no open redirect | Server validates URI per policy |
| `state` | Client binds callback to transaction/user agent | AS echoes state per request; CSRF responsibility remains on the client |
| Authorization code | Client exchanges code once, handles errors/replay | AS binds code to client/redirect and blocks reuse |
| Client authentication | Client uses the registered method properly | AS rejects unauthenticated/wrong-key clients |
| Scope | Client requests and handles granted scopes | AS restricts scope issuance per policy |
| Access token | Client stores/sends tokens properly | RS/AS verifies, revokes, or introspects per architecture |

When evaluating **full-protocol compliance**, explicitly identify whether the product is acting as Client, AS, RS, OP, or RP; which profiles are claimed; and which test suite covers each party.

## 9. When Is It Called a Conformance Test?

**Conformance** means an implementation is evaluated against **defined requirements of a specific standard/profile and role**, using an appropriate test suite. In the OAuth2/OIDC context, requirements may come from foundational RFCs, OAuth Security Best Current Practice (BCP), OIDC Core/Discovery, or a security profile such as FAPI.

Examples:

- An **OIDC Relying Party** needs to test RP capabilities per the applicable profile.
- An **OpenID Provider** needs to test OP requirements, including ID token issuance and metadata if required by the profile.
- A **FAPI 2.0 OAuth Client** must be evaluated against the corresponding client profile with all security mechanisms required by that profile.
- A **FAPI 2.0 Authorization Server** must be evaluated against the separate AS profile; a client working with the AS does not by itself prove AS conformance.

**There is no single "OAuth2 test" suite that certifies every role, every grant, every extension, and every environment.** A profile may cover only a specific set of grants, client authentication methods, token types, endpoints, and security features.

### 9.1. OpenID Foundation Has Its Own Tooling and Process

The OpenID Foundation publishes **conformance testing** suites and a **certification** program for supported profiles. This suite can simulate an OP/AS to evaluate an RP/Client, or act as a client to evaluate an OP/AS, depending on the role. Implementers select a test plan/profile, configure endpoints, run all required tests, review results, and complete submission/review steps under the certification program if they wish to use certification claims/marks.

References:

- [OpenID Foundation — Certification](https://openid.net/certification/)
- [OpenID Foundation — Testing OpenID Connect Relying Parties](https://openid.net/certification/connect_rp_testing/)
- [OpenID Foundation — Testing OpenID Connect Providers](https://openid.net/certification/connect_op_testing/)
- [OpenID Foundation — How to certify your implementation](https://openid.net/certification/how-to-certify-your-implementation/)

**Running a few cases** of the conformance suite and **being certified** are two different states. Only claim "OpenID Certified" or an equivalent FAPI certification after obtaining valid results and formal approval for the exact **product, version, and profile**. Documentation/fees/processes may be updated by the certification body, so consult the official pages when preparing a submission.

### 9.2. FAPI 2.0 Is Not Ordinary OAuth2

The [FAPI 2.0 Security Profile](https://openid.net/specs/fapi-security-profile-2_0-final.html) targets high-security APIs and imposes concrete requirements such as sender-constrained access tokens via DPoP or mTLS, specific client authentication mechanisms, tight metadata binding, and profile-defined attack mitigations.

An application logging in with `oauth2Login()` and returning `200` **does not automatically satisfy FAPI**. Even a real Authorization Code + PKCE flow is insufficient if the profile also mandates sender-constrained tokens, PAR/JAR/JARM, or other mechanisms depending on the chosen profile.

The OpenID Foundation has published test/certification suites for the FAPI 2.0 Security Profile and Message Signing with explicit role/profile scopes. When FAPI is required, identify the final profile version and corresponding test plan; never slap a "FAPI compliant" label onto an ordinary Spring Security test suite.

### 9.3. OAuth Security BCP Is a Best-Practice Standard, Not a Blanket Certificate

[RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html) is a BCP document (updating security guidance for OAuth2). It specifies constraints and recommendations such as redirect protection, PKCE, avoiding weaker grants, mitigating CSRF/mix-up, and token management.

Testing against RFC/BCP requirements is highly valuable, yet passing an internal test suite **does not automatically generate an "RFC 9700 certificate."** When reporting, state precisely which requirements/clauses were tested and the boundaries of testing.

## 10. Evidence Matrix by Protection Layer

To make a test report useful, each row should state **mechanism**, **inspection point**, **input data**, **expectation**, and **limits**.

| Behavior to Prove | Appropriate Test | Data / Action | Allowed Conclusion |
|---|---|---|---|
| Endpoint allows only `REPORT_VIEWER` | MockMvc with `@WithMockUser`/`oidcLogin()` | Valid and insufficient authorities | Endpoint rule works |
| Reads only own profile | Service/MockMvc integration + DB test | Alice accesses Bob's data | No object-level privilege escalation in tested case |
| Controller reads OIDC `sub` properly | `oidcLogin()` / `mockOidcLogin()` | Claim `sub=alice` | Principal mapping logic is right |
| Redirect includes `response_type=code` | MockMvc with real OAuth2 Client config | `/oauth2/authorization/org` | Initiation URL built properly |
| PKCE challenge emitted | Integration with real authorization-request resolver | Capture redirect and session | Client generates challenge per policy |
| PKCE verifier sent | Fake AS/token endpoint receiving HTTP | Record token request | Client sends verifier for code matching transaction |
| AS rejects wrong verifier | AS/conformance test | Mismatched code/challenge/verifier | AS enforces PKCE in tested case |
| Client blocks wrong-state callback | Integration sharing session | Alter `state` in callback | Client rejects mismatched transaction |
| ID token with wrong issuer blocked | OIDC integration, test OP | Validly signed JWT with different `iss` | Client issuer validator works |
| JWT access token with wrong signature blocked | Resource Server integration | Bearer token signed by unknown key | Decoder/validator blocks invalid signature |
| Outbound token missing scope | OAuth2 Client + downstream stub | Token lacks `reports.read` | How client/RS handles scope in tested case |
| Expired token refreshed | Authorized-client manager + token stub | Old token expired, valid refresh token | Re-authorization logic works |
| Login with real IdP | Browser E2E in test environment | Full redirect/callback | Two-party integration works in test environment |
| Meets OIDC RP profile | Conformance suite for RP | Full current test plan | Conformance status for profile |
| Achieves OIDC RP certification | Formal certification process | Valid results submitted/approved | Certified for specific profile/implementation |

One test may span **multiple layers**, but conclusions must never extend beyond actual observations. For example, testing real JWT signatures at a resource server does not prove OIDC logout, dynamic registration, or that the AS prevents authorization code reuse.

## 11. Practice Designing a "Real Flow" Integration Test Layer

Using a controllable test authorization server balances speed and confidence. Test layout should be transparent:

```text
src/test/java/.../oauth2/
    LoginPolicyTest.java           (mocked principal)
    AuthorizationRedirectIT.java   (real Spring redirect)
    AuthorizationCodeFlowIT.java   (callback + simulated token endpoint)
    OidcTokenValidationIT.java     (signed ID token/JWKS/claims)
    ResourceServerJwtIT.java       (real Bearer JWT)
    AuthorizedClientRefreshIT.java (real refresh provider/manager)
    BrowserLoginE2E.java           (if browser/test IdP is needed)
```

This is a suggested layout of test types, not a requirement to create the files in STEP 4.

### 11.1. Preparing the Test IdP for the Right Target

- If the goal is solely inspecting **client requests**, an HTTP stub may suffice.
- If you need to test code binding/PKCE/replay as a protocol, use a **test authorization server with logic enforcing** those checks or a conformance suite with matching cases.
- If you need to verify ID tokens/JWKS, the server can return tokens **genuinely signed with test keys**, while the app keeps production decoders/validators.
- If you need to prove user interaction, use browser tests with cookies, redirects, and sessions; `MockMvc` can also test multi-request flows provided it preserves corresponding sessions/correlation.
- If you need to evaluate interoperability with a target provider, add an E2E suite on the IdP's tenant/sandbox using dedicated-lifecycle test credentials.

### 11.2. Separating Negative Cases by Cause

A negative test should break **exactly one condition**. For example, to test a wrong nonce, use an ID token with a valid signature, valid issuer/audience, and unexpired timestamps, changing only the nonce; if the signature is also invalid, rejection does not prove nonce was checked.

Similarly, to test anti-CSRF on the callback, do not send a request missing a session *and* with an invalid code *and* with a wrong state and merely assert login failed. Write separate cases holding all other conditions constant so you know which defense triggered.

### 11.3. Verifying Post-Conditions

For authentication/authorization failures, assert additionally:

- No new trusted `Authentication` is attached to the session.
- No valid `OAuth2AuthorizedClient` is saved from a rejected token response.
- No new account link is created between an internal user and a wrong `sub`.
- No `authorization_code`, access/refresh token, or ID token is leaked in bodies, logs, inappropriate cookies, or disallowed redirects.
- No login-success business events are emitted when authentication fails.
- No resource server calls are made using a token deemed invalid.

Use test databases/repositories or spies at proper outbound ports to observe. A `401`/`403`/failure redirect status alone does not prove these post-conditions.

## 12. Servlet vs. Reactive Differences

| Topic | Servlet | Reactive |
|---|---|---|
| HTTP test tool | `MockMvc` | `WebTestClient` |
| Mock user | `@WithMockUser`, `user()` | `mockUser()` or corresponding annotation depending on binding |
| Mock OAuth2 Login | `oauth2Login()` | `mockOAuth2Login()` |
| Mock OIDC Login | `oidcLogin()` | `mockOidcLogin()` |
| Mock authorized client | `oauth2Client()` | `mockOAuth2Client()` |
| Mock JWT Authentication | `jwt()` | `mockJwt()` |
| Security config | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Where security context lives | Servlet security context | Reactor context |
| Authorized client component | `OAuth2AuthorizedClientManager` | `ReactiveOAuth2AuthorizedClientManager` |

**Both mock approaches bypass the real flow.** Therefore, to test the protocol in WebFlux, you must likewise send a genuinely signed Bearer header/JWT or run HTTP redirects/token exchange against a test authorization server, ensuring requests pass through `SecurityWebFilterChain`.

Reactive example:

```java
// Application policy with mocked principal:
client.mutateWith(mockOidcLogin()
        .idToken(token ->
                token.claim("sub", "alice")))
    .get()
    .uri("/api/profile")
    .exchange()
    .expectStatus().isOk();

// Real flow requires HTTP and a token issued by a test endpoint:
client.get()
    .uri("/api/reports")
    .header(HttpHeaders.AUTHORIZATION,
            "Bearer " + signedTestAccessToken)
    .exchange()
    .expectStatus().isOk();
```

The second snippet only truly tests JWT validation if the target server is a resource server configured with a real decoder/validator; the test must supply a validly signed JWT over HTTP alongside matching JWKS/keys. Otherwise, `200` could result from bypassed security, so add cases where invalidly signed or insufficient-scope JWTs are rejected.

When `WebTestClient` sends HTTP over the network to a running server (even localhost), security-context mutations like `mockOidcLogin()` on the mock client do not automatically log in on the server. Use mock APIs when the test binds directly to the application in the same runtime with `springSecurity()` properly integrated.

## 13. Claims to Avoid in Test Documentation

| Overbroad Claim | Why It Is Incorrect | Evidence-Based Phrasing |
|---|---|---|
| "App is OAuth2 compliant because every `@WithMockUser` test PASSES." | Does not test tokens/redirects/callbacks | "Rules for tested endpoints work with mock principals." |
| "OIDC login is compliant because `oidcLogin()` returns `200`." | Pre-built OIDC principal | "Controller handles mocked OIDC claims as specified." |
| "PKCE is secure because the redirect has `code_challenge`." | Did not test verifier/binding at the AS | "Client generates challenge; AS enforcement requires separate testing." |
| "Tokens are validated because `.with(jwt())` succeeds." | Does not run the real decoder | "Authorization works given a pre-built `JwtAuthenticationToken`." |
| "Integrated with one IdP, so all IdPs are supported." | Metadata, claims, and auth methods differ | "Interop PASS with IdP X and configuration Y." |
| "10 OIDC tests PASS means OpenID Certified." | Certification requires profile, full test plan, and process | "10 internal cases PASS; no formal certification yet." |
| "Application is fully OAuth2 certified." | Certification is scoped to specific roles/profiles | "Implementation X achieved certification for profile Y under record Z." |
| "Testing FAPI with a sample DPoP token is enough." | FAPI mandates numerous behaviors and negative tests | "Tested DPoP mechanism in scenario A; conformance testing per FAPI profile needed." |
| "A `403` response proves all side effects were blocked." | DB writes or events may still have occurred | "Verified response and post-conditions X, Y, Z." |

Wording also reflects verification depth. `Tested`, `verified for scenarios`, `interoperable with`, `conformant to profile X`, and `certified for profile X` carry distinct meanings; use each phrase only when backed by matching evidence.

## 14. Checklist for Selecting a Test Suite in a Real Project

Before starting, answer:

1. **Role:** Is the application a Client, RS, AS, RP, or OP? How many roles coexist in the same codebase?
2. **Supported flows:** Authorization Code + PKCE, Client Credentials, refresh token, logout, OIDC UserInfo/Discovery? Which flows are **actually enabled**?
3. **Threats:** Callback CSRF, code injection, mix-up, replay, open redirect, token leakage, wrong issuer/audience, object-level privilege escalation?
4. **Test goal:** Business rules only, HTTP interaction, integrated flow, or formal profile conformance?
5. **Mock boundary:** Which principals and tokens are pre-built? Which components must run unmodified?
6. **Observable artifacts:** Redirect URLs, session/state/nonce, token requests, JWKS, principals, authorities, DB, and events?
7. **Negative cases:** Does each failure condition have an isolated test with all other conditions valid?
8. **Positive controls:** Does the same route/flow succeed with valid inputs?
9. **Result evidence:** Do test logs mask credentials and clearly capture configuration/profile, environment, code version, and assertions?
10. **Certification needs:** Is an official OIDC/FAPI profile and conformance submission needed, or only internal QA?

### Example Test Time Allocation

| Goal | Prioritized Tier | Reasonable Cadence |
|---|---|---|
| Many role/claim combinations, HTTP status/data checks | `spring-security-test` with mocks | Every commit/PR |
| Redirect URI, state/PKCE wiring, converters, validation | Spring integration + test IdP/JWKS | Every security-related PR; frequent CI runs |
| Refresh tokens, token endpoint, and outbound APIs | Integration with request-verifying stubs | On CI or integration builds |
| Browser, callback, cookies, session, and IdP sandbox | Browser E2E | Appropriate builds or scheduled runs |
| Profile conformance | Official suite | Per release/certification cycle and when profile/implementation changes |

Cadences are examples of an engineering workflow, not mandatory standards. Appropriateness depends on system risk and test execution cost; **never replace conformance testing with thousands of mock tests** just because they run fast.

## 15. Practice Exercise: Two Conclusions from the Same Application

Suppose a Spring Boot app uses OIDC login via registration `org` and `/api/reports` requires `ROLE_REPORT_VIEWER`.

**Part A — Testing application policy:**

- Use `.with(oidcLogin().authorities(new SimpleGrantedAuthority("ROLE_REPORT_VIEWER")))` to call `/api/reports`.
- Call the same endpoint again with a different authority; assert the request is denied.
- Create two fixtures `sub=alice` and `sub=bob`; verify object-level authorization against DB data.
- Verify rejected requests neither mutate data nor leak resources.
- **Conclusion:** "The application properly handles the tested mocked identities/permissions."

**Part B — Testing OAuth2/OIDC flow integration:**

- Use real `ClientRegistration` config pointed at a test IdP.
- Capture `/oauth2/authorization/org` redirect, verifying `response_type=code`, `state`, callback URI, and PKCE if used.
- Call the callback with wrong state, same session; assert no login is created.
- Call a valid callback; inspect the token request reaching the test IdP.
- Return a genuinely signed ID token with valid claims, then assert login, principal, and session.
- Try an ID token with wrong issuer or nonce (in flows using nonce) and verify it is blocked.
- **Conclusion:** "The specific flow steps ran for real through Spring Security and passed the defined checks."

**Part C — Conformance evaluation:**

- Identify which profile the application supports as an OIDC RP.
- Select the appropriate OpenID Foundation conformance plan, configuring the RP against the conformance suite.
- Execute all required cases per plan and archive results/evidence; resolve any failures.
- If certification claims are needed, complete the organization's certification process.
- **Conclusion:** State `conformant/certified` strictly within the scope of the evidenced profile, role, version, and process.

### Self-Assessment Questions

**1.** An `.with(oidcLogin())` test returns `200`: does that prove the ID token signature was verified? **No.** The test supplied a mocked OIDC principal.

**2.** An HTTP redirect contains `code_challenge_method=S256`: does that prove the authorization server rejects a wrong verifier? **No.** You must test the corresponding AS's token endpoint.

**3.** Login succeeds against an IdP sandbox: can the application call itself "OpenID Certified"? **No.** Successful integration is interoperability evidence for the tested cases.

**4.** A resource server unit test using `.with(jwt())` returns `403` when missing a scope: does that prove a JWT with a wrong `aud` is blocked before authorization? **No.** You must test genuinely signed tokens through the decoder and validator.

**5.** Can a conformance suite designed to test an RP certify an OP? **No.** Each role/profile has its own test plan and criteria.

## 16. Authoritative References

- [Spring Security — Testing OAuth 2.0 with MockMvc (Servlet)](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security — Testing OAuth 2.0 with WebTestClient (Reactive)](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html)
- [Spring Security — OAuth 2.0 Client (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414.html)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
- [OpenID Foundation — Certification & Conformance Testing](https://openid.net/certification/)
- [FAPI 2.0 Security Profile — Final](https://openid.net/specs/fapi-security-profile-2_0-final.html)

A well-designed test suite uses mocked OAuth2/OIDC to verify **application logic** rapidly, uses real or simulated endpoints/tokens/JWKS at the HTTP boundary to verify **integration flows**, and reserves **conformance/certification** terminology strictly for evaluating the target profile through its proper process. Separating these scopes clearly makes every green test run meaningful: readers know exactly which mechanisms have been proven, which still need verification, and what level of conclusion can be trusted.
