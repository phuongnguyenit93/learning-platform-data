# Finalizing Architecture Decisions, Diagrams, and Runbooks With Experimental Results

A Java team building a multi-tenant reservation platform evaluated a document database, a key-value store, and a wide-column database. They had a point-read benchmark table, an order persistence demo, and a three-box diagram: API, database, and cache. Their production-readiness review opened with a deceptively simple question: **"Which store do we pick, and who owns fixing the cluster if it breaks at midnight?"**

The team uncovered three gaps:

1. The benchmark measured only point reads by ID, whereas the most critical API **claims a single unique room slot under concurrent bookings**; there were no lost-ACK, failover, or transaction-scope tests.
2. The diagram showed components wired together, without marking the **authoritative store, partition keys, transaction boundaries, outbox, cache, data regions, backups, or recovery paths**.
3. "Backups enabled" and "managed service" appeared in the decision doc, yet nobody had tested a restore, verified RPO/RTO, defined alerts, assigned on-call ownership, set index-build abort triggers, or written post-incident reconciliation queries.

This integrated practice lesson in the **NoSQL Database** module guides turning **traceable experimental evidence** into three consistent engineering deliverables:

- **Architecture Decision Record (ADR):** selects a viable option while stating supporting evidence, trade-offs, risks, deployment preconditions, and revisit triggers.
- **Architecture and Operational Diagrams:** depict how the system actually behaves, where write authority lives, read/write paths, invariants, backups, CDC, and failure boundaries.
- **Operational Runbooks:** enable on-call responders to recognize symptoms, execute safe steps, verify outcomes, and recover without guessing from a high-level diagram.

> **Rule:** Every major choice must trace cleanly: **requirement → experiment → measurements and confidence scope → conclusion → diagram component → corresponding runbook**. Without evidence, mark `UNKNOWN` or add a test—never turn an assumption into a claimed proof.

## 1. Three Documents as Three Views of One Decision

| Deliverable | Question it answers | Nature |
|---|---|---|
| Decision record | Why pick this option over alternatives? | Rationale, evidence, trade-offs |
| Diagrams | How do data and write authority flow across components? | Structure and behavioral flows |
| Runbooks | What do operators do during normal ops, changes, or outages? | Executable steps and stop criteria |

### 1.1. A Decision Record Is Not a Product Brochure

A strong ADR presents both strengths and constraints: for instance, Candidate A wins on list-by-tenant queries using compound indexes, whereas Candidate B requires an external projection for tenant listings; Candidate C cuts base infra spend but adds operational repair/recovery overhead.

### 1.2. Diagrams Are Not Decorative Boxes

If the ADR states reservations rely on conditional writes to prevent double-booking, the diagram must pinpoint **where the atomic condition runs** and where command receipts live. If runbooks describe failover, diagrams must depict replicas, quorums, and regions.

### 1.3. Runbooks Are Not Context-Free Command Lists

"Restart the node if slow" is dangerous if that node holds the last unreplicated writes. A runbook needs preconditions, blast radius, vendor/version-verified commands, post-action verification, and escalation paths.

### 1.4. Experimental Results Connect Everything

Stress tests, recovery drills, index benchmarks, and tenant isolation suites determine **which architecture gets approved** and **which operational guardrails must accompany it**.

## 2. Defining "Done" Through Deliverable Criteria

A documentation set is complete only when:

1. Every major requirement has an ID, severity/priority, and verification method.
2. Every experiment records exact configuration, dataset, software versions, duration, and traceable raw/summary outputs.
3. The ADR distinguishes **PASS, FAIL, CONDITIONAL, and UNKNOWN**.
4. Diagrams align accurately with the selected backend, deployment topology, and invariants.
5. Runbooks exist for steady-state operations, schema/capacity changes, incidents, and restores.
6. Explicit owners sign off on security, legal, and DR hard gates.
7. Conditions triggering rollback, roll-forward, deploy halts, or re-evaluation are explicit.
8. Artifacts are versioned alongside the application and reviewed whenever workloads, editions, licenses, or services change.

### 2.1. Do Not Confuse "Completed Documentation" With "Production-QA'd System"

This lesson teaches the methodology; numbers inside the examples are **simulated for decision practice**, not real vendor benchmarks or service commitments.

### 2.2. A Single `UNKNOWN` Can Block Production

If restore duration was never measured while RTO is a hard requirement, you cannot mark RTO met merely because the cloud provider advertises automated backups.

### 2.3. Ongoing Review Is Part of Being Done

When SLOs, data residency, retention, schemas, or pricing shift, update the ADR, diagrams, and runbooks together—never keep stale drawings and operate from tribal memory.

## 3. Capstone Scenario: Multi-Tenant Room Booking Service

To unify the exercises, suppose the team must select a NoSQL backend for a Java 17 / Spring Boot service:

~~~yaml
system: booking-api
environment: performance-staging
tenants:
  small: 2000
  large: 4
data:
  orders: 50000000
  averageOrderDocumentBytes: 2048
  growthPerYear: "40% (assumption)"
  retentionMonths: 24
traffic:
  peakPointReadsPerSecond: 8000
  peakListQueriesPerSecond: 1000
  peakMutationsPerSecond: 2000
  distribution: "hot-tenants + long-tail"
criticalInvariant:
  - "One active booking per room/time slot"
  - "No duplicate committed effect per business command"
  - "No acknowledged write loss in the agreed failure model"
targets:
  getByIdP99Ms: 120
  confirmBookingP99Ms: 250
  listBookingsP99Ms: 400
  unexpectedErrorRate: "at most 0.2%"
  rpoMinutes: 5
  rtoMinutes: 45
  residency: "approved region only"
~~~

**All numbers, limits, candidates, and test outcomes in this lesson are pedagogical assumptions**, not official configurations or benchmarks of any NoSQL product.

### 3.1. Primary Use Cases

`GetBooking(tenantId, bookingId)`, `ListRecentBookings(tenantId, timeRange)`, `ReserveSlot(tenantId, roomId, timeSlot, commandId)`, `CancelReservation`, `PublishBookingEvent`, `RestoreFromBackup`.

### 3.2. Supporting Components

Authn/authz service, outbox publisher, message broker, search/reporting projections, TTL cache, backups, and observability. Clearly separate authoritative components from eventual ones.

### 3.3. Hard Gates

Zero double-booking, tenant isolation, valid licensing/usage terms, approved residency, drill-verified RPO/RTO, and required operational support.

### 3.4. Out of Scope

Specific payment providers and email gateways are excluded here; external side effects require dedicated idempotency keys and provider receipts rather than assuming database transactions cover them.

## 4. From Prose Requirements to Requirement IDs

| ID | Requirement | Tier | Verification method |
|---|---|---|---|
| R01 | Zero duplicate room/slot bookings | Hard gate | Concurrent write test |
| R02 | Retrying same command avoids duplicate effects | Hard gate | Lost-ACK / idempotency test |
| R03 | Get booking p99 ≤ 120 ms at peak | SLO | Open-loop load benchmark |
| R04 | Confirm p99 ≤ 250 ms at peak | SLO | Conditional-write load |
| R05 | List bookings p99 ≤ 400 ms | SLO | Tenant/time-range query test |
| R06 | Unexpected errors ≤ 0.2% | SLO | End-to-end load run |
| R07 | RPO ≤ 5 minutes, RTO ≤ 45 minutes | Hard gate | Restore/failover drill |
| R08 | Zero cross-tenant data access | Hard gate | Authz / partition isolation tests |
| R09 | Runs strictly in approved region | Hard gate | Residency review |
| R10 | Operable by current team capacity | Constraint | Runbook drills, staffing review |
| R11 | 36-month TCO within budget | Constraint | Usage-based cost model |
| R12 | Viable data export and exit path | Risk gate | Export/import POC |

### 4.1. Requirements Must Be Verifiable

"Fast," "stable," and "cheap" cannot produce pass/fail gates. `p99 < 120 ms at 8,000 reads/s` is concrete, yet still requires dataset details, consistency level, error policy, and observation window.

### 4.2. SLOs Differ From Hard Invariants

Missing p99 by a few milliseconds may justify tuning or a temporary waiver; double-booking or cross-tenant leakage can never be traded away for latency points.

### 4.3. Assign Owners and Review Dates

R07 needs an SRE/DR owner; R08 needs Security; R11 needs Finance/Engineering. Owners approve evidence rather than being CC'd passively.

### 4.4. Never Infer RPO/RTO From Feature Names

"Has replicas" or "has backups" does not tell you **maximum data loss** or **service recovery duration**. Measure recovery drills under concrete failure models.

## 5. Designing Traceable Evidence

~~~mermaid
flowchart LR
    R["Requirement R01"] --> T["Test T-CONC-01"]
    T --> A["Artifact: logs, versions, receipts"]
    A --> G["Gate: PASS/FAIL"]
    G --> D["ADR-001: decision"]
    D --> S["Diagram: write authority"]
    S --> O["Runbook: concurrency incident"]
~~~

### 5.1. Evidence IDs Are Not Just Live Dashboard URLs

Dashboards roll over and lose resolution over time. Save raw/summary histograms, data seeds, dataset versions, topology specs, time windows, git SHAs, and load-generator configs.

### 5.2. Evidence Must Carry Explicit Scope

`T-CONC-01 PASS` proves only what was tested—for instance, **single region, single primary authority, two API instances, 100 concurrent attempts, post-commit retries**. It does not certify multi-region active-active.

### 5.3. Keep Gaps Visible

An honest `UNKNOWN` paired with an owner, deadline, and next action beats a table full of unbacked checkmarks.

### 5.4. Cross-Reference the Same IDs Across Deliverables

