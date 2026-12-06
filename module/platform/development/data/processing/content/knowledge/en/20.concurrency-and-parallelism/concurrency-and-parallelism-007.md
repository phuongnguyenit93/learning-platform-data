# Preserving Output Order When Tasks Complete Out of Order

> **Chapter:** Concurrency and Parallelism  
> **Module:** DATA_PROCESSING — Design data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation; combine Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while controlling state, time windows, backpressure, failures, and result correctness.

A program reads six transactions from a file in order A, B, C, D, E, F. To speed up execution, it dispatches each transaction to a worker: JSON parsing, key normalization, reference lookup, amount calculation, and status checks. The worker handling B finishes in 5 ms; the worker handling A hits a slow data source and finishes in 100 ms. If each worker writes its result immediately upon completion, the output file could start with B, then C, then A—**different from the original data order**.

This is not always wrong. If only total revenue is needed, many aggregations allow parallel processing and unordered merging. Yet if the output is a reconciliation file matching source order, a log applying sequential updates to one account, or a consumer needing to acknowledge a **contiguous offset prefix**, ordering can be part of the **business contract**.

**Main point:** running in parallel does not force publishing results in completion order. Separate **processing/completion order** from **publication order**, attach a stable ordering key upon intake, let workers process independently, and reassemble by that key. You must also design for filtered records, errors, retries, timeouts, and memory bounds; simply calling `sorted()` or `synchronized` at the end is insufficient in many cases.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish *encounter order*, *submission order*, *start order*, *completion order*, *emission order*, and *commit/acknowledgment order*.
2. Identify when global order, per-key order, or per-partition order is required, and when order can be relaxed for parallelism.
3. Explain Java Stream API behavior: `parallelStream`, `map`, `toList`, `forEach`, `forEachOrdered`, `unordered`, `sorted`, and `findFirst`.
4. Use Java 17 `ExecutorService`, `ExecutorCompletionService`, `Future`, `TreeMap`, and sequence indices to collect tasks in completion order while emitting results in input order.
5. Design a **bounded reorder buffer**, controlling head-of-line blocking, backpressure, and outstanding tasks.
6. Define ordering placeholders for filtered records, failed records, one-to-many fan-out, retries, and cancellation.
7. Coordinate output order with event time, per-partition checkpoints, idempotent/transactional sinks, and distributed setups.
8. Verify ordering using invariants, fault injection, count reconciliation, and gap-age metrics.

## 2. There Are Many "Orders"; Pick the Business Order

A task passes through several observable milestones:

| Order | How it is determined | Guaranteed to match input order? |
| --- | --- | --- |
| **Encounter order** | Defined by the source, such as position in a `List` | Yes, if the source defines an order |
| **Submission order** | Order in which work is submitted to an executor | Can match input if code submits sequentially |
| **Start order** | Order in which workers actually begin running | No; influenced by scheduler and thread pool |
| **Completion order** | Order in which tasks finish and return results | No; depends on processing duration |
| **Emission order** | Order in which a coordinator publishes results | Can preserve input order with a reorder buffer |
| **Commit order** | Order in which the sink confirms durable writes | Does not automatically match emission order with async writes |
| **Acknowledgment order** | Order in which the system confirms source progress | Must match source protocol and durable results |

Example:

```text
Input order:          A   B   C   D   E
Sequence:             0   1   2   3   4
Run time (ms):       90  10  30   5  20
Completion order:     B   C   D   E   A    (one possible schedule)
Required output:      A   B   C   D   E
```

There is no general rule that completion follows submission order. Even with fixed worker counts, OS scheduling, CPU caches, GC pauses, I/O, retries, and key distribution can shift completion order on every run.

### Encounter order must genuinely exist

A `List`, array, or sequentially read file provides clear encounter order. Traversing a `HashSet` or `HashMap.entrySet()`, however, offers no guaranteed business order. If users demand output "by event time," never assign sequence indices from an arbitrary map traversal and call it chronological order.

In a multi-partition broker, offsets are usually ordered **within each partition**, not globally across partitions. A `sequence` from partition 0 cannot be directly compared with partition 1's sequence without a separate merge protocol.

## 3. When Must Order Be Preserved and When Can It Be Relaxed?

| Task | Ordering typically needed | Reason |
| --- | --- | --- |
| 1-to-1 CSV/JSON transform producing line-aligned file | Batch-wide encounter order | Easy 1-to-1 comparison between input and output positions |
| Updating **one account's** balance via ordered commands | Order by `accountId` and sequence | Some update commands do not commute |
| Versioned order status updates | Per-key order or deterministic revision resolver | Prevent older versions overwriting newer ones |
| Regional `BigDecimal` total, final result only | No record order needed if combiner obeys contract | Leverage parallel aggregation |
| Picking the "latest event" | Order by timestamp/sequence + tie-breaker | Arrival/completion order does not define newest |
| Reading a Kafka-like partition, committing offsets | Contiguous offset prefix | Never ack across an unfinished gap |
| Event-time window aggregation | Event-time order only where contract requires | Watermarks/lateness differ from completion order |
| Writing an audit log in exact source order | Observable emission **and** commit order | Ordering objects in RAM alone is insufficient |
| Reference table join | Depends on output contract | 1-to-many joins can yield multiple rows per input |
| Keyed count statistics | Encounter order often unnecessary | Group counts merge, yet source version must match |

**Never force the entire system into global order when business only needs per-key order.** Waiting for a slow HCM task before emitting any HN results hurts throughput for zero business gain. Use separate per-key/per-partition queues to preserve order independently.

Conversely, if the requirement is a single report **sorted globally by event timestamp**, preserving per-partition order alone is insufficient; you need tie-breakers and a condition telling when no older timestamps can arrive.

## 4. Stream API Ordering Behavior on Java 17

Java Streams distinguish sources with and without encounter order. Some terminal operations respect encounter order, while others make no callback-order guarantees.

