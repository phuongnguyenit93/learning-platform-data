# Debug logging control – Controlling debug logs without leaking data

**Debug logging control** is the set of rules and technical mechanisms that determine **when debug logs may be emitted, which fields are recorded, at what level of detail, who is authorized to enable/disable them, where logs are routed, and how long they are retained**. The focus is not on silencing all investigative information, but on preserving **necessary diagnostic capability with the lowest possible data footprint**, even when the system fails, an engineer turns on `DEBUG` in an emergency, or a third-party library logs requests/responses automatically.

For example, to investigate a timeout calling a delivery service, operations needs **route template, dependency, result code, duration, retry attempt, and `correlationRef`**. They typically do not need **recipient address, phone number, order contents, `Authorization` header, cookies, or the full HTTP body**. If someone simply enables `DEBUG` on the HTTP client and dumps raw requests, centralized logging can turn into a **shadow copy of sensitive data** outliving the primary business records.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **Logging and telemetry** chapter, this lesson connects **data inventory, sensitive-data classification, collection/processing/sharing minimization, masking, retention, deletion, and protection of logs, copies, and test data**. The goal is ensuring logging supports operations without breaking **purpose limitation, access controls, or source-data lifecycles**.

> **Core principle:** enable debug only for a specific need; **constrain scope, duration, operators, and fields right at the source**; allow increased detail on **technical state** without automatically permitting increased exposure of **sensitive content**. Resulting logs must have an owner, label, retention schedule, recipient controls, and evidence that effective runtime settings actually hold.

## 1. Why is debug logging a data protection risk?

Logging is often configured as a purely technical concern, yet a single log event can carry data directly or indirectly linked to individuals, authentication secrets, and business content. Once logs flow to **collectors, SIEMs, tracing backends, observability vendors, dashboards, tickets, and exports**, data has crossed multiple boundaries beyond the source system.

| Behavior | Specific risk |
| --- | --- |
| Logging full HTTP request/response on `DEBUG` | PII, credentials, cookies, transaction cards, or third-party data enter logs. |
| Printing `Customer`/`Order` objects directly via `toString` | DTO/entity includes fields unrelated to the current error. |
| Logging full query strings | URLs may contain tokens, emails, phone numbers, or private searches. |
| Enabling SQL bind-parameter logging | Individual parameter values, including PII or secrets, enter logs. |
| Logging `exception.getMessage` unchecked | Libraries may embed user input or responses from external systems. |
| Logging AI prompts, tool inputs, retrieval results | Transfers sensitive documents to telemetry/vendors. |
| Enabling system-wide `DEBUG` with no time bound | Multiplies data copies and spikes costs. |
| Using email/phone as correlation ID | Identifier tracks individuals across multiple services. |
| Granting all developers access to production logs | Expands recipients beyond assigned support need. |
| Retaining logs forever for future investigation | Violates data minimization/retention and raises post-incident exposure. |

**Encryption at rest does not legitimize logging excess data.** Anyone authorized to read the dashboard or decrypt log archives still sees plaintext; data may also linger in backups or exports long after source records have been deleted.

## 2. Distinguishing debug logs, operational logs, audits, and telemetry

Not all observability data serves the same purpose or shares the same retention period.

| Type | Purpose | Examples of minimal data | Should not contain by default |
| --- | --- | --- | --- |
| **Operational log** | Service diagnostics and error handling | Error code, service, route template, dependency, duration | Customer payloads, tokens, full URLs. |
| **Debug log** | Analyzing a specific technical condition | State transitions, branches, retry count, sanitized metadata | Full objects/requests simply because `DEBUG` is on. |
| **Security audit** | Evidence of security/access actions | `actorRef`, action, `resourceRef`, outcome, `policyRef` | Passwords, access tokens, raw bodies. |
| **Application audit** | Tracing authoritative business decisions | `eventRef`, `decisionRef`, revision, `reasonCode` | Full before/after snapshots of all fields. |
| **Metric** | Counting, distributions, and performance checks | Request count, latency, error rate | Subject identifiers inside metric labels. |
| **Distributed trace** | Following request paths across services | Trace ID, span ID, service, route, status | PII in baggage or span attributes. |
| **Crash/core dump** | Investigating memory or process faults | Separately governed artifact | Emitting into standard log streams by default. |
| **Access log** | Observing access at gateway/load balancer | Route, status, bytes, duration, trusted actor class | Query strings, raw headers, full payloads. |

Security audits typically require dedicated **integrity, access controls, and retention**, and should not vanish accidentally when `DEBUG` is turned off. Conversely, citing audit obligations as an excuse to **retain raw request payloads indefinitely in debug logs** conflates distinct purposes.

## 3. Design goal: useful for incidents with minimal data

Effective debug configuration answers **what happened, where, when, why technical execution branched, and who owns remediation**, without exposing entire source payloads.

### Six dimensions of logging minimization

| Dimension | Design question | Example |
| --- | --- | --- |
| **Fields** | Which keys are genuinely needed? | Log `errorCode` and `upstreamName`, not `customerProfile`. |
| **Granularity** | Is the exact value needed or just status/summary? | Log `paymentTokenPresent=true`, not `paymentToken`. |
| **Population** | Are all requests/tenants needed? | Only affected and authorized workflows, not a full system dump. |
| **Frequency/sample** | Is every event required? | Use controlled sampling for high-volume `DEBUG`. |
| **Duration** | How long should it run and be stored? | Time-boxed debug activation + separate log TTL. |
| **Recipients/copies** | Who and which systems need visibility? | Restricted incident dashboard, not auto-shipping to every vendor. |

**Sampling does not replace masking:** if a 1% sample holds raw secrets, data still leaks. **Redaction does not replace purpose/authorization:** redacted data may still carry quasi-identifiers sufficient to link to an individual.

## 4. Data inventory dedicated to the logging path

The data map must cover **emission points, intermediaries, stores, recipients, copies, and retention**, not merely business table names.

~~~mermaid
flowchart LR
    A["Application, SDK, gateway, worker"] --> B["In-process event allowlist"]
    B --> C["Redaction, size cap, log-level policy"]
    C --> D["Collector / agent"]
    D --> E["Processor / routing and sampling"]
    E --> F["Restricted log store / SIEM"]
    F --> G["Dashboard, on-call, approved investigator"]
    E --> H["Vendor / regional sink if approved"]
    F --> I["Archive / backup / export"]
    I --> J["Retention and disposition verification"]
    X["Trusted policy and schema registry"] --> B
    X --> D
    X --> E
~~~

### Inventory by emission point

| Producer | Data that could be logged | Places to inspect |
| --- | --- | --- |
| HTTP controller/filter/interceptor | Body, headers, query, cookies, user/tenant | Framework middleware and custom request logging. |
| HTTP client SDK | Full upstream request/response | Wire loggers, interceptors, retry/circuit breakers. |
| ORM/database driver | SQL text and bound values | Hibernate/JDBC log levels, slow query logs, DB audits. |
| Authentication/authorization middleware | JWT, session, security context, resources | Framework debug/trace flags, error handling. |
| Queue/event consumer | Message payloads, headers, DLQ copies | Listener errors, serializer exceptions. |
| Background jobs/ETL | Import rows, file paths, batch samples | Job logs, workflow engines, data pipelines. |
| AI/LLM/RAG instrumentation | Prompts, tool args, retrieved docs, outputs | AI SDKs, prompt tracing, observability exports. |
| Distributed tracing/metrics | URLs, baggage, attributes, labels | Instrumentation, collectors, dashboards. |
| Crash/error reporting | Stacks, local variables, screenshots | Error SDKs, dump uploaders, tickets. |
| Platform/edge | Access logs, WAF payload samples, CDN URLs | Ingress controllers, proxies, cloud security logs. |

**Fixing only the application logger does not secure the whole path.** A reverse proxy may already log full URIs, a collector may buffer raw payloads before redaction, serialization failures may enter a DLQ, or a library may ship telemetry directly to a vendor.

## 5. Log data classification and handling policy

**A log line can be more sensitive than each field looks in isolation.** For example, a route template contains no PII, yet combined with a stable `customerRef`, timestamps, IP, and event sequences, logs can reveal personal behavior.

| Field/event | Typical category | Handling approach |
| --- | --- | --- |
| `ErrorCode`, `serviceName`, duration | Operational telemetry | Permitted under approved schema and retention. |
| Route template | Technical metadata | Emit template patterns, not full paths with raw IDs. |
| Opaque `correlationRef` | Linkable metadata | Generate randomly, avoid PII, bound retention and access. |
| `tenantRef`/`actorRef` | Linkable identifiers | Emit only when needed for audit/incidents and approved. |
| IP/User-Agent/`deviceId` | Linkable network/device data | Minimize and reduce precision unless specifically needed. |
| Request/response body | `UNKNOWN`, potentially multi-category sensitive | Omit by default. |
| `Authorization`/`Cookie`/`Set-Cookie` | Credentials/session secrets | Never log values. |
| Email/phone/address/identity document | Sensitive contact/ID | Never log raw in routine debug logging. |
| Access tokens, API keys, DB passwords | Secret | Never log; if exposed, respond/rotate within scope. |
| SQL parameters | May contain any category | Disable bind-value logging on sensitive production data. |
| Prompts, embeddings, retrieved text | AI/user content, potentially PII | Omit raw by default; assess purpose and vendor. |

**Illustrative labels are examples only.** Use your organization's approved label vocabulary, data categories, and policies. Any event containing unknown fields must default to a **safe protection floor**; never treat `UNKNOWN` as equivalent to `PUBLIC`.

## 6. Log levels: `DEBUG` and `TRACE` are not licenses to log payloads

Common levels include `ERROR`, `WARN`, `INFO`, `DEBUG`, and `TRACE`, though exact semantics vary by logger and library. **The log level controls which events emit; it does not sanitize the values inside an event.**

| Level | Appropriate use | Caution |
| --- | --- | --- |
| **ERROR** | Unhandled errors or critical operation failures | Exception messages/stacks can still carry sensitive data. |
| **WARN** | Abnormal behavior, retries, degraded dependencies | Do not dump full objects to explain warnings. |
| **INFO** | Major state changes, startup, controlled audit refs | Do not turn logs into a personal-record history store. |
| **DEBUG** | Processing branches, retry reasons, sanitized metadata | Enable only with purpose, narrow scope, and time limits. |
| **TRACE** | Ultra-fine flow diagnosis on safe loggers | Never enable broadly in production; huge volume risk. |
| **OFF** | Suppresses standard logger emission | Does not control separate audits, error SDKs, or agents. |

### Production-safe defaults

- Keep the root log level sufficient for routine operations, typically **`INFO` or `WARN`** per approved SLO/observability needs.
- Independently disable or restrict loggers prone to printing **bodies, HTTP wire payloads, SQL bind values, tokens, or security contexts**.
- Enable `DEBUG`/`TRACE` only for **reviewed logger names and contexts**, never broadly across root or wide packages.
- Verify effectiveness **at runtime across every instance**; updating one pod does not mean the cluster is governed.
- **Design essential audit logs independently of debug toggles** so reducing verbosity never drops security audits.

