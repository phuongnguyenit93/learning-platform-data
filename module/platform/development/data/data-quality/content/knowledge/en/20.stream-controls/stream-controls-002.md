# Event-Level and Time-Window Quality Checks

## 1. Why Does a Data Stream Need Two Levels of Checks?

In a **DATA_QUALITY** system, transactions arrive continuously from applications, POS terminals, or CDC pipelines. Each event can be checked as soon as it arrives: does it have a source key, valid format, valid amount, existing reference, no conflicting event version, and sufficient evidence to reach a conclusion? However, even when many events PASS, **the stream over time** may still be missing a source, suffer a sudden volume drop, arrive late, or experience distribution drift.

For example, the system receives events with `event_time` in **10:00–10:05 UTC**:

- Four events have valid amounts and check out as PASS.
- One event has `SALE amount=-20` and fails (`FAIL`).
- One expected event has not yet arrived before the window is finalized.
- The broker redelivers a duplicate copy of an already received event, making physical messages outnumber logical events.

If you only compute **event-level validity**, the system catches the negative amount but cannot reliably tell that an expected event is missing. If you only compute `COUNT(*)` per window, redeliveries can falsely make counts match. If you only score quality at ingestion time, event-time data arriving after the window was published can change results without an auditable history.

Therefore, we must distinguish:

1. **Event-level DQ checks:** determine outcome `PASS`, `FAIL`, `NOT_EVALUATED`, or `NOT_APPLICABLE` for each rule against exactly one logical event/version; with reason/evidence and policy.
2. **Time-window DQ checks:** aggregate events belonging to an **event-time** interval, measuring error rates, completeness, duplicates, late arrivals, control totals, stability, and release readiness.
3. **Source and stream controls (stream/pipeline controls):** monitor heartbeats, watermarks, offsets/sequences, idle partitions, lag, retries, downstream publishing, and quiescence state.

**Results from one level must never substitute for the other two levels.** A window with zero FAIL events might be missing an entire source. A PASS event does not prove the event met its SLA. A high PASS rate in a window does not justify ignoring a critical FAIL.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **event time, ingestion time, processing time, publish time** and explain why event-time windows are not processing-time windows.
2. Design event-level rules and window-level metrics with exact **grain, numerator, denominator, and applicability conditions**.
3. Understand **watermarks, out-of-order arrivals, allowed lateness, late-after-final, provisional/final windows, and corrections**; avoid treating watermarks as proof that all source events have arrived.
4. Preserve correctness during broker redeliveries, ID conflicts, CDC updates, reprocessing, or at-least-once downstream sinks.
5. Compute a hands-on metric set using **PostgreSQL** and **Java 17**, distinguishing two window publication times.
6. Design quality gates, dashboards, alerts, quarantine, DLQ, replay/backfill, and evidence for late-arriving data.

## 2. Lock Down the Event Contract and Clocks Before Writing Rules

### 2.1. Minimal Event Envelope

A logical event in our example has these fields:

```json
{
  "source_system": "POS",
  "tenant_id": "training",
  "event_id": "e05",
  "source_event_version": "v1",
  "event_type": "SALE",
  "event_time": "2026-12-09T10:04:40Z",
  "amount": "120.00",
  "currency": "VND",
  "schema_version": "sales-v1",
  "payload_signature": "sig05"
}
```

`event_time` must be clearly defined by the producer (e.g., **when the business event occurred**), not filled in by the consumer with `now()` if the source timestamp is missing. In production, if timestamps come from clients, monitor clock skew, millisecond/second units, timezones, and valid bounds.

**Logical identity** must be scoped. In this lesson, all messages share one `source_system`, `tenant_id`, event type, and source version `v1`, so `event_id` is used for brevity. In real systems:

```text
(source_system, tenant_id, event_id, source_event_version)
```

is typically part of the identifying key. Broker retries carry different `receipt_id`s but **do not create a new business event**. Source revision `v2` may be a valid correction requiring separate valid-time/version rules. If the same identity/version carries a different payload, that is a **conflict** requiring both copies to be preserved and investigated; never blindly pick the last arrival.

### 2.2. Four Different Timestamps

| Field | Meaning | Used For |
|---|---|---|
| `event_time` | Business occurrence time per source contract. | Assigning **event-time window**, business ordering, and freshness. |
| `ingested_at` | Time the system received the first receipt or raw record at the ingestion boundary. | Computing arrival delay, detecting late events. |
| `processed_at` | When the evaluator/stream worker evaluates checks and transitions state. | Processing lag, rule-evaluation SLA. |
| `published_at` | When the result/window is committed and consumable. | Publication SLA, audit version, correction/retraction. |

For an event:

\[
\mathrm{ArrivalDelay}=\mathrm{ingested\_at}-\mathrm{event\_time}.
\]

If `event_time` comes from an unsynchronized clock, the difference may be negative; never apply `ABS(delay)` or clamp to 0 to hide the error. Separate **clock skew** from event lateness, and document which clock is authoritative.

For a window, `window_end` is an **event-time boundary**—it does not imply that by that wall-clock instant all data has arrived or results must be published.

### 2.3. Half-Open Tumbling Windows

In the example, define **non-overlapping 5-minute windows**, UTC timezone:

\[
W_k=[t_0+5k\text{ minutes},\,t_0+5(k+1)\text{ minutes}).
\]

| Window | Event-Time Interval | Note |
|---|---|---|
| `W0` | `[10:00:00,10:05:00)` | Event at `10:04:59.999` belongs to W0. |
| `W1` | `[10:05:00,10:10:00)` | Event at **exactly 10:05:00** belongs to W1. |

Half-open boundaries prevent double counting events on the edge. A window does **not** automatically have a logical record simply because no message arrived; measuring completeness requires an independent expected population/heartbeat/sequence manifest.

### 2.4. Other Window Types

| Type | Characteristics | Control Implications |
|---|---|---|
| **Tumbling** | Fixed, non-overlapping windows. | Each event-time point belongs to exactly one window per key. |
| **Hopping/sliding** | Windows may overlap. | One event can belong to multiple windows: do not SUM window counts and call it a unique daily count. |
| **Session** | Grouped by inactivity gaps between events. | Late events can bridge two sessions, changing window identity and prior outputs. |
| **Processing-time window** | Grouped by when the worker processes records. | Results depend on speed/lag/replay and do not directly represent business intervals. |

The SQL and Java examples in this lesson use **event-time tumbling windows**; if a consumer requires hopping or session windows, membership, correction, and deduplication rules must change accordingly.

## 3. Watermark, Allowed Lateness, and When Is a Window “Closed”?

### 3.1. Watermark Does Not Mean All Events Have Arrived

A **watermark** `WM=T` is an event-time progress signal of a source/stream operator: the system **predicts/asserts by contract** that few events with timestamps before `T` will still appear. It is **not an absolute proof** that late data cannot arrive; if a source lags or clocks drift, older events can still arrive after the watermark.

In a multi-partition pipeline, an operator’s merged watermark is typically governed by the **slowest active partition watermark**. You need an explicit **idle source** policy: do not let a temporarily silent partition stall the watermark forever, yet do not assume idle means the source has finished emitting all expected events.

### 3.2. Allowed Lateness and Provisional/Final Windows

An operational model in this lesson:

1. Events arriving before window end while the processor is active contribute to the open result.
2. Events arriving after `window_end` but before finalization by watermark/grace are **late relative to window end**, still admitted into the held aggregate, and can emit provisional updates.
3. Events arriving **after finalization** are **late-after-final**. Do not silently slip them into signed-off results; depending on policy, send to side output/quarantine or publish a **correction version** after re-evaluation.

Our learning model specifies an **event-time grace / allowed lateness = 3 minutes**, and the controller finalizes only when the watermark reaches/passes `window_end + grace` per engine boundary semantics. **At what wall-clock time** finalization occurs depends on watermark velocity—never use `window_end + 3 minutes` on the wall clock as a hardcoded schedule.

**Example:** W0 ends at event time 10:05, so the post-grace closing threshold in event time is 10:08. If the watermark has not reached 10:08 even when wall-clock time is 10:11, W0 may still not be eligible to finalize. Conversely, watermarks can advance quickly if the source emits reliable heartbeats/progress signals.

### 3.3. Independently Committed Training Cutoffs

To reconcile metrics consistently in SQL/Java without running a live stream engine, the lesson provides **two snapshot cutoffs committed by the controller**:

| Window | Event-Time End | After Grace, Controller Finalizes at Wall-Clock | Events Arriving After This Cutoff |
|---|---|---|---|
| W0 | 10:05 UTC | **10:12 UTC** | Must enter correction/late path per policy. |
| W1 | 10:10 UTC | **10:13 UTC** | Must enter correction/late path per policy. |

Assume the controller received **eligible watermark/progress signals at these times**. The 10:12/10:13 timestamps here are **recorded actual finalization times**—do not infer that systems always finalize 7 or 3 minutes late. The PostgreSQL demo uses these timestamps as **snapshot cutoffs**, rather than attempting to emulate all semantics of Apache Flink/Kafka Streams.

### 3.4. Late Arrival vs. Out-of-Order vs. Slow Processing

| Phenomenon | Example | Assessment |
|---|---|---|
| **Out-of-order** | A W0 event arrives after the first W1 event while W0 is still open. | Still processed by **event time** if policy and watermark allow. |
| **Late-after-final** | Event has `event_time` in W0 but is ingested after W0’s final snapshot. | Do not silently mutate old final output; correction/replay. |
| **Processing lag** | Receipt ingested at 10:01 but evaluated at 10:07. | Breaches processing SLA if over threshold; not equivalent to late source arrival. |
| **Source occurrence delay** | Business action occurred late relative to source schedule. | Needs a separate expected-event schedule, not inferred from ingest delay. |
| **Future timestamp / clock skew** | Event time lies far in the future relative to receive time. | Timestamp/clock-skew rule; prevent advancing watermark excessively. |
| **Redelivery** | Broker redelivers same event ID/version/payload. | Do not increment logical event or window counts. |

### 3.5. Do Not “Silently Drop” Late-After-Final Events

If an event arrives after finalization:

- Write a **late event receipt** with `window_id, original_run, source_event_time, ingested_at, watermark/cutoff, and reason`.
- Validate identity, schema, security, and rules just like any other event.
- Explicitly decide among **correction/upsert, retraction + new value, side output, restricted quarantine, or business rejection**.
- Record outcome and consumer impact; track **late-after-final count/rate** by source/window.
- If the source contract requires window completeness, late-after-final arrivals may prove the source watermark is untrustworthy and trigger an incident.

Never label a valid late event as **amount invalid**; timeliness and validity are independent dimensions.

## 4. Practice Dataset: 14 Receipts, 12 Logical Events, Two Windows

All events occur on **2026-12-09**, source POS, tenant training, event type SALE, currency VND; timestamps below are in **UTC**. The `payload_signature` of both redeliveries has been verified as matching the source version and canonical payload of the original receipts.

### 4.1. List of Raw Receipts

| Receipt | Event | Event Time UTC | Ingested At UTC | Amount VND | Meaning |
|---|---|---|---|---:|---|
| r01 | e01 | 10:00:15 | 10:00:20 | 100 | PASS, W0. |
| r02 | e02 | 10:01:05 | 10:01:08 | 200 | PASS, W0. |
| r03 | e03 | 10:02:00 | 10:02:03 | **−20** | FAIL `NEGATIVE_SALE_AMOUNT`, W0. |
| r04 | e04 | 10:03:30 | 10:03:32 | 150 | PASS, W0. |
| r05 | e05 | 10:04:40 | **10:06:20** | 120 | PASS, W0, **arrives after W0 end** but before final. |
| r06 | e06 | 10:05:10 | 10:05:11 | 70 | PASS, W1. |
| r07 | e07 | 10:06:10 | 10:06:12 | **NULL** | FAIL `MISSING_AMOUNT`, W1. |
| r08 | e08 | 10:07:00 | 10:07:03 | 100 | PASS, W1. |
| r09 | e09 | 10:08:00 | 10:08:02 | 90 | PASS, W1. |
| r10 | e10 | 10:09:40 | **10:11:05** | 50 | PASS, W1, arrives after W1 end but before final. |
| r11 | e11 | 10:02:20 | **10:13:00** | 80 | Validity PASS, W0, **late-after-final**. |
| r12 | e12 | 10:08:30 | **10:14:00** | 110 | Validity PASS, W1, **late-after-final**. |
| r13 | e02 | 10:01:05 | 10:05:30 | 200 | Verified duplicate receipt of e02. |
| r14 | e09 | 10:08:00 | 10:12:30 | 90 | Verified duplicate receipt of e09. |

**Table order is not processing order.** Sort by `ingested_at`/receipt sequence to simulate arrival order; placing r13 and r14 at the bottom is solely for easy identification of redeliveries. Every event is assigned to a window by **`event_time`**, not by row order or ingestion time.

### 4.2. Expected Manifest for Completeness Checks

Assume the producer provides an **independent, authenticated manifest** containing:

```text
W0 expected event IDs: e01, e02, e03, e04, e05, e11
W1 expected event IDs: e06, e07, e08, e09, e10, e12
```

Each window expects **6 logical events**. The manifest only serves **presence/coverage**; it **does not assert that events PASS**. In real streams, not every source has an expected ID list; when no reliable manifest/sequence contract exists, never take observed events as expected and claim 100% completeness.

### 4.3. Outcomes of Rule `SALE_AMOUNT_VALIDITY`

In the example:

```text
PASS: amount is non-NULL and amount >= 0 (same VND, SALE, valid schema)
FAIL_MISSING_AMOUNT: amount IS NULL
FAIL_NEGATIVE_SALE_AMOUNT: amount < 0
```

These rules only illustrate **amount completeness/validity**. They do not prove the amount matches source documents (**accuracy**) or the ledger (**consistency**). Production rules require amount scale/range, event type, reference snapshot, tolerance, and policy version. Each FAIL includes a reason/evidence; never apply `COALESCE(NULL,0)` or `ABS(-20)` to make it PASS.

### 4.4. Two Window-Level Quality Snapshots

**At initial controller finalization** (before processing late-after-final):

