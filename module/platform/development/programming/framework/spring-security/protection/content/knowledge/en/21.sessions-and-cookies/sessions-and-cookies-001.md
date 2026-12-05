# Session fixation and requiring identifier rotation after login

> **Chapter:** Sessions and cookies  
> **Objective:** Explain *session fixation* attacks, why the session identifier must be rotated when escalating privileges from guest to logged-in user, Spring Security's default mechanisms on **Servlet** and **Reactive WebFlux**, secure configuration, and testing with real HTTP requests.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners apply multiple layers of HTTP and browser defenses: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session/cookie protection. Beyond examples for Servlet and Reactive, the module emphasizes testing web attack scenarios and diagnosing security issues in deployment. This lesson focuses on an essential invariant: **a session identifier used while unauthenticated must not continue to grant access under an authenticated identity if an attacker could have known or controlled that identifier**.

## 1. What is session fixation?

**Session fixation** is an attack in which an attacker knows in advance or forces the victim's browser to use **a predetermined session ID**, and then waits for the victim to log in. If the application *keeps that same ID after authentication*, the attacker can reuse the known ID to access the victim's privileged session.

Unlike *session hijacking* in the common sense — trying to steal the ID of an already logged-in session — session fixation primarily aims to **control/know the ID before the privilege escalation step**. Attack conditions may include an application accepting a sender-supplied session ID, cookies being overwritten due to misconfigured domains, URLs containing the session ID, or an application/deployment vulnerability that allows cookie injection.

### Simulating a vulnerable flow

```mermaid
sequenceDiagram
    participant X as Attacker
    participant B as Victim browser
    participant S as Application
    X->>S: Create / pre-know anonymous session ID=A
    S-->>X: ID=A
    X-->>B: Force browser to use ID=A (if vulnerable)
    B->>S: POST /login + Cookie: ID=A + real credentials
    Note over S: BUG: keeps ID=A after login
    S-->>B: Login succeeds, still ID=A
    X->>S: Request private area with ID=A
    S-->>X: May be treated as authenticated user
```

The attack only succeeds if there is a **way to impose the ID** and the application accepts using that ID after the user authenticates. Not just any website can arbitrarily set a cookie for another website: cookie scope, browser policies, HTTPS, and various deployment factors limit that ability. Even so, **rotating the session ID after login** is a mandatory mitigation because overall security should never rely solely on the assumption that an attacker cannot know the ID before authentication.

### Properly protected flow

```mermaid
sequenceDiagram
    participant X as Attacker
    participant B as Victim browser
    participant S as Application
    X->>S: Knows anonymous session ID A
    X-->>B: Attempts to fixate ID=A
    B->>S: POST /login + ID=A + valid credentials
    S->>S: Authentication succeeds, rotates ID A -> B
    S-->>B: Set-Cookie: SESSION=B (or JSESSIONID=B)
    B->>S: Authenticated request, Cookie ID=B
    S-->>B: Succeeds with user privileges
    X->>S: Another request with ID=A
    S-->>X: Does not have privileges of session B
```

**Invariant to test:** after a successful login, **the new ID differs from the pre-login ID**; the old ID **must not be treated as a valid credential for the authenticated session**. With a real session store implementation, you must also verify that the old record/cookie is not mistakenly mapped to the escalated session.

## 2. How do session ID, session state, CSRF token, and cookie differ?

| Item | Role | Is it an authentication secret? |
| --- | --- | --- |
| **Session ID** | Random string identifying server-side state; browsers typically send it in a cookie. | **Yes**, it is the bearer credential of an active logged-in session; must be protected. |
| **Session attributes** | Server-side data such as shopping cart, form flow state, `SecurityContext`, CSRF token. | Depends on the data; do not automatically assume every attribute can be copied safely. |
| **`SecurityContext`** | The user's `Authentication`/authorization information in Spring Security. | Must not remain bound to the old ID in a way that lets an attacker inherit privileges. |
| **CSRF token** | Token the client must actively send to prevent cross-site request forgery using cookies. | Does not replace the session ID or authentication; has its own lifecycle. |
| **Session cookie** | Transport mechanism by which the client carries the session ID across requests, e.g., `JSESSIONID` or `SESSION`. | Requires appropriate `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`. |

Rotating the session ID using the appropriate API can **preserve the session attributes** of the same session. Therefore, **a changed session ID does not mean the CSRF token must also change**. Conversely, creating a clean new session may lose business state, shopping cart, CSRF token, or pre-login stored data. When designing/testing, separate two questions:

1. Has the **session identifier** been rotated and the old ID rejected?
2. Have **the session attributes that need to be kept or cleared** been handled according to the right strategy and access control?

Do not compare the raw CSRF token against the token rendered in HTML to guess whether the session ID changed: Spring Security 6+'s XOR handler can produce different representations even when the raw token and session have not changed.

