# Measuring JVM Memory, Memory Pools, Threads, and Class Loaders

Micrometer provides built-in `MeterBinder` implementations to collect JVM state without manually writing a Gauge for each MXBean. The three primary binders in this lesson are `JvmMemoryMetrics`, `JvmThreadMetrics`, and `ClassLoaderMetrics`. They pull data from JVM management APIs such as `MemoryPoolMXBean`, `BufferPoolMXBean`, `ThreadMXBean`, and `ClassLoadingMXBean`, and then register meters into a `MeterRegistry`.

This group of metrics helps answer common operational questions:

- How much memory are the heap and non-heap areas currently using?
- Which pool is growing rapidly or approaching its limit?
- How much off-heap memory are direct buffers consuming?
- How many threads does the JVM currently have, and what states are they in?
- How are the counts of currently loaded classes and unloaded classes changing?

These measurements are snapshots of state or counters across the JVM lifecycle. They help detect trends and narrow down areas for investigation; when you need to find objects retaining memory, blocking threads, or retained classloaders, heap dumps, thread dumps, and JVM diagnostic tools are still required.

## 1. Available JVM Binders

Micrometer provides binders for JVM data sources:

~~~java
new ClassLoaderMetrics().bindTo(registry);
new JvmMemoryMetrics().bindTo(registry);
new JvmThreadMetrics().bindTo(registry);
~~~

These binders belong to the `io.micrometer.core.instrument.binder.jvm` package. Each binder registers a set of meters with stable names and tags:

| Binder | Primary Data Source | Metric Group |
|---|---|---|
| `JvmMemoryMetrics` | `MemoryPoolMXBean`, `BufferPoolMXBean` | Memory pool used, committed, and max; buffer count and capacity |
| `JvmThreadMetrics` | `ThreadMXBean` | Live, daemon, peak, started, and thread counts by state |
| `ClassLoaderMetrics` | `ClassLoadingMXBean` | Currently loaded class count and total unloaded class count |

These are `MeterBinder` instances, not standalone schedulers. Once bound, the registry reads the Gauge values when scraping or exporting metrics. Cumulative values such as total started threads or unloaded classes are represented using meters with counter semantics.

## 2. Integration in Spring Boot and Standalone Micrometer

### Spring Boot Actuator

With Spring Boot Actuator, JVM metrics are auto-configured using Micrometer core classes. Meters are registered under the `jvm.` namespace; applications typically do not need to recreate these three binders manually.

Common dependency:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
~~~

When you add a registry exporter such as Prometheus, Spring Boot configures the corresponding registry based on the dependencies on the runtime classpath. The JVM binders are auto-configured with the application-managed registry.

If the application already uses Spring Boot auto-configuration, do not manually register additional `new JvmMemoryMetrics()`, `new JvmThreadMetrics()`, or `new ClassLoaderMetrics()` instances just to get the same meters. Duplicate registration can produce confusing configurations or conflicts when meters with the same name and tags are created from multiple places.

### Standalone Micrometer

For Java applications without Spring Boot, bind explicitly to the registry:

~~~java
MeterRegistry registry = new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);

new JvmMemoryMetrics().bindTo(registry);
new JvmThreadMetrics().bindTo(registry);
new ClassLoaderMetrics().bindTo(registry);
~~~

This snippet requires the specific registry dependency and `micrometer-core`. In a standalone application, the application is responsible for managing the registry lifecycle and closing any required resources on shutdown.

## 3. JVM Memory: used, committed, and max

`JvmMemoryMetrics` iterates through the `MemoryPoolMXBean` instances exposed by the JVM and registers three primary Gauges:

| Meter | Meaning | Unit |
|---|---|---|
| `jvm.memory.used` | Bytes currently used in the memory pool | bytes |
| `jvm.memory.committed` | Bytes the JVM has committed and guaranteed available to the pool | bytes |
| `jvm.memory.max` | Maximum limit the pool can use if defined by the JVM | bytes |

Each meter uses two common tags:

