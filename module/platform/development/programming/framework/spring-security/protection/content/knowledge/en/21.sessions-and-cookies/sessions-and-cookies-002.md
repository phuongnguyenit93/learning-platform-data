# ChangeSessionIdAuthenticationStrategy in Servlet

> **Chapter:** Sessions and cookies  
> **Focus:** `ChangeSessionIdAuthenticationStrategy` in **Spring Security Servlet**: when `onAuthentication(...)` calls `HttpServletRequest.changeSessionId()`, what is preserved in `HttpSession`, how to configure it with `HttpSecurity`, handling custom authentication flows, and testing against session fixation.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners apply Spring Security's HTTP and browser protection layers, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. The module covers both Servlet and Reactive, and requires testing web attack scenarios and diagnosing security conflicts. This lesson **focuses deeply on Servlet**, without using WebFlux's `ServerHttpSecurity`/`WebSession`.

After this lesson, learners should be able to explain:

- Why an authenticated session must use a **new session ID** instead of an ID that an attacker may have known beforehand.
- How `ChangeSessionIdAuthenticationStrategy` differs from `SessionFixationProtectionStrategy` and the `migrateSession()` and `newSession()` options.
- Why **not every call to `onAuthentication(...)` rotates the ID**, especially for requests without a valid session.
- How to verify/test that **the old ID can no longer be used to inherit the privileges of the new session**, beyond merely comparing two ID strings.

## 1. The security problem: session fixation

**Session fixation** is a scenario where an attacker knows or influences a victim into using a particular session ID before logging in. If the application keeps the same ID after authentication, that ID can become a credential to access the victim's session.

For example, suppose a vulnerability allows imposing a session cookie:

```mermaid
sequenceDiagram
    participant Attacker as Attacker
    participant Victim as Victim browser
    participant Server as Application
    Attacker->>Server: Anonymous access, learns session ID=A
    Attacker-->>Victim: Exploits vulnerability to impose ID=A
    Victim->>Server: POST /login with ID=A + real credentials
    Note over Server: Vulnerable if A is kept after login
    Attacker->>Server: Reuses ID=A
    Server-->>Attacker: May grant victim's privileges
```

Defense:

```mermaid
sequenceDiagram
    participant Victim as Victim browser
    participant Server as Servlet + Spring Security
    participant Strategy as ChangeSessionIdAuthenticationStrategy
    participant Attacker as Attacker
    Victim->>Server: POST /login, cookie ID=A + valid credentials
    Server->>Strategy: onAuthentication(auth, request, response)
    Strategy->>Server: HttpServletRequest.changeSessionId()
    Note over Server: Keeps session attributes, rotates ID A -> B
    Server-->>Victim: Login succeeds, Set-Cookie ID=B
    Victim->>Server: GET /account with cookie B
    Server-->>Victim: Access granted with authenticated privileges
    Attacker->>Server: GET /account with cookie A
    Server-->>Attacker: Does not receive privileges of session B
```

Practical conditions for an attacker to impose/know a cookie do not automatically exist on every website. Factors such as `Domain`, `Path`, `Secure`, `HttpOnly`, HTTPS, reverse proxies, and subdomains affect the attack surface. **Even with tightly configured cookies, you must still refresh the identifier at the privilege escalation boundary**, because reducing the chance of ID exposure/imposition does not replace invalidating the effect of the old ID.

## 2. Role and API of `ChangeSessionIdAuthenticationStrategy`

Main class:

```java
org.springframework.security.web.authentication.session
    .ChangeSessionIdAuthenticationStrategy
```

It is a **`final class`** extending `AbstractSessionFixationProtectionStrategy`, implementing `SessionAuthenticationStrategy`. The `SessionAuthenticationStrategy` contract:

```java
// Interface signature, abbreviated.
void onAuthentication(
    Authentication authentication,
    HttpServletRequest request,
    HttpServletResponse response) throws SessionAuthenticationException;
```

Key parts to remember:

| Component | Role |
| --- | --- |
| `Authentication` | The newly authenticated identity. Not the session ID. |
| `HttpServletRequest` | Provides `getSession(false)`, `getRequestedSessionId()`, `isRequestedSessionIdValid()`, and `changeSessionId()`. |
| `HttpServletResponse` | Corresponding HTTP response, where the container can emit the new ID cookie. |
| `AbstractSessionFixationProtectionStrategy` | Coordinates session-presence checks and the `SessionFixationProtectionEvent` event. |
| `ChangeSessionIdAuthenticationStrategy` | Uses **`HttpServletRequest.changeSessionId()`** instead of manually invalidating/copying the session. |

Simplified model of how the strategy works:

```java
// PSEUDOCODE, NOT copied source.
if (request.getSession(false) == null) {
    // Normally no ID rotation needed because there is no session yet.
    // setAlwaysCreateSession(true) allows creating a session if needed.
    return;
}
if (!request.isRequestedSessionIdValid()) {
    // Cannot treat the client-supplied ID as a valid session ID needing rotation.
    return;
}
request.changeSessionId();
// Publish ID change event if an appropriate publisher is configured.
```

**More accurately:** the real implementation also checks whether the client-requested ID corresponds to the current session, manages events, and applies session creation policies. The pseudocode only illustrates learning branches, not a complete specification for reimplementing the framework.

### 2.1. What does `HttpServletRequest.changeSessionId()` do?

This is a Servlet **3.1+** API:

```java
String newId = request.changeSessionId();
```

- The container changes **the identifier of the session currently bound to the request** and returns the new ID.
- **It does not create another `HttpSession` by having the application call `invalidate()` and then `getSession()`.** The existing session and its attributes are preserved.
- The container/session manager must update recognition of the new ID for subsequent requests. The browser needs to use the new ID cookie on subsequent visits.
- In a multi-node/Spring Session environment, you must verify that the old ID's mapping **can no longer be used to access the privileged session**.

