# Distinguishing Full Load from Row-by-Row or Batch Reading

> **Chapter:** Data Reading  
> **Module:** `DATA_PROCESSING` — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API; extending the mindset to batch, streaming, distributed processing, state, time windows, load control, failures, and verification.

## 1. Learning Objectives

After this lesson, the learner will be able to:

1. Distinguish among three strategies: **full load (load all)**, **sequential row/record reading (row-by-row)**, and **chunked/batched reading and processing (chunk/batch)**.
2. Estimate the memory footprint, latency, throughput, and processing overhead of each strategy.
3. Implement all three reading strategies on the same file using Java 17, `Files.readAllLines`, `BufferedReader`, Java Collections, and the Stream API.
4. Identify operations that unintentionally retain the entire dataset even when the source is read sequentially.
5. Choose batch boundaries, handle malformed records, manage resources, and design safe re-reading when a pipeline fails.
6. Connect data reading approaches to normalization, filtering, joins, and aggregation, as well as batch, streaming, and distributed environments.

## 2. Three Reading Strategies: Differing in What Is Held in Memory

Imagine a source with millions of records. The business requirement is to compute revenue from paid orders:

```mermaid
flowchart LR
    S[(Data source)] --> R[Read data]
    R --> V[Validate and normalize]
    V --> F[Filter status PAID]
    F --> A[Aggregate revenue]
    A --> K[(Output sink)]
    V --> E[(Error sink)]
```

The logical diagram **does not require** holding every record in memory. The three reading strategies differ primarily in how they organize *feeding data to downstream stages*.

| Strategy | How it works | Source data held at once | When is it appropriate? |
|---|---|---|---|
| **Full load** | Reads the entire source into a `List`, array, or equivalent structure; processes afterward | Grows with total record count `N` | Small datasets, clearly bounded size, repeated random access needed |
| **Row/record-by-row** | Fetches one record, processes it, then fetches the next | Typically near one record plus read buffer | Large sources, sequential processing possible, early error detection needed |
| **Batch/chunk** | Accumulates up to `B` records, processes/writes the batch, then moves to the next | Grows with batch size `B` | Reducing database/API/sink calls or enabling vectorized processing |

`N` is the total number of records, and `B` is the chosen batch size. The table refers only to **memory for the data being read**; memory for aggregation state, caches, join tables, and outputs must still be accounted for separately.

### Conceptual diagram

```mermaid
flowchart TB
    subgraph X["Full load"]
      X1[(Entire source)] --> X2["List of N records in RAM"]
      X2 --> X3["Process"]
    end
    subgraph Y["Row-by-row"]
      Y1[(Source)] --> Y2["One record / small buffer"]
      Y2 --> Y3["Process immediately"]
      Y3 -. "Read next record" .-> Y1
    end
    subgraph Z["Batch"]
      Z1[(Source)] --> Z2["Buffer up to B records"]
      Z2 --> Z3["Process and write batch"]
      Z3 -. "Next batch" .-> Z1
    end
```

**Reading in batches does not automatically mean a "batch system."** A nightly batch program can still read row by row; conversely, a continuous event-processing application can group events into **micro-batches** before writing. Similarly, Java's `Stream<T>` is an API for processing sequences of elements; using `Stream` does not turn a program into a distributed streaming system.

## 3. Detailed Comparison of Memory, Latency, and Throughput

Let `S` be the size of the source data once represented as Java objects; `r` be the average in-memory size of one record; and `Mstate` be the memory used by processing state:

| Characteristic | Full load | Row-by-row | Batch |
|---|---|---|---|
| Read memory, approx. | `O(S)` or `O(N × r)` | `O(maxLine + buffer)` | `O(B × r)` |
| Total memory | Read memory + `Mstate` | Read memory + `Mstate` | Read memory + `Mstate` |
| Processing start time | Usually after full load completes | After the first valid line | After a full batch or end of source |
| Calls to sink | Can write once or in multiple batches | Easily falls into costly per-row writes | Can write multiple records in a single call |
| Fail early on bad data | Already read a lot of data before processing | Detectable as soon as the bad line is read | Detectable while building the batch |
| Sources larger than RAM | Unsuitable if all held in RAM | Suitable if processing state is bounded | Suitable when `B` fits within memory budget |
| Rerun after failure | Usually reruns the bounded dataset | Needs progress marker to resume | Convenient batch boundaries, but still needs checkpoints |

