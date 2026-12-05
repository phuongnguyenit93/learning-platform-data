# Evaluating Performance with Reproducible Measurements and Representative Data

## 1. One Fast Run Is Not Proof of Improvement

In the **Performance** chapter of **SPRING_DATA_COMMONS**, changes to repositories, derived queries, projections, or pagination must be evaluated with explainable and repeatable measurements.

A query can be fast on a few dozen records yet slow on data with rich relationships. One version may look faster because caches were warm, the fixture was smaller, or the request no longer returned all required data. Therefore, before concluding "optimization succeeded," prove two things:

1. Required functional behavior is preserved.
2. The performance difference appears under clearly defined measurement conditions.

Reproducible measurement does not mean every run must yield the exact same number. It means someone else can rebuild the data, workload, configuration, and aggregation method to test the same hypothesis within a reasonable variance range.

## 2. Ask Specific, Verifiable Questions

An overly broad question:

~~~text
Is this repository fast?
~~~

A measurable question:

~~~text
With the same data and workload, does switching Page<Entity> to Page<Projection>
reduce latency and allocations of the list API,
while returning the exact same content, order, and total count?
~~~

Here, the projection fetches only the fields needed for the API, while total-count metadata is preserved. You cannot drop `totalElements` and treat both versions as having the same contract if the client needs that information.

Other hypotheses you can formulate:

- A derived query filtering at the store reduces transferred data compared to filtering after `findAll`.
- Keyset improves deep-position continuation given a matching sort and index.
- A new converter increases CPU during result materialization.
- Shrinking window size lowers memory while increasing interaction count.
- A custom callback triggers additional queries.

Each hypothesis needs corresponding functional checks and observed metrics.

## 3. Identify Which Layer to Measure

| Layer | Appropriate Question | What Is Not Yet Covered |
| --- | --- | --- |
| Plain Java function | How much CPU/allocation does the converter or mapper cost? | Network, store, and transactions |
| Integration repository | What do the query, mapping, and driver cost? | Full serialization and HTTP request |
| Service/use case | How much does a sequence of repositories plus transaction cost? | Costs outside service boundaries |
| End-to-end API | What latency, errors, and throughput does the caller observe? | Internal root cause without traces |
| Batch/export job | How much data completes in how long, holding how much memory? | Interactive request experience if workloads differ |

A pure Java benchmark does not replace an integration benchmark against a real database. Conversely, an end-to-end API measurement involving many components does not always pinpoint which mapper needs fixing.

Multiple layers can be combined: use end-to-end measurements to confirm impact, then traces and profiling to explain the cause.

### Do Not Mistakenly Time Only Data-Source Construction

With `Stream` or reactive publishers, measure until data is actually consumed within the intended scope. Timing only `Stream` or `Mono`/`Flux` creation can omit store access altogether.

With proxy-managed transactions, determine whether the measurement includes commit. A timer inside the service method body may stop before the interceptor commits.

## 4. Write a Measurement Specification Before Running

A minimal specification should answer:

| Component | What to Define |
| --- | --- |
| Use case | Which endpoint or business operation? |
| Required output | Fields, ordering, total count, completeness, and consistency level |
| Versions compared | Specific baseline and candidate variant |
| Data | Generation method, seed, size, distribution, and relationships |
| Workload | Request mix, parameters, concurrency, or arrival rate |
| Caches | Which layers are preserved or reset? |
| Time boundaries | From which milestone to which milestone? |
| Metrics | Latency, throughput, errors, queries, bytes, allocations |
| Warm-up | How it is prepared and termination criteria |
| Repetition | Run count, execution order, and reset method |
| Reporting method | Percentiles, per-run data, variance, and conclusion limits |

This is what should be documented in the results report; it does not require building a massive benchmarking framework.

All numeric examples in this lesson are illustrative, not measurements performed on a project.

## 5. Representative Data Needs More Than Record Count

A million uniformly structured records are not necessarily more representative than a smaller dataset that accurately reflects skew and relationships.

### Scale and Width

Consider all of the following:

- Number of aggregate roots.
- Sizes of text fields, documents, or payloads.
- Proportions of empty fields, nulls, and large values.
- Number of elements inside aggregate collections.
- Number of related objects loaded.
- Older data versus newer data.

If production has long notes while the fixture uses only short strings, transfer and materialization costs can be underestimated.

Do not use JSON byte size as entity heap size. Object graphs, strings, and management structures have their own overhead.

### Distribution and Selectivity

Suppose every tenant in the fixture has the exact same number of invoices, all statuses appear equally, and every request hits the first page. That measurement can miss:

- Hot tenants holding most of the load.
- Filters matching only a few items in a huge set.
- Filters matching most of the dataset.
- Deep pages or cursors in dense regions.
- Many records sharing the same sort value.

These cases can produce vastly different query plans and amounts of work.

### Correlations Between Attributes

Real-world data usually has correlations:

~~~text
Recent invoices have a higher PENDING ratio.
Large tenants have more relationships.
Certain statuses carry wider payloads.
Specific time windows concentrate many events.
~~~

Generating every field independently from uniform distributions can erase characteristics that influence the query planner and mapping.

### Nulls and Duplicate Values

Nulls affect filters, sorts, and keysets. Duplicate sort values affect pagination or scrolling boundaries.

A fixture with no nulls, no duplicates, and only one-to-one relationships can make a design look good while overlooking tough production cases.

## 6. Design Data Scales and Workloads Intentionally

An illustrative matrix:

| Scenario | Notable Data Characteristics | Purpose |
| --- | --- | --- |
| Small sanity check | Few records yet covering data branches | Verify setup and correctness |
| Typical scale | Counts and widths close to target environment | Evaluate common use case |
| Hot tenant | One tenant with many records and heavy requests | Test skew |
| Low-selectivity filter | Many matching records | Measure payload, counts, and mapping |
| High-selectivity filter | Few results in a large dataset | Inspect search work |
| Multi-element relationships | High fan-out | Detect N+1 or join row multiplication |
| Deep position | Large offset or continuation cursor | Evaluate deep read paths |
| Edge data | Nulls, duplicate sorts, large payloads | Check boundary behavior and cost |

There is no need to run every combination for every change. Select scenarios likely to affect the hypothesis, then expand when results show unexplained behavior.

### Workload Must Reflect Usage Patterns

Specify:

- Read-to-write ratio.
- Mix of query types.
- Page/window size.
- Tenant and parameter distribution.
- Cache hit ratio if controllable.
- Think time or request arrival rate.
- Data contention scenarios.

Sending only the exact same query with the exact same parameters may mostly evaluate a cache-friendly repeated case rather than a mixed workload.

A first-page workload and a full-export workload are two different problems. Do not use results from one to draw conclusions about the other.

## 7. Fixed Seeds Aid Reproducibility, but Are Not Enough on Their Own

A fixed seed can be used to generate data and request sequences:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.SplittableRandom;

record SearchRequest(
        String tenantId,
        InvoiceStatus status,
        int pageNumber,
        int pageSize) {
}

static List<SearchRequest> createRequests(long seed, int count) {
    SplittableRandom random = new SplittableRandom(seed);
    List<SearchRequest> requests = new ArrayList<>(count);

    for (int i = 0; i < count; i++) {
        String tenant = random.nextInt(100) < 70
                ? "tenant-hot"
                : "tenant-" + random.nextInt(1, 101);

        InvoiceStatus status = random.nextInt(100) < 80
                ? InvoiceStatus.PAID
                : InvoiceStatus.PENDING;

        int page = random.nextInt(100) < 60
                ? 0
                : random.nextInt(1, 11);

        requests.add(new SearchRequest(tenant, status, page, 50));
    }

    return List.copyOf(requests);
}
~~~

This is an example generating a workload with a hot tenant and bias toward the first page. The ratios 70%, 80%, and 60% are purely illustrative parameters, not defaults representing real applications.

For reproducibility, also record:

- Seed.
- Generator algorithm and version.
- Distribution configuration.
- Fixed reference timestamp.
- How IDs are assigned and relationships built.
- Payload generation rules.
- Data-loading script and post-load state.

