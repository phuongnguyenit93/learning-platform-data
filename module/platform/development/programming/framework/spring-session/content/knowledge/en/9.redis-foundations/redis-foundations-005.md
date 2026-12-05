# Namespaces and Separating Session Keys Across Applications and Environments

Spring Session can store sessions for multiple application instances in the same Redis. That allows instances of the same application to share session state, while introducing a requirement: one application's Redis keys must be isolated from another application's keys and from data in other environments.

Spring Session uses a namespace as a prefix for session keys in Redis. If not explicitly configured, the default namespace is typically `spring:session`. When multiple applications share one Redis, leaving the default namespace for all of them can lead to key collisions, reading the wrong data, or accidentally deleting sessions. Set an explicit namespace per application and environment, and keep that configuration consistent across every instance.

This guide explains how namespaces work, how to design a naming convention, how to configure Spring Session, how namespaces interact with Redis databases, ACLs, and cookies, and how to handle migrations and operational checks.

## 1. What Is a Namespace in Spring Session?

A namespace is a prefix string used by Spring Session to group the keys created by the repository in Redis. It establishes a naming boundary between sets of session data within the same Redis server or cluster.

For example, if the namespace is:

~~~text
acme:commerce:checkout:prod:spring-session
~~~

the internal keys might look like:

~~~text
acme:commerce:checkout:prod:spring-session:sessions:<session-id>
acme:commerce:checkout:prod:spring-session:expirations:<time-bucket>
acme:commerce:checkout:prod:spring-session:index:...
~~~

This is an illustrative example of how the prefix is applied; the exact structure and key types depend on the repository, Spring Session version, and enabled features. Applications should operate through `SessionRepository` and Spring Session APIs rather than relying on internal key names.

A namespace is not a session ID, a cookie name, or a Redis database name. It is a storage-side prefix. A browser may send the same session ID cookie to an application, but that application's repository only searches within the namespace keyspace configured for that application.

### What Problem Does a Namespace Solve?

Suppose a checkout application and an admin application both connect to the same Redis. If both use the default namespace, their key structures can collide. When one application saves or deletes a session, the other risks observing the wrong data or being affected by cleanup operations.

When namespaces are separated:

| Application | Namespace |
|---|---|
| Checkout | acme:commerce:checkout:prod:spring-session |
| Admin | acme:commerce:admin:prod:spring-session |
| Customer portal | acme:commerce:portal:prod:spring-session |

Each repository operates on its own set of keys. Checkout instances share one namespace so they see the same sessions; the admin application uses a different namespace for an independent keyspace.

Namespaces prevent key name collisions. They do not encrypt data, do not enforce Redis access control, and do not replace ACLs or infrastructure isolation.

## 2. Designing a Namespace Convention

A good convention should be readable, stable, free of sensitive data, and uniformly applicable across all instances.

A common structure is:

~~~text
<organization>:<domain>:<application>:<environment>:spring-session
~~~

For example:

| Component | Sample Value | Meaning |
|---|---|---|
| organization | acme | System-owning organization |
| domain | commerce | Business domain |
| application | checkout | Specific application |
| environment | prod | Deployment environment |
| suffix | spring-session | Identifies the Spring Session key group |

A complete namespace:

~~~text
acme:commerce:checkout:prod:spring-session
~~~

Key principles:

- **Name by application and environment.** Two independent applications or two independent environments should have distinct namespaces when sharing Redis.
- **Use stable characters.** Lowercase letters, digits, hyphens, and colons make names readable and easy to filter with Redis tools.
- **Never include pod names or hostnames.** Instances of the same application must share a namespace; adding pod names makes each instance see a different keyspace and breaks session sharing.
- **Never put secrets in a namespace.** Do not use tokens, passwords, emails, usernames, or personal data as part of the prefix.
- **Keep namespaces concise and meaningful.** Long prefixes lengthen every key and complicate inspection; there is no need to repeat every infrastructure team name.
- **Do not change arbitrarily between deployments.** A new namespace generally makes existing sessions in the old namespace invisible to the updated application.

You can add a region or cluster segment if an application genuinely requires separate keyspaces per region. However, if regions are meant to serve a shared set of sessions, you need an appropriate data synchronization design; merely using the same namespace name does not replicate Redis data across clusters.

## 3. Configuring Namespaces in Spring Session

In Java-configured applications using Redis, you can set the namespace on the annotation:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(
    redisNamespace = "acme:commerce:checkout:prod:spring-session",
    maxInactiveIntervalInSeconds = 1800
)
public class SessionConfig {
}
~~~

