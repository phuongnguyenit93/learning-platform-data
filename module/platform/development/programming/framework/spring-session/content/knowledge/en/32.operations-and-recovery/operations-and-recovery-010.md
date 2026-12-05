# Alerting on Session Save Failures, Cleanup Backlogs, and Abnormal Session Creation

Spring Session stores session state in Redis or JDBC so multiple instances can restore the same `HttpSession`. Because sessions often participate in authentication and user experience, save failures, delayed expiration cleanup, or abnormal spikes in session creation rate can all undermine system stability and security.

Three signal groups should be monitored separately:

- **Session save failures:** the repository fails to persist changes due to timeouts, connection errors, serialization failures, or resource exhaustion.
- **Cleanup backlog:** sessions have expired, yet underlying data or expiration processing has not been cleaned up on cadence.
- **Abnormal session creation:** the application mints far too many new sessions, often caused by endpoints accidentally calling `getSession()`, cookies not being sent back, bot traffic, or post-deployment misconfiguration.

Do not lump everything into one generic alert. Measure creation, load, save, delete, and expiration counts separately, along with processing latency, error rates, store utilization, and cleanup lag. When signals are separated, operations teams can pinpoint whether an incident lives in the request path, Redis/JDBC, cookies, configuration, or background jobs.

## 1. Session Lifecycle and Potential Failure Points

In Servlet applications, Spring Session replaces local `HttpSession` storage via `SessionRepositoryFilter`. The filter loads the session when needed, tracks changes, and persists the session according to the request/response lifecycle.

    Browser sends cookie
           |
           v
    SessionRepositoryFilter
           |
           v
    findById(sessionId)
           |
           v
    Controller reads / updates attributes
           |
           v
    Repository save(session)
           |
           v
    Redis or JDBC

Failures can occur at multiple points:

1. The client omits the cookie or sends the wrong cookie.
2. The repository does not find the session.
3. The store is unreachable or responds too slowly.
4. Session attributes fail to serialize/deserialize.
5. Writes are rejected due to memory exhaustion or quotas.
6. JDBC transactions time out, deadlock, or lack privileges.
7. The request ends before saving finishes.
8. Cleanup or expiration runs concurrently with an active request using the session.

A successful HTTP response does not always prove session data was durably persisted. Observe failures at the repository/filter boundary and verify with a subsequent request reloading the session from the store.

## 2. Distinguishing Request Errors from Session Save Failures

Not every HTTP `401`, `403`, or `500` is a session save error.

| Symptom | Potentially related to | What to check |
|---|---|---|
| `401` after login | Cookie not sent, session not loaded, `SecurityContext` missing | Cookies, repository lookup, security chain |
| `403` | CSRF or authorization | Security logs, CSRF token, principal authorities |
| `500` at end of response | Session save or response commit error | Exception chain, repository latency |
| Login succeeds, next request loses auth | Save failed, cookie not issued, wrong namespace | `Set-Cookie`, store, namespace |
| Slow requests when session exists | Redis/JDBC latency or serialization | Repository timers, connection pool, payload |
| Session expires early | Timeout, clock skew, last access, or cleanup | Expiry metadata, TTL, node clocks |

Place metrics and logs where load, save, delete, and event operations are distinguishable. Monitoring HTTP status codes alone makes it hard to tell whether an error happened in a controller or when the Spring Session filter saved the session at request end.

## 3. Common Causes of Save Failures

**Redis:**

- Redis unavailable, failing over, or experiencing unstable networking.
- Connection pool exhaustion or command timeouts.
- Redis rejecting writes due to `maxmemory` and `noeviction`.
- ACLs denying required commands or key patterns.
- Serialization errors from incompatible session attributes.
- Elevated Redis latency from other workloads or hot keys.
- Mismatched namespaces or endpoint configurations across nodes.

**JDBC:**

- Database unreachable or connection pool exhausted.
- Transaction timeouts, lock waits, or deadlocks.
- Missing session/attributes tables, wrong schema, or mismatched column types.
- Runtime user missing `INSERT`/`UPDATE`/`DELETE` privileges.
- Unsuitable indexes or query plans as tables grow.
- Serialization failures before writing attributes.
- Cleanup jobs contending with concurrent request updates.

