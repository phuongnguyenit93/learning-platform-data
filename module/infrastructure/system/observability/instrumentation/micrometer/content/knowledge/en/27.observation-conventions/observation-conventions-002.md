# Low-Cardinality Key Values and High-Cardinality Key Values

Micrometer Observation lets you attach key-values to an operation's context. Key-values are divided into two groups: low-cardinality and high-cardinality. This distinction determines which data is suitable for generating metrics and which should only be used in tracing.

Low-cardinality key-values have a controlled number of distinct values and can become metric tags. High-cardinality key-values may contain many distinct values, which is useful when investigating a specific request or transaction; they are typically included only in tracing spans. Choosing the wrong group can cause time series counts to spike, increase storage and query costs, or expose sensitive data.

## 1. Key-Values in Observation

An Observation represents a single execution—for example, handling an HTTP request, searching for products, authorizing a payment, or sending a message. The Observation's context can carry additional attributes describing that execution.

Example:

~~~java
Observation.createNotStarted("payment.authorize", registry)
    .lowCardinalityKeyValue("provider", "primary")
    .lowCardinalityKeyValue("outcome", "success")
    .highCardinalityKeyValue("payment.reference", paymentReference)
    .observe(() -> paymentService.authorize(command));
~~~

In this example:

- `provider` describes the provider group, which has a small set of values.
- `outcome` describes the result from a bounded set such as `success`, `failure`, or `rejected`.
- `payment.reference` identifies a specific transaction and can differ on every call.

Both groups are metadata attached to the Observation. The difference lies in their purpose and how handlers consume them.

## 2. Low-Cardinality Key-Values

A low-cardinality key-value is an attribute with a small, stable, and predictable set of distinct values. This group is suitable for conversion into metric tags.

Typically suitable examples:

| Key | Example Values | Reason |
|---|---|---|
| method | GET, POST, PUT, DELETE | Bounded set of HTTP methods |
| route | /orders/{id}, /products/search | Stable route templates |
| outcome | success, failure, rejected | Standardized result set |
| status | 2xx, 4xx, 5xx | Bounded status groups |
| payment.method | card, bank_transfer, wallet | Supported payment methods |
| provider | primary, secondary | Preconfigured list of providers |
| region | ap-southeast-1, eu-west-1 | Bounded set of deployment regions |

Low-cardinality does not mean only two or three values. What matters is that the value set is bounded, controlled, and does not grow per request or per business entity.

You can add low-cardinality values to an Observation:

~~~java
Observation observation = Observation.createNotStarted(
        "http.server.request",
        registry
    )
    .lowCardinalityKeyValue("method", request.method())
    .lowCardinalityKeyValue("route", routeTemplate)
    .lowCardinalityKeyValue("status", statusGroup);
~~~

Here `routeTemplate` must be a framework-provided route pattern, such as `/orders/{id}`, rather than the actual URL `/orders/983742`. The route template value groups many requests into the same bucket.

## 3. High-Cardinality Key-Values

A high-cardinality key-value is an attribute that can take on a very large number of distinct values. It is helpful when locating a specific execution in a trace or investigating an incident.

Examples:

- `request.id`: the request ID.
- `order.id`: the order ID.
- `payment.reference`: the transaction reference code.
- `customer.id`: the internal customer ID.
- `message.id`: the message ID in a broker.
- `full.url`: the full URL if permitted by data policy and needed for diagnostics.

These values are generally unsuitable as metric tags because each new value can create a new time series.

~~~java
Observation.createNotStarted("order.process", registry)
    .lowCardinalityKeyValue("operation", "process")
    .lowCardinalityKeyValue("outcome", "success")
    .highCardinalityKeyValue("order.id", orderId)
    .highCardinalityKeyValue("request.id", requestId)
    .observe(() -> orderService.process(orderId));
~~~

Metrics handlers typically use only low-cardinality values. Tracing handlers can add both low-cardinality and high-cardinality values as span attributes so operators can locate traces by a specific request or order.

High-cardinality does not mean data may be collected unconditionally. Customer IDs, email addresses, phone numbers, tokens, or payment details can still be sensitive data. Only add data that is genuinely needed for investigation, approved, and governed by appropriate retention and access policies.

## 4. Handlers Use the Two Groups Differently

An Observation does not decide on its own which backend stores a key-value. `ObservationHandler` and integration handlers determine how context is converted into signals.

| Component | Low-Cardinality Values | High-Cardinality Values |
|---|---|---|
| Metrics handler | Used as meter tags | Normally excluded from meter tags |
| Tracing handler | Can be added to spans | Can be added to spans |
| Logging handler | Can be logged if useful | Logged only when needed and permitted |
| Custom handler | Per handler policy | Per handler policy |

