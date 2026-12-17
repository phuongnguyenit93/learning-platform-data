# Validation, Idle Timeout, Max Lifetime, and Pool Policies Like HikariCP

## Why must a connection pool validate and rotate connection lifecycles?

A connection pool keeps physical connections to the database for reuse. This avoids repeated TCP connect, authentication, and session setup costs, yet connections do not live forever. Databases may close sessions due to idle timeouts or age limits; proxies/firewalls/NATs may expire flows; networks may reset; databases may fail over or restart. A previously healthy connection can become stale while sitting idle in the pool.

A pool needs distinct policies for distinct questions:

- **Validation**: is the connection still usable before handing it to a borrower?
- **Idle timeout**: how long can a connection sit idle in the pool before being evicted to save resources?
- **Max lifetime**: what is the maximum age a physical connection may live?
- **Keepalive**: should idle connections be checked periodically to prevent silent closure by infrastructure?
- **Acquire timeout**: how long does a borrower wait for a connection when the pool has no free capacity?

These policies complement one another. Validation does not keep a connection alive forever; keepalive does not replace max lifetime; idle timeout does not cap the age of actively used connections; max lifetime is not a query timeout and should not forcibly kill running transactions.

## 1. Physical connection lifecycle in a pool

A physical connection typically moves through these states:

1. Pool creates a new connection and establishes a database session.
2. Pool validates the connection using the configured validation mechanism.
3. Pool grants a logical `Connection` handle to a borrower.
4. Borrower executes statements/transactions and returns the handle via `Connection.close()`.
5. Pool resets required state and returns the physical connection to idle if healthy and within lifetime.
6. Pool may validate/keepalive while idle, reissue to another borrower, or mark for eviction.
7. Upon prolonged idleness, reaching max lifetime, errors, or pool shutdown, the pool closes the physical connection and may open a replacement.

```mermaid
stateDiagram-v2
    [*] --> Creating
    Creating --> Validating: TCP/session established
    Validating --> Idle: valid
    Validating --> Evicted: invalid
    Idle --> Leased: borrower acquires
    Leased --> Resetting: Connection.close()
    Resetting --> Idle: healthy and within lifetime
    Resetting --> Evicted: broken or expired
    Idle --> Validating: borrow/keepalive check
    Idle --> Evicted: idle timeout / max lifetime / shutdown
    Evicted --> [*]: physical close
```

Logical `Connection.close()` usually only returns the lease to the pool. The pool decides whether to keep or close the physical connection. This separates short operation lifecycles from longer socket/database session lifecycles.

## 2. Validation: checking whether a connection is alive

### 2.1. What problem does validation solve?

A connection can be closed by the database, proxy, or network while sitting idle. If the pool hands a stale connection to a borrower, the first SQL command can fail with connection reset, broken pipe, communications link failure, or a connection-exception SQLState.

Validation helps the pool detect unusable connections before handing them to borrowers. It does not guarantee the connection stays alive afterward: the network can drop right after validation. That race cannot be eliminated completely; applications must still handle connection failures during queries/commits.

### 2.2. JDBC `Connection.isValid()`

JDBC 4 provides `Connection.isValid(int timeout)` so the driver can verify connection validity. This API's timeout is in seconds.

```java
try (Connection connection = dataSource.getConnection()) {
    boolean valid = connection.isValid(2);
    if (!valid) {
        throw new SQLException("Database connection is not valid");
    }

    // Proceed with required work.
}
```

This example calls the JDBC API directly to illustrate semantics. In pooled applications, normally let the pool run validation per its configuration; do not manually call `isValid()` before every query, as that adds extra round trips and duplicates pool work.

The driver decides how to check per the JDBC contract and database. Some drivers use a protocol ping or equivalent; do not assume every driver executes an identical SQL query.

Unit note: JDBC `Connection.isValid(int)` takes seconds, whereas HikariCP `validationTimeout` takes milliseconds. Convert units explicitly when translating settings across APIs.

### 2.3. Validation queries and `connectionTestQuery`

Some pools support a test query, typically a very lightweight command like `SELECT 1`. This is a compatibility fallback for older drivers lacking proper JDBC 4 `isValid()` support.

