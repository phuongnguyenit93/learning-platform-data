# Testing Node Switching to Prove Sessions Do Not Depend on a Single JVM

Spring Session lets multiple instances of the same application share a common session store such as Redis or JDBC. To prove sessions do not depend on a single JVM's memory, create a session while a request is handled on node A, send that exact same session cookie to node B, verify node B reads the saved attribute, update the attribute on B, and read it back from A. Afterward, stop A and continue sending requests to B to verify the application keeps serving even when an application node goes down.

This test must preserve the exact session cookie across requests and ensure both nodes use the same repository, namespace/schema, serializer, timeout, and compatible application configuration. If the load balancer has sticky sessions enabled, requests may keep hitting A, giving the illusion of session sharing even though node B was never exercised. Therefore, test each node directly first, then test through the load balancer.

## 1. Test Objective and Scope

A traditional Servlet session stored by the container in JVM heap can exist only on the instance that created it. If the next request routes to another instance, that node lacks the session in local memory and may treat the user as anonymous or create a brand-new session.

With Spring Session, `SessionRepositoryFilter` replaces default `HttpSession` storage with the configured repository. Multiple application nodes can load and save the same session through the shared store. The session ID cookie is still sent by the browser; session data is supplied by the repository to whichever node handles the request.

The test must prove four things:

1. Node A creates a session and writes an attribute with an easily observable value.
2. Node B receives the same session ID via cookie and reads that exact attribute.
3. Node B updates the attribute; node A reads the updated value, proving both nodes read and write the same repository.
4. When node A stops, node B still restores the session and serves subsequent requests.

This test does not prove the datastore can never lose data during Redis/database failover. It only proves sessions are not bound to a single application JVM heap while the shared repository is up.

## 2. Required Architecture

Each instance runs the same application version and compatible Spring Session configuration. They connect to a single logical Redis endpoint or the same JDBC database/schema. The load balancer distributes HTTP requests across nodes, while session data resides outside the JVMs.

```mermaid
flowchart TD
    C[Client holding SESSION cookie] --> LB[Load balancer]
    LB --> A[Application node A :8081]
    LB --> B[Application node B :8082]
    A --> FA[SessionRepositoryFilter]
    B --> FB[SessionRepositoryFilter]
    FA --> R[(Shared Spring Session repository)]
    FB --> R
    R --> D[(Redis or JDBC database)]
```

Nodes A and B can have separate heaps, thread pools, and process IDs. The only thing they must share for sessions is the repository and related settings. Java objects do not need to be shared directly between two JVMs; each node deserializes session data into local objects while processing requests.

## 3. Prerequisites Before Running the Test

Verify the following prerequisites:

- At least two instances of the same application are running concurrently.
- Each instance has a distinct identifier, such as `node-a` and `node-b`, to verify which node handled each request.
- Both nodes target the same Redis logical primary/HA endpoint or the same JDBC writer/database.
- Identical session namespace, table name, schema, serializer, and session timeout.
- Identical cookie name, path, domain, and `Secure`/`SameSite` policies.
- Spring Session filter is registered in both application contexts.
- No custom filter runs ahead of `SessionRepositoryFilter` and creates a container-local session.
- Both nodes run compatible code versions and session attribute formats.
- The test client can send the exact same cookie directly to each node, bypassing sticky routing.

If the two nodes use different Redis namespaces, different databases/schemas, or different cookie names, a failure does not prove Spring Session is broken; it indicates inconsistent configuration. Conversely, if the test accidentally sends two different cookies, node B failing to read the session is an invalid test result.

## 4. Configuring the Shared Repository

Example Redis configuration in Spring Boot:

```yaml
server:
  port: ${SERVER_PORT:8080}

spring:
  data:
    redis:
      host: ${REDIS_HOST:localhost}
      port: ${REDIS_PORT:6379}
      password: ${REDIS_PASSWORD:}
  session:
    timeout: 30m
    redis:
      namespace: demo:shared-sessions

app:
  instance-id: ${INSTANCE_ID:local}
```

The two processes can use different ports and different `INSTANCE_ID` values, yet must use the same `REDIS_HOST`, `REDIS_PORT`, credentials, namespace, and timeout. Redis property prefixes can vary across Spring Boot versions; use your project version's properties. If auto-configuration already enables Spring Session Redis, do not add `@EnableRedisHttpSession` only to create a second repository.

