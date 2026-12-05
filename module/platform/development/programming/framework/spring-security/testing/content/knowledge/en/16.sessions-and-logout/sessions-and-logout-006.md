# Session Creation Policies in Stateful or Stateless Applications

## 1. Why Choose a Session Creation Policy?

In the **Sessions and Logout** chapter of the **SPRING_SECURITY_TESTING** module, a key decision when configuring Spring Security is whether the application needs to maintain login state across multiple requests. Traditional web applications usually use an HTTP session to retain login state. Conversely, stateless APIs typically authenticate each request independently using bearer tokens or attached credentials.

**SessionCreationPolicy** governs whether Spring Security creates an HTTP session and whether it uses a session to obtain the SecurityContext. Picking the wrong policy can cause the application to create unintended sessions, fail to preserve login across requests, or leave an API dependent on session state when the architecture calls for statelessness.

After this lesson, you will be able to:

- Distinguish among the four policies **ALWAYS**, **IF_REQUIRED**, **NEVER**, and **STATELESS**.
- Explain the difference between **NEVER** and **STATELESS**.
- Configure stateful form login and a stateless resource server.
- Verify session creation and reuse with **MockMvc**.
- Use **spring-security-test** to test stateless endpoints with a mock JWT.
- Organize an application that combines stateful web pages and stateless APIs using multiple SecurityFilterChains.
- Recognize the corresponding approach in Reactive applications using WebSession and SecurityContextRepository.

## 2. Stateful and Stateless Are Two Ways to Maintain Authentication State

### Stateful: The Server Retains Login State

In a stateful model, the server stores authentication information after the user logs in. In a Servlet application, that information typically resides in the **SecurityContext** saved to **HttpSession** via **SecurityContextRepository**.

Basic flow:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant S as Spring Security
    participant H as HttpSession
    B->>S: POST /login + credentials
    S->>S: Authenticate user
    S->>H: Save SecurityContext
    S-->>B: Redirect + session cookie
    B->>S: GET /profile + cookie
    S->>H: Load SecurityContext
    H-->>S: Authentication
    S-->>B: 200 OK
~~~

The browser sends the session cookie on subsequent requests. The server looks up the session, loads Authentication, and applies authorization rules. The user does not need to resend their password with every request.

This model generally fits web applications with form login, profile pages, shopping carts, and session-based interactions.

### Stateless: Every Request Carries Its Own Authentication

In a stateless model, the server does not rely on an HTTP session to restore Authentication for subsequent requests. The client sends a bearer token, JWT, or credentials according to the configured mechanism on each request.

~~~mermaid
sequenceDiagram
    participant C as API Client
    participant S as Spring Security
    participant R as Resource Server
    C->>S: GET /api/orders + Bearer token
    S->>S: Verify token and build Authentication
    S->>R: Dispatch authenticated request
    R-->>C: 200 OK
    C->>S: GET /api/orders + Bearer token
    S->>S: Verify token for the new request
    S->>R: Dispatch authenticated request
    R-->>C: 200 OK
~~~

Each request is authenticated independently. A prior request succeeding does not cause the next request to be authenticated automatically if the next request lacks a token.

**Stateless does not mean the application is forbidden from using a session for any purpose.** The STATELESS policy describes how Spring Security manages SecurityContext: it does not create a session to store the context and does not use a session to retrieve authentication context. Application code, other libraries, or the servlet container can still create a session if programmed to do so. If the requirement is that an API must never produce a session at all, test both application behavior and related infrastructure.

## 3. The Four SessionCreationPolicy Values

Spring Security provides the **SessionCreationPolicy** enum with four commonly used policies:

| Policy | Does Spring Security create a session? | Does it use an existing session to obtain SecurityContext? | Common Use Cases |
| --- | --- | --- | --- |
| **ALWAYS** | Yes, always creates | Yes | Applications that explicitly require every request to have a session |
| **IF_REQUIRED** | Only when needed | Yes | Stateful web apps; the most common choice |
| **NEVER** | Does not create one itself | Yes | Does not want Security to create sessions, but accepts sessions created elsewhere |
| **STATELESS** | Does not create one to store SecurityContext | No | APIs authenticating independently with tokens |

