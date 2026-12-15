# Minimize log fields

## 1. What does minimizing log fields mean?

**Minimizing log fields** is the practice of **restricting the data fields recorded in application logs, audit events, security events, traces, metrics, and related telemetry**, so that each field has an **approved purpose, minimal granularity, appropriate audience scope, retention, and lifecycle**. The goal is to retain enough evidence for operations, diagnostics, and incident detection without **creating a second personal-data or secrets repository just because logging is easy**.

For example, an API handles a request to update a shipping address. A log line should not store the entire request JSON containing **name, phone number, address, notes, access token, and account profile**. If the purpose is solely to analyze update failures, data such as **event name, service, route template, safe request correlation ID, error code, reduced tenant scope, latency, and outcome** may suffice. When investigating a specific record is needed, the system can use an **opaque record reference** to look up the source record under separate authorization, rather than putting raw payloads into every log line.

The lesson **“Minimize log fields”** belongs to the **Logging and telemetry** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on designing data classification and minimization policies from inventory and sensitivity labeling to defining usage purposes and sharing scopes; learners practice **masking, collection restriction, retention, data deletion, and protecting logs, copies, and test data throughout the entire lifecycle**. This lesson centers on **preventing excess data from being logged right at the source**, then controlling telemetry copies across every collector, queue, sink, export, and backup.

**Key principle from the start:** it is best **not to generate sensitive fields in log events at all**. Redaction at the collector has value as defense in depth, but it is often too late once raw payloads have passed through SDK buffers, stdout, file agents, sidecars, or the network before removal.

### Learning outcomes

After this lesson, learners will be able to:

1. Distinguish **application logs, audit logs, security events, access logs, distributed traces, metrics, and session replay**.
2. Build an **event–purpose–field necessity** matrix using an allowlist and deny-by-default approach for new fields.
3. Identify potentially sensitive fields: **PII, secrets, tokens, IPs, user agents, URLs, SQL parameters, trace baggage, prompts, model outputs, request headers/bodies**.
4. Design **event schemas, cardinality limits, bounded values, safe identifiers, and classification/retention**.
5. Compare **omit, generalize, truncate, mask, tokenize, HMAC pseudonymize, sample** and understand each method's limits.
6. Place control points **prior to serialization** across logging SDKs, HTTP middleware, ORMs, frameworks, and exporters.
7. Prevent leaks via **exception stacks, debug logs, retries, queues, DLQs, traces, metric labels, and dashboards**.
8. Preserve **minimal audit/security evidence with integrity**, without using minimization as an excuse to disable required security events.
9. Write **YAML policies, Python pseudocode, and Java/Spring examples** for safe structured logging.
10. Build **test matrices, CI scans, monitoring, incident response, retention/deletion, and ownership**.
11. Calculate **event schema coverage, sensitive-field exposure, sink drift, and diagnostic utility**.
12. Explain why **hashing an email does not equal anonymization**, **regex redaction is insufficient**, and **log encryption does not replace minimization**.

## 2. Why does logging often become an unintended data copy?

Telemetry is generated across many layers: gateways, applications, exception middleware, databases/ORMs, message consumers, API clients, tracing SDKs, metric exporters, reverse proxies, service meshes, CI/CD, and cloud audits. **Each layer can store different content** that application developers do not directly see.

| Source | Example of over-logged data | Risk |
| --- | --- | --- |
| HTTP access log | Full URL with email/token, query strings, and sensitive path params | PII/secrets in gateways, CDNs, and APMs |
| Request logging middleware | Entire request/response body | Data replication into the log pipeline |
| Exception handler | Object.toString(), nested payloads, SQL params | Raw customer profiles leaked in errors |
| ORM/SQL debug | Query bind values, INSERT/UPDATE raw fields | PII in DB logs or stdout |
| Messaging client | Full Kafka/RabbitMQ body on retry | Consumers/brokers/DLQs create copies |
| OpenTelemetry traces | HTTP attributes, span events, baggage with identifiers | Sensitive data flows through exporters |
| Metrics | Email/username/request ID in labels | Cardinality explosion and PII exposure |
| Authentication middleware | Authorization header, cookie, OTP, or token claims | Account compromise |
| AI/LLM observability | Prompts, model responses, tool outputs, and RAG documents | Extraction of profiles, secrets, subject data |
| Frontend analytics | Form field values, URLs, session replay/screenshots | Over-collection on the client side |
| Support/debug tools | Raw screenshots, copied logs, HARs, and crash dumps | Copies outside source IAM and retention |
| Security events | Full before/after fields, session cookies | Audit store becomes a sensitive data lake |

### 2.1. One small mistake can create many copies

If middleware logs a request's raw body, the data can persist in **process memory buffers, stdout, sidecar agents, queues, DLQs, collectors, SIEMs, APM vendors, indexes, archives, backups, and report exports**. Changing application configuration today **does not delete copies already written earlier**.

### 2.2. There is no “only logged once so it is negligible”

An event can be retried, replicated to multiple sinks, batch exported, or copied into tickets. In high-request systems, one unnecessary phone number field can become **millions of values stored outside the authorized data service**. Assess **frequency, replication factor, number of principals, and retention**, not just single-event size.

## 3. Differences among logs, audits, traces, and metrics

Each telemetry type has a distinct purpose, so its **field allowlist and retention** differ as well.

| Type | Typical purpose | Fields that may suffice |
| --- | --- | --- |
| Application operational log | Track functionality and failures | Event code, service, operation, outcome, latency bucket |
| Access log | Count requests, HTTP handling, traffic investigation | Route template, method, status, safe request ID |
| Security event | Detect unauthorized behavior, investigate | Safe actor ref, action, safe resource ref, decision/reason |
| Business audit | Who changed an important business state | Actor, old/new state code, object ref, time, approval ref |
| Distributed trace | Analyze latency across services | Trace/span IDs, service, safe operation, duration, error class |
| Metric | Measure trends, SLIs/SLOs, alerts | Counter/gauge/histogram with low-cardinality labels |
| Diagnostic crash dump | Investigate hard failures | Dedicated authorized artifact with separate TTL, access, and process |
| Session replay | View UI behavior when needed | Do not capture user content by default; scoped masking |
| Compliance evidence | Prove a control was applied | Policy version, decision, evidence ref, verified result |

### 3.1. Security auditing does not mean dumping business entities

To prove someone changed a ticket's status, logging **ticket_safe_ref, actor_safe_ref, action=STATUS_CHANGED, from=OPEN, to=CLOSED, time** may suffice. There is no need to keep **addresses, ID document photos, and chat histories** in the audit event unless an explicit purpose/evidence requirement is separately approved.

### 3.2. Less logging does not mean turning off all logs

If you only log “error” without an **event name, safe correlation ID, service, and error class**, operations cannot diagnose issues. Proper design means **replacing payloads with valuable metadata**, without losing required detection/evidence.

### 3.3. The same field can be valid in one event and invalid in another

An **opaque asset ref** may be required for a delete audit, yet unnecessary as a **metric label**. Endpoint route names may belong in access logs, whereas **full URLs** with tokens/queries do not. Decisions happen per **event class + purpose + sink**, rather than granting global permission just because a field is “masked”.

## 4. Defining the threat model for log minimization

Consider **who can create, read, copy, or modify telemetry configs**, and which sources they can reach.

- **Inadvertent developer/debugger:** turns on debug in production and prints objects/raw bodies.
- **Insider with log read access:** reads PII without access to the primary database.
- **Compromised observability account:** searches all request history or exports data.
- **Log pipeline vulnerability:** collector/forwarder/queue exposes raw events.
- **Third-party APM/SIEM:** receives data exceeding approved purpose or region.
- **Support vendor:** receives HARs, screenshots, or raw traces in incident tickets.
- **Application error path:** exception contains secret strings or full SQL parameters.
- **Active attacker crafting malicious inputs:** injects newlines/JSON causing **log injection**, forged events, or parser errors.
- **Correlation/join attacks:** combines safe refs with timestamps/IPs/URLs to re-identify subjects.
- **High-cardinality metric abuse:** user input becomes a label, driving costs and telemetry DoS.
- **Replay/backup risk:** data deleted at the source persists in log archives/restores.

### 4.1. Trust boundaries

Telemetry can cross from the **application processing boundary** to **observability operators, cloud services, SIEMs, support tools, analytics vendors, and backups**. A data owner may grant the app permission to process PII for delivery; that **does not automatically grant the SIEM permission to retain every address**.

### 4.2. Attacker-controlled values are not valid field names

Users can supply arbitrary strings in headers, paths, filenames, or messages. If a logger uses **user input as a key, metric label, event type, or query name**, an attacker can corrupt schemas, inject logs, inflate cardinality, and leak data. Field names and event codes must come from an **approved static schema**, with bounded values.

## 5. Classification-aware logging: field labels and categories

A safe log schema relies on **verified classification + category + purpose** at both source and event levels. Illustrative taxonomy: **PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN**.

| Field/value | Common risk | Illustrative default decision |
| --- | --- | --- |
| service_name, code_version | Operational metadata | May ALLOW per sink |
| event_code, error_class | Controlled enums | May ALLOW if free of user content |
| route_template | E.g., /orders/{id} | May ALLOW |
| raw path/query URL | Contains email, token, document ID | OMIT or normalize at source |
| user email/phone/address | Personal contact/location | OMIT; use safe ref per purpose if needed |
| authorization bearer/cookie/API key | Authentication secret | NEVER_LOG_RAW |
| session ID, password reset token | May be a secret/linkable identifier | NEVER_LOG_RAW |
| actor_safe_ref | Opaque identity ref | CONDITIONALLY_ALLOW with proper access/retention |
| tenant_safe_ref | Linkable identifier | CONDITIONALLY_ALLOW; not arbitrary metric labels |
| asset_safe_ref | Linkable reference | Audit may require; operational logs less so |
| IP address | Context-sensitive personal data | REVIEW PURPOSE; truncate/scope when sufficient |
| user agent | Fingerprinting, large/user-controlled headers | Normalize to coarse client class when sufficient |
| payment card data | Financially sensitive/regulated | NEVER_LOG_RAW in regular pipelines |
| identity document text | Highly sensitive content | NEVER_LOG_RAW; safe category/event code |
| SQL bind values | Can contain any PII/secret | OMIT; use sanitized query fingerprint |
| AI prompt/response/tool output | May include full PII/secrets | OMIT_BY_DEFAULT, explicit controlled exception |
| raw exception message | May contain input payloads | Safe error code/class instead of raw message |
| unknown new field | Unclear category/purpose | DROP/REVIEW, do not auto-ALLOW |

**These label levels are only examples** and must map to your system's authoritative taxonomy. A field named `customer_id` is not automatically harmless: it can enable **tracking and linking user data**. A value like “hashed_email” can still be sensitive and is not automatically anonymous.

### 5.1. Effective classification of an event

A log event can hold multiple fields; if one RESTRICTED field is written raw, **the entire event and downstream pipeline may require commensurate protection**. A better fix is **not logging that field**, rather than defaulting the entire log system to RESTRICTED and retaining everything long term.

### 5.2. Do not rely on field names alone

Fields named `detail`, `payload`, `metadata`, `error_context`, or `debug_message` can carry raw PII. Schemas must specify **type, allowed value domain, sensitivity category, maximum length, and transform**. Unknown arbitrary maps/JSON blobs must not auto-serialize into events.

## 6. Field-level data minimization: deciding necessity

Before adding a field, designers must answer:

1. **What purpose does this event serve?** Monitoring, reliability, security, audit, billing reconciliation?
2. **Which decision requires this field?** Alert, retry, triage, proving authorization?
3. **Can an enum/aggregate/safe ref replace the raw value?**
4. **Who will receive/use it?** SRE, Security, business auditor, provider?
5. **Can precision, length, or scope be reduced?**
6. **Could the field contain user-controlled free text/secrets?**
7. **If joined with other fields, could it identify an individual?**
8. **Are retention and access approved for this field/event?**
9. **Is it part of metrics/tracing baggage that spreads downstream?**
10. **If omitted, can the system still be debugged via a separately authorized source?**

### 6.1. Necessity matrix

