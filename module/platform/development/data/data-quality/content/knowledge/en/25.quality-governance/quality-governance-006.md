# Establishing Quality Agreements Between Providers and Consumers

A data provider asserts: "I delivered the orders dataset at 10:18, and every job succeeded." The finance consumer replies: "This dataset still cannot settle because 50 source events are missing and 25 records failed rules." Meanwhile, the operations team asks to show a **preview containing only accepted events**, with clear warnings and an expiration time.

Without an agreement, three teams easily argue over the single word **"enough"**: the provider means the file arrived, the pipeline team means checks finished running, and finance means insufficient for ledger posting. An actionable quality agreement must define **what is delivered, committed quality levels, verifiable evidence, evaluation timestamps, decision authorities, breach handling, and change management**.

The lesson **"Establishing Quality Agreements Between Providers and Consumers"** belongs to the **Quality Governance** chapter of the **DATA_QUALITY** module. The module evaluates data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness** rather than format alone; learners practice data profiling, rules, metrics, anomalies, quarantine, SQL/Java, and pipeline monitoring. This lesson applies those techniques to construct **two-way commitments that are measurable, auditable, and actionable upon breach**.

> **Core thesis:** An agreement between provider and consumer is not a vague promise of "99% good data." It is a **versioned contract covering population, semantics, measurements, thresholds, deadlines, non-waivable conditions, evidence, and remediation workflows**. Passing technical checks **does not automatically** permit every consumer to use the data.

All percentages, deadlines, record counts, and personnel in this lesson's examples are **synthetic learning assumptions**, not universal SLAs, legal advice, or mandatory standards for every organization.

## 1. Learning Objectives

After this lesson, you can:

1. Separate **source→data-product agreements** from **data-product→consumer agreements**, avoiding misattributed blame across layers.
2. Clearly identify provider, consumer, **Data Owner, Steward, Custodian, Producer, Consumer Owner, Reference Owner, Security Owner**, and each party's authority.
3. Author a **data quality agreement** with object/grain, semantic schema, coverage, validity, accuracy, consistency, uniqueness, timeliness, source manifest, lineage, and ownership.
4. Define **SLIs/SLOs/SLAs** with unambiguous denominators, populations, as-of times, finality, exclusions, thresholds, deadlines, and evidence.
5. Distinguish **observation**, **breach**, **incident**, **exception/waiver**, **remediation**, and **consumer readiness**.
6. Design **hard gates** and distinct conditions for Finance and Ops without letting aggregate scores mask critical defects.
7. Compute receipt coverage, quarantined rate, accepted/expected, decision coverage, retry count, and key/value parity.
8. Write PostgreSQL 15+ SQL to build the fixture, compute metrics, and report outcomes by **agreement version**.
9. Write Java 17+ evaluating evidence, effective intervals, exception approvals, source/provider breaches, and data-usage decisions.
10. Conduct negotiations, contract changes, incident notices, backfills/restatements, periodic reviews, and boundary testing.

## 2. A Quality Agreement Is Not Merely a Data Schema

A **schema contract** describes which fields, types, and sometimes nullability exist. A **data quality agreement** goes further:

| Question | Schema Check Alone | Quality Agreement |
|---|---|---|
| Is `amount_minor` numeric? | Can check | Also requires unit, precision, business rules, verification authority |
| Are there 2,350 rows? | Can count | Must know how many **unique events the source expected** and on which key |
| Is every `merchant_id` a string? | Can check | Must verify merchant is effective in reference snapshot at event time |
| Was there an update? | File/table exists | Must compare against **committed cycle deadline** and consumer publication |
| Are there no duplicate physical rows? | PK can check | Requires **business identity, retry/correction semantics** |
| Did the pipeline return `SUCCESS`? | Log exists | Does not prove accepted facts match keys/values or consumer readiness |
| Who is accountable? | Usually omitted | Names owner, on-call, response SLA, approver, escalation |
| On violation? | Job logs `FAIL` | Defines incident, action, evidence, repair, exception, and notification |

**Valid schema is necessary, not sufficient.** For example, a dataset may have valid integer `amount_minor` types while 15 records carry negative amounts incompatible with `SALE` transactions in this lesson, and 10 more reference nonexistent merchants.

## 3. Two Commitment Boundaries in a Data Supply Chain

```text
SOURCE / PRODUCER
  ORDER_API
  │
  │ A1: source → receiving data product
  │     schema/identity, manifest, completeness,
  │     delivery deadline, source corrections, retry rules
  ▼
RAW + QUALITY GATE
  delivered attempts → unique events
  → decisions / quarantine
  │
  │ operational contract:
  │     rule/reference version, event-key coverage,
  │     lineage, recovery, no silent dropping
  ▼
ACCEPTED FACT + OUTBOX
  │
  │ A2: curated provider → consumer
  │     usable population, exact keys/values,
  │     publication deadline, privacy, revision,
  │     ready vs limited preview
  ├─────────────────► FINANCE_SETTLEMENT
  │                    complete final settlement
  └─────────────────► OPS_DASHBOARD
                       accepted-only provisional preview
```

**`A1` – Input agreement:** Source Producer commits to delivering expected counts/identities, matching schema and semantics, complete before cutoff, with manifest/ack. This gives the **data product** verifiable raw inputs.

**`A2` – Output agreement:** The data product provider commits to delivering projections at the exact grain, rule/reference versions, accepted→published key/value parity, and **per-consumer** criteria.

Distinguish **source breaches** from **data product breaches**. Missing 50 source events is an `A1` issue; a sink emitting an extra row is an `A2` implementation issue; both can occur simultaneously. Accurate accepted facts **do not erase an `A1` failure**.

### 3.1. A Provider Can Simultaneously Be a Consumer

The team building `orders_curated` is a **consumer** of `ORDER_API` and a **provider** to Finance/Ops. Their accountability sits on both boundaries. Never shift upstream source gaps onto Finance merely because Finance spotted the symptom.

### 3.2. Never Turn Contracts Into Error-Hiding Licenses

Agreements must specify **exception** policies, yet granting a preview exception does not mean the provider met its source SLO. Four states can coexist simultaneously:

- `A1_PROVIDER_BREACH`: receipt coverage missed target.
- `A2_FACT_PARITY_PASS`: accepted projection was materialized accurately.
- `FINANCE_NOT_READY`: missing source events / invalid rules.
- `OPS_READY_WITH_LIMITATIONS`: authorized, time-bounded, accepted-only preview.

A single phrase "dataset `PASS`" cannot express these four states.

## 4. Who Signs and Who Executes?

| Role | Responsibility in the Agreement |
|---|---|
| **Source Producer/Source Owner** | Commits to identity, manifest, schema, delivery calendar, source fixes, and evidence |
| **Data Product Owner** | Accountable for semantics, reliability, and quality posture of the data product |
| **Data Steward** | Standardizes metrics, documents rules/thresholds, profiling, issue triage, quality reports, and audits |
| **Data Custodian/Platform Owner** | Operates ingest, dedup, staging, quarantine, transactions, publication, monitoring, and recovery |
| **Reference Data Owner** | Manages merchant/currency/reference versions, effective intervals, and authoritative mappings |
| **Consumer Owner – Finance** | Defines settlement standards and holds Finance `READY`/`BLOCK` authority |
| **Consumer Owner – Ops** | Defines preview purpose, acceptable gap bounds, and mandatory disclosures |
| **Security/Privacy Owner** | Defines access controls, data classification, and non-waivable hard gates |
| **Incident Owner/On-Call** | Coordinates breaches, response, escalation, tracking, and recovery verification |

**Policy signers are not necessarily SQL operators.** Each clause needs **`A` (Accountable)** for decisions, **`R` (Responsible)** for execution, **`C` (Consulted)**, and **`I` (Informed)**. When **dual independent approvals** are required, specify a separate approval workflow rather than placing two conflicting `A`s on one RACI action.

### 4.1. Minimal RACI for Signing and Operating Agreements

| Action | Source Owner | Data Owner | Steward | Custodian | Consumer Owner |
|---|---|---|---|---|---|
| Commit source manifest/delivery | **A/R** | C | C | R for connector | I |
| Define data product metrics and rules | C | **A** | **R** | C | C |
| Implement metrics/quality gates | C | C | C/R | **A/R** | I |
| Approve consumer readiness | C | C | R provides evidence | R enforces | **A** |
| Approve accepted-only waiver | C | **Mandatory co-approver** | R drafts risk note | R enforces | **A + approver** |
| Repair reference authority | C | C | C/R | R deploys | I |
| Close source breach | **A** | C | R verifies evidence | C | I |
| Close consumer impact | C | C | R verifies | R publishes/replays | **A** |

This RACI is illustrative: local organizational charters may vary, yet **never default schema-change or waiver approval to whoever holds database admin privileges**.

## 5. Agreements Must Specify "Which Data"

A data quality agreement should identify:

```yaml
agreement_id: A2-ORDERS-FINANCE-v1
agreement_layer: CURATED_TO_CONSUMER
provider: orders_curated
provider_owner: orders-data-owner
consumer: FINANCE_SETTLEMENT
consumer_owner: finance-data-owner
source_systems: [ORDER_API]
tenant_scope: T1
data_product: orders_curated
business_grain: tenant+source_system+event_id
dataset_semantic_version: orders-v3
amount_unit: VND minor units
event_time_field: event_at
event_time_timezone: UTC
event_window_convention: "[start,end)"
reference_policy: merchant effective at event_at
publisher_revision_policy: approved-revision-only
effective_from: 2026-12-01T00:00:00Z
effective_to: null
agreement_status: ACTIVE
approval_ref: agreement-demo-finance-01
```

This is an **illustrative design template**, not a mandatory schema. Define **business grain** precisely: an `event_id` sits in `tenant+source`, while an `order_id` can span multiple events (created/updated/canceled). Mixing grains breaks uniqueness metrics.

### 5.1. Population Scope Must Remain Invariant During Measurement

An agreement may apply strictly to:

- Tenant `T1`, source `ORDER_API`.
- `SALE_SUBMITTED` events within a UTC window.
- Events conforming to valid schema versions.
- Mandatory partitions declared in the source inventory.
- A specific revision of curated data.
- Finance or Ops under distinct purposes.

Never alter population between **baseline/actual**, **numerator/denominator**, or provider and consumer without bumping the **metric version**.

### 5.2. Role of the Source Manifest

A **verified manifest** is stronger evidence than `COUNT(raw)` of "how many events the source should have sent". If the manifest provides only an expected count, you can report **missing `N` events by count**, yet **cannot deduce individual missing event IDs**. Exact key reconciliation requires a **key list, hash tree, or snapshot checksum**.

## 6. SLIs, SLOs, and SLAs Are Related, Not Identical

- **SLI – Service Level Indicator:** clearly defined observable measure, e.g., `observed_unique/verified_expected_unique`.
- **SLO – Service Level Objective:** target for an SLI, e.g., receipt coverage **≥ 99.5%** on time per batch.
- **SLA – Service Level Agreement:** mutually accepted commitment specifying **accountability, scope, deadlines, notice/remediation procedures, and breach consequences**. Not every internal SLO is a legally binding SLA.
- **Hard quality gate:** mandatory condition—such as zero amount/key fact mismatches or zero cross-tenant leaks—**never offset by average scores**.
- **Error budget:** permissible deviation under a defined SLO, **not a license to consume data violating critical rules**.

### 6.1. Defining an SLI with All Eight Attributes

```text
metric_id, metric_version
population and identity grain
numerator, denominator
time window, as_of, finalization status
measurement method and source-of-truth
threshold, comparator and unit
excluded records and exception policy
evidence/ref, owner and decision policy
```

For instance, `completeness=98%` alone cannot tell which side breached. If it is source receipt coverage against a 99.5% target, it is a breach. If it is raw decision coverage, 98% means items are still pending. If it is not-null ratio on an optional column, consumers may be unaffected.

### 6.2. Right Denominator Matters More Than Pretty Dashboards

Given verified manifest `expected_unique=2,400` and unique raw received `2,350`:

\[
receipt\_coverage = \frac{2350}{2400}
=0.979166\ldots=97.9167\%.
\]

If 2,370 delivery attempts arrived due to 20 retries, `2370/2400 = 98.75%` **is not receipt coverage**, because physical deliveries do not share grain with expected unique events.

If the manifest is unclosed or unverified, never take `raw_count` as expected and report 100%. The proper status is **`UNKNOWN_MANIFEST`**, even if the metric collector succeeded.

## 7. Quality Dimensions Must Be Negotiated Individually

A balanced agreement covers at least:

| Dimension | Illustrative SLI or Rule | Must Be Agreed with Consumer |
|---|---|---|
| **Completeness** | Raw unique / verified expected | How source generates expected, deadlines, missing partitions |
| **Validity** | Events passing required types/domain rules / assessed | Required fields, nullability, enums/amount sign |
| **Accuracy** | Amounts reconciled to ledger/source truth | Independent verification source, sampling, tolerance |
| **Consistency** | Amount/currency/reference match, inter-table parity | Units, timezone, effective reference version |
| **Uniqueness** | Unique business keys, retry/hash conflicts | Event identity, corrections, duplicate delivery semantics |
| **Timeliness** | Source delivery/publication deadlines; per-partition lag | Calendar, timezone, grace, as-of, and consumer cutoff |
| **Lineage/reproducibility** | Snapshot/version/hash present | Requirements for RCA/replay and audits |
| **Security/governance** | Zero unauthorized/cross-tenant exposure | Classification, access rights, retention, waivability |

