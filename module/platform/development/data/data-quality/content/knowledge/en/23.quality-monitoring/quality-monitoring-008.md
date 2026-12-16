# Grouping, Deduplicating, and Reducing Unhelpful Alerts

## 1. Why Do Data Quality Alerts Easily Turn Into Noise?

A **DATA_QUALITY** pipeline checks data completeness, validity, accuracy, consistency, uniqueness, and timeliness by source, tenant, dataset, and time window. Each time the failing record rate exceeds a threshold, a rule can emit a signal:

```text
10:00 tenant=A dataset=orders partition=P0
      rule=REQUIRED_CUSTOMER_ID null_rate=40% -> BREACH
10:05 tenant=A dataset=orders partition=P0
      rule=REQUIRED_CUSTOMER_ID null_rate=45% -> BREACH
10:10 tenant=A dataset=orders partition=P0
      rule=REQUIRED_CUSTOMER_ID null_rate=43% -> BREACH
```

If the system pages on-call **for every single receipt**, three consecutive windows of the same incident send three nearly identical pages to the responder. A broker redelivering one receipt can trigger a fourth page. Conversely, overly crude “noise suppression” might merge **tenant B**'s errors into tenant A's, or miss a **source that went completely silent**.

The goal of this lesson in the **Quality Monitoring** chapter is building a workflow distinguishing:

- **Evaluation result:** a rule observation for a specific population, cutoff, and window.
- **Signal:** a `BREACH`, `HEALTHY`, `UNKNOWN`, or pipeline/coverage condition inferred from results.
- **Incident:** a group of signals sharing a logical cause/scope, with a lifecycle of open, update, and resolution.
- **Notification:** an outbound dispatch to a person/system—not synonymous with a signal.

**Proper grouping** lets operators see one problem instead of a flood of messages. **Proper deduplication** preserves all evidence. **Curbing unhelpful alerts** must preserve alerts that genuinely require action rather than equating silence with healthy data.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **transport redelivery**, **evaluation retry**, **persistent breach**, **correlated incidents**, and **duplicate notification**.
2. Design stable identifiers for events/evaluations, alert fingerprints, incidents, and notification idempotency.
3. Group signals properly by **tenant, dataset, rule/version, source partition, scope, and time**, without merging across permission boundaries or business impact.
4. Apply **consecutive-window thresholds, hysteresis, cooldowns, suppression, severity escalation, routing, acknowledgments, bounded silences, and controlled auto-resolution**.
5. Write PostgreSQL and Java 17 processing a golden dataset of **19 physical receipts, 16 logical evaluations, 5 opened incidents, and 2 resolved incidents**, reconciling denominator-aware metrics.
6. Design handling for **missing/unknown evaluations, watermarks, source completeness, late arrivals, out-of-order data, flapping**, and unready reference sources.
7. Measure **alert usefulness, dedup efficacy, false alert/noise rates, SLOs, incident aging, MTTA/MTTR**, and embed them in runbooks, audits, and regression tests.

## 2. Four Counting Layers That Must Stay Separate

### 2.1. From Receipt to Notification

```mermaid
flowchart TD
    A["Raw rule-result deliveries"] --> B["Validate schema, provenance, event identity"]
    B --> C{"Same event/version/payload?"}
    C -->|"Verified duplicate"| D["Suppress duplicate processing; count redelivery"]
    C -->|"Identity conflict"| E["Quarantine + data integrity incident"]
    C -->|"New evaluation"| F["Normalize scope, time, rule outcome"]
    F --> G["Compare manifest/reference and DQ coverage"]
    G --> H["BREACH / HEALTHY / UNKNOWN"]
    H --> I["Fingerprint and incident state machine"]
    I --> J{"Open, escalate, resolve or update?"}
    J -->|"Update only"| K["Evidence + metrics, no page"]
    J -->|"Transition"| L["Route, dedupe notification, deliver"]
    D --> M["Auditable receipts / ledger"]
    E --> M
    K --> M
    L --> M
```

A receipt may emit no new signal if it is a verified redelivery. A new `BREACH` signal may only update an **already open incident** without firing another page. An incident may send **`OPEN`**, **`ESCALATE`**, **`RESOLVED`**, and acknowledgment notifications per policy, yet must never replay infinitely on worker retries.

### 2.2. Keys and Scopes Examples

| Concept | Suggested Key | Constant Across Repeats? |
|---|---|---|
| Transport receipt | `(topic,partition,offset,attempt)` | No; each delivery can differ. |
| Logical evaluation | `(source,tenant,dataset,rule_id,rule_version,partition,window_start,window_end,source_snapshot_revision)` | Yes, when the exact same evaluation is resent. |
| Incident fingerprint | `(environment,source,tenant,dataset,rule_id,rule_version,partition,dimension/scope)` | Persists across windows while the same issue continues. |
| Incident occurrence ID | `fingerprint + open_generation` | Constant across one `OPEN→RESOLVED` cycle; advances on true recurrence. |
| Notification key | `(incident_occurrence_id,transition_type,revision)` | Yes; retrying one transition never duplicates side effects. |

**Never reuse one key for all four roles.** If the fingerprint includes `window_start`, every window creates a new incident and grouping breaks. If evaluation identity drops `window_start`, later valid windows collapse falsely as “transport duplicates”. If the fingerprint drops `tenant_id`, one tenant masks another and breaks access boundaries.

A rule changing versions may alter semantics or cutoffs. Including `rule_version` keeps v2 incidents distinct; when migrating/continuing between versions, maintain explicit linkage policies and audits rather than merging mismatched meanings automatically.

### 2.3. “Duplicates” Have Multiple Root Causes

| Phenomenon | Example | Handling |
|---|---|---|
| **Delivery duplicate** | Broker redelivers identical evaluation `EV-02`. | Deduplicate via identity+payload/version; track receipt count. |
| **Evaluation replay** | Same window/rule recomputed on the same source snapshot. | Idempotent upsert if equivalent; conflict if same revision differs in payload. |
| **Legitimate correction** | Window W1 re-evaluated on source snapshot revision v2. | New version/retraction/correction per contract; never drop as duplicate. |
| **Persistent breach** | Null rate 40%, 45%, 43% across three consecutive windows. | One open incident; update metrics/evidence, avoid repeat pages. |
| **Correlated failures** | One source outage turns many rules FAIL/NOT_EVALUATED. | Group under a parent incident while **keeping child signals/coverage**. |
| **Independent failures** | Same rule yet different tenant, partition, or source. | Never auto-merge when owners, impact, or isolation differ. |
| **Notification retry** | Pager API accepted request yet response timed out. | Outbox/inbox idempotency via stable operation ID. |

**Never equate fewer notifications with better data quality.** Dropping alerts by disabling rules, shrinking coverage, or discarding rows is a monitoring failure, not improvement.

## 3. Safe Grouping: Fingerprints, Scopes, and Root Causes

### 3.1. A Good Fingerprint Preserves Issue-Separating Dimensions

In the main example:

```text
environment
source_system
tenant_id
dataset_id
rule_id
rule_version
source_partition
```

Package these into a **structured tuple**, not naive string concatenation with `"|"` that collides when values contain delimiters. If hashing fingerprints for storage/transport, use **versioned canonical serialization** of the tuple (plus a collision-safe hash) while retaining original columns for investigation.

Some rules use scope `WHOLE_DATASET` rather than per-partition; for those, set the partition key to an **explicit scope constant**. Never leave arbitrary `NULL`s that lump unrelated unknown partitions together. Missing mandatory partition IDs should raise `INVALID_ENVELOPE/UNKNOWN_SCOPE` for owner triage.

### 3.2. Not All Signals Sharing a Root Cause Are Equal-Level Incidents

Suppose producer A stops sending to `orders`:

- Manifest completeness shows a deficit.
- Timeliness `lag_minutes` spikes.
- Validity checks lack inputs to evaluate.
- Consistency rules cannot run due to missing input/reference data.

You may open one **parent incident** `UPSTREAM_SOURCE_UNAVAILABLE` linking multiple **child signals** to prevent a pager storm. However:

1. Preserve each child signal and its coverage/evaluation status.
2. Never turn `NOT_EVALUATED` into `PASS` to hide errors.
3. Never mask an **independent** critical failure merely because it shares the dataset.
4. Record causal evidence before auto-correlating; while uncertain, mark links `SUSPECTED_CAUSE` and preserve independent triage.
5. Assign proper owners: source team fixes the outage, DQ team tracks missing results, consumer owners assess business impact.

**Correlation differs from deduplication:** two distinct rules are rarely one logical event; they merely share an underlying root cause.

### 3.3. Curb Cardinality Without Erasing Business Scope

Never key fingerprints by `record_id` for a null-rate monitor: one million bad rows would open one million incidents. Conversely, for a **suspicious single payment / critical record-specific defect** needing individual action, a record-level case/ticket key may be required.

Separate:

- **Raw rule failures / quarantined rows:** record-ID evidence.
- **Window-level quality metrics:** `invalid_n/assessed_n` by source/tenant/partition.
- **Incidents:** accountable issues with owners, thresholds, horizons, and actions.
- **Notifications:** state transitions delivered logically once.

For triage, incidents carry **counts + masked sample evidence refs**, keeping raw identifiers/PII out of pager payloads. Where field paths or dynamic map keys embed PII, redact or group them rather than embedding raw secrets into public dashboard fingerprints.

### 3.4. Severity and Routing Policies

Illustrative thresholds:

| Rule | `BREACH` When | Suggested Severity | Owner |
|---|---|---|---|
| `REQUIRED_CUSTOMER_ID` | `invalid_n/assessed_n ≥ 0.20` on valid population. | WARN if `<0.50`, CRITICAL if `≥0.50`. | Order/data source owner. |
| `SOURCE_LAG` | `lag_minutes > 15` per source and cutoff. | WARN for `>15` to `<60`; CRITICAL if `≥60`. | Pipeline / on-call. |
| `SOURCE_COVERAGE` | Expected IDs unverified past SLA. | CRITICAL/HOLD by impact. | Producer + DQ owner. |
| `RULE_EVALUATION_COVERAGE` | Rules fail to cover eligible population. | UNKNOWN/HOLD; optionally separate dependency incident. | Rule executor owner. |

**Never assume severity=0 from missing data**: zero arrived events does not mean null rate=0%. Severity accounts for **consumer impact, affected population, contracts, and duration**. Critical compliance/financial failures may open immediately **without waiting two windows**.

## 4. When Should an Alert Actually Be Sent?

### 4.1. Thresholds, Hysteresis, and States

A simple 5-minute window monitoring policy:

- **`OPEN`:** requires **two consecutive `BREACH` windows** on the same fingerprint while inactive/resolved.
- **`UPDATE`:** while `OPEN` and continuing `BREACH`, update counts/max/severity without re-sending identical OPEN pages every window.
- **`RESOLVE`:** requires **two consecutive `HEALTHY` windows** backed by complete source/evaluation coverage.
- **`UNKNOWN`:** insufficient data to prove `BREACH` or `HEALTHY`; **never auto-resolve** and never count toward healthy streaks.
- **`ESCALATE`:** severity rises above prior notified level or breaches critical SLO; fire a distinct notification per policy.

Two-window confirmation cuts false alarms from single spikes at the cost of **higher detection latency**. For critical losses—total source dropouts, financial errors, security, legal gates—policies may configure `open_after=1` or immediate paging. Tune per risk budget rather than applying two windows blindly everywhere.

### 4.2. Hysteresis Differs from Suppression

**Hysteresis** prevents `OPEN↔RESOLVED` flapping around thresholds—e.g., requiring two `BREACH` windows to open and two `HEALTHY` windows to close. **Suppression/silence** retains incidents/evidence while **muting notification delivery** for a bounded window/scope. They solve different problems.

Some systems use **dual thresholds** to prevent flapping, e.g.:

```text
open when null_rate >= 20%
consider healthy only when null_rate < 10%
```

or consecutive windows. Combining both works well if the **middle deadband** state (`NEUTRAL/HOLD`) is explicitly handled without arbitrary resets. This practice uses **one threshold + two consecutive windows** for transparent arithmetic.

### 4.3. Cooldowns, Silences, and Acknowledgments

| Mechanism | Purpose | Risk If Misused |
|---|---|---|
| **Cooldown** | Limits repeated notifications for one incident over a window. | Crude rules may drop genuine escalations or hide long outages. |
| **Scheduled silence** | Suppresses paging during maintenance with owner, scope, expiry. | Unbounded silences become silent monitoring outages. |
| **Acknowledge (ACK)** | Responder confirms receipt/ownership of alert. | ACK neither resolves the incident nor makes data PASS. |
| **Notification dedup** | Retrying the same transition emits no second alert. | Overly broad keys block valid escalations or resolutions. |
| **Routing/grouping** | Sends related issues to the right owner. | Merging unrelated tenants/sources muddies accountability. |
| **Rate limit/budget** | Caps notification volume per team/source. | Blindly dropping excess alerts silences critical incidents. |

Rate limiters must **prioritize severity, queue pending state, and preserve fallbacks/escalations**, never dropping evidence when budgets cap out. Silences require `reason, requested_by, approved_by, scope, starts_at, expires_at` plus safeguards against abuse (especially for CRITICAL alerts).

### 4.4. Zero-Data Windows Must Never Default to HEALTHY

Suppose window 10:15 observes **0 records**, yielding `invalid_n=0`. Dividing `0/0` into 0% could falsely auto-close an incident. Track instead:

```text
expected_manifest_count = 100
observed_count = 0
evaluation_coverage = 0/100 = 0%
null_rate = N/A (no assessed population)
source_presence = 0/100 = 0%
signal_status = UNKNOWN or SOURCE_COVERAGE_BREACH
```

**A rule emitting zero FAILs proves nothing** if the source or evaluator stopped running. Treat source presence and evaluation coverage as first-class signals.

## 5. Golden Dataset: 19 Receipts Yet Only 16 Logical Evaluations

We inspect **5-minute** windows across two synthetic sources, two tenants, and two datasets on `2026-12-09`. All windows in this baseline fixture hold **confirmed manifests/cutoffs** and **100% evaluated populations**. Zero `UNKNOWN` entries appear in the core fixture; later exercises inject `UNKNOWN` intentionally.

