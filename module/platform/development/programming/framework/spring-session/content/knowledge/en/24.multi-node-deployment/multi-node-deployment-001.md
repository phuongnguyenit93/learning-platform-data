# Sharing a Session Store Across Application Instances

When a Spring application is deployed across multiple instances behind a load balancer, each request can be routed to a different instance. If sessions reside only in the servlet container's memory, the instance receiving the next request may not find the login state or session data created on the previous instance. Spring Session solves this problem by storing sessions in a shared store such as Redis or JDBC so every instance can read and update them.

The goal is for sessions to have a lifecycle independent of any single application process. Instance A can create a session, instance B can read that session, and instance C can handle the subsequent request while still receiving the same state. This enables horizontal scaling, rolling deployments, and replacing failed instances without forcing users to log in again just because a request landed on a different machine.

## 1. Why Do Multiple Instances Need a Shared Session Store?

In a single-instance deployment, the servlet container typically keeps sessions in the memory of the process itself. This approach is simple, but it creates an instance dependency:

- A user logs in through instance A, and the session is stored in A's RAM.
- The load balancer routes the next request to instance B.
- B does not have the session in its local memory, so it cannot restore the login state.
- The user may appear logged out or observe inconsistent application state.

Sticky sessions can be configured so the load balancer tries to route a user back to the same instance. However, sticky routing does not fully handle instance failures, restarts, rolling deployments, or the need to access sessions from tasks running on other instances.

With Spring Session, the application uses a SessionRepository instead of local session memory. Instances connect together to an external repository. The session ID is still sent by the client, typically via a cookie; the session data is loaded from the shared store.

## 2. Overall Architecture

A typical deployment includes a load balancer, multiple Spring instances, and a shared session store:

~~~mermaid
flowchart TD
    C["Browser / API client"] --> LB["Load balancer"]
    LB --> A["Spring instance A"]
    LB --> B["Spring instance B"]
    LB --> D["Spring instance C"]
    A --> F["SessionRepositoryFilter"]
    B --> G["SessionRepositoryFilter"]
    D --> H["SessionRepositoryFilter"]
    F --> R[("Shared SessionRepository<br/>Redis or JDBC")]
    G --> R
    H --> R
    R --> A
    R --> B
    R --> D
~~~

Processing flow:

1. The client sends a cookie or header containing the session ID to the load balancer.
2. The load balancer forwards the request to any instance.
3. SessionRepositoryFilter reads the session ID via HttpSessionIdResolver.
4. The filter uses SessionRepository to load the session from the shared store.
5. Controllers, services, and Spring Security interact with HttpSession as usual.
6. When the request finishes, the filter saves the required changes to the repository and updates the identifier in the response if it changed.
7. Subsequent requests can go to a different instance and load the same session from the shared store.

Spring Session preserves the familiar HttpSession API for Servlet applications. Storage is swapped underneath; controllers do not need to call Redis or SQL directly to manage individual session attributes.

## 3. Requirements for Every Instance to Use the Same Session

Simply configuring the same backend type is not enough. All instances must agree on the details that determine how a session is located, read, decoded, and updated:

- The same Redis deployment or the same database/schema.
- The same namespace or session table name.
- The same cookie name, Path, Domain, and SameSite policy if using cookies.
- The same header name if using HeaderHttpSessionIdResolver.
- The same timeout and expiration enforcement behavior.
- The same serializer or compatible data format.
- The same principal index configuration if looking up sessions by user is needed.
- The same handling of session fixation, logout, and security context.
- Compatible Spring Session versions during deployment rollouts.

If one instance uses a different Redis namespace, it will not find the session even when connected to the same Redis server. If the cookie name or Domain differs, the client may send different identifiers to different instances. If serializers differ, one instance may write data that another instance cannot read.

Manage these values through shared configuration, environment variables, or a configuration management system. Avoid leaving each replica with an independent configuration file edited manually.

## 4. Configuring Spring Session with Redis

