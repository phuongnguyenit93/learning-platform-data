# Measuring Mapping, Type Conversion, and Object Allocation Costs

When a Java application reads data from a relational database over **JDBC**, total response time is more than just the DBMS executing SQL. After the driver receives bytes, the application must still convert SQL values into Java types, instantiate business objects (DTOs/domain objects), possibly reformat fields, and then store them in collections or serialize them to JSON. For a query returning a few dozen rows, this cost is usually small; for hundreds of thousands of rows, allocating numerous `String`, `BigDecimal`, temporal, and DTO instances can drive up CPU, memory, and garbage collector (GC) activity.

In the **Performance** chapter of the **JDBC** module, this lesson shows how to **measure** three often-conflated costs: **row mapping** from `ResultSet`, SQL–Java **type conversion**, and **object allocation**. You will use `DataSource`, `PreparedStatement`, `ResultSet`, typed getters, `System.nanoTime()`, and heap/GC observation tools to compare reading approaches fairly before optimizing.

> **Core principle:** Never conclude "Java mapping is slow" merely because a request reading many rows takes a long time. Separate DBMS, network, JDBC fetch, value decoding, object allocation, and post-query processing costs. Any optimization must preserve **data semantics** and rest on repeatable measurements.

## 1. Which Cost Layers Does One Row Pass Through?

Suppose an application builds a report from a payments table:

```sql
CREATE TABLE payment_events (
    id BIGINT PRIMARY KEY,
    amount DECIMAL(18, 2) NOT NULL,
    occurred_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL
);
```

A basic query:

```sql
SELECT id, amount, occurred_at, status
FROM payment_events
ORDER BY id;
```

The processing pipeline looks like:

```mermaid
flowchart LR
    A[DBMS executes SQL] --> B[Transfer data over network]
    B --> C[JDBC driver and fetch buffer]
    C --> D[ResultSet.next and getXxx]
    D --> E[Type conversion or normalization]
    E --> F[Instantiate DTO/domain object]
    F --> G[List, JSON, business logic]
```

| Cost Layer | Example | Where to Measure or Inspect |
| --- | --- | --- |
| **SQL execution** | Table scan, index usage, sorting, lock waits. | Query plan, DBMS execution/wait times. |
| **Network and fetch** | Streaming 100,000 rows over a socket; `rs.next()` fetching the next batch. | Tracing, bytes transferred, fetch size, timing the scan loop. |
| **SQL type decoding** | Driver converting `DECIMAL` to `BigDecimal`, `VARCHAR` to `String`. | CPU and allocation profiling inside driver; comparing getters on identical data. |
| **Additional type conversion** | `Timestamp` to `LocalDateTime`, `BigDecimal` to formatted currency string. | Measuring conversion variants producing identical business output. |
| **Object mapping** | Creating a new `PaymentEvent` from four columns per row. | Comparing scan loops with vs. without retaining DTOs; allocation profiling. |
| **Retention and serialization** | Adding DTOs to an `ArrayList` or producing API JSON. | Retained heap, GC activity, serializer profiling. |

**Never add non-independent timings directly.** For instance, the `rs.next()` loop duration already includes waiting for additional network fetches as well as getters and mapping. Even when `executeQuery()` returns quickly, most work may still occur **on the first `next()` or subsequent batch fetches**. "`executeQuery()` time" is **not** "total SQL and row-reading time".

## 2. Form a Hypothesis Before Benchmarking

Instead of starting with "switching `getObject()` to `getString()` will be faster," ask specific measurable questions:

1. **How many rows and bytes does the query return?** Total rows, column count, wide text columns, `BLOB`s, and `CLOB`s can dominate transfer time far more than the mapper.
2. **Does the driver allocate extra intermediate objects?** For example, does reading a timestamp allocate a `Timestamp` before converting to `LocalDateTime`, or does the driver map directly?
3. **Does mapping just construct DTOs or also normalize values?** Running date parsers, regexes, JSON parsing, or currency formatting inside a mapper usually dwarfs a simple constructor.
4. **Does the app stream row by row or retain a full list?** Creating short-lived DTOs for immediate consumption behaves very differently from retaining 500,000 DTOs on the heap.
5. **Are you optimizing throughput or latency?** A batch job prioritizing rows/s chooses differently from an API needing low p99 latency and bounded memory.

