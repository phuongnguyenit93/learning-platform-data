# Classifying Data in Tags, Key-Values, Error Descriptions, and Observation Context

## Objectives

Metrics, traces, and logs help reveal the state of an application, but they can also carry business data, personal data, or operational secrets. A seemingly harmless tag can contain an email address, token, or customer ID if the value is taken directly from a request. An exception message can contain SQL, a full URL, or input content. A high-cardinality trace attribute can still expose data even if it is not exported as a metric.

Therefore, Micrometer instrumentation requires two independent decisions:

- **What data is allowed to be recorded?** This is a data classification and protection decision.
- **What data is suitable for each signal?** This is a decision about cardinality, queryability, cost, and intended use.

Low cardinality does not mean safe data. High cardinality does not mean secret data. The fact that a key only appears in traces instead of metrics does not automatically make it permissible to collect.

After this lesson, you will be able to:

- Classify data before putting it into meter tags, Observation key-values, or Context.
- Distinguish low-cardinality and high-cardinality from data sensitivity levels.
- Normalize tag values into a bounded set.
- Record errors without putting messages, payloads, or sensitive information into metrics.
- Control exception messages, stack traces, log fields, and baggage.
- Understand the limits of `ObservationFilter` and `MeterFilter` in data protection.
- Establish testing and telemetry review rules before release.

## Two Axes to Evaluate Separately

### Cardinality

Cardinality describes the number of values or combinations of values that can appear for a dimension:

- Low cardinality: a small, bounded, and controlled set of values, such as HTTP method, outcome, payment method, or deployment region.
- High cardinality: a large or unpredictable number of values, such as request ID, user ID, full URL, or message ID.

Micrometer Observation classifies KeyValues into two groups:

- Low-cardinality key-values are used as metric tags; tracing integrations can also include them in spans.
- High-cardinality key-values are not added to meter tags by `DefaultMeterObservationHandler`; tracing integrations can export them into spans.

This rule helps avoid creating millions of time series in the metrics backend. It is not a security policy.

Specifically, `DefaultMeterObservationHandler` only uses low-cardinality key-values as meter tags. Tracing handlers can export Observation metadata to spans; Spring Boot describes low-cardinality values as used for metrics and traces, while high-cardinality values are only for traces. The actual scope depends on the registered handlers and integrations, so check the Micrometer Tracing configuration as well rather than inferring solely from the meter registry.

### Sensitivity Levels

Sensitivity levels must be based on the organization's data policy and processing purpose. An illustrative classification:

| Group | Examples | Telemetry handling |
|---|---|---|
| Public | Public service name, release version | May be recorded if it serves operations |
| Internal | Environment, region, operation name, worker type | Record only in authorized internal telemetry systems |
| Confidential | Tenant reference, customer reference, transaction code | Record only with a clear purpose, access controls, and appropriate retention; prefer pseudonymous identifiers |
| Restricted | Password, access token, private key, session cookie, payment credential, authentication data | Do not put into metrics, traces, logs, baggage, or Observation Context |

This is an example for designing rules; map these groups to your organization's formal data classification policy.

### Cardinality and Sensitivity Matrix

| Data | Typical cardinality | Possible sensitivity | Decision |
|---|---|---|---|
| HTTP method | Low | Low | Suitable as a metric tag |
| Outcome success/error | Low | Low | Suitable as a metric tag |
| Route template | Low or bounded | Usually low | Suitable if it does not contain dynamic data |
| Raw URL/query string | High | Can be high | Do not use as a metric tag; review before putting into traces |
| User ID | High | Confidential or PII | Do not use as a metric tag; record in traces/logs only when approved and necessary |
| Access token | High | Restricted | Do not collect |
| Exception class | Usually bounded | Usually low | Can be used as error type if normalized |
| Exception message | Unstable | May contain sensitive data | Do not put verbatim into metric tags; sanitize/control before logging or tracing |
| Stacktrace | Much dynamic content | May contain internal data or secrets | Record only when needed, with appropriate access policy and redaction |

A low-cardinality value can still be sensitive. For example, a `payment.method` tag with only four values should still not be exported if the organization's data policy prohibits collecting payment method information in telemetry.

