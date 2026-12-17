# Reproducing Connection Pool Starvation Caused by Long-Held Transactions

Connection pool starvation occurs when requests need a database connection, yet every connection in the pool is currently held by other operations. New requests must wait for a connection to be returned; if the wait exceeds the connection timeout, requests fail even though the database may still have spare CPU and has not hit its global connection limit.

This lab reproduces the scenario using Spring Boot, `JdbcTemplate`, PostgreSQL, and HikariCP. An endpoint intentionally opens a transaction, executes an SQL query to acquire a connection, and then holds the transaction open for several seconds by waiting at the application layer. With a pool of only five connections, five concurrent requests occupy the entire pool. The sixth request must wait and eventually times out. We inspect Hikari metrics, PostgreSQL activity, and thread dumps, then fix the issue by shortening the transaction boundary.

This is a real-world bug that commonly appears when code makes HTTP calls, waits on users, processes files, sleeps, retries, or performs long CPU work while a database transaction remains open. The lab uses an intentional wait to produce a deterministic symptom; never use this pattern in production.

## Learning Objectives

After this lab, you will be able to:

- Distinguish pool exhaustion/starvation from database CPU saturation, lock waits, and connection leaks.
- Create a scenario where all Hikari connections are held by long transactions.
- Read `active`, `idle`, `pending`, `max`, acquire latency, and timeouts.
- Observe transaction states inside PostgreSQL.
- Identify request threads blocked waiting to acquire a connection.
- Explain why raising connection timeouts does not fix the root cause.
- Fix transaction boundaries so connections are held only during database access.
- Evaluate the impact of pool size, replica count, and database `max_connections`.
- Write assertions verifying the pool does not exhaust under a defined workload.
- Propose protections when load spikes or dependencies slow down.

## 1. Incident Model

Suppose an application has a HikariCP pool of at most five connections. Five requests arrive concurrently. Each request begins a transaction, runs an SQL query, and then calls an external service or waits eight seconds before the transaction ends.

During that wait, each transaction still holds a connection. The pool has `active = 5`, `idle = 0`. A sixth request cannot acquire a connection, so it sits in the pool's wait queue. If `connectionTimeout` is one second, the sixth request fails after roughly one second.

~~~mermaid
flowchart TD
    A[Request 1] --> P[Hikari pool: max 5]
    B[Request 2] --> P
    C[Request 3] --> P
    D[Request 4] --> P
    E[Request 5] --> P
    P --> X1[Connection 1 held by long transaction]
    P --> X2[Connection 2 held by long transaction]
    P --> X3[Connection 3 held by long transaction]
    P --> X4[Connection 4 held by long transaction]
    P --> X5[Connection 5 held by long transaction]
    F[Request 6] --> W[Waiting for a connection]
    W --> T[Connection timeout]
~~~

Pool starvation is an application-side symptom: no available connection remains to lend to callers. The database itself may still be healthy, or the database itself may have slow queries/locks causing connections to be held long. Observe both the pool and the database to locate the root cause.

### Terms to Distinguish

| Phenomenon | Meaning |
|---|---|
| Pool exhaustion | All pool connections are borrowed; zero idle connections remain |
| Pool starvation | Requests needing connections experience prolonged waits or timeouts because the pool cannot supply one |
| Connection leak | Code borrows a connection and fails to return it per lifecycle |
| Long transaction | A transaction holds a connection for a long time due to queries, locks, or application code |
| Lock contention | Queries/transactions wait on database locks |
| Database saturation | The database lacks CPU, I/O, memory, or capacity to process more work |

A long transaction is not necessarily a leak. If the connection is eventually returned, it may be excessive hold time. Leak detection can also flag legitimately long lifecycle holds; examine stack traces and when the connection is returned.

## 2. Lab Architecture

~~~mermaid
flowchart LR
    U[Concurrent HTTP clients] --> A[Spring Boot API]
    A --> T[Transactional service]
    T --> H[HikariCP max pool 5]
    H --> D[(PostgreSQL)]
    A --> M[Actuator / Micrometer]
    M --> O[Metrics inspection]
    D --> Q[pg_stat_activity]
~~~

Components:

- Spring Boot Web to expose the lab endpoint.
- Spring JDBC and transaction manager to manage transactions.
- PostgreSQL as the real database.
- HikariCP as the connection pool.
- Spring Boot Actuator/Micrometer to inspect pool metrics.
- `curl` or PowerShell to send concurrent requests.

