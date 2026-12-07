# Risks of Putting `user_id`, `request_id`, or Verbatim Error Messages into Tags

Tags help slice metrics along meaningful dimensions, such as HTTP method, processing outcome, or sales channel. However, each tag combination can create a distinct meter ID in Micrometer and a distinct time series in a backend like Prometheus. If `user_id`, `request_id`, or verbatim error messages are placed into tags, the number of values can grow nearly proportionally to each user, request, or error. As a result, cardinality spikes, storage and query costs increase, dashboards become hard to aggregate, and identifying or sensitive information can leak through the metrics system.

The key design rule is: **tags describe groups with small, stable value domains; data identifying a specific individual or event belongs in logs and traces**. This lesson analyzes the risks, demonstrates safer instrumentation patterns, and shows the protective layers available in Micrometer.

## How do tags affect meter identity?

A meter is registered with a name and a set of tags. For example:

~~~java
Counter.builder("payment.failures")
    .tag("dependency", "gateway")
    .tag("outcome", "timeout")
    .register(registry);
~~~

The name `payment.failures` together with the two tag pairs form the meter's identity. When a tag value changes, a different meter ID can be registered. In a time-series backend, the metric name along with the complete set of labels also defines a separate data series.

With tags that have small value domains, the number of meters is predictable:

- `dependency`: `gateway`, `database`, `inventory`.
- `outcome`: `success`, `client_error`, `server_error`.
- `method`: `GET`, `POST`, `PUT`, `DELETE`.

Conversely, if a tag takes a new value for every request, meter and time series counts can grow with actual traffic volume. This difference is the essence of cardinality.

## Risk 1: putting `user_id` into tags

An implementation that looks convenient is attaching a user ID to a counter to see who generates the most requests or who encounters errors frequently:

~~~java
// Do not do this: each user_id can create a separate meter ID.
registry.counter(
    "api.requests",
    "user_id", user.getId()
).increment();
~~~

If the system has one million active users, this metric can generate up to one million `user_id` tag values. If the same metric also has `method`, `status`, and `instance`, potential combinations grow by the product of those dimensions.

### Operational consequences

- **High cardinality:** the backend must manage many separate time series, consuming memory, index space, storage capacity, and query resources.
- **Series churn:** new users or intermittently active users spawn new series. Even if each series is short-lived, continuous creation and eviction put load on the ingestion system.
- **Dashboards lose aggregation value:** charts break down into too many series, making them hard to read and difficult to build stable alerts on.
- **Easy to hit backend limits:** some systems limit series counts, label counts, or data size. Exceeding limits can cause data rejection, drops, or degraded collection for other workloads.
- **Privacy risk:** IDs can be linked back to user accounts or profiles. Metrics are often widely shared across an organization, retained for long periods, and replicated to multiple systems.

Encrypting or hashing `user_id` does not solve cardinality. If each user still produces a distinct hash value, the backend must still store nearly the same number of series. Hashing also does not automatically render data anonymous; it can still be linked to an individual when cross-referenced with other datasets.

### What should you do instead?

If the goal is to compare usage across groups, use a classification with a controlled value domain, such as service plan tier:

~~~java
private static String normalizePlan(String plan) {
    if (plan == null) {
        return "other";
    }

    return switch (plan) {
        case "free", "pro", "enterprise" -> plan;
        default -> "other";
    };
}

registry.counter(
    "api.requests",
    "plan", normalizePlan(account.getPlan())
).increment();
~~~

Here the `plan` tag takes only four values: `free`, `pro`, `enterprise`, or `other`. You can still compare behavior at the segment level without creating a separate series for each account. Only include this analytical dimension in metrics if it serves a specific operational or product question and is permitted under the system's data policy.

If you need to find the exact user who made a request, use logs or analytics tools designed for event queries and apply appropriate access controls and retention periods.

## Risk 2: putting `request_id` into tags

A request ID is typically generated uniquely per request to follow a single call across multiple components. Because its value is nearly unique per request, it is a classic example of a very high-cardinality tag.

~~~java
// Do not do this: request_id changes on almost every call.
registry.timer(
    "http.server.request",
    "request_id", request.getRequestId()
).record(() -> handler.handle(request));
~~~

At 10,000 requests per minute, the metric can generate thousands of new `request_id` values in a short time window. If requests also traverse multiple routes or instances, series counts climb even higher. Adding `request_id` does not help dashboards measure overall latency better either; it fragments the latency distribution into tiny shards, each typically containing just one observation.

### Separation of responsibilities among metrics, logs, and traces

| Data type | Appropriate questions | Example fields |
|---|---|---|
| Metrics | How healthy is the system? What are error and latency trends? | `route`, `method`, `status_class`, `outcome` |
| Logs | What events did a specific request record? | `request_id`, error code, filtered processing details |
| Traces | Which services/spans did the request traverse and where was time spent? | trace ID, span ID, appropriate span attributes |

Metrics should use aggregated dimensions. Request IDs should live in structured logs or trace context so engineers can trace a specific request. Tracing systems can support linking traces and logs; the exact correlation mechanism depends on the deployment platform.

