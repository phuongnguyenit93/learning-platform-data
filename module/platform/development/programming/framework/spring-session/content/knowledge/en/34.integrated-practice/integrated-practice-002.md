# Migrating from In-Memory Sessions to Redis and Verifying Across Two Nodes

In a Spring application running on a single server, in-memory sessions can meet initial needs. When deploying multiple instances, each instance has its own memory. If the initial request creates a session on node A but a subsequent request reaches node B, B has no knowledge of the state A saved. Sticky sessions can mitigate this symptom, but they do not share data and do not protect well against node restarts.

Spring Session decouples the session API from the storage backend. Once switched to Redis, multiple instances can read and write to the same repository. This hands-on practice migrates an in-memory configuration to Redis, runs two nodes from the same application, and verifies that a single cookie works back and forth between the two nodes. Afterward, it verifies restarts, logout, TTL, misconfigurations, and cutover.

## 1. Objectives and Target Architecture

- Node A and node B run the same application version.
- Both connect to the same Redis deployment and namespace.
- Both use the same cookie name, path, domain, serializer, and session policy.
- A session created on A is read and updated on B.
- The session survives when the node that created it restarts, provided Redis still holds valid data.
- Invalidation on one node takes effect when the next request reaches the other node.
- No dependency on sticky sessions.

~~~mermaid
flowchart LR
    C[Browser / HTTP client]
    LB[Load balancer]
    A[Spring node A]
    B[Spring node B]
    R[(Shared Redis)]
    C --> LB
    LB --> A
    LB --> B
    A <--> R
    B <--> R
~~~

The cookie only carries the session ID. Session state resides in Redis. Nodes A and B do not need to share a heap; they need to agree on how to interpret the ID and the serialized data.

## 2. Distinguishing In-Memory Sessions from Spring Session Redis

| Storage Type | Where State Resides | Behavior When Requests Hit Another Node |
|---|---|---|
| Default Servlet container HttpSession | Container/node memory | Other nodes usually cannot find the session |
| Spring Session with MapSessionRepository | Application in-memory Map | Each instance has its own map unless sharing an implementation |
| Spring Session with Redis | Shared Redis | Any node with matching configuration can find the session |
| Spring Session with JDBC | Shared database | Any node with matching schema/repository can find the session |

`MapSessionRepository` is useful for tests or simple applications, but it is not a distributed store merely because it implements `SessionRepository`. A `Map` inside a JVM still belongs to a single process.

In this guide, the target is a Servlet application using Spring Session Redis. If the application uses WebFlux, it must use `WebSession` and the corresponding reactive Redis repository; do not apply Servlet filters or `HttpSession` directly to WebFlux.

## 3. Pre-Migration Inventory

Record the following:

- Spring Boot, Spring Framework, Spring Security, and Spring Session versions.
- How `HttpSession` is currently created and configured.
- Cookie name, path, domain, `Secure`, `HttpOnly`, `SameSite`, and cookie expiration.
- Session timeout and absolute lifetime if applicable.
- Attributes: names, data types, approximate sizes, and sensitivity levels.
- Custom Java objects, JPA entities, proxies, or large data stored in the session.
- Code relying on `JSESSIONID`, session IDs, or container-specific APIs.
- Security configuration and secrets that all nodes must share.

Locate places that read session IDs directly, write cookies manually, or query container-specific sessions. With Spring Session, the repository and filter manage the session lifecycle; application code should work through `HttpSession`.

### 3.1. Checking Attribute Serializability

Redis must store serialized data. Avoid putting into the session:

- Connections, streams, threads, request/response objects.
- Entity graphs with lazy proxies or circular references.
- Objects incompatible across node versions.
- Large files or byte arrays.
- Caches or unbounded business lists.

Prefer storing reference IDs such as `cartId`, `orderId`, or `workflowId`. Keep session payloads small to reduce RAM, network usage, and per-request serialization cost.

## 4. Preparing a Dedicated Redis Instance for Practice

Run a dedicated Redis instance for development/testing; do not use production Redis or an instance holding data from other applications:

~~~bash
docker run --name spring-session-practice-redis -p 6379:6379 -d redis:7
~~~

Verify Redis is ready:

~~~bash
docker exec spring-session-practice-redis redis-cli PING
~~~

The expected output is `PONG`. If the environment does not use Docker, you can use a locally installed Redis or a dedicated test Redis service. Record the host, port, credentials, TLS, and allowed database/namespace.

