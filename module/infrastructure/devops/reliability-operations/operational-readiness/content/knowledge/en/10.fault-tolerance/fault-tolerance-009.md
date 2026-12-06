# Verifying Recovery After a Dependency Returns to Service

A dependency reporting healthy status does not mean it has fully recovered. A database may accept connections while replicas lag; a broker may ingest new messages while consumers remain stuck on old offsets; an API provider may return HTTP 200 yet still throttle traffic; DNS may update while processes cling to stale caches. Opening full traffic the moment a single green signal appears can trigger a second outage from synchronized retries, overwhelming backlogs, stale connection pools, or inconsistent data.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, verifying recovery after a dependency returns is essential to proving a service can tolerate faults and return safely to normal operations. Because the module focuses on ownership, SLIs/SLOs, capacity, alerting, runbooks, and incident response, teams need evidence that the dependency genuinely honors its contract, applications reconnected properly, backlogs drain under control, and user experience has stabilized. Operational Readiness Review (ORR) must confirm verification steps, decision authorities, and recovery completion criteria are prepared before production.

Recovery is a staged process with clear phases and exit gates. Teams must distinguish **dependency reachable**, **dependency ready to serve**, **application reconnected and functioning**, **backlog under control**, and **service meeting quality targets again**. These milestones rarely happen at the exact same moment.

## 1. Distinguishing Dependency Return from Full Service Recovery

### 1.1. Recovery Stages

A dependency typically progresses through multiple states after an outage:

| Stage | Meaning | Typical Evidence |
|---|---|---|
| Unavailable | Unreachable or failing required functionality | Timeouts, connection refused, failed health checks |
| Reachable | Network connections reach the endpoint | DNS resolution, TCP connect, or TLS handshake succeeds |
| Protocol-ready | Protocol and authentication succeed | API health response, DB login, broker metadata/auth succeed |
| Functionally-ready | Representative operations complete per contract | Safe read/write, publish/consume, accurate query results |
| Stable under load | Dependency handles ramping load within limits | Stable latency, error rate, saturation, and quotas |
| Application-recovered | Workloads reconnected and processing pending work | Healthy pools, active consumers, advancing workflows |
| Service-recovered | User experience meets quality targets again | SLIs/SLOs restored, backlogs and lingering errors controlled |

Never jump directly from `Unavailable` to `Service-recovered` based on a ping or health endpoint alone. A health endpoint may only prove the dependency's process is running while business operations still fail due to database recovery, quotas, permissions, or unready data.

### 1.2. Dimensions to Verify

Verify recovery across multiple dimensions:

- **Connectivity:** DNS, routes, TCP/UDP, TLS, proxies, private endpoints, and connection pools.
- **Identity and permissions:** credentials, tokens, certificates, IAM/ACLs, and authorization policies.
- **Functionality:** read/write calls, publish/consume, API contracts, and business outcomes.
- **Data:** consistency, replication, durability, event ordering, and reconciliation.
- **Capacity:** throughput, latency, quotas, connection caps, CPU, memory, and I/O.
- **Work progress:** queue lag, oldest message age, retries, DLQs, and stuck workflows.
- **User experience:** success rate, latency, freshness, and completion deadlines.
- **Operability:** dashboards, alerts, runbooks, on-call, and escalations working normally.

### 1.3. Scoping Recovery Verification

Identify which dependencies failed, which services were affected, which regions/zones/tenants were involved, and which business flows degraded. A provider may recover in one region while still failing in another; a database primary may be online while read replicas still lag behind. Verification scope must cover every impacted path and downstream dependency.

Do not assume every component requires identical testing. Prioritize critical flows, data at risk of divergence, and deferred work. Explicitly document out-of-scope items and why.

## 2. Establishing Recovery States and Decision Authority

### 2.1. Reference Recovery State Model

A simple state model helps on-call understand where the service stands and which actions are permitted.

```mermaid
stateDiagram-v2
    [*] --> DEGRADED
    DEGRADED --> DEPENDENCY_RETURNING: dependency reports recovery
    DEPENDENCY_RETURNING --> VALIDATING: verify connectivity and contract
    VALIDATING --> CONTROLLED_RESUME: mandatory checks pass
    VALIDATING --> DEGRADED: checks fail
    CONTROLLED_RESUME --> DRAINING: ramp traffic and work incrementally
    DRAINING --> STABILIZING: backlog and retries controlled
    DRAINING --> DEGRADED: errors or saturation recur
    STABILIZING --> RECOVERED: stability criteria met
    STABILIZING --> DEGRADED: SLIs worsen or dependency fails again
    RECOVERED --> [*]
```

