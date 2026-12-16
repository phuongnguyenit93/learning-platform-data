# Positional Pairing with zip

In dataflow programming, many pipelines receive data from two or more independent sources and need to combine them into one result. **`zip`** is a composition operation that pairs elements by position: the first element of source A is paired with the first element of source B, the second with the second, and so on.

For example, two streams containing student names and scores in the same order can be combined into a stream of `(name, score)` results. The `zip` operation does not match students by name, does not pair by timestamp, and does not wait for values to "arrive at the same time." It pairs by **corresponding position in each stream**.

This lesson belongs to the **Stream Composition** chapter of the `DATAFLOW_PROGRAMMING` module, focusing on `zip` semantics, pairing conditions, behavior when sources differ in length or rate, and how to apply it in Java, `CompletableFuture`, and Reactive Streams.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the rule for pairing the `i`-th element of each source into a single result.
2. Determine the output count of `zip` on finite sources and explain what happens when one source completes early.
3. Distinguish `zip` from `merge`, `concat`, `combineLatest`, and keyed/time-based `join`.
4. Design multi-stream pairing across sources with different emission rates, understanding buffers, demand, and backpressure.
5. Use Java examples to pair lists, `CompletableFuture.thenCombine` to combine two single results, and Reactor `Flux.zip` to pair streams.
6. Recognize risks of order drift, missing data, duplicates, source errors, and side effects when composing streams.

## 2. Semantics of zip

### 2.1. Pairing by Logical Index

Given two finite streams:

\[
A=[a_1,a_2,\ldots,a_m]
\]

\[
B=[b_1,b_2,\ldots,b_n]
\]

The `zip` operation produces pairs:

\[
\operatorname{zip}(A,B)
=[(a_1,b_1),(a_2,b_2),\ldots,(a_k,b_k)]
\]

where:

\[
k=\min(m,n)
\]

This is the standard rule for `zip` over finite sources: a pair is emitted only when **every source has a corresponding element**. Excess elements in the longer source cannot form pairs and typically do not appear in the output; exact cancellation/consumption of remaining elements depends on the library.

Example:

| Position | Stream A: name | Stream B: score | Zip result |
| ---: | --- | ---: | --- |
| 1 | An | 8 | (An, 8) |
| 2 | Bình | 9 | (Bình, 9) |
| 3 | Chi | 7 | (Chi, 7) |
| 4 | Dũng | — | No pair |

With `A` having 4 elements and `B` having 3 elements, the output has 3 pairs. The value Dũng has no corresponding score element, so it is not paired.

~~~mermaid
flowchart LR
    A["A: An, Bình, Chi, Dũng"] --> Z["zip by position"]
    B["B: 8, 9, 7"] --> Z
    Z --> O["(An,8), (Bình,9), (Chi,7)"]
~~~

### 2.2. Zipping More Than Two Sources

With `r` finite sources, `zip` creates a tuple only when all sources have an element at the next position:

\[
\operatorname{zip}(S_1,\ldots,S_r)
\]

The maximum number of output tuples is:

\[
k=\min(|S_1|,\ldots,|S_r|)
\]

Example pairing three streams—`productId`, `quantity`, and `unitPrice`:

~~~text
productId:  [P-01, P-02, P-03]
quantity:   [2,    1,    4   ]
unitPrice:  [5.00, 8.00, 3.50]

zip → [(P-01, 2, 5.00),
       (P-02, 1, 8.00),
       (P-03, 4, 3.50)]
~~~

The result can be mapped further into order line items. However, positional pairing is valid only when all three sources were produced under **the same ordering rule and the same positional meaning**.

### 2.3. Position Is Not Arrival Time

Two asynchronous sources can emit elements at different times:

~~~text
Time           Source A          Source B          Zip output
t1             A1                —                 —
t2             A2                B1                (A1, B1)
t3             —                 B2                (A2, B2)
t4             A3                B3                (A3, B3)
~~~