In a Servlet configuration, pick a value in `sessionCreationPolicy(...)`:

~~~java
.sessionManagement(session -> session
    .sessionCreationPolicy(SessionCreationPolicy.ALWAYS)
)

// Alternatives:
// SessionCreationPolicy.IF_REQUIRED
// SessionCreationPolicy.NEVER
// SessionCreationPolicy.STATELESS
~~~

### 3.1. ALWAYS

Spring Security always creates an HTTP session, even when the current request does not yet need to store a SecurityContext. This can be useful for applications designed around sessions, though it increases server-side session count and management overhead.

If most requests only read public data, ALWAYS can create many unnecessary sessions. Confirm that the application genuinely needs this behavior before choosing it.

### 3.2. IF_REQUIRED

Spring Security creates a session only when a component needs to store data in it. This fits many stateful web applications: public pages may not need a session, while form login or request caching might.

Do not interpret IF_REQUIRED as "only create a session after login." CSRF tokens, request caches, application code, or other libraries can also trigger session creation depending on configuration.

### 3.3. NEVER

Spring Security does not create a session itself, yet **it still uses an existing session** to read or store SecurityContext when present. Thus, if another component already created a session and stored authentication data there, Spring Security can still use that session.

NEVER fits applications that want to prevent Spring Security from creating sessions while remaining compatible with sessions created by the application layer. It is not equivalent to STATELESS.

### 3.4. STATELESS

Spring Security neither creates a session to store SecurityContext nor reads SecurityContext from an existing session. This is the choice for stateless APIs, such as a resource server accepting bearer tokens.

In a stateless configuration, the default request cache is also handled without using an HTTP session. However, if application code manually creates a session in a controller or another filter, this policy does not stop application code from doing so.

### Distinguishing NEVER and STATELESS

This is a frequent source of confusion:

- **NEVER:** Spring Security does not create a new session, but if the request already has a session, it can still read SecurityContext from that session.
- **STATELESS:** Spring Security does not use a session to save or load SecurityContext, even if the request carries an existing session.

If the system requires each request to authenticate independently with a token, use STATELESS. If you only want Spring Security not to proactively create a session while still honoring session state created by another component, consider NEVER.

## 4. Stateful Configuration for a Web Application

The example uses Spring Boot 3.x, Spring Security 6.x, Spring MVC, and form login. The application has user alice and a profile endpoint requiring authentication.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class WebSecurityConfig {

    @Bean
    SecurityFilterChain webSecurityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public").permitAll()
                .requestMatchers("/profile").authenticated()
                .anyRequest().denyAll()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED)
            );

        return http.build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService users(PasswordEncoder encoder) {
        return new InMemoryUserDetailsManager(
            User.withUsername("alice")
                .password(encoder.encode("secret"))
                .roles("USER")
                .build()
        );
    }
}
~~~

Sample controller:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class WebController {

    @GetMapping("/public")
    String publicPage() {
        return "public";
    }

    @GetMapping("/profile")
    String profile(Authentication authentication) {
        return authentication.getName();
    }
}
~~~

In this configuration, **IF_REQUIRED** allows the application to maintain login via a session. Default form login handles POST /login and saves SecurityContext according to the configured repository. A subsequent request with the same session can access /profile.

To switch to **ALWAYS**, simply change the policy value. With **NEVER**, Spring Security does not proactively create a session; however, an existing session can still be used. With **STATELESS**, consider the authentication mechanism as well: session-based form login is generally no longer suitable for multi-request login journeys.

## 5. Testing Stateful Behavior with MockMvc

The goal is to verify that a public request does not necessarily create a session, whereas after successful login, the session holds a SecurityContext and can be used for the next request.

