# Cookies Containing the Session Identifier and Server-Side Session Data

In a Servlet application using Spring Session, the browser typically holds only a **session identifier (session ID)** in a cookie. The session's data, such as shopping cart details or login state, is stored on the server side in a data store like Redis or JDBC. Each request brings the cookie to the server; Spring Session uses that identifier to look up the session and exposes it to the application through the familiar `HttpSession` API.

This is the core mechanism that enables multiple instances of the same application to serve one user: the instances read from and write to a shared session store together. The browser does not need to know which instance the session resides on.

## 1. Distinguishing Between a Cookie and Session Data

A cookie is a small piece of data stored by the browser and sent back according to rules for domain, path, expiration, HTTPS, and SameSite. In the common Spring Session model, the cookie contains an opaque identifier value, for example:

```http
Set-Cookie: APPSESSION=7f3a...; Path=/; HttpOnly; Secure; SameSite=Lax
```

The value `7f3a...` is an illustrative example, not user data. The browser sends back the name and value pair in the request header:

```http
Cookie: APPSESSION=7f3a...
```

Attributes such as `Path`, `HttpOnly`, `Secure`, and `SameSite` are directives the browser receives from `Set-Cookie`; the browser does not send those attributes back in the `Cookie` header.

On the server side, data associated with this identifier is stored. For example, a session may contain:

| Component | Example | Storage Location |
|---|---|---|
| Session identifier | `7f3a...` | Browser cookie and server-side lookup key |
| Session attributes | `cartId`, `locale`, part of authentication state | Redis or JDBC database |
| Last accessed time | Timestamp of the most recent request using the session | Server-side session metadata |
| Max inactive interval | 30 minutes | Server-side configuration and metadata/TTL |

A cookie is not the place to store a shopping cart, user profile, or the entire `HttpSession` object. Because of this separation, full session data does not have to be sent back and forth on every request, and the application can revoke a session by deleting or invalidating the server-side record.

The session identifier must be treated as a bearer credential: anyone holding a valid identifier may be recognized by the server as the same session. Therefore, the identifier must be unpredictable, should not be written into logs or URLs, and must be protected with HTTPS along with appropriate cookie attributes.

## 2. Lifecycle of a Request with a Session

Spring Session integrates with Servlet applications via `SessionRepositoryFilter`. This filter replaces the Servlet container's default session access mechanism with an `HttpSession` managed by `SessionRepository`. In Spring Boot, the filter and repository can be auto-configured when the appropriate dependencies are present; manually configured applications can enable the corresponding Spring Session configuration.

Basic processing flow:

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as SessionRepositoryFilter
    participant A as Servlet App
    participant R as SessionRepository
    participant S as Redis or JDBC
    B->>F: Request with Cookie: APPSESSION=id
    F->>R: Find session by id
    R->>S: Read session data
    S-->>R: Session record and attributes
    R-->>F: Restored session
    F->>A: Provide HttpSession to request
    A->>A: Read or update session attributes
    A-->>F: Finish request processing
    F->>R: Save changes and update expiration
    R->>S: Write session data
    F-->>B: Response; may set or update cookie
```

A new request without a cookie typically does not need to create a session right away. A session is created only when requested by the application or a component such as Spring Security, for example by calling `request.getSession()` or `request.getSession(true)`. When you need to check for a session without creating a new one, use `request.getSession(false)`.

Servlet example:

```java
@PostMapping("/cart/session")
public void rememberCart(HttpServletRequest request,
                         @RequestParam String cartId) {
    HttpSession session = request.getSession(true);
    session.setAttribute("cartId", cartId);
}

@GetMapping("/cart/session")
public String currentCart(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session == null) {
        return "no-session";
    }

    Object cartId = session.getAttribute("cartId");
    return cartId == null ? "no-cart" : cartId.toString();
}
```

The application continues using `HttpSession` and methods such as `setAttribute`, `getAttribute`, `removeAttribute`, or `invalidate`. Spring Session handles mapping that session to the repository. Do not manually read cookies and query Redis directly in every controller; doing so bypasses the framework's standardized session resolution, change saving, and invalidation mechanisms.

## 3. Configuring Spring Session with a Shared Data Store

### Redis

With Gradle and Spring Boot dependency management, an application can declare the following dependencies:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.session:spring-session-data-redis")
}
```

