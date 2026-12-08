# Processing Events in Order and Tie-Breaking Rules

Many algorithmic problems do not process an array of independent values, but rather **events** occurring over time or along a coordinate axis: meetings starting/ending, cars entering/leaving a lot, customers arriving/departing, intervals on a number line beginning/ending, transactions being added/removed, or state queries at a point in time. A common technique is **transforming data into events, sorting them in order, and sweeping from left to right (sweep line)**.

The tricky part is not merely "sorting by ascending timestamp." **Multiple events can share the exact same timestamp**, and the answer can change depending on whether `START` is processed before `END`, `END` before `START`, or `QUERY` in between. Therefore, the **tie-breaking rule** must be derived from **the time specification and state semantics**, never chosen arbitrarily.

This lesson explains how to model events, tie-breaking rules at equal timestamps, sweep invariants, timestamp-group batching, correctness, complexity, and a compilable/runnable Java 17+ program. The flagship example is **maximum number of concurrently active intervals**, which also underpins minimum meeting rooms and many interval-processing problems.

## 1. What Makes Up an Event Model?

An event typically contains at least:

- **`time`**: timestamp or coordinate at which it occurs.
- **`kind`**: event type, such as `START`, `END`, `QUERY`.
- **`payload`** (when needed): object ID, delta amount, query value, or domain field.
- **`sequence`** (when needed): original appearance index for events whose recording order matters.

Example for a meeting `[2,5)`:

```text
(time=2, kind=START, id=A)
(time=5, kind=END,   id=A)
```

After converting `n` intervals into start/end events, there are at most **`2n` events**. Using a list sorted by time, we can compute active interval counts by incrementing a counter on `START` and decrementing on `END`. Yet before writing the comparator, we must define precisely what **"active at `t`"** means.

## 2. Half-Open vs. Closed Interval Conventions

The two most common conventions are:

| Convention | Notation | When is it active at time `t`? | Meaning at the end boundary |
| --- | --- | --- | --- |
| **Half-open** (start included, end excluded) | `[start, end)` | `start ≤ t < end` | At `t=end`, the interval is **no longer** active. |
| **Closed** (both bounds included) | `[start, end]` | `start ≤ t ≤ end` | At `t=end`, the interval is **still** active. |

Consider two meetings `A=[1,3)` and `B=[3,5)`. Right at `t=3`, `A` has ended while `B` has just begun, so only **one room** is needed if a room can be reused immediately once the prior meeting finishes. By contrast, with two closed intervals `A=[1,3]` and `B=[3,5]`, both mathematically contain point `3`; the concurrent count at that timestamp is **2**.

```text
Half-open [start,end):
A: 1 ------- 3)          A is not active at 3
B:           [3 ------- 5)
active at t=3: 1

Closed [start,end]:
A: [1 ------- 3]         A is present at 3
B:           [3 ------- 5]
active at t=3: 2
```

**Zero-length intervals need special care.** Under half-open rules, `[3,3)` is **empty**, active at no time; in a sweep model, **skip** both `START` and `END` for it. Under closed rules, `[3,3]` is **a single point**, active right at `t=3`.

If a problem uses integer timestamps and says "ends at minute 3," never guess whether minute 3 is included. The rule depends on the problem definition, not on whether timestamps are represented as `int`, `long`, or calendar times.

## 3. Rules When Events Share the Same Timestamp

Suppose we track `active`: the count of active intervals, updating `+1` for `START` and `-1` for `END`. To compute **maximum concurrent intervals (peak overlap)**, the processing order of events sharing `time` must match the convention:

| Semantics | Event priority at equal `t` | Reason |
| --- | --- | --- |
| **`[start,end)`** intervals | **`END` before `START`** | Intervals ending at `t` have already departed before counting intervals starting at `t`. |
| **`[start,end]`** intervals | **`START` before `END`** | Both newly starting and ending intervals are present at `t`; count them simultaneously. |
| Querying interval count of **`[start,end)` at `t`** | **`END → START → QUERY`** | Query needs the state after removing ending intervals and adding intervals starting at `t`. |
| Querying interval count of **`[start,end]` at `t`** | **`START → QUERY → END`** | Query must observe both starting and ending intervals at `t`. |

**Simple counterexample:** given two half-open intervals `[1,3)` and `[3,5)`, if `START` at `t=3` is processed before `END` and `peak` is updated after each event, we briefly observe `active=2` and wrongly return **2**. The `END`-before-`START` rule gives `peak=1`, matching the spec. Conversely, for the exact same two intervals under closed rules, **2** is the true answer.

