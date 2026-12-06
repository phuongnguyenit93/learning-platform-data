# Session Windows by Inactivity Gap (Session Window)

> **Chapter:** Time and Windows  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation; applying Java Collections/Stream API, distinguishing batch, streaming, and distributed processing, and managing state, event time, backpressure, failures, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Explain a **session window** as a window whose boundaries are derived from an activity sequence for a **business key**, and distinguish it from tumbling/sliding windows with predetermined time boundaries.
2. Determine the **inactivity gap**, event time, grouping key, start time, last event, session inactivity expiry time, and the rule when **spacing equals the gap**.
3. From a single event set, construct sessions per account, compute `count`/`sum`, and recognize **late events capable of bridging two sessions** that were previously separate.
4. Write a **Java 17 program using records, Collections, and the Stream API** to build sessions over a finite, deduplicated, and key/time-sorted dataset; understand limitations when scaling to continuous streaming.
5. Design **keyed state**, timers, watermarks, allowed lateness, retention, triggers, and **merge/retraction/update** protocols for mutable sessions.
6. Explain differences between **event-time sessions** and **processing-time sessions**, plus the impact of late data, clock skew, replays, and micro-batch boundaries.
7. Analyze state costs, active keys, hot keys, checkpoints, partitioning, backpressure, and recoverability.
8. Write invariants/test cases proving no lost or duplicated contributions and ensuring two old sessions are not published as final results once merged.

## 2. Problem: Account Activity Sessions in an Event Stream

Suppose DATA_PROCESSING needs statistics on **captured payment sessions** per account. A session corresponds to a sequence of `CAPTURED` events with **no sufficiently long inactivity gap** between two consecutive events in *event time*. The business specifies:

- **Session key:** `accountId`; if multiple tenants can share IDs, change this to `(tenantId, accountId)`.
- **Inactivity gap:** \(G=5\) minutes.
- **Boundary semantics in this lesson:** two events **belong to the same session when their time gap is strictly less than 5 minutes**. A gap of **exactly 5 minutes** starts a new session.
- **Clock:** `occurredAt` parsed into a UTC `Instant`, not consumer receipt time.
- **Monetary scope:** validated `CAPTURED`, positive integer `amountVnd`, excluding refunds/chargebacks or business revisions.
- **Redeliveries:** same `eventId` and same `CAPTURED` payload is a duplicate delivery and contributes only once.

The sample dataset has the following **consumer arrival** order. All times are on **2026-11-29 UTC**:

| Arrival | eventId | accountId | Type | Event time | amountVnd |
| ---: | --- | --- | --- | --- | ---: |
| 1 | EVT-01 | A | CAPTURED | 10:00 | 100000 |
| 2 | EVT-02 | A | CAPTURED | 10:03 | 30000 |
| 3 | EVT-03 | A | CAPTURED | 10:08 | 50000 |
| 4 | EVT-04 | A | CAPTURED | 10:11 | 20000 |
| 5 | EVT-05 | A | CAPTURED | 10:25 | 40000 |
| 6 | EVT-06 | B | CAPTURED | 10:01 | 70000 |
| 7 | EVT-07 | B | CAPTURED | 10:04 | 10000 |
| 8 | EVT-08 | B | CAPTURED | 10:09 | 20000 |
| 9 | EVT-02 | A | CAPTURED | 10:03 | 30000 (duplicate delivery) |
| 10 | EVT-10 | A | FAILED | 10:02 | 5000 (excluded from KPI) |
| 11 | EVT-09 | A | CAPTURED | 10:06 | 15000 (**arrives late**) |

There are **11 deliveries**, comprising:

- **9** distinct `CAPTURED` events after deduplication.
- **1** duplicate delivery of EVT-02.
- **1** valid `FAILED` event filtered out of the capture KPI.

Key detail: EVT-09 occurred at **10:06**, yet arrived **after the consumer had already received the 10:25 event**. It can **bridge two previously formed sessions for A**. That is the core difference between session windows and fixed-minute counting.

## 3. Concepts and Semantics of Session Windows

### 3.1. A Session Is Formed from Consecutive Activity Intervals

For a key \(k\), consider valid deduplicated events **sorted ascending by event time**:

\[
t_1 \le t_2 \le \dots \le t_n.
\]

With inactivity gap \(G>0\), this lesson specifies:

\[
\text{sameSession}(t_{i-1},t_i)
\iff t_i-t_{i-1}<G.
\]

When \(t_i-t_{i-1}\ge G\), event \(t_i\) starts a new session.

This is this lesson's **strict-threshold** convention. Other systems or contracts may define "inactivity **exceeding** G" and allow events separated by **exactly G** to stay connected; check your specific engine and **test exact-boundary cases**. Never switch conventions across engines without checking equality conditions.

### 3.2. Representing the Time Interval

For a session having:

- `firstEventTime`: earliest event time in the session.
- `lastEventTime`: latest event time of an event in the session.
- `gap`: configured inactivity gap.

In this lesson's model, the window interval is represented half-open:

\[
\mathrm{sessionInterval}
=[\mathrm{firstEventTime},\mathrm{lastEventTime}+G).
\]

**`lastEventTime` is not `sessionEndExclusive`.** If the last event occurred at **10:11** with a 5-minute gap, the session's inactivity expiry time is **10:16**. This does not mean an event actually occurred at 10:16.

The half-open interval `[start,end)` matches this lesson's convention: an event at **exact `end`** does not fall in the old window and starts a different session.

When emitting output, distinguish:

| Field | Meaning |
| --- | --- |
| `sessionStart` | Event time of the first event |
| `lastEventTime` | Event time of the actual last event |
| `sessionEndExclusive` | `lastEventTime + inactivityGap` |
| `eventCount` | Distinct accepted `CAPTURED` events |
| `totalVnd` | Valid total amount after deduplication |
| `sessionStatus` | Provisional, updatable, or finalized per policy |
| `outputRevision` | Published version so downstream can replace/retract |

**Sessions do not have fixed durations.** A session with frequent activity can stretch for hours even when the gap is only 5 minutes.

### 3.3. Different Keys Create Different Sessions

Events A/10:01 and B/10:02 **must not merge into one session**, even though they are only one minute apart, because they belong to different accounts.

In multi-tenant systems, tenant X's `accountId=A` is not inherently the same as tenant Y's `accountId=A`. Omitting `tenantId` from the key can **falsely merge sessions**, leak correlations, or mix monetary totals across customers.

### 3.4. Comparison with Tumbling and Sliding Windows

