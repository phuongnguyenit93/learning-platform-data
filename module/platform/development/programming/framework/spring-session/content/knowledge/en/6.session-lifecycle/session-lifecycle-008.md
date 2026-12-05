# Invalid Identifiers, Missing Sessions, and Stale Cookies

In an application using Spring Session, the browser typically sends a cookie containing the session ID on every request. Spring Session uses that ID to look up session data in a repository such as Redis or JDBC. When the ID no longer points to a valid session, the application must treat the request as having no current session and apply the appropriate authentication policy.

A stale cookie does not necessarily mean the application is broken. The session may have expired on the server while the cookie remains in the browser; a user may reopen an old tab after logging out; or the cookie may belong to an earlier deployment. It is important to distinguish a missing session from a repository connection failure, avoid unintentionally creating new sessions, and prevent an old ID from continuing to be used as proof of authentication.

## 1. Distinguishing Request States

There are four common scenarios:

| Scenario | Symptom | Interpretation |
|---|---|---|
| No session ID | Request sends no session identifier cookie or header | Request has not requested a specific session |
| ID present but session not found | Cookie carries an ID, yet repository returns no matching session | ID may have expired, been deleted, rotated, or belong to another namespace/repository |
| Invalid ID at HTTP/cookie layer | Cookie is malformed, duplicated by name, or not sent under the right scope | Check cookie resolver and browser configuration |
| Repository unreachable | Redis/JDBC throws connection error, timeout, or query failure | Infrastructure failure; must not be treated as the session simply not existing |

The distinction between the middle two cases is critical. A session ID is a system-managed opaque value. The application should not decode it, guess its structure, or validate the ID with custom rules. The repository is what determines whether that ID points to an existing session.

**Not finding a session is not the same as a repository error.** A lookup returning null is normal when a session does not exist or has expired. Conversely, if Redis cannot be reached or a JDBC query fails, the application must handle the infrastructure failure according to operational policy. Turning every repository error into an "unauthenticated" state can mask outages and produce unpredictable security behavior.

## 2. How Does Spring Session Process the Session ID?

In a Servlet application, SessionRepositoryFilter wraps the request and response. The filter uses HttpSessionIdResolver to read the session identifier from the request, then uses SessionRepository to find the session.

With a cookie-based resolver, the typical processing flow is:

1. The browser sends the session cookie with the request.
2. Spring Session reads the cookie value as a session ID.
3. The repository looks up the session by that ID.
4. If the session exists and has not expired, the request wrapper provides the corresponding HttpSession.
5. If not found, the current request has no valid session matching the sent ID.
6. When the application calls getSession() or getSession(true), the Servlet request wrapper can create a new session on demand.
7. When the new session is saved, Spring Session sends a cookie containing the new ID back to the browser.

Diagram:

~~~mermaid
flowchart TD
    A[Request arrives with session cookie] --> B[SessionRepositoryFilter]
    B --> C[HttpSessionIdResolver reads ID]
    C --> D[SessionRepository.findById]
    D --> E{Valid session found?}
    E -->|Yes| F[Request uses current session]
    E -->|No| G[Request has no valid session]
    G --> H{Application requests session creation?}
    H -->|No| I[Continue as request without session]
    H -->|Yes| J[Create new session]
    J --> K[Save session and send new ID cookie]
~~~

The two Servlet calls behave differently:

- request.getSession(false) returns the current session if one exists; if no valid session exists, it returns null without creating a new session.
- request.getSession() is equivalent to request.getSession(true): if no session exists yet, it creates a new one.

When diagnosing stale cookies, use getSession(false) first. Calling getSession() just to inspect can automatically create a new session, write data to the repository, and obscure the original state of the request.

### Example Checking Status Without Creating a New Session

