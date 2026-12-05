# Distinguishing Redis Connection Configuration from Session Management Configuration

When using Spring Session with Redis, an application requires two groups of configuration with distinct purposes. Redis connection configuration tells Spring which server to connect to, which credentials to use, which logical database to select, and how to set up TLS, timeouts, or connection pooling. Session management configuration tells Spring Session how to store sessions in Redis, what namespace to use, the inactivity timeout, how data is written, and which repository manages sessions.

These two configuration groups work together without replacing each other. A successful Redis connection only proves the application can talk to Redis; it does not prove `SessionRepositoryFilter` uses the right repository, that sessions are saved under the expected namespace, or that session cookies are issued properly. Conversely, timeout or namespace settings cannot fix a Redis connection with a wrong host, wrong password, or unreachable endpoint.

## 1. Two Configuration Layers Answer Two Different Questions

Responsibilities can be divided as follows:

| Configuration Layer | Question Answered | Examples |
| --- | --- | --- |
| Redis connection | Where and how does the application connect to Redis? | Host, port, username, password, TLS, database, cluster, Sentinel, timeout |
| Spring Session | How are sessions stored and managed in Redis? | Repository, namespace, timeout, flush mode, save mode, indexes |
| Cookie/session ID | How does the browser send and receive the session identifier? | Cookie name, path, domain, `HttpOnly`, `Secure`, `SameSite` |
| Spring Security | How is authentication state stored and restored? | `SecurityContextRepository`, session fixation, logout, session creation policy |

In Servlet applications, `RedisConnectionFactory` supplies connections to Redis. Spring Session uses that connection through a repository such as `RedisIndexedSessionRepository` or the implementation appropriate for the version and configuration. `SessionRepositoryFilter` connects the Servlet API (`HttpSession`) to the repository. Spring Security can store `SecurityContext` in this session when the application uses session-based authentication.

High-level flow:

```mermaid
flowchart TD
    A[Browser sends session cookie] --> B[SessionRepositoryFilter]
    B --> C[Spring Session repository]
    C --> D[RedisConnectionFactory]
    D --> E[(Redis server)]
    E --> D
    D --> C
    C --> B
    B --> F[Spring Security and application using HttpSession]
```

The cookie does not contain the entire session data; it typically carries only the session ID. Session data resides in Redis and is read/written by the repository. Therefore, cookie settings, Redis connection settings, and session repository settings must each be checked separately.

## 2. Redis Connection Configuration in Spring Boot

In Spring Boot 3, Redis connection properties typically live under `spring.data.redis`. They control the client connecting to Redis, not session lifetime or how Spring Session persists sessions.

Example configuration for a development environment:

```yaml
spring:
  data:
    redis:
      host: localhost
      port: 6379
      username: default
      password: ${REDIS_PASSWORD:}
      database: 0
      connect-timeout: 2s
      timeout: 2s
```

Key properties:

| Property | Effect |
| --- | --- |
| `host`, `port` | Redis address and port |
| `username`, `password` | Redis/ACL credentials |
| `database` | Logical database selected after connecting |
| `connect-timeout` | Maximum time to establish a connection |
| `timeout` | Wait time for Redis operations per client/configuration |
| `ssl.enabled` | Enables TLS when connecting to Redis if required by the environment |
| `client-type` | Selects a Boot-supported client, typically Lettuce or Jedis |

Exact property names depend on the Spring Boot version. Some Spring Boot 2 projects use the `spring.redis` prefix instead of `spring.data.redis`. Always check against the actual Boot version in your project; do not copy configuration verbatim from another version assuming every property binds identically.

In production, credentials should be supplied from environment variables, a secret manager, or a secure configuration system. Never commit real Redis passwords to Git, never log secrets, and never use an administrative Redis account with broad privileges when the application only needs access to session keyspaces.

## 3. Topology Options and Connection Security

Redis can run standalone, with Sentinel, or as a Cluster. Connection settings must match the topology provided by infrastructure.