**`DEBUG` itself is not inherently bad.** A `DEBUG` logger emitting only `reasonCode`, `queueDepth`, and `retryAttempt` can be safe and helpful; an `ERROR` logger printing raw request bodies is still a breach. Decisions must rest on **event schema, data source, transport path, and recipients**, not level names alone.

## 7. Structured logging and allowlists instead of whole-object serialization

**Structured logging** uses controlled key/value schemas, making search and automated validation far easier than free-form text. Yet serializing an entire `CustomerEntity` through a structured logger still collects excess data.

### Anti-pattern: logging entire inputs

~~~java
// DO NOT USE: example illustrating hazardous behavior.
logger.debug("Submit order request={}", request);
logger.error("Failed to handle request={}", request, exception);
~~~

Newly added DTO or entity fields can **silently appear in logs** via `toString`, JSON serializers, or exception payloads without review. Alongside personal data, a dump may expose access credentials or cross-tenant identifiers.

### Minimal event for an upstream failure

~~~json
{
  "event": "carrier_call_failed",
  "service": "delivery-service",
  "routeTemplate": "/orders/{orderRef}/shipment",
  "dependency": "carrier-gateway",
  "operation": "CREATE_SHIPMENT",
  "resultCode": "UPSTREAM_TIMEOUT",
  "retryAttempt": 2,
  "elapsedMs": 1830,
  "correlationRef": "corr-random-opaque-24"
}
~~~

This log needs no name, email, phone, address, full URL, or partner response body. When tracing a specific order is necessary, **authorized resource lookup in the system of record** must enforce roles and purposes rather than repeating raw identifiers across every log line for grep convenience.

### Criteria for a good event

1. **Event name and version** stay semantically consistent across releases.
2. **Field allowlists** include only fields serving the diagnostic goal.
3. **Bounded types and sizes:** codes, enums, numbers, booleans, and opaque references.
4. **Sensitivity and recipient scope** governed per field.
5. **No `objectDump`, `rawPayload`, or arbitrary `freeText`** in default schemas.
6. **Standardized `reasonCode` values** replacing arbitrary exception strings or response bodies.
7. **Schema drift reviews** whenever fields—including nested structures—are added.
8. **Privacy tests** validating not just JSON syntax, but absence of unwanted data.

## 8. Enforce minimization before emitting logs

A strong defense is **constructing events solely from allowlisted fields**, rather than serializing whole objects and hoping regexes strip sensitive data downstream. Once a log is emitted, copies may immediately exist in memory buffers, agents, disk spools, or network exporters.

~~~mermaid
flowchart TD
    A["Request / business object"] --> B["Trusted log event builder"]
    P["Approved event schema & field classification"] --> B
    B --> C["Allowlist projection + fixed reason codes"]
    C --> D["Type/length/canonicalization validation"]
    D --> E["Sensitive field blocking / defense-in-depth redaction"]
    E --> F{"Event and debug policy permitted?"}
    F -->|No| G["Do not emit content"]
    F -->|Yes| H["Structured logger / appender"]
    H --> I["Collector, routing and approved sink"]
    I --> J["Scoped reader access and retention"]
~~~

### Why ordering matters

**Projection before serialization** prevents excess data from ever leaving the request context. **Redaction at the collector** adds defense-in-depth, yet if the local agent already wrote raw payloads to disk spool, exposure remains. **Content scanning** also cannot replace allowlists because detectors miss proper names, multilingual free text, or novel secret formats.

### Handling out-of-schema fields

When a library upgrade introduces an unexpected key into a log payload, rather than letting it pass, the pipeline should **reject/drop the field, emit a metadata-only violation counter, and trigger a contract review**. Never dump the raw value into a log to explain "what unknown field was seen."

## 9. Correlation IDs, trace IDs, and baggage

Distributed tracing stitches request paths together without repeating names or emails in every service. Even so, **identifiers and baggage are still data** capable of linking behavior back to individuals.

| Component | Safer practice |
| --- | --- |
| **`correlationRef`** | Opaque, generated or validated under trusted rules; never phone/email. |
| **`traceId`/`spanId`** | Standard tracing identifiers; never embed PII inside IDs. |
| **`routeTemplate`** | Emit `/orders/{orderRef}` instead of full URIs with IDs/raw queries. |
| **Span attributes** | Allowlist by semantic purpose; omit bodies, tokens, queries. |
| **Baggage** | Keep minimal; it crosses trust boundaries and may reach third parties. |
| **`tenantRef`** | Include only when needed for operations/authorization under scope; do not treat as benign. |
| **`userRef`/`sessionRef`** | Omit broadly from spans whenever aggregate or opaque correlation suffices. |

### Inherited context hazards

MDC/thread-locals can **leak context across requests** if not cleared in `finally` blocks, especially under thread pools. Async/reactive execution can drop or mix trace contexts without proper propagation setup. **Client-supplied `correlationRef` values must also be validated, normalized, and length/character-bounded** to prevent log injection or broken log structure.

### Tracing does not replace data authorization

Being able to look up a trace ID does not authorize reading source customer records. When an investigation requires drilling into a system of record, route through an **authorized, audited action API** rather than stuffing business content into span attributes.

## 10. HTTP request/response logging and ingress boundaries

HTTP logs originate across API gateways, reverse proxies, WAFs, Spring filters, servlet containers, client SDKs, service meshes, and upstream providers. **Controller logs are far from the only risk.**

### High-risk fields

| Component | Risk | Safer alternative |
| --- | --- | --- |
| Full request URI | Query string holds tokens/PII | Route template, method, status, duration. |
| Headers | `Authorization`, `Cookie`, `Set-Cookie`, credentials | Allowlist only strictly required technical headers; never log sensitive values. |
| Request body | User profiles, files, free text | Size/type/`schemaVersion` and business `reasonCode` only. |
| Response body | PII returned to clients or upstream faults | `resultCode`, response class, bounded status. |
| Client IP | Enables tracking or coarse geolocation | Restrict to needed places/purposes; consider reduced precision. |
| User-Agent | Aids device fingerprinting | Version family/aggregate where sufficient. |
| Path variables | Order/subject identifiers | Route template; narrow references on approved events only. |
| Multipart filename | May embed names, emails, or IDs | File type/size and opaque `uploadRef`. |
| Error response | Framework may echo inputs/tokens | Standardized reason codes, zero raw echoes. |

### Spring request-body logging

Filters capturing full payloads, request caching wrappers, and debug middleware demand close review. Even when controllers never log payloads, **caching wrappers retain bytes in memory and may dump them on error**. On uploads or streams, bodies can exceed expected bounds; never enable full body capture merely to debug a timeout.

### Client-side HTTP wire logs

HTTP clients offer **wire/body logging** modes across frameworks and SDKs. Enabling them can dump outbound headers, JWTs, request bodies, and upstream responses. In production, instrument around **operation name, upstream status, retry count, `elapsedMs`, and sanitized exception class**, leaving full wire dumps off.

## 11. Exceptions, stack traces, and error reporting

Stack traces reveal call paths, yet **`exception.getMessage` and custom exception fields** frequently embed user input, URLs, SQL parameters, usernames, filesystem paths, or partner responses.

### What not to do

~~~java
// DO NOT USE: exception messages can carry sensitive data.
logger.error("Failed user update: " + exception.getMessage());
logger.error("Request {} failed: {}", request, exception.toString());
~~~

### Safer event record

~~~json
{
  "event": "address_update_failed",
  "errorClass": "UpstreamDependencyTimeout",
  "reasonCode": "CARRIER_GATEWAY_TIMEOUT",
  "operation": "UPDATE_DELIVERY_ADDRESS",
  "routeTemplate": "/orders/{orderRef}/delivery-address",
  "correlationRef": "corr-opaque-25",
  "retryable": true
}
~~~

### How much stack trace is acceptable?

When stack traces are justified for an approved incident, evaluate **logger-specific behavior**: emit **reviewed exception classes and stack frames** to a narrowly scoped sink, avoiding arbitrary messages, cause chains, or suppressed exceptions carrying raw values. Many frameworks print the exception message on the first line of a stack trace; **never assume passing a `Throwable` automatically redacts sensitive text**.

### Error trackers

Error reporting SDKs can automatically attach **breadcrumbs, request context, local variables, user info, screenshots, or session replays**. Audit auto-capture settings and scrub **before transmission**, not solely via UI "hide field" toggles. When users submit bug reports, discourage pasting raw tokens or document photos into tickets whenever metadata suffices.

## 12. SQL, JDBC, and ORM bind-parameter logging

Developers sometimes enable SQL `DEBUG` to diagnose slow queries. There is a critical distinction between a **query template** and **bind parameter values**:

~~~sql
-- Parameterized query template reveals no phone number.
SELECT order_ref, delivery_status
FROM delivery_order
WHERE contact_ref = ? AND tenant_ref = ?;
~~~

If loggers print concrete values bound to placeholders, logs expose **contact identifiers, addresses, tokens, or entire JSON payloads**. ORMs may also log entity states or failed SQL statements alongside parameters depending on the library.

### Low-data performance observation

| Objective | Preferred approach |
| --- | --- |
| Detecting slow queries | Query fingerprint/template, `elapsedMs`, row counts/appropriate execution plans. |
| Tracking failed transactions | Error codes, SQL state/class, retry attempts, connection pool metrics. |
| Finding hot queries | Authorized query hash/template, counts, and latency histograms. |
| Debugging mapping/schema | Static schema metadata or synthetic test DBs, never live production values. |
| Investigating deadlocks | `transactionRef`, minimal lock/resource metadata, and restricted access. |

**ORM logger names vary across versions.** Hibernate 6, for instance, uses a different JDBC parameter-binding logger than Hibernate 5. Verify library versions and effective runtime configuration before enabling or blocking. Disabling `show_sql` alone is insufficient if drivers, proxies, or APMs still capture bound values.

## 13. Authentication, authorization, and security debugging

Security framework debug modes help troubleshoot authentication/authorization, yet can log **headers, session/cookie context, principals, claims, policy decisions, or request details**.

| Investigation need | Minimal information |
| --- | --- |
| Why an action hit `DENY` | `actorClass`, action, `resourceType`, `policyRef`, `reasonCode`, `correlationRef`. |
| Token rejected | Validation failure reason (`expired`/`invalid_audience`), never token strings. |
| Login failure rate | Counts per endpoint/time window, never passwords or MFA secrets. |
| Cross-tenant access | Trusted tenant-binding check outcome, without dumping either profile. |
| Permission drift | Effective role/policy revision, approved decision, and evidence. |
| Session invalidation | Opaque `sessionRef` and reason; never `Cookie`/`Set-Cookie`. |

### Security audits differ from `DEBUG`

