# Restarting One Node and Verifying Whether Session State Persists or Is Lost

When a Spring Session application runs on multiple instances, one node may be restarted to deploy a new version, change configuration, apply patches, or recover from a failure. The key question is: do users logged in through that node still have their sessions after the node restarts?

The answer depends on where sessions are stored. If Spring Session stores sessions in a shared Redis or JDBC store that is independent of the application instance's lifecycle, restarting one node generally does not lose sessions that were already persisted successfully. The next request can be handled by another node and restore the same `HttpSession` from the repository. If the application only uses in-JVM memory sessions or an ephemeral store tied to the node, sessions can be lost when the process stops.

Verify this with a controlled test: create and save a session via node A, confirm node B reads the same state, stop A, continue sending requests via B, restart A, and confirm the state still exists. The test must also distinguish real session loss from cookie, namespace, serializer, TTL, or routing errors, or data that had not been saved before the request ended.

## 1. What Survives After a Node Stops?

A session can be viewed as two parts:

- **Client-side identifier:** usually a cookie containing the session ID, such as `SESSION`.
- **Server-side state:** `HttpSession` attributes and metadata stored in `SessionRepository`.

When the browser sends the cookie, the Spring Session filter uses the session ID to load the session from the repository. If the repository lives outside the node's JVM, the session can be restored on another instance.

| Where sessions are stored | When one node restarts | When the whole application restarts |
|---|---|---|
| Default container in-memory `HttpSession` | Sessions on that node are lost | Sessions on all nodes are lost |
| In-JVM `Map` repository | Process data is lost | Data across all processes is lost |
| Shared Redis persistent independently of nodes | Persisted sessions generally remain | Sessions remain if Redis still holds the data |
| Shared JDBC database | Persisted sessions generally remain | Sessions remain if the database and schema remain intact |
| Ephemeral Redis/database tied to test lifecycle | Depends on whether the container/store is deleted | May be lost if the test environment is recreated |

A shared repository decouples session state from application nodes. However, it does not guarantee sessions live forever. TTL, logout, cleanup, eviction, database resets, or serialization format changes can still invalidate sessions.

## 2. Distinguishing a Node Restart from Clearing the Session Store

Restarting an application process and restarting/clearing the session store are two separate events.

Example with Redis:

    Browser
       |
       | SESSION cookie
       v
    Load balancer
       |
       +------> Node A
       |          |
       |          +----+
       |               |
       +------> Node B  |
                  |     |
                  +-----v
                  Shared Redis

When Node A stops, Redis still retains the session keys. Node B can load the session by ID from the cookie. If Redis itself is wiped, restarted without persistence, or switched to another namespace, the session may be gone.

With JDBC, the application can stop while rows in `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES` remain in the database. Node B loads the session using the same datasource and table/schema configuration.

Tests must record node status and store status separately. If a test restarts both the application and Redis/database simultaneously, the result does not prove an application node's restart resilience.

## 3. Conditions for Sessions to Survive a Restart

Basic conditions:

1. The session was saved successfully before the node stopped.
2. The repository lives outside the node's process and remains operational.
3. The remaining node uses the same repository, namespace, database/schema, and compatible serialization.
4. The browser sends the exact session cookie.
5. The session has not exceeded its idle timeout or absolute lifetime under application policy.
6. The session has not been logged out, revoked, or cleaned up.
7. Session data can still be deserialized by the running application version.
8. No eviction or cleanup policy removes the session before the next request arrives.

Merely having Redis/JDBC on the classpath is not enough. Confirm Spring Session is actually backing `HttpSession` with the intended repository. If the application accidentally falls back to the default `HttpSession`, a Redis bean does not automatically make sessions shared.

## 4. Shared Redis Repository Configuration

Example annotation configuration for a Servlet application:

~~~java
@Configuration
@EnableRedisHttpSession(
    maxInactiveIntervalInSeconds = 1800,
    redisNamespace = "orders:prod:spring-session"
)
public class SessionConfiguration {
}
~~~

