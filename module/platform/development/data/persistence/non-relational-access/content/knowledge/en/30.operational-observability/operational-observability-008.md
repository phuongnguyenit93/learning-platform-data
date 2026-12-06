# Designing Measurement Labels to Avoid Unbounded Value Growth

## 1. The Problem in Java Applications Accessing NoSQL

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications interact with MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). Beyond designing read/write operations, indexes, consistency, transactions, and error handling, operations teams need to know: which datastore is slow, which operation types fail most often, how p95 latency shifts under load, and whether retries are pressuring the database.

Metrics are the right tool for continuously tracking throughput, error rates, and latency distributions. However, attaching per-request variable values to labels (tags) can cause the number of time series to explode rapidly. A system with just a few dozen operation types can still generate hundreds of thousands of metric series if labels include user IDs, Redis keys, or query strings.

**Learning objective:** after this lesson, learners can choose metric labels with bounded value sets, estimate a time-series budget, implement instrumentation in Java, and monitor cardinality growth in deployment.

## 2. What Is Cardinality and Why Does It Matter?

A time series in the Prometheus model is uniquely identified by **the metric name and its complete set of label name–value pairs**. Two samples with the same metric name that differ in even one label value belong to two distinct time series.

For example, here are three distinct series of the same metric:

~~~text
nosql_client_requests_total{db_system="mongodb",operation="read",outcome="success"} 120
nosql_client_requests_total{db_system="mongodb",operation="read",outcome="error"}   3
nosql_client_requests_total{db_system="redis",  operation="read",outcome="success"} 930
~~~

**Label cardinality** is the number of distinct values a label can take. **Metric cardinality** depends on the number of value combinations across all labels. If labels have 4, 5, and 3 values respectively, the theoretical upper bound is:

~~~text
4 databases × 5 operation types × 3 outcomes = 60 label combinations
~~~

Actual series count may be lower if not every combination occurs. However, adding a single label with 10,000 values like `user_id` pushes the combination bound to **600,000**. Adding labels does not merely add cost linearly: dimensions **multiply** together.

Histograms store multiple series per label combination. In a *classic* Prometheus histogram with **B finite bucket thresholds**, there are typically `B + 1` bucket series (including `+Inf`), one `sum` series, and one `count` series: **B + 3 series per combination** in total. Additional series may also appear depending on the library and exporter configuration. For example, 6 finite buckets generate about 9 series per combination; 600,000 combinations correspond to roughly **5.4 million series** for just one histogram family if all combinations exist concurrently.

Consequences of high cardinality include:

- High memory consumption in the registry, scraper, and time-series store; increased write volume, index size, and storage costs.
- Larger scrape payloads, slower dashboard queries, and slower alert-rule evaluation.
- **Series churn**: many series appear briefly and vanish, such as a fresh `request_id` per request. Churn still strains allocation and indexing even when active series at any single instant are not huge.
- Unnecessary data exposure when labels carry `order_id`, `tenant_id`, Redis keys, query parameters, or user details.

Therefore, control both **active series** (currently live series) and **series churn** (the rate at which series are created and replaced).

## 3. Design Principle: Every Label Has a Controlled Value Set

Before adding a label, answer four questions:

1. **Which operational decision uses this label?** If it is not needed for dashboard grouping, SLI queries, or incident triage, leave it out.
2. **Where do the values originate?** Prefer enums, static config, or a reviewed catalog; never take raw strings from requests, queries, exceptions, or data records.
3. **What is the upper bound?** Can you document and test the exact number of allowed values for each label?
4. **Which other labels combine with it?** Even a 20-value label can become expensive when multiplied across other dimensions on a histogram.

A minimal schema usable across NoSQL drivers:

| Label | Intentional Value Set | Purpose |
| --- | --- | --- |
| db_system | mongodb, redis, cassandra, neo4j | Compare latency and error rates across datastores |
| operation | read, write, delete, scan | Analyze operation categories at the application layer |
| query_class | point, batch, range, traversal | Identify access patterns with different performance characteristics |
| outcome | success, error | Separate failures from successful operations |

**Note:** the value set must be enforced by code or configuration. If `query_class` is populated from arbitrary user-supplied query names, naming the label `query_class` does not automatically keep cardinality low. If you need `timeout`, `canceled`, or `throttled`, add only **bounded, well-defined** states.

Do not copy every dimension onto every metric. For example, connection pool capacity may need only `db_system` and `pool_role`; `operation` or `query_class` make no sense on that metric.