Rotating the ID **does not automatically mean rotating the CSRF token**: if the CSRF token resides in session attributes, it may be preserved by `changeSessionId()`. However, a **separate CSRF strategy in the authentication flow** may clear the token upon login; do not deduce token lifecycle solely from this class's behavior.

### 2.2. Crucial condition: does a valid session already exist?

| Request state when authentication succeeds | Behavior to understand |
| --- | --- |
| Valid anonymous session with client-supplied ID A | The strategy uses the container to change A to B. |
| No `HttpSession` | By default there is no old ID to change; the strategy does not create a session just to rotate an ID. |
| New server-created session, but client never sent a corresponding ID | Does not automatically assume that session needs fixation rotation. |
| Client sends an invalid/expired ID | Must not treat this as a valid anonymous session to elevate; the strategy may not rotate the ID. |
| Configured with `setAlwaysCreateSession(true)` | May create a session when absent; **does not turn a non-existent old ID into an ID needing rotation**. |

**Do not conclude there is a bug just because the ID "did not change" if no valid session existed before login.** A proper test must create a **real anonymous session**, ensure the login request uses that ID, and then observe the post-login ID.

### 2.3. Should `setAlwaysCreateSession(true)` be used?

`AbstractSessionFixationProtectionStrategy` provides:

```java
var fixation = new ChangeSessionIdAuthenticationStrategy();
fixation.setAlwaysCreateSession(true);
```

This option lets the strategy **create a session when one does not yet exist**, serving special stateful needs. It is **not a requirement** to protect an existing anonymous session, and it can increase the number of sessions created in the system. In standard configurations, **keep the default** unless there is a specific requirement.

## 3. Why is this the default strategy on Servlet 3.1+?

According to the Spring Security Servlet reference, `changeSessionId()` is the default choice when the container supports Servlet 3.1 or higher. It avoids destroying/recreating the session and avoids copying all attributes as older strategies did.

| Option in `HttpSecurity.sessionManagement` | Main operation | Session attributes after login |
| --- | --- | --- |
| **`changeSessionId()`** | Container changes the ID of the **same session**. | Preserves existing attributes. |
| `migrateSession()` | Invalidates old session, creates new session, and transfers attributes. | Copies attributes; may trigger binding lifecycle callbacks. |
| `newSession()` | Creates a new session without transferring most application state. | Internal attributes needed by Spring Security may still be preserved. |
| `none()` | Does not perform session fixation protection in this strategy. | May keep the old ID after authentication; **dangerous without an alternative defense**. |

The default on Servlet containers older than 3.1 (in historical Spring Security lines) was `migrateSession()`. In modern `jakarta.servlet.*` environments, still make sure the container implements the `changeSessionId()` API.

### 3.1. Why not use `newSession()` just to be "safer"?

The minimum fixation-prevention goal is **not reusing an already-known ID** after privilege escalation. Creating a clean new session is also a decision to **migrate/wipe application state**. It can lose the shopping cart, redirect targets, temporary settings, form state, or session-scoped beans. Sometimes that is desirable, but it must be tested separately.

With `changeSessionId()`, if an anonymous session's cart is preserved after login, **that is normal behavior**. In a system where users might switch accounts in the same browser, preserving state may require an additional cleanup policy — the ID-rotation class **does not inspect the sensitivity of each attribute on its own**.

### 3.2. Difference from `SessionFixationProtectionStrategy`

`SessionFixationProtectionStrategy` implements the older approach via **`HttpSession.invalidate()` followed by creating a new session**. While transferring attributes, objects implementing `HttpSessionBindingListener` or session-scoped beans may receive unbind/bind callbacks and cause unintended side effects.

`ChangeSessionIdAuthenticationStrategy` **does not rely on migrating attributes** to preserve data, because it keeps the very session managed by the container. Do not call `setMigrateSessionAttributes(...)` on this class: the migration API belongs to the other strategy.

## 4. Proper configuration in `HttpSecurity`

With Spring Security Servlet, use `SecurityFilterChain` and `HttpSecurity`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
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

The `sessionFixation(fixation -> fixation.changeSessionId())` snippet explicitly expresses the default behavior on Servlet 3.1+. This configuration **does not require creating a `ChangeSessionIdAuthenticationStrategy` bean yourself**, because Spring Security's DSL already selects and wires the required strategy into the appropriate authentication mechanism.

**CSRF remains enabled by default** with form login. If GET on the login page created a session/CSRF token beforehand, **POST /login** must submit a valid token; `permitAll()` only governs authorization and does not exempt CSRF.

Changing strategies (must be evaluated before use):

```java
// Replacement snippet inside HttpSecurity builder:
.sessionManagement(session -> session
    .sessionFixation(fixation -> fixation.newSession()))

// NOT RECOMMENDED, unless there is independent fixation defense:
.sessionManagement(session -> session
    .sessionFixation(fixation -> fixation.none()))
```

These are **mutually exclusive alternatives**; do not register multiple conflicting `sessionFixation` options in the same chain.

## 5. When the strategy is called in the login flow