**Never replace everything with one composite defect rate.** A 0.01% data leak still triggers security `BLOCK`; 99.9% valid rows can still hide **wrong monetary totals for a major customer**.

### 7.1. Sample Evidence and Threshold Clause

```yaml
metric_contract:
  id: dq.source.receipt_coverage
  version: v1
  population: source unique business events by tenant/source/window
  numerator: unique raw events received by source cutoff
  denominator: verified expected unique from closed manifest
  target: ">= 0.995"
  reporting_unit: ratio
  as_of_rule: source cutoff 10:16Z for W0
  empty_denominator_policy: distinguish EMPTY_VALID from UNKNOWN
  hash_conflict_policy: BLOCK
  evidence:
    - closed_verified_manifest
    - raw_identity_set
    - delivery_attempt_log
  primary_accountable: source-owner
  monitor_responsible: data-platform
  notification: incident on breach, no silent suppression
```

A single row `threshold=0.995` in a table does not make a contract complete without specifying **measurement timestamp and denominator source**.

## 8. Fixture: One Source Window, Two Partitions, Two Consumers

Assume source `ORDER_API`, tenant `T1`, data product `orders_curated`, window:

```text
window_start_utc             2026-12-10T10:00:00Z
window_end_utc               2026-12-10T10:10:00Z
source_receipt_cutoff        2026-12-10T10:16:00Z
manifest_closed_verified_at  2026-12-10T10:16:00Z
curated_build_completed_at   2026-12-10T10:18:00Z
finance_required_cutoff      2026-12-10T10:20:00Z
ops_preview_deadline         2026-12-10T10:30:00Z
as_of                       2026-12-10T10:25:00Z
ops_preview_release_at       2026-12-10T10:24:00Z
```

At as-of, the **source manifest is closed and verified**, across 2 partitions:

| Partition | Verified Expected Unique | Observed Unique | Accepted | Quarantined | Gap |
|---|---:|---:|---:|---:|---:|
| P0 | 1,200 | 1,200 | 1,200 | 0 | 0 |
| P1 | 1,200 | 1,150 | 1,125 | 25 | 50 |
| **Total** | **2,400** | **2,350** | **2,325** | **25** | **50** |

There are **2,370 delivery attempts**: 2,350 initial unique events and 20 retries with identical `(tenant,source,event_id,payload_hash)`. Source tables have zero hash conflicts in the fixture.

### 8.1. Breakdown of 25 Quarantined Events

| Primary Reason | Unique Events | Responsible for Investigation |
|---|---:|---|
| `INVALID_AMOUNT` | 15 | Source Producer + business domain owner |
| `UNKNOWN_MERCHANT_REFERENCE` | 10 | Reference Data Owner/Steward |
| **Total** | **25** | Data Steward consolidates evidence |

Here 25 events were observed **yet rejected**; 50 events in the manifest **have not arrived** and have unknown contents. Never assign those 50 unarrived events to quarantine reason codes.

### 8.2. Reconciling the Accepted Projection

Assume all 2,325 accepted events have `amount_minor = 20000`, `currency = VND`, and each accepted event maps to one fact key:

\[
\text{accepted amount}
=2325\times20000=46\,500\,000\text{ VND}.
\]

The curated fact candidate has **2,325 keys**, **0 missing/extra keys**, and **0 value/currency mismatches**, also totaling **46,500,000 VND**.

**This is the reconciled accepted projection**, **not** the authoritative monetary total of all 2,400 expected source events, because 50 events never arrived and 25 defective events were excluded. Never infer settlement completeness from 46,500,000.

## 9. Computing All Fixture Metrics

### 9.1. Receipt Coverage

\[
\frac{2350}{2400}=97.916666\ldots\% .
\]

`P0` reaches `1200/1200 = 100%`. `P1` reaches `1150/1200 ≈ 95.8333%`. Under policies with **per-partition gates**, `P0` cannot offset `P1`.

### 9.2. Decision Coverage

\[
\frac{2325+25}{2350}=100\%.
\]

All **received events** received a decision. This **does not prove** the source delivered everything.

### 9.3. Observed Quarantine Rate

\[
\frac{25}{2350}=1.0638298\ldots\%.
\]

The illustrative source/provider SLO requires `<= 0.5%`: **breached**. The Ops preview contract allows `<= 2%` over evaluated observed events: **within bounds**, provided other hard gates pass.

### 9.4. Accepted Share and Usable Coverage

\[
accepted\_share = \frac{2325}{2350}
\approx98.93617\%;
\]

\[
usable\_vs\_source\_expected
=\frac{2325}{2400}
=96.875\%.
\]

These are **two distinct metrics**. Never report `2325/2350` as "source completeness".

### 9.5. Retry Attempt Share

\[
extra\_attempts=2370-2350=20;
\]

\[
retry\_attempt\_share=\frac{20}{2370}
\approx0.84388\%.
\]

This is the **extra delivery attempts share**, not a business duplicate rate. When hash conflicts `> 0`, stop treating retries as benign and handle **`PAYLOAD_CONFLICT`**.

### 9.6. How Many Records Would Rescue the SLO?

Source SLO `receipt >= 99.5%` on 2,400 expected requires at least:

\[
2400\times0.995=2388\text{ unique events}.
\]

With 2,350 received, **at least 38 additional unique events** are needed to clear the SLO. Yet Finance's 100% expected-unique requirement needs **all 50 events** (plus resolving other errors).

Observed quarantine SLO `<= 0.5%` on 2,350 assessed permits at most **11 quarantined events** (`0.005 × 2350 = 11.75`, integer bound `<= 11`). With 25 today, **at least 14 affected events** must be resolved to meet that limit **at the same denominator**, whereas Finance requires **0 unresolved quarantines**. Never delete bad raw records to shrink the numerator: repair data/rules with approval and replay with audit.

## 10. Concrete Clauses Between Source and Receiver

An **`A1` provider-input agreement** may include:

| Clause Code | Commitment | Evidence | Accountable |
|---|---|---|---|
| `A1-ID` | Business key `tenant+source+event_id`; identical-hash retry no-op; differing-hash conflict | Delivery logs, hash fingerprints, unique IDs | Source Owner + ingestion Custodian |
| `A1-SCHEMA` | Field names/types, semantic version, VND minor amounts, UTC timestamps | Schema registry, validation outcomes | Producer |
| `A1-MANIFEST` | Verified manifest expected count and partition inventory for `W0` | Source manifest ID, version, signoff | Source Owner |
| `A1-COVERAGE` | Receipt `>= 99.5%` by `10:16Z` (example) | Unique raw vs. manifest expected | Source Owner |
| `A1-RULE` | Source-invalid rate `<= 0.5%` on assessed unique, with clear reason attribution | Rule version, quarantine breakdown | Producer + Data Steward |
| `A1-LATENCY` | Source snapshot/manifest verified prior to cutoff | Source timestamps/transaction commits | Source Owner |
| `A1-REPAIR` | Breaches create tickets, owner, ETA/communication, immutable correction IDs | Incident + backfill manifest | Producer |
| `A1-CHANGE` | Schema/schedule/identity edits require notice and version/effective date | Change request + consumer acknowledgments | Producer/Data Owner |

**`A1-RULE` is an observed quality limit at the intake boundary**—do not automatically blame the producer for every quarantine. Here 15 `INVALID_AMOUNT` belong to the source, while 10 `UNKNOWN_MERCHANT_REFERENCE` may stem from a **stale reference dataset**. Contracts need **attribution/triage** so producers are not unfairly penalized and receivers do not blame the source for everything.

### 10.1. Repair Clauses Must Specify How Fixes Happen

"Deliver accurate data" is too vague. Specify:

- Keep raw immutable with lineage.
- Corrections carry `source_event_version` or event revision.
- Idempotent replay; never duplicate effects when the receiver already ACKed/committed.
- Update manifest/snapshot versions with approval.
- Distinguish **repair source**, **repair reference**, **revalidate rule**, and **restate publication**.
- Notify consumers if historical data changes.

## 11. Clauses Between Data Product and Finance

Finance Settlement posts accounting entries, so the sample contract mandates:

| Code | Condition | Form |
|---|---|---|
| F1 | Verified source manifest and full `expected_unique = observed_unique` | **Hard gate** |
| F2 | `quarantined_unique = 0` for settlement scope | **Hard gate** |
| F3 | All raw events decided, zero `PENDING`/`UNKNOWN` | Hard gate |
| F4 | Accepted→published fact keys, amounts, and currencies exact | **Hard gate** |
| F5 | Zero payload ID/hash conflicts or critical reference ambiguity | Hard gate |
| F6 | Zero cross-tenant/privacy/access violations | Non-waivable |
| F7 | Publisher releases approved revision before `10:20Z` | Timeliness hard gate |
| F8 | Manifest/rule/ref/consumer contract versions and audits present | Evidence gate |

**`W0` outcome:** 2,350/2,400 raw and 25 quarantined ⇒ **`FINANCE_NOT_READY` / `BLOCK`**. Even though candidate build finished at `10:18`, **Finance publication must not occur**; this also triggers a **consumer deadline breach** if unmet by `10:20`.

**Correctness of 2,325 accepted facts is insufficient to settle 2,400 expected source events.**

## 12. Preview Clauses Between Data Product and Ops

Ops Dashboard is for **operational visibility**, not settlement. A **limited preview** can be agreed as follows:

| Code | Condition | Threshold / Measure |
|---|---|---|
| O1 | Manifest verified/closed | Source evidence present |
| O2 | Receipt coverage vs. source expected | `>= 97%` |
| O3 | Observed quarantine rate | `<= 2%` |
| O4 | Usable coverage accepted/expected | `>= 95%` |
| O5 | Accepted→fact key/value/currency parity | **0 mismatches** |
| O6 | All invalid/unknown references stay quarantined, undisplayed | Accepted-only enforced |
| O7 | Security/privacy/cross-tenant incidents | **0, non-waivable** |
| O8 | Data Owner and Ops Consumer Owner approve identical scope | **Dual valid approvals** |
| O9 | Preview states source gap, excluded counts, as-of, owner, purpose | Mandatory disclosure |
| O10 | Expired or approval revoked | Halt preview/cache |
| O11 | Never used for Finance or accounting ledgers | Purpose limitation |

On the fixture:

- `receipt = 97.9167% >= 97%`;
- `quarantine = 1.0638% <= 2%`;
- `accepted/expected = 96.875% >= 95%`;
- `fact parity = 0`;
- with approvals and security `PASS` → **`OPS_READY_WITH_LIMITATIONS`**.

**Ops preview is a controlled use-case exception**; it does not erase the `A1` `99.5%`/`0.5%` breach. Source Owner must still fix missing/quarantined items, and Finance stays `BLOCK`.

## 13. Separating Evidence Sources, Measurement States, and Conclusions

Never store a single `status=PASS` column for everything. Maintain:

```text
measurement_status:
  FINAL | PROVISIONAL | UNKNOWN | MISSING_MEASUREMENT

source_agreement_status:
  MET | BREACHED | NOT_DUE | UNKNOWN

technical_quality_status:
  VALIDATED | BLOCKED | UNKNOWN

consumer_readiness:
  READY | READY_WITH_LIMITATIONS | BLOCK | UNKNOWN

exception_status:
  ACTIVE | REVOKED | EXPIRED | NOT_APPLICABLE
```

Example:

```text
metric collector execution = PASS
manifest/evidence          = FINAL
A1 source coverage SLO      = BREACHED
A1 quarantine SLO           = BREACHED
accepted-to-fact parity     = PASS
FINANCE consumer readiness  = BLOCK
OPS consumer readiness      = READY_WITH_LIMITATIONS
  only while valid approvals and expiry
```

**`Test PASS`** may simply mean the measurement engine detected defects accurately. A detected issue does not indicate test framework failure; releases must depend on **quality outcomes/contracts**, not monitor exit codes.

### 13.1. What Conditions Are Indeterminate?

- Missing/unverified manifest: authoritative denominator unknown → `UNKNOWN_MANIFEST`.
- Expected = 0, observed = 0: never assign `0/0 = 100%`; if the source confirms an empty event period, use `EMPTY_VALID`.
- Collector failed to run: `MISSING_MEASUREMENT`; never treat "no alert" as `PASS`.
- Decision `PENDING`: error rate can cover only the **assessed subset**, never `FINAL` for all raw.
- Incompatible baseline/reference snapshot: `NOT_COMPARABLE`; do not reuse historical baselines for drift.
- Future timestamp / clock skew: invalid observation; never clamp negative freshness to 0.

## 14. Defining Rigorous Metric Contracts

### 14.1. Source Receipt Coverage

