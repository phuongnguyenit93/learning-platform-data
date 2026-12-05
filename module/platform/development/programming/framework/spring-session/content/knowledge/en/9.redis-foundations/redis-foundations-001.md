# Spring Session Data Redis and the Path from Request to Data in Redis

Spring Session Data Redis allows a Spring application to store `HttpSession` state in Redis instead of keeping sessions only in the memory of a single Servlet container. When multiple instances connect to a shared Redis, each instance can read and update the session corresponding to the browser's session ID cookie. This allows users to continue their session seamlessly when a load balancer routes requests across instances.

To understand how the integration works, you need to trace the full path of a request: the browser sends a cookie, `SessionRepositoryFilter` reads the session ID, the repository looks up the data in Redis, application code interacts with `HttpSession`, and then Spring Session saves changes and updates the expiration. Redis is the server-side store; the cookie only carries the identifier used to look up the session.

## 1. Participating Components

A Spring Session Data Redis application typically includes the following components:

| Component | Responsibility |
|---|---|
| Browser and cookie | Holds the session ID and sends it back on subsequent requests |
| `SessionRepositoryFilter` | Wraps the request/response so Servlet APIs use sessions managed by Spring Session |
| `HttpSessionIdResolver` | Reads the session ID from a cookie or header and writes/clears the ID on the response |
| `SessionRepository` | Provides the API to create, find, save, and delete sessions |
| Redis repository implementation | Translates session operations into read/write operations on data in Redis |
| `RedisConnectionFactory` | Provides Redis connections for Spring Data Redis and the repository |
| Redis server/cluster | Stores session data and auxiliary structures for expiration, indexing, or events depending on the repository |

The application typically continues to use `HttpServletRequest.getSession()`, `HttpSession.getAttribute()`, and `HttpSession.setAttribute()`. The underlying repository can change without most controllers needing to know that the data resides in Redis.

## 2. Adding Dependencies and Configuring the Redis Connection

For a Maven application using Spring Boot, you need the Spring Session Data Redis and Spring Data Redis dependencies. Library versions should be managed by Spring Boot dependency management or the project's compatible BOM.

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

In Spring Boot, connection and session configuration can be placed in `application.yml`:

```yaml
spring:
  data:
    redis:
      host: localhost
      port: 6379
      # password: ${REDIS_PASSWORD}
      # ssl:
      #   enabled: true
  session:
    timeout: 30m
    redis:
      namespace: storefront:sessions
```

`spring.data.redis.*` configures the Redis connection for Spring Data Redis. `spring.session.timeout` sets the default idle timeout for sessions. `spring.session.redis.namespace` defines the namespace prefix to isolate session data for an application or environment within the same Redis. Never commit passwords directly to source control; use a secret manager or environment variables. For production, configure TLS, authentication, network policies, and Redis access permissions according to the deployment environment.

Spring Boot can auto-configure the Redis connection factory and Spring Session repository when the appropriate dependencies are present. The exact mechanism depends on the Spring Boot and Spring Session versions. Check your application's auto-configuration and actual beans to see which repository is created.

If using explicit Java configuration, you can enable Servlet integration with an annotation:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
class RedisSessionConfiguration {
    // RedisConnectionFactory must be present in the application context.
}
```

The example annotation sets a 30-minute idle timeout. Choose one configuration mechanism appropriate for your application: Spring Boot auto-configuration or explicit Java configuration. Do not accidentally register two `SessionRepositoryFilter` beans or two competing repositories.

## 3. Request Flow from Browser to Redis

When a user sends a request with a session cookie, the high-level flow is as follows:

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant Filter as SessionRepositoryFilter
    participant Resolver as HttpSessionIdResolver
    participant Repo as Spring Session Redis Repository
    participant Redis as Redis
    participant App as Spring Security / Controller

    Browser->>Filter: HTTP request + SESSION cookie
    Filter->>Resolver: Read session ID
    Resolver-->>Filter: sessionId
    Filter->>Repo: findById(sessionId)
    Repo->>Redis: Read session data
    Redis-->>Repo: Metadata and session attributes
    Repo-->>Filter: Session or not found
    Filter->>App: Wrapped request/response
    App->>App: getSession(), getAttribute(), setAttribute()
    App-->>Filter: Complete filter chain
    Filter->>Repo: Save changes / delete session
    Repo->>Redis: Write data and update expiration
    Filter-->>Browser: Response + cookie if needed
```

