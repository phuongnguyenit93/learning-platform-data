# WebSessionIdResolver and Customizing Cookies or Headers

In a Spring WebFlux application, the session identifier is exchanged over HTTP using the `WebSessionIdResolver` contract. The resolver reads the session ID from the request and emits the session ID or an expiration directive in the response. This allows the client to identify the same `WebSession` across multiple requests while Spring Session persists session data in a shared reactive repository.

There are two common exchange mechanisms: cookies and HTTP headers. `CookieWebSessionIdResolver` fits browsers that automatically send cookies; `HeaderWebSessionIdResolver` fits API clients or mobile apps that explicitly manage headers. Both only transport the session identifier. They do not store session data, authenticate users, or grant access permissions.

This lesson focuses on WebFlux and reactive Spring Session. This is the `WebSession` and `ReactiveSessionRepository` model, distinct from Servlet `HttpSession` and `SessionRepository`. Applications must select a resolver based on client type, configure appropriate security attributes, and test both the request and response paths.

## 1. What does WebSessionIdResolver solve?

Every HTTP request needs to carry an identifier so the server can look up the client's session. In WebFlux, Spring Framework defines the `WebSessionIdResolver` interface in the `org.springframework.web.server.session` package. This interface operates on `ServerWebExchange`, the object representing the request and response in a reactive flow.

Three primary methods:

| Method | Role |
|---|---|
| `resolveSessionIds(exchange)` | Read the list of session IDs from the current request |
| `setSessionId(exchange, sessionId)` | Send the session ID back to the client via the response |
| `expireSession(exchange)` | Instruct the client to remove the current session identifier |

Common standard implementations:

- `CookieWebSessionIdResolver`: reads and writes the session ID using a cookie.
- `HeaderWebSessionIdResolver`: reads and writes the session ID using an HTTP header.

The resolver does not access Redis or a database. It only supplies IDs to `WebSessionManager`. `WebSessionManager` collaborates with `WebSessionStore` and `ReactiveSessionRepository` to restore or create a `WebSession`.

Distinguish the reactive API from Servlet:

| WebFlux | Servlet |
|---|---|
| `WebSessionIdResolver` | `HttpSessionIdResolver` |
| `WebSession` | `HttpSession` |
| `WebSessionManager` | `SessionRepositoryFilter` |
| `ReactiveSessionRepository` | `SessionRepository` |
| `ServerWebExchange` | `HttpServletRequest`/`HttpServletResponse` |

Do not configure Servlet's `CookieHttpSessionIdResolver` or `HeaderHttpSessionIdResolver` for a WebFlux application. The class names are similar, but they belong to two different APIs and request lifecycles.

## 2. Where does the resolver sit in the WebFlux flow?

Spring Session replaces WebFlux's default `WebSession` with an implementation backed by `ReactiveSessionRepository`. The reactive configuration registers `WebSessionManager` to coordinate loading, creating, and saving sessions.

Conceptual processing flow:

    Client sends HTTP request
             |
             | Cookie or header containing session ID
             v
    WebSessionManager
             |
             | WebSessionIdResolver reads ID
             v
    ReactiveSessionRepository
             |
             | Load session from data store
             v
    WebSession
             |
             v
    WebFilter / Handler / Controller
             |
             | Read or modify attributes
             v
    WebSessionManager saves session
             |
             | Resolver writes ID or clears ID
             v
    HTTP response returned to client

With Redis, reactive applications typically use `ReactiveRedisSessionRepository` and `@EnableRedisWebSession` configuration. If providing a repository yourself, `@EnableSpringWebSession` can register `WebSessionManager` based on a `ReactiveSessionRepository` bean.

Example enabling Redis-backed `WebSession`:

~~~java
@Configuration
@EnableRedisWebSession(maxInactiveIntervalInSeconds = 1800)
public class ReactiveSessionConfiguration {

    @Bean
    public WebSessionIdResolver webSessionIdResolver() {
        CookieWebSessionIdResolver resolver =
                new CookieWebSessionIdResolver();

        resolver.setCookieName("SESSION");
        resolver.addCookieInitializer(builder -> builder
                .path("/")
                .httpOnly(true)
                .secure(true)
                .sameSite("Lax"));

        return resolver;
    }
}
~~~