## Places Where Data Can Enter Micrometer

Observability information can appear at multiple layers:

| Location | How data enters | Risk |
|---|---|---|
| Meter tag | Counter, Timer, Gauge, DistributionSummary builder | Cardinality and sensitive data in time series |
| Observation low-cardinality key-value | `lowCardinalityKeyValue()` | Sent to metrics and traces |
| Observation high-cardinality key-value | `highCardinalityKeyValue()` | Can be exported in spans and stored long-term |
| Observation.Context | `put()`, custom Context fields | Handlers or filters can read and export the data |
| Error | `Observation.error(exception)` | Handlers can record exception metadata |
| Description | Meter builder description | Can be exported in scrapes or backend metadata |
| Log fields | Structured logging, MDC | Data can be indexed and searched |
| Trace baggage | W3C Baggage or tracing API | Can be propagated to other services |

No location is automatically safe simply because it is not a metric tag. Examine the entire path from source to exporter, collector, backend, and authorized viewers.

## Designing Safe Meter Tags

### Use Only Bounded Value Sets

Tag values should be mapped from external input to a controlled set of values. For example, payment method only allows `card`, `bank_transfer`, `wallet`, and `other`:

~~~java
import java.util.Locale;
import java.util.Set;

public final class TelemetryValues {
    private static final Set<String> PAYMENT_METHODS =
            Set.of("card", "bank_transfer", "wallet");

    private TelemetryValues() {
    }

    public static String paymentMethod(String rawValue) {
        if (rawValue == null) {
            return "other";
        }

        String normalized = rawValue.toLowerCase(Locale.ROOT);
        return PAYMENT_METHODS.contains(normalized)
                ? normalized
                : "other";
    }
}
~~~

Register the meter using the normalized value:

~~~java
Counter.builder("business.payment.attempts")
        .tag("payment.method", TelemetryValues.paymentMethod(inputMethod))
        .tag("outcome", "attempt")
        .register(registry)
        .increment();
~~~

Do not attach raw input to a meter hoping the backend will cap the number of series on its own. Normalizing where telemetry is created ensures every exporter receives the same controlled value.

### Use Route Templates Instead of Raw URLs

For HTTP server metrics, a route template such as `/orders/{orderId}` is better than a raw path such as `/orders/918273`. Query strings can contain emails, search terms, access tokens, or business data; do not put the full URL into a metric tag.

Use meaningful, bounded dimensions:

| Tag | Appropriate values |
|---|---|
| method | GET, POST, PUT, DELETE |
| outcome | SUCCESS, CLIENT_ERROR, SERVER_ERROR |
| status | 2xx, 3xx, 4xx, 5xx |
| uri | /orders/{orderId}, /payments/{paymentId} |

If the framework provides a route template, use that value. If the route has not been resolved, use a fallback group such as `UNKNOWN` or `NOT_FOUND` instead of the raw path.

### Do Not Put Individual Identifiers in Metric Tags

The following values are not suitable as metric tags:

- request ID, trace ID, span ID.
- user ID, customer ID, tenant ID if each customer creates a series.
- order ID, invoice ID, payment ID, message ID.
- email, phone number, IP address, or session ID.
- file path, object key, raw SQL, or full URL.

When you need to look up a specific request or transaction, use the trace ID or correlation ID in logs/traces under access controls. Metrics should describe overall trends across bounded dimensions.

## Classifying Observation Key-Values

Spring Framework and Micrometer Observation use `KeyValues` to pass metadata from instrumentation to handlers. A convention is usually the right place to define the keys and default values for an Observation type.

Example:

~~~java
Observation.createNotStarted("payment.authorize", observationRegistry)
        .lowCardinalityKeyValue("payment.method", "card")
        .lowCardinalityKeyValue("payment.outcome", "success")
        .highCardinalityKeyValue("payment.reference", approvedReference)
        .observe(() -> paymentService.authorize(command));
~~~

This example is only appropriate when `payment.reference` is an approved reference code for recording in traces. It must not be a card number, access token, customer email, or authentication data. If you do not need to investigate by reference in traces, omit this key.

