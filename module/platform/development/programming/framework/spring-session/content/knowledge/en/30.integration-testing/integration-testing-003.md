# Two Application Instances Reading the Same Session Through One Store

Spring Session lets multiple instances of the same application read and update session state from a shared store such as Redis or JDBC. As a result, a load balancer can route requests from instance A to instance B while preserving the user's login state and session attributes. Each instance has its own JVM heap, but sessions live out-of-process and do not depend on which node handled the previous request.

For this model to work, both instances must agree on session identification, repository backend, namespace or database tables, serializer, cookies, and timeout policy. Connecting to the same Redis host or database alone is not enough. You should test with two independent application processes: create a session via A, send that exact session cookie to B, read and update data, and verify the next request sees the persisted state. You also need to test logout, expiration, store failures, and concurrent updates.

## 1. Multi-Instance Shared Session Store Model

Without a shared session store, each instance can keep sessions in its own local memory. If the first request is handled by A and the next goes to B, B knows nothing about A's session. Sticky sessions can pin requests to the same node, but they do not solve failover when a node goes down and limit request distribution.

With Spring Session, instances share the same `SessionRepository` backend:

```mermaid
flowchart TD
    C[Browser: SESSION cookie] --> LB[Load balancer]
    LB --> A[Application instance A]
    LB --> B[Application instance B]
    A --> FA[SessionRepositoryFilter]
    B --> FB[SessionRepositoryFilter]
    FA --> RA[Spring Session repository client]
    FB --> RB[Spring Session repository client]
    RA --> S[(Shared Redis or JDBC store)]
    RB --> S
```

The two instances can run in two JVMs, two containers, or two different hosts. They do not need shared heap memory or sticky sessions to restore the same session. Both need access to the data store and must understand the same session format.

## 2. Conditions for Both Instances to See the Same Session

A request to B can only restore a session created by A if all of the following are compatible:

1. **Same session ID:** the browser sends the exact cookie/header containing the ID issued by A.
2. **Same repository backend:** A and B connect to the same Redis deployment/database or the same JDBC database/schema.
3. **Same namespace/tables:** the Redis keys or JDBC tables A writes to are the exact ones B reads from.
4. **Same cookie contract:** cookie name, path, domain, and session ID encoding/decoding are compatible.
5. **Same serializer and schema:** B can deserialize attributes written by A.
6. **Same timeout semantics:** both apply compatible inactivity timeout policies.
7. **Same security configuration:** storing and restoring `SecurityContext`, principal, and authorities are compatible.

A mismatch in any single factor can cause B to treat the request as sessionless, create a new session, or fail while reading data. When diagnosing, verify each condition rather than merely confirming both instances share a Redis URL.

## 3. Redis Configuration for Two Servlet Instances

In a Servlet application, Spring Session Redis can be enabled with `@EnableRedisHttpSession`. Two instances of the same application must use the same namespace and timeout:

```java
@Configuration
@EnableRedisHttpSession(
        redisNamespace = "orders:session",
        maxInactiveIntervalInSeconds = 1800)
class SessionConfiguration {
}
```

In Spring Boot, when starters and auto-configuration manage the session repository, you can configure this via properties instead of declaring the annotation. Illustrative example:

```properties
spring.session.store-type=redis
spring.session.redis.namespace=orders:session
spring.session.timeout=30m
spring.data.redis.host=redis.internal
spring.data.redis.port=6379
```

Property names and auto-configuration mechanics depend on the Spring Boot version. If the project already declares `@EnableRedisHttpSession` or a custom repository bean, verify the actual effective configuration; do not assume a property overrides all Java configuration.

Each instance has its own Redis connection factory in its JVM, pointing to the same logical Redis deployment/database and namespace. Redis Cluster or a managed service can be used if the repository/client supports that topology and any required notifications are configured.

Do not set different namespaces between A and B. For example, if A uses `orders:session` while B uses `orders:session-v2`, B will look in a different key space and fail to restore sessions created by A.

## 4. JDBC Configuration for Two Servlet Instances

With JDBC, both instances must use the same database, schema, and Spring Session table names. Configuration typically uses `@EnableJdbcHttpSession` or Spring Boot auto-configuration:

```java
@Configuration
@EnableJdbcHttpSession
class JdbcSessionConfiguration {
}
```

Example properties:

```properties
spring.session.store-type=jdbc
spring.session.jdbc.initialize-schema=never
spring.session.timeout=30m
spring.datasource.url=jdbc:postgresql://db.internal:5432/appdb
spring.datasource.username=session_app
spring.datasource.password=${SESSION_DB_PASSWORD}
```

