# Do not put secrets into tags or spans

## 1. Why are secrets in telemetry a risk?

In the **Security** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, we learn how to protect sensitive data when Spring Boot and Spring Modulith generate metrics, traces, and logs. Observability helps operations teams understand which modules a request passes through, where processing time is spent, and which dependency raises errors. However, every tag or span attribute sent to a telemetry backend also becomes a copy of data inside a storage and search system.

If an access token, password, API key, session cookie, or connection string appears in a tag/span, that data can be:
- Sent over OTLP to the OpenTelemetry Collector.
- Stored in Tempo, Jaeger, or another tracing backend.
- Copied into logs, dashboards, alerts, archives, and backups.
- Exposed to people who have permission to read traces but no permission to access the business system.
- Retained longer than the lifecycle of the original secret.

Therefore, **never put secrets into metric tags, span attributes, baggage, MDC, or log messages**. The safest approach is not to collect sensitive values in the first place. Filtering at the Collector is only an additional defense layer when instrumentation or another application accidentally emits that data.

In a Spring Modulith application, architectural attributes such as module identifier, module name, and invocation type are usually sufficient to locate a module. There is no need to attach tokens, request bodies, or authentication details to a module span to investigate a call.

### Learning objectives

1. Identify secrets and sensitive data that can appear in telemetry.
2. Understand the difference between low-cardinality and high-cardinality tags.
3. Design module spans containing only necessary metadata.
4. Control custom Observations, baggage, MDC, and log correlation.
5. Use ObservationConvention/ObservationFilter within the proper scope.
6. Delete or transform sensitive attributes at the OpenTelemetry Collector.
7. Protect Actuator endpoints and telemetry backends.
8. Write tests to detect secrets leaked into metrics, traces, and logs.

## 2. Data that must not be put into tags or spans

A secret is data that can be used to authenticate, authorize, decrypt, or access resources. Some data is not a secret in the cryptographic sense but is still sensitive because it can identify individuals, reveal transactions, or enable behavioral correlation.

| Data category | Examples | Handling in telemetry |
| --- | --- | --- |
| Passwords and login credentials | Password, passphrase, recovery code | Do not collect |
| Tokens and credentials | Bearer token, refresh token, API key, OAuth client secret | Do not collect; redact headers before logging/tracing |
| Sessions | Cookie, session ID, CSRF token | Do not record raw values; if correlation is needed, use a dedicated approved correlation ID |
| Cryptographic keys | Private key, signing key, encryption key | Do not collect |
| Infrastructure connections | JDBC URL containing credentials, database connection string, broker credentials | Do not collect; record only dependency name or status |
| Payment data | PAN, CVV, bank account, payment authorization secret | Do not collect |
| Personal data | Email, phone number, address, government identifier | Avoid collecting; use only approved aggregated or categorical data |
| Business payloads | Request/response body, order details, customer profile | Do not record full payloads; select minimal metadata |
| Sensitive error details | SQL containing user data, exception message containing URL/credentials | Standardize messages and strip sensitive values |

For example, the following headers must not be recorded in spans, logs, or baggage:

```http
Authorization: Bearer eyJhbGciOi...secret...
Cookie: SESSION=9f8a...private...
X-Api-Key: live-secret-value
```

If authentication errors must be investigated, record the result such as `authentication.result=failed`, credential type such as `authentication.method=oauth2`, or a standardized client name. Do not record the token or header contents.

## 3. Paths by which secrets can enter telemetry

Secrets do not only appear when a developer explicitly adds a tag. They can be collected indirectly from HTTP instrumentation, exceptions, logs, baggage, or custom observations.

```mermaid
flowchart TD
    A["HTTP request / business data"] --> B["Spring Boot instrumentation"]
    A --> C["Application log / MDC"]
    A --> D["Custom Observation / span"]
    A --> E["Baggage / propagation headers"]
    B --> F["Micrometer Observation"]
    D --> F
    E --> G["Downstream services"]
    F --> H["OTel exporter / Collector"]
    C --> I["Log pipeline"]
    H --> J["Trace backend"]
    I --> K["Log backend"]
    G --> H
```

Points to control:

- **HTTP instrumentation:** do not enable capturing all request headers, query parameters, or bodies without a clear need.
- **Custom spans:** do not pass raw request objects, entities, or exceptions into span attributes.
- **Exceptions:** exception messages and stack traces can contain SQL, URLs, payloads, or credentials.
- **Baggage:** baggage values can be sent via HTTP headers to downstream services.
- **MDC:** correlation fields put into MDC can automatically appear in log patterns.
- **Collector:** data reaching the Collector can still be exported if not filtered.
- **Dashboards and alerts:** sensitive values can be copied into annotations, labels, or notifications.

Do not assume an instrumentation library always strips all sensitive data. Inspect the actual data exported from the application and the attributes the library collects.

## 4. Low-cardinality does not mean safe

Micrometer classifies key-values into two groups:

| Type | Where exported | Examples |
| --- | --- | --- |
| Low cardinality | Metrics and traces | `module.identifier=payment`, `outcome=success`, `region=ap-southeast-1` |
| High cardinality | Traces | `module.method=authorize`, a request identifier, or values with many possible variants |

Low-cardinality values are used as metric tags and can also appear in traces. High-cardinality values are not used as meter tags to avoid creating too many time series, yet they can still be stored in traces.

This leads to two rules:

1. Never put secrets into low-cardinality tags because they can appear in both metrics and traces.
2. Never put secrets into high-cardinality tags on the grounds that they do not go into metrics. The trace backend still stores and allows searching those values.

For example, `payment.provider=acme` can be valid low-cardinality metadata. `authorization=Bearer ...` is a secret and invalid in both groups.

### 4.1. Cardinality is a separate concern from data classification

A low-cardinality value can still be sensitive. For instance, a tenant code with only a few values may not significantly increase time series counts yet still disclose enterprise customer identities. Conversely, a module method with many values is high-cardinality but usually not a secret.

Evaluate each attribute with two separate questions:
- Does the value have a finite set? This decides metric/trace placement.
- Is the value sensitive, secret, or personally identifiable? This decides whether it may be collected at all.

If the second answer is yes, exclude that data from telemetry regardless of its cardinality category.

## 5. Which module metadata should be exported?

Spring Modulith enriches module entry spans so operators understand which application module a call enters. Commonly useful architectural attributes include:

| Attribute | Purpose | Assessment |
| --- | --- | --- |
| `module.identifier` | Technical identifier of the module | Keep |
| `module.name` | Display name of the module | Keep if it contains no dynamic data |
| `module.invocation-type` | Distinguish bean and event listener invocations | Keep |
| `module.method` | Entry method invoked | Use in traces; avoid as a metric label if high-cardinality |

Safe span example:

```text
module.identifier = payment
module.name = Payment
module.invocation-type = bean
module.method = authorize
payment.provider = acme
payment.outcome = success
```

This example describes module structure and technical outcome at a general level. It does not need tokens, account numbers, or payment payloads.

Do not add attributes such as:
- `payment.authorization-token`
- `customer.email`
- `order.payment-card-number`
- `database.password`
- `request.body`
- `http.request.header.authorization`

If a specific transaction must be traced back, use the trace ID issued by the tracing system and an approved internal correlation ID system. Do not use a secret as a correlation identifier.

## 6. Creating custom Observations with safe data

When creating custom business observations, add only values classified as safe. Use enums or states with finite value sets for low-cardinality tags.

Example:

```java
package com.acme.shop.payment;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.stereotype.Component;

@Component
public class PaymentObservation {

    private final ObservationRegistry observationRegistry;

    public PaymentObservation(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public void authorize(Runnable operation) {
        Observation.createNotStarted(
                "payment.authorize",
                observationRegistry)
            .lowCardinalityKeyValue("module.identifier", "payment")
            .lowCardinalityKeyValue("payment.provider", "acme")
            .lowCardinalityKeyValue("payment.outcome", "attempt")
            .observe(operation);
    }
}
```

The observation call only contains the module, standardized provider, and general status. Business processing still receives credentials via a separate security mechanism; credentials are not passed into the tag builder.

### 6.1. Anti-pattern: attaching tokens or request bodies to spans

```java
// Do not do this.
Observation.createNotStarted("payment.authorize", observationRegistry)
    .highCardinalityKeyValue("authorization", bearerToken)
    .highCardinalityKeyValue("request.body", requestBody)
    .observe(() -> paymentGateway.authorize(request));
```

Even when using high-cardinality keys, tokens and payloads can still be exported to the trace backend. Do not rely on the fact that the backend does not display them in metrics.