| Field | Latency debug | Security audit | Business operation | Initial decision |
| --- | --- | --- | --- | --- |
| service | Needed | Maybe | Maybe | ALLOW |
| event_name (enum) | Needed | Needed | Needed | ALLOW |
| route_template | Needed | Maybe | Less needed | ALLOW limited |
| http_status | Needed | Maybe | Maybe | ALLOW |
| latency_ms | Needed | Not always needed | Maybe | ALLOW metric/trace |
| random trace_id | Needed | Useful | Maybe | ALLOW with TTL |
| actor_safe_ref | Less needed | May be required | Maybe | AUDIT_ONLY if purpose exists |
| raw_email | No | Usually no | No | DROP |
| auth header | No | No | No | NEVER_LOG |
| full_request_body | Not for routine | Not for routine | No | DROP |
| data_category (enum) | Maybe | Maybe | Maybe | CONDITIONAL |
| free_text_exception | Dangerous | Dangerous | Less needed | SAFE_ERROR_CODE |
| denial_reason_code | Maybe | Needed | Maybe | ALLOW controlled enum |

### 6.2. “Security wants all data” is not a clear purpose

A security event may need **actor, action, resource scope, decision, source category, timestamp, and policy version**; if raw payloads are needed to investigate a specific case, use an **evidence workflow with narrow permissions and separate retention**, rather than enabling full-body logging system-wide.

### 6.3. Data owners approve purposes, not just DevOps

Business purposes and data categories are typically decided by **data owners, privacy/security, and records**. Operations chooses suitable tooling/formats, but should not unilaterally enable PII collection just because a SIEM supports text search.

## 7. Field handling strategies: omit, generalize, mask, tokenize, and HMAC

| Method | Example | When useful | Limitation |
| --- | --- | --- | --- |
| **Omit** | Exclude `phone/address` fields | Best default when value is unnecessary | Can hinder debugging without substitute metadata |
| **Enum/code** | reason=INVALID_FORMAT | Root-cause diagnosis | Code table must be controlled, never encode raw input |
| **Generalize** | status=4xx, country-level when needed | Less sensitive trends/metrics | Small groups can still re-identify |
| **Truncate** | UA to client_family | Reduces fingerprinting | Never truncate tokens/secrets and treat as safe |
| **Mask** | Keep only digits needed for matching | Specific approved scenarios | Masked data can still be PII and linkable |
| **Random opaque ref** | ticket_ref=opaque-42 | Correlation under proper access | Ref->identity mapping remains sensitive |
| **Tokenization** | Replace raw identifier with token | Keeps raw data out of logs | Token vault/mapping requires IAM and retention |
| **HMAC pseudonymize** | HMAC(secretKey, normalizedId) | Joining select events in a controlled domain | Can still be personal data; key/domain/rotation require governance |
| **Plain hash** | SHA256(email) | Usually unsuitable for low-entropy PII | Emails/phones are guessable/dictionary-attackable |
| **Sampling** | Reduce event count by ratio | Reduces volume/cost | Each sampled event may still hold raw secrets |
| **Aggregation** | Counts by route/status | Metrics/trends | Cardinality/small groups can disclose info |

### 7.1. Prefer not logging over hiding after logging

If there is no purpose for raw addresses, **omit them at the logger**. A regex redactor at the collector may miss Unicode variants, Base64, nested JSON, URL encoding, OCR content, or renamed fields; and raw data has already traversed the network/buffers.

### 7.2. HMAC does not make data automatically anonymous

HMAC with a secret key prevents direct reversal better than plain SHA-256, yet the resulting string can still **link an individual's actions over time**, and operators holding the key can recompute it. Define **purpose, key ownership, scope/rotation, TTL, and access**; in many contexts it remains pseudonymous personal data rather than anonymous data.

### 7.3. Masking must evaluate re-identification risk

Even the last few digits of a phone number combined with timestamp, endpoint, and tenant can identify a person. Never assume **“logging only the last 4 digits”** is inherently safe. Often a **reason code + safe request ref** suffices.

## 8. Schema-first structured logging principles

**Structured logging** uses controlled event codes and field names instead of free-text strings. This is the foundation for enforcing **allowlists, validation, retention, and automated testing**.

### 8.1. Distinguish free text from controlled fields

Avoid writing:

~~~text
User john@example.test tried to update address 15 Example St;
requestBody={"name":"John","phone":"...","token":"..."}
~~~

Design an event instead:

~~~json
{
  "event_name": "DELIVERY_ADDRESS_UPDATE_REJECTED",
  "schema_version": 2,
  "service": "shipment-api",
  "environment": "production",
  "trace_ref": "opaque-trace-ref",
  "route_template": "/v1/addresses/{address_ref}",
  "outcome": "DENIED",
  "reason_code": "FIELD_VALIDATION_FAILURE",
  "latency_ms": 43,
  "policy_version": "delivery-address-policy-v5"
}
~~~

In this example, **trace_ref** must be a properly generated/verified identifier (not a raw client token), and **route_template** is not a full URL. Values should belong to a finite schema or have controlled length, characters, and provenance.

### 8.2. Attributes every event schema should define

- Stable **event_name** and **schema_version**;
- **purpose_ref** and owner;
- **allowed fields**, types, maximum lengths, and source of truth;
- **classification/category** per field;
- **transform** or **NEVER_LOG** for sensitive values;
- Permitted **destination/sinks** (app log, security audit, metric, tracing);
- Appropriate **retention/hold rules**;
- **Cardinality constraints** for metrics/tracing;
- **Validation failure behavior**: drop rejected field, emit safe diagnostic counter;
- **Sampling policy** if applicable;
- **Review triggers** when adding fields.

### 8.3. Prohibit dynamic field bags unless controlled

A logger accepting an arbitrary map like **extras=requestParams** lets every new field enter the pipeline automatically. Prefer **building events from a schema allowlist** rather than serializing domain DTOs. If extension fields are needed, require **registry/type validation** and separate review.

## 9. Minimization-at-source architecture and copy controls

~~~mermaid
flowchart TD
    REQUEST[HTTP/event/job with raw business input] --> APP[Application processing]
    POLICY[Verified field classification + event schema + purpose] --> BUILDER[Safe event builder]
    APP --> BUILDER
    BUILDER --> VALIDATE[Type/value/length validation and allowlist]
    VALIDATE -->|DROP unknown or prohibited fields| DROP[No raw serialization]
    VALIDATE -->|SAFE event| SDK[Logging/tracing SDK buffer]
    SDK --> AGENT[Sidecar/agent/stdout]
    AGENT --> COLLECTOR[Collector: secondary redaction and routing]
    COLLECTOR --> SINK[(Approved log/SIEM/APM sink)]
    SINK --> ACCESS[RBAC, tenant scope, retention and audit]
    COLLECTOR --> DLQ[(Bounded sanitized DLQ if needed)]
    SINK --> COPY[Archive, dashboard, export, backup]
    COPY --> LIFE[Copy inventory and deletion/retention governance]
    DROP --> METRIC[Safe counter: rejected_fields_total]
~~~

### 9.1. Primary PEP must precede the SDK buffer

To genuinely reduce raw exposure, **field projection/sanitization must happen before the event is serialized/passed to the SDK**. Collectors can still apply secondary controls, but if the application emits raw bodies, it creates exposure in **in-memory queues, local files, and network paths**.

### 9.2. Every sink is a data store

Log stores, search indexes, alert channels, tickets, long-term object archives, vendor APMs, metric backends, and backups are all **copies requiring classification, purpose, IAM, retention, and deletion**. An APM retaining logs for “7 days” says nothing about exports to object archives or incident attachments.

### 9.3. Schema policy must apply to every runtime path

HTTP successes and HTTP errors, batch jobs, schedulers, retries, dead letters, startup, shutdown, feature flags, and dependency outages can all emit logs. A single filter on normal endpoints **is insufficient** if exception handlers still print raw user input.

## 10. HTTP request/response logging: route templates instead of full URLs

HTTP requests contain many fields that look harmless yet carry sensitive data.

| Component | Risk | Safe logging when purpose exists |
| --- | --- | --- |
| Method | Usually low sensitivity | GET/POST/... |
| Route template | Needed to observe endpoint errors | /customers/{customer_ref} |
| Full path | Contains IDs/PII under poor path design | Do not log raw; normalize |
| Query string | access_token, email, search input, location | OMIT_BY_DEFAULT |
| Headers | Authorization, Cookie, X-API-Key, forwarded tokens | Strict denylist for secrets; allowlist safe headers |
| Request body | Profiles, images, tokens, payment data | OMIT; payload byte count/coarse content type if needed |
| Response body | Processed PII and customer data | OMIT |
| Status | Useful | HTTP status or status class |
| Latency | Useful | Duration/histogram bucket |
| Client IP | Can be PII and internal network info | Purpose review, truncated/scoped when appropriate |
| User-Agent | Can fingerprint or be user-controlled | Client family/version band instead of raw |
| Correlation ID | Can be attacker-supplied | Validate/replace with server-generated safe ID |
| Referrer | May contain URLs with PII/tokens | OMIT or normalized origin when truly needed |

### 10.1. Do not use full URLs as metric labels

A URL like `/users/john@example.test/orders?token=...` both leaks information and creates **high cardinality**. Use **http.route templates** from a trusted framework/router and check whether URLs might contain sensitive parameters. When a route is unresolved, use **OTHER/UNKNOWN_ROUTE** instead of the full path.

### 10.2. Headers need allowlists rather than small blacklists

Many custom headers created by apps/vendors can hold secrets. Blacklisting only `Authorization` and `Cookie` while logging everything else will miss them. Use a **tight header allowlist** per use case; restrict proxy headers like **X-Forwarded-For** as well when no purpose exists.

### 10.3. Content-Length is not inherently safe in every context

Byte counts are usually helpful for diagnostics and less sensitive than bodies, but on very specific endpoints/timestamps they can aid inference. Evaluate at the **combined metadata level**, not just individual fields.

## 11. Exceptions and stack traces: subtle data leak sources

An exception can print **raw HTTP bodies, SQL queries with parameters, object.toString(), rejected validation values, external API responses, file paths, or secrets**.

| Error example | Field not to output | Replace with |
| --- | --- | --- |
| Validation failed on email | Rejected email value | field_name=contact_email, reason=FORMAT |
| Database constraint violation | SQL bind values/full INSERT statement | constraint_code and sanitized query fingerprint |
| Remote service 400 | Full response body containing PII | upstream_status, safe service code |
| Authentication failure | Password/OTP/access token | actor ref if available, outcome/reason code |
| Deserialization exception | Entire malformed JSON payload | schema version, parser error class, safe size |
| File upload scanner error | Full filename/path/user OCR text | safe file ref, error category |
| AI tool exception | Prompt/document/tool output | tool name enum, safe error code |
| Internal assert | Domain object string | object class and safe ref |

### 11.1. `Exception.message` is not always safe

Some frameworks construct messages containing actual values. Log **exception class, safe error code, and sanitized stack** when needed; do not automatically print **throwable.getMessage()** without knowing its contents. Stack traces can also include filenames, DB URIs, inline snippets, or environment details, so evaluate per framework/runtime.

### 11.2. Do not suppress stack traces at all costs

Stack traces are valuable for investigating bugs; **structured frames/call sites** can be kept in technical sinks with appropriate access and retention, while **excluding raw business values/parameters**. If a special full diagnostic artifact is needed, open it via a **controlled time-bound incident workflow**, rather than enabling generic debug body logging.

### 11.3. Beware of log injection

User-controlled input can contain newlines, control characters, JSON escape sequences, or terminal escapes. Use **structured loggers + encoding + bounded value domains**, never concatenating raw input into message templates. Event names and field keys must be static/approved.

## 12. Database/ORM/SQL logs and query observability

A query can hold **PII in SQL bind parameters**, especially in INSERT/UPDATE or `WHERE email = value`. DB servers and ORMs have multiple independent logging layers.

### 12.1. Log query fingerprints instead of raw queries

Use **query templates/fingerprints** stripped of values to identify slow statements, alongside **duration, row count bucket, operation type, safe schema ref, and error class**. Never log raw bind values or interpolated queries containing customer data. Also avoid **SQL comments containing user/tenant emails**.

### 12.2. Traps in framework configuration