```text
metric_id               source.receipt_coverage
metric_version          v1
scope                   T1 / ORDER_API / W0 / required partitions
grain                   tenant + source + event_id
numerator               distinct validated raw event identities
                        received by source cutoff
denominator             manifest verified expected unique
window_start/end        [10:00Z,10:10Z)
as_of                   10:16Z for on-time source score
late events             counted in eventual coverage, not
                        retroactively on-time score
threshold               >=0.995
zero denominator        EMPTY_VALID only with verified proof
missing manifest        UNKNOWN
source evidence          raw IDs, fingerprints, manifest snapshot
accountable             source-owner
```

**Never use data arriving at `10:25` to re-score on-time receipt at `10:16`** without immutable as-of history. If late events arrive past deadline, compute `eventual_receipt_coverage` while preserving the **as-of cutoff breach**.

### 14.2. Observed Quarantine Rate

```text
metric_id               dq.observed_quarantine_rate
metric_version          v1
numerator               distinct raw events in terminal QUARANTINED
denominator             distinct assessed raw events
required companion      assessment_coverage
                        = assessed/raw_unique
excluded                PENDING (must be disclosed)
source missing           not part of observed denominator
source_target            <=0.005 (A1 example)
ops_preview_limit       <=0.02 (O3 example)
severity                reason-specific overrides
```

**Multiple violations can hit the same event**; the numerator must be `COUNT(DISTINCT affected_event_id)`, never summed occurrence counts. In the fixture, primary reasons do not overlap for clarity; real systems need a separate violation-event table.

### 14.3. Accepted-to-Published Parity

```text
metric_id         dq.accepted_published_parity
key               tenant+source+event_id+revision policy
comparison        symmetric key difference, per-key amount,
                  currency, status and approved reference
target            missing=0, extra=0, value_mismatch=0
measurement       final materialization snapshot
accountable       curated-provider/service owner
consumer hard     Finance and Ops both require PASS
```

Never check only row counts and `SUM`. Missing `E123` and an extra `E999` keep counts equal; two offsetting amount errors leave totals equal.

## 15. Time and Deadline Model

Agreements must specify **source cutoff**, **processing deadline**, **consumer publication deadline**, and **as-of evidence**:

| Fixture Milestone | UTC | Meaning |
|---|---|---|
| Event window closes | 10:10 | `W0` event population closes in business time |
| Source cutoff | 10:16 | Evaluates on-time source delivery |
| Pipeline build finishes | 10:18 | Accepted candidate ready; does not imply Finance `READY` |
| Finance deadline | 10:20 | If hard gates still fail → breach and no publish |
| Data Owner signs Ops preview | 10:22 | Authorized approval within scope |
| Ops Consumer Owner signs | 10:23 | Dual approval complete |
| Ops preview release | 10:24 | Accepted-only projection if gates `PASS` |
| Monitor as-of | 10:25 | Reports statuses and permissions at this instant |
| Preview expiry | 11:00 | `as_of >= expires_at` → no longer active |

**Event freshness** is not **publication latency**. For a `10:00–10:10` snapshot, completing build at `10:18` can be right on schedule even though `as_of − max(event_at)` spans many minutes. Use **source schedules/cadences** and **business deadlines**, not static global freshness alone.

### 15.1. When Late Delivery Eventually Completes

The source recovers the 50 events at `10:26`:

- `on_time_receipt_coverage at 10:16` stays `97.9167%`; **the historical breach remains recorded**.
- `eventual_receipt_coverage at 10:26` can reach 100% **if keys match** with zero conflicts.
- Finance must still revalidate **all events**, the 25 quarantined items, and fact parity before allowing settlement or a late restatement.
- Owners must notify **cutoff impact**; never rewrite historical `deadline_met = true`.

## 16. What Both Sides Must Agree Upon Before Signing

Conduct negotiations in sequence:

1. **Purpose:** which decision does the consumer need the data for, and what are the consequences of error?
2. **Scope:** dataset/source, tenant, event grain, partitions, windows, versions.
3. **Business semantics:** amount/units, currency, refunds/corrections, entity identity, reference effective time.
4. **Source of truth:** manifest, ledger, independent verified source, semantic owner.
5. **Population and denominator:** expected source, when closed, zero/missing handling.
6. **Timing:** source cadence, grace, holidays, source cutoff, and consumer deadline.
7. **Thresholds:** distinguish hard gates, warnings, soft targets, measured/unknown states.
8. **Monitoring:** collectors, as-of snapshots, metric versions, evidence, alerts, and monitor-of-monitors.
9. **Authorization:** RACI/actions, approval chains, non-waivable exceptions, independent sign-off.
10. **Breach workflow:** ACK, triage, owner, remediation/communication timeline, escalations.
11. **Corrections:** retries, replays, restatement/revisions, consumer ACK, audit/retention.
12. **Change control:** version/effective date, reviews, backtesting, transition/rollback.
13. **Sign-off:** Data Owner / Source Owner / Consumer Owner, plus Security/Legal where required.
14. **Acceptance testing:** samples, contract tests, and failure cases prior to `ACTIVE`.

### 16.1. Never Negotiate Using a Single Average Score

A provider offers "DQ score ≥ 95/100" without stating the formula. The consumer must insist on an **atomic metrics table + hard gates**. For instance, 99 completeness can mask a critical amount error in a weighted average. Composite scores can guide prioritization, **never replace settlement consumer readiness**.

## 17. Agreement Specification: Signable Document, Machine-Checkable Contract

An agreement document/record structure:

```yaml
agreement:
  id: ORDERS-T1-W0-FINANCE-v1
  layer: CURATED_TO_CONSUMER
  dataset: orders_curated
  semantic_version: v3
  provider_owner: orders-data-owner
  consumer: FINANCE_SETTLEMENT
  consumer_owner: finance-owner
  status: ACTIVE
  effective_from: 2026-12-01T00:00:00Z
  expiry: null
  authority:
    provider_approval_ref: approved-provider-v1
    consumer_approval_ref: approved-finance-v1
  population:
    tenant: T1
    source: ORDER_API
    event_types: [SALE_SUBMITTED]
    grain: tenant+source+event_id
    source_manifest_required: true
    partition_inventory_required: true
    window: "[start,end)"
  quality:
    require_full_source_unique: true
    require_zero_unresolved_quarantine: true
    require_accepted_fact_key_value_parity: true
    require_zero_security_violations: true
    require_verified_reference_version: true
    missing_measurement_policy: UNKNOWN_AND_NO_RELEASE
  timing:
    publication_due_utc: 2026-12-10T10:20:00Z
  change_management:
    notice_required: true
    approval_required: true
    versioned_backfill_and_restatement: true
  audit:
    metric_manifest_ref: restricted://dq/contracts/finance
    incident_owner: settlement-domain
```

**Machine-readable YAML is only one artifact.** An enforceable agreement also needs verified approval identities, enforcement mechanisms, notification duties, dispute resolution, and organizational charters. Never treat an unapproved config file as a legal SLA.

## 18. Conditional, Time-Bounded Exception Policy

When `A1` fails, consumers **do not by default** receive data. An Ops exception needs:

```text
exception_id           EX-W0-OPS-01
data_product           orders_curated
source_snapshot        source-W0-v1
consumer               OPS_DASHBOARD
purpose                operational-preview-only
projection             accepted-only / 2325 fact keys
limitations            missing50, quarantined25
not_allowed_for        FINANCE_SETTLEMENT
data_owner_approved_at 2026-12-10T10:22:00Z
ops_owner_approved_at  2026-12-10T10:23:00Z
effective_from         last_required_approval_at
expires_at             2026-12-10T11:00:00Z
security_gate          PASS
fact_parity_gate       PASS
revocation_state       ACTIVE
approval_evidence      restricted://approval/EX-W0-OPS-01
```

**Never use waivers to alter measured metrics.** `A1` stays `BREACHED`, and Finance stays `BLOCK`. The preview excludes the 25 quarantined events and must never label 2,325 accepted events as "all orders in the period".

### 18.1. Non-Waivable Conditions

Never bypass:

- Cross-tenant disclosure / PII leaks, unauthorized data access.
- Accepted→fact key/amount/currency mismatches inside the projection served to Ops.
- Unresolved manifest/hash/identity conflicts.
- Reference ambiguity that duplicates business events.
- Mandatory Finance deadlines/regulations lacking legal exception authority.
- Expired, ungranted, or wrong-consumer/snapshot approvals.
- Legal/compliance constraints outside Data Owner authority.

**A preview with a waiver that violates a security gate must still `BLOCK`.**

### 18.2. Half-Open Expiration Interval

The waiver is effective on `[effective_from,expires_at)`. At **`11:00:00Z`**, if data still does not qualify for full readiness, Ops **is no longer** `READY_WITH_LIMITATIONS`. Caches, API tokens, or materialized views must enforce revocation/TTL—not merely change a dashboard badge color.

## 19. Distinguishing Breach, Incident, Waiver, and Remediation

```text
Observation
  ├── metric MEASURED_FINAL
  │     ├── within SLO → MET
  │     └── outside SLO → BREACHED
  │            ├── incident/ticket
  │            ├── severity and accountable owner
  │            ├── consumer impact evaluation
  │            └── repair / root cause / regression
  └── measurement UNKNOWN/MISSING
        └── monitor incident + no automatic READY

Breach remains recorded ─┐
                         ├── optional scoped preview waiver
                         └── eventual repair/new snapshot
                                  └── validation and restatement
```

- **Breach:** comparing a measured metric/condition against an effective clause.
- **Incident:** triage, notification, root-cause workflow, owners/ETAs.
- **Waiver:** **time-/scope-bounded** usage permission; does not erase the breach.
- **Remediation:** source/reference/pipeline repaired and data revalidated with versioning.
- **Restatement:** an approved publication revision replacing a prior release, carrying `supersedes` and consumer ACK.

### 19.1. Never Allow "Rerun and Mark On-Time"

If the `10:16` deadline was missed, a repair at `11:05` can bring current source coverage to 100%; **`eventual_coverage`** improves, yet the **on-time SLA breach remains**. Reporting must never overwrite historical `as_of` observations.

## 20. PostgreSQL 15+: Agreement Data and Evidence

The queries below run in an **isolated test database/schema** on PostgreSQL 15+. Do not seed production. They demonstrate data governance and do not replace validation engines, contract-signing authorities, or legal workflows.

### 20.1. Effective-Dated Agreements Table

```sql
CREATE TABLE dq_ag_contract (
    contract_id TEXT PRIMARY KEY,
    layer TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    consumer_id TEXT NOT NULL,
    contract_version TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    source_or_publication_due TIMESTAMPTZ NOT NULL,
    receipt_min NUMERIC(8,6) NOT NULL,
    quarantine_max NUMERIC(8,6) NOT NULL,
    usable_min NUMERIC(8,6) NOT NULL,
    require_full_source BOOLEAN NOT NULL,
    require_zero_quarantine BOOLEAN NOT NULL,
    allow_limited_preview BOOLEAN NOT NULL,
    status TEXT NOT NULL,
    provider_approver TEXT NOT NULL,
    receiver_approver TEXT NOT NULL,
    approval_ref TEXT NOT NULL,
    CHECK (layer IN ('SOURCE_TO_PRODUCT','PRODUCT_TO_CONSUMER')),
    CHECK (status IN ('DRAFT','ACTIVE','SUPERSEDED','REVOKED')),
    CHECK (valid_to IS NULL OR valid_to>valid_from),
    CHECK (receipt_min BETWEEN 0 AND 1),
    CHECK (quarantine_max BETWEEN 0 AND 1),
    CHECK (usable_min BETWEEN 0 AND 1)
);
```

**Limitation:** `source_or_publication_due` is a **single `W0` batch timestamp** in the fixture, not a full recurring schedule model. Production requires a schedule registry, calendar timezones, grace periods, effective versions, and window-aligned contract resolution. `consumer_id='CURATED_PROVIDER'` in the input layer represents an actor/role, not Finance/Ops.

### 20.2. Manifest, Deliveries, and Decisions

```sql
CREATE TABLE dq_ag_manifest (
    source_snapshot_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    manifest_closed_at TIMESTAMPTZ NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    expected_unique BIGINT NOT NULL,
    expected_p0 BIGINT NOT NULL,
    expected_p1 BIGINT NOT NULL,
    evidence_ref TEXT NOT NULL,
    CHECK (window_end>window_start),
    CHECK (expected_unique>=0),
    CHECK (expected_p0>=0),
    CHECK (expected_p1>=0),
    CHECK (expected_unique=expected_p0+expected_p1)
);

CREATE TABLE dq_ag_delivery (
    source_snapshot_id TEXT NOT NULL
      REFERENCES dq_ag_manifest(source_snapshot_id),
    attempt_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    partition_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    merchant_id TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    PRIMARY KEY (source_snapshot_id,attempt_id),
    CHECK (partition_id IN ('P0','P1'))
);

CREATE TABLE dq_ag_decision (
    source_snapshot_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    disposition TEXT NOT NULL,
    reason_code TEXT,
    rule_version TEXT NOT NULL,
    reference_version TEXT NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (source_snapshot_id,event_id),
    CHECK (disposition IN ('ACCEPTED','QUARANTINED')),
    CHECK (
      (disposition='ACCEPTED' AND reason_code IS NULL)
      OR
      (disposition='QUARANTINED' AND reason_code IS NOT NULL)
    )
);
```