## 3. When must the session ID be rotated?

The typical milestone is upon **successful authentication**: transitioning from an anonymous user to a logged-in account. OWASP also recommends refreshing the identifier after **a change in privilege level**, such as activating an admin account, elevating roles, switching accounts, or completing a stronger authentication mechanism in a sensitive flow.

| Event | Consider refreshing the ID? | Notes |
| --- | --- | --- |
| GET landing page before login | No privilege change yet | May not even need to create a session yet. |
| GET login page, creating session to store CSRF token | Still an anonymous session | The ID at this point **must not be allowed** to become an immutable authenticated ID. |
| **POST /login succeeds** | **Yes** | Core session fixation boundary. |
| POST /login fails | No privilege escalation | Must not grant authenticated state; rotating the ID if done is a separate policy, not a replacement for the requirement on success. |
| Role elevation, re-authentication for sensitive actions | Should be evaluated | Depends on the escalation path and application policy. |
| Logout | Must revoke authentication/session state appropriately | Logout and session fixation are related controls, not the same thing. |
| Timeout/expiry | Old ID no longer accesses authenticated state | Must test the session store policy. |

**Rotating the ID does not mean changing the password, OAuth2 access token, session timeout, or CSRF token.** A session may keep the same attributes after changing its ID, but the browser must receive and use **the new ID cookie**. For completely stateless JWT/bearer logins that do not use a server-side session for authentication, the *cookie-session fixation* surface does not apply identically; however, bearer token exposure/theft and unintended state retention remain risks.

### Standard HTTP flow to observe

```http
# Before login (illustrative; do not use this ID as a real credential)
GET /login HTTP/1.1
Host: app.example.test

HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=ANONYMOUS_A; Path=/; Secure; HttpOnly; SameSite=Lax

# After successful login
POST /login HTTP/1.1
Cookie: JSESSIONID=ANONYMOUS_A
Content-Type: application/x-www-form-urlencoded

username=alice&password=***&_csrf=CSRF_TOKEN

HTTP/1.1 302 Found
Location: /
Set-Cookie: JSESSIONID=AUTHENTICATED_B; Path=/; Secure; HttpOnly; SameSite=Lax
```

This is a **message diagram**, not a real network transcript, and `ANONYMOUS_A`/`AUTHENTICATED_B` are placeholders. With **WebFlux**, the default cookie is typically `SESSION` instead of `JSESSIONID`; the actual name depends on `WebSessionIdResolver`, the servlet container, Spring Session, and reverse proxy configuration. A login response may emit different statuses/headers; what needs verification is that **the active ID value is updated after a successful login**.

## 4. Spring Security Servlet: default fixation protection

In the **Servlet** stack using `HttpSecurity`, Spring Security has built-in **session fixation protection**. For Servlet **3.1+**, the default strategy is `changeSessionId`: it calls `HttpServletRequest.changeSessionId()`, keeping the session object and attributes while changing the ID of the current session.

Options on `SessionManagementConfigurer.SessionFixationConfigurer`:

| Strategy | How it works | Old data after login | Recommendation |
| --- | --- | --- | --- |
| **`changeSessionId()`** | Container changes the ID of the same `HttpSession`. | **Preserves** session attributes. | **Default on Servlet 3.1+**; keep it unless there is a specific requirement. |
| `migrateSession()` | Creates a new session and copies attributes from the old session. | Copies old attributes. | Use only when you understand the cost and session object lifecycle; default on older Servlet containers. |
| `newSession()` | Creates a new session, mostly keeping internal attributes needed by Spring Security. | **Does not** copy all application attributes. | Use when a clean post-login state is required and UI/state flows are handled. |
| `none()` | Does not perform fixation protection via this strategy. | Keeps the old ID unless another component protects it. | **Do not use**: may leave the application vulnerable to session fixation. |

`newSession()` does not promise a "completely empty" session: Spring Security still transfers certain required internal attributes. `migrateSession()` can also affect `HttpSessionBindingListener`, session-scoped beans, and state tied to the old session's lifecycle. Do not pick a strategy by guesswork just because a cart was lost: test the anonymous session → login flow and the stored attributes.

### 4.1. Java Servlet configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSessionSecurityConfig {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/public/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionFixation(fixation -> fixation.changeSessionId()))
            .build();
    }
}
```

Configuring `.sessionFixation(fixation -> fixation.changeSessionId())` is an **explicit declaration of the default behavior** when running on Servlet 3.1+. You do not need to add it if the correct default is already in use. `formLogin` and standard authentication filters coordinate with the session authentication strategy to apply it after a successful login.

If business requirements demand a new session:

```java
// Inside the Servlet HttpSecurity configuration, replace .sessionManagement(...) with:
.sessionManagement(session -> session
    .sessionFixation(fixation -> fixation.newSession()))
