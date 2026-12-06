# Shifting Traffic Away from Problematic Deployments, Regions, or Clusters

When a new deployment introduces errors, a cluster becomes overloaded, or an infrastructure region can no longer serve reliably, the on-call team often must **stop sending new requests to the troubled location and route them to a destination with sufficient capacity**. This is a common *impact mitigation* measure in service incident management: prioritizing user experience and data protection before the root cause can be found, fixed, and redeployed.

In the `DEVOPS_INCIDENT_MANAGEMENT` module, this skill links incident detection, severity classification, *Incident Command* coordination, executing mitigation, verifying recovery, emergency communication, and follow-up through blameless postmortems, runbooks, and drills. Shifting traffic can restore core functions very quickly, yet it is **not safe just because the destination shows "healthy"**: the receiving system may lack capacity, data may not be ready, or existing connections may keep sending requests to the failing location.

**Learning Objectives**

1. Distinguish *traffic shifting*, *draining* (stopping new traffic), rollback, failover, and recovery.
2. Assess incidents at the deployment revision, instance, cluster/zone, and region levels to choose the right shift scope.
3. Verify destination capacity, compatibility, data state, and backout path before acting.
4. Perform controlled traffic shifts, measure **actual** traffic distribution, and detect side effects.
5. Hand off decisions, communicate degraded states, and return traffic after the incident.

## 1. Understanding Traffic Shifting Actions Accurately

*Traffic shifting* changes how requests, connections, or jobs are distributed to reduce volume going to a target group. Targets can be an application version, pod group, node, availability zone, cluster, region, or provider. Mechanisms may live in a load balancer, ingress, API gateway, service mesh, global traffic manager, or application-controlled routing.

Examples:

- A new version causes HTTP 5xx: route **100% of new requests** back to the compatibility-verified older version.
- Several pods hang: remove unhealthy pods from the endpoint pool so new requests go to healthy pods.
- An availability zone becomes unreachable: stop routing new traffic into that zone and distribute it to zones with capacity.
- A cluster suffers internal network errors: shift ingress to a standby cluster, provided data and supporting services are ready.
- A region loses serving capability: execute failover per the disaster recovery plan while checking consistency and write authority.

### Commonly Confused Concepts

| Concept | Action | What Is Not Guaranteed |
|---|---|---|
| **Traffic shift** | Adjusts weights/paths to destinations | Does not stop in-flight requests or synchronize data automatically |
| **Drain** | Stops admitting new requests, lets existing connections/requests finish under control | Long-lived connections, timeouts, or running jobs may remain |
| **Rollback** | Reverts to a prior revision/configuration | Older revision may be incompatible with new schema/data |
| **Failover** | Transfers serving authority to a standby system during source failure | Does not guarantee capacity, write authority, or latest data by default |
| **Failback** | Returns serving back to the original destination when safe | Cannot assume flipping weights back is enough, especially for stateful systems |
| **Recovery** | Verifies service and business operations are in an acceptable state | May rely on stopgap measures without fixing the root cause |

Setting a failing region's route weight to `0` is only the **desired configuration state**. Requests may still reach it due to DNS caching, keep-alive, persistent gRPC/WebSocket connections, session stickiness, upstreams caching stale endpoints, or background jobs bypassing ingress. Therefore, **verify actual traffic distribution**, not just configuration files.

## 2. Choosing the Smallest Isolation Scope Capable of Reducing Impact

Broader operations change more components at once. Find the smallest level sufficient to cut the error source while keeping the ability to widen scope quickly if the incident spreads.

| Impact Level | Common Candidate Measures | Mandatory Checks |
|---|---|---|
| **Revision/canary** | Set buggy revision weight to 0; halt rollout; route to stable revision | API/schema compatibility, in-flight requests, and old-revision instances |
| **Instance/pod** | Remove unhealthy endpoints from target group, drain connections | Readiness reflects true health, remaining capacity, sessions, background tasks |
| **Node/availability zone** | Avoid failing zone, distribute across remaining zones | Shared network, per-zone capacity, quorum, local/volume data |
| **Cluster** | Shift ingress to standby cluster | Configs/secrets/certs, versions, quotas, dependencies, data-plane connectivity |
| **Region** | Global failover with appropriate routing mechanism | RPO/RTO, replication lag, writer ownership, data residency, DNS/client caching |