The deliveries table stores **attempts**, never treating one delivery as a business event. In real deployments, `event_id` namespaces include tenant/source/correction version; the fixture uses a single tenant/source so `(snapshot, event_id)` suffices.

### 20.3. Facts, Exceptions, and Audit Outcomes

```sql
CREATE TABLE dq_ag_fact (
    source_snapshot_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    publication_revision BIGINT NOT NULL,
    PRIMARY KEY (source_snapshot_id,event_id),
    CHECK (publication_revision>0)
);

CREATE TABLE dq_ag_exception (
    exception_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    consumer_id TEXT NOT NULL,
    accepted_only BOOLEAN NOT NULL,
    limitations TEXT NOT NULL,
    data_owner_principal TEXT NOT NULL,
    consumer_owner_principal TEXT NOT NULL,
    data_owner_approved_at TIMESTAMPTZ NOT NULL,
    consumer_owner_approved_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    approval_ref TEXT NOT NULL,
    status TEXT NOT NULL,
    CHECK (status IN ('ACTIVE','REVOKED','EXPIRED')),
    CHECK (
      expires_at>data_owner_approved_at
      AND expires_at>consumer_owner_approved_at
    )
);

CREATE TABLE dq_ag_metric_observation (
    observation_id TEXT PRIMARY KEY,
    contract_id TEXT NOT NULL
      REFERENCES dq_ag_contract(contract_id),
    source_snapshot_id TEXT NOT NULL,
    metric_id TEXT NOT NULL,
    metric_version TEXT NOT NULL,
    scope_key TEXT NOT NULL,
    as_of TIMESTAMPTZ NOT NULL,
    numerator NUMERIC(20,6),
    denominator NUMERIC(20,6),
    metric_value NUMERIC(20,10),
    measurement_status TEXT NOT NULL,
    evaluation_status TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    CHECK (
      measurement_status IN (
        'FINAL','PROVISIONAL','UNKNOWN',
        'MISSING_MEASUREMENT','EMPTY_VALID'
      )
    ),
    CHECK (
      evaluation_status IN (
        'MET','BREACHED','UNKNOWN','NOT_DUE'
      )
    )
);
```

The observation table is a **minimal audit example**. Production requires append-only revisions, source evidence hashes/lineage, RBAC/ABAC, and snapshot isolation. Never store `0` for a metric lacking a denominator and label it `FINAL`.

## 21. PostgreSQL: Seeding Three Distinct Agreements

### 21.1. `A1` – Source→Curated Provider

```sql
INSERT INTO dq_ag_contract VALUES (
    'A1-SOURCE-W0-v1','SOURCE_TO_PRODUCT',
    'orders_curated','T1','ORDER_API','CURATED_PROVIDER',
    'source-v1',
    '2026-12-01T00:00:00Z',NULL,
    '2026-12-10T10:16:00Z',
    0.995000,0.005000,0.000000,
    FALSE,FALSE,FALSE,
    'ACTIVE','u-source-owner','u-data-owner',
    'approval-a1-v1'
);
```

This governs **input delivery**: `coverage >= 99.5%`, `observed quarantine rate <= 0.5%` under the approved method. Attribution and accountability clauses for reference errors must be stated beyond the three numeric thresholds.

### 21.2. `A2` – Finance Settlement

```sql
INSERT INTO dq_ag_contract VALUES (
    'A2-FINANCE-W0-v1','PRODUCT_TO_CONSUMER',
    'orders_curated','T1','ORDER_API','FINANCE_SETTLEMENT',
    'finance-v1',
    '2026-12-01T00:00:00Z',NULL,
    '2026-12-10T10:20:00Z',
    1.000000,0.000000,1.000000,
    TRUE,TRUE,FALSE,
    'ACTIVE','u-data-owner','u-finance-owner',
    'approval-a2-finance-v1'
);
```

### 21.3. `A2` – Conditional Ops Preview

```sql
INSERT INTO dq_ag_contract VALUES (
    'A2-OPS-W0-v1','PRODUCT_TO_CONSUMER',
    'orders_curated','T1','ORDER_API','OPS_DASHBOARD',
    'ops-v1',
    '2026-12-01T00:00:00Z',NULL,
    '2026-12-10T10:30:00Z',
    0.970000,0.020000,0.950000,
    FALSE,FALSE,TRUE,
    'ACTIVE','u-data-owner','u-ops-owner',
    'approval-a2-ops-v1'
);
```

Contracts are seeded before `W0` data is evaluated; **never adjust thresholds after seeing results** just to make metrics `PASS`. Changing thresholds requires **`contract v2` with effective date, approvals, and a transition policy**.

## 22. PostgreSQL: Seeding the Manifest and 2,350 Unique Events

### 22.1. Source-Verified Manifest

```sql
INSERT INTO dq_ag_manifest VALUES (
    'source-W0-v1','orders_curated','ORDER_API','T1',
    '2026-12-10T10:00:00Z',
    '2026-12-10T10:10:00Z',
    '2026-12-10T10:16:00Z',
    TRUE,TRUE,2400,1200,1200,
    'restricted://manifest/source-W0-v1'
);
```

**Manifest expected 2,400** is treated as verified in the fixture. Real systems must validate **source-owned evidence**; if a source merely sends a bare number 2,400 without verification, the metric contract needs `UNKNOWN`/`ESTIMATED` status.

### 22.2. Generating Fixed First Deliveries

```sql
INSERT INTO dq_ag_delivery (
    source_snapshot_id,attempt_id,event_id,
    partition_id,event_at,received_at,
    merchant_id,amount_minor,currency_code,
    payload_fingerprint
)
SELECT
    'source-W0-v1',
    'D' || LPAD(i::TEXT,4,'0'),
    'E' || LPAD(i::TEXT,4,'0'),
    CASE WHEN i<=1200 THEN 'P0' ELSE 'P1' END,
    TIMESTAMPTZ '2026-12-10T10:00:00Z'
      + (i%600)*INTERVAL '1 second',
    TIMESTAMPTZ '2026-12-10T10:12:00Z'
      + (i%200)*INTERVAL '1 second',
    CASE WHEN i BETWEEN 2341 AND 2350
         THEN 'M_UNKNOWN' ELSE 'M_OK' END,
    CASE WHEN i BETWEEN 2326 AND 2340
         THEN -100 ELSE 20000 END,
    'VND',
    'fixture-hash-' || i::TEXT
FROM GENERATE_SERIES(1,2350) AS g(i);
```

Generates 2,350 unique IDs `E0001..E2350`. Raw negative amounts are **intentional invalid fixtures** (the last 15 of the 2,340? Specifically records 2326–2340), not a general rule on refunds.

### 22.3. Twenty Identical-Payload Retries

```sql
INSERT INTO dq_ag_delivery (
    source_snapshot_id,attempt_id,event_id,
    partition_id,event_at,received_at,
    merchant_id,amount_minor,currency_code,
    payload_fingerprint
)
SELECT
    source_snapshot_id,
    'R' || SUBSTRING(event_id FROM 2),
    event_id,partition_id,event_at,
    TIMESTAMPTZ '2026-12-10T10:15:40Z',
    merchant_id,amount_minor,currency_code,
    payload_fingerprint
FROM dq_ag_delivery
WHERE source_snapshot_id='source-W0-v1'
  AND attempt_id LIKE 'D%'
  AND SUBSTRING(event_id FROM 2)::INT<=20;
```

Expected `2350 + 20 = 2370 delivery attempts`, yet only **2,350 business event IDs**. Labels `fixture-hash-*` are test fingerprints, **not raw-byte SHA-256 hashes**; production needs real fingerprints and semantic conflict rules.

### 22.4. Recording Exactly 2,325 `ACCEPTED` and 25 `QUARANTINED`

```sql
INSERT INTO dq_ag_decision (
    source_snapshot_id,event_id,disposition,
    reason_code,rule_version,reference_version,
    evaluated_at
)
SELECT
    'source-W0-v1',
    'E' || LPAD(i::TEXT,4,'0'),
    CASE WHEN i<=2325
         THEN 'ACCEPTED'
         ELSE 'QUARANTINED' END,
    CASE
      WHEN i BETWEEN 2326 AND 2340
        THEN 'INVALID_AMOUNT'
      WHEN i BETWEEN 2341 AND 2350
        THEN 'UNKNOWN_MERCHANT_REFERENCE'
      ELSE NULL
    END,
    'order-rules-v4','merchant-ref-v2',
    '2026-12-10T10:17:00Z'::TIMESTAMPTZ
FROM GENERATE_SERIES(1,2350) AS g(i);
```

### 22.5. Materializing the Accepted-Only Fact Candidate

```sql
WITH raw_unique AS (
    SELECT DISTINCT ON (source_snapshot_id,event_id)
        source_snapshot_id,event_id,amount_minor,
        currency_code
    FROM dq_ag_delivery
    WHERE source_snapshot_id='source-W0-v1'
    ORDER BY source_snapshot_id,event_id,
             received_at,attempt_id
)
INSERT INTO dq_ag_fact (
    source_snapshot_id,event_id,amount_minor,
    currency_code,publication_revision
)
SELECT
    r.source_snapshot_id,r.event_id,r.amount_minor,
    r.currency_code,1
FROM raw_unique r
JOIN dq_ag_decision d
  ON d.source_snapshot_id=r.source_snapshot_id
 AND d.event_id=r.event_id
WHERE d.disposition='ACCEPTED';
```

**Mandatory precondition before `DISTINCT ON` in production:** verify identical hashes/typed payloads per event ID, immutable source snapshot, and zero conflicts; otherwise `BLOCK`/`QUARANTINE` identity conflicts. The fixture assumes this holds; this seed does not prove a real-world pipeline handled it cleanly.

`dq_ag_fact` is a **materialized candidate**, not Finance authorization or a published revision. Publication must pass readiness gates and transactional auditing/outbox.

### 22.6. Seeding the Approved Ops Exception

```sql
INSERT INTO dq_ag_exception VALUES (
    'EX-W0-OPS-01','orders_curated',
    'source-W0-v1','OPS_DASHBOARD',
    TRUE,
    'Accepted-only; source gap 50; quarantine 25; '
      || 'not for settlement',
    'u-data-owner','u-ops-owner',
    '2026-12-10T10:22:00Z',
    '2026-12-10T10:23:00Z',
    '2026-12-10T11:00:00Z',
    'approval-ex-w0-ops-01',
    'ACTIVE'
);
```

Production must verify approvers **still held authority** at approval time, separation of duties if required, exact scope/expiry, and access permissions. A database row alone is not a trustworthy signature.

## 23. SQL: Checking Attempts, Unique Identities, and Conflicts

```sql
WITH per_event AS (
    SELECT
      source_snapshot_id,event_id,
      COUNT(*) AS attempts,
      COUNT(DISTINCT payload_fingerprint)
        AS distinct_fingerprints,
      COUNT(DISTINCT (
        merchant_id,event_at,amount_minor,currency_code
      )) AS distinct_typed_payloads
    FROM dq_ag_delivery
    WHERE source_snapshot_id='source-W0-v1'
      AND received_at<=
        TIMESTAMPTZ '2026-12-10T10:16:00Z'
    GROUP BY source_snapshot_id,event_id
)
SELECT
    COUNT(*) AS unique_events,
    SUM(attempts) AS delivery_attempts,
    SUM(attempts-1) AS extra_attempts,
    COUNT(*) FILTER (
      WHERE distinct_fingerprints>1
         OR distinct_typed_payloads>1
    ) AS conflicting_event_ids
FROM per_event;
```

Expected:

```text
unique_events         = 2350
delivery_attempts     = 2370
extra_attempts        = 20
conflicting_event_ids = 0
```

**Never treat `DISTINCT ON` as the default handler for same-ID/different-hash.** If `conflicting_event_ids > 0`, route to `BLOCK_PAYLOAD_CONFLICT`/versioned source correction. Repeated delivery with an identical hash is a benign delivery retry; if the system still records two business effects, that is a **receiver idempotency bug**.

## 24. SQL: Reconciling Source Manifest by Partition

```sql
WITH observed AS (
    SELECT
      source_snapshot_id,partition_id,
      COUNT(DISTINCT event_id) AS unique_events
    FROM dq_ag_delivery
    WHERE source_snapshot_id='source-W0-v1'
      AND received_at<=
        TIMESTAMPTZ '2026-12-10T10:16:00Z'
    GROUP BY source_snapshot_id,partition_id
),
expected AS (
    SELECT source_snapshot_id,
        'P0'::TEXT AS partition_id,
        expected_p0 AS expected_unique
    FROM dq_ag_manifest
    WHERE source_snapshot_id='source-W0-v1'
    UNION ALL
    SELECT source_snapshot_id,
        'P1',expected_p1
    FROM dq_ag_manifest
    WHERE source_snapshot_id='source-W0-v1'
)
SELECT
  e.partition_id,e.expected_unique,
  COALESCE(o.unique_events,0) AS observed_unique,
  e.expected_unique-COALESCE(o.unique_events,0)
    AS missing_count,
  ROUND(
    COALESCE(o.unique_events,0)::NUMERIC
      / NULLIF(e.expected_unique,0),6
  ) AS receipt_coverage
FROM expected e
LEFT JOIN observed o
  ON o.source_snapshot_id=e.source_snapshot_id
 AND o.partition_id=e.partition_id
ORDER BY e.partition_id;
```

