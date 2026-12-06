# Isolating CPU, Memory, I/O, and Network Bottlenecks

## Learning objectives

After this lesson, learners will be able to:

1. Distinguish **performance symptoms** from the **resource or stage actually limiting pipeline throughput**.
2. Establish repeatable measurements for throughput, latency, queues, CPU, memory, GC, I/O, and network.
3. Isolate slow stages across normalization, filtering, transformation, joining, grouping, aggregation, and data publication.
4. Interpret evidence from Java Flight Recorder (JFR), thread dumps, JVM metrics, and OS metrics without confusing "wait time" with "compute time."
5. Design experiments changing **one variable at a time**, prove the bottleneck shifted, and verify result correctness after optimization.
6. Apply this diagnostic approach to Java Collections and the Stream API, then extend it to batch, streaming, and distributed processing.

## 1. The real-world problem: a slow pipeline is not necessarily CPU-bound

In the **DATA_PROCESSING** module, a pipeline may read data, normalize types, filter and deduplicate, join with reference data, group/aggregate using Java Collections or the Stream API, and write results. When latency rises, it is tempting to immediately conclude "Java is slow" and try adding threads, switching to `parallelStream()`, or increasing JVM memory. Those adjustments sometimes have no effect and can even worsen queues, retries, and GC pressure.

Suppose a pipeline receives 8,000 events/second yet publishes only 4,500 events/second. There are at least four different hypotheses:

- **CPU:** JSON parsing, regex matching, timestamp normalization, or transformation operations consume all available compute capacity.
- **Memory:** high allocation rate, many long-lived objects, GC, or paging reduce useful processing time.
- **Storage I/O:** file reads, database queries, batch writes, or `fsync` keep a stage waiting.
- **Network:** enrichment services, broker/sink connections, DNS, TCP, or connection limits slow down requests.

Multiple hypotheses can be true simultaneously. The **bottleneck** is the constraint dominating results under the current load and configuration. High utilization of a resource is only a clue; you must link that clue to queue buildup, wait time, and stage completion capacity.

### 1.1. Four concepts to keep separate

| Concept | Meaning | Example |
| --- | --- | --- |
| **Symptom** | What users or systems observe | `p99` latency climbs to 3 seconds. |
| **Indicator** | Measurement pointing to an anomaly | The queue before the join step grows continuously. |
| **Hypothesis** | Cause to be verified | The connection pool to the reference store is saturated. |
| **Confirmed bottleneck** | Increasing service capacity here improves target metrics under controlled testing | Batching 100 keys per call reduces requests and stops queue growth. |

Do not equate "the stage with the longest duration" with "the throughput-limiting stage" when stages run in parallel or overlap. Observe **capacity utilization, input/output rates, and queue formation** over the same time window.

## 2. Sketching the data path and measurement boundaries

A minimal diagram helps pinpoint where queues form:

```text
                  data source
                       |
                       v
           [read / decode]           (CPU + file/network I/O)
                       | q1
                       v
           [normalize / filter]      (CPU + memory allocation)
                       | q2
                       v
           [dedup / join]            (CPU + state + database/network)
                       | q3
                       v
           [group / aggregate]       (CPU + heap + state)
                       | q4
                       v
           [batch write / publish]   (file/network I/O + ACK/commit)
                       |
                       v
                    destination
```

`q1`–`q4` represent queues or handoff boundaries; not every pipeline has an explicit queue between every step. With sequential `stream().map(...).filter(...).collect(...)`, intermediate operations are typically *lazy* and fused into a single pass; you must place timers yourself or split workloads when measuring individual transformation costs.

At each boundary, agree on:

- **Input:** record count, byte count, batch/partition/window, schema version.
- **Output:** accepted, filtered, rejected, duplicate, committed record counts; defined counting unit.
- **Time:** queue wait time, stage service time, I/O wait time, source-to-result time.
- **Resources:** CPU cores/quota, heap and GC, RSS/native memory, file reads/writes, network RTT/throughput, connection counts.
- **State:** queue depth, in-flight requests, retries, checkpoint age, watermark lag, number of held keys.
- **Correctness:** reconciling counts, keys, group totals, and deduplication/idempotency policies.

When a stage changes record counts, **input throughput and output throughput must be recorded separately**. A filter stage may receive 10,000 records/second and output only 2,000 records/second while working completely correctly.

## 3. Choosing target metrics before optimizing

### 3.1. Throughput, latency, and backlog delay

- **Input throughput:** records or bytes read per second, usually tagged with `source`.
- **Output throughput:** records/groups/batches successfully published per second, without counting retries as new results.
- **Stage latency:** time from stage start to stage completion; may include I/O waits.
- **Queueing delay:** time spent in a queue before a worker picks up the work.
- **End-to-end latency:** time from a defined source milestone (e.g., ingest) until target commit. Specify whether it is event-time-to-commit or ingest-time-to-commit.
- **Lag/backlog:** unfinished work; useful for streaming and scheduled batch jobs.

Do not use averages to represent tail latency. Inspect at least `p50`, `p95`, `p99`, timeout rate, and sample size; `p99` is meaningful only when observations are numerous enough and failed requests are not dropped from measurement.

Example target agreed upon by an operations team:

```text
Source:           8,000 events/second (including malformed records)
Output:           >= 7,800 processing decisions/second (accepted + rejected)
p99 ingest->ACK:  < 800 ms at committed load
Backlog:          no sustained growth after warm-up phase
Correctness:      exact counts, no duplicate writes, accurate totals and keys
```

These thresholds are illustrative only. **SLOs must be measured under identical environments, loads, versions, and result definitions**; otherwise, before/after comparisons are invalid.

### 3.2. Guiding formulas, not replacements for measurement

In a sufficiently stable system, Little's Law gives the approximate relationship:

\[
L = \lambda W
\]

Where `L` is the average number of work items in the system, `λ` is the average completion rate, and `W` is the average time in the system. If incoming load exceeds serving capacity for an extended period, queues grow and latency tends to rise as well.

For example, at steady throughput `λ = 1,000 requests/s` and average duration `W = 0.2 s`, average in-system requests are roughly `200`. This formula **does not directly identify the cause of slowness** and must not be applied as a static identity when backlog grows indefinitely, samples are lost, or scopes mismatch.

For a sequential pipeline, the path duration of **a single record** can be roughly decomposed as:

\[
T_{e2e} \approx T_{queue} + T_{CPU} + T_{I/O-wait} + T_{network-wait} + T_{commit}
\]

This decomposition only identifies time categories. In multithreaded, async, or parallel-branch pipelines, the sum of all stage durations **does not equal** e2e time; intervals overlap. Measure the critical path or trace per record/batch.

## 4. Diagnostic matrix for CPU, memory, I/O, and network

| Suspected limit | Supporting signs | Measurement / confirmation | Common misconceptions |
| --- | --- | --- | --- |
| **CPU** | CPU nears quota/allocation limit, run queue grows; JFR shows many execution samples in parse/regex/aggregation. | CPU time/thread, JFR CPU profile, throughput vs. core count, CPU throttling. | Low total CPU means no thread is CPU-bound: a single core might be hot. |
| **Heap/GC** | High allocation rate, long GC pauses or high GC CPU, old-gen grows, throughput degrades over time. | JFR allocation/GC, heap usage after GC, GC logs, live-set, object counts, RSS. | High heap usage equals a memory leak; healthy caches also use substantial heap. |
| **Native memory/paging** | High RSS despite small heap, page faults/swap, large direct buffers, thread stacks, or metaspace. | RSS/cgroup, Native Memory Tracking if enabled, direct buffer metrics, swap. | Simply raising `-Xmx` fixes every OOM error. |
| **Storage I/O** | High read/write or fsync duration, disk throughput hits limit, many tasks waiting on DB/files. | I/O latency, byte counts, IOPS, `iostat`, JFR FileRead/FileWrite, DB pool. | High CPU `iowait` by itself proves the Java process's disk is the bottleneck. |
| **Network/external services** | Slow socket read/connect, rising timeouts/retries, saturated connection pool, rising RTT or retransmits. | JFR SocketRead/SocketWrite, RPC tracing, pool metrics, network bytes, RTT, status codes. | Because the NIC bandwidth isn't full, an external service cannot be slow. |

Several resources are tightly coupled: returning large JSON payloads increases **network**, **allocation**, **GC**, and **CPU parsing** together. Measure per request/record and test each hypothesis.

### 4.1. Observational signals vs. causal evidence

A `WAITING` thread may be waiting for new work, a lock, a `Future`, or the network; do not assume it is the bottleneck. A `RUNNABLE` thread in a thread dump is likewise not guaranteed to be burning CPU, as it may be blocked inside a native call. Combining **CPU samples + wall-clock waits + queues + traffic volume** yields far stronger conclusions.

## 5. Iterative isolation workflow

### Step 1. Fix targets and test conditions

Record application and JDK versions, heap/GC settings, worker count, CPU quota, dataset, reference data, concurrency level, batch size, sink settings, and network environment.

- Include a warm-up phase long enough for JIT, connection pools, and caches to stabilize when measuring steady state.
- Run a separate cold-start measurement if fast startup is a requirement.
- Test loads must mirror real distributions: malformed record rate, duplicate keys, hot keys, payload sizes, and join miss rate.
- Record error and timeout rates; excluding failed requests makes latency look artificially good.

### Step 2. Establish an end-to-end baseline

Over the same time window, record throughput, p50/p95/p99, queue depth, CPU, heap/GC, disk, and network. Record **input and committed output**. If input rate varies, use records/second at fixed payload size rather than comparing only total duration.

### Step 3. Find growing queues or exhausted stage capacity

If a stage's input rate exceeds its output rate over consecutive intervals, backlog ahead of that stage will grow. Monitor queues **before and after** each stage to pinpoint where latency starts rising. For pipelines without separate queues, measure per-stage duration and total batch duration; examine scaling across input sizes.

Check whether CPU is constrained by cores/quota, or workers are blocked by connection pools, semaphores, disk, or brokers. In distributed pipelines, measure per-partition/per-worker so averages do not hide one hot partition.

### Step 4. Gather low-level evidence per hypothesis

- Suspected CPU → JFR ExecutionSample, per-thread CPU time, flame graph.
- Suspected heap/GC → allocation profile, GC logs, retained heap, and data structure sizes.
- Suspected disk/DB → FileRead/FileWrite, I/O latency histogram, connection pool, slow queries.
- Suspected network → socket latency, network bytes/RTT, pool wait times, downstream responses.

