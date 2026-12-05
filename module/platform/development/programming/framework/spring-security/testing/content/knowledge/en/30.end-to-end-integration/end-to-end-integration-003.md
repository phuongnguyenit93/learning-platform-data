# Logging In, Receiving a Session or Token, and Accessing Resources

A test that merely calls `GET /api/me` with `@WithMockUser` or `with(jwt())` and receives HTTP 200 proves **authorization with an already-mocked identity**. It does not prove that the application can accept credentials, authenticate a user, return a session or token to the client, and use that authentication proof on the **next request**.

That is the goal of the **End-to-End Integration** chapter in the `SPRING_SECURITY_TESTING` module: chaining multiple requests into an **authentication and resource-access journey**. On Servlet applications, we can use `MockMvc` to run the filter chain and controller in memory, or `WebTestClient.bindToServer()` to send HTTP over the network. For WebFlux applications, `WebTestClient` is also the central tool, though mock-server and live-server modes must be distinguished.

This lesson focuses on two common forms of login proof:

- **Session cookie:** The client sends username/password to the login endpoint; the server authenticates, stores the context in a session, and issues a cookie. Subsequent requests send the cookie back to access protected resources.
- **Bearer access token:** The client obtains a token via the appropriate issuance mechanism; on subsequent requests, the client sends `Authorization: Bearer ...`. The resource server verifies or introspects the token before making authorization decisions.

Both **success behavior** and **cases that must be rejected** need to be tested: unauthenticated access, wrong credentials, missing CSRF, invalid cookies, invalid/expired tokens, authenticated users lacking authority, and logout/revocation.

> **Key point:** An integration journey must never assume the second request is authenticated simply because the first request returned 200 or 302. You must prove that **the cookie or token was extracted from the appropriate response, sent back in a new request, and accepted by the filter chain**.

## 1. Define How Far "End-to-End" Goes Before Writing Tests

The term "end-to-end" is used for many scopes. Explicitly state the **execution boundary** in test names and descriptions.

| Test layer | How it executes | Components tested | What is not proven |
| --- | --- | --- | --- |
| Helper-based authorization test | `MockMvc.with(user())`, `with(jwt())`, or `WebTestClient.mutateWith(mockUser())` | Controller, method security, URL rules with a mock principal | Credentials, session issuance, token validation |
| In-memory Servlet integration | `@SpringBootTest + @AutoConfigureMockMvc` | Spring MVC, Servlet filters, authentication provider, session logic | Socket connection, TLS, reverse proxy, browser cookie policy |
| In-memory WebFlux integration | `bindToApplicationContext(...).apply(springSecurity())` | WebFilter chain, handlers, and Reactive security | Real HTTP connection |
| Live HTTP integration | `@SpringBootTest(RANDOM_PORT)` + `bindToServer()` | Running server, HTTP headers, cookies, filters, controllers | Production infrastructure excluded from the test environment |
| Browser/IdP end-to-end | Browser automation + test IdP or staging environment | Redirects, cookies, OAuth2/OIDC callbacks, frontend, and inline infrastructure | Production policies if using a different environment |

A `MockMvc` test running the full filter chain is a **valid integration test**, even without TCP. However, you should not claim "tested cookies through browser and TLS" if you only called `.session(mockSession)`. Conversely, an HTTP test connecting to an embedded server does not automatically verify a real browser's `SameSite` behavior, because the test client can explicitly send any cookie.

### 1.1. Defining proof of success

For **sessions**, the causal chain requires:

1. Start unauthenticated → the protected resource rejects or redirects to login.
2. Fetch CSRF token and initial session if required by the server.
3. Submit valid credentials to the login endpoint.
4. Receive a success result and corresponding session/cookie.
5. Send a **new request** with the issued session/cookie → read the protected resource as the right user.
6. That same user accesses an over-privileged resource → rejected.
7. After logout, the old session is no longer treated as logged in.

For **tokens**, the causal chain requires:

1. Submit credentials or complete the token-issuance flow by design.
2. Receive the token from the response, rather than injecting authentication directly into the request.
3. Send `Authorization: Bearer <token>` on a new request.
4. The resource server verifies the token and builds the principal/authorities.
5. Missing/invalid/tampered/expired token → rejected; valid token lacking scope → rejected for insufficient authority.

The causal relationship between requests is the core focus, not merely counting HTTP 200 assertions.

## 2. Two Different Authentication Journeys

### 2.1. Form login and session

```mermaid
sequenceDiagram
    participant C as Client / Browser
    participant F as Spring Security filters
    participant M as AuthenticationManager
    participant S as HttpSession / SecurityContext
    participant A as Controller
    C->>F: GET /api/me (no cookie)
    F-->>C: 302 /login (or 401 per entry point)
    C->>F: GET /csrf
    F->>S: Create session and CSRF token (when needed)
    F-->>C: CSRF token + Set-Cookie session
    C->>F: POST /login + credentials + CSRF + session cookie
    F->>M: authenticate(username, password)
    M-->>F: Authenticated principal
    F->>S: Save SecurityContext, handle session fixation
    F-->>C: Success redirect + Set-Cookie if ID changed
    C->>F: GET /api/me + post-login session cookie
    F->>S: Load SecurityContext
    F->>A: Request as Alice
    A-->>C: 200 {"name":"alice"}
```

Here, the cookie typically only carries a **session identifier**; the authentication lives in the server-side session or configured session store. A cookie is neither a password nor a direct copy of `Authentication`.