### 4.1. `parallelStream().map(...).toList()`

```java
import java.util.List;
import java.util.Locale;

List<String> input = List.of("a", "b", "c");

List<String> output = input.parallelStream()
    .map(value -> value.toUpperCase(Locale.ROOT))
    .toList();

// output is [A, B, C] in encounter order.
```

The `List` source is ordered. With an independent `map`, the Stream runtime may execute elements on multiple threads, yet `toList()` on an ordered stream assembles results in encounter order. **Do not conclude the callback for A ran before B.** The guarantee applies to result order, not lambda execution order.

In Java 17, `Stream.toList()` returns an unmodifiable list. This is a structural snapshot per the API, though if elements inside are mutable objects, those elements can still be mutated through other references.

### 4.2. `forEach` vs. `forEachOrdered`

```java
input.parallelStream().forEach(System.out::println);
// May print b, c, a; never rely on observed order.

input.parallelStream().forEachOrdered(System.out::println);
// On an ordered stream: callbacks execute
// in encounter order.
```

`forEachOrdered` ensures actions respect encounter order when the stream is ordered. Still, it can constrain parallelism and cause **head-of-line blocking** at emission, though upstream stages may still execute in parallel.

**Important:** `forEachOrdered` does not guarantee **durable ordered** DB/HTTP writes if the callback dispatches an async request and returns immediately. When the callback exits, remote commits may not have happened yet. Contracts must define the sink confirmation point.

### 4.3. `unordered()`, `findFirst()`, and `findAny()`

```java
var first = input.parallelStream()
    .findFirst(); // Follows encounter order if source is ordered.

var any = input.parallelStream()
    .findAny();   // Makes no promise to return the first element.
```

`unordered()` signals **dropping encounter-order constraints** downstream where possible; it is not an intentional shuffle, yet downstream operations no longer preserve prior order.

```java
var values = input.parallelStream()
    .unordered()
    .map(String::toUpperCase)
    .toList();
```

If the output contract requires original ordering, never call `unordered()` and trust test runs that happen to come out ordered by chance.

### 4.4. `sorted`, `distinct`, `groupingBy`

- `sorted(comparator)` establishes comparator order. On an ordered stream, Stream's sort is **stable** (elements considered equal retain relative encounter order); unordered sources carry no such guarantee.
- `distinct()` on an ordered stream keeps the first occurrence of elements equal by `equals`, yet dedup by event ID/payload/revision requires dedicated business logic.
- `Collectors.groupingBy` typically returns a `Map` whose contract **does not guarantee** iteration order. Never define "output order" via `entrySet()` iteration on an unordered map.
- `Collectors.toMap` does not default to `LinkedHashMap` either; if keyed output order is required, sort results or supply an ordered map factory and comparator.
- `map`, `filter`, and `flatMap` in ordered pipelines follow stream contracts; side effects and filtered records cannot be assumed 1-to-1 by index without explicit mapping/decisions.

### When to use Streams vs. an executor?

For stateless, finite transformations from a `List` producing a same-ordered `List`, `parallelStream().map(...).toList()` is often concise.

If you need:

- Explicit control over in-flight task count;
- Callbacks in completion order;
- Per-record retries;
- Bounded buffering around slow tasks;
- Timeout, cancellation, and sequential sink publication;
- Integration with source checkpoints/sequences;

then a worker pool + coordinator/reorder buffer makes policies explicit. Never hand-roll complex scheduling if an existing framework already provides semantically sound ordered operators.

## 5. Why `synchronized` Alone Usually Fails to Fix Ordering

Suppose multiple tasks run:

```java
synchronized (writer) {
    writer.write(result);
}
```

Synchronization stops two threads from writing simultaneously, yet **whichever thread acquires the lock first does not necessarily have the lowest input index**. If worker B finishes before A, B grabs the lock and writes first. `synchronized` protects a critical section; it does not enforce business ordering.

Similarly, `ConcurrentLinkedQueue` provides thread-safe queue operations, yet if workers `add(result)` upon finishing, queue order reflects completion order, **not** encounter order.

The right design separates two roles:

- **Workers:** execute parallelizable work and return results tagged with an ordering key.
- **Coordinator/emitter:** emits only when the **terminal result for the next expected position** is ready.

## 6. Sequence and Reorder Buffer Pattern

Assign a monotonically increasing sequence at the boundary where order **is defined**:

```text
Input:
  sequence 0 -> A
  sequence 1 -> B
  sequence 2 -> C
  sequence 3 -> D
  sequence 4 -> E

Workers finish:
  B(1)  D(3)  C(2)  A(0)  E(4)

Ready buffer:
  after B(1): {1:B}, waiting for 0
  after D(3): {1:B, 3:D}, waiting for 0
  after C(2): {1:B, 2:C, 3:D}, waiting for 0
  after A(0): can emit 0, 1, 2, 3 consecutively
  after E(4): emit 4
```

The sequence travels alongside the result:

```java
record IndexedResult(
    long sequence, String eventId, String normalizedValue
) {}
```

When a worker completes:

1. Insert the result into the buffer keyed by `sequence`.
2. Check whether `sequence` matches `nextToEmit`.
3. While the buffer contains `nextToEmit`, remove and emit it, then increment `nextToEmit`.
4. Never emit higher positions while a lower gap remains, if global order is required.

For finite data with contiguous integer indices, `TreeMap<Long,Result>` or an indexed ring buffer works well. Never use a `PriorityQueue` and pop the smallest element unconditionally: if the smallest **completed** element is 1 while sequence 0 is still pending, 1 must wait.

### Invariant to maintain

Let `nextToEmit` be the smallest unpublished sequence:

\[
\forall i < \mathrm{nextToEmit},\quad
i\ \text{has reached a final decision and been emitted per contract}.
\]

Given monotonically numbered results, the emitter publishes `i` only after every `j<i` in the same scope has been resolved and emitted.