| Window | Expected IDs | Unique Seen by Cutoff | PASS | FAIL | Pass / Evaluated | Expected Presence | Valid PASS Amount Sum |
|---|---:|---:|---:|---:|---:|---:|---:|
| W0 | 6 | **5** | **4** | 1 | **80%** | **83.33%** | **570** |
| W1 | 6 | **5** | **4** | 1 | **80%** | **83.33%** | **310** |
| **Total** | **12** | **10** | **8** | **2** | **80%** | **83.33%** | **880** |

In this table, `e11` and `e12` have not arrived yet, so they are **not** counted as `FAIL` on the amount rule; they are **expected-but-missing**, affecting presence/coverage rather than proving invalid amounts.

**After the two late events are verified and a correction version is applied**:

| Window | Expected IDs | Unique Seen | PASS | FAIL | Pass / Evaluated | Expected Presence | Valid PASS Amount Sum |
|---|---:|---:|---:|---:|---:|---:|---:|
| W0 | 6 | **6** | **5** | 1 | **83.33%** | **100%** | **650** |
| W1 | 6 | **6** | **5** | 1 | **83.33%** | **100%** | **420** |
| **Total** | **12** | **12** | **10** | **2** | **83.33%** | **100%** | **1,070** |

**Do not silently replace the initial snapshot row with the new numbers.** It accurately reflects the data known at the earlier cutoff. Corrections should carry `correction_version`, `parent_window_run_id`, `new_snapshot_at`, and evidence of the added events.

### 4.5. Numbers That Must Not Be Equated

- **14 physical receipts** after all deliveries, yet only **12 logical events** because of two redeliveries (e02/e09).
- In the initial final snapshot, **10 distinct events** arrived by the cutoffs (5 W0 + 5 W1); **2 expected events had not arrived**.
- **2 FAILs** are events evaluated as invalid (e03/e07), **not** including the two missing events.
- **2 late-after-final arrivals** (e11/e12) have valid amounts but breach timeliness/window finality expectations.
- **2 out-of-order / after-window-end-before-final arrivals** (e05/e10) are still included in the initial snapshot because the controller had not finalized the windows yet.
- The total `1,070` is the **sum of amounts on PASS events**, not ledger-verified revenue, nor the SUM of all amounts including negative e03.

### 4.6. Timeline Illustration

```mermaid
flowchart LR
    A["Event time W0: 10:00–10:05"] --> B["Event time W1: 10:05–10:10"]
    A --> C["e05 received 10:06:20; W0 not yet final"]
    B --> D["e10 received 10:11:05; W1 not yet final"]
    C --> E["W0 finalized 10:12"]
    D --> F["W1 finalized 10:13"]
    E --> G["e11 received 10:13; W0 correction"]
    F --> H["e12 received 10:14; W1 correction"]
```

**Diagram Limitation:** the diagram focuses on the path of the two late events; it does not depict all watermark values, broker offsets, or the ordering of all 14 receipts. A real engine must record watermarks/cutoffs and event/receipt IDs for reproducibility.

## 5. Designing Event-Level Rules: Correct Identity, Conclusions, and Evidence

An ineligible event should never be “patched to pass” just to make window aggregates look clean. Event-level DQ is the foundation of window-level DQ.

### 5.1. Essential Rules for a SALE Event

| Illustrative Rule ID | Dimension / Function | When PASS | When FAIL or Unable to Evaluate |
|---|---|---|---|
| `DQ-ENVELOPE` | Schema / completeness | Source, tenant, event ID/version, event time, and schema are identified. | Parse/envelope FAIL; do not fabricate an event ID from an unreadable payload. |
| `DQ-TIME-DOMAIN` | Validity / timeliness | Event time is valid, timezone correct, no abnormal future skew. | Out-of-domain timestamp or clock skew needing triage. |
| `DQ-IDEMPOTENCY` | Uniqueness | Only one logical version accepted; verified redeliveries not recounted. | Same ID/version but different payload: conflict, quarantine. |
| `DQ-AMOUNT-REQUIRED` | Completeness | Amount is non-NULL when SALE requires amount. | e07 NULL amount → **FAIL**, do not treat as 0. |
| `DQ-AMOUNT-VALID` | Validity | Amount is numeric, matches currency/type and approved domain. | e03 negative amount → **FAIL**. If amount is missing, dependent validation may be `NOT_EVALUATED` while required rule FAILS. |
| `DQ-LEDGER-MATCH` | Consistency / accuracy context | Order/ledger reconciles on same version, currency, cutoff, and tolerance. | Mismatch with evidence → FAIL; ledger not past watermark → NOT_EVALUATED. |
| `DQ-ARRIVAL-SLA` | Timeliness | Received before the deadline for that event/source/partition. | Arrives past SLA → FAIL timeliness, even if amount is PASS. |
| `DQ-SECURITY-CONTRACT` | Governance | Payload contains only data permitted to store/sink. | Violation → restricted quarantine; do not print raw payload in alerts. |

Do not equate `MISSING_AMOUNT` with `LEDGER_NOT_READY`. The first has evidence of a **missing mandatory field** and can immediately FAIL completeness. The second cannot yet determine whether it matches the ledger; the ledger check is **NOT_EVALUATED**, and a dependency availability alert may fire.

### 5.2. Results at the Right Grain

A final rule result record should be keyed by:

```text
(run_id, source_system, tenant_id,
 event_id, source_event_version, rule_id, rule_version)
```

with metadata `outcome, reason_code, evidence_ref, event_time, ingested_at, evaluated_at, source_snapshot_id, reference_snapshot_id, policy_version`. Store attempts/retries in a separate relation or keyed with `attempt_id`; never JOIN all attempts into the denominator and call them events.

**Outcomes must have a well-defined domain:**

- `PASS`: rule evaluated and no contract violation found.
- `FAIL`: evidence shows the rule was violated; retain reason/evidence.
- `NOT_EVALUATED`: rule could not reach a conclusion due to unready dependencies/source/manifest, unreached cutoff, or evaluator error.
- `NOT_APPLICABLE`: rule does not apply to this event type/subject per approved policy.
- **Missing final result:** distinct from an explicit `NOT_EVALUATED` row; detected when reconciling expected applicability against results.

In the golden dataset, for simplicity of calculation we use **one composite event rule `SALE_AMOUNT_VALIDITY`**, where both negative and NULL amounts are **FAIL with distinct reasons**. Because all 12 received events have this conclusion, `evaluated=received unique` in the snapshots. Production may have many rules with varying applicability and coverage; never infer that evaluating one rule means all rules were evaluated.

### 5.3. Quarantine, Retry, and Review Are Operational Decisions, Not Every Rule’s Outcome

| Event-Level Signal | Suggested Decision | Why |
|---|---|---|
| e03: negative SALE amount | **Quarantine** | Retrying the exact same payload will not fix a deterministic error. |
| e07: missing mandatory amount | **Quarantine / source correction** | Do not default to 0 to compute totals. |
| e05: valid amount, after window end but before final | **Accept into W0** | Event time belongs to W0; controller is still open. |
| e10: valid amount, after window end but before final | **Accept into W1** | Window still accepts late-within-grace. |
| e11/e12: valid amount, after final | **Correction / side output** | Do not silently overwrite published numbers. |
| Verified duplicate e02/e09 | **Dedupe / ack** | Do not create a new event or inflate window count. |
| Same ID/version, payload conflict | **Identity quarantine / review** | Valid representative not yet determined. |
| Ledger service 503 on another rule | **Bounded retry + NOT_EVALUATED** | Insufficient conditions to conclude consistency. |

An event passing amount checks **does not mean it passed timeliness**. A late-after-final event must still pass schema, identity, reference, and security checks before applying a correction—never accept everything merely because the amount is positive.

## 6. Designing Window-Level Metrics with Unambiguous Denominators

### 6.1. A Window Has Multiple Observed Populations

Let `w` denote a window:

- `N_w`: number of **expected event IDs** in an authoritative manifest, if one exists.
- `R_w`: number of **physical receipts** observed at cutoff, including verified redeliveries.
- `O_w`: number of **identity-valid distinct logical events** observed in the snapshot.
- `M_w`: number of expected event IDs matched to observed within the same window/partition.
- `X_w`: number of observed logical events **outside expected scope**.
- `P_w`: number of events concluding `PASS` for the applicable rule.
- `F_w`: number of events concluding `FAIL`.
- `U_w`: number of observed applicable events **without a PASS/FAIL conclusion**, including explicit NOT_EVALUATED or missing results.
- `L_w`: number of logical events arriving **after window finalization**.

**Formulas are valid only once grain and population are verified.** `O_w=P_w+F_w+U_w` holds if a composite rule applies to all observed logical events, produces one final outcome per event, has no identity conflicts, and no out-of-applicability events. If `NOT_APPLICABLE` exists, separate the applicability denominator.

### 6.2. Pass Rate, Failure Rate, and Evaluation Coverage

\[
\mathrm{PassAmongEvaluated}_w
=\frac{P_w}{P_w+F_w},\quad P_w+F_w>0.
\]

\[
\mathrm{RuleCoverageOnObserved}_w
=\frac{P_w+F_w}{\mathrm{ApplicableObserved}_w}.
\]

\[
\mathrm{ConfirmedPassOnExpected}_w
=\frac{P_w^{\text{matched expected}}}{N_w},
\quad N_w>0.
\]

In the golden dataset **at the initial final snapshot**:

- W0: `P=4,F=1` ⇒ **pass among evaluated 80%**.
- W1: `P=4,F=1` ⇒ **80%**.
- The composite amount rule concludes on all 5 observed events per window ⇒ **event-rule evaluation coverage on observed = 100%**.
- Expected presence is `M/N=5/6≈83.33%`, **not** 100%.

Having rules evaluate every **received** event does not prove that **unarrived** events were evaluated. Never report “100% of source data checked” based solely on a results table that omits missing expected IDs.

### 6.3. Presence/Uniqueness and Late Metrics

\[
\mathrm{ExpectedPresence}_w
=\frac{M_w}{N_w},\qquad N_w>0.
\]

\[
\mathrm{VerifiedRedeliverySurplus}_w
=R_w-O_w
\]

**only if** every receipt maps to an in-scope logical event, duplicates are verified, and there are no parse failures/conflicts/unexpected items. Otherwise, measure excess receipts via a separate mapping table and report `identity_coverage`; never treat simple subtraction as proof of duplicates.

Across **all 14 receipts** after late corrections, there are two verified redeliveries out of 12 logical events:

\[
\mathrm{RedeliverySurplusRate}
=\frac{2}{14}\approx14{.}29\%.
\]

Late-after-final rate on the **logical event cohort** once all receipts in the example have arrived:

\[
\mathrm{LateAfterFinalRate}
=\frac{2}{12}\approx16{.}67\%.
\]

This rate **differs** from late-relative-to-window-end: four events were ingested after window end (e05, e10, e11, e12), yet only two arrived **after finalization**. Arrival delay or SLA metrics also differ, because an event may have `ingested_at` after window end yet still be within grace and within source SLA.

**If no manifest exists**, expected presence is `N/A`/`NOT_EVALUATED_NO_REFERENCE`; you may monitor heartbeats, sequence gaps, or source watermarks, but never claim to have measured full event completeness.

### 6.4. Control Totals Must Neither Ignore NULL Amounts Nor Count Redeliveries

In the example:

\[
\mathrm{ValidPassAmountSum}_w
=\sum_{e\in w:\mathrm{outcome}(e)=PASS}\mathrm{amount}(e).
\]

At the initial final snapshot, W0 = **570**, W1 = **310**. After correction, W0 = **650**, W1 = **420**.

**Conclusion Boundary:** `ValidPassAmountSum` is not an independent control total proving ledger balance; it is merely the SUM of events passing the amount rule. To use `BC-CONTROL-TOTAL`, the producer must supply an independent **expected amount sum** scoped to the exact window/currency/event type, with eligible record counts and handling of failed/pending records. Never convert e07’s NULL amount to 0 and call `SUM(raw amount)` sufficient control.

Especially with sliding windows, one event can contribute to multiple windows. To compute a daily total, use a **non-overlapping partition** or deduped event set—never sum overlapping windows and call it revenue.

### 6.5. Metric Overview

| Group | Metric | Denominator and Notes |
|---|---|---|
| **Completeness** | Expected presence, missing IDs, source heartbeat completeness. | Expected manifest/sequence contract, not just observed. |
| **Rule-level validity** | PASS/FAIL/NOT_EVALUATED per rule, per window. | Applicable evaluated, with separate coverage. |
| **Uniqueness** | Verified duplicate receipt count, same-ID conflict count. | Physical receipts and logical identities have different grains. |
| **Timeliness** | Arrival delay p95/p99, late-after-final rate, processing lag. | Event cohort, cutoff/watermark, and properly scoped SLA. |
| **Control total** | Valid amount sum, expected amount delta if available. | Same currency, sign, time scope, source semantics. |
| **Distribution** | Event count/rate by source/channel, baseline drift. | Min sample, source mix, and seasonality. |
| **Pipeline** | Watermark lag, idle input partitions, replay/side-output backlog. | Do not treat empty queues as source complete. |
| **Audit** | Corrected windows, revision count, post-correction SLA. | Separate original vs. corrected output versions. |

### 6.6. Empty Windows Must Not Auto-Claim 100% Clean

If `O_w=0`:

- `P/(P+F)` is undefined; report **N/A** rather than 0% or 100%.
- If a manifest expects `N_w>0` and the snapshot is closed, **presence=0%** and source completeness may FAIL.
- If the contract allows windows with **no events**, use a verified source heartbeat/empty-window marker to mark **EXPECTED_EMPTY**; still monitor source liveness.
- If neither manifest nor heartbeat exists, there is **insufficient evidence** to tell “no transactions” from “lost source”. Record `NOT_EVALUATED_NO_SOURCE_EVIDENCE`.

## 7. Stateful Processing Flow and Correction Mechanisms

### 7.1. Overall Processing Diagram

