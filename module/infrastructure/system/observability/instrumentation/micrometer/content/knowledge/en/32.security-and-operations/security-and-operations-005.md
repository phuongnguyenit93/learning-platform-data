# Controlling the Risk of Time-Series Explosion from User Data

Metrics help observe application behavior through quantities such as request counts, processing duration, error rates, and queue depth. However, if user-controlled data is put directly into metric names or tag values, every request can create a new label combination. Rapidly growing time series counts increase memory, CPU, export traffic, and storage costs; when deliberately exploited, this is also a way to exhaust resources on the application and the monitoring backend.

Metric labels are also a data egress path out of the application. User IDs, emails, phone numbers, tokens, full URLs, or error contents can be retained long-term in the metrics system, replicated across multiple backends, and displayed to anyone with dashboard read access. Therefore, controlling cardinality simultaneously protects availability and reduces data exposure risk.

In the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, this lesson focuses on controlling the risk of time-series growth driven by user data: identifying unsafe data in tags, designing bounded-value labels, estimating time-series budgets, setting limits with `MeterFilter`, securing metrics endpoints, and responding to cardinality incidents.

## 1. Why Can User Data Increase the Number of Time Series?

Micrometer identifies a meter by its name and tag set. When a tag value changes, the registry can register a separate meter for the new combination. When metrics are scraped or exported, each distinct label combination typically becomes a separate time series in the backend.

Example:

~~~java
registry.counter(
        "checkout.requests",
        "channel", "web"
).increment();

registry.counter(
        "checkout.requests",
        "channel", "mobile"
).increment();
~~~

These two recordings use the same meter name with two different `channel` values, creating two distinct meter identities.

If a user ID is put into a tag:

~~~java
registry.counter(
        "checkout.requests",
        "user.id", userId
).increment();
~~~

each user can create a new series. If a request ID is put into a tag, almost every request creates a new series. The number of meters is no longer bounded by the number of business categories, growing instead with input data volume.

A metric can be recorded millions of times while still using a single time series if its name and label set are stable. Conversely, even a few thousand requests with different IDs can generate thousands of new series.

## 2. What Data Should Not Become a Metric Label?

Do not use identifying data or free-form content as metric tags:

| Input data | Risk | Better place |
|---|---|---|
| user ID, customer ID | High cardinality; may be personal data | Access-controlled traces or logs |
| Email, phone number, address | Personal data exposure; practically unbounded values | Protected business systems |
| request ID, correlation ID, trace ID | Every request has a distinct value | Trace context, logs, and exemplars |
| session ID, device ID | Grows with sessions or devices | Logs/traces or specialized analytics |
| order ID, payment ID, transaction ID | Grows with transactions | Traces/logs and business data stores |
| Full URL, query string | Can contain IDs, search terms, or tokens | Normalized route template |
| User-Agent, Referer, arbitrary headers | Free-form values and spoofable | Filtered logs or grouped categories |
| Exception message, SQL with literals | Variable content, sometimes containing sensitive data | Redacted logs/traces |

A seemingly technical tag can still contain client-controlled data. For example, `path`, `query`, `header`, `tenant`, `region`, `client.name`, or `error` must be checked for their source and value set before being added to metrics.

Do not treat the fact that a field has a "technical" name as proof it is safe. Determine who can send that value, how much it can vary, and whether it contains sensitive information.

## 3. Two Risk Categories: Resource Exhaustion and Data Leakage

High cardinality creates two independent risk categories:

**System availability risks**

- The registry retains more meters, tags, and statistical state in the heap.
- Registering and looking up meters consumes CPU.
- Garbage collection faces added pressure from continuous object creation.
- Larger scrape/push payloads increase export duration and bandwidth.
- The backend must index and store more series.
- Dashboards, queries, recording rules, and alerts can slow down or exceed backend limits.

**Security and privacy risks**

- Metric labels can contain user IDs, emails, tokens, or business data.
- Metrics endpoints can disclose service names, internal routes, dependencies, exception classes, and system state.
- Metrics data is often retained long-term and replicated across environments.
- Users with permission to read metrics may not have permission to read the underlying business data.
- A client-supplied value may end up stored in a third-party observability system.

Removing PII from metrics does not replace access controls. Conversely, securing an endpoint does not make high-cardinality tags safe for resources.

## 4. How Can an Attacker Generate Cardinality?

A public endpoint can receive requests with arbitrary paths, query parameters, or headers. If instrumentation puts those values into tags, clients can deliberately create many distinct label sets.

Example dynamic paths:

~~~text
GET /orders/8b9d...
GET /orders/41c2...
GET /orders/f7a1...
~~~