A bug appearing only on a new revision **does not automatically require shifting an entire region**. Conversely, if a region is network-isolated without safe write quorum, shifting only HTTP ingress may accept requests that cannot complete transactions. Choose the operational level based on **actual dependency paths**, not resource names in a dashboard.

### Which Traffic Will Be Shifted?

Not every system handles only HTTP user requests. List all flows that may exist:

- HTTP/HTTPS, gRPC, WebSocket, long polling, and streaming connections.
- Microservice-to-microservice traffic, mobile client traffic, cron jobs, and external webhooks.
- Message queues/consumers, background jobs, schedulers, and batch jobs.
- Connections to databases/caches/identity providers, and third-party egress.
- Health checks, observability, or control planes used to update routing.

Shifting ingress away from a failing cluster does not automatically move **consumers** reading queues or **schedulers** still running inside that cluster. Pausing a writer or consumer requires a separate plan to avoid duplicate execution and lost reconciliation.

## 3. Assessing Impact Before Deciding

The Incident Commander (IC) must answer two questions:

1. **If we do not shift, what losses will users suffer in the near term?**
2. **Once shifted, what harm could happen to the destination, data, and other user groups?**

Record severity per the organization's SEV/Priority scale based on error rate, latency, throughput, transaction success rate, affected users/regions, data correctness, and spread trend. There is no universal numeric SEV threshold across all products.

Incident decisions should state a **hypothesis and verifiable signals**. For example: "Only revision `v2` in cluster A is generating checkout errors post-deploy; routing to `v1` is expected to cut 5xx without changing the DB writer." This hypothesis is clearer than "cluster A has an issue."

### Quick Decision Matrix

| Situation | Usually Reasonable Direction | Warning |
|---|---|---|
| New revision failing, old revision healthy and compatible | Halt rollout, shift to old revision, monitor transactions | Check schema and data already written by the new revision |
| One zone unhealthy, other zones have spare headroom | Drain failing zone, ramp traffic gradually to remaining zones | Check headroom and shared dependencies |
| Target cluster untested, source impact still bounded | Gather evidence, isolate smaller scope, or test on limited slice | Wide changes can spread failures |
| Source region lost write capability, standby ready per DR plan | Coordinate failover covering **routing + data + write authority** | Avoid split-brain and lost writes from replication lag |
| Target region lacks capacity, source causing harm | Protect core functions via load limits, pause secondary features, shift only sustainable share | Never dump 100% load onto an overloaded target |
| Suspected corrupted data / double-charging | May need intentional write blocking before opening traffic elsewhere | Correctness outweighs HTTP 200 rate |

## 4. Before Shifting: Four Safety Conditions

### 4.1. Destination Capacity and Dependencies

A destination with green health checks may still lack capacity for incoming traffic. Check **CPU, memory, connection/thread limits, ready replicas, cloud quotas, databases, queues, caches, external APIs, and bandwidth**, comparing them against peak load expected post-shift.

Suppose a system runs two regions with equal maximum capacity. Region A serves 40% of traffic; region B serves 60%. Region B currently uses 70% of its compute capacity for that load. If all of A shifts to B, hypothetical utilization could become:

\[
U_{B,\mathrm{new}} \approx 70\%\times\frac{100\%}{60\%}\approx 116.7\%.
\]

This estimate **only holds if load and processing cost scale roughly linearly, distribution is equivalent, and both regions have identical capacity**; it illustrates why "B is healthy" does not mean "B can absorb another 40% of global traffic." The result already exceeds capacity before even counting retries, cold caches, and simultaneous connection establishment.

In practice, use **capacity measured on representative workloads**, reserve headroom, consider autoscaling limits, DB/shared-service tolerance, and scale-up time. If the destination lacks capacity, combine load shedding, disabling non-essential features, or prioritizing core transactions rather than shifting everything.