### 2.2. Issuing and using a Bearer token

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant I as Token issuer / login endpoint
    participant R as Resource Server
    participant D as JwtDecoder / Introspector
    participant A as API Controller
    C->>I: Send credentials or OAuth2 authorization flow
    I->>I: Authenticate and determine claims/scope
    I-->>C: access_token + token_type=Bearer
    C->>R: GET /api/me, Authorization: Bearer token
    R->>D: Verify JWT or introspect opaque token
    D-->>R: Valid principal and authorities
    R->>A: Authenticated request
    A-->>C: 200 {"name":"alice"}
    C->>R: GET /api/admin with token missing scope
    R-->>C: 403 Forbidden
```

With Bearer tokens, **the second request does not need a login session** if the API is configured as stateless. What matters is that the token is **re-verified at the resource server**. Using only `with(jwt())` or `mockJwt()` intentionally bypasses the decoder step.

## 3. Servlet Sample App Demonstrating Session-Based Form Login

This section is an **independent** Spring Boot Servlet application. The JWT section later is a separate demo app to avoid mixing session/form login configuration with a stateless Bearer resource server inside a single `SecurityFilterChain`.

With Spring Boot 3.x/Spring Security 6.x, basic dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'

    // Only needed for live HTTP tests using WebTestClient on an MVC app:
    testImplementation 'org.springframework.boot:spring-boot-starter-webflux'
}
```

When both `spring-boot-starter-web` and WebFlux are present, Spring Boot typically chooses MVC unless another web application type is specified. If you need to ensure a test uses Servlet, check the project configuration rather than inferring it solely from the presence of `WebTestClient`.

### 3.1. Security configuration and user fixtures

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SessionDemoSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/csrf", "/app/home")
                    .permitAll()
                .requestMatchers("/api/admin").hasRole("ADMIN")
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll()
            )
            .formLogin(form ->
                form.defaultSuccessUrl("/app/home", true))
            .logout(Customizer.withDefaults())
            .build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService users(PasswordEncoder encoder) {
        return new InMemoryUserDetailsManager(
            User.withUsername("alice")
                .password(encoder.encode("correct"))
                .roles("USER")
                .build(),
            User.withUsername("admin")
                .password(encoder.encode("admin-correct"))
                .roles("USER", "ADMIN")
                .build()
        );
    }
}
```

Passwords in the example are fixtures only. The configuration preserves **default CSRF protection** for form login. `/api/admin` requires role `ADMIN`, while `/api/me` requires authentication. An authenticated Alice must still receive 403 when accessing `/api/admin`.

Do not disable CSRF application-wide just for convenience in form login tests. The browser client must send the CSRF token and cookie belonging to the **same session** if the repository binds the token to the session.

### 3.2. Controller verifying identity and providing a CSRF token for tests

```java
import java.util.Map;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SessionDemoController {

    @GetMapping("/app/home")
    String home() {
        return "ready";
    }

    @GetMapping("/api/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("name", authentication.getName());
    }

    @GetMapping("/api/admin")
    String admin() {
        return "admin-only";
    }

    // Only used as a fixture for the HTTP login example in the test environment.
    @GetMapping("/csrf")
    Map<String, String> csrf(HttpServletRequest request) {
        CsrfToken token = (CsrfToken) request.getAttribute(
            CsrfToken.class.getName());

        return Map.of(
            "parameterName", token.getParameterName(),
            "token", token.getToken()
        );
    }
}
```

Notable point in `/csrf`: reading `token.getToken()` forces realization of the token when the application uses deferred CSRF tokens. In Spring Security 6, the value returned to the client may be a masked token per `CsrfTokenRequestHandler`; the browser can submit it via the **form parameter** provided by the token. Do not compare that string directly against the raw token stored in the session.

The `/csrf` endpoint here is a **pedagogical fixture**. In a real application, issuing CSRF tokens to an SPA or HTML page must follow the frontend contract, response caching rules, and cookie/request handler configuration. Never expose access tokens or session IDs in JSON responses.

## 4. MockMvc: Real Login Through Filters Then Reusing HttpSession

First, verify the Servlet journey without opening a network port. Use `MockMvc` with **Spring Security filters enabled**.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.response
    .SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.redirectedUrlPattern;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class FormLoginSessionJourneyTest {

    @Autowired
    MockMvc mvc;

    @Test
    void loginCreatesSessionForFollowingProtectedRequests()
            throws Exception {

        // 1. No logged-in session: redirected to login.
        mvc.perform(get("/api/me"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrlPattern("**/login"));

        // 2. Send HTTP POST login through the actual security filters.
        MvcResult login = mvc.perform(post("/login")
                .with(csrf())
                .param("username", "alice")
                .param("password", "correct"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/app/home"))
            .andExpect(authenticated().withUsername("alice"))
            .andReturn();

        // 3. Retrieve the session created/updated by the login process.
        MockHttpSession session =
            (MockHttpSession) login.getRequest().getSession(false);
        assertThat(session).isNotNull();

        // 4. New request WITHOUT with(user()).
        mvc.perform(get("/api/me").session(session))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.name").value("alice"));

        // 5. Alice is authenticated but lacks ROLE_ADMIN.
        mvc.perform(get("/api/admin").session(session))
            .andExpect(status().isForbidden());
    }
}
```

**Why is this a good integration test?** POST `/login` runs through `UsernamePasswordAuthenticationFilter`, `AuthenticationManager`, `UserDetailsService`, and `PasswordEncoder`, then saves authentication according to session configuration. The subsequent GET request uses the **session obtained from login**, without `@WithMockUser` attached.