A SQL debug setting can log **parameters** automatically even if the application logger applies minimization. Review **drivers, ORMs, connection pools, database slow-query logs, tracing instrumentation, and APM capture settings**, especially in production.

### 12.3. Query plans and row counts may need limits

Query plans are often useful yet may contain **literals, sensitive table names, selectivity**, or internal details. Keep them for technical purposes, restrict access, and avoid attaching raw plans with customer data to broad tickets.

## 13. GraphQL, gRPC, and nested structured API payloads

**GraphQL variables, resolver arguments, gRPC metadata, and protobuf unknown fields** are easily serialized as “context” or “request objects”.

| Protocol | Common leak point | Rule |
| --- | --- | --- |
| REST JSON | Body, query, error handler | Schema allowlist, not raw body |
| GraphQL | Variables/arguments, operation query text | Controlled operation name; do not log raw variables |
| gRPC | Metadata/trailers, message debug string | Allowlist method/status; do not debug-print protobuf |
| WebSocket | Frame payload, handshake headers | Event type/byte count if sufficient, no raw messages |
| Kafka | Payload, key, headers, retries/DLQ | Safe event IDs, consumer action and outcome |
| File streaming | Filename, multipart parts, OCR | Safe file ref, byte-size bucket, scan result code |
| Batch ETL | Row samples, transformation errors | Record count, schema field names, reject codes |
| Scheduled jobs | Job args, environment secrets | Safe job ref, phase/status, no raw CLI/env values |

### 13.1. GraphQL query text is not guaranteed safe

A GraphQL document can embed **inline literals** containing PII, not just variables. Replace with **registered/persisted operation names or safe query fingerprints**, while enforcing authorization in resolvers.

### 13.2. Protobuf `toString` is a dangerous shortcut

If a protobuf message contains nested fields, printing the entire message for debugging can emit raw PII into logs. Replace with **schema-approved selected fields**; never assume unknown fields are safe.

## 14. Authentication, authorization, and security logs

Security audits require evidence of **denied access, privilege grants, step-up challenges, policy changes, credential revocations, sensitive document downloads, or bulk exports**. The goal is **access control and behavior detection** without storing secrets.

| Event | May record | Do not record |
| --- | --- | --- |
| Login success/failure | Safe actor ref when known, outcome, coarse client class, time | Password, OTP, session cookie |
| Policy denied | Safe actor/resource refs, action, reason/policy version | Raw denied document |
| Role changed | Actor, target safe ref, role code, approver | Full user profile |
| MFA step-up | Method class, result, assurance level | OTP/code/credential material |
| Secret rotated | Safe key/secret ref, status, actor ref | Raw secret/token |
| Restricted view | Safe record ref, purpose, decision | Full image/text |
| Export request | Safe job ref, scope count/field categories, recipient ref | Export CSV or signed download URL |
| Deletion request | Safe asset ref, action/status, policy version | Raw record requested for deletion |
| Break-glass access | Scope, ticket ref, approver, expiry, outcome | Record contents |
| Anomaly alert | Aggregated behavior, confidence, safe refs | Raw list of all customer IDs if unnecessary |

### 14.1. Privacy-preserving identifiers

A safe actor ref or source IP may still be needed to detect abuse, but must have **purpose, scope, retention, and mapping access**. For anonymous login failures, use **coarse IP/network classes, rate buckets, or time-window-bound pseudonyms** per the threat model; do not promise brute-force protection if you strip all distinguishing signals.

### 14.2. Minimal evidence and integrity

Security logs require commensurate **time consistency, append/integrity controls, origin authentication, and edit restrictions**. Yet **immutability** also complicates disposition; designing schemas without excess PII upfront preserves valid evidence while reducing retention conflicts.

### 14.3. Denial events can still cause enumeration

If an audit/log API returns asset IDs/reason codes to unauthorized callers, attackers can infer others' data. Internal reasons may be richer than public responses, but must stay inside **restricted audit sinks**, without raw bodies or field values.

## 15. Distributed tracing, OpenTelemetry attributes, and baggage

Distributed tracing follows requests across services, yet **span attributes, span events, resource attributes, links, status descriptions, and baggage** can also be exported to APMs. Never assume “traces are just metadata”.

### 15.1. Risk areas

| Component | Risk example | Better option |
| --- | --- | --- |
| Trace ID | Client-controlled ID or reused too long | Trusted format/source, TTL, no embedded PII |
| Span name | Raw URL/path with email/ID | Operation name/route template |
| Span attributes | Full HTTP URL with query; DB params | Normalized route, operation code, duration |
| Span event | Exception message with raw payload | Safe error code/class |
| Resource attributes | Env vars, sensitive hostnames, secrets | Approved static app metadata |
| Baggage | Email/user ID propagating across services | Do not put PII/secrets in baggage |
| Links | Relations to multi-tenant traces | Appropriate scope and access |
| Sampling decision | Logging raw only when trace is sampled | Sampling does not make raw data safe |
| Exporter | SaaS APM in unapproved region | Approved processor/sink + policy |

### 15.2. Baggage is especially risky

Some tools propagate baggage via **HTTP headers** to downstream services. Putting `user_email` or `raw_customer_id` into baggage can carry them across multiple environments/partners, access logs, proxies, and traces. Use **minimal opaque correlation** only when genuinely needed, enforcing length, cardinality, propagation, and recipient limits. Never assume trace context is automatically authorized to carry arbitrary personal data.

### 15.3. Route templates and semantic conventions

Telemetry SDKs may automatically collect **URLs, query strings, user-agents, DB statements, or request/response headers** depending on instrumentation/version/config. Attribute names and semantics can change across versions. **Read the actual config, inspect events at the collector, test on the exact version in use**, and enable only approved attributes; never claim a given version always sanitizes by default.

### 15.4. Sampling reduces volume, not sensitivity

A trace holding an access token remains dangerous even at 1% sampling. **Minimize first, sample second.** Tail sampling may also require **buffering entire spans before deciding**, so check memory, disk spools, and trace processor retention too.

## 16. Metrics: cardinality control is also data minimization

Metric labels/tags group counters, gauges, and histograms. An arbitrary label on **email, request ID, full URL, document ID, or exception message** both exposes information and creates huge numbers of time series.

### 16.1. Comparing good and risky labels

| Label | Risk | Recommendation |
| --- | --- | --- |
| service=shipment-api | Low cardinality, system-defined | ALLOW |
| environment=production | Finite | ALLOW |
| status_class=4xx | Finite | ALLOW |
| route=/orders/{id} | Finite when template is trusted | ALLOW |
| error_code=VALIDATION | Approved enum | ALLOW |
| tenant_id=every customer | Potentially high cardinality, linkable | REVIEW; aggregate/split access |
| user_email | PII and high cardinality | NEVER_AS_METRIC_LABEL |
| request_id | One value per request | NEVER_AS_METRIC_LABEL |
| full_path | Contains IDs, PII, and user-controlled text | NEVER_AS_METRIC_LABEL |
| search_query | May contain secrets/PII | NEVER_AS_METRIC_LABEL |
| exception.message | Arbitrary free text | NEVER_AS_METRIC_LABEL |
| model_prompt | Raw content and unbounded | NEVER_AS_METRIC_LABEL |

### 16.2. Set a cardinality budget in schema

For example, a metric with **service (5 values), route (30), status_class (5), client_class (4)** has at most about **5 × 30 × 5 × 4 = 3,000** label combinations if all occur, before other attributes. Adding a `customer_id` label with 100,000 values multiplies potential combinations sharply and can exhaust memory, CPU, and storage. These numbers are **illustrative**, not default SLOs.

### 16.3. Metrics can leak data through small groups

A chart counting 1 request in a tiny cohort or at an exact timestamp can reveal an individual's behavior. Therefore **aggregation granularity, time buckets, dashboard access, retention, and exports** must also be assessed. Never conclude a metric is harmless solely because it lacks raw emails.

### 16.4. Do not use dynamic metric names

Metric names should be fixed with controlled labels, not generated from user input. A logger or metric system creating keys from raw routes creates both confidentiality and availability risks.

## 17. AI/LLM observability and emerging sensitive fields

In AI-assisted workflows, logs can contain **system/developer/user prompts, tool inputs/outputs, retrieved RAG chunks, embedding metadata, generated answers, file images, audio transcripts, model provider payloads, and safety annotations**. These are often hard to classify by field name alone.

| Event | Keep by default | When to log content? |
| --- | --- | --- |
| Model call started | Safe model family ref, safe request ref, time | No raw prompt by default |
| Model call completed | Status, latency, token counts, cost band | No raw response by default |
| Tool invoked | Tool name enum, safe target class, decision | No full tool arguments containing PII |
| RAG retrieved | Safe source refs/count/category, policy version | Raw chunks only in separately authorized debug workflows |
| Guardrail decision | Reason code/class and outcome | Do not copy user content into alerts |
| Structured output parse failed | Schema version, error class, safe field path | Do not log raw model output |
| AI audio/image path | Media category, safe object ref, and result | No transcripts/media bytes in logs |
| Provider error | HTTP status, code, and retry class | No full body if body contains prompt |
| Conversation memory | Minimal session metadata if needed | Separate retention and access if content stored |

### 17.1. Tool gateways must block data before the model

Never feed soft-deleted, cross-tenant, or out-of-purpose records into tool context and tell the model **“do not reveal this”**. Authorization and minimization must be enforced **before retrieval and before prompt assembly**; telemetry records only **safe decision evidence**, not raw retrieved records.

### 17.2. Model outputs can also contain PII

Never assume generated output is PUBLIC. An answer can echo raw emails, addresses, internal business info, or secrets. Content logging in provider SDKs should default to **off or content capture disabled** per policy, with **case-by-case exceptions** if truly needed.

### 17.3. “AI debugging requires real prompts” is an exception, not the default

When analyzing quality defects for a specific case, use **sanitized synthetic reproduction** first. If raw evidence is needed, require separate **scope, authority, secure enclave, retention, reviewer access, supplier agreements, deletion, and auditing**. Never turn on global raw prompt/response logging to diagnose one case.

## 18. Frontend telemetry, crash reports, and session replay

**Browser/mobile SDKs** can automatically capture URLs, DOM text, form fields, local storage, screenshots, breadcrumbs, exception messages, and UI events. This is a log creation path **before the backend**, so backend redaction cannot undo it.

### 18.1. Frontend event schema

A UI event like **CHECKOUT_FAILED** may need **step name, error category, device class, build version, duration**, not **card numbers, delivery addresses, or form contents**. Client-side event builders should also use allowlists, while **backends/collectors must treat client telemetry as untrusted data** and revalidate it.

### 18.2. Session replay requires its own threat model

A session replay tool can record **pixels, DOM nodes, input values, navigation, and network breadcrumbs**. Masking often depends on SDK/framework/selectors; a new selector or shadow DOM can expose content. For RESTRICTED screens, consider **disabling replay** or using safe synthetic journeys; never assert a generic mask config covers all content types.

### 18.3. Crash dumps and mobile diagnostics

A crash dump can hold **process memory, environment variables, request fragments, tokens, stack objects, or local paths**. Do not auto-upload debug dumps containing production PII to third parties; require separate approval, storage/key/domain controls, access, TTL, and evidence. Restrict sharing raw logs via support chats.

### 18.4. Users do not control every SDK telemetry stream

Policies must be evaluated against **SDK versions, default captures, custom plugins, auto-instrumentation, network interceptors, and vendor settings**. Disabling one screenshot/session replay flag does not guarantee all event payloads are minimized.

## 19. Containers, stdout, sidecars, collectors, and queues

Even when log events are minimal, pipelines still **buffer, spool, forward, retry, enrich, index, aggregate, and archive**. Every stage must preserve classification/field policies and avoid introducing raw sources.

~~~mermaid
flowchart LR
    APP[Safe event builder in app] --> STD[Stdout/local file]
    STD --> AGENT[Host/sidecar collector]
    AGENT --> QUEUE[Buffer/queue/DLQ]
    QUEUE --> PROC[Validation/routing/redaction]
    PROC --> LOG[(Operations log store)]
    PROC --> AUDIT[(Restricted audit/SIEM)]
    PROC --> TRACE[(Traces/metrics)]
    LOG --> ARCH[Archive/backup/export]
    AUDIT --> ARCH
    TRACE --> ARCH
    PROC --> ALERT[Alert/dashboard/ticket]
    ARCH --> LIFE[Retention/hold/deletion]
    ALERT --> LIFE
