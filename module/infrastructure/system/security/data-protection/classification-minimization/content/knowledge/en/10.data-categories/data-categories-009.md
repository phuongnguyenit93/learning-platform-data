# Telemetry data: Classifying and Minimizing System Observability Data

When an application runs, it does not generate only business data. Servers, browsers, SDKs, API gateways, message brokers, and monitoring tools also emit **telemetry data**: logs, metrics, traces, diagnostic events, error reports, and signals about how the system is used. These help detect bugs, measure performance, protect accounts, and operate services. Yet telemetry can also carry IP addresses, account IDs, query strings, session identifiers, request payloads, or even credentials if systems log without control.

Therefore, saying "this is just technical logs" **is insufficient to decide what may be collected, shared, or how long it may be kept**. Telemetry must be treated as a data asset group with its own purpose, sources, classification, accountable owners, and lifecycle.

This lesson belongs to the **Data Categories** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module's scope is designing data classification and minimization policies from inventorying, sensitivity labeling, and defining purpose and sharing scope to masking, collection limits, retention, deletion, and protecting logs, copies, and test data across the entire lifecycle.

After this lesson, learners can:

- Identify telemetry types and distinguish them from business data, audit records, and product analytics.
- Point out fields that can constitute personal information, technical secrets, or sensitive data when appearing in telemetry.
- Build an inventory and data map for telemetry from origin through observability platforms and copies.
- Apply **minimal collection at the source**, allowlisted field structures, masking, coarsening, and purpose-based access control.
- Design sampling, aggregation, retention, and deletion while preserving incident-response capability.
- Test leakage paths across logs, traces, metric labels, crash reports, SDKs, exports, backups, and test environments.

## 1. What is telemetry data?

**Telemetry data** is data describing the state, behavior, or operational performance of a system, service, device, or application; it is typically generated automatically and sent to collection/observability components for monitoring, diagnostics, analysis, or anomaly detection.

For example, a login request can generate:

- A log recording timestamp, endpoint, and authentication outcome.
- A metric incrementing a counter of failed login attempts.
- A trace recording processing time across the API gateway, auth service, and database.
- A security event reporting failed login attempts exceeding a threshold.
- A crash report if the application throws an error during authentication.

Although originating from one action, **the purpose and minimal required data for each signal differ**.

### 1.1. Common Forms of Telemetry

| Form | Description | Example Data | Common Risks |
|---|---|---|---|
| **Logs** | Line/text or structured event records | Timestamp, service, error code, request ID | Printing payloads, tokens, emails, exception details |
| **Metrics** | Numeric quantities over time, often with labels | Latency p95, request count, CPU usage | Putting user IDs, emails, or session IDs in labels |
| **Distributed traces** | Span chains depicting processing across services | Trace ID, span ID, duration, operation name | Span attributes/baggage holding sensitive data |
| **Operational events** | State, change, or anomaly events | Job failed, deployment completed | Sending internal config details or unnecessary fields |
| **Security telemetry** | Signals for security monitoring and investigation | Failed login, access denied, unusual export | Over-collecting IDs, broad access, or excessive retention |
| **Client/RUM telemetry** | Browser/mobile signals on real-world experience | Page load time, JavaScript errors | URLs with queries, device IDs, user actions |
| **Crash/diagnostic reports** | System or application failure details | Stack trace, version, runtime context | Capturing memory, env vars, or request bodies with secrets |
| **Session replay / interaction data** | Detailed UI activity recording | Clicks, form typing, screen views | Capturing unexpected sensitive content; major privacy impact |

**Session replay** and detailed behavioral SDKs must be evaluated separately; never assume they share the same scope as basic performance metrics. Input elements configured to be masked can still leak through alternate capture hooks or custom attributes if left untested.

### 1.2. Distinguishing Telemetry from Business Data

An `orders` database record serves order fulfillment. An `order_created` log may only mark an operational event, whereas a message broker event can actually carry **business data** for downstream services to process.

| Type | Primary Purpose | Governance Approach |
|---|---|---|
| **Business data** | Executing product features and transactions | Assets, business purposes, permissions, retention |
| **Operational telemetry** | Observing reliability and performance | Minimal diagnostic fields, restricted viewers |
| **Audit records** | Recording evidence of actions/controls | Integrity, permissions, retention, separate query requirements |
| **Product analytics** | Analyzing feature usage | Separate analytical purpose, bounded attributes and subjects |
| **Business event streams** | Passing info for services to execute business logic | Data contracts, payload-based classification, downstream handling |

