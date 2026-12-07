# Metric Query Structure and Tag Filtering

A good metric query must answer: what quantity is being measured, which sources data is taken from, and how they are aggregated. Valid syntax is only the first step; a graph with a data line can still answer the wrong question if the wrong scope or aggregation is chosen.

This lesson walks through reading Datadog metric query structure, filtering by tags, using Boolean conditions and wildcards, and verifying results with a small dataset. Metrics starting with `learning.` are hypothetical names for learning; they only have data if you have created the corresponding sources in a test environment.

## 1. Start from a Concrete Question

Suppose the operations team needs to know: "How many pending checkout tasks are in each region in production?". The question already contains the necessary decisions:

| Question component | Query decision |
|---|---|
| Number of pending tasks | Queue depth metric |
| Checkout | Filter `service:checkout-api` |
| Production | Filter `env:prod` |
| Each region | Group by `region` |
| Total of separate worker queues | Use sum across sources within each group |

A corresponding query:

```text
sum:learning.work.queue.depth{env:prod,service:checkout-api} by {region}
```

The example assumes each worker measures a separate queue. If workers all report the length of **a single shared queue**, summing those numbers would double-count. To choose the right aggregation, you must understand which sources produce the metric and whether the sources overlap.

The name `queue.depth` alone is not enough to decide whether to use `sum`, `avg`, or `max`. The meaning of the data and the operational question determine the choice.

## 2. Reading the Query Skeleton

A common skeleton is:

```text
<space_aggregator>:<metric_name>{<tag_filter>} by {<group_keys>}<optional_functions>
```

This is an explanatory skeleton for typical timeseries queries; not every metric type or every product has the same set of operations.

A fuller example:

```text
avg:system.cpu.user{env:prod,service:checkout-api} by {host}.rollup(avg,60)
```

| Part | Meaning in the example |
|---|---|
| `avg:` | Aggregation of source series within each group |
| `system.cpu.user` | Name of the metric to retrieve |
| `{env:prod,service:checkout-api}` | Data source scope |
| `by {host}` | One result group for each matching host value |
| `.rollup(avg,60)` | Requests time aggregation by average in 60-second buckets, subject to query limits |
| UI time range | Determines the period to view; not inside the tag filter in the example |

