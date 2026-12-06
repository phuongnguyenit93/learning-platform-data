# Sizing Connection Pools Based on Database Processing Capacity

A connection pool controls how many tasks in an application can hold database connections concurrently. Enlarging the pool can reduce wait time for acquiring a connection, yet it can also push too much work onto the database, slowing queries and ultimately raising latency for every request.

This lesson belongs to the **Performance** chapter of the **MYBATIS** module. The goal is to size pools from connection hold time, the concurrency level the database handles effectively, and total running instances. MyBatis uses the configured datasource/JDBC; it does not turn a larger pool into greater database processing capacity.

## 1. Pools Bound Concurrency; They Do Not Add Capacity

A data-access system has at least two places where waiting occurs:

```text
Application task
  -> wait for connection in pool
  -> hold connection
  -> wait/execute at database
  -> return connection
```

A small pool can make tasks wait on the application side. A large pool can shift the queue to the database, where tasks also compete for CPU, I/O, memory, locks, and transaction logs.

If a database processes efficiently up to a certain concurrency level, exceeding it can leave throughput flat while p95, lock waits, and connection hold times climb noticeably.

Therefore, the goal is not forcing pending counts to zero at all costs. The goal is meeting target throughput and latency within resource budgets, with controlled overload behavior.

## 2. Distinguish Commonly Confused Numbers

| Number | Meaning | Not Equivalent To |
| --- | --- | --- |
| Database connection limit | Maximum connections allowed by server configuration | Number of heavy queries running well simultaneously |
| `maximumPoolSize` | Connection ceiling of one pool | Total budget of the entire system |
| `minimumIdle` | Idle connections the pool tries to maintain per its mechanism | Number of queries always running in parallel |
| Active/borrowed connections | Connections currently held by tasks | Every connection actively using database CPU |
| Pending/waiting tasks | Tasks waiting to borrow a connection | Proof that the pool must be enlarged |
| HTTP thread count | Web-layer capacity to accept/run tasks | Exact number of connections needed |

An active connection may be waiting on a lock, waiting on network, or held by the application while calling another service. Reading active metrics without looking inside the work easily leads to wrong decisions.

Open connections also differ from concurrent queries: idle connections usually run no queries, yet still consume server resources and connection budget.

## 3. Connection Lifecycle in a MyBatis Application

In plain MyBatis, `SqlSession` manages a scope of work with an executor and transaction. Creating a session does not necessarily borrow a JDBC connection immediately; a connection is typically acquired when execution actually needs the database, depending on the transaction factory and datasource.

Once acquired, hold time depends on session/transaction scope and relevant settings. With MyBatis-Spring, sessions and connections are typically bound to Spring-managed transactions.

Situations that increase hold time:

- Transactions spanning many queries or updates.
- Nested selects / N+1 prolonging a use case.
- Slow cursor iteration while the ResultSet stays open.
- Large batches or slow commits.
- Lock waits inside the database.
- HTTP calls, file reads, or other waits after acquiring a connection but before ending the transaction.

Datasource proxies, lazy connection acquisition mechanisms, or transaction manager settings can shift exact timing. Measure actual borrow/return timestamps rather than guessing from lines of code in a method.

Never share one plain `SqlSession` across threads to “save connections”. Spring's `SqlSessionTemplate` coordinates differently, yet each concurrent transaction still follows actual connection demand.

## 4. Use Connection Hold Time to Estimate Average Demand

In steady state, Little's Law gives the relationship:

```text
Average connections held
  ≈ rate of connection usage sessions
    × average hold duration per use
```

If each request uses one connection lease, arrival rate is 60 requests/second, and average hold time is 80 ms:

```text
60 × 0.080 = 4.8 connections on average
```

This is an average estimate, not a conclusion to “set pool size to 5”. Bursts, long-tail distributions, concurrency, latency targets, and database capacity still need checking.

Also do not replace 80 ms with a single SQL duration if the transaction holds the connection for 250 ms. The quantity needed is the time the connection is occupied by the task, including internal waits.

If one request uses multiple leases or multiple pools, count the corresponding leases. You can look at total connection-seconds held per request, then break it down per pool/database to build a budget.

Do not mechanically multiply peak rate by p95 and call it Little's Law. That relationship uses averages under steady-state assumptions; percentiles and bursts must be evaluated separately through load testing.

## 5. Why Enlarging the Pool Can Make Things Worse

Suppose the database is already near its efficient processing limit. Increasing connections allows more concurrent queries:

```text
concurrency rises
  -> CPU/I/O/lock contention rises
  -> each operation takes longer
  -> connections stay held longer
  -> pool stays full and wait queues grow
```

This feedback loop explains why doubling the pool does not double throughput. In some cases throughput drops because too many tasks contend.

Distinguish three situations:

| Observation | Hypothesis to Test |
| --- | --- |
| Pool has pending waits, database has headroom, SQL is stable | Pool may be throttling useful concurrency |
| Pool has pending waits, database CPU/I/O/locks are already high | Enlarging pool may push more work into an overloaded server |
| Pool active count is high, database shows low activity | Connections may be held long outside SQL, waiting on external systems, or leaked |

These are investigative directions, not rules decided from a single metric. Low database CPU with high I/O or lock waits can still be the bottleneck.

## 6. Budget Across All Instances and All Pools

`maximumPoolSize` is normally the limit of one pool in one instance. The total must cover:

- All replicas of the service.
- Read/write datasources or other pools sharing the same server budget.
- Batch jobs, schedulers, migrations, and operational tools.
- Other services sharing the same database.
- Reserve connections for diagnostics and administration.
- Temporary extra instances during rolling deployments or autoscaling.

### Illustrative Budget Example

Suppose load testing and observation show the database meets targets around 30 concurrent access tasks for the workload under study. The team reserves 10 slots for other jobs and headroom, leaving a budget of 20 for the API service.

```text
3 replicas × max pool 6 = 18
```

This configuration stays within the illustrative budget at 3 replicas. If autoscaling scales out to 5:

```text
5 × 6 = 30
```

The API service has exceeded its budget of 20. The team must consider smaller pools based on maximum replica count, service-level concurrency limits, or another allocation plan.

Even if the database allows 100 connections, that does not erase the observed effective processing limit. Conversely, the active concurrency budget and open-connection limit are two constraints that must both be satisfied, especially if pools keep many idle connections.

When read replicas are independent servers, budget per target server and its workload. Never sum all datasources and assume they share one server capacity if the architecture separates them.

## 7. What to Measure Before Changing Size?

### Pool Side

- In-use, idle, total connections, and configured ceiling.
- Number of waiting tasks.
- Connection borrow wait time distribution.
- Connection hold duration.
- Timeouts, connection creation errors, and connection churn rate.

### Application/MyBatis Side

- Traffic rate, transaction count, and queries per request.
- Service, mapper, batch flush, and commit durations.
- Cursors or lazy loads extending/escaping expected scopes.
- Concurrent request count and admission queues.
- Time spent calling external systems inside transactions.

### Database Side

- Active queries, waiting queries, and wait types.
- CPU, I/O, memory, and transaction logs.
- Lock waits, deadlocks, and long-running transactions.
- Critical SQL plans and rows/data read.
- Connections broken down by application/role if distinguishable.

Align measurements over the same time windows and representative traces. A pool chart from one minute and a database chart from another do not prove causality.

## 8. Shorten Hold Times Before Enlarging the Pool

Example worth reviewing:

```java
@Transactional
public Receipt placeOrder(OrderCommand command) {
    orderMapper.insert(command.toOrder());
    PaymentResult result = paymentClient.charge(command.payment());
    orderMapper.updatePaymentResult(command.orderId(), result.status());
    return createReceipt(command, result);
}
```

Once the first mapper acquires a connection, the payment call can keep the transaction and connection open during network waits. Increasing the pool can mask the problem at low load yet does not solve hold times or cross-system consistency.

Redesign must reflect business semantics, such as intermediate statuses, idempotency, or an appropriate event workflow. Do not simply pull the call out of the transaction while ignoring the case where payment succeeds yet saving the order fails.

Other improvements can include:

- Fixing SQL that reads too much or waits needlessly on locks.
- Batching queries to eliminate N+1.
- Bounding cursor data and iteration duration.
- Splitting batch transaction scopes when business rules allow.
- Constructing DTOs and completing required data reads before leaving the access scope.
- Closing sessions/cursors along every normal and error exit path.

If hold duration halves at the same traffic, average connection demand can also drop significantly. That is usually a more sustainable win than simply opening more connections.

## 9. Illustrative Configuration With Spring Boot and HikariCP

For an application actually using HikariCP via Spring Boot datasource configuration:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 6
      minimum-idle: 2
      connection-timeout: 1000
