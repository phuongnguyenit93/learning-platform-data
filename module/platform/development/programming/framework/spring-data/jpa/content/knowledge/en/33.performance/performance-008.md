# Sizing connection pools for load and connection hold times

A connection pool limits the number of JDBC connections an application process can use concurrently. In Spring Data JPA, the pool does not merely serve individual SQL statements: a transaction can borrow a connection and hold it while executing multiple queries, waiting on locks, or performing other work. Therefore, sizing a pool solely by user count or HTTP thread count often leads to misconfiguration.

This lesson belongs to the **Performance Tuning** chapter of Spring Data JPA, connecting pool sizing with repositories, transaction boundaries, data fetching, and operational measurement. Examples use Spring Boot 3.x, Hibernate 6.x, and HikariCP. Load numbers in the lesson are hypothetical to illustrate calculations, not benchmark results or universal standard configurations for every system.

## 1. What problem does a pool solve?

Establishing a physical database connection incurs network setup, authentication, and session initialization costs. A pool retains connections for reuse while imposing a concurrency bound to avoid pushing unbounded work onto the database.

```mermaid
flowchart LR
    R[Request và job] --> E[Giới hạn đồng thời của ứng dụng]
    E --> Q[Chờ mượn kết nối]
    Q --> P[HikariCP có kích thước hữu hạn]
    P --> T[Transaction và câu SQL]
    T --> D[Database có năng lực hữu hạn]
    T --> B[Hoàn tất và trả kết nối]
    B --> P
```

