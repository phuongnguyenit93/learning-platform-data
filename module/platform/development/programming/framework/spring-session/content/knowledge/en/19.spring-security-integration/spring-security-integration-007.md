# Request Cache, CSRF Tokens, and Security-Generated Session Attributes

When Spring Security protects an application using Spring Session, the session may hold several pieces of data created by the security layer itself. `SecurityContext` holds the verified authentication information; the request cache keeps the original request to redirect users back to the page they wanted after logging in; the CSRF token repository can store anti-forgery tokens. This data is stored via `HttpSession` or `WebSession`, enabling Spring Session to persist it to Redis/JDBC and share it across instances.

Security attributes have different lifecycles and purposes. A saved request is not authentication info; a CSRF token does not prove the user is logged in; `SecurityContext` should not be constructed directly from request data. Deleting the wrong attribute can break login continuation or CSRF verification. Keeping data too long can bloat sessions and leave stale information around after a workflow has finished.

In `SPRING_SESSION`, this topic focuses on how Spring Security uses sessions, how attributes are persisted by Spring Session to the shared store, and how to configure and test request caching, CSRF tokens, and authentication lifecycle changes in a multi-instance system.

## 1. Security Data Commonly Stored in a Session

In a Servlet application with session-based authentication, you may encounter the following data groups:

| Data | Managing Component | Purpose |
|---|---|---|
| `SecurityContext` | `SecurityContextRepository`, typically including `HttpSessionSecurityContextRepository` | Keeps the authenticated `Authentication` across requests |
| Saved request | `RequestCache`, typically `HttpSessionRequestCache` | Remembers the request to return to after login |
| CSRF token | `CsrfTokenRepository`, typically `HttpSessionCsrfTokenRepository` by default in session-based apps | Matches the state-changing request's token against the issued token |
| Session metadata | Spring Session repository | ID, access time, timeout, and metadata needed for session lifecycle |
| Auxiliary auth data | Spring Security or application | Data needed for authentication workflows, MFA, or login state transitions |

Internal attribute names may depend on implementation and version. For example, `SPRING_SECURITY_CONTEXT` and `SPRING_SECURITY_SAVED_REQUEST` are common names in the Servlet stack, yet applications should use the `SecurityContextRepository`, `RequestCache`, and `CsrfTokenRepository` APIs instead of reading or modifying internal keys via hardcoded strings.

Spring Session does not decide the security meaning of attributes on its own. It provides the session abstraction and persists changes via the repository. Spring Security is responsible for creating, reading, updating, and removing that security data along the filter chain and authentication flow.

## 2. Spring Session Must Run Before Spring Security in the Servlet Filter Chain

In Servlet applications, Spring Session uses `SessionRepositoryFilter` to replace container-managed `HttpSession` with repository-backed sessions. Spring Security then calls `request.getSession()` or reads the session through Servlet abstractions.

Therefore, `SessionRepositoryFilter` must execute before `springSecurityFilterChain`. With the right order, Spring Security works against the `HttpSession` wrapped by Spring Session; `SecurityContext`, saved request, and CSRF token attributes are written into the shared session store.

```mermaid
flowchart TD
    A[HTTP request + session cookie] --> B[SessionRepositoryFilter]
    B --> C[Read session from Redis/JDBC]
    C --> D[Spring Security filter chain]
    D --> E[SecurityContext / RequestCache / CSRF]
    E --> F[Controller or authentication endpoint]
    F --> G[SessionRepositoryFilter saves changes]
    G --> H[Redis/JDBC shared repository]
```

Spring Boot typically registers filters automatically in the integrated order. If you register filters manually or use multiple `FilterRegistrationBean`s, verify the actual order. If Spring Security runs before Spring Session wraps the request, Security may see a container-managed session, causing data not to be stored in Redis/JDBC as intended.

With Redis Servlet sessions, Spring Session configuration can use `@EnableRedisHttpSession` or the corresponding auto-configuration. With JDBC, use JDBC session configuration and `DataSource` with the appropriate schema. Spring Security continues operating through `HttpSession`; you do not need to call Redis/JDBC directly inside authentication filters to save `SecurityContext`.

## 3. How Is SecurityContext Saved and Restored?

`SecurityContext` holds `Authentication`, which includes the principal, authorities, and related authentication details. For session-based apps, Spring Security uses `SecurityContextRepository` to load the context at the start of a request and save it when the authentication flow requires.

