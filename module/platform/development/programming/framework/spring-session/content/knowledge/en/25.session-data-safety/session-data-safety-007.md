# Environment Isolation, Namespaces, and Session Storage Resource Limits

Spring Session allows multiple application instances to share HttpSession state via Redis or JDBC. While this sharing enables subsequent requests to restore a session even when handled by another node, it also creates strict isolation requirements: development data must never mix with staging or production; two applications must never accidentally read the same namespace; one tenant must never see another tenant's sessions; and the session store must enforce resource limits so it cannot destabilize the wider system.

Session isolation is more than just changing a cookie name. It requires combining infrastructure boundaries, access permissions, namespaces or schemas, cookie configuration, TTL policies, data size limits, concurrent session limits, and capacity monitoring. Namespaces partition keys or tables; they do not establish a security boundary on their own if all applications still share credentials with permission to read the entire store.

This lesson focuses on Servlet applications using Spring Session with Redis or JDBC. Configuration examples should be checked against your project's Spring Boot/Spring Session versions, especially when mixing auto-configuration or annotation configuration.

## 1. Why Isolate Session Data?

Sessions commonly hold security-sensitive state: SecurityContext, authentication details, CSRF tokens, shopping cart contents, workflow progress, and other temporary attributes. When multiple environments or applications share a storage pool without partitioning, incidents can occur:

- One application reads sessions created by another application.
- Test data appears in production.
- A new deployment deserializes a session using an incompatible class or format.
- One tenant accesses another tenant's state due to an authorization or lookup bug.
- A test environment accidentally deletes active environment sessions.
- One application exhausts Redis RAM or JDBC connection pools needed by another application.
- One environment's cleanup job touches another environment's session tables.

High-entropy session IDs make identifiers hard to guess, yet they do not replace isolation. If a cookie leaks, shared namespaces or overly broad credentials expand the blast radius. Systems must be designed so a misconfiguration or operational mistake affects only the intended application and environment.

## 2. Isolation Layers That Should Work Together

A sound model combines multiple independent layers:

| Layer | Goal | Example |
|---|---|---|
| Infrastructure | Separate blast radius and resource load | Dedicated Redis, dedicated database, network policies |
| Credentials | Restrict read/write permissions | Per-environment Redis ACLs, database users |
| Namespace/schema | Partition data | orders:prod:sessions, schema app_prod |
| Cookies | Prevent browser from sending credentials to wrong app | Distinct cookie name, Domain, and Path |
| Application | Restrict access by principal/tenant | Authorization by tenant ID |
| Versioning | Manage format changes | Compatible serializers during rolling deploys |
| Resources | Prevent a single client from consuming excessive capacity | TTL, attribute quotas, concurrent session limits |
| Operations | Detect abnormal growth | Metrics, alerts, cleanup, and runbooks |

Not every system needs a separate Redis or database for every single application. However, production and non-production should have clear infrastructure/credential boundaries. When sharing a cluster, enforce separate namespaces, strict ACLs, separate schemas/tables, and controlled change workflows.

## 3. Isolating Environments: Dev, Test, Staging, and Production

Each environment should have an independent session configuration. For example, an e-commerce application might use these namespaces:

- shop:dev:spring-session
- shop:test:spring-session
- shop:staging:spring-session
- shop:prod:spring-session

With JDBC, use separate databases or schemas, or at minimum separate table names per environment. Dev credentials must never have access to production schemas.

Spring Boot Redis configuration example:

~~~yaml
spring:
  session:
    store-type: redis
    timeout: 30m
    redis:
      namespace: shop:prod:spring-session
  data:
    redis:
      host: redis-prod.internal
      port: 6379
~~~

The hostname is illustrative only. Each environment must receive its endpoints and secrets from deployment configuration or a secret manager. Never commit production passwords into configuration files in the repository.

With Java configuration, the namespace can be set on the annotation:

~~~java
@Configuration
@EnableRedisHttpSession(
    redisNamespace = "shop:prod:spring-session",
    maxInactiveIntervalInSeconds = 1800
)
public class SessionConfiguration {
}
~~~