**A gap does not mean lost data.** A gap can represent a slow task, retry, or pending commit. Never skip a gap just to boost throughput without a valid terminal decision.

## 7. Head-of-Line Blocking and Bounded Buffers

If sequence 0 stalls while 1–999,999 finish, an unbounded reorder buffer can hold nearly a million completed results waiting on 0. This is **head-of-line blocking**: one early item stalls downstream publication for everything behind it.

A common mistake is limiting `maxInFlight=100`—currently active/pending tasks—which is **not enough**. When task 1 finishes, the scheduler immediately admits a new task while holding result 1 in the reorder buffer. If task 0 stays slow, newly admitted tasks keep finishing and the buffer still grows.

### The right bound: submitted but not yet emitted positions

For contiguous input sequences, enforce:

\[
\text{nextToSubmit}-\text{nextToEmit}\le B
\]

where `B` is the **maximum un-emitted window**, covering both running tasks **and** finished results waiting in the buffer.

Trade-off table:

| Policy | Benefit | Risk |
| --- | --- | --- |
| Unbounded submitted inputs | Keeps workers busy during slow tasks | Reorder buffer and queues can grow unboundedly |
| Bounding active tasks only | Caps active workers/HTTP calls | Does not cap buffered completed results |
| Bounding `submitted - emitted ≤ B` | Bounds total outstanding positions, including buffered results | Can idle CPU during head-of-line blocking |
| Increasing B | Increases parallelism and tolerance for slow tasks | Raises peak RAM, retry pressure, and result latency |
| Per-key/partition ordering | Slow/hot key minimally affects other keys | No global cross-key ordering |
| Dropping order requirement if unneeded | Better throughput and latency | Unsuitable when contract demands source order |

If `B=3`, initially submit 0, 1, 2. Even if 1 and 2 finish, do not submit 3 while 0 stays un-emitted because `nextToSubmit-nextToEmit=3`. This pauses intake yet **protects RAM/queue bounds**.

Depending on SLA, slow tasks can move to a retry queue **keeping their sequence placeholder**, or use per-key ordering. Never mark an unfinished task as succeeded or skip it just to advance the cursor.

## 8. Java 17: Collecting in Completion Order, Emitting in Input Order

Complete example using:

- `ExecutorService` and `ExecutorCompletionService` to run tasks concurrently and collect results in **completion order**, not input order.
- Indices assigned from a `List` with stable encounter order.
- `TreeMap<Integer,Result>` holding completed results waiting on the head position.
- `nextToSubmit-nextToEmit < maxOutstanding` bounding un-emitted positions.
- Every record produces **one terminal decision**: `SUCCESS`, `REJECTED`, or `FAILED`. Rejected/failed items also occupy their index so the cursor advances.
- A final ordered result list and an accepted values list, both in **input order**.
- Tasks only simulate processing with varied delays, without writing to DBs or shared state.

Save to `OrderedParallelResultsDemo.java` and run on Java 17+:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.stream.Collectors;

public class OrderedParallelResultsDemo {
    enum Disposition {
        SUCCESS, REJECTED, FAILED
    }

    record Input(String id, String raw, long delayMs) {
        Input {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(raw, "raw");
            if (id.isBlank() || delayMs < 0) {
                throw new IllegalArgumentException("Bad input");
            }
        }
    }

    record Result(
        int index,
        String id,
        Disposition disposition,
        String value,
        String reason
    ) {
        Result {
            if (index < 0) {
                throw new IllegalArgumentException("Negative index");
            }
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(disposition, "disposition");
            Objects.requireNonNull(reason, "reason");
        }
    }

    record Report(
        List<Result> ordered,
        List<Integer> completionOrder,
        int peakReady,
        int maxOutstanding
    ) {
        Report {
            ordered = List.copyOf(ordered);
            completionOrder = List.copyOf(completionOrder);
            if (peakReady > maxOutstanding) {
                throw new IllegalArgumentException(
                    "Reorder buffer exceeded limit");
            }
        }

        List<String> acceptedValues() {
            return ordered.stream()
                .filter(r -> r.disposition()
                    == Disposition.SUCCESS)
                .map(Result::value)
                .toList();
        }

        Map<Disposition, Long> counts() {
            return ordered.stream().collect(
                Collectors.groupingBy(
                    Result::disposition,
                    Collectors.counting()
                )
            );
        }
    }

    static Result process(int index, Input input)
        throws InterruptedException {

        // Simulate uneven parse/lookup duration.
        Thread.sleep(input.delayMs());

        String normalized = input.raw().strip()
            .toUpperCase(Locale.ROOT);

        if (normalized.isEmpty() ||
                normalized.equals("SKIP")) {
            return new Result(
                index, input.id(),
                Disposition.REJECTED,
                null, "POLICY_SKIP"
            );
        }

        if (!normalized.matches("[A-Z]+")) {
            return new Result(
                index, input.id(),
                Disposition.FAILED,
                null, "INVALID_PAYLOAD"
            );
        }

        return new Result(
            index, input.id(),
            Disposition.SUCCESS,
            normalized, "ACCEPTED"
        );
    }