A **`permission_changed`** event needs integrity and provenance; it must not vanish when `DEBUG` turns off. Even so, **audit actor/resource refs** can still link to individuals: enforce access limits, purpose limitation, retention, export controls, and appropriate correction handling.

### Preventing accidental global debug modes

Some frameworks carry dedicated debug flags separate from logger levels. Inspect **framework debug flags, verbose middleware modes, gateway body capture, and SDK policies**, not solely `root=INFO`. Test safe configurations using synthetic requests carrying unusable fake tokens and fake PII to confirm nothing reaches any sink.

## 14. Event buses, message consumers, and dead-letter queues

Async worker logging leaks easily because messages often hold **entire events or source records**; deserialization failures, retries, and DLQs spawn extra copies outside the main database.

| Source | Anti-pattern | Scope-reduced event |
| --- | --- | --- |
| Kafka/RabbitMQ listener | Log entire message on parse failure | `eventType`, `schemaVersion`, `errorCode`, `byteCount`. |
| Retry processor | Print payload on every attempt | `eventRef`, `retryAttempt`, `backoffMs`, `reasonCode`. |
| Dead-letter handler | Dump raw body to console for debugging | DLQ reference, producer, validation reason, `expiryRef`. |
| Batch importer | Log 20 failing records in full | `sourceFileRef`, `failedCount`, category counts, synthetic test sample. |
| CDC consumer | Log before/after row images | `tableRef`, `operationType`, `sourceRevision`, lag. |
| Scheduler | Log entire config containing credentials | `jobRef`, `configVersion`, state, sanitized error code. |

### Distinguishing minimal payloads from remediation needs

To learn why an event failed validation, teams usually only need **schema version, required field paths (without values), `reasonCode`, producer version, and `eventRef`**. When inspecting an actual sensitive event is genuinely required, use **an authorized source store with restricted investigative access**, never copying raw payloads into shared logs.

### Copies spawned by retries

A single message can be logged across producer, broker, consumer, DLQ, and reprocessor. After source correction or deletion, these downstream locations may retain raw copies with mismatched TTLs. **Debug logging controls must inventory queue payload capture and DLQs**, not just final application log lines.

## 15. SDKs, third-party libraries, and autonomous telemetry

An application can maintain clean custom loggers yet leak data via **dependency instrumentation**, such as HTTP body loggers, analytics SDKs, client error trackers, database proxies, APM agents, session replay, or cloud diagnostic tools.

### SDK integration checklist

1. Does the SDK **auto-capture user IDs, IPs, headers, query strings, bodies, screenshots, or breadcrumbs**?
2. Are **verbose/debug/wire logging** flags checked across runtimes, environments, and workers?
3. Does sanitization occur **before the SDK builds/sends payloads**, or only in dashboard rendering?
4. Which **regions, vendors, subprocessors, or accounts** receive the data?
5. Can **individual fields/capture modes be disabled**, not merely an all-or-nothing kill switch?
6. What are the default **sampling, log buffering, retry/spool settings**, and spool retention?
7. On SDK failure, does an error handler dump raw data "so errors aren't lost"?
8. Which exact SDK/config version is deployed, and has it passed synthetic canary checks?
9. Do deletion/correction/retention workflows cover vendor-held copies?
10. Who is authorized to enable remote diagnostics, with what approval and expiration?

### Do not trust "redacted in dashboard"

A dashboard showing `****` does not prove **agents, vendor ingest stores, DLQs, archives, or exports** never received plaintext. Verify **actual transport paths and exact redaction timing**. If a vendor lacks reliable pre-ingest filtering, do not emit those source fields to the vendor.

## 16. AI, LLM, and RAG debug traces

AI applications expand the logging surface: **system/user prompts, chat history, retrieved chunks, tool arguments/results, image attachments, audio transcripts, structured outputs, evaluation examples, and model-provider responses**.

| Data | Why sensitive | Replacement log |
| --- | --- | --- |
| User prompt | May contain PII, trade secrets, third-party data | `promptTemplateRef`, `lengthBucket`, `contentCategory`. |
| System instructions | May hold internal policies or misconfigured secrets | Template version/hash, never full text. |
| Tool input | Contains order/customer/credential lookup params | `toolName`, action, `resultCode`, approved `resourceRef`. |
| Retrieved context | RAG documents carry ACLs and labels | `documentRef` count, `retrievalStatus`, coverage; no raw chunks. |
| Model response | May echo sensitive prompt/retrieved text | Format validity, outcome enum, token usage. |
| Images/audio/video | Identifying content in pixels/audio | `mediaType`, size, processing status, opaque ref. |
| Embedding/vector logs | Can link user data or leak attributes | `indexRef`, query class, latency, hit count. |
| Agent execution traces | Multi-step tool outputs and secret-bearing faults | Step type, action decision, sanitized `failureRef`. |

### Example log for an AI call

~~~json
{
  "event": "assistant_request_completed",
  "workflowRef": "ORDER_STATUS_SUMMARY",
  "promptTemplateRef": "order-status-template@3",
  "providerClass": "APPROVED_MODEL_PROVIDER",
  "toolInvocationCount": 2,
  "retrievedDocumentCount": 1,
  "inputTokenCount": 230,
  "outputTokenCount": 68,
  "formatValidation": "PASS",
  "resultCode": "COMPLETED",
  "correlationRef": "ai-corr-opaque-17"
}
~~~

Never log raw prompts, tool arguments, retrieved text, or model outputs merely to count tokens. If content quality evaluation is needed, build a dedicated **evaluation dataset with scoped purpose, recipients, and retention** rather than quietly repurposing production debug traces for training or analytics.

### Prompt injection and log contamination

User inputs and retrieved documents are **untrusted data**. Writing them verbatim into logs introduces newlines, control characters, malformed JSON, or spoofed `ERROR` prefixes that break log parsers or mislead analysts. Log event builders must enforce **field allowlists, encoder escaping, and length limits**, never concatenating raw text into log lines.

## 17. Spring Boot: controlled default log-level configuration

In Spring Boot, logging levels can be configured per **package or logger name**. The YAML below is **illustrative guidance**, not a complete policy across all Spring Boot, Logback, and Hibernate versions:

~~~yaml
logging:
  level:
    root: INFO
    com.example.delivery: INFO
    org.springframework.security: WARN
    org.springframework.web: INFO
    org.hibernate.SQL: WARN
    org.hibernate.orm.jdbc.bind: OFF
    org.springframework.web.filter.CommonsRequestLoggingFilter: OFF

# Example avoiding public exposure of loggers actuator over HTTP management surface.
# If dynamic level changes are permitted, enforce dedicated auth and TTL controls.
management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

### Reading this configuration accurately

- **Root `INFO`** prevents blanket `DEBUG` noise, yet does not stop an `INFO` logger from printing raw payloads.
- **Hibernate SQL/bind loggers** depend on ORM version; verify effectiveness alongside database drivers and proxies.
- **`CommonsRequestLoggingFilter`** is only one potential payload-logging path and may not even be registered; other filters can still capture data.
- **Actuator `loggers` endpoint** enables runtime level changes; limiting web exposure to `health,info` narrows HTTP attack surface, though other management interfaces must still be locked down independently.
- **Security logger at `WARN`** does not guarantee Spring Security debug mode or custom auth filters are off; inspect those configurations separately.

**Never turn on `DEBUG` across an entire large package just to trace one failing method.** Instead, emit **reviewed, safe debug events** under a dedicated logger and time-box that logger.

### Development vs. production environments

Development can use synthetic data for deeper tracing, but **never carry verbose debug defaults into staging environments holding production clones**. Safe logging depends on **the sensitivity of actual data present**, not the environment's name. CI artifacts, console output, and test failure reports may also land on third-party providers.

## 18. Logback: appenders and logger names requiring review

Illustrative logical Logback configuration for production:

~~~xml
<!-- logback-spring.xml: minimal example; review actual encoders and sinks -->
<configuration>
    <springProfile name="prod">
        <appender name="SAFE_STDOUT" class="ch.qos.logback.core.ConsoleAppender">
            <encoder>
                <pattern>%d{ISO8601} %-5level %logger{36} - %msg%n</pattern>
            </encoder>
        </appender>

        <logger name="org.hibernate.SQL" level="WARN"/>
        <logger name="org.hibernate.orm.jdbc.bind" level="OFF"/>
        <logger name="org.springframework.security" level="WARN"/>
        <logger name="com.example.delivery.safe-debug" level="INFO"/>

        <root level="INFO">
            <appender-ref ref="SAFE_STDOUT"/>
        </root>
    </springProfile>
</configuration>
~~~

**Important:** the pattern above **does not redact `%msg` contents**. It illustrates logger/appender wiring only and must pair with allowlisted event builders. Use JSON/structured encoders appropriately, without dumping entire MDC maps or unreviewed exception payloads. Verify Spring Profile, XML parser, classpath, and logging backend compatibility for your running versions.

### Logger hierarchy and additivity

Effective levels inherit from parent/root loggers. Appender additivity and routing can also copy a single event to **multiple sinks**, one of which may lack proper retention or ACLs. Whenever changing `DEBUG` states, verify **effective logger levels, appender fan-out, encoder formatting, and collector destinations**.

### Never embed secrets in config

Never place observability vendor API tokens inside Logback XML or printable logging contexts. Use proper secret management, and ensure config-dump endpoints never print secret values.

## 19. Java: structured safe event builder

One strong safeguard is **withholding raw request/entity logging APIs** from ordinary code paths and accepting only type-checked, length-bounded fields.

~~~java
package com.example.delivery.observability;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class DeliveryDebugEvents {
    private static final Logger LOG =
        LoggerFactory.getLogger("com.example.delivery.safe-debug");

    public enum ReasonCode {
        CARRIER_TIMEOUT,
        UPSTREAM_UNAVAILABLE,
        RETRY_BUDGET_EXHAUSTED
    }

    private DeliveryDebugEvents() {}

    public static void carrierFailure(
        ReasonCode reasonCode,
        int attempt,
        long elapsedMillis,
        String trustedCorrelationRef
    ) {
        if (!LOG.isDebugEnabled()) {
            return;
        }

        // Accepts only system-generated trusted IDs; never pass raw user input.
        String ref = boundedOpaqueReference(trustedCorrelationRef);
        int safeAttempt = Math.max(0, Math.min(attempt, 100));
        long safeDuration = Math.max(0L, Math.min(elapsedMillis, 3_600_000L));

        LOG.debug(
            "event=carrier_call_failed reason={} attempt={} elapsedMs={} correlationRef={}",
            reasonCode.name(), safeAttempt, safeDuration, ref
        );
    }

    private static String boundedOpaqueReference(String value) {
        if (value == null || !value.matches("[A-Za-z0-9_-]{1,64}")) {
            return "unavailable";
        }
        return value;
    }
}
~~~

### Why this design beats whole-object logging

The **`ReasonCode` enum** blocks arbitrary exception messages, **bounded integers/lengths** prevent unexpected payloads, and a **dedicated logger** enables scoped activation. However, regex checks on `correlationRef` **do not turn a client-chosen ID into a trusted ID**: references must be generated or validated by an authoritative layer. In production, use versioned structured event schemas/encoders rather than relying purely on text parsing.