### 4.2. Code, Configuration, and Interface Compatibility

Ensure the target version:

- Understands existing APIs, schemas, event formats, cache keys, and client versions.
- Has required configs, secrets, certificates, network policies, and entitlements.
- Can reach essential dependencies without sharing the exact failure point of the source.
- Has health/readiness checks reflecting **actual serving capability**.
- Has rules for in-flight transactions, sessions, and idempotent requests.

Rolling back a deployment after a migration can fail if the old version cannot read new data. Shifting to a standby cluster running a very old version carries the same risk.

### 4.3. Data State, Writer Ownership, and Consistency

For **stateless/read-only** apps, changing routing is usually simpler. For write transactions, know whether the destination uses the **same safe database** or must transfer write authority to another replica/cluster.

Minimum questions:

- What is the **actual RPO**? How much data could be lost if the source stops and replicas lag? Is it acceptable?
- What is the **target RTO**? How long do failover and verification steps typically take?
- What is the *replication lag* or last applied offset? Was any ACKed data not yet replicated?
- Who is the **sole valid writer** post-change? Do *fencing*, leases/quorum, or blocking writes from the old source work?
- How will open transactions, external side effects, webhooks, idempotency keys, and compensation be managed?

If both source and destination accept writes during a network partition, **split-brain** and conflicting records can occur. Changing DNS or load balancers alone without isolating write authority is insufficient for stateful failover. If data safety cannot be proven, consider pausing writes or entering a clearly communicated degraded mode while executing controlled recovery.

**Backups do not prove failover safety.** Restoring backups can lose newer valid writes; you need a handling, reconciliation, and business-approval plan.

### 4.4. Reversibility and Observability

Before changing anything, record **old routing weights, revisions, target pools, precedence rules, DNS records/TTLs, tenant/region scope**, and owner details. Define a backout path if shifting fails, but do not assume flipping traffic back suffices: once write authority shifts, **failback may require resynchronization and re-fencing**.

Ensure metrics distinguish source vs. destination: RPS, error rate, p95/p99, transaction success rate, queue depth/age, CPU, connection pools, retries, and correctness checks. Without splitting metrics by actual route, it is hard to tell whether traffic actually moved.

## 5. Traffic Shifting Mechanisms and Practical Limits

### 5.1. Weights at the Load Balancer, Ingress, or Service Mesh

Within a deployment or cluster, weights can be adjusted by revision, subset, or target group. Pros: usually controls new-request ratios fast, supports stepped rollout and observation. Cons: session affinity, long-lived connections, health checks, config caching, and priority routes can cause actual distribution to diverge from intended ratios.

**Illustrative** example, not a config file for a specific product:

```yaml
route: checkout-public
environment: production
weights_before:
  checkout-v1: 90
  checkout-v2: 10
weights_after:
  checkout-v1: 100
  checkout-v2: 0
intent: "Stop new requests to failing revision v2"
verify: "Actual requests to v2 decrease over drain period"
```

Setting `0` does not guarantee *zero traffic* the instant config is saved. Verify in-flight requests, retries, direct connections bypassing the gateway, and internal services calling `checkout-v2` via private addresses.

### 5.2. Draining Endpoints and Connections

When removing a pod or instance from a pool, **stop admitting new requests before terminating the process** when conditions allow. Existing connections need bounded grace periods:

- HTTP keep-alive and gRPC multiplexing can carry many requests over one connection.
- WebSockets, streams, and long jobs need explicit close, continuation, or reconnect policies.
- Write tasks must track whether commit happened; client timeout does not mean server cancellation.
- Readiness/liveness probes and shutdown grace periods must align with drain time.

Too short a drain drops valid requests; too long a drain leaves traffic stuck on a failing target. In incidents risking corrupted writes, **blocking fast** can be safer than letting requests finish down a broken branch. Decisions must reflect transaction semantics.

### 5.3. DNS Routing and Global Traffic Managers

