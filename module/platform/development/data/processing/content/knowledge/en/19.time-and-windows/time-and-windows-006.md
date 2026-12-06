# Count-Based Windows and Applicability Limits

## 1. When a Window Closes by Record Count, What Is Actually Guaranteed?

In **DATA_PROCESSING**, data passes through contract validation, normalization, filtering, transformation, grouping, joining, and aggregation. Java Collections and the Stream API work well to illustrate operations on finite sets; in streaming and distributed processing, those same operations must also manage state, windows, backpressure, retries, and checkpoints.

Not every aggregation needs a fixed time interval. Requirements also look like:

- Compute the average of **every 100 valid measurements** from a sensor.
- Compute a rolling average over the **last 10 transactions** per account.
- Split a stream of records into batches of **500 validated elements**, emitting one result per batch.
- Trigger an alert when **5 consecutive observations** from a device exceed a threshold.

These belong to **count-based windows** (*count windows*): boundaries are determined by **an element's relative ordinal position in an accepted sequence**, not automatically by a clock.

Example of a fixed count window of size 3:

~~~text
Valid inputs in order:  A B C D E F G H
Window 0:               [A B C]
Window 1:                     [D E F]
Window 2:                           [G H]  <- partial
~~~

If input continues arriving, the last window may wait for record I. If the source truly terminates and the contract permits, you can emit the partial window containing G and H. **End-of-input and temporary read pauses are not the same**: never close a window just because one micro-batch or one `poll` returned no additional records.

Count windows shine when **each element is a uniform observation unit** and the business cares about "the last N samples." However, they **guarantee no specific time span**, do not handle late-arriving events by themselves, and do not create a global order just because multiple workers read the same source.

This lesson moves from counting contracts, window variants, and Java 17 algorithms to applicability limits in batch, streaming, and distributed systems.

## 2. Distinguishing Count Windows, Time Windows, and Batch Size

| Criterion | Count window | Time window | Size-based batch/buffer |
| --- | --- | --- | --- |
| Primary boundary | Elements 1…N, N+1…2N, or last N elements | Event-time / processing-time span, e.g., 5 minutes | I/O / scheduling threshold, e.g., flush every 100 items |
| Requires ordering? | **Yes**, to decide which window an element enters | Needs time and window rules; arrival order may differ from event time | May only need enough buffered volume |
| Requires a clock? | Not needed to **define count boundaries** | Yes, per chosen time axis | May add a flush timeout |
| How long is one window? | Unbounded: could be milliseconds or hours | Fixed/variable per time definition | Depends on load and timeout |
| Late-arriving data | Can shift ordering/window membership if inserted retroactively | Handled via event time, watermarks, allowed lateness | Mainly affects flush timing |
| Best suited for | Last N samples/transactions, count-based batching | KPIs by minute, hour, day; time SLAs | I/O efficiency, load bounding, micro-batching |

**Common confusion:** "write a batch every 100 events" is a **write policy**. It matches a 100-element count window only if you also define **the element set, calculation, ordering, and window key**. The two concepts are not automatically equivalent: physical batches can change size upon retries or scaling, whereas a window's business output must preserve identical semantics.

### 2.1. Unbounded Duration Example

Sensor T1 sends 100 measurements in one second; sensor T2 sends one measurement every 30 minutes.

- With a **100-record** window, T1 completes almost instantaneously.
- T2 takes around **50 hours** to accumulate 100 samples at a steady rate, counting from sample 1 to sample 100.
- If T2 stops sending at sample 99, the window **never fills**.

Hence **count windows cannot fulfill a commitment like "a report every 5 minutes"** without adding a time policy for timeouts/partial emissions. Adding a timeout turns it into a **hybrid count-and-time window** with its own distinct semantics that must be documented.

## 3. Input Contract: "Which Records Are Counted?"

Before computing any window, define the **unit being counted**. Consider a pipeline with stages:

~~~mermaid
flowchart TD
    A["Events read from source"] --> B["Parse and validate"]
    B --> C["Normalize keys, numbers, timestamps"]
    C --> D["Resolve retries / duplicates"]
    D --> E["Filter by business criteria"]
    E --> F["Partition by key"]
    F --> G["Assign ordinals to accepted records"]
    G --> H["Count windowing"]
    H --> I["Aggregate and emit results"]
~~~

This flow chooses **valid, deduplicated, eligible records** as the counting unit. That is a common contract, **not a universal rule**: if measuring "error rate per 100 raw physical messages," you must count erroneous messages at the appropriate layer rather than dropping them before windowing.

Example data in source order:

~~~text
E01: value=10, valid
E02: value=20, valid
E02: resent with identical content
E03: missing required field
E04: value=30, valid
E05: value=40, valid
~~~

Under a window of 3 **unique valid records**, the first window is `[E01,E02,E04]`; the next window currently has `E05`. Counting raw messages groups differently. **Place filtering and deduplication accurately before or after the counting point according to the business goal**.

### 3.1. Do Not Reuse One Key for Every Concept

| Concept | Example | Purpose |
| --- | --- | --- |
| Event key | `(sourceId,eventId)` | Detect redeliveries |
| Entity key | `(tenantId,orderId)` | Select current order image/revision |
| Partition/window key | `(tenantId,deviceId)` | Give each device its own counting sequence |
| In-key ordinal | `ordinal = 1,2,3,…` | Determine window position by accepted sample count |
| Source position | `(topic,partition,offset)` | Resume reading after checkpoints |
| Event time | `eventTime` | Determine when the event occurred, if required |

Two events sharing an `orderId` can be two distinct valid state changes; never treat them as duplicates solely because `orderId` matches. Conversely, a retried `eventId` should usually not consume another count slot.

## 4. Variants of Count-Based Windows

Pick a key `k`. Let the sequence of accepted records in authoritative order be:

\[
x_{k,1},x_{k,2},\ldots,x_{k,m}.
\]

Here index `i` is the **per-key accepted ordinal**, not necessarily Kafka offset, source sequence, or timestamp. A source can have gaps in offsets due to other keys or filtered records.