~~~java
@GetMapping("/session/status")
public ResponseEntity<String> sessionStatus(HttpServletRequest request) {
    String requestedId = request.getRequestedSessionId();
    HttpSession session = request.getSession(false);

    if (requestedId == null) {
        return ResponseEntity.ok("Request did not send a session ID");
    }

    if (!request.isRequestedSessionIdValid() || session == null) {
        return ResponseEntity.status(HttpStatus.UNAUTHORIZED)
                .body("Session is no longer valid; please log in again");
    }

    return ResponseEntity.ok("Request has a valid session");
}
~~~

This is an illustrative endpoint for an application requiring authentication. For public pages or guest flows, a non-existent session may simply be treated as anonymous state rather than returning 401. Never return session IDs in the response body or logs; a diagnostic endpoint should only display a summarized status.

getRequestedSessionId() indicates whether the request carried a session identifier. isRequestedSessionIdValid() indicates whether the request's identifier corresponds to a valid session according to the current Servlet request. When using Spring Session, these methods operate on Spring Session's request wrapper; verify behavior with integration tests against the application's real repository.

## 3. Why Are Stale Cookies Still Sent?

Cookies live in the browser, while sessions live on the server. Both sides have separate lifecycles. The browser can continue sending a cookie after the session has been deleted from the repository.

Common causes:

### Session Expires on the Server Before the Cookie

A session can expire via maxInactiveInterval or Redis/JDBC TTL. The cookie may still be within its lifetime or be a session cookie in an unclosed browser. When the browser resends the old ID, the repository can no longer find the session.

This is the most common situation when a user leaves a tab open for a long time and returns. Do not try to restore authentication data from an old cookie; the user must log in again if the endpoint requires identity.

### User Logged Out in Another Tab or Device

When a session is invalidated or deleted from a session management page, other tabs may still hold the old cookie ID in memory. The next request from such a tab will send the deleted ID.

If a user logs in on multiple devices, each browser may hold its own session cookie. Logging out one session does not necessarily delete cookies on other devices; the repository must reject the deleted ID when that device sends a request later.

### Session ID Was Rotated

After authentication, Spring Security may apply session fixation protection by changing the session ID. The old cookie may still exist in an in-flight request or a tab that has not received the new cookie. Only the active ID is accepted by the repository; the application should not maintain a copy of the old ID itself.

### Cookie Scope No Longer Matches

Browsers only send cookies according to attributes such as domain, path, secure, and SameSite. A cookie may fail to be sent when:

- The user visits a hostname different from the cookie domain.
- The application changes context path while the cookie path still points to the old path.
- The cookie has the Secure attribute but the request does not go over HTTPS as perceived by the browser.
- Cross-site navigation does not satisfy the SameSite policy.
- A reverse proxy terminates TLS without the application recognizing the original request as HTTPS.
- The application renames the cookie or switches to a new cookie name.

The case where a cookie is not sent differs from the case where a cookie is sent but the ID no longer exists. When there is no cookie, the request simply carries no session ID.

### Duplicate Cookie Names or Cookies from Another Application

Two applications on the same domain can create cookies with the same name but different paths. The browser may send multiple values with the same name. If the resolver picks the wrong value, the application may look up the wrong ID.

When deploying multiple applications or environments on the same domain, coordinate cookie name, path, domain, and Redis namespace/JDBC schema. Never share cookie names casually across applications with independent session stores.

## 4. Distinguishing Cookie Expiration from Session Expiration

A cookie can have a browser-managed lifetime, such as Max-Age or Expires. A session has a repository-managed lifetime. These two values must be designed consistently, though they are not identical.

| Cookie State | Server-Side Session State | Typical Outcome |
|---|---|---|
| Cookie still sent | Session still exists | Request loads the session |
| Cookie still sent | Session expired/deleted | Repository does not find the session; request has no valid session |
| Cookie expired and not sent | Session still exists | Request does not reference that session; server-side data may remain until TTL/cleanup |
| Cookie manually deleted | Session still exists | Similar to a request without an ID; old session may remain in repository |
| New cookie after ID change | New session is valid | Request uses the new session |

