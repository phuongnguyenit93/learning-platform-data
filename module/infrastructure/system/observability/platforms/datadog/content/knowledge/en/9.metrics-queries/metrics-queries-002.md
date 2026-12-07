# Space Aggregation and Grouping by Host, Service, and Region

A metric can have many time series because it is emitted from multiple hosts, services, regions, or different tag combinations. When querying, Datadog must determine the set of selected series, how to split them into groups, and the operation to aggregate within each group.

That is space aggregation: "space" here refers to sources and data dimensions, not only geographic location. It differs from combining multiple points across time. Understanding these two axes helps avoid calling a fleet-wide average the value of a single host or calling the sum of CPU percentages system-wide utilization.

This lesson focuses on cross-series aggregation and grouping by host, service, and region. Application metric names used in examples are illustrative data; replace them with metrics and tags that actually exist in your environment.

## 1. Three Steps of a Space Query

A query can be read as three questions:

1. **Filter:** which series are selected?
2. **Group:** by which tags is the selected set split?
3. **Aggregate:** by which operation are values combined within each group?

Example:

```text
sum:shop.worker.queue_depth{env:lab} by {region}
```

| Part | Meaning |
| --- | --- |
| `shop.worker.queue_depth` | Quantity to query |
| `{env:lab}` | Scope of selected series |
| `by {region}` | Split by region |
| `sum:` | Sum values within each group according to query semantics |

Before applying sum, you must know whether each series measures a separate resource or redundantly measures the same resource.

## 2. A Dataset to Calculate by Hand

Suppose at the same timestamp there are four gauge series. Each series measures the number of jobs in an independent queue of the corresponding worker.

| Series | Host | Service | Region | Env | Queue depth |
| --- | --- | --- | --- | --- | --- |
| S1 | `worker-a` | `checkout-worker` | `region-1` | `lab` | 10 |
| S2 | `worker-b` | `checkout-worker` | `region-1` | `lab` | 30 |
| S3 | `worker-c` | `checkout-worker` | `region-2` | `lab` | 20 |
| S4 | `worker-d` | `catalog-worker` | `region-2` | `lab` | 40 |

Here, the independence of the queues is part of the data contract. If four workers all read from one shared queue, the sum of the four values does not have the same meaning.

### 2.1. Without Group By

With all four series:

| Aggregation | Result at illustrative timestamp | Question answered |
| --- | --- | --- |
| Sum | 100 | Total pending work across the selected independent queues |
| Average | 25 | Average queue depth across the four series |
| Min | 10 | Smallest value among the series |
| Max | 40 | Largest value among the series |

Example queries:

```text
sum:shop.worker.queue_depth{env:lab}
avg:shop.worker.queue_depth{env:lab}
min:shop.worker.queue_depth{env:lab}
max:shop.worker.queue_depth{env:lab}
```

Same data, yet each query answers a different question. No single operation is right for every purpose.

### 2.2. Filtering Service Before Aggregating

```text
sum:shop.worker.queue_depth{env:lab,service:checkout-worker}
```

Selects S1, S2, S3 and gives a sum of 60 in the example. S4 is no longer in scope.

A filter condition changes the input set. It does not merely change the display label of the same total.

## 3. Group By Creates Subsets

### 3.1. Grouping by Host

```text
sum:shop.worker.queue_depth{env:lab} by {host}
```

In this dataset, each host has one series, so the results are 10, 30, 20, and 40 per host.

If a host has multiple queues or multiple series with the same name and different tags, sum by host will aggregate them within that host. Therefore, "group by host" does not always mean each line is a single raw measurement.

### 3.2. Grouping by Service

```text
sum:shop.worker.queue_depth{env:lab} by {service}
```

Results:

| Service | Series | Sum |
| --- | --- | --- |
| `checkout-worker` | S1, S2, S3 | 60 |
| `catalog-worker` | S4 | 40 |

This is the view of total backlog by service in the defined independent dataset.

If you change the prefix to `avg:`, the results are 20 for checkout and 40 for catalog. Average by service describes the average across each group's series, not the total pending work of that service.

