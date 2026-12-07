# Cardinality and the Impact of user_id and request_id on Metrics

A request-count metric may only need environment, service, operation type, and outcome. Adding `user_id` splits the metric by each user. Adding `request_id` can create a distinct tag combination for every call. The data still carries the same metric name, yet the number of data series and processing work can grow sharply.

In Datadog, tag design directly affects aggregation, querying, collection resources, and metrics usage. This lesson explains cardinality through concrete combinations, shows why per-user or per-request identifiers are usually unsuitable as dimensions for general operational metrics, and explains how to preserve investigative power through logs or traces.

Numbers in this lesson are illustrative data-combination counts. They are not billing formulas, pricing, or usage commitments for any specific Datadog product.

## 1. Learning objectives

After this lesson, you can:

- Explain cardinality of a single tag and of a set of tag combinations.
- Count distinct series in an example with `user_id` and `request_id`.
- Distinguish metric submission count from metric series count.
- Spot dynamic identifiers hidden inside URLs, error messages, or version.
- Choose bounded dimensions that serve operational questions.
- Keep detailed investigative data in the right place and understand the trade-offs of that choice.
- Verify impact before and after changing tags.

You should know that a metric has a name, value, timestamp, and tags. You do not need to send live data to do the counting exercises.

## 2. Cardinality is the number of distinct values or combinations

For a single tag, cardinality can be understood as the number of distinct values in the scope under consideration.

```text
Tag env has values:
lab, staging, production

Cardinality of env in this dataset: 3.
```

For a metric, what typically matters is the number of distinct identifying combinations, consisting of the metric name and relevant dimensions under the collection model. Host or other metadata may also participate in the series context.

Example of two samples of the same metric:

```text
shop.checkout.requests{env:production,service:checkout-api,status_class:2xx}
shop.checkout.requests{env:production,service:checkout-api,status_class:5xx}
```

They belong to two different combinations because `status_class` differs. Repeatedly emitting samples with the same tag set does not create a new combination merely because the timestamp changes.

### Submission count differs from series count

```text
1,000 submissions, same metric name and same tag set
→ Can still be only one logical series in the example.

1,000 submissions, each with a different request_id
→ Can produce 1,000 logical series under the same remaining conditions.
```

Actual processing and usage calculation depend on metric type, pipeline, evaluation window, and product. This example simply separates two commonly confused concepts.

## 3. Exact counting example with user_id and request_id

Suppose there are:

- One request-count metric name.
- One service, one environment, one route, one host source, and one fixed outcome type.
- 100 users.
- Each user makes 10 requests.
- 1,000 requests total, each request with its own ID.

| Additional tag set | Distinct combinations in example | Why? |
| --- | --- | --- |
| No IDs | 1 | Every request has the same metric dimensions |
| Only `user_id` | 100 | One combination per user |
| Only `request_id` | 1,000 | Each request has its own ID |
| Both `user_id` and `request_id` | 1,000 | Each request belongs to only one user in the assumed set |

The last row is not 100 times 1,000. The dimensions are dependent: a specific request ID is tied to one user ID in the given dataset. Count actual combinations, do not multiply all counts mechanically.

If the same request is recorded from multiple sources with different dimensions, the combination count can differ. Every calculation must state which dimensions are held constant and which time window is considered.

### Multiplication is a potential upper bound, not always reality

A metric with 2 environments, 3 regions, 5 routes, and 2 outcome classes has at most 60 combinations if all combinations occur and no other dimensions are considered.

If each environment runs in only some regions or a route does not produce every outcome class, actual combinations are lower. Adding a very large ID dimension can still increase combinations significantly, yet that theoretical product should not be treated as observed data.

## 4. Why does request_id fragment a metric?

Counters are useful because many events are aggregated into meaningful series. When each request has its own tag, events cannot easily roll up into the same context at collection time.

Illustrative DogStatsD data example:

```text
shop.checkout.requests:1|c|#env:production,service:checkout-api,route:create_order,status_class:2xx,user_id:u123,request_id:r001
shop.checkout.requests:1|c|#env:production,service:checkout-api,route:create_order,status_class:2xx,user_id:u123,request_id:r002
```

