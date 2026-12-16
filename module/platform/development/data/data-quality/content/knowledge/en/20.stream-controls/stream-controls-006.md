# Managing Check State and State Retention Time

An order stream may receive an **order creation event at 10:00** and a **payment event for that order at 10:04**. At 10:02, not seeing a payment yet **is not enough to declare the transaction failed**: the event may not have occurred yet, may still be in transit through the broker, or may arrive out of order. If the pipeline immediately writes `FAIL_MISSING_PAYMENT`, it triggers false alerts. Conversely, if the pipeline holds `PENDING` forever waiting for events that may never come, state memory and publication latency grow without bound.

The lesson **"Managing Check State and State Retention Time"** in the **Stream Controls** chapter of the **DATA_QUALITY** module addresses two related yet distinct decisions:

1. **What is the current evaluation status?** Insufficient evidence (`PENDING/UNKNOWN`), provisional conclusion (`PROVISIONAL`), or finalized under policy (`FINAL`)?
2. **How long should required state be retained?** State enabling event joins, deduplication, reconciliation, and failure recovery requires its own retention duration; **evicting state from memory must never equate to deleting audit evidence**.

Learners will distinguish **event time, processing time, watermark, allowed lateness, deadline, TTL, and retention**, design an **entity-keyed** state machine, analyze consequences of dropping state too early or retaining it too long, write **PostgreSQL** queries simulating checkpoint snapshots, and implement **Java 17** stateful event processing. The running example uses **5 orders and 10 event deliveries**, including **one duplicate delivery** and **one payment arriving past the watermark**.

Within **DATA_QUALITY**, stream controls verify more than data types. Rules assess **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Any `FAIL` must distinguish a **business rule violation** from a **late event past processing limits**, while preserving traces for remediation, reconciliation, or restatement when new evidence arrives.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **stream processing state**, **quality check status**, **business outcome**, **publication state**, and **audit history**.
2. Describe an `order_id`-keyed state machine with `PENDING`, `PASS_PROVISIONAL`, `FAIL_*_PROVISIONAL`, `PASS`, `FAIL_*`, `UNKNOWN`, and `REVIEW_LATE`.
3. Calculate **business deadlines**, **watermark-driven finalization points**, and **state cleanup times** from transparent policies.
4. Explain watermarks as **assumed event-time progress**, not ironclad proof that every older event has arrived.
5. Select separate retention windows for **join state, dedup state, finalized-decision index, checkpoints, and audits**, aligned to SLAs and replay horizons.
6. Design handling for **duplicates, out-of-order arrivals, late-but-allowed events, too-late events, orphan events, and silent sources**.
7. Know when to emit `PROVISIONAL`, when to mark `FINAL`, and when published results require **compensation/restatement**.
8. Write **PostgreSQL** simulating three checkpoints with timestamps and watermarks while classifying a duplicate delivery and a too-late payment.
9. Write **Java 17** tracking per-order state across events and watermarks, emitting finalized decisions once, and routing late arrivals for review.
10. Design metrics (**pending age, state bytes/keys, TTL expiry, watermark lag/stall, dedup hit rate, late event rate, unknown/finalization rate**) plus crash/replay tests.
11. Separate **checkpoint state recovery** from **long-term decision/audit retention**.
12. Evaluate how TTL impacts downstream accuracy, completeness, consistency, uniqueness, and timeliness.

## 2. Why Stream Checks Differ From Batch Checks

In a closed batch, the system can know the **expected record total** and check once all batch inputs close. In streaming, related events arrive **asynchronously**; an entity's status progresses from insufficient evidence to complete proof.

| Concern | Closed Batch | Continuous Stream |
|---|---|---|
| Check scope | Bounded snapshot/partition | Continuously advancing events and entity keys |
| When is data sufficient? | Manifest/source close | Watermark, timers, source contracts, deadlines |
| Incomplete outcomes | Batch `UNKNOWN` or pending close | Per-key `PENDING/PROVISIONAL` |
| Duplicates | Key deduplication inside snapshot | Dedup by event ID/source offset over retention window |
| Late events | Snapshot backfill/re-versioning | Late side output, state correction/retraction |
| Processing memory | Bounded by batch size | Keyed state grows unbounded without TTL/cleanup |
| Failure recovery | Batch/snapshot replay | Checkpoints + offset replay + idempotent sinks |
| Time semantics | Typically post-period | Event time vs. processing time and watermarks |

**Receiving one event does not mean a business workflow has completed.** Seeing only `ORDER_CREATED` is not proof an order went unpaid while its deadline remains open. Conversely, a missing payment past deadline + lateness window yields `FAIL_MISSING_PAYMENT` **under source contract**, which remains a policy-bounded finding rather than proof no payment happened anywhere in real life.

### 2.1. Four Distinct State Types Often Conflated

| State Type | Example | Stored Where, Used For |
|---|---|---|
| **Processing state** | `ORDER` received; awaiting `PAYMENT`; active timer | Keyed state in stream engine |
| **Quality state** | `PENDING`, `PASS_PROVISIONAL`, `FAIL_AMOUNT`, `UNKNOWN` | Rule engine / versioned decision store |
| **Delivery/publication state** | `NOT_PUBLISHED`, `PUBLISHED`, `RETRACTED`, `SUPERSEDED` | Serving pointer / outbox / consumers |
| **Audit/recovery state** | Input events, old/new decisions, reasons, offsets | Append-only ledger, object store/CDC/snapshots |

An order can hold **`quality=PASS`** while **`publication=NOT_PUBLISHED`** as results await downstream delivery. Or it can receive **`quality=FAIL_MISSING_PAYMENT` in version 1**, then receive late evidence and issue **decision version 2** via correction workflows. Never delete version 1 just because version 2 supersedes it.

## 3. Event Time, Processing Time, and Watermark

Notation:

- `event_at`: when the business event occurred at the source.
- `ingested_at`: when the system received/read the message.
- `processed_at`: when the operator executed logic.
- `watermark` \(W\): event-time mark by which the processor assumes older events **have generally arrived** per policy/observation.
- `deadline`: business cutoff, such as payment deadline after order creation.
- `allowed_lateness`: extra grace margin for out-of-order arrivals.
- `state_cleanup_at`: when keyed join state can safely be evicted—**distinct** from finalization time.

Illustrative configuration:

\[
\mathrm{payment\_deadline}
=\mathrm{order\_event\_at}+10\ \text{minutes}
\]

\[
\mathrm{finalize\_at}
=\mathrm{payment\_deadline}+5\ \text{minutes}.
\]

When **watermark** reaches \(\mathrm{finalize\_at}\), the system can finalize per **source completion contract**:

\[
W\ge\mathrm{finalize\_at}
\ \Longrightarrow\ 
\text{eligible for FINAL under policy}.
\]

This is an **operational criterion**, not proof that too-late events cannot arrive. Sources capable of emitting delayed events after the watermark require **late-event handling** and restatement workflows.

### 3.1. Single-Order Example

Order **O104** is created at **10:02**:

| Milestone | Value |
|---|---|
| Order event time | 10:02 |
| Payment deadline (10 minutes) | **10:12** |
| Allowed lateness (5 minutes) | 5 minutes |
| Finalize when watermark reaches | **10:17** |
| Illustrative cleanup buffer (2 minutes event-time) | 2 minutes |
| Event-time cleanup target | **10:19** |

A payment with `event_at=10:09` meets the **business deadline**. Yet if it reaches the system at **10:21** when the watermark is **already 10:20**, it is **too late for the permitted evaluation window**. The system must not pretend it knew about the payment at 10:17; instead, it writes a **late evidence** record and decides whether to restate the prior decision.

### 3.2. Never Substitute Processing Time for Event Time

Suppose payment event time is 10:09 and ingestion time is 10:21:

- **Evaluate business payment SLA** using `event_at`: 10:09 is within 10 minutes of 10:02.
- **Measure transport/ingest lag** using `ingested_at - event_at`: 12 minutes.
- **Check watermark cutoff**: 10:09 precedes watermark 10:20, so it cannot silently enter an already finalized result.

Evaluating payment SLA using `ingested_at` would misclassify a timely customer payment as a **late payment** due to **pipeline delivery delay**. Those measure two separate dimensions: **business timeliness** and **pipeline arrival timeliness**.

## 4. Watermarks Are Not Wall Clocks

In streaming engines, watermarks reflect event-time progression across partitions/operators and **idle partitions**. You cannot simply assume:

\[
W=\text{wall-clock now}-5\text{ minutes}
\]

in general. One silent input partition can **stall the entire operator watermark**, even if wall-clock time advances into tomorrow. Conversely, a fast-advancing partition can push slower partitions' events into being marked late without a proper watermark strategy.

**Two opposing risks:**

- Watermark **too fast** → premature finalization, excessive late events, missing evidence, false `FAIL_MISSING`.
- Watermark **too slow** → long-lived state, rising `PENDING` counts, delayed dashboards, bloated checkpoints.

Choose watermark strategies based on **event lateness distributions, source behavior, cross-partition skew, SLAs, business impact, and correction policies**.

### 4.1. When the Watermark Stalls

Never emit `FAIL_MISSING_PAYMENT` solely because a **processing-time timeout** elapsed when the policy requires watermark confirmation. Emit an operational signal instead:

~~~text
quality_status = UNKNOWN
processing_status = STALLED_WATERMARK
reason = INPUT_PARTITION_IDLE_OR_UNAVAILABLE
action = ALERT / REVIEW / FAIL_CLOSED_PUBLICATION
~~~

Processing-time alarms catch infrastructure faults, yet **must not pose as proof that an order lacked payment**.

### 4.2. Engine Semantics Differ

`watermark`, `window close`, `allowed lateness`, and `state TTL` behave slightly differently across Apache Flink, Spark Structured Streaming, Kafka Streams, and custom operators. Some keyed-state TTLs run on **processing time** with lazy/best-effort cleanup, while window timers run on **event time**. This lesson sets a **conceptual contract** with an illustrative Java simulation; real deployments must validate exact **API/version semantics and runtime behavior**.

## 5. State Machine for Evaluating One Order

Illustrative rules:

- On `ORDER_CREATED`: store `order_id`, `expected_amount`, `order_event_at`.
- On `PAYMENT_CONFIRMED`: join by `order_id`, check amount and business deadline.
- If a valid payment **arrives before window close**, emit a **provisional result**.
- When watermark reaches `order_event_at + 15 minutes`, emit **FINAL** over the observed snapshot.
- Payment arriving past watermark → **late side output**, never silently mutating FINAL.
- Duplicate event ID → **dedup**, avoiding duplicate payments or penalties.

### 5.1. States

| State | Meaning | Is It Final? |
|---|---|---|
| **PENDING** | Has ORDER, lacks sufficient payment evidence; window open | No |
| **PASS_PROVISIONAL** | Payment matches amount and SLA, watermark not yet at close | No |
| **FAIL_AMOUNT_PROVISIONAL** | Payment amount mismatches expected; awaiting window close/review | No |
| **FAIL_PAYMENT_SLA_PROVISIONAL** | Payment event time exceeds deadline | No |
| **PASS** | FINAL per watermark; payment valid in amount and timeliness | Yes, under policy/version |
| **FAIL_AMOUNT_MISMATCH** | FINAL: amount mismatch | Yes |
| **FAIL_PAYMENT_SLA** | FINAL: business payment event time was late | Yes |
| **FAIL_MISSING_PAYMENT** | FINAL: no eligible payment observed within window | Yes, though open to late correction |
| **UNKNOWN** | Insufficient basis to conclude: lost source, anomalous clock, untrusted watermark | Do not treat as PASS |
| **REVIEW_LATE** | Evidence arrived after FINAL; requires review/new version | Workflow status; does not overwrite prior decision |

**PENDING** is a **temporary** waiting state, not a rule FAIL. **UNKNOWN** signals lost trust in checks/sources; prolonged PENDING past operational SLAs may escalate to UNKNOWN to block unsafe publication.

### 5.2. State Transition Diagram