**Application:**

- Storing objects not serializable by the configured serializer.
- Incompatible session attribute class changes across versions.
- Oversized session payloads.
- Concurrent requests overwriting with stale snapshots.
- Request aborted mid-write.
- Code swallowing exceptions or sending a success response before saving completes in self-managed workflows.

## 4. Instrumenting Repository Operations

For `SessionRepository` operations called directly in services, measure duration and errors right at the service boundary:

~~~java
public void saveWorkflowSession(Session session) {
    Timer.Sample sample = Timer.start(meterRegistry);

    try {
        sessionRepository.save(session);
        meterRegistry.counter(
                "app.session.repository.operations",
                "operation", "save",
                "result", "success"
        ).increment();
    } catch (RuntimeException ex) {
        meterRegistry.counter(
                "app.session.repository.operations",
                "operation", "save",
                "result", "failure"
        ).increment();
        throw ex;
    } finally {
        sample.stop(Timer.builder("app.session.repository.duration")
                .tag("operation", "save")
                .register(meterRegistry));
    }
}
~~~

This example applies to code invoking the repository directly. With standard `HttpSession`, saving often runs inside `SessionRepositoryFilter` after the controller returns. In that case, service-layer instrumentation misses the filter write path. Instrument repository implementations/decorators or the filter boundary in a manner compatible with your Spring Session setup.

Never swallow exceptions and return success. If the repository fails to persist `SecurityContext` or mandatory state, follow the defined error policy. If a session holds only rebuildable secondary data, an application may opt into an explicit fallback, clearly separated from authenticated session state.

## 5. Minimum Metric Set

Maintain a consistent metric set across Redis and JDBC:

| Metric | Type | Meaning |
|---|---|---|
| `app.session.repository.operations` | Counter | Operation counts by operation/result |
| `app.session.repository.duration` | Timer | Latency of load/save/delete |
| `app.session.repository.errors` | Counter | Errors by store and root-cause category |
| `app.session.created` | Counter | Session creation rate |
| `app.session.expired` | Counter | Observed expiration events |
| `app.session.deleted` | Counter | Deleted sessions count |
| `app.session.active.estimated` | Gauge | Estimated active valid sessions |
| `app.session.cleanup.duration` | Timer | Cleanup execution duration |
| `app.session.cleanup.deleted` | Counter | Records/keys removed by cleanup |
| `app.session.cleanup.failures` | Counter | Failed cleanup runs |
| `app.session.payload.bytes` | Distribution summary | Payload size where measurable |

These metric names are application conventions, not claims that Spring Session emits all of them automatically. Instrument them explicitly or integrate suitable exporters.

Never use session IDs, usernames, emails, full IPs, or arbitrary tenant IDs as metric tags. High-cardinality tags bloat metric backends and risk leaking sensitive data. Stick to bounded tags like `store=redis/jdbc`, `operation=save`, `result=success/failure`, `error_class=timeout/serialization/connection`.

## 6. Measuring Error Rates and Latency, Not Just Raw Counts

A single error may be transient noise. A steadily rising error ratio or elevated p99 latency usually matters far more than raw error totals.

Key measurements to maintain:

- Ratio of failed saves to total save attempts.
- Ratio of load misses to total session-requiring requests.
- p50/p95/p99 latency for load, save, and delete.
- Timeouts broken down by store.
- Login request failures linked to repository errors.
- Time elapsed from session creation until successful reload.
- Retry rate and average retry count.

Example formulas:

    save_error_ratio =
        save_failure_count / max(save_attempt_count, 1)

    save_p99 =
        percentile_99(save_duration)

Alerts should rely on time windows and system baselines. Never hardcode arbitrary absolute thresholds across every environment; traffic volume, node count, Redis topology, and database capacity all differ.

## 7. Classifying Exceptions for Actionable Alerts

Do not count every `RuntimeException` identically. Grouping causes enables runbooks to prescribe the right response:

| Group | Example | Actionable direction |
|---|---|---|
| Connection | Redis/database unavailable | Check network, endpoints, failover |
| Timeout | Command/query timeout | Check latency, pools, load |
| Capacity | Redis OOM, connection limits | Check memory, quotas, pools |
| Authorization | Redis ACLs, database permissions | Check secrets and privileges |
| Serialization | Invalid class/type, serializer mismatch | Check session attributes and rollouts |
| Schema | Missing table/column, SQL mismatch | Check migrations |
| Concurrency | Deadlocks, stale updates | Check locks and concurrent requests |
| Configuration | Namespace, table, cookie mismatch | Compare node configurations |

Keep exception causes in internal logs protected by appropriate access controls. Never inject session objects or cookies into extra stack trace context. Some exception messages can embed keys or sensitive strings; sanitize them before shipping to centralized logging.

## 8. Severity Tiers for Save Failure Alerts

Severity can be tiered as:

- **Warning:** sporadic errors below threshold where retries or subsequent requests succeed.
- **Critical:** save error ratio exceeds threshold across consecutive evaluation windows.
- **Urgent:** login/authenticated sessions cannot persist, Redis/database unavailable, or cluster-wide pool exhaustion.

Rules must factor in both error ratio and minimum traffic volume. One request yielding one error equals 100%, yet rarely warrants paging on-call. Across thousands of requests, a 2% save error rate sustained for 10 minutes is an actionable incident.

Alert per node as well. If only one node fails, suspect configuration drift, a local network path, or a local pool. If all nodes fail simultaneously, inspect shared dependencies first.

## 9. Logging and Tracing Without Exposing Session Credentials

During investigations, correlate request logs with repository operations using:

- Trace ID or correlation ID.
- Node ID and build version.
- Operation: load/save/delete.
- Store type: Redis/JDBC.
- Duration and outcome.
- Classified exception class.
- Safely hashed session ID only when correlation is strictly necessary.

Never log raw session IDs, cookie headers, `SecurityContext`, access tokens, or full session attributes. A session ID is a bearer credential; anyone possessing it can hijack the session unless other defenses block them.

Avoid logging payloads to debug serialization in production. If reproduction is needed, use sanitized test fixtures in an isolated environment.

## 10. Cleanup: Expired Data Deletion vs. Expiration Events

Distinguish two separate actions:

1. **Removing expired data from the store:** Redis applies TTLs; JDBC requires cleanup jobs deleting expired rows.
2. **Delivering expiration/deletion events to the app:** listeners may need events to release auxiliary resources or update metrics.

These two are not synonymous. A session may expire logically before listeners process it; conversely, events may be missed temporarily due to notification misconfiguration or consumer failures.

Never treat received event counts as the sole measure of expired sessions. Pair them with periodic store reconciliation and cleanup metrics.

## 11. Redis TTL and Expiration

Spring Session Redis stores sessions with expirations per repository implementation. Redis expires keys via TTL using both lazy access checks and active background sweeps. Physical removal timestamps may not match the exact expiration second.

Track these Redis metrics:

- `used_memory` and `used_memory_rss`.
- `expired_keys`.
- `evicted_keys`.
- `keyspace_hits`/`keyspace_misses` where relevant.
- Command latency and rejected writes.
- Connection counts and replication lag.
- Key counts inside the session namespace if safely observable.

`expired_keys` measures Redis keys expired, not necessarily expired sessions: one session may span multiple keys/metadata structures. Do not equate it directly with logged-out users.

Avoid continuously scanning the entire keyspace to count sessions. On large clusters, `SCAN` adds load and returns a non-atomic snapshot. Rely on store metrics, supported indexes, or bounded inspection tools during maintenance windows.

## 12. Redis Keyspace Notifications and Session Events

Spring Session Redis can emit session lifecycle events driven by Redis keyspace notifications. To receive expiration events, Redis must enable matching notification flags. On managed Redis, applications often lack `CONFIG` privileges; notification settings must be provisioned by administrators or infrastructure.

When running Spring Session Redis, verify:

- Keyspace notifications are enabled per version requirements.
- Redis ACLs permit required commands and subscriptions.
- Listener containers connect to the right Redis endpoint and namespace.
- Event executor pools have adequate threads.
- Listeners do not block for long durations.
- Listener errors are logged with retry/reconciliation mechanisms.