With HikariCP, the standard recommendation is to let the pool use JDBC4 `Connection.isValid()` if supported by the driver. Configure `connectionTestQuery` only when the driver does not properly support JDBC4 validation. Any test query must be lightweight, avoid scanning large tables, avoid stored procedures with side effects, and avoid altering session state.

Legacy configuration example:

```java
HikariConfig config = new HikariConfig();
config.setJdbcUrl(jdbcUrl);
config.setUsername(username);
config.setPassword(password);
config.setConnectionTestQuery("SELECT 1");
```

Do not set a validation query out of habit if your driver already supports `isValid()`. Every SQL validation check can consume round trips, DB CPU, and connection capacity.

### 2.4. Validation is not a full-system health check

A valid connection only indicates that the connection can talk to the database per the driver mechanism. It does not prove:

- Business queries will execute fast.
- The database has sufficient CPU, I/O, or lock capacity.
- The user/role still has permissions on every table.
- Replication lag or data consistency is healthy.
- The next transaction will commit successfully.

Service health checks should be designed for their own purpose and avoid running heavy queries or testing the entire pool on every request.

## 3. HikariCP: key validation properties

HikariCP is a popular JDBC connection pool. Property names below are HikariCP settings; other pools may use different names and semantics.

| Property | Role | Unit/notes |
|---|---|---|
| `validationTimeout` | Maximum time pool waits for validation | Milliseconds; must be less than `connectionTimeout` |
| `connectionTestQuery` | Test query for drivers without proper JDBC4 validation | Lightweight SQL, configure only when needed |
| `connectionTimeout` | Time borrower waits for a connection from the pool | Milliseconds; not TCP connect timeout |
| `initializationFailTimeout` | Pool startup policy when initial connections cannot be created | Milliseconds; signed/special values vary by version |

HikariCP validates connections on demand before handing them to borrowers and evicts connections found invalid. The pool includes internal optimizations to skip redundant validation on recently used connections; do not assume a fixed validation check on every single borrow.

### 3.1. `validationTimeout` must align with acquire timeout

`validationTimeout` bounds connection validation; `connectionTimeout` bounds borrower wait. If validation can take longer than the borrower is willing to wait, requests expire before the pool finishes issuing a connection.

HikariCP requires `validationTimeout` to be smaller than `connectionTimeout`. Choose values based on actual DB/network latency and request deadlines. Never set validation so short that healthy connections fail under load spikes or network jitter.

### 3.2. Validation failures and connection replacement

When validation finds a connection invalid, the pool evicts that physical connection and attempts to create a replacement per capacity/configuration. If the database is down, creating new connections also fails; the pool cannot manufacture capacity while the dependency is unavailable.

Applications must handle acquire timeouts, connection creation failures, and query exceptions separately. Never retry infinitely whenever the pool lacks connections; use deadlines, retry budgets, and circuit breakers/load shedding where appropriate.

## 4. Idle timeout: removing excess idle connections

### 4.1. Idle timeout applies to connections sitting in the pool

Idle timeout is how long a physical connection goes unused by borrowers before the pool can close it. Its goal is reducing unnecessary sockets/sessions when load drops.

Idle timeout does not apply in the same way to connections actively held by borrowers. If a query runs long, the pool should not close the connection simply because the borrower has not sent a new command for a while; that belongs to query/transaction timeouts or network failures, not normal idle eviction.

### 4.2. `minimumIdle` governs idle eviction

In HikariCP, `idleTimeout` shrinks the pool only when `minimumIdle` is less than `maximumPoolSize`. The pool does not proactively drop idle connections below `minimumIdle` solely because they have been idle long.

If `minimumIdle` is unset, HikariCP defaults it to `maximumPoolSize`, creating a fixed-size pool behavior. In that setup, idle timeout does not shrink the pool below min = max.

Example:

```java
HikariConfig config = new HikariConfig();
config.setMaximumPoolSize(30);
config.setMinimumIdle(5);
config.setIdleTimeout(300_000); // 5 minutes
```

When load falls, the pool can close idle connections above 5 after they stay idle long enough. It still tries to maintain at least 5 idle connections subject to creation capability and pool state.

### 4.3. Idle eviction does not happen at the exact configured millisecond