### 3.1. Comparing Dangerous Labels and Safe Alternatives

| Unbounded Data Source | Why Not Use Directly as a Label | Safe Alternative |
| --- | --- | --- |
| `user_id`, `tenant_id`, `session_id`, `request_id`, `trace_id` | Grows with users/requests and may contain sensitive data | Aggregate metrics by operation/outcome; keep IDs in logs/traces under access and retention policies |
| `order_id`, MongoDB `document_id` | Every record creates a new value | `query_class=point`; record IDs in traces when permitted |
| Redis keys, input-derived key prefixes | Can span millions of keys or dynamic prefixes | `cache_group` as a static config enum like `session_cache`, `product_cache` |
| Cassandra partition keys, tokens, row keys | Cardinality scales with dataset size | `query_class=point/range/batch`; investigate hot partitions via dedicated tooling |
| Neo4j `node_id`, `relationship_id`, raw Cypher text | IDs and Cypher literals vary with data | `query_class=traversal`, fixed `query_template` code if genuinely needed |
| Dynamically created per-tenant MongoDB collections/tables | Collection count scales with tenants | `collection_group` from a bounded business catalog |
| Exception messages, parameterized URLs, raw queries | Continuously changing; may leak secrets | `error_category` from an enum; route template or `operation` |
| Arbitrary app-level pod/instance label | Duplicates scrape metadata and churns across deploys | Use standard scrape/target metadata; aggregate by service, job, or cluster |

**Hashing** `user_id` or `request_id` does not solve cardinality: most IDs still map to distinct hash values. Truncating strings also fails to provide a tight bound while introducing hard-to-explain collisions. Bucket values only when **the bucket count is fixed, small, and analytically justified**.

### 3.2. Classifying at the Instrumentation Boundary

An `operation` represents **the application's operational intent**, such as `read`, `write`, `delete`, or `scan`. MongoDB `findById`, Redis `GET`, Cassandra keyed `SELECT`, and Neo4j node lookup by ID can all normalize to `read`/`point` for cross-store comparison. For driver-specific deep dives, add separate metrics using a fixed command list.

Do not put raw query text into labels to distinguish statements. Instead, assign a **code-managed template code** such as `find_order_by_id` or `graph_shortest_path`. Template codes are appropriate only when the total count is small and known; if templates grow too numerous, roll them up into `query_class`. For unrecognized values, map to a fixed `unknown`/`other` label and detect anomalies via logs/traces or a separate low-cardinality alert counter.

## 4. Designing a Time-Series Budget Before Implementation

Suppose the application standardizes on:

- `db_system`: 4 values;
- `operation`: 4 values;
- `query_class`: 4 values;
- `outcome`: 2 values.

Maximum combinations under the schema:

~~~text
C = 4 × 4 × 4 × 2 = 128 combinations

Histogram with 6 finite bucket boundaries:
H = 6 + 3 = 9 series/combination

Estimated ceiling for one instance:
S ≈ C × H = 128 × 9 = 1,152 series

If 10 instances each emit every combination and the target adds an instance label:
S_service_total ≈ 1,152 × 10 = 11,520 series
~~~

This is a **budgeting ceiling estimate**, not a measured count or universal limit. Some combinations never occur, whereas target labels, auxiliary metrics, and exporter versions can change the actual total. Calculate across the **application's full metric suite** against real storage limits.

Adding a `tenant_id` with 5,000 values to the same histogram pushes the ceiling to **57,600,000 series** across 10 instances. Adding `tenant_id` merely to filter a single dashboard is disproportionate to that cost.

An effective budgeting workflow:

1. Inventory every metric, metric type (counter/gauge/timer/histogram), labels, and maximum value sets.
2. Multiply label cardinalities, histogram bucket factor, and instance/target count.
3. Leave headroom for deployment growth, transient instances during rolling deployments, and auto-generated library metrics.
4. Compare against series/samples/scrape measurements in staging and backend quotas; set service-level cardinality alerts.
5. Re-review the schema whenever adding new databases, query classes, commands, or buckets.

## 5. Implementing in Java with Micrometer

Instrumenting at the adapter/repository layer maintains a unified definition whether the application uses the MongoDB Java Driver, Spring Data, Redis clients, Cassandra driver, or Neo4j driver. Measure **once per logical call** at the chosen boundary. To observe individual retries, create a separate attempt metric rather than double-counting or conflating logical requests with physical requests.

