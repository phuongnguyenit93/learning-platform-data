# Measuring Latency, Throughput, Error Rate, and Capacity Under Realistic Load Patterns

In a Java application accessing NoSQL, a fast query run manually does not prove that the system can withstand real user load. As concurrent requests increase, connection pool queues can lengthen, caches can experience contention, data partitions can become hot, or data writes and synchronization can cause latency to spike. To evaluate performance with evidence, you need to measure **latency, throughput, error rate, and capacity** on a workload representative of production.

This lesson applies to the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, covering cases where Java applications access MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). The goal is to design reproducible measurements, interpret metrics accurately, and find load limits before users are impacted.

## 1. Define the Measurement Boundaries

Clearly describe what operations a business request performs before choosing a benchmark tool. For example, a "view product details" operation might check Redis first, read MongoDB on a cache miss, and then return JSON over HTTP. One HTTP request does not necessarily correspond to one database operation.

~~~text
Load generator
    │ request /products/{id}
    ▼
Java API ── wait thread/queue ──► connection pool
    │                                │
    ├─ Redis GET (cache hit)         ├─ wait to acquire connection
    └─ cache miss ──► MongoDB find   └─ send command over network
                                     │
                                     ▼
                           Database server
                        (CPU, I/O, index, lock,
                         cache, replication...)
~~~

Three observation layers should be distinguished:

| Layer | Time / count measured | Question answered |
| --- | --- | --- |
| **Business / API** | From when the client sends a request to when it receives the result, including processing, retries, and waiting | What are users experiencing? |
| **NoSQL client / driver** | A single driver call, which may include connection pool wait, serialization, and network | Is the application hitting bottlenecks when accessing data? |
| **Database server** | Command execution time, resources, queues, and server-side background work | Where is the engine itself spending time? |

Do not directly add percentiles from individual layers to infer the total percentile. Measure independently over the same load period and use tracing to correlate when needed. Distinguish a **logical operation** (business intent) from an **attempt** (each driver invocation): an operation retried three times produces only one business outcome but can generate three database operations.

## 2. Four Core Metrics and How to Calculate Them

| Metric | How to measure | Meaning and caveats |
| --- | --- | --- |
| **Latency** | Time from start to completion/timeout; report p50, p95, p99 by operation type | p95 = 95% of samples have latency not exceeding this value. A low average can still hide a very slow tail. |
| **Throughput** | Number of completed operations per second, split by success/failure; units ops/s or requests/s | Must distinguish **offered** load from **completed** results. A high send rate does not guarantee high throughput. |
| **Error rate** | Failed operations divided by total operations with an outcome in the same measurement window | Group timeout, pool exhaustion, throttling, network, server errors, and expected business errors separately. |
| **Capacity** | Highest load level sustainable while all SLOs and resource conditions remain met | Limit depends on data, configuration, read/write mix, consistency, resources, and test duration. |

Practical formulas:

~~~text
completed_throughput  = completed_operations / measurement_duration (seconds)
successful_throughput = successful_operations / measurement_duration (seconds)
error_rate (%)        = 100 × failed_operations / completed_operations
headroom (%)          = 100 × (verified_capacity - forecasted_load) /
                              verified_capacity
~~~

**The denominator must be consistent:** count timeouts as failed outcomes; after stopping load generation, allow in-flight requests to complete or mark them as canceled. In addition to error rate, record separately the number of requests that have not received an outcome at the end of the test. Retries must not distort the denominator of the business error rate.

For latency, group at least by **engine, operation type, and success/failure outcome**; if needed, separate cache hit and miss, result page size, or consistency level. Compute p95/p99 from histograms or raw latency samples. **Do not average p95 values** across machines or time intervals to produce an overall p95; merge histograms with matching bucket configurations, then recompute.

In steady state, Little's Law provides a cross-check: **average work in progress ≈ throughput × average latency** (with consistent units). For example, throughput of 1,000 ops/s and average time in system of 0.05 s corresponds to roughly 50 operations waiting or executing. When queues grow continuously without throughput increasing, the system is overloaded.

### "Capacity" Also Includes Memory and Storage