Do not expose test Redis to the Internet. In shared environments, use authentication/ACLs and network policies; never put real passwords in committed configuration files.

## 5. Adding the Spring Session Redis Dependency

With Spring Boot, use the project's dependency management/BOM to keep versions compatible. Commonly required dependencies:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.session</groupId>
    <artifactId>spring-session-data-redis</artifactId>
</dependency>
~~~

Servlet applications also require the corresponding web starter. Do not manually specify a Spring Session version different from what Spring Boot manages without checking the compatibility matrix. If the project uses a dedicated integrated Spring Session Redis starter for the active Boot version, follow the project's dependency management approach; avoid adding overlapping dependencies that cause duplicate configuration.

After adding dependencies, confirm the application starts and has a `RedisConnectionFactory`. Simply having a Redis client dependency does not prove requests are using Spring Session Redis; Spring Session configuration or auto-configuration must be enabled properly.

## 6. Enabling Spring Session Redis for Servlet

There are two common approaches: letting Spring Boot auto-configuration create the repository, or configuring it explicitly via annotations. Choose one approach as the primary configuration source; do not enable two different repository configurations at the same time.

### 6.1. Example Using Spring Boot Properties

In `application.yml`:

~~~yaml
server:
  port: 8080
  servlet:
    session:
      cookie:
        name: SESSION
        http-only: true
        secure: false
        same-site: lax
spring:
  session:
    timeout: 30m
    redis:
      namespace: spring:session:practice
      flush-mode: on-save
      save-mode: on-set-attribute
  data:
    redis:
      host: localhost
      port: 6379
~~~

Properties may vary across Spring Boot versions. Check the configuration metadata/properties for the exact version in use, especially prefixes for Redis and cookies. For applications behind an HTTPS reverse proxy, set `Secure=true` and configure forwarded headers properly so the application recognizes the original request used HTTPS.

The namespace must be identical on both nodes. If sharing Redis across multiple applications, assign distinct namespaces to prevent key collisions. Do not use the shared default namespace for unrelated systems.

### 6.2. Example Annotation Configuration

If the application manages Spring Session via Java configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.FlushMode;
import org.springframework.session.SaveMode;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(
    maxInactiveIntervalInSeconds = 1800,
    redisNamespace = "spring:session:practice",
    flushMode = FlushMode.ON_SAVE,
    saveMode = SaveMode.ON_SET_ATTRIBUTE
)
public class RedisSessionConfiguration {
}
~~~

This example is for Servlet. If using this annotation configuration, do not configure another repository alongside auto-configuration. Ensure `RedisConnectionFactory` is created.

`ON_SAVE` batches changes and flushes when the repository saves the session; `ON_SET_ATTRIBUTE` works well when the application calls `setAttribute`/`removeAttribute` explicitly. If code mutates objects in place, test `SaveMode`; modifications inside collections may not be detected as expected. Do not switch blindly to `ALWAYS` as it can increase serialization and write load.

## 7. Cookies Must Match Across Both Nodes

Cookies are how the browser carries the session ID across requests. For two nodes to share the same session, align on:

- Cookie name, for example `SESSION`.
- Path and Domain.
- `Secure`, `HttpOnly`, and `SameSite`.
- How the session ID is encoded/decoded.
- Cookie expiration policy.

Cookies are not bound to ports. When two nodes run on `localhost` at ports 8081 and 8082, an HTTP client can send the same cookie to both ports if host and path match. When deployed behind a load balancer, the browser typically sees only one shared hostname.

Do not let node A issue a cookie named `SESSION` while node B expects `JSESSIONID`. Do not configure different domains across nodes. When running HTTPS behind a proxy, verify `Set-Cookie` carries `Secure` as intended.

A session ID is a bearer credential. Never log `Cookie` or `Set-Cookie`, and never put IDs in URLs, metric labels, exception messages, or support screenshots.

## 8. Preparing Two Nodes from the Same Artifact

Build a single artifact, such as `app.jar`, then run two processes with identical configuration, differing only by node identifier and port:

~~~bash
java -jar app.jar --server.port=8081 --spring.data.redis.host=localhost --spring.data.redis.port=6379 --spring.session.redis.namespace=spring:session:practice
~~~

~~~bash
java -jar app.jar --server.port=8082 --spring.data.redis.host=localhost --spring.data.redis.port=6379 --spring.session.redis.namespace=spring:session:practice
~~~

