# End-to-End Pipeline Testing with Isolated Sources and Sinks

## 1. Problem and Objectives

In a **DATA_PROCESSING** system, data typically flows through multiple steps before publication:

~~~text
Data source
   ↓ read
Normalize → validate → filter → deduplicate
   ↓
Transform → group / join / aggregate
   ↓
Build output → write to sink
~~~

Testing normalization or aggregation functions in isolation proves only that each function works when called directly. Wiring bugs between steps can still corrupt final outputs: fields get renamed, records get filtered before normalization, duplicates get counted twice, or outputs write out of order.

**End-to-end testing with isolated sources and sinks** runs the real processing flow from read point to publish point using dedicated test sources and test sinks per test case. We control all inputs, observe all outputs, and create zero side effects on production systems.

After this lesson, learners can:

- Define end-to-end test boundaries for batch or streaming pipelines.
- Replace read/write adapters with test implementations having clear contracts.
- Design fixtures, expected results (*test oracles*), and pipeline invariants.
- Test success paths, invalid data, empty inputs, and suppression of partial output publishing.
- Distinguish isolating I/O from mocking out business logic; know when closer-to-production integration environments are required.

## 2. Test Boundaries: Keep Processing Real, Isolate Connectivity

A testable design injects read and write ports into the pipeline via constructor:

~~~mermaid
flowchart LR
    A["Test Source<br/>Memory / File / Test DB"] --> B["Real Pipeline<br/>normalize → filter → dedup → aggregate"]
    B --> C["Test Sink<br/>Memory / Temp file / Test DB"]
    D["Controlled Fixture"] --> A
    C --> E["Assertions: data, write counts, errors"]
~~~

Tests execute **all real processing steps** and invoke the pipeline's actual write port. Only external I/O boundaries swap to test implementations. If you mock out filtering, grouping, and transformation functions, you are no longer testing end-to-end.

| Component | How to Handle in Tests | What to Verify |
|---|---|---|
| Source (file, API, queue, database) | Immutable lists, temp files, or test-environment sources | Pipeline reads prepared data accurately and completely |
| Normalize, filter, transform, join, aggregate | Run real code | Business outcomes stay accurate across all stages |
| State, clock, scheduler (if any) | Dedicated state and controllable clocks | No cross-test data/timing contamination |
| Sink (file, table, topic, API) | Collecting writer or test-dedicated sink | Data written accurately; no extra writes or writes on failure |
| Out-of-scope external services | Contract-clear stubs or test service containers | Zero calls to production resources |

This is **in-boundary end-to-end testing**. It runs fast with in-memory sources/sinks, yet does not verify that JDBC drivers, Kafka configs, cloud IAM permissions, or production networks work. To verify those adapters, use integration tests against dedicated test databases, brokers, or object storage.

## 3. Designing a Repeatable Test Case

Suppose a pipeline ingests sales transactions and outputs totals per customer. Define business rules before writing tests:

1. Process only transactions with status `PAID`, ignoring case and outer whitespace.
2. Customer codes are `trim`med and uppercased using `Locale.ROOT`.
3. Among `PAID` transactions, each `eventId` is counted once, taking its first appearance.
4. Sum only positive amounts; money uses `BigDecimal` to avoid `double` rounding errors.
5. Output is sorted by customer code for stable comparison.
6. Call the sink only after computing all results. If converting any transaction fails, halt before publishing any part of the batch.

Example fixture and expected outcomes:

| Event | Customer | Amount | Status | Processing Outcome |
|---|---|---:|---|---|
| e1 | ` a ` | 10.00 | ` paid ` | A receives 10.00 |
| e2 | A | 2.50 | PAID | A receives another 2.50 |
| e2 (dup) | A | 2.50 | PAID | Skipped due to duplicate ID |
| e3 | ` b ` | 7.00 | PAID | B receives 7.00 |
| e4 | B | 50.00 | VOID | Skipped due to status |
| e5 | B | -9.00 | PAID | Skipped due to non-positive amount |