    static Report run(
        List<Input> raw,
        int workerCount,
        int maxOutstanding
    ) throws InterruptedException, ExecutionException {

        List<Input> input = List.copyOf(
            Objects.requireNonNull(raw, "raw"));

        if (workerCount < 1 ||
                maxOutstanding < workerCount) {
            throw new IllegalArgumentException(
                "Require 1 <= workers <= maxOutstanding");
        }

        ExecutorService pool =
            Executors.newFixedThreadPool(workerCount);
        CompletionService<Result> completions =
            new ExecutorCompletionService<>(pool);

        // Single coordinator owns ready and counters.
        TreeMap<Integer, Result> ready = new TreeMap<>();
        List<Result> ordered = new ArrayList<>(input.size());
        List<Integer> completionOrder =
            new ArrayList<>(input.size());

        int nextSubmit = 0;
        int nextEmit = 0;
        int inFlight = 0;
        int peakReady = 0;
        boolean normalCompletion = false;

        try {
            while (nextEmit < input.size()) {
                // Window bounds ALL un-emitted positions,
                // not just currently running tasks.
                while (nextSubmit < input.size()
                        && nextSubmit - nextEmit
                            < maxOutstanding) {

                    final int index = nextSubmit;
                    final Input item = input.get(index);

                    Callable<Result> task =
                        () -> process(index, item);

                    completions.submit(task);
                    nextSubmit++;
                    inFlight++;
                }

                if (inFlight == 0) {
                    throw new IllegalStateException(
                        "Missing completion");
                }

                // Collect whichever task finishes next.
                Result result = completions.take().get();
                inFlight--;

                if (result.index() < nextEmit ||
                        result.index() >= nextSubmit ||
                        ready.putIfAbsent(
                            result.index(), result) != null) {
                    throw new IllegalStateException(
                        "Duplicate or unexpected result index");
                }

                completionOrder.add(result.index());
                peakReady = Math.max(
                    peakReady, ready.size());

                // Emit ONLY contiguous prefix by index.
                while (true) {
                    Result next = ready.remove(nextEmit);
                    if (next == null) {
                        break;
                    }
                    ordered.add(next);
                    nextEmit++;
                }
            }

            normalCompletion = true;
            return new Report(
                ordered,
                completionOrder,
                peakReady,
                maxOutstanding
            );
        } finally {
            if (normalCompletion) {
                // All N completions already collected.
                pool.shutdown();
            } else {
                // Demo tasks handle interrupts cooperatively at sleep.
                pool.shutdownNow();
            }
        }
    }

    static void check(boolean ok, String why) {
        if (!ok) {
            throw new AssertionError(why);
        }
    }

    public static void main(String[] args)
        throws InterruptedException, ExecutionException {

        List<Input> input = List.of(
            new Input("e0", " one ", 90),
            new Input("e1", "skip", 5),
            new Input("e2", "two", 20),
            new Input("e3", "bad#", 5),
            new Input("e4", "three", 15),
            new Input("e5", "four", 5)
        );

        Report result = run(input, 3, 3);

        check(result.ordered().size() == input.size(),
            "Every input needs one terminal result");

        for (int index = 0; index < input.size(); index++) {
            check(result.ordered().get(index).index() == index,
                "Output order differs from encounter order");
            check(result.ordered().get(index).id()
                    .equals(input.get(index).id()),
                "Wrong input/output pairing");
        }

        check(result.acceptedValues().equals(
                List.of("ONE", "TWO", "THREE", "FOUR")),
            "Accepted output order is wrong");

        Map<Disposition, Long> counts = result.counts();
        check(counts.get(Disposition.SUCCESS) == 4L,
            "Wrong success count");
        check(counts.get(Disposition.REJECTED) == 1L,
            "Wrong rejected count");
        check(counts.get(Disposition.FAILED) == 1L,
            "Wrong failed count");

        check(result.peakReady() <= 3,
            "Exceeded ready buffer bound");

        // Replay same input: completion order may differ,
        // yet output order and final decisions do not change.
        Report replay = run(input, 3, 3);
        check(result.ordered().equals(replay.ordered()),
            "Output changed on replay");

        System.out.println(
            "Completion order (may vary): " +
            result.completionOrder());
        System.out.println(
            "Ordered indices: " +
            result.ordered().stream()
                .map(Result::index).toList());
        System.out.println(
            "Accepted: " + result.acceptedValues());
        System.out.println(
            "Reconciled: 4 success, 1 rejected, 1 failed");
        System.out.println("Ordered output: PASS");
    }
}
```

**Stable** output lines must include:

```text
Ordered indices: [0, 1, 2, 3, 4, 5]
Accepted: [ONE, TWO, THREE, FOUR]
Reconciled: 4 success, 1 rejected, 1 failed
Ordered output: PASS
```

The `Completion order (may vary)` line can vary across OS, JVM, and thread schedules. Never assert a specific permutation in tests; the goal is **order-preserving output regardless of changing completion order**.

### 8.1. Why is the buffer bounded?

At any time, `nextSubmit` is the count of submitted inputs and `nextEmit` is the first unpublished position. Both pointers increase monotonically.

The submission guard:

\[
\mathrm{nextSubmit}-\mathrm{nextEmit}<B
\]

before incrementing `nextSubmit` guarantees after submission:

\[
0 \le \mathrm{nextSubmit}-\mathrm{nextEmit} \le B.
\]

Every in-flight task and buffered result lies within `[nextEmit,nextSubmit)`, so buffered results **cannot exceed B** by design. Setting `maxOutstanding=3` caps un-emitted positions at three, not merely three threads.

`TreeMap` takes `O(\log B)` for insertions/removals. The coordinator does not hold `N` items in the **reorder buffer**. In this demo program, `ordered` and `completionOrder` still accumulate all outputs for verification, keeping **overall program memory** at `O(N)`. To turn this into a truly memory-bounded pipeline, replace those two lists with a sequentially committed sink and retain only metrics/offsets.

### 8.2. Why not update `nextEmit` from workers?

If workers incremented a shared counter upon completion, each worker knows only **its own** task; it has no idea whether all lower positions are done. An `AtomicInteger` only makes integer increments safe—**it does not prove business ordering**.

In the example, a single coordinator owns `ready` and `nextEmit`. Workers share no accumulators and return immutable `Result`s. This simple ownership model prevents races and simplifies verification.

### 8.3. Why must REJECTED/FAILED still occupy a slot?

Suppose record index 1 is filtered out. If the worker silently returns nothing, the emitter waits on index 1 forever and never emits index 2.

Every record must therefore return a **sequenced terminal result**:

- `SUCCESS`: carries payload to emit.
- `REJECTED`: emits no payload, yet records the "policy-filtered" decision for that index.
- `FAILED`: if defined as an error **operationally handled/quarantined**, the cursor can advance; if still pending retry or side output not yet committed, **it is not terminal yet**.

The example treats `FAILED/INVALID_PAYLOAD` as an **in-RAM** terminal decision. In real streaming, error outcomes must persist durably per contract before advancing checkpoints. Never turn unexpected exceptions into "FAILED and skip," which silently drops data.

### 8.4. Executor lifecycle in Java 17

Java 17 `ExecutorService` manages ownership via `shutdown`, `shutdownNow`, and `awaitTermination`; do not assume `try-with-resources` auto-closing from newer JDKs. The demo executes pure tasks with no external I/O; error paths call `shutdownNow` to request canceling pending/running tasks.

**`shutdownNow` does not guarantee instant termination.** Real applications must combine cancellation, interruption, and awaiting task termination before deleting scratch files or closing shared resources. When tasks have external side effects, pair with fencing/idempotency and never claim rollback occurred just because a worker was interrupted.

## 9. Three Different Patterns with `Future`

### 9.1. Calling `Future.get()` in submission order

```java
List<Future<Result>> futures = new ArrayList<>();