Every node of the same application needs compatible settings:

- Same Redis endpoint or same Redis cluster.
- Same namespace.
- Same serialization strategy.
- Same timeout policy.
- Same cookie name and scope.
- Same session event configuration if the application relies on events.

With Spring Boot, you can use auto-configuration and the properties for your version instead of the annotation. Avoid enabling multiple independent session configurations that create competing filters/repositories.

The namespace must stay stable across nodes and compatible deployments. If Node A uses `orders:prod:v1` while Node B uses `orders:prod:v2`, B will not find sessions created by A even though both connect to the same Redis.

Redis should not be wiped or recreated as part of an application node restart. In production, understand Redis persistence, replication, failover, and eviction policies separately from the application lifecycle.

## 5. Shared JDBC Repository Configuration

Example configuration for a Servlet application using JDBC:

~~~java
@Configuration
@EnableJdbcHttpSession(
    maxInactiveIntervalInSeconds = 1800,
    tableName = "SPRING_SESSION"
)
public class JdbcSessionConfiguration {
}
~~~

Every node must point to a compatible database/schema and tables. Verify:

- Same database endpoint or database cluster.
- Same schema and table name.
- Session and attributes tables were created at the matching version.
- The runtime user has required read/write/delete permissions.
- Indexes and cleanup jobs are functioning.
- No node accidentally points to another environment's database.

Restarting Node A does not delete session rows. However, if a deployment simultaneously runs a migration that drops tables, alters the schema, or renames tables, Node B may fail to read sessions. Schema management must be compatible with rolling deployments.

## 6. Cookies Must Be Preserved When Routing Requests to Another Node

The repository may still hold the session, yet the browser must still send the right session ID. When testing failover, use the same cookie jar across all requests.

Cookie details to verify:

- Cookie name, typically `SESSION` or the configured custom name.
- `Domain` and `Path`.
- `Secure` when running over HTTPS.
- `HttpOnly`.
- `SameSite`.
- Cookie has not been cleared by a logout response or another response.
- Cookie has not passed `Max-Age`/`Expires`.

Never copy session IDs into logs or public test artifacts. If you need to track the same session in tests, use an automated cookie jar and compare via masked traces or a test-only hash.

The cookie's lifetime and server-side TTL are two independent expirations. A cookie still existing does not mean the repository still holds the session; a session remaining in the repository does not help the browser recover it if the cookie was lost.

## 7. Two-Node Setup in the Test

An integration environment can run two instances of the same artifact sharing the same session store:

| Component | Node A | Node B |
|---|---|---|
| Application | Same build | Same build |
| Port | 8081 | 8082 |
| Session store | Shared Redis/database | Same Redis/database |
| Namespace | `orders:test:spring-session` | Same as Node A |
| Cookie | Same name and scope | Same name and scope |
| Node marker | A | B |

The node marker is only used to identify which instance handled a request. It is not stored in place of a session ID and does not affect session data.

You can use Docker Compose, test profiles, or two Spring Boot processes. The store should run in a separate service so restarting an app node does not accidentally restart the store. When using Testcontainers, keep the Redis/database container alive across app node stop and restart operations.

## 8. Creating a Safe Session Probe for Integration Tests

Provide a test endpoint enabled only under an `integration-test` profile. The endpoint creates a session, writes a probe value, and returns a node marker. The browser/client retains the cookie issued in the response.

Example:

~~~java
@RestController
@Profile("integration-test")
public class SessionProbeController {

    @Value("`{app.node-id}")
    private String nodeId;

    @PostMapping("/it/session")
    public Map<String, String> create(HttpServletRequest request) {
        HttpSession session = request.getSession(true);
        session.setAttribute("probe.value", "created-before-restart");
        session.setAttribute("probe.owner", "integration-test");

        return Map.of(
                "node", nodeId,
                "state", "created"
        );
    }

