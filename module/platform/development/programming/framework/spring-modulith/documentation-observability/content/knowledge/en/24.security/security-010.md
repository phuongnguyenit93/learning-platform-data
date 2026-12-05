# Reviewing telemetry before public exposure

## 1. Why must telemetry be reviewed before export?

A Spring Boot application using **Spring Modulith** can emit many observability signals: module entry observations, event metrics, distributed traces, structured logs, and Actuator data. These signals help operations teams locate slow modules, track events, and understand processing flows across module boundaries.

However, telemetry can also contain internal information or sensitive data. A log line might accidentally record a customer email; a span attribute might contain an order ID; baggage might carry a tenant ID across multiple services; a metric label might create millions of time series; a Prometheus endpoint might reveal module names, instances, and runtime configuration.

Before sending telemetry to observability SaaS, partners, shared dashboards, or external systems, you must clearly define what data is collected, who can read it, where it is stored, and for how long.

For example, the `shop-service` application has `order`, `payment`, and `inventory` modules. Traces show order calling payment and inventory; logs help investigate errors; metrics measure module entry p95 latency. If these signals contain customer email, authorization tokens, payment references, or event payloads, exporting them to an external backend can expose data beyond the observability goal.

The lesson **"Reviewing telemetry before public exposure"** belongs to the **Security** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. This module guides you in using Spring Modulith to generate application module boundary documentation and observe interactions between parts of a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation.

After this lesson, you will be able to:

1. Inventory telemetry sources and their destinations.
2. Classify sensitive data in metric labels, span attributes, baggage, and logs.
3. Apply data minimization, allowlisting, and redaction before export.
4. Control Actuator endpoints, Prometheus scraping, and OTLP ingestion.
5. Limit cardinality and avoid putting personal identifiers into metric labels.
6. Set sampling, retention, and access permissions according to purpose.
7. Test telemetry to detect leaked tokens, PII, or payloads.
8. Create an approval checklist before exposing dashboards or external observability connections.

## 2. Telemetry is a data flow that must be governed

Telemetry is not just a chart. It is data generated inside the application, processed by SDKs/agents, transmitted over networks, stored in backends, and displayed to a user group.

```mermaid
flowchart LR
    A["Spring Boot + Spring Modulith"] --> B["Instrumentation"]
    B --> C["Micrometer / OpenTelemetry SDK"]
    C --> D["Collector / Agent"]
    D --> E["Observability backend"]
    E --> F["Dashboard / Alert / Export"]
    F --> G["Internal or external users"]
    C -. "Logs / metrics / traces" .-> D
```

At each hop, data can be:

- Enriched with attributes from requests, events, or security context.
- Tagged with service name, module identifier, instance, and environment.
- Reformatted or have keys normalized.
- Aggregated, sampled, filtered, or enriched by the collector.
- Retained longer than the lifetime of the originating request.
- Shared via dashboards, alerts, APIs, or partner accounts.

Reviewing only logger code is not enough. You must also inspect collector processors, exporter configuration, backend access control, and dashboard sharing.

### 2.1. Telemetry types in Spring Modulith

| Type | Example | Security question |
| --- | --- | --- |
| Module entry observation | `module.invocations` Timer | Which tags are emitted into metrics? |
| Event metrics | `module.events.published` | Does it expose event types or business data in labels? |
| Trace span | `MODULE_ENTRY` span | Do attributes contain IDs, payloads, or personal data? |
| Trace baggage | Tenant/correlation context | Which values propagate across service boundaries? |
| Application logs | Structured logs, MDC | Are tokens, request bodies, or sensitive exception messages logged? |
| Actuator | `/actuator/metrics`, `/actuator/prometheus`, `/actuator/modulith` | Who can scrape or read metadata? |
| Dashboards/alerts | Grafana panels, notifications | Who can view them and do URLs leak filters/metadata? |

Spring Modulith provides module-level context for observability. It does not automatically guarantee that every custom metric, log, or span attribute in the application is sanitized. Telemetry added by the application, libraries, and collectors still requires review.