~~~mermaid
flowchart TD
    A["Schema-valid ORDER_CREATED"] --> B["PENDING; register event-time timer"]
    B --> C{"Non-duplicate PAYMENT in window?"}
    C -- "Yes" --> D{"Amount/SLA?"}
    D -- "Matches & on time" --> E["PASS_PROVISIONAL"]
    D -- "Amount mismatch" --> F["FAIL_AMOUNT_PROVISIONAL"]
    D -- "Late business SLA" --> G["FAIL_PAYMENT_SLA_PROVISIONAL"]
    C -- "Not yet seen" --> H{"Watermark >= order+15m?"}
    H -- "No" --> B
    H -- "Yes" --> I["FAIL_MISSING_PAYMENT (FINAL)"]
    E --> J{"Watermark >= order+15m?"}
    F --> J
    G --> J
    J -- "No" --> K["Hold provisional & join state"]
    J -- "Yes" --> L["Emit FINAL + persist decision version"]
    I --> M["Retention/cleanup per policy"]
    L --> M
    M --> N{"Late evidence?"}
    N -- "Yes" --> O["Side output → review/correction version"]
    N -- "No" --> P["Clean join state via timer/TTL"]
~~~

This diagram shows the **baseline single-payment contract**. Installment payments, refunds, cancellations, order edits, or `PAYMENT_REVERSED` require domain-specific **event algebra, ordering, aggregation, and state versioning**.

### 5.3. Why Maintain Provisional States?

Suppose O101 pays promptly at 10:04; emitting **PASS_PROVISIONAL** gives operations fast visibility. However, if reversals or corrections remain possible within the window, that outcome can change. Once the watermark crosses 10:15, **PASS v1** finalizes over the observed evidence.

When downstream consumers accept **final conclusions only**, withhold provisional outputs from official serving and keep them strictly in operational state tables. Balance **freshness expectations** against **restatement risk**.

## 6. Each State Type Needs Its Own Retention Horizon

Applying one blanket `TTL=30 minutes` to **all state** is usually wrong. Size retention per **data grain, purpose, replay capability, cost, and audit duty**.

| State Type | Key & Example | Purpose | Illustrative Policy |
|---|---|---|---|
| **Join state** | `order_id → ORDER/PAYMENT` | Pair events and evaluate rules | Retain past deadline + lateness; clean after FINAL |
| **Pending timer metadata** | `order_id → finalize_at` | Trigger finalization eligibility | Keep until timer fires with checkpoint recovery |
| **Dedup index** | `(source,event_id)` | Prevent double application | 24h **processing-time** here; size to real replay horizon |
| **Final decision index** | `(tenant,order_id,version)` | Detect late arrivals & prevent regressions | 7 days here or longer per business need |
| **Rule evaluation evidence** | `decision_id,rule_id,evidence_ref` | Explain PASS/FAIL reasons | Durable store per approved retention/cost |
| **Audit/event ledger** | Raw inputs, corrections, approvers, offsets | Traceability, recovery, forensics | E.g., 90+ days; **independent of keyed-state TTL** |
| **Checkpoint/savepoint** | State backend + offsets/timers | Restarts and upgrades | Sized to RPO/RTO recovery counts |
| **Serving/publication pointer** | `order_id → active_decision_version` | Current authoritative answer | Update via versions/compensation; never purge on join TTL |
| **Metrics aggregates** | `window/source/rule → count` | Monitoring and scoring | Aligned to dashboards/SLAs/windows/versions |

**24 hours, 7 days, and 90 days are teaching placeholders**, not universal rules. Regulatory or privacy obligations dictate actual retention; never copy one TTL globally across jurisdictions or business lines.

### 6.1. Cleanup Timers vs. Engine TTL

For O104:

\[
\mathrm{finalize\_at}=10{:}17
\]

plus a 2-minute **state cleanup buffer**:

\[
\mathrm{eventTimeCleanupAt}=10{:}19.
\]

This is an **application-computed event-time target**; its timer fires only when the **watermark** reaches 10:19. If the watermark stalls at 10:11, wall-clock 10:19 **does not trigger event-time cleanup**.

Conversely, **processing-time engine TTL** expires relative to access/write wall-clock time and may perform **lazy/best-effort** compaction. If TTL evicts join state **before the event-time finalization timer fires**, orders vanish mid-evaluation, causing wrong or missing outputs.

**Rule:** drive **conclusions** with event-time timers; use engine TTL strictly as a **bounded resource safety net**, never as a business clock.

### 6.2. Sizing Dedup Retention to the Replay Horizon

If a broker retains replayable messages for **48 hours** yet dedup state expires after **1 hour**, a replayed `PAYMENT_CONFIRMED` after 2 hours looks like a **brand new event** because its key already expired.

Mitigate by:

- Aligning dedup TTL to replay horizons and max redelivery delays.
- Pairing **consumer offsets with atomic checkpoints** per framework semantics.
- Enforcing **unique idempotency keys at durable sinks** (`event_id`/`decision_id`).
- Versioning corrections explicitly rather than treating all old `order_id`s as duplicates.
- Monitoring **duplicates beyond TTL** and routing unverified replays to review.

**24-hour dedup in this lesson is insufficient** if production contracts allow 72-hour redeliveries without downstream unique constraints.

## 7. What Fails When Retention Is Too Short or Too Long?

| Misconfiguration | Impact on DATA_QUALITY |
|---|---|
| Evicting ORDER state before `finalize_at` | Timely payment lacks ORDER to join; false missing / orphan |
| Losing timers across checkpoints without restore | Orders stay `PENDING` forever |
| Purging dedup keys before replay horizon | Double-counted payments; breaks uniqueness and totals |
| Storing unversioned FINAL allowing silent overwrites | Unreproducible history; dashboards shift silently |
| Keeping `PENDING` indefinitely during watermark stalls | Bloated state store; degraded timeliness |
| Keeping full raw PII in active state too long | Privacy exposure, larger attack surface, higher cost |
| Purging audits alongside state TTL | Impossible to explain why a `FAIL` was published |
| Turning wall-clock timeouts into business FAILs | Infrastructure faults masquerade as business failures |
| RAM-only state without checkpoints | Restarts lose in-flight progress and outcomes |
| No retention policy for late side outputs | Uncontrolled retroactive restatement rates |
| Unversioned rules or TTLs | Identical replays yield different results without explanation |

State management balances **quality and operations**: tight TTLs conserve RAM yet hurt accuracy; long TTLs raise join recall yet strain SLAs and state budgets.

## 8. Core Dataset: 5 Orders, 10 Event Deliveries

All timestamps use **`Asia/Ho_Chi_Minh`** on **2026-12-10**. `event_at` reflects business occurrence, `ingested_at` records operator receipt, and `watermark_at_ingest` is the **watermark known immediately before each event is evaluated** in this example. Never infer watermarks from a fixed retrospective timestamp in production.

### 8.1. Orders

| Order | Event ID | Order Event Time | Expected Amount (VND) | Payment Deadline | Finalize At |
|---|---|---|---:|---|---|
| **O101** | ORD-101 | 10:00 | 120,000 | **10:10** | **10:15** |
| **O102** | ORD-102 | 10:01 | 200,000 | **10:11** | **10:16** |
| **O103** | ORD-103 | 10:03 | 180,000 | **10:13** | **10:18** |
| **O104** | ORD-104 | 10:02 | 90,000 | **10:12** | **10:17** |
| **O105** | ORD-105 | 10:04 | 150,000 | **10:14** | **10:19** |

### 8.2. Payments and Redelivery

| Event ID | Order | Payment Event Time | Ingested At | Amount (VND) | Meaning |
|---|---|---|---|---:|---|
| **PAY-101** | O101 | 10:04 | 10:04:40 | **120,000** | Matches, 4 min on time |
| **PAY-105** | O105 | 10:07 | 10:07:50 | **140,000** | Short by 10,000 |
| **PAY-105** *(redelivered)* | O105 | 10:07 | 10:08:00 | **140,000** | **Duplicate event ID**, not a second payment |
| **PAY-102** | O102 | 10:15 | 10:16:10 | **200,000** | Amount matches, **4 min past business SLA** |
| **PAY-104** | O104 | 10:09 | **10:21:00** | **90,000** | Within business SLA, **too late past watermark** |

**O103 receives no PAYMENT in the sample stream.** O104's payment occurred at 10:09 (within its 10:12 deadline) yet arrived only after the watermark passed 10:20. Never inject it retroactively as if known at 10:17.

### 8.3. Observed Timeline and Watermarks

~~~text
Event time (business):
10:00  O101 order ----- PAY-101(10:04) ------ deadline 10:10 - close 10:15
10:01  O102 order -------- deadline 10:11 ---- PAY-102(10:15) - close 10:16
10:02  O104 order ------- PAY-104(10:09) ---- deadline 10:12 - close 10:17
10:03  O103 order -------- deadline 10:13 ----------------------- close 10:18
10:04  O105 order --- PAY-105(10:07; amount mismatch) --- close 10:19

Processing/ingestion:
10:04:40  PAY-101 arrives
10:07:50  PAY-105 arrives
10:08:00  PAY-105 redelivered
10:12:00  checkpoint T1, watermark = 10:12
10:16:10  PAY-102 arrives (watermark at arrival = 10:12)
10:20:00  checkpoint T2, watermark = 10:20
10:21:00  PAY-104 arrives (watermark at arrival = 10:20) → TOO_LATE
10:22:00  checkpoint T3, watermark = 10:20
~~~

### 8.4. Finalizing Across Three Checkpoints

| Order | T1: W=10:12 | T2: W=10:20 | T3: W=10:20, after PAY-104 |
|---|---|---|---|
| O101 | **PASS_PROVISIONAL** | **PASS** | PASS |
| O102 | **PENDING** | **FAIL_PAYMENT_SLA** | FAIL_PAYMENT_SLA |
| O103 | **PENDING** | **FAIL_MISSING_PAYMENT** | FAIL_MISSING_PAYMENT |
| O104 | **PENDING** | **FAIL_MISSING_PAYMENT** | **FAIL_MISSING_PAYMENT + late evidence needing review** |
| O105 | **FAIL_AMOUNT_PROVISIONAL** | **FAIL_AMOUNT_MISMATCH** | FAIL_AMOUNT_MISMATCH |

T1 rationale:

- O101 and O105 have received PAYMENTs, yet watermark 10:12 has **not reached their closing marks** (10:15/10:19), keeping them **provisional**.
- O102 has not received a PAYMENT by processing checkpoint T1; its 10:11 business deadline passed, yet the evaluation window stays open until watermark 10:16, keeping it `PENDING`.
- O104 actually had a payment at 10:09 in the dataset, yet its message had **not arrived** at T1 or T2. At T2, the current verdict is `FAIL_MISSING` given evidence received prior to close.
- T3 receives PAY-104 past the watermark, so it **does not silently mutate** the FINAL status; it emits a traced review/correction record.

### 8.5. Transparent Count Summary

| Metric | Sample Value |
|---|---:|
| Distinct orders | **5** |
| Raw message arrivals at operator | **10** |
| Distinct event IDs | **9** |
| Duplicate deliveries (`PAY-105`) | **1** |
| Distinct PAYMENT IDs | **4** |
| PAYMENTs admitted to main join logic | **3** |
| PAYMENTs classified TOO_LATE | **1** |
| T1: PENDING count | **3** |
| T1: provisional outcomes | **2** |
| T2: FINAL decisions count | **5** |
| T2: PASS | **1** |
| T2: FAIL_PAYMENT_SLA | **1** |
| T2: FAIL_AMOUNT_MISMATCH | **1** |
| T2: FAIL_MISSING_PAYMENT | **2** |
| T3: late evidence needing review | **1** |

**Never equate `event arrival attempts` with `orders`**, and never treat a redelivered duplicate message as a second payment transaction.

## 9. Business Timeliness and Ingestion Timeliness Are Separate Checks

For O102:

\[
\mathrm{payment\_latency}_{business}
=10{:}15-10{:}01=\boxed{14\text{ minutes}}.
\]

With a 10-minute SLA, this is **`FAIL_PAYMENT_SLA`** even though the message arrived before O102's watermark close (10:16).

For O104:

\[
\mathrm{payment\_latency}_{business}
=10{:}09-10{:}02=\boxed{7\text{ minutes}}.
\]

Assuming truthful event evidence, payment occurred **within the business deadline**. Yet ingest delay:

\[
\mathrm{ingestion\_latency}
=10{:}21-10{:}09=\boxed{12\text{ minutes}}.
\]

Arrival occurred **after watermark** 10:20, so the operator routes it `TOO_LATE`. Two distinct metrics apply:

- `business_payment_sla`: measures **business payment timeliness**.
- `pipeline_arrival_lateness`: measures **data delivery timeliness**.
- `state_completeness_as_of_watermark`: reflects **completeness under policy scope at closing time**.

Post-review, if PAY-104 is verified authentic, **decision v2** can restate O104 while preserving **decision v1 `FAIL_MISSING`** and the late-arrival audit explaining prior report impact.

## 10. Rule Dependencies: Do Not Multiply One Source Fault Into False FAILs

If ORDER lacks `order_id`, it cannot join PAYMENT or deduplicate by entity. If `event_at` is missing or untrusted, payment SLA cannot be scored via event time. If order or payment amount is NULL, **`AMOUNT_MATCH`** may need `NOT_EVALUATED` rather than defaulting to FAIL (unless the completeness rule itself flags NULLs).

| Rule | Prerequisite | When Missing |
|---|---|---|
| **EVENT_ID_PRESENT** | Message carries event ID | Completeness rule FAIL |
| **EVENT_ID_UNIQUE_WITHIN_HORIZON** | Trusted event ID & live dedup state | `UNKNOWN` or review beyond retention |
| **ORDER_ID_PRESENT** | Entity key present | Completeness rule FAIL |
| **ORDER_PAYMENT_JOIN** | Order key and open time policy | `PENDING`/`UNKNOWN` prior to close |
| **AMOUNT_MATCH** | Valid order and payment amounts | `NOT_EVALUATED` when inputs missing |
| **PAYMENT_SLA** | Valid event times and matched ORDER/PAYMENT | `NOT_EVALUATED`/`UNKNOWN` when uncomputable |
| **ORDER_UNIQUENESS** | Business key / source namespace | `FAIL` if true duplicates found |
| **FRESHNESS** | Trusted `event_at`, `ingested_at`, timezone | `UNKNOWN` when timestamps lose trust |

Interpret record quality alongside its **evaluable rule set** and `evaluation_coverage`. Never call a PENDING order **100% passing** simply because three basic schema checks passed.

## 11. What Must Persist Even After FINAL?

After finalizing O104 as `FAIL_MISSING_PAYMENT` at watermark 10:20, **join payloads** can be purged to free memory. Yet retain at least:

~~~text
order_id=O104
decision_id=O104:quality:v1
decision_version=1
quality_status=FAIL_MISSING_PAYMENT
order_event_at=2026-12-10T10:02+07:00
business_deadline=2026-12-10T10:12+07:00
closed_by_watermark=2026-12-10T10:20+07:00
policy_version=ORDER_PAYMENT_DQ_V1
source_offsets=...
input_snapshot_or_event_refs=...
result_recorded_at=...
publication_status=...
~~~

When PAY-104 arrives at 10:21, a **finalized-decision index** recognizes it as evidence for an already closed order. Even if that fast index has expired, the pipeline must still consult a **durable decision ledger** or route to `UNKNOWN_ORPHAN / REVIEW`, never creating a second order record with the same ID.

**State cleanup is resource management; retaining raw/decision records is auditability and recovery.** Separate the two policies.

## 12. PostgreSQL: Simulating a Stream With Arrival Times and Watermarks

These SQL statements execute inside **one PostgreSQL session** using **`TEMP TABLE/VIEW`**s without altering production data. PostgreSQL here serves as a **snapshot-as-of stream simulator**, not a native streaming engine with event-time timers. Embedding `watermark_at_ingest` expresses **the watermark active when each message arrived**; production Flink/Kafka Streams/Spark setups have distinct timer/watermark semantics requiring validation.

### 12.1. Event Arrivals Table

~~~sql
CREATE TEMP TABLE dq_demo_stream_arrivals (
    arrival_seq BIGINT GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,
    event_id TEXT NOT NULL,
    event_kind TEXT NOT NULL
        CHECK (event_kind IN ('ORDER','PAYMENT')),
    order_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL,
    watermark_at_ingest TIMESTAMPTZ NOT NULL,
    amount_vnd BIGINT NOT NULL,
    CHECK (amount_vnd > 0)
);

INSERT INTO dq_demo_stream_arrivals
    (event_id,event_kind,order_id,event_at,
     ingested_at,watermark_at_ingest,amount_vnd)
VALUES
-- Five ORDERs in actual operator arrival order.
('ORD-101','ORDER','O101',
 '2026-12-10 10:00:00+07',
 '2026-12-10 10:00:30+07',
 '2026-12-10 09:55:00+07',120000),

('ORD-102','ORDER','O102',
 '2026-12-10 10:01:00+07',
 '2026-12-10 10:01:15+07',
 '2026-12-10 09:55:00+07',200000),

('ORD-104','ORDER','O104',
 '2026-12-10 10:02:00+07',
 '2026-12-10 10:02:20+07',
 '2026-12-10 09:55:00+07',90000),

('ORD-103','ORDER','O103',
 '2026-12-10 10:03:00+07',
 '2026-12-10 10:03:30+07',
 '2026-12-10 10:00:00+07',180000),

('ORD-105','ORDER','O105',
 '2026-12-10 10:04:00+07',
 '2026-12-10 10:04:30+07',
 '2026-12-10 10:00:00+07',150000),

-- On-time payment with matching amount.
('PAY-101','PAYMENT','O101',
 '2026-12-10 10:04:00+07',
 '2026-12-10 10:04:40+07',
 '2026-12-10 10:00:00+07',120000),

-- Wrong-amount payment within window.
('PAY-105','PAYMENT','O105',
 '2026-12-10 10:07:00+07',
 '2026-12-10 10:07:50+07',
 '2026-12-10 10:04:00+07',140000),

-- Redelivery with same event ID and business payload.
('PAY-105','PAYMENT','O105',
 '2026-12-10 10:07:00+07',
 '2026-12-10 10:08:00+07',
 '2026-12-10 10:04:00+07',140000),

-- Arrived before watermark finalization yet past SLA.
('PAY-102','PAYMENT','O102',
 '2026-12-10 10:15:00+07',
 '2026-12-10 10:16:10+07',
 '2026-12-10 10:12:00+07',200000),

-- Arrived AFTER watermark crossed 10:20:
-- event time 10:09 < watermark_at_ingest 10:20.
('PAY-104','PAYMENT','O104',
 '2026-12-10 10:09:00+07',
 '2026-12-10 10:21:00+07',
 '2026-12-10 10:20:00+07',90000);
~~~

There are **10 message deliveries** yet **9 distinct event IDs**, as `PAY-105` arrives twice. Never put `UNIQUE(event_id)` on the raw arrivals layer—rejecting duplicates at landing erases visibility into duplicate rates. Processing maintains dedicated dedup state while raw stores every delivery.

### 12.2. Checking Duplicates and Possible Event ID Collisions

~~~sql
SELECT
    event_id,
    COUNT(*) AS deliveries,
    COUNT(DISTINCT (
        event_kind,order_id,event_at,amount_vnd
    )) AS distinct_business_payloads
FROM dq_demo_stream_arrivals
GROUP BY event_id
HAVING COUNT(*) > 1
ORDER BY event_id;
~~~

Output:

| `event_id` | `deliveries` | `distinct_business_payloads` |
|---|---:|---:|
| **PAY-105** | **2** | **1** |

`distinct_business_payloads=1` confirms a **redelivery of identical business content** in the sample dataset. If the same `event_id` carries **differing payloads**, never discard one arbitrarily: treat it as **ID collision/source corruption**, retain evidence, and raise `CONFLICT`. Multi-source/multi-tenant systems should key dedup on `(source,tenant,event_id)` or a contracted namespace rather than assuming global uniqueness.

### 12.3. Detecting Events Arriving Past the Watermark

~~~sql
SELECT
    event_id,order_id,event_kind,
    event_at,ingested_at,watermark_at_ingest,
    EXTRACT(
        EPOCH FROM (ingested_at-event_at)
    ) / 60.0 AS ingestion_delay_minutes
FROM dq_demo_stream_arrivals
WHERE event_kind='PAYMENT'
  AND event_at < watermark_at_ingest
ORDER BY ingested_at;
~~~

Only `PAY-104` matches: event time **10:09**, arrival watermark **10:20**, ingestion delay **12 minutes**. Do not conclude `PAYMENT_SLA=FAIL`, because business event time stayed within deadline; this is **`TOO_LATE_FOR_MAIN_EVALUATION`**, routing to late side output.

**Boundary semantics:** this lesson defines `event_at < watermark_at_ingest` as late; events equal to watermark are accepted. Real engines define **inclusive/exclusive bounds** by API and policy—always write unit tests right on the boundary.

## 13. PostgreSQL: Three Checkpoints and Per-Order State

Define three checkpoints:

| Checkpoint | Observed Receipts Through | Watermark | Purpose |
|---|---|---|---|
| **T1** | 10:12 | 10:12 | Pending/provisional snapshot |
| **T2** | 10:20 | 10:20 | All five orders finalized |
| **T3** | 10:22 | 10:20 | Received late `PAY-104` |

Crucial point: `PAY-102` arrived when the watermark was **10:12**, so it **was admitted by main logic**, even though by T2 the watermark advanced to 10:20. Never use the **current** watermark to retroactively disqualify older events; always check the **watermark state at the time the event was processed**.

### 13.1. View Computing Status by Checkpoint

~~~sql
CREATE TEMP VIEW dq_demo_stream_status_by_checkpoint AS
WITH checkpoints AS (
    SELECT
        checkpoint_name,
        as_of_ingest::TIMESTAMPTZ AS as_of_ingest,
        watermark_at::TIMESTAMPTZ AS watermark_at
    FROM (
        VALUES
        (
            'T1',
            '2026-12-10 10:12:00+07',
            '2026-12-10 10:12:00+07'
        ),
        (
            'T2',
            '2026-12-10 10:20:00+07',
            '2026-12-10 10:20:00+07'
        ),
        (
            'T3',
            '2026-12-10 10:22:00+07',
            '2026-12-10 10:20:00+07'
        )
    ) AS input(
        checkpoint_name,as_of_ingest,watermark_at
    )
),
visible AS (
    SELECT
        cp.checkpoint_name,
        cp.watermark_at,
        a.arrival_seq,a.event_id,a.event_kind,
        a.order_id,a.event_at,a.ingested_at,
        a.watermark_at_ingest,a.amount_vnd,
        ROW_NUMBER() OVER (
            PARTITION BY cp.checkpoint_name,a.event_id
            ORDER BY a.ingested_at,a.arrival_seq
        ) AS event_delivery_rank
    FROM checkpoints AS cp
    JOIN dq_demo_stream_arrivals AS a
      ON a.ingested_at <= cp.as_of_ingest
),
dedup AS (
    SELECT *
    FROM visible
    WHERE event_delivery_rank=1
),
order_events AS (
    SELECT
        checkpoint_name,watermark_at,order_id,
        event_at AS order_at,
        amount_vnd AS expected_amount
    FROM dedup
    WHERE event_kind='ORDER'
),
accepted_payments AS (
    SELECT *
    FROM dedup
    WHERE event_kind='PAYMENT'
      AND event_at >= watermark_at_ingest
),
payment_per_order AS (
    SELECT
        checkpoint_name,order_id,
        COUNT(*) AS payment_count,
        MIN(event_at) AS paid_at,
        MIN(amount_vnd) AS paid_amount
    FROM accepted_payments
    GROUP BY checkpoint_name,order_id
)
SELECT
    o.checkpoint_name,
    o.watermark_at,
    o.order_id,
    o.order_at,
    o.expected_amount,
    o.order_at + INTERVAL '10 minutes'
        AS payment_deadline,
    o.order_at + INTERVAL '15 minutes'
        AS finalize_at,
    COALESCE(p.payment_count,0) AS payment_count,
    p.paid_at,p.paid_amount,
    CASE
        WHEN COALESCE(p.payment_count,0) > 1
        THEN CASE
            WHEN o.watermark_at >=
                 o.order_at+INTERVAL '15 minutes'
                THEN 'FAIL_MULTIPLE_PAYMENTS'
            ELSE 'FAIL_MULTIPLE_PAYMENTS_PROVISIONAL'
        END

        WHEN p.payment_count=1
         AND p.paid_amount IS DISTINCT FROM
             o.expected_amount
        THEN CASE
            WHEN o.watermark_at >=
                 o.order_at+INTERVAL '15 minutes'
                THEN 'FAIL_AMOUNT_MISMATCH'
            ELSE 'FAIL_AMOUNT_PROVISIONAL'
        END

        WHEN p.payment_count=1
         AND p.paid_at < o.order_at
        THEN CASE
            WHEN o.watermark_at >=
                 o.order_at+INTERVAL '15 minutes'
                THEN 'FAIL_EVENT_ORDER'
            ELSE 'FAIL_EVENT_ORDER_PROVISIONAL'
        END

        WHEN p.payment_count=1
         AND p.paid_at >
             o.order_at+INTERVAL '10 minutes'
        THEN CASE
            WHEN o.watermark_at >=
                 o.order_at+INTERVAL '15 minutes'
                THEN 'FAIL_PAYMENT_SLA'
            ELSE 'FAIL_PAYMENT_SLA_PROVISIONAL'
        END

        WHEN p.payment_count=1
        THEN CASE
            WHEN o.watermark_at >=
                 o.order_at+INTERVAL '15 minutes'
                THEN 'PASS'
            ELSE 'PASS_PROVISIONAL'
        END

        WHEN o.watermark_at >=
             o.order_at+INTERVAL '15 minutes'
            THEN 'FAIL_MISSING_PAYMENT'
        ELSE 'PENDING'
    END AS quality_status