**Why is it not yet a browser test?** `.with(csrf())` is a Spring Security Test helper injecting a valid CSRF token at the MockMvc request level. It does not prove a browser fetched the CSRF token from HTML/an endpoint and sent cookies over the network. Similarly, `.session(session)` supplies the mock session directly, without proving a `Cookie` header crossed a socket.

You could use `formLogin()` from Spring Security Test to write the POST login concisely, but when the goal is an end-to-end flow, writing explicit requests and carrying the session helps readers see the relationship between steps.

### 4.1. Failure cases must not be skipped

Add to the same test class:

```java
@Test
void incorrectPasswordCannotCreateLoggedInSession()
        throws Exception {
    mvc.perform(post("/login")
            .with(csrf())
            .param("username", "alice")
            .param("password", "wrong"))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrl("/login?error"));

    // Must not inherit authentication from the failed request.
    mvc.perform(get("/api/me"))
        .andExpect(status().is3xxRedirection());
}

@Test
void loginPostWithoutCsrfIsForbidden() throws Exception {
    mvc.perform(post("/login")
            .param("username", "alice")
            .param("password", "correct"))
        .andExpect(status().isForbidden());
}

@Test
void adminSessionCanReadAdminResource() throws Exception {
    MvcResult login = mvc.perform(post("/login")
            .with(csrf())
            .param("username", "admin")
            .param("password", "admin-correct"))
        .andExpect(redirectedUrl("/app/home"))
        .andReturn();

    MockHttpSession session =
        (MockHttpSession) login.getRequest().getSession(false);

    mvc.perform(get("/api/admin").session(session))
        .andExpect(status().isOk())
        .andExpect(content().string("admin-only"));
}
```

Three distinct situations: wrong password causes **authentication failure** (default form login typically redirects to `/login?error`); missing CSRF typically returns **403 before processing credentials**; valid admin has sufficient authority. Do not rely on the same 302 assertion to conclude success/failure, since both branches of form login can return redirects.

### 4.2. Logout and preventing session reuse

Spring Security form login provides POST `/logout` by default when CSRF is enabled. After a successful logout, the SecurityContext must be cleared and the session is typically invalidated by the default `LogoutConfigurer`/handlers.

```java
@Test
void logoutInvalidatesAuthenticatedSession() throws Exception {
    MvcResult login = mvc.perform(post("/login")
            .with(csrf())
            .param("username", "alice")
            .param("password", "correct"))
        .andReturn();

    MockHttpSession session =
        (MockHttpSession) login.getRequest().getSession(false);

    mvc.perform(post("/logout")
            .session(session)
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrl("/login?logout"));

    assertThat(session.isInvalid()).isTrue();

    mvc.perform(get("/api/me"))
        .andExpect(status().is3xxRedirection());
}
```

If the application uses a different logout URL/handler, adjust assertions to match that contract. Once a mock session has been invalidated, you don't necessarily pass the invalid session object back into a MockMvc request: inspect its invalidated state or use a live HTTP test sending the **old cookie** to the server and verifying it no longer authenticates.

## 5. Live HTTP WebTestClient: Actually Receiving and Resending JSESSIONID

To verify **headers/cookies over the network**, you need a real server on a port and an HTTP client connecting to that port. With the MVC app in section 3, you can use `WebTestClient.bindToServer()` thanks to the WebFlux test dependency.

### 5.1. Setting up the connection to the random port

```java
import java.time.Duration;

import org.junit.jupiter.api.BeforeEach;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class FormLoginLiveHttpJourneyTest {

    @LocalServerPort
    int port;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .responseTimeout(Duration.ofSeconds(5))
            .build();
    }
}
```

Now test requests travel from the HTTP client through the embedded server into Spring Security's Servlet filters, instead of simulating MVC requests in memory. `localhost` and HTTP are sufficient for a local fixture; TLS, reverse proxies, load balancers, and browser cookie policies are not yet tested.

### 5.2. A full journey with CSRF and session fixation

Below is a test method placed inside the class above. By default, Spring Security may **rotate the session ID on successful login** to mitigate session fixation risks. Therefore, prefer the new cookie if the login response re-issues one.

```java
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.EntityExchangeResult;
import org.springframework.web.reactive.function.BodyInserters;

import static org.assertj.core.api.Assertions.assertThat;

@Test
void clientLogsInThenReusesServerSessionCookie() {
    // 1. Before logging in, /api/me is not permitted.
    client.get()
        .uri("/api/me")
        .exchange()
        .expectStatus().is3xxRedirection();

    // 2. HTTP GET to obtain real CSRF token + session cookie.
    EntityExchangeResult<Map> csrfResponse = client.get()
        .uri("/csrf")
        .exchange()
        .expectStatus().isOk()
        .expectBody(Map.class)
        .returnResult();

    Map<?, ?> csrf = csrfResponse.getResponseBody();
    assertThat(csrf).isNotNull();

    String csrfParam = (String) csrf.get("parameterName");
    String csrfValue = (String) csrf.get("token");

    assertThat(csrfParam).isNotBlank();
    assertThat(csrfValue).isNotBlank();

    ResponseCookie initialSession =
        csrfResponse.getResponseCookies().getFirst("JSESSIONID");
    assertThat(initialSession).isNotNull();

    // 3. HTTP POST login with matching cookie/session and CSRF form param.
    EntityExchangeResult<byte[]> loggedIn = client.post()
        .uri("/login")
        .cookie(initialSession.getName(), initialSession.getValue())
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .body(BodyInserters.fromFormData("username", "alice")
            .with("password", "correct")
            .with(csrfParam, csrfValue))
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectHeader().valueEquals("Location", "/app/home")
        .expectBody()
        .returnResult();

    // 4. Prefer the renewed session issued by the server after login.
    ResponseCookie renewedSession =
        loggedIn.getResponseCookies().getFirst("JSESSIONID");

    ResponseCookie activeSession =
        renewedSession != null ? renewedSession : initialSession;

    // 5. New request: send cookie only, WITHOUT attaching a mock principal.
    client.get()
        .uri("/api/me")
        .cookie(activeSession.getName(), activeSession.getValue())
        .accept(MediaType.APPLICATION_JSON)
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.name").isEqualTo("alice");

    // 6. With Alice's session, ROLE_ADMIN is still missing.
    client.get()
        .uri("/api/admin")
        .cookie(activeSession.getName(), activeSession.getValue())
        .exchange()
        .expectStatus().isForbidden();

    // 7. Without the cookie, the request becomes anonymous again.
    client.get()
        .uri("/api/me")
        .exchange()
        .expectStatus().is3xxRedirection();
}
```