When using `spring-boot-starter-data-jpa` with standard auto-configuration, Spring Boot brings in HikariCP and prioritizes it if present on the classpath. Pool-specific settings live under `spring.datasource.hikari.*`. If the application declares a `DataSource` manually, uses JNDI, or uses another pool, verify the actual configuration rather than assuming all Hikari properties take effect. [Spring Boot: SQL Databases](https://docs.spring.io/spring-boot/3.5/reference/data/sql.html)

A pool does not give the database extra CPU, IOPS, or lock-processing capacity. A larger pool lets more connections work concurrently, yet if the database is already saturated, that can increase service time and slow every request down. HikariCP's sizing guide emphasizes controlling concurrency rather than handing out one connection per user. [HikariCP: About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing)

## 2. Distinguish four time intervals

| Metric | Measured from where to where? | Meaning when tuning |
| --- | --- | --- |
| Request time | From when app receives work until returning result | End-to-end experience, including non-database time |
| Pool wait time | From requesting a connection until borrowed or failed | Connection contention and connection creation/recovery behavior |
| Connection hold time | From borrowing until returning to the pool | How long one pool slot is occupied |
| SQL time | Statement execution time at the measured layer | Only one possible component inside connection hold time |

Example of a request having:

```text
Chờ pool                       12 ms
SELECT thứ nhất                10 ms
Xử lý Java trong transaction    15 ms
SELECT thứ hai                 20 ms
Chờ khóa rồi UPDATE             40 ms
Commit và trả kết nối            5 ms
Gọi dịch vụ khác ngoài DB        80 ms
```

If both SELECTs and the UPDATE use the same borrow, connection hold time is roughly `10 + 15 + 20 + 40 + 5 = 90 ms`. Pool wait time of `12 ms` is not part of the time occupying the slot. Total HTTP time also includes other parts, so do not use it as a substitute for connection hold time.

Conversely, a very fast SQL query does not prove the connection was returned quickly. If a transaction executes a SELECT and then waits on an external API for 800 ms, the borrowed connection may remain held throughout that wait.

### 2.1. A transaction does not always borrow on the first line

When physical connections are acquired and released depends on the transaction manager, Hibernate's connection-handling mode, transaction type, and driver/provider settings. Lazy acquisition may occur; early acquisition may also be needed to prepare a transaction. Do not equate the lifetime of an `EntityManager` with the hold duration of a physical connection. [Hibernate ORM: Connection handling](https://docs.hibernate.org/orm/6.6/userguide/html_single/#transactions-connection-handling)

Therefore, pool metrics on connection usage time are a more direct input than timing only the `@Transactional` method. Measuring both helps uncover discrepancies, yet never assume they are always equal.

### 2.2. SQL statement count is not borrow count

A request running six SQL statements inside the same transaction may borrow only one connection. A request opening three sequential transactions may borrow three times. A flow using nested independent transactions or multiple data sources can hold multiple connections simultaneously.

When estimating demand, use **connection borrow count**, not mechanically multiplying RPS by SQL count. At the same time, if one borrow contains many SQLs, their total duration and any waits inside that borrow still impact the pool directly.

## 3. Estimating from load and connection hold time

During a steady-state interval, Little's Law on averages can be applied:

```text
L = λ × W
```

Where:

- `L`: average number of connections currently borrowed.
- `λ`: completed borrows per second in steady state.
- `W`: average connection hold time, in seconds.

For example, with `λ = 160 borrows/sec` and `W = 0.040 sec`:

```text
L = 160 × 0,040 = 6,4 kết nối đang được mượn trung bình
```

This is **average** demand, not a conclusion that a pool of 7 connections guarantees zero waiting for every request. Traffic has bursts, hold times have long-tail distributions, jobs may run concurrently, and the database can slow down as concurrency rises.

### 3.1. Moving from application RPS to borrows

Suppose a replica receives 200 requests/second:

- 70% of requests access the database.
- Each database-accessing request averages 1.2 borrows.
- Each borrow holds a connection for an average of 35 ms.

Then:

```text
λ = 200 × 0,70 × 1,2 = 168 lượt mượn/giây
L = 168 × 0,035 = 5,88 kết nối
```

You can use a target average utilization to pick an initial candidate. For example, assuming room for variance and picking `u = 0.75`:

```text
P_ứng_viên = ceil(L / u)
           = ceil(5,88 / 0,75)
           = 8
```

`u = 0.75` is an example assumption, not a universal threshold or p99 guarantee. Pool 8 is only a candidate to test under representative load and check against the database budget.

### 3.2. Rising hold time can break every assumption

If under the same load `W` rises from 35 ms to 150 ms:

```text
L = 168 × 0,150 = 25,2 kết nối
```

A pool of 8 will develop significant queueing if this persists. However, raising the pool to 26 or 34 will not necessarily solve it: the cause may be locks, unindexed queries, or an external API called inside the transaction. Adding concurrency can push `W` up further.

Conversely, reducing `W` to 20 ms by fixing N+1 queries and narrowing transactions:

```text
L = 168 × 0,020 = 3,36 kết nối
```

Serving capacity can improve without provisioning extra connections.

### 3.3. What must not be inferred from the formula

Do not plug p99 into average `W` and call the result average demand under Little's Law. Percentiles and averages have different meanings; p95/p99 remain vital for evaluating slow tails and wait risk, yet must not be mixed arbitrarily into the formula.

If the system is overloaded, completion rate falls below arrival rate and queues grow continuously, so calculating from completed throughput can mask unserved demand. Measure offered load, completed load, error counts, and backlog together.

With multiple workload classes, estimate the total using:

```text
L_tổng = λ_web × W_web + λ_job × W_job + λ_khác × W_khác
```

A job running only a few times per second yet holding connections for several seconds can still occupy most of the pool. Application-wide averages easily hide interactive requests being blocked by long jobs.

## 4. Budgets must be calculated across the entire deployment

`maximumPoolSize` is the limit of one pool in one process. The database sees the sum of multiple replicas, multiple services, batch jobs, admin tools, and other connections.

A simple constraint is:

```text
Σ (số_instance_cực_đại_i × pool_tối_đa_i)
+ kết_nối_của_job_và_công_cụ
+ phần_dự_phòng
≤ giới_hạn_kết_nối_được_phân_bổ
```

Hypothetical example:

| Item | Connection count |
| --- | ---: |
| Agreed total database budget | 180 |
| Admin and operational reserve | 20 |
| Other services | 60 |
| Remaining for e-learning service | 100 |

The e-learning service can scale up to 8 replicas; during rolling deployments, at most 2 extra old/new replicas coexist. A job pool uses up to 12 connections. Choosing a web pool of 8 gives:

```text
10 replica × 8 + 12 cho job = 92
```

That stays within the service's 100 budget with 8 spare connections in that allocation. If you only calculated for 3 normal-traffic replicas, the config can look safe and fail immediately during autoscale or rollout.

The database's connection acceptance limit and the SQL concurrency where performance stays healthy are two different things. A budget of 180 does not mean 180 heavy concurrent queries are optimal. You still must inspect CPU, I/O, memory, locks, and database latency when all pools operate together.

Read replicas have separate budgets; each data source must be counted toward the exact target it connects to. If a proxy or database-side pooling layer sits in between, distinguish client connections from app to proxy versus backend connections from proxy to database. Do not sum or ignore layers simply because all of them are called connections.

## 5. Configuring HikariCP by parameter meaning

HikariCP properties in the examples use milliseconds for numeric duration values. Do not confuse `1000` with 1000 seconds, and do not assume other pools share the exact same property names or units.

| Spring Boot property | Role |
| --- | --- |
| `maximum-pool-size` | Cap on total connections in the pool, both borrowed and idle |
| `minimum-idle` | Idle connection count the pool tries to maintain within total cap |
| `connection-timeout` | Time a caller waits to borrow a connection before failing |
| `validation-timeout` | Time limit to validate whether a connection is alive; must be less than `connection-timeout` |
| `idle-timeout` | Policy to retire excess idle connections when `minimum-idle` is below max pool |
| `max-lifetime` | Connection lifetime policy for pool lifecycle replacement |
| `keepalive-time` | Periodic check keeping idle connections alive, less than `max-lifetime` |
| `leak-detection-threshold` | Threshold to log when a connection is held long, for diagnosis |

These are features documented in HikariCP's configuration guide. They serve distinct purposes; tweaking one timeout does not replace choosing the right pool size. [HikariCP: Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby)

### 5.1. Starting configuration for the illustrative scenario

Suppose we verified:

- Web pool of 8 fits the load estimate and deployment-wide budget above.
- Infrastructure enforces a 30-minute connection lifetime; idle-connection policy was checked so a 2-minute keepalive interval fits.
- Request processing deadline is 4 seconds; waiting up to 1 second for the pool is an accepted portion of the wait budget.

A candidate configuration is:

```yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      pool-name: learning-jpa
      maximum-pool-size: 8
      minimum-idle: 8
      connection-timeout: 1000
      validation-timeout: 500
      max-lifetime: 1500000
      keepalive-time: 120000
  jpa:
    open-in-view: false
```

`1500000 ms` equals 25 minutes, below the assumed 30-minute limit. Values are chosen for a specific scenario, not claims about defaults across all HikariCP versions. Verify the version managed by Spring Boot and the effective configuration in your deployment environment.

`open-in-view: false` forces the service layer to fetch all needed data before returning DTOs instead of letting lazy loading fire unexpectedly during response rendering. Turning it off can surface lazy accesses outside transactions; design matching fetch plans/projections rather than flipping the flag back or ignoring errors.

### 5.2. Fixed-size pool vs elastic pool

The example sets `minimum-idle` equal to `maximum-pool-size`, choosing a fixed-size pool. HikariCP still needs time to create or replace connections; this does not guarantee 8 valid connections are instantly available if the database is unreachable.

Under load, `idle` can drop to 0 even with `minimum-idle = 8`, because connections are borrowed and the total reached the cap of 8. `minimum-idle` does not ask the pool to create 8 extra idle connections on top of borrowed ones.

If there is a reason to shrink to a lower level during low load, you can test another option:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 8
      minimum-idle: 2
      idle-timeout: 600000
```

This is an alternative to the fixed option, not something to paste on top of the previous config without evaluation. It can save idle connections, yet requires checking extra connection-creation latency when bursts arrive. Simultaneous startups or autoscaling multiple replicas can also cause a large wave of new connections.

In a fixed pool with minimum equal to maximum, do not adjust `idle-timeout` expecting it to shrink the pool to 0. Understand the condition under which that policy applies.

### 5.3. Connection lifetime is not a transaction time limit

`max-lifetime` replaces old connections per pool policy. It is not a timer that forcibly kills a connection currently used by the application. A transaction holding a connection too long still must be diagnosed at the transaction, query, or application layer.

`keepalive-time` mainly affects idle connections. It does not rescue a stuck query, replace query timeouts, or substitute for TCP/driver policies needed during network failures. Lifetime and keepalive settings must align with both the database and network layer, not be derived solely from an RPS number.

Do not blindly add `connection-test-query: SELECT 1` for every modern driver. For drivers supporting JDBC validation, HikariCP guides typically favor the driver's standard mechanism. Each extra test query also carries cost and must be justified.

## 6. Setting timeouts according to an end-to-end budget

Different timeouts do not replace one another:

| Timeout or limit | Relevant work |
| --- | --- |
| Hikari `connection-timeout` | Waiting to acquire a connection from the pool |
| Driver connect timeout | Establishing a new physical connection |
| Driver socket/read timeout | Network I/O per driver semantics |
| Query/statement timeout | Statement execution per JPA/JDBC/database mechanism used |
| Lock timeout | Waiting on locks in the database |
| Transaction timeout | Transaction scope per transaction manager and supporting resources |
| Request deadline | Total business duration allowed from caller's perspective |

Example 4-second deadline roughly budgeted as:

```text
Chờ pool tối đa                 1,0 giây
Ngân sách thao tác database     2,0 giây
Xử lý và tạo response           0,5 giây
Khoảng dự phòng                 0,5 giây
```

This is a design budget, not a guarantee that setting a single property enforces the entire limit. Accuracy, query cancellation, and timeout applicability depend on the driver, database, and transaction manager. Test real failure scenarios in a test environment.

Increasing `connection-timeout` does not create extra processing capacity. It usually only lets requests wait longer. If the caller already gave up after 4 seconds yet the application lets threads wait 30 seconds for the pool, the system can keep piling up worthless work.

Conversely, timeouts too tight relative to normal jitter can increase errors and retries. Unbounded immediate retries feed extra load back into an already-saturated pool. Retry only at appropriate boundaries, with bounds and aligned with business idempotency; never loop infinitely inside a failed transaction.

## 7. Measuring the right pool signals

With Spring Boot Actuator and Micrometer configured, data sources expose `jdbc.connections.*` gauges; HikariCP also exposes its own meters prefixed with `hikaricp`. Verify exact tag and meter names on your running version. [Spring Boot: DataSource Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html#actuator.metrics.supported.jdbc)

| Common Hikari meter | How to read |
| --- | --- |
| `hikaricp.connections.active` | Connections currently borrowed |
| `hikaricp.connections.idle` | Available connections not currently borrowed |
| `hikaricp.connections.pending` | Threads currently waiting for a connection |
| `hikaricp.connections.max` | Pool size limit |
| `hikaricp.connections.acquire` | Timer for connection acquisition time |
| `hikaricp.connections.usage` | Timer for connection hold time |
| `hikaricp.connections.creation` | Timer for creating new connections |
| `hikaricp.connections.timeout` | Counter of connection-acquire waits that timed out |

These timers and gauges are registered by HikariCP with the `pool` tag. The usage meter measures connection usage time; it is not an isolated measurement of SQL time alone. [HikariCP: MicrometerMetricsTracker](https://raw.githubusercontent.com/brettwooldridge/HikariCP/HikariCP-5.1.0/src/main/java/com/zaxxer/hikari/metrics/micrometer/MicrometerMetricsTracker.java)

### 7.1. Reading meters via Actuator

In a controlled environment, you can expose needed endpoints on a secured management port:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics
```

Illustrative requests:

```http
GET /actuator/metrics
GET /actuator/metrics/hikaricp.connections.active?tag=pool:learning-jpa
GET /actuator/metrics/hikaricp.connections.pending?tag=pool:learning-jpa
GET /actuator/metrics/hikaricp.connections.usage?tag=pool:learning-jpa
GET /actuator/metrics/hikaricp.connections.acquire?tag=pool:learning-jpa
```

Check `availableTags` if the pool has a different name. With multiple data sources, do not combine meters from read pools, write pools, and job pools into one number to size each individual pool.

### 7.2. Computing average hold time over a window

When a timer reports total time and total count, take deltas between two scrapes:

```text
W_trung_bình = ΔTOTAL_TIME / ΔCOUNT
λ_hoàn_tất   = ΔCOUNT / Δthời_gian_quan_sát
```

For example, over 60 seconds, the usage timer increases by 10,080 completions and 352.8 seconds of total usage:

```text
λ = 10.080 / 60 = 168 lượt/giây
W = 352,8 / 10.080 = 0,035 giây = 35 ms
```

Read the meter's `baseUnit` and normalize units before calculating. If the process restarted or counters reset during the window, re-handle the series; never treat a negative delta as valid.

When aggregating across replicas, the weighted mean is `total time / total count`. Do not take an unweighted average of replica means that carry very different traffic volumes. Also do not average p99 values and call it system-wide p99; aggregating distributions requires histograms and a compatible registry.

### 7.3. Timers do not replace observing stuck connections

A borrow that has not yet returned its connection has no completion time recorded in the usage timer in the normal way. Thus, when connections are held very long, averages of recently completed borrows can still look fine.

Combine at least these signals:

- Active, idle, pending, and timeout metrics of the pool.
- Acquire/usage distributions and work completion rate.
- Transaction duration and slow SQL queries.
- CPU, I/O, waits, and locks in the database.
- Application thread dumps or traces when abnormal connection holds appear.

Hikari's `active` means currently borrowed by the application, not that the database is actively executing SQL on CPU. A connection remains active in the pool while the database backend waits for the application's next operation.

## 8. Shorten hold times before increasing pool size

A common read path that holds connections too long fetches an entity, makes an HTTP call, and builds a response inside the same transaction:

```java
@Transactional(readOnly = true)
public CoursePage view(Long id) {
    CourseSnapshot course = courses.findSnapshot(id).orElseThrow();
    CatalogDetails details = catalogClient.fetch(course.catalogKey());
    return new CoursePage(course, details);
}
```

Once the first query borrows a connection, the HTTP call can stretch the transaction's resource hold. `readOnly = true` does not mean the connection is returned right after every SELECT, and does not pull the HTTP call out of the transactional method's scope.

For a screen needing only read data and supplementary catalog info, materialize the DTO in a short transaction, finish it, and only then call HTTP. Assume entity `Course` already maps three properties `id`, `title`, and `catalogKey`. Records used in the example reside in package `com.example.learning`, each public record in its corresponding file:

```java
package com.example.learning;

public record CourseSnapshot(Long id, String title, String catalogKey) {
}
```

```java
package com.example.learning;

public record CatalogDetails(String label) {
}
```

```java
package com.example.learning;

public record CoursePage(CourseSnapshot course, CatalogDetails details) {
}
```

Repository returns the DTO directly instead of having the facade traverse lazy associations:

```java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.Optional;

public interface CourseRepository extends JpaRepository<Course, Long> {
    @Query("""
        select new com.example.learning.CourseSnapshot(
            c.id, c.title, c.catalogKey
        )
        from Course c
        where c.id = :id
        """)
    Optional<CourseSnapshot> findSnapshot(@Param("id") Long id);
}
```

The following classes sit in the same package as the DTOs and entity; framework imports are shown to make boundaries clear:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseSnapshotReader {
    private final CourseRepository courses;

    public CourseSnapshotReader(CourseRepository courses) {
        this.courses = courses;
    }

    @Transactional(readOnly = true)
    public CourseSnapshot load(Long id) {
        return courses.findSnapshot(id).orElseThrow();
    }
}
```

Catalog client is a bean whose implementation calls the external service with its own timeout:

```java
public interface CatalogClient {
    CatalogDetails fetch(String catalogKey);
}
```

Screen-reading facade refuses an already-active wrapping transaction:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CoursePageService {
    private final CourseSnapshotReader reader;
    private final CatalogClient catalogClient;

    public CoursePageService(CourseSnapshotReader reader,
                             CatalogClient catalogClient) {
        this.reader = reader;
        this.catalogClient = catalogClient;
    }

    @Transactional(propagation = Propagation.NEVER)
    public CoursePage view(Long id) {
        CourseSnapshot course = reader.load(id);
        CatalogDetails details = catalogClient.fetch(course.catalogKey());
        return new CoursePage(course, details);
    }
}
```

`NEVER` on the facade is an explicit choice of the example: if anyone calls it inside an active transaction through the Spring proxy, the call is rejected. Reader is a separate bean, so it opens its own read transaction when called by the facade, completes the transaction, and returns the DTO before HTTP begins.

If you merely remove the annotation from the facade while the caller already has an outer transaction, the reader with default propagation would still join that transaction. Then the HTTP call remains inside the outer transaction's scope and the goal of shortening hold time is missed. Splitting into two internal methods on the same object also fails to create proper proxy boundaries.

Do not apply `NEVER` to every service. This is the contract of a specific screen-read path. For write business flows requiring atomicity across multiple database operations, maintain the right business boundary. Splitting a transaction to reduce hold time can change consistency; determine snapshot freshness requirements and how to re-verify data if a write step follows.

If SQL takes around 20 ms while catalog takes 800 ms, moving HTTP outside can substantially reduce connection hold time on the read path. Still, the confirming signal remains the usage timer and actual behavior, not treating these two illustrative numbers as measured results.

### 8.1. Other things to look for inside hold time

- N+1 causes a single borrow to contain many sequential round trips; fix fetch plans or projections for actually needed data.
- Lock waits from hot rows; adding connections does not fix contention on the same resource.
- Heavy CPU processing or sleeps inside a transaction after touching the database.
- Streaming from a repository followed by slow processing; streams and transactions can hold resources until closed or finished.
- Writing large responses or exporting files to slow clients while the transaction stays open.
- Overly large batch transactions causing long flushes/commits or long lock holds.

`flush()` pushes changes to the database; `clear()` detaches entities from the persistence context. Neither means commit, and neither is a normal way to release the current transaction's connection. Never manually unwrap and close a connection managed by JPA/the transaction manager just to drop active counts.

When using streams, close resources and keep appropriate read boundaries; if processing takes long, consider reading finite batches and ending transactions between batches. That requires re-evaluating consistency and error resumability, while avoiding loading entire datasets into the heap merely to release connections early.

### 8.2. `REQUIRES_NEW` can require extra connections

Suppose 8 threads are all holding outer transaction connections in a pool of 8. Each thread then calls a `REQUIRES_NEW` operation needing a second connection. All of them can stall even though no individual transaction runs heavy SQL.

Spring notes that the outer transaction holds its resource while the independent inner transaction acquires its own; this can cause pool exhaustion and circular waiting at resource allocation. [Spring Framework: Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html)

First review why an independent transaction is needed, caller concurrency, and resource hold scopes. Growing the pool can let some scenarios progress, yet it is not a performance formula and does not solve database lock deadlocks. Never assume one thread always uses at most one connection.

## 9. Verifying with comparable load tests

A test calling one repository method a few times on H2 does not represent pool behavior under many competing transactions on an operational database. The goal is finding a configuration region that meets throughput and latency requirements without exceeding resource budgets.

### 9.1. Preparing representative workloads

Hold application version, schema, indexes, data volume, and resources constant when comparing pool sizes. Workloads should reflect:

- Read/write ratio, database-touching request ratio, and borrows per request.
- Skewed hot courses or records rather than unrealistically uniform distribution.
- Real query plans, SQL counts per business action, caches, and page sizes.
- Background jobs, batches, and other services sharing the database.
- Replica topology, rollouts, and losing a replica.

Warm up until metrics stabilize, then run long enough to observe GC, connection lifecycles, and relevant traffic waves. Never compare a cold-cache run against a warm-cache run and attribute differences to the pool.

### 9.2. Varying candidates within calculated limits

In the example needing 5.88 connections on average and budgeted up to 8 per replica, you can test candidates 4, 6, and 8. Pool 4 may be too small for target load; pool 6 runs at very high average utilization; pool 8 leaves more headroom. Those are hypotheses to test, not pre-proven benchmark outcomes.

Do not deploy pool 12 across the whole fleet if `10 × 12 + 12 = 132` already exceeds the service's budget of 100. You may study database capacity in a dedicated isolated environment, yet results do not grant permission to exceed real deployment limits.

Collect simultaneously:

| Group | Metrics to cross-check |
| --- | --- |
| Business outcomes | Success throughput, errors, p95/p99 per endpoint |
| Pool | Active, pending, acquire/usage, timeouts, creation |
| Transaction/query | Hold time, SQL counts, slow queries, rollbacks, lock waits |
| Database | CPU, I/O, memory, session count, waits, and connection limits |
| Application | CPU, heap/GC, thread/executor queues, in-flight requests |

If raising pool size reduces acquire wait yet slows SQL, pushes p99 up, and fails to increase throughput, overall outcome is worse. Conversely, active occasionally hitting maximum does not prove misconfiguration if queues stay short and SLOs are met.

### 9.3. Testing adverse scenarios and recovery

Besides steady load, test bursts, slow queries/locks, simultaneous job starts, transient inability of the database to open new connections, and autoscale/rolling deployments. Observe both failure and recovery: do queues drain, do connections recreate, and do retries trigger another load wave?

Load generators must also record full queueing/wait time. If a generator throttles itself when the system slows down, offered RPS drops without reports showing missed demand. Always compare target offered load against actual delivered load and completed work.

After picking a candidate, roll out carefully and monitor the exact same metric set. Never automatically raise pool size indefinitely just because pending rises; that can form positive feedback slowing the database, lengthening hold times, and driving pending up even more.

## 10. Read symptoms before changing configuration

| Symptom | Possibilities to inspect | Next decision |
| --- | --- | --- |
| Active near max, sustained pending, database has spare capacity | Pool may be too small or one workload holds most slots | Measure usage per flow, check budget before testing an increase |
| Active near max, DB CPU/I/O or locks saturated | Bottleneck is serving capacity or data contention | Fix queries/indexes/transactions, shed load; do not just add connections |
| Active high yet DB executes little SQL | Application holds connections while doing other work | Trace transactions, outbound calls, streams, and resource-holding threads |
| Pending high yet total connections below max | Connection creation/validation is slow or failing | Check network, driver, auth, DB limits, and creation timer |
| Errors appear during rollout or autoscale | Total pool exceeds budget or connection-creation storm | Account for overlapping replicas, surge limits, and startup rate |
| Pool timeouts after job starts | Jobs and requests compete for the same resource | Limit job concurrency or split pools with explicit budgets |
| Connections break after several minutes | Network and DB idle/lifetime policies mismatch | Align max lifetime, keepalive, driver, and network settings |
| Bad p99 despite low average hold time | Bursts, very long outlier holds, or hot-row locks | Inspect distributions and traces, not averages alone |

### 10.1. Suspected-leak logs are not a reclamation command

You can temporarily enable `leak-detection-threshold`, such as 5000 ms, during diagnosis when that threshold suits the workload. The log only indicates a connection was held long and supplies stack context to trace it; it does not fix leaks or forcibly close transactions.

A legitimate job running longer than the threshold can also emit logs. Therefore, distinguish intentional long holds, hung queries, and genuinely unclosed resources. Do not raise the threshold just to silence logs before understanding the cause, nor assume every log is a real leak.

### 10.2. Pools and concurrency limits must work together

If an application accepts thousands of concurrent tasks while the pool serves only a small number, the rest still consume resources waiting. Pools do not replace in-flight request limits, bounded executor queues, or load shedding.

Virtual threads can cut thread-waiting overhead, yet create zero extra database capacity. Similarly, separating web and job pools isolates application-level contention somewhat, yet total connections and total work still hit the same database if both pools share the same target.

Bound job concurrency by each task's real connection demand. If a job runs nested independent transactions or touches multiple data sources, safe worker count is not simply allocated connections divided by one.

## 11. Configuration workflow for a service

1. Identify workloads and latency/throughput requirements; separate web, batch, and distinct read/write paths.
2. Measure borrows and hold times while finding slow SQL, N+1, and work that does not belong inside transactions.
3. Estimate average demand and use it to select candidates capable of absorbing variance.
4. Apply the total budget across max replicas, rollouts, jobs, and co-resident services.
5. Choose timeouts, lifetimes, and keepalive policies aligned with deadlines and known infrastructure limits.
6. Measure under representative load, watching both application and database, then pick the compliant configuration region.
7. Re-evaluate when workloads, queries, replica counts, database types, or infrastructure traits change.

## 12. Practice exercises

1. A replica receives 300 requests/sec, 80% touch the database, and each such request averages 1 borrow lasting 25 ms. Calculate average borrowed connections and explain why the result is not the final maximum pool size.
2. Under the same workload, hold time rises to 100 ms after adding an HTTP call inside the transaction. Compare demand before and after, then propose a transaction-boundary change.
3. The database allocates 90 connections to the service; the service has up to 6 replicas plus 2 surge replicas, and jobs use 10. Calculate the per-replica pool ceiling before subtracting extra reserve.
4. Active hits max for 2 seconds during a burst yet pending drops quickly to 0 and SLOs hold. List the data needed before deciding whether to increase the pool.
5. Average usage stays low while active does not drop and pending rises. Explain why a timer tracking completed borrows can miss the ongoing issue.

When presenting a configuration, state the load used for estimation, measured hold times, deployment-wide connection budget, and how latency under load was verified. A `maximum-pool-size` number only makes sense together with those conditions.