Redis is often suitable when fast session access is required and operating a separate distributed data service is feasible. The application needs the Spring Session Data Redis dependency and a Redis client compatible with the Spring Boot/Spring Session version.

Configuration example:

~~~yaml
spring:
  session:
    store-type: redis
    timeout: 30m
    redis:
      namespace: shop:session
      flush-mode: on-save
      save-mode: on-set-attribute
  data:
    redis:
      host: redis.internal
      port: 6379
      ssl:
        enabled: true
~~~

Property names and TLS configuration structure may vary by Spring Boot version; use the configuration supported by your project version's documentation. Do not put passwords or secrets into committed configuration files. Retrieve credentials from a secret manager or protected environment variables.

In many Spring Boot applications, auto-configuration creates a Redis-backed SessionRepository when the appropriate dependencies and settings are present. For manual configuration, Spring Session provides annotations such as EnableRedisHttpSession. Pick one clear configuration approach and avoid creating multiple competing repositories or filters at the same time.

The namespace separates an application's session data from other applications sharing the same Redis instance. Every instance of the same application must use the same namespace. Other applications should use their own namespaces to avoid key, expiration configuration, and data type collisions.

### Redis Deployment and HA

The Redis store should be deployed with appropriate availability. Depending on requirements, the system can use managed Redis, Sentinel, or Redis Cluster. Verify that the Spring Data Redis client and Spring Session version are compatible with that topology.

A Redis replica or cluster does not automatically guarantee zero data loss across all failure modes. Understand the replication, failover, persistence, backup, and consistency policies of the service in use. If Redis loses session data, users may have to log in again; no sticky session configuration can recover data lost from the shared store.

## 5. Configuring Spring Session with JDBC

JDBC fits when an organization wants to store sessions in an existing relational database or needs to manage schemas and backups using database workflows. The application needs the Spring Session JDBC dependency and a configured DataSource.

Example:

~~~yaml
spring:
  session:
    store-type: jdbc
    timeout: 30m
    jdbc:
      initialize-schema: never
      table-name: SPRING_SESSION
  datasource:
    url: jdbc:postgresql://db.internal:5432/app
    username: app_session
    password: <secret-from-environment>
~~~

In production, manage the schema with Flyway, Liquibase, or your organization's migration workflow. Use the template schema matching your Spring Session version; when renaming tables, update all related tables and structures completely. The runtime account should only have the permissions needed to read, write, and delete sessions.

Every instance must use the same database, schema, and table name. If a node points to a read-only database replica, a different database, or a separate schema, sessions will not be shared properly.

JDBC provides transactions and durability according to database capabilities, though session reads and writes still generate queries. Measure connection pool usage, write counts, query latency, indexes, and cleanup jobs before choosing JDBC for high-traffic workloads.

## 6. Cookies and Session Identifiers Must Be Consistent

In the cookie model, the browser sends the session ID based on domain, path, and cookie attributes. Spring Session typically uses a cookie resolver to read and write the ID. All instances serving the same application must understand the same cookie.