Expected `P0` `1200/1200 = 1.000000`; `P1` `1150/1200 ≈ 0.958333`. There is a **50 missing count** in `P1`.

**Note:** this query relies on `P0`/`P1` in the manifest fixture; production must reconcile `expected partition inventory ↔ manifest ↔ observed`, preventing an omitted partition from disappearing from both manifest and denominator. If `expected=0`, emit a dedicated status rather than treating `NULL` coverage as `PASS`.

### 24.1. When Source Contracts Use Global and Consumers Use Partition Hard Gates

A 99.5% global source SLO still breaches in the fixture. When partitions carry unequal criticality, contracts may require **every partition `>= 99.5%`** or 100% on critical partitions. Specify explicitly; never take an **unweighted average of partition rates** as global coverage.

## 25. SQL: Measuring Source/Provider Breaches with Exact Denominators

```sql
WITH unique_raw AS (
    SELECT DISTINCT source_snapshot_id,event_id
    FROM dq_ag_delivery
    WHERE source_snapshot_id='source-W0-v1'
      AND received_at<=
        TIMESTAMPTZ '2026-12-10T10:16:00Z'
),
decision_stats AS (
    SELECT
      COUNT(*) AS assessed,
      COUNT(*) FILTER (
        WHERE disposition='ACCEPTED'
      ) AS accepted,
      COUNT(*) FILTER (
        WHERE disposition='QUARANTINED'
      ) AS quarantined
    FROM dq_ag_decision
    WHERE source_snapshot_id='source-W0-v1'
),
raw_stats AS (
    SELECT COUNT(*) AS observed_unique FROM unique_raw
),
metrics AS (
    SELECT
      m.expected_unique,
      r.observed_unique,d.assessed,
      d.accepted,d.quarantined,
      r.observed_unique::NUMERIC
        / NULLIF(m.expected_unique,0) AS coverage,
      d.quarantined::NUMERIC
        / NULLIF(d.assessed,0) AS error_rate,
      d.accepted::NUMERIC
        / NULLIF(m.expected_unique,0) AS usable_rate,
      m.manifest_closed,m.manifest_verified
    FROM dq_ag_manifest m
    CROSS JOIN raw_stats r
    CROSS JOIN decision_stats d
    WHERE m.source_snapshot_id='source-W0-v1'
)
SELECT
    c.contract_id,
    c.receipt_min,c.quarantine_max,
    ROUND(k.coverage,6) AS receipt_coverage,
    ROUND(k.error_rate,6) AS error_rate,
    ROUND(k.usable_rate,6) AS usable_coverage,
    CASE
      WHEN NOT k.manifest_closed OR NOT k.manifest_verified
        THEN 'UNKNOWN_MANIFEST'
      WHEN k.expected_unique=0 OR k.assessed=0
        THEN 'NOT_MEASURABLE_DENOMINATOR'
      WHEN k.assessed<>k.observed_unique
        THEN 'UNKNOWN_DECISION_COVERAGE'
      WHEN k.coverage<c.receipt_min
         OR k.error_rate>c.quarantine_max
        THEN 'BREACHED'
      ELSE 'MET'
    END AS provider_slo_status
FROM dq_ag_contract c
CROSS JOIN metrics k
WHERE c.contract_id='A1-SOURCE-W0-v1'
  AND c.status='ACTIVE';
```

Expected: receipt `0.979167`, quarantine `0.010638`, **`BREACHED`** for `A1`. This query uses aggregate counts; **it cannot replace a key-level raw→decision audit**, because two differing key sets can share identical counts. Pair it with a `FULL OUTER JOIN` verifying decisions match raw identities before marking measured `FINAL`.

### 25.1. Recording Breach Evidence

```text
contract_id = A1-SOURCE-W0-v1
window = W0
as_of = 10:16Z source cutoff
measurement_status = FINAL
source_receipt_coverage = 2350/2400 = 97.9167%
target = >=99.5%
breach = true
observed_quarantine_rate = 25/2350 = 1.0638%
target = <=0.5%
breach = true
affected partition = P1
reason attribution = pending per issue
source gap = 50 expected unique events
evidence = manifest + raw attempts + decision evidence
```

Do not write **"50 invalid"**; those 50 are unobserved at source. Do not write **"provider caused all 25 defects"** when 10 unknown references may belong to the Reference Owner.

## 26. SQL: Reconciling Raw→Decision and Accepted→Fact

### 26.1. Checking Raw Key Set vs. Decision Key Set

```sql
WITH raw_keys AS (
    SELECT DISTINCT event_id
    FROM dq_ag_delivery
    WHERE source_snapshot_id='source-W0-v1'
),
decision_keys AS (
    SELECT event_id,disposition
    FROM dq_ag_decision
    WHERE source_snapshot_id='source-W0-v1'
)
SELECT
  CASE
    WHEN r.event_id IS NULL
      THEN 'DECISION_WITHOUT_RAW'
    WHEN d.event_id IS NULL
      THEN 'RAW_WITHOUT_DECISION'
    ELSE 'MATCH'
  END AS comparison,
  COUNT(*) AS event_count
FROM raw_keys r
FULL OUTER JOIN decision_keys d
  ON d.event_id=r.event_id
GROUP BY comparison
ORDER BY comparison;
```

Expected `MATCH = 2350`, missing/extra = 0. Even when count-based decision coverage equals 100%, check keys to prevent **one missing event and one extra event from canceling out in counts**.

### 26.2. Accepted→Fact Differences by Key and Value

```sql
WITH raw_unique AS (
  SELECT DISTINCT ON (source_snapshot_id,event_id)
      source_snapshot_id,event_id,
      amount_minor,currency_code
  FROM dq_ag_delivery
  WHERE source_snapshot_id='source-W0-v1'
  ORDER BY source_snapshot_id,event_id,received_at,attempt_id
),
accepted AS (
  SELECT r.event_id,r.amount_minor,r.currency_code
  FROM raw_unique r
  JOIN dq_ag_decision d
    ON d.source_snapshot_id=r.source_snapshot_id
   AND d.event_id=r.event_id
  WHERE d.disposition='ACCEPTED'
),
facts AS (
  SELECT event_id,amount_minor,currency_code
  FROM dq_ag_fact
  WHERE source_snapshot_id='source-W0-v1'
),
key_diff AS (
  SELECT
    COALESCE(a.event_id,f.event_id) AS event_id,
    CASE
      WHEN a.event_id IS NULL THEN 'EXTRA_FACT_KEY'
      WHEN f.event_id IS NULL THEN 'MISSING_FACT_KEY'
      WHEN a.amount_minor IS DISTINCT FROM f.amount_minor
        OR a.currency_code IS DISTINCT FROM f.currency_code
        THEN 'VALUE_OR_CURRENCY_MISMATCH'
      ELSE 'MATCH'
    END AS result
  FROM accepted a FULL OUTER JOIN facts f
    ON f.event_id=a.event_id
)
SELECT result,COUNT(*) AS event_count
FROM key_diff
GROUP BY result
ORDER BY result;
```

Expected `MATCH = 2325`, **0** differences. This supports the Ops accepted-only preview. It **does not** give Finance 2,400 source events or repair the 25 quarantined items.

### 26.3. Accepted Amount Sum and Currency

```sql
SELECT
    currency_code,
    COUNT(*) AS fact_events,
    SUM(amount_minor) AS fact_minor_total
FROM dq_ag_fact
WHERE source_snapshot_id='source-W0-v1'
GROUP BY currency_code
ORDER BY currency_code;
```

Expected `VND,2325,46500000`. If USD is added later, never sum VND + USD into one number without an FX policy/version.

## 27. SQL: Finance and Ops Decisions from the Same Evidence

Verify **verified manifest, raw/decision/fact parity, and conflicts** before relying on the contract table. The query below illustrates evaluation **after the key/hash preflight checks in Sections 23 and 26 `PASS`**. Production must also verify publication/security/source inventory/approval identities per approved policy.

```sql
WITH p AS (
    SELECT TIMESTAMPTZ
      '2026-12-10T10:25:00Z' AS as_of
),
m AS (
    SELECT *
    FROM dq_ag_manifest
    WHERE source_snapshot_id='source-W0-v1'
),
raw AS (
    SELECT COUNT(DISTINCT event_id)::NUMERIC AS n
    FROM dq_ag_delivery
    WHERE source_snapshot_id='source-W0-v1'
      AND received_at<=
        TIMESTAMPTZ '2026-12-10T10:16:00Z'
),
d AS (
    SELECT
      COUNT(*)::NUMERIC AS assessed,
      COUNT(*) FILTER (
        WHERE disposition='ACCEPTED'
      )::NUMERIC AS accepted,
      COUNT(*) FILTER (
        WHERE disposition='QUARANTINED'
      )::NUMERIC AS quarantined
    FROM dq_ag_decision
    WHERE source_snapshot_id='source-W0-v1'
),
f AS (
    SELECT COUNT(*)::NUMERIC AS accepted_fact_rows
    FROM dq_ag_fact
    WHERE source_snapshot_id='source-W0-v1'
)
SELECT
    c.consumer_id,
    ROUND(raw.n/NULLIF(m.expected_unique,0),6)
      AS source_coverage,
    ROUND(d.quarantined/NULLIF(d.assessed,0),6)
      AS observed_quarantine_rate,
    ROUND(d.accepted/NULLIF(m.expected_unique,0),6)
      AS usable_coverage,
    CASE
      WHEN NOT m.manifest_verified OR NOT m.manifest_closed
        THEN 'UNKNOWN_MANIFEST'
      WHEN m.expected_unique=0 OR d.assessed=0
        THEN 'UNKNOWN_DENOMINATOR'
      WHEN d.assessed<>raw.n
        THEN 'UNKNOWN_ASSESSMENT_COVERAGE'
      WHEN f.accepted_fact_rows<>d.accepted
        THEN 'BLOCK_FACT_COUNT_PARITY'
      WHEN c.require_full_source
       AND raw.n<>m.expected_unique
        THEN 'BLOCK_SOURCE_COVERAGE'
      WHEN c.require_zero_quarantine
       AND d.quarantined<>0
        THEN 'BLOCK_INVALID_EVENTS'
      WHEN raw.n/m.expected_unique>=c.receipt_min
       AND d.quarantined/d.assessed<=c.quarantine_max
       AND d.accepted/m.expected_unique>=c.usable_min
       AND NOT c.allow_limited_preview
       AND raw.n=m.expected_unique
       AND d.quarantined=0
        THEN 'READY_CANDIDATE'
      WHEN c.allow_limited_preview
       AND raw.n/m.expected_unique>=c.receipt_min
       AND d.quarantined/d.assessed<=c.quarantine_max
       AND d.accepted/m.expected_unique>=c.usable_min
       AND EXISTS (
         SELECT 1
         FROM dq_ag_exception x
         CROSS JOIN p
         WHERE x.dataset_id=c.dataset_id
           AND x.consumer_id=c.consumer_id
           AND x.source_snapshot_id=m.source_snapshot_id
           AND x.status='ACTIVE'
           AND x.accepted_only
           AND x.data_owner_principal=c.provider_approver
           AND x.consumer_owner_principal=c.receiver_approver
           AND x.data_owner_approved_at<=p.as_of
           AND x.consumer_owner_approved_at<=p.as_of
           AND p.as_of<x.expires_at
       )
        THEN 'READY_WITH_LIMITATIONS_CANDIDATE'
      ELSE 'BLOCK'
    END AS contract_data_gate
FROM dq_ag_contract c
JOIN m ON m.dataset_id=c.dataset_id
CROSS JOIN raw
CROSS JOIN d
CROSS JOIN f
CROSS JOIN p
WHERE c.layer='PRODUCT_TO_CONSUMER'
  AND c.status='ACTIVE'
  AND c.tenant_id='T1'
  AND c.valid_from<=p.as_of
  AND (c.valid_to IS NULL OR p.as_of<c.valid_to)
ORDER BY c.consumer_id;
```

Expected:

```text
FINANCE_SETTLEMENT
  coverage=0.979167, quarantine=0.010638,
  usable=0.968750 → BLOCK_SOURCE_COVERAGE

OPS_DASHBOARD
  coverage=0.979167, quarantine=0.010638,
  usable=0.968750 → READY_WITH_LIMITATIONS_CANDIDATE
```

**The `_CANDIDATE` suffix is intentional**: this query is only **part** of the policy engine. It does not guarantee zero identity hash conflicts, fact **key/value** parity, security/privacy, consumer ACLs, producer/version authority, cutoffs, or actual publication. In production, **never grant `READY` if any required preflight is `UNKNOWN`/`FAIL`**, even when this query returns a candidate.

