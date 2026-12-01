# Writing Architecture Decisions with Evidence, Limitations, and Review Triggers

## 1. Opening scenario: why does choosing a NoSQL store need a decision record?

A Java team builds a multi-tenant order management service. After three discussions, the group agrees to pick a document database. Six months later, the system slows down as a single tenant drives most of the traffic and revenue reports require queries beyond the initial model.

Questions surface:

- Why did we choose a document database instead of our existing PostgreSQL instance?
- At decision time, how many orders per tenant and what query shapes did the team assume?
- Did anyone test concurrent writes, failovers, and data recovery?
- At what load, data volume, and key distribution was p99 measured?
- Did anyone foresee that cross-tenant reporting would cause wide scans?
- What condition triggers adding a read model, changing the shard key, or revisiting the technology?
- Who accepted these limitations, and who holds authority to change them?

If the docs say only "Chose X because it is flexible, fast, and scales easily," successors lack any basis to verify claims. Decisions harden into unquestioned dogma—or get relitigated from scratch every quarter.

A solid **Architecture Decision Record (ADR)** preserves not only the conclusion, but also **context, alternatives considered, evidence, limitations, trade-offs, applicability bounds, and review triggers**. It enables others to keep making sound decisions as reality shifts.

This lesson belongs to **Database No SQL → Evaluation and Selection → Writing Architecture Decisions with Evidence, Limitations, and Review Triggers**. The goal is not pretty paperwork, but turning a storage choice into a decision that is **defensible with data, responsibly operated, and revisable when assumptions break**.

---

## 2. Learning objectives

After this lesson, you will be able to:

1. Explain an ADR's purpose and distinguish it from RFCs, design docs, benchmark reports, runbooks, and incident postmortems.
2. Write clear decision statements specifying scope, technology, data model, and operational ownership.
3. Capture business, non-functional, and regulatory constraints as verifiable criteria.
4. Document workloads, sources of truth, queries, tenant distributions, load profiles, and growth.
5. List genuinely evaluated alternatives, including keeping existing systems or RDBMS options.
6. Enforce mandatory *hard gates* ahead of utility scoring.
7. Link every key assertion to evidence carrying version, method, date, and limitations.
8. Separate observed measurements from inferences, assumptions, forecasts, and marketing claims.
9. Document trade-offs across consistency, latency, durability, scalability, security, operations, and cost.
10. State explicitly what the decision does **not** guarantee and what sits out of scope.
11. Define actionable review triggers with signals, thresholds, owners, and responses.
12. Plan validation tests, rollouts, canaries, rollbacks, and exit paths so the decision is executable.
13. Write a complete sample ADR for choosing a NoSQL database in a Java project.
14. Track ADR lifecycle states (`proposed`, `accepted`, `deprecated`, `superseded`) without erasing history.
15. Revisit ADRs whenever new evidence arrives or workloads, laws, teams, and costs shift.

## 3. What is an ADR, and what is it not?

An **ADR** records an architecturally significant decision together with its context, rationale, and consequences at the time it was made.

At minimum, an ADR answers:

```text
Why is a decision needed?
What were the scope and assumptions at decision time?
Which alternatives were evaluated?
What was decided, and with what limitations?
What evidence justifies the conclusion?
What are the positive and negative consequences?
When and on what signals must it be reviewed?
```

| Document | Primary Purpose | Relationship to ADR |
| --- | --- | --- |
| ADR | Records decision and rationale | Central decision artifact |
| RFC/proposal | Solicits feedback on a proposed change | May lead into an ADR |
| Design document | Explains detailed architecture, APIs, schemas | Referenced by an ADR |
| Benchmark report | Records workloads, configs, raw numbers | Evidence backing an ADR |
| Test/fault report | Documents experiment and chaos outcomes | Evidence or warning signal |
| Runbook | Guides daily operations and recovery | Operational consequence to build |
| Incident postmortem | Analyzes an outage that occurred | Can trigger ADR re-evaluation |
| Product roadmap | Lists planned future capabilities | Never treated as already-supported evidence |

**An ADR should not duplicate the entire design doc.** Include enough detail to understand and critique the decision, referencing detailed measurements, test code, and deployment diagrams via durable IDs.

## 4. Why must architecture decisions be documented?

NoSQL selections carry high reversal costs:

- Primary/shard keys shape query paths and data placement.
- Transaction semantics constrain business invariants.
- Data types and event formats lock clients and downstream consumers.
- Replication/failover policies bound RPO and RTO.
- Backups and restores tie into data residency and compliance.
- Java SDKs, drivers, and serialization become long-lived dependencies.
- Denormalization creates ongoing synchronization commitments.
- Migrating to another database can take months.

When decisions live solely in memory, new engineers tweak configs blindly without knowing baseline assumptions—such as lowering write concern to chase throughput and accidentally breaking durability promises.

### 4.1. Greatest value emerges when context changes

A good ADR never proclaims "Technology X is always best." It says:

> "Given workload W, dataset D, SLO S, operations team O, and evidence E at time T, Option X is acceptable; if assumption A shifts or threshold R trips, re-evaluate."

## 5. When should you write an ADR?

You do not need an ADR for every variable rename or minor index addition. Write one when a choice:

- Is hard to reverse or expensive to migrate away from.
- Spans multiple services or teams.
- Defines a source of truth or consistency boundary.
- Changes storage engines, partitioning, replication, or backups.
- Significantly impacts security, compliance, or cost.
- Carries multi-year operational risk.
- Involves multiple viable options with non-obvious trade-offs.

Worthwhile examples:

```text
ADR-001: Select authoritative database for Order Service.
ADR-002: Use transactional outbox to sync Search.
ADR-003: Partition key by tenant and time bucket.
ADR-004: Define durability tier for confirmed payments.
ADR-005: Move search read model off source onto search index.
```

Each ADR should address **one core decision**. If a single file tries to pick the database, message broker, UI framework, and auth provider, split them into linked ADRs.

## 6. Minimal structure of an ADR

```markdown
# ADR-012: Select Order Service Data Store

- Status: Proposed
- Date: 2026-11-14
- Decision owner:
- Approvers:
- Scope:
- Links: design, tests, risk register

## Context and Problem Statement

## Constraints and Mandatory Requirements

## Considered Options

## Evidence and Evidence Limitations

## Decision

## Positive and Negative Consequences

## Unproven Risks and Assumptions

## Rollout, Observability, and Rollback Plan

## Review Triggers

## Approval and Status History
```

No single ADR template is mandated everywhere. The outline above is a pragmatic checklist so critical data-engineering points are never dropped.

## 7. Name ADRs so people can actually find them

Good titles include both the **decision action and scope**:

```text
Good:
  Use MongoDB as Order Service source store in Region A
  Use conditional writes for inventory reservation invariants
  Restrict Redis to rebuildable caching only

Weak:
  Database
  NoSQL
  MongoDB evaluation
  Fast new technology
```

Avoid obscure internal codenames in titles. If a codename is needed, clarify it once and keep the business capability prominent.

### 7.1. Stable IDs and paths

Example:

```text
docs/adr/0012-order-source-database.md
```

Keep IDs immutable—never renumber an ADR just because status moves from `Proposed` to `Accepted`. Reference documents by durable IDs rather than ephemeral CI job URLs.

## 8. ADR status is part of the decision record

A typical lifecycle:

```mermaid
flowchart LR
    A["Draft"] --> B["Proposed"]
    B --> C["Accepted"]
    B --> D["Rejected"]
    C --> E["Superseded"]
    C --> F["Deprecated"]
    E --> G["New ADR"]
```

- **Draft:** incomplete, under active authoring.
- **Proposed:** decision recommended, awaiting review.
- **Accepted:** signed off by accountable authorities.
- **Rejected:** evaluated and declined; retained for historical context.
- **Superseded:** replaced by a newer ADR; must link directly to the successor.
- **Deprecated:** no longer recommended for new work, though legacy systems may remain on it.

### 8.1. Accepted does not mean rollout is complete

An accepted ADR may still be pre-implementation. Track status separately:

```text
Decision status: Accepted
Implementation status: Pilot / In progress / Complete
```

Provisioning a database cluster does not prove acceptance gates passed.

## 9. Define scope explicitly

Weak:

> "We choose NoSQL for the entire platform."

Clear:

> "Select a document store as the authoritative source for `Order` and `OrderLine` in the Java ordering service within the primary deployment region; excludes the payment ledger, session cache, full-text search, analytics warehouse, and user identity records."

Scope must state:

- Service and domain aggregates.
- Exact stored entities.
- Which store is the source of truth.
- Region, tenants, and tier.
- Read/write APIs.
- Event emitters and derived read models.
- Explicit **exclusions (out of scope)**.

### 9.1. Tight scope prevents unwarranted extrapolation

An ADR approving a document store for Orders must never be cited later as authorization to dump fraud graphs, recommendation vectors, or clickstream telemetry into the same store.

## 10. State the decision in one standalone paragraph

Structure:

> "We will use [architecture/technology] for [scope] following [data model and consistency principles], justified by [key verified evidence]. This decision holds under [assumptions/bounds]; [excluded scope] uses separate mechanisms."

