# Customizing Cleanup Tasks and Coordinating Across Multiple Application Instances

Spring Session JDBC stores session metadata and attributes in the database. When a session remains inactive beyond its timeout, the session must be treated as expired even if its database row has not yet been physically deleted. A periodic cleanup task removes expired records to reclaim space and reduce stale data in the tables. When an application runs multiple instances sharing a single database, you need to configure an appropriate cleanup schedule, avoid unnecessary load, and ensure nodes do not corrupt active session data.

`JdbcIndexedSessionRepository` includes a mechanism for cleaning up expired sessions; Spring Session JDBC integrates a cleanup schedule and allows adjusting the cron expression. In a multi-instance environment, each instance may start its own schedule. Therefore, you need to understand the impact of multiple nodes running the same cleanup statement, when all nodes can run together, and when to coordinate a single task using a dedicated scheduler or distributed lock.

## 1. Session Expiration and Physical Deletion Are Two Separate Things

Session lifetime is typically determined by `maxInactiveInterval`, last access time, and the expiration timestamp stored in the session table. With the standard JDBC schema, the `EXPIRY_TIME` column represents the expiration timestamp so the repository can determine which sessions are no longer valid.

Distinguish between:

- **Logical expiration:** the session has exceeded its inactivity timeout. A new request carrying that session ID must not be treated as a valid session.
- **Physical cleanup:** the expired session row and related attribute rows are deleted from the database.

A session can be logically expired while its row still remains in the database until the next cleanup run. This does not mean the user remains logged in. The repository must enforce expiration rules when looking up sessions; the cleanup task mainly reclaims expired data.

Example: the timeout is 30 minutes, and the user sends no requests after 10:00. The session may expire at 10:30. If cleanup runs every 5 minutes and the previous run occurred at 10:28, the row may remain until the next run after 10:30. In the meantime, new requests must still be handled according to the expired state.

Do not shorten authentication lifetimes just to shrink table size, and do not extend timeouts because cleanup runs slowly. Timeout is a session policy; cleanup cron is a data maintenance policy.

## 2. Data Structures Handled by Cleanup

With `JdbcIndexedSessionRepository`, the standard schema typically includes the `SPRING_SESSION` metadata table and the `SPRING_SESSION_ATTRIBUTES` attributes table. One row in the session table represents one session; multiple rows in the attributes table store the serialized attributes of that session.

| Component | Role in Cleanup |
| --- | --- |
| `EXPIRY_TIME` | Determines whether a session row is due for deletion |
| `PRIMARY_ID` | Internal key of the session row and link to attributes |
| `SPRING_SESSION_ATTRIBUTES` | Holds attribute data that must be cleaned up with the session |
| Index on `EXPIRY_TIME` | Helps the database locate expired rows without scanning the entire table in every case |
| Foreign key/cascade or related cleanup statement | Ensures attributes are not left behind when a session is deleted |

Table names and SQL details depend on `table-name`, schema configuration, and the Spring Session version. If you renamed the table, cleanup must use the exact repository and schema used by the application. Do not create a separate task that deletes only from the default `SPRING_SESSION` while the repository actually uses `APP_SESSION`.

The `EXPIRY_TIME` index is critical when the table grows large. Keep the index provided by the official schema script, or verify that migrations created an equivalent index. Before modifying indexes, inspect the execution plan on a production-like database; a missing or wrong index can force cleanup to scan many rows and cause heavy I/O load.

## 3. Configuring Cleanup Cron in Spring Boot

Spring Boot provides the `spring.session.jdbc.cleanup-cron` property to adjust Spring Session JDBC's cleanup schedule in versions supporting this property. Example running every 5 minutes:

```yaml
spring:
  session:
    jdbc:
      cleanup-cron: "0 */5 * * * *"
      table-name: APP_SESSION
      initialize-schema: never
```

Spring's cron expression has six fields, starting with seconds, then minutes, hours, day of month, month, and day of week. The expression `0 */5 * * * *` means running at second 0 of every minute divisible by 5. Do not confuse this syntax with standard five-field Unix cron.

If configuring via Java, `@EnableJdbcHttpSession` in supported versions has a `cleanupCron` attribute:

```java
@Configuration
@EnableJdbcHttpSession(
    tableName = "APP_SESSION",
    cleanupCron = "0 */5 * * * *"
)
class JdbcSessionConfiguration {
}
```

Choose one consistent configuration path. If Spring Boot already auto-configures the repository, avoid adding a second `@EnableJdbcHttpSession` configuration just to adjust cron without checking its effect on the existing repository and filter. Properties and annotations can vary across Spring Session/Boot versions; verify the configuration metadata for your exact project version.