A high-cardinality key-value is not added as a metric tag by `DefaultMeterObservationHandler`, but it can still appear in spans. The trace backend may be accessible to many people, exported to other systems, or retained for a long time. Therefore, use high cardinality only with a clear purpose and authorization.

### Observation.Context Is Not a Secret Store

`Observation.Context` can hold the request, response, exception, and instrumentation-specific fields. Handlers, conventions, filters, or tracing bridges can read data in the Context. Calling `context.put("secret", value)` does not make the value private.

Only put data needed for instrumentation into the Context. Do not store passwords, tokens, credentials, request bodies, or full business objects if handlers do not need them.

If only a classified value is needed, store an enum or normalized status code instead of the entire object.

### Conventions and Filters Have Different Roles

- `ObservationConvention` defines the Observation name and key-values appropriate for the Context type.
- `ObservationFilter` transforms the Context when the Observation stops, before the handler's `onStop` callback.
- `ObservationHandler` creates metrics, spans, or other telemetry behavior from the lifecycle.
- `ObservationPredicate` decides whether an Observation is created.

Normalize data right inside the convention or instrumentation before adding it to the Observation. A filter can act as a post-processing layer, but it runs late: handlers that received `onStart`, events, or `onError` earlier may have already consumed the data.

## Normalizing Errors and Exception Metadata

### Use a Small Set of Error Categories

Dashboards typically need to know which group an error belongs to:

- `timeout`
- `dependency_unavailable`
- `rejected`
- `validation`
- `rate_limited`
- `internal`

These are controllable categories. They are better than arbitrary exception messages or error codes from external systems.

Example exception normalization:

~~~java
import java.util.concurrent.TimeoutException;

public final class ErrorCategories {
    private ErrorCategories() {
    }

    public static String classify(Throwable error) {
        if (error instanceof TimeoutException) {
            return "timeout";
        }
        if (error instanceof DependencyUnavailableException) {
            return "dependency_unavailable";
        }
        if (error instanceof PaymentDeclinedException) {
            return "rejected";
        }
        if (error instanceof IllegalArgumentException) {
            return "validation";
        }
        return "internal";
    }
}
~~~

The category can be recorded as a low-cardinality key-value:

~~~java
Observation observation = Observation.createNotStarted(
        "payment.authorize", observationRegistry);
observation.start();
try (Observation.Scope scope = observation.openScope()) {
    try {
        return gateway.authorize(command);
    } catch (RuntimeException exception) {
        observation.lowCardinalityKeyValue(
                "error.category",
                ErrorCategories.classify(exception)
        );
        observation.error(exception);
        throw exception;
    }
} finally {
    observation.stop();
}
~~~

`error.category` serves metrics and aggregate analysis. `observation.error(exception)` provides the exception to handlers; exporters may record the exception type, message, or stack trace depending on configuration. Review handlers and exporters before allowing exceptions into traces.

Do not use `error.message` as a metric tag. Do not put raw provider error codes into tags if the code set is uncontrolled. Map external codes to internal categories.

### Exception Messages Can Contain Sensitive Data

OpenTelemetry semantic conventions warn that `exception.message` can contain sensitive data. Messages may include:

- SQL queries and bind parameter values.
- URLs or query strings containing tokens.
- Emails, phone numbers, or user data.
- Payload or message broker contents.
- Internal file paths, bucket names, or object keys.
- Request headers or credentials inserted into messages by libraries.

Do not assume exception messages are sanitized. If messages are needed for investigation, apply redaction where exceptions are created or transformed before export, and restrict access and retention. If you cannot reliably control them, record only the exception type and error category.

### Stack Traces Also Need Control

Stack traces can reveal internal package names, file paths, hostnames, SQL, data embedded in exception messages, or third-party library details. Do not put stack traces in metric tags. For logs and spans, enable them only when there is a clear operational purpose and an appropriate access policy.

If full exception details are needed for debugging, consider storing them in a log backend with stricter access control and linking them to traces via trace ID. Do not duplicate full exceptions into metrics.

### Distinguish Handled Exceptions from Actual Operation Failures

