# Active Sessions, Session Creation, and Expiration Rate

When operating Spring Session across multiple instances, the number of sessions and their rate of change are important signals for assessing load, Redis/JDBC capacity, timeout effectiveness, and login experience. However, three metrics are frequently confused: the number of still-valid sessions, the number of sessions created within a time window, and the number of sessions that expired within that window. They measure different aspects and must be collected appropriately.

A session still having a record in Redis or a JDBC table does not necessarily mean it is still valid. The session may have exceeded its max inactive interval while the physical record is still waiting for cleanup. Conversely, a single user can have multiple sessions across multiple browsers or devices. Therefore, the number of active sessions is not synonymous with the number of online users.

Spring Session provides repositories and lifecycle events to integrate with monitoring systems. To obtain reliable numbers, combine event counters, periodic measurements from the data store, repository operation metrics, and an understanding of how each backend handles TTL/cleanup. Avoid using a local counter on one node as a cluster-wide figure.

## 1. Clearly define each metric

Before building a dashboard, agree on definitions:

| Metric | Meaning | Metric type |
|---|---|---|
| Active sessions | Number of non-expired sessions at measurement time | Gauge |
| Sessions created | Number of new sessions created in a time window | Counter |
| Creation rate | Rate of session creation, e.g., sessions/second or sessions/minute | Rate from counter |
| Sessions expired | Number of sessions transitioning to expired state in a time window | Counter |
| Expiration rate | Rate of session expiration | Rate from counter |
| Sessions deleted | Number of sessions proactively deleted, e.g., logout or revocation | Counter |
| Expired record backlog | Number of expired records still physically present in storage | Gauge |
| Unique active principals | Number of distinct principals with at least one valid session | Gauge or periodic measurement |

These metrics do not replace one another. Active sessions reflect the current state size; creation/expiration rates show the rate of churn; expired backlog indicates pending cleanup work.

## 2. Active sessions are not online users

A session is considered valid at time t if the repository can still restore it and its expiration timestamp has not been reached. Under the inactivity timeout model, the expiration timestamp is typically computed from the last access time plus the max inactive interval.

For example:

- One user logs in on a laptop and a phone: this can create two sessions.
- One browser has multiple tabs: tabs typically share the same cookie/session rather than creating multiple sessions.
- A user closes the browser without logging out: the session can remain valid until timeout.
- A user logs out: the session is invalidated/deleted even if the timeout has not elapsed.
- A session is logically expired, but the JDBC record has not been cleaned up yet: the row remains in the table, yet it is no longer a valid session.

Therefore, dashboards should be labeled accurately as Active sessions rather than Online users. If the product needs an online user count, define "online" separately—such as a principal with activity in the last N minutes and at least one valid session. That is a business metric, not an automatic property of Spring Session.

## 3. Logical expiration vs. physical deletion

Spring Session separates when a session is no longer accepted from when its data is reclaimed from storage:

1. A session has a last access time and a max inactive interval.
2. When inactivity exceeds the limit, the session expires logically.
3. When a request looks up a session by ID, the repository must check expiration and must not return an expired session.
4. Physical data may be deleted immediately on the access path, by backend TTL, or by a periodic cleanup job, depending on the implementation.

For JDBC, the SPRING_SESSION table has an EXPIRY_TIME column. Expired records may remain until the cleanup job runs. For Redis, key TTLs and index/expiration structures depend on the implementation; keyspace notifications can also arrive after the logical expiration timestamp.

Consequently:

- Active sessions must be based on valid state, not just counting every row or every key.
- Expired record backlog measures data that has expired but has not yet been cleaned up.
- Expiration rate measures sessions expiring over time, not the number of rows deleted in a single cleanup run.

## 4. Relationship between creation, expiration, and deletion

Active session volume changes through several flows:

- new sessions created and saved;
- sessions expiring due to timeout;
- users proactively logging out;
- administrators revoking sessions;
- sessions removed by security policy or operational actions;
- data lost due to outages or storage operations.

