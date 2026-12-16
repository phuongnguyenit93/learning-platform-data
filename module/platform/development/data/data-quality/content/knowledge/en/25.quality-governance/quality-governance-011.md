# Assessing Accountability When Sharing Data Across Multiple Systems

An order source emits 12 records to three downstream subscribers: **CRM**, **BILLING**, and **ANALYTICS**. After a sync cycle, CRM misses one order and receives another twice; BILLING sees one monetary amount altered; ANALYTICS misses one order and receives another late. Meanwhile, one order left the source with a blank `customer_id`. Who is accountable for each issue: the source data team, the integration platform team, the subscriber owners, or quality governance?

The answer is **neither "everyone is equally responsible"** nor **"whichever system surfaces the symptom owns the bug."** You must establish **data sharing contracts at each boundary, control ownership per stage, input/output evidence, detect-and-respond obligations, and decision-making authority**.

**Assessing Accountability When Sharing Data Across Multiple Systems** belongs to the **Quality Governance** chapter of **DATA_QUALITY**. Learners practice assigning accountability when one dataset serves multiple purposes, designing sharing contracts, enforcing permissions, monitoring DQ dimensions, resolving defect disputes, and assessing consumer impact. The lesson includes **PostgreSQL**, **Java 17**, RACI tables, lineage evidence, runbooks, checklists, and worked exercises.

Within `DATA_QUALITY`, quality spans **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, far beyond JSON syntax or column types. Accordingly, sharing accountability runs end-to-end across **creation, transport, transformation, validation, storage, consumption, remediation, and republication**.

> **Core Mindset:** **Root cause**, **control execution responsibility**, **business decision approval**, and **downstream impact notification** are four separate questions. One incident can originate from a single source defect while exposing multiple missed controls across receiving systems.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **data producer, publisher, broker/integration platform, transformer, data consumer, data owner, steward, and control owner**.
2. Identify **Accountable (A)**, **Responsible (R)**, **Consulted (C)**, and **Informed (I)** parties at every boundary.
3. Define a **data sharing contract** specifying dataset ID, entity grain, schema/policy versions, SLAs, completeness, accuracy, security, approved purposes, and change management.
4. Distinguish **source-of-truth authority for business attributes** from **authoritative delivery/receipt proof**.
5. Build an **expected delivery-key manifest**, reconcile consumer receipts, and diagnose **missing, late, duplicate, conflicting, and mutated** records.
6. Separate **business data defects** from **delivery/processing defects** and **measurement defects**.
7. Assign accountability for **pre-existing source defects**, **in-flight transformation bugs**, **lost or late deliveries**, and **post-receipt misuse**.
8. Manage **distinct per-consumer rules across CRM, BILLING, and ANALYTICS** without forcing one arbitrary rule across every subscriber.
9. Measure delivery coverage over **expected receiver-record pairs**, never raw row counts.
10. Design **idempotency, audits, lineage, corrections, replays, source close, and consumer acknowledgments**.
11. Write PostgreSQL queries generating **12 orders × 3 consumers = 36 expected pairs** with deliberate defects.
12. Write Java 17 code verifying counters independently and spotting missing keys, duplicates, amount deltas, and lateness.
13. Compute **34/36 = 94.44% coverage**, one duplicate extra row, one late arrival, and two missing pairs.
14. Apply **per-control RACI**, avoiding one generic owner for the entire pipeline.
15. Build an **incident evidence ledger** and runbook tracking owners, SLAs, containment, revalidation, and downstream restatement.
16. Spot risks when sharing **PII, financial fields, or mis-inferred attributes**, or when subscribers exceed approved purposes.
17. Separate **observed symptom reports**, **root-cause hypotheses**, and **reproduced/verified root causes**.
18. Solve standalone scenario exercises using explicit metrics, guided solutions, and implementation checklists.

## 2. A data-sharing incident spans multiple layers of responsibility

Suppose order `O004` flows from Sales API to CRM with `customer_id=NULL` directly in the raw payload.

- **Sales API / producer** owns fixing the **source content defect**, provided the contract requires nonblank `customer_id` for eligible orders.
- **Integration platform** must preserve payload integrity and provenance without inventing fake IDs to pass validation.
- **CRM / consumer** owns validating incoming contracts at ingestion—quarantining or holding rather than trusting blank IDs.
- **Data owner / steward** approves "mandatory customer ID" semantics, exceptions, and correction procedures.
- **DQ / on-call** detects the defect, links findings to incidents, tracks SLAs, and audits revalidation evidence.
- **Business owner** authorizes whether downstream workflows proceed or halt on impacted records.

These are not six competing root causes. **One source defect activates distinct responsibilities** across **prevention**, **detection**, **coordination**, and **recovery**.

### 2.1. Four questions never to conflate

| Question | Example | How to answer |
|---|---|---|
| **Who introduced the flaw?** | Producer emitted blank `customer_id` | Trace signed source raw payload and contract |
| **Who failed to catch and block propagation?** | CRM processed the invalid row despite alerts | CRM acceptance gate and runbook |
| **Who is accountable for target attainment?** | Customer completeness SLO fell short | Designated Business/Data Owner |
| **Who notifies and remediates downstream?** | BILLING invoiced off a mutated amount | Incident commander, billing owner, impacted consumers |

**Never assign blame from the dashboard name where a symptom appears.** Seeing an error in a BILLING table does not prove BILLING wrote the bug—it may come from the producer, adapter, or reference data BILLING consumed.

## 3. Ownership roles in data sharing

| Role | Rights and obligations | Example |
|---|---|---|
| **Data owner** | Defines domain semantics, permitted uses, risk tolerance, and handling | Sales Data Owner |
| **Data producer / source owner** | Produces records, publishes schemas/manifests, upholds source rules | Sales API team |
| **Publisher / exchange owner** | Manages outboxes/topics, publication identity, delivery intent | Event publication team |
| **Integration / transport owner** | Routing, retries, topic ACLs, delivery receipts, authorized transforms | Data Platform |
| **Transformer / adapter owner** | Preserves semantics across schema, currency, enum, money, and key maps | BILLING adapter team |
| **Consumer owner** | Enforces consumer contracts, dedup, checkpoints; rejects unready data | CRM / BILLING / ANALYTICS owner |
| **Business steward** | Standardizes terms, arbitrates exceptions and authoritative sources | Data Governance |
| **DQ control owner** | Designs rules, SLIs, coverage, golden tests; catches false PASS / missing checks | DQ team |
| **Incident commander** | Coordinates multi-system incidents, timelines, and escalations | On-call lead |
| **Security / privacy owner** | Governs sharing rights, purposes, access, retention, erasure, compliance | Security / Privacy team |

**Owning a source dataset does not make someone owner of every downstream transform or use.** Equally, consumers cannot waive validation responsibility because "the producer promised clean data."

### 3.1. RACI and clear accountability

- **R – Responsible:** executes the control or task.
- **A – Accountable:** holds ultimate decision accountability in organizational governance.
- **C – Consulted:** provides required input prior to action.
- **I – Informed:** notified of outcomes and changes.

Assign **one unambiguous A per decision/control**, even when multiple teams act as R. Accountability for **`customer_id` quality at Sales API** stays separate from **BILLING adapter integrity** or **invoice-release approval**.

## 4. Sharing contracts must bind to specific consumers and purposes

One `orders` source serves subscribers with different contract rules:

| Requirement | CRM | BILLING | ANALYTICS |
|---|---|---|---|
| Primary purpose | Customer outreach & CRM | Invoicing & financial settlement | Cohort & trend analytics |
| Nonblank `customer_id` | **Mandatory** in demo | Not gated in this demo | Optional in demo; reported in completeness |
| Amount matches published source | Reference only | **Mandatory** | Included in quality dashboards |
| All expected orders received | Yes, per manifest | Yes | Yes |
| No duplicate logical effects | Yes | **Critical**, prevent double billing | Yes, prevent inflated KPIs |
| Delivery SLA from publish | <= 5 minutes | <= 5 minutes | <= 5 minutes in demo |
| Event key/version/snapshot | Mandatory | Mandatory | Mandatory |
| Action when invalid | Hold / quarantine / escalate owner | Hold financial action, verify amount | Flag/exclude from KPIs per policy |
| PII clearance | Workflow-minimal fields only | Business-minimal fields | Pseudonymized/aggregated wherever feasible |

These choices illustrate **sample contracts**, never universal default entitlements.

### 4.1. What belongs in a data contract?

~~~text
contract_id, contract_version, status
dataset_id, business_term_ids, source_system
consumer_id, approved_purpose, legal/business basis
tenant_scope, eligible_source_events, entity_grain
business_key, business_version, idempotency_key
schema_version, field definitions, units and currency
required_fields_by_consumer, validity/accuracy policies
source-of-truth authority for each important attribute
source_snapshot_id, source_close, expected key manifest
published_at, delivery SLA, business/event-time semantics
delivery mechanism, ack/receipt, retry and DLQ semantics
consumer checkpoints and dedup obligations
reference/policy versions, UNKNOWN/NOT_EVALUATED handling
sensitivity, classification, minimum necessary fields
retention, deletion/correction propagation and audit
freshness/coverage/consistency SLO and error budgets
owner, control_owner, escalation, severity and approvals
change notice, compatibility, deprecation and rollback
downstream consumers, impact and restatement policy
~~~

Never assume "the producer only emits clean data" and strip acceptance gates. **Acceptance rules vary by consumer**, and every pipeline must prove **completeness, right version, preserved semantics, and timeliness** before acting.

### 4.2. Evidence and control points across boundaries

| Boundary | Required proof | Control maintainer |
|---|---|---|
| Producer -> outbox | Source manifest, raw payload hash, schema, publish time | Producer / publisher |
| Outbox -> transport | Topic offset, route intent, checkpoint, retry state | Integration platform |
| Transport -> consumer inbox | Receipt ID, destination, source key/version, arrival time, hash | Platform + consumer |
| Inbox -> canonical consumer | Rule outcomes, idempotency key, accepted/quarantined reason | Consumer owner |
| Canonical -> business action | Purpose auth, business state, decision version | Consumer business owner |
| Correction -> downstream | Replay version, supersession event, receipt/ACK, restatement | Correcting owner + impacted consumers |

**End-to-end proof is never a single `job_status=SUCCESS` flag.** Job exit status never proves every subscriber received exact key sets or processed idempotently.

## 5. One source, multiple consumers: lineage and trust boundaries

~~~mermaid
flowchart TD
  A["Sales API: 12 logical orders"] --> B["Closed source manifest + outbox"]
  B --> C["Integration broker / routes"]
  C --> D["CRM inbox + validation"]
  C --> E["BILLING adapter + financial gate"]
  C --> F["ANALYTICS inbox + aggregation"]
  D --> G["CRM actions"]
  E --> H["Invoices / settlement"]
  F --> I["Reports / dashboards"]
  J["Independent reconciliation + receipt ledger"] --> K{"Contract health"}
  B --> J
  C --> J
  D --> J
  E --> J
  F --> J
  K -- "Mismatch" --> L["Incident + ownership + hold/replay"]
  K -- "Satisfied" --> M["Approve versioned publication"]
~~~

Each consumer forms its own **trust boundary**. Publishing an event to a topic does not prove CRM accepted it, BILLING preserved amounts, or ANALYTICS aggregated it on time. Conversely, an empty consumer inbox does not prove the producer withheld data—reconcile **source manifests, outbox receipts, broker offsets, route logs, and consumer ACKs**.

### 5.1. Lock down the right grain before blaming anyone

| Artifact | Key / grain | When counts multiply |
|---|---|---|
| Source business order | `(tenant,order_id,business_version)` | Valid corrections emit new versions |
| Source raw arrival | `(source,partition,offset)` | Retries create duplicate raw deliveries |
| Publication intent | `(source_event_id,destination,contract_version)` | Each subscribed consumer carries one obligation |
| Delivery attempt | `(event_id,destination,attempt_id)` | Transport retries increase attempts |
| Consumer receipt | `(destination,receipt_id)` | Each attempt may yield a receipt |
| Logical delivered pair | `(destination,source_event_id,business_version)` | Deduplicate identical same-key retries |
| Rule evaluation | `(run,entity,rule_id,policy_version)` | One entity hits multiple rules |
| Downstream side effect | `(business_action_id,source_event_version)` | Deduplication must prevent double charges |

**Never use `COUNT(raw_deliveries)` as delivery coverage.** One duplicate delivery can numerically offset one missing record while consumers remain incomplete. Reconcile **key sets**, not bare `COUNT(*)`.

## 6. Control-based RACI instead of guesswork

Illustrative allocations below; real organizations must approve and publish concrete team mappings.

