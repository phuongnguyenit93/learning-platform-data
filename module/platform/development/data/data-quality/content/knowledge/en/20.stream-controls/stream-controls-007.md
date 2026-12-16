# Reconciling Against Reference Data Changing During Processing

> **Chapter:** Stream Controls  
> **Module:** DATA_QUALITY  
> **Objective:** Control streaming event quality when catalogs, customer statuses, exchange rates, policies, or reconciliation sources change while events are being processed. Learners separate event time, processing time, effective time, and reference recorded time; build versioned temporal/as-of joins with watermarks and readiness proofs; classify `PASS`/`FAIL`/`INSUFFICIENT_DATA`/`NOT_APPLICABLE`; resolve out-of-order CDC updates, retroactive corrections, replays, and downstream propagation; and practice PostgreSQL SQL, Java 17, and evidenced pipeline monitoring.

## 1. Scenario: Same Transaction, Changing Check Outcomes

The `orders` system continuously receives sales events. To verify whether a customer is eligible to transact when placing an order, the pipeline references the `customer_status` catalog maintained by customer administration.

For example, in tenant `T1`:

| Time | Event / Change |
| --- | --- |
| 09:00 | Customer `C-42` is `ACTIVE` under the effective registry. |
| 10:00 | Order `O-100` occurs, `event_at=10:00`. |
| 10:05 | Registry transitions `C-42` to `BLOCKED`, **effective at 10:05**. |
| 10:07 | Order `O-100` reaches the stream processor late due to network delay. |
| 10:09 | Another order `O-101` occurred at 10:06 and also just arrived. |

If the processor looks up the **latest value at 10:07** for both orders, it will mark `O-100` invalid even though at **10:00** the customer was still ACTIVE. If it holds only the 09:00 snapshot, it can miss that `O-101` occurred after 10:05 when the customer was already BLOCKED.

**Stream data quality reconciliation must explicitly answer: "valid under which reference state, effective when, known to the system at what time, and backed by sufficient evidence to conclude?"**

### 1.1. Separating the Business Event From Processing Arrival

```text
Order O-100:
  tenant_id            = T1
  source_system        = SALES_A
  order_id             = O-100
  customer_id          = C-42
  event_at             = 2026-12-10 10:00 +07
  ingested_at          = 2026-12-10 10:07 +07

Reference customer C-42:
  ACTIVE valid_from    = 2026-12-10 09:00 +07
  ACTIVE valid_to      = 2026-12-10 10:05 +07
  BLOCKED valid_from   = 2026-12-10 10:05 +07
```

If the contract requires checking **transaction eligibility at `event_at`**, `O-100` can PASS customer status while `O-101` at 10:06 can FAIL. If checking **payment eligibility at actual authorization time**, the relevant business time may be `authorization_at` rather than `event_at`. Never blindly reuse one timestamp across all rules.

### 1.2. Why Joining by Key Alone Is Not Enough

```sql
-- Anti-pattern for historical rules keyed by event time:
SELECT o.order_id, c.customer_status
FROM orders_stream_materialized AS o
LEFT JOIN customer_current AS c
  ON c.tenant_id = o.tenant_id
 AND c.customer_id = o.customer_id;
```

This query returns `customer_current` **at query execution time**, not the status **when the event occurred**. For historical rules, outcomes shift across re-runs even when the event never changed. `orders_stream_materialized` and `customer_current` are illustrative placeholders; practice tables are defined in later sections.

### 1.3. Six Relevant DQ Dimensions

- **Completeness:** have the reference source and required partitions/key-ranges caught up to the evaluation cutoff?
- **Validity:** do customer IDs, status domains, and effective dates obey the contract?
- **Accuracy:** does the status match the authoritative source at the right business time and scope?
- **Consistency:** do the stream, reference CDC, materialized state, and outputs share consistent versions and semantics?
- **Uniqueness:** does a logical reference key/timestamp contain conflicting versions from replays or bad source data?
- **Timeliness:** do reference CDC and quality decisions arrive within SLA, especially for delayed events?

A format-valid customer ID `C-42` **does not prove** eligibility to transact; an on-time source event **does not prove** reference tables have finalized either.

## 2. Defining Exactly What "Changing Reference" Means

### 2.1. Common Reference Data Types

| Reference Data | Type of Change | Quality Rules Likely Needed |
| --- | --- | --- |
| Customer status | `ACTIVE → BLOCKED` effective at T | Was transaction allowed at authorization time? |
| Product SKU catalog | Added, deprecated, recategorized | Was SKU in active domain on sale date? |
| FX exchange rate | Varies by date, currency pair, rate type | Did conversion use the right pair/date/version? |
| VAT / tax policy | Rules effective by region and date | Does tax match policy at invoice issuance? |
| Entity / MDM mapping | Customer merges/splits, alias fixes | Was event bound to right entity at effective time? |
| Transaction limits | Continuously updated with source sequences | Which snapshot/cutoff bound the limit threshold? |
| Blocklist / allowlist | Additions/removals with reaction SLAs | Evaluate at event time, authorization time, or current time? |
| Delivery / holiday calendar | Future or retroactive calendar edits | Does timeliness SLA use the right calendar version? |

**Not all references share the same temporal semantics.** "Customer ACTIVE at order placement" differs from "at payout execution, customer remains eligible to receive funds." Policies must declare the exact business time before choosing the JOIN strategy.

### 2.2. Time Models

| Time Field | Example | Question Answered |
| --- | --- | --- |
| `event_at` | 10:00 | When did the event occur at the source? |
| `processing_at` | 10:07 | When did the processor actually process it? |
| `ingested_at` | 10:07 | When did the message reach ingestion? |
| `valid_from` / `valid_to` | 10:05 → 11:30 | Over what interval is the reference value business-effective? |
| `reference_recorded_at` | 10:08 | When did the authoritative system record the change? |
| `reference_cdc_seen_at` | 10:09 | When did the processor receive the CDC change? |
| `evaluated_at` | 10:10 | When did the DQ check produce its decision? |
| `decision_published_at` | 10:11 | When did downstream consumers see the decision? |

**Never default `processing_at` to `event_at`** just to dodge late-event handling. Likewise, never substitute `reference_recorded_at` for `valid_from` when a correction is recorded later with an earlier effective date.

### 2.3. Two Non-Equivalent Questions: Historical Truth vs. Known-at-the-Time

**Question A — "What was true by business effective time?"** At event time 10:00, look up the reference version satisfying `valid_from <= 10:00 < valid_to`.

**Question B — "What did the processor know when it decided?"** At `recorded_cutoff=10:07`, use only reference versions **recorded/verified in snapshots as of that cutoff**.

If at 11:00 the registry issues a **retroactive correction** stating `C-42` was actually `BLOCKED` starting at 09:30, Question A flips under newly verified truth while Question B explains why the system emitted PASS at 10:07. Both are needed for audits and downstream remediation. This is the **bitemporal** model: business-valid time and system/recorded time.

### 2.4. Specifying the Rule Before Coding

A customer-status check rule should state:

```yaml
rule_id: CUSTOMER_ALLOWED_AT_ORDER_EVENT_TIME
rule_version: "v3"
subject_key: ["tenant_id", "source_system", "order_id"]
reference_key: ["tenant_id", "customer_id"]
reference_source: "CUSTOMER_REGISTRY"
time_basis: "event_at"
reference_interval: "[valid_from, valid_to)"
allowed_statuses: ["ACTIVE"]
required_reference_readiness: true
on_missing_reference_before_ready: "INSUFFICIENT_DATA"
on_no_valid_reference_after_verified_ready: "FAIL"
on_overlapping_valid_versions: "INSUFFICIENT_DATA_AND_ALERT"
on_reference_retroactive_correction: "RE_EVALUATE_AND_RETRACT"
```

This is an **illustrative policy**, not a mandatory standard. Never use this rule for financial authorization if contracts require checking `authorization_at` or **current** status with real-time blocking; high-risk workflows require dedicated gates and authorization logic.

## 3. Keys, Namespaces, and Reference Grain

### 3.1. Context-Accurate Join Keys

`C-42`'s status in tenant T1 may differ from `C-42` in tenant T2. Base reference key:

```text
(tenant_id, customer_id, valid_from, reference_version)
```

Business lookup key for an event:

```text
tenant_id = event.tenant_id
customer_id = event.customer_id
valid_from <= business_as_of < valid_to
reference_snapshot/cutoff = verified evaluation context
```

For FX rates, keys also require `base_currency + quote_currency + rate_type + market/source + valid_date`. For SKUs, `catalog_id + locale/channel`. Never join on display names or non-scoped IDs reused across namespaces.

### 3.2. Current State, Version History, and CDC Logs Have Different Grains

- `customer_current`: one row per customer namespace for latest-state lookups.
- `customer_history`: multiple **effective intervals** per customer, each carrying one business state.
- `customer_cdc`: multiple change deliveries, potentially containing broker retries or retroactive corrections.

A historical temporal join must never enforce `UNIQUE(customer_id)` and drop older states: **multiple valid historical versions are not duplicates**. Conversely, two versions sharing tenant, customer, overlapping time, and snapshot with conflicting statuses represent **ambiguity** that must be surfaced.

### 3.3. Reference Versioning Strategy

At minimum, a reference change event should include:

```json
{
  "change_event_id": "ref-cdc-000042",
  "reference_source": "CUSTOMER_REGISTRY",
  "tenant_id": "T1",
  "customer_id": "C-42",
  "source_sequence": 42,
  "reference_version": "v12",
  "status": "BLOCKED",
  "valid_from": "2026-12-10T10:05:00+07:00",
  "valid_to": null,
  "recorded_at": "2026-12-10T10:08:00+07:00",
  "schema_version": "customer-status-v3"
}
```

**`source_sequence` is monotonically increasing only within the namespace committed by the producer.** If consumers ingest changes from multiple shards/sources, never treat cross-shard sequences as one global order. `valid_to=null` can mean "effective until further notice" under policy; do not flag it as missing data if permitted by contract.

## 4. JOIN Patterns and Data Quality Consequences

### 4.1. Latest-State Lookup

```text
event arrives -> query latest reference state -> evaluate
```

Pros: simple, fits real-time eligibility checks **at decision time**. Cons: replaying the same event later yields different results; audits cannot reproduce outcomes without saving `reference_version`. **Never use latest-state joins for rules requiring business as-of semantics without explicit justification.**

### 4.2. As-Of / Temporal Join by Business Time

```text
event.business_as_of = 10:00
reference ACTIVE    = [09:00, 10:05)
reference BLOCKED   = [10:05, +infinity)
=> event matches ACTIVE
```

Requires complete, non-conflicting version/interval history. If the source delivers the 10:05 reference change after the event was evaluated, the system requires **retrospective correction/re-evaluation** per policy.

### 4.3. Snapshot-Consistent Lookup

The processor pins an immutable `reference_snapshot_id=S12` for a run/window/checkpoint. Pros: reproducible decisions and stable performance. Cons: updates **newer than the snapshot** are deferred; you must track S12's time coverage, snapshot rotation, and affected previously scored events.

### 4.4. Temporal Table Joins / Stream-Table Joins / Stream-Stream Joins

| Model | Version Selected | Caution |
| --- | --- | --- |
| Latest-state stream→table | Table state at processing time | Unsuitable for historic as-of if references mutate |
| Event-time temporal join | Effective version or engine-retained version by event-time semantics | Requires history, watermarks, and proper ordering; check engine docs |
| Two-stream interval join | Events/reference changes by event-time window & state | Does not automatically equal SCD2 history lookup; must build effective intervals |
| Versioned snapshot lookup | Reference snapshot pinned prior to evaluation | Snapshot must be sealed, complete, and evidenced |

Never assume every engine behaves identically. For instance, a standard `Kafka Streams KTable` typically reflects the **latest update in topology processing order**, not point-in-time historical lookup. `Flink SQL temporal join` behavior depends on versions, connectors, event-time attributes, versioned tables, and watermarks; verify your exact engine API/runtime semantics before implementing. PostgreSQL SQL in this lesson verifies **temporal semantics**, not streaming engine wiring.

## 5. Four DQ Outcomes and "Reference Not Yet Arrived"

### 5.1. Reconciliation Check Outcomes

