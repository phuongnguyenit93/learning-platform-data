# Comparing Graph Results Against a Sequential Implementation

A dataflow graph can run multiple nodes concurrently, finish items in varying completion orders, and propagate errors across multiple stages. When testing, inspecting just a few sample outputs is often insufficient to catch dropped data, duplication, ordering bugs, race conditions, or prematurely advancing checkpoints.

A useful verification technique is building a **sequential implementation as an oracle/reference implementation**. The same input is fed into both the sequential version and the graph; the outputs are then compared according to a defined business contract. The sequential version should be simple, readable, and algorithmically independent to reduce the risk of both implementations sharing the same bug.

This lesson explains how to define equivalence contracts, design a sequential oracle, compare results when the graph runs concurrently, test ordering, errors, state, and checkpoints, and apply differential/property-based/metamorphic testing. The Java 17 example compares a sequential loop with a `CompletableFuture`-based pipeline that transforms concurrently and then aggregates deterministically.

## 1. Why do we need a sequential reference?

Suppose a graph has the following stages:

```mermaid
flowchart LR
    S["Source events"] --> N["Normalize"]
    N --> V["Validate / filter"]
    V --> T["Transform"]
    T --> A["Aggregate"]
    A --> K["Sink"]
```

The graph may process many events simultaneously. A bug on any edge can alter the outcome:

- An event is not forwarded to the next stage.
- An event is sent twice.
- A filter erroneously drops a valid event.
- Two workers update state concurrently and overwrite each other.
- Outputs are emitted in completion order instead of business order.
- An exception is swallowed and turned into a default result.
- A checkpoint is committed before the sink completes.

A sequential reference processes the same data along an easily controlled path. It serves as an **oracle**: the graph's result must be equivalent to the result described by the business contract.

### 1.1. The oracle is not always legacy production code

You can use:

- A short sequential implementation written specifically for testing.
- A mathematical model or pure function describing the result.
- A simple implementation verified independently.
- A fixture set with reviewed expected outputs.

Do not assume existing sequential code is always right. If the sequential version and the graph share a buggy helper, the comparison may pass even when both are wrong. Verify the oracle against small examples with independently determined expected results.

## 2. Defining an equivalence contract before comparing

Two runs can be compared only after defining what must match. Not every graph requires identical output byte-for-byte or position-by-position.

| Aspect | Question to answer |
| --- | --- |
| Values | Are payloads and business fields equal? |
| Cardinality | Are any records dropped or duplicated? |
| Ordering | Must outputs preserve input order, partition order, or no order? |
| Multiplicity | Are two identical payloads two distinct events or one duplicate? |
| Errors | For the same invalid input, must both fail, reject, or dead-letter? |
| State | Which final and intermediate states must be equivalent? |
| Checkpoint | Does the source position correspond to committed outputs? |
| Side effects | Is the number of API calls/DB writes bounded or idempotent? |
| Time | Do deadlines, windows, and watermarks share the same semantics? |
| Precision | By what rules are money, decimals, or floating-point values compared? |

Write the contract as testable statements. For example:

1. Each eventId is applied only once; on duplicate IDs, the first record in source order wins.
2. Rejected events do not alter the aggregate.
3. Account IDs are trimmed and uppercased using a root/invariant locale.
4. Totals are computed in integer cents and must report overflow.
5. The final aggregate does not require event ordering, but keys in the report are output in lexicographical order.
6. The graph commits a checkpoint only after corresponding outputs are confirmed by the sink.

Once the contract is clear, choose the right comparator.

## 3. Comparing by value, sequence, or multiset?

### 3.1. Exact sequence comparison

If order is part of the semantics, compare lists element by element:

```java
assertEquals(expectedEvents, actualEvents);
```

For example:

```text
Expected: [A, B, C]
Actual:   [A, C, B]
```

Both lists contain the same elements, yet they are not equivalent if downstream requires the order A, B, C.

### 3.2. Set comparison

A set is appropriate only when:

- Order does not matter.
- Multiplicity carries no meaning.
- Duplicates have already been eliminated per contract.

Sets can mask duplication bugs. If the graph emits `[A, A, B]` while the reference emits `[A, B]`, converting both to sets yields the identical `{A, B}`.

### 3.3. Multiset/bag comparison

