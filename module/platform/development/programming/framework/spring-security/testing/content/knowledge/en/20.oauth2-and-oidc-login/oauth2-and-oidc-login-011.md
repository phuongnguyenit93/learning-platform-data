# Separating Post-Login Authorization Testing from Login Protocol Testing

When a Spring Security application allows login via OAuth2 or OpenID Connect (OIDC), a test case can be written very concisely with `spring-security-test`: `MockMvc` attaches a mock user via `oauth2Login()` or `oidcLogin()`, then checks whether the endpoint returns 200 or 403. This approach is well suited to prove **whether a logged-in user is permitted to perform an action**. However, it **does not prove** that the application properly executed Authorization Code login, verified `state`/`nonce`, exchanged the authorization code for tokens, validated the ID Token signature, or established a session after the callback.

This lesson belongs to the **OAuth2 and OIDC Login** chapter of the `SPRING_SECURITY_TESTING` module, focusing on the boundary between two kinds of testing: **post-login authorization** and **the login protocol**. The methods use `MockMvc`, `@WithMockUser`, `oauth2Login()`, `oidcLogin()`, `SecurityContext`, and allow/deny test cases on Servlet applications. The end explains how to translate this mindset to `WebTestClient` for Reactive.

## 1. Two Independent Questions

Suppose a revenue-reporting application uses OIDC to log in employees. After login, an employee with the `REPORT_READ` authority can read `GET /reports/{id}`; other users receive 403.

There are **two distinct things** to verify:

1. **Post-login authorization:** If `SecurityContext` contains an authenticated user with authority `REPORT_READ`, the endpoint allows access; without the authority, it denies access and business logic does not run.
2. **Login protocol:** Does the application build the right authorization request to the IdP? Does it check `state` and, for OIDC, verify `nonce`? Does it exchange `code` at the token endpoint, validate the ID Token (`iss`, `aud`, signature, timestamps, etc.), retrieve user info per configuration, and create the right `Authentication`/session?

A test can PASS on question 1 even when question 2 is broken. If `OidcUserService` is misconfigured, the redirect URI is wrong, or the ID Token validator accepts tokens from another issuer, tests using only `.with(oidcLogin())` can still pass because they bypass those steps.

```mermaid
flowchart TB
    A[Testing login and authorization] --> B{What needs to be proved?}
    B --> C[Behavior once Authentication exists]
    B --> D[Creating Authentication via OIDC/OAuth2]
    C --> E["MockMvc + oauth2Login()/oidcLogin()"]
    E --> F["HTTP authorization / @PreAuthorize / business logic"]
    D --> G["/oauth2/authorization/{registrationId}"]
    G --> H[IdP authorize + state]
    H --> I["/login/oauth2/code/{registrationId}"]
    I --> J[Token endpoint + ID Token validation]
    J --> K[Authority mapping + session]
    K --> F
```

Branch **C** deliberately pre-populates `Authentication`. Branch **D** tests that the application builds `Authentication` properly through the protocol. They can be tested separately and then combined in select integration cases.

## 2. Comparing Login-Mocking Tools

| Tool | Principal/Authentication in Test | What Can It Measure? | What Is Not Automatically Verified |
|---|---|---|---|
| `@WithMockUser` | Typically `UsernamePasswordAuthenticationToken` with a Spring Security principal | URL/method rules based on authorities, username | OAuth2/OIDC principal, code flow, token exchange, claim mapping |
| `.with(oauth2Login())` | Mock OAuth2 user and `OAuth2AuthenticationToken` | Endpoints needing an OAuth2 principal, post-OAuth2-login authorization | Redirect to IdP, `state`, callback, token/userinfo endpoint calls |
| `.with(oidcLogin())` | Mock OIDC user (`OidcUser`) and `OAuth2AuthenticationToken` | Endpoints using ID Token claims/OIDC principal, authorization rules | ID Token signature, `nonce`, `iss`/`aud` from IdP, token exchange, real login session |
| `.with(jwt())` | Mock `JwtAuthenticationToken` for Resource Server | API authorization given a JWT authentication | OIDC browser login or real signed-JWT verification |
| Authorization Code callback with mock IdP | Authentication created by the app's real filters/services | Redirect, code exchange, ID Token validation, and login integration | Does not automatically prove production IdP availability or real infra config |