**Redis standalone:** The application connects to a single host/port. This is a simple setup for local development or small systems. In production, evaluate high availability, backups, monitoring, and access restrictions.

**Redis Sentinel:** The client knows the list of Sentinel nodes and the logical master name. Sentinel helps the client discover the current master after failover. Do not hardcode a static master IP if infrastructure expects clients to discover the master dynamically.

**Redis Cluster:** The client receives cluster node addresses and routes commands by hash slot. Configure reachable node endpoints from the application, handle topology refresh, and set appropriate connection limits. Do not assume a Redis Cluster behaves identically to standalone Redis with extra addresses.

When connecting over untrusted networks or when the Redis service requires encryption, enable TLS per client configuration and provide appropriate trust material. TLS secures the transport between the application and Redis; it does not grant access permissions on its own. Redis ACLs/passwords must still be configured. When using mutual TLS, manage certificates, expiration dates, and rotation workflows.

Pooling and timeouts should be sized for traffic. Lettuce supports shared connections and can use pooling for certain operation patterns; not every application needs larger pool sizes. A pool that is too small causes connection wait times; a pool that is too large can overload Redis. Monitor connection counts, command latency, timeouts, and queued requests before tuning.

## 4. Session Management Configuration with Spring Session

The Spring Session configuration group typically lives under `spring.session`. This is where you declare session timeout and the Redis repository options supported by Spring Boot/Spring Session.

Example configuration:

```yaml
spring:
  session:
    timeout: 30m
    redis:
      namespace: portal:sessions
      flush-mode: on-save
      save-mode: on-set-attribute
```

Meaning:

- `spring.session.timeout`: Maximum inactivity period of a session. This is the session timeout policy, not the Redis connection timeout.
- `spring.session.redis.namespace`: Namespace prefix isolating an application's or environment's session data when sharing Redis.
- `flush-mode`: Controls when session changes are written to the data store. `on-save` typically saves when Spring Session completes its save lifecycle; `immediate` writes earlier on change according to the implementation.
- `save-mode`: Controls which session attribute changes are tracked for saving, depending on options supported by your Spring Session version.

Property names and default values should be verified against your Spring Session/Boot versions. The example above shows a common setup; do not assume every version exposes identical options or defaults.

`spring.session.timeout` does not govern how long Redis remains reachable. If Redis is unreachable, the session repository fails even with a very long session timeout. Likewise, `spring.data.redis.timeout` is not the session idle timeout; it limits client command/connection wait times.

## 5. Namespace Differs from Redis Database and Key Prefix

Three commonly confused concepts:

| Concept | Purpose | Example |
| --- | --- | --- |
| Redis database | Selects a logical database inside a Redis server | `database: 0` |
| Spring Session namespace | Isolates session data regions by application/environment | `portal:sessions` |
| Session ID | Identifies one specific session | Opaque value generated by the framework |

Two applications can share a Redis database while using different namespaces to prevent key collisions. Conversely, using different logical databases does not fully replace explicit namespaces, especially when running Redis Cluster or managed Redis services with restricted database selection support.

All instances of the same application must use the exact same namespace so they can read the same sessions. If instance A uses `portal:sessions` while instance B uses `portal:session`, requests routed between nodes will fail to find sessions even though both connect to the same Redis host. This is a session configuration bug, not a network connection error.

Do not guess internal key names to read or update session data directly. Namespaces and key formats are implementation/version details. Use the repository API to read, save, and delete sessions; use Redis tools for bounded inspection when investigating issues.

## 6. Which Repository Will Manage Sessions?

Spring Session Data Redis provides repository implementations for different needs. Depending on version and configuration, the application may use an ID-lookup repository or an index-capable repository.