### Step 5. Test one bounded change

For instance: increase batch size **by one step**, enable a TTL-bounded reference cache, add a DB index, reduce temporary object creation, cap concurrent requests, or swap a data structure. Re-measure under identical conditions. Optimizing one stage may shift the bottleneck to another stage.

### Step 6. Verify correctness and resilience

Ensure accepted/filtered/rejected counts, group counts, totals, uniqueness, watermarks, commit counts, retries, and idempotency do not change unintentionally. Becoming "faster" by skipping data validation or dropping records is not a valid optimization.

## 6. Isolating CPU bottlenecks

CPU-bound means **completion rate is limited by available compute capacity** under the tested load.

### 6.1. Common CPU-heavy operations in DATA_PROCESSING

- Parsing and normalizing millions of strings, dates/times, decimals, JSON/CSV.
- Full sorting with `sorted()` or `distinct()` at large scale, especially with complex comparators.
- Hashing and key comparison in `HashMap`, `groupingBy`, `toMap`; keys with expensive `equals/hashCode`.
- Repeated regex evaluation, particularly regexes prone to backtracking.
- Compression, encryption, signing, serialization/deserialization of large payloads.
- Nested-loop joins with near `O(N×M)` complexity instead of using a hash index where appropriate.
- Recomputing identical values, such as parsing the same timestamp twice in two stages.

### 6.2. Evidence to correlate

1. Throughput stops scaling as input load increases, CPU **quota** is maxed out, or a single core/thread is pegged.
2. JFR CPU profile shows most samples concentrated in specific pipeline stacks.
3. Wait time on connections/disk is smaller than CPU time on the critical path.
4. Improving the hot computation reduces CPU time per record and increases valid output under the same load.

For example, a container allocated **2 vCPUs**: a host dashboard showing 15% CPU on a 16-core machine does not mean the app is idle. Inspect cgroup CPU limits and throttling rates. For single-threaded workloads, even on a 32-core host, a single hot compute thread can cap capacity.

### 6.3. Evidence-based optimizations

- Use a prebuilt `Map` for key-based joins when cardinality and memory allow, instead of scanning the reference list per record.
- Avoid `sorted()` over the entire input when only top-K is needed; use a bounded heap if business semantics allow.
- Avoid redundant parsing/conversions and apply bounded caching for immutable data; never cache versioned data indefinitely.
- Consider local-variable loops and primitive streams when boxing, lambda allocation, or collectors actually show up in profiles.
- Try `parallelStream()` only when transformations are independent, sufficient CPU cores exist, split cost is justified, and result merging is correct. Parallelism can raise contention, memory usage, and I/O load; it is not a universal fix.

## 7. Isolating heap, GC, and native memory bottlenecks

Memory plays two roles: **state capacity** and **allocation/collection cost**. High heap usage alone is not a bug; inspect heap after GC, allocation rate, GC duration, and throughput impact.

### 7.1. Sources of memory pressure

| Pattern / construct | Risk |
| --- | --- |
| `Files.readAllLines(...)` on large files | Entire file data and strings reside on heap simultaneously. |
| `stream().toList()` across many stages | Multiple intermediate lists stay live simultaneously. |
| `groupingBy` on very high-cardinality keys | Huge group maps causing heap and GC pressure. |
| `distinct()`/joins retaining all keys | State grows with the number of distinct keys. |
| Unbounded reference caches | Retaining stale entries grows the live set. |
| Unbounded executor queues | Work arrives faster than it completes, buffering payloads in RAM. |
| Oversized batches | Raises peak heap, serialization payloads, and retry costs. |
| Direct buffers, thread stacks, native libraries | RSS grows beyond `-Xmx`. |

### 7.2. Distinguishing allocation pressure from memory leaks

- **Allocation pressure:** heavy temporary object creation while post-GC live set stays flat; CPU/GC remains high.
- **Legitimate large live set:** necessary deduplication/window state or caches; post-GC heap is large yet aligns with key count and configured TTL.
- **Memory leak:** live set/retained objects grow unexplained by workload or fail to drop after data expires; compare under equivalent load and state.
- **Native memory/RSS:** `-Xmx=2g` does not mean the process uses only 2 GiB. Metaspace, code cache, direct buffers, thread stacks, and other native regions also count.

In streaming, check TTLs, state cleanup, watermark progression, open window count, unique keys, and checkpoint size. If watermarks stall, state may stop being evicted even without an input-rate spike.

### 7.3. Verifying properly

Track post-GC heap, state item/byte counts, allocation rate by class/stage, pause distribution, and RSS/container limits. If replacing `toList()` with chunked processing lowers peak heap without changing throughput, that is still an important stability improvement; just do not claim CPU got faster.

For heap dumps, watch out for dump size, process freeze impact, and access permissions since dumps can contain customer data. In production, prefer controlled snapshots and lower-overhead tools first.

## 8. Isolating storage and database I/O bottlenecks

I/O-bound means completion time is dominated by **reading/writing or waiting on storage** rather than computation.

### 8.1. Places to check

- Small random file reads vs. sequential block reads; syscall count and read size.
- Row-by-row writes vs. batched writes; `flush`, commit, `fsync` durations, and expected durability.
- N+1 queries when enriching each record; query count and connection pool saturation.
- Missing indexes or full-table scans; lock waits, transactions, and database I/O.
- Oversized checkpoints/state snapshots overlapping with main processing.
- Concurrency exceeding storage IOPS/service limits, causing queueing and tail-latency spikes.

