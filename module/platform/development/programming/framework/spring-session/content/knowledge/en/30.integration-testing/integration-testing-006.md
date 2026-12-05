# Testing Idle Timeout, Cookie Expiration, and Independent Cleanup Jobs

Spring Session manages session lifetimes on the server side and can persist data in Redis or JDBC. Meanwhile, the browser manages the cookie containing the session ID. These two lifecycles are related yet independent: a cookie can expire in the browser while the session still remains in the store; conversely, the cookie can still be sent while the server-side session has passed its inactivity timeout.

Proper testing must separate three behaviors: **idle timeout** decides when a session becomes invalid after inactivity; **cookie expiration** decides whether the browser still sends the session ID; **cleanup** reclaims expired data from the store via a background mechanism. Cleanup must not depend on the user sending another request. This lesson covers testing all three behaviors with Servlet Spring Session, Redis, and JDBC, while distinguishing logical expiration from physical deletion.

## 1. Three Different Clocks

### 1.1. Server-Side Idle Timeout

Spring Session stores `maxInactiveInterval` and the most recent access timestamp (`lastAccessedTime`). When a session goes unused for the configured duration, it becomes expired. Requests carrying an old session ID must not restore the authentication state or attributes of an expired session.

Example configuration for a 30-minute timeout:

```yaml
spring:
  session:
    timeout: 30m
```

Or configure the repository directly via annotation, depending on the store type and version:

```java
@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
public class RedisSessionConfiguration {
}
```

Idle timeout is an inactivity window, not an absolute duration from login time. A valid request can update `lastAccessedTime` and renew the expiration window according to the repository's semantics.

### 1.2. Browser-Side Cookie Expiration

The cookie holding the session ID can be a session cookie or a persistent cookie:

- A cookie without `Max-Age`/`Expires` is normally managed by the browser as a session cookie.
- A cookie with `Max-Age` or `Expires` is kept by the browser until the specified expiration time unless cleared earlier.

`DefaultCookieSerializer` can configure `cookieMaxAge`. Example:

```java
@Bean
CookieSerializer cookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("SESSION");
    serializer.setCookiePath("/");
    serializer.setCookieMaxAge(3600);
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");
    return serializer;
}
```

In this example, the cookie is configured with a one-hour browser lifetime. That does not keep the session in Redis/JDBC alive for an hour if the server-side idle timeout is shorter. Conversely, the cookie expiring after one hour does not mean the repository deleted the session at that exact moment.

Do not assume cookie `Max-Age` automatically slides on every request. Cookie re-issuance depends on the resolver, whether the session ID changed, and the serializer configuration. Inspect the application's actual `Set-Cookie` headers.

### 1.3. Physical Cleanup in the Store

When a session expires logically, its data may remain in the store for some time:

- Redis manages TTLs and expiration events; Spring Session may need to process events to clean up related keys/indexes.
- JDBC retains session/attribute rows until the cleanup task deletes them.

Therefore, these three timestamps do not necessarily coincide:

1. When the server starts treating the session as expired.
2. When the browser stops sending the cookie.
3. When the key/row is physically deleted from Redis/JDBC.

Authentication decisions must be based on whether the session is still valid, not on whether its data has physically disappeared from the store.

## 2. Idle Timeout Testing Flow

### 2.1. Creating the Session and Storing the Cookie

A test endpoint can create a session explicitly:

```java
@RestController
@RequestMapping("/test-session")
public class SessionProbeController {

    @PostMapping("/start")
    public Map<String, String> start(HttpServletRequest request) {
        HttpSession session = request.getSession(true);
        session.setAttribute("probe", "created");
        return Map.of("state", "created");
    }

    @GetMapping("/current")
    public ResponseEntity<Map<String, String>> current(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }
        return ResponseEntity.ok(Map.of(
            "state", String.valueOf(session.getAttribute("probe"))));
    }
}
```

The `/current` endpoint uses `getSession(false)` so it does not create a new session when the cookie is invalid or the session has expired. If `getSession()` were used here, the verification request could silently create another session and mislead the test into thinking the old session survived.

### 2.2. Resending the Cookie to Prove the Session Is Still Active

Test procedure:

1. Send `POST /test-session/start`.
2. Extract the `SESSION` cookie from the `Set-Cookie` response header.
3. Send `GET /test-session/current` with the extracted cookie.
4. Verify the attribute `probe=created` is restored.
5. Wait past the idle timeout without sending any requests with that cookie.
6. Resend the old cookie and verify the session is no longer restored.

