# Limits of Mock Mutators Against an Out-of-Process Running Server

When testing Spring Security on **Spring WebFlux**, `WebTestClient` can send requests to the application inside the test context or to an HTTP server running on a real port. Both use the same `get()`, `post()`, `exchange()`, and `expectStatus()` APIs, but how they **simulate identity** differs fundamentally.

Mutators in **spring-security-test**, such as `mockUser()`, `mockJwt()`, `mockOAuth2Login()`, and `mockOpaqueToken()`, can inject a mock `Authentication` into a **test-controlled mock server** environment. When `WebTestClient` uses `bindToServer()` to connect over HTTP to an independently running application, the test **has no ability to directly modify the server-side `SecurityContext`**. To test that server, requests must carry real credentials accepted by the application: HTTP Basic, Bearer JWT, opaque tokens, session cookies, or a real OAuth2/OIDC flow.

This lesson is in the **WebTestClient Setup** chapter of the **SPRING_SECURITY_TESTING** module. The goal is to verify authentication, authorization, and HTTP protection on Servlet/Reactive without confusing a mock principal with a user authenticated by a remote server. The main examples use WebFlux and WebTestClient; the end compares with MockMvc on Servlet.

## 1. The Decision Boundary: Who Owns HTTP Request Processing?

WebTestClient has three common setup styles:

| Client Creation Method | Request Processing Target | Does Test Directly Attach Server-Side Mock SecurityContext? | Appropriate Purpose |
| --- | --- | --- | --- |
| `bindToController(...)` or `bindToRouterFunction(...)` | WebFlux mock server built from controller/router | Possibly, if matching Spring Security configurers and filters are applied | Testing controller/router behavior with a mock principal |
| `bindToApplicationContext(context)` | Application's WebFlux handler chain inside the test context | **Yes**, when using `springSecurity()` and corresponding mock security mutators | Testing `SecurityWebFilterChain`, mock authentication, and authorization in context |
| `bindToServer().baseUrl("http://...")` | Requests travel over HTTP to a port-listening server | **No**, HTTP cannot serialize a `SecurityContext` object from the test JVM | Testing real protocols, filter chains, and how the server accepts credentials |

A `@SpringBootTest(webEnvironment = RANDOM_PORT)` test may still run in **the same JVM** as the test, yet when the client uses `bindToServer()`, requests go over real HTTP. The decisive boundary is the connection method and what server object the test controls, not merely whether two processes share a JVM. When the server actually runs in a container, another machine, or a staging environment, this boundary is even clearer.

```mermaid
flowchart TD
    A["WebTestClient in test"] --> B{"Bind mode"}
    B -->|"bindToApplicationContext"| C["Mock WebFlux handler in test"]
    C --> D["springSecurity + mockUser / mockJwt"]
    D --> E["Mock Authentication placed in mock request SecurityContext"]
    B -->|"bindToServer"| F["HTTP request over network"]
    F --> G["Real server: SecurityWebFilterChain"]
    G --> H{"Valid credentials from header / cookie / OAuth2?"}
    H -->|"No"| I["401 or login redirect"]
    H -->|"Yes"| J["Permission check: 200 or 403"]
```

**Never treat `mutateWith(mockJwt())` as a way to sign a JWT and send a Bearer token to a remote server.** Likewise, `mockUser("alice")` does not create a username/password, `mockOAuth2Login()` does not run the Authorization Code flow, and `mockOpaqueToken()` does not call a real introspection endpoint.

## 2. What Do Mock Mutators Actually Do?

In tests with a Spring Security-integrated WebFlux mock server, `SecurityMockServerConfigurers` configurers support these scenarios:

- `mockUser("alice")`: simulates an authenticated user and corresponding roles/authorities.
- `mockJwt()`: simulates a `JwtAuthenticationToken` to test claim/authority-based access rules. It **does not** sign a JWT or call `ReactiveJwtDecoder` to verify signatures.
- `mockOpaqueToken()`: simulates the principal/authorities of an accepted opaque token. It **does not** call `ReactiveOpaqueTokenIntrospector`.
- `mockOAuth2Login()` and `mockOidcLogin()`: simulate logged-in OAuth2/OIDC users. They **do not** prove redirects, callbacks, token exchange, nonces, or ID-token validation.
- `csrf()`: helps simulate a valid CSRF token in mock server tests. It **does not** replace obtaining and sending a valid CSRF token/cookie per protocol with a remote server.

