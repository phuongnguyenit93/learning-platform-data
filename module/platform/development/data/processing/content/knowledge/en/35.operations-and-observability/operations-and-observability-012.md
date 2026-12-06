# Estimating Resource Costs Based on Actual Data Volume

## 1. The Problem: Being Able to Process Data Does Not Mean Operating Efficiently

In **DATA_PROCESSING**, pipelines perform normalization, filtering, transformation, grouping, joins, and aggregation using Java Collections and the Stream API, or run as batch, streaming, or distributed jobs. As data grows, costs come from more than CPU. Systems also consume RAM, queues, disk, state storage, network bandwidth, source/sink services, checkpoints, and observability infrastructure.

Two pipelines both reading 100 GB per day can have vastly different costs. Pipeline A filters out 90% of records early and aggregates across a few dozen keys; Pipeline B performs many-to-many joins, retains millions of groups in state, and ships data across network zones. Despite identical input bytes, B's CPU, memory, I/O, and transfer costs can be many times higher.

This lesson in **Operations and Observability** answers three questions:

1. **How large and complex is the actual data?** Distinguish input bytes, record counts, key cardinality, join fan-out, state size, and transferred bytes.
2. **How many resources and dollars does each unit of data consume?** Measure CPU, RAM, storage, I/O, network, and dependent services; normalize into cost per GB or per million records.
3. **How does cost change as load, SLAs, and deployment modes change?** Evaluate batch vs. streaming, autoscaling, peaks, retries, replays, retention, and latency.

The goal is not finding a single universal "price per GB." The goal is building **a model with accurate units, measurable metrics, transparent assumptions, and verifiability** before optimizing or scaling.

## 2. Define Cost Boundaries Before Measuring

A unit of work traverses multiple steps:

```mermaid
flowchart LR
    A["Data source"] --> B["Read / Decode"]
    B --> C["Normalize / Filter"]
    C --> D["Transform / Join"]
    D --> E["Group / Aggregate"]
    E --> F["Write / Commit"]
    F --> G["Result visible"]
    D --> H["Intermediate / Shuffle"]
    H --> E
    E --> I["State / Checkpoint"]
    I --> E
```

Costs arise along both the main path and auxiliary storage, data movement, and recovery branches. Define boundaries explicitly:

| Scope | Components | When to include? |
| --- | --- | --- |
| **Compute only** | Worker CPU and RAM, JVM runtime, container resources | Comparing algorithms or execution configs |
| **Full pipeline** | Workers, queues/brokers, intermediate storage, state, checkpoints, network, sinks | Evaluating true cost to produce the dataset |
| **Full data lifecycle** | Pipeline, long-term storage, downstream queries, logging, backups, retention, operations | Budgeting and architectural decisions |

Measuring only worker CPU while omitting databases, Kafka, object storage, egress, or log stores yields only **local compute cost**. Label boundaries explicitly in reports—for example, `compute_cost_per_GB` differs from `end_to_end_cost_per_GB`.

Also align on billing/measurement periods: per batch run, per streaming hour, per day, per month, or per backfill event. A 20-minute batch job and a 24-hour streaming service have different billing dynamics even when processing similar GB counts.

## 3. Define Data Volume Consistently

"Processing 1 GB" can mean at least five distinct quantities:

| Quantity | Meaning | Example |
| --- | --- | --- |
| **Raw input bytes** | Bytes physically read from source, possibly compressed | 1 GB file transferred from object storage |
| **Decoded/logical bytes** | Size after decompression or format parsing | 1 GB of Parquet can expand into many GB of JVM intermediate objects |
| **Processed bytes** | Total bytes traversing stages, possibly counted multiple times across joins/retries | Scanning a record three times multiplies I/O |
| **Output bytes** | Result data written to the sink | After filtering and aggregation, only a few MB may remain |
| **Stored bytes** | Capacity retained over time, including state, indexes, replicas, checkpoints, retention | Snapshots, partition replicas, and metadata add overhead |

Use unambiguous units:

- **GB** (decimal) = 1,000,000,000 bytes; **TB** = 1,000 GB.
- **GiB** (binary) = 1,073,741,824 bytes; **TiB** = 1,024 GiB.
- **GB-month** is average stored capacity over time, distinct from GB read or GB written.
- **Records/s** and **MB/s** measure rates; they cannot substitute for one another when record sizes vary.

If vendor pricing uses GB while telemetry reports GiB, convert before multiplying rates (e.g., 100 GiB ≈ 107.37 GB). Compression ratios must also state direction clearly: if 100 GB input compresses to 25 GB output, `output/input = 0.25`; do not call that a "25% reduction" when it is actually a 75% reduction.