Do not combine annotations and auto-configuration in ways that instantiate two competing SessionRepositoryFilters or repositories. Pick one clear configuration style and verify the actual beans in the application context.

## 4. What Does a Redis Namespace Do?

Spring Session Redis uses a namespace to prefix the keys managed by the repository. Spring Session Redis's default namespace is typically spring:session. When multiple applications share a Redis instance, leaving the default namespace unchanged can cause them to hit the same keyspace if session IDs collide or one application learns an ID belonging to another.

Setting a distinct namespace per application and environment partitions keys:

~~~java
@EnableRedisHttpSession(redisNamespace = "billing:prod:spring-session")
class BillingSessionConfiguration {
}
~~~

A namespace should:

- Remain stable across backward-compatible deployments.
- Distinguish environment and application.
- Contain no user data or values taken directly from requests.
- Follow a centrally governed naming convention.
- Be configured identically across all instances in the same application cluster.

Do not embed build versions in the namespace by default. If every release uses a new namespace, all existing sessions become unfindable after traffic shifts, logging out users en masse. Change the namespace only when intentionally creating a fresh session space and either accepting invalidation of prior sessions or executing a migration plan.

## 5. Namespaces Are Not Security Boundaries

A namespace is primarily a key-partitioning convention. If every application shares a Redis credential permitted to run GET, SET, and DEL across the entire keyspace, a bug in one application can still read or delete another application's data.

For stronger isolation, pair namespaces with:

- Dedicated Redis ACL users restricting commands and key patterns appropriately.
- Network policies permitting only required workloads to connect to Redis.
- Separate credentials for production and non-production.
- Dedicated Redis instances/clusters when security requirements or blast radius demand it.
- Auditing and managed secret rotation.
- Never granting Redis administrative privileges to application users.

When defining ACL key patterns, inspect the exact keys created by your Spring Session version, including session, expiration, and index keys. Do not guess patterns and push to production; overly narrow patterns can break session events or indexes, while overly broad patterns defeat access control.

When strict isolation is required, a dedicated Redis instance or cluster is far easier to verify than relying solely on prefixes.

## 6. Redis Database Indexes and Redis Cluster

Standalone Redis supports multiple logical database indexes, yet they still share the same process and resources. Logical DBs do not provide strong isolation for RAM, CPU, eviction, persistence, or access control like separate instances do.

Redis Cluster only supports database index 0. Never rely on SELECT to separate environments in Redis Cluster; use key namespaces and ACLs or dedicated clusters.

A practical rule:

| Deployment Type | Recommended Partitioning |
|---|---|
| Small standalone Redis | Dedicated namespace; logical DBs may add partitioning but do not replace ACLs |
| Redis Sentinel | Dedicated namespace, credentials, and topology per environment |
| Redis Cluster | Namespace/key prefix and ACLs; dedicated cluster when strong isolation is needed |
| Redis shared across many workloads | Consider a dedicated session instance to prevent cross-workload eviction/load |

Never treat a logical DB index as production protection against FLUSHALL, memory exhaustion, or global Redis process misconfigurations.

## 7. Isolating Spring Session JDBC

With JDBC, Spring Session creates and uses session and attribute tables. The standard schema typically includes SPRING_SESSION and SPRING_SESSION_ATTRIBUTES. If multiple applications or environments share a database without partitioning, table name collisions and accidental cleanup become significant risks.

You can specify a custom table name:

~~~java
@Configuration
@EnableJdbcHttpSession(
    tableName = "SHOP_PROD_SESSION",
    maxInactiveIntervalInSeconds = 1800
)
public class JdbcSessionConfiguration {
}
~~~

The attributes table name is conventionally derived from the repository's session table name. When changing the table name, create the schema using the corresponding script and verify the attributes table, indexes, and foreign keys if your database uses them.

With Spring Boot, the table name may be configured via spring.session.jdbc.table-name depending on the version. Check configuration metadata for your exact release instead of copying properties from another Boot line.