This is a configuration for a Servlet-free WebFlux application using reactive Redis sessions. You need the Spring Session Redis dependency and an appropriate reactive Redis connection configuration. Do not use `@EnableRedisHttpSession` in this example, as that annotation is for Servlet `HttpSession`.

When using a custom-built repository or another reactive store, configuration can use `@EnableSpringWebSession` and provide exactly one `ReactiveSessionRepository`. The repository must perform non-blocking operations; do not wrap blocking JDBC in `Mono`/`Flux` and treat it as a truly reactive repository.

## 3. CookieWebSessionIdResolver and default cookies

Spring Session uses `CookieWebSessionIdResolver` as the default resolver for WebFlux when no custom resolver is provided. The default cookie name is `SESSION`. When a client does not yet have a session, WebFlux can create a `WebSession`; the resolver writes the session ID into a response cookie. Subsequent requests send that cookie back.

Example response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: SESSION=<session-id>; Path=/; HttpOnly; Secure; SameSite=Lax
Content-Type: application/json
~~~

The value `session-id` is only a placeholder. The actual session ID is generated by Spring Session. The browser stores the cookie and automatically sends it back according to the configured domain, path, `Secure`, and `SameSite` attributes.

The cookie resolver provides these operations:

- `setCookieName(String)`: change the cookie name.
- `setCookieMaxAge(Duration)`: set browser-side retention duration.
- `addCookieInitializer(...)`: add cookie attributes such as path, domain, `HttpOnly`, `Secure`, and `SameSite`.
- `resolveSessionIds(...)`: read session IDs from cookies in the request.
- `setSessionId(...)`: write a cookie containing the new ID.
- `expireSession(...)`: send an expired cookie so the client removes the ID.

Cookies are convenient for browser applications because the browser handles sending them automatically. Configuration must account for domain, path, HTTPS, `SameSite`, and whether frontend/backend are deployed on the same or different origins.

## 4. Customizing cookie attributes

You can use `addCookieInitializer` to customize the `ResponseCookie` builder. Example:

~~~java
@Bean
public WebSessionIdResolver webSessionIdResolver() {
    CookieWebSessionIdResolver resolver =
            new CookieWebSessionIdResolver();

    resolver.setCookieName("APP_SESSION");
    resolver.addCookieInitializer(builder -> builder
            .path("/")
            .httpOnly(true)
            .secure(true)
            .sameSite("Lax"));

    return resolver;
}
~~~

Meaning of each attribute:

| Attribute | Meaning | Recommendation |
|---|---|---|
| Name | Name of the cookie holding the session ID | Use a distinct name when separating applications |
| Path | Path scope for which the browser sends the cookie | `/` if the cookie is needed across the entire application |
| Domain | Host/subdomain scope receiving the cookie | Set only when sharing across subdomains is genuinely required |
| HttpOnly | Prevents JavaScript from reading the cookie via `document.cookie` | Enable for browser session cookies |
| Secure | Sends the cookie only over HTTPS | Enable in production |
| SameSite | Controls sending cookies in cross-site contexts | Choose `Lax`, `Strict`, or `None` based on login flows |
| Max-Age | Duration the cookie persists on the client | Choose based on user experience and session policy |

`SameSite=Strict` restricts cookies in cross-site navigations; this can affect login flows traversing an external identity provider. `SameSite=Lax` usually balances usability with restricting cross-site requests. `SameSite=None` permits cookies in cross-site contexts, but modern browsers require `Secure`. Test OAuth/OIDC, payment, or redirect flows if your application uses them.

Do not set `Domain` broader than necessary. An overly broad domain cookie can cause multiple subdomains to receive the session credential. If cookie sharing is not needed, let the browser treat it as a host-only cookie.

## 5. Distinguishing cookie Max-Age from WebSession timeout

Cookie `Max-Age` and repository session timeout are two separate limits.