### 3.3. Grouping by Region

```text
sum:shop.worker.queue_depth{env:lab} by {region}
```

| Region | Series | Sum | Average | Max |
| --- | --- | --- | --- | --- |
| `region-1` | S1, S2 | 40 | 20 | 30 |
| `region-2` | S3, S4 | 60 | 30 | 40 |

Grouping by region includes every service matching the filter. If you want only checkout, you need to filter service before grouping by region.

### 3.4. Grouping by Multiple Dimensions

```text
sum:shop.worker.queue_depth{env:lab} by {service,region}
```

The result has three combinations that actually exist:

| Service | Region | Sum |
| --- | --- | --- |
| `checkout-worker` | `region-1` | 40 |
| `checkout-worker` | `region-2` | 20 |
| `catalog-worker` | `region-2` | 40 |

There is no data for `catalog-worker` in `region-1` in the example. You should not automatically interpret the absence of a group as a measured queue depth of 0 if no source measured and sent that value.

## 4. Grouping Model

```mermaid
flowchart TD
    A[All series of the metric] --> F[Filter by env and target scope]
    F --> G1[Service group checkout]
    F --> G2[Service group catalog]
    G1 --> R1[Checkout, region-1]
    G1 --> R2[Checkout, region-2]
    G2 --> R3[Catalog, region-2]
    R1 --> V1[Apply sum/avg/min/max]
    R2 --> V2[Apply sum/avg/min/max]
    R3 --> V3[Apply sum/avg/min/max]
```

The diagram describes the logic of selection and categorization. It does not claim that every internal engine operation always executes in the exact same physical order.

Dimensions not included in group by may be combined into the same group if they still match the filter. Therefore, before dropping a dimension like host or version, know whether the combined series share the same meaning and can be aggregated.

## 5. Choosing Sum, Avg, Min, or Max by Question

### 5.1. Sum: Total Scale Across Independent Sources

Sum fits additive quantities across sources, such as job counts across independent queues or throughput across non-overlapping instances.

Do not blindly sum:

- Sources reporting the same shared queue.
- Percentage values without a common denominator.
- Local percentiles.
- Data for the same event collected through two overlapping pipelines.

Sum is a mathematical operation, not a guarantee that the input data is additive.

### 5.2. Average: Mean Level Across the Source Set

Average answers the typical level according to the weights of the query and selected data. It can blur a bad source or shift when the number of sources changes.

In the example, checkout has three series while catalog has one. The average across all four series is 25, but the average of the two service results is:

```text
(20 + 40) / 2 = 30
```

The two values differ because services are weighted equally in the second calculation, even though their series counts differ.

Do not combine averages by intuition when groups have different sizes.

### 5.3. Max: Largest Source in Scope

Space max helps spot the worst source for the quantity being viewed. For example, max CPU by region indicates the highest level among matching series in the region at the corresponding query timestamps.

It does not automatically tell you how many sources are bad together, how long that source stayed high, or how large the total load is. You may need an additional view by host or group distribution.

### 5.4. Min: Smallest Source in Scope

Min can be useful when looking for a dipping source, the smallest remaining capacity, or cases where a low value is bad. Its meaning depends on the metric.

A low min queue depth does not prove the entire service has no backlog. It only says the smallest source is low.

## 6. Space Aggregation Differs from Time Aggregation

A query can both aggregate across hosts and aggregate multiple points across time. The two axes answer two different questions.

| Axis | Example |
| --- | --- |
| Space | Taking max CPU across hosts in a region |
| Time | Taking max of one CPU series over one-minute intervals |

A prefix like `max:` in a metric query represents the corresponding space aggregation. It does not automatically mean "max over the last 5 minutes".

A gauge example that combines both:

```text
avg:system.cpu.user{env:prod} by {host}.rollup(avg,60)
```

The query illustrates host grouping and using an average rollup over a 60-second interval according to query capabilities and rules. You need to inspect the window, actual rollup level, and metric type before reading the result.