**Oracle:** sink receives exactly two rows `A → 12.50` and `B → 7.00`, ordered A then B, in exactly one publish call.

A quality test checks both **output values** and **side effects**. Checking only that the method completes without throwing misses wrong sums, duplicate writes, or missing writes.

## 4. Complete Example in Java 17 and JUnit 5

The following example places source, sink, pipeline, and tests inside one file `FullPipelineTest.java`. To focus on testing, it uses two minimal interfaces `Source` and `Sink`; in real apps, implementations could use JDBC, file readers, Kafka, or HTTP.

~~~java
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class FullPipelineTest {
    record RawEvent(
            String eventId,
            String customerCode,
            String amountText,
            String state
    ) {}

    record CustomerTotal(String customerCode, BigDecimal total) {}

    interface Source {
        List<RawEvent> read();
    }

    interface Sink {
        void publish(List<CustomerTotal> rows);
    }

    static final class MemorySource implements Source {
        private final List<RawEvent> fixture;

        MemorySource(List<RawEvent> fixture) {
            this.fixture = List.copyOf(fixture);
        }

        @Override
        public List<RawEvent> read() {
            return fixture;
        }
    }

    static final class MemorySink implements Sink {
        private List<CustomerTotal> snapshot = List.of();
        private int publishCalls;

        @Override
        public void publish(List<CustomerTotal> rows) {
            snapshot = List.copyOf(rows);
            publishCalls++;
        }

        List<CustomerTotal> snapshot() {
            return snapshot;
        }

        int publishCalls() {
            return publishCalls;
        }
    }

    static final class SalesPipeline {
        private final Source source;
        private final Sink sink;

        SalesPipeline(Source source, Sink sink) {
            this.source = source;
            this.sink = sink;
        }

        void run() {
            Set<String> seenPaidIds = new HashSet<>();
            Map<String, BigDecimal> totals = new HashMap<>();

            for (RawEvent raw : source.read()) {
                if (!"PAID".equalsIgnoreCase(raw.state().trim())) {
                    continue;
                }
                if (!seenPaidIds.add(raw.eventId())) {
                    continue;
                }

                String customer = raw.customerCode()
                        .trim()
                        .toUpperCase(Locale.ROOT);
                if (customer.isEmpty()) {
                    throw new IllegalArgumentException("empty customerCode");
                }

                BigDecimal amount = new BigDecimal(raw.amountText().trim());
                if (amount.signum() <= 0) {
                    continue;
                }
                totals.merge(customer, amount, BigDecimal::add);
            }

            // Publish only after the entire batch succeeds.
            List<CustomerTotal> output = totals.entrySet()
                    .stream()
                    .sorted(Map.Entry.comparingByKey())
                    .map(e -> new CustomerTotal(e.getKey(), e.getValue()))
                    .toList();

            sink.publish(output);
        }
    }

    @Test
    void completeFlowPublishesExpectedTotalsOnce() {
        Source source = new MemorySource(List.of(
                new RawEvent("e1", " a ", " 10.00 ", " paid "),
                new RawEvent("e2", "A", "2.50", "PAID"),
                new RawEvent("e2", "A", "2.50", "PAID"),
                new RawEvent("e3", " b ", "7.00", "PAID"),
                new RawEvent("e4", "B", "50.00", "VOID"),
                new RawEvent("e5", "B", "-9.00", "PAID")
        ));
        MemorySink sink = new MemorySink();

        new SalesPipeline(source, sink).run();

        assertEquals(List.of(
                new CustomerTotal("A", new BigDecimal("12.50")),
                new CustomerTotal("B", new BigDecimal("7.00"))
        ), sink.snapshot());
        assertEquals(1, sink.publishCalls());
    }

    @Test
    void invalidAmountDoesNotPublishPartialResults() {
        Source source = new MemorySource(List.of(
                new RawEvent("e1", "A", "10.00", "PAID"),
                new RawEvent("e2", "B", "not-a-number", "PAID")
        ));
        MemorySink sink = new MemorySink();

        assertThrows(NumberFormatException.class,
                () -> new SalesPipeline(source, sink).run());
        assertEquals(List.of(), sink.snapshot());
        assertEquals(0, sink.publishCalls());
    }

    @Test
    void emptyInputPublishesAnEmptySnapshot() {
        MemorySink sink = new MemorySink();

        new SalesPipeline(new MemorySource(List.of()), sink).run();

        assertEquals(List.of(), sink.snapshot());
        assertEquals(1, sink.publishCalls());
    }
}
~~~