### Defining the Denominator for Cost/GB

Pipelines that filter and aggregate should standardize on `raw_source_GB` or `accepted_logical_GB` depending on the business question. Never swap denominators across releases just to make numbers look prettier.

```text
cost_per_input_GB  = total_attributed_cost / source_input_GB
cost_per_million   = total_attributed_cost / (accepted_records / 1_000_000)
storage_GB_month   = average stored capacity during the month (GB)
```

If a batch receives zero records, `cost_per_GB` is **undefined**, not 0; still report fixed job/cluster costs and the no-data condition.

## 4. Profile Real Data Before Estimating

Collect distributions, not just byte totals. Across `normalize`, `filter`, `transform`, `groupingBy`, `join`, and `aggregate`, the following properties heavily drive resource usage:

| Input property | Why does it impact cost? |
| --- | --- |
| Bytes and record count | Drives read, parse, write volume, and required throughput |
| Mean, p95, p99 record size | Huge payloads inflate heap, batch memory, and network tails |
| Filter/reject/null/bad-schema rates | Governs downstream volume; invalid data still consumes parse, logs, and DLQ |
| Distinct key count | `groupingBy` and stateful aggregations retain map/state proportional to cardinality |
| Key distribution / hot keys | One overloaded partition while cluster average CPU stays low |
| Join cardinality and fan-out | 1:N or N:M joins multiply intermediate row counts |
| Time windows and retention | Wide windows, late-event allowances, and TTLs expand state/checkpoints |
| Retry, replay, and duplicate rates | Multiply processed bytes/records without increasing useful output |
| Compression ratio, format, encoding | Drives trade-offs between I/O, decompression CPU, and storage |
| Bursts, hourly/daily peaks | Dictates provisioned headroom to protect SLAs or survive N-1 capacity |

A profiling sample must include off-peak hours, peak hours, backfill days, oversized payloads, late events, hot keys, and realistic error rates. Sampling just the first 100 rows of a sorted file easily misrepresents key skew and record sizes.

Tag data profiles with `dataset_version`, `schema_version`, sample window, record count, bytes, source, storage path, runtime, and build commit. Keep sensitive data aggregated or anonymized; never harvest raw user payloads just for cost tuning.

## 5. Quantifying Resources per Pipeline Stage

Each stage carries distinct resource profiles:

| Stage | Key resource metrics | What drives costs up |
| --- | --- | --- |
| **Read/decode** | Bytes read, I/O requests, parse/decompress CPU, format errors | Many small files, slow codecs, frequent connection setup |
| **Normalize** | CPU-seconds, allocation bytes, records/s | Heavy regex, repeated string allocations, unnecessary objects |
| **Filter** | Pass-through rate, CPU/record, output bytes | Filtering late after joins or network shuffles |
| **Transform/map** | CPU/record, allocations, serialized size | Deep object graphs, reflection, redundant parsing |
| **Join** | Fan-out, shuffle/network bytes, DB lookups, cache hits, state size | Missing indexes, 1:N joins, cross-partition shuffles |
| **Group/aggregate** | Group count, heap/state, spill bytes, CPU-seconds | High cardinality, missing state TTL, hot keys |
| **Sink/commit** | Write bytes, requests/transactions, batch size, retries, replication | Row-by-row writes, heavy index updates, quota/429s |
| **State/checkpoint** | Snapshot bytes, checkpoint interval/duration, restore I/O | Frequent full snapshots, multi-version retention, long TTLs |
| **Observability** | Log/trace/metric ingestion bytes, storage, cardinality | Per-event logs, labels containing eventId/customerId |

**Beware double-counting:** if `stage_read_bytes` and `stage_join_bytes` both count bytes passing through two steps, never sum them and call the sum "source input bytes." You may sum them to measure **total bytes processed/moved across stages**, provided you name it distinctly and explain the accounting.

`CPU utilization = 50%` alone cannot yield CPU-hours without knowing allocated cores and duration. Likewise, 2 GB of live heap does not directly dictate your bill if your provider bills for a 4 GiB container provisioned for 24 hours.

## 6. Building a Cost Model with Accurate Units

A general cost estimate over period `T`:

```text
C_total = C_compute
        + C_memory
        + C_storage
        + C_io
        + C_network
        + C_broker_or_database
        + C_observability
        + C_other

C_compute = billable_vCPU_hours × price_per_vCPU_hour
C_memory  = billable_GB_hours × price_per_GB_hour
C_storage = average_stored_GB × price_per_GB_month × (T / 1 month)
C_network = billable_egress_GB × price_per_egress_GB
```