for (Input item : inputs) {
    futures.add(pool.submit(() -> transform(item)));
}

for (Future<Result> future : futures) {
    emit(future.get());
}
```

**Strength:** when `futures` follows encounter order, calling `get` sequentially preserves emission order even if tasks finish out of order.

**Limitation:** `get` at the head blocks while later tasks finish. Submitting all N tasks at once uses `O(N)` memory for queues and `Future`s. Thus a plain `Future` list fits small batches, not infinite streams.

`transform` and `emit` in the snippet are application-supplied methods, not standard Java library APIs.

### 9.2. `ExecutorCompletionService.take()`

```java
CompletionService<Result> completion =
    new ExecutorCompletionService<>(pool);

completion.submit(taskA);
completion.submit(taskB);

Result firstFinished = completion.take().get();
```

`take` returns a completed future, **not necessarily taskA**. This reacts quickly to ready results, yet requires sequence tagging and reordering when ordered output is required.

**Bound both executor backlog and the reorder buffer.** Simply submitting one new task each time a result finishes does not bound memory when head-of-line blocking occurs.

### 9.3. `CompletableFuture.allOf`

```java
List<CompletableFuture<Result>> futures = ...;

CompletableFuture.allOf(
    futures.toArray(new CompletableFuture<?>[0])
).join();

List<Result> ordered = futures.stream()
    .map(CompletableFuture::join)
    .toList();
```

If `futures` preserves input order, iterating over that list after `allOf` produces input-ordered results. Still, this is an **entire-batch barrier**; holding huge lists of futures inflates RAM. If one future fails, `join` throws and requires a policy for siblings. Never treat `allOf` as an automatic fix for retries, sink commits, or event-time order.

## 10. Failures, Retries, and Timeouts: Gaps Do Not Vanish on Their Own

Task index 7 may stall on a DB call while indices 8–20 finish. If index 7 throws an exception, there are at least three policies:

1. **Fail-fast entire batch:** stop new submissions, refuse to publish the batch as final; clean up/roll back or retain staged partials per contract.
2. **Bounded retry:** keep sequence 7 pending, apply backoff, and re-run. Never grant two attempts simultaneous authority to publish sequence 7.
3. **Terminal quarantine:** if a data error is unrecoverable and policy permits, persist a `FAILED`/reason record to a durable side output, then advance the cursor past 7.

**Never use timeouts to "implicitly assume success."** If a timed-out task can still write to the sink later, skipping its slot creates late duplicate side effects. Require cooperative cancellation, fencing tokens/attempt IDs, or idempotent sinks.

### Idempotency when a task retries

Every record should carry a business key like `(tenantId,eventId,revision)` alongside `sourcePosition`. Sequence denotes position in the source, not logical event identity.

Example:

```text
sourcePosition=(partition=2, offset=105)
eventId=pay-810, revision=3
attempt A -> finished processing, callback lost
attempt B -> retries same source position
```

The coordinator must resolve **one authoritative terminal result**, and sinks must handle duplicates/conflicts when retries replay effects. If attempt A committed before its callback timed out, attempt B may still re-read it; repeated effects must never multiply revenue.

### Tasks producing zero output

Some operations filter records out. Never let a worker skip sending completion when filtering drops everything, or the coordinator waits on that sequence forever. Return a terminal result with an empty output list and reason `FILTERED`.

Likewise, parse failures do not let a record "lose its slot"; they become terminal failures or pending retries per policy.

## 11. One Input Can Produce Multiple Outputs

`flatMap`, one-to-many joins, or splitting one record into multiple lines turns input index → output into **one-to-many**.

Suppose:

```text
index 0 -> [a0, a1]
index 1 -> []            (filtered)
index 2 -> [c0]
index 3 -> [d0, d1, d2]
```

If groups must stay in input order, output should be:

```text
a0, a1, c0, d0, d1, d2
```

A valid design:

- Worker returns `Result(index, List<Output>, status)` once **the entire** input is processed.
- Emitter waits for the next index and emits every item in its list in a **defined internal order**.
- An empty-list result still occupies its index and counts as terminal when classified properly.
- If one input explodes into huge outputs, buffering the whole list before emitting risks OOM. Use **chunks/subsequences** like `(index, subIndex, isLastChunk)` with bounded sub-result streaming and an index-completion protocol.

**Order within one input must also be defined.** A one-to-many join pulling from a `HashMap` or DB without `ORDER BY` can vary child ordering. For determinism, sort matches by a stable key or assign `subIndex` from a contracted source order.

### Preserving order across filters

Filtering out index 1 does not mean writing an empty payload into the main file. The emitter can write **zero data rows** for that index, yet must still record index 1 as resolved so index 2 is released.

Reconciliation should distinguish `inputRecords`, `successRecords`, `rejectedRecords`, `failedRecords`, and `outputRows`. One input generating three rows after a join **does not become three input records**.

## 12. Per-Key, Per-Partition, and Global Ordering

### 12.1. Per-partition order

A Kafka-like broker preserves offset order within each partition. Multiple partitions can run in parallel while keeping per-partition order:

```text
partition 0: 0 → 1 → 2 → 3
partition 1: 8 → 9 → 10