### 6.2. Avoid logging raw exceptions when they may contain secrets

Do not use exception messages from HTTP clients, JDBC drivers, or SDKs as metric tags or span attributes. Some exceptions contain full URLs, queries, headers, or response data.

Instead of storing the full message, you can record:
- A standardized error type name, e.g. `PaymentGatewayTimeout`.
- The failing dependency, e.g. `payment-gateway`.
- The outcome, e.g. `timeout`, `rejected`, or `unavailable`.
- An internal error code containing no user data.

If stack traces are needed for debugging, control storage location, access permissions, and redaction policies. Do not copy raw stack traces into custom attributes or public logs.
## 7. Baggage and context propagation

Baggage is metadata propagated alongside trace context between services. It is useful for sharing certain information across a request, but it also creates a propagation path for sensitive data.

In Spring Boot, baggage can be:
- Propagated over the network via `management.tracing.baggage.remote-fields`.
- Placed into MDC for logging via `management.tracing.baggage.correlation.fields`.
- Added as span tags via `management.tracing.baggage.tag-fields`.

If a field is configured in all three places, its value can appear in HTTP headers, logs, and traces. Therefore, allow only fields whose values are classified as safe.

Example configuration propagating only a standardized tenant classification:

```yaml
management:
  tracing:
    baggage:
      remote-fields:
        - tenant-tier
      correlation:
        fields:
          - tenant-tier
      tag-fields:
        - tenant-tier
```

`tenant-tier` in the example should only take finite values such as `standard` or `premium`. Do not use real tenant IDs, emails, user IDs, session tokens, or API keys as baggage.

### 7.1. Why should credentials not be passed through baggage?

Baggage can be added to request headers sent to downstream services. If a credential is put into baggage, it spreads to other services and may be logged by proxies, gateways, or tracing instrumentation.

Credentials must travel via dedicated authentication mechanisms with limited scope and lifetime. Trace context should only carry correlation data and safe classifications.

### 7.2. Do not put sensitive baggage into MDC

MDC is commonly used in log patterns to automatically attach correlation metadata to every log line. If correlation fields contain an email or session identifier, that data can appear in every log line within the current scope.

Check:
- The list of remote fields.
- The list of correlation fields.
- The list of tag fields.
- Headers that services send downstream.
- Log patterns and exported MDC keys.

## 8. Protecting logs and MDC

Logs are part of observability. A safe trace can still leak secrets if the application logs entire requests or exceptions.

Do not log:
- `Authorization`, `Cookie`, `Set-Cookie`, `X-Api-Key` headers.
- Request/response bodies containing passwords, payment data, or personal information.
- Database URLs or connection strings containing credentials.
- Raw session IDs, reset tokens, OTPs, or refresh tokens.
- Entire business objects via `toString()` if they contain sensitive data.

Prefer logging curated metadata:

```text
timestamp=2026-11-27T10:15:22.184+07:00
service=shop-application
module=payment
operation=authorize
provider=acme
result=timeout
error.type=PaymentGatewayTimeout
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
span_id=00f067aa0ba902b7
```

Trace ID and span ID link logs with traces. They do not replace credentials and do not need to contain user-identifying information.

### 8.1. Redact before logging

If headers must be recorded for diagnostics, select only an allowlist of non-sensitive headers. For example, you can record method, route template, response status, and content type. Do not log the raw headers map.

If logging a masked value, ensure it does not expose a reusable portion such as a token prefix, session cookie prefix, or key prefix. Usually, omitting the credential value entirely is the safer choice.

### 8.2. Exceptions and stack traces

An exception may contain:
- A URL with embedded username/password.
- An SQL query containing user data.
- A response body from a provider.
- Headers or payloads sent to an external service.
- Internal connection details.

Standardize exception messages at the application boundary and avoid copying raw messages into custom span attributes. If full stack traces are logged, treat the log backend as potentially containing sensitive data and apply the same access and retention policies as the trace backend.

## 9. Using ObservationConvention and ObservationFilter

`ObservationConvention` determines the observation name and the key-values added to the context. This is a good place to define an allowlist of operationally useful attributes:
- Module identifier.
- Invocation type.
- Standardized dependency name.
- Operation name.
- Technical outcome with a finite set of values.

Do not take all request parameters, headers, or domain objects directly and turn them into tags.