### 8.2. Observations

| Symptom | Evidence to seek |
| --- | --- |
| Rising read latency | Read latency p95/p99 histogram, bytes and request size, JFR file reads or DB traces. |
| Low write throughput | Bytes written/s, batches/s, commit latency, flush/fsync counts. |
| Many tasks waiting for connections | Pool active/idle/waiting counts and wait duration, not just low CPU. |
| Long disk queues | IOPS, latency, `%util` per device, container/VM storage limits. |
| High DB CPU and slow queries | Query plans, rows scanned, lock waits; do not blame everything on "disk." |

`iowait` reflects CPU time waiting on I/O in certain OS contexts; it is not tied solely to the Java process and does not prove the application's disk is the bottleneck. Add filesystem, database, and stage-level instrumentation.

### 8.3. Confirmation experiment

Measure while raising batch size from 1 to 50 within transaction and memory limits. If round-trips drop, output throughput rises, commit latency drops, and counts/durability stay intact, the repeated-I/O-overhead hypothesis is supported. If large batches raise p99 or increase retry blast radius, weigh the tradeoff against the SLO.

## 9. Isolating network and downstream bottlenecks

Network limits can stem from **bandwidth**, **per-round-trip latency**, **connections**, **downstream services**, or **rate-limit policies**. Each points to a different fix.

### 9.1. Common scenarios

1. Per-event REST enrichment: 10,000 events generate 10,000 requests, making RTT overhead dominant.
2. HTTP/JDBC pool capped at 8 connections: adding 100 threads merely lengthens the pool wait queue.
3. Slow ACKs or rate limits from broker/sink: in-flight hits its cap, and retries/backoff eat time.
4. Repeated DNS/TLS handshakes due to lack of connection reuse.
5. Large payloads and heavy serialization: costing network bytes as well as CPU and heap.
6. Inter-node networking during distributed shuffle/join: serialization and data skew slow specific partitions.

### 9.2. Separating causes

| Observation | Next hypothesis |
| --- | --- |
| High latency before acquiring a connection | Pool too small, connection leak, admission limits, or overly slow requests. |
| Connection acquired quickly, slow response | RTT, downstream server, slow query, rate limit, or network issues. |
| Network throughput near NIC limit | Bandwidth, payload size, compression tradeoff. |
| Frequent retransmissions/timeouts | Packet loss/congestion or link health; inspect both ends. |
| Rising HTTP 429/503 | Rate limiting/overload; verify bounded retries, backoff, and circuit breakers. |
| Long SocketRead with low Java CPU | Waiting to receive data; measure downstream service and pools. |

A server with 50 ms RTT handling one sequential request at a time has a theoretical ceiling around 20 requests/s (excluding server time); raising concurrency can hide latency but must respect server/pool limits and memory. This is a simplified model; HTTP multiplexing, batching, and concurrency change the math.

**Measurement warning:** `HttpClient.send()` duration in one thread includes connection wait, DNS/TLS, network, and server processing. Do not label that whole span "network transit." To break it down, use tracing and metrics from client, pool, gateway, and downstream.

## 10. Java/JVM and OS investigation tools

The commands below are examples for an environment with appropriate permissions. You do not need to run all of them for every incident; start from a concrete hypothesis. Event names, JFR flags, and attach permissions depend on JDK version and runtime configuration.

### 10.1. Java Flight Recorder

JFR correlates CPU samples, allocations, GC, thread parking, and supported I/O events on the runtime:

```bash
# Start a 120-second recording on a running Java process.
jcmd <PID> JFR.start name=DataProcessingDiag settings=profile \
    duration=120s filename=processing-diag.jfr

# Inspect summary/recorded events once complete.
jfr summary processing-diag.jfr

# Print only the event types recorded in the file.
jfr print --events jdk.ExecutionSample,jdk.GarbageCollection,jdk.SocketRead,jdk.FileRead \
    processing-diag.jfr
```

`settings=profile` generally captures more detail than `default`, with somewhat higher overhead. Not every event is enabled or sampled in every file; `jfr summary` shows what data is actually present. Use **Java Mission Control (JMC)** or another suitable JFR analyzer to inspect hot methods, allocations, and call stacks.

For point-in-time queries, align timestamps and sampling windows with throughput/lag charts so you do not compare data from two different load phases.

### 10.2. Thread dumps, heap, and GC

```bash
# Inspect thread stacks and states.
jcmd <PID> Thread.print

# Heap details (varies by collector/JDK).
jcmd <PID> GC.heap_info

# Periodic GC summary: 10 samples, 1 second apart.
jstat -gcutil <PID> 1000 10
```

For long-term GC monitoring, enable unified GC logging at startup, e.g., on Java 17:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags \
     -jar data-processing.jar
```

This startup command is a logging configuration example, not an instruction to replace your project's launch command. A thread dump is a **snapshot**; concluding a thread is hot or stuck waiting requires comparing multiple samples alongside CPU/time metrics.

### 10.3. OS metrics

Examples on Linux when the corresponding utilities are installed:

```bash
# Monitor CPU, memory, and disk for the process.
pidstat -u -r -d -p <PID> 1