    @GetMapping("/it/session")
    public ResponseEntity<Map<String, String>> read(
            HttpServletRequest request) {

        HttpSession session = request.getSession(false);
        if (session == null) {
            return ResponseEntity.status(401).build();
        }

        Object value = session.getAttribute("probe.value");
        if (value == null) {
            return ResponseEntity.status(404).build();
        }

        return ResponseEntity.ok(Map.of(
                "node", nodeId,
                "value", value.toString()
        ));
    }
}
~~~

The endpoint does not return the session ID. Cookies are managed by the test client. Never ship this controller to production; the `integration-test` profile must be excluded from production artifacts/deployments or locked down so it cannot be enabled accidentally.

In real tests, protect the endpoint and use unique data per test run so two tests never overwrite the same session attribute.

## 9. Baseline Test Scenario: Create on A, Read on B

Before stopping a node, confirm the shared repository works:

1. Send `POST /it/session` to Node A.
2. Client saves the `SESSION` cookie from the response.
3. Send `GET /it/session` to Node B with the same cookie.
4. Confirm Node B returns `probe.value=created-before-restart`.
5. Confirm the node marker is `B`.

If B reads the value just created on A, this proves sessions are shared between both instances at test time. If B returns `401` or `404`, investigate repository, namespace, cookie, serialization, and save timing before attempting a restart.

Do not check only HTTP `200`. Verify the attribute value, principal, or state that must be preserved. A `200` response could come from a newly created empty session rather than the original one.

## 10. Wait for Response Completion Before Stopping the Node

In Servlet integration, the Spring Session filter manages saving sessions across the request/response lifecycle. When using Redis with flush mode `ON_SAVE`, changes are typically persisted when the session is saved during response completion.

Therefore, the test must wait for the create/update response to finish before stopping the node. If you kill the process between the controller mutating an attribute and the filter saving it, losing the last change does not prove the shared repository failed; it may simply be an incomplete write.

A proper sequence:

    POST /it/session to Node A
             |
             v
    Controller updates HttpSession
             |
             v
    Spring Session filter saves session
             |
             v
    Response completes, cookie is received
             |
             v
    Test confirms state is readable on B
             |
             v
    Only then stop Node A

If the application uses `FlushMode.IMMEDIATE` or another repository, write behavior may differ. Even so, use response completion plus one confirmation read as the synchronization boundary in tests.

## 11. Stopping Node A While Node B Continues Serving

Once you confirm B can read the session, stop Node A:

- For local processes, send the appropriate shutdown signal.
- For containers, stop or restart specifically container A.
- For Kubernetes, delete pod A or roll out using the matching selector.
- Do not stop the shared Redis/database.
- Do not delete volumes or network resources belonging to the session store.

While A is stopped, the load balancer must remove A from traffic-receiving endpoints. As long as Node B is healthy, subsequent requests must be routed to B.

Check readiness and liveness separately: readiness determines whether a node receives traffic; liveness triggers restarts if a process hangs. Do not use a health check that only checks the process while ignoring repository connectivity if the session store is a hard dependency.

## 12. Reading the Session Again While A Is Stopped

Once A has stopped completely:

1. Keep the same cookie jar received when creating the session.
2. Send `GET /it/session` directly to Node B or through the load balancer with A removed.
3. Confirm the response came from B.
4. Confirm `probe.value` still holds the written value.
5. Confirm the principal and required attributes remain intact if the test uses real login.

If the request succeeds, the session survived independently of process A. This is the primary result of the test.

Do not let sticky sessions accidentally route requests back to A. In the test, you need to know for certain which backend handled the request is B; if the load balancer uses an affinity cookie, use a test route that targets the node or call B's port directly.

## 13. Restarting A and Verifying Again

After B successfully reads the session while A is down, restart A with the same configuration:

- Same repository endpoint.
- Same namespace.
- Same cookie serializer and cookie name.
- Compatible schema/serializer.
- Same application session policy.

Once A is healthy and ready:

1. Send a request with the same cookie to A.
2. Confirm A reads `probe.value` created before the restart.
3. Send another request to B.
4. Confirm B still reads the same state.
5. Verify no unexpected empty new session was created.