The default cleanup schedule in common releases typically runs once every minute (`0 * * * * *`), though verify with your deployed version. If building a custom `@Scheduled` task, ensure scheduling is enabled and the scheduler is managed properly. Do not accidentally register a manual cleanup task overlapping with Spring Session's default task.

## 4. Choosing an Appropriate Cleanup Interval

Short intervals clean up expired rows sooner but increase database query frequency. Long intervals reduce execution count but leave expired data in place longer.

| Interval | Pros | Costs/Risks |
| --- | --- | --- |
| Every minute | Stale data is cleaned up relatively quickly | More executions, especially with multiple instances |
| Every 5 minutes | Balanced for many typical web applications | Expired rows may linger for a few extra minutes |
| Every 15–30 minutes | Reduces query frequency | Table may accumulate many expired rows between runs |
| Off-peak hours | Avoids busy database periods | Expired rows linger longer; ensure storage/operational limits are not violated |

No single interval fits every system. Consider new sessions per minute, session timeout, attribute size, database capacity, SLAs, and acceptable cleanup lag. If the table grows rapidly, do not simply crank frequency to extreme levels; inspect indexes, execution plans, rows deleted per run, and transaction impact.

A practical rule of thumb is setting cleanup frequently enough that expired data does not accumulate excessively, yet infrequently enough that the database handles normal session operations comfortably. Monitor actual runtimes before changing the cron.

## 5. Multiple Instances Running Cleanup Together

In a multi-instance deployment, each JVM may schedule cleanup at startup. If three instances share one `DataSource`, one table, and one cron expression, three tasks may run the same delete statement for expired rows simultaneously.

A conditional cleanup statement such as `EXPIRY_TIME` less than the current timestamp is generally idempotent at the data level: once one transaction deletes an expired row, subsequent runs no longer find that row to delete again. The database manages row locks and transactions so concurrent deletes do not turn one row into two deleted records. However, that does not mean duplicate runs are free.

When multiple nodes run cleanup together, issues can arise:

- Multiple identical queries running concurrently, increasing database CPU/I/O.
- Transactions contending over the same set of expired rows.
- Lock waits or deadlocks with other session operations, depending on database, isolation level, and data volume.
- Duplicate log entries and metrics for the same cleanup window.
- Load spikes after multiple instances start up or recover simultaneously.

For small systems, letting every instance run periodic cleanup can be acceptable if queries are lightweight, properly indexed, and the database handles the load. For large systems or high-volume session tables, consider a single cleanup task or limiting concurrency.

## 6. When Is a Single Cleanup Owner Needed?

If cleanup is a small, fast, idempotent query, having all nodes run it can be simple and safe enough. If the task is resource-intensive, long-running, or significantly impacts the database, a single scheduler owner helps eliminate duplicate queries.

Common coordination approaches:

| Approach | Description | When Suitable |
| --- | --- | --- |
| Dedicated single instance | Only one deployment runs the cleanup task | Can manage a separate worker role and monitor availability |
| Distributed lock | Nodes race for a shared lock; only the lock holder runs cleanup | Application needs automatic failover across nodes |
| Quartz with JDBC JobStore | Scheduler uses the database to coordinate triggers across nodes | System already operates Quartz or needs complex schedules |
| Database scheduler | Job runs inside the database or database management service | DBAs manage centrally and the database supports scheduling |

Do not use static variables, `synchronized`, local file locks, or in-memory booleans to elect a leader. Those mechanisms only coordinate within a single JVM or host and do not prevent other instances from running the same task.

If using a distributed lock such as ShedLock, store the lock in a shared store accessible by all instances, typically the same database or a suitable lock service. Set `lockAtMostFor` longer than the expected maximum cleanup duration so the lock does not expire while the task is still running; also monitor lease overruns because two nodes could run together if the lock expires too early. `lockAtLeastFor` can prevent overly tight repeated runs but is no substitute for a proper cron design.

Illustrative lock pattern for an application task:

```java
@Component
class SessionCleanupJob {

    private final SessionCleanupService cleanupService;

    SessionCleanupJob(SessionCleanupService cleanupService) {
        this.cleanupService = cleanupService;
    }

    @Scheduled(cron = "${app.session.cleanup-cron:0 */5 * * * *}")
    @SchedulerLock(
        name = "springSessionJdbcCleanup",
        lockAtMostFor = "PT3M",
        lockAtLeastFor = "PT10S"
    )
    public void run() {
        cleanupService.cleanExpiredSessions();
    }
}
```

This is a coordination template assuming the application integrates a scheduler lock library and `SessionCleanupService` invokes a public cleanup API supported by the version in use. Do not copy this snippet and call an unsupported internal method. If Spring Session's built-in scheduled cleanup is active, disable or adjust the default mechanism in the way documented for your version before adding a locked job, so two schedules do not run concurrently.