### What to avoid in Java

Never pass DTOs, entities, `HttpServletRequest`/`Response`, JWTs, `Authorization` headers, `byte[]` payloads, `Throwable` objects with unreviewed messages, or evolving structures directly to `LOG.debug`. **Never stringify full objects with `toString` in helpers** assuming downstream regexes will scrub everything safely.

## 20. Java: catching errors and logging metadata instead of exception messages

A service can translate failures into **`reasonCode` and `correlationRef`** before emitting telemetry. Example:

~~~java
package com.example.delivery;

import com.example.delivery.observability.DeliveryDebugEvents;
import com.example.delivery.observability.DeliveryDebugEvents.ReasonCode;

public final class CarrierCallHandler {
    public void onCarrierTimeout(String trustedCorrelationRef,
                                 int retryAttempt,
                                 long elapsedMillis) {
        DeliveryDebugEvents.carrierFailure(
            ReasonCode.CARRIER_TIMEOUT,
            retryAttempt,
            elapsedMillis,
            trustedCorrelationRef
        );

        // Caller-facing response/exception is normalized in a dedicated layer.
        // Never log raw upstream requests/responses or user addresses.
    }
}
~~~

### When stack frames are needed

You may emit **reviewed exception classes, `reasonCode`, and stack frame symbols** into a tightly restricted sink. Understand exactly how your logging framework formats `Throwable`, cause chains, and messages, because logging a `Throwable` typically outputs **`getMessage()`** as well. Never stringify stack traces manually and upload them to vendors lacking verified privacy and retention controls.

### What unit tests must prove

Unit tests can verify a builder passes only `ReasonCode`/attempt/duration/reference to the logger. **Testing only the source builder is not enough**: integration tests must cover appenders, encoders, collectors, tracing SDKs, and exported logs using synthetic data.

## 21. Redaction, masking, and tokenization in logs

Each layer of log content protection has distinct strengths and limits:

| Technique | What it achieves | Limitations |
| --- | --- | --- |
| **Omit field** | Never emits the value at the producer | Best when unneeded; must still audit other logging paths. |
| **Strict allowlist** | Governs exactly which keys emit | Schema requires review on every change. |
| **Constant masking** | Replaces values with `[REDACTED]` or booleans | Must run before emission; nested fields easily missed. |
| **Partial masking** | Keeps select characters for support | May still allow re-identification; needs clear purpose/policy. |
| **Tokenization** | Emits opaque tokens instead of plaintext | Lookup vault remains sensitive and needs access control. |
| **One-way hashing** | Avoids storing direct inputs | Low-entropy phones/emails remain guessable; stable hashes permit linkage. |
| **Pattern scrubber** | Backstop for clearly formatted secrets/PII | False negatives/positives on diverse unstructured text. |
| **Classification-aware routing** | Selects sinks, ACLs, and retention by label | Cannot fix events already emitted raw to another sink. |

### Order of precedence

1. **Do not emit fields unless needed.**
2. **Allowlist projection + typed events** at the producer.
3. **Minimize precision, restrict IDs**, and mask/tokenize when legitimately required.
4. **Encoder/collector scrubbing** only as defense-in-depth.
5. **Sink labels, IAM, and retention** aligned with residual data sensitivity.

If an operations team proposes "enabling full request logging and running a regex to strip all phone numbers," treat it as a **weak design**: sensitive values can evade patterns, arrive encoded, fragment across fields, sit inside attachments, or use unexpected formats.

## 22. Dynamic logging: enabling temporary `DEBUG` without opening payload capture

Some incidents require temporarily raising verbosity without restarting services. **Dynamic debug logging** is safe only when governed like a privilege escalation that expands data exposure.

### Minimum requirements for an activation

- Valid **`incidentRef` or `taskRef`** stating the specific diagnostic question.
- Identified **requestor, approver, and executor** with clear accountability.
- **Allowlisted service/environment/cluster/pod or logger names**; never system-wide root overrides.
- Stated **purpose and data categories**, tied to approved event schemas.
- Policy-bounded **start/end timestamps (TTL)** with automatic reversion.
- **Effective configuration verification** after activation and after expiration.
- **Data budget:** event rate/count limits, size caps, and sampling ceilings as needed.
- **Approved sink allowlist + reader access controls** for emitted logs.
- **Explicit denials** for request/response body capture, SQL bind values, secrets, and forbidden loggers.
- **Audit metadata** covering request, approval, activation, runtime changes, and expiry.

### How narrow should scope be?

Prefer **specific loggers engineered for safe `DEBUG` events** within one service, worker, or operation. When filtering by tenant or `requestRef`, evaluate whether **emitting identifiers into logs is necessary or opaque `correlationRef` suffices**, ensuring debugging never becomes unapproved user surveillance.

### Illustrative time bounds

A workflow might specify an **illustrative 15-minute window** per activation—neither a legal standard nor universally optimal. Complex incidents requiring extension must trigger **fresh review and time-bounded reapproval**, never leaving `DEBUG` on indefinitely because someone forgot to close a ticket.

## 23. State machine for dynamic debug activation

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> POLICY_CHECK
    POLICY_CHECK --> REJECTED: Unknown scope / forbidden logger
    POLICY_CHECK --> APPROVAL_PENDING: Eligible
    APPROVAL_PENDING --> APPROVED: Authorized approval
    APPROVAL_PENDING --> REJECTED: Not justified
    APPROVED --> ACTIVATING
    ACTIVATING --> ACTIVE: Effective state verified
    ACTIVATING --> FAILED_SAFE: Cannot enforce policy
    ACTIVE --> REVERTING: TTL expires
    ACTIVE --> REVERTING: Manual revoke / incident closed
    ACTIVE --> FAILED_SAFE: Drift / unsafe output detected
    REVERTING --> BASELINE_VERIFIED: All targets checked
    REVERTING --> FAILED_SAFE: Revert incomplete
    FAILED_SAFE --> BASELINE_VERIFIED: Safe configuration restored
    BASELINE_VERIFIED --> CLOSED
    REJECTED --> [*]
    CLOSED --> [*]
~~~

**`ACTIVE` only grants approved verbosity within controlled bounds**—never secret dumping. Partial pod failures must never report cluster-wide success. If auto-revert fails, **raise alerts, prioritize baseline restoration, and record `PARTIAL` status**.

### Race conditions to address

- **Service restart mid-activation:** does configuration revert to baseline or retain `DEBUG`?
- **Concurrent overlapping activations on the same logger:** how are precedence and expiry resolved?
- **Cluster autoscaling:** do new pods inherit out-of-scope `DEBUG` settings?
- **Control-plane disconnect:** do local leases/timers still expire when offline?
- **Rollback/redeploy:** could an older deployment manifest re-enable hazardous loggers?
- **Sink changes during active debug:** could elevated logs route to an unapproved destination?

Never build TTL enforcement around a **timer in an approver's browser dashboard**. Enforce leases in a trusted control plane or local agent capable of deterministic baseline reversion even when disconnected.

## 24. Policy-as-data: debug logging enabled only within approved scope

The YAML below is an **illustrative policy design model**, not drop-in configuration for Spring Boot, Logback, or an observability vendor. Map each rule explicitly to verified control planes, application event builders, and sink policies.

~~~yaml
debugLoggingControlPolicy:
  policyId: PRODUCTION_DEBUG_LOGGING_BASELINE
  version: "3.0"
  approvalState: APPROVED
  ownerRole: platform_observability_owner
  securityReviewerRole: application_security
  privacyReviewerRole: data_protection_governance
  dataLabelRegistryRef: APPROVED_DATA_CLASSIFICATION

  baseline:
    rootLevel: INFO
    blockRawRequestResponseBodies: true
    blockSecretsAndSessionCredentials: true
    blockUnapprovedSqlBindValues: true
    blockRawAiPromptsAndRetrievedDocuments: true
    blockUnboundedObjectSerialization: true
    allowStructuredEventsOnly: true
    requireMetadataOnlyForUnknownEventSchemas: true

  allowedDebugLoggers:
    - loggerRef: DELIVERY_SAFE_DEBUG
      loggerName: com.example.delivery.safe-debug
      allowedEventSchemaRefs:
        - CARRIER_CALL_FAILED@2
        - DELIVERY_STATE_DIAGNOSTIC@1
      permittedFields:
        - event
        - reasonCode
        - retryAttempt
        - elapsedMs
        - trustedCorrelationRef
      prohibitedFields:
        - requestBody
        - responseBody
        - customerProfile
        - deliveryAddress
        - authorization
        - cookie
        - sqlBoundValues
        - rawPrompt

  forbiddenLoggerPatterns:
    - ROOT_ALL_DEBUG
    - UNSCOPED_HTTP_WIRE_BODY
    - ORM_BIND_PARAMETER_VALUES
    - RAW_SECURITY_CONTEXT
    - FULL_AI_PAYLOAD_CAPTURE

  activation:
    requireIncidentOrTaskRef: true
    requirePurposeAndExpectedDiagnosticValue: true
    requireAuthenticationAndTwoRoleReviewForHighRiskScope: true
    requireExactServiceAndEnvironment: true
    requireAllowlistedLoggerNames: true
    prohibitWildcardRootOverride: true
    requireFiniteTtl: true
    exampleMaxTtlMinutes: 15
    requireFreshApprovalForExtension: true
    requireEventRateAndSizeBudget: true
    requireApprovedSinkRef: true
    requireReaderAccessPolicyRef: true
    requireEffectiveStateVerification: true
    revertToBaselineOnExpiry: true
    revertToBaselineOnPolicyError: true
    auditActivationAndReversion: true

  runtime:
    doNotEnableRawPayloadCapture: true
    requireVersionedConfigRevision: true
    rejectStaleOrUnsignedControlRequests: true
    checkNewPodsAndRestarts: true
    detectLoggerDriftAcrossInstances: true
    detectUnexpectedAppenderFanout: true
    stopEmissionOnSensitiveDataCanary: true

  pipeline:
    projectionAtSourceRequired: true
    optionalSecondaryScrubbing: true
    prohibitRawSpoolBeforeSanitization: true
    approvedSinkRegistryRef: OBSERVABILITY_SINKS
    requireRegionalAndVendorReview: true
    requireTenantAndIncidentScopedReadAccess: true
    requireLineageForExportsAndArchives: true

  lifecycle:
    debugEventRetentionPolicyRef: SHORT_LIVED_DEBUG_EVENTS
    auditEventRetentionPolicyRef: SECURITY_AUDIT_EVENTS
    incidentHoldRegistryRef: APPROVED_SCOPED_HOLDS
    requireDeletionAndCopyReview: true
    prohibitInfiniteRetentionByDebugReason: true

  reviewTriggers:
    - new_logger_or_event_field
    - spring_or_logging_library_upgrade
    - new_sdk_agent_collector_or_vendor
    - new_tenant_or_region_routing
    - logback_appender_or_encoder_change
    - incident_involving_sensitive_log_content
    - new_ai_prompt_or_sql_instrumentation
    - change_in_retention_or_classification
