# Stateless Applications and Verifying No Unexpected Sessions Are Created

Spring Security can authenticate each request without maintaining an `HttpSession` across requests. This is the stateless model commonly used for REST APIs authenticating via access tokens in the `Authorization` header. Each request carries its own credentials; the server validates the token, creates `Authentication` for the current request, and finishes the request without storing `SecurityContext` in a session.

However, setting `SessionCreationPolicy.STATELESS` does not automatically guarantee the entire application never creates a session. Controllers, custom filters, CSRF token repositories, request caches, form login flows, OAuth2 login, or other libraries can still call `getSession()`. To verify an application genuinely creates no unexpected sessions, you must inspect the full security chain, application code, and Spring Session store.

This lesson explains what stateless means in Spring Security, how to configure an API without `HttpSession`, components that can accidentally create sessions, how `STATELESS` differs from `NEVER`, and a multi-layer testing approach to prove no sessions or session cookies are created.

## 1. Where Do Stateful and Stateless Differ?

In a stateful model, the server stores login state across requests. The browser typically sends a session ID cookie; Spring Session uses that ID to look up `SecurityContext` and other attributes in Redis or JDBC.

Stateful flow:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as Application
    participant S as Spring Session
    participant R as Redis/JDBC
    B->>A: Login request
    A->>S: Create HttpSession
    S->>R: Save session and SecurityContext
    A-->>B: Set-Cookie session ID
    B->>A: Subsequent request with cookie
    A->>S: Load session by ID
    S->>R: Read SecurityContext
    R-->>S: Session data
    S-->>A: Authentication context
~~~

In a stateless model, the server does not use `HttpSession` to maintain authentication state across requests. The client sends a token on every request; the server validates the token and constructs `Authentication` for the current request.

Stateless flow with bearer tokens:

~~~mermaid
sequenceDiagram
    participant C as API Client
    participant A as API
    participant V as Token Validator
    C->>A: Request + Authorization: Bearer token
    A->>V: Verify signature, issuer, audience, expiry
    V-->>A: Valid claims
    A->>A: Create Authentication for request
    A-->>C: Response
    Note over A: Do not save SecurityContext into HttpSession
~~~

| Criterion | Stateful | Stateless |
|---|---|---|
| Auth state across requests | Stored in session/repository | Resent in token or credential on every request |
| Client-side identifier | Typically a session cookie | Typically an Authorization bearer token |
| Saving SecurityContext | Can be stored in HttpSession | Not stored in HttpSession |
| Logout | Can invalidate session | Typically revoke token, wait for token expiry, or use denylist/rotation |
| Sharing state across instances | Needs shared session repository | Each node validates tokens with the same trust configuration |
| Immediate revocation capability | Delete session in repository | Requires separate revocation mechanism if token has not expired |
| Impact when using Spring Session | Creates, reads, updates, and deletes sessions | No need to create sessions for stateless APIs |

Stateless does not mean the server holds no state whatsoever. The server can still store audit logs, rate limits, refresh tokens, denylists, or business data. What it means here is that requests do not depend on `HttpSession` to restore `SecurityContext`.

## 2. What Does SessionCreationPolicy.STATELESS Mean?

Spring Security provides session creation policies in `SessionCreationPolicy`:

| Policy | Behavior |
|---|---|
| ALWAYS | Always create an HttpSession |
| IF_REQUIRED | Create an HttpSession when Spring Security needs one |
| NEVER | Do not proactively create an HttpSession, but may use an existing HttpSession |
| STATELESS | Do not create an HttpSession and do not use an HttpSession to obtain SecurityContext |

The distinction between `NEVER` and `STATELESS` is critical. `NEVER` can still use an existing session, so `SecurityContext` may still be loaded from an old session. `STATELESS` does not use `HttpSession` to restore `SecurityContext`.

Configuration example:

~~~java
http.sessionManagement(session -> session
    .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
);
~~~

For bearer-token-authenticated APIs, this is typically the right policy. However, this policy describes Spring Security's behavior. It does not forbid application code or custom libraries from independently calling `request.getSession()`.

If a controller calls:

~~~java
request.getSession();
~~~

the Servlet container or Spring Session can still create a session even if the security policy is `STATELESS`. Therefore, you must also audit code outside Spring Security.

### STATELESS Does Not Mean Disabling All of Spring Session

If an application has the Spring Session filter, the filter may still be registered for requests. The mere presence of the filter does not necessarily create a session. A session is usually created only when a component requests `getSession(true)` or uses an API that triggers session creation.