The ADR cites `R01/T-CONC-01`; the diagram annotates `AUTHORITY-RESERVE`; runbook `RB-WRITE-CONFLICT` points back to the exact same invariant and metrics.

## 6. Selecting Candidates by Business Capability

Our capstone compares three **hypothetical architectural candidates**:

| Code | Description | Expected booking-protection mechanism |
|---|---|---|
| A | Managed document NoSQL + transactional aggregate | Conditional claim / transaction within supported scope |
| B | Managed key-value NoSQL + conditional items | Unique slot keys and transactional writes where supported |
| C | Self-managed wide-column NoSQL + LWT / authority service | CAS per slot plus outbox/recovery protocol |

### 6.1. Candidate Names Must Include Architecture Details

Writing "MongoDB" or "DynamoDB" on a slide says too little. Specify key layout, consistency/write concerns, region, indexes, backups, managed tiers, and transaction boundaries.

### 6.2. Do Not Force Candidate B Into Candidate A's Mold

Candidate B may require a materialized projection for tenant listings; A may use compound indexes and document aggregates; C may model query-specific tables. Compare **equivalent API semantics**, not identical query syntax.

### 6.3. Filter Disqualified Candidates Early

Any candidate lacking a supported mechanism to uphold `R01` in the target topology must be redesigned or eliminated before wasting load-test cycles.

### 6.4. Compare Under Equivalent Protection Guarantees

Never benchmark one candidate on eventual reads with uniqueness disabled against another running strong transactions, and declare the first candidate "faster."

## 7. Experiment Design Matrix

| Test ID | Scenario | Controlled variables | Metrics / outputs to record |
|---|---|---|---|
| T-GET-01 | Read by ID | Record size, hot/cold mix, consistency | p50/p95/p99, success/error |
| T-LIST-01 | Tenant/time-range list | Skew, page size, indexes | p99, scanned/returned ratio, cost |
| T-CONC-01 | 100 writers race on 1 slot | 1 available slot, distinct commandIds | Exactly 1 success, zero duplicates |
| T-IDEM-01 | Retry same commandId | Simulated lost ACK after commit | 1 effect, identical receipt returned |
| T-LOAD-01 | Mixed peak workload | Offered RPS, payload sizes, retries | p99, error rate, billing units |
| T-FAIL-01 | Primary/leader failover | Write concern, client pools | Unavailability duration, ACKed writes |
| T-DR-01 | Restore from backup | Snapshot age/size, procedure | Measured RPO and RTO |
| T-SEC-01 | Cross-tenant probes | Auth scopes, colliding keys | Zero leaks or cross-writes |
| T-OPS-01 | Index build/rebalance under load | Peak traffic, telemetry active | Tail degradation, recovery time |
| T-EXIT-01 | Sample export/import | Canonical records, events | Fidelity, time, engineering effort |

### 7.1. Standardize Workloads Before Running

8,000 point reads/s, 1,000 list queries/s, 2,000 mutations/s, 4 whale tenants plus 2,000 long-tail tenants, document sizes, and TTL/index ratios must match semantically across candidates.

### 7.2. Arrival Models

Open-loop load generators expose queueing delays when the DB slows down; closed-loop generators throttle themselves behind slow responses. Record scheduled, sent, succeeded, and failed requests to avoid coordinated omission.

### 7.3. Record Exact Versions

Engine edition/SKU/version, Java driver version, configurations, transaction flags, schemas/indexes, and data seeds. Results from older releases do not automatically carry forward.

### 7.4. Never Inject Destructive Faults in Production

Fault injection, node termination, and restore drills run inside authorized sandboxes or performance staging with backups and rate/resource limits.

## 8. Sample Evidence Record for One Experiment

~~~yaml
evidenceId: "E-T-CONC-01-A-20261114"
requirementIds: ["R01", "R02"]
candidate: "A"
environment: "isolated-performance-staging"
engineVersion: "<record actual version>"
driverVersion: "<record actual version>"
appCommit: "<git-sha>"
dataSeed: "seed-20261114"
test:
  concurrentDistinctCommands: 100
  slotsAvailable: 1
  duplicateDelivery: true
  lostAckAfterCommit: true
result:
  uniqueCommittedReservations: 1
  stockRemaining: 0
  duplicateBusinessEffects: 0
  outcome: "PASS (illustrative)"
artifacts:
  rawRequestHistory: "<path>"
  authoritativeSnapshot: "<path>"
  driverMetrics: "<path>"
review:
  owner: "<role>"
  verifiedAt: "<timestamp>"
  knownLimits: ["single region", "one authoritative slot"]
~~~

### 8.1. Measurements Must Be Reproducible

Saving only a `100% PASS` screenshot proves nothing; retain inputs, write receipts, entity versions, and fault parameters so peers can reproduce the test.

### 8.2. Values Above Are Illustrative

`PASS (illustrative)` must never be copied verbatim as real project sign-off. Replace placeholders with actual logs and measured results during execution.

### 8.3. Protect Privacy in Artifacts

Never store tokens, passwords, or raw PII/payment payloads inside test artifacts. Use synthetic IDs, redaction, and access controls.

## 9. Simulated Experimental Results Table

Assuming fair comparison across identical SLOs, datasets, and measurement rules:

| Measurement | Target | A | B | C |
|---|---:|---:|---:|---:|
| Get-by-ID p99 (ms) | ≤120 | 83 | 68 | 91 |
| Confirm p99 (ms) | ≤250 | 173 | 214 | 231 |
| Tenant list p99 (ms) | ≤400 | 248 | 510 | 365 |
| Unexpected error rate (%) | ≤0.2 | 0.08 | 0.14 | 0.17 |
| Double bookings in concurrency test | 0 | 0 | 0 | 0 |
| Duplicate effects after lost ACK | 0 | 0 | 0 | 0 |
| Observed restore RPO (minutes) | ≤5 | 2 | 2 | 4 |
| Observed restore RTO (minutes) | ≤45 | 31 | 38 | 52 |
| Cross-tenant leaks | 0 | 0 | 0 | 0 |

**Warning:** These numbers are **simulated instructional data**, not measurements executed in this session and not benchmarks or SLAs for any vendor.

### 9.1. Why Not Pick B for Having the Fastest Point Read?

B hit 68 ms on Get, yet **failed list-by-tenant p99 at 510 ms** under the tested layout. Adding a materialized read model or index might fix it, requiring re-tests for lag, correctness, and added cost before turning `FAIL` into `PASS`.

### 9.2. Why Is C Not Ready for Production?

C's restore RTO measured 52 minutes, violating the 45-minute hard gate. C needs a redesigned backup/restore path, smaller dataset footprint, or higher recovery throughput, followed by rerunning T-DR-01.

### 9.3. Does Candidate A Have Weaknesses?

Yes: slower point reads than B, commercial pricing/tier limits still pending verification, and potential transaction/index cost amplification. The ADR must document these trade-offs explicitly.

### 9.4. Never Average Away Failed Hard Gates

Do not use weighted scoring to let C's low price or fast point reads offset `R07 FAIL`. Score only candidates passing all hard gates.

### 9.5. Statistical Confidence

One run proves little. Report percentiles with sample counts, variance across repeated runs, failure windows, and environment details; these example numbers assume prior statistical validation.

## 10. Separating PASS, FAIL, CONDITIONAL, and UNKNOWN

| Status | Meaning | Required action |
|---|---|---|
| PASS | Met within documented test scope | Proceed if remaining gates pass |
| FAIL | Missed threshold or violated invariant | Disqualify, redesign, or retest |
| CONDITIONAL | Passes only under explicit config or control | Block deploy until precondition has evidence |
| UNKNOWN | Insufficient evidence collected | Execute required test or review |
| NOT_APPLICABLE | Excluded from approved scope | Record justification and owner |

### 10.1. Track Every Precondition of `CONDITIONAL`

If Candidate A passes R07 only with PITR enabled and the restore script tested, it cannot be approved on a tier lacking PITR.

### 10.2. `UNKNOWN` Never Defaults to `PASS`

If license compliance or backup region residency remains unverified, halt at that approval gate.

### 10.3. `CONDITIONAL` Items Reshape Architecture and Runbooks

If B passes list p99 only with a materialized view, diagrams and runbooks must incorporate the projection/CDC pipeline, lag alerts, reindexing, and rebuilds.

## 11. Interpreting Results Per Invariant

### 11.1. Zero Double-Booking

The oracle checks that active reservations per `(tenantId,roomId,timeSlot)` never exceed capacity, each committed `commandId` maps to a unique receipt, and no HTTP success response lacks a durable reservation.

### 11.2. Idempotency

Timeouts after DB commit trigger retries sharing the same key. Verify zero double stock decrements, zero duplicate outbox records, and zero duplicate payment charges.

### 11.3. Concurrency Semantics

When two **distinct `commandId`s** race for one remaining slot, only one commits. When two deliveries share the **same `commandId`**, both receive the same committed outcome.

### 11.4. Acknowledged Write Durability

When primary failover follows writes ACKed under a configured write concern/consistency policy, inspect survival guarantees within the stated failure model—"zero data loss" is never unconditional.

### 11.5. Recovery Verification

Measure RPO and RTO from the actual incident boundary and verified restored service, not backup job timestamps. Check TTLs, indexes, outbox offsets, and tenant authorization after restore.

## 12. Reading Performance Results Without Hiding Errors

### 12.1. Client-Visible Latency

Measure end-to-end from client request dispatch to response receipt—including queueing, pools, network, and retries—rather than DB server execution time alone.

### 12.2. Successful Throughput vs. Offered Load

Closed-loop drivers drop offered load when servers slow down. Report scheduled, sent, succeeded, and failed rates together.