State names may differ across organizations. What matters is that every transition has entry gates, a confirming owner, and permitted actions. Never let automation throw open 100% traffic simply because a dependency health check turned green before functional and capacity checks pass.

### 2.2. Roles During Recovery

| Role | Responsibility |
|---|---|
| Incident Commander | Coordinates response, confirms severity, delegates tasks, authorizes stage transitions |
| Dependency Owner | Confirms root cause, status, active limits, and dependency serving capability |
| Service Owner | Verifies service behavior, business risk, and recovery acceptance criteria |
| SRE/Operations | Monitors telemetry, controls traffic, queues, retries, and stability checks |
| Data Owner/DBA | Verifies consistency, replication, backup/restore, and reconciliation |
| Security/Identity Owner | Verifies credentials, certificates, tokens, policies, and access permissions |
| Communications Lead | Updates stakeholders and users per communication procedures |
| Release/Change Manager | Logs emergency changes, rollback paths, and change closure |

In smaller teams one person may hold several roles, yet decision authority must still be explicit. The Dependency Owner can certify their own system is up; the Service Owner must still verify the consuming service has recovered.

### 2.3. Pre-Defining Stage Transition Criteria

Before an incident occurs, define:

- Who can authorize starting `controlled resume`.
- Mandatory checks required before reopening traffic.
- Initial traffic percentage or concurrency cap permitted.
- Signals forcing an immediate halt or return to degraded mode.
- Who can run replays, retries, reconciliations, or data fixes.
- Minimum observation window and workload cycles required.
- Conditions for closing the incident and returning to steady-state operations.

If an authorized approver is unavailable, hold at the current controlled state and escalate via incident procedures. Never treat silence as approval.

## 3. Preparing Before the Dependency Returns

Effective recovery begins while the dependency is still down. During degraded mode, preserve diagnostic evidence and prevent creating unprocessable work.

Preparation steps:

1. Identify affected dependencies, endpoints, regions, and services.
2. Record outage start time, last known good timestamp, and impacted requests/jobs.
3. Inspect retry policies, circuit breakers, queues, DLQs, and uncertain-outcome operations.
4. Throttle or pause non-essential workloads that swell backlogs or add pressure.
5. Preserve events, request IDs, transaction IDs, offsets, checkpoints, and logs needed for reconciliation.
6. Identify data at risk of being missing, duplicated, delayed, or out of order.
7. Prepare safe synthetic tests or probes that create no real business side effects.
8. Verify spare capacity in both the dependency and application ahead of traffic resumption.
9. Prepare dashboards, alerts, runbooks, and responders for controlled resume.
10. Agree on stop conditions in case the dependency relapses or backlogs fail to shrink.

Where possible, pause automatic retries or lower retry rates while the dependency is down. When it returns, stop client fleets from retrying simultaneously. Retain queued work safely and replay under control after validation.

## 4. Verifying the Dependency Is Truly Ready

### 4.1. Testing from Network Layer Up to Business Function

Verify layer by layer from infrastructure basics up to business operations:

| Layer | Check | Question to Answer |
|---|---|---|
| DNS/service discovery | Resolve hostnames and endpoints | Does resolution point to the right endpoint/region? |
| Routing/network | Routes, firewalls, private endpoints, VPNs | Is a stable path open from the actual workloads? |
| Transport | TCP/UDP connect and socket behavior | Can connections be established reliably? |
| TLS | Handshake, certificates, hostnames, trust chains | Are encryption and peer verification valid? |
| Authentication | Tokens, certificates, credentials, workload identities | Are callers properly authenticated? |
| Authorization | Roles, scopes, ACLs, policies | Do callers have needed permissions for required actions? |
| Protocol | Health/readiness, API versions, DB protocol, broker metadata | Are protocols and versions compatible? |
| Function | Safe read/write/publish/consume tests | Do representative operations finish accurately? |
| Capacity | Latency, errors, quotas, connections, saturation | Can the dependency sustain rising load? |

Run checks from the actual production workload network namespace, identity, and path—or an equivalent environment. An operator's laptop reaching an endpoint does not prove pods/services share the same DNS, routing, certificates, or IAM policies.

### 4.2. Distinguishing Liveness, Readiness, and Synthetic Tests