The complexities in the table are estimates for the reading portion, **not absolute memory guarantees**. For example, reading row by row and calling `collect(Collectors.toList())` brings memory back to `O(N)`; `groupingBy(customerId)` creates a map whose size depends on the **number of distinct keys**.

For full loads, file size on disk **does not equal** heap usage: `String`, arrays, objects, collection structures, and parsed representations all carry overhead. A file of a few hundred MB can generate a significantly larger object footprint when decoded and type-converted.

### Latency vs. throughput

- **Time-to-first-result latency:** row-by-row reading generally produces the first result earliest; batch reading waits to fill a batch; full loading usually waits until reading finishes.
- **Throughput (records/second):** batch reading can perform better when the sink has a high fixed cost per call, though an overly large batch increases wait time, GC pressure, and the risk of reprocessing many records.
- **Total completion time:** depends on read bandwidth, parsing CPU, sink speed, data structures, and caching; no single approach can be declared fastest without benchmarking under realistic load.

## 4. Shared Example Dataset

Assume the source is a UTF-8 file `orders.tsv`, **tab**-delimited, with one header line and four records:

```text
eventId	customerId	status	amountVnd
evt-01	c-01	PAID	120000
evt-02	c-02	PENDING	50000
evt-03	c-01	PAID	30000
evt-04	c-02	PAID	70000
```

Requirement: sum `amountVnd` for records with `status = PAID`. The correct result is **220000 VND**; the `PENDING` record is excluded. To compare reading approaches, the three examples below apply the **exact same parsing, validation, and filtering rules**.

This is a minimal TSV format for illustration only. It does not support fields containing tabs, embedded newlines, escaping/quoting, BOMs, or multiple schema versions. For real CSV/TSV files, use a parser matching the data contract; `String.split` is not sufficient to replace a full CSV parser.

## 5. Java 17: Implementing All Three Strategies

