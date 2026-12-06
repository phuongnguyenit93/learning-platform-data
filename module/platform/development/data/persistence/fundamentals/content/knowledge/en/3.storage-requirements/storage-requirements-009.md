# Defining Availability and Acceptable Downtime

> **Chapter:** Storage Requirements  
> **Module:** `DATA_PERSISTENCE_FUNDAMENTALS` — understanding durable persistence principles for Java applications, choosing data models, schemas, queries, indexes, transactions, isolation, and concurrency control; designing persistence boundaries, handling connection errors, schema evolution, security, backups, and performance optimization.

A database can keep data completely intact yet stop serving requests when a server, network link, or process fails. Conversely, a system can serve read requests almost continuously from cache while unable to process new writes. When gathering **storage requirements**, the question "how available does the system need to be?" must be expressed as **which capabilities stay active, how long users may experience interruption, how much data loss is acceptable, and how recovery works**.

This step defines requirements before selecting PostgreSQL, MySQL, a distributed data store, a cache, or multi-region infrastructure. A bare number like "99.99% uptime" does not tell you whether an order-creation API can still write, whether data can be lost on failover, or whether the Java application reconnects cleanly.

After this lesson, learners will be able to:

- Write availability requirements in user-facing terms, separating read availability from write availability.
- Distinguish **SLI, SLO, SLA, error budget, RTO, and RPO**, and convert availability targets into downtime budgets.
- Assess failure domains: JVM, connection pool, database primary, replica, availability zone, region, and external dependencies.
- Recommend persistence, failover, backup, and recovery plans matching acceptable interruption limits.
- Design Java applications to handle timeouts, disconnects, ambiguous commit outcomes, and controlled degraded operation.
- Verify targets through user-facing monitoring, failover tests, and recovery drills.

## 1. What Makes a Storage System "Available"?

**Availability** is the ability of a service to perform its promised function at the time it is needed. For persistence, specify which operations and outcomes count as "available".

| Capability | When is it considered available? | When does it fail availability? |
| --- | --- | --- |
| Read order details | Authorized users receive accurate data within the specified response deadline | Request timeouts, server errors, or reads stale beyond contract |
| Create order | Unique request is durably recorded and confirmed in the right state | Stored only in RAM while reporting success; lost or unreadable after restart |
| Update payment status | Change commits under constraints with zero duplicates on retry | Database rejects writes, transactions hang, or races corrupt state |
| Product search | Returns acceptable list meeting freshness and latency rules | Search stops working or staleness exceeds permitted bounds |
| Background report export | Request is durably accepted with an ID for polling and continuation | Returns `202 Accepted` then loses the job when a Java pod restarts |

**Availability is not synonymous with data durability.** A database with committed data may be unreachable during recovery; a service may return `200 OK` from cache while missing critical updates; a replica may return stale state. Transaction correctness and consistency remain part of the contract even while connections succeed.

A system may intentionally enter a **degraded mode**: allowing cached catalog browsing while pausing checkout when safe writes cannot commit. Define which features stay up, which pause, and what makes a request count as failed.

## 2. Turning Expectations into SLIs, SLOs, and SLAs

Three related concepts that do not replace one another:

- **SLI (Service Level Indicator):** actual measured service quality, e.g., fraction of eligible valid order-creation requests persisted accurately and quickly within an observation window.
- **SLO (Service Level Objective):** internal target on an SLI, e.g., at least 99.95% of valid order-creation requests over 30 days succeed accurately within 3 seconds.
- **SLA (Service Level Agreement):** contractual commitment to customers, typically including conditions, exclusions, obligations, and remedies. Technical SLOs are often stricter than SLAs.

Example SLI definition for a write API:

```text
Order-creation SLI =
  eligible requests persisted accurately with response <= 3 seconds
  ------------------------------------------------------------------
  total eligible order-creation requests in the observation window
```

Lock down the **denominator**: what counts as an eligible request, whether client errors (e.g., invalid input) are excluded, whether `429` overload rejections count as failures, and whether requests failing at the gateway are counted. In many systems, `5xx`, timeouts, and overload rejections count as failed requests; counting only requests reaching the controller misses load-balancer, DNS, and ingress outages.