```mermaid
flowchart TD
    A["Broker/source + raw receipt"] --> B["Durable inbox + schema/envelope"]
    B --> C["Dedupe & source identity/version"]
    C --> D{"Preflight valid?"}
    D -->|"No"| E["Quarantine + evidence + owner"]
    D -->|"Yes"| F["Event-level rules: PASS/FAIL/NOT_EVALUATED"]
    F --> G["Assign event-time window"]
    G --> H["Window state by key + event ID"]
    H --> I{"Before finalization?"}
    I -->|"Yes"| J["Provisional aggregate/update"]
    I -->|"No"| K["Late side output/correction request"]
    J --> L["Watermark + grace + manifest controls"]
    L --> M{"Window ready?"}
    M -->|"Not yet"| N["WAIT/NOT_EVALUATED + monitor"]
    M -->|"Eligible"| O["Finalize version + quality gate"]
    O --> P["Transactional outbox / sink"]
    K --> Q["Validate + approved correction version"]
    Q --> P
    E --> R["Quarantine/retry/review metrics"]
    N --> R
    O --> R
    Q --> R
```

**Key Point:** A–P is an **at-least-once processing model with idempotency**, not a universal exactly-once promise across brokers/databases/external sinks. Before ACKing the source, durably persist receipt/idempotency and route/aggregate transaction/outbox per platform capabilities. A crash after commit but before ACK can trigger redelivery; consumers must recognize it and avoid multiplying business effects.

### 7.2. State Machine of a Window Version

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> PROVISIONAL: Event rules + aggregate
    PROVISIONAL --> PROVISIONAL: New/reordered event within grace
    PROVISIONAL --> FINAL_CANDIDATE: Watermark/grace reached
    FINAL_CANDIDATE --> FINAL: Manifest/policy ready
    FINAL_CANDIDATE --> HOLD: Missing expected/critical FAIL
    HOLD --> FINAL: Approved resolution/exception for same version
    FINAL --> CORRECTION_PENDING: Late-after-final arrives
    CORRECTION_PENDING --> REEVALUATING: Approved new run/version
    REEVALUATING --> FINAL_CORRECTED: Correction gate complete
    REEVALUATING --> HOLD: Still failed
    FINAL_CORRECTED --> [*]
```

**Explicitly distinguish “event-time finalizable” from “business certified”:** reaching watermark/grace may allow **closing an aggregate version**, yet does not guarantee expected completeness or zero critical FAILs. In the example, W0/W1 have initial finalized snapshots per the controller, but presence per window is only 83.33% and each window has one amount FAIL; the quality gate for **CERTIFIED/BUSINESS_PUBLISH** may need to `HOLD`. You can store **FINAL_WITH_DQ_FAILURE** for monitoring without releasing it as certified data.

### 7.3. Upsert, Append, and Retraction

When event e11 arrives after the first W0 version was published:

- **Upsert by stable window key:** emit `(source,tenant,window_start,window_end,rule_set_version,revision=2)` with the new count/sum; the sink keeps the latest version per revision policy.
- **Retract previous + emit new:** emit a compensating retraction event for the old result plus the new result; consumers must understand update semantics rather than adding both as revenue.
- **Side output/quarantine:** retain the event and evidence without modifying reports if policy forbids direct corrections; open an incident/backfill.

Do not apply one update style arbitrarily to every consumer. Dashboards can upsert, while transaction ledgers typically require dedicated correction/adjustment semantics. Whenever an earlier snapshot has already informed decisions, store **before/after, owner, cutoff, downstream impact, reason, and approval**.

### 7.4. Retries and State Must Not Multiply Events

Event e02 has two receipts. Running `COUNT(*)` over broker messages each time the window updates could count e02 twice in W0, falsely inflating accepted amount by **200**. The system must enforce **idempotency before aggregation**, recording event ID/version in state or using sinks with unique constraints on business identity.

If the source emits a correction version v2 for e02 with amount 210, that is **not** a transport duplicate. Per contract, v1 may need to be replaced by v2, raising the amount sum by 10 while **not increasing logical event count**. In append-only change-event models, you may need to emit a delta/correction rather than updating raw records. Revision rules must be versioned, never merely picking whichever event has the largest `ingested_at`.

## 8. PostgreSQL 14+: Reproducing Both Snapshots Without Counting Redeliveries

The following query **runs standalone on PostgreSQL 14+** because it uses `date_bin`. It simulates reconciling **two snapshots of the same two event-time windows**. SQL does not replace a watermark engine: `finalized_at` timestamps are assumed to come from the controller, while the query **reconstructs the receipts observable by each snapshot**, checks uniqueness, and aggregates metrics.

### 8.1. Self-Contained Dataset and Snapshot Rules

```sql
WITH
raw_receipts(
    receipt_id, event_id, event_time, ingested_at,
    amount, payload_signature, source_event_version
) AS (
    VALUES
        ('r01'::text, 'e01'::text,
         TIMESTAMPTZ '2026-12-09 10:00:15+00',
         TIMESTAMPTZ '2026-12-09 10:00:20+00',
         100::numeric, 'sig01'::text, 'v1'::text),
        ('r02','e02','2026-12-09 10:01:05+00',
         '2026-12-09 10:01:08+00',200,'sig02','v1'),
        ('r03','e03','2026-12-09 10:02:00+00',
         '2026-12-09 10:02:03+00',-20,'sig03','v1'),
        ('r04','e04','2026-12-09 10:03:30+00',
         '2026-12-09 10:03:32+00',150,'sig04','v1'),
        ('r05','e05','2026-12-09 10:04:40+00',
         '2026-12-09 10:06:20+00',120,'sig05','v1'),
        ('r06','e06','2026-12-09 10:05:10+00',
         '2026-12-09 10:05:11+00',70,'sig06','v1'),
        ('r07','e07','2026-12-09 10:06:10+00',
         '2026-12-09 10:06:12+00',NULL::numeric,'sig07','v1'),
        ('r08','e08','2026-12-09 10:07:00+00',
         '2026-12-09 10:07:03+00',100,'sig08','v1'),
        ('r09','e09','2026-12-09 10:08:00+00',
         '2026-12-09 10:08:02+00',90,'sig09','v1'),
        ('r10','e10','2026-12-09 10:09:40+00',
         '2026-12-09 10:11:05+00',50,'sig10','v1'),
        ('r11','e11','2026-12-09 10:02:20+00',
         '2026-12-09 10:13:00+00',80,'sig11','v1'),
        ('r12','e12','2026-12-09 10:08:30+00',
         '2026-12-09 10:14:00+00',110,'sig12','v1'),
        ('r13','e02','2026-12-09 10:01:05+00',
         '2026-12-09 10:05:30+00',200,'sig02','v1'),
        ('r14','e09','2026-12-09 10:08:00+00',
         '2026-12-09 10:12:30+00',90,'sig09','v1')
),
windows(window_start, finalized_at) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-09 10:00:00+00',
         TIMESTAMPTZ '2026-12-09 10:12:00+00'),
        (TIMESTAMPTZ '2026-12-09 10:05:00+00',
         TIMESTAMPTZ '2026-12-09 10:13:00+00')
),
expected(event_id, window_start) AS (
    VALUES
        ('e01'::text,TIMESTAMPTZ '2026-12-09 10:00:00+00'),
        ('e02','2026-12-09 10:00:00+00'),
        ('e03','2026-12-09 10:00:00+00'),
        ('e04','2026-12-09 10:00:00+00'),
        ('e05','2026-12-09 10:00:00+00'),
        ('e11','2026-12-09 10:00:00+00'),
        ('e06','2026-12-09 10:05:00+00'),
        ('e07','2026-12-09 10:05:00+00'),
        ('e08','2026-12-09 10:05:00+00'),
        ('e09','2026-12-09 10:05:00+00'),
        ('e10','2026-12-09 10:05:00+00'),
        ('e12','2026-12-09 10:05:00+00')
),
window_snapshots AS (
    SELECT
        'INITIAL'::text AS snapshot,
        w.window_start, w.finalized_at,
        w.finalized_at AS as_of
    FROM windows AS w
    UNION ALL
    SELECT
        'CORRECTED'::text AS snapshot,
        w.window_start, w.finalized_at,
        TIMESTAMPTZ '2026-12-09 10:15:00+00' AS as_of
    FROM windows AS w
),
scoped_receipts AS (
    SELECT
        s.snapshot, s.window_start, s.finalized_at,
        r.receipt_id, r.event_id,
        r.event_time, r.ingested_at,
        r.amount, r.payload_signature, r.source_event_version
    FROM window_snapshots AS s
    JOIN raw_receipts AS r
      ON date_bin(
          INTERVAL '5 minutes', r.event_time,
          TIMESTAMPTZ '2026-12-09 10:00:00+00'
      ) = s.window_start
     AND r.ingested_at <= s.as_of
),
receipt_profile AS (
    SELECT
        snapshot, window_start, event_id,
        COUNT(*) AS receipt_n,
        COUNT(DISTINCT (
            event_time, amount, payload_signature,
            source_event_version
        )) AS payload_variants
    FROM scoped_receipts
    GROUP BY snapshot, window_start, event_id
),
ranked AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY r.snapshot, r.window_start, r.event_id
            ORDER BY r.ingested_at, r.receipt_id
        ) AS receipt_rank
    FROM scoped_receipts AS r
    JOIN receipt_profile AS p
      ON p.snapshot = r.snapshot
     AND p.window_start = r.window_start
     AND p.event_id = r.event_id
    WHERE p.payload_variants = 1
),
canonical AS (
    SELECT
        snapshot, window_start, event_id,
        amount, ingested_at,
        CASE
            WHEN amount IS NULL THEN 'FAIL_MISSING_AMOUNT'
            WHEN amount < 0 THEN 'FAIL_NEGATIVE_SALE_AMOUNT'
            ELSE 'PASS'
        END AS outcome
    FROM ranked
    WHERE receipt_rank = 1
),
receipt_metrics AS (
    SELECT
        s.snapshot, s.window_start,
        COALESCE(SUM(p.receipt_n),0) AS raw_receipts_n,
        COALESCE(SUM(p.receipt_n - 1) FILTER (
            WHERE p.payload_variants = 1
        ),0) AS verified_redelivery_surplus,
        COUNT(p.event_id) FILTER (
            WHERE p.payload_variants > 1
        ) AS conflicting_event_ids
    FROM window_snapshots AS s
    LEFT JOIN receipt_profile AS p
      ON p.snapshot = s.snapshot
     AND p.window_start = s.window_start
    GROUP BY s.snapshot, s.window_start
),
event_metrics AS (
    SELECT
        s.snapshot, s.window_start,
        COUNT(c.event_id) AS observed_unique_n,
        COUNT(c.event_id) FILTER (
            WHERE c.outcome = 'PASS'
        ) AS pass_n,
        COUNT(c.event_id) FILTER (
            WHERE c.outcome <> 'PASS'
        ) AS fail_n,
        COALESCE(SUM(c.amount) FILTER (
            WHERE c.outcome = 'PASS'
        ),0::numeric) AS valid_pass_amount_sum,
        COUNT(c.event_id) FILTER (
            WHERE c.ingested_at > s.finalized_at
        ) AS late_after_final_n
    FROM window_snapshots AS s
    LEFT JOIN canonical AS c
      ON c.snapshot = s.snapshot
     AND c.window_start = s.window_start
    GROUP BY s.snapshot, s.window_start
),
expected_metrics AS (
    SELECT
        s.snapshot, s.window_start,
        COUNT(e.event_id) AS expected_n,
        COUNT(c.event_id) AS matched_n,
        COUNT(e.event_id) FILTER (
            WHERE c.event_id IS NULL
        ) AS missing_n
    FROM window_snapshots AS s
    JOIN expected AS e
      ON e.window_start = s.window_start
    LEFT JOIN canonical AS c
      ON c.snapshot = s.snapshot
     AND c.window_start = s.window_start
     AND c.event_id = e.event_id
    GROUP BY s.snapshot, s.window_start
),
unexpected_metrics AS (
    SELECT
        s.snapshot, s.window_start,
        COUNT(c.event_id) FILTER (
            WHERE e.event_id IS NULL
        ) AS unexpected_n
    FROM window_snapshots AS s
    LEFT JOIN canonical AS c
      ON c.snapshot = s.snapshot
     AND c.window_start = s.window_start
    LEFT JOIN expected AS e
      ON e.window_start = s.window_start
     AND e.event_id = c.event_id
    GROUP BY s.snapshot, s.window_start
)
SELECT
    s.snapshot,
    s.window_start,
    e.expected_n, m.observed_unique_n, e.matched_n,
    e.missing_n, x.unexpected_n,
    r.raw_receipts_n, r.verified_redelivery_surplus,
    r.conflicting_event_ids,
    m.pass_n, m.fail_n, m.valid_pass_amount_sum,
    m.late_after_final_n,
    ROUND(
        100 * m.pass_n::numeric /
            NULLIF(m.pass_n + m.fail_n,0), 2
    ) AS pass_among_evaluated_pct,
    ROUND(
        100 * e.matched_n::numeric /
            NULLIF(e.expected_n,0), 2
    ) AS expected_presence_pct,
    CASE
        WHEN r.conflicting_event_ids > 0
            THEN 'NOT_EVALUATED_IDENTITY_CONFLICT'
        WHEN e.missing_n > 0 OR x.unexpected_n > 0
          OR m.fail_n > 0 THEN 'HOLD_DQ'
        ELSE 'ELIGIBLE_FOR_REVIEW'
    END AS window_gate
FROM window_snapshots AS s
JOIN receipt_metrics AS r
  ON r.snapshot = s.snapshot
 AND r.window_start = s.window_start
JOIN event_metrics AS m
  ON m.snapshot = s.snapshot
 AND m.window_start = s.window_start
JOIN expected_metrics AS e
  ON e.snapshot = s.snapshot
 AND e.window_start = s.window_start
JOIN unexpected_metrics AS x
  ON x.snapshot = s.snapshot
 AND x.window_start = s.window_start
