# Deleted sessions, leftover cookies, and re-authentication prompts

The session cookie in the browser typically carries a session ID. Session data itself resides in a server-side repository such as Redis or JDBC when the application uses Spring Session. These two parts have independent lifecycles: the repository may have deleted or expired a session while the browser still holds the old cookie. When that happens, the browser continues sending an invalid ID; the server cannot reconstruct the session from the cookie alone.

The application must treat this case as a nonexistent session, direct the user to the appropriate authentication flow, and clear the old cookie so subsequent requests stop sending the stale ID. If the session cookie is deleted—or the session is gone—while a Remember-Me cookie or bearer token remains valid, Spring Security can re-authenticate the user and create a new session. Therefore, clearly distinguish a cookie carrying a session ID from a credential capable of re-authenticating.

## 1. Cookies and session data live in two places

In the Spring Session model, the browser typically keeps only the session ID; session data is persisted in a shared repository. The cookie does not hold the full `SecurityContext`, shopping cart, or session attributes.

```mermaid
flowchart LR
    B[Browser] -->|Cookie: session ID| A[Spring Application]
    A --> R[SessionRepository]
    R --> D[(Redis or JDBC)]
    D -->|Session still exists| R
    R -->|Session missing / expired| A
    A -->|Re-authenticate or create new session| B
```

For example, a cookie may contain a value like `SESSION=...` or another application-configured name. This value is a session identifier, not standalone proof that the sender is authenticated.

When the repository finds the ID and the session is still valid, Spring Session supplies the session to the request. If the repository cannot find the ID because the session expired, was logged out, or was revoked by an administrator, the application cannot read the old attributes back from the cookie.

## 2. Why do cookies linger after a session is deleted?

Cookies are stored on the client according to `Expires` or `Max-Age` attributes, or as browser session cookies. Server-side sessions have their own timeout and deletion policies. The following events can cause a session to disappear before the cookie is removed:

- The idle timeout in Redis/JDBC expired.
- The user logged out and the repository deleted the session, but the response did not clear the right cookie.
- An administrator revoked the session from another device.
- An operational task wiped sessions or a data namespace.
- Redis eviction, data loss, or a database restore caused the session to disappear.
- The application changed namespace, data store, or environment, making old IDs unresolvable.

Conversely, a cookie can be cleared from the browser while session data remains in the store until TTL or cleanup runs. Therefore, cookie lifetime and server-side session lifetime must be configured and verified independently.

## 3. How is a request with an invalid session ID handled?

Suppose the browser sends a cookie containing ID `abc...`, but the repository no longer has a matching session. Essentially, the server receives an ID that does not map to any active session.

Depending on configuration, the request can take one of several paths:

1. The repository returns no session; the web/session infrastructure provides a new session if application code creates one.
2. If the endpoint requires authentication, Spring Security redirects to the login page or returns `401 Unauthorized` per the entry point.
3. If the application configures an invalid session detection strategy, it can redirect to a session-expired notice page.
4. If a valid Remember-Me credential is present, Spring Security can re-authenticate and create a new session.
5. If the application uses bearer tokens, the request may authenticate via token even though the old session cookie no longer works.

There is no universal rule that every nonexistent session ID automatically returns `401`. Behavior depends on the endpoint, filter chain, authentication entry point, request cache, and other components.

## 4. Distinguishing session cookies from Remember-Me cookies

Two cookies can coexist while serving different roles:

| Cookie/credential | Holds or represents | What can it do once the session is gone? |
|---|---|---|
| Session cookie | Session ID | Only helps the server look up the session; an old ID cannot recover deleted data |
| Remember-Me cookie | Credential for re-authentication | Can authenticate the user and create a new session if the token is still valid |
| Access token/bearer token | Request authentication credential | Can authenticate requests independently of the session, depending on configuration |

If the old session was deleted yet the user is still recognized as logged in, check Remember-Me or token mechanisms. Do not assume Spring Session restored the old session. Spring Security may have just re-authenticated and created a new session.