Example per-capability SLOs:

| SLI | Illustrative target, 30-day window | Criteria for a "good" request |
| --- | --- | --- |
| Read order | 99.95% | Returns accurate, sufficiently fresh data within 1 second |
| Create order | 99.95% | Valid request commits and responds appropriately within 3 seconds |
| Check job progress | 99.9% | Returns known status within 2 seconds |
| Recover service after specific fault | RTO 15 minutes | From outage start until write API passes verification |

Request-based SLOs may inadequately describe **low-traffic** systems: an outage window with zero user requests barely shows up in the denominator. Supplement with periodic synthetic probes or time-based SLIs. Never treat `SELECT 1` succeeding as proof that all application functions are available.

For planned maintenance, explicitly state whether maintenance windows **count** toward SLO/SLA downtime or are contractually excluded; never change the accounting rule after an outage occurs.

## 3. Translating Availability Targets into Downtime Budgets

When defining availability by time:

```text
Availability = (observation time - unavailable time)
               / observation time

Downtime budget = observation time × (1 - availability target)
```

Assuming all periods are included in the observation window, these numbers are **theoretical budgets**, not permission for any single outage to last that long.

| Target | Max downtime in 30 days (43,200 min) | Max downtime in 365 days |
| --- | ---: | ---: |
| 99% | 432 minutes = 7 hours 12 minutes | 87 hours 36 minutes |
| 99.9% | 43.2 minutes | 8 hours 45 minutes 36 seconds |
| 99.95% | 21.6 minutes | 4 hours 22 minutes 48 seconds |
| 99.99% | 4.32 minutes | 52 minutes 33.6 seconds |

For instance, a 99.95% target over 30 days allows **21.6 minutes of downtime** if measured by time. A single 15-minute outage blocking order creation consumes roughly **69.4%** of that period's budget, even though it met a 15-minute RTO for that incident.

For **request-ratio SLIs**, the budget is a number of bad requests allowed, not directly minutes. During peak hours, 5 minutes of errors can impact more requests than 15 minutes overnight. Choose a consistent measurement method and publish the window: calendar month, rolling 30 days, or quarter.

### What Is an Error Budget For?

An **error budget** is the permissible margin of failure within a service objective. For example, a 99.95% request-based SLO permits up to 0.05% of eligible requests to fail the "good" bar in that window. When budget burns too fast, engineering teams can slow risky releases, prioritize reliability fixes, and strengthen rollout safeguards. It balances product velocity against operational risk—it is not a "quota to intentionally cause outages".

## 4. RTO and RPO: Two Questions Distinct from Uptime

When a database or infrastructure zone fails, define both recovery time and allowable data loss:

| Metric | Question | Example |
| --- | --- | --- |
| **RTO — Recovery Time Objective** | How quickly must service recover after interruption? | After primary loss in one zone, write API works again within 15 minutes |
| **RPO — Recovery Point Objective** | How much previously committed data can be lost? | On failover to async replica, tolerate losing at most 60 seconds of recent commits |
| **Availability SLO** | Over the full observation window, what minimum good service rate is required? | At least 99.95% of valid write requests per 30 days meet criteria |
| **Retention period** | How long must data remain stored during normal operations? | Business history 3 years, cache 10 minutes |

**RTO is not the total downtime budget.** A 15-minute RTO is a target per incident; three 12-minute incidents still blow past a 21.6-minute monthly budget for 99.95% time-based SLO. Conversely, high monthly uptime does not prevent violating RTO during one prolonged incident.

**RPO is not application downtime.** A 0-minute RPO for a stated fault means zero acknowledged transactions may be lost during recovery. It can require synchronous/quorum replication verified under real config; never promise "RPO = 0 for all disasters" with only one primary and an asynchronous replica.

If backups run nightly without continuous transaction log archiving, restoring from backup could lose nearly a full day of changes. With PostgreSQL or supported DBMSs, base backups plus WAL archiving for point-in-time recovery achieve tighter RPOs, contingent on log shipping cadence, backup verification, and actual restore behavior.