ORDER BY s.snapshot, s.window_start;
```

### 8.2. Results to Verify

| Snapshot | Window | Expected | Observed Unique | PASS | FAIL | Presence | PASS Rate | PASS Amount Sum | Late After Final |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| CORRECTED | W0 | 6 | 6 | 5 | 1 | **100.00%** | **83.33%** | **650** | **1** |
| CORRECTED | W1 | 6 | 6 | 5 | 1 | **100.00%** | **83.33%** | **420** | **1** |
| INITIAL | W0 | 6 | 5 | 4 | 1 | **83.33%** | **80.00%** | **570** | **0** |
| INITIAL | W1 | 6 | 5 | 4 | 1 | **83.33%** | **80.00%** | **310** | **0** |

The query sorts alphabetically on the text column `snapshot`: `CORRECTED` before `INITIAL`. Display order does not mean corrected occurred first; in reports, sort by `snapshot_at/revision` instead of lexicographical order.

Additional verification columns:

| Snapshot / Window | Raw Receipts | Verified Redelivery Surplus | Conflicting IDs | Missing / Unexpected | Gate |
|---|---:|---:|---:|---:|---|
| INITIAL W0 | 6 | 1 | 0 | 1 / 0 | HOLD_DQ |
| INITIAL W1 | 6 | 1 | 0 | 1 / 0 | HOLD_DQ |
| CORRECTED W0 | 7 | 1 | 0 | 0 / 0 | HOLD_DQ due to e03 FAIL |
| CORRECTED W1 | 7 | 1 | 0 | 0 / 0 | HOLD_DQ due to e07 FAIL |

**Note:** the final result remains HOLD_DQ even at 100% presence because the two amount FAILs **do not turn into PASS** simply when all data arrives. The DQ gate in this example requires **zero amount FAILs**; other consumers may use rule severity and allow releasing valid partitions/records separately, without discarding failure history.

### 8.3. Why Must This Query Filter Snapshots Before Deduplicating?

`scoped_receipts` filters by `ingested_at <= as_of` **before** grouping and choosing canonical records. Consequently:

- Snapshot INITIAL W0 only sees e01–e05 and duplicate e02; it **cannot “foresee” e11**.
- Snapshot INITIAL W1 only sees e06–e10 and duplicate e09; it **cannot “foresee” e12**.
- Snapshot CORRECTED additionally sees e11/e12; matched presence increases by exactly two events.
- If a conflicting receipt arrives **after** the INITIAL snapshot, the initial conclusion must not be retroactively altered just because the system queries the latest table state.

Running a query over a current raw table without a cutoff causes **look-ahead bias**: a 10:12 report might contain a 10:13 event. Production requires snapshot transactions, high-watermark offsets/sequences, or time-travel tables with guarantees to faithfully reproduce `known_at_time`, rather than relying solely on a client-supplied timestamp column.

### 8.4. Two Safeguards That Must Not Be Omitted

**Identity conflict:** this query excludes events with `payload_variants>1` from canonical records and counts `conflicting_event_ids`. When conflicts exceed 0, **do not publish scores/coverage as certified** for that window; quarantine both raw versions and resolve via source/version contract. Production should count conflicting logical IDs separately so they do not turn into unexplained missing items.

**Applicability:** in this dataset, one rule applies to every event and amount is always classified PASS or FAIL. When multiple rules require reference data, keep `NOT_EVALUATED`, `NOT_APPLICABLE`, and missing final results separate; do not dump all null/reference-lag cases into amount FAIL simply because a conclusion is missing.

### 8.5. Modifying the Dataset to Experiment

Change `r13` to `e02/amount=201` while keeping `event_id=e02` and `source_event_version=v1`. Then `payload_variants(e02)>1`; **do not** use `ROW_NUMBER=1` to pick one arbitrarily. `window_gate` must carry an identity-conflict reason, and the aggregate must not be sent downstream as certified.

Add an event at exactly `10:05:00+00`: `date_bin` places it in **W1**, not W0. If this event is absent from the manifest, it must be flagged **unexpected** rather than assuming the higher count means the source supplied more valid data.

## 9. Production PostgreSQL: From Final Rule Results to Window-Level Quality Gates

In real systems, window metrics must have an **input contract**. Counting only rows scored by an evaluator cannot measure source completeness; using all raw receipts double-counts retries. Separate three relations:

```text
dq_stream_expected_events(
  manifest_id, manifest_version, source_system, tenant_id,
  event_id, source_event_version, event_time,
  expected_window_start, manifest_closed_at
)

dq_stream_event_rule_results_final(
  evaluation_run_id, source_system, tenant_id,
  event_id, source_event_version, event_time,
  first_ingested_at, rule_id, rule_version,
  outcome, reason_code, evidence_ref,
  input_snapshot_id, checked_at
)

dq_stream_window_publications(
  publication_id, source_system, tenant_id, rule_id,
  rule_version, window_start, window_end,
  window_revision, watermark_at_close,
  event_count, pass_count, fail_count, pending_count,
  expected_count, matched_expected_count,
  presence_status, rule_status, publish_status,
  as_of, published_at, parent_publication_id
)
```

**Table names are illustrative interfaces, not pre-existing tables.** Production may use Kafka state stores, Flink keyed state, Iceberg/Delta tables, or other databases, while preserving the same concepts of grain, version, cutoff, expectations, and audit.

### 9.1. Invariants Before Aggregation

Check independently:

1. Each `(source,tenant,event_id,source_event_version)` has one **selected canonical logical event** at the snapshot; source version changes must have a resolution policy.
2. Each `(run,source,tenant,event_id,source_version,rule_id,rule_version)` has at most one **final rule result**. Attempts/retries live in a history table.
3. `event_time` has a clear source of truth and UTC/conversion policy; window assignment uses **event time**, not `checked_at`.
4. `manifest_version` and `rule_version` are consistent per snapshot; an expected ID cannot appear in two expected windows under a tumbling contract.
5. `PASS`/`FAIL`/`NOT_EVALUATED`/`NOT_APPLICABLE` are kept distinct; missing final results never default to PASS/FAIL.
6. `amount/currency` are validated before SUM; if amount is absent, tag `AMOUNT_NOT_EVALUATED`/appropriate FAIL rule and measure coverage.
7. Snapshot/window publications carry **revision and watermark-at-close**, and downstream understands upsert/retraction semantics.

**Preflight check for duplicate final results:**

```sql
SELECT
    evaluation_run_id, source_system, tenant_id,
    event_id, source_event_version,
    rule_id, rule_version,
    COUNT(*) AS duplicate_final_count
FROM dq_stream_event_rule_results_final
WHERE evaluation_run_id = :evaluation_run_id
  AND rule_id = :rule_id
  AND rule_version = :rule_version
GROUP BY
    evaluation_run_id, source_system, tenant_id,
    event_id, source_event_version,
    rule_id, rule_version
HAVING COUNT(*) > 1;
```

If duplicates exist, **block scoring** and verify the final state—never use `MAX(outcome)` or `COUNT(DISTINCT event_id)` to hide conflicting results. Null keys and duplicate expected rows also require separate preflight checks.

### 9.2. Counting PASS/FAIL Alongside Expected Presence Without Losing Absent Events

Suppose a run has a closed **manifest containing expected event IDs** for two windows, with one rule applicability and one selected source version per event. The query below uses a `LEFT JOIN` from expected→final results:

```sql
WITH expected AS (
    SELECT
        e.source_system, e.tenant_id,
        e.event_id, e.source_event_version,
        e.expected_window_start
    FROM dq_stream_expected_events AS e
    WHERE e.manifest_id = :manifest_id
      AND e.manifest_version = :manifest_version
      AND e.source_system = :source_system
      AND e.tenant_id = :tenant_id
),
results AS (
    SELECT
        r.source_system, r.tenant_id, r.event_id,
        r.source_event_version, r.event_time,
        r.first_ingested_at, r.outcome, r.reason_code,
        r.evidence_ref
    FROM dq_stream_event_rule_results_final AS r
    WHERE r.evaluation_run_id = :evaluation_run_id
      AND r.rule_id = :rule_id
      AND r.rule_version = :rule_version
      AND r.source_system = :source_system
      AND r.tenant_id = :tenant_id
),
joined AS (
    SELECT
        e.expected_window_start,
        e.event_id AS expected_event_id,
        r.event_id AS observed_event_id,
        r.outcome,
        r.event_time,
        r.first_ingested_at
    FROM expected AS e
    LEFT JOIN results AS r
      ON r.source_system = e.source_system
     AND r.tenant_id = e.tenant_id
     AND r.event_id = e.event_id
     AND r.source_event_version = e.source_event_version
),
counts AS (
    SELECT
        expected_window_start,
        COUNT(*) AS expected_n,
        COUNT(observed_event_id) AS observed_matched_n,
        COUNT(*) FILTER (WHERE outcome = 'PASS')
            AS pass_n,
        COUNT(*) FILTER (WHERE outcome = 'FAIL')
            AS fail_n,
        COUNT(*) FILTER (
            WHERE outcome = 'NOT_EVALUATED'
        ) AS explicit_not_evaluated_n,
        COUNT(*) FILTER (
            WHERE observed_event_id IS NULL
        ) AS missing_final_n,
        COUNT(*) FILTER (
            WHERE outcome IS NOT NULL
              AND outcome NOT IN (
                  'PASS','FAIL','NOT_EVALUATED','NOT_APPLICABLE'
              )
        ) AS unexpected_outcome_n
    FROM joined
    GROUP BY expected_window_start
)
SELECT
    expected_window_start,
    expected_n, observed_matched_n,
    pass_n, fail_n,
    explicit_not_evaluated_n, missing_final_n,
    unexpected_outcome_n,
    ROUND(
        100 * observed_matched_n::numeric /
            NULLIF(expected_n,0), 2
    ) AS final_result_presence_pct,
    ROUND(
        100 * pass_n::numeric /
            NULLIF(pass_n + fail_n,0), 2
    ) AS pass_among_evaluated_pct
FROM counts
ORDER BY expected_window_start;
```

**Important Distinctions:**

- `observed_matched_n` in this query is the **number of expected events with a final rule result**, not the **number of raw source events arrived**. If raw arrived but the evaluator failed, source presence can exceed final-result presence. To measure source presence, JOIN expected against **canonical received events** independently.
- An explicit `NOT_EVALUATED` row counts toward final-result presence, not toward evaluated PASS/FAIL.
- An expected record **lacking a final result** may be an unarrived event, parse failure, worker lag, or result-store error. It requires a **separate diagnostic status**, not defaulting to missing source.
- `NOT_APPLICABLE` must be handled via an **applicability manifest/policy**. If a rule does not apply to an event, do not leave it in the rule denominator without documenting why; the simplified query assumes the entire set applies.
- If results contain events **outside the expected ID scope**, a left join from expected does not automatically flag unexpected items. You need a reverse anti-join scoped by window/tenant; never check only one side.

### 9.3. Query to Find Results Outside the Manifest

```sql
WITH expected AS (
    SELECT
        source_system, tenant_id,
        event_id, source_event_version
    FROM dq_stream_expected_events
    WHERE manifest_id = :manifest_id
      AND manifest_version = :manifest_version
),
results AS (
    SELECT
        source_system, tenant_id, event_id,
        source_event_version, event_time
    FROM dq_stream_event_rule_results_final
    WHERE evaluation_run_id = :evaluation_run_id
      AND rule_id = :rule_id
      AND rule_version = :rule_version
)
SELECT
    r.source_system, r.tenant_id,
    r.event_id, r.source_event_version, r.event_time
FROM results AS r
LEFT JOIN expected AS e
  ON e.source_system = r.source_system
 AND e.tenant_id = r.tenant_id
 AND e.event_id = r.event_id
 AND e.source_event_version = r.source_event_version
WHERE e.event_id IS NULL;
```

In production, this anti-join must be **scoped to the exact manifest/source/tenant/time** with expected uniqueness preflighted. If no expected ID manifest exists, return **ID_SET_NOT_EVALUATED**; you can measure counts/sequences, but never claim “all IDs matched”.

### 9.4. Generating a Time Grid to Expose Empty Windows

A common bug: workers only emit a row for windows **with events**. If window 10:10–10:15 disappears completely, dashboards show zero error rows and falsely report “pipeline healthy”.

```sql
WITH expected_windows AS (
    SELECT generate_series(
        TIMESTAMPTZ '2026-12-09 10:00:00+00',
        TIMESTAMPTZ '2026-12-09 10:10:00+00',
        INTERVAL '5 minutes'
    ) AS window_start
),
observed_counts AS (
    SELECT
        date_bin(
            INTERVAL '5 minutes',
            event_time,
            TIMESTAMPTZ '1970-01-01 00:00:00+00'
        ) AS window_start,
        COUNT(*) AS observed_events
    FROM dq_stream_event_rule_results_final
    WHERE evaluation_run_id = :evaluation_run_id
      AND rule_id = :rule_id
      AND rule_version = :rule_version
      AND source_system = :source_system
      AND tenant_id = :tenant_id
    GROUP BY 1
)
SELECT
    e.window_start,
    e.window_start + INTERVAL '5 minutes' AS window_end,
    COALESCE(o.observed_events,0) AS observed_events
FROM expected_windows AS e
LEFT JOIN observed_counts AS o
  ON o.window_start = e.window_start
