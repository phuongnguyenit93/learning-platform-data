# Do not put personal data into metrics

Metrics help operations teams answer questions such as: which module is slow, how many events are published, whether the error rate is rising or falling, and how the system is using resources. To answer those questions, metrics need grouping dimensions such as module, event type, HTTP method, or outcome. These dimensions should have a finite set of values and must not identify an individual.

Putting emails, phone numbers, user IDs, customer IDs, session IDs, IP addresses, or other personal data into metric labels creates two risks. First, each new value can create a new time series, increasing memory usage, ingestion cost, and query cost. Second, metrics are typically scraped, stored, and shared across many operations teams; labels can expose personal data in dashboards, APIs, exports, or backups.

In a Spring Boot application using Spring Modulith, control data right where observations and meters are created. Modules such as order, inventory, billing, and notification should emit metrics by module, event type, and processing outcome. When a specific transaction must be investigated, use logs/traces with separate authorization and retention policies; moving a value into a trace does not automatically make that value safe.

This lesson belongs to the **Security** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The goal is to design metrics useful enough to observe modular architecture without turning the monitoring system into a store of personal identifiers.

> **Principle:** metric labels only contain classified dimensions with a bounded set of values. Do not put personal data directly or in hashed form into metrics. If per-user analysis is needed, use a business analytics system with appropriate access control, purpose limitation, and retention periods.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Explain why metric labels are unsuitable for storing personal data.
2. Distinguish cardinality from data sensitivity.
3. Choose appropriate low-cardinality dimensions for Spring Modulith metrics.
4. Distinguish Micrometer Observation metadata routed to metrics versus traces.
5. Prevent sensitive data from entering meters via instrumentation design and MeterFilter.
6. Understand the limitations of hashing, pseudonymization, and redaction.
7. Inspect Prometheus exposition, meter registries, logs, and traces to detect leaks.
8. Establish an incident response procedure when personal data has already appeared in a metric backend.

## 2. Why are metrics not a place to store personal data?

Metrics are measurement data aggregated over time and grouping dimensions. Example:

~~~text
orders.completed{
  module="order",
  event_type="OrderCompleted",
  outcome="success"
} 125
~~~

The metric above answers how many orders completed, which event type, and what the outcome was. It does not need to know who the specific customer is.

If a customer identifier is added:

~~~text
orders.completed{
  module="order",
  customer_id="customer-938271"
} 1
~~~

each customer can create a separate time series. That data is both hard to aggregate at scale and exposes the link between customers and purchasing activity.

### Four reasons to keep personal data out of metrics

**Cardinality and performance.** Each combination of metric name and label values can create a time series. A label accepting unbounded values such as emails, user IDs, or request IDs can generate thousands to millions of series.

**Access scope.** Metrics are typically read by dashboards, alert engines, SREs, monitoring platforms, billing systems, and export APIs. Someone permitted to view metrics may not be permitted to view customer lists.

**Retention time and copies.** Metrics can be stored across multiple backends, remote-write destinations, replicas, snapshots, and backups. Removing a label from a dashboard does not delete already-ingested data.

**Linkability.** A value may not directly state a user's name yet still combine with timestamps, region, tenant, event type, or external data to identify an individual.

## 3. Cardinality and sensitivity are two separate criteria

Cardinality should not be used as the sole criterion to decide whether data is allowed in metrics.

| Data | Typical cardinality | Privacy risk | Use as metric label? |
| --- | --- | --- | --- |
| HTTP method | Low | Low | Yes, if needed |
| Outcome success/failure | Low | Low | Yes |
| Module identifier | Low | Low | Yes |
| Event type allowlist | Low | Low | Yes |
| Email | Very high | Directly identifying | No |
| Phone number | High | Directly identifying | No |
| User/customer ID | High | Identifying or linkable | No |
| Session ID/request ID | High | Can link personal activity | No |
| IP address | High | Can be personal data / device identifier | No |
| Exact date of birth | Can be high | Sensitive when combined with other attributes | No |
| Gender or age group | Can be low | Can be personal data or sensitive attribute depending on context | Consider only approved, genuinely needed aggregated dimensions |
| Very granular geographic area | High | Can identify personal location | No |
| Broad aggregated geographic group | Lower | Can still be sensitive if groups are too small | Use only after risk assessment |

**Low cardinality does not mean harmless.** A label with only two values can still reveal personal attributes if metrics are grouped by a sensitive characteristic. Conversely, an internal identifier that is not direct PII can still produce very high cardinality and link to personal data in another system.