If a system has other event kinds like `DELETE`, `UPDATE`, `CREATE`, `QUERY`, tie-breaking order must follow business rules. For instance, "query after applying all changes at `t`" differs from "query state immediately before any changes at `t`." There is no universal `START`/`END`/`QUERY` order valid for every problem.

### How to Design the Sort Key

A typical sort key consists of:

```text
(time ascending, priority(kind) ascending, sequence ascending if needed)
```

where `priority` is defined explicitly by the problem. For example, with half-open intervals, `priority(END)=0`, `priority(START)=1`; with closed intervals, swap those two values. The `sequence` field is only needed when two events with **equal `time` and equal `priority`** must also follow recording order.

**Do not rely by default on sort stability to resolve tie-breaking semantics.** Even when a sort is stable, it only preserves input order for events whose comparison keys tie; it does not magically enforce `START`/`END` domain rules. Encode explicit priority in the comparator.

## 4. Sweep Line for Counting Concurrent Intervals

**Problem:** given `n` time intervals `[start_i,end_i)` with `start_i ≤ end_i`, find the maximum number of intervals active simultaneously at any time. Empty intervals `[t,t)` are ignored.

Method:

1. For each non-empty interval, create `START` at `start` and `END` at `end`.
2. Sort all events by `time` ascending, placing **`END` before `START`** on ties.
3. Initialize `active=0`, `peak=0`.
4. Sweep through events: decrement `active` on `END`, increment `active` on `START`; after each update, set `peak=max(peak,active)`.
5. Return `peak`.

Pseudocode:

```text
ALGORITHM PEAK_OVERLAP_HALF_OPEN(intervals)
    events <- empty list

    FOR EACH interval [s,e) IN intervals DO
        REQUIRE s <= e
        IF s = e THEN
            CONTINUE  // Empty half-open interval.
        END IF
        APPEND (time=s, priority=1, delta=+1) TO events
        APPEND (time=e, priority=0, delta=-1) TO events
    END FOR

    SORT events BY (time ASC, priority ASC)

    active <- 0
    peak <- 0

    FOR EACH event IN events DO
        active <- active + event.delta
        peak <- MAX(peak, active)
    END FOR

    RETURN peak
END ALGORITHM
```

**Invariant:** before processing the next timestamp, `active` equals the number of half-open intervals active right after the previously processed timestamp. When iterating through events at `t`, `END`-before-`START` first removes intervals no longer containing `t`, then adds intervals containing `t`. After the entire group of events at `t`, `active` equals the exact number of intervals active at `t`.

Intermediate states within the same timestamp group are **processing steps**, not distinct real timestamps. With `END` before `START`, they never create a false high `peak`, because `END`s only decrease the count and `START`s raise it up to the true value at `t`. Hence updating `peak` after every event still gives the right answer.

If sorted `START` before `END` for half-open intervals while updating `peak` per event, a **nonexistent** peak can be recorded at a boundary timestamp, as in the back-to-back meetings counterexample.

## 5. Detailed Trace with Multiple Overlapping Starts and Ends

Given five intervals:

```text
A = [1,4)
B = [2,4)
C = [4,6)
D = [4,5)
E = [5,7)
```

Events under half-open ordering:

| Timestamp | Events at that timestamp | Post-timestamp `active` |
| ---: | --- | ---: |
| 1 | START A | 1 |
| 2 | START B | 2 |
| 4 | END A, END B, START C, START D | 2 |
| 5 | END D, START E | 2 |
| 6 | END C | 1 |
| 7 | END E | 0 |

At `t=4`, `A` and `B` depart while `C` and `D` start. The active count right after the timestamp remains `2`. At `t=5`, `D` ends and `E` starts; active count remains `2`. Thus **`peak=2`**.

If we **switch the same endpoints to closed intervals**, at `t=4` all four of `A,B,C,D` contain `4`, making the peak **4**. In a closed sweep, `START` of `C` and `D` must apply **before** `END` of `A` and `B`; removing `END` first would miss the boundary overlap.

This is why **a wrong tie-break order yields wrong answers even when all timestamps are sorted ascending**.

## 6. Grouping by Timestamp: Alternative for Additive Events

Instead of stepping event by event, you can batch all events sharing `time` and update counts **once per timestamp**. This is especially useful when many events share timestamps or when queries ask for "the state after all updates at `t`."

