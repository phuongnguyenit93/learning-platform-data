# Customizing WebFlux Cookies via a Custom WebSessionIdResolver

Spring Session supports session management for Servlet applications and reactive applications using Spring WebFlux. With WebFlux, session state is represented by `WebSession`; the mechanism for transmitting the session ID between the browser and the server is handled by `WebSessionIdResolver`.

When using the default cookie, an application may need to change the cookie name, path, security attributes, or expiration policy. If requirements are more complex, a custom resolver can be provided to define how the session ID is read from requests, sent back to the client, and deleted when the session ends.

The resolver only transports the session ID. It does not store session data, does not replace the repository, and does not authenticate users itself. Spring Session still needs a compatible reactive session repository to store `WebSession` on the server side.

## Objectives

After this lesson, you will be able to:

- Distinguish WebFlux's `WebSession` from Servlet's `HttpSession`.
- Explain the role of `WebSessionIdResolver` in the session lifecycle.
- Configure `CookieWebSessionIdResolver` to customize cookies.
- Write a custom resolver to read, issue, and expire session cookies.
- Choose appropriate `HttpOnly`, `Secure`, `SameSite`, `Path`, `Domain`, and `Max-Age` attributes.
- Test cookies in requests/responses and across multiple instances.

## 1. WebSession and WebSessionIdResolver

In Servlet applications, Spring Session integrates via `HttpSession` and `SessionRepositoryFilter`. In WebFlux applications, the session API is `WebSession`; requests are processed under the reactive model and the repository must support `ReactiveSessionRepository`.

The cookie resolver does not determine the repository type. Choose a repository compatible with WebFlux and the reactive model. Spring Session's standard JDBC repository for Servlet is a synchronous API and cannot directly substitute for `ReactiveSessionRepository`; if the system strictly requires JDBC, a suitable reactive integration is needed and blocking JDBC access must be evaluated.

`WebSessionIdResolver` is an SPI with three responsibilities:

| Method | Responsibility |
|---|---|
| `resolveSessionIds(ServerWebExchange exchange)` | Reads session IDs from the request and returns a list of found IDs |
| `setSessionId(ServerWebExchange exchange, String id)` | Writes the session ID to the response when the session needs to be identified on subsequent requests |
| `expireSession(ServerWebExchange exchange)` | Sends a directive for the client to discard the session ID, usually by expiring the cookie |

The resolver does not create sessions in the repository. When WebFlux needs a session, the session manager uses the resolver to find IDs in the request, then queries the repository to load the session. If no matching session exists and business logic requires a new session, Spring Session creates a `WebSession` and the resolver emits the session ID in the response.

Overview flow:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant W as WebFlux
    participant I as WebSessionIdResolver
    participant R as Reactive Session Repository
    B->>W: Request with session cookie
    W->>I: resolveSessionIds(exchange)
    I-->>W: List of session IDs
    W->>R: Find session by ID
    R-->>W: WebSession or not found
    W->>W: Process reactive handler
    alt New session or ID needs to be issued
        W->>I: setSessionId(exchange, id)
        I-->>B: Response with Set-Cookie
    else Session ended
        W->>I: expireSession(exchange)
        I-->>B: Response deletes cookie
    end
~~~

`ServerWebExchange` is the context holding WebFlux's request and response. The resolver reads cookies from the request and adds cookies to the response through the exchange. Do not use `HttpServletRequest`, `HttpServletResponse`, or `HttpSession` in a WebFlux resolver.

## 2. Using the Built-In CookieWebSessionIdResolver

In most applications, `CookieWebSessionIdResolver` already meets all requirements. Provide a `WebSessionIdResolver` bean to customize the cookie name and attributes:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
public class WebSessionCookieConfiguration {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        CookieWebSessionIdResolver resolver =
                new CookieWebSessionIdResolver();

        resolver.setCookieName("APPSESSION");
        resolver.addCookieInitializer(cookie -> cookie
                .path("/")
                .httpOnly(true)
                .secure(true)
                .sameSite("Lax"));

        return resolver;
    }
}
~~~

The cookie in this example is named `APPSESSION`, is sent for paths under `/`, cannot be read by JavaScript, is transmitted only over HTTPS, and uses the SameSite Lax policy. You can adjust the name and attributes based on domain, frontend architecture, and authentication requirements.