## 3. Build an inventory before reviewing

Before changing configuration, build a data flow table:

| Source | Data | Destination | Owner | Readers |
| --- | --- | --- | --- | --- |
| Module entry observations | Duration, module identifier, invocation type | Prometheus/metrics backend | Platform team | SRE, developer |
| Distributed traces | Spans, parent relations, attributes | OTLP collector, trace backend | Platform team | On-call, service owner |
| Application logs | Message, level, MDC, exceptions | Log collector/backend | Service owner | On-call, security |
| Event metrics | Publication count/status if present | Metrics backend | Event platform owner | Developer, SRE |
| Actuator endpoints | Health, metrics, module graph | Management network | Service owner | Monitoring/operations |
| Dashboards | Aggregated metrics and trace links | Grafana or portal | Dashboard owner | Internal team/partner |

For each flow, document:

1. Data source and which instrumentation attaches attributes.
2. Which processors can enrich, filter, transform, or redact.
3. Protocols and receiving endpoints.
4. Network zones and identities used for authentication.
5. Which country/region the backend stores data in per organizational policy.
6. Retention, backup, and deletion policies.
7. User groups, export/download permissions, and sharing capabilities.
8. Owner responsible when data leaks or configuration changes.

Do not overlook third-party library telemetry. HTTP clients, database instrumentation, messaging instrumentation, and frameworks can add URLs, database names, exceptions, or headers to spans/logs.

## 4. Classify data before permitting export

A practical approach is classifying by sensitivity level:

| Category | Examples | Default handling |
| --- | --- | --- |
| Public | Service display name approved for publication | Can be shared per policy |
| Internal | Module identifier, environment, dependency name | Share only with authorized internal teams |
| Confidential | Customer ID, order ID, tenant ID, payment reference | Remove, tokenize, or strictly restrict by purpose |
| Secret | Password, API key, access token, session cookie, private key | Never log or export; if leaked, treat as a credential incident |
| Regulated/personal data | Email, phone, address, payment details, or other personal data | Do not put in default telemetry; handle per applicable data and legal policy |

A module name like `payment` is not necessarily a secret, yet it can be internal metadata. Sharing decisions must be based on audience and threat model, not solely on whether the data is PII.

### 4.1. Data minimization principle

Collect only the data needed to answer operational questions:

- Measure duration using timing metrics without recording request bodies.
- Group metrics by module identifier without needing customer IDs.
- Investigate a trace using the tracing system's trace ID without putting authentication tokens into baggage.
- Record standardized error types and error codes rather than full exception messages if messages may contain sensitive input.
- Record route templates such as `/orders/{id}` rather than real URLs containing order IDs.

If an attribute lacks a clear use case, do not add it to telemetry. Reducing data right where it is generated is usually safer and easier to control than trying to strip it after it reaches the backend.

## 5. Reviewing metric labels and cardinality

Metric labels are stored alongside time series and are typically queryable by anyone with permission to read metrics. Therefore, labels are not the place to put per-request or per-user identifiers.

For the module entry Timer, common low-cardinality keys include:

| Key | Sample value | Assessment |
| --- | --- | --- |
| `module.identifier` | `inventory` | Suitable for grouping by module |
| `module.name` | `Inventory Management` | Suitable if the name contains no sensitive details |
| `module.invocation-type` | `bean`, `event listener` | Bounded set of values |
| `error` | `none`, exception type | Check actual number of exception types |

`module.method` is a high-cardinality key. It is useful in traces to identify a specific method, but should not be promoted to a Prometheus label by default.

### 5.1. Do not put personal data into labels

Avoid labels such as:

```text
customer_id="customer-984132"
order_id="order-2026-0000123"
email="user@example.com"
tenant_id="tenant-83"
trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
```

These values create high cardinality, inflate storage costs, and can expose data. If a specific transaction must be located, use tightly access-controlled traces/logs and appropriate ID lookup mechanisms; do not turn IDs into default metric dimensions.

### 5.2. Metric labels should use allowlisted values

If adding business labels, use a reviewed finite value set:

```java
enum PaymentOutcome {
    APPROVED,
    DECLINED,
    TIMEOUT,
    ERROR
}
```

Never use exception messages or client-supplied data directly as tags. Normalize errors to a stable code set, cap the number of values, and avoid embedding input data into tag names.

### 5.3. Review meter filters and common tags

Verify:

- Whether `MeterFilter` drops meters/tags outside the allowlist.
- Whether common tags contain sensitive hostnames, instance IDs, or environments.
- Whether custom observation conventions add business IDs to low-cardinality keys.
- Whether histograms are enabled unnecessarily on all meters, inflating series counts.
- Whether dashboards allow querying labels holding sensitive data.

Do not rely on `MeterFilter` as the sole layer protecting PII. It is best not to create sensitive labels in the first place; filters are an extra defense layer.

## 6. Reviewing span attributes and trace baggage

Traces help follow a request across multiple modules/services. That very linking capability means an attribute added at the start of a request can ride along the trace through many components to a centralized backend.

### 6.1. Span attributes should have a clear purpose

Commonly useful attributes:

- `service.name`, `deployment.environment.name`, or equivalent resource attributes.
- Module identifier and invocation type.
- HTTP method, route template, status code.
- Database system/operation at the necessary level.
- Standardized error type.

Review before export:

| Attribute | Risk | Remediation |
| --- | --- | --- |
| `module.identifier` | Discloses internal metadata | Export only to approved audiences |
| `module.method` | Exposes internal method names, high cardinality | Keep in controlled traces; do not convert into metric labels |
| `http.url` | May contain query strings or IDs in paths | Use route templates; strip sensitive query parameters |
| `http.request.header.*` | May contain Authorization, Cookie, session | Do not capture all headers; allowlist safe headers |
| `db.statement` | May contain literals or business data | Disable or sanitize statements; prefer operation names |
| `exception.message` | May contain input or secrets | Use exception type/code; sanitize messages |
| `enduser.id` | Personal identifier | Remove or tokenize if an approved use case exists |

Do not enable capturing full request/response bodies or all HTTP headers just to debug errors. Those payloads can contain authentication credentials, personal data, and business secrets.

### 6.2. Do not put secrets into baggage

W3C Baggage can propagate across multiple service boundaries. A baggage value added to a request can appear in downstream processes and be recorded into telemetry by instrumentation depending on configuration.

Do not put the following values into baggage:

- Authorization tokens, API keys, cookies, or session tokens.
- Emails, phone numbers, addresses, or customer names.
- Payment cards/references or order payloads.
- Personal identifying data unnecessary for routing/diagnostics.

Propagate only minimal context, such as a random correlation value designed for cross-service tracing. If an ID can be linked back to a person or transaction, it still must be classified and access-controlled.

### 6.3. Control context propagation

Context propagation preserves trace parent/child links across HTTP, messaging, or executors. That does not mean propagating every custom context key.

With Spring Boot/Micrometer Tracing:

- Keep a consistent propagation format, typically W3C Trace Context.
- Enable only baggage fields with an actual need.
- Configure remote fields explicitly if propagation across service boundaries is required.
- Avoid copying the entire MDC or security context into baggage.
- Verify HTTP client and messaging instrumentation inject/extract headers properly.
- Do not let external clients freely set custom baggage keys trusted by the backend as identity.

Example configuration declaring only an approved correlation field (exact property names may vary by Spring Boot line and tracing bridge; verify application properties for your exact version):

```yaml
management:
  tracing:
    baggage:
      remote-fields:
        - correlation-id
      correlation:
        fields:
          - correlation-id
```

This example illustrates restricting fields; use it only if the application truly needs a correlation ID across service boundaries. Never use it to pass access tokens, customer emails, or business data.

### 6.4. Trace sampling is not redaction

Sampling reduces the number of traces retained or exported. It does not sanitize the contents of selected traces. If 1% of traces are sampled and one sampled trace contains a token, that token is still exported.

Do not use sampling in place of:

- Removing sensitive attributes.
- Limiting header/payload capture.
- Redaction in instrumentation/collectors.
- Access control and retention.