This is a general formulation. **Not every provider bills every line item independently.** A VM with bundled pricing includes CPU and RAM; if you bill VM-hours, do not add separate vCPU-hours and RAM-hours again. Services may charge per worker-hour, task-hour, request, read/write unit, shard-hour, throughput tier, provisioned capacity, minimum billable duration, or flat fees.

Classify line items:

- **Fixed costs per period:** idle cluster baseline, licenses, base instances, standby capacity.
- **Load-variable costs:** I/O requests, bytes scanned, egress, read/write units, log ingestion, autoscaled compute.
- **Time-retained storage costs:** state, checkpoints, backups, objects, indexes, and replicas.
- **Indirect operational costs:** observability, alerting, support, administration, engineering, and incident response where in scope.

Use **actual regional unit prices, service tiers, and billing terms** for real budgets. Currency conversion, free tiers, committed-use discounts, reserved capacity, autoscale minimums, taxes, and discounts must be explicit in the model so estimates are not confused with invoices.

### Allocated Cost vs. Actual Measured Usage

```text
Allocated/billable resources != measured resource usage
```

For instance, a container provisioned with 4 vCPUs and 8 GiB RAM for 2 hours might average 20% CPU usage. Allocation-based billing still charges 8 vCPU-hours and 16 GiB-hours even though actual CPU work corresponds to ~1.6 core-hours. Measured CPU metrics reveal optimization headroom, yet they do not shrink your bill until allocated resources are actually reduced.

## 7. Example: Monthly Budget Calculation per GB

**Hypothetical scenario**, not market pricing: a pipeline processes **200 GB input/day** and produces **60 GB output/day**. It runs 30 days/month; staging retains inputs for 7 days; outputs are retained for 30 days. Compute bills by worker-hour; 30% of outputs cross a billed network egress link.

| Data / assumption | Value |
| --- | ---: |
| Input | 200 GB/day × 30 = **6,000 GB/month** |
| Output | 60 GB/day × 30 = 1,800 GB/month |
| Compute | 4 workers × 3 hours/day × 30 days |
| Assumed compute rate | 0.15 USD/worker-hour |
| Steady-state staging storage | 200 GB/day × 7 days = 1,400 GB |
| Steady-state output storage | 60 GB/day × 30 days = 1,800 GB |
| Assumed storage rate | 0.02 USD/GB-month |
| Billed egress | 60 GB/day × 30 × 30% = 540 GB |
| Assumed egress rate | 0.09 USD/GB |
| Observability | 12 USD/month |

Assuming the system is in **steady state with full retention**, with zero extra replicas, storage tiering, read/write request fees, database/broker charges, taxes, or minimums:

```text
Compute       = 4 × 3 × 30 × 0.15 = 54.00 USD
Storage       = (1,400 + 1,800) × 0.02 = 64.00 USD
Egress        = 540 × 0.09 = 48.60 USD
Observability = 12.00 USD
---------------------------------------
Total         = 178.60 USD / month

Cost / input GB = 178.60 / 6,000
                ≈ 0.02977 USD/GB
Cost / input TB = 178.60 / 6
                ≈ 29.77 USD/TB  (decimal TB)
```

This is a **partial estimate**, useful for learning unit attribution and comparing scenarios. If output retention is 30 days and the pipeline just launched, month-1 average stored GB is lower than steady state. If inputs or outputs replicate across three copies, storage climbs. If brokers, DBs, or object stores bill per request, these lines alone understate total cost.

Above all: reports must state **what is included, what is excluded, which unit rates apply, and which retention state is modeled**.

## 8. Load Changes: Costs Do Not Always Scale Linearly

Doubling input from 200 to 400 GB/day does not mean every cost line doubles cleanly.

| Cost item | Likely scaling behavior | Why? |
| --- | --- | --- |
| Input reads / requests | Near 2x or disproportionate | More small files, request overhead, codecs |
| Processing CPU | Depends on records, schema, algorithm, cache | Parsing is linear; sorting/joining/grouping can grow faster |
| State/heap | Can grow non-linearly | Distinct keys, windows, and hot keys shift |
| Provisioned compute | May stay flat then step up | Worker tiers/autoscaling grow in discrete steps |
| Staging storage | Roughly proportional to input × retention if unchanged | Compression, dedup, and replication can shift |
| Output/egress | Depends on filter rate and aggregation | Input doubles while output may barely move |
| Database/broker | Can hit quotas, forcing tier upgrades | Connections, IOPS, partitions, read/write units |
| Logging/observability | Grows with emitted events/traces | Sampling and retention govern volume |

