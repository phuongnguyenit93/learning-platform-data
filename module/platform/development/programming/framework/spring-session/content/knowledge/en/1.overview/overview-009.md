# Roadmap from a Local Session to Multi-Node Session Management

A Spring MVC application often uses `HttpSession` to maintain state across multiple HTTP requests: whether a user is logged in, an active workflow ID, temporary preferences, or small UI data. When the application runs on only a single server, sessions are usually stored in the servlet container's memory, and that approach is fairly straightforward. When deploying multiple instances behind a load balancer, local sessions become an architectural problem: the next request may land on a different instance that knows nothing about the previous session.

Spring Session solves this problem by replacing where `HttpSession` is stored with a shared session store. Instances continue working with the familiar Servlet API, while session data is read and written via Redis or JDBC. This lesson moves from a single-instance model to a multi-instance architecture, then covers choosing a storage backend, configuring cookies and lifetimes, handling events and logout, testing consistency, and preparing for operations.

After this lesson, you will be able to explain why local sessions encounter issues when scaling horizontally, describe Spring Session's role, choose Redis or JDBC based on system characteristics, and plan a migration without changing how controllers use `HttpSession`.

## 1. Where Do Sessions Begin?

HTTP does not automatically remember previous requests. Each request is an independent message; the server needs a way to recognize requests belonging to the same working session. In a Servlet application, `HttpSession` provides the interface to create, read, update, and invalidate session state.

On the first visit, the server creates a session and sends a cookie containing a session identifier back to the browser. With default servlet containers, the cookie is commonly named `JSESSIONID`. The browser sends back the cookie in subsequent requests. The cookie carries only the identifier; data such as login state or session attributes lives on the server side.

For example, a controller can store the current step of a wizard:

```java
@GetMapping("/wizard/next")
public Map<String, Object> nextStep(HttpSession session) {
    Integer current = (Integer) session.getAttribute("wizardStep");
    int next = current == null ? 1 : current + 1;

    session.setAttribute("wizardStep", next);
    return Map.of("step", next);
}
```

This snippet merely illustrates the API. In a real application, do not use sessions to store critical business data, large shopping carts, or data requiring durable transactions. Sessions are suited for short-lived state tied to a browser and an interactive flow. Business data that must persist independently of a session should be stored in a database or dedicated system.

## 2. Why Is a Local Session Insufficient with Multiple Instances?

Suppose an application runs on one instance A. A's servlet container keeps sessions in that process's memory. When the load balancer routes the next request to instance B, B receives the cookie containing the session ID but has no corresponding data in memory. The user may be treated as logged out or lose their in-progress workflow state.

There are three common deployment stages:

| Model | How Sessions Are Handled | Key Limitations |
| --- | --- | --- |
| Single instance | Container stores sessions in the instance's memory | Restarts or process loss lose sessions; hard to scale horizontally |
| Multiple instances with sticky sessions | Load balancer attempts to route a browser to the same instance | Depends on load balancer config; failing instances still lose sessions; load can skew unevenly |
| Multiple instances with a shared session store | All instances read and write sessions via Redis or JDBC | Requires operating the shared store, managing latency, availability, and session payloads |

Sticky sessions can be a useful transitional step because they require no immediate application changes. However, they only keep requests on the same instance under normal conditions; they do not automatically replicate sessions to other instances. If an instance is replaced during deployment, scale-in, or an outage, users can still lose their sessions. Therefore, sticky sessions cannot replace a shared session store when fault tolerance and reliable horizontal scaling are required.

## 3. Architecture When Introducing Spring Session

Spring Session replaces the default session storage layer with a `SessionRepository`. `SessionRepositoryFilter` integrates with the Servlet API so application code continues calling `request.getSession()` or receiving `HttpSession` in controllers. The filter locates the session via cookie, loads data from the repository, and saves changes back to the repository according to the configured policy.

```mermaid
flowchart LR
    B[Browser] <-->|Cookie containing session ID| LB[Load balancer]
    LB --> A[Spring instance A]
    LB --> C[Spring instance B]
    A <--> F[Spring Session filter]
    C <--> G[Spring Session filter]
    F <--> R[(Shared SessionRepository)]
    G <--> R
    R --- D[(Redis or JDBC)]
```

The request flow can be understood in the following steps:

1. The browser sends the session ID cookie with the request.
2. The Spring Session filter reads the ID and asks the repository to load the session. If no valid session exists yet, the application can create a new session when needed.
3. Controllers and Spring Security use the session API as usual.
4. When the request completes, Spring Session persists changes according to the configured `flush-mode` and `save-mode`.
5. If a new session was created or the cookie needs updating, the response sends the corresponding cookie back to the browser.

Because all instances use the same repository and the same namespace configuration, subsequent requests can be handled by any instance. The Session ID helps look up the exact data; the shared repository supplies that data to each instance. This mechanism does not mean all state in application memory is shared: instance fields, local caches, and singleton beans remain separate per process.

## 4. Choosing a Session Store: Redis or JDBC?

Spring Session provides repositories for several types of data stores. Two popular options are Redis and JDBC.

| Criterion | Redis | JDBC |
| --- | --- | --- |
| Characteristics | In-memory data store, fast access, supports TTL | Sessions reside in relational database tables |
| Best suited when | High session traffic, low-latency access needed, system already operates Redis | Want to use existing SQL infrastructure, moderate traffic, or centralized RDBMS data governance requirements |
| Operational tasks | Memory capacity, replication/failover, eviction, connections, and keyspace notifications | Table size, indexes, connection pooling, expired session cleanup queries, and database load |
| Risks to account for | Sessions can be lost if persistence/failover config falls short; misconfigured eviction policy can drop active sessions | Sessions add read/write load and contend for resources with business transactions |

There is no one-size-fits-all choice. Redis typically suits sessions with high access frequency and short lifespans. JDBC can simplify operations when an organization already has a well-administered relational database and session traffic is not excessive. Measure traffic, latency, availability requirements, and operational cost before choosing.

### 4.1. Configuring Redis with Spring Boot

With Gradle, a Spring MVC application using Redis sessions typically needs the following dependencies. To let Spring Boot manage versions, use the dependency management/BOM of your project's Spring Boot version.

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.session:spring-session-data-redis")
}
```

Example `application.yml` configuration for a development environment:

```yaml
spring:
  data:
    redis:
      host: localhost
      port: 6379
  session:
    timeout: 30m
    redis:
      namespace: demo:spring-session
      flush-mode: on-save
      save-mode: on-set-attribute
```

Once dependencies and Redis connectivity are configured, Spring Boot can auto-configure the appropriate repository. With Spring Boot auto-configuration, there is no need to add `@EnableRedisHttpSession` again. If the application does not use auto-configuration and you want manual configuration, you can declare `@EnableRedisHttpSession` alongside a `RedisConnectionFactory`; choose only one configuration style to avoid duplicate repository/filter registration.

`namespace` creates a dedicated prefix for session keys, helping separate applications or environments sharing Redis. Do not let independent applications accidentally share a namespace. `flush-mode` decides when changes are written to the store; `on-save` usually batches writes until the end of the request. `save-mode` determines when session attributes are saved; `on-set-attribute` focuses on attributes set through the session API. Choose a mode matching how the application modifies objects inside the session.

For example, if you store a mutable object and directly mutate a field on that object without calling `session.setAttribute` again, the repository might not detect that the attribute changed, depending on the save mode and integration. A clearer approach is creating a new value and calling `setAttribute` after updating, or choosing an appropriate save mode and testing real behavior.

### 4.2. Configuring JDBC

With JDBC, add Spring Session JDBC, Spring JDBC, and your database driver:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.springframework.session:spring-session-jdbc")
    runtimeOnly("org.postgresql:postgresql")
}
```

Example configuration:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/app
    username: app_user
    password: ${DB_PASSWORD}
  session:
    timeout: 30m
    jdbc:
      initialize-schema: always