- `area`: `heap` or `nonheap`.
- `id`: the memory pool name provided by the JVM, such as `G1 Eden Space`, `G1 Old Gen`, `Metaspace`, or `CodeHeap 'profiled nmethods'`.

Example time series:

~~~text
jvm.memory.used{area="heap",id="G1 Old Gen"} 734003200
jvm.memory.committed{area="heap",id="G1 Old Gen"} 1073741824
jvm.memory.max{area="heap",id="G1 Old Gen"} 2147483648
~~~

The values above are illustrative examples only. Pool names, pool counts, and limits depend on the JVM, garbage collector, and runtime configuration.

### Used

`used` is the portion of memory currently in use by the pool. This value fluctuates as the application allocates objects and as the garbage collector reclaims unreferenced objects.

The heap typically has pools corresponding to generations or allocation regions:

- Eden: where most new objects are allocated.
- Survivor: where objects surviving several collection cycles are kept.
- Old generation: where longer-lived objects are stored.

Pool names and partitioning vary by garbage collector. ZGC, Shenandoah, G1, and other collectors do not necessarily use the same pool names or structures.

Non-heap typically includes areas such as:

- Metaspace: class metadata.
- Compressed Class Space: compressed class metadata on certain JVM configurations.
- Code Cache: machine code generated by the JIT compiler.

Do not merge non-heap with heap during analysis. An application can still have plenty of free heap while running into Metaspace, Code Cache, or native memory issues.

### Committed

`committed` is the amount of memory the JVM has committed for the pool to use. It is not the space currently occupied by objects. The JVM may commit additional memory or release memory back depending on the collector and configuration.

If `used` rises while `committed` also rises, the JVM is expanding the committed memory region to satisfy allocations. If `used` stays close to `committed` over an extended period, allocation pressure may be increasing, though GC behavior and the max limit must also be examined.

### Max

`max` is the pool limit if the JVM can determine one. Some pools have no defined limit; in that case, the value may be `-1`. Do not interpret `-1` as negative memory or treat it as a valid threshold for percentage calculations.

When calculating utilization ratios, use only positive and meaningful denominators. For the heap, summing by `area=heap` is usually useful if all pools have a defined max. For non-heap, inspect each pool individually because some pools may not have a max.

## 4. Distinguishing Heap, Non-Heap, and Native Memory

The heap is the main region holding Java objects. Non-heap holds runtime-managed areas such as Metaspace and Code Cache. However, together they do not represent the entire memory of the process.

A Java application may also use:

- Direct NIO buffers.
- Thread stacks.
- Native memory from JNI or third-party libraries.
- Internal memory of the JVM and garbage collector.
- Memory-mapped files.

Therefore, you should not conclude that total process RSS equals heap used plus non-heap used. These measurements have different scopes.

## 5. Buffer Pools: direct and mapped

Within the same `JvmMemoryMetrics`, Micrometer also iterates over `BufferPoolMXBean` instances and registers:

| Meter | Meaning | Unit |
|---|---|---|
| `jvm.buffer.count` | Number of buffers in the pool | buffers |
| `jvm.buffer.memory.used` | Memory the JVM is currently using for the buffer pool | bytes |
| `jvm.buffer.total.capacity` | Total capacity of the buffers | bytes |

The `id` tag typically distinguishes:

- `direct`: direct byte buffers, commonly used for I/O to reduce copying between heap and native I/O.
- `mapped`: memory-mapped buffers backed by file regions mapped into memory.

Direct buffers can consume native memory even while heap usage remains low. If `jvm.buffer.memory.used` grows steadily while `jvm.memory.used{area="heap"}` stays flat, investigate whether the application or a library is allocating too many direct buffers, retaining buffers too long, or using Netty/NIO in that manner.

Buffer meters only reflect the buffer pools exposed by the JVM through `BufferPoolMXBean`; they do not measure the entire native memory footprint of the process.

## 6. Reading Memory Meters via Spring Boot Actuator

The `metrics` endpoint can be used to inspect meter names and available tags. This endpoint must be exposed in configuration:

~~~properties
management.endpoints.web.exposure.include=health,metrics
~~~

Example query for the entire heap:

~~~text
GET /actuator/metrics/jvm.memory.used?tag=area:heap
~~~

Querying a single pool:

~~~text
GET /actuator/metrics/jvm.memory.used?tag=area:nonheap&tag=id:Metaspace
~~~

The name used in the Actuator endpoint is the Micrometer meter name, such as `jvm.memory.used`. Exporters may normalize the name differently; Prometheus typically replaces dots with underscores and appends a unit suffix such as `jvm_memory_used_bytes`.

The Actuator endpoint output aggregates measurements across meters matching the name and tags. If you filter only by `area=nonheap`, the value may be the sum across non-heap pools. Add `id` when you need to analyze a specific pool.

Do not expose diagnostic endpoints to the public internet without authentication and access control. The metrics endpoint can reveal operational details about the application.

## 7. Analyzing Heap Trends

A useful heap dashboard chart should display at least:

- Heap used.
- Heap committed.
- Heap max if a valid limit is defined.
- GC pauses or related GC metrics.

Example Prometheus query calculating heap utilization over the sum of positive max values:

~~~promql
sum(jvm_memory_used_bytes{area="heap"})
/
sum(jvm_memory_max_bytes{area="heap"} > 0)
~~~

Prometheus metric names depend on the registry's naming convention. This expression assumes the exporter has normalized `jvm.memory.used` and `jvm.memory.max` as shown above. If a pool's max is undefined, the `> 0` filter excludes those samples from the denominator.

An upward trend in `used` while the application is handling work is normal. What matters is the baseline after major GC cycles:

- If `used` drops significantly after GC and fluctuates around a stable baseline, that may be normal behavior.
- If the post-GC baseline climbs steadily across multiple cycles, the application may be retaining more objects over time.
- If `used` approaches `max` and GC becomes more frequent, the risk of allocation failures or `OutOfMemoryError` increases.

Do not conclude a memory leak from a single rise in heap used. Observe over a long enough window, inspect the post-GC baseline, workload, and heap dumps when needed.

## 8. Monitoring Pools and Metaspace

To inspect individual heap pools:

~~~promql
sum by (id) (jvm_memory_used_bytes{area="heap"})
~~~

To inspect individual non-heap pools:

~~~promql
sum by (id) (jvm_memory_used_bytes{area="nonheap"})
~~~

Metaspace growth can be related to loading additional classes, generating proxies, or creating new classloaders. However, the number of currently loaded classes does not map 1-to-1 to Metaspace size. Different classes require different amounts of metadata, and classloaders can keep classes alive longer than expected.

When investigating sustained Metaspace growth, combine:

- `jvm.memory.used{id="Metaspace"}`.
- `jvm.memory.committed{id="Metaspace"}`.
- `jvm.classes.loaded`.
- `jvm.classes.unloaded`.

If loaded classes climb continuously while unloaded classes barely move, it is a signal for further investigation rather than standalone proof of a classloader leak. Check classloader counts, plugin reloads, hot deployments, and heap dumps to identify which classloaders are still referenced.

## 9. JVM Thread Metrics

`JvmThreadMetrics` reads data from `ThreadMXBean` and registers the main meters:

| Meter | Type | Meaning |
|---|---|---|
| `jvm.threads.live` | Gauge | Currently live threads, including daemon and non-daemon |
| `jvm.threads.daemon` | Gauge | Currently live daemon threads |
| `jvm.threads.peak` | Gauge | Peak live thread count since JVM startup or peak reset |
| `jvm.threads.started` | FunctionCounter | Total number of threads started since the JVM began |
| `jvm.threads.states` | Gauge | Number of threads in each state, tagged with `state` |

These meters typically do not include tags per individual thread. They aggregate across the entire JVM to avoid creating one time series per thread.

### Live, daemon, and peak

`jvm.threads.live` reflects the number of currently existing threads. A high count does not automatically mean an error: a server may have thread pools, schedulers, drivers, and worker threads.

