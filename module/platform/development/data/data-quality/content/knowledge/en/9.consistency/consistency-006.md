# Temporal Consistency and Business Event Sequencing

In a **DATA_QUALITY** pipeline, rows can be properly formatted, non-NULL, and have unique keys yet still form an **implausible history**. For example, an order may be recorded as **SHIPPED before PAID**, revert from **DELIVERED back to CREATED**, or event sequence 3 may appear in the warehouse before sequence 2. These cases have different root causes: business sequence violations, skewed clocks, missing source events, or simply **out-of-order arrival**.

This lesson in the **Consistency** chapter guides checking two relationship layers: **business state sequencing** and **temporal consistency of events**. Learners will identify trustworthy ordering, model entity lifecycles, distinguish `event_at` from `ingested_at`, handle late and duplicate events, compute quality metrics, write **PostgreSQL/Java 17** examples, and design pipeline monitoring without jumping to wrong conclusions merely because arrival order differs from occurrence order.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **business order**, **event time**, **ingestion time**, and **processing time**.
2. Build a **state machine** specifying permitted transitions, initial/terminal states, and valid exceptions.
3. Check **event ordering, timestamp monotonicity, sequence gaps, duplicate events, and cross-source temporal relationships**.
4. Explain why **out-of-order arrival** is not automatically a data consistency defect.
5. Score **PASS / FAIL / UNKNOWN / NOT_APPLICABLE** based on history completeness, order trustworthiness, and evaluation milestone.
6. Use **PostgreSQL** with `LAG`, `COUNT ... FILTER`, and transition rules; implement equivalent checks in **Java 17**.
7. Establish watermark policies, grace periods, result versioning, and incident handling for monitoring.

## 2. What Is Temporal Consistency?

**Consistency** evaluates whether values or events obey **mutually non-contradictory relationships** within the same context. For historical data, relationships often depend on time.

| Check | Question | Example |
|---|---|---|
| **Sequential states** | Is transitioning from the previous state to the next permitted? | `PAID → SHIPPED` is valid; `CREATED → DELIVERED` is invalid in the sample flow |
| **Causal ordering** | Did the dependent event occur after its prerequisite? | Delivery completion must follow carrier handover |
| **Time monotonicity** | Do timestamps advance along a trustworthy order? | `event_at(seq=3) < event_at(seq=2)` needs investigation |
| **Order completeness** | Are sequences missing or duplicated within a numbered stream? | Seq 1 and 3 exist without seq 2 |
| **Cross-source consistency** | Do sources describe the same event at the same effective time? | Order service reports PAID while payment service reports FAILED at the same aligned snapshot |
| **Long-lived constraint preservation** | Does the entity progress validly across time? | A CANCELLED order cannot become SHIPPED without a contract-approved reinstatement event |

Not all checks above belong to one single metric. **Missing events** may be a **completeness** issue; **late arrival** is **timeliness**; **duplicate `event_id`** is **uniqueness**; **implausible states or timestamps relative to other events** are **consistency** checks. They are related yet must be measured separately to avoid attributing failures to the wrong cause.

**Valid sequence does not prove ground truth:** a logically valid `CREATED → PAID → SHIPPED` chain can still record the wrong payment amount, recipient address, or real-world timestamp. Assessing **accuracy** still requires authoritative evidence.

## 3. Four Timestamps and One Business Order

An event streaming system commonly has:

| Field | Meaning | Should It Be Used to Infer Business Order? |
|---|---|---|
| `event_at` | Time the business event was recorded as occurring | Can be used if the source clock is reliable, sufficiently granular, and semantically aligned |
| `ingested_at` | Time the system received/ingested the event | **No** by default; events can arrive out of order |
| `processed_at` | Time a processing step ran or persisted results | No; depends on load, retries, backfills |
| `effective_at` | Time a state or policy **takes effect** | Crucial for historical state and bitemporal references |
| `event_seq` / `entity_version` | Sequence number issued by an **authoritative** source per entity | Usually best for reconstructing order **if** uniqueness, continuity, and semantics are confirmed |

**Arrival order differs from business occurrence order.** If `event_seq=3` arrives at 09:07 while `event_seq=2` arrives at 09:10, event 3 appears in the warehouse before event 2. From that alone, you **cannot conclude** business events occurred backwards.

Not every `event_seq` is trustworthy. A Kafka partition offset reflects **message order within that partition**, not necessarily the order's lifecycle sequence; when the same entity spans multiple partitions, global ordering cannot be inferred. The sequence in the following illustration is **a per-`order_id` sequence managed by the producer**, not a Kafka offset.

### 3.1. When Two Events Share the Same Timestamp

Two events with equal `event_at` are not necessarily duplicates or erroneous: a source may record only second-level precision while two actions happen within the same second. If the contract requires **non-decreasing** timestamps, use `current_event_at >= previous_event_at`. If it requires **strictly increasing**, use `>`, after proving timestamp resolution supports it.

Do not run `ORDER BY event_at` and blindly apply a state machine when timestamps tie or source clocks skew. You need a **business-meaningful tie-breaker**; lacking one, ordering conclusions may be **UNKNOWN**.

## 4. Modeling Processes with a State Machine

Suppose a **simplified order lifecycle** is agreed as follows:

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PAID: confirm payment
    PAID --> SHIPPED: hand over to carrier
    SHIPPED --> DELIVERED: delivery succeeded
    DELIVERED --> [*]
~~~

State transition table:

| Previous State | Allowed Next State | Some Invalid Transitions Under Sample Flow |
|---|---|---|
| **CREATED** | PAID | SHIPPED, DELIVERED |
| **PAID** | SHIPPED | CREATED, DELIVERED |
| **SHIPPED** | DELIVERED | PAID, CREATED |
| **DELIVERED** | No subsequent state in this model | Reverting to any state |

**This is a learning model**, not a universal e-commerce rule. Real systems may permit `CREATED → CANCELLED`, `PAID → REFUNDED`, split shipments, returns, order reopening, or manual corrections. If the business includes those branches, the rule catalog must clearly document **order type, sales channel, workflow version, effective period, and exception conditions**.

### 4.1. Conditions on the First Event

If a source commits to storing the **full lifecycle** from order creation, the first event of every order must be **CREATED** with `event_seq=1`. However, if the warehouse only receives data once orders are **PAID**, the first observed event can validly be PAID per contract. Therefore:

- **Full-history contract:** missing CREATED or initial sequence not equal to 1 is a candidate completeness/ordering defect.
- **Partial-history contract:** insufficient evidence to validate transitions prior to the start boundary; corresponding outcome is UNKNOWN or NOT_APPLICABLE.
- **Migration/backfill:** record the initialization milestone and any pre-loaded historical sources.

Never apply a "must start at CREATED" rule to every source without an agreement.

### 4.2. Idempotency and Repeated Transitions

A system may emit the PAID event again with the **same `event_id`** under *at-least-once delivery*. Two messages sharing an `event_id` **may be one redelivered event**; deduplicate per contract before running state-machine checks. Conversely, two PAID events with **different `event_id`s** may be a business duplicate or two distinct payment attempts; check `payment_attempt_id` and rules. Never assume all repeated states are either bugs or valid.

## 5. Temporal Consistency Check Contract

Example of a **rule contract** for the `order_events` stream:

| Component | Illustrative Definition |
|---|---|
| `rule_id / version` | `dq.orders.temporal_sequence.v1` |
| **Objective** | Detect state transitions or timestamps regressing against business order |
| **Entity / grain** | One order event; sequence **per `order_id`** |
| **Applicable set** | Records with valid schema belonging to workflow v1 |
| **Canonical ordering** | `event_seq` issued by order service, incrementing by 1 starting at 1 |
| **State rule** | `CREATED→PAID`, `PAID→SHIPPED`, `SHIPPED→DELIVERED` |
| **Time rule** | `event_at` **non-decreasing** across consecutive events by sequence |
| **Null / gap policy** | Missing sequence/timestamp or unresolved gaps → UNKNOWN for dependent checks |
| **Duplicate policy** | Retry records with identical `event_id` identified and deduplicated per policy before scoring |
| **Evaluated at** | Snapshot/locked by watermark and versioned `evaluated_at` |
| **Output** | Transition PASS/FAIL/UNKNOWN, gap count, temporal regression count, arrival inversion count |
| **Owner / action** | Order process owner confirms state machine; pipeline team handles out-of-order and missing events |

**Trustworthy ordering is a prerequisite.** If there is no sequence and only `ingested_at`, do not score state transitions by arrival order. You may tentatively sort by event time while disclosing clock assumptions and ties; when ordering evidence is absent, return UNKNOWN.

## 6. Separating Three Checks to Avoid Misattributing Blame

Suppose the system receives events for the same order:

- CREATED: `event_seq=1`, `event_at=09:00`.
- PAID: `event_seq=2`, `event_at=09:04`, **received at 09:10**.
- SHIPPED: `event_seq=3`, `event_at=09:06`, **received at 09:07**.

| Check | Result | Reason |
|---|---|---|
| **State transition** | PASS | CREATED → PAID → SHIPPED follows workflow |
| **Event-time monotonicity** | PASS | 09:00 ≤ 09:04 ≤ 09:06 |
| **Arrival-order inversion** | Inversion signal present | `seq=3` arrived before `seq=2` |
| **Timeliness** | Requires separate SLA rule | PAID took 6 minutes to arrive; fails only if exceeding its SLA |

If a program scans events by `ingested_at` and concludes CREATED → SHIPPED is a business error, it **confused arrival order with business order**. The fix is evaluating by sequence after the window closes, or using **buffered/watermarked** processing.

If SHIPPED has `event_at=08:59` yet follows CREATED at 09:00 by sequence, then there is a **contradiction between timestamp and trustworthy order**. Causes may be clock skew, differing timestamp semantics, or producer sequence-assignment bugs; investigate rather than editing timestamps.

## 7. Sample Dataset: Four Orders, Twelve Events

To allow manual and code verification, consider 12 events on **2026-12-09**, timezone **Asia/Ho_Chi_Minh (UTC+07)**. Each `order_id` has a sequence starting at 1, incrementing by 1 without duplicates. All events were ingested before the evaluation time **2026-12-10 02:00+07**.

| ID | order_id | seq | state | event_at (09/12) | ingested_at (09/12) |
|---|---|---:|---|---|---|
| A1 | O101 | 1 | CREATED | 09:00 | 09:01 |
| A2 | O101 | 2 | PAID | 09:05 | 09:06 |
| A3 | O101 | 3 | SHIPPED | 10:00 | 10:01 |
| A4 | O101 | 4 | DELIVERED | 11:00 | 11:02 |
| B1 | O102 | 1 | CREATED | 09:00 | 09:01 |
| B2 | O102 | 2 | SHIPPED | 09:10 | 09:11 |
| B3 | O102 | 3 | PAID | 09:12 | 09:13 |
| C1 | O103 | 1 | CREATED | 09:00 | 09:01 |
| C2 | O103 | 2 | PAID | 09:04 | **09:10** |
| C3 | O103 | 3 | SHIPPED | 09:06 | **09:07** |
| D1 | O104 | 1 | CREATED | 09:00 | 09:01 |
| D2 | O104 | 2 | PAID | **08:59** | 09:02 |