Use an isolated local or staging environment. An endpoint holding transactions can occupy the entire pool and starve other endpoints. Never enable the lab profile in production.

## 3. Preparing PostgreSQL

Create a Compose file in the lab project:

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: poollab
      POSTGRES_USER: poollab
      POSTGRES_PASSWORD: poollab
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U poollab -d poollab"]
      interval: 2s
      timeout: 2s
      retries: 20
~~~

Start the database:

~~~sh
docker compose up -d db
docker compose ps
~~~

Wait for the healthcheck to report healthy before running the application. An empty database works; the lab only needs a `SELECT` statement to force the transaction to acquire a connection.

If port 5432 is already in use, change the host port and update the JDBC URL. Do not change PostgreSQL's internal container port unnecessarily.

## 4. Configuring Spring Boot and HikariCP

Required dependencies:

- `spring-boot-starter-web`
- `spring-boot-starter-jdbc`
- `spring-boot-starter-actuator`
- PostgreSQL JDBC driver
- Micrometer Prometheus registry if scraping with Prometheus

Example `application-pool-lab.yml`:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/poollab?ApplicationName=pool-starvation-lab
    username: poollab
    password: poollab
    hikari:
      pool-name: pool-lab
      maximum-pool-size: 5
      minimum-idle: 5
      connection-timeout: 1000
      validation-timeout: 500
      leak-detection-threshold: 3000

management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
~~~

Configuration meaning:

| Setting | Lab Value | Effect |
|---|---:|---|
| `maximum-pool-size` | 5 | At most five connections in the pool |
| `minimum-idle` | 5 | Actively maintains five idle connections when steady |
| `connection-timeout` | 1000 ms | Max time waiting to acquire a connection |
| `validation-timeout` | 500 ms | Timeout for connection validation |
| `leak-detection-threshold` | 3000 ms | Logs a warning when a connection is held too long |
| `pool-name` | `pool-lab` | Identifies the pool in logs and metrics |

HikariCP requires `connectionTimeout` not to fall below the library's supported minimum; 1000 ms fits this lab. `validationTimeout` must be smaller than `connectionTimeout`. `leakDetectionThreshold` only logs a warning when a connection is held long; it does not reclaim the connection and does not prove a leak with certainty.

Run the application with the lab profile, e.g.:

~~~sh
./mvnw spring-boot:run -Dspring-boot.run.profiles=pool-lab
~~~

Or set `SPRING_PROFILES_ACTIVE=pool-lab` in the runtime environment. Enable the test controller only when this profile is active.

## 5. Creating an Endpoint That Intentionally Holds a Transaction

The service below forces Spring to acquire a connection by running `SELECT pg_backend_pid()` right after the transaction begins. Code then waits at the application layer while the transaction stays open. This is an anti-pattern created deliberately to reproduce the failure.

~~~java
package example.poollab;

import java.util.concurrent.TimeUnit;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.context.annotation.Profile;
import org.springframework.transaction.annotation.Transactional;

@Service
@Profile("pool-lab")
public class PoolLabService {
    private final JdbcTemplate jdbc;

    public PoolLabService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public HoldResult hold(long holdMs) {
        if (holdMs < 0 || holdMs > 15000) {
            throw new IllegalArgumentException(
                "holdMs must be between 0 and 15000"
            );
        }

        Integer backendPid = jdbc.queryForObject(
            "select pg_backend_pid()",
            Integer.class
        );

        long started = System.nanoTime();
        try {
            Thread.sleep(holdMs);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "Lab transaction interrupted",
                interrupted
            );
        }

        long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - started
        );

        return new HoldResult(backendPid, elapsedMs);
    }

    public record HoldResult(int backendPid, long heldMillis) {}
}
~~~

The controller is registered only under the lab profile:

~~~java
package example.poollab;

import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.*;

@RestController
@Profile("pool-lab")
@RequestMapping("/lab")
public class PoolLabController {
    private final PoolLabService service;

    public PoolLabController(PoolLabService service) {
        this.service = service;
    }

    @PostMapping("/hold")
    public PoolLabService.HoldResult hold(
            @RequestParam(defaultValue = "8000") long holdMs) {
        return service.hold(holdMs);
    }
}
~~~