For **half-open intervals**, define:

- `startCount(t)`: number of non-empty intervals starting at `t`.
- `endCount(t)`: number of intervals ending at `t`.
- `activeBefore`: number of intervals still active right before processing the event group at `t`, after the prior timestamp.

We have:

```text
activeAfter(t) = activeBefore - endCount(t) + startCount(t)
peak = MAX(peak, activeAfter(t))
```

This is essentially **difference-event sweeping**: `START` contributes `+1`, `END` contributes `-1`, accumulated chronologically. Under half-open rules, `activeAfter(t)` reflects the active count at `t`. Provided intervals are non-empty and valid, the post-timestamp count is never negative.

For **closed intervals**, timestamp grouping must separate state **at the timestamp** from **after the timestamp**:

```text
activeAt(t) = activeBefore + startCount(t)
peak = MAX(peak, activeAt(t))
activeAfter(t) = activeAt(t) - endCount(t)
```

At `t`, old intervals ending then and new intervals starting then are **simultaneously present**. Taking `activeBefore + startCount - endCount` directly before updating `peak` can miss the instantaneous peak right at `t`. This is an important difference between **per-event sweeping with priority** and **aggregating counts per timestamp**.

### When can internal order be ignored?

If only the state **after the entire batch of changes** is needed and updates are valid additions, `+1/-1` sums commute; you can total deltas upfront and apply once. However, if the problem requires:

- detecting an **instantaneous peak** under a closed-interval rule;
- answering **`QUERY` events interleaved** between update phases;
- checking intermediate constraints like "never delete a nonexistent item";
- allocating resources to specific identified objects;

then knowing only the **net delta** is insufficient. You must retain event types, phase order, or `sequence` per specification.

## 7. Java 17+: Runnable Event-Sweep Program

The program below supports both **half-open** `[start,end)` and **closed** `[start,end]` intervals. It sorts events using a **two-part key `(time, priority)`**, avoiding direct subtraction of timestamps in the comparator. Printed outputs cover peak concurrency, state after each half-open timestamp, touching intervals, and zero-width point intervals.

Create **`EventSweepDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.StringJoiner;

public class EventSweepDemo {
    record Interval(long start, long end) {}
    enum Kind { START, END }
    record Event(long time, Kind kind) {}

    private static int priority(Kind kind, boolean halfOpen) {
        if (halfOpen) {
            return kind == Kind.END ? 0 : 1;
        }
        return kind == Kind.START ? 0 : 1;
    }

    private static List<Event> buildEvents(
            Interval[] intervals, boolean halfOpen) {
        Objects.requireNonNull(intervals, "intervals");
        List<Event> events = new ArrayList<>();

        for (Interval interval : intervals) {
            Objects.requireNonNull(interval, "interval");
            if (interval.start() > interval.end()) {
                throw new IllegalArgumentException("start > end");
            }

            // [t,t) is empty; [t,t] is a valid single point.
            if (halfOpen && interval.start() == interval.end()) {
                continue;
            }

            events.add(new Event(interval.start(), Kind.START));
            events.add(new Event(interval.end(), Kind.END));
        }

        events.sort(Comparator.comparingLong(Event::time)
                .thenComparingInt(e -> priority(e.kind(), halfOpen)));

        return events;
    }

    public static int peakOverlap(
            Interval[] intervals, boolean halfOpen) {
        List<Event> events = buildEvents(intervals, halfOpen);
        int active = 0;
        int peak = 0;

        for (Event event : events) {
            active += event.kind() == Kind.START ? 1 : -1;
            if (active < 0) {
                throw new AssertionError("Negative active count");
            }
            peak = Math.max(peak, active);
        }

        if (active != 0) {
            throw new AssertionError("Unbalanced events");
        }
        return peak;
    }

    public static String halfOpenTimeline(Interval[] intervals) {
        List<Event> events = buildEvents(intervals, true);
        StringJoiner out = new StringJoiner(", ", "[", "]");
        int active = 0;
        int i = 0;

        while (i < events.size()) {
            long time = events.get(i).time();
            while (i < events.size() && events.get(i).time() == time) {
                active += events.get(i).kind() == Kind.START ? 1 : -1;
                i++;
            }
            // Record state after ALL events sharing this timestamp.
            out.add(time + ":" + active);
        }

        return out.toString();
    }

    public static void main(String[] args) {
        Interval[] intervals = {
            new Interval(1, 4),
            new Interval(2, 4),
            new Interval(4, 6),
            new Interval(4, 5),
            new Interval(5, 7)
        };

        System.out.println("halfOpenPeak=" +
                peakOverlap(intervals, true));
        System.out.println("closedPeak=" +
                peakOverlap(intervals, false));
        System.out.println("halfOpenTimeline=" +
                halfOpenTimeline(intervals));

        Interval[] touching = {
            new Interval(1, 3),
            new Interval(3, 5)
        };
        System.out.println("touchHalfOpen=" +
                peakOverlap(touching, true));
        System.out.println("touchClosed=" +
                peakOverlap(touching, false));

        Interval[] atPoint = {new Interval(3, 3)};
        System.out.println("zeroHalfOpen=" +
                peakOverlap(atPoint, true));
        System.out.println("pointClosed=" +
                peakOverlap(atPoint, false));

        System.out.println("emptyHalfOpen=" +
                peakOverlap(new Interval[0], true));
    }
}
```