### 7.1. Reading Results per Order

- **O101:** three valid state transitions; non-decreasing timestamps. **3/3** consecutive pairs pass both rules.
- **O102:** CREATED → SHIPPED and SHIPPED → PAID are **disallowed** in the sample workflow; both pairs still have non-decreasing timestamps. **0/2** pairs pass combined.
- **O103:** both transitions and timestamps are valid per `seq`; `C3` merely arrived at the pipeline **before** `C2`. This is **arrival-order inversion**, not a state/time error in canonical history. **2/2** pairs pass combined.
- **O104:** CREATED → PAID has a valid state transition, yet `event_at` of PAID is **08:59**, earlier than CREATED **09:00** despite seq=2. **0/1** pairs pass combined; investigate clocks/semantics.

### 7.2. Check Results by Event Pair

Each order's initial event **has no predecessor**: exclude it from the **transition-pair** denominator, while validating first-event conditions separately.

| Order | Seq Pair | State Transition | Event Time Non-Decreasing? | Arrival Inverted? | Pair Passes Both? |
|---|---|---|---|---|---|
| O101 | 1→2 | PASS | PASS | No | PASS |
| O101 | 2→3 | PASS | PASS | No | PASS |
| O101 | 3→4 | PASS | PASS | No | PASS |
| O102 | 1→2 | **FAIL** | PASS | No | FAIL |
| O102 | 2→3 | **FAIL** | PASS | No | FAIL |
| O103 | 1→2 | PASS | PASS | No | PASS |
| O103 | 2→3 | PASS | PASS | **Yes** | PASS |
| O104 | 1→2 | PASS | **FAIL** | No | FAIL |

Summary:

| Metric | Numerator | Denominator | Result |
|---|---:|---:|---:|
| **State transition pass rate** | 6 | 8 | **75.00%** |
| **Event-time monotonicity pass rate** | 7 | 8 | **87.50%** |
| **Combined temporal consistency pass rate** (both PASS) | 5 | 8 | **62.50%** |
| **Arrival inversion count** | 1 | 8 pairs | **1 pair** (not a business defect by default) |
| **First-event CREATED coverage** | 4 | 4 orders | **100%** |

**Never average 75% and 87.5% to compute a combined rate**: failures can overlap. Score **each pair** and count pairs satisfying both conditions accurately. The combined rate here is **5/8 = 62.50%**.

The unit of measurement matters too: the table measures **consecutive event pairs**, not the percentage of fully valid orders. If measuring the rate of orders where **every** transition and timestamp passes, only **O101 and O103** qualify, i.e., **2/4 = 50%**. The two percentages answer different business questions.

## 8. PostgreSQL Practice: Checking Ordering and States

The example uses **PostgreSQL**, with explicit-offset `timestamptz`. The query assumes source data has already been:

1. Validated for structure and state enums.
2. Deduplicated for verified retries sharing `event_id`.
3. Checked so `event_seq` is **unique per `order_id`** before applying window functions.
4. Confirmed that `event_seq` is the producer-committed canonical order.

If any prerequisite fails, route affected pairs to **UNKNOWN** or investigation rather than trusting the sample SQL output as final truth.

~~~sql
WITH events (
    event_id, order_id, event_seq, state, event_at, ingested_at
) AS (
    VALUES
        ('A1','O101',1,'CREATED',
         TIMESTAMPTZ '2026-12-09 09:00+07', TIMESTAMPTZ '2026-12-09 09:01+07'),
        ('A2','O101',2,'PAID',
         TIMESTAMPTZ '2026-12-09 09:05+07', TIMESTAMPTZ '2026-12-09 09:06+07'),
        ('A3','O101',3,'SHIPPED',
         TIMESTAMPTZ '2026-12-09 10:00+07', TIMESTAMPTZ '2026-12-09 10:01+07'),
        ('A4','O101',4,'DELIVERED',
         TIMESTAMPTZ '2026-12-09 11:00+07', TIMESTAMPTZ '2026-12-09 11:02+07'),

        ('B1','O102',1,'CREATED',
         TIMESTAMPTZ '2026-12-09 09:00+07', TIMESTAMPTZ '2026-12-09 09:01+07'),
        ('B2','O102',2,'SHIPPED',
         TIMESTAMPTZ '2026-12-09 09:10+07', TIMESTAMPTZ '2026-12-09 09:11+07'),
        ('B3','O102',3,'PAID',
         TIMESTAMPTZ '2026-12-09 09:12+07', TIMESTAMPTZ '2026-12-09 09:13+07'),

        ('C1','O103',1,'CREATED',
         TIMESTAMPTZ '2026-12-09 09:00+07', TIMESTAMPTZ '2026-12-09 09:01+07'),
        ('C2','O103',2,'PAID',
         TIMESTAMPTZ '2026-12-09 09:04+07', TIMESTAMPTZ '2026-12-09 09:10+07'),
        ('C3','O103',3,'SHIPPED',
         TIMESTAMPTZ '2026-12-09 09:06+07', TIMESTAMPTZ '2026-12-09 09:07+07'),

        ('D1','O104',1,'CREATED',
         TIMESTAMPTZ '2026-12-09 09:00+07', TIMESTAMPTZ '2026-12-09 09:01+07'),
        ('D2','O104',2,'PAID',
         TIMESTAMPTZ '2026-12-09 08:59+07', TIMESTAMPTZ '2026-12-09 09:02+07')
),
ordered AS (
    SELECT
        *,
        LAG(event_seq)   OVER w AS previous_seq,
        LAG(state)       OVER w AS previous_state,
        LAG(event_at)    OVER w AS previous_event_at,
        LAG(ingested_at) OVER w AS previous_ingested_at
    FROM events
    WINDOW w AS (PARTITION BY order_id ORDER BY event_seq)
),
checks AS (
    SELECT
        event_id, order_id, event_seq, state,
        previous_seq, previous_state,
        CASE
            WHEN previous_seq IS NULL THEN NULL
            WHEN event_seq <> previous_seq + 1 THEN NULL
            WHEN (previous_state = 'CREATED' AND state = 'PAID')
              OR (previous_state = 'PAID' AND state = 'SHIPPED')
              OR (previous_state = 'SHIPPED' AND state = 'DELIVERED')
                THEN TRUE
            ELSE FALSE
        END AS state_ok,
        CASE
            WHEN previous_seq IS NULL THEN NULL
            WHEN event_seq <> previous_seq + 1
              OR previous_event_at IS NULL OR event_at IS NULL
                THEN NULL
            ELSE event_at >= previous_event_at
        END AS time_ok,
        CASE
            WHEN previous_seq IS NULL THEN NULL
            WHEN event_seq <> previous_seq + 1
              OR previous_ingested_at IS NULL OR ingested_at IS NULL
                THEN NULL
            ELSE ingested_at < previous_ingested_at
        END AS arrival_inverted
    FROM ordered
)
SELECT
    order_id, event_seq, previous_state, state,
    state_ok, time_ok, arrival_inverted,
    CASE
        WHEN previous_seq IS NULL THEN 'NOT_APPLICABLE'
        WHEN state_ok IS NULL OR time_ok IS NULL THEN 'UNKNOWN'
        WHEN state_ok AND time_ok THEN 'PASS'
        ELSE 'FAIL'
    END AS combined_outcome
