# Load Balancing, Sticky Sessions, and Cross-Node Request Routing

When a Spring application is deployed across multiple instances, a load balancer distributes requests to healthy nodes. If each node stores `HttpSession` only in its own memory, a subsequent request can arrive at a different node and fail to find the login state. Sticky sessions (session affinity) can keep a client's requests on the same node, but that only addresses routing in certain scenarios; a failed node still loses sessions if the data exists only in that node's memory.

Spring Session solves state sharing by storing sessions in a shared store such as Redis or JDBC. Every instance uses the same repository and can read the same session ID, so the load balancer can distribute requests round-robin without depending on a fixed node. Sticky sessions can still be used to optimize locality or support components with local state, but they should not be the sole mechanism ensuring session survival when a node fails.

This lesson focuses on coordinating load balancing, affinity cookies, a Spring Session shared store, health checks, graceful draining, and failover so subsequent requests can be processed on another node while preserving login state.

## 1. The Multi-Node Model and the Role of Spring Session

### 1.1. Local Sessions Without a Shared Store

In a standard Servlet application, the Servlet container typically stores `HttpSession` in the instance's memory. Suppose a cluster has three nodes A, B, and C:

1. A login request hits A; A creates session `S1` in A's memory.
2. The load balancer routes the next request to B.
3. B does not have `S1`, so the request may be treated as unauthenticated.
4. The user is redirected to the login page or encounters an error even though the session has not timed out.

Sticky sessions can reduce this issue by pinning the client to A. However, if A stops unexpectedly, A's in-memory sessions are lost and requests routed to B still cannot find `S1`.

### 1.2. Sessions Using a Shared Store

Spring Session replaces a single Servlet container's in-memory session storage with `SessionRepository`. `SessionRepositoryFilter` integrates the repository with the `HttpSession` API. With Redis or JDBC, sessions are stored in an external store accessed by all application instances.

```mermaid
flowchart TD
    Browser[Browser - SESSION cookie]
    LB[Load balancer]
    A[Spring instance A]
    B[Spring instance B]
    C[Spring instance C]
    Store[(Shared Redis or JDBC)]
    Browser --> LB
    LB --> A
    LB --> B
    LB --> C
    A <--> Store
    B <--> Store
    C <--> Store
```

If the first request lands on A and creates session `S1`, a subsequent request to B can still load `S1` from the shared store. Routing no longer has to pin the client to the exact node that created the session.

### 1.3. Two Cookie Layers Can Coexist

In sticky-cookie setups, two cookies with different purposes often exist side by side:

| Cookie | Created/Managed By | Purpose |
|---|---|---|
| `SESSION` (or configured Spring Session name) | Spring Session | Carries the session ID so the application can load session data from Redis/JDBC |
| `NODE` (name depends on load balancer) | Load balancer | Hints which node the client should continue using |

Do not confuse the routing cookie with the session cookie. Deleting the `NODE` cookie may cause requests to be routed to another node, but it does not necessarily log the user out. Deleting or invalidating the `SESSION` cookie along with the session in the repository is what ends the server-side session.

## 2. Request Load Balancing

### 2.1. Common Algorithms

| Algorithm | How a Node Is Selected | When Suitable | Limitations |
|---|---|---|---|
| Round robin | Cycles through nodes in order | Nodes have similar capacity and relatively uniform requests | Ignores active request count or request cost |
| Weighted round robin | Distributes by configured weights | Nodes differ in CPU/RAM or capacity | Static weights do not reflect instantaneous load |
| Least connections | Prefers the node with fewest open connections | Requests vary in duration or connection hold time | Connection count does not always correlate with CPU usage |
| Least response time | Prefers the node with lowest measured latency | Reliable latency metrics are available | Can oscillate if measured over too short a window |
| Hash/consistent hash | Hashes a client attribute to pick a node | Need affinity or stable key-based distribution | Topology changes shift node mapping; hashing does not replace a shared store |

With Spring Session and a shared store, round robin or least connections is usually sufficient for typical HTTP requests. Choose an algorithm based on workload characteristics and load balancer capabilities, not merely because the application uses sessions.

### 2.2. Health Checks and Removing Unhealthy Nodes

The load balancer needs to know which nodes are eligible to receive requests. Distinguish between:

- **Liveness:** whether the process is alive and able to continue running.
- **Readiness:** whether the instance has finished initializing and is currently eligible to receive traffic.
- **Dependency health:** whether Redis/JDBC is reachable; how this affects readiness depends on operational policy.

