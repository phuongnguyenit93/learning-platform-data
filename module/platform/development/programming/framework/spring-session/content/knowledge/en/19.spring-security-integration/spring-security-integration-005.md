# `SessionCreationPolicy` and Code Paths That Can Create Sessions

Spring Security provides `SessionCreationPolicy` to decide how security components use `HttpSession`. The four options `ALWAYS`, `IF_REQUIRED`, `NEVER`, and `STATELESS` have distinct meanings, especially regarding creating new sessions and using existing ones. When the application uses Spring Session, these rules still apply to the `HttpSession` API; Spring Session changes where sessions are stored, while Spring Security decides when to rely on a session.

A common point of confusion is that setting `SessionCreationPolicy.STATELESS` is not an absolute ban preventing all code in the application from creating an `HttpSession`. It controls the behavior of Spring Security infrastructure. Controllers, custom filters, Spring MVC, or components storing saved requests/CSRF/OAuth2 state can still create a session if configured that way. To control sessions accurately, you need to understand both the policy and the actual code paths calling `getSession()` or storing data in a session.

## 1. What Is `SessionCreationPolicy`?

`SessionCreationPolicy` is a Spring Security enum in the `org.springframework.security.config.http` package. It is configured via `HttpSecurity.sessionManagement(...)` to define how the security infrastructure interacts with `HttpSession`.

| Policy | Create new `HttpSession`? | Use existing session? | Common Purpose |
|---|---|---|---|
| `ALWAYS` | Yes, always create | Yes | Applications that proactively maintain a session for every matching request |
| `IF_REQUIRED` | When needed | Yes | Common default behavior of stateful web applications |
| `NEVER` | Spring Security does not proactively create | Yes | Do not want Security itself to create a session, but still accept an existing one |
| `STATELESS` | Spring Security does not create | Does not use session to read/save `SecurityContext` | Stateless authentication APIs, e.g., bearer tokens |

The most important distinction is that `NEVER` can still use an existing session, whereas `STATELESS` does not use `HttpSession` to maintain `SecurityContext` across requests. Neither means application code is forbidden from calling `request.getSession()`.

## 2. Configuring Policy in Spring Security

In modern Spring Security configuration, the policy is typically placed in `SecurityFilterChain`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED))
            .formLogin(form -> {});

        return http.build();
    }
}
```

This example chooses `IF_REQUIRED`, suitable for applications using form login and maintaining `SecurityContext` in a session. When a stateless API is needed, replace it with `STATELESS` and design an appropriate authentication mechanism, such as bearer tokens.

The policy applies to a `SecurityFilterChain`. If an application has multiple filter chains with different `securityMatcher`s, each chain can have its own session configuration. Check which chain an actual request matches; changing the policy on the API chain does not automatically change the chain for web pages.

## 3. `ALWAYS`: Always Create a Session

`ALWAYS` instructs Spring Security to create an `HttpSession` for requests handled by the corresponding chain, even when the request has no explicit business need for a session. This can be useful in legacy applications that depend on a session from the start, but it increases session counts, storage usage, and cleanup work.

```java
http.sessionManagement(session -> session
        .sessionCreationPolicy(SessionCreationPolicy.ALWAYS));
```

When using Spring Session Redis or JDBC, created sessions are saved in the configured repository. A public page requiring no login can still create a session, increasing records in Redis/database and causing the browser to receive a session cookie.

Choose `ALWAYS` only when the application truly needs a session for most requests and has plans for timeout, cookies, cleanup, and capacity. If only certain flows need a session, `IF_REQUIRED` generally avoids creating unnecessary sessions.

## 4. `IF_REQUIRED`: Create a Session When Needed

`IF_REQUIRED` allows Spring Security to create a session when a feature needs to preserve state across requests. This is a common choice for stateful web applications.

Examples that may need a session:

- Saving `SecurityContext` after the user logs in.
- Saving the original request to redirect the user back after login.
- Saving a CSRF token if using a repository that stores tokens in `HttpSession`.
- Saving the authorization request in the default OAuth2 Login flow.
- Saving conversational state of an application feature.

```java
http.sessionManagement(session -> session
        .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED));
```

`IF_REQUIRED` does not mean every authenticated request necessarily creates a session. If `SecurityContext` is configured statelessly or the request needs no state saved, a session may not be created. Conversely, another component in the application can create a session even when the security policy is `IF_REQUIRED`.

## 5. `NEVER`: Do Not Create New, But May Use Existing Session

`NEVER` instructs Spring Security not to proactively create an `HttpSession`. If the request already carries a valid session, security components can still use that session, for example to read a previously saved `SecurityContext`.

```java
http.sessionManagement(session -> session
        .sessionCreationPolicy(SessionCreationPolicy.NEVER));