In production, schemas should be created and upgraded via operations-managed migrations; `initialize-schema=never` prevents multiple instances from trying to initialize the schema concurrently on startup. Instances must use the same repository-compatible schema/tables and attribute storage layout.

If A and B point to two different databases, or one uses a different table prefix/schema, sessions will not be shared. When using read replicas, watch out for replication lag: a request arriving immediately after A writes, if read by B from a replica that has not yet received the data, may miss the new session. For operations requiring read-after-write consistency, read from the primary or use a strategy that guarantees read-your-writes.

## 5. Session ID Cookies Must Be Shared Through a Public Host

In multi-instance deployments, the browser normally talks to a single public hostname, such as `app.example.com`; the load balancer forwards requests to A or B. The cookie does not need to contain a node address. It only needs to carry the session ID that both instances can read.

Example cookie configuration:

```java
@Bean
CookieSerializer cookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("APP_SESSION");
    serializer.setCookiePath("/");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");
    return serializer;
}
```

The cookie serializer must be compatibly configured on every instance. With a single public hostname, setting `Domain` manually is usually unnecessary; the browser sends the cookie back to the issuing host. If the application uses multiple subdomains, only set a parent domain when cookie sharing is genuinely needed and the subdomains share the same trust boundary.

`Secure` is appropriate for HTTPS in production; if TLS terminates at a reverse proxy, configure trusted forwarded headers so the application sees the external scheme. `HttpOnly` reduces the risk of JavaScript reading the session ID, and `SameSite` helps control certain cross-site contexts. These attributes do not replace CSRF protection.

Do not configure different cookie names on A and B. If A issues `APP_SESSION` while B only reads `SESSION`, B will not receive the ID from the cookie even when both use the same Redis instance.

## 6. `SessionRepositoryFilter` Must Be Applied on Both Instances

Spring Session Servlet integrates with the container via `SessionRepositoryFilter`. This filter wraps the request/response so `HttpSession` is read and written through `SessionRepository` instead of using only the servlet container's local session.

In a standard Spring Boot application, the filter is usually registered automatically when Spring Session is enabled. Both A and B must have the same integration mechanism. If one instance uses Spring Session while the other uses native container sessions, they will not see the same state even when connected to the same Redis.

When integrating Spring Security, `SessionRepositoryFilter` must run before the Spring Security filter chain so `SecurityContext` is loaded and saved through the Spring Session-managed session. Check filter ordering if both `JSESSIONID` and the Spring Session cookie appear unexpectedly or login state persists on only one node.

Do not manually register an extra `SessionRepositoryFilter` if auto-configuration already creates one. Two filters wrapping the session can cause unpredictable behavior.

## 7. Request Flow from A to B

A typical scenario:

1. The browser sends a login request; the load balancer routes it to A.
2. Spring Security authenticates the user and stores `SecurityContext` in `HttpSession`.
3. Spring Session writes the session to Redis/JDBC when the response completes according to the flush/save configuration.
4. The response returns a cookie containing the session ID.
5. The next request sends that cookie; the load balancer routes it to B.
6. `SessionRepositoryFilter` on B reads the ID and loads the session from the shared store.
7. Spring Security on B restores `SecurityContext` and performs authorization.
8. B may update attributes; changes are saved to the same repository.
9. Subsequent requests to either A or B read the persisted state, depending on semantics and write completion order.

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as Instance A
    participant DB as Shared Session Store
    participant B as Instance B
    U->>A: Login request
    A->>DB: Save session + SecurityContext
    A-->>U: Set-Cookie APP_SESSION=id
    U->>B: Request with APP_SESSION=id
    B->>DB: Load session by id
    DB-->>B: Session attributes + SecurityContext
    B-->>U: Authenticated response
    B->>DB: Save updated attributes
    U->>A: Next request with same cookie
    A->>DB: Load latest persisted session
    DB-->>A: Updated session
```

The crucial point is that B loads data from the shared store. B does not receive A's heap objects and cannot see changes that A has not yet flushed to the repository.

## 8. Example Endpoint for Verifying Cross-Node Reads and Writes

A test-only or authenticated internal endpoint can record a marker and return the handling node:

```java
@RestController
class SessionProbeController {

    @Value("${INSTANCE_ID:local}")
    private String instanceId;