The name `onAuthentication(...)` can be misleading: it is **not a Servlet filter running on every request**. It is invoked by the authentication mechanism at the moment **a new authentication succeeds**.

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as UsernamePasswordAuthenticationFilter
    participant AM as AuthenticationManager
    participant SA as SessionAuthenticationStrategy
    participant SR as SecurityContextRepository
    B->>F: POST /login + credentials + cookie A + CSRF token
    Note over F: CsrfFilter has verified the unsafe request
    F->>AM: authenticate(...)
    alt Invalid credentials
        AM-->>F: AuthenticationException
        F-->>B: Failure handler, no privilege escalation
    else Success
        AM-->>F: Authenticated Authentication
        F->>SA: onAuthentication(auth, request, response)
        SA->>SA: changeSessionId, ID A -> B (if valid session exists)
        F->>SR: saveContext(context, request, response)
        F-->>B: Success handler + cookie B as appropriate
    end
```

`SessionAuthenticationStrategy` is typically invoked **after credentials are authenticated** and **before saving `SecurityContext`/completing the success handler**. With standard mechanisms, the framework coordinates this; custom code must implement an equivalent sequence.

### 5.1. Important change since Spring Security 6

In Spring Security 5, `SessionManagementFilter` often detected new authentications and triggered `SessionAuthenticationStrategy`. Starting with **Spring Security 6**, the default configuration does not rely on `SessionManagementFilter` reading the session on every request: **the authentication mechanism itself** is responsible for calling the strategy.

Consequences:

- Standard form login still performs session fixation protection as configured.
- Custom-written authentication filters/controllers **must not assume `SessionManagementFilter` will automatically detect authentication and rotate the ID**.
- The DSL method `sessionManagement(...).sessionAuthenticationStrategy(...)` is not the recommended configuration approach in the Spring Security 6+ model. For a custom mechanism, wire the strategy **into the mechanism itself** or call it exactly once at the point of successful authentication.
- Do not call the strategy on every request that already has a `SecurityContext`; continuously rotating IDs destabilizes cookies and can cause race conditions.

### 5.2. Ordering matters when composing multiple session strategies

A system limiting concurrent sessions may use `CompositeSessionAuthenticationStrategy`. Common order:

1. `ConcurrentSessionControlAuthenticationStrategy`: checks whether the user is still allowed to open another session.
2. **`ChangeSessionIdAuthenticationStrategy`**: rotates the ID for fixation protection.
3. `RegisterSessionAuthenticationStrategy`: registers the new session in the registry.

If you register the session in the registry **before** rotating the ID, the registry may store the old ID. If you rotate the ID **before** checking the concurrent-session limit, you may unnecessarily mutate the session for an authentication that gets rejected. Therefore, use the framework's configuration/strategy unless there is a specific reason to assemble it manually.

An illustrative composite (requires a properly configured `SessionRegistry`):

```java
import java.util.List;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.security.web.authentication.session.ChangeSessionIdAuthenticationStrategy;
import org.springframework.security.web.authentication.session.CompositeSessionAuthenticationStrategy;
import org.springframework.security.web.authentication.session.ConcurrentSessionControlAuthenticationStrategy;
import org.springframework.security.web.authentication.session.RegisterSessionAuthenticationStrategy;
import org.springframework.security.web.authentication.session.SessionAuthenticationStrategy;

SessionAuthenticationStrategy buildStrategy(SessionRegistry registry) {
    return new CompositeSessionAuthenticationStrategy(List.of(
        new ConcurrentSessionControlAuthenticationStrategy(registry),
        new ChangeSessionIdAuthenticationStrategy(),
        new RegisterSessionAuthenticationStrategy(registry)
    ));
}
```

This is a **sketch for a custom authentication mechanism**, not an extra configuration requirement when standard form login already has session management. `SessionRegistry` must match how the system stores and expires sessions. Adding session concurrency limits also requires proper expired-session/logout event handling; the three lines above are not a complete concurrency configuration.

## 6. Custom authentication flows: must actively call the strategy

An application using standard form login usually does not need to touch `ChangeSessionIdAuthenticationStrategy` directly. However, if the application builds a custom login endpoint, custom authentication filter, or non-standard login mechanism, successful authentication **does not automatically guarantee** the session strategy was invoked.

The code below illustrates the **sequence** for a custom Servlet endpoint:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.ResponseEntity;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.authentication.session.SessionAuthenticationStrategy;
import org.springframework.security.web.context.SecurityContextRepository;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CustomSessionLoginController {

    private final AuthenticationManager authenticationManager;
    private final SessionAuthenticationStrategy sessionStrategy;
    private final SecurityContextRepository contextRepository;

    CustomSessionLoginController(
            AuthenticationManager authenticationManager,
            SessionAuthenticationStrategy sessionStrategy,
            SecurityContextRepository contextRepository) {
        this.authenticationManager = authenticationManager;
        this.sessionStrategy = sessionStrategy;
        this.contextRepository = contextRepository;
    }

    @PostMapping("/auth/session")
    ResponseEntity<Void> signIn(
            @RequestParam String username,
            @RequestParam String password,
            HttpServletRequest request,
            HttpServletResponse response) {

        Authentication authentication = authenticationManager.authenticate(
            UsernamePasswordAuthenticationToken.unauthenticated(
                username, password));

        // After authentication succeeds and before saving SecurityContext.
        sessionStrategy.onAuthentication(authentication, request, response);

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);
        contextRepository.saveContext(context, request, response);

        return ResponseEntity.noContent().build();
    }
}
```

This is a **learning pattern**, not a drop-in replacement for every capability of `UsernamePasswordAuthenticationFilter`. With Spring Security 6+, saving `SecurityContext` generally must be invoked **explicitly** in custom mechanisms. You must add complete authentication failure handling, brute-force protection, CSRF for `POST /auth/session`, safe logging, session concurrency limits, security context lifecycle, and end-to-end tests before production use.

Example beans so the controller parameters can be injected (illustrative; requires an application-appropriate `AuthenticationManager`):

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.authentication.session.ChangeSessionIdAuthenticationStrategy;
import org.springframework.security.web.authentication.session.SessionAuthenticationStrategy;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;
import org.springframework.security.web.context.SecurityContextRepository;