Illustrative example:

> "Use MongoDB as the authoritative source for the Order aggregate, keyed by `tenantId + orderId`, protecting critical mutations via versioned/unique-key conditional writes per application protocol; serve Search separately via outbox projections. This decision excludes the payment ledger and full-history analytics, and production approval stays gated on passing security, restore, and load gates."

One crisp standalone paragraph lets reviewers grasp the core call without slogging through 40 pages—provided full evidence and limitations follow immediately after.

## 11. Writing context: problem first, technology second

Context should capture:

1. What users or customers need.
2. Business workflows and criticality.
3. Dominant data shapes and query paths.
4. Pain points in the current architecture.
5. Organizational and environmental constraints.
6. Timeline and decision boundaries.

Weak:

> "MongoDB is flexible, so it fits well."

Stronger:

> "Orders hold a variable number of line items, and most reads fetch an entire aggregate by key. Current flows mutate dozens of correlated attributes within one order lifecycle. Monthly reporting runs asynchronously, whereas payment confirmations demand strict concurrent state protection."

Good context clarifies *why* a candidate fits rather than treating a product name as the starting premise.

## 12. Define sources of truth before picking NoSQL

An architecture may span:

```text
Order API -> Order source
          -> Outbox events
          -> Kafka consumers
          -> Search index
          -> Redis cache
          -> Analytics store
```

The ADR must distinguish:

| Component | Role | Who Wins on Divergence? |
| --- | --- | --- |
| Order database | Authoritative Order state | Per business contract |
| Payment provider/ledger | Authoritative payment state | Provider/ledger reconciliation |
| Kafka/outbox | Durable change delivery per protocol | Source transaction/event provenance |
| Search | Derived projection | Rebuild from source/events |
| Redis | Temporary cache | Invalidate and refill |
| Analytics | Derived historical reporting | Backfill and reconcile |

Never grade Search's "transactional strength" as though it owned Orders when the architecture restricts Search strictly to a derived projection.

## 13. List business invariants ahead of feature checklists

Conditions that **must never break**:

```text
One idempotency key never creates two Orders.
Inventory reservations never exceed sellable stock.
Tenant A never reads or modifies Tenant B's Orders.
A CONFIRMED Order never reverts to DRAFT illegally.
Stale events never overwrite newer versions.
A charged payment is never re-charged after timeouts.
Deletes and revocations take effect per retention policy.
```

Tie every invariant to the **exact write path enforcing it**, instead of writing "database is ACID" and calling it done.

### 13.1. Invariants often span beyond one engine

Single-document atomicity does not protect side effects across an external payment API. You may need idempotency ledgers, transactional outboxes, sagas, or reconciliation. Document boundaries the database does not enforce on its own.

## 14. Separate hard constraints from nice-to-haves

Example matrix:

| ID | Priority | Requirement | Impact If Unmet |
| --- | --- | --- | --- |
| M01 | Must | Tenant isolation across all read/write paths | Security breach |
| M02 | Must | Idempotent Order creation | Duplicate orders/side effects |
| M03 | Must | Restore within RPO/RTO | Violates recovery SLA |
| M04 | Must | Supported Java runtime/driver | Violates operational policy |
| S01 | Should | Low-boilerplate tracing integration | Extra engineering work |
| S02 | Should | Lower projected TCO | Higher budget spend |
| C01 | Could | Intuitive admin console | Operator convenience |
| C02 | Could | Built-in vector search | Future optionality |

Never let nice admin UX offset a failing `Must`. Any `Must` lacking verified evidence stays **`UNKNOWN`**—never assume `PASS`.

## 15. Every mandatory requirement needs a verification condition

Template:

```yaml
id: M03
requirement: Recover source Orders within policy
scope: production-like cluster, primary region loss
scenario: isolated restore drill from approved backup/PITR
rpoSeconds: 300
rtoSeconds: 2700
measurement:
  recoveryPoint: authoritative durable watermark
  readyTime: application business-ready checks
acceptance:
  missingProtectedOrders: 0
  crossTenantViolations: 0
  actualRPOSeconds: at_most_300
  actualRTOSeconds: at_most_2700
evidence: E-RESTORE-01
```

All numbers are **illustrative acceptance targets**, not universal SLOs or achieved measurements. Whenever RPO permits bounded loss, explicitly define protected operations and recovery watermarks so assertions remain accurate.

## 16. Document real workloads instead of "high scale" slogans

Include:

- Current and projected data volume.
- Record/item counts and median/p95/p99 document sizes.
- Read/write QPS, peaks, bursts, and growth rates.
- Query shapes, pagination, sorting, and aggregations.
- Tenant count and skew distribution.
- Hot keys and hot partitions.
- TTL, deletes, and retention windows.
- Regional locality and cross-region access patterns.
- Per-operation consistency and durability needs.
- Concurrent mutation rates.
- Indexed queries vs. ad-hoc reads.

### 16.1. Illustrative workload matrix

| Query | Inputs | Hypothetical Load | Data Path | Constraints |
| --- | --- | ---: | --- | --- |
| Q1 Get Order | tenantId, orderId | 3,000 QPS | Source | p99 under SLO |
| Q2 Recent Orders | tenantId, status, cursor | 600 QPS | Source/index | Keyset pagination |
| Q3 Confirm Order | tenantId, orderId, version | 200 writes/s | Source | CAS/invariant |
| Q4 Customer Search | text, filters, tenant | 80 QPS | Search index | Freshness policy |
| Q5 Monthly Revenue | tenantId, month | 20 jobs/h | Async analytics | Must not slow Q1 |
| Q6 Delete Order | key, policy | Event-driven | Source + CDC | Tombstone propagation |

Numbers above are **hypothetical lesson examples**. Real ADRs link to measured telemetry or owner-backed forecasts.

## 17. Describe load distributions, not just averages

Example:

```text
Median tenant: 1,000 Orders
Top tenant: 8,000,000 Orders
Top 1% tenants: 55% traffic
One hot product receives 20% conditional updates
```

Uniform benchmarks yield clean p99 numbers while hiding how a giant tenant melts a shard key in production.

### 17.1. Why record assumptions?

If an ADR assumes "no single tenant exceeds 5% of total throughput," define a review trigger if one reaches 15%. Without writing assumptions down, nobody recognizes when the model breaks.

## 18. Define consistency contracts per workflow

Never slap "strong consistency" globally across every endpoint. Specify:

```text
Create Order:
  unique intent + conditional commit, result lookup after ambiguous ACK

Read Order after create:
  read-your-writes along confirmation flow

Search:
  eventual consistency, freshness per SLO

Analytics:
  asynchronous, accepts bounded lag per business deadline

Payment:
  external authority, idempotent reconciliation
```

Verify:

- Does atomicity cover one record, one partition, or multiple records?
- What read concern/consistency level applies?
- Which concurrency tests prove invariants?
- Do quorum/majority settings match the failure model?
- On commit timeouts, how do clients handle `UNKNOWN`?
- Which protocols coordinate cross-shard workflows?

**ADRs describe observable application behavior, not vendor buzzwords.**

## 19. Frame durability and failure models explicitly

Illustrative guarantee:

> "Writes acknowledged under durability class D remain intact after one data node is terminated and the cluster elects a new leader, within the tested topology."

Document explicitly:

- Database version and replica/cluster config.
- Write concern/quorum/journaling settings.
- Primary/follower roles.
- Fault scope: graceful stop, crash, network partition, disk loss, region loss.
- Scope of ACKs and `UNKNOWN` outcomes.
- Read path used to verify survival.
- Replay, rollback, and tombstone behavior.
- Guarantee of zero duplicate business effects.

Never cite "stopping one follower cleanly" as proof of "surviving a full region outage."

## 20. Separate availability, RPO, and RTO

Three distinct metrics:

- **Availability SLO:** fraction of valid requests succeeding within deadline per spec.
- **RPO:** maximum acceptable data loss measured backward from a recovery watermark.
- **RTO:** elapsed time to restore the application to defined service readiness.

Multi-AZ replication does not automatically guarantee a 45-minute restore. A backup job finishing at 10:10 may hold a recovery watermark from 10:00. ADRs must define **how RPO is measured**, never substituting backup completion timestamps.

### 20.1. Cite restore drill evidence

```text
E-RESTORE-2026-01
- Snapshot/backup ID:
- Logical recovery point:
- Restore target environment:
- Artifact/log completeness:
- Data invariants:
- Restore elapsed duration:
- Application readiness:
- Verdict:
```

Never mark `RESTORE PASS` merely because the database daemon started—account for indexes, app reads/writes, CDC, permissions, and consistency.

## 21. Security is never a footnote at the bottom

The ADR must address:

- Where tenant identity is verified.
- How every query/key enforces tenant scoping.
- Permissions of app/service principals vs. backup workers.
- TLS/auth/encryption and KMS key lifecycle.
- Access auditing and data exports.
- Cross-region copies and retention limits.
- Personal data erasure across source, backups, and projections.
- Secret rotation and emergency break-glass access.
- Vendor support access on managed tiers.

Legal and regulatory constraints require **authoritative citations and accountable owners**—never assume every organization falls under identical statutes.