With JDBC, both nodes must use the same writer datasource, database/schema, and table name. If using the standard Spring Session schema, run migration/schema initialization once as part of deployment; do not let each node create a separate schema. Skeleton configuration example:

```yaml
spring:
  datasource:
    url: ${JDBC_URL}
    username: ${JDBC_USERNAME}
    password: ${JDBC_PASSWORD}
  session:
    jdbc:
      initialize-schema: never
      table-name: SPRING_SESSION
    timeout: 30m
```

Property names and auto-configuration behavior depend on Boot/Spring Session versions. Use the same logical URL to the HA writer, table name, schema, and serializer across all nodes. In production, schemas should be managed via a migration tool or DBA; `initialize-schema: never` illustrates a pre-provisioned schema.

## 5. Creating a Session Probe Endpoint

To observe which node handles each request, configure each instance with an `app.instance-id`. A write endpoint increments a counter in the session; a read endpoint uses `getSession(false)` so it does not accidentally create a new session when the cookie is invalid.

```java
import java.util.Map;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SessionProbeController {

    private final String instanceId;

    SessionProbeController(
            @Value("${app.instance-id:local}") String instanceId) {
        this.instanceId = instanceId;
    }

    @PostMapping("/probe/increment")
    Map<String, Object> increment(HttpSession session) {
        Integer current = (Integer) session.getAttribute("probeCounter");
        int next = (current == null ? 0 : current) + 1;
        session.setAttribute("probeCounter", next);
        return Map.of("instance", instanceId, "counter", next);
    }

    @GetMapping("/probe/read")
    Map<String, Object> read(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return Map.of("instance", instanceId, "sessionPresent", false);
        }

        Object counter = session.getAttribute("probeCounter");
        return Map.of(
                "instance", instanceId,
                "sessionPresent", true,
                "counter", counter == null ? 0 : counter
        );
    }
}
```

This endpoint is meant for test environments. Do not expose probe endpoints in production without authentication and access restrictions. Never return `session.getId()` or cookies in responses or logs because a session ID is a bearer credential. `instance` only confirms which node served the request; `counter` is the attribute proving data sharing.

If the application uses Spring Security, guard probe endpoints under a test profile or internal admin permissions. If CSRF is enabled, POST requests must send a valid CSRF token or run under a test profile with suitable CSRF settings. Never disable CSRF application-wide merely to make curl commands simpler.

## 6. Launching Two Instances

You can launch two processes on two different ports. Example with a built Spring Boot JAR:

```bash
java -jar app.jar --server.port=8081 --app.instance-id=node-a
java -jar app.jar --server.port=8082 --app.instance-id=node-b
```

Both processes must receive identical environment variables or Redis/JDBC configuration. If running containers, place both containers on the same network and point them to the same Redis/database service. Change only the port and instance ID; never create separate Redis namespaces or database schemas per node.

Check startup logs to confirm each node boots cleanly, connects to the repository, and reports no duplicate filter/repository errors. If the application auto-registers `SessionRepositoryFilter`, do not add another manual registration.

## 7. Carrying the Same Cookie from Node A to Node B

First, send a request to increment the counter on node A and save the cookie in a cookie jar:

```bash
curl -i -c cookies.txt -b cookies.txt \
  -X POST http://localhost:8081/probe/increment
```

The expected result has `instance` equal to `node-a` and `counter` equal to `1`. The response may include `Set-Cookie` for the session ID. The cookie jar stores the cookie for reuse; never copy or print the session ID into reports.

Next, send that exact cookie jar to node B:

```bash
curl -i -b cookies.txt http://localhost:8082/probe/read
```

Expected response:

```json
{
  "instance": "node-b",
  "sessionPresent": true,
  "counter": 1
}
```

Node B read the counter saved by node A. Now increment the counter on node B:

```bash
curl -i -c cookies.txt -b cookies.txt \
  -X POST http://localhost:8082/probe/increment
```

Expected result is `instance=node-b`, `counter=2`. Finally, read it back from node A:

```bash
curl -i -b cookies.txt http://localhost:8081/probe/read
```