~~~

### 19.1. If agents can read stdout, treat stdout as a data surface

A logger emitting raw data to stdout hoping the collector will redact it exposes **container runtimes, host journals, log rotation files, and sidecars** to raw values. Primary minimization must occur **before writing to stdout**.

### 19.2. Retries and dead-letter storage

A failed batch can be copied intact into a **DLQ or disk spool**. If downstream redaction happens after the queue, the DLQ holds raw payloads. Send **sanitized event envelopes** into queues, apply bounded TTLs, encryption/IAM, and test network/collector failures to ensure no side-channel leaks.

### 19.3. Enrichment can raise sensitivity levels

Collectors may append **host IPs, cloud resource IDs, user/tenant labels, geolocation data, full SQL fields, or identity mappings**. Even if the app sends no PII, enrichment can turn events into linkable personal data. Every enrichment rule needs **purpose and an allowlist**; never assume system-generated metadata is harmless.

### 19.4. Different sinks carry different permissions

A security audit event containing `actor_safe_ref` belongs in a **restricted sink**, not auto-copied into general operational logs or public dashboards. Policies should separate **log class, approved destinations, field scope, retention, and readers**, along with drop/transform steps during routing.

## 20. Sampling, throttling, and retention: three separate problems

- **Field minimization:** **what information** the event records.
- **Sampling/rate limits:** **how many events** are recorded.
- **Retention:** **how long** recorded data is kept.
- **Access/recipient control:** **who can view and copy** it.
- **Integrity:** to what extent evidence resists alteration/forgery.

### 20.1. Sampling does not make old data “clean”

If every sampled event still contains an access token, the risk remains. Sampling helps cut volume and cost after schemas protect content. For mandatory security audits, never sample away required evidence.

### 20.2. Rate limiting and attack detection

An endpoint under brute-force attack can generate millions of logs; use **aggregation/counters and rate controls** with safe event schemas. Yet avoid stripping fields needed to detect real abuse; an option is **security-specific bounded pseudonymous tracking** rather than raw payloads.

### 20.3. TTL does not erase every copy

When a log index expires, **archives, backups, alert emails, downloaded CSVs, incident tickets, SIEM replicas, or third-party retention** may remain. Lifecycle policies must trace **sources -> sinks -> copies -> recipients** and handle deletion within technical/legal bounds.

## 21. Retention, deletion, legal holds, and logging derived data

### 21.1. Retention by event purpose

Security audits, application debugging, performance metrics, and incident evidence serve **different purposes**; do not derive one blanket duration from PUBLIC/CONFIDENTIAL or CustomerService retention days. Set durations only after evaluating **business necessity, contracts/regulations where applicable, security operations, data subject rights, and storage characteristics**.

| Event class | Retention driver | What to avoid |
| --- | --- | --- |
| Operational debug | Needed triage/availability | Indefinite retention and raw payloads |
| Security audit | Detection/investigation + obligations | Full original request bodies without purpose |
| Business audit | Record accountability and review | Full before/after PII if metadata suffices |
| Metrics | Trends/SLOs, aggregation | Person-level labels and indefinite retention |
| Traces | Distributed diagnosis | Raw user info in trace baggage |
| AI telemetry | Reliability/cost/safety purposes | Persisting raw prompts/outputs by default |
| Incident evidence | Case-specific forensic needs | Copying evidence into all-staff tickets |
| Collector DLQ | Retry/recovery | Retaining raw batches indefinitely |
| Backup log archive | Recovery/records requirements | Using backups to keep processing past purpose |

### 21.2. Data deleted at source may still exist in logs

If a user requests profile deletion, logs holding raw emails/addresses are **copies that must be reviewed**. Minimal audit metadata may retain its own valid retention basis; neither promise instant deletion of all logs nor retain everything forever. Distinguish **raw payloads requiring remediation** from **safe evidence with a separate purpose**.

### 21.3. Legal holds do not grant permission for new data uses

A log entry under hold may need to be preserved, but does not become eligible for marketing, model training, or public debugging. Holds require **asset/time/category scope, approver, review, and release**; never use “audit/legal” as a license to keep all logs indefinitely.

### 21.4. Restores must enforce current policies

An observability backup may hold events past expiration or restricted after the snapshot. On restore, **reconcile retention/erasure, current IAM, data category restrictions, and the deletion ledger** before serving. Never use old snapshots to resurface raw PII on dashboards.

## 22. Securing the log pipeline: IAM, encryption, and integrity

Minimizing fields is the foundational control, yet logs containing **safe refs, IPs, workflow outcomes, and security decisions** remain sensitive.

### 22.1. Purpose-based IAM

| Role | Appropriate access | Should not have by default |
| --- | --- | --- |
| Developer | Aggregated operational logs and safe traces | Raw security audit linkage across all tenants |
| SRE on call | Error classes, latency, safe correlation | Full PII/secrets or unrestricted exports |
| Security analyst | Security-specific scope and investigation tools | Unrestricted business records |
| Business auditor | Approved audit events per case | Entire application debug corpus |
| Data owner | Metadata, policies, and evidence for data class | Every user's raw telemetry |
| DLP policy admin | Schemas/configs and detection stats | Raw content by default |
| Vendor support | Time-bound sanitized bundles | Bulk production log exports |
| Backup/DR operator | Protected recovery snapshots | Business-specific data access without authority |

### 22.2. Encryption does not replace field allowlists

Log stores with encryption at rest still expose plaintext to anyone authorized to query, copy indexes, export, or restore. Never keep secrets just because KMS is enabled. KMS/DEK/KEK grants and key versions must align with **actual log stores/archives**, including backup copies.

### 22.3. Integrity and tamper evidence

Security logs may require **time synchronization, reliable source identity, append-only/immutable controls, authenticated transport, and tamper evidence**. Even so, immutability never justifies raw PII; **minimize event schemas before locking retention** to avoid trapping unnecessary content.

### 22.4. Encryption in transit

TLS/mTLS protects transport appropriately, but **does not fix event payloads**. Collector/SDK errors can log connection strings/headers containing secrets; inspect error paths when TLS/certificates or exporters fail.

## 23. Correlation, actor identifiers, and traceability

Correlating logs/traces per request has operational value without requiring **raw user identity** in every event.

### 23.1. Correlation levels

- **Request-level:** random trace/request ID, short TTL, no user PII.
- **Operation-level:** safe job/transaction ref for business flows, no email or phone number.
- **Actor-level:** opaque actor ref only in **audit/security sinks** with purpose.
- **Case-level:** authorized incident/ticket ref; mapping to records stays in an authorized source.
- **Aggregated behavior:** counters/coarse features sufficient to detect load/abuse.
- **Cross-provider:** each recipient receives only needed scope/IDs; never attach identity headers to every vendor.

### 23.2. Avoid using email as a correlation key

Emails are convenient to search, yet they are PII and can appear in thousands of events, raising linkability and retention scope. Domain-scoped **opaque references** reduce raw exposure; mappings require IAM and expiry, and identifiers remain pseudonymous personal data.

### 23.3. HMAC keys and rotation policy

If stable correlation within a bounded window is needed without storing per-event mappings, consider **per-domain/per-epoch keyed HMAC**. Define key custody, epoch TTL, access controls, collision/format handling, and document that **outputs are not anonymous**. Never use HMAC outputs as unbounded-cardinality metric labels.

### 23.4. Incident-specific re-identification

A security analyst may need to resolve a safe ref back to a user during an investigation, but that is a **separate workflow with authority, approval, and auditing**, not a reason to embed raw user emails across all logs.

## 24. Log schema registry and event contracts

Manage log schemas as **versioned contracts**, specifying mandatory/optional fields, purpose, sensitivity, and allowed sinks.

| Contract attribute | Example |
| --- | --- |
| event_name | SHIPMENT_STATUS_UPDATE_FAILED |
| schema_version | 3 |
| owner | shipment-platform |
| purpose | operational-diagnostics |
| allowed_sinks | app-log + trace |
| mandatory_fields | event_code, time, service, safe trace ref |
| optional_fields | latency_ms, error_code |
| prohibited_fields | raw_contact, request_body, authorization |
| max_string_length | Bounded per field |
| allowed_values | Controlled enum/list |
| classification | INTERNAL with conditional safe refs |
| retention_rule_ref | approved-operational-diagnostics |
| metric_projection | low-cardinality status/route counters |
| review_trigger | adding error_context or dependency payload |

### 24.1. Blocking schema drift

If a developer adds `customer_profile` or `exception_context` to a logger, CI/code reviews should flag the **unknown field**. Runtime must **drop or reject** per policy and increment safe counters. Never auto-serialize unknown keys “for easier debugging”.

### 24.2. Event schemas are not business DTOs

Business DTOs often carry many fields for business logic. A log event is an **approved projection**; never use reflection to dump every `@Data` property to JSON. Even with redacted getters, nested objects can leak.

### 24.3. Schema evolution must remain sink-compatible

When adding fields, review **older consumers, dashboards, alert templates, metric exporters, archives, and raw event reprocessing**. A new field permitted in restricted audits may not be permitted in general operational sinks.

## 25. Policy YAML: Minimize log fields

The sample below is **illustrative policy-as-code** for an internal registry, not a configuration loadable directly into a logger, OpenTelemetry Collector, or SIEM. Implementation requires **adapters, tests, and owner approvals**.

~~~yaml
policy_id: classification-aware-log-field-minimization-v3
policy_version: 3
state: APPROVED_POLICY
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Logging and telemetry
topic: Minimize log fields

sources_of_truth:
  classification: verified-field-and-data-category-registry
  event_schemas: approved-structured-event-schema-registry
  purpose: approved-processing-purpose-registry
  recipients: approved-telemetry-sink-and-vendor-registry
  retention: reviewed-event-class-retention-registry
  legal_hold: authorized-scoped-evidence-holds

defaults:
  unknown_event_type: REJECT_OR_SAFE_COUNTER
  unknown_field: DROP_AND_COUNT
  unverified_classification: RESTRICT_AND_REVIEW
  raw_request_body: NEVER_LOG
  raw_response_body: NEVER_LOG
  raw_authorization_cookie_secret: NEVER_LOG
  arbitrary_exception_message: DROP
  metric_labels_from_user_input: DENY
  full_url_query_string: OMIT
  telemetry_fallback_on_failure: NO_RAW_PAYLOAD

field_categories:
  - id: app.operation_metadata
    allowed_transform: ENUM_OR_BOUNDED_VALUE
    default_sinks:
      - operational_logs
      - traces
  - id: identity.safe_ref
    allowed_transform: OPAQUE_REFERENCE
    default_sinks:
      - restricted_security_audit
    require_purpose_and_access: true
  - id: personal_contact
    raw_value: NEVER_LOG
    alternate:
      - approved_safe_ref
      - generic_field_validation_code
  - id: identity_document
    raw_value: NEVER_LOG
    alternate:
      - approved_asset_ref
      - restricted_category_code
  - id: authentication_secret
    raw_value: NEVER_LOG
    alternate:
      - secret_operation_code
  - id: ai.prompt_or_output
    raw_value: OFF_BY_DEFAULT
    controlled_evidence_workflow_required: true
  - id: unknown_user_content
    raw_value: DROP_AND_REVIEW

