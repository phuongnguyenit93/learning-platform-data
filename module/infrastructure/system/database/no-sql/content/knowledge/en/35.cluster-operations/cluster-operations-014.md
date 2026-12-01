# Full Fault-Domain Failure Drills and Service Continuity Assessment

## 1. Opening Scenario: Three Replicas Yet Orders Still Fail to Write

A Java ordering system uses a three-replica NoSQL database cluster:

```text
                  Region R1

      Zone A          Zone B          Zone C
    +---------+     +---------+     +---------+
    | DB n1   |     | DB n2   |     | DB n3   |
    | replica |<--->| replica |<--->| replica |
    +---------+     +---------+     +---------+
         ^               ^               ^
         |               |               |
     App pool A      App pool B      App pool C
```

Operations tested shutting down the database process on `n1`. Shortly afterward, the system elected a new leader or updated routing and kept running. The test was marked “high availability: passed.”

A month later, **all of Zone A** was isolated from Zones B and C during an infrastructure incident. Unlike killing `n1` alone, this time:

- Many application instances in Zone A kept running and sending requests.
- Cross-zone connections timed out asymmetrically.
- The load balancer kept routing traffic to Zone A apps because health checks only probed the process.
- Some clients retained stale DNS, stale connection pools, or connections to the old leader.
- CDC workers, caches, auth services, and metrics exporters were also hosted in Zone A.
- Services had to resolve **write timeouts with unknown outcomes**: did the request commit or not?

Ultimately, despite having three replicas, some users still failed to check out. A single-replica shutdown test failed to simulate a **full fault-domain failure**.

Core lesson problem:

> **Do not ask only how many database nodes remain; ask which exact business requests can still complete correctly when an entire fault domain disappears, within what latency, and under what acceptable data loss or staleness bounds.**

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **single-node failure**, **Availability Zone (AZ) loss**, **region loss**, **network partition**, **control-plane outage**, and **shared-dependency failure**.
2. Draw dependency maps detailed enough to uncover **shared failure domains** across apps, databases, caches, brokers, DNS, KMS, secret managers, and observability.
3. Calculate and explain quorum survival using **replica placement, voter placement, and read/write consistency**.
4. Understand **RTO, RPO, MTTD, MTTR, error budgets, and degraded-mode contracts**, and measure them during drills.
5. Design game days and chaos experiments with clear **hypotheses, blast radii, approvals, guardrails, abort criteria**, and rollback plans.
6. Separate **true client-perceived availability** from a node or health endpoint merely returning HTTP 200.
7. Evaluate read/write correctness, linearizability/freshness, idempotency, duplicate side effects, and ambiguous writes during failover.
8. Apply concepts across NoSQL types: MongoDB, Cassandra, Redis, DynamoDB, Elasticsearch/OpenSearch, and other partitioned/leaderless engines.
9. Assess downstream impacts on **CDC, event pipelines, caches, derived read models, backups, and restores**.
10. Synthesize evidence to determine whether a cluster meets requirements or needs architectural, runbook, or capacity changes.

## 3. What Is a Fault Domain?

A **fault domain** is any set of resources that can fail simultaneously due to a single shared incident. Fault domains depend on real physical/logical infrastructure, not just naming labels.

| Fault Domain | Examples | Risk |
|---|---|---|
| Process | A single JVM or `mongod` crash | One service instance stops serving |
| Host / VM | OS, disk, NIC, or hypervisor fault | Multiple co-located processes drop together |
| Rack / ToR switch | Rack power feed or top-of-rack switch | Multiple hosts lose connectivity |
| AZ / datacenter zone | Zone power, networking, or local services | App and database nodes drop together |
| Region | Broad regional network/control-plane issue | All AZs in a region can be affected |
| Network segment | DNS, firewall, route, MTU, packet loss | Running nodes lose communication |
| Control plane | Autoscaling, orchestration, deployment, IAM control APIs | Data plane survives yet cannot scale or repair |
| Shared dependency | KMS, DNS resolvers, identity providers, brokers, caches | Multiple AZs fail together despite spread DB nodes |
| Organization / process | Missing break-glass access, runbooks, or keys | Cannot operate or restore mid-incident |

### Do Not Equate an AZ with One Host

An AZ is usually a meaningful architectural isolation boundary, yet **exact isolation guarantees depend on cloud provider and deployment model**. Multi-AZ managed NoSQL may abstract physical placement, whereas self-managed clusters require intentional topology design.

### Fault Domains Can Overlap

```text
                    Region
        +-------------+-------------+
        |             |             |
      Zone A        Zone B        Zone C
        |             |             |
  app + DB node app + DB node app + DB node
        \             |             /
         \            |            /
           Shared DNS / KMS / IAM
```

Three AZs can still share a single regional endpoint or service. “Deployed across three AZs” does not mean surviving **every** single fault.

## 4. How Does a Node Fault Differ from a Full Fault-Domain Failure?

### Single-Node Test

```text
Node n1 down
n2 and n3 retain normal connectivity
Clients can reconnect through normal network
```

Most deployments recover fairly cleanly here.

### Full-AZ Test

```text
Zone A down or isolated
  DB n1 unavailable
  app-A unavailable or partitioned
  cache-A unavailable
  local load balancer targets may still be stale
  DNS/network changes may lag
  producers/CDC tasks in A may stop
```

Both failed components and timeout points multiply sharply.

### Network Partition Test

```text
Zone A                         Zones B + C
DB n1 alive                    DB n2,n3 alive
App A alive                    App B/C alive
     X  inter-zone traffic  X
```

**Processes stay alive on both sides**, yet cannot talk. This is uniquely dangerous when clients still trust an old leader, fencing is absent, or business logic lets both sides mutate the same logical resource without a conflict protocol.

### Region Disaster Test

```text
Region R1 unavailable
R2 standby/read-only/active? 
DNS/routing cutover?
Data replication R1 -> R2 lag?
KMS and secrets available in R2?
```

Region disasters require evaluating **cross-region** architecture rather than extrapolating from single-AZ loss.

## 5. Define “Service Continuity” Before Testing

Asking “is the cluster alive?” might yield “yes” simply because one node responds to ping. The business cares about specific user flows:

| Flow | What Success Means | Is Degradation Acceptable? |
|---|---|---|
| Read product info | Returns valid list within deadline | Brief stale cache allowed per SLO |
| View own orders | Zero cross-tenant mix-up, sufficient freshness | Must not serve canceled order as active |
| Create order | Zero duplicates per idempotency key | Never drop a committed confirmation |
| Payment | Single logical financial effect per request | May enter pending/reconciliation, never double-charge |
| Reserve inventory | Never oversell defined invariant | Better to fail closed temporarily than write blindly |
| Admin update | Valid principal only, zero authz bypass | May drop to read-only if quorum lost |
| Product search | Results within freshness bound | Stale search allowed if surfaced clearly |
| CDC indexer | Drains backlog after recovery | Temporary lag allowed within recovery budget |

### Degraded Mode Is an Engineered State

A system can **remain partially functional yet correct**:

```text
Reads (stale permitted):     AVAILABLE
Strong writes:              TEMPORARILY UNAVAILABLE
Payment capture:            PAUSED / UNKNOWN-OUTCOME RECONCILIATION
Product search:             AVAILABLE WITH FRESHNESS WARNING
CDC pipeline:               BACKLOGGING
```

Never call the whole system “healthy” just because read endpoints return 200. Nor is temporarily rejecting writes to protect invariants a failure when the business contract prioritizes consistency.

## 6. Four Mandatory Timestamps to Record in Drills

| Timestamp | Meaning |
|---|---|
| \(t_{\text{fault}}\) | Approved fault injection starts |
| \(t_{\text{detect}}\) | Monitoring or on-call detects user impact |
| \(t_{\text{mitigate}}\) | Service meets accepted degraded or normal thresholds |
| \(t_{\text{recover}}\) | Full invariants, backlogs, and replica state pass acceptance criteria |

Reference metrics:

\[
MTTD = t_{\text{detect}}-t_{\text{fault}}
\]

\[
RTO_{\text{observed}}=t_{\text{recover}}-t_{\text{fault}}
\]

Organizations vary on whether RTO starts at fault onset or ends at degraded vs. full recovery; state **exact committed start and stop markers**. Some separate:

- **Time to degraded service:** critical paths serve within acceptable degraded quality.
- **Time to full recovery:** replicas, CDC, caches, and all derived state have fully caught up.

### What Is RPO?

**Recovery Point Objective** defines acceptable data loss upon incident recovery per business rules. Never assume RPO = 0 merely because:

- Three replicas exist.
- Writes returned HTTP 200.
- Replication is enabled.
- Nightly backups run.

Verify write ACK settings, consistency modes, cross-region replication, log durability, backup/replay, failover behavior, and unknown outcomes.

## 7. Business-Operation Availability SLIs

Illustrative SLI:

\[
\text{SuccessRate}=
\frac{\text{logical requests completed correctly within deadline}}
{\text{valid logical requests}}
\]

### What Must NOT Count as Success?

- HTTP 200 returning another tenant's data.
- HTTP 200 on order creation that created two duplicate orders.
- Reads returning stale state violating freshness contracts.
- Acknowledged writes lost after failover in violation of committed RPO.
- Timeouts with unknown outcomes where the app falsely declares failure and retries into duplicate side effects.

### What CAN Count as Success?

- Read-only requests served from cache within freshness allowance.
- Writes persisted to a **durable intent queue** returning proper `202 Accepted` semantics when permitted by contract.
- API returning a valid workflow `PENDING` status instead of guessing payment state.

### Driver Availability Is Not Application Availability

A driver reporting connected cluster status does not prove business writes succeed. TCP-only health endpoints can stay green while quorum is lost or the app cannot reach the primary.

## 8. RTO, RPO, Freshness, and Consistency Are Four Distinct Commitments

Example:

```text
RTO: service can accept new orders within 5 minutes
RPO: no acknowledged order writes lost
Search freshness: order changes visible within 60 seconds
Consistency: cannot confirm two reservations for one seat
```

Resuming writes in 3 minutes meets RTO yet loses ACKed writes under async cross-region replication—**RPO fails**. Losing zero confirmed writes while search lags 20 minutes still violates the freshness SLO.

### Measure Explicitly

- Count of acknowledged writes **verifiably present** post-failover.
- Count of unknown-outcome requests requiring reconciliation.
- Count of duplicate business side effects.
- Staleness measured by source revision and time.
- Time until APIs serve requests again.
- Time until replicas, caches, and downstream projections catch up.

**Never collapse all four commitments into one uptime percentage.**

## 9. Quorum: Three Voters Across Three Zones

A consensus replication model with three voting members:

```text
A: voter n1
B: voter n2
C: voter n3

Quorum = floor(3/2)+1 = 2
```

Upon losing Zone A:

```text
Available voters: n2,n3 = 2
Majority still possible
```

Upon losing Zone A and Zone B:

```text
Available voters: n3 = 1
Majority unavailable
```

### General Formula

With \(V\) voters and majority quorum:

\[
Q=\left\lfloor\frac{V}{2}\right\rfloor+1
\]

Surviving loss of one fault domain preserves majority if:

\[
V-\text{votersInLostDomain}\ge Q
\]

This is purely **quorum math**, not proof the application keeps serving. Account for voting weights, leader elections, networking, failover time, client settings, cluster metadata, disk health, and consistency levels.

### Common Placement Trap

Three nodes do not automatically mean three **independent fault-domain voters**. If:

```text
Zone A: n1,n2
Zone B: n3
Zone C: no voter
```

losing Zone A leaves only one voter—even though the inventory table shows three nodes.

## 10. Quorum Semantics Differ Across NoSQL Engines

| System Type | Relevant Mechanism | What Must Not Be Assumed |
|---|---|---|
| Leader-based consensus | Majority election/commit per cluster policy | Losing a node with intact majority gives zero latency impact |
| Leaderless / Dynamo-style | Read/write consistency and replica placement | Reading `ONE` equals `QUORUM` strength |
| Async primary–replica | Primary ACK and replication lag | Any replica can take over with zero lost ACKed writes |
| Multi-region active-active | Replication / conflict resolution | Writing both sides of a partition stays conflict-free |
| Managed service | Provider durability/availability contract | Physical node layout matches self-managed math |

### \(R+W>N\) Alone Does Not Prove Global Linearizability

In quorum read/write stores, intersecting read and write quorums are only part of the reasoning—**insufficient alone** under hinted handoff, sloppy quorums, versioning, concurrent mutations, clock behavior, or topology changes. Verify exact engine API guarantees.

### Operation-Scoped Availability

During faults, a cluster may:

- Allow stale reads on a minority side.
- Reject strong writes on a minority side.
- Buffer writes into a queue or conflict-bearing state.

Never label a cluster “available” without specifying **which API, which consistency mode, and which side of the partition**.

## 11. Fault-Domain Placement and Uneven Data Load

Distribute more than node counts; distribute:

- Replicas and voters.
- Shards/partitions and their primary/leader roles.
- App instances and ingress targets.
- Coordinator nodes and seed/discovery endpoints.
- Broker topics and partition leaders.
- Backup and snapshot jobs.
- DNS, KMS, metrics, and alerting access.

A cluster with three nodes per zone where 90% of **hot partition leaders** sit in Zone A suffers severe throughput loss when A drops, despite intact replication. Even after failover, Zones B and C must handle 150% load, driving p99 up.

### Surviving Capacity on Zone Loss

Suppose three zones normally split 900 requests/s evenly:

```text
Normal:       A=300, B=300, C=300
After A lost: A=0,   B=450, C=450
```

If each zone sustains only 350 requests/s cleanly, the database retains majority quorum yet **lacks capacity**. Quorum fault tolerance and surviving **throughput/latency SLOs** are two separate engineering problems.

## 12. Shared Risk: Services in Three AZs, Dependencies in One AZ

Diagram:

```text
App A ----\
App B -----+---> Shared Redis primary in Zone A
App C ----/
             \
              +---> Shared Kafka connector in Zone A
```

Apps span Zones A, B, and C, yet Redis, CDC connectors, reverse proxies, secret injectors, or DNS forwarders sit in Zone A. Losing Zone A impacts Zones B and C too.

### Dependency Audit List

1. Client-facing DNS, ingress, and load balancers.
2. AuthN/AuthZ, identity providers, session stores.
3. Database discovery, config metadata, and quorum.
4. Caches (plus safe fallback behavior).
5. Stream brokers, CDC, and outbox relays.
6. KMS, secret managers, and certificate trust stores.
7. Control plane and autoscalers.
8. Network routes, NAT gateways, and egress proxies.
9. Object storage, snapshots, and backup vaults.
10. Observability, alerting, and incident comms.

### Data Plane vs. Control Plane

The **data plane** may continue serving queries while node-provisioning or config APIs fail. Conversely, when an AZ fails and you need replacement capacity, a **control-plane outage** blocks recovery.

During drills, measure:

- How long existing nodes and clients operate cleanly?
- When rotating secrets or discovering a new leader, do dependencies respond?
- Can the autoscaler spin replacements in surviving zones?
- If the control plane is unreachable, is there an approved break-glass fallback?

## 13. Network Partitions: Data Safety Differs from Two-Sided Availability

Suppose `n1` sits in Zone A and `n2`/`n3` sit in Zones B/C:

```text
               Partition

   A (n1)      X       B,C (n2,n3)
     |         X          |
  app A        X        app B/C
```

To protect strong consistency via majority quorum, minority `n1` **cannot unilaterally commit new majority writes**. `n2` and `n3` may elect a valid primary once election conditions hold.

### Three Design Responses

| Response Model | What Happens | Tradeoff |
|---|---|---|
| Reject writes on minority side | Preserves invariants and consensus | Minority clients cannot write |
| Allow local writes on both sides | Users on both sides keep working | Conflicts require CRDTs, reconciliation, or compensation |
| Durably queue commands/intents | API accepts requests for deferred execution | Returns `accepted`, must not claim `committed` |

Both sides of a partition cannot commit mutations affecting global invariants independently while preserving a single strict order without stronger coordination.

### Choose Based on Business Domain

- Like counts and social feeds may allow eventual convergence/merges.
- Single-seat booking or non-negative balances require strict coordination.
- Catalog browsing can run read-only or stale.
- Payments must never create duplicate charges during partition retries.

### Drills Evaluate Actual Behavioral Semantics

Rather than checking “did HTTP return a response?”, validate **every response class matches contract**: committed, temporarily unavailable, pending, or safely retryable. Silently masking errors with stale caches must also be evaluated.

## 14. Post-Failover Client Routing: Healthy DB ≠ Healthy App

After the cluster elects a new leader:

```text
DB leader elected in Zone B
         |
         v
App B successfully reconnects
         |
         +-- App C still uses stale topology?
         +-- App A still accepts external traffic?
         +-- Load balancer considers app A healthy?
         +-- DNS cache retains old targets?
```

### What to Measure

- Time until drivers detect topology shifts.
- Time until pools evict dead connections and open new ones.
- Server selection timeouts and retry storms.
- Effective DNS TTL and runtime/resolver caching.
- Whether ingress health checks distinguish **service readiness** from **process liveness**.
- Whether requests still route to isolated AZs.
- Whether differing SDK versions behave consistently.

### Readiness vs. Liveness

`Liveness` asks “can the process keep running?”; `readiness` asks “should this instance accept new traffic in its current state?”. For microservices:

- Liveness probes must not kill every pod on transient DB unreachability, triggering restart storms.
- Readiness probes should reflect ability to serve endpoints or degraded modes safely.
- When one service mixes public catalog reads and critical writes, a single readiness flag may be too coarse; consider per-route controls.

### DNS Failover Is Not Instantaneous

Lowering TTL helps but never guarantees every resolver or JVM refreshes immediately; connection pools, long-lived streams, TLS sessions, and internal caches all lag. Never treat a DNS flip as complete failover.

## 15. Unknown Write Outcomes: Timeout Never Equals Abort

Sequence:

```text
Client                Primary
  |--- CreateOrder ID=O1 --->|
  |                          | write committed
  |          X lost response |
  |<------ timeout ---------X|
  |
  |--- retry create order --> ? 
```

On timeout, the client cannot tell whether the write:

1. Never reached the server.
2. Reached the server and failed validation.
3. Committed right before the response dropped.
4. Remains in an indeterminate state.

Retrying with a fresh order ID risks creating **two orders**. Returning “failed, order definitely not created” has no factual basis.

### Idempotency Contract

```text
POST /orders
Idempotency-Key: request-xyz

Create order using request-xyz as unique claim.
If retry with same key:
  return previous committed outcome (or PENDING/UNKNOWN per policy)
```

To hold under fault-domain failures, idempotency keys and outcomes must persist **durably and atomically with the business mutation** at the authority—or follow strict reconciliation. An in-memory cache in Zone A evaporates when Zone A fails.

### Drill Test

Inject failure **after server commit yet before client response**, then retry with the same request key. Verify:

- Exactly one logical order exists.
- Exactly one payment intent exists.
- Clients get a deterministic state or `UNKNOWN` slated for reconciliation.
- Outbox/event streams avoid duplicate downstream mutations.

For payments, pair application idempotency with the payment provider's idempotency keys and settlement reconciliation.

## 16. Retries: Saving Availability or Triggering Cascading Outages

Upon AZ loss, clients may retry in unison:

```text
1000 logical requests
    |
    +-- original attempts: 1000
    +-- retries x3:       3000
    +-- background retry: 2000
    |
    v
Surviving database nodes already overloaded
```

### Mandatory Guardrails

- Retry **only safe, non-terminal operations**.
- Enforce total deadlines and retry budgets per logical request.
- Use exponential backoff with jitter.
- Engage circuit breakers and rate limits when downstreams degrade.
- Cap max in-flight work and queue sizes.
- Desynchronize client retry schedules.
- Classify errors accurately (timeout, authz, validation, insufficient quorum, throttling).
- Monitor attempts per logical request and retry amplification.

### Never Blindly Retry Non-Idempotent Writes

`INCR`, `$inc`, payment captures, or blind event appends duplicate side effects after unknown timeouts. Use conditional mutations, request ledgers, provider idempotency, or reconciliation queues.

### Fail Fast and Admission Control

When surviving zones lack full capacity, shedding lower-priority requests protects critical flows. APIs must return honest error codes with `Retry-After` or rate-limit headers—never mask failures with fake success.

## 17. Fencing: Old Leaders Must Not Return and Overwrite State

Scenario:

```text
T0 Worker A/leader n1 owns lease epoch=7.
T1 Zone A partitioned; lease expires.
T2 Worker B gets lease epoch=8.
T3 Worker A wakes and writes stale update.
```

A distributed lease **never automatically kills an old worker**, which may resume after a timeout or GC pause. Whenever authoritative sinks support it, enforce monotonic fencing tokens/epochs:

```text
write(data, epoch=7) -> REJECT (current epoch=8)
write(data, epoch=8) -> ACCEPT (authorized owner)
```

### Design Requirement

Epochs must be issued by an authoritative source, and **every sink must enforce the check**. Logging an epoch without enforcing rejection at the storage/sink layer provides zero protection.

### In Replicated NoSQL Systems

Internal consensus elections often include built-in term fencing. However, **external side effects**—search index writes, backup jobs, CDC workers, Redis locks, or payment orchestrators—still need explicit ownership and replay safeguards.

### Drill

Freeze an old worker via pause or network delay in lab, hand ownership to a successor, then unfreeze the old worker. Verify zero stale writes or duplicate side effects land.

## 18. Distinguishing “Zone Down” from “One-Way Unreachable”

A fully powered-down AZ:

```text
Power/VM unavailable
No application or database processes running
```

A network-isolated AZ:

```text
Processes running
Some local traffic works
Cross-zone links broken or asymmetric
```

These are distinct fault classes. In a partition:

- Nodes may keep accepting API calls from local clients.
- Local health probes stay green.
- External DNS/ingress might still route users into the minority side.
- Connection timeouts stretch long and asymmetrically.
- Rejoin triggers conflict resolution or rollbacks depending on engine.

### Asymmetric Faults

```text
A -> B requests succeed
B -> A responses dropped
A <-> C partially works
```

Asymmetric drops are far harder to spot than clean link cuts. Simply disabling a NIC does not test all partitions; align fault injection with specific hypotheses.

## 19. Failure Matrix by Outage Scope and Consistency Mode

Test design matrix:

| Failure | Read `ONE` / Eventual | Strong / Quorum Read | Strong / Quorum Write | Primary Risks |
|---|---|---|---|---|
| 1 replica down, majority intact | Serves normally | Serves depending on routing/quorum | Serves normally | Latency, capacity, discovery lag |
| 1 AZ down, majority intact | Serves from surviving zones | Serves per source contract | Serves after election/re-routing | Load spikes, stale leader connections |
| Majority lost | Stale reads if API permits | Typically fails quorum | Typically rejected | Availability drops to protect consistency |
| Both partition sides write locally | May read diverging versions | Needs unified coordination | Single-side only or conflict writes | Split-brain, merges, conflicts |
| Primary region lost, async standby | Standby serves stale reads | Depends on standby protocol | Can fail over per runbook | RPO > 0, DNS/KMS dependencies |
| Cache AZ lost, DB healthy | Cache misses / fallback | DB retains strong reads | Semantics unchanged at DB authority | Stampedes and saturation |

This is a **conceptual matrix**, not a guarantee for any specific product or consistency flag. Real test plans must specify exact engines, versions, topologies, read/write concerns, replication protocols, and client calls.

## 20. Health Checks Must Test Real Operations

Levels of assurance:

```text
TCP reachable?                 -> weak signal
Driver topology known?         -> operational hint
DB command read succeeds?      -> read path hint
Quorum write succeeds?         -> write path hint
End-to-end business canary?    -> business SLI evidence
```

### Synthetic Canaries

Write, read, and verify a synthetic record in an isolated namespace with scoped permissions:

```text
create/update canary revision N
read with required concern
assert revision >= N
validate response time
```

Never let canaries:

- Trigger real payments or customer notifications.
- Share hot keys with large production tenants.
- Mutate real production records.
- Leak unbounded documents/TTLs.
- Trigger mass pod restarts on transient probe glitches.

### Blackbox and Whitebox

External blackbox probes verify end-to-end client availability; internal whitebox DB telemetry reveals elections, quorums, locks, replication, and saturation. **You need both** to detect and diagnose accurately.

## 21. Responsible Drills: Hypothesis First, Fault Second

A strong **game day** starts with a measurable hypothesis:

> “When Zone A loses connectivity to Zones B/C for 10 minutes, the Orders app still serves ≥99% of stale-permitted catalog reads within 2 seconds, creates zero duplicate orders, completes majority-backed writes within 5 seconds or returns contract-valid error/pending responses, and CDC catches up within 15 minutes post-recovery.”

The hypothesis specifies:

- Exact fault scope.
- Duration.
- Permitted vs. non-permitted operations.
- Latency, correctness, freshness, and recovery targets.
- Pass/fail evidence.