A multiset preserves each value's occurrence count while ignoring order. You can use a frequency map:

```java
static <T> Map<T, Long> frequencies(List<T> values) {
    Map<T, Long> counts = new HashMap<>();
    for (T value : values) {
        counts.merge(value, 1L, Long::sum);
    }
    return counts;
}
```

Then compare the two frequency maps. This catches both missing records and duplicate records.

### 3.4. Aggregate comparison

If the graph aggregates data into a map or summary table, compare by key/value:

```java
assertEquals(referenceTotals, graphTotals);
```

Normalize key ordering before serializing or displaying diffs. `Map.equals` does not depend on iteration order; if export order is required, check the key list separately.

## 4. Building an independent sequential oracle

An oracle should favor:

- A straightforward loop with minimal abstraction.
- Direct, easy-to-review business logic.
- No executors, callbacks, or shared mutable state.
- Never calling back into the graph pipeline itself.
- Not sharing complex transformation helpers with the implementation under test.

Sequential logic example:

```java
Map<String, Long> totals = new TreeMap<>();
Set<String> seenEventIds = new HashSet<>();

for (RawEvent event : events) {
    if (!seenEventIds.add(event.eventId())) {
        continue;
    }
    if (!event.accepted()) {
        continue;
    }

    String account = event.accountId();
    if (account == null) {
        continue;
    }
    account = account.strip().toUpperCase(Locale.ROOT);
    if (account.isEmpty() || event.amountCents() == 0) {
        continue;
    }

    long current = totals.getOrDefault(account, 0L);
    totals.put(account, Math.addExact(current, event.amountCents()));
}
```

This loop directly expresses the semantics:

1. Keep the first occurrence of each event ID.
2. Skip rejected events.
3. Normalize the account ID.
4. Skip blank accounts or zero amounts.
5. Sum integer cents and report overflow.

In production, the oracle can be far simpler than the graph. Structural differences are beneficial because they reduce the chance of the same implementation bug appearing on both sides.

### 4.1. Do not turn the oracle into a second graph

If the reference also uses `CompletableFuture`, executors, or the same operator graph, both implementations could share scheduling, concurrency, and backpressure bugs. A sequential oracle removes those factors to test business logic independently.

### 4.2. Verifying the oracle

Before trusting the oracle:

- Write expected results for tiny inputs by hand.
- Test empty input, single records, and duplicates.
- Test boundary values and overflow.
- Test rejection/filtering.
- Review ordering and null semantics.
- Where possible, cross-check against an independent calculation or domain-owner-verified dataset.

## 5. Running the graph and collecting results for comparison

For asynchronous graphs, tests must wait for all relevant stages to finish before reading outputs. Do not read the sink immediately after submitting inputs if the pipeline has not emitted a terminal signal or committed.

A pattern for finite graphs:

1. Create the source and stages.
2. Connect the sink before the source emits data.
3. Submit the same fixture passed to the oracle.
4. Wait for terminal completion with a timeout.
5. Collect outputs and metadata.
6. Compare against the equivalence contract.
7. Close publishers, executors, and resources.

For unbounded graphs, instead of waiting for completion, tests need a finite boundary: event count, source offset, watermark, time window, or cancellation token.

### 5.1. Do not compare before the graph completes

A test that reads outputs too early may report missing records while the graph is still processing. Conversely, a test that waits a fixed number of seconds may pass on a fast machine and flake on a slow machine.

Wait on meaningful completion conditions:

- `CompletableFuture` completion.
- `CountDownLatch` released when the sink terminates.
- Subscriber receiving `onComplete` or `onError`.
- Checkpoint reaching the required offset.
- Test harness confirming all in-flight operations have drained.

Always include a timeout so tests do not hang indefinitely.

## 6. Differential testing

Differential testing runs the same input through two implementations and compares them:

```mermaid
flowchart TD
    I["Input fixture / generated input"] --> R["Sequential reference"]
    I --> G["Dataflow graph"]
    R --> CR["Canonicalize reference output"]
    G --> CG["Canonicalize graph output"]
    CR --> D["Comparator / diff"]
    CG --> D
    D --> P["Pass"]
    D --> F["Failure with counterexample"]
```

A test case should record:

- Seed or input fixture.
- Reference output.
- Graph output.
- Comparator used.
- Graph configuration (parallelism, buffers, batch size).
- Error/timeout if any.
- Source position and checkpoint if stateful.

When a test fails, save the failing input so it can be replayed. Logging only `expected != actual` without saving the fixture makes concurrency bugs very hard to reproduce.

### 6.1. Comparing both outputs and counts

Beyond payload comparisons, check:

- Input count.
- Accepted count.
- Rejected count.
- Output count.
- Duplicate count.
- Dead-letter count.
- Checkpoint/offset.

Counts must satisfy the contract. For example:

\[
input = accepted + rejected + duplicate
\]

and if each accepted event produces exactly one output:

\[
output = accepted
\]

If one input can produce multiple outputs, adjust the formula to match the fan-out contract.

## 7. Testing ordering and nondeterminism

Concurrent graphs often do not guarantee completion order matches input order. That is not automatically a bug.

### 7.1. Distinguishing processing order from result semantics

Consider three tasks:

```text
Input order:       A, B, C
Completion order: B, C, A
```

If each task is independent and the sink stores results by event ID, the final output can still be equivalent despite differing completion orders.

If an operator updates order-dependent state, for example:

```text
balance = balance + deposit - withdrawal
```

then business ordering must be defined. You can partition by account, attach sequence numbers, and process sequentially within each partition.

### 7.2. Choosing the right comparator

| Semantics | Comparison method |
| --- | --- |
| Order required | Sequence comparison |
| Order irrelevant, duplicates exist | Multiset comparison |
| Order irrelevant, duplicates removed | Set or map comparison |
| Keyed aggregate | Key/value map comparison |
| Output with timestamps | Timestamp comparison within defined precision/tolerance |

Do not sort outputs before comparing if ordering is a required behavior. Sorting can mask ordering bugs that downstream relies on.

### 7.3. Repeating across parallelism levels

Run the same fixture with:

- One worker.
- Two workers.
- Many workers.
- Small buffers.
- Large buffers.
- Different batch sizes.

Business outcomes must be equivalent across every supported configuration. Failing only at higher parallelism signals a race condition, shared state, or ordering assumption.

## 8. Property-based and metamorphic testing

Fixed fixtures test only selected cases. Property-based testing generates varied inputs and verifies invariants.

Example properties:

- Output total equals the sum of valid deduplicated event amounts.
- Every output account ID is normalized.
- No event ID is applied more than once.
- Output count does not exceed accepted input count if each input yields at most one output.
- Graph and reference always produce the same aggregate.

### 8.1. Metamorphic testing

Metamorphic testing transforms inputs by a rule whose effect on the output is known, even without an independent expected output for every input.

| Input transformation | Expected output relation |
| --- | --- |
| Add a rejected event | Aggregate unchanged |
| Add a zero-amount event | Aggregate unchanged |
| Add a new event for account A with +100 | Total for A increases by 100 |
| Add a duplicate event ID under first-wins policy | Output unchanged |
| Change lowercase to uppercase in account ID | Aggregate unchanged after normalization |
| Permute events with unique IDs under addition | Aggregate unchanged |
| Split input into two batches and merge partial totals | Result equals processing all at once if semantics are associative |

Apply permutations only when the operation is genuinely order-independent. If the duplicate policy is first-wins or the calculation is non-commutative, permuting inputs may legitimately change the output.

### 8.2. Checking aggregation properties

Parallel reductions often rely on associativity. For integer addition without overflow, data can be split into groups and partial results summed.

For subtraction, string concatenation, state machines, or operations with side effects, changing grouping or order can alter results. Do not parallelize merely because an operator looks like a reduce.

## 9. Floating-point, decimals, and timestamps

### 9.1. Floating-point

Floating-point addition is not strictly associative due to rounding error:

```text
(a + b) + c  may differ from  a + (b + c)
```

A graph may aggregate in a different order than the sequential version and produce small discrepancies. How to handle this:

- Use integer minor units for money when the domain fits.
- Use `BigDecimal` with explicit scale/rounding policies.
- If `double` is unavoidable, define absolute/relative tolerances.
- Check `NaN`, infinity, and signed zero per contract.
- Do not make tolerances so wide that they hide business errors.

Example comparator:

```java
static boolean nearlyEqual(
        double expected,
        double actual,
        double absoluteTolerance,
        double relativeTolerance) {
    if (Double.doubleToLongBits(expected)
            == Double.doubleToLongBits(actual)) {
        return true;
    }
    if (!Double.isFinite(expected) || !Double.isFinite(actual)) {
        return false;
    }
    double difference = Math.abs(expected - actual);
    return difference <= absoluteTolerance
            || difference <= relativeTolerance
                    * Math.max(Math.abs(expected), Math.abs(actual));
}
```

### 9.2. Time

If the graph uses event time, windows, or watermarks, comparisons must share the same clock and semantics:

- Use an injectable `Clock` instead of calling the system clock directly in logic.
- Fix timezone and precision.
- Distinguish event time from processing time.
- Define late events and allowed lateness.
- Never use `Thread.sleep` as the primary synchronization mechanism in tests.

Window tests should use fake clocks or controlled triggers for reproducible runs.

## 10. Comparing errors, retries, and side effects

Both implementations do not necessarily throw the exact same wrapper exception. An async graph might wrap failures in `CompletionException`; the sequential reference might throw `ArithmeticException` or a domain exception directly.

Compare **error category and root cause**, not just message strings:

| Case | Contract to specify |
| --- | --- |
| Invalid input | Throw, reject, or dead-letter |
| Transient I/O | Bounded retry or fail |
| Permanent I/O | Fail immediately or route error |
| Overflow | Report error or apply saturation policy |
| Timeout | Fail, fallback, or partial result |
| Cancellation | Emit no further outputs; clean up resources |

### 10.1. Do not invoke external services twice just to compare

If both the reference and the graph call a real API, tests could create duplicate side effects. For example, payments, emails, or shipments must not be triggered twice merely for a differential test.

Safe approaches:

- Use fake/stub adapters returning fixed responses.
- Use an isolated sandbox with data cleanup.
- Record input requests and compare request plans before execution.
- Use a stable idempotency key if a test truly must send requests.
- Compare intended commands/outputs prior to executing side effects.

### 10.2. Retries and duplicates

Retries can cause a graph to emit the same event multiple times. The oracle must use the same duplicate policy. If the sink is idempotent by event ID, check all of:

- How many send attempts the graph made.
- How many side effects actually committed.
- Deduplication store state.
- Final output.

Comparing only the final aggregate can hide the fact that an API was called twice.

## 11. Stateful graphs and checkpoints

For stateful processors, comparisons may need to cover not only final outputs, but also:

- State after each logical batch.
- Source offset/sequence.
- Window state.
- Timers/watermarks.
- Pending outputs.
- State version/schema.

### 11.1. Prefix replay

Run both the reference and the graph over prefixes of the same event sequence:

```text
prefix 1: e1
prefix 2: e1, e2
prefix 3: e1, e2, e3
...
prefix N: e1, e2, ..., eN
```

Comparing state after each prefix pinpoints the first event where the two implementations diverge. Comparing only final state can make root-cause analysis much harder.

### 11.2. Crash/restart tests

Inject controlled stops at boundaries:

1. After the source reads an event but before the processor updates state.
2. After state updates but before sink commit.
3. After sink commit but before source checkpoint.
4. After checkpoint but before emitting telemetry/ack.

Restart the graph from the saved checkpoint, replay inputs, and compare state/output against the reference. Define the semantics of each crash point to know whether the event is replayed or not.

### 11.3. Checkpoint consistency

If the sink commits before the checkpoint, an event may be reprocessed after restart; the sink must be idempotent. If the checkpoint advances ahead of sink commit, events can be lost. Tests must verify the actual commit protocol, not merely that the graph runs to completion.

## 12. Reproducible concurrency testing

Race conditions are often hard to reproduce if a test runs only once. Ways to improve detection:

- Repeat the same fixture multiple times.
- Vary worker counts and queue capacities.
- Use barriers/latches to force tasks to hit shared state simultaneously.
- Force completion orders opposite to input order.
- Inject errors at a chosen stage.
- Use deterministic executors or controllable futures in unit tests.
- Set timeouts and capture thread dumps when a test hangs.

Do not add random sleeps and call it thorough concurrency testing. Delays only shift race probabilities; they do not guarantee the interleavings you need to verify.

### 12.1. Scheduler-independent tests