If configured via annotations, the namespace and timeout live in Java configuration; do not expect command-line properties to override annotation attributes. Pass node/port configuration through environment variables or dedicated properties. Both nodes must use the same Redis, namespace, cookie policy, serializer, and session timeout.

Do not use two different namespaces to separate nodes. Doing so creates two isolated session stores and causes cross-node verification to fail by design.

## 9. Creating a Practice Endpoint to Observe Sessions

In a practice/test profile, create a simple controller to increment a session counter, read state, and invalidate. Do not ship this endpoint to production without a business reason and proper protection.

~~~java
import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SessionPracticeController {

    @GetMapping("/practice/session")
    Map<String, Object> read(HttpSession session) {
        Integer count = (Integer) session.getAttribute("count");
        return Map.of("count", count == null ? 0 : count);
    }

    @PostMapping("/practice/session/increment")
    Map<String, Integer> increment(HttpSession session) {
        Integer previous = (Integer) session.getAttribute("count");
        int next = previous == null ? 1 : previous + 1;
        session.setAttribute("count", next);
        return Map.of("count", next);
    }

    @PostMapping("/practice/session/logout")
    ResponseEntity<Void> logout(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }
        return ResponseEntity.noContent().build();
    }
}
~~~

This example uses the Jakarta Servlet API for Spring Boot 3+/Spring Framework 6+. Older Spring versions use `javax.servlet` instead of `jakarta.servlet`. The `increment` endpoint uses POST because it mutates state. If Spring Security enables CSRF, HTTP tests must send a valid CSRF token; do not disable CSRF in production just to simplify a practice exercise.

This counter is only for sequential verification between two nodes. Two concurrent `increment` requests can read the same value and overwrite each other. Do not use a session attribute as a business counter or rate limiter requiring atomicity.

## 10. Step-by-Step Verification Across Two Nodes

Use the same cookie jar for both nodes. Example with curl:

~~~bash
# Create or update session on node A
curl -i -c session-cookie.txt -b session-cookie.txt -X POST http://localhost:8081/practice/session/increment

# Read the same session on node B
curl -i -c session-cookie.txt -b session-cookie.txt http://localhost:8082/practice/session
~~~

Expected result: node B reads `count: 1`. Continue:

~~~bash
# Increment counter on node B
curl -i -c session-cookie.txt -b session-cookie.txt -X POST http://localhost:8082/practice/session/increment

# Read again on node A
curl -i -c session-cookie.txt -b session-cookie.txt http://localhost:8081/practice/session
~~~

Expected result: node A reads `count: 2`. The cookie jar retains cookies from responses and sends them back on requests. If the application enables CSRF, obtain the token per Spring Security configuration and send it in the POST; the condensed commands above assume the practice endpoints do not require a token or the test client adds a valid one.

To verify a cookie is issued, inspect the `Set-Cookie` header without copying the session ID value into documentation or logs. You can verify the cookie name and `Secure`/`HttpOnly`/`SameSite` attributes without exposing the value.

### 10.1. Do Not Use Sticky Sessions During This Test

Call ports 8081 and 8082 directly to guarantee requests traverse two different processes. Calling only a load balancer URL with sticky routing may send all requests to node A, failing to prove the shared repository.

## 11. Verifying Node Restart

After creating a session on node A and reading it on B:

1. Keep the cookie jar intact.
2. Stop node A.
3. Send a request with the old cookie to node B.
4. Confirm B can still read the saved `count`.
5. Restart node A with the same Redis configuration.
6. Send a request to A and confirm the session is still restored.

If the session disappears after A restarts, check whether the application still uses local sessions, whether namespaces differ, whether Redis restarted/flushed, or whether the cookie was altered. With Redis persistence disabled, restarting Redis can lose data; session survival depends on Redis persistence/HA configuration.

## 12. Verifying Cross-Node Logout/Invalidation

With the existing cookie jar:

~~~bash
# Invalidate session via node B
curl -i -c session-cookie.txt -b session-cookie.txt -X POST http://localhost:8082/practice/session/logout

# Send the cookie jar again to node A
curl -i -c session-cookie.txt -b session-cookie.txt http://localhost:8081/practice/session
~~~

Expected result: the old session is no longer restored; the request to A creates a new session or returns state according to application policy. The cookie jar may be updated if the logout response sends `Set-Cookie` to delete the cookie. To verify the old ID is rejected, save the old cookie separately in a test variable before logout and resend it; do not print that value to output.