Therefore, evaluate independently:

- **Privacy classification:** does the value identify, describe, or link to an individual?
- **Cardinality:** is the value set bounded and stable?
- **Purpose:** does the dashboard/alert genuinely need this dimension?
- **Access and retention:** who can read it and how long is the data kept?

## 4. Data that must not be put into metric labels

The following list shows common examples that must be blocked in instrumentation:

| Category | Examples | Alternative |
| --- | --- | --- |
| Personal identifiers | email, full name, phone number, username | Omit from metrics; use outcome/module for aggregation |
| Account identifiers | user ID, customer ID, account number | Do not put in labels; use business aggregates |
| Session/transaction identifiers | session ID, request ID, order ID, payment ID | Use controlled trace/log correlation; metrics only count totals |
| Network identifiers | IP address, MAC address, device ID | Group by client type or outcome if needed |
| Location | GPS, exact coordinates, home address | Do not emit; if a valid purpose exists, use only sufficiently large geographic groups after assessment |
| Financial data | card number, bank account, amount tied to an individual | Use aggregated metrics by currency/operation/outcome; no identifiers |
| Health data | diagnosis, condition code, medical record | Do not put into telemetry metrics |
| Authentication secrets | password, access token, cookie, session token | Never write to any metric/label |
| Free-form content | search query, comment, URL query string, exception message | Do not use as labels; standardize or omit |

Do not take request paths or query strings directly as tags. For example, `/customers/12345/orders?email=a@example.com` must be normalized to a route template such as `/customers/{customerId}/orders` or omitted from metrics if unnecessary.

## 5. Designing metrics for application modules

With Spring Modulith, the goal is to measure module boundaries and interactions. Choose fixed dimensions:

| Dimension | Example values | Used to answer |
| --- | --- | --- |
| module | order, inventory, billing, notification | Which module is active or failing? |
| event_type | OrderCompleted, StockReserved | Which event type is published? |
| outcome | success, failure, ignored | What is the processing result? |
| operation | reserve, release, charge | Which operation is slow? |
| dependency | inventory-db, payment-gateway | Which downstream dependency has issues? |
| status_group | 2xx, 4xx, 5xx | Which HTTP response group is rising? |
| environment | staging, production | Which environment has issues? |

The values above must come from an internal allowlist or enum. Do not directly use arbitrary client-supplied values.

### Be careful with common tags

Spring Boot lets you declare common observation key-values to attach environmental dimensions like region or stack to every observation. These values are low-cardinality and go into metrics/traces. Use only stable infrastructure attributes:

~~~yaml
management:
  observations:
    key-values:
      region: ap-southeast-1
      stack: production
~~~

Do not place emails, user IDs, customer IDs, IP addresses, or arbitrary tenant IDs into common tags. A common tag attached to every observation can leak data broadly and multiply time series across every meter.

### Safer metric examples

~~~text
module.events.published{
  module="order",
  event_type="OrderCompleted"
} 125

module.event.listener.completed{
  module="inventory",
  event_type="OrderCompleted",
  outcome="success"
} 120

module.event.listener.failed{
  module="inventory",
  event_type="OrderCompleted",
  outcome="dependency_error"
} 5
~~~

These metrics help detect discrepancies between published events and completed listeners. There is no need to add customer ID or order ID to labels to compute totals.

The labels in the example represent an illustrative application-standardized schema; actual meter names and tag keys should be confirmed from the registry/exposition of the Spring Modulith version in use. Spring Modulith Insight provides publication metrics such as `module.events.published`. This metric counts published events and does not prove listeners processed them successfully. If consumer observability is needed, create dedicated completion/failure metrics with low-cardinality event type and listener/module identifiers.

## 6. Micrometer Observation: low-cardinality and high-cardinality

Spring Boot uses Micrometer Observation to produce metrics and traces. Each Observation has metadata KeyValues:

- **Low-cardinality KeyValues** go into metrics and traces.
- **High-cardinality KeyValues** go only into traces.

This is a cardinality split, not a privacy classification mechanism. If an email or user ID is placed into a high-cardinality key, that value can still appear in the trace backend.

Example Observation configuration:

~~~java
package com.example.shop.inventory;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
class InventoryObservation {

    private final ObservationRegistry observationRegistry;