With an indexed repository, the corresponding annotation also allows specifying the namespace:

~~~java
@Configuration
@EnableRedisIndexedHttpSession(
    redisNamespace = "acme:commerce:checkout:prod:spring-session",
    maxInactiveIntervalInSeconds = 1800
)
public class IndexedSessionConfig {
}
~~~

When using Spring Boot auto-configuration, you can configure the namespace via a property in `application.yml`:

~~~yaml
spring:
  session:
    redis:
      namespace: acme:commerce:checkout:prod:spring-session
~~~

Property names and repository selection should be verified against your project's Spring Boot and Spring Session versions. When already using auto-configuration, avoid adding another annotation configuration that creates a second repository for the same application.

### All Instances Must Use the Same Namespace

In a multi-instance cluster, the namespace configuration must match across every node:

~~~text
checkout-1 -> acme:commerce:checkout:prod:spring-session
checkout-2 -> acme:commerce:checkout:prod:spring-session
checkout-3 -> acme:commerce:checkout:prod:spring-session
~~~

If one instance uses a different namespace:

~~~text
checkout-1 -> acme:commerce:checkout:prod:spring-session
checkout-2 -> acme:commerce:checkout:prod:spring-session-v2
~~~

one request may create a session in the first namespace, while the next request hitting the second instance fails to find that session. Users may randomly be prompted to log in again or repeatedly receive new cookies.

A namespace is an application/environment-level setting, not a per-server setting.

## 4. Namespaces and Redis Logical Databases

Redis supports logical databases selected by index, such as database 0, 1, or 2 in a standalone Redis server. Separate databases can be used to segregate data:

| Environment | Redis database | Namespace |
|---|---:|---|
| Development | 1 | acme:commerce:checkout:dev:spring-session |
| Staging | 2 | acme:commerce:checkout:staging:spring-session |
| Production | 3 | acme:commerce:checkout:prod:spring-session |

Logical databases and namespaces address two different levels of separation:

- Logical databases separate keyspaces by database index within a Redis server that supports multiple databases.
- Namespaces add a key prefix, separating applications even when they share the same database.

Do not treat logical databases as complete infrastructure isolation. Logical databases still share the same Redis process, memory, CPU, persistence settings, replication, and resource limits. An outage or memory pressure on the Redis server still impacts all databases.

Redis Cluster only supports database 0. You cannot rely on `SELECT` to separate environments in Redis Cluster. With a cluster, namespaces/prefixes and ACL permissions become even more critical; production and non-production environments with strict isolation requirements should consider separate clusters or instances.

## 5. Namespaces Do Not Replace ACLs and Authorization

A separate prefix prevents key collisions, yet any client with broad Redis access can still read or modify keys in another namespace. A namespace by itself is not a security boundary.

Combine it with:

- **Redis ACLs:** Restrict the Redis user to only the required key patterns and commands.
- **Dedicated credentials:** Use separate Redis accounts per application or trust-boundary group when infrastructure supports it.
- **TLS:** Protect connections between the application and Redis over untrusted networks.
- **Private networking:** Restrict which sources can connect to Redis.
- **Separate instances/clusters:** Use when environments or application groups require stronger resource and fault isolation.
- **Permission auditing:** Verify effective access permissions after changing namespaces or repositories.

Redis ACLs support restricting keys by pattern. Conceptual pattern example for the checkout namespace:

~~~text
~acme:commerce:checkout:prod:spring-session:*
~~~

This is only part of an ACL policy. The application also needs the required commands and, for indexed repositories, may need appropriate Pub/Sub permissions for notification channels. Do not copy an untested minimal ACL into production; determine the exact commands and channels based on your Spring Session version and Redis configuration.

Namespaces must never contain user-identifying or tenant-identifying information. If tenant isolation is needed, enforce checks at the application layer and design an appropriate data store. Never let a client-supplied prefix string select a keyspace.

## 6. Namespaces and Session Cookies Are Separate Configurations

The namespace defines the Redis-side keyspace. Cookie name, Domain, and Path determine which application the browser sends a session ID to.

For example:

| Setting | Checkout | Admin |
|---|---|---|
| Redis namespace | acme:commerce:checkout:prod:spring-session | acme:commerce:admin:prod:spring-session |
| Cookie name | CHECKOUT_SESSION | ADMIN_SESSION |
| Cookie path | /shop | /admin |
| Domain | Host-only or per deployment policy | Host-only or per deployment policy |

