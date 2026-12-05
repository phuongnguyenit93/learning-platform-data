# Distinguishing Container HttpSession from Sessions Managed by Spring Session

In Servlet applications, Java code typically interacts with sessions through the `jakarta.servlet.http.HttpSession` interface. However, this interface does not dictate where session data is stored. Without Spring Session, the Servlet container usually manages sessions using its own session manager. With Spring Session integrated, the application still uses the `HttpSession` API, but Spring Session delegates creating, finding, saving, and deleting session data to a `SessionRepository` such as Redis or JDBC.

Therefore, you must distinguish **the API the application sees** from **the component that actually manages session data**. Understanding this boundary helps prevent creating two independent sessions, misconfiguring cookies, losing state when requests route to another instance, or logging out without revoking the session in storage.

## 1. HttpSession Is a Servlet Contract

`HttpSession` is an interface in the Servlet API providing a way to work with user-associated data across multiple requests. An application can obtain the session from `HttpServletRequest`, read and write attributes, check the ID, configure max inactive interval, or invalidate the session.

```java
@GetMapping("/cart")
public String cart(HttpServletRequest request) {
    HttpSession session = request.getSession();

    Integer count = (Integer) session.getAttribute("itemCount");
    count = (count == null) ? 1 : count + 1;
    session.setAttribute("itemCount", count);

    return "cart";
}
```

This controller snippet depends only on the Servlet API. It does not call Redis, JDBC, or container-specific APIs directly. When a request is processed, the implementation backing `HttpSession` determines how data is read and written.

The two ways to obtain a session have distinct semantics:

```java
HttpSession existing = request.getSession(false);
HttpSession current = request.getSession();
```

- `getSession(false)` returns the existing session if the request is already associated with a valid session; otherwise it returns `null` without creating a new session.
- `getSession()` requests the current session or creates a new session if the request does not yet have one.

This holds true when Spring Session manages sessions as well. Controllers can keep using `HttpSession` the exact same way in both models.

## 2. When Using Only the Servlet Container

If the application does not install Spring Session, the Servlet container (such as Tomcat, Jetty, or another Servlet-compatible container) typically provides a default session manager. When a request calls `getSession()`, the container creates or restores a session and manages its lifecycle.

In the common default configuration, session data resides in the container process's memory. The container maps the session ID received from the client to the corresponding session object in memory. The default cookie is typically named `JSESSIONID`; this cookie carries the ID, not all session attributes.

```mermaid
sequenceDiagram
    participant C as Browser
    participant T as Servlet container
    participant A as Application
    C->>T: Request with JSESSIONID
    T->>T: Session manager finds session in container
    T->>A: HttpServletRequest
    A->>T: getSession() / setAttribute()
    T->>T: Update container-managed session
    T-->>C: Response
```

This model is simple and fits single-instance applications or deployments that accept the container's own session management. However, if a load balancer distributes two consecutive requests to two independent instances, the second instance usually lacks session data sitting in the first instance's memory.

Some Servlet containers support persisting sessions to disk, replicating sessions across a cluster, or integrating a dedicated clustering mechanism. Those capabilities depend on the container and deployment configuration. Do not assume every container automatically shares sessions across instances.

## 3. When Using Spring Session in a Servlet Application

Spring Session replaces session data management behind the Servlet API. `SessionRepositoryFilter` is the primary integration point. This filter wraps `HttpServletRequest` and `HttpServletResponse`; the request wrapper provides access to an `HttpSession` managed by Spring Session.

When the application calls `request.getSession()`, the wrapper works with `SessionRepository` to create or restore a `Session` object. Operations on `HttpSession` are mapped to that session object. When changes need to be saved, Spring Session writes data through the configured repository.

```mermaid
sequenceDiagram
    participant C as Browser
    participant F as SessionRepositoryFilter
    participant R as SessionRepository
    participant A as Servlet Application
    participant D as Redis or JDBC
    C->>F: Request with session cookie
    F->>R: Look up session by ID
    R->>D: Read session data
    D-->>R: Session or not found
    R-->>F: Session object
    F->>A: Request wrapper and HttpSession
    A->>F: Read/write attributes
    F->>R: Save changes when needed
    R->>D: Write session
    F-->>C: Response and session ID
```