### 21.1. A crucial security test

Seed two tenants sharing an identical `orderId`; issue reads/writes using Tenant A's credentials targeting B's ID, and verify B's state stays untouched while the API avoids leaking record existence where policy forbids it.

## 22. Admin and restore permissions are architectural decisions

Tight API IAM counts for little if an overly permissive backup bucket exposes the entire dataset.

Specify:

```text
Who may create snapshots?
Who may restore into which environment?
Who can decrypt backup artifacts?
Who approves deletion/retention exceptions?
How are these operations audited?
```

Never place raw secrets inside ADRs; reference policies and Vault/KMS identifiers governed by access control.

## 23. Data models belong alongside product choices

Choosing MongoDB, Cassandra, or DynamoDB requires more than a product name. Specify at minimum:

- Aggregate/document/item granularity.
- Primary or partition key.
- Clustering/sort keys.
- Secondary indexes/GSIs.
- Relationships and denormalized projections.
- Read/write access paths.
- TTL/delete semantics.
- Schema/serialization versioning.
- Required tenant authorization fields.
- Transaction boundaries.

### 23.1. Illustrative key strategy sketches

```text
Order identity:
  tenantId + orderId

MongoDB option:
  _id = encoded(tenantId, orderId)
  index for tenantId + status + createdAt

DynamoDB option:
  PK = TENANT#<tenant>
  SK = ORDER#<orderId>
  separate access path for recent orders if needed

Cassandra option:
  partition by tenant + bounded time bucket
  cluster by createdAt, orderId
```

These are **sketches to test**, not proven hotspot-immune production schemas. For massive tenants, partitioning solely by tenant can fail badly.

## 24. Analyze bounds on partition/shard keys

A partition key typically governs:

- Point-lookup speed.
- Range-scan and sort support.
- Hotspots under giant tenants.
- Cross-shard query fan-out.
- Future key mutability.
- Resharding and migration overhead.
- Per-tenant isolation and export/backup granularity.

A serious ADR states:

> "This key design was tested up to skew distribution T. If any tenant exceeds share X or partition size Y, run targeted benchmarks and evaluate bucketing or resharding."

Never promise "infinite horizontal scale" without skewed load testing.

## 25. Alternatives compared must be complete architectures

Realistic options look like:

```text
A. Keep existing PostgreSQL, optimize indexes and partitioning.
B. MongoDB as Order source, outbox + Search projection.
C. DynamoDB as Order source, GSI + reporting projection.
D. Cassandra for partition-oriented workload + analytics service.
```

Do not write:

```text
MongoDB has aggregation pipelines
Cassandra lacks Mongo aggregation pipelines
```

and declare Cassandra inferior. Give every candidate an appropriate data model achieving equivalent business outcomes.

### 25.1. Never eliminate baselines just for being old

"Do not adopt NoSQL yet" is an entirely valid option if an RDBMS already satisfies data shape, load, transactions, operations, and budget with lower risk.

## 26. Evaluate rejected options fairly

Example table:

| Option | Strengths for Workload | Trade-Offs / Limits to Verify | Conditional Assessment |
| --- | --- | --- | --- |
| PostgreSQL | Relational constraints, SQL, existing team skills | Workload-specific scaling and ops plan | Serious baseline |
| MongoDB | Document aggregates, flexible schemas, rich indexes | Shard targeting, write concern, tx scope | PoC on workload |
| DynamoDB | Managed key/item access, conditional APIs | Hot partitions, GSIs, metered pricing | PoC with key model |
| Cassandra | Partition-oriented read/write throughput | Data modeling, repair/tombstones, CL, on-call | Viable if ops ready |
| Redis | Ultra-low-latency KV/TTL | Persistence, memory, failover semantics | Better suited to cache |
| Elasticsearch/OpenSearch | Full-text relevance, faceting | Index freshness, authority role, shard recovery | Strong search read model |

Never award `PASS`/`FAIL` purely from textbook reputations—verify against the exact **version, tier, region, SDK, and configuration** you plan to run.

## 27. Rejections need testable reasons

Weak:

> "Rejected DynamoDB because it is awkward to use."

Clear:

> "DynamoDB with the candidate partition key concentrated hot-tenant writes beyond provisioned limits during PoC E-LOAD-04. No validated bucketing strategy could land within the release timeline, leaving workflow Q2 latency gates unmet."

Or:

> "Peak traffic cost remains unverified (`UNKNOWN`). Not rejected as `FAIL`, yet ineligible for production sign-off."

Keep a bright line between **disproven with evidence** and **lacking evidence**.

## 28. Evidence inventory: every key claim cites a source

Example register:

| ID | Claim | Evidence Source | Version / Date | Limitations |
| --- | --- | --- | --- | --- |
| E-01 | Java driver supported | Vendor support matrix | Exact version/date | Does not prove performance |
| E-02 | Query Q1 meets p99 | Load test artifact | Exact dataset/workload | Node failure untested |
| E-03 | Zero ACKed write loss in F1 | Fault test | Exact topology/config | Excludes disk corruption |
| E-04 | Restore meets RTO | Restore drill | Exact backup/version | Cross-region untested |
| E-05 | Tenant isolation | AuthZ negative tests | App + DB config | Admin export paths uncovered |
| E-06 | Projected TCO | Cost model | Pricing date, regions | Egress and growth variance |

This is an **inventory template**, not completed test results. Mark `PASS` only after real observations/artifacts exist.

### 28.1. Avoid ephemeral links

CI build logs expire in days. Store artifacts in durable repositories tagged with run IDs, checksums, and reproducible test summaries so ADRs stay intelligible two years later.

## 29. Distinguish four statement types

| Type | Example | How to Write It |
| --- | --- | --- |
| **Observed fact** | PoC ran 500 QPS at 87 ms p99 | Attach run ID, config, dataset |
| **Product contract** | API supports conditional puts | Cite exact version/tier docs |
| **Assumption** | Top tenant stays below 10% writes | Owner, confidence, trigger |
| **Prediction** | Traffic triples next year | Model and uncertainty bounds |
| **Opinion** | Console is intuitive | UX criteria and evaluators |

Never phrase forecasts like "will scale linearly" as observed facts.

### 29.1. Vendor docs do not prove your production metrics

Documentation confirms product capabilities, whereas p99, restore duration, and TCO depend on your workload, region, settings, and team operations. Both evidence types complement each other.

## 30. Record evidence confidence and age

Classification example:

```text
Confidence HIGH:
  Reproduced test under representative topology and data, independently corroborated.

Confidence MEDIUM:
  Official documentation plus scoped PoC; key failure scenarios still missing.

Confidence LOW:
  Sales pitch, early prototype, unverified forecast.
```

Metadata snippet:

```yaml
evidenceId: E-Q1-LOAD
observedAt: 2026-11-14
productVersion: illustrative-version
driverVersion: illustrative-driver
workloadProfile: workload-v3
sampleDurationMinutes: 45
confidence: medium
limitations:
  - no cross-region network conditions
  - no rolling upgrade during load
status: illustrative-not-an-actual-run
```

**Never fabricate test numbers and cite them as real evidence.** Educational examples must always stay clearly marked illustrative.

## 31. Tests themselves can mislead

An uncontrolled benchmark:

```text
10,000 records
1 tenant
uniform keys
single-node database
warm cache
no TLS
read-only operations
p50 only
```

proves nothing about serving:

```text
200 million records
2,000 tenants with skew
3 data nodes across zones
TLS + quorum
70% reads, 30% writes
p99 + failover
```

Keep test limitations right alongside results—never bury them at the end of an appendix.

## 32. PoC reproducibility: which configuration details must be saved?

Record:

- Dataset generator/version and seed.
- Query templates, parameters, skew, and read/write mix.
- Database/server/SDK versions.
- Replica/shard counts, placement, and storage classes.
- Index definitions, schemas, and TTL/retention rules.
- TLS/auth/consistency/write-concern settings.
- Connection pools, concurrency, timeouts, and retry policies.
- Load generator mode and offered vs. achieved load.
- Warm-up, measurement, and cleanup durations.
- Host/network topology, regions, and zones.
- Raw metrics, error/timeout counts, and run IDs.

Unreproducible tests may still flag warnings, but must carry lower confidence.

## 33. Never trade correctness for speed

Suppose an option hits 20 ms p99 yet lets two concurrent reservations deduct stock from the same version. Without a fix enforcing the invariant, it **fails** regardless of speed.

Decision logic:

\[
Eligible(c)=\bigwedge_{m\in Must} Pass(c,m)
\]

Optimize convenience and cost only afterward:

\[
Score(c)=\frac{\sum_i w_i s_i(c)}{\sum_i w_i}
\]

Any `FAIL` on a `Must` disqualifies the candidate before weighted scoring starts. Any `UNKNOWN` demands further testing or formal conditional sign-off—never silently promote it to `PASS`.

## 34. Acceptance gates must bind to a specific release scope

An ADR can accept staged readiness explicitly:

```text
Accepted for staging pilot.
Production rollout blocked until M01-M06 PASS.
```

This prevents confusing "leadership approved the direction" with "production safety is proven."

Example:

```text
Gate G1: Conditional update concurrency tests PASS
Gate G2: Tenant isolation negative tests PASS
Gate G3: N−1 p99 within SLO PASS
Gate G4: Restore drill under RPO/RTO PASS
Gate G5: SDK/JDK compatibility confirmed
```

Different gates can hold distinct owners—e.g. Security approves G2 while SRE approves G3–G4.

## 35. Capture latency, throughput, and good-event SLOs

Measure latency along the realistic **client-observed path**, including driver, network, queue wait, and contract retries.

Example SLO definition:

```text
Good Order lookup:
  authorized request,
  correct tenant record/version,
  response <= 120 ms,
  under target offered load,
  excludes only explicitly documented invalid requests.
```

Values here are illustrative only.

### 35.1. Never measure successful requests alone while dropping timeouts

During failover, reporting p99 solely over completed calls can paint a rosy chart while half of requests time out. ADRs must track good-event rates, failure rates, `UNKNOWN` outcomes, and offered load together.

### 35.2. Tail latency differs from median p50

A database with fast medians where big tenants routinely breach p99 can still fail interactive workflows.

## 36. Tie evidence strictly to the tested durability class

Engines offer multiple settings:

```text
Write acknowledgement:
  single replica
  quorum/majority
  journaled/committed
```

Benchmarking a weak ACK mode while planning stronger production durability leaves a validation gap. Conversely, disabling journaling to inflate benchmark numbers never satisfies production durability requirements.

Every test cited in an ADR must specify **exact configuration settings** plus limits around failover, rollbacks, and `UNKNOWN` outcomes.

## 37. Test source concurrency and idempotency

A PoC should exercise:

```text
T1: Two writers read version v7
T2: Both attempt conditional update
T3: Exactly one succeeds under CAS contract
T4: Other receives conflict, not silent overwrite
```

And for creation:

```text
Two requests same tenant + idempotency key
Both reach service at once
Only one business intent is committed
Retry/timeout does not create duplicate order
```

Never extrapolate correctness under concurrency from sequential tests alone.

### 37.1. Document transaction scope limits clearly

Single-item/document atomicity differs from multi-item ACID transactions, and neither spans external payment APIs. Call out boundaries the database cannot enforce alone.

## 38. Backups, PITR, and restore require separate evidence

Verify:

- Does the backup capture the full dataset, metadata, and logs?
- What consistency guarantee binds the recovery point?
- Does restore succeed after losing a node, zone, or region per the fault model?
- Are encryption keys accessible and valid?
- Do schemas, indexes, and permissions come back intact?
- From which watermark is RPO measured?
- Does RTO include service, cache, and Search recovery?
- How are external side effects post-recovery watermark reconciled?

A "backup job `SUCCESS`" screenshot proves capture completed per tool logs—**never a substitute for restore drills**.

## 39. Tie TCO directly to the chosen architecture

Multi-year TCO spans:

\[
TCO =
C_{\text{compute}}+
C_{\text{storage}}+
C_{\text{read/write}}+
C_{\text{replicas}}+
C_{\text{network}}+
C_{\text{backup}}+
C_{\text{ops}}+
C_{\text{support}}+
C_{\text{migration}}
\]

Also model data growth, hot keys, traffic bursts, compaction, index write amplification, retries, and restore bandwidth.

### 39.1. Never treat point-in-time price sheets as permanent truth

Record pricing sources, dates, tiers, regions, and assumptions. Rates, quotas, and managed features shift over time; set budget alerts when actuals or forecasts diverge.

## 40. Separate cost from risk

An option with low cloud instance bills that requires two engineers on 24/7 pager duty can carry higher total TCO and risk than a managed tier.

Risk table:

| Risk | Likelihood / Uncertainty | Impact | Mitigation |
| --- | --- | --- | --- |
| Hot partition | Insufficient data | p99 / availability | Skewed load test, bucketing plan |
| Restore misses RTO | Untested | Slow recovery | DR restore drill |
| Operator skill gap | Identified | Higher MTTR | Training, runbooks, support |
| CDC projection drift | Known failure modes | Stale/wrong search | Outbox and reconciliation |
| Vendor price hikes | Forecast uncertainty | Budget overrun | Cost alerts and exit plan |

Assign an owner and review date to every risk. Never fabricate numeric probabilities without empirical basis.

## 41. State limitations in active, unmistakable terms

Strong ADRs include a dedicated section:

> **What this decision does not guarantee**

Examples:

- Does not guarantee latency for unindexed ad-hoc queries.
- Does not guarantee cross-system atomicity spanning Order DB and payment gateways.
- Does not guarantee immediate Search visibility right after commit.
- Does not guarantee region-loss resilience if the PoC only killed one node.
- Does not guarantee costs at 10× scale when measured only at 2×.
- Does not authorize hosting a payment ledger in the same store without fresh transaction verification.
- Does not guarantee restore times above the tested dataset size.

**Explicit limitations strengthen an ADR** by preventing teams from stretching it beyond safe bounds.

## 42. When a limitation blocks production rollout

Example:

> "Current backup tooling has not yet been verified against a sharded cluster in our target deployment."

If backup/restore is a `Must`, this is not a passive footnote—it is a **blocking gate**. Record:

```text
Status: Proposed / Accepted for pilot
Production gate: BLOCKED
Required next action: E-RESTORE-02
Owner: SRE
```

Never sweep critical unknowns into "future improvements."

## 43. Anchor positive consequences to real scope

Examples:

- Single-key/indexed point lookups serve Order retrieval cleanly.
- Fields of one aggregate load in a single round trip.
- Clean path to scale Search independently via read models.
- Java SDK fits existing support policy.
- Cuts round trips/joins on the dominant access pattern.

Never write "better performance" without specifying the metric, mechanism, and tested boundaries.

### 43.1. Separate expected gains from verified outcomes

Record:

```text
Expected benefit:
  Cut Q1 network hops from 3 to 1.

Validated:
  End-to-end p99 on production-like data not yet measured.
```

Readers never mistake forecasts for measured facts.

## 44. Negative consequences are mandatory in ADRs

Trade-offs to include:

- Denormalization increases synchronization complexity.
- Ad-hoc analytics may require another store.
- Cross-shard transactions introduce limits and cost.
- Backups/PITR add storage and transfer bills.
- Driver retries and ambiguous commits require explicit Java logic.
- Changing shard keys later carries heavy migration cost.
- Managed tiers create vendor lock-in and pricing exposure.
- Self-hosted deployments demand ongoing on-call and upgrade labor.

Listing only upsides turns an ADR into a sales pitch rather than an engineering record.

## 45. Document explicit non-goals

Examples:

```text
Do not use the Order source as a full-text search engine.
Do not promote Redis caches into authoritative stores.
Do not migrate the payment ledger into the document DB.
Do not serve synchronous full-history ad-hoc analytics on this API.
Do not pursue multi-region active-active in this release.
```

Non-goals curb scope creep. If a non-goal later becomes a business `Must`, treat that shift as a **review trigger**.

## 46. Assign owners and tests to every assumption

Example table:

| ID | Assumption | Owner | Check | Trigger |
| --- | --- | --- | --- | --- |
| A1 | Max tenant < 10% write QPS | Product Analytics | Weekly skew report | Exceeds 15% over 7 days |
| A2 | Order aggregate < 256 KB | Data Platform | Size histogram | p99 crosses threshold |
| A3 | 5s search freshness suffices | Product | Workflow review | Real-time need emerges |
| A4 | Team retains on-call capacity | Engineering Manager | Quarterly review | Headcount drops or MTTR rises |
| A5 | Data residency stays in Region A | Legal/Security | Contract review | New market launches |
| A6 | 3-year cost fits cap | Finance/Platform | Monthly forecast | Forecast exceeds +25% |

**Illustrative thresholds** requiring organizational sign-off. Every trigger must prescribe concrete actions—not orphan alerts lacking owners.

## 47. Residual risk and formal acceptance

No system launches with zero residual risk. Document:

```text
Risk R03:
  Multi-region DR has not been tested end-to-end.

Impact:
  Region loss could exceed RTO target.

Current scope:
  Launch commits strictly to single-region node fault tolerance.

Owner:
  SRE lead.

Decision:
  Do not advertise regional failover prior to DR drill completion.
```

Rule: **never accept risks above your authority.** Security, correctness, or contractual `Must`s require authorized scope changes or blocking release.

## 48. Trace evidence back to exact code and configs

A `PASS` badge means little if nobody knows which binary ran.

Record:

```text
Application commit SHA
Database/driver version
Infrastructure configuration revision
Migration schema version
Workload generator version
Dataset manifest
Build/run ID
```

Months later, after Java, Spring Boot, SDKs, or cluster engines upgrade, maintainers immediately see where prior evidence expired.

## 49. Evidence ID patterns and links

Example catalog:

```text
E-DOC-001      Product support matrix, cached version
E-LOAD-001     Q1/Q2 benchmark artifacts
E-FAULT-001    Primary kill + retry report
E-CORRECT-001  Concurrency and tenant-isolation tests
E-RESTORE-001  PITR restore rehearsal
E-COST-001     Three-year TCO model
E-OPS-001      On-call and upgrade rehearsal
```

