# Measuring Latency and Throughput with Realistic Data and Access Loads

The performance of a Spring Data KeyValue application cannot be evaluated by a single `findById` call over a few sample entities. Latency and throughput depend on keyspace size, object size, key distribution, read/write ratio, query selectivity, thread concurrency, and the adapter in use. A useful measurement must simulate data and load close to how the application actually operates.

In `SPRING_DATA_KEY_VALUE`, entities are mapped to keyspaces and accessed via `KeyValueTemplate` or repositories. With the Map adapter, data resides in process memory; ID lookups, property scans, sorting, and updates each have different costs. Benchmark results for the Map adapter also do not directly represent an adapter connected to an external store.

## 1. Two Metrics to Measure: Latency and Throughput

**Latency** is the time it takes for a single operation to complete. It can be measured in microseconds or milliseconds. Do not look only at the average; observe the latency distribution:

- **p50:** half of the operations complete in this time or faster.
- **p95:** 95% of operations complete in this time or faster.
- **p99:** 99% of operations complete in this time or faster.
- **Max:** the highest latency recorded during the measurement window; sensitive to outliers and run duration.

**Throughput** is the number of operations completed per unit of time, typically operations/second (ops/s) or requests/second (req/s). High throughput does not mean every request is fast: a system can process many requests per second while a subset of requests still experiences high p99 latency.

| Metric | Question Answered | How to Interpret |
|---|---|---|
| p50 latency | How fast is the typical experience? | Represents the middle of the distribution |
| p95 latency | How do the slower common requests behave? | Useful for SLOs covering most requests |
| p99 latency | Is there a tail latency problem? | Reveals GC pauses, contention, or background load |
| Throughput | How many operations per second does the system complete? | Compares processing capacity under the same workload |
| Error rate | How many operations fail? | Must not be ignored when throughput increases |
| Heap / allocation / GC | What are memory and garbage collection costs? | Explains rising latency under sustained load |

Do not compare two configurations by throughput alone if error rates, returned result counts, or workloads differ. Also avoid comparing p99 when sample size is too small; tail percentiles require enough operations to be meaningful.

## 2. Designing Realistic Data

Benchmarking with ten tiny entities typically measures only minimal baseline overhead. Test data should reflect characteristics that influence access paths:

| Data Characteristic | Questions to Ask |
|---|---|
| Entities per keyspace | Does the app typically hold 1 thousand, 100 thousand, or millions of entities? |
| Entity size | How many properties, how long are strings, how deep is object nesting? |
| Key distribution | Are keys accessed uniformly, or are there hot keys accessed frequently? |
| Property distribution | Are categories/statuses uniform, or do a few values dominate the data? |
| Query match rate | Does a query return 1 entity, 1% of the keyspace, or nearly the entire keyspace? |
| Read/write ratio | Is the workload 95% reads and 5% writes, or heavy on updates/deletes? |
| Data churn | Is data static, or continuously added, modified, and deleted? |
| Working set | Does the frequently accessed subset fit comfortably in heap? |

For example, if production frequently looks up products by category and each category holds roughly 5% of all products, a benchmark using a category with only one match will underestimate filtering and result-materialization costs. Similarly, if users frequently view a popular set of products, a uniform access distribution fails to model hot keys.

Prepare at least three dataset sizes: small for baseline checks, medium close to staging, and large near expected production scale. For each size, keep entity structure and property distributions consistent. Document how the data is generated so the same benchmark is reproducible.

## 3. Modeling the Access Load

Real workloads are usually a mix of operations. For example, a product management service might have the following workload:

| Operation Type | Example Share | Purpose |
|---|---:|---|
| Lookup by ID | 60% | Read a single entity with a known key |
| Find by category | 20% | Filter a group of entities by property |
| Update entity | 15% | Read/modify/save or overwrite an existing entity |
| Create/delete entity | 5% | Change keyspace size |

These percentages are only examples. Derive ratios from access logs, metrics, or real business behavior when available. Clearly define what counts as one operation: for instance, whether an "update" consists of one `findById`, mutating a property, and one `save`, or measures `save` alone.

For each query type, specify:

1. How are parameters distributed? Random, sequential, or concentrated on hot keys?
2. How many entities does the result typically contain?
3. Is there sorting, paging, or DTO mapping?
4. Is additional business processing performed after reading?
5. At what concurrency level do requests run?

Do not benchmark a single cheap operation in isolation and extrapolate that the entire endpoint has the same latency. An endpoint may include validation, mapping, serialization, logging, and other service calls.

## 4. Microbenchmarks vs. Load Tests

These two test types answer different questions:

| Test Type | Appropriate Tool | Answers |
|---|---|---|
| In-JVM microbenchmark | JMH | Cost of a single method/repository operation under controlled conditions |
| API-level load test | Gatling, k6, or equivalent | How the application handles real requests under concurrent load |
| Profiling | Java Flight Recorder (JFR), async-profiler | CPU, allocations, GC, and code hotspots |
| Runtime observation | Micrometer/Actuator and metrics systems | Behavior over time in a running environment |

JMH helps control warm-up, forks, and repeated measurements within the JVM. Load tests send requests through the HTTP server, thread pools, serialization, network, and application layers. Do not use JMH results as a substitute for endpoint load testing.

## 5. Preparing a Benchmark with JMH

Add JMH core and the annotation processor to the project's benchmark configuration. The annotation processor generates metadata so JMH can discover benchmark methods. Keep benchmarks in a separate source set or module so benchmark dependencies do not enter production artifacts.

A JMH setup typically needs:

```java
@BenchmarkMode(Mode.SampleTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
```

- `SampleTime` samples execution times to analyze latency distributions.
- `Throughput` measures completed operations per unit of time.
- `Warmup` gives the JVM time for class loading, JIT compilation, and stabilizing execution paths.
- `Measurement` defines the measurement iterations used for results.
- `Fork` runs separate JVM processes to reduce interference from JVM state left by other benchmarks.

These parameters are a starting point, not universally optimal values for every application. Run longer benchmarks when workloads involve GC or memory state that takes time to stabilize. For important results, repeat runs and report both JVM settings and test hardware.

## 6. Example Repository Benchmark on the Map Adapter

Suppose you have a `Product` entity with `@Id`, `category`, `name`, and `price`, along with a repository:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;
    private String category;
    private String name;
    private long price;

    protected Product() {
    }

    public Product(String id, String category, String name, long price) {
        this.id = id;
        this.category = category;
        this.name = name;
        this.price = price;
    }

    public String getId() { return id; }
    public String getCategory() { return category; }
    public String getName() { return name; }
    public long getPrice() { return price; }
}
```

```java
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    List<Product> findByCategory(String category);
}
```

Configure Map repositories in a benchmark configuration class:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.product.repository")
public class BenchmarkConfiguration {
}
```

The JMH benchmark initializes the Spring context and loads data once at `Level.Trial`, excluding seed time from each operation:

```java
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.TearDown;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.infra.Blackhole;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

@State(Scope.Benchmark)
@BenchmarkMode(Mode.SampleTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class ProductRepositoryBenchmark {

    @Param({"1000", "100000"})
    public int datasetSize;

    private AnnotationConfigApplicationContext context;
    private ProductRepository repository;

    @Setup(Level.Trial)
    public void setUp() {
        context = new AnnotationConfigApplicationContext(
                BenchmarkConfiguration.class
        );
        repository = context.getBean(ProductRepository.class);

        for (int i = 0; i < datasetSize; i++) {
            String category = "category-%02d".formatted(i % 20);
            repository.save(new Product(
                    "p-" + i,
                    category,
                    "Product " + i,
                    1000L + (i % 50000)
            ));
        }
    }

    @Benchmark
    public Product findById() {
        int index = ThreadLocalRandom.current().nextInt(datasetSize);
        return repository.findById("p-" + index).orElse(null);
    }

    @Benchmark
    public void findByCategory(Blackhole blackhole) {
        List<Product> matches = repository.findByCategory("category-03");
        matches.forEach(blackhole::consume);
    }

    @TearDown(Level.Trial)
    public void tearDown() {
        if (context != null) {
            context.close();
        }
    }
}
```

This example illustrates two read paths: ID lookup and filtering by category. `@State(Scope.Benchmark)` shares the repository and keyspace across benchmark threads in the same fork. `@Param` runs against two dataset sizes. JMH consumes the return value of `findById`; the list benchmark uses `Blackhole` to consume each element rather than merely building a collection and discarding its contents.

`ThreadLocalRandom` is called inside the measured region to simulate randomly chosen keys; key selection cost is therefore included in the measured latency. If you want to isolate repository cost further, pre-generate an ID trace in `@Setup` and walk the trace with a per-thread cursor. Either approach is fine as long as you document the access distribution being simulated.

The code uses `String.formatted`, which requires Java 15 or newer. On older Java versions, replace it with `String.format(Locale.ROOT, "category-%02d", i % 20)`. Ensure package scanning covers the repository interface and the benchmark runs in a module with the JMH annotation processor.

You can run separate latency and throughput measurements with the same benchmark class:

```text
java -jar target/benchmarks.jar ProductRepositoryBenchmark -t 1 -bm sample -tu us
java -jar target/benchmarks.jar ProductRepositoryBenchmark -t 8 -bm thrpt -tu s
```

The first command samples execution times in microseconds; the second measures throughput in operations/second with eight threads. Run additional `-t` levels in separate invocations while keeping dataset, forks, warm-up, and measurement identical for comparison.