Spring Boot can automatically configure the Redis repository for Spring Session depending on the version and classpath conditions. With explicit Servlet configuration, you can enable the Redis repository as follows:

```java
@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
public class SessionConfiguration {
}
```

This example sets the default maximum inactive interval to 1,800 seconds, or 30 minutes. The application also needs a valid `RedisConnectionFactory`; in Spring Boot, this factory is typically created from the application's Redis connection configuration.

Redis is well-suited when fast session access and state sharing across multiple instances are needed. You must configure connectivity, authentication, TLS if required by infrastructure, connection pool limits, memory policies, and failover/redundancy for Redis. Session data should stay compact. If storing Java objects, the serializer must be compatible across instances and deployments; changing classes or application versions can prevent old data from deserializing. Prefer storing small values with stable structures and avoid placing large objects or complex reference cycles in the session.

### JDBC

If you want to store sessions in a relational database, use the Spring Session JDBC module with a `DataSource`:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.springframework.session:spring-session-jdbc")
}
```

In manual configuration, enable the JDBC repository:

```java
@Configuration
@EnableJdbcHttpSession(maxInactiveIntervalInSeconds = 1800)
public class SessionConfiguration {
}
```

Spring Session JDBC uses tables to store sessions and session attributes, typically named `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES` in the default schema. You must apply the schema corresponding to your database management system; in production, schema changes should be managed by your project's migration tool. Monitor indexes, table size, and expired session cleanup.

Enable only one repository configuration approach suited to how your application is structured. When Spring Boot already auto-configures Spring Session, do not add duplicate manual configuration without clear intent. All instances of the same application must share the same data store and compatible configurations.

## 4. Configuring the Session ID Cookie

Spring Session provides `CookieHttpSessionIdResolver` and `DefaultCookieSerializer` to convert the session identifier into a cookie. The default cookie is usually named `SESSION`; an application can rename it and configure cookie attributes using a `CookieSerializer` bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
public class SessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("APPSESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
```

Attributes should be chosen based on how the application is accessed:

| Attribute | Effect | Configuration Notes |
|---|---|---|
| `Name` | Name of the cookie holding the session ID | A custom name can be used to avoid collisions with cookies from other apps |
| `Path` | Restricts the URL path for which the browser sends the cookie | `/` is appropriate when the entire application shares the session |
| `Domain` | Restricts the host or domain receiving the cookie | Set only when sharing across subdomains is truly needed; avoid overly broad domain scope |
| `HttpOnly` | Prevents browser-side JavaScript from reading the cookie via APIs like `document.cookie` | Should be enabled to reduce the risk of scripts stealing the session ID |
| `Secure` | Sends the cookie only over HTTPS connections | Enable in production; if enabled while accessing over HTTP, the browser will not send the cookie |
| `SameSite` | Controls sending cookies in same-site or cross-site request contexts | `Lax` is usually appropriate for standard web apps; `Strict` is tighter; `None` is used for certain cross-site flows and must be paired with `Secure` in modern browsers |

Do not pick `SameSite=None` just to work around a login error without understanding the request flow. If frontend and backend are on different sites, consider SameSite, HTTPS, CORS, `allowCredentials`, and browser credential policies together.

If the application runs behind a reverse proxy or load balancer that terminates TLS, configure the proxy and forwarded headers mechanism so the application accurately recognizes that the original request is HTTPS. If the application mistakenly thinks a request is HTTP, generating `Secure` cookies or redirect URLs may behave unexpectedly.

## 5. Cookie Lifetime and Session Lifetime Are Two Different Things

There are two clocks to distinguish:

1. **Browser cookie lifetime** is controlled by `Max-Age` or `Expires`. If no expiration is set, the cookie is typically a browser session cookie and may be removed when the browser session ends.
2. **Server-side session lifetime** is controlled by Spring Session's `maxInactiveInterval` or corresponding configuration. When the session goes unused for this duration, the repository can expire and evict the session data.

For example, `@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)` sets the server-side session inactivity timeout to 30 minutes. A valid request using the session can update the last accessed timestamp and refresh the TTL according to the repository. If the browser cookie still exists but the server-side session has expired, the next request cannot restore the old session; the application typically treats it as having no session and may create a new one when needed.

