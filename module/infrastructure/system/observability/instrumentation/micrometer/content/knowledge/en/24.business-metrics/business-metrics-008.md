# Choosing Stable Error Groups and Attaching Metric Interpretation Guidance

Business metrics are valuable only when readers understand precisely which event is counted, what counts as success, and what each error group means. If a counter increments because every exception gets attached to a dynamic tag, dashboards will quickly accumulate too many series while still failing to show which error needs attention first. If a tag stores raw exception messages, every request can produce a new value and cause unbounded cardinality growth.

Good design classifies errors at the business boundary into a stable set of groups with clear definitions and interpretation actions. Micrometer allows describing meters with descriptions and base units; tags express analysis dimensions with bounded value domains. More detailed explanations belong in a metric contract document, dashboard descriptions, or versioned runbooks, rather than turning tags into a dumping ground for error messages.

## Objectives

After this lesson, you will be able to:

- Build a business and technical error taxonomy with a stable set of values.
- Distinguish business rejections from technical system failures.
- Map exceptions and external error codes into low-cardinality error groups.
- Choose appropriate tags for outcome and error type.
- Attach meaning, units, counting boundaries, and interpretation guidance using meter descriptions.
- Write error rate queries with clear denominators.
- Keep diagnostic details in logs/traces and link dashboards to runbooks.
- Test the taxonomy, meter IDs, and description contents.

## Why group errors before recording metrics?

An application can throw many different exceptions, but not every exception class needs its own metric series. Conversely, multiple exception classes can represent the same operational cause. For example, socket timeout, read timeout, and HTTP client timeout can all be classified as `dependency_timeout` if the remediation action is the same.

Grouping errors helps answer meaningful operational questions:

- Did errors come from invalid input, business rules, or dependencies?
- Which error group is rising fastest?
- Which error group is affecting an operation's success rate?
- Does the error call for retries, checking quotas, reviewing an API contract, or escalating to the infrastructure team?
- Did an error spike correlate with a deployment or dependency change?

If you only record `exception=java.net.SocketTimeoutException` or `message=Read timed out after 3021ms for request ...`, metrics get fragmented by wrapper classes, message text, URLs, IDs, and random values. Operators end up manually grouping those strings on every query.

## Distinguish business outcome from error type

Not every non-successful result is a technical error. A payment declined for insufficient funds can be a valid business decision. A request rejected because input fails domain rules can also be an expected domain result.

Separate at least two concepts:

- `outcome` describes the result of the operation: `approved`, `declined`, or `failed`.
- `error.type` describes the failure class that caused a technical or operational failure, such as `dependency_timeout` or `dependency_unavailable`.

For operations that finish successfully, do not attach `error.type`. For rejected business decisions, record `outcome=declined` and a bounded business reason if breakdown is needed. Attach `error.type` only when the operation ends in failure according to the metric contract.

OpenTelemetry semantic conventions also require `error.type` values to be predictable, low-cardinality, and documented. If a domain has its own error codes, keep them in domain-specific attributes; `error.type` describes the failure class at a general level. This separation lets metrics align with spans and logs without forcing every business code into a technical taxonomy.

| Result | Example | outcome | error.type |
|---|---|---|---|
| Success | Payment gateway approves | approved | Omitted |
| Business rejection | Insufficient balance, expired card | declined | Omitted if this is a normal business decision |
| Dependency error | Gateway timeout or unreachable | failed | dependency_timeout / dependency_unavailable |
| Internal error | Unexpected processing error | failed | internal_error |

If the system treats a business rejection as a failure for KPI purposes, you can still compute a separate decline rate. Name queries and dashboards clearly so decline rates are not mixed with technical error rates.

## Design a stable error taxonomy

A taxonomy should have enough groups that each group leads to a distinct interpretation or action. If two groups are always handled identically, they may be split too finely. If one group mixes causes with very different remediations, split the group.

Example for a payment flow:

| error.type | Definition | Interpretation and action |
|---|---|---|
| dependency_timeout | Dependency did not respond within configured timeout | Check latency, timeouts, retries, and dependency health |
| dependency_unavailable | Cannot connect or dependency reports unavailable | Check network, health, circuit breakers, and provider incidents |
| invalid_upstream_response | Response violates schema or cannot be decoded | Check contract, API version, and sample payloads in traces/logs |
| rate_limited | Request throttled by quota or rate limit | Check quotas, sending rate, and backoff policies |
| internal_error | Internal error identified and classified in application code | Inspect logs/traces by correlation ID and check recent deployments |
| unknown | Error not yet recognized by classifier or unmapped | Investigate, add controlled mapping; monitor unknown share |

