# Event Time, Processing Time, and Data Watermarks

## Learning Objectives

After this lesson, learners can:

1. Distinguish **event time**, **ingestion time**, and **processing time**, even when events arrive out of order.
2. Explain **watermarks** as signals of event-time progress, not absolute proof that all older events have arrived.
3. Use half-open windows `[start,end)`, and distinguish **initial emission**, **late update acceptance**, and **cleanup when the correction deadline expires**.
4. Avoid confusing **bounded out-of-orderness**, **allowed lateness**, processing lag, and source/event-time delay.
5. Design separate handling paths for on-time, late-accepted, too-late, duplicate, malformed, missing-reference, and evaluator-error events.
6. Design per-partition watermarks and idle sources, and control future timestamps, rollbacks, retention, replays, early triggers, and changelogs.
7. Hand-compute a dataset of **17 deliveries** across three five-minute windows, including **13 counted events**, two too-late events, one malformed event, and one replay.
8. Use **PostgreSQL** to verify boundaries and dispositions, cross-check amounts against a reference, and reconcile record counts and total amounts.
9. Implement an equivalent simulation in **Java 17** using `Instant` and `Duration`, checking idempotency and non-regressing watermarks.
10. Build golden tests, runbooks, monitoring, and metrics across the six **DATA_QUALITY** dimensions: completeness, validity, accuracy, consistency, uniqueness, and timeliness.

## 1. Why Can Valid Timestamps Still Produce Wrong Reports?

In the **Stream Controls** chapter of the **DATA_QUALITY** module, a pipeline may receive:

~~~text
Processing at 10:05:20: event time 10:04:40
Processing at 10:08:00: event time 10:04:00
Processing at 10:10:10: event time 10:04:59
~~~

All three event times fall within **[10:00,10:05)**. If grouped by processing time, the three transactions would be split into different windows. If the event-time window result is published as soon as the machine clock hits 10:05 and the later two events are dropped, the report will be missing data.

Therefore, a stream must clarify:

- **Which timestamp** serves as the business grouping key?
- **Can the source deliver events out of order?**
- **How long to wait** before emitting the initial result?
- **Can an already emitted result be updated** when late events appear?
- **What is the final cutoff** for updates in the stream?
- **What happens** to records arriving after the cutoff, malformed records, and retries?
- **When** does the data have sufficient evidence to be published to sensitive consumers?

**Principle:** event time determines the business window; the watermark and late policy determine the emission/update schedule; processing time describes when the pipeline processes a record, not by default the business time.

### 1.1. Six Quality Dimensions in Streaming

| Dimension | Risk | Control |
|---|---|---|
| **Completeness** | Late events dropped, missing source population | Late side output, manifest/reference, reconciliation |
| **Validity** | Unparseable timestamp, missing timezone, malformed amount | Strict parsing, quarantine, domain check |
| **Accuracy** | Wrong window assignment, amount differs from authoritative source, mistaking provisional for final | Event-time rules, reference as-of, restatement |
| **Consistency** | Two pipelines use different window/timezone/watermark rules | Rule version, common event ID, and cutoff |
| **Uniqueness** | Replay causes amount to be added twice | Event ID, payload equality, durable dedup |
| **Timeliness** | Closing too early loses data or waiting too long delays delivery | Watermark lag, time-to-publish, and SLO |

A window with the correct total amount but published late still has a **timeliness** issue. A window published quickly by dropping late events can violate **completeness/accuracy**.

## 2. Three Types of Time That Must Be Stored Independently

### 2.1. Event time: when the business action occurred

For example, a payment occurred at `2026-12-09T10:04:00Z`; this is the timestamp used to assign the event to a transaction window. It is usually supplied by the producer and can be wrong due to clock skew, local time without an offset, backdated data, or source corrections.

A validly parsed ISO 8601 string **does not prove that the timestamp is accurate**. For Critical Data Elements (CDEs), cross-checking against an authoritative system may be required.

### 2.2. Ingestion time: when a system layer received the event

`ingested_at` should specify where it was measured: gateway, broker, landing store, or consumer. Two pipelines measuring ingestion at different layers can produce different receipt times that are both valid.

It is used for source-to-broker delay, backlog, source health, and retention bounds; it should **not** be used in place of event time in business period reporting if the goal is occurrence time.

### 2.3. Processing time: when a task processes the record

`processed_at` depends on scheduling, thread pools, retries, and backpressure. The same event can have multiple processing timestamps across replay runs.

Processing time is suitable for runtime timeouts, retry scheduling, job duration, and operational SLOs. However, when true revenue in [10:00,10:05) is needed, using processing time can assign records to the wrong buckets.

### 2.4. One Event, Multiple Latencies

Example E07:

| Attribute | UTC Value |
|---|---|
| Event time | 10:04:00 |
| Ingestion time | 10:07:58 |
| Processing time | 10:08:00 |
| Watermark before processing | 10:05:00 |
| Window | [10:00,10:05) |

From this:

- **Event-to-processing delay:** 4 minutes.
- **Ingestion-to-processing delay:** 2 seconds.
- **Event-to-ingestion delay:** 3 minutes 58 seconds.
- **Watermark lag at processing time:** 3 minutes (10:08 minus 10:05), though this lag is not proof of missing events.

Each latency type must be measured with the right timestamps rather than mixing them into a single generic `latency` metric.

## 3. Event-Time Window Boundaries

### 3.1. Five-Minute Tumbling Windows, UTC

On 2026-12-09, the windows are:

\[
W_0=[10{:}00{:}00,10{:}05{:}00),\qquad
W_1=[10{:}05{:}00,10{:}10{:}00),\qquad
W_2=[10{:}10{:}00,10{:}15{:}00).
\]

An event at exactly **10:05:00** belongs to **W1**, not W0. Similarly, **10:10:00** belongs to W2.

~~~sql
WHERE event_at >= :window_start_utc
  AND event_at <  :window_end_utc
~~~

Do not use `BETWEEN start AND end` for adjacent windows because `BETWEEN` is inclusive on both bounds.

### 3.2. Do Not Mechanically Generalize From Tumbling to Every Window Type

- **Tumbling:** each event time falls into exactly one fixed window.
- **Hopping/sliding:** one event can belong to multiple windows; total contributions can exceed the number of events.
- **Session:** windows based on inactivity gaps; late events can bridge/merge sessions.

This lab uses **tumbling** windows. The rule that `an event is counted once in one window` no longer holds for sliding windows where a single event can contribute to multiple windows.

### 3.3. Timezone Is Part of the Contract

A Vietnam-day window differs from a UTC-day window. If a daily window in `Asia/Ho_Chi_Minh` is needed, determine the **local day start/end boundaries** and convert them to UTC instants for comparison. In timezones with DST, a local day may not be exactly 86,400 seconds long; do not assume "every day is exactly 24 hours" for all locales.

This lesson's examples use fixed UTC to avoid calendar edge cases.

## 4. What Is a Watermark?

### 4.1. Progress Signal for Event Time

A **watermark** \(W\) describes the event-time threshold that an operator/source considers reached under a specific policy. It drives window closing, result emission, late status classification, and state cleanup.

It is **not**:

- A guarantee that no event older than W will arrive later.
- A source-commit offset or read checkpoint.
- A certification of 100% source completeness.
- A processing-time clock.
- Authorization to delete raw or audit data.
- Proof that all partitions have delivered all records.

An event appearing with an older event time after the watermark has advanced is something the policy must anticipate, **not automatic proof of an engine bug**.

### 4.2. Bounded Out-of-Orderness

A common watermark generator:

\[
W_{\mathrm{candidate}}=\max(\mathrm{eventTimeSeen})-\Delta
\]

where \(\Delta\) is the allowance for out-of-order arrival.

To prevent the watermark from moving backward:

\[
W_{\mathrm{new}}=\max(W_{\mathrm{previous}},W_{\mathrm{candidate}}).
\]

For example, if the max event time seen is 10:08 and \(\Delta=2\) minutes, the candidate watermark is 10:06. This formula is just **one kind of generator**; real engines may specify bounds in milliseconds with different strictness semantics.

**Key takeaway:** \(\Delta=2\) minutes **does not guarantee** that no event will arrive 5 minutes late. It is an assumption/SLO based on profiling, not a law of nature.

### 4.3. Watermark Before Processing vs. After Processing

In the sample dataset, the `watermark_before` column is the signal **already in effect immediately before the record is evaluated**.

Do not use:
- The max event time of the **entire** record set assigned retroactively to every record, as that peeks into the future.
- The watermark computed **after** feeding the current event itself into the generator, if the label specifies watermark-before.
- The processing time when reading a file in place of the engine's watermark.

Watermarks should increase monotonically within the same scope. If a watermark moves backward, `WATERMARK_REGRESSION` must be detected, without automatically reopening cleaned-up window state.

## 5. Initial Firing, Allowed Lateness, and Cleanup

Take W0 `[10:00,10:05)` with **allowed lateness L=2 minutes**.

| Watermark before record in W0 | Decision for valid record |
|---|---|
| `W < 10:05` | **ON_TIME**, window has not emitted initial result |
| `10:05 ≤ W < 10:07` | **LATE_ACCEPTED**, allowed to update emitted result |
| `W ≥ 10:07` | **TOO_LATE**, state expired; requires side output |

Let \(e\) be the window end and \(L\) be the allowed lateness:

\[
\mathrm{ON\_TIME} \iff W<e
\]

\[
\mathrm{LATE\_ACCEPTED} \iff e\le W<e+L
\]

\[
\mathrm{TOO\_LATE} \iff W\ge e+L.
\]

**Watermark at exactly 10:05** is the initial result closing mark, and at exactly **10:07** is the cleanup mark under **this lesson's convention**. A specific engine may represent triggers at different millisecond/one-tick granularity; porting code requires checking the engine API and testing the exact boundary.

### 5.1. Difference Between Two Kinds of "Late"

An event with `event_at <= watermark` may be considered **late relative to the progress signal**, but if the watermark is still **less than the window end**, that event is not late relative to the **window closing boundary**. This lesson classifies ON_TIME/LATE_ACCEPTED based on **window state**, not solely on `event_at < watermark`.

### 5.2. Do Not Confuse Out-of-Orderness With Allowed Lateness

- **Out-of-orderness \(\Delta\):** how far the watermark lags behind max event time in the generator.
- **Allowed lateness \(L\):** how long a window retains state and accepts late updates in **event-time watermark** after initial close.
- **Physical delay:** difference between event, ingest, and processing timestamps.

Do not add \(\Delta+L\) and claim the system will always "wait exactly that many wall-clock minutes in real life." The watermark can stall when the source goes silent even while processing time keeps advancing.

### 5.3. A Window Can Be Updated Multiple Times

Example:

~~~text
Watermark reaches 10:05: W0 emits initial amount=1300
Late E07 (+700): revised W0 amount=2000
Late E09 (+900): revised W0 amount=2900
Watermark reaches 10:07: W0 cleanup
E10 (+1000) after cleanup: TOO_LATE side output
~~~

If a consumer stores every emission as a new revenue row, the total will be wrong:

\[
1300+2000+2900=6200 \ne 2900.
\]

**Versioned upsert/retraction** is required, rather than summing **revisions of the same window** as independent transactions.

## 6. Early Outputs, Late Updates, and Business "Final"

### 6.1. Provisional Results Are Not Automatically Fit for Settlement

An architecture may emit:

~~~text
(window=W0, revision=1, sum=1300, status=INITIAL)
(window=W0, revision=2, sum=2000, status=UPDATED)
(window=W0, revision=3, sum=2900, status=UPDATED)
(window=W0, last_revision=3, status=ENGINE_CLOSED)
~~~

- **INITIAL:** emitted when the watermark reaches window end.
- **UPDATED:** a late-accepted event replaces the previous result.
- **ENGINE_CLOSED:** window state has been cleaned up per watermark policy.
- **BUSINESS_FINAL:** only when supported by source manifest/reconciliation and appropriate business approval.

An ENGINE_CLOSED window may still require **offline restatement** if too-late events arrive after cleanup. A watermark is not a certificate of business completeness.

### 6.2. Sink Types