If during the wait period a health check or background client accidentally sends the old cookie to an endpoint that refreshes the session, the idle timer will be extended. The test must ensure no requests touch the session during the observation window.

### 2.3. Do Not Confuse Inactivity Timeout with Absolute Timeout

If a user sends requests steadily, an idle timeout may never trigger. Some applications also require an absolute session lifetime, such as forcing re-authentication after 12 hours regardless of continuous activity. That is a separate policy, requiring storing the session creation time or latest authentication time and testing it separately.

Do not describe `maxInactiveInterval` as a total login duration cap. If requirements specify both an idle timeout and an absolute timeout, write two separate assertions in tests.

## 3. Testing Idle Timeout with MockMvc

### 3.1. Using a Real Repository in Integration Tests

`MockMvc` can dispatch requests through the Spring MVC filter chain inside the application context. To test Spring Session, the test context must register the real `SessionRepositoryFilter` and use a real test repository or a dedicated Redis/JDBC container.

The example below illustrates extracting the cookie from the first response and resending it:

```java
@SpringBootTest
@AutoConfigureMockMvc
class SessionIdleTimeoutIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void restoresSessionBeforeIdleTimeout() throws Exception {
        MvcResult created = this.mockMvc.perform(post("/test-session/start"))
            .andExpect(status().isOk())
            .andReturn();

        Cookie sessionCookie = created.getResponse().getCookie("SESSION");
        assertNotNull(sessionCookie);

        this.mockMvc.perform(get("/test-session/current").cookie(sessionCookie))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.state", is("created")));
    }
}
```

This test checks restoration before timeout. To test actual timeout, configure a short TTL in a test profile or test configuration, then wait for the expired state with a bounded condition.

### 3.2. Waiting on a Condition Instead of Sleeping a Fixed Duration

To prevent polling requests from refreshing `lastAccessedTime`, wait using a repository read that does not generate new HTTP activity:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .until(() -> sessionRepository.findById(sessionId) == null);
```

This snippet assumes the test idle timeout is shorter than 10 seconds and `findById` does not refresh last-access time. Once the condition holds, send a single HTTP request with the old cookie to confirm the endpoint rejects the session. Do not set the test deadline tightly against the TTL; leave headroom for schedulers, networking, and CI load. Do not run `Thread.sleep(2000)` and assert the key was definitely cleaned up physically.

Note: every verification request sent before the TTL elapses can update last-access time. Thus, polling an HTTP endpoint can accidentally keep the session alive forever. For idle timeout tests, prefer observing the repository without refreshing the session, or wait past the TTL before sending a single verification request.

### 3.3. Inspecting the Repository Directly

In tests, you can capture the session ID from the cookie and call `SessionRepository.findById` after the TTL:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .until(() -> sessionRepository.findById(sessionId) == null);
```

This illustrates a Servlet `SessionRepository`. Some repositories return `null` once a session is logically expired, before data is physically deleted. This tests that the session is no longer loaded, not that the cleanup job has deleted every auxiliary key/row.

## 4. Testing Cookie Expiration

### 4.1. Inspecting the `Set-Cookie` Header

When configuring a persistent cookie, verify the initial response contains the expected `Max-Age` or `Expires`:

```java
MvcResult result = mockMvc.perform(post("/test-session/start"))
    .andExpect(status().isOk())
    .andReturn();

String setCookie = result.getResponse().getHeader(HttpHeaders.SET_COOKIE);
assertNotNull(setCookie);
assertTrue(setCookie.contains("Max-Age=3600"));
assertTrue(setCookie.contains("HttpOnly"));
```

Header formatting and attribute ordering can vary across frameworks and containers. Assertions should target the specific attributes being tested rather than comparing the entire header string literally.

### 4.2. MockMvc Does Not Simulate a Browser Cookie Jar

MockMvc does not wait for `Max-Age` to elapse and drop the cookie like a browser does. If a test calls `.cookie(sessionCookie)` after the expiration timestamp, the test still sends the cookie because the test code explicitly attaches it to the request.

Therefore, separate two kinds of tests:

- **Server-side test:** resend the old cookie after idle timeout and verify the repository rejects the session.
- **Browser cookie test:** use browser automation to confirm the browser stops sending the cookie after `Max-Age`/`Expires`.

