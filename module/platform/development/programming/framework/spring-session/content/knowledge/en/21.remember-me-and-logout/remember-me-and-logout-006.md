# Invalidating sessions, deleting store data, and clearing cookies or header identifiers

Spring Session stores `HttpSession` state in a shared store such as Redis or JDBC. When a user logs out, an administrator revokes a session, or an application detects a compromised credential, the session must be terminated on both sides: server-side session data must be invalidated, and client-side session identifiers must be handled properly.

Three commonly confused operations are `HttpSession.invalidate()`, deleting a session directly via `SessionRepository.deleteById()`, and deleting the cookie or header carrying the session ID. They are related, but they have different responsibilities. Invalidation is a session lifecycle operation at the application API layer; repository deletion removes the server-side record by ID; cookie/header cleanup stops the client from sending the old identifier. Performing only one of these can leave behind undesirable state.

## 1. Where do the session ID and session data live?

In the Servlet model, the browser typically sends the session ID in the `SESSION` or `JSESSIONID` cookie. Spring Session uses `HttpSessionIdResolver` to read the ID from the request and write/clear the identifier in the response. `SessionRepositoryFilter` replaces the servlet container's default session storage with the configured repository.

With Redis or JDBC:

- The cookie/header carries the session identifier, not the entire session payload.
- The repository stores session attributes, creation time, last accessed time, and expiration.
- `SessionRepositoryFilter` supplies `HttpSession` to controllers and Spring Security.
- When the request finishes, the filter coordinates saving changes and updating the identifier in the response according to session state.

High-level flow:

~~~mermaid
flowchart TD
    A["Browser sends cookie or header containing session ID"] --> B["HttpSessionIdResolver"]
    B --> C["SessionRepositoryFilter"]
    C --> D["SessionRepository.findById"]
    D --> E[("Redis / JDBC: session data")]
    E --> F["HttpSession in request"]
    F --> G{"Invalidate?"}
    G -->|No| H["Save necessary changes"]
    G -->|Yes| I["Delete session in repository"]
    I --> J["Expire cookie or clear header identifier"]
    H --> K["Response"]
    J --> K
~~~

A session ID is a bearer credential: anyone holding a valid ID who can send it to the application can use the corresponding session unless additional layers of protection exist. Never record session IDs in logs, URLs, or error messages.

## 2. Distinguishing invalidation, attribute removal, and repository deletion

`HttpSession.invalidate()` terminates the current session. After invalidation, the session is no longer valid; its attributes are removed and subsequent accesses on the invalidated session object may throw `IllegalStateException`.

Removing an attribute with `removeAttribute()` only deletes that piece of data. The session remains valid, the session ID can still be used, and other attributes remain intact.

`SessionRepository.deleteById(sessionId)` deletes the session with the specified ID directly from the repository. This is a storage-layer operation, often useful when an administrator needs to revoke a session other than the current one.

| Operation | Scope | Client identifier |
| --- | --- | --- |
| `session.removeAttribute(name)` | Removes a single attribute | Does not automatically expire cookie/header |
| `session.invalidate()` | Ends the current session via `HttpSession` API | Session filter/resolver handles identifier in response |
| `repository.deleteById(id)` | Deletes the session record by ID in the store | Does not automatically delete cookies on other devices |
| Clear cookie or header on client | Stops the client from sending the old ID | Does not automatically delete server-side session data |

For regular logout, prefer invalidating via `HttpSession` or using Spring Security's logout flow. Only delete directly from the repository when there is a clear administrative or business reason and you have defined how client identifiers are handled.

## 3. Invalidating the current session with HttpSession

Example Servlet endpoint revoking the current session:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class LogoutController {

    @PostMapping("/api/logout")
    ResponseEntity<Void> logout(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }
        return ResponseEntity.noContent().build();
    }
}
~~~

`getSession(false)` returns the existing session if the request already has one; it does not create a new session when none is found. This is the right choice for logout because the endpoint should not accidentally create a new session only to invalidate it.

When `SessionRepositoryFilter` manages `HttpSession`, calling `invalidate()` translates into terminating the session in the Spring Session repository. The filter and `HttpSessionIdResolver` handle expiring the identifier on the response per the integration mechanism.

The code above only illustrates the session portion. If the application uses Spring Security, let the Spring Security logout filter handle `SecurityContext`, authentication, and other logout handlers. A controller calling `invalidate()` on its own may leave security state incomplete if it bypasses the security logout flow.

Do not continue using the session object after invalidating it. If you need data for auditing, extract the principal or correlation ID before invalidating and log only non-sensitive information.

## 4. Invalidation is not the same as removing individual attributes