If a test requires a specific ordering, establish explicit synchronization conditions:

```java
CountDownLatch allowSecond = new CountDownLatch(1);

CompletableFuture<String> first = CompletableFuture.supplyAsync(() -> {
    await(allowSecond);
    return "first";
}, executor);

CompletableFuture<String> second = CompletableFuture.completedFuture("second");
allowSecond.countDown();
```

This merely sketches the order-control technique. Complete tests must manage timeouts, interruption, and executor lifecycle. For logic requiring output ordering tests, assert ordering per contract rather than relying on thread execution timing.

## 13. Java 17 example: comparing a sequential reference with a parallel graph

The example uses a set of ledger events:

- Skip rejected events.
- Skip events with blank account IDs or zero amounts.
- Normalize account IDs with trim and uppercase.
- Deduplicate by event ID, keeping the first occurrence in source order.
- Sum amounts per account in integer cents.
- Report overflow instead of silently wrapping around.

The reference uses a sequential loop. The graph runs per-event transforms on an executor, waits for all tasks to complete, and then reduces in source order. The two implementations do not share transform functions.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class SequentialVsGraphTest {
    record RawEvent(
            String eventId,
            String accountId,
            long amountCents,
            boolean accepted) {
        RawEvent {
            Objects.requireNonNull(eventId, "eventId");
        }
    }

    record LedgerEntry(
            String eventId,
            String accountId,
            long amountCents) {}

    // Independent, deliberately simple oracle.
    static Map<String, Long> sequential(List<RawEvent> events) {
        Map<String, Long> totals = new TreeMap<>();
        Set<String> seenEventIds = new HashSet<>();

        for (RawEvent event : events) {
            if (!seenEventIds.add(event.eventId())) {
                continue;
            }
            if (!event.accepted()) {
                continue;
            }

            String account = event.accountId();
            if (account == null) {
                continue;
            }
            account = account.strip().toUpperCase(Locale.ROOT);
            if (account.isEmpty() || event.amountCents() == 0) {
                continue;
            }

            long current = totals.getOrDefault(account, 0L);
            totals.put(
                    account,
                    Math.addExact(current, event.amountCents()));
        }

        return Collections.unmodifiableMap(totals);
    }

    // Graph-side transform is separate from the reference implementation.
    static Optional<LedgerEntry> graphTransform(RawEvent event) {
        if (!event.accepted()) {
            return Optional.empty();
        }

        if (event.accountId() == null) {
            return Optional.empty();
        }

        String normalizedAccount =
                event.accountId().strip().toUpperCase(Locale.ROOT);
        if (normalizedAccount.isEmpty() || event.amountCents() == 0) {
            return Optional.empty();
        }

        return Optional.of(new LedgerEntry(
                event.eventId(),
                normalizedAccount,
                event.amountCents()));
    }

    static Map<String, Long> graph(
            List<RawEvent> events,
            Executor executor) {
        // Deduplication is source-order-sensitive, so perform it before fan-out.
        List<RawEvent> firstOccurrenceById = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        for (RawEvent event : events) {
            if (seen.add(event.eventId())) {
                firstOccurrenceById.add(event);
            }
        }

        // Independent map tasks can finish in any order.
        List<CompletableFuture<Optional<LedgerEntry>>> tasks =
                new ArrayList<>();
        for (RawEvent event : firstOccurrenceById) {
            tasks.add(CompletableFuture.supplyAsync(
                    () -> graphTransform(event),
                    executor));
        }

        CompletableFuture<?>[] allTasks =
                tasks.toArray(CompletableFuture<?>[]::new);

        // allOf waits for every map task. Reduction reads results in source order.
        return CompletableFuture.allOf(allTasks)
                .thenApply(ignored -> {
                    Map<String, Long> totals = new TreeMap<>();
                    for (CompletableFuture<Optional<LedgerEntry>> task : tasks) {
                        task.join().ifPresent(entry ->
                                totals.merge(
                                        entry.accountId(),
                                        entry.amountCents(),
                                        Math::addExact));
                    }
                    return Collections.unmodifiableMap(totals);
                })
                .join();
    }

    static void testEquivalentResults(Executor executor) {
        List<RawEvent> events = List.of(
                new RawEvent("e-1", " acct-a ", 1_200, true),
                new RawEvent("e-2", "acct-b", 500, true),
                new RawEvent("e-3", "ACCT-A", -200, true),
                new RawEvent("e-4", "   ", 900, true),
                new RawEvent("e-5", "acct-b", 1_000, false),
                new RawEvent("e-6", "acct-b", 700, true),
                // Duplicate ID: first occurrence wins, so this event is ignored.
                new RawEvent("e-2", null, 999, true)
        );

        Map<String, Long> expected = new TreeMap<>();
        expected.put("ACCT-A", 1_000L);
        expected.put("ACCT-B", 1_200L);

        Map<String, Long> reference = sequential(events);
        Map<String, Long> actual = graph(events, executor);

        assertEquals(expected, reference, "reference fixture");
        assertEquals(reference, actual, "graph vs reference");
        assertEquals(
                List.of("ACCT-A", "ACCT-B"),
                new ArrayList<>(actual.keySet()),
                "canonical key order");
    }

    static void testEmptyInput(Executor executor) {
        Map<String, Long> expected = Map.of();
        assertEquals(expected, sequential(List.of()), "empty reference");
        assertEquals(expected, graph(List.of(), executor), "empty graph");
    }

    static void testPermutationInvariant(Executor executor) {
        List<RawEvent> original = List.of(
                new RawEvent("p-1", "A", 10, true),
                new RawEvent("p-2", "B", 20, true),
                new RawEvent("p-3", "A", 30, true)
        );
        List<RawEvent> permuted = List.of(
                original.get(2),
                original.get(0),
                original.get(1)
        );

        Map<String, Long> first = graph(original, executor);
        Map<String, Long> second = graph(permuted, executor);
        assertEquals(first, second, "permutation invariant aggregate");
        assertEquals(sequential(original), first, "first order reference");
        assertEquals(sequential(permuted), second, "permuted reference");
    }

    static void testOverflow(Executor executor) {
        List<RawEvent> events = List.of(
                new RawEvent("o-1", "A", Long.MAX_VALUE, true),
                new RawEvent("o-2", "A", 1, true)
        );

        boolean referenceFailed = false;
        try {
            sequential(events);
        } catch (ArithmeticException expected) {
            referenceFailed = true;
        }

        boolean graphFailedWithOverflow = false;
        try {
            graph(events, executor);
        } catch (CompletionException error) {
            graphFailedWithOverflow =
                    rootCause(error) instanceof ArithmeticException;
        }

        if (!referenceFailed || !graphFailedWithOverflow) {
            throw new AssertionError(
                    "Both implementations must report arithmetic overflow");
        }
    }

    static Throwable rootCause(Throwable error) {
        while (error instanceof CompletionException
                && error.getCause() != null) {
            error = error.getCause();
        }
        return error;
    }

    static void assertEquals(
            Object expected,
            Object actual,
            String label) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                    label + " mismatch: expected=" + expected
                            + ", actual=" + actual);
        }
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);
        try {
            testEquivalentResults(executor);
            testEmptyInput(executor);
            testPermutationInvariant(executor);
            testOverflow(executor);
            System.out.println("ALL DIFFERENTIAL TESTS PASSED");
        } finally {
            executor.shutdown();
            try {
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    executor.shutdownNow();
                }
            } catch (InterruptedException error) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

