# Redacting Sensitive Data in Logs and Traces

Logs and distributed traces help operations teams understand what happened in a service: which components a request traversed, where errors occurred, which step caused delays, and how the system responded. However, those same signals can inadvertently record passwords, access tokens, cookies, personal data, payment information, request contents, or business secrets. When telemetry is sent to multiple collectors, observability platforms, and support teams, a single logging mistake can expand data exposure far beyond the original application.

Redacting sensitive data in logs and traces is an operational requirement for production services. The goal is not to remove all useful investigative information, but to collect only necessary data, prevent sensitive fields from entering telemetry, strip or transform data before storage, and restrict who can view what remains. Teams must prove these controls work across applications, libraries, agents, collectors, exporters, and storage platforms.

Within `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, this is part of evaluating safe observability before production handoff. A complete dashboard or trace has no value if it contains credentials or unnecessary customer data. Conversely, over-redacting everything until on-call cannot correlate failures also undermines incident response. Design intentionally: preserve error codes, operation types, timestamps, service identity, and protected identifiers; remove secrets, unnecessary payloads, and authentication details.

## 1. Identify Sensitive Data in Telemetry

### 1.1. Where Can Data Appear?

Sensitive data can appear in many components assumed to hold only technical details:

- Application log messages, including debug and exception logs.
- HTTP access logs, reverse proxies, API gateways, ingress, and load balancers.
- Distributed traces including span names, attributes, events, statuses, and baggage.
- SQL/database logs, query parameters, audit logs, and slow query samples.
- Message broker logs, dead-letter queues, retry metadata, and failed payloads.
- Crash dumps, heap dumps, profiler outputs, and diagnostic bundles.
- CI/CD logs, deployment outputs, command history, and debug scripts.
- Metric labels, exemplars, alert annotations, and dashboard variables.
- Logs emitted automatically by SDKs, frameworks, HTTP libraries, or third-party clients.

Do not inspect only `logger.info()` calls written by application teams. A proxy may automatically log full URLs; an HTTP library may log request headers; an exception may embed SQL queries with parameters; tracing instrumentation may automatically capture headers or query strings.

### 1.2. Data Categories Requiring Protection

| Category | Examples | Risk If Exposed |
|---|---|---|
| Authentication secrets | Passwords, API keys, access/refresh tokens, client secrets | Unauthorized access to services or workload impersonation |
| Sessions and cookies | Session IDs, login cookies, CSRF tokens | Session hijacking or acting under user identity |
| Cryptographic keys | Private keys, signing keys, encryption keys, recovery keys | Signature forgery, decryption, or unauthorized access to protected data |
| Personal data | Full names, emails, phone numbers, addresses, personal identifiers | Privacy violations and data protection non-compliance |
| Payment data | Card numbers, security codes, bank accounts, sensitive transaction info | Fraud, financial loss, and industry requirement breaches |
| Health or special-category data | Health records, biometrics, and other sensitive data | Severe personal impact and legal obligations |
| Business contents | Order contents, documents, messages, contracts | Exposure of trade secrets or customer information |
| Sensitive infrastructure data | Internal hostnames, management IPs, topology, secret paths | Aids target reconnaissance and lateral movement |
| Location and behavioral data | Precise location, access history, user behavior | Tracking or inferring personal information |

Specific classifications must follow organizational data policies and service requirements. A field that is not a password can still be sensitive if combined with other fields to identify individuals or expose business operations.

### 1.3. Distinguish Direct and Indirect Identifiers

Names, emails, and phone numbers identify individuals directly. A customer ID, IP address, session ID, or device ID can be an indirect identifier if linkable to other records. Replacing a name with a customer ID does not automatically anonymize data.

When evaluating logs and traces, inspect combinations of attributes. Exact timestamps, small regions, rare endpoints, and a transaction code may suffice to infer a specific person or activity. Reduce granularity or restrict access if that precision is unneeded operationally.

### 1.4. Data That Should Not Be Logged by Default

Unless explicitly approved with dedicated controls, never log:

- `Authorization`, `Proxy-Authorization`, `Cookie`, or `Set-Cookie` headers.
- Passwords, tokens, API keys, private keys, and secret manager values.
- Full request/response bodies of business endpoints.
- Payment card security codes or full authentication data.
- Contents of emails, messages, documents, or user-uploaded files.
- Connection strings containing usernames/passwords or secret query parameters.
- Session identifiers reusable for access.
- Payloads containing personal data unnecessary for diagnostics.

Do not use full-request debug mode in production as a default investigation method. If extra collection is needed for an incident, specify scope, expiration, approver, redaction controls, and post-investigation deletion.

## 2. Principles for Designing Safe Logs and Traces

### 2.1. Data Minimization — Collect Only What Is Needed

Before adding a field to a log or span, ask:

1. Which specific operational question does this field answer?
2. Can an error code, status, operation type, or pseudonym replace the raw value?
3. Could this field contain user-controlled data or secrets?
4. Who needs to see it, for how long, and in which system?
5. If exposed, what is the impact and linkability to other sources?

If there is no clear need, do not collect it. Data never generated does not need filtering, retention, access control, or deletion later.

### 2.2. Prefer Structured Logging and Clear Schemas

Structured logs clarify which fields are allowed, which are sensitive, and how to validate automatically. For instance, instead of concatenating everything into one string, emit defined fields:

```json
{
  "timestamp": "2026-12-01T10:15:30Z",
  "level": "WARN",
  "service.name": "order-api",
  "event.name": "payment.request_failed",
  "trace_id": "<trace-id>",
  "request_id": "<request-id>",
  "payment_provider": "provider-a",
  "error.code": "UPSTREAM_TIMEOUT",
  "retry.attempt": 2,
  "duration_ms": 1800
}
```

The example retains technical context required for investigation without placing tokens, emails, card numbers, or payloads into logs. Schemas should define field names, data types, classifications, sources, purposes, redaction rules, and retention periods.

### 2.3. Allowlists Are Better Than Denylists

An allowlist permits only reviewed fields into telemetry. A denylist tries to strip banned fields yet easily misses new variable names, nested fields, or data embedded inside free-form strings.

For instance, an HTTP log should record method, route template, status code, duration, and service identity. Do not log all headers or full URLs and then try to delete a few known headers. If a specific header is needed, declare its name explicitly and inspect its contents before logging.

Allowlists must be enforced at multiple layers because logs can come from frameworks, proxies, or libraries that do not share the application's schema.

### 2.4. Redact at Source and Defend in Depth

Masking data closer to creation reduces exposure risks across buffers, local files, sidecars, or exporters. Applications should avoid emitting secrets from the outset; instrumentation should constrain attributes; collectors can apply extra filtering layers; storage platforms still require access control and retention.

Do not rely solely on a single filter at the log backend. Before reaching the backend, data may have crossed agents, queues, retry buffers, backups, or intermediate systems. Collector redaction is a useful defense layer, not a substitute for preventing applications from emitting sensitive data.

### 2.5. Preserve Diagnostic Value Without Exposing Data

Usually safe to retain:

- Standardized error codes, exception classes, and categories.
- HTTP methods, route templates, and status codes.
- Service names, versions, environments, and deployment revisions.
- Trace IDs, span IDs, and request IDs free of authentication info.
- Durations, retry counts, bucketed payload sizes, and processing states.
- Pseudonymous IDs or stable HMACs if controlled correlation is needed.

For example, instead of logging `customer.email=alice@example.test`, log `customer_ref=<pseudonymous-id>` if support teams only need to correlate events for the same profile. If reverse lookup is needed, the mapping must live in a separate system with proper access control and auditing.

## 3. Design Schemas and Field Classification

### 3.1. Create a Telemetry Data Inventory

For each key log event or span attribute, document:

| Attribute | Description Needed |
|---|---|
| Field name | Stable field name, namespaced if needed |
| Source | Application, framework, proxy, agent, or collector |
| Purpose | Operational question the field helps answer |
| Data class | Public, internal, confidential, personal, or secret per internal taxonomy |
| Collection rule | Always, sampled, conditional, or do not collect |
| Redaction | Drop, mask, tokenize, HMAC, or other transformation |
| Access | Authorized groups/roles and access conditions |
| Retention | Retention duration and deletion rules |
| Owner | Team accountable for schema and data |

The inventory supports reviewing instrumentation changes prior to release and aids investigation when sensitive data appears unexpectedly.

### 3.2. Classify by Field, Not Only by Event

An event may contain both low-sensitivity and highly sensitive fields. Do not label the entire event "internal" and overlook a password or payload inside. Classify every field, including nested objects and library-injected attributes.

Free-form fields such as `message`, `exception.message`, `url.full`, `db.statement`, and `http.request.header.*` warrant special scrutiny because they can hold unbounded data. Normalize errors into codes and categories, keeping verified stack traces when needed.

### 3.3. Route Templates Instead of Full URLs

URLs can carry sensitive data in paths or query strings, such as verification codes, emails, account numbers, or temporary tokens. Log route templates like `/customers/{customerId}/orders/{orderId}` instead of full URLs to preserve endpoint context without copying concrete values.

Query parameters require explicit allowlists. Parameters such as `token`, `code`, `email`, `phone`, `session`, or free-text search terms should never enter logs automatically. Never assume query strings are harmless.

### 3.4. Headers and Metadata

HTTP headers can hold Authorization, Cookie, proxy credentials, API keys, or identifying info. Log only approved headers such as content type, reduced-detail user agent, or a system-generated request correlation ID.

Custom headers can also carry secrets. Never rely on a rule that "only drops Authorization and Cookie" when systems use custom authentication headers. Maintain an API-contract allowlist and review whenever headers are added.

### 3.5. SQL and Database Statements

SQL statements may contain literals or interpolated parameters. Logging full statements risks leaking data and bloats storage. Prefer query fingerprints, operation names, table/operation types, duration, rows affected, and error codes. If SQL is required for debugging, use parameterized logging or store stripped statements via verified tooling.

Never log connection strings, bind parameters, or full result rows in production logs. Slow query logs must also be checked because database engines may record literal values even when the application does not.

## 4. Redact Data in Application Logs

### 4.1. Never Log Arbitrary Objects

Passing entire request objects, user objects, entities, or exception contexts to loggers can serialize unexpected fields. Create dedicated DTOs/log events containing only necessary fields. Avoid default `toString()` methods on objects holding passwords, tokens, or payloads.

A safer pattern:

```java
log.warn(
    "Payment request failed: provider={}, errorCode={}, traceId={}",
    providerName,
    errorCode,
    traceId
);
```

Avoid logging directly:

```java
// Do not use in production if request may contain sensitive data.
log.debug("Incoming request: {}", request);
```

Example syntax should match your application's logger and coding standards. What matters is passing only selected fields rather than serializing whole objects.

### 4.2. Exceptions and Stack Traces

Stack traces help locate failures, yet exception messages can contain URLs, SQL parameters, inputs, or external response bodies. Check whether libraries embed input data into messages.

Record exception classes, error codes, reviewed stack traces, and a correlation ID. If a message may contain sensitive data, replace it with a standard error code or redacted message. Do not log both full requests and full exceptions merely to avoid missing details.

### 4.3. Log Levels and Debug Mode

Debug level is not exempt from controls. Debug logs routinely contain payloads, headers, SQL, and richer internal state than normal logs. Never enable global debug mode in production without assessing data exposure and volume.

If elevated logging is required for investigation, scope it by service/instance/route and duration; prefer redacted events; record who changed it; monitor log volume; and automatically revert to baseline after the approved window.

### 4.4. Prevent Log Injection

User-supplied values can include newlines, control characters, or forged log lines. Logged verbatim, attackers can inject fake entries or break parsers. Use structured logging, safe serializers, and proper escaping. Never concatenate raw inputs into log strings.

Avoid placing user-controlled text into event names or labels. Bound field lengths and strip control characters as appropriate. Escaping prevents log injection, though it does not replace redacting sensitive data.

## 5. Redact Data in Distributed Traces

### 5.1. Components of a Trace

A trace typically comprises multiple spans representing processing steps of a request. Each span may contain:

- Span name and operation kind.
- Trace ID, span ID, parent span ID.
- Start timestamp, duration, and status.
- Attributes for service, route, peer, database, messaging, or runtime.
- Events and exception events.
- Baggage or metadata propagated across services.

Sensitive data can surface in any of these fields. A dynamic span name like `GET /customers/alice@example.test` still exposes data even if attributes are filtered.

### 5.2. Use Bounded Span Names

Span names should describe the operation or route template, without personal IDs, emails, queries, or request contents. For example, use `GET /customers/{customerId}` instead of `GET /customers/12345678`.

High-cardinality span names also hinder querying and raise costs. Keep names stable per operation and add protected correlation codes in a separate attribute when truly required.

### 5.3. Attributes and Exception Events

Add only attributes needed for diagnosis. Attributes such as `enduser.id`, `url.full`, `http.request.header.*`, `db.statement`, `messaging.message.body`, or custom attributes can capture sensitive data depending on instrumentation. Do not enable full header or body capture by default.

Exception events require checking exception types, messages, and stack traces. Some instrumentation libraries automatically attach request URLs, database statements, or peer metadata; review library configs and versions during upgrades.

### 5.4. Baggage and Propagation

Baggage propagates metadata across multiple services. Because it propagates, a sensitive value can land in numerous spans, logs, and intermediate systems. Place only approved attributes in baggage with size and lifetime limits; never propagate tokens, emails, or user payloads.

Do not copy all HTTP headers into baggage. When correlation is required, use an ID carrying no access rights and incapable of revealing personal data without a protected mapping store.

### 5.5. Test Traces End-to-End

One service may redact properly while a downstream service logs raw headers or baggage. Inspect complete traces across gateways, APIs, workers, database instrumentation, and consumers. Identify which boundaries generate attributes, which forward them, and where data is finally exported.

Trace IDs and span IDs are generally suitable for technical correlation. However, never embed personal data into the IDs themselves. Use system-generated random IDs and never reuse them as credentials.

## 6. Choose Data Redaction or Removal Techniques

### 6.1. Drop — Remove Completely

Dropping fits unnecessary fields or always-sensitive values such as Authorization headers, cookies, or prohibited request bodies. This is usually the safest choice since data never proceeds to collectors and backends.

### 6.2. Mask — Partially Obscure

Masking replaces part of a value with placeholder characters—for example, keeping only the last few characters of a reference code when policy permits. Avoid leaving enough characters to re-identify or infer the original value.

Masking is unsuitable for passwords, tokens, or private keys if leaving partial characters helps guessing or recovery. Drop authentication secrets entirely.

### 6.3. Tokenization and Pseudonymization

Tokenization replaces values with tokens mapped in a separate system. Pseudonymization replaces direct identifiers with a pseudonym linkable across events. Both aid correlation, though data remains personal data if re-linkable.

Mapping stores need dedicated access controls, auditing, and protection. Never store mapping tables beside logs or in the same workspace accessible to every telemetry viewer.

### 6.4. Hashing and HMAC

Plain hashes do not automatically anonymize low-entropy or predictable domains. For example, hashed emails or phone numbers can be brute-forced against candidate lists. When stable correlation IDs are needed, consider HMAC with a separately managed secret key, scoped purpose, and planned rotation.

Even HMAC yields a linkable identifier and may still qualify as pseudonymous data. Do not reuse one HMAC key across multiple purposes if doing so enables unwanted cross-linking.

### 6.5. Generalization and Precision Reduction

Reduce precision instead of keeping exact values: round timestamps, bucket ages, group payload sizes, broaden geographic regions, or bucket latencies. This supports trend analysis without detailed personal values.

Choose generalization levels based on operational needs. Do not degrade precision until incident analysis becomes impossible; do not retain high precision without clear justification.

### 6.6. Do Not Rely Solely on Regexes

Regexes can catch patterns like emails, card numbers, or structured tokens, yet easily miss encodings, variations, nested fields, or custom secrets. Regexes can also corrupt valid values if patterns match too broadly.

Prefer preventing collection and enforcing schemas/allowlists. Use pattern detection as an extra layer, tested against representative data with evaluated false positives and false negatives. Never treat a regex filter as sole proof that logs are safe.

## 7. Redaction in OpenTelemetry and Collectors

### 7.1. Processing Layers

In OpenTelemetry-based systems, data may pass through SDKs/instrumentation, OTLP exporters, Collector processors, exporters, and backends. Enforce controls at the source and reinforce them at the collector.

In SDKs, enable only needed instrumentation, constrain attributes, and disable sensitive header/body capture. In Collectors, delete or transform attributes, filter unneeded spans/logs, and normalize metadata before export. Backends continue enforcing RBAC, retention, and auditing.

### 7.2. Collector Processor Example

The illustrative configuration below shows removing known attributes prior to export. Processor names, syntax, and capabilities depend on the OpenTelemetry Collector version and distribution in use; validate against your deployed version's schema.

```yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: user.email
        action: delete
      - key: db.statement
        action: delete

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/sanitize, batch]
      exporters: [otlp]