### 12.3. Tail Latency Including Errors

Excluding timed-out requests from latency histograms creates flattering p99 charts amid terrible availability. Always inspect tail latency alongside error and deadline-exceeded rates.

### 12.4. Hot Tenants

Cluster-wide averages hide a throttled whale tenant; break metrics down by tenant tier, shard, and operation while controlling label cardinality.

### 12.5. Repeated Runs

Track medians, ranges, and variance of p99 across multiple runs. If a candidate meets the SLO only on its luckiest run, state that clearly in the ADR.

## 13. From Workload to a Total Cost Model

A backend hitting every SLO while blowing the 36-month budget still fails sustainability. Model 36-month TCO completely:

~~~text
TCO_36m =
    platform compute / request units
  + data + index + replica storage (per actual billing meter)
  + backup/PITR/restore drills
  + network/cross-zone/cross-region/egress
  + observability/KMS/support
  + staffing/on-call/upgrades
  + migration/dual run/exit reserve
~~~

### 13.1. Do Not Double-Count Replicas

Some managed offerings bake replication into the storage rate, while others charge per replica node and volume. Read the real billing meter.

### 13.2. Query Shapes Drive Billing

Listing across 32 buckets can burn far more read units than a point read, even for one HTTP call. Secondary indexes shrink read units while raising write amplification and index storage.

### 13.3. Self-Managed Is Never "Free Operations"

Compute, disks, cross-AZ bandwidth, compaction/repair overhead, 24/7 on-call rotation, backup drills, patching, and incident response all count toward real TCO.

### 13.4. Peak Headroom and DR Cost

Provisioning for peak plus `N−1` resilience, cross-region replication, and standby restore capacity frequently flips candidate rankings.

### 13.5. Placeholder Numbers Are Not Vendor Quotes

Cost models in a capstone become actionable only once grounded in contracted regional SKUs, unit prices, and effective dates—never extrapolate from illustrative tables.

## 14. Simulated TCO Comparison

Suppose the team models illustrative 36-month estimates under matching SLA, HA, and backup assumptions:

| Option | Base 36 months (simulated USD) | High growth (simulated USD) | DR / exit risk |
|---|---:|---:|---|
| A | 145,000 | 225,000 | Verify egress and vendor lock-in APIs |
| B | 128,000 | 245,000 | Unoptimized read-model / extra write units |
| C | 118,000 | 190,000 | Higher SRE hours; restore RTO unmet |

### 14.1. Tables Alone Are Not Procurement Sign-Off

These figures are simulated placeholders lacking signed SKU terms and support tiers, meant only to practice comparing hard-gate-passing candidates.

### 14.2. Cheapest Does Not Win When RTO Fails

C looks cheapest at baseline, yet its 52-minute restore fails the 45-minute RTO gate; fix and re-measure before reconsidering.

### 14.3. Candidate B Needs Projection Validation

Adding an event-driven read model to rescue B's list p99 introduces CDC lag, dual storage, eventual consistency, extra support, monitoring, and altered TCO.

### 14.4. Sensitivity Analysis

Perturb read traffic ×2, document size ×2, retention 24→36 months, multi-region expansion, and peak bursts ×3. Document whichever variables flip rankings.

## 15. Making a Conditional Decision

**Sample lab conclusion:** recommend **Candidate A** for Phase 1 architecture, **conditional upon** validating commercial license/service terms, backup residency, support SLAs, the 36-month budget, and passing production-like smoke/canary checks prior to cutover.

### 15.1. Why Candidate A?

Within our simulated numbers, A cleared every tested technical gate under the evaluated architecture, whereas B failed list latency and C failed restore RTO. That does not make A universally optimal or guaranteed cheapest.

### 15.2. Why Not B Immediately?

B remains the primary fallback if an index/read-model redesign hits list SLOs at acceptable lag and cost—requiring new experiments rather than optimistic assumptions.

### 15.3. Why Not C Immediately?

C offers attractive TCO potential, provided the team resolves restore duration, builds operational maturity for compaction/repair, and passes T-DR-01.

### 15.4. Moving From Conditional to Approved

Status stays `PROPOSED/CONDITIONAL` until Legal, Security, and Operations sign off on every remaining gate. Never mark `APPROVED` without accountable owners.

## 16. ADR Template Linking Evidence and Decision

~~~markdown
# ADR-001: Booking authoritative NoSQL

Status: PROPOSED (pending legal, DR and production-like verification)
Date: YYYY-MM-DD
Owners: Backend, SRE, Security, Finance

## Context
- Workload, tenants, size, peak and critical operations
- RPO/RTO, residency, audit and support requirements

## Requirements
- R01, R02, ... R12 with gates

## Candidates
- A: managed document, specified SKU/version/region
- B: managed key-value, specified mode/region
- C: self-managed wide-column, specified release/replication

## Evidence
| Requirement | Test ID | A | B | C | Artifact |
|---|---|---|---|---|---|
| R01 | T-CONC-01 | PASS | PASS | PASS | ... |
| R05 | T-LIST-01 | PASS | FAIL | PASS | ... |
| R07 | T-DR-01   | PASS | PASS | FAIL | ... |

## Decision
- Choose A for phase 1, conditional on named approvals.

## Consequences
- Use guarded reservation write path and durable receipts.
- Use outbox for downstream effects.
- Define backup/restore and tenant security controls.

## Rejected alternatives
- B: list query p99 failed under current design.
- C: measured restore RTO failed.

## Open risks, owner and date
- License/SKU validation; SRE restore drill; cost model.

## Revisit triggers
- Traffic growth, changed residency, API patterns,
  provider terms, repeated SLO violations, DR miss.
~~~

### 16.1. Record "Why," Not Merely "What Was Picked"

When future engineers ask why B was passed over, they should see `T-LIST-01` measurements and scope rather than vague folklore like "B was slow."

### 16.2. Change Conclusions Only With Fresh Evidence

If a later redesign lets B achieve 200 ms list p99 and compliant RPO, publish a new ADR or revision citing `T-LIST-02` and `T-DR-02`—never silently overwrite history.

### 16.3. Highlight Hard-to-Reverse Decisions

Shard/partition keys, data models, API consistency contracts, and outbox schemas make migrations expensive. Document reversal cost and exit strategies.

## 17. Which Diagram Layers Are Required?

Avoid cramming everything onto one giant poster. Maintain a crisp diagram set:

| Diagram ID | Primary focus | Audience |
|---|---|---|
| D01 | Context: clients, API, external providers, tenant trust | Product, Security |
| D02 | Containers/services: API, DB, cache, outbox, broker | Backend, SRE |
| D03 | Deployment topology: region/AZs, replicas, backups | SRE, DR |
| D04 | Critical write sequence: reserve + retry | Developers, QA |
| D05 | Read and projection flows | Backend, Analytics |
| D06 | Incident, restore, and failover flows | On-call, DR |
| D07 | Data/key model: PKs, indexes, TTLs, authority | DB owners |

### 17.1. Tag Every Diagram With Scope and Version

Undated diagrams lacking environment, engine version, region, or owner mislead teams right after migrations.

### 17.2. Draw Trust Boundaries Explicitly

Show which component verifies identity/authz, where trusted tenant context originates, where authoritative writes commit, and which stores are non-authoritative caches/projections.

### 17.3. Signs a Diagram Is Incomplete

If you cannot tell where idempotency receipts, outbox records, or authoritative slot locks live, you cannot derive sound runbooks for duplicates or lost events.

## 18. Context and Trust-Boundary Diagram

~~~mermaid
flowchart LR
    USER["Web / Mobile users"] --> GW["API Gateway"]
    GW --> AUTH["Identity and authorization"]
    GW --> API["Booking API (Java)"]
    AUTH --> API
    API --> DB["Authoritative NoSQL"]
    API --> CACHE["Non-authoritative cache"]
    API --> PAY["Payment provider (external)"]
    DB --> OUT["Outbox / CDC"]
    OUT --> BROKER["Event broker"]
    BROKER --> READ["Search / reporting projection"]
    OBS["Metrics, logs, traces"] --- API
    OBS --- DB
~~~

### 18.1. Never Trust Tenant Claims From Request Bodies

Auth middleware validates the principal; Booking API resolves authorized memberships and injects `trustedTenantId` into every query and conditional write. DB partitioning does not replace authorization.

### 18.2. Caches Are Never Source of Truth

A cache miss or eviction never means a booking vanished. During DB degradation, never promote the cache into write authority for slot reservations.

### 18.3. External Payments Sit Outside the DB Transaction

Payment calls require provider idempotency keys, stored receipts, and reconciliation. Never draw a single `transaction` box around both DB commits and remote HTTP charges.

### 18.4. Observability Carries Sensitive Metadata

Logs and traces capture IDs and metadata; enforce field redaction, strict IAM, and retention bounds.

## 19. Deployment and Failure-Domain Diagram

~~~mermaid
flowchart TB
    subgraph REGION["Approved production region"]
      subgraph ZA["Zone A"]
        A1["Booking API A"]
        D1["DB replica / shard A"]
      end
      subgraph ZB["Zone B"]
        A2["Booking API B"]
        D2["DB replica / shard B"]
      end
      subgraph ZC["Zone C"]
        D3["DB replica / shard C"]
        W["Outbox worker"]
      end
      RT["Managed routing / control plane"] --- D1
      RT --- D2
      RT --- D3
      A1 --> RT
      A2 --> RT
      W --> RT
    end
    BK["Encrypted backup store in permitted location"] <-->|"Backup / tested restore"| REGION
    MON["Alerts / on-call system"] --- REGION
~~~