```

This policy is suitable when sessions are created by another part of the application or an upstream system, and Security should only consume existing sessions. It is not suitable if the requirement is that Security must never read a session under any circumstances.

For example, a controller calls `request.getSession()` before entering a security processing step. Even though the policy is `NEVER`, the session already exists and Spring Security can use it according to the current repository configuration.

In addition, if a component such as a request cache or CSRF repository is configured to store data in `HttpSession`, check the actual behavior of that component. `NEVER` is not a substitute for auditing all session-creation sites across the application.

## 6. `STATELESS`: Do Not Use `HttpSession` for SecurityContext

`STATELESS` is the choice for stateless architectures. Spring Security does not create an `HttpSession` and does not use `HttpSession` to retrieve `SecurityContext` for subsequent requests. Each request must carry the required credentials, usually a bearer token or other authentication info verified independently.

```java
http.sessionManagement(session -> session
        .sessionCreationPolicy(SessionCreationPolicy.STATELESS));
```

With a stateless configuration, Spring Security typically uses `NullSecurityContextRepository` and `NullRequestCache` per the policy-related configuration. This prevents `SecurityContext` and saved requests from being stored in the session as in a traditional stateful model.

However, `STATELESS` does not prevent application code or an independent filter from creating a session. For example:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ExampleController {

    @GetMapping("/debug/create-session")
    String createSession(HttpServletRequest request) {
        request.getSession(true); // Can still create HttpSession.
        return "session requested";
    }
}
```

The code above can create a session even when the Security chain is set to `STATELESS`, because it calls the Servlet API directly. If the application must guarantee no session is created, you must remove or replace this code path and any other components with the same behavior.

## 7. Common Paths That Can Create Sessions

To find the cause of unexpected sessions, inspect the paths below. Not every component creates a session in every configuration; behavior depends on how the component is declared and when it actually needs to persist state.

### 7.1. Servlet API in Application Code

This is the most direct and easiest source to identify:

```java
HttpSession session = request.getSession();
```

`getSession()` is equivalent to requesting a session and creating a new one if none exists. The explicit form:

```java
HttpSession session = request.getSession(true);
```

If you only want to read an existing session without creating a new one, use:

```java
HttpSession session = request.getSession(false);
if (session != null) {
    Object value = session.getAttribute("preference");
}
```

When hunting for unexpected sessions, search for all calls to `getSession()` and `getSession(true)` in controllers, filters, interceptors, listeners, and internal libraries. A helper that looks like it only reads state may inadvertently call `getSession()`.

### 7.2. `HttpSessionRequestCache`

In a form login application, Spring Security can save an intercepted request so that after successful authentication, the user is redirected back to the original URL. `HttpSessionRequestCache` stores `SavedRequest` in the session. When this feature is used and no suitable session exists, it can create a session to store the request.

This is a common cause when an unauthenticated user accesses a protected URL and the response already contains a session cookie. If an API does not need to save requests for redirection, you can configure `NullRequestCache`:

```java
import org.springframework.security.web.savedrequest.NullRequestCache;

http.requestCache(cache -> cache
        .requestCache(new NullRequestCache()));
```

Do not mechanically disable request caching for web pages that need post-login redirects. Clarify the desired experience before changing it.

### 7.3. `SecurityContextRepository`

In a stateful model, `HttpSessionSecurityContextRepository` stores `SecurityContext` in `HttpSession` so the next request restores the user's identity. When authentication succeeds and state must be preserved, a session may be created or used.

In a stateless model, `NullSecurityContextRepository` does not store `SecurityContext` in a session. Spring Security can select an appropriate repository based on `SessionCreationPolicy`, though the application can also configure a custom repository. If you configure `SecurityContextRepository` manually, carefully check the implementation in use and whether it writes to the session.

### 7.4. CSRF Token Stored in Session

`HttpSessionCsrfTokenRepository` stores the CSRF token in `HttpSession`. When a token needs to be generated or read for inclusion in a response, a session may be created. Spring Security uses deferred token loading, so merely enabling CSRF does not necessarily create a session on every request; accessing the token and how forms are rendered affect timing.

If the application needs CSRF without using a session for the token, consider `CookieCsrfTokenRepository` with a solid understanding of the cookie and double-submit token model. Do not disable CSRF solely to eliminate sessions if browsers automatically send credentials via cookies; doing so can reopen CSRF vulnerabilities.

### 7.5. OAuth2 Login and Authorization Requests

The OAuth2 Login flow typically needs to retain the authorization request, state, and correlation data between redirecting to the identity provider and the callback returning. The default `HttpSessionOAuth2AuthorizationRequestRepository` stores the authorization request in the session.

Therefore, an application with a `STATELESS` policy on one filter chain should not assume the entire OAuth2 Login flow is also sessionless. If OAuth2 Login is needed, design an appropriate authorization request repository, or accept sessions on the login chain. A common solution is separating the stateless API chain from the stateful web login chain.