| Characteristic | Tumbling | Sliding/hopping | Session |
| --- | --- | --- | --- |
| Window edges | Fixed time grid | Time grid with slide step | **Activity and gap** |
| Duration | Fixed | Fixed, can overlap | **Variable** |
| How many windows per event? | Usually one | Potentially many | One final session per key, per this lesson's policy |
| Example | `[10:00,10:05)`, `[10:05,10:10)` | 5 minutes, 1-minute step | Click/payment sequences `<5` minutes apart |
| Tied to user/account key? | Not required | Not required | Usually **keyed by activity owner** |
| Late events | Update old window | Can update multiple windows | Can **extend or merge two sessions** |
| State/timers | Per key × fixed window | Multiple overlapping windows | Per key × dynamic sessions |

Do not call "per-minute counting" sessionization. With sessions, if an account acts every 2 minutes for 60 minutes, that is **one long session**, not 30 per-minute windows.

## 4. Sessionizing Sample Data with a 5-Minute Gap

### 4.1. Sort by Event Time and Inspect per Account

After filtering `FAILED` and deduplicating EVT-02, valid timestamps **per key** are:

~~~text
Account A:
  10:00 (EVT-01, 100000)
  10:03 (EVT-02,  30000) -> 3m gap, same session
  10:06 (EVT-09,  15000) -> 3m gap, same session
  10:08 (EVT-03,  50000) -> 2m gap, same session
  10:11 (EVT-04,  20000) -> 3m gap, same session
  10:25 (EVT-05,  40000) -> 14m gap, new session

Account B:
  10:01 (EVT-06, 70000)
  10:04 (EVT-07, 10000) -> 3m gap, same session
  10:09 (EVT-08, 20000) -> exact 5m gap, new session
~~~

### 4.2. Final Result After Considering All Valid Events

| Account | Session start | Last event | End exclusive | Count | Sum (VND) |
| --- | --- | --- | --- | ---: | ---: |
| A | 10:00 | 10:11 | 10:16 | 5 | **215000** |
| A | 10:25 | 10:25 | 10:30 | 1 | **40000** |
| B | 10:01 | 10:04 | 10:09 | 2 | **80000** |
| B | 10:09 | 10:09 | 10:14 | 1 | **20000** |
| **Total** | | | | **9** | **355000** |

Reconciliation:

\[
215000+40000+80000+20000=355000\ \mathrm{VND}.
\]

And:

\[
5+1+2+1=9\ \text{distinct CAPTURED events}.
\]

**Exact 5 minutes** between B/10:04 and B/10:09 splits them into two sessions under \(\Delta \ge G \Rightarrow\) start new session. Switching to an engine with a different boundary rule changes this specific case; always confirm with tests.

### 4.3. Close Events with Different Keys Never Merge

Temporal proximity alone does not establish a relationship. A/10:25 is 16 minutes from B/10:09 and obviously unrelated, yet **even A/10:03 and B/10:04, one minute apart**, are two separate activity sequences.

Sessionization must use an explicit **partition key**; to compute total system-wide sessions, construct sessions per key first and then aggregate those sessions rather than dropping `accountId` upfront.

## 5. Late Events Can Bridge Two Separate Sessions

### 5.1. Before EVT-09 Arrives

Suppose the consumer has received EVT-01 through EVT-08 (without EVT-09 yet). For **A**:

~~~text
EVT-01 @10:00 -> 100000
EVT-02 @10:03 ->  30000
     [Session A1: 10:00..10:03, count=2, sum=130000]
     endExclusive = 10:08

EVT-03 @10:08 ->  50000
EVT-04 @10:11 ->  20000
     [Session A2: 10:08..10:11, count=2, sum=70000]
     endExclusive = 10:16

EVT-05 @10:25 ->  40000
     [Session A3: 10:25..10:25, count=1, sum=40000]
     endExclusive = 10:30
~~~

A1 and A2 are separate because the gap 10:03 → 10:08 is **exact 5 minutes**, not less than G.

### 5.2. EVT-09 @10:06 Is a Bridging Event

Upon receiving **EVT-09 (A, 10:06, 15000)**:

~~~text
A1: 10:00 ---- 10:03       (end exclusive = 10:08)
                      \
                       EVT-09 @10:06
                              \
A2:                10:08 ---- 10:11  (end exclusive = 10:16)

After sorting by event time:
10:00 -> 10:03 -> 10:06 -> 10:08 -> 10:11
        3m       3m       2m       3m
=> One merged session: A/10:00..10:11
   count = 2 + 1 + 2 = 5
   sum   = 130000 + 15000 + 70000 = 215000
   endExclusive = 10:16
~~~

**This is not just "updating A1's total."** EVT-09 causes **A1 and A2 to merge into one session**, changing session count, session identifier key, and previously published result rows.

A true streaming system needs **mergeable session state** or an algorithm that finds and merges sessions adjacent to new events. Retaining only the **current session** by processing time and discarding A1 would make this merge impossible.

### 5.3. If A1 and A2 Were Already Published Provisionally

Suppose the sink already contained:

~~~text
A1 -> count=2, sum=130000
A2 -> count=2, sum=70000
~~~

After EVT-09, the true output is:

~~~text
A_merged -> count=5, sum=215000
~~~

If `A_merged` is merely **appended** while consumers still count A1 and A2 as **final results**, the grand total is inflated by 200000 VND.

A correct protocol must specify:

1. **Retract/delete** or mark sessions A1/A2 superseded.
2. **Upsert** the merged session with a new output revision, or emit an equivalent **semantic changelog**.
3. Ensure consumers distinguish **replacement totals** from **deltas**.
4. Update checkpoints/state and sinks along replay-safe boundaries.
5. Store sufficient lineage/versioning to show which prior results the new result replaced.

Publishing output only **after a session finalizes** per lateness policy avoids many provisional updates, at the cost of higher latency and longer state retention.

### 5.4. A Session's ID Can Change During a Merge

For fixed windows, `(accountId, windowStart)` is typically a stable key. For sessions, `sessionStart` or `sessionEnd` can **shift due to late events or merges**. Using `(accountId, startTime)` as an output key means extending a session backward in time changes that key.

Design one of:

- Engine-managed session IDs plus a **mapping from old IDs to the merged ID**, or
- Changelog with `delete old keys` + `insert/upsert new key`, or
- Versioned snapshot publishing so consumers read only **the final session set of one revision**.

Never assume a start-time-derived session ID is **immutable forever** when the system allows session merging.

## 6. Algorithm on a Finite Sorted Dataset

### 6.1. Conditions Enabling a Single Scan

If events have already been:

- Validated with normalized `eventTime`.
- Properly deduplicated per `eventId`/business contract.
- Sorted by `(accountId, eventTime, eventId)`.

You can scan sequentially:

~~~text
currentSession = none

for each event in sorted order:
    if currentSession is none:
        start new session
    else if account differs:
        emit previous session, start new session
    else if eventTime >= lastEventTime + gap:
        emit previous session, start new session
    else:
        update end, count, sum of currentSession