Saying “let's kill an AZ and see what breaks” without a hypothesis, bounded blast radius, or stop conditions is **reckless operational behavior**, not controlled experimentation.

### Four Evaluation Pillars

| Pillar | Question |
|---|---|
| **Safety** | Was acknowledged data lost or duplicated? Did invariants hold? |
| **Liveness** | Under fault, which requests still complete within deadline? |
| **Performance** | Did p95/p99, throughput, queueing, and retry amplification meet SLO? |
| **Recoverability** | After clearing the fault, how cleanly and quickly did cluster, CDC, and caches recover? |

Never use low latency to excuse lost data—nor treat zero data loss as total success if APIs stayed frozen past business RTO.

## 22. Steady State: Measure Baseline Before Injecting Faults

Before each scenario, capture baselines:

```text
Traffic:
  read logical requests/s
  write logical requests/s
  request size / document size distribution
  per-tenant / per-region distribution

Client:
  p50 / p95 / p99 latency
  error / timeout / retry rates
  connection pool waits

Data:
  acknowledged writes
  revisions / checksums / invariant results
  replication freshness
  CDC source-to-sink lag

Cluster:
  primary/voters/replicas/shards
  CPU/disk/network
  queue/compaction/broker lag
```

### Why Baselines Matter

If steady-state p99 is already 900 ms, expecting “p99 under 100 ms” during the drill makes no sense. If a replica already lagged 20 minutes **before** fault injection, do not blame the entire lag on the drill.

### Traffic Should Be Representative

- Peak and off-peak shapes.
- Read-heavy and write-heavy mixes.
- Small and large documents.
- Hot tenants and hot keys.
- Interactive and background workloads.
- Cross-region and same-zone clients.

A lab running 1 request/s proves nothing about surviving zones handling 10,000 requests/s.

## 23. Blast Radius Progression and Escalation Levels

Never begin by severing an entire production AZ before proving application behavior.

A safer ladder:

```text
Level 0: Model/tabletop, no mutation
   |
   v
Level 1: Isolated test cluster with synthetic data
   |
   v
Level 2: Staging/representative preproduction load
   |
   v
Level 3: Controlled narrow production fault (if approved)
   |
   v
Level 4: Full-fault-domain simulation under explicit policy
```

### Narrowing Blast Radius

Where isolation primitives exist:

- Scope tests to a dedicated namespace or service tier.
- Use synthetic canary tenants only.
- Bound zones, replicas, or traffic slices exposed to the fault.
- Prefer controlled traffic routing over destructive infra breaks.
- Enforce automatic fault-injection expiration TTLs.
- Avoid targeting real customer data without equivalent protection and approvals.

### Never Assume Implicit Permission to Inject in Production

Approval for one test **never implies permission** to disrupt an entire region or risk customer data. Require formal policy review, maintenance windows, and named owners per scope.

## 24. Pre-Game-Day Checklist

| Condition | Must Confirm |
|---|---|
| Objective | Written hypothesis and pass/fail criteria |
| Scope | Target cluster, zones, services, tenants, and duration |
| Authorization | Approvals matching production policy |
| Data | Synthetic/canary setup or data-protection controls |
| Backups | Verified recovery point, integrity, and restorability |
| Fault mechanism | Verified rollback and automatic TTL expiry |
| Safety | Abort criteria, error budgets, and blast-radius limits |
| Owners | IC, DB, app, networking, and security leads engaged |
| Observability | Dashboards, probes, logs, alerts independent of target fault domain |
| Controls | Stop permissions and out-of-band comms channels |
| Capacity | Surviving-zone N−1 headroom estimated |
| Timing | Maintenance window checked for conflicting changes |
| Recovery | Rejoin/rebalance/reconcile runbooks and data validators ready |

### Postpone or Cancel the Drill If:

- Production has an active unresolved incident.
- Backups or recovery paths remain unverified.
- Core monitoring or alerting is degraded.
- Nobody with rollback authority is present.
- Blast radius cannot be enforced as approved.
- Storage or durability headroom is already tight.
- Parallel deploys or migrations would muddy attribution.

## 25. Abort Criteria Must Be Explicit and Automated Where Possible

An experiment may define:

```text
ABORT if:
  - verified risk of data loss or cross-tenant exposure
  - critical write error rate above allowed threshold for X minutes
  - surviving DB nodes above safe CPU/disk/network utilization limit
  - backup/restore safety or quorum protection lost unexpectedly
  - fault scope extends beyond approved zone/service
  - monitoring/control channel unavailable
  - incident commander orders stop
```

Calibrate thresholds to real clusters and SLOs rather than copying placeholder values like `X minutes`.

### Stopping Fault Injection Is Not Completing Recovery

Once links between A and B heal, nodes may still be:

- Re-electing leaders or rejoining the cluster.
- Replaying WAL, oplogs, or commit logs.
- Running anti-entropy repairs.
- Rebuilding indexes.
- Rewarming caches.
- Catching up CDC streams.
- Reconciling conflicting writes or unknown outcomes.

Therefore rollback includes **halting the fault, verifying cluster health, and confirming data convergence**—not merely clicking “Stop experiment.”

### Independent Kill Switch for the Fault Injector

Every fault injector needs an owner, an expiry TTL, and a kill path **outside the fault domain being disrupted**. If stopping the experiment depends on isolated Zone A, you may fail to abort on schedule.

## 26. Protect Production with Dry Runs and Simulation

Before touching infrastructure:

1. Map quorums/voters and project surviving replicas.
2. Calculate N−1 capacity across surviving zones.
3. Trace dependency graphs, DNS, KMS, and identity routes.
4. Walk through tabletop timelines.
5. Rehearse client retries and unknown commits in an isolated lab.
6. Test restore access and alert delivery over independent paths.
7. Cross-check every rollback step.

### Common Fault Models

| Class | What to Simulate | Lab Example |
|---|---|---|
| Process crash | DB or worker process dies | Stop container/process in test namespace |
| Node unavailable | Full host lost | Isolate test node from cluster |
| Zone isolation | Network drop to all members in one AZ | Scoped network fault with TTL |
| Latency | Inter-zone RTT spikes | Network delay emulation in test network |
| Packet loss | Dropped TCP requests/responses | Bounded packet-loss rules |
| Asymmetric partition | One-way packet drops | Directional route/filter rules |
| Disk exhaustion | Writes/compactions rejected | Quota-capped volume in lab |
| Control-plane outage | Autoscaling/reconfig APIs down | Mock API disable or scoped IAM deny in test |
| Slow dependency | KMS, DNS, or secrets stall | Dependency latency simulator |
| Clock skew | Timestamp assumptions break | Controlled clock offset in isolated lab |

Never paste unscoped network-drop or disk-wipe commands into general runbooks where staff might run them in production. Trigger scenarios only through **approved fault-injection tooling** with scoped test targets and auto-expiry.

## 27. Tabletop Exercises: Drill Decision-Making Without Breaking Anything

Assign roles:

```text
Incident commander: decision/communication
SRE: ingress, metrics, retries, capacity
DBA: quorum, replicas, failover, consistency
App owner: business SLO, idempotency, degraded mode
Data pipeline owner: CDC, read models
Security: data exposure, access/restore controls
```

A moderator injects timeline prompts:

```text
09:00 Zone A network partially fails.
09:02 App A health remains green, DB majority in B+C.
09:04 Checkout retries amplify 4x.
09:06 New primary elected, writes still timeout from some clients.
09:09 CDC lag grows; Redis cache misses rise.
09:15 Network restored; old worker writes stale projection.
```

The team answers:

- Who notices the failure first?
- Is evidence sufficient to pinpoint the fault domain?
- When do we drain traffic from App A?
- Should read-only or degraded mode engage?
- Can payments or orders retry safely?
- Who verifies data correctness post-recovery?

**Tabletops expose procedural gaps cleanly** before injecting disruptive live faults.

## 28. Controlled Full-Zone Loss Drill Timeline

Sample **lab/staging** schedule:

```text
T-30m  Verify backups, quorum, load, dashboards, approvals.
T-10m  Start synthetic business probes and event recorder.
T-05m  Snapshot baseline; note current primary/shard leaders.
T0     Fault injector isolates Zone A (approved scope).
T+01m  Observe client latency, retries, errors, leader elections.
T+03m  Validate allowed reads and strong writes from Zones B/C.
T+05m  Check idempotent retries and unknown outcomes.
T+07m  Check CDC freshness and cache fallback load.
T+10m  Remove fault according to abort/experiment policy.
T+12m  Observe node rejoin, repair, rebalance, backlog drain.
T+20m  Reconcile all synthetic requests/records and projections.
T+30m  Collect incident evidence and pass/fail report.
```

Durations illustrate an approved test plan, not advice to let production outages linger while SLOs burn.

### Minimum Evidence Per Phase

- Fault-injector audit log: start, stop, exact targeted resources.
- Client request histories and idempotency keys.
- Cluster elections, topology, and reachability.
- Latency, error, and retry time series.
- Source revisions and quorum ACKs.
- Downstream source-to-visible lag.
- Capacity and resource utilization.

Without proof of which resources the fault actually isolated, a “pass” carries little weight.

## 29. Network Partition Drill: Both Sides Stay Alive

In an isolated environment, create a split:

```text
{Zone A}  X  {Zone B, Zone C}
```

Drive synthetic traffic from both sides:

| Client | Stale Read Permitted | Majority Write | Expected Behavior |
|---|---|---|---|
| A, minority | May succeed if API permits local reads | Must not commit against majority rules | Contract-valid error or pending |
| B, majority | Per source read concern | Succeeds after election | Single committed outcome |
| C, majority | Per source read concern | Succeeds after election | Single committed outcome |

### Test Cases

- Mutate the same entity ID from both sides.
- Issue concurrent conditional updates.
- Run read-after-write from the same client/session.
- Retry after a dropped ACK.
- Verify rejoin merges or rollbacks per engine.
- Record invocation/completion timestamps, source revisions, and response classes.

### Never Trust an “OK” Response Without Source Verification

A minority-side client may return HTTP 200 from a stale local cache. That is fine for a catalog within stale budgets, yet wrong if the API promised strong reads on depleted inventory.

## 30. Business Workflow Pass/Fail Matrix

| Workflow | Pass Criteria | Fail Criteria |
|---|---|---|
| Public catalog read | Correct scope, latency, and freshness per policy | Staleness breaches bound; tenant leak |
| Create order | At-most-one order per idempotency key; ACKed writes durable | Duplicate orders; ACKed writes lost |
| Reserve unique seat | Never confirms two buyers for one seat | Both partition sides commit the seat |
| Payment orchestration | Single logical charge or explicit `NEEDS_RECONCILIATION` | Retries cause double charges |
| Permission revocation | Never honors revoked privileges past contract bound | Stale cached grants succeed |
| Search projection | Lags within published budget, then catches up | Lost events, stalled recovery, silent gaps |
| Export job | Durable checkpointing; resumes with zero duplicate rows | Partial output marked complete |
| Audit trail | Mutations logged per durability contract | Silent audit loss |

Each row needs concrete **measurement methods and thresholds** in a real test plan; otherwise results get rationalized away afterward.

## 31. MongoDB: Replica Sets, Voting Members, and Elections

A MongoDB replica set pairs primary/secondaries with voting rules. During a full-AZ fault, watch:

```text
Zone A: member A, voting, initially primary
Zone B: member B, voting, secondary
Zone C: member C, voting, secondary
```

When Zone A drops:

1. Clients may see brief server-selection errors as the old primary vanishes.
2. Members B and C retain majority votes here and elect a new primary once eligible.
3. Clients must discover the updated topology.
4. Writes enforce configured write concern (e.g., `majority` when contracted).
5. Member A's replication lag, oplog window, and rejoin are monitored upon recovery.

### Election Completion ≠ Business Recovery

Even after a new primary wins election:

- Apps may stay stuck on old host routes.
- Driver/DNS topology refresh may lag.
- App retries may duplicate orders.
- Change streams may invalidate or gap.
- Survivors may saturate without Zone A's capacity.

Measure **time-to-first-successful-write** and **last-failed-request timestamp** from the client, not just election timestamps in DB logs.

### Write Concern and RPO

Weakly acknowledged writes lack the durability guarantees of majority-acknowledged writes when a primary drops. Never assume every client-acknowledged write survives failover. Test with a **synthetic write ledger** reconciled under live read/write concern settings.

### Arbiters Hold Zero Data

An arbiter participates in elections without storing data:

```text
Zone A: primary data member
Zone B: secondary data member
Zone C: arbiter
```

Losing Zone B strips data redundancy even if voting majority holds while connected members vote. Arbiters never substitute for data-bearing replica placement.

### Specific Tests