## 7. Reviewing application logs, MDC, and exceptions

Logs typically contain more free-form content than metrics and traces. Structured logging improves queryability but does not make logs automatically safer.

### 7.1. Log fields to review

| Field | Risk example | Recommendation |
| --- | --- | --- |
| `message` | Request contents or event payloads | Write messages from templates; never concatenate raw input |
| `traceId`, `spanId` | Links to traces with different permission scopes | Keep when needed for correlation; control backend read access |
| `userId`, `customerEmail` | PII or identifiers | Do not log by default; use approved pseudonymous IDs if needed |
| `authorization`, `cookie` | Credentials | Never log |
| `exception.message` | SQL, URLs, tokens, or sensitive input | Standardize error codes/types; sanitize messages |
| `request.body`, `response.body` | Full payloads | Disabled by default; capture selectively only in controlled environments |
| `MDC` custom fields | Data copied across requests | Allowlist fields; review sources and lifecycle |

### 7.2. Structured logging does not replace data review

Safer log example:

```java
log.warn(
    "Payment authorization failed: outcome={}, errorCode={}, traceId={}",
    outcome,
    errorCode,
    traceId
);
```

Avoid:

```java
log.warn(
    "Payment failed for customer {} with request {}",
    customerEmail,
    requestBody
);
```

Do not use uncontrolled exception messages:

```java
catch (RuntimeException ex) {
    log.error("Payment failed: {}", ex.getMessage());
    throw ex;
}
```

Exception messages can contain SQL, URLs, headers, or input values. When stack traces are needed for investigation, enforce strict log access permissions and sanitize data at the source; never put credentials into exceptions.

### 7.3. MDC and context propagation

MDC can hold trace IDs, span IDs, and application-added fields. When using executors/reactive pipelines, context can be propagated to other threads. This aids correlation yet widens the reach of data flowing through the system.

Review:

- Which fields are placed into MDC?
- Are those fields created from trusted sources or external input?
- Do they contain PII/secrets?
- Are they cleared when the request finishes?
- Do async tasks receive only needed context, or copy unnecessary context as well?
- Does the log encoder automatically export the entire MDC map?

Do not place raw `SecurityContext`, JWT claims, or full request headers into MDC. Add only approved fields needed for operational queries.

## 8. Redaction at the source and at the collector

Prefer removing sensitive data right where telemetry is created. Collector processors are an extra defense layer, especially helpful when multiple services ship data into a shared pipeline.

### 8.1. Redact at the source

Examples:

- Do not create metric labels from emails or customer IDs.
- Do not add tokens to span attributes.
- Do not log request/response bodies by default.
- Do not propagate secrets via baggage.
- Use route templates instead of URLs containing real IDs.
- Standardize exceptions into error types/codes.

Source redaction keeps data from leaving the process, reducing the risk of appearing in queues, retry buffers, or collector logs.

### 8.2. Redact at the OpenTelemetry Collector

The Collector can use processors to delete or transform attributes before exporting. With OpenTelemetry Collector Contrib, processors such as `attributes`, `transform`, or `filter` can support different policies depending on version/distribution.

Illustrative processor configuration deleting several span attributes:

```yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: enduser.id
        action: delete

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/sanitize, batch]
      exporters: [otlp/secure-backend]
```

This is a structural example; verify the exact processor, semantic attribute names, and syntax for your running Collector version. Attributes generated by instrumentation may use different names; inspect actual payloads before writing rules.

For log bodies or nested attributes, choose a processor supporting the right structure and expressions. Do not assume deleting one attribute automatically deletes every copy of that value inside messages, exception stacks, or resource attributes.

### 8.3. Do not delete only keys with obvious names

Secrets can end up in various fields:

- `Authorization` header inside spans.
- Query strings inside `url.full`.
- Exception messages.
- Structured log messages.
- Serialized event payloads.
- Baggage or custom attributes.

A strong redaction policy combines:

1. Allowlisting attributes permitted for export.
2. Deleting known sensitive fields.
3. Transforming or masking data using clear rules.
4. Testing with fake data containing sensitive markers.
5. Inspecting output after the collector, not only input before the collector.