Do not infer evaluation order or commutativity of all operations from a uniform-data case. When there are missing points, sources updating at different cadences, or different weights, different aggregation orders can yield different results.

### Example of a Short Spike

A host spiking for a few seconds may remain visible in an appropriate max view but get flattened in a wide average rollup. If a dashboard and a monitor use different windows or aggregations, they can differ in results even when reading the same metric.

## 7. CPU by Host and Fleet-Wide CPU

Example of an infrastructure metric that can be queried:

```text
avg:system.cpu.user{env:prod} by {host}
```

You need to know whether the metric has the right tags/env and the source's unit/normalization method. Do not assume host metrics have a service tag or that all host CPU belongs to a single application.

### 7.1. Group By Service Requires Service-Level Meaningful Data

If a host runs multiple services, attaching one generic service name to all host metrics can distort context. To measure a service's resources, you may need process, container, or corresponding application data.

A query with `by {service}` does not automatically create accurate per-application CPU attribution if the source data lacks that relationship.

### 7.2. Averaging Percentages of Hosts with Different Capacities

Suppose under a normalized capacity model:

| Host | CPU capacity | Usage level | Capacity in use |
| --- | --- | --- | --- |
| A | 2 cores | 100% | 2 cores |
| B | 8 cores | 25% | 2 cores |

The unweighted average of percentages is:

```text
(100% + 25%) / 2 = 62.5%
```

The utilization ratio over total capacity in the model is:

```text
(2 + 2) / (2 + 8) = 40%
```

The two statistics have different meanings. A specific CPU metric may use its own normalization rules, so check its definition before applying this calculation to real data.

## 8. Error Rates and Percentiles Do Not Aggregate Like Ordinary Gauges

### 8.1. Error Rates Need a Denominator

Suppose:

| Source | Requests | Errors | Error rate |
| --- | --- | --- | --- |
| A | 1,000 | 10 | 1% |
| B | 10 | 5 | 50% |

The average of the two rates is 25.5%. The rate of the combined request set is:

```text
(10 + 5) / (1000 + 10) ≈ 1.49%
```

If the question is errors across all requests, you need to aggregate the numerator and denominator appropriately. If the question is the average rate across two equally weighted sources, the first number answers a different question.

In Datadog, you can design the corresponding count queries and then use an appropriate formula, keeping the same filter, group by, and window. Do not divide a per-region numerator by a system-wide denominator.

### 8.2. Local Percentiles Cannot Be Averaged into an Overall Percentile

A histogram that already computed p95 at each Agent does not provide the full distribution needed to compute a service-wide p95 by taking `avg` of the percentile suffixes.

If you need a percentile of the merged set of observations, use an appropriate mergeable distribution mechanism, such as a properly configured distribution. With distributions that have percentiles enabled, a percentile query over a scope or group has a different meaning from averaging pre-computed p95 gauges at the source.

Group by helps split the scope, but it does not fix an invalid percentile aggregation.

## 9. Missing Data and Changing Group Composition

### 9.1. No Source Differs from a Source Sending 0

If a worker stops sending, a group average may be calculated over the remaining reporting sources according to query rules. You must not automatically conclude that the worker's workload has dropped to 0.

You need a missing-data policy and collection health signals. A falling average line can be caused by a bad source disappearing from the data rather than the system improving.

### 9.2. Groups Change During Autoscaling

When adding instances, total throughput may rise while average throughput per instance falls. There is no contradiction if load is distributed across more sources.

A changing average queue depth can also reflect a changing number of workers or how queues are partitioned. Look at source count, capacity, and total scale when evaluating efficiency.

### 9.3. Missing Tags Need to Be Checked

Part of a metric having region while another part lacks region makes a grouped view fail to cover what users might be assuming. How missing groups appear depends on the query and product.

Check the tags of actual data. Do not assume missing sources belong to a default region.

### 9.4. Tag Changes Alter Group Composition

Renaming a service or region can create a new group in history. Earlier data may remain under the old name.

When comparing before/after, look at deployment timestamps and metadata changes as well. A disappearing line does not always mean a resource was shut down.