`jvm.threads.daemon` is a subset of live threads. Daemon threads do not prevent the JVM from exiting once all non-daemon threads finish; however, daemon threads can still consume CPU, stack memory, and other resources.

`jvm.threads.peak` is the highest thread count since JVM startup or since the last peak reset. Consequently, peak can remain unchanged even after the live count drops.

`jvm.threads.started` is a cumulative counter. Thread creation rate can be observed with `rate()` in a Prometheus-compatible backend:

~~~promql
rate(jvm_threads_started_threads_total[5m])
~~~

If the thread creation rate is unusually high, check for unbounded thread creation, repeatedly instantiating executors, or thread pools not being reused.

## 10. Thread States

`jvm.threads.states` registers a Gauge for each `Thread.State` value, with the `state` tag. Java thread states include:

| State | Operational Meaning |
|---|---|
| `new` | Thread has been created but has not started running |
| `runnable` | Thread is executing or ready to be scheduled on a CPU |
| `blocked` | Thread is waiting for a monitor lock to enter or re-enter a synchronized block |
| `waiting` | Thread is waiting indefinitely for a condition or signal |
| `timed-waiting` | Thread is waiting for up to a specified period of time |
| `terminated` | Thread has finished executing |

Example query for thread counts by state:

~~~promql
sum by (state) (jvm_threads_states_threads)
~~~

The Prometheus name in this example is the normalized form of the `jvm.threads.states` meter.

Interpretation requires context:

- Many `blocked` threads may indicate monitor contention or long critical sections.
- Many `waiting` threads may simply be workers waiting on a queue, condition, or I/O; this state is not inherently an error.
- Many `timed-waiting` threads may come from sleeps, timeouts, or schedulers.
- Many `runnable` threads alongside high CPU can indicate CPU contention or compute-heavy workloads.

Thread states are snapshots at sampling time. They do not provide stack traces or reveal which lock a thread is waiting on. When anomalies appear, take a thread dump to identify call stacks, lock owners, and waiting chains.

## 11. Thread Deadlocks and Virtual Threads

Micrometer also has `JvmThreadDeadlockMetrics` to track deadlocked thread counts. This is a separate binder; do not assume that registering `JvmThreadMetrics` automatically produces deadlock metrics in every setup.

For Java 21 and later, Micrometer provides the `micrometer-java21` module and the `VirtualThreadMetrics` binder:

~~~java
new VirtualThreadMetrics().bindTo(registry);
~~~

This binder tracks the duration and count of virtual thread pinning events, as well as failures when starting or unparking virtual threads. On Java 24 and later, if the JVM exposes `jdk.management.VirtualThreadSchedulerMXBean`, additional metrics may be available for parallelism, pool size, and mounted or queued virtual threads.

`jvm.threads.live` from `ThreadMXBean` should not be used as the count of active virtual threads in an application. Use the corresponding virtual thread binder when you need visibility into virtual threads, and verify which metrics are supported by the running JDK.

## 12. Class Loader Metrics

`ClassLoaderMetrics` reads data from `ClassLoadingMXBean` and provides two perspectives:

| Meter | Semantics | Meaning |
|---|---|---|
| `jvm.classes.loaded` | Gauge | Number of classes currently loaded in the JVM |
| `jvm.classes.unloaded` | FunctionCounter | Total number of classes unloaded since JVM startup |

`jvm.classes.loaded` can increase as the application loads new classes and decrease when classes are unloaded. `jvm.classes.unloaded` is a cumulative total, not the number of classes being unloaded at the instant of sampling.

The unload rate can be observed with:

~~~promql
rate(jvm_classes_unloaded_classes_total[5m])
~~~

The Prometheus name may differ depending on the registry and naming convention. Inspect the scrape output to confirm the actual metric name.

`ClassLoaderMetrics` collects aggregate JVM statistics through `ClassLoadingMXBean` and does not create meters per class or per classloader. To determine which classloader is retaining classes, use JVM diagnostic tools or heap dump analysis.

## 13. Reading Class Loading Signals Together with Metaspace

Several patterns can help guide investigation:

| Observation | Follow-Up Question |
|---|---|
| Loaded classes rise during startup then stabilize | This may be normal warm-up behavior |
| Loaded classes keep growing after every plugin reload | Are old classloaders being released? |
| Metaspace used grows while loaded class count stays flat | Which metadata, proxies, or classloaders are holding that region? |
| Unloaded class counter rises after a module stops | Unloading is occurring; inspect the long-term trend |
| Loaded count and Metaspace rise together over hours | There may be dynamic class loading or retained classloader references |

Never use a single metric to assert a classloader leak. The current class count can stay stable while Metaspace still grows due to metadata or distinct classloaders. Combine class count, unload count, Metaspace, and heap dumps.

## 14. Dashboards and Prometheus Queries

A foundational dashboard can be organized into three rows.

**Memory**

~~~promql
sum by (area) (jvm_memory_used_bytes)
~~~

~~~promql
sum by (id) (jvm_memory_used_bytes{area="heap"})
~~~

~~~promql
sum by (id) (jvm_buffer_memory_used_bytes)
~~~

**Threads**

~~~promql
jvm_threads_live_threads
~~~

~~~promql
sum by (state) (jvm_threads_states_threads)
~~~

~~~promql
rate(jvm_threads_started_threads_total[5m])
~~~

**Class loading**

~~~promql
jvm_classes_loaded_classes
~~~

~~~promql
rate(jvm_classes_unloaded_classes_total[5m])
~~~

These are common names under the Prometheus naming convention. If you use a different registry or convention, inspect the actual metric names and tags. Do not copy normalized Prometheus names into Actuator selectors; Actuator uses dotted Micrometer names.

## 15. Customizing Binders and Tags

JVM binders allow adding common tags or customizing conventions depending on the Micrometer version. For instance, some versions provide builders for `JvmMemoryMetrics`, `JvmThreadMetrics`, and `ClassLoaderMetrics`; newer convention APIs may change across versions.

If you only need to add tags to a binder, use the constructor or builder supported by your version:

~~~java
Iterable<Tag> commonTags = Tags.of(
        "application", "catalog-service",
        "environment", "production"
);

new JvmMemoryMetrics(commonTags).bindTo(registry);
new JvmThreadMetrics(commonTags).bindTo(registry);
new ClassLoaderMetrics(commonTags).bindTo(registry);
~~~

This snippet uses the constructor accepting `Iterable<Tag>`, which is available in Micrometer versions supporting that API. Check the Javadoc for your project's version before using newer builders or conventions.

Do not add tags such as thread ID, class name, classloader identity, or request ID. Those tags can create very high cardinality and are unsuitable for aggregated JVM metrics.

## 16. Collection Cost and Platform Limitations

Binders read MXBeans when the registry samples them. Most measurements are simple Gauges, but counting threads by state may require iterating the thread list and retrieving `ThreadInfo`. Applications with very large thread counts should evaluate scrape frequency and actual overhead.

Some measurements only exist if the JVM or operating system provides the corresponding MXBean. Pool names, buffer pools, and thread counts also differ across environments. Therefore:

- Do not hard-code pool lists for a single garbage collector.
- Do not assume every JVM exposes the same buffer pools.
- Do not assume every platform supports all thread-management operations.
- Do not treat an absent meter as 0 if the binder or MXBean does not provide that meter.
- Use the same JDK version and collector configuration when comparing baselines across environments.

## 17. Testing Binders with SimpleMeterRegistry

In unit tests, you can bind the three binders to an in-memory registry and verify that meters are registered:

~~~java
class JvmBuiltInMetricsTest {
    @Test
    void registersMemoryThreadAndClassLoaderMeters() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        new JvmMemoryMetrics().bindTo(registry);
        new JvmThreadMetrics().bindTo(registry);
        new ClassLoaderMetrics().bindTo(registry);

        assertThat(registry.find("jvm.memory.used").gauges()).isNotEmpty();
        assertThat(registry.find("jvm.threads.live").gauge()).isNotNull();
        assertThat(registry.find("jvm.classes.loaded").gauge()).isNotNull();
    }
}
~~~

