# Metric Cardinality and Attribute Combinations

In OpenTelemetry, a metric can be recorded with many different combinations of attributes. Each combination of values creates a separate data stream; when sent to a time-series backend, each stream typically becomes a time series or a set of related series. The number of distinct streams is called cardinality. Cardinality grows rapidly when a metric carries attributes with many values, especially per-request IDs such as user ID, session ID, order ID, or full URLs.

High cardinality increases memory usage and aggregation work in the SDK, telemetry payload size over the network, Collector processing load, series counts, and backend storage/indexing costs. It also slows down queries and dashboards, making it hard to keep critical metrics within cost limits. Therefore, metric design must choose attributes with bounded, stable value domains that are genuinely needed for operational questions.

This article explains metric stream identity, cardinality from combinations of Resource and data point attributes, how to estimate series counts, histogram impact, distinguishing metric cardinality from traces/logs, designing bounded dimensions, using route templates and exemplars, filtering/aggregating in the Java SDK or Collector, and measuring and controlling cardinality in production.

## What Is a Metric Stream?

A metric describes a measurement such as request count, processing duration, error count, or resource utilization. A metric can be emitted from multiple Resources and carry multiple data point attributes. These elements determine which stream a data point belongs to.

One way to picture metric stream identity includes:

- Resource: the service, instance, environment, region, or cluster emitting the data.
- Instrumentation scope: name and version of the library creating the metric.
- Metric descriptor: name, data type, unit, and aggregation semantics.
- Data point attributes: measurement dimensions such as method, route, status, or outcome.

Backends may convert a subset of Resource attributes into labels or dimensions. Thus, even if the application adds only a few data point attributes, Resource attributes can still multiply series counts across many services, instances, or environments.

~~~mermaid
flowchart TD
    A["Metric instrument"] --> B["Metric stream"]
    B --> C["Resource attributes"]
    B --> D["Instrumentation scope"]
    B --> E["Metric name / type / unit"]
    B --> F["Data point attributes"]
    C --> G["Distinct stream identity"]
    D --> G
    E --> G
    F --> G
    G --> H["Backend time series / aggregation"]
~~~

For example, the same `http.server.request.duration` metric can have different streams:

| Resource | Data point attributes | Stream |
|---|---|---|
| service=orders, instance=pod-a | method=GET, route=/orders, status=200 | Stream A |
| service=orders, instance=pod-a | method=POST, route=/orders, status=201 | Stream B |
| service=orders, instance=pod-b | method=GET, route=/orders, status=200 | Stream C |

Three distinct combinations produce three distinct streams. Seeing a single metric name in the backend does not mean all data points for that metric reside in one single series.

## Cardinality Is the Number of Distinct Combinations

For a metric, cardinality is generally understood as the number of Resource and data point attribute combinations that actually occur over a time window. If a metric has dimensions with distinct value counts, the product of their value domains yields an upper bound:

\[
\text{Cardinality}_{max} \approx \prod_{i=1}^{n} |\text{Values}(attribute_i)|
\]

When Resource dimensions are included:

\[
\text{Series}_{max} \approx
|\text{Resource combinations}| \times
|\text{Data point attribute combinations}|
\]

This is a theoretical ceiling. Actual series counts are usually lower because not every combination occurs. However, when a system has many services, regions, instances, and request dimensions, the upper bound helps catch designs at risk of exceeding budgets.

Example request metric value domains:

| Attribute | Assumed maximum values |
|---|---:|
| deployment environment | 3 |
| service name | 8 |
| cloud region | 4 |
| service instance | 12 |
| HTTP method | 6 |
| route template | 40 |
| response status | 6 |
| outcome | 3 |

The upper bound is:

\[
3 \times 8 \times 4 \times 12 \times 6 \times 40 \times 6 \times 3
= 4{,}976{,}640
\]

Not every metric uses all of these attributes, and not every combination is valid. Still, the calculation shows how a single metric can produce millions of series if dimensions are added without control.