## 5. Identifying Failure Domains and Data Impact

List components that can fail and check whether they share single points of failure:

```mermaid
flowchart LR
    U["Client"] --> LB["Gateway / load balancer"]
    LB --> A["Java instance A"]
    LB --> B["Java instance B"]
    A --> Pool["Connection pools"]
    B --> Pool
    Pool --> P[("Database primary")]
    P -. "Replication" .-> R[("Replica")]
    P -. "Backup" .-> BK[("Backup storage")]
    R -. "Can be promoted" .-> Pool
```

This diagram shows only logical dependencies. To survive **availability zone** loss, app instances, databases, and failover orchestration must physically reside in independent fault domains. Two replicas on one host or sharing one faulty disk array provide no real independence.

| Incident | Symptom at Java API | Mitigations to consider |
| --- | --- | --- |
| One JVM stops/redeploys | In-flight requests fail; traffic shifts to peers | Multiple instances, readiness probes, graceful shutdown, idempotency |
| Connection pool exhausted | Threads wait for connections, timing out despite healthy DB | Concurrency caps, timeouts, pool sizing, monitoring |
| Primary DB fails | Writes fail; reads may also drop | Eligible replica, election/promotion, endpoint switch, reconnect |
| Network partition | App loses DB or nodes lose contact | Fencing/quorum, prevent dual primaries, consistency-first policies |
| Zone outage | Multiple services fail if co-located | Multi-zone deployment, tested failover orchestration |
| Region outage | Primary cluster and local infra go down | Cross-region DR if required; independent recovery of data, network, DNS, IAM |
| Accidental delete or bad migration | Bad writes replicate to replicas | Backups/PITR, recovery procedures, data validation |
| Heavy queries or lock contention | Tail requests time out, potentially exhausting pool | Indexes, load limits, timeouts, workload isolation, monitoring |

Every availability requirement must bind to a **specific failure scenario**. "Survive host failure" differs from "survive zone failure", which differs from "zero data loss on full region outage".

## 6. Persistence Design Options by Availability Level

| Option | Capabilities and trade-offs | When appropriate |
| --- | --- | --- |
| Single DB instance, periodic backups | Simple, low cost; host failure typically requires manual recovery with notable downtime | Internal apps with generous RTO and tight budgets |
| Primary + standby/replica across hosts or zones | Role switch reduces downtime when failover is automated and tested | Online business systems needing single-fault recovery |
| Asynchronous replication | Lower write latency impact; replication lag risks losing newest commits on failover | Tolerates non-zero RPO under defined faults |
| Synchronous/quorum replication | Reduces data-loss window per commit policy; adds latency and may halt writes if quorum unavailable | Prioritizes avoiding lost acknowledged commits over write availability in some faults |
| Multi-region / independent DR region | Survives regional outages per config; higher cost, latency, ops, and failover/failback complexity | Explicit cross-region RTO/RPO requirements |
| Cache / read replica | Scales reads and enables graceful degradation; must manage stale reads | Reads tolerating eventual consistency; never replaces primary for writes |

**No option optimizes cost, latency, consistency, and partition availability simultaneously.** During a network split, avoiding conflicting dual-primary writes requires halting writes on the minority side lacking quorum. Evaluate write availability under data-protection policies, not just server counts.

Distinguish clearly:

- **Replication:** propagates state to replicas for reads/failover; does not recover from accidental deletes, corruption, or logical bugs replicated downstream.
- **Backups and PITR:** restore state prior to data corruption; restores can take time and must be tested.
- **Connection endpoints/failover:** after primary promotion, Java pools may retain dead connections, stale DNS, or broken transactions. HA diagrams do not deliver RTO if clients fail to reconnect.
- **Read/write split:** write APIs must hit primary; replica reads need freshness rules, especially on "just saved" screens.

## 7. Using an RTO Budget to Plan Failover

Suppose the product targets **15-minute RTO after primary failure in one zone**. Measure until business operations read and write accurately again—not merely until the database reports "healthy".