| Sink | How updates are received | Risk |
|---|---|---|
| Materialized table | Upsert by (window, group), monotonic revision | Must not overwrite a newer revision with an older one |
| Append-only changelog | Retains before/after records or revisions | Must not SUM all revisions |
| Kafka compacted topic | Stable key and idempotent consumer | Requires source version/epoch |
| Dashboard | Displays revision, provisional/final status | May display stale results temporarily |
| Finance reporting | Gate, reconciliation, and restatement | Do not use provisional results where audited figures are required |

A stream engine processing state correctly does not guarantee an external sink is **exactly once**. Outbox, transactions, or downstream idempotency are needed.

### 6.3. State and TTL

A window aggregator may store:

~~~text
window_start, window_end, group_key
sum_vnd, event_count
watermark_at_initial_close
last_emitted_revision, last_emitted_sum
status OPEN | INITIAL_EMITTED | CLEANED_UP
source_event_id_contributions / dedup ledger
rule_version, reference_snapshot_id
last_processing_time
~~~

**Window state TTL differs from dedup TTL.** If the dedup key is deleted as soon as the window cleans up, a late identical replay could trigger a side effect in another sink or be treated as a new event. Dedup retention must follow the replay/backfill SLA and consumer idempotency, not just `L=2 minutes`.

## 7. Per-Partition Watermarks, Idle Sources, and Recovery

### 7.1. Merged Watermark Across Multiple Partitions

For an operator consuming multiple input partitions, the effective watermark is typically bounded by the **minimum across active partitions**:

\[
W_{\mathrm{merged}}=\min(W_{p_1},W_{p_2},\ldots).
\]

Example:

~~~text
Partition A watermark: 10:12
Partition B watermark: 10:04
Merged operator watermark: 10:04
~~~

W0 is not yet closed under the merged watermark, even though partition A is far ahead. Never use the fastest partition's watermark to conclude that the **entire source** has delivered all data.

### 7.2. Idle Detection Is Not Proof of Completeness

An engine can mark B as **idle** if the partition emits no new events within a timeout, so it does not hold back the merged watermark indefinitely.

However:

- Seeing no new records **does not prove** all events or source offsets were received.
- When the partition resumes, it may bring very old event times, producing TOO_LATE events.
- Idle/resume time, source partition/epoch/offset, and watermark before/after must be recorded.
- Do not mark partitions idle just to make a dashboard look less delayed.
- Outages need dedicated alerts rather than assuming the source is finished.

**Source liveness, watermark progress, and data completeness are three separate concerns.**

### 7.3. Rebalance, Regression, and Epoch

If a partition's watermark suddenly drops from 10:12 back to 10:02 after a consumer rebalance, inspect resets, checkpoint restores, partition epochs, and source visibility. Never reopen a cleaned-up window simply because an older watermark signal arrives late.

Recommended policy:
1. Bind the watermark to stream/partition/epoch.
2. Record ordering and effective marks in checkpoints.
3. Detect `WATERMARK_REGRESSION` and block invalid state mutations.
4. Reconcile source offsets independently.
5. Preserve side outputs for events from a newly resumed partition.
6. Use correction/restatement when published results are affected.

### 7.4. Monitoring Partition Skew

Monitor `min_active_watermark`, `max_active_watermark`, the spread between them, idle partition count, resume too-late rate, source offset lag, and future events. Metrics need partition granularity and consistent snapshot timestamps; taking the max watermark of one partition does not prove all partitions are complete.

## 8. Choosing Watermarks and Lateness From Observed Data

### 8.1. Profiling Latencies

Measure separately by source, partition, event type, date/hour, and entity segment:

\[
D_{\mathrm{event\to ingest}}=t_{\mathrm{ingest}}-t_{\mathrm{event}}
\]

\[
D_{\mathrm{ingest\to process}}=t_{\mathrm{process}}-t_{\mathrm{ingest}}.
\]

If a reliable source commit time exists, also measure \(\ t_{\mathrm{ingest}}-t_{\mathrm{commit}}\). Each metric should report count, p50/p95/p99, observed max, null rate, and critical segments.

Negative latency can stem from clock skew or timestamp contract violations; **never treat it as "negative processing time."**

### 8.2. Tradeoffs

| Policy | Benefit | Risk |
|---|---|---|
| Fast-advancing watermark | Early initial result emission | More late updates / TOO_LATE events |
| Slow-advancing watermark | Captures more late records before initial close | Higher latency and larger state |
| Long allowed lateness | Allows fixing windows for longer | More revisions, higher state cost |
| Short allowed lateness | Lower state and churn | Requires out-of-engine restatement |
| Processing-time early trigger | Dashboard gets provisional numbers fast | Consumers mistake provisional for final |
| Business reconciliation | Higher settlement confidence | Slower and costlier |

Watermark delay and allowed lateness must be tuned through **profiling + business impact**, not defaulted to a few minutes for every source.

### 8.3. Future Timestamps Can Push the Watermark Astray

Suppose the current time is 2026-12-09 10:00, but a producer sends an event time dated 2027-01-01. If a watermark generator uses max seen timestamp without a guard, it can advance the watermark far ahead, closing many windows and turning normal subsequent records into TOO_LATE.

Before allowing a timestamp to influence watermark calculation, check the source contract:

~~~text
event_time_parse_status = PASS
event_at <= processed_at + approved_clock_skew
event_at >= accepted_source_minimum
source_event_id present and traceable
~~~

Out-of-bounds records should get `HOLD_FUTURE_TIMESTAMP`, preserve raw data, and wait for source correction rather than silently replacing event time with processing time.

### 8.4. Missing or Unparseable Timestamps

Raw values like NULL, `not-a-date`, `2026-13-40`, or local times without an offset may be ineligible for window assignment.

Two handling approaches:
- **Quarantine** and source verification.
- **Approved fallback** to ingestion time, tagged with `time_basis=INGESTION_FALLBACK`, rule version, and audit trail.

Do not label a fallback timestamp as true event time; sensitive monetary amounts or reconciliations usually require HOLD.

## 9. Dataset: 17 Deliveries Across Three Five-Minute Windows

### 9.1. Simulated Source Contract

~~~text
delivery_id         physical delivery, unique
event_id            stable logical event identity
order_id            O[0-9]{3}, TEXT
event_at            validated UTC Instant
processed_at        UTC Instant when classified
wm_before           upstream effective watermark before record
amount_raw          positive VND integer 1..12 ASCII digits
reference           independent verified event amount
window              tumbling 5 minutes, UTC
allowed_lateness    2 minutes in event time
close rule          wm_before >= window_end
cleanup rule        wm_before >= window_end + 2 minutes
~~~

The watermarks are **pre-supplied as simulated upstream signals**, not computed from the max event time of the full dataset (which would use future information). They increase monotonically in arrival order.

### 9.2. 17 Raw Deliveries, Same Day 2026-12-09 UTC

Event E01 corresponds to order O001, ..., E16 corresponds to O016. D14 is a **retry** of E05/O005, with the same raw event time and amount as D05.

| Delivery | Event ID | Event time | Processing time | Watermark before | Amount | Expected |
|---|---|---|---|---|---|---|
| D01 | E01 | 10:00:30 | 10:00:40 | 09:59:00 | 100 | W0 ON_TIME |
| D02 | E02 | 10:02:10 | 10:02:30 | 10:00:00 | 200 | W0 ON_TIME |
| D03 | E03 | **10:05:00** | 10:05:10 | 10:00:30 | 300 | W1 ON_TIME exact boundary |
| D04 | E04 | 10:04:40 | 10:05:20 | 10:01:00 | 400 | W0 ON_TIME |
| D05 | E05 | 10:07:10 | 10:07:20 | 10:02:00 | 500 | W1 ON_TIME |
| D06 | E06 | 10:03:40 | 10:07:30 | 10:03:00 | 600 | W0 ON_TIME |
| D07 | E07 | 10:04:00 | 10:08:00 | **10:05:00** | 700 | W0 LATE_ACCEPTED |
| D08 | E08 | 10:09:50 | 10:10:05 | 10:05:20 | 800 | W1 ON_TIME |
| D09 | E09 | 10:04:59 | 10:10:10 | 10:06:30 | 900 | W0 LATE_ACCEPTED |
| D10 | E10 | 10:04:30 | 10:10:20 | **10:07:00** | 1000 | W0 TOO_LATE |
| D11 | E11 | 10:11:10 | 10:11:15 | 10:07:00 | 1100 | W2 ON_TIME |
| D12 | E12 | 10:08:30 | 10:11:20 | 10:07:20 | **oops** | HOLD_INVALID |
| D13 | E13 | 10:09:00 | 10:11:30 | 10:08:00 | 1200 | W1 ON_TIME |
| D14 | **E05** | 10:07:10 | 10:11:40 | 10:09:00 | 500 | SKIP_IDENTICAL_REPLAY |
| D15 | E14 | 10:08:00 | 10:12:00 | **10:10:00** | 1300 | W1 LATE_ACCEPTED |
| D16 | E15 | 10:08:30 | 10:12:30 | **10:12:00** | 1400 | W1 TOO_LATE |
| D17 | E16 | 10:12:40 | 10:13:00 | 10:12:30 | 1500 | W2 ON_TIME |

Notable points: D03 at exactly **10:05:00** belongs to W1, not W0. D07 is late because wm_before already reached W0 end; D10 is too late because wm_before is at W0 cleanup. D12 invalid is a formatting error independent of late status.

### 9.3. Record Counts by Disposition

| Disposition | Deliveries | Count |
|---|---|---:|
| ON_TIME | D01 D02 D03 D04 D05 D06 D08 D11 D13 D17 | **10** |
| LATE_ACCEPTED | D07 D09 D15 | **3** |
| TOO_LATE | D10 D16 | **2** |
| HOLD_INVALID | D12 | **1** |
| SKIP_IDENTICAL_REPLAY | D14 | **1** |
| **Total** | | **17** |

\[
17=10+3+2+1+1.
\]

There are **16 distinct event IDs**. Of these, 13 are counted into windows (10+3), two TOO_LATE go to side output, one invalid goes to quarantine, and one replay produces no side effect. **This is accounting over observed deliveries**, which does not prove the source event population is complete.

### 9.4. VND Totals Over Eligible Events

| Window | ON_TIME | LATE_ACCEPTED | Policy Total |
|---|---:|---:|---:|
| W0 [10:00,10:05) | 100+200+400+600=**1,300** | 700+900=**1,600** | **2,900** |
| W1 [10:05,10:10) | 300+500+800+1200=**2,800** | **1,300** | **4,100** |
| W2 [10:10,10:15) | 1100+1500=**2,600** | 0 | **2,600** |
| **Total** | **6,700** | **2,900** | **9,600** |

\[
2900+4100+2600=\mathbf{9600\ VND}.
\]

The two TOO_LATE records carrying amounts 1000+1400=**2,400 VND** must not be silently added to those three totals. D12 with raw amount `oops` cannot borrow the reference amount to "make the report look clean."

### 9.5. Per-Window Output Timeline

~~~text
WM reaches 10:05  -> W0 initial emission 1300
D07 arrives       -> W0 update revision 2: 2000
D09 arrives       -> W0 update revision 3: 2900
WM reaches 10:07  -> W0 cleanup; D10 goes TOO_LATE

WM reaches 10:10  -> W1 initial emission 2800
D15 arrives       -> W1 update revision 2: 4100
WM reaches 10:12  -> W1 cleanup; D16 goes TOO_LATE

After D17, WM-only signal reaches 10:15 -> W2 initial 2600
Later WM-only signal reaches 10:17 -> W2 cleanup
~~~

The final two watermark-only signals **are not deliveries**, so they do not increase the denominator of 17. Do not confuse `D17's watermark_before=10:12:30` with W2 already closing at 10:15.

## 10. Event Classification by Rule, Watermark, and Evidence

### 10.1. Decision Order in the Example

~~~mermaid
flowchart TD
    A["Receive raw + event ID + event/processing time"] --> B{"Same event ID, conflicting payload?"}
    B -->|Yes| X["HOLD_EVENT_CONFLICT"]
    B -->|No| C{"Identical replay?"}
    C -->|Yes| Y["SKIP_IDENTICAL_REPLAY"]
    C -->|No| D["Check event time, amount, reference"]
    D --> E{"Valid and sufficient evidence?"}
    E -->|No| Z["HOLD_INVALID / HOLD_EVIDENCE"]
    E -->|Yes| F["Assign window by event time"]
    F --> G{"watermark >= window_end + L?"}
    G -->|Yes| H["TOO_LATE side output"]
    G -->|No| I{"watermark >= window_end?"}
    I -->|Yes| J["LATE_ACCEPTED + window revision"]
    I -->|No| K["ON_TIME state update"]
    J --> M["Aggregate + audit"]
    K --> M
    H --> N["Correction/restatement workflow"]
    X --> N
    Z --> N