```

This is a **replacement** snippet inside the builder, not a standalone Java statement. Test shopping carts, locale, CSRF token, saved requests, business data, and session-scoped beans before using `newSession()` or `migrateSession()` in production.

### 4.2. When writing a custom login flow

If you authenticate manually in a controller and simply attach an `Authentication` to `SecurityContextHolder`, **do not assume all of form login's session authentication strategies will run automatically**. Depending on the version/configuration, you may need to invoke `SessionAuthenticationStrategy` manually **at the exact point of successful authentication**, while saving `SecurityContext` according to Spring Security's persistence model.

A common mistake is coding a "successful login" that bypasses the security components responsible for session fixation. Prefer official login mechanisms; when building a custom filter or authentication flow, test that the ID changes **over real HTTP**, not just by asserting `Authentication.isAuthenticated() == true`.

### 4.3. Events and observability

When fixation protection runs on Servlet, Spring Security publishes a `SessionFixationProtectionEvent`. With `changeSessionId`, the container may also notify `HttpSessionIdListener`; if you register both, avoid double-counting rotations or exposing session IDs in logs.

Do not routinely print `oldSessionId`/`newSessionId` to logs. For monitoring, use the event type, request/correlation ID, HTTP method, and outcome code; if session correlation is genuinely needed, use a reference token protected according to your logging policy, **never store raw session IDs**.

## 5. Spring Security Reactive: `WebSessionServerSecurityContextRepository`

WebFlux does not use `HttpServletRequest` or `HttpSession`. Its counterparts are `ServerWebExchange` and `WebSession`, which provides an asynchronous method:

```java
Mono<Void> WebSession.changeSessionId();
```

This API generates a new ID and updates the session store; when the publisher completes, `getId()` returns the new ID. Session attributes **are not cleared merely by calling `changeSessionId()`**; to destroy the session use `invalidate()`, which is a different operation.

In Spring Security WebFlux, `WebSessionServerSecurityContextRepository` is the default repository for **form login** to store `SecurityContext`. The class Javadoc confirms: **when `SecurityContext` is saved, the session ID is rotated to protect against session fixation**. It does not use Servlet's `sessionManagement().sessionFixation().changeSessionId()` API.

### 5.1. WebFlux configuration with form login

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSessionSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/login", "/csrf", "/public/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

CSRF is also enabled by default in WebFlux; `csrf(Customizer.withDefaults())` simply makes the intent explicit. When using form login with the session repository, **POST /login requires a valid CSRF token**; an initial session cookie may already exist because GET login issues the token. The critical step is that upon successful authentication, the security context is saved and the session ID changes.

### 5.2. If replacing the SecurityContext repository

`ServerHttpSecurity.formLogin(...).securityContextRepository(...)` determines where `Authentication` is **written** after form login, while `ServerHttpSecurity.securityContextRepository(...)` relates to **reading the context** via `ReactorContextWebFilter`. According to the Javadoc, these two settings **are not automatically linked** when customized.

Example forcing them to share the same default repository for illustration:

```java
import org.springframework.security.web.server.context.WebSessionServerSecurityContextRepository;

// Replacement snippet inside WebFlux ServerHttpSecurity configuration:
var contexts = new WebSessionServerSecurityContextRepository();
return http
    .securityContextRepository(contexts)                 // Read context.
    .authorizeExchange(ex -> ex
        .pathMatchers("/login", "/public/**").permitAll()
        .anyExchange().authenticated())
    .formLogin(login -> login.securityContextRepository(contexts)) // Write context.
    .csrf(Customizer.withDefaults())
    .build();