| Outcome | When? | Example |
| --- | --- | --- |
| `PASS` | Exactly one valid matching reference version, ready reference, allowed status | `O-100` at 10:00 matches `ACTIVE` |
| `FAIL` | Trusted evidence confirms violation after reference scope is verified complete | `O-101` at 10:06 matches `BLOCKED`, transaction disallowed |
| `INSUFFICIENT_DATA` | Lacking reference readiness, version conflicts, source watermarks, or interval semantics | Reference CDC still missing 10:00–10:10 segment |
| `NOT_APPLICABLE` | Rule does not apply to verified event type/scope with evidence | `HEARTBEAT` is not a purchase order |

**`MISSING_RESULT`** is a collection-layer status when a check **should have executed** yet produced no reliable result (job timeout, skipped output). Never confuse it with `INSUFFICIENT_DATA`: `U` is a deliberate rule-engine finding explaining missing evidence.

### 5.2. A Missing Reference Row Is Not Automatically FAIL

A `LEFT JOIN` returning `NULL` can occur because:

1. Customer truly does not exist in a verified complete registry → referential integrity `FAIL`.
2. Registry CDC has not yet reached the needed key-range/snapshot → `INSUFFICIENT_DATA`.
3. Event's `customer_id` is `NULL` despite a mandatory contract → completeness `FAIL`, do not conclude customer absent.
4. Rule does not apply to a verified event type → `NOT_APPLICABLE`.
5. Valid status lives in another shard/tenant and the join key missed it → rule design bug, not customer absence.
6. Reference interval contains a bug/correction gap → check reference completeness/temporal validity, hold `U` until proven complete.

### 5.3. Readiness Must Be Proven Independently

A reference partition requires at least:

- `reference_source + tenant/key-range` matching the evaluation scope.
- Applied **snapshot/CDC checkpoint** and source sequence position.
- `reference_watermark` or equivalent completeness proof.
- Authoritative source attestation that data is sealed for the check horizon.
- `reference_schema_version`, effective validity, and trust permissions.

**`MAX(reference.updated_at)` does not prove every customer/key-range is complete**: one recently updated customer can mask thousands of customers missing CDC updates. Even watermarks are only as trustworthy as **producer/connector guarantees** and late-correction policies; pair them with manifests, expected CDC offsets/key coverage, or reconciliation.

### 5.4. When Multiple Versions Match Simultaneously

If two rows for `C-42` are simultaneously valid at 10:00 with conflicting statuses, picking `ORDER BY updated_at DESC LIMIT 1` hides bugs. Instead:

1. Detect overlapping/inconsistent reference intervals.
2. Flag a reference integrity FAIL on the reference dataset.
3. Classify the event-level lookup as `INSUFFICIENT_DATA` or hold per policy until resolved by the source.
4. Never arbitrarily merge or delete legally binding history.

**A conflicting reference does not automatically mean the transaction event itself is corrupt.** Separate data-plane event truth from lookup-service quality.

## 6. Event Time, Watermarks, and Safe Conclusion Conditions

### 6.1. A Watermark Is Not "The Clock Struck Cutoff"

In event-time streaming, a watermark signals progress beyond which a source/engine **expects** most older-timestamped events have arrived. Exact guarantees depend on connectors, partitions, transport, and late-event policies. Watermarks never guarantee retroactive corrections cannot occur; CDC sources can still emit amendments for older dates.

Track two independent progress signals:

```text
W_order      = watermark of order event stream
W_reference  = watermark/verified-coverage of reference changes

order event_at = 10:00
W_order       = 10:15
W_reference   = 09:55
=> order stream has advanced, yet reference coverage is unverified at 10:00.
```

Concluding a customer is missing based solely on `W_order` creates **false referential FAILs**. Verify reference readiness for the relevant key-range and business time before finalizing.

### 6.2. When Can a Reference Watermark Be Used?

A rule may require:

```text
reference_source = CUSTOMER_REGISTRY
tenant_id = T1
required_business_time = 2026-12-10T10:00+07:00
verified_reference_coverage_until >= required_business_time
reference_key_range_is_complete = true
reference_schema_is_compatible = true
```

This suffices **only under the source's contract**: the reference producer must guarantee all changes effective prior to cutoff were transmitted and verified. If retroactive edits **post-cutoff** remain possible, also implement correction/retraction policies for prior decisions.

### 6.3. Different Categories of Delay

| Delay Type | Example | Response |
| --- | --- | --- |
| **Event lateness** | Order at 10:00 arrives at 10:07 | Lookup as of 10:00; may cross event watermark into late-data path |
| **Reference update lateness** | `BLOCKED` effective 10:05 arrives via CDC at 10:12 | Buffer/hold affected events or emit provisional with correction plan |
| **Retroactive reference correction** | At 11:00 registry amends `BLOCKED` effective 09:30 | Re-evaluate historical events in impact range; retract/upsert |
| **Reprocessing lateness** | Replay an old order the next day | Preserve event-time semantics, pinned version/cutoff, and provenance |
| **Consumer lateness** | Output updated yet data mart missed revision | Monitor applied checkpoints and consumer SLAs separately |

`allowed_lateness=15m` is a **policy threshold**, not a guarantee all references are complete after 15 minutes. Measure lag distributions, source commitments, and breach alerts.

### 6.4. Join Buffers and Pending State

When a 10:00 order arrives while reference coverage is only 09:55, a safe option emits:

```text
evaluation_state    = PENDING_REFERENCE
quality_outcome     = INSUFFICIENT_DATA
reason_code         = REFERENCE_COVERAGE_BEHIND_EVENT_TIME
required_ref_time   = 10:00
reference_watermark = 09:55
retry_after         = reference-ready-trigger
```

Hold the event in a **durable pending store** indexed by key, event ID, event timestamp, source version, and deadline—never purely in RAM that wipes on restart. Once readiness is verified, re-evaluate using the **exact same event payload** and a named **reference snapshot/version**, recording an audited transition.

### 6.5. Not Ready ≠ Data FAIL; Overdue Still Breaches Timeliness SLA

If the wait deadline expires without reference readiness:

- Business accuracy/referential integrity remains `INSUFFICIENT_DATA`.
- **Reference delivery timeliness** may transition to `FAIL` once overdue with cutoff evidence.
- Risk-gated publishing may **HOLD/BLOCK** output.
- Escalate to the reference owner; never fabricate defaults like `ACTIVE` or `NOT_APPLICABLE`.

Never collapse "wait timeout expired" into "reference key does not exist"; they are distinct events.

### 6.6. Decision Finalization Rules

Decisions may emit as **provisional** while references lag or correction horizons remain open. When downstream supports updates:

```text
PROVISIONAL -> FINAL_AS_OF_CUTOFF -> REVISED_BY_CORRECTION
```

If downstream cannot retract or amend, wait for reference finality or require manual sign-off. Never send a "certified valid" conclusion to a sink triggering **irreversible real-world side effects** while retroactive reference changes remain uncompensated.

## 7. Reference CDC: Out-of-Order, Duplicates, Gaps, and Conflicts

### 7.1. Order Changes by Source Sequence, Not Network Arrival

A CDC stream may carry:

```text
ref event E12: customer C-42, seq=12, valid_from=10:05 BLOCKED
ref event E11: customer C-42, seq=11, valid_from=09:00 ACTIVE
```

Brokers can deliver E12 before E11 across partition shifts, replays, or crash recovery. Never assume "arrived later" means newer version. Use producer-committed **source sequence / transaction position** within the right namespace, handling snapshot bootstraps, gaps, and duplicates.

### 7.2. `source_sequence` and `valid_from` Need Not Agree in Order

A fresh correction at `source_sequence=20` can amend data **effective days earlier**. Conversely, changes committed at sequences 20 and 21 need not have increasing `valid_from`. Therefore:

- **`source_sequence`** orders **authoritative CDC history application**.
- **`valid_from/valid_to`** defines **business state over effective time**.
- **`recorded_at/recorded_cutoff`** explains **what was known at a given point**.

Never sort reference history solely by `valid_from` and pretend that represents event delivery order.

### 7.3. Deduplicating CDC Without Losing Legitimate Changes

A reference consumer should track:

- `change_event_id` or `(source_partition,source_offset)` for inbox idempotency.
- Full tenant/namespace `reference_key`.
- `source_sequence`, `schema_version`, and canonical payload hash.
- Snapshot bootstrap provenance and last-applied offset.
- `PENDING_GAP` tracking when sequences jump ahead.

| Case | Handling |
| --- | --- |
| Same `change_event_id`, identical payload | Idempotent duplicate; do not apply twice |
| Same `change_event_id`, differing payload | Conflict; quarantine/alert; never pick later arrival |
| Seq below verified checkpoint | Stale delivery; do not regress state, preserve audit |
| Seq = expected next | Apply update, persist inbox/checkpoint atomically |
| Seq > expected next | Gap; replay from log/snapshot without skipping missed range |
| Valid seq yet overlapping conflicting intervals | Reference DQ FAIL/ambiguity; never choose arbitrarily for events |

`source_sequence` may increment per **partition** rather than per customer. In that case, checkpointing and gap detection must track `source_partition + offset`, rather than assuming dense 1, 2, 3 sequences per customer unless promised by the producer.

### 7.4. Snapshot Bootstrap Paired With CDC Checkpoint

When reference state is lost:

1. Capture history/reference snapshot at a **consistent CDC position S**.
2. Load snapshot into versioned staging; validate key counts and validity intervals.
3. Begin applying CDC strictly **after S** (or from S with contract-safe idempotency).
4. Reconcile reference manifests, key ranges, and source positions.
5. Switch the active reference snapshot via CAS/epoch or atomic namespace swap.
6. Re-evaluate pending events and decisions affected by corrections.

Taking a snapshot at offset 1000 yet starting CDC replay at 1100 risks **dropping changes 1001–1099**. Replaying before S without idempotency risks applying updates twice. Consumer `ingested_at` is no reliable substitute for a CDC position.

### 7.5. Deletes/Tombstones and Reference Gaps

A reference `DELETE` can signify:

- Customer actually removed so future lookups lack valid references.
- Soft deletion where historical intervals must remain to validate older orders.
- Log compaction tombstones, which do not mean "customer never existed."
- Privacy erasure requests requiring retention/projection policies.

Do not delete `customer_history` needed for as-of joins merely because `customer_current` received a tombstone; align with retention contracts, ACLs, and laws. Where personal data cannot be kept, use compliant surrogate/proof tokens instead of illegally restoring erased records.

## 8. Retroactive Updates: Which Events Must Be Re-Evaluated?

### 8.1. Reference Corrections Can Flip Published Conclusions

Suppose at 10:07, snapshot `R10` states:

```text
C-42 ACTIVE effective [09:00, 10:05)
C-42 BLOCKED effective [10:05, +infinity)
O-100 event_at=10:00 -> PASS (as-of R10)
```

At 11:00, the owner discovers a prior mistake: `BLOCKED` was actually **effective from 09:30**. New snapshot `R11` revises history:

```text
C-42 ACTIVE effective [09:00, 09:30)
C-42 BLOCKED effective [09:30, +infinity)
O-100 event_at=10:00 -> FAIL (as-of R11)
```

This is no reason to **delete** the old PASS: PASS under R10 explains the 10:07 decision, while FAIL under R11 records the newly verified verdict. Store both with `rule_version`, `reference_snapshot_id`, `decision_version`, and `reason_code`.

### 8.2. Computing the Impact Interval From the Delta

To identify events needing re-evaluation, determine the **effective-time interval where lookups can differ** between snapshots. Here:

```text
Reference key: (T1, C-42)
Old status boundary: 10:05
New status boundary: 09:30
Impact interval: [09:30, 10:05)
```

Re-evaluate events matching `tenant_id=T1`, `customer_id=C-42`, `event_at ∈ [09:30,10:05)`. When multiple boundaries shift, the impact interval is the union of affected intervals—never assume "just events from the last 15 minutes."

A correction can also alter the **status across an entire interval** without moving endpoints (e.g., flipping `[09:00,10:05)`); the impact interval is then **that full interval**, not merely boundary shifts.

### 8.3. Re-Evaluation Workflow

1. Record the reference correction with `old_snapshot`, `new_snapshot`, `valid_time_affected_range`.
2. Query the `event index` by reference key and business time for affected event IDs.
3. Re-run rules over the **exact immutable event payloads** under current or newly approved policy.
4. Produce new `decision_version`s; compare before/after (`PASS→FAIL`, `FAIL→PASS`, unchanged, or `U`).
5. Emit **revisions/upserts/retractions** to supporting consumers; update aggregates idempotently.
6. Reconcile required consumers by checkpoint/version and address irreversible business side effects.
7. Monitor backlog, re-evaluation coverage, SLAs, and remaining `U`/`FAIL` cases.