If data is generated relative to the current wall clock, the same seed can still yield different query results. Use a fixed reference timestamp when that affects the measurement.

### Do Not Build Overly Favorable Payloads

Repeating a single character to make large strings can produce compression ratios far from real data. If compression is involved, simulate realistic content traits or note the fixture's limitations.

Generated pages must also fit the data. If most requests accidentally land on empty pages, the measurement no longer reflects reading 50 rows as intended.

## 8. Keep the Comparison Environment Consistent

Factors to record or control:

| Group | Examples |
| --- | --- |
| Application | Build/commit, Spring Data version, store module, mapping config |
| Runtime | JDK, GC, heap, CPU, and resource limits |
| Driver | Version, fetch/batch size, timeouts |
| Store | Engine, version, topology, relevant configuration |
| Schema | Migrations, indexes, constraints, and planner statistics |
| Connections | Pool size, connection limits, network distance |
| Background load | Other tasks, backups, compaction, scheduled jobs |
| Observability | Log level, trace sampling, profiler |

Commons abstractions do not eliminate differences between engines or modules. A result on a substitute store does not automatically prove equivalent behavior in the target environment.

If changing an index is itself the candidate under evaluation, indexes are allowed to differ between A and B. Document that as the experimental variable rather than claiming both environments are completely identical.

### Do Not Let Test Configuration Hide Differences

A JPA test wrapping an entire measurement in a single transaction and persistence context can reuse entities in ways real requests do not.

Similarly, a test slice may use a different datasource than expected or load only part of converter/callback configuration.

Identify what is actually being measured: a real repository bean, real store, which custom implementations, and which configurations are active. A mock returning a fixed list does not measure data-access performance.

## 9. Caches and Warm-Up Must Be Described Layer by Layer

"Warm" and "cold" are not two simple states for the entire system.

There may be:

- JVM JIT compilation and class loading.
- Application caches.
- Persistence context.
- Provider-level caches.
- Connection pools.
- Driver buffers.
- Store and OS buffer/page caches.

Clearing an application cache does not mean the database is cold. Restarting the application does not mean the store lost cached pages in memory.

### How to Organize

1. Identify the state to evaluate according to the use case.
2. Prepare or reset layers you can control.
3. Record layers you cannot control.
4. Warm up according to a predefined plan.
5. Include only samples from the formal measurement window in corresponding statistics.

Warm-up may be needed for the JVM, pools, and workload to reach steady state. Do not pick the warm-up cutoff point only after seeing favorable numbers for one option.

If cold start is a product requirement, measure it as a separate scenario. Do not drop cold start from all conclusions simply because it produces high latency.

## 10. Measure Enough of the Required Work

A simple synchronous helper can express measurement boundaries:

~~~java
import java.util.concurrent.Callable;

record ReadOutcome(long rows, long fingerprint) {
}

record TimedSample(
        long elapsedNanos,
        ReadOutcome outcome) {
}

static TimedSample measure(
        Callable<ReadOutcome> operation) throws Exception {

    long started = System.nanoTime();
    ReadOutcome outcome = operation.call();
    long elapsed = System.nanoTime() - started;

    return new TimedSample(elapsed, outcome);
}
~~~

`System.nanoTime` measures elapsed intervals within the same process instead of relying on wall-clock time that can be adjusted. Wall-clock timestamps remain useful for correlating logs, serving a different purpose.

The operation's contract must be explicit:

~~~text
Invoke the entry point to measure.
Consume sufficient results.
Execute mapping/serialization if inside boundaries.
Return element count and a basic verification checksum.
~~~

A fingerprint can help catch skipped data consumption, yet does not replace correctness checks: fingerprints can collide, and wrong results can still have the right row count.

This helper only illustrates measurement boundaries. It is not a complete benchmark harness: it does not yet handle warm-up, histograms, concurrent load, errors, timeouts, or measurement overhead itself.

### Use Appropriate Tools

For pure Java microbenchmarks, a dedicated harness like JMH handles many JVM pitfalls better than a hand-written loop. However, microbenchmarks do not automatically represent repositories over a network.