## 7. Transactions, Locking, and Batched Cleanup

Cleanup must delete the exact sessions that are expired at execution time. The repository and database are responsible for coordinating deletion of metadata and attributes per the schema. If the database defines a foreign key with `ON DELETE CASCADE`, deleting the parent row can clear related attributes; if the schema or repository uses separate statements, ensure both parts are cleared consistently.

Do not write custom SQL deleting session rows while ignoring the attributes table, foreign keys, or indexes. Nor should you delete sessions solely based on `LAST_ACCESS_TIME` when the repository uses `EXPIRY_TIME` and specific timeout rules. Using Spring Session's built-in cleanup is the default choice; only replace it with custom SQL after verifying schema, transactions, dialect, and exact version behavior.

With large tables, a single statement deleting millions of records can hold locks for a long time, generate heavy WAL/undo logs, and put pressure on replication or vacuum. If batched cleanup is needed, use a supported mechanism or design a custom job with per-batch row limits, short transactions, and pauses between batches. Do not assume the default repository already batches the way your application expects; measure actual execution time and row counts.

An index on `EXPIRY_TIME` helps queries filter expired rows efficiently. However, when most of the table has expired, an index does not guarantee the delete operation stays cheap. Monitor execution plans, lock waits, and dead tuples/vacuum on PostgreSQL or equivalent metrics on your database.

## 8. Race Conditions Between Cleanup and Requests Updating Sessions

In multi-instance systems, requests and cleanup can occur concurrently. For instance, request A just loaded a session while cleanup task B checks expiration and deletes the row because the session has expired. Or a request updates a session right around the `EXPIRY_TIME` threshold as cleanup runs.

The repository must enforce expiration rules on reads and writes; the cleanup task should only delete rows meeting the expiration condition. Applications should not extend sessions by directly updating `EXPIRY_TIME` outside repository APIs. If a request already started with a session about to expire, the final result depends on access timing, transactions, and implementation details. Test behavior around the timeout boundary instead of assuming in-flight requests are always shielded from cleanup.

Measures to reduce risk:

1. Use the same Spring Session version and identical timeout configuration across all instances.
2. Synchronize OS clocks of all nodes and the database using NTP or infrastructure standard time services.
3. Never update session tables directly from business logic; use repository/Servlet APIs to persist changes.
4. Keep transactions short and avoid long business operations while holding session/database transactions.
5. Test concurrent requests before, right at, and after the idle timeout.

Clock skew can cause nodes to compute expiration times differently. If nodes run with inconsistent timeout or timezone configurations, the system may exhibit erratic early/late session expirations. Epoch timestamps are usually timezone-independent, yet accurate clock synchronization remains critical.

## 9. Multiple Applications or Versions Sharing Session Tables

When multiple instances of the same application share a database, nodes must agree on table name, schema, datasource, serializer, and schema version. If one node runs cleanup on a different table or uses a different schema, cleanup may miss data created by other repositories.

If two independent applications share one database, separate their session tables or schemas unless an explicit session-sharing architecture exists. Sharing tables with differing timeouts, serializers, or principal identification rules causes hard-to-diagnose failures. Custom table names and schema namespaces must stay synchronized with the repository across all nodes.

During rolling deployments, old and new versions may access the tables concurrently. Cleanup should not delete data merely because the new application does not understand an attribute; that is a serialization/migration compatibility concern. Before changing schemas or serializers, verify that concurrently running instances can read session data and apply consistent expiration rules.

## 10. Does Cleanup Emit Business Events per Session?

Do not treat bulk cleanup as a reliable business notification mechanism. Cleanup primarily deletes expired rows; depending on the repository and version, bulk deletion may not publish an individual application event for every deleted session the way an explicit session deletion does.

If the system needs to notify users, revoke secondary tokens, close WebSockets, or accurately audit every session expiration, verify the event semantics of the JDBC repository in use. For guaranteed delivery requirements, use a separate durable event mechanism such as an outbox or job/event store; never assume a cron SQL delete emits a domain event per session.

Similarly, do not treat cleanup row counts as the number of users who logged out during that period. A row might have expired long earlier or been removed by a maintenance run. Cleanup metrics describe storage housekeeping, not authentication audits.

## 11. Monitoring Effectiveness and Alerting

Useful metrics:

- Timestamp of the most recent successful cleanup on each deployment or scheduler owner.
- Duration and number of rows deleted per cleanup run.
- Rate of cleanup failures, timeouts, or rollbacks.
- Lock waits, deadlocks, and transaction wait times on the database.
- Remaining expired row count and lag from expiry to physical deletion.
- Size of session/attribute tables and growth rate.
- Execution plans and usage of the `EXPIRY_TIME` index.
- Number of scheduler instances executing concurrently if no distributed lock is used.

You can use a read-only query to estimate expired rows, matching the actual table and schema names:

```sql
SELECT COUNT(*)
FROM APP_SESSION
WHERE EXPIRY_TIME < ?;
```

The parameter must be a timestamp in the same unit stored by the Spring Session schema, typically epoch milliseconds. This example only illustrates observability; it does not replace repository cleanup, and you should consider the cost of `COUNT` on large tables. Inspect execution plans and limit monitoring query frequency.

Cleanup logs should include start/end timestamps, processed row counts if exposed by the API, node ID, and correlation/job ID. Do not log session IDs or session attributes. If cleanup runs across multiple nodes, metrics should be labeled by deployment/instance to spot duplicate work.

## 12. Testing Cleanup in a Multi-Instance Environment

Unit testing a cleanup method is insufficient to prove coordination across multiple nodes. Use a real database or Testcontainers and run at least two application contexts sharing the same schema.

| Scenario | What to Verify |
| --- | --- |
| Active session | Cleanup does not delete active sessions |
| Expired session | Cleanup deletes metadata and attributes per schema |
| Custom cron | Task runs on the configured schedule without excessive frequency |
| Two instances running together | No valid session data is deleted; load/locks are observed |
| Single cleanup owner with distributed lock | Only one lock-holding node executes at a time |
| Lock-holding node stops | Another node can acquire the lock after the lease expires |
| Task runs longer than lease | Risk of dual cleanup is detected and lock duration is tuned |
| Request updates right around expiration | Behavior aligns with repository timeout and transaction rules |
| Database timeout/deadlock | Error is logged, retries are bounded, and subsequent runs can continue |
| Rolling deployment | All versions use the exact same table, schema, and timeout |

To test multiple instances, create an unexpired session and an expired session using the repository or a valid test fixture. Let two nodes execute cleanup concurrently, then verify that the valid session can still be read from both nodes and the expired session can no longer be restored. Avoid long `Thread.sleep` calls in tests when you can configure a short timeout or control time with an appropriate test fixture.

If using a distributed lock, also test scenarios where a node dies before releasing the lock, where the task exceeds the lock lease, and where the database is temporarily unavailable. Locks only coordinate runners; they do not replace safe repository transactions or delete conditions.

## 13. Common Errors and Remedies

**Session table keeps growing despite configured timeout.** Timeout only expires sessions logically; verify the cleanup task is actually registered and running. Check cron syntax, startup logs, `DELETE` permissions, exact table/schema, and the `EXPIRY_TIME` index.

**Every instance runs cleanup and the database experiences high load.** Check node count and actual schedules. Consider increasing the cron interval, reducing the number of instances running the scheduler, or adopting a single cleanup owner with a distributed lock/Quartz/database scheduler. Before changing anything, measure deleted row counts and query duration.

**Cleanup fails to clear all session attributes or leaves orphaned data.** Check foreign keys/cascade and the attributes schema. Never delete only from the metadata table; use standard DDL and version-matched repository cleanup.

**Some nodes delete sessions earlier than others.** Compare timeouts, versions, datasource/schema, and system clocks. Verify all nodes use the same time unit and repository configuration.

**Cleanup task runs without logging row counts.** The API or log level of your version may not emit those metrics. Add safe metrics at the scheduler/database layer or use read-only observation queries; do not modify internal repository code just for logging.

**Custom cleanup drops sessions currently being updated.** Check the delete predicate, transactions, and races with requests. Use supported cleanup APIs, compare `EXPIRY_TIME` in the right unit, and never write SQL that deletes across the whole table or misuses `LAST_ACCESS_TIME`.

**Distributed lock fails to stop two nodes from running together.** Check whether the lock store is truly shared, whether lock names match, whether the lease expires while the task is still running, and whether all nodes share the same lock configuration. Increase `lockAtMostFor` based on measured worst-case runtimes; add alerts for lease overruns.

## 14. Recommended Deployment Workflow

1. Confirm the JDBC repository and schema in use; verify `EXPIRY_TIME` and its corresponding index.
2. Choose a cron schedule based on session creation rate, timeout, database capacity, and cleanup SLA.
3. Configure `spring.session.jdbc.cleanup-cron` or `@EnableJdbcHttpSession`'s `cleanupCron` according to your version.
4. Confirm scheduled cleanup is registered intentionally; do not create a manual job duplicating the built-in schedule.
5. With multiple instances, measure load when nodes run together; if needed, switch to a single scheduler owner or distributed lock.
6. Ensure all nodes share the same table/schema, timeout, datasource, and synchronized clocks.
7. Test active sessions, expired sessions, concurrent cleanup, lock failover, and near-timeout requests.
8. Monitor execution duration, rows cleaned, lock waits, errors, and physical cleanup lag.