You can add an exception handler under the lab profile to map connection-acquisition failures to HTTP 503. Without one, Spring may return a default 5xx; what matters in the lab is server logs showing Hikari connection timeouts.

### Why Does This Code Hold the Connection?

1. The Spring transaction manager begins a transaction when calling a method proxied by `@Transactional`.
2. `JdbcTemplate` uses the same `DataSource` and obtains the connection bound to the transaction.
3. `SELECT pg_backend_pid()` forces a connection to be created/borrowed and execute a query.
4. `Thread.sleep()` does not release the connection.
5. The connection is returned to the pool only after the method finishes and the transaction commits/rolls back.

Call the method through the Spring bean proxy. Calling a `@Transactional` method from another method on the same object bypasses the proxy via self-invocation and may not open a transaction as expected. Also ensure `JdbcTemplate` and the transaction manager share the same `DataSource`.

### Variant Holding Connections with a Database Query

To compare application-side waiting against a slow database query, replace `Thread.sleep` with a PostgreSQL statement:

~~~java
jdbc.execute((org.springframework.jdbc.core.ConnectionCallback<Void>) connection -> {
    try (java.sql.PreparedStatement statement =
            connection.prepareStatement("select pg_sleep(?)")) {
        statement.setDouble(1, holdMs / 1000.0);
        statement.execute();
    }
    return null;
});
~~~

In this variant, PostgreSQL is executing `pg_sleep`. In the `Thread.sleep` variant, PostgreSQL typically shows sessions as `idle in transaction` while the application still holds the connection. Both cases occupy the pool, but database state differs.

## 6. Reproducing Pool Starvation

Ensure the application is connected to the database and the pool is initialized. Send one short request first to verify the endpoint works:

~~~sh
curl -i -X POST "http://localhost:8080/lab/hold?holdMs=200"
~~~

Next, launch five concurrent requests, each holding its transaction for ten seconds. With Bash:

~~~sh
for i in 1 2 3 4 5; do
  curl -sS -X POST "http://localhost:8080/lab/hold?holdMs=10000" > "/tmp/pool-hold-$i.json" &
done

sleep 1

curl -i -X POST "http://localhost:8080/lab/hold?holdMs=200"

wait
~~~

With PowerShell:

~~~powershell
$jobs = 1..5 | ForEach-Object {
    Start-Job -ScriptBlock { Invoke-RestMethod -Method Post -Uri "http://localhost:8080/lab/hold?holdMs=10000" }
}

Start-Sleep -Seconds 1

try {
    Invoke-RestMethod -Method Post -Uri "http://localhost:8080/lab/hold?holdMs=200"
} catch {
    $_.Exception.Message
}

$jobs | Wait-Job | Receive-Job
$jobs | Remove-Job
~~~

The first five requests hold all five connections for about ten seconds. The sixth request arrives one second later while the pool is still full. It waits up to roughly one second per `connectionTimeout` and then fails. The first five requests subsequently finish and return their connections to the pool.

If the sixth request does not time out, verify that the first five requests truly ran concurrently, transactions acquired connections, the lab profile is enabled, and `maximum-pool-size` equals five. If initial requests were serialized by the client or server thread pool, increase caller concurrency and watch `active`/`pending` metrics.

To avoid timing races when sending, confirm Hikari `active` has reached 5 and `idle` equals 0 before sending the sixth request. A one-second sleep is only an approximate wait; on slow machines, wait based on metrics rather than assuming all five requests entered their transactions.

## 7. Expected Results

While the five requests are holding transactions:

| Metric | Expected Value |
|---|---:|
| Hikari active | 5 |
| Hikari idle | 0 |
| Hikari max | 5 |
| Hikari pending | Increases when the sixth request arrives |
| Sixth request | Waits roughly `connectionTimeout` then fails |
| First five requests | Complete after roughly 10 seconds |
| Hikari timeout count | Increments at least once if the sixth request timed out |

Exact values may vary slightly due to scrape timing, warm-up, and scheduling. What matters is `active` hitting `max`, `idle` dropping to 0, `pending` climbing, and acquire timeouts appearing.

Hikari logs may contain a message like:

~~~text
Connection is not available, request timed out after 1000ms
(total=5, active=5, idle=0, waiting=1)
~~~

