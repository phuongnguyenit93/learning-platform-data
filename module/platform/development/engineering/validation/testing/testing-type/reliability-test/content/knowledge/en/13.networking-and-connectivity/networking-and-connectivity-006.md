# Connection pools retaining broken connections

## Learning objectives

After this lesson, learners can:

- Explain why a connection pool may keep handing out a connection already closed by a database, proxy, or network.
- Distinguish idle connections, stale connections, half-open connections, and errors occurring mid-use.
- Select connection validation, keepalive, idle timeout, and maximum lifetime settings aligned with infrastructure lifecycles.
- Design fault injection experiments verifying that pools evict broken connections and establish new ones in a controlled manner.
- Measure pool wait times, active/idle connections, validation failures, timeouts, and database errors to detect degradation.
- Safely handle transactions with unknown outcomes after a connection drops.

## 1. Connection pools and the stale connection problem

A connection pool manages a set of open connections to a database or dependent service. Rather than opening and closing a connection per request, the application borrows a connection from the pool, uses it, and returns it for subsequent requests. This reduces handshake, authentication, and session initialization overhead.

Pools typically maintain connections across multiple states:

- **Active / borrowed:** currently checked out and in use by the application.
- **Idle / available:** sitting in the pool, not currently used by a request.
- **Creating:** pool is opening a new connection.
- **Validating:** pool or driver is testing the connection before or after use.
- **Evicted / closed:** connection has been removed from the pool and closed.

A connection may be marked `idle` by the pool even though the remote peer already closed it. For instance, a database restarts, a load balancer hits its connection timeout, a firewall drops NAT state, or a proxy closes inactive sessions. If the pool fails to notice that change, the next checkout can receive a broken connection. This is commonly called a stale connection.

This defect is insidious because it may surface only after an idle period, after a failover, or on specific network nodes. An application can run smoothly right after startup yet begin timing out or failing with connection errors once older sockets are reused.

A connection pool cannot guarantee a connection stays alive throughout its entire usage window. The network can change immediately after validation finishes. The design goal is to detect and evict known-broken connections, bound wait times, recover the pool, and safely handle affected requests.

## 2. Why broken connections remain in the pool

### 2.1 Database or proxy closes connections without the pool knowing

When a database restarts or fails over, the server may close all existing sessions. The application-side pool still holds corresponding connection objects and learns they are broken only when the next read/write fails or when validation runs.

Proxies, firewalls, NAT gateways, and load balancers can also enforce idle timeouts. If a connection carries no traffic longer than that limit, intermediate devices may drop state or close the socket. The pool may keep holding the connection object in an available state.

### 2.2 Half-open connections or network blackholes

Not every network failure sends an explicit close signal. When a network path turns into a blackhole, one side may still believe the socket is open while packets never reach the other side. The application discovers the issue only after sending data and waiting past a timeout.

TCP keepalive can help detect unresponsive peers, though effectiveness depends on kernel settings, network equipment, and probe intervals. Nor does TCP keepalive prove the database session remains valid at the application layer. A connection may keep TCP alive while its transaction, session, or permissions expired.

### 2.3 Connection breaks while borrowed

Pre-borrow validation does not eliminate all failures. A connection may pass pool checks yet the database restarts immediately afterward or the network drops before the statement transmits. Therefore, applications must still handle in-use exceptions and return failed connections to the pool for eviction.

### 2.4 Connection age exceeds infrastructure limits

Some systems enforce maximum session lifetimes or idle durations. Keeping pooled connections longer than those limits raises the odds of stale connections. For example, if a proxy drops idle connections after 10 minutes while the pool only validates on borrow without keepalive, connections may already be closed before the next checkout.

Never guess a single universal timeout. Determine the actual timeouts of the database, proxy, firewall, NAT, load balancer, and driver; then configure connection lifecycles inside the shortest relevant limit.

## 3. Detection and prevention mechanisms

### 3.1 Validation on borrow

Pools can validate connections before handing them to requests. Depending on the driver and pool, checks may use JDBC validation APIs, a validation query, or an equivalent mechanism.

Conceptual example:

```java
try (Connection connection = dataSource.getConnection()) {
    if (!connection.isValid(validationTimeoutSeconds)) {
        throw new SQLException("Connection validation failed");
    }

    // Execute business operations within transaction boundaries.
}
```

This is illustrative. Most pools perform validation automatically via configuration; avoid adding an extra test query to every request when pools and drivers already provide proper mechanisms. Validation queries add round trips and load on the database.

Validation on borrow weeds out many stale connections before application use, though a race window still exists between check and execution. Keep timeouts on actual statements and handle exceptions during execution.