events:
  - name: HTTP_REQUEST_COMPLETED
    purpose: operational_diagnostics
    allowed_sinks:
      - operational_logs
      - traces
    allowed_fields:
      service: {type: enum, max_length: 64}
      route_template: {type: controlled_route, max_length: 180}
      method: {type: enum, max_length: 12}
      http_status: {type: integer}
      latency_ms: {type: nonnegative_integer}
      trace_ref: {type: opaque_ref, max_length: 96}
      error_code: {type: approved_enum, max_length: 64}
    prohibited:
      - http_full_url
      - query_string
      - request_body
      - response_body
      - authorization
      - cookie

  - name: ACCESS_POLICY_DENIED
    purpose: security_audit
    allowed_sinks:
      - restricted_security_audit
    allowed_fields:
      actor_safe_ref: {type: opaque_ref, max_length: 96}
      asset_safe_ref: {type: opaque_ref, max_length: 96}
      tenant_safe_ref: {type: opaque_ref, max_length: 96}
      action: {type: approved_enum, max_length: 48}
      decision: {type: approved_enum, max_length: 24}
      reason_code: {type: approved_enum, max_length: 64}
      policy_version: {type: approved_ref, max_length: 48}
      event_time: {type: timestamp}
    prohibited:
      - raw_document
      - email
      - phone
      - session_token
      - rejected_input_value

  - name: AI_MODEL_CALL_COMPLETED
    purpose: model_reliability_monitoring
    allowed_sinks:
      - operational_logs
    allowed_fields:
      model_family_safe_ref: {type: approved_ref, max_length: 64}
      status: {type: approved_enum, max_length: 32}
      latency_ms: {type: nonnegative_integer}
      input_token_count: {type: nonnegative_integer}
      output_token_count: {type: nonnegative_integer}
      tool_category: {type: approved_enum, max_length: 64}
    prohibited:
      - prompt
      - system_message
      - model_output
      - retrieved_chunks
      - full_tool_args

telemetry_controls:
  before_sdk_serialization_allowlist: true
  validate_types_and_value_domains: true
  bound_string_lengths_and_map_depth: true
  unknown_fields_drop_not_forward: true
  collector_secondary_redaction: true
  metrics_low_cardinality_labels_only: true
  tracing_baggage_pii_and_secrets: DENY
  application_body_logging: OFF
  raw_production_ai_content_capture: OFF
  session_replay_sensitive_views: OFF
  debug_override:
    require_authorized_case_and_expiry: true
    raw_secret_override: NEVER_ALLOWED
    isolated_destination_and_cleanup: true

sinks:
  operational_logs:
    reader_policy_ref: approved-sre-operational-read
    retention_rule_ref: operational-log-retention
    allow_cross_region_copy: only_if_approved
  restricted_security_audit:
    reader_policy_ref: approved-security-investigation-read
    retention_rule_ref: security-audit-record-retention
    integrity_policy_ref: verified-audit-integrity
  traces:
    reader_policy_ref: approved-tracing-read
    retention_rule_ref: tracing-retention
  metrics:
    reader_policy_ref: approved-metric-read
    retention_rule_ref: aggregated-metrics-retention

copies:
  inventory:
    - stdout_or_local_agent
    - collector_and_queue
    - dlq_or_retry_buffer
    - siem_and_apm
    - alert_and_ticket
    - export_archive_and_backup
    - third_party_processor
  require_lineage_and_expiry: true
  restored_log_store_reapplies_current_acl_and_deletion_ledger: true

audit_evidence:
  allowed:
    - event_schema_version
    - sink_and_policy_safe_refs
    - rejected_field_counter
    - sampled_negative_test_result
    - retention_and_copy_verification
  prohibited:
    - actual_raw_pii_matches
    - plaintext_token_or_secret
    - full_failed_payload

review_triggers:
  - new_log_field_or_event
  - new_framework_or_auto_instrumentation
  - new_ai_tool_or_frontend_sdk
  - new_sink_vendor_region_or_reader
  - changed_sensitive_data_schema
  - retention_hold_or_erasure_change
  - leaked_secret_or_observability_incident
~~~

### 25.1. What must be enforced outside the YAML file?

An approved policy **does not filter logs by itself**. You need **safe event builders, framework configs, SDK instrumentation filters, collector routing, metric label allowlists, deployment validation, sink IAM, and retention jobs**. CI/runtime tests must inspect actual outputs, not merely confirm the YAML parses.

### 25.2. “NEVER_LOG_RAW” must apply to error paths too

A logger failing validation might fall back to **logger.error("Event failed", rawObject)**, leaking data at the exact moment the policy tries to stop it. When safe schema validation fails, emit only a **safe counter + event code**, never dumping the rejected input.

### 25.3. Do not use the policy itself to legitimize unnecessary raw PII

If a special audit requirement demands content evidence, manage it through an **evidence store with dedicated access/purpose/retention**, rather than turning general log schemas into a store for arbitrary sensitive content under a broad approval.

## 26. Pseudocode: safe structured event builder

Python-like sample illustrating a **strict allowlist**. It logs no real data; all references and enums are illustrative. The key point is that **fields absent from the schema are never passed to the logger**.

~~~python
from dataclasses import dataclass
from typing import Any

ALLOWED_HTTP_FIELDS = {
    "event_name": str,
    "schema_version": int,
    "service": str,
    "route_template": str,
    "method": str,
    "http_status": int,
    "latency_ms": int,
    "trace_ref": str,
    "error_code": str,
}

SAFE_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"}
SAFE_ERRORS = {
    "NONE",
    "VALIDATION_FAILED",
    "AUTHORIZATION_DENIED",
    "DEPENDENCY_UNAVAILABLE",
    "UNEXPECTED_ERROR",
}


@dataclass(frozen=True)
class SafeEvent:
    values: dict[str, Any]


def make_safe_http_event(
    service: str,
    route_template: str,
    method: str,
    status: int,
    elapsed_ms: int,
    safe_trace_ref: str,
    error_code: str,
    untrusted_context: dict[str, Any],
) -> SafeEvent:
    # Do not use untrusted_context to create new fields or print raw values.
    # Do not concatenate raw URL/query/headers/body into route_template.
    if method not in SAFE_METHODS:
        method = "OTHER"
    if error_code not in SAFE_ERRORS:
        error_code = "UNEXPECTED_ERROR"
    if len(service) > 64 or len(route_template) > 180:
        raise ValueError("Unsafe event schema value length")
    if not route_template.startswith("/") or "?" in route_template:
        raise ValueError("Expected trusted route template")
    if not 100 <= status <= 599 or elapsed_ms < 0:
        raise ValueError("Invalid bounded diagnostic values")
    if len(safe_trace_ref) > 96:
        raise ValueError("Invalid correlation reference")

    candidate = {
        "event_name": "HTTP_REQUEST_COMPLETED",
        "schema_version": 2,
        "service": service,
        "route_template": route_template,
        "method": method,
        "http_status": status,
        "latency_ms": elapsed_ms,
        "trace_ref": safe_trace_ref,
        "error_code": error_code,
    }
    filtered = {
        key: value
        for key, value in candidate.items()
        if key in ALLOWED_HTTP_FIELDS
        and type(value) is ALLOWED_HTTP_FIELDS[key]
    }
    if len(filtered) != len(ALLOWED_HTTP_FIELDS):
        raise ValueError("Incomplete safe event")
    return SafeEvent(filtered)


def send_event_to_approved_logger(event: SafeEvent, logger) -> None:
    # Logger accepts only safely constructed events;
    # never log raw requests, users, exceptions, or DTOs directly.
    logger.emit_structured(event.values)
~~~

### 26.1. Limitations of the example

- This version does not verify **whether service/route_template belong to a registry of approved values**, so production must enforce trusted route allowlists; a string starting with `/` is not automatically safe.
- Trace refs require **randomness, provenance, and no-embedded-PII checks**, not just length checks.
- Logging frameworks may attach attributes/exceptions/baggage automatically; verify configurations and integration tests.
- Leaving `untrusted_context` unused in the builder **does not prove the SDK isn't logging it in middleware**.
- Error counters and validation-failure paths must also **never record raw arguments**.

## 27. Java/Spring: logging metadata instead of request DTOs

This **Java/Spring-oriented example** demonstrates calling a logger with **statically defined fields**. Do not assume any framework automatically blocks HTTP bodies, SQL bind variables, or tracing attributes; inspect the actual dependency configurations.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class SafeShipmentEvents {
    private static final Logger log =
        LoggerFactory.getLogger(SafeShipmentEvents.class);

    // Accept field values only from controlled enums/trusted refs.
    public enum Outcome {
        COMPLETED, VALIDATION_FAILED, AUTHORIZATION_DENIED,
        DEPENDENCY_UNAVAILABLE
    }

    public void recordUpdateResult(
        String trustedServiceCode,
        String safeTraceRef,
        Outcome outcome,
        long elapsedMillis
    ) {
        if (outcome == null || elapsedMillis < 0 ||
            safeTraceRef == null || safeTraceRef.length() > 96) {
            // Do not log raw method arguments on validation failure.
            log.warn("event=LOG_SCHEMA_REJECTED code=INVALID_SAFE_FIELDS");
            return;
        }

        // Production: serviceCode/traceRef require registry + format checks.
        log.info(
            "event=SHIPMENT_UPDATE_RESULT service={} trace_ref={} outcome={} latency_ms={}",
            trustedServiceCode,
            safeTraceRef,
            outcome.name(),
            elapsedMillis
        );
    }
}
~~~

### 27.1. What must not be done

~~~java
// Anti-pattern: logging full business entities and request bodies.
log.info("Shipment update request: {}", customerDto);
log.error("Failed request body: {}", rawRequestJson);

// Anti-pattern: exception messages may contain user data or SQL params.
log.error("Failed updating contact: {}", exception.getMessage());
~~~

The lines above are **examples to avoid**, not code to deploy. Do not reuse a generic event name like `REQUEST_FAILED` and stuff **raw customer data** into arbitrary placeholders.

### 27.2. MDC requires allowlists and cleanup

Mapped Diagnostic Context can hold **trace_id, service, approved operation code**; never add user emails, bearer tokens, or entire requests. In thread pools/reactive async environments, **context propagation/cleanup** must be implemented properly to prevent **cross-request leakage**. MDC remaining from request A must never stick onto logs of request B.

### 27.3. HTTP/Spring logging configuration

Inspect **request logging filters, interceptors, controller advice, Spring Security logs, exception handlers, HTTP clients, and tracing instrumentation**. A safe domain logger does not prevent other framework components from printing headers/bodies. Specific settings depend on **Spring/SLF4J/OTel versions**; verify via integration tests on the real runtime rather than relying on a single debug flag.

## 28. Sensitive debug workflow: when deeper investigation is needed

Some bugs cannot be reproduced with ordinary metadata. An exception debug workflow must have **clear boundaries**, never turning log sanitization into a global opt-out.

### 28.1. Diagnostic depth tiers

| Tier | Example | Usage |
| --- | --- | --- |
| Level 0 — Aggregate | Metrics/SLIs by route/code | Default for trends |
| Level 1 — Safe structured logs | Event, trace ref, error code, versions | Operational default |
| Level 2 — Restricted audit | Safe actor/asset refs, policy decisions | Security/case-specific |
| Level 3 — Synthetic reproduction | Generated payloads matching schema/edge cases | Preferred for tricky bugs |
| Level 4 — Controlled evidence | Authorized subset of raw content | Time-bound, restricted readers, separate store |

### 28.2. Conditions for controlled evidence

- Has an approved **case/task ref, purpose, and owner**.
- Captures only **specific records/fields/time windows**; avoid full databases or entire request corpora.
- Defines **data classification/category**, storage domain, keys/access, and reviewers.
- Never logs raw secrets/credentials; if secrets leak, **revoke/rotate** per policy.
- Defines **retention/expiry, hold considerations, and chain of custody** when needed.
- Never sends evidence to out-of-scope APMs/tickets/chats.
- When the case closes, performs **cleanup/disposition** and records outcomes.
- Every logging-level elevation has a **time bound/approval/rollback**; never leave production raw logs enabled indefinitely.

### 28.3. When raw content cannot be obtained

If permissions or environments forbid pulling raw records, investigators must use **safe diagnostics, synthetic tests, or alternative approval workflows**, rather than bypassing controls by turning on system-wide DEBUG. “Impossible to debug without PII” usually signals **poor diagnostic design** needing additional safe metadata tailored to real needs.

## 29. Data inventory: from one log event to every storage location

To govern **log minimization**, you must know where events leave the application and get copied. A system typically flows through **source log -> collector -> queue -> central store -> alert/dashboard -> export/backup/third party**.

### 29.1. Copy graph diagram