In Metrics Explorer or the graph editor, you can select the metric, scope, aggregation, and grouping via the UI. Code mode helps you review the final expression. [Querying in Datadog](https://docs.datadoghq.com/dashboards/querying/).

The two pairs of curly braces have different responsibilities. The braces right after the metric name contain the conditions selecting data; the braces after `by` contain the key names used for grouping. In the grouping section, write `region`, not `region:us-east-1`.

## 3. Metric Names and Tag Scope

A metric can have many time series from different hosts, containers, or tag sets. The metric name selects the quantity, while tags select the relevant slice of data.

```text
avg:system.cpu.user{*}
```

`{*}` is a scope not restricted by tags in this expression. It does not prove that every host in the organization is reporting the metric or that you are viewing the right organization.

Narrowing by one tag:

```text
avg:system.cpu.user{env:prod}
```

Adding a second tag:

```text
avg:system.cpu.user{env:prod,service:checkout-api}
```

Two positive conditions separated by a comma require a source to match both. This is the production scope of checkout, not the union of all production and all checkout.

You need to verify that the actual metric has those tags. A service known in APM does not automatically guarantee every host metric has a corresponding `service` tag. A tag attached to a dashboard or monitor as asset metadata is also not automatically attached to the metric points the asset queries.

Before adding a filter, check the metric name, sources, data type, unit, and existing tags in the Metrics Catalog or the metric selector. Do not infer tags solely from machine naming conventions.

## 4. A Dataset to Verify Results Yourself

Suppose at a given time bucket, each host below has exactly one valid gauge value for `learning.work.queue.depth`:

| Host | env | service | region | queue depth |
|---|---|---|---|---:|
| worker-a | prod | checkout-api | us-east-1 | 4 |
| worker-b | prod | checkout-api | us-east-1 | 8 |
| worker-c | prod | checkout-api | eu-west-1 | 2 |
| worker-d | staging | checkout-api | us-east-1 | 10 |
| worker-e | prod | payment-api | us-east-1 | 6 |

The queues are independent in this example. There is no missing data, interpolation, or multiple samples in the bucket to complicate the calculation.

First query:

```text
sum:learning.work.queue.depth{env:prod,service:checkout-api}
```

The scope leaves worker-a, worker-b, and worker-c. The result is `4 + 8 + 2 = 14`.

Second query:

```text
avg:learning.work.queue.depth{env:prod,service:checkout-api}
```

Same scope, but averaging across sources, the result is `14 / 3`, approximately `4.67`. This is the average queue depth of the selected workers.

Third query:

```text
sum:learning.work.queue.depth{env:prod,service:checkout-api} by {region}
```

The result has two groups: `us-east-1 = 12` and `eu-west-1 = 2`.

Fourth query:

```text
sum:learning.work.queue.depth{env:prod} by {service}
```

The result has `checkout-api = 14` and `payment-api = 6`. The staging worker is not selected.

These small calculations are a way to check query meaning. When working with real data, you also need to consider time buckets, absent sources, and how the metric is collected.

## 5. Filtering and Grouping Are Two Different Operations

Compare:

```text
sum:learning.work.queue.depth{env:prod,service:checkout-api}
```

with:

```text
sum:learning.work.queue.depth{env:prod,service:checkout-api} by {region}
```

Both queries select the same set of sources. The first query combines them into one result; the second keeps separate results by region.

If you add a region filter:

```text
sum:learning.work.queue.depth{env:prod,service:checkout-api,region:us-east-1} by {region}
```

The scope only leaves the selected region. `by {region}` does not pull other regions back in; it only groups the data remaining in scope.

You can group by multiple keys:

```text
sum:learning.work.queue.depth{env:prod} by {service,region}
```

Each service and region combination that has data forms a group. With the hypothetical table, there are three groups: checkout/us-east-1, checkout/eu-west-1, and payment/us-east-1.

This is not a request to generate every possible combination of the two tags. Having no data for payment/eu-west-1 should not be assumed to mean the system confirmed the queue in that combination is 0.

Datadog calls combining and grouping across sources space aggregation. Common functions include `avg`, `sum`, `min`, and `max`; depending on the metric type, the options may differ. [Metrics Explorer](https://docs.datadoghq.com/metrics/explorer/).

## 6. Boolean Conditions: AND, OR, NOT, and IN

For long filters, use Boolean keywords and parentheses to make the intent easy to read. The following examples use one consistent style within each filter.

### Combining with AND

```text
sum:learning.work.queue.depth{env:prod AND service:checkout-api}
```

This filter has the same intent as two positive conditions separated by a comma in the previous examples.

### Selecting One of Multiple Values with OR

```text
sum:learning.work.queue.depth{env:prod AND (service:checkout-api OR service:payment-api)}
```

Parentheses indicate that the production condition applies to both services. When a filter contains multiple operators, write parentheses instead of relying on the reader remembering operator precedence.

Another expression:

```text
sum:learning.work.queue.depth{(env:prod AND service:checkout-api) OR (env:staging AND service:payment-api)}
```

The expression selects checkout in production or payment in staging. It is not equivalent to taking both services in both environments.

### Selecting Multiple Values for the Same Key with IN

```text
sum:learning.work.queue.depth{env:prod AND service IN (checkout-api,payment-api)}
```

`IN` expresses a set of values for the same key without repeating multiple OR conditions.

### Excluding with NOT or NOT IN

```text
sum:learning.work.queue.depth{env:prod AND NOT service:payment-api}
```

Or excluding multiple regions:

```text
sum:learning.work.queue.depth{env:prod AND region NOT IN (eu-west-1,ap-southeast-1)}
```

Datadog supports these Boolean operators for metric filters. With symbol syntax, `!` is used for exclusion and commas combine conditions. Keep expressions clear and check the query generated by the editor. [Advanced Filtering](https://docs.datadoghq.com/metrics/advanced-filtering/).

An important mistake is writing:

```text
sum:learning.work.queue.depth{env:prod,env:staging}
```

intending to get production or staging. For a source with a single env value, those two positive conditions require both values at the same time. Use `env IN (prod,staging)` to express the intent of choosing either one.

A tag can exist with multiple values in certain collection pipelines. Therefore, do not use a strange result to conclude that commas automatically turn into OR; check the actual tag set of the source.

## 7. Wildcards for Filtering by Value Patterns

The wildcard `*` is useful when tag values follow a naming convention.

| Value filter | Intent |
|---|---|
| `service:checkout-*` | Service value starting with checkout- |
| `service:*-canary` | Value ending with -canary |
| `region:*east*` | Value containing east |

Example:

```text
sum:learning.work.queue.depth{env:prod AND service:checkout-*} by {service}
```

If `service:checkout-batch` appears later, this query may include the new service. Wildcards reduce maintenance effort, but at the same time allow the scope to change depending on how tags are named.

If you want to compare two specific defined services, choose `IN` with an explicit value set. If you want to track an entire family of services governed by a naming convention, a wildcard may be appropriate.

Do not use wildcards as a way to hide tag errors. If `checkout-api`, `checkout_api`, and `checkoutapi` all exist due to inconsistent configuration, an overly broad expression can make the dashboard look fine while making the scope hard to explain. Fix the convention at the source when needed.

Metric tag value wildcards are not synonymous with arbitrary regular expressions. Check the actual selected values in the UI, especially before putting a query into an alert.

## 8. Choosing the Aggregation Based on Data Meaning

Still using the scope of three production checkout workers:

| Aggregation | Hypothetical value | Appropriate question |
|---|---:|---|
| `sum` | 14 | How many total tasks are waiting across separate queues? |
| `avg` | 4.67 | How many tasks are waiting on average per worker? |
| `max` | 8 | How many tasks does the busiest worker have? |
| `min` | 2 | How many tasks does the least busy worker have? |

An average line can hide an anomalous source. If many workers have a queue of 0 and one worker has a very large queue, the average does not replace looking at max or splitting by host.

Conversely, summing CPU usage percentages across multiple hosts usually does not answer "what average percentage of CPU is the fleet using?". Even a simple average may not reflect capacity-weighted utilization when hosts have different CPU counts. You must know the unit and weights before interpreting.

For count or rate, the `sum:` at the start of the expression aggregates sources within each group. It does not automatically mean "total of all events in the viewed time range". Whether you want a rate or a window sum also depends on the metric type, modifiers, and time aggregation.

For latency, the average of instance averages is not by default equal to the average latency across all requests. An instance handling 10 requests and an instance handling 10,000 requests have different weights. A correct tag filter is a necessary condition; the statistical model must still be right.

## 9. Distinguishing Time Aggregation from Source Aggregation

In the expression:

```text
sum:learning.work.queue.depth{env:prod,service:checkout-api} by {region}.rollup(avg,60)
```

`sum:` describes how sources are aggregated by region group. `.rollup(avg,60)` describes how points are aggregated over time. These two operations do not replace each other.

Datadog performs time aggregation in the query, then space aggregation and grouping according to the query structure. A line on a graph does not mean each point is a raw sample sent from the application. [Metric Query Structure](https://docs.datadoghq.com/metrics/).

For example, a host reports 2, 10, and 3 in one bucket. Bucket average and bucket maximum answer two different questions:

- Average describes the typical level in the bucket based on present samples.
- Maximum keeps the largest value observed in the bucket.

When selecting a longer time range, Datadog may use a coarser rollup for display. Requesting 60 seconds does not force the system past the query's rollup limits. [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/).

In your first practice exercises, keep the time range, graph type, and rollup unchanged when comparing filters. If you simultaneously change the time range from 15 minutes to one month, it is very hard to tell whether a change came from scope or from resolution.

## 10. Tag Filtering Is Not Numeric Value Filtering

Conditions inside `{...}` select series by tag. It is not a place to write an arbitrary comparison against the measurement:

```text
sum:learning.work.queue.depth{env:prod} by {host}
```

This expression can be used to view queue depth by host. To find sources with large values or set alert thresholds, use the appropriate visualization capability, function, or monitor configuration after selecting the right metric and scope.

Do not put a condition like `queue_depth>100` inside tag braces expecting Datadog to interpret it as the current metric value. A tag `queue_depth:100`, if it exists, is just a submitted label, not a comparison against the measured point.

A filter in a graph only affects the queried and displayed data. It does not remove tags at the source, does not stop the Agent from collecting, and does not automatically reduce ingested data.

## 11. Dashboard Variables and Selected Scope

A dashboard can declare template variables, such as an `env` variable bound to the env tag key and a `service` variable bound to the service key. When those variables exist, a query often looks like:

```text
sum:learning.work.queue.depth{$env,$service} by {region}
```

The names `$env` and `$service` reference dashboard variables, not operating system environment variables. They do not work as a pre-defined filter everywhere just because you type a `$` sign.

Template variables can apply to selected widgets and have default values. When viewing or sharing a dashboard, check the current selections along with the time range; two people looking at the same dashboard with different scopes selected can see different results. [Template Variables](https://docs.datadoghq.com/dashboards/template_variables/).

Test both specific values and broad selections like `*`. A widget title "Production queue" is not enough to guarantee it only fetches production if the env variable currently selects all environments.

When copying a query to a place without those variables, replace them with explicit filters or create the corresponding configuration. Read back the effective expression rather than relying solely on the displayed label.

## 12. Same Platform, Different Query Contexts

The three operations below do not share the same full syntax:

| Context | Primary inputs |
|---|---|
| Timeseries metric query | Metric name, scope, aggregation, grouping, and functions |
| Log or trace search | Event search syntax and corresponding attributes |
| Metric monitor | Metric expression with evaluation window, evaluation method, and threshold by monitor type |

For example, a log filter like `@http.status_code:500` does not automatically become a metric tag with the same name. To filter a metric by status code, the appropriate tag must exist on the metric and you must use its actual key name.

Datadog has different syntax families for metrics and event-based products. Consult the right documentation for where you are working. [Product-Specific Search](https://docs.datadoghq.com/getting_started/search/product_specific_reference/).

A working graph is also not yet a complete monitor. When moving to alerting, you also have to choose the evaluation window, how to aggregate within the window, alert grouping, and missing data handling. Keep basic querying focused on getting the right data before adding those decisions.

## 13. Investigating When a Query Has No Data

Start with a simple expression:

```text
avg:learning.work.queue.depth{*}
```

Then add one condition at a time. Each step should clearly answer what changed.

| Observed result | What to verify |
|---|---|
| No data even at broad scope | Correct metric name, organization, time range, and whether sources are sending |
| Has data when broad, disappears after `env:prod` | Does the metric have env, is the value prod or production |
| Disappears after `service:checkout-api` | Is the metric's service tag right and present in the viewed period |
| Present when using tags individually, disappears when combined | Do the tags coexist on a single source |
| Grouping by tag does not yield expected groups | Is that tag on the metric, retained as queryable, and present with data in scope |
| Wildcard pulls too many sources | Value pattern broader than intended or a new service appeared |
| Two widgets differ | Query, template variables, time range, rollup, unit, and display type |
| Graph empty after tag governance change | Check the metric's queryable tag configuration |

A tag sent into the system is not guaranteed to remain a queryable tag if the metric has a Metrics without Limits configuration excluding that dimension from indexing. Distinguish ingested tags from tags retained for querying; do not only edit the search expression. [Metrics without Limits](https://docs.datadoghq.com/metrics/metrics-without-limits/).

Do not treat No Data as a value of 0 without first determining what the missing data means. The source may have stopped sending, tags may have changed, or the filter may have excluded all data. Each case leads to a different operational decision.

When you need to cross-check, record a small set of information: full expression, absolute timestamp, organization, dashboard variable values, and a known sample source. This information is more useful than a screenshot of a graph line without scope.

## 14. Practice Exercises: Reading and Fixing Queries

Use the hypothetical dataset in section 4 or a lab metric with a similar tag structure.

### Exercise 1: Select the Right Environment

Write a query to get the total checkout queue depth in production.

```text
sum:learning.work.queue.depth{env:prod AND service:checkout-api}
```

The result from the table is 14.

### Exercise 2: Compare Regions

Keep the scope above, split by region.

```text
sum:learning.work.queue.depth{env:prod AND service:checkout-api} by {region}
```

The result is us-east-1 equals 12 and eu-west-1 equals 2.

### Exercise 3: Select Two Environments as Intended

Fix the intent "production or staging" using `IN`:

```text
sum:learning.work.queue.depth{env IN (prod,staging) AND service:checkout-api} by {env}
```

The result is prod equals 14 and staging equals 10.

### Exercise 4: Exclude One Region

```text
sum:learning.work.queue.depth{env:prod AND service:checkout-api AND NOT region:eu-west-1}
```

The result leaves 12.

### Exercise 5: Find the Largest Source

```text
max:learning.work.queue.depth{env:prod AND service:checkout-api}
```

The result equals 8, but does not preserve the host name in the output. To know which source has that value, split by host and compare groups or use an appropriate visualization.

After each exercise, state in one sentence the quantity, scope, aggregation, and grouping. If you cannot explain it, do not yet use the expression as the basis for a critical monitor.

## 15. Self-Check Questions

- In what aggregation dimension do `sum:` and `.rollup(sum,60)` differ?
- Does a comma between two positive tag conditions express AND or OR?
- Why does `by {region}` not replace `region:us-east-1`?
- What could cause a query to return data with env and service tags individually, yet return empty when combined?
- Why does summing the lengths of independent queues make sense, while summing multiple replicas reporting the same queue can be wrong?
- How can a wildcard cause scope to expand automatically when the system adds a new service?
- Why does No Data not automatically prove the system has no pending tasks?
- When a tag exists in logs but cannot filter a metric, what needs to be checked?
- Before sharing a dashboard, what selections need to be noted so others see the same scope?

A reliable query needs to be readable as a clear operational question and verified against a small known scope. Only then should you expand the scope, add grouping, and put the result into a dashboard or alert.