Expected result is `instance=node-a`, `sessionPresent=true`, `counter=2`. The A → B → A sequence proves both nodes are reading and writing the same session state in the shared repository.

The commands above use Bash-style shell syntax. In PowerShell, you can use `curl.exe` with the same cookie jar syntax; legacy PowerShell's `curl` alias uses different parameter syntax. Never upload cookie jars to issue trackers or commit them to source control.

## 8. Node Switching Through a Load Balancer

After testing each node directly, test routing through the load balancer. Verify both nodes are in the pool and pass health checks. Create a session through the load balancer, then issue multiple requests to confirm requests are genuinely distributed across both A and B.

If sticky sessions are enabled, the load balancer may pin the client to node A. Subsequent requests will not necessarily switch to B even though B can read the same session. Disable sticky routing in the test environment, use per-request backend selection, or call nodes directly as in the previous step.

Do not turn off sticky sessions in production if your architecture or business logic depends on them without proper evaluation. The goal of this test is proving the shared session repository can serve another node; enabling or disabling affinity is a separate routing decision.

If using an HTTP header to surface the instance ID, use only an internal diagnostic value and avoid exposing sensitive infrastructure details on public endpoints. You can return `instanceId` inside test responses instead of adding a global header.

## 9. Stopping Node A and Continuing on Node B

After verifying the counter reads `2` on both nodes, stop process A gracefully. Leave the shared Redis/database running. Continue calling node B with the same cookie jar:

```bash
curl -i -b cookies.txt http://localhost:8082/probe/read
```

The expected result remains `sessionPresent=true`, `counter=2`. Increment again on B and read back on B to confirm the application keeps running without JVM A.

This test proves an application node can be replaced while sessions remain intact in the repository. It does not test datastore failover. To test Redis primary failover or database standby promotion, run a separate HA test targeting the datastore environment.

If the session disappears after stopping A, check whether A actually wrote to the shared repository instead of local memory, whether the cookie jar was preserved, whether the session timed out, and whether B uses the same namespace/schema.

## 10. Verifying via Redis or JDBC

### Redis

Both nodes must target the same Redis logical primary/HA endpoint and namespace. You can inspect keyspace/TTLs with Redis admin tools per operational procedures, without relying on Spring Session's internal key names in application tests. Key structures can change by implementation/version and include auxiliary keys for expiration/indexes.

Do not manually delete Redis keys during the A → B → A test. Do not read or write raw session payloads directly to conclude Spring Session works; HTTP requests through the repository are what validate application behavior. When diagnosing, use repository metrics/logs and safe read-only commands without printing session IDs or payloads to shared consoles.

### JDBC

Both nodes must use the same database/schema and table name, typically `SPRING_SESSION` alongside its corresponding attributes table when using the standard schema. You can inspect row counts or update timestamps with read-only queries, without editing or deleting rows directly during tests. Ensure tables match the right version and the account has required SELECT/INSERT/UPDATE/DELETE privileges for the repository.

If one node uses the default schema while the other uses a different schema, or one uses a custom table name, sessions will not be shared even though both connect to the same database server.

## 11. Automated Testing with Two Application Contexts

Beyond manual checks, you can start two application contexts on random ports, both pointing to a shared Redis Testcontainer or test database. The test client captures the cookie from context A and sends it to context B.

An integration test scenario should include:

1. Start the shared Redis/database.
2. Start node A and node B with different `INSTANCE_ID` values and identical repository configuration.
3. Send a POST to A and capture the session cookie.
4. Send a GET to B with that cookie; assert the session exists and the counter matches.
5. Send a POST to B; assert the counter increments.
6. Send a GET to A; assert the new counter was persisted.
7. Stop context A; send a GET to B; assert the session still exists.
8. Trigger logout or session expiration; verify neither node restores the old session.

`MockMvc` can verify controller and filter behavior within a single context, yet proving independence from one JVM requires two processes or at least two application contexts with separate servers/repositories. A test sending two requests within a single context does not prove sessions are independent of a single JVM.

In automated tests, avoid long `Thread.sleep` calls waiting for Redis or servers. Wait for readiness via health endpoints, bounded retries with deadlines, and bounded status polling. Clean up containers/contexts after tests so sessions or ports do not leak across test runs.

## 12. Testing Logout and Timeout Across Node Switches