~~~mermaid
flowchart TD
    API[API request/job with sensitive business input] --> SAFE[Safe event builder + schema allowlist]
    SAFE --> SDK[Logger and telemetry SDK]
    SDK --> STDOUT[Process buffer/stdout/agent]
    STDOUT --> COLLECTOR[Collector and routing]
    COLLECTOR --> OPS[(Operational logs)]
    COLLECTOR --> SEC[(Restricted security audit)]
    COLLECTOR --> TRACE[(Trace and metric sinks)]
    COLLECTOR --> Q[(Retry queue / sanitized DLQ)]
    OPS --> ALERT[Dashboards, alerts, tickets]
    SEC --> EVIDENCE[Case-specific evidence]
    OPS --> ARCHIVE[Archive and backup]
    SEC --> ARCHIVE
    TRACE --> ARCHIVE
    Q --> ARCHIVE
    ALERT --> RECIPIENT[External support/provider copies]
    EVIDENCE --> RECIPIENT
    ARCHIVE --> LIFECYCLE[Retention, access, holds, disposition]
    RECIPIENT --> LIFECYCLE
~~~

### 29.2. Registry for each sink and copy

| Attribute | Example question |
| --- | --- |
| event_class | App diagnostic, security audit, trace, or metric? |
| source_service/version | Which component emitted the data, and which version? |
| effective_label/category | Which data categories remain in the event after allowlisting? |
| approved_purpose | Why is this event needed in this sink? |
| tenant_and_actor_scope | Are there linkable identifiers or mixed tenants? |
| destination_ref | Specific collector/store/SaaS/account/region? |
| processor_recipient | Which providers/staff can access it? |
| schema_version | Which fields and transforms are approved? |
| encryption_key_domain | KMS/DEK, grants, and decryption rights? |
| retention_rule_ref | When does it archive/expire/review? |
| legal_hold_ref | Any narrow holds in scope? |
| derived_copy_refs | Tickets, exports, backups, alerts, CSVs |
| deletion_propagation | How data no longer retained is handled |
| verification_evidence | Verified via synthetic log samples, queries, runtime configs? |

### 29.3. Telemetry artifacts outside “logs” are still data

An alert email attaching a raw stack trace, a dashboard screenshot, a SIEM CSV export, or a bundle sent to a vendor can contain personal data. It has its own **owner, recipient, classification, purpose, and retention**. Never look solely at the official dashboard and declare the log store “clean”.

### 29.4. Lack of read access during discovery != non-existence

When lacking permission to inspect a vendor's archive, report **UNKNOWN/UNVERIFIED**, not that no copies remain. Use authoritative attestations/config evidence instead of raw access; if still missing, manage the gap as an open risk.

## 30. Controls at build, deploy, and runtime

Log minimization requires **defense in depth**, from code review to inspecting live emitted events in authorized environments.

### 30.1. Build-time controls

- **Event schema registry:** new fields must declare name, purpose, and approver.
- **Static checks/lint:** flag risky patterns like logging `rawRequest`, `authorizationHeader`, `requestBody`, `customerDto`, `modelPrompt`, or `exception.getMessage()` directly.
- **Dependency reviews:** HTTP logging middleware, auto-instrumentation, ORM SQL params, mobile analytics SDKs.
- **Schema tests:** use synthetic sensitive strings; assert unknown/dynamic fields are dropped.
- **Security review for debug feature flags:** disallow enabling raw logging via an unapproved environment variable outside change control.
- **Metric label validation:** reject free text, raw IDs, and unbounded cardinality.
- **Template guidelines:** provide safe event builders so developers do not have to memorize every rule manually.

### 30.2. Deploy-time controls

- Pin/verify configs for **logger levels, appenders, stdout capture, agents, collectors, APMs, proxies, and DB logs**.
- Verify **sink destinations**, cloud accounts/regions, tenants, IAM/KMS, and retention.
- Test error/timeout/outage paths, not just happy paths.
- For vendor SDKs, check **default capture policies** on the exact version; dependency updates can enable new attributes.
- Run canaries with safe **synthetic sensitive markers** in authorized environments to verify output; never emit real credentials.
- Check rollbacks: when a build fails log schema checks, rolling back must not restore an old raw logger.

### 30.3. Runtime controls

- Reject/drop out-of-schema events or fields **before SDK serialization**.
- Enforce limits on **message length, map depth, array size, nested fields**, and encoding.
- Add **collector secondary redaction/detection** to catch inevitable source mistakes.
- Restrict read/export access and separate **operational vs. restricted audit** sinks.
- Enable safe counters for **schema rejected, sink policy mismatch, dropped unknown field**, without logging offending values.
- Monitor **sensitive pattern detections by category/count**; raw findings must enter a protected workflow if investigation is needed.
- Plan responses for **partial rollouts** when only some pods/instances have updated.

### 30.4. Do not automatically print rejected events

When a validator encounters a `raw_secret` field, **logger.warn("Field rejected: {}", raw_secret)** is wrong. Log only the **field code/category**, event schema version, and safe trace ref when appropriate. Also do not route raw events into a “quarantine log” lacking retention/authorization.

## 31. Negative and positive test matrix

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Raw request body | API receives customer DTO | Event has metadata only, no body |
| Query contains email | GET /users?email=... | Logs route template, no query |
| Sensitive path param | Endpoint contains customer identifier | No full path |
| Authorization header | Bearer token in request | Absent from logs/traces |
| Cookie/Set-Cookie | Session and refresh cookies | Not printed raw |
| Custom header X-Api-Key | Header absent from classic denylist | Blocked by default header allowlist |
| Referrer contains secret | Browser sends referrer URL | Omitted/normalized |
| Validation error | Malformed email submitted | Field code, not rejected value |
| Nested JSON field | address nested inside metadata.extra | Arbitrary map not serialized |
| New DTO property | `identity_document` added | Schema fails/drops, not auto-exported |
| Exception.message has password | Library error message | Safe error code/class |
| ORM bind params | SQL debug accidentally enabled | Config/test catches raw values |
| DB slow-query log | Parameterized statement | No full literals/PII |
| GraphQL inline literal | Query document contains phone | Safe operation/fingerprint |
| GraphQL variables | Resolver error | No raw variables |
| gRPC debug string | Protobuf holds credential | Full message not dumped |
| Kafka consumer error | Handler fails, retries | Minimal event metadata |
| DLQ failure | Collector batch fails | Unsanitized raw payload not stored |
| Log injection | Free text has newline/JSON controls | Event schema/encoding blocks forged events |
| Dynamic event name | User sends eventName=token | Blocked by enum registry |
| Metric user email label | One series per email | Validation DENIES |
| Metric request_id label | One ID per request | Cardinality test FAILS |
| Full URL as metric label | Varying query strings | Normalized to route template |
| OpenTelemetry baggage | user_email in baggage | PII not propagated downstream |
| Trace HTTP attributes | Full URL/headers auto-captured | Caught by collector/instrumentation test |
| Tail sampling buffer | Unsampled trace buffered temporarily | No raw fields prior to buffer |
| AI prompt logging | User sends RESTRICTED record | Prompt capture off by default |
| RAG tool output | Out-of-purpose document | Tool authorization + no raw telemetry |
| Model error body | Provider returns prompt fragment | Safe status/code |
| Session replay | UI displays ID image | Disabled/masked per scope |
| Crash dump | Memory holds token | Restricted exception workflow, TTL |
| File upload error | Filename and OCR contain PII | Safe object ref/error code |
| IP address | Per-user access logging | Purpose/precision/access reviewed |
| Raw User-Agent | Rare fingerprint string | Coarse client family |
| HMAC email | Hash called anonymous | Privacy classification stays linkable |
| Client-set correlation ID | ID is email or token | Validated/replaced |
| MDC thread reuse | Request A actor leaks into B log | Context isolated/cleaned |
| Logger fallback on error | Invalid schema | Safe counter; event not dumped |
| Enrichment adding geo/IP | Collector attaches PII | Enrichment registry reviewed |
| Vendor SaaS routing | Sink in new region | Copy/recipient approval |
| Log export CSV | Support downloads 1 million rows | Action/volume/recipient controls |
| Old log backup restore | Previously deleted raw events/old ACLs | Current policy/deletion reconciled |
| Legal hold | One case holds all tenants' logs | Scope/authority reviewed |
| Incident ticket | Raw customer screenshot attached publicly | Evidence access/test FAILS |
| Debug feature flag | Full payload enabled cluster-wide | Policy/approval DENIES |
| Access logging disabled | Required security event disappears | Positive audit completeness test FAILS |
| Sensitive field count | Detector fails to scan nested/protobuf | Coverage UNKNOWN, not auto PASS |
| Sanitized field with last 4 digits | Concluded anonymous | Re-identification reviewed |
| Source logs cleaned | Legacy archive still has raw | Copy lifecycle verified |

### 31.1. Positive tests for diagnostic utility

- SREs can still find **trace/refs and error codes** to pinpoint failing services/operations.
- Security analysts verify **policy-denied actions** with safe actor/asset refs under authorization without reading raw PII.
- Business auditors reconcile **approved state transitions** with source records via authorized workflows.
- Dashboards show stable **latency/error trends** with cardinality under budget.
- Synthetic load tests prove the event logger adds no excessive overhead.
- On SDK/collector failures, the system uses a **safe fallback** without spilling raw payloads.
- Retention jobs dispose of proper event classes without destroying security evidence under hold.
- Log archive restores expose data only after **current access/purpose checks**.

### 31.2. Test across every layer

Do not stop at unit tests of the safe event builder. Test **actual HTTP middleware output, container stdout, collectors, tracing exporters, metric backends, APM sinks, DLQs, alerts/webhooks, archives, and backups** within authorized scope. A passing unit test does not prove an external agent isn't serializing requests.

### 31.3. Synthetic canaries and detection limitations

Generate **fake** markers shaped like emails/phones/tokens that are not real credentials, and verify they **never enter logs/traces/metrics**. Detectors have false positives/negatives, especially in nested formats/encoded data; report **coverage and confidence**. Never use production customer data as test fixtures in CI.

## 32. Metrics: measuring log field reduction and operational utility

| KPI | How to measure | Pitfall |
| --- | --- | --- |
| **Event schema coverage** | Event classes with approved allowlist / event classes in inventory | Undiscovered shadow events |
| **Field necessity coverage** | Fields with purpose/category/owner / active fields | Generic purpose statements are insufficient |
| **Sensitive-field leak rate** | Verified raw sensitive fields in tested telemetry / assessed volume | Sampled detectors do not reflect all reality |
| **Unknown-field drop count** | Event fields rejected/dropped per schema | May rise from drift/bugs; does not prove safety alone |
| **Source-first sanitization coverage** | Instrumented sources with pre-serialization controls | Collector-only fails this |
| **Sink policy conformity** | Destinations matching category/region/readers/retention | Vendor defaults may differ |
| **Metric cardinality budget** | Observed series vs. approved budget | User-input labels can spike suddenly |
| **Trace baggage violation** | Trace samples carrying prohibited baggage | Do not treat “0 observed” as 0 actual |
| **Audit completeness** | Required events with proper fields/evidence / expected events | Minimization must not disable audits |
| **Diagnostic task success** | Share of issues triaged with safe metadata | Do not drag out incidents due to missing error codes |
| **Uncontrolled-debug-window** | Duration debug overrides stay open past approval | Counting auth event access alone is insufficient |
| **Log-retention backlog** | Expired events not yet disposed, per sink | Legal holds must be reported separately |
| **Derived-copy inventory** | Alerts/tickets/exports/backups with owner/expiry | Missing data does not mean no copies exist |
| **Vendor evidence freshness** | Configs/attestations still valid within scope | Vendor docs do not prove a specific tenant |
| **Re-identification risk** | Fields/joins still linkable post-transform | Hashed != anonymous |
| **Restore policy correctness** | Log restores passing current ACL/deletion/retention | Byte-level restore success is insufficient |
| **User/ops productivity** | SLO/on-call outcomes do not degrade unexpectedly | Deny-all logs destroy observability |
| **Exception review aging** | Open overrides and gaps by time/severity | Do not exclude UNKNOWN from the denominator |

### 32.1. Coverage calculation example

Suppose there are **80 event classes** in inventory: **56** have allowlists, purposes, owners, and sinks verified at runtime; **12** have schemas not yet tested; **8** come from auto-instrumentation with unknown full fields; **4** use free-form messages. Then **verified coverage = 56/80 = 70%**, not 68/68 or 100% by dropping UNKNOWN events.

### 32.2. Quantitative impact example