FROM order_events AS o
LEFT JOIN payment_per_order AS p
  ON p.checkpoint_name=o.checkpoint_name
 AND p.order_id=o.order_id;
~~~

**Simulation scope:** each order has exactly **one ORDER event**, at most one logical payment in standard cases, and duplicates share the **same event ID**. The `FAIL_MULTIPLE_PAYMENTS` branch guards against two distinct payment IDs, though production requires policies for **partial payments, refunds, payment retries, summed amounts, and event revisions**. Likewise, SQL snapshot simulation does not replace validating live stream engine timers and checkpoints.

### 13.2. Checking Detailed Outcomes

~~~sql
SELECT
    checkpoint_name,order_id,
    payment_count,quality_status
FROM dq_demo_stream_status_by_checkpoint
ORDER BY checkpoint_name,order_id;
~~~

Expected output:

| Checkpoint | O101 | O102 | O103 | O104 | O105 |
|---|---|---|---|---|---|
| **T1** | PASS_PROVISIONAL | PENDING | PENDING | PENDING | FAIL_AMOUNT_PROVISIONAL |
| **T2** | PASS | FAIL_PAYMENT_SLA | FAIL_MISSING_PAYMENT | FAIL_MISSING_PAYMENT | FAIL_AMOUNT_MISMATCH |
| **T3** | PASS | FAIL_PAYMENT_SLA | FAIL_MISSING_PAYMENT | FAIL_MISSING_PAYMENT | FAIL_AMOUNT_MISMATCH |

At T3, `PAY-104` appears in **raw arrivals**, yet stays excluded from `accepted_payments` because it arrived **past the watermark**. Read the **late side output** to view this evidence rather than changing the main query's result.

### 13.3. Aggregating Statuses per Checkpoint

~~~sql
SELECT
    checkpoint_name,
    quality_status,
    COUNT(*) AS order_count
FROM dq_demo_stream_status_by_checkpoint
GROUP BY checkpoint_name,quality_status
ORDER BY checkpoint_name,quality_status;
~~~

Totals:

| Checkpoint | PENDING | Provisional outcomes | FINAL outcomes |
|---|---:|---:|---:|
| T1 | **3** | **2** | **0** |
| T2 | 0 | 0 | **5** |
| T3 | 0 | 0 | **5** |

At T2 and T3, out of 5 FINAL decisions there are **1 PASS** and **4 FAIL** under policy. That `PASS/FINAL = 1/5 = 20%` ratio applies only to this **simulated sample**, not an actual system's on-time rate.

### 13.4. Distinguishing Duplicate Delivery From Duplicate Payment

When `PAY-105` appears twice:

- **Duplicate delivery:** same `event_id`, same payload → only one logical payment enters state.
- **Two distinct payments:** two different `event_id`s sharing an `order_id` → either erroneous double payment or **valid partial payments**, governed by the business contract.
- **Conflicting event ID:** same `event_id` with differing payloads → cannot silently deduplicate.

**Transport event-ID deduplication does not replace business uniqueness.** A payment retry might be emitted under a new broker `event_id` while sharing the same `payment_transaction_id`; true business dedup keys on the domain transaction identity rather than broker message IDs alone.

## 14. PostgreSQL: Persisting FINAL Decisions With Outbox Events

In practice, recording `quality_decision` and signaling downstream require **single-DB atomicity** and **consumer idempotency**. This example inserts **decision v1** per order at checkpoint T2 alongside **outbox records** inside one PostgreSQL transaction.

~~~sql
CREATE TEMP TABLE dq_demo_final_decisions (
    order_id TEXT NOT NULL,
    decision_version INTEGER NOT NULL
        CHECK (decision_version>=1),
    quality_status TEXT NOT NULL
        CHECK (quality_status IN (
            'PASS','FAIL_PAYMENT_SLA',
            'FAIL_AMOUNT_MISMATCH',
            'FAIL_MISSING_PAYMENT',
            'FAIL_MULTIPLE_PAYMENTS','FAIL_EVENT_ORDER'
        )),
    finalized_at_watermark TIMESTAMPTZ NOT NULL,
    policy_version TEXT NOT NULL,
    reference_checkpoint TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp(),
    PRIMARY KEY (order_id,decision_version)
);

CREATE TEMP TABLE dq_demo_decision_outbox (
    event_key TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    decision_version INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp(),
    delivered_at TIMESTAMPTZ,
    FOREIGN KEY (order_id,decision_version)
        REFERENCES dq_demo_final_decisions
            (order_id,decision_version)
);

BEGIN;

INSERT INTO dq_demo_final_decisions (
    order_id,decision_version,quality_status,
    finalized_at_watermark,policy_version,
    reference_checkpoint
)
SELECT
    order_id,1,quality_status,
    watermark_at,'ORDER_PAYMENT_DQ_V1','T2'
FROM dq_demo_stream_status_by_checkpoint
WHERE checkpoint_name='T2'
  AND (
      quality_status='PASS'
      OR quality_status LIKE 'FAIL_%'
  );

-- Same transaction as the FINAL decisions above.
INSERT INTO dq_demo_decision_outbox (
    event_key,order_id,decision_version,
    event_type,payload
)
SELECT
    'QUALITY_DECISION|' || order_id || '|v1',
    order_id,decision_version,
    'QUALITY_DECISION_FINALIZED',
    jsonb_build_object(
        'order_id',order_id,
        'decision_version',decision_version,
        'quality_status',quality_status,
        'policy_version',policy_version,
        'finalized_at_watermark',
            finalized_at_watermark
    )
FROM dq_demo_final_decisions
WHERE reference_checkpoint='T2';

COMMIT;
~~~

Results:

- **5 final-decision records** with `decision_version=1`.
- **5 outbox records** with `delivered_at=NULL` until the relay/consumer confirms delivery.
- Zero mutations to raw arrivals.
- Clients reading the decision store see state immediately after COMMIT; external event delivery may follow asynchronously.

**Explicit limitation:** this single-session example runs once; re-running the raw `INSERT` hits a PK **duplicate error**. Production requires stable `request_id`s, payload hashes, conflict detection, compare-and-swap on `decision_version`, and idempotent retries returning committed results; **never** blindly run `ON CONFLICT DO NOTHING` and claim success if payloads diverged.

When status evaluation runs in another store, a PostgreSQL transaction protects only **PostgreSQL decisions/outbox**—it does not atomically commit alongside the stream engine's checkpoints. Pair with **transactional sink/checkpoint integration, idempotent upserts, or externalized exactly-once patterns** suited to your engine.

### 14.1. Reconciliation Check

~~~sql
SELECT
    (SELECT COUNT(*)
     FROM dq_demo_final_decisions)
        AS final_decision_rows,

    (SELECT COUNT(*)
     FROM dq_demo_decision_outbox)
        AS outbox_rows,

    (SELECT COUNT(*)
     FROM dq_demo_final_decisions
     WHERE quality_status='PASS')
        AS pass_rows,

    (SELECT COUNT(*)
     FROM dq_demo_final_decisions
     WHERE quality_status LIKE 'FAIL_%')
        AS fail_rows;
~~~

Result: **5 decisions, 5 outbox events, 1 PASS, 4 FAIL**.

Never conflate `outbox_rows=5` with `consumer_processed_rows=5`. Delivery succeeds only upon **delivery evidence** or consumer acknowledgment per contract.

## 15. PostgreSQL: Recording Late Events Without Overwriting FINAL

A late event can still represent **valid new evidence**, not invalid business data. Preserve it with receipt timestamp and arrival watermark so reviewers distinguish **business timeliness** from **data arrival timeliness**.

~~~sql
CREATE TEMP TABLE dq_demo_late_evidence (
    event_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL,
    watermark_at_ingest TIMESTAMPTZ NOT NULL,
    amount_vnd BIGINT NOT NULL,
    prior_decision_status TEXT,
    reason_code TEXT NOT NULL,
    review_status TEXT NOT NULL
        CHECK (review_status IN (
            'PENDING_REVIEW','CONFIRMED',
            'REJECTED','SUPERSEDED'
        ))
);

INSERT INTO dq_demo_late_evidence (
    event_id,order_id,event_at,ingested_at,
    watermark_at_ingest,amount_vnd,
    prior_decision_status,reason_code,review_status
)
SELECT
    e.event_id,e.order_id,e.event_at,e.ingested_at,
    e.watermark_at_ingest,e.amount_vnd,
    d.quality_status,
    'EVENT_TIME_BEFORE_WATERMARK',
    'PENDING_REVIEW'
FROM dq_demo_stream_arrivals AS e
LEFT JOIN dq_demo_final_decisions AS d
  ON d.order_id=e.order_id
 AND d.decision_version=1
WHERE e.event_kind='PAYMENT'
  AND e.event_at < e.watermark_at_ingest;
~~~

Output:

| `event_id` | `order_id` | `prior_decision_status` | `review_status` |
|---|---|---|---|
| **PAY-104** | **O104** | **FAIL_MISSING_PAYMENT** | **PENDING_REVIEW** |

After verifying with the source, a reviewer can emit **decision v2** with reason `LATE_EVIDENCE_CONFIRMED`, referencing decision v1 and `PAY-104`. If the adjustment flips to `PASS`, emit an **outbox/correction event** and review reports that consumed v1. **Never `UPDATE` `quality_status` on decision v1 directly**: v1 accurately reflects what was observed at T2 under that policy.

### 15.1. Why Not Extend the Window Indefinitely?

Reopening old state automatically whenever a too-late payment arrives forces the system to:

- Hold keyed state indefinitely.
- Lose predictability over when reports stabilize.
- Mutate historical metrics silently, breaking reproducibility.
- Risk admitting invalid or duplicate records from multi-day replays.
- Incur unbounded correction and audit overhead.

A sustainable path pairs **operational finality via an explicit watermark contract** with **late-evidence review and versioned corrections** for material exceptions.

## 16. Designing Event-Time Timer Cleanup and Safe Retention

For each order:

\[
\mathrm{cleanupTarget}
=\mathrm{orderAt}+10m+5m+2m
=\mathrm{orderAt}+17m.
\]