Session sharing must work in both directions: node B reads sessions created by A, and revocation on one node must take effect when another node handles subsequent requests.

Logout scenario:

1. Create a session via node A and keep the cookie.
2. Send a logout request to node B with the same cookie.
3. Verify the logout response clears the cookie with matching name/path/domain.
4. Send the old cookie back to node A.
5. Expect the old session to no longer restore as a valid session.

Timeout scenario:

1. Create a session with a short timeout in a test profile.
2. Wait past the idle timeout using test synchronization with a deadline.
3. Send the old cookie to the other node.
4. Verify the session expired in the repository and the application treats it as nonexistent.

Do not confuse a cookie still sitting in the cookie jar with an active session. The cookie is a client-held identifier; timeout and expiration in the repository govern whether a session can be restored.

## 13. Reasons the Test Can Fail

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Node B returns `sessionPresent=false` | Cookie not sent, session not saved, or different repository | Check cookie jar, `Set-Cookie` response, namespace/schema, and repository bean |
| Node B sees counter equal to 0 | Node B created a new session or read different data | Verify identical cookie, identical repository, and filter registration |
| Node B reads A's write, yet A misses B's update | Nodes read/write different stores, stale replica reads, or unflushed updates | Check endpoints, namespaces, primary/read routing, and save mode |
| Requests always hit node A through load balancer | Sticky sessions/affinity | Check backend instance ID; bypass LB or disable affinity in tests |
| Node B throws deserialization errors | Incompatible serializer/class versions | Compare dependencies, classpaths, and DTO/session attribute versions |
| Session lost after restarting node A | Session lived in local memory or non-persistent datastore | Verify Spring Session filter/repository and datastore persistence |
| Logout on B still leaves old cookie working on A | Invalidation missed shared store or A reads stale replica | Check logout handler, primary routing, and repository state |
| Both nodes create a new session on every request | Incorrect cookie name/path/domain/secure or proxy headers | Inspect `Set-Cookie` and request cookie headers |

When diagnosing, check in order: which node actually served the request, whether the cookie was sent properly, whether the session filter ran, which repository bean is active, whether endpoint/namespace/schema match, and whether the datastore received changes. Never start by wiping Redis/the database, as that destroys evidence and disrupts shared environments.

## 14. What This Test Does Not Prove

A successful A → B → A test does not prove:

- Redis/databases cannot lose data during primary failover.
- Concurrent requests updating the same attribute will not suffer lost updates.
- Serialization remains compatible across all future application versions.
- Logout automatically aborts already-authenticated in-flight requests.
- Sessions are shared between two independent applications with different cookie/security policies.
- WebSockets or background jobs bound to a session automatically migrate across nodes.

Those are separate problems requiring dedicated testing: datastore HA/RPO, concurrency control, rolling deployment compatibility, revocation, WebSocket lifecycles, and job cancellation.

## 15. Checklist Before Confirming Sessions Are JVM-Independent

- Two instances carry distinct identifiers and requests are verified to reach each intended node.
- Both instances use the same Spring Session repository and logical endpoint.
- Redis namespace or JDBC schema/table name matches.
- Identical cookie name/path/domain and identical serializer/session timeout.
- Create session on A, read the exact attribute on B using the same cookie.
- Update on B, read the updated value back on A.
- Stop A, continue reading/writing the session on B.
- Test logout and timeout on the other node using the old cookie.
- Bypass sticky routing during direct node-to-node tests.
- Never log or include session IDs in reports.
- Distinguish application-node failover results from datastore replication/failover.

## 16. Conclusion

The most reliable test carries a single session cookie across an A → B → A request sequence, checking that an attribute written on the first node is updated on the second node and read back on the first. Then stop node A while keeping the Redis/JDBC repository running, and verify node B still restores the session. If every step succeeds, session state is managed outside the JVM and usable across multiple application instances.

Spring Session provides the integration layer so `HttpSession` works against a shared repository; availability across application node changes still depends on repository, cookie, serializer, datastore, and routing configuration. Test each node directly before testing through the load balancer, preserve the exact cookie, eliminate sticky-session effects, and clearly document the scope of the test. Doing so confirms one critical guarantee: sessions are no longer tied to a single application JVM's memory.
