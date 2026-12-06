# Controlling Large Inputs, Structural Depth, and Computational Cost

A data processing pipeline can exceed resource limits even when input data is **syntactically valid**. A CSV file tens of gigabytes long, deeply nested JSON, a join key appearing millions of times, or a CPU-heavy regular expression can slow the system, exhaust memory, stall queues, and starve other requests. In many cases, an attacker needs no write access to source code—only control over the content or size of data entering the pipeline.

In the **Security** chapter of the **DATA_PROCESSING** module, we learn how to bound resources during normalization, filtering, transformation, grouping, joining, and aggregation with **Java Collections, the Stream API**, and batch, streaming, or distributed engines. The goal is to protect system availability, control CPU/RAM/I/O consumption, and still clearly determine which results are accepted, rejected, or retried.

## 1. Threat Model: Small Inputs Can Still Cause Massive Work

Safety cannot be judged solely by input file size. Processing cost also depends on **structure** and **algorithms**.

| Input Type | How Cost Grows Abnormally | Potential Consequence |
| --- | --- | --- |
| Huge CSV/JSON file | Reading entirely with `readAllLines()`, `toList()`, or parsing into a tree | Heap exhaustion, prolonged GC, worker stalls |
| One extremely long line or field | Parser allocates a massive `String` or buffer | Exceeds memory budget even with few rows |
| Deeply nested JSON/XML | Parser or recursive traversal descends per node | `StackOverflowError` or excessive CPU |
| JSON with too many nodes/keys or duplicate keys | Hash maps, object trees, and schema checks grow with element count | High memory usage, unintended field-overwrite logic |
| Compressed data with high expansion ratio | Small compressed payload expands into massive uncompressed data | "Decompression bomb", RAM/disk exhaustion |
| Many-to-many join | Key appearing `n` times on left and `m` times on right produces `n × m` pairs | Explosion of intermediate and output records |
| `groupBy` on unbounded keys | Every event contains a distinct key | Unbounded state or map growth |
| Pathological regex | Repeated backtracking on user-supplied strings | Prolonged CPU spin, blocked threads |
| High concurrency | Each "valid" request consumes a slice of heap/CPU | System-wide overload, loss of fairness across tenants |

These are forms of **resource exhaustion**. They can arise from malicious inputs, malformed data, or legitimate traffic spikes. Protections must operate regardless of cause.

### Security Invariants to Preserve

1. **No processing step may consume unbounded resources** proportional to untrusted input scale.
2. **Limits are enforced before large allocations or data amplification**, not merely checked after building the entire structure.
3. **Rejected data must never be acknowledged as successfully processed**, unless policy explicitly allows controlled dropping and records the discard outcome.
4. **A single request or tenant cannot exhaust the shared budget**, even when individual events remain below thresholds.
5. **Limit errors must be observable and testable** without leaking full payloads, tokens, or personal information into logs.

## 2. Setting Budgets Across Multiple Dimensions

A single `maxRequestBytes` threshold is not enough. Separate budgets are needed for **raw input, parsed structures, computational steps, retained state, and output volume**.

| Limit | Enforcement Point | Example Values for Discussion |
| --- | --- | --- |
| Received bytes | API gateway, consumer, reader | Max 8 MiB per message |
| Decompressed bytes | Decompression stream before parser | Max 32 MiB per message |
| Structural depth | Configured directly on parser | Max 32 object/array levels |
| String length, digit count, field name length | Parser/schema validator | 8 Ki chars/field; bounded number length |
| Node/token/element count | Counter inside parser | Max 100,000 tokens |
| Line count and per-line length | CSV/NDJSON reader | Max 100,000 lines, 16 Ki chars/line |
| Open group/window keys | State store/aggregator | Max 20,000 concurrent keys |
| Join/output pair count | Before and during join step | Max 1 million output records per batch |
| Total time/work units | Scheduler/worker | 10-second deadline and operation budget |
| Concurrency/buffer size | Bounded queues, thread pools, tenant quotas | Max 4 tasks/tenant, bounded queue |

**These numbers are design examples, not universal defaults.** Choose limits based on SLAs, actual data sizes, JVM configuration, business requirements, and load testing. Setting thresholds too low rejects valid data; setting them too high renders limits ineffective.