These utilities are highly valuable for quickly testing access rules, such as an endpoint requiring role `AUDITOR` or scope `reports:read`. However, test results only prove behavior **once an Authentication has been pre-attached by the test**.

Distinguish two questions:

1. **Authorization:** "Given an authenticated principal with these authorities, does the server allow or deny the endpoint?" — mock mutators are ideal.
2. **Authentication:** "Does the server actually accept passwords, JWT signature/issuer/audience, opaque-token introspection, or OAuth2 login callbacks?" — you must send real credentials and execute the real authentication mechanism.

## 3. Sample WebFlux Application

To clearly observe both test styles, we use a realistic WebFlux API protected by **HTTP Basic**. This mechanism makes it simple to build HTTP requests with real credentials while also showing that mock mutators still supply Authentication in in-process tests. In **SPRING_SECURITY_TESTING**, the same reasoning applies to JWT/OAuth2/OIDC, though the credentials and verifiers differ.

Illustrative Spring Boot 3.x dependencies:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

The following configuration is the **illustrative application policy**, not a relaxed config made just for tests. `/health` is public, `/api/me` requires login, and `/api/reports` requires role `AUDITOR`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.userdetails.MapReactiveUserDetailsService;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class WebFluxSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/health").permitAll()
                .pathMatchers("/api/reports").hasRole("AUDITOR")
                .pathMatchers("/api/me").authenticated()
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            .build();
    }

    @Bean
    MapReactiveUserDetailsService testUsers() {
        UserDetails alice = User.withUsername("alice")
            .password("{noop}correct-pass")
            .roles("USER")
            .build();

        UserDetails auditor = User.withUsername("auditor")
            .password("{noop}audit-pass")
            .roles("AUDITOR")
            .build();

        return new MapReactiveUserDetailsService(alice, auditor);
    }
}
```

In the example, `{noop}` is solely to keep accounts easy to observe in a training application; real environments require a proper `PasswordEncoder` such as BCrypt and proper secret management. `formLogin(...disable)` reflects an intentional HTTP Basic API design, not disabling protection so tests pass. CSRF is still managed by `SecurityWebFilterChain` per config, so extending to POST/PUT/DELETE requires corresponding CSRF tests.

Sample controller:

```java
import java.security.Principal;

import reactor.core.publisher.Mono;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ExampleApiController {

    @GetMapping("/health")
    Mono<String> health() {
        return Mono.just("ok");
    }

    @GetMapping("/api/me")
    Mono<String> me(Principal principal) {
        return Mono.just(principal.getName());
    }

    @GetMapping("/api/reports")
    Mono<String> reports() {
        return Mono.just("audit-report");
    }
}
```

The application has a standard `@SpringBootApplication` and scans these classes. To keep the focus on WebTestClient, the test examples below use `WebFluxSecurityConfig` and `ExampleApiController` directly without adding an alternate test-only filter chain.

## 4. Style A: WebTestClient Bound to ApplicationContext — Mock Mutators Work

This testing style is appropriate when we need the answer to: "Is a principal with a specific role allowed into the endpoint?"

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class InProcessSecurityTests {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void mockUserCanAccessAuthorizedRoute() {
        client.mutateWith(mockUser("auditor").roles("AUDITOR"))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("audit-report");
    }

    @Test
    void mockUserWithoutRequiredRoleGets403() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void anonymousMockServerRequestGets401() {
        client.get().uri("/api/me")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
```

Key points:

- `bindToApplicationContext(context)` lets the test use the WebFlux handler chain **within the context**, without opening a network port.
- `.apply(springSecurity())` integrates the security filters corresponding to the mock server.
- `.mutateWith(mockUser(...))` injects mock authentication into **the mock request context**. There is no HTTP Basic `Authorization` header in the request, so the test **does not check passwords**.
- The `403` test proves `hasRole("AUDITOR")` blocks an authenticated user who lacks the role.
- `WebTestClient` can be rebuilt before each test to avoid accidentally carrying an applied mutator to another case.

A passing test with `mockUser("auditor")` does not prove `MapReactiveUserDetailsService` accepts auditor's password. You could change the password in the user store to another value and the mockUser case would still return 200 — because it bypassed the HTTP Basic authentication step.

### The mockJwt() example highlights the limitation even more clearly

Even when `SecurityWebFilterChain` **only enables HTTP Basic** like the sample application, an in-context test can still create a mock JWT Authentication to check authorization:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;

// Placed inside the InProcessSecurityTests class above.
@Test
void mockJwtProvesOnlyRoleBasedAuthorization() {
    client.mutateWith(mockJwt()
            .authorities(new SimpleGrantedAuthority("ROLE_AUDITOR")))
        .get().uri("/api/reports")
        .exchange()
        .expectStatus().isOk();
}
```

A 200 result here **does not prove the API supports Bearer JWT authentication**. The sample application has no `oauth2ResourceServer().jwt()`; the mock mutator provides a simulated Authentication and passes through authorization. Sending `Authorization: Bearer xxx` to the real running Basic-only application will not magically become a verified JWT.

## 5. Style B: bindToServer() — HTTP Requests Must Carry Real Credentials

The next test starts the application on a random port and uses `WebTestClient` to make a **real HTTP connection**. Because the client does not bind to a mock WebFlux handler, we have no channel to inject `mockUser()` into the server-side `SecurityContext`. Use HTTP Basic credentials known to the server:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class RealHttpSecurityTests {

    @LocalServerPort
    int port;

    WebTestClient remote;

    @BeforeEach
    void setUp() {
        remote = WebTestClient.bindToServer()
            .baseUrl("http://127.0.0.1:" + port)
            .build();
    }

    @Test
    void requestWithoutCredentialIs401() {
        remote.get().uri("/api/me")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void validBasicCredentialAuthenticatesAlice() {
        remote.get().uri("/api/me")
            .headers(headers ->
                headers.setBasicAuth("alice", "correct-pass"))
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("alice");
    }

    @Test
    void wrongPasswordIs401() {
        remote.get().uri("/api/me")
            .headers(headers ->
                headers.setBasicAuth("alice", "wrong-pass"))
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void authenticatedAliceWithoutAuditorRoleIs403() {
        remote.get().uri("/api/reports")
            .headers(headers ->
                headers.setBasicAuth("alice", "correct-pass"))
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void realAuditorCredentialCanReadReports() {
        remote.get().uri("/api/reports")
            .headers(headers ->
                headers.setBasicAuth("auditor", "audit-pass"))
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("audit-report");
    }
}
```

`@LocalServerPort` provides the port of the real web server. `setBasicAuth()` constructs an HTTP Basic header from username/password so **the server authenticates itself** through the existing security configuration. This is stronger evidence for the HTTP Basic flow than `mockUser()`.

```text
@Test                          HTTP                         WebFlux server
  | GET /api/me                                              |
  | Authorization: Basic base64(alice:correct-pass)          |
  |--------------------------------------------------------->|
  |                           AuthenticationWebFilter        |
  |                           ReactiveUserDetailsService     |
  |                           PasswordEncoder                |
  |<---------------------------------------------------------|
  | 200 "alice"                                              |
```

Even though the server is in the same JVM under `@SpringBootTest(RANDOM_PORT)`, requests still go through an HTTP socket. There is no standard mechanism to transmit a Java `SecurityContext` object over HTTP simply because client and server are close together. A server running **outside the test process** in Docker, Kubernetes, or staging receives the exact same kind of HTTP request.

### What not to do with a remote client

The following is misleading:

```java
WebTestClient remote = WebTestClient.bindToServer()
    .baseUrl("https://staging.example.test")
    .build();

// DO NOT use as a way to "log in" to staging:
// remote.mutateWith(mockUser("auditor"))
// remote.mutateWith(mockJwt())
```