```

This is not a complete config for every collector. Inspect exact attribute names emitted by instrumentation, nested attributes, separate log pipelines, and all exporters. If sensitive fields were already serialized into `message` or exception strings, deleting an attribute will not scrub that text.

### 7.3. Ordered Filtering and Transforms

Processor order matters. Redaction must execute before exporters or other processors that might copy sensitive values into new fields. If a transform derives a new attribute from a sensitive field, ensure the source value is deleted and no copy remains in events, resources, or baggage.

Check trace, log, and metric pipelines individually if they use distinct processors. Do not assume trace pipeline configs automatically apply to logs.

### 7.4. Collectors Are Not the Sole Trust Boundary

Collectors may buffer data, retry failed exports, or write temporary spool files. If applications ship secrets to collectors before scrubbing, secrets have already traversed internal networks and intermediate memory. Therefore, source prevention in SDKs/applications is primary; collectors are defense in depth.

Verify network security between agents and collectors, read permissions on buffers, file storage, queues, and debug settings. Never enable collector debug logging in production if it dumps unredacted telemetry.

## 8. Redact Data in Metrics and Alerts

Metrics are commonly treated as aggregate data, yet labels can contain emails, user IDs, full URLs, or tokens if populated from dynamic inputs. This creates both privacy risks and cardinality explosions.

Avoid personal identifiers or request-specific values in metric labels. Prefer bounded labels such as service, environment, region, route template, status class, and error category. Use histograms/buckets for latency or size distributions.

Alert annotations and dashboard variables can also inherit data from logs or labels. Inspect rendered contents, viewing permissions, and dashboard sharing settings. Never push raw payloads into automated Slack/email/ticket notifications if those channels are not authorized for that data.

## 9. Access Permissions, Retention, and Telemetry Lifecycle

### 9.1. Permissions by Role and Need

Not everyone viewing dashboards needs access to raw logs or trace payloads. Separate permissions for viewing overviews, running detailed queries, downloading data, administering pipelines, and changing retention. Use SSO, MFA, group-based roles, and temporary access for special investigations.

External support teams or vendors should access only the minimum dataset required for their tasks. When sharing traces, create filtered copies or controlled exports rather than posting open links to raw traces.

### 9.2. Retention and Deletion

Retention must balance investigative needs, costs, and data obligations. Security logs, audits, and performance telemetry may have different retention policies. Do not keep all payloads indefinitely simply because storage capacity remains.

Specify retention by data type, storage tier, replicas, snapshots, and backups. When sensitive data is discovered in storage, deletion procedures must account for indexes, replicas, archives, exports, and backups under applicable policy. Deleting a dashboard or single document does not remove every copy.

### 9.3. Encryption and Auditing

Telemetry must be protected in transit and at rest using appropriate platform mechanisms. Manage keys, access permissions, and audit queries and exports. Monitor for unusual access, bulk downloads, or off-purpose queries of sensitive data.

### 9.4. Separate Tenants and Environments

Prevent staging or development logs from containing production secrets due to misconfiguration. Isolate indexes, projects, tenants, or access scopes by environment and service. Centralized systems need owner mappings so data across multiple services does not become visible more broadly than intended.

## 10. Test Redaction Controls

### 10.1. Test with Canary Data

Generate synthetic values formatted like sensitive data—but never real credentials or real personal data. Send them through log/trace flows in test environments and verify:

- Values are dropped or masked per policy.
- They do not appear in log messages, exceptions, span names, or other attributes.
- They do not appear in baggage, events, or resource attributes.
- They do not appear in collector buffers, exporter outputs, or backends.
- Technical fields needed for investigation remain intact and properly formatted.

Canary values must hold zero real access privileges. Never use real production tokens as test values.

### 10.2. Negative and Positive Testing

Negative testing confirms sensitive data does not appear. Positive testing confirms useful operational details remain—such as error codes, trace IDs, service names, route templates, and durations. Testing only negatively can leave overly aggressive policies that strip diagnostic capability.

### 10.3. Test Across Code Paths

Verify logs and traces emitted by:

- Successful requests, validation failures, and exceptions.
- Timeouts, retries, circuit breakers, and dependency errors.
- Background jobs, consumers, dead-letters, and batches.
- Reverse proxies, gateways, database drivers, and framework instrumentation.
- Crashes/restarts, startup logs, and shutdown hooks.
- Controlled debug or diagnostic modes.

Pay special attention to error paths, since exceptions frequently capture richer context than success paths.

### 10.4. Secret Scanning and Sensitive Data Detection

Use secret scanners, DLP, or pattern detectors on telemetry samples to spot tokens, keys, emails, or sensitive patterns. Scanners are an extra detection layer, not sole proof. Evaluate false positives, false negatives, encodings, and access permissions on the scanner itself.

Run checks in CI for new schemas/instrumentation, in staging for canary data, and periodically on authorized production samples. Never include verbatim detected secrets in scanner tickets or reports.

## 11. Handling Sensitive Data Discovered in Logs or Traces

### Step 1: Stop Further Emission

Locate the source emitting the field and apply an emergency fix to drop/redact it or disable offending instrumentation. Where possible, restrict exporters or pause risky pipelines. Do not delete data before preserving required incident response evidence.

### Step 2: Identify Data Type and Scope

Determine affected fields, data types, services, environments, time ranges, indexes, tenants, collectors, and backends. Check whether data includes usable credentials, personal data, or only technical metadata.

### Step 3: Assess Access Exposure

Check who has read, export, or sharing rights; query audits; dashboard links; ticket/chat integrations; copies; and retention. Determine from available evidence whether the data was accessed or downloaded.

### Step 4: Revoke or Rotate Credentials If Needed

If logs hold usable tokens, passwords, private keys, or credentials, treat it as a potential secret exposure: revoke/rotate per procedure, audit for anomalous activity, and update secret references. Deleting logs does not invalidate exposed credentials.

### Step 5: Restrict and Remediate Stored Data

Tighten access permissions, isolate indexes or datasets as appropriate, and purge/redact per platform capabilities and policy. Account for replicas, archives, exports, and backups. Document copies that cannot be deleted immediately and when their retention expires.

### Step 6: Verify and Prevent Recurrence

Run canary tests to confirm redaction works across every pipeline. Update schemas, instrumentation, collectors, secret scanning, and runbooks. Record the incident, owner, deadline, and completion evidence.

Do not unilaterally declare an incident to be or not to be a data breach based solely on field names. Escalate to security/privacy owners per procedure for classification and next obligations.

## 12. Example: Redacting Data in Order API Traces

Suppose Order API receives requests with an `Authorization` header, session cookie, customer email, and order ID. Requests traverse an API gateway, service, database, and message broker. Tracing instrumentation automatically creates spans for HTTP clients and database queries.

**Data to preserve:** service name, environment, route template, HTTP method, status code, duration, error category, trace ID, span ID, database operation name, and retry count. These fields pinpoint slow or failing components.

**Data to strip:** Authorization, Cookie, session ID, request/response bodies, email, and SQL bind parameters. If customer correlation across logs is required, use a keyed, purpose-bound pseudonymous reference; never put raw emails into baggage.

**In the application:** loggers emit structured events without serializing request objects. Exceptions normalize to `PAYMENT_PROVIDER_TIMEOUT`; stack traces are retained after verifying messages contain no payloads.

**In the tracing SDK:** span names use route templates, full headers/bodies are not captured, and only allowlisted attributes are added. Baggage carries only non-sensitive correlation metadata.

**In the Collector:** processors delete known sensitive attributes such as authorization, cookies, and database statements before export. Log pipelines enforce dedicated rules; never assume trace processors scrub logs. The backend restricts raw trace access and enforces appropriate retention.

**Testing:** send test requests with synthetic canary tokens and fake emails; inspect gateway, API, database, and broker spans. Confirm canaries do not appear in any span, log, event, or exporter while trace ID, error code, and duration remain queryable. Save test reports and config versions as ORR evidence.

## 13. Evidence for the Operational Readiness Review

| Item | Evidence to Prepare | How to Verify |
|---|---|---|
| Data inventory | Log/span schemas, data classifications, owners, and purposes | Review every field and identify unnecessary fields |
| Application logging | Logger patterns, event schemas, code reviews, and tests | Send canaries through success/error paths and inspect outputs |
| HTTP/proxy | Access log formats, header allowlists, and route templates | Inspect gateway, ingress, and proxy logs |
| Tracing | SDK configs, instrumentation, span attributes, baggage policies | Inspect traces end-to-end across all services |
| Collector | Processor configs, pipeline order, and versions | Validate configs and inspect data before/after processors |
| Metrics/alerts | Label schemas, alert annotations, and dashboard permissions | Verify labels hold no identifiers or dynamic payloads |
| Access/retention | RBAC, auditing, encryption, and retention policies | Verify roles, export permissions, and deletion procedures |
| Testing | Canary tests, secret scan/DLP results, and regression tests | Re-run after SDK, framework, or collector updates |
| Incident response | Secret/data exposure runbooks, rotation, and purge procedures | Tabletop or drill on synthetic data |

### 13.1. Readiness Criteria

Log and trace controls can be considered ready when:

- An inventory and classification exist for critical telemetry fields.
- Sensitive data is not collected without an approved purpose.
- Applications and instrumentation use allowlists or controlled schemas.
- Headers, URLs, bodies, exceptions, and SQL statements have been reviewed.
- Trace attributes, span names, and baggage carry no secrets or unnecessary personal data.
- Collectors enforce additional redaction layers verified on each pipeline.
- Backends enforce appropriate access control, auditing, encryption, and retention.
- Canary tests prove sensitive data is stripped while essential operational context survives.
- Runbooks exist for secret or data exposure discovered in telemetry.

If it is unknown which fields a library or proxy collects automatically, that is a gap to check before production. Never conclude safety from application logger code alone.

## 14. Pre-Production Data Redaction Checklist

### Collection and Schema

- [ ] An inventory exists for log, trace, metric, and diagnostic sources.
- [ ] Fields are classified by purpose and sensitivity.
- [ ] Only minimal operationally necessary data is collected.
- [ ] Structured logging and allowlists are used for critical events.
- [ ] Full requests, user objects, or arbitrary payloads are not serialized.
- [ ] URLs use route templates; queries/headers are logged only via allowlists.

### Logs and Traces

- [ ] Authorization, Cookie, tokens, passwords, and private keys are stripped.
- [ ] Request/response bodies and payment data are not logged arbitrarily.
- [ ] Exception messages and stack traces have been reviewed.
- [ ] SQL statements and bind parameters are constrained or removed.
- [ ] Span names, attributes, events, and baggage contain no sensitive data.
- [ ] Log injection is mitigated via structured logging and escaping.
- [ ] Frameworks, proxies, SDKs, and agents have had their individual configs checked.

### Pipeline and Governance

- [ ] Redaction occurs at source with an additional collector layer.
- [ ] Log, trace, and metric pipelines are verified independently.
- [ ] Collector buffers/exporters do not retain unredacted data outside controls.
- [ ] Backends enforce RBAC, auditing, encryption, and retention.
- [ ] Dashboards, alerts, and ticket integrations do not broadcast raw payloads.
- [ ] Procedures exist to restrict, purge, and handle copies upon data exposure.

### Testing and Response

- [ ] Canary tests exist for synthetic sensitive data.
- [ ] Negative and positive tests prevent stripping essential operational signals.
- [ ] Success, exception, retry, background job, and proxy paths are tested.
- [ ] Secret scanning/DLP or periodic reviews are in place.
- [ ] Runbooks detail stopping emission, credential rotation, purging, and verification.
- [ ] Open findings have owners and remediation deadlines.

## 15. Common Mistakes

**Masking only in the dashboard.** Underlying data remains in indexes, exports, or APIs. Redact before storage and restrict backend permissions.

**Filtering only at the Collector.** Secrets already crossed networks, buffers, or agents before removal. Prevent collection in applications/SDKs and use Collectors as an extra layer.

**Using short denylists.** Custom fields or nested fields slip through. Prefer allowlists and schemas.

**Logging entire requests during debugging.** Payloads and headers may hold credentials or personal data. Use minimal diagnostic events and controlled debug windows.

**Assuming hashes are anonymous.** Predictable values can be brute-forced; stable identifiers still link events. Evaluate pseudonymization, use keyed HMACs where needed, and protect mappings.

**Checking only application logs.** Proxies, frameworks, database drivers, and tracing SDKs emit telemetry independently. Inspect the entire path.

**Over-redacting data.** Broad redaction can strip trace IDs, error codes, or needed routes. Run positive tests to preserve operational signals.

**Ignoring baggage and span names.** Propagated metadata can replicate sensitive data across services. Constrain propagation and use route templates.

**Failing to handle exposed credentials.** Deleting logs does not revoke logged tokens. Rotate/revoke credentials and investigate access.

**Ignoring replicas and retention.** Deleting one document does not delete archives or backups. Plan remediation across all copies per policy.

## 16. Maintain Controls Throughout the Service Lifecycle

Telemetry schemas shift when endpoints, SDKs, frameworks, proxies, database drivers, or new services are added. Every instrumentation change requires reviewing collected fields and re-running redaction tests. Library upgrades can rename attributes or enable new auto-instrumentation; never assume legacy policies still cover everything.

Periodically inspect authorized log/trace samples, data inventories, RBAC, retention, dashboard sharing, and secret scan results. Watch for large free-form fields, high-cardinality labels, or newly appearing unclassified values. When sensitive data is detected, follow the runbook and update guardrails to prevent recurrence.

Service owners are accountable for observability purpose and business data; development teams own schemas and source logging; platform/observability owners manage collectors, backends, access, and retention; security/privacy owners guide data classification and incident handling. Handoff recipients must know which dashboards are safe to share, where raw telemetry lives, and how to request controlled access.

A production-ready observability system must help on-call engineers diagnose failures while limiting data they do not need to see. With minimal collection, layered redaction, end-to-end testing, and access/retention governance, logs and traces support investigations without turning into unintended repositories of secrets or personal data.