Specify every limit with an **explicit unit**: pre- vs. post-decompression bytes, Java UTF-16 code units vs. Unicode code points, JSON tokens vs. objects, outputs per message vs. per batch. Unit ambiguity can lead two components to believe they enforce the same policy while enforcing different bounds.

### Layered Control Diagram

```mermaid
flowchart TD
    A[Untrusted data source] --> B{Size, rate, quota}
    B -->|Exceeded| R[Reject or quarantine under control]
    B -->|Valid| C[Decompress with byte and entry limits]
    C --> D[Parser with max depth, string, token caps]
    D --> E[Validate schema and record count]
    E --> F[Filter / map / join with work budget]
    F --> G[Bounded group/window state]
    G --> H[Sink: output quota and backpressure]
    H --> I[Commit results and acknowledge progress]
    C -->|Exceeded| R
    D -->|Exceeded| R
    E -->|Exceeded| R
    F -->|Exceeded| R
    G -->|Exceeded| R
```

Limits are not checked only at ingestion. After `flatMap` or `join`, record count can multiply far beyond the input; after `groupBy`, group count can equal event count; when writing outputs, buffers can grow if the sink slows down.

## 3. Limiting Bytes and Lines **Before** Materializing

In batch processing, patterns like the following easily cause uncontrolled allocation on externally supplied files:

```java
// Unsuitable for untrusted input files of unbounded size:
List<String> lines = Files.readAllLines(path);
List<Row> rows = lines.stream().map(this::parse).toList();
```

Even `BufferedReader.readLine()` can allocate a huge string if a line lacks newline characters. Switching to line-by-line streaming without bounding **each line's length** is still unsafe.

The Java 17 example below allocates at most one bounded line at a time and caps total bytes read and line count. The stream is closed on completion, and input is processed line by line.

```java
import java.io.BufferedReader;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import java.util.function.Consumer;

final class SafeLineReader {
    private SafeLineReader() {}

    static final class InputLimitExceeded extends IOException {
        InputLimitExceeded(String message) { super(message); }
    }

    // Use directly with reader; avoid skip/mark/reset through this wrapper.
    static final class BoundedBytes extends FilterInputStream {
        private final long limit;
        private long consumed;

        BoundedBytes(InputStream source, long limit) {
            super(Objects.requireNonNull(source));
            if (limit < 1) throw new IllegalArgumentException("limit");
            this.limit = limit;
        }

        private void add(long n) throws IOException {
            if (n > limit - consumed) {
                throw new InputLimitExceeded("Input byte limit exceeded");
            }
            consumed += n;
        }

        @Override public int read() throws IOException {
            int value = in.read();
            if (value >= 0) add(1);
            return value;
        }

        @Override public int read(byte[] buf, int off, int len)
                throws IOException {
            int count = in.read(buf, off, len);
            if (count > 0) add(count);
            return count;
        }

        @Override public long skip(long n) throws IOException {
            long skipped = in.skip(n);
            add(skipped);
            return skipped;
        }

        @Override public boolean markSupported() { return false; }
        @Override public synchronized void mark(int readlimit) { }
        @Override public synchronized void reset() throws IOException {
            throw new IOException("reset unsupported");
        }
    }

    static void readLines(
            InputStream source,
            long maxBytes,
            int maxLineChars,
            long maxRows,
            Consumer<String> rowHandler) throws IOException {
        Objects.requireNonNull(rowHandler);
        if (maxLineChars < 1 || maxRows < 1) {
            throw new IllegalArgumentException("Invalid limits");
        }

        var decoder = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        // Closing reader also closes the supplied InputStream.
        try (var reader = new BufferedReader(new InputStreamReader(
                new BoundedBytes(source, maxBytes), decoder))) {
            StringBuilder line = new StringBuilder(
                    Math.min(maxLineChars, 256));
            long rows = 0;
            boolean previousCR = false;
            int ch;

            while ((ch = reader.read()) != -1) {
                if (previousCR) {
                    previousCR = false;
                    if (ch == '\n') continue; // CRLF is a single line break.
                }
                if (ch == '\n' || ch == '\r') {
                    if (++rows > maxRows) {
                        throw new InputLimitExceeded("Too many rows");
                    }
                    rowHandler.accept(line.toString());
                    line.setLength(0);
                    previousCR = ch == '\r';
                    continue;
                }
                if (line.length() >= maxLineChars) {
                    throw new InputLimitExceeded("Line too long");
                }
                line.append((char) ch);
            }

            if (line.length() > 0) {
                if (++rows > maxRows) {
                    throw new InputLimitExceeded("Too many rows");
                }
                rowHandler.accept(line.toString());
            }
        }
    }
}
```