### 4.1. Tumbling Count Window

Choose size `N>0`. The `j`-th window (0-indexed) contains:

\[
W_{k,j}=\left\{x_{k,i}\mid jN+1\le i\le (j+1)N\right\}.
\]

With `N=3`:

~~~text
Accepted ordinal for key A:   1   2   3 | 4   5   6 | 7   8   9
Observation:                 10  20  30 | 40  50  60 | 70  80  90
Window index:                    0      |     1      |     2
Sum:                            60      |    150     |    240
Count:                           3      |      3     |      3
~~~

Window index formula for a record with ordinal `i≥1`:

\[
windowIndex=\left\lfloor\frac{i-1}{N}\right\rfloor.
\]

**Windows do not overlap**, and each valid record contributes to **one** window. If the stream has only 8 records, the 3rd window has fewer than 3. Downstream policy decides whether to emit `(sum=150,count=2,complete=false)` for records 7 and 8 (here `70+80=150`).

### 4.2. Sliding/Rolling Count Window

Choose size `N=3` and the rule **on each new record**, emit a result over the **last 3 records for the same key** once 3 records exist:

~~~text
Ordinal:      1   2   3   4   5
Value:       10  20  30  40  50
After #3:   [10  20  30]         sum=60
After #4:       [20  30  40]     sum=90
After #5:           [30  40  50] sum=120
~~~

For `i≥N`, the window ending at ordinal `i` consists of `x_(i-N+1), …, x_i`.

Each element can belong to **multiple** sliding windows. Therefore, do not sum the sliding-window sums thinking it equals the sum of unique events. Above, `60+90+120=270` is not the sum of the five values (`150`).

Another option is **emitting provisional results before reaching N records**, e.g., returning a 1-sample average after sample 1 and a 2-sample average after sample 2. If chosen, tag it `partial`, because a "3-sample rolling average" does not yet have three samples.

### 4.3. Hopping Count Window

Choose **size N** and **step H**. For example `N=4, H=2`:

~~~text
Ordinal:     1  2  3  4  5  6  7  8
Window 0:   [1  2  3  4]
Window 1:         [3  4  5  6]
Window 2:               [5  6  7  8]
~~~

Zero-indexed, window `j` starts at `jH+1` and holds up to N elements:

\[
W_j=\left\{x_i\mid jH+1\le i\le jH+N\right\}.
\]

- `H=N`: equivalent to tumbling, non-overlapping.
- `H<N`: overlapping windows; one record can contribute to multiple results.
- `H>N`: creates **gaps** between windows where some records belong to no window; use only if explicitly intended.

Depending on the engine, "sliding count window" may mean size N stepping by 1, or something else. **Always document N, H, emission triggers, and partial policies**, rather than just writing "sliding window."

### 4.4. Per-Key vs. Global Count Windows

Suppose devices A and B interleave:

~~~text
Source stream: A1 B1 A2 B2 A3 A4 B3
For A:         A1 A2 A3 | A4...
For B:         B1 B2 B3
~~~

With `N=3` **per device**, A gets `[A1,A2,A3]` and B gets `[B1,B2,B3]`. If someone instead slices **all raw events** globally in threes, they get `[A1,B1,A2]` and `[B2,A3,A4]` — a **completely different** result.

Explicitly specify the **partition key**. In multi-tenant setups, keys usually must include `tenantId` so devices or accounts sharing codes across tenants are never mixed.

## 5. Practical Example: Readings from Two Sensors

Suppose we want the **sum every 3 valid measurements** keyed by `(tenantId,sensorId)`, alongside the **rolling sum of the last 3 measurements**.

Normalized, retry-deduplicated, and **per-key ordered** source:

| Global arrival order | Tenant | Sensor | In-sensor sequence | Value |
| ---: | --- | --- | ---: | ---: |
| 1 | A | S1 | 1 | 10 |
| 2 | B | S2 | 1 | 7 |
| 3 | A | S1 | 2 | 20 |
| 4 | B | S2 | 2 | 8 |
| 5 | A | S1 | 3 | 30 |
| 6 | B | S2 | 3 | 9 |
| 7 | A | S1 | 4 | 40 |
| 8 | A | S1 | 5 | 50 |

### 5.1. Tumbling Count Results, N=3

| Key | Window | First sequence | Last sequence | Sum | Count | Complete |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| (A,S1) | 0 | 1 | 3 | 60 | 3 | true |
| (B,S2) | 0 | 1 | 3 | 24 | 3 | true |
| (A,S1) | 1 | 4 | 5 | 90 | 2 | **false**, only if finite input ended and partials allowed |

In a **continuously running** stream, never emit A/S1's trailing window as complete. It can still receive sample 6.

### 5.2. Rolling Last-3 Results, N=3

| Key | Emission | First sequence | Last sequence | Sum | Count |
| --- | ---: | ---: | ---: | ---: | ---: |
| (A,S1) | 0 | 1 | 3 | 60 | 3 |
| (B,S2) | 0 | 1 | 3 | 24 | 3 |
| (A,S1) | 1 | 2 | 4 | 90 | 3 |
| (A,S1) | 2 | 3 | 5 | 120 | 3 |

A new rolling output is emitted whenever **another sample arrives for that key**. A's frequency is higher than B's, so A emits more often; there is no guarantee that "every sensor outputs once per minute."

## 6. Minimum State and Complexity

### 6.1. Tumbling Count with Sum/Count

When computing only **sum/count** over fixed window N, you do not have to store all N records. Each key can hold:

~~~text
key -> {
  completedWindowIndex,
  countInsideCurrentWindow,
  sumInsideCurrentWindow,
  firstSourcePosition,
  latestSourcePosition
}
~~~

Upon receiving a valid element:

1. Check source ordering/position per contract.
2. Compute `sumNew = sumOld + value` and `countNew = countOld + 1`.
3. If `countNew = N`, emit a complete result.
4. Reset state for the next window while preserving source checkpoint progress.