When B1 arrives at t2, `zip` pairs B1 with A1, which was buffered from t1. It does not pair A2 with B1 just because those two elements arrived close in time.

**Core rule:** `zip` pairs according to each source's element sequence; emission timing only affects when a pair can be produced, not which elements correspond.

~~~mermaid
sequenceDiagram
    participant A as Source A
    participant B as Source B
    participant Z as zip
    A->>Z: A1
    A->>Z: A2
    Note over Z: Hold A1, A2 in queue
    B->>Z: B1
    Z-->>Z: Pair A1 with B1
    B->>Z: B2
    Z-->>Z: Pair A2 with B2
~~~

## 3. Practical Example: Pairing Sensor Readings

A system has two sources emitting measurements in the same sampling order:

- Temperature stream: `T1, T2, T3`.
- Humidity stream: `H1, H2, H3`.

Each pair forms an environmental reading record:

~~~mermaid
flowchart LR
    T["Temperature stream"] --> Z["zip"]
    H["Humidity stream"] --> Z
    Z --> M["map: create EnvironmentReading"]
    M --> S["Sink"]
~~~

If both sources are guaranteed to share the same sampling order, `zip` produces:

| Position | Temperature | Humidity | Record |
| ---: | ---: | ---: | --- |
| 1 | 28.5°C | 70% | (28.5, 70) |
| 2 | 29.0°C | 68% | (29.0, 68) |
| 3 | 29.2°C | 67% | (29.2, 67) |

If the humidity sensor drops its second sample and the stream simply emits the remaining values `[70, 67]`, `zip` will produce:

~~~text
(T1, 70)
(T2, 67)
~~~

The second pair is semantically wrong if `67` was actually the humidity at the third sampling instant. `zip` cannot detect missing data on its own; it merely pairs the second position of both streams.

To pair accurately, the system may need a **sequence number**, timestamp, or sample ID. If sources can drop samples independently, joining by ID/time with explicit rules is usually more suitable than pure `zip`.

## 4. What Happens When Sources Emit Differently?

### 4.1. One Source Completes Early

Suppose:

~~~text
A = [A1, A2, A3, A4]
B = [B1, B2]
~~~

`zip` emits `(A1,B1)` and `(A2,B2)`. When B completes, there are no more B elements to form the next pair. In standard `zip` APIs, the output completes and the remainder of A is not paired.

For unbounded sources or streams with unknown completion times, one source completing can cause `zip` to terminate early depending on library semantics. Check the exact contract, especially for publishers that may emit zero elements.

### 4.2. One Source Has Not Emitted an Element Yet

If A has emitted `A1` while B has not yet emitted `B1`, `zip` cannot emit an output yet. `A1` must be retained until a corresponding element arrives from B or the stream terminates/cancels.

If B never emits and never completes, the first pair may wait indefinitely. This is a liveness, timeout, and resource issue, not a positional-pairing bug.

### 4.3. One Source Emits Faster

~~~text
A emits: A1, A2, A3, A4, A5, ...
B emits: B1 -------- B2 -------- B3 ...

Zip:
       (A1, B1)
       (A2, B2)
       (A3, B3)
~~~

Earlier values from A may be held in a queue until B catches up. In a streaming implementation, queues/prefetching and demand govern how much data waits. If the rate mismatch persists, buffers can grow, latency increases, or one source gets throttled.

### 4.4. Multiple Sources and Termination Conditions

With three sources A, B, and C, an output can be produced only when all three have an element. If C completes after two elements, elements from A and B at position three onward cannot form complete tuples.

| Source status | Logical behavior of zip |
| --- | --- |
| Every source has a next element | Take one element from each source and emit a tuple |
| One source temporarily has no element | Wait for that source while retaining corresponding elements already received |
| One source completes and cannot provide another element | No more tuples can be formed; `zip` typically completes |
| One source signals an error | `zip` typically propagates the error and cancels/stops remaining sources; details depend on framework |
| Downstream cancels | `zip` stops per the cancellation protocol and releases resources per implementation |