**What is verified:**

- The server returned `Set-Cookie` containing an appropriate session identifier.
- The HTTP client sent `Cookie: JSESSIONID=...` to the server on subsequent requests.
- The CSRF token issued by the prior request was submitted with the **same session** during login.
- The server stored/restored Alice's authentication and enforced role-based access control.
- A request without the cookie does not automatically gain access.

**What is not verified:** Browser enforcement of `SameSite`, `Secure`, `HttpOnly`, Domain/Path cookie scoping, or cross-origin redirects. `WebTestClient.cookie(...)` explicitly sends cookies, even when a real browser might withhold them due to policy. Proving browser behavior requires browser automation against the corresponding scheme/origin.

### 5.3. Live HTTP test for logout

For logout, you need a valid CSRF token for the **post-login session**. In some Spring Security configurations, the CSRF token is rotated/cleared after successful authentication. Therefore, never unconditionally reuse the pre-login token.

A proper scenario is:

1. Log in and retain `activeSession` from the login response.
2. Call `GET /csrf` with the `activeSession` cookie to obtain the token valid for the current session.
3. Send `POST /logout` with the same session cookie and the new CSRF token.
4. Assert the redirect/logout response per the application's contract.
5. Send `GET /api/me` using the **old session cookie** and confirm it is no longer authenticated (typically redirects to login).

Step 5 is especially important: it proves **session invalidation takes effect when the client reuses the old cookie**, rather than merely proving the controller/logout handler returned an HTTP 302.

### 5.4. Variations to adjust per application

- In Servlet sessions, the default cookie is typically `JSESSIONID`; in WebFlux/WebSession, it is typically `SESSION`. Cookie names can be customized.
- Post-login cookies may or may not be re-issued depending on the session fixation strategy and HTTP session state; only adopt a new cookie **if the server returns one**.
- `XorCsrfTokenRequestAttributeHandler` and custom CSRF repositories determine how tokens are sent/read. With masked tokens as in the example, use the form parameter returned by the server. If an SPA uses a CSRF cookie + header, follow that exact contract.
- If the application uses Redis/distributed sessions, live integration tests must configure the matching session store. In-JVM mock sessions do not test Redis replication or TTL.
- Do not log full `JSESSIONID` values or credentials. Avoid printing raw headers in CI failure reports.

## 6. Bearer Token Journey: Obtain a Token Then Use It in a New Request

Session login and Bearer tokens are **two different mechanisms**. With a JWT Resource Server, you should not try to establish a logged-in session and assume a token would be accepted too. Tests must prove the resource server genuinely decodes/validates tokens.

This section introduces a **separate demo application** with a `POST /auth/token` endpoint accepting username/password, authenticating via `AuthenticationManager`, and issuing a JWT signed with a test key. This is a *pedagogical fixture* demonstrating the **credentials → token response → Bearer HTTP header → protected resource** journey.

> The custom `/auth/token` endpoint in this example **is not a full OAuth2 Authorization Server** and does not replace standard mechanisms like Authorization Code + PKCE, client authentication, refresh tokens, consent, revocation, or OIDC. In real systems, use an appropriate Authorization Server; tests will obtain access tokens via that system's real protocol.

### 6.1. Additional dependencies for JWT

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
    implementation 'org.springframework.security:spring-security-oauth2-jose'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

The code below uses `NimbusJwtEncoder`/`NimbusJwtDecoder` and an RSA key **generated solely inside the demo fixture**. Do not generate a fresh key on every startup in a real system if tokens must remain verifiable across instances/restarts; production requires proper key management, `kid`, rotation, and trust configuration.