Specific values depend on the JVM running the test, so unit tests should verify that the meters exist and have valid environment-appropriate values rather than hard-coding heap sizes or thread counts.

For the class unload counter, tests should not expect a specific class to be unloaded during a short test run. Garbage collection and class unloading depend on the JVM, collector, classloader, and reference reachability. Testing meter type and data source presence is sufficient for binder unit tests.

If you need to verify Prometheus output, use `PrometheusMeterRegistry` and inspect the scrape text. Unit tests using `SimpleMeterRegistry` do not validate exporter naming conventions or output formats.

## 18. Common Mistakes

**Treating heap used as total process memory.** Heap does not include all non-heap and native memory. Monitor Metaspace, Code Cache, and buffer pools as well.

**Treating committed as used.** Committed is memory the JVM has committed for a pool to use; used is the portion currently occupied.

**Calculating percentages when max equals -1.** Some pools have no defined max. Exclude invalid samples from division and examine pools individually.

**Merging all pools and concluding which pool is under pressure.** Summing by area provides an overview; add the `id` tag to identify a specific pool.

**Treating direct buffers as heap.** Direct and mapped buffers are measured separately via `jvm.buffer.*`; they are not part of heap used.

**Treating every waiting thread as hung.** `waiting` and `timed-waiting` can be normal behavior for workers or schedulers. Use thread dumps to determine the cause.

**Using peak instead of live.** Peak holds the highest value since JVM startup or reset; live reflects the current thread count.

**Treating loaded class count as total classes ever loaded.** Loaded is the number of classes currently present; unloaded is the total number of classes already unloaded.

**Manually registering binders on top of Spring Boot.** JVM binders are already auto-configured in standard Actuator setups. Inspect the registry before binding manually.

**Comparing metrics across different JDKs or collectors without checking pools.** Pool names and memory management vary across runtimes; compare by meaning and tags rather than assuming identical pool lists.

## 19. Operational Checklist

When deploying built-in JVM metrics, verify:

- [ ] Spring Boot Actuator auto-configures JVM binders or the standalone application binds the three binders properly.
- [ ] No duplicate binders are registered alongside auto-configuration.
- [ ] Dashboards distinguish heap, non-heap, and buffer memory.
- [ ] Used, committed, and max are interpreted with their proper semantics.
- [ ] Undefined max values are handled separately.
- [ ] Memory pools are filtered by `area` and `id`.
- [ ] Thread dashboards display live, daemon, peak, and state.
- [ ] Abnormal thread states are investigated with thread dumps.
- [ ] Class loaded and class unloaded are treated as two distinct quantities.
- [ ] Metaspace is monitored alongside class loading when investigating classloaders.
- [ ] Actual meter names are verified via Actuator or scrape output.
- [ ] Collection frequency is appropriate for the JVM's pool and thread counts.

## 20. Conclusion

`JvmMemoryMetrics`, `JvmThreadMetrics`, and `ClassLoaderMetrics` provide a foundation for observing the JVM using built-in meters. The memory binder reports used, committed, and max per pool while also tracking buffer pools. The thread binder reports current, peak, daemon, total started threads, and distribution by state. The class loader binder reports currently loaded classes and total unloaded classes.

In Spring Boot Actuator, JVM metrics are typically auto-configured. In standalone Micrometer applications, bind the binders to the registry once. During analysis, preserve the exact semantics of each meter, filter by the `area`, `id`, and `state` tags, and correlate trends with GC, heap dumps, or thread dumps. These measurements help isolate memory, thread, and class-loading issues without writing manual instrumentation for every MXBean.

## References

- [Micrometer – JVM Metrics](https://docs.micrometer.io/micrometer/reference/reference/jvm.html)
- [Spring Boot – Metrics and JVM Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [OpenJDK – ManagementFactory](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ManagementFactory.html)
- [Java – MemoryPoolMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html)
- [Java – ThreadMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Java – ClassLoadingMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ClassLoadingMXBean.html)
