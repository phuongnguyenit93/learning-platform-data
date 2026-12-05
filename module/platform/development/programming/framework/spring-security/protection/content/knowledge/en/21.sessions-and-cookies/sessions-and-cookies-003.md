# Session rotation strategies by container capability

> **Chapter:** Sessions and cookies  
> **Focus:** Choosing and testing `changeSessionId()`, `migrateSession()`, `newSession()`, and `none()` in **Spring Security Servlet**, based on Servlet container capability and requirements for preserving/clearing session attributes. Distinguishing the historical Servlet 3.0 mechanism from Servlet 3.1+, without misapplying them to WebFlux.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners configure multiple HTTP and browser defense layers in Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. The module covers both **Servlet** and **Reactive**, requiring testing of web attack scenarios and diagnosing security conflicts in deployment. This lesson examines a key **Servlet security** decision: *When a user logs in, should Spring Security change the existing session's ID or invalidate it and create a new session; and does that choice depend on the Servlet container?*

## 1. The goal of every strategy: preventing session fixation

**Session fixation** is an attack in which an attacker knows in advance or influences the victim's browser into using a session ID before login. If the application subsequently binds `Authentication` to **that same old ID**, anyone knowing the ID can try to use it to access the escalated session.

The core defense is **rotating the session identifier at the boundary of successful authentication**. On Servlet, Spring Security coordinates this step using `SessionAuthenticationStrategy` and its implementations. The security goal is not just **ID A differs from ID B**, but also **ID A cannot be used to inherit the privileges just attached to ID B**.

```mermaid
sequenceDiagram
    participant Attack as Holder of old ID
    participant Browser as User browser
    participant Security as Spring Security
    participant Store as Servlet container / Session store
    Attack-->>Browser: Pre-fixates ID=A if a flaw is exploited
    Browser->>Security: POST /login, Cookie ID=A, valid credentials + CSRF
    Security->>Security: Authentication succeeds
    alt Servlet 3.1+ container supports ID change
        Security->>Store: changeSessionId(), A -> B same session
    else migrate/newSession strategy
        Security->>Store: Invalidate A, create B, transfer attributes per policy
    end
    Security-->>Browser: Set-Cookie: ID=B
    Browser->>Security: Request with cookie B
    Security-->>Browser: Access under authenticated identity
    Attack->>Security: Attempts to use cookie ID=A
    Security-->>Attack: Does not hold B's privileges
```

Both branches share **the same ID rotation goal** but differ in how they manage `HttpSession` and session data. Choosing wrong can cause shopping carts/flash messages to disappear after login, `HttpSessionBindingListener` to fire unexpectedly, or worse, the old ID to keep accessing private resources.

**`Secure`, `HttpOnly`, `SameSite` cookies, TLS/HSTS, and CSRF do not replace ID rotation.** They help reduce paths for leaking/imposing cookies and prevent forged requests, but they do not make an elevated session safe if it retains a pre-known ID.

## 2. First decision: which API does the Servlet container support?

On Servlet **3.1+**, the `HttpServletRequest.changeSessionId()` API allows the container to change the ID **of the same `HttpSession`**. On Servlet **3.0 and below**, this API did not exist, so Spring Security versions supporting older containers invalidated the session and created a new one.

| Environment | Corresponding Spring Security default | Rotation mechanism | Remarks |
| --- | --- | --- | --- |
| **Servlet 3.1+** (e.g., modern container compatible with the running Spring version) | **`changeSessionId()`** | Container calls `HttpServletRequest.changeSessionId()`, **keeping the same session + attributes**. | Default choice to use in modern applications. |
| **Servlet 3.0 and below**, on **historical Spring Security versions that still support it** | **`migrateSession()`** | Invalidates A, creates B, **copies attributes** from A to B. | Backward-compatible approach; incurs migration cost and session lifecycle callbacks. |
| Servlet 3.1+, but business rules require a clean session | Can **explicitly** choose `newSession()` | Invalidates A, creates B, **does not copy most application attributes**. | Not an "automatically better" option; requires state testing. |
| Any compatible environment, application disables protection | `none()` if explicitly configured | Disables Spring Security's session-fixation protection. | **Not recommended**, unless an equivalent protection actually exists. |

**Important note on versions:** This table describes Spring Security's behavior and options by **Servlet API generation**; it does not mean the latest Spring Security can run on Servlet 3.0. For example, modern Spring Framework/Spring Security using the `jakarta.servlet` namespace requires a container matching the current version; legacy `javax.servlet` applications must use compatible libraries/containers without mixing JARs across generations.

### When forcing `changeSessionId()` onto an older container

`changeSessionId()` has **no secret fallback** to `migrateSession()` if the container does not support Servlet 3.1. Spring Security documentation explicitly notes that selecting it on Servlet 3.0 or lower throws an **exception**; never swallow this error with `try/catch` and continue logging in without rotation. The right approach is:

1. Prefer **upgrading the container** and libraries to a mutually compatible version set.
2. If you genuinely must maintain a legacy platform and that Spring Security version still supports it, explicitly choose **`migrateSession()`**.
3. After upgrading, test **attribute retention**, **session cookies**, and **that the old ID has no privileges**, because switching from migration to ID rotation alters the session lifecycle.

Do not rely solely on product names like "Tomcat", "Jetty", or "Undertow" to draw conclusions. Verify **the container version, Servlet API, Spring Framework/Security, `javax`/`jakarta` namespace, and session store configuration**.

## 3. Detailed comparison of the four options