| Control / action | Source owner | Platform | Consumer owner | DQ / steward | Business owner |
|---|---|---|---|---|---|
| Define mandatory `customer_id` | C | I | C | **R** | **A** |
| Source payload quality | **A/R** | I | C | C | I |
| Close manifest and publish | **A/R** | C | I | C | I |
| Routing, retries, delivery SLA | C | **A/R** | C | C | I |
| BILLING adapter amount mapping | C | **A/R** (if platform owns adapter) | C | C | I |
| Consumer acceptance / dedup gate | I | C | **A/R** | C | I |
| Authoritative sources and rule semantics | C | C | C | **R** | **A** |
| Investigate suspected lost delivery | C | **A/R** until hop trace confirms | R | C | I |
| Decision to hold erroneous invoices | C | I | **R** | C | **A** |
| Route replay and reconciliation | C | **A/R** | R | C | I |
| Approve source data correction | **R** | I | C | C | **A** |
| Downstream notice / restatement | C | R | **R** | C | **A** |

If BILLING owns its adapter rather than Platform, **transfer `A/R` for that transformation** per the approved ownership catalog—never guess from component names or hosting clusters.

### 6.1. Shared responsibility has clear boundaries

- **A source defect** reaches all three subscribers, yet the **producer** remains accountable for repairing source truth and emitting corrections per contract.
- **Each consumer** remains accountable for enforcing its acceptance gate and preventing faulty business side effects.
- **A routing failure** goes to the team operating routing, checkpoints, and replays—never back to the producer once publish proof exists.
- **A semantic dispute** goes to the business term owner for arbitration—never let engineers tweak formulas silently to brighten metrics.
- **An incident commander** coordinates multi-team recovery without becoming root-cause owner of every underlying finding.

## 7. Running scenario: 12 source orders across three receivers

Sales API publishes **12 logical orders** `O001`–`O012` for tenant `T1`, business date **2026-12-09**, `business_version = 1`, schema `ORDER-V2`, snapshot `ORD-20261209-CLOSED`. The source manifest is closed and all 12 events commit to the outbox at **09:00:30 +07**.

CRM, BILLING, and ANALYTICS each subscribe to **all 12 orders** in the snapshot. Delivery SLA is **within 5 minutes of source publish** (deadline **09:05:30 +07**). All records are synthetic fixtures, not live orders or invoices.

### 7.1. Source dataset and known defects

| Order | Source `customer_id` | Source amount (VND) | Notes |
|---|---|---:|---|
| O001 | C001 | 100,000 | Clean |
| O002 | C002 | 100,000 | Clean |
| O003 | C003 | 100,000 | Clean |
| **O004** | **NULL** | 100,000 | **Source completeness defect**, blank `customer_id` |
| O005 | C005 | 100,000 | Clean |
| O006 | C006 | 100,000 | Clean |
| **O007** | C007 | 100,000 | Source valid; BILLING adapter mutates amount |
| **O008** | C008 | 100,000 | Source valid; CRM gets duplicate retry |
| O009 | C009 | 100,000 | Clean |
| **O010** | C010 | 100,000 | Source valid; ANALYTICS route drops it |
| **O011** | C011 | 100,000 | Source valid; ANALYTICS arrives late |
| **O012** | C012 | 100,000 | Source valid; CRM route drops it |

**Authority note in demo:** source manifest + signed raw snapshot establish **what the source published**, not independent proof of collected cash or valid MDM customer existence. True financial accuracy requires reconciling an independent authoritative ledger or settlement system.

### 7.2. Simulated delivery events

- **CRM:** receives O001–O011, **misses O012**; receives **two identical raw deliveries of O008** (11 unique pairs across 12 raw rows).
- **BILLING:** receives O001–O012 once each, yet the adapter alters **O007 `amount_vnd` from 100,000 to 120,000**, introducing a **+20,000 VND** mismatch.
- **ANALYTICS:** receives all except **O010**; **O011** lands at **09:08:00 +07** (past the 09:05:30 deadline), while the other 10 arrive at **09:02:00 +07**.
- **Source:** `O004.customer_id=NULL` originated before publish and stayed NULL across delivering paths—neither CRM nor adapters created it.

### 7.3. Order-by-subscriber delivery matrix

Symbols: `✓` on-time, `M` missing, `D` identical raw retry, `A` amount mutated by adapter, `L` late arrival.

| Source order | CRM | BILLING | ANALYTICS |
|---|---|---|---|
| O001 | ✓ | ✓ | ✓ |
| O002 | ✓ | ✓ | ✓ |
| O003 | ✓ | ✓ | ✓ |
| **O004** | ✓ (`customer_id` NULL) | ✓ | ✓ |
| O005 | ✓ | ✓ | ✓ |
| O006 | ✓ | ✓ | ✓ |
| **O007** | ✓ | **A +20,000** | ✓ |
| **O008** | **D: 2 attempts** | ✓ | ✓ |
| O009 | ✓ | ✓ | ✓ |
| **O010** | ✓ | ✓ | **M** |
| **O011** | ✓ | ✓ | **L** |
| **O012** | **M** | ✓ | ✓ |

**One source record can affect multiple contracts without failing identically at every subscriber.** O004 fails CRM customer completeness, whereas ANALYTICS here accepts it for pipeline ingestion—though ANALYTICS still cannot report 100% customer completeness when ingesting NULLs.

## 8. Unambiguous delivery metrics

Expected logical delivery pairs:

\[
E=\{(\mathrm{destination},\mathrm{orderId},\mathrm{version}):
\mathrm{destination}\in\{CRM,BILLING,ANALYTICS\},
\mathrm{orderId}\in O001..O012\}.
\]

\[
|E|=3\times12=\boxed{36\ \mathrm{expectedPairs}}.
\]

Let `R` be keys with at least one valid receipt:

| Destination | Expected | Raw arrivals | Unique observed pairs | Missing pairs | Duplicate extra rows |
|---|---:|---:|---:|---:|---:|
| **CRM** | 12 | 12 | 11 | 1 (O012) | 1 (O008) |
| **BILLING** | 12 | 12 | 12 | 0 | 0 |
| **ANALYTICS** | 12 | 11 | 11 | 1 (O010) | 0 |
| **Total** | **36** | **35** | **34** | **2** | **1** |

\[
\mathrm{DeliveryCoverage}
=\frac{|E\cap R|}{|E|}=\frac{34}{36}
\approx\boxed{94.44\%}.
\]

\[
\mathrm{MissingExpectedPairs}=36-34=\boxed{2}.
\]

\[
\mathrm{DuplicateExtraRows}=
\sum_{k\in R}\max(n_k-1,0)=\boxed{1}.
\]

**35 raw receipts is not 35/36 logical delivery completeness.** Worse, one duplicate and one missing key could sum to 36 raw rows while masking incomplete delivery. Reconcile **key sets**, not `COUNT(*)`.

### 8.1. Contract timeliness

- CRM: 11 unique receipts, all on time.
- BILLING: 12 unique receipts, all on time (even though O007 has mutated amount).
- ANALYTICS: 11 unique receipts, **10 on time**, **O011 late**.

\[
\mathrm{OnTimeGivenDelivered}=\frac{33}{34}
\approx\boxed{97.06\%}.
\]

\[
\mathrm{OnTimeAcrossExpected}=\frac{33}{36}
\approx\boxed{91.67\%}.
\]

**Two distinct KPIs:** undelivered pairs drop out of the numerator in on-time-across-expected yet are not "observed late" inside the conditional denominator. If a missing item arrives after close, keep **missing-at-cutoff** history and record a **late arrival** in a new evaluation/publication version.

### 8.2. Source vs receiver quality rates

- Source has **11/12 = 91.67%** orders with nonblank `customer_id` (O004 NULL).
- CRM has **10/11 ≈ 90.91%** *received orders* with nonblank `customer_id`.
- CRM has **10/12 ≈ 83.33%** *expected orders* both arrived and nonblank.
- BILLING matches source `amount_vnd` on **11/12 ≈ 91.67%** receipts (O007 mutated).
- BILLING has **1/12 = 8.33%** amount mismatch and synthetic delta **+20,000 VND**.
- ANALYTICS has **10/11 ≈ 90.91%** observed receipts on time and **10/12 ≈ 83.33%** expected receipts on time.

**Do not call +20,000 VND an actual financial loss.** It is a synthetic payload mismatch with zero evidence yet of live billing or settlement harm. **Do not call BILLING's 91.67% "accuracy"**: comparing against the published source proves **cross-system consistency** only, whereas accuracy requires authoritative financial truth.

### 8.3. Count defects at distinct grains

Fixture findings:

| Finding | Entity / pair | Control type | Illustrative origin |
|---|---|---|---|
| Missing source `customer_id` | Source O004 | **Source DQ** | Producer / source transform |
| CRM missing delivery | `(CRM,O012)` | **Delivery completeness** | Route / platform |
| CRM O008 redelivered | `(CRM,O008)` | **Duplicate attempt** | Retry; not necessarily a defect if idempotent |
| BILLING O007 wrong amount | `(BILLING,O007)` | **Transformation consistency** | BILLING adapter |
| ANALYTICS missing delivery | `(ANALYTICS,O010)` | **Delivery completeness** | Route / platform |
| ANALYTICS O011 late | `(ANALYTICS,O011)` | **Timeliness** | Delivery path / platform |

Six signal instances do not mean "six bad source records" or "six monetary losses." O008's retry may reflect healthy transport behavior, becoming an application defect only if it violates contracts or triggers duplicate side effects.

## 9. Cause and control-obligation matrix

| Evidence | Fixture root cause assumption | Root-fix owner | Required detector / containment owner |
|---|---|---|---|
| O004 NULL in signed raw source | Producer omitted ID | Source owner | CRM acceptance gate, DQ monitoring |
| O007 source=100k, BILLING=120k | Adapter mapping mutated amount | Registered adapter owner | BILLING financial gate + platform integrity check |
| CRM O012 published without receipt | Route misfiltered | Integration owner if hop trace confirms | CRM missing-key reconciliation |
| ANALYTICS O010 published without receipt | Route/filter dropped it | Integration owner post-trace | ANALYTICS / source-manifest reconciliation |
| ANALYTICS O011 +7m30s past publish | Queue/route delay | Platform delivery owner if publish was on time | ANALYTICS freshness gate |
| CRM O008 duplicate identical receipt | At-least-once retry | Possibly non-defect | CRM idempotency, platform attempt metrics |

**Never assume production root causes from symptoms alone.** Fixture causes are **planted to teach attribution**. In live systems, proving "route dropped O012" requires **outbox records, broker/route logs, checkpoints, consumer ACKs, and DLQs**.

### 9.1. Detection duties do not erase source duties

If CRM lacked a gate and ingested O004 NULL, log **two distinct findings**:

1. **Source completeness defect** owned by the producer for root fix.
2. **Consumer control failure** (if policy mandated HOLD yet CRM applied it) owned by CRM.

Fixing O004 at the source **never proves** CRM's gate is fixed. Conversely, CRM quarantining O004 **never fixes source truth**; the producer must still emit a corrected revision per contract.

### 9.2. Technical accountability differs from legal liability

Privacy, contract, personal-data handling, and retention duties depend on statutory context, actual controller/processor roles, and legal basis. **A technical RACI table never replaces legal agreements or data-processing permissions.** Always verify legal/privacy, classification, and purpose approvals before granting subscribers access—technical connectivity never confers usage rights.

## 10. Evidence sufficient to assign accountability

Link hops via immutable identifiers:

~~~text
source_event_id, tenant_id, order_id, business_version
source_snapshot_id, source_manifest_id
source_payload_hash, schema_id, policy_version
published_at, outbox_commit_id
topic, partition, offset, route_id, route_version
delivery_attempt_id, delivery_attempt_at
destination_id, consumer_receipt_id, received_at
consumer_payload_hash, adapter_build_id
transform_rule_version, transformation_evidence
consumer_checkpoint, canonical_key, dedup_state
validation_run_id, outcome, reason_code
business_action_id, action_state, published_at_consumer
correction_event_id, superseded_event_id
incident_id, owner, approval, mitigation and close evidence
~~~

**Traceability is an unbroken evidence chain**, not one `last_updated_by` column. Normalize multi-system clock drift or rely on causal broker offsets/IDs before declaring SLA breaches.

### 10.1. Attributing ownership at the first diverging hop

~~~mermaid
flowchart TD
 A["Consumer finding"] --> B["Pin source key + version + snapshot"]
 B --> C["Source manifest & raw valid?"]
 C -- "No" --> D["Producer / source incident"]
 C -- "Yes" --> E["Outbox/publish proof present?"]
 E -- "No" --> F["Publisher / outbox owner"]
 E -- "Yes" --> G["Broker route / adapter output valid?"]
 G -- "No" --> H["Integration / transform owner"]
 G -- "Yes" --> I["Consumer receipt & canonical state valid?"]
 I -- "No" --> J["Consumer ingest / dedup owner"]
 I -- "Yes" --> K["Business use / rule / reference valid?"]
 K -- "No" --> L["Consumer business / policy owner"]
 K -- "Yes" --> M["Audit DQ rule / metric / observability"]
~~~

This is an **investigation workflow**, not a legal ruling. A consumer can lack an ACK due to its own crash even when the broker delivered properly; keep hypotheses open until evidence pinpoints the **first diverging hop**.

### 10.2. When hop evidence is missing

When outbox logs, route ledgers, or consumer receipts are absent, mark **`OWNER_PENDING_EVIDENCE`** and appoint an interim **incident coordinator** to gather proof—never dump blame on the weakest team. Open a follow-up item to close **observability gaps** so silent drops cannot recur unattributed.