Illustrative time breakdown:

| Step | Target duration |
| --- | ---: |
| User/monitoring detection | 2 minutes |
| Incident confirmation and failover decision | 2 minutes |
| Select/promote replica, prevent split-brain | 3 minutes |
| Route new endpoint, Java app opens new connections | 2 minutes |
| Verify writes, reads, and in-flight requests | 3 minutes |
| **Total expected time** | **12 minutes** |
| **Remaining buffer to RTO** | **3 minutes** |

These are **design assumptions**, not live operational benchmarks. Measure on near-production environments and data; failover time fluctuates with load, log volume, replication lag, DNS/cache TTLs, lease/quorum timers, open transactions, and JDBC pool behavior.

Note the sequence:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Java API
    participant P as Failing Primary
    participant H as HA Controller / Standby
    C->>A: Send write request
    A->>P: JDBC transaction
    P--xA: Connection dropped
    A-->>C: Timeout/transient error or unknown outcome
    H->>H: Confirm fault, quorum/fencing
    H->>H: Promote eligible standby
    A->>H: Connect to new primary
    C->>A: Retry with same requestId
    A->>H: Query requestId, handle safely
    H-->>A: Authoritative state
    A-->>C: Appropriate response
```

When a connection drops **during commit**, you cannot assume rollback occurred. After recovery, look up by **idempotency key** (stable request ID) to verify outcome before deciding whether to retry; external side effects also need duplicate protection. Unbounded automatic retries hammer the database right while it recovers.

## 8. Java Applications Must Actively Support Availability

Many outages persist for users even after the database recovers because of app behavior:

1. **Connection pools holding dead sockets:** configure connection validation/eviction, bounded acquisition timeouts, and automatic reconnection.
2. **Missing timeout bounds:** hung requests tie up threads and connections, triggering cascading failures. Align gateway, HTTP, pool, and JDBC deadlines consistently.
3. **Retrying non-retryable errors:** validation, constraint, and permission errors will not self-heal; network faults, deadlocks, or serialization failures can be retried conditionally with caps, backoff/jitter, and idempotency.
4. **Long transactions:** holding locks and connections across external calls heightens contention and impedes failover. Split multi-step workflows into smaller stateful transactions.
5. **Coupling liveness to DB health:** if liveness probes kill/restart all pods whenever the DB blips, self-healing creates restart loops that delay recovery. Readiness and liveness probes serve distinct purposes.

Example **minimal read-health check** via JDBC:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

final class DatabaseReadProbe {
    private final DataSource dataSource;

    DatabaseReadProbe(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    boolean canRead() {
        try (Connection conn = dataSource.getConnection()) {
            conn.setReadOnly(true);
            try (PreparedStatement stmt = conn.prepareStatement("SELECT 1")) {
                stmt.setQueryTimeout(2); // Seconds; driver applies best effort.
                try (ResultSet rs = stmt.executeQuery()) {
                    return rs.next();
                }
            }
        } catch (SQLException failure) {
            return false;
        }
    }
}
```

This snippet illustrates connectivity/`SELECT`, which **is insufficient** to conclude the write API is ready, replicas are fresh, or SLOs hold. In production, configure separate timeouts for **pool checkout** and network socket connections; `setQueryTimeout` does not bound all phases. Avoid expensive probe queries from every pod on tight intervals; prefer lightweight checks at sensible frequencies and track SLIs from real traffic.

To verify write readiness after failover, run a tightly scoped synthetic canary whose test data is cleaned up, or verify a safe business transaction in staging. `SELECT 1` succeeding does not prove `INSERT`, constraints, locks, and commits work.

### Timeout Budget Example

If a write API's "good" threshold is 3 seconds, do not set every downstream layer to wait 3 seconds sequentially:

```text
HTTP request: total deadline <= 3 seconds
  -> wait for connection: e.g. <= 300 ms
  -> execute SQL and lock wait: e.g. <= 1,500 ms
  -> mapping/response/network: remaining budget
```