JDBC isolation levels:

1. Dedicated database per environment.
2. Dedicated schema per application/environment.
3. Dedicated table names when database/schema separation is impossible.
4. Database users granted privileges solely on the required schema/tables.

A distinct table prefix does not replace database access control. If the application user can still SELECT across the whole schema, the application can still query another application's sessions via SQL.

## 8. Schema Migrations and Database Privileges

Spring Session JDBC depends on an exact schema. During deployment, manage schemas using migrations or controlled database deployment pipelines.

Verify that:

- Session and attributes tables exist with exact names.
- Column types match the Spring Session version's scripts.
- Indexes on session IDs and expiry support queries and cleanup.
- SELECT/INSERT/UPDATE/DELETE grants are scoped properly.
- Cleanup jobs operate solely on tables belonging to the target application/environment.
- Migrations run before new application instances accept traffic.
- Rollback and backup procedures account for ephemeral session data.

Do not let multiple applications auto-run schema initialization against the same production database if they could overwrite or create incompatible structures. Production should normally use versioned migrations with DDL privileges separated from runtime credentials.

Because sessions are usually ephemeral, restoring an old database backup could resurrect logged-out sessions or leave session state inconsistent with other security systems. Decide explicitly whether session data should be backed up/restored alongside business databases.

## 9. Cookies Must Be Isolated Alongside Namespaces

The session ID cookie is the identifier the browser sends to the server. If two applications run on the same host or subdomain and share a cookie name, Path, or broad Domain, the browser may send the cookie to the unintended application.

Spring Session Servlet typically uses DefaultCookieSerializer to configure cookies. Example:

~~~java
@Bean
public CookieSerializer cookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("SHOP_PROD_SESSION");
    serializer.setCookiePath("/");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");
    return serializer;
}
~~~

Design points:

- Distinct cookie names when multiple applications on the same host need separate cookies.
- Keep Domain as narrow as possible; share subdomains only with explicit justification.
- Scope Path strictly to the application needing the cookie.
- Enable Secure in production so cookies travel only over HTTPS.
- Enable HttpOnly so JavaScript cannot read the session ID.
- Choose SameSite matching login flows, redirects, and cross-site architecture.
- Avoid setting cookie domain .example.com unless every subdomain truly needs to receive the credential.

Different cookie names alone do not isolate Redis/JDBC. Different namespaces alone do not prevent browsers from sending cookies to the wrong app if cookie scope is misconfigured. Configure both sides.

## 10. Separating Environments in Browsers and Test Pipelines

Staging and production might share a root domain, yet should use distinct hosts such as staging.example.test and app.example.com with appropriate cookie names and domain policies.

Never let browser automation share a profile between tests and production. A test cookie jar could retain session IDs from another environment, causing confusing bugs or leaking credentials to the wrong host if Domain is overly broad.

In CI:

- Use ephemeral Redis/databases or a unique namespace per test run.
- Seed session data with dedicated test fixtures.
- Clean up the test namespace afterward using test credentials only.
- Never run FLUSHDB/FLUSHALL against shared Redis instances.
- Never use production session cookies in tests.
- Never copy production session dumps into staging without data protection and anonymization procedures.
- Parallel test suites must use isolated namespaces so jobs do not delete one another's data.

When parallel tests share a Redis instance, you can append a build ID or run ID to the test namespace. That works well for short-lived test environments; never apply it arbitrarily in production because it fragments sessions on every deploy.

## 11. Per-Tenant Namespaces: When Are They Needed?

In a multi-tenant application, an HttpSession is typically bound to a browser/client and may record the currently selected tenant. It is not always necessary to create a separate Redis namespace for every tenant. Namespaces are usually better aligned with application and environment boundaries.

For example, per-tenant namespaces can produce huge key fragmentation and operational complexity with thousands of tenants. Moreover, deriving dynamic namespaces from a request-supplied tenant ID introduces risk if the tenant is unverified or clients can pick arbitrary values.

Typically:

- Use separate namespaces per application/environment.
- Store the verified tenant ID in the SecurityContext or a session attribute if needed.
- Enforce tenant authorization on every business operation.
- Do not trust a tenant ID blindly just because it came from the session.
- Never use namespaces as a substitute for data access control.
- If a tenant has special regulatory or security isolation requirements, evaluate dedicated stores/schemas or tenant-specific encryption/access policies.

A session ID only locates a session. It does not prove the principal is authorized to access every tenant selectable in the application.

## 12. Version and Serializer Isolation

Spring Session stores session attributes outside the JVM, so instances must deserialize data compatibly. During a rolling deployment, old and new instances may read and write sessions concurrently for a period.

If sessions store custom Java classes, changing package names, fields, serialVersionUID, or attribute types can break deserialization of older sessions. If using a JSON serializer, altering type metadata or JSON structures can also cause errors.

Guidelines:

- Store only stable, small, essential data types.
- Prefer simple DTOs with clear versioning or schema evolution.
- Avoid storing JPA entities, proxies, service beans, or large object graphs.
- Ensure all nodes in a rollout share compatible serializers.
- Avoid changing serializers simultaneously with namespaces without a transition plan.
- When making incompatible changes, either intentionally invalidate sessions or run a tested migration.
- Never mix incompatible application versions inside the same namespace.

Versioning namespaces by release avoids cross-version deserialization errors, but invalidates all sessions from the prior release. Treat that as a migration choice, not a default versioning habit.

## 13. Limiting Session Lifetime

TTL is a foundational resource bound. Sessions should not outlive product requirements.

With Spring Boot, set a global timeout:

~~~yaml
spring:
  session:
    timeout: 30m
~~~

With Redis annotation configuration:

~~~java
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
class SessionConfiguration {
}
~~~

With JDBC, configure timeout via Spring Session JDBC or the matching Boot property.

Distinguish these limits:

| Lifetime | Meaning |
|---|---|
| Idle timeout | Expires after a period of inactivity |
| Absolute lifetime | Maximum age from creation/authentication; requires extra policy if needed |
| Cookie Max-Age | How long the browser retains the session ID |
| Remember-me validity | Validity of Spring Security's remember-me credential |
| Redis TTL/JDBC expiry | Storage and cleanup mechanism handled by the repository |

Spring Session manages idle timeout. If an absolute lifetime is required, the application must verify creation time or strong authentication timestamps at the security layer. Never extend sessions indefinitely due to background heartbeats or technical polling requests.

## 14. Limiting Sessions per User

A single user can open multiple browser profiles or devices. Without limits, an abused account can spawn huge numbers of sessions, inflating Redis memory or JDBC row counts.

Spring Security supports limiting concurrent sessions via maximumSessions. Example:

~~~java
http.sessionManagement(session -> session
    .maximumSessions(3)
);
~~~

This example caps concurrent sessions at three per principal. In multi-instance deployments, use a SessionRegistry backed by the Spring Session repository—such as SpringSessionBackedSessionRegistry—with a repository supporting lookup by principal.

Do not rely on an in-memory single-JVM SessionRegistry assuming it enforces a cluster-wide limit. Verify that the principal index is updated, the session registry shares state, and race behavior when two logins happen concurrently.

Per-principal session limits differ from device registration limits. If a product requires one session per device, build an explicit device model and revocation logic keyed by registered device ID.

## 15. Limiting Session Size and Attribute Counts

Spring Session does not enforce a universal automatic quota on bytes per session or attribute counts. Applications must enforce limits at the business layer or via a custom repository when needed.

Oversized sessions can cause:

- Increased Redis memory usage and network traffic.
- Growth of JDBC attribute tables.
- Higher serialization/deserialization latency.
- Slower saves on every request.
- Costly replication and backups.
- Higher risk of concurrent requests overwriting large objects.

Establish rules:

- Cap the number of attributes allowed.
- Cap string lengths and collection sizes.
- Cap serialized payload sizes for large attributes.
- Never store files, images, document contents, or large binary blobs in sessions.
- Never store entire entity graphs.
- Never store regenerable caches or authoritative source data.
- Store only IDs/references and load required data from services/databases.