    InventoryObservation(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    void reserveStock(Runnable operation, String outcome) {
        Observation.createNotStarted("inventory.reserve", observationRegistry)
                .lowCardinalityKeyValue("module", "inventory")
                .lowCardinalityKeyValue("event.type", "StockReservationRequested")
                .lowCardinalityKeyValue("outcome", normalizeOutcome(outcome))
                .observe(operation);
    }

    private String normalizeOutcome(String outcome) {
        if (outcome == null) {
            return "other";
        }

        return switch (outcome) {
            case "success", "dependency_error", "insufficient_stock" -> outcome;
            default -> "other";
        };
    }
}
~~~

The Observation above emits only bounded values into metrics/traces. Do not add emails, customer IDs, order IDs, or payload data to low-cardinality keys.

If correlation to a specific operation is needed, prefer system-generated trace context/request correlation IDs governed by the trace backend's policy. Do not use personal identifiers as metric tags. Adding high-cardinality attributes to traces still requires evaluating access permissions, retention, and linkability.

## 7. Do not use hashing to bypass the rules

A common pattern is hashing an email or customer ID and putting the hash into a metric label:

~~~java
String tag = sha256(customer.getEmail());
registry.counter("orders.completed", "customer", tag).increment();
~~~

This is still an unsuitable design:

1. Each user still generates a distinct value, so cardinality barely drops.
2. Stable hashes allow linking the same person's activity across multiple metrics/time windows.
3. Emails and phone numbers have predictable value spaces; unkeyed hashes can be brute-forced via dictionary attacks.
4. Hashed data can still be treated as pseudonymous data if there is a way to link or re-identify it.
5. Hashing does not remove risk when data is exported, stored, queried, or shared.

**Pseudonymization is not anonymization.** Replacing an identifier with a hash does not automatically make it anonymous data. For metrics, still do not put hashes of user/customer/session IDs into labels.

If per-user analysis is required, move that requirement to a dedicated analytics system designed for individual-level data, with proper purpose controls, access controls, retention, pseudonymization, and deletion workflows. Operational metrics should receive data-minimized aggregated results.

## 8. Blocking sensitive tags with MeterFilter

The best safeguard is not creating sensitive tags at the source. For third-party instrumentation or legacy code, MeterFilter can act as an additional defense layer.

Example dropping certain tag keys from all meters:

~~~java
package com.example.shop.config;

import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MetricsPrivacyConfiguration {

    @Bean
    MeterFilter removeSensitiveTags() {
        return MeterFilter.ignoreTags(
                "userId",
                "customerId",
                "email",
                "phone",
                "sessionId",
                "clientIp"
        );
    }
}
~~~

Spring Boot automatically registers MeterFilter beans on the application-managed registry. The tag names in the example must be replaced with the actual keys emitted by your instrumentation.

MeterFilter is a defense layer at the metrics registry. It does not automatically remove similar values from:

- Micrometer Observation high-cardinality values already sent to traces.
- Log messages, MDC fields, or structured JSON.
- OpenTelemetry spans created directly outside MeterRegistry.
- Another exporter/SDK that does not pass through that registry.
- Data already ingested by the backend before the filter was added.

Therefore, fix the instrumentation source first; use MeterFilter to catch leftover configuration mistakes.

### Limiting the number of tag values

For non-sensitive dimensions that risk high cardinality, you can set a cap:

The snippet below is a method fragment inside a Spring configuration class, not a complete class:

~~~java
@Bean
MeterFilter limitUriValues() {
    return MeterFilter.maximumAllowableTags(
            "http.server.requests",
            "uri",
            100,
            MeterFilter.deny()
    );
}
~~~

This is a cardinality protection cap, not a general PII filter. If a URI contains an email or personal ID, normalize the URI at the source. Do not rely on a 100-value cap to let a few emails/customer IDs slip into metrics.

## 9. Normalizing and allowlisting values

Do not take label values directly from requests, event payloads, or exceptions. Instead, map inputs into a value from an allowed set:

~~~java
enum Outcome {
    SUCCESS,
    VALIDATION_ERROR,
    DEPENDENCY_ERROR,
    TIMEOUT,
    OTHER
}

static String metricOutcome(String rawOutcome) {
    if (rawOutcome == null) {
        return Outcome.OTHER.name().toLowerCase();
    }

    return switch (rawOutcome) {
        case "success" -> Outcome.SUCCESS.name().toLowerCase();
        case "validation_error" -> Outcome.VALIDATION_ERROR.name().toLowerCase();
        case "dependency_error" -> Outcome.DEPENDENCY_ERROR.name().toLowerCase();
        case "timeout" -> Outcome.TIMEOUT.name().toLowerCase();
        default -> Outcome.OTHER.name().toLowerCase();
    };
}
~~~

An allowlist caps cardinality and prevents arbitrary data from entering labels. Do not put raw exception messages into outcome; exception messages may contain emails, URLs, SQL parameters, tokens, or request contents.

For HTTP routes, use the framework-provided route template, such as `/orders/{orderId}`, instead of the expanded path `/orders/ORD-938271`. If a route template itself still exposes personal data due to URL design, exclude the route from metrics or use a fixed route category.

## 10. Distinguishing metrics from logs and traces

Not all data forbidden in metrics can be moved verbatim into logs/traces.

| Signal | Purpose | Data policy |
| --- | --- | --- |
| Metrics | Trends, aggregation, alerts, SLOs | Use only approved, low-cardinality dimensions, no PII |
| Traces | Following an execution across modules/dependencies | Add only necessary attributes; high-cardinality does not mean safe; avoid PII and secrets |
| Logs | Investigating events, errors, and behavior | Redact/mask sensitive data; restrict permissions, retention, and access |
| Audit records | Controlled operational evidence | Use dedicated storage and schema, with approved access/retention |

If support teams need help locating a transaction:

1. Use a system-generated trace ID or correlation ID to link related logs.
2. Do not put emails/customer IDs into metric labels.
3. If referencing a customer profile is necessary, use a business reference that does not directly reveal identity and store it only in systems permitted to hold that data.
4. Keep the reference-to-identity mapping table in a separately authorized business data store.
5. Do not put mapping tables or decryption secrets into telemetry backends.

A trace ID is also an identifier that can link multiple activities. Even though it is not an email or real name, avoid tying trace IDs to user profiles or making trace IDs metric labels.

## 11. Frequently overlooked leak points

PII can enter metrics indirectly via:

- URL paths or query strings containing emails, phone numbers, or account numbers.
- Exception messages containing request data or SQL parameters.
- Tags copied from event payloads.
- Tenant/customer IDs added as common tags.
- User-agent or client-provided headers containing identifiers.
- Metric names dynamically built from input values.
- Label values concatenated from uncontrolled module, operation, or error message strings.
- Dashboard variables or recording rules retaining sensitive dimensions.

Inspect both custom meters and auto-instrumentation from HTTP, database, messaging, and client libraries. Do not assume the framework automatically removes all sensitive data from every observation.

### Do not use raw URLs as labels

Wrong:

~~~java
registry.counter("http.requests", "url", request.getRequestURL().toString())
        .increment();
~~~

Better:

~~~java
registry.counter("http.requests",
        "route", "/orders/{orderId}",
        "method", "GET")
        .increment();
~~~

If the framework already provides HTTP server observation, prefer standard instrumentation and configure appropriate URI templates. Avoid adding a custom meter that duplicates a built-in meter.

### Do not use exception messages as labels

Wrong:

~~~java
registry.counter("payment.failures",
        "reason", exception.getMessage())
        .increment();
~~~

Better:

~~~java
registry.counter("payment.failures",
        "reason", classify(exception))
        .increment();
~~~

The `classify` function should return a fixed set of values such as `timeout`, `declined`, `dependency_error`, or `other`. Redacted exception details can be recorded in logs/traces per separate policy.

## 12. Checking the metric registry before export

Add tests to ensure sensitive tag keys do not appear in the registry:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Set;
import java.util.stream.Collectors;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;
import org.junit.jupiter.api.Test;

class MetricsPrivacyTest {