### 5.1. Illustrative Rules and Thresholds

| `rule_id` | Unit | `BREACH` | `HEALTHY` | Opening Severity |
|---|---|---|---|---|
| `REQUIRED_CUSTOMER_ID` | `invalid_n / assessed_n` | Rate ≥20% with `assessed_n>0` and full coverage. | Rate <20% with full coverage. | WARN if `<50%`, CRITICAL if `≥50%`. |
| `SOURCE_LAG` | Non-negative lag minutes | Lag `>15` min, verified metric. | Lag `≤15` min with valid source/coverage. | WARN if `<60` min, CRITICAL if `≥60`. |

Incident policy for both rules here: **2 consecutive `BREACH` windows to OPEN, 2 consecutive `HEALTHY` windows to RESOLVE**, with no repeated OPEN pages while open. Production accounts for SLAs, window finality, and critical-rule exceptions. All timestamps use **UTC**.

### 5.2. Sixteen Logical Evaluation Events

| Event | UTC Time | Tenant | Dataset | Source | Rule | Partition | Value | Verdict |
|---|---|---|---|---|---|---|---|---|
| E01 | 10:00 | A | orders | `ORDER_API` | `REQUIRED_CUSTOMER_ID` | P0 | 40/100 | `BREACH` |
| E02 | 10:05 | A | orders | `ORDER_API` | `REQUIRED_CUSTOMER_ID` | P0 | 45/100 | `BREACH` |
| E03 | 10:10 | A | orders | `ORDER_API` | `REQUIRED_CUSTOMER_ID` | P0 | 43/100 | `BREACH` |
| E04 | 10:15 | A | orders | `ORDER_API` | `REQUIRED_CUSTOMER_ID` | P0 | 2/100 | `HEALTHY` |
| E05 | 10:20 | A | orders | `ORDER_API` | `REQUIRED_CUSTOMER_ID` | P0 | 1/100 | `HEALTHY` |
| E06 | 10:25 | A | orders | `ORDER_API` | `REQUIRED_CUSTOMER_ID` | P0 | 0/100 | `HEALTHY` |
| E07 | 10:00 | A | orders | `ORDER_API` | `SOURCE_LAG` | P0 | 25 min | `BREACH` |
| E08 | 10:05 | A | orders | `ORDER_API` | `SOURCE_LAG` | P0 | 32 min | `BREACH` |
| E09 | 10:10 | A | orders | `ORDER_API` | `SOURCE_LAG` | P0 | 5 min | `HEALTHY` |
| E10 | 10:15 | A | orders | `ORDER_API` | `SOURCE_LAG` | P0 | 4 min | `HEALTHY` |
| E11 | 10:00 | A | orders | `ORDER_API` | `REQUIRED_CUSTOMER_ID` | P1 | 60/100 | `BREACH` |
| E12 | 10:05 | A | orders | `ORDER_API` | `REQUIRED_CUSTOMER_ID` | P1 | 65/100 | `BREACH` |
| E13 | 10:00 | B | orders | `ORDER_API` | `REQUIRED_CUSTOMER_ID` | P0 | 50/100 | `BREACH` |
| E14 | 10:05 | B | orders | `ORDER_API` | `REQUIRED_CUSTOMER_ID` | P0 | 55/100 | `BREACH` |
| E15 | 10:00 | A | customers | `CRM_SYNC` | `REQUIRED_CUSTOMER_ID` | P0 | 50/100 | `BREACH` |
| E16 | 10:05 | A | customers | `CRM_SYNC` | `REQUIRED_CUSTOMER_ID` | P0 | 55/100 | `BREACH` |

All records share `rule_version=v1`, `environment=training`, `source_event_version=v1`, stable `event_id`s, and verifiable payload digests. In SQL CTEs below, `E01..E16` act as fixture-internal `event_id`s.

### 5.3. Three Identical Physical Redeliveries

Transport redelivers:

```text
receipt-17 -> E01 (exact same event/version/payload)
receipt-18 -> E08 (exact same event/version/payload)
receipt-19 -> E14 (exact same event/version/payload)
```

Therefore:

\[
\mathrm{PhysicalReceipts}=16+3=19,\quad
\mathrm{DistinctEvaluations}=16.
\]

\[
\mathrm{VerifiedRedeliverySurplus}=19-16=3.
\]

These three redeliveries **must never increment** breach streaks, open extra incidents, or trigger duplicate pages. If the same `event_id/version` carries a differing payload, **block as an identity conflict** rather than letting latest timestamp win silently.

### 5.4. Five Fingerprints, Five Incident Openings

Excluding `window_start` from the incident fingerprint while **preserving source/tenant/dataset/rule/partition** produces five groups:

| Incident Group | Logical Events | State Machine Result | Final State |
|---|---|---|---|
| G1 — A/orders/ORDER_API/REQUIRED_CUSTOMER_ID/P0 | E01–E06 | OPEN at **10:05 (E02)**; RESOLVED at **10:20 (E05)**. | `RESOLVED` |
| G2 — A/orders/ORDER_API/SOURCE_LAG/P0 | E07–E10 | OPEN at **10:05 (E08)**; RESOLVED at **10:15 (E10)**. | `RESOLVED` |
| G3 — A/orders/ORDER_API/REQUIRED_CUSTOMER_ID/P1 | E11–E12 | OPEN at **10:05 (E12)**. | `OPEN` |
| G4 — B/orders/ORDER_API/REQUIRED_CUSTOMER_ID/P0 | E13–E14 | OPEN at **10:05 (E14)**. | `OPEN` |
| G5 — A/customers/CRM_SYNC/REQUIRED_CUSTOMER_ID/P0 | E15–E16 | OPEN at **10:05 (E16)**. | `OPEN` |

Summary totals:

```text
raw physical receipts                19
verified redelivery receipts         3
distinct logical evaluations        16
logical BREACH results              11
logical HEALTHY results              5
raw BREACH receipts                 14 (11 + 3 retries)
distinct incident fingerprints       5
OPEN transition notifications        5
RESOLVED transition notifications    2
total meaningful transitions         7
OPEN incidents at end                3
RESOLVED incidents at end            2
evaluation identity conflicts        0
```

A *naive* system paging **every physical `BREACH` receipt** sends **14 breach pages**. Under hysteresis/dedup, only **5 `OPEN` notifications** fire for five issues; ongoing breaches update evidence only. Two **`RESOLVED` notifications** also fire appropriately when two incidents recover, totaling **7 transitions**. Never call `14−7` a consistent “breach-page reduction”, because 7 mixes **two distinct notification types**.

Measuring OPEN-page reduction specifically against **raw breach pages**:

\[
\mathrm{OpenPageReduction}=\frac{14-5}{14}
=\frac{9}{14}\approx64.29\%.
\]

This metric measures **notification strategy on sample data**—never claim real production incidents dropped 64.29%. Upstream defects remain present even when pagers ring less.

### 5.5. Common Calculation Pitfalls

1. **E03** is G1's third `BREACH`, yet must not re-open G1 since G1 is already `OPEN`.
2. **E04** is the first `HEALTHY` after `BREACH`—**not yet `RESOLVED`**.
3. **E05** is the second `HEALTHY`, triggering G1 `RESOLVED`. **E06** remains `HEALTHY` with no new notification.
4. **E09** is only G2's first `HEALTHY`; **E10** triggers G2 `RESOLVED`.
5. **G3/G4/G5** do not auto-close merely because fixture data stops at 10:05. They stay `OPEN` until two valid `HEALTHY` windows arrive or owners act per policy.
6. **G3 tenant A partition P1** must never merge into G1 tenant A partition P0. **G4 tenant B** must never merge into tenant A.
7. **G5 customers/`CRM_SYNC`** must never merge into `orders/ORDER_API` merely because `rule_id` matches.
8. **Receipt-18 repeating E08** is not a new 10:10 `BREACH` window and must never set `streak=3`.

## 6. Auditable Incident States, Severities, and Notifications

### 6.1. Lifecycle State Diagram

```mermaid
stateDiagram-v2
    [*] --> INACTIVE
    INACTIVE --> PENDING_OPEN: first BREACH
    PENDING_OPEN --> OPEN: second consecutive BREACH
    PENDING_OPEN --> INACTIVE: HEALTHY before threshold
    OPEN --> OPEN: BREACH continuation or evidence update
    OPEN --> PENDING_RESOLVE: first HEALTHY
    PENDING_RESOLVE --> RESOLVED: second consecutive HEALTHY
    PENDING_RESOLVE --> OPEN: new BREACH
    RESOLVED --> PENDING_OPEN: new BREACH occurrence
    OPEN --> OPEN: UNKNOWN / hold, keep state
    PENDING_RESOLVE --> PENDING_RESOLVE: UNKNOWN / no false close
```

This diagram shows the lesson's **simplified state machine**. Production adds `ACKNOWLEDGED`, `SILENCED`, `ESCALATED`, `BLOCKED`, `CLOSED_BY_OPERATOR`, yet operational handshakes **never replace rule outcomes**. An acknowledged incident remains `OPEN` requiring remediation.

### 6.2. Reopening After RESOLVED

If G1 reaches `RESOLVED` at 10:20, and then 10:30 and 10:35 emit two full consecutive `BREACH`es, create a **new incident occurrence** (`generation 2`) sharing the fingerprint. Never “permanently lock” a fingerprint merely because it fired yesterday. Keep both scopes clear:

```text
fingerprint         = same source/tenant/dataset/rule/partition
incident occurrence = fingerprint + open_generation
```

All generation-1 updates/retries map back to generation 1; only qualifying breaches after `RESOLVED` create generation 2.

### 6.3. Flapping and Streak Resets

Consider `BREACH, BREACH, HEALTHY, BREACH, BREACH`. Once the incident opens on the second item, one lone `HEALTHY` **cannot close it**; the final two `BREACH`es merely sustain `OPEN` without re-sending `OPEN`. Naive code firing `OPEN` whenever a `BREACH` streak hits `>=2` **without checking current incident state** sends duplicate `OPEN` pages. Thus SQL streak queries must carry a **stateful incident lifecycle** or proper recursive checks; Section 8's Java state machine illustrates this directly.

For **`UNKNOWN`**, specify an explicit rule: stay `OPEN`, never increment healthy streaks, and either reset streaks or pause deadlines based on source coverage. Section 8 **resets healthy streaks** on `UNKNOWN` because continuous recovery proof is broken.

### 6.4. Severity Escalations Sit Outside Routine Cooldowns

Suppose a `WARN` incident is `OPEN`, and null rate climbs from 40% to 80% in a completed window. Trigger **`ESCALATE`** to `CRITICAL` per policy, bypassing suppression intended only for repeated `WARN` notifications. Never open a second incident on the same fingerprint solely because severity changed. If severity later drops back to `WARN` while still `BREACH`, handle downgrades via dedicated notification policy without auto-resolving.

If apparent severity comes from a window missing 70% of expected events, never advertise “null rate is only 10%” as recovery proof. Coverage gates take precedence over resolution or downgrades.

### 6.5. Notification Idempotency and Delivery States

Recommended design:

```text
notification_operation_id:
  (incident_occurrence_id, transition_type, transition_revision)

outbox states:
  PENDING -> DELIVERING -> CONFIRMED
                         -> RETRYABLE_ERROR
                         -> DEAD_LETTER / MANUAL_REVIEW
```

A publisher can crash **after the pager receives a request yet before outbox commits `CONFIRMED`**. On retry, receivers must recognize the **same operation ID** to suppress duplicates. Where receivers lack idempotency, build controlled adapters/inboxes, reconcile, and state guarantees honestly rather than promising impossible network-wide exactly-once delivery.

### 6.6. ACK and Silence Never Change DQ Rule Outcomes

Example G3 `OPEN/CRITICAL`:

```text
rule_outcome: BREACH
incident_lifecycle: OPEN
ack_status: ACKNOWLEDGED_BY_OWNER
notification_status: SILENCED_UNTIL_11:00
data_release_gate: HOLD
```

Never flip `rule_outcome=PASS` merely because on-call ACKed or silenced alerts. Once silence expires with the issue ongoing, routing resumes or escalates per policy while preserving full evidence.

## 7. PostgreSQL: Deduplication, Fingerprinting, and Window State Machine

This example uses PostgreSQL syntax (`WITH RECURSIVE`, `VALUES`) without creating tables or touching production. It explicitly enforces **two key scopes**: event identity for redelivery dedup and incident fingerprint for cross-window grouping. Metrics score only when values and denominators are valid; here every fingerprint holds **one final evaluation per window**.

### 7.1. Complete Self-Contained Query