With persistent Remember-Me tokens, both the client cookie and server-side token must be managed. Logout must clear the credential and revoke the token per the configured Remember-Me mechanism. Deleting the session alone does not revoke Remember-Me.

## 5. Stale session cookies can cause redirect loops

A common bug occurs when an application detects an invalid session and redirects to `/login?expired`, yet the response fails to clear the old session cookie. The browser automatically sends that same cookie again on the request to the login page. If the login page or filter keeps treating that ID as an invalid session and redirecting again, the user gets stuck in a redirect loop.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Spring application
    participant R as SessionRepository
    B->>A: Request + stale session cookie
    A->>R: findById(oldId)
    R-->>A: No session
    A-->>B: Redirect /login?expired (cookie still remains)
    B->>A: GET /login + stale cookie
    A->>R: findById(oldId)
    R-->>A: No session
    Note over A,B: Without clearing the cookie or excluding the login endpoint, redirects can loop
```

The fix is to properly clear the old cookie upon detecting an invalid session or on logout, and ensure the login endpoint is not subject to a redirect strategy that loops. Cookie deletion must match the issued cookie's name, `Path`, and `Domain`.

## 6. Clearing the session cookie properly

To instruct the browser to delete a cookie, the server sends back a cookie with the matching name and scope using an expired timestamp or `Max-Age=0`. If the original cookie had `Path=/app` while the delete response uses `Path=/`, the browser can treat it as a different cookie and keep the old one.

Attributes to match or consider:

- **Name:** actual session cookie name, which may be customized.
- **Path:** path scope set when issued.
- **Domain:** original domain or host-only scope.
- **Secure:** cookie is sent only over HTTPS if enabled.
- **SameSite:** policy for sending cookies in cross-site navigation.
- **Max-Age/Expires:** set to expired so the browser removes the cookie.

With Spring Session Servlet, `HttpSessionIdResolver` is responsible for reading and writing the session ID. The default cookie resolver includes an `expireSession` mechanism via the response. If using a custom resolver, ensure `expireSession` emits an expired cookie with the exact name and scope.

Avoid hardcoding a default cookie name if your application configures different names across environments. The snippet below illustrates the cookie-clearing concept; replace with your application's actual name and scope:

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletResponse;

void expireSessionCookie(HttpServletResponse response) {
    Cookie cookie = new Cookie("APPSESSION", "");
    cookie.setPath("/");
    cookie.setHttpOnly(true);
    cookie.setSecure(true);
    cookie.setMaxAge(0);
    response.addCookie(cookie);
}
```

If the cookie was issued with a specific `Domain`, set the same domain when deleting. If using `SameSite`, you may need to write the `Set-Cookie` header according to your application's cookie policy because Servlet's `Cookie` API does not represent every attribute across all versions.

## 7. Detecting invalid sessions in Spring Security

In the Servlet stack, Spring Security can configure an invalid session strategy to handle requests carrying an invalid session ID. Example using modern DSL:

```java
http.sessionManagement(session -> session
        .invalidSessionUrl("/session-expired"));
```

Or configure a custom `InvalidSessionStrategy` if API endpoints need to return JSON rather than an HTML redirect. APIs can return `401` with a clear error code; browsers can redirect users to the login page.

Do not apply an HTML page redirect to every endpoint. An API client expecting JSON could receive an HTML redirect and misbehave. If the application defines multiple `SecurityFilterChain` beans, configure invalid-session handling on the right chain and verify request matchers.

### Notes when using Spring Session

Spring Session wraps `HttpSession` and provides a shared repository, but details of detecting invalid IDs can depend on the resolver, filters, and Spring Security/Spring Session versions. Test real requests with a cookie ID that has been deleted from the repository. Do not rely solely on unit tests of `InvalidSessionStrategy`.

An invalid session ID can also simply be an old cookie left behind after the user logged out in another tab. In that case, a "session expired" response is far more appropriate than a 500 server error.

## 8. Logout must invalidate the session and expire the cookie

When a user logs out on the current device, the action should coordinate both server and client:

1. Invalidate `HttpSession`/Spring Session so the repository no longer accepts the old ID.
2. Clear `SecurityContext` from the current request.
3. Expire the session cookie with the matching name, path, and domain.
4. Clear the Remember-Me cookie and revoke any persistent token.
5. Return a response/redirect appropriate for the client type.

Example Spring Security configuration:

```java
http.logout(logout -> logout
        .logoutUrl("/logout")
        .invalidateHttpSession(true)
        .clearAuthentication(true)
        .deleteCookies("APPSESSION", "remember-me"));
```

`APPSESSION` is just an example; replace it with the real cookie name. With Spring Session, verify the resolver also deletes the right cookie and scope. If using `RememberMeServices`, the corresponding logout handler must be configured to delete the server-side token; listing the cookie name alone may not revoke persistent tokens.

Never delete only the cookie while retaining session data if full logout is the goal. Conversely, clearing the cookie on the client without invalidating the session leaves the old session usable if the ID was leaked or another client still holds it.

## 9. Revoking a session from another device

A device management page can allow users to revoke another session. The backend looks up sessions by principal, verifies the selected session belongs to the current user, and deletes the session from the repository.

Because the other device's cookie sits in a different browser, the server cannot directly delete that cookie in the response sent to the current device. When the revoked device sends its next request, it still sends the old cookie, but the repository does not find the session and must prompt for re-authentication.

Illustrative internal service:

```java
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import reactor.core.publisher.Mono;

class SessionRevocationService<S extends Session> {
    private final FindByIndexNameSessionRepository<S> repository;

    SessionRevocationService(FindByIndexNameSessionRepository<S> repository) {
        this.repository = repository;
    }

    void revokeOwnedSession(String principalName, String sessionId) {
        boolean owned = repository.findByPrincipalName(principalName)
                .containsKey(sessionId);
        if (owned) {
            repository.deleteById(sessionId);
        }
    }
}
```

This is an illustrative example for a synchronous repository. With `ReactiveSessionRepository`, return and compose `Mono<Void>` instead of calling synchronous methods. In production, avoid read-then-delete as an authorization check if races exist or the repository does not guarantee snapshots; check ownership at the service layer and handle deletion idempotently. Never accept a `sessionId` from the client and delete it without verifying the principal.

## 10. When should re-authentication be required?

If only an old session cookie is present and the repository no longer holds the session, the request cannot recover identity from that cookie. The application should send the user back through the authentication flow:

- For web form login: redirect to the login page with a session-expired message.
- For APIs: return `401 Unauthorized` or an authentication error per the API contract.
- For OAuth2 Login: restart the authorization flow when needed, with fresh `state`/`nonce`.
- For Remember-Me: auto-reauthenticate only if the credential remains valid and policy permits.
- For bearer tokens: validate the token by issuer, signature, audience, expiry, and revocation policy; an old session cookie does not substitute for a token.

Never automatically log the user back in simply because a session cookie exists. A session ID cookie is not an independently verifiable authentication credential.

## 11. Request cache and redirects after losing a session

In form login applications, Spring Security can use `HttpSessionRequestCache` to save the original request before redirecting the user to the login page. When the old session is gone, the request cache may create a new session to store `SavedRequest`.

This can cause the browser to receive a new session cookie before the user logs in. That does not mean the old session was restored; it may be a brand-new session created solely to hold the target request or CSRF token.

If the application does not need to remember the original URL, you can use `NullRequestCache`; if you want the return-to-URL experience, keep the request cache and ensure invalid-session redirects do not loop. Inspect the redirect chain alongside cookies in the browser rather than merely counting cookies.

## 12. Testing stale cookies and re-authentication prompts

Test both repository state and HTTP cookie behavior. A typical integration scenario:

1. Log in and obtain the session cookie.
2. Verify the session is stored in Redis/JDBC.
3. Delete the session on the server via logout or a repository/admin operation.
4. Keep the cookie on the client and send the next request.
5. Verify the application does not restore `SecurityContext` from the deleted session.
6. Verify the response matches the client type: redirect or `401`.
7. Verify the response clears the old cookie with the exact name/path/domain.
8. Send another request and confirm the old cookie is no longer sent.
9. Test the Remember-Me cookie separately: if still valid, confirm auto-login occurs or is blocked according to policy.
10. Verify logout revokes persistent Remember-Me tokens if that feature is used.
11. Revoke a session from another device and confirm that device is prompted to re-authenticate on its next request.
12. Run tests across multiple instances sharing the repository to ensure session deletion applies cluster-wide.

For example, a `MockMvc` test can capture the cookie from the first response and resend it after deleting the session. With browser-level tests, inspecting `Set-Cookie` and the actual cookie jar catches `Path`/`Domain` mismatches that mock requests might miss.

## 13. Investigating when users are repeatedly prompted to log in

If users are repeatedly sent back to the login page, check in order:

1. Does the session cookie sent by the browser have the right name and domain?
2. Does the session ID exist in the repository/namespace the instance is using?
3. Did the session TTL expire or was it revoked by another device?
4. Do all instances use the same Redis/JDBC store, namespace, and serializer?
5. Does the cookie-clearing response match the original cookie's `Path` and `Domain`?
6. Does the invalid session strategy redirect to an endpoint that itself triggers invalid-session handling?
7. Is the request cache creating new sessions and causing a redirect loop?
8. Did the Remember-Me cookie expire, get revoked, or fail compatibility checks?
9. Is there clock skew or differing TTL configuration across instances?
10. Is a reverse proxy altering host, scheme, or cookie domain?

Never log raw session IDs, cookies, or Remember-Me tokens. Use correlation IDs, "session found/missing" states, cookie names, and masked metadata for investigation.

## 14. Common issues

| Symptom | Possible cause | Resolution |
|---|---|---|
| Cookie remains but user is logged out | Session data TTL expired or was deleted | Require re-authentication and clear the old cookie |
| Infinite redirect to login | Invalid-session redirect fails to clear cookie or login endpoint triggers strategy | Expire cookie with matching scope and exclude login flow properly |
| Cookie cleared yet browser keeps sending it | `Path`/`Domain` on delete mismatches original cookie | Send expired `Set-Cookie` with the exact matching scope |
| Session deleted yet user auto-logs back in | Remember-Me or bearer token still valid | Check and revoke separate credentials per policy |
| Logged out current device but other device still works | Only cleared local cookie or deleted wrong session ID | Invalidate the corresponding repository session and verify ownership |
| API receives HTML redirect instead of `401` | Using browser-oriented invalid-session strategy | Configure separate entry point/strategy for APIs |
| New session appears before login | Request cache or CSRF creates a new session | Inspect state-saving components; do not confuse with old session |
| One instance still accepts old session | Instance uses different store/namespace or stale cache | Align configuration and test session sharing |

## 15. Design principles

- Treat the session cookie as a lookup identifier, not session data or an independent authentication credential.
- Distinguish session cookies, Remember-Me cookies, and bearer tokens.
- When the repository cannot find the session ID, never recover identity from the old ID.
- Handle invalid sessions appropriately by client type: redirect for browsers or `401` for APIs.
- Clear session cookies with the exact name, `Path`, `Domain`, and matching attributes.
- Avoid redirect loops by clearing stale cookies before sending users to the login page.
- Logout must invalidate the server session, clear client cookies, and revoke any Remember-Me tokens.
- Revoking a session from another device requires checking principal ownership; cookies on that other device are handled on its next request.
- Test server-side repository state and the browser cookie jar together.
- Never log raw session IDs or credentials.

When a session is deleted, the old cookie may continue to be sent by the browser until it expires or the server actively clears it. Spring Session cannot reconstruct session data from this ID alone. The application must detect the missing session, handle re-authentication per policy, clear the cookie with the matching scope, and check Remember-Me or tokens separately if the user still gets authenticated. This clear separation prevents login loops and ensures logout/session revocation works reliably across multiple instances.