An event named `user.login` might feed both security systems and product analytics; **sharing a producer does not permit every consumer to use every field**. When reusing the same signal for a new purpose, evaluate processing conditions and purpose compatibility.

## 2. How Can Telemetry Contain Sensitive Data?

Diagnostic data is often labeled metadata, yet **metadata can still identify an individual or leak secrets** either standalone or combined with other sources.

| Field / Source | Why Caution Is Needed | Risk Mitigation |
|---|---|---|
| IP address | Can relate to users/devices in specific contexts | Restrict usage sites, granularity, access, and retention |
| User ID, account ID | Linkable to identity via internal tables | Use task/correlation IDs when sufficient; restrict join permissions |
| Session ID, cookie, access token | Enables unauthorized access if exposed | Never log values; strip sensitive headers/fields |
| URL/query string | Can hold emails, confirmation tokens, sensitive search terms | Log route templates; strip or filter queries |
| HTTP headers | Can contain `Authorization`, `Cookie`, API keys | Log only a safe header allowlist; never dump all headers |
| Request/response body | Can hold personal, financial, or free-text note data | Omit by default; log only status/schema/error codes |
| Exception message/stack | Can include SQL statements, parameter values, file paths | Standardize error codes; filter sensitive info |
| Device/advertising ID | Can track users across sessions or apps | Collect only when needed; assess purpose and conditions |
| Geolocation | Exact location can be highly sensitive | Coarsen, aggregate, or omit |
| Metric labels | Unique values cause leaks and cardinality spikes | Use bounded labels: endpoint template, status class |
| Trace baggage/span attributes | Propagated across many hops, hard to bound destinations | Keep tokens, PII, and sensitive business data out of baggage |
| Crash dumps, memory snapshots | Can hold secrets and in-memory contents | Restrict capture, strict access control, very short retention |
| Session replay | Can record screens, form fields, or granular actions | Restrict by default; mask/block at source, test thoroughly |

For example, a log like this looks handy for debugging yet captures far too much:

```text
# AVOID: illustrative data, never log like this in production
POST /api/login?email=person@example.invalid
Authorization: Bearer <demo-secret>
body={"password":"<demo-password>","otp":"<demo-otp>"}
error="Invalid OTP for person@example.invalid"
```

A safer representation for error-rate monitoring is:

```json
{
  "timestamp": "2026-11-30T08:12:00Z",
  "service": "account-service",
  "route": "POST /api/login",
  "event_name": "authentication_failed",
  "error_code": "INVALID_OTP",
  "http_status": 401,
  "request_id": "req-demo-0057",
  "duration_ms": 32
}
```

This is synthetic data. Even `request_id` and `timestamp` must be protected appropriately, as they can correlate with other systems to trace a person or action.

## 3. Classifying Telemetry: Data Category vs. Sensitivity Level

**Telemetry** is a **data category based on origin and operational use**; it is not a fixed security classification level. A single system can produce harmless metrics, email-bearing logs, and secret-leaking traces simultaneously.

Illustrative internal classification examples:

| Telemetry Asset or Field | Potentially Suitable Initial Label | Deciding Factors |
|---|---|---|
| CPU utilization by service | `INTERNAL` | Architectural/operational info; system disclosure risk |
| Request counter by route template | `INTERNAL` or other tier by context | Does it contain identifiers or sensitive internal metadata? |
| Access log with IP and account ID | `CONFIDENTIAL` / `RESTRICTED` per policy | Identifiability, security purpose, sharing scope |
| Trace carrying payload with personal data | Level matching sensitive content, potentially high | Payload sensitivity and viewing/export capability |
| Error log accidentally capturing production API key | Very high control level; also treat as a potential incident | Exposed key could permit unauthorized access |
| Aggregate statistics dashboard | Classify after assessment | Small cohorts, joins, and inference risks |

Names like `INTERNAL`, `CONFIDENTIAL`, and `RESTRICTED` are illustrative; organizations must apply their own real label scales and criteria.

### 3.1. Classification at Asset and Field Levels

An `http_requests_total` metric labeled `route=/orders/{id}` differs fundamentally from `route=/orders/12345`. In the second case, the label embeds an order identifier; even a dashboard labeled `INTERNAL` can expose personal info when combined with other data.

Governance principles:

1. Assign an **asset ID** to every log stream, metric, trace, event, or statistical dataset.
2. Document **schema and field/attribute classifications** where they differ.
3. Protect the entire flow at a level commensurate with the **most sensitive unseparated data**.
4. When transforming or aggregating, **re-evaluate outputs** rather than automatically downgrading labels.
5. If label metadata is missing, quarantine, reject, or route to review; never default to `PUBLIC`.

Technical secrets like private keys or access tokens should never appear in telemetry. If detected, labeling the log `SECRET` is only damage mitigation; you must also **stop ongoing logging, revoke/rotate secrets if needed, and remediate generated copies**.

## 4. Telemetry Lifecycle and Data Map

Telemetry can traverse more systems than a typical business request. Inventorying only business tables misses most of this lifecycle.

```mermaid
flowchart LR
    A["Browser / mobile SDK"] --> C["Telemetry ingest / collector"]
    B["API, worker, gateway, database"] --> C
    C --> D["Filter / normalize / reduce data"]
    D --> E["Log store"]
    D --> F["Metrics TSDB"]
    D --> G["Trace backend"]
    D --> H["Security monitoring"]
    E --> I["Dashboard / alert / export"]
    F --> I
    G --> I
    H --> I
    E -. "Snapshot / backup" .-> J["Retention-governed copies"]
    G -. "Approved sharing" .-> K["Observability vendor"]
    C -. "Buffer/retry" .-> L["Queue or DLQ"]
```

Placing filters after the collector illustrates a defense layer, **not permission to ship raw sensitive data to collectors first**. Prioritize constraints right at the **origin and SDK**; intermediate processors are merely secondary safeguards. If a secret-bearing payload reaches an external collector, downstream scrubbing may come too late to prevent disclosure.

For every edge in the data map, know:

- Producer, ingestion endpoint, SDK version, and schema.
- Signal types, fields, and granularity actually transmitted.
- Processing purpose and authorized consumers.
- Processing regions, storage sites, and third parties involved.
- Buffers, retries, DLQs, caches, exports, internal collector logs, and backups.
- Where masking, sampling, aggregation, and retention are enforced.
- Who has rights to modify collection config and who reviews schema changes.

### 4.1. Watch Out for Telemetry Generating Its Own Telemetry

A collector or SDK may emit its own logs to diagnose transmission failures. If a collector logs raw rejected events, the protective filter itself becomes a new leak vector. Inspect **observability pipeline logging** as well, especially on parse errors, exporter retries, dead-letters, queue overflows, and alerts.

## 5. Creating Data Asset Profiles for Telemetry

Each telemetry group should carry independent governance metadata rather than one catch-all "observability database" entry.

| Field | Meaning |
|---|---|
| `asset_id`, `signal_type` | Asset identifier and log/metric/trace/event type |
| `sources`, `sdk_versions` | Origin services and collection tools |
| `owner`, `technical_owner` | Purpose decision-maker and operator |
| `classification`, `sensitive_fields` | Protection level and fields requiring masking/exclusion |
| `allowed_purposes` | Diagnostics, performance, abuse detection, etc. |
| `approved_fields`, `prohibited_fields` | Schema contract and collection boundaries |
| `consumers`, `recipients` | Dashboard/alert readers and external recipients |
| `transformations` | Redaction, aggregation, sampling, cardinality bounds |
| `storage`, `replicas`, `exports` | Primary stores and places copies may persist |
| `retention_policy_ref` | Lifespan rules, start triggers, and deletion |
| `verified_at`, `review_trigger` | Current verification evidence and re-review conditions |

Example YAML record containing **hypothetical metadata only**, with no real data:

```yaml
asset_id: observability/account-auth-events
display_name: Authentication events for monitoring
signal_type: structured_log
environment: production
source_services:
  - account-api
  - auth-worker
ingress:
  - internal-telemetry-collector

owner: identity-data-owner
technical_owner: platform-observability
security_reviewer: security-product-owner

classification:
  level: RESTRICTED
  categories:
    - SECURITY_EVENT
    - LINKABLE_IDENTIFIER

approved_purposes:
  - detect_authentication_abuse
  - diagnose_authentication_failures

allowed_fields:
  - timestamp
  - service_name
  - route_template
  - event_name
  - error_code
  - request_id
  - result_status
prohibited_fields:
  - password
  - otp
  - access_token
  - authorization_header
  - request_body
  - cookie

transforms:
  reject_unknown_fields: true
  redact_before_export: true
  use_bounded_labels: true

consumers:
  - security-operations
  - identity-oncall

storage:
  primary_asset: observability/security-events-store
  downstream_exports: []
  buffer_and_backup_review_required: true
retention:
  policy_ref: AUTH_SECURITY_TELEMETRY_V2
  anchor: event_timestamp
  deletion_verification_required: true

review:
  state: approved
  verified_on: "2026-11-30"
  triggers:
    - schema_change
    - new_recipient
    - purpose_change
    - retention_change
```