```sql
WITH RECURSIVE
base(
    event_id,environment,source_system,tenant_id,dataset_id,
    rule_id,rule_version,source_partition,window_start,
    invalid_n,assessed_n,lag_minutes,source_event_version
) AS (
    VALUES
    ('E01'::text,'training'::text,'ORDER_API'::text,'A'::text,
     'orders'::text,'REQUIRED_CUSTOMER_ID'::text,'v1'::text,
     'P0'::text,TIMESTAMPTZ '2026-12-09 10:00:00+00',
     40::bigint,100::bigint,NULL::numeric,'v1'::text),
    ('E02','training','ORDER_API','A','orders',
     'REQUIRED_CUSTOMER_ID','v1','P0',
     '2026-12-09 10:05:00+00',45,100,NULL,'v1'),
    ('E03','training','ORDER_API','A','orders',
     'REQUIRED_CUSTOMER_ID','v1','P0',
     '2026-12-09 10:10:00+00',43,100,NULL,'v1'),
    ('E04','training','ORDER_API','A','orders',
     'REQUIRED_CUSTOMER_ID','v1','P0',
     '2026-12-09 10:15:00+00',2,100,NULL,'v1'),
    ('E05','training','ORDER_API','A','orders',
     'REQUIRED_CUSTOMER_ID','v1','P0',
     '2026-12-09 10:20:00+00',1,100,NULL,'v1'),
    ('E06','training','ORDER_API','A','orders',
     'REQUIRED_CUSTOMER_ID','v1','P0',
     '2026-12-09 10:25:00+00',0,100,NULL,'v1'),
    ('E07','training','ORDER_API','A','orders',
     'SOURCE_LAG','v1','P0',
     '2026-12-09 10:00:00+00',NULL,NULL,25,'v1'),
    ('E08','training','ORDER_API','A','orders',
     'SOURCE_LAG','v1','P0',
     '2026-12-09 10:05:00+00',NULL,NULL,32,'v1'),
    ('E09','training','ORDER_API','A','orders',
     'SOURCE_LAG','v1','P0',
     '2026-12-09 10:10:00+00',NULL,NULL,5,'v1'),
    ('E10','training','ORDER_API','A','orders',
     'SOURCE_LAG','v1','P0',
     '2026-12-09 10:15:00+00',NULL,NULL,4,'v1'),
    ('E11','training','ORDER_API','A','orders',
     'REQUIRED_CUSTOMER_ID','v1','P1',
     '2026-12-09 10:00:00+00',60,100,NULL,'v1'),
    ('E12','training','ORDER_API','A','orders',
     'REQUIRED_CUSTOMER_ID','v1','P1',
     '2026-12-09 10:05:00+00',65,100,NULL,'v1'),
    ('E13','training','ORDER_API','B','orders',
     'REQUIRED_CUSTOMER_ID','v1','P0',
     '2026-12-09 10:00:00+00',50,100,NULL,'v1'),
    ('E14','training','ORDER_API','B','orders',
     'REQUIRED_CUSTOMER_ID','v1','P0',
     '2026-12-09 10:05:00+00',55,100,NULL,'v1'),
    ('E15','training','CRM_SYNC','A','customers',
     'REQUIRED_CUSTOMER_ID','v1','P0',
     '2026-12-09 10:00:00+00',50,100,NULL,'v1'),
    ('E16','training','CRM_SYNC','A','customers',
     'REQUIRED_CUSTOMER_ID','v1','P0',
     '2026-12-09 10:05:00+00',55,100,NULL,'v1')
),
raw_receipts AS (
    SELECT 'original-' || event_id AS receipt_id, b.*
    FROM base AS b
    UNION ALL
    SELECT 'redelivery-' || event_id AS receipt_id, b.*
    FROM base AS b
    WHERE event_id IN ('E01','E08','E14')
),
identity_profile AS (
    SELECT
        event_id,
        COUNT(*) AS receipt_count,
        COUNT(DISTINCT ROW(
            environment,source_system,tenant_id,dataset_id,
            rule_id,rule_version,source_partition,window_start,
            invalid_n,assessed_n,lag_minutes,source_event_version
        )) AS payload_variants
    FROM raw_receipts
    GROUP BY event_id
),
numbered_receipts AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY r.event_id
            ORDER BY r.receipt_id
        ) AS receipt_rank
    FROM raw_receipts AS r
),
canonical_evaluations AS (
    SELECT r.*
    FROM numbered_receipts AS r
    JOIN identity_profile AS p USING(event_id)
    WHERE r.receipt_rank=1 AND p.payload_variants=1
),
scoped_evaluations AS (
    SELECT
        c.*,
        jsonb_build_array(
            c.environment,c.source_system,c.tenant_id,c.dataset_id,
            c.rule_id,c.rule_version,c.source_partition
        )::text AS incident_fingerprint
    FROM canonical_evaluations AS c
),
signals AS (
    SELECT
        s.*,
        CASE
            WHEN rule_id='REQUIRED_CUSTOMER_ID'
             AND assessed_n>0
             AND invalid_n BETWEEN 0 AND assessed_n
             AND invalid_n::numeric/NULLIF(assessed_n,0) >= 0.20
                THEN 'BREACH'
            WHEN rule_id='REQUIRED_CUSTOMER_ID'
             AND assessed_n>0
             AND invalid_n BETWEEN 0 AND assessed_n
                THEN 'HEALTHY'
            WHEN rule_id='SOURCE_LAG'
             AND lag_minutes>=0
             AND lag_minutes>15
                THEN 'BREACH'
            WHEN rule_id='SOURCE_LAG'
             AND lag_minutes>=0
                THEN 'HEALTHY'
            ELSE 'UNKNOWN'
        END AS signal_status,
        CASE
            WHEN rule_id='REQUIRED_CUSTOMER_ID'
              AND assessed_n>0 AND invalid_n BETWEEN 0 AND assessed_n
              AND invalid_n::numeric/NULLIF(assessed_n,0)>=0.50
                THEN 'CRITICAL'
            WHEN rule_id='SOURCE_LAG' AND lag_minutes>=60
                THEN 'CRITICAL'
            ELSE 'WARN'
        END AS observed_severity
    FROM scoped_evaluations AS s
),
ordered_signals AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY incident_fingerprint
            ORDER BY window_start,event_id
        ) AS seq
    FROM signals AS s
),
incident_walk AS (
    -- First row per fingerprint starts with streak 1.
    SELECT
        o.incident_fingerprint,o.event_id,o.window_start,
        o.signal_status,o.observed_severity,o.seq,
        CASE WHEN o.signal_status='BREACH'
             THEN 1 ELSE 0 END::integer AS breach_streak,
        CASE WHEN o.signal_status='HEALTHY'
             THEN 1 ELSE 0 END::integer AS healthy_streak,
        'INACTIVE'::text AS incident_state,
        0::bigint AS incident_generation,
        NULL::text AS transition
    FROM ordered_signals AS o
    WHERE o.seq=1

    UNION ALL

    SELECT
        o.incident_fingerprint,o.event_id,o.window_start,
        o.signal_status,o.observed_severity,o.seq,
        ns.breach_streak,ns.healthy_streak,
        CASE
            WHEN p.incident_state<>'OPEN'
              AND o.signal_status='BREACH'
              AND ns.breach_streak>=2
                THEN 'OPEN'
            WHEN p.incident_state='OPEN'
              AND o.signal_status='HEALTHY'
              AND ns.healthy_streak>=2
                THEN 'RESOLVED'
            ELSE p.incident_state
        END AS incident_state,
        CASE
            WHEN p.incident_state<>'OPEN'
              AND o.signal_status='BREACH'
              AND ns.breach_streak>=2
                THEN p.incident_generation+1
            ELSE p.incident_generation
        END AS incident_generation,
        CASE
            WHEN p.incident_state<>'OPEN'
              AND o.signal_status='BREACH'
              AND ns.breach_streak>=2
                THEN 'OPEN'
            WHEN p.incident_state='OPEN'
              AND o.signal_status='HEALTHY'
              AND ns.healthy_streak>=2
                THEN 'RESOLVED'
            ELSE NULL::text
        END AS transition
    FROM incident_walk AS p
    JOIN ordered_signals AS o
      ON o.incident_fingerprint=p.incident_fingerprint
     AND o.seq=p.seq+1
    CROSS JOIN LATERAL (
        SELECT
            CASE WHEN o.signal_status='BREACH'
                 THEN CASE WHEN p.signal_status='BREACH'
                           THEN p.breach_streak+1 ELSE 1 END
                 ELSE 0 END::integer AS breach_streak,
            CASE WHEN o.signal_status='HEALTHY'
                 THEN CASE WHEN p.signal_status='HEALTHY'
                           THEN p.healthy_streak+1 ELSE 1 END
                 ELSE 0 END::integer AS healthy_streak
    ) AS ns
),
latest_by_fingerprint AS (
    SELECT DISTINCT ON (incident_fingerprint)
        incident_fingerprint,incident_state
    FROM incident_walk
    ORDER BY incident_fingerprint,seq DESC
),
stats AS (
    SELECT
        (SELECT COUNT(*) FROM raw_receipts) AS physical_receipts,
        (SELECT COUNT(*) FROM canonical_evaluations)
            AS logical_evaluations,
        (SELECT COALESCE(
            SUM(receipt_count-1) FILTER (WHERE payload_variants=1),
            0::numeric
         ) FROM identity_profile) AS verified_redelivery_surplus,
        (SELECT COUNT(*) FROM identity_profile
         WHERE payload_variants>1) AS identity_conflict_ids,
        (SELECT COUNT(DISTINCT incident_fingerprint)
         FROM ordered_signals) AS incident_fingerprints,
        (SELECT COUNT(*) FROM incident_walk
         WHERE signal_status='BREACH') AS logical_breaches,
        (SELECT COUNT(*) FROM incident_walk
         WHERE signal_status='HEALTHY') AS logical_healthy,
        (SELECT COUNT(*) FROM incident_walk
         WHERE transition='OPEN') AS open_notifications,
        (SELECT COUNT(*) FROM incident_walk
         WHERE transition='RESOLVED') AS resolved_notifications,
        (SELECT COUNT(*) FROM latest_by_fingerprint
         WHERE incident_state='OPEN') AS open_at_end
)
SELECT
    o.event_id,o.window_start,
    o.source_system,o.tenant_id,o.dataset_id,
    o.rule_id,o.source_partition,
    w.signal_status,w.breach_streak,w.healthy_streak,
    w.incident_state,w.incident_generation,w.transition,
    st.physical_receipts,st.logical_evaluations,
    st.verified_redelivery_surplus,st.identity_conflict_ids,
    st.incident_fingerprints,st.logical_breaches,st.logical_healthy,
    st.open_notifications,st.resolved_notifications,st.open_at_end
FROM incident_walk AS w
JOIN ordered_signals AS o
  ON o.incident_fingerprint=w.incident_fingerprint
 AND o.event_id=w.event_id
CROSS JOIN stats AS st
ORDER BY o.event_id;
```

### 7.2. Interpreting Results Correctly

The query returns **16 rows** (one per logical evaluation) after deduplicating the three physical redeliveries. Run-wide `stats` columns **repeat on every row**; never SUM them when recounting receipts.

| Event | Signal | Breach Streak | Healthy Streak | Incident State | Transition |
|---|---|---:|---:|---|---|
| E01 | BREACH | 1 | 0 | INACTIVE | *NULL* |
| E02 | BREACH | 2 | 0 | OPEN | **OPEN** |
| E03 | BREACH | 3 | 0 | OPEN | *NULL* |
| E04 | HEALTHY | 0 | 1 | OPEN | *NULL* |
| E05 | HEALTHY | 0 | 2 | RESOLVED | **RESOLVED** |
| E06 | HEALTHY | 0 | 3 | RESOLVED | *NULL* |
| E07 | BREACH | 1 | 0 | INACTIVE | *NULL* |
| E08 | BREACH | 2 | 0 | OPEN | **OPEN** |
| E09 | HEALTHY | 0 | 1 | OPEN | *NULL* |
| E10 | HEALTHY | 0 | 2 | RESOLVED | **RESOLVED** |
| E11 | BREACH | 1 | 0 | INACTIVE | *NULL* |
| E12 | BREACH | 2 | 0 | OPEN | **OPEN** |
| E13 | BREACH | 1 | 0 | INACTIVE | *NULL* |
| E14 | BREACH | 2 | 0 | OPEN | **OPEN** |
| E15 | BREACH | 1 | 0 | INACTIVE | *NULL* |
| E16 | BREACH | 2 | 0 | OPEN | **OPEN** |

Stats repeated across all 16 rows must equal:

```text
physical_receipts=19
logical_evaluations=16
verified_redelivery_surplus=3
identity_conflict_ids=0
incident_fingerprints=5
logical_breaches=11
logical_healthy=5
open_notifications=5
resolved_notifications=2
open_at_end=3
```

### 7.3. Why Never Apply Naive `SELECT DISTINCT`?

Running:

```sql
SELECT DISTINCT rule_id,source_partition
FROM raw_monitoring_events;
```

erases tenant, dataset, source, and window, wiping out valid independent incidents sharing a rule name and partition. Worse, `SELECT DISTINCT` ignores events carrying **identical IDs with conflicting payloads**. The right flow:

1. Scope identity to real `source, tenant, event_id, event_version`.
2. Verify payload equivalence (canonical digest + metadata/rule version) before deduplicating.
3. Retain **one** canonical evaluation once verified.
4. If the same ID/version holds differing payload variants, raise `IDENTITY_CONFLICT` rather than picking arbitrarily.
5. If a new revision arrives for the same window, apply **monotonic latest revision/retraction semantics** before updating incident state.

The lesson's `identity_profile` CTE uses `event_id` alone because **the fixture guarantees global uniqueness**. Production must include source/tenant/version in the key; if `event_id` collides across tenants, `PARTITION BY event_id` drops real data.

### 7.4. Role of Fingerprint in the SQL Query

`jsonb_build_array(...)::text` packs ordered fields into an unambiguous representation for this example. Avoid naive `source || '|' || tenant || '|' || dataset` if any value can contain `|` and collide. Production stores composite columns alongside a `fingerprint_hash` computed via **versioned canonical serialization**.

Fingerprints **exclude `window_start`** so consecutive outcomes for one issue link over time. Meanwhile **evaluation identity** retains `window_start` so valid subsequent windows never collapse as duplicates.

### 7.5. Preconditions of the Recursive State Machine

The query assumes:

- One **final** logical evaluation per fingerprint/window in the dataset.
- Ordered windows with zero gaps; `seq+1` represents **adjacent 5-minute windows in the fixture**, no skips.
- Sufficient source coverage, reference readiness, and assessments for `BREACH`/`HEALTHY` to hold meaning.
- No late event revisions arriving after state hits the sink.
- `open_after=2` and `resolve_after=2` across all sample rules.

If 10:05 is missing, 10:00 and 10:10 still get consecutive `seq` numbers **even though they are not adjacent windows**. Production requires an **expected time grid**, watermark/manifest cutoffs, explicit `UNKNOWN` slots, and protection against counting two breaches 10 minutes apart as consecutive 5-minute windows. Likewise avoid re-running recursive queries over full history and **re-inserting every `OPEN`**: use versioned/idempotent notification sinks with retraction/replacement for late corrections.

### 7.6. Detecting Gaps Before Incrementing Consecutive Counters

One check for skipped windows:

```sql
-- Illustrative query on an assumed table with matching source columns.
-- Each row is already canonical per (fingerprint, window_start).
WITH ordered AS (
    SELECT
        fingerprint,window_start,
        LAG(window_start) OVER (
            PARTITION BY fingerprint
            ORDER BY window_start
        ) AS prior_window
    FROM dq_canonical_window_evaluations
    WHERE evaluation_run_id=:run_id
)
SELECT fingerprint,prior_window,window_start
FROM ordered
WHERE prior_window IS NOT NULL
  AND window_start-prior_window<>INTERVAL '5 minutes';
```