`ObservationFilter` can modify `Observation.Context` before handlers process the end state of an observation. With application-owned custom contexts, a filter can remove disallowed key-values. Illustrative example:

```java
@Bean
ObservationFilter paymentObservationFilter() {
    return context -> {
        if (context instanceof PaymentObservationContext paymentContext) {
            // This method is defined by the application on the custom context.
            paymentContext.removeSensitiveValues();
        }
        return context;
    };
}
```

`PaymentObservationContext` and `removeSensitiveValues()` are illustrative application-defined abstractions, not built-in Micrometer APIs.

This filter only handles the context it sees. It does not automatically scrub:
- Log messages already written earlier.
- Baggage already propagated to another service.
- HTTP headers logged directly by a client.
- Span attributes created by independent instrumentation outside the observation context.
- Data already exported or stored in the backend.

Therefore, remove secrets at the source before creating observations. Use filters as defense-in-depth and inspect raw telemetry after export.

## 10. Redaction at the OpenTelemetry Collector

When an application exports OTLP to the OpenTelemetry Collector, the Collector can delete or transform certain span attributes before forwarding them to the backend. This serves as an extra defense layer in case instrumentation accidentally captures data.

Example using the `attributes` processor to delete known sensitive keys:

```yaml
processors:
  attributes/scrub:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: db.connection_string
        action: delete
      - key: user.email
        action: delete
      - key: session.id
        action: delete

service:
  pipelines:
    traces:
      processors: [memory_limiter, attributes/scrub, batch]
    logs:
      processors: [memory_limiter, attributes/scrub, batch]
```

This snippet illustrates the processor and pipeline configuration. Integrate it into your actual Collector configuration, ensuring your distribution includes the corresponding processor and other required processors remain intact.

Attribute names depend on instrumentation and semantic conventions. For example, `http.request.header.authorization` only has effect if that exact attribute exists in the received data. Inspect raw spans/logs in a test environment to verify exact keys.

### 10.1. Delete, transform, or allowlist?

| Approach | When appropriate | Notes |
| --- | --- | --- |
| Delete attribute | Value is not needed for investigation | Preferred choice for secrets |
| Mask/redact | Only need to know the field existed | Do not retain prefix/suffix that could help recover the secret |
| Transform | Need to reduce data granularity | Must verify output and reversibility risk |
| Allowlist | Want to permit only a known set of attributes | Must update when instrumentation adds new fields |

OpenTelemetry Collector provides attribute, filter, redaction, and transform processors. For sensitive data, an allowlist can be safer than a denylist if the organization can govern the permitted field list. Verify that the chosen processor supports the target signals and deployed Collector version.

### 10.2. Do not treat hashing as anonymization by default

Hashing an email, phone number, or ID does not automatically make data anonymous. If the value space is small or predictable, attackers can hash candidate values to match them. For authentication secrets, do not hash and keep them in spans; delete them completely.

If user-group analysis is needed, use approved categories or aggregations instead of raw identifiers.
## 11. Protecting Actuator and observability endpoints

Actuator endpoints can expose configuration, packages, beans, dependencies, and runtime operational state. Do not expose every endpoint simply for debugging convenience.

Example allowlist of required endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus,modulith"
  endpoint:
    health:
      show-details: when-authorized
      roles: OPS