In practice, if `request_id` can join to an email via another table, review access controls at both places. References and roles in YAML are examples; do not assume a policy with that name is actively enforced.

### 5.1. Telemetry Has Sources and Purposes, Not an "Inventory Exemption"

In large systems, telemetry can consume huge storage volumes, span many data types, and grant broad dashboard access. Without owners, monitoring platforms quietly become a secondary sensitive data store.

A single SDK tweak—such as enabling "capture all request headers"—can alter the classification and protection duties of an entire pipeline. Therefore, **metadata and policies must tie directly to real instrumentation/collector configs**.

## 6. Defining Purposes and Usage Limits for Telemetry

Not all telemetry serves the same purpose. Articulate desired outcomes specifically enough to pick appropriate fields and lifespans.

| Purpose | Signals Typically Needed | Not Needed by Default |
|---|---|---|
| API error troubleshooting | Route template, error code, request ID, latency, version | Body, email, token, user history |
| Performance measurement | Duration, status class, service, system region | Exact individual identity |
| Maintaining availability | Resource metrics, job status, queue depth | Transaction contents |
| Abuse detection | Login events, anomaly indicators, attributes needed for investigation | All business data or chat contents |
| UX analytics | Feature events, defined interaction durations | Full session replay or form inputs |
| Access auditing | Subject, action, target, outcome, timestamp | Full payload of accessed assets |

For instance, operations needs only the error rate of `POST /api/orders`, while anti-fraud may have justification for specific access traits. Do not send the same raw log stream to both and trust each consumer to filter itself.

**Diagnostic purpose** is not a license to keep request bodies forever. Using anti-abuse logs to train marketing models or profile individual behavior is **further processing for a new purpose**, requiring appropriate review and legal conditions.

### 6.1. Processing Basis and Legal Boundaries

Telemetry can contain personal data, yet which category it falls into and what processing conditions apply depend on **context, identifiability, jurisdiction, organizational role, and actual purpose**. Never assume all telemetry is anonymous, nor claim all telemetry requires one identical consent mechanism.

Decisions on legal bases, notices, data subject rights, or data transfers must be made by accountable roles. Security and engineering ensure **approved boundaries are implemented and verified**.

## 7. Minimization at Source: The First-Choice Strategy

The strongest principle is **never generating or transmitting sensitive telemetry when unnecessary**. Redacting after events fan out makes controlling all copies very difficult.

### 7.1. Emit Only Allowlisted Events and Attributes

Instead of logging the entire `request` object, define an explicit schema:

```text
# Illustrative pseudocode: never log request.rawBody
recordHttpResult(request, response, durationMs):
    event = {
        "name": "http_request_completed",
        "service": SERVICE_NAME,
        "route_template": matchedRouteTemplate(request),
        "method": request.method,
        "status_class": response.status // 100,
        "duration_ms": durationMs,
        "request_id": trustedCorrelationId(request)
    }

    validateAgainstTelemetryAllowlist(event)
    emitStructuredEvent(event)
```

`matchedRouteTemplate` takes a form like `/users/{id}/orders/{orderId}`, **not** a concrete path containing identifiers. When no route template matches, substitute a safe placeholder like `unmatched` rather than falling back to the raw URL.

Do not store raw exception messages by default if libraries might embed SQL parameters, request bodies, or tokens. Log **standardized error codes**, exception classes, and trace references; any expanded diagnostics must go through time- and permission-bounded workflows.

### 7.2. SDK Configuration and Auto-Instrumentation

SDKs can auto-collect far more than developers expect:

- Injecting full URLs, headers, or queries into span attributes.
- Capturing exceptions with messages echoing request values.
- Auto-collecting interaction events, screens, or forms.
- Attaching device info, IP, location, or user ID.
- Shipping data straight from browsers to vendor endpoints.

Inspect **default configs, permissions, emitted fields, and outbound flows**. A single "disable PII" config line does not replace testing actual payloads at egress.