The two lines create two distinct tag sets solely because of `request_id`. If the goal is to know the count of successful order-creation requests, that detail is unnecessary for an aggregated metric.

A version oriented toward the operational question:

```text
shop.checkout.requests:1|c|#env:production,service:checkout-api,route:create_order,status_class:2xx
```

Requests of the same kind aggregate under the same dimension set. The ability to find an individual request should be designed via other detailed data, rather than putting every ID into this counter.

### You can still sum across many series, but at a processing cost

High cardinality does not mean every sum query is wrong. If data is complete and the query is right, you can still sum across many series.

The problem is collecting, managing, and querying a huge number of contexts to answer a question that only needed a small dimension set. A large catalog also makes grouping, locating sources, and building alerts harder.

## 5. Impact on collection systems and operations

### More context must be retained and processed

Each combination may require aggregation state, buffered data, or pipeline metadata. When combination counts grow rapidly, CPU, memory, and forwarding volume can increase.

Exact impact depends on implementation, metric type, flush interval, and traffic; there is no single threshold across all Agents or workloads.

### Queries and UI become harder to use

A list of millions of request IDs usually does not help an on-call responder identify an error group. Result limits or top-group displays can leave you viewing only a slice of the dataset.

Limiting the number of lines on a chart does not make the already-collected series disappear. Nor should a top-group subset be used as the denominator for the entire service if the query does not cover all required data.

### Alerts split into too many groups

If a monitor groups by per-request or per-user ID, too many small, low-sample groups can appear without clear operational actions.

A group with a single request has a 0% or 100% error rate, which says little about overall health. Choose grouping dimensions by operational ownership, impact, and required sample size.

### Usage and cost can rise

Custom metrics and pipeline-generated data have product-dependent usage calculations. Tag combination counts, metric types, aggregations, and related settings can all have an effect.

Do not equate one logical series in an example with one billing unit in every case. For example, histograms or distributions have separate mechanics and generated aggregations; inspect the usage model for the actual data type.

## 6. How does user_id differ from request_id?

`user_id` usually has fewer values than `request_id`, yet user counts can still be very large and grow over time. One user can appear across multiple routes, regions, versions, and statuses, generating even more combinations.

Before using user ID as a metric tag, ask:

- Does the operational question truly require a series per user?
- What is the total number of users and combinations over the usage window?
- Can an on-call responder act on this dimension?
- Is the data sensitive or linkable to an individual?
- Is there a more suitable data type or system for detailed analysis?

Bounded use cases exist that require per-entity tracking, yet they need clear budgets and design. Do not include `user_id` as a default tag in shared metrics libraries across all services.

### Hashing IDs does not automatically lower cardinality

If each user ID is turned into a distinct hash without collisions within the usage scope, the number of distinct values stays essentially the same. Strings look less readable yet still create the same dimension count.

Hashing also does not automatically eliminate all data-protection requirements. A value that can be linked back or used to track the same subject still needs appropriate governance.

Truncating IDs until collisions occur can destroy meaning or create hard-to-explain results. If intentionally bucketing into a finite set of buckets, label it clearly as bucketed data, no longer per-user metrics.

## 7. Bounded alternative dimensions

When you need to distinguish behavior across groups, choose bounded, operationally valuable dimensions.

| Need | Dimension to consider | Condition |
| --- | --- | --- |
| Distinguish environment | `env` | Managed value set |
| Distinguish work | Normalized route or job type | Contains no per-item IDs |
| Distinguish outcome | Status class or stable error type | Does not use full dynamic message |
| Distinguish service plan | Plan group or tier | Bounded value set, no unnecessary personal data |
| Distinguish run location | Region or deployment group | Fits the question and collection mechanism |
| Compare releases | `version` | Represents artifact, does not change per request |

Do not add all of these dimensions to every metric. Each dimension needs a concrete question and an impact estimate.

For example, a metric for failed checkouts may need route and outcome class. A metric measuring queue depth may not need HTTP route or user tier.

## 8. Dynamic identifiers can hide under other names

