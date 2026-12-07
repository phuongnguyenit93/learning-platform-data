# Metric name, data points, timestamps, tags, and time series

A metrics graph is not just a list of numbers. Every value needs a quantity, a time, and a context to know what it describes. In Datadog, the metric name identifies the quantity; the timestamp places the data on the time axis; tags and source information distinguish series belonging to different scopes.

Understanding this model helps you write accurate queries, explain why a metric has multiple lines, recognize missing data, and control cardinality. It is also the foundation for building operationally meaningful dashboards and monitors.

This lesson uses the `shop.queue.depth` metric, representing the number of jobs waiting in a queue, as an example. All numbers and sources are illustrative.

## 1. Five components of a measurement

A measurement can be described as follows:

```text
Metric name: shop.queue.depth
Source: worker-host-a
Timestamp: 2026-11-29T03:00:00Z
Value: 7
Tags:
  env:prod
  service:checkout-api
  region:ap-southeast-1
  queue:payment
Meaning: number of jobs waiting at the time the source measured
Unit: job
Type: gauge
```

| Component | Role |
| --- | --- |
| Metric name | Identifies the quantity to observe |
| Value | Numeric value of the measurement or source aggregation |
| Timestamp | Places the value in time |
| Tags | Describes the classification dimensions of the data |
| Source/context | Helps distinguish the resource or emission source in the collection model |

The metric type and unit help interpret the value. The number `7` has different meanings if it is 7 waiting jobs, 7 requests in an interval, or 7 milliseconds.

Not all metric types are stored and processed as a simple scalar. Distribution data can retain aggregated information of multiple observations via its own mechanism. The point-and-series model in this lesson primarily helps understand common scalar metrics, and then needs to be combined with the specific data type.

## 2. Metric name: the name of the quantity

### 2.1. A name needs a stable meaning

`shop.queue.depth` answers "which quantity is being measured", not the entire "where is it measured". Environment, service, region, and queue can reside in tags.

A metric name contract should describe:

```text
Name: shop.queue.depth
Meaning: number of jobs waiting
Type: gauge
Unit: job
Source scope: one queue per collection design
```

If one submission is the number of waiting jobs and another is the number of jobs processed since startup, the same name will contain two incompatible meanings.

### 2.2. Separate quantity identity from fluctuating values

A structured way to organize names:

```text
shop.queue.depth
shop.queue.oldest_job_age
shop.checkout.requests
```

You can use a naming convention with letters, numbers, dots, and underscores suitable for the collection pipeline. Check the actual naming rules and normalization supported by Datadog.

Do not append each request ID, customer ID, or timestamp to the metric name. Individual values will create many names that are unhelpful for aggregated queries and make the number of metrics hard to manage.

### 2.3. Identical names do not prove identical units

Two sources both emitting `shop.request.duration`, where one sends seconds and the other sends milliseconds, will produce data that is difficult to interpret. If the sources share the same context, the issue is even harder to notice because the values may sit on the same series.

Standardize units in the source contract. Changing the unit display label does not automatically convert numbers that have already been sent.

### 2.4. Renaming creates a new identity

If you switch from `shop.queue.depth` to `shop.queue.pending_jobs`, queries and monitors using the old name will not automatically recognize this as the same quantity.

When renaming, you need a plan for migrating configurations and reading history. Do not assume historical data will be retroactively renamed just because the application started emitting the new name.

## 3. Data points: values tied to time

For a scalar metric, a data point can be thought of as:

```text
(timestamp, value)
```

For example:

```text
(03:00:00Z, 7)
(03:00:10Z, 2)
(03:00:20Z, 9)
```

These three points belong to the same series if their metric name, source, and identifying context do not change.

### 3.1. A point is not necessarily an event

A CPU value may be a statistic over a measurement interval. A count may count multiple events within an interval. A distribution point may represent multiple observed values.

Therefore, counting the number of points on a graph does not yield the number of requests. Each data type needs a contract on how the value is formed.

| Example value | Meaning to know |
| --- | --- |
| Gauge `7` | Measured state, such as 7 waiting jobs |
| Count `20` in an interval | 20 occurrences per the source definition |
| Rate `2` requests/second | Time-normalized rate |
| Percentile value | A statistic of a defined distribution |