`HttpSessionSecurityContextRepository` is the implementation that stores the context in `HttpSession`. When a later request sends a valid session cookie, Spring Session loads the session from Redis/JDBC; Spring Security can restore `SecurityContext` from that session and establish the context for the current request.

High-level flow:

1. The user submits login credentials.
2. An authentication filter or authentication manager verifies credentials.
3. Spring Security creates an authenticated `Authentication` and places it into `SecurityContext`.
4. Session fixation protection may rotate the session ID after authentication.
5. `SecurityContextRepository` saves the context to the session as configured.
6. Spring Session writes the session to Redis/JDBC at the request's save boundary.
7. Subsequent requests carry the session ID cookie; Spring Session restores the session and Spring Security loads the context.

In modern Spring Security versions, saving `SecurityContext` is explicitly managed by authentication mechanisms and `SecurityContextRepository`; do not assume calling `SecurityContextHolder.setContext()` alone automatically persists the context in every configuration. If you write a custom authentication filter, integrate the proper repository and call `saveContext` per contract.

Illustrative example for a custom authentication flow:

```java
Authentication authentication = authenticationManager.authenticate(token);
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);
SecurityContextHolder.setContext(context);

securityContextRepository.saveContext(context, request, response);
```

This snippet only illustrates the save responsibility in a custom Servlet flow. In typical apps, use form login, OAuth2 login, or built-in authentication filters so Spring Security manages these steps. Never trust or persist a principal or authorities sent directly by the client.

## 4. RequestCache and Saved Requests

`RequestCache` remembers a request that was intercepted because the user was not logged in. For instance, the user visits `/orders/42`, but the endpoint requires authentication. Spring Security can store request details, send the user to the login page, and after successful login redirect back to `/orders/42`.

In the Servlet stack, `HttpSessionRequestCache` typically stores `SavedRequest` in `HttpSession`. Because the session is managed by Spring Session, the saved request survives even if the login request and subsequent request are handled by different instances.

```mermaid
sequenceDiagram
    participant U as Browser
    participant S as Spring Security
    participant R as Spring Session
    participant D as Redis/JDBC
    U->>S: GET /orders/42 (unauthenticated)
    S->>R: Save SavedRequest to HttpSession
    R->>D: Persist session
    S-->>U: Redirect /login
    U->>S: POST /login + session cookie
    S->>R: Restore session and SavedRequest
    S-->>U: Redirect back to /orders/42
    U->>S: GET /orders/42
```

A saved request typically retains the URL, method, headers, and request details needed for redirection. Never put secrets in query strings or URLs, since URLs can appear in browser history, proxy logs, analytics, and referrer headers. The request cache is not a place to store large form bodies or business payloads for recovery.

### 4.1. Default RequestCache Configuration