# Storage device latency and utilization.
iostat -xz 1

# System-wide CPU run queue, memory, swap, block I/O.
vmstat 1

# TCP state and RTT information if exposed by the system.
ss -tin
```

`pidstat` and `iostat` usually belong to the `sysstat` package and may not be installed by default. In Kubernetes/containers, also inspect `cpu.max`, `cpu.stat`, and `memory.current`/`memory.events` in the relevant cgroup, container dashboards, and pod limits. Exact file layout depends on cgroup/host version.

### 10.4. Observe limits before the JVM

Even when a stack profiler shows no hot CPU spots, the application may be throttled by:

- Semaphores/limiters or `ThreadPoolExecutor` max active tasks.
- HTTP connection pools, JDBC pools.
- Queue capacity and backpressure mechanisms.
- Rate limits from brokers, databases, or APIs.
- Threads waiting on `Future.get()`/`join()`, locks, or conditions.
- CPU throttling inside containers even when host total CPU is low.

Admission/pool/queue wait times must carry separate labels; otherwise all latency gets misattributed to the business stage.

## 11. Java 17: measuring stages and reconciling results

A simple starting point is measuring **wall-clock duration per batch stage** with `System.nanoTime()` while recording input/output counts. The example below runs an in-memory data pipeline:

- Normalizes amounts and region codes.
- Filters for `PAID` orders only.
- Joins against a reference region list via a `Map`.
- Aggregates revenue by region using the Stream API.
- Reconciles output before interpreting performance numbers.

These timers **do not separate CPU time from GC or wait time**; they provide stage-level evidence. The example avoids simulating disk/network so `sleep` durations are not confused with real performance.

Save as `PipelineStageProbeDemo.java` in a Java 17 practice environment.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Supplier;
import java.util.function.ToIntFunction;
import java.util.stream.Collectors;

public class PipelineStageProbeDemo {

    record RawOrder(
            String eventId,
            String customerId,
            String regionCode,
            String amountText,
            String status
    ) {}

    record Order(
            String eventId,
            String customerId,
            String regionCode,
            BigDecimal amount,
            String status
    ) {}

    record EnrichedOrder(Order order, String regionName) {}

    record StageResult(
            String name,
            int inputUnits,
            int outputUnits,
            long elapsedNanos
    ) {}

    private static final List<StageResult> measures = new ArrayList<>();

    static <T> T measure(
            String name,
            int inputUnits,
            Supplier<T> work,
            ToIntFunction<T> outputSize
    ) {
        long started = System.nanoTime();
        T result = work.get();
        long elapsed = System.nanoTime() - started;
        measures.add(new StageResult(
                name, inputUnits, outputSize.applyAsInt(result), elapsed
        ));
        return result;
    }

    static List<RawOrder> fixture(int count) {
        List<RawOrder> rows = new ArrayList<>(count);
        for (int i = 0; i < count; i++) {
            String amount = String.format(
                    Locale.ROOT, "%d.%02d", 1 + (i % 20), i % 100
            );
            rows.add(new RawOrder(
                    "e-" + i,
                    "c-" + (i % 100),
                    " R" + (i % 4) + " ",
                    amount,
                    i % 4 == 0 ? "CANCELLED" : "PAID"
            ));
        }
        return rows;
    }

    static Order normalize(RawOrder raw) {
        return new Order(
                raw.eventId().trim(),
                raw.customerId().trim(),
                raw.regionCode().trim(),
                new BigDecimal(raw.amountText().trim()),
                raw.status().trim()
        );
    }

    private static void check(boolean value, String label) {
        if (!value) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        // Fixture is built outside stage timings; not counted as source I/O.
        List<RawOrder> input = fixture(20_000);

        Map<String, String> regionCatalog = Map.of(
                "R0", "Bac",
                "R1", "Nam",
                "R2", "Dong",
                "R3", "Tay"
        );

        List<Order> normalized = measure(
                "normalize",
                input.size(),
                () -> input.stream()
                        .map(PipelineStageProbeDemo::normalize)
                        .toList(),
                List::size
        );

        List<Order> selected = measure(
                "filter",
                normalized.size(),
                () -> normalized.stream()
                        .filter(order -> order.status().equals("PAID"))
                        .toList(),
                List::size
        );

        List<EnrichedOrder> joined = measure(
                "join",
                selected.size(),
                () -> selected.stream()
                        .map(order -> new EnrichedOrder(
                                order, regionCatalog.get(order.regionCode())
                        ))
                        .toList(),
                List::size
        );

        check(joined.stream().noneMatch(e -> e.regionName() == null),
                "reference join must be complete");

        Map<String, BigDecimal> totals = measure(
                "aggregate",
                joined.size(),
                () -> joined.stream()
                        .collect(Collectors.groupingBy(
                                EnrichedOrder::regionName,
                                TreeMap::new,
                                Collectors.mapping(
                                        e -> e.order().amount(),
                                        Collectors.reducing(
                                                BigDecimal.ZERO,
                                                BigDecimal::add
                                        )
                                )
                        )),
                Map::size
        );

        BigDecimal sumFromRows = joined.stream()
                .map(e -> e.order().amount())
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal sumFromGroups = totals.values().stream()
                .reduce(BigDecimal.ZERO, BigDecimal::add);

        check(normalized.size() == input.size(),
                "normalization count");
        check(selected.size() == 15_000, "filter count");
        check(joined.size() == selected.size(), "join count");
        check(totals.size() == 3, "group count");
        check(sumFromRows.compareTo(sumFromGroups) == 0,
                "reconciliation");
        check(sumFromGroups.compareTo(new BigDecimal("172500.00")) == 0,
                "expected aggregate total");

        System.out.println("accepted=" + joined.size());
        System.out.println("groups=" + totals.size());
        System.out.println("sum=" + sumFromGroups.toPlainString());

        for (StageResult stage : measures) {
            System.out.printf(
                    Locale.ROOT,
                    "%-10s input=%6d output=%6d wallMs=%9.3f%n",
                    stage.name(),
                    stage.inputUnits(),
                    stage.outputUnits(),
                    stage.elapsedNanos() / 1_000_000.0
            );
        }
        System.out.println("CHECKS=PASS");
    }
}
```