**This diagram is a conceptual capstone model**; it does not assert that a given managed provider exposes direct per-replica placement controls or control-plane wiring exactly as drawn.

### 19.1. Label Failure Domains Precisely

Multi-AZ deployment survives single-zone faults, not full regional outages. Regional disaster recovery requires separate cross-region design, residency review, and testing.

### 19.2. Document Authority and Commit Policies

Deployment diagrams should state write concern, quorum, and failover fencing rules; drawing three replica boxes does not specify how many ACKs define a durable commit.

### 19.3. Backup Protections

Encrypt backups under separated IAM permissions where feasible, enforce approved retention and location, and never call backups sitting inside the same AZ a DR strategy.

### 19.4. Shared Responsibility on Managed Services

Link provider SLAs and operational playbooks for managed tasks while keeping client retries, alerts, restore verification, and reconciliation owned by application SREs.

## 20. Conditional Write Sequence Diagram

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Booking API
    participant D as Authoritative NoSQL
    participant W as Outbox worker
    C->>A: Reserve(slot, commandId=K)
    A->>A: Validate and authorize tenant
    A->>D: Atomic slot claim + receipt + outbox
    alt One valid claim committed
      D-->>A: reservationId R, version v+1
      A-->>C: Confirm reservation R
      W->>D: Read outbox E
      W->>W: Publish E idempotently
    else Slot already owned
      D-->>A: Conflict / insufficient
      A-->>C: Business rejection
    end
~~~

### 20.1. Protecting `R01` on the Write Path

Atomic conditional slot claims, unique keys, or supported transactions block double-booking. Unprotected Java `find-then-save` fails under concurrency.

### 20.2. Receipts Protecting `R02`

Replaying the same `commandId` and payload returns the original outcome without reserving a second slot. Reusing a `commandId` with a different payload fingerprint must fail safely.

### 20.3. Atomic Scope Must Be Real

If your chosen backend cannot atomically commit the slot, receipt, and outbox together, draw the explicit saga/state-machine/recovery workflow instead of labeling two separate writes "atomic."

### 20.4. Outboxes Deliver At Least Once

Relays publish at least once; downstream consumers deduplicate `eventId`. Database transactions do not span broker ACKs without dedicated protocols.

## 21. Lost ACK and Retry Sequence Diagram

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as DB
    C->>A: Reserve command K
    A->>D: Commit slot R + receipt K
    D-->>A: Committed
    Note over A,C: Response lost
    C->>A: Retry same K, same payload
    A->>D: Resolve receipt K
    D-->>A: Existing reservation R
    A-->>C: Replay R, no second claim
~~~

### 21.1. A Timeout Means Unknown Outcome

Never treat a timeout as "definitely failed" and mint a brand-new `commandId`. Clients preserve the same ID on retries so the server resolves the durable receipt cleanly.

### 21.2. Receipt TTL Expiry

If late retries arrive after receipt expiry, domain uniqueness (`BookingSlotAuthority` / reservation uniqueness) must still block duplicate bookings across the agreed contract. Document retry horizons in both data diagrams and runbooks.

### 21.3. Stacked Retry Layers

Mobile apps, gateways, and SDKs can multiply retries exponentially; preserve `commandId` end-to-end, bound total retry budgets, and monitor amplification.

## 22. Read Path and Eventual Projection Diagram

~~~mermaid
flowchart LR
    APP["Booking API"] -->|Get by ID / critical read| DB["NoSQL authoritative"]
    DB -->|Outbox / CDC with stable eventId| MQ["Broker"]
    MQ --> PROJ["Tenant list / search projection"]
    APP -->|List bookings, staleness contract| PROJ
    APP -->|Best-effort cache read| CACHE["Cache (TTL)"]
    CACHE -->|Miss fallback| DB
~~~

### 22.1. Read Models Need Explicit Consistency Contracts

When `ListRecentBookings` queries an eventual projection, document allowed staleness—never promise immediate read-your-writes after booking if the pipeline lags.

### 22.2. Testing `R05` Against Real Projection Behavior

Fast query execution means little if CDC lags minutes behind writes. Benchmark reports should pair p99 latency with CDC lag and missing/duplicate accuracy checks.

### 22.3. Cache Invalidation With Version Guards

TTL caches and invalidation consumers need version guards so stale events cannot re-populate deleted bookings. Never make reservation decisions solely from cached records.

### 22.4. When Not Using a Separate Projection

If `R05` runs directly via a compound index/range query inside the authoritative DB, diagram that direct path along with scan/index costs—never draw imaginary projection boxes.

## 23. Data and Key Model Diagram

Logical schema sketch:

~~~text
BookingSlotAuthority
  key: (trustedTenantId, roomId, timeSlot)
  ownerReservationId
  status
  version

Reservation
  key: (trustedTenantId, reservationId)
  roomId, timeSlot, state, version
  commandId

CommandReceipt
  key: (trustedTenantId, operationType, commandId)
  payloadFingerprint
  resultReservationId
  committedVersion
  expiresAt

OutboxEvent
  key: (trustedTenantId, eventId)
  aggregateId, aggregateVersion, type, payload
  publishStatus

TenantBookingIndex / Projection
  key/query: (trustedTenantId, createdAt, reservationId)
~~~

### 23.1. Logical Schemas Are Not Physical Partition Keys

Candidates A, B, and C differ in transaction scopes and index mechanisms. Diagram `D07` must document concrete physical PKs/SKs, sharding keys, secondary indexes, unique constraints, and TTLs for the **chosen adapter**.

### 23.2. Enforce Slot Invariants at the Authoritative Record

Conditional writes or transactions belong on one authoritative record per slot, never solely on an eventual projection's secondary index.

### 23.3. Tenant Isolation Everywhere

Every key and query binds the trusted tenant; indexes, sort keys, and continuation tokens must never expose another tenant's rows. Client-supplied tenant fields never override auth.

### 23.4. TTLs Must Respect Business Lifetimes

Receipt TTL, cache TTL, and booking retention govern different policies. Expiring a receipt must never permit an older retry to create a second booking.

## 24. Translating Performance Results Into Index Design

`R05` queries bookings by `tenantId` ordered chronologically. A supporting index might be:

~~~text
(tenantId, createdAt DESC, reservationId DESC)
~~~

### 24.1. Why Append `reservationId`?

It provides a deterministic tie-breaker when reservations share timestamps, stabilizing cursor pagination per snapshot/cursor rules.

### 24.2. Indexes Are Not Free

Every mutation updates secondary indexes, adding storage and write amplification. Always re-measure `R04` Confirm p99 after adding indexes.

### 24.3. Hot Tenants

If one whale tenant drives most writes, partitioning solely on `tenantId` creates hot shards. Hash-bucketing spreads writes at the cost of scatter-gather fan-out on lists—balance explicitly against workload data.

### 24.4. Building Indexes Under Live Load

Any solution relying on a new index needs an index-rollout runbook monitoring build progress, disk/RU headroom, p99 latency, CDC lag, and safe abort/rollback steps.

## 25. From Restore Drills to a DR Diagram

~~~mermaid
flowchart TD
    LIVE["Authoritative DB in approved region"] --> SNAP["Encrypted backups / PITR"]
    SNAP --> REST["Restore into isolated recovery namespace"]
    REST --> VALID["Verify data, versions, indexes, tenant IAM"]
    VALID --> RECON["Reconcile command receipts and outbox offsets"]
    RECON --> SWITCH{"Recovery acceptance gates passed?"}
    SWITCH -->|Yes| CUT["Controlled traffic cutover"]
    SWITCH -->|No| STOP["Stop / escalate; keep source evidence"]
~~~

### 25.1. Recovery Is More Than Restoring Table Bytes

Full recovery involves users/roles, indexes, KMS keys, DNS/routing, cache warming, CDC resume tokens, and external payment/provider reconciliation.

### 25.2. Ground RPO and RTO in Measurements

RPO measures committed data lost between recovery point and incident. RTO spans from service degradation until the **business service** operates safely within agreed bounds.

### 25.3. Resolving Ambiguous Outcomes After Restore

When a client received an ACK right before failure yet the snapshot missed that commit, resolve via durability policies, transaction logs, or business reconciliation—never declare success merely because collections exist.

### 25.4. Keep Residency Intact Everywhere

Backups, scratch restore clusters, support dumps, metrics, and logs must all stay within approved residency regions.

## 26. Tag Diagrams With Verification Metadata

Recommended footer block beneath each diagram:

~~~text
Diagram: D04 - ReserveSlot write sequence
Architecture version: 1.0
Applies to: Candidate A, phase-1 managed cluster
Invariant: R01, R02
Experiment: T-CONC-01, T-IDEM-01
Read/write scope: one slot authority + receipt/outbox per supported transaction
Consistency/durability: <exact tested policy>
Runbook: RB-BOOKING-CONFLICT, RB-UNKNOWN-COMMIT
Owner: Backend lead / SRE
Last verified: <date>
~~~

### 26.1. Update Diagrams When Configuration Changes

Moving from single-region to multi-region, changing partition keys, or adding projections changes the failure model. Keep ADRs, diagrams, and runbooks synchronized.

### 26.2. Link Diagram Boxes Directly to Runbooks

An engineer clicking `Outbox Worker` should immediately find its lag alerts, pause/replay commands, and duplicate-handling checks.

### 26.3. Scrub Sensitive Details From Docs

Training and shared architecture diagrams must omit production hostnames, secrets, account IDs, and internal network addresses beyond authorized need.

## 27. Runbook Anatomy: Structured Procedures

Every actionable runbook specifies:

| Section | Core question |
|---|---|
| Purpose | Which situation does this procedure cover? |
| Trigger | Which alert, symptom, or metric initiates it? |
| Scope | Which clusters, tenants, regions, or APIs are affected? |
| Preconditions | Required permissions, backups, versions, and approvals? |
| Risks | Possible side effects and blast radius? |
| Steps | Exact ordered actions and intermediate checkpoints? |
| Safety gates | When to halt, roll back, or escalate? |
| Verification | Which metrics and invariants prove recovery? |
| Rollback / roll-forward | How to back out or finish forward based on state? |
| Owner | Who executes, approves, and holds authority? |
| Evidence | Which logs, artifacts, and incident records to archive? |

### 27.1. Never Put Untested Pseudo-Commands in Production Runbooks

Redis, Cassandra, MongoDB, and cloud CLIs vary across versions and RBAC setups. Link to exact vendor-supported, drill-tested commands rather than generic guesses.

### 27.2. Avoid "Delete Files to Clear Errors" Shortcuts

Never delete WAL/oplog/commitlogs/SSTables, hack replica metadata, or drop quorum manually to free disk outside an explicitly supported recovery playbook.

### 27.3. Every Step Requires an Objective Signal

Replace "wait a bit" with "wait until replication lag stays below `X` for `Y` minutes and p99/error rates return inside guardrails," citing approved SLO thresholds.

## 28. Runbook `RB-READ-LATENCY`: Elevated Read Latency

**Trigger:** GET p99 breaches `R03` across consecutive sufficient-sample windows, timeouts spike, or a tenant tier shows sustained degradation.

**Scope:** GET API, DB point reads, cache layer, network, connection pools, and current workload.

### 28.1. Confirm the Incident

Measure client-visible p99, error rate, offered vs. successful RPS, cache hit rate, DB latency, pool wait time, and tenant/shard distribution. Never inspect successful responses while ignoring timeouts.

### 28.2. Classify the Cause

Cache miss storm? Hot shard? Falling back to collection scans? Exhausted pools? Recent failover/rebalance? Inter-zone network shift?

### 28.3. Safe Mitigation

Throttle competing background scans/index builds via supported flags; adjust concurrency/rate limits; fix pool or network issues. Never blindly weaken read consistency if correctness forbids it.

### 28.4. Stop Criteria

If latency/error budgets continue worsening, replica lag climbs dangerously, or disk headroom shrinks critically, halt interventions and escalate.

### 28.5. Post-Action Verification

p99 and errors stabilize within SLO, throughput recovers, zero lost acknowledged writes appear, CDC/replication lag normalizes, and no new hotspot forms.

## 29. Runbook `RB-WRITE-CONFLICT`: High Reservation Contention

**Trigger:** conditional conflict rates spike, double-booking invariant alerts fire, or customer reservation failures surge.

### 29.1. Distinguish Expected Business Conflicts

If 100 users race for one slot, 99 conflict rejections are expected domain behavior—do not misclassify them as database unavailability.

### 29.2. When Is It an Incident?

Two active reservations for one slot, a committed confirmation missing its receipt, negative inventory, or inconsistent version states constitute a **correctness incident**.

### 29.3. Immediate Containment

Halt writes on the affected cohort/aggregate per approved toggle, preserve logs, receipts, and `commandId`s, and avoid ad-hoc edits that erase forensic state. Escalate to Backend lead and Incident Commander.

### 29.4. Reconciliation

Inspect slot authority records, reservations, receipts, outbox events, and payment intents; separate duplicate retries from distinct colliding commands.

### 29.5. Recovery

Execute audited domain compensation/customer resolution rather than silently deleting acknowledged bookings. Stress-test the fix under concurrency before reopening traffic.

## 30. Runbook `RB-UNKNOWN-COMMIT`: Timeout Right After Write

**Trigger:** API/driver reports unknown transaction outcome, client times out on reserve/confirm, or leader failover coincides with commit.

### 30.1. Never Mint a Fresh Command

Keep `(tenant,operation,commandId,payloadFingerprint)` intact rather than generating a new key for the same intent.

### 30.2. Look Up the Receipt at the Authority

Use appropriate strong read semantics to distinguish `COMMITTED`, `PENDING/unknown`, terminal rejection, or truly absent. An eventually consistent search miss proves nothing.

### 30.3. When `COMMITTED`

Return the stored reservation result without decrementing, charging, or emitting outbox events a second time.

### 30.4. When `PENDING/UNKNOWN`

Follow the bounded transaction/command reconciliation state machine—never let two unfenced workers claim write authority concurrently.

### 30.5. When Proven Uncommitted

Retry with the exact same `commandId`, conditional business guards, and bounded retry budget. If state remains ambiguous, escalate rather than guessing.

## 31. Runbook `RB-INDEX`: Creating or Modifying Indexes

**Preflight:** index schema, baseline query plans, data skew, disk/RU headroom, replica health, fresh backup, change approval, and rollback strategy.

### 31.1. Start Safely

Run the engine/version-supported online index build; log change ID, operator, start time, and target scope.

### 31.2. Monitor Continuously

Watch build progress, scanned/returned metrics, disk I/O and temp space, read/write p99, throttling, compaction backlog, replica/CDC lag, and alerts.

### 31.3. Guardrails

If p99/error gates breach, free disk approaches reserve limits, CDC risks hitting retention expiry, or quorum health degrades, pause or abort using supported controls.

### 31.4. Post-Build Verification

Confirm the index reaches `READY`, query plans pick it up, list p99 matches `T-LIST`, write overhead remains acceptable, and concurrent writes during the build are indexed cleanly.

### 31.5. Dropping Indexes

Never drop an index currently serving production queries without verification; rollback may itself be a multi-step change needing QA and approval.

## 32. Runbook `RB-CAPACITY`: Scaling and Rebalancing

### 32.1. Triggers

Hottest node/partition nears headroom limits, sustained throttling, storage runway below threshold, traffic growth, or loss of `N−1` failure headroom.

### 32.2. Preflight

Check cluster health, per-node disk space, hot-key skew, replica quorum, backups, capacity goals, network, residency, and supported scaling ops.

### 32.3. Execution

Add nodes or adjust throughput/tier per vendor runbook; log start time, topology version, and impacted partitions.

### 32.4. During Rebalance

Monitor source/target disk and network, cache behavior, p99/error rates, CDC lag, stale/duplicate routing, rebalance progress, and temporary disk overhead.

### 32.5. Recovery Verification

Wait not only for "rebalance complete," but also catch-up, compaction, cache stabilization, and passing GET/CONFIRM/LIST invariant checks.

### 32.6. Never Swap Shard Keys Lightly to Cure Hotspots

If one room/entity sees intense concurrent writes, hashing by `entityId` still routes everything to one shard. Design queueing, quotas, or partitioning carefully while preserving invariants.

## 33. Runbook `RB-FAILOVER`: Node or Primary Loss

**Trigger:** replica unreachable, leader election, quorum loss risk, majority writes failing, or zonal error spikes.

### 33.1. Classify the Failure Domain

Single API pod, single DB node, entire AZ, control plane, or network partition? Actions depend on exact topology—never perform blind manual interventions on healthy replicas.

### 33.2. Check ACK Policies

Determine configured write concerns/quorums and identify ambiguous writes in flight during the fault. Never assume all acknowledged writes survive every failure mode without verification.

### 33.3. Use Supported Failover Mechanisms

Let the engine or managed control plane run election/fencing. Never manually repoint DNS at a lagging replica and allow split-brain writers.

### 33.4. Post-Failover Checks

Verify route refreshes, connection pools, p99 latency, idempotency receipts, replica lag, CDC positions, and business reconciliation.

### 33.5. Escalation

If quorum breaks or rollback semantics appear ambiguous, prioritize data preservation and engage DB on-call / vendor support rather than weakening durability blindly.

## 34. Runbook `RB-RESTORE`: Validation and Recovery

### 34.1. Preflight

Document incident class, target recovery point, verified backup, KMS keys, region, tenant scope, isolated target cluster, and authorized approver.

### 34.2. Restore Into an Isolated Namespace

Never overwrite live primaries prematurely. Provision a version/edition-compatible isolated environment with verified storage capacity via supported procedures.

### 34.3. Verify Data

Compare IDs, versions, receipts, tombstones/TTLs, outbox records, indexes, tenant ACLs, encryption, and sample business invariants. Quantify writes lost in the RPO gap.

### 34.4. Recover Connectors

Reset/align CDC resume tokens, broker offsets, projection rebuilds, and payment reconciliations carefully so nothing replays duplicate business side effects.

### 34.5. Cutover

Once gates pass, fence/stop old authoritative writes, finalize watermarks, swap routes/credentials, run smoke checks, and reopen traffic gradually by cohort.

### 34.6. Measure True RTO

Stop the recovery clock only once Booking API serves full valid operations—not when the storage restore step exits.

## 35. Runbook `RB-CDC`: Event Backlog or Drifted Projections

### 35.1. Triggers

Oldest unprocessed age climbs, consumer lag approaches history retention, duplicate rates spike, or search views miss newly confirmed bookings.

### 35.2. Identify Authority

Booking DB + outbox stay authoritative; never patch canonical business state backward from a lagging projection.

### 35.3. Check Ordering and Idempotency

Verify `eventId` deduplication, monotonic aggregate versions, tombstone retention, and consumer ownership so redeliveries never duplicate external side effects.

### 35.4. Drain the Backlog Safely

Scale consumers within DB limits, trim expensive queries, or pause competing background jobs where approved. Never blindly rewind offsets if consumer side effects lack idempotency.

### 35.5. Rebuild Projections When History Expires

If the retention window lapsed, rebuild from an authoritative snapshot and catch up across a consistent watermark. Verify per-tenant counts and versions before marking healthy.