## 10. Choosing the Grouping Level for an Investigation

A commonly useful flow:

```text
Entire service
  → by region
  → by cluster or host
  → by specific source
```

The order may differ by architecture. The goal is to narrow the scope with evidence, not open every combination right from the start.

### Overview Level

Few groups help spot trends and impact scale. Keep in mind it can hide a small yet critical group.

### Comparison Level

Grouping by region or service helps reveal differences between deployment domains. Compare against traffic/capacity to avoid comparing non-equivalent groups.

### Diagnostic Level

Grouping by host or detailed combinations helps locate an anomalous source. A large number of groups can make graphs hard to read; you can filter into a smaller scope after the previous step.

If there are query or display limits, inspect them before taking the sum of visible lines as the system-wide total.

## 11. Group By and Cardinality

Adding more dimensions can increase the number of resulting groups. Only combinations that actually appear generate corresponding data groups; not every theoretical Cartesian product exists.

Group by does not automatically reduce the number of collected series. Removing host from a graph makes the result have fewer lines, yet the source data can still carry host identity.

Distinguish:

| Action | Main impact |
| --- | --- |
| Narrowing filter | Changes the query's dataset |
| Adding/removing group by | Changes how the set is split into results |
| Switching sum/avg/min/max | Changes aggregation across series |
| Changing tags at source | Changes the identity/context of emitted data |
| Changing collection management or dimensions | Acts in the pipeline as supported |

A dashboard with only a single line does not prove the metric has low cardinality.

## 12. Example Investigation of a Service with Rising Backlog

Suppose checkout's total queue depth increases.

1. Filter to the right service and environment.
2. Check sum and average to separate scale from per-source level.
3. Group by region to find where the increase is.
4. Within that region, group by host or the relevant deployment dimension.
5. Check source count, autoscaling, and missing data.
6. Correlate with throughput, errors, latency, logs, and traces for the same scope.

If only one worker has a large backlog, max or a host-level view will clarify more than a service-wide average. If every worker rises together when incoming traffic is high, that is a different story.

After a change, confirm recovery using the same scope and aggregation. Do not compare a sum before with an average after and conclude the queue has dropped.

## 13. Common Mistakes

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Calling space max the max over a time range | Misunderstands aggregation axis | Separate space prefix from time window/rollup |
| Using avg when total scale is needed | Loses the effect of source count | Determine the unit of the question and additivity |
| Summing percentages across all hosts | Produces hard-to-interpret numbers | Check denominator/capacity and metric source |
| Grouping by service on a host metric without service relationship | Wrong resource attribution | Use process/container sources or right context |
| Arbitrarily averaging rates or p95s | Wrong overall conclusion | Keep proper denominator or distribution |
| Ignoring source count during autoscaling | Confuses group changes with performance gains | Compare against source count and capacity |
| Treating missing tag as no resource | Overlooks sources | Check metadata coverage |
| Summing only the displayed lines | May omit groups due to filters/limits | Check the actual result set |
| Removing group by expecting lower ingestion cost | Confuses query with source | Manage cardinality at the right stage |

## 14. Practice Exercises: Calculation and Verification

Use the four-series table at the beginning of the lesson or a lab set with an equivalent contract:

1. Compute sum, avg, min, max of the entire set.
2. Compute results by service, region, and service/region combination.
3. Write the corresponding Datadog queries with real metrics.
4. Cross-check which tags actually exist on each source.
5. Explain why the average of service averages differs from the average of all series in the example.
6. Pick one quantity that can be summed and one quantity that should not be summed naively.
7. Distinguish a space aggregation from a time aggregation.
8. Describe the impact when one source stops sending or a new instance appears.
9. Write how to compute an overall error rate from the appropriate numerator/denominator.
10. Propose a narrowing order when one region shows bad signs.

Learners complete the lesson when they can look at a query and explain the selected series set, the generated groups, and the meaning of the aggregation. When source scope, units, and both space and time axes are well understood, a Datadog graph becomes verifiable evidence rather than an opaque aggregate number.