### Reading the Test Results

- `completeFlowPublishesExpectedTotalsOnce` runs from the test source through filtering, normalization, deduplication, and aggregation to the sink. Two assertions catch both calculation bugs and wrong publish counts.
- `invalidAmountDoesNotPublishPartialResults` intentionally places bad data **after** a valid record. If the pipeline wrote records incrementally while processing, this test catches leaked partial output before the error occurred.
- `emptyInputPublishesAnEmptySnapshot` clarifies the contract: an empty batch still publishes an empty snapshot. In systems required to skip empty batches, update the rule and assertion consistently.

`MemorySource` retains an immutable copy of the fixture; `MemorySink` records the output snapshot and call count. Each test method constructs fresh source, sink, and pipeline instances so tests never depend on execution order.

The example proves **no partial publishing when failures occur prior to calling the sink**. It does not prove atomicity if a real sink fails mid-write: that requires transactions, writing to staging then committing, or recoverable export mechanisms.

### Why Not Mock Individual Steps?

If tests stub return values for `normalize()`, `filter()`, or `aggregate()`, final assertions can pass even when real processing code is broken. For end-to-end testing, supply **raw records at the source** and observe **published results at the sink**. Add assertions on metrics or dead-letter outputs when they are part of the contract, while avoiding coupling tests to unnecessary internal implementation details.

## 5. Isolating Sources and Sinks Across Multiple Tiers

### In-Memory: Fast Coordination Logic Testing

`List`-backed sources and collecting sinks suit pure Java batch pipelines, Java Collections, and Stream API. Every test creates fresh fixtures, uses immutable structures where possible, and checks write counts when contracted.

Never share mutable `static` variables or singleton sinks across tests; leftover state makes results depend on test execution order.

### Files: Testing Formats and File Ownership