Beyond capacity in ops/s, measure **working set**, data and index size, disk space, data growth rate, cache hit ratio, connection count, Java heap, CPU, RAM, network bandwidth, and IOPS. For instance, a read workload meeting its SLO when data fits in RAM can degrade sharply once the working set exceeds cache. For Cassandra, reserve extra space for compaction; for Redis, memory, eviction, and persistence policies can determine the practical limit. Do not define capacity solely as 100% CPU.

## 3. Build a Load Pattern That Matches Production Behavior

Before load testing, extract observed metrics from logs/tracing/metrics of the current application (or state explicit assumptions when production data is not yet available). A load pattern should answer:

1. **Who and when?** Active session count, peak cadence, bursts, daily/weekly cycles, and think time between operations.
2. **Doing what?** Read/write/delete mix, key lookups, index searches, pagination, batches, transactions, and traversals.
3. **What does the data look like?** Record count, document/value/row sizes, label/edge counts, selectivity, working set, TTL, and hot/cold key distribution.
4. **What are the correctness requirements?** Read/write concern, consistency level, idempotency, durability, and retryability.
5. **Where does the system execute?** Node count, replicas, network topology, connection pools, timeouts, JVM/GC, caches, and background jobs.

Example workload dimensions to examine separately for each NoSQL store type:

| Engine | Representative operations | Factors that strongly skew results |
| --- | --- | --- |
| **MongoDB** | find by key or index, aggregate, insert, update; measure cache hit/miss | Indexes and selectivity, document size, read/write concern, replica state |
| **Redis** | GET, SET/EX, MGET, pipeline, Lua/scripts if used | Hit ratio, hot keys, TTL/eviction, value length, commands per pipeline, persistence |
| **Cassandra** | SELECT by partition key, INSERT/UPDATE, multi-partition queries if actually used by the app | Partition distribution, partition size, consistency level, tombstones, compaction, and repair |
| **Neo4j** | Node lookup by index, edge match, 1–n hop traversal, edge writes | Branching factor, graph density, query plan, page cache, and transactions |

**Do not default to uniformly random keys.** Real load is usually skewed: a small group of keys is accessed frequently; there are read bursts on the same object; many writes concentrate on a few partitions. Construct key distributions from anonymized request samples, or document a "hot set / cold set" assumption so subsequent runs can reproduce it.

Also distinguish **test data** from **real data**: test data should match the target environment's schema, sizes, distributions, and cardinality, while using synthetic/anonymized values. Seed sufficient data before measuring; ensure each run starts from the same state or explicitly accounts for data growth over time. Do not let one write test skew subsequent tests.

### Example Workload Definition

Suppose a product catalog API uses MongoDB and Redis. Expected peak load is 2,200 requests/s, consisting of 80% detail views, 15% searches, and 5% updates. Within detail views, roughly 70% are served from Redis, while the remaining 30% go to MongoDB. These are **illustrative assumptions** only; replace them with ratios measured from the actual application.

From this, the test team must separately measure requests/s at the API, commands/s at Redis and MongoDB, cache miss rate, latency of each path, and total response time. Running 2,200 MongoDB queries per second alone already changes the application's actual mix.

## 4. Build a Reproducible Test Environment and Measurement Conditions

Keep the test configuration as close as possible to the environment you need to forecast. Record **Java/JDK, driver library, JVM heap/GC, CPU/RAM, database topology, replication, indexes, consistency, cache, pools, timeouts, network setup, dataset, and load-generator tool version**. Use the same SLA/SLO definitions across runs.

- **Controlled warm-up:** warm up the JVM/JIT, create pools, open connections, and populate caches to an appropriate level. After warm-up, mark the main measurement window; also run a separate cold-cache pass if cold start is an important scenario.
- **Isolate load-generating machines:** monitor CPU, RAM, network, and errors on the load generator. If the generator itself bottlenecks, the results do not measure the application's actual endurance.
- **Keep background conditions explicit:** record when index builds, Redis snapshot/AOF rewrites, MongoDB checkpoints, Cassandra compactions, Neo4j backups/GC, or similar tasks occur. If they normally occur in production, run a soak test that includes them.
- **Do not benchmark concurrently on a shared environment** when load from other teams cannot be measured or controlled; if unavoidable, record background load and variance.
- **Use run identifiers:** a run ID tied to timestamp, configuration, data seed, application version commit, load script file, and dashboard for result traceability.