## 11. PostgreSQL: building the source and three sharing contracts

SQL examples use **PostgreSQL `TEMP` tables and views**, run sequentially in **one session**. They create synthetic fixtures disconnected from live sources or consumers—never inject test events into production payment flows.

### 11.1. Sealed source manifest and raw data

~~~sql
CREATE TEMP TABLE dq_share_source (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    business_version INTEGER NOT NULL,
    schema_version TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    customer_id TEXT,
    amount_vnd BIGINT NOT NULL CHECK (amount_vnd>=0),
    published_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id,order_id,business_version)
);

INSERT INTO dq_share_source
    (tenant_id,order_id,business_version,schema_version,
     source_snapshot_id,business_date,customer_id,
     amount_vnd,published_at)
SELECT
    'T1',
    'O'||lpad(n::TEXT,3,'0'),
    1,
    'ORDER-V2',
    'ORD-20261209-CLOSED',
    DATE '2026-12-09',
    CASE
      WHEN n=4 THEN NULL
      ELSE 'C'||lpad(n::TEXT,3,'0')
    END,
    100000::BIGINT,
    TIMESTAMPTZ '2026-12-09 09:00:30+07'
FROM generate_series(1,12) AS g(n);

CREATE TEMP TABLE dq_share_source_control (
    source_snapshot_id TEXT PRIMARY KEY,
    expected_records INTEGER NOT NULL,
    source_closed BOOLEAN NOT NULL,
    closed_at TIMESTAMPTZ NOT NULL,
    source_owner TEXT NOT NULL
);

INSERT INTO dq_share_source_control VALUES
('ORD-20261209-CLOSED',12,TRUE,
 TIMESTAMPTZ '2026-12-09 09:01:00+07',
 'SalesSourceOwner');
~~~

`source_closed=TRUE` is a fixture assumption. Production declares **source complete** only after verified manifests, offsets, producer ACKs, and trusted source-close checkpoints. While open, label coverage **PROVISIONAL** rather than failing missing keys prematurely.

~~~sql
SELECT
    COUNT(*) AS source_records,
    COUNT(DISTINCT (
      tenant_id,order_id,business_version
    )) AS distinct_logical_orders,
    COUNT(*) FILTER (
      WHERE customer_id IS NULL
         OR btrim(customer_id)=''
    ) AS source_missing_customer_id
FROM dq_share_source;
~~~

Expected: **12, 12, 1**.

### 11.2. Per-subscriber contract table

~~~sql
CREATE TEMP TABLE dq_share_destination (
    destination TEXT PRIMARY KEY,
    contract_version TEXT NOT NULL,
    sla_minutes INTEGER NOT NULL CHECK (sla_minutes>0),
    requires_customer_id BOOLEAN NOT NULL,
    requires_source_amount_match BOOLEAN NOT NULL,
    control_owner TEXT NOT NULL
);

INSERT INTO dq_share_destination VALUES
('CRM','SHARE-CRM-1',5,TRUE,FALSE,'CRMDataOwner'),
('BILLING','SHARE-BILLING-1',5,FALSE,TRUE,
 'BillingDataOwner'),
('ANALYTICS','SHARE-ANALYTICS-1',5,FALSE,FALSE,
 'AnalyticsDataOwner');
~~~

`requires_customer_id` reflects each **consumer's contract constraint**—never implying a blank source `customer_id` is faultless just because another consumer marks it optional. One attribute can face distinct evaluations at distinct boundaries.

### 11.3. Generating expected pairs independently of actual deliveries

~~~sql
CREATE TEMP VIEW dq_share_expected AS
SELECT
    s.tenant_id,s.order_id,s.business_version,
    s.schema_version,s.source_snapshot_id,
    s.business_date,
    s.customer_id AS source_customer_id,
    s.amount_vnd AS source_amount_vnd,
    s.published_at,
    d.destination,d.contract_version,d.sla_minutes,
    d.requires_customer_id,
    d.requires_source_amount_match,
    d.control_owner
FROM dq_share_source AS s
CROSS JOIN dq_share_destination AS d;
~~~

~~~sql
SELECT
    destination,
    COUNT(*) AS expected_pairs
FROM dq_share_expected
GROUP BY destination
ORDER BY destination;
~~~

Expected: **12 expected pairs per destination, 36 total**. Production derives `destinations` from an **approved effective-time subscription manifest** for that snapshot—never retroactively applying today's subscriber list to historical snapshots before a subscriber joined.

## 12. PostgreSQL: simulating route drops, mutations, retries, and late deliveries

### 12.1. Recording delivery attempts