ORDER BY e.window_start;
```

**Mandatory Assumption:** `observed_counts` must be built from **unique final results at event grain** (one rule, one event). The query computes windows from `event_time` via `date_bin` on PostgreSQL 14+; if the system materializes `window_start` under the same policy, you may use that column after verifying version/semantics. Never use `checked_at` to assign windows.

Furthermore, **the time grid must come from a schedule/source contract**: not every empty window is a failure. Only when the source expects data or heartbeats confirm activity does absence justify an alert. `COALESCE(observed_events,0)` means **zero observed**, not proof that expected=0.

### 9.5. Window Publications Need Immutable History and a Current Pointer

A suggested result schema:

```text
window_publication_history(
  publication_id,
  source_system, tenant_id, rule_set_version,
  window_start, window_end,
  source_watermark_at_close,
  first_finalized_at, revised_at,
  revision_number, parent_publication_id,
  expected_n, observed_n, evaluated_n,
  pass_n, fail_n, pending_n,
  valid_amount_sum, presence_pct,
  pass_rate_pct, critical_fail_n,
  data_quality_status, publish_status,
  input_snapshot_id, manifest_version,
  evidence_summary_ref
)
```

**New versions are appended**, while the current pointer/upsert sink selects the valid revision per policy. If a sink only supports append, it must understand retractions or filter revisions before summing. Include safeguards against re-emitting the same publication ID and check transactional outbox delivery so broker retries never duplicate aggregates.

### 9.6. Which Snapshots Can Be Reconstructed in Real-Time Queries?

In production, filtering final results **by `checked_at<=cutoff`** is not enough to rebuild historical snapshots if records are directly `UPDATE`d. You need append-only history, time travel, or recorded offsets/source snapshot IDs to know what existed at that instant.

Distinguish:

- **Earliest receipt:** used to measure initial arrival delay, stored durably.
- **Latest correction/version:** used for current semantic state per source revision.
- **Historical known-at-time state:** used to reproduce earlier window reports.

If a system does not preserve history, never claim it can accurately recompute 10:12 numbers after ingesting a 10:13 event and mutating old rows. Design provenance before building official dashboards.

## 10. Java 17: Reconciling Event Rules and Window Metrics

The Java example below is a **standalone program**. It takes the exact golden dataset of 14 receipts, expected IDs for two windows, each window’s controller cutoff, and the corrected snapshot timestamp. Algorithm:

1. Validate inputs, receipt ID uniqueness, and timestamps.
2. Compute `window_start` using half-open `event_time`.
3. For each snapshot, **filter receipts by `ingested_at<=as_of` first**.
4. Dedupe receipts sharing the same event identity/version/payload; reject conflicts.
5. Score amount PASS/FAIL; calculate counts, expected presence, late-after-final, and valid sum.
6. Determine the gate; **never** treat completeness as PASS simply because received events have no FAILs.

**Intentional Demo Scope:** single source/tenant/event type/currency, and all events are source version v1. Production requires composite keys with source/tenant/version, raw/canonical state provenance, and multi-rule outcomes.

### 10.1. Complete Analyzer

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class StreamWindowQualityAnalyzer {
    private static final long WINDOW_SECONDS = 300L;
    private static final MathContext MC = MathContext.DECIMAL128;

    public record Receipt(
        String receiptId,
        String eventId,
        Instant eventTime,
        Instant ingestedAt,
        BigDecimal amount,
        String sourceVersion,
        String payloadSignature
    ) {}

    public record WindowSpec(
        Instant start,
        Instant finalizedAt,
        Set<String> expectedIds
    ) {}

    public record WindowReport(
        String snapshot,
        Instant windowStart,
        Instant asOf,
        long expected,
        long observedUnique,
        long matched,
        long missing,
        long unexpected,
        long rawReceipts,
        long verifiedRedeliverySurplus,
        long passed,
        long failed,
        long lateAfterFinal,
        BigDecimal validPassAmountSum,
        BigDecimal passAmongEvaluated,
        BigDecimal expectedPresence,
        String gateDecision
    ) {}

    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    public static Instant windowStart(Instant eventTime) {
        Objects.requireNonNull(eventTime);
        long epochSeconds = eventTime.getEpochSecond();
        long bucketSeconds =
            Math.floorDiv(epochSeconds, WINDOW_SECONDS)
            * WINDOW_SECONDS;
        return Instant.ofEpochSecond(bucketSeconds);
    }

    private static BigDecimal ratio(long numerator, long denominator) {
        return denominator == 0 ? null :
            BigDecimal.valueOf(numerator).divide(
                BigDecimal.valueOf(denominator), MC);
    }

    private static boolean samePayload(Receipt a, Receipt b) {
        return a.eventTime().equals(b.eventTime())
            && Objects.equals(a.amount(), b.amount())
            && a.sourceVersion().equals(b.sourceVersion())
            && a.payloadSignature().equals(b.payloadSignature());
    }

    private static void validateReceipt(Receipt r) {
        Objects.requireNonNull(r);
        if (!present(r.receiptId())
                || !present(r.eventId())
                || !present(r.sourceVersion())
                || !present(r.payloadSignature())
                || r.eventTime() == null
                || r.ingestedAt() == null) {
            throw new IllegalArgumentException(
                "INVALID_RECEIPT_ENVELOPE");
        }
        // Amount may be NULL so the required-field rule concludes FAIL;
        // do not turn null into BigDecimal.ZERO.
    }

    private static void validateWindows(
        List<WindowSpec> windows
    ) {
        if (windows.isEmpty()) {
            throw new IllegalArgumentException(
                "NO_EXPECTED_WINDOWS");
        }
        Set<Instant> starts = new HashSet<>();
        Set<String> expectedIdsAcrossWindows = new HashSet<>();
        for (WindowSpec w : windows) {
            Objects.requireNonNull(w);
            if (w.start() == null || w.finalizedAt() == null
                    || w.expectedIds() == null
                    || w.expectedIds().isEmpty()
                    || !starts.add(w.start())
                    || !windowStart(w.start()).equals(w.start())) {
                throw new IllegalArgumentException(
                    "INVALID_WINDOW_SPEC");
            }
            for (String eventId : w.expectedIds()) {
                if (!present(eventId)
                        || !expectedIdsAcrossWindows.add(eventId)) {
                    throw new IllegalArgumentException(
                        "INVALID_DUPLICATE_EXPECTED_ID");
                }
            }
        }
    }

    private static WindowReport evaluateOne(
        String snapshot,
        WindowSpec w,
        Instant asOf,
        List<Receipt> allReceipts
    ) {
        List<Receipt> scoped = allReceipts.stream()
            .filter(r -> windowStart(r.eventTime()).equals(w.start()))
            .filter(r -> !r.ingestedAt().isAfter(asOf))
            .toList();

        Map<String, List<Receipt>> grouped = new HashMap<>();
        for (Receipt r : scoped) {
            grouped.computeIfAbsent(
                r.eventId(), ignored -> new ArrayList<>()).add(r);
        }

        Map<String, Receipt> canonical = new HashMap<>();
        long duplicateReceiptSurplus = 0;
        for (var group : grouped.entrySet()) {
            Receipt first = group.getValue().get(0);
            if (group.getValue().stream()
                    .anyMatch(r -> !samePayload(first, r))) {
                throw new IllegalStateException(
                    "NOT_EVALUATED_IDENTITY_CONFLICT: "
                    + group.getKey());
            }
            duplicateReceiptSurplus += group.getValue().size() - 1;
            Receipt selected = group.getValue().stream()
                .min(
                    Comparator.comparing(Receipt::ingestedAt)
                        .thenComparing(Receipt::receiptId)
                ).orElseThrow();
            canonical.put(group.getKey(), selected);
        }

        long passed = 0;
        long failed = 0;
        long lateAfterFinal = 0;
        BigDecimal validPassAmountSum = BigDecimal.ZERO;

        for (Receipt event : canonical.values()) {
            if (event.ingestedAt().isAfter(w.finalizedAt())) {
                lateAfterFinal++;
            }
            if (event.amount() == null
                    || event.amount().signum() < 0) {
                failed++;
            } else {
                passed++;
                validPassAmountSum =
                    validPassAmountSum.add(event.amount());
            }
        }

        long matched = canonical.keySet().stream()
            .filter(w.expectedIds()::contains).count();
        long missing = w.expectedIds().size() - matched;
        long unexpected = canonical.keySet().stream()
            .filter(eventId -> !w.expectedIds().contains(eventId))
            .count();

        BigDecimal passRate = ratio(passed, passed + failed);
        BigDecimal presence = ratio(matched, w.expectedIds().size());
        String gate = (missing > 0 || unexpected > 0 || failed > 0)
            ? "HOLD_DQ"
            : "ELIGIBLE_FOR_REVIEW";

        return new WindowReport(
            snapshot, w.start(), asOf,
            w.expectedIds().size(), canonical.size(),
            matched, missing, unexpected,
            scoped.size(), duplicateReceiptSurplus,
            passed, failed, lateAfterFinal,
            validPassAmountSum,
            passRate, presence, gate);
    }

    public static List<WindowReport> analyze(
        List<WindowSpec> windows,
        List<Receipt> receipts,
        Instant correctionAsOf
    ) {
        Objects.requireNonNull(windows);
        Objects.requireNonNull(receipts);
        Objects.requireNonNull(correctionAsOf);
        validateWindows(windows);

        Set<String> receiptIds = new HashSet<>();
        Set<Instant> knownWindows = new HashSet<>();
        for (WindowSpec w : windows) knownWindows.add(w.start());
        for (Receipt receipt : receipts) {
            validateReceipt(receipt);
            if (!receiptIds.add(receipt.receiptId())) {
                throw new IllegalArgumentException(
                    "DUPLICATE_RECEIPT_ID");
            }
            if (!knownWindows.contains(
                    windowStart(receipt.eventTime()))) {
                throw new IllegalArgumentException(
                    "UNEXPECTED_EVENT_WINDOW");
            }
        }

        List<WindowSpec> sorted = windows.stream()
            .sorted(Comparator.comparing(WindowSpec::start))
            .toList();
        List<WindowReport> reports = new ArrayList<>();

        for (WindowSpec w : sorted) {
            if (correctionAsOf.isBefore(w.finalizedAt())) {
                throw new IllegalArgumentException(
                    "CORRECTION_BEFORE_INITIAL_FINAL");
            }
            reports.add(evaluateOne(
                "INITIAL", w, w.finalizedAt(), receipts));
        }
        for (WindowSpec w : sorted) {
            reports.add(evaluateOne(
                "CORRECTED", w, correctionAsOf, receipts));
        }
        return List.copyOf(reports);
    }

    public static String percent(BigDecimal fraction) {
        if (fraction == null) return "N/A";
        return fraction.multiply(BigDecimal.valueOf(100))
            .setScale(2, RoundingMode.HALF_UP)
            .toPlainString() + "%";
    }
}
```

### 10.2. Running on the Exact 14 Receipts of the Example

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Set;

class StreamWindowQualityDemo {
    static final String D = "2026-12-09T";

    static StreamWindowQualityAnalyzer.Receipt receipt(
        String receiptId,
        String eventId,
        String eventTimeUtc,
        String ingestedUtc,
        String amountOrNull,
        String signature
    ) {
        return new StreamWindowQualityAnalyzer.Receipt(
            receiptId, eventId,
            Instant.parse(D + eventTimeUtc + "Z"),
            Instant.parse(D + ingestedUtc + "Z"),
            amountOrNull == null
                ? null : new BigDecimal(amountOrNull),
            "v1", signature);
    }

    public static void main(String[] args) {
        var windows = List.of(
            new StreamWindowQualityAnalyzer.WindowSpec(
                Instant.parse(D + "10:00:00Z"),
                Instant.parse(D + "10:12:00Z"),
                Set.of("e01","e02","e03","e04","e05","e11")),
            new StreamWindowQualityAnalyzer.WindowSpec(
                Instant.parse(D + "10:05:00Z"),
                Instant.parse(D + "10:13:00Z"),
                Set.of("e06","e07","e08","e09","e10","e12"))
        );
        var receipts = List.of(
            receipt("r01","e01","10:00:15","10:00:20","100","sig01"),
            receipt("r02","e02","10:01:05","10:01:08","200","sig02"),
            receipt("r03","e03","10:02:00","10:02:03","-20","sig03"),
            receipt("r04","e04","10:03:30","10:03:32","150","sig04"),
            receipt("r05","e05","10:04:40","10:06:20","120","sig05"),
            receipt("r06","e06","10:05:10","10:05:11","70","sig06"),
            receipt("r07","e07","10:06:10","10:06:12",null,"sig07"),
            receipt("r08","e08","10:07:00","10:07:03","100","sig08"),
            receipt("r09","e09","10:08:00","10:08:02","90","sig09"),
            receipt("r10","e10","10:09:40","10:11:05","50","sig10"),
            receipt("r11","e11","10:02:20","10:13:00","80","sig11"),
            receipt("r12","e12","10:08:30","10:14:00","110","sig12"),
            receipt("r13","e02","10:01:05","10:05:30","200","sig02"),
            receipt("r14","e09","10:08:00","10:12:30","90","sig09")
        );

        var results = StreamWindowQualityAnalyzer.analyze(
            windows,
            receipts,
            Instant.parse(D + "10:15:00Z")
        );

        for (var row : results) {
            System.out.println(
                row.snapshot() + " " + row.windowStart()
                + " expected=" + row.expected()
                + " observed=" + row.observedUnique()
                + " pass=" + row.passed()
                + " fail=" + row.failed()
                + " presence="
                + StreamWindowQualityAnalyzer.percent(
                    row.expectedPresence())
                + " passRate="
                + StreamWindowQualityAnalyzer.percent(
                    row.passAmongEvaluated())
                + " validSum=" + row.validPassAmountSum()
                + " lateAfterFinal=" + row.lateAfterFinal()
                + " gate=" + row.gateDecision());
        }
    }
}
```

### 10.3. Golden Results Must Match PostgreSQL

```text
INITIAL   W0  expected=6 observed=5 pass=4 fail=1
               presence=83.33% passRate=80.00%
               validSum=570 lateAfterFinal=0 gate=HOLD_DQ

INITIAL   W1  expected=6 observed=5 pass=4 fail=1
               presence=83.33% passRate=80.00%
               validSum=310 lateAfterFinal=0 gate=HOLD_DQ

CORRECTED W0  expected=6 observed=6 pass=5 fail=1
               presence=100.00% passRate=83.33%
               validSum=650 lateAfterFinal=1 gate=HOLD_DQ

CORRECTED W1  expected=6 observed=6 pass=5 fail=1
               presence=100.00% passRate=83.33%
               validSum=420 lateAfterFinal=1 gate=HOLD_DQ