The key point is that `HttpSession` remains the application's programming interface, while the container's default session manager is no longer the primary source of truth. The repository can use Redis or JDBC, allowing multiple application instances to read the same session data when configured to share the store and interpret sessions identically.

In standard Spring Boot setups, adding the appropriate Spring Session dependency and data store connection properties is usually enough for Boot to configure the repository and filter. Example with Redis:

```java
@Configuration
@EnableRedisHttpSession
class SessionConfiguration {
    // Requires a configured RedisConnectionFactory.
}
```

This is how Spring Session Redis is enabled at the Spring Session level. In a Boot application already using the corresponding auto-configuration, this annotation is normally unnecessary. Choose only one configuration mechanism to avoid duplicate repository or filter registration.

## 4. Comparing the Two Models

| Aspect | Container-managed HttpSession | Spring Session-managed HttpSession |
|---|---|---|
| Controller API | `HttpSession` | `HttpSession` |
| Data management component | Servlet container's session manager | Spring Session's `SessionRepository` |
| Common storage location | Container process memory | Redis, JDBC, or supported repository |
| Sharing scope | Typically tied to a single container; clustering is vendor-dependent | Can be shared across multiple instances using compatible store and configuration |
| Session ID | Typically managed by container; default cookie is usually `JSESSIONID` | Managed by Spring Session/repository; default cookie is usually `SESSION` |
| Lifecycle and storage | Controlled by session manager and container configuration | Controlled by repository, TTL, and Spring Session configuration |
| Logout | Invalidates session inside container | Invalidates session and deletes data via repository |
| Operations | Depends on container, memory, and clustering | Also depends on data store, connections, serializer, TTL, and monitoring |

The cookie names in the table are common defaults, not a mandatory part of the `HttpSession` contract. Spring Session can be configured to use a different cookie name, including `JSESSIONID`, if compatibility with an existing system is needed. Regardless of cookie name, clearly identify which component reads the ID and which repository manages the corresponding data.

## 5. Cookies and Session IDs Do Not Reveal Where Data Is Stored

A cookie is merely how the browser sends back a session identifier. With the default container, the cookie is typically `JSESSIONID`. With Spring Session, the default cookie is typically `SESSION`, generated and resolved by `HttpSessionIdResolver` (defaulting to a cookie resolver).

Spring Session's cookie flow can be customized with `CookieSerializer`. Example renaming Spring Session's cookie to `JSESSIONID`:

```java
@Bean
DefaultCookieSerializer cookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("JSESSIONID");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");
    return serializer;
}
```

This example illustrates configuring a cookie serializer for Spring Session. In practice, enable `Secure` only when the application is accessed over HTTPS; if running behind a reverse proxy, configure forwarded headers and scheme reliably so the application accurately recognizes original HTTPS requests. `HttpOnly` prevents browser-side JavaScript from reading the cookie; `SameSite` must be chosen according to navigation flows and cross-site requirements.

Renaming the cookie to `JSESSIONID` does not turn the Spring Session repository into the container's session manager. The cookie name is just an HTTP field name. The ID lookup mechanism and session storage location are still determined by `HttpSessionIdResolver` and `SessionRepository`.

When container sessions and Spring Session coexist in one application, avoid letting both mechanisms use the same cookie name without a clear plan. If two components both write a `JSESSIONID` cookie, one response can overwrite the other's value or the next request can be decoded by the wrong repository. When migrating, plan a cutover, pick a single source of session truth, and define how old session IDs are handled.

## 6. Filter Must Run Before Session-Accessing Components

`SessionRepositoryFilter` must wrap the request before other filters or components call `getSession()`. If an authentication, logging, audit, or custom filter creates a session before the request passes through Spring Session, the Servlet container may create a native session. The request can then simultaneously carry a container-managed session and a Spring Session-managed session.

Consequences may include:

- Container issues `JSESSIONID` while Spring Session issues `SESSION`.
- A filter reads attributes from the container session, while controllers read attributes from the Spring Session session.
- Logout invalidates only one session, leaving the other active.
- Native sessions consume container memory even though the application intends to store all sessions in Redis or JDBC.

Spring Boot auto-registers the filter in the right order when using auto-configuration. If registering manually or customizing filter registration, ensure `springSessionRepositoryFilter` runs before every filter that accesses `HttpSession`. Also avoid calling `request.getSession()` in code running before the filter, such as a misordered custom listener or filter.

A diagnostic clue is seeing both `JSESSIONID` and `SESSION` cookies in logs or responses when the application only intends to use Spring Session. This is not always an error (an application could intentionally run two independent mechanisms), but you must check filter order and where sessions are created before drawing conclusions.

## 7. HttpSession API Is Preserved, but the Data Source Changes

Common operations such as `getAttribute`, `setAttribute`, `removeAttribute`, `getId`, `getCreationTime`, `getLastAccessedTime`, `setMaxInactiveInterval`, and `invalidate` remain part of the `HttpSession` API. Normal business code does not need to know whether the session is stored in the container or a repository.

Logout example:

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

With the default container, `invalidate()` invalidates the container-managed session. When the request is wrapped by Spring Session, this operation translates into invalidating the Spring Session session and deleting the corresponding data from the repository according to its implementation. The response also needs to clear the ID cookie through the resolver so the browser stops sending the old ID.

Do not merely delete the browser cookie while skipping server-side session revocation. If session data still exists and the ID was exposed, the session can still be reused by another client. Conversely, once the repository deletes the session, resending an old cookie cannot restore the revoked session data.

## 8. Session Lifetime and Expiration Mechanisms

With container-managed sessions, timeout is usually configured in the application or through container settings. With Spring Session, the inactivity interval is stored on the session and the repository enforces the expiration policy. Redis can use key TTL; JDBC stores expiration metadata and uses a cleanup mechanism for stale records.

Setting `maxInactiveInterval` via the Servlet API:

```java
HttpSession session = request.getSession();
session.setMaxInactiveInterval(30 * 60); // 30 minutes, in seconds
```

Or set the default timeout for Spring Session via Boot configuration matching your version:

```yaml
spring:
  session:
    timeout: 30m
```

Cookie max-age and session timeout are two separate values. A cookie may still reside in the browser after the session has expired in the repository; the next request sends the old ID, but Spring Session finds no valid session. Conversely, a cookie may expire before session data is physically purged. Authentication logic must rely on a valid session and server-side security state, not merely the presence of a cookie.

## 9. Migrating from Container Sessions to Spring Session

When adding Spring Session to an existing running application, do not assume sessions currently in container memory are automatically transferred to Redis or JDBC. Spring Session must find sessions in its repository. An ID previously issued by the container does not automatically have a matching record in the new repository.

A migration plan typically includes:

1. Choosing a cutover window and deciding whether to accept user re-login or build a session migration mechanism.
2. Choosing the cookie name for Spring Session. You can keep `JSESSIONID` to minimize client-side changes, provided two components do not manage that cookie simultaneously.
3. Configuring the shared repository and connectivity for all instances.
4. Ordering filters properly so every component uses the same session source.
5. Deploying configuration consistently and testing login, subsequent requests, logout, and cross-instance routing.
6. Monitoring session counts, repository read/write errors, session-not-found rates, and connection errors during cutover.

If active sessions must be preserved, design a controlled migration process covering ID mapping, attributes, timeouts, and data formats. You cannot simply change the cookie name and expect old container sessions to appear in Redis/JDBC.

## 10. Lifecycle Events and Listeners

When using the default session manager, applications can register Servlet listeners like `HttpSessionListener` to receive container-emitted creation and destruction events. Those are events from the container's session manager.

When Spring Session manages the data, session lifecycle is bound to the repository. Spring Session can emit application events such as `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent` depending on implementation and configuration. Applications can listen using Spring event listeners:

```java
@Component
class SessionLifecycleListener {

    @EventListener
    public void onCreated(SessionCreatedEvent event) {
        // Record new session; avoid logging raw session IDs.
    }

    @EventListener
    public void onExpired(SessionExpiredEvent event) {
        // Perform appropriate business handling when session expires.
    }
}
```

Receiving deletion or expiration events depends on the repository. For instance with Redis, detecting expired keys and notifying the application relies on keyspace notifications and message listeners; the Redis environment must permit the corresponding configuration. With JDBC, events can be tied to Spring Session's deletion path; scheduled cleanup of stale records should not be mistaken for a guaranteed exactly-once business callback for every session.

If the application needs compatibility with legacy Servlet listeners, Spring Session provides an adapter to translate certain Spring Session events into the `HttpSessionListener` API. Configure the adapter and verify the repository actually publishes the required events. Do not assume the container's `HttpSessionListener` automatically receives all events from a shared Redis store.

Lifecycle events fit auditing, metric updates, or secondary data cleanup. For critical business logic, listeners must be idempotent, logged, and resilient; never treat an expiration event as a transactional mechanism guaranteeing strictly once execution.

## 11. Multiple Instances and Concurrency

With local container sessions, two instances can hold two separate sessions for the same user if there is no clustering or replication. Sticky sessions may route requests back to the same instance most of the time, but when an instance dies, is replaced, or the load balancer reroutes, local data can become inaccessible.

With Spring Session and a shared repository, a request hitting instance A can create or update a session in Redis/JDBC; the next request hitting instance B uses the same session ID to read data from the repository. This forms the basis for horizontal scaling and reduces dependence on a single instance's memory.

```mermaid
flowchart LR
    C[Browser] --> LB[Load balancer]
    LB --> A[Instance A\nSessionRepositoryFilter]
    LB --> B[Instance B\nSessionRepositoryFilter]
    A <--> R[(Redis or JDBC\nshared repository)]
    B <--> R
```

A shared repository does not automatically solve all update conflicts. Two concurrent requests can read the same attribute value and write two new values; the outcome can be a lost update. Nor does the Servlet API make mutable objects stored in the session thread-safe. If multiple requests update the same data, design synchronization, atomic operations, or move high-contention business data to a store with appropriate transactions.

## 12. Testing to Confirm the Application Uses the Right Session

A passing controller test is not enough to prove sessions are stored in the right place. Test both the API and the storage backend.

**Testing with container sessions:** create a session, write an attribute, send the next request to the same container, and confirm the attribute is read back. If running multiple instances, test behavior when requests route to another instance and verify whether clustering/replication is configured.

**Testing with Spring Session:**

1. Send a request that creates a session and check the cookie issued by Spring Session.
2. Confirm data is written to the Redis or JDBC repository.
3. Send a follow-up request with the cookie and confirm attributes are restored.
4. Send a request to another instance and confirm it still reads the same session.
5. Call `invalidate()` and confirm the repository no longer holds a valid session while the response deletes the cookie.
6. Wait past TTL in a test environment and confirm the session expires.
7. Verify no filter creates a container session before `SessionRepositoryFilter`.

During migration, inspect `Set-Cookie` response headers, cookies sent in subsequent requests, filter logs, and data in the store. If both `JSESSIONID` and `SESSION` appear, identify which belongs to the container, which belongs to Spring Session, and which component created them.

## 13. When to Choose Each Model?

Container-managed sessions suit small applications, single-instance deployments, or environments with thoroughly operated and tested container clustering. This approach requires fewer infrastructure components, though sharing scope and resilience depend on the container.

Spring Session suits scenarios where you want to keep the `HttpSession` API while storing sessions in a shared store, deploying multiple independent instances, or managing sessions via Redis/JDBC. This model adds operational requirements for the data store, connectivity, serializers, TTL, cookies, and error monitoring.

During design, clearly answer three questions: which API controllers use, which component generates and resolves session IDs, and which store is the primary source of session data. If all three answers remain consistent across every instance, the application will avoid most bugs caused by mixing container sessions with Spring Session-managed sessions.