Redis expiration events are not a durable queue guaranteeing exactly-once delivery. Events can arrive late or be dropped while listeners are disconnected. When business workflows require guaranteed cleanup of auxiliary resources, build idempotent handlers backed by periodic reconciliation.

## 13. Monitoring Event Listeners and Backlogs

When listeners consume session expiration/deletion events to clean up secondary data, measure:

- Events received by type.
- Events processed successfully/failed.
- Latency from event receipt to completion.
- Queue depth or executor active/pending counts.
- Retry counts.
- Events skipped because the session/resource was already gone.
- Age of the oldest pending event.

Handlers must be fast and idempotent. If external API calls or long tasks are required, enqueue durable work items rather than blocking listener threads. Never rely on listeners for work that cannot survive process restarts without recovery mechanisms.

`SessionDeletedEvent` and `SessionExpiredEvent` fire depending on repository implementation and configuration. Never assume every implementation emits identical events or guarantees single delivery. Verify contracts and test against your actual store.

## 14. JDBC Cleanup and Expired Row Backlogs

Spring Session JDBC stores session metadata in the session table and attributes in the attributes table. Expired sessions remain in database tables until the cleanup task deletes them.

Signs of a cleanup backlog:

- Rows with past expiry timestamps climbing continuously.
- Cleanup tasks running longer than their scheduled interval.
- Rows deleted per run dropping abnormally while expired rows climb.
- Cleanup queries experiencing lock waits or timeouts.
- Tables/indexes growing faster than expected.
- Connection pool saturation from queued cleanup work.

For default schemas, the table is commonly named `SPRING_SESSION` with column `EXPIRY_TIME`; names may differ if customized. Run read-only queries to estimate expired rows, adjusting SQL syntax to your database:

~~~sql
SELECT COUNT(*)
FROM SPRING_SESSION
WHERE EXPIRY_TIME < CURRENT_TIMESTAMP;
~~~

This is an illustrative query. Verify timestamp column types, timezones, and actual table names before executing. Counting huge tables can also be expensive; run on an appropriate schedule using indexes, never on every request.

## 15. Cleanup Schedules and Database Capacity

Spring Session JDBC includes an expired-session cleanup mechanism; exact scheduling configuration and property names vary by Spring Session/Spring Boot version. When managing cleanup explicitly, avoid accidentally running uncoordinated schedulers concurrently on every application instance.

When cleanup backlogs grow:

1. Confirm the cleanup task is actually enabled.
2. Inspect exceptions, cron/schedule settings, and the last successful run timestamp.
3. Inspect query plans and expiry indexes.
4. Measure lock waits, deadlocks, transaction duration, and pool usage.
5. Check whether new session creation spiked abruptly.
6. Tune batch sizes or schedules after measuring load.
7. Never delete rows that are still valid.
8. Verify session-to-attributes relationships so child data is purged properly.
9. Run reconciliation after recovery.
10. Record deleted row counts and execution durations.

Do not increase cleanup frequency blindly. Overly frequent jobs contend with live session saves and slow down the database. If custom cleanup runs across multiple nodes, use singleton scheduling/locking or partitioning so multiple nodes do not scan and delete the same rows simultaneously.

## 16. Measuring Cleanup Backlogs

A cleanup dashboard should display:

| Metric | Meaning |
|---|---|
| `expired_rows_estimate` | Estimated expired rows still present |
| `cleanup_last_success_timestamp` | Most recent successful cleanup run |
| `cleanup_duration` | Execution duration per run |
| `cleanup_rows_deleted` | Rows deleted per run |
| `cleanup_failures` | Failed cleanup runs |
| `oldest_expired_age` | Age of the oldest expired row |
| `cleanup_pool_wait` | Wait time for DB connections |
| `cleanup_lock_wait` | Wait time on database locks |

Not all metrics come out of the box; instrument jobs and queries appropriately. With Redis, rely on TTL and expired/evicted metrics alongside separate event-listener backlog tracking. Never attempt to convert Redis key counts directly into session counts without knowing your running version's exact key layout.

## 17. Abnormal Session Creation: Measuring Creation Rate

A jump in active sessions can reflect genuine new users, or it can mean requests are accidentally minting sessions. Monitor:

- `SessionCreatedEvent` rate.
- Ratio of new sessions to total requests.
- Session creation broken down by endpoint.
- Anonymous sessions vs. authenticated sessions.
- Sessions created that never receive a second request.
- New sessions per principal/device if modeled.
- Rate of sessions created and deleted/expired shortly thereafter.
- Cookies issued vs. cookies returned on subsequent requests.

`SessionCreatedEvent` is helpful for counting creation, though delivery depends on repository capabilities. Combine it with application instrumentation and store metrics rather than relying on event counts alone.

## 18. Common Causes of Abnormal Session Creation Spikes

**Code creating sessions accidentally:**

- Calling `request.getSession()` in a filter/interceptor on every request.
- Health checks or static assets creating sessions.
- Stateless APIs calling `getSession()`.
- Templates/views or CSRF flows creating sessions during rendering.
- Services creating sessions before verifying whether the request needs one.

**Cookies not sent back:**

- Wrong cookie `Domain` or `Path`.
- `Secure` cookie issued while follow-up requests arrive over HTTP.
- `SameSite` incompatible with redirects/cross-site flows.
- Reverse proxy failing to forward scheme/host headers accurately.
- Cookie names differing across nodes.
- Browsers blocking or clearing cookies.
- Parallel responses overwriting a new cookie with an older cookie.

**Anomalous traffic:**

- Bots/crawlers hitting session-creating endpoints.
- Credential stuffing or endpoint scanning.
- Retry loops from frontends or clients.
- Load tests exceeding planned capacity.
- Clients omitting cookie jars.

**Deployment/configuration:**

- Namespace changes preventing old sessions from being found.
- Nodes pointing to different stores or databases.
- Mismatched session cookie serializers.
- Serialization errors preventing session restoration, causing code to mint new sessions.
- Rolling deployments mixing incompatible versions.

## 19. Curbing Unnecessary Session Creation

When only checking for an existing session, use `getSession(false)`:

~~~java
@GetMapping("/account/status")
public ResponseEntity<String> status(HttpServletRequest request) {
    HttpSession session = request.getSession(false);

    if (session == null) {
        return ResponseEntity.status(401).body("No session");
    }

    return ResponseEntity.ok("Session exists");
}
~~~

No-arg `getSession()` creates a new session if none exists. Calling it inside a global filter creates sessions even for health checks, static assets, and bot traffic.

Preventive measures:

- Use `getSession(false)` when only reading existing sessions.
- Create sessions strictly in flows genuinely requiring state.
- Keep health checks and static assets stateless.
- Configure Spring Security `SessionCreationPolicy` to match API types.
- Rate-limit endpoints capable of creating anonymous sessions.
- Avoid creating sessions pre-authentication unless required.
- Audit views, CSRF, and OAuth/OIDC flows for session requirements.
- Measure creation rates by endpoint and authentication state.

`SessionCreationPolicy.STATELESS` governs how Spring Security uses `HttpSession` for `SecurityContext`; it does not stop application code from calling `request.getSession()` directly. Audit filters, interceptors, controllers, and third-party libraries alike.

## 20. Distinguishing Creation, ID Rotation, and Login

Do not conflate session creation with session ID rotation. Upon authentication, Spring Security may rotate IDs to mitigate session fixation. That lifecycle event differs from creating a brand-new session.

On dashboards, separate:

- Session created.
- Session ID changed/rotated.
- Session authenticated.
- Session deleted.
- Session expired.
- Login success/failure.

Counting only `Set-Cookie` headers or ID changes can trigger false alarms about session creation. Conversely, ignoring rotation can hide anomalous authentication behavior.

Depending on repository and integration, exact event classes and emission behavior vary. Check your running version's event classes and emission behavior before relying on them.

## 21. Lifecycle Event Listeners

Spring Session exposes events such as `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent`. Applications can listen to update metrics or clean up secondary resources:

~~~java
@Component
public class SessionLifecycleMetrics {

    private final MeterRegistry registry;

    public SessionLifecycleMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    @EventListener
    public void onCreated(SessionCreatedEvent event) {
        registry.counter(
                "app.session.lifecycle",
                "event", "created"
        ).increment();
    }