When pipelines read/write real CSV, JSON, or Parquet, create a dedicated temporary directory per test (e.g., JUnit 5's `@TempDir`), write fixtures there, and run the pipeline with temp input/output paths. Read back the **contents** of output files and verify schema, encoding, records, and ordering if ordering is contracted. Afterward, temp directories clean up automatically.

File-level tests catch parsing and serialization bugs that in-memory tests miss—such as Unicode characters, newlines, delimiters, timezones, or decimal formatting.

### Databases, Queues, and Distributed Services: Adapter Testing

When verifying real interactions with JDBC, Kafka, or storage services, use dedicated test databases/schemas, topics, and buckets—optionally spun up via Testcontainers or appropriate emulators. Every test case needs:

- Isolated resource names or partition keys so parallel tests never cross-read or cross-write.
- Versioned seed data, stable seeds, and cleanup after runs.
- Deterministic observation points: querying target tables, consuming from test topics, or reading exported files.
- Bounded waits on completion conditions instead of speculative `Thread.sleep(...)`.

Choose test tiers based on the bugs you want to catch: in-memory verifies rules and wiring; file/DB/broker tests additionally verify adapters, schemas, transactions, and infrastructure behavior.

## 6. Scenario Coverage Matrix

| Scenario | Prepare at Source | Observe at Sink |
|---|---|---|
| Basic flow | Multiple valid records, multiple customers | Exact sums and output record counts |
| Normalization | Mixed case, whitespace, Unicode if schema permits | Keys normalized accurately; no split groups |
| Filtering & routing | Excluded statuses or failing amount conditions | Excluded records omitted; verify error branch if present |
| Duplicate data | Repeated ID in one batch or on replay | Not counted twice per dedup policy |
| Empty input | Empty list | Empty behavior per contract: empty snapshot written or skipped |
| Invalid data | Missing fields, bad format, missing join key | Error, dead-letter, or skip per policy; zero partial leaks |
| Sink failure | Sink throws on publish | Retry/rollback state and error code match contract |
| Reruns | Same fixture, config, and initial state | Reproducible outputs; verify idempotency if sink may rewrite |
| Numeric & time boundaries | Large values, rounding, timezones, window-edge events | Totals and time bucketing follow rules |

Not every pipeline needs every row above. Choose based on **the processing contract**—for example, skip join cases if there is no join. When joins exist, include fixtures for matching keys, unmatched keys, multi-match fan-out, and missing reference records.

## 7. Extending to Streaming and Distributed Processing

In streaming, isolated sources and sinks remain helpful, yet outcomes also depend on time and state. A strong test controls **event time**, **processing time**, watermarks, and window closing:

1. Emit events at deterministic timestamps, including late arrivals and out-of-order deliveries.
2. Drive clocks or watermarks via framework test utilities; avoid relying on real wall-clock time.
3. Capture interim updates or final results for each window at the test sink.
4. Inspect outputs before and after window closure; verify late-event policies.
5. For stateful pipelines, initialize isolated state and test restart/checkpoint recovery if required by the system.

In distributed pipelines, add tests for replays, retries, partitions, out-of-order handling, and load pressure. Distinguish clearly:

- **Determinism:** identical inputs and initial state produce identical logical outcomes regardless of execution schedule.
- **Idempotency:** reprocessing the same event or batch does not corrupt published results.
- **Delivery guarantee:** at-most-once, at-least-once, or exactly-once is an end-to-end property of the full processing and sink path, never provable from an in-memory sink test alone.

When output order is unguaranteed (such as across multiple partitions), compare by key and value or as frequency multisets. Assert strict ordering only when order is genuinely contracted.

## 8. Common Test Design Mistakes

**Tests accidentally hitting real resources.** Pipelines creating DB or queue connections from environment variables break isolation. Fix by passing configs and sources/sinks via dependency injection; use dedicated test configs and identifiable test resource names.

**Asserting too little.** Checking only that the pipeline threw no error or called the sink once misses wrong amounts, missing rows, duplicates, and wrong group keys. Verify full relevant outputs alongside write-count invariants.

**Shared fixtures.** Parallel tests can collide on shared files, DB tables, topics, or caches. Allocate isolated resources per test, clean state afterward, and avoid test-order dependencies.

**Faking atomicity.** An in-memory sink receiving a single list only proves the pipeline called publish after computing. It does not prove a real sink's transaction rolls back. Test transactions using real test adapters and infrastructure.

**Relying on fixed sleeps.** In streaming, `sleep(1000)` makes tests flaky. Use test clocks, controllable watermarks, or bounded condition waits on outputs.

**Computing expected outputs with the algorithm under test.** Reusing the same aggregation function to produce expected output copies bugs into both actual and expected. For small fixtures, precompute expected values from the contract like `A = 10.00 + 2.50 = 12.50`.

## 9. Completion Criteria

Before considering end-to-end testing of a DATA_PROCESSING pipeline trustworthy, verify that:

- Tests initialize sources, sinks, state, and time independently.
- Test inputs flow through all real processing steps in scope.
- Expected outputs derive from business requirements, including record counts and group keys.
- Assertions check **output contents** plus critical side effects: write counts, no writes on failure, error branches if any.
- Boundary and failure cases execute according to pipeline policy.
- Re-running tests with identical fixtures gives stable results without depending on production or leftover state.
- Real sink guarantees—transactions, retries, and idempotency—are verified with proper integration tests.

The core idea is placing **controllable data at the input** and **observable results at the output**, while running the real processing logic intact in between. That way, any change to normalization, filtering, grouping, or publishing is verified by its impact on the whole pipeline's final output.