~~~

### Interpreting policy fields accurately

**`exampleMaxTtlMinutes: 15`** is an illustrative ceiling, not a universal recommendation. **`allowedDebugLoggers`** refers to loggers whose **event schemas have been reviewed**—not carte blanche for any new method in that package to dump raw data. **`forbiddenLoggerPatterns`** represents logical categories requiring explicit mapping to concrete library/logger names, not magic string matching.

**A YAML file does not guarantee runtime enforcement.** Test live service instances, Logback, appenders, SDKs, collectors, HTTP management endpoints, and log stores to rule out bypass paths.

## 25. JSON example: scoped, time-boxed debug activation request

~~~json
{
  "activationRef": "debug-act-opaque-73",
  "incidentRef": "incident-opaque-204",
  "purposeRef": "DIAGNOSE_CARRIER_TIMEOUT",
  "environment": "production",
  "serviceRef": "delivery-service",
  "deploymentRef": "delivery-deploy-42",
  "loggerAllowlist": [
    "com.example.delivery.safe-debug"
  ],
  "requestedLevel": "DEBUG",
  "allowedEventSchemaRefs": [
    "CARRIER_CALL_FAILED@2"
  ],
  "targetSelectorRef": "delivery-instance-group-2",
  "approvedSinkRef": "restricted-incident-logs",
  "readerAccessPolicyRef": "ONCALL_DIAGNOSTIC_READ",
  "captureRawRequestBody": false,
  "captureSqlBoundValues": false,
  "captureCredentials": false,
  "captureAiPrompt": false,
  "samplingMaxEventsPerMinute": 300,
  "requestedAt": "2026-11-30T08:00:00Z",
  "expiresAt": "2026-11-30T08:15:00Z",
  "approvalDecisionRef": "debug-approval-opaque-9",
  "policyRef": "PRODUCTION_DEBUG_LOGGING_BASELINE@3.0",
  "state": "APPROVED_NOT_ACTIVE"
}
~~~

### Attributes never trusted from the caller

**Requestor/approver identities, principal roles, tenant context, active policy version, time source, and effective target set** must come from authoritative registries. A JSON payload declaring `state="APPROVED"` does not grant approval. Once activated, the control plane must record verified runtime/collector metadata: **`effectiveLoggerLevel`, `targetInstances`, `revision`, and `verifiedAt`**.

### Closure verification metadata

~~~json
{
  "activationRef": "debug-act-opaque-73",
  "state": "BASELINE_VERIFIED",
  "revertedAt": "2026-11-30T08:15:00Z",
  "verifiedTargetCount": 4,
  "mismatchedTargetCount": 0,
  "effectiveLevel": "INFO",
  "policyRef": "PRODUCTION_DEBUG_LOGGING_BASELINE@3.0",
  "evidenceRef": "debug-reversion-evidence-13"
}
~~~

This is only an illustrative format. **If any target instance remains unverified**, never report `mismatchedTargetCount=0` or `BASELINE_VERIFIED` as fact; record `PARTIAL`/`REVIEW` with an owner and follow-up action.

## 26. Pseudocode: policy-driven debug approval and activation

~~~text
function requestDebugActivation(request, actor):
    assertAuthenticated(actor)
    assertAuthorized(actor, "REQUEST_DEBUG_ACTIVATION", request.serviceRef)

    policy = trustedPolicyRegistry.getApprovedActiveDebugPolicy()
    if policy is null:
        return DENY("NO_APPROVED_DEBUG_POLICY")

    incident = trustedIncidentRegistry.resolveActive(request.incidentRef)
    if incident is null or not incident.allowsPurpose(request.purposeRef):
        return DENY("UNVERIFIED_DIAGNOSTIC_PURPOSE")

    service = trustedServiceInventory.resolve(request.serviceRef)
    target = trustedDeploymentRegistry.resolveExactScope(
        service, request.targetSelectorRef
    )
    if target.unknown or target.outsideApprovedEnvironment:
        return DENY("TARGET_SCOPE_UNVERIFIED")

    loggerPlan = trustedLoggerCatalog.resolveAllowlistedLoggers(
        request.loggerAllowlist
    )
    if loggerPlan.isWildcardOrContainsRawPayloadSources:
        return DENY("UNSAFE_LOGGER_SCOPE")

    if not trustedEventSchemaRegistry.allEventsAreReviewed(
        loggerPlan, request.allowedEventSchemaRefs
    ):
        return DENY("UNREVIEWED_DEBUG_EVENT_SCHEMA")

    expiresAt = trustedClock.now() + min(
        request.requestedDuration,
        policy.maximumApprovedDuration
    )
    if not trustedApprovals.satisfyPolicy(
        actor, incident, target, loggerPlan, expiresAt
    ):
        return PENDING_APPROVAL("APPROVAL_REQUIRED")

    if not trustedSinkRegistry.isAllowed(
        request.approvedSinkRef, loggerPlan.outputClassification
    ):
        return DENY("DESTINATION_NOT_APPROVED")

    plan = trustedActivationPlan.createWithImmutableRevision(
        incident = incident,
        target = target,
        safeLoggers = loggerPlan,
        expiry = expiresAt,
        policy = policy,
        readerAccess = trustedAccessRegistry.approvedReaderPolicy(request)
    )
    return APPROVED_TIMEBOXED_PLAN(plan)
~~~

### Control boundary

The control plane governs **elevating verbosity for pre-reviewed safe events**—it cannot render a payload-dumping logger safe. If a logger package gains a method printing raw request bodies, schema/policy checks must block release or flag config drift before activation is allowed.

## 27. Pseudocode: applying configuration, auto-reversion, and runtime verification

~~~text
function activateApprovedDebug(planRef, executor):
    assertAuthorized(executor, "EXECUTE_DEBUG_ACTIVATION", planRef)
    plan = trustedPlanRegistry.loadUnexpiredApprovedPlan(planRef)
    if plan is null:
        return DENY("PLAN_NOT_APPROVED_OR_EXPIRED")

    assertCurrentPolicyAndTargetsMatch(plan)
    assertAppenderAndSinkRoutesAreStillApproved(plan)

    results = []
    for instance in trustedDeploymentRegistry.resolveLiveInstances(plan.target):
        response = trustedRuntimeController.setAllowedLoggerLevels(
            instance, plan.loggerNames, level = "DEBUG",
            lease = plan.expiresAt,
            policyRevision = plan.policyRevision
        )
        results.add(
            trustedRuntimeVerifier.checkExactLoggerAndSinkState(
                instance, response, plan
            )
        )

    trustedAudit.recordMetadataOnly(plan.reference, "ACTIVATION_ATTEMPT", results)
    if not allResultsPass(results):
        trustedRuntimeController.revertEveryReachableInstanceToBaseline(plan)
        return PARTIAL_OR_FAILED_SAFE("ACTIVATION_NOT_CONFIRMED")

    trustedLeaseAuthority.enableAuthoritativeExpiry(plan)
    return ACTIVE_WITH_EXACT_SCOPE_AND_EXPIRY(plan.reference)


function enforceDebugLeaseExpiry(planRef):
    plan = trustedPlanRegistry.load(planRef)
    if trustedClock.now() < plan.expiresAt and not plan.revoked:
        return NO_ACTION

    current = trustedDeploymentRegistry.resolveLiveInstances(plan.target)
    for instance in current:
        trustedRuntimeController.reconcileBaseline(
            instance,
            loggerNames = plan.loggerNames,
            policyRevision = trustedPolicyRegistry.currentRevision()
        )
    verification = trustedRuntimeVerifier.readActualLevelsAndSinkRoutes(current)

    if verification.allMatchesTrustedBaseline:
        trustedAudit.recordMetadataOnly(plan.reference, "BASELINE_VERIFIED")
        return CLOSED

    trustedAlerting.raiseHighPriority("DEBUG_REVERSION_INCOMPLETE", plan.reference)
    trustedRuntimeController.applyFailSafeConfiguration(current)
    return PARTIAL_FAILURE_WITH_REMEDIATION
~~~

### Control-plane resilience under failure

If connectivity to a pod drops, **never wait passively for an engineer to remember to turn it off**. Use **signed/authenticated leases, local expiration, and baseline reconciliation upon reconnect** anchored in the trusted config registry. Never rely solely on client-side timestamps; validate clock skew and configuration integrity.

### Multi-instance and version skew

A cluster running multiple service versions may carry **different logger names and event schemas**. Bind activation plans to deployment revisions; if a new version lacks the approved safe event, never substitute a wildcard logger. Record **`effectiveLevel`, `configRevision`, and sink destinations** per target.

## 28. Spring Boot Actuator `loggers`: a sensitive control surface

Certain Spring Boot Actuator setups expose a **`loggers`** endpoint capable of reading and mutating runtime log levels depending on version, exposure, and security settings. Left weakly protected, anyone reaching it could flip hazardous loggers to `DEBUG`/`TRACE`.

### Controls when runtime level changes are permitted

| Concern | Required control |
| --- | --- |
| **Endpoint exposure** | Never expose publicly; bind to management networks/interfaces with strong authentication. |
| **Authorization** | Separate log-mutation roles from health/metrics read roles; require approval policy. |
| **Logger allowlist** | Accept only approved logger names/levels; reject root wildcards. |
| **TTL** | Framework endpoints do not enforce business TTLs; implement external lease/revert logic. |
| **Runtime verification** | Verify effective levels across all pods after every mutation. |
| **Change audit** | Record requestor metadata, justification, scope, timestamps, and policy revision. |
| **Restart behavior** | Ensure reboots/redeploys never persist temporary `DEBUG` beyond approval. |
| **Emergency revoke** | Restore baselines rapidly and alert if any target fails to revert. |
| **Secret protection** | Never log credentials used to call management APIs. |

**"Only admins can access it" is not enough.** An infrastructure admin managing health endpoints may have zero authority to collect personal data via debug logs. Verbosity escalation must be governed by **data purpose and privacy impact**, not merely operational role.

### Prevent unapproved debug via environment variables or config drift

Environment variables, ConfigMaps, feature flags, and remote config stores can all become bypass paths if any service owner can set package-wide `DEBUG`. Enforce **CI validation, policy-as-code/policy-as-data, drift detection, and auditing** across every configuration channel.

## 29. Observability pipeline: minimizing data before egress

Once emitted, an event can traverse collector agents, batch exporters, processors, SIEMs, log stores, object archives, alert webhooks, and tickets. Each hop may **copy, transform, cache, sample, or forward to another account/vendor**.

### Path map