```

Select the endpoint list based on actual needs. Do not add `env`, `configprops`, `beans`, `heapdump`, or `threaddump` to the public surface without clearly evaluating what information they can disclose.

Distinguish two things:
- **Exposure:** whether the endpoint is mapped over HTTP/JMX.
- **Authorization:** who is allowed to call the exposed endpoint.

An exposure allowlist does not replace authentication or network policies. You should:
- Place the management interface in an administrative or private network.
- Use Spring Security to restrict permissions by role.
- Use TLS; if telemetry/management traffic crosses network trust boundaries, consider mTLS.
- Restrict permission to view health details and module structure.
- Do not put credentials in query strings or URLs of management endpoints.
- Check custom `SecurityFilterChain` beans because declaring a custom filter chain may cause default Actuator protection rules to no longer apply as expected.

## 12. Protecting export paths and telemetry backends

Trace backends and log backends are operational data stores that can contain sensitive information. Apply the following controls:

| Layer | Controls |
| --- | --- |
| Application | Create only safe attributes; do not log sensitive headers/bodies |
| Exporter | Use trusted endpoints, TLS, and credentials managed via secret stores |
| Collector | Redact/delete sensitive attributes before exporting |
| Backend | RBAC, SSO, access auditing, tenant isolation |
| Dashboard | Restrict permissions by service, environment, and on-call group |
| Storage | Encryption at rest, retention, and backup policies |
| Operations | Audit access, rotate credentials, and inspect configuration periodically |

Do not embed OTLP tokens, backend passwords, or API keys in source code, span attributes, command lines that may appear in process listings, or startup logs. Use a secret manager, workload identity, or platform-supported credential injection mechanism.

Sampling is not a secret-protection measure. Sampled traces can still contain all recorded sensitive attributes. Short retention also does not make collecting secrets safe.

## 13. Testing to detect leaked secrets

Code review alone is insufficient. An instrumentation library can add attributes not directly declared by application code. Test the actual exported data.

### 13.1. Use sentinel values in test environments

Create an easily searchable fake string, for example:

```text
TEST_SECRET_DO_NOT_EXPORT_7F3A
```

Do not use real production secrets in tests. Inject the sentinel into places commonly captured:
- Authorization header of test requests.
- Fake cookie/session fields.
- Fake connection strings.
- Exception messages thrown by mock dependencies.
- Request bodies containing simulated sensitive fields.

Invoke endpoints or operations that generate traces, logs, and metrics. Then inspect:
1. Raw span attributes before sending.
2. OTLP payloads or Collector debug output in the test environment.
3. Trace backend after Collector processing.
4. Log output and MDC.
5. Metrics exposition and label values.
6. Outbound headers if baggage is enabled.

The main assertion is that the sentinel does not appear in any signal or export destination. If tests use a collector, verify data both before and after processors to prove redaction works as intended.

### 13.2. Test the allowlist

In addition to confirming secrets are absent, confirm useful metadata remains:

| Data | Expectation |
| --- | --- |
| `module.identifier=payment` | Still present |
| `module.invocation-type=bean` | Still present |
| `payment.outcome=timeout` | Still present |
| `Authorization header` | Absent |
| `session.id` | Absent |
| `db.connection_string` | Absent |
| `customer.email` | Absent unless explicitly approved |

An overly broad filter can strip trace context or needed diagnostic metadata. Verify both that **secrets are removed** and **essential operational metadata is preserved**.

### 13.3. Test instrumentation changes

When upgrading Spring Boot, Spring Modulith, Micrometer, OpenTelemetry agents, or HTTP clients, re-verify the telemetry schema. Newer versions may add attributes or change key names. Maintain a list of permitted attributes and compare output in CI.

## 14. What to do if secrets have already been exported?

If real credentials are found in traces, metrics, logs, or baggage:

1. **Handle the credential first:** revoke or rotate the exposed secret per system procedure. Do not merely delete the span and keep using the old credential.
2. **Contain the scope:** identify services, timeframe, trace IDs, log streams, Collectors, and backends that received the data.
3. **Restrict access:** temporarily tighten dashboard/backend permissions and inspect audit logs.
4. **Prevent recurrence:** fix instrumentation, log redaction, baggage configuration, or Collector processors at the source.
5. **Handle stored copies:** per backend capabilities, purge/delete according to policy, including archives and backups; do not assume deleting in one UI deletes every copy.
6. **Re-test:** use fake sentinels to prove the secret no longer appears in signals.
7. **Record the incident:** document data type, impact scope, and remediation actions, without copying the secret itself into tickets or reports.

If data was sent to multiple backends, evaluate each copy separately. Collector redaction only affects data flowing through the pipeline after the configuration takes effect; it does not retroactively fix previously stored data.
## 15. Troubleshooting

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Token appears in trace | HTTP instrumentation or custom observation captured the header | Check raw span attributes and instrumentation config |
| Token absent in span but present in log | Request logging or exception message contains the header | Check log patterns, request logger, and MDC |
| Baggage appears in outbound requests | Field is in `remote-fields` | Check `management.tracing.baggage.remote-fields` and outbound headers |
| Baggage appears in spans | Field is in `tag-fields` | Check `management.tracing.baggage.tag-fields` |
| Baggage appears in logs | Field is in `correlation.fields` | Check MDC and log encoder |
| Collector configured delete but attribute remains | Wrong key, wrong signal, or processor not attached to pipeline | Check raw input, pipeline processors, and Collector distribution |
| Attribute deleted but still visible in backend | Backend holds older data or another export path is unfiltered | Check timestamps, exporters, and backups |
| Metrics contain secret as a label | Secret added as a low-cardinality key or custom meter tag | Check MeterRegistry output and ObservationConvention |
| Trace still has secret despite high-cardinality key | High-cardinality only omits from metrics, still stored in trace | Remove key at the source and verify span export |
| Actuator endpoint reachable from the Internet | Overly broad exposure or missing security/network policy | Check exposure include/exclude, SecurityFilterChain, and ingress |
| Health details disclose internal information | `show-details` configured too broadly | Switch to `when-authorized`, configure roles, and verify response |

### Recommended debugging order

1. Find the first source generating the sensitive value: request, exception, custom Observation, baggage, or logger.
2. Inspect raw observations/spans before the Collector.
3. Verify the Collector receives the expected key and runs the right pipeline.
4. Check whether the backend still receives new data after redaction was configured.
5. Check logs, metrics, baggage, and outbound requests separately.
6. Rotate credentials if real values were exported.

## 16. Practice exercise

A Spring Modulith application has `order` and `payment` modules. Payment requests pass through an HTTP controller, call the payment module, and then send a request to a payment gateway. A developer added the Authorization header to a custom span for debugging convenience. The application also configured `tenant-id` baggage to propagate downstream and added baggage to MDC.

**Requirements**

1. Explain why the Authorization header must not be placed in a high-cardinality tag.
2. Select safe module attributes to retain in the payment span.
3. Propose an alternative to recording the raw Authorization header when investigating authentication failures.
4. State the risks when `tenant-id` is propagated via `remote-fields`, `correlation.fields`, and `tag-fields`.
5. Design a safe low-cardinality baggage value.
6. Write a Collector attributes processor to delete authorization, cookie, and connection string.
7. Explain how to test with sentinel values to confirm secrets do not appear in traces, metrics, and logs.
8. Propose response steps if a real token was already stored in Tempo and Loki.

**Answer hints**

- High-cardinality keys are still stored in traces; they are simply excluded from metric tags.
- Keep `module.identifier`, `module.name`, `module.invocation-type`, `module.method`, standardized dependency name, and outcome.
- Record authentication result, credential type, or standardized error category; do not record the token.
- `tenant-id` may be sent in HTTP headers, added to MDC, and exported as a span tag; evaluate whether it identifies tenants or reveals customer relationships.
- Use a classification such as `tenant-tier=standard` or `tenant-tier=premium` if appropriate for purpose and data policy.
- Delete sensitive attributes at the Collector and verify exact keys per instrumentation.
- Send test requests with fake sentinels; inspect raw spans, Collector output, backends, logs, metrics, and outbound headers.
- Rotate/revoke the token, contain backends/copies, restrict permissions, purge per capability, fix the source, and re-test.

## 17. Key takeaways

**Secrets must never appear in metric tags, span attributes, baggage, MDC, or logs.** Low-cardinality values go into metrics and traces; high-cardinality values can still be stored in traces. Therefore, cardinality is not a criterion for deciding whether data is safe.

With Spring Modulith, prioritize architectural metadata such as module identifier, module name, and invocation type. For custom Observations, add only allowlisted values. Control baggage because it can travel across HTTP headers, MDC, and span tags. Use Collector redaction as an additional defense layer, and protect Actuator and telemetry backends with proper authentication, authorization, TLS, and retention.

Finally, test telemetry using fake sentinels and confirm sensitive data is absent across all signals. If a real secret was exported, rotate credentials and handle every copy according to your organization's incident procedure.

## References

1. [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation, low/high cardinality, ObservationFilter, and context propagation.
2. [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): baggage remote fields, correlation fields, and tag fields.
3. [Spring Boot – Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint exposure, access control, and securing Actuator.
4. [Micrometer – Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): ObservationConvention, ObservationFilter, and how low/high cardinality values are handled.
5. [OpenTelemetry – Handling Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/): data minimization, attribute/filter/redaction/transform processors, and limitations of hashing.
6. [OpenTelemetry – Transforming Telemetry](https://opentelemetry.io/docs/collector/transforming-telemetry/): adding, deleting, and transforming telemetry attributes at the Collector.
7. [OWASP – Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data to avoid logging directly, confidentiality, and log access control.
8. [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module observability, module entry spans, and recorded module attributes.