An approximate balance model:

~~~text
Active(t2) = Active(t1)
          + Created(t1..t2)
          - Expired(t1..t2)
          - Deleted(t1..t2)
          - OtherRevoked(t1..t2)
~~~

This is an explanatory model, not an equality that always holds strictly between raw metrics. Events may be dropped or duplicated, a session may be created without being saved successfully, or an active measurement may be taken while requests are mutating data. Use periodic measurements from the repository/backend to reconcile and detect drift.

Do not add Sessions created to active sessions and keep them forever. Sessions can expire or be deleted; active sessions is a current gauge, whereas created/expired/deleted are cumulative counters.

## 5. Spring Session lifecycle events

Spring Session provides lifecycle events such as:

- SessionCreatedEvent: a session is created.
- SessionDeletedEvent: a session is explicitly deleted.
- SessionExpiredEvent: a session expires.

Events are emitted according to specific repository behavior and implementation. Redis and JDBC detect and handle expiration differently; verify the Spring Session version and backend in use before treating an event as a complete statistical source.

You can listen for events in a Spring application:

~~~java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.session.events.SessionCreatedEvent;
import org.springframework.session.events.SessionDeletedEvent;
import org.springframework.session.events.SessionExpiredEvent;

@Component
class SessionLifecycleListener {

    @EventListener
    void onCreated(SessionCreatedEvent event) {
        // Record a session creation signal.
    }

    @EventListener
    void onDeleted(SessionDeletedEvent event) {
        // Record an explicit deletion signal.
    }

    @EventListener
    void onExpired(SessionExpiredEvent event) {
        // Record an expiration signal.
    }
}
~~~

The listener should only update a metric or emit a compact event to the monitoring system. Do not log session IDs, cookies, sensitive principals, or full session attributes. If you need to classify by application type, use low-cardinality tags such as backend=redis/jdbc or application=web.

Do not assume events are durable messages delivered exactly once. Events may rely on keyspace notifications, pub/sub, or repository-internal mechanisms. A node can miss events while down; multiple nodes may receive the same backend notification depending on the delivery mechanism. Event counters must therefore be reconciled against storage measurements and should not be the sole source for audit figures.

## 6. Counting active sessions with periodic measurements

A reliable approach is taking periodic snapshots from storage via an appropriate query or API. Do not run a full count on every request or on every Prometheus scrape; doing so can put significant load on Redis/JDBC.

Implementation pattern:

1. A scheduled task runs periodically, e.g., every 30 or 60 seconds.
2. The task counts valid sessions according to the backend.
3. Store the result in an AtomicLong or a gauge state holder.
4. Prometheus/Micrometer reads the sampled gauge without scanning storage itself.
5. Record the last snapshot timestamp to detect stale data.

For multi-instance clusters, elect a single reconciliation process or use coordination/leader election. If every node scans the entire shared store and publishes the same total, dashboards may double-count the gauges. If each node measures only its own slice of data, tag and aggregate with the right scope.

## 7. Counting active sessions in Spring Session JDBC

The default JDBC schema has an EXPIRY_TIME column storing the expiration timestamp as epoch milliseconds. At measurement time, a session is valid by this timestamp when EXPIRY_TIME is greater than the current time.

Query to count non-expired sessions:

~~~sql
SELECT COUNT(*)
FROM SPRING_SESSION
WHERE EXPIRY_TIME > ?;
~~~

Pass the epoch milliseconds at snapshot time as the parameter. If the schema resides in a different schema/database or uses a custom table name, update the table name accordingly. Do not run this statement against a table with a different structure without verifying column units and semantics.

Example using JdbcTemplate:

~~~java
long countActiveSessions(JdbcTemplate jdbc, Clock clock) {
    Long count = jdbc.queryForObject(
            """
            SELECT COUNT(*)
            FROM SPRING_SESSION
            WHERE EXPIRY_TIME > ?
            """,
            Long.class,
            clock.millis());
    return count == null ? 0L : count;
}
~~~