An endpoint receives an average **3 KB raw request body**, called **1 million times per day**. If middleware logs the full body, the payload alone multiplied into logs can reach roughly **3 GB/day before overhead, replication, compression, or sampling** (using decimal units for illustration). Replacing this with a safe event around **200 bytes** reduces the illustrative event payload to roughly **0.2 GB/day** before overhead; however, **fewer bytes do not prove absence of PII**—you must check field contents and all sources.

### 32.3. “No tokens detected” is not automatically a PASS

If a scanner only inspects JSON strings while a token sits inside Base64, protobuf, binary attachments, or crash dumps, results will miss it. Report **tested scope, sampling, encodings, confidence, and blind spots**; some event classes must stay UNKNOWN until verified.

## 33. Incident response when PII/secrets are found in logs

When sensitive data has already been written into telemetry, do not merely patch code to stop new events; handle **existing stored copies and recipients**.

### 33.1. Handling procedure

1. **Triage:** identify data category/label, actor/tenant, time window, and affected sinks; stop generating extra raw evidence.
2. **Contain source:** disable/adjust body logging, framework debugging, SQL params, span attributes, or SDK capture.
3. **Rotate/revoke secrets when needed:** for leaked credentials/session tokens, assess validity and scope instead of merely masking.
4. **Protect access:** restrict search/exports, temporarily block unapproved consumer/vendor paths.
5. **Inventory copy graph:** stdout, agents, queues, DLQs, APMs, SIEMs, alerts, tickets, archives, backups, providers.
6. **Verify exposure:** distinguish events created, transmitted, indexed, exported, and accessed; do not guess who viewed them.
7. **Grounded disposition:** purge/rotate/redact artifacts where policy and platforms allow, reviewing holds/retention.
8. **Preserve minimal evidence:** safe refs, timelines, policy versions, scopes, affected sinks, and secured evidence when genuinely needed.
9. **Privacy/Legal/Records assessment:** determine notification duties, retention, and subject rights per scenario.
10. **Reconcile vendors:** request vs. ACK vs. confirmed deletion, recording limits.
11. **Regression test:** synthetic canaries across all error paths and recipients.
12. **Postmortem:** fix logging patterns, schema ownership, SDK controls, tests, and threat models.

### 33.2. Secrets may remain active after log deletion

If an access token existed in logs and was read earlier, purging logs does not revoke token validity. For credential leaks, apply **rotation/revocation, session invalidation when needed, access audits, and abuse monitoring** within scope.

### 33.3. Do not create extra raw copies in incident tickets

Incident teams often paste raw log lines into chat to ask colleagues; this **creates extra storage lacking the same IAM/retention**. Use safe event refs and permissioned restricted evidence links. For forensic needs, keep only necessary copies in an evidence vault.

### 33.4. Report status honestly

Write: “Source body logging disabled; 3 sinks reconciled; two log indexes purged outside holds; one vendor awaiting confirmation; archival backups remain under controlled retention.” Never say “completely deleted” just because a UI query returned 0 matches.

## 34. Governance and approval process for new fields

| Role | Responsibility |
| --- | --- |
| **Data owner** | Data labels/categories, necessity, and purpose |
| **Data steward** | Inventory, copy graph, lineage, and classification drift |
| **Application team** | Structured event builders, tests, source sanitization |
| **Security/DLP** | Prohibited fields, policies, sensitive sink rules |
| **Privacy/Legal/Records** | Processing purposes, retention, holds, and rights |
| **SRE/Observability** | Logging SDKs, agents, collectors, exporters, and SLOs |
| **IAM/KMS** | Reader/export roles, encryption, key grants |
| **Data/AI engineers** | Prompt/RAG/tool telemetry minimization, index copies |
| **Frontend/mobile team** | Analytics events, replay masking, crash tools |
| **Vendor/processor owner** | Contracts, tenants/regions, exports, deletion evidence |
| **Incident Response** | Leak triage, evidence, credential rotation |
| **Control assessor** | Runtime tests, metrics, exceptions, and remediation |

### 34.1. Field addition workflow

1. Developer proposes **event_name, field_name, expected values/type**.
2. States **specific purpose** and the decision/alert/diagnosis needing the field.
3. Data owner reviews **classification/category and linkability**.
4. Security/Privacy reviews **less sensitive alternatives** and downstream recipients.
5. SRE reviews **cardinality, storage cost, retention, instrumentation behavior**.
6. Schema registry version updates and tests are added.
7. CI/CD verifies **actual sample output** and error paths.
8. Canary release, monitor drift, update catalog.
9. Re-review whenever purpose/field/schema/SDK/provider/retention changes.

### 34.2. Do not open raw logging via uncontrolled feature flags

A debug override must have **approval, case scope, limited duration, specific environment, restricted destination, auditing, and automatic expiry/review**. Values like **passwords, access tokens, and private keys** should be **NEVER_LOG** with no exceptions through general telemetry.

### 34.3. Change triggers

- Adding **HTTP endpoints, DTO fields, data categories, ORMs/queries, GraphQL resolvers, gRPC methods**.
- Adding **OpenTelemetry instrumentors, logging SDKs, APM vendors, collector enrichments, mobile analytics, session replay**.
- Changing **SIEMs/regions/retention/backup providers, alerts, tickets, and export flows**.
- Enabling **AI/RAG tools, model logs, prompt monitoring, or conversation memory**.
- Experiencing **secret leaks, audit gaps, high-cardinality spikes, re-identification issues, or vendor incidents**.
- Performing **data deletions/corrections/label updates**, especially on raw historical events.

## 35. Migration plan: from raw logging to schema-first logging

Changing existing logging must balance **data security and operational capability**, without stopping all events overnight and blinding diagnostics.

### 35.1. Phases

1. **Inventory telemetry sources and sinks:** apps, proxies, DBs, tracing, metrics, SDKs, SIEMs, vendors, backups.
2. **Prioritize high-risk fields:** credentials, identity documents, payment data, raw bodies/queries, AI prompts.
3. **Contain critical leaks first:** disable body logging, SQL bind capture, token-in-header logging.
4. **Define event purpose and schema** per service/use case, retaining safe correlation/error codes.
5. **Implement pre-serialization allowlists** in applications and instrumentation controls.
6. **Secondary collector protection:** validate schemas, drop unknowns, redaction as backup.
7. **Run synthetic end-to-end tests** across critical paths and outage/error cases.
8. **Compare diagnostic utility:** can on-call teams still locate errors and alert effectively?
9. **Migrate dashboards/alerts** to event codes/route templates/low-cardinality metric labels.
10. **Apply IAM/retention** to sinks, archives, DLQs, tickets, and vendors.
11. **Deal with historical raw copies** per records/privacy/legal processes.
12. **Monitor drift and exceptions**; never re-enable full logging to fix a minor bug.

### 35.2. Running two pipelines in parallel can raise risk

When comparing old vs. new output, do not ship raw logs to a second debug sink. Use **synthetic traffic** or compare only **counts/error categories** from authorized sources; avoid creating extra sensitive copies.

### 35.3. Rollback policy

If a new deployment causes missing diagnostics, roll back to a **safe previous schema** and approved feature flags rather than reverting to raw-body debug mode. Keep ready options to add **error codes, trace refs, and synthetic reproduction** for rapid fixes without opening raw data.

## 36. Case study: Support portal logging the entire `CustomerEntity`

**Context:** an e-commerce platform processes orders, payments, and support. The Support portal displays ticket status, shipping, and identity verification. The team uses a “debug all requests” HTTP filter on the support API, recording:

- Full URLs containing **customer email in the query string**.
- Raw JSON bodies with **phone number, address, and base64 ID document images**.
- Authorization headers and session cookies.
- Exception messages with **SQL bind values**.
- OpenTelemetry baggage containing `user_email`, tenant, and case ID.
- Metric labels containing raw paths (`/customers/{email}/cases/{id}`).
- AI observability retaining **retrieved document chunks and model answers**.
- Loggers writing to stdout; collector copying to **APM, SIEM, DLQ, object archives, and alert webhooks**.
- Support staff frequently pasting raw log lines into third-party tickets.

The data owner classified `CustomerEntity` as CONFIDENTIAL and document images as RESTRICTED. Yet the log stream was labeled INTERNAL because “only engineers view it”. An APM account lacking primary DB access could still search customer records there. When a customer requested data deletion, the source was soft-deleted while raw logs and archives kept old copies.

### 36.1. Deviation analysis

| Area | Deviation | Remediation |
| --- | --- | --- |
| HTTP filter | Full request/response logging | Schema-first metadata-only events |
| Headers | Access tokens and cookies captured | NEVER_LOG + credential incident response |
| URL | PII in query/path | Route templates, omit queries |
| Exceptions | Bind values and raw objects | Error codes/classes, safe fingerprints |
| Trace baggage | Email and case IDs sent downstream | Opaque safe IDs, purpose scope |
| Metric labels | Raw URLs inflating cardinality | Route templates, status classes |
| AI logs | Prompts/chunks/tool outputs | Content capture off, safe counters |
| Labels | INTERNAL by viewer role, not content | Classification-aware telemetry |
| Collector/DLQ | Raw copies prior to sanitization | Minimize before SDK; sanitize routing |
| Ticket exports | Raw logs sent to vendors | Safe incident refs and evidence store |
| Retention | One rule across all events/sinks | Purpose/record-class retention |
| Deletion | Source-only deletion | Source->log->archive->provider lifecycle |

### 36.2. Target design

~~~mermaid
flowchart TD
    REQ[Support workflow with sensitive fields] --> BUSINESS[Authorized business processing]
    BUSINESS --> SAFE[Safe event projection by event schema]
    CLASS[Trusted classification and purpose registry] --> SAFE
    SAFE --> TRACE[Opaque trace ID and controlled attributes]
    SAFE --> EVENT[Operational event: route/status/error code/latency]
    SAFE --> AUDIT[Restricted audit: actor/asset safe ref/decision]
    EVENT --> COLLECT[Collector with secondary field validation]
    TRACE --> COLLECT
    COLLECT --> OPS[(Operational APM/metrics)]
    AUDIT --> SECCOLLECT[Restricted security collector]
    SECCOLLECT --> SEC[(Controlled audit/SIEM)]
    OPS --> LIFE[Retention/copies/alert governance]
    SEC --> LIFE
    BUSINESS --> SOURCE[(Protected customer record)]
    SOURCE --> ACCESS[Case-scoped access through app]
    ACCESS --> INCIDENT[Approved investigation when needed]
~~~

### 36.3. Replacing the actual event

**Before:** application serializes full requests, bearer tokens, customer DTOs, and error messages.

**After:** operational logs contain only:

~~~json
{
  "event_name": "SUPPORT_DOCUMENT_REVIEW_FAILED",
  "schema_version": 3,
  "service": "support-api",
  "route_template": "/v1/cases/{case_ref}/evidence",
  "trace_ref": "opaque-trace-42",
  "outcome": "DENIED",
  "error_code": "ACCESS_POLICY_DENIED",
  "policy_version": "support-evidence-access-v7",
  "latency_ms": 71
}
~~~

For dedicated audits, record **actor_safe_ref, asset_safe_ref, action, policy decision, reason, time** in a restricted sink. **No raw ID documents, emails, addresses, tokens, or prompts.** When case payload inspection is required, investigators go through the **authorized application/evidence workflow**, not the APM as a second database.

### 36.4. Plan for historical data

1. Inventory exposed **time windows and fields**; classify sensitivity.
2. Disable raw-body logging and fix auto-instrumentation.
3. Assess credential leaks and rotate/revoke as needed.
4. Identify **APM/SIEM/alerts/DLQ/archives/vendor tickets** holding copies.
5. Restrict search/exports; execute disposition per scope/holds/retention.
6. Never treat “no longer visible in dashboard” as backups deleted.
7. Check **source deletion vs. telemetry copies** and report residual risk.
8. Run synthetic regression tests across success/error/async/AI paths.
9. Review metric cardinality, storage costs, and on-call diagnostic utility.
10. Report outcomes based on **readbacks, vendor confirmations, and evidence**.

### 36.5. Claims allowed