Conversely, when the browser deletes a session cookie, session data in Redis or JDBC is not necessarily deleted at that exact moment. The record will be cleaned up according to TTL or the repository's cleanup mechanism. Therefore, do not rely on closing a tab or browser as a guaranteed logout mechanism.

If you want the cookie to persist after closing the browser, you can configure cookie max age, but that value must be weighed against the server-side session lifetime. A non-expired cookie does not mean the session data still exists. Also avoid keeping cookies alive longer than necessary because a cookie holding a session ID could be leaked or reused on another device.

## 6. Why This Model Works Across Multiple Instances

Suppose a load balancer distributes requests in rotation to two instances:

```mermaid
flowchart TD
    B[Browser<br/>Cookie: APPSESSION=id] --> LB[Load balancer]
    LB --> A[Instance A]
    LB --> C[Instance B]
    A --> R[(Shared session store<br/>Redis or JDBC)]
    C --> R
```

Instance A receives the session ID, reads the session from the shared store, and saves changes back to it. The next request may hit instance B; B receives the same cookie, reads the same session record, and continues processing. Session data does not depend on instance A's heap memory, so it is not lost simply because the load balancer routes a request to B or instance A restarts.

For this flow to operate reliably, all instances must align on:

- The same session store, same database/schema, or same Redis deployment.
- The same cookie name, path, domain, and attributes affecting how the browser sends the cookie.
- The same repository configuration, namespace, and serializer.
- Classes used to deserialize session attributes must be compatible across instance versions running concurrently.
- System clocks and timeout configurations must be managed consistently.

Sticky sessions at the load balancer can be used as a separate optimization, but they do not replace a shared session store. If each instance stores sessions in local memory, routing a request to another instance can still make the user appear logged out.

## 7. Login, Rotating the Session ID, and Logout

A Session ID is the key to accessing a session. If an attacker obtains a valid cookie, they can attempt to use that session. Therefore:

- Transmit cookies only over HTTPS in production and enable `Secure`.
- Enable `HttpOnly`; choose `SameSite` appropriate to the authentication flow.
- Never include the session ID in query strings, logs, analytics, or error messages.
- After authenticating a user, session fixation protection is required: rotate the session ID so an ID known prior to login does not continue to represent the authenticated session. Spring Security provides session fixation protection in the authentication flow; do not disable it without solid justification and testing.
- On logout, invalidate the server-side session. With the Servlet API, the basic operation is `session.invalidate()`; when using Spring Security, go through the configured logout flow to clear `SecurityContext` and execute logout handlers.

When using a custom cookie, verify that the logout response causes the browser to delete the exact cookie with the matching name, path, and domain. If you only delete the cookie in the browser without invalidating the server-side record, a stolen copy of the cookie can still access the session until it expires. Conversely, if you only delete the record while the cookie remains in the browser, the next request will carry an ID that is no longer valid; the server must handle this case normally.

## 8. Session Lifecycle Events

Spring Session provides events such as `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent`. Applications can listen to them to update auxiliary state, record metrics, or reclaim related resources:

```java
@Component
public class SessionLifecycleListener {

    @EventListener
    public void onSessionCreated(SessionCreatedEvent event) {
        // Record the number of created sessions; do not log the session ID in public logs.
    }

    @EventListener
    public void onSessionExpired(SessionExpiredEvent event) {
        // Clean up auxiliary resources bound to the session if required by business logic.
    }
}
```

Whether and when events are fired depends on the repository. With Redis, expiration detection relies on Redis keyspace/expiration notifications and corresponding configuration. With JDBC, detecting and removing expired sessions is tied to Spring Session's cleanup mechanism. Do not treat an event listener as the sole audit ledger or assume every event is always processed exactly once. Handlers should be idempotent, tolerate retries, and not make primary requests depend on long-running auxiliary tasks.

## 9. Testing Cookies and Session Sharing

A test that merely calls a controller and verifies that `HttpSession` holds an attribute is not enough to prove that cookie configuration and the session store work properly. You should test layer by layer:

1. **Test session creation response:** send a request that creates a session and verify the response includes `Set-Cookie` with the expected cookie name and security attributes.
2. **Test session restoration:** send a follow-up request with the received cookie and verify the application reads back the stored attribute.
3. **Test saving session across requests:** update an attribute in the first request, read it in the subsequent request, and confirm the change was persisted.
4. **Test expiration:** configure a short TTL in the test environment, wait for the session to expire using an appropriate synchronization mechanism, and confirm the old session is no longer restored.
5. **Test logout:** log out, then resend the old cookie and confirm the session has been invalidated.
6. **Test multiple instances:** run two applications or two application contexts connected to the same Redis/database; create a session through instance A, then use that same cookie to call instance B. B must be able to read the stored data.
7. **Test concurrency:** send multiple concurrent requests using the same session to detect overwritten updates or inconsistent business state.

