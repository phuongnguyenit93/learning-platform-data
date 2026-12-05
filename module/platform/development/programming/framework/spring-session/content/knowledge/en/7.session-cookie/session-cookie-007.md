# Session Cookies (Browser-Session Scoped) and Cookies with Max-Age

Spring Session typically identifies a user's session via a cookie containing the session ID. This cookie is sent back on subsequent requests so `SessionRepositoryFilter` can look up the session data in Redis, JDBC, or another repository. How the browser stores the cookie affects whether the cookie continues to be sent after closing a window or restarting the browser, but it does not replace server-side session expiration.

Two common cookie forms are **session cookies** (cookies without `Max-Age` or `Expires`) and **persistent cookies** (cookies with a lifetime, typically set via `Max-Age`). Understanding the difference between browser-side cookie lifetime and server-side idle timeout/TTL in the repository is essential to avoid security misconfigurations.

## 1. What Is a Session Cookie?

A session cookie is a cookie that declares neither an `Expires` timestamp nor a `Max-Age` duration. Under the HTTP cookie model, the user agent holds this cookie for the current browser session and typically discards it when the browser session ends.

Example of a response that may be sent:

```http
Set-Cookie: SESSION=abc123; Path=/; HttpOnly; Secure; SameSite=Lax
```

In this example, the `SESSION` cookie has neither `Max-Age` nor `Expires`, so it is a session cookie. The browser usually keeps the cookie until the browser session ends. However, what constitutes "ending the browser session" is defined by the browser. Some browsers feature session restore or tab restore that can even restore session cookies after reopening. Therefore, closing the browser window should not be treated as a guaranteed credential-deletion mechanism.

Session cookies are appropriate when the application wants the browser not to persist the cookie across multiple usage sessions. They do not automatically expire the server-side session immediately when the browser closes. If the cookie is lost, session data in the repository may still remain until idle timeout or a cleanup process removes it.

## 2. Persistent Cookies and the Max-Age Attribute

A persistent cookie is a cookie with a browser-side storage lifetime. The `Max-Age` attribute specifies the number of seconds the cookie is allowed to exist from the moment the user agent receives it.

Example:

```http
Set-Cookie: SESSION=abc123; Max-Age=3600; Path=/; HttpOnly; Secure; SameSite=Lax
```

`Max-Age=3600` instructs the browser to keep the cookie for about one hour. Once this period ends, the browser should stop sending the cookie on subsequent requests. A cookie can also use the `Expires` attribute to specify an absolute expiration date and time. If a response includes both `Max-Age` and `Expires`, `Max-Age` takes precedence in modern user agents.

Values to distinguish:

| Configuration | Browser-Side Meaning |
|---|---|
| Neither `Max-Age` nor `Expires` | Session cookie; kept for the browser session |
| Positive `Max-Age` | Persistent cookie; expires after the specified number of seconds |
| `Max-Age=0` | Delete the cookie immediately |
| `Expires` in the past | Cookie has expired and is instructed to be deleted |

For example, `Max-Age=86400` creates a cookie with a one-day lifetime. This lifetime only controls how long the browser stores and sends the cookie; it does not set the TTL of the session record in Redis or JDBC.

## 3. Distinguishing Cookie Lifetime from Server-Side Session Lifetime

A cookie carrying a session ID is merely the transport for the browser to send the session identifier. Actual session data is stored on the server side. Thus, there are two independent clocks:

1. **Cookie lifetime:** how long the browser keeps the cookie and can send the session ID.
2. **Session lifetime:** how long the repository accepts the session data, typically controlled by idle timeout and backend TTL/expiry.

For example, a cookie has `Max-Age=7 days` while the session in Spring Session has an idle timeout of 30 minutes. If the user sends no requests for 30 minutes, the repository may consider the session expired. The browser may still retain the cookie for seven days, but when it sends the old ID, the server finds no valid session and the application will require creating a new session or re-authenticating.

Conversely, if the cookie is a session cookie while the server session has a seven-day idle timeout, closing the browser usually removes the cookie on the client, yet the session data may stay on the server until expiration or cleanup. Do not rely on cookie disappearance for immediate revocation of session data.

| Browser Cookie | Repository Session | Typical Outcome |
|---|---|---|
| Expires first | Still valid | Browser does not send the ID; user may have to log in again even though the server session still exists |
| Still valid | Expired | Browser sends old ID, but repository does not return a valid session |
| Still valid | Still valid | Filter can reload the session normally |
| Deleted | Data remains | Cookie is no longer sent from that browser; server data waits for timeout/cleanup |

Cookie `Max-Age` is not a security mechanism that replaces idle timeout or absolute timeout. The server must check the session and authentication policy on every request. If you need to cap total login duration, the application needs a separate absolute timeout.

## 4. Configuring Cookies in Spring Session