The code below can be saved as `ReadModesExample.java` alongside `orders.tsv` and run with Java 17. Each strategy computes an independent total revenue; `main` prints all three results for comparison.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public class ReadModesExample {
    private static final String HEADER =
        "eventId\tcustomerId\tstatus\tamountVnd";

    record Order(
        String eventId,
        String customerId,
        String status,
        BigDecimal amountVnd
    ) {}

    static Order parse(String line) {
        String[] p = line.split("\t", -1);
        if (p.length != 4) {
            throw new IllegalArgumentException("Invalid column count: " + line);
        }

        String eventId = p[0].strip();
        String customerId = p[1].strip();
        String status = p[2].strip().toUpperCase(Locale.ROOT);
        if (eventId.isEmpty() || customerId.isEmpty()
                || (!"PAID".equals(status) && !"PENDING".equals(status))) {
            throw new IllegalArgumentException("Invalid data: " + line);
        }

        // Throws NumberFormatException if amountVnd is not a valid number.
        BigDecimal amount = new BigDecimal(p[3].strip());
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Negative amount: " + line);
        }
        return new Order(eventId, customerId, status, amount);
    }

    static void checkHeader(String header) throws IOException {
        if (!HEADER.equals(header)) {
            throw new IOException("Missing or invalid header in orders.tsv");
        }
    }

    static BigDecimal sumPaid(List<Order> orders) {
        return orders.stream()
            .filter(o -> "PAID".equals(o.status()))
            .map(Order::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    // APPROACH A: keep all raw lines and parsed objects in memory.
    static BigDecimal loadAll(Path path) throws IOException {
        List<String> rawLines =
            Files.readAllLines(path, StandardCharsets.UTF_8);
        if (rawLines.isEmpty()) {
            throw new IOException("Empty file, missing header");
        }
        checkHeader(rawLines.get(0));
        List<Order> orders = rawLines.stream()
            .skip(1)
            .filter(line -> !line.isBlank())
            .map(ReadModesExample::parse)
            .toList();
        return sumPaid(orders);
    }

    // APPROACH B: process each line immediately; do not accumulate a list.
    static BigDecimal lineByLine(Path path) throws IOException {
        try (BufferedReader reader =
                Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            checkHeader(reader.readLine());
            BigDecimal total = BigDecimal.ZERO;
            String line;
            while ((line = reader.readLine()) != null) {
                if (line.isBlank()) {
                    continue;
                }
                Order order = parse(line);
                if ("PAID".equals(order.status())) {
                    total = total.add(order.amountVnd());
                }
            }
            return total;
        }
    }

    // APPROACH C: collect up to batchSize records, then process each batch.
    static BigDecimal inBatches(Path path, int batchSize)
            throws IOException {
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be > 0");
        }
        try (BufferedReader reader =
                Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            checkHeader(reader.readLine());
            List<Order> batch = new ArrayList<>(batchSize);
            BigDecimal total = BigDecimal.ZERO;
            String line;

            while ((line = reader.readLine()) != null) {
                if (line.isBlank()) {
                    continue;
                }
                batch.add(parse(line));
                if (batch.size() == batchSize) {
                    total = total.add(sumPaid(batch));
                    batch.clear(); // Release references after successful processing.
                }
            }
            if (!batch.isEmpty()) { // Must process the final partial batch (< B).
                total = total.add(sumPaid(batch));
            }
            return total;
        }
    }

    public static void main(String[] args) throws IOException {
        Path source = Path.of("orders.tsv");
        System.out.println("Load all:   " + loadAll(source));
        System.out.println("By line:    " + lineByLine(source));
        System.out.println("By batch:   " + inBatches(source, 2));
    }
}
```

Expected output:

```text
Load all:   220000
By line:    220000
By batch:   220000
```

In the example:

- `loadAll` retains both `List<String>` containing all lines and `List<Order>` after parsing; at some point both collections may coexist in memory.
- `lineByLine` needs only the `BufferedReader`, the current record, and a `BigDecimal` accumulator. If the single total variable were replaced by a `Map` of totals per customer, memory would grow with the number of distinct customers.
- `inBatches` processes batches of two records and still handles the final batch when the record count is not divisible by two. In this example, "batch processing" simply adds to an in-memory total; it is **not yet** a committed database write.
- `try-with-resources` guarantees closing `BufferedReader` even if parsing throws an exception. `Files.readAllLines` closes its underlying read resource before returning the list.
- The example chooses **fail-fast** on malformed lines or negative amounts while skipping blank lines as an illustrative policy. Production pipelines typically write invalid records to quarantine along with source position and error reason for reconciliation.

### Java Stream API can read lazily yet still accumulate data

`Files.lines` returns a `Stream<String>` that reads lazily from the file. It can replace a `BufferedReader` loop when downstream operations fit sequential processing:

```java
import java.util.stream.Stream;