Cleanup in Spring Session JDBC is expired-data housekeeping, whereas deciding whether a session is valid for a request is the responsibility of the repository and timeout policy. By picking an appropriate cron schedule, keeping the expiry index, managing transactions, and deliberately coordinating schedules across multiple instances, an application can purge stale data without causing unnecessary database load or disrupting active sessions.
# Customizing Cleanup Tasks and Coordinating Across Multiple Application Instances

Spring Session JDBC stores session metadata in the `SPRING_SESSION` table and attributes in `SPRING_SESSION_ATTRIBUTES`. When a session exceeds its idle timeout, the repository must no longer treat that session as valid. However, expired rows still need to be cleaned up from the database so the session table does not grow without bound.

Spring Session JDBC provides a periodic cleanup task to delete expired sessions. In an application running multiple instances, each instance may start this same task. That raises operational questions: how frequently should cleanup run, what is the impact of multiple instances running together, and when is a coordination mechanism needed so only one instance executes at a time?

## 1. Distinguishing Logical Expiration and Physical Cleanup

Idle timeout defines how long a session may remain without requests. Spring Session stores timestamps such as `LAST_ACCESS_TIME`, `MAX_INACTIVE_INTERVAL`, and `EXPIRY_TIME` in `SPRING_SESSION`. Once `EXPIRY_TIME` has passed, the session is considered expired and must not be returned as a valid session.

Cleanup is the operation of deleting expired data from the database. These two events do not necessarily happen at the same moment:

- **Logical expiration:** the repository determines the session has passed its deadline and rejects the session for subsequent requests.
- **Physical cleanup:** a background task runs an SQL statement to delete expired metadata rows along with related session attributes.

For example, a session has a 30-minute idle timeout and expires at 10:30. If cleanup runs every five minutes, the row may be deleted on the run after 10:30. During that waiting window, the row may still exist in the database yet must not be treated as a valid session.

Never use the mere presence of a row in `SPRING_SESSION` as grounds for granting access. Requests must go through the Spring Session repository and corresponding security checks. Cleanup primarily manages storage capacity and the physical lifecycle of data.

## 2. How Spring Session JDBC Performs Cleanup

`JdbcIndexedSessionRepository` is the JDBC repository used for Servlet sessions and supports indexed lookups. The cleanup task finds sessions whose `EXPIRY_TIME` is less than the current time and deletes them from the session table. Related session attributes are handled according to schema relationships and repository logic.

The default Spring Session JDBC schema typically creates an index on `EXPIRY_TIME` so the query/delete for expired sessions does not perform a full table scan when session counts grow large. Index names and DDL syntax vary by database. When using a custom schema, keep an index suited to the cleanup query.

High-level flow:

```mermaid
sequenceDiagram
    participant Scheduler as Application scheduler
    participant Repo as JdbcIndexedSessionRepository
    participant DB as Database
    participant App as Application instances

    Scheduler->>Repo: Run periodic cleanup
    Repo->>DB: Find/delete sessions with EXPIRY_TIME < now
    DB->>DB: Delete metadata and related attributes
    DB-->>Repo: Affected row count
    Repo-->>Scheduler: Complete or report error
    Note over App,DB: Subsequent requests still validate sessions via repository
```

Cleanup is not an operation for deleting active sessions at the application's whim. Expiration criteria must rely on `EXPIRY_TIME` managed by Spring Session. Do not write custom SQL deleting by `LAST_ACCESS_TIME` or `CREATION_TIME` without accurately accounting for idle timeout and repository semantics.

## 3. Adjusting the Cleanup Schedule

Spring Session JDBC lets you configure a cron expression to adjust cleanup frequency. With Spring Boot, the common property is `spring.session.jdbc.cleanup-cron`. Example running every five minutes:

```yaml
spring:
  session:
    jdbc:
      cleanup-cron: "0 */5 * * * *"
```

Spring's cron has six fields, starting with seconds. `0 */5 * * * *` means running at second 0 of every minute divisible by 5. Example running every minute:

```yaml
spring:
  session:
    jdbc:
      cleanup-cron: "0 * * * * *"
```

In Java configuration using `@EnableJdbcHttpSession`, you can set `cleanupCron`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession(
        maxInactiveIntervalInSeconds = 1800,
        cleanupCron = "0 */5 * * * *")