~~~mermaid
flowchart TD
    APP["Application safe event"] --> AGENT["Collector agent & local spool"]
    AGENT --> PROC["Processor allowlist, routing, scrubbing"]
    PROC --> INTERNAL["Restricted internal log store"]
    PROC --> SIEM["Security analysis sink"]
    PROC --> VENDOR["External observability vendor if approved"]
    INTERNAL --> UI["On-call dashboard"]
    INTERNAL --> EXPORT["Export / archive / incident evidence"]
    VENDOR --> BACKUP["Vendor retention / replicas / backups"]
    EXPORT --> LIFE["Copy lineage and disposition"]
    BACKUP --> LIFE
    POLICY["Classification, recipient and retention registry"] --> APP
    POLICY --> AGENT
    POLICY --> PROC
    POLICY --> INTERNAL
~~~

### Verification checkpoints

- **Agent local spool:** does it persist raw events before scrubbing? What happens when disk fills?
- **Collector processors:** in what order do filtering, sampling, redaction, and routing run; does an error branch dump originals?
- **Exporter retries:** how long do messages sit in internal queues, and can they carry sensitive fields?
- **Sink routing:** could any log stream reach an unapproved vendor or region?
- **Dashboards:** can saved searches, exports, or share links widen read permissions?
- **Alert webhooks:** do log bodies spill into email, chat, or ticketing outside controlled boundaries?
- **Archives/backups:** do secondary copies retain debug data past the diagnostic purpose?
- **Deletion/correction:** can excess copies be traced if sensitive exposure occurs?

### Processor error handling

When a parser encounters an unrecognized field, never emit a **`raw_error_payload`** containing the full event to a DLQ. Log **`eventRef`, `schemaVersion`, `reasonCode`, and counts**. Events that cannot be safely processed should be **dropped or metadata-quarantined per policy**, never failed open to a public sink.

## 30. Multi-tenant, multi-region, and log reader permissions

Debug logs are frequently shared across teams and tenants on centralized platforms. Define **who may query which metadata, in which region, and for what purpose**.

| Issue | Risk | Control |
| --- | --- | --- |
| **Shared log index** | Team A reads Tenant B events | Access scopes, index/namespace isolation, and query-time enforcement. |
| **Stable user identifiers** | Operators correlate behavior across services | Opaque time-limited references or aggregates when sufficient. |
| **Log query exports** | Bulk event downloads to personal laptops | Action-specific authorization, export approval, and audit logging. |
| **Vendor subprocessors** | Data forwarded to unapproved recipients | Contracts, data categories, regions, retention, onward-sharing reviews. |
| **Cross-region routing** | Traces/logs leave authorized geography | Residency-aware routing and reconciliation. |
| **Privileged support accounts** | Broad multi-tenant read privileges | Just-in-time case-scoped access, reviews, and monitoring. |
| **Alert/incident copies** | Raw events pasted into tickets/chats | Metadata-only incident references and limited details. |

**Permission to view health metrics does not grant permission to read logs carrying `actorRef`**; permission to investigate one incident does not authorize querying every customer across years. Enforce **purpose-limited access and audited log queries/exports**, never granting blanket `READ_ALL_LOGS` to every developer.

### Separating debug logs from security audits

Security audits need different retention, integrity guarantees, and readers than debug logs. Do not merge everything into a single bucket at the longest retention just for "simplicity." Even on shared physical storage, enforce verified **logical isolation, field policies, TTLs, and authorization** per record class.

## 31. Retention, backups, deletion, and limits on personal data in logs

**Debug activation TTL** and **log retention TTL** are distinct concepts. Disabling `DEBUG` after 15 minutes does not erase logs already emitted, nor does it purge copies forwarded to SIEMs or vendors.

| Asset | Retention to define | Risk if unmanaged |
| --- | --- | --- |
| **Operational debug events** | Per approved purpose, incident, and record class | Linkable metadata retained for years unnecessarily. |
| **Security audits** | Per dedicated obligations, purpose, and policy | Accidentally purged during debug log cleanup. |
| **Agent local spools** | Short cap with retry bounds and cleanup | Raw or sanitized events linger on node disks. |
| **Collector queues/DLQs** | TTL and error/reroute policy | Failed events outlive primary sink retention. |
| **Search indexes/log stores** | Driven by category, label, owner, and triggers | Overbroad search and bulk export exposure. |
| **Saved dashboards/search results** | Scope and TTL for snapshots/query caches | Shadow copies outliving source TTL. |
| **Incident tickets/attachments** | Necessary evidence under separate ACL/hold | PII log dumps left inside support systems. |
| **Log backups/archives** | Backup retention/holds and restore suppression | Disposed primary-sink data resurrected on restore. |
| **Vendor observability copies** | Contracts, actual deletion scope, and attestation | Retained after source TTL expires. |
| **Developer local exports** | Restricted or prohibited unless justified | Raw logs outside inventory and monitoring. |

### Explicit retention triggers

Debug events might count down from **emission time**, incident artifacts from **policy-defined incident closure**, and audit evidence under separate rules. Never let dashboard reads or copy actions reset retention indefinitely. Never apply one universal statutory period across all data and jurisdictions.

### Legal holds

When logs fall under a **valid scoped hold**, disposal is suspended; verify authority, scope, duration/review triggers, and access controls. **A hold never authorizes repurposing held logs for routine debugging or analytics**, nor can an arbitrary hold flag keep every log forever.

### Handling deletion and correction requests

Data owners must assess whether **opaque IDs, free text, or accidentally logged payloads** link to the requester and what obligations apply. Existing logs may require **verified redaction, restricted access, expiration, copy-lineage processing, vendor coordination, or restore-time deletion reconciliation** within platform capabilities. Never claim full deletion solely from clearing one primary index.

## 32. Runbook when `DEBUG` accidentally logs PII or secrets

Sensitive data appearing in logs is a **data security incident**, not merely a log-level mistake. Prioritize halting propagation before collecting minimal evidence, avoiding new copies during investigation.

### Response steps

1. **Rapid triage:** confirm event schema, logger/SDK, sensitive data categories, log window, environment, `policyRef`, and confidence; never paste raw secrets into tickets.
2. **Stop the source:** revert loggers to baseline, disable raw payload capture in filters/clients/agents, block config-drift re-enablement, and verify every instance.
3. **Contain sinks:** restrict read/export access on SIEM/log stores, pause alert forwarding, revoke public/signed links if present, and inspect local spools.
4. **Inventory copies:** primary stores, secondary indexes, collector queues, archives, backups, error trackers, vendors, dashboard exports, incident attachments, and local downloads.
5. **Assess exposure:** check who had read access, evidence of reads/exports/downloads, duration, and scope; distinguish exposed-at-rest from confirmed retrieval, without treating absent access logs as proof of non-access.
6. **Handle secrets:** if potentially usable credentials were logged, coordinate with owners to evaluate revocation/rotation; deleting logs alone does not un-expose leaked secrets.
7. **Scope affected subjects/record classes:** evaluate impact and notification obligations under applicable regulatory context without inventing arbitrary deadlines.
8. **Remediate copies:** dispose, redact, or restrict where eligible while respecting valid holds and evidence-preservation scopes—never blindly wipe forensic records.
9. **Verify:** run synthetic replay confirming no further raw capture, validate tightened IAM, and record vendor/copy disposition status/evidence.
10. **Post-incident:** harden event builders, policy registries, SDK defaults, CI gates, auto-reversion, and reviewer checklists with owners, actions, and due dates.

### Be precise about evidence limits

If dashboard access was revoked while archives remain untouched, record **`ACCESS_RESTRICTED / ARCHIVE_PENDING_REVIEW`**, never **`ALL_COPIES_PHYSICALLY_DELETED`**. Vendors may supply **contractual retention/deletion attestations**; record the exact evidence type rather than guessing storage-block erasure.

### Controlled investigation

Responders may preserve minimal evidence under valid obligations/holds, keeping **formal forensic evidence** strictly isolated from routine debug logs. Never reuse secret-bearing captures as test fixtures or AI evaluation sets.

## 33. Metrics and monitoring for debug logging control

| Metric | Meaning | Practical alert signal |
| --- | --- | --- |
| **Unapproved `DEBUG`/`TRACE` instances** | Pods/processes above planned log level | Config drift or activation bypass. |
| **Active debug leases** | Live activations by service/scope | Overly numerous or overly broad activations. |
| **Expired leases unreverted** | Past TTL yet still emitting `DEBUG` | Auto-revert or agent failure. |
| **Activation verification coverage** | Share of targets verified post-change | Unreachable or unchecked pods. |
| **Forbidden logger enable attempts** | Attempts to enable HTTP wire, SQL bind, or root wildcards | Misconfiguration or misuse. |
| **Raw sensitive content detections** | Synthetic canary/PII scans hitting disallowed text | Event builder or SDK bypass. |
| **Unknown event field rate** | Log schemas emitting unreviewed keys | New code or SDK drift. |
| **Log event size and rate** | Bytes/min and sampling budget usage | Unusual debug spikes, DoS, or volume surge. |
| **Unexpected sink/region fan-out** | Events reaching unallowlisted destinations | Collector routing or vendor misconfig. |
| **Log reader privilege coverage** | Readers backed by owner/purpose/TTL | Broad `READ_ALL_LOGS` roles. |
| **Log exports/downloads** | Export volume by incident and principal | Shadow copies escaping to laptops. |
| **Audit separation effectiveness** | Critical audits intact while debug is `OFF` | Tightened debug mistakenly silenced audits. |
| **Retention policy coverage** | Events, queues, archives mapped to triggers | Orphaned log copies. |
| **Expired sensitive logs awaiting disposal** | Past-TTL events still stored | Cleanup stall or unclear hold exceptions. |
| **Vendor deletion evidence backlog** | Vendor copies lacking verified outcomes | Contract/lifecycle execution gap. |
| **Incident MTTC for logging leaks** | Time to contain exposure after detection | Slow triage or rollback. |
| **Synthetic leakage test pass rate** | Share of CI/E2E checks passing canary scans | Logging regressions. |
| **High-cardinality trace/metric attributes** | Labels holding unique per-entity values | User/email/order IDs placed in labels. |

### Avoid perverse KPIs

Rewarding "more logs for faster triage" incentivizes raw payload dumping. Zero PII alerts also proves nothing if detectors are weak or skip agent spools and vendors. Measure **incident resolution with minimal data**, **effective policy coverage**, **privacy leakage rate over test corpora**, and **time to restore baseline**.

### Do not turn metrics into a new PII surface

Prometheus/OpenTelemetry labels hit **high cardinality** when populated with per-request `customerRef`, email, or `requestId`. That inflates cost, increases user linkability, and complicates deletion. Stick to **route templates, service names, status classes, and dependency types**, confining identity-level forensic correlation to properly authorized, time-bound paths.

## 34. End-to-end test matrix