```

### 10.4. Requirements for Production Deployment

This Java snippet intentionally **fails fast** if an event does not fall in the declared windows or if the same event ID has a payload conflict. Production must retain a **receipt/quarantine record** and emit `UNEXPECTED_WINDOW` or `NOT_EVALUATED_CONFLICT` metrics so evidence is never lost, instead of merely throwing an exception and dropping the message.

Production additions required:

- Composite identity `(source,tenant,event_id,source_version)` and rule mapping for CDC revisions.
- **Raw receipt registry** with transactional/idempotent source offsets; not just an in-memory list.
- **Versioned window state** and durable checkpoints, source partitions/offsets/watermarks, crash recovery.
- Rule result history with `rule_id, rule_version, outcome, reason, evidence, applicability`; the demo only has one composite rule.
- Control totals by currency, source reference, and amount semantics; `validPassAmountSum` is not a ledger.
- Correction/retraction/outbox with **business idempotency keys**, preventing sinks from double-applying amounts.
- Monitoring for empty windows/heartbeats, idle source/watermark lag, and source lateness against SLAs.
- Access controls for raw/evidence when events contain PII or sensitive data.

**Java Clocks:** `windowStart` uses Unix epoch seconds and `floorDiv`, handling pre-epoch timestamps and fractional seconds on boundaries; the example uses UTC. Production systems with calendar/DST business windows need `ZoneId` and a compatible business calendar, never assuming every local day is exactly 24 hours.

### 10.5. Suggested Golden Tests

| Mutation | Expectation |
|---|---|
| Shuffle the order of the 14 receipts. | Same window membership, counts, totals, and late classification. |
| Remove r13 or r14. | Reduces raw receipts and duplicate surplus, **does not** change logical DQ metrics. |
| Change e06 `event_time` to exactly 10:05:00. | e06 still belongs to W1, does not fall back to W0. |
| Change r13 amount to 201 while keeping event ID/version. | Reject **identity conflict**, do not auto-pick r02 or r13. |
| Remove r11 while keeping expected e11. | CORRECTED W0 remains presence 5/6, PASS amount 570. |
| Remove r12 while keeping expected e12. | CORRECTED W1 remains presence 5/6, PASS amount 310. |
| Deliver r11 at 10:11:00 before W0 final 10:12. | INITIAL W0 receives 6 events, late-after-final 0. |
| Change e07 NULL amount to 0 via valid source correction. | Composite amount rule flips FAIL→PASS in a **re-evaluation version**, without mutating old raw. |
| Add a new expected ID with no receipt. | Presence drops; PASS rate among evaluated may stay unchanged. |
| Add 100 duplicate receipts of e02. | Does not increase unique observed count/valid sum; increases transport redelivery. |
| Source has no heartbeat/manifest and window is empty. | `NOT_EVALUATED_NO_SOURCE_EVIDENCE`, do not assign 100% quality. |

**Testing Scope in This Content:** STEP 4 provides examples for learners to run locally. Dedicated QA review and runtime execution testing are performed in the subsequent stage, outside the allowed edits of this content task.

## 11. Quality Gates: Closing an Aggregate Does Not Authorize Data Release

Streaming systems usually separate two distinct authorities:

1. **Window finalization:** the engine/controller determines it has reached the point to publish an **aggregate version** based on watermark, allowed lateness, snapshot, and policy.
2. **Business quality certification:** DATA_QUALITY determines whether data in the window satisfies **rules for completeness, validity, uniqueness, timeliness, consistency, accuracy, criticality, and evidence** for a specific consumer.

A window may be **FINALIZED_WITH_DQ_FAILURE**: numbers at that cutoff are locked for audit, yet blocked from publication as complete/high-quality data.

### 11.1. An Illustrative Gate Policy

| Condition | Rule / Gate | Response If Failed |
|---|---|---|
| Source/manifest closed for window and cutoff | `SOURCE_READY` | `NOT_EVALUATED` if before SLA; incident after SLA if source absent. |
| Zero same-ID/version payload conflicts | `IDENTITY_CONFLICT_ZERO` | Block affected events/window; quarantine evidence. |
| Expected ID set complete per independent manifest | `EXPECTED_PRESENCE_100` | Hold after cutoff if missing; provisional before cutoff. |
| Zero unexpected IDs out of scope | `UNEXPECTED_ZERO` | Quarantine/reconcile; do not assume the source validly sent extra data. |
| Required rule coverage complete | `EVALUATION_COVERAGE` | Hold if critical rules remain NOT_EVALUATED/missing result. |
| Zero critical event FAILs or scoped approved exceptions | `CRITICAL_RULES` | Block affected scope, preserve raw FAIL/waivers. |
| Window valid on timing | `LATE_POLICY` | Late-after-final must go through correction/version; possible watermark incident. |
| Control totals, currency, and references consistent | `CONTROL_TOTAL/CONSISTENCY` | Hold/review when reference data is incomplete or totals mismatch. |
| Valid evidence and reviewer sign-off | `AUDIT_ELIGIBILITY` | Never grant CERTIFIED solely from a high pass rate. |

The **100% expected presence** threshold here illustrates a strict financial stream. Internal analytics dashboards may permit publishing provisional data with prominent coverage and limitation disclosures; policies must be versioned and approved by data owners and consumers.

### 11.2. Conclusions for Both Snapshots of the Golden Dataset

**INITIAL W0/W1:**

- Windows were eligible for **aggregate finalization** per described watermark/grace.
- **5/6 expected IDs** per window, so `EXPECTED_PRESENCE_100` **FAILs**.
- **One amount FAIL** per window (e03/e07); under a critical amount policy, `CRITICAL_RULES` **FAILs**.
- Hence `FINALIZED_WITH_DQ_FAILURE/HOLD`, even though event-rule evaluated coverage on arrived events is 100%.

**CORRECTED W0/W1:**

- e11/e12 recorded via correction, raising expected presence to **100%**.
- Amount FAILs e03/e07 **remain**.
- Do not declare all events clean just because overall PASS rate rose 80%→83.33%. If consumers forbid any critical FAIL, **still HOLD**.

In a reconciled store, **PASS event subsets** may be released separately under a source/partition policy while **whole-window certification** stays held. Consumers must treat this as partial/provisional, never summing it as an unrestricted final total.

### 11.3. Attributes to Publish Separately

| Attribute | Example Values | Question |
|---|---|---|
| `window_lifecycle` | `OPEN, PROVISIONAL, FINALIZED, CORRECTED` | What event-time/processing stage is it in? |
| `dq_evaluation_status` | `PASS, FAIL, NOT_EVALUATED` | Did quality checks have enough evidence to conclude? |
| `publish_decision` | `ALLOW, HOLD, BLOCK, CONDITIONAL` | Which scope are consumers allowed to consume? |
| `manifest_presence` | `5/6` or `6/6` | Has the source supplied all expected IDs? |
| `event_rule_coverage` | `5/5` or `6/6` | Do arrived events have all rule outcomes? |
| `revision` | `1, 2, ...` | Is this publication original or a correction? |

Do not collapse “Kafka worker succeeded”, “window finalized”, and “all quality gates PASS” into a single `status='SUCCESS'` column. Those are three different things.

### 11.4. Critical Rules and Small-Count High-Severity Errors

A window with `99.9% PASS` can still contain a transaction with a wrong beneficiary account or a huge amount error. Overall weights or percentages must never override mandatory rules. Conversely, a late event with a valid amount must not be logged as an amount-validity FAIL. **Per-rule severity and consumer impact** must form an independent decision axis alongside PASS rates.

## 12. Monitoring Streams Over Time: Don’t Just Plot FAIL Rate

### 12.1. Metrics to Display Simultaneously

| Metric Group | Definition / Unit | Limitations |
|---|---|---|
| **Source liveness** | Heartbeat age / last received source watermark. | Heartbeats alone do not prove expected events arrived. |
| **Watermark lag** | `processing_now − watermark_event_time`, with clock policy explained. | Compares two clocks subject to skew; watermark is an estimate. |
| **Event-time window completeness** | Matched expected IDs / expected IDs. | Meaningful only if the manifest/sequence is reliable. |
| **Observed event throughput** | Unique logical events / event-time or ingest-time interval. | State which timestamp is used; do not mix counts. |
| **Receipt redelivery** | Verified duplicate receipts / raw receipts. | Conflicts must not count as verified duplicates. |
| **Rule pass rate** | PASS / (PASS + FAIL) per rule/window. | Requires evaluation coverage and min sample size. |
| **Rule evaluation coverage** | Evaluated / applicable observed events. | Does not replace expected source presence. |
| **Critical FAIL** | Number of logical events with critical-severity FAIL. | Can block regardless of small percentage. |
| **Arrival-delay p95/p99** | Percentiles of `ingested_at - event_time`. | Small samples/clock skew; not the same as processing lag. |
| **Processing delay** | `processed_at - ingested_at`. | Queue congestion and evaluator lag. |
| **Late-after-final** | Logical events arriving after initial final / observed cohort. | Record snapshot/revision; do not use raw receipt count. |
| **Correction backlog** | Late events / affected windows pending re-evaluation. | An empty queue may mean DLQ, not recovery. |
| **Window revision count** | Corrections/retractions per stable window ID. | Do not sum revisions as separate windows. |
| **Control total delta** | Actual vs. authoritative expected total by currency/semantics. | Does not prove record-level accuracy unconditionally. |
| **Source/segment mix** | Event share by source/channel/tenant. | Mix shifts can change pooled rates even when segments stay stable. |

### 12.2. When Zero Events Arrive, Do Not Simply Report “0 Errors”

Suppose window W2 **10:10–10:15** has zero receipts. There are at least three explanations:

1. It is a valid **zero-transaction interval** per source schedule—with expected-empty evidence.
2. The producer or broker **stopped sending**—source liveness/presence FAIL after SLA.
3. Events are **stuck upstream** or watermark has not arrived—no basis yet to declare final completeness.

A dashboard showing only `COUNT(FAIL)=0` cannot distinguish these cases. You need a **schedule/contract-based window grid**, heartbeats, expected partition/source presence, and states `IN_PROGRESS/EXPECTED_EMPTY/MISSING_AFTER_SLA`.

### 12.3. Low-Volume Windows Fluctuate Wildly

With only two evaluated events, PASS rate swings from `1/2=50%` to `2/2=100%` from a single event. When detecting anomalies:

- Report counts and denominators, not just percentages.
- Use `min_sample_n` or pool multiple windows per policy while preserving event-time scope.
- Consider seasonality, source mix, day of week, campaign traffic, and reference freshness.
- Alert critical FAILs regardless of sample size; dangerous events must never be ignored because `n<min_sample`.
- When using statistical monitoring, publish methods/baselines and confidence bounds; do not call minor percentage noise “concept drift” without evidence.

### 12.4. Idle Sources/Partitions Must Be Observed Individually

A stream operator may receive watermarks from multiple Kafka partitions. If partition A advances while B goes silent:

- Global watermark stalls at B unless idle detection is configured.
- Marking B idle lets the global watermark advance, yet **does not guarantee B sent all expected data**.
- Source-level manifests, sequence/offset ranges, and heartbeats must determine whether B completed or failed.
- When B resumes and emits old event times, **late-after-final** events requiring correction may appear—do not treat old data as meaningless.

Track `partition_idle_duration`, `last_source_heartbeat`, `last_offset`, and `watermark_per_partition`; never rely on a single global watermark to explain all sources.

### 12.5. Backpressure and Retry Storms Impact DQ

When a consumer slows down:

- `ingestion→processing lag` rises; events may reach the source within SLA yet be evaluated late.
- Broker redeliveries generate many physical receipts; if dedupe fails, counts/window totals inflate falsely.
- Late-after-final events rise; if finalization policies are too tight, correction backlogs grow.
- Dependency retries during outages can turn reference rules `NOT_EVALUATED`, which does not prove bad data.

Monitor **per-stage latency** and source/consumer liveness; do not automatically blame payloads for pipeline bottlenecks.

## 13. Evidence, Replay, and Runbooks When Windows Fail

### 13.1. Minimal Audit Schema

```text
run_id / source_system / tenant_id / event_type / currency
window_start / window_end / window_type / timezone
event_time_policy_version / source_event_version
manifest_id / manifest_version / expected_event_ids_ref
source_watermark / watermark_at_close / allowed_lateness
first_finalized_at / snapshot_as_of / input_offsets
observed_receipt_n / canonical_logical_n / expected_n
matched_n / unexpected_n / missing_n
pass_n / fail_n / not_evaluated_n / not_applicable_n
late_within_grace_n / late_after_final_n
valid_amount_sum / authoritative_amount_sum / currency
rule_ids / rule_versions / rule_outcomes
failure_reason_codes / evidence_refs / critical_fail_count
window_revision / parent_publication_id / correction_reason
source_snapshot_id / reference_snapshot_id
publish_decision / gate_reasons / owner / reviewer
published_at / downstream_correction_ref
```

**Do not expose raw PII on public dashboards** just to prove a FAIL. Use evidence refs, secure stores, access policies, checksums, and retention; only authorized personnel should open record-level examples.

### 13.2. Runbook When Event FAILs Spike

1. Identify **rule ID/version**, window type, cutoff, source/tenant/event type, and sample denominator.
2. Check for **missing source/manifest**; never read 100% PASS from a nearly silent source.
3. Separate deterministic FAILs (negative amount, missing mandatory ID), NOT_EVALUATED (ledger unavailable), schema mismatches, identity conflicts, and security violations.
4. Hold failing events in quarantine with reasons/evidence; do not retry unchanged payloads hoping to improve scores.
5. Cross-check source releases, schema versions, catalog/ledger watermarks, CDC changes, and source mix.
6. Scope the impact; decide whether to hold the event/window/partition or allow conditional partial publish with warnings.
7. After approved correction, re-evaluate using the same source/rules and emit a **new revision**, keeping prior outcomes.

### 13.3. Runbook When Late-After-Final Spikes

1. Inspect the **event_time → ingested_at → processed_at → published_at** timeline.
2. Check source clock skew, event-time timestamps, and partition idle/watermark advancement.
3. Compare against **allowed lateness**, window end, source SLA, source heartbeats, and operator watermark-at-close.
4. Classify root cause: late producer emission, network/backpressure, consumer retries, slow schema parser, or overly optimistic watermark.
5. Record late side output/quarantine with event ID/version, window ID, source, and original publication revision.
6. Choose correction strategy: upsert, retract+emit, controlled backfill, or contract rejection; verify downstream idempotency.
7. Verify corrected and original runs share rule/model semantics; if policy changed, log **re-evaluation reason** rather than just “event arrived late”.
8. Measure correction backlog and completion time; do not close the incident simply because live queues drained.

### 13.4. Runbook When Windows Are Empty or Watermarks Stall

1. Verify whether the source has an emission schedule or valid expected-empty marker.
2. Check source topics/partitions, offsets, CDC/connector status, auth, and rate limits.
3. Check idle detection and per-partition watermarks so one partition does not stall the global watermark.
4. Verify whether the engine persisted durable receipts without processing them, or never received raw records.
5. If events were expected and SLA passed, raise **SOURCE_PRESENCE_FAIL**; never fabricate events to pad counts.
6. Separate remediation paths: fix producer, retry connector, restore checkpoint, backfill, or accept expected-empty with approval.

### 13.5. Reproduce and Re-Evaluate Are Not the Same

**Reproduce:** select the exact offsets, raw receipt history, source version, event-time rule, reference snapshot, watermark/cutoff, allowed lateness, rule version, and idempotency policy **used originally**. Results must match the INITIAL snapshot.

**Re-evaluate:** ingest e11/e12 or new source corrections, resolve rule FAILs, update manifests/rules, or backfill. Produce a **window revision / new run**, record before/after and reasons, and notify consumers if provisional data was already consumed.

Example:

```text
W0 revision 1:
  observed=5, PASS=4, FAIL=1,
  expected_presence=5/6, valid_PASS_sum=570