### 3.2 Idle connection validation

Pools can periodically validate idle connections. If validation fails, the connection is evicted instead of waiting for the next user request to hit it.

The benefit is catching failures before users request connections. The cost is extra probe traffic that can strain large pools. Tune check intervals and batch sizes to system scale.

### 3.3 Keepalive

Keepalive sends periodic activity over idle connections so network devices do not consider them inactive. In some pools, keepalive applies only to idle connections and does not replace validation on borrow.

Keepalive helps when infrastructure idle timeouts are shorter than how long connections sit idle in pools. Still, distinguish:

- OS-level TCP keepalive.
- Pool-managed keepalive or validation.
- Database/application-layer heartbeats or queries.

These three mechanisms serve different purposes and behave differently. A passing TCP probe does not guarantee a transaction can proceed; a passing heartbeat query does not guarantee the connection will not drop right afterward.

### 3.4 Idle timeout and maximum lifetime

`idleTimeout` bounds how long an unused connection remains before the pool considers closing it. `maxLifetime` bounds the total age of a connection in the pool. Exact names and semantics depend on the library.

Typically, maximum lifetime should be shorter than database or infrastructure connection limits by a reasonable margin. This lets the pool proactively retire connections before external devices sever them. If all connections expire simultaneously, the pool may trigger a burst of reconnects; some pools jitter retirement times to avoid synchronized connection churn.

Idle timeout does not replace maximum lifetime. A heavily used connection may never sit idle long enough to trigger idle timeout yet still surpass the maximum connection age allowed by a proxy or database.

### 3.5 Pool timeouts and limits

Distinguish these timeouts:

| Timeout | Meaning | What to avoid |
| --- | --- | --- |
| Connection acquisition timeout | Maximum wait time to borrow a connection from the pool. | Requests waiting indefinitely when the pool is exhausted. |
| Validation timeout | Maximum time allotted to test a connection. | Stalled probes tying up connections or workers too long. |
| Socket/read timeout | Maximum wait for peer responses during a network operation. | Threads blocked forever when the peer is unresponsive. |
| Query/statement timeout | Execution limit per statement enforced by driver/database. | Stuck queries holding connections and transactions. |
| Transaction timeout | Limit on total transaction duration enforced by app or framework. | Long transactions holding locks and connections excessively. |

Undersized pools create borrower wait queues; oversized pools can exhaust database sessions or raise contention. Raising `maximumPoolSize` does not fix stale connections. Size pools based on database capacity, real concurrency, and connection hold duration.

## 4. Aligning connection lifecycles with infrastructure

Before configuring a pool, list relevant infrastructure limits:

- Idle timeouts on firewalls, NATs, proxies, or load balancers.
- Database session timeouts and maximum connection lifetimes.
- Connection-closing behavior during database restarts or failovers.
- DNS cache TTLs and how clients discover new database addresses.
- OS keepalive intervals and timeouts.
- Driver, validation, and query timeouts.

A principled configuration can be expressed as:

```yaml
connection_pool:
  max_size: "bounded-by-database-capacity"
  acquisition_timeout: "finite"
  validation_timeout: "short-and-bounded"
  validate_on_borrow: true
  validate_idle_connections: true
  idle_timeout: "compatible-with-network-idle-timeout"
  max_lifetime: "shorter-than-infrastructure-connection-limit"
  keepalive_interval: "shorter-than-relevant-idle-timeout"
```

This is a conceptual template, not a drop-in configuration file. Some pools omit certain properties or use different names. Pick mechanisms matching your library, driver, and database policies.

For HikariCP, common properties include `maximumPoolSize`, `connectionTimeout`, `validationTimeout`, `idleTimeout`, `maxLifetime`, and `keepaliveTime`. With compliant JDBC4 drivers, pools typically use `Connection.isValid()`; configure `connectionTestQuery` only when required by the driver or pool docs. Check version-specific documentation before tuning values because several properties impose cross-constraints.

Do not set every timeout equal. For instance, acquisition timeout must fit request latency budgets; socket/query timeouts must detect unresponsive peers; validation timeout must stay short enough not to stall requests; maximum lifetime must respect infrastructure connection caps.

## 5. Handling broken connections in the application

### 5.1 Evicting broken connections from the pool

When the driver reports a fatal connection error, the connection must be flagged broken and closed/evicted rather than returned to the idle state for reuse. Most pools automatically recognize specific SQLStates or exception classes as fatal. However, classification depends on driver, database, and pool; inspect configs and logs to confirm which errors trigger eviction.