| Scenario | Expected outcome |
| --- | --- |
| Default root `INFO` in production | Unplanned `DEBUG`/`TRACE` suppressed; essential audits still emit. |
| Request carries synthetic `Authorization` and `Cookie` | Values absent across app, access, collector, and vendor logs. |
| Request body holds synthetic IDs/addresses | Zero raw body logged across `INFO`, `DEBUG`, or error paths. |
| Upstream response holds synthetic PII | Only `reasonCode`, status, and `elapsedMs` logged. |
| User sends query string with fake token | Full URL never reaches sinks; safe `routeTemplate` emitted. |
| Validation fails on unknown field | Raw payload and unknown value omitted from error logs. |
| Client supplies `correlationRef` with newlines | Normalized/rejected; zero log injection. |
| Sensitive field added to DTO | Event allowlist does not auto-serialize new field. |
| `Exception.getMessage` contains synthetic secret | Structured event/error handling suppresses raw message. |
| App emits safe events while gateway logs full URI | Integration tests catch the bypass path. |
| Hibernate SQL logger verbosity raised | Bind values remain blocked; SQL templates only if approved. |
| JDBC proxy/APM captures params automatically | Detected and disabled/scrubbed at source or pre-ingest. |
| Security debug flag accidentally enabled | CI/config gate detects and blocks production deploy. |
| Anonymous call to Spring Actuator `loggers` | Request hit `DENY`; levels unchanged. |
| Principal holds `health` read but not `loggers` write | Cannot enable `DEBUG` or `TRACE`. |
| Activation missing `incidentRef`/purpose | `REJECTED`; zero runtime mutation. |
| Root wildcard activation attempt | `DENY` even for metrics-reading developers. |
| Activation for allowlisted/approved logger | Enabled within exact scope; decision metadata logged. |
| Activation attempts HTTP wire/body logger | `DENY` or restricted per policy; zero raw bodies. |
| TTL expires under healthy service | All targets revert to baseline with verification evidence. |
| TTL expires while control plane disconnected | Fail-safe lease expires; alert/reconciliation on reconnect. |
| Pod restarts mid-activation | Restarted pod honors scope/expiry; never sticks on `DEBUG`. |
| Pod autoscales after activation | New pods stay safe outside authorized target set. |
| Two overlapping plans with different TTLs | Precedence holds; expiration leaves no stale elevated level. |
| Approved plan has logger list tampered | Signature/revision mismatch hits `DENY`. |
| Logback appender additivity duplicates output | Tests detect unauthorized secondary sink/copy. |
| Collector parser error | Original raw event not dumped into DLQ. |
| Agent buffer full or retrying | Does not bypass redaction or leak raw disk spool. |
| AI prompt/tool response holds fake secret | Prompt/tool contents excluded from traces and vendor logs. |
| Kafka consumer retry carries fake payload | Emits `eventRef`/retry reason, not message body. |
| Client error tracker auto-captures screenshot | Privacy settings/tests block sensitive capture. |
| Trace baggage carries fake email | Stripped before cross-service or vendor propagation. |
| Tenant A holds log query access | Cannot query Tenant B events outside scope. |
| Vendor route shifts to unapproved region | Blocked/flagged for review with audit evidence. |
| User exports logs to CSV | Requires authorization, purpose, audit, and copy lifecycle. |
| `DEBUG` disabled post-incident | Activation/reversion audits retained under audit policy. |
| Deletion/correction request arrives | Logs, exports, backups, and copies evaluated by record class. |
| Scoped legal hold covers log set | Protected from improper deletion; blocked from out-of-purpose use. |
| Synthetic secret detected in logs | Fires containment, sink/copy inventory, and remediation workflow. |

### Three-layer testing strategy

**Unit:** event builders, enum reason codes, field allowlists, bounded values, schema validators, and activation predicates. **Integration:** Spring/Logback/HTTP clients/ORMs, Actuator, SDKs, collectors, appenders, runtime level switches, TTLs, and exports. **End-to-end:** inject **unusable synthetic/canary payloads** through live workflows, scan **every inspectable sink and copy**, test unauthorized identities, and verify post-expiry baseline state.

**A passing unit test does not prove vendor ingestion is safe.** Test actual execution paths while documenting unobservable third-party limits as gaps rather than claiming 100% coverage.

## 35. Java test example for a safe event builder

The first verification step proves a builder emits only allowlisted fields. The example below uses **SLF4J + Logback test appenders** and depends on your concrete backend and test framework—never a replacement for gateway/collector E2E tests.

~~~java
package com.example.delivery.observability;

import ch.qos.logback.classic.Level;
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class DeliveryDebugEventsTest {
    @Test
    void safeDebugEventRejectsUntrustedLogValue() {
        Logger log = (Logger) LoggerFactory.getLogger(
            "com.example.delivery.safe-debug"
        );
        Level previousLevel = log.getLevel();
        ListAppender<ILoggingEvent> appender = new ListAppender<>();
        appender.start();
        log.addAppender(appender);

        try {
            log.setLevel(Level.DEBUG);
            String syntheticCanary = "TEST_SECRET_NEVER_LOG_123!";

            DeliveryDebugEvents.carrierFailure(
                DeliveryDebugEvents.ReasonCode.CARRIER_TIMEOUT,
                2,
                120L,
                syntheticCanary
            );

            String output = appender.list.stream()
                .map(ILoggingEvent::getFormattedMessage)
                .reduce("", (a, b) -> a + "\n" + b);

            assertTrue(output.contains("reason=CARRIER_TIMEOUT"));
            assertFalse(output.contains(syntheticCanary));
            assertTrue(output.contains("correlationRef=unavailable"));
        } finally {
            log.detachAppender(appender);
            log.setLevel(previousLevel);
            appender.stop();
        }
    }
}
~~~

### Limitations of this test

It only verifies **one event builder rejects a canary accidentally passed as `correlationRef`**. In production, `trustedCorrelationRef` must originate from an authoritative generator; if someone passes an email matching a broad pattern, regex syntax alone cannot spot semantic PII. Other code paths, HTTP wire loggers, MDC maps, and collectors can still leak. Complement this with **integration tests carrying synthetic HTTP bodies/headers** checking **`stdout`/`stderr`, test reports, agent spools, vendor sinks, and error SDKs** wherever observable.

### Testing the activation lifecycle

For dynamic logging control planes, test **unapproved requests, forbidden loggers, TTL expiry, restarts, scale-outs, policy drift, and failed auto-reversions**—never just the happy path of flipping `DEBUG` on.

## 36. Case scenario: cluster-wide `DEBUG` leaks delivery data

An e-commerce platform runs Spring Boot microservices (**`order-service`, `delivery-service`, `customer-service`, `support-service`, and `AI-support`**). When an external shipping carrier intermittently times out, the on-call team enables `DEBUG` to troubleshoot.

~~~text
environment:
  Java / Spring Boot services in a multi-tenant Kubernetes cluster
  Logback appender to stdout
  sidecar collector reads stdout and forwards to central log store
  log store forwards selected errors to SIEM and external vendor

current production config:
  rootLogger = DEBUG
  org.springframework.security = DEBUG
  HTTP client wire logging = FULL
  Hibernate JDBC bind logging = TRACE
  request body logging filter = ON
  AI prompt tracing = ON

business data:
  delivery request contains contact channel, delivery address,
  recipient note, orderRef and customerRef
  support tickets may contain identity-document attachments
  model tool input can include order and contact references

observability data:
  correlationId uses the customer's email when available
  trace baggage carries tenantRef and userEmail
  error SDK captures request bodies and recent breadcrumbs
  dashboard applies display-only redaction to a few known fields
  local collector spool writes the original event before filtering

access and retention:
  all developers have broad read access to shared log index
  external vendor receives logs from several regions
  debug log retention = 180 days, copied into backup
  alert webhooks paste complete error messages into chat and tickets

incident:
  timeout began at 09:00
  root DEBUG enabled manually at 09:10 for "a few minutes"
  one application restart at 09:45 did not disable all verbose loggers
  a new pod created at 10:00 inherited DEBUG from config map
  operator found an authorization-like synthetic canary in vendor search
  a signed download link for a support attachment also appeared in logs
  no evidence yet whether either value was used or downloaded externally

proposed workaround:
  keep DEBUG active until issue resolves
  rely on vendor dashboard masking
  purge logs next quarter
  leave incident audit, telemetry and security traces mixed together
~~~

The data protection team demands a **Debug logging control plan preserving timeout diagnostics** while eliminating raw PII/secret capture, remediating exposed logs, and governing log-level mutations cluster-wide.

### Tasks

1. **Data map:** list every producer, sidecar, collector spool, central store, SIEM, vendor, alert/ticket, export, and backup.
2. **Threat assessment:** pinpoint exposure paths surviving UI masking.
3. **Log event schema:** define minimal fields sufficient to diagnose timeouts and compare retries/latency per dependency.
4. **Safe defaults:** redesign logger levels and turn off raw body, SQL parameter, and AI prompt capture.
5. **Spring Boot/Logback:** specify how to ensure config holds at runtime, including framework debug flags and HTTP client SDKs.
6. **Correlation:** replace `userEmail` with opaque `correlationRef` and govern trace baggage and user identifiers.
7. **Dynamic activation:** design requests, approvals, TTLs, logger allowlists, data budgets, and auto-reversion.
8. **Cluster reliability:** handle pod restarts, autoscaling, config drift, conflicting activations, and control-plane outages.
9. **Privacy incident:** outline containment, read/export evaluation, secret/link revocation or rotation, and copy disposition.
10. **Vendor and multi-tenant:** tighten reader privileges, restrict regions/recipients, and verify pre-ingest sanitization.
11. **Retention:** separate debug logs, audits, SIEM, incident evidence, and backups rather than sharing one TTL.
12. **Tests/metrics:** prove timeouts stay diagnosable while canaries never appear in out-of-scope sinks, SDKs, or queues.

## 37. Reference solution outline for the scenario

### Step 1 – Restore safe log levels immediately at the source

Reset root `DEBUG` to the production baseline, disabling **HTTP client `FULL` body capture, request-body filters, ORM bind-value logging, and raw AI prompt tracing** across every instance and configuration source. **Verify per pod and version**, including autoscaled pods and debug flags independent of Logback. Keep essential security audits enabled—never silence them simply because they share the word "log."

### Step 2 – Build events sufficient to diagnose timeouts

`delivery-service` only needs **`carrier_call_failed`** carrying **`upstream`, `operation`, `reasonCode`, `retryAttempt`, `elapsedMs`, `circuitBreakerState`, `routeTemplate`, and trusted `correlationRef`**. Pair with **timeout rate, P95/P99 latency, retry count, and dependency status** metrics plus email-free, payload-free traces. If extra detail is needed, activate reviewed safe event schemas rather than dumping `CustomerEntity` or upstream responses.

### Step 3 – Narrow trace context and schemas

Generate random/trusted `correlationRef` values without email; keep baggage minimal and exclude `userEmail` from downstream propagation and vendors. Event builders enforce typed fields, enums, length caps, and **reject unknown/raw fields**. Collector redaction serves only as defense-in-depth; **never write unredacted events to local disk spools**.

### Step 4 – Time-box debugging via a controlled workflow