For cross-region traffic, systems may use DNS failover, anycast, global load balancers, or app-level routing. Changing DNS records **does not force all clients to switch immediately**: resolvers cache records, clients pin IPs, existing TCP/TLS connections stay open, and custom TTL rules may apply.

For full-region failover, besides DNS records check edge routing, TLS certificates, WAF, firewalls, CDN caches, health probes, quotas, and return paths. If users remain pinned by session to the old region, know how they reconnect or restart transactions.

Do not assume "TTL = 30 seconds" means all traffic shifts in 30 seconds. Monitor actual requests/connections at both source and target; communicate any lingering unshifted traffic.

### 5.4. Rollback and Traffic Shift Can Work Together

- **Halt rollout / shift:** keep buggy code deployed while sending no new requests to it—useful for cutting impact during inspection.
- **Rollback:** replace or restore previous code/configuration. This may be required if the buggy version still runs background jobs or internal paths outside routing control.
- **Both:** drop the buggy revision's weight to 0 first, then roll back or fix permanently after verifying safety.

In all cases, verify schema, in-flight session state, and compatibility before deploying an older revision.

## 6. Incident Command Response Workflow

```mermaid
flowchart TD
    A["Detect failure, classify, open Incident Command"] --> B["Identify error source, user scope, traffic paths"]
    B --> C["Select standby target and appropriate shift level"]
    C --> D{"Are capacity, dependencies, data, writer safe?"}
    D -->|Not yet| E["Limit load/isolate source; check or pick another option"]
    E --> C
    D -->|Yes| F["IC locks owner, shift order, stop thresholds, rollback"]
    F --> G["Execute controlled traffic shift"]
    G --> H["Measure actual traffic, errors, target load, correctness"]
    H --> I{"Has impact dropped and is target still safe?"}
    I -->|No| J["Stop, adjust, or revert when safe"]
    J --> C
    I -->|Yes| K["Monitor stability, process backlog, communicate"]
    K --> L["Fix root cause, test, failback/recover gradually"]
```

### Step 1 — Form a Testable Statement

The IC and technical lead pinpoint which version, pod group, cluster, or region is failing. Record **broken user functions**, time window, data impact, and dependency flows; check recent changes. Example: errors appear only on checkout revision `v2` in cluster A post-deploy, while `v1` on the same API and data serves cleanly. This statement is far clearer than guessing from global dashboards. Slice by route/revision, region, tenant, and client version while avoiding high-cardinality metric overload.

### Step 2 — Choose Target and Shift Method

For each destination, verify **capacity for added load**, dependencies, version, data, network state, and post-change measurability. Consider partial/non-shift options like disabling secondary features, targeted rate limiting, or isolating a single failing tenant/request class.

Prefer the **smallest change sufficient to cut impact**, unless immediate isolation is needed for data-corrupting or fast-spreading failures. An option with remaining uncertainty can still run in emergencies, provided assumptions, owner, and stop conditions are documented to avoid larger damage.

### Step 3 — Assign Roles and Prepare Stop Thresholds

- **Incident Commander:** sets priorities, scope, review checkpoints, go/no-go authority, and update cadence.
- **Technical lead/on-call:** verifies routing, compatibility, data, capacity, executes shift, and measures impact.
- **Communications lead:** updates stakeholders on degraded features/regions, recovery status, and next update time.
- **Data/security/business leads:** join when shifting writers, handling payments, sensitive data, regional rules, or hard-to-reverse effects.

Record stop thresholds **before** shifting, e.g.: target p95 exceeds acceptable limit; transaction error rate crosses threshold; DB connections approach danger; backlog age exceeds allowance; duplicate writes or inconsistent data appear. **Thresholds must come from real SLOs/capacity**, not a generic default percentage.

### Step 4 — Shift in Steps and Measure

When the source is not causing irreversible harm, adjust weights incrementally, observe a representative window, then proceed. An example sequence is `10% → 25% → 50% → 100%`, **not a mandatory schedule**. Where the target is verified and the source is corrupting data, blocking writes immediately may be required instead of keeping canary steps.