Do not divide a rate by time again just because it appears at a point with a timestamp. Similarly, do not treat a count for an entire interval as a per-second value without an appropriate conversion.

### 3.2. Value 0 is meaningful data

For queue depth, a value of 0 states that the source measured and found no waiting jobs within its scope.

Having no new points may mean the source stopped, the collection pipeline failed, no data was emitted, or the source policy only sends under certain conditions. It does not automatically mean the queue is empty.

### 3.3. Invalid values need to be handled at the source

Missing data, non-numeric strings, or non-finite values should not be arbitrarily turned into 0. Acceptance or rejection behavior depends on the ingestion pipeline, but the source must have a clear policy.

A custom check that cannot read the queue should report a collection issue instead of sending a gauge of 0 just to put points on a graph. A falsely healthy metric is more dangerous than a properly identified gap.

## 4. Timestamp: placing data at the right time

### 4.1. Measurement time and arrival time differ

A measurement may go through:

```text
Time the source measures
  → time the Agent reads or receives
  → time it is sent
  → time Datadog ingests
  → time it becomes queryable
```

The data timestamp and the time the data appears in the UI may differ. Retries or backlogs can cause data to arrive late.

When comparing with logs, traces, or deployment events, you need to know the timestamp source and clock reliability.

### 4.2. Use unambiguous time

ISO 8601 format specifying UTC or an offset helps communicate clearly:

```text
2026-11-29T03:00:00Z
2026-11-29T10:00:00+07:00
```

The two notations above represent the same point in time. The UI can display according to the user's timezone without changing the actual point in time.

An API or library may require a Unix timestamp in a specific unit. Confusing seconds with milliseconds shifts the timestamp number by a factor of 1,000. You must use the format and unit required by the ingestion pipeline.

### 4.3. Clock skew makes data hard to find

If a source sets timestamps into the future or unexpectedly far into the past, the data may fall outside the query window or be rejected by the ingestion pipeline according to its limits.

Do not assume every metrics API allows backfilling arbitrary historical data. Backfill capability and timestamp limits depend on the data type, product, and ingestion method.

When you just sent a metric and cannot see it, in addition to network and authentication, check the clock, timestamp, and the time range being viewed.

### 4.4. Arrival order is not necessarily chronological order

A point with an older timestamp may arrive after a newer point due to retries or multiple transmission paths. The system handles late-arriving data according to its capabilities.

Also do not assume multiple points with the same timestamp will always be kept as separate records or follow a single overwrite rule. When designing a source capable of duplicate submissions, understand the semantics of the collection pipeline and metric type.

## 5. Tags: the dimensions of data

Tags provide context in `key:value` form:

```text
env:prod
service:checkout-api
region:ap-southeast-1
queue:payment
```

The metric name identifies the quantity, while tags split the quantity into meaningful groups. The same queue depth metric can have multiple queues, regions, or environments.

### 5.1. A tag needs a clear meaning

`env` describes the environment; it should not sometimes be `prod` and other times a cluster name. `queue` describes the name of the measured queue, not the ID of each job.

A standardized set of values makes queries reliable. If the same environment has values `prod`, `production`, and `prd`, users must know every variant or they will miss data.

### 5.2. Tag order does not create a different meaning

The following two sets have the same contextual content:

```text
env:prod,service:checkout-api,queue:payment
queue:payment,env:prod,service:checkout-api
```

Do not use list order to identify a source or represent business priority. Identity depends on the contextual content, not the presentation order of an example line.

### 5.3. Changing tag values can create a different series

`version:release-42` and `version:release-43` distinguish two contexts. When a new version emits data, it can create corresponding series; old data retains its previous context according to retention policies.

Renaming a team, queue, or service can also affect queries and history. Do not treat changing a tag as merely relabeling all existing points.

### 5.4. Do not assign tags when the relationship is unfounded

A host running multiple services should not be treated as the CPU of a single service. A metric for an entire shared database does not automatically belong to the namespace of one calling application.

Assigning incorrect tags makes results look specific but inaccurate. It is better to keep the source scope clear and correlate through appropriate dimensions.