Do not treat the browser dropping a cookie as proof that the session was deleted from Redis/JDBC.

### 4.3. Testing Cookie Removal on Logout

Logout typically emits a `Set-Cookie` with the same name/path/domain and an empty value or expiration directive. Verify the cookie is expired in the logout response and verify the old session ID can no longer be restored on the server.

If custom cookie name/path/domain settings are configured, the clearing cookie must match the identifying attributes of the original cookie. If path or domain mismatches, the browser may keep the old cookie.

### 4.4. Cookie Expires Before Server Session

Suppose the browser cookie has `Max-Age=15 minutes`, while the server idle timeout is 30 minutes. After 15 minutes, the browser stops sending the cookie; the server may still retain the session until the idle timeout expires and cleanup runs.

This can leave orphaned sessions in the store for a while. If storage capacity needs bounds, do not set cookie max-age vastly shorter or longer than the session policy without reason. Still, a short cookie max-age never replaces server-side cleanup.

### 4.5. Server Session Expires Before Cookie

If the cookie lives for 8 hours while the server idle timeout is 20 minutes, the browser can keep sending the old cookie after 20 minutes. The server must reject that session ID. The response may issue an expired cookie or a new identifier if the request actively creates another session.

## 5. Cleanup in Spring Session JDBC

### 5.1. Logical Expiration and Row Deletion

`JdbcIndexedSessionRepository` stores sessions in `SPRING_SESSION` and attributes in `SPRING_SESSION_ATTRIBUTES`. The `EXPIRY_TIME` column indicates when the session expires. Once a session has expired, the repository must not treat it as valid, even if the row has not yet been cleaned up.

The cleanup task deletes expired rows from the session table; the schema and corresponding cascade/cleanup mechanism handle attributes. If cleanup stops running, expired rows keep consuming disk and index space.

### 5.2. Configuring the Cleanup Schedule

`@EnableJdbcHttpSession` supports configuring the cleanup schedule via `cleanupCron` in applicable versions. Example in a test profile, running every 5 seconds:

```java
@Configuration
@EnableJdbcHttpSession(
    maxInactiveIntervalInSeconds = 2,
    cleanupCron = "*/5 * * * * *"
)
public class JdbcSessionTestConfiguration {
}
```

Spring's six-field cron has the seconds field first. Production values should be chosen based on database load and acceptable cleanup lag; it does not need to run every few seconds. Check the annotation API and scheduling mechanism for your project's exact Spring Session version.

If using Spring Boot auto-configuration, configure the cleanup cron via the property supported by that version or the corresponding annotation configuration. Avoid enabling two independent cleanup jobs running against the same table unnecessarily.

### 5.3. Cleanup Must Run Without Traffic

This is a critical property of a cleanup job. After creating a session and letting it expire, the test sends no requests to the application during the wait period. The background job must still delete the expired rows.

You can check row counts with SQL:

```sql
SELECT COUNT(*)
FROM SPRING_SESSION
WHERE SESSION_ID = ?;
```

And check attributes by the session's primary key:

```sql
SELECT COUNT(*)
FROM SPRING_SESSION_ATTRIBUTES
WHERE SESSION_PRIMARY_ID = ?;
```

Capture `SESSION_PRIMARY_ID` from the session row before cleanup or query using a join. Once cleanup completes, both the session row and its associated attribute rows must be deleted according to the schema/repository in use.

### 5.4. Testing Independent Scheduled Cleanup

An integration test should:

1. Create a session with a very short idle timeout.
2. Capture the session ID and confirm the row appears in `SPRING_SESSION`.
3. Send no more requests using that session.
4. Wait past the idle timeout.
5. Wait at least one full cleanup cron cycle.
6. Verify the session row is gone.
7. Verify the related attribute rows are also gone.
8. Verify a request carrying the old cookie is rejected.

Condition 3 proves cleanup does not depend on traffic. Condition 8 tests expiration semantics, whereas conditions 6–7 test physical deletion. The two assertion groups answer different questions.

### 5.5. Cleanup Load and Batching

On large tables, running cleanup too often or deleting too many rows in a single transaction can cause locks, large WAL/transaction logs, and I/O contention with live requests. Monitor rows deleted per run, execution duration, remaining expired row backlog, and the query plan on `EXPIRY_TIME`.