Save as `SequentialVsGraphTest.java`, compile, and run with JDK 17+:

```text
javac SequentialVsGraphTest.java
java SequentialVsGraphTest
```

Output:

```text
ALL DIFFERENTIAL TESTS PASSED
```

### Walkthrough

- `sequential` is the oracle using a loop and updating a `TreeMap`.
- `graphTransform` is written separately and does not invoke the oracle's transform logic.
- The graph deduplicates before fan-out because the first-wins event ID policy depends on source order.
- Map tasks execute concurrently via the executor.
- `allOf` waits for all tasks to complete before reducing.
- Reduction reads futures in source order to preserve addition and overflow semantics.
- `Map.equals` checks keys/values; checking the key list separately verifies the canonical representation.
- The overflow test accepts the graph's `CompletionException` wrapper while checking that the root cause is `ArithmeticException`.

This example illustrates a finite graph with parallel transforms and a final reduction. It does not simulate broker offsets, durable sinks, retries, or crash recovery; those aspects require separate integration tests.

## 14. Edge cases needed in a test suite

| Category | Input/configuration | What to verify |
| --- | --- | --- |
| Empty | No events | Empty output, proper completion |
| Single | One valid event | Correct output |
| Duplicate | Same event ID multiple times | Correct duplicate policy |
| Invalid | Null/blank/malformed fields | Reject/error per contract |
| Boundary | 0, min/max, negative amounts | Correct rules and no silent overflow |
| Large input | Many partitions/batches | No lost records, no OOM |
| Out of order | Reversed completion order | Preserve or ignore order per contract |
| Slow sink | Slow consumer | Backpressure and bounded queues work |
| Failure | One processor throws | Error propagates properly |
| Cancellation | Cancelled mid-pipeline | Stops accepting work and cleans up |
| Retry | Timeout after side effect | No duplicate side effects created |
| Restart | Crash between commit/checkpoint | Replay and state are correct |
| Time | Late events/window boundaries | Watermark and allowed lateness are correct |
| Numeric | Sums near limits | Overflow/precision policy holds |