For example, with MockMvc you can extract the cookie from the first response and send it back in the next request:

```java
MvcResult created = mockMvc.perform(post("/cart/session")
        .param("cartId", "cart-123"))
    .andReturn();

Cookie sessionCookie = created.getResponse().getCookie("APPSESSION");

mockMvc.perform(get("/cart/session").cookie(sessionCookie))
    .andExpect(status().isOk())
    .andExpect(content().string("cart-123"));
```

This test is useful for verifying the HTTP flow and cookies in a test configuration. To prove that data truly resides in the shared store, you need an integration test using a real Redis or database for testing, sending requests across two instances sharing a repository. An in-memory `MockHttpSession` does not prove session restoration across instances.

With concurrent requests, note that two requests can read the same state and both update it. For example, two requests both read a cart count of 2, each increments it to 3, and both write it back; the result may fail to reflect both increments. Spring Session stores sessions, but it does not turn every read-modify-write operation on attributes into an atomic business transaction. For data requiring exact updates, use atomic operations or transactions at the business persistence layer, appropriate locking, or version-controlled updates. Avoid mutating a large mutable object in the session from multiple concurrent requests.

## 10. Troubleshooting Common Errors

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Every request creates a new session | Cookie not sent, wrong name/path/domain, `Secure` cookie accessed over HTTP, or SameSite blocking the request | Inspect `Set-Cookie` and `Cookie` in the Network tab; verify HTTPS and cookie attributes |
| Cookie is sent but the application fails to restore the session | ID no longer in repository, instances use different namespaces or data stores, incompatible serializer | Check repository, namespace, TTL, connection logs, and deserialization errors |
| Login succeeds on instance A but fails on B | Session is only in local memory, or A and B do not share the same Redis/database | Verify connection configuration and run a two-instance test |
| Users are logged out too early | Server-side TTL too short, cookie deleted, request omits cookie, or proxy config misidentifies HTTPS | Compare cookie lifetime with `maxInactiveInterval`; inspect actual requests and proxy headers |
| Login state remains after logout | Session was not invalidated, logout handler did not run, or old cookie was not cleared with matching path/domain | Inspect session record, logout flow, and cookie-clearing response |
| Redis expiration events are not received | Redis keyspace notifications or Spring Session listener is not configured properly | Check Redis configuration and documentation for your Spring Session version |
| JDBC reports table errors or slow queries | Schema not applied, wrong schema for the DBMS, missing indexes, or cleanup table grown too large | Verify migrations, schema, indexes, and number of expired sessions |
| Deserialization errors after deploying a new version | Instances or remaining sessions use incompatible classes/serialized forms | Keep session data types stable; plan migrations or expire old sessions when needed |

When investigating, never copy real session ID values into tickets or logs. You can record the cookie name, whether a cookie was present or absent, timestamps, the handling instance, and a request correlation ID for safe cross-referencing.

## 11. Operational Principles to Maintain

- Treat the session ID as a credential: protect it with HTTPS, `HttpOnly`, `Secure`, and appropriate `SameSite`.
- Store only essential data in the session; important business data should remain in the business data store with its own transactions and consistency rules.
- Set server-side TTL based on security and UX requirements; do not confuse that TTL with cookie lifetime.
- Use a single shared repository across all instances and deploy uniform cookie/serializer configurations.
- Monitor session count, payload sizes, read/write error rates, Redis/JDBC connections, query latency, and uncleaned expired sessions.
- Design the application to handle missing or expired sessions: require re-authentication or create a new session according to business logic.
- Test logout, session fixation, TTL, concurrent requests, and routing requests across instances before promoting configurations to production.

When reading a request carrying the `APPSESSION` cookie, understand that the cookie is the key to look up the session. The session contents are restored by Spring Session from Redis or JDBC, exposed to the application via `HttpSession`, and saved back when the request completes. This separation allows session state to exist independently of any single application instance's lifecycle and lets multiple servers serve the same user together.