**Limitation:** this query catches gaps **between two present rows only**. It misses an entire **dataset/fingerprint disappearing** before the first or after the last window, and does not prove manifest completeness. Reconcile against expected windows/partitions independently to emit `SOURCE_COVERAGE_BREACH` or `NOT_EVALUATED` when data goes missing.

### 7.7. Never Equate Missing Measurements with HEALTHY

If `assessed_n=NULL` or `assessed_n=0` in the null rule, the `signals` CTE returns **`UNKNOWN`**, never computing 0%. If `invalid_n>assessed_n`, it returns `UNKNOWN` due to invalid counts, triggering upstream audit. Negative or NULL `lag_minutes` likewise never returns `HEALTHY`. In production, attach validators emitting `INVALID_METRIC_ENVELOPE` and coverage incidents; lacking evidence, **never resolve**.

### 7.8. Aggregating Incidents from Ledger History Instead of Raw Events

For owner/tenant dashboards, query current projections or deduplicated incident transitions:

```sql
-- Tables here represent an illustrative production contract.
-- Counts latest incident occurrences only, never multiplied by signals.
SELECT
    tenant_id,source_system,dataset_id,
    COUNT(*) FILTER (
        WHERE lifecycle='OPEN'
    ) AS open_incident_n,
    COUNT(*) FILTER (
        WHERE lifecycle='RESOLVED'
    ) AS resolved_incident_n
FROM dq_incident_current
WHERE environment=:environment
GROUP BY tenant_id,source_system,dataset_id;
```

To count **historical incident occurrences**, query the transitions/occurrences table keyed by `fingerprint+generation`; the current projection tracks latest status only and can obscure past reopenings. Never join incidents to raw signals and run `COUNT(*)` without `DISTINCT incident_occurrence_id`.

## 8. Java 17: Signal Aggregation and Stateful Incident Control

This Java example runs on **pure JDK 17** with zero brokers or frameworks. It implements:

1. Ingesting 19 receipts, verifying identical `event_id`s share identical evaluation payloads, and removing 3 redeliveries.
2. Grouping canonical evaluations by **typed fingerprint tuple** rather than ambiguous string concatenation.
3. Sorting windows chronologically and **blocking gaps** in 5-minute fixtures rather than treating skipped windows as adjacent.
4. Mapping metrics to `BREACH`/`HEALTHY`/`UNKNOWN`.
5. Opening incidents after two consecutive `BREACH`es and closing after two consecutive `HEALTHY` windows.
6. Suppressing re-`OPEN` while already `OPEN`; holding `UNKNOWN` without auto-resolving.
7. Emitting `OPEN`/`RESOLVED`/`ESCALATE` transitions with keyed notification IDs matching golden totals.

**Model limits:** sample rule results are already finalized, source coverage is complete, event IDs are globally unique within the fixture, one rule outcome per fingerprint/window, and no correction revisions or external side effects occur. Production requires durable state/checkpoints, outboxes/inboxes, source/tenant/version-scoped event IDs, timezones, and manifest/incident reconciliation.