Do not put request IDs into tags merely to link metrics with traces. Use the built-in correlation capabilities of logging/tracing while keeping metric labels stable.

### Example of HTTP instrumentation with finite tags

Instead of request IDs and concrete URLs, use route templates, methods, and status classes:

~~~java
String route = request.getRouteTemplate(); // For example: /orders/{id}
String method = request.getMethod();
String statusClass = switch (response.getStatusCode() / 100) {
    case 2 -> "2xx";
    case 3 -> "3xx";
    case 4 -> "4xx";
    case 5 -> "5xx";
    default -> "other";
};

Timer.builder("http.server.requests")
    .tag("route", normalizeRoute(route))
    .tag("method", normalizeMethod(method))
    .tag("status_class", statusClass)
    .register(registry)
    .record(() -> handler.handle(request));
~~~

`normalizeRoute` and `normalizeMethod` should map inputs to supported routes/methods, returning `other` or `unmatched` when unrecognized. In particular, `route` must be a route template provided by the framework or normalized by the application; never use a full URL containing concrete IDs as a tag.

Request IDs can still appear in logs or traces if security and access policies permit. Avoid logging tokens, cookies, credentials, or personal data in any field.

## Risk 3: putting verbatim error messages into tags

Error messages are often built from dynamic data. For example:

- `User 92831 was not found`.
- `Connection to 10.0.4.17 timed out after 3000ms`.
- `Invalid email someone@example.com`.
- `Duplicate order 7f83...`.
- `SQL constraint failed for value ...`.

If used as tags, every error occurrence can generate a new value. A message may contain user IDs, emails, IP addresses, input data, queries, table names, or details from external services. Consequently, tagging with verbatim error messages both increases cardinality and risks leaking sensitive data into metrics.

~~~java
try {
    paymentGateway.charge(command);
} catch (RuntimeException exception) {
    // Do not do this: message varies per request and may contain sensitive data.
    registry.counter(
        "payment.failures",
        "error", exception.getMessage()
    ).increment();

    throw exception;
}
~~~

Do not replace the message with `exception.toString()` or a full stack trace; those forms can still contain dynamic content and input data. Using exception class names also warrants caution: a plugin system or application codebase can emit many exception types. Mapping to a finite set of error categories is usually easier to control.

### Classifying errors into stable groups

The following example maps exceptions to a predefined set of categories:

~~~java
import java.net.ConnectException;
import java.net.SocketTimeoutException;

private static String classifyError(Throwable error) {
    if (error instanceof SocketTimeoutException) {
        return "timeout";
    }
    if (error instanceof ConnectException) {
        return "connection";
    }
    if (error instanceof IllegalArgumentException) {
        return "invalid_argument";
    }
    return "unexpected";
}
~~~

Use the category when recording the metric:

~~~java
try {
    paymentGateway.charge(command);
} catch (RuntimeException exception) {
    registry.counter(
        "payment.failures",
        "dependency", "gateway",
        "error_category", classifyError(exception)
    ).increment();

    throw exception;
}
~~~

The `error_category` tag only has values `timeout`, `connection`, `invalid_argument`, and `unexpected`. The list can be extended when a new error group is genuinely useful operationally, but review the value domain before deploying.

Full messages and stack traces can be written to structured logs, with sensitive data stripped or masked per policy. Metrics answer "which error category is rising?", while logs provide context to investigate a specific event.

## Cardinality grows across tag combinations

Suppose an HTTP metric has the following dimensions:

| Tag | Observed value count |
|---|---:|
| `route` | 40 |
| `method` | 4 |
| `status_class` | 5 |
| `instance` | 12 |

The maximum combinations by product of value domains is:

~~~text
40 × 4 × 5 × 12 = 9,600 time series
~~~

This is the maximum estimate when every combination occurs. Actual counts depend on traffic and collection setup. Adding `user_id` with 100,000 values raises the theoretical combination space to 960 million. Adding `request_id` causes new values to keep growing with traffic.

With a `Timer` or `DistributionSummary` that has histograms enabled, each meter ID can also export multiple statistical series such as buckets, count, and sum. Hence the cost of a tag is not just the number of meter IDs, but can also multiply by the number of exported series per meter.

Cardinality also differs from sample ingestion rate. A metric with few series can still have a high scrape frequency; conversely, a metric with many series can pressure memory and indexes even if each series has few samples. When evaluating cost, consider concurrent series count, new series over time, and sample write rate.

## Designing safe and useful tags

Before adding a tag, identify the question that dashboards or alerts need to answer. Without a specific question, a new tag may only add cost and complexity.

### Choose tags from stable groups