```

Spring Session JDBC uses session and session attribute tables, commonly named `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES`. `initialize-schema: always` is handy for development or testing environments. In production, manage the schema with your project's migration tool, verify the schema matching your Spring Session version, and disable automatic schema initialization on startup.

JDBC enables session sharing via the database, though each request can generate extra read/write operations. Monitor the connection pool, query latency, and table growth rate. Expired session cleanup must also be checked so tables do not grow unboundedly.

## 5. Cookies, Expiration, and Session Lifecycle

The Session ID is sensitive information: anyone obtaining a valid ID could attempt to use the user's session. Cookies should be configured with `HttpOnly`, `Secure` when running over HTTPS, and `SameSite` suited to the application's navigation flows. Never write full session IDs into logs, URLs, analytics, or error messages.

Spring Session uses its own cookie via `CookieSerializer`. Example explicitly configuring cookie name and protection attributes:

```java
@Configuration
public class SessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("APPSESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true); // Use when the application is accessed over HTTPS.
        serializer.setSameSite("Lax");
        return serializer;
    }
}
```

Ensure cookie domain and path are consistent with how users access the application. If TLS terminates at a reverse proxy, forwarded header configuration and how the application detects HTTPS requests must be accurate; otherwise, `Secure` cookies or redirects may behave incorrectly. In local HTTP environments, the `Secure` setting must be adjusted per development profile.

Distinguish two expiration concepts:

- **Session timeout / idle timeout** is the period a session remains unused before expiring. `spring.session.timeout: 30m` sets an example 30-minute inactivity timeout. The repository typically applies a corresponding TTL to the session.
- **Cookie max-age** is how long the browser retains the cookie. Session cookies are usually deleted when closing the browser; persistent cookies can survive longer. The cookie still existing in the browser does not mean the server-side session remains valid.

Idle timeout also differs from an absolute login session limit. If security requirements dictate that users must re-authenticate after a fixed duration since login, store the authentication timestamp and enforce the absolute limit separately. Setting only an idle timeout does not guarantee that, because continuous activity can keep extending the session.

## 6. Session Events and Logout Handling

An application may need to know when a session is created, explicitly deleted, or expires for auditing, updating metrics, or cleaning up auxiliary resources. Spring Session publishes lifecycle events such as `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent` depending on the repository and version. You can listen with `@EventListener`:

```java
@Component
public class SessionLifecycleListener {

    @EventListener
    public void onCreated(SessionCreatedEvent event) {
        // Record session creation event; do not log sensitive session IDs.
    }

    @EventListener
    public void onExpired(SessionExpiredEvent event) {
        // Update metrics or handle auxiliary work that can safely run repeatedly.
    }

    @EventListener
    public void onDeleted(SessionDeletedEvent event) {
        // Handle explicitly deleted sessions.
    }
}
```

Expiration events depend on the repository's expiration detection capability. With Redis, keyspace notifications must be configured and verified per the requirements of Spring Session and the Redis service in use. Some managed Redis offerings do not permit applications to alter this configuration; in that case, use an appropriate setup supported by the provider. Do not rely on listeners as the sole guarantee that critical business work ran exactly once. Handlers should tolerate duplicate runs, delays, or missed events under certain failure conditions.

When not using Spring Security, you can invalidate the current session with `invalidate()`:

```java
@PostMapping("/logout")
public void logout(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session != null) {
        session.invalidate();
    }
}
```

If the application uses Spring Security, use Spring Security's logout flow. For example, configuration can require invalidating the session, clearing authentication, and deleting the chosen cookie name:

```java
http.logout(logout -> logout
    .invalidateHttpSession(true)
    .clearAuthentication(true)
    .deleteCookies("APPSESSION"));