### 8.1. Standalone `QualityAlertDemo.java` Class

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class QualityAlertDemo {
    private static final Instant ORIGIN =
        Instant.parse("2026-12-09T10:00:00Z");
    private static final long WINDOW_SECONDS = 300L;
    private static final String NULL_RULE =
        "REQUIRED_CUSTOMER_ID";
    private static final String LAG_RULE = "SOURCE_LAG";

    public enum Signal { BREACH, HEALTHY, UNKNOWN }
    public enum Severity { WARN, CRITICAL }
    public enum Kind { OPEN, RESOLVED, ESCALATE }

    public record Evaluation(
        String eventId,
        String environment,
        String sourceSystem,
        String tenantId,
        String datasetId,
        String ruleId,
        String ruleVersion,
        String sourcePartition,
        Instant windowStart,
        Integer invalidN,
        Integer assessedN,
        Integer lagMinutes,
        String sourceEventVersion
    ) {}

    public record Receipt(String receiptId, Evaluation evaluation) {}

    public record Fingerprint(
        String environment,
        String sourceSystem,
        String tenantId,
        String datasetId,
        String ruleId,
        String ruleVersion,
        String sourcePartition
    ) {}

    public record NotificationKey(
        Fingerprint fingerprint,
        long incidentGeneration,
        Kind transitionKind,
        int transitionRevision
    ) {}

    public record Transition(
        String triggeringEventId,
        Instant windowStart,
        NotificationKey notificationKey,
        Severity severity
    ) {}

    public record Report(
        int physicalReceipts,
        int verifiedRedeliveryReceipts,
        int distinctLogicalEvaluations,
        int logicalBreaches,
        int logicalHealthy,
        int distinctIncidentFingerprints,
        int openNotifications,
        int resolvedNotifications,
        int escalations,
        int openIncidentsAtEnd,
        List<Transition> transitions
    ) {}

    private static final class IncidentState {
        int breachStreak = 0;
        int healthyStreak = 0;
        boolean open = false;
        long generation = 0L;
        Severity highestNotifiedSeverity = Severity.WARN;
    }

    private QualityAlertDemo() {}

    private static Evaluation checked(Evaluation e) {
        Objects.requireNonNull(e);
        if (e.eventId() == null || e.eventId().isBlank()
            || e.environment() == null
            || e.sourceSystem() == null
            || e.tenantId() == null
            || e.datasetId() == null
            || e.ruleId() == null
            || e.ruleVersion() == null
            || e.sourcePartition() == null
            || e.windowStart() == null
            || e.sourceEventVersion() == null) {
            throw new IllegalArgumentException(
                "INVALID_EVALUATION_ENVELOPE");
        }
        if (!e.windowStart().equals(
            ORIGIN.plusSeconds(
                Math.floorDiv(
                    e.windowStart().getEpochSecond()
                      - ORIGIN.getEpochSecond(),
                    WINDOW_SECONDS
                ) * WINDOW_SECONDS))) {
            throw new IllegalArgumentException(
                "WINDOW_NOT_ALIGNED_TO_5_MINUTES");
        }
        return e;
    }

    private static Fingerprint fingerprint(Evaluation e) {
        return new Fingerprint(
            e.environment(),e.sourceSystem(),e.tenantId(),
            e.datasetId(),e.ruleId(),e.ruleVersion(),
            e.sourcePartition());
    }

    private static Signal status(Evaluation e) {
        if (NULL_RULE.equals(e.ruleId())) {
            if (e.invalidN() == null || e.assessedN() == null
                || e.assessedN() <= 0 || e.invalidN() < 0
                || e.invalidN() > e.assessedN()) {
                return Signal.UNKNOWN;
            }
            // Integer cross-product comparison avoids floating-point drift.
            return 5L * e.invalidN() >= e.assessedN()
                ? Signal.BREACH : Signal.HEALTHY;
        }
        if (LAG_RULE.equals(e.ruleId())) {
            if (e.lagMinutes() == null || e.lagMinutes() < 0) {
                return Signal.UNKNOWN;
            }
            return e.lagMinutes() > 15
                ? Signal.BREACH : Signal.HEALTHY;
        }
        return Signal.UNKNOWN;
    }

    private static Severity severity(Evaluation e) {
        if (NULL_RULE.equals(e.ruleId())
            && e.invalidN() != null && e.assessedN() != null
            && e.assessedN() > 0
            && 2L * e.invalidN() >= e.assessedN()) {
            return Severity.CRITICAL;
        }
        if (LAG_RULE.equals(e.ruleId())
            && e.lagMinutes() != null && e.lagMinutes() >= 60) {
            return Severity.CRITICAL;
        }
        return Severity.WARN;
    }

    private static void emit(
        List<Transition> out,
        Set<NotificationKey> emittedKeys,
        Fingerprint key,
        IncidentState state,
        Evaluation event,
        Kind kind,
        Severity level
    ) {
        // Demo emits at most once per transition kind per occurrence.
        // Production supports versioned escalation revisions.
        NotificationKey id = new NotificationKey(
            key,state.generation,kind,1);
        if (emittedKeys.add(id)) {
            out.add(new Transition(
                event.eventId(),event.windowStart(),id,level));
        }
    }

    public static Report process(List<Receipt> raw) {
        Objects.requireNonNull(raw);
        Map<String,Evaluation> canonical = new HashMap<>();
        Set<String> receiptIds = new HashSet<>();
        int verifiedRedeliveries = 0;

        for (Receipt receipt : raw) {
            Objects.requireNonNull(receipt);
            if (!receiptIds.add(receipt.receiptId())) {
                throw new IllegalStateException(
                    "DUPLICATE_RECEIPT_ID");
            }
            Evaluation e = checked(receipt.evaluation());
            Evaluation prior = canonical.putIfAbsent(
                e.eventId(),e);
            if (prior != null) {
                // Equality checks source scope, window,
                // values, and rule/version—not just event ID.
                if (!prior.equals(e)) {
                    throw new IllegalStateException(
                        "IDENTITY_PAYLOAD_CONFLICT: " + e.eventId());
                }
                verifiedRedeliveries++;
            }
        }

        Map<Fingerprint,List<Evaluation>> groups = new HashMap<>();
        int breachCount = 0;
        int healthyCount = 0;
        for (Evaluation e : canonical.values()) {
            groups.computeIfAbsent(
                fingerprint(e),ignored -> new ArrayList<>()).add(e);
            switch (status(e)) {
                case BREACH -> breachCount++;
                case HEALTHY -> healthyCount++;
                case UNKNOWN -> { /* no fabricated healthy */ }
            }
        }

        List<Transition> transitions = new ArrayList<>();
        Set<NotificationKey> emittedKeys = new HashSet<>();
        int openAtEnd = 0;

        for (var group : groups.entrySet()) {
            Fingerprint key = group.getKey();
            List<Evaluation> evaluations = group.getValue();
            evaluations.sort(
                Comparator.comparing(Evaluation::windowStart)
                    .thenComparing(Evaluation::eventId));
            IncidentState state = new IncidentState();
            Instant previousWindow = null;
            for (Evaluation e : evaluations) {
                if (previousWindow != null &&
                    !e.windowStart().equals(
                        previousWindow.plusSeconds(WINDOW_SECONDS))) {
                    throw new IllegalStateException(
                        "NON_CONSECUTIVE_OR_DUPLICATE_WINDOWS");
                }
                previousWindow = e.windowStart();
                Signal current = status(e);

                if (current == Signal.UNKNOWN) {
                    state.breachStreak = 0;
                    state.healthyStreak = 0;
                    // Never close incidents on unknown.
                    continue;
                }
                if (current == Signal.BREACH) {
                    state.breachStreak++;
                    state.healthyStreak = 0;
                    Severity level = severity(e);
                    if (!state.open && state.breachStreak >= 2) {
                        state.open = true;
                        state.generation++;
                        state.highestNotifiedSeverity = level;
                        emit(transitions,emittedKeys,key,state,e,
                            Kind.OPEN,level);
                    } else if (state.open &&
                        level.ordinal() >
                          state.highestNotifiedSeverity.ordinal()) {
                        state.highestNotifiedSeverity = level;
                        emit(transitions,emittedKeys,key,state,e,
                            Kind.ESCALATE,level);
                    }
                } else {
                    state.healthyStreak++;
                    state.breachStreak = 0;
                    if (state.open && state.healthyStreak >= 2) {
                        state.open = false;
                        emit(transitions,emittedKeys,key,state,e,
                            Kind.RESOLVED,
                            state.highestNotifiedSeverity);
                    }
                }
            }
            if (state.open) openAtEnd++;
        }

        transitions.sort(
            Comparator.comparing(Transition::windowStart)
                .thenComparing(Transition::triggeringEventId));
        int openN = 0;
        int resolvedN = 0;
        int escalationN = 0;
        for (Transition t : transitions) {
            switch (t.notificationKey().transitionKind()) {
                case OPEN -> openN++;
                case RESOLVED -> resolvedN++;
                case ESCALATE -> escalationN++;
            }
        }
        return new Report(
            raw.size(),verifiedRedeliveries,canonical.size(),
            breachCount,healthyCount,groups.size(),
            openN,resolvedN,escalationN,openAtEnd,
            List.copyOf(transitions));
    }

    private static Instant window(int minute) {
        return ORIGIN.plusSeconds(60L*minute);
    }

    private static Evaluation required(
        String eventId,String source,String tenant,
        String dataset,String partition,int minute,int invalidN
    ) {
        return new Evaluation(
            eventId,"training",source,tenant,dataset,
            NULL_RULE,"v1",partition,window(minute),
            invalidN,100,null,"v1");
    }

    private static Evaluation lag(
        String eventId,int minute,int lagMinutes
    ) {
        return new Evaluation(
            eventId,"training","ORDER_API","A","orders",
            LAG_RULE,"v1","P0",window(minute),
            null,null,lagMinutes,"v1");
    }

    public static List<Receipt> goldenReceipts() {
        List<Evaluation> originals = List.of(
            required("E01","ORDER_API","A","orders","P0",0,40),
            required("E02","ORDER_API","A","orders","P0",5,45),
            required("E03","ORDER_API","A","orders","P0",10,43),
            required("E04","ORDER_API","A","orders","P0",15,2),
            required("E05","ORDER_API","A","orders","P0",20,1),
            required("E06","ORDER_API","A","orders","P0",25,0),
            lag("E07",0,25),lag("E08",5,32),
            lag("E09",10,5),lag("E10",15,4),
            required("E11","ORDER_API","A","orders","P1",0,60),
            required("E12","ORDER_API","A","orders","P1",5,65),
            required("E13","ORDER_API","B","orders","P0",0,50),
            required("E14","ORDER_API","B","orders","P0",5,55),
            required("E15","CRM_SYNC","A","customers","P0",0,50),
            required("E16","CRM_SYNC","A","customers","P0",5,55)
        );
        List<Receipt> out = new ArrayList<>();
        Map<String,Evaluation> byId = new HashMap<>();
        for (Evaluation e : originals) {
            out.add(new Receipt("original-" + e.eventId(),e));
            byId.put(e.eventId(),e);
        }
        for (String id : List.of("E01","E08","E14")) {
            out.add(new Receipt("redelivery-"+id,byId.get(id)));
        }
        return List.copyOf(out);
    }

    public static void main(String[] args) {
        Report r = process(goldenReceipts());
        if (r.physicalReceipts()!=19
            || r.verifiedRedeliveryReceipts()!=3
            || r.distinctLogicalEvaluations()!=16
            || r.logicalBreaches()!=11
            || r.logicalHealthy()!=5
            || r.distinctIncidentFingerprints()!=5
            || r.openNotifications()!=5
            || r.resolvedNotifications()!=2
            || r.escalations()!=0
            || r.openIncidentsAtEnd()!=3
            || r.transitions().size()!=7) {
            throw new IllegalStateException(
                "GOLDEN_ALERT_CONTROL_TOTAL_MISMATCH");
        }
        for (Transition t : r.transitions()) {
            System.out.println(
                t.triggeringEventId() + " "
                + t.notificationKey().transitionKind()
                + " generation="
                + t.notificationKey().incidentGeneration()
                + " severity=" + t.severity());
        }
        System.out.println(
            "PASS: receipts19, logical16, redeliveries3,"
            + " groups5, OPEN5, RESOLVED2, finalOpen3");
    }
}
```

### 8.2. Expected Output

Save `QualityAlertDemo.java` and run with JDK 17:

```text
javac QualityAlertDemo.java
java QualityAlertDemo
```

Transitions are ordered by `windowStart, eventId`, giving:

```text
E02 OPEN generation=1 severity=WARN
E08 OPEN generation=1 severity=WARN
E12 OPEN generation=1 severity=CRITICAL
E14 OPEN generation=1 severity=CRITICAL
E16 OPEN generation=1 severity=CRITICAL
E10 RESOLVED generation=1 severity=WARN
E05 RESOLVED generation=1 severity=WARN
PASS: receipts19, logical16, redeliveries3, groups5, OPEN5, RESOLVED2, finalOpen3
```

These are **expected outputs derived from the code logic** for illustrative data, not a claim that compilation/execution ran while authoring the documentation. Verification belongs to the dedicated testing step.

### 8.3. Why Doesn't the Code Use `event_id` as the Incident Fingerprint?

`event_id` identifies **one evaluation within one window**, whereas incidents group across windows. Making each `E01, E02, E03` its own incident pages relentlessly; conversely, treating E01 and E02 as redeliveries because rule and partition match drops the ongoing outage signal. Java keeps:

- `Map<eventId,Evaluation>` to suppress physical redeliveries in the fixture.
- `Map<Fingerprint,List<Evaluation>>` to group by incident scope.
- `IncidentState` to manage streaks, generations, and transitions.
- `Set<NotificationKey>` to prevent repeating the same transition **within one process run**.

Production must **persist** these states across restarts; an in-memory `HashSet` never guarantees external notification idempotency across crashes.

### 8.4. Why UNKNOWN Must Never Count as HEALTHY

`status` returns `UNKNOWN` on missing populations, denominator `<=0`, `invalid_n>assessed_n`, or negative lag. The state machine resets streaks yet **keeps the incident open**. Closing proof must come from **two valid `HEALTHY` windows** with complete manifests/coverage—never dropped sources or paused rules.

If G1's E05 is replaced with an invalid `assessed_n=0` evaluation, the code marks E05 `UNKNOWN` and **refuses to resolve G1** at 10:20. E06 `HEALTHY` becomes only the first healthy window post-`UNKNOWN`; another clean window is required to close. Meanwhile operations emits an **`INVALID_METRIC_ENVELOPE`** alert separately.

### 8.5. Early Opening and Escalation for Critical Rules

This lesson uses two windows to `OPEN` universally. Live systems set `open_after=1` immediately for `critical_loss_of_expected_partition` and send `ESCALATE` bypassing routine cooldowns when severity worsens. Extend the policy model:

```text
open_after(rule,severity) = 1 for high-impact critical
open_after(rule,severity) = 2 for ordinary ratios
resolve_after(rule)       = 2 healthy finalized windows
cooldown(rule,severity)   = versioned
escalation_bypass         = true for material worsening
```

Never apply a new policy retroactively without versioning/re-evaluation; changing thresholds shifts historical `OPEN`/`RESOLVED` timestamps and notification counts.

### 8.6. Testing Flapping, Reordering, and Identity Conflicts

| Mutation | Expected Outcome |
|---|---|
| Duplicate exact receipt of E02. | Physical receipts +1; logical 16 and transitions 7 **unchanged**. |
| Mutate E01 redelivery payload while keeping event ID/version. | **`IDENTITY_PAYLOAD_CONFLICT`**; never pick arbitrarily. |
| Shuffle receipt order. | Identical logical evaluations and transitions after window sorting. |
| Drop E02 while keeping E01/E03. | **10:05 gap** in G1; demo **throws/blocks** rather than treating them as adjacent. |
| Replace E05 with `assessed_n=0`. | `UNKNOWN`; G1 **does not close** at E05. |
| Append two BREACHes at 10:30/10:35 after G1 RESOLVED with no gap from E06 10:25. | G1 **`OPEN generation=2`** at 10:35. |
| Feed G1 `BREACH, BREACH, HEALTHY, BREACH, BREACH`. | Only one `OPEN`; never re-opens while already `OPEN`. |
| After `WARN` OPEN, emit a `CRITICAL` BREACH. | One `ESCALATE`, zero extra `OPEN`; distinct notification key. |
| Merge tenant A and B into one fingerprint. | Test must FAIL because G4 conflates owners and blast radii. |

**Note:** if E02 is dropped, Section 7's `ordered_signals` CTE still assigns consecutive `seq` numbers unless joined to an expected time grid; the Java demo guards explicitly by checking exact 300-second steps. Production combines **watermarks + expected window grids/source manifests**, never trusting two adjacent observed rows alone.

## 9. Production Context: Late Events, Corrections, and Silent Sources

### 9.1. Never Finalize HEALTHY Before Sufficient Coverage

A window evaluated with `invalid_n=0, assessed_n=50` looks `HEALTHY`. Yet an independent manifest may expect `expected_n=500`, meaning the pipeline only checked **10% of the population**:

```text
expected_n=500
observed_n=50
evaluated_n=50
invalid_n=0
source_presence=50/500=10%
evaluation_coverage=50/500=10%
rule_ratio=0/50=0%
signal=UNKNOWN_OR_COVERAGE_BREACH
```

**Never use `0/50=0%` to `RESOLVE`** when the rule demands all 500 records. Reaching an “event-time watermark” alone never proves the producer delivered all expected IDs; source manifests and watermarks serve **distinct purposes**.

If valid expected population is truly 0, require an **explicit expected-empty marker/cutoff** and dedicated policy. Never `COALESCE(0/0,0)` to green; an unverified empty window may mean a dead source.

### 9.2. Counting Accurately When a Window Is Re-Evaluated

Suppose G1 at 10:05 recorded `E02 v1 invalid 45/100`, and then an authorized source correction delivers `E02 v2 invalid 10/100` with full provenance. V2 is a **new evaluation revision**, not a transport duplicate of v1.

Right workflow:

1. Retain both v1 and v2 history, input snapshot refs, and reasons.
2. Verify v2 is authorized under matching or approved new rule semantics.
3. Select the **latest committed revision** as current evaluation per `(scope,rule,window)` per contract.
4. Recompute incident state in event-time order from the impacted window onward, including `OPEN`/`RESOLVED` verdicts.
5. If v1 fired `OPEN` and v2 invalidates that trigger, issue a **revisioned correction/retraction** with explanation rather than wiping v1 audit evidence.
6. During historical replays, apply incident transition diffs via idempotent notification outboxes instead of re-sending every old page.

For instance, if E01 `BREACH`, E02 v2 `HEALTHY`, E03 `BREACH`: `BREACH, HEALTHY, BREACH` **lacks two consecutive breaches** to open G1. Before the correction arrived, the system had legitimately alerted `OPEN` at E02 under snapshot v1—now amended via audited correction rather than pretending “no incident was ever reported”.

### 9.3. Out-of-Order Results and Materialization

Event-time window 10:00 might finish evaluating after 10:05 if one partition lags. A state machine driven by **arrival time** miscounts consecutive streaks or sends `OPEN`/`RESOLVED` out of order. Implement:

- Per-fingerprint logical window state storing `window_start, window_end, source_snapshot_revision, committed_at`.
- Source watermark/manifest cutoffs governing when windows are ready for evaluation.
- Ordered buffers/materialization or versioned state recomputation for late revisions.
- Never trust highest `ingested_at` blindly; follow event time and source revision contracts.
- Audit lineage linking input windows to state transitions.

If a window is missing between two observed windows, emit an **`UNKNOWN` slot** or freeze consecutive counters until resolved. Never treat 10:00 and 10:10 as “two consecutive windows” under a 5-minute contract.

### 9.4. Coverage and Reference Dependencies Are Separate from Rule Validity

For example, when customer references have not finished loading:

```text
customer_id_format: VALID
customer_exists_in_reference: NOT_EVALUATED
reason: REFERENCE_SNAPSHOT_UNAVAILABLE
```

You may **group** many `REFERENCE_SNAPSHOT_UNAVAILABLE` signals under one reference-outage parent incident, yet never turn unexecuted checks into `CUSTOMER_UNKNOWN` FAILs across every record. Once references recover, replay/backfill `NOT_EVALUATED` rules and recompute coverage/cutoffs.

Likewise, a downed source may deliver **zero rows for completeness/validity checks**, requiring source-liveness and manifest controls outside the rule-results table.

### 9.5. Flapping: Why Cooldowns Alone Are Insufficient

Consider `BREACH, HEALTHY, BREACH, HEALTHY, BREACH, HEALTHY`; a one-window open/close policy flips state six times, emitting noisy notifications. Cooldowns merely drop notifications while **leaving incident state thrashing**.

Hysteresis (`2 BREACH` to open, `2 HEALTHY` to resolve) eliminates churn. Yet for low-volume or sparse windows, waiting two windows can be **too slow** on critical failures. Calibrate policies by:

```text
consumer risk / business criticality
window size and population n
seasonality, expected volume
source delivery SLA / late-event policy
historical false alarm statistics
on-call load and incident response budget
```

Some rules benefit from **percentage hysteresis**, e.g., trigger `≥20%` and recover `<10%` consecutively, holding a `NEUTRAL/HOLD` band in between. Never label 19% “fully recovered” when consumers still face unacceptable defects.

### 9.6. Source Partition Rebalances, Checkpoints, and Restarts

During consumer failover:

1. Restore committed checkpoints for source cursors, evaluation idempotency state, and incident state.
2. Replay from committed offsets; **identical evaluation ID/version/payload** maps back to the same canonical event.
3. Deduplicate outbox notifications by operation ID without re-firing `OPEN` on active incidents.
4. Enforce writer epochs/leases/fencing so stale workers never overwrite new state.
5. Never report post-restart pipeline lag as a *data-quality rule failure* while metric freshness is broken; track an operational incident separately.
6. After catch-up, reconcile expected windows/partitions against final incidents.

Recovering incident state without source cursors or dedup ledgers risks replay floods of `OPEN` pages. Recovering cursors without incident states risks dropping pre-existing incidents. **Consistent checkpointing across all stores**—not an in-memory cache—is mandatory.

### 9.7. “One Root Cause” Cases That Should Not Auto-Merge

| Situation | Recommended Action |
|---|---|
| Upstream outage triggers lag and completeness breaches on one tenant/source. | Link under a parent incident with causal evidence; keep child signals and distinct owners. |
| Tenant A and tenant B both spike nulls after a shared deploy. | Link under a parent deployment incident while **preserving separate tenant-scoped incidents**. |
| Missing required field and accuracy mismatch occur simultaneously. | Distinct rule outcomes; correlate only with causal proof. |
| Critical payment mismatch and minor schema format WARNs share a dataset. | Page critical independently per policy; never hide inside a WARN summary. |
| Monitoring loses all results during a source outage. | Dedicated `SOURCE_COVERAGE`/`NO_DATA` alert; never turn `0 FAIL` into HEALTHY. |
| Identical record ID across two tenants. | Never deduplicate/merge across tenants without an authorized global contract. |

If ML/root-cause correlation proposes groupings, record **confidence, evidence, version, and fallbacks**; never auto-resolve children merely because a model guessed a shared cause.

## 10. Incident Tables and Notification Idempotency Design

### 10.1. Four Independent Ledgers

A practical architecture maintains:

| Ledger | Grain | Purpose |
|---|---|---|
| **Evaluation ledger** | One source/rule/window/revision. | Reconcile coverage, outcomes, and duplicate source events. |
| **Signal history** | One normalized status per final evaluation. | Track breach/healthy/unknown and alert evidence. |
| **Incident occurrences** | One fingerprint + open generation. | Lifecycle, owner, severity, ACK, and corrections. |
| **Notification outbox/inbox** | One transition operation ID. | Safe retries, delivery audits, and rate limiting. |

Never query a single `alerts` table mixing raw receipts with incidents via `COUNT(*)` to count incidents: mismatched grains multiply counts.

### 10.2. Illustrative PostgreSQL DDL

These schemas are **design blueprints**, not created during this lesson; Section 7 runs independently of them:

```sql
CREATE TABLE dq_incident_occurrences (
    environment         text NOT NULL,
    source_system       text NOT NULL,
    tenant_id           text NOT NULL,
    dataset_id          text NOT NULL,
    rule_id             text NOT NULL,
    rule_version        text NOT NULL,
    source_partition    text NOT NULL,
    incident_generation bigint NOT NULL,
    lifecycle           text NOT NULL,
    current_severity    text NOT NULL,
    first_breach_window timestamptz NOT NULL,
    opened_at           timestamptz NOT NULL,
    last_observed_at    timestamptz NOT NULL,
    resolved_at         timestamptz,
    acknowledged_by     text,
    owner_team          text,
    evidence_ref        text,
    state_revision      bigint NOT NULL,
    PRIMARY KEY (
        environment,source_system,tenant_id,dataset_id,
        rule_id,rule_version,source_partition,incident_generation
    )
);

