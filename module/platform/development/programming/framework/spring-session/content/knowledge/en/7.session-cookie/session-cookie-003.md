# SESSION, JSESSIONID Cookie Names and Interaction with Container Sessions

A session cookie typically carries only an identifier for the browser to send back on the next request. Session data such as login status, shopping cart, or other attributes is stored on the server side. Therefore, seeing a `JSESSIONID` or `SESSION` cookie in the browser is not enough to conclude where the session is stored. What needs to be determined is which component reads that cookie and uses the ID inside to look up the session data.

In Servlet applications, `JSESSIONID` is typically the servlet container's default cookie name. When integrating Spring Session, the default cookie name is typically `SESSION`. Both models can still expose the `HttpSession` API to controllers, but the container's session manager and Spring Session's `SessionRepository` are two different data management mechanisms.

## 1. The Cookie Carries the Session ID, Not the Entire Session

HTTP is a stateless protocol between requests. To link multiple requests into a single working session, the server generates a session ID and sends that ID to the client. The browser stores the ID in a cookie and automatically sends the appropriate cookie on subsequent requests.

Example of a response that may contain:

```http
Set-Cookie: SESSION=abc123; Path=/; HttpOnly; Secure; SameSite=Lax
```

The subsequent request may send:

```http
Cookie: SESSION=abc123
```

The value `abc123` in the example merely illustrates an identifier. The cookie does not need to contain the session attributes. When receiving a request, the server extracts the ID from the cookie, looks up the session in the corresponding store, and provides the data to the application.

Separating the ID from the session data has several benefits:

- Session data can be stored in container memory, Redis, JDBC, or another repository.
- The client holds only a short identifier, not the entire session data.
- The server can revoke a session by deleting or invalidating the server-side data.
- Multiple instances can restore the same session if they share a repository and compatible configuration.

The session ID is sensitive information. Someone who obtains an active ID may be able to use the user's session. Do not log session cookie values into public logs, URLs, or unprotected analytics systems.

## 2. Where Do JSESSIONID and SESSION Come From?

### JSESSIONID: The Common Cookie of Servlet Containers

When an application uses the default session manager of Tomcat, Jetty, or another servlet container, the container typically creates a cookie named `JSESSIONID`. The container reads this ID to find the session in its management mechanism. In common configurations, sessions are stored in the container process's memory; persistence or clustering mechanisms depend on the vendor and configuration.

### SESSION: The Default Cookie of Spring Session

When a Servlet application uses Spring Session with `CookieHttpSessionIdResolver`, `DefaultCookieSerializer` typically uses the cookie name `SESSION`. The resolver reads the cookie, passes the ID to Spring Session, and uses that ID to look up the session via `SessionRepository`. The repository can connect to Redis or JDBC.

| Characteristic | `JSESSIONID` in the container model | `SESSION` in the Spring Session model |
|---|---|---|
| Component that typically creates the cookie | Servlet container | Spring Session cookie resolver/serializer |
| Component that looks up the session | Container's session manager | `SessionRepository` |
| Common storage location | Container memory or vendor clustering mechanism | Redis, JDBC, or a supported repository |
| Application API | `HttpSession` | `HttpSession` via `SessionRepositoryFilter` |
| Sharing scope | According to container clustering capabilities | Instances sharing a repository and compatible configuration |

Cookie names are common defaults, not mandatory identifiers of session type. A container can be configured to rename `JSESSIONID`; Spring Session can also change `SESSION` to another name. Changing the cookie name does not change where session data is stored.

## 3. How Does Spring Session Read and Write Cookies?

In a Servlet application, `SessionRepositoryFilter` wraps the request and response. By default, Spring Session uses `CookieHttpSessionIdResolver` to receive and send the session ID. The resolver uses `CookieSerializer` to turn the ID into a cookie in the response and read the cookie from the request.

Typical request flow:

1. The browser sends the `SESSION` cookie along with the session ID.
2. `SessionRepositoryFilter` receives the request before application components access the session.
3. `CookieHttpSessionIdResolver` reads the cookie and provides the ID to Spring Session.
4. `SessionRepository` finds the session by ID in Redis, JDBC, or the configured repository.
5. The request wrapper provides the `HttpSession` API to controllers and Servlet components.
6. When the session is created or modified, Spring Session saves data according to the configuration's flush/save policy.
7. The resolver writes the session ID cookie to the response when needed.

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as SessionRepositoryFilter
    participant I as CookieHttpSessionIdResolver
    participant R as SessionRepository
    participant D as Redis/JDBC
    participant A as Application
    B->>F: Request with Cookie: SESSION=id
    F->>I: Resolve session ID
    I-->>F: id
    F->>R: findById(id)
    R->>D: Read session
    D-->>R: Session data
    R-->>F: Session
    F->>A: Request wrapper / HttpSession
    A-->>F: Modify attributes
    F->>R: save(session)
    R->>D: Write data
    F-->>B: Response and Set-Cookie when needed
```

The cookie resolver only handles exchanging the ID over HTTP. The repository is responsible for storing and restoring data. Therefore, changing the cookie name does not make Spring Session automatically read sessions from container memory.

## 4. Renaming the Spring Session Cookie

You can configure `DefaultCookieSerializer` as a bean to change the cookie name and adjust security attributes. For example:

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
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
```

In this example, the cookie name is explicitly set to `SESSION`, which is also Spring Session's common default. `HttpOnly` restricts JavaScript from reading the cookie; `Secure` instructs the browser to send the cookie only over HTTPS; `SameSite` controls cookie transmission in certain cross-site contexts. Choose `SameSite` based on login flows, redirects from identity providers, and the application's integration requirements.

Only enable `Secure` when the application is accessed over HTTPS. If the application runs behind a reverse proxy or load balancer that terminates TLS, configure forwarded headers and trust only controlled proxies so the application recognizes the original scheme accurately. If the application thinks the request is HTTP, the serializer may generate cookies without the Secure attribute even though external clients connect via HTTPS.

You can further customize cookie path, domain, and max-age via `DefaultCookieSerializer`. Only set a broad domain when truly needing to share cookies across subdomains; the wider the scope, the more applications can receive that cookie. Cookie path should be restricted to the application's scope when multiple applications share a host. Cookie max-age controls how long the browser keeps the cookie, while session timeout controls how long the session is considered inactive on the server side.

## 5. Can JSESSIONID Be Used for Spring Session?

Yes. Spring Session can be configured to use the cookie name `JSESSIONID`:

```java
@Bean
CookieSerializer cookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("JSESSIONID");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");
    return serializer;
}
```

This is useful when a system needs to keep a cookie name already expected by clients or an integration layer. However, after configuring it this way, the `JSESSIONID` issued by Spring Session still contains an ID resolved by Spring Session and looked up in the repository. Having the same name as the container's default cookie does not turn a Redis/JDBC session into a container-managed session.

If the container also issues `JSESSIONID`, the two mechanisms may conflict. Ensure only one component manages that cookie within the corresponding domain/path scope, and ensure `SessionRepositoryFilter` runs before any other filter or code that could create a native session.

## 6. When JSESSIONID and SESSION Appear Together

An application can issue both `JSESSIONID` and `SESSION` if the container creates a native session and Spring Session creates its own session. This can happen when a filter, listener, or integration component calls `request.getSession()` before the request is wrapped by `SessionRepositoryFilter`, or when the application intentionally uses two independent mechanisms.

Two cookies with different names can coexist in the browser. When a request sends both, the container may use `JSESSIONID` to bind the native session, while Spring Session uses `SESSION` to query the repository. A single request can then carry two distinct session identifiers. Controllers using Spring Session's request wrapper normally operate on the session provided by Spring Session; a component running before the filter may have created or used the container session.

Signs that warrant investigation:

- The response contains two `Set-Cookie` headers for `JSESSIONID` and `SESSION`.
- A session appears in container memory with no corresponding record in Redis/JDBC.
- A controller sees an attribute set in a previous request, but another filter does not see that attribute.
- After logging out, one cookie remains or a session stays stored in one place.

Not every response with two cookies is wrong. What matters is determining whether the application intentionally uses two sessions. If you only want Spring Session to manage Servlet sessions, check filter ordering and every place creating a session before the filter to eliminate unnecessary container sessions.

## 7. Domain, Path, and Duplicate Cookie Names

Browsers identify cookies by attributes such as name, domain, and path. Two cookies with the same name can exist if their domain or path scopes differ. When sending a request, the `Cookie` header carries only names and values; path/domain metadata is not included. If a request matches multiple cookies with the same name, the server may receive multiple pairs with the same name, and how the library resolves them may not match what the application expects.

For example, two applications on the same host might set a `SESSION` cookie with paths `/app-a` and `/app-b`. If path configuration is too broad or both applications set path `/`, cookies may be sent to multiple endpoints. Avoid creating multiple cookies with the same name, domain, and path managed by different session managers.

When deploying multiple applications or multiple subdomains:

- Set distinct cookie names if the applications have independent sessions.
- Choose a path matching the application's context path.
- Set a shared domain only when cookie sharing is genuinely needed and an appropriate authentication/session-sharing mechanism is designed.
- Do not use a shared cookie name as an assumption for session sharing; applications must also share the repository, namespace, serialization format, and authentication rules.

## 8. Resolvers Can Use Headers Instead of Cookies

By default in Servlet applications, Spring Session typically uses a cookie resolver. For API clients or systems that do not use browser cookies, you can choose `HeaderHttpSessionIdResolver` to receive the session ID via an HTTP header.

Example configuring a resolver using the `X-Auth-Token` header:

```java
@Bean
HttpSessionIdResolver httpSessionIdResolver() {
    return HeaderHttpSessionIdResolver.xAuthToken();
}
```

When using a header resolver, the client sends the ID in the corresponding header instead of a cookie; the response also returns the ID via the header. This is an option to consider for API clients with their own token storage mechanisms. Do not send session IDs via URLs because URLs frequently appear in browser history, access logs, referrers, and monitoring systems.

Cookie resolvers and header resolvers are two transport methods for the ID. They do not change the repository storing sessions. If you switch resolvers while a system is already live, old clients may continue sending cookies while the new server only reads headers; plan the transition and compatibility testing carefully.

## 9. Migrating from Container JSESSIONID Cookies to Spring Session SESSION

When adding Spring Session to an application using the container's default sessions, existing sessions in container memory are not automatically copied to Redis or JDBC. If Spring Session switches to the `SESSION` cookie, browsers will begin sending the new ID issued by Spring Session. Old sessions identified by `JSESSIONID` may remain in the container until they expire or are deleted, but they do not become data in the new repository.

A simple migration plan may accept requiring users to log in again:

1. Choose a deployment window and notify users if re-authentication impacts them.
2. Configure the Spring Session repository and verify all instances connect to the shared store.
3. Let Spring Session use the `SESSION` cookie or choose an agreed-upon distinct name.
4. Ensure Spring Session's filter runs before any component accessing `HttpSession`.
5. Test login, subsequent requests, instance switching, and logout.
6. Monitor the count of old container sessions and clean them up according to container policy.

If you need to preserve active sessions, you must build a controlled migration mechanism: read the old session, map attributes, create a new session in the repository, decide whether to issue a new ID or keep the ID, and handle expiration and security. Simply changing the cookie name to `JSESSIONID` does not perform that migration. When reusing the cookie name, Spring Session treats the received value as an ID to look up in its repository; if no matching record exists, the session will not be restored from the container.

## 10. Logout and Cookie Revocation

