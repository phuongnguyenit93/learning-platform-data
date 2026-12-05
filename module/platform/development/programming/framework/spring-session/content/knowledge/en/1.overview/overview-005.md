# Spring Session Solves Container-Independent Session Storage

A web application often needs to remember state across multiple HTTP requests: whether a user is logged in, which items are in a shopping cart, or where a multi-step workflow paused. Servlet provides `HttpSession` for this purpose. However, when an application runs across multiple instances behind a load balancer, sessions stored in each instance's memory become a bottleneck for scalability and availability.

Spring Session solves this problem by providing a session implementation that stores data in a shared store, such as Redis or a relational database. Application code continues working with familiar APIs like `HttpServletRequest.getSession()` and `HttpSession.setAttribute()`, while session data is managed outside the lifecycle of any specific application server.

Within the scope of this module, Spring Session is used to manage Spring application sessions independently of a single server using Spring Session and a shared data store like Redis or JDBC. The following sections clarify the Servlet structure, cookies, session timeouts, events, logout, concurrency testing, and operational considerations when running multiple instances.

## 1. HTTP Does Not Automatically Remember State Between Requests

HTTP is inherently a stateless protocol. Each request is processed independently; the server does not automatically know whether two consecutive requests came from the same browser. The browser can send a cookie or another identifier so the server can link requests together.

In a Servlet application, `HttpSession` provides a data area bound to a session. The application can create or retrieve the current session, then store attributes:

```java
HttpSession session = request.getSession();
session.setAttribute("userId", userId);
session.setAttribute("cartId", cartId);
```

On the next request, the browser sends a cookie containing the session ID. The server uses that ID to look up session data and restore context for the request. The cookie typically contains only an unpredictable identifier; user data, shopping cart, or workflow state is kept on the server side.

The Session ID must be treated like a bearer token credential: whoever holds a valid ID can be treated by the server as using the corresponding session. Therefore, the session ID must be protected like login credentials.

## 2. Why Do Container-Local Sessions Cause Difficulties?

Suppose a Spring MVC application is deployed as two instances `app-a` and `app-b`. A load balancer distributes requests to these instances.

1. The user logs in. The request is routed to `app-a`; the application creates session `S1` and stores login details in `app-a`'s memory.
2. The browser holds a cookie with session ID `S1`.
3. The next request is routed to `app-b`. This instance receives `S1` but has no matching record in its local memory.
4. The user may be treated as unauthenticated, or the application creates a new session lacking the previous data.

Similar failures occur when an instance restarts, is replaced during a deployment, or is removed from the cluster due to an error. Sessions existing only in that instance's memory are lost along with the instance.

```mermaid
flowchart LR
    B["Browser<br/>Cookie: SESSION=S1"] --> LB["Load balancer"]
    LB --> A["app-a<br/>Session S1 in RAM"]
    LB --> C["app-b<br/>No S1"]
    A -. "next request may go to B" .-> C
```

Session affinity (sticky sessions) can be configured so the load balancer tries to route a user back to the same instance. This reduces the chance of requests hitting the wrong server, but it does not solve cases where an instance fails or needs to be replaced. It also makes load distribution and cluster scaling dependent on routing state. Sticky sessions may still be used for operational reasons, but they should not be the sole mechanism protecting sessions.

The core issue is that session data is bound to a specific process while requests can be processed by any instance.

## 3. Spring Session Decouples the Session API from Storage

Spring Session provides an `HttpSession` implementation backed by a session store. In a Servlet application, the central component is `SessionRepositoryFilter`. This filter wraps the request and response so operations on `HttpSession` are forwarded to Spring Session's repository.

The main components play the following roles:

| Component | Role |
|---|---|
| `SessionRepository` | Creates, finds, saves, and deletes sessions in the data store |
| `SessionRepositoryFilter` | Delegates Servlet `HttpSession` operations to Spring Session |
| `HttpSessionIdResolver` | Reads the session ID from the request and writes the ID to the response |
| `CookieHttpSessionIdResolver` | Common mechanism for transmitting the session ID via cookie |
| Redis or JDBC repository | Stores session data shared across instances |