Tags named `user_id` or `request_id` are not the only ones creating high cardinality.

| Data put into a metric dimension | Problem | Normalization direction |
| --- | --- | --- |
| `url:/users/123/orders/987` | IDs inside the path | Route template or operation name |
| `error:timeout for request r001` | Message varies per request | Bounded error category |
| `session:...` | Every session creates a new value | Keep detail in appropriate event data |
| `timestamp:...` | Every timestamp creates a different value | Time is a data axis, not an arbitrary tag |
| `duration:487.312` | Measured value turned into dimension | Emit duration as value or suitable distribution |
| `service:api-pod-abc` | Service renamed per instance | Stable logical service; instance in proper metadata |

Container identifiers, pods, and platform metadata can also have many values. Some pipelines support cardinality levels for automatic metadata; understand which data types are affected.

Do not assume a low-cardinality setting on the Agent will automatically strip every `user_id` or `request_id` explicitly emitted by application code. For instance, cardinality configuration for DogStatsD enrichment must be distinguished from tags placed in the payload by the client itself.

## 9. Keeping investigative detail in logs and traces

Metrics answer questions about counts, trends, and distributions. Logs or traces support investigating a specific event or execution when properly designed and collected.

Illustrative log example:

```json
{
  "timestamp": "2026-02-10T09:00:00Z",
  "service": "checkout-api",
  "env": "production",
  "event": "checkout_completed",
  "result": "success",
  "request_id": "r001",
  "user_ref": "u123"
}
```

IDs in the example are mock data. Storing user references requires appropriate purpose, access permissions, and protection policies. Not every log needs both identifiers.

### Logs and traces also carry cost and limits

Moving IDs out of metrics does not make storing details free. Logs and traces have their own volume, retention, filtering/sampling policies, access controls, and costs.

A sampled trace or filtered log may not be retrievable. If the requirement is full transaction history or exact business accounting, a recording system with appropriate guarantees is needed; do not assume telemetry satisfies that requirement.

### Connecting signal types

Use `env`, `service`, `version`, and time range to narrow scope. For per-request investigation, configure trace context or compatible IDs per supported mechanisms.

An arbitrary field named `request_id` does not automatically create trace correlation in Datadog. Check the format, pipeline, and live data.

## 10. Aggregating accurately after removing an ID dimension

If you drop `user_id` from an error-count metric and a request-count metric, you can still keep totals across the remaining dimensions, provided emission and aggregation are accurate.

A group-wide error rate should be computed from the corresponding counts:

```text
Error rate = total error requests / total requests
```

Do not take a simple average of per-user error rates when request counts differ.

Example:

| User | Requests | Errors | Individual error rate |
| --- | --- | --- | --- |
| A | 1 | 1 | 100% |
| B | 999 | 0 | 0% |

The overall error rate is 1 in 1,000, or 0.1%. Averaging the two individual rates gives 50%, answering a different question and misleading if presented as the service-wide request error rate.

### Percentiles also cannot be summed or averaged arbitrarily

Do not compute a service-wide P95 by averaging per-user or per-instance P95s. When latency distributions are needed, pick a metric type and aggregation method that supports that question.

### Reducing cardinality differs from event sampling

Dropping an ID dimension and aggregating fully over the remaining dimensions can preserve total counts. Randomly dropping events is a different change that can undercount if not backed by an appropriate mechanism.

Do not cut costs by arbitrarily emitting only a fraction of counter increments and treating the result as true total requests. If sampling is used, understand the calculation, error margin, and data scope.

## 11. Dropping group-by does not fix collected data

Suppose a metric is still emitted with `request_id`, while a dashboard aggregates only by `service`. The UI looks simpler, yet the granular combinations may still be ingested and processed.

To reduce cardinality at the source, modify the tag set emitted by the client or pipeline. For features managing tags or indexed dimensions, verify clearly which parts affect ingested data, which affect queries, and how usage is calculated.

Do not infer that "not displaying a tag" means "no more tag cost". Confirm using usage data for the exact product.

Similarly, filtering to only the top 100 groups on a graph does not reduce the underlying metric to 100 series.

## 12. Building a cardinality budget for a metric