At each step:

1. Record timestamp, before–after rules/weights, actor, and system state.
2. Measure actual request/connection shares at source and target, not just intended weights.
3. Check **business** success rate, not just HTTP 200; measure latency and errors per user segment.
4. Check target capacity and dependencies; watch cold caches, retries, queues, databases, and egress.
5. Evaluate stop criteria. If failing, hold or revert based on current data state.

Do not let multiple people adjust weights, replicas, DNS, and writers in separate tools without coordination. Keep a single decision log so before/after signals stay interpretable.

### Step 5 — Confirm Recovery and Handle Remainders

After reaching target weights, observe over a **stability window suited to the failure mode**: load-dependent bugs, memory leaks, or hourly backlogs cannot be verified by a couple of green minutes. Check:

- Do requests still hit the source via caches, sticky sessions, direct URLs, or long-lived connections?
- Are there in-flight requests, lost ACKs, or transactions in unknown state?
- Are workers, queues, schedulers, or external callbacks still running at the source?
- Have target SLOs/SLIs and user flows recovered? Are other regions slowed down?
- Is data reconciled and is write capability consistent?

Accurately update status as **impact mitigated**, **core functions recovered**, or **permanent fix applied**. If features are off, traffic is limited, or a region remains down, state residual degradation clearly.

## 7. Example 1: Checkout Canary Failing Post-Deploy

**Assumption:** Checkout `v2` is rolled out to 10% of traffic. After 7 minutes, `v2` 5xx spikes to 15%, while `v1` stays at 0.2%. On-call confirms `v1` reads current data and schema, with no writer changes. Metrics below are **illustrative only**.

| Time | Status | Decision and Meaning |
|---|---|---|
| 09:00 | `v2` receives 10% of requests | Start canary, monitor each revision separately |
| 09:07 | `v2` 5xx spikes, `v1` stable | Halt rollout expansion, IC assesses impact |
| 09:10 | Verify `v1` headroom and DB compatibility | Safe destination available for new requests |
| 09:11 | Set `v2` weight to 0, `v1` to 100 | Mitigate on ingress; record state and owner |
| 09:14 | New traffic to `v2` nears 0; few old requests draining | Confirm propagation and residual connections |
| 09:20 | Checkout errors return to baseline; reconcile incomplete transactions | Verify real recovery; buggy code not yet fixed |
| Post-incident | Reproduce bug, fix, test, re-canary | Complete permanent work and update runbook |

**Why it works:** The failure is localized to the new revision; routing cuts the bad path without touching the data plane. However, if `v2` also spawned background jobs or wrote incompatible data, HTTP weighting alone is not enough; isolate secondary paths and repair created data.

## 8. Example 2: One Availability Zone Fails, Remaining Zones Lack Headroom

**Assumption:** A cluster spans three zones. Zone A loses connectivity to a dependency and times out continuously; B and C remain healthy, but combined spare capacity handles only about half of A's former load. Shifting all of A to B/C would push remaining zones past DB connection limits and cause cascading failure.

The on-call team can coordinate these steps:

1. Confirm zone A itself is failing and requests are affected—not a shared database slowing all zones.
2. Stop routing new requests to broken endpoints in A if safe; measure unserved request volume.
3. Enable priority load shedding for **core flows**, disable secondary features, or buffer non-urgent work in bounded queues.
4. Scale capacity in B/C **if downstream DB, quotas, and network allow**; avoid opening too many connections to a near-ceiling DB.
5. Shift weights to B/C in steps matching scale speed; track error rate, latency, queue age, and completed transactions.
6. Announce degraded features or user cohorts until full capacity or zone A returns.

**Takeaway:** You can achieve *impact mitigation* by rejecting low-priority requests or deferring tasks, provided that behavior is designed, measured, announced, and keeps data safe. Never call a zone shift "successful" simply because A's dashboard turned green after receiving no traffic while B/C return more errors.

## 9. Example 3: Region Failover with an Asynchronous Database