**Data retraction alone cannot undo real-world transactions**: shipped orders, settled payments, or sent notifications require owner-led business remediation/compensation. Data quality verdicts and real-world side effects live in separate layers.

### 8.4. Upsert, Retract, and Append-Only Audits

An output revision payload:

```json
{
  "event_id": "O-100",
  "dq_rule_id": "CUSTOMER_ALLOWED_AT_ORDER_EVENT_TIME",
  "decision_version": 2,
  "previous_decision_version": 1,
  "quality_outcome": "FAIL",
  "reference_snapshot_id": "R11",
  "evaluated_as_of": "2026-12-10T10:00:00+07:00",
  "revision_reason": "RETROACTIVE_REFERENCE_CORRECTION"
}
```

A **current decision projection** upserts on `(tenant, source, event_id, rule_id)` with monotonically rising `decision_version`; an append-only **decision history** keeps both v1 and v2. Emitted events carry `decision_event_id` for consumer dedup. Never count v1 and v2 as **two distinct orders**.

### 8.5. When Stream State Retention Has Expired

A 90-day retroactive reference correction can outlast a 7-day stream state TTL. Never silently skip the correction and leave stale quality verdicts intact. Instead:

- Retrieve historical events from authorized immutable archives.
- Execute a **backfill/reconciliation plan** scoped by keys, time, and versioned references.
- Rebuild dependent outputs (daily, rolling, monthly, features).
- Reconcile counts and consumer checkpoints, closing audits.
- Where historical records were lawfully purged, record **unverifiable scope/risk** per policy rather than fabricating PASS.

## 9. Designing a Recoverable Dynamic Reference Pipeline

### 9.1. Recommended Architecture

```mermaid
flowchart TD
    A["Orders/event stream"] --> E["Event validator + stable identity"]
    B["Reference authoritative source"] --> C["Snapshot + CDC + version validation"]
    C --> D["Versioned temporal reference state"]
    D --> F["Event-time as-of lookup"]
    E --> F
    B --> G["Reference completeness manifest / coverage"]
    G --> H{"Reference ready for event as-of?"}
    F --> H
    H -->|No/ambiguous| I["U + durable pending store + owner/recheck"]
    H -->|Yes| J["DQ PASS/FAIL/N/A with evidence"]
    I --> K["Retry when ref snapshot/cutoff advances"]
    K --> F
    J --> L["Versioned decision ledger + outbox"]
    L --> M["Idempotent consumer projections"]
    C --> N["Retroactive reference change detector"]
    N --> O["Impact range + event index + re-evaluate"]
    O --> F
    M --> P["Consumer/version reconciliation + SLA"]
```

Every arrow represents a **data assertion** requiring verification: receiving a reference message does not prove state committed; writing a decision does not prove consumers applied it; consumer ACKs do not prove aggregates match.

### 9.2. Minimum Pending State

```yaml
evaluation_key:
  tenant_id: "T1"
  source_system: "SALES_A"
  event_id: "O-100"
  rule_id: "CUSTOMER_ALLOWED_AT_ORDER_EVENT_TIME"
event_at: "2026-12-10T10:00:00+07:00"
event_payload_ref: "immutable-orders-event-100-v1"
required_reference_key: "T1:C-42"
required_reference_as_of: "2026-12-10T10:00:00+07:00"
reference_snapshot_attempted: "R10"
reference_coverage_until: "2026-12-10T09:55:00+07:00"
quality_outcome: "INSUFFICIENT_DATA"
reason_code: "REFERENCE_COVERAGE_BEHIND_EVENT_TIME"
retry_trigger: "REFERENCE_COVERAGE_ADVANCED"
business_deadline: "2026-12-10T10:15:00+07:00"
attempt_count: 1
```

Retain the **stable event key** and reference scope so retries never spawn duplicate logical orders. Avoid cloning sensitive payloads into pending stores when immutable `event_payload_ref` pointers exist under proper ACLs and retention.

### 9.3. Three Output Forms With Distinct Semantics

| Output | Example | Required Rule |
| --- | --- | --- |
| **Provisional status** | `U` because reference unsealed | Never display as PASS; clear hold/release criteria |
| **Current verified decision** | Approved PASS/FAIL under R11 | Versioned upsert with idempotency |
| **Append-only decision history** | R10 PASS → R11 FAIL | Never delete history; log lineage/actor/snapshot |

Never `INSERT` every evaluation attempt into "current results" and compute `COUNT(*)`: retries and corrections will multi-count orders. Error rates require selecting **one authoritative decision version per `event+rule`** in scope.

### 9.4. Reference Retention and Mutation Rights

If a reference API exposes only `current state` with no history and no snapshot pinning, **you cannot reproduce historical as-of joins solely via that live API**. Options:

- Request CDC history and effective dates from the owner.
- Capture frequent immutable snapshots with documented coverage limitations.
- Scope the rule explicitly to latest-at-processing-time, **never pretending it is as-of**.
- Return `U` when as-of is required without historical evidence rather than guessing past values from current state.

Balance snapshot retention across audits, backfill horizons, and privacy laws; never keep PII indefinitely just to ease replays.

## 10. PostgreSQL: Versioned Events and Reference History Models

SQL examples use **PostgreSQL** schema `dq_stream`, assuming each `ORDER_CREATED` checks customer status at `event_at` against a **sealed reference snapshot**, while non-order events can be `N/A`. This schema stands alone without requiring a specific streaming runtime. Tokens `:snapshot_id`, `:tenant_id`, `:rule_version` are **bind parameters** supplied by an application; replace them before running directly in `psql`.

### 10.1. Source Events With Stable Identity

```sql
CREATE SCHEMA IF NOT EXISTS dq_stream;

CREATE TABLE dq_stream.order_events (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    event_version bigint NOT NULL CHECK (event_version >= 1),
    event_type text,
    customer_id text,
    event_at timestamptz NOT NULL,
    ingested_at timestamptz NOT NULL,
    payload_hash text NOT NULL,
    source_sequence bigint,
    PRIMARY KEY (
        tenant_id, source_system, event_id, event_version
    )
);
```

One logical event may span multiple `event_version`s if the producer **explicitly versions payload corrections**. Broker retries with the **same `event_version`** must never create a new logical event. `payload_hash` depends on deterministic canonicalization and schema versions; store algorithm/schema versions in production.

### 10.2. Sealed Reference Snapshot Evidence

```sql
CREATE TABLE dq_stream.reference_snapshots (
    snapshot_id text NOT NULL,
    reference_source text NOT NULL,
    tenant_id text NOT NULL,
    source_checkpoint text NOT NULL,
    complete_through timestamptz,
    full_keyspace_verified boolean NOT NULL DEFAULT false,
    history_intervals_verified boolean NOT NULL DEFAULT false,
    snapshot_sealed boolean NOT NULL DEFAULT false,
    schema_version text NOT NULL,
    recorded_cutoff timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (snapshot_id, tenant_id)
);
```

Here `full_keyspace_verified` signifies **all customer keys in the tenant** are covered by the registry; large datasets partition readiness by **source/shard/key-range** rather than setting booleans from `MAX(updated_at)`. `complete_through` reflects **verified effective coverage**, not wall-clock time; later retroactive edits generate a **new snapshot**.

### 10.3. SCD2 Intervals Inside an Immutable Snapshot

```sql
CREATE TABLE dq_stream.customer_status_history (
    snapshot_id text NOT NULL,
    tenant_id text NOT NULL,
    customer_id text NOT NULL,
    reference_row_version text NOT NULL,
    customer_status text NOT NULL CHECK (
        customer_status IN (
            'ACTIVE','BLOCKED','SUSPENDED','CLOSED'
        )
    ),
    valid_from timestamptz NOT NULL,
    valid_to timestamptz,
    reference_recorded_at timestamptz NOT NULL,
    evidence_ref text NOT NULL,
    PRIMARY KEY (
        snapshot_id, tenant_id, customer_id,
        reference_row_version
    ),
    FOREIGN KEY (snapshot_id, tenant_id)
        REFERENCES dq_stream.reference_snapshots(
            snapshot_id, tenant_id
        ),
    CHECK (
        valid_to IS NULL OR valid_to > valid_from
    )
);

CREATE INDEX ref_customer_interval_lookup
ON dq_stream.customer_status_history (
    snapshot_id, tenant_id, customer_id, valid_from
);
```

Each snapshot stores **effective history known/approved as of its recorded cutoff**; old snapshots are never mutated in place upon retroactive fixes. Authoritative sources may supply full bitemporal `system_from/system_to` tables, yet packaging immutable snapshots also supports point-in-time "known-at" lookups by `snapshot_id`.

### 10.4. Creating Practice Data

```sql
INSERT INTO dq_stream.reference_snapshots (
    snapshot_id, reference_source, tenant_id,
    source_checkpoint, complete_through,
    full_keyspace_verified, history_intervals_verified,
    snapshot_sealed, schema_version, recorded_cutoff
) VALUES
(
    'R10','CUSTOMER_REGISTRY','T1','ref-offset-1000',
    '2026-12-10 10:15:00+07',
    true,true,true,'customer-v3',
    '2026-12-10 10:30:00+07'
),
(
    'R11','CUSTOMER_REGISTRY','T1','ref-offset-1100',
    '2026-12-10 11:15:00+07',
    true,true,true,'customer-v3',
    '2026-12-10 11:30:00+07'
);

INSERT INTO dq_stream.customer_status_history (
    snapshot_id, tenant_id, customer_id,
    reference_row_version, customer_status,
    valid_from, valid_to,
    reference_recorded_at, evidence_ref
) VALUES
(
    'R10','T1','C-42','r10-v1','ACTIVE',
    '2026-12-10 09:00:00+07',
    '2026-12-10 10:05:00+07',
    '2026-12-10 09:00:00+07','registry-proof-r10-a'
),
(
    'R10','T1','C-42','r10-v2','BLOCKED',
    '2026-12-10 10:05:00+07',
    NULL,
    '2026-12-10 10:08:00+07','registry-proof-r10-b'
),
(
    'R11','T1','C-42','r11-v1','ACTIVE',
    '2026-12-10 09:00:00+07',
    '2026-12-10 09:30:00+07',
    '2026-12-10 11:00:00+07','correction-proof-r11-a'
),
(
    'R11','T1','C-42','r11-v2','BLOCKED',
    '2026-12-10 09:30:00+07',
    NULL,
    '2026-12-10 11:00:00+07','correction-proof-r11-b'
);

INSERT INTO dq_stream.order_events (
    tenant_id, source_system, event_id, event_version,
    event_type, customer_id, event_at, ingested_at,
    payload_hash, source_sequence
) VALUES
(
    'T1','SALES_A','O-100',1,'ORDER_CREATED','C-42',
    '2026-12-10 10:00:00+07',
    '2026-12-10 10:07:00+07','order-hash-100',100
),
(
    'T1','SALES_A','O-101',1,'ORDER_CREATED','C-42',
    '2026-12-10 10:06:00+07',
    '2026-12-10 10:09:00+07','order-hash-101',101
);
```

**Illustrative timeline:** `R10` sealed at 10:30; `R11` reflects the 11:00 correction and sealed at 11:30. Comparing "R10 vs. R11" simulates evaluation against two historical snapshots—**not** claiming the processor ran against R10 at 10:07 before R10 existed. At 10:07, evaluation must use whatever snapshot or known-at cutoff actually existed then. Avoid mistaking teaching fixtures for false claims about runtime availability order.

### 10.5. Detecting Overlapping Reference Intervals

```sql
SELECT
    a.snapshot_id,
    a.tenant_id,
    a.customer_id,
    a.reference_row_version AS left_version,
    b.reference_row_version AS right_version,
    a.valid_from AS left_from,
    b.valid_from AS right_from
FROM dq_stream.customer_status_history AS a
JOIN dq_stream.customer_status_history AS b
  ON b.snapshot_id = a.snapshot_id
 AND b.tenant_id = a.tenant_id
 AND b.customer_id = a.customer_id
 AND b.reference_row_version > a.reference_row_version
 AND a.valid_from < COALESCE(
     b.valid_to, 'infinity'::timestamptz
 )
 AND b.valid_from < COALESCE(
     a.valid_to, 'infinity'::timestamptz
 )
WHERE a.snapshot_id = :snapshot_id;
```

This self-joins version pairs within the **same snapshot** and customer. Any returned row flags a **reference integrity candidate**; if a domain allows concurrent statuses across **different roles**, include `status_type` in the grain rather than flagging every overlap as an error.

### 10.6. SQL Constraints Help Yet Do Not Prove Completeness