try (Stream<String> lines =
        Files.lines(Path.of("orders.tsv"), StandardCharsets.UTF_8)) {
    BigDecimal paid = lines
        .skip(1) // Skip header
        .filter(line -> !line.isBlank())
        .map(ReadModesExample::parse)
        .filter(o -> "PAID".equals(o.status()))
        .map(ReadModesExample.Order::amountVnd)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
    System.out.println(paid); // 220000
}
```

Here `reduce` holds a single sum; it does not need to store every order. However:

```java
// Lazy source reading, yet the terminal operation retains all results.
try (var lines = Files.lines(Path.of("orders.tsv"),
        StandardCharsets.UTF_8)) {
    List<ReadModesExample.Order> allOrders = lines
        .skip(1)
        .map(ReadModesExample::parse)
        .toList(); // Memory still scales with total records.
}
```

Because `Files.lines` opens an OS resource, you must **close the stream** with `try-with-resources`. `filter` and `map` normally process elements one at a time, whereas `sorted`, `distinct`, `collect(toList())`, `groupingBy`, or lookup joins may have to retain large state. Lazy reading does not mean the entire pipeline uses constant memory.

## 6. Choosing Batch Size: Balancing Memory and Sink Call Cost

Row-by-row reading works well when each record is consumed immediately; however, suppose 100,000 orders must be written to a database. Calling `INSERT` 100,000 times over the network can be slow due to per-call round-trip overhead. Grouping 500 or 1,000 records for a batch insert can drastically cut call counts, depending on the driver and database.

A very simple timing model:

\[
T \approx T_{\text{read}} + T_{\text{parse}} + \left\lceil \frac{N}{B} \right\rceil C_{\text{sink call}} + T_{\text{write data}}.
\]

Here `C_sink call` is the fixed overhead per call. Increasing `B` reduces the number of calls but increases memory usage and typically increases the write latency of the first record in a batch. This is only a reference model; drivers, indexes, transactions, networking, and database engines can significantly alter actual performance.

When selecting `batchSize`, consider both **record count and total bytes**, because 1,000 small records and 1,000 large-payload records have vastly different memory footprints. Start with a moderate batch size, measure in practice, and tune according to:

| Factor | If `B` is too small | If `B` is too large |
|---|---|---|
| Sink call count | High, expensive round-trips | Low, potentially more efficient |
| Memory | Low | Higher, risks GC pressure or heap exhaustion |
| Latency to sink | Usually low | May have to wait for a full batch |
| On write failure | Few records per batch need retrying | Many records may have to be retried |
| Transactions/locks | Many small transactions | Large transactions, may hold locks longer |

For low-volume streams, add a **time threshold**: e.g., flush when `B` records accumulate *or* when a maximum wait timeout elapses, depending on system needs. For large batches, cap total payload bytes and know the limits of the API/driver.

### Read, processing, and write boundaries need not match

Three numbers often lumped together as "batch size" have distinct meanings:

1. **Read batch:** how many records each source call returns.
2. **Processing batch:** how many records each business processing step holds.
3. **Write batch:** how many records each sink submission sends.

A JDBC driver may fetch many rows from the database per network round-trip while Java code still iterates `ResultSet.next()` one row at a time. Conversely, code can read a file line by line and accumulate 500 objects for a JDBC batch write. These boundaries should be designed and measured independently.

## 7. Reading Databases, APIs, and Message Brokers: Same Idea, Different Mechanics

| Source | Full load | Record-by-record | Batch / pagination |
|---|---|---|---|
| File | `Files.readAllLines`, `readAllBytes` | `BufferedReader.readLine`, `Files.lines` | Accumulate `B` lines or read blocks via parser |
| JDBC | `ResultSet` → full `List` | Loop `ResultSet.next()` and process immediately | `setFetchSize` hints server fetch count; or paginated queries |
| HTTP API | Download and retain full response | Stream response if API supports it | Cursor, page token, `limit/offset`, or keyset pagination |
| Message broker | Suitable only for a bounded snapshot | Process message by message | Read polled message batches and process/commit per policy |

Example JDBC traversal pattern:

```java
// Illustrative: connection has already been created and lifecycle-managed.
try (var statement = connection.prepareStatement(
        "SELECT order_id, amount_vnd FROM orders ORDER BY order_id")) {
    statement.setFetchSize(500);
    try (var rs = statement.executeQuery()) {
        while (rs.next()) {
            String orderId = rs.getString("order_id");
            BigDecimal amount = rs.getBigDecimal("amount_vnd");
            // Validate and forward data to the next stage.
        }
    }
}
```

`setFetchSize(500)` is a **hint** to the JDBC driver; it does not guarantee that the driver always fetches exactly 500 rows or uses a server-side cursor. Actual streaming capability also depends on the driver, transaction/autocommit mode, `ResultSet` type, and database configuration. Check driver documentation and measure memory when working with large sources.

With paginated APIs, process each page and release memory before moving to the next page. Persist cursors at the right time, detect duplicate pages, and account for data changing between requests. Offset pagination can duplicate or skip records if the underlying set mutates; keyset/cursor pagination over a stable ordering is usually easier to reason about.

With message brokers, a single poll may return multiple messages, yet the timing of offset commits and state recovery matters more than calling a method "batch." Reading and processing a batch **does not automatically provide exactly-once guarantees** for an external sink.

## 8. How Does Reading Affect Downstream Stages?

In `DATA_PROCESSING`, reading is only the front of the pipeline. A pipeline can include normalization, filtering, transformation, grouping, joins, and aggregation:

| Stage | Can process sequentially? | State to watch out for |
|---|---|---|
| Validate, normalize, map, filter | Usually yes | Needs only the current record if rules are independent |
| Overall count or sum | Yes | A few accumulators, near-constant memory |
| Sum by customer key | Yes | Map size grows with the number of distinct keys |
| Event deduplication | Yes, but must remember seen keys | `Set` can grow with all IDs; needs TTL/store or another strategy |
| Join with reference data | Yes if reference is small or externally looked up | Lookup/cache table size, external call latency, data version |
| Global sort | Cannot finish until all data is seen | May need external sort or full retention |
| Time-windowed grouping | Yes with proper streaming strategy | State per key + window, watermarks, late arrivals |

Example: `Files.lines(...).filter(...).collect(groupingBy(...))` reads the file lazily, yet the resulting map can still grow to the number of distinct customers in the file. Switching from full load to line-by-line reading **only solves read memory**, not every form of state introduced by transformations.

### Batch, streaming, and distributed processing

- **Scheduled batch:** Has a clear input end; typically reads files line by line or in batches to stay within RAM limits. Can recompute a partition or reporting period when the source updates.
- **Continuous streaming:** Cannot wait to "read all" of an unbounded source. Needs per-event or micro-batch processing, watermark/window rules, state, checkpoints, and late-arrival policies.
- **Distributed:** Each worker may read its own partition row by row or in batches; total memory is the sum across workers, and join/group-by operations may trigger shuffles. Batch size is a local setting; when aggregating by key, ensure identical keys are merged properly.

These concepts represent **two separate axes of choice**: execution model (batch/streaming/distributed) and per-task data loading strategy (full/row/batch).

## 9. Errors, Checkpointing, and Consistent Reprocessing

Having read `B` lines does not mean `B` lines were successfully processed and written. Suppose a job writes 500 rows to a database and fails just before saving its checkpoint. On rerun, those 500 rows may be read again. If the sink merely executes "add to revenue," results will be doubled.

A logical flow needs to capture:

```mermaid
flowchart TD
    A[Read record or batch] --> B{Parse / validate valid?}
    B -->|No| Q[(Quarantine with position and reason)]
    B -->|Yes| C[Transform and write to sink]
    C --> D{Write confirmed?}
    D -->|Yes| E[Save progress / checkpoint per contract]
    D -->|Transient error| R[Bounded retry with backoff]
    R --> C
    D -->|Unrecoverable| H[(Log error and alert)]
    E --> F[Continue reading]