**Assumption:** Region A is the primary writer; region B is a standby receiving async replication. Region A loses network connectivity. Many clients time out, and it is unknown whether some transactions were ACKed at A before the disconnect. Region B can still serve HTTP.

Shifting all DNS to B **immediately** can cause problems if B lacks recent data and A can still write on a partitioned network segment. Before opening writes at B, follow a **designed and tested data failover runbook**:

1. Separate routing/compute failures from storage/database failures; verify replication state and quorum reliably.
2. Assess RPO acceptability and status of ACKed-but-possibly-unreplicated records; communicate limits if needed.
3. Ensure **only one writer has write authority** via proper fencing/leader election/lease; do not assume A is "dead" simply because one observer cannot reach it.
4. Promote or activate the standby writer **per your database engine's procedure**, verifying database and dependency readiness.
5. Update global routing, verify actual traffic, auth, sessions, transactions, and load; handle unknown-state requests via idempotency/reconciliation.
6. When A returns, do not auto-enable dual writes or shift traffic back; assess data, sync/failback, and writer-ownership safety first.

If data safety cannot be proven, the IC may put write APIs into intentional rejection mode, keep serving verified reads if appropriate, and announce the state. **Short-term availability loss can be the right choice to avoid hard-to-reverse data corruption.**

## 10. Sample Traffic Shifting Decision Runbook

The YAML sample below is for **logging decisions**, not executable config or commands for a specific platform. In operations, replace values with data verified at the time of the incident.

```yaml
incident_id: "INC-EXAMPLE-305"
service: "checkout"
phase: "impact_mitigation"
severity: "Per internal SEV scale"
decision_owner: "Incident Commander"
technical_owner: "On-call checkout"
communications_owner: "Communications lead"
impact:
  observed: "Revision v2 HTTP 5xx spiking, users failing checkout"
  affected_scope: "Checkout production, traffic routed to revision v2"
  data_risk: "Reconciling incomplete transactions"
traffic_change:
  mechanism: "Load balancer weighted routing"
  source: "checkout-v2"
  destination: "checkout-v1"
  before: "v1=90%; v2=10%"
  desired: "v1=100%; v2=0%"
  action_started_at: "Record timestamp with timezone"
  reason: "Failure localized to v2; v1 verified compatible"
preconditions:
  - "v1 has capacity for shifted traffic"
  - "v1 is compatible with schema and data"
  - "No unisolated harmful v2 write paths/jobs remain"
  - "Routing rules and revisions recorded before action"
expected_effect:
  - "New requests to v2 drop"
  - "Checkout transaction success rate recovers"
verification:
  - "Measure actual requests by revision, including in-flight and sticky sessions"
  - "Compare 5xx, p95, and DB/queue utilization"
  - "Reconcile duplicate, missing, and unknown-state transactions"
stop_conditions:
  - "Load on v1 or database exceeds safety threshold"
  - "Data divergence or duplicate transactions detected"
  - "User errors do not drop after observation window"
failure_response: "Halt expansion; re-evaluate routing and backout feasibility"
residual_risks:
  - "Requests already sent to v2 may still be processing"
  - "Bug in v2 code not yet fixed"
communications:
  current_state: "Mitigating; recovery not yet declared"
  next_update: "Per IC-established checkpoint"
review: "At re-evaluation checkpoint and shift handoff"
follow_up:
  - "Fix root cause in revision v2"
  - "Test rollback, drain, and canary paths"
  - "Update runbook and blameless postmortem"
```

For shifting a **region with its own writer**, supplement the template with replication state, RPO/RTO, fencing procedures, data owner, promotion order, and failback verification. Never replace a database-specific runbook with a generic YAML template.

## 11. Evidence Required to Conclude a Traffic Shift Succeeded

When reading dashboards post-shift, verify whether metrics measure **traffic reaching servers** or **total user demand**. A source removed from a load balancer naturally sees its error count drop; that does not prove all users are being served elsewhere.