Suppose new data has 90% duplicate keys: aggregation collapses into fewer groups, yet creates a **hot key** saturating one partition. Conversely, 10x more distinct keys can spike memory/state and checkpoints sharply even if raw input bytes rise only 20%.

Therefore benchmark across **multiple load levels and data distributions** rather than extrapolating one `USD/GB` number from one small file to every workload.

## 9. Batch and Streaming Have Different Cost Structures

Batch can concentrate work into a short run and shut workers down. Streaming typically keeps workers and state running continuously for low latency.

Hypothetical example at identical 0.15 USD/worker-hour:

| Illustrative setup | Billable time | 30-day compute cost |
| --- | --- | ---: |
| Batch: 4 workers × 3 hours/day | 360 worker-hours | 54 USD |
| Streaming: 2 workers × 24 hours/day | 1,440 worker-hours | 216 USD |

**Do not conclude batch is always four times cheaper:** the table counts compute only, without proving equivalence in processed completeness, SLAs, state volumes, failures/retries, or peak capacity. Streaming can avoid full re-scans, emit fast results, cut batch staging, and update incrementally. Batch can add scheduler, startup, checkpoint, cold-cache, and staleness costs.

Compare on **matching useful datasets and quality standards**:

- Allowed staleness (data freshness/SLO) and batch deadlines.
- Equivalence of outputs after normalization, filtering, joins, grouping, and aggregation.
- Idle baseline resources, repeated work, scan amplification, and state size.
- Costs of replays, late events, schema evolution, and failure recovery.
- Broker, database, checkpoint, object storage, egress, and monitoring charges.

If results are required within 2 seconds, a nightly batch fails requirements regardless of low `cost_per_GB`. Cost optimization only matters within **the set of architectures meeting business constraints**.

## 10. Memory, Java Collections, the Stream API, and State

In Java, file size does not equal memory footprint. A 100-byte compressed record can inflate into many objects: `String`, `List`, `Map.Entry`, and metadata. `Collectors.groupingBy` can hold huge group counts; `Collectors.toList()` can retain entire intermediate collections.

Common design mistakes inflating cost:

1. Loading an entire file into a `List` and filtering only after joining, tying RAM usage to full input size.
2. Nested-loop joins causing quadratic comparisons on large datasets; indexing/hashing the smaller side or delegating joins to appropriate engines/storage works better.
3. `parallelStream()` creating tasks, allocations, and memory/CPU contention without speeding up blocking-I/O joins, small inputs, or poor collectors.
4. Creating multiple intermediate collections via `map().toList()`, `filter().toList()`, and `groupingBy()`, inflating peak heap and GC pauses.
5. Retaining unbounded streaming state without TTLs or checkpointing too frequently, growing storage and restore times with key count.

Example processing large chains:

```java
// Each toList() allocates an intermediate collection.
var normalized = records.stream().map(this::normalize).toList();
var valid = normalized.stream().filter(this::isValid).toList();
var totals = valid.stream()
        .collect(Collectors.groupingBy(
                Record::region,
                Collectors.summingLong(Record::amountCents)));
```

Depending on transform semantics and side-effect safety, fuse operations:

```java
var totals = records.stream()
        .map(this::normalize)
        .filter(this::isValid)
        .collect(Collectors.groupingBy(
                Record::region,
                Collectors.summingLong(Record::amountCents)));
```

The second version avoids intermediate lists, yet **still retains all groups** in the collector. `records` is also already a collection in RAM; for very large sources, prefer chunked reading, streaming readers, incremental aggregation, or distributed engines. Never assume stream fusion optimizes away bottlenecks without measuring.

When estimating memory, track peak resident set size (RSS), used heap, GC overhead, off-heap/direct buffers, retained state, and container limits. RAM often bills by **provisioned memory × duration**, so reducing peak memory only cuts bills once container sizes actually shrink.

## 11. Java 17 Example: Measuring Input Bytes, CPU, and Processing Output

This illustrative program reads a UTF-8 file formatted as `region,amountCents`, where valid rows carry a region and non-negative amount. It sums amounts per region using `HashMap`, counts input/accepted/rejected rows, measures wall time and **current-thread** CPU time (when supported by the JVM), and takes two heap snapshots.

The code **observes a single run**; it does not compute dollar bills itself. Unit prices for CPU, RAM, or instances apply only after matching real billing models.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

public class ResourceCostProbe {
    private static long usedHeap() {
        Runtime runtime = Runtime.getRuntime();
        return runtime.totalMemory() - runtime.freeMemory();
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException("Usage: java ResourceCostProbe <csv-file>");
        }