## 5. Distinguishing zip from Other Stream Composition Operations

| Operation | Composition rule | Example usage |
| --- | --- | --- |
| **`zip`** | Pairs the `i`-th element of each source | Student names + scores in the same order |
| **`merge`** | Forwards elements from sources as they emit | Consolidating logs from multiple services |
| **`concat`** | Consumes sources one after another | Reading file A then file B |
| **`combineLatest`** | When one source emits, combines with the latest values from the other sources once all have emitted | Dashboard showing latest temperature and humidity |
| **`join`** | Pairs by key, condition, or time interval | Orders with customer details by `customerId` |
| **`reduce`/`aggregate`** | Folds multiple elements into a state/result | Computing total revenue |

### 5.1. Zip vs. Merge

Given:

~~~text
A = [A1, A2]
B = [B1, B2]
~~~

`zip` produces:

~~~text
[(A1, B1), (A2, B2)]
~~~

`merge` forwards elements from both sources, for example:

~~~text
A1, B1, A2, B2
~~~

Actual `merge` ordering depends on emission timing and the scheduler. `merge` **does not create pairs** and does not require both sources to have equal element counts.

### 5.2. Zip vs. combineLatest

Suppose temperature and humidity sources emit:

~~~text
Temperature: T1 -------- T2 -------------
Humidity:    ----- H1 ---------- H2 ------
~~~

`zip` pairs in sequence:

~~~text
(T1, H1), (T2, H2)
~~~

`combineLatest` typically emits a result whenever either source emits after both have at least one value:

~~~text
(T1, H1)
(T2, H1)
(T2, H2)
~~~

Thus, `combineLatest` fits when displaying **the latest state**, whereas `zip` fits when pairing **corresponding samples in sequence**.

### 5.3. Zip vs. Keyed Join

If records carry IDs:

~~~text
A = [(id=1, name=An), (id=2, name=Bình)]
B = [(id=2, score=9), (id=1, score=8)]
~~~

`zip` produces:

~~~text
[(An, 9), (Bình, 8)]  // Incorrect pairing if positions do not share the same ID
~~~

Keyed `join` produces:

~~~text
[(An, 8), (Bình, 9)]  // Correct by ID
~~~

This is a critical distinction: **`zip` does not verify matching keys**. If two streams are ordered independently or may lose records, a keyed join is the right abstraction.

## 6. Java 17: Positional Pairing of Lists

Java 17 does not provide a built-in `Stream.zip` method in Java SE. For two finite lists, you can pair by index using a loop or `IntStream`. Make sure to define an explicit policy when the two lists differ in length.

### 6.1. Pairing Up to the Shorter Length

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

public class ZipLists {
    record Student(String name) {}
    record Score(int value) {}
    record Result(String name, int score) {}

    static List<Result> zipToShortest(
            List<Student> students,
            List<Score> scores) {
        int size = Math.min(students.size(), scores.size());

        return IntStream.range(0, size)
            .mapToObj(i -> new Result(
                students.get(i).name(),
                scores.get(i).value()
            ))
            .toList();
    }

    public static void main(String[] args) {
        List<Student> students = List.of(
            new Student("An"),
            new Student("Bình"),
            new Student("Chi")
        );
        List<Score> scores = List.of(
            new Score(8),
            new Score(9)
        );

        System.out.println(zipToShortest(students, scores));
        // [Result[name=An, score=8], Result[name=Bình, score=9]]
    }
}
~~~

This uses **truncate-to-shortest** semantics: the excess from the longer list does not appear in the result.

### 6.2. Requiring Equal List Lengths

If every student must have exactly one score, silently dropping excess items can hide data errors. In that case, validate first:

~~~java
static <A, B> void requireSameSize(List<A> left, List<B> right) {
    if (left.size() != right.size()) {
        throw new IllegalArgumentException(
            "Cannot zip lists with different sizes"
        );
    }
}
~~~

After confirming equal sizes, you can use `IntStream.range(0, left.size())` to construct tuples. Choose the policy based on business requirements:

- **Shortest:** accept pairing only until the shortest source runs out.
- **Strict:** throw/signal an error if counts are unequal.
- **Pad/default:** supply default values or a missing-value representation, if business logic permits.
- **Keyed join:** if pairing must be by ID, do not use position.

### 6.3. Pairing Lists Is Not Zipping Arbitrary Streams

Two Java `Stream`s may be lazy, may have unknown sizes, and may have different parallel characteristics. Never call `stream1.count()` and recreate the source if a stream is single-use or has side effects. The list-zipping example above relies on indexed `List`s; it is not a general implementation for arbitrary `Stream`s.

## 7. `CompletableFuture`: One-Shot Zip of Two Single Results

`CompletableFuture<T>` represents a single completed result rather than a multi-element sequence. When you have two independent futures and need to combine both results, `thenCombine` acts like a **one-shot zip**:

~~~mermaid
flowchart LR
    A["Future<A>"] --> C["thenCombine"]
    B["Future<B>"] --> C
    C --> O["Future<C>"]
~~~

Example:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class CombineTwoFutures {
    record Profile(String name) {}
    record Score(int value) {}
    record Summary(String name, int score) {}

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Profile> profile =
                CompletableFuture.supplyAsync(
                    () -> new Profile("An"), executor
                );

            CompletableFuture<Score> score =
                CompletableFuture.supplyAsync(
                    () -> new Score(9), executor
                );

            CompletableFuture<Summary> summary = profile.thenCombine(
                score,
                (p, s) -> new Summary(p.name(), s.value())
            );

            System.out.println(summary.join());
            // Summary[name=An, score=9]
        } finally {
            executor.shutdown();
        }
    }
}
~~~

`thenCombine` waits for both futures to complete normally and then applies the combiner function. If either future completes exceptionally, the combined future also completes exceptionally and the combiner function does not run on the success path.

**Do not confuse `thenCombine` with `allOf`:** `allOf` waits for multiple futures to finish but returns `CompletableFuture<Void>`, without collecting the results itself. `thenCombine` merges the results of two futures into a single value. This combines two single results; there is no notion of an `i`-th element of a long stream.

## 8. Reactive Streams: Zipping Publishers

Reactive Streams libraries such as Project Reactor provide a `zip` operator to pair elements sequentially across Publishers. Example using `Flux.zip`:

~~~java
import reactor.core.publisher.Flux;

public class ReactorZipExample {
    record Student(String name) {}
    record Score(int value) {}
    record Result(String name, int score) {}

    public static void main(String[] args) {
        Flux<Student> students = Flux.just(
            new Student("An"),
            new Student("Bình"),
            new Student("Chi")
        );

        Flux<Score> scores = Flux.just(
            new Score(8),
            new Score(9)
        );

        Flux<Result> results = Flux.zip(
            students,
            scores,
            (student, score) ->
                new Result(student.name(), score.value())
        );

        results.subscribe(System.out::println);
        // Result[name=An, score=8]
        // Result[name=Bình, score=9]
    }
}
~~~

This example requires the Reactor dependency; `Flux` is not part of Java SE. With two sources of lengths 3 and 2, `zip` emits only two results. The source that completes early prevents forming any further pairs.

### 8.1. Zipping Multiple Sources in Reactor

Reactor also supports zipping multiple Publishers into a tuple or using a combinator function matching the source count. Check the overloads in your library version. With multiple sources, a tuple is emitted only when every source has a corresponding value.

A practical case is combining configuration, profile, and quota data:

~~~text
profilePublisher  ─┐
quotaPublisher    ─┼─ zip → AccountView
settingsPublisher ─┘
~~~