An injected Clock helps tests control time and avoids scattering System.currentTimeMillis() across code. In production, clocks across application nodes should be synchronized. The count query is a point-in-time snapshot; sessions may be created, extended, or deleted immediately afterward.

The default schema creates an index on EXPIRY_TIME to support expiration/cleanup queries. For large tables, inspect the execution plan and optimizer statistics. Even with an index, COUNT(*) still has to process matching entries; do not run it too frequently if the session count is very large.

## 8. Counting expired record backlog in JDBC

Number of records that have expired but still remain in the table:

~~~sql
SELECT COUNT(*)
FROM SPRING_SESSION
WHERE EXPIRY_TIME <= ?;
~~~

This is the physical backlog, not the number of active sessions. If the cleanup job runs regularly, the backlog typically rises between runs and drops after cleanup. If the backlog grows continuously, check the cleanup schedule, SQL errors, DELETE permissions, indexes, and database load.

The SPRING_SESSION_ATTRIBUTES table holds session-related data. With the standard schema, cascading foreign keys delete attributes when the session row is deleted. If a custom schema omits cascade, orphan data must be measured and cleaned separately. Do not add attribute row counts to the session count.

The backlog query also needs a reasonable cadence. In large systems, you can sample it less frequently than the active gauge, or track rows deleted per cleanup run and table/index sizes instead of continually counting everything.

## 9. Counting active sessions and unique principals

A user can have multiple sessions. If you need the number of principals with at least one non-expired session, JDBC can use the principal index if the schema and repository actually populate PRINCIPAL_NAME:

~~~sql
SELECT COUNT(DISTINCT PRINCIPAL_NAME)
FROM SPRING_SESSION
WHERE EXPIRY_TIME > ?
  AND PRINCIPAL_NAME IS NOT NULL;
~~~

This query measures distinct principals, not sessions. It is only trustworthy when principal names are stored consistently for the relevant sessions. If the application does not use an indexed repository or does not write the principal index, the result can undercount reality.

For the Redis indexed repository, lookup by principal depends on populated indexes and repository configuration. Do not scan indexes per principal on every request. If the product needs an online user count, define the activity window and identity semantics before building the metric.

Do not use principal ID as a metric tag because cardinality is very high and it may constitute personal data. If tenant-level breakdown is needed, only use controlled tenant classes/segments with bounded cardinality and appropriate data policies.

## 10. Counting sessions in Redis

A Redis repository may store multiple key types for sessions, expiration, principal indexes, and metadata. Therefore, DBSIZE of a Redis database is not the session count; it counts every key in the logical database.

Do not run the KEYS command with a broad pattern in production to count sessions. KEYS can block Redis while scanning a large keyspace. SCAN is a less blocking choice for a periodic inventory, though it still consumes resources and does not produce a strictly consistent snapshot while keys are changing continuously.

If scanning is needed for reconciliation:

- restrict the pattern to the application's session namespace;
- count only primary session keys according to the exact repository/version structure;
- do not count expiration/index keys as if they were independent sessions;
- use a cursor and an appropriate batch size;
- run at low frequency and measure scan duration;
- accept approximate results while keys are changing;
- do not use scan as a per-scrape measurement.

Do not hard-code internal key structures if an official API/metric or managed adapter is available. Key structures can change across Spring Session versions. If you must rely on key patterns, pin the version, write integration tests verifying the pattern, and re-check on upgrades.

## 11. Redis TTL and expiration notifications

Redis can delete keys automatically when their TTL expires. The time a key is physically deleted does not necessarily coincide exactly with when logical timeout is computed. Redis handles expiration via active and passive mechanisms; notifications may be emitted when a key actually expires.

Spring Session Redis can use keyspace notifications to detect expired session keys and emit events/clean up related indexes. Redis configuration must enable the right notification types per your version's documentation. A common configuration for expired keyevents and generic events is:

~~~text
notify-keyspace-events Egx
~~~