        Path input = Path.of(args[0]);
        long sourceBytes = Files.size(input);
        long inputRows = 0;
        long acceptedRows = 0;
        long rejectedRows = 0;
        Map<String, Long> totals = new HashMap<>();

        ThreadMXBean mx = ManagementFactory.getThreadMXBean();
        boolean canMeasureCpu = mx.isCurrentThreadCpuTimeSupported()
                && mx.isThreadCpuTimeEnabled();
        long startCpu = canMeasureCpu ? mx.getCurrentThreadCpuTime() : -1;
        long heapBefore = usedHeap();
        long startWall = System.nanoTime();

        try (BufferedReader reader =
                     Files.newBufferedReader(input, StandardCharsets.UTF_8)) {
            String line;
            while ((line = reader.readLine()) != null) {
                inputRows++;
                String[] cells = line.split(",", -1);
                if (cells.length != 2 || cells[0].isBlank()) {
                    rejectedRows++;
                    continue;
                }

                try {
                    String region = cells[0].strip();
                    long cents = Long.parseLong(cells[1].strip());
                    if (cents < 0) {
                        rejectedRows++;
                        continue;
                    }
                    totals.merge(region, cents, Math::addExact);
                    acceptedRows++;
                } catch (NumberFormatException ex) {
                    rejectedRows++;
                }
            }
        }

        long elapsedNanos = System.nanoTime() - startWall;
        long elapsedCpu = canMeasureCpu
                ? mx.getCurrentThreadCpuTime() - startCpu : -1;
        long heapAfter = usedHeap();
        double wallSeconds = elapsedNanos / 1_000_000_000.0;

        System.out.printf(Locale.ROOT,
                "input_bytes=%d input_rows=%d accepted=%d rejected=%d%n",
                sourceBytes, inputRows, acceptedRows, rejectedRows);
        System.out.printf(Locale.ROOT,
                "groups=%d elapsed_seconds=%.6f throughput_rows_per_sec=%.2f%n",
                totals.size(), wallSeconds,
                wallSeconds > 0 ? inputRows / wallSeconds : Double.NaN);
        System.out.printf(Locale.ROOT,
                "cpu_seconds=%s heap_before_bytes=%d heap_after_bytes=%d%n",
                elapsedCpu >= 0
                        ? String.format(Locale.ROOT, "%.6f",
                                elapsedCpu / 1_000_000_000.0) : "unsupported",
                heapBefore, heapAfter);