Spring Security Test's mock security configurers are designed for **an in-test mock server**, not an API capable of logging in across process boundaries. On a `bindToServer` client, a mock mutator may be rejected by the client setup or fail to establish server-side Authentication; do not rely on a specific error message across all versions. The decisive point is that **the server never receives valid credentials merely from a mock principal in the test process**.

An `exchangeFilterFunction` or `defaultHeader` set on the client **can modify real HTTP requests**; that is a different mechanism from injecting a fake Authentication into the server. For example, `headers.setBearerAuth(validToken)` adds a real bearer header, whereas `mockJwt()` does not sign and emit `validToken`.

## 6. When the Remote Server Uses JWT Instead of HTTP Basic

For a Reactive Resource Server, production typically has a configuration like:

```java
@Bean
SecurityWebFilterChain jwtSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers("/api/reports")
                .hasAuthority("SCOPE_reports:read")
            .anyExchange().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()))
        .build();
}
```

This is an **alternative configuration** to the HTTP Basic example, not two overlapping filter chains registered in the same sample app. The Resource Server must have a `ReactiveJwtDecoder` that trusts the signing key and checks issuer, expiration, and audience as required by policy.

A remote `WebTestClient` will send a genuinely signed JWT over HTTP:

```java
// signedJwt is obtained from a test issuer/JWT fixture trusted by the server;
// it is a signed, unexpired JWT with matching audience and issuer.
String signedJwt = tokenFixture.validJwtFor("alice", "reports:read");

WebTestClient remote = WebTestClient.bindToServer()
    .baseUrl("http://127.0.0.1:" + port)
    .build();

remote.get().uri("/api/reports")
    .headers(headers -> headers.setBearerAuth(signedJwt))
    .exchange()
    .expectStatus().isOk();
```