FROM checks
ORDER BY order_id, event_seq;
~~~

The first rows of each order have `previous_seq IS NULL`, so their transition result is **NOT_APPLICABLE**, not PASS. Remaining rows produce:

| order_id | event_seq | state_ok | time_ok | arrival_inverted | combined_outcome |
|---|---:|---|---|---|---|
| O101 | 2 | true | true | false | PASS |
| O101 | 3 | true | true | false | PASS |
| O101 | 4 | true | true | false | PASS |
| O102 | 2 | false | true | false | FAIL |
| O102 | 3 | false | true | false | FAIL |
| O103 | 2 | true | true | false | PASS |
| O103 | 3 | true | true | **true** | PASS |
| O104 | 2 | true | **false** | false | FAIL |

### 8.1. Aggregating Denominators and Rates

Keep the CTEs through `checks`, then replace the final `SELECT` with:

~~~sql
SELECT
    COUNT(*) AS all_events,
    COUNT(*) FILTER (WHERE previous_seq IS NOT NULL) AS transition_candidates,
    COUNT(*) FILTER (WHERE state_ok IS NOT NULL) AS state_eligible,
    COUNT(*) FILTER (WHERE state_ok IS TRUE) AS state_passed,
    COUNT(*) FILTER (WHERE time_ok IS NOT NULL) AS time_eligible,
    COUNT(*) FILTER (WHERE time_ok IS TRUE) AS time_passed,
    COUNT(*) FILTER (
        WHERE state_ok IS NOT NULL AND time_ok IS NOT NULL
    ) AS combined_eligible,
    COUNT(*) FILTER (
        WHERE state_ok IS TRUE AND time_ok IS TRUE
    ) AS combined_passed,
    COUNT(*) FILTER (
        WHERE arrival_inverted IS TRUE
    ) AS arrival_inversions,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE state_ok IS TRUE AND time_ok IS TRUE
        ) / NULLIF(COUNT(*) FILTER (
            WHERE state_ok IS NOT NULL AND time_ok IS NOT NULL
        ), 0), 2
    ) AS combined_pass_pct
FROM checks;
~~~

Expected output: `all_events=12`, `transition_candidates=8`, `state_eligible=8`, `state_passed=6`, `time_eligible=8`, `time_passed=7`, `combined_eligible=8`, `combined_passed=5`, `arrival_inversions=1`, `combined_pass_pct=62.50`.

**Important:** the timestamp check does not by itself state which event is wrong; it states **the sequence and timestamp pair contradicts** the contract. When investigating O104, check the generating host's clock, parse timezone, whether `event_at` truly means business occurrence time versus log write time, and sequence assignment.

### 8.2. Checking Duplicate and Missing Sequences Before Using LAG

If `event_seq` is duplicated within the same `order_id`, `ORDER BY event_seq` fails to produce a unique ordering. Run a dedicated check:

~~~sql
-- Replace "order_events" with your normalized snapshot source table.
SELECT
    order_id, event_seq, COUNT(*) AS occurrences
FROM order_events
GROUP BY order_id, event_seq
HAVING COUNT(*) > 1;
~~~

These are **duplicate sequence candidates**; distinguish harmless retries sharing `event_id` from two distinct events wrongly assigned the same sequence number.

To find sequence gaps in retry-deduplicated data with unique sequences:

~~~sql
WITH seq AS (
    SELECT
        order_id, event_seq,
        LAG(event_seq) OVER (
            PARTITION BY order_id ORDER BY event_seq
        ) AS prev_seq
    FROM order_events
)
SELECT
    order_id, prev_seq + 1 AS first_missing_seq,
    event_seq - 1 AS last_missing_seq
FROM seq
WHERE prev_seq IS NOT NULL
  AND event_seq > prev_seq + 1;