Usage:

```java
try (InputStream source = Files.newInputStream(path)) {
    SafeLineReader.readLines(
            source,
            8L * 1024 * 1024,    // 8 MiB read from source.
            16 * 1024,           // 16 Ki UTF-16 code units per line.
            100_000,             // 100,000 lines.
            line -> processOneLine(line));
}
```

Add imports `java.nio.file.Files` and `java.io.InputStream` in the caller class. `rowHandler` must **process in streaming fashion**, not accumulate all lines into a new list. If the callback throws an exception, agree on rollback, error-logging, and checkpoint policies; this snippet illustrates **input bounding**, not atomic result writing.

Key points:

- The byte limiter applies to data passing through `BoundedBytes`. Buffered parsers may read ahead slightly; if the source exceeds the threshold, the whole message is rejected per policy.
- `maxLineChars` measures Java **UTF-16 code units**, not UTF-8 bytes and not necessarily display characters. Thus **both** byte and line/field length limits are needed.
- When reading from a compressed stream, place counters **both before and after decompression**. An 8 MiB compressed limit does not protect memory against gigabytes of decompressed data.
- When a message exceeds a limit, do not acknowledge progress as succeeded if business rules require retaining or reprocessing it.

## 4. Bounding Structural Depth and Node Count Inside the Parser

JSON, XML, YAML, and tree-shaped structures can cause issues even in modest file sizes. For instance, an array nested thousands of levels deep can trigger `StackOverflowError` in a recursive parser or serializer.

```json
{"level1": {"level2": {"level3": {"value": 42}}}}
```

The nesting depth here is finite and small, but nesting can be repeated indefinitely. A JSON object with **millions of fields at one level** is shallow yet very wide; therefore **both depth and token/node count** must be bounded.

### Why Is Post-Parse Validation Too Late?

```java
// Insufficient protection for untrusted inputs:
Object document = mapper.readValue(input, Object.class);
validateDepth(document); // Entire tree already constructed before validation.
```

The parser may already have allocated massive memory or recursed too deeply before `validateDepth` runs. Enforce **parser-level limits**, including object/array depth, string/field-name length, number length, total tokens, and input size. If the library supports limit configuration, configure it **before parsing**; otherwise consider a streaming parser or a safer library.

Event-based parser pseudocode:

```text
parse(input, limits):
    parser = createParserWithNativeLimits(
        maxDepth,
        maxStringLength,
        maxNameLength,
        maxNumberLength
    )
    depth = 0
    tokens = 0
    while (token = parser.nextToken()) != EOF:
        tokens += 1
        if tokens > maxTokens: REJECT("TOO_MANY_TOKENS")

        if token is START_OBJECT or START_ARRAY:
            depth += 1
            if depth > maxDepth: REJECT("TOO_DEEP")

        if token is END_OBJECT or END_ARRAY:
            depth -= 1

        validateAllowedTypeAndField(token)

    if depth != 0: REJECT("INVALID_STRUCTURE")
```

Checking `token.text().length()` **after the parser has already constructed a huge `String`** does not necessarily protect memory. String/number/name length caps must be enforced as early as possible inside the parser. Verify your actual library version because configuration API names vary by parser.

For XML, beyond depth and element counts, configure the parser securely to **disable external entities** and unnecessary entity expansion, preventing internal resource reads or content amplification. For YAML with aliases/anchors, limit reference expansion and structural limits when supported; tree processing must still account for width and element count.

### Controlling Element Counts and Validity

A safe schema typically specifies:

- Maximum elements in a list; maximum fields in an object.
- Which fields are permitted; how unknown and duplicate field names are handled.
- Maximum string length; which control characters or escapes are allowed.
- Valid numeric ranges; maximum digits or exponent scale.
- Maximum relationships or cross-references; whether cycle detection is required.