- **Liveness** checks whether a process is alive or needs restarting. Never couple liveness directly to external dependencies if a dependency outage would force the entire fleet into restart loops.
- **Readiness** checks whether an instance can accept traffic. If a dependency is mandatory for all requests, readiness can reflect its availability; if it affects only a secondary feature, degrade gracefully instead of pulling healthy capacity offline.
- **Synthetic tests** execute representative user-like flows end-to-end from close to the user or workload. Use dedicated safe test accounts and data with cleanup or idempotency.

An HTTP 200 from `/health` does not confirm database queries, message publishing, or business transactions work. Health checks need appropriate depth without placing heavy load on dependencies when polled frequently.

### 4.3. Verifying Stability Across Multiple Samples

A single passing request may just be luck or hit one healthy replica. Repeat probes over a meaningful interval across multiple replicas/zones and representative operations. Watch error rates, latency, connection resets, quota headers, and saturation signals.

Never run heavy load tests to prove health while a dependency is freshly recovering. Start with small probes and ramp carefully. The Dependency Owner should communicate any temporary capacity limits during recovery.

## 5. Verifying Application-Side Reconnection

Even after a dependency is healthy, applications can keep failing due to stale connections or cached state.

Common issues to check:

- Connection pools holding sockets closed by the peer during the outage.
- DNS caches or pools still pointing to old IPs after failover.
- TLS sessions or certificates that expired or rotated mid-incident.
- Tokens, credentials, or secret leases revoked or expired.
- Circuit breakers still stuck open or incomplete half-open cycles.
- Client libraries stuck in long reconnect/backoff loops.
- Consumers paused, stripped of partition assignments, or failing to poll.
- Threads/executors or semaphores holding stuck tasks without releasing slots.
- Instance readiness flags failing to flip back after dependency recovery.

### 5.1. Connection Pools and Reconnection

Inspect active/idle/pending connections, creation failures, acquisition timeouts, and connection validation. Pools may need to evict stale sockets or rebuild connections per library policy. Never restart all replicas at once if doing so would trigger a connection storm against the dependency.

If client refreshes or restarts are needed, roll them in small batches while tracking new connection rates and handshake latency. Confirm every replica connects to the proper post-failover endpoint. For databases, verify connections reach the right primary/replica roles—not just that login succeeds.

### 5.2. Circuit Breakers and Half-Open Probing

Circuit breakers typically move from `OPEN` to `HALF_OPEN` after a cooldown. In half-open, only a bounded number of probes pass through to test the dependency. If configured success criteria are met, the breaker closes; otherwise it reopens.

When verifying:

- Check breaker state across all relevant instances or routes.
- Ensure probes cause no unintended side effects.
- Bound half-open call counts to avoid bursts.
- Verify evaluation windows and pass/fail thresholds.
- Ensure client retries do not multiply probe volume.
- Watch for breaker flapping (closing and immediately reopening).

Never manually force breakers closed before verifying dependency stability. If a manual reset is required, log a change record and monitor closely afterward.

## 6. Resuming Retries Safely

Retries help recover interrupted operations, yet they are also the biggest source of post-outage load spikes. Many instances retrying in lockstep cause retry storms that re-overwhelm a recovering dependency.

### 6.1. Classifying Operations Before Retrying

| Operation Type | Appropriate Action |
|---|---|
| Read-only and repeat-safe | Can retry within deadline using backoff and jitter |
| Write with idempotency key | Retry using the exact same key and inspect existing outcomes |
| Non-idempotent write | Query status or reconcile before retrying |
| Uncertain outcome | Mark pending/unknown; verify actual state first |
| Permanent business error | Do not retry automatically; handle per business rules |
| Expired message/job | Discard or handle per approved business policy |

For instance, a client timeout calling a payment provider does not prove no charge happened. Retrying with a fresh key risks double-charging. Reuse the same idempotency key or query the provider first.

### 6.2. Retry Budgets, Backoff, and Jitter

Retry policies require maximum attempts, overall deadlines, exponential backoff, and jitter. Cap retries as a fraction of normal traffic or concurrent calls. While a dependency is still fragile, keep retry rates low and raise limits only after metrics stabilize.

Never enable every retry queue simultaneously. Prioritize by criticality, item age, and business impact. Urgent or near-deadline items can process first per policy; expired items should be cleanly dropped so they do not waste capacity.

### 6.3. Checking Retry Amplification

When clients, gateways, services, and SDKs all retry, one logical request triggers multiple calls. Document attempt caps per layer and total amplification. As traffic reopens, track:

- Retry rate per dependency and operation.
- Attempts per business transaction.
- Retry success vs. retry failure ratio.
- New traffic vs. replayed traffic ratio.
- Dependency quota/rate-limit responses.
- Circuit breaker state and connection errors.

If retries climb while completed throughput stalls, halt retry expansion and diagnose the cause. Never let retries mask permanent errors or swell backlogs.

## 7. Managing Backlogs and Draining Queues

After an outage, queues, outboxes, schedulers, and workflow stores often hold substantial deferred work. A dependency may handle live traffic yet lack headroom for both live traffic and full-speed backlog draining.

### 7.1. Estimating Drain Time

Let:

- \(B\): number of backlogged items to process.
- \(\mu\): maximum sustainable consumer/dependency throughput (items/second).
- \(\lambda\): arrival rate of new items (items/second).

When \(\mu > \lambda\) and rates are roughly steady, approximate drain time is:

\[
T_{drain}\approx\frac{B}{\mu-\lambda}
\]

For example, with 120,000 backlogged messages, consumers sustainably processing 500 messages/second, and new arrivals at 200 messages/second, net drain capacity is 300 messages/second—giving roughly 400 seconds to drain. This is an idealized estimate; real duration varies with message size, errors, partitioning, batching, downstream quotas, and traffic fluctuations.

If \(\mu \le \lambda\), the backlog cannot drain sustainably. Safely add capacity, throttle incoming traffic, pause non-essential workloads, or reschedule jobs. Raising consumer concurrency will not help if the bottleneck sits in the database or provider.

### 7.2. Ordering and Prioritization

Before draining, check:

- Which messages/jobs remain valid and within deadlines.
- Which messages risk duplicate execution or out-of-order updates.
- Which partitions/tenants hold unusually deep backlogs.
- Which jobs directly affect users or critical data.
- Which DLQ items need individual triage instead of blanket replay.
- Which items need reconciliation prior to replay.

Never replay an entire DLQ or stale queue without triage. Poison messages will crash consumers repeatedly; stale events can overwrite newer state; already-completed external jobs can trigger duplicate side effects.

### 7.3. Staged Backlog Draining

A reference sequence:

1. Confirm the dependency has capacity headroom for both live traffic and backlog.
2. Start with a small consumer group or subset of partitions.
3. Monitor processing rate, errors, retries, DB pools, and dependency latency.
4. Scale concurrency incrementally while metrics stay within bounds.
5. Reserve capacity bounds for critical live user traffic.
6. Halt scaling if latency, errors, or saturation spike.
7. As backlogs clear, verify oldest message age and workflow age return to targets.
8. Process DLQs and reconciliations under separate workflows.

### 7.4. Distinguishing Backlog Count from Backlog Age

Queue depth shows item counts, not how long the oldest item has waited. A shallow queue containing one critical message delayed for hours can cause major business impact. Track oldest message age, processing lag, deadline misses, and completion rates together.

## 8. Verifying Data and Business State

One of the most critical post-outage steps is determining what actually executed on the remote side when callers received no response. Never conclude an operation never happened solely from caller-side error logs.

### 8.1. Types of Divergence That Can Occur

- Transaction committed at the dependency while local state stayed pending.
- Event published while the producer failed to record completion.
- Consumer updated data before crashing prior to ACK, triggering redelivery.
- Read replicas lagging behind the primary.
- Requests submitted multiple times across retries.
- Workflows finishing partial steps without running compensation.
- Schedulers skipping a window or firing twice upon recovery.
- Caches holding stale data after the source of truth changed.

### 8.2. Reconciliation

Reconciliation compares state across authoritative systems to detect and repair discrepancies. A reconciliation procedure must specify:

- Authoritative source of truth for each business attribute.
- Stable join keys such as transaction ID, event ID, or business key.
- Time window to audit.
- Rules classifying missing, duplicate, delayed, mismatched, and unknown items.
- Which automated fixes are safe versus requiring human approval.
- Output logging, owners, and audit trails.

Never blindly overwrite authoritative data merely because two systems disagree. Verify the true source and commit timestamp before correcting state. For financial transactions, customer entitlements, or irreversible changes, enforce review/approval workflows.

### 8.3. Idempotency and Deduplication

When replaying messages or retrying requests, reuse the same business ID/event ID/idempotency key to prevent duplicate side effects. Consumers should record processed event markers inside the same transaction as local state updates wherever storage semantics permit. Deduplication record retention must outlast the longest plausible replay window.

Where idempotency cannot be guaranteed, query remote state before re-executing or route to manual review. Mark uncertain operations clearly; never sweep all pending records to failed and rerun them automatically.