Removing one dimension with 12 values lowers the upper bound by up to 12x. Replacing raw routes having tens of thousands of values with 40 route templates sharply reduces combinations while preserving grouping by business endpoint.

## Bounded and Unbounded Attributes

Attributes should be evaluated by how many values can appear, how they grow over time, and what analytical value they bring.

| Category | Examples | Characteristics | Recommendation |
|---|---|---|---|
| Bounded | HTTP method, outcome, protocol | Small and relatively stable value domain | Generally suitable as metric dimensions |
| Standard-bounded | HTTP status code, error category | Limited value count but requires normalization | Use standard values, avoid free-form messages |
| Semi-bounded | service instance, pod, region, tenant tier | Can grow when scaling or adding tenants | Evaluate volume, churn, and drill-down needs |
| Unbounded | user ID, session ID, request ID, order ID | Can create a new value nearly every request | Do not use as standard metric dimensions |
| High-cardinality text | full URL, SQL, exception message | Many distinct strings, may hold sensitive data | Normalize or exclude from metrics |

An attribute is not automatically safe just because it currently has few values. For example, `tenant ID` might have a few dozen tenants initially but grow to tens of thousands as the platform scales. Evaluate cardinality against growth plans and maximum instance counts, not just staging data.

### Attributes That Commonly Cause Cardinality Explosions

Avoid attaching the following values to metric data points without explicit limits:

- User ID, customer ID, account ID, session ID.
- Request ID, trace ID, span ID.
- Order ID, payment ID, transaction ID.
- Full URLs with path parameters or query strings.
- SQL statements, exception messages, or free-form error details.
- IP addresses, emails, or usernames.
- Timestamps, random UUIDs, or values generated per request.

These values can be useful in traces or logs to investigate a specific request, whereas metrics are aggregated across dimensions and need bounded combinations. Putting Trace ID in a metric label pushes cardinality close to request volume and breaks aggregation. Use exemplars to link a measurement to a sample trace when supported by the backend.

## Route Templates Instead of Raw URLs

A common mistake is using the actual URL as a dimension. Two requests:

- /orders/10001
- /orders/10002

belong to the same route template `/orders/{orderId}`. If the metric uses raw URLs, every order ID adds a new series. With route templates, requests are grouped under a stable endpoint.

| Avoid | Use instead | Reason |
|---|---|---|
| /users/8f1... | /users/{userId} | Eliminates per-request variable IDs |
| /orders/10001/items/2 | /orders/{orderId}/items/{itemId} | Preserves endpoint structure |
| /search?q=phone | /search | Keeps query strings out of dimensions |
| JDBC URL with specific database/session | Normalized database or pool name | Avoids endpoints with varying values |
| Full exception message | error.type or error.category | Groups errors into stable types |

In HTTP semantic conventions, `http.route` represents the route template when provided by the framework. Prefer normalized routes from instrumentation rather than parsing raw URLs manually. With Spring MVC, route templates may come from framework instrumentation; verify actual metrics and tags to confirm dimensions do not contain path parameters.

Do not replace a raw URL with an arbitrary truncated string that still keeps query parameters or identifiers. Normalize where route structure is known, then verify exported values in the backend.

## Resource Attributes Also Contribute to Cardinality

Resource attributes describe the source emitting telemetry. Attributes like `service.name`, `deployment.environment.name`, `cloud.region`, and `service.instance.id` are often useful for operational analysis. However, each new Resource value can add series for every metric emitted from that Resource.

Notes to consider:

- `service.name` should remain stable per logical service, not change per request.
- `service.instance.id` distinguishes concurrent running instances, though high instance churn increases series churn.
- `deployment.environment.name` should use standard values such as `production`, `staging`, `development`.
- `cloud.region` and `cluster` should use stable codes, avoiding arbitrary hostnames or very short-lived node names unless needed.
- Do not put per-request tenant values onto the Resource of a multi-tenant JVM; the Resource is shared across telemetry of the entire process.

Do not strip all Resource attributes just to reduce series. Missing service/instance identity can cause backends to merge independent sources into one series, causing collisions or losing per-instance visibility. Choose dimensions deliberately and verify how your exporter/backend maps Resource attributes to labels.