When parsed data forms a graph with references, recursive traversal without cycle detection can loop infinitely. Where deep traversal is needed, prefer iterative algorithms with bounded stacks and visited-node tracking where appropriate; limits must still be enforced at the initial parse step.

## 5. Preventing Amplification from Join, flatMap, and groupBy

File limits do not guarantee **operation limits**. Consider two datasets where the same `productId` appears 20,000 times on the left and 30,000 times on the right. A many-to-many join generates:

\[
20\,000 \times 30\,000 = 600\,000\,000 \text{ pairs}
\]

A `flatMap` producing millions of copies per record carries a similar risk. Even if the source has only tens of thousands of rows, materializing a full `List<JoinedRow>` can exhaust heap or disk.

### Estimating and Capping Join Output Rows

When key frequency statistics are available for both sides, the expected number of join pairs is:

\[
\text{joinPairs}=\sum_{k} \text{leftCount}(k)\times\text{rightCount}(k)
\]

Java 17 example guarding multiplication and summation against overflow without building the output:

```java
import java.util.Map;

final class JoinBudget {
    private JoinBudget() {}

    static long estimatedPairs(
            Map<String, Long> leftCounts,
            Map<String, Long> rightCounts,
            long maxPairs) {
        if (maxPairs < 0) throw new IllegalArgumentException("maxPairs");

        long total = 0;
        for (var entry : leftCounts.entrySet()) {
            long left = entry.getValue();
            long right = rightCounts.getOrDefault(entry.getKey(), 0L);
            if (left < 0 || right < 0) {
                throw new IllegalArgumentException("Negative count");
            }

            // Check before multiplying to avoid overflow and budget overrun.
            if (right > 0 && left > (maxPairs - total) / right) {
                throw new IllegalStateException("Join output too large");
            }
            total += left * right;
        }
        return total;
    }
}
```

This code assumes the frequency maps already exist and counts are reliable. **Building the maps themselves must also bound key count**, record count, and memory; do not build two unbounded maps just to estimate. If pre-estimation is impossible, check an output counter **inside the loop before emitting**, with both a total budget and a per-key budget.

For `groupBy`, bound key cardinality and state lifetime. In streaming, per-`(key, window)` counters remain bounded in memory only when key count, open windows, and late-event retention are all constrained. If hard limits are unacceptable, move state to capacity-managed storage, spill-to-disk, or proper partitioning with quotas and backpressure.

### Preserving Semantics When Enforcing Limits

Never silently truncate output at the one-millionth record and publish it as if the join completed. Truncation corrupts total revenue, order counts, and report correctness. Choose an explicit policy:

1. **Reject the entire unit of work** before committing, logging a controlled error code.
2. **Split into resumable parts** with recovery checkpoints and reconcilable final outputs.
3. **Change algorithm or architecture** (partitioning, pre-aggregation, bounded state, database join) if large volume is normal business behavior.
4. **Intentional approximation** only when the product contract permits it and error bounds are explicitly published.

Never treat an incomplete calculation as a successful result when the contract requires exactness.

## 6. Controlling CPU Time and Algorithmic Complexity

Some algorithms cost near `O(n)` or `O(n log n)`, while others reach `O(n²)` or worse depending on input structure. For example, comparing every row against every other row in a batch jumps from one million to hundreds of millions of checks as input grows.

**Patterns to audit:**

- Nested-loop joins where an index or sort-merge could be used.
- Re-sorting an entire collection after every incoming record.
- String normalization via repeated `replaceAll` with regexes prone to catastrophic backtracking.
- Recursive tree parsing or graph joins without depth or node limits.
- Per-record external API calls with unbounded retries or excessive timeouts.

### Deadlines and Work Budgets

Setting an HTTP timeout alone is insufficient: the request may time out at the gateway while the worker keeps running and burning CPU. Combine:

- **End-to-end deadline:** maximum time from receipt to completion.
- **Step budget:** maximum elements, comparisons, emitted outputs, or retries.
- **Cooperative cancellation checks:** process in chunks and check `Thread.currentThread().isInterrupted()` or a cancellation signal at safe stopping boundaries.
- **Concurrency limits:** bounded thread pools/queues and per-tenant quotas; shed load at the source when saturated.