Logout must revoke session data on the server side. With the Servlet API, `HttpSession.invalidate()` is the standard approach:

```java
@PostMapping("/logout")
public String logout(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session != null) {
        session.invalidate();
    }
    return "redirect:/login";
}
```

When Spring Session manages the request, the invalidate operation is forwarded to the repository to delete the session. The resolver also sends a cookie deletion directive matching the configured cookie name and scope. If the cookie name or path changed between creation and deletion, the browser may retain the old cookie; ensure cookie expiration configuration matches the issued cookie.

If the application previously issued both `JSESSIONID` and `SESSION`, logout needs to account for both session sources. Invalidating the Spring Session session does not automatically delete the container's native session if it was created separately. Similarly, deleting the container session does not automatically delete data in Redis/JDBC.

## 11. Session Cookie Security

Cookie attributes should be chosen according to the deployment model:

| Attribute | Meaning | Practical Recommendation |
|---|---|---|
| `Secure` | Send cookie only over HTTPS | Enable in production environments using HTTPS |
| `HttpOnly` | Prevent JavaScript from reading cookie via browser APIs | Enable for standard session cookies |
| `SameSite` | Control cookie sending in certain cross-site requests | Choose `Lax`, `Strict`, or `None` per authentication flow; `None` requires `Secure` in modern browsers |
| `Path` | Restrict paths receiving the cookie | Scope to the application if separating apps on the same host |
| `Domain` | Determine hosts/subdomains that can receive the cookie | Avoid broad domains if sharing is unnecessary |
| `Max-Age` / `Expires` | Browser-side cookie lifetime | Distinguish from server-side session inactivity timeout |

Secure cookies do not replace HTTPS, CSRF protection, or authentication. `HttpOnly` does not stop malicious scripts from using the browser to send requests; `SameSite` is also not the sole CSRF defense for every architecture. For applications with cross-domain login flows, test redirect and callback behavior when changing `SameSite`.

## 12. Testing Cookie Names and Container Interaction

To verify the application uses the intended session mechanism, test at the HTTP level and inspect the repository:

1. Clear old cookies for the test domain/path to start from a clean state.
2. Send a session-creating request and inspect the `Set-Cookie` header: containers typically issue `JSESSIONID`, while default Spring Session typically issues `SESSION`.
3. Send a subsequent request with the cookie and confirm attributes are restored.
4. Confirm the session is written in Redis/JDBC when using Spring Session.
5. Send a request to another instance and confirm the same session ID still retrieves the data.
6. Call logout, confirm the repository revoked the session, and verify the response expires the right cookie.
7. Verify the response does not issue unexpected container cookies; review filter order if both `JSESSIONID` and `SESSION` appear.
8. Test cookies with the same name and different paths/domains in an integration environment to detect scope overlaps.

When debugging, use browser Developer Tools or an HTTP client to inspect `Set-Cookie` and `Cookie`. Do not share raw session ID values in reports or unredacted screenshots. Server-side logs should record events and processing outcomes without logging plaintext session IDs.

## 13. Key Takeaways

- `JSESSIONID` is typically associated with the servlet container's session manager; `SESSION` is typically Spring Session's default cookie.
- Both mechanisms can provide `HttpSession`, but the data source and ID-resolution components differ.
- Spring Session uses `HttpSessionIdResolver` and `CookieSerializer` to exchange the ID; `SessionRepository` stores session data.
- Spring Session's cookie name can be changed to `JSESSIONID`, but renaming does not migrate old sessions and does not turn the repository into the container manager.
- If both the container and Spring Session create sessions, inspect filter order, cookie name/path/domain, and logout flows.
- To share sessions across multiple instances, instances must use the same repository and compatible configuration; using the same cookie name alone is not enough.

When analyzing a session cookie, trace three steps: who issued the cookie, who reads the session ID, and which store holds the session data. Those three answers reveal whether the request is using a container session or a Spring Session-managed session, while also exposing conflicts when both mechanisms coexist.