## How Histograms Multiply Series Counts

Histograms record value distributions rather than just an average. In OTLP, one Histogram data point can hold bucket counts, sum, and count for one combination of attributes. When converted to Prometheus classic histograms, each bucket typically becomes a separate series, plus series for sum and count.

If a histogram has `B` finite bucket boundaries, a Prometheus classic histogram typically creates `B + 1` bucket series due to the `+Inf` bucket, plus series for sum and count. That totals around `B + 3` series per label combination. For example, 10 finite boundaries can create 13 series, depending on exporter/backend representation.

If a duration metric has 1,000 dimension combinations and 13 series per combination, classic histogram series count can be roughly 13,000. Therefore, histograms must be budgeted separately for cardinality.

Do not cut bucket counts arbitrarily if that loses resolution in critical latency regions. Choose boundaries from SLOs and real distributions, remove low-value dimensions first, and evaluate histogram cost after backend conversion.

Native histograms or OTLP-native backends may represent histograms differently from classic Prometheus series. Verify your backend/exporter semantics instead of applying a `B + 2` multiplier to every system.

## How Cardinality Differs from Volume and Metric Count

Three concepts are often confused:

| Concept | What it measures | Example |
|---|---|---|
| Metric count | Number of distinct metric/instrument names | 80 metric names |
| Cardinality | Number of distinct streams/series per metric or in total | One metric has 50,000 series |
| Data point volume | Number of points sent per unit of time | 2 million data points/hour |

A low-cardinality metric can still produce large data volume if the collection interval is very short. Conversely, an infrequently recorded metric with hundreds of thousands of dimensions still generates significant indexing and metadata costs. Monitor active series, series churn, samples/data points, and ingest bytes together.

Cardinality in traces and logs has a different meaning. High-cardinality trace or log attributes do not automatically create metric time series, though they can increase stored bytes, index size, search cost, and PII exposure risk. Do not use the term "metric cardinality" to describe all telemetry types.

## Where Cardinality Impacts Cost

~~~mermaid
flowchart TD
    A["Many attribute combinations"] --> B["Many metric streams"]
    B --> C["SDK aggregation state"]
    B --> D["OTLP payload / network"]
    B --> E["Collector memory and CPU"]
    B --> F["Backend active series"]
    F --> G["Index / storage / query cost"]
    F --> H["Dashboard and alert complexity"]
~~~

Costs appear across multiple layers:

1. **Java SDK or MeterRegistry:** maintains aggregation state per stream, produces data points, and manages attribute sets.
2. **Network:** more streams enlarge payloads, increasing bandwidth and export requests.
3. **Collector:** decodes, transforms, batches, and exports more data points; memory and CPU increase.
4. **Backend ingestion:** creates and manages more series, metadata, and index entries.
5. **Storage:** samples, labels, and indexes consume disk; series churn adds compaction/retention work.
6. **Queries and dashboards:** queries must scan more series; charts can end up with unreadable legends or dimensions.
7. **Commercial billing:** some backends charge by active series, samples, ingest bytes, or retention.

Reducing cardinality at the Collector can cut data reaching the backend, yet the SDK may have already created and retained those streams upstream. The most effective approach usually starts at instrumentation/SDK or `MeterRegistry`, with the Collector acting as an additional safeguard.

## Designing Metric Dimensions Around Operational Questions

Before adding an attribute, answer:

- What will operators filter, group, or compare with it?
- What is its maximum value domain at production scale?
- Are values stable over time or changing per request?
- Can it be replaced by a normalized category or route template?
- Can the dimension live in traces/logs instead of metrics?
- Does the backend bill or enforce limits by series count?

Example for an HTTP request metric:

| Dimension | Decision | Reason |
|---|---|---|
| http.request.method | Keep | Small value domain |
| http.route | Keep normalized | Enables per-endpoint analysis |
| http.response.status_code | Keep or group by status class if needed | Bounded value domain |
| error.type | Keep if using a stable taxonomy | Aids error analysis |
| user.id | Exclude from metrics | Nearly unbounded |
| request.id | Exclude from metrics | Unique per request |
| url.query | Exclude | May hold sensitive data and high cardinality |
| service.instance.id | Keep when instance diagnostics are needed | Evaluate replica count and churn |

A solid design typically uses enough dimensions to answer service/route/region-level questions, leaving per-request investigation to Trace IDs and log correlation.

## Tenants and Cardinality

Tenant ID can be a valid dimension on some platforms, but scale and purpose must be evaluated:

- If there are only a few large tenants needing dedicated dashboards, a tenant dimension may be feasible within a controlled budget.
- If there are tens of thousands of tenants, creating series for every tenant on every metric can be very expensive.
- If tenants grow continuously, series churn and metadata retention can become problematic.
- If analysis is only needed by customer segment, tenant tier, plan, or region provides insights at lower cardinality.
- If a specific tenant must be investigated, traces/logs may fit better than metrics, with dedicated access controls and data policies.

Do not put unauthenticated tenant IDs into metric attributes. Do not use metric labels as an authorization boundary; the backend must enforce access control independently. For multi-tenant workloads, per-request tenant after authentication is typically a span/log attribute rather than a JVM-wide Resource attribute.

## Using Exemplars to Link Metrics to Traces

One reason teams put trace IDs in metric labels is wanting to jump from a metric spike to a specific trace. That approach creates nearly one series per trace and scales cardinality with request count.

Exemplars allow a metric data point to reference a sample trace without turning Trace ID into a dimension of every series. When the SDK, exporter, and backend support exemplars:

- Keep metric dimensions stable and bounded.
- Attach trace context to exemplars through the supported mechanism.
- From a metric dashboard, open a representative trace to investigate requests.
- Check sampling and exemplar retention to understand why not every data point has a trace link.

Exemplars do not replace traces and do not guarantee every metric sample has a trace. They act as a selective bridge between aggregated metrics and trace data.

## Limiting Cardinality in Java SDK and Micrometer

Unnecessary cardinality should be prevented as close to metric creation as possible.

With the OpenTelemetry SDK, you can use a `View` to choose aggregations and the set of retained attributes for an instrument. How `View` registration and attribute filter APIs work depends on the Java SDK version; configure according to your actual version and verify OTLP output afterward.

The Metrics SDK may enforce a cardinality limit on attribute combinations per instrument and handle excess points via overflow aggregation depending on implementation/spec version. Do not rely on default limits as a design policy; verify the running Java SDK's limit, overflow points, and how the Reader/exporter handles them.

If the application uses Micrometer, `MeterFilter` can cap tag values or deny meters once a threshold is reached. For example:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricsConfiguration {

    @Bean
    MeterFilter httpRouteCardinalityLimit() {
        return MeterFilter.maximumAllowableTags(
            "http.server.requests",
            "uri",
            100,
            MeterFilter.deny()
        );
    }
}
~~~

The example uses common meter and tag names from certain Spring/Micrometer setups. Actual names may differ by version and instrumentation; verify meter names/tags in your application. The threshold of 100 is illustrative and should be chosen based on valid routes. A deny filter can drop new meters after the threshold is reached; monitor so critical metrics are not inadvertently dropped.

Do not attach tags with dynamic values on every `MeterRegistry` call. Avoid creating meter names containing concrete IDs or paths; meter names must also remain stable.

## Filtering and Transforming at the Collector

The Collector can act as an extra safeguard to strip unwanted dimensions before export. The `transform` processor supports modifying metric data point attributes via OTTL in distributions/versions that include it.

Example dropping two attributes that should not appear on metrics:

~~~yaml
processors:
  transform/drop_unbounded:
    metric_statements:
      - context: datapoint
        statements:
          - delete_key(attributes, "user.id")
          - delete_key(attributes, "session.id")

  batch:
    timeout: 5s
    send_batch_size: 1024

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [transform/drop_unbounded, batch]
      exporters: [otlp]