These allocations are illustrative only. Real paths include authentication, commit, round trips, downstream calls, and queue delays; measure p95/p99 and tune accordingly. Retries may consume **remaining** deadline time, stopping once insufficient budget remains for safe completion.

## 9. Monitoring from Both User Perspective and Database Perspective

Track both user-visible outcomes and diagnostic signals:

| Group | Practical metrics | Detects |
| --- | --- | --- |
| Experience SLIs | Share of eligible requests succeeding on time per endpoint/operation | Whether SLOs are being met |
| Latency | p50, p95, p99, timeouts, request queues | Degradation before 5xx spikes |
| Connection pool | Active/idle counts, wait time, checkout timeouts | Pool or DB bottlenecks |
| Queries/transactions | SQL errors, lock waits, deadlocks, long transactions, commit latency | Write-path and data anomalies |
| Replication/HA | Leader state, replication lag, failover duration, eligible replicas | Failover readiness and stale-read/RPO risk |
| Data and backups | Latest backup, copy integrity, tested restore time, WAL/log retention | Recoverability after data corruption |
| Dependencies | DNS/gateway, internal network, auth service, broker | Failure points breaking APIs while DB is healthy |

In Java, link HTTP requests to repository and SQL activity via trace/correlation IDs; avoid high-cardinality metric labels like `userId` or `orderId`. Error logs need error category and request ID for triage, never passwords, access tokens, or sensitive PII.

**Separate read SLIs from write SLIs.** During a primary outage, cached catalog browsing may keep working while order creation rejects writes to protect integrity. Lumping both into one SLI hides broken core functionality.

Alert on **error budget burn rate**, rising errors, threshold-breaching latency, and shrinking recovery margins—do not wait until the monthly budget is already exhausted. Measure freshness from the client side if *read-your-writes* or replication-lag bounds are contractual.

## 10. Runbooks, Drills, and Verifying RTO/RPO

Writing `RTO = 15 minutes` in a doc only states an objective; **evidence** comes from executing failover and recovery checks:

1. **Choose scenarios:** kill primary, sever primary connectivity, lose a zone, inject one-way network partition, corrupt data logically, or lose backups. Each demands different steps.
2. **Record timestamps:** when users first see errors, when alerts fire, when operators/orchestrators decide, when new primary accepts writes, and when APIs actually serve accurately.
3. **Verify data:** compare pre-fault acknowledged requests, ambiguous in-flight commits, and data on the new primary. Measure actual data loss against RPO.
4. **Verify applications:** confirm pools reconnect, callbacks/retries behave safely, traffic routes to the right primary, no split-brain occurs, and replicas/caches honor consistency policies.
5. **Evaluate failback:** when returning to the original cluster, ensure data resyncs without starting two simultaneous writers.
6. **Update runbooks:** record triggers, decision owners, technical commands, verification gates, rollback plans, escalation contacts, and observed constraints.

Failover tests differ from **backup restore** tests. Failover promotes a nearly current replica; backup restore rebuilds from backups and WAL into an isolated environment and verifies queries. Accidental deletes and replicated logical errors typically cannot be fixed by failover.

Run drills safely for the target environment: start in staging with near-production scale and config, then run controlled production exercises where governance allows. Never measure `RTO` purely from how fast a `promote` command runs while ignoring the end-to-end user path.

## 11. Example: Availability Spec for a Java Order Service

Suppose an ordering system serves users continuously. After aligning with stakeholders, the team documents an **illustrative requirement spec** (neither measured data nor a production commitment):

| Item | Illustrative decision |
| --- | --- |
| Core capabilities | Create orders and read accepted order status |
| Write SLI | Share of valid requests committed and answered accurately within 3 seconds |
| Write SLO | 99.95% of eligible requests over a rolling 30-day window |
| Read SLI | Share of eligible reads returning accurate/fresh data within 1 second |
| Read SLO | 99.95% of eligible requests over the same window |
| Single-zone primary failure RTO | Max 15 minutes until write endpoint works properly again |
| Single-zone primary failure RPO | Max 60 seconds of recent data loss, per config and measurements |
| Degraded mode | Allow reads from sufficiently fresh sources; halt order creation if safe commits are impossible |
| Retry contract | Every write carries an idempotency key; status lookup available after timeout |
| Regional outage scope | Set separate targets after evaluating DR requirements and cost; do not extrapolate from single-zone RTO |
| Retention and logical recovery | Backup/PITR per business policy; restore drills timed and verified |