With `K` active keys, basic aggregation state is roughly **`O(K)`**; update cost for `sum/count` is **`O(1)` per element**. This assumes the aggregate updates incrementally and **does not need old elements for retraction**.

### 6.2. Rolling Last N

When each new sample pushes out the oldest sample, updating the sum in `O(1)` requires knowing the evicted value:

\[
sum_{new}=sum_{old}-oldest+incoming.
\]

An `ArrayDeque` (ring buffer/deque) holding up to N elements per key is a clean implementation. With K active keys, memory can reach **`O(KN)`** if each key retains N samples, excluding object overhead and emitted outputs.

For `min/max`, you cannot simply subtract a value from the current min; use a **monotonic deque**, ordered multiset, or retain samples to recompute. For **median, distinct count, or percentiles**, eviction/updates depend on the chosen data structure and duplicate semantics.

### 6.3. Hopping Count Can Demand Large State

When `N=100` and `H=1`, each record contributes to up to 100 complete windows by definition; a naive design keeping an accumulator per active window is expensive. For sums, a rolling sum/ring buffer computes efficiently. For non-invertible or non-retractable operators, storing raw elements or auxiliary structures may be required.

Performance optimizations **must never alter** window size, step, sample selection, or emitted results.

## 7. Java 17: Keyed Tumbling Count and Rolling Last-N

The self-contained example below runs on a **finite list**, simulating an established per-key order. It uses a `Map` to hold state by `(tenantId,sensorId)`, an `ArrayDeque` for rolling windows, and `Math.addExact/subtractExact` to guard against silent `long` overflow.

**Code contract:**

- `sequence` increases **strictly per key** and is assigned by an authoritative source/ingestion layer. Sequences need not be consecutive; gaps may hold filtered events.
- Input is already deduplicated, with no late events inserted into earlier positions. If an old or duplicate sequence appears, **the code throws**, instead of guessing how to rewrite historical windows.
- Windows count **accepted records** after validation and normalization; measurement values can be negative or positive.
- For tumbling, `finishPartial=true` is used only when **the finite input is known to have ended** or partials are contracted to be emitted. Rolling emits **only once N samples exist**, without emitting incomplete leading prefixes.
- The code has no source connector, sink transactions, durable checkpoints, or state TTL. Results accumulate in a `List` for demonstration; a real stream must write to a sink instead of retaining all outputs in RAM.

~~~java
import java.util.*;

public final class CountWindowExample {
    private CountWindowExample() {}

    public record Key(String tenantId, String sensorId) {}

    public record Observation(
            Key key,
            long sequence,
            long value) {}

    public record WindowResult(
            Key key,
            long windowIndex,
            long firstSequence,
            long lastSequence,
            long sum,
            long count,
            boolean complete) {}

    private static final class TumbleState {
        long lastSeenSequence = Long.MIN_VALUE;
        long firstSequence;
        long lastSequence;
        long completedWindows;
        long sum;
        int count;
    }

    private static final class RollingState {
        long lastSeenSequence = Long.MIN_VALUE;
        long emittedWindows;
        long sum;
        final ArrayDeque<Observation> buffer = new ArrayDeque<>();
    }

    private static void requireValid(
            Observation observation, int size) {
        Objects.requireNonNull(observation, "observation");
        Objects.requireNonNull(observation.key(), "key");
        if (size <= 0) {
            throw new IllegalArgumentException("size must be positive");
        }
        Key key = observation.key();
        if (key.tenantId() == null || key.tenantId().isBlank()
                || key.sensorId() == null || key.sensorId().isBlank()
                || observation.sequence() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid key or sequence: " + observation);
        }
    }

    // Tumbling: [1..N], [N+1..2N], ... per Key.
    public static List<WindowResult> tumbling(
            List<Observation> input,
            int size,
            boolean finishPartial) {

        Objects.requireNonNull(input, "input");
        if (size <= 0) {
            throw new IllegalArgumentException("size must be positive");
        }

        Map<Key, TumbleState> states = new LinkedHashMap<>();
        List<WindowResult> output = new ArrayList<>();

        for (Observation e : input) {
            requireValid(e, size);
            TumbleState state = states.computeIfAbsent(
                    e.key(), unused -> new TumbleState());

            if (e.sequence() <= state.lastSeenSequence) {
                throw new IllegalArgumentException(
                        "Duplicate/out-of-order sequence: " + e);
            }

            // Compute first so overflow never leaves partial state changes.
            long newSum = Math.addExact(state.sum, e.value());
            if (state.count == 0) {
                state.firstSequence = e.sequence();
            }
            state.lastSeenSequence = e.sequence();
            state.lastSequence = e.sequence();
            state.sum = newSum;
            state.count++;

            if (state.count == size) {
                output.add(new WindowResult(
                        e.key(),
                        state.completedWindows,
                        state.firstSequence,
                        state.lastSequence,
                        state.sum, state.count, true));
                state.completedWindows =
                        Math.addExact(state.completedWindows, 1L);
                state.count = 0;
                state.sum = 0L;
            }
        }

        // Only close incomplete windows when finite source truly
        // ends, NOT on an arbitrary micro-batch boundary.
        if (finishPartial) {
            for (var entry : states.entrySet()) {
                TumbleState state = entry.getValue();
                if (state.count > 0) {
                    output.add(new WindowResult(
                            entry.getKey(),
                            state.completedWindows,
                            state.firstSequence,
                            state.lastSequence,
                            state.sum, state.count, false));
                }
            }
        }
        return List.copyOf(output);
    }