| Order | Finalize when W >= | Cleanup target when W >= |
|---|---|---|
| O101 | **10:15** | **10:17** |
| O102 | **10:16** | **10:18** |
| O103 | **10:18** | **10:20** |
| O104 | **10:17** | **10:19** |
| O105 | **10:19** | **10:21** |

At T2, watermark **10:20** has **finalized all five orders**. Under the timer formula, **join-state payloads for O101/O102/O103/O104** are eligible for cleanup (once outputs/decisions are durably checkpointed). **O105** remains retained until `cleanupTarget=10:21` even though already FINAL.

This computes the **event-time cleanup target**, **not built-in engine TTL configuration**. Several engines require registering explicit **event-time timers to clear state**, whereas built-in TTLs run on processing time or clean up lazily. Always test behavior on your actual engine and version.

### 16.1. When Should Keyed State Not Be Purged Yet?

If the business handles **refunds/chargebacks over 30 days**, wiping all order context after 17 minutes prevents checking lifecycle payment rules. Split state tiers:

- **Short-term join state** for initial payment matching.
- **Longer lifecycle/payment status state** for refunds and chargebacks.
- **Durable ledger** for decisions and audits.
- **Dedup state** sized to each event type's replay horizon.
- **Reference/enrichment cache** bounded by reference data freshness rather than payment deadlines.

Tie each state's retention directly to the **rule horizon needing that data**, rather than copying an arbitrary TTL from another dashboard.

### 16.2. State Retention Must Support Missing-Event Detection

If cleanup is misconfigured such that:

\[
\mathrm{cleanupAt}<\mathrm{finalizeAt},
\]

the finalization timer can fire after ORDER state has already vanished. Without durable storage of order time and expected amount, the system loses track of which order needed `FAIL_MISSING_PAYMENT`. Enforce by design:

\[
\boxed{
\mathrm{cleanupAt}
\ \ge\
\mathrm{finalizeAt}
+\mathrm{requiredFlush/CheckpointMargin}
}
\]

**and** never rely on best-effort engine TTLs to trigger business outcomes. Size the buffer from observed latency, checkpoint semantics, workload, and incident impact—2 minutes is not a universal constant.

## 17. Managing Crash Recovery, Checkpoints, and Replays

A stateful stream operator must answer:

- If a process crashes after receiving PAYMENT yet before emitting its result, is state restored cleanly?
- If a checkpoint completes yet the sink failed to commit, does replay duplicate the decision?
- If timers were registered before a restart, are all timers restored?
- If an input partition replays from an older offset, is `event_id` still present in dedup state/ledger?
- If policy versions or schemas change while orders are `PENDING`, how is live state migrated or flagged `UNKNOWN`?

### 17.1. Checkpoints Do Not Replace Audits

**Checkpoints** hold state backends, offsets, and timers depending on the engine, serving **restarts and pipeline consistency**. Checkpoints have bounded retention and are discarded across deployments.

**Audit ledgers** store raw events, state transitions, evidence, source offsets, versioned decisions, and corrections, serving **explanation, forensics, and reproducibility**. You cannot answer a six-month-old audit by hoping a six-month-old checkpoint still exists.

### 17.2. Comparing Guarantee Levels

| Level | Meaning | Remaining Risk |
|---|---|---|
| **At-most-once** | Can skip processing on crash | Lost events / missing decisions |
| **At-least-once** | Events may be reprocessed | Requires dedup / idempotent effects |
| **Exactly-once state processing** | Engine keeps state/checkpoints consistent within its scope | External sinks may still observe duplicates |
| **Effectively-once business outcome** | Replays yield a single business effect via idempotency/versioning | Requires contracts, keys, and downstream tests |

Never claim **"end-to-end exactly-once"** solely because a stream engine takes checkpoints. When sinking to PostgreSQL, HTTP endpoints, or payment APIs, verify **transactional connectors, uniqueness, outbox/inbox, retries, and commit coordination**.

### 17.3. Same-Event Retries Arriving Past TTL

Suppose the broker redelivers `PAY-101` two days later while dedup TTL was 24 hours:

- In-stream state may no longer hold `event_id=PAY-101`.
- Yet **O101's decision v1 already persists** in the durable ledger.
- The pipeline must **not recreate payment/decision v1**; catch it via durable keys or route the replay to review.
- Intentional backfills must carry `replay_run_id`, `policy_version`, and isolated sinks/versions rather than mixing into live input.

TTL state and durable idempotency must reinforce each other rather than picking a "just long enough" TTL for normal traffic.

## 18. State Store Partitioning, Memory, and Key Skew

State size typically scales roughly with:

\[
\mathrm{stateKeys}
\approx
\mathrm{arrivalRate}\times
\mathrm{meanRetentionDuration}
\]

(a steady-state rough estimate assuming one keyed state per record; **not an exact formula** across multiple event types, composite keys, or RocksDB tombstones).

For **1,000 orders/minute** and **17-minute** average join-state lifetime, concurrent order states hover around **17,000**, excluding payment buffers, dedup IDs, timers, indexes, and backend overhead. Extending retention from 17 to 60 minutes grows concurrent order states roughly to **60,000** under the same assumptions.

Monitor:

- **Key cardinality** by source/partition and tenant.
- **Hot keys**: a single ID receiving floods of events or join fan-outs.
- **State bytes, heap/off-heap, RocksDB disk**, per engine.
- **Checkpoint duration/size**, restore latency, and state deserialization errors.
- **Expiry vs. eviction**: were keys cleaned per policy or evicted under resource pressure?
- **Watermark skew and idle sources**: lagging partitions accumulating timers.
- **Cleanup effectiveness**: finalized keys still lingering in state.
- **Reference cache TTL**: expired reference data still used in scoring.

**Never use uncontrolled memory eviction** as a tuning shortcut: dropping keys before decisions commit loses or corrupts check results.

## 19. Controlling Delayed Sources, Orphan Payments, and Untrusted Timestamps

Simple examples assume ORDER arrives before PAYMENT, which production must never rely upon.

### 19.1. Payment Arriving Before ORDER

If payment `P301` precedes `ORDER O301`, retain a **payment buffer** keyed by `order_id` or `payment_reference` with its own TTL/timer, source offset, and reason. If ORDER never arrives within the window, **never attach the payment to the nearest order**; route `ORPHAN_PAYMENT/UNKNOWN` for policy review.

### 19.2. ORDER or PAYMENT With Future Event Times

Producer clock skew can push timestamps far into the future. Never let an erroneous timestamp advance watermarks or timers pipeline-wide. Enforce policies to:

- Check clock skew and timezones.
- Bound timestamps against the source contract.
- Record `EVENT_TIME_INVALID` or `UNKNOWN` instead of altering timestamps without evidence.
- Exclude anomalous timestamps from global watermark advancement.
- Store both raw and normalized timestamps with rule version.

### 19.3. Source Outages or Stalled Watermarks

If the PAYMENT source stops emitting for 3 hours, order states should not "finalize FAIL" just because wall clocks crossed deadlines when contracts require watermarks. Instead:

1. Raise an **operational alert** for idle/stalled source partitions.
2. Retain or snapshot pending state per RPO.
3. Report **`UNKNOWN`/`DEGRADED`** for under-evaluated records.
4. Apply fail-closed publication/serving rules per SLA.
5. On source recovery, reconcile offsets, event-time progress, late events, and state recovery.
6. If backlogs exceed capacity, execute versioned backfills instead of dropping evidence.

**Processing delay** is an operational incident; **business delay** is a business SLA breach. Track them separately instead of blending them into a meaningless composite rate.

## 20. Java 17: State Machine With Watermarks, Duplicates, and Late Events

This standalone program compiles and runs under **JDK 17** with no external libraries. It models an **`order_id`-keyed operator** maintaining three separate stores:

- `joinStates`: ORDER/PAYMENT state eligible for cleanup after deadline + lateness + buffer.
- `finalDecisions`: finalized decisions **preserved after join-state expiry** (in RAM here for clarity).
- `lateEvents`: arrivals past the watermark routed for review, **never mutating FINAL decisions**.

Additionally, `seenPayloadByEventId` deduplicates by event ID and catches **conflicting payloads under the same ID**. Advancing the watermark finalizes eligible orders first and cleans join state only after decisions emit.

**Demo simplifications:** ORDER arrives before PAYMENT for a given order; each order expects **one exact full payment** without partial payments or refunds; input event times are trusted; watermarks advance explicitly. Production adds **orphan payment buffers, business transaction-ID dedup, durable storage, checkpoints, and schema/version migrations**.