- Cookie `Max-Age` governs how long the browser keeps the cookie.
- `WebSession` inactivity time governs how long before the repository considers the session expired due to inactivity.

Example configuring the repository with a 30-minute timeout:

~~~java
@EnableRedisWebSession(maxInactiveIntervalInSeconds = 1800)
~~~

The cookie can be configured with a 30-minute `Max-Age`:

~~~java
resolver.setCookieMaxAge(Duration.ofMinutes(30));
~~~

The two values can match, but they do not automatically mean the same thing. If the cookie outlives the session in the repository, the browser may send an ID that no longer has a matching session. The server must reject it or create a new session depending on how the endpoint handles it. If the cookie expires sooner than the repository entry, the session may still exist in Redis, but the client no longer has the ID to restore it.

The default `Max-Age` of `CookieWebSessionIdResolver` is `-1`, meaning a session cookie discarded by the browser when the browser session ends. This is not the server data TTL. The repository still has its own expiration to purge data.

Do not use cookie `Max-Age` as a security revocation mechanism. Upon logout or account lock, the application must invalidate `WebSession` on the server. Deleting the cookie only removes the client-side identifier.

## 6. HeaderWebSessionIdResolver and exchanging IDs by header

For API clients, mobile apps, or SPAs managing credentials themselves, the session ID can be passed in an HTTP header. `HeaderWebSessionIdResolver` is Spring Framework's implementation for reading and writing the ID via a header.

The default header for `HeaderWebSessionIdResolver` is `SESSION`. You can set a custom name, such as `X-Session-Id`:

~~~java
@Bean
public WebSessionIdResolver webSessionIdResolver() {
    HeaderWebSessionIdResolver resolver =
            new HeaderWebSessionIdResolver();

    resolver.setHeaderName("X-Session-Id");
    return resolver;
}
~~~

Client sends the session ID in the request:

~~~http
GET /api/profile HTTP/1.1
Host: api.example.test
X-Session-Id: <session-id>
~~~

When the server creates or updates a session, the response may contain:

~~~http
HTTP/1.1 200 OK
X-Session-Id: <session-id>
Content-Type: application/json
~~~

The client must read the response header value, store the ID per the platform's security policy, and resend it on every request needing the session. If the client does not resend the ID, the server cannot associate the new request with the previous session.

Unlike the cookie resolver, the header resolver does not set cookies. Therefore, `HttpOnly`, `Secure`, `SameSite`, `Path`, and `Domain` attributes do not apply to headers. Transport over HTTPS and protecting where the client stores the ID become especially important.

## 7. Clients must handle the header lifecycle

A client using headers must complete all of these steps:

1. Send the initial request without a session ID.
2. Read the session ID from the response header when the server creates a session.
3. Store the ID in memory or a secure credential store.
4. Resend the ID in the header on subsequent requests.
5. Replace the ID if the server issues a new ID after a security operation.
6. Clear the ID on the client when receiving an expiration signal or upon logout.
7. Handle lost responses, invalid IDs, or expired sessions.

JavaScript example with the Fetch API:

~~~javascript
let sessionId = null;

async function callProfile() {
    const headers = {};

    if (sessionId) {
        headers["X-Session-Id"] = sessionId;
    }

    const response = await fetch("/api/profile", {
        method: "GET",
        headers
    });

    const returnedId = response.headers.get("X-Session-Id");

    if (returnedId !== null) {
        sessionId = returnedId.length === 0 ? null : returnedId;
    }

    if (!response.ok) {
        throw new Error("Profile request failed");
    }

    return response.json();
}
~~~

This example keeps the ID in page memory solely for illustration. Real applications must choose an appropriate storage mechanism. Never write session IDs into URLs, query strings, analytics, or logs. If stored in `localStorage`, any script running on the same origin can read the ID; XSS can therefore lead to session hijacking.

## 8. CORS when using headers from another origin

If the frontend and WebFlux API are on different origins, a custom header typically causes the browser to send a CORS preflight request. The server must allow the header in requests and expose the header so JavaScript can read it in responses.

Example reactive CORS configuration:

~~~java
@Bean
public CorsWebFilter corsWebFilter() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.test"));
    config.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE", "OPTIONS"));
    config.setAllowedHeaders(List.of("Content-Type", "X-Session-Id"));
    config.setExposedHeaders(List.of("X-Session-Id"));
    config.setAllowCredentials(false);

    UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);

    return new CorsWebFilter(source);
}
~~~

Two critical settings:

| CORS setting | Effect |
|---|---|
| `allowedHeaders` | Permits the browser to send `X-Session-Id` in requests |
| `exposedHeaders` | Permits JavaScript to read `X-Session-Id` in responses |

If `allowedHeaders` is missing, preflight requests may be rejected. If `exposedHeaders` is missing, the server may return the ID, yet JavaScript cannot read it. Permit only necessary origins, methods, and headers; do not enable wildcards arbitrarily.

If using cross-origin cookies instead of headers, CORS and credentials policies differ: the frontend must send requests with credentials, the server must allow credentials and specify explicit origins, and cookie `SameSite` must also align. Do not mix both models without clarifying which credential is actually in use.

## 9. Handling expiration and logout

The resolver only notifies the client about the session identifier. To log out properly, the application must invalidate `WebSession` on the server and let the resolver remove the cookie or header.

WebFlux controller example:

~~~java
@PostMapping("/api/logout")
public Mono<ResponseEntity<Void>> logout(WebSession session) {
    return session.invalidate()
            .thenReturn(ResponseEntity.noContent().build());
}
~~~

When `WebSession` is invalidated, WebFlux/Spring Session handles deleting session data per the repository and calls the resolver so the client drops the identifier. With `CookieWebSessionIdResolver`, the response sends an expired cookie. With `HeaderWebSessionIdResolver`, the response uses the corresponding header to tell the client to clear the ID.

The client may still retain the old ID if the logout response is lost or unhandled. That must never make the old session valid again: requests sending an invalidated ID must fail to restore the deleted session. Thus, server-side invalidation is the primary revocation step; clearing the client-side credential is a complementary synchronization step.

In a reactive Spring Security application, use Spring Security's logout flow to clear `SecurityContext` and invalidate `WebSession` per configuration. Do not just delete the header/cookie on the client and consider logout complete.

## 10. Rotating the session ID after authentication

After a user logs in, Spring Security can rotate the session ID to guard against session fixation. With WebFlux, `WebSession` provides `changeSessionId()`, returning `Mono<Void>`. The ID change must be persisted and sent back to the client via the resolver.

Example illustrating the reactive operation:

~~~java
public Mono<Void> rotateSessionId(WebSession session) {
    return session.changeSessionId();
}
~~~

Do not generate a new ID on the client or overwrite the header with a random string. IDs must be managed by the session repository/framework. The client must update to the new ID received from the response so subsequent requests continue using the current session.

If a proxy strips the new header or cookie from the response, the client may keep sending the old ID and lose the session. Therefore, test login, ID rotation, and follow-up requests across all actual proxies/gateways.

## 11. Securing session IDs in cookies and headers

A session ID is a bearer credential: anyone holding an active ID may be able to use the session. Protect it like a temporary password.

For cookies:

- Enable `Secure` in production and serve exclusively over HTTPS.
- Enable `HttpOnly` so JavaScript cannot read the cookie.
- Select `SameSite` based on login flows and cross-site requirements.
- Restrict `Path` and `Domain`.
- Never write cookies to logs or traces.
- Invalidate the server-side session on logout.

For headers:

- Transmit only over HTTPS.
- Never write session headers to access logs, traces, WAF logs, or telemetry.
- Protect client-side credential storage.
- Restrict CORS origins and headers.
- Prevent XSS from reading the ID by using `HttpOnly` cookies when possible.
- Revoke the server-side session on logout, account lock, or suspected ID exposure.

A custom header does not automatically create complete CSRF protection. It may make simple HTML forms harder to send credentials, but XSS can exploit the credential and overly permissive CORS can allow another site to interact with the API. CSRF configuration must be based on how the browser holds and transmits session credentials. Do not disable CSRF merely because the resolver uses a header.