```

The lines above go **inside the bean method that already has the `http` parameter**, not as a second standalone bean. In typical applications, let the default configuration work; customize only when there is a specific need. If you replace it with `NoOpServerSecurityContextRepository` or a custom repository that **does not preserve session ID rotation**, fixation protection can no longer be assumed merely from using `@EnableWebFluxSecurity`.

A stateless repository that does not persist login sessions has a different threat model. Do not "fix" session issues by disabling persistence while the application still relies on login cookies; explicitly choose either a session or stateless architecture and test the entire authentication path.

## 6. Session cookies: enabling conditions, not a substitute for rotation

A new session identifier is only useful when the browser receives and uses **the new cookie**. Session cookies must be protected in transit, in client-side handling, and in domain/path scoping.

| Attribute / option | Role | What to avoid |
| --- | --- | --- |
| **`Secure`** | Only sends the cookie over HTTPS (subject to browser enforcement). | Allowing session cookies over plain HTTP; misconfigured TLS termination and forwarded headers. |
| **`HttpOnly`** | Prevents ordinary JavaScript from reading the session cookie via `document.cookie`. | Letting JavaScript applications read and forward the session ID directly. |
| **`SameSite=Lax` or `Strict`** | Reduces certain forms of cross-site cookie transmission. | Thinking SameSite alone solves all CSRF/session fixation; removing CSRF tokens because SameSite is enabled. |
| **`SameSite=None; Secure`** | May be needed when genuinely supporting cookies in browser-allowed cross-site contexts. | Enabling it too broadly when unnecessary; forgetting `Secure`. |
| **`Path`** | Defines which paths receive the cookie. | Cookie not being sent on endpoints requiring auth, or having an unexpectedly broad scope. |
| **`Domain`** | Defines host/subdomain scope. | Setting a parent domain arbitrarily, increasing the risk of cookie shadowing/cookie tossing from weaker subdomains. |
| **`Max-Age`, session timeout** | Defines cookie lifetime and server-side session lifetime. | Assuming an expired cookie means server state is destroyed, or vice versa. |
| **No ID in URLs** | Reduces session ID leakage via browser history, logs, `Referer`, and links. | URL rewriting such as `;jsessionid=...` or query strings containing IDs unnecessarily. |

**A cookie with `Secure`, `HttpOnly`, and `SameSite` still does not fix an application that keeps the same session ID after login.** These attributes reduce an attacker's ability to learn or impose an ID; **rotation at the privilege escalation boundary** is a separate control.

### 6.1. Servlet: configuring cookies via Spring Boot

In Spring Boot with a Servlet container, session properties can be configured via `server.servlet.session.cookie.*`:

```yaml
server:
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
        path: /
```

This is an example for **production HTTPS**. Some options may be overridden by Spring Session or another container; inspect the **actual `Set-Cookie` header** after login. Do not copy a production configuration verbatim into a plain HTTP environment and expect the cookie to work automatically. Use end-to-end HTTPS or properly configured TLS termination.

### 6.2. WebFlux: configuring CookieWebSessionIdResolver

WebFlux manages session cookies via `WebSessionIdResolver`. With `CookieWebSessionIdResolver`, you can customize it as follows:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class ReactiveSessionCookieConfig {
    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        var resolver = new CookieWebSessionIdResolver();
        resolver.setCookieName("SESSION");
        resolver.addCookieInitializer(cookie -> cookie
            .secure(true)
            .httpOnly(true)
            .sameSite("Lax")
            .path("/"));
        return resolver;
    }
}
```

Real applications can choose another name like `__Host-SESSION`, but must obey **Secure, Path=/, and no Domain** for browsers to accept the `__Host-` prefix. Do not configure two conflicting resolvers or allow the container/proxy to emit a second similarly named session cookie simultaneously.

In both Servlet and WebFlux, inspect the post-login response:

```http
HTTP/1.1 302 Found
Set-Cookie: SESSION=NEW_ID; Path=/; Secure; HttpOnly; SameSite=Lax
Location: /
```

This is a hypothetical representation for WebFlux; never send real `NEW_ID` values to telemetry. Some configurations may expire the old cookie and issue the new cookie in the same response. What matters is that **subsequent requests send the new cookie and the pre-login ID no longer maps to the logged-in session**.

### 6.3. Reverse proxies, gateways, and multiple nodes

With TLS termination at a load balancer, the application may receive internal requests over HTTP even though the browser uses HTTPS. Forwarded-header configuration must **trust only the proper proxies**; otherwise, cookie flags/redirects can be wrong. Never allow Internet clients to spoof `X-Forwarded-*` headers so the application mistakenly trusts the wrong scheme/host.

With Spring Session (for example, Redis), `changeSessionId` must also update the mapping in the **session store**. It is not enough for the response to issue a new cookie if a key holding the old ID still maps to the logged-in state. Verify multi-node session distribution, TTL, Redis access control, and invalidation of the old ID after rotation.

## 7. Servlet unit test: successful login must change the identifier

The test below uses **MockMvc** and Spring Security Test; it assumes the application has form login configured, a user `alice` with a test password, and uses the default/declared `changeSessionId()` strategy from section 4.

```java
import jakarta.servlet.http.HttpSession;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

class ServletSessionFixationTest {
    @Autowired
    MockMvc mvc;

    @Test
    void loginChangesSessionIdButPreservesExistingAttributes()
            throws Exception {
        MockHttpSession anonymousSession = new MockHttpSession();
        anonymousSession.setAttribute("cartId", "cart-for-test");
        String oldId = anonymousSession.getId();

        MvcResult result = mvc.perform(post("/login")
                .session(anonymousSession)
                .with(csrf())
                .param("username", "alice")
                .param("password", "test-password"))
            .andExpect(authenticated())
            .andReturn();

        HttpSession current = result.getRequest().getSession(false);
        assertNotNull(current);
        assertTrue(!oldId.equals(current.getId()),
            "Session ID must change after successful login");
        assertEquals("cart-for-test", current.getAttribute("cartId"));
    }
}
```