The test example below runs against the IF_REQUIRED configuration from section 4:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class StatefulSessionPolicyTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void publicRequestDoesNotNeedSession() throws Exception {
        MvcResult result = mockMvc.perform(get("/public"))
                .andExpect(status().isOk())
                .andExpect(content().string("public"))
                .andReturn();

        assertThat(result.getRequest().getSession(false)).isNull();
    }

    @Test
    void loginCreatesContextThatCanBeUsedOnNextRequest()
            throws Exception {
        MvcResult login = mockMvc.perform(post("/login")
                    .with(csrf())
                    .param("username", "alice")
                    .param("password", "secret"))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        MockHttpSession session =
                (MockHttpSession) login.getRequest().getSession(false);
        assertThat(session).isNotNull();

        Object saved = session.getAttribute(
                HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY);
        assertThat(saved).isInstanceOf(SecurityContext.class);
        assertThat(((SecurityContext) saved).getAuthentication().getName())
                .isEqualTo("alice");

        mockMvc.perform(get("/profile").session(session))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));
    }
}
~~~

These two tests illustrate the sample configuration's behavior. The first test assumes `/public` and related components do not create a session on their own. The second test proves that form login saved the SecurityContext and the subsequent request uses that same session.

**MockMvc does not automatically keep cookies across perform calls.** Therefore, you must capture MockHttpSession from the login request and pass it via .session(session). Without passing the session, the new request is independent and will not receive the logged-in identity.

### Testing ALWAYS

With the ALWAYS policy, you can verify that a public request creates a session:

~~~java
MvcResult result = mockMvc.perform(get("/public"))
        .andExpect(status().isOk())
        .andReturn();

assertThat(result.getRequest().getSession(false)).isNotNull();
~~~

This assertion only fits when the endpoint is not blocked earlier in the filter chain and no other configuration alters session management. It helps observe Spring Security proactively creating a session even when the endpoint does not require Authentication.

### Testing NEVER

With NEVER, a public request without an input session should not cause Spring Security to create a session if no other component needs one:

~~~java
MvcResult result = mockMvc.perform(get("/public"))
        .andExpect(status().isOk())
        .andReturn();

assertThat(result.getRequest().getSession(false)).isNull();
~~~

To test the "still uses an existing session" side, you can prepare a session containing a valid SecurityContext and pass it into the request. For example:

~~~java
import java.util.List;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;

MockHttpSession existing = new MockHttpSession();

SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(
    UsernamePasswordAuthenticationToken.authenticated(
        "alice",
        "N/A",
        List.of(new SimpleGrantedAuthority("ROLE_USER"))
    )
);

existing.setAttribute(
    HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY,
    context
);

mockMvc.perform(get("/profile").session(existing))
        .andExpect(status().isOk())
        .andExpect(content().string("alice"));
~~~

This tests the ability to read an existing session, not the login workflow. Authentication is prepared directly in the test and therefore does not verify passwords or the form login filter.

## 6. Stateless Configuration for a REST API

For APIs using JWT bearer tokens, every request must carry a token. The following example configures a resource server:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.context.NullSecurityContextRepository;
import org.springframework.security.web.savedrequest.NullRequestCache;

@Configuration
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/orders").authenticated()
                .anyRequest().denyAll()
            )
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .securityContext(context -> context
                .securityContextRepository(new NullSecurityContextRepository())
            )
            .requestCache(cache -> cache
                .requestCache(new NullRequestCache())
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
            );

        return http.build();
    }
}
~~~

The resource server needs a JWT verification source configured, such as an issuer URI or JWK Set URI, in application configuration. The example above focuses on the session policy; it does not supply signing keys or decoder configuration on its own.

API endpoint:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    @GetMapping("/api/orders")
    String orders(Authentication authentication) {
        return "orders for " + authentication.getName();
    }
}
~~~

In this configuration:

- **STATELESS** makes explicit that Spring Security does not maintain SecurityContext via HttpSession.
- **NullSecurityContextRepository** neither saves nor loads SecurityContext from the session.
- **NullRequestCache** avoids storing unauthenticated requests in the HTTP session for post-login redirects.
- **oauth2ResourceServer().jwt()** validates the bearer JWT on each request.

With a bearer token in the Authorization header, sending the token on every request is the client's responsibility. If a request is missing a token or has an invalid token, the API must reject it via the configured entry point and access denied handler.

### 6.1. Testing a Stateless API with MockMvc and jwt()

Spring Security Test provides the **jwt()** request post-processor to attach a simulated JwtAuthenticationToken to a request. You need the **spring-security-test** dependency and the corresponding resource server dependencies.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class StatelessApiSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void jwtRequestIsAuthenticatedWithoutCreatingHttpSession()
            throws Exception {
        MvcResult result = mockMvc.perform(get("/api/orders")
                    .with(jwt().jwt(token -> token.subject("alice"))))
                .andExpect(status().isOk())
                .andExpect(content().string("orders for alice"))
                .andReturn();

        assertThat(result.getRequest().getSession(false)).isNull();
    }

    @Test
    void requestWithoutJwtIsUnauthorized() throws Exception {
        mockMvc.perform(get("/api/orders"))
                .andExpect(status().isUnauthorized());
    }
}
~~~

**jwt() creates a simulated Authentication for testing**, which helps verify authorization rules and application logic once a principal is present. It does not verify real JWT signatures, token expiration, issuer, audience, or JWK connectivity. To verify the decoder and real token validation, add tests using appropriate real tokens or resource server integration tests.

The assertion that no session exists assumes the endpoint and related filters do not call getSession() themselves to create a session. If application code independently creates a session, the test will catch it; identify which component created the session rather than assuming STATELESS forbids all code from creating sessions.

## 7. Applications Combining Stateful Web and Stateless APIs

Many products have both web pages using form login and APIs for mobile or service-to-service clients. You do not have to force the entire application into a single policy. You can route requests to separate SecurityFilterChains using **securityMatcher** and **@Order** precedence.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.context.NullSecurityContextRepository;
import org.springframework.security.web.savedrequest.NullRequestCache;

@Configuration
class MixedSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated()
            )
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .securityContext(context -> context
                .securityContextRepository(new NullSecurityContextRepository())
            )
            .requestCache(cache -> cache
                .requestCache(new NullRequestCache())
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
            );

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/assets/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED)
            );

        return http.build();
    }
}
~~~