Exact flag meanings and requirements must be checked against your Spring Session/Redis version. Do not apply this setting blindly on a shared Redis instance; changing notify-keyspace-events can affect other applications.

Redis keyspace notifications use pub/sub, not a durable queue. A disconnected subscriber can miss notifications. Therefore:

- Expiration events are useful for updating metrics and cleaning indexes.
- Do not treat events as sole proof that every expired session was recorded.
- Reconcile with periodic key/repository measurements.
- Test notifications in a Redis container configured to match production.
- Monitor subscribers and connection health to Redis.

## 12. Session creation rate

Creation rate is typically measured as the number of new sessions in a time window:

- new sessions created per second;
- new sessions created per minute;
- new sessions created by application or backend;
- ratio of session creations to requests or logins, if clearly defined.

Spring Session provides SessionCreatedEvent. You can increment a Micrometer Counter when receiving the event:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.context.event.EventListener;
import org.springframework.session.events.SessionCreatedEvent;
import org.springframework.stereotype.Component;

@Component
class SessionCreationMetrics {

    private final Counter created;

    SessionCreationMetrics(MeterRegistry registry) {
        this.created = Counter.builder("app.session.created")
                .description("Number of session creation events")
                .register(registry);
    }

    @EventListener
    void onCreated(SessionCreatedEvent event) {
        created.increment();
    }
}
~~~

This is an event counter inside a single application process. If the backend/event mechanism broadcasts the same event to multiple nodes, summing local counters may double-count. Verify event delivery semantics and choose a controlled aggregation point.

Additionally, a session creation event does not necessarily guarantee that a session was durably saved in every implementation. If you need to measure persisted sessions, instrument successful save operations or reconcile via storage snapshots. Name the metric after what is actually counted—for example, session creation events rather than successful persisted sessions unless that relationship is proven.

## 13. Expiration rate and deletion rate

Expiration rate is the number of sessions expiring in a time window. Delete rate is the number of sessions removed from the repository, which can include logouts, revocations, cleanup, or other operations depending on the implementation. These two metrics are not necessarily equal.

You can use SessionExpiredEvent to increment an expiration counter and SessionDeletedEvent to increment a deletion counter. However, you must understand backend semantics:

- A JDBC cleanup job may delete many expired records in a single statement; do not assume every deleted row emits an application event.
- Redis expiration notifications may fire when keys physically expire, not to the exact millisecond of logical timeout.
- Events can be lost when subscribers are inactive.
- Multiple nodes may receive the same backend notification; do not blindly sum counters across all nodes.

If you need an exact cleanup row count, instrument the job or record the number of rows deleted by the cleanup statement. If you need logical session expirations, use event/repository logic plus reconciliation. Document metric definitions clearly so dashboards do not conflate the two meanings.

## 14. Using Micrometer for counters and gauges

Micrometer provides Counter for event counts and Gauge for current values. Example of creating an active sessions metric backed by an AtomicLong updated by scheduled reconciliation:

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
class ActiveSessionGauge {

    private final AtomicLong active = new AtomicLong();

    ActiveSessionGauge(MeterRegistry registry) {
        Gauge.builder("app.session.active", active, AtomicLong::get)
                .description("Last reconciled number of active sessions")
                .register(registry);
    }

    @Scheduled(fixedDelay = 60000)
    void reconcile() {
        // Count from the repository/backend using the chosen strategy.
        // Only update active after the measurement succeeds.
    }
}
~~~

Enable scheduling with @EnableScheduling in the appropriate configuration. In the example, the query logic is separated from the metric so you can plug in JDBC, Redis, or a dedicated reconciliation service.

Do not reset active to 0 when the backend query fails. A value of 0 misleads operators into thinking all users logged out. Retain the last snapshot and emit separate metrics for snapshot timestamp, measurement status, or reconciliation errors. Dashboards should display snapshot age so operators know when data is stale.

## 15. Metric names and Prometheus

Use stable metric names and clear definitions:

| Logical metric | Type | Example meaning |
|---|---|---|
| app.session.active | Gauge | Number of valid sessions at the latest snapshot |
| app.session.created | Counter | Total observed session creation events |
| app.session.expired | Counter | Total observed expiration events |
| app.session.deleted | Counter | Total observed deletion events |
| app.session.expired.backlog | Gauge | Number of expired records remaining in storage |
| app.session.reconcile.duration | Timer | Duration to capture a snapshot |
| app.session.reconcile.errors | Counter | Number of failed snapshot attempts |

Prometheus typically translates metric names/tags according to exporter conventions. For counters, use rate or increase over a time window instead of reading the cumulative value directly:

~~~promql
sum(rate(app_session_created_total[5m]))
~~~

Expiration rate:

~~~promql
sum(rate(app_session_expired_total[5m]))
~~~

Active sessions gauge:

~~~promql
sum(app_session_active)
~~~

These expressions are only accurate when metrics are normalized so each session/event is counted once within the aggregation scope. If every node publishes the same cluster-wide snapshot, do not use sum; pick an authoritative source or use max/leader metrics according to your architecture.

## 16. Cardinality and privacy

Do not add the following values as metric tags:

- session ID;
- cookie value;
- username/email;
- principal ID;
- full IP address if it creates high series counts or privacy risk;
- URLs containing resource IDs or query strings.

These tags create high cardinality, inflate memory/time series, and can leak personal information or bearer credentials. Only use tags with bounded value sets such as backend, application, environment, region, or operation outcome.

If tenant-level analysis is needed, use controlled tenant groups or a dedicated analytics pipeline with proper data governance; do not put millions of customer tenant IDs into metrics by default.

## 17. Per-instance vs. cluster-wide measurement

There are two metric scopes:

**Per-instance**

- number of requests/session operations handled by that node;
- number of events observed by that node;
- node's Redis/JDBC connection status;
- local errors and latencies.

**Cluster-wide**

- total active sessions in the shared store;
- total sessions created/expired by unique events;
- store-wide expired backlog;
- total backend capacity and load.

Do not sum cluster-wide gauges that are duplicated per node. Do not assume event counters are unique if the backend broadcasts pub/sub notifications to all nodes. Name and tag scopes explicitly, e.g., scope=instance or scope=cluster.

For cluster-wide active sessions, you can run a leader reconciler, a separate scheduled job, or a dedicated metric exporter. If using leader election, monitor the leader and handle leadership handoff; snapshots must carry a timestamp to detect when no node is updating them.

## 18. Interpreting creation/expiration rates

Some common scenarios:

| Observation | Possible interpretation | What to check |
|---|---|---|
| Created spikes suddenly | Login burst, session regeneration, bots, or clients creating sessions on public endpoints | Login rate, anonymous requests, session cookies, and traffic anomalies |
| Active rises quickly, expiration is low | Growing user base or long timeouts | Backlog, max inactive interval, session creation paths |
| Created is steady, active drops sharply | Rising logouts/revocations, shortened timeouts, or backend data loss | Delete events, expirations, Redis/JDBC errors |
| Expired rate surges periodically by hour | Earlier traffic created many sessions with similar timeouts | Login peaks, timeout distribution, and cleanup jobs |
| Expired backlog grows steadily | Cleanup is not running or deletions cannot keep up | JDBC cleanup logs, Redis TTL, permissions, and indexes |
| Created is high but active does not grow | Short-lived sessions, bots, immediate deletion, or double-counted events | Session-creating endpoints, logout/delete, event semantics |
| Active gauge stays flat for a long time | Reconciliation task failing or metric exporter not updating | Snapshot timestamp, scheduler, and backend connectivity |
| Every node reports the same active total | Cluster gauge duplicated per instance | Metric publishing/aggregation setup |

Do not conclude user growth or decline from a single metric. Cross-reference login successes, request rate, authentication failures, backend latency, and event/delete counts.

## 19. Storage capacity and session size

Session count is only part of storage cost. Two systems with the same 100,000 sessions can use very different capacity if attribute counts and payload sizes differ.