This result proves the session was persisted in the shared store and can be restored by the newly started process. If B can read it while restarted A cannot, compare A's post-restart configuration with B, especially namespace, datasource, serializer, and cookie handling.

## 14. Graceful Restart and Abrupt Kill Are Two Different Tests

Test both shutdown modes:

| Stop mode | What is being tested? | Expectation |
|---|---|---|
| Graceful shutdown | Node stops accepting new requests and drains in-flight ones within the drain window | Persisted sessions remain intact |
| Abrupt kill | Process terminates immediately with no chance to finish in-flight requests | Previously persisted sessions remain; in-flight uncommitted changes may be lost |
| Container restart | App container is replaced while the independent store keeps running | Sessions committed before restart remain |
| Node reboot | OS/processes on one host stop | Independent Redis/JDBC still holds data if store infrastructure is unaffected |

Graceful shutdown reduces the risk of losing in-flight requests, but it is not a transaction guaranteeing every side effect completed. An abrupt kill can drop updates still buffered or unwritten. Tests must distinguish confirmed persisted data from in-flight request data.

Do not conclude session storage is broken just because an in-flight request was cut off by `kill -9`. Establish a persisted baseline session first, then perform the abrupt restart.

## 15. Inspecting Remaining Data in Redis

In a test environment, you can inspect namespaces and TTLs using `redis-cli` or an authorized admin tool. Never put real session IDs into shared logs or public command history.

Things to observe:

- Keys belong to the right namespace.
- TTL is positive before the session expires.
- Node A and B use the same namespace.
- Restarting an app node does not delete session keys.
- No `FLUSHDB`/`FLUSHALL` exists in app lifecycle scripts.
- Eviction policies do not unexpectedly evict sessions.
- Redis restarts/failover are tested separately if in scope.

Do not judge a session's validity solely by raw key counts. The Redis repository can maintain multiple keys per session for data, expiration, and indexes. Use repository APIs or real HTTP requests to confirm the session loads and expiration logic works.

## 16. Inspecting Remaining Data in JDBC

With JDBC, tests can verify sessions via requests to the other node and observe tables using read-only queries in the test environment.

Things to check:

- The session record exists before and after node restarts.
- The attributes table holds the expected data.
- Expiry time has not elapsed.
- A and B use the same database/schema/table.
- Cleanup jobs do not delete valid sessions.
- App restarts do not run scripts that reset session data.

Do not modify session tables directly just to make a test pass. Database queries should be observation-only; writes and deletes must go through the Spring Session repository so metadata and relational integrity stay consistent.

## 17. Sticky Sessions Can Hide Sharing Bugs

Load balancers may enable session affinity or sticky sessions, meaning a given client always routes back to the node that served its first request.

Sticky sessions may reduce node switching, but they do not prove Spring Session is shared. Only when Node A stops and requests fail over to B does the test genuinely verify failover capability.

How to test:

- Disable affinity in tests if possible; or
- Call each node directly with the same cookie; or
- Use a test routing mechanism that pins the target backend.
- Inspect the response node marker to know where each request actually landed.

Do not confuse a load balancer affinity cookie with the `SESSION` cookie. Both cookies may coexist while serving completely different roles.

## 18. Testing Sessions When the Serializer or Application Version Changes

After a restart, the newly started node may run a different build. If classes stored in the session, the serializer, or attribute structures changed, the new process may fail to deserialize old sessions.

Scenarios to test:

- Node A and B on the same build.
- Node A on old build, Node B on new build during a rolling deployment.
- Modifying a session attribute DTO while keeping the namespace.
- Changing the serializer.
- Changing class packages or type metadata.
- Changing the namespace or cookie name.

Prefer storing small, stable, compatible data types. During rolling deployments, concurrently running versions must be able to read the session format written by the other version. If a breaking change is unavoidable, plan a migration or deliberate session invalidation.