Expected output format (**measured durations vary by machine and run**):

```text
accepted=15000
groups=3
sum=172500.00
normalize  input= 20000 output= 20000 wallMs= ...
filter     input= 20000 output= 15000 wallMs= ...
join       input= 15000 output= 15000 wallMs= ...
aggregate  input= 15000 output=     3 wallMs= ...
CHECKS=PASS
```

Note that `input`/`output` in the `aggregate` stage use **different units**: input is record count, output is group count. `elapsedNanos` is wall-clock time including potential scheduler pauses, JIT, and GC. This example performs only a single run, so it **cannot be used to declare one stage definitively faster or slower**. Benchmarking requires warm-up, multiple iterations, controlled workloads, and proper profilers/JMH.

In production, wrap measurement in a dedicated stage abstraction, handle stage exceptions as well, and track latency percentiles when batch sizes vary. Never retain unbounded traces or put `eventId` labels on metrics.

### 11.1. Turning measurements into hypotheses

Suppose across repeated runs with equivalent datasets, `normalize` duration scales nearly linearly with row count, CPU quota is consistently full, and JFR shows heavy sampling inside `BigDecimal(String)`. There is solid evidence to test optimizing the input schema/parser or reducing redundant conversions.

If `join` climbs sharply while CPU stays low, in the example above it only queries an in-memory `Map`; check GC and data/`HashMap` behavior rather than blaming "network." In a real pipeline where joins call APIs/DBs, measure **pool wait**, **request duration**, and **response handling** separately.

## 12. Measuring I/O and network in the same timeframe

When a stage performs async operations, API invocation time is not request completion time. Record timestamps at **completion (success or failure)**, and log queue/admission waits separately if present.

Conceptual instrumentation example using `HttpClient.sendAsync`:

```java
long start = System.nanoTime();

java.util.concurrent.CompletableFuture<
        java.net.http.HttpResponse<String>> future =
        client.sendAsync(
                request,
                java.net.http.HttpResponse.BodyHandlers.ofString()
        );

future.whenComplete((response, error) -> {
    long elapsedNanos = System.nanoTime() - start;
    // Record elapsedNanos + status/exception + request type.
    // Do not put event IDs in high-cardinality metric labels.
    // Do not equate this total duration with TCP transit time.
});
```

`client` and `request` here represent initialized objects in a real application, making this an **instrumentation snippet**, not a standalone program. Depending on your definitions, separate time from enqueue to request start, request to response, and response to commit. For APIs with retries, record both `attempt` and `logicalRequestId` in your tracing system (avoid putting IDs in metric labels).

For file I/O: record byte counts and open/read/write/flush/close times if needed; for databases: record `connectionAcquireMs`, `queryMs`, `rowsReturned`, and transaction/commit time. Distributed tracing should use spans across service boundaries with context propagation and appropriate sampling.

## 13. Case analysis: throughput drops due to enrichment

Suppose observations after the system stabilizes under high load are:

| Metric (illustrative) | Observation |
| --- | --- |
| Ingest | 8,000 events/s |
| Committed output | 4,500 events/s |
| CPU vs. quota | 35% |
| GC CPU | Around 2% |
| Queue before enrichment | Growing continuously |
| Queue after enrichment | Nearly empty |
| HTTP connection pool | 8/8 connections busy, many requests waiting |
| p95 enrichment request | 110 ms |
| Downstream error rate | Low, though tail latency rises under high load |

**Analysis:**

1. Queue growth before enrichment shows this stage cannot consume incoming load fast enough.
2. CPU/GC still have headroom, so there is no evidence CPU/heap is the primary limit at measurement time.
3. An 8/8 busy pool combined with high request latency points to the pool or the remote service as the likely limit.
4. Measure `connectionAcquireMs` and request time separately. If pool wait is large, enlarging the pool may help **only if downstream has spare capacity**. If downstream requests are already slow, adding connections can worsen matters.
5. Another optimization hypothesis is caching versioned reference results, batching multiple keys per call, and reducing request counts. Verify hit/miss rates, TTL, join correctness, backlog, and p99 afterward.

Do not conclude "network bandwidth is saturated" solely because HTTP is slow. The bottleneck could be concurrency limits, downstream's database, or rate limiting.

### 13.1. A crucial counter-check