If custom batch cleanup is needed, preserve repository and schema semantics, check foreign keys/attributes, use appropriate indexes, and commit in batches. Never write ad-hoc delete statements based only on table names while overlooking related data.

## 6. Expiration and Cleanup in Spring Session Redis

### 6.1. Redis TTL Does Not Mean Every Key Vanishes at Once

Redis supports key TTLs and expiration. Spring Session Redis may use session keys, expiration keys, and secondary indexes to support lookups or emit events. Consequently, the number of keys observed in Redis does not necessarily equal the number of active sessions.

A session may already be expired according to `lastAccessedTime`/`maxInactiveInterval` while some auxiliary keys still await expiration events or cleanup. Never use seeing a key via `SCAN` as proof that a session is still valid.

### 6.2. Keyspace Notifications

Spring Session Redis uses Redis expiration events for certain lifecycle operations and index cleanup. Redis keyspace notifications must be configured according to your Spring Session version and Redis environment. Some managed Redis services restrict the `CONFIG` command; in that case, configure notifications at the service layer and use `ConfigureRedisAction.NO_OP` if required by Spring Session documentation.

Do not arbitrarily enable or alter `notify-keyspace-events` on a Redis instance shared across multiple applications. Evaluate cluster-wide impact and ensure the configuration includes the exact event flags the repository requires.

### 6.3. Testing Expired Sessions via the Repository

To verify semantics, extract the session ID from the cookie and call `SessionRepository.findById(sessionId)` after the idle timeout. The repository must not return a valid session. Physical key disappearance may happen afterward depending on TTL, events, and key layout.

With Redis, integration tests should verify:

- New sessions are written to the expected namespace.
- Key TTLs align with the inactivity interval and repository expiration mechanism.
- Old requests do not restore sessions after expiry.
- Expiration events and index cleanup work when notifications are configured.
- Auxiliary data does not grow unbounded if listeners disconnect or events are missed.

### 6.4. Never Delete Internal Keys with Wildcards in the Application

Never run `KEYS spring:session:*` in production or delete keys by pattern in request paths. That can block Redis or delete another application's sessions if namespaces are not separated. Use repository APIs, TTLs, and bounded, tested maintenance procedures.

## 7. Testing Redis Idle Timeout and Expiration Events

### 7.1. Testing with a Redis Container

Start a dedicated Redis container with Testcontainers and configure `@EnableRedisHttpSession` with a short timeout in the test context. Create a session, grab the cookie, verify the session is read before TTL, then wait past TTL and confirm the old cookie no longer loads the session.

Example test configuration:

```java
@Configuration
@EnableRedisHttpSession(
    maxInactiveIntervalInSeconds = 3,
    redisNamespace = "test:idle-session"
)
class RedisIdleSessionTestConfiguration {
}
```

Tests must use an isolated Redis container and a dedicated namespace. Never run short-TTL experiments on a shared development or production Redis.

### 7.2. Testing Expiration Events Separately

If the application relies on `SessionExpiredEvent`, test that the event listener receives the event when Redis key expiration fires and the listener is active. Events can depend on keyspace notifications and Redis latency; do not write tests expecting the event at the exact millisecond of TTL expiration.

Use Awaitility to await the event with a reasonable timeout. Tests should also check behavior when notifications are disabled or the listener loses connectivity: sessions must still be treated as expired on read, even if auxiliary cleanup lags.

### 7.3. Distinguishing Events from Cleanup

`SessionExpiredEvent` is a lifecycle signal, not proof that every auxiliary key has disappeared. If the requirement is index cleanup, the test must inspect the relevant index/secondary data after the event is processed. If the requirement is preventing session reuse, check `findById`/HTTP requests.

## 8. Testing Browser Cookie Expiration

### 8.1. Why Is a Real Browser Needed?

`MockMvc` and `WebTestClient` let tests attach cookies to requests at will. They do not fully enforce browser rules for `Max-Age`, `Expires`, session cookies, `Secure`, `SameSite`, domain, and path.

To verify a cookie truly expires on the client, use browser automation such as Playwright or Selenium:

1. Open the application over test HTTPS.
2. Call the session-creation endpoint.
3. Read the cookie from the browser context and verify its `expires`/`maxAge` attributes.
4. Wait past the cookie lifetime or use an appropriate browser context/clock test mechanism.
5. Call the next endpoint and confirm the cookie is no longer sent.
6. At the same time, check that the server session may still remain until the idle timeout.