    @EventListener
    public void onDeleted(SessionDeletedEvent event) {
        registry.counter(
                "app.session.lifecycle",
                "event", "deleted"
        ).increment();
    }

    @EventListener
    public void onExpired(SessionExpiredEvent event) {
        registry.counter(
                "app.session.lifecycle",
                "event", "expired"
        ).increment();
    }
}
~~~

This is an illustrative example; verify package names and event support for your Spring Session version and repository. With Redis, expiration events depend on keyspace notifications and listener configuration. Other repositories may differ in event support.

Listeners should only increment metrics or emit lightweight signals. Never log raw session IDs. If external data cleanup is needed, use idempotent handlers and persist work items durably when dropped events are unacceptable.

## 22. Alerting on Abnormal Session Creation

Rules to consider:

- Creation rate multiplying above baseline for 5–10 minutes.
- Session-created-to-request ratio spiking on stateless endpoints.
- Anonymous sessions surging while login successes stay flat.
- Rapid create-then-expire/delete churn spiking abnormally.
- Cookie return ratio dropping: cookies issued yet absent on follow-up requests.
- Estimated active sessions climbing faster than traffic and user counts.
- One node minting markedly more sessions than peer nodes.
- Namespace or cookie config changes coinciding with spike onset.

Alerts must point toward investigable causes. For example, a creation spike on `/health` suggests health checks minting sessions; a spike on login endpoints points toward bots or auth flow issues. Never auto-block all users simply because creation rates rise.

## 23. Runbook for Session Save Failures

When alerted on save failures:

1. Determine scope: single node, single AZ, or entire cluster.
2. Check error rate, p95/p99 latency, and start timestamp.
3. Classify exceptions: connection, timeout, capacity, ACL, serialization, schema, or deadlock.
4. Inspect Redis health/memory/eviction or JDBC pool/locks/schema.
5. Compare namespace, endpoint, and secret configurations across nodes.
6. Check recent deployments and session attribute class changes.
7. Verify login/session persistence using a test account and isolated cookie jar.
8. Restore store/pool health or roll back config changes if needed.
9. Never wipe all sessions to mask save failures.
10. Post-recovery, confirm subsequent requests reload sessions and error rates return to baseline.

If failures occur on a single node, drain that node per operational procedure and diff its config. If all nodes fail together, inspect shared dependencies first.

## 24. Runbook for Cleanup Backlogs

When cleanup backlogs climb:

1. Check the most recent successful cleanup timestamp.
2. Determine whether the backlog sits in JDBC expired rows or Redis event/listener processing.
3. Check whether jobs run redundantly across multiple nodes.
4. Inspect query durations, lock waits, pool saturation, and deleted row counts.
5. Inspect expiry indexes and query execution plans.
6. For Redis, check TTLs, `expired_keys`, notifications, and listener health.
7. Adjust batch sizes/intervals after measuring load.
8. Never delete unexpired rows or keys.
9. Run reconciliation and confirm backlog shrinks.
10. Document root cause, changes, and recovery timestamp.

Never run `FLUSHDB`/`FLUSHALL` to clear a session backlog. Those commands destroy valid sessions and unrelated workloads sharing Redis.

## 25. Runbook for Abnormal Creation Rates

When new session counts surge suddenly:

1. Check creation rate by node and endpoint.
2. Separate anonymous sessions from authenticated sessions.
3. Check whether issued cookies return on follow-up requests.
4. Audit filters/interceptors calling `getSession()`.
5. Inspect health checks, static assets, CSRF, and OAuth flows.
6. Inspect bot traffic, retry loops, and rate-limit logs.
7. Compare cookie name/domain/path/`Secure`/`SameSite` across nodes.
8. Compare Redis namespaces or JDBC datasources/schemas.
9. Check deployments/serializer changes near spike start.
10. Eliminate unnecessary session creation and confirm rates return to baseline.

If cookies fail to return, every request can mint a new session. That swells the store rapidly and traps users in continuous unauthenticated loops.

## 26. Testing Alerts and Recovery

Maintain integration/operational tests for each category:

**Save failure**