`PRIMARY KEY` blocks duplicate row versions; `CHECK(valid_to>valid_from)` prevents inverted intervals; **neither alone blocks overlapping ranges across rows**. PostgreSQL `EXCLUDE USING gist` with `btree_gist` range types can enforce non-overlap when schema design permits, alongside the validator above. Even with zero overlaps, **gaps** or **entirely missing customers** can persist—manifest/closed-world coverage must still be checked independently.

## 11. PostgreSQL: Temporal As-Of Join With Readiness Checks

### 11.1. Preserving Events Without Matching References

The query below produces one outcome per order event and **counts matching reference versions** rather than arbitrarily taking `LIMIT 1`. Pass `R10` or `R11` via `:snapshot_id`.

```sql
WITH orders AS (
    SELECT *
    FROM dq_stream.order_events
    WHERE tenant_id = :tenant_id
      AND event_type = 'ORDER_CREATED'
),
as_of_lookup AS (
    SELECT
        o.tenant_id,
        o.source_system,
        o.event_id,
        o.event_version,
        o.customer_id,
        o.event_at,
        s.snapshot_id,
        s.complete_through,
        s.source_checkpoint,
        s.full_keyspace_verified,
        s.history_intervals_verified,
        s.snapshot_sealed,
        matches.reference_matches,
        matches.active_matches,
        matches.blocked_matches,
        matches.reference_versions,
        CASE
            WHEN o.customer_id IS NULL
                THEN 'INSUFFICIENT_DATA'
            WHEN s.snapshot_id IS NULL
              OR s.snapshot_sealed IS DISTINCT FROM TRUE
              OR s.full_keyspace_verified IS DISTINCT FROM TRUE
              OR s.history_intervals_verified IS DISTINCT FROM TRUE
              OR s.complete_through IS NULL
              OR s.complete_through < o.event_at
                THEN 'INSUFFICIENT_DATA'
            WHEN matches.reference_matches > 1
                THEN 'INSUFFICIENT_DATA'
            WHEN matches.reference_matches = 0
                THEN 'FAIL'
            WHEN matches.active_matches = 1
                THEN 'PASS'
            ELSE 'FAIL'
        END AS quality_outcome,
        CASE
            WHEN o.customer_id IS NULL
                THEN 'CUSTOMER_ID_REQUIRED_FIELD_MISSING'
            WHEN s.snapshot_id IS NULL
              OR s.snapshot_sealed IS DISTINCT FROM TRUE
              OR s.full_keyspace_verified IS DISTINCT FROM TRUE
              OR s.history_intervals_verified IS DISTINCT FROM TRUE
              OR s.complete_through IS NULL
              OR s.complete_through < o.event_at
                THEN 'REFERENCE_NOT_READY'
            WHEN matches.reference_matches > 1
                THEN 'REFERENCE_INTERVAL_AMBIGUOUS'
            WHEN matches.reference_matches = 0
                THEN 'REFERENCE_KEY_ABSENT_AT_EVENT_TIME'
            WHEN matches.active_matches = 1
                THEN 'ACTIVE_AT_EVENT_TIME'
            ELSE 'NOT_ACTIVE_AT_EVENT_TIME'
        END AS reason_code
    FROM orders AS o
    LEFT JOIN dq_stream.reference_snapshots AS s
      ON s.snapshot_id = :snapshot_id
     AND s.tenant_id = o.tenant_id
    LEFT JOIN LATERAL (
        SELECT
            COUNT(*)::bigint AS reference_matches,
            COUNT(*) FILTER (
                WHERE h.customer_status = 'ACTIVE'
            )::bigint AS active_matches,
            COUNT(*) FILTER (
                WHERE h.customer_status <> 'ACTIVE'
            )::bigint AS blocked_matches,
            STRING_AGG(
                h.reference_row_version, ',' ORDER BY h.valid_from
            ) AS reference_versions
        FROM dq_stream.customer_status_history AS h
        WHERE h.snapshot_id = s.snapshot_id
          AND h.tenant_id = o.tenant_id
          AND h.customer_id = o.customer_id
          AND h.valid_from <= o.event_at
          AND (
              h.valid_to IS NULL OR o.event_at < h.valid_to
          )
    ) AS matches ON TRUE
)
SELECT
    event_id,
    event_at,
    snapshot_id,
    source_checkpoint,
    reference_versions,
    reference_matches,
    quality_outcome,
    reason_code
FROM as_of_lookup
ORDER BY event_at, event_id;
```

### 11.2. Expected Results Under Both Snapshots

With `:tenant_id='T1'`:

| Event | `event_at` | Status under `R10` | Outcome under `R10` | Status under `R11` | Outcome under `R11` |
| --- | --- | --- | --- | --- | --- |
| `O-100` | 10:00 | `ACTIVE` | **PASS** | `BLOCKED` | **FAIL** |
| `O-101` | 10:06 | `BLOCKED` | **FAIL** | `BLOCKED` | **FAIL** |

This is the exact behavior of **versioned reference snapshot selection** at `event_at`. An event's verdict can change after a reference correction without altering the event payload. Never call that change "random stream inconsistency"; it is a **historical reference revision** requiring propagation downstream.

### 11.3. Why Missing `customer_id` Yields `U` on the Lookup Rule

An `ORDER_CREATED` event with `customer_id=NULL` violates **field completeness** when required by contract. Yet `CUSTOMER_ALLOWED_AT_ORDER_EVENT_TIME` **has no key to look up**, so it records `U` with a specific reason. Run both rules together:

```text
REQUIRED_CUSTOMER_ID: FAIL
CUSTOMER_ALLOWED_AT_ORDER_EVENT_TIME:
  INSUFFICIENT_DATA (cannot resolve lookup key)
```

Other implementations may fail a combined rule when keys are missing, provided semantics are explicit and "customer absent" is never confused with "no lookup key provided."

### 11.4. Key Absent When Source Snapshot Is Verified Sealed

If a snapshot is `sealed=true`, `full_keyspace_verified=true`, and `complete_through>=event_at` yet `reference_matches=0`, **referential existence** can emit an evidenced FAIL. While source updates are still arriving or snapshot coverage is unverified, **never** emit FAIL solely from a `LEFT JOIN NULL`.

### 11.5. Policy When a Snapshot Contains an Interval Gap

A customer exists yet lacks a version covering `[09:30,10:05)`. If policy requires unbroken lifecycle coverage, the gap triggers a **reference completeness/integrity FAIL**. For an event landing in the gap, event-level rules can return `U` (unverifiable truth) or FAIL referential coverage if closed-world policy equates gaps to "not active." Notice this sample query treats **no valid version after verified readiness as FAIL**, though **not every domain follows closed-world semantics**.

### 11.6. Key-Set Reconciliation Against Authoritative Reference Manifests

Where an expected customer-key manifest exists, verify snapshot completeness prior to running lookups:

```sql
-- Example: expected_ref_keys is an independent manifest with
-- (snapshot_id, tenant_id, customer_id).
SELECT
    m.snapshot_id,
    m.tenant_id,
    m.customer_id
FROM expected_ref_keys AS m
WHERE m.snapshot_id = :snapshot_id
  AND NOT EXISTS (
      SELECT 1
      FROM dq_stream.customer_status_history AS h
      WHERE h.snapshot_id = m.snapshot_id
        AND h.tenant_id = m.tenant_id
        AND h.customer_id = m.customer_id
  );
```

`expected_ref_keys` is an **illustrative table name for an independent manifest**, omitted from Section 10's DDL. Lacking an ID manifest, use an equivalent verified checkpoint/coverage source; **never derive expected keys from `customer_status_history` itself**, which makes missing references invisible.

## 12. PostgreSQL: Versioned Decisions and Handling Corrections

### 12.1. Decision Ledger and Current Projection

```sql
CREATE TABLE dq_stream.evaluation_ledger (
    evaluation_id uuid PRIMARY KEY,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    event_version bigint NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    decision_version bigint NOT NULL CHECK (decision_version >= 1),
    reference_snapshot_id text,
    quality_outcome text NOT NULL CHECK (
        quality_outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA','NOT_APPLICABLE'
        )
    ),
    reason_code text NOT NULL,
    evidence_ref text,
    evaluated_at timestamptz NOT NULL,
    supersedes_evaluation_id uuid,
    UNIQUE (
        tenant_id, source_system, event_id, event_version,
        rule_id, decision_version
    ),
    FOREIGN KEY (
        tenant_id, source_system, event_id, event_version
    ) REFERENCES dq_stream.order_events (
        tenant_id, source_system, event_id, event_version
    )
);

CREATE TABLE dq_stream.evaluation_current (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    event_version bigint NOT NULL,
    rule_id text NOT NULL,
    decision_version bigint NOT NULL,
    evaluation_id uuid NOT NULL
        REFERENCES dq_stream.evaluation_ledger(evaluation_id),
    quality_outcome text NOT NULL,
    reference_snapshot_id text,
    updated_at timestamptz NOT NULL,
    PRIMARY KEY (
        tenant_id, source_system, event_id, event_version, rule_id
    )
);
```

**Append-only ledger** enforcement requires operational controls and permissions beyond bare DDL. `evaluation_current` materializes the **latest authoritative decision** and must prevent older messages from regressing it. Persist full evidence (`reference_snapshot_id`, `reference_row_version`, reference checkpoint, payload hash, rule version, source readiness) in audit metadata rather than squeezing everything into `reason_code`.

### 12.2. Revision Outbox and Atomic Transaction

```sql
CREATE TABLE dq_stream.evaluation_outbox (
    decision_event_id uuid PRIMARY KEY,
    evaluation_id uuid NOT NULL UNIQUE
        REFERENCES dq_stream.evaluation_ledger(evaluation_id),
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    rule_id text NOT NULL,
    decision_version bigint NOT NULL,
    event_type text NOT NULL CHECK (
        event_type IN ('DQ_DECISION_PUBLISHED')
    ),
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    dispatched_at timestamptz
);
```

To publish a new decision version, a transaction should:

1. Verify approved source event versions and reference snapshots/evidence.
2. Lock the current decision key or apply CAS on `decision_version`.
3. If the same `evaluation_id` is already committed, return idempotent success.
4. If a higher decision version already exists, reject overwrite/regression.
5. `INSERT` the new ledger version, `UPDATE` current projection, and `INSERT` outbox **within one transaction**.
6. `COMMIT` only after verifying affected row counts and constraints; roll back on conflicts.

### 12.3. CAS Current Decision Update Pattern

Assuming the caller fetched `expected_current_decision_version` under transaction lock after `INSERT`ing into `evaluation_ledger`:

```sql
UPDATE dq_stream.evaluation_current
SET decision_version = :new_decision_version,
    evaluation_id = :new_evaluation_id,
    quality_outcome = :new_quality_outcome,
    reference_snapshot_id = :new_reference_snapshot_id,
    updated_at = :evaluated_at
WHERE tenant_id = :tenant_id
  AND source_system = :source_system
  AND event_id = :event_id
  AND event_version = :event_version
  AND rule_id = :rule_id
  AND decision_version = :expected_current_decision_version
  AND :new_decision_version
      = :expected_current_decision_version + 1
RETURNING decision_version;
```

Initial decisions require an `INSERT` path with unique-conflict handling; this SQL handles **updating existing decisions** only. **If 0 rows return, `ROLLBACK`** and inspect the conflict rather than inserting into the outbox anyway. Execute all steps **inside one transaction** ensuring parity across ledger, pointer, and outbox.

### 12.4. Re-Evaluating Events Affected by Reference Corrections

For the `R10→R11` shift on `C-42`, affected interval `[09:30,10:05)`:

```sql
SELECT
    tenant_id, source_system, event_id, event_version,
    event_at, customer_id
FROM dq_stream.order_events
WHERE tenant_id = 'T1'
  AND customer_id = 'C-42'
  AND event_type = 'ORDER_CREATED'
  AND event_at >= '2026-12-10 09:30:00+07'::timestamptz
  AND event_at <  '2026-12-10 10:05:00+07'::timestamptz
ORDER BY event_at, event_id;
```

This returns `O-100` and excludes `O-101`. Production needs an **impact detector** driven dynamically by interval diffs before/after (never hardcoding one range), plus re-checks when rule/policy versions change.

### 12.5. Do Not Query Only Events Arriving Near CDC Receipt Time

A correction recorded at 11:00 can alter references for 09:30 events; filtering `ingested_at >= 11:00` misses all historical orders. Use **reference key + affected valid-time interval + event-time index** to plan replays.