## 6. Time series: points of the same identity

In the common scalar model, a series identity can be pictured as comprising:

```text
Metric name + associated source/host + tag set
```

Source and context details depend on the collection pipeline. Some data is not tied to a host in the same way; not every metric has to correspond to a physical machine.

Example of three series:

| Series | Name | Source | Distinguishing tags |
| --- | --- | --- | --- |
| S1 | `shop.queue.depth` | `worker-host-a` | `env:prod`, `queue:payment` |
| S2 | `shop.queue.depth` | `worker-host-b` | `env:prod`, `queue:payment` |
| S3 | `shop.queue.depth` | `worker-host-a` | `env:prod`, `queue:email` |

S1 and S2 differ by source; S1 and S3 differ by queue. They share the same metric name but are not the same series.

### 6.1. Many points do not mean many series

If S1 sends a value every 10 seconds for an hour, the number of points increases, but the series identity remains unchanged.

If each point is attached to a new request ID as a tag, the identity changes continuously and the number of series can grow. This is the difference between data density over time and cardinality.

### 6.2. One point on a graph can combine multiple series

Suppose the data is:

| UTC Timestamp | S1 | S2 |
| --- | --- | --- |
| 03:00:00 | 7 | 3 |
| 03:00:10 | 2 | 4 |
| 03:00:20 | 9 | 5 |

If you take the average between S1 and S2 at each timestamp in the illustrative model, you get values 5, 3, and 7. If you take the sum, you get 10, 6, and 14.

Both operations are arithmetically correct, but they answer two different questions. Syntactic or arithmetic correctness does not guarantee operational correctness.

### 6.3. Understand whether sources double-measure

If S1 and S2 both read the same shared queue, summing can double-count the backlog. If they measure two independent queues, summing may be the required quantity.

You need to know which resource each series represents before choosing an aggregation. Tags help distinguish them, but do not by themselves prove two sources are independent.

## 7. Two axes of aggregation: across series and over time

### 7.1. Aggregation across series

This is combining sources within the same query scope. For example:

```text
avg:shop.queue.depth{env:prod,service:checkout-api}
```

The scope selects all series matching env/service and then applies the average according to query semantics. If grouping by region:

```text
avg:shop.queue.depth{env:prod,service:checkout-api} by {region}
```

The result can be multiple lines, each aggregating one region group.

The tag used for grouping must exist on the data in a supported way. A missing tag does not automatically mean the source belongs to a default region.

### 7.2. Aggregation over time

A long graph needs to group multiple points into wider intervals for display and querying. Given S1's three values of 7, 2, 9:

| Operation on illustrative set | Result | Readable meaning |
| --- | --- | --- |
| Average | 6 | Average of the three equally weighted samples in the example |
| Max | 9 | Peak among the observed samples |
| Last value | 9 | Last sample in the set chronologically |
| Arithmetic sum | 18 | Sum of snapshots, not automatically the number of distinct jobs |

The table explains arithmetic meaning, not that every query option applies the same way. With real data, measurement interval, weighting, and metric type determine the appropriate aggregation.

Summing queue depth snapshots over time usually does not give the number of jobs processed. One job may remain waiting across multiple measurements and be counted multiple times.

### 7.3. Graphs change when the window changes

When switching from 15 minutes to several days, the aggregation width can change. A short spike may be smoothed out in a wide average, while max preserves the spike without describing the duration of impact.

Before concluding the system has changed, check the window, rollup, aggregation, and tag scope.

### 7.4. Group by does not alter source data

Removing group by makes the graph have fewer lines, but does not automatically reduce the number of emitted source series. Changing `avg` to `sum` also does not change the metric contract in the application.

Distinguish display/query optimization from collection or data management changes. They act at different stages.

## 8. Cardinality: number of distinct series identities

Cardinality relates to the number of distinct values and context combinations. For scalar metrics, the more combinations of name/source/tags appear, the more series can be created.

Suppose a metric name has:

```text
2 environments × 4 services × 3 queues
```

If all combinations are emitted, these three dimensions alone can create up to 24 combinations before considering sources and other dimensions. The actual number may be lower because not every service has every queue or environment.