### 7.6. Spring MVC `@SessionAttributes`

`@SessionAttributes` instructs Spring MVC to retain certain model attributes across multiple requests in the session. When a controller places a designated attribute into the model, Spring MVC can use `HttpSession` to store the state.

```java
@Controller
@SessionAttributes("checkoutForm")
class CheckoutController {
    // Model attribute checkoutForm is maintained across multiple requests.
}
```

Do not confuse `@SessionAttributes` with `@SessionAttribute`. `@SessionAttribute` primarily reads an existing attribute from the session; it does not have the same semantics of creating and managing model attributes as `@SessionAttributes`.

### 7.7. Flash Attributes and Other Web Components

Spring MVC can use `FlashMap` to pass temporary data across redirects. `SessionFlashMapManager` stores flash attributes in the session, so a redirect flow with flash data can cause a session to appear.

Custom libraries or filters can also store state in `HttpSession`. When investigating, do not check only direct controller code; inspect framework configurations, interceptors, authentication entry points, OAuth2 clients, CSRF, flash maps, and integrated libraries.

## 8. Spring Session Changes Storage, Not Session-Creating Paths

When using Spring Session, Servlet calls to `request.getSession()` still operate through the `HttpSession` API, but the session is managed by the Spring Session repository instead of residing only in Servlet container memory.

Example:

```mermaid
flowchart TD
    A[Controller calls request.getSession] --> B[HttpSession API]
    B --> C[Spring Session filter]
    C --> D[SessionRepository]
    D --> E[(Redis or JDBC)]
```

Thus, a session created by a controller, request cache, or CSRF repository can still appear in Redis/JDBC. Switching from container sessions to Spring Session does not automatically change `SessionCreationPolicy` and does not prevent other components from creating sessions.

Conversely, once a session is created, subsequent requests can keep using the same session ID via cookie. If you want the session no longer used, invalidate or expire it according to its lifecycle; changing the policy alone does not delete existing old sessions.

## 9. Separating Stateful and Stateless Filter Chains

An application may serve both web pages using form login and APIs using bearer tokens. The two groups of endpoints have different session needs. Instead of using one shared policy for the whole application, split them into separate `SecurityFilterChain`s with clear matchers.

Structural example:

```java
@Bean
@Order(1)
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth.anyRequest().authenticated())
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .requestCache(cache -> cache
            .requestCache(new NullRequestCache()))
        .oauth2ResourceServer(oauth2 -> oauth2.jwt());
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/assets/**").permitAll()
            .anyRequest().authenticated())
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED))
        .formLogin(form -> {});
    return http.build();
}
```

This example illustrates two chains: `/api/**` APIs use JWT and are stateless; the web part uses form login and sessions. Ensure matchers do not overlap unexpectedly, `@Order` ordering is right, and a final chain handles remaining requests. APIs using bearer tokens should not accept authentication from a session cookie if the goal is to be stateless.

CSRF must also be configured according to how clients send credentials. For APIs using only an `Authorization` header bearer token explicitly attached by the client, CSRF risk differs from cookie-authenticated apps. Do not disable CSRF for the entire application just because one API chain is stateless.

## 10. Session Fixation and Rotating the Session ID

Spring Security has session fixation protection upon successful authentication. Depending on the Servlet container and configuration, it may change the current session ID or create a new session and migrate appropriate attributes. This is a session identifier management operation, not evidence that the `STATELESS` policy was ignored.

In a stateful application, test:

- Whether the ID before and after login changes according to the protection strategy.
- Whether business attributes that should be preserved remain after authentication.
- Whether the Spring Session repository updates the ID and associates data properly.
- Whether the response cookie carries the new ID and the old cookie is no longer accepted.

For stateless APIs, do not rely on session fixation protection as a token protection mechanism. Tokens must be verified by signature, issuer, audience, expiration, and an appropriate revocation policy.

## 11. How to Investigate Unexpectedly Created Sessions

When a response unexpectedly contains a session cookie or Redis/JDBC session counts increase, investigate in order:

1. Identify which request created the session and which filter chain handled that request.
2. Check the chain's policy and actual `SecurityContextRepository`.
3. Search for `getSession()` and `getSession(true)` calls in the application.
4. Inspect `HttpSessionRequestCache`, the CSRF repository, and the OAuth2 authorization request repository.
5. Check `@SessionAttributes`, flash attributes, interceptors, and custom filters.
6. Confirm whether the request sent an old session cookie; an existing session may be reused without creating a new one.
7. Check response `Set-Cookie` headers and the repository to distinguish a newly created session from an updated existing session.
8. Use logs/metrics with sensitive data masked; do not log full cookies or session IDs.