For example, an Observation can produce a Timer tagged with `method`, `route`, and `outcome`. The same Observation can produce a span that also includes `request.id` and `order.id`. Metrics dashboards can group by route and outcome; tracing can find the exact slow request.

Do not assume every handler treats both groups identically. Check the specific handler and bridge in use, as a poorly written custom handler could accidentally export high-cardinality values into metrics.

## 5. Why High-Cardinality Makes Metrics Expensive

In a time-series system, each combination of metric name and tag values forms a separate series. When a tag has many values, the number of series grows with the number of combinations.

Suppose an HTTP metric has:

- 5 `method` values.
- 40 route templates.
- 3 `outcome` values.
- 4 `region` values.

The maximum number of combinations is:

~~~text
5 × 40 × 3 × 4 = 2,400 series
~~~

If you add `request.id` with 100,000 values over the same time window, the series count can scale with the number of requests and far exceed your initial budget.

With histograms, each tag combination can also create multiple bucket series, along with count and sum. With 20 buckets, 2,400 combinations can generate around 48,000 bucket series for a single histogram metric, not counting additional series or instance counts.

That is why request IDs, user IDs, or order IDs must not be placed into low-cardinality key-values. They inflate ingestion, RAM, storage, indexing, and query costs in the metrics backend.

## 6. Choosing Key-Values for HTTP Requests

HTTP instrumentation provides the clearest illustration of distinguishing the two groups.

~~~java
Observation.createNotStarted("http.server.request", registry)
    .lowCardinalityKeyValue("method", request.getMethod())
    .lowCardinalityKeyValue("route", routeTemplate)
    .lowCardinalityKeyValue("status", statusGroup)
    .highCardinalityKeyValue("request.id", requestId)
    .observe(() -> dispatcher.dispatch(request));
~~~

Recommended usage:

- `method`: GET, POST, PUT, DELETE.
- `route`: route template such as `/customers/{id}`.
- `status`: `2xx`, `4xx`, `5xx`, or a chosen status set.
- `request.id`: high-cardinality to locate a specific trace if permitted.

Do not use raw paths as the `route` tag. For example, `/customers/1001` and `/customers/1002` must be normalized to `/customers/{id}`. Using actual paths causes the series count to grow with the number of customers.

Query strings often contain filters, tokens, or user data. Do not put the entire URL into a metric tag; if tracing needs part of the URL, strip sensitive query parameters and apply redaction rules.

## 7. Choosing Key-Values for Business Operations

For payment business logic, a useful low-cardinality set might include:

- `operation`: authorize, capture, refund.
- `provider`: primary, secondary.
- `payment_method`: card, wallet, bank_transfer.
- `outcome`: success, rejected, failure.

Specific IDs belong in the high-cardinality group if collection is permitted:

- `payment.reference`.
- `order.id`.
- `request.id`.

Example:

~~~java
Observation.createNotStarted("payment.operation", registry)
    .lowCardinalityKeyValue("operation", "authorize")
    .lowCardinalityKeyValue("provider", providerCode)
    .lowCardinalityKeyValue("payment_method", method.metricValue())
    .lowCardinalityKeyValue("outcome", outcome.metricValue())
    .highCardinalityKeyValue("payment.reference", paymentReference)
    .observe(() -> paymentGateway.authorize(payment));
~~~

Values for `provider`, `method`, and `outcome` must be normalized to an enum or allowlist. Never use arbitrary client-supplied strings as low-cardinality values.

If tenant-level analysis is needed, evaluate the number of tenants and dashboard requirements. A system with hundreds of thousands of tenants should not put tenant IDs into metrics by default. You can group by tier, region, or tenant class if those groups are bounded.

## 8. Normalizing Values Before Attaching Them to an Observation

Normalization ensures low-cardinality key-values always stay within the expected set of values.

~~~java
enum Outcome {
    SUCCESS("success"),
    REJECTED("rejected"),
    FAILURE("failure");

    private final String metricValue;

    Outcome(String metricValue) {
        this.metricValue = metricValue;
    }

    String metricValue() {
        return metricValue;
    }
}
~~~

If the input is an external string:

~~~java
String normalizeProvider(String rawProvider) {
    return switch (rawProvider) {
        case "primary", "secondary" -> rawProvider;
        default -> "other";
    };
}
~~~

With this, unfamiliar values are collapsed into `other` instead of creating new tags. The value set for the `provider` key remains bounded.

Do not hash an ID to turn high-cardinality data into low-cardinality data. Hashing only changes the representation of a value; it does not reduce the number of distinct values. If grouping is needed, you must map values to a bounded business classification.

## 9. Consistent Key Names and Schemas

Key names should clearly describe their meaning and be used consistently across services. Examples:

| Recommended | Avoid |
|---|---|
| `http.method` | `methodName` in another service |
| `http.route` | Mixing `url`, `path`, and `uri` |
| `outcome` | Inconsistent `result`, `statusText` |
| `payment.provider` | Arbitrary `providerName`, `gateway` |
| `request.id` | Inconsistent `requestId`, `req_id` |

A uniform schema allows dashboards and queries to be reused. When renaming a key, treat it as a telemetry contract change and assess the impact on metrics, traces, alerts, and dashboards.

Do not use the same key for two different meanings. For example, `status` could mean an HTTP status code or a business status; if both are needed, use `http.status_group` and `payment.outcome`.

## 10. Protecting Privacy and Sensitive Data

High-cardinality values often contain specific identifiers and require strict control. Before adding them to an Observation, ask yourself:

- Is this value necessary for incident investigation?
- Can we use a correlation ID specifically designed for telemetry?
- Does the value contain PII, secrets, or payment data?
- Does the tracing backend enforce appropriate access controls and retention?
- Can it be redacted or pseudonymized before export?

Do not put the following data into telemetry without explicit justification and controls:

- Access tokens, API keys, session cookies.
- Passwords or authentication credentials.
- Email addresses, phone numbers, physical addresses.
- Card numbers or bank account details.
- Request/response bodies containing personal data.

Hashing or encryption does not automatically make data harmless. Values may still be linkable to an individual or reversible via brute force if the input space is small. Prefer random correlation IDs with well-defined lifecycles and access controls.

## 11. Verifying Key-Values in an Observation

You can verify that code attaches the right key-value types by using a small helper to centralize the schema:

~~~java
import io.micrometer.observation.Observation;

public final class OrderObservationValues {
    private OrderObservationValues() {}

    public static Observation addValues(
            Observation observation,
            Order order,
            String requestId) {
        return observation
            .lowCardinalityKeyValue(
                "channel",
                order.channel().metricValue()
            )
            .lowCardinalityKeyValue(
                "outcome",
                "success"
            )
            .highCardinalityKeyValue(
                "request.id",
                requestId
            );
    }
}
~~~

A helper does not guarantee low cardinality on its own; that responsibility still lies in how values are produced. For example, `channel` must come from an enum or a normalized value set.

In tests, verify that:

- Classification keys such as `channel` and `outcome` only accept permitted values.
- Request IDs are not placed into the low-cardinality collection.
- The Observation name does not contain IDs.
- Custom metrics handlers do not export high-cardinality values as tags.
- Tracing handlers receive only permitted high-cardinality attributes.

You can write tests for normalization functions to ensure any invalid input maps to `other`. In integration tests, verify that registered meters contain only the tags defined in the schema.

## 12. Common Mistakes

- **Putting a request ID in low-cardinality:** every request can create a new time series.
- **Using actual URLs instead of route templates:** paths with IDs make the series count grow with the number of resources.
- **Assuming high-cardinality has no cost:** span attributes still increase trace size and storage costs.
- **Putting PII into high-cardinality:** tracing is still telemetry and requires data protection policies.
- **Hashing IDs to reduce cardinality:** the number of distinct values does not decrease.
- **Using raw input as tags:** external inputs can generate unbounded values.
- **Inconsistent key naming:** makes queries and dashboards hard to share.
- **Using one key for multiple meanings:** makes data difficult to interpret.
- **Assuming every handler classifies correctly on its own:** custom handlers might accidentally export high-cardinality values into metrics.
- **Ignoring the product of tags and histogram buckets:** leads to underestimating the series budget.
- **Putting exception messages into tags:** messages may contain IDs and user inputs.

## 13. Checklist for Choosing Low and High Cardinality

- [ ] Identify the operational question each key-value needs to answer.
- [ ] Put only small, stable value sets into low-cardinality.
- [ ] Use route templates instead of actual URLs or paths.
- [ ] Use enums or allowlists for `outcome`, `provider`, `channel`, and `method`.
- [ ] Put per-request/transaction IDs into high-cardinality only when genuinely needed.
- [ ] Never put secrets or PII into metrics or tracing.
- [ ] Calculate cardinality as the product of all tag cardinalities.
- [ ] Account for histogram buckets and instance counts.
- [ ] Verify custom handlers do not export high-cardinality values as meter tags.
- [ ] Use a consistent key schema across services.
- [ ] Test normalization functions and permitted value sets.
- [ ] Monitor series counts and trace sizes after deployment.

Low-cardinality key-values keep metric series counts bounded and support operational grouping. High-cardinality key-values add detail to locate a specific execution in tracing when needed and permitted. Classify at the Observation creation site, normalize values, enforce privacy controls, and verify each handler so a detailed attribute does not accidentally turn into a flood of time series.