@Configuration
class CustomSessionLoginSupport {

    @Bean
    SessionAuthenticationStrategy customLoginSessionStrategy() {
        return new ChangeSessionIdAuthenticationStrategy();
    }

    @Bean
    SecurityContextRepository customLoginContextRepository() {
        return new HttpSessionSecurityContextRepository();
    }
}
```

In `HttpSecurity`, you must permit unauthenticated requests to `/auth/session` **at the authorization layer** (without disabling CSRF):

```java
// Part of authorizeHttpRequests(...):
.requestMatchers("/auth/session", "/login", "/public/**").permitAll()
```

**Important limitation:** `HttpSessionSecurityContextRepository` in the example saves the context for subsequent requests; a custom application might already configure `DelegatingSecurityContextRepository` or another security context repository. Coordinate with the exact repository **read by the security chain** to avoid a login response succeeding while the next request reverts to anonymous. If using a composite session strategy, do not inject only a bare `ChangeSessionIdAuthenticationStrategy` and inadvertently drop concurrent-session limits or CSRF token cleanup.

### 6.1. Common mistakes when calling in the wrong order

| Practice | Risk |
| --- | --- |
| Calling `onAuthentication` **before** verifying the password | May rotate the ID even if login fails; blurs the authentication boundary. |
| Only calling `SecurityContextHolder.setContext(...)` without saving to repository | Subsequent requests do not restore authentication or have unexpected lifecycles. |
| Saving `SecurityContext` but forgetting to call the strategy in custom login | The elevated session may retain the pre-login ID, creating a fixation risk. |
| Calling the strategy twice, once in a controller and once in a filter | Unnecessary ID rotation; can break cookies/registry/request cache. |
| Calling `request.changeSessionId()` on every authenticated request | No longer protection at the privilege-escalation point; causes cookies to churn and race conditions. |
| Disabling CSRF on `POST /auth/session` to avoid `403` | Opens login CSRF risk; handle form/CSRF tokens properly instead. |

**Prefer Spring Security's standard authentication filters.** Build custom login controllers/filters only when there is a clear business requirement and comprehensive test coverage for security context, session, CSRF, cookie, and logout behavior.

## 7. Direct unit testing of `ChangeSessionIdAuthenticationStrategy`

To verify the class contract without a server, you can use `MockHttpServletRequest`, `MockHttpServletResponse`, and `MockHttpSession` from `spring-test`. **You must simulate the ID sent by the client and that ID's valid status**; if you only attach `MockHttpSession` without setting the requested session ID, the test may not enter the rotation branch.

Assuming JUnit 5 + `spring-security-web` + `spring-test`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.web.authentication.session.ChangeSessionIdAuthenticationStrategy;

import static org.junit.jupiter.api.Assertions.*;

class ChangeSessionIdStrategyTest {

    private Authentication authenticatedUser() {
        return UsernamePasswordAuthenticationToken.authenticated(
            "alice", "N/A",
            AuthorityUtils.createAuthorityList("ROLE_USER"));
    }

    private MockHttpServletRequest requestWithExistingSession(
            MockHttpSession session) {
        var request = new MockHttpServletRequest("POST", "/login");
        request.setSession(session);
        request.setRequestedSessionId(session.getId());
        request.setRequestedSessionIdValid(true);
        request.setRequestedSessionIdFromCookie(true);
        return request;
    }

    @Test
    void rotatesIdButRetainsSessionAndAttributes() {
        var session = new MockHttpSession();
        session.setAttribute("cartId", "cart-42");
        var request = requestWithExistingSession(session);
        var response = new MockHttpServletResponse();
        String oldId = session.getId();

        var strategy = new ChangeSessionIdAuthenticationStrategy();
        strategy.onAuthentication(authenticatedUser(), request, response);

        assertNotEquals(oldId, session.getId());
        assertSame(session, request.getSession(false));
        assertEquals("cart-42", session.getAttribute("cartId"));
    }

    @Test
    void noExistingSessionDoesNotCreateOneByDefault() {
        var request = new MockHttpServletRequest("POST", "/login");
        var response = new MockHttpServletResponse();
        var strategy = new ChangeSessionIdAuthenticationStrategy();

        assertNull(request.getSession(false));
        strategy.onAuthentication(authenticatedUser(), request, response);
        assertNull(request.getSession(false));
    }

    @Test
    void invalidRequestedSessionIdIsNotTreatedAsExistingSession() {
        var session = new MockHttpSession();
        var request = requestWithExistingSession(session);
        request.setRequestedSessionIdValid(false);
        var response = new MockHttpServletResponse();
        String before = session.getId();

        new ChangeSessionIdAuthenticationStrategy()
            .onAuthentication(authenticatedUser(), request, response);

        assertEquals(before, session.getId());
    }
}
```

Test 1 verifies the exact property of **rotating the ID while retaining attributes of the same `HttpSession`**. Test 2 verifies that by default a session is not created automatically. Test 3 illustrates the invalid client-ID branch; do not use this result to claim a real login is insecure because a **new** session created afterward inherently receives a server-generated ID.

### 7.1. Testing `setAlwaysCreateSession(true)`

When you want to verify the option inherited from the superclass:

```java
@Test
void alwaysCreateSessionCanCreateSessionIfAbsent() {
    var request = new MockHttpServletRequest("POST", "/login");
    var response = new MockHttpServletResponse();
    var strategy = new ChangeSessionIdAuthenticationStrategy();
    strategy.setAlwaysCreateSession(true);

    assertNull(request.getSession(false));
    strategy.onAuthentication(authenticatedUser(), request, response);

    assertNotNull(request.getSession(false));
}
```