If a metric tag uses `request.getRequestURI()`, every order ID can create a separate route value.

Example client-controlled header:

~~~text
X-Client-Name: client-000001
X-Client-Name: client-000002
X-Client-Name: client-000003
~~~

If the header is put straight into a tag, a client can generate new series without even creating a new account or completing a transaction.

Common exploitation patterns:

- Sending many random URLs or paths containing UUIDs.
- Sending query parameters with random values.
- Changing headers or `User-Agent` on every request.
- Creating many fake tenants or identifiers if the system permits it.
- Triggering exceptions whose messages include input data.
- Sending operation names or metric names concatenated from client data.

Cardinality exhaustion can occur due to bugs or misconfiguration without requiring an attack. Treat all data outside the application's control as untrusted when designing metric labels.

## 5. Estimating Time-Series Budgets

For a metric family, the maximum number of label combinations can be estimated as the product of the cardinality of each label:

\[
S_{\text{per target}} \approx \prod_{i=1}^{n} C_i
\]

Where $C_i$ is the expected number of values for label $i$. Total series are further multiplied by the number of instances/targets and dimensions added by the scraping system such as `job` or `instance`.

Example:

| Label | Expected value count |
|---|---:|
| route template | 30 |
| method | 5 |
| status class | 5 |
| region | 3 |

Combinations per instance:

\[
30 \times 5 \times 5 \times 3 = 2,250
\]

With 12 instances, there can be roughly 27,000 series for that metric family, before accounting for additional series generated by histograms or other dimensions.

If `user.id` with 100,000 values is added, the theoretical limit grows to:

\[
2,250 \times 100,000 \times 12
= 2,700,000,000
\]

This is an upper-bound estimate; the actual count depends on which combinations occur. However, the calculation alone shows that user ID is unsuitable as a label on aggregate metrics.

## 6. Histograms Multiply Series per Label Set

A `Timer` or `DistributionSummary` with a histogram can emit multiple series for the same tag combination. With Prometheus classic histograms, each label set generates bucket series—consisting of finite buckets and the `+Inf` bucket—along with `_sum` and `_count`.

If a histogram has 10 finite bucket boundaries, one label set can produce around 13 series: 11 buckets (10 boundaries plus `+Inf`), `_sum`, and `_count`. Exact counts depend on the registry, histogram configuration, and exporter.

Returning to the example with 27,000 label sets across 12 instances:

\[
27,000 \times 13 = 351,000
\]

A histogram can make the number of series far larger than the logical meter count. Therefore, cardinality budgets must account for both label sets and meter types, not just count meters in the JVM.

Avoid enabling percentiles/histograms on a metric that already has many tag dimensions without evaluating bucket counts, instance counts, and backend limits.

## 7. Design Stable Metric Names and Allowlist-Backed Tags

Metric names should describe the measured quantity; tags should be categorical dimensions with bounded value sets.

Example for orders:

~~~java
private static final Set<String> ALLOWED_CHANNELS =
        Set.of("web", "mobile", "partner");

private String normalizeChannel(String rawChannel) {
    if (rawChannel == null) {
        return "other";
    }

    return ALLOWED_CHANNELS.contains(rawChannel)
            ? rawChannel
            : "other";
}

public void recordOrder(
        MeterRegistry registry,
        String rawChannel,
        String rawUserId) {

    String channel = normalizeChannel(rawChannel);

    registry.counter(
            "orders.created",
            "channel", channel
    ).increment();

    // rawUserId can be recorded in protected traces/logs,
    // but must not be added to metric tags.
}
~~~

Requests with invalid channels are grouped into `other`. User ID data does not participate in meter identity. The set of `channel` values is defined by the application, making the series count predictable.

Do not use `String.valueOf(rawValue)` as a form of normalization. Converting data to a string does not bound its cardinality.

## 8. Use Route Templates Instead of Request URIs

In Spring MVC, you can obtain the framework-matched route pattern instead of the raw URI:

~~~java
Object pattern = request.getAttribute(
        HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE
);

String route = pattern != null
        ? pattern.toString()
        : "unmatched";
~~~

Examples:

| Request URI | Route template |
|---|---|
| /orders/10001 | /orders/{id} |
| /orders/10002 | /orders/{id} |
| /customers/abc-123/profile | /customers/{id}/profile |

Both order requests will share the same route label. This preserves per-endpoint analysis without creating a series per order.

If the framework does not provide a route template, map the URI to a known set of routes. Group unmatched paths into `unmatched` or `other`; do not use the raw path as a fallback.

With WebFlux, use the route pattern or observation convention provided by the framework. Do not take the raw URI or query string and put it into a tag simply because it is available on the request object.