`addCookieInitializer` applies attributes to the cookie builder used by the resolver. If you only need to rename the cookie or add a few standard attributes, prefer the built-in resolver because it already handles reading IDs, issuing IDs, and deleting cookies according to the Spring Session contract.

If you need a cookie with a browser-side storage lifetime, you can configure `Max-Age` through the cookie initializer, depending on the Spring Framework/Spring Session version:

~~~java
resolver.addCookieInitializer(cookie -> cookie
        .path("/")
        .httpOnly(true)
        .secure(true)
        .sameSite("Lax")
        .maxAge(Duration.ofHours(2)));
~~~

This configuration snippet illustrates a cookie with a two-hour lifetime. Import `java.time.Duration` and verify the builder API in your project's Spring Framework version. Cookie lifetime does not replace session TTL in the repository; the two policies must be designed together.

## 3. When Is a Custom Resolver Needed?

Consider implementing a custom `WebSessionIdResolver` when the application has requirements the built-in resolver cannot express:

- Reading session IDs from a cookie in a special format mandated by a legacy system.
- Issuing or expiring multiple cookies associated with a single session.
- Using different cookie names per tenant or application domain.
- Identifying sessions via a header instead of a cookie.
- Enforcing ID format conversion or compatibility rules during a migration window.

Do not write a custom resolver solely to change the cookie name. A custom resolver must handle all three methods, expired cookies, path/domain, committed responses, and requests without cookies. A small bug can cause users to lose their session after every request or prevent old cookies from being deleted.

## 4. Implementing a Custom Resolver

The example below reads the `APPSESSION` cookie, returns the ID if non-empty, issues the cookie when Spring Session requests it, and expires that exact cookie when the session ends.

~~~java
import java.time.Duration;
import java.util.Collections;
import java.util.List;

import org.springframework.http.HttpCookie;
import org.springframework.http.ResponseCookie;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.session.WebSessionIdResolver;

public final class AppCookieWebSessionIdResolver
        implements WebSessionIdResolver {

    private static final String COOKIE_NAME = "APPSESSION";
    private final boolean secure;

    public AppCookieWebSessionIdResolver(boolean secure) {
        this.secure = secure;
    }

    @Override
    public List<String> resolveSessionIds(ServerWebExchange exchange) {
        HttpCookie cookie = exchange.getRequest()
                .getCookies()
                .getFirst(COOKIE_NAME);

        if (cookie == null || cookie.getValue().isEmpty()) {
            return Collections.emptyList();
        }

        return Collections.singletonList(cookie.getValue());
    }

    @Override
    public void setSessionId(ServerWebExchange exchange, String id) {
        ResponseCookie cookie = ResponseCookie.from(COOKIE_NAME, id)
                .path("/")
                .httpOnly(true)
                .secure(secure)
                .sameSite("Lax")
                .build();

        exchange.getResponse().addCookie(cookie);
    }

    @Override
    public void expireSession(ServerWebExchange exchange) {
        ResponseCookie expiredCookie =
                ResponseCookie.from(COOKIE_NAME, "")
                        .path("/")
                        .httpOnly(true)
                        .secure(secure)
                        .sameSite("Lax")
                        .maxAge(Duration.ZERO)
                        .build();

        exchange.getResponse().addCookie(expiredCookie);
    }
}
~~~

The resolver accepts `secure` from configuration to use HTTPS in production and HTTP in local development environments. Never disable `Secure` in production merely to work around cookie errors. When deploying behind a reverse proxy, configure HTTPS consistently at the proxy and the application; do not infer scheme from arbitrary client-supplied headers if the proxy is not yet trusted.

Registering the resolver:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
public class CustomWebSessionCookieConfiguration {

    @Bean
    WebSessionIdResolver webSessionIdResolver(
            @Value("${app.session.cookie.secure:true}") boolean secure) {
        return new AppCookieWebSessionIdResolver(secure);
    }
}
~~~

Production configuration:

~~~yaml
app:
  session:
    cookie:
      secure: true
~~~

In HTTP-only local development, `secure: false` can be set for the development profile. Set `secure: true` in staging and production running HTTPS.