~~~

An unobserved `seq=2..4` range may stem from late or lost events, **not yet** proof of a broken workflow. Comparing `seq=1` and `seq=5` as adjacent events easily triggers false state-transition failures. When a gap is detected, mark dependent results UNKNOWN while tracking **sequence completeness** separately.

Beyond internal gaps, verify **expected first sequence** and **expected final sequence** when the source provides a contract. If only seq 1, 2, 3 arrived while seq 4 is still missing, internal gap checks **will miss** seq 4; you need manifests, watermarks, checkpoints, or stream-close signals.

## 9. Java 17 Practice: Reconstructing Canonical Order Without Trusting Arrival Order

The Java 17 code below uses the same 12 events from Section 7. Even though the list puts `C3` before `C2` to simulate out-of-order arrival, the program **sorts by source-confirmed `event_seq`** before evaluating state and time. It also counts pairs whose `ingested_at` is inverted relative to sequence order.

~~~java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class TemporalConsistencyExample {
    enum State { CREATED, PAID, SHIPPED, DELIVERED }
    record Event(
        String id, String orderId, int seq, State state,
        Instant eventAt, Instant ingestedAt
    ) {}

    static Instant at(String localWithOffset) {
        return OffsetDateTime.parse(localWithOffset).toInstant();
    }

    static Event event(
            String id, String orderId, int seq, State state,
            String eventTime, String ingestedTime) {
        return new Event(
            id, orderId, seq, state,
            at(eventTime), at(ingestedTime));
    }

    static boolean allowed(State prev, State current) {
        return (prev == State.CREATED && current == State.PAID)
            || (prev == State.PAID && current == State.SHIPPED)
            || (prev == State.SHIPPED && current == State.DELIVERED);
    }

    public static void main(String[] args) {
        List<Event> input = List.of(
            event("A1","O101",1,State.CREATED,
                "2026-12-09T09:00:00+07:00", "2026-12-09T09:01:00+07:00"),
            event("A2","O101",2,State.PAID,
                "2026-12-09T09:05:00+07:00", "2026-12-09T09:06:00+07:00"),
            event("A3","O101",3,State.SHIPPED,
                "2026-12-09T10:00:00+07:00", "2026-12-09T10:01:00+07:00"),
            event("A4","O101",4,State.DELIVERED,
                "2026-12-09T11:00:00+07:00", "2026-12-09T11:02:00+07:00"),

            event("B1","O102",1,State.CREATED,
                "2026-12-09T09:00:00+07:00", "2026-12-09T09:01:00+07:00"),
            event("B2","O102",2,State.SHIPPED,
                "2026-12-09T09:10:00+07:00", "2026-12-09T09:11:00+07:00"),
            event("B3","O102",3,State.PAID,
                "2026-12-09T09:12:00+07:00", "2026-12-09T09:13:00+07:00"),

            event("C1","O103",1,State.CREATED,
                "2026-12-09T09:00:00+07:00", "2026-12-09T09:01:00+07:00"),
            // C3 listed before C2 to simulate out-of-order arrival.
            event("C3","O103",3,State.SHIPPED,
                "2026-12-09T09:06:00+07:00", "2026-12-09T09:07:00+07:00"),
            event("C2","O103",2,State.PAID,
                "2026-12-09T09:04:00+07:00", "2026-12-09T09:10:00+07:00"),

            event("D1","O104",1,State.CREATED,
                "2026-12-09T09:00:00+07:00", "2026-12-09T09:01:00+07:00"),
            event("D2","O104",2,State.PAID,
                "2026-12-09T08:59:00+07:00", "2026-12-09T09:02:00+07:00")
        );

        Map<String, List<Event>> byOrder = input.stream().collect(
            Collectors.groupingBy(
                Event::orderId, TreeMap::new, Collectors.toList()));

        long transitionCandidates = 0;
        long statePassed = 0;
        long timePassed = 0;
        long combinedPassed = 0;
        long arrivalInversions = 0;
        long unknownPairs = 0;

        for (var entry : byOrder.entrySet()) {
            List<Event> history = new ArrayList<>(entry.getValue());
            history.sort(Comparator.comparingInt(Event::seq));

            // Sample requires full history with seq starting at 1.
            if (history.get(0).seq() != 1
                    || history.get(0).state() != State.CREATED) {
                System.out.println(entry.getKey()
                    + " FIRST_EVENT_NEEDS_REVIEW");
            }

            for (int i = 1; i < history.size(); i++) {
                Event prev = history.get(i - 1);
                Event current = history.get(i);
                transitionCandidates++;

                if (current.seq() != prev.seq() + 1
                        || prev.eventAt() == null
                        || current.eventAt() == null) {
                    unknownPairs++;
                    System.out.println(current.id()
                        + " UNKNOWN_SEQUENCE_OR_TIME");
                    continue;
                }

                boolean stateOk = allowed(prev.state(), current.state());
                boolean timeOk =
                    !current.eventAt().isBefore(prev.eventAt());
                boolean inverted =
                    current.ingestedAt() != null
                    && prev.ingestedAt() != null
                    && current.ingestedAt().isBefore(prev.ingestedAt());

                if (stateOk) statePassed++;
                if (timeOk) timePassed++;
                if (stateOk && timeOk) combinedPassed++;
                if (inverted) arrivalInversions++;

                System.out.printf(
                    "%s %s->%s state=%s time=%s arrival_inverted=%s%n",
                    current.id(), prev.state(), current.state(),
                    stateOk, timeOk, inverted);
            }
        }

        long eligible = transitionCandidates - unknownPairs;
        System.out.printf(
            "events=%d transition_candidates=%d eligible=%d "
            + "state_pass=%d time_pass=%d combined_pass=%d "
            + "arrival_inversions=%d unknown_pairs=%d%n",
            input.size(), transitionCandidates, eligible,
            statePassed, timePassed, combinedPassed,
            arrivalInversions, unknownPairs);
    }
}
~~~