## 36. Runbook `RB-SECURITY`: Tenant Isolation or Credential Incidents

### 36.1. Triggers

Cross-tenant reads/writes, leaked credentials, unexpected admin DB access, suspicious bulk scans, misconfigured policies, or backups landing in unauthorized regions.

### 36.2. Controlled Containment

Revoke compromised credentials/permissions or block affected routes/callers per incident policy while preserving forensic evidence—never wipe logs before investigation.

### 36.3. Assess Blast Radius

Inspect service principals, query predicates, tenant keys, backups, indexes, cache keys, and analytics exports. Checking tenant in the API does not protect against an unscoped batch worker.

### 36.4. Remediation

Rotate keys/secrets per protocol, validate least privilege, rerun smoke and negative tenant-isolation tests, and notify privacy/security stakeholders as mandated.

### 36.5. Data Protection Takes Priority

Never protect latency SLOs at the expense of continuing active data exposure; isolate tenants and execute disclosure protocols properly.

## 37. Runbook `RB-COST`: Sudden Cost Spikes

### 37.1. Triggers

Spend forecast exceeds budget, RU/RCU/WCU surges, scanned-to-returned ratios degrade, index sizes bloat, or cross-region egress jumps.

### 37.2. Isolate the Driver

Check new queries, tenant tiers, recent indexes, retry storms, duplicate CDC volume, backups, autoscale tiers, and SKU/region configs.

### 37.3. Never Cut Costs by Breaking Correctness

Do not weaken write concerns, strip transactions, disable auditing, or delete mandatory PITR/backups solely to shave monthly spend.

### 37.4. Corrective Actions

Tune query plans, eliminate scans, align TTL/index policies with retention, right-size capacity modes, or enforce tenant rate limits after testing performance and safety.

### 37.5. Verify

Billable consumption drops, p99 and errors remain inside SLO, CDC lag stays healthy, data residency stays compliant, and the 36-month forecast reflects the update.

## 38. Sample Runbook in YAML Format

~~~yaml
runbookId: "RB-UNKNOWN-COMMIT"
title: "Resolve ambiguous reservation commit"
scope: "Booking API / authoritative NoSQL / production"
owner: "Backend on-call"
approver: "Incident commander when severity >= SEV1"
references:
  adr: "ADR-001"
  diagram: "D04"
  requirements: ["R01", "R02"]
  experiments: ["T-CONC-01", "T-IDEM-01"]
trigger:
  alert: "unknown_commit_outcome_rate > approved threshold"
  symptom: "client timeout after reservation write"
preconditions:
  - "Authorized access to receipt lookup"
  - "Confirmed backend and consistency policy"
steps:
  - "Preserve tenant+operation+commandId+fingerprint"
  - "Read authoritative command receipt"
  - "If COMMITTED, replay recorded reservationId"
  - "If PENDING/UNKNOWN, follow recovery state machine"
  - "If definite no-commit, bounded retry with same commandId"
stopCriteria:
  - "Conflicting authoritative receipts"
  - "Double-booking invariant violation"
  - "Lost acknowledged write suspected"
verification:
  - "One active reservation per slot"
  - "One business effect per commandId"
  - "Outbox event IDs consistent with commits"
artifacts:
  - "incident timeline"
  - "redacted receipt and transaction metadata"
  - "reconciliation report"
~~~

### 38.1. This Is a Logic Template, Not Runnable Automation

Populate actual dashboard URLs, ACLs, verified DB/API commands, and environment-specific thresholds before production use.

### 38.2. Runbooks Must Never Embed Secrets

Reference approved secret managers and scoped service roles—never paste tokens or private keys into docs or repos.

### 38.3. Incident Priorities Come First

When suspecting double-booking, latency optimization takes a back seat. Protect invariants, isolate faults, and preserve evidence first.

## 39. Measuring Recovery Confidence

A restore drill should log:

~~~text
Failure declared at 10:00
Last recoverable committed point at 09:58
Backup restored at 10:20
Permissions/indexes/CDC verified at 10:26
Booking API smoke/invariant checks passed at 10:31
Traffic resumed safely at 10:31

Observed:
    RPO = 2 minutes
    RTO = 31 minutes
~~~

**This timeline is simulated**, not a live measurement. Real projects define exact RTO start/stop triggers and verify commit boundaries explicitly.

### 39.1. Never Equate Backup Download Time With RTO

Restoring files in 20 minutes means little before indexes, auth, CDC offsets, and DNS finish coming up; true business RTO is longer.

### 39.2. Drills Must Reflect Production Data Scale

Restoring 1 GB does not prove a 45-minute RTO at 100 TB. Account for dataset size, index footprints, replication lag, network bandwidth, and KMS/API quotas.

### 39.3. DR Is Incomplete Until External State Reconciles

Payment gateways may hold charges processed after the backup point; reconcile external systems before opening live booking traffic.

### 39.4. Schedule Recurring Drills

Format upgrades, data growth, and topology shifts invalidate stale timings. Re-drill regularly and archive fresh evidence IDs.

## 40. Capacity and Failure Headroom

A cluster running smoothly at 60% average CPU can still collapse when one node dies and a hot tenant concentrates traffic on one shard.

### 40.1. `N−1` Testing

Inject node and zone failures under representative peak load and confirm latency/error budgets hold within SLO—never rely purely on average CPU headroom.

### 40.2. Rebalance Windows

Adding nodes or migrating shards consumes disk and network I/O transiently, pushing p99 up before stabilizing. Reflect placement on diagrams and set stop triggers on scaling runbooks.

### 40.3. Storage Headroom

Compaction, index builds, restores, and snapshots all demand temporary disk overhead. "10% free disk" is rarely enough; model physical space per engine.

### 40.4. Hot Partitions

A single hot tenant or roomId cannot always scale linearly by adding nodes when one authoritative record serializes claims. Consider queueing, quotas, or partitioning schemes that keep invariants intact.

### 40.5. Evaluating Candidates Fairly

Passing peak load while failing `N−1` is not production-ready under availability SLAs; adjust topology/tiers and retest.

## 41. Record Consistency and Versioning Choices in the ADR

### 41.1. Critical Booking Writes

Slot claims require conditional or transactional semantics strong enough to prevent double-booking, returning success strictly after durable commit per contract.

### 41.2. Critical Booking Reads

Confirmation checks need an appropriately consistent authoritative read path—never trust eventual search projections to check whether a booking committed.

### 41.3. Analytics / List Projections

These can stay eventual where business allows, paired with published staleness contracts and lag alerts.

### 41.4. Monotonic Versioning

Outbox/CDC consumers enforce `aggregateVersion` and tombstones so stale arrivals never overwrite newer state or resurrect canceled bookings.

### 41.5. Multi-Region Considerations

Active-active writes demand an explicit slot conflict protocol or pinned authority. Naive last-write-wins (LWW) drops acknowledged bookings and violates `R01`.

## 42. Java: Vendor-Neutral Business Ports

~~~java
import java.util.Objects;

public record ReserveSlotCommand(
    String trustedTenantId,
    String roomId,
    String timeSlot,
    String commandId,
    String fingerprint
) {
    public ReserveSlotCommand {
        Objects.requireNonNull(trustedTenantId);
        Objects.requireNonNull(roomId);
        Objects.requireNonNull(timeSlot);
        Objects.requireNonNull(commandId);
        Objects.requireNonNull(fingerprint);
        if (trustedTenantId.isBlank() || roomId.isBlank()
                || timeSlot.isBlank() || commandId.isBlank()) {
            throw new IllegalArgumentException("invalid identity");
        }
    }
}

public sealed interface ReservationOutcome
    permits ReservationCommitted, SlotUnavailable, KeyReuseConflict,
            ReservationPending {
}

public record ReservationCommitted(
    String reservationId, long committedVersion)
    implements ReservationOutcome {}
public record SlotUnavailable() implements ReservationOutcome {}
public record KeyReuseConflict() implements ReservationOutcome {}
public record ReservationPending() implements ReservationOutcome {}

public interface ReservationAuthority {
    // Must be guarded by the real NoSQL atomic/transaction
    // boundary or an explicitly recoverable protocol.
    ReservationOutcome reserveOrReplay(ReserveSlotCommand command);
}
~~~

### 42.1. Keep Persistence Details Out of Domain Ports

Controllers should not leak MongoDB session APIs or DynamoDB condition expressions directly. Adapters encapsulate engine specifics while sharing one contract test suite.

### 42.2. Interfaces Do Not Create Atomicity

Declaring `reserveOrReplay` does not make three separate writes transactional. Each backend adapter must uphold the contract using real engine atomicity or documented recovery protocols.

### 42.3. What Does `ReservationPending` Mean?

The command is still resolving or requires reconciliation. Never return `PENDING` indefinitely without recovery workers, status polling, and timeout rules.

### 42.4. Trusted Tenant Injection

Authenticate the caller and authorize tenant membership before building the command—never pass client-asserted `trustedTenantId`.

## 43. Java: Typed Experimental Gate Results

~~~java
import java.util.List;
import java.util.Map;

public enum GateStatus {
    PASS, FAIL, CONDITIONAL, UNKNOWN
}

public record MeasuredGate(
    String requirementId,
    String testId,
    GateStatus status,
    String evidenceRef,
    String scopeNote
) {}

public record CandidateAssessment(
    String candidateId,
    List<MeasuredGate> gates,
    Map<String, Double> measuredP99Ms
) {
    public boolean hasUnresolvedHardGate(
            java.util.Set<String> hardRequirements) {
        return gates.stream()
            .filter(g -> hardRequirements.contains(g.requirementId()))
            .anyMatch(g -> g.status() != GateStatus.PASS);
    }
}
~~~