If the backend or collector persists raw payloads before processors run, inspect queues, disk buffers, and failure paths as well.

## 9. Reviewing dashboards, alerts, and shared documentation

Even when raw telemetry is protected, dashboards or alerts can create another leak path.

### 12.1. Internal dashboards

Before granting dashboard viewing permissions:

- Restrict datasource permissions by team/service.
- Verify variables do not allow arbitrary querying of sensitive labels.
- Hide raw trace/log panels from groups that do not need detailed investigation.
- Verify links from panels to traces/logs preserve backend access controls.
- Restrict downloads/exports if data may contain identifiers.
- Never set dashboard permissions broader than datasource permissions.
- Review annotations, dashboard descriptions, and query text to remove internal URLs or unnecessary deployment details.

### 12.2. Dashboards shared with partners or the public

Build separate dashboards containing only approved aggregates:

| May be suitable after review | Should not be public by default |
| --- | --- |
| Daily/weekly availability | Raw traces and span attributes |
| Aggregated latency percentiles | Request URLs with real IDs |
| Error rates by approved service | Exception messages/stack traces |
| Release status approved for sharing | Internal package/module dependencies |
| Aggregated SLO compliance | Customer/tenant/order identifiers |

If a partner needs information about a specific module, decide whether that module identifier may be shared. You can use logical labels instead of internal names if public documentation does not need to expose implementation structure.

### 12.3. Alert notifications are also an export

Email, chat, tickets, and webhooks can retain content longer than the trace backend. Review these fields:

- Summary and description.
- Labels rendered in templates.
- Runbook/dashboard URLs.
- Attached screenshots or query results.
- Resolved notifications and incident notes.

Do not put raw customer IDs, tokens, request bodies, or exception messages into alert annotations. If notifications are sent to external providers, apply the same data classification and retention review as telemetry backends.

## 10. Approval workflow before export

Apply a repeatable workflow whenever adding an exporter, changing collectors, opening dashboards, or updating instrumentation:

```mermaid
flowchart TD
    A["Define purpose and audience"] --> B["Build telemetry inventory"]
    B --> C["Classify attributes, labels, and log fields"]
    C --> D["Remove unneeded data at source"]
    D --> E["Configure collector redaction/allowlist"]
    E --> F["Configure endpoint security, sampling, and retention"]
    F --> G["Test synthetic markers post-export"]
    G --> H{"Any out-of-policy secrets/PII?"}
    H -- "Yes" --> D
    H -- "No" --> I["Review backend and dashboard permissions"]
    I --> J["Owner + Security approval"]
    J --> K["Export within approved scope"]
```

### 13.1. Contents of an approval record

Record:

| Field | Contents |
| --- | --- |
| Purpose | Operational questions the telemetry must answer |
| Data sources | Metrics, traces, logs, events, Actuator |
| Attributes | List of keys permitted for export |
| Exclusions | Secrets/PII/payloads excluded from export |
| Destination | Collector/backend/region |
| Audience | User groups, service accounts, and partners |
| Controls | TLS, authentication, RBAC, redaction, sampling |
| Retention | Retention duration, backups, deletion |
| Owner | Service owner and platform/security reviewers |
| Review date | Re-review date or upon major changes |

Do not treat enabling an exporter or adding an endpoint as a minor configuration tweak. It can change where data is processed, who can read it, and how long it persists.

### 13.2. Changes requiring re-review

Re-review when:

- Adding custom span attributes, metric tags, or MDC fields.
- Enabling capture of HTTP headers, request bodies, or SQL statements.
- Adding baggage fields or changing propagation formats.
- Changing sampling policies.
- Adding collector processors/exporters or backend vendors.
- Opening public dashboard links or adding partners.
- Changing retention, region, backups, or access roles.
- Upgrading Spring Boot, Micrometer, OpenTelemetry instrumentation, or Spring Modulith in ways that alter the telemetry schema.

## 11. Handling cases where telemetry has already been exposed