Key steps:

1. **Browser sends the cookie:** The cookie contains the session ID, typically named `SESSION` under Spring Session's default configuration. The cookie name can be customized.
2. **Filter reads the ID:** `SessionRepositoryFilter` uses `HttpSessionIdResolver` to extract the ID from a cookie or header.
3. **Repository looks up the session:** The filter asks the repository to find the session by ID. The repository translates this request into Redis operations.
4. **Request is wrapped:** If the session is found, the application sees an `HttpSession` representing the session stored in Redis. If not found, `getSession(false)` returns `null`; `getSession()` can create a new session.
5. **Application code operates:** Controllers or Spring Security read/write the session via the Servlet API.
6. **Changes are saved:** When the request completes according to the flush/save mechanism, the repository writes metadata and attributes to Redis while updating the expiration.
7. **Response is returned:** If a session ID was created or changed, the resolver writes the appropriate cookie to the response.

If the application does not call `getSession()` or no component requires a session, the request may not create a new session. This is why you should use `getSession(false)` for status-check endpoints to avoid creating empty sessions unintentionally.

## 4. Example of Reading and Writing a Session in a Controller

A controller does not need to call Redis directly. It interacts through `HttpSession`, while Spring Session handles storage:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ShoppingSessionController {

    @PostMapping("/shopping/session/start")
    ResponseEntity<String> start(HttpServletRequest request) {
        HttpSession session = request.getSession(true);
        session.setAttribute("cartId", "CART-2026-001");
        session.setMaxInactiveInterval(30 * 60);
        return ResponseEntity.ok("Session initialized");
    }

    @GetMapping("/shopping/session/cart")
    ResponseEntity<String> cart(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return ResponseEntity.notFound().build();
        }

        String cartId = (String) session.getAttribute("cartId");
        if (cartId == null) {
            return ResponseEntity.notFound().build();
        }
        return ResponseEntity.ok(cartId);
    }
}
```

The first request creates a session and writes `cartId`. The browser receives a cookie containing the session ID. The next request sends that cookie; the filter loads the session from Redis and the controller reads `cartId` back. If the load balancer routes the second request to another instance, that instance can still read the same data because the repository is shared.

In real-world applications, avoid storing sensitive information or large objects in the session. The example above only illustrates a cart identifier. Important business data should live in the business database; the session should only hold the information needed to associate requests with user state.

## 5. How Session Data Is Organized in Redis

Spring Session does not store an entire Java object in a single simple Redis variable. The repository converts metadata and session attributes into Redis data structures appropriate for the implementation. The repository may maintain additional structures for expiration, principal lookups, or event publishing.

Logically, session data includes:

- **Session ID:** The identifier key used to look up the session.
- **Creation time:** The timestamp when the session was created.
- **Last accessed time:** The last recorded access timestamp.
- **Max inactive interval:** The idle timeout of the session.
- **Session attributes:** Name/value pairs stored by the application or Spring Security.
- **Expiration metadata:** Information that helps the repository identify expired sessions and clean up data.

A namespace groups an application's keys. For example, `storefront:sessions` is a namespace set by the application; exact key names and structural partitioning are managed by the repository implementation version. Do not build business logic around internal key names, because the storage layout may change across Spring Session versions.

With an index-supporting repository such as `RedisIndexedSessionRepository`, Spring Session can maintain an additional principal index to look up sessions by user. If the application needs to query by principal, you must choose an indexed repository and ensure the principal is resolved by the resolver. Basic session repositories do not inherently support all index lookup operations.

## 6. TTL and Session Expiration in Redis

TTL (time to live) is the duration a key is retained by Redis before expiring. In Spring Session, the idle timeout is used to determine when a session is no longer valid. The Redis repository manages expiration metadata and appropriate TTLs so that expired data is handled properly.

When a valid request uses the session, `lastAccessedTime` is updated. The inactivity deadline is recalculated based on `maxInactiveInterval`. The repository updates the corresponding expiration when saving the session. When there are no requests within the timeout period, the session expires logically and Redis/the repository can clean up the data according to the expiration mechanism.

Do not assume that all keys supporting a session share the same TTL or are physically deleted at the exact same moment. Some implementations maintain auxiliary keys to support detecting and publishing expiration events. The repository may need to handle expiration events to clean up related structures. Therefore, auxiliary data may still appear in Redis for some time after the session becomes invalid.

Idle timeout differs from absolute timeout. If a user sends requests regularly, the idle timeout is refreshed and the session can live longer than the initial timeout interval. If business requirements demand a cap on total login age, the application must implement a separate absolute timeout based on `creationTime` or an authentication timestamp.

## 7. Inspecting Redis in Operations

You can use `redis-cli` to verify connectivity and inspect data at an operational level. For example:

```text
PING
INFO server
INFO memory
SCAN 0 MATCH 'storefront:sessions:*' COUNT 100
```

`PING` checks whether Redis responds; `INFO` provides server and memory details; `SCAN` iterates through keys in batches to inspect a namespace. In production, avoid using `KEYS *` because it can block Redis when there is a large number of keys. Also do not query or print all session attributes to terminals/logs because they may contain authentication data.

Once a specific key is identified via authorized operational tooling, you can use `TYPE` or `TTL` to understand the data type and remaining lifetime of that key. TTL results must be interpreted according to the specific repository structure; do not conclude a session is still valid merely because an auxiliary key still exists. The reliable way to check session state is through the Spring Session API or by making a test request with the appropriate cookie.

Metrics to monitor include:

- Redis availability, connection pool usage, timeouts, and latency.
- Memory usage, eviction count, and key count per namespace.
- Rates of requests failing to find a session or unexpectedly creating new sessions.
- Serialization/deserialization errors and session write errors.
- Redis client timeout, failover, and reconnect rates.
- Active/expired session counts if the repository or metrics system provides suitable metrics.

Do not include raw session IDs in metrics labels, as this causes high cardinality and exposes credentials. Use aggregated metrics by application, environment, or outcome type.

## 8. Serialization Considerations for Session Attributes

Redis stores data as bytes/strings and data structures, so session attributes must be converted by the repository's serializer. Whether a Java object can be stored depends on the configured serializer and library versions.

If using a serializer based on Java serialization, attributes generally need to implement `Serializable` and classes must remain compatible during deserialization. If using JSON or another serializer, data types must fit the serializer and schema/version changes must be managed carefully. Avoid storing:

- `HttpServletRequest`, `HttpServletResponse`, or request-bound objects.
- Sockets, streams, file handles, connections, or open resources.
- Large objects, objects with complex reference graphs, or data that mutates continuously.
- Internal classes that change frequently without a compatibility plan for rolling deployments.

Store small, stable values such as user ID, cart ID, locale, or essential metadata. For data that can change independently, store it in the business database and keep only a reference key in the session.

When deploying a new application version while old sessions still exist, the serializer and model must be able to read data written by the previous version during the rolling deployment window. If an incompatible class or format change is introduced, plan for session expiration/migration or use a versioned data format.

## 9. Operating Redis for Shared Sessions

Redis becomes a critical dependency for authentication flows and user state. If Redis is unavailable, the application may be unable to load or save sessions. Design Redis as a production service with monitoring, capacity planning, and recovery procedures.

### Availability and Connectivity

- Use a Redis deployment with appropriate HA, such as managed Redis, Sentinel, or Redis Cluster depending on infrastructure requirements.
- Configure reasonable connection/command timeouts and connection pools; avoid letting web requests wait too long on Redis.
- Use TLS and authentication when connecting over untrusted networks.
- Restrict the application's Redis permissions to the necessary database/namespace and commands according to platform capabilities.
- Test application behavior during Redis restarts, failovers, network partitions, or connection pool exhaustion.

### Memory and Eviction

Sessions are data supporting authentication and user state. If Redis hits `maxmemory` and the eviction policy removes session keys prematurely, users can be logged out unexpectedly. Estimate capacity based on concurrent session counts, attribute sizes, and retention times; set alerts on memory headroom and evictions.

Do not share session Redis with workloads that could cause unexpected session evictions without evaluating memory policies. Separate instances, clusters, databases, or at least namespaces according to isolation and operational requirements.

### Persistence and Recovery

Depending on requirements, Redis can use RDB snapshots, AOF, or a managed service with backup/restore mechanisms. Sessions can typically be recreated when users log in again, but losing all sessions can cause widespread logouts. Define acceptable risk, recovery objectives, and user impact. Do not assume Redis persistence alone replaces backups/HA or guarantees zero data loss.

## 10. Multiple Instances Sharing Redis

For sessions to work consistently behind a load balancer, all instances must use:

- The same Redis deployment or equivalent logical endpoint.
- The same database/namespace and repository configuration.
- The same cookie name, cookie path/domain, SameSite setting, and ID resolver strategy.
- Compatible serializers and the same data versioning rules.
- Identical idle timeout, absolute timeout, and security policies.

For example, instance A creates a session and stores `cartId` in Redis. The next request may arrive at instance B. B receives the session ID cookie, looks up the same session in Redis, and reads `cartId`. If B points to a different Redis database or namespace, the repository will not find the session and the user may be treated as unauthenticated.

Sticky sessions at the load balancer do not replace shared Redis. Sticky sessions only attempt to keep requests on one node; they do not protect data when a node restarts or loses connectivity. Spring Session Data Redis keeps sessions independent of a single instance's local memory.

## 11. Integration Testing the Path to Redis

Testing controllers with mock sessions only verifies application logic, not the Redis repository. You should have integration tests using a real Redis instance, such as Redis Testcontainers or a dedicated test environment.

A test scenario might include:

1. Start the application with Spring Session Data Redis and a Redis test instance.
2. Send a request that creates a session and writes an attribute.
3. Extract the session ID cookie from the response.
4. Send a follow-up request with that cookie; verify the attribute is read back.
5. Send a second request through another instance using the same Redis; verify the session is still found.
6. Call `invalidate()` and verify subsequent requests can no longer access the old session.
7. Set a short idle timeout in the test and verify the session expires after the inactivity period.
8. Verify that attribute data can be deserialized after being saved and reloaded by the repository.
9. Test Redis failures or restarts in an isolated environment to observe how the application responds.

Avoid using long `Thread.sleep()` calls to test multiple timeouts. You can configure short timeouts in tests, inspect state via the repository, and use clock/test abstractions when testing absolute timeout logic. Tests must clean up their own namespace data after running so they do not affect shared environments.

## 12. Common Issues and Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Every request creates a new session | Cookie not sent, wrong resolver, or Redis repository cannot find the ID | Check `Set-Cookie`, request Cookie header, cookie path/domain, and repository |
| Slow requests when reading session | Redis latency, exhausted connection pool, or network timeouts | Monitor latency, pool metrics, timeouts, and Redis client logs |
| Users logged out unexpectedly | Redis eviction, short timeout, failover, or instances using different namespaces | Check memory/eviction, session timeout, and configuration across instances |
| Deserialization errors after deploy | Incompatible class/serializer changes with existing sessions | Check stack traces, serializer, and data compatibility across rolling deployments |
| Session expired but auxiliary keys remain | Repository has auxiliary expiration/index structures and cleanup is incomplete | Check state via Spring Session API; do not judge from a single key |
| Redis out of memory | Many sessions or oversized attributes, shared workloads | Check memory, session count, attribute sizes, and eviction policy |
| Redis connection lost | Redis restart/failover, DNS/network issue, or wrong credentials | Check health, connection factory, TLS, authentication, and retry policy |
| Only some nodes fail to see sessions | Different database, namespace, cookie serializer, or data version | Compare configurations and test alternating requests across nodes |

When troubleshooting incidents, do not bulk-delete session keys to "clean up" without understanding the impact. Never run `FLUSHDB`/`FLUSHALL` on a shared Redis. Session deletion should go through the Spring Session API or controlled operational procedures.

## 13. Implementation Principles

- Spring Session Data Redis translates `HttpSession` APIs into session data in Redis via `SessionRepositoryFilter` and a repository.
- The cookie carries only the session ID; metadata and attributes are stored server-side.
- Configure dependencies, Redis connection, namespace, and idle timeout consistently across instances.
- Use Servlet/Spring Session APIs to manipulate sessions; do not depend directly on internal Redis repository keys.
- Understand TTL and expiration metadata; the time auxiliary keys are cleaned up does not necessarily match the moment a session becomes invalid.
- Choose serializers and session attributes that are small, safe, and compatible across deployments.
- Monitor Redis availability, latency, memory, eviction, serialization errors, and failed session lookup rates.
- Test with a real Redis instance and at least two application instances to verify the path from cookie to Redis data.