### 6.2. Stateless JWT Resource Server configuration

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.NoSuchAlgorithmException;
import java.security.interfaces.RSAPublicKey;
import java.security.interfaces.RSAPrivateKey;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.authentication.dao.DaoAuthenticationProvider;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class JwtDemoSecurityConfig {

    static final String ISSUER =
        "https://issuer.example.test";

    @Bean
    SecurityFilterChain jwtApi(HttpSecurity http)
            throws Exception {
        return http
            .csrf(csrf -> csrf.disable()) // Stateless fixture, no cookie auth
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/auth/token")
                    .permitAll()
                .requestMatchers("/api/admin")
                    .hasAuthority("SCOPE_admin")
                .requestMatchers("/api/**")
                    .hasAuthority("SCOPE_profile")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService users(PasswordEncoder encoder) {
        return new InMemoryUserDetailsManager(
            User.withUsername("alice")
                .password(encoder.encode("correct"))
                .roles("USER")
                .build()
        );
    }

    @Bean
    AuthenticationManager authenticationManager(
            UserDetailsService users,
            PasswordEncoder encoder) {

        DaoAuthenticationProvider provider =
            new DaoAuthenticationProvider();
        provider.setUserDetailsService(users);
        provider.setPasswordEncoder(encoder);

        return new ProviderManager(provider);
    }

    @Bean
    KeyPair testKeyPair() throws NoSuchAlgorithmException {
        KeyPairGenerator generator =
            KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        return generator.generateKeyPair();
    }

    @Bean
    JwtEncoder jwtEncoder(KeyPair testKeyPair) {
        RSAKey jwk = new RSAKey.Builder(
                (RSAPublicKey) testKeyPair.getPublic())
            .privateKey((RSAPrivateKey) testKeyPair.getPrivate())
            .keyID("test-key")
            .build();

        return new NimbusJwtEncoder(
            new ImmutableJWKSet<>(new JWKSet(jwk))
        );
    }

    @Bean
    JwtDecoder jwtDecoder(KeyPair testKeyPair) {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withPublicKey(
                (RSAPublicKey) testKeyPair.getPublic())
            .build();

        decoder.setJwtValidator(
            JwtValidators.createDefaultWithIssuer(ISSUER)
        );

        return decoder;
    }
}
```

**Security boundary of the example:** Disabling CSRF here applies only to **stateless APIs that do not use cookies for authentication**. This is not guidance to disable CSRF for the form-login/session app in the previous section. The JWT decoder uses a **real public key in the fixture**, and the validator checks issuer/expiration as configured. The key exists only in the test application context, not a production IdP.

Depending on the Spring Security version, `DaoAuthenticationProvider` constructor APIs may be updated. With newer Spring Security versions offering a constructor taking `UserDetailsService`, you can use that constructor; what must be preserved is that the manager genuinely verifies passwords via the provider rather than accepting credentials directly in the controller.

### 6.3. Token endpoint using AuthenticationManager

```java
import java.time.Instant;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

record LoginRequest(String username, String password) {}
record TokenResponse(String tokenType, String accessToken) {}

@RestController
class DemoTokenController {

    private final AuthenticationManager manager;
    private final JwtEncoder encoder;

    DemoTokenController(
            AuthenticationManager manager,
            JwtEncoder encoder) {
        this.manager = manager;
        this.encoder = encoder;
    }

    @PostMapping("/auth/token")
    TokenResponse token(@RequestBody LoginRequest request) {
        Authentication authenticated = manager.authenticate(
            UsernamePasswordAuthenticationToken.unauthenticated(
                request.username(), request.password())
        );

        Instant now = Instant.now();
        JwtClaimsSet claims = JwtClaimsSet.builder()
            .issuer(JwtDemoSecurityConfig.ISSUER)
            .subject(authenticated.getName())
            .issuedAt(now)
            .expiresAt(now.plusSeconds(300))
            .claim("scope", "profile")
            .build();

        JwsHeader headers = JwsHeader
            .with(SignatureAlgorithm.RS256)
            .keyId("test-key")
            .build();

        String value = encoder.encode(
            JwtEncoderParameters.from(headers, claims))
            .getTokenValue();

        return new TokenResponse("Bearer", value);
    }
}
```

This is minimal token-issuance logic to teach the HTTP journey. Passwords are verified via `AuthenticationManager`/`DaoAuthenticationProvider`, not string comparison in the controller. For invalid credentials, Spring Security requires **proper exception handling** on the token endpoint (such as a `@RestControllerAdvice` mapping `BadCredentialsException` to 401), rather than letting an unhandled exception turn into 500. In the happy-path test below, credentials are assumed valid; negative tests must follow the endpoint's real error contract.

### 6.4. API reading the principal created by the JWT decoder

Place the following controller in the **JWT demo application**, or reuse the `/api/me` controller already written if the two demos are not run simultaneously:

```java
import java.util.Map;

import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class JwtResourceController {

    @GetMapping("/api/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("name", authentication.getName());
    }

    @GetMapping("/api/admin")
    String admin() {
        return "admin-only";
    }
}
```

With a valid JWT having `sub=alice`, Spring Security typically builds a `JwtAuthenticationToken` whose `getName()` is the subject. The `scope=profile` claim is mapped by default to authority `SCOPE_profile` in a JWT Resource Server. **Do not** assume `ROLE_USER` from `UserDetailsService` automatically converts into a JWT authority; the resource server's claims and mappings are the source of authorization for Bearer requests.

## 7. MockMvc JWT Journey: Use a Real Token, Not the jwt() Helper

The following test sends a login request, **reads the token value from the JSON response**, and sends it back in the Bearer header of a new request.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class JwtTokenJourneyTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    ObjectMapper json;

    @Test
    void tokenFromLoginAllowsNextRequestButNotAdmin()
            throws Exception {

        // 1. Obtain the access token from the token endpoint's HTTP response.
        MvcResult issued = mvc.perform(post("/auth/token")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"username":"alice","password":"correct"}
                    """))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.tokenType").value("Bearer"))
            .andReturn();

        JsonNode payload =
            json.readTree(issued.getResponse().getContentAsString());

        String token = payload.path("accessToken").asText();
        assertThat(token).isNotBlank();

        // 2. New request sends a real Bearer header via MockMvc.
        mvc.perform(get("/api/me")
                .header(HttpHeaders.AUTHORIZATION,
                        "Bearer " + token))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.name").value("alice"));

        // 3. Without a Bearer token, login is not inherited.
        mvc.perform(get("/api/me"))
            .andExpect(status().isUnauthorized());

        // 4. An invalid token is rejected by the decoder/resource server.
        mvc.perform(get("/api/me")
                .header(HttpHeaders.AUTHORIZATION,
                        "Bearer not-a-jwt"))
            .andExpect(status().isUnauthorized());

        // 5. Valid token only has SCOPE_profile, not SCOPE_admin.
        mvc.perform(get("/api/admin")
                .header(HttpHeaders.AUTHORIZATION,
                        "Bearer " + token))
            .andExpect(status().isForbidden());
    }
}
```

**What is proven:** the login endpoint produces a real token via the test signer; the subsequent request carries a Bearer token verified by `BearerTokenAuthenticationFilter`/JWT authentication provider using `JwtDecoder`; URL rules read the scope accurately; missing or invalid tokens get 401; an authenticated token lacking admin scope gets 403.

**What is not proven:** real HTTP requests to an external IdP, OAuth2 Authorization Code Flow, PKCE, user consent, or production JWK rotation. This test uses a custom JWT-issuing endpoint **inside the demo application itself** signed with a fixture key. It is an **in-memory** token-issuance/consumption integration journey through the filter chain, not a standard OAuth2 authorization server test.

### 7.1. Do not use with(jwt()) when testing the decoder

Compare:

```java
// Fast authorization test: pre-builds a JwtAuthenticationToken.
mvc.perform(get("/api/me")
        .with(jwt().jwt(j -> j.subject("alice"))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_profile"))))
    .andExpect(status().isOk());

// Token journey: sends a real JWT in the HTTP Authorization header.
mvc.perform(get("/api/me")
        .header(HttpHeaders.AUTHORIZATION,
                "Bearer " + issuedAccessToken))
    .andExpect(status().isOk());
```

The first snippet uses static imports `SecurityMockMvcRequestPostProcessors.jwt` and `SimpleGrantedAuthority`. It is useful for testing authorization rules, but **bypasses signature/issuer/expiration verification by the decoder**. The second snippet is appropriate when the acceptance criterion is "tokens are verified by the resource server."

### 7.2. Testing tampered signatures and expired tokens

A signed JWT can be rejected due to an invalid signature, invalid `iss`/`aud` per configured validators, or an elapsed `exp`. Write separate tests for each branch.

For example, altering one character in the **signature** portion of an issued token:

```java
String[] parts = token.split("\\.");
String signature = parts[2];

char replacement =
    signature.charAt(0) == 'A' ? 'B' : 'A';

String tampered =
    parts[0] + "." + parts[1] + "."
    + replacement + signature.substring(1);

mvc.perform(get("/api/me")
        .header(HttpHeaders.AUTHORIZATION,
                "Bearer " + tampered))
    .andExpect(status().isUnauthorized());
```

For expiration, **issue a fixture token with a past expiration time** and send it to the resource server instead of calling `Thread.sleep(...)` for minutes. Account for the validator's default **clock skew** and use an appropriate test clock/validator; a JWT expired by just a few seconds might not be rejected if the validator allows clock skew.

If the application needs to verify `aud`, configure a dedicated audience validator and test tokens with a wrong audience. Do not assume every `NimbusJwtDecoder` automatically checks audiences appropriately for every application just because it verifies signatures.

### 7.3. Adding an API contract for wrong passwords

The token-issuance endpoint is a separate authentication surface and needs controlled error responses. An illustrative approach in the demo application:

```java
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class TokenLoginErrorHandler {

    @ExceptionHandler(BadCredentialsException.class)
    ResponseEntity<Map<String, String>> badCredentials() {
        return ResponseEntity.status(HttpStatus.UNAUTHORIZED)
            .body(Map.of("error", "invalid_credentials"));
    }
}
```

Then the test can be written as:

```java
mvc.perform(post("/auth/token")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {"username":"alice","password":"wrong"}
            """))
    .andExpect(status().isUnauthorized())
    .andExpect(jsonPath("$.error")
        .value("invalid_credentials"));
```

In production, never disclose details like "username does not exist" or "which password was wrong"; add rate limiting, lockout, auditing, TLS, secret management, and credential protection requirements. Having only a demo JWT issuer is not a complete production login mechanism.

## 8. When Tokens Come From an External Authorization Server

In practice, tokens are usually issued by an Authorization Server/IdP, while the API acts only as a Resource Server. In that case, "log in, obtain a token, then access resources" involves distinguishing **two systems**.

With OAuth2/OIDC Authorization Code + PKCE, the journey looks like:

1. The browser visits `/oauth2/authorization/idp` so the OAuth2 Client app generates `state` and `code_challenge`, then redirects to the IdP.
2. The user logs in and consents at the IdP.
3. The browser is redirected back to `/login/oauth2/code/idp?code=...&state=...` along with the matching session/cookie.
4. The client validates `state`, sends `POST /token` with the authorization code, `redirect_uri`, and `code_verifier` if PKCE applies.
5. The Authorization Server issues an access token, and OIDC may issue an ID token; the client verifies the ID token per configuration when using OIDC Login.
6. The application uses the access token to call APIs or issues tokens according to a carefully designed separate contract.
7. The Resource Server verifies the Bearer token before granting access to resources.

For integration tests, you can use an **HTTP stub or locally running Authorization Server**:

- Assert the redirect contains the right provider, client ID, `state`, and PKCE challenge.
- Retain session/state and simulate the callback.
- Observe the HTTP POST `/token`; verify code, redirect URI, client authentication, and verifier.
- If an ID token is present, use a JWT signed with a **test JWK** and a real validator to verify signature/issuer/audience/expiration/nonce per configuration.
- Pass the verifiable access token in a new request to the resource server; check 200/401/403.

**Do not use `oauth2Login()` or `oidcLogin()` to claim you tested redirects, token exchange, or ID token validation.** Those helpers pre-populate authentication to test downstream authorization.

### 8.1. To what extent can a test-fixture JWT replace a live IdP?

A JWT signed with a test private key and verified by a real `JwtDecoder` is sufficient to prove **the Resource Server reads Bearer tokens properly, validates signatures, and enforces claims/policies**. It does not prove that a production Authorization Server authenticates users, issues scopes, or handles revocation.

For **opaque access tokens**, a real `OpaqueTokenIntrospector` (with a local HTTP stub if verifying introspection calls) is required to validate tokens. Returning 200 with `with(opaqueToken())` only proves authorization with a mocked principal.

### 8.2. Do not confuse an OIDC login session with an API Bearer token

When Spring Security OAuth2 Login completes, the web application typically establishes a **browser session** holding an `OAuth2AuthenticationToken`. The access token for calling downstream APIs may be managed by `OAuth2AuthorizedClientRepository`, rather than necessarily being returned directly to the browser.

Therefore, there are two separate questions:

- "After OIDC login, can the **browser session** access `/ui/profile`?" → verify callback, cookie, and subsequent request.
- "Does the **Resource Server API** accept an access token issued by the IdP?" → verify `Authorization: Bearer ...` and the decoder/introspector.

Do not assume the ID token should be placed into the API's Bearer header. The ID token proves the user's identity to the client, whereas the access token is typically used for resource access.

## 9. WebFlux and WebTestClient: Same Semantics, Different Tools

With Spring WebFlux, `WebTestClient` supports testing security either in-memory or over HTTP:

```java
// In-memory WebFlux integration:
WebTestClient inMemory = WebTestClient
    .bindToApplicationContext(context)
    .apply(springSecurity())
    .configureClient()
    .build();

// Live HTTP to a Spring Boot app on a random port:
WebTestClient live = WebTestClient
    .bindToServer()
    .baseUrl("http://localhost:" + port)
    .build();
```

`springSecurity()` in the snippet above is `SecurityMockServerConfigurers.springSecurity()`. With WebFlux sessions, the cookie is typically named `SESSION` instead of `JSESSIONID`, and CSRF tokens may be stored via `WebSessionServerCsrfTokenRepository` or another configuration.

For Reactive apps:

- Session tests should execute login/callback through the actual `SecurityWebFilterChain` and reuse the server-issued cookie.
- Token tests should send the Bearer header to exercise `AuthenticationWebFilter`/JWT decoder or opaque token introspector.
- `mockUser()`, `mockJwt()`, `mockOAuth2Login()`, and `mockOidcLogin()` are mock data for authorization/handler tests; they do not verify credentials, JWT signatures, IdP callbacks, or token issuance.
- Reactive authentication is propagated via **Reactor Context**, unlike Servlet ThreadLocal; a successful request does not mean arbitrary background tasks inherit the identity.

If both Servlet and WebFlux dependencies exist in the environment, confirm which actual application type is under test. Do not use `SecurityMockServerConfigurers.mockUser()` in place of Servlet MockMvc post-processors or vice versa.

## 10. Negative Matrix: Verifying What Gets Blocked

A complete journey does not only verify "login succeeds, GET returns 200." Failure cases clarify which protective component is actually working.

| Journey | Input/condition | Typical response | Component proven |
| --- | --- | --- | --- |
| Session | Unauthenticated, protected GET | Login redirect or 401 | Authorization entry point |
| Session | Wrong password | Redirect `/login?error` or error contract | AuthenticationManager/password provider |
| Session | POST login without CSRF | 403 | CsrfFilter/WebFilter |
| Session | Valid login, valid cookie | 200 | Session persistence and SecurityContext |
| Session | Valid login, new request without cookie | Login redirect or 401 | No unintended authentication inheritance |
| Session | Alice accesses admin URL | 403 | Role-based authorization |
| Session | Admin accesses admin URL | 200 | Sufficient role |
| Session | Old cookie after logout | Login redirect or 401 | Session invalidation |
| JWT Bearer | No header | 401 | Resource Server entry point |
| JWT Bearer | Malformed token header | 401 | Bearer token parsing/decoder |
| JWT Bearer | Tampered signature or wrong issuer | 401 if validator checks | JWT verification |
| JWT Bearer | Valid JWT, missing admin scope | 403 | Post-authentication authorization |
| Opaque Bearer | Inactive/revoked token | 401 | Introspector |
| OAuth2/OIDC Client | Callback missing/wrong state | Login failure | Authorization request repository |
| OAuth2/OIDC Client | Code exchange fails | Login failure | Token response client |
| OAuth2/OIDC Client | ID token invalid signature/claims | Login failure | ID token decoder/validator |

HTTP status is the **outcome**, not the sole reason. To distinguish a 401 due to a missing Bearer token from a 401 due to decoder rejection, check whether the decoder/introspector was invoked. To distinguish a 403 due to CSRF from a 403 due to roles, inspect the HTTP method/CSRF token and authentication state. For form login, 302 can represent both success and failure: assert the exact `Location`.

## 11. Common Pitfalls When Writing End-to-End Integration Tests

### 11.1. Using @WithMockUser on the post-login request

`@WithMockUser`, `with(user())`, or `mockUser()` directly creates test authentication. If reused on the GET after login, the test can still pass even when session persistence is completely broken. Ensure the second request **carries only the newly issued session/cookie**, with no pre-set principal.

### 11.2. Using jwt() and claiming the token was verified by the decoder

`with(jwt())` and `mockJwt()` skip decoder-level signature/claim verification. To test that **a real token is accepted**, send a Bearer header with a token signed according to the test's trust configuration.

### 11.3. Making two requests without preserving the right session

An HTTP client does not automatically store cookies like a browser. If the login POST and protected GET do not share the same session cookie, the server treats the follow-up request as anonymous. Check `Set-Cookie`, session rotation, and resending `Cookie`.

### 11.4. Failing to keep the CSRF token with the same session

A CSRF token obtained in session A but sent with session B's cookie can be rejected. When form login rotates the session or CSRF token, fetch the new token for subsequent POSTs. Do not disable CSRF just to avoid fixing test fixtures.

### 11.5. Equating a session cookie with an access token

A session cookie typically references server-side state; a JWT Bearer access token is typically a credential verified by the resource server on every request. Logout/revocation and state cleanup behave differently. Sending `JSESSIONID` does not substitute for `Authorization: Bearer ...` if the API only supports a stateless resource server.

### 11.6. Testing only 200 without testing requests lacking credentials

If a URL is accidentally marked `permitAll()`, a GET test returning 200 will not catch the bug. Always include negative cases without a session/Bearer token to confirm the resource is actually protected.

### 11.7. Failing to separate 401 and 403

401 usually relates to missing or invalid authentication; 403 usually relates to insufficient authority **or CSRF**. Do not treat 403 as proof a token was rejected when an authenticated principal already exists; know whether the request passed the authentication provider.

### 11.8. Connecting directly to localhost while claiming proxy/TLS was tested

A local embedded server does not test reverse proxies, load balancers, TLS termination, external session stores, CDNs, or cross-origin cookie policies. When requirements include those components, tests must target a base URL routed through the corresponding infrastructure.

### 11.9. Reusing state across tests or depending on test order

A session/token fixture from a previous test must not become a hidden precondition for the next test. Build an independent journey per test, use random ports, isolate DB/cache/session state, and clean up data after each case. With live HTTP, `@Transactional` on a test method does not necessarily roll back transactions executed on the server thread.

### 11.10. Logging secrets

Never log raw passwords, access tokens, refresh tokens, full `Authorization` headers, session IDs, or private keys. Assertions should focus on security effects and essential metadata; if inspecting tokens in a local HTTP stub, avoid printing them into CI reports.

## 12. A Balanced Testing Strategy: Fast, Evidentiary, Maintainable

Not every test needs to be a browser test running through an IdP. Partition your suite:

1. **Many fast authorization tests:** use `@WithMockUser`, `with(jwt())`, `mockOAuth2Login()`, or equivalent helpers to verify roles/scopes and controller logic.
2. **Integration journeys through the filter chain:** use `MockMvc` or WebFlux mock-server to confirm login, session storage, Bearer parsing, decoder/provider behavior, and error branches.
3. **Selective live HTTP tests:** use `RANDOM_PORT` + HTTP client to verify cookies/headers/CSRF across the network boundary.
4. **External protocol tests:** stub token/JWKS/introspection endpoints or run a test IdP when verifying OAuth2/OIDC, PKCE, signatures, and authorization server contracts.
5. **Browser E2E when frontend requirements apply:** verify redirects, cookie attributes, and browser policies under real origins/schemes.

Do not use a helper to substitute for the exact protocol step it was designed to bypass. Conversely, do not force a full IdP/browser journey for every minor controller change.

## 13. Hands-on Practice

### Part A — Session

With the Servlet application from section 3, write a chained test:

1. `GET /api/me` without a cookie is rejected or redirected to login.
2. `POST /login` with valid credentials and CSRF redirects to `/app/home`.
3. Extract `MockHttpSession` from login in `MockMvc` or `Set-Cookie: JSESSIONID=...` when running live HTTP.
4. `GET /api/me` with the issued session/cookie returns `{"name":"alice"}`.
5. `GET /api/admin` with the same session returns 403.
6. `POST /logout` with valid CSRF; the old cookie can no longer access the resource.
7. Add cases for wrong password, missing CSRF, omitted cookie, and valid admin login.

### Part B — Bearer token

With the separate JWT demo application:

1. `POST /auth/token` with valid credentials; extract `accessToken` from JSON.
2. `GET /api/me` with `Authorization: Bearer <accessToken>` returns Alice.
3. `GET /api/me` without a header or with a malformed token returns 401.
4. `GET /api/admin` with a token containing `SCOPE_profile` but lacking `SCOPE_admin` returns 403.
5. Verify a token with a tampered signature and an expired token are rejected by the real decoder.
6. Add a wrong-password case at the token endpoint, asserting the proper error contract (no token issued).

### Part C — Increasing the integration level

Convert the `MockMvc` session test to live `WebTestClient.bindToServer()`. Compare the evidence:

- `MockMvc.session(...)` demonstrates session integration **inside the JVM**.
- `WebTestClient.cookie(...)` using the value from `Set-Cookie` proves an HTTP request **over the network** used a real cookie.
- Only browser automation can verify browser enforcement of SameSite/Secure/HttpOnly in a real context.

Finally, if your system uses an external OAuth2/OIDC provider, replace the demo token endpoint with a test Authorization Server: verify redirect/state/PKCE, callback, token exchange, ID token validation, and Bearer requests to the resource server. Explicitly document which servers were stubbed and which ran for real.

**Completion criteria:** The test must demonstrate a **causal chain of requests**: credentials verified → server issues session or token → client retains and resends authentication proof → server restores/verifies authentication → authorization permits or denies properly. At the same time, tests must prove that requests **without authentication proof**, with **invalid proof**, or **lacking authority** cannot access resources outside policy.