Example validation before storing an attribute:

~~~java
public void storePreference(HttpSession session, String key, String value) {
    if (value == null || value.length() > 2048) {
        throw new IllegalArgumentException("Preference is too large");
    }

    if (!Set.of("locale", "theme", "timezone").contains(key)) {
        throw new IllegalArgumentException("Unsupported session attribute");
    }

    session.setAttribute("preference." + key, value);
}
~~~

This example illustrates an allow-list and character limit; actual byte limits must account for encoding and serializer format. Enforce limits at write boundaries rather than waiting until the repository runs out of RAM.

## 16. Redis Resource Limits

A Redis session store requires memory for session data, indexes, expiration metadata, replication buffers, and data-structure overhead. Do not merely sum payload sizes; real consumption depends on key count, object encodings, allocator fragmentation, and replication.

Rough estimate:

    Memory needed ≈ concurrent sessions
                  × average session size
                  × overhead factor
                  + operational headroom

For example, 100,000 sessions averaging 4 KB of payload does not mean Redis only needs 400 MB. Keys, hash fields, indexes, expiration structures, replication, fragmentation, and co-located workloads also consume memory. Measure memory usage with representative data rather than treating payload multiplication as final capacity.

Measures:

- Dedicate a Redis instance/cluster to sessions when workload stability is critical.
- Set maxmemory based on real capacity and maintain headroom.
- Monitor used_memory, used_memory_rss, fragmentation, key counts, and evictions.
- Monitor latency, rejected writes, and replication lag.
- Set alerts well before thresholds are reached.
- Define behavior when Redis rejects writes due to memory exhaustion.
- Never let unrelated caches consume the session memory budget.

With session data, eviction can unexpectedly log users out. The noeviction policy is often worth considering for session-dedicated Redis: when memory fills up, Redis rejects writes instead of silently evicting active sessions. In exchange, the application must handle write failures gracefully and alert on capacity before hitting the ceiling.

Policies such as allkeys-lru, allkeys-lfu, or volatile-* can evict session keys under memory pressure. Choose them only if the product accepts dropped sessions and you have evaluated the semantics for keys with TTLs. Never treat eviction as a substitute for TTLs or capacity planning.

## 17. JDBC Resource Limits

A JDBC session store consumes table space, indexes, connection pools, I/O, and cleanup capacity. When session payloads are large or session counts spike, the attributes table can grow rapidly.

Measures:

- Use separate databases/schemas or tables when workload isolation is required.
- Create indexes matching the Spring Session-provided schema.
- Monitor session and attribute row counts plus table/index sizes.
- Monitor query latency, lock waits, deadlocks, and connection pool saturation.
- Tune cleanup schedules to match volume and load.
- Limit new sessions created by anonymous traffic.
- Configure reasonable timeouts and retries for database connections.
- Size connection pools with bounds and headroom for business workloads.
- Avoid running cleanup too frequently and causing load spikes.

Spring Session JDBC includes scheduled cleanup for expired sessions. Verify the cron schedule, SQL statements, and indexes for your version. Slow cleanup lets tables grow larger than expected; overly aggressive cleanup can contend with requests updating sessions.

Never run ad-hoc schema-wide cleanup SQL without understanding the relationship between session and attribute tables. Use documented cleanup scripts and mechanisms, or thoroughly test custom cleanup logic.

## 18. Connection Pool and Timeout Limits

Redis and JDBC have their own connection limits. If every request touches the session store, concurrent traffic can exhaust pools before application CPU saturates.

Monitor:

- Active and waiting connections.
- Connection acquisition wait times.
- Timeouts and connection error rates.
- Session load/save latencies.
- Load distribution per node.
- Retry storms when the store slows down.
- Session operations per request.

Do not oversize pools without checking Redis/database connection limits across all instances. With 20 instances each opening a pool of 50 connections, the cluster can reach 1,000 connections at peak. Capacity planning must sum across the entire fleet.