Business reasons should have their own taxonomy:

| payment.decline.reason | Meaning |
|---|---|
| insufficient_funds | Insufficient balance or credit limit |
| card_expired | Card has expired |
| risk_rejected | Rejected by anti-fraud rules |
| issuer_declined | Declined by issuing institution |
| other | Reason outside published categories |

These values are examples. Use domain codes agreed upon in the business contract. Do not use verbatim provider messages as tag values.

### Criteria for a good error group

An error group should:

1. Have a stable name across deployments.
2. Have a clear enough definition that two development teams classify the same way.
3. Have a bounded value set controlled in code.
4. Carry distinct operational meaning, such as retry, check dependency, or investigate internal logic.
5. Contain no per-request, user, transaction, or timestamp data.
6. Be documentable and testable with representative cases.

Do not rename a group just because an exception class was renamed. If you change the taxonomy, treat it as a metric contract change and update dashboards, alerts, and docs together.

## Map exceptions to error groups

Classification should occur at the boundary where the application understands the semantics of the error: application services, dependency adapters, or layers translating exceptions into domain results. Do not let each controller invent its own tag names.

Example enum:

~~~java
public enum FailureGroup {
    DEPENDENCY_TIMEOUT("dependency_timeout"),
    DEPENDENCY_UNAVAILABLE("dependency_unavailable"),
    INVALID_UPSTREAM_RESPONSE("invalid_upstream_response"),
    RATE_LIMITED("rate_limited"),
    INTERNAL_ERROR("internal_error"),
    UNKNOWN("unknown");

    private final String tagValue;

    FailureGroup(String tagValue) {
        this.tagValue = tagValue;
    }

    public String tagValue() {
        return tagValue;
    }
}
~~~

A classifier maps known exceptions to that set of values:

~~~java
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.util.concurrent.TimeoutException;

public final class FailureClassifier {

    private FailureClassifier() {
    }

    public static FailureGroup classify(Throwable error) {
        if (error instanceof SocketTimeoutException
                || error instanceof TimeoutException) {
            return FailureGroup.DEPENDENCY_TIMEOUT;
        }

        if (error instanceof ConnectException) {
            return FailureGroup.DEPENDENCY_UNAVAILABLE;
        }

        // The following exceptions are application-defined domain types.
        if (error instanceof UpstreamPayloadException) {
            return FailureGroup.INVALID_UPSTREAM_RESPONSE;
        }

        if (error instanceof RateLimitExceededException) {
            return FailureGroup.RATE_LIMITED;
        }

        if (error instanceof InternalApplicationException) {
            return FailureGroup.INTERNAL_ERROR;
        }

        return FailureGroup.UNKNOWN;
    }
}
~~~

This classifier snippet is only an example; `UpstreamPayloadException`, `RateLimitExceededException`, and `InternalApplicationException` are application-defined exception types. In a real application, distinguish client invalid-input exceptions from invalid upstream responses. Do not map a generic exception to an upstream group if it can originate at many boundaries. Domain context matters more than a single class name.

You may unwrap wrapper exceptions if the wrapper adds no classification meaning and the inner cause is recognized. Only unwrap known wrappers; do not walk arbitrarily down to the root cause and ignore the adapter layer's meaning.

### Do not use exception messages as tags

The following values are unsuitable for metrics:

- Contents of `exception.getMessage()`.
- Stack traces or filenames/line numbers.
- Full URLs with query parameters or dynamic IDs.
- Payment IDs, order IDs, customer IDs, request IDs.
- Payloads or response bodies from dependencies.
- User-supplied input.

Record those details in logs or traces in compliance with security policies, and link them via a correlation ID. Metrics answer aggregate trends; logs and traces help investigate specific occurrences.

## Name meters and tags for interpretability

Meter names should clearly state the measured quantity. Micrometer recommends lowercase dot-separated naming; registries convert names into backend-appropriate formats.

Examples:

| Meter name | Meaning |
|---|---|
| business.payment.authorization | Duration of the authorization operation |
| business.payment.failures | Number of payment operations ending in technical error |
| business.orders.created | Number of orders successfully created |
| business.payment.declines | Number of business decline decisions |

Tags should describe useful analysis dimensions with bounded value domains:

| Tag | Examples | Notes |
|---|---|---|
| operation | authorize, capture, refund | Defined set of operations |
| outcome | approved, declined, failed | Covers successful and unsuccessful outcomes |
| error.type | dependency_timeout, internal_error | Attached only when operation ends in failure |
| payment.decline.reason | insufficient_funds, card_expired | Attached only for business declines |
| provider | gateway_a, gateway_b | Configured list of providers |
| channel | web, mobile, partner | Bounded channel groups |

Do not put error messages in meter names. Do not create a separate meter name per transaction code or per exception. Meter names should stay stable, while tags slice by approved dimensions.

## Attach interpretation guidance with description and base unit

Micrometer lets you set a description and base unit when creating meters via builders. The description should answer what the meter measures, when it increments, event scope, and what is excluded. The base unit clarifies the unit of a counter or summary.

Example technical error counter:

~~~java
Counter failures = Counter.builder("business.payment.failures")
    .description(
        "Authorization operations ending in technical error; " +
        "excludes business declines and successful operations."
    )
    .baseUnit("operations")
    .tag("operation", "authorize")
    .tag("error.type", "dependency_timeout")
    .register(registry);

failures.increment();
~~~

A helpful description can specify:

- Measured entity: authorization operation.
- Unit: operations.
- Recording boundary: completion of one authorization.
- Scope: classified technical failures.
- Exclusions: valid declines and internal retries if the metric counts logical operations.

A description is not a full runbook. Not all backends display descriptions the same way, and a description does not replace taxonomy definitions, dashboard explanations, or troubleshooting guides. Put a concise, durable summary in the meter; store detailed instructions in versioned documentation and link to it from dashboards or alerts.

### Write a metric contract

A metric contract can include:

| Field | Example |
|---|---|
| Metric | business.payment.authorization |
| Owner | Payment team |
| Unit | One logical authorization operation |
| Event boundary | From authorization start to final result |
| outcome | approved, declined, failed |
| error.type | dependency_timeout, dependency_unavailable, invalid_upstream_response, rate_limited, internal_error, unknown |
| Exclusions | Does not count validation blocked before calling gateway |
| Retry semantics | One sample per logical operation; duration includes retries |
| Denominator | Total authorization operations completed in the window |
| Interpretation | Distinguish business declines from technical errors |
| Runbook | Guide for checking gateway, timeouts, quotas, and traces |

A metric contract keeps dashboards, alerts, and code aligned on the same definitions. When changing denominators or counting boundaries, update the contract; otherwise, pre- and post-deploy metrics may no longer be comparable.

## Record outcomes and error groups with Timer

A Timer measures both duration and count. You can use a single timer for approved, declined, and failed outcomes. When the operation fails, attach the classified error.type; when it succeeds or is validly declined, omit error.type.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class PaymentService {

    private final MeterRegistry registry;
    private final PaymentGateway gateway;

    public PaymentService(
        MeterRegistry registry,
        PaymentGateway gateway
    ) {
        this.registry = registry;
        this.gateway = gateway;
    }

    public PaymentResult authorize(PaymentCommand command)
            throws Exception {
        Timer.Sample sample = Timer.start(registry);

        String outcome = "approved";
        String errorType = null;
        String declineReason = null;

        try {
            PaymentResult result = gateway.authorize(command);

            if (result.isDeclined()) {
                outcome = "declined";
                declineReason = result.declineReason().metricValue();
            }

            return result;
        } catch (Exception exception) {
            outcome = "failed";
            errorType = FailureClassifier.classify(exception).tagValue();
            throw exception;
        } finally {
            Timer.Builder timer = Timer.builder(
                    "business.payment.authorization"
                )
                .description(
                    "Duration of one logical authorization operation " +
                    "from start to final outcome; includes internal retries."
                )
                .tag("operation", "authorize")
                .tag("outcome", outcome);

            if (errorType != null) {
                timer.tag("error.type", errorType);
            }

            if (declineReason != null) {
                timer.tag("payment.decline.reason", declineReason);
            }

            sample.stop(timer.register(registry));
        }
    }
}
~~~

The example assumes the gateway returns a domain result for business declines and throws an exception for technical errors. In a real system, adapt to the gateway's API contract and clearly distinguish handled errors from errors propagated to the caller.

If you need to measure each retry attempt rather than the whole logical operation, create a separate meter whose name and description indicate attempts. Do not mix one sample per whole operation with multiple samples per attempt in the same metric if dashboards cannot distinguish the two counting units.

### When is a separate Counter needed?

Timer already exposes a count of recorded operations. If you only need the error rate of operations already timed by a Timer, do not create a duplicate Counter just to count the same events. A separate Counter is appropriate when there is an independent business event without a duration or when a distinct metric contract is required.