A request processing flow typically unfolds as follows:

1. The browser sends a cookie containing the session ID.
2. `SessionRepositoryFilter` extracts the ID via `HttpSessionIdResolver`.
3. The filter asks the repository to look up the corresponding session. If the session does not exist or has expired, the application processes the request as having no valid session; when needed, a new session can be created.
4. Application code continues using standard Servlet APIs, such as `getSession()`, `getAttribute()`, and `setAttribute()`.
5. According to the repository's save policy and response lifecycle, changes are written back to the session store. If an ID needs to be created or changed, the response sends the corresponding cookie back to the browser.

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant Filter as SessionRepositoryFilter
    participant Repo as SessionRepository
    participant App as Spring App
    participant Store as Redis / JDBC
    Browser->>Filter: Request + SESSION cookie
    Filter->>Repo: Find session by ID
    Repo->>Store: Read session data
    Store-->>Repo: Session or not found
    Repo-->>Filter: Session
    Filter->>App: Request with HttpSession
    App->>Filter: Read / update session attributes
    Filter->>Repo: Save changes per policy
    Repo->>Store: Write session data
    Filter-->>Browser: Response + cookie when needed
```

The key point is that business code does not need to call Redis manually or write SQL every time it reads a session attribute. Spring Session places the integration layer at the Servlet boundary, allowing multiple instances to share a uniform way of accessing sessions.

The filter must run before filters or components that need to read `HttpSession`, especially Spring Security. Spring Boot usually registers the filter automatically when Spring Session is configured appropriately. For manually configured Servlet applications, ensure proper filter ordering and register only one session management mechanism.

Spring Session for Servlet works with `HttpSession`. WebFlux applications use the `WebSession` model and its corresponding configuration; Servlet filter examples should not be applied verbatim to WebFlux.

## 4. Architecture with a Shared Session Store

When moving sessions to a shared store, application instances access a single repository together:

```mermaid
flowchart TB
    Browser["Browser<br/>Cookie: SESSION=S1"] --> LB["Load balancer"]
    LB --> A["Spring app A"]
    LB --> B["Spring app B"]
    A --> F1["SessionRepositoryFilter"]
    B --> F2["SessionRepositoryFilter"]
    F1 --> R[("Shared session store<br/>Redis or JDBC")]
    F2 --> R