~~~

**This is the precedence order used to assign a record to one primary disposition.** Production should persist *all rule results* for every record; a single record can simultaneously lack a reference, fail schema validation, and have an event time too far in the past.

### 10.2. Event-Time Windows Do Not Depend on Processing-Time Buckets

D06 has `event_at` 10:03:40 and was processed at 10:07:30 (**3 minutes 50 seconds** after the event), but `watermark_before` was only 10:03:00. W0 had not yet emitted its initial result per the watermark, so D06 is classified as **ON_TIME**.

Do not interpret ON_TIME as "arrived within X seconds after occurrence." It describes only the **window** state. Operational latency must still be measured separately.

### 10.3. An INVALID Record Must Not Be Counted Just Because the Window Is Open

D12 has event time 10:08:30, watermark 10:07:20, and W1 has not closed initially; however, amount `oops` fails grammar validation. It requires **HOLD_INVALID** and must not contribute any amount to W1.

If the source/reference service is unreachable, an **ERROR_EVALUATING / HOLD_EVIDENCE** status should be recorded rather than misleadingly assigning `REFERENCE_NOT_FOUND`.

### 10.4. Identical Replay vs. Payload Conflict

D14 carries the same source event ID E05 and the same payload (order ID O005, event_at 10:07:10, amount 500) as D05. Hence D14 is **SKIP_IDENTICAL_REPLAY**. If D14 changes the amount to 550, there is a **payload conflict**:

~~~text
E05 original: event_at=10:07:10, amount=500
E05 conflicting: event_at=10:07:10, amount=550
Expected for complete snapshot: HOLD_EVENT_CONFLICT both
~~~

In real streaming, the original may already have been published before the conflict arrives. Incidents, correction/retraction, snapshot versions, and downstream audits are needed; never assume the original had no impact.

### 10.5. Source Event ID Differs From Business Key

Two distinct events can share the same business order ID in a lifecycle event system; never drop an event solely because of a duplicate order ID. Conversely, the same source event ID with different payloads is an **idempotency-key conflict**, unless the source defines an explicit correction/version contract.

In this demo dataset, E01..E16 use simple corresponding order IDs for easy manual verification; production requires designing event identity and ordering independently of windows.

## 11. TOO_LATE Side Output and Reconciliation Workflow

### 11.1. TOO_LATE Does Not Mean Invalid Payload

D10 (amount 1000) and D16 (amount 1400) have valid formatting and are assumed to match the reference. However, the watermark already reached the cleanup boundary, so window state no longer accepts them.

The side output should include:

~~~text
delivery_id, event_id, order_id
source_partition, source_offset, source_snapshot_id
event_at, ingested_at, processed_at, watermark_before
window_start, window_end, cleanup_deadline
reason_code = TOO_LATE_AFTER_CLEANUP
raw_payload_pointer, reference_snapshot_id
policy_version, severity, owner
correction_status, restatement_status
~~~

Do not discard these two records just because "the engine dropped them." If both represent real revenue that must be reported, the business can trigger a restatement workflow under a dedicated policy, **without mutating already cleaned-up window state back in place**.

### 11.2. Insufficient Evidence

D12 (`oops`) may have an expected reference amount, but that reference **must not** be copied into raw to fabricate an apparently valid event. The source must issue a correction event or approved remediation, preserving lineage and re-evaluating in a new run/snapshot.

### 11.3. Distinguishing Evaluation Errors

When a reference query times out:

- Record `REFERENCE_UNAVAILABLE` or `ERROR_EVALUATING`, with technical retry.
- Do not assign `REFERENCE_NOT_FOUND` if the query never succeeded.
- Never silently convert any UNKNOWN/ERROR into PASS.
- Never allow an unevaluated event through the publication gate.

In the SQL examples, the reference snapshot is assumed finalized and accessible. Production requires health/availability proofs and fail-closed behavior.

### 11.4. Quarantine Requires SLAs and Retention

Every exception should record source, reason, window, watermark, HOLD age, severity, business owner, evidence, approval, and correction ID. A silent source can stall the watermark; a large late side output may reflect clock skew or misconfigured idle settings rather than producer SLA breaches.

## 12. Watermarks, Checkpoints, and State Restore

### 12.1. Source Checkpoint Is Not Event-Time Watermark

- **Checkpoint/offset:** how far the source has been read and had dispositions persisted.
- **Watermark:** event-time progress used to close windows.
- **Processing time:** runtime clock when an operator processes records.

Example at the end of D17:

~~~text
Physical source delivery D17 has been processed.
Watermark before D17 = 10:12:30.
D17 event time = 10:12:40 (W2).
W2 end = 10:15:00.
Therefore W2 initial emission has not yet fired.
~~~

Even though the source has delivered D17, the watermark has not reached W2 end; a watermark-only signal of 10:15 is needed to emit the initial result.

### 12.2. Durable Writes and Retries

State checkpoints, the event-id ledger, window aggregation state, emitted revisions, and source positions must be kept consistent. If a crash happens after adding E07 to W0 but before recording dedup state, a replay could add +700 a second time.

Solution: atomic transactions/checkpoints per engine capabilities, idempotent sinks keyed by key+revision, raw audits, and source offsets—not just an in-memory watermark variable.

### 12.3. Restart and Partition Recovery

After a restart, verify partition assignment/epoch, source offsets, watermark restoration, and state TTL. Never allow watermark regression to reopen cleaned-up windows; never allow re-read source events to cause duplicate side effects. Events arriving after cleanup must still be routed to the late side output with a business correction path.

### 12.4. Ingestion Checkpoints Can Advance While Windows Are on HOLD

An invalid event persisted to **durable quarantine** can be marked as "consumed from source" under the ingestion contract, without being emitted into aggregates. **Ingestion completeness is distinct from business publication readiness.**

Without proof that the raw record or exception was durably written, the checkpoint should not advance past the event as if it had been handled.

## 13. PostgreSQL: Preparing Raw and Reference Snapshot Tables

The examples below use **PostgreSQL 14+** for the `date_bin` function within a single session using `TEMP TABLE`s, with no external table dependencies. All data and values are simulated.

### 13.1. Raw Table of 17 Deliveries

~~~sql
CREATE TEMP TABLE dq_stream_raw (
    delivery_seq INTEGER PRIMARY KEY,
    delivery_id TEXT NOT NULL UNIQUE,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    event_at TIMESTAMPTZ,
    processed_at TIMESTAMPTZ NOT NULL,
    watermark_before TIMESTAMPTZ NOT NULL,
    amount_raw TEXT
);

INSERT INTO dq_stream_raw
 (delivery_seq, delivery_id, event_id, order_id,
  event_at, processed_at, watermark_before, amount_raw)
VALUES
 (1,'D01','E01','O001',
  '2026-12-09 10:00:30+00','2026-12-09 10:00:40+00',
  '2026-12-09 09:59:00+00','100'),
 (2,'D02','E02','O002',
  '2026-12-09 10:02:10+00','2026-12-09 10:02:30+00',
  '2026-12-09 10:00:00+00','200'),
 (3,'D03','E03','O003',
  '2026-12-09 10:05:00+00','2026-12-09 10:05:10+00',
  '2026-12-09 10:00:30+00','300'),
 (4,'D04','E04','O004',
  '2026-12-09 10:04:40+00','2026-12-09 10:05:20+00',
  '2026-12-09 10:01:00+00','400'),
 (5,'D05','E05','O005',
  '2026-12-09 10:07:10+00','2026-12-09 10:07:20+00',
  '2026-12-09 10:02:00+00','500'),
 (6,'D06','E06','O006',
  '2026-12-09 10:03:40+00','2026-12-09 10:07:30+00',
  '2026-12-09 10:03:00+00','600'),
 (7,'D07','E07','O007',
  '2026-12-09 10:04:00+00','2026-12-09 10:08:00+00',
  '2026-12-09 10:05:00+00','700'),
 (8,'D08','E08','O008',
  '2026-12-09 10:09:50+00','2026-12-09 10:10:05+00',
  '2026-12-09 10:05:20+00','800'),
 (9,'D09','E09','O009',
  '2026-12-09 10:04:59+00','2026-12-09 10:10:10+00',
  '2026-12-09 10:06:30+00','900'),
 (10,'D10','E10','O010',
  '2026-12-09 10:04:30+00','2026-12-09 10:10:20+00',
  '2026-12-09 10:07:00+00','1000'),
 (11,'D11','E11','O011',
  '2026-12-09 10:11:10+00','2026-12-09 10:11:15+00',
  '2026-12-09 10:07:00+00','1100'),
 (12,'D12','E12','O012',
  '2026-12-09 10:08:30+00','2026-12-09 10:11:20+00',
  '2026-12-09 10:07:20+00','oops'),
 (13,'D13','E13','O013',
  '2026-12-09 10:09:00+00','2026-12-09 10:11:30+00',
  '2026-12-09 10:08:00+00','1200'),
 (14,'D14','E05','O005',
  '2026-12-09 10:07:10+00','2026-12-09 10:11:40+00',
  '2026-12-09 10:09:00+00','500'),
 (15,'D15','E14','O014',
  '2026-12-09 10:08:00+00','2026-12-09 10:12:00+00',
  '2026-12-09 10:10:00+00','1300'),
 (16,'D16','E15','O015',
  '2026-12-09 10:08:30+00','2026-12-09 10:12:30+00',
  '2026-12-09 10:12:00+00','1400'),
 (17,'D17','E16','O016',
  '2026-12-09 10:12:40+00','2026-12-09 10:13:00+00',
  '2026-12-09 10:12:30+00','1500');
~~~

**To keep the example runnable out of the box**, `event_at` is stored as a parsed `TIMESTAMPTZ`. In real ingestion, if a raw timestamp is unparseable text, a single cast error must not fail the entire batch: use a separate raw text/strict parse layer and route errors to quarantine. The final test section includes `NULL` and `not-a-date` cases for that layer.

### 13.2. Independent Reference Source Table

This lesson assumes the reference snapshot was verified by the data owner and contains one row per logical event ID. **Do not generate the reference using SELECT DISTINCT from raw** and claim accuracy from it.

~~~sql
CREATE TEMP TABLE dq_stream_reference (
    event_id TEXT PRIMARY KEY,
    expected_amount_vnd NUMERIC(18,0) NOT NULL
      CHECK (expected_amount_vnd > 0)
);

INSERT INTO dq_stream_reference VALUES
 ('E01',100),('E02',200),('E03',300),('E04',400),
 ('E05',500),('E06',600),('E07',700),('E08',800),
 ('E09',900),('E10',1000),('E11',1100),('E12',1200),
 ('E13',1200),('E14',1300),('E15',1400),('E16',1500);
~~~

Even though E12 has an expected amount of 1200, it **must not be backfilled** over `oops`. The reference can verify a post-correction event, while keeping lineage and approval.

### 13.3. Initial Profiling

~~~sql
SELECT
    COUNT(*) AS physical_deliveries,
    COUNT(DISTINCT event_id) AS logical_events,
    COUNT(*) FILTER (
       WHERE amount_raw IS NULL
          OR amount_raw !~ '^[0-9]{1,12}$'
    ) AS amount_shape_failed,
    MIN(event_at) AS min_event_time,
    MAX(event_at) AS max_event_time,
    MIN(processed_at) AS min_processing_time,
    MAX(processed_at) AS max_processing_time
FROM dq_stream_raw;
~~~

Expected: **17 physical deliveries**, **16 event IDs**, **1 amount_shape_failed**. Observed event counts do not prove the expected population of a stream; source offsets/manifests are required to assess source completeness.

### 13.4. Detecting Watermark Regression

~~~sql
WITH ordered AS (
    SELECT
        delivery_seq,
        delivery_id,
        watermark_before,
        LAG(watermark_before) OVER (
            ORDER BY delivery_seq
        ) AS previous_watermark
    FROM dq_stream_raw
)
SELECT *
FROM ordered
WHERE previous_watermark IS NOT NULL
  AND watermark_before < previous_watermark;