The example below uses enums to block dynamic values at the type level. Metric names follow Micrometer conventions; when exported to Prometheus, timers are expressed in seconds and may emit corresponding `count`/`sum`/`bucket` series.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;
import java.util.Locale;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

public final class NoSqlOperationMetrics {
    public enum Store {
        MONGODB, REDIS, CASSANDRA, NEO4J
    }

    public enum Operation {
        READ, WRITE, DELETE, SCAN
    }

    public enum QueryClass {
        POINT, BATCH, RANGE, TRAVERSAL
    }

    private final MeterRegistry registry;

    public NoSqlOperationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T measure(
            Store store,
            Operation operation,
            QueryClass queryClass,
            Supplier<T> call) {

        long started = System.nanoTime();
        String outcome = "success";
        try {
            return call.get();
        } catch (RuntimeException exception) {
            outcome = "error";
            throw exception;
        } finally {
            long elapsed = System.nanoTime() - started;
            Timer.builder("nosql.client.request.duration")
                    .description("Latency of a logical NoSQL client call")
                    .tags(
                            "db_system", tag(store),
                            "operation", tag(operation),
                            "query_class", tag(queryClass),
                            "outcome", outcome)
                    .serviceLevelObjectives(
                            Duration.ofMillis(5),
                            Duration.ofMillis(20),
                            Duration.ofMillis(50),
                            Duration.ofMillis(100),
                            Duration.ofMillis(250),
                            Duration.ofSeconds(1))
                    .register(registry)
                    .record(elapsed, TimeUnit.NANOSECONDS);
        }
    }

    private static String tag(Enum<?> value) {
        return value.name().toLowerCase(Locale.ROOT);
    }
}
~~~

Usage in a MongoDB repository, where `orderId` goes only to the driver and never into tags:

~~~java
Order order = metrics.measure(
        NoSqlOperationMetrics.Store.MONGODB,
        NoSqlOperationMetrics.Operation.READ,
        NoSqlOperationMetrics.QueryClass.POINT,
        () -> mongoTemplate.findById(orderId, Order.class));
~~~

**Limitations of the example:** `Supplier` handles synchronous calls throwing `RuntimeException`; for `CompletableFuture`, reactive streams, or async drivers, measure when the task actually completes rather than when the future/publisher is returned. Classifying `timeout` and `canceled` requires normalized driver exceptions/responses, keeping category values finite. In high-throughput production code, pre-register and cache `Timer` instances per enum combination to reduce builder overhead on hot paths, and ensure observability errors never alter business outcomes.

### 5.1. Adding Safety Guards on `MeterRegistry`

Enums are the primary guardrail. Micrometer also supports `MeterFilter` to cap unexpected tag growth. Configure filters **before the first meter is registered**.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class NoSqlMetricsConfig {
    @Bean
    MeterRegistryCustomizer<MeterRegistry> protectNoSqlCardinality() {
        return registry -> registry.config()
                .meterFilter(MeterFilter.maximumAllowableTags(
                        "nosql.client.request.duration",
                        "db_system", 4, MeterFilter.deny()))
                .meterFilter(MeterFilter.maximumAllowableTags(
                        "nosql.client.request.duration",
                        "operation", 4, MeterFilter.deny()))
                .meterFilter(MeterFilter.maximumAllowableTags(
                        "nosql.client.request.duration",
                        "query_class", 4, MeterFilter.deny()))
                .meterFilter(MeterFilter.maximumAllowableTags(
                        "nosql.client.request.duration",
                        "outcome", 2, MeterFilter.deny()));
    }
}
~~~

Filters are only a fallback safeguard: once the cap is hit, they **deny registering new series**, causing missing metrics. They do not validate that tag names/values are legitimate; an unexpected value arriving first can occupy a slot and cause valid values appearing later to be denied. Filters on these four labels also do not stop a developer from adding a brand-new `user_id` label. Schema governance must still rely on code reviews, testing, and inspecting actual exported metrics.

## 6. Applying Rules to Each NoSQL System's Characteristics