## 9. Normalize Outcomes and Error Categories

Do not use exception messages or downstream error contents as tags:

~~~java
// Unsafe: message can contain URLs, IDs, or request data.
registry.counter(
        "payment.failures",
        "error", exception.getMessage()
).increment();
~~~

Instead, map them to a bounded category:

~~~java
private String errorCategory(Throwable error) {
    if (error instanceof java.net.SocketTimeoutException) {
        return "timeout";
    }
    if (error instanceof java.net.ConnectException) {
        return "connection";
    }
    if (error instanceof IllegalArgumentException) {
        return "invalid_input";
    }
    return "other";
}
~~~

If you need to keep the exception class for analysis, consider using the class name after controlling the set of exception types that can appear. Libraries or plugins can introduce new classes, so class names should also be viewed as a dimension with bounded cardinality that can grow across versions.

Do not collapse all business errors and technical errors into a single value if dashboards need to distinguish them. Design categories that are just sufficient to answer operational questions while avoiding free-form content in tags.

## 10. Do Not Concatenate Input Data into Metric Names

Dynamic metric names can also cause high cardinality, even with an empty tag set:

~~~java
// Do not use input data to construct metric names.
registry.counter("user." + userId + ".login").increment();
~~~

Meter names should be stable:

~~~java
registry.counter(
        "user.login",
        "method", normalizeLoginMethod(method)
).increment();
~~~

Dynamic metric names also make name-based detectors harder to spot, because each meter may sit under a different name. Keep meter names constant or derived from a set of operations defined in code.

## 11. Use Observation to Separate Metric Dimensions from Detailed Data

Observation supports two groups of key-values:

- Low-cardinality key-values: suitable as metric tags and tracing metadata.
- High-cardinality key-values: meant for handlers that can process detailed data, typically tracing or logging.

Example:

~~~java
Observation observation = Observation.createNotStarted(
        "orders.process",
        observationRegistry
)
.lowCardinalityKeyValue("order.type", "online")
.lowCardinalityKeyValue("outcome", "success")
.highCardinalityKeyValue("order.id", orderId)
.highCardinalityKeyValue("customer.id", customerId);
~~~

`DefaultMeterObservationHandler` uses low-cardinality key-values to create metric tags and ignores high-cardinality key-values. This lets metrics still break down by order type and outcome without creating series for each order/customer.

However, high-cardinality does not mean the data is automatically safe. Tracing handlers can export these values to the tracing backend. Do not put emails, tokens, phone numbers, or sensitive data into high-cardinality fields without proper redaction policies, access controls, and retention.

## 12. Use Exemplars Instead of Trace IDs as Labels

When you need to jump from a metric sample to a specific trace, exemplars are the right mechanism rather than adding a trace ID as a metric tag.

An exemplar can attach a trace reference to a sample without turning the trace ID into a time-series dimension. This capability depends on the registry, exporter, backend, and tracing configuration.

Conceptual example:

~~~text
Metric:
http.server.request.duration
  route="/orders/{id}"
  method="GET"
  status="2xx"

Exemplar:
  trace_id="..."
~~~

The metric keeps a stable label set. The exemplar lets operators open a representative trace to inspect request details without creating a separate time series for every trace.

Not every backend supports exemplars in the same way. If exemplars are unavailable, keep trace IDs in tracing/logging and correlate with appropriate tools; do not add them as metric tags as a substitute.

## 13. Use MeterFilter as a Guardrail

Normalizing inputs in code is the primary defense. `MeterFilter` provides an additional guardrail in the registry to strip tags or deny meters exceeding limits.

Drop disallowed tags:

~~~java
registry.config()
        .meterFilter(MeterFilter.ignoreTags(
                "user.id",
                "request.id",
                "session.id",
                "email"
        ));
~~~

Limit the number of values for a tag key:

~~~java
registry.config().meterFilter(
        MeterFilter.maximumAllowableTags(
                "orders.created",
                "channel",
                4,
                MeterFilter.deny()
        )
);
~~~

Limit the total number of meters in the registry:

~~~java
registry.config().meterFilter(
        MeterFilter.maximumAllowableMetrics(10_000)
);
~~~

Filters should be configured before meters are registered. A filter does not automatically remove meters that already existed previously.

`maximumAllowableTags` only limits a single tag key for meter names matching a prefix; it does not prove that every other tag combination is safe. `maximumAllowableMetrics` is a global registry cap, not an isolated budget per business domain.

When a filter denies a meter, instrumentation may receive a no-op meter and the corresponding data is not recorded. Setting limits too low can therefore drop critical metrics. Choose thresholds based on calculated budgets, monitor denied registrations, and test behavior when limits are reached.