If an event was already scored before R11 arrived, emit a **decision revision** for it. Never merely update lookup tables assuming historical aggregates and consumers will magically recompute.

### 12.6. Never Double-Count Decision History

To count current FAILs per rule:

```sql
SELECT
    rule_id,
    COUNT(*) AS current_decisions,
    COUNT(*) FILTER (
        WHERE quality_outcome = 'FAIL'
    ) AS current_fail_count,
    COUNT(*) FILTER (
        WHERE quality_outcome = 'INSUFFICIENT_DATA'
    ) AS current_unknown_count
FROM dq_stream.evaluation_current
GROUP BY rule_id;
```

This counts **existing current decision rows**, not rates over expected events. If sources went silent or rules never ran, missing keys never enter `evaluation_current` and vanish from denominators. Publishing **stream-wide quality coverage** requires checking independent **expected event/rule instances**, shown next.

## 13. PostgreSQL: Coverage and Missing Check Results

### 13.1. Never Derive Denominators Solely From Emitted Results

Suppose a pipeline receives 100 events yet the rule engine produces only 80 decisions. Calculating `FAIL/80` ignores 20 unchecked events. Worse, if `SALES_B` stops emitting completely, the events table has zero rows to flag the missing 20 expected decisions.

Separate two expectation layers:

1. **Expected source windows/partitions and event IDs:** from producer manifests, source ledgers, or trusted schedules.
2. **Expected rule instances:** derived from event IDs paired with versioned rule catalogs, reconciled against actual generated decisions.

**Total source absence** cannot be detected by `LEFT JOIN order_events → evaluation_current`, because absent events lack left-side rows altogether.

### 13.2. Manifest of Expected Events and Required Evaluations

```sql
CREATE TABLE dq_stream.expected_events (
    manifest_version text NOT NULL,
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    event_version bigint NOT NULL,
    expected_by timestamptz NOT NULL,
    manifest_sealed boolean NOT NULL,
    PRIMARY KEY (
        manifest_version, tenant_id, source_system,
        event_id, event_version
    )
);

CREATE TABLE dq_stream.expected_evaluations (
    manifest_version text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    event_version bigint NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    reference_snapshot_id text NOT NULL,
    mandatory boolean NOT NULL DEFAULT TRUE,
    PRIMARY KEY (
        manifest_version, tenant_id, source_system,
        event_id, event_version, rule_id
    ),
    FOREIGN KEY (
        manifest_version, tenant_id, source_system,
        event_id, event_version
    ) REFERENCES dq_stream.expected_events (
        manifest_version, tenant_id, source_system,
        event_id, event_version
    )
);
```

This illustrates a **per-ID manifest model**. High-volume multi-million-event pipelines can use shard counts, sequence ranges, source offsets, and snapshot manifests instead of row-level IDs, provided **missing keys/segments remain provable**. `expected_evaluations.reference_snapshot_id` pins the evaluation snapshot; re-evaluating under R11 creates a **new manifest/verification run version** rather than mutating R10 results inside the old run.

### 13.3. Query Classifying Event and Rule Gaps

```sql
SELECT
    e.manifest_version,
    e.tenant_id,
    e.source_system,
    e.event_id,
    e.event_version,
    e.rule_id,
    e.reference_snapshot_id AS expected_reference_snapshot,
    o.event_at AS observed_event_at,
    c.reference_snapshot_id AS decided_reference_snapshot,
    c.quality_outcome,
    CASE
        WHEN source_manifest.manifest_sealed IS DISTINCT FROM TRUE
            THEN 'SOURCE_MANIFEST_NOT_READY'
        WHEN o.event_id IS NULL
            THEN 'SOURCE_EVENT_MISSING'
        WHEN c.event_id IS NULL
            THEN 'MISSING_RESULT'
        WHEN c.reference_snapshot_id IS DISTINCT
                FROM e.reference_snapshot_id
            THEN 'WRONG_REFERENCE_SNAPSHOT'
        WHEN c.quality_outcome = 'INSUFFICIENT_DATA'
            THEN 'INSUFFICIENT_DATA'
        ELSE c.quality_outcome
    END AS effective_state
FROM dq_stream.expected_evaluations AS e
JOIN dq_stream.expected_events AS source_manifest
  ON source_manifest.manifest_version = e.manifest_version
 AND source_manifest.tenant_id = e.tenant_id
 AND source_manifest.source_system = e.source_system
 AND source_manifest.event_id = e.event_id
 AND source_manifest.event_version = e.event_version
LEFT JOIN dq_stream.order_events AS o
  ON o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.event_id = e.event_id
 AND o.event_version = e.event_version
LEFT JOIN dq_stream.evaluation_current AS c
  ON c.tenant_id = e.tenant_id
 AND c.source_system = e.source_system
 AND c.event_id = e.event_id
 AND c.event_version = e.event_version
 AND c.rule_id = e.rule_id
WHERE e.manifest_version = :manifest_version
ORDER BY e.tenant_id, e.source_system, e.event_id, e.rule_id;
```

### 13.4. Handling Each State

| `effective_state` | Meaning | Remediation |
| --- | --- | --- |
| `SOURCE_MANIFEST_NOT_READY` | Expected set not yet sealed | Wait for owner/watermark; withhold completeness claims |
| `SOURCE_EVENT_MISSING` | Expected event absent from received set | Reconcile source/CDC; past deadline can FAIL completeness |
| `MISSING_RESULT` | Event arrived yet rule emitted no decision | Check scheduler/worker/outbox; rerun rule |
| `WRONG_REFERENCE_SNAPSHOT` | Decision used a different snapshot | Re-evaluate under expected snapshot/run; ignore stale PASS |
| `INSUFFICIENT_DATA` | Rule ran yet lacked reference/truth | Recheck upon readiness per owner and SLA |
| `PASS` / `FAIL` | Current decision matches expected snapshot | Verify evidence and policy applicability |
| `NOT_APPLICABLE` | Declared exempt from rule | Accept only with scoped applicability proof |

Notice this demo query checks only outcome+snapshot in `evaluation_current`; production must also verify timestamps, reasons, and applicability proofs in `evaluation_ledger`. Never treat an unevidenced `N/A` row as "complete" merely because a row exists.

### 13.5. Verifying Expected Rule Catalogs Are Non-Empty

```sql
SELECT
    e.manifest_version,
    e.tenant_id,
    e.source_system,
    e.event_id,
    e.event_version
FROM dq_stream.expected_events AS e
WHERE e.manifest_version = :manifest_version
  AND NOT EXISTS (
      SELECT 1
      FROM dq_stream.expected_evaluations AS r
      WHERE r.manifest_version = e.manifest_version
        AND r.tenant_id = e.tenant_id
        AND r.source_system = e.source_system
        AND r.event_id = e.event_id
        AND r.event_version = e.event_version
  );
```

If any rows return, verify whether the event was validly **exempted from all rules** or the rule catalog was misconfigured. An expected event without mapped rules must never default to PASS. If `expected_events` itself is empty, cross-check an external **source schedule/window manifest** to separate valid holidays from silent total data loss.

### 13.6. Scores and Rates Require Explicit Denominators

Key rates:

\[
\mathrm{arrival\_coverage}
=\frac{\text{expected event IDs received}}{\text{total expected IDs in manifest}}
\]

\[
\mathrm{decision\_coverage}
=\frac{\text{applicable rule instances with trusted PASS/FAIL}}
{\text{all applicable rule instances including U and MISSING}}
\]

\[
\mathrm{reference\_readiness\_share}
=\frac{\text{expected lookup scopes with verified reference proof}}
{\text{expected lookup scopes requiring reference}}
\]

Zero denominators must obey **policy evidence rules**, never defaulting to 100%. Proven `N/A` lookups leave that rule's applicable denominator without exempting completeness or timeliness rules. Never compare per-record percentages directly with per-key/per-shard percentages without stating the grain.

## 14. Java 17: Evaluating an Event Against a Reference Snapshot

This Java class implements **pure decision logic**: taking one event, one verified reference snapshot, and that customer's intervals. It does **not** query sources, consume CDC, or publish outputs. Crucially, **the same event + snapshot/policy** produces deterministic results, and missing readiness yields `INSUFFICIENT_DATA`, never `FAIL`.

### 14.1. Self-Contained Java 17 Class

```java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class TemporalReferenceQualityCheck {
    public enum QualityOutcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public record Event(
        String tenantId,
        String sourceSystem,
        String eventId,
        long eventVersion,
        String eventType,
        String customerId,
        Instant eventAt
    ) {}

    public record Snapshot(
        String snapshotId,
        String tenantId,
        String referenceSource,
        String sourceCheckpoint,
        Instant completeThrough,
        boolean fullKeyspaceVerified,
        boolean intervalsVerified,
        boolean sealed
    ) {}

    public record Interval(
        String snapshotId,
        String tenantId,
        String customerId,
        String rowVersion,
        String customerStatus,
        Instant validFrom,
        Instant validTo,
        String evidenceRef
    ) {}

    public record Assessment(
        QualityOutcome outcome,
        String reasonCode,
        String referenceSnapshotId,
        String referenceRowVersion,
        boolean requiresRecheck
    ) {}

    public static Assessment evaluate(
        Event event,
        Snapshot snapshot,
        List<Interval> referenceHistory
    ) {
        if (event == null
                || blank(event.tenantId())
                || blank(event.sourceSystem())
                || blank(event.eventId())
                || event.eventVersion() < 1
                || event.eventAt() == null) {
            return insufficient(
                "INVALID_EVENT_CONTEXT", null);
        }

        // Applicability rules must be versioned:
        // ORDER_CREATED requires lookup; HEARTBEAT is exempt.
        if ("HEARTBEAT".equals(event.eventType())) {
            return new Assessment(
                QualityOutcome.NOT_APPLICABLE,
                "VERIFIED_EVENT_TYPE_NOT_ORDER",
                null, null, false
            );
        }
        if (!"ORDER_CREATED".equals(event.eventType())) {
            return insufficient(
                "UNKNOWN_EVENT_TYPE_OR_APPLICABILITY", null);
        }
        if (blank(event.customerId())) {
            // Separate completeness rule FAILs if mandatory.
            return insufficient(
                "CUSTOMER_ID_REQUIRED_FOR_LOOKUP", null);
        }
        if (snapshot == null
                || blank(snapshot.snapshotId())
                || blank(snapshot.referenceSource())
                || blank(snapshot.sourceCheckpoint())
                || !Objects.equals(
                    snapshot.tenantId(), event.tenantId())
                || !snapshot.sealed()
                || !snapshot.fullKeyspaceVerified()
                || !snapshot.intervalsVerified()
                || snapshot.completeThrough() == null
                || snapshot.completeThrough()
                    .isBefore(event.eventAt())) {
            return insufficient(
                "REFERENCE_SNAPSHOT_NOT_READY",
                snapshot == null ? null : snapshot.snapshotId()
            );
        }

        if (referenceHistory == null) {
            return insufficient(
                "REFERENCE_HISTORY_NOT_LOADED",
                snapshot.snapshotId());
        }

        // Query layer must return all intervals matching
        // snapshot/tenant/customer, never LIMIT 1 by updatedAt.
        Interval match = null;
        int matched = 0;
        for (Interval row : referenceHistory) {
            if (row == null
                    || !Objects.equals(
                        row.snapshotId(), snapshot.snapshotId())
                    || !Objects.equals(
                        row.tenantId(), event.tenantId())
                    || !Objects.equals(
                        row.customerId(), event.customerId())
                    || blank(row.rowVersion())
                    || blank(row.customerStatus())
                    || row.validFrom() == null
                    || (row.validTo() != null
                        && !row.validTo()
                            .isAfter(row.validFrom()))) {
                return insufficient(
                    "REFERENCE_INTERVAL_INVALID_OR_WRONG_SCOPE",
                    snapshot.snapshotId());
            }
            boolean inRange =
                !event.eventAt().isBefore(row.validFrom())
                && (row.validTo() == null
                    || event.eventAt().isBefore(row.validTo()));
            if (inRange) {
                matched++;
                match = row;
            }
        }

        if (matched > 1) {
            return insufficient(
                "OVERLAPPING_REFERENCE_INTERVALS",
                snapshot.snapshotId());
        }
        if (matched == 0) {
            // FAIL only because snapshot is verified closed-world.
            return new Assessment(
                QualityOutcome.FAIL,
                "NO_VALID_REFERENCE_AT_EVENT_TIME",
                snapshot.snapshotId(), null, false
            );
        }

        if (blank(match.evidenceRef())) {
            return insufficient(
                "REFERENCE_ROW_WITHOUT_EVIDENCE",
                snapshot.snapshotId());
        }
        if ("ACTIVE".equals(match.customerStatus())) {
            return new Assessment(
                QualityOutcome.PASS,
                "CUSTOMER_ACTIVE_AS_OF_EVENT",
                snapshot.snapshotId(),
                match.rowVersion(), false
            );
        }
        if ("BLOCKED".equals(match.customerStatus())
                || "SUSPENDED".equals(match.customerStatus())
                || "CLOSED".equals(match.customerStatus())) {
            return new Assessment(
                QualityOutcome.FAIL,
                "CUSTOMER_NOT_ALLOWED_AS_OF_EVENT",
                snapshot.snapshotId(),
                match.rowVersion(), false
            );
        }
        return insufficient(
            "UNKNOWN_REFERENCE_STATUS_CODE",
            snapshot.snapshotId());
    }

    private static Assessment insufficient(
        String reason, String snapshotId
    ) {
        return new Assessment(
            QualityOutcome.INSUFFICIENT_DATA,
            reason, snapshotId, null, true
        );
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
```