This test must run in a Spring Test context configured with MockMvc/Spring Security; you can use `@SpringBootTest` + `@AutoConfigureMockMvc` or `MockMvcBuilders.webAppContextSetup(...).apply(springSecurity())`.

**Note:** `with(csrf())` is a test post-processor that helps `POST /login` pass CSRF; it **does not authenticate** the user and does not create a new ID. Rotation is triggered when authentication actually succeeds inside the security chain. If you use `with(user("alice"))` to pre-mock an authenticated user, you may **bypass the login step and session-fixation strategy**, so do not use it as proof of fixation protection.

### Verifying the old ID requires a separate integration test

`MockHttpSession`/MockMvc uses an in-memory session object whose ID can be changed in place; the test above proves the session ID changes and attributes are preserved. It does **not** prove that an `oldId` cookie from another client is rejected by the real session store. Write an additional HTTP test against a real container/session store:

1. Create anonymous session A via GET on the login page/session-creating endpoint.
2. Keep **cookie A in test memory**, without printing it to logs.
3. Perform a real login using cookie A, verifying the response issues cookie B and `A != B`.
4. Access an authenticated-only page with **cookie B**: allowed.
5. Access the same endpoint using **cookie A** from an independent client: **must not be authenticated**.

The status when using cookie A may be a `302` redirect to login, `401`, or `403` depending on configuration; **the invariant is that it must not inherit B's identity/privileges**. Do not hardcode a single status code for every application and treat the test as broken if the response differs.

## 8. WebFlux unit test: saving context rotates the ID

For WebFlux, test the `WebSessionServerSecurityContextRepository` contract separately. This test uses `MockWebSession` and `MockServerWebExchange` to simulate the same session without sending real HTTP cookies.

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.mock.web.server.MockWebSession;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.core.context.SecurityContextImpl;
import org.springframework.security.web.server.context.WebSessionServerSecurityContextRepository;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class ReactiveSessionFixationRepositoryTest {

    @Test
    void savingSecurityContextChangesSessionId() {
        var session = new MockWebSession();
        session.getAttributes().put("cartId", "cart-for-test");
        var exchange = MockServerWebExchange.builder(
                MockServerHttpRequest.get("/"))
            .session(session)
            .build();

        String before = session.getId();
        var authentication = UsernamePasswordAuthenticationToken.authenticated(
            "alice", "N/A", AuthorityUtils.createAuthorityList("ROLE_USER"));
        var securityContext = new SecurityContextImpl(authentication);

        var repository = new WebSessionServerSecurityContextRepository();
        StepVerifier.create(repository.save(exchange, securityContext))
            .verifyComplete();

        assertTrue(!before.equals(session.getId()),
            "Must rotate session ID when saving SecurityContext");
        assertEquals("cart-for-test", session.getAttributes().get("cartId"));

        // Read context from a different exchange while still sharing the same WebSession.
        var nextExchange = MockServerWebExchange.builder(
                MockServerHttpRequest.get("/me"))
            .session(session)
            .build();

        StepVerifier.create(repository.load(nextExchange))
            .assertNext(loaded -> {
                assertNotNull(loaded.getAuthentication());
                assertEquals("alice",
                    loaded.getAuthentication().getName());
            })
            .verifyComplete();
    }
}
```

This test confirms **how the Reactive repository implements fixation protection**: when saving `SecurityContext`, `WebSession.changeSessionId()` is executed while attributes in the same session are not cleared simply because the ID changed. The test does **not** call `WebSession.changeSessionId()` manually because the repository itself must do that.

**Test limitation:** `MockWebSession` does not fully reproduce the session ID resolver, response cookies, Redis, session TTL, or requests coming from another browser. To prove the old ID is actually invalidated in a production topology, you still need HTTP tests with a real session store and cookies.

### Do not assume every `changeSessionId()` call clears state

`WebSession.changeSessionId()` only rotates the ID. `WebSession.invalidate()` is the contract that clears session storage. If the application requires clearing the cart or sensitive data on login/logout, establish an appropriate policy **outside** the ID rotation operation. Do not automatically carry all old fields over to a different account when using an account-switching login flow in the same browser.

## 9. WebTestClient: testing real login on Reactive WebFlux

The unit test in section 8 only proves repository behavior. The goal of an HTTP test is to verify the full chain: **GET issues anonymous session → POST login succeeds → Set-Cookie new ID → old session has no privileges**.

For example, the test application has a GET `/csrf` endpoint to issue tokens from `CsrfWebFilter`:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

// Package-private record, shared between the controller and tests in the same package.
record CsrfPayload(String headerName, String parameterName, String token) {}

@RestController
class TestCsrfEndpoint {

    @GetMapping("/csrf")
    Mono<ResponseEntity<CsrfPayload>> csrf(ServerWebExchange exchange) {
        Mono<CsrfToken> source =
            exchange.getAttribute(CsrfToken.class.getName());
        if (source == null) {
            return Mono.error(new IllegalStateException(
                "CSRF publisher is not present on the exchange"));
        }
        return source.map(csrf -> ResponseEntity.ok(
            new CsrfPayload(
                csrf.getHeaderName(), csrf.getParameterName(), csrf.getToken())));
    }
}
```