Not every thrown exception means an operation failed. An exception can be caught and converted into a valid business outcome, such as a cache miss or a fallback to another data source.

Distinguish between:

- Operation result: success, fallback, rejected, or failed.
- Exception event: an exception that occurred during execution.
- Error status: the span's error status according to semantic conventions and instrumentation policy.

Do not automatically attach `outcome=error` to every exception if the application handled the exception successfully. Conversely, do not mask real failures just because the method eventually returned a valid HTTP response.

## Meter Descriptions and Static Metadata

A meter description helps operators understand what quantity is being measured. The description should be a static sentence without runtime data:

~~~java
Timer.builder("payment.authorization.duration")
        .description("Processing duration for payment authorization requests")
        .tag("payment.method", "card")
        .register(registry);
~~~

Do not build descriptions from URLs, customer names, exception messages, or request input. Descriptions can be published by exporters alongside metric metadata and stored in the backend.

Metric names and tag keys should also not contain dynamic data. Use a stable name for a single quantity and use tags with bounded value sets for allowed dimensions.

## Log Fields, MDC, and Correlation IDs

Logs are generally more suitable than metrics for storing per-event details, yet logs can also contain sensitive data and are commonly indexed.

A structured log event can contain:

- `operation`: `payment.authorize`
- `outcome`: `rejected`
- `error.category`: `rejected`
- `trace_id`: trace correlation ID if allowed by policy
- `duration_ms`: processing time

Do not log raw request bodies, authorization headers, cookies, tokens, or full business objects. If logs need a reference, use a pseudonymized code or an approved transaction code.

MDC typically stores values per thread. When using an async executor, ensure proper context propagation and cleanup. Otherwise, the correlation ID or tenant of a previous request can appear in the logs of a subsequent request.

Correlation IDs have high cardinality but can be useful in logs/traces. They should not be metric tags. Do not forward correlation IDs into baggage or to other services without a clear purpose and policy.

## Trace Attributes and Baggage

Trace spans can carry high-cardinality attributes for investigating a specific request. Record only the necessary values:

- Use operation, destination type, and outcome for general analysis.
- Use a pseudonymized reference if you need to locate a specific entity.
- Avoid raw URLs, query strings, payloads, SQL parameters, and user input.
- Do not record passwords, tokens, cookies, private keys, or credentials.

Baggage differs from span attributes: baggage is designed to propagate across service boundaries. A baggage key can be placed in HTTP headers or message headers and continue traveling across multiple systems. Therefore:

- Do not put secrets or PII into baggage.
- Allow only a specific list of keys.
- Limit key/value sizes and counts.
- Do not copy all request headers or MDC into baggage.
- Verify that downstream services actually need the value.

Context propagation within a single process does not automatically mean propagating baggage over the network. The Micrometer Tracing propagator is responsible for injecting/extracting trace context and baggage into carriers. Manage the list of baggage fields in the dedicated tracing configuration.

## Why MeterFilter Does Not Replace Data Classification

`MeterFilter` can rename meters, add or remove tags, deny meters, and limit the number of tag values. For example, `maximumAllowableTags` helps prevent a meter from creating too many series.

However, a cardinality filter is not data loss prevention:

- Sensitive values may already have been recorded in the registry before the limit is triggered.
- One of the first accepted values could itself be a token or an email address.
- Filters do not protect trace attributes, logs, baggage, or other exporters.
- Limiting the number of values does not make the accepted values safe.

Normalize and strip sensitive data right at the source before creating meters. Use `MeterFilter` as an additional guardrail for cardinality and naming.

## Why ObservationFilter Does Not Replace Source Redaction

`ObservationFilter` runs when an Observation stops, before `onStop`. Handlers may already have received data during `onStart`, `onEvent`, or `onError`. Therefore, a filter removing a key at the end does not guarantee the data was never written to a span, log, or counter.

If data must not appear in telemetry:

1. Do not add that data to the Observation Context.
2. Do not put the data into exception messages if avoidable.
3. Normalize or strip values before creating a `KeyValue`.
4. Audit third-party instrumentation and handlers.
5. Use filters as a post-processing layer for valid keys that need adjustment.