W0 revision 2:
  observed=6, PASS=5, FAIL=1,
  expected_presence=6/6, valid_PASS_sum=650

delta:
  +1 unique event (e11), +1 PASS,
  +80 valid_PASS_sum, 0 changes to old FAIL e03
```

Do not delete revision 1, do not sum 570 + 650 as revenue, and do not claim e03 FAIL was fixed simply because e11 arrived.

## 14. Practice Exercises

Exercises use golden dataset `r01–r14`, 12 logical events, two windows W0/W1, and manifests in Section 4. All timestamps are UTC. Questions modifying data represent **independent scenarios** unless stated otherwise; learners must state **population, window semantics, cutoff, numerator/denominator, and revision**.

### Exercise 1 — Event Time and Late Classifications

1. Why does e05 with event time 10:04:40 belong to W0 despite being ingested at 10:06:20?
2. Why does e06 with event time 10:05:10 belong to W1? If event time were **exactly 10:05:00**, which window would it belong to?
3. Classify e05, e10, e11, and e12 as either **late relative to window end but before final** or **late-after-final**.
4. Calculate `ingested_at − event_time` for e05, e10, e11, and e12 in minutes/seconds.
5. Explain why an allowed lateness of 3 minutes does **not** mean windows always finalize exactly 3 minutes after `window_end` on the wall clock.
6. A source sends an `event_time` far ahead of processing time. Should that timestamp automatically advance the watermark?
7. Why can processing-time windows produce different results from event-time windows when replaying the exact same raw receipts?
8. Does an event at exactly `10:10:00` belong to W1 or W2?

### Exercise 2 — Computing Metrics at the INITIAL Snapshot

1. Count expected IDs, distinct events arrived before initial cutoff, and PASS/FAIL per window.
2. Compute PASS rate among evaluated and expected presence for W0/W1.
3. Count raw receipts in the initial snapshot per window and duplicate receipt surplus.
4. Compute `validPassAmountSum` per window and overall for INITIAL.
5. e11/e12 have no receipts before finalization. Should they be marked **FAIL_MISSING_AMOUNT**?
6. If a manager only looks at **80% PASS**, what information is hidden?
7. Why is `rule_evaluation_coverage_on_observed=100%` insufficient to claim the full source is complete?

### Exercise 3 — Computing After Correction Without Summing Versions

1. Compute unique events, PASS/FAIL, expected presence, and valid PASS sum for W0/W1 after correction.
2. Compute event count delta and sum delta for each window relative to INITIAL.
3. Compute overall PASS rate and overall expected presence after correction.
4. Compute late-after-final count/rate over the **12 logical events**, excluding the two redeliveries.
5. Count **unique events** whose ingest time is after `window_end`; what is their share of 12 logical events?
6. If a sink stores both revision 1 and revision 2 and runs `SUM(valid_amount_sum)` without filtering revisions, how wrong is the total?
7. Why does the quality gate remain HOLD after correction even though expected presence reached 100%?

### Exercise 4 — Watermarks, Idle Sources, and Empty Windows

1. W0 has `end=10:05` and event-time grace=3 minutes. What watermark range makes it eligible to finalize?
2. If wall-clock time is 10:12 while watermark is only 10:07, are conditions met to finalize W0 under the policy?
3. An input Kafka partition B sends no data. Should you automatically conclude B has no events and advance the global watermark?
4. If B is marked idle, then later sends a W0 event after W0 finalized, how must it be handled?
5. A window is empty while the manifest reports expected=10. What should the metrics and status be?
6. A window is empty with no manifest and no heartbeat. Is there enough basis to score source completeness PASS?
7. When an event arrives after the watermark yet **before** finalization, which allowed-lateness/window-lifecycle conventions determine its path?

### Exercise 5 — PostgreSQL and Data Mutations

1. Run the self-contained `date_bin` query in Section 8, verifying four rows and values **5/6, 4/5, 570/310, 650/420**.
2. Remove r13 from the dataset. Which metrics change and which stay the same?
3. Change r13 to `e02/amount 201` with the same event ID/source version; what does the preflight query report?
4. Change `r11/ingested_at` to 10:11:00 before W0 final. How does INITIAL W0 change?
5. Add event e99 with event time 10:02:30, received 10:03:00, amount 30, absent from the manifest. Why can W0 have **`observed_unique=expected_count`** yet still FAIL the gate?
6. If `date_bin(event_time)` is replaced with `date_bin(ingested_at)`, which windows do e05 and e10 shift into?
7. Replacing expected→observed `LEFT JOIN` with `INNER JOIN` causes which events to vanish in the INITIAL snapshot and which denominator to break?
8. Why can’t you use `COUNT(DISTINCT event_id)` to hide payload conflicts when the same source ID/version has differing amounts?

### Exercise 6 — Java 17, Idempotency, and Correctness

1. Run `StreamWindowQualityDemo` and reconcile results against PostgreSQL.
2. Shuffle receipt order and add multiple copies of e02 with the same signature/version: do logical-event counts change?
3. Change r13 amount while keeping source version; how must Java handle the conflict?
4. When e07 has a null amount, does Java mark it FAIL or NOT_EVALUATED? Does that match the defined composite rule?
5. If a rule depends on an unready ledger, may you reuse the e07-null logic to conclude ledger FAIL?
6. If the source sends a correction e07 amount=0, what steps/revisions are needed before reporting PASS?
7. If event IDs are only unique per tenant, what happens if you use a bare `event_id` map key across multiple tenants?
8. Why do leases/checkpoints and idempotent sinks matter when the broker redelivers r13 after a crash?

### Exercise 7 — Quality Gates and Source Segmentation

1. In the golden dataset, are window lifecycle and DQ status identical? State the INITIAL and CORRECTED conclusions.
2. If publishing **only PASS events** is permitted, which records can be published and what limitations must be stated?
3. A window has 1,000 PASS and 1 critical FAIL. Does a high score authorize certifying the whole window?
4. At a new source, after a source release observed traffic drops 80% and FAIL count also drops. Why might this indicate a **source gap**?
5. Why are identical rule versions and segment/source mixes needed when comparing PASS rates over time?
6. A window has unready reference data while all event amounts are valid. May consistency be marked PASS?
7. A reviewer grants a temporary exception for a FAIL. How should the waiver be recorded, and may the original FAIL event be deleted?

### Exercise 8 — Designing Auditable Dashboards

1. Construct a minimal summary table for W0/W1 including `expected, observed_unique, pass, fail, presence, pass_rate, late_after_final, revision, gate_status`.
2. List separate metrics for **source liveness, watermark progress, processing lag, event FAILs, late correction backlog, and downstream publication**.
3. If the results table only keeps the latest state, what storage/mechanisms are needed to reproduce the INITIAL snapshot?
4. If a corrected output is received twice by a sink, how do you avoid double-counting the sum?
5. For sensitive business domains, how should evidence be linked without exposing raw PII on dashboards?
6. Propose an incident workflow when W1 is final yet e12 arrives; who approves the correction and how are consumers notified?
7. Write a two-sentence message for management distinguishing **checked results**, **source completeness**, and **remaining errors**.

### Exercise 9 — Case Without an Expected Manifest

A clickstream has no expected ID list—only heartbeats, broker offsets, and historical event counts per window. Answer:

1. Can you report `100% expected presence`? Why or why not?
2. Which DQ metrics can still be measured on solid grounds?
3. A window’s event count drops 50% below baseline while source heartbeats stay normal. Can you conclude exactly 50% of events were lost?
4. If broker message count doubles due to redeliveries, how do raw throughput and logical throughput differ?
5. How can you design additional source sequences/manifests to strengthen completeness verification?
6. When using a drift/throughput model for alerting, which conditions on seasonality, confidence/min sample, and source mix must be documented?

## 15. Reference Answers and Verification Solutions

### 15.1. Exercise 1 — Event Time and Three Types of “Late”

**W0** spans event-time interval `[10:00,10:05)`; e05 at **10:04:40** belongs to W0 even though ingested at **10:06:20**. It arrived after `window_end` but before W0’s final **10:12**, so it is included in the initial snapshot. e06 at **10:05:10** and any event at **exactly 10:05:00** belong to **W1** because W0’s upper bound is **exclusive**. Likewise, an event at **10:10:00** belongs to **W2**, not W1.

| Event | Arrival Delay | Window Classification |
|---|---|---|
| e05 | **1 minute 40 seconds** | W0, after end but **before final**. |
| e10 | **1 minute 25 seconds** | W1, after end but **before final**. |
| e11 | **10 minutes 40 seconds** | W0, **after final**. |
| e12 | **5 minutes 30 seconds** | W1, **after final**. |

Allowed lateness of 3 minutes is an **event-time tolerance relative to engine watermark/logic**, not a wall-clock timer forcing every window to close at `window_end + 3 real minutes`. Wall-clock finalization depends on watermark progress and the controller. Abnormal future timestamps belong in a `DQ-TIME-DOMAIN`/clock-skew gate; never let them advance the watermark or push events into invalid partitions. Processing-time grouping can vary with worker slowness, restarts, or replays, so it is not equivalent to event-time grouping.

### 15.2. Exercise 2 — INITIAL Snapshots

| Window | Expected | Observed Unique | PASS | FAIL | Pass Rate | Presence | PASS Amount |
|---|---:|---:|---:|---:|---:|---:|---:|
| W0 | 6 | 5 | 4 | 1 | **80.00%** | **83.33%** | **570** |
| W1 | 6 | 5 | 4 | 1 | **80.00%** | **83.33%** | **310** |
| **Total** | **12** | **10** | **8** | **2** | **80.00%** | **83.33%** | **880** |

INITIAL W0 has **6 physical receipts**: r01–r05 and r13 (duplicate e02). INITIAL W1 has **6 physical receipts**: r06–r10 and r14 (duplicate e09). Since each window has 5 unique events, each has **1 verified redelivery surplus**.

e11/e12 not arriving before the cutoff are **not** `FAIL_MISSING_AMOUNT`; they are missing source events keeping expected presence at 5/6. Only e03 (negative amount) and e07 (null amount) have **event-level FAILs**. A manager seeing only “80% PASS” misses **1/6 expected IDs missing per window**, timeliness deviations, transport duplicates, and snapshot publication status. Rule evaluation coverage **on observed** may be 5/5=100% while expected presence is only 5/6=83.33%.

### 15.3. Exercise 3 — CORRECTED Snapshots

| Window | Observed Unique | PASS | FAIL | Pass Rate | Presence | PASS Amount |
|---|---:|---:|---:|---:|---:|---:|
| W0 | **6** | **5** | 1 | **83.33%** | **100%** | **650** |
| W1 | **6** | **5** | 1 | **83.33%** | **100%** | **420** |
| **Total** | **12** | **10** | **2** | **83.33%** | **100%** | **1,070** |

INITIAL→CORRECTED deltas: W0 **+1 unique event, +1 PASS, +80 amount**, W1 **+1 unique event, +1 PASS, +110 amount**. All 12/12 expected IDs arrived, yet **e03 and e07 remain FAIL**. Two events e11/e12 arrived after finalization, so:

\[
\mathrm{LateAfterFinalRate}=2/12\approx16{.}67\%.
\]

Four unique events had **first `ingested_at` after `window_end`**: e05, e10, e11, e12 ⇒ `4/12≈33.33%`. The two redelivery receipts arriving after window end do **not** create extra logical events.

If a sink retains revisions 1 and 2 as independent additive entries:

```text
Wrong sum across revisions = 570 + 650 + 310 + 420 = 1950
Correct latest-revision total = 650 + 420 = 1070
Overcount = 880
```

Correct handling is **selecting the latest revision per stable window key or applying approved retract/delta semantics**. The gate remains HOLD if amount FAILs are critical in policy, even at 100% completeness.

### 15.4. Exercise 4 — Watermarks and Idle Sources

W0 `window_end=10:05`, grace 3 minutes ⇒ the event-time watermark must reach closing threshold **10:08** under the example policy. If wall-clock time is 10:12 while watermark is 10:07, the event-time condition is **not met**. Do not finalize merely because a wall-clock timer elapsed.

Partition B going silent could stem from **low traffic or a source/connector outage**. Idle detection lets the operator watermark advance per policy, yet **does not** prove B emitted all events. When B returns, older-timestamped events may become **late-after-final**; side output/correction, audit, and SLA investigation are needed.

For an empty window with expected=10 past SLA:

```text
observed_unique=0
expected=10
expected_presence=0/10=0%
pass_among_evaluated=N/A
source_presence=FAIL after deadline (if manifest is trusted)
```

With no manifest and no heartbeat, state should be **NOT_EVALUATED_NO_SOURCE_EVIDENCE**. If an event arrives after the watermark yet before finalization, check **allowed lateness, watermark boundary semantics, and window state of the specific engine**; never mechanically drop every post-watermark event or accept every pre-wall-clock event.

### 15.5. Exercise 5 — SQL

The query in Section 8 returns the four rows INITIAL/CORRECTED × W0/W1 matching Section 8.2. Removing r13:

- INITIAL W0 raw receipts drop from **6 to 5**, duplicate surplus from **1 to 0**.
- CORRECTED W0 raw receipts drop from **7 to 6**, duplicate surplus from **1 to 0**.
- `observed_unique`, PASS/FAIL, presence, and PASS amount **do not change**.

Changing r13 amount=201 while keeping e02/v1 creates a **payload identity conflict**. `payload_variants(e02)>1`; do not pick either by arrival order, and never certify the window while conflicts remain unresolved.

Moving r11 arrival to **10:11:00**:

```text
INITIAL W0: expected=6, observed=6,
PASS=5, FAIL=1, presence=100%,
passRate=5/6=83.33%, validPassSum=650,
lateAfterFinal=0
```

Adding e99 at 10:02:30, received 10:03, amount 30:

```text
INITIAL W0:
  expected=6
  observed_unique=6 (matches expected in count)
  matched_expected=5
  missing_expected=1 (e11)
  unexpected=1 (e99)
  PASS=5, FAIL=1, validPassSum=600
  expected_presence=5/6=83.33%
  gate=HOLD_DQ