Two common load generation models have different meanings. **Closed-loop** maintains a fixed number of concurrent clients; subsequent requests typically wait for previous ones to finish, so the send rate can drop automatically when the server slows down. **Open-loop / arrival-rate** attempts to send requests at a target rate, better suited when external traffic does not slow down immediately when a service bottlenecks. With arrival-rate, report dropped requests, queues inside the generator, and VU/thread limits; omitting these can distort measurements (*coordinated omission*).

## 5. Run Targeted Load Phases

A test is more meaningful when load is stepped up and held long enough to observe database background mechanisms:

| Phase | Illustrative example | What to observe |
| --- | --- | --- |
| **Warm-up** | 5 minutes at low load | Pool/JIT/cache stabilization; do not use metrics as main SLO |
| **Baseline** | 10 minutes at 1,200 ops/s | Baseline latency, error rate, and resources |
| **Step-load** | 10–15 minutes per step at 2,400, 3,000, 3,600 ops/s | Inflection point where p95/p99, queues, and throughput degrade |
| **Burst / spike** | 2 minutes jumping to 150% of peak load | Burst absorption, backpressure, timeouts, and recovery time |
| **Soak** | 60–120 minutes at a high level still meeting SLO | Memory/connection leaks, GC, compaction, tombstone accumulation, background latency |
| **Recovery** | Drop back to baseline and hold for another 10 minutes | Whether queues drain completely and latency returns to initial levels |

The 1,200–3,600 ops/s levels and durations above are **examples**, not standard parameters for every system. If a workload has minute-level peak distributions, include those bursts in the scenario rather than using only a daily average. Run at least several independent iterations under the same conditions to understand variance; record both good and bad cases rather than cherry-picking only a "clean" run.

For every load phase, collect the same dataset: **offered rate, achieved rate, successful rate, p50/p95/p99, timeouts/errors by type, concurrent requests, queue/pool wait, CPU, heap/GC, memory/cache, network, disk I/O, and engine metrics**. Use time-series dashboards rather than end-of-run summaries alone: a 30-second burst of severe errors can be hidden by a 15-minute average.

## 6. Measuring Inside the Java Application

On the Java side, Micrometer can be used to time around a driver call. The minimal wrapper below records duration for both successful and exception-throwing operations; tags accept only finite value sets to avoid metric series explosion:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.function.Supplier;

public final class NoSqlProbe {
    private final MeterRegistry registry;

    public NoSqlProbe(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T measure(String engine, String operation, Supplier<T> action) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return action.get();
        } catch (RuntimeException ex) {
            outcome = "failure";
            throw ex; // Preserve application error handling.
        } finally {
            sample.stop(registry.timer(
                "nosql.client.duration",
                "engine", engine,
                "operation", operation,
                "outcome", outcome
            ));
        }
    }
}
~~~

Example usage in a MongoDB repository:

~~~java
Document product = probe.measure(
    "mongodb",
    "findById",
    () -> collection.find(Filters.eq("_id", productId)).first()
);
~~~

This code measures the duration of the entire wrapped synchronous call, including client-side wait time (if any). With reactive/asynchronous drivers, stop the measurement when the completion signal/future finishes, **not** immediately after returning the publisher. The timer here does not classify timeouts automatically: beyond the general outcome, attach a stable error classification in the error-handling layer; also measure pool wait time and retry counts separately if the driver exposes corresponding metrics.

So that the monitoring system can compute **aggregated percentiles across multiple instances**, configure histogram distribution for this metric. Example with Spring Boot + Micrometer:

~~~yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        nosql.client.duration: true
      slo:
        nosql.client.duration: 20ms,50ms,100ms,250ms,1s
~~~

Depending on the monitoring backend and library version, exported metric names may differ. With Micrometer's standard Prometheus exporter, some reference queries are:

~~~promql
# p95 client latency by engine and operation, aggregated across instances.
histogram_quantile(
  0.95,
  sum by (le, engine, operation) (
    rate(nosql_client_duration_seconds_bucket[5m])
  )
)

# Successful operation throughput per second.
sum by (engine, operation) (
  rate(nosql_client_duration_seconds_count{outcome="success"}[5m])
)

# Failure rate, expressed as a number from 0 to 1.
sum by (engine, operation) (
  rate(nosql_client_duration_seconds_count{outcome="failure"}[5m])
)
/
sum by (engine, operation) (
  rate(nosql_client_duration_seconds_count[5m])
)
~~~