```

Now, a request carrying `S1` can arrive at `app-a` or `app-b`. Both instances look up the same data store and can restore the same session, provided they share compatible repository, namespace, cookie, and serialization configurations.

| Aspect | Container-Local Session | Spring Session with Shared Store |
|---|---|---|
| Storage location | Single instance's memory | Shared Redis or database |
| Request switches instances | May lose session context | Can read back the same session |
| Instance restart | In-RAM sessions are lost | Sessions survive if the data store remains intact and unexpired |
| Scaling instance count | Requires affinity or dedicated replication | Instances can access the repository together |
| Operations | Fewer infrastructure components | Must operate, monitor, and protect the session store |

Spring Session does not automatically make the entire application stateless. It separates `HttpSession` storage from the application instance. Other state held in static variables, local memory, local caches, or per-machine files can still cause similar failures when requests switch instances.

## 5. Choosing Redis or JDBC

Spring Session supports several repository types. Two common choices are Redis and JDBC.

### Redis

Redis is typically suitable when sessions need frequent reads and updates with low latency. Redis supports key expiration, allowing session data to expire automatically via TTL. Spring Session Data Redis integrates with Spring Data Redis to manage session data and lifecycle.

Advantages:

- Fast reads and writes, well-suited for high-frequency request paths.
- Key-level TTL in Redis supports evicting expired sessions.
- Easy to share session data across multiple application instances.
- Redis can be operated separately for sessions, offloading traffic from the business database.

Considerations:

- Redis becomes a critical dependency in the path of requests requiring sessions.
- Memory capacity, eviction policies, connections, network security, and high availability must be managed.
- Serialization compatibility must be checked when deploying new application versions while users still hold existing sessions.

### JDBC

Spring Session JDBC stores sessions in relational tables, typically `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES`. This option is useful when the system already has a well-operated relational database and wants to minimize the number of infrastructure types to manage.

Advantages:

- Session data is stored in the system's familiar database.
- Existing database backups, permissions, monitoring, and operational workflows can be leveraged.
- No need to deploy Redis solely to store sessions.

Considerations:

- Session reads and writes increase load on the business database if sharing the same cluster.
- Requires initializing the schema, planning indexes, and cleaning up expired sessions.
- Under high request traffic, the database can become a bottleneck because every request accessing a session adds read or write operations.

| Criterion | Redis | JDBC |
|---|---|---|
| Access latency | Typically low | Depends on database and query load |
| TTL | Can use key TTL | Repository and cleanup job manage expiration |
| Infrastructure | Requires reliably operated Redis | Can use existing database |
| Primary load | Redis memory and network | Database connections, CPU, I/O, and storage |
| Best suited when | Sessions have high read/write traffic | System prefers existing relational infrastructure or moderate session load |

There is no single right choice for every system. Measure session counts, attribute sizes, access frequency, and expected load. Also evaluate requirements for when the data store is temporarily unavailable: is it acceptable for users to log in again, or is another fallback strategy needed?

## 6. Configuring Spring Session in Spring Boot

The following example illustrates Redis configuration for a Spring Boot Servlet application. Spring Boot and Spring Session versions must be managed through compatible project dependency management.

Add the Spring Session Data Redis and Spring Data Redis dependencies:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-redis</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.session</groupId>
        <artifactId>spring-session-data-redis</artifactId>
    </dependency>
</dependencies>
```

Declare the Redis connection and session policy in `application.yml`:

```yaml
spring:
  data:
    redis:
      host: ${REDIS_HOST:localhost}
      port: ${REDIS_PORT:6379}
      password: ${REDIS_PASSWORD:}
  session:
    store-type: redis
    timeout: 30m
    redis:
      namespace: orders:session
```

In Spring Boot with auto-configuration support for Spring Session, appropriate dependencies and connection settings let Boot create the repository and register the filter. If the application does not use auto-configuration, you can enable Redis configuration with `@EnableRedisHttpSession` and supply a `RedisConnectionFactory`:

```java
@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
public class HttpSessionConfiguration {
}
```

Choose one configuration path consistent with how the application initializes. Avoid combining auto-configuration with duplicate manual configuration, as that can create unexpected beans or filters.

For JDBC, add the `spring-session-jdbc` dependency, configure a `DataSource`, and select the store:

```yaml
spring:
  session:
    store-type: jdbc
    timeout: 30m
    jdbc:
      initialize-schema: always
```

`initialize-schema: always` is convenient for development and testing environments. In production, manage the schema using a migration tool such as Flyway or Liquibase, after verifying the schema script matching the Spring Session version in use. The database must have the Spring Session tables and appropriate read, write, and delete permissions.

### Cookie Configuration

The Session ID is typically transmitted via cookie. The cookie needs security attributes tailored to the deployment:

```java
@Bean
public CookieSerializer cookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("SESSION");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");
    return serializer;
}
```

`HttpOnly` prevents browser-side JavaScript from reading the cookie directly; `Secure` instructs the browser to send the cookie only over HTTPS; `SameSite` helps control cookie transmission in cross-site contexts and helps mitigate CSRF risks. If the application requires cross-site flows, such as certain centralized or embedded login models, design `SameSite=None` alongside `Secure` and appropriate CSRF defenses.

In HTTP-only local development environments, `Secure` cookies might not be sent by the browser. Cookie configuration must match the actual environment. Also consider `Domain`, `Path`, cookie lifetime, and cookie name when multiple applications run on the same domain.