The exact message depends on HikariCP version. Use it as evidence that the caller waited on the pool, not evidence that the database ran out of CPU.

Once the five transactions complete, `active` drops, `idle` rises, and `pending` returns to 0. If `active` fails to drop after requests end, investigate leaks, hung tasks, or unclosed transactions.

## 8. Observing Hikari Metrics

If Actuator and the Micrometer datasource binder are configured, query these meters:

~~~sh
curl "http://localhost:8080/actuator/metrics/hikaricp.connections.active"
curl "http://localhost:8080/actuator/metrics/hikaricp.connections.idle"
curl "http://localhost:8080/actuator/metrics/hikaricp.connections.pending"
curl "http://localhost:8080/actuator/metrics/hikaricp.connections.max"
curl "http://localhost:8080/actuator/metrics/hikaricp.connections.timeout"
curl "http://localhost:8080/actuator/metrics/hikaricp.connections.acquire"
~~~

Meter names and tags may vary by Spring Boot/Micrometer/HikariCP version. Visit `/actuator/metrics` to list the application's actual meters before building dashboards. If the datasource binder is not registered, verify registry dependencies and auto-configuration.

Signals to read together:

- `active`: connections currently borrowed by the application.
- `idle`: connections ready for new requests.
- `max`: pool cap.
- `pending`: threads waiting for a connection.
- `acquire`: time spent acquiring a connection.
- `timeout`: count of failures to acquire a connection within timeout.

Do not declare the pool healthy just because `active` is low in a single sample. Inspect time series throughout the load window and correlate with request latency.

### Leak Detection

Because the lab holds connections longer than `leak-detection-threshold`, Hikari may log stack traces warning of an apparent connection leak. When the connection is returned, Hikari may log that the connection was returned/unleaked. This is a diagnostic mechanism for connection hold duration; it does not automatically close connections held by active transactions.

## 9. Observing PostgreSQL Activity

While the five requests hold connections via `Thread.sleep`, run this query from a separate administrative connection:

~~~sql
SELECT
    pid,
    application_name,
    state,
    now() - xact_start AS transaction_age,
    now() - query_start AS last_query_age,
    wait_event_type,
    wait_event,
    left(query, 120) AS last_query
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST;
~~~

With the `Thread.sleep` variant, backends typically show state `idle in transaction`. That means the transaction remains open while the backend is not executing SQL at the moment of observation. The application is waiting in the Java layer while still holding the connection.

With the `pg_sleep` variant, backends typically show state `active` while SQL runs. `wait_event` shows the corresponding wait state depending on PostgreSQL version.

### Idle in Transaction Differs from Hikari Idle

- PostgreSQL `idle in transaction`: the database session is inside a transaction but not executing a statement.
- Hikari `idle`: the connection has been returned to the pool and can be borrowed by another request.

A connection can be `idle in transaction` in PostgreSQL yet still `active`/borrowed in Hikari. This is a critical indicator that the application is holding transactions while doing unrelated work.

### Distinguishing Lock Waits

If `pg_stat_activity` shows `wait_event_type = Lock`, queries may be waiting for another transaction to release a lock. In that case, pool starvation is a cascading effect of lock contention. Investigate the blocker and blocked query rather than simply increasing pool size.

Use `pg_blocking_pids` to locate blockers:

~~~sql
SELECT
    blocked.pid,
    pg_blocking_pids(blocked.pid) AS blocker_pids,
    blocked.wait_event_type,
    blocked.wait_event,
    now() - blocked.query_start AS blocked_for,
    left(blocked.query, 120) AS query
FROM pg_stat_activity AS blocked
WHERE cardinality(pg_blocking_pids(blocked.pid)) > 0;
~~~

Permissions to view query text and other sessions depend on database roles/configuration. Use an administrative role in the lab; never grant broad monitoring privileges to production application accounts solely to power dashboards.

## 10. Observing Thread Dumps

When the pool is full, subsequent request threads may wait inside HikariCP to acquire connections. Thread dumps connect pool symptoms to application call stacks.

If running Java directly on a host with JDK tools:

~~~sh
jcmd <java-pid> Thread.print
~~~

Look for stacks containing `HikariPool.getConnection`, `DataSource.getConnection`, `DataSourceUtils`, or the transaction manager. Threads may be in `WAITING`/`TIMED_WAITING` while waiting for connections.