Do not use JavaScript `document.cookie` to verify `HttpOnly` cookies, since those cookies are intentionally hidden from that API. Use the browser automation cookie API or network request inspection.

### 8.2. Session Cookies Without `Max-Age`

Session cookies typically have no persistent lifetime. Browsers normally remove them when the browser session ends, though session restore features can preserve cookies depending on the browser. Therefore, "closing a tab" is not a valid way to test session cookie expiration; closing a tab rarely ends the browser session.

Testing browser session cookies requires controlling the browser context lifecycle and never inferring server cleanup from client behavior.

## 9. Testing Cleanup Independently of Traffic

### 9.1. Objective

A solid cleanup job must purge expired data even when no new requests arrive. If cleanup only ran on incoming requests, orphaned sessions could occupy storage indefinitely in low-traffic apps or inactive tenants.

### 9.2. Test Scenario

| Phase | Action | Assertion |
|---|---|---|
| Create | Create session and write attribute | Session exists in repository/DB |
| Active | Send request with cookie before TTL | Attribute is restored |
| Inactive | Stop all requests using the session | No activity refreshes last access |
| Expired | Wait for idle timeout | Repository rejects the old session |
| Cleanup | Send no requests; wait for job/event | Rows/keys and auxiliary data are cleaned per store mechanism |
| Post-cleanup | Send old cookie | Session cannot be restored |

### 9.3. Do Not Use Verification Requests to Keep the Session Alive

A common mistake is having a test call `/current` every second to check whether the session has expired. If that request counts as valid activity, it resets the idle timeout and the test never reaches expiration. Use non-refreshing repository/DB observations or wait past the TTL before sending the verification request.

### 9.4. Verifying the Job Runs Without Traffic

For JDBC, configure a short test `cleanupCron` and send zero requests after the session expires. For Redis, verify expiration events/key TTLs and auxiliary keys according to repository configuration. If using a custom job, test the job directly and test the scheduler separately; do not merge both mechanisms into a single ambiguous assertion.

## 10. Clocks, Timing, and Test Stability

### 10.1. Avoid Testing Right on Time Boundaries

TTLs depend on clocks, schedulers, networking, containers, and CI latency. If the timeout is 3 seconds, do not assert at exactly `3.000` seconds. Wait with a safety margin or use eventual assertions with a deadline.

### 10.2. Clock Skew Across Nodes

In a multi-instance cluster, if expiration logic relies on node-recorded timestamps, clocks across nodes must stay synchronized. Large skew can cause nodes to evaluate session expiration too early or too late. Use NTP/clock synchronization and monitor drift.

### 10.3. Logical Time Differs from Cleanup Time

The repository can reject a session immediately upon logical expiration, while the cleanup job runs every minute or Redis events arrive slightly later. Tests should define two separate deadlines:

- `logicalExpiryDeadline`: from when the session exceeds its inactivity timeout.
- `physicalCleanupDeadline`: from when cleanup has had an opportunity to run and finish.

Do not use the same deadline for both if cleanup is eventual.

## 11. Example JDBC Queries and Observations

### 11.1. Inspecting Expiry Time

You can inspect the expected expiration timestamp:

```sql
SELECT SESSION_ID,
       LAST_ACCESS_TIME,
       MAX_INACTIVE_INTERVAL,
       EXPIRY_TIME
FROM SPRING_SESSION
WHERE SESSION_ID = ?;
```

`EXPIRY_TIME` helps diagnose which rows are due for expiration. Never use this query in place of the repository API to make `Authentication` decisions; the repository applies Spring Session's semantics and mappings.

### 11.2. Checking Expired Backlog

```sql
SELECT COUNT(*)
FROM SPRING_SESSION
WHERE EXPIRY_TIME < CURRENT_TIMESTAMP;
```

Track the backlog over time. If expired row counts climb continuously, inspect the cleanup schedule, indexes, locks, transaction timeouts, and database user delete permissions.

### 11.3. Inspecting Attributes

```sql
SELECT COUNT(*)
FROM SPRING_SESSION_ATTRIBUTES a
JOIN SPRING_SESSION s ON s.PRIMARY_ID = a.SESSION_PRIMARY_ID
WHERE s.SESSION_ID = ?;
```