| Datastore | Appropriate Observability Needs | Labels to Constrain | Data to Exclude from Labels |
| --- | --- | --- | --- |
| MongoDB | Read/write latency, timeout errors, query pattern and index impact | `db_system`, `operation`, `query_class`; optional fixed `collection_group` | `document_id`, JSON filters, per-tenant collection names, full aggregation pipelines |
| Redis | Cache hit/miss latency, reads/writes, connection errors, scans | `operation`, `outcome`, enum `cache_group` | Redis keys, session tokens, arbitrary key prefixes |
| Cassandra | Query latency by access pattern, timeouts, retries, consistency | `query_class`; `consistency_level` only if from a finite approved list | partition keys, clustering keys, tokens, full queries |
| Neo4j | Lookup/traversal latency, transaction errors, cost by query type | `query_class`, `operation`; bounded `traversal_class` if justified | `node_id`, `relationship_id`, parameters, raw Cypher strings |

Drivers and frameworks can auto-generate metrics/attributes. Inventory labels added by libraries, OpenTelemetry instrumentation, Prometheus exporters, and Kubernetes metadata. Even if your team writes only four labels, driver or auto-instrumentation metrics may still add database, collection, query, server address, or pool name with large value sets. Keep both application and driver metrics only when each answers a distinct operational question.

**Redis cache case:** instead of tagging `GET` duration with `key=cart:customer-123`, tag `cache_group=cart` when `cart` is a fixed config group. Cache hit/miss ratios can be recorded via a `hit`/`miss` outcome on a separate cache metric, because hit/miss does not share semantics with driver call `success`/`error`.

**Cassandra hot partition case:** partition keys may be needed when investigating a bottlenecked request group, yet partition keys do not belong in metrics. Use aggregate latency plus conditional tracing, bounded/sampled logs, and database diagnostic tools to locate hot partitions.

## 7. Using Logs, Traces, and Exemplars for Granular Context

Metrics answer **how many, how fast/slow, and what trend**. Logs and traces link events to specific requests or records. For example:

~~~text
Metric: nosql_client_request_duration_seconds_count
Labels: db_system=mongodb, operation=read, query_class=point, outcome=error

Trace: trace_id, repository span, MongoDB operation, duration, error code
Log: event="nosql_read_failed", error_category="timeout", trace_id="..."
~~~

`trace_id` helps locate a specific execution, yet it **must not be added as a metric label**. If the observability stack supports Prometheus exemplars, a histogram sample can link to a reference trace without creating a new time series per trace. For IDs and query parameters that might contain personal data, enforce masking/encryption, sampling, access control, and retention policies in logs/traces.

If operations must analyze a specific tenant, use conditional traces, audit logs, or queries against an appropriate analytics system. Export dedicated metrics for a fixed customer tier only when clearly justified, bounded in group count, cost-assessed, and free of sensitive data exposure.

## 8. Prometheus Queries to Inspect and Monitor Cardinality

For the `Timer` in the Micrometer example, Prometheus names typically look like `nosql_client_request_duration_seconds_count`, `nosql_client_request_duration_seconds_sum`, and `nosql_client_request_duration_seconds_bucket` (when histogram export is enabled). Verify actual names at the metrics endpoint, as naming conventions vary by library version and configuration.

**Count active series emitted by the duration counter:**

~~~promql
count(nosql_client_request_duration_seconds_count)
~~~

**Count distinct `query_class` values currently appearing:**

~~~promql
count(
  count by (query_class) (
    nosql_client_request_duration_seconds_count
  )
)
~~~

**Error rate per datastore (over a 5-minute window):**

~~~promql
sum by (db_system) (
  rate(nosql_client_request_duration_seconds_count{outcome="error"}[5m])
)
/
clamp_min(
  sum by (db_system) (
    rate(nosql_client_request_duration_seconds_count[5m])
  ),
  1e-9
)
~~~

**p95 latency by datastore and operation (classic histogram):**

~~~promql
histogram_quantile(
  0.95,
  sum by (le, db_system, operation) (
    rate(nosql_client_request_duration_seconds_bucket[5m])
  )
)
~~~

In Prometheus, also monitor operational metrics like `prometheus_tsdb_head_series` and scrape metrics to track total active series, creation rate, and samples per scrape. Remote-write/OTel backends may provide different equivalent metric names; use the official names for your running backend.

Alert when series count, scraped samples, series creation rate, or resource usage spikes above the budgeted ceiling. When cardinality jumps, inspect new labels and recent instrumentation/deployment changes before scaling storage resources.

## 9. Testing Boundedness and Handling Incidents

### 9.1. Pre-Deployment Testing