after loop:
    emit final session if present
~~~

Given sorted input, that scan needs only **one session accumulator**. However, **producing sorted input** may incur `sort` or `external merge sort` cost; never look at the single-scan loop and claim the entire pipeline uses \(O(1)\) memory.

### 6.2. Why Can't We Simply Process in Arrival Order and Close Immediately?

In the example, EVT-09 (A/10:06) arrives **after A/10:25**. Comparing only against **the last received event** yields negative deltas or inverted order and produces wrong sessions.

In streaming, data arrives out of event-time order. You must hold **unfinalized sessions per key**, locate intervals that late events extend or bridge, and decide when to evict state based on watermarks and lateness. That is the role of a stateful session-window operator; the Java Collections demo below does not provide it automatically.

## 7. Java 17: Sessionization and Reconciliation on Sample Data

### 7.1. Scope and Conditions

The Java 17 example is a **batch oracle over a finite dataset**: it takes existing deliveries, filters `FAILED`, deduplicates `CAPTURED` by `eventId`, sorts by `(accountId, eventTime, eventId)`, and builds sessions. This is a clean way to verify semantics before deploying on a broker/streaming engine.

Explicit limitations:

- The entire sample lives in a `List` for learning; **it is not an unbounded streaming algorithm**.
- No checkpoints, Kafka, state backend, watermarks, allowed lateness, SCD, transactions, or real sinks.
- Duplicate `CAPTURED` `eventId` with the **same payload** is ignored; same ID with a different payload throws an error instead of treating it as a valid revision.
- `FAILED` is filtered out; uncaptured attempts do not contribute to captured revenue KPIs.
- `gap=Duration.ofMinutes(5)` with the rule **spacing equal to gap starts a new session**.
- Times use `Instant`; independent of host system timezone.
- Amounts are positive integer VND with no refunds/chargebacks, using `Math.addExact` to catch overflow.