Do not conclude a session was created solely because a response has `Set-Cookie`. A cookie can be re-issued after session ID rotation or belong to another resolver. Observe `request.getSession(false)`, masked session IDs, and repository record counts in a test environment.

## 12. Testing Policies and Session Creation Paths

MockMvc can inspect the request after it passes through the filter chain. Example of a stateless endpoint not accessing a session:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(get("/api/profile")
        .header("Authorization", "Bearer test-token"))
    .andExpect(status().isOk())
    .andExpect(result -> assertThat(
            result.getRequest().getSession(false)).isNull());
```

Tests must configure an appropriate token authenticator; `test-token` here is illustrative data. Checking `getSession(false)` after the request runs confirms the request has no session in the test. You can additionally assert the response does not issue a session cookie per the configured resolver.

Another test can prove a stateless policy does not forbid application code from creating a session:

```java
mockMvc.perform(get("/debug/create-session"))
    .andExpect(status().isOk())
    .andExpect(result -> assertThat(
            result.getRequest().getSession(false)).isNotNull());
```

To test Spring Security's paths, write dedicated tests for:

- Unauthenticated request to a protected URL with a session-backed request cache.
- CSRF token rendered and saved via `HttpSessionCsrfTokenRepository`.
- OAuth2 authorization redirect saving the authorization request.
- Form login saving `SecurityContext` in the session.
- Stateless API chain not saving `SecurityContext` in the session.
- MVC controller using `@SessionAttributes`.
- Logout invalidating the session and expiring the cookie.

When using Spring Session, run integration tests with a real repository or Testcontainers to confirm sessions are saved in Redis/JDBC as expected. An in-memory MockMvc session alone does not prove the production repository works properly.

## 13. Choosing a Policy Based on Requirements

| Requirement | Typically Appropriate Policy | Additional Checks Needed |
|---|---|---|
| Form-login web app, persisting SecurityContext across requests | `IF_REQUIRED` | Request cache, CSRF, timeout, and logout |
| Every request needs a session even before having state | `ALWAYS` | Session creation cost, cookies, and cleanup |
| Another component creates the session, Security only uses existing ones | `NEVER` | Independent components may still create sessions |
| Bearer-token API not keeping SecurityContext in session | `STATELESS` | Request cache, CSRF, custom filters, and Servlet API calls |
| Web app and API in the same deployment | Multiple filter chains | Matchers, chain order, and resolver/cookie |

No single policy solves the entire architecture on its own. Identify whether sessions are used for authentication, CSRF, request caching, or business state; then choose the policy and configure the appropriate components.

## 14. Common Misconceptions

| Misconception | Reality |
|---|---|
| `STATELESS` forbids the entire application from calling `getSession()` | The policy controls Spring Security behavior; application code can still create sessions |
| `NEVER` and `STATELESS` are the same | `NEVER` can use an existing session; `STATELESS` does not use sessions to read/save SecurityContext |
| `IF_REQUIRED` only creates sessions when users log in | Request cache, CSRF, OAuth2, and MVC code can also need a session |
| Not seeing `JSESSIONID` means no session exists | Spring Session may use a different cookie name; check request/session/repository |
| Using Spring Session prevents sessions from being created | Spring Session changes storage; it does not remove session API call paths |
| Disabling CSRF is a good way to avoid sessions | Can open CSRF risks if credentials are sent automatically by cookies |
| Changing policy deletes old sessions | Old sessions persist until invalidated or expired per repository |

## 15. Implementation Checklist

- Choose `ALWAYS`, `IF_REQUIRED`, `NEVER`, or `STATELESS` based on how the application authenticates and stores state.
- Check each `SecurityFilterChain`, its matcher, and application order.
- Identify the `SecurityContextRepository` and `RequestCache` in use.
- Audit the CSRF token repository, OAuth2 authorization request repository, and Spring MVC session attributes.
- Search for `getSession()`/`getSession(true)` calls in code and internal libraries.
- If a stateless API is required, use per-request authentication and ensure `SecurityContext` is not saved in a session.
- Keep CSRF protection suited to how browsers send credentials; do not disable it globally out of habit.
- Test requests that do not create sessions, requests that intentionally create sessions, login, redirects, CSRF, OAuth2, and logout.
- With Spring Session, verify cookies, repository, TTL, and behavior across multiple instances.
- Do not log cookies/session IDs or authentication data.

`SessionCreationPolicy` is one part of session security design, not a master switch governing every `HttpSession` call across the entire application. `ALWAYS` always creates, `IF_REQUIRED` creates when needed, `NEVER` does not proactively create yet still uses existing sessions, and `STATELESS` does not use sessions to maintain `SecurityContext`. When combined with Spring Session, audit request cache, CSRF, OAuth2, Spring MVC, and application code to fully understand every path that can create a session.