A session cookie typically has no fixed browser storage lifetime and is discarded when the browser session ends. However, browsers can restore sessions or retain data via tab restoration features; applications should not rely on closing a window to terminate a server-side session.

Server-side TTL must be the final security boundary. Even if a cookie is still sent, the repository must reject an expired session.

## 5. Handling Missing Sessions at the Application Layer

The application must clearly decide what happens when a request has no valid session. The decision depends on the endpoint type and authentication state.

| Request Type | Suggested Handling |
|---|---|
| Page requiring login | Redirect to login page or return 401 |
| API requiring authentication | Return 401 with a generic message; client can run re-authentication flow |
| Public page | Continue as anonymous; only create a session when genuinely needed |
| Request with incomplete business workflow | Require re-authentication and restore workflow from persistent data if available |
| Request using session for guest cart | May create a new session; if restoring cart, load from business store via an authenticated reference |

Do not automatically create a new session on every request just because an old cookie is invalid. Creating a session can cause the response to issue a new cookie, bloat repository storage, and make it hard to distinguish anonymous requests from newly expired ones. Only create a session when functionality genuinely needs to persist state.

### Spring Security and Invalid Sessions

Spring Security can configure a strategy to handle session IDs that are submitted but no longer valid. Example using the Java DSL:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http
        .sessionManagement(session -> session
            .invalidSessionUrl("/session-expired")
        );

    return http.build();
}
~~~

When using invalidSessionUrl, the application redirects to the specified URL. The target page must be configured not to cause a redirect loop and must permit unauthenticated access.

For REST APIs, it is usually more appropriate to use an InvalidSessionStrategy or an entry point returning 401 status and structured error content. Do not redirect API clients to HTML if the API protocol expects JSON responses.

Note: Spring Security can distinguish an invalid session from an unauthenticated request based on the requested session ID and request state. Test the configuration with the Spring Session filter running before Spring Security. If filter ordering is wrong, Spring Security may see the Servlet container's session instead of the repository-backed session.

### Avoiding "Session Expired" Warnings After Intentional Logout

A confusing situation occurs when a user clicks logout, the session is invalidated, yet the browser still holds the old cookie. When the next request goes to the login page, Spring Security may detect a requested session ID that is no longer valid and redirect to the "session expired" page, even though the user just logged out intentionally.

The solution is to delete the cookie with the exact name and scope during the logout flow, and verify whether Spring Session's resolver already issues an expired cookie. For example, Spring Security configuration can explicitly specify the cookie to delete:

~~~java
http.logout(logout -> logout
    .invalidateHttpSession(true)
    .clearAuthentication(true)
    .deleteCookies("SESSION")
);
~~~

SESSION is a common default cookie name when using Spring Session with the default cookie resolver. If the application configures a different cookie name, that exact name must be deleted. The domain and path of the deleted cookie must match the created cookie; otherwise, the browser may retain the old cookie.

Never blindly call invalidate() when request.getSession(false) returns null. Servlet implementations may throw IllegalStateException if you try to operate on an already invalidated session. When there is no current session, handle the no-session state and let the resolver/response flow manage cookies appropriately.

## 6. Cookie Resolvers and Cookie Configuration

Spring Session uses HttpSessionIdResolver to read and write session IDs. Two common types are:

- CookieHttpSessionIdResolver: reads/writes the ID using cookies; suited for traditional browsers.
- HeaderHttpSessionIdResolver: reads/writes the ID via HTTP headers; commonly used in API clients or cookie-less environments.

With the cookie resolver, DefaultCookieSerializer controls how cookies are created and deleted. You can configure the cookie serializer to control name, path, domain, Secure, HttpOnly, SameSite, and max-age.

Example serializer configuration:

~~~java
@Bean
public CookieSerializer cookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("SESSION");
    serializer.setCookiePath("/");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setSameSite("Lax");
    return serializer;
}
~~~

In real configurations, specify domain only when sharing cookies across subdomains is required. Do not set a domain broader than necessary. Authentication cookies should enable HttpOnly so JavaScript cannot read the value directly; Secure should be enabled when serving over HTTPS. SameSite should be selected according to navigation flows, SSO, and cross-site requirements of the application.