Small budget helper class for application-controlled loops:

```java
import java.time.Duration;

final class WorkBudget {
    private final long started = System.nanoTime();
    private final long timeoutNanos;
    private long remainingSteps;

    WorkBudget(long maxSteps, Duration timeout) {
        if (maxSteps < 1 || timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException("Invalid budget");
        }
        timeoutNanos = timeout.toNanos();
        remainingSteps = maxSteps;
    }

    void consume(long steps) {
        if (steps <= 0 || steps > remainingSteps) {
            throw new IllegalStateException("Work budget exceeded");
        }
        remainingSteps -= steps;
        if (System.nanoTime() - started >= timeoutNanos) {
            throw new IllegalStateException("Processing deadline exceeded");
        }
        if (Thread.currentThread().isInterrupted()) {
            throw new IllegalStateException("Processing interrupted");
        }
    }
}
```

Usage:

```java
WorkBudget budget = new WorkBudget(1_000_000, Duration.ofSeconds(10));
for (Row row : inputRows) {
    budget.consume(1);
    validateAndTransform(row);
}
```

**Example limitation:** a single `validateAndTransform` call could itself perform very expensive work or block. Apply budgets around **the actual costly operations**, configure I/O timeouts on dependencies, and avoid callbacks with unbounded runtime. `CompletableFuture.orTimeout` or caller-side timeouts complete the future with an error but do not necessarily stop background computation; do not rely on them as full CPU protection.

For regexes, bound input and pattern lengths, avoid patterns with explosive backtracking, and use parsers/expressions with predictable time bounds where needed. Trying to interrupt a Java thread stuck inside a regex with an external timer does not guarantee stopping execution. For operations that cannot be reliably cancelled, consider running them in an isolated process/environment with quotas and termination capability.

## 7. Compressed Data and Amplifying Formats

A tiny compressed file can expand into massive data or contain thousands of entries/files. Control all of the following simultaneously:

| Limit | What It Protects |
| --- | --- |
| Total compressed bytes | Bandwidth and ingestion load |
| Total decompressed bytes | RAM, disk, and downstream parsers |
| Max bytes per entry | Prevents a single abnormal entry from exhausting the budget |
| Entry count and directory depth | Prevents creating excessive files or paths |
| Max expansion ratio (auxiliary) | Detects abnormal amplification cases |
| Decompression deadline | Caps CPU and worker occupancy time |

Compression ratio is a useful signal, not a replacement for **absolute caps on decompressed bytes**. Some legitimate files compress very well; a file without a suspicious ratio can still be huge. For archives containing file paths, validate normalized destination paths to block writes outside allowed directories; never extract arbitrary entries directly to the filesystem without checks.

Enforce quotas **while reading decompressed bytes**, before passing them to an object-creating parser. If a stream is rejected midway, clean up temporary resources carefully and never leave partial output published as complete.

## 8. Batch, Streaming, and Distributed Systems Require Distinct Policies

### Batch: Limits per File, Job, and Tenant

When reading CSVs in batch, do not measure only individual file sizes. A job receiving thousands of small files can still exceed its total budget. Set thresholds for:

- File count, total bytes, total rows, and duration of the **entire job**.
- Maximum memory for intermediate sets, join indexes, and aggregates.
- Concurrent jobs per tenant and across the entire worker pool.
- Retry counts, temporary output storage, and sink write counts.

When legitimately large files occur, split them into independent chunks with identifiers and durable checkpoints. Do not read the entire file into RAM before splitting.

### Streaming: Limits per Message, Window, and Time

For unbounded event streams, always distinguish:

- **Per-message budget:** bytes, depth, tokens, field lengths, per-event processing cost.
- **Per-window budget:** key count, event count, total state size, window duration.
- **Per-consumer budget:** in-flight messages, buffers, read rate, parallel task count.
- **Global budget:** cluster-wide resources and fairness across tenants.

Late events must follow watermark and retention policies. State TTL must align with allowed lateness; expiring state early just to save RAM corrupts results.