class JdbcSessionConfiguration {
}
```

The two configuration styles correspond to how the application enables Spring Session JDBC. In a Spring Boot application, check the version in use and actual auto-configuration before adding an explicit annotation. Do not create two repositories or two filters just to change the cron.

A common default in Spring Session JDBC is `0 * * * * *`, meaning every minute. Check the Javadoc and property metadata of your project's version because defaults or binding behavior may change across releases.

### Choosing Frequency Based on Load

Cleanup frequency is an operational decision:

| Frequency | Pros | Trade-offs |
|---|---|---|
| Every minute | Expired data is cleaned up relatively early | Increases database query frequency |
| Every 5–15 minutes | Reduces run frequency; suits many moderate-session systems | Expired rows remain longer before cleanup |
| Less frequent | Reduces periodic load on the database | Session table and indexes may grow faster |

No single frequency is optimal for every application. Base your choice on concurrent session counts, creation/expiration rates, database capacity, cleanup runtime, and operational goals. If per-minute cleanup deletes only a few rows and runs very quickly, keeping the default schedule can make sense. If the table is large and cleanup causes heavy load, measure before increasing frequency or changing strategy.

## 4. Impact of Multiple Instances Running Cleanup Together

In multi-instance deployments, each node typically boots with the same Spring Session JDBC configuration. If the cleanup schedule is active on every node, every node may execute the task at the same time.

This does not mean data will be deleted incorrectly. The database manages write contention via transactions, row locks, and isolation mechanisms. One run may delete expired rows; another run may find no qualifying rows left to delete. Nevertheless, multiple concurrent tasks can:

- Repeat the same query and raise database load.
- Contend for locks on expired session rows.
- Generate extra I/O, CPU, and transaction log activity.
- Increase the risk of lock waits or deadlocks when other workloads update/delete the same data.
- Increase response times for requests sharing the same connection pool.

For small or medium systems, cleanup running on multiple instances can remain acceptable if queries are fast and the database handles the load well. Do not assume a distributed lock is mandatory for every deployment. Measure load and cleanup duration before adding coordination complexity.

## 5. When Should Every Instance Run?

Allowing cleanup on every instance is a simple approach when:

- Instance count is small and expired sessions per cycle are modest.
- The cleanup query uses the `EXPIRY_TIME` index and has low execution time.
- The database has plenty of headroom to handle concurrent runs.
- Cleanup can run repeatedly without business side effects.
- Monitoring shows no significant lock waits, deadlocks, or connection pool pressure.

In that case, keeping identical schedules across nodes keeps configuration simple. However, avoid setting an overly dense cron just to make rows vanish right at expiration time. Rejecting sessions must be enforced by the repository; cleanup can lag slightly without making expired sessions valid.

## 6. When Do You Need a Dedicated Runner or Distributed Lock?

When the database faces notable load or cleanup takes significant time, you can choose one of these strategies:

1. **One dedicated cleanup instance:** separate the scheduler role from request-serving instances. Only this instance enables the cleanup job.
2. **External scheduler:** use a Kubernetes CronJob, platform scheduler, or operations tool to invoke a scheduled cleanup task.
3. **Distributed lock:** every instance can have the schedule configured, yet only the instance holding the shared lock performs cleanup.
4. **Leader election:** one node is elected leader in the cluster; when the leader leaves, another node takes over.

In-memory locks such as `synchronized`, `ReentrantLock`, or boolean flags only coordinate threads within one JVM. They do not stop other instances from running cleanup. To coordinate multiple nodes, the lock must live in a shared store like a database or Redis, or use a leader election mechanism with proper guarantees.

### What Properties Does a Distributed Lock Need?

- All nodes use the same lock store and the same lock name.
- The lock has a TTL/lease so it is not held forever if a node crashes.
- The lock duration is long enough for normal cleanup with a safety margin.
- If a job runs longer than expected, renewal or time-bounding mechanisms prevent two runners from overlapping unexpectedly.
- Lock loss or node pauses must be handled; locking does not replace cleanup idempotency.
- Monitor lock acquisition, lock hold duration, and skipped job runs.

## 7. Example Coordination with ShedLock

ShedLock is a library that can coordinate `@Scheduled` tasks across multiple instances using a lock stored in a database or shared store. With JDBC, you can use a dedicated lock table in the same database. This table is coordination infrastructure, not a session table.

A custom job can carry `@SchedulerLock`:

```java
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.session.jdbc.JdbcIndexedSessionRepository;

@Component
class CoordinatedSessionCleanup {

    private final JdbcIndexedSessionRepository sessionRepository;

    CoordinatedSessionCleanup(JdbcIndexedSessionRepository sessionRepository) {
        this.sessionRepository = sessionRepository;
    }