~~~

This is an illustrative example; verify the `transform` processor, OTTL context, and syntax against your running Collector distribution/version. If attributes were moved to Resource attributes or another scope, `datapoint` statements will not remove them.

**Important warning:** deleting a dimension can cause multiple data points previously belonging to distinct streams to share the exact same attribute combination. That does not automatically sum or aggregate values with correct semantics. For Sum, Histogram, or Gauge metrics, merging requires an appropriate aggregation operation while preserving temporality, timestamps, start times, and remaining attributes. Simply deleting keys and emitting colliding identities may cause the backend to overwrite values, report out-of-order errors, or behave unexpectedly.

When streams must be merged, perform intentional aggregation via SDK Views, `MeterRegistry`, or a metric transform processor supporting label aggregation. Verify metric types, temporality, and histogram handling before rollout.

The `filter` processor can drop metrics or data points conditionally; it is useful when an entire metric is unneeded at the backend. However, filtering does not replace aggregation if the goal is preserving total counts after dropping a dimension.

## Do Not Solve Cardinality with Trace Sampling

Head sampling or tail sampling reduces stored traces, but does not automatically reduce metric streams. Metrics are typically aggregated independently of trace sampling decisions. Lowering trace sampling rates does not make user IDs or request IDs safe inside metric attributes.

Proper controls per signal:

| Signal | How to control cost/cardinality |
|---|---|
| Metrics | Bound dimensions, SDK views, MeterFilter, aggregation, filtering |
| Traces | Sampling, cap span attributes/events/links, trim payloads |
| Logs | Log levels, filtering, redaction, field limits, and index policies |

Do not drop important metrics just because traces are sampled low. Manage each signal according to its observability goal and budget.

## Building a Cardinality Budget

Set budgets per critical metric rather than only a single global cap:

1. List metric names and emission sites.
2. List Resource attributes and data point attributes.
3. Estimate maximum distinct values at production scale.
4. Calculate the upper bound for each metric.
5. Identify mandatory dimensions and dimensions that can be dropped/normalized.
6. Separately estimate histogram bucket expansion.
7. Compare against backend active series limits, ingest capacity, and cost.
8. Set alerts for active series, series churn, and metrics exceeding budget.

Example starter budget:

| Metric group | Key dimensions | Cardinality target |
|---|---|---|
| HTTP request count | service, route template, method, status class | Low to moderate, bounded by route count |
| JVM memory | service, instance, memory area | Proportional to instances and memory areas |
| Database pool | service, pool name, outcome | Proportional to declared pools |
| Business order count | service, operation, outcome | Follows stable business taxonomy |
| Per-user activity | Do not create metrics keyed by user ID | Use traces/logs or aggregate by group |

Specific thresholds depend on the backend, retention, scrape/collection frequency, and tenant counts. Do not apply one fixed number to every metric.

## Monitoring Cardinality in Production

Track the following signals:

- Active series by metric name and service.
- New series per hour/day and series churn rate.
- Data points dropped due to SDK cardinality limits or overflow.
- Metric stream counts after Collector transforms/filters.
- Ingest bytes, samples/data points, and exporter payload sizes.
- Collector CPU, memory, queues, and export latency.
- Backend index size, query latency, and active series limits.
- Metrics whose dimension values grow continuously or resemble UUIDs/paths.

Internal metric names and dashboards vary by backend. Use your backend's usage APIs/dashboards and the corresponding Collector/SDK internal telemetry; do not copy monitoring metric names from another version without verifying them.

When cardinality spikes, find the metric with the fastest series growth, then break it down by attribute key/value. A dimension with unusually many values often points to a raw path, ID, or newly introduced instrumentation tag.

## Testing Before Production

Generate test data covering representative values as well as worst cases:

| Case | Test input | Expected result |
|---|---|---|
| Standard route | /orders/{orderId} | Requests on same route share one dimension |
| Path with IDs | /orders/10001, /orders/10002 | Does not create two distinct route labels |
| User ID | Thousands of distinct IDs | Not emitted as a metric dimension |
| Status code | Valid HTTP codes | Bounded value domain |
| Tenant | Forecasted tenant growth | Stays within budget or tenant ID is excluded |
| Histogram | Many route/status combinations | Series count post-backend conversion stays in budget |
| Instance churn | Pod restarts/scaling | Old and new series tracked, not growing unbounded |
| Collector transform | Test dimension removal | Aggregation semantics stay valid, no duplicate streams |

Testing steps:

1. Record baseline active series, data point rate, and ingest bytes.
2. Emit metrics with route templates and bounded dimensions.
3. Inject dynamic IDs in test instrumentation to confirm guardrails reject or strip them.
4. Compare stream counts across SDK, Collector, and backend.
5. Check histogram expansion and query latency.
6. Verify exemplars link traces without creating a Trace ID label.
7. Scale simulated instances and tenants to expected production size.
8. Confirm cardinality and overflow alerts fire.
9. Inspect metric values post-aggregation/filtering to catch improperly merged data.

Do not look solely at final series counts. Verify metric semantics after every aggregation step so sums, counts, histograms, and temporality still accurately reflect source data.

## Troubleshooting

| Symptom | Possible cause | Remediation |
|---|---|---|
| Active series grow nearly linearly with request volume | Request ID, trace ID, or user ID is a dimension | Remove attribute from metrics; use traces/logs and exemplars |
| HTTP metric has thousands of URIs | Raw path or query string used instead of route template | Normalize using framework routes |
| Histograms create far more series than counters | Each label combo expands by bucket/sum/count | Review dimensions and bucket boundaries |
| SDK memory grows as tag count rises | Many metric aggregation streams retained in SDK | Limit attributes via View/MeterFilter and check cardinality limits |
| Backend reports duplicates after Collector transform | Dropping a dimension collapsed streams without aggregating | Add intentional aggregation before export |
| Dashboard queries are slow | Backend scans too many series or label values | Trim dimensions, shorten time range, and use pre-aggregation |
| High series churn after rollout | Instance identity changes frequently or pod churn | Inspect lifecycle, Resource attributes, and retention |
| Tenant metrics exceed budget | Tenant ID applied to all metrics | Use tenant tier/region or analyze per-tenant in traces/logs |
| No trace visible from metric | Backend/exporter lacks exemplar support or trace not sampled | Check exemplar pipeline and trace sampling |
| Metrics missing after hitting SDK limit | Cardinality limit/overflow or deny filter triggered | Monitor overflow/drops and normalize dimensions |

## Design and Operations Checklist

- Define metric stream identity across Resource, scope, metric descriptor, and data point attributes.
- Estimate upper bounds from each dimension's distinct value counts.
- Classify attributes as bounded, semi-bounded, and unbounded.
- Use route templates instead of raw URLs/paths/query strings.
- Do not use user ID, session ID, request ID, trace ID, or order ID as metric dimensions.
- Account for Resource attributes like service instance, region, and environment in budgets.
- Calculate histogram bucket expansion separately per backend representation.
- Use exemplars instead of Trace ID labels when linking metrics to traces.
- Constrain attributes at the Java SDK `View` or Micrometer `MeterFilter`.
- Use Collector `transform`/`filter` as an additional guardrail layer.
- Aggregate with valid semantics before dropping dimensions that collapse distinct streams.
- Monitor active series, series churn, overflow, ingest bytes, and query latency.
- Test tenant growth, instance churn, histograms, and dynamic values before production.
- Manage metric cardinality independently from trace sampling and log filtering.

Metric cardinality grows with the actual combinations of Resource and data point attributes observed, so even one unbounded dimension can push series counts toward request volume. Designing dimensions with stable value domains, normalizing routes, keeping detailed IDs in traces/logs, and linking via exemplars keep metrics useful for dashboards and SLOs without runaway series costs. Enforcing controls in the Java SDK or `MeterRegistry` and verifying at the Collector and backend catches both cardinality spikes and semantic errors from invalid stream merging early.