Pools use housekeeping/schedulers to check connections eligible for eviction. Due to scan intervals, scheduler load, and pool coordination, connections may live slightly past the configured idle timeout. Never treat idle timeout as an exact business deadline or a guarantee that sockets close at an exact instant.

### 4.4. When should `minimumIdle` be lower?

A low `minimumIdle` frees connections when traffic drops, reducing FDs and idle DB sessions. In return, when traffic spikes again, the pool must open new connections, adding connect/authentication latency.

A high `minimumIdle` lowers burst latency while holding DB connections and FDs even with zero traffic. Choose based on traffic patterns, database connection budgets, session creation cost, and latency requirements.

## 5. Max lifetime: capping physical connection age

### 5.1. Max lifetime vs. idle timeout

Max lifetime caps the total age of a physical connection since creation, regardless of how frequently it is used. The goal is rotating connections periodically before databases, proxies, or infrastructure enforce their own age limits.

For example, a database proxy may cap session lifetimes at 60 minutes. If the pool holds connections indefinitely, the proxy may abruptly terminate an in-use connection. Setting max lifetime below the proxy's cap lets the pool proactively rotate connections beforehand.

### 5.2. In-use connections are not cut mid-flight solely for max lifetime

In HikariCP, a connection actively held by a borrower is not forcibly closed mid-operation upon hitting max lifetime. Once returned to the pool, the pool retires it instead of placing it back into idle.

This avoids aborting running transactions/queries, while also meaning max lifetime does not replace query timeout, transaction timeout, or deadlines. A borrower holding a connection too long can still hold it past max lifetime until returning it.

### 5.3. Set max lifetime below infrastructure limits

If a database/proxy/firewall enforces a connection age limit, set max lifetime comfortably shorter than that limit so the pool rotates proactively before the peer closes it. Never set it equal to the infrastructure limit because clock drift, network delay, scheduling, and age accounting on both sides can differ.

For example, if infrastructure closes connections around 60 minutes, consider a meaningfully lower max lifetime—say 50–55 minutes—and verify against operational policy. That is an illustrative example; use the actual timeout values of your database/proxy.

This bound only helps the pool proactively retire idle/returned connections. If the database or proxy enforces a hard age limit and kills even active connections, `maxLifetime` cannot protect a transaction running longer than that limit; bound operation durations or adjust infrastructure policy.

HikariCP applies a small attenuation/jitter to max lifetime so connections created at the same time do not all retire simultaneously. This reduces the risk of a connection storm after burst creation or rollouts.

### 5.4. Max lifetime is not the only defense against stale idle connections

A proxy may close an idle connection before it reaches max lifetime. That requires appropriate idle validation/keepalive. Conversely, a continuously active connection may never hit idle timeout yet still needs rotation via max lifetime.

## 6. Keepalive: probing idle connections before infrastructure closes them

### 6.1. HikariCP `keepaliveTime`

HikariCP offers `keepaliveTime` to periodically check idle connections in the pool. When due, the pool briefly takes an idle connection, validates it, and returns it to the pool. Connections currently borrowed are untouched by the keepalive job.

Keepalive helps when databases, proxies, firewalls, or NATs drop connections after an idle window shorter than the pool intends to retain them. It detects/refreshes idle connections, though it cannot guarantee a connection will not drop immediately after the check.

### 6.2. Keepalive must be smaller than max lifetime

In HikariCP, `keepaliveTime` must be less than `maxLifetime`; keepalive makes no sense for a connection about to retire. HikariCP also enforces a minimum allowed value for keepalive depending on version. Check your version's documentation before configuring.

Illustrative example:

```java
config.setMaxLifetime(1_800_000); // 30 minutes
config.setKeepaliveTime(120_000); // 2 minutes, less than maxLifetime
```

Keepalive generates periodic database activity. If set too aggressively across many pools/replicas, ping traffic can become significant. Balance infrastructure idle timeouts against idle connection counts and check overhead.

### 6.3. Pool keepalive vs. TCP keepalive