Never catch all exceptions and keep using the same connection. After a network fault, a transaction may have rolled back, committed, or remain unknown. Terminate the transaction per driver/framework semantics, evict the connection if its state is untrusted, and log correlation IDs for reconciliation.

### 5.2 Conditional retries

Retries are safe only when the operation can repeat without duplicate side effects. A connection failure during a read is far easier to retry than a failure during payment commit.

For example, a client submits an order creation command, the database commits successfully, yet the response drops. The application receives a connection error and does not know whether the transaction committed. Re-sending the create command without an idempotency key or deduplication risks creating a second order.

Principles:

- Separate failures before sending commands, mid-execution failures, and failures while reading commit outcomes.
- Retry only idempotent operations or requests protected by idempotency/deduplication keys.
- Use finite retry counts, backoff, and jitter.
- Keep total retry time inside the request deadline.
- Avoid triggering a retry storm while the database fails over or pools rebuild connections.
- Reconcile unknown transaction states before repeating side-effecting operations.

### 5.3 Recovering after database failover

After failover, existing connections may point to the old primary, an obsolete endpoint, or terminated sessions. Pools must evict broken connections, open new ones toward current DNS/endpoints, and resume serving within defined limits.

Monitor both recovery time and connection-creation load. If every instance reconnects simultaneously, the new database may suffer a connection storm. Backoff, jitter, connection creation rate limits, and proper readiness checks may be needed.

## 6. Metrics and logs for detecting stale pool behavior

To determine whether a pool is issuing stale connections, inspect multiple signals together.

| Signal | Notable symptom | Possible meaning |
| --- | --- | --- |
| Active connections | Climbs high and fails to drop | Requests holding connections too long, hung queries, or connection leaks. |
| Idle connections | Pool reports idle, yet next checkout frequently errors | Stale connections closed by peer or network. |
| Pending borrowers / waiters | Climbs alongside acquisition timeouts | Pool cannot supply connections fast enough; slow validation or continuous broken-connection churn. |
| Connection creation rate | Sharp spikes | Pool rapidly replacing connections due to DB restarts, synchronized maxLifetime expiry, or network faults. |
| Validation failures | Spikes after idle windows or failovers | Pool catching invalid connections. |
| Connection acquisition latency | p95/p99 spikes | Pool exhaustion, wait queues, or slow connection creation. |
| SQLState / driver exceptions | Connection reset, communications link failure, socket timeout, etc. | Transport or session faults; classify by database/driver. |
| Database session count | Abnormal rise or hitting limits | Pool sizing or reconnect churn pressuring the database. |

Tag metrics by pool name, service instance, and database endpoint. Cluster-wide aggregates can hide a single node's pool repeatedly handing out broken connections behind healthy peers.

Logs should include timestamp, pool name, endpoint, error class, observable connection state, request/trace ID, and retry metadata. Avoid logging credentials or sensitive payload data in diagnostic logs.

## 7. Designing fault injection to test stale connections

### 7.1 Scenarios to cover

| Scenario | Test stimulus | Expected behavior |
| --- | --- | --- |
| Close idle connections | Proxy or database closes connections after a defined idle period. | Pool validation detects and evicts broken connections before checkout or on first failure. |
| Database restart | Restart database in the test environment. | Old connections are evicted; pool rebuilds connections within bounds and app recovers. |
| Network blackhole | Drop packets between app and database briefly. | Finite socket/read timeouts; requests do not hang forever; broken connections do not return to pool. |
| TCP reset | Reset idle or active connections. | Driver errors; pool evicts connection; operations follow safe retry rules. |
| Proxy idle timeout | Leave connections idle longer than the proxy limit. | Keepalive/validation/lifetime prevents or catches stale connections. |
| Database failover | Switch primary or endpoint via test environment controls. | Pool stops using old sessions; DNS/endpoints and reconnects update properly. |
| Credential/session expiry | Expire session or credentials per test scenario. | Errors classify clearly; new connections succeed only with valid credentials. |

Apply these scenarios only in authorized environments and targets. Faults require explicit duration, intensity, target counts, TTLs, and stop conditions. Never test by killing production database connections outside approved procedures.

### 7.2 Test procedure

1. Record baselines for pool metrics, database session count, request latency, error rate, and queue depth.
2. Specify application instance counts, pool names, database endpoints, and fault selectors.
3. Seed an observable set of idle connections; record ages and creation timestamps if exposed by the pool.
4. Inject controlled faults, such as closing idle connections or disrupting the network for a brief window.
5. Send requests through the pool and record which connections are borrowed, whether validation ran, where errors surfaced, and whether connections were evicted.
6. Monitor pool connection creation, acquisition latency, pending borrowers, and database session counts.
7. Clear the fault; confirm endpoint health, pool stability, and zero reuse of broken connections.
8. Reconcile transactions, writes, retries, and business invariants.
9. Repeat for idle timeouts, database restarts, or failovers as required by hypotheses.