    @GetMapping("/internal/session-probe")
    Map<String, Object> inspect(HttpSession session) {
        return Map.of(
                "instance", instanceId,
                "sessionId", session.getId(),
                "marker", String.valueOf(session.getAttribute("probe.marker")));
    }

    @PostMapping("/internal/session-probe")
    Map<String, Object> update(
            HttpSession session,
            @RequestParam String marker) {
        session.setAttribute("probe.marker", marker);
        return Map.of(
                "instance", instanceId,
                "sessionId", session.getId(),
                "marker", marker);
    }
}
```

Enable probe endpoints only in a test profile or an authenticated internal environment. Never expose session IDs or sensitive attributes on public endpoints. In tests, the endpoint can return an instance identifier to prove requests genuinely hit two different running instances.

Scenario: POST a marker via A, GET via B, then GET via A. All three responses must return the same session ID and the stored marker, provided the prior response finished saving the session.

## 9. Sharing Sessions Does Not Mean Sharing JVM Memory

Each request loads the session into an object inside the JVM handling that request. If A currently holds a session object in memory, B cannot directly mutate that object. B only updates the repository; A will see the new data when loading the session again in a later request.

Therefore:

- Do not store `HttpSession` or attribute objects in singleton beans for long-term reuse.
- Do not assume an in-flight request will observe updates just written by another node.
- Do not use sessions as a broadcast mechanism across instances.
- Do not treat a mutable object in the session as a synchronized shared-memory object.
- Use a dedicated database, cache, or message broker for data requiring real-time coordination or strong consistency semantics.

The session store is persistence for the next request, not a distributed object synchronized continuously across all JVMs.

## 10. Concurrent Updates and Last-Write-Wins

Two requests can be processed concurrently on A and B with the same session ID:

1. A loads the session with `counter = 0`.
2. B loads the same session, also with `counter = 0`.
3. A increments counter to 1.
4. B increments counter to 1.
5. A saves the session.
6. B saves its snapshot.

The result can be `counter = 1` instead of 2. Shared Redis/JDBC does not automatically turn a read–modify–write sequence into an atomic increment. `SaveMode` and `FlushMode` control what/when data is written, not distributed locking for every attribute.

If session data can be updated concurrently, define the desired semantics:

- Accept last-write-wins for non-critical preferences.
- Use optimistic versioning or compare-and-set at the business layer to detect conflicts.
- Use atomic data-store operations where appropriate.
- Serialize operations by business key via queues/locks with explicit fencing and timeouts.
- Move critical data such as balances, inventory, or order state to a transactional business database.

Do not use sticky sessions to fix race conditions. Stickiness only affects which node receives requests; multiple tabs or parallel requests can still run concurrently on the same node.

## 11. `SaveMode`, `FlushMode`, and When Data Appears on Another Node

In Servlet applications, Spring Session can save changes at the end of a request or according to the configured flush mode. `SaveMode` governs which attributes are written; `FlushMode` governs when changes are flushed to the repository. Specific options and defaults depend on the repository/version.

A cross-node test must wait for the write request's response to complete before sending the subsequent read request, unless the test specifically targets a save-vs-read race. If you read from B before A finishes flushing, B may see stale state; that does not indicate a broken store.

With JDBC, transaction commit and database read consistency determine when B sees changes. With Redis, write completion on the primary node and B's read path determine read-after-write visibility; if reading from an asynchronous replica, lag can occur. Configure the read path according to your consistency requirements.

## 12. Serialization Must Be Compatible Across Instances

Session attributes must be serialized for storage. If A writes a class that B does not have or has an incompatible version of, B may fail to deserialize it or be unable to use the attribute.

Deployment guidelines:

- Run the same application/dependency versions across instances in the same deployment group, or guarantee schema compatibility during rolling updates.
- Avoid storing objects tied to internal classes, ORM proxies, request/response objects, or service beans.
- Use small, stable, serializable DTOs.
- When changing classes, fields, or serializers, maintain backward compatibility for reading existing sessions throughout the rollout/remaining TTL window.
- Do not enable broad polymorphic deserialization for data read from a shared store.
- Test A-writes/B-reads and B-writes/A-reads using the exact production serializer.

If old sessions cannot be safely read after a deployment, you may need a new versioned namespace and a planned forced re-login. Never allow one instance to write a format another instance cannot read.

## 13. `SecurityContext` and Spring Security Configuration

In session-based Servlet applications, Spring Security stores `SecurityContext` in the session via its repository. When Spring Session replaces the container session, `SecurityContext` is stored in the Spring Session-managed session. Both A and B need identical Spring Security configuration and compatible principal/authority deserialization.

Conditions to verify:

- Both A and B have the Spring Session filter with the proper filter order.
- Both use the same authentication model, principal representation, and authority mapping.
- `SecurityContextRepository` is configured compatibly.
- Logging out on one node invalidates the session in the shared store so the other node cannot restore it on a new request.
- Instances do not trust attributes sent or modified by clients without authentication.

Do not treat being able to read a `SecurityContext` from Redis/JDBC as sufficient authorization if instances sit across different trust boundaries. For independent applications, OIDC/SSO may be a better fit than sharing raw sessions and `SecurityContext`.

## 14. Session Fixation and Session ID Rotation

After authentication, Spring Security may change the session ID to mitigate session fixation risks. This change must be saved to the shared repository and reflected in the cookie returned to the browser.

Multi-instance tests should verify:

1. Log in through A and capture the post-authentication session cookie.
2. Confirm a new ID is issued by session fixation protection.
3. Send the new cookie to B; B restores the right `SecurityContext`.
4. Send the old ID cookie to B; the old ID must not restore the rotated session according to policy.
5. Log out through B and send the new cookie to A; A must not restore the invalidated session.

Do not check only the cookie name or HTTP status code. Inspect the session ID and authentication state on requests that actually hit the other node.

## 15. Logout and Expiration Across Both Instances

When a user logs out via A, the session must be invalidated in the shared store. A subsequent request to B carrying the old cookie must be treated as anonymous or rejected. Clearing the cookie in the response only removes the browser's copy; repository state is what decides whether another request can restore the session.

Session timeout is also stored in the repository. Both instances must use compatible timeouts and read the same expiration metadata. In Redis, key TTL/expiration notifications may lag slightly, and some repositories retain data during a grace period to emit events. In JDBC, cleanup tasks may physically delete rows after logical expiration. Even so, `findById` must never restore a logically expired session.

Logout/expiry tests:

- Create a session via A.
- Read the session via B.
- Log out via A.
- Resend the old cookie to B and confirm there is no authentication.
- Create a new session, let its timeout elapse, and verify the old ID on both A and B.
- If testing events, verify notifications/listeners according to the repository and topology; do not assume local application events automatically reach every JVM.

## 16. Session Events and Node-Bound Resources

Events like `SessionCreatedEvent`, `SessionDeletedEvent`, or `SessionExpiredEvent` help applications clean up related resources. However, a WebSocket connection or stream usually resides in the memory of the node holding that connection. Node A cannot directly close a connection object living in B's memory.

If a session is deleted on A and B must close a WebSocket, an event transport or broadcast mechanism is needed so B receives the signal and closes its local connection. Redis keyspace notifications/Pub/Sub have delivery and topology limitations; JDBC application events do not automatically broadcast across JVMs. Design idempotent listeners and reconciliation if closing connections is critical.

Do not rely on events as the sole source of authentication truth. New requests must consult the shared repository; events assist with auxiliary resource cleanup.

## 17. Load Balancers, Health Checks, and Sticky Sessions

With a shared session store, sticky sessions are no longer required to maintain login state. The load balancer can route requests to any healthy instance, provided all instances access the same repository with compatible configuration.

You can still enable affinity for performance or other local state, but do not rely on it for session persistence. When a node dies, requests routed to another node must still restore the session.

Health checks should reflect readiness to serve requests, including access to the session store if the application cannot function without it. Avoid heavy health checks hammering Redis/the database continuously; use appropriate readiness/liveness probes and monitor connection pools, timeouts, and repository errors separately.

If the shared store fails, every instance may lose the ability to restore sessions at once. Treat it as a critical dependency with HA, backups, monitoring, and a degraded-behavior plan.

## 18. Integration Testing with Two Live Running Instances

A test using a single Spring context and a mocked repository does not prove two JVMs share sessions. Have integration tests start two independent application instances sharing a Redis/JDBC test store.

Test model:

```mermaid
flowchart TD
    T[Test harness] --> A[App A: port 18081]
    T --> B[App B: port 18082]
    A --> R[(Test Redis/JDBC)]
    B --> R
    T -->|Login + cookie| A
    T -->|Same cookie| B
    T -->|Read after update| A