Requests specify `incidentRef`, purpose, safe-debug logger, `delivery-service` scope, target pods, an illustrative 15-minute TTL, approved sink, sampling budget, and approver. The control plane enables loggers **after authorization**, verifies effective levels and appender routes, logs audit metadata, and **auto-reverts upon lease expiry**. Alert `PARTIAL` if any pod fails baseline checks; deploys, restarts, and autoscaled pods must enforce baseline-compliant configs.

### Step 5 – Contain already-exposed logs

Lock down read/export access on central and vendor indexes, stop raw alert forwarding, and inventory **local spools, secondary indexes, dashboards, tickets, downloads, archives, and backups**. For still-valid signed URLs or potentially usable secrets, coordinate revocation/rotation with owners. Distinguish **presence in vendor search** from **confirmed access/download evidence**, asserting neither confirmed exfiltration nor confirmed non-access without proof.

### Step 6 – Enforce access, residency, and separate retention

Eliminate blanket developer read rights in favor of incident-scoped/JIT access; isolate tenant scopes and enforce approved vendor/region routing. Give debug events short purpose-bound retention, separate from security audits and incident evidence. Reconcile backups, archives, and vendor copies before declaring disposition, respecting scoped verified holds.

### Step 7 – Prove the outcome

Send synthetic requests carrying **unusable test tokens, fake emails, fake addresses, nested JSON, and query-string canaries**. Induce timeouts to verify metrics, traces, and safe logs enable troubleshooting while zero canaries appear in **`stdout`, sidecar spools, collectors, SIEMs, vendors, alerts/tickets, or CI reports** across inspected paths. Exercise TTL expiry, restarts, autoscaling, and config drift, then re-read effective logger levels and sink routes.

### Step 8 – Prevent recurrence

Embed event schemas and logger allowlists into code review, CI policy checks, deployment guardrails, and SDK instrumentation reviews. Treat any request for raw payload capture as a **privileged data-collection approval**, never a casual `DEBUG` toggle. Archive activation/reversion evidence and track remediation actions by owner.

## 38. Common mistakes and remediations

| Anti-pattern | Why insufficient or hazardous | Improvement |
| --- | --- | --- |
| Flip root `DEBUG` on production faults | Every library logs uncontrollably | Per-service/incident safe logger allowlist. |
| Assuming `ERROR` contains no PII | Throwables/messages can embed inputs | Reviewed `ReasonCode` and exception handling. |
| Treating `DEBUG` as purely technical detail | Many loggers dump raw requests/SQL binds | Field-level policies and source minimization. |
| Relying on regex to scrub PII post-capture | False negatives; raw copies hit spools | Omit fields; allowlist before emission. |
| Enabling body logging with vendor UI masking | Vendors/queues still receive plaintext | Pre-ingest filtering and source capture off. |
| Logging entire DTOs/entities for convenience | New code silently leaks new fields | Typed structured events and schema review. |
| Using email as `correlationId` | Tracks users effortlessly across services | Opaque trusted `correlationRef`. |
| Putting JWTs/headers in `TRACE` | Leaks reusable credentials | Never log header secrets; log validation metadata only. |
| Assuming `show_sql=false` secures SQL logs | JDBC proxies/ORM bind loggers still print params | Audit full query, driver, and APM pipeline. |
| Disabling security audits alongside `DEBUG` | Destroys essential evidence | Separate purposes, loggers, storage, and retention. |
| Ignoring framework security debug flags | Verbose request contexts continue leaking | Test independent flags, not just log levels. |
| Logging arbitrary `exception.getMessage` | Upstreams may embed PII inside errors | Safe error codes and bounded class/stack frames. |
| Logging full URIs and request paths | Queries and paths embed identifiers | Route templates and safe metadata. |
| Setting metric labels to `userId`/email | Explodes cardinality and leaks identities | Low-cardinality dimensions only. |
| Leaving emails in trace baggage | Propagates to vendors and downstream | Minimal baggage and boundary filtering. |
| Scrubbing only after collector raw spool | Leaks via local disks and error branches | Source projection and bounded spool policy. |
| Shipping prompts/RAG chunks to observability | Exposes sensitive docs and new recipients | Prompt metadata only; vendor purpose review. |
| Logging full message on Kafka retry | Duplicates payloads across retries and DLQs | `eventRef` + `reasonCode`, TTL, and ACLs. |
| Granting all developers production log read | Excessively broad recipient scope | JIT/case/tenant-scoped authorization. |
| Leaving Actuator `loggers` public for convenience | Anyone can escalate verbosity | Management isolation, auth, approval, TTL. |
| Enabling root `DEBUG` with TTL but no auto-revert | Forgotten toggles or new pods stay `DEBUG` | Lease-based expiry + runtime verification. |
| Updating level on a single pod | Remaining pods stay at `DEBUG` | Fleet reconciliation and target inventory. |
| Assuming UI toggle stopped emission | Runtime or appenders may diverge | Verify effective logger and sink states. |
| Restricting Logback while ignoring SDK flags | Alternative capture paths remain active | Inventory all producers and toggles. |
| Keeping `DEBUG` on long-term for open bugs | Continuous volume and reader exposure | Reapproval, narrow scope, limited purpose. |
| Encrypting logs to justify infinite retention | Encryption never waives purpose/retention | Enforce TTLs, owners, and copy disposition. |
| Deleting primary sink and calling it done | Archives, vendors, backups, tickets linger | Track copy lineage and scoped evidence. |
| Using legal hold to keep all raw debug logs | Holds require explicit scope and authority | Separate incident evidence and retention reviews. |
| Treating zero PII alerts as proof of safety | Weak or narrow detectors miss leaks | Synthetic E2E canaries + coverage reports. |
| Testing log masking with real production data | Creates brand-new exposure | Unusable synthetic fixtures and tokens. |
| Assuming framework config samples fit every version | Libraries/SDKs shift logger semantics | Verify versions and runtime integration tests. |
| Pasting raw logs into incident chats | Creates ungoverned, un-expiring copies | Metadata-only tickets and controlled evidence refs. |

## 39. Self-assessment checklist

- Can I distinguish **debug logs, operational logs, security audits, metrics, traces, and error reports**?
- Have I defined **logging purpose, necessity, category, label, recipients, retention, and owner**?
- Do I have an inventory covering **applications, middleware, gateways, ORMs, SDKs, queues, AI pipelines, collectors, vendors, archives, and backups**?
- Do I understand that **log levels never sanitize sensitive data**, including both `ERROR` and `DEBUG`?
- Are production root/logger defaults conservative, free of wildcard `DEBUG`/`TRACE`?
- Do I know which **framework debug flags, HTTP wire loggers, ORM bind loggers, and request-body filters** can capture raw payloads?
- Do event schemas enforce **field allowlists, typed `reasonCode` values, bounded types, and route templates**?
- Are **`Authorization`, cookies, tokens, passwords, API keys, raw payloads, ID documents, and raw AI prompts** excluded?
- Does exception handling avoid dumping raw **`getMessage`, whole objects, upstream responses, or local variables**?
- Are `correlationRef` IDs generated/validated from trusted sources rather than **emails, phones, or user profiles**?
- Are trace baggage and span attributes stripped of **PII and secrets** before cross-service or vendor propagation?
- Are Spring Boot/Logback levels and appenders verified against **actual versions, configs, and runtime states**?
- Are **essential audits isolated** from debug toggles and governed by security-event retention?
- Do SDKs/APMs/error trackers avoid unapproved capture of bodies, screenshots, session replays, or prompts?
- Do collectors avoid **raw spools/DLQs** prior to scrubbing, with governed error branches and retries?
- Does AI/RAG/tool instrumentation enforce **purpose/recipient/field scope** without dumping retrieved context?
- Do dynamic activations require **`incidentRef`, justification, approver, allowlisted loggers, target scope, TTL, and approved sink**?
- Do policies block **root wildcards, raw body loggers, SQL bind params, and global security contexts**?
- Are TTLs enforced in the control plane/agents rather than human memory or browser timers?
- Under **restarts, autoscaling, conflicting plans, or control-plane outages**, do loggers recover cleanly to baseline?
- Is **effective-level verification** performed post-activation and post-expiry across every target pod?
- Are appender fan-out, collector routing, and vendor destinations verified?
- Do production log readers have **least privilege, tenant isolation, incident-scoped access, and audited exports**?
- Is retention for **debug logs, audits, error SDKs, incident evidence, and backups** governed separately?
- Is turning `DEBUG` off clearly distinguished from **deleting already-emitted logs**?
- Can deletion, correction, and hold workflows trace **copy lineage and record classes**?
- Is there an active runbook when **PII, signed URLs, or secrets hit logs**?
- When secrets leak, is **revocation/rotation** assessed rather than just deleting logs?
- Do incident reports distinguish **potential exposure, confirmed reads/exports, and verified disposition**?
- Do tests use synthetic requests/canaries and inspect **gateways, `stdout`, spools, SIEMs, vendors, CI, and alerts/tickets**?
- Do tests cover **schema drift, PII in exceptions, forbidden loggers, TTL/restart/scaling, cross-tenant isolation, and vendor regions**?
- Do metrics track **unsafe activations, expired leases, raw detections, sink drift, privacy regressions, and retention lag**?
- Have I verified that safe debug events remain sufficient to diagnose **`reasonCode`, state transitions, latency, and retries**?
- Do I recognize that **enabling `DEBUG` is a data-governed capability**, not a blanket entitlement for every engineer?

## 40. Minimum implementation evidence package

A **Debug logging control** change can be reviewed using four evidence pillars:

1. **Logging inventory & field schema:** producers, event names, categories, allowed fields, forbidden fields, raw-capture paths, collectors, and recipients.
2. **Approved debug policy & activation plan:** logger/service/tenant scopes, purpose, `incidentRef`, TTL, approvals, event budgets, sinks, and reader privileges.
3. **Runtime + privacy verification:** per-instance effective levels, appenders, and sinks; synthetic canary tests; expiration/reversion evidence; and violation alerts.
4. **Retention & incident disposition plan:** retention per log class, local spools/vendors/backups/exports, copy lineage, hold/exception rules, and remediation procedures for accidental leaks.

Without pillar (1), you cannot tell what data is emitting. Without (2), `DEBUG` can stay enabled indefinitely. Without (3), neat YAML files prove nothing about production runtime safety. Without (4), excess logs linger and continue leaking long after the underlying bug is fixed.

**Expected learning outcome:** learners can **design Debug logging control** by distinguishing telemetry types and purposes, minimizing fields before emission, enforcing structured allowlists, suppressing raw HTTP/SQL/security/AI capture, governing Spring Boot/Logback/SDKs and distributed tracing; activating dynamic `DEBUG` strictly by incident, scope, approval, and TTL with auto-reversion; protecting logs across collectors, vendors, tenants, regions, backups, and retention schedules; and assembling **policies, code examples, test matrices, metrics, incident runbooks, and runtime evidence** to troubleshoot failures while upholding **the right data, right purpose, right recipients, and right lifetime**.