If one source has no data, decide on the business rule: emit no `AccountView`, supply an intentional default, or route to an error path. Arbitrarily inserting defaults can make invalid data look valid.

### 8.2. Java Flow Has No Built-In zip Operator

Java SE provides `java.util.concurrent.Flow` with `Publisher`, `Subscriber`, `Subscription`, and `Processor`. This API defines the foundational Reactive Streams protocol, but **does not include `Publisher.zip` out of the box**. To zip, you either implement a `Processor` managing per-source queues and demand, or use a library with a tested operator.

Do not write a custom `zip` unless you thoroughly handle backpressure, queues, errors, cancellation, completion, thread safety, and resource cleanup.

## 9. Backpressure and Buffering in zip

### 9.1. Why Does zip Need Buffers?

Suppose A emits faster than B:

~~~text
A: A1 A2 A3 A4 A5 A6 ...
B:             B1       B2 ...
~~~

When `A1` arrives first, `zip` cannot form a tuple yet because `B1` is missing. It must hold `A1`. If `A2` and `A3` continue arriving, those elements must also be retained in order to pair with `B2` and `B3`.

Thus, `zip` is a **synchronization point on element count**, even though sources may emit asynchronously. A slow source can cause elements from a fast source to wait.

### 9.2. Backpressure Regulates Queued Data

Reactive Streams provides a demand protocol via `Subscription.request(n)`. `zip` can coordinate downstream demand with its sources, and implementations may use prefetch/queues to fetch a bounded number of elements ahead. Exact details depend on the library.

Metrics and behaviors to monitor:

- Number of elements waiting in each source's queue.
- Emission rates and tuple-pairing rate.
- Prefetch size and buffer capacity.
- Latency of the slowest source.
- Outstanding downstream demand.
- Behavior when one source stalls or stops emitting.

**Backpressure does not fix semantic mismatches.** If source A drops its second record, `zip` will still pair `A3` with `B2`. Backpressure only regulates rate/demand; it does not know which records belong together.

### 9.3. Choosing Timeouts and Handling Slow Sources

If business logic requires every pair within a time limit, design a timeout or missing-data policy. Options include:

- Emit an error when a source fails to provide an element within the deadline.
- Supply a default value if that is semantically valid for the business.
- Route unpaired elements to a separate processing branch.
- Use an ID/timestamp join with lateness rules instead of `zip`.
- Limit prefetch/concurrency and monitor queues to avoid memory buildup.

A stream-wide timeout and a per-element timeout are different policies; specify when the timer starts and what happens to already-buffered elements.

## 10. Errors, Cancellation, and Side Effects

### 10.1. One Source Signals an Error

In common reactive libraries, an error from one zipped source is propagated downstream and may cancel the remaining sources. However, exact policies—such as delaying errors, error precedence, per-source error handling, or fallbacks—depend on the API.

If results from remaining sources must be preserved when one source fails, represent failures as values or use an explicit fallback branch before `zip`. For example, a profile `Publisher` might emit `Result<Profile, Error>` instead of terminating the whole stream immediately on error.

### 10.2. Subscription Cancellation

When downstream cancels, `zip` should stop receiving and pairing data per the protocol. However, an I/O operation already in flight may not cancel immediately. For external resources, verify the library's cancellation support and connection closing/resource cleanup behavior.

### 10.3. Avoid Non-Idempotent Side Effects Inside the Combiner

A `zip` pipeline may be resubscribed, cold sources may re-execute, or messages may be replayed depending on the system. If the combinator function triggers a payment or sends an email, side effects can repeat when the pipeline reruns.

Keep the combinator focused on constructing the result value, and move side effects to a sink with idempotency keys, transactions, or well-defined retry mechanisms. `zip` does not guarantee exactly-once side effects.

## 11. Common Design Pitfalls