- Redis unavailable or timing out.
- Redis `noeviction` near memory exhaustion in a test environment.
- JDBC pool exhaustion.
- SQL lock timeouts/deadlocks.
- Serialization failures.
- Confirm metrics, logs, and alerts fire.
- Confirm errors are not swallowed and responses reflect true state.

**Cleanup backlog**

- Seed expired sessions in a test environment.
- Pause cleanup or listeners temporarily.
- Observe backlog metrics rising.
- Restore jobs/listeners.
- Confirm cleanup resumes without deleting valid sessions.
- Confirm repeated runs cause no errors.

**Abnormal creation**

- Send cookie-less requests to an endpoint calling `getSession()`.
- Contrast with an endpoint using `getSession(false)`.
- Send repeated health check requests and verify zero sessions created.
- Simulate mismatched cookie domain/path.
- Verify creation-rate alerts and endpoint attribution.

Never use production sessions or real credentials in fault tests. Run chaos/failure injection in isolated, blast-radius-limited environments.

## 27. Recommended Operational Dashboard

A dashboard can be organized into four rows:

| Area | Charts/metrics |
|---|---|
| Save/load health | Operation rate, error ratio, p95/p99 latency, timeouts |
| Lifecycle | Created, ID changed, authenticated, deleted, expired |
| Cleanup | Last success, duration, expired row estimate, listener queue/lag |
| Capacity | Redis memory/eviction, JDBC pool/table size, payload size, active session estimate |

Restrict filters to environment, application, node, store type, and operation. Never add session IDs as dashboard filters. Annotate dashboards with deployments, config changes, Redis failovers, database maintenance, and cleanup schedule changes.

## 28. Pre-Production Alerting Checklist

- [ ] Separate metrics exist for load, save, delete, and lifecycle events.
- [ ] Error ratios and p95/p99 latencies exist for the repository.
- [ ] Exceptions are classified without logging session credentials.
- [ ] Alerts incorporate evaluation windows, baselines, and minimum traffic gates.
- [ ] Single-node errors are distinguishable from cluster-wide store errors.
- [ ] Monitoring covers Redis memory, eviction, TTL, and connections.
- [ ] Monitoring covers JDBC pools, locks, query latency, and expired rows.
- [ ] Metrics track last successful cleanup and estimated backlog.
- [ ] Event listeners monitor queues, errors, and processing latency.
- [ ] Redis expiration events are never treated as an exactly-once source.
- [ ] Creation rates break down by endpoint and anonymous vs. authenticated.
- [ ] Health checks and stateless endpoints do not accidentally mint sessions.
- [ ] Cookie return ratio is tracked during creation spikes.
- [ ] Runbooks exist for save failures, cleanup backlogs, and creation spikes.
- [ ] Failure-injection tests run in isolated environments.
- [ ] `FLUSHDB`/`FLUSHALL` are never used as cleanup tools.
- [ ] Raw session IDs, cookies, and session attributes are never logged.

## Conclusion

Spring Session operations require monitoring save failures, cleanup backlogs, and session creation rates separately. Track operation rates, error ratios, and latencies while classifying exceptions to catch Redis/JDBC connection, capacity, serialization, or schema failures. For cleanup, distinguish physical TTLs, expired JDBC rows, and event-listener backlogs; track last successful runs, durations, deletion counts, and reconciliation. For session creation, slice by endpoint, node, and authentication state; inspect `getSession()`, cookie return ratios, bot traffic, and configuration drift. Lifecycle events are valuable for metrics and secondary cleanup but must not be treated as an exactly-once source. Pairing a clear dashboard with runbooks and failure-injection tests surfaces incidents early without accidentally deleting valid sessions.

## References

- Spring Session Reference: https://docs.spring.io/spring-session/reference/
- Spring Session Redis Configuration: https://docs.spring.io/spring-session/reference/configuration/redis.html
- Spring Session JDBC Configuration: https://docs.spring.io/spring-session/reference/configuration/jdbc.html
- Spring Session API and Events: https://docs.spring.io/spring-session/reference/api.html
- Spring Boot Actuator Metrics: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- Micrometer Documentation: https://docs.micrometer.io/micrometer/reference/
- Redis Keyspace Notifications: https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/