1. **Inventory:** list custom metrics and auto-generated metrics from drivers, frameworks, and exporters; verify label schemas and bucket counts.
2. **Dynamic input testing:** execute calls with varied `user_id`, `order_id`, Redis keys, partition keys, `node_id`, and query parameters; assert label value counts stay constant as IDs vary.
3. **Enum coverage testing:** exercise all supported `operation`/`query_class`/`outcome` values, then inspect the registry/exporter to verify no disallowed labels appear.
4. **Load and churn testing:** run repeated requests across varied data; measure total active series, newly created series, and scrape payload size over time.
5. **Dashboard verification:** ensure dashboards still answer core questions on error rate, p95, throughput, and driver health; if per-request investigation lacks detail, supplement with appropriate traces/logs.

Example staging verification: send 100,000 Redis `GET` requests with 100,000 distinct keys sharing `cache_group=cart`. With all other labels unchanged, the series count for that `GET` metric **must not grow linearly with key count**. This is an observable verification criterion, not just a code-review convention.

### 9.2. When a Metric Exceeds Its Budget

**Step 1:** identify the metric with the most series, list its labels and distinct value counts, and locate labels fed by IDs, query parameters, or dynamic resource names. Correlate growth onset with deployments or data shifts.

**Step 2:** fix the label assignment in Java or instrumentation config, replacing raw values with defined enums/groups. Remove the label completely if it serves no operational purpose. Deploy and monitor both active series and churn across retention cycles.

**Step 3:** for emergency relief, drop/filter metrics at the agent/scraper/backend as supported by your stack. This reduces downstream ingestion but **does not eliminate metric-creation overhead inside the application**. Stripping a dynamic label at scrape time can also cause distinct samples to collide under identical label sets, so review carefully before applying.

**Step 4:** update schema documentation, budgets, and tests so the same mistake does not recur. When renaming metrics or changing labels used by dashboards/alerts, roll out query updates concurrently to avoid blind spots.

## 10. Hands-On Scenario

A Java service calls MongoDB and Redis with these current labels:

~~~text
nosql_client_request_duration_seconds_count{
  db_system="redis",
  operation="GET",
  redis_key="cart:user:284371",
  trace_id="fae5...",
  outcome="success"
}
~~~

In one day, 80,000 distinct Redis keys and huge numbers of `trace_id` values occur. The team wants to view GET p95, Redis error rate, and errors when reading shopping carts.

**Requirement:** propose a revised schema, verification method, and where to store details for investigating a single failed request.

**Reference solution:**

~~~text
nosql_client_request_duration_seconds_count{
  db_system="redis",
  operation="read",
  query_class="point",
  outcome="success"
}
~~~

To analyze shopping carts separately, add a fixed enum `cache_group=cart` only on cache metrics that need it. Remove `redis_key` and `trace_id`. Use the same schema's duration histogram for p95 and count/rate for error rate; keep `trace_id` inside access-controlled logs/traces for incident drill-down. Re-run load with many distinct Redis keys and verify label value counts and total series at the registry/exporter.

**Self-Check Questions:**

1. Why can replacing `user_id` with `SHA-256(user_id)` still cause a cardinality explosion?
2. With 3 labels having 4, 5, and 2 values and a classic histogram with 7 finite bucket bounds, what is the baseline series ceiling for one instance? *(Answer: 4 × 5 × 2 × (7 + 3) = 400.)*
3. What happens if a `MeterFilter` caps `query_class` at 4 values and an unexpected value is registered before a valid one?
4. Why monitor series churn even when the current active series chart looks flat?
5. How should a Cypher query with dynamic parameters be represented differently in metrics vs. traces?

## 11. Code Review Checklist

- [ ] Every label answers a specific operational question and has a bounded value set.
- [ ] No IDs, dynamic resource keys, raw queries, exception messages, or sensitive info appear in metric labels.
- [ ] Values are normalized via enums/allowlists at the instrumentation boundary; unknown cases map to a fixed label.
- [ ] Label combinations, histogram buckets, instance counts, and auto-generated metrics have been budgeted.
- [ ] Schema has been verified at the live endpoint; tests confirm varying data IDs do not increase series counts.
- [ ] Logs/traces carry needed granular context under appropriate security controls.
- [ ] Dashboards, alerts, and active-series/series-churn monitoring have been verified in staging.

**Key takeaway:** metric labels must represent **stable behavioral categories**, while per-request and per-record identifiers belong in logs/traces or dedicated diagnostic tools. For Java applications accessing multiple NoSQL models, bounded schemas enable apples-to-apples performance comparison across MongoDB, Redis, Cassandra, and Neo4j while keeping observability costs and reliability under control.