```

The test harness should address ports A and B directly rather than letting a load balancer pick a node at random. Use Testcontainers for a test-dedicated Redis or database. Both apps receive the same datasource/Redis endpoint, namespace, and cookie settings; each app gets its own `INSTANCE_ID` so responses identify which node handled them.

Minimum scenario:

1. Start A and B with the same Spring Session configuration.
2. Log in through A or call the session-creation endpoint; save the session cookie from the response.
3. Send a request to B with the exact cookie; verify the session ID and marker match A.
4. Update an attribute via B; wait for the response to complete.
5. Send a new request to A; verify the updated attribute.
6. Send parallel requests through A and B to verify write-concurrency semantics.
7. Log out via A; send the old cookie to B; confirm the session is no longer restored.
8. Restart A or B and confirm the session is still readable from the surviving node.
9. Test repository and serializer failures to ensure the app never reports a request as authenticated when the session fails to load.

## 19. Example HTTP Test Reusing the Same Cookie

The snippet below illustrates the core of the test harness. `baseA` and `baseB` are the URLs of two independent processes; the `/test/session` endpoint exists only in the test profile:

```java
ResponseEntity<Void> created = restTemplate.postForEntity(
        baseA + "/test/session?marker=from-A", null, Void.class);

String sessionCookie = extractCookieValue(
        created.getHeaders(), "APP_SESSION");