| Need | Required Capability |
| --- | --- |
| Restore a session from a cookie ID | `SessionRepository.findById(id)` |
| Create, update, and delete sessions | `createSession`, `save`, `deleteById` |
| Find all sessions by principal | Repository supporting principal indexing, such as `RedisIndexedSessionRepository` |
| Use Servlet `HttpSession` | `SessionRepositoryFilter` registered in the Servlet chain |
| Use WebFlux `WebSession` | Reactive repository and corresponding WebFlux configuration |

With Spring Boot, auto-configuration can create the repository and filter when matching dependencies and properties are present. If you manually declare `@EnableRedisHttpSession` or `@EnableRedisIndexedHttpSession`, understand how manual configuration interacts with Boot auto-configuration. Avoid declaring two repositories or two filters managing the same session type. Inspect the actual repository bean rather than guessing the implementation merely from seeing a Redis dependency in your build file.

If you need to find all sessions belonging to a username, setting `spring.session.redis.namespace` alone is not enough. A namespace only isolates storage regions; it does not create a principal index. You need an indexed repository, consistent principal resolution, and tests verifying the index updates on creation, ID rotation, logout, and session expiration.

## 7. Cookies and Session Config Are Not Redis Connection Config

Session cookies are the protocol for exchanging the session ID between browser and application. Attributes such as cookie name, `Path`, `Domain`, `HttpOnly`, `Secure`, and `SameSite` do not control the Redis host, port, or password.

Example cookie configuration in Spring Boot:

```yaml
server:
  servlet:
    session:
      cookie:
        name: SESSION
        http-only: true
        secure: true
        same-site: lax
```

When using Spring Session, cookies can be issued by Spring Session's `CookieSerializer`. Spring Boot may integrate certain cookie properties depending on version and auto-configuration, yet a custom `DefaultCookieSerializer` bean can override the effective settings. Confirm which serializer is active and inspect the `Set-Cookie` header in actual responses.

`Secure=true` fits production over HTTPS. If TLS terminates at a reverse proxy, the application must recognize the scheme via trusted forwarded headers or explicitly enforce secure cookies. Never trust forwarded headers sent directly by clients; proxies must strip/overwrite incoming headers and the backend should accept traffic only from trusted proxies.

## 8. Environment-Specific Configuration

Do not use a single Redis configuration across local, test, staging, and production if environments have different endpoints, credentials, or security requirements. Split configurations by profile:

```yaml
# application-local.yml
spring:
  data:
    redis:
      host: localhost
      port: 6379
  session:
    timeout: 30m
    redis:
      namespace: portal:local:sessions
```

```yaml
# application-prod.yml
spring:
  data:
    redis:
      host: ${REDIS_HOST}
      port: ${REDIS_PORT:6379}
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      ssl:
        enabled: true
      connect-timeout: 2s
      timeout: 2s
  session:
    timeout: 20m
    redis:
      namespace: portal:prod:sessions
      flush-mode: on-save
```

The production example assumes the Redis service requires TLS and an ACL username/password. Depending on the provider, you may also need certificate configuration, Sentinel/Cluster settings, or connection pooling. Never treat illustrative values as universal defaults for every infrastructure setup.

Instances within the same environment must align on `spring.data.redis.*`, `spring.session.redis.namespace`, serializers, session timeouts, and save behavior. If a rolling deployment alters session attribute schemas, ensure old and new versions can read each other's data during the overlap window.

## 9. Flush Mode, Save Mode, and Impact on Session Data

`flush-mode` and `save-mode` affect how Spring Session writes data, not how the TCP connection to Redis is established.

Under save-on-completion (`on-save`), changes may be buffered and written when Spring Session saves the session. Immediate flushing (`immediate`) pushes changes to Redis sooner, but can generate more write operations. `save-mode` determines which changes are detected for persistence; for example, set-attribute tracking suits code that always calls `setAttribute` when values change. If code mutates an already-stored mutable object without calling `setAttribute` again, change tracking may miss the update depending on the implementation.

Example:

```java
Cart cart = (Cart) session.getAttribute("cart");
cart.add(product);

// May need to re-set the attribute so the change is explicitly detected.
session.setAttribute("cart", cart);
```