Tag **engine / operation / outcome** using a predefined set of values; do not put product IDs, user IDs, arbitrary queries, request IDs, or keys into metrics because they cause very high cardinality. Use controlled traces/logs to locate specific requests.

### Example Generating HTTP Load at a Fixed Arrival Rate

The following k6 script tests the path from the API to the data store, with 80% reads and 20% updates. Pre-populate 100,000 items in the test environment, configure the `BASE_URL` environment variable, and adjust key selection to match the real system's hot/cold distribution.

~~~javascript
import http from "k6/http";

export const options = {
  scenarios: {
    productMix: {
      executor: "ramping-arrival-rate",
      startRate: 100,
      timeUnit: "1s",
      preAllocatedVUs: 150,
      maxVUs: 500,
      stages: [
        { target: 100, duration: "2m" },
        { target: 300, duration: "5m" },
        { target: 300, duration: "10m" },
        { target: 500, duration: "5m" },
        { target: 500, duration: "10m" },
      ],
    },
  },
  thresholds: {
    http_req_duration: ["p(95)<250"], // Illustrative HTTP SLO: 250 ms.
    http_req_failed: ["rate<0.005"],  // < 0.5% failed requests.
  },
};

export default function () {
  const key = 1 + Math.floor(Math.random() * 100000);
  const base = __ENV.BASE_URL;

  if (Math.random() < 0.8) {
    http.get(base + "/products/" + key);
  } else {
    http.put(
      base + "/products/" + key,
      JSON.stringify({ stock: 10 }),
      { headers: { "Content-Type": "application/json" } }
    );
  }
}
~~~

In a real system, add authentication, varied payloads, data validation logic, and expected HTTP status definitions; a 404 may be a valid business result for one query type but an error for another. **k6 HTTP metrics differ from Java NoSQL call metrics**: keep both to distinguish HTTP time, application logic, and database time. Watch k6 dropped iterations; if VU or generator machine limits are exceeded, the results no longer reflect the target arrival rate.

## 7. Reading Results to Determine Capacity

Suppose the team sets a sample SLO for a critical operation: **p95 ≤ 100 ms, p99 ≤ 250 ms, error rate < 0.5%**. Measurements with the same dataset, operation mix, and configuration are as follows:

| Offered load (ops/s) | Completed throughput (ops/s) | p95 | p99 | Errors | DB CPU | Assessment |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1,200 | 1,200 | 24 ms | 85 ms | 0.03% | 48% | Pass |
| 2,400 | 2,400 | 36 ms | 115 ms | 0.05% | 65% | Pass |
| 3,000 | 3,000 | 72 ms | 210 ms | 0.10% | 78% | Pass |
| 3,600 | 3,420 | 145 ms | 460 ms | 0.90% | 92% | Fail |

These numbers **only illustrate how to read the table**, not a benchmark of MongoDB, Redis, Cassandra, or Neo4j. Under the stated test conditions, **3,000 ops/s is the highest level proven to maintain all SLOs**; the actual limit may lie between 3,000 and 3,600 ops/s and requires finer measurements if you want to pinpoint it more closely. At 3,600, completed throughput is lower than offered load, and errors and tail latency rise: the system shows signs of saturation.

If peak forecast is 2,200 ops/s, headroom based on verified capacity is:

~~~text
(3,000 - 2,200) / 3,000 × 100% ≈ 26.7%
~~~

This is **headroom for processing the workload**, not 26.7% remaining RAM or disk. When demand grows, indexes change, or the query mix becomes more complex, you must re-measure. An API's capacity also depends on upstream/downstream dependencies, operations per request, and the scalability of each bottleneck.

## 8. Correlating Symptoms with Root Causes