When integrated with the default `WebSessionServerCsrfTokenRepository`, the GET endpoint **consumes** the publisher and can initialize a session/cookie if one does not exist yet. Ensure `GET /csrf` is accessible before login. The token in the response may be **XOR-masked**; the client sends that exact token in the form POST.

### 9.1. Testing response cookies before/after login

The following snippet assumes `client` is a `WebTestClient` with **Spring Security filters** attached (e.g., bound to the application context with `.apply(springSecurity())`), has test user `alice` with password `test-password`, and uses session cookie name `SESSION`.

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.EntityExchangeResult;
import org.springframework.web.reactive.function.BodyInserters;

import static org.junit.jupiter.api.Assertions.*;

// Place inside a test class that has WebTestClient client and record CsrfPayload.
@Test
void loginRotatesWebSessionCookie() {
    EntityExchangeResult<CsrfPayload> beforeLogin =
        client.get().uri("/csrf")
            .exchange()
            .expectStatus().isOk()
            .expectBody(CsrfPayload.class)
            .returnResult();

    CsrfPayload csrf = beforeLogin.getResponseBody();
    ResponseCookie anonymousCookie =
        beforeLogin.getResponseCookies().getFirst("SESSION");

    assertNotNull(csrf);
    assertNotNull(anonymousCookie);

    var loginResponse = client.post().uri("/login")
        .cookie(anonymousCookie.getName(), anonymousCookie.getValue())
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .body(BodyInserters.fromFormData("username", "alice")
            .with("password", "test-password")
            .with(csrf.parameterName(), csrf.token()))
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectBody()
        .returnResult();

    ResponseCookie authenticatedCookie =
        loginResponse.getResponseCookies().getFirst("SESSION");
    assertNotNull(authenticatedCookie);
    assertTrue(
        !anonymousCookie.getValue().equals(authenticatedCookie.getValue()),
        "Session cookie must have a different ID after login");
}
```

**Required notes to run the example:** the test must have a Spring context, valid user/password, form login configured on the right path, and an accessible `GET /csrf` endpoint. If the application changes `WebSessionIdResolver` or the cookie name, update `SESSION` accordingly. This test does not use `mockUser()` or the `csrf()` test mutator to "fake" a login; it actually executes `POST /login`.

### 9.2. Testing that the old ID cookie is rejected and the new ID has access

Extend the post-login flow with a `GET /me` endpoint requiring `authenticated()`, returning 200 if the user is logged in:

```java
import java.security.Principal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class MeController {
    @GetMapping("/me")
    Mono<String> me(Mono<Principal> principal) {
        return principal.map(Principal::getName);
    }
}
```

Append to the end of the login test in section 9.1, after obtaining `authenticatedCookie`:

```java
client.get().uri("/me")
    .cookie(authenticatedCookie.getName(), authenticatedCookie.getValue())
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class).isEqualTo("alice");

// Do not allow the old ID cookie to inherit the newly authenticated identity.
client.get().uri("/me")
    .cookie(anonymousCookie.getName(), anonymousCookie.getValue())
    .exchange()
    .expectStatus().is3xxRedirection(); // Default form login redirects.