If replacing downstream with a very low-latency mock clearly raises throughput under the same load, the enrichment-path bottleneck hypothesis is strengthened; however, that result **does not yet distinguish** pool, network, gateway, or service limits. Inspect each component further before choosing a production fix.

After optimizing enrichment, normalization CPU might climb to 90% of quota and become the new bottleneck. Bottleneck **shifting** is normal.

## 14. Case analysis: memory and GC masking CPU

A batch reads 2 million records via `readAllLines()`, creates several `toList()` lists, and runs `groupingBy` across hundreds of thousands of keys. Initially throughput is high; late in the batch it slows sharply, post-GC heap climbs, and long GC pauses appear.

Hypotheses to test:

- Are raw data and multiple intermediate copies all staying live until the end of the batch?
- Is `groupingBy` holding too many groups due to high key cardinality?
- Does a checkpoint or cache retain references after the batch finishes?
- Are `-Xmx` and RSS near container limits, causing paging or OOM kills?
- Does a CPU profiler show CPU spent mainly in algorithms or in GC?

Experiment direction: process data in chunks, aggregate incrementally into a map (if the contract allows), drop intermediate lists, use streaming I/O, and bound pending tasks. Note that chunking can affect ordering, deduplication, and exact sums if merged improperly; verify **associative partial aggregates**, rounding policies, and duplicates across chunk boundaries.

A smaller heap may trigger more frequent GC yet remain more stable in RSS, while a larger heap may cut GC frequency yet risk container OOMs. Decide based on throughput, p99, GC pauses, memory limits, and real data.

## 15. Optimizing at the Java Collections and Stream API level

| Scenario | What to measure | Interventions to try | Risks to check |
| --- | --- | --- | --- |
| Full `sorted()` to pick top-K | CPU time, peak heap, input N | Bounded heap `O(N log K)` when contract permits | Tie-breakers, ordering stability, equal keys. |
| `distinct()` on large objects | Distinct key count, heap state, `equals/hashCode` | Use business key and bounded-scope dedup state | Version collisions, updates/replays. |
| Nested-loop join | CPU and scaling across N/M | Reference `Map` index when cardinality permits | Missing/duplicate keys, index memory. |
| High-cardinality `groupingBy` | Heap, allocation, merge time | Incremental aggregation, presizing where justified | Merge associativity, hot keys, currency units. |
| Boxing in streams | Allocation samples, CPU hotspots | Primitive streams or loops | Readability, overflow, semantic differences. |
| `parallelStream()` | CPU utilization, merge contention, output order | Raise parallelism only for suitable CPU-bound workloads | Shared `ForkJoinPool`, blocking I/O, shared state. |
| Reading whole files | RSS, GC, I/O latency | Stream/chunk input, close resources properly | File handles, backpressure, ordering, replay. |
| Too many remote requests | In-flight, RTT, p99, pool wait | Bounded cache, batching, bounded concurrency | Stale data, quotas, failures/retries/idempotency. |
| Row-by-row writes | Transaction count, commit p99 | Batch inserts/writes | Rollback scope, memory, durability. |

Never compare a Java Stream version against a loop using a single run's timing. When differences are small, noise from JIT, GC, OS, or caches outweighs assumed gains. Use JMH for microbenchmarks and run separate end-to-end tests to avoid optimizing a function with minimal impact on the whole system.

## 16. Performance in batch, streaming, and distributed processing

### 16.1. Batch

Batches are typically constrained by total completion time and peak resource usage within the run. Separate **read**, **normalize**, **join**, **grouping**, **write**, and **checkpoint** times. Test small and large files, empty files, malformed records, growing distinct key counts, and heap limits.

If stages run sequentially, total time approximates the sum of stage times; if reading, processing, and writing overlap by chunk, distinguish pipeline throughput from single-chunk latency.

### 16.2. Streaming

Continuous streams carry distinct challenges:

- **Arrival rate** fluctuates and bursts; queues grow even when hourly averages look low.
- **Backpressure** slows upstream; identify the pressuring stage before enlarging buffers.
- **Windows/state** can consume heap/RocksDB/disk; watermarks and TTL govern state eviction.
- **Late events** and updates/retractions change output counts; do not count only emitted records.
- **Checkpoint duration** growth can trigger lag, stalls, or longer recovery times.
- **Retries/duplicates** make processing attempt counts differ from logical record and commit counts.

For async processing, measure `inFlight`, queues, timeouts, completion latency, and concurrency. Do not call `future.join()` prematurely on threads needed to maintain intake capacity without evaluating the design.

### 16.3. Distributed

A bottleneck can sit on **a single partition** even when the cluster has plenty of idle CPU. Monitor:

- Throughput, lag, CPU, heap, state bytes, and shuffle bytes **per partition/task**.
- *Hot keys*, data skew, uneven group sizes.
- Network shuffle and serialization between nodes; remote state-store request counts.
- Rebalances/recoveries, task retries, and their effect on result correctness.
- Per-task latency, especially tail stragglers at the end of a batch.

Adding workers will not split an unpartitionable hot key under the contract. You may need local partial aggregation for associative operations while preserving ordering, versioning, state, and idempotency.

## 17. Reliable performance measurement and avoiding false conclusions

### 17.1. Distinguish microbenchmarks from system tests