In distributed tracing, **baggage propagates across multiple services** and can cross trust boundaries. Include only necessary attributes; never use baggage to pass emails, secrets, or arbitrary customer data.

### 7.3. Stripping Unneeded Queries, Bodies, and Headers

Set explicit policies: never log `Authorization`, `Cookie`, `Set-Cookie`, tokens, OTPs, passwords, keys, or financial details. For custom headers, a **small allowlist** is safer than blacklisting a few headers and logging everything else.

For URLs, store **route templates** or sanitized paths without query strings. A callback URL can carry tokens or auth state; even reverse-proxy and load-balancer logs need controls.

### 7.4. Using Redaction as a Defense-in-Depth Layer

Redaction can strip or replace sensitive attributes:

- Completely drop unneeded fields.
- Partially mask values only if operators truly need part of a value.
- Standardize error codes instead of copying exception messages.
- Aggregate/suppress counts by suitable cohorts.
- Tokenize or pseudonymize when correlation is required, with access controls and mapping governance.

**Hashing does not equal anonymization.** Small-domain inputs, shared salts, or external joins still allow guessing or re-identification. Regex-based redaction also misses free-text surprises; prioritize schema enforcement at the source.

## 8. Metrics, Cardinality, Sampling, and Aggregation

Minimizing telemetry improves not only privacy, but also cost and operational reliability.

### 8.1. Metric Labels Should Have Bounded Domains

Avoid:

```text
http_requests_total{user_email="person@example.invalid", path="/orders/12345"}
```

Replace with an aggregated form:

```text
http_requests_total{route="/orders/{orderId}", method="GET", status_class="2xx"}
```

In metrics, **cardinality** is the number of distinct label combinations. Attaching `user_id`, email, request UUIDs, or raw URLs explodes cardinality, inflates storage, and exposes identifiers across query/dashboard tools.

When investigating specific requests is needed, consider **controlled trace references** instead of turning every user into a metric label. Even exemplars or trace links must obey identity and viewer policies.

### 8.2. Sampling Shrinks Volume, Not Sensitivity

Sampling reduces retained traces or events:

- **Head sampling:** decides early; sends less data into the pipeline, though rare errors may be missed.
- **Tail sampling:** decides after observing multiple spans; keeps higher-value signals, though temporary buffering prior to decision may be required.
- **Rule-based filtering:** keeps defined error groups or security events while sampling down routine traffic.

These terms describe common strategies, without mandating specific vendor tooling.

A sampled trace **can still contain tokens**; 1% sampling does not make secret logging acceptable. Strip sensitive data **before sampling—or at least before unnecessary data is logged, copied, transmitted, or stored**.

### 8.3. Aggregation and Small Groups

Aggregating into counts, histograms, or percentiles usually suits performance measurement. Yet tiny cohorts, overly fine timestamps, or high-dimensional combinations can still single out an individual. Assess **cohort sizes, time granularity, combinability, and recipients** before lowering classification.

## 9. Multi-Layer Defense Pipeline

Practical designs apply **defense in depth**, rather than placing all burden on collectors or storage.

```mermaid
flowchart TD
    A["Application instrumentation"] --> B["Event limits + field allowlist"]
    B --> C["Strip unnecessary bodies, secrets, URLs/queries"]
    C --> D["Trusted collector"]
    D --> E["Validate schema, filter again"]
    E --> F{"Valid purpose and destination?"}
    F -- "No" --> G["Reject, emit error metadata"]
    F -- "Yes" --> H["Policy-based sampling / aggregation"]
    H --> I["Store with ACLs, encryption, retention"]
    I --> J["Dashboards / alerts by role and purpose"]
    I --> K["Purge / backup lifecycle / verification"]
```

Checkpoints to verify:

1. **At the source:** logging libraries, HTTP middleware, and SDKs emit no out-of-schema fields.
2. **In transit:** collector endpoints are authenticated, channels encrypted, emission rights constrained.
3. **In the collector:** processors do not log rejected payloads internally; configs are version-controlled.
4. **At storage:** enforce access controls and separate stores by type/sensitivity; protect data at rest.
5. **At query/dashboard:** users view only signals, fields, and time windows serving their purpose.
6. **At export:** verify recipients, fields, scope, retention, and processing conditions.
7. **At end-of-life:** TTL/purge jobs and backup/restore policies have verification evidence.

When schemas or sources are unknown, fail safely: **reject or quarantine with proper controls** instead of silently accepting arbitrary new fields.

### 9.1. Configuration Policy Example