Do not change the namespace on every build just to avoid serializer errors if product requirements mandate preserving logins across deployments. Doing so makes all existing sessions invisible to the new version.

## 19. Checking TTL and Elapsed Time During Restarts

A session can expire right during a node restart simply because its TTL elapsed. That is not data loss caused by the restart.

Tests should:

1. Configure a timeout long enough for the entire test duration.
2. Record creation time and last-accessed time.
3. Complete the restart within the idle timeout window.
4. Use a valid cookie.
5. Check absolute lifetime if the application enforces a separate policy.
6. Ensure test cleanup does not wipe the namespace while the test is running.

If tests use a very short timeout to run faster, use an appropriate clock or test fixture and verify actual elapsed time. Do not infer exact timings from fixed sleeps because schedulers, container startup, and CI load cause variance.

## 20. Restarting While a Request Is In Flight

This is a different case from restarting after a session has been saved. If A stops while a request is updating the session:

- The request may fail to return a response.
- Updated cookies may not reach the browser.
- The Spring Session filter may not have called save yet.
- The repository write may have succeeded while the response was lost.
- Client retries may re-send the operation and cause duplicate side effects.

Write a separate test using an endpoint with a test-profile-only barrier/delay to stop the node at deterministic points: before updating the session, after updating but before sending the response, and after response completion.

Never use real business operations with irreversible side effects for mid-request kill tests. Use probe state and idempotency keys so outcomes are observable.

If losing updates when a node dies mid-request is unacceptable, a session store does not replace business transactions. Use database transactions/outbox patterns for critical side effects and design idempotent retries.

## 21. Testing Logout and Revocation Before/After Restart

A session existing in Redis/JDBC does not mean it should remain valid after logout. Tests should verify:

1. Create a session and authenticate.
2. Log out via Node A.
3. Confirm the response clears the appropriate cookie.
4. Call Node B using the old cookie.
5. Confirm the session is no longer accepted.
6. Restart A or B.
7. Retry the old cookie and confirm it is still rejected.

This tests that logout actually deletes/revokes the session in the shared store. If only the browser cookie is cleared while the session record remains, a client holding a copy of the old cookie could keep using the session.

For remember-me, test persistent remember-me credentials separately. Deleting `HttpSession` does not necessarily revoke a persistent remember-me token unless the logout flow explicitly handles that token.

## 22. Testing Multiple Restarts and Rolling Deployments

One successful restart does not prove stability. You can run a rolling restart test:

1. Create multiple distinct test sessions.
2. Stop A, verify B.
3. Start A, wait for readiness.
4. Stop B, verify A.
5. Start B.
6. Confirm all baseline sessions remain valid.
7. Repeat with a new node build if testing deployments.

In production, rolling deployments should keep enough ready nodes to serve traffic. Do not stop all nodes simultaneously when the goal is proving single-node restarts do not disrupt users.

If using Kubernetes, check readiness probes, `terminationGracePeriodSeconds`, `preStop` hooks, and the rolling update strategy. Values must give in-flight requests enough time to finish; they do not replace verifying repository persistence.

## 23. Testing with Spring Boot and Testcontainers

An integration test can run Redis in Testcontainers alongside two application contexts or two application processes sharing that Redis. After creating a session through Node A, close context/process A while keeping the Redis container running, then send a request with the same cookie to B.

Test principles:

- The Redis container outlives the application nodes.
- Each node uses the same namespace.
- Both use the same serializer and cookie serializer.
- The client preserves cookies across requests.
- Wait for the response to finish before closing the context.
- Closing A must not stop Redis.
- Confirm B reads the baseline value.
- Recreate A and confirm A reads it too.

Using `@SpringBootTest` with a single `ApplicationContext` and a `Map` repository does not simulate a process restart against an external store. Even closing and recreating a context while keeping the same repository bean in the test JVM does not prove Redis/JDBC persistence.

For JDBC, run a database container independent of the application contexts and keep it alive across context restarts. Verify migrations/schemas on both nodes.

## 24. Expected Results and How to Interpret Them