Sometimes an application wants to clear a shopping cart, wizard state, or temporary data while keeping the user logged in. In that case, removing attributes is more appropriate:

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    session.removeAttribute("temporaryWorkflow");
    session.removeAttribute("shoppingCartDraft");
}
~~~

The session remains valid and can continue to be used. Do not manually remove `SPRING_SECURITY_CONTEXT` as a substitute for logout when Spring Security manages the context. Use security logout handlers to clear authentication and the session in the proper order.

If the goal is logout, revoking access, or terminating a compromised session, invalidate the entire session rather than deleting only a few attributes the application deems important.

## 5. Deleting directly with SessionRepository

`SessionRepository<S>` provides `deleteById(String id)` to delete a session from the data store. Example:

~~~java
import org.springframework.session.Session;
import org.springframework.session.SessionRepository;
import org.springframework.stereotype.Service;

@Service
class SessionRevocationService {

    private final SessionRepository<? extends Session> sessionRepository;

    SessionRevocationService(
            SessionRepository<? extends Session> sessionRepository) {
        this.sessionRepository = sessionRepository;
    }

    void revokeSession(String sessionId) {
        sessionRepository.deleteById(sessionId);
    }
}
~~~

This example illustrates the service layer; the session ID must come from a trusted source and pass authorization checks before calling. Never accept an arbitrary ID from the client and delete it without verifying the caller has permission to manage that session.

Deleting directly in the repository lacks the context of the current response to clear cookies in the browser. If the ID belongs to another device, the server also cannot push a response to that device at the exact moment of revocation. That device will continue holding the old ID until the client clears it or receives an appropriate response; subsequent requests sending the old ID must be rejected by the repository because the session no longer exists.

For the current session, using `HttpSession.invalidate()` allows the filter to coordinate the repository and resolver. For remote sessions, repository deletion is part of the revocation workflow; either add a way to notify the client or accept that the client will discover the revocation on its next request.

## 6. Risks when deleting from the repository during an in-flight request

A request may have already loaded the session into instance A's memory. While that request is still running, instance B or an admin task deletes the session ID from the repository. If request A continues modifying the session and the filter saves changes when the response completes, depending on the implementation and timing, data may be written back or a race between save and delete may occur.

Therefore, `deleteById()` does not automatically create an atomic revocation mechanism against all in-flight requests. For strong revocation requirements:

- Check permissions and account status on the backend for every critical request.
- Use user-level authentication/session generation or version numbers to reject older sessions.
- Maintain a revocation list/denylist with an appropriate TTL if your security model requires it.
- Coordinate account locking, password changes, or credential revocation with session deletion.
- Test scenarios where a request is running concurrently with a revocation operation.

For sensitive operations, do not rely solely on whether the session ID still exists in the repository. Verify current account status and permissions to reduce the risk of a request started before logout continuing to act after permissions are revoked.

## 7. Clearing cookies when using CookieHttpSessionIdResolver

When using the cookie resolver, Spring Session can emit a `Set-Cookie` header with a zero lifetime to instruct the browser to delete the session cookie. Cookie configuration must be consistent with the issued cookie.

Example configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieHttpSessionIdResolver;
import org.springframework.session.web.http.DefaultCookieSerializer;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Configuration
class SessionCookieConfiguration {

    @Bean
    HttpSessionIdResolver httpSessionIdResolver() {
        CookieHttpSessionIdResolver resolver =
            new CookieHttpSessionIdResolver();

        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("SESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");

        resolver.setCookieSerializer(serializer);
        return resolver;
    }
}
~~~

This example uses cookie name `SESSION`, `Path` `/`, `HttpOnly`, `Secure`, and `SameSite=Lax`. Choose values according to your actual domain, HTTPS setup, frontend architecture, and cross-site requirements. If the application already has an `HttpSessionIdResolver` bean, configure the existing bean instead of creating competing resolvers.

The browser receives the delete instruction via `Set-Cookie` with the same cookie name and scope, typically `Max-Age=0` or an expiration timestamp in the past. JavaScript cannot read the `Set-Cookie` header in the browser and does not need to delete `HttpOnly` cookies manually.

### Name, Path, and Domain must match

Browsers distinguish cookies by name and domain/path scope. If the original cookie was issued with:

~~~text
Name=SESSION
Path=/portal
Domain=example.com
~~~

but the logout response only clears a cookie of the same name at `Path=/` or a host-only domain, the original cookie may remain. Therefore:

- Keep the exact cookie name.
- Use the exact `Path` that was issued.
- Use the exact `Domain` or host-only policy that was issued.
- Watch out for multiple cookies sharing the same name at different paths.
- Ensure reverse proxies and the application agree on context path/domain.

`HttpOnly`, `Secure`, and `SameSite` are not primary cookie-matching keys, but should still be kept consistent with security policies and browser behavior.

## 8. Cookie clearing with Spring Security logout

