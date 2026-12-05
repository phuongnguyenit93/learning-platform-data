# Expired Session Cleanup Schedule and Data Cleanup Cost

Spring Session JDBC stores `HttpSession` metadata in the `SPRING_SESSION` table and attributes in `SPRING_SESSION_ATTRIBUTES`. When a user remains inactive long enough, the session expires according to `maxInactiveInterval`. However, the expired record may remain in the database until deleted. Spring Session provides a periodic cleanup job to delete expired sessions along with their related attributes.

The cleanup schedule directly affects table size, SQL load, locks, transaction logs, and how long expired session data is retained. Distinguish the moment a session ceases to be accepted from the moment the database physically purges the record. Tuning the cleanup schedule is a database operations concern; it is not a substitute for timeout policies or session validity checks.

## 1. Logical Expiration and Physical Deletion Are Two Different Things

Spring Session determines expiration from the most recent access time and the maximum inactivity interval. For a session with `lastAccessTime` at 10:00 and `maxInactiveInterval` of 30 minutes, the expiration timestamp is around 10:30.

In the JDBC schema, `EXPIRY_TIME` stores the expiration timestamp, typically as epoch milliseconds. When a request looks up a session by ID, `JdbcIndexedSessionRepository` restores the session and checks `isExpired()`. If expired, the repository deletes that session and returns no session. Thus, an expired session does not wait for the cleanup job to be rejected.

The cleanup job handles the rest: sessions that expired without any subsequent request accessing them to trigger deletion by ID. It scans and deletes records where `EXPIRY_TIME` is less than the current time.

| Concept | Meaning | Impact |
|---|---|---|
| Logical expiration | Session exceeded `maxInactiveInterval` | Repository does not restore the session as a valid session |
| Delete on access | `findById` detects an expired session and deletes it by ID | Record may be cleaned before the periodic cleanup run |
| Periodic cleanup | Job deletes remaining expired records | Reclaims table and index space, cleans related attributes |

Never increase timeouts just to reduce cleanup runs, and never shorten timeouts just to keep the table smaller. Timeouts must reflect security policies and user experience; cleanup only determines when expired data is reclaimed from the database.

## 2. Which Data Gets Deleted?

Spring Session JDBC's default schema has two tables:

- `SPRING_SESSION`: session metadata, including `PRIMARY_ID`, `SESSION_ID`, `LAST_ACCESS_TIME`, `MAX_INACTIVE_INTERVAL`, and `EXPIRY_TIME`.
- `SPRING_SESSION_ATTRIBUTES`: serialized attributes, linked to the session via `SESSION_PRIMARY_ID`.

The foreign key in the standard schema references `SPRING_SESSION_ATTRIBUTES.SESSION_PRIMARY_ID` to `SPRING_SESSION.PRIMARY_ID` and uses `ON DELETE CASCADE`. Therefore, when cleanup deletes a session row in the parent table, the database automatically deletes that session's attribute rows.

```mermaid
flowchart TD
    A[Cleanup job] --> B[DELETE sessions with EXPIRY_TIME < now]
    B --> C[SPRING_SESSION]
    C --> D[Foreign key ON DELETE CASCADE]
    D --> E[SPRING_SESSION_ATTRIBUTES]
    E --> F[Release attribute rows and related indexes]
```

If a custom schema drops the cascading foreign key, cleanup deleting only the parent row can leave orphaned attributes behind. Retain the corresponding constraint or design safe attribute cleanup statements within the same workflow. Do not assume the repository automatically handles every custom schema identically to the default schema.

## 3. Default Cleanup Schedule

`@EnableJdbcHttpSession` configures the cleanup schedule via the `cleanupCron` attribute. By default, Spring Session JDBC runs cleanup every minute using the cron expression:

```text
0 * * * * *
```

This is Spring's six-field cron: second, minute, hour, day of month, month, and day of week. `0 * * * * *` means running at second 0 of every minute.

The default job executes a statement deleting sessions where `EXPIRY_TIME` is less than the current time. With the default schema, the equivalent SQL is:

```sql
DELETE FROM SPRING_SESSION
WHERE EXPIRY_TIME < ?;
```

The `?` parameter is bound by the repository to the current timestamp in epoch milliseconds. Deletion runs inside a transaction via `TransactionOperations`. If the database has cascading foreign keys like the standard schema, related attributes are deleted too.