This is a read benchmark over a preloaded dataset. When measuring writes, create a separate benchmark using unique IDs for inserts or pre-seeded IDs for updates. Do not let multiple threads mutate the same mutable object if your goal is to measure store cost; object contention alters the workload. Specify whether `save` is measuring insert, update, or upsert according to the adapter's semantics.

## 7. Warm-up, Forks, and Separating Setup from Measurement

A JVM benchmark can yield misleading results if measured from the very first call:

- Class loading and linking can occur on first execution.
- The JIT compiler may recompile code while the benchmark runs.
- Maps and entities may not yet be loaded or reach their real working set.
- GC may not appear during a short run yet dominate over longer runs.

Place Spring context initialization, data seeding, and test structure creation inside `@Setup(Level.Trial)`. Put only the operation under test inside `@Benchmark`. Do not re-seed the entire Map on every invocation unless production does so.

Separate forks reduce noise from profiling or preceding benchmarks. If a benchmark depends on dataset size, run each `@Param` value through its own warm-up and measurement cycles. Do not draw conclusions from a single fork when results vary significantly.

## 8. Measuring Concurrent Load and Contention

After a single-thread baseline, increase benchmark thread count incrementally, such as 1, 2, 4, 8, and 16. Observe:

- Does throughput scale nearly linearly with threads, or start saturating?
- At what concurrency level do p95/p99 latencies rise?
- Is CPU saturated, or are threads waiting on locks?
- How do allocation rate and GC pauses change?
- Do scan queries slow down concurrent ID lookups?

With the Map adapter, the Map type and how the adapter accesses it affect concurrency. `ConcurrentHashMap` supports concurrent Map operations, but that does not make multi-step sequences like `findById` → mutate entity → `save` atomic. Benchmarks must mirror the exact access pattern used by the service, including locks or synchronization if the application uses them.

When load-testing an API, define the load model:

- **Closed-loop:** a fixed number of virtual users send the next request after the previous one completes. Fits clients waiting for responses, but when the system slows down, the request arrival rate drops automatically.
- **Open-loop:** issues requests at a predetermined arrival rate. Useful for observing queueing and saturation when incoming demand does not slow down with processing speed.

Open-loop makes overload latency clearly visible; closed-loop can partially mask it due to coordinated omission. In reports, specify the model, virtual user count or arrival rate, ramp-up, steady-state duration, and cooldown.

## 9. Measuring Allocations, Heap, and Garbage Collection

The Map adapter holds entities on the JVM heap. For large keyspaces, memory consumption includes not only entity fields, but also object headers, references, Map nodes, `String` backing storage, collections, nested objects, and framework overhead.

Metrics to track:

| Metric | Meaning |
|---|---|
| Heap used / committed / max | Heap consumption and JVM limits |
| Allocation rate | Rate of new object creation over time |
| GC count / pause time | Frequency and duration of GC pauses |
| Old generation occupancy | Long-lived data retained on the heap |
| Object histogram | Object types consuming the most memory |
| CPU utilization | Whether CPU is the bottleneck |

Java Flight Recorder can record CPU, allocation, and GC profiles. Enable recording at application launch:

```text
-XX:StartFlightRecording=filename=keyvalue-benchmark.jfr,settings=profile,dumponexit=true
```

On JDK 17 and newer, GC logging can be enabled with:

```text
-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags
```

Do not inspect heap only right after seeding. Run the workload long enough to observe post-GC heap, continuous allocations, and behavior as data grows. A Map without eviction will keep entries until the application deletes them or the process terminates.

## 10. Measuring Percentile Latency in Load Tests

At the API level, collect histograms or distribution summaries rather than recording only average time. A report can look like:

| Scenario | p50 | p95 | p99 | Throughput | Error rate |
|---|---:|---:|---:|---:|---:|
| Get by ID | measured | measured | measured | actual req/s | % errors |
| Find by category | measured | measured | measured | actual req/s | % errors |
| Update product | measured | measured | measured | actual req/s | % errors |
| Mixed workload | measured | measured | measured | actual req/s | % errors |

Do not put hypothetical numbers into reports. Each row must come from the same measurement window with documented workload, dataset, and concurrency. If the API returns multiple entities, measure both query execution and response serialization; response size can dominate total latency.

If you only place timers around repository methods, the measurement reflects repository-layer time inside the JVM, excluding HTTP, network, and serialization. Tag metrics by layer to avoid invalid comparisons.

## 11. Isolating Layer Costs to Find Bottlenecks

An endpoint can spend time in multiple places. You can measure separately:

1. Call repository `findById` to measure proxy, mapping, and adapter overhead on the ID path.
2. Call a derived query like `findByCategory` to measure query creation/execution and filtering.
3. Use `KeyValueTemplate` directly to compare against the repository path when analyzing abstraction overhead.
4. Measure DTO mapping and serialization separately to see post-read costs.
5. Measure the full endpoint via load testing to observe real costs with HTTP and concurrency.

Do not strip out proxies or the framework in your primary benchmark if production uses repository proxies. Direct-adapter benchmarks are diagnostic measurements for isolating overhead, not representative of application behavior.

## 12. A Reproducible Benchmark Process

A reliable measurement process should follow these steps:

1. Define the question to answer: comparing adapters, comparing queries, finding max concurrency, or tracking heap.
2. Record JDK, Spring Boot, Spring Data, adapter versions, OS, CPU, RAM, and JVM flags.
3. Prepare datasets with realistic entity counts, object sizes, and property distributions.
4. Define workload mix, query selectivity, key hotness, and read/write ratios.
5. Separate seeding/setup from measurement; specify data state before each run.
6. Run warm-up, multiple measurement iterations, and multiple forks for JMH.
7. Measure latency percentiles, throughput, and error rates across concurrency levels.
8. Record heap, allocations, GC pauses, and CPU during the same load window.
9. Repeat in the same environment and compare identical workloads, not just request counts.
10. Save raw results, configuration, and benchmark code for reproducibility.

## 13. Common Measurement Pitfalls

**Measuring without warm-up.** Results are skewed by class loading and JIT compilation. Use proper warm-up and separate forks.

**Seeding data inside the benchmark method.** Data preparation time gets added to latency. Put seeding in setup, or measure seeding as its own scenario if it is a production workload.

**Dataset too small.** A Map of a few dozen elements cannot simulate heap, GC, or scan costs for a large keyspace. Run multiple dataset sizes.

**Measuring only `findById`.** Results do not reflect property queries, sorting, paging, updates, or mixed workloads. Measure each critical access path.

**Reporting only average latency.** Averages can hide p95/p99 spikes. Collect percentiles and error rates.

**Not consuming query results.** The benchmark may skip result processing that the real application performs. Consume or process all entities as in the real workload.

**Running everything on an already heavily loaded machine.** CPU, disk, and GC from other tasks add noise. Use an isolated environment and document run conditions.

**Comparing Map against an external adapter in a single test.** Map has no network or persistence I/O. Each adapter must be benchmarked on configurations and environments representative of real deployment.

**Increasing concurrency without documenting the load model.** JMH thread counts and load-test arrival rates generate load differently. Document the model and number of clients/threads.

## 14. Interpreting Results and Choosing Optimizations

Several symptoms help pinpoint bottlenecks:

| Observation | Potential Issue to Check |
|---|---|
| `findById` stays flat while `findByCategory` scales linearly with dataset | Property query is scanning many entities; consider an index or another adapter |
| Throughput stalls as threads increase, high CPU | CPU-bound, expensive predicates/mapping, or serialization |
| p99 spikes alongside GC pauses | High allocation rate or heap pressure |
| Heap grows continuously after each write batch | Entries are not deleted/evicted or objects remain referenced |
| Latency rises when multiple requests write concurrently | Contention, locks, Map structure, or concurrent operations |
| JMH looks fast but API load tests perform poorly | Bottleneck lies in HTTP, queues, serialization, thread pools, or other infrastructure |

If property queries are hot, consider secondary indexes or a store with query indexing. If heap is the hotspot, review object size, entry lifecycle, eviction, and capacity limits. If throughput saturates due to contention, inspect lock scope and the adapter's concurrency semantics. Re-benchmark every change using the same dataset and workload.

The Map adapter is well suited for learning, testing, and temporary in-JVM data. Measurements on Map help quantify mapping, query, and memory access costs in that setup; they do not prove the system meets durability, multi-instance sharing, or external-store performance requirements.

## 15. Benchmark Reporting Checklist

- [ ] Document adapter, JDK, Spring Data version, CPU, RAM, and JVM flags.
- [ ] Document entity counts and data sizes.
- [ ] Document key distribution, property distribution, query selectivity, and hot keys.
- [ ] Document read/write/delete ratios and the exact definition of each operation.
- [ ] Document warm-up, measurement duration, fork count, and concurrency.
- [ ] Report p50, p95, p99 latencies, throughput, and error rate.
- [ ] Track heap, allocation rate, GC pauses, and CPU.
- [ ] Separate setup/seeding from measured time unless production includes it.
- [ ] Archive raw results, benchmark sources, and execution commands for reproduction.
- [ ] State limitations clearly: in-memory Map does not directly represent other adapters/stores.

When data, load, and test environment faithfully mirror how the application operates, latency and throughput become meaningful to compare. Combining percentiles with throughput, error rates, and memory metrics reveals whether the bottleneck lies in queries, the adapter, contention, or garbage collection.