In containers, `jcmd` is available only if the image includes JDK tooling or compatible attach tooling. You can run `jcmd` inside the container against the right PID; if the minimal runtime image lacks tools, use a compatible debug image or a protected diagnostic endpoint.

Do not conclude every `WAITING` thread suffers from pool starvation. Correlate stack traces with Hikari `pending`/`active` and request latency.

## 11. Root-Cause Analysis from Three Perspectives

| Perspective | Evidence | Possible Conclusion |
|---|---|---|
| Hikari | `active=max`, `idle=0`, `pending` rising, acquire timeouts | Application cannot obtain connections |
| PostgreSQL | `idle in transaction` and old `xact_start` | Transactions stay open while app runs no SQL |
| Thread dump | Request threads waiting in `HikariPool.getConnection` | Callers are blocked acquiring connections |

Combining all three perspectives distinguishes:

- Long transactions caused by waiting application code.
- Slow queries caused by database execution.
- Lock waits caused by competing transactions.
- Connection leaks caused by missing closes/transaction completions.
- Pools too small for legitimate concurrency.
- Multiple replicas multiplying total connections beyond database capacity.

In the lab, `Thread.sleep` sits inside the transaction, so the direct cause is connections held during waits that do not need the database. This is an overly wide transaction boundary.

## 12. Why Long-Held Transactions Are Dangerous

A long transaction can:

- Keep a connection out of the pool for the entire wait.
- Hold locks depending on statement types and isolation levels.
- Pin snapshots/MVCC horizons, hindering vacuum from reclaiming old row versions in some scenarios.
- Increase the number of threads waiting for connections.
- Lengthen request duration and grow upstream queues.
- Cause deadlocks or lock contention if multiple transactions acquire locks in differing orders.
- Make rollouts/shutdowns hard to drain because transactions do not finish.
- Cause retries to add load while the pool remains occupied.

Not every `SELECT` transaction holds row locks. Lock and MVCC impacts depend on database, isolation level, and SQL statements. However, the connection remains held until the transaction finishes.

## 13. Fixing the Bug: Narrowing the Transaction Boundary

Principle: transactions should wrap only database operations requiring atomicity. Never hold a transaction while making HTTP calls, waiting for users, sleeping, uploading/downloading files, or performing long CPU work.

Original lab code:

~~~java
@Transactional
public HoldResult handleRequest(long holdMs) {
    Integer pid = jdbc.queryForObject(
        "select pg_backend_pid()",
        Integer.class
    );

    callRemoteServiceOrWait(holdMs);

    jdbc.update(
        "update lab_job set status = ? where id = ?",
        "DONE",
        1L
    );

    return new HoldResult(pid, holdMs);
}
~~~

Short-transaction version:

~~~java
public void handleRequest(long jobId) {
    RemoteResult remote = remoteClient.fetch(jobId);

    transactionTemplate.executeWithoutResult(status -> {
        jdbc.update(
            "update lab_job set status = ? where id = ?",
            remote.status(),
            jobId
        );
    });
}
~~~

This is a structural example; `RemoteResult`, `remoteClient`, and `transactionTemplate` are supplied by the application. `transactionTemplate` must share the same `DataSource` as `JdbcTemplate`. The example shows completing external I/O before opening a transaction. In real systems, if a remote call and database update require a consistent workflow, you cannot blindly reorder calls without respecting semantics. Use state machines, idempotency keys, outbox/inbox, or sagas to coordinate side effects across systems.

### When Reading First and Calling Remote Afterward

One pattern is:

1. Read needed data in a short transaction.
2. End the transaction.
3. Call the remote service with a deadline.
4. Open a new transaction to write the result.
5. Check version/optimistic lock to detect concurrent changes in between.

Never hold a transaction and connection across a network call merely to avoid designing consistency properly.

### When Emitting Events After Commit

Use a transactional outbox: write the business change and outbox record in the same short transaction; a publisher sends the event after commit and marks it sent. This avoids holding a database transaction open while waiting on brokers/networks and supports controlled retries.

## 14. Rerunning After the Fix

Replace the transaction-holding lab endpoint with a short operation or add a fixed endpoint that runs only the SQL query and returns. Launch five concurrent requests, then the sixth request.

Expected outcomes:

- Connections return immediately after the SQL portion.
- `active` may rise briefly but drops quickly.
- `idle` returns after requests complete.
- `pending` does not accumulate persistently.
- The sixth request does not time out from pool starvation.
- PostgreSQL no longer shows five prolonged `idle in transaction` sessions.

Comparing both runs:

| Metric | 10-Second Held Transaction | Short Transaction |
|---|---|---|
| Active connections | Hits max and stays high long | Rises briefly then drops |
| Idle connections | 0 during hold | Connections available |
| Pending | Climbs when concurrency exceeds pool | Low or transient |
| Acquire latency | High, with timeouts | Low |
| Idle in transaction | Prolonged | Not prolonged |
| Request p95/p99 | Spikes sharply | Closer to baseline |

## 15. Why Simply Raising maximumPoolSize Is Not the First Fix

Raising pool size may temporarily shrink queues, but also lets more transactions hold connections concurrently for longer. Databases have limits on connections, backend memory, CPU, I/O, and lock throughput.

Total connection demand must be calculated across the entire deployment:

\[
C_{total} =
R \times P + C_{workers} + C_{admin} + C_{other}
\]

Where `R` is application replica count and `P` is `maximumPoolSize` per replica. Add workers, migrations, monitoring, and other clients. This total must stay below the database `max_connections` after subtracting reserved capacity for administration and failover.

For example, 8 replicas each with pool max 20 can open up to 160 connections from that single service alone. Raising a pool from 5 to 20 can worsen database incidents during rollouts or autoscaling.

### Pool Size and Concurrency Limits Are Distinct Concepts

- Pool size bounds concurrent connections.
- Admission control bounds operations allowed into database-critical sections.
- Executors bound worker threads.
- Queues bound waiting work.

Do not allow an unlimited number of requests to queue waiting for connections. Place a semaphore/bulkhead before database-critical sections and return 429/503 when capacity is exhausted.

## 16. Which Timeout Solves What?

| Timeout/Setting | Bounds | Does Not Solve |
|---|---|---|
| Hikari `connectionTimeout` | Wait time to borrow a connection | Transactions holding connections too long |
| JDBC query timeout | Duration of a single statement | Java sleep or HTTP waits inside transactions |
| PostgreSQL `statement_timeout` | Server-side statement duration | Entire transaction duration when no statement is running |
| PostgreSQL `lock_timeout` | Wait time for a lock | Pool connections held due to app waiting |
| Spring transaction timeout | Transaction deadline per integration | Does not guarantee interrupting non-DB blocking calls |
| HTTP client timeout | Remote call wait time | Does not close transactions automatically if code keeps them open |
| Hikari `maxLifetime` | Max age of pool-managed connections | Does not forcibly close currently borrowed connections |
| `leakDetectionThreshold` | Warns on long-held connections | Does not reclaim connections |

Timeouts can be layered across tiers, but must align with the request deadline. Too long a Hikari `connectionTimeout` keeps request threads blocked longer; too short may cause errors on brief database spikes. Tune to SLOs and capacity rather than treating timeouts as a root-cause fix.

### PostgreSQL Statement and Lock Timeouts

Inside a transaction, appropriate statement/lock bounds can be set:

~~~sql
SET LOCAL statement_timeout = '2s';
SET LOCAL lock_timeout = '500ms';
~~~

`SET LOCAL` applies only within the current transaction. It does not limit Java thread sleeps between SQL statements. When using framework transaction timeouts, verify how your driver and transaction manager enforce timeouts in your actual version.

## 17. Using Leak Detection Properly

HikariCP's leak detection threshold helps spot connections held longer than a threshold. In the lab, a three-second threshold and ten-second transaction produce warnings.

Inspect the stack trace to pinpoint where the connection was borrowed. When the connection is returned, Hikari may log that it was returned. This helps distinguish long holds from permanent leaks.

Do not set the threshold too low in production because legitimate queries/transactions may exceed it and create log noise. Set it according to expected connection usage duration and use acquire/usage metrics to watch trends.

Leak detection does not replace `try-with-resources` for raw JDBC or proper transaction management. With Spring `JdbcTemplate`, the framework manages statements/result sets; the application must manage transaction boundaries and any manually created resources.

## 18. Protecting the Application When the Pool Nears Exhaustion

Measures:

- Bound concurrency of DB-dependent operations with a semaphore or bulkhead.
- Use bounded queues and admission control.
- Return overload errors early instead of keeping request threads waiting indefinitely.
- Set aligned request deadlines and connection acquire timeouts.
- Shorten transaction and query durations.
- Stop retrying when pool pending is high.
- Separate pools for different workloads if justified and the database has capacity.
- Reserve connections/capacity for health/administration if architecture requires it.
- Monitor `active`, `idle`, `pending`, acquire latency, timeouts, and transaction age.
- Load shed low-priority workloads before core traffic is impacted.

Splitting pools does not create extra database capacity. Total maximum connections across all pools must still stay within budget.

## 19. Lab Extension: Lock Contention

After reproducing pool starvation via `Thread.sleep`, run a separate experiment to observe lock waits.

Example table creation:

~~~sql
CREATE TABLE pool_lab_counter (
    id BIGINT PRIMARY KEY,
    value BIGINT NOT NULL
);

INSERT INTO pool_lab_counter (id, value)
VALUES (1, 0)
ON CONFLICT (id) DO NOTHING;
~~~

Session A opens a transaction and updates the row while keeping it uncommitted:

~~~sql
BEGIN;
UPDATE pool_lab_counter
SET value = value + 1
WHERE id = 1;

SELECT pg_sleep(8);
COMMIT;
~~~

Session B runs the same `UPDATE` while A holds the row lock. B waits on the lock. If many requests like B share a small pool, connections are held waiting on locks and pool `pending` rises.

This is another cause of pool starvation: connections are busy waiting on database locks rather than the app sleeping in transactions. Use `pg_stat_activity`, `pg_blocking_pids`, and query plans to locate blockers. Never run lock experiments on shared databases or critical data.

## 20. Lab Extension: Multiple Replicas and Total Connection Budget

Run two or more application instances, each with `maximum-pool-size` equal to five. Under full load on every instance, the database can receive total connections equal to replica count times pool size.

Example:

| Replicas | Pool Max | Total Maximum |
|---:|---:|---:|
| 1 | 5 | 5 |
| 2 | 5 | 10 |
| 4 | 5 | 20 |
| 8 | 5 | 40 |

Add connections from migrations, admin tools, monitoring, and other services. When autoscaling adds replicas, connection demand can climb faster than expected. Capacity planning must use total connection budgets, not just one Pod's pool size.

## 21. Hands-On Exercises

1. Run a baseline with one short request and record `active`/`idle`/acquire latency.
2. Configure pool max to five and `connectionTimeout` to one second.
3. Send five requests holding transactions for ten seconds.
4. Send a sixth request and record the timeout.
5. Capture Hikari `active`/`idle`/`pending`/`timeout` while the pool is full.
6. Query `pg_stat_activity` and verify transaction states.
7. Capture a thread dump and locate threads waiting on Hikari connections.
8. Move `Thread.sleep` into an operation outside the transaction.
9. Rerun at the same concurrency and compare metrics.
10. Increase simulated replica count and calculate total database connection budget.
11. Test lock contention separately and distinguish it from application sleeps.
12. Write an automated assertion verifying `pending` returns to 0 after load stops.

### Self-Check Questions

- Why is `SELECT pg_backend_pid()` necessary before `Thread.sleep`?
- Why does PostgreSQL show `idle in transaction` while Hikari `active` remains five?
- If `active=max` yet `pending=0`, can we conclude the pool is failing?
- If `wait_event_type` is `Lock`, what must be investigated?
- Why can increasing `maximumPoolSize` make database behavior worse?
- Does leak detection close connections automatically?
- Does Hikari `connectionTimeout` limit SQL execution time?
- Why should HTTP services not be called inside an open transaction?
- If you must update the database and then emit an event, what problem does an outbox solve?
- How does total connection budget change when replica count doubles?

## 22. Assertions and Lab Completion Criteria

The lab is complete when sufficient evidence is collected:

| Assertion | During Long-Held Transaction | After Fix |
|---|---|---|
| First five requests active concurrently | PASS | May be briefly active |
| Active hits pool max | PASS | Does not stay at max persistently |
| Sixth request waits/times out | PASS | No timeout from pool starvation |
| Pending rises | PASS | Returns to 0 quickly |
| PostgreSQL shows long-open transactions | PASS | No prolonged idle transactions |
| Thread dump shows waiting on Hikari | May PASS while excess request waits | No longer prolonged |
| Connections returned to pool | After transaction completes | After each short DB unit |
| Zero pending after workload ends | PASS after requests finish | PASS |