| Verification Group | What to Observe | Red Flags |
|---|---|---|
| **Actual routing** | Source requests/connections drop accordingly; target rises as expected | Intended weight changed yet clients still hit source |
| **User experience** | Transaction success rate, errors, p95/p99, core flows recover | 5xx drops due to early rejections or vanished traffic |
| **Destination capacity** | CPU, memory, DB connections, queues, network, quotas within safe margins | Autoscaler lags, retry storm, or cross-region overload |
| **Stability** | Metrics hold acceptable levels over a window matching load cycles | Green only briefly, cold caches, backlog still growing |
| **Data and backlog** | No missing/duplicate transactions; reconciliation, retries, queues have plans | Unclear ACKs, double writes, deleted queues, or old jobs still running |
| **Blast radius** | No spread to previously healthy regions/tenants; remaining degradation noted | Overall error rate drops while one user group remains broken |

### Tracking "Incomplete Shifts"

Some requests may still hit the source via DNS caches, direct connections, sticky sessions, or background jobs. Distinguish:

- **Expected residual traffic:** draining in-flight requests with tracked completion.
- **Abnormal traffic:** new requests still routed due to another rule, service discovery cache, or hardcoded client targets.
- **Non-ingress traffic:** workers, schedulers, webhooks, internal RPCs, or replication not yet shifted/isolated.

Do not rush to terminate every connection just to hit `0` on a dashboard; for side-effecting tasks, cutting mid-flight can leave indeterminate state. If the source is actively corrupting data, prioritize designed write-blocking mechanisms.

## 12. When There Is No Safe Target to Shift To

Sometimes both regions depend on the same broken database, or standby lacks capacity or synchronization. **Do not force failover at any cost.** Within organizationally permitted limits, consider:

- Disabling non-essential features via feature flags, isolating failing dependencies.
- Intentional rate limiting / load shedding to prioritize core flows; clearly communicate usage limits.
- Pausing error-prone writes while allowing verified read queries if policy permits.
- Placing non-urgent tasks into bounded, retained queues with a safe replay path.
- Restoring capacity at the source or bringing up another destination per tested procedure; escalate DB/network/security specialists.

These options need **success metrics, time limits, an owner, and a stop mechanism**. A "maintenance mode" may lower availability SLIs yet still be more right than returning wrong results or double-charging.

## 13. Recovery and Failback After Stabilization

Returning traffic to the source is not simply reversing weights, especially when a writer/database shifted. Follow this sequence:

1. **Verify root cause:** version bug, network, resource exhaustion, or data issue is resolved, backed by tests and evidence.
2. **Confirm source readiness:** tested revision, dependency connections, caches, quotas, certificates, capacity, and health checks are all sound.
3. **Verify data:** if a writer failed over, complete sync, confirm sole writer, assess unreconciled records, and follow the engine's failback plan.
4. **Shift partially:** use canary/weighted routing where appropriate; measure users and load at both source and target, keeping stop thresholds.
5. **Handle backlog and old connections:** check queues, background jobs, sessions, webhooks, retries, and resources pinned to standby.
6. **Close the loop:** record recovery milestones, update notices, remove workarounds when safe, assign action items to owners, and fold scenarios into drills.

A blameless postmortem should ask: Why didn't the system isolate failure domains automatically? Did standby have enough headroom? Why didn't all traffic shift? Was writer fencing verified? Were alerts segmented by revision/region? These questions improve **redundancy capacity, observability, runbooks, and architecture**, instead of just writing "operate faster."

## 14. Common Mistakes

| Misconception | Consequence | Appropriate Practice |
|---|---|---|
| "Target is healthy, so shift 100% of traffic." | Target lacks capacity; downstream overloads | Calculate headroom against peak and shared dependencies; plan load limits |
| "DNS changed, so all users are on the new region." | Resolver caches and long-lived connections stay on old region | Measure actual traffic and handle residual connections |
| "Rollback and traffic shift are the same operation." | Old code may fail on new schema; background jobs keep running | Check every processing path and data state |
| "Region A isn't responding, so no writer remains." | Split-brain if A still writes while B opens writes | Fencing/leader election and verified promotion procedures |
| "Errors dropped at source, so incident is over." | Users lost access or destination is overloaded | Measure end-to-end success rate and total demand |
| "Once shifted, we can delete old queues." | Loses valid tasks or transaction state | Reconcile, replay with idempotency, and set proper bounds |
| "Failback immediately once source turns green." | Divergent data on both sides, load oscillation | Complete data verification and shift gradually with stop gates |
| "Once load leaves failing region, no notice needed." | Residual users still fail; features may be degraded | Update recovered/unrecovered scope and next checkpoint |