Spring Security can clear cookies specified in the logout DSL:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityLogoutConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .logout(logout -> logout
                .logoutUrl("/logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("SESSION")
            );
        return http.build();
    }
}
~~~

This is a skeleton configuration. If the application already has a `SecurityFilterChain`, add logout configuration to that chain. `deleteCookies("SESSION")` creates a cookie-clearing handler using Spring Security's configuration; if the Spring Session cookie uses a custom `Path` or `Domain`, verify the handler emits matching attributes so the browser removes the original cookie.

In Spring Session integration, invalidating the session usually already causes `HttpSessionIdResolver` to expire the identifier. Avoid adding redundant cookie clearing unnecessarily; inspect the actual response first. Use `deleteCookies` for extra cookies such as UI preference cookies or app-specific cookies not managed by the resolver.

Keep CSRF protection enabled and use `POST` for logout in cookie-based session applications. Do not create a `GET` endpoint that alters security state, as links or crawlers can trigger unintended requests.

## 9. Clearing identifiers when using HeaderHttpSessionIdResolver

Some APIs do not use cookies and instead send the session ID in an HTTP header, such as `x-auth-token`. Spring Session provides `HeaderHttpSessionIdResolver` to read and write the identifier in a header:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.HeaderHttpSessionIdResolver;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Configuration
class HeaderSessionConfiguration {

    @Bean
    HttpSessionIdResolver httpSessionIdResolver() {
        return HeaderHttpSessionIdResolver.xAuthToken();
    }
}
~~~

Clients send the `x-auth-token` header on requests that need the session. When Spring Session creates a session, the resolver writes the session ID into the response header. When the session is invalidated, the resolver can emit an empty header value to signal to the client that the identifier is no longer valid per the resolver contract.

Unlike `HttpOnly` cookies, JavaScript or mobile clients typically manage header values themselves. The client must remove the stored ID from memory or secure storage on logout or when the server signals expiration. If the client continues sending the old ID, the repository will not find a session and the application must require re-authentication.

A header containing a session ID is also a bearer credential. Use HTTPS, do not log the header, restrict CORS origins, and avoid storing tokens in `localStorage` whenever possible. If the frontend needs to read a custom response header over CORS, configure `Access-Control-Expose-Headers` for that specific header; never open CORS broadly to all origins.

Header-based session IDs are not sent automatically by the browser like cookies. This can reduce certain CSRF risks caused by browsers automatically attaching cookies, but it does not replace authorization, CORS controls, or protection against XSS stealing the credential.

## 10. Comparing cookies and headers on logout

| Characteristic | Cookie resolver | Header resolver |
| --- | --- | --- |
| Where client sends ID | Request cookie | Request header such as `x-auth-token` |
| How server issues ID | `Set-Cookie` | Response header |
| How server signals expiration | Cookie with `Max-Age=0`/`Expires` in the past | Header cleared/emptied by resolver per implementation |
| Client must delete manually? | Browser manages cookies; `HttpOnly` needs no JavaScript | Client application must clear the stored header value |
| Automatic sending scope | Browser attaches per domain/path/SameSite | Client sends only when code adds the header |
| Risks to watch | CSRF, cookie scope, and cookie theft | XSS/token theft, CORS, and header logging |

Choose the resolver based on client architecture. Traditional browser applications typically use `HttpOnly` cookies. API clients or mobile apps can use a header resolver if they have proper credential storage and revocation workflows.

Do not configure a cookie resolver and header resolver as parallel mechanisms without an explicit design. `HttpSessionIdResolver` is the strategy for identifying the session ID; a single consistent resolver is needed across all instances.

## 11. Revoking another device's session

When a user selects "Log out other devices," the server must look up sessions belonging to the authenticated principal and delete the corresponding IDs via the repository. Cookies or headers on other devices cannot be cleared immediately by the current device's response.

A management workflow can:

1. Obtain the principal from the caller's `Authentication`, never trusting an arbitrary principal from the request.
2. Verify the user is authorized to revoke sessions belonging to that principal.
3. Look up sessions by principal using an indexed repository if supported by the implementation.
4. Keep the current session ID if the business flow only wants to log out other devices.
5. Call `deleteById()` for the sessions to revoke.
6. Log an audit record using a correlation ID, without logging session IDs.
7. Require other devices to handle `401`/unauthorized responses or a session-revoked signal on their next request/message.

The lookup result is a snapshot. A new session could be created concurrently with the revocation operation. If you need to ensure neither old nor new sessions can be used past a point in time, implement an account-level revocation mechanism such as auth version/session generation, temporary login lock, or per-request account status checks.

## 12. Session events and auxiliary tasks

Spring Session can publish events such as `SessionDeletedEvent` when a session is deleted and `SessionExpiredEvent` when a session expires, depending on repository and configuration. Applications can listen to them to clean up auxiliary metadata, update presence, or record audits.