CREATE TABLE dq_notification_outbox (
    operation_id         text PRIMARY KEY,
    incident_key_digest  text NOT NULL,
    incident_generation  bigint NOT NULL,
    transition_type      text NOT NULL,
    transition_revision  bigint NOT NULL,
    channel              text NOT NULL,
    payload_digest       text NOT NULL,
    delivery_status      text NOT NULL,
    next_retry_at        timestamptz,
    attempt_count        bigint NOT NULL DEFAULT 0,
    created_at           timestamptz NOT NULL,
    confirmed_at         timestamptz,
    UNIQUE (
        incident_key_digest,incident_generation,
        transition_type,transition_revision,channel
    )
);
```

In production, **canonicalize and serialize the source fingerprint** with explicit schema/version and uniqueness scope—never substitute short collision-prone hashes alone. Outboxes include `payload_digest` to detect **same operation ID with altered payloads**; never use blind `ON CONFLICT DO NOTHING` to hide inconsistencies.

### 10.3. State Transition and Outbox Transaction

Reference transactional flow:

```text
BEGIN TRANSACTION
  acquire owner/fencing or lock incident fingerprint state
  verify current source/window revision and idempotency
  update incident occurrence state + state_revision
  if material transition and not silenced by authorized policy:
      insert stable notification operation into outbox
  persist evidence and suppression decision reason
COMMIT

outbox publisher:
  deliver at least once with stable operation_id
  receiver/adapter idempotency checks operation_id + digest
  update delivery acknowledgment with status/attempt info