A small design specification can include:

```text
Metric name and data type:
Operational question to answer:
Owner:

Allowed tags:
Expected value set or bound for each tag:
Dependent dimensions:
Observed combinations on representative data:
Measurement window:

Sources automatically adding metadata:
Additional data types or aggregations generated:
How usage is tracked:
Threshold for review:

Where per-request details are stored if needed:
Access permissions and detail retention:
```

A budget does not have to start with a perfect number. What matters is explicit assumptions, measuring representative data, and identifying who acts when combinations exceed expectations.

When estimating, do not count only the number of tags. Five tags with small value sets can yield fewer combinations than a single unbounded `request_id` tag.

## 13. Workflow for fixing a high-cardinality metric

### Step 1: identify the metric and emission source

Check which metric is growing in dimensions, which component attaches the tags, and when it started. Tags may come from application code, shared libraries, exporter configuration, or enrichment.

### Step 2: identify questions to preserve

List queries and monitors that must remain intact after the change. If a team relies on per-user data, understand that requirement before removing the dimension.

### Step 3: choose a new tag set

Favor stable, bounded, operationally valuable dimensions. Select an appropriate home for details removed from the metric, or document reduced investigability if details are not retained.

### Step 4: test in a small scope

Use a lab or permitted source. Verify the new metric keeps the right name, unit, type, counts, and critical dimensions.

### Step 5: roll out and monitor

Confirm sources have received the new configuration. Compare combination counts, collection resources, usage data, and accuracy of preserved queries.

### Step 6: explain the transition period

Old series may still fall within the viewing window or usage evaluation window. Do not expect all numbers to drop the instant one deployment updates.

Record the change timestamp and scope of fixed sources. If only part of the workload is updated, remaining sources may continue emitting the old tag.

## 14. Scenario: adding request_id to investigate errors

A team adds `request_id` to every HTTP metric because they want to find failing requests. After a few days, the dimension catalog grows rapidly, yet the overview dashboard only needs service, route, and outcome.

Options to consider:

- Remove `request_id` from the tag set of those operational metrics.
- Keep route as a template and status as a defined value set.
- Use logs or traces carrying IDs for detailed investigation, under appropriate collection and permission policies.
- Confirm total requests and total errors are still collected accurately after the change.
- Update queries relying on the request ID dimension.
- Monitor usage over an appropriate evaluation window.

Do not merely remove group-by on a dashboard or hash request IDs and consider the problem solved. Neither change eliminates granular combinations for the goal here.

## 15. Thinking practice exercise

In one measurement window there are 2,000 requests, 200 users, and one metric. Hold host, environment, route, and outcome type constant. Each request has a unique ID and belongs to exactly one user.

Answer:

1. How many combinations exist with no IDs?
2. If only user ID is added, how many combinations?
3. If only request ID is added, how many combinations?
4. If both are added, why is it not automatically 200 times 2,000?
5. If every ID is hashed while preserving distinct values, what changes about cardinality?
6. If IDs are removed from the metric, what data must be kept elsewhere to locate a specific request?
7. Why can you not infer the bill solely from the results above?

Next, examine an `error_message` tag containing order IDs inside the message. Propose a stable alternative dimension and a way to preserve details for investigation.

The exercise is complete when actual combinations are counted, usage is distinguished from billing, and trade-offs of dropping detailed dimensions are clearly stated.

## 16. Self-check

1. How does the cardinality of one tag differ from metric combination counts?
2. Why does metric submission count not equal series count?
3. How does request ID affect counter aggregation?
4. Why can a hashed user ID still have high cardinality?
5. Which tag names can hide dynamic identifiers?
6. Does removing group-by or limiting top groups on a dashboard reduce collected data?
7. Why must logs and traces be evaluated separately for cost, permissions, and completeness?
8. How does reducing tag dimensions differ from event sampling?
9. What should be checked to confirm a cardinality change worked while keeping numbers accurate?

Answer in terms of operational questions, actual combinations, emission sources, and detailed data to retain. A well-designed metric focuses on dimensions that drive decisions and places per-execution identifiers where they fit the investigative purpose.