## 12. Do not confuse the resolver with the repository and authentication

WebFlux session components have distinct responsibilities:

| Component | Responsibility |
|---|---|
| `WebSessionIdResolver` | Reads/writes the session ID via cookie or header |
| `WebSessionManager` | Coordinates retrieving `WebSession` during a request |
| `WebSessionStore` | Strategy for creating and persisting `WebSession` |
| `ReactiveSessionRepository` | Reactively saves, loads, updates, and deletes `Session` |
| Reactive Spring Security | Restores `Authentication`, authenticates, and authorizes |
| Controller/service | Executes business logic after access is verified |

A request containing an `X-Session-Id` header is not automatically authenticated. The ID may be wrong, expired, or revoked. After restoring `WebSession`, Spring Security must still resolve `Authentication` and check endpoint permissions.

Similarly, `CookieWebSessionIdResolver` is not Servlet's cookie serializer. It works with `ResponseCookie` and `ServerWebExchange` in WebFlux. Servlet's `DefaultCookieSerializer` settings do not apply to `WebSessionIdResolver`.

## 13. Reactive repositories and JDBC limitations

WebFlux requires non-blocking processing flows. Reactive Spring Session uses `ReactiveSessionRepository`, such as `ReactiveRedisSessionRepository` for Redis. The standard JDBC repository is a `SessionRepository` using `JdbcOperations`, intended for the Servlet/blocking model; it cannot be plugged directly into `WebSessionManager` as a `ReactiveSessionRepository`.

If an application needs WebFlux with a relational database, you must choose a truly reactive implementation or build a custom repository on a suitable reactive driver. Do not run blocking JDBC on event-loop threads, as that can stall handling of many requests and defeat the benefits of WebFlux.

When evaluating a reactive repository, verify:

- Load/save/delete operations return a `Publisher` and do not block.
- Timeouts and expiration are handled server-side.
- Session ID rotation is supported.
- Multiple instances share the same session store.
- Serialization is compatible across versions.
- Concurrent update behavior is tested.
- Lifecycle events are supported and whether they can be delayed or lost.

Cookie/header resolvers can work with many types of `ReactiveSessionRepository`. However, storage capabilities, TTL, indexing, and events depend on the specific repository.

## 14. Testing cookies and headers with WebTestClient

Test the resolver over HTTP rather than only verifying that the bean was created. `WebTestClient` can assert cookies/headers in the response and send the identifier back on subsequent requests.

Test cases:

1. First request has no ID and the endpoint creates a `WebSession`.
2. Response includes the `SESSION` cookie or header depending on the resolver.
3. Second request resends the ID and reads back the saved session attribute.
4. Cookie has the right name, `Path`, `Secure`, `HttpOnly`, and `SameSite`.
5. Header resolver uses the right custom header name.
6. Logout invalidates the session and the response instructs the client to delete the ID.
7. Resending the old ID after logout does not restore the session.
8. Session ID rotation after login emits a new ID and the client uses the new ID on the next request.
9. CORS preflight permits the request header and the response exposes the header.
10. Two instances sharing the repository can restore the same `WebSession`.
11. Repository timeouts and rejection of expired sessions.
12. Logs/proxies do not record session ID values.

Example checking headers with `WebTestClient` can follow this pattern:

~~~java
webTestClient.get()
        .uri("/api/profile")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().exists("X-Session-Id");
~~~

This example checks the response header; there must be an endpoint that actually creates a session for the header to be emitted. With a cookie resolver, check `Set-Cookie` and its specific attributes rather than only checking the status code.

## 15. Common errors and how to investigate