    // Rolling: emit result for last N observations after each
    // new observation, only when buffer has N elements.
    public static List<WindowResult> rolling(
            List<Observation> input, int size) {

        Objects.requireNonNull(input, "input");
        if (size <= 0) {
            throw new IllegalArgumentException("size must be positive");
        }

        Map<Key, RollingState> states = new HashMap<>();
        List<WindowResult> output = new ArrayList<>();

        for (Observation e : input) {
            requireValid(e, size);
            RollingState state = states.computeIfAbsent(
                    e.key(), unused -> new RollingState());

            if (e.sequence() <= state.lastSeenSequence) {
                throw new IllegalArgumentException(
                        "Duplicate/out-of-order sequence: " + e);
            }

            Observation oldest =
                    state.buffer.size() == size
                            ? state.buffer.peekFirst() : null;

            long base = oldest == null
                    ? state.sum
                    : Math.subtractExact(
                            state.sum, oldest.value());
            long newSum = Math.addExact(base, e.value());

            if (oldest != null) {
                state.buffer.removeFirst();
            }
            state.buffer.addLast(e);
            state.sum = newSum;
            state.lastSeenSequence = e.sequence();

            if (state.buffer.size() == size) {
                output.add(new WindowResult(
                        e.key(),
                        state.emittedWindows,
                        state.buffer.peekFirst().sequence(),
                        e.sequence(),
                        state.sum, size, true));
                state.emittedWindows =
                        Math.addExact(state.emittedWindows, 1L);
            }
        }
        return List.copyOf(output);
    }

    public static void main(String[] args) {
        Key a = new Key("A", "S1");
        Key b = new Key("B", "S2");

        List<Observation> observations = List.of(
                new Observation(a, 1, 10),
                new Observation(b, 1, 7),
                new Observation(a, 2, 20),
                new Observation(b, 2, 8),
                new Observation(a, 3, 30),
                new Observation(b, 3, 9),
                new Observation(a, 4, 40),
                new Observation(a, 5, 50));

        System.out.println("TUMBLING (with final partial):");
        tumbling(observations, 3, true)
                .forEach(System.out::println);

        System.out.println("ROLLING (full windows only):");
        rolling(observations, 3)
                .forEach(System.out::println);
    }
}
~~~

### 7.1. Expected Output

Tumbling section:

~~~text
WindowResult[key=Key[tenantId=A, sensorId=S1], windowIndex=0, firstSequence=1, lastSequence=3, sum=60, count=3, complete=true]
WindowResult[key=Key[tenantId=B, sensorId=S2], windowIndex=0, firstSequence=1, lastSequence=3, sum=24, count=3, complete=true]
WindowResult[key=Key[tenantId=A, sensorId=S1], windowIndex=1, firstSequence=4, lastSequence=5, sum=90, count=2, complete=false]
~~~

Rolling section:

~~~text
WindowResult[key=Key[tenantId=A, sensorId=S1], windowIndex=0, firstSequence=1, lastSequence=3, sum=60, count=3, complete=true]
WindowResult[key=Key[tenantId=B, sensorId=S2], windowIndex=0, firstSequence=1, lastSequence=3, sum=24, count=3, complete=true]
WindowResult[key=Key[tenantId=A, sensorId=S1], windowIndex=1, firstSequence=2, lastSequence=4, sum=90, count=3, complete=true]
WindowResult[key=Key[tenantId=A, sensorId=S1], windowIndex=2, firstSequence=3, lastSequence=5, sum=120, count=3, complete=true]
~~~

With `tumbling(observations,3,false)`, **A/S1's incomplete window does not appear** in the result list; in a continuous stream, that state must be retained to accept the next sample. In the finite example, the function returns results without returning state, so it cannot resume across calls. For micro-batches, encapsulate `TumbleState`/`RollingState` in a stateful operator spanning calls or use a keyed state backend.

### 7.2. Why Not Use `Stream.sorted()` and Group in Threes Directly?

`Stream.sorted()` sorts a finite collection; on an unbounded stream, it cannot know when enough data has arrived to emit globally sorted results. Building **per-key** count windows requires a pre-defined source ordering and distribution routing ensuring all items for a key arrive in order.

In the example, `sequence` is merely **proof of source-committed order**; windows use the **accepted sample's ordinal**, not `floor(sequence/3)`. If sequences have gaps from filtered records or other keys, dividing `sequence` by 3 creates wrong groupings.

### 7.3. Why Use `Math.addExact` and `Math.subtractExact`?

`long` has a bounded range. Summing many large samples can overflow silently to negative or wrong values without throwing. `Math.addExact` detects overflow so the pipeline can halt or route to error handling per policy. For financial decimals, use **BigDecimal** or integer minor units with explicit rounding rules; choosing numeric types is **independent** of choosing window shapes.

In production, state and output must commit consistently: emitting a complete result and crashing before checkpointing can re-emit the same window. Sink idempotency and output keys are separate guarantees not provided by the Java demo.

## 8. Authoritative Ordering Is the Hardest Constraint

A count window always requires defining **the i-th sample**. In real systems, at least three orderings can differ:

1. **Occurrence order** by `eventTime`, which can have ties.
2. **Source publication order** by sequence, log position, or partition offset.
3. **Worker receipt/processing order** after networks, queues, retries, and rebalances.

### 8.1. Same Values, Different Order Changes Results

With N=3 and two sequences holding the same 6 values:

~~~text
Order A:  10 20 30 | 40 50 60 -> sums: 60, 150
Order B:  10 20 40 | 30 50 60 -> sums: 70, 140
~~~

**The grand total remains 210**, yet individual windows differ. Hence count-window outputs **are not permutation-invariant**: reordering inputs shifts windows without adding or removing records.

With a rolling sum of N=3, reordering changes *the latest window*; that is inherent to the algorithm, not an arithmetic bug.

### 8.2. Timestamps Do Not Establish a Unique Order

Two events with identical `eventTime` need a stable tie-breaker if defining "first N occurring events." You can use `(eventTime, sourceSequence, eventId)` when fields are unique and semantically sound. Still, **late timestamps** may require retroactive insertion among already-processed events, shifting the boundaries of every downstream window.

A count window operating on **authoritative partition arrival order** avoids re-sorting by event time; in that case, the business must accept that "last N samples" means **last N samples read/accepted in source order**, not necessarily the last N events that occurred.

### 8.3. Offset, Sequence, and Ordinal Are Different