**Do not equate** `oauth2Login()` (logging a user into the app) with `oauth2ResourceServer().jwt()` (authenticating bearer tokens for APIs). In OIDC, the **ID Token** proves the user's login session to the client; the **Access Token** is used to access resources under OAuth2 rules. They have different purposes, audiences, and verification procedures.

## 3. Sample Application: Report-Reading Permission After OIDC Login

We use Spring Boot Servlet with `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-oauth2-client`, `spring-boot-starter-test`, and `spring-security-test`.

### OAuth2 Client and HTTP Authorization Configuration

The example creates a test `ClientRegistration` so Spring Security has configuration data. The `idp.example.test` URLs are illustrative values, not a service called during post-processor tests.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.Customizer;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.registration.InMemoryClientRegistrationRepository;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.oidc.IdTokenClaimNames;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class WebSecurityConfig {

    @Bean
    ClientRegistrationRepository clientRegistrationRepository() {
        ClientRegistration demo = ClientRegistration.withRegistrationId("demo")
                .clientId("report-client")
                .clientSecret("test-secret")
                .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
                .redirectUri("{baseUrl}/login/oauth2/code/{registrationId}")
                .scope("openid", "profile")
                .authorizationUri("https://idp.example.test/authorize")
                .tokenUri("https://idp.example.test/token")
                .jwkSetUri("https://idp.example.test/jwks")
                .issuerUri("https://idp.example.test")
                .userInfoUri("https://idp.example.test/userinfo")
                .userNameAttributeName(IdTokenClaimNames.SUB)
                .clientName("Demo OIDC")
                .build();

        return new InMemoryClientRegistrationRepository(demo);
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/reports/**")
                        .hasAuthority("REPORT_READ")
                        .anyRequest().authenticated())
                .oauth2Login(Customizer.withDefaults())
                .build();
    }
}
```

In a real application, client ID, client secret, and endpoints should come from secure configuration or IdP discovery. To test **post-login authorization**, we do not need to call those endpoints because the user is mocked. When testing the **protocol**, replace them with a test IdP server's endpoints and keep the real filter chain under verification intact.

### Controller and Observable Business Logic

```java
import org.springframework.stereotype.Service;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@Service
class ReportService {
    public String read(String id) {
        return "Report " + id;
    }
}

@RestController
@RequestMapping("/reports")
class ReportController {
    private final ReportService reportService;

    ReportController(ReportService reportService) {
        this.reportService = reportService;
    }

    @GetMapping("/{id}")
    String read(@PathVariable String id) {
        return reportService.read(id);
    }
}
```

In this example, the `REPORT_READ` check sits at **HTTP authorization**. Therefore, we can mock `ReportService` to verify that the endpoint actually invokes business logic when permitted and **does not invoke** it when denied. If you move the check into `@PreAuthorize` on `ReportService`, keep the service Spring-managed for real and mock only downstream dependencies so you do not bypass the method-security proxy.

## 4. Testing Post-Login Authorization with MockMvc

The test class below uses `@SpringBootTest` and `@AutoConfigureMockMvc` to keep the real `SecurityFilterChain`. On Spring Framework 6.2+/Spring Boot 3.4+, `@MockitoBean` replaces the business dependency to observe interactions; on older versions, use the corresponding mock-bean mechanism.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oauth2Login;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ReportAuthorizationAfterLoginTest {
    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    ReportService reportService;

    @Test
    void oidcUserWithReportAuthority_canRead() throws Exception {
        when(reportService.read("q4")).thenReturn("ready");

        mockMvc.perform(get("/reports/q4")
                        .with(oidcLogin().authorities(
                                new SimpleGrantedAuthority("REPORT_READ"))))
                .andExpect(status().isOk())
                .andExpect(content().string("ready"));

        verify(reportService).read("q4");
    }

    @Test
    void oidcUserWithoutReportAuthority_isForbidden() throws Exception {
        mockMvc.perform(get("/reports/q4")
                        .with(oidcLogin().authorities(
                                new SimpleGrantedAuthority("ROLE_VIEWER"))))
                .andExpect(status().isForbidden());

        verifyNoInteractions(reportService);
    }

    @Test
    void oauth2UserWithReportAuthority_canRead() throws Exception {
        when(reportService.read("q4")).thenReturn("ready");

        mockMvc.perform(get("/reports/q4")
                        .with(oauth2Login().authorities(
                                new SimpleGrantedAuthority("REPORT_READ"))))
                .andExpect(status().isOk());

        verify(reportService).read("q4");
    }
}
```

These three tests check **authorization behavior once an Authentication exists**:

- OIDC user with `REPORT_READ`: 200 and calls `ReportService.read("q4")`.
- OIDC user without `REPORT_READ`: 403 and **does not** call the service.
- OAuth2 user with `REPORT_READ`: 200, even though the principal is `OAuth2User` instead of `OidcUser`.

`@WithMockUser(authorities = "REPORT_READ")` can also be used for pure URL authorization checks. However, if the controller uses `@AuthenticationPrincipal OidcUser`, reads ID Token claims, or needs `OAuth2AuthenticationToken` attributes, choose `oidcLogin()`/`oauth2Login()` to test with the exact principal type the controller expects.

### Unauthenticated Users

In a web application using `oauth2Login()`, an unauthenticated request may be redirected to the login page instead of always returning 401. Example checking browser behavior:

```java
import org.springframework.http.MediaType;

@Test
void anonymousBrowser_isRedirectedToLogin() throws Exception {
    mockMvc.perform(get("/reports/q4")
                    .accept(MediaType.TEXT_HTML))
            .andExpect(status().is3xxRedirection());

    verifyNoInteractions(reportService);
}
```

This is an **additional** case in the test class above. If the application configures an API authentication entry point returning 401, adjust the expectation accordingly. Do not assume "unauthenticated = 403"; 403 typically reflects an authenticated user lacking permissions, whereas unauthenticated behavior depends on the entry point.

## 5. Simulating OIDC Principals and Claims for the Right Purpose

`oidcLogin()` lets you build mock ID Token claims, which is useful when the application displays name, email, or identity data after login:

```java
mockMvc.perform(get("/account/profile")
                .with(oidcLogin()
                        .idToken(token -> token
                                .claim("sub", "employee-42")
                                .claim("email", "learner@example.test")
                                .claim("name", "Lan"))
                        .authorities(
                                new SimpleGrantedAuthority("REPORT_READ"))))
        .andExpect(status().isOk());
```

This example applies only if the application has `/account/profile` and that endpoint accepts an OIDC principal. It does **not** verify that the `email` claim genuinely came from an IdP, does not verify the ID Token signature, and does not prove `email_verified` is valid.

Similarly, `oauth2Login().attributes(...)` can simulate OAuth2 User attributes:

```java
mockMvc.perform(get("/account/profile")
                .with(oauth2Login()
                        .attributes(attrs -> {
                            attrs.put("id", "employee-42");
                            attrs.put("name", "Lan");
                        })))
        .andExpect(status().isOk());
```

When a controller uses custom attributes, ensure the principal name attribute configuration on `ClientRegistration` or `OAuth2UserService` matches the fixture. Do not assume every provider treats `sub` and `id` equivalently.

> A single `.with(oidcLogin())` call does **not** simulate a browser sending a request to an IdP, receiving cookies, passing through the callback, and saving the `SecurityContext` in an HTTP session. It supplies the `SecurityContext` needed **for the request under test**.

## 6. Authority Mapping Trap: Tests Turning Green Because `REPORT_READ` Was Self-Granted

Many applications do not receive `REPORT_READ` directly from the IdP. They receive groups/roles—for instance, an ID Token containing `groups: ["report-readers"]`—which a `GrantedAuthoritiesMapper` or `OidcUserService` then maps to `REPORT_READ`.

The following test **does not verify real mapping**:

```java
mockMvc.perform(get("/reports/q4")
                .with(oidcLogin()
                        .idToken(token ->
                                token.claim("groups", java.util.List.of(
                                        "report-readers")))
                        .authorities(
                                new SimpleGrantedAuthority("REPORT_READ"))))
        .andExpect(status().isOk());
```

Because the test **pre-grants** `REPORT_READ`, it can still PASS even if the production `GrantedAuthoritiesMapper` mistakenly reads the `roles` claim instead of `groups`. Likewise, calling `oidcLogin().idToken(token -> token.claim("groups", ...))` without explicitly setting authorities **does not guarantee** the mapper configured in `oauth2Login()` is invoked. The post-processor constructs a mock `Authentication` without going through the login success pipeline.

To verify mapping, test the mapper bean directly and add at least one integration test going through a real callback.

Example mapper from OIDC groups to authorities:

```java
import java.util.HashSet;
import java.util.Set;
import org.springframework.context.annotation.Bean;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.authority.mapping.GrantedAuthoritiesMapper;
import org.springframework.security.oauth2.core.oidc.user.OidcUserAuthority;

@Bean
GrantedAuthoritiesMapper oidcAuthoritiesMapper() {
    return input -> {
        Set<GrantedAuthority> mapped = new HashSet<>(input);

        for (GrantedAuthority authority : input) {
            if (authority instanceof OidcUserAuthority oidc) {
                var groups =
                        oidc.getIdToken().getClaimAsStringList("groups");
                if (groups != null && groups.contains("report-readers")) {
                    mapped.add(
                            new SimpleGrantedAuthority("REPORT_READ"));
                }
            }
        }
        return mapped;
    };
}
```

In real OAuth2 Login configuration, the mapper must be **wired into** `userInfoEndpoint`:

```java
// In SecurityFilterChain; inject the oidcAuthoritiesMapper bean into the method.
.oauth2Login(oauth2 -> oauth2
        .userInfoEndpoint(userInfo -> userInfo
                .userAuthoritiesMapper(oidcAuthoritiesMapper)))
```

This snippet **replaces** `.oauth2Login(Customizer.withDefaults())` from the earlier configuration—do not write two `oauth2Login` blocks side by side. `GrantedAuthoritiesMapper` runs during `Authentication` creation in real login; `oidcLogin()` still does not automatically pass through this bean.

A mapper unit test can construct an `OidcIdToken` and assert the resulting authorities:

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import org.springframework.security.oauth2.core.oidc.OidcIdToken;
import org.springframework.security.oauth2.core.oidc.user.OidcUserAuthority;

@Test
void oidcGroup_isMappedToReportAuthority() {
    Instant now = Instant.now();
    OidcIdToken idToken = new OidcIdToken(
            "fixture-id-token",
            now,
            now.plusSeconds(300),
            Map.of(
                    "sub", "employee-42",
                    "groups", List.of("report-readers"),
                    "iss", "https://idp.example.test",
                    "aud", List.of("report-client")));

    var mapped = oidcAuthoritiesMapper.mapAuthorities(
            List.of(new OidcUserAuthority(idToken)));

    assertThat(mapped)
            .extracting(GrantedAuthority::getAuthority)
            .contains("REPORT_READ");
}
```

In the example, `oidcAuthoritiesMapper` is a bean injected into the test and `assertThat` is AssertJ. For negative cases, supply empty `groups` or `["other-group"]` and assert `REPORT_READ` is absent. Unit tests verify **mapper logic**; integration tests verify **wiring the mapper into login**.

## 7. Testing the Login Protocol: What Must Pass Through Real Filters

To test Authorization Code/OIDC, do not call `.with(oauth2Login())` or `.with(oidcLogin())` when measuring the protocol path itself. Instead, send requests to the endpoints configured by Spring Security and stand up a **test IdP server** at the authorization/token/JWKS/userinfo URIs.

### Step 1: Initiate the Authorization Code Flow

The browser calls:

```http
GET /oauth2/authorization/demo HTTP/1.1
Host: localhost:8080
```

`OAuth2AuthorizationRequestRedirectFilter` creates the authorization request, stores state per configuration (usually in the session), and returns a 302 redirect to the IdP's authorization endpoint. The redirect URL typically includes `client_id`, `response_type=code`, `redirect_uri`, `scope`, and `state`; plus `nonce` in OIDC and PKCE parameters if PKCE is configured on the client.

In the test, verify:

- The redirect points to the test IdP server's right host/path along with `client_id`, `redirect_uri`, and `scope`.
- `state` is non-empty and bound to the saved authorization request; never compare against a hardcoded string.
- `nonce`/PKCE parameters are checked **according to the configuration and flow** in use. Do not assume every OAuth2 client uses an OIDC nonce or every version handles PKCE identically.
- Preserve the session/cookie needed so the callback can match state.

A `MockMvc` skeleton:

```java
MvcResult start = mockMvc.perform(
                get("/oauth2/authorization/demo"))
        .andExpect(status().is3xxRedirection())
        .andReturn();

String location = start.getResponse().getRedirectedUrl();
MockHttpSession session =
        (MockHttpSession) start.getRequest().getSession(false);

assertThat(location).startsWith(
        "https://idp.example.test/authorize");
assertThat(location).contains("state=");
assertThat(session).isNotNull();
```

This is an **illustrative skeleton** needing the corresponding JUnit/MockMvc/AssertJ imports. When validating the URL strictly, parse the query into parameters (especially `state`/`nonce`) rather than using `contains` alone; this avoids false substring matches.

### Step 2: Simulate the Authorization Code Callback

After the user authenticates at the IdP, the browser returns:

```http
GET /login/oauth2/code/demo?code=fixture-code&state=<saved-state> HTTP/1.1
Cookie: JSESSIONID=<initial-session>
```

`OAuth2LoginAuthenticationFilter` and the OAuth2 client components handle the code. The test server can use WireMock or MockWebServer to return a token endpoint response containing an Access Token and, for OIDC, an ID Token **signed with the fixture's private key**. The JWKS endpoint must publish the corresponding public key, and the token must carry claims valid for the client configuration.

The test must preserve **the same session** from step 1 to step 2. Never construct an `OAuth2AuthenticationToken` manually during the callback step; doing so skips the very things under verification.

### Step 3: Verify the ID Token and Principal/Session

In OIDC, key conditions worth verifying include:

| Condition | Expectation |
|---|---|
| `state` tampered with or mismatches session | Callback fails; no valid login session is established. |
| ID Token has bad signature or `kid` lacks a trusted public key | Login fails. |
| `iss` differs from configured issuer | Login fails. |
| `aud` does not contain a valid client ID or audience checks fail | Login fails. |
| ID Token expired | Login fails. |
| `nonce` mismatches authorization request when nonce is required | Login fails. |
| Code/token endpoint rejects or times out | No authenticated session created; error handled per config. |
| Valid ID Token, valid group mapping | `OidcUser` and expected authorities exist; subsequent requests are authorized accurately. |

If a UserInfo endpoint is present, verify the call path and claim/subject handling per OIDC rules. Do not assume every OIDC client calls UserInfo on every login.

### Step 4: Verify the Post-Callback Session

After a successful callback, use the resulting session/cookie to send a new request to `/reports/q4` **without `.with(oidcLogin())`**. Ensure the request uses the `Authentication` created by the previous flow, and that `REPORT_READ` is present/absent as issued by the IdP. This is what connects and verifies **protocol login → authority mapping → post-login authorization**.

If a test only calls the callback endpoint without sending a follow-up request, it can miss `SecurityContext`/session persistence bugs or mapping bugs that surface after login. Conversely, if the test attaches `oidcLogin()` to the follow-up request, it does not prove a real session was established.

## 8. Building Two Unit/Slice Layers and One Integration Layer

An effective strategy separates responsibilities:

| Test Layer | Goal | Prepared Data | Key Assertions |
|---|---|---|---|
| A. Post-login authorization | HTTP / `@PreAuthorize` rules are right | `oauth2Login()`/`oidcLogin()` or `@WithMockUser` with explicit authorities | 200/403; business logic runs/does not run; principal/claims if endpoints read them. |
| B. Claim-to-authority logic | Group/role rules map accurately | Mock `OidcIdToken`/`OAuth2UserAuthority` inputs; invoke real mapper/service | Exact authorities; no extra permissions granted when claims are missing. |
| C. Login protocol and wiring | Authorization Code/OIDC creates the right Authentication | HTTP mock IdP, really signed token/JWKS, session, and callback | Redirect, state, nonce, token exchange, validator, mapping, session, and post-login request. |

Layer A tests are fast and ideal for many authorization variations. Layer B pinpoints mapping bugs cleanly. Layer C is heavier and should focus on high-value security cases: happy path, bad state, invalid ID Token, token endpoint errors, bad mapping, or session persistence failures.

### Clarifying Equivalence Levels

**Passing A** does not imply **passing B/C**. **Passing B** does not prove the mapper is wired into the flow. **Passing C** shows one login path works in the test environment, without guaranteeing the production provider is always available or that every browser, cookie, reverse proxy, and TLS/cross-site behavior matches the test environment.

For Web Applications with real cookies and redirects, you can supplement with end-to-end browser tests covering SameSite, Secure, session fixation, and logout. That is an additional layer, not a requirement that every MockMvc permission check launch a browser.

## 9. Mistakes That Cause False-Green Tests

1. **Using `oidcLogin()` and concluding the login protocol is secure:** The post-processor pre-creates `Authentication` and therefore does not measure `state`, `nonce`, token exchange, or ID Token signature.
2. **Self-granting `REPORT_READ` and concluding group mapping works:** The test bypasses the production mapper. Test the mapper directly and include a real callback case.
3. **Using `@WithMockUser` for a controller expecting `OidcUser`:** The principal type differs from production, causing the test to exercise the wrong code path or fail with `ClassCastException`.
4. **Using `jwt()` instead of `oidcLogin()`:** That is a Resource Server scenario, not browser login via Authorization Code/OIDC.
5. **Assuming 401/302/403 are always interchangeable:** Unauthenticated users may be redirected to login; missing permissions after login typically return 403. Entry points and `Accept` headers change the outcome.
6. **Testing callbacks with a fresh session:** `state` can no longer be matched; if the code still succeeds, investigate a security flaw or how the repository was replaced in tests.
7. **Not testing denial branches:** Testing only happy paths misses bugs where every user is granted excessive permissions.
8. **Mocking the bean protected by `@PreAuthorize`:** Doing so bypasses the interceptor; when testing method security, keep the real bean and mock side-effecting dependencies.
9. **Checking an ID Token merely by parsing JSON:** A JWT payload can be read without verifying signature, issuer, audience, or expiry; use a real validator in protocol tests.
10. **Forgetting CSRF on state-changing requests:** When testing post-login `POST`/`PUT`/`DELETE` endpoints, include `.with(csrf())` per configuration. Otherwise, a CSRF 403 can mask authorization bugs.
11. **Confusing successful login with access to every API:** Authentication only establishes identity; authorization must still check authorities/scopes per resource.

## 10. Reactive and WebTestClient

With Spring WebFlux, `WebTestClient` provides corresponding test configurers to build an authenticated OAuth2/OIDC user, such as `SecurityMockServerConfigurers.mockOAuth2Login()` and `mockOidcLogin()`. Example testing post-login authorization:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOidcLogin;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

webTestClient
        .mutateWith(mockOidcLogin()
                .authorities(new SimpleGrantedAuthority("REPORT_READ")))
        .get()
        .uri("/reports/q4")
        .exchange()
        .expectStatus().isOk();
```

Like Servlet's `oidcLogin()`, `mockOidcLogin()` tests requests with a **mocked** OIDC user; it does not automatically test authorization redirects, code exchange, ID Token signatures, or real login sessions. When the goal is testing the WebFlux protocol, send requests through the Reactive OAuth2 Login flow with a test IdP server and preserve `WebSession` properly. Do not use Servlet MockMvc results to infer how Reactive `WebSession` behaves.

## 11. Checklist for Choosing the Right Test Type

- [ ] Clearly state whether the goal is **post-login authorization**, **authority mapping**, or **login protocol**, along with matching assertions.
- [ ] Authorization tests use the right `OAuth2User`/`OidcUser` principal when the application expects that type; verify both 200 and 403 alongside business side effects.
- [ ] When testing group/claim mapping, do not directly grant the output authority as if the mapper had run.
- [ ] When testing the protocol, requests pass through `/oauth2/authorization/{registrationId}` and `/login/oauth2/code/{registrationId}` with a test IdP server.
- [ ] Callbacks reuse the same session; tests verify `state` and `nonce` per flow, token exchange, ID Token signature/claims, and error responses.
- [ ] After a successful callback, use the created session to send a new request **without** `oidcLogin()`; verify principal and authorization.
- [ ] Distinguish OAuth2/OIDC browser login from Resource Server bearer JWT authentication.
- [ ] For HTTP mutations, account for CSRF and identify which layer produces 401/302/403.

**Key takeaway:** `oauth2Login()` and `oidcLogin()` are excellent tools for testing a system **after a user has logged in**. To prove the **login protocol** operates correctly and securely, tests must exercise redirects, callbacks, the token endpoint, validators, authority mapping, and session establishment through Spring Security's real components.