### 14.2. Explaining Key Design Choices

- `event_at` must be parsed per source timezone contract into UTC `Instant`; never coerce timezone-less `LocalDateTime` into UTC arbitrarily.
- `snapshot.sealed` and `fullKeyspaceVerified` are **trusted attestation flags** verified upstream; if callers blindly hardcode true, logic cannot spot missing references.
- Compare `snapshot.completeThrough` against `eventAt` to prevent premature verdicts.
- If multiple intervals match, return **`U` and alert** rather than hiding overlaps behind latest `updatedAt`.
- When zero rows match inside a **proven closed-world** snapshot, existence rules may return `FAIL` per policy.
- `HEARTBEAT` becomes `N/A` only via **contract-verified event type**; never map `event_type=NULL` to `N/A`.
- `requiresRecheck=false` on PASS/FAIL **does not mean eternal immutability**: when retroactive corrections produce a new snapshot, the impact detector triggers re-evaluation.
- `referenceHistory` must come from a **snapshot-pinned** lookup. Mixing R10/R11 rows is an input fault caught by ID checks, though Java alone cannot prove source history completeness.

### 14.3. Test Matrix

| Event / Snapshot | Expected Outcome |
| --- | --- |
| `O-100` 10:00 on R10, ACTIVE `[09:00,10:05)` | `PASS` |
| `O-100` 10:00 on R11, BLOCKED from 09:30 | `FAIL` |
| `O-101` 10:06 on R10 or R11, BLOCKED | `FAIL` |
| Event 10:00, `completeThrough=09:55` | `INSUFFICIENT_DATA`, recheck |
| Event hits two overlapping effective intervals | `INSUFFICIENT_DATA`, reference conflict |
| Unsealed snapshot | `INSUFFICIENT_DATA` |
| Customer missing, snapshot full keyspace & time verified | `FAIL` per closed-world contract |
| Order has `customer_id=NULL` | Lookup `U`; completeness rule may `FAIL` |
| Verified `HEARTBEAT` event type | `NOT_APPLICABLE` |
| `NULL` or unrecognized event type | `INSUFFICIENT_DATA` |
| Reference row lacks `evidenceRef` | `INSUFFICIENT_DATA`, never PASS |
| History row from wrong tenant/snapshot | `INSUFFICIENT_DATA`, reject mismatched lookup data |

### 14.4. What This Java Class Does **Not** Handle

It does not manage CDC offsets, DB transactions, state checkpoints, watermarks, snapshot provenance, pending retries, publication/consumer replays, or audits. Nor does it enforce **financial authorization policies**: a DQ `PASS` assesses data validity, whereas executing a live transaction still requires authoritative permission and current-state checks.

In production, separate `ReferenceSnapshotProvider` (consistent state), pure `TemporalReferenceQualityCheck`, `DecisionLedgerWriter` (CAS/outbox/idempotent), and `CorrectionImpactPlanner` (range-based re-evaluation) instead of tangling all layers into one untestable message handler.

## 15. Replays, Downstream Updates, and Irreversible Actions

### 15.1. One Event Can Emit Multiple Decision Events

Example:

```text
Event key: T1 / SALES_A / O-100 / version 1
Rule: CUSTOMER_ALLOWED_AT_ORDER_EVENT_TIME

Decision 1:
  as-of snapshot R10
  quality PASS
  decision_version 1

Decision 2:
  as-of snapshot R11
  quality FAIL
  decision_version 2
  supersedes decision 1
```

Consumer current-state must hold **decision 2**, while decision history retains both. If decision 1 redelivers after decision 2, consumers must **discard the stale version** rather than regressing to PASS.

### 15.2. Event ID, Decision Version, and Source Version Serve Different Roles

| ID / Version | Identifies What? |
| --- | --- |
| `(tenant, source, event_id, event_version)` | Business event identity |
| `reference_snapshot_id` | Reference snapshot used in evaluation |
| `rule_id + rule_version` | Check semantics |
| `decision_version` | Revision sequence of decisions for one event+rule |
| `decision_event_id` | Dedup key for one delivery to consumers |
| `source CDC position` | Proves all upstream reference edits applied |
| `consumer_applied_checkpoint` | Latest decision version applied by consumer |

Never treat `decision_version` as a universal business entity version. Never infer chronological order from snapshot names like `R10`/`R11`; obtain authoritative order from approved metadata/ledgers.

### 15.3. Consumer CAS Application of Revisions

A consumer may evaluate:

```text
if same decision_event_id and same payload_hash:
    ALREADY_PROCESSED
else if incoming_decision_version <= current_decision_version:
    STALE_OR_DUPLICATE
else if incoming_version == current_version + 1:
    APPLY_NEXT_VERSION
else:
    GAP_RECONCILE (unless full-state skip-gap policy)
```

Update current projections **and** consumer inboxes in one transaction. When messages carry **full after-images of a quality decision**, gap-skipping can be allowed if intermediate side effects are unnecessary and the newer event is authoritative. For **delta-based aggregates**, process full decision transitions or recompute from current snapshots to prevent double counting.

### 15.4. When `PASS→FAIL` Impacts Aggregates

Suppose `valid_order_count` counts orders with quality `PASS`. When `O-100` flips `PASS→FAIL`:

- Recompute the materialized aggregate from authoritative current decisions; **or**
- Emit a `-1` adjustment keyed by `decision_transition_id` applied at most once.

If a consumer later receives decision version 1 after version 2 and adds `+1`, reports corrupt. Enforce version guards, idempotent side effects, scoped event-time/partition recomputes, and control-total reconciliation.

### 15.5. Managing Real-World Side Effects

DQ `FAIL` triggers quarantine/review; it does not automatically cancel real orders. If an order already settled, shipped, or notified customers, data retraction cannot reverse money, goods, or legal commitments—invoke owner-approved incident/compensation processes. DQ outcomes are **data evaluation signals**, not autonomous business mutations.

### 15.6. Retaining History to Explain Prior Decisions

For audits, record:

```yaml
event_identity: "T1:SALES_A:O-100:v1"
rule_id: "CUSTOMER_ALLOWED_AT_ORDER_EVENT_TIME"
rule_version: "v3"
decision_version: 2
quality_outcome: "FAIL"
event_at: "2026-12-10T10:00:00+07:00"
reference_snapshot_id: "R11"
reference_source_checkpoint: "ref-offset-1100"
reference_row_version: "r11-v2"
reference_evidence_ref: "correction-proof-r11-b"
evaluated_at: "2026-12-10T11:35:00+07:00"
supersedes_decision_version: 1
reason_code: "RETROACTIVE_REFERENCE_CORRECTION"
```

Avoid logging unnecessary personal data. Pseudonymize `event_identity` where suitable, gate `evidence_ref`s behind ACLs/retention rules, and remember that naive hashes of personal IDs are easily reversed without proper controls.

## 16. Monitoring Reference Readiness and Streaming Quality

### 16.1. Monitor More Than Order Stream Latency

In reference reconciliation, an on-time order paired with lagging reference CDC still stalls at `U`. A minimum dashboard groups:

| Group | KPI | Numerator / Denominator or Unit |
| --- | --- | --- |
| **Source arrival** | `expected_event_arrival_coverage` | Received expected events / manifest expected events |
| **Reference availability** | `reference_keyspace_coverage` | Verified complete key-ranges / expected key-ranges |
| **Temporal readiness** | `reference_as_of_ready_share` | Lookups with snapshot covering business time / all lookups due |
| **Streaming progress** | `event_watermark_lag` | Wall clock − event watermark (mind clock/source semantics) |
| **Reference progress** | `reference_watermark_lag` | Wall clock − trusted reference readiness watermark |
| **Reference delivery** | `cdc_checkpoint_gap` | Source checkpoint − processor applied checkpoint per namespace |
| **DQ coverage** | `decision_coverage` | Applicable rule instances with P/F / expected applicable including U/M |
| **Reference ambiguity** | `overlap_conflict_rate` | Overlapping keys/intervals in snapshot / checked keys |
| **Pending** | `pending_reference_evaluations` | Pending `event×rule` count plus backlog age |
| **Late correction** | `retroactive_correction_count` | Published changes effective prior to cutoff |
| **Re-evaluation** | `impact_recheck_coverage` | Re-evaluated affected `event×rule` / total expected affected |
| **Decision revisions** | `decision_revision_rate` | Outcome-changed events / evidenced re-evaluated events |
| **Consumer sync** | `decision_consumer_reconciliation` | Required `consumer×decision` applied / expected |
| **Outcome quality** | `verified_false_fail_rate` | Confirmed false FAILs / truth-reviewed FAILs |
| **Reference SLA** | `reference_ready_by_deadline_share` | Scopes ready before SLA / scheduled expected scopes |

**Never add incompatible grains together:** key-ranges, customer references, events, rule instances, CDC offsets, and consumer checkpoints are separate grains. Always attach denominators, `as_of`, and policy versions.

### 16.2. Rising `U` Under Slow References Does Not Mean Data Deteriorated

Suppose:

```text
Minute 1: 10,000 expected order events
          9,800 processed with ready reference
            200 U because reference not ready

Minute 2: 10,000 expected order events
          6,000 processed with ready reference
          4,000 U because reference consumer lagged
```

`U` climbs from 2% to 40%. This signals **shrinking measurement coverage**, not a surge in BLOCKED customers. Separate `data-quality FAIL`, `reference-readiness U`, `execution MISSING`, and `NOT_APPLICABLE`. Dropping `U` from denominators makes a 60%-covered `PASS rate` look deceptively healthy.

### 16.3. Failed by Reference vs. Insufficient Reference Evidence

```text
Case A:
  reference coverage verified through 11:00
  event_at = 10:00
  valid reference row = BLOCKED
  quality = FAIL

Case B:
  reference coverage only through 09:55
  event_at = 10:00
  no reference row received yet
  quality = INSUFFICIENT_DATA

Case C:
  reference worker TIMED_OUT
  no evaluation result row
  collection = MISSING_RESULT
  execution = TIMED_OUT
```

Each case has a **different owner and action**: A involves business truth/rules; B involves reference readiness/producers; C involves check execution infrastructure.

### 16.4. Actionable Alerts

| Alert | Condition | Action |
| --- | --- | --- |
| `REFERENCE_CDC_STALLED` | Checkpoint stalls beyond source SLA | Check connector, log retention, permissions; never FAIL orders |
| `REFERENCE_COVERAGE_GAP` | Expected tenant/key-range incomplete | Restore snapshot/range; hold `U` pending |
| `REFERENCE_INTERVAL_OVERLAP` | Conflicting history intervals on same key/time | Quarantine / steward review; avoid `LIMIT 1` |
| `REFERENCE_SCHEMA_DRIFT` | Incompatible new schema version | Halt bad decoder; run contract migration |
| `PENDING_EVALUATION_OVER_SLA` | `U` lingers past recheck deadline | Escalate to reference owner; review business gate |
| `RETROACTIVE_CORRECTION_SPIKE` | Unusual surge in backdated edits | Inspect producer policy and replay capacity |
| `RE_EVALUATION_BACKLOG` | Affected decisions not yet recomputed | Scale workers / shard ranges; verify required consumers |
| `STALE_DECISION_APPLIED` | Consumer state regressed past newer version | Audit inbox/version guard; replay current truth |
| `EXPECTED_EVALUATION_MISSING` | Manifest includes rule without decision | Rerun evaluation; never default to PASS |
| `SOURCE_EVENT_ARRIVAL_GAP` | Expected manifest events never received | Check source ingestion/CDC and completeness |