### 43.1. `UNKNOWN` Is Not a Mild Score Deduction

On hard gates, `FAIL`, `CONDITIONAL`, and `UNKNOWN` all block approval until backed by verified evidence.

### 43.2. Code Models Do Not Replace Provenance

A string `evidenceRef` proves nothing by itself without immutable artifacts, reproducible metadata, and owner sign-off.

### 43.3. Keep Thresholds Separated by Operation

GET, Confirm, and List carry distinct SLO thresholds; `Map<String, Double>` here illustrates the idea, whereas production tooling tracks units, schemas, and observation windows cleanly.

### 43.4. Audit Decision Evolution

When POCs rerun, publish a new assessment version while retaining history so future engineers understand why choices evolved.

## 44. JUnit: Scores Never Override Failed Hard Gates

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

final class CandidateAssessmentTest {
    @Test
    void rejectsCandidateWithUnprovenRecovery() {
        CandidateAssessment c = new CandidateAssessment(
            "C",
            List.of(
                new MeasuredGate("R01", "T-CONC-01",
                    GateStatus.PASS, "E1", "one region"),
                new MeasuredGate("R07", "T-DR-01",
                    GateStatus.FAIL, "E2", "RTO 52 min")),
            Map.of("getById", 91.0));

        assertTrue(c.hasUnresolvedHardGate(
            Set.of("R01", "R07")));
    }

    @Test
    void unknownIsNotApproval() {
        CandidateAssessment a = new CandidateAssessment(
            "A",
            List.of(new MeasuredGate("R09", "T-SEC-02",
                GateStatus.UNKNOWN, "", "backup residency pending")),
            Map.of());

        assertTrue(a.hasUnresolvedHardGate(Set.of("R09")));
    }
}
~~~

### 44.1. Check Completeness in Real Decision Tooling

This helper checks only entries present in `gates`; omitting `R07` entirely could slip past it. Production gating tools must validate against the complete required ID set, reject duplicates/missing items, and verify explicit `N/A` waivers.

### 44.2. Tests Check Decision Logic, Not Vendor Backends

JUnit tests over `CandidateAssessment` do not benchmark NoSQL databases; they enforce the rule that unresolved hard gates block approval.

### 44.3. Keep the Rule Invariant

High performance scores must never turn `R07 FAIL` into an eligible approval.

## 45. Evidence Metrics for Reservation Correctness

Checklist of values to capture in `T-CONC-01` / `T-IDEM-01`:

~~~text
Initial slots: 1
Distinct command IDs: 100
Concurrent attempts: 100
After quiescence:
  committed unique reservation IDs: 1
  active slot owners: 1
  duplicate effects: 0
  stock remaining: 0

Then retry winning command 100 times:
  same reservation ID returned
  additional business effects: 0
~~~

### 45.1. One Slot Means One Owner

If two API clients receive HTTP success while the DB ends up keeping only one via last-write-wins, **the test FAILS**: two customers received booking confirmations.

### 45.2. Never Judge Solely by HTTP Status Codes

Post-commit timeouts return errors even though a reservation committed. Verify authoritative receipts and durable records directly.

### 45.3. Mix Distinct Commands and Retries

Combining 100 distinct commands with 200 duplicate retries exposes both contention races and idempotency bugs; retries alone never prove uniqueness.

### 45.4. Run Across Multiple Processes

Execute across multiple JVM instances against a real DB; single-JVM locks pass unit tests while failing in clustered production.

## 46. Updating the ADR When Fresh Tests Contradict Earlier Ones

Suppose three months post-launch, tenant list volume grows 5x and Candidate A breaches `R05` p99. Do not quietly edit old numbers or cling blindly to Phase 1 assumptions.

### 46.1. Re-Establish Reality

Inspect query plans, new filters, index selectivity, skew, disk/RU load, cache ratios, versions, and billing—gathering `T-LIST-03`.

### 46.2. Evaluate Remediations

Add targeted indexes or a read projection, partition hot tenants safely, adjust API query contracts, or revisit Candidate B if redesigned.

### 46.3. Update All Linked Artifacts Together

Publish the updated ADR revision, update `D05` to reflect any projection/index, revise `RB-CDC` and `RB-INDEX`, and add lag/scan alerts.

### 46.4. Preserve Historical Evidence

Keep `ADR-001` and older artifacts intact to show which assumptions shifted. Updating decisions on fresh evidence is disciplined engineering, not admitting a "bad tech guess."

## 47. CI/CD and Change Management

### 47.1. Changes That Trigger Re-Evaluation

Major engine upgrades, driver retry policy shifts, shard/partition key changes, index edits, consistency settings, backup retention changes, traffic skew shifts, SKU/license edits, and multi-region rollouts.

### 47.2. Pipeline Guardrails

Automate smoke tests for auth, transactions/conditional writes, idempotency, TTLs/deletes, schema compatibility, and migrations; pair production releases with canaries and rollback/roll-forward plans.

### 47.3. Data Migrations

Backfill + CDC handoffs require watermarks, version guards, tombstones, old-writer fencing, and pre-cutover reconciliation—never copy rows and flip DNS blindly.

### 47.4. Change Freezes

During DR incidents or heavy cluster rebalances, freeze concurrent index builds or major upgrades that risk crossing capacity/consistency margins.

### 47.5. Version Runbooks Alongside Releases

Tie change tickets to application/DB/runbook versions and verify docs match the deployed topology post-release.

## 48. Evidence-Backed Release Checklist

1. Does the ADR name exact candidate, SKU/edition, region, and `APPROVED` status?
2. Do hard requirements `R01–R12` all carry statuses and named owners?
3. Are test artifacts reproducible (seed, SHA, engine/driver versions, configs)?
4. Are transaction scopes, isolation, consistency, and write concerns documented?
5. Do diagrams `D01–D07` match physical deployment exactly?
6. Are backups/PITR enabled and restore-tested on representative datasets?
7. Are RPO and RTO measured end to end across business workflows?
8. Are tenant authn/authz, network boundaries, KMS, and audits approved?
9. Do concurrency and idempotency tests pass against real multi-instance DBs?
10. Do external payments/notifications have deduplication and reconciliation?
11. Are runbooks ready for read, write, CDC, index, rebalance, failover, restore, and security?
12. Do alerts specify owners, severities, thresholds, and escalation routes?
13. Did load tests hold p99/errors at peak and under `N−1` node/zone failures?
14. Are disk, capacity, and CDC retention headroom sufficient?
15. Are canary SLO/correctness gates and rollback/roll-forward steps verified?
16. Are cost budgets, alerts, and 36-month TCO updated?
17. Are data export/exit paths and license/service terms reviewed?
18. Which `UNKNOWN` items remain, and who owns closing them before go-live?
19. Is there an emergency halt procedure if any core invariant breaks mid-rollout?
20. Is the next scheduled review date set?

## 49. Misconceptions That Corrupt Final Decisions

### "The fastest database in the benchmark wins"

False unless consistency, invariants, RPO/RTO, workload shape, and full TCO are held equal.

### "A green dashboard is sufficient proof"

No, unless dataset, version, sampling, thresholds, and immutable raw artifacts are attached.

### "Having replicas guarantees zero lost acknowledged writes"

Not automatically; depends on write concerns, replication protocols, failover fencing, and tests.

### "Backups configured means RTO is met"

No: true RTO covers restoring data, indexes, auth, CDC offsets, and external reconciliation.

### "Using transactions makes double-booking impossible"

False if transaction isolation/scope misses the slot invariant or side effects occur outside commit.

### "Diagrams only need API and database boxes"

Insufficient when outboxes, backups, caches, auth boundaries, and on-call controls govern correctness.

### "A runbook just needs a restart command"

No: operators need triggers, preflight checks, safety gates, verified steps, rollback paths, and escalations.

### "Month-one spend determines TCO"

False: data growth, indexes, query fan-out, regions, backups, staffing, migrations, and exit costs shift totals over 36 months.

### "Managed services eliminate SRE responsibility"

No: teams still own schemas, IAM, app SLOs, restore drills, budgets, and incident triage.

### "We can sort out licensing and residency later"

Dangerous when legal/residency is a hard gate—late surprises can force costly re-platforming.

### "One passing POC means we never retest"

False whenever engine versions, workloads, regions, SKUs, or keys evolve.

### "CDC lag only slows down search"

False if backlog exceeds change-log retention, breaking resume tokens and forcing full rebuilds.

### "When the DB is down, serve bookings from cache"

Dangerous when caches lack authority, go stale, or evict entries—especially around double-booking.

### "Averaging node p99s gives cluster p99"

Statistically invalid; aggregate histograms properly and inspect worst tenants and shards.

### "Post-cutover rollback is just flipping a flag"

False once the target accepts live writes; reversing requires synchronization, fencing, and version guards.

### "An approved ADR can never change"

ADRs record decisions under stated assumptions; new evidence warrants an explicit approved revision rather than clinging to stale bets.

## 50. Hands-On Exercises

### Exercise 1 — Requirement IDs

For the booking system covering Get, List, Reserve, Cancel, Outbox, and Restore, write at least 12 requirements with hard gates, SLOs, and mapped test IDs.

### Exercise 2 — Ban the Word "Fast"

Rewrite "the database must be fast" into three measurable SLOs for GET, CONFIRM, and LIST specifying dataset, peak load, and consistency.

### Exercise 3 — Traceability Matrix

Build a table mapping `R01 → T-CONC-01 → E-... → ADR → D04 → RB-...` with owners and verification dates.

### Exercise 4 — Interpreting Results

Using the simulated A/B/C comparison table, explain why A wins conditionally and what experiments B and C would need to become eligible.