### 27.1. Testing Waiver Expiration

Change `p.as_of` to `2026-12-10T11:00:00Z` on the unrepaired snapshot: `as_of < expires_at` becomes false. Ops drops back to `BLOCK` if normal `READY` is still unmet; never auto-renew.

### 27.2. Separating Quality Contracts from Authorization

With `require_full_source=true` on Finance's contract, the query blocks before considering waivers; no Ops waiver row applies to Finance. Even if the source completes while a critical amount error remains, Finance still blocks on `require_zero_quarantine` and hard-rule gates.

## 28. Java 17+: Evaluating Evidence, Contracts, and Exceptions

The Java snippet below is an **in-memory reference evaluator**. Numeric counts come from a collector that already verified the source snapshot; the code computes ratios with `BigDecimal` and keeps hard gates independent. It does not handle signing, RBAC, database reads, or publication; production must enforce those in authoritative components.

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public final class QualityAgreementGate {
    static final MathContext MC = MathContext.DECIMAL64;

    record Evidence(
        String snapshotId,
        long expectedUnique,
        long observedUnique,
        long attempts,
        long acceptedUnique,
        long quarantinedUnique,
        long pendingUnique,
        long hashConflictIds,
        long factMissingKeys,
        long factExtraKeys,
        long factValueMismatches,
        long securityIncidents,
        boolean manifestClosed,
        boolean manifestVerified
    ) {}

    record Contract(
        String id,
        String consumerId,
        BigDecimal receiptMin,
        BigDecimal quarantineMax,
        BigDecimal usableMin,
        boolean requireFullSource,
        boolean requireZeroQuarantine,
        boolean allowLimitedPreview,
        Instant validFrom,
        Instant validTo
    ) {
        boolean effective(Instant t) {
            return !t.isBefore(validFrom)
                && (validTo==null || t.isBefore(validTo));
        }
    }

    record ExceptionGrant(
        String snapshotId,String consumerId,
        String dataOwnerApprover,
        String consumerOwnerApprover,
        Instant dataOwnerSigned,
        Instant consumerOwnerSigned,
        Instant expiresAt,
        boolean active,
        boolean acceptedOnly
    ) {
        boolean validAt(
            String snapshot, String consumer,
            Instant asOf
        ) {
            return active && acceptedOnly
                && snapshotId.equals(snapshot)
                && consumerId.equals(consumer)
                && !dataOwnerSigned.isAfter(asOf)
                && !consumerOwnerSigned.isAfter(asOf)
                && expiresAt.isAfter(asOf)
                && expiresAt.isAfter(dataOwnerSigned)
                && expiresAt.isAfter(consumerOwnerSigned)
                && !dataOwnerApprover.equals(
                    consumerOwnerApprover
                );
        }
    }

    record Finding(String code,String detail) {}

    record Decision(
        String status,
        BigDecimal receipt,
        BigDecimal quarantine,
        BigDecimal usable,
        List<Finding> findings
    ) {}

    static BigDecimal ratio(long n,long d) {
        if (n<0 || d<=0) {
            throw new IllegalArgumentException(
                "Invalid numerator/denominator"
            );
        }
        return BigDecimal.valueOf(n).divide(
            BigDecimal.valueOf(d),MC
        );
    }

    static Decision assess(
        Evidence e,Contract c,
        ExceptionGrant grant,Instant asOf
    ) {
        List<Finding> reasons=new ArrayList<>();

        if (!c.effective(asOf)) {
            return new Decision(
                "UNKNOWN_CONTRACT",
                null,null,null,
                List.of(new Finding(
                    "CONTRACT_NOT_EFFECTIVE",c.id()
                ))
            );
        }
        if (!e.manifestClosed()
                || !e.manifestVerified()) {
            return new Decision(
                "UNKNOWN",
                null,null,null,
                List.of(new Finding(
                    "UNVERIFIED_MANIFEST",e.snapshotId()
                ))
            );
        }
        if (e.expectedUnique()<0
                || e.observedUnique()<0
                || e.attempts()<0
                || e.acceptedUnique()<0
                || e.quarantinedUnique()<0
                || e.pendingUnique()<0
                || e.hashConflictIds()<0
                || e.factMissingKeys()<0
                || e.factExtraKeys()<0
                || e.factValueMismatches()<0
                || e.securityIncidents()<0) {
            return new Decision(
                "UNKNOWN",null,null,null,
                List.of(new Finding(
                    "INVALID_COUNTS","Negative count"
                ))
            );
        }

        // Empty population needs a separate approved policy.
        if (e.expectedUnique()==0
                || e.observedUnique()==0) {
            return new Decision(
                "UNKNOWN",null,null,null,
                List.of(new Finding(
                    "EMPTY_OR_UNKNOWN_DENOMINATOR",
                    "Needs verified EMPTY_VALID policy"
                ))
            );
        }

        long classified;
        try {
            classified=Math.addExact(
                Math.addExact(
                    e.acceptedUnique(),
                    e.quarantinedUnique()
                ),e.pendingUnique()
            );
        } catch (ArithmeticException ex) {
            return new Decision(
                "UNKNOWN",null,null,null,
                List.of(new Finding(
                    "COUNT_OVERFLOW","Invalid total"
                ))
            );
        }
        if (classified!=e.observedUnique()
                || e.pendingUnique()!=0
                || e.attempts()<e.observedUnique()) {
            return new Decision(
                "UNKNOWN",null,null,null,
                List.of(new Finding(
                    "INCOMPLETE_ASSESSMENT",
                    "Raw/decisions/attempts mismatch"
                ))
            );
        }

        BigDecimal receipt=ratio(
            e.observedUnique(),e.expectedUnique()
        );
        BigDecimal quarantine=ratio(
            e.quarantinedUnique(),classified
        );
        BigDecimal usable=ratio(
            e.acceptedUnique(),e.expectedUnique()
        );

        // Non-waivable controls.
        if (e.hashConflictIds()>0)
            reasons.add(new Finding(
                "HASH_CONFLICT","Event identity ambiguous"
            ));
        if (e.factMissingKeys()>0
                || e.factExtraKeys()>0
                || e.factValueMismatches()>0)
            reasons.add(new Finding(
                "FACT_PARITY",
                "Accepted key/value set not equal to fact"
            ));
        if (e.securityIncidents()>0)
            reasons.add(new Finding(
                "SECURITY","Cross-tenant/privacy incident"
            ));

        if (!reasons.isEmpty()) {
            return new Decision(
                "BLOCK",receipt,quarantine,usable,
                List.copyOf(reasons)
            );
        }

        boolean ratioPass=
            receipt.compareTo(c.receiptMin())>=0
            && quarantine.compareTo(c.quarantineMax())<=0
            && usable.compareTo(c.usableMin())>=0;

        boolean fullSource=
            e.expectedUnique()==e.observedUnique();
        boolean noQuarantine=e.quarantinedUnique()==0;

        if (!fullSource)
            reasons.add(new Finding(
                "SOURCE_GAP",
                "Expected-observed="+
                  (e.expectedUnique()-e.observedUnique())
            ));
        if (!noQuarantine)
            reasons.add(new Finding(
                "QUARANTINED",
                "Quarantined="+e.quarantinedUnique()
            ));

        // Full READY requires no missing/invalid events.
        if (ratioPass && fullSource && noQuarantine)
            return new Decision(
                "READY",receipt,quarantine,usable,
                List.of()
            );

        if (c.requireFullSource() && !fullSource
                || c.requireZeroQuarantine()
                    && !noQuarantine) {
            reasons.add(new Finding(
                "HARD_CONSUMER_GATE",
                "Full source / zero quarantine required"
            ));
            return new Decision(
                "BLOCK",receipt,quarantine,usable,
                List.copyOf(reasons)
            );
        }

        if (c.allowLimitedPreview()
                && ratioPass
                && grant!=null
                && grant.validAt(
                    e.snapshotId(),c.consumerId(),asOf
                )) {
            reasons.add(new Finding(
                "APPROVED_LIMITED_PREVIEW",
                "Accepted-only; cannot use for settlement"
            ));
            return new Decision(
                "READY_WITH_LIMITATIONS",
                receipt,quarantine,usable,
                List.copyOf(reasons)
            );
        }

        if (!ratioPass)
            reasons.add(new Finding(
                "CONTRACT_RATIO_BREACH",
                "One or more thresholds failed"
            ));
        else
            reasons.add(new Finding(
                "NO_VALID_EXCEPTION",
                "Limited preview requires approval"
            ));

        return new Decision(
            "BLOCK",receipt,quarantine,usable,
            List.copyOf(reasons)
        );
    }

    static void check(boolean ok,String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Instant asOf=Instant.parse(
            "2026-12-10T10:25:00Z"
        );
        Instant from=Instant.parse(
            "2026-12-01T00:00:00Z"
        );

        Evidence w0=new Evidence(
            "source-W0-v1",
            2400,2350,2370,
            2325,25,0,
            0,0,0,0,0,
            true,true
        );

        Contract finance=new Contract(
            "A2-FINANCE-W0-v1",
            "FINANCE_SETTLEMENT",
            new BigDecimal("1.000"),
            new BigDecimal("0.000"),
            new BigDecimal("1.000"),
            true,true,false,from,null
        );

        Contract ops=new Contract(
            "A2-OPS-W0-v1",
            "OPS_DASHBOARD",
            new BigDecimal("0.970"),
            new BigDecimal("0.020"),
            new BigDecimal("0.950"),
            false,false,true,from,null
        );

        Contract source=new Contract(
            "A1-SOURCE-W0-v1",
            "CURATED_PROVIDER",
            new BigDecimal("0.995"),
            new BigDecimal("0.005"),
            BigDecimal.ZERO,
            false,false,false,from,null
        );

        ExceptionGrant approved=new ExceptionGrant(
            "source-W0-v1","OPS_DASHBOARD",
            "u-data-owner","u-ops-owner",
            Instant.parse("2026-12-10T10:22:00Z"),
            Instant.parse("2026-12-10T10:23:00Z"),
            Instant.parse("2026-12-10T11:00:00Z"),
            true,true
        );

        Decision sourceSlo=assess(
            w0,source,null,asOf
        );
        Decision f=assess(w0,finance,null,asOf);
        Decision o=assess(w0,ops,approved,asOf);

        check("BLOCK".equals(sourceSlo.status()),
            "A1 must be breached");
        check("BLOCK".equals(f.status()),
            "Finance needs 100% source, 0 quarantine");
        check(
            "READY_WITH_LIMITATIONS".equals(o.status()),
            "Ops approved accepted-only preview"
        );

        check(
            o.receipt().compareTo(
                new BigDecimal("0.979166"))>0,
            "Receipt must be ~97.9167%"
        );
        check(
            o.quarantine().compareTo(
                new BigDecimal("0.010638"))>=0,
            "Quarantine ~1.0638%"
        );
        check(
            o.usable().compareTo(
                new BigDecimal("0.96875"))==0,
            "Usable 96.875%"
        );

        Decision expired=assess(
            w0,ops,approved,
            Instant.parse("2026-12-10T11:00:00Z")
        );
        check("BLOCK".equals(expired.status()),
            "Preview expires at exact boundary");

        Evidence wrongFact=new Evidence(
            "source-W0-v1",
            2400,2350,2370,
            2325,25,0,
            0,1,0,0,0,
            true,true
        );
        check(
            "BLOCK".equals(
                assess(wrongFact,ops,approved,asOf)
                    .status()
            ),
            "Accepted fact key mismatch non-waivable"
        );

        Evidence unknownManifest=new Evidence(
            "source-W0-v1",
            2400,2350,2370,
            2325,25,0,
            0,0,0,0,0,
            true,false
        );
        check(
            "UNKNOWN".equals(
                assess(unknownManifest,ops,approved,asOf)
                    .status()
            ),
            "Unverified manifest cannot be READY"
        );

        Evidence securityBreach=new Evidence(
            "source-W0-v1",
            2400,2350,2370,
            2325,25,0,
            0,0,0,0,1,
            true,true
        );
        check(
            "BLOCK".equals(
                assess(securityBreach,ops,approved,asOf)
                    .status()
            ),
            "Security breach non-waivable"
        );

        System.out.println("A1: "+sourceSlo);
        System.out.println("Finance: "+f);
        System.out.println("Ops: "+o);
        System.out.println(
          "PASS: independent agreements and hard gates"
        );
    }
}
```

### 28.1. Boundaries of Using the Java Evaluator

- Input evidence **is assumed pre-verified by an independent collector**. Never treat a snapshot produced by the candidate pipeline itself as an authoritative oracle.
- `sourceSlo.status() == BLOCK` in Java indicates **failing `A1` contract targets**; incident records should display **`BREACHED`** rather than calling it a consumer release decision. Production separates these two fields as in Section 13.
- `assess` does not verify **authorized approver identities**, exact source cutoffs, data product ACL/purpose, publication revisions, reference metadata, or consumer caches.
- Java returns `UNKNOWN` when `expected=0`/`observed=0`; production may support `EMPTY_VALID` if the manifest verifies it and policy permits.
- The code uses `BigDecimal` to avoid binary floating-point threshold errors; money requires integer minor units/`BigInteger` or explicit decimal scale—**never `double`**.
- The grant holds two distinct principal strings without proving **separation of duties via directory/trust identity**; verify explicitly.
- Sample SQL/Java do not prove an output actually published before deadline or was ACKed by consumers. They are **decision tests**, not the full publication workflow.
- When a provider repairs the source past cutoff, preserve the **on-time breach** and evaluate the new revision without overwriting historical observations.

## 29. Continuous Monitoring of Effective Agreements

Agreements work only when metrics and alerts are measured **on schedule and on exact scope**.

| Metric | Meaning | Recipient |
|---|---|---|
| `on_time_receipt_coverage` | Delivered completely within source cutoff | Source Owner |
| `eventual_receipt_coverage` | Delivered completely after repair, preserving on-time history | Source/Steward |
| `manifest_verification_status` | Whether denominator is trustworthy | Source Owner, Data Owner |
| `distinct_payload_conflicts` | Identity/correction violations | Producer/Custodian |
| `assessment_coverage` | Whether raw events all have decisions | Steward/Custodian |
| `quarantine_rate_by_reason` | Defects classified by source/reference | Source/Reference Owners |
| `missing_source_partition_count` | Partitions lacking manifest/data | Source Owner |
| `accepted_fact_key_diff` | Missing/extra facts | Curated Provider |
| `accepted_fact_value_diff` | Wrong amounts/currencies | Curated Provider/Finance |
| `publication_deadline_breaches` | Consumer received late | Service + Consumer Owner |
| `active_waiver_count/age` | Prolonged temporary exceptions | Data Owner, Consumer Owner |
| `consumer_readiness_by_contract` | Finance differs from Ops | Each Consumer Owner |
| `metric_collector_health` | Whether monitoring ran completely | Platform |
| `incident_ack_latency` | Whether responders engage on time | Incident Owner |
| `repeat_breach_rate` | Fixing symptoms vs. root causes | Data Owner |
| `data_contract_change_lead_time` | Version changes with advance notice | Governance Steward |

### 29.1. Monitor the Monitor

If a monitor is scheduled for 12 windows/day yet runs only 9, a report of "9/9 pass" hides **3 missing measurements**. Track:

\[
measurement\_coverage
=\frac{9}{12}=75\%.
\]

**"No alerts" due to a dead collector** must never be translated as "all quality contracts met". Every expected evaluation tick needs a measurement record or `MISSING_MEASUREMENT` status escalated to an owner.

### 29.2. Route Alerts by Clause, Not Column Name

A batch has:

- Missing source count 50 → **Source Owner**.
- 15 `INVALID_AMOUNT` → **Source Producer + domain SME**.
- 10 `UNKNOWN_MERCHANT_REFERENCE` → **Reference Owner**.
- 1 fact mismatch → **Curated Provider/Custodian**.
- Finance blocked from settling → **Finance Consumer Owner** notified immediately.

Incident tables should hold **one `incident_id`** with per-root-cause-owner sub-tasks rather than spawning five unrelated incidents simply because each metric has its own alert rule.

## 30. Handling Agreement Breaches: Workflow and Responsibilities

A minimal workflow:

1. **Detect:** collector captures exact snapshot/as-of, metric definition, contract/version.
2. **Verify:** manifest/denominator, raw identities/hashes, partitions, decision/fact parity, monitoring health.
3. **Classify:** source breach, reference issue, curated provider failure, or consumer misuse.
4. **Assess impact:** Finance cutoff, Ops preview, affected currencies/tenants/keys.
5. **Notify:** producer/provider/consumer owners on exact escalation lists—not generic group emails.
6. **Contain risk:** block bad facts from publishing; block Finance settlement when source data is incomplete.
7. **Plan remediation:** owner, deadline, source/reference repair, replay mode, rollback.
8. **Evaluate exception:** Ops accepted-only strictly if metrics/hard gates/approvals pass; log residual risk.
9. **Execute repair:** source replay/repair, effective-dated reference fix, deterministic revalidation.
10. **Reconcile:** source manifest → raw unique → decision → fact → publication revision.
11. **Notify revision:** consumer ACK, cache invalidation, expiry handling.
12. **Verify recovery:** preserve on-time breach history; measure eventual data quality anew.
13. **Close incident:** root cause, regression tests, evidence, and consumer owner confirmation.
14. **Improve agreement:** if business models genuinely shifted, file a change request; never edit thresholds silently.

### 30.1. A Breach Does Not Become Resolved After a Waiver

`OPS_READY_WITH_LIMITATIONS` means only that Ops **may consume a subset**. The source breach for 50 missing events and quarantine issues remains open. Maintain the ticket and root-cause SLA until repair proof arrives.

## 31. Changes, Versioning, and Renegotiation

An agreement may require revision when:

- Source cadence, holiday calendars, or cutoffs change.
- Event grain, schema, currency units, or reference lookup semantics change.
- Volume growth renders old baselines unsuitable.
- A consumer expands from Ops preview to Finance reporting.
- SLOs are too tight (false alarms) or too loose (false negatives).
- Security, legal, or access policies change.
- New partitions/tenants onboard or Data Ownership transfers.
- New policies are needed for late events, corrections, or CDC.

### 31.1. Changes Require an Effective Time

```text
change_request_id
old_contract_id/version
proposed_contract_id/version
reason and measured evidence
impacted data products, tenants, consumers
old/new metric definitions and thresholds
effective_from / backfill policy
data owner and consumer owner approvals
security review if applicable
migration, dry-run, rollback
notification/ACK, incident carry-over
monitoring after activation
```

Never edit `A1-v1` from 99.5% to 97% after seeing 97.9167% and report the source never breached. If the business formally lowers the target, create **`A1-v2`** with an approved effective date while preserving **`A1-v1` breach history**.

### 31.2. Backtesting Candidate Policies Before Rollout

Run both policy versions on the **same snapshot/as-of**:

- How many breaches stop firing?
- Would any damaging historical breaches have been missed?
- Do critical consumer SLAs change?
- Could a new threshold mask a failing tenant/partition?
- Are new source manifests or metric collectors needed?
- Are ownership and on-call routing updated?

**Fewer alerts** does not automatically mean a better agreement; weigh **false-negative cost and consumer impact**.

## 32. Quality Agreement Test Matrix

| ID | Condition / Fixture | Required Outcome |
|---|---|---|
| C01 | Verified expected 2,400, raw 2,350 | Receipt ≈ 97.9167%, `A1` `BREACH` |
| C02 | Attempts 2,370, 20 identical retries | Raw unique 2,350, conflicts 0 |
| C03 | Same ID, differing payload hash | `BLOCK_IDENTITY_CONFLICT` |
| C04 | Unverified manifest | `UNKNOWN_MANIFEST`, not `READY` |
| C05 | Verified manifest expected 0 / raw 0 | `EMPTY_VALID` per policy, not 0/0 |
| C06 | Manifest expected > 0 / raw 0 | `BLOCK_MISSING_SOURCE` |
| C07 | `P0` full, `P1` missing 50 | Per-partition gap 50; `P0` does not offset `P1` |
| C08 | Decisions accepted 2,325 / quarantined 25 | Assessment coverage 100% |
| C09 | 25/2,350 quarantined | 1.0638%, breaches `A1` 0.5% |
| C10 | 15 invalid amounts, 10 unknown references | Reasons routed to right owners |
| C11 | Raw 2,350 yet decisions 2,349 | `UNKNOWN_INCOMPLETE_ASSESSMENT` |
| C12 | 25 violations across 10 events | Event error rate uses 10 events, not 25 |
| C13 | Accepted 2,325, fact 2,325, matching keys/values | Fact parity `PASS` |
| C14 | Fact missing `E0500`, extra `E2300`, same count | `FULL OUTER` diff `FAIL` |
| C15 | Fact wrong amount/currency with right key count | `BLOCK_VALUE_PARITY` |
| C16 | Finance coverage < 100% | Finance `BLOCK` |
| C17 | Finance full source yet quarantine > 0 | Finance `BLOCK` |
| C18 | Ops coverage >= 97%, error <= 2%, usable >= 95% | Candidate only; still needs approvals/hard gates |
| C19 | Ops dual-approved, accepted-only, security 0 | `READY_WITH_LIMITATIONS` |
| C20 | Ops missing one approver | `BLOCK` |
| C21 | Two signatures by same principal when policy requires independence | `BLOCK_APPROVAL_CONFLICT` |
| C22 | Waiver for different consumer/snapshot | `BLOCK_SCOPE` |
| C23 | Waiver revoked prior to expiry | `BLOCK` |
| C24 | As-of equals `expiresAt` 11:00 | `BLOCK`/`NO_WAIVER` |
| C25 | Ops preview includes quarantined records | `BLOCK_PROJECTION` |
| C26 | Security/PII incident > 0 | `BLOCK` regardless of rate |
| C27 | Late source repair past cutoff | Eventual improves; on-time breach kept |
| C28 | Collector failed to run | `MISSING_MEASUREMENT`, not `PASS` |
| C29 | Rule/metric denominator changed without version | `BLOCK_CONTRACT_CHANGE` |
| C30 | Reference snapshot changed during replay | `NOT_COMPARABLE` / new evaluation |
| C31 | Owner/approver loses authority mid-flow | Revalidate authority at release |
| C32 | Ops caches preview past expiry | Revoke/invalidate |
| C33 | Finance unwaivable yet Ops waiver exists | Finance remains `BLOCK` |
| C34 | Expected manifest count auto-filled from raw | `INVALID_EXPECTED_EVIDENCE` |
| C35 | Zero hash conflicts yet typed ID fields differ | `BLOCK_TYPED_CONFLICT` |
| C36 | Curated candidate finishes 10:18 yet Finance `BLOCK` | No Finance publication |
| C37 | Ops approved 10:23, published 10:24, due 10:30 | On-time Ops limited preview |
| C38 | Consumer receives two publication revisions | `Supersedes`/retraction; never double-add |
| C39 | `A1` source threshold changed post-incident | Audit old breach, new effective version |
| C40 | Source manifest missing a required partition | `UNKNOWN_PARTITION_INVENTORY` |
| C41 | 14 quarantined events fixed, denom 2,350 unchanged | `A1` quarantine target can pass; Finance still not `READY` |
| C42 | Source adds 38 events on time (counterfactual) | `>= 99.5%` source SLO, not 100% Finance |
| C43 | Report uses current snapshot for historical as-of | Reject historical look-ahead |
| C44 | Ops metrics pass yet accepted facts mismatch | `BLOCK` hard gate |
| C45 | Defects occur solely in another tenant | Must not corrupt `T1` agreement scope |

**Unit tests** check ratios, denominators, and boundary/expiry conditions; **integration tests** check manifests, key parity, and source snapshots; **contract tests** check upstream sources and schema semantics; **end-to-end tests** check approval→publication→ACL/TTL→consumer ACK. Every test must state **input, expected status, reason, and evidence**, not just "SQL ran without error".

## 33. Practice Exercises with Answers

### 33.1. Exercise A — Computing Source Quality per Manifest

Source commits to 2,400 expected unique events, 2,350 arrived, plus 20 retry attempts. Source receipt SLO is `>= 99.5%`.

**Answer A:** Unique receipt `2350/2400 ≈ 97.9167%`, **`BREACHED`**. `2370/2400` is wrong because attempts are not unique business events. Source count gap = 50.

### 33.2. Exercise B — Per-Partition Evaluation

`P0` expected/observed `1200/1200`; `P1` `1200/1150`.

**Answer B:** `P0` 100%; `P1` `1150/1200 ≈ 95.8333%`. Global ≈ 97.9167%. If policy requires every partition `>= 99.5%`, `P1` breaches; `P0` cannot compensate for `P1`. Do not infer missing event IDs if the manifest does not supply them.

### 33.3. Exercise C — How Many Events Does the 99.5% Source Threshold Need?

Expected 2,400; raw 2,350. How many unique events are needed to meet the target, and to satisfy Finance?

**Answer C:** 99.5% target needs `ceil(2400 × 0.995) = 2388` → short by **38** relative to observed. Finance 100% needs all **50** events, plus remaining quality gates. These are two different thresholds.

### 33.4. Exercise D — Error Rate with Exact Denominator

Raw unique 2,350, accepted 2,325, quarantined 25, pending 0. Source max error 0.5%, Ops max 2%.

**Answer D:** `25/2350 ≈ 1.0638%` → **`A1 BREACH`**, yet under Ops preview's 2% limit. Decision coverage `(2325+25)/2350 = 100%`, which does not mean the source is complete.

### 33.5. Exercise E — How Many Quarantined Items Must Be Fixed for the Source Target?

Quarantined 25/2,350; limit `<= 0.5%`; denominator unchanged.

**Answer E:** Max quarantined count is 11 (since `0.005 × 2350 = 11.75`). Must fix **at least 14** to leave 11 or fewer. Never delete raw rows or artificially shrink the denominator. Finance still needs **zero** unresolved quarantines.

### 33.6. Exercise F — Accepted Share and Usable Expected

Accepted 2,325, observed 2,350, expected 2,400.

**Answer F:** `accepted_share = 2325/2350 ≈ 98.9362%`; `usable_vs_expected = 2325/2400 = 96.875%`. Never call 98.9362% source completeness.

### 33.7. Exercise G — Fact Projection Monetary Total

2,325 accepted events, each exactly 20,000 VND minor. Fact table has all 2,325 keys accurately.

**Answer G:** Total accepted/fact = **46,500,000 VND**. This is **not the authoritative total of 2,400 expected events**; the 50 missing and 25 quarantined items have unknown/unaccepted amounts.

### 33.8. Exercise H — Why Is Finance Still `BLOCK`?

Curated build finished at `10:18` ahead of Finance's `10:20` deadline; accepted-fact diff = 0.

**Answer H:** On-time build **does not** mean Finance is ready. Source 2,350/2,400 and 25 quarantined violate `F1`/`F2`; **Finance `BLOCK`/`NOT_READY`**, no settlement publication. Past `10:20` without readiness, a **consumer deadline breach** also occurs.

### 33.9. Exercise I — Why Can Ops Preview?

Ops thresholds: `receipt >= 97%`, `error <= 2%`, `usable >= 95%`; fact parity 0, zero security issues, dual scope-matched approvals, expiry `11:00`.

**Answer I:** `receipt ≈ 97.9167%`, `error ≈ 1.0638%`, `usable = 96.875%` are all within range. **`READY_WITH_LIMITATIONS`** strictly for the 2,325 accepted-only keys, disclosing 50 missing source / 25 quarantined, prohibited for settlement, valid only before expiry. `A1` breach stays open.

### 33.10. Exercise J — Expired Waiver

Ops waiver has `expires_at = 11:00:00Z`. Evaluate `10:59:59Z` and `11:00:00Z` with the source still unfixed.

**Answer J:** At `10:59:59` it can still be active if unrevoked and hard gates `PASS`; at `11:00:00` it **expires** under `[start,end)`, so new previews must `BLOCK` and caches must revoke. Never renew by mutating the old row without audit.

### 33.11. Exercise K — A "Small" Privacy Error

One cross-tenant incident occurs across 2,350 events while all other source metrics near targets.

**Answer K:** `BLOCK` via **non-waivable security gate**; never divide `1/2350` to claim the risk is negligible. Security Owner must investigate access controls, exposure, and consumer impact.

### 33.12. Exercise L — Agreement When Manifest Is Missing

Raw has 2,350 unique events yet the manifest is unclosed; the source says "around 2,400".

**Answer L:** Authoritative coverage is **`UNKNOWN_MANIFEST`**, never reporting 97.9167% as a `FINAL` measure. An estimated volume signal may appear separately with confidence bounds, yet cannot authorize Finance or previews requiring verified manifests.

### 33.13. Exercise M — Quarantine Split Across Multiple Owners

15 `INVALID_AMOUNT` and 10 `UNKNOWN_MERCHANT_REFERENCE`.

**Answer M:** Source Producer/domain owner investigates the 15 negative-amount events; Reference Data Owner investigates the 10 unknown references; Data Steward triages/measures exact unique counts; Custodian assists reprocessing. Never blame the producer for all 25 if references belong elsewhere.

### 33.14. Exercise N — Matching `COUNT`, Wrong Keys

Accepted has 2,325 unique events. Fact also has 2,325 rows, yet misses `E0050` and includes quarantined `E2330`.

**Answer N:** `COUNT` matches yet **`FULL OUTER KEY DIFF`** shows 1 missing, 1 extra ⇒ **`BLOCK_FACT_PARITY`**, even with an Ops waiver. Never let a coincidental monetary sum `PASS`.

### 33.15. Exercise O — `A1` Contract Threshold Loosened

Post-incident, the producer proposes lowering `A1` source coverage from 99.5% to 97%. Can `W0`'s incident be rewritten as `MET`?

**Answer O:** **No.** Create `A1-v2` with approvals, `effective_from`, consumer impact assessment, and backtesting; preserve `W0`'s `A1-v1` violation. Editing contracts never fixes historical data or consumer settlement.

### 33.16. Exercise P — Late Delivery After Cutoff

Source delivers the remaining 50 events at `10:26`, past source deadline `10:16` and Finance deadline `10:20`.

**Answer P:** `eventual_coverage` can hit 100% if keys are valid, yet **on-time coverage 97.9167%** and deadline breaches remain. Run a new snapshot/revalidation without erasing SLA breaches; Finance must still verify the 25 quarantined items, accuracy, and consumer revision.

### 33.17. Exercise Q — Are 20 Retries Bad?

20 identical ID/hash attempts exist across 2,370 delivery attempts, raw unique 2,350.

**Answer Q:** Retry attempts share = `20/2370 ≈ 0.84388%`; at-least-once retries themselves can be normal. With an idempotent receiver, zero extra unique facts are created. Differing hashes for the same ID or sinks multiplying effects must `BLOCK` and be investigated.

### 33.18. Exercise R — Collector Failed to Run

Contract mandates measuring 12 windows/day yet the collector has only 9 observations, all `MET`.

**Answer R:** Measurement coverage = `9/12 = 75%`. **Never report 100% contracts met** while 3 windows went unmeasured. Emit `MISSING_MEASUREMENT`/`UNKNOWN` and open a monitor incident.

### 33.19. Exercise S — Writing a Verifiable Clause

A team proposes: "data will be complete, accurate, and timely; if errors happen, we will fix them fast."

**Answer S:** Missing **dataset/tenant/source, grain, expected source authority, numerator/denominator, rule versions, target, deadline, as-of, severity, owner, evidence, escalation, fix/restate protocol, authorities/approvals, effective dates**. Rewrite as e.g. `source.receipt_coverage >= 0.995, at 10:16Z per W0, denominator verified manifest expected unique, raw IDs deduped, source owner accountable, breach creates incident + consumer notice`.

### 33.20. Exercise T — One Person Signing Both Sides

Policy mandates **independent** Data Owner and Ops Consumer Owner, yet both waiver fields hold the same principal.

**Answer T:** Fails separation of duties despite two role labels. Require an authorized independent approver/delegate per policy, verify directory identity, and store evidence. Do not release the preview until valid approvals exist.

## 34. Runbook for Deploying the `W0` Agreement

1. **Lock subject:** `orders_curated/T1/ORDER_API/W0`, event identity, and source inventory.
2. **Select expected source:** verified manifest 2,400, `P0`/`P1` 1,200 each.
3. **Lock deadlines:** source `10:16`, Finance `10:20`, Ops preview `10:30` UTC; explicit timezone and calendar.
4. **Lock versions:** source schema, manifest, rules, references, data product, contracts.
5. **Define metrics:** receipt/quarantine/accepted/usable, exact key/value parity, timestamps/finality.
6. **Assign accountability:** Source Owner `A` for source delivery; Data Owner `A` for quality policy; Custodian implements; Consumer Owners sign per use case.
7. **Collect evidence:** attempts 2,370, unique 2,350, quarantine reasons, and accepted facts.
8. **Verify identities:** 20 identical retries, zero same-ID payload conflicts.
9. **Compute metrics:** receipt 97.9167%; quarantine 1.0638%; usable 96.875%; source gap 50.
10. **Mark `A1 BREACHED`**, keeping v1 thresholds and source cutoff evidence.
11. **Reconcile accepted→fact:** 2,325 keys, 46,500,000 VND, diff 0.
12. **Block Finance** per `F1`/`F2` and log deadline impact.
13. **Ops preview request:** verify `O1`–`O11`, security gate, and dual approvals.
14. **Grant Ops accepted-only** after approvals at 10:22/10:23, release 10:24, expiry 11:00.
15. **Publish limitations** clearly disclosing 50 missing source / 25 quarantined, as-of, and non-settlement restriction.
16. **Open sub-tasks:** source gap, invalid amount, unknown reference; assign each root owner.
17. **Repair and replay under control:** never overwrite raw; use versioned source/reference snapshots.
18. **Re-check on-time vs. eventual:** preserve prior breach, capture new observation, never backdate.
19. **Once source and rules pass**, evaluate Finance readiness, publication revision, and consumer ACK.
20. **Close incident / review agreement:** root cause, regressions, rates/trends, owner acknowledgments.

### 34.1. Illustrative Outcome Record

```text
Dataset          orders_curated / T1
Source snapshot  source-W0-v1
As-of            2026-12-10T10:25:00Z
Manifest         CLOSED / VERIFIED / 2400 expected
Raw unique       2350 (50 missing by count)
Attempts         2370 (20 benign retries)
Decision         2325 accepted + 25 quarantined
Rule reasons     15 invalid amount; 10 unknown merchant ref
Fact projection  2325 keys, 46500000 VND, key/value diff=0