The default job is intentionally simple. It fits routine periodic session cleanup, but is not a general batch framework for orchestrating millions of records across multiple steps, partitions, or complex business rules.

## 4. Customizing Frequency with cleanupCron

You can change the cron directly on the annotation:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession(cleanupCron = "0 */5 * * * *")
public class JdbcSessionConfiguration {
}
```

This example runs cleanup every 5 minutes. With Spring Boot, configure via property:

```yaml
spring:
  session:
    jdbc:
      cleanup-cron: "0 */5 * * * *"
```

Common schedules:

| Cron expression | Frequency | Key trade-off |
|---|---|---|
| `0 * * * * *` | Every minute, default | Smaller backlog typically, but job is invoked frequently |
| `0 */5 * * * *` | Every 5 minutes | Fewer runs, accepting expired records lingering longer |
| `0 */15 * * * *` | Every 15 minutes | Fewer runs, though each run may delete more records |
| `0 0 * * * *` | Hourly | Lower frequency, prone to large delete bursts under high session volume |

The sparser the cron, the longer expired records remain in the database and the larger each delete batch can grow. The more frequent the cron, the more query activity, transactions, and database load the job generates. Choose frequency from real session metrics and database capacity, not just a default number.

## 5. Disabling the Default Cleanup Job

If the application uses a dedicated job, such as Spring Batch or a centralized maintenance schedule, you can disable the default job with `Scheduled.CRON_DISABLED`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession(cleanupCron = Scheduled.CRON_DISABLED)
public class JdbcSessionConfiguration {
}
```

The value of this constant is `-`. When the job is disabled, the application still checks for expired sessions during ID-based lookups; only cleaning up unaccessed expired rows needs to be delegated to another process.

Never disable cleanup and leave the database to grow unbounded. Before disabling, ensure an alternative schedule, operational owner, metrics, alerts, and tests confirming both parent and attribute rows get cleaned up.

## 6. Each Application Instance May Run Its Own Cleanup

In a multi-instance cluster, each application context holds its own `JdbcIndexedSessionRepository`. The repository initializes its own scheduler and registers cleanup according to `cleanupCron`. Consequently, if all nodes use the default configuration, multiple nodes may execute the same cleanup statement against the same database.

Identical `DELETE` statements usually still produce valid data outcomes: one node may delete rows first, and subsequent nodes find no remaining rows to delete. However, if they run concurrently, the database still has to handle lock contention, index access, and transactions. Under large data volumes, duplicate runs can add load without matching benefits.

Operational options:

1. Keep default cleanup on all nodes when load is low and the database tolerates duplicate runs; measure before changing.
2. Enable cleanup on only one selected node via profile or deployment config, while remaining nodes use `Scheduled.CRON_DISABLED`.
3. Disable the job across all application nodes and run a single coordinated job, such as Spring Batch or a platform scheduler.
4. Use a distributed lock/leader election if you want one node executing the job while retaining failover when that node stops.

If enabling the job on a single fixed node, have a plan for when that node stops or loses database access. A centralized job or leader election must include handover mechanisms and alerts if cleanup stops running.

## 7. Cost of a Cleanup Execution

The delete statement looks simple, yet its cost depends on row counts and related structures. The database must locate expired rows, delete session records, maintain indexes, cascade deletes to attributes, write transaction logs, and manage row versions per storage engine mechanics.

Contributing factors:

- **Expired session count:** more rows matching `EXPIRY_TIME < now` means more delete work.
- **Attributes per session:** each session can have multiple rows in `SPRING_SESSION_ATTRIBUTES`; cascading increases total deleted rows.
- **Attribute size:** large binary attributes increase storage footprint and write/backup costs, even though cleanup deletes by parent row.
- **Indexes:** the index on `EXPIRY_TIME` helps find expired ranges; related indexes and foreign keys must also be updated upon deletion.
- **Transaction logs/redo/WAL:** deleting many rows generates large log volumes and can increase replica or backup lag.
- **Locks and contention:** large delete transactions can hold locks longer and impact requests reading/writing sessions or business workloads.
- **Storage engine maintenance:** databases may require vacuum, purge, or dedicated space-reclamation mechanisms after deletes.