## 7. Session ID, Session Timeout, and Session Lifecycle

There are two parts of a session to distinguish:

- **Browser-side Session ID:** the identifier sent via cookie. The cookie may be a browser session cookie or have its own expiration.
- **Server-side session data:** attributes stored in the repository. This data has a lifetime governed by the session timeout.

These two lifetimes are not necessarily identical. Closing the browser may remove a session cookie, yet the record in Redis or JDBC may persist until TTL or a cleanup task removes it. Conversely, if the server-side session has expired, a cookie remaining in the browser cannot revive the session.

`maxInactiveInterval` is the maximum inactivity period of a session. When the user continues accessing the application, the last accessed time and expiration deadline are updated according to the repository's save policy. With a 30-minute timeout configuration, a session inactive beyond that window will expire according to the store's mechanism.

Common lifecycle operations:

```java
HttpSession session = request.getSession();

// Store a small attribute.
session.setAttribute("userId", userId);

// Read an attribute.
String currentUserId = (String) session.getAttribute("userId");

// Invalidate the current session.
session.invalidate();
```

Do not blindly create a new session for every request that does not need state. In Servlet, `getSession()` creates a session if none exists; `getSession(false)` only retrieves the current session and returns `null` if none exists. Making the right choice avoids creating unnecessary sessions.

On logout, the application must invalidate the server-side session and remove the session cookie from the browser. When using Spring Security, let the configured logout flow handle session invalidation and cookie deletion properly. Deleting only the browser-side cookie without invalidating the server-side session can leave a usable session if the session ID was leaked.

When authenticating a user, protect against session fixation by changing the session ID after successful login. Spring Security provides session fixation protection; inspect the active security configuration and avoid writing custom logic that preserves the old ID across the authentication boundary.

## 8. Session Events and Lifecycle Tasks

Spring Session can publish session-related events, for example:

- `SessionCreatedEvent`: a new session is created.
- `SessionDeletedEvent`: a session is deleted or invalidated.
- `SessionExpiredEvent`: a session expires.

Applications can listen to events with `@EventListener`:

```java
@Component
public class SessionLifecycleListener {

    @EventListener
    public void onSessionExpired(SessionExpiredEvent event) {
        // Perform processing appropriate to business logic.
    }

    @EventListener
    public void onSessionDeleted(SessionDeletedEvent event) {
        // Record or release related resources if needed.
    }
}
```

Event detection capabilities depend on the repository and store configuration. With Redis, expiration events typically rely on keyspace notifications; Redis and Spring Session must be configured properly for the application to receive notifications. With JDBC, expiration detection is tied to how the repository checks and cleans up records. Do not assume all store types emit events with the same timing or reliability.

Listeners should execute quickly, be idempotent, and not serve as the sole audit source. Expiration notifications from the data store can arrive late or fail to be delivered in some operational scenarios. If business rules require an auditable history of logins, logouts, or permission revocations, record business events in a dedicated audit system.

## 9. Considerations with Multiple Instances and Concurrent Requests

Using a shared repository solves reading sessions from multiple instances, but it does not mean every operation on the same session is serialized like a business transaction.

For example, two concurrent requests both read the `cart` attribute, and each adds an item to its own loaded copy of the data. If both write that attribute back, one update can overwrite the other, depending on how the repository saves changes and when the requests finish. Save or flush mode configuration can affect performance and write timing, but it is not a distributed locking mechanism for business logic.

To reduce risk:

- Store only small data needed for user context, such as user ID, cart ID, or UI preferences.
- Avoid storing JPA entities still attached to a persistence context, large objects, or business data requiring strong consistency.
- For balances, inventory counts, counters, or carts with concurrent updates, use a business repository and appropriate transactions, optimistic locking, or atomic operations.
- If you must update a complex session attribute from multiple requests, define a clear conflict-handling policy and test it against a real repository.