        // Accounting reconciliation matters more than isolated timings.
        if (inputRows != acceptedRows + rejectedRows) {
            throw new IllegalStateException("Input accounting mismatch");
        }
        System.out.println("Aggregated regions: " + totals);
    }
}
```

Example `sample.csv`:

```csv
NORTH,100
SOUTH,200
NORTH,50
UNKNOWN,not-a-number
```

Business results are `NORTH=150`, `SOUTH=200`, 4 rows read, 3 accepted, and 1 rejected. CPU and memory numbers vary by JDK, OS, hardware, and JVM optimizations; they do **not** need to match fixed values.

Intentional limitations of the snippet:

- `Files.size` is physical file size, not parsed in-memory object bytes; compressed files differ further.
- `BufferedReader.readLine` and `totals.merge` run single-threaded; CPU timing captures only **the current thread**, excluding other threads/workers. JVMs may also disable thread CPU timing.
- `heapAfter - heapBefore` is just the **difference between two snapshots**, not peak heap, allocation rate, or memory billing. Measuring peaks/GC/allocations requires proper JVM and infrastructure tooling.
- Excludes JVM startup, `Files.size`, output sinks, logging, network, storage, brokers, checkpoints, and shared infra overhead.
- CSV parsing illustrates only two simple columns; real CSVs with quoted fields, escaped delimiters, or complex schemas require robust parsers.
- `Math.addExact` intentionally fails on monetary overflow; never "optimize" by dropping overflow checks and corrupting totals.

To map measurements to real billing, combine CPU/heap stats with **allocated resource-hours** from process/container metrics, job metadata, and actual rate cards. Never multiply `elapsed_seconds` directly by vCPU-hour rates assuming that equals cost, because provisioned core counts and billing models determine invoices.

## 12. Standardizing Measurements into Comparable Metrics

Once boundaries and datasets are fixed, each benchmark should emit a structured summary:

| Metric | Formula or source | Meaning |
| --- | --- | --- |
| Input GB | Raw bytes read / 10^9 | Fixed input denominator |
| Accepted records | Count after validation/filter | Useful yield per contract |
| CPU-seconds/GB | Total job CPU-seconds / input GB | Compute intensity; not directly billed cost |
| Allocated vCPU-hours/GB | Allocated vCPUs × hours / input GB | Useful when billed by allocated compute |
| Allocated GB-hours/GB | Allocated RAM GB × hours / input GB | Billable memory intensity |
| Read + write GB/GB input | Classified read/write I/O bytes / input GB | I/O amplification; never mix source and temp bytes |
| Shuffle/network GB/GB | Bytes actually transferred / input GB | Distributed shuffle, cross-zone, or egress cost |
| State size GB | Total state/checkpoint bytes | Retention and restore footprint |
| Retry amplification | Total task attempts / useful attempts | Retry overhead; unify work units |
| Cost/GB input | Total attributed job/period cost / input GB | Data-normalized unit economics |
| Cost/million accepted | Total cost / (accepted records / 10^6) | Business-yield unit economics |
| p95/p99 latency, errors | Histograms and outcomes | Performance and quality constraints that must still hold |

In multi-stage pipelines, also record `stage_cpu_seconds`, `stage_input_bytes`, `stage_output_bytes`, `stage_error_total`, `stage_latency_seconds`, `join_fanout_ratio`, and `state_keys`. When comparing two runs, retain data profiles: record size, filter rate, key count, skew, join cardinality, and late-event rate.

Lower "CPU-seconds/GB" can result from a buggy filter dropping valid data. Always reconcile golden datasets, totals, counts, key sets, duplicates, rejects, and window outputs.

## 13. Retries, Replays, Backfills, and Amplification Costs

Costs can rise even while useful record output stays flat.

Suppose a source contains 1,000 GB of unique data, yet downstream errors force reprocessing 1,200 GB total in the period. Measured at the same boundary:

```text
Processing amplification = 1,200 / 1,000 = 1.20
Extra processing overhead relative to useful data = 20%
```

This 20% ratio **does not mean the invoice rises by exactly 20%**: retries may hit caches, emit extra logs, open new connections, trigger per-request charges, hold workers longer, or block other jobs. Measure CPU, I/O, network, attempts, queues, and billable usage separately.

In stateful streaming:

- Duplicate messages deduped before sink writes still consume receipt, deserialization, and state-lookup resources.
- Frequent checkpoints shrink post-crash replay volume yet raise normal I/O, storage, CPU, and latency overhead.
- Infrequent checkpoints trim steady-state overhead yet make recovery slow and replay heavy.
- Late events reopen/update windows, add sink writes, and extend state retention.
- Backfills sharing clusters with live streams can threaten SLOs and require separate budgets/allocations.

Choose checkpoint intervals and TTLs only after weighing **steady-state cost + expected recovery cost + data-loss/double-count risk**. Never compromise correctness just to shave minor I/O overhead.

## 14. Peak Loads and Headroom Change Effective Unit Prices

Capacity must absorb peaks and required degraded states. A pipeline averaging 2 GB/hour that bursts 50 GB in 10 minutes requires very different provisioning than a steady 2 GB/hour stream.

Measure:

```text
Capacity utilization = offered_load / sustainable_capacity

Headroom (by capacity)
    = (sustainable_capacity - expected_peak_load)
      / sustainable_capacity