If TLS terminates at a reverse proxy, container/framework forwarded headers must be configured properly so the application recognizes the original request as HTTPS. If the application thinks the request is HTTP, Secure cookies may not be generated as intended. Do not disable Secure merely to work around a proxy misconfiguration.

When changing cookie name, path, or domain, the browser may hold the old cookie alongside the new one. During migration, plan to expire the old cookie with matching domain/path attributes. Avoid leaving two cookies with the same name and different paths coexisting long-term.

## 7. Handling Invalid IDs and Suspicious Input

A session ID is a bearer credential: anyone possessing a valid ID can be treated as holding a reference to the session. Therefore:

- Never write raw session IDs into logs, traces, metric labels, or error messages.
- Never return session IDs in API responses just for debugging.
- Do not decode or enforce UUID formatting if the resolver/repository does not guarantee IDs are UUIDs.
- Never concatenate IDs directly into SQL statements, Redis keys, or file paths; use repository APIs and parameter binding.
- Do not treat an unpredictable ID as an authorization mechanism; data must still pass authorization checks in the business layer.
- Never allow a client to submit someone else's ID and access data merely because the repository found a session.

For investigation, you can log a trace hashed with an internal log key or a separate correlation ID, paired with outcome categories such as missing, expired, or repository_error. Do not use hashed session IDs as unbounded-cardinality metric labels; instead count by status, repository, or endpoint group.

A tampered cookie can result in an ID not being found. The application does not need to return messages distinguishing "malformed ID", "ID does not exist", or "another user's session". Public responses should remain generic so they do not leak information about other users' sessions.

## 8. Distinguishing Repository Errors from Session Expiration

This is a critical boundary in multi-instance operations:

| Outcome | Example | Handling |
|---|---|---|
| Repository returns null | ID does not exist or session expired | Treat request as having no valid session; apply re-login or anonymous flow |
| Redis timeout/connection refused | Redis unavailable or network failure | Record infrastructure error, return appropriate error, and alert operations |
| JDBC exception | Database disconnected, deadlock, or schema error | Handle per database error policy; do not pretend the user logged out |
| Deserialize exception | Session written by another version or corrupted data | Record data/compatibility error, handle gracefully, and investigate root cause |
| Cookie/resolver error | Wrong cookie scope, duplicate name, or unreadable | Check response cookies, request cookies, and serializer configuration |

If the repository is temporarily unreachable, do not silently create an anonymous session and allow sensitive operations to continue. Such behavior masks outages and creates inconsistent authentication states across instances. For secured APIs, returning 5xx when the session store is unavailable is usually more honest than returning 401; 401 means the request is unauthenticated, whereas 5xx indicates the system could not determine session state due to an internal error.

Also distinguish deserialization errors from missing sessions. An old session may still reside in Redis/JDBC while its attribute structure is incompatible with the current application version. In that case, the repository does not simply return null; reading may throw an exception. Monitor these errors during rolling deployments and have a session data compatibility strategy.

## 9. Testing Stale Cookies and Missing Sessions

Testing controllers in isolation is not enough to verify cookie and repository behavior. Combine unit tests, MockMvc, and integration tests with Redis/JDBC when the application uses a shared store.

| Test Case | Setup | Expected Verification |
|---|---|---|
| No cookie | Send request without session cookie | getRequestedSessionId() is null; getSession(false) creates no session |
| Valid cookie | Create session, capture cookie, and resend | Session attribute is read accurately |
| Cookie with non-existent ID | Send cookie containing random/deleted ID | Request has no valid session; no ID leakage |
| Session expired on server | Create session, wait for TTL or shorten interval in test | Cookie may still be sent, yet repository returns no session |
| Logout then use old tab | Create two requests/clients sharing cookie, invalidate on first client | Second client cannot keep using the deleted session |
| Wrong cookie path/domain | Send request to different hostname/context path | Verify whether browser sends cookie per configured scope |
| Duplicate cookie names | Create two cookies with same name and different paths | Identify which value the resolver picks; eliminate ambiguous config |
| Repository unavailable | Disconnect Redis/JDBC in test environment | Infrastructure failure is identified distinctly, not turned into "session expired" |
| Session ID rotation after login | Authenticate and inspect response cookie | New ID is used; old ID no longer grants access |
| Logout | Call logout and inspect response | Session is invalidated/deleted and cookie with matching name/path/domain is expired |