### 7.3 Pass/fail criteria

**Pass** when:

- Stale connections are detected and evicted per design.
- Requests finish within committed timeouts/deadlines.
- Pools rebuild connections within bounds without causing connection storms.
- Pending borrowers and latency stabilize after dependency recovery.
- Zero committed transactions are lost or duplicated; unknown outcomes are reconciled.

**Fail** when known-broken connections are repeatedly handed out, requests hang past timeouts, pools fail to recover, retries create duplicate side effects, or SLOs/invariants break.

**Inconclusive** when fault impact cannot be verified, borrowed connections cannot be traced, or metrics/logs are insufficient to confirm pool behavior.

## 8. Example: idle connections closed by a proxy

Suppose an application uses a JDBC pool connecting to a database via a proxy. The proxy closes connections after an idle period. The pool still holds connection objects, so the next checkout may receive an already-closed socket.

A staging test can proceed as follows:

```text
1. Start the application and open several connections to the database.
2. Let several connections sit idle in the pool.
3. Let the proxy close the idle connections per the test timeout.
4. Send new requests so the pool checks out connections again.
5. Capture validation results, driver exceptions, pool evictions, and new connection creations.
6. Confirm subsequent requests use fresh connections and complete accurately.
```

If validate-on-borrow is active, broken connections may be evicted prior to checkout. If validation is disabled or the driver cannot detect closure early, errors surface on the first statement. In that case, the pool must recognize the exception as a connection failure and avoid returning that connection to idle.

Evidence to store:

- Timestamp when the proxy closed connections and corresponding logs/events.
- Connection age or IDs if observable from the pool/driver.
- Validation failures, exception class/SQLState, and eviction actions.
- New connections created, pool active/idle/pending counts, and acquisition latency.
- Request outcomes, transaction states, and data reconciliation.

Do not rely on a single post-fault successful request as sole proof. Confirm stale connections were evicted, requests did not execute twice, and the pool stayed stable across repeated checkouts.

## 9. Common configuration and interpretation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Validating only at app startup | Connections go stale after hours idle. | Validate on borrow or periodically per traffic and infrastructure timeouts. |
| Treating TCP keepalive as sole proof | Sockets still respond while DB sessions expired. | Combine driver/pool validation with in-use error handling. |
| maxLifetime longer than infra limit | Peers sever connections before pool retires them. | Set max age shorter than actual infra limits with safety margin. |
| All connections expiring simultaneously | Pool opens a burst of connections, spiking DB load. | Stagger retirement if supported and monitor connection creation rates. |
| Oversizing pool to avoid waiting | Database exhausts sessions and contention rises. | Size pools to DB capacity and system-wide concurrency. |
| Retrying every SQL error | May repeat committed transactions whose responses dropped. | Classify errors, enforce idempotency, and reconcile unknown outcomes. |
| Checking only controller/pool health | Pool reports running while continuously serving broken connections. | Monitor live requests, validation, acquisition, and DB-side evidence. |

## 10. Pre-acceptance checklist

- [ ] Idle timeouts, session lifetimes, and connection limits of database/proxy/network are documented.
- [ ] Stale, half-open, and mid-use connection errors are distinguished.
- [ ] Validation, keepalive, idle timeout, and maximum lifetime match the pool/driver.
- [ ] Acquisition, validation, socket, query, and transaction timeouts are clearly bounded.
- [ ] Pool size aligns with database capacity and system-wide concurrency.
- [ ] Idle closures, network interruptions, and DB restarts/failovers were tested in proper environments.
- [ ] Broken connections are evicted and never returned to the pool for reuse.
- [ ] Pools rebuild connections in a controlled manner without connection storms.
- [ ] Pending borrowers, acquisition latency, validation failures, and DB sessions are observed.
- [ ] Retries are safe, unknown transactions are reconciled, and zero data is duplicated/lost.
- [ ] SLIs/SLOs and recovery times return to targets once faults are cleared.

## Conclusion

A connection pool can retain connection objects after a database or network device closes sockets because client-side state does not update instantaneously on peer failures. Validation, keepalive, idle timeouts, and maximum lifetimes catch or proactively rotate stale connections; finite timeouts and exception handling protect requests when failures occur mid-use. Testing must prove broken connections are evicted, pools rebuild connections safely, transactions are handled cleanly, and systems recover within committed SLIs/SLOs.