Valid system-wide output order:
  p0-0, p1-8, p1-9, p0-1, ...
since only per-partition order must hold.
```

Maintain `nextEmit` and a ready buffer **per partition**, rather than one global `nextEmit`. This prevents one slow-I/O partition from stalling every other partition.

### 12.2. Per-business-key order

If updates to one account must serialize, partition by `accountId`, enforce one active owner per key, or track per-key sequences. Different accounts process and publish independently.

However, if the same `accountId` appears across multiple source partitions, downstream partitioning by `accountId` may require **repartition/join sequencing**; never treat offsets from independent partitions as a single per-account sequence.

### 12.3. Global order

Producing one report sorted by `eventTime` across all partitions requires addressing:

- Unified event clocks and timezone/`Instant` normalization.
- Deterministic tie-breakers such as `(eventTime, sourceId, partitionId, offset, eventId)`.
- Progress across every source to know when it is safe to emit the next timestamp boundary.
- Late data when older `eventTime` records arrive after emission.
- Backpressure and queue memory waiting for the "global watermark."

Collecting by **completion order** and calling `sorted` can work on finite batches once all results are gathered, yet on infinite streams you cannot tell when all events before a point have arrived. Event-time **watermarks** and late-data policies then govern emission.

### Do not confuse source order with timestamp order

Events A and B may enter the source at offset A then B, while B's timestamp precedes A's. Preserving **offset order** does not produce **event-time order**, and sorting by event time can scramble command order for an account. Pick the ordering defined by **the actual contract**, not a vague notion of "order."

## 13. Emitting in Order Does Not Mean Sink Commits in Order

A coordinator may call `emit(A)` then `emit(B)`, yet if both just enqueue async HTTP calls, the server can commit B before A.

```text
Coordinator: emit(A) -> enqueue request A
             emit(B) -> enqueue request B

Sink:        commit(B) before commit(A)
```

If the sink requires observable order, guarantee **commit/publish order too**:

- For a single file writer, write sequentially and flush/close per lifecycle.
- For transactions or commit logs, sort by sequence before committing per protocol.
- For RPCs, await A's acknowledgment before publishing B when global sequence is mandated.
- For concurrent sinks, use per-key ordering or monotonic versions/fencing so stale results never overwrite newer ones.
- For multi-file object stores, use manifests/versions so readers see a consistent set regardless of upload completion order.

When effects have no business ordering requirement, avoid locking the whole sink "just to be safe." Use keyed/versioned upserts, idempotent additions, or transactional state as needed.

## 14. Checkpoints and Contiguous Prefix Offset Acknowledgments

Output ordering ties directly to **controlled stopping and recovery**. A consumer reads offsets 100, 101, 102, 103. If 100, 102, 103 have durable effects while 101 is retrying, progress cannot advance past 101.

```text
Offset:          100    101    102    103
Durable effect:   OK    WAIT    OK     OK