Include `tenant`, `source`, `key-range`, `event-time range`, `reference snapshot/checkpoint`, `rule version`, `consumer`, `deadline`, and evidence refs in alerts while omitting raw PII.

### 16.5. Measuring Real Improvement, Not Just Fewer Tickets

After fixing a lagging reference CDC consumer:

- `reference_as_of_ready_share` must climb **over the same expected scope**.
- `pending_reference_evaluations` and backlog age must drop.
- `decision_coverage` rises while worker-timeout `MISSING_RESULT` stays flat.
- Re-evaluations convert `U` into evidenced `PASS`/`FAIL` under the new snapshot.
- `consumer_reconciliation_coverage` catches up on revisions.
- Track verified rule precision / false positives instead of celebrating lower FAIL counts blindly.

Never loosen rule thresholds or flip rules to `N/A` en masse just to turn dashboards green.

## 17. Important Edge Cases

### 17.1. FX Rates Mutate With Effective Dates Differing From Ingest Dates

A USD transaction has `event_at` 23:55 in `Asia/Ho_Chi_Minh`, while FX tables publish the next morning. Clarify:

- Pair direction (`USD/VND` vs. `VND/USD`) and rate type (`BUY`/`SELL`/`MID`).
- Business calendar timezone and holiday/weekend rules.
- Whether `rate_valid_from`/`rate_valid_to` are instants or local business dates.
- Authoritative rate source and official version.
- Rounding rules and `BigDecimal`/`NUMERIC` to prevent binary floating-point drift.

A rate recorded at 00:10 does not retroactively govern 23:55 transactions unless specified by the **effective-date contract**. Missing rates before source seal stay `U`; once the rate source seals and contracts mandate rates, completeness fails. Never apply the latest rate blindly to historical trades.

### 17.2. Retroactive Identity Merge/Split

A registry initially merged two customer IDs as one person, then split them later as a false match. Prior orders linked to that golden entity must be revisited for lineage and permissions—not merely updating display names. The impact radius spans **link graphs, tenants, and alias mapping versions**, not just time ranges. Re-evaluation must respect cannot-link rules, audit splits/merges, and refresh aggregates and caches.

### 17.3. Reference Correction That Leaves P/F Unchanged

If status amends from `SUSPENDED` to `BLOCKED` and the rule forbids both, the binary outcome remains `FAIL`. Yet **reference row version, reason code, analytics, and legal context** changed; record a new evidence/decision version per policy. Do not re-evaluate only outcome-flipping events; downstream projections storing the **reference attribute itself** still require updates.

### 17.4. Reference Erased for Privacy Compliance

If reference history was deleted under privacy erasure rules, never reconstruct it via unauthorized replays. As-of rules should apply approved surrogate proof or return `INSUFFICIENT_DATA` (`HISTORICAL_REFERENCE_UNAVAILABLE`), with owners documenting residual risk at minimal lawful retention.

### 17.5. Duplicate CDC Events vs. Multiple Valid Versions

Two deliveries with identical `change_event_id` are transport duplicates. Two source changes with distinct IDs/sequences for the same customer **are not duplicates** when representing valid transitions over time. Running `DISTINCT(customer_id)` during CDC ingestion erases history and breaks as-of joins.

### 17.6. False Overlaps From Mixing Status Domains

One customer holds `KYC_STATUS=VERIFIED` while `ACCOUNT_STATUS=BLOCKED`. Squeezing both into one `customer_status` column triggers false interval overlaps and unnecessary `U`s. Key references by `status_type`/`policy_domain` and query the rule's exact domain rather than deleting valid states.

### 17.7. Batch Reference Updates Mid-Checkpoint

While processing a window under R10, R11 arrives halfway through. Scoring half on R10 and half on R11 without tagging per-event snapshots breaks reproducibility. Either:

- Pin `reference_snapshot_id` per evaluation attempt/window/epoch per policy; or
- Log the exact reference version on every lookup with per-event versioned downstream decisions.

Never claim "window PASS" against an ambiguous snapshot if underlying rows mixed multiple versions.

### 17.8. Rule Policy Changes vs. Reference Corrections

Expanding `ALLOWED_STATUSES` from `ACTIVE only` to `ACTIVE or SUSPENDED` effective date D is a **rule-version change**, not a reference correction. Re-evaluations must record `old_rule_version`/`new_rule_version` across scoped cohorts/effective dates—never blame "bad reference data" when policy evolved intentionally.

### 17.9. Auto-Closing Pending When Snapshot Seals Despite Interval Gaps

`reference_snapshot_sealed=true` alone can mislead: if expected keys exist yet history contains effective-time gaps, closed-world integrity checks are still required. Sealing a file/snapshot never proves by itself that every key has continuous interval coverage.

### 17.10. Event Time in the Future or Skewed Device Clocks

If a device clock sets an event timestamp next year, reference readiness will never catch up. **Event-time validity** rules must catch out-of-contract timestamps rather than leaving them pending forever and blaming lagging reference streams. Quarantine and separate malformed clocks from explicitly supported future-scheduled contracts.

## 18. Runbook for Changing-Reference Incidents in Streams

### 18.1. Step A — Scope Symptoms and Semantics

1. Record `incident_id`, `rule_id`, `rule_version`, source stream, and reference owner.
2. Capture **exact logical event identity**: `tenant + source + event_id + event_version`.
3. Confirm required business time basis: `event_at`, `authorization_at`, settlement time, or latest-at-decision.
4. Retrieve `reference_snapshot_id`, source CDC checkpoint, `complete_through`, key-range/tenant, and schema version used.
5. Inspect raw payload, event/processing times, source sequences, and output decision ledgers.
6. Check affected cohorts: PASS/FAIL, `U`, `MISSING`, and which versions consumers applied.

Never query the live reference API to "disprove" a historical decision: the API may have mutated afterward. Reconstruct the exact snapshot and recorded cutoff active during the incident.

### 18.2. Step B — Classify Root Cause

| Symptom | Likely Cause | Must Prove |
| --- | --- | --- |
| Reference key missing in event-time join | Lagging CDC or key truly absent | Manifest/key-range readiness, checkpoint, effective intervals |
| PASS/FAIL flips across replays | Latest-state used instead of as-of; unpinned snapshot | Snapshot IDs and rule versions across runs |
| Two intervals match simultaneously | SCD2 overlap, mixed `status_type`, bad edit | Grain, provenance, interval overlap check |
| Sudden spike in `U` | Lagging CDC, silent shard, unknown event type | Pending reason breakdown, source/ref watermarks |
| FAILs spike after source edit | Retroactive truth shift or policy change | Valid-time ref diff, rule-version diff, evidence |
| Processor right yet dashboard wrong | Stale consumer, duplicate revision, un-recomputed aggregate | Applied decision version, inbox, checkpoints, totals |
| Event flagged "no customer" post-tombstone | Over-aggressive history delete or unmodeled erasure | Raw/contract/retention/tombstone semantics |

### 18.3. Step C — Restore Reference State

1. On CDC lag/gap: recover connectors, replay from an **evidenced checkpoint**, verifying source offsets and idempotency.
2. On corrupted/overlapping history: reference owner amends effective dates/statuses with approval, creating a **new snapshot version**.
3. On unsealed source: hold `U` in durable pending storage with recheck triggers/deadlines.
4. On schema/contract changes: upgrade versioned decoders/temporal mappers rather than parsing old fields blindly.
5. On rebuilt state stores: combine consistent snapshot + CDC position and verify key-range/interval integrity prior to cutover.
6. Preserve prior execution traces and decisions; never overwrite historical ledger entries to erase mistakes.

### 18.4. Step D — Re-Evaluate the Right Scope

1. Compute the **valid-time interval diff** between old and new snapshots.
2. Extract affected event IDs by reference key/tenant/`status_type` and business-time intervals.
3. Re-evaluate immutable event payloads under the approved rule version.
4. Diff transitions (`PASS→FAIL`, `FAIL→PASS`, `U→PASS/FAIL`, unchanged) and write new decision versions.
5. For remaining `U` outcomes, document reference/source readiness, owners, rechecks, and SLAs.
6. For hard FAILs, apply quality gates/quarantine and owner remediation without autonomously voiding business orders.
7. Run regression checks: validity, completeness, uniqueness, temporal consistency, and timeliness across source and consumers.

### 18.5. Step E — Reconcile Downstream and Close

1. Commit revisions atomically via ledger+outbox, emitting versioned events.
2. Consumers deduplicate and check decision versions, blocking stale overwrites.
3. Recompute derived projections, rolling windows, caches, and reports.
4. Reconcile required consumer manifests against applied decision checkpoints and semantic totals.
5. Compute `impact_recheck_coverage`, `decision_coverage`, and `consumer_reconciliation_coverage` over the **expected scope**.
6. Verify SLAs and approved handling/waivers for business side effects.
7. Document root cause, regression tests (late CDC, retroactive updates, overlaps, duplicates), monitoring gaps, and follow-up owners.
8. Close only when policy/owner sign-off passes; reopen by version if subsequent corrections arrive.

### 18.6. Example Incident Record

```yaml
incident_id: "INC-REF-20261210-007"
affected_reference_source: "CUSTOMER_REGISTRY"
affected_tenant: "T1"
affected_reference_key: "C-42"
old_snapshot_id: "R10"
new_snapshot_id: "R11"
affected_business_interval:
  from: "2026-12-10T09:30:00+07:00"
  to_exclusive: "2026-12-10T10:05:00+07:00"
rule_id: "CUSTOMER_ALLOWED_AT_ORDER_EVENT_TIME"
rule_version: "v3"
expected_affected_event_count: 1
rechecked_event_count: 1
outcome_changes:
  pass_to_fail: 1
  fail_to_pass: 0
reference_evidence_ref: "correction-proof-r11-b"
consumer_reconciliation_state: "PENDING"
incident_state: "VERIFYING"
owner: "customer-registry-steward"
```

Figures are illustrative from the two-order dataset. `rechecked_event_count=1` **does not prove** downstream alignment; obtain consumer receipts. Preserve version history and approved evidence refs rather than only the final state.

### 18.7. Closing the Feedback Loop

From a "latest-state JOIN misclassified historical orders" incident, turn findings into verifiable actions:

- Formalize `valid_from`/`valid_to` contracts plus closed-world/readiness rules.
- Add test fixtures: event 10:00, reference change 10:05, arrival 10:07 must PASS.
- Add fixture: correction effective 09:30 arriving at 11:00 must revise O-100.
- Add interval overlap/gap validation checks.
- Test duplicate/out-of-order CDC and decision deliveries to prevent double-counted aggregates.
- Monitor pending `U`, source checkpoints, impact re-evaluation backlogs, and consumer reconciliation.
- Audit post-deploy observation windows so silent check failures never masquerade as zero-alert success.

## 19. Practice Exercises With Solutions

### Exercise 1 — Event Time or Processing Time?

Customer C-42 is ACTIVE until 10:05 and BLOCKED from 10:05. Order O-100 occurs at 10:00 and ingests at 10:07.

**Answer:** For "allowed at `event_at`," look up 10:00 → **ACTIVE**, yielding PASS once reference is ready. Looking up current at 10:07 and failing it violates temporal semantics. If an authorization rule needs status **at authorization moment**, bind that specific timestamp rather than assuming 10:00.

### Exercise 2 — Two Orders, Same Customer, Different Outcomes

O-100 at 10:00, O-101 at 10:06; BLOCKED takes effect at 10:05.

**Answer:** Under R10, O-100 PASSes and O-101 FAILs. There is no contradiction because they sit on opposite sides of the effective boundary.

### Exercise 3 — Reference CDC Has Not Arrived Yet

Order `event_at=10:00`; processor's reference watermark/coverage reaches only 09:55 and finds no customer row.

**Answer:** `INSUFFICIENT_DATA` / `REFERENCE_NOT_READY`, never FAIL. Wait for snapshot proof through at least 10:00; if reference delivery breaches SLA, a separate timeliness rule can FAIL. Never report a missing row as "customer does not exist."

### Exercise 4 — Sealed Reference Missing the Key

Customer `C-404` has no interval inside a sealed snapshot verified for full keyspace and effective-time scope coverage.

**Answer:** Referential existence can `FAIL` under a closed-world policy. Under an open-world contract (registry never holds every customer), absence alone cannot FAIL; match the rule to the domain contract.

### Exercise 5 — N/A vs. Missing Event Type