Do not rely on `ObservationFilter` to hide unnecessary data collection upstream.

## Example: Payment Instrumentation with Classified Data

The following example records only bounded-set `method` and `outcome` values. Exceptions are marked on the Observation for handlers to process, while raw messages and payment references are not added to key-values:

~~~java
public AuthorizationResult authorize(PaymentCommand command) {
    String method = TelemetryValues.paymentMethod(command.paymentMethod());

    Observation observation = Observation.createNotStarted(
                    "payment.authorize", observationRegistry)
            .lowCardinalityKeyValue("payment.method", method);

    try {
        return observation.observe(() -> gateway.authorize(command));
    } catch (PaymentDeclinedException exception) {
        // A bounded category can be recorded in a separate metric or convention.
        rejectedPayments.increment();
        throw exception;
    }
}
~~~

In a real system, do not put the entire `PaymentCommand` into `Observation.Context`. If gateway exceptions can contain credentials or provider payloads, sanitize the message before handlers/exporters record the exception. If you need to classify the outcome on the same Observation, update the low-cardinality value at the appropriate time before stopping and verify which callback the handler reads the value in.

## Testing Exported Data

Unit tests should check both valid values and malicious inputs:

~~~java
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class TelemetryValuesTest {

    @Test
    void keepsPaymentMethodWithinBoundedSet() {
        assertThat(TelemetryValues.paymentMethod("CARD")).isEqualTo("card");
        assertThat(TelemetryValues.paymentMethod("wallet")).isEqualTo("wallet");
        assertThat(TelemetryValues.paymentMethod("unknown-value")).isEqualTo("other");
        assertThat(TelemetryValues.paymentMethod(null)).isEqualTo("other");
    }
}
~~~

For Observation, you can verify that low-cardinality key-values are added to the Timer and high-cardinality values do not become metric tags:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class ObservationDataClassificationTest {

    @Test
    void onlyLowCardinalityValuesBecomeMetricTags() {
        SimpleMeterRegistry meters = new SimpleMeterRegistry();
        ObservationRegistry observations = ObservationRegistry.create();
        observations.observationConfig().observationHandler(
                DefaultMeterObservationHandler.builder(meters).build());

        try {
            Observation.createNotStarted("payment.authorize", observations)
                    .lowCardinalityKeyValue("payment.method", "card")
                    .highCardinalityKeyValue("payment.reference", "ref-123")
                    .observe(() -> {
                    });

            Timer timer = meters.get("payment.authorize")
                    .tag("payment.method", "card")
                    .timer();

            assertThat(timer.count()).isEqualTo(1);
            assertThat(meters.find("payment.authorize")
                    .tag("payment.reference", "ref-123")
                    .timer()).isNull();
        } finally {
            meters.close();
        }
    }
}
~~~

This test verifies the cardinality semantics of `DefaultMeterObservationHandler`. It does not prove that the high-cardinality value was redacted from tracing. To test traces, you need to test the span exporter or the corresponding `ObservationHandler` and verify the actual attributes sent out.

### Testing Log and Exception Redaction

Add tests for these cases:

- Authorization headers and cookies do not appear in log events.
- Exception messages containing emails or tokens are stripped or replaced with a safe message.
- Stack traces are only emitted according to the chosen policy.
- Raw URLs/query strings do not appear in metric tags.
- Baggage contains only keys on the allow-list.
- No user ID, request ID, or message ID appears in metric labels.

Do not only inspect objects before the exporter. Inspect the final payload after handlers, processors, and exporters have transformed the data.

## Pre-Release Data Classification Process

For every new meter or Observation:

1. List the keys, data sources, and realistic example values.
2. Identify the operational purpose of each key.
3. Classify sensitivity according to organizational policy.
4. Estimate cardinality and the number of tag combinations.
5. Choose the appropriate signal: metrics, traces, logs, or do not collect.
6. Normalize values into an enum or bounded group whenever possible.
7. Identify which data must be redacted at the source.
8. Inspect conventions, handlers, filters, and exporters.
9. Test the final payload with synthetic data containing secrets/PII.
10. Verify backend access controls, retention, and data deletion processes.