Compile and run:

```bash
javac EventSweepDemo.java
java EventSweepDemo
```

**Exact output:**

```text
halfOpenPeak=2
closedPeak=4
halfOpenTimeline=[1:1, 2:2, 4:2, 5:2, 6:1, 7:0]
touchHalfOpen=1
touchClosed=2
zeroHalfOpen=0
pointClosed=1
emptyHalfOpen=0
```

**Reading the output:**

1. `halfOpenPeak=2`: at `4`, two old intervals finish before two new intervals start; four intervals are never active together.
2. `closedPeak=4`: all four intervals contain `4` when the end boundary is included.
3. `halfOpenTimeline` records only one state **after each distinct timestamp**, omitting intermediate values within a timestamp group.
4. Two touching intervals yield peak `1` under half-open rules and peak `2` under closed rules.
5. `[3,3)` contains no time points and is skipped; `[3,3]` contains one point, giving peak `1`.
6. For an empty interval array, there are no events, giving peak `0`.

**Code notes:** `buildEvents` emits up to two events per interval, skips empty intervals when `halfOpen=true`, and sorts via `Comparator.comparingLong(Event::time).thenComparingInt(...)`. `peakOverlap` scans every sorted event, whereas `halfOpenTimeline` aggregates all events sharing a timestamp before recording the state.

Here, events with **equal `time` and equal `kind`** only mutate a counter via addition, so their relative order does not affect the result. If events carry user IDs, transactions, or non-commutative effects, add a third tie-breaker such as `sequence` or `id`.

**Data types:** timestamps use `long`. The comparator avoids `(int)(a.time-b.time)` or `a.time-b.time`, since subtraction can overflow; `comparingLong` compares ordered values safely. An `int` counter suffices when the number of intervals comes from a Java array length; `active` never exceeds the valid input interval count.

## 8. Proof of Correctness and Complexity Analysis

### Correctness of the half-open sweep

Let `S(t)` be the number of intervals `[s,e)` satisfying `s ≤ t < e`. After processing all events at timestamp `t`, we want `active=S(t)`.

**Base case:** prior to the smallest timestamp, no non-empty interval has started; `active=0`.

**Inductive step:** consider the next timestamp `t`. Compared to the previous timestamp's state, only intervals with `END` at `t` cease to be active, and only intervals with `START` at `t` become active. No changes occur at intermediate times because every boundary is represented by an event. Processing `END` before `START` yields:

`new active = old active - endCount(t) + startCount(t) = S(t)`.

Because the count is exact after every timestamp and constant between consecutive timestamps, the maximum of these valid states is the **maximum number of concurrently active intervals**. With `END` before `START`, intermediate steps never exceed the true count at the timestamp; thus updating `peak` right after each individual event also remains correct.

For the **closed-interval** version, inspect the state right at `t` after `START`s but **before `END`s**; that is when every closed interval containing `t` is counted. Therefore updating `peak` when `START` precedes `END` also produces the exact peak.

**Termination:** the event list is finite (at most `2n` entries); after sorting, the sweep visits each item once. No nested loop fails to advance its index; `halfOpenTimeline` increments `i` after every event, guaranteeing termination.

### Costs

Given `n` intervals:

| Phase | Time | Auxiliary space |
| --- | --- | --- |
| Build events | `O(n)` | `O(n)` for up to `2n` events |
| Sort by `(time,priority)` | `O(n log n)` with comparison sort | Depends on library sort implementation |
| Sweep for peak | `O(n)` | `O(1)` besides sorted list |
| Record timeline by timestamp | `O(n)` sweep steps, plus output string construction | `O(k)` for string output over `k` distinct timestamps |

Total sweep-call time including sorting is **`O(n log n)`** worst-case with an appropriate comparison sort; event storage is **`O(n)`**. Do not claim the whole solution uses `O(1)` space just because the sweep loop uses a few scalar counters.

If input already consists of events sorted by the exact full key, the sweep alone takes `O(n)`; however, **both timestamp order and tie-breaking priority** must be guaranteed, not timestamps alone.

In problems where integer timestamps lie within a small range, a **difference array** or **coordinate counting** can replace sorting. When timestamps are huge or very sparse, event list + sorting avoids allocating memory across the entire time span.

## 9. Querying State at the Same Timestamp

Many problems ask not only for the peak, but also **"how many are active at `t`?"**. Model each query as an event:

```text
Event(time, kind=QUERY, queryId)
```

Now the priority rule must include `QUERY`:

- For **half-open** intervals: `END(0) → START(1) → QUERY(2)`. A query at `t` observes intervals starting at `t` and excludes intervals ending at `t`.
- For **closed** intervals: `START(0) → QUERY(1) → END(2)`. A query at `t` observes both kinds of intervals with a boundary at `t`.

For example, with `A=[1,3)` and `B=[3,5)`, a query at `t=3` must return `1`. Placing `QUERY` before `START` could return `0` after `A`'s `END` has run; that is an **in-between processing state**, not the true state at `t=3` under half-open rules.

For non-commutative operations like "deposit" and "withdraw" on the same account, a single `START`/`END` priority rule may not suffice. Specify whether same-timestamp transactions execute by record order, sequence number, or an atomic rule. Never invent a supposedly unique answer if the problem omits this specification.

## 10. Comparing Event-Processing Approaches

| Method | When appropriate | Points to remember |
| --- | --- | --- |
| **Sort events + sweep** | Active intervals, overlaps, event schedules; sparse/large coordinates | Define `(time,priority)` accurately. |
| **Group timestamps then apply deltas** | Only care about post-timestamp state, additive updates | For closed intervals, record peak **before subtracting `END`**. |
| **Direct difference array** | Timestamps are integer indices in a small range | Be careful converting closed/half-open endpoints and sizing the array. |
| **Coordinate compression + difference** | Very large timestamps with few distinct points | Preserve coordinate order; each point may hold multiple events. |
| **Min-heap of end times** | Meeting-room assignment / opening minimum resources | Determine whether an old room can be reused at `start == end`. |

For minimum meeting rooms on half-open meetings where one room cannot host overlapping meetings: the answer equals **`peak`** from the sweep. When a meeting ends right as another starts, the room can be reused, so `END` before `START` is valid.

If the problem asks to **assign explicit room IDs**, counting `peak` alone cannot output an assignment. You may need a heap tracking end times and room IDs, alongside release/reuse rules. Tie-breaking remains essential, though the output structure is richer than a single counter.

## 11. Common Mistakes

1. **Sorting only by timestamp without tie-breaking order.** `START`/`END` ordering can break `peak` even when timestamps are ascending.
2. **Assuming all intervals are half-open.** A specification including both endpoints requires `START` before `END` on ties.
3. **Treating `[t,t)` as an active interval.** A zero-length half-open interval is empty; failing to skip it can let `END` before `START` push `active` temporarily negative.
4. **Recording peak only at the end of a timestamp group for closed intervals.** Misses the state where all intervals are concurrently present right at the timestamp.
5. **Placing `QUERY` in the wrong phase.** A query at `t` must sit relative to other events according to exact domain semantics.
6. **Relying on stable sort as a business rule.** Sort stability cannot substitute for a comparator with proper priorities.
7. **Comparator using timestamp subtraction.** `a.time-b.time` can overflow, producing inconsistent comparisons; use `Long.compare` or `Comparator.comparingLong`.
8. **Forgetting endpoint boundaries.** `[s,e)` is active for `s ≤ t < e`, whereas `[s,e]` is active for `s ≤ t ≤ e`; a single inequality symbol changes tie behavior.
9. **Aggregating events when effects do not commute.** A sequence of `UPDATE`/`DELETE`/`QUERY` cannot always collapse into a net delta sum.
10. **Reading state mid-batch at equal timestamps and mistaking it for real state.** Define clearly after which phase state is observed.
11. **Using local wall-clock times unclear about time zones/DST.** If events span DST transitions or multiple time zones, normalize to unambiguously ordered instants (e.g., `Instant`) before comparing.
12. **Reporting `O(n)` for the whole algorithm when sorting is required.** Sweeping is `O(n)`, yet sorting `2n` events typically takes `O(n log n)`.
13. **Not validating invalid intervals.** If `start > end`, fail explicitly rather than silently emitting nonsensical events.
14. **Skipping tests with simultaneous events.** Back-to-back boundaries, many simultaneous `START`/`END`s, and empty intervals are mandatory tests.