A1 SOURCE_INPUT   BREACHED
  receipt 97.9167% < 99.5%
  quarantine 1.0638% > 0.5%

A2 FINANCE        BLOCK
  full-source and zero-quarantine hard gates fail
  no settlement publication

A2 OPS            READY_WITH_LIMITATIONS
  accepted-only projection
  approved by Data Owner and Ops Consumer Owner
  preview released at 10:24Z
  50 missing and 25 excluded explicitly disclosed
  expires at 11:00Z
  not valid for settlement

Owner follow-up:
  Source Owner       source gap, amount violations
  Reference Owner    unknown merchant references
  Data Steward       metric evidence, incident tracking
  Custodian          replay, parity, publication controls
  Consumer Owners    decision/impact/ACK
```

## 35. Design Mistakes to Avoid

| Mistake | Why It Is Dangerous | Correct Practice |
|---|---|---|
| Calling an SLA "99% quality" | Lacks population/hard gates | Metric-by-metric contract |
| Counting attempts as unique events | Retries inflate completeness | Business identity + hash |
| Skipping source manifest verification | Expected fluctuates with actual | Verified source denominator |
| Using `accepted/raw` as completeness | Masks unarrived records | Receipt vs. acceptance metrics |
| Merging quarantined and source missing | Confuses root cause/denominator | Two independent populations |
| Counting violations as unique errors | Rate can exceed 100% | `COUNT(DISTINCT affected_keys)` |
| Measuring late and marking on-time `PASS` | Erases SLA breaches | Immutable as-of observations |
| Using global counts only | Partition `P1` loss hidden | Per-partition inventory |
| Test execution `PASS` = Finance `READY` | Bypasses hard business gates | Separate outcome/readiness |
| One Data Owner signing all consumer readiness | Misses use-case risk | Consumer Owner authority |
| Waivers without purpose limits | Preview leaked to settlement | Scope/purpose labels |
| Waivers without expiry | Defects linger indefinitely | Time-limited revocable approvals |
| Waivers stating "allow 25 invalid" | Bad values may display | Accepted-only projection |
| Letting waivers bypass security/ACL | Data leaks | Non-waivable common gates |
| Neglecting key/value parity | Counts and sums can mask swaps | `FULL OUTER` key/value diff |
| Lacking source correction semantics | Replays create business duplicates | Idempotent revision protocol |
| Adjusting thresholds post-incident | Rewrites history prettier | Versioned change control |
| Treating estimated baseline as authoritative | Misstates `N` missing events | Label `ESTIMATED` vs. `VERIFIED` |
| "No alerts" due to dead collector | Missed monitoring windows | Monitor the monitor |
| Blaming source for reference bugs | Wrong owner/remediation | Attribution triage |
| Forgetting consumer ACKs/caches | Stale versions stay in use | Revision/TTL/notifications |
| Calling preview complete data | Business misuse | Explicit limitations |
| Summing multiple currencies into one total | Unit corruption | Per-currency reconciliation |
| Changing JSON/YAML contracts without approval | Policy drift | Signoff/effective version |
| Listing an owner name without authority | Invalid decision | Registry and active approval |
| Equating "data fixed" with "no SLA breach" | Loss of audit trail | On-time vs. eventual |
| Using production fact/outbox for replay tests | Real production side effects | Isolated sandbox, no side effects |

## 36. Summary

**Establishing quality agreements between providers and consumers** turns business expectations into **measurable terms with accountable owners**. Separate **source -> data product** agreements from **data product -> consumer** agreements, specifying **business grain, verified manifests, denominators, windows/as-of timestamps, metric/rule/reference versions, source and publication deadlines, hard gates, and incident/waiver/change processes**.

In the fixture, **source expected 2,400, received 2,350 unique, saw 20 retries, accepted 2,325, and quarantined 25**: receipt rate **97.9167%** breaches the source target **99.5%**; observed quarantine rate **1.0638%** breaches the **0.5%** target; accepted/fact holds **2,325 keys, 46,500,000 VND, zero parity mismatch**. **Finance is `BLOCK`** due to 50 missing source events and 25 remaining defects; **Ops may be `READY_WITH_LIMITATIONS`** under `>=97% receipt, <=2% quarantine, >=95% usable`, dual approval, accepted-only projection, non-waivable gates, and expiry. The Ops waiver **does not erase the provider's breach**, does not apply to Finance, and must never rewrite historical observations. A sound agreement ensures every party knows **what must be delivered, how far it may be used, what evidence applies, who acts on failures, and when normal usage may resume**.