| Analytical need | Tag to consider | Example values |
|---|---|---|
| Distinguish HTTP operation | `method` | `GET`, `POST`, `PUT`, `DELETE` |
| Distinguish endpoint | `route` | `/orders`, `/orders/{id}` |
| Group HTTP outcomes | `status_class` | `2xx`, `3xx`, `4xx`, `5xx` |
| Group business outcomes | `outcome` | `success`, `rejected`, `failed` |
| Group errors | `error_category` | `timeout`, `connection`, `validation`, `unexpected` |
| Distinguish dependency type | `dependency` | `database`, `gateway`, `inventory` |
| Controlled account segmentation | `plan` | `free`, `pro`, `enterprise`, `other` |

Values in this table are examples. Applications should normalize inputs via enums or explicit allow-lists to prevent variants such as `ServerError`, `server_error`, and `SERVER_ERROR` from appearing as distinct values.

### Pre-tag checklist

1. **Is there a clear query purpose?** The tag must support a specific dashboard, alert, or operational analysis.
2. **Is the value domain finite?** List valid values and estimate combinations against existing tags.
3. **Does the value vary per request or individual?** If so, do not use it as a metrics tag.
4. **Does it contain personal data or secrets?** Never put account IDs, emails, tokens, cookies, request bodies, or verbatim error messages in tags.
5. **Can it be normalized?** Map inputs to an enum, route template, or stable category.
6. **Does this tag belong on every meter?** Common tags increase cardinality across many metrics simultaneously.
7. **Have histogram effects been considered?** Histograms can multiply series per meter ID.

A practical rule is to favor a small number of high-value analytical dimensions. Every added tag requires a rationale and cardinality estimate before release.

## Additional defense with MeterFilter

Designing tags where meters are created is the first line of control. `MeterFilter` can add limits to reduce the blast radius when an unexpected tag appears.

The example below caps the number of `uri` values for the HTTP server metric:

~~~java
registry.config().meterFilter(
    MeterFilter.maximumAllowableTags(
        "http.server.requests",
        "uri",
        100,
        MeterFilter.deny()
    )
);
~~~

Once the count of `uri` values exceeds the limit, the final filter denies corresponding new meters. This is a guardrail, not a replacement for route normalization. If the filter denies meters, dashboards may miss data for new routes. Monitor rejections, choose justified limits, and test in an appropriate environment.

Filters can deny meters or normalize names/tags according to application rules. However, filters cannot turn a design with unbounded values into a good design if input data remains uncontrolled. Do not rely entirely on registry limits to handle `user_id`, `request_id`, or dynamic error messages.

## Investigating a specific request without polluting metrics

A common need is wanting to know which request caused a latency spike or error. Combine the observability layers:

1. Metrics show `http.server.requests` experiencing increased p95 latency or `5xx` rate on a specific route.
2. Traces show which services the request visited and which span was slow or failed.
3. Structured logs containing correlation IDs or trace IDs locate related events, subject to data controls and access permissions.

This approach keeps metrics aggregated while still enabling deep investigation. Do not add request IDs to every metric just to solve correlation; use trace context and correlation in logging.

When designing log/trace pipelines, also avoid recording raw sensitive data. Moving a field from metrics to logs does not mean arbitrary values can be stored unrestrictedly. Restrict access, set retention limits, mask data, and follow the system's data policies.

## Test example to detect unsafe tags

You can test instrumentation with `SimpleMeterRegistry` without connecting to a backend. The example below demonstrates that multiple distinct calls are grouped into a finite set of categories:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

registry.counter(
    "payment.failures",
    "error_category", "timeout"
).increment();

registry.counter(
    "payment.failures",
    "error_category", "timeout"
).increment();

registry.counter(
    "payment.failures",
    "error_category", "connection"
).increment();

assertEquals(
    2.0,
    registry.get("payment.failures")
        .tag("error_category", "timeout")
        .counter()
        .count()
);

assertEquals(
    2,
    registry.find("payment.failures").meters().size()
);
~~~

This test confirms that two timeouts share the same meter ID and the `connection` category creates a second meter ID. You can extend the test with normalization functions to ensure any unknown input maps to `other` or `unexpected`.

An additional check can iterate over meters and assert that tag keys do not contain prohibited names such as `user_id`, `request_id`, `email`, or `error_message`. In larger systems, codify this rule into code reviews or architecture tests so every instrumentation module follows the same standard.

## Key takeaways

- `user_id` and `request_id` generally have nearly unbounded value domains; putting them in tags causes cardinality to grow with users or requests.
- Verbatim error messages vary continuously, may contain sensitive data, and are unsuitable as tags.
- Hashing IDs does not reduce unique value counts and does not automatically eliminate privacy risks.
- Metrics use stable, finite tags for grouping; logs and traces use correlation IDs to investigate individual requests.
- Normalize routes, methods, outcomes, and error categories via enums or allow-lists.
- Histograms can multiply series per meter ID, so distribution configuration must be included in cardinality estimates.
- `MeterFilter` is an additional guardrail; it does not replace proper tag design from the start.

Whenever a tag is proposed, ask whether its value helps answer an aggregated operational question or merely identifies a specific user, request, or message. If it is the latter, keep that data in logs or traces with appropriate safeguards. Metrics will stay lighter, easier to aggregate, and more reliable for dashboards and alerting.