In real ADRs, resolve every ID to durable, accessible artifacts rather than plain text labels. Reference IDs inline right inside claims:

> "Q1 met latency targets under test load in E-LOAD-001; cross-region RTT was not included."

## 50. Complete sample ADR: header and metadata

The following section is a **hypothetical ADR template for learning structure**—not a default recommendation for any project or real benchmark telemetry.

```markdown
# ADR-012: Select Order Source Store for Multi-Tenant Java App

- Status: Proposed — production gates incomplete
- Decision owner: Order Platform Lead
- Reviewers: Security, SRE, Finance, Data Platform
- Scope: Order aggregate and OrderLine
- Excluded: Payment ledger, Search, Analytics, Session
- Date: 2026-11-14
- Target deployment: 1 primary region, 3 failure domains
- Decision horizon: 12–24 months
- Supersedes: none
```

### 50.1. Why stay `Proposed`?

This template holds zero executed test artifacts. Labeling an ADR `Accepted` while gates remain `UNKNOWN` is dishonest. Real proposals can state a **conditionally preferred option** and transition to `Accepted` only after formal sign-off.

## 51. Sample ADR — context and workload

```markdown
## Context

Order API persists an aggregate containing Order and OrderLines.
Primary paths:
- Q1: get order by tenantId, orderId.
- Q2: list recent orders by tenantId, status, cursor.
- Q3: confirm order when expectedVersion matches.
- Q4: create Order idempotently by operationId.

Payment ledger stays independent; Search and Analytics run as derived stores.

## Workload assumptions — not yet measured
- 50M Orders by forecast horizon end.
- 2,000 tenants, heavily skewed.
- 3,000 read QPS and 500 write QPS peak.
- 70% point lookups, 20% tenant range lists,
  10% conditional mutations.
- Aggregate p99 size under 256 KB — requires verification.
```

Pair context with traffic charts or forecast sources, tagging estimated numbers with owners and review schedules.

## 52. Sample ADR — mandatory requirements

```markdown
## Required outcomes

M01 — Zero duplicate Orders per operationId.
M02 — Zero cross-tenant reads or writes.
M03 — Confirm Order enforces conditional version checks.
M04 — Q1/Q2 meet good-event SLO at target load and N−1.
M05 — Meets approved RPO/RTO in restore drill.
M06 — Java SDK/JDK/TLS/topology compatibility verified.
M07 — Search projection supports replay and reconciliation.
M08 — TCO fits budget cap and data residency rules.

Every Must requires an Evidence ID; UNKNOWN never counts as PASS.
```

Business correctness derives from business needs, not chosen vendors. Back every `Must` with automated acceptance tests or verified support matrices.

## 53. Sample ADR — options considered

```markdown
## Options

A. Keep PostgreSQL with index/partition optimizations.
B. MongoDB document aggregate + outbox + Search.
C. DynamoDB key/item model + GSI/derived view.
D. Cassandra partitioned tables + event-driven projections.

Each option documents:
- data model and query execution path,
- consistency/durability settings,
- failure/recovery design,
- Java integration,
- 3-year cost model,
- migration/exit strategy.
```

Never list bare product names—spell out concrete designs solid enough to test.

## 54. Sample ADR — proposed decision and bounds

```markdown
## Proposed decision

Proceed with Option B for PoC: store Order aggregates
in a document store with tenant-scoped keys and queries;
enforce optimistic concurrency via conditional writes.
Isolate Search as an outbox/CDC read model with
automated reconciliation.

Do not use this store as the payment ledger.
Do not commit to multi-region active-active.
Block production launch until M01–M08 PASS.
```

This is a **proposal to run a structured pilot**, never a claim that "MongoDB won" without evidence.

### 54.1. Key limitations

- Document atomicity does not protect external side effects.
- An index tuned for Q1 does not handle arbitrary reporting.
- Healthy replica sets do not prove DR restore capability.
- Authoritative write commits do not guarantee Search caught up.

## 55. Sample ADR — evidence status tracker

| Gate | Required Evidence | Sample Status |
| --- | --- | --- |
| M01 idempotency | Concurrent and timeout-after-commit tests | UNKNOWN |
| M02 tenant isolation | API/DB negative test suite | UNKNOWN |
| M03 version guard | CAS integration tests | UNKNOWN |
| M04 latency | Representative load/N−1 report | UNKNOWN |
| M05 DR | Independent restore drill | UNKNOWN |
| M06 Java support | Official compatibility matrix | UNKNOWN |
| M07 projection replay | CDC fault/rebuild test | UNKNOWN |
| M08 cost/residency | TCO + Security review | UNKNOWN |

**This reflects honest pre-test tracking.** Real experiments may flip items to `FAIL` or `PASS`; update conclusions strictly from evidence rather than pre-judging results.

## 56. Sample ADR — experiments required

```text
E-01: Concurrent insert-only writes sharing operationId.
E-02: Competing Order confirmations against same expectedVersion (CAS check).
E-03: AuthZ negative tests with Tenant A probing Tenant B Orders.
E-04: Skewed Q1/Q2 benchmarks at realistic size with TLS on.
E-05: Force-stop a data node under live load and retries.
E-06: End-to-end backup/PITR restore to app-ready state.
E-07: CDC duplicate/reordering/lag and full Search rebuild.
E-08: Cost scenarios across base/peak/growth, N−1, and backups.
```

Define preconditions, workload, topology, pass criteria, abort guards, raw artifacts, owners, and run dates for each experiment.

## 57. Sample ADR — consequences and risks

```markdown
## Expected benefits
- Aggregate-centric single-lookup read path for Q1.
- Flexible schema evolution inside contract bounds.
- Search projections isolated from Order source.

## Costs and limitations
- Demands outbox/CDC/reconciliation pipelines.
- Requires ongoing index and shard-hotspot management.
- Derived stores operate with eventual freshness.
- Team must master write concerns, retries, backup/restore.
- Cross-shard transactions incur explicit scope limits and cost.

## Unresolved risks
- R01: Tenant skew creates hot shards.
- R02: DR workflow misses RTO.
- R03: Schema growth pressures document size limits.
- R04: CDC replays introduce stale projection windows.
```

Do not erase a risk just because one PoC passed—mitigated risks often remain permanent operational bounds.

## 58. Sample ADR — conditional rollout

```markdown
## Rollout plan

Phase 1: Prototype data model and conditional writes.
Phase 2: Execute M01–M08 PoC; audit artifacts and evidence.
Phase 3: Tenant-scoped canary reads without switching write authority.
Phase 4: Controlled write-authority cutover with write fencing.
Phase 5: Parity verification and rollback window; retire old path
         after reconciliation and DR verification.

Production gate:
  Security + SRE + Domain owner sign-offs
  and verified PASS evidence for every Must.
```

Greenfield systems skip legacy backfill/CDC steps, while live migrations require full backfill, CDC handoff, and data-aware rollback plans.

## 59. Sample ADR — review triggers

```markdown
## Review triggers

T01 — Q1/Q2 p99 breaches SLO across multiple windows.
T02 — Top tenant traffic exceeds tested limits.
T03 — Aggregate p99 size approaches safety limits.
T04 — New synchronous ad-hoc/analytics query demand emerges.
T05 — Restore drill misses RTO or actual RPO breaches policy.
T06 — Projected TCO exceeds approved budget.
T07 — Java runtime/driver/server hits EOL support boundaries.
T08 — Data residency rules or regional contracts change.
T09 — Team loses adequate on-call staffing.
T10 — Multi-region active write consistency becomes mandatory.

Action:
  When a trigger fires, the owner opens a review issue,
  gathers fresh telemetry, and decides whether to keep, tune,
  or replace the ADR. Never auto-swap databases on an alert.
```

Real ADRs bind concrete numeric thresholds and observation windows to each trigger.

## 60. Event-driven triggers vs. calendar reviews

**Periodic calendar review:**

> "Quarterly check of assumptions, cloud spend, support lifecycles, and incident trends."

**Event-driven review trigger:**

> "When any single tenant exceeds 15% of offered writes for seven consecutive days, review partitioning strategy."

Both serve a role: scheduled reviews catch slow drift, while event triggers catch broken assumptions immediately without waiting for next quarter.

### 60.1. Never thrash architecture over brief spikes

Short load-test bursts or telemetry glitches do not signal structural shifts. Define window durations, exclusion rules, and triage owners cleanly.

## 61. Writing actionable review triggers

Include:

```text
Trigger ID
Signal / telemetry source
Threshold and observation window
Scope (tenant, region, API, dataset)
Owner
Evidence required
Expected action
Review deadline
```

Example:

```yaml
triggerId: T-HOT-TENANT
signal: share_of_offered_write_requests
scope: one tenant, primary region
threshold: greater_than_15_percent
window: rolling_7_days
owner: data-platform-lead
action:
  - reproduce skewed load test
  - inspect partition heat and p99
  - assess key bucketing or tenant isolation
reviewDeadlineBusinessDays: 10
```

This is an **illustrative threshold**, not a universal constant across all NoSQL products.

## 62. Core trigger categories for NoSQL decisions