    @Scheduled(cron = "${app.session.cleanup-cron:0 */5 * * * *}")
    @SchedulerLock(
            name = "spring-session-jdbc-cleanup",
            lockAtMostFor = "PT2M")
    void cleanUpExpiredSessions() {
        sessionRepository.cleanUpExpiredSessions();
    }
}
```

This is an integration template for Spring Session versions with the corresponding public cleanup method; verify the exact method name and visibility in the Javadoc of your actual dependency before using it. When managing the job yourself like this, disable the repository's built-in cleanup schedule using the cron-disabling configuration supported by your Spring Session version, otherwise both schedules can still run in parallel. The `lockAtMostFor` value must exceed normal cleanup duration and be tuned to potential deleted row counts; two minutes is only an illustrative value.

ShedLock requires configuring a shared `LockProvider` and creating its lock schema. With JDBC, a database-backed provider lets instances coordinate through the same store. When supported by the database, using database time for lock operations reduces the impact of clock skew across machines. Do not merely add the annotation and assume locking works; verify the lock table, provider, transactions, and logs in staging.

If you prefer not to invoke the repository method manually, you can designate a single dedicated instance and let Spring Session manage built-in cleanup. That is simpler when the deployment environment can guarantee only one instance runs the scheduler.

## 8. Disabling or Shifting the Built-In Cleanup Schedule

Some Spring Framework versions support the special `-` cron expression to disable a `@Scheduled` method. If your application's Spring Session JDBC version passes `cleanupCron` directly to that mechanism, you can use that sentinel when shifting cleanup to an application-managed job:

```yaml
spring:
  session:
    jdbc:
      cleanup-cron: "-"