Example shared cookie configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
class SharedSessionCookieConfiguration {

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
~~~

This example assumes the application is accessed over HTTPS and cookies are used within the same site. For cross-site frontends, evaluate SameSite=None with Secure, CORS credentials, and CSRF protection. Do not enable a different cookie policy on individual instances.

If using HeaderHttpSessionIdResolver for API clients, every instance must also use the same header name and the same rules for writing/clearing the identifier. The client must send the header on every request requiring a session and must clear the ID upon receiving a logout or expiration signal.

Do not use both a cookie resolver and a header resolver simultaneously without clear precedence rules. A request hitting node A could be interpreted differently from a request hitting node B if the two nodes choose different session ID sources.

## 7. Load Balancing and Sticky Sessions

Once sessions are stored in a shared repository, requests can be routed to any compatible instance. Sticky sessions are no longer required for HttpSession correctness.

Sticky sessions may still be used as an optimization to reduce repository reads or keep certain local connection state. However:

- Do not rely on sticky routing as a replacement for a shared repository.
- When an instance restarts or loses connectivity, requests must still be handled by other nodes.
- Do not store critical authentication state solely in a single instance's RAM.
- If using a local session cache, understand invalidation and cross-node consistency.

For the load balancer, enable WebSocket support if the application has WebSocket endpoints and configure appropriate timeouts. Also check forwarded headers, HTTPS termination, and cookie Domain/Path when running behind a reverse proxy.

## 8. Request Lifecycle and Saving Sessions Across Nodes

SessionRepositoryFilter is the component that bridges the Servlet API and the repository. The filter must be registered in the right order before security filters and application filters that use HttpSession. Spring Boot and Spring Session normally manage registration order when using appropriate auto-configuration.

During a request:

1. The filter reads the session ID from the cookie/header.
2. The repository loads the session if the ID is valid and not expired.
3. The application reads or updates attributes via HttpSession.
4. The filter persists changes according to the flush/save mode and repository contract.
5. The resolver updates the cookie/header if a new session was created, the ID changed, or the session was invalidated.

You do not need to call Redis or SQL manually inside controllers to save each session attribute. Manual writes can leave data inconsistent with the repository and bypass Spring Session's lifecycle mechanisms.

If a request only reads the session, write counts can differ from a request that updates attributes. FlushMode and SaveMode determine when and how much is written; configuration must be consistent across all instances.

## 9. Timeouts and Expiration in a Shared Store

Sessions typically have an idle timeout. When not accessed within that duration, the session expires and is no longer considered valid. Spring Session records the last accessed time and coordinates with the backend to enforce expiration.

With Redis, the repository manages TTL and auxiliary keys according to its implementation. With JDBC, the repository checks expiration timestamps and can remove expired records via a cleanup job. Do not set a Redis-layer TTL or SQL job interval shorter than the application's session timeout.

Instances must use a uniform timeout. If node A sets a 30-minute timeout while node B sets 10 minutes, routing requests across nodes can produce unpredictable behavior. Environment-specific timeout configuration should be centrally managed.

Distinguish between:

- Idle timeout: the maximum time a session can go without being accessed.
- Absolute lifetime: the maximum total time since login, regardless of activity.
- Cookie Max-Age/Expires: how long the browser retains the cookie.
- Backend TTL/cleanup: how long data is kept or when it is purged in Redis/JDBC.

If an absolute lifetime is needed, store the authentication timestamp separately and check it in the security layer. Do not use idle timeout as an absolute limit.

## 10. Concurrent Session Updates from Multiple Instances

When multiple requests share a session, they can be processed concurrently on different nodes. For example, two tabs read the same cart value, each adds an item, and both write it back. If both update from the same stale state, the second write can overwrite the first request's changes.

A shared repository does not automatically turn every operation on session attributes into an atomic business transaction. FlushMode and SaveMode control when and what is saved, but they do not replace locking or atomic updates for contended data.

Principles:

- Only store small, temporary, low-contention data in the session.
- Do not use the session for monetary balances, inventory counts, or order states that require accuracy under concurrent updates.
- Important business data should live in a database/service with transactions or optimistic locking.
- For mutable objects in the session, update them explicitly and re-set the attribute when required by SaveMode.
- Test concurrent requests across two instances to detect lost updates.

If you need to limit the number of sessions per principal, querying the index and then creating a new session can race when two logins occur at the same time. Use coordination or re-verify after creation; do not assume an index read followed by a session write is atomic.

## 11. Session Fixation, Login, and Logout Across Multiple Nodes

After login, Spring Security can change the session ID as part of session fixation protection. The new session ID must be saved and shared through the repository so subsequent requests on other nodes remain valid.

Logging out through Spring Security or HttpSession.invalidate() must delete the session in the shared store. When one node revokes a session, subsequent requests to other nodes must be rejected because the repository no longer holds a valid session.

To log out across all devices, look up sessions by principal and revoke each session through the repository API. If you also need to prevent new sessions from being created concurrently, use an authentication version/session generation or an account-level revocation state.

Do not merely delete the cookie in the browser. Deleting the cookie does not remove the server-side session. Conversely, deleting the session in the repository cannot immediately remove cookies sitting on other devices; those devices will either receive a response update or see the old ID rejected on their next request.

## 12. Rolling Deployments and Data Compatibility

During a rolling deployment, old and new application versions can access the repository simultaneously for a period of time. Therefore, a session written by one version can be read by the other version.

Common risks:

- A class or DTO stored in the session changes its package, name, or structure.
- A new serializer cannot read data written in the old format.
- An enum or attribute type changes.
- One node uses a different SaveMode/FlushMode than the remaining nodes.
- Cookie name, namespace, or principal resolver changes between releases.

Store small, stable DTOs and avoid storing ORM entities or object graphs tied to many internal classes directly. When changing the session format, design backward compatibility during rollout, wait for old sessions to expire, or use a planned migration/new namespace.

Before deploying a new version, test its ability to read data written by the previous version. If a rollback might be needed, verify the reverse direction as well: whether the old version can read data updated by the new version.

## 13. Handling Instance Failures and Session Store Failures

A shared session store helps the application survive the failure of a web instance, but the session store becomes a critical component on the request processing path.

| Incident | Expected Behavior | What to Check |
| --- | --- | --- |
| Instance A stops | Load balancer routes requests to B; B loads the session from the repository | Health checks, B's connectivity to the store, and cookies |
| Instance restarts | Sessions persist as long as the store remains healthy | No critical session state stored in RAM |
| Temporary Redis/JDBC disconnect | Requests requiring a session may fail or be unable to authenticate | Timeouts, bounded retries, circuit breakers, and alerts |
| Redis failover | Client reconnects to a valid endpoint; brief interruption may occur | Topology, reconnect, replication, and durability |
| Database overload | Session reads/writes slow down or time out | Connection pool, query latency, and cleanup load |
| One node misconfigured namespace | That node cannot find sessions from other nodes | Compare runtime configuration across replicas |

For authentication features, do not fail open by treating a repository error as a new anonymous session and continuing to allow protected operations. When the session cannot be verified, the application should reject protected requests or return a controlled error.

Do not retry session writes indefinitely. Retries must be bounded and aligned with whether the operation is safe to repeat. Monitor repository errors to distinguish a missing session from an unreachable backend.

## 14. Securing a Shared Session Store

The session store holds authentication state and may contain personal data. Any node with repository access can read or modify session state. Protect both the backend and the transport path:

- Use TLS between the application and Redis/database when supported by the infrastructure.
- Use authentication and least-privilege ACLs per application.
- Place Redis/databases on a private network; do not expose them directly to the Internet.
- Separate namespaces or schemas between applications.
- Do not log cookies, session IDs, or full session attributes.
- Use HttpOnly, Secure, and appropriate SameSite cookie flags.
- Maintain CSRF protection if browsers authenticate via cookies.
- Restrict access to the session store from admin tools and development environments.
- Protect backups, snapshots, and dumps because they may contain session data.

Do not rely on a namespace as the sole security boundary. ACLs and database permissions must prevent unrelated applications from reading or writing another application's session data.

## 15. Operational Monitoring

Monitor both the application and the session store:

- Active session count and session creation/deletion rates.
- Rate of requests with missing sessions and unexpected re-login prompts.
- Repository read/write latency.
- Redis memory, evictions, connections, replication lag, or cluster health.
- JDBC connection pool usage, query latency, lock contention, and session table size.
- Number of expired sessions and cleanup duration.
- Serialization/deserialization errors.
- Configuration drift across replicas.

Set alerts for repository unavailability, connection pool exhaustion, Redis memory pressure, abnormal replication/failover events, and sudden spikes in session misses. Do not log session IDs for investigation; use request correlation IDs and protected principal identifiers.

## 16. Testing Session Sharing Across Instances

The most important test is proving that a session created on one node can be read and updated on another node.

| Scenario | Execution | Expected Result to Verify |
| --- | --- | --- |
| Log in on A, read on B | Send login request to A, keep the cookie, then send a request to B | B receives the correct principal and session attributes |
| Update on B, read on A | B modifies an attribute; A reads it on the next request | The change is persisted according to the repository |
| Log out on A, request to B | Invalidate the session on A, then send the old cookie to B | B rejects the old session |
| No sticky session | Alternate requests across A, B, and C | The user retains state throughout the request sequence |
| Instance crash | Stop the handling node after the session is saved | Remaining nodes continue reading the session |
| Backend outage | Disconnect Redis/database in the test | Protected requests fail closed with observable errors |
| Timeout | Wait past the idle timeout | The session expires across all instances |
| Concurrent update | Two nodes update the same session | Lost updates are detected and handled as designed |
| Rolling deployment | Old and new versions read sessions concurrently | Serializers and configurations are compatible |
| Cookie/header mismatch | Intentionally configure different resolvers in a test | The test catches that a node cannot read the identifier |

Prefer Testcontainers or integration environments with a real Redis/database instance. Mocking SessionRepository only tests application logic and does not prove that serialization, TTL, failover, or data sharing actually work.

## 17. Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Users get logged out when requests switch nodes | Instances use different repositories or namespaces | Synchronize store, namespace, and configuration |
| Only some nodes can read the session | A node uses the wrong cookie resolver, serializer, or database schema | Compare runtime configuration across replicas |
| Sessions are lost on web instance restart | Application is still using local in-memory sessions | Verify the Spring Session repository and filter are active |
| Logout on node A, yet node B still accepts the session | Deletion did not reach the shared store or node B uses another store | Check repository endpoint, namespace, and local caches |
| Inconsistent session expiration | Timeout or TTL differs across nodes | Centralize timeout configuration and test backend expiration |
| Attributes lost during parallel requests | Lost update from both writing stale state | Move contended data into a store with transactions/locking |
| Deserialization errors after rollout | Incompatible classes/serializers between versions | Keep formats compatible and plan migrations |
| Latency increase after disabling sticky routing | Higher repository load or undersized pool | Measure latency, tune the store and connection pool |

When diagnosing, record which node handled the request, which repository it used, which namespace/schema it targeted, and which resolver ran. Compare the actual runtime-bound configuration values rather than looking only at source config files.

## 18. Multi-Instance Deployment Checklist

- [ ] Choose Redis or JDBC based on latency, durability, operational, and load requirements.
- [ ] Use Spring Session dependencies compatible with Spring Boot/Spring Security.
- [ ] Ensure every instance uses the same repository, namespace/schema, and serializer.
- [ ] Align cookie name, Path, Domain, Secure, HttpOnly, SameSite, or header resolver settings.
- [ ] Set consistent timeouts and expiration rules.
- [ ] Verify SessionRepositoryFilter is registered in the proper order.
- [ ] Do not depend on sticky sessions for session correctness.
- [ ] Verify logout, session fixation handling, and remote session revocation.
- [ ] Test concurrent updates and data compatibility for rolling deployments.
- [ ] Design HA, backups, network security, and access control for Redis/databases.
- [ ] Configure alerts for repository errors, latency, memory/connection pools, and session expiration.
- [ ] Test application node and backend failover before going to production.

Sharing a session store allows Spring instances to operate as an interchangeable pool of request handlers. The core requirement is that every instance reads from and writes to a single repository with compatible cookie/header settings, namespace, timeout, and serialization. Combined with non-sticky testing, concurrent-update handling, compatible deployments, and backend monitoring, Spring Session keeps user state stable in horizontally scaled environments.