| Symptom | Cause | Remedy |
| --- | --- | --- |
| Mispaired student profiles and scores | Two sources have different orderings | Pair by ID or sort using the same rule before zipping |
| Trailing elements dropped | One source is shorter | Choose strict, shortest, pad, or explicitly handle remainders |
| No results emitted | One source never emits its first element or never completes | Check sources, timeouts, and subscription state |
| Unbounded buffer growth | One source is fast, another is slow | Apply backpressure, bounded prefetch, queue metrics, or switch to a join |
| Delayed output | `zip` waits on the slowest source at every position | Measure per-source latency; revisit pairing requirements |
| Duplicates produce duplicate tuples | Source replays or resends records | Deduplicate by event ID before or after `zip` per semantics |
| Corrupt data from timestamp skew | Assuming `zip` pairs by time | Use a time-window join or explicit timestamp matching rules |
| Entire pipeline fails | One source emits an error | Decide between fail-fast, fallback, side output, or delay-error |
| Unexpected duplicate API calls | Resubscription/retries rerun sources or combinator | Separate side effects and use idempotency |

## 12. Hands-On Exercise

A student management system has two streams:

~~~text
students = [An, Bình, Chi, Dũng]
scores   = [8, 9, 7]
~~~

Tasks:

1. Write the result of `zip(students, scores)` and identify the unpaired element.
2. If business rules require every student to have a score, which policy should be chosen: shortest, strict, pad, or keyed join? Explain.
3. If `scores` arrives in the order `[Chi:7, An:8, Bình:9]`, why does positional `zip` produce incorrect results?
4. Given two asynchronous Publishers where A emits fast at 1,000 elements/sec and B emits at 10 elements/sec, explain the impact on queues and latency.
5. If B completes after two elements, how many pairs can `zip` emit? What happens to the remainder of A?
6. Write Java 17 code using `IntStream.range` to zip two lists up to the shorter length.
7. Use `CompletableFuture.thenCombine` to combine a `Profile` and a `Score`. Explain why this only pairs two single results rather than zipping a stream.
8. Propose a way to pair temperature and humidity readings when each sensor may drop or replay samples.

### Reference Hints

- For the initial example, the result is `[(An,8), (Bình,9), (Chi,7)]`; Dũng has no corresponding score.
- If every student must have a score, **strict** is usually appropriate to catch count mismatches; if data arrives independently or out of order, a **keyed join** by student ID is required.
- If `scores` is sorted differently, `zip` still pairs position 1 with position 1 and does not match names automatically.
- A being faster than B can cause A's queue to build up; backpressure and bounded prefetch help control waiting data but do not fix missing samples.
- If B has only two elements, at most two pairs are produced; the remainder of A cannot form tuples.
- For sensors, carry a sample ID or event time and use a keyed/windowed join if true data synchronization is required.
- `thenCombine` waits for two futures to finish and produces one result; pairing multiple elements by position requires a stream abstraction.

## 13. Key Takeaways

- **`zip` pairs the `i`-th element of each source**, not by arrival time, value, or key.
- On finite sources, standard `zip` emits at most a number of pairs equal to the **shortest length**; early completion of one source stops further tuple creation.
- **`merge`** combines elements as they arrive, **`concat`** consumes sequentially, **`combineLatest`** uses latest values, and **`join`** pairs by condition/key.
- When sources emit at mismatched rates, `zip` must buffer waiting elements; monitor queues, prefetch, latency, and backpressure.
- `CompletableFuture.thenCombine` combines two single results; Reactive Streams libraries provide `zip` for Publishers; Java `Flow` has no built-in `zip` operator.
- When ordering or lengths are unreliable, pair by ID or timestamp with explicit policies rather than assuming `zip` can fix the data.

When choosing `zip`, verify **whether the sources share the same ordering rule and positional meaning**. If not, use a keyed/time-based join or an appropriate synchronization mechanism to avoid mispairing.