Establish **correctness criteria** first: outputs from two reading variants must match in row count, numeric precision, `NULL` representation, date-time values, currency units, and row ordering where order matters. Never trade `DECIMAL` for `double` just for a faster benchmark if exact monetary arithmetic is required.

## 3. Getters and Java Types Directly Affect Cost

JDBC offers multiple ways to read the same column, and they are **not semantically identical**:

| SQL Column Type | Common API | Java Type / Cost to Watch |
| --- | --- | --- |
| `BIGINT NOT NULL` | `rs.getLong(index)` | Returns primitive `long`; avoids allocating a boxed `Long` just to hold the value. |
| Nullable `BIGINT` | `getLong` + `wasNull`, or `getObject(index, Long.class)` | Primitive getter returns `0` for SQL `NULL`; requires `wasNull()` to distinguish. Object getter may allocate boxed wrappers. |
| `DECIMAL(18,2)` | `rs.getBigDecimal(index)` | Preserves decimal precision; `BigDecimal` is an object and may allocate `BigInteger` backing state. |
| `VARCHAR` | `rs.getString(index)` | Driver decodes characters and usually allocates a `String`. |
| `TIMESTAMP` without timezone | `rs.getObject(index, LocalDateTime.class)` | JDBC 4.2 Java Time API when supported by the driver; may save a conversion step in app code. |
| Traditional `TIMESTAMP` mapping | `rs.getTimestamp(index)` then `toLocalDateTime()` | May allocate an intermediate `Timestamp`; watch timezone and driver differences. |
| Large `BLOB` | `getBinaryStream` or suitable LOB API | Streaming avoids allocating one giant `byte[]` via `getBytes`, though keeps `ResultSet`/`Connection` open while reading. |

Example on a `BIGINT` column:

```java
long value = rs.getLong("external_id");
boolean isNull = rs.wasNull(); // Must be called immediately after the getter checked.

Long boxed = rs.getObject("external_id", Long.class);
// boxed can be null; cost and mapping support depend on the driver.
```

Here `rs` is a `ResultSet` positioned on a row. **Never** judge speed from a single row. When a column is `NOT NULL`, `getLong` is typically simpler when the app wants a primitive `long`. When `NULL` must be represented, use a wrapper or proper `wasNull()` checks; never encode `NULL` as `0` when `0` is a valid business value.

### Avoid Roundabout Conversions

Anti-pattern when a numeric value is needed:

```java
// May allocate a String and re-parse it even though the DB holds a number.
long id = Long.parseLong(rs.getString("id"));
```

Read directly:

```java
long id = rs.getLong("id");
```

Still, **never overlook semantics**: `getString` may intentionally reflect display formatting, while `getLong` yields a pure numeric value. On a `DECIMAL` column with fractional digits, `getLong` drops precision; pick `BigDecimal` or a type matching the business contract. Likewise, verify `getObject(index, LocalDateTime.class)` on your actual driver; if unsupported, use compatible temporal mapping and clarify timezone semantics.

## 4. Three-Stage Measurement Example: Acquire, Initial Execute, Consume

The Java code below builds a repeatable measurement on `payment_events` with two modes:

- **`READ_TYPED`:** reads all four columns using typed getters, folds a lightweight checksum, and discards values after each row; **no application DTOs allocated**.
- **`MAP_AND_RETAIN`:** reads the exact same four columns, instantiates a `PaymentEvent` per row, and **retains it in an `ArrayList`**. The list is returned out of the method so JIT cannot easily optimize away the allocations.