A small data contract table can help with reviews:

| Key | Source | Classification | Cardinality | Signal | Rule |
|---|---|---|---|---|---|
| payment.method | Request enum | Internal | Low | Metrics, traces | Allow-list |
| payment.outcome | Processing result | Internal | Low | Metrics, traces | Fixed enum |
| payment.reference | Payment system | Confidential | High | None by default | Pseudonymous trace only when approved |
| exception.type | Runtime exception | Internal | Low/bounded | Logs, traces | Normalize wrapper |
| exception.message | Exception | Potentially confidential | Unstable | None by default | Redact or omit |
| authorization | HTTP header | Restricted | High | Do not collect | Strip at source |

## Common Mistakes

**Equating high cardinality with safe data.** High-cardinality key-values can still be recorded in traces and expose PII or secrets.

**Using user ID as a metric tag.** Each user can create a time series. Use aggregate metrics and controlled traces/logs when investigation is needed.

**Recording raw URLs or query strings.** Routes can contain IDs, tokens, or search queries. Use route templates.

**Putting exception messages into tags.** Messages have both unbounded cardinality and potential sensitive data.

**Assuming exception types are always safe.** Class names are usually less sensitive than messages, but still need normalization if there are dynamic classes or internal names that should not be exposed.

**Putting payloads into `Observation.Context`.** Handlers can read and export the Context. Store only minimal metadata.

**Relying on `ObservationFilter` to delete secrets.** Filters run at stop; handlers may have consumed the data earlier.

**Using `MeterFilter` as a security mechanism.** Cardinality limits do not remove PII or secrets that were already accepted.

**Copying the entire MDC or headers into baggage.** Baggage can propagate to many services and create additional data storage locations.

**Assuming logs are always safer than traces.** Logs are typically indexed and can be widely shared. Both require access control and retention policies.

**Only testing meters in the registry.** Data can be added in tracing handlers or exporters. Inspect the final payload of each signal.

## Implementation Checklist

1. Have a key list and data contract for each Observation.
2. Classify sensitivity separately from cardinality.
3. Do not put secret/restricted data into any signal.
4. Use only bounded-set low-cardinality values for metric tags.
5. Use high-cardinality trace attributes only with clear purpose and approval.
6. Use route templates instead of raw URLs.
7. Normalize error categories and error codes.
8. Review `exception.message` and `exception.stacktrace`.
9. Keep meter descriptions static, without runtime data.
10. Do not store full business objects in `Observation.Context`.
11. Limit baggage keys, sizes, and propagation scope.
12. Redact at the source; do not rely on late-running filters.
13. Inspect metrics, traces, logs, and baggage after the exporter.
14. Verify access control, retention, and data deletion workflows.

## Conclusion

Data classification in Micrometer requires evaluating both cardinality and sensitivity. `DefaultMeterObservationHandler` uses low-cardinality key-values as meter tags; tracing integrations can export both low- and high-cardinality values into spans depending on configuration. High cardinality does not make data safe. Normalize tags at the source, use bounded error categories, control exception messages and stack traces, treat `Observation.Context` and baggage as potentially exported data, and do not rely on `MeterFilter` or `ObservationFilter` as substitutes for redaction. Testing the final payloads of metrics, traces, and logs ensures instrumentation remains both operationally useful and compliant with data policies.

## References

- [Spring Framework - Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): Observation Context, conventions, and low/high-cardinality KeyValues.
- [Spring Boot - Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): how Spring Boot uses Micrometer Observation and distributes low/high-cardinality tags.
- [Micrometer - Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): handler lifecycle, meter tags, and cardinality limits.
- [OpenTelemetry - Exception Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/exceptions/exceptions-spans/): exception type, message, stack trace, and warnings that messages may contain sensitive data.
- [OpenTelemetry - Semantic Conventions](https://opentelemetry.io/docs/specs/otel/semantic-conventions/): attribute and key naming conventions for telemetry.
- [OpenTelemetry - How to Write Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/how-to-write-conventions/): explicitly notes when attributes may contain PII or sensitive data.