~~~java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class StreamQualityStateDemo {
    enum Kind { ORDER, PAYMENT }

    enum Status {
        PENDING,
        PASS_PROVISIONAL,
        FAIL_AMOUNT_PROVISIONAL,
        FAIL_PAYMENT_SLA_PROVISIONAL,
        FAIL_EVENT_ORDER_PROVISIONAL,
        FAIL_MULTIPLE_PROVISIONAL,
        PASS,
        FAIL_AMOUNT_MISMATCH,
        FAIL_PAYMENT_SLA,
        FAIL_EVENT_ORDER,
        FAIL_MULTIPLE_PAYMENTS,
        FAIL_MISSING_PAYMENT
    }

    record Payload(
        Kind kind, String orderId,
        Instant eventAt, long amountVnd
    ) {}

    record Arrival(
        String eventId,
        Payload payload,
        Instant ingestedAt,
        Instant watermarkAtIngest
    ) {}

    record Decision(
        String orderId,
        int version,
        Status status,
        Instant finalizedAtWatermark
    ) {}

    static final class OrderState {
        final String orderId;
        final Instant orderAt;
        final long expectedAmount;

        Instant paidAt;
        Long paidAmount;
        int extraPayments;
        boolean finalized;

        OrderState(
            String orderId,
            Instant orderAt,
            long expectedAmount
        ) {
            this.orderId = orderId;
            this.orderAt = orderAt;
            this.expectedAmount = expectedAmount;
        }

        Instant deadline() {
            return orderAt.plus(10, ChronoUnit.MINUTES);
        }

        Instant finalizationAt() {
            return orderAt.plus(15, ChronoUnit.MINUTES);
        }

        Instant cleanupAt() {
            return orderAt.plus(17, ChronoUnit.MINUTES);
        }
    }

    static final class Engine {
        private Instant watermark = Instant.MIN;

        private final Map<String, OrderState> joinStates =
            new LinkedHashMap<>();

        private final Map<String, Payload> seenPayloadByEventId =
            new HashMap<>();

        private final Map<String, Decision> finalDecisions =
            new LinkedHashMap<>();

        private final List<Arrival> lateEvents =
            new ArrayList<>();

        private final List<Arrival> orphanEvents =
            new ArrayList<>();

        private final List<String> outboxKeys =
            new ArrayList<>();

        private int rawArrivals;
        private int dedupHits;

        void ingest(Arrival a) {
            rawArrivals++;

            // Advance watermark before inspecting this event,
            // matching wmAtIngest captured in the fixture.
            advanceWatermark(a.watermarkAtIngest());

            Payload old = seenPayloadByEventId.putIfAbsent(
                a.eventId(), a.payload());

            if (old != null) {
                if (!old.equals(a.payload())) {
                    throw new IllegalStateException(
                        "EVENT_ID_COLLISION: " + a.eventId());
                }
                dedupHits++;
                return; // Redelivery, no second business effect.
            }

            if (a.payload().eventAt().isBefore(watermark)) {
                lateEvents.add(a);
                return; // Never mutate FINAL here.
            }

            if (a.payload().kind() == Kind.ORDER) {
                OrderState inserted = new OrderState(
                    a.payload().orderId(),
                    a.payload().eventAt(),
                    a.payload().amountVnd());

                if (joinStates.putIfAbsent(
                    inserted.orderId, inserted) != null
                    || finalDecisions.containsKey(
                        inserted.orderId)) {
                    throw new IllegalStateException(
                        "DUPLICATE_ORDER_BUSINESS_KEY");
                }
                return;
            }

            OrderState state = joinStates.get(
                a.payload().orderId());

            if (state == null || state.finalized
                    || finalDecisions.containsKey(
                        a.payload().orderId())) {
                // Demo does not handle payment-before-order.
                // Production needs orphan buffer + review.
                orphanEvents.add(a);
                return;
            }

            if (state.paidAt != null) {
                // Two distinct payment IDs; sample domain
                // requires exactly one full payment.
                state.extraPayments++;
                return;
            }

            state.paidAt = a.payload().eventAt();
            state.paidAmount = a.payload().amountVnd();
        }

        void advanceWatermark(Instant next) {
            if (next.isBefore(watermark)) {
                throw new IllegalStateException(
                    "WATERMARK_REGRESSION");
            }

            watermark = next;

            // Finalize first, then clean up.
            for (OrderState s : joinStates.values()) {
                if (!s.finalized
                        && !watermark.isBefore(
                            s.finalizationAt())) {
                    s.finalized = true;
                    Status finalStatus = classify(s, true);

                    if (finalDecisions.putIfAbsent(
                        s.orderId,
                        new Decision(
                            s.orderId, 1, finalStatus,
                            watermark)) != null) {
                        throw new IllegalStateException(
                            "DUPLICATE_FINAL_DECISION");
                    }

                    // Illustrative key; production persists
                    // decision + outbox in a DB transaction.
                    outboxKeys.add(
                        "QUALITY_DECISION|" + s.orderId + "|v1");
                }
            }

            Iterator<Map.Entry<String, OrderState>> it =
                joinStates.entrySet().iterator();

            while (it.hasNext()) {
                OrderState s = it.next().getValue();
                if (s.finalized
                        && !watermark.isBefore(
                            s.cleanupAt())) {
                    it.remove(); // Clean only join-state payload.
                }
            }
        }

        private static Status classify(
            OrderState s, boolean isFinal
        ) {
            if (s.paidAt == null) {
                return isFinal
                    ? Status.FAIL_MISSING_PAYMENT
                    : Status.PENDING;
            }

            if (s.extraPayments > 0) {
                return isFinal
                    ? Status.FAIL_MULTIPLE_PAYMENTS
                    : Status.FAIL_MULTIPLE_PROVISIONAL;
            }

            if (s.paidAmount != s.expectedAmount) {
                return isFinal
                    ? Status.FAIL_AMOUNT_MISMATCH
                    : Status.FAIL_AMOUNT_PROVISIONAL;
            }

            if (s.paidAt.isBefore(s.orderAt)) {
                return isFinal
                    ? Status.FAIL_EVENT_ORDER
                    : Status.FAIL_EVENT_ORDER_PROVISIONAL;
            }

            if (s.paidAt.isAfter(s.deadline())) {
                return isFinal
                    ? Status.FAIL_PAYMENT_SLA
                    : Status.FAIL_PAYMENT_SLA_PROVISIONAL;
            }

            return isFinal
                ? Status.PASS
                : Status.PASS_PROVISIONAL;
        }

        Status statusOf(String orderId) {
            Decision finalDecision = finalDecisions.get(orderId);
            if (finalDecision != null) {
                return finalDecision.status();
            }

            OrderState pending = joinStates.get(orderId);
            if (pending == null) {
                throw new IllegalArgumentException(
                    "Order state unknown: " + orderId);
            }
            return classify(pending, false);
        }

        void show(String checkpointName) {
            System.out.println(checkpointName);
            for (String id : List.of(
                    "O101","O102","O103","O104","O105")) {
                System.out.println(
                    "  " + id + "=" + statusOf(id));
            }
            System.out.printf(
                "  final=%d join_state_keys=%d "
                    + "dedup_hits=%d late=%d outbox=%d%n",
                finalDecisions.size(),
                joinStates.size(),
                dedupHits,
                lateEvents.size(),
                outboxKeys.size());
        }

        void summary() {
            long pass = finalDecisions.values().stream()
                .filter(d -> d.status() == Status.PASS)
                .count();
            long fail = finalDecisions.size() - pass;

            System.out.printf(
                "arrivals=%d unique_event_ids=%d "
                    + "duplicates=%d late_events=%d "
                    + "final=%d pass=%d fail=%d "
                    + "orphan_events=%d%n",
                rawArrivals,
                seenPayloadByEventId.size(),
                dedupHits,
                lateEvents.size(),
                finalDecisions.size(),
                pass,fail,orphanEvents.size());
        }
    }

    static Instant at(String time) {
        // Fix date 2026-12-10 and UTC+07 offset so
        // outputs do not depend on host timezone.
        return LocalDateTime.parse(
                "2026-12-10T" + time)
            .atOffset(ZoneOffset.ofHours(7))
            .toInstant();
    }

    static Arrival event(
        String id, Kind kind, String orderId,
        String eventTime, String ingestTime,
        String watermarkAtIngest, long amountVnd
    ) {
        return new Arrival(
            id,
            new Payload(
                kind,orderId,at(eventTime),amountVnd),
            at(ingestTime),
            at(watermarkAtIngest)
        );
    }

    public static void main(String[] args) {
        Engine engine = new Engine();

        // ORDER events first; arrival watermark must
        // stay non-decreasing across ingest order.
        engine.ingest(event(
            "ORD-101",Kind.ORDER,"O101",
            "10:00:00","10:00:30","09:55:00",120000));
        engine.ingest(event(
            "ORD-102",Kind.ORDER,"O102",
            "10:01:00","10:01:15","09:55:00",200000));
        engine.ingest(event(
            "ORD-104",Kind.ORDER,"O104",
            "10:02:00","10:02:20","09:55:00",90000));
        engine.ingest(event(
            "ORD-103",Kind.ORDER,"O103",
            "10:03:00","10:03:30","10:00:00",180000));
        engine.ingest(event(
            "ORD-105",Kind.ORDER,"O105",
            "10:04:00","10:04:30","10:00:00",150000));

        engine.ingest(event(
            "PAY-101",Kind.PAYMENT,"O101",
            "10:04:00","10:04:40","10:00:00",120000));
        engine.ingest(event(
            "PAY-105",Kind.PAYMENT,"O105",
            "10:07:00","10:07:50","10:04:00",140000));

        // Same event ID and business payload: dedup.
        engine.ingest(event(
            "PAY-105",Kind.PAYMENT,"O105",
            "10:07:00","10:08:00","10:04:00",140000));

        engine.advanceWatermark(at("10:12:00"));
        engine.show("T1 watermark=10:12");

        // PAYMENT is 14m late for business SLA, yet
        // watermark at ingest is 10:12: admitted.
        engine.ingest(event(
            "PAY-102",Kind.PAYMENT,"O102",
            "10:15:00","10:16:10","10:12:00",200000));

        engine.advanceWatermark(at("10:20:00"));
        engine.show("T2 watermark=10:20");

        // PAYMENT meets business SLA yet arrives too late
        // against ingest watermark: route late.
        engine.ingest(event(
            "PAY-104",Kind.PAYMENT,"O104",
            "10:09:00","10:21:00","10:20:00",90000));

        engine.show("T3 after late PAY-104");
        engine.summary();
    }
}
~~~

Expected output (abbreviated):

~~~text
T1 watermark=10:12
  O101=PASS_PROVISIONAL
  O102=PENDING
  O103=PENDING
  O104=PENDING
  O105=FAIL_AMOUNT_PROVISIONAL
  final=0 join_state_keys=5 dedup_hits=1 late=0 outbox=0

T2 watermark=10:20
  O101=PASS
  O102=FAIL_PAYMENT_SLA
  O103=FAIL_MISSING_PAYMENT
  O104=FAIL_MISSING_PAYMENT
  O105=FAIL_AMOUNT_MISMATCH
  final=5 join_state_keys=1 dedup_hits=1 late=0 outbox=5

T3 after late PAY-104
  O101=PASS
  O102=FAIL_PAYMENT_SLA
  O103=FAIL_MISSING_PAYMENT
  O104=FAIL_MISSING_PAYMENT
  O105=FAIL_AMOUNT_MISMATCH
  final=5 join_state_keys=1 dedup_hits=1 late=1 outbox=5

arrivals=10 unique_event_ids=9 duplicates=1 late_events=1 final=5 pass=1 fail=4 orphan_events=0
~~~

### 20.1. Why Only One `join_state_keys` Remains at T2?

At watermark = 10:20:

- O101 cleanup target 10:17 → eligible for cleanup.
- O102 cleanup target 10:18 → eligible for cleanup.
- O103 cleanup target 10:20 → eligible for cleanup.
- O104 cleanup target 10:19 → eligible for cleanup.
- O105 cleanup target 10:21 → **not yet** due for cleanup.

All **5 final decisions persist** in `finalDecisions`. Thus readers can query O104's `FAIL_MISSING` decision even after its ORDER/PAYMENT payloads left `joinStates`. `PAY-104` routes late **without reopening O104**.

### 20.2. Safety Limitations to Remember

- `Engine` is a **single-thread, single-process** simulation; `Map` and `List` lack **durability**, checkpoints, and restore.
- `advanceWatermark` is driven manually from fixture inputs rather than simulating distributed per-partition watermark synchronization.
- `outboxKeys.add` lacks a DB transaction; production must persist **decisions and outbox atomically**.
- `seenPayloadByEventId` never expires entries to keep the example simple; production requires TTLs, namespaces, and durable idempotency backstops.
- `orphanEvents` merely collects orphans for review rather than implementing buffered payment-before-order joins.
- Two distinct payment IDs trigger **multiple payments** under a single-full-payment policy; do not apply unchanged to valid partial-payment domains.
- `statusOf` reads FINAL from its own map rather than depending on join state; production requires a durable versioned decision store.
- Operator restarts wipe in-memory demo state; real deployments require framework checkpoints and transactional sinks.

Compile and run with `javac StreamQualityStateDemo.java` and `java StreamQualityStateDemo` on JDK 17. The preceding SQL queries and Java program **illustrate the same contract independently**; Java does not require connecting to PostgreSQL.

## 21. Choosing TTL From Business Requirements, Not Defaults

A systematic decision workflow:

1. **Declare grain and state types**: keyed by order/payment ID, source, tenant, event type.
2. **List stateful rules**: joins, dedup, aggregations, reference checks, sequencing, SLAs.
3. **Define event-time deadlines** and **allowed lateness** from source delay distributions and reliability.
4. **Construct the state table**: `PENDING`/`PROVISIONAL`/`FINAL`/`UNKNOWN` with explicit finalization triggers.
5. **Define event-time cleanup targets** with safe buffers past finalization, checkpoints, and sink commits.
6. **Choose engine TTLs** matching backend semantics, instrumented with alerts, never conflating expiry with FAIL.
7. **Define replay/redelivery horizons** for dedup backed by durable idempotency.
8. **Separate decision/audit retention** based on risk, legal/privacy rules, and restatement needs.
9. **Define late side outputs** and review/correction SLAs; never discard evidence.
10. **Run fault tests**: restarts, watermark stalls, post-TTL duplicates, event-time skew, out-of-order arrivals, sink timeouts.
11. **Monitor post-deploy**: state bytes, key counts, timer backlog, lateness distributions, and false-final rates.
12. **Version policies** whenever changing lateness, TTL, rules, dedup keys, or checkpoint intervals.

### 21.1. Illustrative Policy Contract Table

| Policy Field | Lesson Value | Why |
|---|---|---|
| `business_deadline` | 10 min after ORDER | Assumed business SLA |
| `allowed_lateness` | 5 minutes | Tolerate out-of-order arrivals |
| `finalize_trigger` | Watermark ≥ order + 15 min | Event-time finalization |
| `cleanup_buffer` | 2 min event time | Illustrative flush/checkpoint safety margin |
| `dedup_retention` | 24h processing time | Valid only if replay horizon and sink defenses match |
| `final_decision_index_retention` | 7 days | Fast lookup for post-final arrivals |
| `audit_retention` | 90 days or per contract | Independent of keyed-state TTL |
| `watermark_stall_alert` | E.g., 10 min without progress | Operational signal, not business FAIL |
| `too_late_action` | `PENDING_REVIEW` + correction version | Never silently overwrite FINAL |
| `publication_policy` | Auto-publish only FINAL PASS | Demo hard gate; varies by organization |
| `state_policy_version` | `ORDER_PAYMENT_DQ_V1` | Reproducibility of historical decisions |