Both modes run identical SQL, identical getters, and identical checksums, yet they **do not differ solely by one constructor**: the second mode also grows an `ArrayList` and retains heap objects. This is a practical measurement of **incremental cost to materialize results**, not a sterile microbenchmark of a single constructor.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class JdbcMappingProbe {
    private static final String SQL =
            "SELECT id, amount, occurred_at, status "
            + "FROM payment_events ORDER BY id";

    private final DataSource dataSource;

    public JdbcMappingProbe(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public enum Mode {
        READ_TYPED,
        MAP_AND_RETAIN
    }

    public Sample measure(Mode mode, int maxRows) throws SQLException {
        Objects.requireNonNull(mode);
        if (maxRows < 1 || maxRows > 20_000) {
            // Cap so this sample does not retain excessive DTOs.
            throw new IllegalArgumentException("maxRows must be between 1 and 20000");
        }

        long beforeAcquire = System.nanoTime();
        try (Connection connection = dataSource.getConnection()) {
            long afterAcquire = System.nanoTime();

            try (PreparedStatement ps = connection.prepareStatement(
                    SQL,
                    ResultSet.TYPE_FORWARD_ONLY,
                    ResultSet.CONCUR_READ_ONLY)) {
                ps.setMaxRows(maxRows);
                ps.setFetchSize(Math.min(500, maxRows));
                ps.setQueryTimeout(30);

                long beforeExecute = System.nanoTime();
                try (ResultSet rs = ps.executeQuery()) {
                    long afterExecute = System.nanoTime();

                    List<PaymentEvent> retained =
                            mode == Mode.MAP_AND_RETAIN
                                    ? new ArrayList<>() : null;
                    long count = 0;
                    long checksum = 0;

                    while (rs.next()) {
                        long id = rs.getLong(1);
                        BigDecimal amount = rs.getBigDecimal(2);
                        LocalDateTime time =
                                rs.getObject(3, LocalDateTime.class);
                        String status = rs.getString(4);

                        // Consume values consistently in both modes.
                        checksum = checksum * 31 + id
                                + amount.signum()
                                + time.getDayOfMonth()
                                + status.length();
                        count++;

                        if (retained != null) {
                            retained.add(new PaymentEvent(
                                    id, amount, time, status));
                        }
                    }

                    long afterScan = System.nanoTime();
                    return new Sample(
                            count,
                            checksum,
                            afterAcquire - beforeAcquire,
                            afterExecute - beforeExecute,
                            afterScan - afterExecute,
                            retained);
                }
            }
        }
    }

    public static final class PaymentEvent {
        public final long id;
        public final BigDecimal amount;
        public final LocalDateTime occurredAt;
        public final String status;

        public PaymentEvent(long id, BigDecimal amount,
                            LocalDateTime occurredAt, String status) {
            this.id = id;
            this.amount = amount;
            this.occurredAt = occurredAt;
            this.status = status;
        }
    }

    public static final class Sample {
        public final long rowCount;
        public final long checksum;
        public final long acquireNanos;
        public final long executeNanos;
        public final long consumeNanos;
        public final List<PaymentEvent> retainedRows;

        Sample(long rowCount, long checksum, long acquireNanos,
               long executeNanos, long consumeNanos,
               List<PaymentEvent> retainedRows) {
            this.rowCount = rowCount;
            this.checksum = checksum;
            this.acquireNanos = acquireNanos;
            this.executeNanos = executeNanos;
            this.consumeNanos = consumeNanos;
            this.retainedRows = retainedRows;
        }

        public double consumeMillis() {
            return consumeNanos / 1_000_000.0;
        }
    }
}
```

Driver loop in an application with a configured `dataSource`:

```java
JdbcMappingProbe probe = new JdbcMappingProbe(dataSource);

// Warm-up: discard JVM/driver/cache startup timings.
for (int i = 0; i < 3; i++) {
    probe.measure(JdbcMappingProbe.Mode.READ_TYPED, 10_000);
    probe.measure(JdbcMappingProbe.Mode.MAP_AND_RETAIN, 10_000);
}

// Measure multiple rounds; never print per row inside the scan loop.
for (int i = 0; i < 5; i++) {
    JdbcMappingProbe.Sample baseline =
            probe.measure(JdbcMappingProbe.Mode.READ_TYPED, 10_000);
    JdbcMappingProbe.Sample mapped =
            probe.measure(JdbcMappingProbe.Mode.MAP_AND_RETAIN, 10_000);

    if (baseline.rowCount != mapped.rowCount
            || baseline.checksum != mapped.checksum) {
        throw new IllegalStateException("Input or values changed between runs");
    }

    System.out.printf(
            "Run=%d, rows=%d, readTyped=%.2f ms, mapped=%.2f ms, "
            + "retained=%d%n",
            i, baseline.rowCount,
            baseline.consumeMillis(), mapped.consumeMillis(),
            mapped.retainedRows.size());
}
```

**Limits that must be read alongside this example:**

1. `acquireNanos` measures `DataSource.getConnection()`, including pool waiting or connection validation/creation. `executeNanos` measures only `executeQuery()` until `ResultSet` returns; `consumeNanos` spans the `next()` and getter loop, **including network fetches**, decoding, and mapping. Resource cleanup after creating `Sample` is outside those three numbers.
2. `setFetchSize(500)` is a **hint**; the driver may fetch differently. `setMaxRows(10_000)` caps returned rows at the JDBC layer without guaranteeing the DBMS scans only 10,000 rows. In rigorous benchmarks, use DBMS-appropriate SQL limits/ranges with matching execution plans.
3. `getObject(3, LocalDateTime.class)` requires driver support for Java Time mapping. Column `occurred_at` illustrates `TIMESTAMP` **without timezone**; keep time conventions consistent across the app. If unsupported by your driver, replace both modes equally with `getTimestamp(3).toLocalDateTime()` and re-measure.
4. `MAP_AND_RETAIN` stores the list in `Sample` so objects genuinely escape the loop; hence the 20,000-row cap. Never use this approach to retain millions of heap objects in production.
5. `checksum` keeps both reads comparable and detects basic drift, **not a strong data-integrity guarantee**. Keep the table steady across both reads; concurrent writes can skew row counts and checksums.
6. For fairer comparisons, **alternate execution order** (A–B then B–A), warm up both modes, run many iterations, and inspect timing distributions. A single run cannot establish exact cost.

### Derived Metrics to Compute

For `N` rows and consumption time `T` seconds:

\[
\text{rows/s} = \frac{N}{T}
\qquad
\text{ns/row} = \frac{\text{consumeNanos}}{N}
\]

Compute these ratios only when `N > 0`. The difference `MAP_AND_RETAIN - READ_TYPED` is an **estimate of the added cost** of instantiating/retaining DTOs plus list overhead, heap/GC pressure, and measurement noise. Never attribute that entire delta solely to `new PaymentEvent(...)`.

## 5. Measuring Type Conversion in Isolation Must Preserve Semantics

Measuring type conversion requires a different experiment from measuring DTO retention. For a `TIMESTAMP` without timezone:

```java
// Option A: let the driver map directly to Java Time.
LocalDateTime a = rs.getObject(3, LocalDateTime.class);

// Option B: read the legacy JDBC type then convert in Java.
java.sql.Timestamp raw = rs.getTimestamp(3);
LocalDateTime b = (raw == null) ? null : raw.toLocalDateTime();
```

These are **mutually exclusive alternatives**; do not run both back-to-back per row and treat the sum as one variant's cost. Benchmark on the same data, driver, JVM, and load; verify `a` and `b` match across test inputs, especially boundary values, fractional-second precision, daylight-saving transitions, and driver timezone rules.

To examine numeric re-parsing overhead, compare:

```java
// A: read numeric value matching the SQL type.
long direct = rs.getLong(1);

// B: decode to String then parse again in Java.
long parsed = Long.parseLong(rs.getString(1));
```

This example applies only to `BIGINT NOT NULL`, not `DECIMAL`, values exceeding `long`, or nullable columns. In a benchmark, compute the same checksum or verify identical outputs from both variants. If variant B is slower, do not generalize that drivers always decode `String` poorly: driver decode paths and data distributions vary widely.

### Comparisons That Easily Mislead on Semantics

| Comparison | Why It Leads to False Conclusions |
| --- | --- |
| `BigDecimal` vs. `double` | `double` loses precision; faster yet violates monetary contracts. |
| `String` vs. `long` for an ID column | May differ in `NULL` handling, range bounds, and parse errors. |
| `LocalDateTime` vs. `Instant` | A timezone-less `TIMESTAMP` does not identify a global instant; assigning a timezone is a business decision. |
| `getObject(i)` + cast vs. `getObject(i, Class)` | Driver may choose different mappings; check returned class and precision. |
| Reading 2 columns vs. 20 columns | Changes transferred and decoded payload size, not just mapper work. |
| Creating DTOs vs. omitting getters entirely | Mixes decoding and mapping costs; fails to isolate object creation. |

**Better measurement design:** build a fixed test table covering important types and values, place each variant inside an identical loop skeleton, change only **one mapping choice** per trial, verify output equivalence, and capture CPU/allocations alongside elapsed time.

## 6. Measure Allocations and GC, Not Just Elapsed Time

A loop processing 30,000 rows/second can still cause trouble if every row allocates lots of short-lived garbage. Under higher concurrency, GC pauses can degrade p95/p99 latency even when single-threaded benchmark averages look small.

Metrics to separate:

| Metric | Meaning | Where to Inspect |
| --- | --- | --- |
| **Allocated bytes/s** | Total bytes allocated over time. | Java Flight Recorder (JFR), allocation profilers. |
| **Allocated bytes/row** | Allocated bytes divided by rows processed within the same scope. | Derived from allocation profiling or controlled counters. |
| **Allocation hotspots** | Classes/methods creating the most objects. | JFR, allocation profiler; may point to JDBC driver, mapper, or serializer. |
| **Live/retained heap** | Memory still referenced after processing. | Heap histogram/dump, memory profiler. |
| **GC count/pause time** | Frequency and duration of GC events affecting latency. | JFR, GC logs, JVM metrics. |
| **Throughput/latency** | Processing rate and completion time. | App timers, benchmarks, load tests. |

**Allocated bytes are not retained heap.** A `BigDecimal` may be allocated and collected immediately on the next row—high allocation rate, yet live heap barely grows. Conversely, an `ArrayList` holding hundreds of thousands of DTOs creates **large retained heap** even though per-row allocation count is unchanged.

### Using Java Flight Recorder

On a JDK with JFR, run a test recording to inspect CPU, GC, and allocations:

```bash
java -XX:StartFlightRecording=filename=jdbc-mapping.jfr,settings=profile,dumponexit=true -jar app.jar
```

`jdbc-mapping.jfr` is written according to the runtime configuration. Open it in JDK Mission Control or a compatible JFR viewer to inspect allocations and stack traces. **The `profile` preset and JFR features depend on the JDK**, and allocation events may use **sampling**, so counts are not necessarily exact per-object tallies. For small changes, hold JDK/profiler config fixed, run long enough, and compare across multiple trials.

Example **hypothetical** profiling breakdown:

| Allocation Source | Symptom | Investigation Direction |
| --- | --- | --- |
| `java.lang.String` from driver | Every row decodes one or more text columns. | Are unused columns fetched, or are strings parsed/formatted repeatedly? |
| `java.math.BigDecimal` | Every row reads a `DECIMAL` column. | Is exact precision needed; is `toString`/re-parse happening? |
| `PaymentEvent` and `ArrayList` | Mapper allocates DTOs and holds them in memory. | Can it process per page or stream instead of retaining everything? |
| Large `byte[]` or char buffers | Reading BLOB/CLOB, encoding strings, or buffering entire serializer output. | Stream, bound payload sizes, and inspect driver fetch buffering. |

To measure bytes allocated **by a specific Java thread**, some JVMs expose `com.sun.management.ThreadMXBean.getThreadAllocatedBytes(threadId)`. This is **not a JDBC API**, may be unsupported or disabled in some runtimes, and **misses allocations on other threads** inside drivers or the app. Check `isThreadAllocatedMemorySupported()`, enabled status, and measure within the same thread; JFR is usually better for process-wide allocation analysis.

Optional helper to read the **current thread's** counter, returning `-1` if unsupported or disabled:

```java
import java.lang.management.ManagementFactory;
import com.sun.management.ThreadMXBean;

public final class ThreadAllocationMeter {
    public static long readCurrentThreadBytes() {
        java.lang.management.ThreadMXBean platform =
                ManagementFactory.getThreadMXBean();
        if (!(platform instanceof ThreadMXBean)) {
            return -1L;
        }
        ThreadMXBean meter = (ThreadMXBean) platform;
        if (!meter.isThreadAllocatedMemorySupported()
                || !meter.isThreadAllocatedMemoryEnabled()) {
            return -1L;
        }
        return meter.getThreadAllocatedBytes(Thread.currentThread().getId());
    }
}
```

You can read the counter **before and after one `probe.measure(...)` call** and divide the delta by `sample.rowCount` when positive. This measures allocations on the calling thread only (including driver work, the scan loop, and constructing `Sample`), **does not isolate DTOs alone**, and omits allocations on background threads. If the runtime lacks support or permissions, fall back to JFR/profilers and state the limitation rather than recording a fake `0`.

**Never subtract `Runtime.totalMemory() - Runtime.freeMemory()` before and after to infer bytes allocated.** GC cycles, heap resizing, and live objects make that delta diverge wildly from true allocation volume.

## 7. Controlling Noise in JDBC Benchmarks

Unlike pure Java microbenchmarks, JDBC benchmarks cross multiple subsystems: JVM, driver, pool, network, DBMS, caches, and storage. Results turn noisy whenever runs do not share identical conditions.

### Fair Measurement Checklist

1. **Fixed, sufficiently large dataset:** identical row counts, string lengths, `NULL` ratios, data types, and query plan. Tiny datasets get drowned in startup overhead.
2. **Warm up JVM/driver/pool:** run enough iterations before recording; never mix first-connection setup, JIT compilation, and cold caches into steady-state conclusions.
3. **Isolate acquire time:** use an initialized pool and measure `Connection` borrow separately from row processing. Never create/close pools inside the measurement loop.
4. **Consume the intended full scope:** `executeQuery()` returning `ResultSet` does not mean all rows arrived. Iterate `next()` consistently with your test contract.
5. **Keep getters identical when isolating mapping:** to measure DTO overhead alone, both variants must call identical `getLong`, `getBigDecimal`, temporal, and `getString` getters.
6. **Verify outputs:** identical row counts and values/precision; prevent the compiler from dead-code eliminating unused results.
7. **Alternate run order:** run A–B and B–A across multiple rounds to prevent mistaking cache or GC drift for mapper impact.
8. **Never log inside the loop:** per-row `System.out.println` can completely dominate mapping cost.
9. **Control concurrency:** start single-threaded to isolate cost layers, then scale concurrency to observe pool, GC, and contention.
10. **Report distributions:** report median/p95 and variance, not just a single best run; record JDK/driver/DBMS versions, JVM flags, fetch size, dataset, and host specs.

`System.nanoTime()` is suited for measuring **elapsed intervals** inside one process, not wall-clock timestamps across machines. Placing timers at **phase boundaries** (around the whole scan loop) introduces far less noise than calling `nanoTime()` on every single row.

### Where Does JMH Fit?

**JMH** (Java Microbenchmark Harness) is useful for benchmarking **pure Java mapper functions** on in-memory data without DBMS/network noise. JMH requires its own build dependencies and harness, **outside JDBC**. Even for in-memory mapper benchmarks, ensure inputs and outputs are consumed (`Blackhole` or return values), pick realistic data sizes, warm up properly, and guard against JVM optimizations.

Never take a JMH result for a tiny constructor and extrapolate endpoint DB response times. It skips driver decoding, query execution, fetching, serialization, and production GC pressure; production decisions need both **isolated benchmarks** and **end-to-end measurement**.

## 8. Example Result Interpretation: When Is Mapping the Bottleneck?

Suppose a test reads 10,000 rows from the same table; the numbers below **illustrate reasoning only**, not real benchmark figures:

| Variant | Median Consume Time | Notes |
| --- | ---: | --- |
| `READ_TYPED` (getters + checksum) | 115 ms | Covers network fetch, column decoding, and loop. |
| `MAP_AND_RETAIN` (same getters + DTO + List) | 142 ms | Covers the baseline plus retaining objects. |
| `MAP_AND_RETAIN` with extra string normalization/formatting | 218 ms | Adds business conversion/formatting cost. |

Here, the `142 - 115 = 27 ms` gap **may relate** to instantiating/retaining DTOs, `ArrayList` growth, GC, and noise; you cannot claim all 27 ms came strictly from allocation. The `218 - 142 = 76 ms` jump points to conversion/formatting as a stronger suspect than the constructor itself. To confirm, profile CPU/allocation hotspots, benchmark the formatting helper separately, alternate run order, and compare across multiple runs.

Conversely, if `READ_TYPED` already takes seconds due to query execution, DB waits, or network transfer, shaving nanoseconds off a getter **will barely move total time**. Inspect execution plans, row/column counts, and data transfer first.

### The "Measure the Right Layer" Rule

| Observed Result | Priority Lead |
| --- | --- |
| DBMS reports very slow query while Java decodes few rows. | SQL/indexes/plan/locks, not the mapper. |
| `executeQuery` fast, `next` loop slow, many bytes transferred. | Fetch size, network, row/column count, driver buffering. |
| Getters dominate CPU, heavy `BigDecimal`/`String` allocation. | SQL type choices, direct mapping, eliminating repeated parse/format. |
| Big gap between `READ_TYPED` and `MAP_AND_RETAIN`, retained heap climbs. | DTO/List/object graph, pagination or streaming strategies. |
| Adding JSON serialization spikes latency/GC. | Serializer, output format, payload buffering; do not blame JDBC for all of it. |
| p99 degrades under concurrency despite fast single runs. | GC, contention, connection pool, query concurrency, and memory pressure. |

## 9. Evidence-Based Optimizations

### 9.1. Select Only Needed Columns

```sql
-- Easily transfers unused wide text, BLOBs, or unneeded metadata:
SELECT *
FROM payment_events;

-- Fetch only the four columns the screen needs:
SELECT id, amount, occurred_at, status
FROM payment_events;
```

Trimming excess columns can cut **DBMS I/O**, **network bytes**, **JDBC decoding**, and **Java allocations**. On wide tables, this typically yields far bigger wins than micro-optimizing a DTO constructor. Re-check query plans too, as column selection can affect index-only scans.

### 9.2. Use Type-Matched Getters and Skip String Round-Trips

Prefer `getLong` for `BIGINT NOT NULL`, `getBigDecimal` for exact decimals, and Java Time getters when supported by driver and semantics. Avoid `getString` → `parseLong` or `getBigDecimal` → `toString` → `new BigDecimal` detours unless an explicit transformation requires them.

Never drop `wasNull()` when calling primitive getters on nullable columns. An "allocation reduction" that silently turns `NULL` into `0` is a **data corruption bug**, not a valid optimization.

### 9.3. Avoid Unnecessary Intermediate Objects

For example, a mapper creating `Map<String, Object>` per row before copying into a DTO allocates extra maps, entries, boxing, and lookups. When the schema is known, map directly:

```java
PaymentEvent event = new PaymentEvent(
        rs.getLong("id"),
        rs.getBigDecimal("amount"),
        rs.getObject("occurred_at", LocalDateTime.class),
        rs.getString("status"));
```

Here `PaymentEvent` is the DTO from the earlier example; the snippet assumes an open `ResultSet`. Direct mapping can bypass an intermediate layer, yet **is not automatically faster** than an optimized mapper library. Measure on real workloads before rewriting frameworks or dropping needed features.

### 9.4. Bound Simultaneously Retained Objects

When exporting CSV/JSON or processing row by row without needing everything in memory, consider paging or streaming with accurate `NULL`/LOB handling. `setFetchSize(500)` **does not limit total retained rows** if your code still appends every DTO to a `List`. Paging and returning `Connection` between pages fits well when downstream non-DB work is slow.

Conversely, streaming a massive `ResultSet` directly can **pin a connection and transaction for a long time**, risking pool starvation or snapshot retention. Balance throughput, heap, and `Connection` hold time; do not trade a heap issue for connection exhaustion.

### 9.5. Avoid Ad-Hoc Object Pooling

Hand-rolling pools for small DTOs or mutating one shared object across rows invites aliasing bugs, thread contention, and accidental data corruption. Modern JVMs have JIT optimizations, escape analysis, and GCs tuned for short-lived objects. Only consider reusing buffers/objects when a **profiler proves** clear benefit and ownership rules are airtight—mostly for large buffers rather than simple DTOs.

## 10. Common Performance-Measurement Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Measuring only `executeQuery()` and declaring the driver fast. | Excludes `ResultSet` consumption and lazy fetches. | Time until `rs.next()` finishes or the page boundary is read. |
| Measuring variant A on a small table and B after data grew. | Different queries/caches invalidate comparison. | Fix dataset, schema, indexes, and read scope. |
| Comparing `getLong` vs. `getString` without checking `NULL`/overflow. | Faster yet produces corrupted results. | Verify type contract and output equivalence. |
| Calling `System.nanoTime()`, logging, or formatting on every row. | Instrumentation overhead overwhelms the target cost. | Time whole phases; use a profiler for per-method detail. |
| Skipping JVM and connection pool warm-up. | Mistakes JIT/driver/pool init for mapping cost. | Warm up before recording measurements. |
| Reading a few rows and extrapolating to 1 million rows. | Misses GC, heap growth, and multi-batch fetches. | Test across scales up to target load. |
| Using `Runtime.freeMemory` to measure "bytes allocated". | GC and heap resizing distort the delta. | Use JFR, allocation profilers, or supported allocation counters. |
| Looking only at mean throughput while ignoring p99/GC. | Can worsen API tail latency under load. | Measure tail latencies, allocation rates, and GC. |
| Building a million-element DTO `List` when streaming suffices. | High retained heap, OOM risk. | Stream or paginate with tight limits and close connections promptly. |
| Optimizing by dropping decimal precision or validation. | Faster yet produces wrong business data. | Optimizations are valid only when outputs and invariants stay intact. |

## 11. Practice Exercise: Finding the Bottleneck in a JDBC Mapper Layer

An API uses `DataSource`, `PreparedStatement`, and `ResultSet` to return payment history. The table has `100,000` rows with `DECIMAL`, `TIMESTAMP`, and a long text column. Currently the service:

1. Runs `SELECT *` even though the UI displays only `id`, `amount`, `occurred_at`, and `status`.
2. Calls `getString("amount")` then `new BigDecimal(...)` on each row.
3. Builds a `Map<String, Object>` and then constructs a `PaymentEvent` DTO.
4. Appends all DTOs into one `ArrayList` before starting JSON serialization.
5. Calls `System.out.println` inside the `rs.next()` loop to log every row.

Answer:

1. Which actions increase bytes transferred from the DB, which increase type-conversion CPU, and which increase retained heap objects?
2. If `executeQuery()` takes `10 ms` while reading the full `ResultSet` takes `2 s`, can you immediately blame the mapper for all `2 s`? What else must be measured?
3. How do you design `READ_TYPED` and `MAP_AND_RETAIN` so you do not compare "skipping all getters" against "getters + DTO"?
4. Why can you not replace `BigDecimal` with `double` purely for speed? Why must `getLong` on nullable columns be paired with `wasNull()`?
5. How would you use JFR to distinguish short-lived objects from a long-lived retained DTO list?
6. When switching to streaming to reduce heap, what risks arise for `Connection` and transactions?

**Guided Answers:**

1. `SELECT *` inflates network bytes and decoding; string-to-`BigDecimal` conversion raises type-conversion CPU; intermediate `Map` adds allocations; retaining the `ArrayList` inflates retained heap; per-row logging adds heavy I/O and formatting overhead.
2. No. `rs.next()` can include waiting for fetches, column decoding, GC, mapping, and other work. Measure with identical queries and getters, separate reading vs. materializing, and combine profiler data with network/DBMS metrics.
3. Have both variants read all columns using the exact same getters and verification checksum; only the mapping variant instantiates/retains DTOs and the list. Alternate run order, warm up, and check identical row counts/outputs.
4. `double` fails exact decimal guarantees needed for currency; `getLong` returns `0` on SQL `NULL`, so `wasNull()` is required when `NULL` carries distinct meaning.
5. Check allocation hotspots/bytes allocated against live heap, surviving `PaymentEvent`/`BigDecimal` counts, and GC behavior; do not treat post-GC heap as total allocations.
6. Streaming a huge `ResultSet` can hold a `Connection` and snapshot open too long; paginating and returning the connection early eases pool pressure when continuous snapshot reads are unnecessary.

**Key takeaway:** Read performance in **JDBC** is the sum of **SQL + network/fetch + type decoding + mapping + allocation + GC + output processing**. Measure full `ResultSet` consumption, choose getters preserving semantics, run controlled comparisons on identical data/columns, pair timers with allocation profiling, and inspect retained heap. Optimize only after identifying which layer dominates; cutting objects at the expense of accuracy or longer connection holds is not a successful optimization.