| Mechanism | Layer | Purpose |
|---|---|---|
| HikariCP `keepaliveTime` | JDBC pool | Checks idle connections via pool validation |
| TCP `SO_KEEPALIVE` | TCP/OS | Sends TCP probes to detect unresponsive peers/flows |
| Database idle timeout | Database | Closes inactive sessions per DB policy |
| Proxy/NAT idle timeout | Network infrastructure | Clears flows or closes idle connections |

TCP keepalive does not guarantee the database session remains valid at the SQL layer. Pool keepalive does not replace max lifetime or query timeouts.

## 7. Coordinating idle timeout, max lifetime, and infrastructure

Pool configuration must account for at least three external limits:

- Database/session idle timeout.
- Proxy, firewall, or NAT idle timeout.
- Database/proxy max connection age/lifetime.

Illustrative example: a proxy closes flows after 10 minutes idle; the database caps session age at 60 minutes. You might pick keepalive under 10 minutes, max lifetime under 60 minutes, and pool idle timeout per traffic/capacity. Ensure keepalive actually counts as activity for how the proxy defines idle; some proxies track activity only at specific protocol layers.

### 7.1. Selection matrix

| Scenario | Policy to review |
|---|---|
| Long-idle connections closed by proxy | Pool keepalive or idle timeout shorter than proxy |
| Sessions have maximum age | Max lifetime shorter than DB/proxy limit |
| Traffic drops sharply while pool holds many sockets | `minimumIdle` and `idleTimeout` |
| Connections broken when re-borrowed | Validation and stale-connection error handling |
| Queries running too long | Query/transaction timeouts, not idle eviction |
| Borrowers waiting long on pool | `connectionTimeout`, pool sizing, and admission control |
| Database is down | Fail-fast/backoff/circuit breaker; pool cannot create valid connections |

### 7.2. Do not set every timeout to the same value

`idleTimeout`, `maxLifetime`, `keepaliveTime`, `validationTimeout`, and `connectionTimeout` govern different intervals. Setting all of them to 30 minutes or 30 seconds merely for "consistency" produces broken semantics.

Document the source, unit, layer, and rationale for every timeout. Verify settings on the DB, proxy, load balancer, firewall, and driver alike.

## 8. Controlled HikariCP configuration

The example below illustrates a pool with connection bounds, validation, idle eviction, and lifetime. Replace values with measured budgets for your service and database:

```java
HikariConfig config = new HikariConfig();
config.setJdbcUrl(jdbcUrl);
config.setUsername(username);
config.setPassword(password);

config.setMaximumPoolSize(30);
config.setMinimumIdle(5);
config.setConnectionTimeout(2_000);
config.setValidationTimeout(1_000);
config.setIdleTimeout(300_000);
config.setMaxLifetime(1_800_000);
config.setKeepaliveTime(120_000);
config.setLeakDetectionThreshold(60_000);

HikariDataSource dataSource = new HikariDataSource(config);
```

Notes:

- `maximumPoolSize` must fit inside the database connection budget across all replicas and all `DataSource`s.
- `minimumIdle` sets the target idle floor; idle timeout shrinks the pool only when min < max.
- `connectionTimeout` is pool acquire wait time, not TCP connect time to the database.
- `validationTimeout` must be less than `connectionTimeout`.
- `idleTimeout` evicts excess idle connections.
- `maxLifetime` rotates physical connections by age.
- `keepaliveTime` affects only idle connections and must be less than max lifetime.
- `leakDetectionThreshold` logs a warning when a borrower holds a connection too long; it does not reclaim the connection.

### 8.1. Choosing fixed-size vs. elastic pools

HikariCP often recommends fixed-size pools for many workloads: leave `minimumIdle` equal to `maximumPoolSize` if you want a stable pool size. This minimizes churn from creating/destroying connections under fluctuating load.

An elastic pool with low `minimumIdle` saves DB resources during low traffic, at the cost of creating new connections during bursts. Weigh session creation latency, database capacity, traffic burstiness, and scale-to-zero needs.

### 8.2. Do not treat leak detection as a timeout

`leakDetectionThreshold` is a diagnostic threshold. When a connection is borrowed beyond the threshold, HikariCP can log the stack trace where it was acquired. If the borrower is legitimately still running, warnings can fire without an actual leak.

Leak detection does not auto-close connections and does not replace query timeouts. Use it to locate call sites holding connections too long, then fix ownership/transactions/streaming.