**Chain ordering is critical.** The API chain is evaluated first and matches only /api/**. Remaining requests fall through to the web chain. If no chain matches or a matcher is misconfigured, requests may receive an unexpected security configuration. Test endpoints in each zone separately.

A test suite for a mixed application should verify:

- Web pages can log in via form login and continue accessing pages with the same session.
- APIs accept valid JWTs on each request.
- APIs do not accept an Authentication simply because the client holds a web session cookie.
- Requests without credentials are rejected in both zones according to their respective entry points.
- CSRF and cookies are configured according to each zone's actual authentication mechanism.

### Note on CSRF

Do not disable CSRF simply because STATELESS is set. CSRF risk depends on how the client sends credentials. A bearer token explicitly placed by JavaScript in the Authorization header behaves differently from a cookie automatically sent by the browser. If an API uses cookies to carry authentication credentials, CSRF can still be a concern. Disable CSRF only when the authentication architecture and how browsers transmit credentials have been properly evaluated.

## 8. Reactive: WebSession and SecurityContextRepository

WebFlux applications do not use Servlet's HttpSession/MockHttpSession. The corresponding concepts are **WebSession** and **ServerSecurityContextRepository**.

- **WebSessionServerSecurityContextRepository** saves SecurityContext into WebSession to preserve login across Reactive requests.
- **NoOpServerSecurityContextRepository** does not persist SecurityContext for reuse across requests.
- **WebTestClient** together with **spring-security-test** provides mock JWT and mock user utilities for Reactive testing.

Example stateless Reactive API:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;

@Configuration
class ReactiveApiSecurityConfig {

    @Bean
    SecurityWebFilterChain reactiveApiChain(ServerHttpSecurity http) {
        return http
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance()
            )
            .authorizeExchange(exchange -> exchange
                .anyExchange().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
            )
            .build();
    }
}
~~~

For a stateful Reactive application, you can configure a WebSession-based repository:

~~~java
import org.springframework.security.web.server.context.WebSessionServerSecurityContextRepository;

http.securityContextRepository(
        new WebSessionServerSecurityContextRepository()
);
~~~

This second configuration snippet goes inside the WebFlux **SecurityWebFilterChain** builder. There is no equivalent SessionCreationPolicy enum used the Servlet way here; the repository itself determines whether SecurityContext is saved into WebSession.

Example testing a Reactive API with WebTestClient:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveStatelessSecurityTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void requestWithMockJwtCanAccessApi() {
        webTestClient.mutateWith(mockJwt().jwt(jwt -> jwt.subject("alice")))
            .get()
            .uri("/api/orders")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void aSeparateRequestWithoutJwtIsRejected() {
        webTestClient.get()
            .uri("/api/orders")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
~~~

These two requests run independently. The first request carries a simulated JWT within the test scope; the second uses the base WebTestClient without a mock JWT. The test proves that one request does not inherit the previous request's Authentication through a saved SecurityContext. As with MockMvc, **mockJwt() does not verify real token signatures**.

## 9. Common Mistakes

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Post-login web request does not recognize user | Using STATELESS, not passing the same session, or repository does not save context | Check policy, session, and SecurityContextRepository |
| API creates a session despite STATELESS | Another controller/filter/library triggers session creation | Inspect request.getSession(), request cache, and application components |
| NEVER mistaken for stateless | NEVER can still use an existing session | Send a request with a session containing a SecurityContext to verify |
| IF_REQUIRED still creates a session on public requests | CSRF, request cache, or app code needs a session | Identify which component creates the session |
| jwt() test passes but real tokens are rejected | Mock JWT skips the decoder and signature verification | Write integration tests for JwtDecoder and issuer/JWK config |
| API and web receive the same configuration | Wrong securityMatcher or @Order | Check which chain handles each URL |
| Reactive test uses MockHttpSession | Confusing Servlet stack with WebFlux | Use WebSession, WebTestClient, and Reactive repositories |
| API POST returns 403 | CSRF is enabled and request lacks a token | Verify credential mechanism; send CSRF token if endpoint requires it |

## 10. Practice Exercises

1. Run the two stateful tests in section 5. Verify that the public endpoint does not require a session and that login creates a SecurityContext in the session.
2. Change the policy to ALWAYS, call /public, and verify a session is created even though the endpoint does not need Authentication.
3. Switch to NEVER. Call the public endpoint with no session, then prepare a session containing a SecurityContext and verify the request uses the existing session.
4. Switch to STATELESS and configure a JWT resource server. Send a request with jwt() and verify no session is created; omit jwt() and verify the request is rejected.
5. Create two SecurityFilterChains for /api/** and the rest of the web app. Verify that the API does not inherit browser session login.
6. With WebFlux, try replacing NoOpServerSecurityContextRepository with WebSessionServerSecurityContextRepository and observe the difference between requests with and without WebSession.
7. If the system uses cookies for authentication, evaluate CSRF before altering protection settings.

When choosing a SessionCreationPolicy, start from how the application authenticates and maintains identity. Web apps that need login continuation typically use IF_REQUIRED; bearer-token APIs typically use STATELESS; ALWAYS and NEVER serve specific needs that must be tested explicitly. The essential evidence is actual request behavior: whether sessions are created when needed, used in the right places, and never inadvertently become an authentication source for an API designed to be stateless.