Under overload, apply **backpressure** or controlled rejection rather than buffering into unbounded queues. Define clearly when consumers may commit offsets: transient errors like a slow sink typically require retry; permanently policy-violating records may go to dead-letter/quarantine after durably recording the decision. If writing to the DLQ fails, do not advance offsets and drop data.

### Distributed: Cumulative Cost and Skew

A single partition overloaded with records for one key can stall or OOM even when cluster-wide totals are under thresholds. Monitor **skew** per partition, limit join fan-out, bound post-`flatMap` counts, and track shuffle/network volume.

Partial aggregation before shuffling often reduces network traffic when operations are associative and preserve semantics. Broadcasting small dimension datasets can help, but replicating across many workers multiplies RAM cost by worker count. Thus **per-worker** and **cluster-wide** budgets must be controlled together.

## 9. Responding When Thresholds Are Exceeded: Fail Safely and Observably

Oversized events or anomalous structures need deterministic outcomes to prevent infinite retries or corrupted reports.

| Situation | Recommended Behavior | What to Avoid |
| --- | --- | --- |
| HTTP request exceeds byte cap | Reject early with appropriate status (typically `413`) | Reading entire payload before checking |
| JSON too deep or field too long | Return validation error with fixed code | Echoing entire payload in error message |
| Join exceeds output budget | Abort/fail unit of work; roll back if needed | Publishing truncated report silently |
| Stream hits unprocessable message | Quarantine/DLQ per policy, persist durably before advancing checkpoint | Retrying a poison message forever |
| Slow or full sink | Throttle, bounded retry with circuit breaker | Growing queues without bound |
| Tenant repeatedly exceeds quota | Throttle/reject per quota with fair scheduling | Letting one tenant starve all workers |

Distinguish **permanent data errors** (oversized, invalid schema) from **transient errors** (resource exhaustion from background load, slow network/sink). Permanent errors must not be retried infinitely on the same payload; transient errors need bounded retries with backoff without triggering a retry storm. Do not collapse everything into an unclassified `RuntimeException`.

**Minimal observability:** log `pipeline`, `stage`, error code (e.g., `INPUT_TOO_LARGE`, `MAX_DEPTH_EXCEEDED`, `JOIN_FANOUT_EXCEEDED`), limit type, threshold, non-sensitive measured value, timestamp, and run ID. Never log entire rejected strings or objects. Also bound log volume, metric label cardinality, and error-data retention.

## 10. Testing Limits and Verifying Results

Effective input-limit testing must include **boundary tests**, **adversarial tests**, and **resource/load tests**—not only small valid inputs.

| Test Case | Test Input | Expectation |
| --- | --- | --- |
| Just below/at/above byte limit | `maxBytes - 1`, `maxBytes`, `maxBytes + 1` | First two processed if valid; last rejected |
| Single line with no newline | String longer than `maxLineChars` | Stops reading without allocating unbounded String |
| Multi-byte UTF-8 | Strings with Vietnamese characters, emojis | Byte cap and char cap enforced in their proper units |
| Deeply nested JSON | Array nested `maxDepth + 1` levels | Parser rejects before building huge tree |
| Very wide JSON | Many elements/fields at shallow depth | Token/field count caps block properly |
| Abnormal compressed archive | Decompressed size exceeds cap | Stops reading and frees temporary resources |
| Many-to-many join key | `leftCount × rightCount > maxPairs` | Neither builds nor publishes over-budget output |
| High groupBy cardinality | Every event has a distinct key | State bounded/spilled per policy |
| Expensive regex/predicate | Valid syntax causing steep runtime growth | Work budget/deadline enforced |
| Multi-tenant concurrency | One tenant submits many consecutive jobs | Quotas keep other tenants served |
| Slow sink, full queue | Writer delayed/unresponsive | Backpressure or controlled failure, no OOM |
| Retry after mid-run failure | Partial results written before worker stops | No lost data and no partial output published as complete |

### JUnit 5 Example Testing Java Limits

This small test uses `SafeLineReader` and `JoinBudget` above. It demonstrates boundary rejection and avoiding huge join output allocation.