- Clean primary stepdown.
- Loss of primary AZ vs. loss of non-primary AZ.
- Network-isolating the old primary rather than killing its process.
- Failover while a secondary lags behind.
- Configured write concerns plus ambiguous timeout outcomes.
- Change stream resume continuity with zero dropped events.

## 32. Cassandra: Replica Placement and Consistency Levels

Cassandra distributes data by partition key, replication strategy, and per-query read/write consistency levels, with no single global write primary.

### Example: RF=3 Across One Datacenter

```text
RF=3
Zone A: replica 1
Zone B: replica 2
Zone C: replica 3
```

Provided every partition genuinely places one replica per zone (verify rack/snitch config), losing one zone leaves two replicas:

- Queries matching surviving consistency levels succeed.
- Stricter operations time out or return unavailable.
- Coordinators, token paths, and routing shift.
- **Large or hot partitions** can diverge sharply from cluster averages.

### Do Not Equate RF=3 with Three Fault Domains

`RF=3` does not place replicas in three separate AZs unless topology-aware placement/racks are properly configured. Verify actual replica placement.

### Measurements to Capture

1. Read/write availability at `ONE`, `LOCAL_QUORUM`, or your live CLs.
2. Coordinator latency under single-AZ loss.
3. Hinted handoff, anti-entropy, and repair backlogs post-recovery per engine/version.
4. Compaction, tombstones, and disk headroom on surviving nodes.
5. Conflict reconciliation ensuring stale overwrites never win.
6. Lightweight transactions (LWT) tested separately from standard writes.

### Caution on Repairs

Avoid kicking off unscheduled full repairs or major compactions mid-drill just to turn dashboards green—doing so elevates disk I/O and degrades p99. Align runbooks with exact versions and verified operational rules.

## 33. Redis: Primary/Replica, Sentinel, and Cluster Differ

Redis spans multiple architectures:

- Standalone or primary with async replicas.
- Redis Sentinel for automated monitoring and failover.
- Redis Cluster sharding keyspace across hash slots, primaries, and replicas.
- Managed Redis with provider-governed failover and placement.

### Cache Outage Drills

Even when Redis is a **rebuildable cache**, fast reconnection is only half the story:

```text
Redis Zone A fails
   |
   v
Cache hit ratio drops
   |
   v
MongoDB fallback QPS doubles
   |
   v
DB pool wait / p99 increases
```

Applications that fall back cleanly yet overwhelm downstream DB capacity still suffer outages.

### Drills When Redis Holds Critical State

If Redis backs sessions, rate limiters, distributed locks, or Streams, test stricter guarantees:

- Persistence and replication durability settings.
- Data-loss bounds under async replication failover.
- Sentinel quorum and Redis Cluster failover timing.
- Lock TTLs, leases, and external fencing.
- Redis Streams Pending Entries List (PEL) and consumer claims.

Never brush off Redis as “just a cache” if critical business state lives inside it.

### Redis Cluster: Hash Slots Under Zone Loss

A cluster spreads slot primaries and replicas across AZs. On zone loss, check:

- Which shards lost primaries?
- Which shards hold eligible surviving replicas?
- Is full slot coverage preserved?
- Do clients handle `MOVED`/`ASK` and topology refreshes?
- Do hash tags concentrate an entire tenant onto one hot slot?
- Does surviving memory/capacity fit post-failover load?

**A single shard losing slot coverage** breaks access for all keys hashed to its slots even while sibling shards look green.

### Never Tolerate Split-Brain in Lock Services

If Redis locks guard external side effects, test lease expiration, paused workers, and fencing. Sentinel/Cluster failover alone cannot guard every external mutation.

## 34. DynamoDB: Fault-Domain Testing on Managed Services

On managed NoSQL like DynamoDB, customers **cannot switch off cloud AZs or control underlying physical replicas**. Separate:

- **Provider-level resilience** documented in contracts.
- **Application-level resilience** when clients, networks, IAM, routes, regions, or dependencies fail.
- **Controllable experiment scope.**

### Safer Drills

In test environments:

- Block traffic from a slice of app clients to the DynamoDB endpoint using approved fault tools.
- Inject SDK latency and timeouts.
- Simulate throttling and provisioned-capacity exhaustion.
- Test retries, backoff, conditional writes, and idempotency.
- Isolate one application AZ and verify surviving AZs handle load.
- For Global Tables/multi-region setups, rehearse regional traffic failover per runbook.

### Never Claim You Proven Managed DB AZ Resilience via Client Blocks

Severing **client network access** tests how the application handles endpoint unreachability—it **does not prove** how the managed database handles a real provider AZ failure. Document the exact fault model honestly.

### Global Tables and Conflict Semantics

Active-active multi-region replication behaves differently depending on table modes. Concurrent writes to the same logical item across two regions can conflict under provider conflict-resolution semantics. “Both regions writable” does not imply strong global invariants.

### Throttling and Failover Load

During disasters, concentrating traffic onto fewer regions/tables triggers hot-key throttling. Record logical request success, attempt counts, consumed capacity, and end-to-end p99—not solely SDK retry counters.

## 35. Elasticsearch / OpenSearch: Shard Allocation and Search/Write Continuity

Search clusters host:

```text
Index orders
  primary shard P0
  replica shard R0

Zone A: P0
Zone B: R0
Zone C: coordinator / other shards
```

Upon losing Zone A:

- Replicas promote according to engine and allocation policy.
- Detection, master/cluster-manager checks, and shard reassignment take time.
- Searches may succeed, return partial shard results, or fail per query settings.
- Indexing latency can climb or reject writes.
- Shard recovery and rebalancing spike disk I/O afterwards.

### Search ACK vs. Search Visibility

```text
Index write acknowledged
Search index refresh pending
Query still returns old result
```

Separate during evaluation:

- Search API availability.
- Indexing API ACK and durability.
- Refresh / query visibility lag.
- Source-to-index freshness (CDC).
- Missing or duplicate documents.

### Look Beyond Cluster Color

A “green” or “yellow” shard state never guarantees p99 latency, correctness, or search accuracy. Conversely, one unassigned replica lowers redundancy while search keeps serving; severity depends on risk and time-to-repair.

## 36. Document vs. Graph vs. Wide-Column: Distinct Fault Targets

| Datastore Type | Additional Drill Checks |
|---|---|
| Document | Transaction/read concern, primary election, change streams |
| Key-value | Single-key authority, TTL/caches, conditional writes |
| Wide-column | Partition hotspots, replica placement, per-query consistency |
| Graph | Traversal fan-out, cross-partition edges, relationship consistency |
| Search | Shard allocation, index refresh, replica promotion |
| Vector | ANN index availability, shard recall completeness, stale embeddings |
| Time series | Ingest ordering, retention, downsampling/rollups |

Never use a simple `GET key=foo` canary to prove a **multi-hop graph traversal** meets latency SLOs or a **vector query** retains full recall under AZ loss.

### Access-Pattern-Specific Outcomes

Graph:

```text
Get node by ID: 20 ms
Traverse relationships depth 5: timeout
```

Search:

```text
Index document success: yes
Query returns incomplete shards: yes
```

Time series:

```text
Ingest accepts points
Late events or rollups not visible
```

**Tie availability SLIs to real user operations**, never one generic health check across wildly different query shapes.

## 37. Sharding: Zone Loss Hits Shards Unevenly

A sharded NoSQL topology:

```text
Shard S1: primary in A, replicas B/C
Shard S2: primary in A, replicas B/C
Shard S3: primary in B, replicas A/C
Shard S4: primary in C, replicas A/B
```

Losing Zone A forces failovers on S1 and S2; S3 and S4 keep primaries yet lose secondary capacity. Client calls may:

- Route to a single shard.
- Scatter-gather across all shards.
- Execute cross-shard transactions or conditional ops.

### Measure Per Shard

- Which shards went unavailable?
- Shard leader election times.
- Replica lag and recovery overhead.
- Hot-shard query latency.
- Cross-shard transactions and aggregations.
- Rebalancing data movement.

Global mean latency hides a hot shard timing out for a major tenant. At the same time, alerting per partition key explodes cardinality; track bounded shard/cluster IDs paired with targeted trace sampling.

## 38. CDC and Event Pipelines: A Healthy Source Is Not Enough

Pipeline:

```text
MongoDB Orders
   |
   v
CDC connector -> Kafka -> Search consumer -> Search index
```

When Zone A drops:

- Connector pods may vanish.
- Connectors may read source events without checkpointing positions.
- Broker partition leaders fail over.
- Consumer groups rebalance.
- Search indexes relocate shards.

### Three Independent Progress Markers

1. Source CDC position / resume token checkpointed.
2. Broker topic/partition offsets durably published.
3. Consumer offsets committed after sink durability.

Progress on one marker never guarantees the whole pipeline caught up.

### Verify in Drills

- Events acknowledged by the source appear on the broker per bridge guarantees.
- Duplicate publishes post-failover produce zero duplicate business effects.
- Resuming across source checkpoints loses zero events.
- Consumers never commit offsets before durable sink writes.
- Post-catch-up search revisions match latest source revisions.
- Source WAL/oplog/stream retention outlasts connector outages.

### CDC Backlogs Belong in Recovery Time

Source DB reads/writes might recover in 3 minutes while search stays 45 minutes stale. If user contracts require 60-second search freshness, **recovery is incomplete** even though the primary cluster is healthy.

## 39. Retention Windows and Catch-Up Capacity

Suppose:

```text
Source change log retention: 60 min
Connector unavailable:       45 min
Connector backlog replay:    30 min
```

If source logs expire after 60 minutes while replay takes 30 minutes starting at minute 45, logs age out before catch-up finishes. That creates **permanent replay loss**, not merely “a slow consumer.”

### Estimating Drain Time

Given backlog \(B\) events, source arrival rate \(\lambda_{\text{in}}\) events/s, and consumer throughput \(\mu_{\text{out}}\) events/s:

\[
T_{\text{drain}}\approx
\frac{B}{\mu_{\text{out}}-\lambda_{\text{in}}}
\]

provided \(\mu_{\text{out}}>\lambda_{\text{in}}\), throughput stays steady, and retention holds. If consumers process 1,000 events/s while the source emits 1,200 events/s, waiting never clears the backlog.

### Additional Metrics

- Age of oldest unprocessed event.
- Source log retention headroom.
- Source replication/WAL backlog.
- Broker partition offset lag.
- Consumer sink write failures.
- End-to-end source-to-visible latency.

An alert watching only `Kafka lag = 0` stays blind if the source connector stalled publishing minutes earlier.

## 40. Cache Fallbacks: Can the Database Survive a Miss Storm?

Cache outage chain:

```text
Redis cache in Zone A fails
     |
     v
App B/C cache MISS
     |
     v
DB read QPS increases 5x
     |
     +-- pool wait increases
     +-- read p99 increases
     +-- DB write quorum overloaded
```

### Verifiable Safeguards

- Cache keys include full tenant/scope prefixes.
- Bounded fallback concurrency.
- Single-flight coalescing per canonical key.
- TTL jitter and rate-limited prewarming.
- Rate limits prioritizing critical read/write traffic.
- Stale-while-revalidate only where freshness permits.
- Never serve stale authorization grants or inventory balances when forbidden.

### During Drills

Do not inject a single isolated cache miss; simulate **full-zone cache loss** under realistic concurrent read/write traffic.

### Post-Fault Cache Rewarm

Redis coming back up does not end load: millions of cold keys rewarm simultaneously, sparking secondary stampedes. Track time-to-normal-hit-ratio, DB fallback QPS, p99, and eviction rates post-recovery.

## 41. Multi-Region: Active-Passive, Warm Standby, and Active-Active

Common architectures:

### Active-Passive

```text
Region R1: serves reads/writes
    |
    +-- async replication --> Region R2: standby
```

When R1 drops, traffic shifts to promoted R2 per runbook. Verify:

- RPO governed by async replication lag.
- RTO covering promotion, DNS/ingress, and client configs.
- Key management and secret availability in R2.
- Sufficient capacity in R2.
- Post-failover source-of-truth designation.
- Safe failback path.

### Warm Standby

R2 runs at scaled-down capacity and must scale up during disaster. True RTO includes **scaling time, index/cache warm-up, and topology updates**. If the control plane is also degraded, verify whether emergency scaling succeeds.

### Active-Active

```text
R1 handles local writes  <--->  R2 handles local writes
```

Far harder due to conflict resolution, global uniqueness, ordering, session consistency, and data ownership. Both regions may keep accepting writes during WAN splits, requiring domain invariants such as:

- Per-region ownership or escrow quotas.
- Validated CRDT or merge semantics.
- Conditional access to shared authorities where required.
- Conflict queues, compensation, and reconciliation.

Never write “active-active = zero data loss and zero conflicts” unless backed by an actual conflict protocol.

## 42. Region Failover Must Prevent Split-Brain and Unsafe Failback

A disaster runbook lacking fencing:

```text
T0 R1 active.
T1 R1 unreachable from operators.
T2 Promote R2.
T3 R1 still serves some local clients.
T4 Both R1 and R2 accept writes.
```

Once links heal, both regions hold conflicting writes. Systems lacking multi-master reconciliation enter **split-brain**.

### Required Protections

- Explicit rules establishing **write authority** / epochs.
- Supported fencing/disabling of the old primary's write paths.
- Clear quorum/control authority or failover policy.
- Idempotency keys and post-failover reconciliation.
- Routing safeguards preventing clients from hitting the stale authority.
- Verified replication catch-up before **failback**.
- Never flip replication backwards blindly after both sides diverged.

### Detection Is Not Proof of Death

If R2 cannot reach R1, that **does not prove R1 stopped**. R1 may be partitioned and still serving clients. Design failovers without assuming “unreachable = no writes occurring.”

### Recovery Safety

When R1 reconnects, never reattach it to replication in a way that overwrites R2's newer state. Follow engine-specific rejoin, rebuild, and failback integrity procedures.

## 43. Choosing Failover Mode: Manual vs. Automatic

| Criterion | Automatic Failover | Manual Failover |
|---|---|---|
| Speed | Faster recovery possible | Depends on operator response |
| Split-brain risk | Demands airtight correctness protocol | Humans can still misjudge |
| Fault estimation | Relies on health checks/elections | Can cross-check multiple signals |
| Scale | Suits frequent localized faults | Impractical across thousands of incidents |
| Governance | Pre-coded rules and abort gates | Human approvals and evidence |

Neither fits everywhere. Consensus clusters routinely automate **intra-cluster** leader failovers, whereas **cross-region promotions** often require tighter human/policy gating due to RPO, conflicts, and WAN partitions.

### Risk-Based Decisions

- Stale-tolerant read caches can fail over automatically.
- Payment ledgers and strong cross-region write authorities demand epoch/partition verification and provider-state checks.
- Bypassing auth or dropping write durability just to shave RTO is dangerous.

## 44. N−1 Capacity and “Failover Succeeded Yet Missed SLO”

Suppose three AZs deliver 12,000 requests/s total (4,000 per AZ). Losing one AZ pushes all 12,000 onto two AZs—6,000 each.

If each AZ sustains at most 5,000 requests/s within SLO:

\[
2\times5000=10000<12000
\]

Even with healthy replication and quorum, **the cluster is 2,000 requests/s short**.

### Two Ways to Handle This

1. Provision standing N−1 headroom sized for peak traffic.
2. Adopt an explicit degraded mode using **priority admission control** under published business contracts.

Do not bank on reactive autoscaling if launching nodes, warming caches, and rebalancing take several minutes—count that delay inside RTO and availability SLOs.

### Skewed Workloads

Hot tenants or keys overload specific shards. Total cluster headroom can appear fine while a single shard hits 100% and spikes tail latency. Measure per shard, tenant tier, and operation type rather than global CPU alone.

## 45. Software Rollouts Meet Failover

Mid-rolling-upgrade:

```text
Zone A: app v4 / DB version X
Zone B: app v5 / DB version X
Zone C: app v5 / DB version X
```

Losing Zone A leaves v5 running cleanly; losing Zones B/C forces legacy v4 apps to survive against schemas or data touched by v5.

### When Should Failover Drills Run?

- Before and during rolling upgrades in authorized test environments.
- While mixed old/new client versions coexist.
- Across schema, codec, or event-version shifts.
- After tuning driver retry/discovery settings.
- During topology or quorum migrations.

### Risks

- Old apps fail to deserialize new field values.
- Older event consumers reject new schemas.
- Legacy client drivers fail discovery on new cluster topologies.
- Divergent feature flags across zones.
- Database schema migrated forward yet incompatible with app rollback.

**High availability spans the full deployment lifecycle**, not merely steady state.

## 46. Degraded Mode Must Expose Honest API Semantics

Sample policy:

| Endpoint | Degraded Response | Condition |
|---|---|---|
| `GET /products` | Stale catalog with freshness metadata | Within stale allowance |
| `GET /orders/{id}` | Reject strong read if source contract unmet | Never return false state |
| `POST /orders` | `503` or `202 Pending` if intent persisted durably | Never fake committed success |
| `POST /payments` | Unknown / reconciliation state | Never double-capture |
| `GET /search` | Stale results with degraded flag | Within freshness SLO |
| Admin writes | Reject if authz or quorum unverified | Zero security bypass |

### Conditions on `202 Accepted`

Only return `202` if the **request is durably stored** at a safe authority with a guaranteed execution/retry workflow. Never hold intents in volatile Zone A RAM while promising later completion.

### `Retry-After` Is Guidance, Not a Promise

Returning `503` with `Retry-After` helps pace retries, yet avoid guaranteeing exact recovery timestamps you do not control. Clients still need backoff, jitter, and idempotency.

## 47. SLO Evaluation Must Capture Time Distribution and Traffic Volume

Reporting “99.9% uptime over the test hour” can mask:

- Complete outage for the first 30 seconds before recovering.
- 100% failure rate isolated to one zone or large tenant.
- 20× p99 spikes while status stays HTTP 200.
- 20-minute CDC source-to-visible lag.
- Expired stale cache responses.

### Better Aggregations

- Success ratio across logical business operations.
- Latency percentiles and compliance rates (p50/p95/p99).
- Error budget consumed during the drill.
- Per-region, per-zone, and per-tenant-tier breakdowns.
- Worst minute / short-window availability.
- End-to-end user journey completion rate (checkout).
- Per-operation recovery time distributions.

### Traffic-Weighted vs. Local Slices

If Region R1 carries 99% of traffic and R2 carries 1%, global success ratios mask total R2 failure. Measure both global and critical local slices while keeping metric labels bounded away from per-user/per-tenant cardinality explosions.

## 48. Observability Must Live Outside the Tested Fault Domain

Anti-pattern:

```text
Metrics server: Zone A
Logs collector: Zone A
Alertmanager: Zone A
Chaos controller: Zone A

Experiment: isolate Zone A
Result: monitoring disappears
```

The moment the fault lands, **evidence vanishes** and you lose SLO visibility. Require:

- Blackbox probes launched from separate zones.
- Redundant monitoring/telemetry storage outside the isolated zone.
- Fault-injector audit logs shipped independently.
- Alert routing that does not rely solely on the target fault domain.
- Documented clock sync and trace correlation.
- An operational trigger aborting experiments if metrics go dark.

### Missing Data ≠ Zero Errors

If Zone A's exporter vanishes, Prometheus returns empty vectors; `lag > threshold` alerts never fire on missing series. Build dedicated **telemetry-coverage / no-data alerts** alongside external probes.

### Clocks Can Skew

Under partitions, node clocks drift; compare event vs. completion timestamps carefully for clock skew. Verifying linearizability requires trustworthy invocation/completion tracking with explicit uncertainty margins rather than naive log timestamp sorting.

## 49. Metrics to Collect During Game Days

| Suggested Metric | Purpose |
|---|---|
| `business_read_success_ratio` | Valid reads meeting deadline and consistency |
| `business_write_success_ratio` | Contract-valid business writes |
| `business_unknown_outcome_total` | Writes with indeterminate commit status |
| `request_duration_seconds` histogram | p95/p99 and error budget burn |
| `client_driver_retry_attempts_total` | Retry amplification |
| `client_pool_wait_seconds` | Connection pool contention |
| `client_server_selection_latency` | Topology rediscovery time |
| `db_quorum_availability` | Quorum and election status |
| `db_leader_changes_total` | Failovers and fencing transitions |
| `db_replica_lag_seconds` | Engine-specific RPO/freshness indicator |
| `db_repair_or_rebuild_backlog` | Recovery drain progress |
| `db_disk_capacity_headroom` | Compaction and rejoin disk safety |
| `redis_evictions_total` | Cache eviction pressure |
| `cache_fallback_qps` | Fallback shock hitting source DB |
| `cdc_source_checkpoint_lag` | Source reader checkpoint progress |
| `broker_consumer_lag` | Broker offset backlog |
| `projection_freshness_seconds` | Derived data visibility lag |
| `duplicate_business_effects_total` | Correctness breaches |
| `acked_writes_missing_total` | Durability/RPO breaches |
| `fencing_rejects_total` | Stale-owner writes blocked |
| `fault_injector_scope_audit` | Verifies fault hit exact target scope |
| `test_restore_duration` | Recoverability timing if exercised |

These are **illustrative metric names**, not universal defaults across every SDK or NoSQL store. Map them to real counters, gauges, histograms, events, and reconciliation jobs.

### Record Both Retry Attempts and Logical Requests

```text
1 customer order
  -> attempt1 timeout
  -> attempt2 success

business logical requests = 1
driver attempts           = 2
```

Never report raw driver attempt failures as user-facing availability when SLOs sit at the logical business boundary.

## 50. Post-Drill Request History Verification

Sample experiment record:

```json
{
  "testRunId": "GAME-2026-11-14-01",
  "requestId": "REQ-1001",
  "operation": "CreateOrder",
  "idempotencyKey": "REQ-1001",
  "scope": "synthetic-tenant-T01",
  "invokeTime": "2026-11-14T10:00:00Z",
  "completeTime": "2026-11-14T10:00:05Z",
  "resultClass": "UNKNOWN_TIMEOUT",
  "sourceRevision": null,
  "observedOrderIdsAfterRecovery": ["ORDER-1001"]
}
```

This is an **illustrative synthetic record**, not proof of correctness by itself.

### Why Capture Invocation and Completion?

It lets you verify:

- Which requests overlapped concurrently?
- Did any read start strictly after a write completed?
- Did any read return stale state violating its consistency contract?
- Did one idempotency key ever create two logical effects?
- Did any acknowledged write vanish when reading the source post-recovery?

### Always Resolve Unknown Outcomes

Never file `UNKNOWN_TIMEOUT` under “confirmed failed write” and walk away. Post-fault, query authoritative ledgers/sources to classify committed, pending, or manual-reconciliation states.

### Test Data Safety

Use synthetic customers, orders, and payment sandboxes only—never fire real payments to test double-charging.

## 51. Java 17: Client Probe Model Recording Logical Outcomes

To measure service continuity accurately, a Java probe separates **business outcomes** from raw DB retries while logging request histories. This driver-agnostic pattern plugs cleanly into MongoDB, Cassandra, or DynamoDB test adapters.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;

enum Outcome {
    SUCCESS,
    REJECTED_BY_CONTRACT,
    UNKNOWN_TIMEOUT,
    UNEXPECTED_FAILURE
}

record ProbeResult(
    String operationId,
    String operation,
    Instant invokedAt,
    Instant completedAt,
    Outcome outcome,
    String observedRevision,
    String errorCategory
) {}

interface NoSqlCanaryAdapter {
    // Must use a dedicated synthetic namespace.
    String writeIdempotently(
        String operationId,
        String payload,
        Duration deadline
    ) throws Exception;

    String readRevision(
        String operationId,
        Duration deadline
    ) throws Exception;
}

public final class AvailabilityProbe {
    private final NoSqlCanaryAdapter adapter;

    public AvailabilityProbe(NoSqlCanaryAdapter adapter) {
        this.adapter = adapter;
    }

    public ProbeResult createOne(Duration deadline) {
        String id = UUID.randomUUID().toString();
        Instant start = Instant.now();
        Outcome outcome = Outcome.UNEXPECTED_FAILURE;
        String revision = null;
        String error = null;

        try {
            revision = adapter.writeIdempotently(
                id,
                "synthetic-canary-data",
                deadline
            );
            outcome = Outcome.SUCCESS;
        } catch (java.util.concurrent.TimeoutException ex) {
            // Remote outcome may be unknown even though client timed out.
            outcome = Outcome.UNKNOWN_TIMEOUT;
            error = "timeout";
        } catch (Exception ex) {
            error = "other";
        }

        return new ProbeResult(
            id, "CreateCanary", start, Instant.now(),
            outcome, revision, error
        );
    }
}
```

### Limitations Not Solved by This Snippet

- `NoSqlCanaryAdapter` must implement **atomic idempotency** and engine-specific durability, not just insert random keys and retry.
- `TimeoutException` may be wrapped in SDK-specific exceptions; adapters must classify per exact API contracts.
- `Instant.now()` is not monotonic; measure durations with `System.nanoTime()` or monotonic timers, keeping wall clocks solely for log correlation.
- Even a `SUCCESS` outcome still requires post-failover reconciliation to detect lost writes.
- Never log sensitive payloads, credentials, or raw stack traces into metrics.
- Enforce rate limits, cleanup/TTLs, and a kill switch on all probes.
- This snippet is **not runnable standalone**; it is an educational probe/adapter design.

## 52. Java: Verifying Read-Your-Writes and Idempotent Retries

Core check sequence:

```text
1. Create synthetic order with idempotencyKey K.
2. Record ACK/revision R if success.
3. Simulate/recover from fault.
4. Retry create with K.
5. Read authoritative source by K.
6. Assert exactly one logical order and expected revision.
```

Pseudo-Java:

```java
record OrderAttempt(
    String idempotencyKey,
    String orderId,
    String resultClass
) {}