```

When suppression/silence applies, **preserve incident state**, gating only notification dispatch; persist `SUPPRESSED_BY_MAINTENANCE`, policy ID, owner, expiration, and level. When critical overrides fire, log why suppression was bypassed.

**Cross-system transaction note:** updating the outbox DB and ACKing source brokers span **two separate systems**; a single DB transaction never guarantees end-to-end exactly-once semantics. Design checkpoint-aware transactions, durable inboxes, idempotent effects, or reconciliation explicitly.

### 10.4. Fingerprint/Source Versions and Tenant Isolation

When upgrading rule v1 to v2:

```text
old fingerprint: tenantA/orders/REQUIRED_CUSTOMER_ID/v1/P0
new fingerprint: tenantA/orders/REQUIRED_CUSTOMER_ID/v2/P0
```

Never delete v1 incidents and fold v2 into them. Close v1 cleanly with `SUPERSEDED_BY_RULE_VERSION` on migration, opening v2 or auditing transitions per business policy. Version severity, sampling, denominators, and effective intervals.

Where an operator holds multi-tenant visibility, dashboards may display **aggregate incident counts** while isolating raw evidence/PII between tenant A and team B. Enforce tenant boundaries across routing, ACLs, and correlation.

### 10.5. Minimum Suppression Audit Trail

```json
{
  "incidentRef": "restricted://incident/G3/gen1",
  "decision": "SILENCE_NOTIFICATION_ONLY",
  "policyId": "MAINTENANCE-2026-12-09-01",
  "scope": {
    "tenant": "A",
    "source": "ORDER_API",
    "dataset": "orders",
    "partition": "P1"
  },
  "requestedBy": "maintenance-operator",
  "approvedBy": "oncall-owner",
  "startsAt": "2026-12-09T10:30:00Z",
  "expiresAt": "2026-12-09T11:00:00Z",
  "ruleOutcomeUnchanged": "BREACH",
  "incidentStateUnchanged": "OPEN",
  "dataReleaseGateUnchanged": "HOLD"
}
```

This is **illustrative JSON**, not a real silence record. Never reuse one `policyId` across unrelated scopes if it blurs audits. Enforced windows need explicit timezones, maximum approved durations, critical escalations, and emergency revocation.

## 11. Measuring Alert Quality and SLOs

### 11.1. Separating Denominators and Measured Entities

| Metric | Formula / Unit | Interpretation |
|---|---|---|
| `physical_receipt_count` | Deliveries entering monitor. | Includes broker retries. |
| `logical_evaluation_count` | Canonical event/versions post-identity check. | Never equals incident count. |
| `verified_redelivery_surplus` | Extra receipts sharing event/version/payload. | Excludes conflicts and corrections. |
| `event_identity_conflicts` | Logical identities with conflicting payloads. | Quarantine; never blindly dedup. |
| `logical_breach_evaluations` | Final evaluations returning `BREACH`. | One incident spans multiple windows. |
| `unknown_evaluations` | Outcomes missing data/cutoff/type per contract. | Never merge into `HEALTHY`. |
| `distinct_incident_fingerprints` | Unique fingerprints in observed scope. | Differs from **incident occurrences** across reopens. |
| `incident_open_occurrences` | Transitions `INACTIVE/RESOLVED→OPEN`. | Counts transitions, not receipts. |
| `currently_open_incidents` | Occurrences currently `OPEN`. | Differs from cumulative historical opens. |
| `notification_delivery_attempts` | Physical requests sent to pager. | May exceed logical notifications on timeouts/retries. |
| `unique_notification_operations` | Distinct stable operation IDs. | Not necessarily read by on-call. |
| `acknowledged_notifications` | Operation IDs ACKed by destination. | Does not prove incident resolved. |
| `suppressed_notification_decisions` | Policy-muted transitions/updates. | Must retain reason, scope, expiry. |
| `open_incident_age` | `Current time − first eligible OPEN time`. | Per occurrence/owner; watch timezones. |
| `MTTA` | Mean time from eligible alert to ACK/ownership. | Uses real ACK time, never source window labels. |
| `MTTR` | Mean time `OPEN → RESOLVED` over closed occurrences. | Must disclose censored/open incidents and definitions. |

**Never run `COUNT(*)` over a join of raw signals × notification attempts** to count incidents: multi-signal incidents and multi-attempt notifications multiply together.

### 11.2. Illustrative Derived Numbers

In the golden dataset:

\[
\mathrm{VerifiedRedeliveryFraction}=\frac{3}{19}
\approx15.79\%.
\]

\[
\mathrm{LogicalBreachFraction}=\frac{11}{16}
=68.75\%.
\]

\[
\mathrm{OpenPageReductionVsNaiveRawBreaches}
=\frac{14-5}{14}
\approx64.29\%.
\]

**Never interpret 68.75% as the “invalid data rate”**: 11/16 counts **monitoring breach windows** deliberately crafted to test alert state machines across unequal populations, and `SOURCE_LAG` is not a malformed record.

Both resolved incidents in the sample span between **OPEN and RESOLVED window labels**:

- G1: 10:05→10:20 = **15 minutes**.
- G2: 10:05→10:15 = **10 minutes**.

Average across those **two resolved occurrences** = **12.5 minutes**. This is solely **window-label elapsed time**, not validated operational MTTR, as it lacks real notification delivery/ACK times, finalization latency, recovery verification, and closure policies. **Three still-OPEN incidents are right-censored** and must never be dropped when characterizing system health.

### 11.3. Measuring Usefulness Requires Review / Impact Labels

Metrics of “useful alerts” demand independent adjudication, e.g.:

```text
actionable_incidents / reviewed_incidents
false_or_no_action_alerts / reviewed_alerts
duplicate_pages / delivered_notification_operations
unacknowledged_critical_incidents_over_SLA
suppressed_critical_incidents_without_approved_reason
repeat_outages / incidents by root cause
time_to_owner, time_to_diagnosis, time_to_recovery
```

True **precision / false-alert rate** cannot come from 19 receipts and 16 evaluations alone. You need human reviewer labels/incident outcomes, sampling plans, and an explicit definition of “actionable”. A slowly ACKed or uncommented alert is **not automatically a false positive**; a quickly resolved incident is **not automatically noise**.

### 11.4. Alert Budgets and Prioritization

A team might set an illustrative budget: repeated `WARN`s batch into hourly digests while `CRITICAL` pages immediately with SLA escalation. When incidents exceed quota:

1. Prioritize **`CRITICAL` with business impact**, critical sources/tenants, and un-ACKed incidents.
2. Group via root-cause evidence without blurring tenants.
3. Defer repeated `WARN` updates with audited digests while preserving major transitions.
4. Log `rate_limited, queued, expired, escalated`—never drop silently.
5. Monitor budget/suppression rates to catch malfunctioning alerting pipelines.

**A “quiet” system might simply be muted.** Run watchdogs verifying monitor heartbeats, expected evaluation windows, source completeness, sink delivery health, and owner routing.

### 11.5. Synthetic Dashboard for the Sample Dataset

| Metric | Expected | Meaning |
|---|---:|---|
| Physical receipts | 19 | Includes three redeliveries. |
| Canonical evaluations | 16 | Preserves distinct windows with distinct IDs. |
| Identity conflicts | 0 | Redeliveries matched original payloads. |
| Fingerprints | 5 | Separates tenant/source/dataset/rule/partition. |
| OPEN transitions | 5 | Fires only on streak 2. |
| RESOLVED transitions | 2 | Fires only on healthy streak 2. |
| Currently OPEN | 3 | G3, G4, and G5 lack two `HEALTHY` windows. |
| CRITICAL OPEN transitions | 3 | G3/G4/G5. |
| WARN OPEN transitions | 2 | G1/G2. |
| Missing windows / source gaps | 0 *(assumed verified)* | Never inferred merely because query returned rows. |

**These are golden expectations**, not proof a live streaming cluster succeeded. Production dashboards query audited source/incident/notification ledgers rather than hardcoded example counts.

## 12. Runbooks to Reduce Noise Without Dropping Incidents

### 12.1. When Pagers Are Firing Too Frequently

1. Separate counts of **physical deliveries**, distinct logical evaluations, incident occurrences, and unique notifications.
2. Inspect source retries and consumer rebalances; verify whether matching IDs carry identical or conflicting payloads.
3. Audit fingerprints: are `window_start` or `receipt_id` sneaking in and turning every window into a brand-new incident?
4. Check missing scope dimensions: tenant, source, dataset, `rule_version`, partition; never silence noise by merging unrelated owners.
5. Inspect window finality and event-time order: are late corrections re-firing stale `OPEN`s?
6. Check state persistence across restarts: do deploys reset `open=false`?
7. Verify notification outbox idempotency: do operation-ID retries send duplicate pages?
8. Apply hysteresis/cooldowns/silences with **owners and expirations**, keeping critical/coverage alerts intact.
9. Compare incident history before/after changes against expected source manifests, not notification counts alone.
10. Record policy version diffs and golden regression results.

### 12.2. When the Source Sends Nothing Yet Alert Dashboards Stay Green

Example:

```text
expected logical evaluations for window = 5
observed final evaluations            = 0
FAIL_count                             = 0
health_widget                          = GREEN
```

This signals a **monitoring blind spot**. Actions:

- Check expected partition/window manifests, source heartbeats, and ingest lags.
- Check evaluator job liveness, output commits, and reference snapshots.
- Verify cutoffs, watermarks, and age of the last successful evaluation.
- Flip source presence / evaluation coverage to `UNKNOWN` or `BREACH` per policy.
- Never “auto-resolve incidents because zero errors appeared” while expected population is missing.
- Verify independent monitor watchdogs rather than relying on a failing component to report its own outage.

### 12.3. When One Tenant Gets Merged Into Another

An incident keyed solely by `rule_id='REQUIRED_CUSTOMER_ID'` omits tenant and dataset, causing:

- Tenant B receives no dedicated alert.
- One owner sees restricted evidence belonging outside their permissions.
- G3 partition P1 hides behind larger-volume P0.
- Pooled groups yield wrong denominators, severities, and SLAs.

**Remediation:** halt misrouted notifications, lock down exposed evidence, add composite scope and versioned canonical fingerprints, rebuild incidents from source history keeping audited old→new key mappings, verify ACLs, and notify affected owners. Never alter raw source outcomes just to cram them into new fingerprints cleanly.

### 12.4. When an Incident Refuses to Close Despite Clean Metrics

Inspect:

1. Did **two consecutive finalized `HEALTHY` windows** complete, or only one?
2. Did an `UNKNOWN` or missing window intervene and reset the healthy streak?
3. Did lag or late corrections shift current outcomes relative to older snapshots?
4. Did rule versions or thresholds change mid-incident?
5. Do source manifests, references, and evaluation coverage support `HEALTHY`?
6. Were state revisions and checkpoints committed under the valid writer epoch?

If missing data keeps an alert `OPEN`, **never force `RESOLVED`**. Open a separate operational incident for monitoring/reference outages while keeping data-quality risk flagged until evidenced.

### 12.5. When a RESOLVED Incident Immediately Re-Opens

`BREACH, BREACH, HEALTHY, HEALTHY, BREACH, BREACH` **legitimately** opens occurrence `generation 2` after two clean recovery windows. However, if out-of-order arrivals, overlapping v1/v2 inputs, or threshold flapping caused it:

- Inspect event-time and revision history to confirm authoritative corrections.
- Verify streaks run on **finalized windows**, not raw receipts.
- Check for window gaps/`UNKNOWN`s and review hysteresis parameters.
- Assess reality: genuine recurring producer defect or small-sample/seasonal oscillation?
- Version any hysteresis adjustments, pass regressions, and weigh added detection latency.

Never apply an indefinite silence to G1 “because it usually clears itself”—frequent recurrences often point to real producer bugs.

### 12.6. When a Silence Exceeds Expiry or Severity Escalates

Silences lacking `expires_at` or owners turn into permanent muting. Require:

```text
silence_id, approved_by, reason, scope, start, end
affected incident occurrences
critical override / escalation rule
silence_expiry_watchdog
audit trail of silence edits, cancellations, extensions
```

If severity jumps to `CRITICAL` or the source drops completely during maintenance, policy should **bypass silence** or escalate to the incident commander. Never let a blanket `WARN` cooldown drop a fresh `CRITICAL` alert.

### 12.7. When Monitor Restarts Re-Fire Every Alert

Check checkpoints across evaluation/incident state, source offsets, and the notification outbox. A process holding `Set<NotificationKey>` solely in RAM loses dedup state on crash, repeating pages. Production requires:

- Durable ledger keys and unique constraints at sinks.
- Stable incident generations, transition revisions, and payload digests.
- Worker fencing across concurrent instances.
- Atomic or compensating updates pairing incident state and outbox writes.
- Reconciliation comparing intended notifications against confirmed deliveries.
- Crash-injection replay tests with expected controls.

**Never “fix” this by disabling replays**: skipping replays drops DQ results. Make replays idempotent without duplicating external side effects.

### 12.8. Incident Evidence and Security

Notification payloads should emphasize:

```text
incident_id + severity + source/dataset/rule
authorized tenant scope
first/last affected UTC windows
invalid_n, assessed_n or lag with denominator
source/evaluation coverage
owner, runbook, masked evidence link
current lifecycle + ACK/silence state
```

Never put emails, customer IDs, raw invalid payloads, or sensitive dynamic keys into public pagers or fingerprints. Even dataset/tenant names can be sensitive—enforce receiver access controls. Record-level forensics belong inside audited evidence stores rather than broadcast group chat.

### 12.9. Criteria for Closing an Alert-Noise Incident

An “alert fatigue / noisy pager” incident closes only when:

1. Receipt deduplication and identity-conflict paths are clearly accounted.
2. Composite fingerprints protect tenant/source/partition isolation.
3. Incident lifecycles (`OPEN/UPDATE/RESOLVE/REOPEN`) match finalized windows and policies.
4. Duplicate/retry notifications are blocked or explicitly reconciled.
5. Critical alerts still escalate promptly; silences preserve audits and expirations.
6. Source coverage and evaluation coverage suffer zero degradation or blind spots.
7. Golden fixtures and regression suites (gaps, `UNKNOWN`, flapping, retries, corrections) pass.
8. Ownership, runbook versions, evidence, follow-ups, and monitoring SLIs are documented.

Dropping pager counts by eroding source completeness or missing critical issues is **not** a fix.

## 13. Practice Exercises

Exercises use golden dataset `E01..E16`, three redeliveries `E01/E08/E14`, and Section 5's two-window policy. **Each variant is an independent scenario** (do not accumulate mutations across questions). State grain, scope, event-time order, source coverage, and expected transitions explicitly.

### Exercise 1 — Classifying Alert Layers

1. Distinguish raw delivery receipt, logical rule evaluation, normalized signal, incident occurrence, and notification.
2. Why are original `E01` and its redelivery receipt one logical evaluation?
3. Why are `E01` and `E02` not duplicates despite identical tenant, dataset, rule, and partition?
4. Why must `E11` and `E01` not share one incident fingerprint?
5. Why must `E13` and `E01` never merge despite sharing rule and partition?
6. Why are `E15` and `E01` two separate incidents?
7. When may signals from two distinct rules link under a parent root-cause incident?
8. When must a critical rule open immediately instead of waiting two windows?

### Exercise 2 — Golden Dataset Counts and Denominators

1. Compute raw physical receipts, verified redeliveries, and distinct logical evaluations.
2. Compute logical `BREACH` and `HEALTHY` evaluation counts.
3. Compute raw `BREACH` receipts if all three retries are `BREACH`.
4. Compute fingerprint group count and list the scopes separating them.
5. Compute `OPEN` transitions, `RESOLVED` transitions, and currently `OPEN` incidents.
6. Compute OPEN-page reduction relative to paging every raw `BREACH` receipt.
7. Can you take `open+resolved=7` and claim “reduced from 14 to 7 breach pages”?
8. Compute verified-redelivery fraction and logical-breach fraction, explaining both denominators.

### Exercise 3 — Stepping Through the Window State Machine

1. What state is G1 in at E01, E02, and E03?
2. Does `HEALTHY` E04 close G1? Why?
3. Which transitions do E05 and E06 cause?
4. How does G2 transition across E07–E10?
5. What state hold G3/G4/G5 after two `BREACH`es? Do they auto-resolve when data ends?
6. If G1 receives 10:30 `BREACH` and 10:35 `BREACH` after E06, what is the incident occurrence generation?
7. If G1 sees `BREACH, BREACH, HEALTHY, BREACH, BREACH`, how many `OPEN`s emit?
8. Under a 1-healthy close policy, how would notification counts shift and what risks appear?

### Exercise 4 — Deduplication and Identity Conflicts

1. Add a second receipt for E02 with identical payload/version. Which metrics change?
2. An E08 receipt arrives with identical event/version yet `lag_minutes=99` instead of 32. Should the newest receipt win?
3. If the source sends an authorized `E02 revision v2` with 10% null rate, is that a verified redelivery of E02 v1?
4. If the uniqueness key contained only `rule_id`, how would the 16 logical events miscount?
5. What happens if the fingerprint includes `window_start`?
6. What scope breach occurs if the fingerprint omits `tenant_id`?
7. If one source ID repeats across tenant A and B while dedup ignores tenant, what happens?
8. Propose distinct keys for logical evaluation, fingerprint, and notification.

### Exercise 5 — Missing Windows, UNKNOWN, and Coverage

1. Drop E02 while retaining E01 and E03; can E01/E03 count as two consecutive 5-minute `BREACH`es?
2. Replace E05 with `assessed_n=0` and `invalid_n=0`. Does G1 `RESOLVE` at 10:20?
3. After `UNKNOWN` E05 and `HEALTHY` E06, what else is required to resolve G1?
4. A window has `expected_n=500, observed_n=50, evaluated_n=50, invalid_n=0`. Can a 0% error rate `CLOSE` the incident?
5. If a source goes dead starting 10:00 and dashboards report `COUNT(FAIL)=0`, which signal must fire?
6. If `event_time watermark` alone advances cleanly, does that prove all expected source IDs arrived?
7. Customer references are unready for FK checks. Should every customer ID become `UNKNOWN_CUSTOMER_ID` FAIL?
8. Define the coverage/finality gate required before marking a window `HEALTHY`.

### Exercise 6 — PostgreSQL CTEs

1. Run `WITH RECURSIVE base(...)` and verify all 16 rows.
2. Why are there 19 raw receipts yet only 16 `canonical_evaluations`?
3. Why does `identity_profile` check `payload_variants` before picking `receipt_rank=1`?
4. Why use `jsonb_build_array(...)` for fingerprints instead of raw `rule_id||'|'||tenant`?
5. How does `incident_walk` handle `BREACH, BREACH, HEALTHY, BREACH, BREACH` better than streak-only grouping?
6. Why guard with `NULLIF(assessed_n,0)` when `assessed_n=0`?
7. When E02 is removed, does the sample SQL detect the missing window automatically? What must be added?
8. If an `E02 revision v2` arrives, which step belongs before recursive state walking?
9. May you SUM the repeated `stats` columns across 16 rows to report `physical_receipts`?

### Exercise 7 — Java 17

1. Run `QualityAlertDemo` and verify `PASS: receipts19,logical16,...`.
2. Does shuffling raw receipt order alter results?
3. Why does Java use `record Fingerprint` rather than delimiter concatenation?
4. How does Java react when E02 is removed?
5. When E05 becomes `UNKNOWN`, by how much does final `OPEN` incident count rise?
6. Append two consecutive `BREACH`es after G1 `RESOLVED`—what generation opens?
7. Why is an in-memory `HashSet<NotificationKey>` insufficient against external retries after restart?
8. Does the Java code directly call pagers or create production incident tables?
9. Should an unrecognized new rule ID default to `HEALTHY` or `UNKNOWN` inside `status`?

### Exercise 8 — Hysteresis, Suppression, and Escalation

1. Distinguish hysteresis from cooldowns.
2. Does ACKing an alert turn the rule outcome into PASS?
3. Do silences require `expires_at` and approvers? Why?
4. If an `OPEN` `WARN` incident rises to `CRITICAL`, which notification fires?
5. A team sets a rate limit dropping all excess alerts silently. What risk arises?
6. Over six alternating `BREACH/HEALTHY` windows, what happens under a 1-window open/close rule?
7. Should `open_after=2` apply to an urgent critical payment discrepancy?
8. Why does fewer pages never prove higher data quality?

### Exercise 9 — SQL/Operational Metrics and Runbooks

1. Distinguish incident fingerprints, incident occurrences, and open incident counts.
2. Compute window-label elapsed time for G1/G2 and mean across resolved occurrences.
3. Why is that average not verified operational MTTR?
4. Can false-alert precision derive from the golden dataset without reviewer labels?
5. If a notification retry sends the same operation ID on timeout, what ensures idempotency?
6. If the evaluator emits zero results for an hour, which watchdog metrics catch it?
7. List at least eight triage steps during a sudden page flood.
8. If one tenant leaks into another tenant's alert group, what audit/privacy steps apply?

### Exercise 10 — Scalable Production Design

Suppose `ORDER_API` has three partitions, two tenants, one critical amount rule, and one WARN null-rate rule. One input partition stalls while another rule upgrades `v1→v2` during deploy.

1. Define an evaluation identity catching redeliveries without dropping valid windows.
2. Define a fingerprint preserving scope and version boundaries.
3. Which expected-coverage source reveals a stalled partition even when `COUNT(FAIL)=0`?
4. How do you group symptoms of a shared upstream outage without masking independent critical failures?
5. Design incident generation and migration rules when rule versions change.
6. When late corrections invalidate an old `OPEN`, how must historical notifications update?
7. Propose state/outbox transactions preventing duplicate pages across worker restarts.
8. List at least 15 metadata fields making incident/notification evidence auditable.

## 14. Solutions and Explanations

### 14.1. Exercise 1 — Alert Layers

A **receipt** is a physical message arrival; **logical evaluation** is a rule conclusion for a source/window/revision; **signal** is `BREACH/HEALTHY/UNKNOWN`; **incident occurrence** is an issue lifecycle keyed by fingerprint/generation; **notification** is an outbound transition message.

- Original E01 and its redelivery share event identity, version, and payload → **one logical evaluation**.
- E01 and E02 have **different `window_start`s**; consecutive windows track persistence, **not retries**.
- E11 is partition P1 while E01 is P0; even with a shared outage, preserve partition-scoped signals.
- E13 is tenant B while E01 is tenant A; never collapse tenants or access boundaries.
- E15 belongs to `customers`/`CRM_SYNC`, distinct from `orders`/`ORDER_API` despite matching rule name.
- Distinct rule signals link under a **parent root cause** only with dependency/deploy/outage proof and clear policy—never deduplicate them as one evaluation.
- Critical safety/financial/compliance failures set `open_after=1` per risk policy; never delay urgent alerts when waiting two windows brings unacceptable harm.

### 14.2. Exercise 2 — Exact Counts

```text
Physical receipts               19
Verified redelivery receipts      3
Distinct logical evaluations    16
Logical BREACH evaluations       11
Logical HEALTHY evaluations       5
Physical BREACH receipts         14
Distinct scoped fingerprints      5
OPEN transitions                  5
RESOLVED transitions              2
Open incidents at end             3
Resolved incidents at end         2
```

Five groups: **A/orders/ORDER_API/null-rule/P0**, **A/orders/ORDER_API/lag/P0**, **A/orders/ORDER_API/null-rule/P1**, **B/orders/ORDER_API/null-rule/P0**, **A/customers/CRM_SYNC/null-rule/P0**. All carry rule version v1, environment training.

\[
\mathrm{OpenPageReduction}
=\frac{14-5}{14}
=\frac{9}{14}\approx64.29\%.
\]

\[
\mathrm{RedeliveryFraction}
=\frac{3}{19}\approx15.79\%.
\]

\[
\mathrm{LogicalBreachFraction}
=\frac{11}{16}=68.75\%.
\]

`OPEN+RESOLVED=7` sums **two transition kinds**, not breach pages; never compare 14 raw breach receipts against 7 mixed notifications to claim “50% fewer breach pages”. Keep denominators explicit across receipt/logic/incident grains.

### 14.3. Exercise 3 — Incident State Transitions

| Event | G1 State | Reason |
|---|---|---|
| E01 | `INACTIVE`, breach streak 1 | Below two consecutive threshold. |
| E02 | `OPEN`, breach streak 2 | Fires `OPEN` generation 1. |
| E03 | `OPEN`, breach streak 3 | Updates evidence; no second `OPEN`. |
| E04 | `OPEN`, healthy streak 1 | Below two healthy threshold. |
| E05 | `RESOLVED`, healthy streak 2 | Fires `RESOLVED` generation 1. |
| E06 | `RESOLVED`, healthy streak 3 | No duplicate `RESOLVED`. |

G2: E07 breach 1 → E08 breach 2/`OPEN` → E09 healthy 1 → E10 healthy 2/`RESOLVED`. G3, G4, and G5 each emit two `BREACH`es so all **OPEN at 10:05** and **stay open** when fixture ends.

Following G1 `RESOLVED`, 10:30 and 10:35 `BREACH`es open **generation 2 at 10:35** (continuing smoothly from E06 10:25). `BREACH, BREACH, HEALTHY, BREACH, BREACH` emits only one `OPEN` because the incident **never closed**. Closing on one `HEALTHY` drives flapping and repeated reopens, trading stability against detection/recovery latency.

### 14.4. Exercise 4 — Identity and Revisions

Adding an identical E02 receipt yields **physical receipts=20**, **verified redeliveries=4**, while logical evaluations stay 16 with 5 `OPEN` and 2 `RESOLVED`.

E08 sharing event/version yet showing lag 99 vs. 32 ⇒ **`IDENTITY_PAYLOAD_CONFLICT`**: preserve evidence and investigate rather than choosing newest `ingested_at`. An authorized **v2** source update is a **correction** governed by latest-version/recomputation rules, never a verified redelivery of v1.

Deduplicating solely by `rule_id` drops evaluations across tenants, windows, and partitions. Adding `window_start` to fingerprints breaks cross-window grouping; dropping tenant merges A/B permissions; deduplicating bare `event_id` across tenants drops valid events.

Suggested keys:

```text
logical_evaluation_key:
  source,tenant,rule_id,rule_version,dataset,
  source_partition,window_start,window_end,
  input_snapshot_revision/evaluation_revision

incident_fingerprint:
  environment,source,tenant,dataset,rule_id,
  rule_version,source_partition,monitoring_scope

notification_key:
  incident_fingerprint + open_generation +
  transition_kind + transition_revision + channel