```java
import org.junit.jupiter.api.Test;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

class ResourceLimitsTest {
    @Test
    void acceptsAtLimitAndRejectsOneByteOver() throws Exception {
        byte[] input = "abc\n".getBytes(StandardCharsets.UTF_8);
        var accepted = new ArrayList<String>();
        SafeLineReader.readLines(
                new ByteArrayInputStream(input),
                4, 3, 1, accepted::add);
        assertEquals(java.util.List.of("abc"), accepted);

        assertThrows(SafeLineReader.InputLimitExceeded.class,
                () -> SafeLineReader.readLines(
                        new ByteArrayInputStream(input),
                        3, 3, 1, line -> {}));
    }

    @Test
    void rejectsTooLongLineBeforeBuildingIt() {
        byte[] input = "abcdef\n".getBytes(StandardCharsets.UTF_8);
        assertThrows(SafeLineReader.InputLimitExceeded.class,
                () -> SafeLineReader.readLines(
                        new ByteArrayInputStream(input),
                        100, 5, 10, line -> {}));
    }

    @Test
    void catchesJoinFanoutWithoutOverflow() {
        assertThrows(IllegalStateException.class,
                () -> JoinBudget.estimatedPairs(
                        Map.of("x", 20_000L),
                        Map.of("x", 30_000L),
                        1_000_000L));

        assertEquals(6, JoinBudget.estimatedPairs(
                Map.of("x", 2L, "y", 1L),
                Map.of("x", 3L),
                100L));
    }
}
```

This is **example test code to adopt**, not output from an actual test-suite run. For production pipelines, add integration tests that start fresh workers, measure peak memory and runtime on near-limit inputs, verify temp files/queues are cleaned up, verify checkpoints, and confirm sinks contain only complete results.

To obtain reliable performance signals, test varying data sizes and skews, measuring allocation rate, peak heap/RSS, p95/p99 latency, throughput, GC pauses, and rejected messages by reason. A logically sound threshold may still be set too high, causing resource exhaustion **before reaching the limit** under concurrent load.

## 11. Real-World Scenario: CSV → normalize → join → groupBy

Suppose a CSV ingestion API computes revenue by product category. Senders control line counts, field lengths, `productId` values, and duplicate counts.

Safe step-by-step design:

1. **Ingestion:** bound upload bytes, concurrent jobs, and tenant quotas; reject early on overrun.
2. **Reading:** stream CSV/NDJSON line by line, capping total rows and line/field lengths; real CSV parsers must handle quoted fields containing newlines—do not treat the line-reader example as a full CSV parser.
3. **Normalization:** validate `productId` length, character set, and encoding before transformations; avoid regexes with explosive cost.
4. **Join:** index dimension table by key; control duplicate keys, compute/count fan-out, and block before emitting pairs exceeding budget.
5. **Aggregation:** update category totals using key-bounded accumulators; if business keys legitimately grow large, choose spill/partitioning over an unbounded map.
6. **Writing results:** write in bounded batches, publish outputs upon completion; failures between commit and checkpoint require retry/idempotency rules.
7. **Monitoring:** track bytes/lines/tokens, output counts, key cardinality, duration, rejection rate, memory, and latency to tune budgets.

Legitimately large files can be routed to a dedicated batch flow with quotas and checkpoints—far safer than raising `maxBytes` for every request across the system.

## 12. Self-Check Exercises

Design a pipeline receiving order JSON, joining with a pricing table, grouping by `(region, category)`, and exporting a report. Define limit policies for **one message**, **one batch**, **one tenant**, and **the whole worker pool**.

1. Define limits for raw/decompressed bytes, depth, tokens, string length, `groupBy` key count, and join pair count; state units, enforcement points, and overrun behavior.
2. Write a test suite covering deep JSON, wide JSON, long strings, high-expansion compressed payloads, and large join fan-outs; all must be rejected before unbounded allocation.
3. Prove workers do not grow memory unboundedly when the sink slows and multiple tenants submit concurrently; identify the queues/backpressure and quotas providing protection.
4. Inject a failure between writing results and updating the checkpoint, then replay; verify final outputs are accurate without losing or duplicating valid data.
5. Explain when to reject inputs, when to offload to a checkpointed batch job, and when approximate aggregation is acceptable.

**Completion criteria:** every stage has verifiable resource budgets; over-limit data is handled transparently and safely; valid results remain accurate; and the system withstands adversarial inputs, large datasets, and concurrent load without relying on unbounded allocation or computation.