Timeouts should be short enough that requests do not hang excessively during store incidents, yet not so tight as to trigger false errors under normal load. Retries need backoff and caps; aggressive retries worsen overload on a struggling store.

## 19. Curb Unnecessary Session Creation

Public endpoints or health checks should never accidentally create a session on every request. If every bot or crawler request spawns a new session, storage grows rapidly without any real logged-in users.

Ways to reduce this:

- Call request.getSession() only when genuinely needed.
- Use request.getSession(false) when only checking if a session already exists.
- Never create sessions in health checks, static resources, or stateless endpoints.
- Configure Spring Security SessionCreationPolicy appropriately per filter chain.
- Audit whether frameworks or view layers auto-create sessions.
- Rate-limit endpoints capable of creating anonymous sessions.
- Set shorter TTLs for anonymous sessions when UX permits.
- Track session creation rates by endpoint and client class.

SessionCreationPolicy.STATELESS controls how Spring Security uses HttpSession for SecurityContext; it does not prevent business code from calling getSession() directly and creating its own session. Inspect both application code and filters.

## 20. Per-Tenant Isolation and Tenant Quotas

Do not dynamically construct per-tenant Redis namespaces simply by concatenating a tenant ID from the request. If clients can send arbitrary tenant IDs, they could bloat the keyspace unboundedly or access wrong data zones.

In the standard model, namespaces are fixed by application/environment; tenant IDs are stored or derived from the authenticated principal and enforced at the business layer.

When per-tenant quotas are needed, manage them via a dedicated service:

- Active sessions per tenant.
- New sessions within a time window.
- Permitted session/metadata sizes.
- Device registration counts.
- Tenant-specific timeout policies if supported by the product.
- Revocation rules when a tenant is suspended.

Counting sessions per tenant requires appropriate indexes or registries. Never scan the entire Redis keyspace on every request to compute quotas. Use controlled counters, event-driven accounting, or supported index queries, paired with reconciliation jobs since counters can drift on lost events or retries.

## 21. Observability and Alerting

Isolation and quotas are only effective when operators can observe them. Useful metrics:

| Category | Metrics |
|---|---|
| Session lifecycle | Create, save, load, delete, expire, lookup misses |
| Capacity | Session count, payload size percentiles, Redis memory, JDBC table size |
| Performance | Repository latency, serialize/deserialize time, request overhead |
| Redis | Evictions, rejected writes, connection count, replication lag |
| JDBC | Query latency, lock waits, cleanup duration, active/pending pool connections |
| Security | Logins, logouts, revocations, session fixation rotations, anomalous access |
| Isolation | Per-environment namespace/table metrics, cross-access errors, credential failures |

Never include session IDs, cookies, or sensitive attributes in metric labels. High-cardinality labels like session IDs break metrics systems and can expose credentials.

You can log a non-reversible hash or dedicated correlation ID designed for investigations, while restricting log access and retention.

## 22. Handling Session Store Limits or Unavailability

When Redis runs out of memory under noeviction, writes can fail. When a JDBC pool saturates, requests can time out before saving sessions. Applications must define clear failure behavior.

Principles:

- Never return a login-success response if the required SecurityContext/session failed to persist.
- Never swallow repository errors and continue as if the session were saved.
- Distinguish transient errors from schema/serialization failures.
- Cap retries and apply backoff.
- Use circuit breakers or bulkheads where appropriate to the architecture.
- Avoid falling back to local single-node in-memory sessions if that creates inconsistent login state.
- Alert on capacity before the store hits hard limits.
- Maintain runbooks for scaling Redis/databases or throttling session creation rates.
- Define clearly which stateless endpoints may continue operating during a session store outage.

Falling back to local sessions can cause the next request routed to another node to lose state or produce divergent security state. Never enable such fallback automatically without explicit design and testing.

## 23. Testing Isolation and Resource Limits

Tests should verify boundaries, not just that a single request creates a session successfully.

Scenarios to test:

1. Two environments use separate Redis namespaces and cannot read each other's sessions.
2. Two applications use separate JDBC tables/schemas.
3. Cookie names, Domains, and Paths do not cause browsers to send session IDs to the wrong app.
4. Staging credentials cannot access production keys/tables.
5. Redis ACLs permit only the application's key pattern.
6. Rolling deployments preserve compatible sessions when the namespace stays stable.
7. Changing namespaces triggers expected logout/migration behavior.
8. Idle timeouts expire sessions and prevent restoration.
9. Absolute lifetimes apply even when clients send continuous requests.
10. Concurrent session limits are enforced across multiple instances.
11. Oversized payloads or disallowed attributes are rejected at the application boundary.
12. Anonymous endpoints do not create unnecessary sessions.
13. Redis memory pressure under the chosen policy produces expected error behavior.
14. JDBC cleanup deletes only the intended table without impacting other environments.
15. Connection pool saturation triggers controlled timeouts.
16. Tenant authorization never relies on namespaces or client-supplied tenant IDs.
17. Metrics and logs contain no session IDs or cookies.
18. Parallel tests use distinct namespaces and do not delete other jobs' data.

Use real Redis/JDBC or compatible integration environments to test TTLs, ACLs, cleanup, and storage errors. Mock repositories cannot verify eviction policies, database indexes, connection pools, or keyspace isolation.

## 24. Production Deployment Checklist

- [ ] Production and non-production have separate endpoints/credentials or equivalent isolation layers.
- [ ] Every application has its own Redis namespace.
- [ ] Redis ACLs restrict commands and key patterns matching actual keys.
- [ ] JDBC databases/schemas/table names are clearly partitioned.
- [ ] Runtime database users have no DDL privileges or unnecessary schema access.
- [ ] Cookie name, Domain, Path, Secure, HttpOnly, and SameSite are configured properly.
- [ ] Namespaces remain stable across compatible rolling deployments.
- [ ] Serializers are compatible across all instances in the same rollout.
- [ ] Idle timeout and absolute lifetime are explicitly defined.
- [ ] Per-principal session limits are enforced where required by the product.
- [ ] Size/attribute quotas are enforced at the application boundary.
- [ ] No files, entity graphs, or large blobs are stored in sessions.
- [ ] Redis maxmemory, eviction policy, and headroom are intentionally configured.
- [ ] JDBC cleanup, indexes, table size, and connection pools are monitored.
- [ ] Session creation rates and anonymous sessions are controlled.
- [ ] Metrics/alerts exist for memory, eviction, repository errors, and latency.
- [ ] Runbooks exist for session store capacity exhaustion or connectivity loss.
- [ ] Tests confirm no cross-environment, cross-application, or cross-tenant access.
- [ ] Logs, traces, and metrics contain no session IDs or cookies.

## Conclusion

Environment and namespace isolation form the foundation for preventing one application's or environment's sessions from impacting another. Redis should use per-application/environment namespaces and dedicated ACLs or instances when strong security boundaries are needed; JDBC should use separate databases/schemas/tables with least-privilege credentials; and cookies must be scoped properly so browsers never send identifiers to the wrong target. Namespaces do not replace authorization. At the same time, cap idle/absolute lifetimes, session counts, attribute sizes, and session creation rates; manage Redis memory/eviction and JDBC cleanup/connection pools; and monitor repository latency, capacity, write errors, and session lifecycle events. Only when these layers are designed and tested together can Spring Session share state safely and reliably across multiple application instances.

## References

- Spring Session Reference: https://docs.spring.io/spring-session/reference/
- Spring Session Redis Configuration: https://docs.spring.io/spring-session/reference/configuration/redis.html
- Spring Session JDBC Configuration: https://docs.spring.io/spring-session/reference/configuration/jdbc.html
- Spring Session HttpSession Integration: https://docs.spring.io/spring-session/reference/http-session.html
- Spring Boot Session Properties: https://docs.spring.io/spring-boot/appendix/application-properties/index.html
- Redis Security and ACL: https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/
- Redis Memory Optimization: https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/