Place this method inside the `ChangeSessionIdStrategyTest` class above. It demonstrates **creating a session when none exists yet**, not asserting that a pre-login session ID was rotated. From a fixation-protection perspective, what matters is preventing an **attackable old ID** from inheriting authenticated state.

### 7.2. Limitations of unit tests with MockHttpSession

`MockHttpServletRequest.changeSessionId()` calls `MockHttpSession.changeSessionId()` when using a mock session. It helps verify class behavior, but **does not produce HTTP `Set-Cookie` headers matching a real container/session store**. This unit test also does not confirm that the old session ID was removed from Tomcat/Jetty/Redis storage.

To conclude that the application prevents fixation in a production topology, you still need HTTP tests following: **cookie A before login → cookie B after login → B has privileges while A does not**.

## 8. MockMvc: testing rotation in Spring Security login

Unlike unit tests calling the strategy manually, **MockMvc** runs the Spring Security filter chain and a real `POST /login` with test credentials. Example for a Spring Boot **3.x** + JUnit 5 + Spring Security Test application; adjust test annotation packages if using another Spring Boot line.

```java
import jakarta.servlet.http.HttpSession;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@SpringBootTest
@AutoConfigureMockMvc
class FormLoginFixationIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void authenticationRotatesIdAndKeepsCart() throws Exception {
        var anonymous = new MockHttpSession();
        anonymous.setAttribute("cartId", "cart-42");
        String before = anonymous.getId();

        MvcResult result = mvc.perform(post("/login")
                .session(anonymous)
                .with(request -> {
                    // Simulate a valid anonymous session ID from the browser.
                    request.setRequestedSessionId(before);
                    request.setRequestedSessionIdValid(true);
                    return request;
                })
                .with(csrf())
                .param("username", "alice")
                .param("password", "test-password"))
            .andExpect(authenticated())
            .andReturn();

        HttpSession after = result.getRequest().getSession(false);
        assertNotNull(after);
        assertNotEquals(before, after.getId());
        assertEquals("cart-42", after.getAttribute("cartId"));
    }
}
```

**Run conditions:** the application context must have form login at `/login`, a user `alice`/`test-password` in the test authentication source, and no custom security chain excluding that path. `with(csrf())` supplies a **valid mock token for the test request**, not a mechanism that creates a new session ID. `.with(request -> ...)` simulates a browser that has sent a valid session ID, avoiding discrepancies where the mock does not automatically supply full cookie/session state like a servlet container.

**Avoid `.with(user("alice"))` or `@WithMockUser` for rotation tests.** They pre-populate an authenticated test context; they **do not necessarily run the login success step** and `SessionAuthenticationStrategy`. A test checking an authenticated user does not equate to testing fixation protection.

### 8.1. Testing failed login

You should have a parallel test for `POST /login` with a wrong password, ensuring no authenticated state appears. Do not necessarily assert that every mechanism preserves the exact same ID on failure: a configuration might change the session for other reasons. **The invariant to preserve is no privilege escalation on failed authentication**; rotation on success must still be verified separately.

### 8.2. Why MockMvc is not enough

MockMvc is not forced to use a real Servlet container/Redis mapping from session ID → state. Therefore `assertNotEquals(before, after.getId())` does not guarantee the old ID is invalid across the whole system. A buggy custom session store implementation can still issue a new ID while **the old ID continues to point to the privileged state**.

You must have integration tests issuing real cookies against the active container/session store. When proxies, Spring Session, or a cluster are involved, route the same request flow through those components.

## 9. HTTP integration test: old ID excluded from the authenticated session

A complete session fixation test needs two perspectives:

1. **Legitimate browser**: logs in with anonymous session A and receives new cookie B. Uses B to successfully access a page requiring authentication.
2. **Independent client holding the old ID**: continues trying to call the authenticated page with A. The server **must not** grant A the privileges of B, even though the user logged in successfully.

Example HTTP flow (dummy values, not a guide for stealing sessions):

```http
# 1. Create pre-login session, e.g., GET form and CSRF token.
GET /login HTTP/1.1
Host: app.example.test

HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=ANONYMOUS_A; Path=/; Secure; HttpOnly

# 2. Client sends A back, along with valid credentials + CSRF token.
POST /login HTTP/1.1
Host: app.example.test
Cookie: JSESSIONID=ANONYMOUS_A
Content-Type: application/x-www-form-urlencoded

username=alice&password=example-only&_csrf=VALID_TOKEN

HTTP/1.1 302 Found
Set-Cookie: JSESSIONID=AUTHENTICATED_B; Path=/; Secure; HttpOnly
Location: /

# 3. Legitimate client uses B.
GET /me HTTP/1.1
Cookie: JSESSIONID=AUTHENTICATED_B

HTTP/1.1 200 OK

# 4. Another client tries using old A.
GET /me HTTP/1.1
Cookie: JSESSIONID=ANONYMOUS_A

HTTP/1.1 302 Found
Location: /login
```

`ANONYMOUS_A` and `AUTHENTICATED_B` are placeholders; `VALID_TOKEN` is just a sample token. The example uses `JSESSIONID` — the common default cookie in Servlet containers — though Spring Session/configuration may use a different name. The response for the old ID may be a `302` redirect, `401`, or `403` depending on the security chain: **the invariant is not returning authenticated content under alice's identity**.

### 9.1. How to design the test without leaking session IDs

A test using `@SpringBootTest(webEnvironment = RANDOM_PORT)` can use HTTP clients that do not share or merge cookie jars between two simulated browsers. Mental model:

```text
browserA = HTTP client with its own cookie jar
browserB = HTTP client with its own cookie jar

GET  /login            via browserA -> receives cookie A + CSRF token
POST /login            via browserA with A + token -> succeeds, receives cookie B
GET  /me               via browserA with B -> matches username alice
GET  /me               via browserB using only old A -> not authenticated
```

This is a **test scenario**, not verbatim runnable statements. Never write cookie A/B values into logs, screenshots, assertion failures, or test reports; assert only **cookie presence/absence**, **ID A differs from B**, and **access outcome**. If the logging framework automatically prints `Cookie` headers, configure sensitive-data masking.

In particular, `MockHttpSession` can mutate its ID inside the object without fully simulating the container removing the mapping from A. Thus **testing against a real container** must follow unit/MockMvc tests, especially if the application uses Spring Session (Redis/JDBC).

### 9.2. When does a test need to create a session before login?

A completely sessionless landing page GET might not emit `JSESSIONID`. In that case no ID A exists to rotate, and a "must return a different cookie" test starts from a false premise. You should use a **login-page GET that creates a session** (for example, to hold a CSRF token or request cache), verify the response actually emits cookie A, and only then issue POST login.

If the system is designed for completely stateless login, test risks under the bearer-token/OAuth2 model rather than forcing cookie-login session fixation assertions. Still, some OAuth2/OIDC flows use sessions for `state`/`nonce` and must evaluate that state separately.

## 10. `SessionFixationProtectionEvent` and `HttpSessionIdListener` events

When Spring Security performs rotation, the framework can publish a `SessionFixationProtectionEvent` via the application context. The event API exposes `getOldSessionId()` and `getNewSessionId()`, but **you should not write them to logs**. When using `HttpServletRequest.changeSessionId()`, the Servlet container also notifies `HttpSessionIdListener` (if registered).

| Event | Source | Important notes |
| --- | --- | --- |
| `SessionFixationProtectionEvent` | Spring Security's session fixation strategy when changing the ID and an event publisher is present. | Use for counting events; avoid logging old/new IDs. |
| `HttpSessionIdListener.sessionIdChanged(...)` | Servlet container when a session ID is changed. | May fire **for the same rotation** as Spring Security's event. |
| Authentication success event | Success of an authentication mechanism, depending on publisher. | Not every authentication success proves the session ID changed. |
| Logout/session destroyed event | Logout mechanism, session listener, or Spring Session store. | Not a rotation event; verify end-of-lifecycle separately. |

Example listener that only counts rotations (without revealing IDs):

```java
import java.util.concurrent.atomic.LongAdder;
import org.springframework.context.event.EventListener;
import org.springframework.security.web.authentication.session.SessionFixationProtectionEvent;
import org.springframework.stereotype.Component;

@Component
class SessionRotationMetrics {

    private final LongAdder rotations = new LongAdder();

    @EventListener
    public void onRotation(SessionFixationProtectionEvent event) {
        rotations.increment();
        // Do not log event.getOldSessionId() or getNewSessionId().
    }

    long count() {
        return rotations.sum();
    }
}
```

This is a conceptual observability example; production systems typically use a metrics backend instead of an in-memory counter. The Spring Security event is published only when the strategy is configured with an appropriate publisher; **do not assume a manually instantiated strategy in a unit test always emits events**. If you use both `SessionFixationProtectionEvent` and `HttpSessionIdListener`, avoid double-counting the same ID change.

**Do not subclass `ChangeSessionIdAuthenticationStrategy` to add events/behavior:** the class is `final`. To change logic, compose another `SessionAuthenticationStrategy` or observe with an appropriate listener, after evaluating impacts on the full authentication flow.

## 11. Coordinating with cookies, CSRF, HTTPS, and the session store

`ChangeSessionIdAuthenticationStrategy` protects **the privilege escalation moment**. It does not solve all other session/cookie threats; configurations in the `SPRING_SECURITY_HTTP_PROTECTION` module still need to work in concert.

### 11.1. Cookies must be properly protected

| Condition | Effect | What not to misunderstand |
| --- | --- | --- |
| `Secure` | Browser sends cookie only over HTTPS per browser support rules. | HTTPS does not make keeping the old ID after login safe. |
| `HttpOnly` | Reduces ability of same-origin JavaScript to read the session cookie. | Does not prevent every form of ID theft or imposition. |
| `SameSite=Lax` / `Strict` | Reduces certain cross-site cookie-sending scenarios. | Does not replace CSRF tokens or rotation. |
| Narrow `Path` and `Domain` | Limits cookie scope; reduces risk of weaker subdomains setting cookies. | Misconfigured scope can still cause cookie tossing/shadowing. |
| `Max-Age` and server timeout | Limits how long a session remains usable. | Does not replace invalidating the old ID **immediately at login**. |
| HTTPS/HSTS | Protects cookie transport; HSTS reduces downgrades in supporting browsers. | Requires trusted proxy/forwarded headers to avoid wrong schemes/cookies. |

Example configuration in Spring Boot with a Servlet container, suitable for HTTPS environments:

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

When using Spring Session or a proxy, the final configuration may be altered. Check the **actual `Set-Cookie`** on pre/post-login responses rather than relying solely on YAML. Do not configure wildcard `Domain` attributes that let untrusted subdomains set cookies for the active origin.

### 11.2. Must the CSRF token change along with the session ID?

**No.** `changeSessionId()` keeps the same `HttpSession` and attributes, so an old raw CSRF token may remain in the session. However, Spring Security includes `CsrfAuthenticationStrategy` to **clear the CSRF token when a new authentication succeeds** in flows configured with that strategy. As a result, the token may change after login **because of the CSRF strategy**, not because `ChangeSessionIdAuthenticationStrategy` clears the token itself.