The rule applies only to `ORDER_CREATED`. Event A is verified `HEARTBEAT`; Event B has no `event_type`.

**Answer:** Event A yields evidenced `NOT_APPLICABLE`; Event B yields `INSUFFICIENT_DATA` on applicability, never N/A. `event_type` validity/completeness can fail separately per contract.

### Exercise 6 — Two Overlapping Reference Intervals

C-42 has ACTIVE `[09:00,10:15)` and BLOCKED `[10:00,11:00)` in the **same snapshot and `status_type`**. Event occurs at 10:05.

**Answer:** Lookup returns **2 matches**; never silently pick the newest row. Emit a reference-integrity FAIL/overlap alert plus event-level `U`/hold per policy for reference steward remediation.

### Exercise 7 — Snapshots R10 and R11

R10: C-42 ACTIVE `[09:00,10:05)`, BLOCKED from 10:05. R11: ACTIVE `[09:00,09:30)`, BLOCKED from 09:30. Order O-100 at 10:00.

**Answer:** R10 → PASS; R11 → FAIL. Keep the historical PASS; issue decision revision R11 with `supersedes` and a reconciliation plan. Comparing both simulates running evaluations after each snapshot existed.

### Exercise 8 — Identifying Events to Re-Evaluate

C-42 shifts its BLOCKED boundary from 10:05 back to 09:30. Same-customer events exist at 09:15, 09:45, 10:00, and 10:30.

**Answer:** Impacted valid-time interval is **`[09:30,10:05)`**, requiring recheck of **09:45 and 10:00**. Event 09:15 stays ACTIVE and 10:30 stays BLOCKED unless other rules/references changed. If status changes over an entire fixed interval without moving endpoints, recheck the full changed interval.

### Exercise 9 — Out-of-Order CDC

Reference CDC seq 12 arrives before seq 11. Consumer has reliably applied seq 10 under a **gapless sequence contract from the producer**.

**Answer:** Do not apply seq 12 and drop seq 11. Flag `GAP`, fetch/replay seq 11 from source or restore a snapshot checkpoint, then apply seq 12 atomically with inbox/checkpoint persistence. If sequences are per-shard rather than per-customer, track shard offsets in the proper namespace.

### Exercise 10 — Duplicate Delivery vs. Valid New Business Event

Broker delivers `change_event_id=E12` twice. An hour later, registry emits `E13` updating C-42 with a new effective time.

**Answer:** E12's second delivery is an idempotent duplicate; E13 is a **valid new business change**—never drop it merely for sharing the same customer ID. Reference history preserves all valid versions/intervals per contract.

### Exercise 11 — Mismatched Source Checkpoint and Snapshot

Reference snapshot was captured at offset 1000; CDC replay starts at 1100 with no proof changes 1001–1099 were applied.

**Answer:** Risk of **missing changes**; never seal the snapshot or claim full readiness. Replay cleanly from checkpoint S with dedup, validate key ranges and history, then evaluate events. Receipt timestamps never substitute for source offsets.

### Exercise 12 — Multiple Findings After One Timeout

By deadline, references remain unready while an order also has mandatory `customer_id=NULL`. What should the lookup and source timeliness rules output?

**Answer:** `REQUIRED_CUSTOMER_ID` can FAIL completeness per mandatory contract; `CUSTOMER_ALLOWED_AT_EVENT_TIME` returns `U` (no key to look up); `REFERENCE_DELIVERY_SLA` can FAIL timeliness with delay evidence. Never merge all three into a single false "customer missing" failure.

### Exercise 13 — Same Version Yet Divergent Payload at Consumer

The decision ledger records O-100 version 2 as FAIL under R11; the consumer also logged version 2 yet shows PASS.

**Answer:** **`SAME_VERSION_PAYLOAD_MISMATCH`**—never mark reconciled. Audit the consumer writer/schema/hash, replay/upsert authoritative decision v2, and re-reconcile rather than minting a spurious version 3 for consumer corruption.

### Exercise 14 — Retraction and Aggregates

`valid_order_count` incremented O-100 (+1) when PASS under R10. Under R11 it flips FAIL. The consumer receives revision v2 **twice**.

**Answer:** The aggregate must **decrement by 1** or recompute from current decisions. Key idempotency on `decision_transition_id`/inbox so the second delivery does not decrement again. For full-state consumers, rebuilding from authoritative current states is often safer than deltas.

### Exercise 15 — Java 17 Practice

Instantiate `TemporalReferenceQualityCheck.Event`/`Snapshot`/`Interval` with `Instant.parse("2026-12-10T03:00:00Z")` (10:00 +07) and verify:

1. Snapshot R10 ACTIVE `[09:00,10:05)` → `PASS`.
2. Snapshot R11 BLOCKED from 09:30 → `FAIL`.
3. `completeThrough` before event time → `U`.
4. History with two matching intervals → `U`.
5. Reference missing `evidenceRef` → `U`.
6. `HEARTBEAT` → `N/A`.
7. `NULL` event type → `U`.
8. Snapshot from another tenant/ID → `U`.

**Key takeaway:** code compares `eventAt` rather than calling `Instant.now()`; tests stay deterministic by pinned snapshot. `Instant.parse` expects UTC `Z`; never treat `2026-12-10 10:00 +07` as `10:00Z` or you introduce a 7-hour shift.

### Exercise 16 — Denominator-Aware Readiness KPIs

In one hour, a manifest expects 1,000 `event×rule` instances; 600 looked up against ready snapshots, 300 hit `U` from lagging CDC, and 100 expected events never arrived. The dashboard currently shows 600 decisions (540 PASS, 60 FAIL).

**Answer:**

```text
expected_event_arrival_coverage = 900/1000 = 90%
reference_ready_coverage_of_expected = 600/1000 = 60%
reference_ready_coverage_of_received = 600/900 ≈ 66.67%
pass_share_among_decided = 540/600 = 90%
decided_coverage_of_expected = 600/1000 = 60%
```

`pass_share_among_decided=90%` **does not mean** 90% of expected events pass DQ. Four hundred events lack verdicts (including 100 unreceived). Track source arrivals and reference readiness separately rather than classifying all 400 as accuracy FAILs.

### Exercise 17 — Policy Changed While References Stayed Fixed

Last period permitted `ACTIVE` only; this period permits `ACTIVE` and `SUSPENDED` effective date D while reference history never changed.

**Answer:** Version rules via `rule_version`/`policy_effective_at` and evaluate cohorts scoped to D. Never blame "reference DQ FAIL" or "registry corrections" when policy rules evolved. Comparing pass rates across periods requires version-harmonized cohorts.

### Exercise 18 — Comprehensive Stream Recovery Drill

Order system T1 expects 20,000 daily events. The registry shifted status effective 09:30, yet CDC arrived late at 11:00; the processor had evaluated latest-state and published 3,000 decisions on unpinned snapshots, with roughly 250 orders possibly impacted. A downstream mart updates `allowed_order_count` via deltas and occasionally receives duplicate revisions.

**Solution Plan:**

1. **Scope:** pin source event IDs, business times, reference source/key-range, recorded/valid times, and policy. Check manifests to prove all 20,000 expected events arrived rather than just 20,000 observed rows.
2. **Stop blast radius:** isolate provisional vs. verified, HOLD high-risk consumers per policy without deleting orders or transactions.
3. **Restore reference:** replay CDC from verified checkpoints, validate overlaps/gaps and keyspace readiness, and seal an evidenced snapshot.
4. **Compute impact:** diff old vs. new intervals and pull every affected event ID by reference key/as-of, not merely 250 unverified alerts.
5. **Re-score:** evaluate DQ `P/F/U/N/A` on the pinned snapshot, persisting full lineage without letting missing results turn PASS.
6. **Emit revisions:** CAS decision ledger, outbox, and idempotency; enforce version guards and inboxes in consumers against stale/duplicate revisions.
7. **Fix aggregates:** recompute or apply idempotent delta adjustments to `allowed_order_count`, verifying control totals and windows.
8. **Verify coverage:** track event arrivals, reference keyspace, decision coverage, recheck completion, required consumer reconciliation, and SLAs.
9. **RCA:** enforce valid-time vs. latest-state contracts, readiness/watermarks, snapshot pinning, duplicate guards, and tests.
10. **Close:** retain incident/decision histories, approvals, residual `U`s, business side effects, and owners; close only upon policy-verified reconciliation.

**Practical takeaway:** a message "passing through the stream" does not guarantee the final DQ verdict holds. Dynamic references demand temporal semantics, readiness evidence, versioned decisions, and idempotent downstream propagation.

## 20. Implementation Checklist and Takeaways

### 20.1. Before Writing Reconciliation Checks

- [ ] Clearly defined **business time basis**: event, authorization, settlement, or processing time.
- [ ] Assigned reference **source owner**, schema/contract, `status_type`, and full tenant/namespace keys.
- [ ] Separated `valid_from`/`valid_to`, `reference_recorded_at`, `cdc_seen_at`, and event time.
- [ ] Verified reference history or immutable snapshots support historical as-of joins if needed.
- [ ] Validated `[start,end)` effective boundaries and `valid_to=NULL` semantics per policy.
- [ ] Built overlap/gap detection and CDC ordering controls rather than `LIMIT 1`.
- [ ] Proven reference readiness/watermarks per key-range/shard, never inferred from `MAX(updated_at)`.
- [ ] Supported `PASS`/`FAIL`/`INSUFFICIENT_DATA`/`NOT_APPLICABLE` with clear applicability proof.
- [ ] Sourced expected events/rule instances from an independent manifest/schedule.

### 20.2. While Streaming and References Change

- [ ] Every decision persists event ID/version, rule ID/version, reference snapshot/version, and business as-of.
- [ ] Missing reference before source seal yields `U`/pending, **never automatic FAIL**.
- [ ] Post-timeout `MISSING_RESULT` separated from `U` and business data `FAIL`.
- [ ] Durable pending store tracks retry triggers, owners, deadlines, and idempotency keys.
- [ ] CDC inboxes, source checkpoints/offsets, and gap recovery never lose updates.
- [ ] Snapshot bootstraps anchor consistent CDC start positions and pass interval validation.
- [ ] Retroactive edits trigger **valid-time impact detection**, not merely ingestion-time filters.
- [ ] Re-evaluation preserves prior history, issuing new decision versions with supersede lineage.
- [ ] Consumers enforce inbox/version guards, blocking stale versions and double-counted aggregates.
- [ ] Business side effects use dedicated approvals/compensation; DQ revisions never silently reverse payments.

### 20.3. Monitoring and Closing Incidents

- [ ] Dashboards report source arrivals, reference readiness, DQ decision coverage, `U`/`MISSING`, and verified `FAIL` separately.
- [ ] Coverage divides over **expected events/key-ranges/rule instances**, not just emitted results.
- [ ] Monitored watermark lag, pending age, CDC gaps, overlaps, correction backlogs, and consumer checkpoint lag.
- [ ] Preserved historical SLA breaches even after backfills complete.
- [ ] Retained versioned reference snapshots/decision histories with proper ACLs and retention.
- [ ] Tested late events, out-of-order CDC, duplicates, missing keys, overlaps, and retroactive corrections.
- [ ] Built reopen/restate workflows when reference truth changes or consumers detect mismatches.
- [ ] Closed incidents only once affected events, required consumers, and dependent outputs reconciled with owner/evidence sign-off.

### 20.4. Takeaways

- **References can change while an event is in flight.** Joining latest state, event-time as-of, and pinned snapshots are **three distinct patterns**, valid only when matched to business semantics.
- **Never turn missing references into invalid data before source coverage is proven.** Only after sources/intervals seal under an established closed-world policy can absent keys FAIL; prior to that, return `U`. `N/A` demands non-applicability proof, while job timeouts emit `MISSING_RESULT` at collection.
- **Valid time is not recorded time.** Retroactive edits can flip yesterday's PASS into today's FAIL without touching the event; retain both reference versions and decision history to explain and remediate.
- **Watermarks, CDC offsets, and readiness manifests do not replace one another.** Check exact source/tenant/key-ranges, store checkpoints, and handle late or out-of-order events and references.
- **Revisions must propagate downstream idempotently.** Re-evaluate affected event-time intervals, write versioned ledger + outbox entries atomically, update projections/aggregates, reconcile checkpoints, and retain history.
- Within **DATA_QUALITY**, combining data profiling, PostgreSQL temporal SQL, Java 17, quality rules, monitoring, and incident runbooks safeguards **completeness, validity, accuracy, consistency, uniqueness, and timeliness** in streaming pipelines even amidst shifting references and retroactive corrections.