## 14. Secure the Metrics Endpoint

Endpoints such as `/actuator/prometheus` often contain substantial operational detail: meter names, label values, routes, dependency states, and part of the application's internal structure. Even though the endpoint is read-only, it can still reveal useful information to unauthorized parties.

Measures to apply:

- Expose only the metrics endpoints that are strictly needed.
- Place the endpoint on a management network or internal scraping network.
- Use authentication and authorization so only scrapers/monitoring agents have access.
- Use TLS when metrics traverse networks that are not fully trusted.
- Do not open the metrics endpoint directly to the Internet without clear justification and appropriate protection layers.
- Restrict read access to dashboards, query APIs, and stored metrics data.
- Separate metrics read access from log, trace, and business data access when required by policy.

Example restricting exposed endpoints in Spring Boot:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
~~~

Exposure configuration only decides which endpoints are exposed to the web layer; it does not replace authentication, authorization, firewalls, or network policies. Configure Spring Security and deployment infrastructure to protect the endpoint according to your access model.

Do not place credentials, tokens, or secret data into metric labels assuming an internal endpoint will always remain safe. Metrics can be forwarded through remote write, collectors, SaaS backends, dashboard exports, and other storage systems.

## 15. Metrics Data Must Comply with Data Policies

Before adding a label, determine:

1. Does the data come from internal code, configuration, or an external request?
2. Can a user choose or modify the value?
3. Is the value personal data, an authentication secret, or sensitive business information?
4. Is the value set bounded and predictable?
5. Which monitoring backends will receive the data and who has read access?
6. How long is the data retained and is it replicated to third parties?

Metric labels have a different lifecycle from logs and traces. They are indexed for fast queries, so a label containing PII both increases cardinality and creates copies of personal data inside the observability system.

Apply data minimization: collect only the dimensions needed to answer operational questions. If a dashboard only needs to know whether requests succeeded or failed, there is no need to store user IDs. When investigating a specific user, use systems with appropriate access controls and retention.

## 16. Measure and Alert on Cardinality

Monitor both the application side and the monitoring backend.

| Location | Signal to observe | Meaning |
|---|---|---|
| MeterRegistry | Registered meter count, new meters over time | Detects instrumentation creating new identities |
| HighCardinalityTagsDetector | Meter names with many tag combinations | Finds abnormally growing tag values |
| Prometheus/backend | Active series and newly created series | Tracks actual storage cost |
| Scrape target | Scrape duration, response size, scrape errors | Detects oversized payloads or slow endpoints |
| Remote write/collector | Queue, retries, dropped samples, export failures | Detects forwarding pipeline pressure |
| JVM | Heap, allocation rate, GC pauses | Identifies impact inside the application |

You can use `HighCardinalityTagsDetector` to detect many meters sharing the same name with different tag sets:

~~~java
import java.time.Duration;

import io.micrometer.core.instrument.HighCardinalityTagsDetector;

registry.config().withHighCardinalityTagsDetector(r ->
        new HighCardinalityTagsDetector.Builder(r)
                .threshold(1_000)
                .delay(Duration.ofMinutes(5))
                .build()
);
~~~

The threshold of 1,000 is only an example. The detector helps spot meters of the same name with too many tag combinations; it does not automatically block meters and does not detect dynamically constructed metric names well. Combine the detector with total meter count checks and backend active series monitoring.

Alerts should be based on baselines and growth rates, not just a single absolute number. For example, alert when active series jump by multiples over baseline in a short period or when scrape duration repeatedly approaches the timeout.

## 17. Testing to Prove Input Data Does Not Create New Series

You can write a unit test confirming that thousands of user IDs do not increase the meter count because user IDs are not used as tags:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class UserDataCardinalityTest {

    private static final Set<String> ALLOWED_CHANNELS =
            Set.of("web", "mobile", "partner");

    private String normalizeChannel(String raw) {
        return raw != null && ALLOWED_CHANNELS.contains(raw)
                ? raw
                : "other";
    }

    private void recordOrder(
            MeterRegistry registry,
            String rawChannel,
            String userId) {
        String channel = normalizeChannel(rawChannel);
        registry.counter(
                "orders.created",
                "channel", channel
        ).increment();

        // userId can still serve business logic or protected traces,
        // but does not participate in meter identity.
    }

    @Test
    void userIdentifiersDoNotCreateAdditionalMeters() {
        MeterRegistry registry = new SimpleMeterRegistry();

        try {
            for (int i = 0; i < 1_000; i++) {
                String userId = "user-" + i;
                recordOrder(registry, "web", userId);
            }

            assertThat(registry.getMeters()).hasSize(1);
            assertThat(registry.get("orders.created")
                    .tag("channel", "web")
                    .counter()
                    .count()).isEqualTo(1_000.0);
        }
        finally {
            registry.close();
        }
    }
}
~~~