```

This is a case of **equal counts with different ID sets**. Assigning windows by `ingested_at` shifts e05 into **W1** and e10 into **W2 (10:10–10:15)** instead of their true event-time windows. `INNER JOIN` between expected and results drops e11/e12 from the INITIAL snapshot; coverage can falsely look like 100% if the denominator comes from joined rows. `COUNT(DISTINCT event_id)` hides receipts with conflicting payloads sharing the same ID/version, requiring preflight/identity checks.

### 15.6. Exercise 6 — Java 17 and Idempotency

Java returns INITIAL W0/W1: observed=5, PASS=4, FAIL=1, presence=83.33%, PASS sums 570/310; CORRECTED: observed=6, PASS=5, FAIL=1, presence=100%, sums 650/420. Shuffling input order or adding verified identical receipts **does not** alter logical counts/sums—it only increases raw receipts and redelivery surplus.

Changing r13 to amount 201 with e02/v1 gives the same identity two distinct payloads; Java rejects with `NOT_EVALUATED_IDENTITY_CONFLICT`. In the composite required-amount rule, e07’s NULL amount ⇒ **FAIL_MISSING_AMOUNT**. An unready ledger does not prove a mismatch: the ledger rule is **NOT_EVALUATED**, never assigned to amount validity FAIL.

If the source sends a correction `e07/v2` amount=0:

1. Preserve raw/v1 and the original FAIL.
2. Verify source correction/version and business semantics.
3. Apply policy to select the authoritative semantic event version rather than treating v2 as a retry of v1.
4. Re-evaluate rules and windows, emitting a new revision via outbox/retraction/upsert.
5. Verify downstream idempotency and consumer correction contracts.

In training, amount=0 may pass required/valid rules, but production must check business domain rules and authoritative sources. A bare `event_id` map can merge two tenants; include source/tenant/version in the scope key. After a crash, broker redelivery of r13 without idempotency inflates window counts/sums; durable inbox/state/checkpoint/outbox and consumer idempotency are required.

### 15.7. Exercise 7 — Gates and Sources

**INITIAL:** lifecycle is FINALIZED per controller cutoff, yet DQ is **HOLD** due to missing expected e11/e12 and two FAIL events. **CORRECTED:** all expected IDs are present, yet **still HOLD** if policy forbids critical amount FAILs. Lifecycle and certification are distinct states.

If publishing **partial PASS events** is permitted, before correction:

```text
W0: e01, e02, e04, e05
W1: e06, e08, e09, e10
```

After correction, e11/e12 may be added **after review and with appropriate revisions**. Disclose clearly that this **is not the complete source/window**, and that e03/e07 remain quarantined/FAIL. One critical FAIL in 1,001 events can justify BLOCK even at ~100% PASS rate. A drop in FAIL count alongside a drop in source throughput may simply reflect **fewer records arriving for inspection**; monitor source liveness and expected presence.

Comparing windows requires **identical rule semantics/version, denominator, cutoff, and source mix** so distribution shifts aren’t mistaken for quality improvements. Amount PASS does not imply ledger consistency PASS when references are unready. A waiver requires `waiver_id,scope,approved_by,valid_from/valid_to,reason,evidence` while preserving the original FAIL.

### 15.8. Exercise 8 — Dashboards and Audits

An acceptable summary includes:

| Window / Revision | Expected | Observed Unique | PASS | FAIL | Presence | PASS Rate | Late After Final | Gate |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| W0/1 | 6 | 5 | 4 | 1 | 83.33% | 80.00% | 0 known | HOLD |
| W1/1 | 6 | 5 | 4 | 1 | 83.33% | 80.00% | 0 known | HOLD |
| W0/2 | 6 | 6 | 5 | 1 | 100% | 83.33% | 1 | HOLD |
| W1/2 | 6 | 6 | 5 | 1 | 100% | 83.33% | 1 | HOLD |

Dashboards also need source heartbeat/sequence progress, per-partition watermark lag, event/processing/publish latencies, critical fail reason counts, correction backlog, current revision, and consumer publish status. To reproduce INITIAL after CORRECTED, you need **append-only receipt/final-rule history, source offsets/snapshots, and historical window publications**; a latest-only table is insufficient.

Sinks prevent double-applying corrected outputs via **unique stable window ID + revision**, inbox/outbox idempotency, and upsert/retract semantics. Raw PII stays in a secure evidence store with ACLs/retention; dashboards display only reason summaries, counts, and opaque evidence refs.

When W1 is final yet e12 arrives, the operator verifies source/version and arrival evidence, the reviewer/data owner approves correction per policy, creates **W1 revision 2**, recalculates the gate, preserves revision 1, and notifies consumers regarding upsert/retract/backfill.

Suggested communication:

> “In the initial publication, each 5-minute window evaluated 5 of 6 expected events: the PASS rate among evaluated events was 80%, while source expected presence stood at 83.33%. After receiving two post-finalization events, coverage rose to 100% and PASS rate to 83.33%, yet the two amount errors e03/e07 remain; the windows are not yet eligible for certification under the current gate.”

### 15.9. Exercise 9 — Without a Manifest

You cannot claim `100% expected presence` if the source provides neither expected event IDs/counts nor an authoritative sequence completeness contract. Grounded metrics that remain valid:

- PASS/FAIL/NOT_EVALUATED over **received events and applicable rules**, with denominators.
- Unique event count post-dedupe, conflict count, verified transport redeliveries.
- Arrival/processing delays, late-after-final counts, and correction backlog.
- Source heartbeat/offset/watermark progress and liveness.
- Throughput/drift **versus statistical baselines** with explicit uncertainty warnings, never called an exact missing count.

A 50% traffic drop while heartbeats continue could reflect real demand drops, time of day, holidays, channel shifts, or partial source loss; it **does not** prove exactly 50% of events are missing. A doubling of broker messages from retries likewise does not prove logical business throughput doubled.

To strengthen completeness evidence, producers can add **monotonic sequences per partition**, signed manifest counts/ID ranges, explicit end-of-window markers, transactional CDC source offsets, and semantically clear heartbeats. Statistical alerting models must specify baseline seasonality, source mix, min sample size, false-positive/false-negative behavior, and empty-window handling.

## 16. Event-Level and Window-Level Quality Checklist

### 16.1. Defining Inputs and Time

1. **Lock grain:** logical source event/version differs from physical broker receipt and rule evaluation attempt.
2. **Scoped event identity:** source, tenant, event ID, source event version, schema/correction semantics.
3. **Do not dedupe business events by receipt ID:** broker redeliveries can carry new receipt IDs.
4. **Define event time:** business meaning, timestamp format, UTC/timezone, and clock-skew checks.
5. **Define window type:** tumbling, hopping, sliding, or session, size, and half-open `[start,end)` bounds.
6. **Do not substitute ingest/processing time for event time** when consumers require business windows.
7. **Define lifecycle/cutoffs:** watermark, grace/allowed lateness, source idle policy, finalization timing, and revisions.
8. **Never treat watermarks as absolute completeness guarantees:** reconcile against manifests/sequences when exact source coverage is required.

### 16.2. Per-Event Checks

9. **Preflight schema/envelope:** event ID, source, version, currency, event type, event time, and payload format.
10. **Evidence-backed dedupe:** only identical identity/version/payload is a verified redelivery; conflicts go to quarantine.
11. **Separate rule outcomes:** PASS, FAIL, NOT_EVALUATED, NOT_APPLICABLE, missing final result.
12. **Require reasons/evidence:** FAIL records need rule version, reason, and authorized raw/snapshot refs.
13. **Never auto-mutate values to pass:** no `ABS(-20)` or `COALESCE(NULL,0)` without confirmed corrections.
14. **Separate validity from timeliness:** a late event can pass amount checks while failing arrival SLA.
15. **Dependency errors are not invalid data:** unready ledger/reference yields NOT_EVALUATED for dependent rules.

### 16.3. Window-Level and Population Checks

16. **Count at the right grain:** physical receipts, canonical events, expected IDs, evaluated events, and published effects.
17. **Expectation evidence:** without a source manifest/sequence, expected presence is N/A, never auto-100%.
18. **Don’t drop empty windows:** use a time grid/heartbeat/source schedule and explicit expected-empty checks.
19. **Bidirectional key-set checks:** missing and unexpected IDs must not cancel out in aggregate counts.
20. **Publish both PASS rate and coverage:** rule evaluation coverage differs from expected source presence.
21. **Separate late-within-grace from late-after-final:** do not count raw retries as logical late events.
22. **Verify control totals:** numeric/decimal, matching currency, sign, event type, grain, and reference source.
23. **Never sum overlapping windows or revisions:** preserve keys and proper update/retraction semantics.
24. **Report sample size and segments:** source/tenant/channel mix, min sample, seasonality, and confidence/limitations.

### 16.4. Operations, Quality Gates, and Security

25. **Window finalized ≠ automatically certified:** quality rules/gates carry distinct conclusions and publish states.
26. **Critical FAILs hold independent veto power:** never let high PASS rates mask a critical violation.
27. **ACK after durable commit:** inbox/dedupe, event state/outbox, and retries need transactions/idempotency.
28. **Versioned checkpoint/recovery:** restores must neither duplicate effects nor drop ACKed events.
29. **Corrections carry lineage:** parent publication, revision, event IDs, source/manifest/rule versions, and owner.
30. **Never overwrite history:** reproduce initial snapshots with known-at-time, re-evaluate into new runs/revisions.
31. **Retain late side outputs/quarantine:** deadlines, owners, backlogs, and approved redrive procedures.
32. **Protect evidence:** encryption, tenant isolation, ACLs, masking, retention, and access auditing.
33. **Monitor distinct clocks:** source/ingestion/processing/publication lag and per-partition watermarks.
34. **Never rely on a single FAIL chart:** heartbeats, source coverage, throughput, redelivery, criticals, correction backlog, and release state must appear together.

### 16.5. Mistakes to Spot Quickly

| Incorrect Statement or Practice | Why It Is Wrong | Correct Approach |
|---|---|---|
| “The window has zero errors, so the source is complete.” | Entire sources may be missing or cutoffs not reached. | Manifest/heartbeat/expected coverage and appropriate status. |
| “Window end passed, so no more events can arrive.” | Event time differs from arrival time; grace may still be open. | Check watermark + allowed lateness + lifecycle. |
| “W0 event arrived during W1, so it belongs to W1.” | Confuses event time with ingestion/processing time. | Assign windows via the event-time contract. |
| “Every Kafka message is a transaction.” | Broker redeliveries multiply events. | Logical identity/idempotency, not just `COUNT(*)`. |
| “Same event ID? Keep the latest message.” | Same ID/version with different payload may be a conflict. | Quarantine conflict or use source-approved revision semantics. |
| “NULL amount equals 0 in SUM.” | Hides missing mandatory fields. | Completeness rule FAIL; separate valid amount sum. |
| “Watermark advanced, so no older events remain.” | Watermark is not absolute proof of source completeness. | Late side output/correction and source manifest controls. |
| “High score makes one critical FAIL negligible.” | A single sensitive event can cause major harm. | Independent severity gates and consumer impact checks. |
| “Correction revision 2 is new revenue.” | Summing revisions causes double-counting. | Stable window ID + version-aware upsert/retraction. |
| “No expected IDs means completeness=100%.” | Seeing only observed items hides absences. | N/A + liveness/sequence/manifest evidence. |
| “Two windows with equal PASS rates have equal quality.” | Counts, coverage, source mix, and severity may differ. | Publish numerator/denominator, segments, and dimensions. |
| “Replay with new data and keep calling it the old report.” | Look-ahead bias, broken snapshot audit. | Versioned reproduce vs. re-evaluate. |

### 16.6. Four Self-Check Questions

1. **Does e05 received after window end belong to W0 or W1?** W0, because its event time lies in W0; the controller had not finalized when e05 arrived.
2. **Does e11 arriving after W0 final turn e03 FAIL into PASS?** No; e11 increases unique/PASS/valid amount and requires correction, while e03 remains failed.
3. **W0 evaluated 5/5 observed events—is the source 100% complete?** No; the manifest expects 6, so presence is only 5/6.
4. **If a consumer only keeps one final SUM without revision/manifest/watermark, can it audit late events?** Insufficient; event-level evidence, snapshots, and publication history are required.

**Key Takeaways:** **Event-level checks** determine whether each logical event satisfies specific rules, with what evidence, and how it should be handled; **window-level checks** measure whether the full cohort of events within an event-time interval is complete, valid, timely, and consistent. Watermarks coordinate closing times without replacing manifests; redeliveries do not create extra transactions; late-after-final events require corrections and audits; quality gates must never waive critical FAILs for an attractive headline percentage. Only by combining **SQL/Java, explicit grain, independent denominators, versioned lifecycles, and pipeline monitoring** can a **DATA_QUALITY** system detect stream anomalies early without losing data, corrupting totals, or hiding changes in published windows.