Every instance in the same cluster must point to the same session store and the same application namespace, while sharing compatible cookie configurations. During rolling updates, preserve the ability to read session data written by the previous version. That is why simple, stable DTOs are preferred over serialization tied to volatile class structures.

Namespaces should be separated by application and environment, for example `orders:dev:session` and `orders:prod:session`. If multiple applications share a Redis or database without separating namespaces, they may collide on data or accidentally read each other's sessions.

## 10. Operational Failures to Anticipate

The session store sits on the request processing path, so store failures can directly impact features that require sessions.

**Redis or database unreachable:** requests needing to read or write sessions may fail, experience higher latency, or fail to complete. Configure sensible connection pools, timeouts, and health checks; monitor connection errors and latency. Retries must be bounded to avoid worsening an overload incident. Do not silently treat every session store failure as an unauthenticated user, as doing so can mask infrastructure failures and create unpredictable security behavior.

**Sessions disappearing prematurely:** Redis can evict keys due to memory pressure or eviction policies; misconfigured TTL can also log users out early. Plan capacity, monitor memory usage, and choose an eviction policy appropriate for session data.

**Sessions surviving longer than expected:** verify the timeout configured in Spring Session, the TTL in Redis, or the JDBC cleanup mechanism. A surviving cookie does not prove the server-side session is still valid.

**Data compatibility errors after deployment:** if a new version cannot deserialize an attribute written by an older version, logged-in users may hit errors when the next request reads their session. Keep session data simple, plan compatibility during deployment, and change serializers only through a tested process.

**Cookies not being sent:** check HTTPS and `Secure`, `SameSite`, `Domain`, `Path`, cookie name, as well as the browser's actual domain. When multiple instances run behind a proxy, configuration for recognizing HTTPS from the proxy must also be accurate.

## 11. Testing What Spring Session Needs to Guarantee

Testing controller logic with `MockHttpSession` is useful, but it does not prove that data was persisted to Redis or JDBC. For integration testing, run a real repository or an environment equivalent to production.

An important scenario is testing session sharing between two instances:

1. Start two application contexts or two application instances pointing to the same test Redis/database.
2. Send a request to instance A to create a session and store a test attribute.
3. Extract the session cookie from A's response.
4. Send a request to instance B with that cookie.
5. Verify B reads the attribute saved from A.
6. Send a logout or invalidate request through one instance, then verify that requests to the other instance can no longer continue using the old session.

Additional cases to include:

- Session expiration after a short timeout in the test environment.
- Invalid, missing, or nonexistent-ID cookies.
- Two concurrent requests updating the same attribute.
- Redis or database temporarily losing connectivity.
- Old sessions still being readable during a rolling update between two application versions.
- Creation, deletion, and expiration events detected according to the store configuration.

When testing concurrency, verify the business outcome after all requests finish, rather than merely asserting that each request returned HTTP 200. A successful request does not prove concurrent updates were merged correctly.

## 12. When Should You Use Spring Session?

Spring Session is suitable when a Servlet application needs to retain `HttpSession` while running across multiple instances, needs to replace instances without losing all sessions, or wants to manage session lifecycles in a centralized data store. It is also useful when you want to preserve the existing Servlet API while changing where sessions are stored.

Before going to production, verify the following points:

- All instances use the same repository and appropriate namespace.
- Timeouts and cookies are explicitly configured per environment.
- Session cookies are protected with HTTPS, `HttpOnly`, and appropriate `SameSite`.
- Logout invalidates the server-side session.
- Session data is small, easily serializable, and compatible across application versions.
- Redis/database has appropriate capacity, connections, monitoring, backups, or high-availability plans.
- Concurrent requests, expiration, store failures, and cross-instance request routing have been tested.

Spring Session makes `HttpSession` shareable across application servers by moving session data into a shared repository. As a result, a load balancer can distribute requests across multiple instances while sessions are still looked up by the same ID. Ultimate reliability still depends on cookie configuration, lifecycle policies, Redis/JDBC availability, and how the application handles concurrent updates.