| Symptom | Possible cause | How to inspect |
|---|---|---|
| Every request creates a new session | Client does not resend cookie/header or resolver reads the wrong name | Inspect actual requests and the resolver bean |
| Response has no cookie | Endpoint has not started/created a session or response already committed | Check `WebSession` usage and response headers |
| JavaScript cannot read the ID header | Missing `Access-Control-Expose-Headers` | Inspect the CORS response |
| Preflight is rejected | Header missing from `allowedHeaders` | Check `OPTIONS` and CORS policy |
| Cookie is not sent cross-site | Mismatched `SameSite`, `Secure`, `Domain`, or credentials | Check browser cookie policies |
| Old ID is still sent after logout | Client has not cleared credential or logout response was lost | Check `expireSession` and server-side invalidation |
| One instance cannot find the session | Nodes do not share the same reactive repository/namespace | Check connections, namespace, and configuration |
| Event loop is stalled | Repository or code invokes blocking operations | Search for JDBC/blocking calls in reactive chains |
| Session lost after login | Client did not update session ID after rotation | Inspect login response and next request |

When investigating, observe both requests and responses. A response carrying a session ID does not prove the client saved and resent it; a request carrying an ID does not prove the repository still holds a valid session.

## 16. Choosing cookie or header?

| Situation | Typical suitable choice |
|---|---|
| Traditional browser web app | `CookieWebSessionIdResolver` |
| Same-site SPA wanting `HttpOnly` cookies | Cookie resolver with appropriate cookie policy |
| Mobile app managing credentials itself | `HeaderWebSessionIdResolver` |
| API client without a cookie jar | Header resolver |
| Cross-origin browser SPA | Either can work; requires designing CORS, `SameSite`, and credential storage |
| System wanting to prevent JavaScript from reading session IDs | `HttpOnly` cookie is usually better suited |
| Backend using stateless JWT | No `WebSessionIdResolver` needed just to pass JWTs |

Cookies generally let the browser manage session credentials automatically and support `HttpOnly`. Headers suit clients that explicitly control requests. Neither choice is automatically more secure; the decision must weigh XSS/CSRF risks, CORS, domain topology, client platforms, and operational requirements.

## 17. Implementation checklist

Before deploying the resolver to production, confirm:

- WebFlux uses `WebSession` and `ReactiveSessionRepository`.
- `WebSessionManager` is configured via `@EnableRedisWebSession` or `@EnableSpringWebSession` as appropriate.
- There is exactly one unambiguous `WebSessionIdResolver`.
- Cookie resolver uses appropriate name, `Path`, `Secure`, `HttpOnly`, `SameSite`, and `Domain`.
- Cookie `Max-Age` is not confused with repository session timeout.
- Header resolver uses a consistent header name across client, proxy, and server.
- CORS permits sending the request header and reading the response header when needed.
- Logout invalidates the session on the server and clears the identifier on the client.
- Login/session fixation updates to a new ID.
- Session IDs are never written to logs, URLs, or telemetry.
- All instances share the same repository, namespace, and compatible serializer.
- `WebTestClient` tests cover create, read, ID rotation, logout, expiration, and requests across multiple instances.
- No blocking JDBC repository is placed onto the reactive event loop.

## Conclusion

`WebSessionIdResolver` is Spring Framework's contract for WebFlux to read session IDs from requests and send IDs or expiration directives in responses. `CookieWebSessionIdResolver` uses the `SESSION` cookie by default and allows customizing attributes via `addCookieInitializer`; `HeaderWebSessionIdResolver` uses the `SESSION` HTTP header by default and allows renaming the header. The resolver only transports the identifier, while `WebSessionManager` and `ReactiveSessionRepository` manage session data. Distinguish cookie `Max-Age` from repository TTL, configure CORS when using headers, protect session IDs as credentials, invalidate sessions server-side on logout, and test the full lifecycle via `WebTestClient` in a multi-instance environment.

## References

- Spring Session WebSession Integration: https://docs.spring.io/spring-session/reference/web-session.html
- Spring Session Common Configurations: https://docs.spring.io/spring-session/reference/configuration/common.html
- Spring Session WebFlux Custom Cookie Guide: https://docs.spring.io/spring-session/reference/guides/boot-webflux-custom-cookie.html
- Spring Framework WebSessionIdResolver API: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/session/WebSessionIdResolver.html
- CookieWebSessionIdResolver API: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/session/CookieWebSessionIdResolver.html
- HeaderWebSessionIdResolver API: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/session/HeaderWebSessionIdResolver.html