### 8.4. Replication and Consistency

For replicated databases or data platforms, verify replication lag, replay positions, checksums, or data reconciliation proportional to risk. If applications read from replicas, verify read-after-write behavior and freshness SLIs. Never route full read traffic to lagging replicas when users require up-to-date state.

For caches, define post-failover invalidation/refresh behavior. Caches may hold pre-outage values or partial entries. Flushing an entire cache at once risks a cache stampede; refresh selectively by scope using bounded TTLs and concurrency limits.

## 9. Verification by Dependency Type

### 9.1. Databases

When a database returns:

- Verify primary/leader role and endpoint discovery target the right node.
- Verify authentication, authorization, and TLS.
- Complete safe read/write checks against expected schemas/versions.
- Verify acceptable replication lag, recovery state, and transaction logs.
- Ensure connection pools purge stale sockets without creating reconnect storms.
- Confirm headroom in locks, active sessions, CPU, I/O, and connection limits.
- Verify backup/restore or point-in-time recovery results if executed.
- Reconcile transactions with uncertain outcomes.

Do not stop at `SELECT 1`. Test representative operations without mutating real business data during probes. If write checks are needed, use restricted test schemas/tables or test records with cleanup.

### 9.2. Message Brokers and Event Streaming

Verify broker metadata, leader/partition availability, auth, producer publishes, consumer subscriptions, and ACKs. Then verify offsets/checkpoints, consumer group membership, lag, oldest message age, and DLQs.

Consumers may need restarts or partition rebalancing; never scale concurrency past partition counts or downstream limits. Event replays must uphold ordering, idempotency, and schema compatibility. Watch publish vs. consume rates together to confirm backlogs truly shrink rather than shifting across partitions.

### 9.3. HTTP/API Providers

Check DNS, TLS, tokens/credentials, endpoint versions, quotas, and response semantics. A provider may return HTTP 200 on health endpoints while business APIs remain rate-limited or specific regions remain impaired.

Verify idempotency keys, status-query APIs, and `Retry-After` behavior. For uncertain outcomes, query transaction status before resending. Ramp request rates gradually while watching 429s, 5xx errors, p95/p99 latency, and provider quota headers.

### 9.4. DNS, Networking, and Certificates

Verify resolution from the actual workloads, TTLs/caches, post-failover endpoints, routes, and allowlists. Check TLS handshakes, hostnames, trust chains, certificate validity, and mTLS identities. Processes caching DNS or pinning old IPs may need controlled client/connection refreshes.

If certificates or secrets rotated during the outage, verify every replica loaded the new version. Checking that the secret manager holds a new version is not enough; running processes must actually use it.

### 9.5. Identity Providers and Secret Managers

Verify token issuance/validation, JWKS/key refresh, clock skew, client credentials, workload identities, and permissions. If signing keys rotated, verify key-set caches refreshed and valid tokens inside overlap windows still honor policy.

For secret managers, verify API availability, authorization, lease renewals, and secret versions. Never fall back to revoked credentials. For cached secrets, confirm TTLs, expiration timestamps, and fail-closed rules.

### 9.6. Object Storage and File Services

Verify bucket/container endpoints, permissions, uploads/downloads, checksums, multipart completions, and lifecycle policies. Confirm objects persist durably and read back accurately. For timed-out uploads, inspect existing objects/versions before re-uploading to prevent duplicates or unintended overwrites.

## 10. Resuming Traffic and Concurrency Incrementally

Once dependencies pass required checks, reopen traffic in controlled steps. Ramp speed should reflect capacity tests, current load, backlogs, and dependency limits.

An illustrative ramp might step through 1%, 5%, 20%, 50%, and 100% traffic. These percentages are not rigid rules; take smaller steps for high-risk operations or fragile dependencies. Hold each step long enough to observe errors and saturation.

At every step, verify:

- Request success rate and latency per operation.
- Dependency errors, timeouts, rate limits, and circuit breaker state.
- Connection pool waits, active/pending sockets, and reconnect rates.
- Thread/executor queues, rejected tasks, and CPU/memory.
- Queue depth, oldest message age, and completion rates.
- Data consistency, duplicates, and reconciliation findings.
- Critical user-journey SLIs/SLOs.

If any metric breaches stop thresholds, pause ramping and drop back to the prior stage or degraded mode. Never keep ramping simply because aggregate error rates look low if a single critical feature is failing heavily.