For Servlet, you can explicitly configure `HttpSessionRequestCache`:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/assets/**").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .requestCache(cache -> cache
            .requestCache(new HttpSessionRequestCache()));

    return http.build();
}
```

This configuration illustrates an app needing redirects back to the original request. If using the corresponding default configuration, there is no need to recreate the bean just to keep the same behavior.

### 4.2. When to Disable or Limit RequestCache?

Stateless APIs typically return `401 Unauthorized` instead of redirecting to a login form. In this case, saving a request in the session can create unnecessary sessions and increase storage overhead.

You can use `NullRequestCache`:

```java
http.requestCache(cache -> cache
        .requestCache(new NullRequestCache()));
```

Some applications need to cache only certain safe requests, such as GET requests for HTML pages, while ignoring API requests or requests unsuitable for redirection. In that case, configure a `RequestMatcher` on `HttpSessionRequestCache` as needed. Do not unconditionally save every request if the application has many upload endpoints, APIs, or URLs containing sensitive data.

After successful login, the saved request is used for navigation and removed according to request cache logic. If a custom authentication flow fails to consume or clear the saved request properly, the session may keep stale data and cause wrong redirects on future logins.

## 5. CSRF Tokens and Sessions

Cross-Site Request Forgery (CSRF) happens when the browser automatically sends a user's credentials to an application while another site triggers an unintended request. Session cookies are automatically sent by browsers based on domain/path/`SameSite`, so session-based apps generally need CSRF protection for state-changing operations.

A CSRF token is a random value issued by the server that the client must send back in requests. The server compares the received token against the stored token or verifies it via the repository. The token does not replace authentication, does not replace authorization, and is not a session ID.

In the Servlet stack, `CsrfFilter` uses `CsrfTokenRepository`. `HttpSessionCsrfTokenRepository` stores the token in `HttpSession`, allowing Spring Session to store the token in Redis/JDBC alongside the session. Spring Security may defer token creation until the token is actually accessed; therefore, not every anonymous request creates a session solely because CSRF is enabled.

### 5.1. Configuring HttpSessionCsrfTokenRepository

You can explicitly declare a session-based repository:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    HttpSessionCsrfTokenRepository csrfRepository =
            new HttpSessionCsrfTokenRepository();

    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/assets/**").permitAll()
            .anyRequest().authenticated())
        .csrf(csrf -> csrf
            .csrfTokenRepository(csrfRepository));

    return http.build();
}
```

In a standard session-based Servlet configuration, Spring Security already uses an appropriate CSRF mechanism by default. This snippet illustrates explicitly choosing a repository when you want to control or replace the configuration.

The CSRF token is typically exposed as a request attribute for views/templates or handlers to retrieve. Use the token through Spring Security's API; do not manually read an internal session attribute by string name to render the token.

### 5.2. Tokens in Session vs. Tokens in Cookies Differ

`HttpSessionCsrfTokenRepository` stores the token server-side in `HttpSession`. Another option is `CookieCsrfTokenRepository`, which stores the token in a cookie and commonly uses cookie name `XSRF-TOKEN`, header `X-XSRF-TOKEN`, and parameter `_csrf` in standard setups.

| Repository | Where Token Is Stored | Common Use Case |
|---|---|---|
| `HttpSessionCsrfTokenRepository` | Server-side session attribute | Session-based MVC / form-login apps |
| `CookieCsrfTokenRepository` | Browser-side cookie | SPAs needing to read the token cookie and send it back in a header |

When using `CookieCsrfTokenRepository.withHttpOnlyFalse()`, JavaScript can read the cookie to attach the token to a header. This serves some SPAs, though the token cookie can be read by scripts running on the same origin; XSS remains a serious risk. `HttpOnly=false` is not the default choice for every application.

If the token lives in a cookie, that token is not stored in Spring Session merely because Spring Session is present. Distinguish the session cookie carrying the session ID from the CSRF cookie carrying the anti-CSRF token. Both can coexist, but have different purposes and lifecycles.

### 5.3. Token Masking and BREACH

Modern Spring Security versions can use `XorCsrfTokenRequestAttributeHandler` to mask the token when exposing it as a request attribute, reducing BREACH risk under certain compressed response setups. The token value rendered to a view may be masked while the repository stores the raw token. Therefore, do not manually compare the string rendered in HTML against the raw session attribute, and do not decode the token yourself.

When upgrading Spring Security, review documentation on `CsrfTokenRequestHandler`, deferred token loading, and how SPAs send tokens. A handler change can break JavaScript if the client assumes an older token format.

## 6. SessionCreationPolicy and Unintended Session Creation

Spring Security provides `SessionCreationPolicy` to control how security uses `HttpSession`:

| Policy | General Behavior |
|---|---|
| `ALWAYS` | Always create a session if none exists |
| `IF_REQUIRED` | Create a session when security needs one; common choice for session-based web apps |
| `NEVER` | Do not create a session itself, yet may still use an existing session |
| `STATELESS` | Do not create or use `HttpSession` to save/restore `SecurityContext` in the security flow |

Example:

```java
http.sessionManagement(session -> session
        .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED));
```

`IF_REQUIRED` fits when an application needs form login, request cache, or session-based CSRF tokens. Under `NEVER`, another component such as request cache or application code can still create a session; this policy does not guarantee sessions never appear. `STATELESS` prevents Spring Security from relying on `HttpSession` for the security context, yet application code can still create sessions manually if not prevented at another layer.

For APIs using bearer tokens in the `Authorization` header and not relying on cookie credentials, you can choose `STATELESS` and `NullRequestCache`. However, if an API uses cookies to automatically send access tokens or session IDs, CSRF still needs evaluation. Do not disable CSRF simply because an endpoint returns JSON or is called by JavaScript.

## 7. Session Fixation Protection After Login

Session fixation is a scenario where an attacker knows or imposes a session ID before the victim authenticates, and then uses that same ID after the victim logs in. Spring Security includes session fixation protection to change the session ID or create a new session upon successful authentication.

On Servlet containers supporting Servlet 3.1+, the typical strategy is `changeSessionId()`. Spring Session integrates with the Servlet session API to update the ID and save the session in the repository. Configuration can state this explicitly:

```java
http.sessionManagement(session -> session
        .sessionFixation(fixation -> fixation.changeSessionId()));
```

Other strategies may include migrating attributes to a new session or creating a new session depending on requirements. Default behavior depends on the Servlet environment and Spring Security version. Do not disable session fixation protection just to keep the same session ID.

After rotating the ID:

- The client-side cookie must receive the new session ID.
- The old session must no longer remain a valid credential per the chosen strategy.
- Valid attributes that must be kept—such as saved requests or CSRF state—are handled by the migration mechanism.
- All instances must read the same repository and serializer so the next request does not lose the session.

Test successful login, failed login, session ID before/after login, and subsequent requests routed to another instance.

## 8. Logout and Clearing Security Attributes

Logout in Spring Security typically coordinates several actions:

1. Clear `SecurityContext` from `SecurityContextHolder` and the repository.
2. Invalidate `HttpSession` if the logout configuration specifies ending the session.
3. Clear the CSRF token by calling `saveToken(null, ...)` on the appropriate `CsrfTokenRepository`.
4. Delete the client-side session cookie with the exact name, path, and domain.
5. Optionally delete extra cookies or send `Clear-Site-Data` if required by application policy.

Spring Security provides `LogoutFilter` and `LogoutHandler` implementations to coordinate these steps. Use standard logout DSL/handlers rather than manually removing a single session attribute.

```java
http.logout(logout -> logout
        .logoutUrl("/logout")
        .invalidateHttpSession(true)
        .clearAuthentication(true)
        .deleteCookies("JSESSIONID"));
```

When using Spring Session, the default session cookie may no longer be named `JSESSIONID` if a custom name was configured via the cookie serializer. You must delete the exact cookie name, path, and domain actually used. Spring Session's cookie resolver should also emit the appropriate cookie deletion header; do not rely on the Servlet container's default name.

A session-based CSRF token repository is cleared when the session is invalidated; logout handlers can also explicitly clear the token. If using `CookieCsrfTokenRepository`, make sure logout clears the corresponding CSRF cookie. Do not retain an old saved request after logout if that request could cause unwanted redirects on the next login.

## 9. Request Cache, CSRF, and Anonymous Session Creation

A session can be created before a user logs in because the request cache or CSRF token needs to store data. For example:

- An anonymous user opens a protected page; `HttpSessionRequestCache` saves the original request.
- A view accesses the CSRF token to render a form; `HttpSessionCsrfTokenRepository` creates/saves the token.
- The user then logs in; session fixation protection changes the session ID and preserves needed attributes according to strategy.

This explains why seeing a Redis session key does not necessarily mean a user is logged in. The session might only contain a saved request or a CSRF token. Never use session existence as proof of authentication.

To reduce unnecessary sessions for APIs:

- Use `NullRequestCache` if redirecting back to the original request is not needed.
- Choose `SessionCreationPolicy.STATELESS` when the security flow genuinely needs no session.
- Use a CSRF repository suited to the architecture; do not force-create tokens for every request if unnecessary.
- Do not store large or sensitive request data in the session.
- Monitor anonymous session ratios and session sizes to detect unintended session creation.

If the application is a session-based web form app, having anonymous sessions created by request cache/CSRF can be valid behavior. Evaluate against your use case instead of trying to eliminate every pre-login session.

## 10. Spring Session and Concurrent Session Control

Spring Security can limit the number of concurrent login sessions for a principal. With a distributed session store, the registry must see sessions across every instance. `SpringSessionBackedSessionRegistry` integrates with `FindByIndexNameSessionRepository` to look up sessions by principal in Spring Session.

Conceptual configuration example for Servlet:

```java
@Bean
SpringSessionBackedSessionRegistry<? extends Session> sessionRegistry(
        FindByIndexNameSessionRepository<? extends Session> repository) {
    return new SpringSessionBackedSessionRegistry<>(repository);
}
```

Generic types and repository injection must match the implementation/version in your project. To limit sessions, configure session management with `maximumSessions(...)` and the corresponding registry. Ensure the principal index is populated consistently; if the index lacks the principal name, the registry cannot find all sessions.

In a multi-instance system, test logging in on A, logging in again on B, and verifying the `maximumSessions` policy is enforced across both. Also verify expired or logged-out sessions are removed from the registry per the repository's lifecycle.

## 11. Security Attributes Can Outlive a Business Workflow

A session can live longer than a single business workflow. If request cache or CSRF state is not cleaned up at the right time, stale data may remain until the session expires. Examples:

- A saved request from an old URL persists after the user navigated to a different workflow.
- A CSRF token created for an anonymous session is migrated after login; keep it via security mechanisms rather than copying the raw token manually.
- `SecurityContext` remains after the application only removed one custom attribute.
- Temporary MFA details are not cleared after authentication finishes or is canceled.
- A principal index becomes stale if a session is deleted outside the repository or resolvers are inconsistent.

Use the appropriate API to manage each type of data. `RequestCache.removeRequest(request, response)` handles saved requests; `CsrfTokenRepository.saveToken(null, request, response)` clears the token per repository; `SecurityContextRepository` and logout handlers manage context; `HttpSession.invalidate()` terminates the entire session.

Do not destroy the entire session just to clear a saved request if the user still needs other valid attributes. Conversely, on logout or account revocation, deleting a single custom attribute is insufficient to end authentication.

## 12. WebFlux Integration: WebSession and Reactive Repositories

In WebFlux, the corresponding security components use `WebSession` instead of `HttpSession`:

| Feature | Servlet | WebFlux |
|---|---|---|
| Session abstraction | `HttpSession` | `WebSession` |
| Saving security context | `HttpSessionSecurityContextRepository` or corresponding repository | `WebSessionServerSecurityContextRepository` |
| Request cache | `HttpSessionRequestCache` | `WebSessionServerRequestCache` |
| Session-based CSRF token | `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| Session integration | `SessionRepositoryFilter` | `WebSessionManager` and `ReactiveSessionRepository` |

WebFlux can configure request cache and CSRF repository explicitly:

```java
@Bean
SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
    http
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers("/login", "/assets/**").permitAll()
            .anyExchange().authenticated())
        .requestCache(cache -> cache
            .requestCache(new WebSessionServerRequestCache()))
        .csrf(csrf -> csrf
            .csrfTokenRepository(new WebSessionServerCsrfTokenRepository()));

    return http.build();
}
```

This is an example for a WebFlux application using sessions. Publishers and `WebSession` persistence operations are coordinated by the framework within the reactive lifecycle. Do not call `block()` or `subscribe()` to save security state. If building a stateless API, choose repositories and request caches that do not depend on `WebSession` according to an appropriate architecture.

Do not mix Servlet filters, `HttpSession`, and `SessionRepositoryFilter` into a WebFlux security chain. The two stacks have separate abstractions and filter chains even when both use Spring Session as the shared store.

## 13. Securing Cookies and Tokens

Session cookies and CSRF token cookies can coexist, but must be configured separately:

| Cookie | Contents | Attributes to Consider |
|---|---|---|
| Session cookie | Opaque session ID | `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, lifetime |
| CSRF cookie | CSRF token when using `CookieCsrfTokenRepository` | `Secure`, `SameSite`, path/domain, and `HttpOnly` per SPA needs |

Session cookies should generally be `HttpOnly` so JavaScript cannot read the session ID. A CSRF cookie in an SPA may need `HttpOnly=false` so the client can read the token and send it back in a header; if choosing this approach, evaluate XSS, CSP, and how the token is transmitted. `SameSite` is an additional CSRF mitigation layer, not a reason to automatically disable CSRF tokens across every application.

Always use HTTPS in production and set `Secure` appropriately. If TLS terminates at a reverse proxy, configure forwarded headers and secure-cookie detection properly; do not let the application infer internal plain HTTP requests and issue non-Secure cookies.

## 14. Testing Request Cache

Testing request caching must go through the filter chain and verify both redirection and session behavior:

1. Send an anonymous request to a protected endpoint.
2. Verify the application saves the saved request as configured and redirects to the login entry point.
3. Authenticate successfully using the same session cookie.
4. Verify the response navigates to the saved URL if that is the intended policy.
5. Send another request and verify the old saved request was consumed/cleared.
6. Verify an API using `NullRequestCache` does not create a session just to save a redirect.
7. Test URLs with sensitive query parameters and verify the application does not put secrets into the saved request/logs.

With Spring Session Redis/JDBC, integration tests should verify the saved request can be read by another instance when the initial request and login request hit two different nodes. Do not test only with a mock `HttpSession` in unit tests.

## 15. Testing CSRF Tokens

Cases to verify:

| Case | Expected Outcome |
|---|---|
| GET form with token | Token is rendered via the appropriate handler/view |
| POST missing token | Request is rejected per CSRF policy |
| POST valid token | Request passes the CSRF filter if other conditions are valid |
| POST invalid token | Request is rejected |
| Session-based token | Token is saved in the session and readable across another instance |
| Cookie token repository | Token cookie is issued and client sends matching header |
| Logout | Token is cleared per repository and cookie if present |
| Session fixation after login | Token/context is handled properly according to rotate/migrate strategy |
| Deferred token | Requests not accessing the token do not necessarily create a session just because CSRF is enabled |
| Token masking | Client uses the exact token rendered by the current handler, rather than comparing raw values |

When using MockMvc, Spring Security provides test support such as `csrf()` to simulate requests with valid tokens or missing/invalid tokens. For WebFlux, use `WebTestClient` and its corresponding test support. Integration tests with Redis/JDBC must verify tokens/sessions are genuinely stored and shared.

## 16. Testing SecurityContext and Session Fixation

Authentication tests must verify:

- Unauthenticated requests have no authenticated `SecurityContext`.
- Successful login saves the context via the repository as configured.
- The session ID rotates or a new session is created per the session fixation strategy.
- The new cookie is sent to the browser and subsequent requests use the new ID.
- A subsequent request on another instance restores the correct principal and authorities.
- Logout clears the context and terminates the session per policy.
- Expired or revoked sessions cannot restore the old context.

Do not check only `SecurityContextHolder` within the same request; the context may exist temporarily in the thread/request without being persisted. Send a subsequent request with the cookie and inspect the result after the repository has saved it.

## 17. Common Errors and Remedies

| Symptom | Possible Cause | Remedy |
|---|---|---|
| Login succeeds but next request becomes anonymous | `SecurityContext` not saved or wrong filter order | Check `SecurityContextRepository`, `saveContext` in custom flows, and Spring Session filter order |
| Post-login redirect does not return to original URL | Request cache disabled, saved request lost, or authentication success handler ignores cache | Check `RequestCache` and success handler |
| API creates sessions unnecessarily | `HttpSessionRequestCache` or session CSRF repository creating state | Use `NullRequestCache`, review `SessionCreationPolicy` and CSRF architecture |
| CSRF token invalid after deploy | Stale cookie/session token, handler or repository changed | Check token repository, masking, cookies, and rolling update compatibility |
| Request still authenticated after logout | Only client cookie deleted or only custom attribute cleared | Invalidate server-side session and clear SecurityContext via logout flow |
| Stale saved request causes wrong redirect | Request cache not consumed/cleared in custom login flow | Use standard success handler/request cache and remove request when needed |
| Two instances do not see SecurityContext | Different namespace, serializer, or repository | Align Redis/JDBC target, namespace, serializer, and filter order |
| Session exists yet user is not logged in | Session created by CSRF or request cache | Do not treat session existence as proof of authentication |
| Concurrent session control does not work | Missing principal index or registry not using Spring Session | Use `SpringSessionBackedSessionRegistry` and verify principal resolver |
| CSRF cookie not deleted on logout | Cookie repository not cleared or mismatched cookie path/domain | Configure logout handler and delete matching cookie attributes |

## 18. Safe Configuration Process

When integrating Spring Security with Spring Session, follow this order:

1. Determine whether the application uses Servlet or WebFlux and select the matching session/security abstractions.
2. Configure the shared Spring Session repository; ensure the filter or `WebSession` integration runs in the proper position.
3. Choose `SessionCreationPolicy` based on needs; avoid creating sessions for APIs that need no state.
4. Choose an appropriate `RequestCache`: session-backed for redirect flows, `NullRequestCache` for stateless APIs.
5. Choose `CsrfTokenRepository`: session-backed for form/session apps or cookie-backed for SPAs when architecture requires.
6. Let `SecurityContextRepository` manage the context; custom authentication must save the context per contract.
7. Keep session fixation protection and verify the new cookie ID after login.
8. Use standard logout handlers to clear context, invalidate the session, and delete CSRF/session cookies.
9. If limiting concurrent sessions, configure the principal index and `SpringSessionBackedSessionRegistry`.
10. Test saved requests, CSRF, login, session rotation, logout, and cross-instance access with real Redis/JDBC.

Request cache, CSRF tokens, and `SecurityContext` can coexist inside the same session yet serve three distinct purposes. Spring Security manages their semantics and lifecycles; Spring Session persists state through the repository for instances to share. When selecting the right repository, filter order, session creation policy, and logout flow, applications can maintain consistent authentication flows without creating unnecessary sessions or accidentally losing security data.