YAML illustrating policy intent, **not native syntax for a specific collector**:

```yaml
telemetry_policy_id: WEB_API_OBSERVABILITY_V1
source_scope:
  - gateway
  - checkout-api

purposes:
  - service_reliability
  - performance_diagnostics

allowed_signals:
  - structured_log
  - metric
  - trace

allowed_attributes:
  - service_name
  - environment
  - route_template
  - method
  - status_class
  - duration_ms
  - request_id

never_capture:
  - authorization_header
  - cookies
  - access_token
  - password
  - otp
  - raw_url_query
  - raw_request_body
  - raw_response_body

controls:
  reject_unknown_fields: true
  sanitize_before_collector: true
  filter_in_collector: true
  no_raw_event_on_processor_error: true
  use_bounded_metric_labels: true
  restrict_debug_capture: true

consumers:
  - service-oncall
  - platform-performance
retention_policy_ref: WEB_API_TELEMETRY_V1
external_recipient_review_required: true
schema_change_review_required: true
```

A YAML policy alone does not make a system compliant. Map it to real configs, verify enforcement in SDKs and collectors, and run integration tests confirming **data reaching storage holds only permitted fields**.

## 10. Access Control and Telemetry Sharing

Telemetry access should align with **specific roles and purposes**. An operations engineer may need latency and error codes without needing every identity-linked security event. Product analytics may need feature user counts without raw access logs.

Controls to govern:

- Separate operational logs, security logs, granular traces, and analytical data when protection needs differ.
- Block viewing or exporting sensitive fields in query APIs, dashboards, and notebooks.
- Restrict collector admin permissions, schema edits, and debug-mode toggles.
- Record audit metadata for bulk reads, exports, or policy changes.
- Verify processing locations, observability vendors, contracts, vendor staff access, and cross-border transfer conditions.
- Never assume observability providers may reuse telemetry for purposes outside agreed services.

When a vendor retains telemetry copies, clarify **who controls copies, retention periods, access permissions, deletion request procedures, and which subprocessors receive data**, if any.

## 11. Retention and Deletion by Signal Type and Purpose

Different signals rarely need identical retention. Raw traces aid near-real-time debugging, while aggregate metrics aid long-term comparisons. Security or audit logs carry distinct obligations; avoid lumping them under one blanket TTL.

An **illustrative retention schedule**—never a mandatory legal duration:

| Telemetry Asset | Purpose | Example Operational Lifespan to Evaluate | Additional Controls |
|---|---|---|---|
| Filtered detailed traces | Near-real-time error analysis | 72 hours | Sampling, debug permissions, policy-based span deletion |
| Structured application logs | Monitoring and troubleshooting | 7 days | Exclude payloads; restrict access and exports |
| Aggregate metrics | Reliability comparisons | 90 days | Bounded labels, small-group review |
| Security events | Abuse detection and investigation | Defined separately per need/obligations | Strict ACLs, evidence protection, exceptions |
| Audit records | Proving actions and controls | Per applicable policy and obligations | Integrity, tamper resistance, permissions, legal holds if any |
| Sensitive crash dumps | Specific incident investigation | Very short cap, event-scoped approval | Isolated storage, strict access controls |

Day counts in this table illustrate designing **multiple policies**, never mechanical rules to copy. For each type, specify:

1. **Start trigger:** event occurrence, ingestion, investigation closure, or business milestone.
2. **Duration and basis:** necessary purpose, retention obligations, or special conditions.
3. **Locations:** log stores, indexes, cold storage, exports, queues/DLQs, snapshots, vendors, and test copies.
4. **End action:** delete, aggregate, reduce identifiers, or retain narrow justified evidence.
5. **Exceptions:** legal holds, investigations, mandatory retention; require approvers and review dates.
6. **Verification:** job statuses, retries, backlogs, completion evidence, and safe restore procedures.

### 11.1. Handling Individual Deletion Requests

Telemetry may contain account IDs or IPs without being indexed by user. To handle a valid deletion request, know:

- Which telemetry stores contain data linkable to that person?
- Is there a way to locate records without widening access for many staff?
- Are any retention holds confirmed?
- If data is truly aggregated and no longer linkable, how does handling differ from raw data?
- What procedures cover exports, vendor copies, backups, and recovery data?

Never claim "contains no personal data" simply because telemetry lacks a `name` field. If a record remains linkable via ID and timestamp, evaluate it realistically.

### 11.2. Backups and Recovery