If secrets or sensitive data are detected in telemetry:

1. **Stop the source:** disable the offending field capture or exporter if safe to do so.
2. **Restrict access:** revoke public links, tighten backend permissions, and disable compromised tokens.
3. **Assess scope:** identify data types, timeframes, services, backends, collector queues, archives, and who accessed them.
4. **Handle credentials:** rotate/revoke tokens, API keys, passwords, or certificates at risk of exposure.
5. **Delete/limit copies:** follow deletion/retention workflows for backends, replicas, backups, and vendors.
6. **Notify proper channels:** coordinate with security, data owners, legal/privacy, and incident response per organizational policy.
7. **Fix root cause:** add marker tests, source-level guards, and collector policies.
8. **Verify remediation:** re-run export tests and confirm no forbidden data remains in the backend within verifiable scope.

Do not merely delete a panel or edit a dashboard. Data may still reside in raw indexes, trace archives, collector queues, export files, notifications, or backups.

## 12. Practical checklist

- [ ] Inventory telemetry sources, collectors, backends, dashboards, and audiences.
- [ ] Classify data as public, internal, confidential, secret, and personal/regulated.
- [ ] Collect only attributes necessary for operational goals.
- [ ] Never put tokens, cookies, passwords, or private keys into telemetry.
- [ ] Never use emails, customer IDs, order IDs, tenant IDs, or trace IDs as metric labels.
- [ ] Keep `module.method` in traces when needed; never make it a default metric label.
- [ ] Review span attributes, HTTP headers, URLs, database statements, and exceptions.
- [ ] Restrict baggage fields; never propagate security contexts or credentials.
- [ ] Allowlist MDC fields and ensure context is cleared per lifecycle.
- [ ] Redact at the source; use collector processors as an extra defense layer.
- [ ] Verify processors are actually wired into export pipelines.
- [ ] Protect Actuator, Prometheus scrape, and OTLP receivers with network boundaries, TLS, and authentication.
- [ ] Do not expose management ports or OTLP receivers publicly without approved need.
- [ ] Define sampling, retention, backups, deletion, and data regions.
- [ ] Enforce role-based permissions on backends, dashboards, raw trace/log searches, and downloads.
- [ ] Never use public dashboard links for internal raw telemetry.
- [ ] Test synthetic markers in logs, metrics, traces, collector output, and test backend indexes.
- [ ] Inspect child spans, exceptions, events, resource attributes, and baggage as well.
- [ ] Review alert notifications, runbook links, and webhooks as data export channels.
- [ ] Store approval records and re-review when instrumentation/exporters change.

### 8.4. Masking and hashing do not automatically anonymize data

For example, `sha256(customerId)` still yields a stable value capable of linking multiple activities of the same customer. Without a salt/key or if the ID space is small, hash values can be brute-forced. Pseudonymization reduces direct identification risk but does not necessarily remove data protection obligations.

Use tokenization/hashing only with a clear purpose, proper key management, and a review of data linkability.

## 13. Protecting Actuator, Prometheus, and OTLP endpoints

Telemetry can still leak even when logs/spans are sanitized if administrative endpoints or collector ingestion are open to untrusted networks.

### 9.1. Allowlist-based Actuator exposure

Expose only the endpoints needed for operations:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
```

If the architecture team needs the module graph, consider enabling `modulith` separately with corresponding authorization. Do not add `env`, `configprops`, `beans`, or `heapdump` to the allowlist just for debugging convenience.

When your Spring Boot version supports endpoint access properties, set default access to `none` and enable read-only access only for needed endpoints:

```yaml
management:
  endpoints:
    access:
      default: none
  endpoint:
    health:
      access: read-only
    metrics:
      access: read-only
    prometheus:
      access: read-only
```

Endpoint access and exposure are two separate layers. `read-only` access does not authenticate callers; Spring Security and network policies are still required. Verify your exact Spring Boot version because endpoint access properties do not exist in every older line.

### 9.2. Place the management server on a separate network

Example:

```yaml
server:
  port: 8080