### 10.1. Balancing Headroom Between Live Traffic and Backlogs

Partition dependency capacity across live traffic, retries, and backlogs. If a database sustains 1,000 queries/second cleanly, never hand all capacity to backlog consumers and starve user-facing APIs into timing out. Enforce separate quotas or concurrency caps tuned to SLOs.

### 10.2. Preventing Reconnect and Cache Stampedes

Post-outage, thousands of instances may reconnect, refresh tokens, fetch JWKS, or rebuild caches simultaneously. Use jitter, staggered reconnects, connection initialization caps, single-flight cache refreshes, and rate limits. Monitor connection creation rates and upstream bursts.

## 11. Determining When the Service Has Stabilized

Never close an incident right after one successful test. Require a stability window long enough to cover representative workload cycles.

### 11.1. Stability Criteria

Depending on the service, require:

- Success rates and latencies back within target thresholds for the agreed window.
- Dependency errors/timeouts and circuit breakers free of flapping.
- Headroom in connection pools, threads, and compute resources.
- Queue backlogs draining on schedule with oldest message age within limits.
- Retry rates back to baseline and DLQs not growing unexpectedly.
- Pending/unknown workflows triaged or assigned to owners.
- Critical data reconciled or covered by an approved open remediation plan.
- Zero replicas left on stale endpoints, credentials, or config revisions.
- Dashboards and alerts healthy; on-call ready to handle new incidents.

### 11.2. Choosing the Observation Window

The stability window should span at least one representative cycle of critical work. For continuous APIs, pick an interval with enough samples across peak/normal traffic. For hourly or daily jobs, watch through the next scheduled run. For replication or backups, wait for lag/restore metrics to meet targets.

During low traffic, supplement evidence with synthetic tests or controlled workloads, clearly distinguishing synthetic metrics from live user traffic. Never declare an SLO met based on a handful of test calls.

### 11.3. Technical Recovery vs. Business Recovery

An API might return 200 OK while pending transactions remain unreconciled; a broker might have zero backlog while critical messages sit in a DLQ; a job might succeed yet produce duplicate records. Both the Service Owner and Business Owner must confirm business outcomes are sound—not just green infrastructure panels.

## 12. Metrics and Dashboards for Recovery

Recovery dashboards should highlight whether each phase is advancing cleanly.

| Group | Suggested Metrics | Question |
|---|---|---|
| Dependency health | Success/error rate, latency, health/readiness, quota responses | Is the dependency honoring its contract? |
| Connectivity | DNS errors, connect/TLS errors, connection creation, reconnect rate | Are workloads connected stably? |
| Circuit breakers | Open/half-open/closed states, probe pass/fail | Is traffic reopening safely? |
| Retries | Retry attempts, retry success, attempts per transaction | Are retries amplifying load? |
| Queues | Depth, oldest age, enqueue/dequeue rates, lag | Is backlog draining and still timely? |
| Consumers/workers | Active workers, processing rate, errors, timeouts, DLQs | Is deferred work finishing cleanly? |
| Data correctness | Duplicates, mismatches, missing records, reconciliation backlog | Is data consistent? |
| Capacity | Pool waits, active connections, CPU, memory, I/O, saturation | Is there enough headroom to raise traffic? |
| User journeys | SLI success, latency, freshness, completion | Are users receiving accurate results? |
| Recovery progress | Incident state, traffic step, open items, recovery ETA | Is there evidence to advance stages? |

Segment metrics by dependency, operation, region/zone, and workload class wherever localized issues could hide. Avoid labels with transaction IDs or personal data. Confirm telemetry pipelines themselves recovered; blank dashboards caused by broken collectors must never be mistaken for zero errors.

## 13. Alerting During and After Recovery

Some alerts may need temporary tuning during recovery to curb noise, yet never mute data-integrity or user-impact alerts without compensating checks.

Critical alerts include:

- Dependency errors/latency breaching thresholds or health flapping.
- Circuit breakers reopening after reaching half-open/closed.
- Spikes in retry rates or request amplification.
- Connection creation / reconnect storms.
- Queue oldest age or backlog failing to drop as projected.
- Rising consumer lag, DLQs, or processing failures.
- Database replication lag, lock waits, or connection saturation.
- Workflows stuck in pending/unknown past deadlines.
- Reconciliation mismatches or duplicate side effects.
- User SLIs failing to return to target within the expected window.

Every alert needs an owner, severity, dashboard, and first response action. Any maintenance window or silence created during an incident must have an expiration and an owner responsible for re-enabling it. Never leave silences active after incident closure.