Partial verification output:

~~~text
B2 CREATED->SHIPPED state=false time=true arrival_inverted=false
B3 SHIPPED->PAID state=false time=true arrival_inverted=false
C3 PAID->SHIPPED state=true time=true arrival_inverted=true
D2 CREATED->PAID state=true time=false arrival_inverted=false
events=12 transition_candidates=8 eligible=8 state_pass=6 time_pass=7 combined_pass=5 arrival_inversions=1 unknown_pairs=0
~~~

**Limitations of the example:** the program assumes unique sequences; on real data, check duplicate `(order_id, event_seq)` and idempotency before sorting. If state or timestamp is missing, the respective checks must have separate UNKNOWN outcomes rather than shrinking every denominator uniformly. Furthermore, aggregation should persist `reason_code` values such as `INVALID_STATE_TRANSITION`, `EVENT_TIME_REGRESSION`, `SEQUENCE_GAP`, and `ARRIVAL_INVERSION` for independent investigation.

## 10. Watermarks and Grace Periods: When Can Results Be Finalized?

In streaming, an event occurring at 09:00 might reach the warehouse at 09:15. If at 09:05 processing time no record is present, concluding **"no event occurred"** may be premature.

A common mechanism uses **event-time watermarks** and contract-defined **allowed lateness/grace periods**:

- **Watermark** indicates event-time progress where the system expects most earlier events have arrived; it **does not guarantee** zero late events in all models.
- **Allowed lateness** is the duration during which the system continues accepting/updating state past the watermark or corresponding window, depending on engine and configuration.
- **Finalization** is the business decision when conditions suffice to lock results; it can use manifests, checkpoints, or stream-close signals rather than relying solely on watermarks.

Illustrative policy: order history is scored **PROVISIONAL** before completion signals, and **FINAL** once a manifest confirms all sequences up to the final number have been ingested or after the prescribed grace window with business criteria met. If `seq=3` arrives before `seq=2`, the processor can buffer `seq=3` and reconstruct the proper sequence once `seq=2` arrives.

### 10.1. Do Not Equate Lateness with Consistency Errors

A late-arriving event can:

- Still form a **valid** business sequence.
- Violate the **timeliness SLA** by arriving late relative to event time.
- Cause an initial **PROVISIONAL** outcome to change when recomputed after arrival.

These are three distinct issues. Consistency metrics should use the verified canonical order; timeliness metrics use `ingested_at - event_at` per SLA and clock policies. If ingestion time precedes event time due to clock skew, raise a separate flag instead of treating negative latency as passing.

### 10.2. When an Event Arrives After Finalization

Suppose at `evaluated_at=10:00`, an order has seq 1 and 3 while missing seq 2, leaving some checks UNKNOWN. At 10:10, seq 2 arrives, completing the chain. You can:

1. Preserve the 10:00 result as `PROVISIONAL/UNKNOWN`.
2. Recompute on the snapshot containing seq 2, publishing a versioned `RESTATED` or new `FINAL`.
3. Store `supersedes_result_id`, late-arrival reason, and changed check pairs.

Never silently overwrite historical values to create the illusion that the pipeline **never missed data**.

## 11. Temporal Relationships More Complex Than a Single State Chain

Beyond simple state machines, many domains involve relationships across **event types** or **multiple sources**.

### 11.1. Prerequisite Relationships Between Two Systems

For example:

- **Warehouse** emits `PICKED` when picking goods.
- **Carrier** emits `HANDOVER_ACCEPTED` upon pickup.

A rule may require `PICKED` to occur **no later than** `HANDOVER_ACCEPTED` for the same `shipment_id`, yet carrier events may reach the pipeline before warehouse events. Never fail merely on arrival order.

Link on the same **handover** (`handover_id`), align `event_at`, control timezones, time sources, and grace periods. If `PICKED` remains absent past the reconciliation deadline, that may be a **missing predecessor** or business violation; conclusions depend on each source's completeness commitments.

### 11.2. Time-Interval Constraints

Some problems check:

\[
t_{\text{created}} \le t_{\text{paid}} \le
t_{\text{shipped}} \le t_{\text{delivered}}
\]

Beyond ordering, bounds may exist:

\[
0 \le t_{\text{shipped}} - t_{\text{paid}}
\le 48\text{ hours}
\]

`t_shipped >= t_paid` is a **consistency/causal ordering** constraint. `t_shipped - t_paid <= 48 hours` may be a business SLA or **timeliness**; explicitly document the dimension and severity. If source clocks differ in resolution or skew, the contract must state whether tolerance is allowed or investigation is required.

### 11.3. Entities with Parallel Branches

An order may contain multiple parcels; one parcel delivered successfully does not mean the **entire order** is DELIVERED. A single linear state machine cannot fit every system. Clarify:

- Grain: order, parcel, or line item?
- Parallel semantics: must all parcels be delivered before order completion?
- Composite status: from which source is it derived, and at what milestone?
- Closing rules: are returned parcels or partial deliveries allowed?

A rule failing to reflect the true workflow generates floods of **false positives**, eroding monitoring value.

## 12. Designing Results, Metrics, and Monitoring Thresholds

Results should be stored **per pair or per condition**, rather than a single `"order_invalid"` label:

| Field | Meaning |
|---|---|
| `run_id, rule_id, rule_version, workflow_version` | Check and state-machine versions |
| `order_id, event_id, previous_event_id` | Entity and pair under evaluation |
| `event_seq, previous_seq, sequence_source` | Trusted order and issuing source |
| `event_at, ingested_at, evaluated_at` | Business time, ingestion time, and evaluation time |
| `event_snapshot_id, watermark, window_start/end` | Reproducibility and data readiness |
| `outcome, reason_code, evidence_ref` | PASS/FAIL/UNKNOWN/N/A and evidence |
| `finalization_status, result_version` | PROVISIONAL/FINAL/RESTATED |
| `owner, severity, remediation_status` | Accountable owner and remediation progress |

Metrics should be separated:

| Metric | Suggested Formula | Interpretation |
|---|---|---|
| **Transition validity rate** | Pairs with valid state transitions / eligible pairs | Measures state-machine logic |
| **Event-time monotonicity rate** | Pairs with non-decreasing timestamps / eligible pairs | Measures timestamp alignment with canonical order |
| **Combined sequence consistency rate** | Pairs passing both / pairs eligible for both | Never compute by averaging sub-rates |
| **Sequence gap count** | Missing sequence positions or ranges | Relates to completeness; can be counted per entity |
| **Duplicate event count** | Duplicate `event_id`s or sequences per contract | Relates to uniqueness |
| **Arrival inversion count** | Sequence pairs with inverted ingestion time | Streaming operational metric; not automatically a business FAIL |
| **Verified first-event rate** | Entities starting in the valid state / entities with full initial history | Depends on full-history contract |
| **Evaluation coverage** | PASS+FAIL / (PASS+FAIL+UNKNOWN) | Shows how many pairs were actually evaluable |

Thresholds could be: **any disallowed state transition in payment transactions** → critical alert; **spike in arrival inversions** → operational investigation; **prolonged UNKNOWN due to sequence gaps** past deadline → prioritize tracking missing events. Thresholds must be agreed by data owners based on risk; never halt the entire pipeline on every alert by default.

**Do not report 100% consistency solely from evaluated pairs when many UNKNOWNs remain.** A group with 50/50 verified pairs passing and 950 pairs unevaluable only has a 100% pass rate **among evaluated pairs**, while coverage = 50/1,000 = **5%**. Publish both.

## 13. Handling Faulty Records and Investigating Root Causes

| Finding | Possible Causes | Appropriate Action |
|---|---|---|
| `INVALID_STATE_TRANSITION` | Producer skipped business step, stale workflow, wrong status mapping | Inspect state-machine policy and source sequence; isolate sensitive decisions |
| `EVENT_TIME_REGRESSION` | Clock skew, wrong timezone, different `event_at` semantics, wrong sequence assignment | Inspect source logs, clock sync, time contract |
| `SEQUENCE_GAP` | Dropped event, late arrival, bad filter, or unsynced stream partitions | Check manifest/checkpoint, buffer, backfill, mark UNKNOWN before close |
| `DUPLICATE_EVENT_ID` | Retries, duplicate consumer processing, producer resend | Apply idempotency, distinguish exact replays from new events |
| `ARRIVAL_INVERSION` | Network jitter, cross-partition skew, retries, async processing | Reorder by trusted source order; monitor lag without auto-reporting business error |
| `STATE_REFERENCE_CONFLICT` | Two systems hold different states at the same milestone | Align valid time/as-of, check authoritative source and sync SLA |
| `UNKNOWN_WORKFLOW_VERSION` | Producer deployed new flow under old rules | Version rules, hold dependent verdicts |

A controlled workflow:

~~~mermaid
flowchart TD
    A["Raw events and metadata"] --> B["Check schema, ID, state, seq"]
    B --> C{"Complete and unique sequences?"}
    C -- "No" --> D["UNKNOWN / trace gaps, dedup, and wait for data"]
    C -- "Yes" --> E["Sort by canonical order"]
    E --> F["Check state machine and timestamps"]
    F --> G{"Violation found?"}
    G -- "Yes" --> H["FAIL / reason code / quarantine or review"]
    G -- "No" --> I["PASS with evidence"]
    D --> J["Persist results + metrics by snapshot"]
    H --> J
    I --> J
    J --> K["Monitor watermarks, late events, restatements"]
~~~

When fixing data, **do not manually change SHIPPED to PAID** just to make the sequence pass. If reality actually shipped goods without payment, that is a business incident needing handling. If the source merely failed to send the PAID event, recover the original event or append an approved **correction event** with provenance, avoiding fabricated history.

## 14. Common Mistakes

| Mistake | Why Wrong? | How to Handle |
|---|---|---|
| Sorting by `ingested_at` to score lifecycle | Data arrives out of order | Use canonical order and buffer/watermark |
| Sorting by `event_at` regardless of source | Timestamps can tie, clocks skew, or semantics differ | Validate timestamps, use authoritative sequence/version |
| Running `LAG` while ignoring sequence gaps | Pairs two non-consecutive events | Require `seq = prev_seq + 1`; gap → UNKNOWN |
| Marking every late event as state FAIL | Lateness primarily concerns timeliness | Measure timeliness and consistency separately |
| Checking only state machine and ignoring timestamps | PAID could carry an `event_at` earlier than CREATED | Check both state transitions and time monotonicity |
| Counting the first event as transition PASS | There is no transition pair | NOT_APPLICABLE; check first-event rule separately |
| Treating global sequence across orders as per-order sequence | Business order is per entity | `PARTITION BY order_id` and verify contract |
| Allowing PAID → PAID solely because states match | Could be valid retry or true duplicate payment | Check `event_id`/idempotency and process first |
| Treating error count = 0 when many UNKNOWNs exist | Missing events or incomplete watermark | Publish coverage, gap counts, and FINAL status |
| Changing rules across periods without versioning | Historical results lose comparability | Workflow/rule version, source snapshot, result version |
| Editing `event_at` to satisfy constraints | Destroys truth and provenance | Investigate, use approved correction events |