## 9. Connection validation and session state

Validation verifies connectivity, and should never mutate session state. Validation queries should be:

- Lightweight and fast.
- Side-effect free.
- Independent of business tables that could be locked.
- Non-mutating to transactions or session variables.
- Properly supported by the driver/pool.

If a validation query itself blocks on locks or an overloaded database, the pool stalls handing out connections. Set an appropriate `validationTimeout` and prefer JDBC4 `isValid()` when supported by the driver.

Drivers/databases can hold session state such as schema, role, timezone, isolation, or temporary tables. Pools usually reset certain standard JDBC attributes, though not necessarily all custom session variables. Applications should not let borrowers mutate session state without restoring it before return; where needed, configure pool init/reset hooks or recreate connections if state cannot be reset safely.

## 10. When connections go stale or the database fails over

Even with proper validation and keepalive, a connection can break between acquisition and execution. Causes:

- Database restart/failover.
- Proxy resetting connections.
- Network partition or TCP reset.
- Session killed by DBA/DB policy.
- Database hitting capacity and dropping sessions.

On failure, the application must:

1. Close `ResultSet` and `Statement`.
2. Roll back the transaction if still possible and appropriate.
3. Close the logical connection so the pool knows the borrower is done.
4. Let the pool evict the broken physical connection per driver/pool contract.
5. Retry only when the operation is safe or idempotency-keyed and deadline budget remains.

Never blindly retry a transaction whose commit was sent and response was lost; the database may have committed. Resolve business state via idempotency keys or query reconciliation.

## 11. Observing the pool and evaluating policies

### 11.1. Metrics to monitor

| Metric | Question to answer |
|---|---|
| Active/leased connections | How many connections are currently held by borrowers? |
| Idle connections | How many idle physical connections is the pool holding? |
| Total connections | How many physical connections exist in the pool? |
| Pending threads/acquire | How many requests are waiting on the pool? |
| Acquire latency/timeout | How long do borrowers wait and are timeouts occurring? |
| Connection creation time/failure | Is creating new connections slow or failing? |
| Validation failure | How many connections are discarded as invalid? |
| Keepalive failure | Which idle connections are detected broken? |
| Idle eviction count | Does the pool shrink properly when load falls? |
| Max lifetime retirement | Are connections rotating smoothly? |
| Connection usage duration | Which operations hold connections longest? |
| Leak detection warning | Are borrowers exceeding the hold threshold? |

Exact metric names depend on the pool/metrics integration. Tag metrics with stable pool/database names; avoid connection IDs or SQL text as labels due to cardinality and sensitive data.

### 11.2. Interpreting signals

| Signal | Possible cause | What to check |
|---|---|---|
| Validation failures rising | DB/proxy closing idle sessions, flaky network | DB idle policy, proxy timeout, keepalive, network |
| Slow connection creation | DB overload, slow DNS/TCP/TLS/auth | Connect phase metrics and DB capacity |
| Idle count stuck at `minimumIdle` | Elastic pool shrinking to minimum | Traffic pattern and connection creation latency |
| Idle count near maximum constantly | Fixed-size pool or low load keeping connections ready | `minimumIdle`, idle timeout semantics |
| Active hits max and pending rises | Slow queries, long transactions, leaks, or small pool | Usage duration, query latency, lock waits |
| Keepalive failures rising | Infra closing idle connections before pool pings | Compare keepalive against proxy/DB idle timeouts |
| Simultaneous max lifetime retirements | Identical configuration or synchronized connection startup | Lifetime attenuation, rollout/startup patterns |
| Leak warnings while pool is healthy | Valid query/streaming outlasts threshold | Borrow stack trace and actual hold duration |

### 11.3. Post-rollout verification

After changing pool policies, observe at least one low-traffic cycle and one peak cycle. Verify:

- Validation failures do not spike abnormally.
- Connection create/close rates do not cause churn.
- Active/idle/pending counts are stable.
- Pool acquire p95/p99 stays within budget.
- DB sessions remain within quota.
- Process FDs and memory have headroom.
- No transactions are disrupted by misconfigured lifetimes.

## 12. Testing validation and lifecycle

Scenarios to verify in test/staging environments:

1. Database closes an idle session before the pool reissues it.
2. Proxy idle timeout is shorter than pool idle policy.
3. Database restart or failover while the pool is active.
4. A leased connection exceeds max lifetime before being returned.
5. Traffic stays below `minimumIdle` for an extended period.
6. Traffic bursts right after the pool shrank to `minimumIdle`.
7. Slow validation query or driver `isValid()` timeout.
8. Database down when the pool tries to create a replacement connection.
9. In-flight queries during pool shutdown.
10. Borrower holding a connection past leak detection threshold.
11. Multiple replicas starting together to observe connection creation bursts.
12. Connection fails right after validation but before query completion.

Verify the pool closes/evicts connections promptly, borrowers receive handleable errors, no connection leaks occur, the DB suffers no connection storm, and the service recovers within retry budgets.

## 13. Common configuration mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Setting `connectionTestQuery` when driver supports JDBC4 | Unnecessary query round trips | Let pool use `isValid()` if driver supports it |
| Validation timeout larger than acquire timeout | Borrowers hit deadline before validation finishes | Keep validation timeout < connection timeout |
| Enabling validation without max lifetime | Infrastructure may still age out connections | Rotate below DB/proxy age limits |
| Setting only idle timeout | Continuously active connections exceed max age | Configure max lifetime separately |
| Setting `minimumIdle` = max expecting pool to shrink | Idle timeout will not shrink below min | Choose fixed-size intentionally or set min < max |
| Assuming keepalive covers leased connections | Misunderstood keepalive scope | HikariCP keepalive applies only to idle connections |
| Keepalive larger than max lifetime | Nonsensical/invalid configuration | Keepalive must be < max lifetime |
| Max lifetime equal to proxy limit | Peer may close connection before pool does | Set lower with a safety margin |
| Assuming max lifetime kills active queries | Wrong expectation for transactions/queries | In-use connections retire on return; use query timeouts |
| Assuming leak detection closes connections | Leaks keep holding pool slots | Use warnings to fix borrower ownership |
| Oversizing pool to avoid pending | Database overload and contention | Size by DB budget/throughput/hold time |
| Not monitoring validation/eviction metrics | Stale connections or churn go unseen | Track metrics for both pool and database |

## 14. Pool policy design checklist

Before deploying a pool to production, verify:

1. Does the driver properly support JDBC4 `Connection.isValid()`?
2. Is `connectionTestQuery` needed, or can the pool use JDBC4 validation?
3. Is `validationTimeout` smaller than `connectionTimeout`?
4. Are `minimumIdle` and `maximumPoolSize` chosen intentionally?
5. Does `idleTimeout` behave as expected when `minimumIdle < maximumPoolSize`?
6. Is `maxLifetime` lower than DB/proxy connection age limits?
7. Is keepalive smaller than max lifetime and aligned with infrastructure idle timeouts?
8. Is pool keepalive distinguished from TCP keepalive?
9. Is it understood that in-use connections are not forcibly closed mid-operation by max lifetime?
10. Are acquire/query/network/transaction timeouts configured separately?
11. Is leak detection threshold appropriate and treated as a warning rather than auto-reclaim?
12. Does the sum of pool sizes across all replicas/`DataSource`s fit within the database connection budget?
13. Are metrics present for active/idle/pending, validation, keepalive, creation, eviction, and usage duration?
14. Have DB restarts, proxy idle closes, pool shrinking/growing, max lifetime, and shutdown been tested?

## Conclusion

Validation checks whether a connection is usable; idle timeout shrinks unused idle connections in the pool; max lifetime rotates physical connections by age; keepalive probes idle connections before infrastructure closes them. In HikariCP, `minimumIdle` determines how far the pool can shrink, `keepaliveTime` touches only idle connections, and actively borrowed connections retire upon return rather than being cut mid-flight solely for reaching max lifetime.

Align validation, idle timeout, max lifetime, and keepalive with database/proxy policies; set acquire, query, and transaction timeouts separately; size pools against the DB budget at maximum replica count; and monitor validation failures, connection churn, active/idle/pending counts, and usage duration. Together, these policies clear stale connections, release excess idle sockets, and rotate sessions cleanly without disrupting active operations.