Logout via Spring Security can clear `SecurityContext`, invalidate the session, and delete cookies per configuration. The endpoint test above only checks Servlet session invalidation; a separate test through the real logout flow is needed to prove full Spring Security integration.

## 13. Verifying TTL and Idle Timeout

The 30-minute timeout in the example is the max inactive interval. For testing, use a shorter timeout in a dedicated profile, such as 30 seconds:

1. Create a session via node A.
2. Send a request via B before expiration and confirm state remains.
3. Wait past the idle timeout without sending requests.
4. Resend the old cookie to A or B.
5. Confirm the old session is no longer restored.

Distinguish logical expiration from physical deletion. The repository may reject an expired session before Redis keys or indexes are fully cleaned up. Do not require cleanup to occur at the exact instant of timeout.

Avoid long sleeps in test suites when polling with a deadline works. With real Redis TTL, Reactor virtual time does not control the Redis server clock. Separate logical timeout tests from physical cleanup tests.

## 14. Confirming Redis Actually Holds the Session

In a practice environment, you can use Redis CLI to check the namespace and key count, while avoiding printing session IDs or payloads. Example:

~~~powershell
redis-cli --scan --pattern 'spring:session:practice:*' | Measure-Object
~~~

The command above illustrates counting results in PowerShell when `redis-cli` is in `PATH`. In bash, you can pipe to `wc -l`. Never run `KEYS *` on production Redis; this command can block the server when the keyspace is large. `SCAN` still needs scope limits, sampling, or execution outside the request path.

Do not use `GET`/`HGETALL` to dump entire sessions into the terminal. Payloads may contain `SecurityContext`, user information, or tokens. If data verification is needed, use test repository APIs or sanitized aggregate statistics.

## 15. Migrating from Local Sessions: Cutover and Existing Users

Enabling Spring Session Redis does not automatically migrate sessions residing in Servlet container memory or `MapSessionRepository` to Redis. The two repositories do not share data automatically.

A simple and safe cutover typically accepts having users sign in again:

1. Deploy the application version with Spring Session Redis.
2. Use a new cookie name or actively expire the old cookie.
3. Old sessions are not found in Redis and therefore are not restored.
4. Users re-authenticate and receive a new session ID.
5. All new nodes use the shared Redis repository.

If keeping the same cookie name, old session IDs may be sent to Spring Session without existing in Redis; the application normally creates a new session per policy. However, changing the cookie name or expiring the old cookie creates a cleaner cutover boundary, especially when multiple applications share a domain.

If the business requires preserving logged-in sessions, design a dedicated migration mechanism: read the old session from an authoritative source, verify identity, transfer permitted data, and issue a new ID. You cannot simply copy a local session ID to Redis without migrating the session data. Any bridge mechanism must be time-bounded, replay-resistant, and must not retain old credentials beyond policy.

## 16. Synchronizing Security Configuration Across Nodes

Two nodes sharing a session store still need compatibility across:

- Spring Boot/Spring Session/Spring Security versions.
- Serialization formats and class definitions.
- `SecurityContext` and authentication principal representations.
- Cookie serializers/resolvers.
- Session timeout and rotation policies.
- Secrets used to sign or encrypt application data if session attributes contain data depending on those secrets.
- CSRF/session fixation/logout configurations.

Do not deploy nodes A and B with two incompatible class versions while both read/write complex session objects. Rolling deployments must ensure the new version can read sessions created by the old version, and vice versa while both versions run concurrently if old nodes still receive traffic.

If the serializer is Java serialization, class changes can prevent old sessions from deserializing. Use stable DTOs, version the data, and plan session expiration/migration when schemas change.

## 17. Automated Testing with Two Application Instances

A complete integration test can start a Redis test container and two application contexts/instances:

1. The Redis container is created once per test class or suite.
2. Nodes A and B use the same host/port, test namespace, and cookie policy.
3. Each node has its own server port.
4. A web client sends a request to A and captures `Set-Cookie`.
5. The same cookie is sent to B.
6. B updates the session; A reads the result back.
7. Test invalidation via B and verify A can no longer access the old session.
8. Clean up the test namespace when finished.

If running two `SpringApplication` contexts in the same JVM, assign separate bean/context names and close both after the test. If using two processes, use the same artifact and environment variables; log by node ID without logging session IDs.