| Category | Example Signal | Review Focus |
| --- | --- | --- |
| Workload | QPS/growth/skew exceeds forecast | Sharding, indexes, capacity |
| Correctness | Lost updates, duplicates, stale reads | Protocol, transaction scope |
| Reliability | Slow failover, RPO/RTO miss | Replication, backups, DR |
| Security | Cross-tenant incident, auth shift | Isolation, IAM, data model |
| Compliance | Residency/retention mandate shifts | Region topology, backup design |
| Economics | TCO exceeds budget ceiling | Sizing, tiers, engine mix |
| Product capabilities | Key native feature ships or retires | Re-evaluate workarounds |
| Organization | Skill gaps or on-call attrition | Managed services, support |
| Software lifecycle | JDK/driver/engine hits EOL | Upgrade or replacement |
| Data shape | Document bloat or graph growth | Schema redesign |
| Access patterns | New search or analytics needs | Dedicated read models |
| External vendors | Pricing spikes or support drops | Execute exit strategy |

An ADR does not need 50 triggers—pick the high-leverage signals capable of **invalidating the original conclusion**.

## 63. Three outcomes when a trigger fires

1. **Keep the decision:** fresh telemetry confirms fit; update capacity targets or docs.
2. **Adapt within the current choice:** adjust indexes, shard keys, caching, read models, quotas, or replication.
3. **Supersede the decision:** migrate engines, split services, move authorities, or revert to baseline.

Do not equate "trigger a review" with "immediate migration"—database migrations carry heavy data risk, cost, and downtime, making them a deliberate resort.

## 64. Reversal cost: reversibility analysis

Classification:

| Change Level | Examples | Reversal Difficulty |
| --- | --- | --- |
| Configuration | Pool size, retry budgets | Usually low, with validation |
| Index | Add index, tweak query | Moderate build/cost impact |
| Data model | Embed ↔ reference | High, needs backfill/validation |
| Partition/shard key | Re-partition full dataset | High, risks downtime |
| Database engine | MongoDB → DynamoDB | Very high, semantics/migration |
| Source of truth | Move Order authority | Very high, needs fencing/reconcile |

ADRs should spell out reversal costs, realistic exit paths, and which canonical source formats/IDs stay preserved for future migrations.

## 65. Migration plans are consequences, not optional afterthoughts

If data must move:

```text
Expand schema/driver support
  -> Snapshot/backfill
  -> CDC catch-up
  -> Semantic verification
  -> Canary reads
  -> Writer fencing and cutover
  -> Reconciliation/rollback window
  -> Contract old path
```

Specify:

- Type/key/relationship mappings.
- CDC checkpoints and source versions.
- Delete and tombstone propagation.
- Mapping ledgers and idempotency.
- RPO/RTO during cutover.
- Test vs. production data boundaries.
- Old-source read-only posture after target writes begin.
- Exact conditions allowing or blocking rollback.

Never write "rollback by reverting config" once live writes land solely on the target without reverse sync.

## 66. Canaries and rollbacks must be instrumented

For example, route 1% of tenants, then 5%, then 25% based on risk (illustrative progression).

Monitor:

```text
semantic_mismatch
cross_tenant_violations
duplicate_business_effects
read/write p95/p99
unknown_write_outcomes
CDC and projection lag
data reconciliation backlog
restore/rollback readiness
```

**Canaries prove nothing about correctness if you only check HTTP 200 status.** Compare against authoritative reads, independent operation IDs, and business invariants.

## 67. Decisions require operational ownership

Ownership summary:

```text
Service owner: Order Team
Database platform owner: Data Platform
Security reviewer: Security
Recovery owner: SRE
Cost owner: Engineering + Finance
Review trigger owner: Architecture Council or domain lead
```

Skip bloated RACI spreadsheets if unneeded, yet explicitly assign who:

- Accepts residual risk.
- Approves changing a `Must`.
- Carries on-call pagers.
- Runs restore drills.
- Leads reviews when triggers fire.
- Signs off on superseding ADRs.

Never mark an ADR complete with blank `owner` fields.

## 68. Consensus does not mean everyone loves the choice

Constructive governance workflow:

1. Author frames problem, bounds, and options cleanly.
2. Security, SRE, and domain experts review `Must` gates in their domains.
3. Counterarguments are logged alongside supporting evidence.
4. Decision owner makes the call and records authorized risk acceptance.
5. Substantive dissent stays preserved in the record rather than deleted.
6. Review triggers and post-launch telemetry validate outcomes over time.

**Do not turn ADRs into endless debate loops.** Aim for accountable, evidence-backed decisions—not unanimous applause.

## 69. Never rewrite history silently

When a major incident invalidates an accepted ADR:

- Record new incident findings and evidence.
- Re-open a formal review referencing the old ADR.
- Author a new ADR grounded in updated context.
- Mark the old ADR `Superseded by ADR-0XYZ`.
- Leave original assumptions and conclusions intact for auditability.
- Link forward migration and rollback plans.

Only fix typos or minor metadata per governance—never retroactively edit historical rationale to make past authors look prescient.

## 70. Lifecycle diagram of evidence and decisions

```mermaid
flowchart TD
    A["Business question"] --> B["Architecture options"]
    B --> C["Measurable Must gates"]
    C --> D["Docs, PoC, load/fault/restore evidence"]
    D --> E{"Musts proven?"}
    E -->|No| F["Fail or hold for experiments"]
    E -->|Yes| G["Trade-offs, TCO, risks and owners"]
    G --> H["ADR accepted with scope"]
    H --> I["Implementation and observability"]
    I --> J{"Review trigger?"}
    J -->|No| K["Periodic assumption review"]
    J -->|Yes| L["Collect new evidence"]
    L --> M{"Keep, adapt or supersede?"}
    M --> I
    M --> N["New ADR and migration plan"]
```

This highlights two feedback loops: the **initial decision loop** and the **post-launch learning loop**.

## 71. Java: modeling evidence instead of bare scores

Structured ADR tracking models:

```java
enum Importance {
    MUST, SHOULD, COULD
}

enum EvidenceStatus {
    PASS, FAIL, UNKNOWN, NOT_APPLICABLE
}

record Criterion(
    String id,
    Importance importance,
    String measurableOutcome,
    int weight
) {}

record Evidence(
    String criterionId,
    String artifactId,
    EvidenceStatus status,
    String testedVersion,
    String limitations
) {}
```

This models objects in memory only, without file I/O or database persistence. Crucially, `EvidenceStatus.UNKNOWN` never defaults to `PASS`.

## 72. Java: enforcing eligibility ahead of utility scoring

```java
import java.util.*;

public final class DecisionGate {
    public record GateResult(
        boolean eligible,
        Set<String> notProvenMustIds
    ) {}

    public static GateResult evaluate(
            List<Criterion> criteria,
            Map<String, Evidence> evidence) {

        Set<String> unproven = new LinkedHashSet<>();

        for (Criterion c : criteria) {
            if (c.importance() != Importance.MUST) {
                continue;
            }

            Evidence e = evidence.get(c.id());

            if (e == null || e.status() != EvidenceStatus.PASS
                    || !e.criterionId().equals(c.id())
                    || e.artifactId() == null
                    || e.artifactId().isBlank()) {
                unproven.add(c.id());
            }
        }

        return new GateResult(
            unproven.isEmpty(),
            Collections.unmodifiableSet(unproven)
        );
    }
}
```

This is a **minimum programmatic guard**, not full verification: `artifactId` could be spoofed, runs go stale, and human approver checks are missing. Real systems pair artifacts with provenance, owners, timestamps, versions, and independent verification.

### 72.1. Why never score `Must` items?

A candidate scoring 5/5 on every convenience feature that still fails tenant isolation must stay ineligible. Apply scores solely to `Should`/`Could` criteria after every `Must` passes.

## 73. JUnit: nice features cannot make up for missing evidence

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;
import java.util.Map;

class DecisionGateTest {
    @Test
    void unknownMustBlocksSelection() {
        var criteria = List.of(
            new Criterion(
                "RPO_RTO", Importance.MUST,
                "Restore within policy", 0),
            new Criterion(
                "ADMIN_UI", Importance.COULD,
                "Convenient console", 5)
        );

        var evidence = Map.of(
            "RPO_RTO", new Evidence(
                "RPO_RTO", "E-RESTORE-PENDING",
                EvidenceStatus.UNKNOWN,
                "example-version", "Not rehearsed"),
            "ADMIN_UI", new Evidence(
                "ADMIN_UI", "E-DEMO-01",
                EvidenceStatus.PASS,
                "example-version", "Demo only")
        );

        var result = DecisionGate.evaluate(criteria, evidence);

        assertFalse(result.eligible());
        assertTrue(result.notProvenMustIds()
            .contains("RPO_RTO"));
    }