```

Values illustrate a budgeted experiment; they are not universal recommendations for every MyBatis application.

- `maximum-pool-size` caps total connections in the pool.
- `minimum-idle` specifies the idle connection target per pool mechanics.
- `connection-timeout` here is in milliseconds and limits connection wait per HikariCP mechanics.

A project with manually constructed datasources or multiple datasources may not bind this prefix to every pool. Verify that configuration actually binds to the datasource used by `SqlSessionFactory`.

Do not apply Hikari property names to other pool implementations as if they share the same API. Also do not set pool size equal to web thread count merely because both settings live on the server side.

### Connection Timeout Is Not Query Timeout

| Limit Type | Work Scope Covered |
| --- | --- |
| Connection wait | Task not yet granted a connection |
| Statement/query timeout | JDBC/SQL operation as supported by the driver |
| Transaction timeout | Transaction scope per framework and enforcement mechanism |
| Network/socket timeout | Network I/O waits per driver |
| Request deadline | End-to-end budget at application/infrastructure layers |

These must align with latency budgets, yet they do not guarantee summing into an exact timing formula. Drivers may incur query-cancellation delays or differing semantics. Test how timeouts propagate and release resources.

Increasing timeouts only lets queues live longer when the cause is sustained overload. It creates no extra throughput.

## 10. Load Test to Find the Effective Operating Region

A practical process:

1. Choose a representative workload covering read/write ratios and key heavy queries.
2. Keep data, SQL, driver, replica count, and environment stable.
3. Try several pool sizes within the established budget.
4. Increase load in a controlled manner per configuration.
5. Track throughput, p50/p95/p99, timeouts, pool waits, and server waits.
6. Identify the region before raising concurrency only raises latency without commensurate throughput gains.
7. Pick a configuration with headroom for variance and operational tasks.

Results may look like:

```text
Small pool:      throughput throttled, connection waits climb.
Right-sized:     meets targets, server stable, tail latency acceptable.
Oversized pool:  added contention, p95 rises, throughput barely improves.
```

This is a pattern to verify, not a law stating every workload has the same sweet spot.

Tests must record actual task wait times. If a load generator slows down automatically when the system slows and does not report that model clearly, measurements can hide overload at a fixed arrival rate.

Do not test only lightweight SELECTs and apply the result to lock-heavy writes or large reporting jobs. Database capacity depends on workload, not just core count or connection count.

## 11. Protect Against Bursts and Long-Running Tasks

A pool is a bound, not a complete overload strategy. When too many requests arrive, unbounded queues at the application layer can exhaust threads, memory, and deadline budgets.

Consider:

- Concurrency limits for heavy tasks.
- Queues with bounded size and appropriate wait limits.
- Meaningful rejection or error policies under overload.
- Bounded retries with backoff, applied only to eligible errors.
- Scheduling batches/reports so they do not consume the entire API budget.

Separating pools for API and batch traffic helps allocate connections, yet both pools still compete for the same CPU/I/O/locks when hitting one database. Combined limits and job schedules must still fit the server budget.

Retrying immediately upon connection timeout can amplify bursts. Do not treat every pool timeout as a transient error to retry at once.

## 12. Spotting Long-Held Connections and Leaks

Signs to investigate:

- Active connections rise and do not drop after load subsides.
- Certain transactions stay alive very long.
- Waiting tasks grow despite low throughput.
- Stacks or traces show sessions/cursors retained across callbacks, streams, or non-database work.

Pool leak-detection warnings can provide a stack trace from borrow time. Such a warning does not by itself prove a leak: a valid yet overly long query or transaction can also trigger it.

Compare borrow/return timestamps, business traces, and server state. After fixing, verify normal returns, exceptions, timeouts, and early exits all release resources cleanly.

With MyBatis cursors, the cursor-creating method returning does not mean reading is finished. Maintain explicit cursor/session closing scope, and include the entire iteration in connection hold time.

## 13. Observation Patterns and Next Actions

| Correlated Observations | Next Hypothesis to Verify |
| --- | --- |
| High borrow wait, fast SQL, server has headroom, no long holds | Test increasing pool size carefully within total budget |
| High borrow wait, server already has deep queues | Reduce work, optimize SQL, or cap concurrency |
| High active count, many connections idle in transaction | Shorten transaction scope and find waits outside SQL |
| Pool has plenty of idle connections yet API is slow | Look elsewhere: Java CPU, external systems, serialization, or specific SQL |
| After scaling replicas, database slows even though each replica has light load | Recompute total pools and total concurrency |
| Batches spike API p95 at the same hours | Partition budget, throttle/schedule batch jobs |
| Constant connection churn, auth/network errors | Inspect connection lifecycle and infrastructure, not just size |

These are observation pairs for forming hypotheses. Every change should have before/after criteria and a path back to a known configuration.

## 14. Sizing Checklist

1. List every pool and maximum instance count, including rollouts/autoscaling.
2. Distinguish server connection limits from measured effective concurrency.
3. Measure connection lease rates and hold-time distributions.
4. Use averages to estimate baseline demand without ignoring bursts and long tails.
5. Fix leaks, long transactions, N+1, and lock-waiting SQL before blindly scaling up.
6. Test a few sizes within budget while monitoring both application and database.
7. Configure timeouts and concurrency limits aligned with deadlines.
8. Re-check whenever data, workload, replica count, or database capacity changes.

A good pool is a concurrency limit matched to database capacity and how the application holds connections. With MyBatis, SQL, mapping, cursors, batches, and transaction boundaries all shape that demand; proper sizing must rely on the entire access path rather than a single isolated configuration number.