```

Both numerator and denominator must share units (such as GB/hour or records/s), and `sustainable_capacity` must meet **SLOs, error budgets, and correctness**. High throughput achieved by dropping records is invalid capacity.

N-1 redundancy: with 3 equal workers running at 60% load, losing one worker shifts load onto 2 survivors at nearly 90% each—plus rebalance pauses, state restores, warm-up, and sink limits. "Idle worker" cost can thus be necessary SLA insurance rather than waste.

For autoscaling, monitor:

- Time from load detection → scaling decision → new workers actually processing.
- Startup/pod-boot costs, warm-up CPU/memory, and minimum provisioned baselines.
- Actual scaling ceiling when partition counts or hot keys cap parallelism.
- Added node costs, and whether bottlenecks simply move to databases/brokers.
- Queue/backlog behavior and p95/p99 recovery latency.

Evaluate **cost/GB across load tiers** alongside p99, error rates, and backlogs rather than quoting unit cost solely on an unloaded cluster.

## 15. Logging, Metrics, and Tracing Also Cost Money

Observability finds bottlenecks and data bugs, yet telemetry itself can consume substantial resources.

Illustrative metric set:

| Metric | Type | Purpose |
| --- | --- | --- |
| `data_processing_input_bytes_total` | Counter | Source bytes in by pipeline and source type |
| `data_processing_output_bytes_total` | Counter | Output bytes written after processing |
| `data_processing_records_total` | Counter | Record counts by stage and finite outcome |
| `data_processing_stage_duration_seconds` | Histogram | Stage latency for bottleneck analysis |
| `data_processing_state_bytes` | Gauge | Current retained state size |
| `data_processing_checkpoint_bytes_total` | Counter | Checkpoint bytes written over time |
| `data_processing_queue_depth` | Gauge | Backpressure/backlog depth |
| `data_processing_billed_resource_hours` | Counter or billing data | Resource-hours reconcilable with invoices |
| `data_processing_cost_estimate_usd` | Separate metric/table | Estimated cost per rate card and allocation |

These names are examples; adapt to your metric naming conventions. With Prometheus or similar tools, **never** put `eventId`, `orderId`, `customerId`, exact timestamps, or payloads in metric labels: cardinality scales with record count, exhausting observability RAM, network, and storage. Use bounded labels like `job_type`, `stage`, `outcome`, and `environment`.

Split cost reporting into:

1. **Compute processing fees:** compute/resource allocation.
2. **Data fees:** storage, requests, bandwidth, backups, state.
3. **Observability fees:** metric/log/trace ingestion, retention, and queries.
4. **Shared infrastructure:** transparent allocation rules across tenants/teams/jobs.

Never assume 1 GB of input produces a constant GB of logs: changing log levels, sampling, error stack traces, or duplicate retries can multiply log volume rapidly.

## 16. Attributing Costs by Job, Pipeline, and Team

Operational decisions require tying costs to **owners** and **units of work**. Maintain a daily/hourly attribution table:

| Field | Meaning |
| --- | --- |
| `pipelineId`, `jobId`, `runId` | Work identity linking to metrics and outputs |
| `environment`, `ownerTeam`, `serviceTier` | Cost allocation and SLA obligations |
| `startAt`, `endAt` | Allocation and execution interval |
| `sourceInputBytes`, `acceptedRecords`, `outputBytes` | Real volume and useful output |
| `allocatedCpuHours`, `allocatedMemoryGBHours` | Resource-hours under allocation-based billing |
| `cpuTimeSeconds`, `peakRssBytes` | Actual efficiency metrics, analytical when not billing basis |
| `storageGBMonth`, `ioRequests`, `egressGB` | Data-related cost drivers |
| `retries`, `errors`, `backfillBytes` | Overhead and anomaly breakdown |
| `pricingVersion`, `currency` | Rate card used for estimates; aids reconciliation |
| `estimatedCost`, `actualAllocatedCost` | Variance between model and invoice-allocated spend |

When multiple pipelines share a cluster, never multiply each job's runtime by the whole cluster invoice and sum them: you will double-count. Allocate proportionally by resource usage, reservations, provisioned duration, or agreed rules. Keep shared idle/baseline costs visible and explicitly allocated rather than omitting them from reports.

Reconcile periodically:

```text
Actual invoice
  ≈ costs allocated to pipelines
    + unallocated shared costs
    + other fees / taxes / adjustments
```

Large variances often trace to regional pricing, reservations, minimum billing durations, cross-AZ transfers, storage replicas, egress, queries, log retention, or missing telemetry. Always surface the variance to refine the model.

## 17. Designing Verifiable Cost-Optimization Experiments

Follow a repeatable procedure:

1. **Capture baseline:** identical commit, JDK, framework/connectors, JVM/GC flags, instance/container shapes, resource requests/limits, data volume, and data structure.
2. **Fix measurement window:** e.g., a normal day + a peak window + a backfill. Document warm-up phases, cache states, and runtimes.
3. **Measure input data:** GB, records, schema, cardinality, skew, join fan-out, late events, duplicates, and filter rates.
4. **Measure resources and bills:** allocated/billable worker-hours, CPU time, peak RSS, state/checkpoints, storage, I/O, network, broker/DB, observability.
5. **Reconcile outputs:** counts, totals, key sets, versions, windows, replays, and contractually rejected records.
6. **Apply one controlled change:** early filtering, eliminating intermediate lists, tuning batch sizes, fixing join indexes, repartitioning, optimizing serializers, or adjusting retention.
7. **Rerun on identical dataset and profile:** compare cost/GB, p95/p99, throughput, errors, and freshness; test peak load whenever concurrency/state changes.
8. **Project financial impact:** extrapolate monthly savings by volume, verify pricing tiers and fixed floors, then reconcile actual invoices post-rollout.

### Hypothetical Example of Early-Filter Optimization

Both variants read 100 GB of data. Variant A sends all data across a remote join before filtering; Variant B filters 80% of records **before** network transfer, assuming filtering early obeys contractual semantics.

If byte sizes scale proportionately, data hitting the join/network drops from 100 GB to roughly 20 GB. Yet **do not assume total cost drops 80%**: 100 GB still reads from source; filter CPU remains; fixed workers, DB tiers, and storage may stay unchanged. Measure actual network bytes, join calls, CPU, business outputs, and billable charges before concluding.

## 18. Scenario Check: Attribution and Choosing an Optimization

A batch pipeline processes **500 GB input/day** for 30 days. Filtering leaves 200 GB/day; a join expands intermediate data to 300 GB/day; aggregated output is 20 GB/day. Two options exist:

- **Option A:** 8 workers × 2 hours/day at an assumed rate of 0.20 USD/worker-hour; retain outputs 30 days at 0.025 USD/GB-month.
- **Option B:** 4 workers × 3 hours/day at the same rate; all else equal. Benchmarks show both produce accurate outputs and meet the batch deadline.

Ignoring shared fees and source ingress fees, assuming steady-state 30-day output retention:

```text
Input/month = 500 × 30 = 15,000 GB = 15 TB
Output stored = 20 × 30 = 600 GB