These figures are not universal presets. Real-time fraud alerts may need sub-second windows; multi-day financial settlement may require **longer windows or out-of-stream batch reconciliation**.

## 22. Changing TTL or Lateness While State Is Live

This scenario frequently breeds inconsistency.

Suppose policy V1 sets allowed lateness to **5 minutes**, and V2 raises it to **15 minutes**. An ORDER already finalized at 10:17 under V1 does not magically revert to "unfinalized" simply because V2 deployed at 10:18.

Decide explicitly:

- Are **existing live states pinned to V1** until lifecycle end while new states follow V2?
- Should V1-finalized orders be **re-evaluated/backfilled** for comparison?
- Are V1-registered timers migrated cleanly, and can they reschedule accurately?
- Are **state schema migrations / savepoint compatibility** guaranteed?
- Does V2 take effect by **processing-time deploy**, **business time**, or **source/tenant cohort**?
- If already published, do V2 amendments emit **new decision versions and restatements**?

**Never slash TTL from 30 minutes to 3 minutes in production** without auditing which unfinalized states could vanish. Run **canary/shadow comparisons** measuring pending, final, late, and retraction rates with a rollback plan.

### 22.1. Recommended Versioning Policy

~~~text
rule_version=PAYMENT_SLA_V1
state_policy_version=STATE_TTL_V1
watermark_policy_version=WATERMARK_V1
dedup_policy_version=DEDUP_ID_V1
source_event_schema_version=EVENT_V1
decision_version=1
...
new deployment:
  input state migration checked
  new order states use V2
  old states follow pinned V1 or are migrated with audit
  prior FINAL remains reproducible
~~~

A single composite `policy_version` column is acceptable if it **resolves to an explicit manifest containing all components above**, rather than being an opaque label untraceable to settings.

## 23. KPIs for Monitoring State and Retention Quality

| KPI | How Measured | Meaning / Risk |
|---|---|---|
| **PENDING key count** | Orders lacking a FINAL decision | Must remain bounded |
| **PENDING age P95/P99** | Processing/event-time age distribution | Detects delayed sources or stalls |
| **Watermark lag** | Delta vs. clock / source event-time reference | Risk of delayed finalization |
| **Watermark stall duration** | Time watermark fails to advance | Idle sources / stuck partitions |
| **Timer backlog** | Logically due timers not yet fired | Resource saturation / engine behavior |
| **Join state key/byte count** | Active keys and state backend footprint | Capacity planning |
| **State expiry count** | Keys purged per policy | Verifies timely cleanup |
| **Pre-final eviction incidents** | State lost prior to durable FINAL | Severe incident |
| **Duplicate delivery hit rate** | Redeliveries / total arrivals | Broker and retry diagnostics |
| **Event-ID collision rate** | Same ID differing payload / event IDs | Corrupted source identity |
| **Late-event rate** | Too-late events / (accepted + late) in scope | Watermark strategy & arrival health |
| **Late-correction rate** | Restated FINAL decisions / FINAL decisions | Output stability |
| **Finalization latency** | Processing finalization time − business deadline | Output timeliness |
| **UNKNOWN/PROVISIONAL share** | Unconcluded states / states in scope | Avoids masking missing evidence |
| **Dedup beyond-TTL incidents** | Duplicates arriving past expiry / replay scope | Proves need for durable idempotency |
| **Checkpoint duration/size** | Snapshot duration and storage footprint | Recovery readiness |
| **Checkpoint failure rate** | Failed checkpoints / checkpoint attempts | Risk of losing continuity |
| **Restore/replay correctness** | Decision parity before vs. after restart | Effectively-once verification |
| **Outbox pending age** | Age of undelivered outbox events | Async delivery health |
| **Audit linkage coverage** | Decisions carrying event refs/policy/version / decisions | Explainability |

### 23.1. Metrics on the Example Dataset

Across **10 arrivals**, there is **1 duplicate delivery**:

\[
\mathrm{duplicateArrivalRate}
=\frac1{10}=\boxed{10\%}.
\]

Across **4 distinct payment IDs**, **1 is too-late**:

\[
\mathrm{tooLatePaymentShare}
=\frac1{4}=\boxed{25\%}.
\]

This ratio applies strictly across the **4 simulated payment IDs**, **not 25% system-wide**, and does not erase the fact that O104 paid on time in event time.

At T2:

\[
\mathrm{finalizedShare}
=\frac5{5}=\boxed{100\%}.
\]

Yet only **1/5 = 20% reached FINAL PASS** under policy, with **2 `FAIL_MISSING_PAYMENT`** at operational close. After PAY-104 arrives, distinguish **"known to have late evidence"** from **"revalidated passing records."** Never drop failure counts before an approved correction version publishes.

### 23.2. Impact-Based Alerting

| Severity | Illustrative Condition | Action |
|---|---|---|
| **CRITICAL** | `PENDING`/`UNKNOWN` published as `FINAL PASS` | Block/retract serving, investigate |
| **CRITICAL** | State purged prior to FINAL with lost evidence | Restore checkpoint/raw, mark UNKNOWN, backfill |
| **HIGH** | Watermark stall breaches operational SLA | Alert source/operator, inspect input partitions |
| **HIGH** | Late events spike after watermark change | Halt rollout, compare baseline, review |
| **HIGH** | Replay duplicates payments or decisions | Block consumer, fix idempotency, reconcile |
| **WARNING** | `PENDING` P95 and state bytes grow | Analyze capacity, timers, and source lag |
| **WARNING** | Dedup TTL nears or drops below replay horizon | Review config and sink uniqueness |
| **UNKNOWN** | No trusted origin for `event_at` or reference | Withhold confident PASS claims |

Set alert thresholds from actual workloads and impact rather than **copying 10%/25% from this tiny example**.

## 24. Mandatory Test Matrix

| Scenario | Expected Outcome |
|---|---|
| ORDER arrives, no PAYMENT yet, W before close | `PENDING`; no premature `FAIL_MISSING` |
| PAYMENT matches amount and SLA, W before close | `PASS_PROVISIONAL` |
| W reaches close after valid PAYMENT | Emit `PASS FINAL` exactly once |
| PAYMENT event-time misses SLA yet arrives before watermark | `FAIL_PAYMENT_SLA`; do not confuse with arrival lateness |
| PAYMENT meets SLA yet arrives past watermark | Late side output; prior FINAL untouched |
| Duplicate with same event ID/payload | Dedup; one payment/business effect |
| Same event ID, different payload | `CONFLICT`; never silently drop |
| Two distinct payment IDs for one order | Governed by business policy (e.g., single payment → `FAIL_MULTIPLE`) |
| Payment precedes ORDER | Orphan buffer + eventual join or UNKNOWN/review |
| Stalled watermark | Operational alert; never use wall-clock timeout as business FAIL |
| Regressing watermark | Reject/ignore per engine semantics; never rewind timers |
| Cleanup target earlier than finalize | Reject config / invariant check failure |
| State TTL expires before checkpoint/FINAL | Detect state loss, fail closed, investigate |
| Redelivery arrives past dedup TTL | Durable sink uniqueness or review prevents double effect |
| Crash before output commit | Restore/replay neither drops nor doubles decisions |
| Crash after outbox commit before ACK | Retries with same key return prior result |
| Watermark/TTL policy change | Policy version, migration/canary, no silent history rewrite |
| Severe source event-time skew | `INVALID_TIMESTAMP`/`UNKNOWN`, no watermark jump |
| Idle partition stalls stream watermark | Idle detection/alert per engine contract |
| Retraction ripple effects | New decision version + compensating event + downstream retest |

**Failure injection** must validate **state backends, checkpoint offsets, output sinks, and audit ledgers** end-to-end, not just assert counters in an in-memory unit test.

## 25. Practice Exercises

Another streaming payment monitor uses policy:

- `payment_deadline = order_event_at + 10 minutes`.
- `allowed_lateness = 3 minutes`.
- `finalize_at = order_event_at + 13 minutes`.
- `cleanup_target = finalize_at + 2 minutes` (**event-time**, requires watermark for cleanup).
- Each order expects one exact full payment with matching amount and trusted `event_at`.
- Redeliveries sharing `event_id` and payload process once.
- Events with `event_at < watermark_at_ingest` route **too-late** without mutating FINAL.

Business date is **2026-12-10** in a fixed timezone.

### 25.1. Input Data

| Order | ORDER Event Time | Expected Amount | Payment Deadline | Finalize At |
|---|---|---:|---|---|
| **Q1** | 09:00 | 100,000 | 09:10 | **09:13** |
| **Q2** | 09:02 | 200,000 | 09:12 | **09:15** |
| **Q3** | 09:04 | 150,000 | 09:14 | **09:17** |
| **Q4** | 09:05 | 300,000 | 09:15 | **09:18** |

Payment events:

| Event ID | Order | Payment Event Time | Ingested At | Arrival Watermark | Amount |
|---|---|---|---|---|---:|
| **P-Q1** | Q1 | 09:08 | 09:09 | 09:05 | 100,000 |
| **P-Q1** *(redelivery)* | Q1 | 09:08 | 09:10 | 09:05 | 100,000 |
| **P-Q3** | Q3 | **09:16** | 09:17 | **09:11** | 150,000 |
| **P-Q4** | Q4 | **09:09** | **09:20** | **09:19** | 300,000 |

Q2 receives no payment in the sample. Assume all ORDER events arrived before checkpoints with valid event times. Two checkpoints:

- **C1**: processing checkpoint **09:12**, watermark = **09:12**. Only P-Q1 and its redelivery have arrived.
- **C2**: processing checkpoint **09:18**, watermark = **09:18**. P-Q3 has arrived, P-Q4 has **not**.

After C2, P-Q4 arrives at 09:20 with arrival watermark = 09:19.

### 25.2. Questions

1. Compute `payment_deadline`, `finalize_at`, and `cleanup_target` for Q1–Q4.
2. At C1, what is each order's quality status? Can Q2 finalize FAIL simply because 09:12 arrived?
3. At C2, what are the FINAL statuses for Q1–Q4?
4. What is P-Q3's business-payment latency, and by how many minutes did it breach SLA?
5. Why was P-Q3 **admitted by join logic** even though its 09:16 event time is below **C2 watermark 09:18**?
6. Compute P-Q4's business-payment latency and ingestion latency. Why is it still too late for main state?
7. After P-Q4 arrives, may you immediately run `UPDATE Q4 SET status='PASS'` on FINAL decision v1?
8. After P-Q4 arrives, how many **raw arrival messages**, **distinct event IDs**, and **duplicate deliveries** exist?
9. How many payment IDs entered main join logic prior to close, and how many entered late side output?
10. At C2, under event-time cleanup targets, which orders' keyed join state may be cleared? Should the audit ledger also be cleared?
11. If the watermark stalls at 09:11 until 10:00 due to source disconnect, how should quality and publishing respond?
12. If dedup TTL is **6 hours** while the source can replay messages after **24 hours**, what vulnerability opens?
13. Describe three cases where a duplicate event ID **should not** be silently ignored.
14. Distinguish **business SLA failure**, **late arrival**, and **processing-time stall**.
15. If a payment has `event_at=09:10`, `ingested_at=09:11`, and arrival watermark **09:10**, is it rejected under `event_at < watermark`?
16. Given average throughput **200 orders/minute** and mean join-state residence **18 minutes**, estimate concurrent state count via Little's law approximation.
17. List at least **12 metadata fields** required to explain an old FINAL decision and a subsequent late correction.
18. Draft SQL queries retrieving decisions ordered by `order_id,decision_version` and identifying `event_at < watermark_at_ingest` arrivals.
19. List at least **six fault tests** covering checkpoints, replays, and TTLs with expected outcomes.
20. If allowed lateness changes from 3 minutes to 8 minutes while some Q orders are already FINAL, how should versions and restatements be governed?

### 25.3. Suggested Answers

**Question 1.** Close and cleanup milestones:

| Order | Deadline | Finalize (deadline +3m) | Cleanup (+2m) |
|---|---|---|---|
| Q1 | 09:10 | **09:13** | **09:15** |
| Q2 | 09:12 | **09:15** | **09:17** |
| Q3 | 09:14 | **09:17** | **09:19** |
| Q4 | 09:15 | **09:18** | **09:20** |