```

Only use this approach after verifying your Spring Session/Boot version actually supports it. Once the built-in schedule is disabled, a tested replacement job must exist; otherwise, expired sessions will not be physically purged on schedule and the table can grow indefinitely.

Another option is deploying a separate profile or deployment for the scheduler. Web instances share the database and repository without enabling scheduled cleanup; the scheduler deployment enables cleanup and is monitored independently. Ensure two independent schedulers cannot become active unexpectedly.

## 9. Database Indexes and Cleanup Query Performance

Cleanup typically filters on `EXPIRY_TIME`. When the session table is large, an appropriate index helps the database locate expired rows efficiently. Spring Session JDBC's default schema usually includes an index for this column; if using a custom schema or custom migrations, verify the index still exists.

Evaluation steps:

1. Inspect the execution plan of the cleanup statement on a staging database with near-production data volume.
2. Confirm the optimizer can use the `EXPIRY_TIME` index.
3. Monitor rows deleted per run and statement duration.
4. Monitor lock waits, deadlocks, transaction logs, and the connection pool.
5. Check whether cascade or attribute deletion executes efficiently.
6. Evaluate table and index growth over time.

Do not add or drop indexes based on guesswork. Indexes must match the schema dialect and SQL statements of your repository version. If you need to alter the cleanup statement, use the extension points supported by your Spring Session version and preserve session-and-attribute deletion semantics. Avoid patching internal SQL source directly or writing a command that deletes only metadata and orphans attributes.

## 10. Cleanup Competing with Requests Updating Sessions

A request may update a session right around the moment cleanup checks `EXPIRY_TIME`. The database coordinates concurrent operations using transactions and locks. Still, the application should test boundary cases: an expired session just used by a request, a request refreshing timeout right as cleanup runs, or two nodes handling requests and cleanup simultaneously.

Do not assume the cleanup distributed lock automatically locks all session-updating requests. The lock only coordinates cleanup runners participating in the lock protocol; normal requests through `JdbcIndexedSessionRepository` do not necessarily acquire that lock.

Safety rules:

- Rely on Spring Session and repository expiration logic rather than comparing timestamps manually in controllers.
- Do not extend idle timeouts using direct SQL while cleanup is running.
- Test transaction isolation and update/delete behavior against the actual database.
- Design for users having to log in again if their session expires; do not treat cleanup as an operation that guarantees session retention.
- If business data depends on the session, store that data in the business store with its own lifecycle rather than relying on the session row remaining present.

## 11. Error Handling and Retries

Cleanup is a background task and therefore requires error observation and handling separate from user requests. Possible errors include database unavailability, connection timeouts, deadlocks, lock wait timeouts, mismatched schemas, or missing `DELETE` permissions.

When the job fails:

- Log the error type, instance name, timestamp, and duration; never log session IDs or attributes.
- Record metrics for cleanup failure counts and the most recent success timestamp.
- Let subsequent scheduled runs retry on interval; avoid tight retry loops that add extra pressure to the database.
- For deadlocks or transient errors, consider bounded retries with backoff at the coordination layer if the repository/job does not handle them automatically.
- Never mark the job successful if the cleanup statement did not complete.
- Alert when time since the last successful cleanup exceeds operational thresholds.

If the database is temporarily unreachable, logically expired sessions must still be rejected via the repository. Physical rows may linger longer until the database recovers and cleanup runs again. This temporarily increases storage usage, yet must never cause the application to accept expired sessions.

## 12. Observing the Cleanup Task

Operational dashboards should track the following metrics:

| Metric | Meaning |
|---|---|
| `cleanup_last_success_timestamp` | Timestamp of the most recent successful cleanup |
| `cleanup_duration` | Execution duration of each cleanup run |
| `cleanup_rows_deleted` | Number of sessions deleted in each run |
| `cleanup_failures_total` | Total count of cleanup failures |
| `cleanup_lock_acquired` | Whether the job acquired the distributed lock |
| `cleanup_lock_wait_duration` | Lock wait duration, if applicable |
| Database lock waits/deadlocks | Degree of contention with requests or other tasks |
| Session table size | Growth rate of session and attribute data |

Metrics should be tagged with `service`, `environment`, and instance at an appropriate cardinality. Never use session IDs, principals, or attribute values as metric labels. If multiple instances run cleanup, distinguish runs that deleted rows from runs that found zero rows to avoid misinterpreting metrics.

## 13. Testing Cleanup in a Multi-Instance Environment

Unit tests can confirm that cron properties bind and the job calls the repository. However, verifying multi-instance coordination requires integration tests against a real database or matching database container.

Scenarios to cover:

1. Create a session with a short idle timeout and verify `EXPIRY_TIME` metadata is saved.
2. Run cleanup after the session expires and verify metadata and related attributes are deleted.
3. Run cleanup twice consecutively and confirm the second run neither corrupts data nor errors because the session is already gone.
4. Start two instances with the same cron and database; confirm concurrent cleanup neither breaks requests nor causes prolonged deadlocks.
5. If using a distributed lock, trigger the job simultaneously on two nodes and confirm only one node acquires the lock.
6. Stop the lock-holding node; confirm the lock expires or releases as designed and another node can take over.
7. Simulate a database timeout/deadlock; confirm metrics, logs, and subsequent runs work properly.
8. Send requests updating a session concurrently with cleanup to verify behavior at the expiration boundary.
9. Inspect the execution plan with a large session count and confirm the expiry index is used.
10. Verify no built-in scheduled cleanup runs in parallel with a custom job unexpectedly.

Do not rely on long `Thread.sleep()` calls in unit tests. You can invoke cleanup directly in integration tests or use a short cron with bounded waiting. When testing multiple instances, each instance must use the exact same database schema and repository configuration as production.

## 14. Workflow for Deploying Cleanup Schedule Changes

When changing cron expressions or coordination mechanisms, proceed in order:

1. Measure the runtime and deleted row counts of the current cleanup.
2. Determine whether the database can handle multiple instances running concurrently.
3. Choose between keeping cleanup on every node, a dedicated scheduler, or a distributed lock.
4. If using a custom job, verify how to disable the built-in schedule and which cleanup call is supported in your exact version.
5. Create the lock schema if using ShedLock and test the lock provider in staging.
6. Verify the `EXPIRY_TIME` index and execution plan.
7. Deploy the same configuration across instances, avoiding any window with zero cleanup runners.
8. Monitor cleanup duration, failures, lock state, and table size after deployment.
9. Confirm rollback can restore the previous cleanup schedule without enabling two schedules simultaneously.

## 15. Key Principles to Remember

- Logical expiration is determined by session metadata and the repository; cleanup only deletes already expired data from the database.
- Spring Session JDBC provides a customizable cleanup schedule via `spring.session.jdbc.cleanup-cron` or `cleanupCron` on `@EnableJdbcHttpSession`, depending on configuration style and version.
- Spring cron has six fields; choose the interval based on session count, database load, and cleanup duration.
- Multiple instances can run cleanup concurrently; this increases queries and database contention, even though expiration-based deletes are typically repeatable.
- Only introduce a distributed lock when measurements show coordination is needed; the lock must reside in a shared store, not inside one JVM's memory.
- When managing a custom job, disable the built-in schedule via a version-supported mechanism and ensure a cleanup runner is always active.
- Keep the index on `EXPIRY_TIME`, inspect execution plans, and monitor lock waits/deadlocks.
- Test cleanup concurrently with session-updating requests and across multiple instances against a real database.
- Never delete metadata or attributes directly with ad-hoc SQL; use the repository or supported extension points.