If two applications sit on the same host and path, the browser may send a cookie with the same name to both. Even though their Redis namespaces differ, an application can still receive a session ID issued by the other application. Its repository looks up the ID in its own keyspace, fails to find it, and may then create a new session and overwrite the other application's cookie.

Therefore, when multiple applications share a domain, coordinate both namespace and cookie scope. Depending on your architecture, choose distinct cookie names, distinct paths, or distinct subdomains for each application. Do not rely on namespaces to solve browser cookie name collisions.

## 7. Separating Namespaces by Environment and Deployment Strategy

Development, staging, and production should each have their own keyspace:

~~~text
acme:commerce:checkout:dev:spring-session
acme:commerce:checkout:staging:spring-session
acme:commerce:checkout:prod:spring-session
~~~

Separating environments helps:

- Prevent tests or manual actions from deleting production sessions.
- Prevent staging applications from reading production user sessions.
- Allow environment-specific TTLs, resource limits, and cleanup policies.
- Make it easy to trace which application/environment owns a key during monitoring.

However, differing namespaces alone are not enough to stop a staging app from accidentally connecting to production Redis. Configure endpoints, credentials, and network policies per environment. For production, use dedicated infrastructure when security, availability, or performance demands strong isolation.

Do not give instances in the same environment different namespaces just to identify nodes easily. If you want to track which node wrote a session, use controlled metrics/logs; never split the keyspace of the same application.

### Should Tenants Have Separate Namespaces?

Generally, you should not create a separate Redis namespace per user or per tenant just because session data contains a tenant ID. Tenant counts can be large and dynamic, making ACLs, cleanup, metrics, and operations difficult to manage.

You can store the tenant ID as a session attribute if the application needs tenant context, while ensuring every business operation verifies the current tenant and access rights. If infrastructure-level tenant data isolation is required, design dedicated databases/clusters/credentials or a managed partitioning strategy rather than embedding client data directly into the namespace.

## 8. Changing Namespaces and Session Migration

Changing a namespace is not a simple key rename. If an application switches from:

~~~text
spring:session
~~~

to:

~~~text
acme:commerce:checkout:prod:spring-session
~~~

the new repository searches for sessions in the new keyspace. Sessions still existing in the old namespace do not automatically appear in the new one. To users, this typically looks like all existing sessions expired and they must log in again.

During a rolling deployment, if old and new nodes use two different namespaces, the same cookie will be recognized by old nodes but not by new nodes. Users may be logged out depending on which node receives their request.

Before changing a namespace, define your goal:

- **Only separating keyspaces to avoid collisions:** Whenever possible, choose a stable namespace from the start. When changing later, either accept re-authentication or plan a session migration.
- **Intentionally invalidating all sessions:** Changing namespaces can serve as a clean cutover to a new keyspace, provided you communicate it and prepare the re-login flow.
- **Migrating active sessions:** Requires a controlled migration compatible with both serializers and key formats. Do not copy keys with arbitrary Redis commands without understanding session structures, indexes, expiration, and serialization.

An intentional namespace migration plan:

1. Document the old namespace, new namespace, repository, and active serializer.
2. Decide whether existing sessions will be kept, migrated, or revoked.
3. If not migrating, communicate the potential for user re-login and choose a cutover window.
4. Update the namespace configuration uniformly across all instances before serving traffic with the new version.
5. Verify cookies still align with the application and are not accidentally shared across apps.
6. Monitor new session counts, re-authentication rates, and lookup misses after cutover.
7. Let the old keyspace expire via TTL or clean it up through a controlled procedure once no nodes still read from it.
8. Never run wildcard key deletions immediately without verifying scope and impact.

If you are forced to support old and new versions simultaneously, design backward-compatible reading or a time-bounded transition step. Avoid having nodes serve the same user with different namespaces during a rolling deployment.

## 9. Inspecting and Observing Namespaces in Redis

You can use `redis-cli` to search keys by prefix. In production, prefer `SCAN` over `KEYS` because `KEYS` scans the entire keyspace and can impact Redis when datasets are large.

For example:

~~~bash
redis-cli --scan --pattern 'acme:commerce:checkout:prod:spring-session:*'
~~~

This command illustrates listing keys by namespace. Never place output containing session IDs into shared logs or public documentation. For sensitive data, check counts or key groups rather than printing full keys.

Once you know a specific key in a test environment, you can inspect its TTL:

~~~bash
redis-cli TTL 'acme:commerce:checkout:prod:spring-session:sessions:<session-id>'
~~~

TTL results depend on key type and repository; auxiliary expiration keys may have different lifetimes from the session hash. Do not infer overall session lifetime from a single internal key. The repository API and `maxInactiveInterval` configuration are what the application should rely on.

### Signals to Monitor

- Active session count per application/environment if the repository supports appropriate metrics.
- Key count per namespace and memory growth trends.
- Session lookup miss rate.
- Connection errors, timeouts, and serialization errors.
- Re-authentication spikes following deployments.
- TTL and cleanup health.
- Redis memory usage, evictions, replication lag, and cluster health.

Redis may apply an eviction policy when memory exceeds its limit. If session keys are evicted before their TTL, users lose sessions prematurely. A namespace does not prevent eviction and does not establish per-application quotas. Configure memory, eviction policies, capacity, and alerts based on actual load.

Never run `FLUSHDB` or `FLUSHALL` to clear a namespace. Those commands can wipe data for other applications in the same database or the entire Redis server. If you need to purge a namespace's keys, use a strictly scoped procedure, verify the key list beforehand, and prefer repository APIs whenever possible.

## 10. Common Pitfalls

| Symptom | Possible Cause | How to Resolve |
|---|---|---|
| Users logged out after adding instances | New instances use a different namespace | Synchronize the namespace across all nodes |
| Two applications overwrite or miss sessions | Sharing the default namespace | Assign a distinct namespace per application |
| Staging reads production sessions | Shared Redis, namespace, or overly broad credentials | Separate endpoints/credentials and namespaces |
| Changing namespace makes all old sessions vanish | New repository looks in a different keyspace | Plan a migration or accept user re-authentication |
| Only some requests lose their session | Some nodes have different namespace/cookie settings | Compare runtime configuration across nodes |
| Cookie is sent but repository misses the ID | Shared cookie name/path across apps or ID belongs to another namespace | Align cookie scope and namespace |
| ACL rejects Redis commands | Policy lacks required key patterns, commands, or Pub/Sub channels | Check Redis logs and repository permissions |
| Session data disappears before TTL | Redis eviction or overly broad cleanup operations | Check memory pressure, evictions, and delete commands |
| Keys do not appear in SCAN | Wrong database, prefix, or Redis endpoint selected | Verify connection factory, cluster, and runtime namespace |

## 11. Checklist Before Moving a Namespace to Production

Before deploying, confirm:

- Each application and environment sharing Redis has its own distinct namespace.
- Every instance of the same application in an environment uses the exact same namespace.
- The namespace contains no session IDs, emails, tokens, or personal information.
- Redis endpoints, credentials, TLS, and network policies match the environment.
- Redis ACLs permit the exact key patterns, commands, and channels required.
- Cookie name, Domain, and Path do not conflict among applications on the same host.
- Logical databases are only used where the Redis deployment supports them; Redis Cluster uses only database 0.
- TTL, eviction policy, capacity, and cleanup have been tested.
- Migration plans specify whether existing sessions are preserved, migrated, or revoked.
- `KEYS`, `FLUSHDB`, and `FLUSHALL` are never used as routine namespace cleanup.
- Metrics and alerts are in place for lookup misses, Redis errors, serialization issues, and re-authentications.

The key routing flow can be visualized as follows:

~~~mermaid
flowchart TD
    A[Request with session ID cookie] --> B[Application instance]
    B --> C[Application SessionRepository]
    C --> D[Configured namespace]
    D --> E[Isolated Redis keyspace]
    E --> F{Valid session key?}
    F -->|Yes| G[Read or update session]
    F -->|No| H[Request without valid session]
    G --> I[Response]
    H --> I
~~~

In Spring Session, a namespace is the key naming boundary that lets multiple applications and environments share Redis without colliding on session data. Pick a stable namespace by application and environment, use the exact same value across all instances, pair it with proper ACLs and infrastructure controls, and manage cookies independently by browser scope. When changing a namespace, treat it as a session lifecycle change affecting users that requires a clear migration plan.

## References

- [Spring Session — Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — RedisIndexedSessionRepository Javadoc](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/data/redis/RedisIndexedSessionRepository.html)
- [Spring Boot — Spring Session properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
- [Redis — Keyspace](https://redis.io/docs/latest/develop/use/keyspace/)
- [Redis — ACL](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/)
- [Redis — SCAN](https://redis.io/docs/latest/commands/scan/)