Safe checkpoint (next offset): 101
```

A sound algorithm tracks a **contiguous prefix of confirmed positions**. Reorder buffers act similarly, yet distinguish two cursors:

- `nextToEmit`: first position not yet **emitted by the coordinator**.
- `nextToAck`: first position lacking **durable effect/decision** and not yet checkpointed.

If the emitter dispatches A/B to an async sink queue before confirmation, `nextToEmit` can **exceed** `nextToAck`. Never commit checkpoints at `nextToEmit` without durable confirmation. In the Java demo, no real sink exists, so this distinction is not modeled.

### Shutdown sequence with in-flight tasks

A typical sequence:

1. Stop admitting/scheduling new inputs.
2. Wait for active tasks to finish within a deadline.
3. Resolve terminal outcomes per slot; settle gaps via retry/quarantine or leave unfinished.
4. Commit eligible effects and checkpoint the committed prefix.
5. Cancel/hand off remaining tasks; restart reads from the confirmed point.
6. Close run-owned resources without deleting checkpoints/state needed for replay.

In stateful streaming, checkpoints must stay aligned with keyed/window state, dedup IDs, and source progress. Saving offsets while leaving old monetary totals in state loses contributions; saving new state while rolling back offsets without dedup causes double counting.

## 15. State and Aggregations Mergeable Out of Order

Not every computation needs encounter order restored before aggregating.

| Aggregation | Can merge partial results out of order? | Condition |
| --- | --- | --- |
| Record count | Usually yes | Each input counts once, no overflow |
| `BigDecimal` sum | Usually yes | Same units, exact addition, no divergent per-branch rounding |
| Average | Yes, with sufficient state | Merge `(sum,count)`; never average unweighted partition averages |
| Min/max | Yes with consistent comparator | Tie-breaker or equal-value rule |
| Set of unique IDs | Yes if set semantics fit | Clear identity, retention, and conflict resolution |
| Sequence of account operations | Not necessarily | Requires business order; many ops do not commute |
| "First record" | Depends on "first" definition | Meaningful encounter order or comparator/sequence |
| "Latest update" | Never based on completion order | Revision/event time/authority and tie-breaker |
| Top-K | Can merge candidates with right algorithm | Total comparator, ties, corrections, sufficient state |
| Ordered string/log concat | Usually requires order | Concat A+B differs from B+A |

Evaluate both **associativity** and **commutativity**. Exact integer sums merge out of order; string concatenation does not. IEEE 754 `double` addition is not strictly associative, so merge order can alter low-order bits; for exact financials, use `BigDecimal` with uniform scale/rounding policies.

In DATA_PROCESSING, the sweet spot is **running independent map/filter/normalize stages in parallel**, merging groups/aggregates by mathematical rules, and enforcing strict ordering **only at the boundary** where a sequenced output is required.

## 16. Complexity and Resources When Reordering Results

Let:

- `N`: records in a finite batch.
- `P`: concurrently executing workers.
- `B`: limit on submitted but un-emitted sequences.
- `R`: completed results buffered in the reorder buffer.
- `C_i`: processing cost of record i.
- `K`: keys or partitions maintaining separate order.
- `F`: average outputs generated per input under fan-out.

With `TreeMap` and one terminal result per input:

- Coordinator inserts/removes up to `N` results: roughly `O(N log B)` for `TreeMap` operations.
- Ready buffer at any instant: `O(B)` result references, each holding payloads of potentially varying size.
- Submitted yet un-emitted tasks: at most `B` under the example's window guard.
- If `ordered` retains all results to return a list, overall memory remains `O(N)`. Streaming directly to a sequential sink avoids this.
- Under fan-out, output rows reach `E=Σ_i F_i`; if one result holds the entire child list, RAM also depends on **max fan-out size**, not just B.
- When keeping separate reorder buffers for K partitions/keys, total memory scales with the sum of active `B_k`, not a single B.

In practice, parallel execution speeds up independent tasks when resources suffice, yet hits limits from:

- A slow head task causing **head-of-line blocking**.
- Worker count `P` and window size `B`.
- CPU, I/O, DB rate limits, connection pools, and GC.
- Sequential reorder/serialize/commit overhead.
- Key skew, backpressure, checkpoints, and retries.
- Ordered emission making the **serial** tail dominate.

Never predict runtime purely via `O(N/P)`: speed also depends on per-task variance, contention, and serial steps.

### How should parameter B be chosen?

Larger B absorbs brief slow-task spikes, yet increases RAM, held resources, and replay scope after crashes. Smaller B is easier to bound and cuts memory, yet can leave workers idle behind a stalled sequence. Monitor `peakReadyResults`, `oldestGapAge`, `inFlight`, `submissionBlockedTime`, `outputLag`, and `sinkCommitLatency` to tune for your workload.

## 17. Verifying Order and Reconciling Counts

A good test suite deliberately forces completion order to diverge from input order, rather than testing small datasets that happen to finish in order.

| Case | Setup | Expected result |
| --- | --- | --- |
| Single task | N=1, worker=1 | One result in exact slot |
| Empty batch | N=0 | Does not hang, emits no bogus results |
| Slow head task | index 0 slow, 1–2 fast | Emits 0 before 1 and 2 |
| Slow middle task | index 1 slow, 0/2/3 fast | Waits for 1 before emitting 2 |
| Varied completion order | Randomized latencies | Output still matches input order |
| Bounded buffer | B=3, long input | `submitted - emitted ≤ 3`, peak buffer ≤ 3 |
| Equal to worker count | `P=B` | Never submits past outstanding window |
| One REJECTED item | Filter middle input | Produces no payload, yet cursor advances |
| One terminal FAILED item | Invalid input quarantined cleanly | Has decision and reason; never stalls later indices |
| Pending retry error | Index 3 pending | Never emits or acks past 3 |
| Duplicate completion | Two attempts return same index | Never emits twice; conflict policy applies |
| Timeout/cancel | Task exceeds deadline | Never marked success; never deletes still-used resources |
| One-to-many | Single input yields 0/3 outputs | Group and `subIndex` ordering preserved |
| Parallel Stream | Ordered list + `parallelStream().map().toList()` | Result preserves encounter order |
| `forEach` on parallel stream | Callbacks with varied sleep | Never assert callback invocation matches input order |
| Unordered map | `HashMap.entrySet()` | Never infer business encounter order |
| Per-key order | HCM slow, HN fast | Each key keeps sequence; no unnecessary global lock |
| Per-partition checkpoint | Offsets 100,102 done; 101 pending | `nextToAck` does not pass 101 |
| Crash after sink before ack | Sink committed, offset unchanged | Idempotent replay prevents double output |
| Late event time | Old event arrives past watermark | Clear late policy; never silently switches to processing time |
| Distributed retry | Old and new worker run same task | Fencing/idempotent sink; one authoritative output |
| Rule version shift | Same input, new reference snapshot | Versioned output; never mix two policies |

### Invariant 1 — Every input gets one terminal decision

For a completely classified batch, including filtered and failed records:

\[
N_{\mathrm{input}} =
N_{\mathrm{success}}+
N_{\mathrm{rejected}}+
N_{\mathrm{failed}}.
\]

In the example, `6=4+1+1`. If a batch cancels mid-way, report `N_{\mathrm{unprocessed}}` on the attempt report instead of falsely classifying them as failed.

### Invariant 2 — Non-decreasing emission order

For an emitted terminal sequence `r_0,r_1,\ldots` with contiguous 0-based batch indices:

\[
r_i.\mathrm{sequence}=i
\]

when emitting one decision per input. If emitting only `SUCCESS` payloads, emitted payload sequences must be **strictly increasing**, while rejected/failed positions are already settled per policy.

### Invariant 3 — Buffer stays within budget

\[
0 \le \mathrm{nextToSubmit}-\mathrm{nextToEmit}\le B.
\]

Check at submission, completion, and after draining consecutive ready items. In multi-threaded contexts, read this invariant from a consistent snapshot rather than two unsynchronized metrics.

### Invariant 4 — Replay order does not alter business decisions

Given identical ordered input, fixed rule/reference versions, and independent transforms, terminal outputs by index remain identical regardless of `completionOrder`. With side effects, combine idempotency/transactions so **committed results** match.

### Invariant 5 — Durable acknowledgment prefix

A partition's next-offset checkpoint advances only after all mandatory effects/decisions prior to that offset are durable; never infer it from `maxCompletedIndex` or `lastFetchedOffset`.

## 18. Operational Observability and Alerting

| Metric | Meaning |
| --- | --- |
| `next_expected_sequence` | Earliest un-emitted position |
| `max_submitted_sequence` | Highest scheduled position |
| `in_flight_tasks` | Tasks currently running/awaiting result |
| `ready_reorder_buffer_size` | Finished results awaiting emission |
| `peak_ready_buffer_size` | Buffer high-water mark; validates bound B |
| `oldest_gap_age_seconds` | How long the earliest gap has been waiting |
| `submission_blocked_seconds` | Time spent paused because outstanding window is full |
| `completion_to_emit_latency` | Delay between worker completion and result emission |
| `input_to_commit_latency` | End-to-end latency through sink commit |
| `out_of_order_completion_count` | How often tasks finish out of expected sequence |
| `retry_count` and `timeout_count` | Sources of lingering gaps |
| `terminal_failure_count` | Failed records durably decided per contract |
| `sink_commit_lag` | Gap between emission and sink confirmation |
| `checkpoint_next_offset` | Safe resume position per partition |
| `partition_skew` and `hot_key_fraction` | Load skew by key/partition |
| `late_event_count` | Late arrivals by event-time progress |
| `output_duplicate_prevented_count` | Replays absorbed via dedup/upsert policy |

If `next_expected_sequence` stalls, inspect the slow/failing task, logging `sourcePosition`, `eventId`, `attemptId`, and worker owner. Never make `eventId` an unbounded metric label; use access-controlled traces/logs with retention for deep investigations.

Good alerts distinguish:

- **Slow CPU/DB:** high in-flight, high processing latency.
- **Head-of-line blocking:** many ready results while `nextToEmit` stays frozen.
- **Slow sink:** emitter has results ready, yet sink commit lag climbs.
- **Retry storm:** repeated attempts and timeouts on the same slot.
- **Overly strict global ordering:** one partition stalls unrelated keys.

## 19. Practice Exercises

An e-commerce platform processes transaction batches and streams from four partitions. Each event carries `tenantId`, `eventId`, `revision`, `accountId`, `amount`, `eventTime`, `partitionId`, and `offset`. Pipeline:

```text
source (partition + offset)
  -> parse / normalize / validate
  -> dedup / resolve revision
  -> join reference snapshot
  -> compute commission
  -> filter / quarantine
  -> group / event-time windows
  -> sink + checkpoint