Cost cannot be estimated from session count alone. A system with 100,000 sessions holding one small attribute each can have dramatically different cleanup cost than 100,000 sessions holding multiple large objects.

## 8. The EXPIRY_TIME Index Is Critical

Spring Session JDBC's default schema creates an index on `EXPIRY_TIME`. The cleanup query filters on this column:

```sql
SELECT COUNT(*)
FROM SPRING_SESSION
WHERE EXPIRY_TIME < ?;
```

This count query can measure backlog during monitoring or testing. The `?` parameter must be current epoch milliseconds, matching the unit stored in the column.

If the `EXPIRY_TIME` index is dropped, the database may have to scan large portions or the entire table to find expired sessions. Once the table grows large, cleanup increases I/O and can affect session requests. Never drop indexes solely to reduce write costs without measuring both read and cleanup costs.

Inspect execution plans using your DBMS tools. With PostgreSQL, run `EXPLAIN`/`EXPLAIN ANALYZE` on the matching query in a test environment; with MySQL, Oracle, or SQL Server, use their corresponding execution plan tools. Watch estimated versus actual row counts and optimizer statistics freshness.

Keep predicates directly on `EXPIRY_TIME`. Wrapping the column in conversion functions or casts in the filter condition can prevent index usage. Since the column is epoch milliseconds, pass the matching numeric type and unit instead of comparing against date-time strings.

## 9. Frequency and Backlog Size

You can estimate pending delete volume from the expiration rate and the interval between cleanup runs. If an average of 2,000 sessions expire per minute and cleanup runs every 5 minutes, each run may encounter roughly 10,000 newly expired sessions, excluding backlog from failed runs.

This is only an initial estimate. Actual expired session counts also depend on peak login hours, timeouts per session category, explicit logouts, revoked sessions, and failed cleanup runs.

| Configuration | Benefits | Risks to measure |
|---|---|---|
| Frequent cleanup | Lower backlog and shorter retention of expired records | Overhead of repeatedly starting queries/transactions |
| Infrequent cleanup | Fewer periodic query runs | Each delete batch can be large, increasing logs, locks, and latency |
| Off-peak cleanup | Limits peak-hour impact | Expired records stay longer; requires sufficient storage capacity |
| Small-batch cleanup | Caps transaction size and lock duration | Requires managing checkpoints, retries, and batch completeness |

Immediate deletion at the exact millisecond a session expires is not necessary for access security. The repository already verifies expiration status on ID lookup. Longer cleanup intervals can be chosen if the database needs to avoid peak-hour load, provided storage capacity and retention policies allow it.

## 10. When Is Batch Cleanup Needed?

Spring Session JDBC's default cleanup is designed to be simple. It runs a single `DELETE` by `EXPIRY_TIME` inside a transaction; it does not provide full batch processing features such as pagination, checkpoints, chunk-based retries, or long-job orchestration.

When session volume is very high or a single delete causes long transactions, consider disabling default cleanup and implementing a dedicated batch process. Spring Batch is the option recommended by Spring Session for more complex batch requirements.

A batch cleanup should:

1. Select a bounded set of `PRIMARY_ID` values whose `EXPIRY_TIME` is below the current threshold.
2. Delete in small chunks within short transactions.
3. Rely on cascading foreign keys or delete from the attributes table in the right order.
4. Persist checkpoints or be safely restartable after failures.
5. Throttle rate so it does not compete for connections and I/O with application requests.
6. Record deleted session counts, retry counts, per-chunk duration, and remaining backlog.
7. Provide pause, resume, and alerting when the job stalls or stops running.

Batch-limiting SQL depends on the DBMS. PostgreSQL, MySQL, Oracle, and SQL Server have different syntax for limiting rows in delete statements. Never copy a batch statement from another database engine and run it directly in production.

If using `SessionRepositoryCustomizer` to override the default cleanup query, preserve the repository's parameter contract. The default query accepts one expiration timestamp parameter; a custom query must remain compatible with how the repository binds parameters and with the `%TABLE_NAME%` placeholder. A custom query introducing an extra `?` without the repository supplying an extra argument will fail at runtime.

## 11. Customizing the Delete Query by Expiry Time

Spring Session allows customizing the delete query via `JdbcIndexedSessionRepository.setDeleteSessionsByExpiryTimeQuery`. It can be configured with `SessionRepositoryCustomizer`:

```java
@Configuration
@EnableJdbcHttpSession
public class JdbcSessionCleanupConfiguration {

    @Bean
    SessionRepositoryCustomizer<JdbcIndexedSessionRepository> cleanupQueryCustomizer() {
        return repository -> repository.setDeleteSessionsByExpiryTimeQuery("""
                DELETE FROM %TABLE_NAME%
                WHERE EXPIRY_TIME < ?
                """);
    }
}
```

This example keeps default logic to illustrate the extension point. In practice, change the query only for specific reasons such as DBMS-specific optimization, data partitioning, or additional filtering already reflected in the schema. The `%TABLE_NAME%` placeholder is replaced by the repository with the configured table name.

Do not add conditions referencing columns absent from the default schema. If adding a partition/tenant column, keep migrations, session write rules, and cleanup queries in sync. Also never replace the query with a parent-only delete if the schema lacks cascading and no matching attribute-cleanup step exists.

## 12. Observing the Cleanup Job

`JdbcIndexedSessionRepository` logs the number of cleaned sessions at DEBUG level in the format `Cleaned up N expired sessions`. You can enable the repository logger at DEBUG during investigations:

```yaml
logging:
  level:
    org.springframework.session.jdbc.JdbcIndexedSessionRepository: DEBUG
```

Keeping DEBUG enabled long-term is unnecessary when log volume is high. In routine operations, maintain dedicated metrics or dashboards for:

- Timestamp of the most recent successful cleanup.
- Duration of each run.
- Number of sessions deleted per run.
- Expired rows remaining before/after cleanup.
- Job error or missed-schedule counts.
- Size of session and attributes tables.
- Database CPU/I/O, lock waits, deadlocks, and transaction log/WAL growth.
- Connection pool utilization and session query latency.

If cleanup stops running, rows with `EXPIRY_TIME < now` will grow over time. If the job runs yet deletes very few rows while backlog is large, inspect queries, indexes, table names, schemas, transaction rollbacks, and database errors.

## 13. Handling Cleanup Failures

Cleanup can fail due to database unavailability, timeouts, missing `DELETE` privileges, schema mismatches, broken indexes/constraints, or transaction rollbacks. When the job fails, undeleted rows remain; that does not make expired sessions valid again. The repository still checks `isExpired()` on session ID lookups.

Resolution workflow:

1. Check logs and exceptions at the expected cleanup run time.
2. Check connectivity, `DELETE` privileges, and transaction manager health.
3. Count backlog using `EXPIRY_TIME < now`.
4. Check execution plans and the expiration index.
5. Verify cascading foreign keys and the attributes table.
6. Restore database connectivity or permissions, then re-run cleanup on schedule or via an approved operational runbook.
7. Monitor backlog reduction and confirm no orphaned rows remain.

Never wipe the entire session table to clear a backlog. That action logs out all users and destroys valid session state. Always filter by expiration timestamp and verify scope before running manual SQL.

## 14. System Clocks and Expiration Timestamps

Spring Session JDBC stores timestamps in epoch milliseconds and calculates `EXPIRY_TIME` from access time plus inactivity duration. Cleanup compares this column against the current time of the JVM running the job. If instances suffer significant clock skew, one node may consider a session expired earlier or later than another node.

Synchronize application node clocks using NTP or platform time synchronization. Do not use display timezones to calculate `EXPIRY_TIME`; epoch milliseconds represent an absolute instant. When checking via SQL, pass epoch millisecond values and never compare directly against timezone-formatted timestamps without accurate conversion.

## 15. Testing Cleanup Schedules and Behavior

Tests should separate rejecting expired sessions from periodic job row deletion:

| Test case | How to execute | Expected result to confirm |
|---|---|---|
| Logical timeout | Create a short-timeout session, wait past expiration, call `findById` | Repository returns no session and deletes the expired session on access |
| Periodic cleanup | Create an expired session without accessing it again, then run cleanup | Row in `SPRING_SESSION` is deleted |
| Attributes cascade | Create a session with multiple attributes, then run cleanup | Matching rows in `SPRING_SESSION_ATTRIBUTES` are also deleted |
| Custom cron | Configure a short test cron or invoke cleanup in a controlled way | Job runs on schedule and backlog shrinks |
| Disable default job | Use `Scheduled.CRON_DISABLED` | Default job does not run; replacement job must still clean data |
| Multiple instances | Start two nodes sharing the database | Verify actual job executions and ensure no unexpected duplicate load |
| Database outage | Make database unreachable during cleanup | Job reports error; data is not partially deleted outside transactions |
| Batch retry | Stop batch between chunks and resume | Job resumes safely without skipping expired sessions |
| Schema missing cascade | Test custom schema lacking FK cascade | Detect orphaned attribute rows or verify extra deletion step |
| Clock skew | Use differing test clocks across nodes | Verify impact and time-synchronization policy |