Record:

- Pool configuration.
- Concurrent request count.
- Hold duration.
- Connection timeout.
- `active`/`idle`/`pending`/`max`.
- Acquire latency and timeout counts.
- PostgreSQL transaction age/state.
- Request latency and HTTP statuses.
- Code changes applied.
- Rerun results.

Do not write only "errors stopped." Preserve before/after measurements proving the new transaction boundary reduced connection hold time.

## 23. Lab Environment Cleanup

After finishing:

- Stop the `pool-lab` profile application.
- Stop PostgreSQL Compose if no longer needed.
- Remove any remaining PowerShell jobs.
- Confirm no lab requests remain holding transactions.
- Never allow `/lab/hold` to be enabled in production profiles.
- Never keep lab credentials in real deployment configurations.

Command to stop the lab database:

~~~sh
docker compose down
~~~

Do not remove volumes if you want to keep lab data for review; delete volumes only when certain the data is no longer needed.

## 24. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling HTTP or sleeping in a transaction | Holds connections while not using the DB | Move I/O outside the transaction |
| Raising pool size immediately | Increases pressure on the database | Measure hold time and total connection budget |
| Checking only database CPU | Misses application-side pool queues | Check Hikari and `pg_stat_activity` |
| Confusing `idle in transaction` with Hikari `idle` | Misdiagnoses connection state | Distinguish the two layers |
| Assuming leak detection reclaims connections | Connections stay held | Fix lifecycle/transaction owner |
| Raising `connectionTimeout` to avoid errors | Request threads wait longer | Align timeouts to SLOs and fix root cause |
| Retrying while pool `pending` is high | Creates more requests waiting for connections | Stop retries and apply admission control |
| Closing connection pool while requests run | Transactions/rollbacks fail | Drain borrowers before closing |
| Checking only one replica | Misses total connection demand | Compute across the entire deployment |
| Allowing unbounded queues before the pool | Latency and thread usage climb | Bounded queues and load shedding |
| Confusing lock waits with pool leaks | Fixes the wrong layer | Use `pg_blocking_pids` and `wait_event` |
| Ignoring self-invocation | `@Transactional` does not run as expected | Invoke through Spring proxy/bean |

## 25. Checklist for Production Services

- [ ] Measure connection acquire latency and connection usage duration.
- [ ] Monitor `active`, `idle`, `pending`, `max`, and timeout counts.
- [ ] Measure transaction duration and count of long transactions.
- [ ] Audit code for HTTP/file/sleep/CPU work inside transactions.
- [ ] Use short, explicit transaction boundaries.
- [ ] Ensure every connection/statement/result set has an owner and cleanup.
- [ ] Set appropriate `statement_timeout` and `lock_timeout` in the database.
- [ ] Align request deadlines and `connectionTimeout` with SLOs.
- [ ] Do not retry when pool pending or database saturation is high.
- [ ] Bound concurrency and queues before the database.
- [ ] Calculate total connection demand across all replicas and workers.
- [ ] Reserve capacity for admin, migrations, and monitoring.
- [ ] Use outbox/idempotency when workflows have side effects outside the database.
- [ ] Alert when pending/acquire latency/transaction age increases.
- [ ] Test starvation, lock contention, and recovery with isolated workloads.

## Conclusion

Connection pool starvation occurs when requests need database connections but connections are held too long or never returned. In the lab, five transactions waiting at the application layer occupied the entire Hikari pool; the sixth request waited until `connectionTimeout` and failed. PostgreSQL showed sessions as `idle in transaction`, while Hikari still counted them as `active` because the application had not returned them.

Combine Hikari metrics, `pg_stat_activity`, and thread dumps to distinguish long transactions, slow queries, lock waits, and connection leaks. The sustainable fix is narrowing transaction boundaries, never holding connections while waiting on HTTP or non-database work, and using outboxes/state machines when coordinating external side effects.

Connection timeouts, leak detection, and pool sizing are bounding or diagnostic tools. They do not replace proper transaction management. Measure connection hold times, bound concurrency/queues, compute total connection budgets across all replicas, and verify with identical before/after workloads.