~~~sql
CREATE TEMP TABLE dq_share_delivery (
    delivery_id BIGINT GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,
    destination TEXT NOT NULL
        REFERENCES dq_share_destination(destination),
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    business_version INTEGER NOT NULL,
    contract_version TEXT NOT NULL,
    customer_id TEXT,
    amount_vnd BIGINT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_share_delivery
    (destination,tenant_id,order_id,business_version,
     contract_version,customer_id,amount_vnd,received_at)
SELECT
    d.destination,
    s.tenant_id,s.order_id,s.business_version,
    d.contract_version,
    s.customer_id,
    CASE
      WHEN d.destination='BILLING'
       AND s.order_id='O007'
        THEN 120000::BIGINT
      ELSE s.amount_vnd
    END,
    CASE
      WHEN d.destination='ANALYTICS'
       AND s.order_id='O011'
        THEN TIMESTAMPTZ '2026-12-09 09:08:00+07'
      ELSE TIMESTAMPTZ '2026-12-09 09:02:00+07'
    END
FROM dq_share_source AS s
CROSS JOIN dq_share_destination AS d
WHERE NOT (
    d.destination='CRM' AND s.order_id='O012'
)
AND NOT (
    d.destination='ANALYTICS' AND s.order_id='O010'
);

-- CRM receives a second identical delivery of O008.
INSERT INTO dq_share_delivery
    (destination,tenant_id,order_id,business_version,
     contract_version,customer_id,amount_vnd,received_at)
SELECT
    destination,tenant_id,order_id,business_version,
    contract_version,customer_id,amount_vnd,received_at
FROM dq_share_delivery
WHERE destination='CRM'
  AND order_id='O008';
~~~

Attempts total **35 rows**: CRM 12, BILLING 12, ANALYTICS 11. In this simulation, we know which line injected each flaw; in live incidents, evidence must come from **producer/outbox/route/adapter/consumer logs**.

### 12.2. Raw rows vs logical keys

~~~sql
SELECT
    destination,
    COUNT(*) AS raw_delivery_rows,
    COUNT(DISTINCT (
      tenant_id,order_id,business_version
    )) AS unique_delivered_keys,
    COUNT(*) - COUNT(DISTINCT (
      tenant_id,order_id,business_version
    )) AS duplicate_extra_rows
FROM dq_share_delivery
GROUP BY destination
ORDER BY destination;
~~~

| Destination | Raw rows | Unique delivered | Extra rows |
|---|---:|---:|---:|
| ANALYTICS | 11 | 11 | 0 |
| BILLING | 12 | 12 | 0 |
| CRM | 12 | 11 | 1 |

`COUNT(*) - COUNT(DISTINCT key)` measures **extra raw deliveries**, not duplicated business actions. Judging whether a retry is faulty requires checking **delivery semantics (at-least-once vs exactly-once claims), idempotency contracts, and side-effect ledgers**.

### 12.3. Checking conflicting retries before deduplication

~~~sql
SELECT
    destination,tenant_id,order_id,business_version,
    COUNT(*) AS delivery_attempts,
    COUNT(DISTINCT (
      customer_id,amount_vnd,contract_version
    )) AS distinct_payload_variants
FROM dq_share_delivery
GROUP BY
    destination,tenant_id,order_id,business_version
HAVING COUNT(DISTINCT (
      customer_id,amount_vnd,contract_version
    ))>1;
~~~

Expected: **0 rows** in fixture. `O008` repeated with **identical** modeled fields. Production must compare **full canonical payload hashes, schema versions, input snapshots, and transformer builds** rather than matching a subset of columns.

Where payloads conflict, flag `CONFLICTING_DELIVERY` and investigate revisions—never silently pick one variant as canonical.

### 12.4. Selecting one logical row per destination-order pair

Once conflicting payloads are ruled out, select the earliest receipt:

~~~sql
CREATE TEMP VIEW dq_share_canonical_delivery AS
SELECT DISTINCT ON (
    destination,tenant_id,order_id,business_version
)
    delivery_id,destination,tenant_id,order_id,
    business_version,contract_version,customer_id,
    amount_vnd,received_at
FROM dq_share_delivery
ORDER BY
    destination,tenant_id,order_id,business_version,
    received_at,delivery_id;
~~~

**Note:** this deduplication handles verified **idempotent retries** only—never apply blind first-write-wins to real business corrections, which require version numbers, causal IDs, and formal reconciliation.

## 13. PostgreSQL: reconciling expected vs actual per recipient

### 13.1. Never use `INNER JOIN` and lose missing expected keys

~~~sql
CREATE TEMP VIEW dq_share_reconciliation AS
SELECT
    e.destination,e.contract_version,
    e.tenant_id,e.order_id,e.business_version,
    e.source_snapshot_id,e.source_customer_id,
    e.source_amount_vnd,e.published_at,
    e.sla_minutes,e.requires_customer_id,
    e.requires_source_amount_match,
    e.control_owner,
    a.delivery_id,
    a.customer_id AS received_customer_id,
    a.amount_vnd AS received_amount_vnd,
    a.received_at,
    (a.delivery_id IS NOT NULL) AS delivered,
    (
      a.delivery_id IS NOT NULL
      AND a.received_at<=
        e.published_at +
        e.sla_minutes*INTERVAL '1 minute'
    ) AS on_time
FROM dq_share_expected AS e
LEFT JOIN dq_share_canonical_delivery AS a
  ON a.destination=e.destination
 AND a.tenant_id=e.tenant_id
 AND a.order_id=e.order_id
 AND a.business_version=e.business_version
 AND a.contract_version=e.contract_version;
~~~

`LEFT JOIN` starts from **approved delivery obligations** so missing keys still appear. An `INNER JOIN` returns only the 34 received rows, hiding CRM O012 and ANALYTICS O010 and faking 100% delivery health.

### 13.2. Coverage and freshness summary per destination

~~~sql
SELECT
    destination,
    COUNT(*) AS expected_pairs,
    COUNT(*) FILTER (
      WHERE delivered
    ) AS observed_pairs,
    COUNT(*) FILTER (
      WHERE NOT delivered
    ) AS missing_pairs,
    COUNT(*) FILTER (
      WHERE on_time
    ) AS on_time_pairs,
    COUNT(*) FILTER (
      WHERE delivered AND NOT on_time
    ) AS late_pairs,
    ROUND(
      100.0*COUNT(*) FILTER (
        WHERE delivered
      )/NULLIF(COUNT(*),0),2
    ) AS delivery_coverage_pct,
    ROUND(
      100.0*COUNT(*) FILTER (
        WHERE on_time
      )/NULLIF(COUNT(*),0),2
    ) AS on_time_across_expected_pct
FROM dq_share_reconciliation
GROUP BY destination
ORDER BY destination;
~~~

Results:

| Destination | Expected | Observed | Missing | On time | Late | Coverage | On-time/expected |
|---|---:|---:|---:|---:|---:|---:|---:|
| ANALYTICS | 12 | 11 | 1 | 10 | 1 | 91.67% | 83.33% |
| BILLING | 12 | 12 | 0 | 12 | 0 | 100% | 100% |
| CRM | 12 | 11 | 1 | 11 | 0 | 91.67% | 91.67% |

Totals: **expected=36, observed=34, missing=2, on-time=33, late=1**. Production SLA measurement must verify event/publication policies and synchronized clocks—a producer publishing late carries different fault than a broker stalling an on-time publish.

### 13.3. Listing the exact two keys without receipts

~~~sql
SELECT
    destination,tenant_id,order_id,business_version,
    source_snapshot_id
FROM dq_share_reconciliation
WHERE NOT delivered
ORDER BY destination,order_id;
~~~

Output:

~~~text
ANALYTICS  T1  O010  1  ORD-20261209-CLOSED
CRM        T1  O012  1  ORD-20261209-CLOSED
~~~

These are **missing at observed cutoff** given fixture manifest state. While source windows remain open, label results **PROVISIONAL**; when late events arrive past cutoff, retain missing-at-cutoff history and record late arrivals under a new evaluation version.

### 13.4. Detecting unexpected deliveries outside the manifest

~~~sql
SELECT
    a.destination,a.tenant_id,a.order_id,
    a.business_version,a.contract_version
FROM dq_share_canonical_delivery AS a
LEFT JOIN dq_share_expected AS e
  ON e.destination=a.destination
 AND e.tenant_id=a.tenant_id
 AND e.order_id=a.order_id
 AND e.business_version=a.business_version
 AND e.contract_version=a.contract_version
WHERE e.order_id IS NULL;
~~~

Fixture returns **0 rows**. In production, unexpected deliveries indicate cross-tenant leakage, mis-scoped replays, stale contract versions, or out-of-window subscriptions—never fold them blindly into approved KPI denominators.

## 14. PostgreSQL: verifying content quality and cross-boundary deltas

Complete, on-time deliveries can still be **business-wrong**. Verify **preserved semantics** and per-subscriber rules.

### 14.1. Consumer-specific content contract rules

~~~sql
SELECT
    destination,
    COUNT(*) FILTER (WHERE delivered)
      AS observed_pairs,
    COUNT(*) FILTER (
      WHERE delivered
        AND requires_customer_id
        AND NULLIF(btrim(received_customer_id),'')
            IS NULL
    ) AS missing_required_customer_ids,
    COUNT(*) FILTER (
      WHERE delivered
        AND requires_source_amount_match
        AND received_amount_vnd
            IS DISTINCT FROM source_amount_vnd
    ) AS amount_mismatches,
    SUM(
      received_amount_vnd - source_amount_vnd
    ) FILTER (
      WHERE delivered
        AND requires_source_amount_match
        AND received_amount_vnd
            IS DISTINCT FROM source_amount_vnd
    ) AS mismatched_amount_delta_vnd
FROM dq_share_reconciliation
GROUP BY destination
ORDER BY destination;
~~~

Output:

| Destination | Observed | Missing required `customer_id` | Amount mismatches | Delta mismatch VND |
|---|---:|---:|---:|---:|
| ANALYTICS | 11 | 0 (not required in demo) | 0 (not required) | NULL |
| BILLING | 12 | 0 (not required) | **1** | **+20,000** |
| CRM | 11 | **1** | 0 (not required) | NULL |

**`0` where a rule is not required** means **not applicable under that consumer's contract**—never proof of 100% attribute validity. Dashboards should display `NOT_APPLICABLE` rather than turning unchecked fields into 100% quality.

### 14.2. Reconciling source payloads against received payloads

~~~sql
SELECT
    destination,order_id,
    source_customer_id,received_customer_id,
    source_amount_vnd,received_amount_vnd,
    received_amount_vnd-source_amount_vnd
        AS amount_delta_vnd
FROM dq_share_reconciliation
WHERE delivered
  AND (
    received_customer_id IS DISTINCT
        FROM source_customer_id
    OR received_amount_vnd IS DISTINCT
        FROM source_amount_vnd
  )
ORDER BY destination,order_id;
~~~

Expected one row:

~~~text
BILLING O007 C007 C007 100000 120000 +20000
~~~

This proves **divergence occurred between source snapshot and received payload**—yet if multiple transform hops exist, proving the BILLING adapter specifically mutated it still requires hop traces, build/config hashes, and deterministic adapter replay.

### 14.3. Pinpointing content defects already present at the source

~~~sql
SELECT
    s.order_id,s.customer_id,
    r.destination,r.received_customer_id
FROM dq_share_source AS s
JOIN dq_share_reconciliation AS r
  ON r.tenant_id=s.tenant_id
 AND r.order_id=s.order_id
 AND r.business_version=s.business_version
WHERE s.customer_id IS NULL
  AND r.delivered
ORDER BY s.order_id,r.destination;
~~~

Returns all three deliveries of **O004** keeping `customer_id=NULL`. That provides **proof of pre-sharing origin**. CRM's strict contract flags an acceptance defect, while BILLING and ANALYTICS still obey masking/display rules without inheriting CRM's failure label automatically.

### 14.4. Do not collapse multi-issue pairs into one FAIL label

~~~sql
CREATE TEMP VIEW dq_share_health_flags AS
SELECT
    r.*,
    (
      r.delivered
      AND r.requires_customer_id
      AND NULLIF(btrim(r.received_customer_id),'')
          IS NULL
    ) AS consumer_required_field_missing,
    (
      r.delivered
      AND r.requires_source_amount_match
      AND r.received_amount_vnd
          IS DISTINCT FROM r.source_amount_vnd
    ) AS consumer_amount_mismatch,
    (r.delivered AND NOT r.on_time)
        AS consumer_delivery_late,
    (NOT r.delivered) AS consumer_delivery_missing
FROM dq_share_reconciliation AS r;
~~~

~~~sql
SELECT
    destination,order_id,
    consumer_delivery_missing,
    consumer_delivery_late,
    consumer_required_field_missing,
    consumer_amount_mismatch
FROM dq_share_health_flags
WHERE consumer_delivery_missing
   OR consumer_delivery_late
   OR consumer_required_field_missing
   OR consumer_amount_mismatch
ORDER BY destination,order_id;
~~~

Findings surfaced: ANALYTICS O010 missing, ANALYTICS O011 late, BILLING O007 mismatch, CRM O004 missing required field, and CRM O012 missing. **CRM O008's duplicate** appears in the separate `dq_share_delivery` attempt check because canonical reconciliation deduplicated it.

Avoid single-winner `CASE` flags whenever a pair can break multiple checks at once, hiding worse failures behind earlier branches. Retain **multi-flag evidence** mapping to severity, owners, and control categories.

## 15. PostgreSQL: aggregate totals, control gates, and assertions

### 15.1. Delivery summary across the expected universe

~~~sql
SELECT
    COUNT(*) AS expected_pairs,
    COUNT(*) FILTER (WHERE delivered)
      AS observed_pairs,
    COUNT(*) FILTER (WHERE NOT delivered)
      AS missing_pairs,
    COUNT(*) FILTER (WHERE on_time)
      AS ontime_pairs,
    COUNT(*) FILTER (
      WHERE delivered AND NOT on_time
    ) AS late_pairs,
    ROUND(
      100.0*COUNT(*) FILTER (
        WHERE delivered
      )/NULLIF(COUNT(*),0),2
    ) AS coverage_pct,
    ROUND(
      100.0*COUNT(*) FILTER (
        WHERE on_time
      )/NULLIF(COUNT(*),0),2
    ) AS ontime_expected_pct,
    ROUND(
      100.0*COUNT(*) FILTER (
        WHERE on_time
      )/NULLIF(
        COUNT(*) FILTER (
          WHERE delivered
        ),0
      ),2
    ) AS ontime_delivered_pct
FROM dq_share_reconciliation;
~~~

~~~text
expected_pairs=36
observed_pairs=34
missing_pairs=2
ontime_pairs=33
late_pairs=1
coverage_pct=94.44
ontime_expected_pct=91.67
ontime_delivered_pct=97.06
~~~

### 15.2. Validating key-set uniqueness and contract versions

~~~sql
SELECT
    destination,tenant_id,order_id,business_version,
    COUNT(*) AS pair_rows
FROM dq_share_reconciliation
GROUP BY destination,tenant_id,order_id,business_version
HAVING COUNT(*)<>1;
~~~

Expected: **0 rows**. Every expected logical pair appears exactly once in reconciliation regardless of 0, 1, or N raw delivery attempts. Production also verifies **pairs match approved snapshots/versions and source-manifest keys**.

~~~sql
SELECT
    r.destination,r.order_id,
    r.contract_version,a.contract_version
        AS actual_contract_version
FROM dq_share_reconciliation AS r
JOIN dq_share_canonical_delivery AS a
  ON a.delivery_id=r.delivery_id
WHERE a.contract_version<>r.contract_version;
~~~

Fixture returns **0 rows**. Note why: because reconciliation already joins on `contract_version`, a delivery under a mismatched contract manifests as **missing expected + unexpected actual** rather than an inner-join mismatch—making Section 13.4's unexpected-delivery query indispensable for catching contract drift.

### 15.3. Golden fixture regression assertion

~~~sql
DO $audit$
DECLARE
    e INTEGER;
    o INTEGER;
    m INTEGER;
    t INTEGER;
    l INTEGER;
    raw_n INTEGER;
BEGIN
    SELECT
      COUNT(*),
      COUNT(*) FILTER (WHERE delivered),
      COUNT(*) FILTER (WHERE NOT delivered),
      COUNT(*) FILTER (WHERE on_time),
      COUNT(*) FILTER (
        WHERE delivered AND NOT on_time
      )
    INTO e,o,m,t,l
    FROM dq_share_reconciliation;

    SELECT COUNT(*) INTO raw_n
    FROM dq_share_delivery;

    IF e<>36 OR o<>34 OR m<>2
       OR t<>33 OR l<>1 OR raw_n<>35 THEN
        RAISE EXCEPTION
          'Sharing control regression: expected 36/34/2/33/1/35, got %/%/%/%/%/%',
          e,o,m,t,l,raw_n;
    END IF;
END
$audit$;
~~~

This tests the **fixed fixture**, never suggesting constant `36` belongs in production. Live systems pull expected counts/keys from **source manifests and effective subscription registries**, comparing committed receipts with full timezone and snapshot fidelity.

### 15.4. Recording incident state without guessing blame

Minimal audit ledger (illustrative schema):

~~~sql
CREATE TEMP TABLE dq_share_incident (
    incident_id TEXT PRIMARY KEY,
    destination TEXT,
    order_id TEXT NOT NULL,
    issue_type TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    root_cause_hypothesis TEXT,
    root_cause_status TEXT NOT NULL CHECK (
      root_cause_status IN (
        'OBSERVED','UNDER_INVESTIGATION',
        'REPRODUCED','VERIFIED','UNRESOLVED'
      )
    ),
    incident_coordinator TEXT NOT NULL,
    responsible_control_owner TEXT NOT NULL,
    business_approval_owner TEXT,
    resolution_state TEXT NOT NULL,
    opened_at TIMESTAMPTZ NOT NULL
);
~~~

Sample entry:

~~~sql
INSERT INTO dq_share_incident VALUES
(
 'INC-CRM-O012','CRM','O012',
 'MISSING_DELIVERY',
 'manifest:ORD-20261209-CLOSED;receipt:none',
 'Suspected route filter',
 'UNDER_INVESTIGATION',
 'DataPlatformOnCall',
 'IntegrationDeliveryOwner',
 'CRMDataOwner',
 'OPEN',
 TIMESTAMPTZ '2026-12-09 09:07:00+07'
);
~~~

**Owner names here are illustrative.** Never let scripts set **`VERIFIED`** solely from an absent receipt—that proves the symptom only. Require outbox/broker/consumer logs, reproductions, or equivalent proof before marking verified root cause.

## 16. Metric contracts for delivery accountability

Versioned metrics may include:

| Illustrative Metric ID | Definition | Control owner |
|---|---|---|
| `expected_delivery_coverage_v1` | Unique delivered expected pairs / total expected pairs at cutoff | Integration + consumer reconciliation |
| `ontime_across_expected_v1` | Delivered by deadline / total expected pairs | Delivery platform |
| `ontime_given_delivered_v1` | Received by deadline / unique pairs with receipts | Delivery platform |
| `duplicate_attempt_extra_rate_v1` | Extra raw attempts / total raw attempts | Transport telemetry |
| `consumer_customer_nonblank_v1` | CRM nonblank receipts / CRM received eligible unique pairs | CRM gate + source contract |
| `billing_amount_source_match_v1` | BILLING exact amount matches / comparable receipts | Adapter + Billing gate |
| `consumer_acceptance_coverage_v1` | Accepted or quarantined with evidence / unique received | Consumer owner |
| `correction_delivery_coverage_v1` | Required correction ACKs / expected correction subscribers | Publication / replay owner |
| `source_quality_defects_v1` | Source records violating source rule / eligible source records | Producer |
| `sharing_alert_delivery_v1` | Delivered synthetic incident alerts / expected alert probes | Monitoring / incident platform |

**A metric never automatically identifies "who is at fault."** `billing_amount_source_match=91.67%` only states one mismatch vs published source occurred across 12 receipts. Attribution demands lineage, mapping rules, authoritative truth, and per-hop evidence.

### 16.1. Common denominator pitfalls

- **34/36** is **delivery coverage**, never 35/36 via raw attempts.
- **33/34** is **conditional on-time**, never proving 36/36 arrived on time.
- **10/11** is **CRM `customer_id` present among delivered**, excluding missing CRM O012.
- **11/12** is **BILLING consistency vs published amount**, never **financial accuracy**.
- Consumers marking a field optional cannot claim **100% validity** for that field merely because no rule checked it.
- On zero denominator, report **N/A / `NO_ELIGIBLE_PAIRS`**, never 100%.
- While source manifests remain open or checker/receipt ledgers are unhealthy, mark metrics **PROVISIONAL / UNKNOWN**, never FINAL.

### 16.2. Severity escalation rules

In financial flows, **one amount mutation** can trigger **HOLD / high severity** despite affecting 1/12 records, whereas a duplicate raw attempt may remain **INFO** where consumer idempotency is proven. Rank severity by **downstream decision risk**, never raw frequency alone—governed by approved data sharing contracts rather than ad-hoc SQL constants.

## 17. Java 17: auditing each destination per sharing contract

`SharingResponsibilityDemo.java` uses **standard Java 17/JDK** with no external libraries. It mirrors the PostgreSQL fixture: 12 source orders, 3 subscribers, 2 missing pairs, 1 duplicate attempt, 1 late delivery, 1 blank source `customer_id`, and 1 BILLING amount mutation.

Key properties:

- `Source` holds a pinned **published source snapshot** (in production sourced from signed manifests, never reconstructed from consumers).
- `Delivery` tracks raw receipts; multiple attempts per logical key collapse to one canonical row only when retries carry **identical modeled payloads**.
- Delivery SLA measures from **source `publishedAt`**, never dashboard detection time.
- `Summary` separates **expected, raw, observed, missing, duplicate, on time, late, and contract content defects**.
- Assertions guard fixture integrity; never claim a test runner executed during authoring.

### 17.1. Java 17 source code

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class SharingResponsibilityDemo {

    static final Instant PUBLISHED_AT =
        Instant.parse("2026-12-09T02:00:30Z");

    static final Instant NORMAL_RECEIVED_AT =
        Instant.parse("2026-12-09T02:02:00Z");

    static final Instant LATE_RECEIVED_AT =
        Instant.parse("2026-12-09T02:08:00Z");

    static final Duration DELIVERY_SLA =
        Duration.ofMinutes(5);

    static final List<String> DESTINATIONS =
        List.of("CRM","BILLING","ANALYTICS");

    record Source(
        String orderId,
        String customerId,
        long amountVnd,
        Instant publishedAt
    ) {}

    record Delivery(
        String destination,
        String orderId,
        String customerId,
        long amountVnd,
        Instant receivedAt
    ) {}

    record Pair(String destination,String orderId) {}

    record Summary(
        String destination,
        int expected,
        int rawRows,
        int observed,
        int missing,
        int duplicateExtraRows,
        int onTime,
        int late,
        int missingRequiredCustomer,
        int amountMismatches,
        long amountDeltaVnd
    ) {}

    static List<Source> sourceManifest() {
        List<Source> sources = new ArrayList<>();

        for (int i=1; i<=12; i++) {
            String orderId = String.format(
                Locale.ROOT,"O%03d",i);
            String customerId = i==4
                ? null
                : String.format(Locale.ROOT,"C%03d",i);

            sources.add(new Source(
                orderId,customerId,100000L,PUBLISHED_AT
            ));
        }

        return List.copyOf(sources);
    }

    static List<Delivery> deliveredEvents(
        List<Source> sources
    ) {
        List<Delivery> deliveries = new ArrayList<>();

        for (String destination : DESTINATIONS) {
            for (Source source : sources) {
                String id = source.orderId();

                if ("CRM".equals(destination)
                    && "O012".equals(id)) {
                    continue; // Missing route to CRM.
                }
                if ("ANALYTICS".equals(destination)
                    && "O010".equals(id)) {
                    continue; // Missing route to ANALYTICS.
                }

                long deliveredAmount =
                    "BILLING".equals(destination)
                    && "O007".equals(id)
                    ? 120000L
                    : source.amountVnd();

                Instant receivedAt =
                    "ANALYTICS".equals(destination)
                    && "O011".equals(id)
                    ? LATE_RECEIVED_AT
                    : NORMAL_RECEIVED_AT;

                Delivery first = new Delivery(
                    destination,
                    id,
                    source.customerId(),
                    deliveredAmount,
                    receivedAt
                );
                deliveries.add(first);

                if ("CRM".equals(destination)
                    && "O008".equals(id)) {
                    // Same payload delivered again.
                    deliveries.add(first);
                }
            }
        }

        return List.copyOf(deliveries);
    }

    static Map<String,Source> sourceIndex(
        List<Source> sources
    ) {
        Map<String,Source> indexed = new LinkedHashMap<>();

        for (Source source : sources) {
            if (indexed.putIfAbsent(
                source.orderId(),source
            )!=null) {
                throw new IllegalArgumentException(
                    "Duplicate source manifest key: "
                    +source.orderId());
            }
        }
        return indexed;
    }

    static Map<Pair,List<Delivery>> deliveryIndex(
        List<Delivery> raw,
        Map<String,Source> sourceById
    ) {
        Map<Pair,List<Delivery>> grouped =
            new HashMap<>();

        for (Delivery d : raw) {
            if (!DESTINATIONS.contains(d.destination())) {
                throw new IllegalArgumentException(
                    "Unexpected subscriber: "
                    +d.destination());
            }
            if (!sourceById.containsKey(d.orderId())) {
                throw new IllegalArgumentException(
                    "Unexpected source key: "
                    +d.orderId());
            }
            grouped.computeIfAbsent(
                new Pair(d.destination(),d.orderId()),
                key -> new ArrayList<>()
            ).add(d);
        }

        return grouped;
    }

    static Summary audit(
        String destination,
        List<Source> sources,
        Map<Pair,List<Delivery>> grouped
    ) {
        int observed=0;
        int missing=0;
        int rawRows=0;
        int duplicateExtra=0;
        int onTime=0;
        int late=0;
        int missingCustomer=0;
        int amountMismatches=0;
        long amountDelta=0;

        for (Source source : sources) {
            Pair key = new Pair(
                destination,source.orderId());
            List<Delivery> receipts = grouped.get(key);

            if (receipts==null || receipts.isEmpty()) {
                missing++;
                continue;
            }

            observed++;
            rawRows += receipts.size();
            duplicateExtra += receipts.size()-1;

            // Fixture uses identical same-key retry.
            // Production must compare full canonical hashes
            // and allow explicit versioned corrections.
            Delivery canonical = receipts.get(0);

            for (Delivery receipt : receipts) {
                if (!Objects.equals(
                        canonical.customerId(),
                        receipt.customerId())
                    || canonical.amountVnd()
                        !=receipt.amountVnd()) {
                    throw new IllegalStateException(
                        "Conflicting duplicate: "+key);
                }
                if (receipt.receivedAt().isBefore(
                        canonical.receivedAt())) {
                    canonical=receipt;
                }
            }

            if (!canonical.receivedAt().isAfter(
                source.publishedAt().plus(DELIVERY_SLA)
            )) {
                onTime++;
            } else {
                late++;
            }

            if ("CRM".equals(destination)
                && (canonical.customerId()==null
                    || canonical.customerId()
                        .trim().isEmpty())) {
                missingCustomer++;
            }

            if ("BILLING".equals(destination)
                && canonical.amountVnd()
                    !=source.amountVnd()) {
                amountMismatches++;
                amountDelta=Math.addExact(
                    amountDelta,
                    Math.subtractExact(
                        canonical.amountVnd(),
                        source.amountVnd()
                    )
                );
            }
        }

        return new Summary(
            destination,
            sources.size(),
            rawRows,
            observed,
            missing,
            duplicateExtra,
            onTime,
            late,
            missingCustomer,
            amountMismatches,
            amountDelta
        );
    }

    static String pct(int numerator,int denominator) {
        if (denominator==0) return "N/A";

        return BigDecimal.valueOf(numerator)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(denominator),
                2,
                RoundingMode.HALF_UP
            )
            .toPlainString()+"%";
    }

    static void assertCount(
        long actual,long expected,String label
    ) {
        if (actual!=expected) {
            throw new AssertionError(
                label+" expected="+expected
                +" actual="+actual);
        }
    }

    static void print(Summary s) {
        System.out.printf(Locale.ROOT,
            "%s expected=%d raw=%d observed=%d "+
            "missing=%d duplicate_extra=%d "+
            "on_time=%d late=%d "+
            "missing_customer=%d amount_mismatch=%d "+
            "amount_delta_vnd=%d%n",
            s.destination(),
            s.expected(),
            s.rawRows(),
            s.observed(),
            s.missing(),
            s.duplicateExtraRows(),
            s.onTime(),
            s.late(),
            s.missingRequiredCustomer(),
            s.amountMismatches(),
            s.amountDeltaVnd());
    }

    public static void main(String[] args) {
        List<Source> source = sourceManifest();
        List<Delivery> raw = deliveredEvents(source);

        Map<String,Source> sourceById =
            sourceIndex(source);

        Map<Pair,List<Delivery>> grouped =
            deliveryIndex(raw,sourceById);

        Summary crm = audit("CRM",source,grouped);
        Summary billing = audit("BILLING",source,grouped);
        Summary analytics = audit(
            "ANALYTICS",source,grouped);

        print(crm);
        print(billing);
        print(analytics);

        int expected =
            crm.expected()+billing.expected()
            +analytics.expected();
        int rawCount =
            crm.rawRows()+billing.rawRows()
            +analytics.rawRows();
        int observed =
            crm.observed()+billing.observed()
            +analytics.observed();
        int missing =
            crm.missing()+billing.missing()
            +analytics.missing();
        int duplicateExtra =
            crm.duplicateExtraRows()
            +billing.duplicateExtraRows()
            +analytics.duplicateExtraRows();
        int onTime =
            crm.onTime()+billing.onTime()
            +analytics.onTime();
        int late =
            crm.late()+billing.late()
            +analytics.late();

        int sourceMissingCustomer=0;
        for (Source s : source) {
            if (s.customerId()==null
                || s.customerId().trim().isEmpty()) {
                sourceMissingCustomer++;
            }
        }

        assertCount(source.size(),12,"source manifest");
        assertCount(raw.size(),35,"raw delivery rows");
        assertCount(expected,36,"expected pairs");
        assertCount(rawCount,35,"raw by subscriber");
        assertCount(observed,34,"unique delivered");
        assertCount(missing,2,"missing pairs");
        assertCount(duplicateExtra,1,"duplicate extra");
        assertCount(onTime,33,"on-time pairs");
        assertCount(late,1,"late delivered pairs");

        assertCount(crm.observed(),11,"CRM observed");
        assertCount(crm.missing(),1,"CRM missing");
        assertCount(crm.missingRequiredCustomer(),1,
                    "CRM missing Customer ID");
        assertCount(billing.observed(),12,
                    "BILLING observed");
        assertCount(billing.amountMismatches(),1,
                    "BILLING amount mismatch");
        assertCount(billing.amountDeltaVnd(),20000,
                    "BILLING amount delta");
        assertCount(analytics.observed(),11,
                    "ANALYTICS observed");
        assertCount(analytics.late(),1,
                    "ANALYTICS late");
        assertCount(sourceMissingCustomer,1,
                    "source missing Customer ID");

        System.out.printf(Locale.ROOT,
            "TOTAL expected=%d raw=%d observed=%d "+
            "missing=%d duplicate_extra=%d "+
            "on_time=%d late=%d%n",
            expected,rawCount,observed,
            missing,duplicateExtra,onTime,late);

        System.out.printf(Locale.ROOT,
            "delivery_coverage=%d/%d=%s "+
            "ontime_delivered=%d/%d=%s "+
            "ontime_expected=%d/%d=%s%n",
            observed,expected,pct(observed,expected),
            onTime,observed,pct(onTime,observed),
            onTime,expected,pct(onTime,expected));

        System.out.printf(Locale.ROOT,
            "producer_missing_customer=%d "+
            "billing_amount_delta_vnd=%d%n",
            sourceMissingCustomer,
            billing.amountDeltaVnd());
    }
}
~~~