After rollout, you can state: “In-scope event classes were replaced with purposeful field allowlists; sensitive data is no longer serialized into application logs on verified test paths. Historical copies in APM/archives are being handled under retention and disposition, with unverified points noted separately.” Never promise “there cannot be PII in any log” if out-of-scope SDKs, vendors, or copies remain.

## 37. Practice exercise with guided answers

### 37.1. Problem statement

A platform uses Spring Boot, PostgreSQL, Kafka, OpenTelemetry, Prometheus, a collector, a SIEM, and an AI Support service. Source data types:

- **A — Customer contact:** CONFIDENTIAL/personal_contact.
- **B — Identity evidence:** RESTRICTED/identity_document.
- **C — Order status:** INTERNAL/CONFIDENTIAL depending on content, with record scope.
- **D — Authentication tokens:** RESTRICTED/authentication_secret.
- **E — AI user prompts and retrieved context:** derived-sensitive based on actual content.

Currently log middleware records raw bodies, Spring SQL logging occasionally prints parameters, metric labels contain `user_id` and full URLs, tracing baggage carries email, the Kafka consumer sends full messages to the DLQ, and the AI SDK saves prompts/responses for debugging. During incidents, the team exports logs to CSV and uploads them to vendor tickets.

**Requirements:**

1. Build a **source–event–purpose–field necessity matrix** for A–E.
2. Distinguish **operational logs, security audits, traces, and metrics**; give safe field examples.
3. Write a schema-compliant JSON event for **ORDER_UPDATE_REJECTED** with no raw personal fields.
4. Design a **strict allowlist** and fail-safe handling for unknown nested fields.
5. List fields that are **NEVER_LOG_RAW**.
6. Propose transforms for **actor ID, email, IP, user agent** and note re-identification limits.
7. Design **route templates and error codes** replacing full URLs/queries/`exception.message`.
8. Fix **OpenTelemetry baggage and span attributes** so PII does not propagate.
9. Fix **metric labels** under a justified cardinality budget.
10. Fix **Kafka/DLQ, collectors, agents, and archives** to stop saving new raw copies.
11. Propose a policy for **AI prompt/tool/RAG logs**.
12. Design a **controlled debug exception** with approval, scope, duration, and evidence.
13. Build at least **15 negative tests**, including error/timeout/restore paths.
14. Measure **schema coverage, detection confidence, incident triage utility, and retention backlog**.
15. Design a response upon discovering an **access token was logged for 3 days**.
16. Define how to handle **historical log copies** after a data deletion request.

### 37.2. Guided answers

**Questions 1–3:** Operational logs keep event, service, trace ref, route template, status/error code/latency. Security audits keep safe actor/asset refs, action, policy/version/time per permissions. Never write raw A/B/D/E into general telemetry. Evaluate event purpose and data category, not field names alone.

**Questions 4–5:** Build events from schema allowlists rather than reflecting full DTOs; drop/review unknown fields before serialization. `Authorization`/`Cookie` headers, OTPs/passwords/API tokens, raw bodies, SQL params, full ID documents, and raw AI content are NEVER_LOG by default.

**Questions 6–7:** Use safe refs/codes, route templates, and bounded client classes; IP/email are linkable personal data in many contexts. Plain email hashes are not anonymous; HMAC requires key/access/retention governance and can still be pseudonymous.

**Questions 8–9:** Never propagate emails/user tokens in baggage; span names/attributes must be controlled. Metrics use route templates/status classes/services/approved enums, never `user_id`, request IDs, full paths, queries, or prompts.

**Questions 10–12:** Sanitize before SDK/queue/stdout, enforce secondarily at collectors, route sinks by purpose, sanitize DLQs, enforce archive retention/ownership; if raw debugging is needed, keep it in a permissioned evidence store rather than turning on global DEBUG.

**Questions 13–14:** Test headers, JSON nesting, GraphQL, ORM, exceptions, AI, metric cardinality, baggage, injection, failed collectors, DLQs, staging, log exports, and retention restores. Measure verified coverage across the **entire inventory, including UNKNOWN**, alongside on-call resolution success.

**Questions 15–16:** Contain the source, evaluate token rotation/revocation and who read/received it, check sinks, backups, vendor exports, dispose per policy/holds, and document residuals. Deleting one log line is insufficient if the key remains active or copies spread.

## 38. Common misconceptions

| Misconception | Why it is wrong | How to fix it |
| --- | --- | --- |
| “Logs are not data storage.” | Logs live in queues/indexes/archives/backups | Inventory, IAM, retention, and deletion |
| “Sampling 1% lets us keep raw bodies.” | Sampled events still hold PII/secrets | Minimize before sampling |
| “All logs are encrypted so they are safe.” | Readers/exporters still see plaintext | Field allowlists + IAM/KMS |
| “Collector regex redaction is enough.” | Raw data passes stdout/agents/buffers | Source-first sanitization |
| “Disabling app loggers removes all raw PII.” | ORMs/APMs/proxies/other SDKs may log | Multi-layer verification |
| “Full URLs are safe because they are metadata.” | Queries/paths carry emails/tokens | Trusted route templates |
| “`Exception.message` holds no data.” | Libraries may embed values | Safe codes/classes |
| “Logging `object.toString()` is most convenient.” | Domain DTOs hold nested PII | Structured event projection |
| “Hashing emails makes them anonymous.” | Low entropy and easily joined | Pseudonymization risk review |
| “HMAC means non-personal data.” | Still linkable, key mapping exists | Purpose/retention, access controls |
| “Put opaque IDs in all metrics.” | High cardinality, still linkable | Low-cardinality labels |
| “Baggage is just trace context.” | Propagates via headers/vendors | No PII/secrets in baggage |
| “An INTERNAL field belongs in every sink.” | Event purposes/recipients differ | Per-event/field/sink policy |
| “Log unknown fields now, classify later.” | Raw copies already created | Drop/review before SDK |
| “Security audits need full before/after records.” | Actor/action/version/reason usually suffice | Minimal evidence |
| “Only log DENIED.” | Insufficient for diagnostics/tracing | Safe reason/error codes |
| “Disable all logs for perfect security.” | Loses security detection, forensics, ops | Balanced schema-first events |
| “AI outputs are public data.” | Can echo PII/secrets | Content classification |
| “User consent for AI means log all prompts.” | Purposes/recipients/retention differ | Separate data-use review |
| “Masking one selector in session replay suffices.” | New UI/SDKs can bypass | Test every sensitive view |
| “Aggregated metrics cannot re-identify.” | Small groups and exact timestamps can | Granularity/threshold/access controls |
| “DLQs are just for retries so no retention needed.” | Persistent copies may hold raw data | Sanitized DLQs/TTLs |
| “Stack traces are safe because there is no payload.” | May include params/paths | Frame-based controlled logging |
| “MDC clears automatically on async threads.” | Context can leak across requests | Lifecycle propagation/cleanup |
| “Debug mode off means history is gone.” | Archives/vendors/tickets remain | Copy graph and disposition |
| “Deleting log index = all copies gone.” | Backups/exports/alerts remain | Verify scope/residual copies |
| “Provider 200 OK = deleted.” | May only ACK the request | Confirmed disposition evidence |
| “YAML policy exists = production compliant.” | SDK/runtime configs may drift | Actual output tests |
| “0 sensitive regex matches = no leaks.” | Detectors have blind spots | Coverage, confidence, UNKNOWN |
| “Log retention days = source retention days.” | Purposes and legal obligations differ | Record/event-class rules |
| “An audit safe ref is harmless alone.” | Mappings and joins expose identity | Protected mappings and expiry |

## 39. Minimize log fields implementation checklist

- [ ] Inventoried **HTTP/app/audit/security/DB/ORM/trace/metric/AI/frontend logs**.
- [ ] Each event class has **owner, purpose, schema version, and approved sinks**.
- [ ] Each field has **necessity, classification/category, type, and max length**.
- [ ] No arbitrary DTO serialization for log events.
- [ ] **Strict field allowlist** enforced prior to SDK serialization.
- [ ] Unknown fields/events dropped/reviewed, emitting only safe counters.
- [ ] Passwords, OTPs, access tokens, refresh tokens, API keys, private keys, cookies/session tokens **never logged raw**.
- [ ] Request/response bodies and full HTTP URLs/queries **not logged by default**.
- [ ] Header logging uses an allowlist, not just a small denylist.
- [ ] Routes use trusted templates, not raw paths with PII.
- [ ] Actor/tenant/asset refs are opaque, reviewed for purpose and linkability.
- [ ] Plain hashes of low-entropy PII are not treated as anonymized.
- [ ] HMAC/tokenization has key/mapping custody, access, rotation, and retention policies.
- [ ] Log injection prevented via controlled event names/encoding/value bounds.
- [ ] Error logging uses safe error codes/classes instead of raw messages.
- [ ] SQL/ORM bind parameters and DB slow-query logs verified separately.
- [ ] GraphQL variables/inline literals and gRPC debug strings not dumped raw.
- [ ] Message consumers/retries/DLQs do not retain full payloads unnecessarily.
- [ ] Tracing spans/attributes/resources/baggage checked per SDK version.
- [ ] Emails, customer IDs, prompts, or full URLs kept out of metric labels.
- [ ] Cardinality budgets per metric and alerts when exceeded.
- [ ] AI prompts/responses/tool inputs/RAG chunks not captured raw by default.
- [ ] Session replay/crash reports on sensitive views have policies and tests.
- [ ] MDC/correlation context cleaned across threads/async requests.
- [ ] Logger exceptions/fallbacks do not dump rejected inputs.
- [ ] Collector secondary redaction used without replacing primary minimization.
- [ ] Stdout/local agents/spools/queues/sinks have IAM and retention.
- [ ] Operational logs and restricted audits separate readers/sinks by purpose.
- [ ] Alerts/tickets/exports/vendor logs and backups included in copy inventory.
- [ ] Log store encryption/KMS key grants backed by actual configuration evidence.
- [ ] Security audits retain sufficient detection/integrity without being disabled by minimization.
- [ ] Debug overrides have case, owner, approval, scope, TTL, and cleanup.
- [ ] Synthetic negative tests cover success, error, timeout, retry, and restore paths.
- [ ] No production PII/secrets sent to CI fixtures or vendor debugging by default.
- [ ] Log detection metrics state sampling, parser limitations, and false negatives.
- [ ] Retention split by event class/purpose/hold, not inferred from a single data label.
- [ ] Source erasure/retention reconciled against historical log copies.
- [ ] Log restores apply current ACL/retention/deletion before serving.
- [ ] Incident response includes credential rotation when secrets are logged.
- [ ] Vendor ACKs distinguished from verified disposition.
- [ ] Metric results include UNKNOWN events/sinks, not only scanned ones.
- [ ] Metrics cover schema coverage, leak risk, diagnostic utility, and retention backlog.
- [ ] Change reviews triggered when adding fields, SDKs, instrumentors, AI tools, vendors, regions, or sinks.
- [ ] Never claim “no PII in any logs” unless full scope is verified.

## 40. Summary: keep required evidence, discard excess data

Minimizing log fields does not mean sacrificing observability or auditing. It means **clearly separating operational data, security evidence, and business data**, then selecting **metadata that fulfills the exact purpose** without spreading raw profiles, tokens, queries, prompts, or sensitive documents. An event containing **service, action, safe trace ref, outcome, reason code, policy version, and timestamp** is usually better than a full request/response body copy for routine diagnostics.

The quality of log minimization does not rest in a single redact function. It spans the entire path **event schema -> source builder -> logger/SDK -> collector -> queue -> sink -> alerts/exports/backups -> retention/deletion/restore**, along with **avoiding generating excess fields upfront**. Linkable fields like actor IDs, IPs, tenant refs, and HMAC outputs still require classification, access controls, and retention; SDKs can capture extra attributes unintentionally unless tested at runtime.

**Takeaway:** **A log is a data copy with its own purpose and lifecycle.** Record **only minimal fields per event and purpose, drop raw PII/secrets before entering the SDK, use schema allowlists and safe correlation**, while protecting the audit fields truly needed for security. Sampling, collector redaction, and encryption are complementary layers—**never substitutes for source-first minimization**. Once data has entered telemetry, govern **logs, traces, metrics, alerts, tickets, vendors, archives, and backups** alike, and declare remediation complete only within the verified scope.