Also monitor:

- Redis memory/keyspace size;
- SPRING_SESSION and SPRING_SESSION_ATTRIBUTES table sizes;
- average attribute count and payload percentiles if safely measurable;
- session read/write rates;
- Redis evictions, memory fragmentation, and replication lag;
- JDBC index sizes, transaction logs/WAL, lock waits, and cleanup duration.

Do not write full session payloads into metrics or logs just to measure size. You can measure serialized byte length before saving in a decorator if the overhead is acceptable, or use backend statistics appropriately.

## 20. Snapshot frequency

More frequent snapshots yield fresher gauges at higher query cost. Pick the interval based on scale and operational needs:

| Example interval | Use when | Notes |
|---|---|---|
| 10–15 seconds | Medium scale, fast change detection needed | Only use if the query is cheap and the backend can handle it |
| 30–60 seconds | Standard operational dashboards | Usually a sensible starting point |
| 5 minutes | Very large stores or less time-sensitive metrics | Must display snapshot age and alert when stale |

Do not run a full-table COUNT(*) every second just because Prometheus scrapes every 15 seconds. Metric scrapes should read the already-sampled gauge value; scheduler reconciliation has its own cadence.

## 21. Clocks and time consistency

Spring Session relies on access timestamps and max inactive intervals. If application nodes have clock skew, they may compute expiration times differently. When querying JDBC with epoch milliseconds, use a synchronized Clock and consistent units.

Redis TTLs are managed by the backend, yet repository logic still needs to be understood in terms of expiration timestamps. Do not compare display timezones or local time strings against epoch milliseconds.

In tests, you can inject a fixed or controllable Clock to test timeouts. With real Redis/JDBC integration tests, verify both expiration logic and when the backend reclaims data, as the two do not necessarily happen simultaneously.

## 22. Testing the metrics

| Test case | Action | Expected verification |
|---|---|---|
| Create session | Create a new session and save | Created counter increments according to semantics |
| Restore session | Send a follow-up request with cookie | Active count does not add another session |
| Multiple devices | Create two sessions for the same principal | Active sessions increase by two; unique principals increase by one |
| Logout | Invalidate a session | Deleted metric increments per defined event/operation; active decreases after reconciliation |
| Logical expiration | Wait past max inactive interval | Repository does not return the expired session |
| JDBC cleanup | Run cleanup after expiration | Expired backlog drops; cleanup count is not treated as expiry rate |
| Redis TTL | Wait for key expiration and observe notification | Events work per config; reconcile via snapshot |
| Event subscriber offline | Disconnect listener then trigger expiration | Observe that events can be lost; reconciliation still finds true state |
| Multi-instance | Create on A, read on B, logout on B | Cluster-wide gauge is not double-counted |
| Backend outage | Make Redis/JDBC unavailable | Snapshot failure is recorded; gauge is not falsely reset to 0 |
| Namespace isolation | Run two suites on the same backend | Each suite counts only data in its own namespace |
| Clock skew | Use differing test clocks | Verify impact on expiration and snapshots |

Counter tests must distinguish emitted events from actually persisted sessions. Gauge tests must verify storage measurement, not merely that an AtomicLong was updated. For Redis, enable keyspace notifications in the container if testing expiration events; for JDBC, verify EXPIRY_TIME and the cleanup job against the real schema.

## 23. Operational alerts

Useful alerts include:

- Active sessions exceed tested capacity thresholds.
- Creation rate spikes sharply above baseline.
- Expiration rate or delete rate changes abnormally.
- Expired backlog exceeds threshold or grows continuously over multiple cycles.
- Active sessions snapshot is too old.
- Reconciliation task fails consecutively.
- Redis memory/evictions or JDBC table/index growth exceed projections.
- Event subscriber disconnected or Redis notifications misconfigured.

Thresholds should reflect baselines, peak hours, and backend limits. A start-of-workday login wave can legitimately raise creation rate; alerts should combine error rates, active counts, and storage resources.