A candidate design might deploy Java instances across two or more zones, primary and standby DBs in separate zones with fencing/quorum failover, stable client endpoints, pools with timeouts and reconnect logic, read/write SLI monitoring, and isolated backups/PITR. With asynchronous replication, measure **actual lag and loss exposure** to see whether 60-second RPO holds; an RPO written on paper proves nothing if replication lag drifts past bounds.

Before approving the design, answer:

- With two 12-minute failovers in one month, does a 99.95% time-based availability target still pass? Over 30 days, **24 minutes exceeds 21.6 minutes**, so it fails even though each incident met the 15-minute RTO.
- If the standby lagged 3 minutes right before promotion, can we claim 60-second RPO? **No**; enforce lag thresholds and explicit policies on accepting loss, waiting for catch-up, or pausing writes.
- If `SELECT 1` succeeds after failover while `POST /orders` times out, is business RTO met? **No**; verify end-to-end write flows.
- If the DB recovers in 5 minutes yet dead pool connections fail requests for 30 more minutes, what is total API outage time? **35 minutes** if the capability remained unavailable throughout; measure from the user's perspective.

## 12. Applied Exercises

**Exercise A — Budget conversion.** An API has a 99.9% time-based SLO over a 30-day window. Calculate the downtime budget. If an incident lasts 30 minutes, how much remains? Check: 43.2 minutes initially, 13.2 minutes remaining if no other outages occur.

**Exercise B — Splitting reads and writes.** A product page may display cached prices up to 2 minutes old, whereas payment creation must never confirm before committing. Write separate definitions for a "good" request and degraded behavior when the primary disconnects.

**Exercise C — Recovering from timeout.** A client sends `requestId=abc`; the app issues `COMMIT` and the network drops before response. After failover, how do we prevent duplicates? Describe querying `requestId` status, validating payload match, and retry policy.

**Exercise D — Budgeting RTO.** Business demands a 10-minute RTO for single-zone failure. Allocate time across detection, decision, promotion, reconnection, and verification with buffer. Name tools/metrics confirming each phase.

**Exercise E — RPO and DR.** An async replica can lag by 90 seconds, whereas business demands max 30-second RPO. List options: changing replication/ack mode, lowering and monitoring lag, delaying promotion, or renegotiating RPO. Describe each option's impact on write availability and latency.

## 13. Storage Requirements Signoff Checklist

- [ ] Identified critical read/write capabilities and what defines a good request.
- [ ] Defined SLIs, SLOs, measurement windows, denominators, timeout/error/maintenance rules, and SLAs if applicable.
- [ ] Converted availability targets into downtime or error budgets matching the **exact SLI type**.
- [ ] Specified separate RTO and RPO for JVM faults, primary/zone failures, region outages, and data corruption as needed.
- [ ] Selected replication/failover models accounting for fault domains, fencing/quorum, consistency, and latency impact.
- [ ] Verified backups/PITR via tested restores; never treated replicas as backups.
- [ ] Configured Java APIs with connection timeouts, query deadlines, reconnect handling, and idempotent retries.
- [ ] Monitored from the API edge, splitting read/write SLIs and tracking errors, latency, lag, and error-budget burn.
- [ ] Maintained runbooks, failover tests, and restore drills timed until **real users can use the service again**.
- [ ] Documented costs, technical limits, and uncovered scenarios; scheduled reviews as traffic or requirements shift.

**Design principle:** persistence availability must be measured by business capability, not merely "database process up". Figures like 99.95%, 15-minute RTO, or 60-second RPO carry meaning only when bound to measurement windows, failure modes, consistency rules, and recovery drills. Defining these upfront lets Java applications maintain reliability, protect data, and invest appropriately in recoverability.