If Redis loses connectivity while the application continues accepting login requests, those requests may fail while reading or writing sessions. Depending on requirements, mark the instance not ready or let the application return controlled errors while infrastructure recovers. Never turn a session store failure into an "unauthenticated" state and silently grant default permissions.

For example, a Spring Boot Actuator readiness endpoint can be used for health checks:

```text
GET /actuator/health/readiness
```

The endpoint and health indicator groups must be configured according to your Spring Boot version. Do not expose full internal health details to the Internet; restrict access and return only the status needed by the load balancer.

### 2.3. Do Not Use Session Affinity as a Substitute for Health Checks

Suppose a client holds an affinity cookie pointing to node A. If A becomes unhealthy, the load balancer must have a policy to ignore the stale route and pick node B or C. If the load balancer keeps sending requests to node A solely because of the `NODE` cookie, the client will keep failing even though healthy nodes exist in the cluster.

Test the case where an affinity cookie points to a node marked down. Fallback configuration depends on the load balancer product and version; do not assume every appliance automatically overrides a broken cookie route.

## 3. Sticky Sessions (Session Affinity)

### 3.1. What Is a Sticky Session?

A sticky session is a mechanism where a load balancer pins a client or group of requests to the same backend for a period of time. The load balancer may use a routing cookie it issues itself, source IP, or a hash key to choose the node.

For example, the first request goes to A. The load balancer adds a `NODE=A` cookie in the response. Subsequent requests send this cookie and are routed back to A while A remains healthy.

Sticky sessions are useful when the application has local data worth reusing, warm caches, long-lived connections, or components not yet moved to a shared store. However, authentication data and session state required to continue requests must be stored in the Spring Session shared store if reliable failover is desired.

### 3.2. Affinity via a Load-Balancer-Issued Cookie

Example HAProxy configuration illustrating a dedicated routing cookie:

```haproxy
backend spring_nodes
    balance roundrobin
    cookie NODE insert indirect nocache
    option httpchk GET /actuator/health/readiness
    server app1 10.0.1.11:8080 check cookie a
    server app2 10.0.1.12:8080 check cookie b
    server app3 10.0.1.13:8080 check cookie c
```

In this example, HAProxy inserts the `NODE` cookie to route clients to the corresponding server. This cookie is independent of Spring Session's `SESSION` cookie. Syntax and health check capabilities must be verified against your actual HAProxy version and deployment configuration.

If the affinity cookie expires or the backend is removed from the pool, the load balancer needs to select another healthy node and update the routing cookie. When the node returns, policy may resume using the old node or redistribute; that affects locality, but must not lose sessions stored in Redis/JDBC.

### 3.3. Affinity by Source IP

Some load balancers support `ip_hash` or client-IP persistence. This is simple to set up, but has limitations:

- Multiple users behind the same NAT/proxy get funneled onto a single node.
- A client's IP can change across Wi-Fi, mobile networks, or VPNs.
- An upstream reverse proxy may cause the load balancer to see only the proxy's IP unless trusted client addresses are configured properly.
- Some corporate networks aggregate many users behind a small set of public IP addresses.

Do not trust client-supplied `X-Forwarded-For` headers unless the proxy chain is well-defined and properly sanitized. Only trust headers overwritten by proxies on a trusted list.

### 3.4. Affinity Based on the Spring Session ID Cookie

A load balancer can hash the session ID cookie to keep a client on the node that served the previous request. This ties affinity to the application session, but introduces several constraints:

- When Spring Security rotates the session ID after login for session fixation protection, the cookie value changes and may hash to a different node.
- When the session cookie is deleted or expires, the request has no affinity key and must be distributed by the default algorithm.
- The load balancer must parse the cookie with the exact name, domain, and path.
- The session ID cookie is a sensitive credential; do not write the cookie value to logs or metrics.

If sticky routing is needed, it is usually better to use a separate routing cookie such as `NODE` so session ID rotation does not alter affinity. Nevertheless, a shared session store remains required so another node can take over when the old route is no longer usable.

## 4. When Are Sticky Sessions Needed When Using Spring Session?

### 4.1. Sticky Is Not Required to Preserve `HttpSession`

With `SessionRepositoryFilter` and a shared repository, every node can read the same session ID. Therefore, requests can move A → B → C without losing `HttpSession`, provided that:

- All nodes use the same Redis/database and namespace/table.
- Cookie and session ID configurations are compatible.
- Serializers, classpaths, and application versions can read session data written by other nodes.
- The session store has adequate availability and consistency.

This is Spring Session's primary capability when running across multiple instances.

### 4.2. Sticky Can Still Help with Locality

Affinity can reduce local cache misses, cut down on some shared store trips, or keep WebSocket connections on the same node. However, local caches must be treated as expendable; never store sole authentication state or uncommitted business data in node memory.

If a sticky cookie points to node A and A is removed, node B must be able to recover all necessary state from the shared store or durable data sources. If B needs an object that existed only in A's memory, the application is not yet stateless enough for failover.

### 4.3. When Should Sticky Be Disabled?

Affinity can be turned off when:

- Sessions and required state are stored in the shared store.
- Nodes have compatible configuration and artifacts.
- No critical request data relies on local memory.
- The load balancer has appropriate health checks and distribution algorithms.

Disabling sticky enables more flexible load distribution, prevents overloading a single node due to pinned clients, and simplifies failover. Test by sending consecutive requests with the same cookie across multiple nodes before applying in production.

## 5. Configuring Spring Session for Shared Nodes

### 5.1. Shared Redis

For a Servlet application, Spring Session Redis can be enabled via annotation:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(
    maxInactiveIntervalInSeconds = 1800,
    redisNamespace = "portal:session"
)
public class SessionConfiguration {
}
```

The application requires a suitable `RedisConnectionFactory`; Spring Boot can auto-configure the factory from dependencies and properties. All nodes must point to the same Redis deployment, the same database/cluster topology, and the same namespace. Never let each instance use its own local Redis.

In production, Redis needs appropriate HA configuration such as managed failover, Sentinel, or Cluster according to the chosen architecture. Verify persistence, replication lag, failover behavior, ACLs, TLS, and backup/restore. The shared store itself can become a single point of failure if deployed without redundancy.

### 5.2. Shared JDBC

For JDBC, the repository can be enabled with:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession
public class JdbcSessionConfiguration {
}
```

Nodes share the same database/schema with migrated Spring Session tables. Indexes on `SESSION_ID`, `EXPIRY_TIME`, and `PRINCIPAL_NAME` must exist according to the repository and features in use. Each node's connection pool must be factored into total database connections when scaling out.

Do not configure one node to use Redis and another to use JDBC for the same session cookie without an explicit migration/bridge layer. The two repositories do not automatically synchronize data with each other.

### 5.3. Avoid Declaring Multiple Competing Session Mechanisms

When using Spring Boot auto-configuration, verify your version and actual `spring.session.*` settings. If using `@EnableRedisHttpSession` or `@EnableJdbcHttpSession`, avoid accidentally declaring another repository/filter that causes two mechanisms to manage sessions simultaneously. Choose one repository as the source of truth per application/namespace.

### 5.4. Cross-Node Compatibility

Every node must agree on:

- Spring Session/Spring Security versions and how session attributes are serialized.
- Redis namespace or JDBC table names.
- Session cookie name, path, domain, SameSite, Secure, and HttpOnly settings.
- Default `maxInactiveInterval` and custom timeout rules.
- `IndexResolver`, principal name, and security context configuration.
- Secrets/keys needed for authentication, remember-me, or data encryption.

During a rolling deployment, old and new nodes can read/write sessions concurrently. DTOs, enums, class names, and serializers must remain backward/forward compatible while both versions run together.

## 6. Session Cookies Through Load Balancers and Reverse Proxies

### 6.1. Cookie Name and Attributes