Compute A = 8 × 2 × 30 × 0.20 = 96 USD/month
Compute B = 4 × 3 × 30 × 0.20 = 72 USD/month
Storage output = 600 × 0.025 = 15 USD/month

Partial cost A = 111 USD/month
Partial cost B =  87 USD/month

Partial cost/input TB A = 111 / 15 = 7.40 USD/TB
Partial cost/input TB B =  87 / 15 = 5.80 USD/TB
```

With other resources and fees equal, B saves 24 USD/month within this scope. Yet if B misses the deadline when volume doubles or one worker fails, revisit the choice.

**Practice questions:**

1. Why should 300 GB post-join not be used as the input denominator of `cost_per_input_GB`?
2. If outputs are stored with 2 extra replicas, how does storage cost change in this model?
3. If Option B incurs an extra 100 GB/day of egress due to a remote join at an assumed 0.09 USD/GB, how much does monthly cost rise?
4. If 10% of records require retries, does compute cost necessarily rise by exactly 10%?
5. When switching from batch to streaming, which cost items and SLOs must be re-measured?
6. If sink p99 rises, duplicates go undetected, and aggregated totals turn wrong, is Option B acceptable because it costs less?

**Reference check:** 300 GB post-join is intermediate data, not source input. Storing 3 total copies (primary + 2 replicas) at equal rates/retention triples output storage in the example from 15 to 45 USD/month. Extra egress adds 100 × 30 × 0.09 = **270 USD/month**, outweighing compute savings. Retries increase attempts, yet dollar impact depends on provisioned resources, runtime, tiers, and I/O. Corrupting data or missing deadlines disqualifies an option regardless of lower price.

## 19. Operations and Budget Reporting Checklist

Before using measurements to make deployment decisions, verify:

- [ ] Full cost boundaries: compute, RAM, storage, I/O, network, brokers/DBs, logs/metrics/traces, and shared fees explicitly documented.
- [ ] Agreed on GB/TB vs. GiB/TiB, billing windows, retention, and reconciliation periods.
- [ ] Input GB, decoded bytes, stage bytes, output bytes, and stored GB are never conflated or double-counted.
- [ ] Workload profiles capture filter rates, record sizes, distinct keys, skew, join fan-out, state, and late/duplicate rates.
- [ ] Measured steady state, peaks, bursts, backfills/replays, and N-1 failures where required.
- [ ] Allocated/billable resources are clearly distinguished from measured usage metrics.
- [ ] Metrics cover CPU, GC, heap, off-heap, state, checkpoints, network, storage, queues, and sinks.
- [ ] Attribution includes `jobId`/`pipelineId`, `pricingVersion`, owner, currency, and shared-cost allocation rules.
- [ ] Correctness reconciled: record counts, totals, keys, join/window/duplicate behavior, rejections, and output commits.
- [ ] Evaluated cost/GB and cost/million alongside p95/p99, throughput, errors, and freshness under matching conditions.
- [ ] Distinguished cost estimates from actual invoices and documented unmeasured fee items.
- [ ] Established post-deployment cost-drift monitoring and rollback plans if quality degrades.

## 20. Takeaways

**Estimating resource costs from actual data volume** connects three sources of truth: **real data profiles**, **pipeline-wide resource consumption and fees**, and **business outputs plus target SLOs**. In **DATA_PROCESSING**, the same 1 GB of input can yield vastly different CPU, heap, state, shuffle, storage, and egress footprints depending on normalization, filtering, joins, grouping, windows, and retries. Measure across accurate boundaries, units, and billing periods; normalize to cost/GB or cost/million records; verify zero dropped or miscalculated data; and only then judge whether a change truly lowers the bill while maintaining capacity under load.