```

Because some joins are slow, task completion times vary. Business requires **updates for the same account to obey revision order**, whereas revenue stats across accounts can run in parallel. Invalid records require quarantine, late events may trigger corrections, and the system must resume safely on restart.

Solve:

1. Define **encounter order**, **event-time order**, **per-account order**, and **per-partition offset order** for the input. Explain why they cannot be collapsed into a single order.
2. Design assignment of `sourcePosition=(partitionId,offset)`, `businessKey=accountId`, and dedicated revision/tie-breakers. Note cases needing reordering before versus after dedup.
3. Diagram the worker pool, queues, result buffer, coordinator, sink, and checkpoint. Indicate who owns mutable state.
4. Write Java 17 using `ExecutorCompletionService`, `TreeMap`, or equivalent to preserve per-partition order while running partitions in parallel.
5. Set bound `B` on total outstanding positions. Prove the bound via `nextToSubmit-nextToEmit ≤ B`; compare with bounding only active tasks.
6. Simulate index 10 taking 2 seconds while 11–15 finish in 20 ms. Observe head-of-line blocking, peak ready buffer, and worker utilization.
7. Design handling for index 12 filtered (0 outputs), index 13 fanning out to 4 outputs, index 14 failing validation, and index 15 retrying three times—without stalling the cursor or writing duplicates.
8. Identify when `parallelStream().map(...).toList()` suffices, when `forEachOrdered` applies, and when a coordinator is needed due to async sinks/APIs.
9. Design a sink callback with durable confirmation and a separate `nextToAck`, never using `nextToEmit` as the checkpoint while sink commits are pending.
10. Design rollback/idempotency when worker A processes offset 105, loses its callback, worker B retries 105, and worker A unexpectedly writes late.
11. If global event-time sorting is requested, explain watermarks, allowed lateness, tie-breakers, corrections, and state retention.
12. Propose at least 12 tests covering reordering, filtering, failed decisions, retries, crashes before/after commit, duplicate attempts, per-key order, missing offsets, fan-out, bounded buffers, and rebalances.
13. Propose metrics and alert thresholds for head-of-line age, sink lag, peak ready buffer, retry storms, and throughput, explaining trade-offs of raising B or relaxing ordering constraints.

**Completion criteria:** a reviewer must be able to point to **which order is preserved, at what scope, where sequences come from, which slot is blocking, what is buffered, when results emit, and when durability is confirmed**. Increasing workers is only an optimization after those invariants hold.

## Summary

**Task completion order is neither input order nor commit order.** With Java Collections/Stream API, ordered parallel streams preserve result order upon collecting, yet `forEach` and async I/O callbacks do not automatically preserve business order. With asynchronous executors, attach stable sequences, collect into a reorder buffer, and emit only a **contiguous prefix**.

In DATA_PROCESSING, **bound total submitted-but-unemitted positions** to prevent unbounded buffer growth behind a slow task; filtered/failed records still need terminal decisions so sequences do not jam. Apply global ordering only when truly needed; prefer per-key/per-partition order where valid, and separate **emitted** from **committed/acked** cursors so retries, checkpoints, streaming, and distributed runs neither lose nor duplicate data. **Correct ordering is an end-to-end contract from source to durable output, not just a sort call at the end of a pipeline.**