For API or database integration, use tools and harnesses that let you control workloads, resource lifecycles, and observe relevant components. Do not infer representativeness from tool names alone.

## 11. Measure Latency, Throughput, and Errors Together

### Latency

Observe distributions rather than averages alone:

- `p50` shows the center of observations.
- `p95` and `p99` reveal the tail.
- Maximums can aid diagnosis yet are sensitive to sample count and run conditions.

Specify the sample set: successful requests only, all completed requests, or a specific business category.

Do not exclude timed-out requests from the report and conclude an option has good tail latency. Timeouts are part of the outcome and typically indicate work failed to complete within the deadline.

### Throughput

Distinguish:

~~~text
Load offered.
Requests accepted or started processing.
Requests completed.
Requests succeeded.
Errors and timeouts.
Work still queued.
~~~

Two options both offered 100 requests/second do not mean both sustainably complete 100 requests/second.

If queues grow continuously, the measurement cannot yet be interpreted as steady state solely from latencies of completed requests.

### Load-Generation Models

With a fixed number of clients waiting for each response before sending the next, a slow system can throttle incoming request rate automatically. Those results are useful for that closed-loop client model, yet are not equivalent to a fixed external arrival rate.

When measuring under an open-loop schedule, also monitor whether the load generator actually meets its schedule and track wait time before requests are genuinely dispatched.

Do not mistake load-generator bottlenecks for application limits.

## 12. Collect Metrics to Explain Root Causes

| Metric | What Does It Help Explain? |
| --- | --- |
| Query/command count | Counts, N+1, callbacks, or auxiliary queries |
| Network round trips | Cursor batching and communication overhead |
| Rows/documents/index entries examined | Actual engine work in metric units |
| Elements returned/materialized | Data brought into the application layer |
| Bytes transferred and response size | Data width and output cost |
| CPU and allocations | Mapping, conversion, DTOs, serialization |
| GC | Allocation pressure and impact during the run |
| Pool waits and active connections | Connection resource contention |
| Transaction duration | Resource hold scope and commit cost |
| Execution plan | Scans, indexes, sorts, joins, and planner choices |

Not every tool provides every metric. Recording "not measured" is better than guessing bytes from JSON size or guessing network round trips from repository call counts.

A query returning one count row can still examine huge amounts of data. A query returning few root entities can still produce many joined rows.

### Observation Overhead

Detailed SQL logging, stack capture, and profilers can affect results. Separate diagnostic runs from main comparison runs, or keep the exact same observation config for both A and B.

Do not compare A with heavy logging enabled against B with logging disabled and attribute the entire difference to the new query.

Traces typically have parent-child relationships. Do not sum parent and child span durations as independent intervals.

## 13. Repeat and Alternate Order to Reduce Bias

Running A once then B once can be skewed by caches, background load, or JVM state.

A schedule can use:

~~~text
Prepare → Warm-up → Measure A
Prepare → Warm-up → Measure B
Repeat in B/A order or a balanced order.
~~~

ABBA or seeded randomized orders are worth considering. Run counts should match variance and the importance of the decision; no single small number guarantees every conclusion.

If the measurement writes data, reset or use equivalent datasets so the second variant does not receive a different state.

Multiple independent application processes may be needed when evaluating warm-up and runtime effects. Document those conditions.

### Do Not Discard Outliers Simply Because They Look Bad

GC pauses, pool contention, or store compaction may be part of the behavior you need to know about. Exclude a run only with a valid criterion, such as a broken harness or misconfiguration.

Record and present the reason for excluding any run. Do not trim valid observations just to lower p95.

## 14. Aggregate Statistics Meaningfully

Do not average the p95 values of individual runs and call that the p95 of all requests.

Two valid but distinct reporting approaches:

- Keep each run separate and summarize variance across runs.
- Merge compatible samples or histograms under an explicit rule, then compute percentiles on the merged set.

If using "median of per-run p95," call it by that exact name. It is not a pooled p95.

With small sample sizes, p99 can be unstable. Check sample counts, measurement duration, and workload distribution before interpreting the tail.

### Illustrative Example