```

The diagram shows decisions in logical order; exact commit/checkpoint sequencing depends on the source, sink transactions, and replay capabilities. With transactional sinks, an idempotency key or upsert on a stable key can be used. For payment events, a business transaction key is needed; a message `eventId` alone may be insufficient if two distinct messages represent the same transaction.

### What must be stored to resume?

- **Fixed source set:** filename/version/checksum, job ID, completed position; avoid resuming by line number if the file can be edited in place during runs.
- **Database:** query, snapshot/cursor or pagination key, and data version; running the same SQL at another time may return different results.
- **API:** completed cursor/page token, request scope, duplicate detection, and termination criteria.
- **Broker:** partition, offset, state checkpoint; retry and sink write policy.

**Error records** should retain enough metadata for analysis: file/partition, line number or offset, error code, schema version, and a controlled reference to the payload. In production pipelines, avoid endlessly logging raw input data containing sensitive information.

**Final batch:** when reaching EOF with fewer than `B` remaining items, this batch must still be flushed. Processing only when `batch.size() == B` drops trailing data. When writing externally, clear buffers or advance checkpoints only after the write has been confirmed under the chosen mechanism.

## 10. Load Control and Resource Management

Reading faster than downstream stages can handle creates **backpressure**. Suppose a source reads 20,000 records/second while the sink handles only 3,000 records/second; if code keeps pushing into an unbounded queue, memory grows even though the reader reads row by row.

Design measures:

1. Use **bounded queues** or a synchronous pipeline so read speed slows down when the sink is slow.
2. Cap both **record count and byte size** in batches; monitor unusually long lines.
3. Tune thread and partition counts based on CPU, I/O, database capacity, and key skew.
4. Release buffers and close resources promptly with `try-with-resources`; do not leave thousands of files or cursors open simultaneously.
5. Measure read, parse, process, and sink write durations; track heap, GC, queue depth, consumer lag, and retry errors.

Avoid adding `parallelStream()` just to "read faster": each file or source has ordering constraints, I/O limits, and processing function thread-safety requirements. With stateful data and non-thread-safe sinks, ill-designed parallelization can corrupt data.

## 11. Choosing in Practical Scenarios

| Scenario | Initial reading strategy to consider | Rationale |
|---|---|---|
| Config list of a few hundred lines, reused often | Full load | Small size and random access required |
| Tens-of-GB log file, counting errors only | Row-by-row | Tiny counter; no need to retain all events |
| File of millions of orders written to DB | Row-by-row + write batching | Controls RAM and cuts network round-trips |
| Paginated API with thousands of pages | Page/batch-by-batch | Caps memory, manages cursors and rate limits |
| Summing across millions of keys | Row/batch + state store | Key state memory is large even with sequential reader |
| Unbounded Kafka stream | Event/micro-batch | Requires checkpoints, time windows, and load control |
| Small reference dataset for joins | Full load reference; read main source row/batch | Cuts lookups; must track reference freshness |

**A decision process** can start with five questions: (1) is the source bounded, (2) what is the max size relative to heap, (3) is random re-access or global sorting needed, (4) does the sink write row-by-row or benefit from batching, and (5) on failure, where can safe re-reading resume?

If the source is small and bounded, full loading can keep code simple. When size is unknown or growing, row-by-row or batch reading gives better memory control. Nevertheless, total footprint still depends on the state held by grouping, joining, and aggregation operations.

## 12. Verification and Performance Measurement

Verify every strategy for both **correctness** and **operational behavior**:

| Test case | What to verify |
|---|---|
| Header-only file | Total is 0; no phantom records produced |
| 4-line file, `B = 2` | Both batches processed; total is 220000 |
| 5-line file, `B = 2` | Third batch with 1 row is still processed |
| Missing column, invalid number | Error reported clearly or routed to quarantine per contract |
| `PENDING` record | Excluded from revenue yet classified as filtered |
| Mid-batch sink write failure | Checkpoint not wrongly advanced; retry does not double results |
| Very long lines or many distinct keys | Does not exceed expected memory limits |
| 10× data scale-up | Measure heap, duration, GC, and throughput |

When benchmarking, use the **same dataset, same processing logic, and same sink** across strategies. Record at least time-to-first-record/result, total runtime, records/second, peak heap, GC pauses, sink call count, and errors. Test both small sources and sources larger than the read memory budget.

Never choose a design solely by "fastest on a sample file." A strategy that flies on 1,000 rows may run out of RAM when scaled to tens of millions of rows.

## 13. Practice Exercises

**Exercise 1 — Strategy selection.** A 12 GB order file is processed nightly on a machine with a 512 MB heap. Each record must be parsed, status-filtered, and summed by `customerId`. Propose a reading strategy, where to hold per-customer state, and which metrics to monitor. Why does simply replacing `readAllLines` with `Files.lines` not necessarily solve the entire memory problem?

**Exercise 2 — Safe batch design.** An API accepts at most 2,000 records per request. Input has roughly 2 million records; requests may time out after the server already accepted the data. Design the batch size, idempotency key, retry cap, backoff, checkpoint, and final-batch handling. Explain how request timeouts affect duplicate prevention.

**Exercise 3 — Continuous reading.** Payment events arrive continuously from a broker; revenue must be summed in daily windows. Distinguish poll/micro-batch size limits from time window length, then outline how to manage late arrivals, state, watermarks, and backpressure.

**Exercise 4 — Java experiment.** Starting from `ReadModesExample`, generate a larger multi-line dataset and run with `batchSize` values of 1, 2, 100, and 1,000; verify all totals match. Then insert a malformed line to observe fail-fast behavior, and sketch how to route failed records to a **bounded quarantine list or external sink** instead of holding them unboundedly in RAM.

### Key Takeaway

Full loading offers convenience when **sources are small and bounded**. Row-by-row reading handles **large data with minimal read memory**. Batch reading **balances memory and sink interaction efficiency**. Whichever strategy you pick, the pipeline must still explicitly design transformation state, progress markers, output write guarantees, and recovery mechanisms.