## 24. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Counting all JDBC rows | Includes already-expired records | Filter EXPIRY_TIME against measurement time |
| Using Redis DBSIZE | Counts index, expiration, and other-app keys | Use metric/repository-specific counts or controlled namespace scan |
| Using KEYS to count in production | Can block Redis | Use periodic SCAN or instrumentation |
| Treating active sessions as online users | Counts multiple sessions for the same user | Define unique principal/online separately |
| Relying solely on expiration events | Misses events when subscriber disconnects | Reconcile with backend |
| Summing events across all nodes | Double-counts pub/sub notifications | Define scope and deduplicate/centralize |
| Resetting gauge to 0 on query failure | Dashboard shows all sessions vanished | Keep last snapshot and emit error/staleness metrics |
| Counting every request as a new session | Inflates creation rate | Count actual session creation events |
| Treating cleanup rows as expiration rate | Mixes expiration time with physical deletion time | Separate the two metrics |
| Using session ID as a metric tag | High cardinality and credential exposure | Use low-cardinality tags |

## 25. Dashboard implementation workflow

1. Agree on definitions for active, created, expired, deleted, and backlog.
2. Choose the measurement source for each metric: repository events, storage snapshots, cleanup results, or backend metrics.
3. Determine per-instance vs. cluster-wide scope.
4. Implement counters for lifecycle events and gauges for snapshots.
5. For JDBC, measure via EXPIRY_TIME and inspect indexes/query plans.
6. For Redis, avoid DBSIZE/KEYS; understand key namespaces, TTL, and notifications.
7. Add timestamp/age to every reconciliation run.
8. Reconcile the created-expired-deleted balance against active snapshots to detect drift.
9. Test multi-node, subscriber outage, backend outage, and cleanup scenarios.
10. Configure alerts based on measured baselines and capacity.

A basic dashboard should include:

- Current active sessions and snapshot timestamp.
- Session creation rate over 1m/5m.
- Session expiration rate over 1m/5m.
- Session deletion/logout rate.
- Expired record backlog.
- Repository operation latency/error rate.
- Redis memory or JDBC table/index size.

## 26. Implementation principles

- Define active sessions by logical expiration, not raw physical record counts.
- Distinguish sessions, principals, and online users.
- Use gauges for active counts, counters for lifecycle events, and rates for throughput.
- Combine events with storage reconciliation because events can be dropped, duplicated, or delayed.
- For JDBC, use EXPIRY_TIME and calculate in epoch milliseconds.
- For Redis, never use DBSIZE or KEYS for production session counts.
- Measure expired backlog separately from expiration rate and cleanup delete counts.
- Measure cluster-wide totals from one authoritative source or aggregate with proper scope.
- Never run heavy count queries on every request or every scrape.
- Never use session IDs, cookies, or principal IDs as metric tags.
- When a snapshot fails, retain the last value and report staleness/measurement errors.
- Test session creation, access, logout, expiration, multi-node, and backend outages.

Active session counts show the current state scale; session creation and expiration rates show how fast the system is changing. To keep these numbers meaningful, separate logical expiration from physical cleanup, separate sessions from unique users, and combine events with storage snapshots. Spring Session provides the lifecycle integration points, while Micrometer/Prometheus handle recording and aggregation. An isolated, reconciled periodic measurement keeps dashboards accurate across the cluster without adding unnecessary load to Redis or JDBC.

## References

- Spring Session – Core API and session events: https://docs.spring.io/spring-session/reference/
- Spring Session – JDBC configuration and expired session cleanup: https://docs.spring.io/spring-session/reference/configuration/jdbc.html
- Spring Session – Redis configuration and expiration: https://docs.spring.io/spring-session/reference/configuration/redis.html
- Micrometer – Counters, gauges and meters: https://docs.micrometer.io/micrometer/reference/concepts/meters.html
- Prometheus – Querying basics: https://prometheus.io/docs/prometheus/latest/querying/basics/
- Redis – Keyspace notifications: https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/
