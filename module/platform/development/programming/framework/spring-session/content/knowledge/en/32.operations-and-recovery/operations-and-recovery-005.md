# Session Store Timeouts and Distinguishing Auth Failures from Infrastructure Errors

Spring Session stores session state outside the application process, usually in Redis or JDBC. When a request needs to restore `HttpSession` or `WebSession`, the application must reach this datastore. If the read or write operation times out, the application cannot conclude that the user logged out, the session expired, or the credentials were wrong. It may be an infrastructure error temporarily preventing verification of authentication state.

In operations, two very different timeout categories must be distinguished: **session inactivity timeout** and **timeouts waiting for a session store operation**. The former is a session lifecycle policy; the latter bounds connection setup, pool acquisition, command/query execution, or response waiting. Conflating these two can turn Redis/JDBC failures into login screens, forcing users to log in repeatedly and masking infrastructure outages.

## 1. Two Distinct Meanings of "Session Store Timeout"

| Timeout type | Example | Correct outcome when it occurs |
|---|---|---|
| Session inactivity timeout | User inactive for 30 minutes | Session expires per policy; next request must re-authenticate |
| Redis connect timeout | Application cannot connect to Redis within limit | Infrastructure error; current session cannot be verified |
| Redis command timeout | Session read/write command receives no timely reply | Infrastructure error; operation outcome may be uncertain |
| JDBC pool acquisition timeout | Unable to obtain a connection from HikariCP | Pool saturation or database error; not invalid credentials |
| JDBC query/statement timeout | Session query runs too long | Datastore access error; investigate query, locks, or DB load |
| HTTP/proxy timeout | Gateway stops waiting for the application | Request terminated at HTTP layer; cause may be app or store |

`maxInactiveInterval` controls how long a session can remain idle. It is not a Redis socket timeout, not a connection pool wait timeout, and not an HTTP request timeout.

## 2. Request Lifecycle When Spring Session Accesses the Repository

In a Servlet application, `SessionRepositoryFilter` wraps request/response so `HttpSession` is managed by Spring Session. When code or Spring Security needs the session, the repository loads data from Redis/JDBC. Session changes are persisted according to the configured lifecycle and `FlushMode`/`SaveMode`.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Application
    participant F as SessionRepositoryFilter
    participant R as Redis/JDBC
    C->>A: Request + session cookie
    A->>F: Resolve HttpSession
    F->>R: Load session by ID
    alt Store returns data
        R-->>F: Session or not found/expired
        F-->>A: Valid session or new/anonymous session
        A-->>F: Response and session changes
        F->>R: Save/delete if needed
        R-->>F: Complete
        F-->>C: HTTP response
    else Store timeout or unreachable
        R--xF: Connection/command/query failure
        F--xA: Repository exception
        A-->>C: Service error if mapped properly
    end