Spring Session uses `HttpSessionIdResolver` to read and write the session ID. For cookies, the commonly used serializer is `DefaultCookieSerializer`. You can provide a `CookieSerializer` bean to customize the cookie name, path, security attributes, and lifetime.

Example configuring a session cookie without `Max-Age`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
class SessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("SESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        // Do not set cookieMaxAge: the cookie is a session cookie.
        return serializer;
    }
}
```

The example above enables `Secure`, so the browser sends the cookie only over HTTPS. In production, this is usually the right choice. If running local HTTP, use a separate configuration for development instead of weakening production security settings. When the application runs behind a reverse proxy, configure forwarded headers and trusted proxies properly so the application recognizes HTTPS requests.

To create a one-hour persistent cookie, configure `cookieMaxAge` in seconds:

```java
@Bean
CookieSerializer persistentCookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("SESSION");
    serializer.setCookiePath("/");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");
    serializer.setCookieMaxAge(60 * 60); // 1 hour, in seconds
    return serializer;
}
```

Within one application, declare only one appropriate serializer bean. The two examples above are alternative configuration choices, not two beans to register simultaneously. `DefaultCookieSerializer` also supports configuring a domain or domain pattern when cookies need to be shared across subdomains. Only set a domain when the architecture genuinely requires it; host-only cookies generally restrict cookie transmission scope better.

If the application uses Spring Boot, verify the version and Spring Session auto-configuration behavior. Servlet container cookie properties do not necessarily control cookies written by Spring Session; when using `DefaultCookieSerializer`, the serializer configuration directly determines cookie attributes.

## 5. Other Important Cookie Attributes

Lifetime is only one part of cookie configuration. The following attributes also affect security and cookie transmission scope:

| Attribute | Role | General Recommendation |
|---|---|---|
| `HttpOnly` | Prevents browser-side JavaScript from reading the cookie via APIs like `document.cookie` | Enable for session cookies to reduce cookie theft via XSS; does not stop all XSS impacts |
| `Secure` | Sends cookie only over HTTPS connections | Enable in production using HTTPS |
| `SameSite` | Restricts cookies sent in cross-site requests | Choose `Lax`, `Strict`, or `None` based on login and integration flows; `None` requires `Secure` on modern browsers |
| `Path` | Restricts request paths sending the cookie | Choose the narrowest scope that still satisfies the application; typically `/` for app-wide cookies |
| `Domain` | Determines hosts/domains allowed to receive the cookie | Prefer host-only; widen domain only when sharing across subdomains is needed |
| `Max-Age` | How long the cookie exists on the client | Choose per cookie storage policy; do not use in place of server-side session timeout |

`SameSite` can affect login flows via external identity providers, cross-site callbacks, or embedded applications. Test real authentication flows before choosing `Strict`. If cookies must be sent in cross-site contexts, `SameSite=None; Secure` may be required, paired with appropriate CSRF defenses.

## 6. Logout and Cookie Deletion

Logout must end the session on the server side and instruct the browser to delete the cookie. Deleting only the browser cookie without deleting the session in the repository can leave an active session behind if the session ID was copied elsewhere. Conversely, deleting only the session in the repository without expiring the cookie can cause the browser to keep sending the old ID on subsequent requests.

With the Servlet API, the current session can be ended with:

```java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
```

When passing through `SessionRepositoryFilter`, `invalidate()` instructs Spring Session to delete the session via the repository. The resolver handles removing the session ID from the cookie/header per its mechanism. With Spring Security, use the standard logout flow to clear `SecurityContext`, session, and cookies according to security configuration.

If manually sending a cookie-deletion header, the `Path` and `Domain` attributes must match the cookie that was created. For example, if a cookie was created with `Path=/app`, a deletion cookie with `Path=/` may fail to remove the old cookie. Likewise, a host-only cookie and a cookie with `Domain` are two different scopes.

HTTP example for deleting a cookie:

```http
Set-Cookie: SESSION=; Max-Age=0; Path=/; HttpOnly; Secure; SameSite=Lax
```

Expiring the cookie does not replace invalidating the session in the repository. Let Spring Session/Spring Security perform both steps using the same cookie configuration.

## 7. Does a Persistent Cookie Equal "Remember Me"?

No. A persistent session cookie merely makes the browser store the session ID longer. If the server session expires after 30 minutes of inactivity, a cookie lasting seven days does not revive the session. By contrast, a "Remember Me" feature typically uses a separate credential to restore authentication or create a new session after the current session expires.

Therefore, distinguish among:

- **Persistent session cookie:** stores the session ID in the browser across browser sessions until the cookie's lifetime expires.
- **Remember-me credential:** a separate credential that may allow re-authentication or login restoration under a separate policy.
- **Idle timeout:** limits how long a session can remain inactive on the server side.
- **Absolute timeout:** caps the maximum age of a login session, not extended merely because a new request arrives.

If the application implements remember-me, define separate lifetimes, revocation capabilities, token lifecycles, and protections. Do not use `Max-Age` on a session cookie to simulate a secure remember-me system.

## 8. Cookies and Multi-Instance Architectures

In an environment with a load balancer, the session ID cookie can be sent to any instance handling a request. Therefore, instances must agree on:

- Cookie name, path, domain, SameSite, and how the resolver reads/writes the ID.
- Serializer configuration and session ID encoding if applicable.
- Shared repository, Redis namespace, or JDBC schema.
- Idle timeout and absolute timeout policies.
- HTTPS/reverse proxy configuration so the `Secure` attribute is issued consistently.

If instance A issues a cookie named `SESSION` but instance B looks for a different cookie name, requests routed to B may be treated as having no session. If domain or path mismatches, the browser may withhold the cookie on certain URLs. If instances point to different repositories, the same session ID may not be found.

Sticky sessions at the load balancer do not replace a shared repository. They only attempt to route requests back to the same instance; when an instance restarts or the load balancer reroutes, local sessions can still be lost. Spring Session with Redis/JDBC lets all instances access shared session data.

## 9. Testing Session Cookies and Max-Age

Testing needs to inspect `Set-Cookie` headers, client behavior, and repository state.

1. **Session cookie:** issue a session ID and confirm the header has neither `Max-Age` nor `Expires`.
2. **Persistent cookie:** configure a positive `cookieMaxAge` and confirm `Set-Cookie` contains the corresponding `Max-Age`.
3. **Cookie deletion:** log out and confirm the response issues an expired cookie with the exact path/domain.
4. **Server timeout before cookie:** set a long cookie Max-Age but a short idle timeout; confirm the server rejects the session after idle timeout even though the client still holds the cookie.
5. **Cookie expires before session:** set Max-Age shorter than server timeout; confirm the browser stops sending the cookie while session data may remain in the repository until cleanup.
6. **Cookie security:** confirm `HttpOnly`, `Secure`, `SameSite`, `Path`, and `Domain` match the environment.
7. **Multiple instances:** obtain a cookie from instance A and send a request to instance B; confirm resolver and repository recognize the same session.
8. **Browsers:** inspect cookies in developer tools and test browser restart/session-restore behavior on target browsers if that behavior matters to the product.

In backend tests, `MockMvc` can verify `Set-Cookie` headers, but real browser tests or HTTP client tools with a cookie jar accurately reflect how clients store and send cookies. Do not rely on long `Thread.sleep()` calls to test expiration; inspect the `Max-Age` header directly and use clocks/test repositories to verify session expiry.

## 10. Common Errors and Troubleshooting

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Cookie disappears when closing browser | Cookie lacks `Max-Age`/`Expires` and browser ends the session | Confirm whether this is a session cookie by design; review browser session-restore behavior |
| Cookie remains but user is logged out | Server-side session hit idle timeout or was invalidated | Inspect repository, effective timeouts, and session event logs |
| User stays logged in after closing and reopening browser | Browser restored session cookies or cookie has a long Max-Age | Do not rely on closing browser for revocation; enforce server timeouts and proper logout |
| Cookie not sent to subdomain | Domain/host-only or Path does not match | Inspect cookie attributes and request host/path |
| Secure cookie missing on local HTTP | Browser does not send Secure cookies over HTTP | Use HTTPS in corresponding test environments or separate dev configuration |
| Old cookie remains after logout | Deletion cookie used wrong Path/Domain or logout bypassed resolver | Inspect `Set-Cookie` header on logout and use the exact cookie scope |
| Persistent cookie but session lost early | Max-Age is longer than server TTL/idle timeout | Align both lifetimes with policy and communicate clearly to users |
| Session exists on server but browser no longer has ID | Cookie expired or was deleted | Let repository clean up via TTL; do not treat remaining data as a usable client session |

When investigating, you can log the instance name, request correlation ID, cookie name, and session lookup result. Do not log the session ID value or the full Cookie header. If session correlation is needed, use a hashed fingerprint and restrict access to logs.

## 11. Configuration Principles

- Session cookies declare neither `Max-Age` nor `Expires`; persistent cookies have a browser-side storage lifetime.
- `Max-Age` is measured in seconds; `Max-Age=0` instructs cookie deletion.
- Cookie lifetime and server session lifetime are two independent mechanisms.
- Use `DefaultCookieSerializer` to configure Spring Session cookies; verify the right serializer bean is used by the application.
- Enable `HttpOnly` and `Secure` in HTTPS production; choose `SameSite`, `Path`, and `Domain` according to application flows.
- Logout must invalidate the server-side session and expire the cookie with matching path/domain.
- A persistent session cookie is not a Remember Me feature and does not replace idle/absolute timeouts.
- Synchronize cookie and repository configuration across instances; test real headers and request flows across multiple nodes.