Example:

~~~java
import org.springframework.context.event.EventListener;
import org.springframework.session.events.SessionDeletedEvent;
import org.springframework.stereotype.Component;

@Component
class SessionCleanupListener {

    @EventListener
    void onSessionDeleted(SessionDeletedEvent event) {
        // Clean up auxiliary data idempotently.
        // Do not log session ID or full attributes.
    }
}
~~~

Do not treat event listeners as the sole mechanism for access revocation. Events can depend on repository support, notifications, and connection state. Requests must still validate that the session is valid in the repository alongside current authentication/authorization. If an important auxiliary task must execute reliably, persist it to a retryable queue or outbox.

When deleting directly via the repository, test which events the implementation publishes and when. Do not assume every deletion path, backend, or version publishes identical events.

## 13. Testing invalidation, repository deletion, and identifier cleanup

Tests must verify all three layers: session API, data store, and client-side identifier.

| Scenario | Action | Expected result |
| --- | --- | --- |
| Current logout | Call `HttpSession.invalidate()` | Session can no longer be loaded; response expires cookie/header |
| No session present | Call logout with `getSession(false)` | No new session is created; response completes safely |
| Remove one attribute | Call `removeAttribute()` | Session stays valid and cookie/header is retained |
| Repository delete by ID | Call `deleteById(id)` | Repository cannot find that ID; client on another device still needs to handle old ID |
| Custom cookie path | Log out with custom `Path`/`Domain` | Browser clears the exact cookie issued |
| Header resolver | Log out with `x-auth-token` | Response signals expiration per resolver; client deletes stored ID |
| Deleted session | Resend old cookie/header | Server does not restore session; requires re-authentication |
| Two concurrent requests | One request running while admin deletes session | Determine whether the in-flight request risks re-saving the session |
| Spring Security logout | Send `POST` logout | `Authentication` cleared, session invalidated, and cookie handled |
| Multiple instances | Delete on instance A, next request hits B | B rejects the revoked session |

With Redis or JDBC, use real repository tests or Testcontainers to confirm data is actually deleted. Mocking `HttpSession.invalidate()` does not prove that the Redis key or JDBC row disappeared.

When testing cookies, inspect the `Set-Cookie` header including name, `Path`, `Domain`, `Max-Age`/`Expires`, `Secure`, `HttpOnly`, and `SameSite`. When testing the header resolver, check the response header and verify client behavior clearing the old ID.

## 14. Common issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Browser keeps sending cookie after logout | Cookie not expired or `Path`/`Domain` mismatch | Inspect `Set-Cookie` and serializer |
| Cookie is gone but session still exists | Only deleted cookie without invalidating session | Call logout handler/invalidate on server |
| Other device keeps sending old ID after `deleteById()` | Client has not received an identifier-clearing response | Reject old session and have client clear ID upon error |
| Session reappears after admin deletion | In-flight request may have saved the session after delete | Use generation/revocation check and test races |
| Calling `invalidate` throws `IllegalStateException` | Code accesses invalidated session or invalidates twice | Do not use session object after invalidate; check `getSession(false)` |
| Header ID not cleared on client | Client ignores empty response header | Update client logout flow and verify header resolver |
| Spring Security logout does not clear custom cookie | Cookie-clearing handler mismatches `Path`/`Domain` or resolver handles it separately | Inspect response and configure a single source for clearing identifiers |
| Cleanup event does not fire | Repository/configuration does not publish events as assumed | Check implementation and do not depend on events for access control |

## 15. Implementation principles

- Use `HttpSession.invalidate()` or Spring Security logout for the current session.
- Use `SessionRepository.deleteById()` for server-side revocation by ID after verifying authorization.
- Distinguish removing an attribute from invalidating the entire session.
- Let `SessionRepositoryFilter` and `HttpSessionIdResolver` coordinate saving/clearing identifiers in the response.
- For cookies, preserve the exact name, `Path`, and `Domain` when expiring.
- For header resolvers, emit the expiration signal and require clients to clear the stored ID.
- Never assume remote repository deletion clears cookies on another device immediately.
- Handle races between in-flight requests and revocation; use auth version/session generation when strong guarantees are required.
- Test the session store, response identifiers, logout, and multiple instances.
- Never write session IDs, cookies, or sensitive session attributes to logs.

`invalidate()` ends a session via the `HttpSession` API; `deleteById()` removes the record by ID from the repository; cookie/header cleanup stops the client from sending the old identifier. A reliable logout or revocation workflow must coordinate both server-side state and client-side identifiers. With Spring Session, use the resolver and filter properly, test real cookies/headers, and account for in-flight requests and other devices in multi-instance deployments.