```

A "session not found" result is different from "unable to query session". If the repository returns no record or an expired session, the application can treat it as an anonymous session. If the repository does not respond, the application does not know whether the session exists.

## 3. Distinguishing Auth Errors, Expired Sessions, and Infrastructure Errors

Three situations can cause a user to no longer appear logged in, yet their causes and handling differ:

| Situation | What the application knows | Typical appropriate behavior |
|---|---|---|
| Wrong username/password | Authentication provider checked credentials and rejected them | `401` or redirect to login depending on app style |
| Account locked/disabled | Provider determined account state is not allowed to log in | Deny authentication, show suitable message without leaking too much detail |
| Session ID does not exist or expired | Repository queried successfully and confirmed no valid session | Anonymous, `401`, or redirect to login |
| User logged out/session revoked | Repository queried successfully but session was deleted/invalidated | Anonymous or reject protected request |
| Missing access permission | User is authenticated but lacks required authority | `403 Forbidden` per configuration |
| Redis/JDBC timeout | Cannot determine session state | Service error, typically `503` or classified `5xx` |
| Connection pool exhausted | Application cannot acquire a connection to read/write session | Infrastructure error; investigate pool/database and load |

`401` and login redirects are common representations for unauthenticated requests, though exact responses depend on `AuthenticationEntryPoint`, client type, and Spring Security configuration. `403` can also stem from CSRF or authorization policies, not solely from missing roles.

Core rule: treat a request as anonymous due to a missing session only when the repository answered successfully. A timeout is not evidence that the session expired.

## 4. Distinguishing Session Inactivity Timeout from Cookie Lifetime

Server-side sessions and browser cookies have independent lifetimes:

- `maxInactiveInterval`: how long a session may remain idle before expiring.
- Redis TTL or `EXPIRY_TIME` in JDBC: the repository's storage/marking mechanism for expiration time.
- Cookie `Max-Age`/`Expires`: how long the browser retains the session ID cookie.
- Remember-me validity: how long Spring Security's long-lived credential can re-authenticate automatically.
- HTTP request timeout: total time limit for processing one request.

Closing the browser does not guarantee the session in Redis/JDBC is deleted immediately. The cookie may expire in the browser while the session record awaits cleanup. Conversely, a cookie may still be sent after the server-side session has expired; the repository returns no valid session.

With a 30-minute session timeout, a valid request can update last-access time and extend the inactivity window per repository semantics. Do not confuse a Redis key physically lingering during a grace period with the session still being valid for authentication. The repository must enforce logical expiration checks.

## 5. Configuring Timeouts Layer by Layer

Do not set one uniform timeout across every layer. Each timeout protects a different resource:

| Layer | Config/control point | Purpose |
|---|---|---|
| Spring Session | `spring.session.timeout` or `setMaxInactiveInterval` | Session inactivity lifecycle |
| Redis connect | Redis client connect timeout | Limit connection establishment wait |
| Redis command | Client command/socket timeout | Limit command response wait |
| Connection pool | Pool borrow wait limit | Prevent requests waiting indefinitely on pool |
| JDBC connection | HikariCP `connection-timeout` | Limit connection acquisition wait |
| JDBC statement/query | Query timeout or statement/database timeout | Bound slow queries/locks |
| Application request | Servlet async/request deadline if present | Bound total processing time |
| Gateway/load balancer | Upstream response timeout | Bound how long the client waits |

Values must maintain sensible relationships. Pool wait time plus store operation time and application processing must fit within the request budget. If the gateway times out after 2 seconds while the JDBC query timeout is 30 seconds, the client already gets an error while the worker may keep holding a connection and continuing work.

## 6. Spring Boot Configuration Example

The example below illustrates common properties in modern Spring Boot releases:

```properties
# Session inactivity timeout
spring.session.timeout=30m

# Redis client timeouts
spring.data.redis.connect-timeout=1s
spring.data.redis.timeout=700ms

# JDBC connection pool acquisition timeout (milliseconds)
spring.datasource.hikari.connection-timeout=1000
```

Property prefixes and Redis configuration styles can vary across Spring Boot versions (for example, older lines used `spring.redis.*`). Verify your project version's metadata. `spring.datasource.hikari.connection-timeout` only bounds waiting to borrow a connection from the pool; it is not a query timeout. For JDBC statements, use the API/configuration supported by your driver, `JdbcTemplate`, or database to set an appropriate query timeout.

Values like 1 second and 700 milliseconds are purely illustrative to show timeout relationships, not universal production recommendations. Measure real latency, network topology, peak load, and SLA requirements before choosing values.

If declaring `@EnableRedisHttpSession` with `maxInactiveIntervalInSeconds`, ensure the annotation value and `spring.session.timeout` do not create confusion. Explicit Java configuration may govern the repository instead of auto-configuration.

## 7. Budgeting Timeouts Against Request Deadlines

A single request may need to acquire a connection, reach Redis, run multiple commands, execute business logic, and persist the session before completing the response. Allocate budgets against the end-to-end deadline:

```text
Gateway deadline:                 2,000 ms
Application processing budget:   1,600 ms
  Pool acquisition:                100 ms
  Store connect/command budget:     400 ms
  Business processing:             800 ms
  Session save + response margin:  300 ms