Logs deleted from primary stores can persist in backups or snapshots. Document backup cadence, permissions, safeguards, and post-restore reapplication of deletion decisions. Never assert complete deletion if recoverable copies remain unaddressed by policy.

## 12. Scenario: Access Token Leaked in Traces

**Context:** A Spring Boot application enables HTTP client auto-instrumentation. After an upgrade, trace attributes capture the `Authorization` header on outbound requests. The collector ships traces to an externally hosted observability service.

The first step is not merely relabeling the trace as `SECRET`, because **sensitive values may already have been transmitted**. Operations must:

1. Identify origin, version, field, and timeframe; locate affected traces and destinations.
2. **Stop ongoing emission** by excluding headers from instrumentation, fixing source config, and testing.
3. Scope who can view/has accessed traces, including vendors, dashboard users, exports, and retry/buffer stores.
4. Assess active token risk; revoke or rotate credentials per runbook.
5. Remediate existing traces per policy and coordinate with recipients as needed; document what can/cannot be deleted immediately.
6. Have security owners and accountable roles determine scope, impact, handling conditions, and potential obligations without speculating beyond evidence.
7. Add regression tests for headers, error-path logs, span attributes, and export pipelines.
8. Record timeline, evidence, owners, and remediation status **without pasting real tokens** into investigation tickets.

Deleting a trace from a dashboard UI may leave copies in cold storage, collector logs, or vendor caches. Rotating tokens alone does not remediate the past incident or replace scoping exposure.

### 12.1. Designing to Prevent Recurrence

Anti-leakage controls must span **both producers and collectors**. Whenever adding new SDKs, headers, or exceptions, pipelines must prevent unapproved attributes from shipping. Investigation needs should rely on **event codes and trace references** rather than storing credentials.

## 13. Testing Telemetry Security and Minimization

Testing verifies actual policy enforcement, not merely config file syntax. Combine unit tests, collector integration tests, and end-to-end backend tests using synthetic data.

| Scenario | Action | Expected Result |
|---|---|---|
| **Secret in header** | Send test request with `Authorization: Bearer DEMO_ONLY` | Value absent from logs, traces, collector errors, and exports |
| **Body with password/OTP** | Trigger validation error on login endpoint | Neither body nor sensitive field values logged |
| **URL with query** | Send callback URL with test parameters | Only route template or sanitized form stored |
| **High-cardinality metrics** | Send requests with distinct `user_id` values | No per-user labels created; cardinality bounded |
| **Trace baggage** | Attempt to propagate personal attributes across hops | Sensitive data blocked from crossing contract boundaries |
| **Internal exceptions** | Force library error containing mock info | Logs carry error code without raw sensitive values |
| **Session replay** | Fill form containing sensitive mock inputs | Values excluded per config and verified empirically |
| **New auto-instrumentation** | Enable HTTP/DB client instrumentation | Emitted attributes stay inside allowlist |
| **Collector failure** | Trigger parse error or exporter timeout | Logs/buffers/DLQs do not leak rejected payloads |
| **Queries and exports** | Unauthorized user requests sensitive traces/logs | Denied and audit metadata recorded |
| **New purpose** | Product analytics requests raw auth telemetry | Blocked or held for review before granting access |
| **Retention** | Simulate signal reaching expiration | Primary store and in-scope copies purged with retries and evidence |
| **Backup restore** | Restore snapshot holding deleted telemetry | Deletion/access restrictions reapplied |
| **Test data** | Provision staging environment | No production tokens or unauthorized sensitive telemetry dumps |
| **Schema drift** | Add new attribute from SDK | Detected; classification and policy reviewed prior to acceptance |

Tests must assert **actual output at storage sinks**, not merely that a `redact()` helper was called. Error paths, retries, and multi-service boundaries are where controls fail most often.

### 13.1. Measuring Telemetry Governance Quality

Useful metrics:

- % of telemetry assets with verified `owner`, `purpose`, `classification`, `retention`, and data flows.
- Count of out-of-schema or `prohibited_fields` detections.
- % of SDKs/collectors covered by PII/secret regression tests.
- Count of signals emitting anomalous high-cardinality labels.
- Count of exports and accesses blocked for improper purpose or recipient.
- % of expired data deleted, including exports and governed copies.
- Count of logs/traces found carrying credentials and time to remediate/revoke.
- Count of data incidents originating from test environments or unmanaged dumps.
- Lag between instrumentation changes and updating inventory, classification, and policy.