Do not multiply every dimension mechanically if there are dependencies between them. You need to measure the combinations that actually appear.

### 8.1. Comparing two designs

| Design | Behavior |
| --- | --- |
| Stable metric, cataloged env/service/queue tags | Comparable over time and purposefully groupable |
| Name containing request ID or new tag per request | Number of identities grows continuously, hard to use for normal aggregation |

Detailed identifiers can be useful in logs/traces. They do not need to become a dimension of every metric.

### 8.2. Point count, series count, and cost are separate quantities

Increasing measurement cadence can increase point count. Adding a high-cardinality tag can increase series count. How usage or cost is accounted for also depends on the product and actual configuration.

Do not estimate solely by the number of metric names. One name can create very many series; many points of one series are also not equivalent to many different names.

## 9. From source data to a queryable point

A typical series may pass through:

```text
Measurement source
  → library or integration
  → Agent/collector
  → batching and conversion by data type
  → sent to Datadog
  → stored and served for queries
```

One source message does not necessarily correspond to one displayed point. For example, multiple gauge submissions within a processing interval may be reduced according to gauge semantics; a counter may be time-normalized; distribution data has its own aggregation.

Therefore, when the graph value differs from the number just sent, check the metric type, send cadence, batching, source context, and query—not just the network.

### Data contract at each stage

A conceptual description might look like:

```yaml
metric_contract:
  name: shop.queue.depth
  type: gauge
  unit: job
  meaning: jobs_currently_waiting
  required_context:
    - env
    - service
    - queue
  source_scope: one_defined_queue_per_measurement
  missing_data: not_equivalent_to_zero
```

This is a design document, not a Datadog API payload. It helps the application, the Agent, and query writers share the same understanding.

## 10. How to read a graph methodically

Before using a graph to make decisions, check:

1. **Name:** which quantity is being measured?
2. **Type and unit:** is the value a snapshot, count, rate, or another statistic?
3. **Source:** which host, container, service, or resource?
4. **Tags:** do the filters match the right environment and scope?
5. **Time:** are timestamp, timezone, and latency understood properly?
6. **Across series:** how is it summed, averaged, or grouped?
7. **Over time:** over what window is it aggregated?
8. **Missing data:** what might gaps and interpolation be hiding?
9. **Semantics:** do sources double-measure the same resource?
10. **Limits:** is there sampling, aggregation, or unseen data?

You do not need to write down all ten items for every view. When a result is anomalous or used for critical alerting, these questions help verify the basis of the conclusion.

## 11. Common misconceptions

| Misconception | Appropriate understanding |
| --- | --- |
| One metric name is one single series | One name can have multiple sources and tag combinations |
| Each point is one request | A point can aggregate multiple observations or represent a state |
| No points means 0 | Missing data has many causes |
| Sending 7 means every graph must show exactly 7 | Time bucketing, multiple sources, and aggregations apply |
| Changing the display unit changes the source value | Numeric values must be converted per the appropriate contract |
| Changing a tag updates all history | Historical data can retain old context |
| Having multiple lines means the metric is duplicated in error | They can be valid distinct series; inspect the sources |
| Removing group by reduces collected cardinality | It changes presentation, not automatically the data source |
| Averaging all rates/p95s yields the overall value | Rates and percentiles require proper aggregation |
| Timestamp is when data arrives on screen | It can describe an earlier measurement time |

## 12. Hands-on exercise: building and reading time series

Choose a synthetic metric or a source you are permitted to observe.

1. Write down the metric's name, type, unit, and meaning.
2. Record at least three points of the same identity with clear timestamps.
3. Add a different source or tag value to create a second series.
4. Point out what is identical and different in the identities of the two series.
5. Write a query filtering the correct environment and service.
6. Compare an overall aggregated result with a grouped result.
7. Change the time window or aggregation and explain the difference.
8. State a missing-data scenario distinct from a zero value.
9. Estimate possible tag combinations and compare against actual combinations.
10. Choose a granular tag that should not be added to the metric and explain a better place to store it.

The output should demonstrate which series a point belongs to, at what time, and how the query turned the series into a graph. Once you grasp this model, you can read metrics in Datadog with full context instead of interpreting a number detached from its source, time, and aggregation.