    @Test
    void sensitiveTagsAreRemovedFromMeters() {
        var registry = new SimpleMeterRegistry();
        registry.config().meterFilter(
                MeterFilter.ignoreTags("userId", "email", "customerId")
        );

        registry.counter(
                "orders.completed",
                "module", "order",
                "outcome", "success",
                "userId", "synthetic-user-123"
        ).increment();

        Set<String> tagKeys = registry.getMeters().stream()
                .flatMap(meter -> meter.getId().getTags().stream())
                .map(tag -> tag.getKey())
                .collect(Collectors.toSet());

        assertTrue(tagKeys.contains("module"));
        assertTrue(tagKeys.contains("outcome"));
        assertTrue(tagKeys.stream().noneMatch(
                Set.of("userId", "email", "customerId")::contains
        ));
    }
}
~~~

This tests `MeterFilter` and does not replace testing Observation, tracing, and exporters. In a real application, inspect both the Spring Boot-managed meter registry and the exposition of every enabled registry/exporter.

### Checking Prometheus exposition

In a test environment, scrape the Prometheus endpoint and verify:

- No label keys such as `email`, `user_id`, `customer_id`, `phone`, `session_id`.
- No synthetic test values such as `synthetic-user-123` or `privacy-canary@example.invalid`.
- URLs are exported as route templates, without path IDs or query strings.
- Label values belong strictly to the allowlist.
- Series count does not grow linearly with the number of users/transactions created in tests.

Do not use real emails, phone numbers, or real identifiers as canaries. Use synthetic values dedicated solely to testing.

## 13. High Cardinality Tags Detector

Micrometer provides High Cardinality Tags Detector to detect when a meter name is generating too many meters due to unbounded tag values.

Example enabling the detector on a registry:

~~~java
registry.config().withHighCardinalityTagsDetector();
~~~

Or configuring threshold and action upon detection:

~~~java
import io.micrometer.core.instrument.HighCardinalityTagsDetector;

import java.time.Duration;

registry.config().withHighCardinalityTagsDetector(r ->
        new HighCardinalityTagsDetector.Builder(r).threshold(1000)
                .delay(Duration.ofMinutes(5))
                .highCardinalityMeterInfoConsumer(info ->
                        logger.warn("Potential high cardinality meter: {} ({})",
                                info.getName(), info.getCount()))
                .build()
);
~~~

This is a fragment assuming `registry` and `logger` are already injected into a configuration bean.

The detector counts meters sharing the same name and warns when the threshold is exceeded. It is useful for spotting high-cardinality tags, but it does not identify which tag holds PII, does not detect all dynamically generated metric names, and does not prove data is safe.

Use the detector as a technical warning alongside metric tag allowlists, MeterFilter, privacy tests, instrumentation reviews, and checks of exposition/backend labels.

Do not simply raise the threshold when the detector warns. Find the source creating many meters and remove the unnecessary dimension.

## 14. Controlling data in traces and logs

Micrometer Observation can place high-cardinality KeyValues into traces. This helps the tracing backend locate a specific execution but can also create a data store containing personal identifiers.

Before adding an attribute to a trace, ask:

1. Is the value personal data or a secret?
2. Is it genuinely needed to investigate traces?
3. Can it be replaced by operation/outcome/category or a less sensitive reference?
4. Does the tracing backend have appropriate access controls and retention?
5. Could the value be copied into logs, span events, or error reports?

For logs:

- Do not log access tokens, passwords, cookies, or authorization headers.
- Do not log full request/response bodies by default.
- Redact/mask emails, phone numbers, payment data, and unnecessary identifiers.
- Restrict log read permissions and retention duration.
- Sanitize input data to prevent log injection.

Redaction at the Collector or log backend is defense-in-depth. It is best to avoid generating sensitive data at the source because data may have already passed through queues, temporary files, or exporters before redaction.

## 15. Handling cases where PII has already been put into metrics

If a metric is found to contain personal data:

1. **Stop new occurrences:** fix instrumentation or apply a filter at the source to halt exporting sensitive values.
2. **Determine scope:** metric names, label keys, start time, service instances, registries, and receiving backends.
3. **Identify copies:** check Prometheus, remote-write destinations, long-term storage, dashboards, snapshots, and backups.
4. **Assess risk:** determine what data was exposed, who had access, linkability/re-identification risk, and retention duration.
5. **Handle stored data:** execute deletion/retention or incident procedures per organizational policy and backend capabilities. Removing a label from code does not delete already-ingested time series.
6. **Check consumers:** update dashboards, recording rules, alerts, and queries so they no longer depend on the sensitive label.
7. **Verify:** re-scrape, inspect the backend, and confirm no leaked test/production values remain.
8. **Document:** record root cause, impact scope, remediation decisions, and regression tests.

Do not manually delete production data before verifying retention, legal hold, backups, and organizational incident/data-request procedures.

## 16. Instrumentation review checklist

### Before merging

- [ ] Every metric has a clear operational purpose.
- [ ] Metric names and tag keys are clearly defined.
- [ ] Every tag value comes from an enum/allowlist or route template.
- [ ] No email, phone, name, user/customer ID, or session/request ID in metric labels.
- [ ] No tokens, cookies, query strings, or exception messages in labels.
- [ ] No hashes of personal identifiers used to create metric dimensions.
- [ ] Cardinality is estimated by combinations of tag values.
- [ ] Custom Observations separate low-cardinality values from trace-only metadata.
- [ ] MeterFilter is used as an additional safeguard where needed.
- [ ] Unit/integration tests verify tag keys and values.

### Before deploying

- [ ] Prometheus exposition contains no test personal data.
- [ ] Dashboards/alerts group only by approved dimensions.
- [ ] Collectors/exporters do not re-introduce sensitive labels.
- [ ] Logs/traces have appropriate redaction, access control, and retention.
- [ ] Backends and backups have appropriate deletion/retention policies.
- [ ] An owner is assigned responsibility for the metric schema.

## 17. Practice exercise

Prepare a Spring Modulith application with `order`, `inventory`, and `billing` modules, Micrometer, Actuator, and a Prometheus registry.

1. Create a `module.events.published` counter with `module` and `event_type` labels.
2. Create a listener completion metric with `module`, `event_type`, and `outcome`.
3. Create an experimental meter with an `email` tag using synthetic data.
4. Add a `MeterFilter` to ignore `email`, `userId`, and `customerId`.
5. Verify the registry and Prometheus exposition no longer contain those tag keys.
6. Try putting an email into Observation high-cardinality metadata; confirm the value can still appear in traces and remove it from instrumentation.
7. Try adding a URL containing an ID to an HTTP metric; replace it with a route template.
8. Add High Cardinality Tags Detector and generate many synthetic values to observe the warning.
9. Verify dashboards do not group by user/customer identifiers.
10. Write an automated test that fails if a new metric has a tag key from the forbidden list.
11. Record series counts before/after and demonstrate that series count does not grow with the number of synthetic users.
12. Confirm logs/traces retain only approved metadata and have access/retention policies.

Result recording template:

| Scenario | Tag/attribute | Registry metric | Trace | Expected result |
| --- | --- | --- | --- | --- |
| Event publication | module, event_type | Yes | May have | Allowed if allowlisted |
| Listener outcome | outcome | Yes | May have | Enum only |
| Email test | email | No | No unless approved purpose exists | Blocked at source/filter |
| Customer ID test | customerId | No | No by default | Not emitted to telemetry |
| Route with ID | /orders/123 | No | May be normalized | Metric uses route template |
| Exception with payload | raw message | No | No by default | Use fixed error category |

### Self-check questions

1. Why can each new labelset create a new time series?
2. Is low cardinality sufficient to prove data is non-sensitive?
3. Why does high-cardinality `userId` metadata still carry privacy risk?
4. Does hashing an email reduce cardinality?
5. Why is `module.events.published` better than a metric carrying `order_id`?
6. Which export paths does `MeterFilter` protect and which does it not protect?
7. Why is a route template safer than a full URL?
8. What does High Cardinality Tags Detector detect and what does it miss?
9. If a metric backend has already stored emails, does removing the tag in code delete historical data?
10. When per-customer analysis is needed, what type of system and controls should be used?

## 18. Summary

Metrics are aggregated data for operations. Every combination of metric name and label values can create a time series, so unbounded identifiers such as email, phone, user/customer ID, session ID, request ID, or trace ID both inflate cardinality and introduce privacy risks. Low cardinality does not automatically mean data is permitted either; both sensitivity and linkability must be evaluated.

In Spring Boot/Micrometer, use allowlisted low-cardinality keys such as module, event type, operation, and outcome. Do not put PII into low-cardinality or high-cardinality observation values. High-cardinality values only go to traces under Observation's default behavior, yet the trace backend still requires its own policy. MeterFilter and High Cardinality Tags Detector are additional defense layers, not replacements for fixing instrumentation at the source.

With Spring Modulith, metrics by module/event type and listener outcome suffice to observe interactions between application modules. When investigating a specific transaction, use properly redacted and protected logs/traces. Test exposition, tag allowlists, and ingested data handling procedures to keep telemetry useful without turning it into a personal data store.

## References

- [Spring Boot — Observability: Low and High Cardinality KeyValues](https://docs.spring.io/spring-boot/reference/actuator/observability.html).
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html).
- [Micrometer — High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html).
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html).
- [Prometheus — Instrumentation: Do not overuse labels](https://prometheus.io/docs/practices/instrumentation/).
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/).
- [OpenTelemetry — How to write semantic conventions: PII attributes](https://opentelemetry.io/docs/specs/semconv/how-to-write-conventions/).
- [OWASP — Logging Cheat Sheet: Data to exclude and protection](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).