interface OrderTestRepository {
    OrderAttempt createWithKey(
        String key,
        String syntheticPayload
    ) throws Exception;

    long countOrdersByIdempotencyKey(String key)
        throws Exception;
}

public final class IdempotencyProbe {
    public static void assertOneLogicalOrder(
        OrderTestRepository repository,
        String key
    ) throws Exception {
        long count = repository.countOrdersByIdempotencyKey(key);
        if (count != 1L) {
            throw new IllegalStateException(
                "Expected one order for test key; count=" + count
            );
        }
    }
}
```

### Purpose

This code does not prove an application implements idempotency correctly; it expresses the **post-retry/post-failover assertion** to verify. The repository must query the authoritative source directly rather than reading a potentially stale cache.

### What If Count = 0 After Timeout?

Cross-check the transaction/operation ledger and retry semantics; the write may have aborted or remain pending. If a write was acknowledged before the fault yet reads `count = 0` after recovery, that signals a **durability/RPO violation** under contract.

## 53. Managing Time Windows and Measuring p99 Properly

A benchmark tool might report:

```text
Average latency: 80 ms
Max latency: 20 seconds
p99 latency: 4 seconds
```

Low averages never prove SLO compliance. During failovers, tail requests sit through server-selection timeouts, retries, and queue stalls.

### Slice by Phase

1. Pre-fault baseline.
2. Fault injection and leadership transition.
3. Steady state while fault domain remains out.
4. Link and node restoration.
5. Rebuild, repair, and CDC catch-up.

Aggregating across the entire hour hides slow recoveries inside baseline averages.

### Coordinated Omission

**Closed-loop** load generators (waiting for one request to finish before sending the next) slow down automatically when DB latency rises, underreporting affected traffic. To test under fixed offered load, consider controlled open-loop generators and report separately:

- Offered requests/s.
- Achieved successful requests/s.
- Rejected/throttled requests.
- Queue waits and client timeouts.
- Full p50/p95/p99 distributions and histograms.

### Never Exceed Approved Load Ceilings

Load tests need hard rate caps and abort criteria. Crushing a database to collapse is a stress test, not a zone-loss continuity drill.

## 54. Combine PromQL and Reconciliation Instead of One Chart

Suppose Java services export:

```text
business_operations_total{
  service="orders",
  operation="create",
  outcome="success|error|unknown"
}
```

A 5-minute logical error ratio (sample expression):

```promql
sum by (service, operation) (
  rate(business_operations_total{
    service="orders",
    operation="create",
    outcome="error"
  }[5m])
)
/
clamp_min(
  sum by (service, operation) (
    rate(business_operations_total{
      service="orders",
      operation="create"
    }[5m])
  ),
  1e-9
)
```

This assumes clean instrumentation and labels. Notice `unknown` sits in the denominator without appearing in the `error` numerator; real SLOs must explicitly **classify unknown outcomes as failures or deadline-bounded pending states**, never silently treating unknown as success.

### Telemetry-Loss Alerts

If Zone A runs an exporter that goes dark, per-node series vanish and `lag > threshold` stops firing. Pair with:

- Scrape target health alerts.
- Independent synthetic probes.
- No-data alerts when expected sources disappear.
- External heartbeats on the notification pipeline if needed.

### Reconciliation Remains Mandatory

Success-rate metrics miss duplicate orders returning HTTP 200. Only **reconciling idempotency ledgers + source state + downstream side effects** catches correctness bugs.

## 55. Prevent Metric Cardinality Explosions in Game Days

Anti-pattern:

```text
db_probe_latency{
  requestId="REQ-123456",
  orderId="O-1001",
  email="person@example.invalid"
}
```

Creating one time series per request blows up cardinality and leaks PII.

### Safer Labels

```text
environment, service, operation, region,
zone, database_cluster, error_class, experiment_id
```

Keep `experiment_id` bounded across retention windows. Put raw request IDs and order IDs inside access-controlled structured logs and traces, **never** in metric labels.

### Data Protection

Keep canary data synthetic, logs redacted, and dashboards free of secrets, raw payloads, and real customer names. A resilience drill must never become a security breach.

## 56. Recovery When Networks Reconnect: Rejoin ≠ Over

Once the fault injector heals the network:

```text
Zone A reconnects
    |
    +-- old leader/worker may return
    +-- replicas catch up
    +-- shards redistribute
    +-- CDC replay duplicates possible
    +-- caches rewarm
    +-- background repair/compaction increases load
```

### Track Recovery Phases

**Phase 1 — Network recovered:** links and sockets restore.

**Phase 2 — Cluster control recovered:** elections, topology, and configs converge.

**Phase 3 — Data recovered:** replicas and partitions catch up or repair.

**Phase 4 — Downstream recovered:** CDC, search, and cache projections re-enter freshness bounds.

**Phase 5 — Business reconciled:** unknown writes, duplicates, and invariants verified.

Never declare a game day finished at Phase 1 when the goal is **accurate, complete service continuity**.

## 57. Catch-Up and Rebalancing Can Trigger Secondary Outages

A rejoining zone immediately pulls replicated state:

```text
Disk/network: busy with replica catch-up
CPU: index rebuild
DB clients: normal production traffic
Cache: cold keys
CDC: backlog replay
```

Recovery traffic contends directly with live users. Mitigate with:

- Bounded repair and rebuild concurrency.
- Throttled background tasks.
- Priority scheduling for user-critical traffic.
- Monitored wave rebalancing.
- Pre-verified disk headroom for compaction and index rebuilds.
- Holding off premature scale-downs until backlogs finish draining.

### A Counterintuitive Outcome

Write p99 can actually **worsen after the fault ends** due to concurrent rebuilds and cache warm-up. Always measure post-fault tail latency past `t0–t10`.

## 58. Backups and Restores Under Full Fault-Domain Loss

When majority/source logs cannot recover and restoration is required:

```text
Select verified recovery point
   |
   v
Validate object integrity and decryption keys
   |
   v
Restore into approved isolated target
   |
   v
Replay change logs within retained window
   |
   v
Validate tenant scope / invariants / indexes
   |
   v
Promote/route clients with fencing
```

### Check Explicitly

- Do valid backups live outside the lost fault domain?
- Are KMS keys and IAM identities usable in the recovery region?
- What is the measured restore time (RTO)?
- How many acknowledged writes fall after the recovery point (RPO)?
- Do snapshots and replay logs share a consistent boundary?
- Could restore resurrect deleted data or overwrite newer revisions?

### Disaster Recovery Requires More Than a Backup File

Backups fail recovery when:

- KMS key grants are missing.
- IaC, schemas, or index specs are missing.
- Archives sit in the same dead region.
- Log retention expired before replay.
- Recovery capacity/quotas fall short.
- The restore runbook was never rehearsed.

**Backup presence does not equal restore capability.**

## 59. Security and Emergency Permissions During Failover

Under disaster pressure, teams are tempted to widen access hastily:

```text
Grant DB admin to all operators
Open public object storage
Disable TLS verification
Disable authz for API
```

Shaving short-term RTO by breaking security is never acceptable resilience engineering.

### Safer Break-Glass

- Time-bounded credentials/roles under formal approval.
- Strong authentication and full auditing.
- Scoped by destination, environment, and operation.
- Separate restore execution from key-decryption rights where appropriate.
- Automatic expiration and revocation.
- Post-incident audit and reconciliation.

### Recovery Must Never Leak Tenant Data

Cross-region restores or rebuilds can alter routes, ACLs, or index aliases. Verify afterward:

- App tenant isolation.
- Source DB roles and policies.
- Search index aliases.
- Tenant-scoped cache key prefixes.
- CDC consumer ACLs and downstream secrets.

Restoring 100% traffic while returning another tenant's data is a **catastrophic failure**.

## 60. Risks of Reflexive “Self-Healing” During Drills

Certain knee-jerk fixes worsen outages:

| Reflexive Action | Why It Is Dangerous | Right Approach |
|---|---|---|
| Restart all replicas | Can break quorum and lose leaders | Check fault domains; rolling procedure |
| Force primary without fencing | Split-brain and conflicting writes | Enforce explicit authority/quorum policy |
| Disable write concern / durability | Can lose acknowledged writes | Uphold business durability contract |
| Retry payments with new IDs | Double charges | Idempotency + provider reconciliation |
| Flush the entire cache | Source DB stampede | Bounded fallback, TTLs, generations |
| Skip CDC offsets for speed | Lost derived updates/deletes | Controlled replay, DLQs, reconciliation |
| Unbounded concurrency bumps | Retry storms overload survivors | Bounded admission and backoff |
| Immediate full repair/compaction | Disk and I/O saturation | Planned rate-limited recovery |
| Scale down while replicas lag | Drops redundancy and capacity | Verify catch-up and headroom first |
| Broad alert silencing | Hides secondary outages | Scoped, time-bounded alert triage |

### Practice Holding Back

A good game day trains teams to **choose NOT to run dangerous commands**, not merely type recovery snippets faster. The goal is **correctness and continuity**, not turning dashboards green quickest.

## 61. Reusable Game-Day Plan Template

```yaml
experiment:
  id: "GF-2026-11"
  title: "Orders - simulated Zone A isolation"
  environment: "isolated-preproduction"
  owner: "orders-sre"
  approved_by: "policy-defined-approvers"
  hypothesis:
    reads: "allowed reads within stated freshness/latency SLO"
    writes: "majority-backed writes do not lose acknowledged effects"
    retries: "idempotent writes produce one logical effect"
    recovery: "CDC projections catch up within defined budget"
  fault:
    class: "zone-network-isolation"
    scope: "approved-zone-A-test-resources"
    direction: "bidirectional"
    duration: "approved-short-duration"
    automatic_expiry: true
  controls:
    synthetic_data_only: true
    independent_monitoring: true
    manual_kill_switch: true
    rollback_documented: true
    abort_thresholds: "see experiment approval"
  evidence:
    - "synthetic-request-history"
    - "cluster-topology-timeline"
    - "client-error-and-latency-metrics"
    - "cdc-source-and-consumer-checkpoints"
    - "post-recovery-reconciliation"
```

This is an **illustrative design template**; it does not match syntax of any specific chaos tool and confers zero authorization to inject faults. Populate real approvals, scopes, abort thresholds, and durations explicitly.

### Avoid Missing or Misaligned Abort Thresholds

Never set `abort_thresholds: "any errors"` when testing an expected controlled error path—nor wait until “every node dies” while customers are severely impacted. Anchor thresholds to SLOs, data safety, and blast radius.

## 62. Results Report Template: Pass/Fail Requires Evidence

```text
Experiment: GF-2026-11
Environment: preproduction
Fault: Zone A bidirectional isolation, 10-minute window
Actual affected resources: 3 app pods, 1 DB member, 1 cache replica

Expected:
  - majority writes from B/C resume under 60s
  - no acknowledged order lost
  - no duplicate order per idempotency key
  - search freshness returns under 60s within 15m of recovery

Observed (hypothetical):
  - majority writes resumed in 78s (FAIL)
  - 0 acked orders missing (PASS)
  - 0 duplicate orders (PASS)
  - search caught up after 21m (FAIL)

Root findings:
  - client DNS cache retained old primary route
  - CDC workers underprovisioned for catch-up

Actions:
  - adjust discovery/driver configuration after verification
  - increase bounded CDC recovery capacity
  - re-run game day with identical workload/fault scope