## 12. Self-Check Exercises and Solutions

**Exercise 1.** How many rooms minimum do `[1,3)` and `[3,5)` require? **Answer:** 1 room, because at `t=3` the first interval is no longer active; process `END` before `START`.

**Exercise 2.** If the same two intervals in Exercise 1 become `[1,3]` and `[3,5]`, what is the maximum active count? **Answer:** 2; at `t=3` both closed intervals contain the point, so `START` precedes `END`.

**Exercise 3.** Given half-open intervals `[1,4),[2,4),[4,6),[4,5),[5,7)`, what is `active` after processing all events at `t=4`? **Answer:** `2`; there are two `END`s and two `START`s at that timestamp.

**Exercise 4.** Why should `[7,7)` be skipped in the half-open peak overlap algorithm? **Answer:** it represents an empty set of times. Emitting `END` and `START` and running `END` before `START` can temporarily make the count negative without representing a real interval.

**Exercise 5.** Given closed intervals `[1,4]` and `[4,6]`, if you only sum `(+1)` for `START` and `(-1)` for `END` and record state **after all events** at `t=4`, what might be missed? **Answer:** the peak of `2` right at `t=4`. State must be checked after `START`s and before `END`s.

**Exercise 6.** To query the count of half-open intervals active right at `t`, what is the order of `END`, `START`, `QUERY`? **Answer:** `END → START → QUERY`; the query must see newly started intervals and exclude newly ended ones.

**Exercise 7.** Given `n` intervals generating two events each, what is the complexity of sort + sweep? **Answer:** `O(n log n)` time and `O(n)` space to hold events, since `2n=O(n)`.

**Exercise 8.** Two `START` events share a timestamp but belong to different users. Must we sort by `id`? **Answer:** not if the problem only counts totals (two additions commute); if the system needs deterministic business execution or logging order, add a third key like `sequence` or `id` per specification.

**Exercise 9.** Why is `Comparator.comparingLong(Event::time)` safer than `(int)(a.time() - b.time())`? **Answer:** `long` subtraction can overflow for widely separated timestamps; narrowing to `int` loses further information. Ordered integer comparison APIs avoid this bug.

**Exercise 10.** Given a single closed interval `[3,3]` vs. a single half-open interval `[3,3)`, how do their peaks differ? **Answer:** closed gives `1`, half-open gives `0`, because one contains point `3` and the other is empty.

## 13. Checklist for Designing an Event-Processing Algorithm

Before writing code, answer:

1. **What is the unit of time/coordinate?** Integers, real timestamps, or `Instant`? Any time zone or equality issues?
2. **Do intervals include their right endpoint?** `[s,e)` or `[s,e]`? Are `s=e` intervals valid and what do they mean?
3. **Which event kinds exist?** `START`, `END`, `QUERY`, or other updates?
4. **What is the tie-breaking rule?** Write out the priority table for equal `time`, adding `sequence` if needed.
5. **When is state observed?** After each event, after all events at a timestamp, or at a `QUERY` phase?
6. **Can events be batched by timestamp?** Only batch updates whose mathematical properties preserve semantics.
7. **What is the sweep invariant?** Which set of intervals must `active` describe at each processed timestamp?
8. **Is complexity accounted for fully?** Include event creation, sorting, event memory, and output data?
9. **Have simultaneous-timestamp edge cases been tested?** Touching bounds, multiple simultaneous `START`/`END`s, zero-length intervals, empty arrays, invalid bounds, and large timestamps.

**Key takeaway:** event-processing algorithms must sort by **semantic order**, not just timestamp value. When multiple events share a timestamp, deciding `END`/`START`/`QUERY` precedence is **part of the specification and correctness proof**, not a minor implementation detail to overlook.