```

This is an illustrative allocation, not an exact additive formula for every request; some operations overlap or reuse connections. The goal is to prevent inner-layer timeouts from greatly exceeding outer deadlines while leaving enough headroom to save the session and send the response.

If the repository timeout nearly equals the gateway timeout, the application may not have time to classify the error or return a structured response. If the repository timeout is too tight, minor latency blips cause false errors. Use p95/p99 histograms and error rates to tune.

## 8. Redis Timeouts: Connect, Command, and Pool

Distinguish these Redis errors:

- **Connect timeout:** failed to finish TCP/TLS handshake or establish a connection to Redis.
- **Command timeout:** command was sent, but the client received no response within the limit.
- **Pool wait timeout:** no connection or connection slot became available within the wait window.
- **Connection reset/closed:** connection dropped due to network, failover, or server close.
- **Server busy/slow command:** Redis responds slowly due to load, heavy commands, or persistence/failover.

A command timeout has an uncertain outcome: Redis may have executed the command while the reply was lost on the wire. For read commands, retrying is usually low-risk; for write commands, evaluate idempotency and final state. Never retry unboundedly or replay entire requests with business side effects.

Monitor Redis latency, connected clients, rejected connections, pool active/idle, pending acquisitions, command latency, and failover errors. If multiple instances time out simultaneously, investigate Redis/networking before blindly enlarging pool sizes.

## 9. JDBC Timeouts: Acquisition, Query, and Lock

With Spring Session JDBC, load/save/delete operations flow through the datasource and database. Common timeout causes:

- HikariCP runs out of connections because requests wait or hold connections too long.
- Database is CPU- or I/O-saturated.
- Session queries wait on locks or run slowly due to missing/unsuitable indexes.
- Network between application and database experiences packet loss or drops.
- Database failover or stale connections in the pool.
- Session cleanup runs too heavily and contends with request traffic.

Distinguish pool acquisition timeouts from statement timeouts. Pool timeouts happen before any SQL statement is sent. Query timeouts happen after a connection is granted, when the statement fails to finish on time.

Monitor HikariCP active/idle/pending, acquisition time, usage time, connection timeouts, DB lock waits, slow queries, transaction duration, and cleanup jobs. Do not raise `maximumPoolSize` if the database is already overloaded; doing so lets more concurrent queries hit the DB and worsens congestion.

## 10. Handling Authentication Errors with Accurate Semantics

Spring Security separates authentication-stage errors from resource-access errors:

- `AuthenticationException`: authentication failed, e.g., invalid credentials or account disallowed from logging in.
- `AccessDeniedException`: user is authenticated but lacks permission, or request violates a policy such as CSRF.
- Missing/expired session: no `Authentication` is restored; application treats request as anonymous.
- Repository/infrastructure exception: unable to load or persist authentication state; must not be converted into bad password.

If a user enters a wrong password, the system can return an authentication failure message and increment `authentication_failure`. If Redis times out while Spring Security restores `SecurityContext`, that is `session_store_failure` or `dependency_timeout`. Keep these two metrics separate so operations does not mistake a Redis outage for credential stuffing.

Never catch all exceptions and throw `BadCredentialsException`. Doing so misleads users, corrupts security metrics, and may trigger account lockouts due to infrastructure errors.

## 11. When the Repository Is Unreachable, Fail Closed

If the application cannot read the session store, it cannot verify whether the current session ID maps to a valid `SecurityContext`. For endpoints requiring authentication, safe behavior is refusing to process as an authenticated request and returning an appropriate service error.

Do not:

- Silently fall back to a per-node in-memory session.
- Assume the user logged out simply because Redis failed to reply.
- Translate repository exceptions into `BadCredentialsException`.
- Bypass authorization checks because `SecurityContext` could not be read.
- Return a success response for sensitive operations when the session cannot be verified.

Public/stateless endpoints may keep serving if they do not require the session store. Separate session-free paths explicitly or apply a stateless security policy. However, for requests requiring restored authentication state, never infer identity when the repository fails.

Failing closed does not mean every request must fail if Redis disconnects. Public endpoints independent of sessions can keep running; session-requiring endpoints must reject or return a service error. Scope of impact must be clearly defined in security configuration.

## 12. Mapping Infrastructure Errors to HTTP Responses

Redis/JDBC errors can occur in the filter chain, when a controller calls `getSession()`, or when `SessionRepositoryFilter` saves the session after downstream filters/controllers finish. Consequently, a plain `@ControllerAdvice` alone may miss exceptions thrown inside filters or during response commit.

Error handling design should:

1. Recognize known repository/driver exception types rather than catching every `RuntimeException`.
2. Map transient dependency errors to `503 Service Unavailable` or an API-contract-appropriate `5xx` status.
3. For browser requests, display a temporary error page; do not redirect to login as if the session expired.
4. Preserve `401`/login redirects for genuine authentication failures or invalid/expired sessions.
5. Never expose hostnames, connection strings, SQL, or stack traces to clients.
6. Log correlation ID, dependency type, and sanitized exception class.

Place exception translation at a boundary wide enough to cover session operations, including filter save if needed. In Servlet apps, this may require an outer filter wrapping Spring Session's filter or container error dispatch handling; test actual filter ordering. Never insert filters arbitrarily in a way that alters the relative order of `SessionRepositoryFilter` and Spring Security.

## 13. Why Not Redirect to Login When Redis Times Out?

Suppose the browser sends a valid session cookie while Redis temporarily stops responding. If the application converts that error into an anonymous session and redirects to `/login`, the user perceives being logged out. After Redis recovers, the old session may still exist and the user could create a second session without revoking the first.

This behavior causes:

- Confusion between operational outages and authentication failures.
- Login traffic spikes immediately after the store recovers.
- Duplicate sessions for the same user.
- Skewed logout/session-expiration metrics.
- Masked Redis/JDBC outages and longer time to resolution.

For APIs, returning `503` lets clients recognize dependency unavailability and retry per policy. For browsers, show a "session service temporarily unavailable, please try again" message rather than clearing cookies or forcing password re-entry. Never delete the session cookie when server-side state is unknown.

## 14. Errors Saving Session After Business Logic Committed

A tricky scenario is when the controller completes business work, yet session save fails at the end of the request. For instance, the controller updates a shopping cart in the business database and prepares the response, then `SessionRepositoryFilter` fails to save the `cartId` attribute.

Do not blindly retry the whole request just because session save timed out. Business work may have committed, risking duplicate orders or double payments. Instead:

- Use idempotency keys for business operations that cannot safely repeat.
- Separate business transactions from session state and establish commit outcome clearly.
- Log correlation IDs to investigate out-of-sync state.
- Retry repository operations only when operation semantics permit and inputs are still valid.
- Do not report success if the response depends on unsaved session state and saving failed.

A client-side timeout also does not prove the server failed to commit. APIs with side effects should support outcome lookup by idempotency key rather than asking users to resubmit.

## 15. Retries, Circuit Breakers, and Wait Caps

Retries can ride out brief network glitches, but poorly designed retries amplify load right when the dependency is struggling.

Principles:

- Retry only recognized transient errors, never authentication or data errors.
- Cap both retry attempts and total retry duration.
- Use exponential backoff with jitter where appropriate.
- Do not pin servlet threads or JDBC connections during long waits.
- Avoid stacked retries across multiple layers (HTTP client, service, repository, proxy) multiplying request counts.
- For uncertain write outcomes, assess idempotency before retrying.
- Circuit breakers can stop piling requests onto a failing dependency, provided the open state returns an explicit service error.

Do not use fallback caches or in-memory sessions to simulate a healthy session store. Fallbacks are viable only when explicitly architected for consistency, expiry, security, and reconciliation; in most authenticated apps, a local session cannot safely replace shared state.

## 16. Readiness, Liveness, and Session Store Health

Readiness and liveness serve distinct goals:

- **Liveness:** is the process alive and able to continue running?
- **Readiness:** is the instance capable of serving production traffic, including required dependencies like the session store?

If Redis/JDBC is a hard dependency for authenticated requests, readiness can transition to `DOWN` when the store is unreachable beyond a defined threshold. The load balancer/orchestrator then stops routing new requests to unready instances.

Do not fail liveness immediately on transient Redis errors, which causes orchestrators to restart fleets en masse and unleash reconnection storms onto an overloaded dependency. Liveness reflects process health; readiness reflects serving capability. Health indicators need short timeouts to avoid adding load or hanging threads when dependencies fail.

If certain sessionless endpoints can still serve, consider scoped readiness or separate routing. However, never send authentication-requiring endpoints to nodes unable to check sessions.

## 17. Observing and Alerting on the Right Error Types

Track metrics separately:

| Metric/log | Category | Purpose |
|---|---|---|
| Authentication failures | Authentication | Detect invalid credentials or login attacks |
| Session not found/expired | Session lifecycle | Track session expiry and stale cookies |
| Session repository load/save failures | Session infrastructure | Detect Redis/JDBC errors |
| Redis connect/command timeouts | Redis | Distinguish network, server, and slow commands |
| Hikari pending/acquisition timeouts | JDBC pool | Detect pool exhaustion or slow DB |
| SQL query/lock timeouts | Database | Detect slow queries and locks |
| HTTP 503/5xx from dependency | Application | Track user-facing impact |
| Session save latency p95/p99 | Repository | Spot degradation before widespread timeouts |

Logs should include request correlation ID, instance ID, dependency type, operation (load/save/delete), elapsed time, and exception class. Never log session IDs, cookies, passwords, OTPs, tokens, or `SecurityContext` payloads. When linking multiple logs is needed, use short-lived redacted hashes or identifiers.

Set separate alerts for authentication failure spikes and repository timeout spikes. Credential stuffing typically shows high rejection counts for authentication; a Redis outage typically shows errors distributed across many principals, multiple instances, and aligned with dependency telemetry.

## 18. Runbook: Classifying a Request Redirected to Login

When users report being sent to login or an API returns `401`, proceed in order:

1. Inspect response and correlation ID; determine whether it was `401`, redirect, `403`, or `5xx`.
2. Check whether the request sent the session cookie with the right name/path/domain, without copying cookie values into tickets/logs.
3. Check whether repository load completed successfully or timed out.
4. If load succeeded with missing/expired session, check inactivity timeout, logout, and stale cookies.
5. If repository load failed, check Redis/JDBC, network, TLS, DNS, pools, and failover.
6. Check Spring Security logs to distinguish `AuthenticationException`, `AccessDeniedException`, and repository exceptions.
7. Compare across instances: is one node using a different namespace, serializer, or datasource?
8. Check whether the app mis-maps repository errors into anonymous state/login redirects.
9. After dependency recovery, verify requests carrying existing cookies per policy; avoid bulk-deleting or regenerating sessions automatically.
10. Record start/end times, error rates, and recovery actions.

Do not ask users to re-enter passwords repeatedly before determining whether the issue is authentication or infrastructure. Repeated logins can overload identity providers and mint extra sessions.

## 19. Runbook: Redis Unresponsive

Diagnostic steps:

- Check DNS, routing, firewall, TLS certificates, and credentials/ACLs.
- Check Redis endpoint, primary/replica roles, and failover state.
- Check connected clients, rejected connections, memory, CPU, latency, and slow commands.
- Check Lettuce/Jedis pools: active, idle, pending, and acquisition waits.
- Check connect timeout and command timeout applied on each instance.
- Confirm every instance uses the same endpoint, database, and namespace.
- Inspect serialization errors separately; deserialization errors are not connection timeouts.
- Once Redis recovers, test session read/write with a test account and verify logout/expiry.

Never run `FLUSHDB`/`FLUSHALL` to "fix" the session store. Never raise timeouts unboundedly or expand connection pools recklessly. If Redis failed over, allow clients to reconnect per config and verify session state; never assume every timed-out write failed to execute.

## 20. Runbook: JDBC Session Repository Slow or Timing Out

Diagnostic steps:

- Check database availability, DNS, TLS, and network.
- Check Hikari active/idle/pending and acquisition timeouts.
- Check session queries, execution plans, indexes, and lock waits.
- Check transaction durations and running cleanup jobs.
- Check database failover or stale connections in the pool.
- Distinguish connection acquisition errors from query timeouts.
- Confirm nodes share the same datasource/schema/table and compatible migrations.
- After recovery, verify sessions can load and save, then verify expiration cleanup.

Never truncate session tables to resolve pool timeouts. Never enlarge pools if the database is saturated. Find the cause of long-held connections, slow queries, or insufficient capacity before tuning.

## 21. Verifying Recovery After the Store Returns

Once Redis/JDBC recovers, verify across layers:

1. Connection pool/client reconnects cleanly.
2. Repository can read a known test session.
3. Repository can create, update, and delete a test session.
4. Different instances read the same session from the shared store.
5. Expired sessions are still not restored merely because physical keys/rows linger.
6. Logged-out sessions do not resurrect from caches or stale replicas.
7. Event listeners/expiration subscribers reconnect if required by the implementation.
8. Metrics and alerts return to baseline.

If replica lag or backup restoration occurred, assess the risk of revoked sessions reappearing. You may need to rotate namespaces/versions or require planned re-authentication if revocation integrity cannot be proven.

## 22. Testing Timeouts and Error Distinction

Tests must simulate both valid session expiration and unreachable repositories:

| Test case | How to simulate | Expected outcome |
|---|---|---|
| Session hits inactivity timeout | Create short-timeout session and wait/advance clock | Repository returns no valid session; request becomes anonymous/login |
| Non-existent cookie ID | Send random ID | Authentication not restored; no store outage reported |
| Redis connection refused | Stop Redis or block connections in test | Dependency error/`503` for session-requiring endpoints |
| Redis command delay | Fault injection/proxy delays commands past timeout | Repository timeout classified as infrastructure |
| JDBC pool exhausted | Hold all connections in controlled test | Pool acquisition timeout, not bad credentials |
| JDBC query/lock timeout | Hold lock or induce slow query in test DB | Database operation timeout and matching alert |
| Logout while store healthy | Invalidate session via one node | Other nodes reject old cookie |
| Store outage then recovery | Break then restore dependency | Session state obeys repository data; no local fallback |
| Save timeout after business commit | Deliberately slow store after business work | Side effects not blindly retried |

Use Testcontainers for Redis/JDBC and proxies/fault injection in test environments. Never induce network faults or stop production dependencies to rehearse runbooks. Every test needs finite timeouts and resource cleanup.

## 23. Testing Exception Translation in the Filter Chain

Because the Spring Session filter may read or save sessions outside controller execution, unit tests calling service methods alone are insufficient. Test HTTP requests through the full filter chain:

1. Send a request with a valid session cookie to a protected endpoint.
2. Make repository load fail; confirm the response is a dependency error, not a login redirect.
3. Let load succeed but fail save when the request finishes; confirm success is not falsely reported if save is required for the operation.
4. Send bad credentials while the store is healthy; confirm it remains an authentication failure.
5. Send an expired session cookie while the store is healthy; confirm anonymous/login behavior.
6. Send a sessionless public request while the store fails; confirm behavior matches security design without accidentally creating a session.

Tests must run with production filter ordering. If an exception translation filter is placed in the wrong order, it may miss errors raised inside `SessionRepositoryFilter` or alter security semantics.

## 24. Clock Synchronization and Expiration

Expiration relies on time, so system clocks must be synchronized. Instances with drifting clocks may compute last-access/expiry timestamps differently, especially when timestamps are generated in the application and persisted to a database.

- Synchronize clocks using NTP/chrony or platform services.
- Monitor clock skew between application nodes and databases.
- Avoid setting ultra-short timeouts close to clock skew margins.
- In tests, prefer controllable clocks or polling for expiration conditions instead of fixed `Thread.sleep` calls.
- Distinguish logical expiration time from physical deletion time by Redis/JDBC cleanup.

Clock skew is neither an authentication failure nor a Redis command timeout. If multiple nodes report abnormal session expirations, compare timestamps/clocks before blaming cookies or credentials.

## 25. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Better approach |
|---|---|---|
| Translating repository timeouts to `BadCredentialsException` | Wrong metrics, false account lockouts, forced re-logins | Classify dependency exceptions separately |
| Treating every session miss as a store outage | False outage alerts when sessions legitimately expire | Distinguish empty results from exceptions |
| Treating store timeouts as session expired | May delete cookies and break session resumption after recovery | Return service error, preserve client cookie |
| Falling back to per-node in-memory sessions | Fragmented auth state, inconsistent logout | Fail closed for session-requiring endpoints |
| Unbounded retries | Amplifies outages and pins threads/connections | Bounded retries, backoff, and deadlines |
| Increasing pool size to cure slow DB | Overloads database further | Analyze pool wait, queries, locks, and DB capacity |
| Setting store timeouts far longer than gateway timeouts | Workers keep running after clients already timed out | Align timeout budgets |
| Catching all exceptions and returning `503` | Hides programming and business bugs | Map only recognized infrastructure exceptions |
| Retrying full `POST` after save timeout | Business side effects may repeat | Use idempotency keys and check commit outcome |

## 26. Configuration and Operations Checklist

| Item | Pass criteria |
|---|---|
| Session TTL | Configured per inactivity policy, not confused with network timeouts |
| Redis/JDBC timeouts | Bounds set for connect, command/query, and pool wait |
| Request deadline | Inner-layer timeouts fit inside overall request budget |
| Error classification | Auth failure, session expiry, and repository failure have separate metrics/responses |
| Failure mode | Session-requiring endpoints fail closed when state cannot be verified |
| HTTP response | Dependency timeouts are never turned into login redirects or bad credentials |
| Retries | Bounded, with backoff and idempotency awareness |
| Health | Readiness reflects dependencies; liveness avoids restart loops on transient errors |
| Observability | Latency, timeout, pool, query/command, and 5xx metrics exist |
| Security | Logs never contain session IDs, cookies, tokens, or credentials |
| Recovery | Read/write/delete and post-recovery existing-session checks exist |
| Testing | Fault injection for Redis/JDBC and filter-chain tests exist |

## 27. Incident Handling Procedure for Operations Teams

1. Determine start time, affected instance scope, and error rate.
2. Classify responses: auth failure, anonymous/session expired, `403`, `503`, or `5xx`.
3. Inspect repository load/save latency and exception classes.
4. Inspect Redis connections/commands or JDBC pool/queries/locks accordingly.
5. Compare timeouts across client, gateway, application, pool, and store.
6. Transition readiness of instances unable to reach the dependency per policy; avoid mass restarts if processes are healthy.
7. Restore dependency or network connectivity and monitor client reconnection.
8. Verify session read/write/delete on the shared store and verify logout/expiry.
9. Check business side effects of timed-out requests before asking clients to retry.
10. Close incident once error rates, latency, and readiness stabilize; document root cause and tune timeouts/alerts.

## 28. Official Documentation for Reference

Exact properties and exceptions vary across Spring Boot, Spring Session, Spring Data Redis, and JDBC driver versions. Cross-check against your exact running dependencies:

- [Spring Session — Redis configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Session — HttpSession integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Spring Security — Authentication architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [Spring Boot — Application properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)

A session hitting its inactivity timeout is a normal lifecycle result: the repository queried successfully and found no valid session remaining. A Redis/JDBC timeout is an infrastructure error: the application cannot determine session state. Keep these two cases distinct in exception handling, HTTP responses, metrics, and runbooks. Budget connect, pool, command/query, and request timeouts coherently; when the session store cannot verify state, authenticated endpoints must fail closed and report a service error rather than pretending the user mistyped a password or logged out.