For deterministic periodic cleanup tests, invoke `cleanUpExpiredSessions()` directly in integration tests rather than waiting for real cron ticks. If testing the scheduler itself, use an isolated test environment and short cron; avoid making tests depend on flaky timing.

Use the same DBMS as production when verifying cascading, indexes, and custom query syntax. H2 can help test basic logic, yet cannot replace testing on PostgreSQL, MySQL, Oracle, or SQL Server if production runs those engines.

## 16. Common Mistakes

| Mistake | Consequence | How to avoid |
|---|---|---|
| Assuming sessions expire only when cleanup runs | May mistakenly tie authorization to the cleanup job | Rely on repository expiry checks when reading sessions |
| Setting cron too sparse without measuring backlog | Tables and attributes retain expired data long; delete runs get huge | Monitor backlog, pick frequency based on load and capacity |
| Setting cron too frequent on every node | Duplicate delete statements, higher load and lock contention | Measure executions and consider single-node/centralized jobs |
| Dropping the `EXPIRY_TIME` index | Cleanup may perform large table scans | Retain standard indexes and verify execution plans |
| Disabling default job without a replacement | Expired data accumulates indefinitely | Assign scheduler/batch owner, alerts, and runbook |
| Dropping cascading foreign keys | Attribute rows may remain after session deletion | Retain cascading or delete child rows in proper order |
| Custom query adds unbound placeholders | Job fails at runtime | Keep parameter count and order per repository contract |
| Using batch SQL from another DBMS | Syntax errors or unexpected locking behavior | Write and test queries per target dialect |
| Manually deleting the entire session table | Users get logged out en masse and lose state | Delete strictly by verified `EXPIRY_TIME` |

## 17. Operational Principles

- Keep session timeout separate from physical data cleanup schedules.
- Understand that the default `0 * * * * *` schedule runs every minute and deletes expired sessions along with attributes.
- Use `cleanupCron` or `spring.session.jdbc.cleanup-cron` to adjust frequency.
- Use `Scheduled.CRON_DISABLED` only when an alternative cleanup workflow is already in place.
- In multi-node clusters, account for each instance potentially running its own cleanup scheduler.
- Keep the `EXPIRY_TIME` index and cascading foreign key on the attributes table per the standard schema.
- Monitor expired row counts, deleted row counts, job duration, and database load.
- Choose a cron balancing backlog size, periodic query overhead, and transaction size.
- Use Spring Batch or a dedicated job when chunked cleanup, checkpoints, and retries are required.
- When customizing queries, preserve the parameter contract and test against the target DBMS.
- Synchronize clocks across instances and handle database failures with monitoring.
- Never use the cleanup job as an access control mechanism or a replacement for logout/invalidation.

## References

- [Spring Session JDBC – Customizing the Expired Sessions Clean-Up Job](https://docs.spring.io/spring-session/reference/configuration/jdbc.html#jdbc-cleanup-expired-sessions)
- [EnableJdbcHttpSession API](https://docs.spring.io/spring-session/reference/3.5/api/java/org/springframework/session/jdbc/config/annotation/web/http/EnableJdbcHttpSession.html)
- [JdbcIndexedSessionRepository API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/jdbc/JdbcIndexedSessionRepository.html)
- [Spring Batch Reference Documentation](https://docs.spring.io/spring-batch/reference/)

By default, Spring Session JDBC cleans up expired sessions every minute using a delete statement on `EXPIRY_TIME`, while also deleting attributes via the standard schema's cascading relationship. The repository still rejects expired sessions immediately on ID lookup; the cleanup job merely reclaims leftover physical data. Pick your cron schedule based on backlog and database capacity, monitor the impact of indexes, transactions, and cascading, and move to Spring Batch or a coordinated job when data scale requires chunked processing.