Suppose sensor A's events sit at Kafka offsets `101, 105, 109` because intervening offsets belong to sensor B. With N=3, they form **one count window for A**, even though offsets are non-contiguous. Window index is based on valid events entering the operator per key, not directly on `offset / 3`.

If a multi-partition source needs a **global** count window, you must supply an **authoritative global sequence** or a central ordering layer before counting. "Whichever worker receives it first" is not stable when worker counts or network delays vary.

## 9. Late Data, Duplicates, and Edits

### 9.1. Late Events Alter Count-Window Meaning

For emitted 3-record windows:

~~~text
Desired event-time order: A B C | D E F
Record X occurred between B and C but arrives only after F was processed.
~~~

If the contract mandates **event-time order**, inserting X in the middle turns groups into:

~~~text
A B X | C D E | F...
~~~

Not only does the window containing X change, **every subsequent boundary shifts**. This differs from time windows with fixed clock boundaries; late events in time windows affect only the time buckets they belong to, without shifting every other window's boundaries.

Therefore, count windows do not solve late events automatically with watermarks. Watermarks estimate event-time progress, yet **do not offer a safe insertion point into already-published count windows** unless the system adds buffering/reordering and explicit completion criteria.

Design options:

- **Source order:** accept late events as new elements where they appear; never rewrite old windows, accepting that semantics are not "last N by event time."
- **Sort by event time before windowing:** buffer long enough to reorder under watermark/lateness rules, accepting latency and retention limits. Out-of-bounds events go to error/correction paths.
- **Recompute/backfill:** when historical order must be fixed, recompute affected windows from an ordered snapshot and publish a new version.
- **Switch to time windows:** if the real goal is minute/hour KPIs, use time windows instead of forcing count windows.

### 9.2. Redeliveries Must Not Consume Count Slots Unintentionally

If E02 is redelivered on retry:

~~~text
Raw source:  E01 E02 E02 E03 E04
After dedup: E01 E02 E03 E04
~~~

With `N=3`, the true first window of unique events is `[E01,E02,E03]`. Counting duplicate E02 as a separate record yields `[E01,E02,E02]`, pushing `E03` into the next window. **The error is not just in counts or sums; it shifts every boundary.**

Conversely, if the business wants to count **physical message deliveries**, each receipt may be counted; state that intent clearly from the start.

### 9.3. Updating or Deleting Already-Windowed Records

Suppose entity key DH01 receives a revision changing its amount after a count window was published. For "current order status of the last N orders," decide:

- Does DH01 **keep its old position** when its revision changes, or does the new revision count as a **new element**?
- If DH01 is deleted, does the window **shrink and pull the next element in**?
- If an element has expired from retention, is enough data retained to revise the old window?

If you cannot answer these, applying count windows over a **mutable changelog** is risky. Build an **entity state table** first and pick the latest N entities under a stable ordering, or choose a more suitable aggregation.

## 10. Emission: Full, Partial, and Long Waits

A design typically separates two layers:

- **Business window boundary:** "every 100 valid records per key."
- **Result emission policy:** "emit upon reaching 100, at end-of-source, or on timer."

### 10.1. How Should Incomplete Windows Be Handled?

| Situation | Valid option | Note |
| --- | --- | --- |
| Finite batch exhausted | Emit partial or keep only full N | State explicitly whether remainders are dropped |
| Continuous stream waiting for samples | Hold state or emit provisional snapshot | Never label an incomplete window complete |
| Stream partition formally ended | Flush partial per end-of-stream policy | Confirm source truly terminated |
| Device silent for a long time | Timer/timeout emits partial and starts next window | This is a **hybrid count-or-time window** |
| Micro-batch reads 50 samples | Carry state across micro-batches | **Micro-batch is not** a business boundary |

If a system specifies "100 samples **or** at most 10 seconds," a window can emit with 17 samples on timeout. You can then no longer claim every window has 100 samples. Emit `emitReason=COUNT_REACHED/TIMEOUT/END_OF_INPUT` and `complete` or `partial` in output metadata.

### 10.2. How Window Numbering Affects Retries

An output key might be `(streamId, sourceGeneration, partitionKey, windowIndex, ruleVersion)`. When `windowIndex` counts from the start over a stably ordered source, retrying the same input produces identical output keys. However, changing filtering/dedup rules or inserting historical events **shifts all downstream indexes**.

Never use a random `attemptId` as the business result's unique key if retries must overwrite the same window. When republishing after backfill, **version results** and define replacement precedence.

### 10.3. Do Not Assume Timers Measure Event Time

A timer "flush partial after 10 seconds without events" typically measures **processing/ingestion time**, not a 10-second event-time span. Sources recovering from network outages can deliver a burst of old events in milliseconds; receipt-based timers say nothing about when those events occurred.

If reporting requires **event time**, use event-time windows, watermarks, and appropriate allowed lateness rather than bolting timers onto count windows.

## 11. Batch, Micro-Batch, and Streaming: Preserving State Across Physical Boundaries

### 11.1. Finite Batch

With 8 records and `N=3`, there are 2 full windows and 1 partial window. If input is split across two files:

~~~text
File 1: A B C D
File 2: E F G H
~~~

Do not process each file independently into `[A B C]` + `[D]` and `[E F G]` + `[H]` if **the business window crosses file boundaries**. The true windows are `[A B C]`, `[D E F]`, and `[G H]` across the full input.

If each file **truly** represents a separate source session and the contract specifies resetting windows per file, computing separately is valid; document the reset in the problem definition. Never let accidental file splits act as count-window boundaries without agreement.

### 11.2. Micro-Batch

An operator reads 40 records in micro-batch 1 and 70 records in micro-batch 2, with `N=100`:

- After micro-batch 1: state holds 40 samples.
- In micro-batch 2, the first 60 samples close the first window (100 samples).
- The remaining 10 samples start the second window and carry over to the next micro-batch.

Resetting state to zero on every run produces windows of 40 and 70 or drops remainders, which **is not equivalent** to a stream-wide 100-count window.