Behavior to test:

1. GET login form → obtain CSRF token and session cookie A.
2. POST login with the right token → Spring Security authenticates and rotates ID A → B.
3. After login, GET a fresh form/token endpoint under session B → receive the token published by the server.
4. POST a state-changing request with cookie B + current token → passes CSRF.
5. If the old token was cleared, the old form must be reloaded; do not send a raw repository token in place of the request handler's masked token.

When the browser stores a separate `XSRF-TOKEN` cookie, also check the client's raw/masked strategy. Since Spring Security 6, the XOR CSRF handler can use masked tokens, so an HTML token differing from the raw token does not prove the session ID changed.

### 11.3. Distributed session stores and containers

When using Spring Session (Redis/JDBC) or a clustered Servlet container:

- Confirm the new session ID B is honored across **all nodes** after login.
- Confirm the old ID A **can no longer read the authenticated `SecurityContext`** from any node.
- Test concurrent requests during the A → B transition; do not keep A valid indefinitely to avoid transient errors.
- Configure TTL/expiry and logout clearly; rotation only changes the ID and does not decide total session lifetime.
- Never embed session IDs into URLs, analytics, exception messages, or unprotected database queries.

A system can pass unit tests/mocks and still fail at the gateway/session store because the old ID remains an alias. That is why HTTP integration tests must run against **the real session storage architecture**.

## 12. Other scenarios: remember-me, OAuth2, logout, and privilege elevation

| Scenario | Assessment |
| --- | --- |
| **Standard form login** | Spring Security handles session fixation per configuration; test old/new IDs. |
| **Custom authentication filter/controller** | Must actively ensure the strategy is called once on new authentication success and the context is saved properly. |
| **Remember-me auto-login** | Can change `Authentication` at a point outside form login; verify which mechanism triggers the session strategy. |
| **OAuth2/OIDC login** | Callback flow and security context persistence have their own mechanisms; test ID before/after success and proper `state`/`nonce` retention. |
| **Role elevation or re-authentication** | Treat as a privilege-escalation boundary and evaluate whether to rotate the ID per policy. |
| **Logout** | Must revoke authenticated state and cookie/session properly; rotation at login does not replace invalidation at logout. |
| **Bearer-token-only API with `SessionCreationPolicy.STATELESS`** | No authenticated cookie session under the same model; do not mechanically apply cookie-ID tests. |

If a new authentication does not use form login, do not assert that Spring Security automatically invokes `ChangeSessionIdAuthenticationStrategy` for **every** mechanism. Depending on the mechanism, check or explicitly code when the context is created/saved, when the session strategy applies, and which session store is used.

**Logout** should be an unsafe request with a CSRF token when the application uses sessions/cookies. After logout, try old cookie B against a protected resource and ensure user privileges are no longer accessible. Do not merely delete the cookie on the frontend while leaving `SecurityContext` alive in the server-side session.

## 13. Regression test matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| F01 | New authentication request with valid session A | Strategy rotates A to B. |
| F02 | `cartId` attribute held before login | After `changeSessionId`, the attribute still exists. |
| F03 | No session before auth | By default the strategy does not create a session just to rotate. |
| F04 | `setAlwaysCreateSession(true)` | Can create a session if none existed initially. |
| F05 | Client sends an invalidated requested session ID | Does not elevate based on invalid ID; does not treat it as session A to rotate. |
| F06 | Form login with right password and CSRF token | Security chain completes authentication; new ID B differs from A. |
| F07 | Form login with wrong password | No authenticated state appears. |
| F08 | GET protected resource with B | Access granted with logged-in user's privileges. |
| F09 | GET protected resource with old A | No access under the post-login user's privileges. |
| F10 | `newSession()` instead of `changeSessionId()` | Separately test attributes to keep/discard. |
| F11 | Custom login calls strategy then saves context | ID is rotated; subsequent requests restore authentication. |
| F12 | Custom login omits strategy call | Test detects no guarantee of ID change if A existed. |
| F13 | Composite concurrent strategy | Checks limit before rotation; registry receives the new ID. |
| F14 | Spring event + Servlet listener | No double counting and no raw session ID logging. |
| F15 | CSRF token revoked after login | Client fetches fresh token; safe/state-changing POSTs work properly. |
| F16 | Logout using session B | Old cookie B no longer carries user privileges. |
| F17 | Reverse proxy + HTTPS | Cookie has proper flags; browser uses the new ID. |
| F18 | Multi-node Spring Session/Redis | A is invalid on all nodes; B is accepted per policy. |
| F19 | Two tabs and concurrent requests | Old ID is not allowed to continue representing the escalated session. |
| F20 | Session expired then login | New session gets a secure ID; expired mapping is never reused. |

Do not just assert `oldId != newId`. For requests using the old cookie, verify **they are no longer authenticated with the new identity** and cannot read private resources. For failed requests, also verify no unintended business data mutations occurred.