    @Test
    void missingArtifactCannotBeMustPass() {
        var criteria = List.of(
            new Criterion(
                "AUTHZ", Importance.MUST,
                "No cross-tenant access", 0)
        );

        var evidence = Map.of(
            "AUTHZ", new Evidence(
                "AUTHZ", "",
                EvidenceStatus.PASS,
                "example-version", "No report")
        );

        assertFalse(DecisionGate.evaluate(
            criteria, evidence).eligible());
    }
}
```

Within a real module, `Criterion`, `Evidence`, `Importance`, and `EvidenceStatus` live together in the same package. The tests reinforce the rule: **never treat unverified criteria as passing**.

## 74. YAML manifests enable automated checks for required ADR fields

Structured metadata alongside Markdown ADRs:

```yaml
id: ADR-012
title: Order source database
decisionStatus: Proposed
implementationStatus: POC
owners:
  decision: OrderPlatformLead
  security: SecurityLead
  recovery: SRELead
scope:
  include: [Order, OrderLine]
  exclude: [PaymentLedger, SearchIndex, SessionCache]
requirements:
  - id: M01
    type: MUST
    status: UNKNOWN
    evidence: E-CONCURRENCY-01
  - id: M02
    type: MUST
    status: UNKNOWN
    evidence: E-AUTHZ-01
risks:
  - id: R01
    title: Hot tenant
    owner: DataPlatformLead
review:
  periodic: quarterly
  triggerIds: [T-HOT-TENANT, T-RTO, T-COST]
supersededBy: null
```

This is **illustrative data**, not a file to create in this exercise. CI checks can catch missing owners, evidence IDs, or triggers automatically—though automated linters never replace engineering judgment on test rigor.

## 75. Review triggers never mutate production automatically

Suppose telemetry shows the top tenant breaching its threshold. Sound workflow:

```text
Alert -> Review issue -> Evidence collection
      -> Decision: keep / tune / redesign
      -> New plan and approval
      -> Controlled rollout
```

Avoid:

```text
If tenant QPS > threshold:
  automatically change partition key
```

Changing a partition key entails migrating data, rebuilding routing/indexes, replaying CDC, and planning rollbacks. Triggers **initiate investigation**, not automated schema surgery.

## 76. Writing crisp, testable objections

Weak objection:

> "Cassandra is way too hard to use."

Constructive objection:

> "Our team currently lacks operators experienced in cluster repairs and has not executed restore drills at target scale. Given launch deadlines, self-managed Cassandra sits at `UNKNOWN` for RTO and operational gates M05/M06, making it ineligible for immediate production sign-off."

Weak objection:

> "DynamoDB is definitely too expensive."

Clearer:

> "The cost model omits GSI write amplification, burst requests, and PITR backup retention. Run E-COST-02 before concluding TCO."

Writing objections this way turns vague skepticism into verifiable tests.

## 77. Common ADR anti-patterns

| Anti-Pattern | Consequence | Remedy |
| --- | --- | --- |
| Writing only "chose X" | Rationale vanishes | Context + evidence |
| Copying marketing slides | Unsubstantiated claims | Workload-specific PoC |
| Omitting sources of truth | Confusion over authoritative data | Data ownership map |
| No alternatives compared | Anchoring bias | Include solid baselines |
| Dropping RDBMS just to use NoSQL | Tech-driven bias | Business outcomes first |
| Saying "great performance" | Undefined load bounds | p99 + QPS + dataset + skew |
| Citing p50 averages | Hides tail pain | Good-event SLOs |
| Scoring over a failed `Must` | Ships critical defects | Enforce hard gates first |
| Treating `UNKNOWN` as `PASS` | Blind approvals | Track evidence gaps |
| Writing "ACID" without scope | Broken tx assumptions | Scope/isolation/failure bounds |
| Equating replication with durability | Silent ACK loss | Fault-model testing |
| Having backups = DR done | Untested restores fail | Restore drills |
| Omitting data residency | Compliance violations | Security/legal review |
| Counting instance price only | Distorted TCO | Add indexes, ops, egress |
| Assessing engine in isolation | Misses CDC/Search spend | Whole-solution TCO |
| Ignoring Java SDK compatibility | Late integration surprises | Runtime/driver matrix |
| Single-node PoCs | Misses failover dynamics | Production-like topology |
| Omitting benchmark configs | Unreproducible results | Immutable run manifests |
| Grading roadmap futures as `PASS` | Relies on vaporware | Current-version evidence |
| Omitting limitations | Misapplied architecture | Explicit non-guarantees |
| Blank owner fields | Triggers ignored | RACI / review ownership |
| Zero review triggers | Stale architecture forever | Thresholds and actions |
| Vague triggers | Never acted upon | Signal / window / owner |
| Alert-only triggers | Unclear response | Defined remediation paths |
| Marking everything `Must` | Analysis paralysis | Prioritize business impact |
| Double-counting criteria | Skewed weights | Deduplicate criteria |
| Listing pros without cons | Looks like vendor hype | Balanced consequences |
| Missing rollback plans | Risky cutovers | Fencing and reverse sync |
| Silently editing accepted ADRs | Destroys audit trail | Superseding ADRs |
| Undated/unversioned evidence | Stale claims linger | Version and date metadata |
| Disconnected postmortems | Repeat mistakes | Incident-to-ADR feedback loop |
| 40-page ADR lacking summary | Unreadable | Standalone summary paragraph |
| Bundling unrelated choices | Tangled scope | One core decision per ADR |
| Accepted = deployed | Status confusion | Separate approval vs. rollout |

## 78. Pre-approval ADR checklist

- [ ] Clear ID, title, date, status, and owners.
- [ ] Standalone, quotable decision paragraph.
- [ ] Explicit in-scope and out-of-scope bounds.
- [ ] Accurate workflows and sources of truth.
- [ ] Workload covers query shapes, data size, skew, and growth.
- [ ] Every `Must` lists an owner, test condition, and evidence status.
- [ ] Correctness and tenant-isolation invariants defined.
- [ ] Consistency and durability anchored per operation and fault model.
- [ ] RPO/RTO specify measurement watermarks and restore playbooks.
- [ ] Alternatives evaluated fairly.
- [ ] Existing system / RDBMS baseline included where appropriate.
- [ ] Candidate schemas, partition keys, and indexes tested.
- [ ] Java SDK/JDK/TLS/auth/topology compatibility documented.
- [ ] Evidence carries IDs, versions, dates, and scope.
- [ ] PoCs specify exact workload, topology, and settings.
- [ ] Untested requirements remain `UNKNOWN`.
- [ ] Marketing claims never masquerade as production benchmarks.
- [ ] Fault, concurrency, and backup/restore evidence included where needed.
- [ ] Positive, negative, and residual risk consequences recorded.
- [ ] Dedicated "what is not guaranteed" section included.
- [ ] TCO includes sidecar stores, backups, egress, support, and operations.
- [ ] Security/compliance owners signed off on scope.
- [ ] Rollout/canary, rollback, and exit/migration plans attached.
- [ ] Unproven `Must`s clearly marked as production blockers.
- [ ] Review triggers include signal, threshold, window, owner, and action.
- [ ] Periodic assumption review cadence scheduled.
- [ ] Clear response protocol when triggers fire.
- [ ] Review history, approvals, and superseding links maintained.
- [ ] New readers grasp the decision without attending past meetings.
- [ ] Zero raw secrets or sensitive credentials inside ADR text.

## 79. Hands-on exercises

### Exercise 1 — Rewrite a vague decision statement

A team wrote only: "We use NoSQL because it's fast."

**Task:** Rewrite into a properly scoped decision citing workload and required evidence.

**Hint:** Specify query shapes, load rates, p99 targets, and mandatory invariants.

### Exercise 2 — ADR vs. design document

An 80-page doc details Java classes, indexes, and endpoints yet never states which storage option was picked or why.

**Question:** Which core ADR functions are missing?

**Hint:** Conclusion, rationale, alternatives, and consequences.

### Exercise 3 — Context framing

An Order app runs 95% key lookups and 5% multi-tenant reports.

**Task:** Write the context and explain how reporting is handled.

**Hint:** Isolate critical transactions from analytics rather than forcing one store to optimize both.

### Exercise 4 — Source of truth

The stack has a MongoDB source, Redis cache, and Search index.

**Question:** What must the ADR specify when the three diverge?

**Hint:** Authoritative ownership, reconciliation, and freshness budgets.

### Exercise 5 — `UNKNOWN` `Must` gates

No restore drill has run yet, though the vendor advertises snapshot support.

**Question:** If RTO is a `Must`, what status applies?

**Hint:** `UNKNOWN`; snapshot docs never prove restore times.

### Exercise 6 — Unversioned evidence

A p99 chart omits database and driver versions.

**Question:** Can it approve production rollout?

**Hint:** Low confidence; attach reproducible run metadata first.

### Exercise 7 — Undersized PoC data

The PoC seeded 5,000 rows while production forecasts 100M rows with steep tenant skew.

**Question:** What is the limitation of this evidence?

**Hint:** Unproven query, index, and partition performance at target scale.

### Exercise 8 — Measuring RPO

A backup job completes at 10:15 carrying a 10:00 logical watermark, and failure strikes at 10:20.

**Question:** Without PITR past the watermark, what is the realistic maximum data-loss window?

**Hint:** Roughly 20 minutes, not 5 minutes.

### Exercise 9 — Atomicity boundaries

Workflows coordinate Order DB mutations and external payment calls.

**Question:** Does a MongoDB multi-document transaction guarantee exactly-once external payment charges?

**Hint:** No; require idempotency keys, outboxes, and reconciliation.

### Exercise 10 — Respecting scope

An ADR approves Redis for session caching.

**Question:** Can that ADR justify using Redis as the payment ledger?

**Hint:** No; scope and durability requirements differ completely.

### Exercise 11 — RDBMS baseline

Production already runs stably on PostgreSQL, yet engineers want NoSQL.

**Question:** Which baseline alternative must appear in the ADR?

**Hint:** Keeping and tuning PostgreSQL.

### Exercise 12 — Hot-key exposure

One tenant generates 45% of traffic, while the PoC used uniform keys.

**Task:** Specify the missing test and a matching review trigger.

**Hint:** Skewed load test plus a hot-tenant/partition threshold trigger.

### Exercise 13 — Concurrency validation

Two threads attempt to confirm Order version 7 simultaneously.

**Question:** What evidence supports the decision when invariants allow at most one transition?

**Hint:** Conditional write/CAS race tests with authoritative read-back checks.

### Exercise 14 — Availability measurement

The DB cluster dashboard glows green while the Order write API times out after 40 seconds.

**Question:** Can you mark the availability SLO `PASS`?

**Hint:** No, if SLOs track client-observed good events.

### Exercise 15 — Evidence quality

Candidate A presents vendor slides; Candidate B ran a real restore drill.

**Question:** Do both pieces carry equal confidence?

**Hint:** No; distinguish documentation from empirical tests.

### Exercise 16 — Java SDK alignment

Vendor docs certify Java 17 while your app runs Java 21.

**Question:** Can you automatically check off compatibility as `PASS`?

**Hint:** Verify official support matrices and run tests on the actual runtime and driver.

### Exercise 17 — Incomplete cost models

Cost estimates omit replicas, egress, Search indexing, and on-call labor.

**Question:** Is TCO verified?

**Hint:** No; model base, peak, growth, and failure scenarios completely.

### Exercise 18 — Explicit boundaries

PoC tested single-node failure, yet the ADR promises surviving a full region outage.

**Question:** How should the ADR be corrected?

**Hint:** Disclose untested region failover and gate regional claims on a proper DR test.

### Exercise 19 — Non-goals turning mandatory

An old ADR ruled out ad-hoc analytics; product now requires real-time dashboards.

**Question:** Does this constitute a review trigger?

**Hint:** Yes; evaluate adding read models or revisiting architecture.

### Exercise 20 — Actionable triggers

Statement: "Review if the system gets slow."

**Task:** Rewrite with signal, threshold, window, owner, and action.

**Hint:** Per-tenant/load Q1 p99 over defined windows triggering capacity investigation.

### Exercise 21 — Triggers are not auto-migrations

A top tenant crosses its traffic threshold.

**Question:** What is the first step?

**Hint:** Gather evidence, check partition heat and models, then decide whether to keep, tune, or redesign.

### Exercise 22 — Status discipline

A Proposed ADR passes staging PoC review while Security review stays pending.

**Question:** Can you mark it `Accepted for production`?

**Hint:** No; separate pilot approval from production gates.

### Exercise 23 — Honest superseding

An outage reveals a flawed core assumption.

**Question:** Should you edit the old ADR to say "we anticipated this risk all along"?

**Hint:** No; keep historical text intact and publish a new superseding ADR.

### Exercise 24 — Stale evidence

The PoC benchmarked an older MongoDB release while production upgraded major versions.

**Question:** What must happen next?

**Hint:** Re-verify compatibility and re-run tests sensitive to engine behavior shifts.

### Exercise 25 — Backup residency

Backups store replicas outside contractually approved regions even though the live DB stays compliant.

**Question:** Is this a blocker?

**Hint:** Yes; copies, logs, and backups fall within data residency boundaries.

### Exercise 26 — Scores vs. hard gates

Option A scores 95/100 utility yet fails cross-tenant isolation; Option B scores 75/100 and passes every `Must`.

**Question:** Which is eligible?

**Hint:** Only B (assuming zero `UNKNOWN` `Must`s); high scores never excuse security failures.

### Exercise 27 — Enforcing artifact integrity in Java

`DecisionGate` receives `EvidenceStatus.PASS` with `artifactId=""`.

**Question:** Should it return `eligible = true`?

**Hint:** No under the guard logic; empty evidence links fail validation.

### Exercise 28 — Designing exit hooks upfront

A NoSQL store uses randomly generated keys and heavy denormalization across tables.

**Question:** Which metadata and identifiers make future migration feasible?

**Hint:** Stable business IDs, key mappings, schema versions, CDC feeds, and provenance.

### Exercise 29 — Calendar vs. event triggers

A team reviews ADRs solely every December.

**Question:** What happens if restore RTO breaks in March?

**Hint:** Immediate event-driven triggers are essential; annual calendars miss urgent drift.

### Exercise 30 — Authoring a full Java-app NoSQL ADR

A SaaS product spans:

```text
Order source:
  60M documents, high tenant skew
  point lookups, conditional confirmation
  source requires recoverable data