`tokenFixture` in this snippet is a test dependency to implement (for example, a fixture signing with an RSA private key while the server's decoder uses the matching public key); the code shows **how to send the token** rather than pretending to mint a real JWT from a mock mutator. Do not use the string `"alice"` or an unsigned Base64URL payload as a valid Bearer token.

A remote test suite should include at least these control cases:

| Request | Typical Outcome | Valid Assertion |
| --- | --- | --- |
| No `Authorization` | 401 | Endpoint requires authentication |
| Validly signed token, right issuer/audience, required scope | 200 | Both authentication and authorization pass |
| Wrong signature or wrong issuer token | 401 | JWT rejected by decoder/validator |
| Valid token missing `reports:read` | 403 | Authenticated but missing authority |
| Expired token | 401 | Expiration is enforced |

Keep the wrong-issuer token **validly signed and unexpired** so you know the rejection comes from the issuer check rather than another error. Do not remove validators or disable issuer checks in production just to let a test fixture pass; generate tokens from a correspondingly configured test issuer.

### Opaque tokens and OAuth2/OIDC

- For **opaque tokens**, send a real bearer string; the server calls the introspection endpoint itself. `mockOpaqueToken()` does not prove an `active=false` response is rejected. You can configure a test Authorization Server with a local HTTP introspection endpoint.
- For **OAuth2 Login/OIDC**, the server must go through redirects, authorization responses, token exchange, and real sessions/cookies. `mockOAuth2Login()`/`mockOidcLogin()` do not create a login session on an external server. For remote E2E, tests must complete the flow via browser/test IdP or obtain cookies from a validly established login session.
- For **HTTP Basic**, `setBasicAuth()` is enough to produce the HTTP credential; however, the test still only proves the server accepts username/password per its specific config, not JWT/OIDC mechanisms.

Do not turn an `@WithMockUser` on the test JVM into an assumption that a remote request is logged in. That annotation creates a test context suited to Spring Security's integrated test support, not an authentication protocol transmitted over the network.

## 7. Testing Remote Sessions and CSRF: Real Cookies/Tokens Are Needed

If a remote app uses form login instead of HTTP Basic/Bearer, authentication state may be stored in a session. To call protected endpoints, `WebTestClient` must send **the session cookie received from the server**. A manually invented string `"SESSION=fake"` does not automatically create a valid `SecurityContext`.

For CSRF, what matters is not only the header name but also a valid token **bound to the server's session or repository**:

```text
(1) Client sends GET /login or GET /form
(2) Server issues session and CSRF info per configuration
(3) Client retains session cookie and valid CSRF token
(4) Client sends POST with cookie and CSRF token where the server expects it
(5) Server validates CSRF before processing the action
```

How CSRF is distributed depends on `ServerCsrfTokenRepository` and the front-end. If the server uses `CookieServerCsrfTokenRepository`, a browser may send an XSRF-TOKEN cookie and X-XSRF-TOKEN header; if it uses a session-based repository, the test must extract the token the way the application actually renders it. Check the application's contract rather than assuming one default header always works.

In in-process tests you can use:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

client.mutateWith(csrf())
    .post().uri("/api/action")
    .exchange()
    .expectStatus().is2xxSuccessful();
```

This example only illustrates calling the mock CSRF mutator, assuming `/api/action` exists and is permitted for the current authentication. Remote tests verifying real CSRF must collect the server-issued cookie/token and send them over HTTP, or use a corresponding test browser. Do not edit production `ServerHttpSecurity` to `.csrf(...disable)` simply because the test has not sent the right token yet.

## 8. Matrix for Choosing the Testing Approach

| What You Want to Verify | Suggested Client Style | Test Data |
| --- | --- | --- |
| User with role `USER` cannot access `AUDITOR` resource | `bindToApplicationContext` + `mockUser()` | Mock principal/authorities |
| API authorization based on authenticated JWT claims | Mock server + `mockJwt()` | Mock JWT claims, unsigned |
| `JwtDecoder` rejects wrong issuer/signature | `bindToServer` or integration server running real decoder | Signed JWT, Bearer header |
| Opaque introspection `active=false` is rejected | HTTP server + mock introspection endpoint | Real opaque bearer token, upstream response |
| OAuth2/OIDC callback and session created properly | Integration HTTP/browser and test Authorization Server | Real state, code, token, cookies |
| Valid/invalid HTTP Basic passwords | `bindToServer` | Real HTTP Basic header |
| POST request CSRF protection | Mock server for rules; HTTP/browser for protocol | Mock `csrf()` or server-issued token/cookie |
| Deployed staging has matching 401/403 policy | `bindToServer` pointing to staging URL | Real test credentials, controlled scope/roles |

In remote tests, `expectStatus().isUnauthorized()`, `isForbidden()`, and `isOk()` assertions still work just as when bound to a context. What differs is **how the authentication condition is established** for the server. A single 200 assertion does not prove the entire system is secure; include rejection cases too.

## 9. Common Mistakes and How to Spot Them

### Mistake 1: Using mockJwt yet remote still returns 401

Typical cause: `mockJwt()` does not send a real JWT to the server. Generate a signed token matching the issuer/public key trusted by the Resource Server, then use `setBearerAuth(token)`.

### Mistake 2: In-context test returns 200 but staging returns 403

Authorities in the mock principal may differ from what the server actually produces from a token. For instance, the test grants `SCOPE_reports:read` directly while the production token only carries `reports:view`. Check claims, authority mapping, scopes, and real policy; do not relax production rules to match a wrong test assumption.

### Mistake 3: Missing `springSecurity()` in the mock server setup

When manually building `WebTestClient` with `bindToApplicationContext`, you must apply the Spring Security test configurer so the filter chain and security mock mutators participate in requests. If omitted, tests may not reflect how `SecurityWebFilterChain` handles requests. Check test setup and configurer order before modifying business code.

### Mistake 4: Using `@WithMockUser` and expecting Authentication on another service

`@WithMockUser` does not distribute a `SecurityContext` to another container, machine, or HTTP server. Only what is encoded into the HTTP request and processed by that server according to protocol affects its authentication.

### Mistake 5: Self-constructed cookie/CSRF does not match the server

An expired session cookie, CSRF token from the wrong repository, or token from another session can yield 401, 403, or a redirect. Log the test request/response pair after redacting sensitive values to pinpoint the exact failing step.

### Mistake 6: Using `@SpringBootTest(RANDOM_PORT)` and expecting mutators to run automatically

`RANDOM_PORT` only guarantees starting the web server on a real port. It does not let a network client ship a Java `Authentication` object over HTTP. To mock `SecurityContext`, use a mock server bound to `ApplicationContext`. To test real authentication, send credentials over the network.

### Mistake 7: Changing security configuration so tests pass

For example, removing resource server/JWT validation, disabling CSRF, or setting `permitAll()` on a protected endpoint. Doing so makes the suite test a configuration different from production. Configure test fixtures (signing keys, JWTs, IdPs, cookies, sessions) to pass through the real security policy.

### Comparison with MockMvc on Servlet

In Servlet applications, `MockMvc` has request post-processors `SecurityMockMvcRequestPostProcessors.user()` and `jwt()` to place a mock identity into the mock request. They share the same conceptual limitation: they only test behavior after an `Authentication` is attached, and do not prove an independent HTTP server accepted login credentials. To test a Servlet server over the network, use a real HTTP client and send valid Basic/Bearer/cookies just as with `WebTestClient.bindToServer()`.

## 10. Hands-On Exercises

1. Build the Basic WebFlux application as in section 3. Use `bindToApplicationContext` and `mockUser("auditor")` to call `/api/reports`. Demonstrate that the test gets 200 even without sending a Basic header.
2. With that same application, use `bindToServer` and `setBasicAuth("auditor","audit-pass")`. Explain why this test additionally verifies `ReactiveUserDetailsService` and the password.
3. Try changing the password to `"wrong-pass"`. Verify HTTP 401 and contrast it with HTTP 403 when Alice authenticates validly but lacks role `AUDITOR`.
4. In a mock server test, grant `ROLE_AUDITOR` via `mockJwt()`. Explain why the test can return 200 even though the app only enables HTTP Basic and has not configured a JWT Resource Server.
5. Create a test JWT Resource Server trusting a local RSA key. Send a JWT with valid issuer/sufficient scope via `setBearerAuth()`, then modify issuer, exp, and scope one by one to verify 401/403.
6. Point `WebTestClient` to a test server in another process. Write assertions for anonymous 401, real credentials 200, and insufficient permissions 403. Do not use `@WithMockUser` as the authentication mechanism for the remote server.
7. For a POST endpoint with CSRF, compare `mutateWith(csrf())` on a mock server with the real server's token/cookie retrieval flow. Explain why the same fixture may not apply.
8. If the server uses OAuth2/OIDC, design two test groups: `mockOAuth2Login()` testing internal authorization and a real HTTP flow testing redirect/state/callback/token; state the evidence obtained from each group.

## 11. Key Takeaways

- **Mock security mutators operate in a test environment with a mock server**, not as a remote login protocol.
- **`bindToApplicationContext` and `bindToServer` share the same assertion API but differ in authentication boundaries.** Against a real HTTP server, send credentials the server knows how to verify.
- **`mockUser()`, `mockJwt()`, `mockOpaqueToken()`, and `mockOAuth2Login()` provide fast authorization verification.** They do not themselves verify passwords, JWT signatures, introspection, or OAuth2 callbacks.
- **HTTP 401 and 403 have different meanings.** 401 typically indicates an unauthenticated request; 403 typically indicates an authenticated principal lacking permissions. Cross-check the application's exception handling and authentication entry point.
- **Keep production policies intact in integration tests.** Build proper signed JWTs, test accounts, test Identity Providers, and valid cookies/CSRF to observe real behavior.
- **Know exactly "who processes the request" before using a mutator.** That question determines the validity of the security test.

In **SPRING_SECURITY_TESTING**, when a `WebTestClient` test returns 200, determine whether **the server authenticated credentials from HTTP** or **the test pre-populated Authentication in a mock context**. Both outcomes serve distinct goals and must be clearly distinguished in the test suite.