### 11.3. Continuous Streaming

A streaming source may never terminate. Per-key state must persist across deliveries, preserving `windowIndex`, `count`, `sum`, and ring buffers for rolling windows. Define explicit policies for keys that go inactive.

**Watermarks** govern **event-time** completion in time windows; they do not know when a sensor will reach 100 samples. If timely emissions are needed when a sensor goes silent, add timers/partials/hybrid rules or revise the requirement.

## 12. Distributed Processing: Keyed Counting vs. Global Counting

### 12.1. Each Key Needs a Stable Processing Order

When scaling a pipeline across multiple workers, partition by `(tenantId,sensorId)` so every event for a sensor goes to a single **stateful owner**. If two workers independently count from ordinal 1 for the same sensor without an ordering merge, they emit two colliding window 0s.

In many stream engines, keyed operator state follows partitions with checkpointing and rebalancing. Still, **correctness depends** on source ordering, retry protection, and consistent ownership handoff.

### 12.2. Global Count Windows Require Stronger Guarantees

Across independent partitions, per-partition offsets do not define a global record order. To achieve "every 100 records **system-wide**," you need:

1. A source/event **global sequence** assigned in authoritative order, or
2. A centralized ordering stage before windowing, or
3. A different contract accepting arrival/processing-based grouping with non-reproducible results.

A centralized ordering stage easily becomes a **bottleneck**; weigh its cost against its benefit. Never treat `parallelStream().forEach(...)` or merged results from multiple workers as a stable global order.

### 12.3. Scaling Workers and Key Ownership

During rebalance, state—including **current ordinal, sum/count, rolling elements, and relevant dedup state**—must migrate accurately to the new owner. Migrating `sum` while losing `count` causes the next window to close after the wrong number of samples. Retaining `count` while losing the ring buffer leaves rolling sums unable to subtract the oldest value.

A checkpoint might contain:

~~~yaml
source:
  stream: sensor-readings
  generation: v2
  next_offsets:
    partition_0: 210
    partition_1: 175
keyed_state:
  key: "(A,S1)"
  count_window_size: 3
  completed_windows: 1
  open_count: 2
  open_sum: 90
  rolling_values: [30, 40, 50]
  rolling_sum: 120
  last_accepted_sequence: 5
rule_version: count-windows-v1
~~~

This is an **illustrative metadata structure**, not a real engine's checkpoint format. Components must belong to **a single consistent cut**; the example combines two independent calculations' state for clarity. In real systems, rolling buffers and open tumbling state must correspond exactly to committed events at the matching offsets.

## 13. Checkpoints, Replay, and Idempotent Output

Suppose window 0 of sensor A collects 3 samples and writes `sum=60` to the sink, then crashes **before the new checkpoint commits**. Upon restart, the reader may redeliver sample 3.

If the operator counts it as sample 4, it corrupts the next window or re-emits window 0. Therefore ensure:

- Sources replay from **committed positions**, not merely read positions.
- State and source positions snapshot at **the same boundary**.
- Duplicate events are detected via source position/`eventId`, or operators and sinks handle reprocessing safely.
- Window outputs carry **stable keys**; sinks execute upserts, transactions, or idempotent writes as required.
- Failures between sink writes and checkpoints do not produce duplicated business outputs on replay.

### 13.1. Fault-Injection Tests

Scenarios to simulate:

~~~text
A. Crash before receiving sample N.
B. Crash after updating count=N but before emitting output.
C. Crash after emitting output but before committing checkpoint.
D. Crash while old worker loses partition ownership and new worker starts.
E. Crash while micro-batch holds an incomplete N-1 sample window.
~~~

Never claim **end-to-end exactly-once** merely because code uses `HashMap` and `ArrayDeque` or the source tracks offsets. Guarantees depend on the full path: connector, state backend, checkpoint, and sink.

### 13.2. Terminal State Is Not Just the Sum

Two streams with identical `sum=60` can have different element counts:

~~~text
Case A: [10,20,30] -> sum=60, count=3
Case B: [60]       -> sum=60, count=1
~~~

Restoring only `sum=60` leaves you unable to tell whether the window has reached 3 samples. Persist **count/ordinal** and all state needed to resume. For sliding windows, retain elements inside the window or an equivalent structure with full information.

## 14. Resources and Backpressure: Window Size Is Not a Global Memory Bound

### 14.1. Key Count Must Also Be Bounded

Tumbling sum/count needs only a few fields per key, yet millions of inactive sensor keys still blow up state. Rolling `N=1000` across 100,000 keys can retain **100 million samples**, before object overhead, indexes, queues, and snapshots.

Metrics to track:

| Metric | Meaning |
| --- | --- |
| `active_key_count` | Keys currently holding state |
| `open_window_count` | Windows not yet eligible to emit |
| `open_window_age` | How long a window has waited despite incomplete count |
| `records_in_open_windows` | Elements/state awaiting window closure |
| `rolling_buffer_elements` | Total elements held in per-key deques |
| `windows_emitted` / `partial_windows` | Full and partial results emitted |
| `duplicate_dropped` / `out_of_order_rejected` | Ordering/deduplication issues |
| `state_bytes` / `checkpoint_duration` | Cost of storing and restoring state |
| `queue_depth` / `input_lag` | Processing pressure vs. source |
| `sink_retry_count` | Results needing redelivery |
| `late_event_count` | Events late under time rules |

Count windows bound **samples per window** when implemented properly; they do **not** bound key count, active windows, dedup history length, or queued outputs.

### 14.2. State TTL Can Change Results

If after 30 minutes of silence the system silently deletes `open_count=2` for sensor S1, sample 3 arriving later starts over at 1 instead of finishing the old window. That is a **contract change**, not just a RAM optimization.

Options:

- Retain state until N arrives if resource limits permit.
- Upon TTL expiry, **emit a tracked partial** and open a new window.
- Spill state to durable storage and restore when the key resumes.
- Define a **session reset** after inactivity if business semantics genuinely call for sessionized windows.