Do not pick `immediate` just to feel "safer." It can increase write volume and latency. Choose based on consistency needs, request volume, and how the application updates attributes; then test concurrent requests and monitor Redis load.

## 10. Troubleshooting by Configuration Layer

When sessions fail to work, classify the symptom before changing properties.

| Symptom | First Layer to Check | Checkpoints |
| --- | --- | --- |
| Application cannot connect to Redis | Redis connection | DNS, host/port, firewall, credentials, ACL, TLS, timeout, topology |
| Redis connects but sessions are not saved | Spring Session | Repository bean, filter registration, namespace, save/flush mode, serialization |
| Node A sees session, node B loses it | Connection and repository across nodes | Same Redis endpoint/database, namespace, serializer, and cookie ID |
| Cookie missing from response | Cookie/session integration | `SessionRepositoryFilter`, resolver/serializer, secure request flag, whether response already committed |
| Cookie issued but next request omits it | Cookie/browser/proxy | Domain, path, `Secure`, `SameSite`, HTTPS, proxy, and CORS/credentials |
| Session expires too early | Session timeout | `spring.session.timeout`, max inactive interval, access times, and TTL |
| Lookup by username returns empty | Repository/index | Use an indexed repository and principal index; namespaces do not create indexes |
| Deserialization error after deploy | Session data/schema | Serializer, class compatibility, rolling deployment, and types stored in session |

Do not convert every repository error into "session not found." An absent session and a Redis connection exception carry different operational meanings. Infrastructure errors must be logged/monitored and return appropriate failure responses; an empty lookup may simply mean the session expired or the ID does not exist.

## 11. Testing Each Layer Independently

A solid testing strategy separates verifying Redis connectivity from verifying session management.

**Test Redis connection:** Confirm the application can open a connection, authenticate, and execute a simple Redis operation via the intended connection factory. In tests, you can use Redis Testcontainers. Test TLS/ACLs if production enforces them.

**Test repository:** Create a session via the repository, set attributes, save, read back by ID, and delete. Verify data lands in the expected namespace and timeout is applied. With custom serializers, test round-trip serialization of realistic session data types.

**Test Servlet integration:** Send a request creating a session, capture the cookie, send the cookie on the next request, and verify attributes are restored. Test logout and stale cookies. Ensure `SessionRepositoryFilter` is registered in the proper order.

**Test multiple instances:** Boot two application contexts sharing Redis and the namespace. Create a session on instance A, send the same cookie to instance B, and verify matching state. If one node uses a different namespace, tests should detect that the session is not found.

**Test failures:** Simulate Redis unavailability, invalid credentials, timeouts, session expiration, and deserialization errors. Confirm the application distinguishes connection errors from missing-session cases.

## 12. Deployment Checklist

- Identify the Spring Boot version and use the matching Redis connection prefix (`spring.data.redis` or the older version's prefix).
- Configure host, port, ACLs, TLS, database, timeouts, and topology according to Redis infrastructure.
- Supply secrets from a secure environment; never commit credentials.
- Configure `spring.session.timeout`, namespace, and flush/save modes per session requirements.
- Verify the active repository and `SessionRepositoryFilter` use the intended `RedisConnectionFactory`.
- Keep namespace, serializer, and session settings consistent across all instances.
- Configure cookies separately, and inspect `Set-Cookie` and follow-up requests through HTTPS/proxies.
- Test Redis connectivity, repository CRUD, TTL, logout, serialization, and multiple instances.
- Monitor Redis latency, memory, connection pool, timeouts, and repository errors.

Separating these two configuration groups cleanly makes diagnostics much clearer: `spring.data.redis.*` lets the application connect to Redis, while `spring.session.*` controls how Spring Session manages session data inside that store. Cookies and Spring Security remain related layers with distinct responsibilities, ensuring session IDs are exchanged and login state is restored safely.