management:
  server:
    port: 9091
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
```

Allow only Prometheus/monitoring workloads or operations networks to access port 9091. Do not publish the management port through a public ingress or user-facing load balancer.

If monitoring runs on another host/pod, do not bind loopback mechanically. Choose bind addresses and network policies matching your deployment topology.

### 9.3. Protect Prometheus scraping

A Prometheus scrape endpoint often exposes metrics from many subsystems. If internal details or unsuitable labels exist, anyone able to read the endpoint collects large amounts of data at once.

Controls:

- Scrape from permitted network segments/workload identities.
- Use TLS and appropriate authentication if the endpoint traverses untrusted networks.
- Issue dedicated scraper credentials with read-only permissions to exact required endpoints.
- Do not reuse operator or business API credentials.
- Restrict exposure of other endpoints on the same management server.
- Review metric labels before opening dashboards or query APIs to broader groups.

### 9.4. Protect OTLP receivers and exporters

OTLP receivers accept telemetry from applications/agents; exporters send telemetry to backends. Protect both directions:

| Component | Risk | Control |
| --- | --- | --- |
| OTLP receiver | Attackers inject fake data, cause DoS, or insert malicious data | Keep non-public; TLS, authentication, network policy, rate limits |
| Collector exporter | Telemetry sent to wrong endpoint or credentials leaked | TLS, secret management, egress allowlist, endpoint review |
| Collector queue/buffer | Sensitive data temporarily stored on disk | Filesystem permissions, encryption, retention, and cleanup |
| Collector debug/logging | Payloads may appear in debug logs | Do not enable verbose payload logging in production |
| Backend ingestion API | Tokens abused to send/read data | Dedicated credentials, minimal scope, rotation, and auditing |

Example OTLP receiver configuration that must not be opened on public interfaces:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
```

This snippet only illustrates listener ports. Binding `0.0.0.0` makes the receiver listen on all interfaces in the network namespace; it **does not enable authentication or TLS automatically**. Use it only when network boundaries block untrusted sources and matching transport security is configured. If public interfaces are unnecessary, bind to private interfaces or localhost per topology.

Never embed API keys directly into version-controlled config files. Use secret stores/secret files, restrict read permissions, and rotate credentials on owner changes or suspected exposure.

## 14. Sampling, retention, and backend access permissions

### 10.1. Purpose-driven sampling

Sampling controls trace volume and cost. A policy may:

- Keep a low sampling rate for normal traffic.
- Retain more traces for errors or high latency via tail sampling if the collector architecture supports it.
- Use deterministic sampling in tests so assertions are not flaky.
- Retain full traces briefly in controlled investigation environments.

Sampling is not a PII/secret deletion mechanism. Sensitive data must be removed before sampling/export. Tail sampling may also require buffering traces in the collector; evaluate buffers, disk queues, and access permissions there.

### 10.2. Retention by data category

Do not apply a single retention period to all telemetry:

| Data category | Characteristics | Policies to define |
| --- | --- | --- |
| Metrics | Aggregated time series, typically less personal detail | Retention based on SLO/capacity needs and cost |
| Traces | Per-request/span details, may carry sensitive attributes | Shorter retention or tiered by sampling/incident |
| Logs | Messages and exceptions may hold free-form content | Retention per investigation, audit, and data policies |
| Collector queue | Data awaiting export/retry | Lifetime, encryption, disk access, cleanup |
| Dashboards/exports | Copies or downloadable snapshots | Sharing rights, expiry, and revocation procedures |

Define retention, backups, deletion, and legal holds with data owners/security/legal per organizational policy. Do not assume deleting from a dashboard deletes data from backends, replicas, archives, or backups.

### 10.3. Role-based backend authorization

Apply least privilege:

- Developers view services/modules within their work scope.
- On-call staff view traces/logs needed during their shift.
- Security/audit hold investigation permissions per approved procedures.
- Public dashboards display only reviewed aggregates.
- Export accounts/API tokens have dedicated scopes and appropriate lifetimes.