Never use silent auto-eviction and still claim "every N consecutive samples across all history."

### 14.3. Backpressure and Bursts

If sources emit faster than aggregation/sink throughput, queue backlogs grow. With a source at 1,000 records/sec and processing capacity at 700 records/sec, idealized backlog grows by 300 records/sec; an initially empty 3,000-record queue fills in about **10 seconds**.

Bounded queues and upstream throttling protect RAM, yet **never drop valid samples** if doing so shifts windows and corrupts metrics. If dropping is unavoidable, enforce an explicit sampling or loss-tolerant contract where `N` means N samples **after sampling**, not N source-emitted messages.

## 15. When Should and Shouldn't You Use Count Windows?

| Requirement | Suitable for count window? | Reason |
| --- | --- | --- |
| Average of last 20 readings per device | **Yes**, if per-device order is clear and retention fits | Rolling last-N matches exact semantics |
| Produce a batch output every 500 valid transactions | **Conditionally** | Must lock down partial/retry handling and sink |
| Revenue report by calendar hour | **Do not replace time windows** | 500 transactions could span many hours |
| P99 latency over 1 minute | **Time window fits better** | Count N grabs N samples, guarantees no 1-minute span |
| Monitor 5 consecutive failures | **Yes**, with stable order and clear "consecutive" rule | Rolling N or sequence state works |
| Count all events globally across partitions | **Insufficient alone** | Needs global ordering or revised contract |
| Frequent late arrivals sorted by event time | **High risk** | Historical insertions shift all window boundaries |
| Count unique events on at-least-once sources | **Conditionally** | Dedup before counting; checkpoints/idempotent sink |
| Must return results at least every 10 seconds | **Insufficient alone** | Window may stay incomplete when source is quiet |
| Must remain deterministic after worker scaling | **Conditionally** | Partitioning, ordering, state/replay must align |

**Selection rule:** use count windows when the business question asks for **"N observation units under a fixed order."** Use time windows when the question truly asks for **"all observations within a time interval."** Use batch size solely to reduce I/O overhead. Combine both when needing caps on both count and wait time, while documenting and accepting partial results.

## 16. Common Design Pitfalls

**1. Dividing offset by N to infer per-key windows.** Offsets span multiple keys and filtered rows; per-key ordinals are not offsets.

**2. Deduplicating after counting.** Redeliveries push subsequent items into wrong windows. Deduplication by business unit must precede counting.

**3. Forgetting partition keys.** Sensor windows mix across tenants or distinct devices.

**4. Using `parallelStream().forEach` and trusting callback order.** Workers finish out of order; explicitly design ordering and state ownership.

**5. Closing partials on every micro-batch boundary.** Physical batch boundaries are not business window boundaries.

**6. Using count windows for "every 5 minutes."** Varying source rates mean N elements span unpredictable durations.

**7. Omitting a deque for rolling sums while trying to evict old items.** Without retaining prior values or an equivalent structure, rolling updates fail.

**8. TTL silently deleting open windows.** Resets counts and breaks replay equivalence.

**9. Treating watermarks as "N records reached."** Watermarks track event-time progress, not per-key counts.

**10. Treating emitted window results as committed.** Crashes before checkpoints cause re-emissions; ensure output keys and checkpoint/sink boundaries align.

**11. Summing sliding-window totals to get unique event totals.** Samples appear in multiple windows, causing double-counting if overlap is ignored.

**12. Ignoring record edits or deletions.** Mutable data requires specifying whether edits replace old slots or append new items; append-only logic fails.

## 17. Testing Count Windows

### 17.1. Test Matrix

| Case | Outcome to verify |
| --- | --- |
| `N <= 0` | Reject parameter |
| Zero records | Emit no windows |
| Record count equals N | Emit one complete window |
| Record count is a multiple of N | No trailing partial |
| `N+2` records with `N=3` | One full window and a 2-record partial |
| Two interleaved keys | Each key tracks its own ordinal |
| Valid zero-amount order | Count increments, sum stays unchanged |
| Allowed negative measurements | Sum adds accurately without false rejection |
| Retry with same `eventId` | Does not shift boundaries under dedup contract |
| Stale or duplicate sequence | Throws error or reorders per policy, never silently counts as new |
| Rolling `N=3` on 5 samples | Emits 3 full windows with exact sums |
| `N=1` | Every record forms a complete window |
| `N` larger than total samples | Partial only if permitted |
| Different chunk/file/micro-batch splits | Identical output when operator retains cross-chunk state |
| Worker rebalance | Preserves ordinals, deques, and source progress consistently |
| TTL expires before reaching N | Follows partial/reset/restore policy |
| `long` overflow | Caught by exact arithmetic |
| Late event inserted by event time | Non-mutable policy or recompute/versioning |
| Crash before/after output and checkpoint | No dropped or duplicated committed windows |
| Full queue / backpressure | No valid samples dropped outside policy |
| Time vs. count window comparison | Never confuse count boundaries with time boundaries |

### 17.2. Key Invariants

For **tumbling count** on a closed, finite, deduplicated, properly ordered stream:

1. Every accepted element belongs to **exactly one** window, if remainders are included.
2. Every complete window has `count=N`; only a trailing partial has count from 1 to `N−1`.
3. Total count across all windows (including published partials) equals total accepted valid elements.
4. Total sum across windows equals the sum of accepted input values when using overflow-free arithmetic and retaining partials.
5. Given identical inputs and per-key order, changing batch size or worker count **must not alter window contents**.
6. If partials are not emitted, output count sums only full windows; **the remainder must stay in state** if the stream continues.

For **rolling last-N**:

1. The first full window emits upon receiving **sample N** of a key.
2. Every subsequent sample emits a new window when step is 1.
3. Each full window holds the exact last N elements in established order.
4. The oldest element is evicted once and the new element added once.
5. Window totals must **never** be treated as a sum of unique samples due to overlap.

### 17.3. Mini Java Test