### Exercise 5 — Hard Gates

A candidate is 40% cheaper yet shows a 60-minute RTO (>45 minutes). Why cannot weighted scoring compensate?

### Exercise 6 — Measurements and Evidence

Write an evidence YAML record for point-read testing containing git SHA, engine version, seed, offered load, p99, error rate, and raw artifact paths.

### Exercise 7 — Benchmark Fairness

Candidate A uses strong reads, B uses eventual reads, and C drops CAS. How do you normalize the benchmark to enforce equivalent business guarantees?

### Exercise 8 — Query Plans

List-by-tenant lags badly. Design a compound index or projection and an experiment capturing p99, scanned/returned ratio, and index write cost.

### Exercise 9 — Candidate B Redesign

Add a projection to Candidate B to fix list p99. What new requirements around CDC lag, event ordering, and rebuilds must now be verified?

### Exercise 10 — TCO Model

Build a 36-month cost model incorporating 40%/year growth, backups, support, staffing, egress, and exit reserve; why is per-request pricing insufficient?

### Exercise 11 — Sensitivity Analysis

Under 2x read traffic, 24→36 month retention, and an added AZ, analyze which cost drivers could invert candidate rankings.

### Exercise 12 — Authoring the ADR

Draft `ADR-001` following the template: context, candidates, evidence, hard gates, decision, rejected options, trade-offs, risk owners, and revisit triggers.

### Exercise 13 — Context Diagram

Diagram clients, gateway, Java API, IdP, authoritative DB, cache, broker, and payment provider, marking trust boundaries clearly.

### Exercise 14 — Transaction Sequence

Sequence `ReserveSlot` with conditional slot claim, receipt, and outbox, marking the true atomic commit boundary.

### Exercise 15 — Lost ACK

Diagram retries after commit when the response drops, explaining why clients must not generate fresh `commandId`s.

### Exercise 16 — Tenant Isolation

A mobile client submits `tenantId=T2` in the JSON body while holding a T1 token. Which guards belong in diagrams and runbooks?

### Exercise 17 — Cache Authority

A booking is absent from Redis. May the service treat the slot as available and reserve straight from cache? Propose the authoritative path.

### Exercise 18 — Read Projections

Design an eventual booking-list read path specifying its staleness contract and rebuild/reindex mechanism.

### Exercise 19 — TTLs vs. Tombstones

A receipt TTL expires earlier than a delayed retry. How do you still block duplicate business effects and prevent old events from resurrecting canceled records?

### Exercise 20 — Deployment Topology

Diagram three AZs, API replicas, DB data replicas, backups, and on-call alerts, documenting exact failure domains rather than guessing quorums from box counts.

### Exercise 21 — Backup Recovery Metrics

From a timeline of 10:00 outage, 09:58 recovery point, and 10:31 restored service, compute RPO and RTO and list components requiring verification.

### Exercise 22 — Runbook Template

Author `RB-UNKNOWN-COMMIT` including trigger, preconditions, steps, stop criteria, verification, owner, and evidence artifacts.

### Exercise 23 — Read Latency Drill

GET p99 jumps 5x during an index build. Which node/shard/tenant, CPU/IO/network metrics and safe abort steps belong in the runbook?

### Exercise 24 — Double-Booking Incident

Two active reservations for the same room/slot were acknowledged. List containment, reconciliation, communication, and audited compensation steps.

### Exercise 25 — Failover Handling

Primary fails mid-commit. Separate acknowledged, unacknowledged, and unknown outcomes, detailing receipt checks, replica verification, and route fencing.

### Exercise 26 — Restore Drill

Restore 100 million documents from backup, rebuild indexes, restart CDC, and restart Booking API. Define the exact RTO completion milestone.

### Exercise 27 — CDC Backlog

Consumer apply trails source writes by 10,000 events/s for 30 minutes. Compute backlog growth and index-build abort triggers.

### Exercise 28 — Scale and Rebalance

Add two nodes during peak traffic. Specify metrics and stop criteria safeguarding p99, disk headroom, quorum, replication, and tenant hotspots.

### Exercise 29 — Multi-Region Conflicts

Two regions accept bookings for the same room/slot during a partition. Why does LWW break the invariant? Propose an explicit authority model.

### Exercise 30 — Licensing and Service Terms

Compare self-managed Community editions against managed tiers—what proof is required for licensing, backups, residency, and support?

### Exercise 31 — Java Domain Port

Define `ReservationAuthority` returning `COMMITTED`/`UNAVAILABLE`/`KEY_CONFLICT`/`PENDING` while decoupling vendor adapters from domain logic.

### Exercise 32 — JUnit Hard-Gate Check

Write tests for `CandidateAssessment` rejecting candidates with failed RTO or `UNKNOWN` residency regardless of top p99 scores.

### Exercise 33 — Detecting Missing Evidence

Update the decision validator so omitting a required requirement from `gates` blocks approval just like explicit `UNKNOWN` records.

### Exercise 34 — Operational Handoff Matrix

Create an on-call RACI covering Backend, SRE, Security, Finance, vendor support, and Incident Commander—who approves each action?

### Exercise 35 — Revisit Triggers

Data grows 4x, deployment expands from one region to two, and a new CDC consumer launches. Which ADRs, diagrams, runbooks, and tests require updates?

### Exercise 36 — End-to-End Incident Rehearsal

Run a synthetic production-shaped restore drill simulating a missing index, expired CDC token, and ambiguous payment charge.

### Exercise 37 — Canary Release Gate

Design a 1% → 10% → 50% → 100% canary gated on p99, error rates, tenant isolation, duplicate bookings, and explicit rollback/roll-forward rules—never auto-promoting on missing telemetry.

### Exercise 38 — Capstone Package

Assemble a full sample architecture folder containing `ADR-001`, `D01–D07`, `RB-READ`/`RB-WRITE`/`RB-FAILOVER`/`RB-RESTORE`/`RB-CDC`, evidence manifests, cost forecasts, and risk registers cross-referencing identical requirement IDs.

### Exercise 39 — Re-Evaluation After Redesign

Suppose Candidate B's new projection brings list p99 down to 190 ms while CDC lags 12 minutes at peak. Re-evaluate `R05` and consistency contracts rather than simply flipping `FAIL` to `PASS`.

### Exercise 40 — Known Limits of Evidence

Draft a "Known Limits of Evidence" section detailing everything a single-region, 50-million-row, 100-writer POC and one restore drill still leave **unproven**.

---

## 51. Final Alignment Check Across All Three Deliverables

| Cross-check question | ADR | Diagrams | Runbooks |
|---|---|---|---|
| Where does write authority live? | States choice | Marks authority box and commit scope | Reads/restores from authority |
| How is double-booking blocked? | `R01` + tests | Conditional/transactional path | `RB-WRITE-CONFLICT` |
| How are lost-ACK retries handled? | `R02` + tests | Receipt sequence | `RB-UNKNOWN-COMMIT` |
| Can list queries serve stale data? | `R05` + staleness SLA | Projection/CDC flow | `RB-CDC` |
| What does failover preserve? | `R07` + failure model | Replica/fencing domains | `RB-FAILOVER` |
| Backups and RTO? | `T-DR` evidence | Backup/restore flow | `RB-RESTORE` |
| Tenant isolation & residency? | Hard gates | Trust & region boundaries | `RB-SECURITY` |
| Indexing & rebalancing? | Perf trade-offs | Placement & query indexes | `RB-INDEX` / `RB-CAPACITY` |
| Billing & growth risks? | 36-month TCO | Data flows & cost meters | `RB-COST` |
| When does the decision expire? | Revisit triggers | Diagram revisions | Runbook review cadence |

### 51.1. ADR Claims "Transactional" While Diagram Shows Two Uncoupled Writes

Out of alignment. Fix either the architecture or the ADR—never merely relabel boxes.

### 51.2. Restore Runbook Uses Backups Absent From Diagrams

Out of alignment. Add backup location, KMS boundaries, restore paths, and RPO/RTO drills.

### 51.3. Projection Lag Breaches the Contract Despite Fast Queries

Do not pass `R05` solely on low read p99; fix the event pipeline or revise contracts and retest.

### 51.4. Licensing or Tier Remains Unverified

Keep status `CONDITIONAL`/`UNKNOWN` regardless of benchmark results; legal/commercial compliance is an independent hard gate.

## 52. Workshop Summary

**Finalizing architecture decisions, diagrams, and runbooks from experimental evidence** closes a continuous feedback loop:

~~~text
Business requirements and invariants
    -> Measurable gates and experimental design
    -> Raw evidence, results, confidence and limitations
    -> Conditional/approved architectural decision (ADR)
    -> Accurate context/data/deployment/transaction diagrams
    -> Runnable and safe operations/incident/DR runbooks
    -> Monitoring, canaries and periodic revalidation
    -> New evidence when workload or technology changes
~~~

In our simulated scenario, **Candidate A is recommended conditionally**—not because "managed is always better," but because simulated experiments showed it clearing every tested technical gate in the evaluated design, whereas B missed list latency and C missed restore RTO. Production sign-off happens only once remaining hard gates—licensing, residency, support, budget, and production-like verification—have documented evidence.

**Core Takeaway:** Never select a NoSQL store by brand reputation, a single microbenchmark, or weighted averages. Select **an architecture whose invariants, tail performance, security, recoverability, and cost are proven under realistic workloads**, diagram that architecture faithfully, and pair it with runbooks built for the exact failure modes your experiments uncovered. When ADRs, diagrams, and runbooks trace back to one shared body of evidence, architecture stops being opinion—it becomes a **verifiable, operable, auditable engineering contract**.