## 15. Practice Exercises

A shipping stream has a simple state machine:

`REGISTERED → PICKED_UP → IN_TRANSIT → DELIVERED`.

The source commits to issuing **a per-`shipment_id` sequence starting at 1** with no skips when history is complete. Check **non-decreasing timestamps** by sequence. All events have `event_at` and `ingested_at` in Vietnam time; the evaluation window has waited long enough.

| Event | shipment_id | seq | state | event_at | ingested_at |
|---|---|---:|---|---|---|
| S1 | PK1 | 1 | REGISTERED | 08:00 | 08:01 |
| S2 | PK1 | 2 | PICKED_UP | 08:15 | 08:20 |
| S3 | PK1 | 3 | IN_TRANSIT | 08:30 | 08:18 |
| S4 | PK1 | 4 | DELIVERED | 09:00 | 09:02 |
| S5 | PK2 | 1 | REGISTERED | 08:00 | 08:01 |
| S6 | PK2 | 3 | IN_TRANSIT | 08:20 | 08:22 |
| S7 | PK3 | 1 | REGISTERED | 10:00 | 10:01 |
| S8 | PK3 | 2 | DELIVERED | 10:30 | 10:31 |
| S9 | PK4 | 1 | REGISTERED | 11:00 | 11:01 |
| S10 | PK4 | 2 | PICKED_UP | **10:58** | 11:02 |

**Questions**

1. For PK1, are state transitions and event times valid? Which event arrived out of order?
2. For PK2, can you immediately use `REGISTERED → IN_TRANSIT` to conclude a state-machine violation? Why?
3. For PK3, what is the verdict on `REGISTERED → DELIVERED`?
4. For PK4, what is valid and what is wrong between state and time?
5. If PK2 is first evaluated before `seq=2` arrives, what status should be marked and what conditions allow finalizing as FINAL?
6. If a system picks `MAX(event_at)` as the latest state, what error can occur?
7. Define numerators/denominators for **valid transition rate**, **non-decreasing timestamp rate**, **combined rate**, and **coverage**.
8. Suggest `reason_code` values and at least eight metadata fields to store for investigation and replay after backfill.

### Suggested Answers

1. PK1 has three valid transition pairs; event times increase monotonically. `S3` (seq=3) was ingested at **08:18**, before `S2` (seq=2, ingested 08:20), causing an **arrival inversion**. It does not make the state transition invalid.
2. **Cannot yet conclude FAIL**: seq=2 is missing so seq=1→3 **are not consecutive events**. Record `SEQUENCE_GAP/UNKNOWN`, trace or wait for the missing event.
3. PK3 has a consecutive pair seq=1→2 where `REGISTERED → DELIVERED` is disallowed; **state transition FAIL**.
4. PK4 has a valid `REGISTERED → PICKED_UP` state transition; `event_at` decreases from 11:00 to 10:58, causing a **time monotonicity FAIL**.
5. Keep **PROVISIONAL/UNKNOWN** for the affected pair. Lock FINAL only once the source provides sufficient evidence (manifest/checkpoint/watermark and policy), preserving snapshot/as-of; if seq=2 arrives later, publish a new result version.
6. A mis-timestamped or late event can cause "latest state" selection to diverge from canonical sequence; it may discard a higher-seq event carrying an older timestamp.
7. Count only **consecutive, fully evidenced pairs**; gapped pairs belong to UNKNOWN. Pass rate = PASS pairs / (PASS + FAIL) pairs; coverage = evaluated pairs / (evaluated + UNKNOWN) pairs per contract; the first event per entity is NOT_APPLICABLE.
8. `INVALID_STATE_TRANSITION`, `EVENT_TIME_REGRESSION`, `SEQUENCE_GAP`, `ARRIVAL_INVERSION`, `DUPLICATE_EVENT_ID`; metadata includes `event_id`, `shipment_id`, `event_seq`, `event_at`, `ingested_at`, `evaluated_at`, `source_system`, `schema_version`, `workflow_version`, `rule_version`, `snapshot_id`, `watermark`, `outcome`, `reason_code`, `result_version`.

## 16. Key Takeaways

- **Business sequencing** must rely on a verified canonical order, not the order events were ingested into the system.
- **State machines** check valid transitions; **event-time monotonicity** checks timestamp relationships. The two measurements can yield different verdicts.
- Events arriving **late or out of order** are typically operational/timeliness issues; conclude consistency errors only after reconstructing proper order with sufficient evidence.
- Sequence gaps, missing timestamps, or incomplete history leave dependent checks **UNKNOWN**; never emit fake PASS/FAIL verdicts.
- In PostgreSQL use `LAG` **after validating ordering keys**, and in Java use per-entity lists sorted by sequence; both require shared workflow and time contracts.
- Persist **evaluated pair counts, failure counts, coverage, watermarks, as-of snapshots, and rule versions** to reproduce checks and improve pipelines.

In **DATA_QUALITY**, temporal and event-sequencing consistency controls catch implausible histories invisible to type or format checks. By combining state-machine validation, temporal checks, stream completeness/uniqueness, and late-arrival strategies, data teams can distinguish genuine business defects from message-delivery anomalies, handling faulty records and monitoring quality in an explainable, verifiable, and reproducible manner.