~~~

The demo result is **0 rows**. If regression occurs, investigate upstream/partition assignment or watermark version; do not use a regressed value to reopen cleaned-up state.

### 13.5. Checking Anomalous Processing and Event Times

~~~sql
SELECT
    delivery_id,
    event_at,
    processed_at
FROM dq_stream_raw
WHERE event_at > processed_at
   OR event_at IS NULL
ORDER BY delivery_seq;
~~~

No rows are returned in the sample dataset. Production must define clear max clock skew, event-at domains, and source-specific rules; slight future timestamps may be permissible depending on clock sync, rather than assuming every `event_at > processed_at` is fraud.

## 14. PostgreSQL: Classification With Watermark-Before and Reference

### 14.1. Complete Classification View

The query does not mutate raw data; it computes one **canonical candidate**, one **event-time window**, and one **disposition**. Event ID conflicts are checked across the full snapshot before picking the first delivery. In online streaming, if a conflict arrives after the original has already been published, a separate correction/retraction is needed; this snapshot evaluation cannot perform that action on its own.

~~~sql
CREATE TEMP VIEW dq_stream_decisions AS
WITH event_payload_groups AS (
    SELECT
        event_id,
        COUNT(DISTINCT ROW(
            order_id, event_at, amount_raw
        )) AS payload_variants
    FROM dq_stream_raw
    GROUP BY event_id
),
ranked AS (
    SELECT
        r.*,
        g.payload_variants,
        ROW_NUMBER() OVER (
            PARTITION BY r.event_id
            ORDER BY r.delivery_seq
        ) AS attempt_rank
    FROM dq_stream_raw AS r
    JOIN event_payload_groups AS g
      ON g.event_id=r.event_id
),
parsed AS (
    SELECT
        r.*,
        COALESCE(
          r.amount_raw ~ '^[0-9]{1,12}$',
          FALSE
        ) AS amount_shape_ok,
        CASE
          WHEN r.amount_raw ~ '^[0-9]{1,12}$'
            THEN r.amount_raw::numeric(18,0)
        END AS amount_vnd
    FROM ranked AS r
),
windowed AS (
    SELECT
        p.*,
        date_bin(
            INTERVAL '5 minutes',
            p.event_at,
            TIMESTAMPTZ '2026-12-09 00:00:00+00'
        ) AS window_start
    FROM parsed AS p
),
with_boundaries AS (
    SELECT
        w.*,
        w.window_start + INTERVAL '5 minutes'
          AS window_end,
        w.window_start + INTERVAL '7 minutes'
          AS cleanup_at,
        ref.expected_amount_vnd,
        (ref.event_id IS NOT NULL) AS reference_found
    FROM windowed AS w
    LEFT JOIN dq_stream_reference AS ref
      ON ref.event_id=w.event_id
),
classified AS (
    SELECT
        b.*,
        CASE
          WHEN b.payload_variants>1
            THEN 'HOLD_EVENT_CONFLICT'
          WHEN b.attempt_rank>1
            THEN 'SKIP_IDENTICAL_REPLAY'
          WHEN b.event_at IS NULL
            THEN 'HOLD_INVALID'
          WHEN b.amount_raw IS NULL
            OR NOT b.amount_shape_ok
            OR b.amount_vnd<=0
            THEN 'HOLD_INVALID'
          WHEN NOT b.reference_found
            THEN 'HOLD_EVIDENCE'
          WHEN b.amount_vnd IS DISTINCT FROM
               b.expected_amount_vnd
            THEN 'HOLD_EVIDENCE'
          WHEN b.watermark_before>=b.cleanup_at
            THEN 'TOO_LATE'
          WHEN b.watermark_before>=b.window_end
            THEN 'LATE_ACCEPTED'
          ELSE 'ON_TIME'
        END AS disposition,
        CASE
          WHEN b.payload_variants>1
            THEN 'EVENT_ID_PAYLOAD_CONFLICT'
          WHEN b.attempt_rank>1
            THEN 'IDENTICAL_REPLAY'
          WHEN b.event_at IS NULL
            THEN 'MISSING_EVENT_TIME'
          WHEN b.amount_raw IS NULL
            THEN 'MISSING_AMOUNT'
          WHEN NOT b.amount_shape_ok
            THEN 'INVALID_AMOUNT_FORMAT'
          WHEN b.amount_vnd<=0
            THEN 'NON_POSITIVE_AMOUNT'
          WHEN NOT b.reference_found
            THEN 'REFERENCE_NOT_FOUND'
          WHEN b.amount_vnd IS DISTINCT FROM
               b.expected_amount_vnd
            THEN 'AMOUNT_REFERENCE_MISMATCH'
          WHEN b.watermark_before>=b.cleanup_at
            THEN 'TOO_LATE_AFTER_CLEANUP'
          WHEN b.watermark_before>=b.window_end
            THEN 'LATE_WITHIN_ALLOWED_LATENESS'
          ELSE 'ELIGIBLE_ON_TIME'
        END AS reason_code
    FROM with_boundaries AS b
)
SELECT
    delivery_seq, delivery_id, event_id, order_id,
    event_at, processed_at, watermark_before,
    amount_raw, amount_vnd, expected_amount_vnd,
    attempt_rank, payload_variants,
    window_start, window_end, cleanup_at,
    reason_code, disposition
FROM classified;
~~~

**Important:** the SQL demo uses PostgreSQL 14+ `date_bin` and UTC `TIMESTAMPTZ`; if an application uses a different database, verify truncation/bucketing and boundary behavior. The column `cleanup_at=window_start+7 minutes` comes from the 5-minute window plus **L=2 minutes**, so `cleanup_at=window_end+2 minutes`.

### 14.2. Why Check in This Order?

- If an event ID has **conflicting payloads**, hold the entire group instead of picking "last wins."
- For identical payloads, attempts after the first produce no new effect.
- Do not cast `oops` directly to NUMERIC because that would fail the entire query; cast only after grammar checks pass.
- Reference existence and amount match are required to evaluate accuracy on the illustration dataset.
- Only an event with sufficient evidence is checked against the watermark; an open window **does not rescue** a wrong amount.
- TOO_LATE has higher precedence than LATE_ACCEPTED so a record at the exact cleanup boundary is excluded.
- Raw and candidate `amount_vnd` are stored separately; if amount is invalid, the candidate is NULL rather than converting `oops` to 0.

In production, every rule should output PASS/FAIL/UNKNOWN/ERROR and `rule_version`. The two columns `reason_code`/`disposition` only capture the **primary failure**, not a replacement for a full rule-results table.

### 14.3. Per-Delivery Details

~~~sql
SELECT
    delivery_id,
    event_id,
    TO_CHAR(
      window_start AT TIME ZONE 'UTC',
      'HH24:MI'
    ) AS window_start_utc,
    TO_CHAR(
      watermark_before AT TIME ZONE 'UTC',
      'HH24:MI:SS'
    ) AS wm_before_utc,
    reason_code,
    disposition
FROM dq_stream_decisions
ORDER BY delivery_seq;
~~~

Main results:

~~~text
D01 E01 W0  ELIGIBLE_ON_TIME            ON_TIME
D02 E02 W0  ELIGIBLE_ON_TIME            ON_TIME
D03 E03 W1  ELIGIBLE_ON_TIME            ON_TIME
D04 E04 W0  ELIGIBLE_ON_TIME            ON_TIME
D05 E05 W1  ELIGIBLE_ON_TIME            ON_TIME
D06 E06 W0  ELIGIBLE_ON_TIME            ON_TIME
D07 E07 W0  LATE_WITHIN_ALLOWED_LATENESS LATE_ACCEPTED
D08 E08 W1  ELIGIBLE_ON_TIME            ON_TIME
D09 E09 W0  LATE_WITHIN_ALLOWED_LATENESS LATE_ACCEPTED
D10 E10 W0  TOO_LATE_AFTER_CLEANUP      TOO_LATE
D11 E11 W2  ELIGIBLE_ON_TIME            ON_TIME
D12 E12 W1  INVALID_AMOUNT_FORMAT       HOLD_INVALID
D13 E13 W1  ELIGIBLE_ON_TIME            ON_TIME
D14 E05 W1  IDENTICAL_REPLAY            SKIP_IDENTICAL_REPLAY
D15 E14 W1  LATE_WITHIN_ALLOWED_LATENESS LATE_ACCEPTED
D16 E15 W1  TOO_LATE_AFTER_CLEANUP      TOO_LATE
D17 E16 W2  ELIGIBLE_ON_TIME            ON_TIME
~~~

To view W0/W1/W2 labels, map them from `window_start_utc=10:00/10:05/10:10`. The actual SQL prints times rather than generating the label W0.

## 15. PostgreSQL: Reconciling Counts and Total Amounts

### 15.1. Conservation of All 17 Physical Deliveries

~~~sql
SELECT
    COUNT(*) AS raw_deliveries,
    COUNT(*) FILTER (
      WHERE disposition='ON_TIME'
    ) AS on_time,
    COUNT(*) FILTER (
      WHERE disposition='LATE_ACCEPTED'
    ) AS late_accepted,
    COUNT(*) FILTER (
      WHERE disposition='TOO_LATE'
    ) AS too_late,
    COUNT(*) FILTER (
      WHERE disposition='HOLD_INVALID'
    ) AS invalid,
    COUNT(*) FILTER (
      WHERE disposition='SKIP_IDENTICAL_REPLAY'
    ) AS replay_skipped,
    COUNT(*) FILTER (
      WHERE disposition='HOLD_EVIDENCE'
         OR disposition='HOLD_EVENT_CONFLICT'
    ) AS other_hold
FROM dq_stream_decisions;
~~~

Output:

~~~text
raw_deliveries=17
on_time=10
late_accepted=3
too_late=2
invalid=1
replay_skipped=1
other_hold=0
~~~

Sum check:

\[
10+3+2+1+1+0=17.
\]

If any disposition is NULL or a record is multiplied by a join, checkpoint/publication must HOLD and investigate. Do not "balance the table" by dropping records without a status.

### 15.2. Window Totals at the Right Grain

~~~sql
SELECT
    window_start,
    window_end,
    COUNT(*) FILTER (
      WHERE disposition='ON_TIME'
    ) AS on_time_events,
    COUNT(*) FILTER (
      WHERE disposition='LATE_ACCEPTED'
    ) AS late_accepted_events,
    SUM(amount_vnd) FILTER (
      WHERE disposition='ON_TIME'
    ) AS initial_sum_vnd,
    COALESCE(
      SUM(amount_vnd) FILTER (
        WHERE disposition='LATE_ACCEPTED'
      ), 0
    ) AS late_delta_vnd,
    SUM(amount_vnd) FILTER (
      WHERE disposition IN (
        'ON_TIME','LATE_ACCEPTED'
      )
    ) AS window_sum_vnd
FROM dq_stream_decisions
WHERE disposition IN ('ON_TIME','LATE_ACCEPTED')
GROUP BY window_start,window_end
ORDER BY window_start;
~~~

Expected:

~~~text
W0: on_time=4 late=2 initial=1300 delta=1600 sum=2900
W1: on_time=4 late=1 initial=2800 delta=1300 sum=4100
W2: on_time=2 late=0 initial=2600 delta=0    sum=2600
~~~

Count only **evidenced events within the window policy**; exclude D10/D16 and D12 from SUM, and do not add D14 replay.

### 15.3. Accepted / Side-Output Total Reconciliation

~~~sql
SELECT
    COUNT(*) FILTER (
      WHERE disposition IN (
        'ON_TIME','LATE_ACCEPTED'
      )
    ) AS accepted_events,
    COALESCE(
      SUM(amount_vnd) FILTER (
        WHERE disposition IN (
          'ON_TIME','LATE_ACCEPTED'
        )
      ),0
    ) AS accepted_amount_vnd,
    COUNT(*) FILTER (
      WHERE disposition='TOO_LATE'
    ) AS too_late_events,
    COALESCE(
      SUM(amount_vnd) FILTER (
        WHERE disposition='TOO_LATE'
      ),0
    ) AS too_late_amount_vnd
FROM dq_stream_decisions;
~~~

Result: **13 accepted events**, **9,600 VND**, **2 too-late events**, **2,400 VND** in side output. These are figures over the received batch, **not certified revenue for the full source**.