### 17.2. Expected output

~~~text
CRM expected=12 raw=12 observed=11 missing=1 duplicate_extra=1 on_time=11 late=0 missing_customer=1 amount_mismatch=0 amount_delta_vnd=0
BILLING expected=12 raw=12 observed=12 missing=0 duplicate_extra=0 on_time=12 late=0 missing_customer=0 amount_mismatch=1 amount_delta_vnd=20000
ANALYTICS expected=12 raw=11 observed=11 missing=1 duplicate_extra=0 on_time=10 late=1 missing_customer=0 amount_mismatch=0 amount_delta_vnd=0
TOTAL expected=36 raw=35 observed=34 missing=2 duplicate_extra=1 on_time=33 late=1
delivery_coverage=34/36=94.44% ontime_delivered=33/34=97.06% ontime_expected=33/36=91.67%
producer_missing_customer=1 billing_amount_delta_vnd=20000
~~~

### 17.3. Limitations of the sample program

- Java reads no real brokers or consumers; sources and receipts are **synthetically constructed**, not live incident proof.
- `Source` checks **payload consistency**, not financial accuracy against actual collected funds.
- Duplicate O008 receipts are deemed idempotent across **modeled fields only**; production needs **payload hashes, event IDs, schema/build versions**, idempotency verification, and side-effect ledgers.
- Assumes every subscriber receives the full snapshot; filtered subscriptions must build expected pairs from **approved subscription applicability manifests**.
- Where producers publish late, consumer clocks drift, or ACKs precede durable commits, measure **source publish SLA, clock integrity, durable commits, and processing completion** separately.
- `trim()` covers ASCII; multi-language `customer_id` handling needs a shared Unicode normalization policy.
- Percentages use `BigDecimal` while VND uses `long` with `Math.*Exact` overflow checks; fractional currencies require explicit decimal and rounding contracts.
- Never self-generate "golden expectations" from the code under test; production reads independent evidence against approved contracts.
- Neither SQL nor Java was executed during authoring of this guide; formal verification belongs to subsequent testing.

## 18. Semantic accountability when consumers transform data

Failures go beyond dropped messages or flipped bytes. An adapter can alter *meaning* while still clearing schema validation:

| Transformation | Risk | Obligation |
|---|---|---|
| `amount_vnd × 1000` | VND vs thousand-VND scale bug | Preserve units, golden money tests |
| Namespace shift on `customer_id` | Cross-person join corruption | Scope/as-of mapping registry |
| `NULL -> ''` or `'UNKNOWN'` | Masks completeness defects | Preserve NULL semantics and provenance |
| Status enum `PAID -> COMPLETED` | Merges non-equivalent states | Reviewed code-mapping tables |
| Stripping timezone offset | Shifts business dates and SLAs | Explicit event-time/timezone contracts |
| Taking first element of JSON array | Drops child records | Hierarchical grain/path coverage |
| Recomputing amount omitting discounts | Distorts totals | Independent contract calculations |
| Filtering FAIL rows pre-aggregation | Artificially inflates KPIs | Reconcile raw manifests vs canonical sets |
| Scoring history against latest reference | Period-wrong accuracy/integrity | Valid-time snapshots |
| Deduplicating by customer instead of order | Drops valid sibling orders | Exact logical entity keys |
| Ad-hoc PII masking | Corrupts joins or leaks raw data | Security approvals and purpose limits |

**Not every payload mutation is a defect.** Policy-approved transforms (tokenization, schema mapping, FX conversion) are valid when contracts define **semantic equivalence, units, mapping versions, access rights, and evidence**. Comparing raw bytes across an authorized transform creates false defects; verify **standardized values or semantic postconditions** instead.

### 18.1. Source quality and receiving quality do not share one denominator

If one bad source record fans out to three consumers, **source DQ count** is 1 affected source entity, whereas **consumer observation count** is 3 affected delivery pairs. Never multiply by 3 when reporting faulty source business events.

Likewise, when the BILLING adapter introduces an amount mismatch, **BILLING quality** suffers without implicating **original source quality**. Separate:

\[
\operatorname{SourceDefectRate}=
\frac{\#\mathrm{AffectedSourceKeys}}{\#\mathrm{EligibleSourceKeys}},
\]

\[
\operatorname{ConsumerContractFailureRate}_c=
\frac{\#\mathrm{FailedRequiredConsumerChecks}_c}
{\#\mathrm{EvaluatedApplicableChecks}_c}.
\]

Their grains and denominators differ—never add their percentages into a single "total data sharing failure rate."

### 18.2. Accountability when multiple consumers flag the same source flaw

If both CRM and BILLING catch O004 NULL, avoid spawning unlinked duplicate tickets demanding the producer fix O004 twice. Link instead:

- One **source defect incident** at logical source key/version with the root-fix owner.
- Multiple **affected consumer findings** linked to that source incident, each tracking its own gate and impact.
- One **correction event** carrying ID, version, and target subscriber list.
- Per-consumer ACKs and post-correction revalidation per contract.
- Tracking missing or failed subscribers until every recipient confirms completion.

## 19. Runbook: resolving multi-consumer incidents

A `DATA_SHARE_CONTRACT_BREACH` alert must drive **per-consumer recovery, revalidation, and verification**, not blindly yelling "producer replay everything."

### 19.1. Evidence- and accountability-driven workflow

| Step | Action | Accountable / Responsible | Evidence to retain |
|---|---|---|---|
| **1. Detect** | Pin dataset, source, tenant, date, snapshot, destination | DQ / on-call | Alert, `first_seen`, contract |
| **2. Lock scope** | Pull source manifest and effective subscriptions | Source + platform | Source close, expected keys |
| **3. Preserve state** | Pin raw/outbox, receipts, adapter configs, business actions | Involved teams | Hashes, offsets, builds, timestamps |
| **4. Classify** | Missing, late, duplicate, mutated, invalid, rule bug | DQ / control owner | Per-key findings |
| **5. Locate hop** | Find first hop with diverging output or missing commit | Source / platform / consumer | Route traces, checkpoints, DLQs |
| **6. Contain** | Hold billing, quarantine CRM, mark reports provisional | Consumer business owner | Approvals, affected scope |
| **7. Root fix** | Producer correction, route patch, adapter rollback, dedup fix | Root-cause control owner | Change ID, reviewer, tests |
| **8. Safe replay** | Idempotent redelivery per source key and version | Platform + consumer | Replay ID, receipts |
| **9. Revalidate** | Run consumer rules against pinned snapshots | Consumer / DQ owner | PASS/FAIL/UNKNOWN/coverage |
| **10. Reconcile downstream** | Check invoices, actions, reports, ACKs | Consumer owners | Side-effect ledger, restatement |
| **11. Conclude RCA** | Document root mechanism and control gaps | Incident lead + owners | Evidence & confidence level |
| **12. Prevent recurrence** | Golden tests, monitors, contract versions, owner reviews | Governance + engineers | CI runs and SLIs |
| **13. Close** | Every impacted consumer verified complete or bounded exception approved | Business owner | Closure sign-off |

### 19.2. BILLING O007: resolving monetary discrepancy

Since BILLING's payload shifted from **100,000 to 120,000 VND**:

1. **Hold** invoicing or settlement actions on O007 per risk policy.
2. Preserve source snapshot, outbox, adapter input/output, transformer version, consumer receipt, and downstream actions.
3. Reconcile against **authoritative collected-payment records**—never call a synthetic 20,000 VND delta a confirmed financial loss.
4. Replay the exact raw input through the active adapter to prove where mutation happens.
5. Patch or roll back the adapter with versioning, emitting an idempotent correction/replay.
6. Confirm BILLING holds **one canonical order** with zero duplicate invoices or charges.
7. If downstream already acted on the bad amount, evaluate blast radius and issue approved document/report restatements.
8. Close only once business state, receipts, and revalidation pass—never just because a query now shows 100,000.

### 19.3. CRM O012 and ANALYTICS O010: missing deliveries

- Reconcile source manifest vs outbox proof: did the source actually publish?
- Inspect broker offsets/partitions, route versions, subscription scopes, and cutoffs.
- Check inboxes, DLQs, rejected payloads, and consumer checkpoints.
- If the broker held the event yet the consumer missed it, distinguish **routing filter drops** from **consumer outages** via hop logs.
- Repair the fault and replay **strictly the two missing pairs** (or approved scope)—never blindly resend all 12 orders where side effects loom.
- Confirm durable receipts, canonical keys, rule outcomes, and downstream processing.
- Where reports already omitted O010, govern historical restatement and emit a new publication version.

### 19.4. CRM O008: raw retries are not always defects

Two identical receipts for the same logical key may represent permitted **at-least-once delivery**. Verify:

- Does the contract guarantee at-least-once transport or exactly-once business effects?
- Does the canonical consumer sink enforce unique keys on `(event, version)`?
- Were duplicate emails, API calls, or charges emitted?
- Do consumer checkpoints and dedup state survive restarts and rebalances?
- Does the dedup window span late replays?

Never auto-brand retries as business duplicates once idempotency holds, yet still monitor retry rates, cost, and saturation risk.

## 20. Permitted purpose, security, and correction/erasure propagation

Subscriber duties extend well past **receiving bytes**.

### 20.1. Purpose limitation and minimization

1. Approved purposes require **consumer-specific scope**, never sharing blanket permissions across every subscriber.
2. Share **strictly needed fields**: ANALYTICS must not read detailed customer profiles when aggregates suffice.
3. Enforce **RBAC/ABAC**, keeping raw PII out of error findings.
4. Manage **retention and correction/deletion propagation** per policies and active obligations.
5. Maintain an approved inventory of downstream subscribers and third-party processors.
6. Audit new purposes, geographic scopes, roles, and exports.
7. Isolate synthetic canary data from real invoices, alerts, and accounts.
8. Technical RACI **never replaces** legal, privacy, or data-processing reviews where applicable.

### 20.2. Corrections and erasures require per-recipient ACKs

~~~text
source_entity_key
source_event_version
correction_or_deletion_id
reason_and_authority
affected_field_scope
source_effective_time
approved_downstream_recipients
expected_consumer_acknowledgments
consumer_processing_state
failed_or_delayed_propagation_list
revalidation_or_purge_evidence
closure_approval
~~~

Never delete raw audit logs arbitrarily. Retention and deletion must obey approved policies, processing rights, audit duties, and applicable laws—backed by documented decisions and per-sink proofs.

### 20.3. Technical delivery does not grant usage rights

BILLING might receive a field unnecessary for invoicing; technical presence in the payload never grants permission for unrelated marketing or analytics. Similarly, ANALYTICS can check **completeness** using pseudonymized keys without deanonymizing individuals. Governance enforces three gates: **delivery**, **authorization**, and **approved business purpose**.

## 21. Change management when a subscriber updates its contract

Subscriber changes to schemas, required fields, mappings, or SLAs can trigger incidents **without the producer changing a single record**.

| Change | Risk | Required control |
|---|---|---|
| CRM shifts `customer_id` optional -> required | Previously accepted rows now fail gate | Consumer contract and rule versioning |
| BILLING shifts decimal scale | Monetary scale error | Golden money fixtures, dual-run |
| ANALYTICS shifts timezone | Cohort/KPI day shift | Metric/window definition version |
| Producer adds new status enum | Consumer parser fails or mis-maps | Compatibility contract tests |
| Route shifts destination/tenant filter | Missing expected keys | Subscription manifest versioning |
| Broker alters delivery semantics | Retries rise, duplicate side effects | Idempotency tests |
| Consumer shifts ID namespace | Broken joins, key collisions | Mapping-authority approval |
| Source changes authoritative amount | Consistency/accuracy KPIs shift | Source-of-truth decision |
| Contract changes event applicability | Expected 36 no longer valid | New expected-pair manifest |

### 21.1. Schema compatibility does not guarantee semantic compatibility

Adding an optional JSON field stays syntactically valid yet can break strict parsers, expose PII, or alter downstream aggregations. Changing currency precision still parses while silently corrupting meaning.

Verify across five axes:

- **Syntactic:** field paths, types, versions.
- **Semantic:** units, currencies, enums, NULL/unknown rules, reference authority.
- **Operational:** throughput, SLAs, ordering, retries, DLQs, payload limits.
- **Authorization:** approved fields, purposes, retention, residency.
- **Governance:** owners, rule/metric versions, change approvals, migrations.

**Consumer-driven contract tests** verify every subscriber before rollout. Never change payload semantics or subscriptions silently under an unchanged ID/version when historical comparability breaks.

### 21.2. Illustrative release gate

~~~text
source_manifest_contract = APPROVED
subscription_versions = COMPATIBLE
schema_and_field_semantics = PASS
contract_golden_tests = PASS
producer_consumer_idempotency = PASS
canary_expected_delivery_coverage = COMPLETE
billing_amount_transform = VERIFIED
security_purpose_and_acl = APPROVED
correction_and_rollback = TESTED
dashboard_metric_versions = UPDATED
control_ownership_and_oncall = PUBLISHED
~~~

This is an illustrative checklist. Business risk owners set hard gates and time-bounded exceptions—never enforce identical blockers across all telemetry blindly.

## 22. Accountability-aligned SLIs and SLOs

| SLI | Question answered | Ownership point |
|---|---|---|
| Source required-field pass rate | Do emitted payloads satisfy required fields? | Producer |
| Source publish timeliness | Did the producer publish by source cutoff? | Publisher |
| Expected recipient coverage | Do subscribers hold all approved keys? | Integration + consumer |
| End-to-end on-time delivery | Did consumers commit before deadline? | Transport + consumer |
| Adapter semantic parity | Did transforms preserve meaning? | Adapter owner |
| Consumer acceptance correctness | Were invalid records held per policy? | Consumer |
| Idempotent business action | Did retries cause zero duplicate side effects? | Consumer business system |
| Correction ACK coverage | Did corrections land across all subscribers? | Replay owner + consumers |
| Reference readiness | Was authoritative truth closed/complete on time? | Reference owner |
| DQ self-monitor health | Did all checks execute completely and cleanly? | DQ / on-call |
| Incident response MTTA/MTTR | Did owners acknowledge and resolve within SLA? | Incident management |

### 22.1. Never replace all checks with one aggregate SLO

An aggregate **34/36 = 94.44%** hides defects inside the most critical consumer. Preserve:

- Global expected-pair coverage alongside cohort size.
- Per-consumer coverage: **CRM 11/12**, **BILLING 12/12**, **ANALYTICS 11/12**.
- Critical consumer gates (e.g., BILLING amount mismatch triggers urgent investigation despite 100% delivery).
- Exact missing identities rather than counts alone.
- Timeliness from source publication to durable consumer commit.
- Validation coverage plus `UNKNOWN/UNTRUSTED` flags whenever checkers, references, or manifests fail.
- Independent alert-delivery telemetry: catching bugs without on-call acknowledgment remains a control gap.

### 22.2. Illustrative thresholds, not universal standards

~~~text
critical_billing_amount_mismatches == 0
critical_missing_delivery_pairs == 0
source_manifest_closed == TRUE
required_consumer_rule_coverage == 100%
conflicting_duplicate_business_actions == 0
required_correction_ack_coverage == 100%
blocking_reference_conflicts == 0
~~~

These thresholds illustrate sample policy. One **1/12** monetary mutation outweighs hundreds of harmless transport retries, so severity follows **business impact and control risk** rather than percentages.

### 22.3. Splitting latency budgets to isolate delayed hops

Given a 5-minute end-to-end budget from publish to durable consumer receipt:

\[
L_{\mathrm{endToEnd}}
=L_{\mathrm{publish\to broker}}
+L_{\mathrm{route}}
+L_{\mathrm{consumerCommit}}.
\]

Measure against shared causal event IDs and synchronized clocks/ordering. Budgets **locate the slow segment** rather than assigning blame blindly. If a consumer receipts on time yet delays downstream business execution, define a **separate processing SLA**.

## 23. Resolving accountability disputes

### 23.1. Producer claims sent; consumer claims never received

Inspect **outbox commits, broker partitions/offsets, route policies, delivery attempts, and consumer durable receipts**. If logs are absent at any hop, record **`UNRESOLVED`** and assign an incident coordinator rather than blaming by guess.

### 23.2. Consumer blames source; producer blames adapter

Pin identical source event/version, signed source payload, and destination payload; replay the transformer over that exact raw input. Source wrong -> source defect; source clean yet transform wrong -> adapter defect; both match yet BI totals differ -> consumer/metric defect. **Consistency mismatch alone does not establish business accuracy failure.**

### 23.3. Business owner tightens rules retroactively

New policies can mark FAIL on historically passing data. Apply effective-time versioned contracts, re-evaluate with version lineage, and issue formal restatements if applied retroactively—never accuse producers of violating prior contracts under newly minted rules unless contractually specified.

### 23.4. One source defect flagged by three subscribers

One source-key defect maps to three consumer findings. **Do not triple-count source defects by multiplying by subscriber count**, while still auditing each subscriber's consumption and remediation state.

### 23.5. Subscriber wants to repurpose shared feeds

Review **approved purpose, data minimization, authority scope, retention, and downstream access**. Topic visibility does not authorize reuse; new purposes demand explicit approvals and updated contract versions.

## 24. Independent exercise: eight events across SUPPORT and REPORTING

`TICKET_SVC` publishes **8 ticket events** `E01`–`E08` for tenant `T2`, `business_version = 1`, schema `TICKET-V1`. Manifest is closed; all eight events carry distinct keys, publish on time, and subscribe both **SUPPORT** and **REPORTING** to all eight events.

**These are synthetic fixtures unrelated to production data.**

### 24.1. Contracts

| Attribute | SUPPORT | REPORTING |
|---|---|---|
| Eligible source events | E01–E08 | E01–E08 |
| Nonblank phone number | **Mandatory** | Optional |
| Amount matches source | Optional in demo | **Mandatory** |
| Receipt SLA from source publish | <= 5 minutes | <= 5 minutes |
| Logical delivery key | Destination + source event ID/version | Same |
| Idempotent consumer action | Mandatory | Mandatory |
| Correction ACK | Mandatory | Mandatory |

At the source, **E02 has `phone=NULL`** while the remaining seven carry nonblank phone numbers. All source events hold `amount_vnd = 50,000`. `REPORTING` does not treat source amounts as externally verified financial truth; this is a consistency check.

### 24.2. Actual deliveries per consumer

| Source event | SUPPORT | REPORTING |
|---|---|---|
| E01 | On time | On time |
| **E02** | On time, `phone=NULL` from source | On time |
| **E03** | **Two identical raw deliveries** | On time |
| **E04** | On time | **Amount mutated by adapter to 53,000 VND** |
| E05 | On time | On time |
| E06 | On time | On time |
| **E07** | On time | **Arrived after 8 minutes**, breaching SLA |
| **E08** | **No receipt** | On time |

All other deliveries arrived after 2 minutes. Zero conflicting duplicates and zero unexpected keys exist. No evidence shows REPORTING used E04's amount in live financial settlements yet.

### 24.3. Practice questions

1. Specify the **grain** of a source event, raw delivery attempt, and logical delivered pair.
2. How many expected delivery pairs exist across both approved subscriptions?
3. How many **raw receipt rows** vs unique delivered pairs did SUPPORT observe?
4. How many raw rows vs unique delivered pairs did REPORTING observe?
5. Compute total raw arrivals across both destinations.
6. How many unique observed pairs exist across the whole sharing graph?
7. How many missing expected pairs exist? Name exact keys.
8. How many duplicate extra rows exist? Name exact keys.
9. Why do raw rows equal expected pairs here while **failing to prove sufficient coverage**?
10. Compute global delivery coverage with numerator and denominator.
11. Compute SUPPORT delivery coverage.
12. Compute REPORTING delivery coverage.
13. How many unique pairs arrived on time vs arrived late?
14. Compute on-time given delivered.
15. Compute on-time across expected.
16. Compute source phone completeness over the eight source records.
17. Compute phone presence among observed SUPPORT pairs.
18. Compute phone presence across expected SUPPORT pairs.
19. Is E02 `phone=NULL` a source defect or a SUPPORT routing defect?
20. What must SUPPORT do if nonblank phone is a hard acceptance gate?
21. REPORTING E04 received 53,000 vs source 50,000: how many amount mismatches and what total delta?
22. From payload comparison alone, can you conclusively prove the adapter caused it?
23. May 3,000 VND be reported as confirmed financial loss?
24. REPORTING E07 arrived after 8 minutes: how many minutes late against the 5-minute SLA?
25. If source published on time while REPORTING received late, where does investigation start?
26. E03 delivered twice: is it automatically a business uniqueness failure?
27. Who owns guaranteeing idempotent side effects inside SUPPORT?
28. If source published E08 and broker holds an offset yet SUPPORT never committed, which logs must be checked?
29. If mapping shifts `phone NULL -> 'UNKNOWN'` to slip past gates, what is the right fix?
30. Because REPORTING does not require phone, may it claim 100% phone completeness?
31. Sketch SQL finding missing pairs without using `INNER JOIN`.
32. Sketch SQL counting duplicate extra rows.
33. List at least 12 metadata fields required to attribute hop-by-hop accountability.
34. Outline a concise RACI for source E02 missing phone.
35. Outline a concise RACI for REPORTING adapter amount mutation.
36. While source manifests stay open, what status must delivery coverage display?
37. If E08 arrives at SUPPORT past cutoff, how must historical metrics update?
38. When replaying corrected E02 after adding phone, what prevents duplicate side effects?
39. One metric shows 16/16 raw receipts while another shows 15/16 unique pairs: what check comes first before declaring one wrong?
40. List a minimal checklist when a new subscriber wants the same source for a different purpose.

## 25. Suggested answers and explanations

### 25.1. Population, coverage, and timeliness

**Q1.** Source event key: `(tenant,event_id,business_version)`. Raw delivery attempt key: `(destination,delivery_attempt_id)`. Logical delivered pair: `(destination,source_event_id,business_version)` within approved subscription scope; multiple attempts collapse to one pair.

**Q2.** Two consumers × eight source events:

\[
E=2\times8=\boxed{16\ \mathrm{expectedPairs}}.
\]

**Q3.** SUPPORT received E01–E07 plus duplicate E03: **8 raw rows**, yet only **7 unique delivered pairs**.

**Q4.** REPORTING received E01–E08 once each: **8 raw rows**, **8 unique pairs**.

**Q5.** `8 + 8 = \boxed{16}` raw deliveries.

**Q6.** `7 + 8 = \boxed{15}` unique delivered pairs.

**Q7.** Missing **1 pair: `(SUPPORT,E08,v1)`**.

**Q8.** Duplicate extra **1 row** at `(SUPPORT,E03,v1)`. Identical payloads suggest a benign at-least-once retry.

**Q9.** `16 raw = 16 expected` only because duplicate E03 **masked** missing E08. Raw count checks fail; reconcile expected keys against unique actual keys.

**Q10.** Global delivery coverage:

\[
\frac{15}{16}=\boxed{93.75\%}.
\]

**Q11.** SUPPORT `7/8 = \boxed{87.5\%}`.

**Q12.** REPORTING `8/8 = \boxed{100\%}` delivery coverage, **not content correctness**: E04 remains mutated.

**Q13.** SUPPORT has **7 on-time**; REPORTING has **7 on-time, 1 late (E07)**. Total **14 on-time** out of 15 unique delivered, **1 late**, **1 missing**.

**Q14.** On-time given delivered:

\[
\frac{14}{15}\approx\boxed{93.33\%}.
\]

**Q15.** On-time across expected:

\[
\frac{14}{16}=\boxed{87.5\%}.
\]

**Q16.** One NULL out of 8 source records yields source phone completeness:

\[
\frac7{8}=\boxed{87.5\%}.
\]

**Q17.** Among 7 unique received SUPPORT tickets, E02 is NULL and 6 are nonblank:

\[
\frac67\approx\boxed{85.71\%}.
\]

**Q18.** Across 8 expected SUPPORT pairs, 6 are both received and nonblank:

\[
\frac68=\boxed{75\%}.
\]

### 25.2. Root causes, controls, and impact

**Q19.** E02's NULL phone existed at the source, making it a **source content defect** if the source contract requires nonblank phones. SUPPORT routing did not strip it, though SUPPORT still owns acceptance validation.

**Q20.** SUPPORT must **hold, quarantine, or reject per contract**, persist the finding with source key/version, and notify producer and business owners—never invent fake phones or trigger actions on missing fields. Revalidate once corrected.

**Q21.** **One amount mismatch**, delta:

\[
53000-50000=\boxed{+3000\ \mathrm{VND}}.
\]

This is an observed discrepancy vs source, not confirmed financial loss.

**Q22.** Not yet. Inspect signed source payload, outbox, broker payload, route/adapter configs and build versions, REPORTING inbox, and replay to prove which hop first altered the amount.

**Q23.** No. There is no proof yet that REPORTING used the figure in billing/settlement or authoritative ledgers; gather verified business-impact evidence first.

**Q24.** 5-minute SLA, arrived at 8 minutes:

\[
8-5=\boxed{3\ \mathrm{minutes\ past\ SLA}}.
\]

Verify synchronized clocks/offsets first if clock skew is possible.

**Q25.** Start from source publish proof, then walk broker, route, and consumer receipt logs to pinpoint the delayed segment; assign root cause post-trace rather than blaming REPORTING from the symptom.

**Q26.** No. Two identical raw attempts fit normal at-least-once transport; verify whether **duplicate canonical records or business actions** occurred. Where SUPPORT is idempotent, it stays retry telemetry rather than a business uniqueness defect.

**Q27.** The SUPPORT consumer/business system owner guarantees **idempotent processing** by key and business action; the integration platform guarantees transport semantics and attempt metadata.

**Q28.** Inspect broker partition/offset, subscription route/filter version, delivery attempts, network/auth failures, DLQs, SUPPORT inbox, durable commits/ACKs, and checkpoints to separate route failure from consumer outage.

**Q29.** Never mask NULL into `'UNKNOWN'` to bypass hard gates silently. Preserve NULL semantics/evidence; any intentional placeholder requires versioned contracts separating sentinel tokens from real phones.

**Q30.** No. Because REPORTING treats phone as optional, that check is **`NOT_APPLICABLE`** under contract. Never report 100% phone completeness without running a defined, versioned measurement.

**Q31.** Draft SQL:

~~~sql
SELECT e.destination,e.event_id,e.business_version
FROM expected_pairs AS e
LEFT JOIN (
    SELECT DISTINCT
      destination,event_id,business_version
    FROM raw_receipts
) AS a
  ON a.destination=e.destination
 AND a.event_id=e.event_id
 AND a.business_version=e.business_version
WHERE a.event_id IS NULL;
~~~

`expected_pairs` must come from **manifest + approved subscriptions**, never derived from actual receipts. (Illustrative pseudocode over exercise tables.)

**Q32.** Draft SQL:

~~~sql
WITH per_key AS (
  SELECT
    destination,event_id,business_version,
    COUNT(*) AS attempt_n
  FROM raw_receipts
  GROUP BY destination,event_id,business_version
)
SELECT
  COUNT(*) FILTER (
    WHERE attempt_n>1
  ) AS duplicate_groups,
  SUM(GREATEST(attempt_n-1,0))
    AS duplicate_extra_rows
FROM per_key;
~~~

Separate **identical-payload retries** from **conflicting duplicates**; both add extra rows yet carry different risks.

### 25.3. RACI, lineage, and contract changes

**Q33.** At minimum: `source_event_id, tenant_id, entity_key, business_version, source_snapshot_id, source_payload_hash, source_publish_at, outbox_commit_id, topic, partition, offset, route_id, route_version, destination, contract_version, delivery_attempt_id, consumer_receipt_id, received_at, adapter_build_id, consumer_payload_hash, consumer_checkpoint, rule_policy_version, evaluation_id, business_action_id, incident_id, control_owner`.

**Q34.** Source owner **R** for source repair; business data owner **A** for contract rules and correction sign-off; SUPPORT consumer **R** for acceptance/quarantine; DQ/steward **C** on definitions and findings; platform **I/C** for replay. Final A follows approved RACI.

**Q35.** If integration owns the adapter, adapter owner holds **A/R** for semantic transformation; REPORTING owner **R** for contract gate/hold; source owner **C** to confirm source amount; DQ/steward **C** for rules/metrics; business owner **A** for publication/restatement decisions. Do not assign A to platform if REPORTING actually owns the adapter.

**Q36.** **`PROVISIONAL / PENDING`**, since expected universe is unclosed. Do not declare final missing-key breaches from an open window unless a source-close deadline itself breached as a **separate timeliness incident**.

**Q37.** Preserve **history at cutoff** (E08 missing) while recording late arrival with receipt time. Post-replay current coverage hits **100%** (16/16), yet **on-time across expected** stays **14/16 = 87.5%** if E08 missed deadline, and observed late pairs rise from 1 to 2. Version metrics clearly as-of cutoff vs latest generation.

**Q38.** Emit correction `E02-v2` / supersession ID with source authority, expected subscribers, idempotency key, consumer dedup/action reconciliation, per-destination ACKs, fresh validation run, and lineage. Never lump v1 and v2 into same-key duplicates indiscriminately.

**Q39.** First check **grain and denominators**: 16 raw attempts reflect duplicate E03, while only 15 unique pairs delivered because E08 is missing. Both numbers can hold simultaneously if labeled properly; calling raw attempts "delivered unique coverage" is the error.

**Q40.** Verify approved purpose, data minimization, PII/sensitivity, source authority, subscription filters/effective time, contract/schema versions, units/semantics, identity keys, SLAs/ACKs, idempotency, error/UNKNOWN rules, lineage/audit, deletion/correction propagation, RACI owners, golden contract tests, and data access approvals.

## 26. Accountability and impact assessment report template

Multi-team reports must **avoid gut-feel blame**. Minimum sections:

~~~text
assessment_id
dataset_id, source_system, tenant, business_window
source_snapshot_id, source_closed, reference_health
approved_subscription_manifest_version
consumer_contract_versions
expected_logical_events, expected_delivery_pairs
raw_delivery_attempts, observed_unique_pairs
missing_pairs, late_pairs, duplicate_attempts
content_rule_findings, schema/semantic_conflicts
critical_consumer_effects, downstream_action_state
source/transport/transform/consumer evidence links
root_cause_hypotheses, confidence, unresolved_hops
source_quality_owner, integration_owner, consumer_owner
incident_coordinator, business_decision_approver
containment_decision, SLA, corrective_action_ids
replay_generation, correction_version, expected_acks
verified_receipts, revalidation outcomes
historical_restatement_decision, consumer acknowledgments
security/privacy approval, residual_risk, closure evidence
~~~

### 26.1. Sample findings table in the fixture

| Issue | Observed evidence | Root-cause hypothesis | Investigation / fix owner | Required decision |
|---|---|---|---|---|
| O004 `customer_id` NULL | NULL directly in source snapshot | Producer omitted required ID | Sales source owner | Source correction; CRM hold |
| CRM O012 missing | In manifest, absent receipt | Route/filter or consumer ingestion | Integration + CRM, incident coordinator | Hop trace, idempotent replay |
| CRM O008 extra attempt | Two identical-key/payload receipts | At-least-once retry | Platform monitors; CRM dedup owner | Verify zero duplicate side effects |
| BILLING O007 amount +20k | Source=100k; adapter/consumer=120k | Transformation mapping bug | Adapter owner + BILLING risk owner | Hold and replay; verify invoice state |
| ANALYTICS O010 missing | In manifest, absent receipt | Route/filter | Integration + ANALYTICS | Backfill, dashboard restatement |
| ANALYTICS O011 late | +7m30s from publish (+2m30s past SLA) | Queue congestion / route / consumer commit | Delivery pipeline owners | Triage latency segments |

**The +7m30s figure** measures elapsed time from publish `09:00:30` to receipt `09:08:00`, which is **+2m30s past the 09:05:30 deadline**. Do not confuse this with the **3-minute lateness** in the second exercise where E07 took 8 minutes against a 5-minute SLA—both scenarios use distinct timestamps.

Tables may state **root-cause hypotheses** immediately, yet must not claim `VERIFIED` until trace, build, and replay proofs arrive. Assign investigation owners upfront while letting evidence settle final fault.

### 26.2. Distinguishing "impacted system" from "system authorized to fix"

When O007 mutates en route to BILLING, BILLING suffers the impact while the **adapter owner may fix the root bug**—yet BILLING must still prevent issuing unverified invoices. When ANALYTICS misses O010, the subscriber must warn viewers and restate reports while the route owner repairs filters. Incidents therefore separate ownership fields cleanly:

~~~text
fault_origin_owner = integration_adapter
detection_control_owner = billing_validation
business_impact_owner = billing_business
remediation_owner = integration_release
replay_owner = platform_delivery
consumer_reconciliation_owner = billing_data
incident_coordination_owner = platform_oncall
approval_owner = finance_business_owner
~~~

Role labels are illustrative. **Never assign a blanket "A" for the whole incident** when distinct decisions carry distinct owners; split concrete tasks and track each state.

### 26.3. Evidence maturity states in incident reports

| Status | Meaning |
|---|---|
| `OBSERVED` | Symptom verified (e.g., missing key or amount delta) |
| `HYPOTHESIS` | Candidate mechanism under log/control review |
| `REPRODUCED` | Replicated over pinned inputs, snapshot, and build version |
| `VERIFIED_ROOT_CAUSE` | Exact faulty hop, code, or config proven |
| `REMEDIATED` | Fix/replay finished, though downstream recovery may remain |
| `VALIDATED_CLOSED` | Acceptance, side-effect reconciliation, and approvals complete |
| `UNRESOLVED` | Evidence lacking or conflicting; collector owner assigned |

**An incident can be mitigated before root cause is proven**, or know its root cause before downstream recovery finishes. Never collapse both into one `SUCCESS` flag.

## 27. Checklist for multi-system data sharing governance

### 27.1. Source, authority, and publication

- [ ] Designated source data owner and publishing owner per dataset/domain.
- [ ] Terminology, entity grain, business keys/versions, and schemas explicitly defined.
- [ ] Authoritative source specified for every critical business attribute.
- [ ] Source manifests, source-close checkpoints/watermarks, and window scopes maintained.
- [ ] Raw/source payload hashes, publish timestamps, and outbox commits traceable.
- [ ] Source completeness/validity contracts enforced beyond syntax parsing.
- [ ] Reference timestamps, namespaces, and currencies specified for accuracy/integrity checks.
- [ ] Producer supports versioned corrections and honors retention before purging raw data.
- [ ] Source validation controls cannot be silently disabled on deployment.

### 27.2. Subscriptions, transport, and integration

- [ ] Every subscriber holds versioned contracts, approved purposes, and eligible event scopes.
- [ ] Expected-pair manifests generated across **destination × source logical event/version**.
- [ ] Source, routes, and consumers persist correlation IDs and checkpoints.
- [ ] Delivery attempts, retries, DLQs, and durable consumer receipts tracked separately.
- [ ] At-least-once vs exactly-once business effect and idempotency rules defined.
- [ ] Full payload/semantic invariants compared pre- and post-transform.
- [ ] Route/adapter config hashes, build versions, and owners recorded.
- [ ] Delivery coverage reconciles unique manifest keys, never raw row counts.
- [ ] Missing, late, duplicate, conflicting, and unexpected deliveries reported distinctly.
- [ ] SLAs anchored to approved timestamps across event time, publish time, and durable commit.
- [ ] Subscription or filter edits pass compatibility tests and impact analysis.
- [ ] Scoped replay controls enforce throttling, auditing, and downstream ACKs.

### 27.3. Consumer acceptance and business usage

- [ ] CRM, BILLING, and ANALYTICS define purpose-specific field/rule applicability.
- [ ] Consumers validate schemas, semantic units, business states, and keys/versions.
- [ ] `Invalid`, `UNKNOWN`, and `NOT_EVALUATED` remain isolated—never silently mapped to PASS.
- [ ] Critical workflows enforce holds, quarantine, or approved exception procedures.
- [ ] Consumers enforce idempotency on logical event / business action keys.
- [ ] Consumers acknowledge **durable commits**, not merely network packet ACKs.
- [ ] Reprocessing never emits duplicate emails, invoices, or settlements.
- [ ] BI/dashboards trace metric IDs, definition versions, numerators/denominators, and as-of cutoffs.
- [ ] Consumers maintain runbooks for recovery, late arrivals, and historical restatements.
- [ ] Financial totals reconcile against **independent external authority** when evaluating accuracy.

### 27.4. Governance, authority, and accountability

- [ ] RACI names one clear **A per control/decision**, avoiding vague "shared" entries.
- [ ] Separate fault-origin owner, detector owner, business-impact owner, and remediation owner.
- [ ] Data sharing purposes, access controls, and retention approved per subscriber.
- [ ] PII, financial data, and sensitive attributes locked to least privilege.
- [ ] Audits log consumer onboarding, schema shifts, out-of-purpose use, and privilege grants.
- [ ] Root cause marked `VERIFIED` strictly on evidence, never guessed from consumer table names.
- [ ] Incidents carry correlation keys so one source defect never triples source defect counts.
- [ ] Quality findings, failed delivery pairs, raw attempts, entities, and actions counted distinctly.
- [ ] SLIs/SLOs bind rule version, source scope, owner, time window, and denominators.
- [ ] Measure hop-by-hop lag from publish to durable commit, not dashboard freshness alone.
- [ ] Track action owners, deadlines, escalations, approvals, and affected-consumer notices.
- [ ] Track correction propagation, deletion, replay, restatement, and subscriber ACKs.
- [ ] Keep incidents open until downstream affected state recovers—never close solely on code merge.

### 27.5. Golden tests and post-remediation verification

- [ ] Golden tests cover **missing deliveries**, not just expected raw counts.
- [ ] Golden tests cover **same-payload retries** and **conflicting duplicates**.
- [ ] Golden tests cover **adapter mutations** breaking semantics while passing schemas.
- [ ] Golden tests cover source NULL `customer_id` alongside consumer-specific field rules.
- [ ] Golden tests cover **late arrivals** and missing-at-cutoff shifting to late-after-replay.
- [ ] Golden tests cover mismatched route/tenant/schema/contract versions.
- [ ] Golden tests cover reference outages -> `UNKNOWN`, never fake FAILs.
- [ ] SQL and Java reconcile **exact expected keys, receipts, and verdicts**, not aggregate ratios alone.
- [ ] Synthetic canary events stay isolated from live customer notifications and billing.
- [ ] Post-fix per-consumer metrics clear breaches across impacted scopes.
- [ ] Alert routes and on-call acknowledgment paths tested against silent drops.
- [ ] Residual risks, time-bounded exceptions, and closure proofs documented.

## 28. Summary: sharing data means sharing control rights and obligations

1. **Data owners, source owners, transport owners, adapter owners, consumer owners, and business decision owners** hold distinct duties even over the same event.
2. **Source content quality** is distinct from **delivery reliability**, **transform fidelity**, and **appropriate consumer usage**.
3. A source defect like O004 blank `customer_id` stays with the producer to fix, yet CRM owns detecting and blocking propagation.
4. Missing CRM O012 and ANALYTICS O010 require tracing `outbox -> broker -> route -> consumer` to isolate the failing hop before assigning blame.
5. BILLING O007 `+20,000 VND` is a **payload consistency mismatch**, not automatically a verified financial loss.
6. CRM O008 delivered twice may be valid at-least-once retry; **never allow retries to create duplicate side effects**.
7. ANALYTICS O011 delivered yet **missed SLA**—never count late receipts as on-time delivery success.
8. The demo contains **12 source orders × 3 subscribers = 36 expected logical pairs**, yielding **35 raw deliveries, 34 unique pairs, 2 missing, and 1 duplicate extra row**.
9. Delivery coverage is **34/36 = 94.44%**, on-time given delivered **33/34 = 97.06%**, and on-time across expected **33/36 = 91.67%**—each metric preserving its distinct denominator.
10. **RACI binds per control/decision**, avoiding blanket single owners when remediation, detection, and approval diverge.
11. **Source manifests, contract versions, raw payloads, outboxes, routes, consumer receipts, adapter builds, and business actions** build the proof chain establishing accountability.
12. A symptom at a consumer **neither proves consumer fault** nor excuses the consumer from validating incoming data.
13. When hop telemetry is missing, appoint an incident coordinator and mark **`UNRESOLVED / PENDING_EVIDENCE`** rather than guessing fault.
14. Sensitive data sharing demands **purpose limitation, minimization, authorization, and correction/deletion propagation** alongside DQ checks.
15. **Corrections and replays must be idempotent, versioned, and per-consumer ACKed**; fixing the source alone never repairs already-emitted downstream outputs.
16. PostgreSQL reconciles expected/actual key sets, defects, transform deltas, lateness, and ledgers; Java 17 independently verifies counters and invariants.
17. Discovering a bug in RCA without restoring downstream invoices and reports leaves **remediation incomplete**.

**Final control check:** *"When three systems consume the same record, can we prove it was created validly, delivered completely, transformed faithfully, checked thoroughly, used under right permissions, repaired when wrong—and pinpoint exactly who must act at each step?"* Answering this question anchors **Quality Governance** inside **DATA_QUALITY**, giving every dimension—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—clear definitions, verifiable evidence, and explicit accountability across the entire data-sharing lifecycle.