```

When using source event IDs, scope by source/tenant/`event_version` and verify payloads; otherwise construct an explicit canonical event identity contract.

### 14.5. Exercise 5 — Missing Windows and UNKNOWN

**Drop E02:** 10:00 E01 and 10:10 E03 are **not 5-minute neighbors** because 10:05 is missing. The Java demo rejects the gap; the sample recursive SQL **misses it** without an expected time grid—join to expected windows/manifests and emit `UNKNOWN` slots.

**E05 `assessed_n=0`:** E05 turns `UNKNOWN`, **refusing to `RESOLVE` G1** at 10:20. E06 10:25 starts healthy streak 1; a subsequent finalized `HEALTHY` (e.g., 10:30 with valid data) is required to close.

**`expected=500/observed=50/evaluated=50/invalid=0`:** source presence and evaluation coverage are both `50/500=10%`. Even at 0% observed defects, **evidence is insufficient** to close when full population coverage is required.

A wholly silent source needs `SOURCE_COVERAGE_BREACH` or owned `NO_DATA/UNKNOWN`; `COUNT(FAIL)=0` is never `HEALTHY`. Event-time watermarks confirm stream progress only, never manifest ID completeness. Unready references yield `NOT_EVALUATED/REFERENCE_UNAVAILABLE`, not blanket non-existence FAILs.

**Finality gates** require expected source sets/cutoffs, rule applicability/evaluation coverage, committed window revisions, event-time/lateness policies, and clean identity-conflict checks before scoring `BREACH`/`HEALTHY`.

### 14.6. Exercise 6 — SQL

The CTE collapses 19 receipts to 16 logical rows because three redeliveries matched payloads identically. `identity_profile` verifies `payload_variants` so `ROW_NUMBER()=1` never silently picks one half of a payload conflict.

Array fingerprints keep typed slots preventing delimiter collisions. `incident_walk` tracks **current lifecycle** rather than blindly firing `OPEN` on every streak≥2 during flapping. `NULLIF(assessed_n,0)` prevents divide-by-zero on bad inputs.

**Dropping E02:** the recursive query numbers `seq` over observed rows only, treating E01→E03 as sequential—an **intentional limitation** documented above. Production joins an expected time grid, source manifests, or checks `window_start - prior_window`.

A v2 revision for one scope/window selects the **committed latest revision**, preserves v1 history, and reconciles transitions before `incident_walk`. Never SUM repeated `stats` rows; read once from `stats`.

### 14.7. Exercise 7 — Java

`QualityAlertDemo` expects:

```text
physical19, redeliveries3, logical16
logical BREACH11, HEALTHY5
fingerprints5, OPEN5, RESOLVED2
escalations0, openAtEnd3, transitions7
```

Reordering receipts leaves output unchanged because canonical evaluations sort by window/event. Typed `Fingerprint` records protect fields, types, and tenants without delimiter collisions.

Dropping E02 throws `NON_CONSECUTIVE_OR_DUPLICATE_WINDOWS`. Making E05 `UNKNOWN` keeps G1 `OPEN`: `openAtEnd` rises **3→4** and resolved notifications drop **2→1**. Two consecutive `BREACH`es after E06 open G1 **`generation 2`**.

In-memory `HashSet<NotificationKey>` does not survive process restarts; production needs durable outboxes/inboxes, unique constraints, stable operation IDs, and destination idempotency/reconciliation. The Java demo **calls no pagers, networks, or DBs**. Unrecognized rules return `UNKNOWN`, never `HEALTHY`, preventing silent green gaps when new rules lack implementations.

### 14.8. Exercise 8 — Noise Reduction Policies

**Hysteresis** changes open/close conditions via streaks or dual thresholds; **cooldowns** throttle notification frequency. ACKs record human ownership without flipping rule `FAIL` to `PASS`. Silences need owners, approvers, scopes, reasons, `starts_at/expires_at`, and watchdogs to prevent eternal muting.

When an open `WARN` jumps to `CRITICAL`, dispatch **`ESCALATE`** under a distinct operation ID bypassing `WARN` cooldowns without opening a duplicate incident on the same fingerprint/occurrence. Dropping excess alerts under blind rate limits risks **silencing critical incidents** and creating false confidence.

Alternating `BREACH`/`HEALTHY` under 1-window policies causes severe flapping. Hysteresis stabilizes noise at the expense of latency, making `open_after=1` necessary for urgent financial/security/compliance rules. **Fewer pages never proves better data**: a dead monitor goes dangerously quiet.

### 14.9. Exercise 9 — Metrics, MTTR, and Operations

`incident_fingerprints` counts problematic scopes; one fingerprint produces **multiple occurrences** across reopens. `currently_open` counts occurrences un-`RESOLVED` at cutoff, never cumulative historical `OPEN`s.

G1 `OPEN 10:05 → RESOLVED 10:20` = **15 min**; G2 `10:05 → 10:15` = **10 min**. Mean across those **two resolved occurrences** by window labels = **12.5 min**. This is not operational MTTR because actual delivery/ACK/cutoff/commit times are absent and three `OPEN` incidents remain right-censored.

False-alert precision requires **reviewer labels, business impact, sample frames, and “false” criteria**. Retrying notifications with matching operation IDs relies on idempotent inboxes verifying matching payload digests or downstream reconciliation.

Watchdogs track `expected_eval_windows, source_manifest_presence, last_successful_evaluation_at, source_lag, rule_evaluation_coverage, checkpoint_age, notification_outbox_backlog`; silent sources must never show GREEN.

Ten triage steps for page floods: (1) raw receipts; (2) logical event dedup/conflicts; (3) fingerprint scope; (4) event-time/window gaps; (5) persistent incident state; (6) retry/outbox idempotency; (7) severity/routing; (8) ACK/silence/cooldown; (9) source coverage; (10) golden regressions. On cross-tenant leaks, **revoke misrouted access, preserve audit trails, assess exposed records, notify security/privacy owners**, split fingerprints, and rebuild incident history without destroying evidence.

### 14.10. Exercise 10 — Production Design

Recommended key hierarchy:

```text
evaluation_key:
  environment,source,tenant,dataset,rule_id,rule_version,
  partition,window_start,window_end,
  source_snapshot_revision,evaluation_revision

fingerprint_key:
  environment,source,tenant,dataset,
  rule_id,rule_version,partition_or_dataset_scope

incident_occurrence:
  fingerprint_key + open_generation

notification_operation:
  incident_occurrence + transition_type
  + transition_revision + recipient_channel
```

Source manifests supply expected partitions/windows/IDs or counts plus cutoffs, producer heartbeats/sequences, and retention. When P2 stalls, source coverage / source-liveness signals alert even with `FAIL_COUNT=0`.

Shared upstream symptoms (lag, missing sources, `NOT_EVALUATED`) can nest under a parent incident when evidenced. **Independent critical amount mismatches in other partitions/tenants stay separate**, never buried under a shared deploy ticket. Upgrading rules `v1→v2` opens new versioned scopes or migrates via audited `SUPERSEDED` links.

Late corrections invalidating an old `OPEN` execute **versioned recomputation + correction/retraction notifications** without deleting prior history. Worker restarts rely on consistent state/checkpoint/source offsets, worker fencing, durable unique outboxes/notification keys, same-operation digest checks, and reconciliation.

Auditable metadata fields:

```text
incident_id, incident_generation
environment, source_system, tenant_id, dataset_id
rule_id, rule_version, source_partition
fingerprint_schema_version, fingerprint_hash
first_affected_window, last_affected_window
expected_n, observed_n, evaluated_n, invalid_n
source_manifest_ref, reference_snapshot_ref
rule_outcome, coverage_status, incident_lifecycle
current_severity, owner_team, acknowledged_by
silence_id, silence_expires_at, policy_version
state_revision, writer_epoch, checkpoint_id
notification_operation_id, transition_revision
notification_channel, delivery_status, attempt_count
evidence_ref, created_at, updated_at, resolved_at
```

Each field enforces access classification: store traceable structured evidence while keeping raw PII/payloads out of pagers, recognizing even full auditing restricts per-role raw access.

## 15. Checklist Before Enabling Grouping and Deduplication

### 15.1. Identity and Evaluation Sources

1. **Exact source/tenant/environment scoping:** never merge differing risks, permissions, or owners.
2. **Stable evaluation IDs:** include source event/version or rule/window/snapshot revisions.
3. **Never use receipt IDs as business evaluation identity:** redeliveries must not multiply logical windows.
4. **Verify payload equivalence before deduplication:** matching ID/version with differing payload is a conflict, never resolved randomly.
5. **Versioned corrections:** new source revisions never collapse as transport duplicates.
6. **Separate incident fingerprints:** exclude `window_start`/receipt IDs that break cross-window grouping.
7. **Avoid overly broad fingerprints:** preserve source, tenant, dataset, rule/version, partition/scope.
8. **Safe fingerprint encoding:** structured tuples / versioned canonical serialization with collision controls.
9. **Separate incident occurrence IDs:** fingerprint + generation across reopens.
10. **Separate notification operation IDs:** occurrence + transition + revision + channel.

### 15.2. Lifecycle States and False-Alert Prevention

11. **Versioned policy thresholds:** thresholds, min population, window size, finality, timezone.
12. **Tested hysteresis:** `OPEN` on exact `BREACH` count, `RESOLVE` on exact `HEALTHY` count.
13. **Never re-send `OPEN` while `OPEN`:** persistent breaches only update evidence.
14. **Flapping handled:** lone `HEALTHY` never closes incidents requiring two.
15. **`UNKNOWN` never becomes `HEALTHY`:** missing denominators/references/coverage preserve explicit reasons.
16. **Expected time-grid validation:** two observed windows >5 minutes apart are not adjacent.
17. **Window revision/late correction policies:** recompute and retract/audit rather than appending history blindly.
18. **Proper severity-escalation bypass:** criticals break through `WARN` cooldowns.
19. **ACK/silence/cooldown independent of rule outcomes:** operational actions never turn `FAIL` into `PASS`.
20. **Bounded silences with owners/expirations:** enforce watchdogs and critical overrides.

### 15.3. Data, Metrics, and System Observability

21. **Independent source presence and evaluation coverage:** never rely solely on `COUNT(FAIL)`.
22. **Zero data never means 100% quality:** expected-empty must be backed by manifests.
23. **Ratios matched to true denominators:** physical receipts, logical evaluations, windows, incidents, and notifications stay distinct.
24. **Root-cause correlation keeps child evidence:** grouping pages never erases per-rule traceability.
25. **Never claim precision without reviewer labels:** usefulness requires ground truth and sampling.
26. **Track both currently `OPEN` and incident history:** generations/reopens stay visible.
27. **MTTA/MTTR built on trusted timestamps:** report right-censored unresolved incidents separately.
28. **Watchdogs monitoring the monitor:** no-data, stale checkpoints, missing windows, and failed notification deliveries.
29. **Privacy in alerts:** tenant/path/record pointers redacted and permission-gated.

### 15.4. Restart Safety and Testing

30. **Durable incident/checkpoint/dedup state:** never rely purely on in-memory maps/sets.
31. **Unique keys on notification outboxes/inboxes:** retries never fire duplicate external pages.
32. **Worker owner fencing:** stale tasks cannot commit state/alerts post-failover.
33. **Audited suppressions:** reason, approver, effective window, expiry, and affected incidents.
34. **Golden regression:** exact 19 receipts / 16 logical / 3 duplicates / 5 `OPEN` / 2 `RESOLVED` / 3 final `OPEN`.
35. **Negative tests:** identity conflicts, missing windows, `UNKNOWN`, flapping, late corrections, cross-tenant collisions.
36. **Critical visibility intact:** fewer pages must coexist with uncompromised source coverage and actionable alerting.

## 16. Summary: Reducing Noise Without Blinding Detection

### 16.1. Reading the Four Numbers of a Monitoring System

| Question | Inspect | Never Substitute |
|---|---|---|
| Did the source deliver full data? | Manifest expected vs. observed, source liveness, coverage. | `COUNT(FAIL)=0`. |
| What are the rules finding? | Final rule outcomes by source/tenant/rule/window. | Count of pages sent. |
| How many issues need handling? | Incident occurrences/current lifecycles by fingerprint. | Raw receipt count. |
| Were responders notified sensibly? | Unique notification operations, ACKs/delivery, suppression policies. | Counting bad rows as pages sent. |

### 16.2. Four Closing Questions

**Question 1.** Does having 19 physical receipts and 16 logical evaluations mean three rule results were deleted?

**Answer:** No. Three receipts are **verified transport redeliveries** of E01, E08, and E14, so only **three duplicate executions** were deduplicated—zero logical events were lost.

**Question 2.** G1's null rate dropped from 40% to 2% in one window. May it `RESOLVE` immediately?

**Answer:** Not under this lesson's policy. E04 is only the first `HEALTHY`; **E05 is the second `HEALTHY`**, so G1 `RESOLVED` at 10:20 once window coverage was verified.

**Question 3.** Pages dropped from 14 raw breach notifications to 5 `OPEN` pages. Did data quality improve by 64.29%?

**Answer:** No. That measures **`OPEN`-notification reduction vs. the naive model**, not any improvement in data completeness, validity, or accuracy.

**Question 4.** If a partition stops sending and zero evaluations `FAIL`, can all incidents on that partition auto-close?

**Answer:** No. Require **`SOURCE_COVERAGE`/`NO_DATA`/`UNKNOWN`** signals, expected-window manifests, source heartbeats, and finality checks; absence of results is never `HEALTHY`.

**Takeaway:** **Grouping consolidates remediation, deduplication eliminates duplicate side effects, and quality monitoring preserves every piece of evidence.** Across the golden dataset, 19 raw receipts yield **16 logical evaluations**, producing **5 opened incidents, 2 resolved, and 3 remaining open** after stripping three retries and applying the two-window policy. By keying fingerprints properly on **tenant/source/dataset/rule/partition**, guarding against **incomplete windows, `UNKNOWN`, late corrections, restarts, and critical escalations**, and pairing **PostgreSQL, Java 17, incident/outbox ledgers, runbooks, and denominator-aware metrics**, **DATA_QUALITY** cuts unhelpful alert noise without going blind to defects in completeness, validity, accuracy, consistency, uniqueness, and timeliness.