```

Expecting a redirect is an example for **default form login**; if the security chain uses a `ServerAuthenticationEntryPoint` returning `401` or another policy, replace the assertion with a requirement that it **does not return 200 under alice's identity**. In an HTTP integration test with a real session store, also verify that the old ID no longer maps to the authenticated state.

**Do not assert only that the ID strings differ.** A buggy implementation can generate ID B while still leaving A pointing to the authenticated session due to store/proxy/custom logic flaws. The test suite must also check that **access paths using A do not receive B's privileges**.

## 10. Real-world scenarios with logout, remember-me, and multiple devices

### 10.1. Logout

Rotating the ID at login **does not replace destroying session state on logout**. After logout, the browser must not be able to reuse the pre-logout cookie to continue accessing protected resources. Depending on the stack and logout handler, you may need to invalidate the session or clear the security context/cookies; do not only let the frontend delete the cookie on the client while forgetting server-side state.

Tests should run: real login → obtain cookie B → logout with a request carrying a valid CSRF token if using form/session → attempt `GET /me` with old B → must be rejected. Check whether any record carrying privileges remains in the session store, including under concurrent requests.

### 10.2. Remember-me and OAuth2 login

Logins via remember-me, OAuth2/OIDC, or custom authentication filters may have **a different `SecurityContext` save point** than form login. When privileges transition from anonymous to authenticated, verify that the session identifier is rotated and the context is written to the right repository. A configuration that bypasses the security chain or swaps storage can lose automatic protection.

With OAuth2/OIDC, cookies/sessions may store `state`, `nonce`, or a request cache to complete the callback; choosing a new-session strategy or clearing state at the wrong time can break the flow. **Fixation protection must be executed at the proper point after successful authentication**, without recklessly wiping the session before the callback.

### 10.3. Multiple tabs and concurrent requests

Tabs in the same browser typically share the same session cookie. When one tab logs in and receives a new ID, parallel requests already sent with the old ID may experience different outcomes depending on timing/session store. Do not "fix" this by keeping the old ID valid indefinitely in parallel: doing so defeats fixation protection.

When using a load balancer or multiple nodes, verify consistent session mapping updates; never let node A see ID B while node B still lets ID A access the new privileges. Test specifically against the deployment environment's session store, not just in-memory `MockMvc` or `MockWebSession`.

## 11. Regression test matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| SF-01 | Anonymous user receives cookie A before login | Session A has no privileges to access authenticated data. |
| SF-02 | POST login with wrong password and cookie A | Must not create an authenticated session; any new ID must also have no privileges. |
| SF-03 | POST login with right password and cookie A | **Post-login session ID differs from A**. |
| SF-04 | GET protected resource using new ID cookie B | Access granted according to the logged-in user's privileges. |
| SF-05 | GET protected resource using old ID cookie A | **Must not** be accessible under the logged-in user's identity. |
| SF-06 | Servlet `changeSessionId()` | ID changes, necessary attributes remain. |
| SF-07 | Servlet `newSession()` | ID changes, does not blindly transfer all application attributes. |
| SF-08 | WebFlux saves `SecurityContext` via `WebSessionServerSecurityContextRepository` | `WebSession` rotates ID; repository reloads the context for the current session. |
| SF-09 | WebFlux replaces with custom `ServerSecurityContextRepository` | Re-test rotation and persistence; do not assume default behavior. |
| SF-10 | Login requiring CSRF token | Missing/invalid token is blocked before authentication, even if login endpoint permits anonymous access. |
| SF-11 | Logout with cookie B | Old B can no longer be used to access protected resources. |
| SF-12 | Session expires due to TTL | Expired ID must not map back to authenticated state. |
| SF-13 | Successful login across two tabs | A tab holding the old ID does not revive the authenticated session under that ID. |
| SF-14 | Session store shared across multiple nodes | ID B is valid per policy, A has no privileges on any node. |
| SF-15 | Session cookie `Secure`/`HttpOnly`/`SameSite`, Path/Domain | Browser receives/sends cookie properly; not exposed to JavaScript or unencrypted HTTP. |
| SF-16 | User receives role elevation or sensitive re-authentication | Identifier refresh policy matches the application's privilege escalation boundary. |

**Do not use `assertNotEquals(cookieA, cookieB)` alone as the final conclusion**; verify the session store, security context, and protected endpoints. Do not use `@WithMockUser`/`mockUser()` to measure rotation because they pre-simulate `Authentication` without executing the real login flow.

## 12. Troubleshooting

| Symptom | Possible cause | How to investigate |
| --- | --- | --- |
| Login succeeds but cookie ID does not change | Custom login bypasses session strategy, custom repository doesn't rotate, `none()` config, or test didn't create an anonymous session | Check Servlet/Reactive stack, where `SecurityContext` is saved, and real HTTP requests. |
| Using `changeSessionId()` in Servlet but cart is still lost | Another component clears/migrates attributes or creates a new session | Confirm the active strategy and log events safely; test the cart attribute separately. |
| Old CSRF token causes `403` after login | Session was actually replaced, token revoked, or cookie/token out of sync with the new session | Fetch a fresh token from GET/form; do not infer solely from session ID rotation. |
| WebFlux rotates ID when saving context in unit test, but real login does not | Form login uses a custom `securityContextRepository`, or the HTTP client isn't sending the cookie | Check `FormLoginSpec.securityContextRepository` and GET/POST session cookies. |
| `SessionFixationProtectionEvent` not seen on WebFlux | That event is part of the Servlet strategy mechanism, not a required WebFlux contract | Inspect `WebSessionServerSecurityContextRepository.save`/HTTP rotation. |
| Post-login cookie loses `Secure` or is rejected by the browser | Proxy/TLS, SameSite/Path/Domain, or multiple cookies with the same name | Compare `Set-Cookie` on GET/login, forwarded-header config, and resolver. |
| New cookie ID appears, but old ID still accesses protected resources | Faulty session store mapping, out-of-sync distributed cache, custom session persistence | Test from an independent client with A/B on each node; inspect old mapping invalidation. |
| Test only uses `mockUser()` and reports valid login | Does not perform real authentication success and context save | Use POST login with valid test credentials, track Set-Cookie and GET /me. |
| After logout, old cookie still has privileges | Session/security context not revoked, or custom handler skipped cleanup | Test with the logged-out cookie and inspect real storage/session invalidation. |
| Every request gets a different session ID even without login | Code repeatedly calls `save(SecurityContext)`, session strategy/proxy refreshes ID, or cookie is lost | Observe when `save` and `Set-Cookie` occur; verify whether ID rotation is warranted. |
| Behavior changed after upgrading Spring Security/Spring Session | Context repository, Servlet/WebFlux version, or session store changed | Pin BOM versions and run matrix SF-01 through SF-16. |

**Investigation sequence:** Servlet or Reactive stack → pre-login session cookie → which filter succeeded authentication → strategy/repository saving `SecurityContext` → post-login session ID → whether new cookie is sent/received → protected routes tested with A and B → session store across nodes → cookie policy and CSRF/CORS. Only log event type, route template, status, and request ID; never log session IDs or passwords.

## 13. Hands-on exercises

1. Create a **Spring MVC + Spring Security Servlet** application with form login. Issue an anonymous session cookie, log in successfully, and use MockMvc to verify the ID changes and the cart attribute is preserved when using `changeSessionId()`.
2. Write an HTTP integration test using two clients/cookie jars: cookie A before login, cookie B after login. Verify B has access and A does not; do not print IDs/cookies to logs.
3. Switch the Servlet strategy to `newSession()` in a test environment. Inspect cart, request cache, and CSRF token; explain why you should not change strategies without regression tests.
4. Create a **Spring WebFlux** application with form login and `GET /csrf`. Write a unit test with `WebSessionServerSecurityContextRepository` verifying `save(SecurityContext)` rotates the ID while the context remains loadable.
5. Use `WebTestClient` to perform GET issuing token/cookie → POST login with CSRF token → GET /me with cookie B → GET /me with cookie A. Consider it complete only when the old ID **no longer** carries privileges.
6. Verify cookie `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, and deployment behind a reverse proxy; test logout, timeout, and multiple nodes if the system uses Spring Session.