Spring Session typically uses a dedicated session cookie such as `SESSION`. It can be customized with `CookieSerializer`:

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
        serializer.setCookieName("SESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
```

In production, session cookies should be sent over HTTPS with appropriate `Secure`, `HttpOnly`, and `SameSite` settings. If the application requires cross-site flows such as certain OIDC setups, `SameSite=None` usually must be paired with `Secure`; test actual callbacks in target browsers.

### 6.2. Reverse Proxy TLS Termination

In many systems, TLS terminates at the load balancer or ingress and internal requests are forwarded to the application over HTTP. If the application does not know the original request was HTTPS, the cookie serializer or redirects may be generated with the wrong scheme.

Configure trusted forwarded headers according to your Spring Boot/Servlet container version. Only trust `Forwarded` or `X-Forwarded-*` headers from authenticated/trusted proxies; accepting them directly from the Internet allows attackers to spoof host/scheme and affect URLs or cookies. With `useSecureCookie(true)`, the application always issues Secure cookies regardless of the internal request scheme, which fits when all public traffic enforces HTTPS.

### 6.3. Consistent Domain and Path

If nodes serve the same public host, cookies must have a consistent path and domain. Do not let one node issue a cookie for `/portal` while another issues one for `/`. During rolling deployments, cookie configuration must remain identical so the browser sends the same session ID to every node.

If multiple applications share the same domain, consider separate cookie names and paths to prevent collisions. The load balancer's `NODE` cookie also needs an appropriate domain/path, while having an independent lifecycle from `SESSION`.

## 7. Failover When a Node Stops Operating

### 7.1. Subsequent Requests Route to a Healthy Node

Suppose the previous request was handled by A and the session was saved to Redis/JDBC. A fails. The load balancer detects A is unhealthy and routes the next request to B. B reads the `SESSION` cookie, loads the session from the shared repository, and continues processing.

```mermaid
sequenceDiagram
    participant U as Browser
    participant LB as Load balancer
    participant A as Node A
    participant B as Node B
    participant R as Redis/JDBC
    U->>LB: Request 1 + SESSION
    LB->>A: Select node A
    A->>R: Load/update session
    R-->>A: Session state
    A-->>U: Response 1
    Note over A: Node A fails
    U->>LB: Request 2 + SESSION
    LB->>B: Select node B (A unhealthy)
    B->>R: Load same session ID
    R-->>B: Saved session state
    B-->>U: Response 2
```

The prerequisite is that the prior request committed/saved the session to the shared store before the node failed. Data residing only in A's memory or unflushed changes may be lost.

### 7.2. In-Flight Requests Are Not Guaranteed to Fail Over Transparently

Load balancers typically cannot transparently transfer an in-flight request mid-execution from node A to node B. If A dies mid-request, the client may receive a connection reset or timeout. The client may retry the request, so the application must handle the possibility that the first request partially executed or already committed business state.

For GET or idempotent operations, retries are generally straightforward. For POST payment, order creation, or data mutation requests, use idempotency keys and transactions to avoid double execution. Do not configure the load balancer to auto-retry every request blindly without evaluating request semantics.

### 7.3. Session Save and Commit Timing

Spring Session typically writes session changes to the repository at the end of the request lifecycle according to the configured flush/save mode. If a node stops before the session is saved, that request's session changes may not reach the shared store. Critical business operations must be committed to dedicated business databases/services; the session is not the place for durable transaction state.

Never store payment outcomes or authoritative order state solely inside `HttpSession`. Sessions fit navigation data and transient state; the business source of truth must reside in a durable data store.

### 7.4. The Session Store Also Needs HA

If all application nodes are healthy but the shared Redis/JDBC store goes down, every node can simultaneously fail to read/write sessions. Spring Session does not automatically make Redis or the database highly available.

The design should account for:

- Redis Sentinel/Cluster or a managed service with failover.
- JDBC database HA, connection pools, timeouts, and failover endpoints.
- Backup/restore and disaster recovery capabilities.
- Policy when the store is temporarily unavailable: fail closed for authentication.
- Monitoring latency, error rates, connection counts, and replication/failover.

Do not silently fall back to local in-memory sessions when the shared store fails. That creates divergent sessions across nodes and can cause security flaws or unpredictable state.

## 8. Graceful Shutdown and Node Draining

### 8.1. Why Is Draining Needed?

When deploying a new version or performing node maintenance, stop accepting new requests before terminating the process. Stopping abruptly can cut off in-flight requests and return errors to clients.

The typical procedure includes:

1. Mark the instance not ready or put the backend into drain state.
2. Have the load balancer stop sending new requests to the node.
3. Allow in-flight requests to complete within the drain timeout.
4. Close connections and stop the application.
5. Deploy/restart and wait for readiness to pass before receiving traffic again.

### 8.2. Sticky Clients During Drain

If nodes use affinity cookies, verify how your load balancer handles routing cookies when a server is draining. Some configurations continue routing already-sticky requests to the draining node; others shift them to another backend. Rules must be verified with the load balancer product.

With a shared session store, shifting clients to another node remains safe for sessions as long as all changes have been saved. For WebSockets or long-lived connections, the drain process should send close/reconnect signals or allow an appropriate connection timeout.

### 8.3. Rolling Deployments and Schema Compatibility

While old and new version nodes run side by side, both access the session store. Keep serializers, session attribute names, cookies, and schemas compatible. For database migrations, use an expand/contract strategy: add new structures first, deploy compatible code, switch writers/readers, and only then drop old structures.

Do not change the Redis namespace or JDBC table name between two versions without a migration plan. If each version writes to a different namespace, active sessions may not be found by the other nodes.

## 9. Session Affinity and Session Fixation

### 9.1. Session IDs Can Change After Authentication

Spring Security protects against session fixation by changing the session ID after login or privilege escalation, depending on the Servlet container and session authentication strategy. Spring Session supports updating the ID in the repository, and the new cookie is sent to the browser.

If the load balancer uses the `SESSION` cookie to pick nodes, the new session ID can change the route hash. The client may switch nodes after login. With a shared store, this switch does not break the session; in applications still holding local state, it can cause errors.

### 9.2. Use a Separate Routing Cookie

If you need to preserve affinity across session ID rotation, use an independent routing cookie issued by the load balancer, such as `NODE`. A routing cookie should not contain session credentials and should not be used for authentication. When a node fails, the load balancer can switch the routing cookie without having to alter the session ID.

### 9.3. Do Not Log Cookies

Load balancer access logs and application logs should not record `SESSION` cookie values. If request correlation is needed, use a request ID or a controlled one-way fingerprint; never put raw session IDs into metric labels, as they are both sensitive and create huge cardinality.

## 10. Off-Session Data and WebSockets

### 10.1. Avoid State Held Only in Node Memory

A shared session store shares only data that the application actually stores in the session. Static variables, mutable singletons, local caches, scheduled job state, and temporary files remain local to each node.

If request B needs data created in A's memory, move that data to a shared database/cache or design it to be recomputed. Do not rely on sticky sessions as a long-term guarantee for important data.

### 10.2. WebSockets and Long-Lived Connections

Once a WebSocket handshake succeeds, the TCP connection typically remains bound to one node until closed. Spring Session can share HTTP/WebSession state, but it does not migrate an open WebSocket connection to another node.

When a node dies, clients must reconnect to a healthy node and re-authenticate using their valid cookie/session. If the application needs to broadcast messages to sockets across all nodes, use a broker or appropriate pub/sub mechanism; do not assume the session store distributes WebSocket messages.

## 11. Testing Load Balancing and Failover

### 11.1. Non-Sticky Testing

1. Run at least two Spring Session instances sharing Redis/JDBC.
2. Disable affinity on the load balancer and use round robin.
3. Send a login request and capture the `SESSION` cookie.
4. Send multiple subsequent requests and verify different nodes handle them.
5. Every node must read the same principal and session attributes.
6. Verify the session ID and authentication do not change unexpectedly outside intended security operations.

In a test environment, you can add an `X-Node-Id` response header to identify which node handled a request. Do not use this header as a security signal or expose production topology.

### 11.2. Sticky Cookie Testing

1. Enable a dedicated `NODE` affinity cookie.
2. Send the first request and verify the load balancer issues the routing cookie.
3. Send multiple requests with both `NODE` and `SESSION`; verify routing stays pinned while the node is healthy.
4. Remove only `NODE`; verify the load balancer can select another node and the session still works.
5. Remove `SESSION`; verify the user no longer has an authenticated session even while `NODE` remains present.

This test proves the two cookies serve distinct roles.

### 11.3. Node Failover Testing

1. Log in and create session data on node A.
2. Wait for the response to complete so the session is persisted.
3. Stop A or make its readiness probe fail.
4. Send the next request with the existing cookie.
5. Verify the load balancer picks B/C and the repository loads the session.
6. Verify protected endpoints still work.
7. Test again by killing A mid-request; confirm the client handles timeouts/retries safely and business actions are not executed twice.

### 11.4. Shared Store Failure Testing

Disconnect Redis/JDBC in a test environment. Verify the application returns controlled errors, does not fall back to local in-memory sessions, and does not grant a default Authentication. Restore the store and verify previously saved sessions can still be loaded.

### 11.5. Rolling Deployment Testing

Run old and new version nodes simultaneously:

- V1 creates a session; V2 can read it.
- V2 updates an attribute; V1 can read it while V1 still receives requests.
- Rotate the session ID after authentication and verify the new cookie is shared.
- Drain V1, bring V2 up to readiness, and shift traffic.
- Verify existing sessions survive throughout the rollout window.

## 12. Operational Monitoring

Metrics to track:

| Category | Metric/Log | Purpose |
|---|---|---|
| Load balancer | Request count, active connections, 4xx/5xx by backend | Detect skewed distribution or failing nodes |
| Health | Readiness/liveness, time to detect backend down | Evaluate failover detection |
| Session store | Redis latency/command errors or JDBC query latency/pool usage | Detect session store bottlenecks |
| Session behavior | Session lookup misses, serialization failures, invalidation count | Detect inconsistent node configuration |
| Node | CPU, heap, GC, thread/event-loop saturation | Detect an overloaded node |
| Affinity | Request ratio by routing cookie and client node switches | Evaluate sticky routing and failover |
| Deploy | Drain duration, in-flight requests, restart count | Control rolling deployments |

Do not attach raw session IDs or user IDs to metric labels. Use low-cardinality labels such as application, environment, backend node, and outcome. Logs should carry correlation/request IDs to link events across the load balancer and application nodes.

## 13. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Users get logged out when requests hit another node | Sessions still stored in local memory or nodes use different repositories | Enable a Spring Session shared store and verify namespace/database |
| Sticky works, but a node crash loses sessions | Only local sessions exist without a shared store | Store sessions in shared Redis/JDBC |
| `NODE` cookie present, yet backend does not exist | Routing cookie points to a down node | Configure the LB to drop broken routes and pick a healthy backend |
| All requests funnel to a single node | IP affinity behind NAT or routing cookie not updated | Check algorithm, cookies, and client distribution |
| Redirected to another node after login and fails | Affinity relies on rotated session ID or unshared local state | Use a separate routing cookie or eliminate local state |
| Cookie not sent over HTTPS/proxy | Incorrect Secure, SameSite, Domain, Path, or forwarded headers | Inspect `Set-Cookie` and browser devtools |
| New node cannot read sessions written by old node | Incompatible serializer or class/attribute changes | Deploy compatible readers before new writers |
| Failover causes POST to run twice | Load balancer/client retried after lost response | Use idempotency keys and business transactions |
| Draining node keeps receiving new requests | Readiness and LB drain out of sync | Check health endpoint and backend state |
| Redis/JDBC outage breaks sessions across all nodes | Shared store is a common dependency without sufficient HA | Design HA, timeouts, alerts, and fail-closed policy |
| WebSocket drops when a node dies | Socket connection is bound to the stopped node | Have clients reconnect, re-authenticate, and use a broker if needed |

## 14. Multi-Node Deployment Workflow

1. Choose Redis or JDBC as the shared session repository and deploy it with appropriate HA.
2. Configure all nodes to use the same repository, namespace/schema, serializer, and timeout.
3. Configure a consistent `SESSION` cookie protected with HTTPS, HttpOnly, and appropriate SameSite settings.
4. Pick a load balancing algorithm based on workload; start with round robin/least connections if affinity is unnecessary.
5. If sticky sessions are required, use a separate routing cookie and verify behavior when a backend goes down.
6. Configure readiness/liveness probes and load balancer health checks.
7. Ensure any state needed for subsequent requests is kept in the shared store or a durable data source.
8. Design graceful draining and rolling deployments with compatible serializers/schemas.
9. Use idempotency for operations with side effects when clients/LBs might retry after failover.
10. Test cross-node requests, node crashes, shared store outages, cookie affinity, and session ID rotation.
11. Monitor latency, error rates, session lookups, connection pools, and backend distribution.

Spring Session allows every instance to read the same session from Redis or JDBC, enabling the load balancer to route requests across nodes without depending on sticky sessions. Sticky routing is merely an optional locality optimization; the load balancer's routing cookie is independent of the application's session cookie. For failover to work reliably, you need an HA shared store, compatible node configuration, health checks, graceful draining, and tests covering both in-flight requests and post-failure retries.

## References

- [Spring Session — HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Spring Session — Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC Configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Session API — SessionRepositoryFilter](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/SessionRepositoryFilter.html)
- [Spring Boot — Actuator Endpoints and Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [HAProxy Configuration Manual — Persistence and Cookie](https://docs.haproxy.org/)