```

The logout path should obey the application's HTTP method and CSRF configuration; do not turn logout into a GET merely to make it easy to call from a browser. When sessions reside in a shared repository, invalidation is persisted in the shared store so subsequent requests arriving at another instance cannot continue using the old session either. The cookie must be deleted with the exact name, domain, and path issued at creation.

After successful authentication, protect against session fixation. Spring Security includes session fixation protection in its default configuration; preserve that mechanism or configure an appropriate session ID rotation strategy. Never reuse a pre-login session ID as a trusted identifier after login.

## 7. Testing Multiple Instances and Concurrent Requests

A test running only one instance and a mocked repository does not prove a multi-node setup works. Test at least two Spring applications running on two different ports, connected to the same test Redis or database, using the same namespace and cookie configuration.

Integration testing workflow:

1. Start the shared session store, then start instances A and B.
2. Send a request to A to create a session or log in; capture the cookie in the response.
3. Send a request to B with the received cookie. Verify B reads the required state and recognizes the same user.
4. Modify a session attribute via A, then read that attribute via B to confirm sharing works.
5. Log out via A, then resend the old cookie to B. The request must be treated as an invalidated session.
6. Wait past the idle timeout in the test environment, then verify the session expires and is no longer accepted.
7. Send concurrent requests with the same cookie to observe behavior when multiple requests read and write the session simultaneously.

You can use Testcontainers to spin up a dedicated Redis or database for tests, avoiding reliance on shared services on a developer machine. For two-instance testing, create two application contexts or run two application processes and ensure both point to the same repository. Do not reuse a cookie from another test if that test may have ended or altered the session.

Spring Session shares session storage, but it does not turn attribute updates into distributed transactions. For example, two requests both read `counter = 4`, each adds one and writes back; the final result may be 5 instead of 6. If data requires accurate updates under concurrency, use atomic data store operations, database transactions/optimistic locking, or an appropriate business design. Keep only small state in the session that the application can handle safely when requests arrive concurrently.

## 8. Operational Readiness Checklist

When moving to a shared store, the session becomes an infrastructure dependency for every instance. Prepare the following items:

- **Availability:** deploy Redis or the database at the required availability tier; test failover, backups, and recovery. Asynchronous replication can lose recent changes around an outage, so do not assume every session write is strictly durable.
- **Capacity and TTL:** estimate concurrent session count, attribute payload size, and lifetime. For Redis, monitor memory, eviction, and expired keys; avoid letting global eviction policies evict active sessions. For JDBC, monitor table size, indexes, and expired data cleanup jobs.
- **Connectivity and latency:** configure sensible connection pools, timeouts, and connection limits. Monitor connection errors, read/write latency, and the rate of requests failing to load sessions.
- **Security:** restrict access to the session store, use TLS and proper credentials, isolate namespaces per application/environment, protect cookies, and avoid placing unnecessary sensitive data in sessions.
- **Deployment compatibility:** instances running concurrently during rolling deployments may read the same session data. Avoid sudden class or serialization format changes that prevent sessions written by old versions from being read by new versions. Prefer simple, stable data structures; plan backward compatibility or session expiration during upgrades.
- **Observability:** monitor active session count, created/deleted/expired sessions, repository errors, latency, and unusual re-login rates. Never put session IDs or secrets into metric labels or logs.

If the session store becomes temporarily unreachable, requests needing to create/read sessions may fail. Explicitly define timeouts and how the application responds, test behavior when Redis/database disconnects, and avoid unbounded retries that amplify load during an outage. Critical business operations should not depend on sessions always being available.

## 9. Practical Migration Roadmap

You can roll out the transition step by step for easier verification:

1. **Inventory session usage:** find where sessions are created, which attributes are stored, payload sizes, lifetimes, logout paths, and components depending on the session ID. Remove large objects or business data that belong in a database.
2. **Stabilize the single-instance application:** lock down cookie name, timeout, session attributes, and login/logout flows. Write tests for critical flows before swapping the repository.
3. **Add Spring Session and a shared store:** choose Redis or JDBC, configure repository, namespace, schema/connection, and TTL. Keep controllers using `HttpSession` so changes remain localized to the storage layer.
4. **Standardize cookies and security:** configure `HttpOnly`, `Secure`, `SameSite`, domain/path; verify HTTPS, reverse proxy, CSRF, and session fixation.
5. **Test multiple instances:** run the same flow through A then B, test logout, expiration, concurrent requests, and data store disruption scenarios.
6. **Deploy with observability:** monitor re-login rates, session errors, repository latency, and capacity. Scale up instance counts after confirming the shared session store handles expected load.

During migration, do not assume existing sessions in the servlet container's memory will automatically appear in Redis/JDBC. Sessions created before enabling Spring Session are usually not migrated automatically to the new repository. Pick an appropriate deployment window, accept users logging in again if acceptable, or design a controlled migration mechanism if product requirements forbid dropping active sessions.

## 10. Knowledge Self-Check

You have mastered this roadmap if you can clearly answer the following questions:

- Why can't a session stored in instance A's memory automatically be used when the load balancer routes a request to B?
- What do sticky sessions improve, and which scenarios do they fail to solve?
- What roles do `SessionRepository` and `SessionRepositoryFilter` play in preserving the `HttpSession` API?
- When does Redis make more sense than JDBC, and which operational metrics should be monitored for each option?
- How does idle timeout differ from cookie max-age and an absolute login session limit?
- Why should you test logout and expiration using an old cookie through a different instance?
- Why can two concurrent requests overwrite each other's session updates, and what data should be moved to a transactional business store?

The core principle of a multi-node architecture is that every instance looks up the same session identifier in the same data store, with consistent security, expiration, and operational policies. Spring Session lets you change where sessions are stored with minimal impact on existing Servlet code, yet ultimate reliability still depends on session data design, the shared store, and thorough testing of real-world scenarios.