A single-node test against real Redis only proves the repository can connect to Redis. It does not prove two nodes share the same namespace, cookie settings, and serializer. Cross-node testing is mandatory for this practice objective.

## 18. Testing Configuration Errors and Failures

| Test | How to Trigger | Expected Result |
|---|---|---|
| Node uses different namespace | Change namespace on B | B cannot find A's session; test must detect mismatch |
| Node uses different Redis | Change host or database on B | Sessions are not shared; configuration must be checked |
| Different cookie name | Change cookie name on B | B does not accept A's cookie |
| Incompatible serializer | Use intentionally different class/config | Read error is detected, no default privileges granted |
| Redis unavailable | Stop test Redis | Requests requiring session fail per policy; no fake authentication |
| Node A restarts | Stop and restart A | B still reads session if Redis retains data |
| Redis restarts without persistence | Restart test Redis | Sessions may be lost; test demonstrates persistence dependency |
| Session expires | Wait past idle timeout | Old cookie does not restore expired session |
| Logout on another node | Invalidate via B | A does not restore old session |

Do not run destructive tests on shared Redis. Every scenario must use isolated test instances, namespaces, and data.

## 19. Common Issues and Fixes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Node A reads it, B creates a new session | Different namespace or Redis endpoint | Compare runtime configuration of both nodes |
| Each node has its own counter | App still uses local/in-memory sessions | Verify Spring Session filter/repository is actually active |
| Cookie keeps changing | Inconsistent cookie policy, proxy, or resolver | Align cookie name/path/domain and forwarded headers |
| Node B fails to deserialize | Incompatible classes or serializer | Align artifacts and serialization schema |
| Session lost after node restart | Data only in heap or Redis lost data | Verify repository and Redis persistence/HA |
| Logout on B yet A still reads session | Different store/namespace or stale request overwrote | Check config, stale saves, and invalidation mechanism |
| Redis RAM grows rapidly | Large payloads, long TTL, or too many sessions | Shrink payloads, set timeouts, and monitor memory |
| Redis write errors when memory full | Unsuitable maxmemory policy or capacity | Increase headroom, alert, and handle write errors |
| POST test returns 403 | Missing CSRF token or blocked by security chain | Send valid CSRF token and authenticate per config |
| Tests pass but production fails | Tested only mock/local or sticky routing | Test two real instances with real Redis, disable sticky routing |

## 20. Pre-Deployment Checklist

- [ ] Confirm whether the app uses Servlet `HttpSession` or WebFlux `WebSession`.
- [ ] Select the right Spring Session Redis module and compatible version.
- [ ] Have only one clear repository configuration.
- [ ] Redis host, credentials, TLS, and namespace match across nodes.
- [ ] Cookie name/path/domain/`Secure`/`HttpOnly`/`SameSite` match.
- [ ] Session timeout and serializer match.
- [ ] Session attributes are small, serializable, and hold no open resources.
- [ ] Both nodes run the same artifact or verified compatible versions.
- [ ] Create session on A, read and update on B, read back on A.
- [ ] Restart A and verify B still reads the session.
- [ ] Invalidate on B and verify A rejects the old session.
- [ ] Test TTL, Redis unavailability, and serialization failures.
- [ ] Do not rely on sticky sessions for state.
- [ ] Do not log cookies, session IDs, or sensitive payloads.
- [ ] Have a cutover plan for local sessions and users needing to re-login.

## 21. Results to Record

Once completed, record test results without secrets:

| Check | Expected Result |
|---|---|
| Redis PING | PONG |
| Node A creates session | Success |
| Node B reads session A | Reads identical state |
| Node B updates session | Success |
| Node A reads back | Receives updated state |
| Node A restarts | Session persists if Redis retains data |
| Logout on B | Old cookie cannot access old state on A |
| TTL | Session expires per idle timeout |
| Namespace mismatch test | Non-sharing detected |
| Security/cookie | Correct attributes, no ID leaked |

Do not include session IDs, cookie values, Redis passwords, or payloads in reports. Record only application version, sanitized test namespace, node/port, timestamp, and pass/fail.

Migrating from in-memory sessions to Redis changes where state is stored and how session lifecycles operate. Results are only confirmed when the same cookie works across two independent processes, changes on one node are visible on the other, and invalidation/expiration take effect cross-node. Properly configuring Redis while testing only a single node does not prove Spring Session's session-sharing objective.
