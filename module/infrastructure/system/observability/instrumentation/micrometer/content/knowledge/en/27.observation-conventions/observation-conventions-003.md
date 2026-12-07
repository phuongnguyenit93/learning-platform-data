# Choosing Information for Metrics vs. Context for Traces

## An Observation Can Carry Two Types of Information

A Micrometer Observation describes an operation with a lifecycle—for instance, handling a request, processing a payment, looking up a product, or sending a message. An Observation can be processed by multiple handlers: a metrics handler converts appropriate information into meters and tags; a tracing handler converts appropriate information into spans and span attributes.

Because a single Observation can serve both metrics and traces, it is necessary to distinguish between two groups of attributes:

- **Low-cardinality key-value:** classification dimensions with a bounded, stable set of values, suitable for inclusion in metrics as tags.
- **High-cardinality key-value:** detailed information that can take many distinct values, better suited for trace context when genuinely needed.

A metric is typically aggregated across thousands or millions of executions. If every execution produces a new tag value, the number of time series grows with request volume and puts pressure on memory, ingestion, queries, and storage costs. A trace, by contrast, describes an individual execution, so it can retain more detailed attributes to locate a specific request.

That does not mean all unique data belongs in traces. Traces are still stored, queried, and shared through observability systems; unnecessary sensitive data, authentication secrets, or personal information must be removed or masked before telemetry is generated.

## Metric Dimensions and Span Attributes Answer Different Questions

Metrics answer questions about trends and aggregates: how many requests a service receives, what the error rate is, what the p95 latency looks like, or how deep a queue is. To compare groups, metrics need dimensions with a limited number of values that make sense for aggregation.

Traces answer questions about a single execution: which components a specific request traversed, which span was slow, and at which step an error occurred. Span attributes can hold extra context to search and analyze a trace, provided the data is safe and useful.

| Information | Metric Tag / Low-Cardinality | Trace Attribute / High-Cardinality |
|---|---|---|
| HTTP method | GET, POST, PUT, DELETE | Can be present, though often redundant if standard attributes already exist |
| Route | /orders/{id}, /products/{id} | Can retain route template and safe supplementary details |
| Outcome | success, failure, timeout | Can record outcome and error type |
| Region | ap-southeast-1, eu-west-1 | Can be recorded alongside resource or span context |
| Payment method | card, wallet, bank_transfer | Can record method details if needed and safe |
| Order ID | Do not use as a metric tag | Record only if genuinely required for lookup and permitted |
| User ID | Do not use as a metric tag | Generally avoid; if legitimately required, use pseudonymized IDs and strict access policies |
| Trace ID / Span ID | Do not use as a metric tag | Managed by the tracing system; no need to add manually as a metric dimension |
| Exception message | Do not use as a metric tag | Usually avoid as it contains dynamic or sensitive data; prefer bounded error types |

A piece of information can appear in both groups if it is genuinely needed for both purposes. For example, `outcome=success` can be both a metric tag and a span attribute. An order ID, however, is typically only useful for finding a specific transaction, not for grouping metrics.

## Low-Cardinality: Choosing Bounded Dimensions

### Use for Operationally Meaningful Groups

Low-cardinality key-values should describe stable groups that operations teams want to compare. For example:

- `operation`: create, update, cancel, lookup.
- `outcome`: success, failure, timeout.
- `method`: GET, POST, PUT, DELETE.
- `status`: `2xx`, `4xx`, `5xx`, or defined status groups.
- `payment.type`: card, wallet, bank_transfer.
- `region`: configured set of deployment regions.
- `cache.name`: fixed set of application caches.

Having a small set of values does not automatically make a dimension useful. Only add a tag if it helps answer a specific operational or business question. Each additional tag multiplies the number of series across combinations with other tags.

For example, a Timer with 4 `method` values, 3 `outcome` values, and 5 `region` values can generate up to 4 × 3 × 5 = 60 tag combinations per meter name, before even accounting for histogram buckets or other meters.

### Name Values Consistently

Tag values should be normalized. Do not allow the same state to be written in multiple ways like `success`, `SUCCESS`, `ok`, and `completed` if they mean the same thing. Do not use arbitrary error messages or class names as `outcome`.

Map internal states to a bounded set of values:

~~~java
static String outcomeFor(Throwable error) {
    if (error == null) {
        return "success";
    }
    if (error instanceof TimeoutException) {
        return "timeout";
    }
    return "failure";
}
~~~

If error-type breakdown is needed, use a standardized error type set such as `timeout`, `validation`, `dependency`, or `internal`. Avoid exception messages because their content varies per request and may contain input data.

### Use Route Templates Instead of Full URLs

For HTTP server metrics, a route template like `/orders/{id}` has much lower cardinality than an actual URL `/orders/12345`. Using the full URL as a tag can create a separate time series for every resource ID.