Session cache:
  100,000 reads/s peak
  30-minute TTL
  rebuildable via re-auth

Product Search:
  full-text + facets + tenant filters
  5-second freshness after source commit
```

Candidates: PostgreSQL baseline, MongoDB, DynamoDB, Cassandra, Redis, Elasticsearch/OpenSearch, and hybrid combinations.

**Requirements:**

1. Set ADR ID, title, status, owners, and scope.
2. Diagram authoritative sources vs. derived stores.
3. Define at least eight `Must`s and four `Should`s, each paired with an acceptance test.
4. Specify exact query paths and realistic skewed load profiles.
5. Propose at least three complete candidate architectures (not bare product names).
6. Build a `PASS`/`FAIL`/`UNKNOWN` hard-gate tracker with Evidence IDs.
7. Design PoCs covering consistency, concurrency, faults, p99, skew, and restore.
8. Write a conditional decision matrix listing unverified gaps.
9. Model 3-year TCO across base, peak, growth, and failure cases.
10. List explicitly what cannot be concluded from the PoC.
11. Plan rollout, canaries, backfill/CDC, and rollback.
12. Define at least eight review triggers with owners, thresholds, and actions.
13. Distinguish decision acceptance from implementation completion.
14. State conditions requiring a superseding ADR.
15. Summarize the final decision in one quotable standalone paragraph.

**Hint:** A system often needs **separate stores for Order authority, session cache, and Search projections**. Lead with evidence and data boundaries rather than product feature checklists.

## 80. References and further reading

The references below explain ADR patterns and engine capabilities, yet **never substitute for empirical tests in your own environment**:

- Michael Nygard, *Documenting Architecture Decisions*: https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions
- ADR examples and templates: https://adr.github.io/
- AWS Well-Architected Framework: https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html
- Google SRE Workbook: https://sre.google/workbook/
- MongoDB documentation: https://www.mongodb.com/docs/manual/
- MongoDB Java Sync Driver: https://www.mongodb.com/docs/drivers/java/sync/current/
- Apache Cassandra documentation: https://cassandra.apache.org/doc/latest/
- Redis documentation: https://redis.io/docs/latest/
- Amazon DynamoDB Developer Guide: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html
- Elasticsearch documentation: https://www.elastic.co/docs/
- OpenSearch documentation: https://docs.opensearch.org/
- Neo4j documentation: https://neo4j.com/docs/
- PostgreSQL documentation: https://www.postgresql.org/docs/current/
- OpenTelemetry Java: https://opentelemetry.io/docs/languages/java/
- RFC 2119 / RFC 8174 on requirement level keywords in specifications: https://www.rfc-editor.org/rfc/rfc2119 and https://www.rfc-editor.org/rfc/rfc8174
- OWASP Authorization Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html

Within project ADRs, bind documentation citations to **exact versions, dates, tiers, regions, and deployment topologies**. Managed-service capabilities do not exist identically in self-hosted or older builds, and vendor benchmark claims never prove SLO compliance for your Java application.

## 81. Conclusion

**Strong architecture records state more than *what* technology was chosen—they prove *why* it fits a bounded context using verifiable evidence.** A NoSQL ADR must spell out business invariants, data ownership, access patterns, consistency/durability contracts, RPO/RTO targets, deployment topology, and operational readiness while fairly evaluating alternatives—including keeping an existing RDBMS.

To keep decisions verifiable, translate mandatory needs into **hard gates with explicit acceptance criteria, owners, and Evidence IDs**, track `PASS`/`FAIL`/`UNKNOWN` honestly, capture exact PoC workloads/configs/versions, and separate measurements from assumptions. Only then weigh trade-offs and TCO while openly stating **what the decision does not guarantee**. No convenience score, feature checklist, or roadmap promise ever substitutes for data correctness and recoverability.

Above all, **an ADR is never a permanent verdict**. Attach explicit review triggers: whenever query shapes, tenant skew, p99, restore duration, costs, security mandates, Java SDKs, or team operations shift, reopen the decision with fresh telemetry. When replacing a choice, preserve old ADR history and author a superseding ADR complete with migration and rollback plans. **Resilient architecture is not architecture that never changes—it is architecture that can be explained, verified, and adapted at the right moment.**