| Symptom | First direction to investigate | Example appropriate action |
| --- | --- | --- |
| p95 rises, pool wait is long, but DB CPU is still low | Pool too small, connections not returned, blocked threads, network | Check wait time and active/idle pool; compare against actual concurrency |
| p99 spikes periodically, p50 stays nearly flat | GC, checkpoint, compaction, snapshot, background I/O, hot partition | Overlay p99 chart with GC/I/O and background tasks |
| Throughput stops rising as offered rate increases | Saturated CPU/IOPS/network, locks, queues, connection limits | Find the resource exhausting first; apply appropriate backpressure |
| Timeouts and retries rise together | Sustained overload, retry load amplification, poorly tuned timeouts | Set retry budgets, exponential backoff with jitter; measure attempts and logical errors separately |
| Cache hit drops, DB latency rises | Working set changed, TTL/eviction, unbalanced hot keys | Measure hit/miss by workload, eviction, and key distribution |
| Cassandra slow on certain partitions | Hot partition, tombstones, compaction, consistency | Inspect partition size/key, tombstones, and per-coordinator latency |
| Neo4j traversal slows as graph grows | Large fan-out, missing index, query plan changed | Compare execution plans, number of nodes/relationships traversed |

For example, if MongoDB reports low command execution time while Java connection pool wait time is high, index optimization may not solve the dominant slowdown. Conversely, if the driver has no pool wait but DB read I/O spikes after the working set exceeds RAM, adding Java threads usually makes things worse. Always use metrics aligned on the same timeline to test hypotheses.

## 9. Common Measurement Mistakes

- **Looking only at average latency:** misses p95/p99, whereas timeouts and tail latency cause most poor experiences during peak hours.
- **Reporting only completed throughput:** omitting offered rate, pending requests, and dropped iterations makes a system look "healthy" even while shedding load.
- **Benchmarking keys already in cache:** mistaking "hot cache" performance for capacity under a real working set.
- **Using a single query as representative:** ignoring read/write mix, batch size, traversal depth, write concern, and complex queries.
- **Counting attempts as successful requests:** a retry can raise DB operations/s while successful user transactions do not increase.
- **Measuring during instability:** warm-up, uncontrolled data growth, autoscaling, compaction, or background tasks skew results when left unrecorded.
- **Comparing percentiles improperly:** averaging p95 across multiple instances, comparing runs from different times/configs, or dropping timed-out request latencies.
- **Optimizing based on CPU alone:** capacity may be bounded by latency SLOs, p99, IOPS, connection count, memory eviction, or replication lag before CPU fills up.

## 10. Verifiable Practical Exercise

**Context:** a Java service uses Redis as a cache and MongoDB as the primary data store. Build a test with 80% read requests, 20% update requests, at least two key groups (hot/cold), and two cache states (warm/cold). Use k6 or an equivalent tool to generate load; use Micrometer or tracing to measure Java-side operations; collect server metrics from Redis and MongoDB.

**Steps:**

1. Write operation definitions (API request, Redis GET, MongoDB find/update) and illustrative SLOs for each; specify timeouts, retries, and error codes counted in the error rate.
2. Create a reproducible dataset; record document size, record count, indexes, and cache hit level. Fix pool/connection settings, consistency, and application version.
3. Run warm-up, baseline, at least three step-load levels holding each level steady, and a recovery phase. Record offered/completed/successful rate, p50/p95/p99, errors, and resource metrics per minute.
4. Identify the **highest step meeting all SLOs**, and compute headroom against forecasted load. Pinpoint the bottleneck with evidence (pool wait, CPU, I/O, cache miss, replication, or retries).
5. Change one parameter with clear justification—such as an index, pool size, or cache TTL—and rerun the exact same workload for a before/after comparison. Record side effects on writes, memory, and tail latency as well.

**Expected deliverables:** a results table for each load step, a time-series chart showing arrival rate–throughput–p95/p99–error rate–resources, a capacity conclusion with measurement conditions, and a root-cause assessment verified by metrics. If the load generator saturates or the test dataset is too small, mark the conclusion as having insufficient evidence.

### Self-Check Questions

1. Why can the same 2,000 HTTP requests/s produce very different Redis and MongoDB commands per second?
2. Why can a system have an average latency of 20 ms and still fail a 200 ms p99 SLO?
3. When offered rate rises while completed rate stops increasing, what additional metrics are needed to distinguish bottlenecks in the load generator, Java pool, and database?
4. Why can automatic retries increase total commands/s while simultaneously reducing successful throughput?
5. What conditions must remain unchanged to conclude that an index change increases capacity?

When reporting NoSQL access performance, always tie numbers to the **operation type, dataset, load pattern, configuration, time window, and SLO**. Only then can measurements guide driver choices, read/write design, index optimization, and scaling plans on a verifiable basis.