## 14. Diagnosing common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Login succeeds but session ID does not change | No valid anonymous session existed, custom login skipped the strategy, or `none()` is enabled | Inspect pre-login session A, authentication mechanism, and `sessionFixation` DSL. |
| Unit test on `onAuthentication` does not rotate ID | Mock request did not set `requestedSessionId`/`requestedSessionIdValid`, failing preconditions | Set simulated client ID properly; test the no-session branch separately. |
| New ID issued, yet cookie A still accesses authenticated resources | Session store/proxy retains an alias from A to authenticated state | Run HTTP tests with two clients A/B; check mapping updates and caches. |
| `cartId` lost after login using `changeSessionId` | Another listener/handler cleared state, or `newSession()` is actually active | Confirm the running strategy; trace attributes without exposing secrets. |
| Login succeeds, then next request is anonymous | Custom flow omitted `saveContext(...)` or used a different repository than the reading filter | Align `SecurityContextRepository` between authentication mechanism and security chain. |
| Post-login cookie is not sent by browser | `Secure`/HTTP mismatch, `SameSite`, `Path`/`Domain`, proxy forwarded headers, or duplicate cookie names | Inspect response `Set-Cookie` and request `Cookie` without logging secret values. |
| Only OAuth2/custom filter login fails to rotate ID | Authentication mechanism does not invoke session strategy | Attach strategy to the appropriate mechanism; test real login. |
| Session ID rotates continuously | Strategy is called on every request or context save repeats | Invoke only at new authentication success; find the source of double invocation. |
| Old CSRF token fails after login | `CsrfAuthenticationStrategy`/token repository revoked it, or client mixed up session/raw/masked tokens | Fetch a new token; do not disable CSRF to "fix" it. |
| Event missing when testing `new` strategy directly | No `ApplicationEventPublisher` set, or non-rotating branch hit | Check event publisher and session preconditions; do not assume events always fire. |
| Both Spring event and `HttpSessionIdListener` report rotation | One ID change emits two signals | Normalize metrics to avoid double counting. |
| Basic auth/bearer token has no cookie rotation | Stateless authentication is not session-bound like form login | Classify architecture and assess bearer-token risks instead of forcing inapplicable cookie fixation tests. |

**Analysis sequence:** Servlet container/version → whether a real anonymous session A exists → whether login request carries valid A → credentials/CSRF succeed → which mechanism calls `SessionAuthenticationStrategy` → ID B issued → context saved → cookie/session store maps B → access with B and old A → logout, timeout, and other filters.

Never write raw session IDs, authentication credentials, cookies, or CSRF tokens to logs. For operational reporting, record only a safely managed request ID, route template, login success timestamp, strategy type, rotation outcome, and HTTP status.

## 15. Hands-on exercise and summary

**Hands-on exercise:** Build a Spring MVC application with `HttpSecurity.formLogin`, default CSRF enabled, and `sessionManagement(...).sessionFixation(...changeSessionId())`. Create an anonymous session from form login, then:

1. Write three unit tests for `ChangeSessionIdAuthenticationStrategy`: valid session is rotated while preserving `cartId`; absent session is not auto-created; invalid requested session ID is not treated as a privileged session.
2. Write a MockMvc test executing `POST /login` with test user, CSRF, and valid session A; assert the ID rotates to B and `cartId` is preserved.
3. Write an HTTP integration test against a real container/session store: cookie B has access, while old cookie A does not inherit B's privileges.
4. Create a custom login flow in a test environment, testing both **with** and **without** calling `onAuthentication(...)` to see the difference; never deploy the unprotected version to production.
5. Enable a `SessionFixationProtectionEvent` listener and `HttpSessionIdListener` as needed, verifying there is no double counting and no session IDs in logs.
6. Re-run after enabling Spring Session/Redis, HTTPS reverse proxy, and `Secure`/`HttpOnly`/`SameSite` attributes; also test logout, new CSRF tokens, and two tabs.

**Self-check questions:** Why doesn't `ChangeSessionIdAuthenticationStrategy` need to copy attributes? Why might a request without a valid anonymous session not rotate the ID? Why is `SecurityContextHolder.setContext(...)` alone insufficient for custom logins? Why can `SessionFixationProtectionEvent` and `HttpSessionIdListener` both appear? Why do two different IDs fail to prove the old ID was invalidated in Redis?

**Key takeaways:**

- `ChangeSessionIdAuthenticationStrategy` is **the default session fixation strategy for Servlet 3.1+**, using `HttpServletRequest.changeSessionId()`.
- It changes **the ID of the same `HttpSession`** and preserves attributes; it is not `invalidate()` + copy.
- The strategy is invoked **at new authentication success**, and does not necessarily rotate an ID if no valid session already exists.
- **Spring Security 6+ requires the authentication mechanism to actively coordinate `SessionAuthenticationStrategy`**; custom flows must call the strategy and save `SecurityContext` properly.
- Security conclusions require verifying **new ID B has privileges, old ID A does not**, especially on distributed session stores.
- CSRF, session/cookie policies, HTTPS/HSTS, CSP, CORS, and authorization **complement** rotation rather than replacing one another in `SPRING_SECURITY_HTTP_PROTECTION`.

## Official references

- [Spring Security — Authentication Persistence and Session Management (Servlet)](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security API — ChangeSessionIdAuthenticationStrategy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/session/ChangeSessionIdAuthenticationStrategy.html)
- [Spring Security API — AbstractSessionFixationProtectionStrategy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/session/AbstractSessionFixationProtectionStrategy.html)
- [Spring Security API — SessionAuthenticationStrategy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/session/SessionAuthenticationStrategy.html)
- [Spring Security API — CompositeSessionAuthenticationStrategy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/session/CompositeSessionAuthenticationStrategy.html)
- [Spring Security API — SessionManagementConfigurer.SessionFixationConfigurer](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/web/configurers/SessionManagementConfigurer.SessionFixationConfigurer.html)
- [Spring Security API — SessionFixationProtectionEvent](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/session/SessionFixationProtectionEvent.html)
- [Spring Framework — MockHttpServletRequest](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/mock/web/MockHttpServletRequest.html)
- [Spring Security — Servlet MockMvc testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — CSRF on Servlet](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — WSTG-SESS-03: Session Fixation](https://wstg.owasp.org/latest/10-Session_Management/03-Session_Fixation/)