Prefer the route pattern provided by your framework, or normalize routes into stable endpoint groups. If a route cannot be resolved, use a bounded fallback value like `UNKNOWN` instead of recording the raw path.

## High-Cardinality: Keep in Traces Only with Purpose

High-cardinality key-values suit information that helps investigate a specific execution—for example, a pseudonymized reference, detailed dependency type, or non-sensitive identifier that helps locate a trace.

However, answer these questions before adding one:

1. Does this attribute genuinely help locate or understand the trace?
2. Can that information be looked up more safely via logs or business systems?
3. Does the value contain personal data, secrets, or payment data?
4. Does the trace backend enforce appropriate access controls and retention?
5. Is the full value required, or only a normalized/pseudonymized form?

Do not put access tokens, session cookies, passwords, card numbers, email addresses, physical addresses, or full request bodies into an Observation context. High-cardinality only describes the potential for many values; it is not a data-classification mechanism or permission to collect sensitive data.

### Example of Selective Attribute Attachment

~~~java
Observation.createNotStarted(
        "payment.authorize",
        observationRegistry
    )
    .lowCardinalityKeyValue("payment.type", "card")
    .lowCardinalityKeyValue("outcome", "success")
    .highCardinalityKeyValue("payment.reference", safeReference)
    .observe(() -> paymentService.authorize(command));
~~~

In this example, `payment.type` and `outcome` are suitable for metric aggregation. `safeReference` should only be added to traces after verifying it is safe, necessary, and does not allow inferring sensitive data.

Do not add `payment.reference` to low-cardinality just to query a metric for a single transaction. Use trace search, log correlation, or business systems to look up individual transactions.

## Adding Attributes to an Observation

### Adding Low- and High-Cardinality Key-Values Directly

The Observation API lets you add attributes before starting the lifecycle:

~~~java
Observation observation = Observation.createNotStarted(
    "order.submit",
    observationRegistry
);

observation.lowCardinalityKeyValue("channel", "web");
observation.lowCardinalityKeyValue("outcome", "success");
observation.highCardinalityKeyValue("order.reference", safeOrderReference);

OrderResult result = observation.observe(
    () -> orderService.submit(command)
);
~~~

Low-cardinality values can be used as metric dimensions by the metrics handler and can also appear in traces according to convention. High-cardinality values are intended for the tracing handler or other handlers capable of retaining detailed information; they should not become metric tags.

Add low-cardinality values before calling `observe` so handlers receive them during startup. If the `outcome` value is only known after the code block completes, use a context/convention or update the attribute according to the API and lifecycle timing supported by your handlers. Do not hardcode `outcome` to `success` before the operation has actually succeeded.

### Creating a Dedicated Context for an Observation Type

When a group of Observations has multiple attributes and classification logic, you can create a dedicated context:

~~~java
public final class PaymentObservationContext extends Observation.Context {

    private final String paymentType;
    private final String outcome;
    private final String safeReference;

    public PaymentObservationContext(
            String paymentType,
            String outcome,
            String safeReference
    ) {
        this.paymentType = paymentType;
        this.outcome = outcome;
        this.safeReference = safeReference;
    }

    public String paymentType() {
        return paymentType;
    }

    public String outcome() {
        return outcome;
    }

    public String safeReference() {
        return safeReference;
    }
}
~~~

A context separates the operation's data from the code creating the Observation. A convention can read this context and decide which attributes go into metrics or traces.

Do not stuff entire business entities into the context. Retain only the values needed by conventions and handlers; avoid holding large objects or references that extend object lifetimes unnecessarily.

## Standardizing with ObservationConvention

### Conventions Centralize Names and Attributes

`ObservationConvention` lets you define shared rules for an Observation type. A convention can determine:

- The Observation name.
- The contextual name if needed for traces.
- Low-cardinality key-values.
- High-cardinality key-values.
- Which contexts the convention supports.

As a result, components do not independently construct tags and span attributes in inconsistent ways. Conventions also allow classification rules to be changed in one place and tested centrally.

Example convention for payments:

~~~java
public final class PaymentObservationConvention
        implements ObservationConvention<PaymentObservationContext> {

    @Override
    public boolean supportsContext(PaymentObservationContext context) {
        return true;
    }

    @Override
    public String getName() {
        return "payment.authorize";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(
            PaymentObservationContext context
    ) {
        return KeyValues.of(
            KeyValue.of("payment.type", context.paymentType()),
            KeyValue.of("outcome", context.outcome())
        );
    }

    @Override
    public KeyValues getHighCardinalityKeyValues(
            PaymentObservationContext context
    ) {
        return KeyValues.of(
            KeyValue.of("payment.reference", context.safeReference())
        );
    }
}
~~~

Exact APIs and packages should be checked against your Micrometer version. The key idea is that a convention classifies attributes by consumer rather than dumping every attribute into a single tag list.

You can create an Observation with a convention and context supplier:

~~~java
PaymentObservationContext context =
    new PaymentObservationContext("card", "success", safeReference);

Observation.createNotStarted(
        new PaymentObservationConvention(),
        () -> context,
        observationRegistry
    )
    .observe(() -> paymentService.authorize(command));
~~~

In real projects, the context is often populated once sufficient classification data is available. If `outcome` is only determined after processing, update the context before stopping according to the lifecycle, or design the convention around the final state. Avoid locking in a premature `outcome` at start time.

### Contextual Name and Metric Name

The Observation name should be stable and describe the operation type, such as `payment.authorize` or `order.submit`. The contextual name can provide a more readable span name, but it should not contain unique IDs or request payloads.

Metric names and span names serve different purposes. Metric names must remain stable for aggregation; span names must describe the operation without creating excessive dynamic variants. Conventions keep both rules consistent while still allowing handlers to interpret them differently.

## How Metrics and Tracing Handlers Use Attributes

`ObservationRegistry` dispatches Observations to registered `ObservationHandler` instances. A metrics handler can create a Timer and convert low-cardinality key-values into meter tags. A tracing handler can create a span and also include high-cardinality values as span attributes.

Do not assume every handler exports every attribute. Mapping depends on the handler, convention, filters, and library version. If an attribute does not appear in a backend, inspect the specific handler and exposition output rather than assuming the Observation API dropped it.

### Metrics Must Bound Dimensions

Metrics backends typically create series per combination of metric name and labels. With each new dimension, combinations can grow multiplicatively. If a Timer has:

- 4 `method` values.
- 3 `outcome` values.
- 5 `region` values.
- 20 histogram buckets.

The number of histogram series can be roughly 4 × 3 × 5 × 20 = 1,200 for a single metric and single service instance—excluding count, sum, max, or resource dimensions. Multiplied across many service instances and metrics, costs escalate rapidly.

Therefore, metrics should receive only dimensions with aggregate value. Using a `MeterFilter` to cap tags or meters can serve as an extra guardrail, but it does not replace choosing the right attributes in `ObservationConvention` from the start.

### Traces Can Retain Detail but Still Require Control

Trace backends can store many span attributes, yet span counts, per-span sizes, indexed fields, and retention periods all carry costs. High-cardinality attributes should only be kept when there is a concrete search or investigation use case.

A trace with hundreds of attributes does not improve diagnostics if nobody queries them. Prioritize attributes explaining the operation, dependency, outcome, retries, or errors; strip payloads and irrelevant data.

Sampling may prevent some traces from being exported, but sampling must never be treated as a sensitive-data protection control. Sensitive data must be filtered out before being added to an Observation.

## Exemplars Link Metrics to Traces

Some registries and backends support exemplars to attach a trace reference to a metric observation or histogram sample. Exemplars let you jump from an anomaly on a metric chart to a sample trace without adding trace IDs as metric tags.

This mechanism depends on the registry, exporter, backend, and context propagation configuration. Not all backends support or display exemplars by default.

When exemplars are supported:

- Metrics continue using low-cardinality dimensions.
- A trace ID is attached as an exemplar on qualifying samples.
- Operators can open the associated trace directly from a metric graph.
- Time series counts do not grow with trace IDs.

Never create a `trace_id` tag to simulate exemplars. Doing so increases cardinality per trace and breaks metric aggregation.

## Choosing Attributes by Scenario

| Scenario | Include in Metrics | Optionally Include in Traces if Needed |
|---|---|---|
| HTTP request | method, route template, status class, outcome | route, error type, client/server details |
| Payment | payment type, outcome, provider group | safe transaction reference, dependency details |
| Database | operation, database system, pool name | statement type, sanitized query metadata |
| Message processing | destination group, outcome, consumer group | pseudonymized message reference, delivery attempt |
| Cache | cache name, operation, hit/miss result | key category or safe metadata |
| Batch processing | job type, outcome, batch size bucket | pseudonymized job reference, detailed processing step |

For SQL, do not put full queries containing literals or user data into metrics or traces without a sanitization policy. Use the operation name, statement type, or a normalized query fingerprint when actually needed.

For messaging, do not put payloads into span attributes. If investigating a specific message is required, use a pseudonymized message ID or a safe lookup mechanism in the business system.

## Testing Conventions and Emitted Attributes

### Testing Low/High Cardinality on the Convention

You can write unit tests for a convention to verify names and key-value sets:

~~~java
PaymentObservationConvention convention =
    new PaymentObservationConvention();

PaymentObservationContext context =
    new PaymentObservationContext("card", "success", "ref-123");

assertThat(convention.getName()).isEqualTo("payment.authorize");

assertThat(convention.getLowCardinalityKeyValues(context))
    .contains(
        KeyValue.of("payment.type", "card"),
        KeyValue.of("outcome", "success")
    );

assertThat(convention.getHighCardinalityKeyValues(context))
    .contains(KeyValue.of("payment.reference", "ref-123"));
~~~

Tests should verify that no unique IDs appear in the low-cardinality set. You can check that each key's value set is constrained by an enum or explicit mapping.

### Testing Meter Tags

Use an `ObservationRegistry` configured with a metrics handler and `SimpleMeterRegistry` in tests, run the Observation, and verify the Timer is created with the expected tags. Use the convention and handler matching your Micrometer version.

~~~java
Timer timer = registry.find("payment.authorize")
    .tag("payment.type", "card")
    .tag("outcome", "success")
    .timer();

assertThat(timer).isNotNull();
assertThat(timer.count()).isEqualTo(1);
~~~

If a handler uses different meter names or tag conventions, verify directly against `MeterRegistry` rather than assuming names. Tests must prove that high-cardinality values do not appear as metric tags.

### Testing Span Attributes

For tracing tests, use an in-memory span exporter or test span handler to verify:

- Span names are stable.
- Required low-cardinality attributes appear.
- Safe high-cardinality attributes appear when configured.
- Unique IDs are not placed into metric tags.
- Sensitive data is removed or masked.
- Context and parent-child relationships are preserved properly.

Do not test only the convention object. Verify the actual payload produced by handlers, since conventions can be filtered, transformed, or combined with attributes from other instrumentations.

### Testing Cardinality

You can run a workload with many different IDs under the same operation and outcome. Expected results:

- Meter and time series counts do not grow with the number of IDs.
- Metric tags contain only bounded dimensions.
- Trace attributes may contain safe references if policy permits.
- No raw IDs or sensitive data appear in metrics exposition.

Cardinality tests should use many synthetic values and inspect actual series counts in the registry/exporter. Never turn those IDs into production metric tags just for testing convenience.

## Common Mistakes

**Putting every Observation key-value into metric tags.** High-cardinality values can cause time series counts to explode. Clearly separate low and high cardinality.

**Using unique IDs as low-cardinality values.** Request IDs, order IDs, user IDs, and message IDs are not aggregation dimensions. Keep them in trace context when safe and genuinely needed.

**Assuming high-cardinality means any data is safe to record.** Traces are still stored and accessed. Strip secrets, payloads, and unnecessary personal data.

**Using full URLs as the `route` tag.** IDs in paths create distinct series. Use route templates or endpoint groups.

**Setting `outcome` before the result is known.** Metrics can misclassify success and failure. Determine the proper timing and update mechanism for the final outcome.

**Repeating redundant default attributes.** Duplicate key-values inflate span sizes and fragment conventions. Keep only necessary attributes.

**Assuming all handlers export identical attributes.** Metrics and tracing handlers have different mapping rules. Verify output at each backend.

**Using trace IDs as metric tags to link dashboards.** Use exemplars or your backend's metrics-to-traces correlation features.

**Unit-testing only the convention.** Handlers or filters can alter outputs. Test the actual exported meter tags and span attributes.

**Enabling histograms on metrics with many unbounded dimensions.** Buckets multiplied by tag combinations cause cardinality to grow rapidly. Calculate your series budget before enabling.

## Checklist for Choosing Information for Metrics and Traces

Before adding a key-value to an Observation, verify:

1. Does the attribute serve an aggregate question or single-execution investigation?
2. If used as a metric tag, is its value set bounded and stable?
3. Can it be normalized into an enum, route template, or operation group?
4. Does the combination of tags keep cardinality within budget?
5. Does the attribute need to be exported in traces, or can it be looked up via logs or business systems?
6. Does the value contain unnecessary secrets, payloads, or personal data?
7. Have high-cardinality values been pseudonymized or sanitized where needed?
8. Does a convention centralize names and key-values for this Observation type?
9. Do the metrics handler and tracing handler map attributes according to their intended goals?
10. Are exemplars used instead of a trace ID metric tag when supported by the backend?
11. Do tests cover the convention, metric tags, and span attributes?
12. Was cardinality evaluated before enabling histograms or adding new dimensions?

## Conclusion

Choosing information for an Observation should begin with how it will be consumed. Metrics require low-cardinality dimensions with bounded value sets for aggregation and comparison; traces can carry additional high-cardinality context to investigate individual executions while still adhering to data-minimization and privacy principles.

Use `ObservationConvention` to standardize names and attributes, keep unique IDs out of metric tags, use route templates and normalized outcomes, and verify how metrics and tracing handlers actually emit data. When linking dashboards to traces, prefer exemplars or backend correlation mechanisms over creating series per trace ID. Test conventions, meter tags, span attributes, and cardinality to ensure telemetry remains both useful and cost-controlled.