## 14. Recovery Verification Runbook

Runbooks should specify sequence, permissions, pass/fail criteria, and rollback steps. Sample workflow:

1. Incident Commander confirms the Dependency Owner reports recovery and maps remaining affected scope.
2. Dependency Owner shares status, active limits, endpoints/regions, and any changes made during recovery.
3. SRE checks DNS, routes, TLS, authentication, and connectivity from live workloads.
4. Service Owner validates representative functional operations and business state.
5. Verify connection pools, client states, circuit breakers, consumers, and schedulers.
6. Confirm zero missing/duplicate data; run reconciliation as needed.
7. Assess capacity and set initial traffic/concurrency caps.
8. Ramp traffic or drain backlogs incrementally while watching dashboards and alerts.
9. Halt or roll back one stage immediately if any stop condition triggers.
10. Verify the stability window, SLIs/SLOs, backlogs, DLQs, and open actions.
11. Incident Commander and Service Owner decide to close the incident or hold in hypercare.
12. Record timeline, evidence, decisions, and post-incident follow-ups.

### 14.1. Stop Conditions

Halt traffic ramping or backlog draining immediately if:

- Dependency errors/latency climb again or quotas breach.
- Circuit breakers repeatedly reopen.
- Pool acquisition timeouts, connection creation, or thread queues cross thresholds.
- Backlogs grow rather than shrink after starting consumers.
- DLQs or duplicates climb abnormally.
- Data reconciliation uncovers serious divergence.
- User SLIs fall below acceptable bounds.
- Telemetry drops out, leaving status unverifiable.

When stopping, preserve work state and data, lower concurrency, or revert to degraded mode per runbook. Never purge queues or reset offsets just to turn dashboards green.

## 15. Example: Joint Recovery of a Database and Payment Provider

Suppose an ordering service depends on an internal database and an external payment provider. During an outage, the API accepted several requests where callers timed out; some payment requests have uncertain outcomes; order-processing consumers paused and queues grew.

When both the database and provider report back online, the team does not turn all workers back on at once. A safe sequence:

1. Verify database primary, replication, read/write behavior, connection caps, and workload permissions.
2. Verify payment endpoints, TLS, credentials, quotas, and status-query API functionality.
3. Inspect order/payment IDs with uncertain outcomes; query the provider before retrying anything.
4. Refresh connection pools in small replica batches while watching reconnect rates.
5. Reopen live API traffic at a low cap while holding tight payment concurrency bounds.
6. Execute one safe test transaction using an idempotency key and validate end-to-end results.
7. Start consumers at low concurrency; monitor queue age, DB pools, provider latency, and duplicates.
8. Scale consumer concurrency up only as backlogs drop and SLIs stay stable.
9. Run full reconciliation across the outage window; classify missing, duplicate, and unknown records.
10. Wait for critical scheduled jobs, DLQ triage, and the SLI stability window before closing the incident.

Here, both the database and provider could be reachable while the overall workflow remains unrecovered until payment states reconcile. Only once order, payment, and inventory states align, deferred work clears, and users see accurate results can the Service Owner certify business recovery.

## 16. Recovery Verification Record Template

Store a structured record inside the incident ticket or operations log so every decision remains traceable.

```yaml
recovery_verification:
  incident_id: "[incident identifier]"
  service: "[service name]"
  dependency: "[dependency name]"
  affected_scope:
    environments: [production]
    regions: ["[affected region]"]
    operations: ["[affected operation]"]
  dependency_owner: "[owner]"
  service_owner: "[owner]"
  incident_commander: "[commander]"
  checks:
    - name: connectivity
      status: PASS
      evidence: "[DNS/TLS/connectivity test reference]"
    - name: functional_operation
      status: PENDING
      evidence: "[safe transaction test reference]"
    - name: data_reconciliation
      status: PENDING
      evidence: "[reconciliation report reference]"
    - name: capacity
      status: PENDING
      evidence: "[pool/latency/backlog dashboard]"
  controlled_resume:
    initial_traffic: "[approved percentage or concurrency]"
    max_concurrency: "[approved limit]"
    stop_conditions: "[dashboard/alert criteria]"
  recovery_window:
    start: "[timestamp]"
    end: null
    required_workload_cycles: "[defined cycles]"
  decision:
    status: IN_PROGRESS
    decided_by: null
    decided_at: null
    rationale: "Awaiting functional, data and capacity verification"
  open_actions:
    - description: "[remaining action]"
      owner: "[action owner]"
      due: "[date/time]"
```