```text
                 Authentication succeeds
                            |
             Valid anonymous session exists?
                      /            \
                    No              Yes
                     |               |
         May not need to         Choose policy:
         rotate an old ID            |
                        +---------+---------+---------+
                        |         |         |         |
                 changeSessionId migrate   newSession none
                        |         |         |         |
                  Same session  Inval. A  Inval. A  Unchanged
                    ID A->B     Create B  Create B  (dangerous)
                  Keep attrs    Copy attrs Keep mostly
                                           internal attrs
```

| Criterion | `changeSessionId()` | `migrateSession()` | `newSession()` | `none()` |
| --- | --- | --- | --- | --- |
| Requires Servlet 3.1+ | **Yes** | No, in supported legacy lines | No, in supported legacy lines | No |
| Creates a new `HttpSession` object | **No** | **Yes** | **Yes** | No |
| Rotates old ID to a different ID | Yes | Yes, if container generates a new ID per contract | Yes, if container generates a new ID per contract | Not by this strategy |
| Application attributes | **Preserved** | **Copies all** | **Does not copy most** | Keeps current |
| Spring Security internal attributes | Preserved | Copied | **May still be transferred** | Keeps current |
| `HttpSessionBindingListener` on old attributes | Usually not unbound/rebound due to invalidation | May trigger unbind/bind | May trigger unbind | Not triggered by rotation |
| Session-scoped beans | Avoids invalidate/copy path | Likely needs callback/destroy checks | May lose state | Unchanged by strategy |
| Rotation event | Spring `SessionFixationProtectionEvent`; container may also emit `HttpSessionIdListener` | Spring event (when publisher present) | Spring event (when publisher present) | No rotation event from strategy |
| Best suited for | **Modern default** | Legacy compatibility / specific migration requirement | Wanting to drop application state after login | Only when equivalent defense exists |

Treat `migrateSession` and `newSession` as **data migration policies**, not just alternative ways to spell `changeSessionId`. Copying a reference into a new session does not necessarily create a **deep copy** of the object: if a mutable attribute is referenced in multiple places, migration can produce unintended side effects.

## 4. `changeSessionId()`: the modern container strategy

In Servlet 3.1+, `ChangeSessionIdAuthenticationStrategy` calls:

```java
String newId = request.changeSessionId();
```

The container is responsible for changing the session identifier, updating the session mapping, and ensuring the client receives the new ID. **`HttpSession` remains the same active session**, so attributes like `cartId` can be preserved. This avoids the side effects of `invalidate()` followed by copying attributes, especially for objects with lifecycle listeners.