### 15.4. Changelog in Arrival Order

To verify that windows are updated when late events arrive, compute a running sum **over accepted records** and then select only LATE_ACCEPTED records:

~~~sql
WITH accepted AS (
    SELECT
        delivery_seq,
        delivery_id,
        window_start,
        disposition,
        SUM(amount_vnd) OVER (
            PARTITION BY window_start
            ORDER BY delivery_seq
            ROWS BETWEEN UNBOUNDED PRECEDING
              AND CURRENT ROW
        ) AS current_window_sum
    FROM dq_stream_decisions
    WHERE disposition IN (
        'ON_TIME','LATE_ACCEPTED'
    )
)
SELECT
    delivery_id,
    window_start,
    current_window_sum
FROM accepted
WHERE disposition='LATE_ACCEPTED'
ORDER BY delivery_seq;
~~~

Expected:

~~~text
D07 W0 current_window_sum=2000
D09 W0 current_window_sum=2900
D15 W1 current_window_sum=4100
~~~

This illustrates the **running aggregate after each late record**, not an actual engine trigger: initial firing happens when the upstream watermark reaches `window_end`. Real triggers require reading watermark signals from the source/operator, not inferring triggers from SUM alone.

### 15.5. Two Different Quality Levels

| Metric | Sample Value | Meaning |
|---|---:|---|
| Raw deliveries | 17 | 17 physical delivery attempts received |
| Unique event IDs | 16 | One duplicate retry |
| Event IDs accepted into windows | 13 | 10 on-time + 3 late |
| Event IDs too late | 2 | Needs side output/restatement |
| Event IDs invalid | 1 | Needs source correction |
| Accepted amount | 9,600 VND | Total under streaming policy |
| Too-late amount | 2,400 VND | Not yet included in windows |
| Source expected event count | Unverified | Requires manifest/offset evidence |
| Business-certified revenue | Unverified | Requires accuracy/coverage and approval |

Do not fill in "Completeness=13/13=100%" when the real denominator is an **undetermined expected source population**. Because the accepted subset excludes hard cases, a clean ratio over it does not prove clean input.

## 16. PostgreSQL: Boundary and Exception Checks

### 16.1. Equality Testing at Window Boundaries

~~~sql
SELECT
    delivery_id,
    event_at,
    window_start,
    window_end,
    disposition
FROM dq_stream_decisions
WHERE delivery_id IN ('D03','D07','D10','D15','D16')
ORDER BY delivery_seq;
~~~

Expected:

- D03 event time at exactly 10:05 → window_start 10:05 (W1).
- D07 watermark at exactly 10:05 → W0 LATE_ACCEPTED.
- D10 watermark at exactly 10:07 → W0 TOO_LATE.
- D15 watermark at exactly 10:10 → W1 LATE_ACCEPTED.
- D16 watermark at exactly 10:12 → W1 TOO_LATE.

Omitting the equality check can flip multiple decisions even when amounts stay identical.

### 16.2. Inspecting the Side Output Separately

~~~sql
SELECT
    delivery_id,
    event_id,
    event_at,
    watermark_before,
    window_end,
    cleanup_at,
    amount_vnd,
    reason_code
FROM dq_stream_decisions
WHERE disposition='TOO_LATE'
ORDER BY delivery_seq;
~~~

Returns **D10/E10** and **D16/E15**. These two rows require a durable exception store; do not drop them just because window state is gone.

### 16.3. Inspecting Validity Errors and Replays Separately

~~~sql
SELECT
    delivery_id,
    event_id,
    amount_raw,
    reason_code,
    disposition
FROM dq_stream_decisions
WHERE disposition IN (
    'HOLD_INVALID','SKIP_IDENTICAL_REPLAY'
)
ORDER BY delivery_seq;
~~~

Returns D12 (`oops`) and D14 (identical replay). These are two distinct causes; do not lump them under "late records" when computing the late rate.

### 16.4. Simulating Initial Close and Cleanup After D17

Two watermark-only signals from upstream after D17:

~~~sql
CREATE TEMP TABLE dq_stream_wm_signals (
    signal_id TEXT PRIMARY KEY,
    watermark_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_stream_wm_signals VALUES
 ('AFTER_D17_CLOSE_W2','2026-12-09 10:15:00+00'),
 ('LATER_CLEANUP_W2','2026-12-09 10:17:00+00');

SELECT
    s.signal_id,
    d.window_start,
    MAX(d.window_end) AS window_end,
    BOOL_AND(s.watermark_at>=d.window_end)
        AS initial_close_reached,
    BOOL_AND(s.watermark_at>=d.cleanup_at)
        AS cleanup_reached
FROM dq_stream_wm_signals AS s
CROSS JOIN dq_stream_decisions AS d
WHERE d.disposition IN ('ON_TIME','LATE_ACCEPTED')
GROUP BY s.signal_id,d.window_start
ORDER BY s.signal_id,d.window_start;
~~~

At signal 10:15, W2 **has reached initial close** but not cleanup at 10:17. At signal 10:17, W2 **has reached cleanup**. W0 and W1 had already cleaned up earlier. The signals table is control metadata and **must not be added to source deliveries**.

### 16.5. Quarantine Is Not a Deleted Record

A real system must log:

~~~text
delivery_id, event_id, source_offset
raw payload and raw event_time text
parsed event_time / parse error
processing_at, wm_before
window_start/end, cleanup deadline
primary reason + all rule statuses
reference snapshot ID, rule version
disposition, owner, evidence, audit time
correction/replay and publication status
~~~

If the reference returns a 503 error, the pipeline should route to `ERROR_EVALUATING` rather than using unversioned stale reference data and calling it PASSED. If durable quarantine writes fail, do not mark the source checkpoint as safely processed.

## 17. Preventing Using Full-Dataset Watermarks to Evaluate the Past

A common analytical bug:

~~~sql
SELECT
  r.*,
  MAX(event_at) OVER () - INTERVAL '2 minutes'
    AS wrong_watermark_for_every_row
FROM dq_stream_raw AS r;
~~~

This looks across the **entire dataset**, including events that had not yet arrived at D01/D02, and assigns the same watermark to every row. As a result, early records can be falsely classified as late.

Reproducing real-time behavior requires:

1. Watermark-before with signal provenance and ordering.
2. Record/partition arrival order, checkpoints/epochs.
3. A versioned watermark generator model if self-computed.
4. A dataset with explicitly known window policy and allowed lateness.
5. Tests for late events before and after cleanup.
6. Separating source event time from replay-query processing time.

**The demo SQL explicitly stores `watermark_before`** to avoid peeking at future information and to preserve verifiability. In real systems, it is part of operator metadata/timeline and is not always attached as a column on every incoming source message.

## 18. Java 17: Simulating Event-Time Windows and Watermarks

The Java 17 example evaluates the same 17 deliveries under the same policy as PostgreSQL. It uses `Instant`/`Duration` for time and integer `long` for VND; `Math.addExact` detects overflow during summation. The program treats `watermark_before` as **an upstream signal already known prior to processing each record**, without peeking ahead across the whole dataset.

This program simulates **an in-memory snapshot** to verify algorithm logic. It does not replace durable checkpointing or transactional state in Kafka Streams, Flink, or other stream processors.

### 18.1. Complete Java 17 Program

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;

public final class EventTimeWatermarkLesson {
    static final Duration WINDOW = Duration.ofMinutes(5);
    static final Duration LATENESS = Duration.ofMinutes(2);
    static final Duration MAX_FUTURE_SKEW =
        Duration.ofMinutes(5);

    enum Status {
        ON_TIME, LATE_ACCEPTED, TOO_LATE,
        HOLD_INVALID, HOLD_EVIDENCE,
        HOLD_EVENT_CONFLICT, SKIP_IDENTICAL_REPLAY
    }

    record Raw(
        int seq, String deliveryId,
        String eventId, String orderId,
        Instant eventAt, Instant processedAt,
        Instant watermarkBefore, String amountRaw
    ) {}

    record Result(
        Raw raw, Instant start, Long amount,
        Status status, String reason
    ) {}

    static Instant at(String time) {
        return Instant.parse(
            "2026-12-09T" + time + "Z");
    }

    static Raw d(
        int seq, String id, String eventId,
        String orderId, String eventTime,
        String processingTime, String wm, String amount
    ) {
        return new Raw(
            seq,id,eventId,orderId,
            at(eventTime),at(processingTime),
            at(wm),amount
        );
    }

    static List<Raw> sample() {
        return List.of(
            d(1,"D01","E01","O001",
              "10:00:30","10:00:40","09:59:00","100"),
            d(2,"D02","E02","O002",
              "10:02:10","10:02:30","10:00:00","200"),
            d(3,"D03","E03","O003",
              "10:05:00","10:05:10","10:00:30","300"),
            d(4,"D04","E04","O004",
              "10:04:40","10:05:20","10:01:00","400"),
            d(5,"D05","E05","O005",
              "10:07:10","10:07:20","10:02:00","500"),
            d(6,"D06","E06","O006",
              "10:03:40","10:07:30","10:03:00","600"),
            d(7,"D07","E07","O007",
              "10:04:00","10:08:00","10:05:00","700"),
            d(8,"D08","E08","O008",
              "10:09:50","10:10:05","10:05:20","800"),
            d(9,"D09","E09","O009",
              "10:04:59","10:10:10","10:06:30","900"),
            d(10,"D10","E10","O010",
              "10:04:30","10:10:20","10:07:00","1000"),
            d(11,"D11","E11","O011",
              "10:11:10","10:11:15","10:07:00","1100"),
            d(12,"D12","E12","O012",
              "10:08:30","10:11:20","10:07:20","oops"),
            d(13,"D13","E13","O013",
              "10:09:00","10:11:30","10:08:00","1200"),
            d(14,"D14","E05","O005",
              "10:07:10","10:11:40","10:09:00","500"),
            d(15,"D15","E14","O014",
              "10:08:00","10:12:00","10:10:00","1300"),
            d(16,"D16","E15","O015",
              "10:08:30","10:12:30","10:12:00","1400"),
            d(17,"D17","E16","O016",
              "10:12:40","10:13:00","10:12:30","1500")
        );
    }

    // Separately authorized reference snapshot, not from raw.
    static Map<String,Long> references() {
        return Map.ofEntries(
            Map.entry("E01",100L),
            Map.entry("E02",200L),
            Map.entry("E03",300L),
            Map.entry("E04",400L),
            Map.entry("E05",500L),
            Map.entry("E06",600L),
            Map.entry("E07",700L),
            Map.entry("E08",800L),
            Map.entry("E09",900L),
            Map.entry("E10",1000L),
            Map.entry("E11",1100L),
            Map.entry("E12",1200L),
            Map.entry("E13",1200L),
            Map.entry("E14",1300L),
            Map.entry("E15",1400L),
            Map.entry("E16",1500L)
        );
    }

    static Instant windowStart(Instant time) {
        long width=WINDOW.getSeconds();
        return Instant.ofEpochSecond(
            Math.floorDiv(time.getEpochSecond(),width)*width);
    }

    static boolean samePayload(Raw a, Raw b) {
        return Objects.equals(a.eventId(),b.eventId())
            && Objects.equals(a.orderId(),b.orderId())
            && Objects.equals(a.eventAt(),b.eventAt())
            && Objects.equals(a.amountRaw(),b.amountRaw());
    }

    static Result result(
        Raw r, Instant start, Long amount,
        Status status, String reason
    ) {
        return new Result(r,start,amount,status,reason);
    }

    static List<Result> classify(
        List<Raw> raw, Map<String,Long> references
    ) {
        List<Raw> input=new ArrayList<>(raw);
        input.sort(Comparator.comparingInt(Raw::seq));

        Set<Integer> seqs=new HashSet<>();
        Set<String> deliveries=new HashSet<>();
        Map<String,Raw> first=new HashMap<>();
        Set<String> conflicting=new HashSet<>();
        for (Raw r: input) {
            if (!seqs.add(r.seq())
                || !deliveries.add(r.deliveryId())) {
                throw new IllegalStateException(
                    "Physical delivery collision");
            }
            if (r.eventId()!=null) {
                Raw original=first.putIfAbsent(
                    r.eventId(),r);
                if (original!=null
                    && !samePayload(original,r)) {
                    conflicting.add(r.eventId());
                }
            }
        }

        List<Result> out=new ArrayList<>();
        Instant previousWm=null;
        for (Raw r: input) {
            Instant wm=r.watermarkBefore();
            if (wm==null) {
                throw new IllegalStateException(
                    "Missing watermark metadata");
            }
            if (previousWm!=null
                && wm.isBefore(previousWm)) {
                throw new IllegalStateException(
                    "WATERMARK_REGRESSION at "
                    + r.deliveryId());
            }
            previousWm=wm;

            Instant start=r.eventAt()==null
                ? null : windowStart(r.eventAt());

            if (r.eventId()==null
                || r.eventId().isBlank()
                || r.orderId()==null
                || !r.orderId().matches("O[0-9]{3}")) {
                out.add(result(r,start,null,
                    Status.HOLD_INVALID,"INVALID_IDENTITY"));
                continue;
            }

            if (conflicting.contains(r.eventId())) {
                out.add(result(r,start,null,
                    Status.HOLD_EVENT_CONFLICT,
                    "EVENT_ID_PAYLOAD_CONFLICT"));
                continue;
            }
            if (first.get(r.eventId())!=r) {
                out.add(result(r,start,null,
                    Status.SKIP_IDENTICAL_REPLAY,
                    "IDENTICAL_REPLAY"));
                continue;
            }

            if (r.eventAt()==null) {
                out.add(result(r,null,null,
                    Status.HOLD_INVALID,"MISSING_EVENT_TIME"));
                continue;
            }
            if (r.eventAt().isAfter(
                    r.processedAt().plus(MAX_FUTURE_SKEW))) {
                out.add(result(r,start,null,
                    Status.HOLD_INVALID,"FUTURE_EVENT_TIME"));
                continue;
            }
            if (r.amountRaw()==null
                || !r.amountRaw().matches("[0-9]{1,12}")) {
                out.add(result(r,start,null,
                    Status.HOLD_INVALID,"INVALID_AMOUNT_FORMAT"));
                continue;
            }
            long amount=Long.parseLong(r.amountRaw());
            if (amount<=0) {
                out.add(result(r,start,amount,
                    Status.HOLD_INVALID,"NON_POSITIVE_AMOUNT"));
                continue;
            }

            Long expected=references.get(r.eventId());
            if (expected==null) {
                out.add(result(r,start,amount,
                    Status.HOLD_EVIDENCE,"REFERENCE_NOT_FOUND"));
                continue;
            }
            if (amount!=expected.longValue()) {
                out.add(result(r,start,amount,
                    Status.HOLD_EVIDENCE,
                    "AMOUNT_REFERENCE_MISMATCH"));
                continue;
            }

            Instant end=start.plus(WINDOW);
            Instant cleanup=end.plus(LATENESS);
            if (!wm.isBefore(cleanup)) {
                out.add(result(r,start,amount,
                    Status.TOO_LATE,"TOO_LATE_AFTER_CLEANUP"));
            } else if (!wm.isBefore(end)) {
                out.add(result(r,start,amount,
                    Status.LATE_ACCEPTED,
                    "LATE_WITHIN_ALLOWED_LATENESS"));
            } else {
                out.add(result(r,start,amount,
                    Status.ON_TIME,"ELIGIBLE_ON_TIME"));
            }
        }
        return out;
    }

    static boolean accepted(Status s) {
        return s==Status.ON_TIME
            || s==Status.LATE_ACCEPTED;
    }

    static Map<Instant,Long> windowTotals(
        List<Result> results
    ) {
        Map<Instant,Long> sums=new TreeMap<>();
        for (Result r: results) {
            if (accepted(r.status())) {
                sums.merge(r.start(),r.amount(),
                    Math::addExact);
            }
        }
        return sums;
    }

    static void verify(List<Result> results) {
        EnumMap<Status,Integer> count=
            new EnumMap<>(Status.class);
        for (Result r: results) {
            count.merge(r.status(),1,Integer::sum);
        }
        if (results.size()!=17
            || count.getOrDefault(Status.ON_TIME,0)!=10
            || count.getOrDefault(Status.LATE_ACCEPTED,0)!=3
            || count.getOrDefault(Status.TOO_LATE,0)!=2
            || count.getOrDefault(Status.HOLD_INVALID,0)!=1
            || count.getOrDefault(
                Status.SKIP_IDENTICAL_REPLAY,0)!=1
            || count.getOrDefault(Status.HOLD_EVIDENCE,0)!=0
            || count.getOrDefault(
                Status.HOLD_EVENT_CONFLICT,0)!=0) {
            throw new IllegalStateException(
                "Disposition counts changed");
        }
        Map<Instant,Long> totals=windowTotals(results);
        if (totals.size()!=3
            || totals.get(at("10:00:00"))!=2900L
            || totals.get(at("10:05:00"))!=4100L
            || totals.get(at("10:10:00"))!=2600L) {
            throw new IllegalStateException(
                "Window golden totals failed");
        }
    }

    static final class Observer {
        final List<Instant> windows=List.of(
            at("10:00:00"),at("10:05:00"),at("10:10:00"));
        final Map<Instant,Long> sums=new TreeMap<>();
        final Map<Instant,Integer> revisions=new TreeMap<>();
        final Set<Instant> fired=new HashSet<>();
        final Set<Instant> cleaned=new HashSet<>();

        void watermark(Instant wm) {
            for (Instant start: windows) {
                Instant end=start.plus(WINDOW);
                if (!fired.contains(start)
                    && !wm.isBefore(end)) {
                    fired.add(start);
                    revisions.put(start,1);
                    System.out.printf(Locale.ROOT,
                        "INITIAL %s rev=1 sum=%d%n",
                        start,sums.getOrDefault(start,0L));
                }
                if (!cleaned.contains(start)
                    && !wm.isBefore(end.plus(LATENESS))) {
                    cleaned.add(start);
                    System.out.println("CLEANUP "+start);
                }
            }
        }

        void accept(Result r) {
            watermark(r.raw().watermarkBefore());
            if (!accepted(r.status())) return;
            sums.merge(r.start(),r.amount(),Math::addExact);
            if (r.status()==Status.LATE_ACCEPTED) {
                if (!fired.contains(r.start())) {
                    throw new IllegalStateException(
                        "Late event before initial emission");
                }
                int version=revisions.merge(
                    r.start(),1,Integer::sum);
                System.out.printf(Locale.ROOT,
                    "UPDATE %s rev=%d sum=%d%n",
                    r.start(),version,sums.get(r.start()));
            }
        }
    }

    public static void main(String[] args) {
        List<Raw> raw=sample();
        List<Result> results=classify(raw,references());
        verify(results);

        Observer observer=new Observer();
        for (Result r: results) {
            System.out.printf(Locale.ROOT,
                "%s %s -> %s (%s)%n",
                r.raw().deliveryId(),r.raw().eventId(),
                r.status(),r.reason());
            observer.accept(r);
        }

        // Control-only watermark signals after the last record.
        observer.watermark(at("10:15:00"));
        observer.watermark(at("10:17:00"));

        // Conflict test: change one replay payload, keep event ID.
        List<Raw> changed=new ArrayList<>(raw);
        for (int i=0; i<changed.size(); i++) {
            Raw r=changed.get(i);
            if ("D14".equals(r.deliveryId())) {
                changed.set(i,new Raw(
                    r.seq(),r.deliveryId(),r.eventId(),
                    r.orderId(),r.eventAt(),r.processedAt(),
                    r.watermarkBefore(),"550"));
            }
        }
        List<Result> conflicting=classify(
            changed,references());
        for (String id: List.of("D05","D14")) {
            Result r=conflicting.stream()
                .filter(x -> id.equals(x.raw().deliveryId()))
                .findFirst().orElseThrow();
            if (r.status()!=Status.HOLD_EVENT_CONFLICT) {
                throw new IllegalStateException(
                    "Conflict was not held: "+id);
            }
        }
        System.out.println(
            "Conflict: D05 and D14 HOLD_EVENT_CONFLICT");
        System.out.println("Golden tests PASS");
    }
}
~~~

### 18.2. Key Outputs

~~~text
INITIAL 2026-12-09T10:00:00Z rev=1 sum=1300
UPDATE  2026-12-09T10:00:00Z rev=2 sum=2000
UPDATE  2026-12-09T10:00:00Z rev=3 sum=2900
CLEANUP 2026-12-09T10:00:00Z

INITIAL 2026-12-09T10:05:00Z rev=1 sum=2800
UPDATE  2026-12-09T10:05:00Z rev=2 sum=4100
CLEANUP 2026-12-09T10:05:00Z

INITIAL 2026-12-09T10:10:00Z rev=1 sum=2600
CLEANUP 2026-12-09T10:10:00Z

Conflict: D05 and D14 HOLD_EVENT_CONFLICT
Golden tests PASS
~~~

The program also prints every row D01–D17 with its disposition; the snippet above extracts only the window output events and golden tests.

### 18.3. What the Illustrative Code Intentionally Does Not Claim

- `classify` sees the full snapshot to detect conflicts. In a real stream, a conflict can arrive **after the first record has already been published** and requires correction/retraction.
- `Observer.watermark` runs **before** the event carrying that `watermarkBefore` is applied. Thus W0 initial firing happens before D07, and W0 cleanup happens before D10.
- The Java code uses simulated snapshot metadata rather than sharing checkpoints with a source/broker.
- The code does not implement an outbox or external settlement, so it provides **no end-to-end exactly-once guarantee**.
- A real system requires separate retention for the event ID dedup ledger, window state, source offsets, and late side outputs.
- When using another engine, confirm API boundary behavior (millisecond resolution and equality operators) with golden tests rather than copying `wm>=end` from this example while ignoring actual engine semantics.
- If a correction changes a previously added amount, **subtract/retract** the old contribution and apply the approved record rather than just adding the new amount.

## 19. Implementation Architecture in a DATA_QUALITY Pipeline

### 19.1. Data and Decision Layers

~~~text
SOURCE + BROKER
  | raw event, event ID, source partition/offset
  v
INGESTION (raw immutable + timestamps)
  | strict parse, source identity, source evidence
  v
WATERMARK GENERATION / OPERATOR
  | watermark progress per partition, idle signal
  v
EVENT-TIME WINDOW ASSIGNMENT + DQ RULES
  | on-time, late, too-late, invalid, replay
  +--> ON_TIME / LATE_ACCEPTED
  |     | state update + changelog revision
  |     v
  |   MATERIALIZED WINDOW VIEW (provisional)
  |
  +--> TOO_LATE -> durable side output -> business review
  +--> HOLD_INVALID/EVIDENCE -> quarantine
  +--> REPLAY -> audit, no second effect
  +--> CONFLICT -> incident/correction
  |
  v
CHECKPOINT / RECONCILIATION
  | source offsets, event ledger, window state, versions
  v
PUBLICATION GATE
  | business evidence and critical rule checks
  +--> APPROVED -> consumer/report
  +--> HOLD -> exception workflow
~~~

### 19.2. Source Offsets and Watermarks Must Coexist Independently

A Kafka partition may have consumed up to offset 500 while its watermark is only at 10:10 due to slow records. Conversely, a fast watermark does not guarantee there are no gaps in source offsets during replay.

Monitor:

- Stream/partition offsets, checkpoint epochs, and lag.
- Source/broker expected messages/manifests.
- Watermark per partition, merged watermark, and idle state.
- Raw/event IDs, duplicates, conflicting payloads.
- Window firings/revisions, cleanup, and correction lineage.
- Quarantine/side outputs with delivery guarantees.
- Publication versions and data usage permissions.

Do not use a single `max_event_at` variable as both the source checkpoint and the watermark.

### 19.3. Merge/Split Policy When Correcting Too-Late Events

If D10 and D16 are later verified by the business as valid transactions that must be reported, you can:

1. Write verified correction events into a correction stream with source IDs and versions.
2. Identify affected windows and consumer snapshots.
3. Recompute state under the **exact policy version** or emit a restatement labeled with the new policy.
4. Use monotonic revisions and idempotent upsert/retraction downstream.
5. Preserve both the as-was-known report and the restated report.
6. Never silently rewrite D10/D16 as events that were originally ON_TIME.

A corrected report may differ from the illustrative **9,600** total; document the cause of the increase/decrease rather than calling the original stream policy "wrong" when it followed the approved contract.

### 19.4. When Reference Data Is Missing

If the stream is not permitted for use without a source of truth, `HOLD_EVIDENCE` must block publication. If provisional visualization is explicitly requested, provisional counts may be shown with **clear labeling and without marking accuracy as verified**.

Never use `COALESCE(missing_reference, amount_raw)` to claim reconciliation, as that uses data as evidence for itself.

## 20. Metrics, SLI/SLO, and Watermark Monitoring

### 20.1. Every Metric Must Specify Its Denominator

| SLI | Calculation | Purpose |
|---|---|---|
| `raw_delivery_count` | Physical deliveries | Volume |
| `unique_event_id_count` | Distinct event IDs by source | Replay profile |
| `on_time_window_count` | ON_TIME deliveries | Window initial load |
| `late_accepted_count` | Late accepted deliveries | Window churn |
| `too_late_rate` | TOO_LATE / valid unique evaluated events | Late policy health |
| `invalid_event_rate` | HOLD_INVALID / raw deliveries | Source validity |
| `evidence_hold_rate` | HOLD_EVIDENCE / raw deliveries | Reconciliation coverage |
| `dedup_skipped_rate` | Identical replays / raw deliveries | Duplicate suppression |
| `future_event_rate` | Events exceeding source clock-skew contract | Timestamp validity |
| `watermark_lag_seconds` | Observer clock − watermark | Event-time progress, requires clock context |
| `watermark_regression_count` | Watermark signals moving backward | Recovery/partition correctness |
| `watermark_spread_seconds` | Max−min across active partitions | Skew and idleness |
| `window_update_count` | Revisions emitted after initial | Downstream churn |
| `source_to_process_p95` | Process time − source event time | End-to-end timeliness |
| `broker_to_process_p95` | Process time − broker ingestion time | Consumer lag |
| `window_initial_latency` | First emission time − window end | Delay to initial result |
| `business_final_latency` | Approval time − window end | Final report SLA |
| `late_side_output_age_p95` | Age of unresolved TOO_LATE exceptions | Backlog remediation |
| `reconciliation_difference` | Window sums vs approved reference | Accuracy |
| `restatement_rate` | Windows with corrected revisions / published windows | Report stability |

**Avoid denominator confusion:** the dataset has 17 physical deliveries, 16 unique event IDs, and 13 accepted events. When reporting the TOO_LATE rate, state the population explicitly: for example, **2 out of 15 valid unique events with references**, after excluding invalid E12 (16−1=15). Never mix 2/17 with 2/15 and claim the system improved merely because the denominator changed.

### 20.2. Practice KPIs on the Dataset

| Metric | Value |
|---|---:|
| Raw physical deliveries | 17 |
| Distinct logical event IDs | 16 |
| ON_TIME | 10 |
| LATE_ACCEPTED | 3 |
| TOO_LATE | 2 |
| HOLD_INVALID | 1 |
| Identical replay skipped | 1 |
| Window accepted events | 13 |
| Accepted amount VND | 9,600 |
| Too-late side amount VND | 2,400 |
| W0 initial amount → last streaming revision | 1,300 → 2,900 |
| W1 initial amount → last streaming revision | 2,800 → 4,100 |
| W2 amount after watermark-only close | 2,600 |
| Business expected source event population | Unproven |

`13/16` is the accepted ratio over observed unique IDs, **not** source-wide completeness. Too-late D10/D16 may still be valid business data, and invalid D12 remains unresolved; handle these groups at the publication gate.

### 20.3. Example SLOs

A data product may define:

- 100% of window revisions carry source IDs, policy version, and an idempotent key.
- 100% of TOO_LATE events are persisted to a durable side output or evidenced exception.
- 0 missing/invalid timestamps are coerced into true event times without approval.
- 0 identical event ID replays add their amount a second time.
- 100% of watermark regressions are detected and investigated.
- 99% of accepted events are processed within the consumer-agreed source-to-processing SLO.
- 100% of critical source/reference errors block final business publication.
- P95 TOO_LATE backlog handling time does not exceed the owner-approved SLA.

These targets are **illustrative**, not universal defaults across industries. Tune them based on source behavior, latency distribution, CDE risk, volume, state budget, and recovery/traceability capabilities.

### 20.4. Distinguishing Fast-but-Incomplete vs. Slow-but-Complete

Reducing watermark lag from 5 minutes to 1 minute can emit initial results sooner while simultaneously increasing TOO_LATE events if the source frequently delivers late. A dashboard should always display **latency and completeness/late rates side by side**, rather than optimizing a single number.

## 21. Time Policy Governance and Versioning

### 21.1. Fields That Must Be Stored With a Window Result

~~~yaml
data_product: orders-stream
source_stream: orders-vn
source_snapshot_id: demo-source-v1
source_partition_set: example-partitions
window_type: tumbling
window_size: PT5M
timezone: UTC
window_boundary: "[start,end)"
watermark_policy_version: wm-demo-v1
watermark_origin: upstream-signal
allowed_lateness: PT2M
event_time_field: event_at
amount_unit: VND_INTEGER
dq_rule_version: dq-demo-v1
reference_snapshot_id: demo-verified-reference-v1
publication_policy_version: business-demo-v1
materialization_mode: revisioned-upsert
side_output_policy: durable-exception
~~~

Production must also log **window key, evaluation cutoff, source offsets, emitted revisions, checksums, actor/approval, processing cluster/job version**, and data access permissions.

### 21.2. Do Not Change Allowed Lateness and Pretend Data Improved

Increasing `L=2` to 10 minutes may pull previously TOO_LATE records into the aggregate. That is a **policy change**, not proof that the source started delivering more promptly.

Report:
- Before/after policies with versions and effective times.
- Number of events whose dispositions flipped and affected windows.
- Impact on state/memory/consumer churn.
- Changes in SLO latency and correction workload.
- Both as-published results and results restated under the same policy when comparing trends.

### 21.3. Never Reopen Cleaned-Up Windows by "Forcing the Watermark Backward"

If late records must be added to a report, use **versioned reprocessing or a correction path**, rather than rewriting past watermarks as if the past had never closed. This is especially critical when downstream settlement or audits require full traceability.

## 22. Common Engineering Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Grouping by processing time for business-event time reports | Transactions land in wrong periods | Group by `event_at` |
| Using `BETWEEN start AND end` for adjacent windows | Double-counts events on the exact boundary | Half-open `[start,end)` |
| Reading `max(event_at)` across the whole dataset to infer watermark-before | Peeks into the future, false lateness | Signal/arrival-ordered watermarks |
| Treating watermarks as proof of completeness | Misses very late events | Source manifest/offset reconciliation |
| Treating watermarks as source checkpoints | Loses/gaps source messages | Separate source offset ledger |
| Taking max watermark across partitions | Closes prematurely past slow partitions | Min of active watermarks per engine semantics |
| Marking an outaged partition idle without alerting | Masks missing source data | Liveness, offset, and idle SLIs |
| Watermark regressing after restart | Inconsistent window state/time logic | Regression detection, versioned restore |
| Letting future timestamps advance `maxSeen` | Closes batches of windows | Clock skew guard, quarantine |
| Admitting invalid events just because they are "on time" | Wrong aggregate despite valid timeline | Validity/accuracy gates first |
| Backfilling amount from reference into raw `oops` | Hides producer bugs, breaks lineage | Evidenced source correction |
| Failing to separate TOO_LATE from INVALID | Wrong root cause and owner | Distinct reason codes |
| Dropping TOO_LATE without saving | Impossible to restate or audit | Durable side output |
| Computing late rate over accepted subset | Cherry-picked denominator, artificially clean metric | Raw, unique, and eligible denominators |
| Treating allowed lateness as processing sleep minutes | Wrong triggers and SLAs | Watermark-driven window semantics |
| Treating initial emission as business final | Reports miss late records | Provisional/revision/approval lifecycle |
| Appending every revision and SUMming all rows | Multi-counts money | Keyed upsert/retract |
| Not preserving revision at the sink | Older event overwrites newer version | Monotonic version + idempotency |
| Deduplicating by order ID instead of event ID | Drops valid lifecycle events | Separate business vs. event identity |
| Deleting event-id ledger on window cleanup | Late retries cause duplicate side effects | Dedup TTL tied to replay contract |
| Choosing last-arrival-wins on event ID conflict | Corrupts business semantics | HOLD, source correction/retract |
| Using server timezone instead of business timezone | Misaligned daily windows | Contract timezone and UTC instants |
| Not testing equality precision at bounds | Wrong decisions at end/cleanup | Golden tests at exact boundaries |
| Monitoring only watermark lag | Misses lost sources or errors | Lag + counts + quality + idle metrics |
| Not versioning policies | Cannot compare reports over time | Policy registry, as-was-known/restated |
| Advancing checkpoints when side-output storage fails | Loses events needing investigation | Atomic/durable exception path |
| Promising end-to-end exactly-once from stateful operator alone | Duplicate external side effects | Transactions/outbox/idempotent sinks |

## 23. Runbook When Suspecting Lost, Duplicate, or Wrongly Closed Events

### 23.1. Investigate in Strict Order of Evidence

1. **Identify window, timezone, and versions:** data product, half-open bounds, rule version, watermark policy, allowed lateness.
2. **Identify source event IDs:** inspect raw pointer, partition/offset, source manifest, `event_at`, `ingested_at`, `processed_at`.
3. **Verify source coverage:** source offsets, producer liveness, idle partitions, and source outages.
4. **Inspect watermark history:** watermark before the event, merged watermark, watermark regressions, idle/resume transitions.
5. **Check boundary equality precisely:** had the watermark reached `window_end` or `window_end+L`?
6. **Classify the exact failure type:** TOO_LATE, INVALID_TIMESTAMP/AMOUNT, REPLAY, CONFLICT, REFERENCE_UNAVAILABLE, or mismatch.
7. **Cross-check reference:** use only the source of truth and verified snapshot; do not infer accuracy from raw data.
8. **Check deduplication:** was one event ID re-sent, or are these two distinct business events?
9. **Check window revisions:** were initial emission, late updates, and cleanup recorded? Is the sink taking the latest revision or summing all revisions?
10. **Check late side output:** are too-late records durably persisted with an owner and SLA?
11. **Reconcile metrics:** raw/unique/admitted/late/invalid counts, amounts, source reference, and consumer publications.
12. **Assess impact:** was a provisional report used, and are CDE/financial transactions involved?
13. **Select appropriate correction:** source correction, versioned replay, restatement, or approved policy change.
14. **Ensure idempotency:** verify event ID, source offset, and output revision before rewriting.
15. **Close with audit:** root cause, owner, source/policy versions, affected windows, new tests, and consumer notification.

### 23.2. Incident A — D09 Arrives Late and Is Missing From W0

D09 has event time 10:04:59, processing time 10:10:10, and `watermark_before` 10:06:30. Since W0 cleans up at 10:07, D09 is **LATE_ACCEPTED** and must raise W0 from 2,000 to 2,900.

If the dashboard shows only 2,000, check:
- Did the operator clean up state before 10:07?
- Did the pipeline confuse processing clock 10:10:10 with watermark 10:06:30?
- Did the sink receive revision 3 while the UI still reads revision 2?
- Did deduplication by order ID accidentally drop event E09?
- Did the update/retraction mechanism emit the wrong key?

Do not call D09 TOO_LATE just because processing time passed 10:07; the policy relies on the **watermark**, not the wall clock.

### 23.3. Incident B — D10 "Disappears"

D10 has a valid amount but arrived at watermark 10:07, making it TOO_LATE. It must appear in the **late side output**, even though it is excluded from W0's sum. The business owner decides whether to restate the report. Never delete raw data or add +1000 to W0 without provenance.

### 23.4. Incident C — Silent Partition Stalls the Watermark

If one partition stops emitting, the merged watermark can stall. Check source offset lag, liveness, assignment/epoch, and idle policy. Never treat idle as "received everything," and never use a faster partition's max watermark to prematurely close other windows.

### 23.5. Incident D — Future Timestamp Causes Watermark Jump

A raw event carries a 2027 event time while other events are in December 2026. If the generator uses `maxSeen` without filtering, the watermark can leap forward and close older windows early. Isolate anomalous timestamps, verify source clocks, perform versioned window restore/backfill, and add clock-skew tests.

## 24. Practice Exercises With Solutions

### Exercise A — Three Types of Time

E07 has `event_at` 10:04:00, `ingested_at` 10:07:58, and `processed_at` 10:08:00.

**Solution:** Event-to-processing = **4 minutes**, ingestion-to-processing = **2 seconds**. Event time assigns W0; ingestion/processing times measure latency and queue behavior.

### Exercise B — Event at Exactly 10:05

E03 has `event_at=10:05:00`. Which window does it belong to?

**Solution:** **W1 [10:05,10:10)**. W0 [10:00,10:05) excludes the right endpoint.

### Exercise C — Watermark Equal to Window End

D07 has `wm_before=10:05:00`, W0 end 10:05, and L=2 minutes.

**Solution:** **LATE_ACCEPTED**, because \(10{:}05\le W<10{:}07\). The initial result has emitted, and updates are still accepted.

### Exercise D — Watermark Equal to Cleanup

D10 has `wm_before` 10:07:00, W0 cleanup 10:07.

**Solution:** **TOO_LATE**, persist to durable side output and do not automatically add amount 1000 into W0.

### Exercise E — One Second Before Cleanup

An event for W0 has `watermark_before` 10:06:59.

**Solution:** **LATE_ACCEPTED**; at exactly 10:07:00 it is TOO_LATE per the lesson's convention. Equality checks are essential golden tests.

### Exercise F — Slow Processing Yet ON_TIME

D06 event 10:03:40, processed 10:07:30, watermark 10:03:00.

**Solution:** **ON_TIME** for the window because watermark < 10:05. The physical delay of **3 minutes 50 seconds** must still be tracked under SLOs.

### Exercise G — Initial W0 Sum

W0 receives on-time amounts 100, 200, 400, 600.

**Solution:** Initial W0 = **1,300 VND**.

### Exercise H — Two Late Revisions

After initial 1,300, D07 adds +700 and D09 adds +900.

**Solution:** W0 revision 2 **2,000**, revision 3 **2,900 VND**. Do not SUM all output revisions.

### Exercise I — Calculating W1 and W2

W1 on-time 300+500+800+1200, late 1300; W2 on-time 1100+1500.

**Solution:** W1 initial **2,800**, revised **4,100**. W2 **2,600**. Total across all three windows is **9,600 VND**.

### Exercise J — Raw Delivery Conservation

There are 10 ON_TIME, 3 LATE_ACCEPTED, 2 TOO_LATE, 1 HOLD_INVALID, 1 replay.

**Solution:** \(10+3+2+1+1=\mathbf{17}\). Unique event IDs = **16**, accepted logical events = **13**.

### Exercise K — Total TOO_LATE

D10 amount 1000 and D16 amount 1400.

**Solution:** **2,400 VND** in the late side output. Do not add it to accepted 9,600 without a business-approved restatement.

### Exercise L — Malformed Value in an Open Window

D12 event time 10:08:30, watermark 10:07:20, raw amount `oops`. The reference has expected amount 1200.

**Solution:** **HOLD_INVALID**. Do not fill 1200 into raw and treat it as validly sent; require a source correction or approved remediation.

### Exercise M — Identical Replay

D14 is a redelivery of E05, with the same order, event time, and amount as D05.

**Solution:** **SKIP_IDENTICAL_REPLAY**; adding another 500 would make W1 wrong. Deduplicate by source+event ID and payload equality.

### Exercise N — Conflict With Same Event ID

D14 is still E05, but the amount changes from 500 to 550.

**Solution:** **HOLD_EVENT_CONFLICT** for the whole group in snapshot evaluation. In an online stream, if D05 was already published, raise an incident and perform correction/retraction rather than picking the last-arriving record.

### Exercise O — Merged Watermark

Partition A watermark 10:12, B watermark 10:04, and both are active.

**Solution:** By the standard min rule, merged watermark is **10:04**. Do not take max 10:12 because B may still deliver older events.

### Exercise P — Idle Partition

B has been silent for 20 minutes, but the source has not confirmed end-of-events.

**Solution:** May be marked idle per policy so processing is not blocked, but **do not** treat the source as complete. Track source offset/liveness, resume lateness, and source outages separately.

### Exercise Q — Future Timestamp

A producer sends `event_at` in 2027 while other records are on 2026-12-09.

**Solution:** Check max future skew and the source contract before letting it enter the `maxSeen` watermark. If exceeded, **HOLD_FUTURE_TIMESTAMP** and retain raw; do not silently rewrite it to processing time.

### Exercise R — Changing Allowed Lateness

Increasing L from 2 to 10 minutes turns some TOO_LATE events into LATE_ACCEPTED under a replay with the new policy.

**Solution:** This is a **policy change**, not proof of a faster source. Record policy version/effective time, state cost, decision flips, and both as-was-known and restated results.

### Exercise S — Summing All Window Revisions

W0 audit rows have revision sums 1300, 2000, 2900. A query runs `SUM(amount_sum)` across all three rows.

**Solution:** Returns **6,200**, wrong because it sums three revisions of one window. Current result must select the latest revision **2,900** or use retraction/upsert.

### Exercise T — Offset Advanced, Watermark Not Yet Reached

D17 has been processed, `wm_before` 10:12:30, W2 end 10:15.

**Solution:** Source checkpoint/offset may have reached D17, but W2 **has not yet emitted its initial result**. A watermark signal reaching 10:15 is required before closing W2.

### Exercise U — Denominator for TOO_LATE Rate

There are 16 unique observed event IDs, one invalid E12, and two TOO_LATE.

**Solution:** If the denominator is **valid unique evidenced events**, it is **15**, giving rate=**2/15≈13.33%**. Over physical deliveries, 2/17≈11.76%, which is a **different definition**. Never cross-compare rates when denominators change.

### Exercise V — Fast Watermark With Missing Source Data

A dashboard shows low watermark lag, yet one source partition has an outage and no expected manifest exists.

**Solution:** Cannot claim 100% Completeness. Watermark progress does not replace source health, offset tracking, and reconciliation. Return UNKNOWN/INSUFFICIENT_EVIDENCE per policy.

## 25. Golden Tests and Production Checklist

### 25.1. Regression Test Suite

| Test | Condition | Expected Result |
|---|---|---|
| Window end equality | Event 10:05:00 | Belongs to W1 |
| WM before end | W0 WM 10:04:59 | ON_TIME |
| WM equal to end | W0 WM 10:05:00 | LATE_ACCEPTED |
| WM before cleanup | W0 WM 10:06:59 | LATE_ACCEPTED |
| WM equal to cleanup | W0 WM 10:07:00 | TOO_LATE |
| WM W1 end | W1 WM 10:10:00 | LATE_ACCEPTED |
| WM W1 cleanup | W1 WM 10:12:00 | TOO_LATE |
| D06 delay | Process 10:07:30, WM 10:03 | ON_TIME |
| D09 accepted late | WM 10:06:30 | W0 LATE_ACCEPTED |
| D12 invalid | `oops` | HOLD_INVALID |
| D14 identical | E05 same payload | SKIP, no +500 |
| D14 conflicting | E05 changed amount 550 | HOLD conflict |
| Raw count | 17 physical deliveries | 10+3+2+1+1 |
| Unique logical IDs | Duplicate E05 | 16 |
| Accepted count | 10 on-time+3 late | 13 |
| W0 initial | 100+200+400+600 | 1300 |
| W0 updated | +700,+900 | 2000 then 2900 |
| W1 initial/final | 2800,+1300 | 4100 |
| W2 | 1100+1500 | 2600 |
| Total accepted | Three windows | 9600 |
| Total TOO_LATE | D10+D16 | 2400 |
| WM monotone | 17 watermark-before values | No regression |
| WM regression injection | Decrease D15 watermark | Evaluator stops/holds |
| Future event | EventAt far ahead of process time | HOLD_FUTURE_TIMESTAMP |
| Missing event time | NULL | HOLD_INVALID |
| Invalid raw time | `2026-13-40` | Parsing quarantine |
| Reference missing | Valid event, no source reference | HOLD_EVIDENCE |
| Reference outage | Query 503 | ERROR_EVALUATING |
| Two active partitions | A 10:12 B 10:04 | Merged 10:04 |
| Idle partition resume | Old event after resume | Late side output/correction policy |
| WM-only W2 close | WM 10:15 | Initial W2=2600 |
| WM-only W2 cleanup | WM 10:17 | Cleanup |
| Source checkpoint | D17 consumed | Does not imply W2 closed |
| Same snapshot replay | Same watermark & rule version | Same decisions/sums |
| Changelog revision | W0 rev 1,2,3 | Latest 2900, not 6200 |
| Late restatement | Approved correction | New version and audit |
| Partition offset vector | Multiple partitions | Per-partition positions |
| Side output outage | Cannot persist late event | No silent loss |
| Restart | Restore state, offsets, WM | No duplicate effect |

### 25.2. Deployment Checklist

- [ ] Event/ingestion/processing/source-commit timestamps have clear semantics and origins.
- [ ] Strict event timestamp parsing, timezone contract, and clock skew guards.
- [ ] Source event ID and business order ID separated; event dedup has version/TTL.
- [ ] Window type, size, timezone, boundary `[start,end)` are versioned.
- [ ] Watermark generator/signal has source, partition, epoch, and policy version.
- [ ] Do not compute watermark-before from the max event time of the whole file.
- [ ] Bounded out-of-orderness and allowed lateness are defined separately.
- [ ] Boundary operators tested at exact end and cleanup.
- [ ] Watermark does not regress; regression alerts and recovery path exist.
- [ ] Per-partition/idle watermarks and source liveness monitored separately.
- [ ] Future timestamps cannot jump the watermark ahead.
- [ ] Invalid timestamps are not coerced to processing time and labeled event time.
- [ ] ON_TIME/LATE_ACCEPTED/TOO_LATE have distinct dispositions and reason codes.
- [ ] HOLD_INVALID, HOLD_EVIDENCE, ERROR_EVALUATING, REPLAY, CONFLICT are not mixed into TOO_LATE.
- [ ] Side outputs and quarantine are durably persisted with owner/SLA/correction path.
- [ ] Window state TTL differs from source-event dedup ledger TTL.
- [ ] Initial/update/cleanup are represented with keyed revisions/upsert/retraction.
- [ ] Consumers do not SUM multiple revisions of the same window.
- [ ] Checkpoints/source offsets differ from event-time watermark; atomicity/idempotent sinks exist.
- [ ] Source expected universe and manifest are independently verified.
- [ ] Watermark progress is not treated as proof of completeness.
- [ ] Financial/CDE publications enforce hard gates and source/reference evidence.
- [ ] Corrections retain as-was-known and restated results alongside policy version.
- [ ] Dashboards track latency, late/invalid rates, source coverage, and watermark skew together.
- [ ] SLIs include numerator/denominator/grain, severity, sample size, cutoff, and owner.
- [ ] Golden tests include D03/D07/D10/D15/D16 at exact boundaries.
- [ ] Event replay, conflict, source outage, idle/resume, and restart tested.
- [ ] Runbooks and retention/backfill exist for cleaned-up windows.
- [ ] Controls cover all six dimensions: **completeness, validity, accuracy, consistency, uniqueness, timeliness**.

## Takeaways

- **Event time selects the business window, processing time measures pipeline execution, and watermarks govern emission/update timing.** The three must not be conflated.
- **Watermarks do not prove the source has finished delivering.** Separate offsets/manifests and reconciliation are required.
- For W0 `[10:00,10:05)` and L=2 minutes: WM < 10:05 is ON_TIME; 10:05 ≤ WM < 10:07 is LATE_ACCEPTED; WM ≥ 10:07 is TOO_LATE under the lesson's convention.
- Across 17 deliveries: **10 ON_TIME, 3 LATE_ACCEPTED, 2 TOO_LATE, 1 HOLD_INVALID, 1 replay**; 13 event contributions yield totals **W0=2,900, W1=4,100, W2=2,600 VND**, summing to **9,600 VND**. Two TOO_LATE amounts totaling **2,400 VND** must be stored in the late side output.
- **Do not sum multiple revisions of the same window, do not double-count event replays, and never fabricate missing-evidence amounts.** Preserve lineage, watermark history, policy versions, source evidence, and correction paths.
- A trustworthy streaming **DATA_QUALITY** pipeline enforces window correctness, uniqueness, validity, accuracy, completeness, timeliness, checkpoints, and risk-appropriate publication gates.