The test verifies that the meter count does not depend on the number of user IDs. In a real project, there is no need to assert on user ID contents; instead, pass different values through the public instrumentation method and verify they do not appear in meter tags.

Additional tests:

- Routes with different IDs map to the same route template.
- Channels outside the allowlist are grouped into `other`.
- Arbitrary query strings and headers do not appear in meter IDs.
- `MeterFilter.maximumAllowableTags` rejects values exceeding the limit.
- `maximumAllowableMetrics` does not drop essential meters at application startup.
- The metrics endpoint requires the expected access permissions.
- Exported metrics do not contain emails, tokens, or prohibited personal data.

## 18. Example Test for MeterFilter Tag Limits

Another test verifies the registry denies new tag values after reaching the threshold:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MeterTagLimitTest {

    @Test
    void deniesNewTagValuesAfterLimit() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        try {
            registry.config().meterFilter(
                    MeterFilter.maximumAllowableTags(
                            "orders.created",
                            "channel",
                            3,
                            MeterFilter.deny()
                    )
            );

            registry.counter(
                    "orders.created", "channel", "web").increment();
            registry.counter(
                    "orders.created", "channel", "mobile").increment();
            registry.counter(
                    "orders.created", "channel", "partner").increment();
            registry.counter(
                    "orders.created", "channel", "unexpected").increment();

            assertThat(registry.getMeters()).hasSize(3);
        }
        finally {
            registry.close();
        }
    }
}
~~~

The test confirms the fourth meter is not registered after three channel values exist. In production code, record and alert when the guardrail triggers using a mechanism that does not cause log floods. Do not rely on denying meters as a data normalization method; out-of-allowlist values must still be mapped to `other` before calling the registry.

## 19. Responding to a Cardinality Spike

When active series, meter count, or scrape payload size grows abnormally:

1. Identify the fastest-growing metric family or meter name.
2. Inspect the label keys and newly appearing label values.
3. Check whether request paths, queries, headers, user/tenant IDs, or exception messages are being put into tags.
4. Check whether metric names are concatenated from input data.
5. Temporarily apply an appropriate filter or tag limit if needed to reduce impact.
6. Fix instrumentation to use route templates, categories, and allowlists.
7. Move identifying data needed for investigation into protected, redacted traces/logs.
8. Check whether the metrics endpoint is being accessed outside the expected scraping network.
9. Monitor meter count, active series, scrape duration, heap, and GC after deploying the fix.
10. Review data already sent to the backend; apply the organization's retention/deletion process if PII or secrets are found.

If sensitive data has already been exported, fixing the code only prevents new data. Evaluate existing copies in collectors, remote write, TSDB, dashboard exports, and backups under incident/data governance policies.

## 20. Security and Operations Checklist

Before shipping metrics to production, confirm:

- Metric names contain no request or entity data.
- No user IDs, emails, phone numbers, tokens, session IDs, or trace IDs in metric tags.
- Routes use templates; query strings and raw URLs are not exported as tags.
- All client-controlled values are normalized via allowlists or bounded categories.
- Exception messages and SQL contents are not used as tags.
- Cardinality is calculated across label combinations, instance counts, and histogram buckets.
- Active series budgets are set appropriately for the backend.
- `MeterFilter` tag limits and total meter caps are configured as guardrails.
- `HighCardinalityTagsDetector` or an equivalent mechanism is enabled to detect anomalies.
- Metrics endpoints expose only what is necessary and are protected by appropriate network policies, authentication, authorization, and TLS.
- Dashboards/query APIs enforce role-based access control.
- Tracing/logging have separate redaction and retention for identifying data.
- Exemplars are considered when metric samples need linking to traces.
- Tests verify user input does not unexpectedly increase meter counts.
- Alerts exist for active series, series churn, scrape duration, export backlog, and heap/GC.

Time-series growth driven by user data is both a performance and a security issue. Keeping metric names stable, using only bounded-value tags, separating IDs from metrics, capping the registry, and protecting endpoints reduce the risk of both cardinality exhaustion and data leakage. When investigating a specific request, use controlled traces/logs rather than turning request identifiers into part of metric identity.

## References

- [Micrometer - Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html)
- [Micrometer - High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html)
- [Micrometer - Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Spring Boot - Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot - Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Prometheus - Data Model](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus - Histograms and Summaries](https://prometheus.io/docs/practices/histograms/)