## 15. Reading diffs when results diverge

When a test fails, do not just print two huge maps. Produce a concise report:

1. Input seed or relevant event IDs.
2. Keys missing in the graph output.
3. Keys appearing only in the graph output.
4. Keys with differing values.
5. Duplicated or missing records.
6. The last stage where both runs still agreed.
7. Executor, parallelism, queue size, and checkpoint.

Example report:

```text
Mismatch:
  account: ACCT-A
  reference: 12500
  graph:     12300
  delta:      -200

Input events:
  e-101 accepted +5000
  e-102 accepted +7500
  e-103 accepted -200

Last matching stage:
  normalize

First divergent stage:
  aggregate
```

Stage-by-stage reporting pinpoints whether the bug lies in normalize, filter, transform, aggregate, or sink. For large graphs, you can compute digests per partition/window to narrow the scope before saving full payloads.

## 16. Separating performance testing from correctness testing

The sequential version is typically slower than the parallel graph. Never use execution time to judge whether two results are equivalent.

Correctness tests need:

- Same input and contract.
- Independence from machine timing.
- Assertions on outputs, errors, state, and checkpoints.
- Timeouts solely to prevent hangs.

Performance benchmarks need:

- JVM and JIT warmup.
- Sufficiently large and representative datasets.
- Measurements of throughput, latency, allocation, and GC.
- Variations in parallelism, batch size, and queue capacity.
- Controlled I/O and benchmark environment.
- Comparison of identical semantics and identical amounts of work.

Do not benchmark a graph with different retry or side-effect behavior against a sequential version and conclude the graph is faster. Both implementations must perform the exact same business work.

## 17. Checklist for verifying a graph against a sequential baseline

Before accepting a graph:

1. Is the oracle independent of the graph implementation?
2. Have expected outputs of small fixtures been manually verified?
3. Does the contract define values, order, multiplicity, and duplicates?
4. Does the comparator preserve duplicate counts when needed?
5. Has the graph completed/drained before collecting outputs?
6. Are errors compared by category and root cause?
7. Are side effects faked or guarded by idempotency?
8. Are state/checkpoints compared alongside outputs?
9. Have multiple parallelism and buffer levels been tested?
10. Are property/metamorphic tests valid under the calculation's algebra?
11. Do numeric precision, timestamps, and timezones have explicit policies?
12. Are failures, cancellations, timeouts, and restarts tested?
13. Do test failures save seeds/inputs for replay?
14. Are performance benchmarks separated from correctness assertions?

## 18. Summary

Comparing a graph against a sequential implementation is a strong verification technique when the graph involves concurrency, multiple stages, and state. The sequential version serves as an independent oracle; the graph must yield equivalent results under an explicit contract covering values, cardinality, ordering, errors, state, checkpoints, and side effects.

Choosing the right comparator is critical: sequence when order matters, multiset when multiplicity matters without order, and map when comparing aggregates. Differential testing can be combined with property-based and metamorphic testing to broaden test coverage; crash/restart and side-effect tests must exercise real commit boundaries.

A graph is trustworthy only when it both matches the defined semantics and guarantees **no lost data, no unpermitted duplicates, and proper recovery after faults**. A sequential baseline clarifies those semantics and turns them into repeatable checks.