Example counter for order completion event:

~~~java
Counter orderCreated = Counter.builder("business.orders.created")
    .description(
        "Number of orders successfully created after committing the transaction."
    )
    .baseUnit("orders")
    .tag("channel", "web")
    .register(registry);

orderCreated.increment();
~~~

Place the increment point after the transaction reaches the state defined as created. If incremented before commit, the metric can count an order that later rolls back.

## Use MeterFilter as a guardrail

Classifying at the source remains the primary mechanism. MeterFilter can enforce limits on tag values or meter counts to keep an instrumentation bug from growing the registry uncontrollably:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;

registry.config().meterFilter(
    MeterFilter.maximumAllowableTags(
        "business.payment.authorization",
        "error.type",
        8,
        MeterFilter.deny()
    )
);
~~~

The filter above denies registering new meters when the number of error.type values exceeds the set limit for the matching meter. This is a guardrail, not a classification solution. Once the limit is exceeded, new meters may become no-op and data is dropped; the filter does not automatically collapse unfamiliar errors into unknown.

Therefore, map unrecognized values to the unknown group before creating meters. Keep the filter as a last line of defense and monitor logs or diagnostics when limits are hit.

Do not use replaceTagValues to hide an uncontrolled taxonomy when code can classify more accurately. Normalizing at the business boundary keeps logs, traces, and metrics sharing the same meaning.

## Query and interpret error rates

Suppose the Timer is exported as a Prometheus histogram with a count metric named `business_payment_authorization_seconds_count`. Count technical error rates by group:

~~~promql
sum by (error_type) (
  rate(
    business_payment_authorization_seconds_count{
      outcome="failed"
    }[5m]
  )
)
~~~

Technical error rate over total authorization operations:

~~~promql
sum(
  rate(
    business_payment_authorization_seconds_count{
      outcome="failed"
    }[5m]
  )
)
/
sum(
  rate(business_payment_authorization_seconds_count[5m])
)
~~~

Business decline rate:

~~~promql
sum(
  rate(
    business_payment_authorization_seconds_count{
      outcome="declined"
    }[5m]
  )
)
/
sum(
  rate(business_payment_authorization_seconds_count[5m])
)
~~~

Metric and label names above are examples following Prometheus naming conventions. Verify the actual export endpoint before using queries. Dotted tag keys such as error.type are typically normalized to error_type in Prometheus.

If the denominator has no traffic, the ratio is meaningless. Do not force the denominator to 1 just so dashboards show 0%, because that misrepresents no traffic as zero errors. Display no data or add a separate traffic panel.

When aggregating across multiple replicas, apply rate to counters first and then sum. Do not average per-replica error rates when traffic differs across replicas; sum errors and total operations before dividing to get a traffic-weighted ratio.

## Interpretation guidance in dashboards and alerts

Dashboards should help viewers immediately understand what a metric represents. A panel set for payment authorization might include:

| Panel | Calculation | Interpretation guidance |
|---|---|---|
| Authorization throughput | Rate of Timer count | Volume of logical operations |
| Technical failure rate | Failed / total operations | Level of technical failures |
| Business decline rate | Declined / total operations | Rate of business-rejected decisions |
| Failure by error type | Rate grouped by error.type | Which error group contributes most |
| Authorization latency p95 | Histogram quantile | Tail latency of the operation |
| Unknown error share | Unknown failures / all failures | Quality of taxonomy and mapping |

In panel descriptions, state the time window, unit, denominator, and exclusions. For example: "Technical failure rate = operations ending in technical error / all authorization operations completed in 5 minutes; excludes business declines."

Runbooks can provide remediation steps per group:

- dependency_timeout: check dependency latency, client timeouts, retries, and saturation.
- dependency_unavailable: check network, health endpoints, DNS, circuit breakers, and provider incidents.
- invalid_upstream_response: inspect traces/logs with redacted payloads, verify schema and contract version.
- rate_limited: check quotas, traffic bursts, backoff, and retry policy.
- internal_error: correlate with deployments, stack traces, and code changes around when errors spiked.
- unknown: identify uncategorized errors, add mappings and tests to avoid accumulating in the fallback group.

Alerts should tie to meaningful conditions. For example, alert when the technical error rate exceeds a threshold over a sufficient duration with enough traffic. Do not alert simply because an error group appeared once if it has no significant operational impact.

## Test the taxonomy and meter contract

Test the classifier to ensure exceptions map to stable groups:

~~~java
import org.junit.jupiter.api.Test;

import java.net.SocketTimeoutException;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void classifiesSocketTimeoutAsDependencyTimeout() {
    assertEquals(
        FailureGroup.DEPENDENCY_TIMEOUT,
        FailureClassifier.classify(new SocketTimeoutException())
    );
}

@Test
void mapsUnknownFailureToUnknownGroup() {
    assertEquals(
        FailureGroup.UNKNOWN,
        FailureClassifier.classify(new RuntimeException())
    );
}
~~~

Test meters using SimpleMeterRegistry:

~~~java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import java.time.Duration;

import static org.junit.jupiter.api.Assertions.assertEquals;

SimpleMeterRegistry registry = new SimpleMeterRegistry();

Timer failed = Timer.builder("business.payment.authorization")
    .tag("operation", "authorize")
    .tag("outcome", "failed")
    .tag("error.type", "dependency_timeout")
    .register(registry);

failed.record(Duration.ofMillis(250));

assertEquals(
    1.0,
    registry.get("business.payment.authorization")
        .tag("outcome", "failed")
        .tag("error.type", "dependency_timeout")
        .timer()
        .count()
);

registry.close();
~~~

Additional checks to verify:

- Successes omit error.type.
- Business declines are separated from technical errors.
- All known exceptions map to published groups.
- Unknown exceptions fall into the stable fallback group.
- No exception messages, IDs, or dynamic URLs appear in tags.
- Descriptions state counting boundaries, units, and exclusions.
- Meter names and tags do not change unintentionally across deployments.
- Exported metrics have the expected names, labels, and units in the backend.

SimpleMeterRegistry verifies in-process instrumentation. Also test the target registry if you need to confirm exported formats and metadata.

## Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using exception message as a tag | Cardinality grows per request and may leak data | Map to bounded error groups; store messages in logs |
| Treating business declines as technical errors | Error rates get inflated and alerts misfire | Separate outcome declined and error.type |
| Unbounded unknown group | Each unfamiliar error creates a new series | Use a fixed fallback and monitor unknown share |
| Overly granular error groups | Dashboards have many series that are hard to act on | Merge groups that share the same interpretation |
| Overly broad error groups | Cannot tell which dependency or logic to check | Split groups when remediation actions differ |
| Description only repeats the metric name | Readers do not know denominator or counting boundary | Describe units, event boundary, and exclusions |
| Duplicating Counter alongside Timer count | Creates two measurements for the same event | Use Timer count when already timing duration |
| Counting attempts and logical operations in one metric | Retries make counts and ratios hard to interpret | Define separate metrics for attempts and operations |
| Dividing error rate with no traffic | No data gets interpreted as 0% error | Preserve no data and track traffic separately |
| Changing taxonomy without updating dashboards | New series split history and break alerts | Version metric contracts and roll out together |

## Takeaways

- Classify errors at the business boundary into a stable set of groups with clear definitions and interpretation actions.
- Separate business outcomes like approved/declined from technical errors like dependency_timeout/internal_error.
- Use error.type with predictable, low-cardinality, documented values.
- Omit error.type on successful operations; use domain-specific tags for business decline reasons.
- Do not put exception messages, stack traces, request IDs, user IDs, or transaction IDs into tags.
- Use description and baseUnit to document the meter; use metric contracts and runbooks for detailed guidance.
- Timer already provides count; do not create a duplicate Counter for the same operation just to count.
- Clarify whether one sample represents an attempt or a logical operation, especially when retries exist.
- Compute rates as total errors divided by total operations over the same window; do not average per-replica rates.
- Test mappings, tags, descriptions, and exported data before using metrics for alerting.

When error groups have stable names and every metric has a clear definition, dashboards shift from listing exceptions to explaining causes and investigation paths. Operators know what a number counts, what is excluded, and where to look when trends change.

## References

- [Micrometer: Meters](https://docs.micrometer.io/micrometer/reference/concepts/meters.html) — meter identity, meter types, and metadata.
- [Micrometer: Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html) — counters, rates, descriptions, and base units.
- [Micrometer: Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html) — limiting meter counts and tag value counts.
- [Micrometer: Naming Meters](https://docs.micrometer.io/micrometer/reference/concepts/naming.html) — portable meter and tag naming conventions.
- [OpenTelemetry: Recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/) — recording error types on metrics, spans, and logs.
- [OpenTelemetry: HTTP metrics semantic conventions](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/) — predictable, low-cardinality error.type and low-cardinality route templates.