| Run | p95 A | p95 B |
| --- | --- | --- |
| 1 | 245 ms | 180 ms |
| 2 | 260 ms | 185 ms |
| 3 | 250 ms | 178 ms |

The median of per-run p95 is 250 ms for A and 180 ms for B. By that metric, the reduction is:

~~~text
(250 - 180) / 250 × 100% = 28%
~~~

The properly scoped conclusion is that this metric dropped 28% across these three illustrative runs under the stated conditions. Do not infer throughput rose 28%, do not infer every request became 28% faster, and do not treat these as real project metrics.

If the difference is smaller than variance across runs, gather more evidence before attributing it to the change.

## 15. Keep Correctness Checks Inside the Evaluation Process

An option can be faster because it:

- Dropped filter predicates.
- Fetched incomplete data.
- Changed ordering.
- Dropped a required count.
- Skipped mandatory callbacks or auditing.
- Failed to wait for writes/commits or failed to consume a publisher.
- Processed only the first window and stopped.

Therefore, before trusting metrics, verify results against an appropriate independent oracle.

For list APIs, check IDs, required fields, ordering, and metadata. For exports, check completeness, absence of unintended duplicates, and termination conditions.

If data mutates concurrently, define the expected consistency level. Do not demand snapshot behavior from a traversal over mutating data if the system has not been designed for it.

Do not build the oracle using the exact query being optimized and treat their agreement as sufficient proof for both.

## 16. A Report Template That Helps Others Reproduce Results

A concise yet sufficient report can include:

| Section | Contents |
| --- | --- |
| Hypothesis | Which change and which cost is expected to drop? |
| Contract | Behavior that must remain unchanged |
| Versions | Baseline, candidate, and relevant differences |
| Data | Generator, seed, scale, distribution, relationships |
| Workload | Request mix, parameters, arrival rate, or concurrency |
| Environment | Runtime, driver, store, schema/indexes, and resources |
| Cache/warm-up | Controlled layers and phase excluded from main timing |
| Results | Per-run numbers, latency, throughput, errors, and explanatory metrics |
| Verification | Evidence of functional correctness |
| Limitations | What was not measured and applicability scope |
| Decision | Accept, reject, or gather more evidence |

A useful conclusion connects metrics to causes:

~~~text
Projection reduced bytes and allocations in the list read workload.
Latency dropped while preserving content, ordering, and total count.
Export tasks and write workloads have not yet been evaluated.
~~~

Do not write only "faster" without conditions. Nor should you assert causation from correlation alone; use traces, queries, or profiling to support explanations.

## 17. Mistakes to Avoid

| Mistake | Consequence |
| --- | --- |
| Single run | Unknown variance |
| Fixture with only a few records | Fails to expose scans, relationships, and memory |
| Uniform distribution across all fields | Misses hot tenants and correlations |
| Unintended schema/index differences | Cannot isolate the variable causing the gap |
| A cold, B warm without stating it | Cache-induced bias |
| Timing only publisher creation | Misses actual work |
| Reporting latency only for successful requests | Hides errors and timeouts |
| Measuring only query count | Ignores bytes, row counts, and CPU |
| Averaging p95s and calling it pooled p95 | Statistically invalid meaning |
| Candidate drops requirements | Compares two different behaviors |
| Dropping bad runs without criteria | Unreliable results |
| Mocking repositories to draw store conclusions | No real query/mapping to evaluate |

## 18. Applied Exercise

1. Choose a read use case and write a concrete optimization hypothesis.
2. Define the content, ordering, metadata, and consistency contract.
3. Design a fixture with realistic scale, width, skew, and relationships.
4. Use a seed with a fixed reference timestamp to regenerate data/workloads.
5. Identify cache layers and warm-up to control.
6. Measure multiple runs in a balanced order, retaining errors and timeouts.
7. Collect metrics sufficient to explain differences, not just an average time.
8. Write a conclusion stating scope and scenarios not yet evaluated.

A sound measurement should enable others to verify the conclusion and understand why it occurred. Representative data, clear workloads, and reproducible conditions form the basis for choosing the right abstraction and data-access approach for each store.