After cleanup, the session row is gone and no attributes tied to that session remain under the applied schema. If using a custom database schema, verify column names and cascade behavior.

## 12. Common Pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| Cookie remains but request is logged out | Server idle timeout elapsed | Check repository `findById`, not just the cookie |
| Browser clears cookie but Redis still holds session | Cookie `Max-Age` is shorter than server TTL or browser session ended | Wait for server expiry/cleanup; do not equate cookie deletion with server deletion |
| MockMvc still sends cookie after `Max-Age` | Test explicitly attaches the cookie; there is no browser cookie jar | Use browser automation for client expiry |
| Session expired but JDBC row remains | Cleanup cron has not run or failed | Check `cleanupCron`, job logs, indexes, and backlog |
| JDBC attributes remain after cleanup | Broken schema/cascade or custom cleanup | Check foreign keys and attributes table |
| Redis keys still visible after idle timeout | Auxiliary keys or delayed expiration event cleanup | Check repository semantics and event notifications |
| `SessionExpiredEvent` never arrives | Keyspace notifications disabled or listener inactive | Check Redis event flags and listener container |
| Timeout test never finishes | Polling requests keep refreshing last access | Observe repository without refreshing or wait before sending request |
| Cleanup only runs when traffic arrives | Misconfigured job or cleanup tied to request path | Check independent scheduler and run no-traffic tests |
| Cleanup slows down the database | Batch too large, missing index, or overly frequent cron | Optimize `EXPIRY_TIME`, batch size, and cadence |
| Sessions expire early on one node | Clock skew or inconsistent timeout config | Synchronize clocks and repository config across nodes |
| Cookie not sent by browser | Misconfigured `Secure`/`SameSite`/`Domain`/`Path` or HTTPS | Inspect browser DevTools and reverse proxy |

## 13. Testing Checklist

Before finalizing integration tests, verify:

1. Tests use the application's actual Spring Session repository and filter.
2. Idle timeout is shortened only in the test profile without altering production config.
3. The first request creates a session and the test extracts the session ID cookie from the response.
4. Requests before TTL restore the attribute.
5. No requests refresh the session during the measured idle window.
6. Requests after TTL do not restore the old session.
7. Cookie `Max-Age`/`Expires` is tested separately from server timeout.
8. Browser expiration is verified with browser automation if required by the product.
9. The JDBC cleanup job is tested with zero traffic.
10. Redis expiration events/key cleanup are tested with appropriate keyspace notifications.
11. Tests distinguish logical expiration from physical deletion.
12. Auxiliary attribute rows/keys are cleaned up per repository semantics.
13. Eventual assertions have deadlines and safety margins rather than tight boundary sleeps.
14. Raw session IDs or cookies are never logged.

## 14. Practical Workflow

1. Configure Spring Session Redis/JDBC with a short idle timeout in a test profile.
2. Create test endpoints for session creation and reading via `getSession(false)`.
3. Send the initial request, extract the cookie, and confirm the next request restores the attribute.
4. Leave the session idle past the TTL without sending refreshing requests.
5. Verify the repository rejects the old session ID.
6. Configure cookie `Max-Age` separately and verify the `Set-Cookie` header.
7. Use browser automation to confirm the browser stops sending the cookie once it expires.
8. For JDBC, configure a short test `cleanupCron` and verify rows/attributes are deleted with no traffic.
9. For Redis, verify TTL, keyspace notifications, and index/event cleanup.
10. Measure backlog, cleanup duration, and scheduler errors in tests/monitoring.

Idle timeout governs when Spring Session stops accepting a session; cookie expiration governs when the client stops sending the session ID; cleanup governs when expired data is physically purged from the store. Tests must separate these three behaviors. Verify that old sessions are rejected after idle timeout, test browser cookies with a real browser when needed, and prove JDBC/Redis cleanup still runs when no new requests arrive.

## References

- [Spring Session — HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Spring Session — Redis Configuration and Expiration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC Configuration and Cleanup](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Session API — JdbcIndexedSessionRepository](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/jdbc/JdbcIndexedSessionRepository.html)
- [Spring Session API — DefaultCookieSerializer](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/DefaultCookieSerializer.html)
- [Spring Framework — Testing with MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html)
- [Awaitility — Usage](https://github.com/awaitility/awaitility/wiki/Usage)
- [Redis — Keyspace Notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/)