**Self-check questions:** Why can't `HttpOnly` replace session ID rotation? Why can `changeSessionId` preserve the cart and CSRF token? Why is "new ID differs from old ID" insufficient if the old ID is still recognized by the session store? In WebFlux, which component rotates the ID when saving `SecurityContext`? Why is `mockUser()` insufficient for testing session fixation?

## 14. Summary

- **Session fixation** exploits keeping a session ID known or imposed by an attacker across the transition from anonymous to logged-in state.
- **Core protection:** rotate the session ID after successful login and ensure **the old ID has no privileges of the new session**. Consider re-issuing the ID at other privilege-escalation boundaries.
- **Servlet:** Spring Security provides `sessionManagement().sessionFixation()`, defaulting to `changeSessionId()` on Servlet 3.1+, with `migrateSession()` and `newSession()` for special cases.
- **Reactive WebFlux:** `WebSessionServerSecurityContextRepository` stores `SecurityContext` in `WebSession` and **rotates the session ID on save**. Do not copy the Servlet DSL into `ServerHttpSecurity`.
- **Cookie flags, CSRF, CORS, and CSP complement one another**; `Secure`/`HttpOnly`/`SameSite` do not fix keeping the same ID after login.
- **Tests must go beyond mocks:** compare cookies A/B and hit protected endpoints with **both the new ID and the old ID** against a real session store; also test logout, TTL, proxies, and multiple nodes.

## Official references

- [Spring Security — Servlet: Authentication Persistence and Session Management, Session Fixation](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — Servlet: SessionFixationConfigurer Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/web/configurers/SessionManagementConfigurer.SessionFixationConfigurer.html)
- [Spring Security — WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html)
- [Spring Security — WebFlux: WebSessionServerSecurityContextRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/context/WebSessionServerSecurityContextRepository.html)
- [Spring Security — WebFlux: FormLoginSpec](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/web/server/ServerHttpSecurity.FormLoginSpec.html)
- [Spring Framework — WebSession Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/WebSession.html)
- [Spring Framework — CookieWebSessionIdResolver Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/session/CookieWebSessionIdResolver.html)
- [Spring Security — MockMvc authentication testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/result-matchers.html)
- [Spring Security — Reactive authentication testing](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html)
- [Spring Boot — Servlet Session Cookie properties](https://docs.spring.io/spring-boot/reference/web/servlet.html)
- [Spring Session — Common Configurations: CookieWebSessionIdResolver](https://docs.spring.io/spring-session/reference/configuration/common.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — Web Security Testing Guide: Session Fixation](https://wstg.owasp.org/latest/10-Session_Management/03-Session_Fixation/)