## 15. Scenario Exercises

**Scenario A — Unhealthy canary.** A new revision receives 5% of pricing API traffic and fails 12% of requests, while the old revision is stable and database-compatible. Should you change global DNS, add nodes, or halt rollout and set the new revision weight to 0?

*Hint:* Isolate at the revision level first, since that is the right scope with a verified target. Afterward, measure actual requests, in-flight traffic, errors, and pricing results. Do not conclude code is fixed until investigation completes.

**Scenario B — Shifting one region into a nearly full region.** Region A holds 30% of requests, region B 70%; region B sits at 85% of DB connection limits. Region A starts timing out. The team wants to shift all traffic to B immediately.

*Hint:* Check DB capacity, timeouts, retries, and scale headroom before deciding. You may need to shed secondary load, limit concurrency, or add verified capacity—avoid pushing B into cascading failure. If A is corrupting data, prioritize isolating the harm source and announcing degradation.

**Scenario C — Writer not confirmed stopped.** Primary region loses connectivity from monitoring; standby region is missing part of the transaction log and can be promoted for writes. Someone suggests just flipping DNS.

*Hint:* Not safe enough. Handle sole write authority, replication/RPO, fencing, and unknown transaction states. If unverifiable, temporarily reject writes while executing data failover per runbook.

**Scenario D — 100% weight shifted yet errors persist.** Region A weight is 0 and region B serves requests well; some mobile clients still hold WebSockets to A and payment workers in A keep processing jobs.

*Hint:* Distinguish configuration from live connections and background traffic. Check client reconnects, bounded draining, worker ownership, and transaction correctness. Report *mitigated* status with residual risks rather than claiming the source is completely drained.

## 16. On-Call Shift Checklist

**Before shifting**

- [ ] Describe errors by user, revision/instance/cluster/region, data, and severity.
- [ ] Identify appropriate shift boundary and all affected traffic/job flows.
- [ ] Check target capacity, quotas, dependencies, and load tolerance.
- [ ] Check API/schema/config, sessions, data, RPO/RTO, and write authority when stateful.
- [ ] Record old routing/revision, owner, stop thresholds, backout conditions, and measurement method.
- [ ] IC agrees on decision and next communication checkpoint.

**During and after shifting**

- [ ] Execute in steps when safe; record timestamp, rules/weights, and operator.
- [ ] Measure **actual** traffic to source and target, including open connections and non-ingress flows.
- [ ] Verify SLIs/business flows, target resources, and downstream dependencies.
- [ ] Reconcile unknown-state requests, queues, background tasks, and data correctness.
- [ ] Stop or adjust if bad thresholds are crossed; avoid oscillating traffic back and forth.
- [ ] Update remaining degraded state; assign owner and review checkpoints for stopgap measures.
- [ ] Failback only when source, data, and write authority are safe; update postmortem/runbook.

## Takeaways

**Traffic shifting changes the serving path, not a guarantee of recovery.** Correct execution meets three conditions simultaneously: **the failing path is cut**, **the receiving target is safe and has sufficient capacity**, and **users plus data are genuinely protected**. A strong response accounts for residual traffic at the source, induced load at the target, indeterminate transaction states, and stop conditions if the hypothesis fails.

In Incident Command, choose the smallest effective scope, pair technical decisions with data safety, track end-to-end evidence, and communicate remaining limits clearly. Once stable, finish fixing the bug, restore traffic under control, reconcile backlog, and improve drills, runbooks, and postmortems so the next shift is faster and safer.