| Observation | Likely interpretation |
|---|---|
| A creates, B reads, A stops, B still reads | Session is persisted in the shared store independently of A |
| A creates, B cannot read | Mismatched store/namespace/cookie, or session was not saved |
| B reads while A is up, fails when A stops | B may actually be using local state, sticky routing masked it, or A held a local store |
| B reads while A is down, restarted A cannot read | A's post-restart config differs from B, or serializer/schema mismatch |
| Session disappears after some time | TTL, absolute lifetime, cleanup, or eviction |
| Session exists in store but HTTP returns `401` | Cookie not sent, `SecurityContext` failed to deserialize, principal/account policy, or filter chain |
| In-flight request fails during kill, baseline session survives | In-flight request interrupted; persistence of committed sessions still works |
| Logged out on A but B accepts old cookie | Logout did not delete/revoke shared store or a stale request re-saved the session |

Do not classify every `401` as a lost session. Inspect repository lookup, cookies, `Authentication`, and authorization step by step.

## 25. Test Execution Checklist

- [ ] Use a Redis/JDBC store independent of application processes.
- [ ] Node A and B use the same namespace/schema/table.
- [ ] Same cookie name, `Domain`, `Path`, and serializer.
- [ ] Same timeout and session policy.
- [ ] Create the probe session on A and wait for the response to complete.
- [ ] Keep the cookie jar across the entire test.
- [ ] Confirm B reads the same attributes before restart.
- [ ] Stop A without stopping the session store.
- [ ] Confirm B continues reading the session while A is down.
- [ ] Restart A and wait for readiness.
- [ ] Confirm both A and B read the session.
- [ ] Test graceful shutdown and abrupt kill separately.
- [ ] Test logout/revocation and TTL expiration separately.
- [ ] Verify sticky sessions are not skewing the conclusion.
- [ ] Check serializer/schema compatibility during rolling version updates.
- [ ] Never log raw session IDs or cookies.
- [ ] Never deploy probe endpoints to production.

## 26. Diagnosing Post-Restart Issues

When users get logged out after a deployment, investigate in order:

1. **Node:** which node received the new request? Was that node ready?
2. **Cookie:** did the browser send the right cookie? Did another response delete or overwrite it?
3. **Repository:** is the new node connected to the right Redis/database?
4. **Namespace/schema:** do namespace, database, schema, and table names match?
5. **Session lookup:** did the repository find the session ID?
6. **Expiration:** did the session pass its idle timeout or absolute lifetime?
7. **Serialization:** can the new node deserialize legacy attributes?
8. **Security:** did `SecurityContext`, account status, or authorization policy reject it?
9. **Cleanup/eviction:** did the store delete or evict the key?
10. **Deployment:** did a migration, volume reset, database flush, or secret rotation run at the same time?

Collect timestamps, node markers, build versions, repository latencies, and error types. Never log full session IDs. Use a dedicated correlation ID to trace requests.

## Conclusion

Restarting an application node should not lose sessions persisted in a shared Redis or JDBC store that is independent of that process. To prove this, create a session on A, wait for the response to finish, confirm B reads it with the same cookie, stop A, confirm B still reads it, then restart A and confirm both nodes continue restoring the same state. The test must keep the store running, verify namespace/schema, serializer, cookies, and TTL, and separate graceful restarts from abrupt kills and in-flight requests. If a session is lost, pinpoint whether it was lost at the client, repository, expiration, serialization, or security policy before concluding the restart caused it.

## References

- Spring Session Reference: https://docs.spring.io/spring-session/reference/
- Spring Session Redis Configuration: https://docs.spring.io/spring-session/reference/configuration/redis.html
- Spring Session JDBC Configuration: https://docs.spring.io/spring-session/reference/configuration/jdbc.html
- Spring Session HttpSession Integration: https://docs.spring.io/spring-session/reference/http-session.html
- Spring Boot Graceful Shutdown: https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html
- Testcontainers Documentation: https://java.testcontainers.org/