Never treat "zero alerts" as proof of zero sensitive data: detectors may lack coverage, or monitoring may inspect primary stores while missing collectors, DLQs, and SDKs.

## 14. Common Pitfalls

1. **Assuming all telemetry is harmless metadata.** IPs, URLs, IDs, trace baggage, and crash dumps can hold sensitive information.
2. **Filtering only in dashboards.** Raw values already sit in collectors, backends, exports, or backups.
3. **Using simple blacklists instead of allowlists.** New SDKs introduce field names missing from blocklists.
4. **Logging entire requests for easy debugging.** Over-collects beyond purpose and leaks credentials.
5. **Putting `user_id` or email in metric labels.** Creates identifiable data and explodes cardinality.
6. **Assuming sampling solves sensitive data.** Sampled records can still hold secrets.
7. **Confusing hashing with anonymization.** Hashed identifiers remain joinable or guessable.
8. **Applying one TTL to all signals.** Security/audit logs, detailed traces, and aggregate metrics have distinct needs.
9. **Overlooking auto-instrumentation and RUM.** Collection occurs outside manual logging code.
10. **Forgetting collector logs and DLQs.** Rejected events may persist verbatim on error paths.
11. **Granting all engineers full telemetry access.** Breaks need-to-know and purpose limitation.
12. **Putting production data into staging to test dashboards.** Creates unnecessary copies hard to govern and purge.
13. **Failing to profile external recipients.** Telemetry may ship to vendors under default configs.
14. **Equating UI deletion with backend removal.** Copies linger in snapshots, cold storage, and vendors.
15. **Not updating schemas/labels when systems evolve.** Adding a seemingly harmless field can raise the entire asset's sensitivity.

## 15. Applied Exercise

**Context:** A booking app includes web, mobile, Spring Boot API, PostgreSQL, message broker, and observability tooling. Engineering enabled structured logging, distributed tracing, RUM SDK, and metrics. Current signals include:

- HTTP logs record full URL, status, IP, and error message.
- Traces carry `user_id`, `session_id`, and several request headers.
- Metric `appointment_requests_total` carries a `customer_id` label.
- Crash reports include exception messages and runtime info.
- RUM SDK captures page URLs, click events, and some form properties.
- Collector sends data to a vendor and retains buffers, snapshots, and debug exports.

Tasks:

1. Classify each signal by **telemetry type**, source, and purpose. Flag fields that could be personal data or technical secrets.
2. Pick at least three telemetry **data assets**; assign `asset_id`, owner, preliminary classification, storage sites, recipients, and `retention_policy_ref`.
3. Draw a data map from web/mobile/API through SDK, collector, log store, metrics store, trace backend, vendor, buffers, backups, and dashboards.
4. Propose field allowlists for HTTP logs and traces; explain why raw URL queries, request bodies, `Authorization`, and unneeded session IDs should be dropped.
5. Fix the metric design: replace `customer_id` with bounded labels while still measuring request counts by API, outcome, and environment.
6. Propose controls for RUM and crash reports so form inputs and credentials are never captured, even across SDK upgrades.
7. Design distinct retention for detailed traces, operational logs, aggregate metrics, and security events; define triggers, exceptions, copies, and deletion verification.
8. Propose eight tests covering validation errors, trace propagation, metric cardinality, collector errors, unauthorized recipients, schema drift, backup restores, and test environments.
9. If a real credential enters vendor traces, outline the sequence of containment, source fix, revocation/rotation assessment, copy tracing, reporting, and post-mortem **without copying the credential** into records.

**Solution guidance:** Diagnostic logs typically need only route template, status class, error code, duration, and request ID; metrics need bounded labels. Traces can keep trace IDs and span info without tokens, cookies, or form inputs. RUM and crash reports require sensitive-data scrubbing configs and emission-point tests. Data maps must cover collectors, vendors, retries/DLQs, backups, and exports. Retention must align with purpose and obligations—never copy example durations as legal mandates. If a secret leaks externally, handle it as a potential security incident and assess credential validity rather than merely deleting a visible log line.

**Key Takeaways:** *Telemetry data* is generated to observe system state and behavior, spanning logs, metrics, traces, events, diagnostics, and client signals. Though emitted automatically, telemetry still requires **inventory, classification, purpose, field limits, access control, sharing safeguards, retention, and deletion**. Minimal collection at source, zero secret logging, standardized schemas, copy governance, and end-to-end testing protect both operations and user data.