Review permissions for CSV/JSON downloads, trace inspection, raw log searches, dashboard sharing, and public link creation. A dashboard without PII can still reveal the module graph, traffic patterns, release timing, or incident details.

### 10.4. Do not use public dashboard links for internal telemetry

Public links or anonymous viewers can bypass normal access controls. Before enabling them, verify:

- The dashboard contains only data approved for public release.
- No variables allow querying raw labels or internal service names.
- Panels do not show trace/log snippets with identifiers.
- Annotations/links contain no credentials or sensitive internal URLs.
- Viewers cannot access datasources/query APIs outside scope.

If only service status needs sharing, create a dedicated aggregate dashboard rather than sharing internal troubleshooting dashboards.

## 15. Testing that telemetry contains no sensitive data

Visual config reviews are insufficient. Write tests using fake data with easy-to-find markers to check output after instrumentation and collectors.

### 11.1. Use synthetic markers

In test environments, use non-real markers:

```text
CUSTOMER_EMAIL_MARKER@example.invalid
ACCESS_TOKEN_MARKER_DO_NOT_EXPORT
ORDER_ID_MARKER_123456
PAYLOAD_MARKER_PRIVATE
```

Inject markers into risky sources:

- Request headers/bodies.
- Query parameters/path variables.
- Event payloads.
- Exception messages.
- MDC custom fields.
- Baggage.

Send a test request and collect logs, metrics, and traces before/after the collector. The expected result is that sensitive markers do not appear in exported data; if a marker is kept as a tokenized value per policy, verify it cannot be reversed or linked outside intended scope.

### 11.2. Check span attributes

With an in-memory exporter or test collector:

1. Call a module API with a test request containing markers.
2. Collect finished spans.
3. Traverse resource attributes, span attributes, events, links, and propagated baggage.
4. Assert no authorization, cookies, emails, raw order payloads, or forbidden markers appear.
5. Confirm valid attributes such as module identifier and invocation type remain intact.

Do not check only the root span. Child spans from HTTP client, database, or messaging instrumentation can also carry data.

### 11.3. Check log output

Inspect JSON logs after the encoder:

- No `Authorization` or `Cookie` headers.
- No out-of-policy request/response bodies.
- No unapproved emails/phones/customer IDs.
- MDC contains only allowlisted fields.
- Exception messages/stacks expose no credentials.
- Trace ID can still be used for correlation if policy permits.

Check both log appenders and collector transforms because the two places may serialize data differently.

### 11.4. Check metric exposition

Read `/actuator/prometheus` in test/staging and look for:

- Labels containing emails, order IDs, customer IDs, or trace IDs.
- Label values taken from uncontrolled inputs.
- Module/method labels exceeding expected cardinality.
- Endpoints returning metrics outside the allowlist.

If metrics contain no PII yet the endpoint is public, data can still disclose service structure and traffic. Combine metric content reviews with access-control tests.

### 11.5. Check collector output

Send synthetic markers through the collector, then inspect:

- Exported OTLP payloads.
- Collector debug logs in test mode.
- Persistent queues/buffers if enabled.
- Test backend indexes.

Ensure processors are actually wired into the pipelines of the traces/logs/metrics being protected. A processor declared in configuration but unreferenced in a pipeline will not filter data.

## 16. References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module observability, module entry observations, and event metrics.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation, tracing, baggage, and context propagation.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): metric naming, tags, filters, and the Actuator metrics endpoint.
- [Spring Boot — Structured Logging](https://docs.spring.io/spring-boot/reference/features/logging.html): structured console/file logging and correlation fields.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): observation handlers, conventions, filters, and lifecycle.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): standardizing resource, span, HTTP, database, and log attributes.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): trace context and baggage propagation.
- [OpenTelemetry Collector — Transform Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor): transforming and deleting telemetry attributes with OTTL.
- [OpenTelemetry Collector — Attributes Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/attributesprocessor): inserting, updating, hashing, and deleting attributes.
- [Prometheus — Security Model](https://prometheus.io/docs/operating/security/): securing monitoring endpoints and data.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data to avoid logging, securing logs, and retention.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): managing, storing, and rotating secrets.