```

Values above are **hypothetical training examples**, not real cluster measurements.

### Sections to Include in Real Reports

| Section | Contents |
|---|---|
| Traceability | Experiment ID, tickets, approvals, software versions |
| Baseline | Traffic, p99, pools, topology, resource headroom |
| Actual fault | Scope, start/stop timestamps, injector audit log |
| Service | Success/error/timeout rates, throughput, p50/p95/p99 |
| Data | ACKed writes, source revisions, consistency, duplicates |
| Recovery | Leader transitions, rejoin, repairs, CDC catch-up |
| Safety | Abort events, unintended impacts, security checks |
| Follow-up | Owners, severity, due dates, regression tests |

### When to Mark Results Inconclusive

- Fault injector failed to isolate the intended zone cleanly.
- Test traffic was unrepresentative.
- Telemetry dropped out mid-test.
- Unrelated cluster incidents overlapped.
- Authoritative write verification was missing.
- Policy abort ended the run before gathering evidence.

**Inconclusive is not a pass.** Report “unproven” honestly rather than stretching ambiguous telemetry into success.

## 63. Fault-Injection Matrix for a NoSQL Service

| Scenario | Test Axis | Primary Question |
|---|---|---|
| Kill 1 DB process | Node crash | Do quorum/leader update and clients notice? |
| Lose AZ hosting leader | Full fault domain | What are RTO and surviving capacity? |
| Lose AZ without leader | Full fault domain | Do replication/redundancy drop dangerously? |
| Isolate minority AZ | Network partition | Is the minority cleanly fenced? |
| Inject asymmetric drops | Partial partition | How do retries and unknown outcomes behave? |
| Delay inter-zone packets | Network latency | How do p99, commits, and failure detectors react? |
| Break DNS/metadata endpoint | Discovery/control dependency | Can clients route to live DB nodes? |
| Deny KMS/secrets briefly | Security dependency | How do existing sessions vs. new boots behave? |
| Take cache AZ offline | Dependent outage | Does DB fallback capacity hold? |
| Lose broker zone | Event pipeline | How do CDC/consumer offsets and lag behave? |
| Pause CDC connector | Log retention | Do resume/replay cover without gaps? |
| Pause old worker past lease expiry | Stale ownership | Does the sink reject old epochs? |
| Kill app post-sink-commit before checkpoint | Ambiguous processing | Is replay duplicate-safe? |
| Drop search replica AZ | Derived serving | Do query availability and visibility hold? |
| Block backup-region access | Recoverability | Are backups and keys independent? |
| Restore old snapshot into isolated region | DR | What are RPO, RTO, and delete replay behavior? |
| Peak load under zone loss | N−1 capacity | How do p99, queueing, and throttling behave? |
| Client write timeout after commit | Ambiguous write | Does exactly one business effect persist? |
| Heal fault and rejoin nodes | Recovery | Do repairs/backlogs stabilize without regression? |

Vary **one primary fault axis at a time** when starting out, rather than severing network, disk, DNS, and KMS all together on day one.

## 64. Case Study A: Three Voters with Two in One AZ

Topology:

```text
Zone A: Voter 1, Voter 2
Zone B: Voter 3
Zone C: App only
```

Majority of three voters is 2. Losing Zone A leaves:

\[
3-2=1<Q=2
\]

Quorum is lost and quorum-backed writes stall. Tweaking client retries **cannot conjure a missing majority**.

### Lesson

If the goal is surviving loss of *any* single AZ, evaluate voter and replica placement zone by zone, never by total cluster node count.

### Assessment

- If the architecture claimed “survives any single-AZ loss,” it **fails its design goal**.
- If business policy permits temporary read-only operation, verify degraded responses match contract.
- Re-place voters/replicas through planned maintenance procedures—never shuffle nodes ad hoc mid-incident.

## 65. Case Study B: Quorum Holds Yet Pool Waits Shatter SLO

Three-zone topology loses one AZ. Majority survives and elects a new primary.

```text
Normal:
  requests/s = 6000
  DB CPU ~45%
  client pool wait p99 = 5ms

After losing Zone A:
  surviving DB CPU ~95%
  retry amplification = 3x
  pool wait p99 = 3s
  business write timeout ratio = 17%
```

Hypothetical metrics. Consensus preserved safety, yet surviving capacity fell short and retries piled on load.

### Root Hypotheses

- Retries lacked tight budgets and jitter.
- Pool/worker concurrency overwhelmed remaining DB capacity.
- Hot shard leaders landed in Zones B/C.
- Cold caches amplified fallback reads.

### Fixes

Bound retries, prioritize critical traffic, provision N−1 headroom, rebalance hot shards/partition keys, and isolate background jobs—then **re-run the exact same fault model and offered load** to verify.

### Never Fix by Blindly Dropping Durability

Switching majority writes to single-replica ACKs to flatten p99 alters the RPO/consistency contract; never report that as “passing availability” when correctness was quietly sacrificed.

## 66. Case Study C: Surviving App AZ Still Misroutes Traffic

```text
Zone A isolated from DB B/C
App A still responds to /healthz
Ingress routes 33% users to App A
App A DB queries hang 30s
Apps B/C are healthy
```

### Failure Mode

The database retains majority in B/C; bad client routing and shallow health probes cause the HTTP timeouts.

### Verifiable Actions

1. Separate readiness/blackbox probes from process liveness.
2. Drain App A cleanly from target groups without needlessly killing DB nodes.
3. Monitor error budgets and retry QPS.
4. Require minimum dependency health before App A's readiness reopens upon rejoin.
5. Audit route shifts and ensure surviving B/C pods aren't overloaded.

### Takeaway

Drills testing only DB failovers **miss client-path breakages completely**. End-to-end business SLIs expose them.

## 67. Case Study D: Cached Allow After Permission Revocation

Suppose auth data holds quorum in Zones B/C while Zone A's cache still holds:

```text
user U role = ADMIN (stale)
source role = VIEWER (new)
```

When Zone A partitions, App A may honor cached `ADMIN` if stale reads are allowed. That causes a **security correctness failure** when revocation contracts demand immediate denial or short bounds.

### Design Decisions

- Policy epoch/version tokens inside auth caches.
- Strict TTLs and invalidation guarantees.
- Fail-closed defaults for privileged operations.
- Authoritative reads on permission-revocation paths.
- Never apply stale-while-revalidate blindly to security allowances.

### Test

Revoke a user's privileges at the source, partition the cache/app tier, attempt an admin action with a synthetic principal, and assert the request is **denied per contract**.

### Lesson

“Reads stay available” is not a win if reads authorize forbidden actions.

## 68. Case Study E: Standby Region Lacks Decryption Keys

```text
Region R1 primary down
Region R2 contains replicated backup archive
KMS decrypt grant exists only in R1
Restore worker in R2 cannot decrypt
```

### Impact

Backups sit cleanly in R2 yet remain **unusable**; RTO fails.

### Prevention

- Track key references and grants in DR inventories.
- Run restore drills using recovery-region identities, not primary credentials.
- Audit least privilege alongside cross-region key rotation.
- Maintain audited break-glass recovery procedures.
- Verify encryption metadata and checksums.

### Note

Never fix key gaps by exposing public storage or disabling encryption. Design security and recoverability together.

## 69. Case Study F: Search Backlog Outlasts Database Recovery

```text
T0: Zone A lost; MongoDB primary moves.
T+03m: Orders API restored.
T+05m: CDC connector recovered, backlog 200k events.
T+10m: Search sink throttles; lag still grows.
T+25m: Search eventually catches up.
```

With a 2-minute search freshness SLO, **the outage lasted until T+25m**, not T+03m. Declaring success at T+03m missed 22 minutes of user impact.

### Mitigations

- Bounded sink concurrency and backpressure.
- Pre-verified recovery capacity for catch-up bursts.
- Priority lanes for fresh/critical projections if model allows.
- Snapshot rebuilds rather than skipping offsets if source logs expired.
- Reconciliation comparing source vs. search-visible revisions.

### Never Rely Solely on Broker Lag

Broker offset lag can hit zero while search index refreshes lag behind. Measure end-to-end from **source commit to query-visible state**.

## 70. Case Study G: Old Primary Rejoins

```text
T0: Zone A leader has epoch 10.
T1: Zone A partitioned; B/C elect epoch 11.
T2: B/C accept new writes.
T3: Zone A reconnects.
T4: Old async task from epoch 10 attempts stale write.
```

### Expected Behavior

- Database protocol fences old leaders cleanly.
- External sinks and app state **reject stale epoch-10 writes** when epoch fencing applies.
- Idempotency ledgers prevent duplicates.
- Rejoin preserves every majority-acknowledged mutation from B/C.

### When External Effects Cannot Be Fenced Natively

Combine provider idempotency, durable workflows, reconciliation, and stale-worker shutdown hooks. **An expired lease never terminates a running worker on its own.**

## 71. Phase-by-Phase Drill Orchestration Runbook

### Phase A — Preparation

1. Document hypotheses, expected SLIs, and data invariants.
2. Verify topology, voters, replicas, shards, and fault-domain placement.
3. Confirm pre-fault cluster health, lag, and headroom.
4. Confirm approved scope, owners, window, and abort criteria.
5. Prepare synthetic generators and event ledgers.
6. Confirm monitoring, alerting, and kill switches sit outside the fault domain.
7. Review rollback, failback, and restore runbooks.

### Phase B — Fault Injection

1. Start controlled synthetic/load traffic.
2. Record `t0` and fault-injector config audit logs.
3. Inject approved auto-expiring failure mode.
4. Watch latency, errors, retries, quorum/elections, and traffic routes.
5. Abort immediately if any stop condition triggers.

### Phase C — Continuity Under Fault

1. Verify API reads and writes adhere to consistency contracts.
2. Verify source-of-truth state for canary records.
3. Check for duplicate effects and pending/unknown outcomes.
4. Track fallback load, cache/queue saturation, and CDC retention.
5. Monitor routing, minority behavior, and alerts.

### Phase D — Recovery

1. Clear fault via approved mechanism.
2. Verify topology, elections, and stale-owner fencing.
3. Throttle repair/rebalancing to prevent secondary overload.
4. Measure replication, CDC, index, and cache catch-up.
5. Reconcile ACKed writes, revisions, and business invariants.

### Phase E — Wrap-Up

1. Compute observed RTO, RPO, and error-budget impact.
2. Score pass/fail/inconclusive per workflow.
3. Archive evidence: charts, logs, audits, request histories.
4. Assign owners and due dates for fixes.
5. Schedule regression tests and follow-up game days.

## 72. Common Misconceptions

| Misconception | Reality |
|---|---|
| “Three replicas always survive one AZ loss” | Depends on placement, quorum, and voting layout |
| “Killing one node tests a full AZ loss” | AZs also hold apps, caches, routes, brokers, and shared deps |
| “Intact majority guarantees traffic flows” | Routing, N−1 capacity, and latency can still fail |
| “New DB primary means incident over” | Apps, CDC, caches, and repairs may still lag |
| “Health endpoint 200 proves writes work” | Liveness/readiness ≠ business SLOs |
| “Timeouts prove writes aborted” | Commit may have succeeded before the ACK dropped |
| “Retries always boost availability” | Can trigger duplicate effects and retry storms |
| “Lease expiry stops old workers” | Sinks must enforce fencing tokens |
| “Just flip DNS on zone outage” | DNS caching, pools, and persistent sockets lag |
| “Daily backups yield RPO=0” | Backup cadence never protects subsequent ACKed writes |
| “RTO equals primary election time” | Must include client recovery and full business paths |
| “Quorum writes guarantee linearizable reads” | Requires full protocol alignment, read concerns, and topology |
| “Stale reads are always wrong” | Valid when governed by explicit freshness budgets |
| “Stale reads are always fine” | Unacceptable for auth revocations, payments, or strict inventory |
| “Redis back up means load is over” | Cache rewarming can hammer the DB |
| “Kafka lag=0 means search is fresh” | Connectors, sink refreshes, and consistency still add delay |
| “Missing exporter means lag=0” | Build explicit no-data alerts |
| “Cross-region backups guarantee restore” | Need keys, IAM roles, manifests, capacity, and drills |
| “Active-active never conflicts” | Protocol and domain rules determine conflict safety |
| “Failing over to R2 proves R1 died” | Could be a partition; enforce fencing |
| “All drills must hit production” | Labs, staging, tabletops, and scoped tests deliver huge value |
| “Wider production blasts give better accuracy” | Excessive blast radius needlessly harms users |
| “Zero HTTP 5xx means pass” | Data loss, stale reads, and duplicates can still happen silently |
| “Clearing the fault finishes recovery” | Repairs, rebalancing, CDC, and reconciliation remain |
| “Passing once means forever resilient” | Topologies, traffic, versions, and dependencies evolve constantly |

## 73. Thirty Practice Exercises

### Exercise 1 — Fault-Domain Mapping

List all fault domains in a system with 3 AZs, 2 regions, one shared DNS resolver, and a single Redis primary in Zone A. Which components can fail together despite spanning three AZs?

### Exercise 2 — Quorum Math

A replica set places 5 voters as A=3, B=1, C=1. Compute quorum and check single-zone losses. Propose a placement surviving *any* single-zone loss, and explain limits if two zones fail.

### Exercise 3 — Surviving on One Zone

A 3-voter cluster (A/B/C, quorum 2) loses Zones A and B simultaneously. Can it commit majority writes? If the business must keep writing, what architectural choices exist and what are their tradeoffs?

### Exercise 4 — N−1 Capacity

Three zones handle 9,000 requests/s total, while each zone sustains only 4,000 requests/s within p99 SLO. On losing one zone, can the two survivors cope? Compute per-zone load assuming balanced routing.

### Exercise 5 — Hot Shards

One shard handles 80% of QPS with its primary in Zone A. Zone A drops and B/C take over. Why can cluster-wide average CPU look fine while that tenant times out?

### Exercise 6 — Node vs. AZ Game Day

A team killed DB process `n1` and passed. List at least six differences during a real AZ outage and propose a stronger hypothesis.

### Exercise 7 — Operation-Scoped SLOs

During a fault, `GET /products` serves 30s-stale data, `POST /orders` returns 503, and `GET /orders` returns stale order status. Given a contract permitting 60s catalog staleness yet requiring 5s order freshness, which endpoints pass?

### Exercise 8 — RTO and RPO

A fault starts at 10:00, writes resume at 10:03, source replicas catch up at 10:12, and search catches up at 10:25. Distinguish RTOs for different goals and identify telemetry needed to evaluate RPO.

### Exercise 9 — Unknown Outcomes

A client calls `CreateOrder`, the server commits, and the response drops as Zone A isolates. The client retries with a new order ID. Trace the resulting duplicate history and design an idempotency protocol.

### Exercise 10 — Retry Storms

With 1,000 logical requests/s and up to 4 retry attempts each, compute worst-case attempt rates and design backoff, jitter, and rate limiting to protect survivors.

### Exercise 11 — Readiness vs. Liveness

Zone A apps still return `/healthz=200` while unable to reach DB quorum, keeping ingress traffic flowing. Design readiness/blackbox probes removing A from critical writes without triggering restart storms.

### Exercise 12 — DNS Caching

The DB elects a leader in 8 seconds yet some Java clients time out for 2 minutes. List DNS, driver topology, pool, and server-selection hypotheses to test.

### Exercise 13 — Asymmetric Networks

Client A reaches `n2` while replies drop back to A; `n2` commits the write. Why does one-way network failure create ambiguous outcomes, and what should you test?

### Exercise 14 — Leader Fencing

Worker A holds epoch 7, freezes, and B claims epoch 8 and writes. Worker A wakes and writes again. Specify where to validate fencing tokens and what happens if sinks don't enforce them.

### Exercise 15 — MongoDB Elections

Place 3 MongoDB voting members across 3 AZs with the primary in A. When A drops, trace every step required before clients confirm new writes, and explain why write concern must be verified.

### Exercise 16 — Cassandra Consistency

A datacenter runs RF=3 across 3 AZs. Compare `ONE` vs. `LOCAL_QUORUM` availability when one AZ drops, and explain why ACK count alone doesn't prove correctness.

### Exercise 17 — Redis Cluster

One shard primary sits in A with a replica in B; another shard has only its serving copy in A by misconfiguration. How does losing A impact hash slots? Is `cluster ping OK` enough?

### Exercise 18 — Managed DynamoDB

You can inject client-to-endpoint timeouts against DynamoDB without touching cloud AZs. State which resilience claims are valid vs. invalid from that drill.

### Exercise 19 — Elasticsearch Visibility

The indexing API ACKs writes while search queries return 15s-stale state. Separate availability, indexing durability, and search freshness, and design an end-to-end canary.

### Exercise 20 — CDC Retention

A connector halts for 40 minutes against 60-minute log retention and an estimated 30-minute drain. What risk arises? What does the drain formula imply if processing rate falls below arrival rate?

### Exercise 21 — Cache Stampedes

A Redis AZ dies, cache hits fall 90%, and MongoDB fallback QPS jumps 6×. Design bounded fallbacks, single-flight, and jitter, and identify data that must never serve stale.

### Exercise 22 — Region Promotions

R1 loses connectivity to R2 while R1 keeps serving local traffic. What happens if R2 is promoted without fencing R1? List failback prerequisites.

### Exercise 23 — Encryption Keys in DR Regions

Backup objects in R2 remain intact, yet R1's KMS key is unreachable. Describe potential RTO/RPO impact and design a preflight restore drill.

### Exercise 24 — Observability Outages

Your monitoring stack sits in Zone A, which you plan to isolate. Which metrics go blind? Design independent blackbox probes and abort rules.

### Exercise 25 — Request History

A write returned ACK at 10:00:05, yet disappeared from the authoritative source after failover. Write the technical conclusion and list additional checks needed before closing the incident.

### Exercise 26 — Data Invariants

Two partitioned clients reserve the exact same seat and both see HTTP 200 success. Why is HTTP 200 availability the wrong metric here? Design an appropriate invariant checker.

### Exercise 27 — Recovery Load

Zone A returns, and replica catch-up plus cache rewarming push p99 higher than during the outage. Propose phase-by-phase measurements and background rate limits.

### Exercise 28 — Blast Radius

After passing a single-node test, a team plans to isolate an entire production region immediately. Draft a staged escalation plan from tabletop/lab/staging to narrow approved production tests with abort criteria.

### Exercise 29 — Game-Day Reporting

Writes recover in 90s (target 60s), zero ACKed writes are lost, and CDC catches up in 22m (target 15m). Score each dimension pass/fail and propose three concrete follow-ups.

### Exercise 30 — End-to-End Design

Design a full drill for:

```text
Java API (3 AZ)
   -> Redis cache
   -> MongoDB replica set
   -> CDC / Kafka
   -> Elasticsearch projection
   -> Recovery object storage in another region