An application may use Spring Session for a stateful UI section while using a separate stateless security chain for `/api/**`. In this case, verify that API requests do not trigger filters or controllers that unintentionally use sessions.

## 3. Configuring a Stateless API with Spring Security

The example below illustrates a REST API using OAuth2 Resource Server with JWT bearer tokens:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.context.NullSecurityContextRepository;
import org.springframework.security.web.savedrequest.NullRequestCache;

@Configuration
public class SecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .securityContext(context -> context
                .securityContextRepository(new NullSecurityContextRepository())
            )
            .requestCache(cache -> cache
                .requestCache(new NullRequestCache())
            )
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/api/public/**").permitAll()
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
            );

        return http.build();
    }
}
~~~

This example assumes the API uses a bearer token in the `Authorization` header, the token is not automatically sent by the browser like a cookie, and authentication does not rely on cookies. When an API uses cookie authentication or credentials automatically attached by the browser, evaluate CSRF before disabling CSRF protection.

Key configurations:

- `securityMatcher` limits this chain to `/api/**`.
- `STATELESS` indicates Spring Security does not use `HttpSession` for `SecurityContext`.
- `NullSecurityContextRepository` neither saves nor loads `SecurityContext` via session.
- `NullRequestCache` does not store requests to continue after login.
- `oauth2ResourceServer` validates bearer tokens per request.
- CSRF is disabled in the example under the assumption that the API strictly uses bearer tokens not automatically sent by the browser.

If an application has both a stateful web UI and a stateless API, declare separate chains for each scope. Higher-priority `@Order` chains are evaluated first; requests must match the right matcher. Ensure a fallback chain exists for remaining URLs if the application requires protecting them.

Do not copy the configuration above verbatim if your API uses cookies, HTTP Basic with browser-managed credentials, form login, or other mechanisms that can automatically send credentials. Determine how clients transmit credentials before deciding CSRF and session policies.

## 4. SecurityContext Is Created and Cleared on Every Request

In a stateless model, Spring Security still needs `SecurityContext` while processing a request. When a bearer token is valid, the resource server creates an `Authentication` and places it in `SecurityContextHolder` so authorization can inspect the principal and authorities.

That does not require saving `SecurityContext` into `HttpSession`. `SecurityContext` is used within request scope and cleared when the request completes.

With `NullSecurityContextRepository`, the context is not saved to a session for the next request to reload. The next request must send the token and be authenticated anew.

Several custom mechanisms can alter this behavior:

- A custom `SecurityContextRepository` might store the context in `HttpSession`.
- A custom filter might call `getSession()` to store the principal.
- An `AuthenticationSuccessHandler` might create a session or store login state.
- `RequestCache` might save a request before redirecting to a login page.
- A filter running outside the chain might create a session before Spring Security processes the request.

When auditing statelessness, inspect every place that creates or saves `SecurityContext`, not just `SessionCreationPolicy`.

### RequestAttributeSecurityContextRepository

In some applications, the context may need to survive across dispatches of the same request, such as an `ERROR` dispatch. `RequestAttributeSecurityContextRepository` stores the context in a request attribute rather than `HttpSession`. This remains request-scoped state, not a cross-request session.

If persistence across multiple requests is needed, choose a different mechanism and understand whether it creates a session. For stateless bearer tokens, each request normally re-authenticates the token.

## 5. RequestCache Can Create a Session

`RequestCache` saves the original request when an unauthenticated user accesses a protected resource, so they can be redirected back after authentication.

In a stateful web app, saving requests in `HttpSession` is helpful behavior. In a stateless API, there is no interactive login page to return to an old URL; saving the request is unnecessary.

Use `NullRequestCache`:

~~~java
http.requestCache(cache -> cache
    .requestCache(new NullRequestCache())
);
~~~

If the API returns 401, the client handles obtaining a token and retries the request. The server does not need to keep the original request in `HttpSession`.

Inspect custom `RequestCache` implementations and redirect handlers too. A hand-written request cache can store data in the session even when `SessionCreationPolicy` is `STATELESS`.

## 6. CSRF and Sessions: Do Not Disable Protection Mechanically

CSRF depends on how browsers send credentials. If a browser automatically attaches an authentication cookie, an external site can trigger a request carrying that cookie to the application. In that case, CSRF remains a concern even when the application sets `SessionCreationPolicy.STATELESS`.

Several scenarios:

| Authentication Method | Are Credentials Automatically Sent on Cross-Site Requests? | Evaluation Direction |
|---|---|---|
| Bearer token in Authorization header explicitly attached by JS/client | Usually not automatic | May configure CSRF differently for pure bearer APIs after auditing all credentials |
| Session cookie | Yes, per browser cookie policy | Requires CSRF protection |
| JWT stored in cookie | Yes, if cookie is sent automatically | Still requires CSRF protection |
| HTTP Basic cached and auto-sent by browser | Can be automatic | Must evaluate CSRF |
| API key in header explicitly added by client | Usually not automatic | Evaluate based on how client stores and sends key |

If the API strictly uses bearer tokens in the `Authorization` header, does not use authentication cookies, and has no other automatic credential mechanism, you can disable CSRF for the API chain. However, if tokens are stored in cookies, `STATELESS` does not eliminate CSRF risk.

If you need CSRF tokens while avoiding `HttpSession`, you can use another repository such as `CookieCsrfTokenRepository` under the double-submit cookie pattern, combined with header token verification and proper cookie settings. CSRF cookies and authentication cookies serve different purposes; design carefully so no vulnerability is introduced.

CORS also does not replace CSRF. CORS decides whether the browser allows JavaScript to read cross-origin responses; CSRF concerns whether requests can be dispatched with automatically attached credentials.

## 7. Spring Security Features That Commonly Need Sessions

An API marked `STATELESS` can still encounter sessions if features designed for stateful flows are enabled.

| Component/Feature | Why It May Use a Session | Handling for Stateless APIs |
|---|---|---|
| Form login | Saves SecurityContext, saved requests, and login state | Use bearer/resource server for API or split chains |
| Default RequestCache | Saves request to return to after login | Use NullRequestCache |
| HttpSessionSecurityContextRepository | Stores SecurityContext in HttpSession | Use NullSecurityContextRepository for stateless chain |
| CSRF with HttpSessionCsrfTokenRepository | Stores CSRF token in session | Disable only if credentials are not auto-sent; if token needed, choose suitable repository |
| OAuth2 Login | Authorization request/state usually saved across redirects | Use a separate stateful chain for browser login; do not force redirect flow stateless without alternative storage |
| SAML2 login | Request/relay state maintained across redirects | Separate from stateless bearer API or use suitable persistence |
| Concurrent session control | Tracks and limits login sessions | Use dedicated token/session revocation strategy for stateless APIs |
| Session fixation protection | Rotates session ID after auth | Not needed for bearer-only stateless if no session exists |
| Saved request / redirect handler | Stores post-login destination | Return 401 for APIs and let client manage |
| Custom filter | May call getSession() to write state | Audit and remove session dependencies in API |
| Controller/service | May call getSession() or save attributes | Use principal/request-scoped data instead of session |

OAuth2 Login and SAML2 browser flows have state requirements across redirects. Do not simply turn off the session policy on the chain handling browser login without a safe alternative for storing authorization requests and checking state. Splitting URL/API chains is usually easier to control.

## 8. Separating Stateful and Stateless Chains

An application can serve both session-based web pages and stateless APIs.

Conceptual example:

~~~java
@Bean
@Order(1)
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .sessionManagement(s -> s
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
        )
        .securityContext(c -> c
            .securityContextRepository(new NullSecurityContextRepository())
        )
        .requestCache(c -> c.requestCache(new NullRequestCache()))
        .authorizeHttpRequests(a -> a.anyRequest().authenticated())
        .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()));

    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain webChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(a -> a
            .requestMatchers("/assets/**", "/login").permitAll()
            .anyRequest().authenticated()
        )
        .formLogin(Customizer.withDefaults());

    return http.build();
}
~~~

This example only illustrates separating responsibilities; configure appropriate CSRF and logout for the web chain. The first chain matches `/api/**`; the second handles the rest. Without proper matchers or a fallback chain, some requests could remain unprotected unintentionally.

Do not configure `STATELESS` application-wide if the web UI still needs form login, saved requests, or session-based OAuth2 login. Separate by URL, host, or security matcher.

## 9. Places Outside Spring Security That Can Create Sessions

A session can be created by any component calling the Servlet session API. Commonly overlooked sources include:

- Controllers calling `request.getSession()` to store messages or UI state.
- Services accepting `HttpServletRequest` and calling `getSession()` deep inside.
- Filters or `HandlerInterceptor`s manually writing attributes into the session.
- MVC framework features using flash attributes or redirect workflows.
- CAPTCHA libraries, multi-step wizards, or temporary upload handlers storing session state.
- Template/view engines or custom tags accessing the session.
- Error handlers storing request details to render error pages.
- Custom CSRF token repositories or request caches.
- Test helpers inadvertently creating a session before sending a request.

In source code, search for calls and dependencies such as:

~~~text
getSession(
getSession(true)
HttpSession
WebSession
setAttribute(
HttpSessionSecurityContextRepository
HttpSessionRequestCache
HttpSessionCsrfTokenRepository
~~~

Not every `setAttribute` relates to a session; check what object it is called on. Trace callers and inspect the path from controller down to repository.

Specifically, if Spring Session is configured application-wide, a session created in any filter or controller can be persisted to Redis/JDBC and trigger a session cookie. `SessionCreationPolicy.STATELESS` does not block application code from actively creating sessions.

## 10. Verifying No Session Creation with Multi-Layer Evidence

A reliable test should combine at least three kinds of evidence:

1. **Request-level:** the request has no `HttpSession` after passing through the filter chain, when checked with `getSession(false)`.
2. **Response-level:** the response does not emit `Set-Cookie` for `SESSION`/`JSESSIONID` or any custom session cookie.
3. **Repository-level:** the repository does not create/save a new session for the stateless API request, and no unexpected session records/keys appear in the store.

Each kind of evidence catches a different class of bugs. Absence of `Set-Cookie` alone does not prove no session was created: a session could be saved without the resolver emitting a cookie. Seeing no session on the request wrapper alone is also insufficient if another filter creates a session after the inspected wrapper. Repository-level observation confirms real persistence state.

### Checking Requests in MockMvc

Illustrative example:

~~~java
@Test
void bearerApiDoesNotCreateHttpSession() throws Exception {
    MvcResult result = mockMvc.perform(
            get("/api/me")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + validToken)
        )
        .andExpect(status().isOk())
        .andReturn();

    assertThat(result.getRequest().getSession(false)).isNull();

    assertThat(result.getResponse().getHeaders(HttpHeaders.SET_COOKIE))
        .noneMatch(value ->
            value.startsWith("SESSION=") ||
            value.startsWith("JSESSIONID=")
        );
}
~~~

This test must run with the real filter chain and Spring Session filter. Do not attach `MockHttpSession` to the request when checking. If the application uses a custom cookie name, add that cookie name to the assertion. If using `HeaderWebSessionIdResolver`, check the corresponding header.

Depending on MockMvc and filter wrapper setup, `result.getRequest()` may be the wrapped request or the original request. If the check does not reflect the full path, supplement with a counting repository or test against a real embedded server.

### Tracking Session Creation Commands at the Repository

You can wrap `SessionRepository` with a decorator that counts `createSession()` and `save()` invocations. In tests, reset the counter before the API request and verify no new create/save occurs due to that request.

Conceptual example:

~~~java
AtomicInteger createdSessions = new AtomicInteger();

SessionRepository<?> countingRepository =
        new CountingSessionRepository(delegate, createdSessions);

// Send API request through the real filter chain.
mockMvc.perform(get("/api/me")
        .header(HttpHeaders.AUTHORIZATION, "Bearer " + validToken))
    .andExpect(status().isOk());

assertThat(createdSessions.get()).isZero();
~~~

This is an illustrative structure; the decorator must implement the exact generic `SessionRepository` for your version and be registered as the repository actually used by `SessionRepositoryFilter`. Spying on a bean outside the execution path produces no valid evidence.

If using real Redis or JDBC, inspect keys/records in a dedicated test namespace/schema before and after the request. Never run wildcard deletes on a shared store to clean up test data.

## 11. Testing Success, Failure, and Secondary Paths

An application might avoid creating sessions on successful requests yet create sessions in error or redirect branches. Test suites should cover multiple cases:

| Test Case | Request | What to Verify |
|---|---|---|
| Valid token | GET protected API | Correct authentication, no session created |
| Missing token | GET protected API | 401, no saved request stored in session |
| Expired token | GET protected API | 401, no new session created |
| Invalid signature/audience token | GET protected API | Authentication rejected, no session created |
| Insufficient permissions | Request returning 403 | No error state saved in session |
| Public endpoint | GET public API | No session created |
| OPTIONS preflight | CORS preflight | No unexpected session created |
| Error dispatch | Handler throws error | No session created to store error |
| API logout | Revoke token or handle logout | No HttpSession created |
| API across multiple requests | Repeat token | Each request authenticates independently without session reliance |

For stateless APIs, requests without tokens typically return 401 instead of redirecting to form login. Redirecting to a login page can pull in request caching or session state if the chain is misconfigured.

Inspect response headers on both success and error paths. A session cookie may only appear on errors, redirects, or when a CSRF token is accessed.

## 12. Checking Cookies and Repository When Running Spring Session

If the application runs Spring Session Redis/JDBC, inspect within a test-dedicated namespace/schema.

With Redis:

- Use a dedicated test namespace.
- Count keys before and after the request.
- Check for newly created session keys, not just cookies.
- Never print session IDs or hash contents into reports.
- Never run `KEYS` or `FLUSHDB` on shared Redis.

With JDBC:

- Use a dedicated test schema or database.
- Count session rows before and after the request.
- Check the attributes table too.
- Never query or output `ATTRIBUTE_BYTES` contents containing `SecurityContext`.
- Verify cleanup does not skew test results.

If a stateless request passes through the Spring Session filter without calling `getSession(true)`, normally no new session should be created. However, the request might still carry an old cookie from a prior stateful flow. Verify whether the API chain ignores that cookie and does not use it to restore `SecurityContext`.

Do not conclude statelessness solely from the absence of `Set-Cookie`. A request can still use an existing session without emitting a new cookie if some component reads it. Confirm both that no session is read and no session is created.

## 13. Bearer Token Authentication Does Not Store Login State in Sessions

With OAuth2 Resource Server JWT, each request sends the token in a header:

~~~http
GET /api/me HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJ...
~~~

Resource Server verifies factors such as signature, issuer, audience, expiration time, and required claims. Spring Security then creates `Authentication` for the request.

Do not store tokens or `SecurityContext` in `HttpSession`. Tokens must be protected on the client and transmitted over TLS. Never log tokens in logs, URLs, traces, or metrics.

JWTs are typically self-contained with claims and can be verified without querying a session store. However, if the application needs to revoke tokens before expiration, you may need a denylist, introspection, or token versioning. Those mechanisms are token-specific state, not equivalent to using `HttpSession`.

If using opaque tokens with introspection, the server may call the authorization server to validate the token. This can still be stateless in the sense of not using `HttpSession`; however, requests depend on the remote validation service and require appropriate timeouts/caching.

## 14. Logout in a Stateless Model

In a session model, logout typically invalidates `HttpSession` and deletes the session cookie. With stateless bearer tokens, the server has no shared session to invalidate.

Logout strategies can include:

- The client removes the access token from memory or secure storage.
- Using short-lived access tokens.
- Revoking refresh tokens at the authorization server.
- Using token introspection or a denylist when access tokens must be revoked before expiry.
- Rotating tokens and detecting refresh token reuse.

Deleting the token only on the client does not revoke a stolen copy of the token. If security requirements demand immediate revocation, you must have a server-side mechanism checking revocation status. Do not create an `HttpSession` just to record logout state if the goal is a stateless API; use a dedicated token revocation store.

The API's logout endpoint should return a clear result without depending on a session cookie. If the app also has a stateful web UI, the web chain's logout can invalidate the session while API logout handles tokens separately.

## 15. Common Misconceptions

| Misconception | Reality |
|---|---|
| Setting STATELESS prevents the entire app from creating sessions | Only sets Spring Security's policy; other code can still call getSession() |
| NEVER is the same as STATELESS | NEVER can use an existing session; STATELESS does not use sessions to get SecurityContext |
| No Set-Cookie means no session | A session can be created/saved without emitting a cookie in that response |
| Having Spring Session filter means every request creates a session | The filter can wrap requests without creating a new session |
| Disabling CSRF is always safe for stateless APIs | Credentials in cookies are still auto-sent by browsers and vulnerable to CSRF |
| JWT means zero server-side state | Denylists, refresh tokens, audits, and rate limits can still be state |
| Not using HttpSession means no security context is needed | Authentication still exists in SecurityContextHolder during the request |
| A controller test seeing no session proves the whole system is stateless | Filters, error dispatches, and the repository must be checked separately |

## 16. Diagnosing When a Stateless API Still Creates Sessions

When discovering a `SESSION`/`JSESSIONID` cookie or new session data after an API request, check in order:

1. Did the request enter the right stateless `SecurityFilterChain`?
2. Was a different chain chosen due to wrong matcher or `@Order` ordering?
3. Is `SessionCreationPolicy` genuinely `STATELESS` for that chain?
4. Is `SecurityContextRepository` set to `HttpSessionSecurityContextRepository` or a custom repository writing to the session?
5. Is `RequestCache` saving requests into `HttpSession`?
6. Is the CSRF token repository using `HttpSession`?
7. Are `formLogin`, OAuth2 Login, or SAML2 login enabled in the same chain?
8. Does any custom filter, controller, interceptor, or service call `getSession()`?
9. Does a UI library, flash attribute, error handler, or workflow use the session?
10. Does a filter running before Spring Security create a session?
11. Does a redirect or error dispatch create a session after the initial response?
12. Is the Spring Session filter saving a session created by a component outside security?

Search for calls to `getSession(true)`, `getSession()`, and equivalent wrappers. If possible, temporarily instrument around `SessionRepository.createSession()` to record sanitized stack traces in test/staging environments. Never log real cookies or session IDs.

If only a request cookie is present with no new record created, it may be a stale cookie from an earlier stateful flow. Confirm the stateless API ignores that cookie and does not use it to restore `SecurityContext`. If the API does not need cookies, configure resolvers/routes accordingly to avoid sharing cookies between web and API.

## 17. Pre-Release Stateless Testing Matrix

A complete test suite should verify:

| Layer | Evidence | Pass Criteria |
|---|---|---|
| Security configuration | Correct chain matcher and SessionCreationPolicy | API is handled by the STATELESS chain |
| SecurityContext | NullSecurityContextRepository or non-HttpSession mechanism | Context is not persisted across requests |
| Request cache | NullRequestCache | Saved requests are not stored in session |
| CSRF | Policy aligned with how credentials are sent | CSRF not disabled when browsers auto-send auth cookies |
| Request | getSession(false) after filter chain | No new session |
| Response | Set-Cookie headers | No unexpected session cookie emitted |
| Repository | Counting decorator or store check | No new session created/saved |
| Error path | 401, 403, redirect/error dispatch | No session generated in error branches |
| Multiple instances | Send requests across different nodes | Each node validates tokens independently with no session dependency |
| Production observability | Metrics and logs | No session IDs/tokens logged; monitor abnormal createSession activity |

Testing with MockMvc is valuable, yet must run with the real filter chain. Supplement with integration tests using an embedded server and real repository to verify cookies, filter order, and persistence. When using Spring Session, use a dedicated test namespace/schema and count records/keys before and after.

## 18. Configuration and Operations Checklist

Before declaring an API stateless, confirm:

- The API uses explicitly client-sent credentials, typically a bearer token in the `Authorization` header.
- The `SecurityFilterChain` matcher selects the right API chain.
- `SessionCreationPolicy.STATELESS` is applied.
- `SecurityContextRepository` neither saves nor loads context from `HttpSession`.
- `RequestCache` does not store saved requests in the session.
- CSRF is decided based on how the browser sends credentials, not merely the "stateless" label.
- Form login/OAuth2 login/SAML flows are not enabled on the API chain if they require sessions without alternative storage.
- Custom filters, controllers, interceptors, and services do not unexpectedly call `getSession()`.
- The API returns 401/403 instead of interactive redirects if that is the API contract.
- Neither `SESSION`/`JSESSIONID` nor custom session cookies are emitted.
- The repository does not create new session records/keys due to API requests.
- Tests cover success, missing token, invalid token, 401, 403, OPTIONS, and error dispatches.
- Multiple instances share the same trust configuration and do not rely on sticky sessions.
- Logout/token revocation has a dedicated policy.
- Logs, traces, and metrics contain no tokens, cookies, or session IDs.

Statelessness is a property of the entire request path, not a single configuration line. `SessionCreationPolicy.STATELESS` and `NullSecurityContextRepository` prevent Spring Security from using `HttpSession` for authentication; `NullRequestCache` eliminates storing requests to return to. Still, every filter, controller, CSRF mechanism, and library must be audited. Only when request, response, and repository evidence together prove no unexpected sessions are created or used can an application trust that its API operates statelessly.

## References

- [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — SecurityContext Persistence](https://docs.spring.io/spring-security/reference/servlet/authentication/persistence.html)
- [Spring Security — CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring Session — HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)