- **Microbenchmark:** measures a small operation, such as `BigDecimal` parsing, a comparator, or a `Map` lookup. Use JMH where appropriate with warm-up, multiple iterations/forks, and JIT optimization guards.
- **Stage benchmark:** measures one stage with representative input/metadata; includes necessary setup costs if present in production.
- **End-to-end test:** measures ingest to commit, reflecting network, DB, queues, GC, checkpoints, and error policies.
- **Load/soak test:** sustains load long enough to expose state growth, leaks, backlog, and tail latency.

Making `map()` 30% faster does not make the whole pipeline 30% faster. If that stage is a small slice of the total path, end-to-end gains will be tiny (Amdahl's Law thinking).

### 17.2. Experimental rules

1. Use identical data or data distributions, configurations, and load levels when comparing.
2. Record throughput, latency percentiles, errors, CPU, GC, heap/RSS, queues, and commits.
3. Separate warm-up from steady-state measurement; record multiple runs rather than one number.
4. Vary one main parameter per round; changing multiple parameters prevents confident attribution.
5. Check whether effect size exceeds measurement noise; test bursts and malformed inputs too.
6. Re-run quality contracts, reconciliations, and replay/idempotency checks after optimizing.
7. If testing in production, scope/canary tightly and define abort criteria if p99, errors, or backlog worsen.

### 17.3. Signs of being "faster" yet wrong

- Skipping validation or malformed records without recording `rejected`.
- Deduplicating with the wrong policy, losing version updates.
- `parallelStream()` altering ordering when business rules require stability.
- Counting uncommitted outputs as published.
- Large batches inflating retry duplication or shifting window close timing.
- Join optimizations duplicating rows because lookup tables are non-unique.
- Summing multi-currency amounts or replacing `BigDecimal` with `double`, corrupting totals.

DATA_PROCESSING performance must be judged alongside **data accuracy, recoverability, and resource budgets**.

## 18. Field diagnostic checklist

- [ ] Optimization target is clear: input/committed output throughput, p95/p99 latency, backlog, or resource cost.
- [ ] Same measurement window and load: version, dataset, error rate, partition count, concurrency, batch size, CPU quota.
- [ ] Stage latency separated from queue/pool waits and e2e duration.
- [ ] Per-stage throughput uses proper units (`records`, `bytes`, `groups`, `commits`).
- [ ] Identified the first continuously growing queue and the stage falling behind arrival rate.
- [ ] Checked CPU cores/quota/throttling and JFR CPU samples; not inferred from host-wide CPU.
- [ ] Checked allocation rate, post-GC heap, GC pauses, RSS/native memory, and state size.
- [ ] Measured disk, DB, transaction, commit, and connection-pool latencies/throughputs.
- [ ] Measured socket/HTTP/remote latency, in-flight, retries, downstream statuses, and RTT where relevant.
- [ ] Checked hot keys/stragglers and per-partition resources in distributed runs.
- [ ] Performed single-variable hypothesis testing with before/after numbers.
- [ ] Verified invariants for accepted/filtered/rejected, totals, dedup, windows, checkpoints, and idempotency.
- [ ] Recorded the newly exposed bottleneck after changes rather than assuming one stage fix completes the job.
- [ ] Documented runbook findings: confirmed root cause, evidence, change, impact, and rollback plan.

## Practice exercises

### Exercise 1: Separating CPU evidence

Run `PipelineStageProbeDemo` with sizes `2_000`, `20_000`, and `200_000` records in an environment with sufficient memory. Record per-stage durations multiple times after warm-up alongside CPU usage and GC; explain why a single run cannot support conclusions. When scaling input tenfold, check whether any stage grows disproportionately and form a hypothesis for why.

### Exercise 2: Changing the join

Implement a join that scans the entire catalog in a loop for each order; then replace it with a `Map` lookup. Verify all reference keys are unique and every matching record joins accurately. Compare throughput, CPU time, and peak heap; explain when a catalog becomes too large for an in-memory `Map`.

### Exercise 3: Memory and chunking

Convert an all-in-memory pipeline into a small-chunk pipeline. After each chunk, merge regional totals into a shared map. Verify final totals and accepted counts match the original version; observe peak heap, GC, and total duration. Explain why chunking alone does not handle global deduplication correctly without cross-chunk state.

### Exercise 4: HTTP enrichment

In a controllable test service, simulate a downstream with fixed latency, a concurrency limit, and deterministic 429 responses. Add `connectionAcquireMs`, `requestMs`, `queueDepth`, `inFlight`, and `timeoutTotal`. Measure while raising concurrency, locate the saturation point, and optimize with batching or a TTL cache. Ensure source record IDs remain traceable when a batch request fails.

### Exercise 5: Streaming and hot-key diagnosis

Generate 90% of events on one key and 10% across many others. Compare per-partition lag, state size, and throughput against a uniform distribution. Try valid partial aggregation if the operation allows; verify totals, post-checkpoint replay, and late-event handling.

## Conclusion

**Isolating CPU, memory, I/O, and network bottlenecks** begins by defining targets, marking stage boundaries, measuring throughput/queues/latency, and gathering evidence at the most likely constrained resource. With Java Collections and the Stream API, examine algorithmic complexity, allocations, GC, and data structures together. As pipelines scale to batch, streaming, or distributed execution, factor in queues, backpressure, state, windows, checkpoints, network shuffles, and commits. An optimization has value only when **target metrics truly improve and processed results remain accurate**.