This template illustrates structure only. Every `PASS` status must link to concrete evidence; never mark checks as passed merely because the dependency owner announced recovery. Never store credentials, tokens, or sensitive personal data in verification records.

## 17. Testing Recovery Procedures Before Production

Do not wait for a real outage to learn whether recovery steps work. Rehearse in pre-production or controlled environments across scenarios such as:

- Stopping and restarting a dependency.
- Changing DNS endpoints via failover.
- Resetting connections mid-request.
- Rotating credentials/certificates while a dependency is unavailable.
- Cycling circuit breakers open → half-open → closed.
- Accumulating queue backlog and draining under concurrency caps.
- Crashing consumers before/after commit and ACK.
- Returning 429/5xx or timeouts from providers with uncertain outcomes.
- Database replica lag or failover shifting endpoints.
- Reconciliation catching missing/duplicate records.

For each drill, record when the dependency returned, time to application recovery, time to drain backlog, duplicate errors, data discrepancies, and SLI outcomes. Also test halting recovery when a check fails. Drills must have strict scope, observers, and abort criteria to protect unrelated workloads.

### 17.1. Measuring Recovery Time

Track intervals such as:

- `T_dependency`: from stable dependency restart until reaching functional-ready.
- `T_reconnect`: from dependency readiness until workloads reconnect cleanly.
- `T_backlog`: time to drain backlogs and deferred work below threshold.
- `T_reconcile`: time to identify and resolve data divergence.
- `T_service`: from dependency return until user SLIs satisfy stability criteria.

Never add these intervals mechanically when steps overlap in parallel. Document exact start/stop timestamps and measurement scope so results compare cleanly across drills.

## 18. Common Mistakes When Verifying Recovery

| Mistake | Consequence | Remedy |
|---|---|---|
| Relying only on ping or health endpoint | Dependency is reachable yet business calls still fail | Verify protocol, auth, functional ops, and capacity |
| Opening 100% traffic immediately | Retry storms, reconnect storms, and secondary overload | Controlled resume and concurrency limits |
| Re-enabling all retries at once | Freshly healed dependency gets slammed again | Retry budgets, backoff, jitter, and prioritization |
| Replaying entire queues/DLQs blindly | Duplicate side effects or stale events overwrite new state | Triage, idempotency, ordering, and reconciliation |
| Skipping connection pool checks | Apps keep hitting stale sockets or old IPs | Validate/rebuild connections in staged batches |
| Forcing circuit breakers closed | Traffic hits an unstable dependency prematurely | Bounded half-open probes and flap monitoring |
| Watching only queue depth | Shallow queue still holds expired critical messages | Monitor oldest age, lag, and deadline misses |
| Ignoring uncertain-outcome reconciliation | Missing or duplicate transactions linger unnoticed | Query status, reconcile, and review manually |
| Raising consumer concurrency blindly | Databases or providers get overloaded | Capacity budgets and staged draining |
| Closing incidents after one passing call | Misses peak load, scheduled jobs, or lingering backlogs | Stability windows covering representative cycles |
| Forgetting to unmute incident silences | Blind to recurring failures afterward | Time-boxed silences with owners and post-incident checks |

## 19. Recovery Completion Criteria

A service can be declared recovered once criteria matching its criticality are met:

1. Dependency is functionally ready from actual workload networks, identities, and paths.
2. Instances are reconnected using current endpoints, certificates, and credentials.
3. Circuit breakers, retries, and client states operate under normal policy.
4. Live traffic has reopened under controlled steps with dependency headroom remaining.
5. Backlogs drain on schedule; oldest message age and workflow age meet targets.
6. DLQs, exhausted retries, and expired jobs are triaged with owners and disposition decisions.
7. Uncertain-outcome transactions and at-risk datasets are reconciled.
8. Zero duplicates or repeat side effects exceed accepted tolerances.
9. Critical user SLIs meet targets throughout the stability window covering required workload cycles.
10. Dashboards, alerts, runbooks, on-call, and escalations are back to full readiness.
11. Emergency changes, temporary caps, and alert silences have rollback or normalization plans.
12. Service Owner and Incident Commander record the decision, evidence, and open action items.

Verifying recovery layer by layer and phase by phase prevents premature traffic restoration, curbs retry storms, and catches post-outage data divergence. Evidence spanning dependencies, applications, backlogs, and user behavior equips ORR to assess whether the service recovers safely and maintains operational accountability after an incident ends.