This is a minimal example. In production systems, test and configure cookies per environment. On older Java baselines, `Collections.emptyList()` and `Collections.singletonList()` avoid relying on `List.of`.

## 5. Meaning of Each Cookie Attribute

The session cookie contains a session ID that can access server-side state. Therefore, the cookie must be protected like a bearer credential: anyone possessing a valid value may be able to continue the session.

| Attribute | Effect | Recommendation |
|---|---|---|
| `HttpOnly` | Prevents standard JavaScript from reading the cookie via `document.cookie` | Enable `true` for session cookies to reduce XSS theft risk |
| `Secure` | Sends the cookie only over HTTPS connections | Enable in staging/production; disable only in controlled local HTTP environments |
| `SameSite` | Controls cookie sending in cross-site requests | Choose `Lax` or `Strict` where suitable; use `None` only when cross-site is truly needed, paired with `Secure` |
| `Path` | Limits the paths for which the browser sends the cookie | Usually `/` if the entire application needs the session |
| `Domain` | Specifies the host or subdomains receiving the cookie | Usually omitted so the cookie is host-only; set a shared domain only when sharing is explicitly required |
| `Max-Age` / `Expires` | Specifies how long the cookie persists in the browser | Coordinate with server-side TTL; never treat as a substitute for session timeout |

### 5.1. HttpOnly and Secure

`HttpOnly` reduces JavaScript's ability to read the session cookie directly. It does not prevent XSS from making requests on the user's behalf in the browser, because the browser still attaches matching cookies automatically. Hence, applications still need XSS and CSRF defenses.

`Secure` ensures the cookie is sent only over HTTPS. In production, all login and session flows should run over HTTPS. If TLS terminates at a load balancer or reverse proxy, configure the proxy and application consistently so response cookies always carry the Secure attribute.

### 5.2. SameSite and CSRF

`SameSite=Lax` is usually a balanced choice for typical web applications. `Strict` more strongly restricts sending cookies in cross-site navigations, but may affect links from external websites or federated login flows. `None` permits sending cookies in cross-site contexts and requires `Secure`.

If the frontend and backend are on two different sites, the browser may require a `SameSite=None; Secure` cookie. Client-side requests must also enable sending credentials and the server must configure CORS for the specific origin with credentials. Never use a wildcard origin with credentials.

SameSite is only a CSRF mitigation layer. With cookies automatically sent by the browser, applications still need appropriate CSRF defenses such as tokens, Origin/Referer checks, or other architecture-appropriate controls. Never disable CSRF merely because the cookie has SameSite.

### 5.3. Path and Domain

A `Path=/` cookie is sent to endpoints across the entire host. If the application serves only under a dedicated context path, you can restrict the path accordingly, ensuring every endpoint requiring the session falls within that scope.

When `Domain` is omitted, the cookie is host-only and sent only to the host that issued it. Setting `Domain=example.com` allows the cookie to be sent to multiple subdomains. This widens the trust boundary: a weaker subdomain can introduce risk to the shared cookie. Share a domain only when subdomains are managed at the same security level.

If using a cookie name with the `__Host-` prefix, browsers require the cookie to have `Secure`, `Path=/`, and no `Domain`. For example, `__Host-APPSESSION` fits when the application runs HTTPS on a single host and wants a host-only cookie. Ensure these conditions are met in every environment where the cookie is used.

## 6. Distinguishing Cookie Lifetime from Session Timeout

The cookie is the transport for the client to send the session ID. The repository is what manages session state on the server side. Thus, there are two separate clocks:

1. **Cookie lifetime:** how long the browser keeps the cookie per `Max-Age` or `Expires`. If omitted, it is usually a browser-session cookie.
2. **Session timeout:** how long the repository allows a session to exist or remain idle before expiring.

A still-valid cookie can carry a session ID that has already expired in Redis or JDBC. Conversely, the repository may still hold session data after the browser has deleted the cookie, leaving the user without an ID to access that session.

For example, a cookie has an 8-hour `Max-Age` while the server-side timeout is 30 minutes. After 30 minutes of inactivity, the cookie is still sent, yet the repository may no longer have the session; the new request must be handled as unauthenticated. If the cookie expires after 10 minutes while the server session has 30 minutes left, session data may remain until the repository cleans it up.

Choose policies based on security and experience requirements:

- Short-lived session cookies and short server timeouts for sensitive flows.
- Persistent cookies only when users genuinely need to stay logged in across browser restarts.
- Server-side TTL is the authoritative limit for session state.
- Logout must revoke the session in the repository and send an expired cookie to the client.

## 7. Deleting Cookies Properly When a Session Ends

For the browser to delete a cookie, the response must issue a cookie with the same name, an empty value, and zero duration or a past expiration date. Identifying cookie attributes must match, especially `Path` and `Domain`.

Example:

~~~java
ResponseCookie expired = ResponseCookie.from("APPSESSION", "")
        .path("/")
        .httpOnly(true)
        .secure(true)
        .sameSite("Lax")
        .maxAge(Duration.ZERO)
        .build();

exchange.getResponse().addCookie(expired);
~~~

If the original cookie was issued with `Path=/app` or `Domain=example.com`, the expired cookie must use that exact scope. If path/domain differ, the browser may retain the old cookie and keep sending it in requests.

In applications using Spring Session, when `WebSession` is invalidated or ended per the session management flow, Spring Session calls `expireSession` on the resolver to clear the ID on the client. Do not merely delete the cookie in the browser while ignoring the repository; if the session ID remains valid in the data store, anyone holding a copy of the old cookie can continue using the session.

## 8. Session ID Format and Security Boundaries

Session IDs should be random, unpredictable values containing no user details or business data. The cookie carries only a reference ID; never embed access tokens, passwords, emails, or the `WebSession` object inside the cookie.

A custom resolver should:

- Preserve the session ID allocated by Spring Session; never generate IDs from timestamps, user IDs, or sequential numbers.
- Never write intact session IDs to logs.
- Never decode or interpret IDs without an explicit format contract.
- Never accept arbitrary multiple ID formats during migration windows.
- Return an empty list if the cookie is absent or has an empty value.
- Keep cookie name, Path, and Domain consistent between issuance and expiration.

Cookies have size limits in browsers, proxies, and servers. Session IDs should remain concise; never use cookies to transmit full session state. When additional data is needed, store it in the repository or a dedicated access-controlled API.

## 9. Multi-Environment and Multi-Instance Configuration

All WebFlux instances serving the same application must share the same:

- Cookie name and method of reading the session ID.
- `Path`, `Domain`, `SameSite`, `Secure`, and cookie policies.
- Resolver configuration and ID format.
- Reactive session repository, namespace, and serializer.
- Timeout and logout policies.

If one instance issues the `APPSESSION` cookie while another instance reads only `SESSION`, users may repeatedly lose sessions as the load balancer routes requests. If one node uses `SameSite=None` and another issues `Lax`, browser behavior can vary by node.

When changing cookie names or ID formats, design a migration plan:

1. Deploy a version capable of reading both the old and new cookies if active sessions must be preserved.
2. Issue the new cookie after validating the old ID and loading a valid session.
3. Choose a dual-support window based on session timeout.
4. Stop reading the old cookie once legacy sessions have expired or migrated.
5. Delete the old cookie using the exact name, Path, and Domain previously issued.

If forcing users to log in again is acceptable, choose a simpler migration: rename the cookie, revoke old sessions on schedule, and issue the new cookie when users log back in. Do not swap the resolver on only a subset of instances without compatibility handling during a rolling deployment.

## 10. Testing WebSessionIdResolver

Because the resolver sits at the HTTP boundary, test both request reading and response writing.

### 10.1. Testing resolveSessionIds

Cases to include:

| Request | Expected Result |
|---|---|
| No `APPSESSION` cookie | Empty list |
| Cookie with valid ID | List containing that exact ID |
| Empty cookie | Empty list |
| Unrelated cookie | Does not affect result |
| Cookie with ID expired in repository | Resolver may still return the ID; the repository decides whether the session exists |

The resolver cannot know on its own whether an ID has a corresponding session in Redis or JDBC. It only reads the value from the request; existence verification belongs to the session repository.

### 10.2. Testing setSessionId and expireSession

With `MockServerWebExchange`, you can verify response cookies:

~~~java
@Test
void setSessionIdWritesProtectedCookie() {
    MockServerWebExchange exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/").build());

    WebSessionIdResolver resolver =
            new AppCookieWebSessionIdResolver(true);

    resolver.setSessionId(exchange, "opaque-session-id");

    ResponseCookie cookie =
            exchange.getResponse().getCookies().getFirst("APPSESSION");

    assertNotNull(cookie);
    assertEquals("opaque-session-id", cookie.getValue());
    assertTrue(cookie.isHttpOnly());
    assertTrue(cookie.isSecure());
    assertEquals("/", cookie.getPath());
    assertEquals("Lax", cookie.getSameSite());
}

@Test
void expireSessionWritesCookieWithZeroMaxAge() {
    MockServerWebExchange exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/").build());

    WebSessionIdResolver resolver =
            new AppCookieWebSessionIdResolver(true);

    resolver.expireSession(exchange);

    ResponseCookie cookie =
            exchange.getResponse().getCookies().getFirst("APPSESSION");

    assertNotNull(cookie);
    assertEquals("", cookie.getValue());
    assertEquals(Duration.ZERO, cookie.getMaxAge());
}
~~~

Imports and mock constructors may vary slightly across Spring Framework versions. Use the test APIs managed by your project's Spring Boot BOM version.

### 10.3. Integration Tests with a Real Repository

Integration tests should cover:

1. Initial request without a cookie; application creates `WebSession` when business logic requires it and issues the cookie via the resolver.
2. Subsequent request sends the cookie; repository loads the right session and handler reads attributes.
3. Logout or session invalidation; response issues an expired cookie and repository no longer holds an active session.
4. Resending the old cookie; application does not restore the revoked session.
5. Running across two instances sharing the repository; cookie issued by instance A is read by instance B.
6. Testing realistic HTTPS, cross-site, and domain/path environments.

Do not inspect only `ResponseCookie` objects in unit tests. Use an HTTP client with a cookie jar or browser automation to verify browsers receive and send cookies per policy.

## 11. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Every request creates a new session | Resolver fails to read the right cookie name or cookie is not sent back | Check cookie name, Path, Domain, Secure, SameSite, and next request |
| Browser keeps sending old cookie after logout | `expireSession` does not emit expired cookie or Path/Domain mismatches | Delete cookie using exact name, Path, and Domain |
| Cookie not stored over HTTPS behind reverse proxy | Wrong Secure attribute or TLS/proxy configuration | Ensure HTTPS per architecture and always emit Secure in production |
| Cross-site frontend does not send cookie | SameSite Lax/Strict or client did not enable credentials | Use SameSite=None; Secure only when cross-site is needed; configure explicit CORS and credentials |
| Cookie readable by JavaScript | Missing HttpOnly | Enable HttpOnly and fix XSS at the application layer |
| Some instances read session, others do not | Resolver, cookie name, or repository differs across nodes | Synchronize configuration and test rolling deployment |
| Duplicate cookie names with multiple entries | Changed Path or Domain without deleting old cookies | Emit expired cookies for each legacy scope before dropping support |

## 12. Pre-Production Checklist for Deploying a Resolver

- [ ] Application uses WebFlux and `WebSession`, not confused with Servlet `HttpSession`.
- [ ] Resolver properly implements all three methods of `WebSessionIdResolver`.
- [ ] Custom resolver is used only when the built-in resolver cannot satisfy requirements.
- [ ] Session cookie has `HttpOnly` and `Secure` in production.
- [ ] `SameSite` fits navigation flows and frontend/backend architecture.
- [ ] `Path` and `Domain` are consistent between cookie issuance and expiration.
- [ ] Cookie lifetime is distinguished from server-side TTL.
- [ ] Logout both revokes the session in the repository and expires the cookie on the client.
- [ ] Session ID is opaque, random, and contains no sensitive data.
- [ ] All instances share the same resolver, repository, and cookie configuration.
- [ ] Unit tests and integration tests exist for reading, issuing, and expiring cookies.
- [ ] Intact cookies or session IDs are never written to logs.

`WebSessionIdResolver` is the extension point allowing WebFlux applications to control how session IDs travel over HTTP. For standard needs, configure the built-in `CookieWebSessionIdResolver`; when custom formats or policies are required, implement a custom resolver that handles reading IDs, issuing cookies, and expiring cookies consistently. Combining secure cookie configuration with a shared reactive repository and multi-instance testing keeps sessions reliable in production environments.