~~~java
// Place in a test method or JShell alongside
// the CountWindowExample class from Section 7.
var key = new CountWindowExample.Key("T", "S");
var input = java.util.List.of(
        new CountWindowExample.Observation(key, 1, 10),
        new CountWindowExample.Observation(key, 2, 20),
        new CountWindowExample.Observation(key, 3, 30),
        new CountWindowExample.Observation(key, 4, 40),
        new CountWindowExample.Observation(key, 5, 50));

var tumbling = CountWindowExample.tumbling(input, 3, true);
if (tumbling.size() != 2
        || tumbling.get(0).sum() != 60L
        || tumbling.get(0).count() != 3L
        || !tumbling.get(0).complete()
        || tumbling.get(1).sum() != 90L
        || tumbling.get(1).count() != 2L
        || tumbling.get(1).complete()) {
    throw new AssertionError("Wrong tumbling count windows");
}

var rolling = CountWindowExample.rolling(input, 3);
if (rolling.size() != 3
        || rolling.get(0).sum() != 60L
        || rolling.get(1).sum() != 90L
        || rolling.get(2).sum() != 120L) {
    throw new AssertionError("Wrong rolling last-N windows");
}
~~~

In real implementations, use JUnit and add tests for **multi-tenancy**, duplicate event IDs, stale sequences, worker pauses, partition count changes, checkpoints missing state, partials after EOF, timeouts, and reconciliation against a reference calculation over a sorted snapshot. The Java examples here illustrate algorithms; they **do not** substitute for integration testing or subsequent dedicated Content QA.

## 18. Worked Practice Exercises

A system receives accepted measurements for device A in order:

~~~text
Value:   5, 10, 0, 20, 15, 30, 40
Ordinal: 1,  2, 3,  4,  5,  6,  7
~~~

**Question 1.** With tumbling `N=3`, what are the sums and counts of the complete windows?

**Answer:** `[5,10,0] -> (sum=15,count=3)` and `[20,15,30] -> (sum=65,count=3)`. Zero is still a valid measurement and occupies a count slot.

**Question 2.** How is sample 7 handled?

**Answer:** It opens the third window with `(sum=40,count=1)`. If the stream continues, hold state and wait. If the batch truly ended and partials are allowed, emit `complete=false`; never label it a complete three-sample window.

**Question 3.** With rolling last-3 emitting only when full, what are the sums?

**Answer:** `15` (samples 1–3), `30` (2–4: 10+0+20), `35` (3–5: 0+20+15), `65` (4–6: 20+15+30), `85` (5–7: 15+30+40). There are **5** full results, equal to `7-3+1`.

**Question 4.** If a duplicate retry of a sample with value 10 arrives before counting, does it take ordinal 3?

**Answer:** No, if the task counts N **unique valid measurements**. Deduplicate by authoritative event key before counting. Counting N raw message receipts requires explicitly stating a different contract.

**Question 5.** If sample 4 has an older event time than sample 2 yet arrives later, which order determines the windows?

**Answer:** It depends on the contract. Under **source/acceptance order**, sample 4 stays ordinal 4. Under **event time**, you need a total order, buffering/reordering, and a late-data policy; you cannot insert it into an already-emitted window without accounting for shifted boundaries.

**Question 6.** Device A sends 100 samples per minute while device B sends one per hour. With `N=100`, can you promise outputs every minute for both?

**Answer:** No. Count windows depend on event arrival rates. If time deadlines are required, use time windows or a hybrid with defined partials and timers.

**Question 7.** Two workers process the same device and each starts counting from ordinal 1. Are results guaranteed correct?

**Answer:** No. You need per-key ordering/ownership, accurate state/checkpoint migration on rebalance, or an authoritative ordering/merging layer; merely splitting samples across workers fails to preserve boundaries.

**Question 8.** Why is saving only `sum` in a checkpoint insufficient to recover a tumbling count window?

**Answer:** You would not know how many samples were accumulated, the window index, or which source position was accepted. At least count/ordinal, state, and a matching cursor are required; rolling windows also need prior sample values to slide.

**Question 9.** With hopping `N=4,H=2`, how many windows can sample 3 belong to?

**Answer:** It belongs to `[1,2,3,4]` and `[3,4,5,6]`, i.e., **two** windows under these rules. Because of overlap, window totals do not sum to the unique event total.

## 19. Checklist for Selecting Windows and Verifying Limits

Before taking count windows into production, answer clearly:

- **Counting unit:** physical message, deduplicated event, valid measurement, or entity state?
- **Key:** windowed per tenant, device, account, or globally across the source?
- **Order:** source sequence, partition offset, or event-time order? How are ties/reordering handled?
- **Configuration:** N, H, tumbling/rolling/hopping, and full/partial emission rules?
- **Boundaries:** reset on EOF, session, session timeout, or never reset?
- **Late data:** append at end in source order, bounded reorder buffer, or backfill/versioning?
- **Updates:** do edits/deletions replace old slots, append new items, or get disallowed?
- **State:** `sum/count`, N-sample deque, dedup IDs, TTL, and key-count caps?
- **Recovery:** do checkpoints cover count, ordinal, buffers, source positions, and sink commits?
- **Distribution:** are per-key ownership, rebalancing, and global ordering pinned down?
- **Resources:** how are queues/backpressure, hot keys, memory, and starved keys monitored?
- **Reconciliation:** have you tested varying batch sizes/worker counts, replays, duplicates, out-of-order arrivals, and partials?

**Conclusion:** **Count-based windows** make sense when analyzing **N samples under a defined order**, not when representing fixed spans of wall or event time. Tumbling produces non-overlapping groups of N elements, rolling continuously evaluates the last N elements, and hopping decouples window size from step size. In DATA_PROCESSING pipelines, correctness hinges on locking down **which records are counted, which key owns ordering, partials, retries, late events, state, and checkpoints**. Understanding these limits lets you pick count windows appropriately and preserve correctness across Java Collections/Stream API, batch, streaming, and distributed execution.