A MockMvc test example can send a request carrying a non-existent session ID:

~~~java
mockMvc.perform(get("/private")
        .cookie(new Cookie("SESSION", "unknown-session-id")))
    .andExpect(status().isUnauthorized());
~~~

This is only an illustration. Actual results depend on the endpoint, Spring Security configuration, cookie name, and session ID resolver. For applications using Spring Session, integration tests must run with the filter chain and a real repository or matching test container; plain MockHttpSession does not verify TTL, cookie serialization, or multi-instance behavior.

When testing expiration, use very short timeouts in a test profile or call the session deletion API directly instead of waiting a long time. With Redis, verify the session can no longer be found via the repository; with JDBC, verify lookup returns no valid session even if the cleanup job runs later. Do not check only that the browser cookie vanished, because cookies and server-side sessions have separate lifecycles.

## 10. Diagnostic Workflow When Users Report Being Logged Out

When users report "I am being logged out randomly", collect signals in this order:

1. Determine whether the request sends the cookie/session header. If absent, check cookie name, domain, path, Secure, SameSite, and context path.
2. If an ID is present, check whether the repository finds the session. Never write raw IDs to logs.
3. If the repository returns null, compare creation time, last accessed time, timeout, and TTL. Check whether a logout flow or administrative action deleted the session.
4. If the repository throws an exception, investigate Redis/JDBC, network, pools, transactions, and deserialization errors.
5. Check whether the session ID was rotated after login, privilege change, or session fixation protection.
6. Compare cookie, namespace, and serializer configurations across instances. A differently configured node may fail to read sessions created by another node.
7. Check filter ordering to ensure every instance runs Spring Session before Spring Security and filters requiring sessions.
8. Verify with integration tests across multiple requests, multiple instances, and multiple cookie states.

Useful metrics include requests without a session ID, requests with an ID where no session is found, new session creations, invalidations/logouts, repository connection errors, deserialization errors, and lookup latency. Track by status and instance; avoid putting session IDs in metric labels.

## 11. Safe Handling Principles

When an ID is no longer valid, the application must treat the request as having no valid session. If the feature requires authentication, require the user to log in again; if it is a public feature, continue along the anonymous flow. When creating a new session, store only the minimum necessary data and never restore privileges or authentication state from an old cookie.

Stale cookies can be cleaned up when the session is invalidated or when the application actively sends an expiration response cookie with matching name, domain, and path. However, do not assume every null return from the repository automatically deletes the old cookie; test the resolver's response in specific scenarios. When creating a new session, the response may replace the cookie with a new ID; when only reading state via getSession(false), the request may not emit a new response cookie.

Finally, maintain three consistent principles across all instances:

- The repository is the source of truth for whether a session still exists.
- The cookie is merely a transport for the client's session ID; a non-expired cookie does not prove the session is still valid.
- Infrastructure failures must be distinguished from session expiration so the system never silently degrades its security state.

With these distinctions, Spring Session can safely handle requests carrying stale cookies, deleted sessions, or missing IDs, while helping operations teams pinpoint root causes when users encounter login errors.

## References

- [Spring Session — HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Spring Session — HttpSessionIdResolver API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/HttpSessionIdResolver.html)
- [CookieHttpSessionIdResolver Javadoc](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/CookieHttpSessionIdResolver.html)
- [DefaultCookieSerializer Javadoc](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/DefaultCookieSerializer.html)
- [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