Example configuration in `HttpSecurity`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class DefaultSessionRotationConfig {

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

**Note:** `sessionFixation(fixation -> fixation.changeSessionId())` is written explicitly here for learning the configuration. On a compatible Servlet 3.1+ container, **Spring Security already uses this strategy by default**, so you do not need to add the DSL if you want the default policy.

### 4.1. An existing pre-login session is required to have an ID to rotate

Some applications do not create a session for first-time visitors. If the login request **does not carry an existing valid anonymous session**, there may be no prior ID to rotate. Not every login response must produce a cookie "A" to compare with "B".

`AbstractSessionFixationProtectionStrategy.onAuthentication(...)` inspects the current session and the client's requested session ID. If the request has no session, the strategy does not create one just to rotate the ID, unless `setAlwaysCreateSession(true)` is configured. If the requested session ID is invalid, the strategy does not treat it as a valid session needing rotation.

Therefore, fixation tests must **actively create an anonymous session A, pass that exact cookie A into POST login**, and then verify the post-login response/session. Do not use a brand-new cookieless login request to conclude the mechanism is broken just because no ID change was observed.

### 4.2. Session attributes and the CSRF token

`changeSessionId()` **does not delete attributes**, so a raw CSRF token stored in the session may remain. However, **`CsrfAuthenticationStrategy`** in a Spring Security login flow may **clear the CSRF token upon successful authentication**, requiring old forms to be reloaded. Do not conflate three separate questions:

- Did `HttpSession.getId()` change?
- Were attributes like `cartId` or the request cache preserved?
- Was the CSRF token revoked by **another strategy**?

Never disable CSRF or session fixation just because a long-open form returns `403` after login. Fetch a new token for the current session, keep cookies aligned, and inspect the CSRF repository lifecycle separately.

## 5. `migrateSession()`: compatibility option for older Servlets

`SessionFixationProtectionStrategy` uses `HttpSession.invalidate()` and then creates a new `HttpSession`, **extracting and transferring attributes** from the old session to the new one. DSL option:

```java
// Replace the .sessionManagement(...) section inside the HttpSecurity builder:
.sessionManagement(session -> session
    .sessionFixation(fixation -> fixation.migrateSession()))
```

The snippet above is not a standalone Java statement; place it inside the `HttpSecurity` configuration chain. For Servlet 3.0 and lower in supporting Spring Security generations, **`migrateSession()` was the default**. On modern Servlets, you can still select it explicitly to preserve migration semantics, though you should have a concrete reason.

### 5.1. Migration sequence to understand

```mermaid
flowchart TD
    A["Old HttpSession A exists before login"] --> B["Extract A's attributes into memory"]
    B --> C["sessionA.invalidate()"]
    C --> D["request.getSession(true) creates new session B"]
    D --> E["Put preserved attributes into B"]
    E --> F["Save Authentication and return cookie ID=B"]
```

This is a conceptual diagram; the framework also coordinates events, session timeouts, and required attributes. Two technical requirements must hold:

1. **The container/session store must issue a new ID** after invalidation and creation of another session; continuing to reuse the old ID fails to prevent fixation.
2. Copied attributes must tolerate `valueUnbound` and `valueBound` lifecycle callbacks, new session initialization, and session-scoped bean boundaries.

### 5.2. `HttpSessionBindingListener` and session-scoped bean risks

When `invalidate()` is called, the container can fire `HttpSessionBindingListener.valueUnbound(...)` on objects in the session. If that same reference is transferred to session B, `valueBound(...)` may be called again. Objects tied to session-scoped beans, `DisposableBean`, or resource holders may interpret unbind as end-of-life and **close resources** before reuse.

Example illustrating the condition to watch out for:

```java
import jakarta.servlet.http.HttpSessionBindingEvent;
import jakarta.servlet.http.HttpSessionBindingListener;

class CartHolder implements HttpSessionBindingListener {
    private boolean closed;

    @Override
    public void valueUnbound(HttpSessionBindingEvent event) {
        // An application might release resources here.
        closed = true;
    }

    @Override
    public void valueBound(HttpSessionBindingEvent event) {
        // Cannot assume merely re-binding restores the object to its initial state.
    }

    boolean isClosed() {
        return closed;
    }
}
```

This is not an implementation pattern to use for a production shopping cart; it shows that **migrating the same object reference** does not guarantee all internal state remains usable. For applications holding many session-scoped objects, `changeSessionId()` on Servlet 3.1+ generally avoids this trouble. If migration is unavoidable, redesign the lifecycle or build an appropriate custom `SessionAuthenticationStrategy`.

## 6. `newSession()`: creating a new session and intentionally dropping application state

Sometimes business rules require **not carrying anonymous state into an authenticated session**. `newSession()` does this in the Servlet strategy: it invalidates the old session, creates a new one, and **does not transfer most application attributes**.

```java
// Replace the session management section in HttpSecurity:
.sessionManagement(session -> session
    .sessionFixation(fixation -> fixation.newSession()))
```

**Do not interpret "new" as an absolutely empty session.** Spring Security documentation specifies that some Spring Security-related attributes **may still be copied**, such as internal state for the request cache. This strategy corresponds to `SessionFixationProtectionStrategy` configured with `setMigrateSessionAttributes(false)`.

| Pre-login state example | With `changeSessionId()` | With `migrateSession()` | With `newSession()` |
| --- | --- | --- | --- |
| `cartId=cart-42` | Kept | Transferred | **Not transferred by default** |
| `preferredLocale=vi` | Kept | Transferred | Not transferred by default |
| `sessionScopedObject` | Same object, not invalidated | May receive unbind/bind callbacks | Not transferred as an application attribute |
| Spring Security request cache | May be kept | Transferred | **May still be kept** as an internal attribute |
| Session ID | Rotates A → B | Rotates A → B | Rotates A → B |

`newSession()` can be appropriate when anonymous session data must not bind to another account, such as during **account switching** or when an application has a state-hygiene policy before granting privileges. Still, it does not replace checking sensitive data: the application must explicitly decide **which state should be cleared** instead of picking `newSession()` and assuming everything is safe.

If a cart disappears after login, first check whether the application uses `newSession()`; do not "fix" it by disabling session fixation protection. You can redesign cart storage outside the session or transfer **explicitly vetted data** to the account after authentication.

## 7. `none()` and misunderstandings that disable protection

`none()` disables session-fixation protection in Spring Security configuration:

```java
// NOT RECOMMENDED in applications using cookie-based login.
.sessionManagement(session -> session
    .sessionFixation(fixation -> fixation.none()))
```

In that case, **unless another mechanism changes the ID after authentication**, the user can keep using the pre-login ID. This creates the exact condition where session fixation can occur. Only consider `none()` when an equivalent protection layer already exists and has been **verified including that the old ID has no privileges** (for instance, container-level session management with verified evidence). Do not treat `Secure`, `HttpOnly`, or `SameSite` as equivalent mechanisms.

### Configuration misconceptions

| Configuration | What does it mean? | Why is it not equivalent to `none()`? |
| --- | --- | --- |
| `SessionCreationPolicy.IF_REQUIRED` | Security may create a session when needed. | Does not decide whether the ID rotates on login. |
| `SessionCreationPolicy.NEVER` | Spring Security does not proactively create a session, though it may use an existing one. | An existing session must still be protected if elevated. |
| `SessionCreationPolicy.STATELESS` | Does not use `HttpSession` to store/retrieve `SecurityContext` in a stateless model. | Different threat model; should not be used to dodge stateful form-login issues. |
| `csrf(csrf -> csrf.disable())` | Disables CSRF protection for unsafe requests. | **Unrelated** to rotating session IDs; merely removes another defense layer. |
| `sessionFixation(fixation -> fixation.none())` | Drops Spring Security's ID-rotation strategy. | May open a session fixation path if the container does not rotate. |

An application that uses form login and session cookies while enabling `STATELESS` and still expecting login state to persist across requests has a contradictory design. Decide whether the architecture relies on sessions or bearer tokens before choosing policies.

## 8. Classes, APIs, and when the strategy is called

The `HttpSecurity.sessionManagement(...)` DSL configures **`SessionAuthenticationStrategy`**, while the authentication mechanism decides **when authentication has just succeeded** to execute the strategy.

| API/Class (Servlet) | Responsibility |
| --- | --- |
| `SessionAuthenticationStrategy` | Contract `onAuthentication(Authentication, HttpServletRequest, HttpServletResponse)`. |
| `AbstractSessionFixationProtectionStrategy` | Checks existing session, requested ID, and coordinates events when the session changes. |
| `ChangeSessionIdAuthenticationStrategy` | Calls `HttpServletRequest.changeSessionId()` on supporting containers. |
| `SessionFixationProtectionStrategy` | `invalidate()` + create new session, choosing whether to migrate most attributes or few. |
| `CompositeSessionAuthenticationStrategy` | Invokes strategies in order, e.g., concurrent-session control → rotate → register. |
| `CsrfAuthenticationStrategy` | Clears the CSRF token on new authentication in configured flows; independent of ID rotation. |
| `SessionFixationProtectionEvent` | Spring Security event reporting that the session ID changed. |
| `HttpSessionIdListener` | Container listener invoked when the ID changes via `changeSessionId()`. |

Interface signature:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.authentication.session.SessionAuthenticationStrategy;

// Key signature, no need to rewrite the interface yourself:
void onAuthentication(
    Authentication authentication,
    HttpServletRequest request,
    HttpServletResponse response);
```

This is a **signature illustration**, not a complete Java file: the method lives on the `SessionAuthenticationStrategy` interface and declares exceptions per contract. Consult the Javadoc for your active version when writing a custom implementation.

### 8.1. How do Spring Security 5 and 6+ differ?

According to Spring Security documentation, previously `SessionManagementFilter` often detected new authentications and invoked `SessionAuthenticationStrategy`. Starting in **Spring Security 6**, the default configuration no longer relies on `SessionManagementFilter` reading the session on every request; **the authentication mechanism** is responsible for calling the strategy at the proper moment. Therefore:

- With **standard form login**, the built-in authentication mechanism coordinates the configured session-fixation strategy.
- With a **custom login filter/controller**, simply calling `SecurityContextHolder.setContext(...)` does not guarantee the ID changed; you must coordinate the appropriate session strategy and persist `SecurityContext` to a compatible repository.
- Avoid configuring a custom strategy in a place ignored by the authentication mechanism. In Spring Security 6+, `sessionManagement().sessionAuthenticationStrategy(...)` is not a universal override for every mechanism and may not apply under the default model.
- Do not call `onAuthentication(...)` on **every** authenticated request. Rotation belongs to **the event of a new successful authentication**, not a per-request interceptor.

### 8.2. Having multiple session strategies simultaneously

Limiting concurrent sessions can use `CompositeSessionAuthenticationStrategy`. Typical order:

```text
ConcurrentSessionControlAuthenticationStrategy
             ↓
ChangeSessionIdAuthenticationStrategy
             ↓
RegisterSessionAuthenticationStrategy
```

Check limits first, rotate the ID second, and only then record the **new session ID** in the registry. Registering the session before rotating the ID can record the wrong ID; rotating the ID before rejecting authentication for exceeding limits can cause unnecessary side effects. When using Spring Security's official concurrency configuration, let the framework compose the strategies rather than rebuilding it manually just to "optimize".

## 9. Configuring the four options in one place

Choose **one** strategy per `SecurityFilterChain`, not all four:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class FormLoginSessionSecurity {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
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

Replace the `changeSessionId()` line inside the builder with **one** of the following:

```java
// Keep the same session, container changes ID (Servlet 3.1+):
fixation.changeSessionId();

// Create a new session, transfer attributes (legacy):
fixation.migrateSession();

// Create a new session, drop most application attributes:
fixation.newSession();

// DISABLE PROTECTION — shown only to recognize dangerous configs:
fixation.none();
```

These lines are **mutually exclusive choices** inside the `sessionFixation(fixation -> ...)` lambda, not a block executing all four statements. If there is no specific reason otherwise and you run on a modern container, **omitting this `sessionManagement` block entirely to keep the default is also valid**.

### 9.1. Do not choose by container name while forgetting framework versions

When planning a migration:

| Question | Why do you need to know? |
| --- | --- |
| Running `jakarta.servlet` or `javax.servlet`? | Distinguishes API generations and which libraries can run together. |
| Does the container support Servlet 3.1+? | Determines whether `changeSessionId()` is available. |
| Which Servlet version does your Spring Security version support? | You cannot simply downgrade the container and expect a new framework to remain compatible. |
| Is the session ID managed by the container or Spring Session/Redis? | Must verify ID updates in the real store, not just in mock objects. |
| Does a session A exist before login from GET form/CSRF? | Without A, rotation tests can start from a false premise. |
| Which state must the application carry from guest to account? | Determines `changeSessionId/migrateSession` vs. `newSession`. |
| Is there a custom authentication filter/controller? | Risk of missing the session strategy call on Spring Security 6+. |

**Do not probe the Servlet API at runtime and silently "fallback to none".** If a deployment does not support the chosen capability, fail fast or use a profile/configuration tested for that platform. A silent fallback that drops session fixation protection is a security vulnerability.

## 10. Unit test comparing the three protective strategies

`MockHttpServletRequest`, `MockHttpServletResponse`, and `MockHttpSession` let you test **strategy behavior** without starting a server. In unit tests, you must simulate a **valid requested session ID**; merely creating a session object is not enough to ensure rotation logic triggers.

JUnit 5 example with Spring Test and Spring Security (`jakarta.servlet` namespace for modern projects):

```java
import jakarta.servlet.http.HttpSession;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.web.authentication.session.ChangeSessionIdAuthenticationStrategy;
import org.springframework.security.web.authentication.session.SessionFixationProtectionStrategy;

import static org.junit.jupiter.api.Assertions.*;

class SessionStrategyComparisonTest {

    private Authentication alice() {
        return UsernamePasswordAuthenticationToken.authenticated(
            "alice", "N/A", AuthorityUtils.createAuthorityList("ROLE_USER"));
    }

    private MockHttpServletRequest requestFor(MockHttpSession session) {
        var request = new MockHttpServletRequest("POST", "/login");
        request.setSession(session);
        request.setRequestedSessionId(session.getId());
        request.setRequestedSessionIdValid(true);
        request.setRequestedSessionIdFromCookie(true);
        return request;
    }

    @Test
    void changeSessionIdKeepsSameSessionAndCart() {
        var old = new MockHttpSession();
        old.setAttribute("cartId", "cart-42");
        var request = requestFor(old);
        String idA = old.getId();

        new ChangeSessionIdAuthenticationStrategy().onAuthentication(
            alice(), request, new MockHttpServletResponse());

        HttpSession current = request.getSession(false);
        assertSame(old, current);
        assertNotEquals(idA, current.getId());
        assertEquals("cart-42", current.getAttribute("cartId"));
    }

    @Test
    void migrateSessionCreatesNewSessionAndCopiesCart() {
        var old = new MockHttpSession();
        old.setAttribute("cartId", "cart-42");
        var request = requestFor(old);
        String idA = old.getId();

        // migrateSession() corresponds to SessionFixationProtectionStrategy
        // with migrateSessionAttributes defaulting to true.
        var strategy = new SessionFixationProtectionStrategy();
        strategy.onAuthentication(
            alice(), request, new MockHttpServletResponse());

        HttpSession current = request.getSession(false);
        assertNotNull(current);
        assertNotSame(old, current);
        assertNotEquals(idA, current.getId());
        assertEquals("cart-42", current.getAttribute("cartId"));
    }

    @Test
    void newSessionCreatesNewSessionWithoutApplicationCart() {
        var old = new MockHttpSession();
        old.setAttribute("cartId", "cart-42");
        var request = requestFor(old);
        String idA = old.getId();

        // newSession() uses the same strategy, but does not migrate
        // ordinary application session attributes.
        var strategy = new SessionFixationProtectionStrategy();
        strategy.setMigrateSessionAttributes(false);
        strategy.onAuthentication(
            alice(), request, new MockHttpServletResponse());

        HttpSession current = request.getSession(false);
        assertNotNull(current);
        assertNotSame(old, current);
        assertNotEquals(idA, current.getId());
        assertNull(current.getAttribute("cartId"));
    }
}
```

These tests only verify **session ID and state inside the mock container**. They do not prove that Spring Security's internal attributes always carry specific names/values across versions, nor do they prove that old cookie ID A is removed from a Redis/Tomcat session store. With `newSession`, **do not assert that the session has zero attributes**: Spring Security may transfer internal attributes even when application attribute migration is off.

### 10.1. Testing the absent-session condition

Without an anonymous session A, there is no ID A to replace. This test reflects the superclass contract and avoids wrong expectations:

```java
@Test
void strategyDoesNotCreateSessionOnlyToRotateByDefault() {
    var request = new MockHttpServletRequest("POST", "/login");
    var response = new MockHttpServletResponse();
    var strategy = new ChangeSessionIdAuthenticationStrategy();

    assertNull(request.getSession(false));
    strategy.onAuthentication(alice(), request, response);
    assertNull(request.getSession(false));
}
```

Place this method **inside `SessionStrategyComparisonTest`** to reuse the `alice()` helper. If `setAlwaysCreateSession(true)` is configured on the strategy, creating a session when absent is a different intentional behavior. **Do not enable it just so a test always gets a cookie**; first determine whether the application needs a session or can defer session creation.

## 11. Testing real login via `MockMvc`

Calling `onAuthentication(...)` directly tells us what the strategy does, but does not confirm that **the authentication mechanism** actually invokes it after login. In Spring Security 6+, `SessionManagementFilter` is not the default path to detect every new authentication. The second test must perform a **POST login with real test credentials**, valid CSRF, and then inspect the session ID and attributes.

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
class LoginSessionRotationMvcTest {
    @Autowired MockMvc mvc;

    @Test
    void loginWithPriorSessionRotatesId() throws Exception {
        MockHttpSession anonymous = new MockHttpSession();
        anonymous.setAttribute("cartId", "cart-42");
        String before = anonymous.getId();

        MvcResult result = mvc.perform(post("/login")
                .session(anonymous)
                .with(request -> {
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
        // Applies when the test uses changeSessionId or migrateSession.
        assertEquals("cart-42", after.getAttribute("cartId"));
    }
}
```

The example assumes a **Spring Boot 3.x test application**, form login `POST /login`, user `alice` with password `test-password`, and `changeSessionId()` or `migrateSession()` configured. If testing `newSession()`, change the cart assertion to `assertNull` per policy. If using a newer Spring Boot version, verify the test auto-configuration import location for your Boot version.

`with(csrf())` is a **test request post-processor** that supplies a CSRF token for the login request; it does not rotate the session ID itself. **Do not use `@WithMockUser` or `with(user("alice"))` to conclude login rotation**: those utilities pre-populate `Authentication` and may bypass `UsernamePasswordAuthenticationFilter` and the session strategy.

### 11.1. Comparison matrix inside test contexts

You can configure **each strategy in its own test context**, then verify:

| Strategy under test | Post-login ID | Post-login `cartId` | Additional verification needed |
| --- | --- | --- | --- |
| `changeSessionId` | Differs from A | Kept | **Same session object**; cookie B works and ID A has no privileges. |
| `migrateSession` | Differs from A | Kept | **New session object**, binding callbacks, and session store. |
| `newSession` | Differs from A | Gone | Required internal Spring Security state still works; no mandatory data lost. |
| `none` (controlled negative test only) | May keep A | May stay | Demonstrates why lacking rotation is a risk; **never deploy**. |

When testing different strategies, avoid having multiple `SecurityFilterChain` beans match the same request with unclear ordering. Each test context must clearly show which policy is actually running; if switching Spring profiles, double-check build/test properties.

## 12. Testing with a real Servlet container and session store

Unit tests and MockMvc use mock objects and therefore **are not sufficient to prove that an old session ID can no longer access elevated state**. End-to-end tests must run through **the actual deployment container** alongside the session store used in production.

### 12.1. Sequence with two independent cookie jars

```text
1. Browser A: GET /login (or GET a session-creating page)
   -> receives session cookie ID=A and matching CSRF token

2. Browser A: POST /login with ID=A, valid credentials, CSRF token
   -> login succeeds; receives cookie ID=B
   -> assert B differs from A

3. Browser A: GET /me with cookie ID=B
   -> authenticated as the logged-in user

4. Independent Browser B: GET /me with old cookie ID=A
   -> must not be authenticated with the identity from step 3

5. Browser B: retry with ID=A against another application node
   -> also not authenticated when using a distributed session store
```

The expectation in step 4 **does not have to be a single HTTP status**: with form login it may redirect `302` to `/login`; with an API it may be `401`; with a special authorization policy it may be `403`. The invariant is that **the response contains no private content and the logged-in user's `SecurityContext` is never restored from ID A**.

An application can easily fall into the bug "cookie rotated A → B, yet both A and B still point to the authenticated state" if a custom store/gateway retains a faulty alias. Hence asserting only `A != B` is **insufficient**. In integration tests, add a check against the session store (if the system permits) confirming ID A no longer maps to the escalated session.

### 12.2. Scenarios across the three strategies

| Scenario | `changeSessionId` | `migrateSession` | `newSession` |
| --- | --- | --- | --- |
| Cookie A before login → B after login | B differs from A | B differs from A | B differs from A |
| B reads authenticated `/me` | Yes | Yes | Yes |
| Old A reads authenticated `/me` | **No** | **No** | **No** |
| Anonymous cart in session | Kept | Copied | Not kept by default |
| Request cache / internal security state | Follows current session state | May be transferred | May be transferred, depending on Spring policy |
| Session-scoped object / binding listener | Avoids destroy/copy | May trigger unbind/bind | May trigger unbind without re-binding |
| `HttpSessionIdListener` event | May fire when container calls `changeSessionId` | Not an effect of `changeSessionId` | Not an effect of `changeSessionId` |

With migration, verify **the real container issues a new ID** after invalidating A and creating B. With container-driven ID rotation, verify `changeSessionId` **updates both the cookie and the store mapping**. With `newSession`, also test which business state *must* be stored outside the session before transitioning authentication state.

### 12.3. Cookies and reverse proxies

Inspect `Set-Cookie` on the login response and `Cookie` on the next request. The common Servlet default name is `JSESSIONID`, though Spring Session or application configuration can use another name. Do not hardcode the cookie name if the architecture uses `CookieSerializer`, custom namespaces/paths, or gateway rewrites.

```http
GET /login HTTP/1.1
Host: app.example.test

HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=ANON_A; Path=/; Secure; HttpOnly; SameSite=Lax

POST /login HTTP/1.1
Host: app.example.test
Cookie: JSESSIONID=ANON_A
Content-Type: application/x-www-form-urlencoded

username=alice&password=example-only&_csrf=VALID_TOKEN

HTTP/1.1 302 Found
Set-Cookie: JSESSIONID=AUTH_B; Path=/; Secure; HttpOnly; SameSite=Lax
Location: /
```

This is an **illustrative transcript**, not real cookies/passwords. With Spring Security's default `csrf`, `POST /login` also needs a valid CSRF token. Do not disable CSRF to test session fixation; obtain the token from a valid login page/endpoint or use `csrf()` in unit/MockMvc tests.

Cookie `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain` attributes must be verified on **real responses**. When TLS termination is present, forwarded-header and proxy configuration must be properly trusted; never allow clients to spoof `X-Forwarded-*` to alter the application's scheme/host. Cookie flags limit ID exposure/imposition, but **do not prove the container rotated the session**.

## 13. Events, listeners, and preserving lifecycle

According to the Spring Security Servlet reference, when session fixation protection runs, Spring can publish `SessionFixationProtectionEvent`. With `changeSessionId()`, the container also has `jakarta.servlet.http.HttpSessionIdListener`; if both are observed, **a single rotation can produce two distinct signals**.

| Signal | Source | Testing significance |
| --- | --- | --- |
| `SessionFixationProtectionEvent` | Spring Security strategy + event publisher | Indicates the strategy reported an ID change. |
| `HttpSessionIdListener.sessionIdChanged(...)` | Servlet container when ID changes | Indicates the container processed the session ID change. |
| `HttpSessionListener.sessionDestroyed(...)` | Container when session is invalidated/destroyed | May occur with migrate/newSession; not a same-session ID-change event. |
| `HttpSessionBindingListener.valueUnbound(...)` | Container removing attribute from session | May affect objects during migrate/newSession. |
| Authentication success event | Authentication publisher | Confirms login success only; **does not replace** rotation checks. |

Minimal event listener code that does not log session IDs:

```java
import java.util.concurrent.atomic.LongAdder;
import org.springframework.context.event.EventListener;
import org.springframework.security.web.authentication.session.SessionFixationProtectionEvent;
import org.springframework.stereotype.Component;

@Component
class SessionFixationMetrics {
    private final LongAdder rotations = new LongAdder();

    @EventListener
    public void rotated(SessionFixationProtectionEvent event) {
        rotations.increment();
        // Do not log event.getOldSessionId()/getNewSessionId().
    }

    long total() {
        return rotations.sum();
    }
}
```

If a strategy is constructed manually in a unit test without injecting an `ApplicationEventPublisher`, **do not assume events must appear**. First-order verification is ID rotation and request access; events only supplement observability.

**Never log raw session IDs in logs/metrics or test reports**: they are session bearer credentials. Some logging frameworks automatically log `Set-Cookie`, `Cookie`, query parameters, or auth headers; configure redaction before collecting traces. When correlation is required, use an independent request ID or safe reference token; never send session IDs to telemetry.

## 14. Do not misapply Servlet DSL to Reactive WebFlux

Classify the stack before configuring:

| Servlet | WebFlux |
| --- | --- |
| `HttpSecurity`, `SecurityFilterChain` | `ServerHttpSecurity`, `SecurityWebFilterChain` |
| `HttpServletRequest` / `HttpSession` | `ServerWebExchange` / `WebSession` |
| `HttpServletRequest.changeSessionId()` | `WebSession.changeSessionId()`, returns `Mono<Void>` |
| `SessionAuthenticationStrategy` and `SessionFixationConfigurer` | `ServerSecurityContextRepository` coordinating reactive authentication |
| `ChangeSessionIdAuthenticationStrategy` / `SessionFixationProtectionStrategy` | `WebSessionServerSecurityContextRepository` with ID rotation when saving security context |

In WebFlux, `WebSessionServerSecurityContextRepository` stores `SecurityContext` in `WebSession`; its Javadoc states that when saving the context, the session ID is rotated to protect against fixation. Do not use `HttpSecurity`'s `sessionManagement().sessionFixation()` in `ServerHttpSecurity`. If the application uses a custom `ServerSecurityContextRepository` or stateless bearer-token authentication, evaluate session lifecycle separately.

**Why this lesson focuses on Servlet:** The four options `changeSessionId/migrateSession/newSession/none` belong to **Servlet's `SessionManagementConfigurer.SessionFixationConfigurer`** DSL and are tied to Servlet container capabilities. They are not a verbatim option set for Reactive.

## 15. Diagnosing configuration and deployment conflicts

| Symptom | Cause to investigate | How to verify/fix |
| --- | --- | --- |
| Selecting `changeSessionId()` on an old container throws an exception | Servlet API does not support `HttpServletRequest.changeSessionId()` | Verify Servlet version and dependencies; upgrade container or use `migrateSession()` on a compatible legacy stack. |
| Post-login ID does not change | No anonymous session A existed, custom login skipped strategy, or `none()` is enabled | Create A before login, send real cookie A, verify mechanism is called on authentication. |
| Login succeeds but cart disappears | `newSession()` is active or another handler cleared the attribute | Check which strategy actually runs; test cart retention/loss under each option. |
| Cart remains but session-scoped bean errors out | `migrateSession()` caused unbind/destroy and then rebound the same object | Inspect `HttpSessionBindingListener` and bean lifecycle; prefer `changeSessionId()` when possible. |
| Old ID A still accesses authenticated `/me` | Container/session store kept an alias; faulty custom store/proxy | Test two cookie jars A/B; inspect mappings across nodes and invalidation. |
| Container changes ID but cookie B never reaches browser | Cookie `Secure`/`SameSite`/`Domain`/`Path`, proxy, committed response | Inspect real `Set-Cookie` and `Cookie`, trusted forwarded headers. |
| Custom authentication succeeds without rotating | Spring Security 6+ requires the auth mechanism to call the strategy | Wire the strategy into the new-authentication success flow; save context to the right repository. |
| ID changes on every request | Strategy called repeatedly or custom filter treats authenticated requests as fresh logins | Call only upon fresh authentication; do not run as a per-request interceptor. |
| Old CSRF token returns `403` after login | CSRF authentication strategy cleared the token or cookie/token are out of sync | Fetch a fresh token from form/endpoint; do not disable CSRF and do not blame ID rotation alone. |
| `SessionFixationProtectionEvent` missing in test | Strategy lacks event publisher, no session existed, or rotation did not run | Check preconditions and publisher; assert ID behavior before asserting events. |
| Spring Security upgrade changes session strategy behavior | Servlet API, authentication mechanism, or session store changed | Pin compatible BOM, read migration notes, run full regression matrix. |
| Disabling session fixation to keep state | Misconception that `changeSessionId` loses the cart | Choose a state-preserving strategy or migrate state deliberately; **never choose `none()`**. |
| Issue occurs only on Redis/multi-node | Rotation not synchronized with distributed store/serialization/TTL | Test requests using A/B against each node and inspect actual session mappings. |
| Authenticated GET creates no new session on bearer-token API | Application uses stateless auth rather than session cookies | Test token lifecycle per stateless architecture; do not force inapplicable session fixation tests. |

**Recommended diagnostic sequence:** Container + Servlet API → Spring namespace/version → security chain → does anonymous session A exist? → did credentials/CSRF succeed? → which strategy executed? → was ID B issued? → were cart/security attrs kept or cleared? → did container/session store remove mapping A? → does HTTP test show B has access and A does not? → cookie flags, proxy, logout, and timeout.

## 16. Hands-on exercises and regression matrix

With a Spring MVC app having `POST /login`, `GET /me`, and a pre-login `cartId` session attribute, select **one** strategy at a time in separate test contexts.

| ID | Test condition | Expectation |
| --- | --- | --- |
| C01 | Servlet 3.1+, default without fixation DSL declared | `changeSessionId` applies when a valid session A exists. |
| C02 | Servlet 3.1+, explicitly `changeSessionId()` | ID B differs from A, **same session object**, cart kept. |
| C03 | Legacy stack on Servlet 3.0 or lower, no forced strategy | Historical default is `migrateSession`; B differs from A. |
| C04 | Force `changeSessionId()` on unsupported container | **Exception**, does not continue login with skipped protection. |
| C05 | Use `migrateSession()` | Creates new `HttpSession`, cart is copied. |
| C06 | Use `migrateSession()` with binding listener | Observe unbind/bind callbacks and confirm object remains valid. |
| C07 | Use `newSession()` | Creates new `HttpSession`, cart is not copied by default. |
| C08 | Use `newSession()` and request cache | Verify Spring Security-required attributes still work without losing mandatory data. |
| C09 | Use `none()` **in tests only** | Confirm why keeping ID A after login is a risk; never deploy to production. |
| C10 | No session A before login | Do not blindly conclude rotation failed; verify preconditions first. |
| C11 | POST login with wrong credentials | No authenticated session appears. |
| C12 | POST login with valid credentials + CSRF, using cookie A | Receives new ID B; B has access. |
| C13 | GET `/me` with A from an independent browser | Must not have B's privileges. |
| C14 | After login, old form uses old CSRF token | Verify token lifecycle is independent of ID rotation. |
| C15 | Logout with B, reuse old B | No longer holds authenticated state. |
| C16 | HTTPS proxy / multiple nodes / Spring Session | Cookie B and session mapping are consistent; A has no privileges on any node. |
| C17 | Custom auth filter instead of form login | Strategy is called once after new auth; context is saved. |
| C18 | Event + `HttpSessionIdListener` active | Do not double-count the same rotation; do not log IDs. |

In environments running only modern Servlets, **do not install an obsolete container solely to complete an exercise**. You can explain the legacy branch from documentation and use unit/mock tests to distinguish migration. If an organization genuinely still runs legacy deployments, perform smoke/integration tests in a **controlled compatible environment** with an upgrade plan; never spin up an unpatched legacy deployment just to test `migrateSession`.

**Self-check questions:**

1. Why is `changeSessionId()` the default on Servlet 3.1+ whereas `migrateSession()` was the default on older containers?
2. Why is `newSession()` not "create an absolutely empty session"?
3. Why are `HttpSessionBindingListener` callbacks a risk during migration?
4. Why is `A != B` still insufficient if the session store lets A read B's state?
5. Why does `permitAll()` on `/login` not mean skipping CSRF, and why is `STATELESS` not a substitute button for fixation protection?
6. On WebFlux, why isn't Servlet's `SessionFixationConfigurer` used?

## 17. Summary

- **Unchanging goal:** a session ID known before login must not continue to represent the authenticated session.
- **Servlet 3.1+**: keep the default `changeSessionId()` unless you have a specific reason otherwise — ID rotates, **same `HttpSession`**, attributes preserved.
- **Servlet 3.0 and below in historical Spring Security**: `migrateSession()` was the default — invalidates A, creates B, copies attributes; watch listeners and session-scoped beans.
- **`newSession()`**: also creates B but **does not copy most application attributes**, while some internal Spring Security attributes may still be preserved.
- **`none()`**: disables Spring Security's session-fixation protection; avoid unless an equivalent, verified protection layer exists.
- **Do not force `changeSessionId()` onto unsupported containers**: this configuration fails with an error rather than silently falling back. Check Servlet API, Spring Security, and `javax/jakarta` compatibility.
- **Layered testing:** mock strategy → real login with MockMvc → two-cookie-jar HTTP on a real container/store. Must verify **B has privileges and A does not**.
- **Complementary layers:** cookie policies, CSRF, CORS, CSP, HTTPS/HSTS, HTTP firewall, and authorization must all be properly configured in `SPRING_SECURITY_HTTP_PROTECTION`.

## Official references

- [Spring Security — Servlet Authentication Persistence and Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — SessionFixationConfigurer API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/web/configurers/SessionManagementConfigurer.SessionFixationConfigurer.html)
- [Spring Security — ChangeSessionIdAuthenticationStrategy API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/session/ChangeSessionIdAuthenticationStrategy.html)
- [Spring Security — SessionFixationProtectionStrategy API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/session/SessionFixationProtectionStrategy.html)
- [Spring Security — AbstractSessionFixationProtectionStrategy API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/session/AbstractSessionFixationProtectionStrategy.html)
- [Spring Security — CompositeSessionAuthenticationStrategy API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/session/CompositeSessionAuthenticationStrategy.html)
- [Spring Security — SessionFixationProtectionEvent API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/session/SessionFixationProtectionEvent.html)
- [Spring Security — Servlet Security Testing with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — CSRF for Servlet](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — WebFlux Security Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html)
- [Spring Security — WebSessionServerSecurityContextRepository API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/context/WebSessionServerSecurityContextRepository.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — WSTG: Testing for Session Fixation](https://wstg.owasp.org/latest/10-Session_Management/03-Session_Fixation/)