HttpHeaders headers = new HttpHeaders();
headers.add(HttpHeaders.COOKIE,
        "APP_SESSION=" + sessionCookie);

ResponseEntity<SessionProbe> readOnB = restTemplate.exchange(
        baseB + "/test/session",
        HttpMethod.GET,
        new HttpEntity<>(headers),
        SessionProbe.class);

assertThat(readOnB.getBody().marker()).isEqualTo("from-A");
```

This is a skeleton example; `extractCookieValue` and `SessionProbe` are test-defined helper/DTO types. In real applications, cookies may be encoded or carry additional attributes; tests must extract the exact cookie value from the response rather than guessing the session ID. Never log full cookies.

To prove both nodes were genuinely called, test responses should include an instance ID field or the test harness should target each port directly. Do not merely send requests through a load balancer and assume the second request landed on B.

## 20. Multi-Instance Testing with Redis

When using Redis Testcontainers:

- Create a single shared Redis container for A and B in the test.
- Configure both apps with the same host/port/database and the same `redisNamespace`.
- Use the same cookie serializer.
- If testing indexed events, enable and verify keyspace notifications as required by the repository.
- Read back sessions only after each prior response completes.
- Clean up sessions by ID after tests; avoid `FLUSHDB` if the container is shared with other tests.

If A and B point to two different Redis containers, the test does not test shared sessions. If they share one Redis but use different namespaces, B will not find A's session. Both failure modes can make useful negative tests, so be clear about each test's objective.

With Redis Cluster/managed Redis, test against production topology if the application relies on keyspace notifications or failover. A standalone Redis container in tests does not prove subscriptions and expiration events behave identically on a cluster.

## 21. Multi-Instance Testing with JDBC

With JDBC Testcontainers:

- Use one database container for both A and B.
- Create the Spring Session schema once via migrations or the appropriate schema script.
- Both use the same datasource endpoint, schema, and table names.
- Do not let both instances run destructive migrations or concurrent schema initialization on startup.
- Confirm the attributes table is written and read alongside the main session table.
- Ensure transactions commit before the other node reads.
- If using read replicas, test replication lag and read-after-write behavior.

Tests should also include a case where B uses a different schema to confirm it does not restore A's session. Never use a production database or a database containing real data for these tests.

## 22. Testing Rolling Deployments and Version Compatibility

During a rolling deployment, A may run version N while B runs version N+1 for a period of time. Both access sessions written by the other version.

Tests should confirm:

1. A (version N) creates a session with current attributes.
2. B (version N+1) can read that session.
3. B updates attributes under the new schema while preserving compatibility if A still needs to read them.
4. A can read the new data or safely handle unrecognized attributes.
5. Old sessions reach TTL expiration before legacy format-reading code is removed.

If compatibility cannot be maintained, you can introduce a new versioned namespace and accept forcing users to log in again after cutover. Never let two versions write to the same namespace with incompatible serializers/schemas.

## 23. Diagnosing Issues When A and B Do Not See the Same Session

| Symptom | Possible cause | Where to check |
|---|---|---|
| B creates a new session after A logs in | Cookie not sent, different cookie name/path, or different namespace | Check `Set-Cookie`, request `Cookie`, and namespace |
| A sees session, B reports anonymous | B uses native container session or wrong filter order | Check `SessionRepositoryFilter` and Spring Security chain |
| B fails to deserialize | Incompatible serializer/class version/principal | Check serializer and dependencies on both instances |
| B reads stale data right after A updates | A has not flushed/committed or B reads lagging replica | Check response completion, `FlushMode`, and read path |
| Logged out on A but B stays authenticated | Different store/namespace, stale cache, or logout only cleared cookie | Check repository deletion and old cookie request to B |
| Only one node receives events | Local event transport, Pub/Sub, or keyspace subscription misconfigured | Check topology and subscribers on each instance |
| Sessions expire differently across nodes | Different timeouts or clock/config drift | Synchronize configuration and system clocks |
| Both `JSESSIONID` and `APP_SESSION` present | Native session created outside Spring Session | Check filter order and code accessing session early |

When investigating, log instance ID, request correlation ID, operation type, and latency. Never log raw session IDs, cookies, `SecurityContext` payloads, or tokens. Track metrics for session misses, repository latency, serialization errors, and logout failures.

## 24. Store Failures and Degraded Behavior

Redis/JDBC is a shared dependency. When the store is unreachable, every instance may fail to load or save sessions. Clearly specify how the application will behave:

- Reject requests requiring authentication if `SecurityContext` cannot be restored.
- Return an appropriate error instead of fabricating a fake authenticated state.
- Apply short timeouts, connection pooling, and bounded retries.
- Never retry indefinitely on request threads.
- Monitor repository errors, connection exhaustion, and latency.
- Restore readiness when the session store recovers.

Do not fall back to per-node in-memory sessions during a shared-store outage if doing so alters security semantics. Users may see temporary logouts or failed requests, but nodes must never silently create isolated sessions that the system cannot revoke consistently.

## 25. Assumptions Not to Make

- Same Redis host does not imply same namespace.
- Same namespace does not guarantee cookies are sent to both instances.
- Same session store does not keep heap session objects synchronized in real time.
- Sticky sessions do not replace a shared repository.
- A shared repository does not provide distributed locks for every attribute.
- `@Transactional` on a request does not necessarily wrap all Redis/JDBC session operations.
- Local application events do not automatically broadcast to every JVM.
- Physical TTL and logical session expiration time may differ.
- Identical source code does not guarantee identical runtime serializer/schema behavior if dependencies or configs diverge.

## 26. Deployment Checklist

| Item | Acceptance criteria |
|---|---|
| Repository | A and B use the same Redis/database backend |
| Namespace/schema | Same Redis namespace or same JDBC schema/tables |
| Cookie | Same name, path, domain, and encoding policy |
| Filter | Spring Session filter runs on both instances before Spring Security |
| Serializer | Both can read attributes written by the other instance |
| Security | Principal, authorities, and `SecurityContext` are compatible |
| Timeout | Inactivity timeout and clock policy are aligned |
| Load balancer | Requests can switch nodes and still restore the session |
| Concurrency | Semantics defined when two requests modify one session concurrently |
| Logout | Old cookie is rejected on the remaining node |
| Failure | Shared store outage does not produce authenticated local sessions |
| Observability | Per-node metrics exist without exposing cookies/session IDs |

## 27. Testing and Rollout Workflow

1. Start two independent instances with identical Spring Session configuration.
2. Point both to the same Redis/JDBC test store and namespace/schema.
3. Log in or create a session via A; keep the cookie from the response.
4. Send that cookie to B and confirm the same session ID/attributes are restored.
5. Update via B; read back via A after B's response completes.
6. Test session fixation, logout, expiration, and requests with old cookies.
7. Test two concurrent requests to verify write semantics.
8. Restart one instance and confirm the surviving instance can still access the session.
9. Inject Redis/JDBC failures, serializer mismatches, and mismatched namespaces in test environments.
10. Test rolling deployments between two versions if needed.
11. Monitor latency, connection errors, session misses, serialization errors, cleanup, and logouts.

## 28. Official Documentation for Cross-Reference

Annotations, properties, and repository details evolve across Spring Boot/Spring Session versions. Consult the documentation for your exact release line:

- [Spring Session — Redis configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Session — HttpSession integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)

Two running application instances can restore the same session when they receive the same session ID and share the repository, namespace/schema, serializer, cookie contract, and timeout. The decisive test is creating a session on A, sending the cookie to B, updating via B, and reading back via A—followed by verifying logout, expiration, restarts, and concurrent writes. A shared store removes single-node memory affinity, but does not automatically resolve write conflicts, event broadcasting, or schema differences. Those areas require explicit configuration and testing before multi-instance deployment.