```

Minimum elements:

- Fault hypotheses covering leader-AZ loss, minority partitions, and regional DR.
- Tenant-scoped synthetic probes, idempotency keys, and history recording.
- Quorum placement, N−1 capacity, client routing/readiness.
- RTO, RPO, freshness, and consistency acceptance criteria.
- Retry, CDC, and cache protections.
- Backup, KMS, and restore access verification.
- Fault scope, auditing, kill switches, and abort criteria.
- Pass/fail report and regression testing plan.

## 74. Pre-, During-, and Post-Drill Checklist

### 74.1. Before Injecting Faults

1. Is the **fault domain precisely scoped** (process, node, AZ, region, network segment, or shared dependency)?
2. Does a dependency map cover apps, ingress, NoSQL, caches, CDC, DNS, KMS, and backups?
3. Is actual replica, voter, and shard **placement verified**?
4. When any single domain drops, what majority or read/write quorum survives?
5. Even with quorum intact, does **N−1 capacity** handle peak traffic?
6. Which business contracts remain strict vs. permitted to degrade?
7. Do SLIs/SLOs cover reads, writes, freshness, and correctness—not just pings?
8. Are RTO and RPO anchored to concrete **timestamps and data boundaries**?
9. Are synthetic fixtures, idempotency keys, and tenant isolation in place?
10. Does an authoritative source exist for post-drill reconciliation?
11. Are unknown-outcome writes and retry loops instrumented?
12. Are backups, encryption keys, and restore paths verified?
13. Are owners, approvals, scope, duration, abort criteria, and rollbacks documented?
14. Do fault injectors and kill switches sit **outside the tested fault domain** with auto-expiry TTLs?
15. Do monitoring and alerting survive zone or region loss?
16. Are baselines captured for latency, retries, source revisions, replica/CDC lag, and capacity?
17. Are concurrent deploys/migrations frozen to preserve clean attribution?

### 74.2. While Fault Is Active

18. Did the fault hit the **exact intended resources, zone, and direction**?
19. Are business operations measured at logical request boundaries?
20. Are minority clients denied strong writes per contract?
21. Do permitted stale reads remain within freshness bounds?
22. Do HTTP 200 responses reflect valid business state and tenant scope?
23. Are duplicate orders/payments or inventory invariant breaches prevented?
24. Are unknown write outcomes logged and handled safely?
25. Do retry amplification and pool waits stay within budget?
26. Do surviving zones hold sufficient CPU, memory, disk, network, and write capacity?
27. Do load balancers/DNS avoid routing to unready apps?
28. Do quorum elections and stale-leader fencing execute cleanly?
29. Do cache fallbacks avoid triggering DB stampedes?
30. Do CDC connectors, brokers, and consumers preserve durable progress and replay safety?
31. Does source log retention outlast growing backlogs?
32. Does independent monitoring report user impact and no-data accurately?
33. Are abort criteria actively watched and ready to trigger?

### 74.3. After Recovery

34. Once healed, did any stale worker or old leader issue stale writes?
35. Have quorum, topology, and replica redundancy returned to target?
36. Are all ACKed writes intact with zero missing entries/events?
37. Did every idempotency key yield **at most one logical business effect**?
38. Are read-your-writes, monotonic revisions, and invariants verified?
39. Have CDC and backlogs caught up to source positions and visible read models?
40. Have search and derived views returned within freshness bounds?
41. Did cache rewarming, repair, or compaction spike p99?
42. Are backups, keys, and restore permissions still intact?
43. Did any restore or rejoin resurrect deleted records or revoked grants?
44. Were MTTD, time-to-degraded-service, time-to-full-recovery, and observed RPO calculated?
45. Is **PASS / FAIL / INCONCLUSIVE** scored explicitly per requirement?
46. Are evidence and fault-injector audit logs archived free of PII/secrets?
47. Have runbooks, alerts, driver settings, and deploy policies been updated?
48. Do open findings have owners, due dates, and scheduled regression drills?

## 75. Practical Way to Start: Begin with a Small Hypothesis

Without a massive test lab, start with a **tabletop + three-node cluster + synthetic client**:

1. Diagram three failure domains and verify quorum on paper.
2. Build a synthetic create/read/update workload using idempotency keys.
3. Test killing a single DB process.
4. Test isolating one node via approved network tooling.
5. Record client latencies, errors, positions, and source revisions.
6. Verify data and idempotent retries after reconnection.
7. Expand to full-AZ isolation and shared dependencies in staging.

### Change One Variable at a Time

Changing multiple variables obscures root causes. Sequence runs cleanly:

```text
Run A: primary node unavailable
Run B: full AZ unavailable
Run C: AZ network isolation (processes alive)
Run D: full AZ + normal peak load
Run E: full AZ during rolling deployment
```

Record topology, data size, traffic, versions, and fault settings on every run to compare responsibly.

### Quality Over Experiment Count

One drill backed by request histories, source reconciliation, root-cause proof, and fixes beats twenty “kill container—ping still works” tests that ignore business correctness.

## 76. Summary

**Full fault-domain** drills test **end-to-end systems and business contracts**, not merely replica counts. A NoSQL cluster can preserve quorum while failing users due to client routing, N−1 capacity, caches, auth, DNS, KMS, CDC, or flawed operator actions.

Core principles:

1. **Analyze real fault domains.** Nodes, AZs, regions, control planes, and shared dependencies carry different blast radii.
2. **Evaluate quorum by placement and operation**, not total replica count.
3. **Measure end-to-end availability against business contracts.** HTTP 200 and pings do not prove correctness.
4. **RTO, RPO, consistency, and freshness are distinct.** Each demands separate metrics and proof.
5. **Zone survival requires surviving capacity too.** Intact majority with saturated survivors still breaks SLOs.
6. **Build idempotency, fencing, and retry budgets before failover.** Timeouts leave unknown outcomes; old workers return.
7. **Network partitions are not clean crashes.** Both sides keep running yet cannot independently certify global invariants.
8. **Monitor the full data pipeline.** CDC, caches, search projections, backups, and restores progress independently.
9. **Keep game days safe and reversible.** Hypotheses, approvals, bounded blast radii, independent monitoring, and abort criteria are non-negotiable.
10. **Recovery finishes only when data is verified.** Node rejoin is insufficient; verify ACKed writes, duplicate effects, read-model freshness, and recovery readiness.

The defining question for any continuity drill:

> **“If an entire AZ fails or gets network-isolated under live traffic, which exact operations keep returning right results, which operations must reject or move to pending, and what proof will show post-recovery that zero committed data was lost or duplicated?”**

Only when you can answer that question with **a verified quorum/topology model, business SLIs, client request histories, fault-injection proof, reconciliation, and tested recovery runbooks** can a NoSQL system credibly claim **service continuity** across a real fault-domain outage.