### 7.2. Full Program

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class SessionWindowExample {

    enum EventType { CAPTURED, FAILED }

    record Event(
        String eventId,
        String accountId,
        EventType type,
        Instant eventTime,
        long amountVnd
    ) {
        Event {
            if (eventId == null || eventId.isBlank()
                    || accountId == null || accountId.isBlank()
                    || type == null || eventTime == null
                    || amountVnd < 0
                    || (type == EventType.CAPTURED && amountVnd == 0)) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    record Session(
        String accountId,
        Instant start,
        Instant lastEventTime,
        long count,
        long totalVnd
    ) {
        Instant endExclusive(Duration gap) {
            return lastEventTime.plus(gap);
        }
    }

    record DedupResult(
        List<Event> events,
        long duplicateDeliveries,
        long filteredDeliveries
    ) {}

    static DedupResult normalizeAndDedup(
        List<Event> deliveries
    ) {
        Map<String, Event> seen = new HashMap<>();
        long duplicates = 0L;
        long filtered = 0L;

        for (Event event : deliveries) {
            if (event.type() != EventType.CAPTURED) {
                filtered = Math.addExact(filtered, 1L);
                continue;
            }

            Event previous =
                seen.putIfAbsent(event.eventId(), event);

            if (previous != null) {
                if (!previous.equals(event)) {
                    throw new IllegalStateException(
                        "Conflicting eventId: " + event.eventId()
                    );
                }
                duplicates = Math.addExact(duplicates, 1L);
            }
        }

        List<Event> ordered = seen.values().stream()
            .sorted(
                Comparator.comparing(Event::accountId)
                    .thenComparing(Event::eventTime)
                    .thenComparing(Event::eventId)
            )
            .toList();

        return new DedupResult(ordered, duplicates, filtered);
    }

    static List<Session> buildSessions(
        List<Event> ordered, Duration gap
    ) {
        if (gap == null || gap.isNegative() || gap.isZero()) {
            throw new IllegalArgumentException("Gap must be positive");
        }

        List<Session> result = new ArrayList<>();
        Session current = null;

        for (Event event : ordered) {
            boolean shouldStartNew =
                current == null
                || !current.accountId().equals(event.accountId())
                // Equal to endExclusive => start a new session.
                || !event.eventTime().isBefore(
                    current.endExclusive(gap)
                );

            if (shouldStartNew) {
                if (current != null) {
                    result.add(current);
                }
                current = new Session(
                    event.accountId(),
                    event.eventTime(),
                    event.eventTime(),
                    1L,
                    event.amountVnd()
                );
            } else {
                current = new Session(
                    current.accountId(),
                    current.start(),
                    event.eventTime(),
                    Math.addExact(current.count(), 1L),
                    Math.addExact(
                        current.totalVnd(), event.amountVnd()
                    )
                );
            }
        }

        if (current != null) {
            result.add(current);
        }
        return result;
    }

    static List<Event> sampleDeliveries() {
        return List.of(
            new Event("EVT-01", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:00:00Z"), 100_000),
            new Event("EVT-02", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:03:00Z"), 30_000),
            new Event("EVT-03", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:08:00Z"), 50_000),
            new Event("EVT-04", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:11:00Z"), 20_000),
            new Event("EVT-05", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:25:00Z"), 40_000),
            new Event("EVT-06", "B", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:01:00Z"), 70_000),
            new Event("EVT-07", "B", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:04:00Z"), 10_000),
            new Event("EVT-08", "B", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:09:00Z"), 20_000),
            // Duplicate delivery of EVT-02: same ID and payload.
            new Event("EVT-02", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:03:00Z"), 30_000),
            // FAILED does not belong to captured-amount KPI.
            new Event("EVT-10", "A", EventType.FAILED,
                Instant.parse("2026-11-29T10:02:00Z"), 5_000),
            // Arrives later but event time 10:06: bridges two A sessions.
            new Event("EVT-09", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:06:00Z"), 15_000)
        );
    }

    public static void main(String[] args) {
        Duration gap = Duration.ofMinutes(5);
        List<Event> deliveries = sampleDeliveries();

        DedupResult dedup = normalizeAndDedup(deliveries);
        List<Session> sessions =
            buildSessions(dedup.events(), gap);

        System.out.printf(
            "deliveries=%d capturedUnique=%d duplicates=%d filtered=%d%n",
            deliveries.size(),
            dedup.events().size(),
            dedup.duplicateDeliveries(),
            dedup.filteredDeliveries()
        );

        for (Session session : sessions) {
            System.out.printf(
                "%s [%s, %s) count=%d total=%d%n",
                session.accountId(),
                session.start(),
                session.endExclusive(gap),
                session.count(),
                session.totalVnd()
            );
        }

        long acceptedCount = sessions.stream()
            .mapToLong(Session::count)
            .reduce(0L, Math::addExact);

        long total = sessions.stream()
            .mapToLong(Session::totalVnd)
            .reduce(0L, Math::addExact);

        if (acceptedCount != dedup.events().size()
                || sessions.size() != 4
                || total != 355_000L) {
            throw new AssertionError("Session reconciliation failed");
        }

        System.out.printf(
            "sessions=%d accepted=%d total=%d%n",
            sessions.size(), acceptedCount, total
        );
        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

Expected output:

~~~text
deliveries=11 capturedUnique=9 duplicates=1 filtered=1
A [2026-11-29T10:00:00Z, 2026-11-29T10:16:00Z) count=5 total=215000
A [2026-11-29T10:25:00Z, 2026-11-29T10:30:00Z) count=1 total=40000
B [2026-11-29T10:01:00Z, 2026-11-29T10:09:00Z) count=2 total=80000
B [2026-11-29T10:09:00Z, 2026-11-29T10:14:00Z) count=1 total=20000
sessions=4 accepted=9 total=355000
RECONCILIATION=PASS
~~~

### 7.3. Why Does the Code Yield Exactly Four Sessions?

- `normalizeAndDedup` uses `Map<eventId,Event>` to drop duplicate EVT-02, detect conflicting payloads under the same ID, and filter `FAILED`.
- `sorted` by account and event time places EVT-09/10:06 right **before** EVT-03/10:08, even though it arrived later at the source.
- `buildSessions` evaluates **sorted** events against `lastEventTime + gap`. Spacing **less than gap** merges; **equal to or greater than gap** starts a new session.
- A/10:00, A/10:03, A/10:06, A/10:08, and A/10:11 connect into one session. A/10:25 is 14 minutes later, forming a separate session.
- B/10:04 and B/10:09 are **exact 5 minutes** apart, forming two separate sessions per the defined boundary rule.
- `endExclusive` is calculated from **last event plus gap**, not when the consumer read it or when the program finished.
- `Math.addExact` prevents silent integer overflow in counts and sums. Currency units and valid ranges still require validation.
- The end of the program asserts **distinct CAPTURED count, session count, and total amount**; mismatches fail immediately.

**Limitations:** `List`/`HashMap` hold the entire sample and dedup state. `sorted()` on large datasets consumes significant RAM. This is a **batch reference for correctness**, not a production solution for infinite brokers, millions of accounts, or late events arriving after sessions publish.

### 7.4. Upgrading from Batch Oracle to Streaming Processing

To handle **out-of-order** events while preserving session semantics:

1. Partition by `accountId`/composite key.
2. Maintain **potentially mergeable sessions** in keyed state, not just a single `currentSession` variable.
3. When a new event arrives, locate sessions whose activity range overlaps/adjoins per the gap rule; extend or merge **multiple** sessions as needed.
4. Update the session's timer/`endExclusive` after expansion.
5. Manage provisional output state and emit retractions/upserts when merges alter IDs or counts/sums.
6. Wait for watermarks/allowed lateness before cleanup under an approved late-event policy.
7. Checkpoint state, source position, and output progress via engine mechanisms to recover consistently after failures.

Do not attempt to replace all of these steps with `Stream.concat` or isolated per-micro-batch `groupingBy`.

## 8. SQL for Finite Data: Finding Session Boundaries with LAG

Another way to build a **batch oracle** is SQL window functions. Assume input `canonical_captured_events` has already:

- Retained only valid `CAPTURED` rows.
- Deduplicated by `event_id` and selected the current version.
- Normalized `occurred_at` to an appropriate timezone-aware/UTC timestamp.
- Columns `account_id`, `event_id`, `occurred_at`, `amount_vnd`.

SQL example close to PostgreSQL syntax (adjust per dialect):

~~~sql
WITH ordered AS (
    SELECT
        account_id,
        event_id,
        occurred_at,
        amount_vnd,
        LAG(occurred_at) OVER (
            PARTITION BY account_id
            ORDER BY occurred_at, event_id
        ) AS previous_at
    FROM canonical_captured_events
),
boundaries AS (
    SELECT
        account_id,
        event_id,
        occurred_at,
        amount_vnd,
        CASE
            WHEN previous_at IS NULL
              OR occurred_at >= previous_at + INTERVAL '5 minutes'
            THEN 1
            ELSE 0
        END AS new_session
    FROM ordered
),
numbered AS (
    SELECT
        account_id,
        event_id,
        occurred_at,
        amount_vnd,
        SUM(new_session) OVER (
            PARTITION BY account_id
            ORDER BY occurred_at, event_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS session_seq
    FROM boundaries
)
SELECT
    account_id,
    session_seq,
    MIN(occurred_at) AS session_start,
    MAX(occurred_at) + INTERVAL '5 minutes'
        AS session_end_exclusive,
    COUNT(*) AS event_count,
    SUM(amount_vnd) AS total_vnd
FROM numbered
GROUP BY account_id, session_seq
ORDER BY account_id, session_start;
~~~

### 8.1. Interpretation

- `LAG(occurred_at)` fetches the timestamp of the **immediately preceding event in the same account**.
- `occurred_at >= previous_at + 5 minutes` flags a **new session** when spacing is equal to or greater than the gap.
- `SUM(new_session) OVER (...)` assigns an **increasing per-account session sequence** after boundaries are marked.
- `MIN/MAX` and `COUNT/SUM` compute attributes for each session.
- `ORDER BY occurred_at, event_id` ensures deterministic ordering when events share timestamps; `event_id` must be unique to serve as a tie-breaker.
- `session_seq` is merely an ordinal **within the computed snapshot**, **not an immutable ID** when late data is added: an earlier new session shifts subsequent sequence numbers.

### 8.2. Not All SQL Windows Are True Session Windows

`LAG` and `SUM OVER` above simulate sessionization on a **complete finite dataset**. They do not inherently provide:

- Incremental maintenance of open sessions.
- Watermarks and timers.
- Merging/retraction on late events.
- Checkpoints, replays, or exactly-once sinks.
- Keyed distribution and bounded state.

Some streaming SQL engines offer dedicated **session-window functions**, yet syntax, boundary conditions, merging, and output modes vary. Verify **your engine's actual semantics** rather than assuming identical behavior to batch SQL here.

### 8.3. Sessions Are Not `GROUP BY` Minute Intervals

Grouping by `date_trunc('minute', occurred_at)` yields **one group per minute**. It does not recognize that activities 2–3 minutes apart still belong to one session. Only `LAG` in event-time order checking the inactivity gap captures **actual inactivity boundaries**.

## 9. Event Time, Processing Time, and Ingestion Time

### 9.1. Three Clocks to Distinguish

| Clock | What does it describe? | For EVT-09 |
| --- | --- | --- |
| **Event time** | When the event occurred in the business domain | 10:06 |
| **Ingestion time** | When the system/broker received the event | After several later-occurring events |
| **Processing time** | When the operator actually executes `accept` | Possibly after 10:25 |

For **payment-behavior sessions**, event time is usually the right choice. If measuring **interactive server connection sessions**, a processing-time idle timeout can be the real requirement; name and define those semantics explicitly.

### 9.2. Pitfall of Using Receipt Time

Suppose EVT-09 at 10:06 enters the system at 10:26. If sessions are built by `processingTime=10:26`, it merges with A/10:25 instead of bridging the two 10:00–10:11 sessions. Replaying from logs or varying network lag changes results even though source events never changed.

Using event time binds windows to **business time**, yet does not automatically handle late arrivals: you still need watermarks/retention and merge logic.

### 9.3. Timezone, Units, and Precision

- Parse offset timestamps to `Instant` before measuring intervals.
- Never mix milliseconds with seconds or local time with UTC.
- Events at the **exact same instant** represented as `Z` and `+07:00` must produce identical results.
- If a source has second precision while the engine operates in millis/nanos, test the **equal-to-gap** rule at the data's actual resolution.
- Far-future timestamps, invalid past timestamps, or large clock skew must be validated/quarantined per contract rather than silently replaced with processing time.

## 10. Watermarks, Timers, and Emitting Results

### 10.1. When Can a Session Be Considered Inactive?

In a session model with gap \(G\), after the last event at `lastEventTime`, the session has `endExclusive = lastEventTime + G`. However, that is only **the inactivity boundary in event time** and **does not prove** all prior events have arrived.

A new event with event time 10:06 can arrive after the consumer has already processed 10:25. If the engine had deleted sessions A1 and A2 based on processing time, it would no longer have the state required to merge them.

### 10.2. A Watermark Is Estimated Event-Time Progress

Watermarks help an engine decide when **the likelihood of older events arriving has dropped sufficiently** under policy to fire timers, close windows, or clean up state.

For session A/10:00–10:11, `endExclusive=10:16`. A system can trigger results once the watermark crosses the corresponding threshold, yet:

- **Watermarks do not guarantee** no older events will arrive.
- Some engines support allowed lateness and keep state **past** the main trigger point.
- Timers, triggers, and retention may use different boundary comparisons (`>=` vs `>`), which must be checked.
- **Multi-partition watermarks** can be held back by slow or idle partitions.
- When sessions merge, **end/timers** may need updating or canceling of old timers.

Common rule: never assume "session complete" solely because a **micro-batch** ended.

### 10.3. Early, On-Time, and Late Results

A design may emit:

| Timing | Situation | Output requirement |
| --- | --- | --- |
| **Early/provisional** | Session still open, already has some events | Tag provisional status and revision |
| **On-time** | Watermark reaches threshold engine treats as ready to emit | Emit at main closing milestone |
| **Late correction** | Valid event arrives after prior emission | Update, retract, or backfill |
| **Too late** | Event exceeds retention/late policy | Quarantine/escalate/reconcile per contract |

With sessions, late corrections can **merge two sessions** rather than just incrementing one window's count. Output modes must tolerate **changes to key sets and session counts**.

### 10.4. Allowed Lateness Does Not Replace Historical Correction Contracts

A system might allow 30 minutes of event-time lateness, yet a **data fix a week later** can still be an approved business correction. Event-time lateness usually manages online state; it does not decide whether **historical figures may be amended**.

If an old session has been evicted, provide a **backfill/recompute path from logs/snapshots**, or a dedicated adjustment protocol. Never drop valid financial events merely because state was evicted to save RAM.

## 11. Keyed State, Merge Algorithms, and Correctness

### 11.1. Types of State to Maintain

| State | Key | Value |
| --- | --- | --- |
| **Dedup** | `eventId` (namespaced if needed) | Fingerprint, revision/retention metadata |
| **Open sessions** | `accountId` → set of mergeable sessions | Start, lastEvent, count/sum, session ID/revision |
| **Timers** | `(accountId, session/end)` | Deadline to check/finalize/evict |
| **Output ledger** | `(sessionId, outputRevision)` | Publish/supersede status |
| **Source progress** | `(topic, partition)` | Offset/checkpoint for replay |
| **Reference snapshot** | `referenceVersion` | Authorized versioned enrichment table |

A function named `map` can still be stateful if it calls dynamic lookups or mutates a shared map. Conversely, **parsing** or **filtering** individual events can be stateless, whereas sessionization is inherently **stateful**.

### 11.2. Merging Two Sessions Must Handle Both Keys and Contributions

If two sessions have **disjoint** event sets and proper deduplication:

\[
count_\text{merged}=count_1+count_2+count_\text{bridging},
\]

\[
sum_\text{merged}=sum_1+sum_2+sum_\text{bridging}.
\]

New `start` is the earliest time; new `lastEventTime` is the latest time. `endExclusive` must be updated.

**If two sessions already contain the same `eventId`** due to replay or overlapping contributions, never blindly add both accumulators. Guarantee **disjointness** before merging or rely on state/ledgers to exclude duplicate contributions.

### 11.3. Can One Event Bridge Multiple Sessions?

In a fixed-gap single-event model, one event can bridge **two neighboring sessions**; in systems with dynamic sessions, mutable data, and overlapping intervals, one merge can trigger **cascading merges**. The algorithm must iterate/union until no remaining intervals qualify to merge.

For sessions over finite sorted data, checking consecutive gaps per key is equivalent to finding **connected components** where consecutive events connect whenever gap is `< G`.

### 11.4. Stability Constraints on Merging

Exact-integer `SUM` and `COUNT` compose associatively across groups when **there is no overflow** and no event duplication. For `AVG`, merge **(sum,count)** and divide afterward rather than taking an unweighted average of session averages.

If sessions store **MIN/MAX, exact distinct, Top-K**, or data undergoes `UPDATE/DELETE`, `(count,sum)` alone cannot support all retractions/edits. You may need **multisets, keyed contributions, indexes**, or recomputing the session from source data.

## 12. Batch, Micro-Batch, and Continuous Streaming

### 12.1. Finite Batch: Easy-to-Verify Reference

A batch over a closed snapshot can:

~~~text
Read full source within scope
 -> validate/normalize/filter
 -> deduplicate per contract
 -> sort by (account, event time, eventId)
 -> scan sessions by gap
 -> aggregate/reconcile
 -> publish output version
~~~

This can use **external merge sort** instead of holding the whole source on the heap. Once sorted by key, `currentSession` state is small; however, sorting and deduplicating the whole dataset can consume disk and dedicated state.

A batch oracle is valuable for **reconciling streaming session outputs** at a source cut: both systems must use the same input, rule/gap version, and late/correction policy.

### 12.2. Micro-Batch: Batch Boundaries Are Not Session Boundaries

Suppose:

~~~text
micro-batch B1: A@10:00, A@10:03
micro-batch B2: A@10:08, A@10:11
micro-batch B3: A@10:25, B@10:01
micro-batch B4: A@10:06 (late event)
~~~

Sessionizing `B1/B2/B3/B4` independently yields wrong results. You need **cross-batch state** and merge logic, plus determining whether B4 is still within the late horizon.

Micro-batching reduces I/O overhead without changing event-time session gap definitions. Variations in batch boundaries caused by schedulers, backlogs, or restarts **must not change the final result** as long as all events remain within the accepted horizon.

### 12.3. Per-Event Streaming

A per-event engine updates session state after each event. However, emitting every change immediately requires downstream support for **upsert/retraction**. Waiting for final results increases display latency and extends state retention.

Per-event scheduling does not mean state holds only one active session: **late events and merges** may require multiple open sessions per key.

### 12.4. Key-Based Distribution

A common architecture:

~~~mermaid
flowchart LR
    S["Broker partitions / files"] --> V["Validate + normalize"]
    V --> F["Filter + dedup"]
    F --> P["Partition/shuffle by accountId"]
    P --> W["Keyed session state + merge + timers"]
    W --> O["Output revisions / retracts"]
    O --> K["Transactional/idempotent sink"]
    W -. "Checkpoint" .-> C["Durable state + source progress"]
~~~

If account A is routed to multiple workers without unifying keyed state, two workers can create **two separate sessions for A**. When scaling or rebalancing, **migrate/restore state** and source progress consistently rather than just changing routing for new events.

**Hot keys:** highly active accounts can keep a single session alive very long and overload one worker. Monitor throughput, session size/age, timer counts, and merge cost, and design local pre-processing/partitioning carefully if business rules allow.

## 13. Memory Budget, Backpressure, and Retention

### 13.1. Input Event Count Is Not the Only Measure

Let:

- \(K\): active account keys.
- \(S\): unfinalized/retained sessions kept for potential merging.
- \(D\): event IDs retained in dedup state.
- \(T\): pending timers/metadata.
- \(Q\): queued/in-flight records.
- \(B\): read, write, codec, and checkpoint buffers.

A conceptual estimate:

\[
M \approx M_{\text{runtime}}+S\,m_s+D\,m_d+
T\,m_t+Q\,m_q+B.
\]

Memory scales with **retained sessions and dedup IDs**, not just total account count. One account can have multiple sessions inside the late horizon. Beyond JVM heap, consider state stores, off-heap memory, file caches, and checkpoints; measure actual **RSS/heap/state bytes**.

### 13.2. Set TTL by Semantics, Not Convenience

TTLs for **open session state**, **dedup IDs**, and the **output ledger** must align:

- A valid late event still permitted to **merge** must have sufficient state or a backfill path.
- An already-processed delivery can be replayed within a defined window; the dedup horizon must prevent **double-counting**.
- A provisionally published session that later merges must know **which old outputs to retract**.
- Once state is evicted, define **behavior for events past the deadline** instead of creating a bogus "new" session at the wrong time.

Infinite memory cannot be guaranteed for arbitrary late events. Choose bounds based on **SLAs, empirical latency distributions, data correction requirements, and operational cost**.

### 13.3. Backpressure When Source Outpaces Sink

Suppose ingress is 12000 events/sec while sustainable downstream throughput is 9000 events/sec; backlog grows roughly by:

\[
(12000-9000)\times60=180000
\]

deliveries after one minute without throttling. Small batches do not resolve sustained throughput deficits.

Required measures:

- **Bounded queues**, per-batch event/byte caps, request limits, and window-state limits.
- Pause/back-off polling from brokers or durable buffering when sources cannot pause.
- Monitor `inputRate`, `processRate`, `queueDepth`, `sourceLag`, and `sinkLatency`.
- Track event-time lag, watermark progress, and late/too-late event rates.
- Avoid overflowing heap by storing every raw event per session: `count/sum` need only accumulators, while dedup and corrections may require additional records.
- Never **silently drop valid revenue** just because memory nears a threshold.

### 13.4. Limits of Very Long Sessions

If a key emits an event regularly every 4 minutes with a 5-minute gap, a session can grow indefinitely. Business rules must decide whether to impose a **maximum session duration**, force-split sessions, or apply another operational/reporting policy. **Max session duration** is an extra rule—**not built into** pure inactivity-gap session windows.

If applied, document it in the contract and test carefully because splitting a continuous activity stream alters session counts and metrics.

## 14. Checkpoints, Replay, and Idempotent Output

### 14.1. Three Components Requiring Consistent Recovery

A streaming engine typically manages:

~~~text
Source progress:
    partition/offset or source snapshot + position

Processing state:
    dedup IDs, open/mergeable sessions, timers,
    output revisions, reference/rule versions

Sink/output:
    upsert/retract/commit markers by session and revision
~~~

Crashing after writing output but before checkpointing causes redelivery of the same event. Simply writing "session total += amount" without idempotency corrupts totals.

### 14.2. Safe Replay with Merged Sessions

Suppose EVT-09 triggers merging A1/A2 into `A_merged`. After writing:

~~~text
DELETE A1
DELETE A2
UPSERT A_merged revision=3
~~~

the worker crashes before checkpointing. After restart, EVT-09 and its sink operations may replay.

To prevent consumers from seeing A1, A2, and `A_merged` all as final sessions:

1. The sink must support **idempotent changelogs, transactions, or a commit protocol**.
2. Operations carry **keys/versions** identifying the same merge action.
3. Changelogs apply within ordering/transaction boundaries per contract; if not multi-row atomic, consumers need visibility/manifest controls to avoid reading intermediate states as finalized.
4. State and source offsets restore to **the same valid point**; never pair newer state with older offsets.
5. When recomputing from source, publish a **new snapshot version** instead of mixing old and new rows.

**End-to-end exactly-once** must be proven across source, state, and sink. Having watermarks, session operators, or micro-batches **does not guarantee it automatically**.

### 14.3. Reference Data Also Needs Versioning

If sessions are enriched with customer segments, device types, or exchange rates:

- **Pinned snapshot**: a run/epoch uses a specific reference version.
- **Temporal/as-of join**: selects the version effective at event time per contract.
- **Latest lookup**: reads state at lookup time; historical reports can change on re-runs.

Late events and merges can combine contributions originally enriched under **different versions**. Specify which attribute value governs the merged session instead of picking arbitrarily just because most events share a segment.

## 15. Common Design Pitfalls

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Using **processing time** for behavioral KPIs | Results depend on lag/replay | Use validated event time |
| Treating micro-batches as sessions | One session can span multiple batches | Keep keyed state and merge across batches |
| Assuming sessions always last 5 minutes | Gap is inactivity between **two events** | Compute start/end dynamically |
| Not testing `Δ = gap` | Engines differ at exact boundaries | Pin convention and test `Δ=G` |
| Keeping only **current session** | Late bridge can join two older sessions | Keep mergeable sessions within lateness |
| Merging totals without retracting old output | Consumers double-count merged sessions | Changelog/upsert/revisions |
| `groupingBy` account and splitting by arrival order | Arrival order is not event time | Sort or use stateful out-of-order algorithm |
| Not deduplicating deliveries | Same `eventId` gets added again | Dedup horizon, event/version conflict handling |
| Dedup TTL shorter than replay horizon | Old events get recounted after TTL | Align retention and ledger |
| Deleting state when a batch ends | Session events can arrive in later batches | Timers/watermarks/allowed lateness |
| Not partitioning by account | Single-key sessions split across workers | Keyed partition/shuffle and state migration |
| Output key based only on fixed start | Merges can change start/ID | Track old/new IDs and revisions |
| Wrong timezone or precision | Interval math fails | `Instant`/UTC and boundary tests |
| Comparing only grand total | Wrong sessions can still sum to same total | Compare full session set, counts, sums, start/end |

## 16. Testing and Invariants

### 16.1. Invariants of Resulting Sessions

**Invariant 1 — Key integrity.** A session contains only events sharing the same `accountId` (and `tenant`/namespace if required by contract).

**Invariant 2 — Gap satisfaction.** Within a session's events sorted by event time, every consecutive pair has spacing **strictly less than G** under this lesson's convention.

**Invariant 3 — Maximal sessions.** For a key's events, any two consecutive finalized sessions are separated by spacing **greater than or equal to G** between the prior session's last event and the next session's first event. Any bridging event must merge them.

**Invariant 4 — Session boundaries.** `start` equals the minimum event time, `lastEventTime` equals the maximum, and `endExclusive=lastEventTime+G`.

**Invariant 5 — No lost or multiplied contributions.** Every distinct valid `CAPTURED` event belongs to **exactly one final session** in the evaluated snapshot. Duplicate deliveries create no new contributions.

**Invariant 6 — Conservation of numbers.** For the sample set:

\[
\sum_\text{sessions} count=9,\qquad
\sum_\text{sessions} amountVnd=355000.
\]

**Invariant 7 — Independence from arrival order and micro-batch boundaries.** Given identical inputs, rules, gap, late-event eligibility, and final scope, permuting arrival order or micro-batch splits **must not change the final session set**. Events dropped by watermarks/late policies constitute a **different** processing scope and must be reconciled separately.

**Invariant 8 — Merging does not multiply outputs.** Once A1 and A2 merge, downstream must not treat the two old sessions as final alongside the merged session.

**Invariant 9 — Durable replay.** After restart, replaying events/changelogs must not duplicate sessions or inflate totals; state, offsets, and sink must stay coordinated.

### 16.2. Test Matrix

| Scenario | Expected | Bug to catch |
| --- | --- | --- |
| A/10:00 and A/10:03, gap=5m | Same session | Fixed-minute slicing |
| A/10:03 and A/10:08, gap=5m | **Split** under `Δ>=G` | Wrong boundary at exact `G` |
| A/10:03 and A/10:07:59.999 | Same session | Premature minute rounding |
| Two events with identical timestamp on same account | Same session if valid/distinct IDs | Wrong `Δ=0` handling |
| A/10:01 and B/10:02 | Two separate key streams | Cross-account merging |
| A/10:00,10:03,10:08,10:11 then receive A/10:06 | First two sessions **merge** | Updating only latest session |
| A/10:25 after A/10:11 | New A session | Merging across 14-minute gap |
| B/10:01,10:04,10:09 | Two B sessions | Unclear boundary convention |
| Duplicate delivery EVT-02 | Does not re-add 30000 | Dedup resetting per micro-batch |
| Same `eventId` with different payload | Raise conflict / revision policy | Silently dropping or adding both |
| EVT-10 `FAILED` | Excluded from `CAPTURED` KPI | Counting wrong event type |
| Different offsets representing same `Instant` | Same session | String-based timestamp comparison |
| Event arriving past watermark/late horizon | Follow correction/backfill/quarantine | Silent drop or wrong merge |
| State evicted before late bridge arrives | Do not fake merge without state | Publishing incomplete figures |
| Two provisionally emitted sessions merge | Retract two old rows, upsert new | Double-counted output |
| Output session start changes on late event | Manage ID/key update | Leaving stale old key behind |
| Very long session, hot key | Memory/latency within budget | Single worker OOM |
| Worker scaling mid-session | Keyed state migrated/restored | Creating two sessions for same key |
| Crash between retract and upsert | No long-lived corrupt state exposed | Missing transactions/manifest |
| Reference snapshot changes between runs | Follow pinned/as-of policy | Version drift |
| Batch oracle vs streaming at same source cut | Matching count/sum/session boundaries | Lost or duplicated events |

### 16.3. Reconciliation of Sample Dataset

~~~text
Input deliveries:                11
FAILED filtered:                  1  (EVT-10)
Duplicate CAPTURED delivery:      1  (EVT-02)
Distinct CAPTURED accepted:       9

Key A:
  Session 10:00..10:11 [end=10:16):
    EVT-01 100000
    EVT-02  30000
    EVT-09  15000  (late bridging event)
    EVT-03  50000
    EVT-04  20000
    count=5, sum=215000

  Session 10:25..10:25 [end=10:30):
    EVT-05 40000
    count=1, sum=40000

Key B:
  Session 10:01..10:04 [end=10:09):
    EVT-06 70000
    EVT-07 10000
    count=2, sum=80000

  Session 10:09..10:09 [end=10:14):
    EVT-08 20000
    count=1, sum=20000

Reconciliation:
  11 = 1 FAILED + 1 duplicate + 9 accepted
  sessions = 4
  eventCount = 5+1+2+1 = 9
  sumVnd = 215000+40000+80000+20000 = 355000
~~~

Checking only the system-wide total is **insufficient**: a buggy program could merge A/10:25 into A/10:00 while keeping the sum at 355000. Compare **every key, start, last, endExclusive, count, sum, revision, and publish state**.

### 16.4. Operational Metrics

| Metric/metadata | Purpose |
| --- | --- |
| `activeSessionCount`, `sessionsPerKey` | Track retained session count |
| `sessionMergeCount`, `retractedSessionCount` | Monitor merges/corrections |
| `sessionDuration`, `sessionEventCount` | Detect abnormally long sessions |
| `lateEvents`, `tooLateEvents`, `watermarkLag` | Evaluate latency and policy |
| `dedupEntries`, `duplicateEvents` | Verify deduplication |
| `stateBytes`, `checkpointBytes`, `restoreDuration` | State footprint and recovery |
| `sourceLag`, `inputRate`, `processRate` | Backpressure |
| `sinkRetries`, `outputRevision`, `commitLatency` | Idempotent publishing |
| `schemaVersion`, `ruleVersion`, `referenceSnapshotId` | Semantic reproducibility |
| `reconciliationMismatch` by account/session | Alert on data discrepancies |

Log run/epoch IDs, error codes, and protected identifiers; never dump sensitive financial payloads or PII into logs by default.

## 17. Session Window Design Checklist

Before deploying a session window, lock down:

1. **What counts as "activity"?** Only `CAPTURED`, or also `FAILED`, clicks, requests, heartbeats? What extends a session without adding revenue?
2. **What is the session key?** Account, user, device, tenant+account, or another composite?
3. **What is the gap and exact-boundary rule?** Test `Δ<G`, `Δ=G`, `Δ>G`.
4. **Which clock?** Normalized event time, or intentional processing-time idle sessions?
5. **How is a session represented?** `start`, `lastEvent`, `endExclusive`, status, ID, and output revision.
6. **Can late bridging events occur?** Which state is kept to merge and retract?
7. **What are watermark, lateness, and retention?** Beyond the horizon, is it correction/backfill/quarantine?
8. **How does dedup work?** Event ID, business revision, source offset, TTL, and payload conflicts.
9. **How is output emitted?** Provisional/upsert, changelog/retraction, or final-only?
10. **How do checkpoints and replays work?** Do state, timers, offsets, and sink share commit boundaries?
11. **How are memory and load bounded?** Hot keys, long sessions, state bytes, queues, worker count.
12. **What provides independent reconciliation?** Batch oracle at a source cut checking counts, sums, and final sessions.

A specification might state:

> "Sessions by `(tenantId, accountId)` for validated/deduplicated `CAPTURED` events; 5-minute inactivity gap in UTC event time; events separated by **less than** 5 minutes belong to the same session. Each session spans `[firstEventTime,lastEventTime+5m)`. Late events within the horizon can trigger merges; provisional outputs are upserted/retracted by revision, finalized by watermark/late policy. State and source progress checkpoint consistently with the sink. Beyond retention, use correction/backfill; reconcile per session, not just grand total."

Such a rule gives workers and consumers an unambiguous contract on **what a session is** and **when numbers may change**.

## 18. Practice Exercises

**Exercise 1 — Same or different session?** Gap 5 minutes, split if `Δ≥5m`. An account has events at 10:00, 10:04, 10:09. How many sessions?

**Answer:** Two sessions. 10:00→10:04 is 4 minutes apart (same session); 10:04→10:09 is exact 5 minutes apart (new session).

**Exercise 2 — Longer than the gap?** Events arrive every 3 minutes from 10:00 to 11:00; gap is 5 minutes. Does it split every 5 minutes?

**Answer:** No. Since every consecutive spacing is under 5 minutes, the entire sequence is **one long session**, even though total duration far exceeds the gap.

**Exercise 3 — Event time vs. processing time.** An event occurs at 10:06 but arrives at 10:26. The KPI measures sessions by actual occurrence time. Which clock should be used?

**Answer:** Use validated **event time** from the payload. Processing time ties sessions to network lag or scheduler timing.

**Exercise 4 — Bridging.** Account A has 10:00, 10:03 and 10:08, 10:11, forming two sessions under a 5-minute gap. Then A/10:06 arrives. Result?

**Answer:** 10:06 is 3 minutes after 10:03 and 2 minutes before 10:08, merging both into **one session 10:00..10:11**, end exclusive 10:16.

**Exercise 5 — Merge and double-count.** A1 published sum=130000, A2 sum=70000. Bridging event 15000 creates a merged session sum=215000. If a consumer adds all three rows, how wrong is it?

**Answer:** The consumer sees 130000+70000+215000=415000, **inflated by 200000** over the merged session total. You must retract/supersede A1 and A2 and upsert the new session.

**Exercise 6 — End boundary.** A session starts at 10:00, last event at 10:11, gap 5 minutes. What is `sessionEndExclusive`, and is there an actual event there?

**Answer:** **10:16**; no event is required at 10:16. It marks the end of the modeled inactivity window.

**Exercise 7 — Different accounts.** A acts at 10:03, B acts at 10:04. Do their sessions merge?

**Answer:** No. Session keys separate A and B; time spacing applies only **within the same key**.

**Exercise 8 — Micro-batch.** B1 has A/10:00, A/10:03; B2 has A/10:08, A/10:11; B3 has late A/10:06. Can you sessionize each micro-batch and just concatenate results?

**Answer:** Not if you only append local sessions. You need cross-batch state and an **event-time-gap merge** algorithm, plus correction policies if already published.

**Exercise 9 — Watermark.** Why doesn't `sessionEndExclusive` at 10:16 mean state can safely be deleted as soon as wall clock reaches 10:16?

**Answer:** Wall clock does not prove every event before 10:16 has arrived. You need watermarks, allowed lateness, and overdue policies; bridging events can still arrive later.

**Exercise 10 — Dedup TTL.** Dedup IDs live 10 minutes, while events can replay after 1 hour; aggregate session state is still retained. What is the risk?

**Answer:** Old events can be treated as new and **counted twice**. Align retention/ledgers or enforce replay guards at source/sink.

**Exercise 11 — Memory.** An account generates millions of events per minute, with many sessions inside the lateness horizon. Is storing only `count/sum` for the current session enough?

**Answer:** No. You must manage **multiple mergeable sessions**, dedup state, timers, and an output ledger, with resource caps and spill/state-backend support.

**Exercise 12 — UPDATE/DELETE.** A payment already counted in an old session gets its event time edited, moving it to another session. Why is `sum += new amount` insufficient?

**Answer:** You must retract the old contribution from the prior session/key, add the new contribution, and potentially **split or re-merge sessions** due to the altered timeline. You may need per-`paymentId` contributions or recomputation of affected sessions.

**Exercise 13 — Reconciliation.** The sample set has 11 deliveries, one `FAILED`, one duplicate `CAPTURED`. How many distinct `CAPTURED` events and total VND?

**Answer:** **9** distinct `CAPTURED`, **4** sessions, total **355000 VND**.

---

**Takeaway:** A **session window** is defined by **inactivity gaps between events sharing a key**, not fixed window lengths or micro-batch boundaries. Pin down **gap size, exact-boundary rules, event time, keys, and interval representation**. Because late events can **bridge two prior sessions**, streaming systems require mergeable keyed state, watermark/late-event policies, output retraction/upserts, checkpoints, and idempotent replay. Reconciliation must verify **session sets, boundaries, counts, and sums**, not just grand totals.