**Question 2.** At C1 / W=09:12:

| Order | Status | Reason |
|---|---|---|
| Q1 | **PASS_PROVISIONAL** | P-Q1 arrived, valid amount/SLA; W has not reached 09:13 |
| Q2 | **PENDING** | No payment yet, W has not reached close 09:15 |
| Q3 | **PENDING** | No P-Q3 yet, W has not reached close 09:17 |
| Q4 | **PENDING** | No P-Q4 yet, W has not reached close 09:18 |

Q2 cannot finalize FAIL at 09:12 because policy preserves **3 minutes of allowed lateness**. Wall-clock or business deadlines alone do not override agreed `finalize_at`.

**Question 3.** At C2 / W=09:18:

| Order | FINAL Status | Reason |
|---|---|---|
| Q1 | **PASS** | P-Q1 event time 09:08, amount matches |
| Q2 | **FAIL_MISSING_PAYMENT** | No eligible payment, W ≥ 09:15 |
| Q3 | **FAIL_PAYMENT_SLA** | P-Q3 event time 09:16, past 09:14 deadline |
| Q4 | **FAIL_MISSING_PAYMENT** | P-Q4 had not arrived by C2, W ≥ 09:18 |

Total **4 FINAL** decisions: 1 PASS and 3 FAIL based on evidence eligible inside the window.

**Question 4.** P-Q3 event time 09:16, ORDER Q3 at 09:04:

\[
\mathrm{businessLatency}=12\text{ minutes},
\quad\mathrm{overSLA}=12-10=\boxed{2\text{ minutes}}.
\]

This is a **business timeliness FAIL**, despite arriving at 09:17 prior to checkpoint close C2.

**Question 5.** P-Q3 arrived when **arrival watermark = 09:11**, below `event_at=09:16`. Later advancement to 09:18 **does not retroactively evict a payment already admitted to state**. Evaluate against `watermark_at_ingest`, never a newer checkpoint watermark.

**Question 6.** Q4 event time 09:05 and payment event time 09:09:

\[
\mathrm{businessLatency}=\boxed{4\text{ minutes}}.
\]

P-Q4 ingested at 09:20, event time 09:09:

\[
\mathrm{ingestionLatency}=\boxed{11\text{ minutes}}.
\]

It arrived at watermark **09:19**, where `09:09 < 09:19`. Thus it routes to **late side output** rather than main state; Q4 already finalized as `FAIL_MISSING` at C2.

**Question 7.** **No.** Keep decision v1 `FAIL_MISSING_PAYMENT` as of watermark C2, and place P-Q4 in `PENDING_REVIEW`. Once verified by the source, emit **decision v2** with reasons, evidence, policy/as-of metadata, and downstream compensation/restatement. Never overwrite the fact that at C2 the operator lacked the payment.

**Question 8.** **4 ORDER arrivals** + **4 PAYMENT arrivals** (including one P-Q1 redelivery) = **8 raw arrivals**. Distinct event IDs: 4 order IDs + 3 payment IDs = **7**. Duplicate deliveries = **1**.

**Question 9.** Main logic admitted payment IDs **P-Q1** and **P-Q3** = **2**. P-Q4 went to late side output = **1**. The duplicate delivery of P-Q1 **creates no second logical payment**.

**Question 10.** C2 watermark is 09:18:

- Q1 cleanup at 09:15 → **eligible for cleanup**.
- Q2 cleanup at 09:17 → **eligible for cleanup**.
- Q3 cleanup at 09:19 → **not yet**.
- Q4 cleanup at 09:20 → **not yet**.

Clean only **join-state payloads once conclusions are durably persisted**; never delete durable decisions or audits under the same TTL.

**Question 11.** Stalled at 09:11 means insufficient event-time evidence to finalize orders per policy. Raise a **watermark stall alert / `UNKNOWN` or `DEGRADED` status**, retain/checkpoint pending states properly, inspect idle partitions and source SLAs, and fail closed on publication if warranted. **Never flip PENDING to business FAIL simply because wall clock hit 10:00**.

**Question 12.** Redeliveries after 12 hours slip past the expired 6-hour dedup index, causing **double payments** or **duplicate decisions/outbox events**. Align TTL to the replay horizon, enforce **durable idempotency** at sinks/decision ledgers with old-replay policies, and test post-TTL behavior.

**Question 13.** Examples:

- Same ID yet **differing payload**: event-ID collision / corruption; must alert.
- Same `order_id` yet **different `payment_transaction_id`**: potentially two real payments; never drop as transport duplicates.
- Old event sent in a **versioned replay/backfill**: isolate scope, output, and idempotency rather than leaking into live pipelines.
- Identical `event_id` across **two tenants/sources**: likely distinct events; namespace the dedup key.

**Question 14.**

- Business SLA FAIL: `payment.event_at - order.event_at > 10 minutes`.
- Late arrival: `event_at < watermark_at_ingest` under the pipeline's control contract.
- Processing-time stall: operator/partition/watermark fails to progress; an operational issue **never proving a payment missed its business SLA**.

**Question 15.** Not rejected under strict `event_at < watermark`: `09:10 = 09:10` is not strictly less. Always match production engine **boundary semantics** and write boundary tests where `event_at == watermark`.

**Question 16.** Estimate:

\[
200\ \text{orders/minute}\times18\ \text{minutes}
=\boxed{3600\text{ keyed states}}.
\]

Approximate only under steady arrival rates and residence times; excludes payment buffers, dedup state, timers, metadata, and overhead.

**Question 17.** Examples: `source_system`, `tenant_id`, `event_id`, `order_id`, `payment_transaction_id`, `source_partition`, `source_offset`, `event_at`, `ingested_at`, `watermark_at_ingest`, `business_deadline`, `allowed_lateness`, `finalize_at`, `finalized_at_watermark`, `state_policy_version`, `rule_version`, `decision_id`, `decision_version`, `quality_status`, `evaluation_evidence_ref`, `late_event_ref`, `review_status`, `correction_reason`, `published_at`, `outbox_event_key`, `supersedes_decision_id`.

**Question 18.** Outline:

~~~sql
SELECT
    d.order_id,d.decision_version,
    d.quality_status,d.finalized_at_watermark
FROM final_decisions AS d
ORDER BY d.order_id,d.decision_version;

SELECT
    event_id,order_id,event_at,
    watermark_at_ingest
FROM stream_arrivals
WHERE event_kind='PAYMENT'
  AND event_at < watermark_at_ingest;
~~~

In production, `final_decisions` must be an append-only/versioned ledger (never overwritten), event IDs namespaced, duplicate deliveries tracked, and late side outputs carry reasons/evidence.

**Question 19.** Examples:

1. Crash before checkpoint/decision commit → restore/replay neither drops nor doubles decisions.
2. Crash after decision/outbox commit before HTTP ACK → retry with same key returns original result.
3. Dedup TTL expires before redelivery → durable sink idempotency prevents duplicate side effects.
4. Watermark stall → alerts and `UNKNOWN`, no false business FAILs.
5. Timer firing after premature state eviction → invariant breach caught, fail closed, recover.
6. Event past watermark → late side output, prior FINAL version untouched.
7. Two payment IDs for one order → follow partial-payment/business policy, never silently sum.
8. Restart across state schema change → versioned restore/migration or blocked deploy.

**Question 20.** Keep V1 decisions intact as **historical record**, declare V2 with 8-minute lateness and an effective timestamp. Pin live states to V1 or perform tested migrations; never reopen finalized decisions automatically. To reassess, emit a **new evaluation/decision version**, log reasons/references, and coordinate approved downstream restatement or risk acceptance. Never silently rewrite old `finalize_at` marks.

## 26. Implementation Checklist

- [ ] Defined **event time, ingestion time, processing time, watermark, and timezone**.
- [ ] Separated **PENDING, PROVISIONAL, FINAL, UNKNOWN, and late review**.
- [ ] Tied statuses to **entity keys, source, tenant, event refs, and policy version**.
- [ ] Locked **business deadline, allowed lateness, finalize trigger, and cleanup target**.
- [ ] Selected watermark strategy aligned to **latency distributions, idle partitions, and skew**.
- [ ] Verified whether engine TTL uses **processing time or event time** rather than guessing.
- [ ] Prevented **state TTL from evicting data prior to event-time finalization**.
- [ ] Separated retention across **join state, dedup index, final decisions, audits, checkpoints, and metrics**.
- [ ] Checked `dedup_retention` against **replay/redelivery horizons** and durable idempotency.
- [ ] Defined handling for **same-payload duplicates, ID collisions, multiple payment IDs, and orphan events**.
- [ ] Protected **ORDER/PAYMENT joins** against out-of-order and late events.
- [ ] Routed events **past the watermark** to evidenced late side outputs rather than silent drops.
- [ ] Preserved FINAL outcomes with **decision versions**, requiring new versions for late corrections.
- [ ] Separated **quality outcomes** from **processing statuses** and **publication/delivery states**.
- [ ] Verified **checkpoints/recovery** for keyed state, timers, offsets, and sink idempotency.
- [ ] Implemented **transactional sinks/outboxes** and consumer dedup/fencing beyond the DB.
- [ ] Handled anomalous timestamps, clock skew, and reference freshness.
- [ ] Monitored **pending age, state counts/bytes, watermark lag/stalls, timer backlogs, and late rates**.
- [ ] Measured **duplicate rates, TTL expiry, pre-final evictions, and post-FINAL corrections**.
- [ ] Added **fault injection tests** and watermark/deadline boundary checks.
- [ ] Versioned **rule/TTL/lateness/watermark policies** with migration and canary plans.
- [ ] Enforced **access controls, retention/erasure, and sensitive-data protections**.
- [ ] Enabled **evidenced reconciliation/replays** after source outages or rule changes.
- [ ] Separated **business SLA failures** from **ingestion/processing lateness** in reporting.

## 27. Takeaways

- **Evaluating an event and finalizing an entity are separate steps.** An ORDER lacking PAYMENT at 10:02 can validly remain `PENDING`, not `FAIL`.
- **Watermarks express an event-time progress policy**, never a guarantee that old messages have stopped arriving—hence late side outputs and correction versions.
- **Deadlines, allowed lateness, and cleanup buffers serve distinct roles.** In the example, an order at 10:02 has deadline 10:12, watermark finalization at 10:17, and cleanup target 10:19.
- **Event-time timers and engine state TTLs do not automatically align**: many backends expire TTL on processing time with approximate cleanup.
- **One TTL does not fit every state type.** Join state, dedup indexes, final decisions, checkpoints, audits, and serving pointers carry separate lifetimes.
- **Cleaning up state never means erasing history.** Final decisions, evidence, policies, and source offsets require dedicated retention contracts.
- **Duplicate deliveries differ from multiple business payments**; track counts separately by event ID and business transaction ID under proper namespaces.
- **Payments meeting SLA yet arriving past the watermark** must never silently mutate finalized conclusions: persist late evidence for versioned corrections.
- **Stalled watermarks** signal operational timeliness faults; never turn `PENDING` into a business `FAIL` using wall-clock time.
- The 5-order / 10-arrival example yields **1 duplicate delivery, 1 too-late payment, and 5 FINAL outcomes: 1 PASS and 4 FAIL** prior to late-evidence review.
- **Checkpoints protect state recovery**, while durable decision/audit stores and outbox/inbox tables protect traceability, replays, and downstream side effects.
- Changing TTLs, grace periods, or watermark policies demands **versioning, backtesting, migrations/replays, and explainability for published decisions**.

Within **DATA_QUALITY**, managing check state and retention balances three goals: **finalizing timely results for the business**, **holding evidence long enough for accurate scoring**, and **preventing unbounded state growth**. Only when every decision stays bound to event-time policies, watermarks, evidence sources, and versions—while duplicates/late events leave full trails and TTL evicts only recoverable state—can a streaming pipeline sustain **completeness, validity, accuracy, consistency, uniqueness, and timeliness** under continuous, out-of-order, or replayed arrivals.
