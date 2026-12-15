# Label-Based Logging Policy: Logging Based on Data Classification Labels

A Spring Boot application processing checkout requests may write a log entry to diagnose a payment failure. If a developer prints the entire request object, the log record can capture emails, addresses, session tokens, free-text notes, or transaction details that operations staff do not need to see. Even when the source database is properly classified and encrypted, the log creates an additional **data copy** with different access controls, retention periods, and recipients.

A **label-based logging policy** solves this by converting **classification labels and data categories** into concrete rules on **whether logging is permitted, which fields may be written, how they are transformed, who may view them, where they are stored, and when they must be deleted**. Policy must be enforced at log producers and ingestion layers, rather than merely displaying a sensitivity badge inside an observability tool.

This lesson belongs to the **Label-Based Controls** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module spans inventory, classification, sensitivity labeling, defining purpose and sharing scope, applying masking, collection minimization, retention, data deletion, and protecting logs, copies, and test data throughout the lifecycle.

After this lesson, learners can:

- Explain the relationship between source labels, derived log data, and logging permissions.
- Design a **label -> logging action** matrix with safe handling for missing or conflicting labels.
- Distinguish application logs, audit logs, security events, metrics, traces, and detailed diagnostics.
- Apply **field allowlists, event structuring, secret exclusion, masking, and context limits** directly at producers.
- Maintain classification, provenance, and purpose bounds as events flow through collectors, queues, dashboards, exports, and backups.
- Design access control, retention, deletion, incident response, and end-to-end testing for logging policies.

## 1. Why Must Logging Depend on Data Labels?

Normally, a log line is emitted because engineers need to know what happened. For example, when checkout fails, a developer might dump the request object to reproduce the issue easily. Yet diagnosing "PAYMENT_TIMEOUT occurred" is very different from "storing all buyer details and tokens."

If source data is **CONFIDENTIAL** or **SECRET**, forwarding raw values into logs significantly increases risk:

- Log stores centralize events from **multiple services**, often giving broader access than the source database.
- Data may be **indexed, searched, exported, or shipped to observability vendors**.
- Logs pass through **buffers, collectors, retry queues, dead-letter queues, snapshots, and backups**.
- Deleting records from the primary application may **leave copies lingering in logs**.
- Logs emit across **happy paths, error paths, and debug modes**, where control gaps are most common.

For example, the checkout service is authorized to read a customer's address for delivery. SREs need to observe payment errors, yet **do not need the delivery address**. Logging everything read in memory partially defeats database access restrictions via the logging path.

**Core Principle:** Data existing in a service's memory **does not mean** it is permitted to appear in that service's logs.

### 1.1. What Do Labels Decide?

A label helps answer three sets of questions:

1. **Protection level:** is the asset or field labeled PUBLIC, INTERNAL, CONFIDENTIAL, SECRET, or equivalent per taxonomy?
2. **Data category:** is it email, address, financial details, credentials, strategic documents, or operational metadata?
3. **Handling restrictions:** may this category appear raw in logs, go to vendors, or require encryption, masking, TTLs, or special view rights?

Logging policies must weigh both **classification level** and **data category**. Access tokens may require **never logging raw values**, regardless of whether the internal tier is called SECRET. Conversely, not every INTERNAL attribute needs masking; a **stable error code** is often appropriate to log.

## 2. Distinguishing Source Labels from Log Entry Labels

There are two related but distinct labels.

**Source label** describes the sensitivity of the original data: e.g., column `customer_email` carries category `PERSONAL_CONTACT` and level `CONFIDENTIAL`.

**Event or log asset label** describes the protection level of **the data actually written out** after filtering and transformation. An event containing only error code, duration, and a securely issued correlation ID may carry a different level than the original request. Even so, the event must be evaluated for **linkability, retained attributes, and recipients**.

| Input | Logging Output | Assessment |
|---|---|---|
| Request with email, address, and order ID | Error code, route template, duration | May lower sensitivity if correlation ID reveals no extra data |
| Request with access token | Raw token in log | Unacceptable even if log storage is encrypted |
| CONFIDENTIAL user profile | Account ID in audit | Still linkable to an individual; needs fitting classification and access control |
| SECRET document | `"document_view_denied"` string and asset reference | May suffice for monitoring, though the reference also needs protection |
| Transaction table | Aggregated error counts per minute | Aggregation can reduce risk; check small groups |
| Ticket content | Exception message containing entire text | Effectively creates a copy of source data; must be prevented |

**Do not automatically assign logs the same level as sources** when logs hold minimal signals, yet **never automatically downgrade logs to PUBLIC** just by stripping user names. Evaluate output content and real linkability.

### 2.1. When Must Labels Inherit?

- **Raw copies:** if logs contain original values, corresponding labels and safeguards must persist or equivalent controls must apply. Better yet, avoid raw copies.
- **Pseudonymization:** if mapping tables remain or values link back to users, data remains sensitive.
- **Aggregation:** lower levels may be considered only after checking group size, granularity, and auxiliary sources.
- **Derived events:** events generated from sensitive data should track **transformation type, purpose, and origin** for auditing and lifecycle handling.
- **Unknown source:** without known provenance or labels, never permit logging raw payloads by default.

Persistent labels are a governance requirement; for logs specifically, **producer schema policies** can drop prohibited fields upfront instead of attaching labels to every byte.

## 3. Different Log Types and Purposes

You cannot apply a "log everything" rule or one universal TTL across all telemetry signals.

| Signal | Typical Purpose | Minimal Data to Consider | Risk |
|---|---|---|---|
| **Application log** | Track errors and execution flows | Event name, service, error code, route template, request ID | Printing request/response bodies |
| **Security event** | Detect anomalous activity | Action type, outcome, appropriate actor reference, timestamp | Concentrating identifiers, IPs, devices |
| **Audit log** | Trace accountable actions | Actor, action, asset reference, outcome, policy version | Exposing personal metadata, tampering/deletion of trails |
| **Metric** | Measure performance and errors | Counters, histograms, status buckets, bounded labels | User IDs/emails in metric labels |
| **Distributed trace** | Diagnose request paths | Trace/span ID, duration, operation, status | Sensitive headers, queries, baggage, or payloads |
| **Crash report** | Investigate severe failures | Error code, version, minimized stack trace | Memory dumps, env vars, credentials |
| **Debug capture** | Reproduce specific bugs | Purpose-scoped targeted data | Broad activation without expiry or access limits |
| **Access log** | Observe network/API traffic | Route pattern, status, reduced-detail source when fitting | URLs with tokens or unneeded IPs/IDs |

Audit logs may require **integrity, tamper resistance, and access controls** distinct from application logs, yet must still minimize content. "Needed for audit" never justifies logging passwords or full customer objects.

### 3.1. Separate Purposes Rather Than Free Reuse

Logs collected for latency diagnostics are not automatically approved for building ad profiles. Reuse for new purposes requires evaluating compatibility, applicable conditions, recipients, and minimal data. Without sufficient basis, halt or escalate the new flow for approval.

## 4. Logging Policy Matrix by Classification Tier

Each organization needs a clear taxonomy and authority. The table below is a **design template**, not a universal mandate for every system.

| Source Level | Log Raw Value | Replace with Minimal Signal | Export to Vendor | General Requirements |
|---|---|---|---|---|
| **PUBLIC** | Only if serving approved logging purpose | Preferred | Per contract/policy | Avoid excess data, bound retention |
| **INTERNAL** | Per allowlist and necessity | Preferred by default | Approved recipients required | Fitting permissions, encryption, and audits |
| **CONFIDENTIAL** | Do not log sensitive raw fields by default | Reduce/mask fields per policy | Review recipient, purpose, and conditions | Need-to-know, export limits, separate retention |
| **SECRET** | Never log raw secrets; emit safe event metadata only | Mandatory replacement event design | Block shipping SECRET content by default without dedicated approval and safeguards | Strict protection, schema checks, leak prevention |
| **UNKNOWN/UNCLASSIFIED** | Never log raw when unverified | Permitted operational metadata only | Do not expand sharing | Quarantine/route to review workflow |

Actions must weigh **category and purpose** alongside level:

- **ACCESS_TOKEN / PASSWORD / PRIVATE_KEY / OTP:** raw values prohibited by policy, even in tightly restricted logs.
- **PERSONAL_CONTACT / PRECISE_LOCATION / SENSITIVE_FREE_TEXT:** never log plaintext in diagnostic logs by default; genuine investigative needs require a separate workflow.
- **BUSINESS_IDENTIFIER:** a reference ID may be used for traceability, checking linkability to personal data.
- **ERROR_CODE / ROUTE_TEMPLATE / DURATION_MS:** typically suitable if free of sensitive content and inside approved schemas.
- **PAYLOAD / HTTP_HEADERS / RAW_URL / EXCEPTION_MESSAGE:** never log wholesale; extract allowlisted components only.

**Distinction:** source code cannot tell PUBLIC from INTERNAL by data type alone. Labels must come from verified schemas, catalogs, annotations, or metadata; client-supplied claims must never set a lower label.

### 4.1. Why "Encrypting Logs" Is Not Enough

Encrypting logs at rest and in transit lowers unauthorized read risk. It **does not fix over-collection**, prevent authorized log viewers from reading payloads, govern vendors, or shorten excessive retention. For technical secrets, once logged, organizations may have to evaluate **revocation/rotation** even after encrypting or deleting log entries.

## 5. Workflow from Data Labels to Permitted Log Events

Flows should rely on **pre-designed safe log schemas**, not collecting everything and filtering later.

~~~mermaid
flowchart TD
    A["App processes source data"] --> B["Trusted label source: schema/catalog/policy"]
    B --> C["Identify event and logging purpose"]
    C --> D["Select fields via allowlist"]
    D --> E{"Field in prohibited category?"}
    E -- "Yes" --> F["Drop or substitute safe event code"]
    E -- "No" --> G["Check classification, category, context"]
    G --> H{"Need transform or granularity reduction?"}
    H -- "Yes" --> I["Mask/aggregate/tokenize per policy"]
    H -- "No" --> J["Write approved field"]
    F --> K["Minimal structured event"]
    I --> K
    J --> K
    K --> L["Final schema validation"]
    L --> M{"Schema/policy valid?"}
    M -- "No" --> N["Drop field/event; emit safe error code"]
    M -- "Yes" --> O["Controlled collector and log store"]
    O --> P["View rights, export, retention, and deletion"]
~~~

The diagram illustrates defense in depth. Still, **sensitive data removal must take effect before data leaves the application**. Collectors act only as a secondary defense. Once request bodies reach an observability vendor, dashboard filtering arrives too late.

### 5.1. Define Events First, Not Object Dumps

Instead of passing full request objects to a logger, define event names and diagnostic fields:

- **checkout_payment_timeout:** route template, error code, service version, safe correlation ID, duration.
- **access_denied:** policy ID, action type, resource reference, outcome, controlled actor reference.
- **scheduled_deletion_completed:** asset class, job ID, processed record count, timestamp, status—never the deleted records.
- **customer_export_rejected:** recipient category, purpose ID, rule ID, and rejection reason—never the rejected file contents.

Event names and schemas form part of the **data contract**. Every added field warrants an impact check, since adding `customer_email` can alter classification and permissions across the entire logging pipeline.

## 6. Designing Field Allowlists and Category Prohibitions

A **field allowlist** lists exact fields permitted in a log type under specific conditions. It is safer than rules that merely "mask words like password or token" and log everything else, as SDKs and apps constantly introduce new fields.

Examples:

| Event Type | Allowed Fields | Excluded Fields |
|---|---|---|
| HTTP completion | `service`, `route_template`, `method`, `status_class`, `duration_ms`, `request_id` | `raw_url`, `query`, `headers`, `cookies`, `body` |
| Authentication failure | `event_name`, `failure_code`, `timestamp`, policy-compliant `actor_ref` | `password`, `otp`, `access_token`, `session_cookie` |
| Order processing error | `order_event_ref`, `error_code`, `retry_count`, `duration` | `full_order`, `address`, `email`, `payment credentials` |
| Data export audit | `asset_id`, `purpose_id`, `actor_id`, `recipient_id`, `policy_version`, `decision` | export contents, full customer lists |
| Delete job status | `job_id`, `asset_id`, `affected_count`, `result`, `timestamp` | record payload, tokens, deleted content |
| DB query failure | operation name, error class, `query_template_ref` | SQL parameters and real data values |

### 6.1. Free-Text Fields Are High-Risk Zones

Fields such as `message`, `description`, `notes`, `exception_message`, `sql_error`, and `stack_context` can hold arbitrary values. If a library builds an error message embedding input values, logging raw exceptions can leak data even when application code never logs the request body.

A safe design should:

1. Standardize **error codes** and error categories.
2. Strip or omit input values from messages before logging.
3. Provide references to investigate inside authorized source systems rather than copying payloads into logs.
4. Test validation, API, ORM, SDK, queue, and retry error paths.
5. Restrict special debug modes to genuine need, proper authority, and bounded windows.

### 6.2. URLs, Headers, and Trace Baggage

- **Raw URLs** can carry tokens or emails in query strings. Log route templates like `/orders/{orderId}` instead of full URIs.
- **HTTP headers** can contain `Authorization`, `Cookie`, `Set-Cookie`, API keys, or sensitive internal headers. Never dump full header maps.
- **Trace baggage and span attributes** propagate across services; keep emails, tokens, and transaction contents out.
- **Metric labels** must exclude user IDs, emails, session IDs, or request IDs, which explode cardinality and create linkable datasets.
- **Crash dumps and memory snapshots** can hold in-memory secrets; give them separate access controls and retention rather than treating them as ordinary logs.

## 7. Label Metadata and Sample Policy Configuration

A policy can map **data category**, sensitivity tier, and logging purpose to actions. The YAML below is an **illustrative internal model**, not syntax for a specific logging tool or policy engine.

~~~yaml
policy_id: LABEL_BASED_LOGGING_V1
owner: security-observability-governance
scope:
  environments: [production, staging]
  event_types: [application, audit, security, trace]

label_source:
  trusted: [approved_schema_registry, data_catalog, verified_annotations]
  reject_client_supplied_downgrades: true
  on_unknown_label: DROP_FIELD_AND_REVIEW

default_handling:
  raw_payload_logging: forbidden
  structured_event_allowlist: required
  raw_header_logging: forbidden
  raw_url_query_logging: forbidden
  no_sensitive_value_in_error_logs: true
  collector_revalidation: required

category_rules:
  ACCESS_SECRET:
    value_action: DROP
    never_log_raw: true
  PERSONAL_CONTACT:
    value_action: DROP
    replacement: use_approved_event_reference
  FINANCIAL_DETAIL:
    value_action: DROP
    replacement: use_result_code
  BUSINESS_IDENTIFIER:
    value_action: CONDITIONAL
    required:
      - approved_purpose
      - least_privilege
      - bounded_retention
  OPERATIONAL_STATUS:
    value_action: ALLOW_IF_SCHEMA_APPROVED

classification_rules:
  PUBLIC:
    output_requires_minimization: true
  INTERNAL:
    event_allowlist_required: true
  CONFIDENTIAL:
    no_raw_value_by_default: true
    export_review_required: true
  SECRET:
    no_raw_value: true
    secret_material_prohibited: true
  UNKNOWN:
    no_raw_value: true
    review_required: true

destinations:
  standard_app_logs:
    accepted_event_schemas:
      - http_request_completed_v2
      - checkout_error_v3
    access_policy_ref: OPS_LOG_READ_V2
    retention_policy_ref: APP_LOG_SHORT_TERM_V2
  security_audit:
    accepted_event_schemas:
      - data_access_decision_v2
      - privileged_action_v1
    access_policy_ref: SECURITY_AUDIT_READ_V2
    integrity_policy_ref: AUDIT_IMMUTABILITY_V1
    retention_policy_ref: SECURITY_AUDIT_V2

governance:
  review_on_schema_change: true
  review_on_new_recipient: true
  review_on_new_purpose: true
  audit_policy_version: true
~~~

**Key point:** setting `PERSONAL_CONTACT` to `DROP` does not mean no event about user activity can be logged. You can log **event codes and controlled references** without logging plaintext emails. For audits needing actor attribution, pick an actor reference fitting purpose, permissions, and retention.

### 7.1. Layering the Policy

Structure responsibilities across:

1. **Classification registry:** confirms category, level, source, policy version.
2. **Logging schema registry:** defines allowed events and fields.
3. **Policy decision:** selects DROP, MASK, AGGREGATE, REFERENCE_ONLY, or ALLOW by purpose and destination.
4. **Policy enforcement:** SDK/logger, instrumentation, collector, query gateway, export.
5. **Retention/lineage registry:** tracks storage locations, copies, TTLs, and deletion requests.

When a layer fails or lacks metadata, the system should **never emit raw sensitive data**. Omitting sensitive details need not blind diagnostics: emit a safe failure event with cause codes and controlled correlation IDs.

## 8. Spring Boot Example: Safe Logging via Event Contracts

Spring Boot can use SLF4J and observability tooling to emit logs. This example **does not assume any logging library auto-detects labels**; it demonstrates **deliberately constructing logs with only required fields** instead of printing entire requests.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class CheckoutTelemetry {
    private static final Logger log =
            LoggerFactory.getLogger(CheckoutTelemetry.class);

    public void paymentTimeout(
            String trustedCorrelationId,
            long elapsedMillis,
            int retryCount) {
        // Correlation ID generated and verified by backend, not raw URL.
        log.warn(
            "event=checkout_payment_timeout " +
            "route=POST_/checkout " +
            "error_code=PAYMENT_TIMEOUT " +
            "correlation_id={} duration_ms={} retry_count={}",
            trustedCorrelationId,
            elapsedMillis,
            retryCount
        );
    }
}
~~~

This snippet imposes deliberate limits: no email, card number, order object, request body, token, or raw exception. In real applications, `trustedCorrelationId` must be issued or verified at a trust boundary, bounded in size/format, and never treated as a credential.

**Unsafe** coding patterns pass full business objects or concatenate sensitive values into log calls:

~~~java
// Example to AVOID.
log.error("Checkout failed. request={}", checkoutRequest);
log.debug("Authorization: {}", authHeader);
~~~

Even when `DEBUG` is disabled, such code is easily toggled on during incidents or captured by other instrumentation. Keeping raw data out of sensitive log calls eliminates exposure by design.

### 8.1. Architectural Hints for Logging Libraries

An internal logging library can expose event-oriented methods like `logHttpResult`, `logSecurityDecision`, and `logDeletionJobStatus` accepting typed safe fields rather than arbitrary Maps.

Outputs can use JSON structured logging with `event_schema_version`. A runtime validator compares fields against approved schemas and drops unlisted fields before serialization.

**Never flatten every field into a generic String for "easy logging."** Doing so erases category/type information and makes it harder for scanners to spot secrets embedded inside free-form text.

## 9. Pseudocode: Producer-Side Label Decisions

~~~text
emitLogEvent(eventType, trustedActor, candidateFields, purpose):
    schema = approvedEventSchemas.get(eventType)
    if schema is missing:
        emitMinimalInternalFailure("UNKNOWN_LOG_EVENT_SCHEMA")
        return

    if not approvedLoggingPurposes.contains(eventType, purpose):
        emitMinimalInternalFailure("UNAPPROVED_LOGGING_PURPOSE")
        return

    safeFields = {}
    for field in candidateFields:
        if not schema.allows(field.name):
            continue

        label = trustedLabelRegistry.resolve(
            field.sourceAssetId, field.fieldPath, field.sourceVersion
        )

        if label is missing or label.state != VERIFIED:
            recordMetadataReviewNeeded(field.name)
            continue

        decision = loggingPolicy.decide(
            eventType, purpose, field.name, label, schema.destination
        )

        if decision.action == DROP:
            continue
        if decision.action == REFERENCE_ONLY:
            safeFields[field.name] = verifiedOpaqueReference(field)
        if decision.action == MASK:
            safeFields[field.name] = policyApprovedMask(field, decision)
        if decision.action == ALLOW:
            safeFields[field.name] = validateBoundedSafeValue(field)

    validateSchemaAndLimits(eventType, safeFields)
    emitStructuredEvent(eventType, safeFields, loggingPolicy.version)
~~~

This is pseudocode, not a drop-in solution. Production deployments must handle **logger failure paths**, event size limits, concurrency safety, version consistency, label read permissions, performance, and keeping telemetry issues from halting business workflows.

An essential rule: **never send `candidateFields` containing sensitive values to an external collector awaiting filtering**. `DROP` decisions must execute **before data crosses an unauthorized transmission boundary**.

### 9.1. Understanding "Fail Closed" in Logging

In this context, failing closed primarily means **emitting no raw data when labels are missing, policies are missing, or serializers fail**. Depending on business criticality, systems may:

- Drop sensitive fields and emit a minimal event.
- Quarantine unverified events in a trusted zone with dedicated permissions and TTL if genuinely needed.
- Block high-risk operations when mandatory audits cannot be recorded safely, per approved design and requirements.
- Alert on-call using payload-free error codes.

Do not assume "fail closed" always requires **halting the entire service** on log-store hiccups; assess availability requirements, fault tolerance, audit criticality, and security risk per flow.

## 10. Structured Logs, Correlation IDs, and Data Linkage Risks

Structured events control fields better than free-form strings. JSON example:

~~~json
{
  "event_schema": "checkout_error_v3",
  "timestamp": "2026-11-30T09:35:00Z",
  "service": "checkout-api",
  "route_template": "POST /checkout",
  "error_code": "PAYMENT_TIMEOUT",
  "http_status": 504,
  "duration_ms": 315,
  "correlation_id": "req-demo-a81c",
  "policy_version": "LABEL_BASED_LOGGING_V1"
}
~~~

All values are **illustrative data**.

Correlation IDs help link events across services without logging emails. Yet when joined against source systems, correlation IDs **can still trace back to individuals**. Therefore:

- Generate unpredictable IDs containing no direct identifiers.
- Avoid using session tokens, access tokens, phone numbers, or emails as correlation IDs.
- Restrict permissions to join logs with source data.
- Set fitting retention and control exports of correlation ID lists.
- Ensure no secrets enter baggage or header propagation.

**Pseudonymization does not mean anonymous data.** Linkable data still requires governance and protection.

## 11. Label-Based Logging Across Collectors, Traces, and Metrics

Distributed observability has multiple tiers. If producers emit sensitive data, dashboard filters cannot scrub intermediate hops.

~~~mermaid
flowchart LR
    A["App with field labels"] --> B["Safe event builder + allowlist"]
    B --> C["Trusted telemetry collector"]
    C --> D["Schema validation + backup redaction"]
    D --> E["Log backend"]
    D --> F["Trace backend"]
    D --> G["Security audit storage"]
    E --> H["Permissioned query / dashboard"]
    F --> H
    G --> I["Authorized audit reviewer"]
    E -. "Backup / cold tier" .-> J["Copies with retention"]
    C -. "Buffer / DLQ" .-> K["Protected queue"]
    H --> L{"Export to recipient?"}
    L -- "Not allowed" --> M["Block"]
    L -- "Approved" --> N["Minimal share + audit"]
~~~

Control points:

- **Producer:** construct minimal events only; drop prohibited fields at source.
- **Collector:** validate schemas, catch new fields, check policy metadata, handle errors without dumping raw events.
- **Storage:** segregate logs of differing sensitivity where needed, enforce access controls and encryption.
- **Query:** limit access by duty, time window, and fields; audit sensitive queries/exports.
- **Export:** evaluate purpose, recipient, applicable contracts/conditions, and deletion capability at destination.
- **Queue/DLQ:** prevent retries or parse failures from persisting unfiltered raw events.
- **Backup/restore:** preserve permissions and reapply deletion/retention commands on restore.

### 11.1. Metrics Are Not Exempt from Policy

Even though metrics are numeric, **labels** such as `customer_id`, `email`, `session_id`, or parameterized URLs make metrics linkable and explode cardinality. Use route templates, HTTP status classes, coarse regions, and functional groups.

**Avoid:**

~~~text
api_requests_total{customer_email="person@example.invalid",path="/orders/314159"}
~~~

**Prefer:**

~~~text
api_requests_total{route="/orders/{orderId}",method="GET",status_class="2xx"}
~~~

### 11.2. Sampling Does Not Legitimize Prohibited Data

Sampling 1% of traces does not solve a trace carrying a private key or token. Strip sensitive fields **before sampling or before storage/transmission in unauthorized locations**. Tail sampling may require buffering during evaluation, so govern buffer locations and lifetimes as well.

## 12. Audit Logs: Preserving Evidence While Minimizing Data

Audit logs differ from debug logs because they trace **who accessed, modified, exported, or deleted data**. Even audits should record **decision metadata**, not copies of the accessed asset's content.

Example event:

~~~json
{
  "event_name": "classified_data_export_denied",
  "timestamp": "2026-11-30T09:40:00Z",
  "actor_ref": "staff-demo-27",
  "asset_id": "commerce/orders",
  "classification": "CONFIDENTIAL",
  "purpose_id": "monthly_order_statistics",
  "recipient_ref": "external-destination-demo",
  "policy_id": "DATA_EXPORT_POLICY_V3",
  "decision": "DENY",
  "reason_code": "FIELD_OUTSIDE_APPROVED_PURPOSE"
}
~~~

This event excludes customer emails, order records, and rejected export payloads.

Audits also require:

1. Authenticated event emitters; prevent users from forging actor or decision fields.
2. Integrity protection and policy-controlled restrictions on altering/deleting trails.
3. Time synchronization and distinguishing event time from ingest time.
4. Restricted query, download, and export permissions on audits.
5. Retention aligned with purpose, active requirements, and investigation needs—not kept forever by default.
6. Detection of missing audits, dropped events, or stalled pipelines.

An audit policy may require a different duration than application logs. Do not impose one universal day count across all regulations or organizations.

## 13. Retention by Log Type, Level, and Purpose

**Classification level** defines protection strength, whereas **retention** follows purpose, obligations, and lifecycle. There is no rule that "SECRET always stays longest" or "PUBLIC always stays shortest."

The table below gives **illustrative operational design examples**, not legal mandates:

| Asset | Purpose | Illustrative Duration for Evaluation | Notes |
|---|---|---|---|
| Minimal application log | Near-real-time error diagnostics | 7 days | Limit fields and viewer access |
| Filtered trace | Distributed request analysis | 72 hours | Sampling and baggage control |
| Aggregated metric | System trend measurement | 90 days | Avoid identifying labels; check small groups |
| Security event | Investigating anomalous activity | Per specific need/assessment | Narrow permissions and periodic review |
| Audit log | Tracing accountable actions | Per confirmed policy/obligations | Integrity, justified preservation |
| Special debug capture | Reproducing a specific bug | Very short, per incident approval | Auto-disable and delete once resolved |

Before enforcing, define **anchor timestamps** (event time vs. ingest time), storage locations, copies, cold storage, exports, exceptions, and purge evidence.

### 13.1. Deletion Rules Apply Beyond the Primary Store

Logs can reside in:

- Structured log stores and trace stores.
- Buffers, local files, container logs, and node log rotations.
- Queues, retries, dead-letter queues.
- CSV exports, dashboard snapshots, incident attachments.
- Observability vendors and dependent replicas.
- Backups, cold archives, and test data.

When valid deletion requests arrive or retention expires, identify which copies fall in scope and how they are handled. Never claim "deleted from all systems" merely because a dashboard search returns nothing.

### 13.2. Backups, Restores, and Legal Holds

Backups may not support immediate per-event deletion. Document rotation cycles, access rights, usage limits, and how **deletions are reapplied on restore**. Where evidence preservation or legal holds apply, require a documented basis, owner, scope, and review deadline. Never hold all logs indefinitely just because an investigation might arise.

## 14. When Extended Logging Is Needed for Debugging or Investigation

During difficult incidents, engineers may request enabling `DEBUG` or raw payload capture. Distinguish **log level** (`INFO`/`DEBUG`/`ERROR`) from **data classification level** (`INTERNAL`/`CONFIDENTIAL`/`SECRET`): the two are not synonymous.

Raising log levels can emit sensitive fields if code or SDKs lack safeguards. Therefore:

1. Identify the exact failure and minimal data needed to diagnose it.
2. Try **expanded event schemas that still exclude prohibited data**.
3. Consider real sensitive data only with fitting purpose, processing conditions, and formal approval; prefer verification methods avoiding copies.
4. Scope tightly by service, user, timeframe, account subset, and destination.
5. Protect the receiving store separately for high sensitivity; never push into general central logs.
6. Set **automatic expiration**, an owner, and pre-/on-expiry review.
7. Verify and delete debug captures, exports, buffers, and snapshots once purpose ends per policy.
8. Audit toggle configuration changes without pasting payloads into tickets.

**Never treat `DEBUG` as a default exception to log credentials, OTPs, private keys, or passwords.** Such categories must be excluded or diagnosed via mechanisms that never expose secret values.

## 15. Procedure When Sensitive Data Leaks into Logs

Suppose a middleware bug causes access tokens to be written into traces shipped to an observability vendor.

A responsible response workflow:

1. **Verify the signal:** data category, originating path, app version, time range, and destinations; avoid copying real values into investigation channels.
2. **Stop further emission:** fix instrumentation or config, drop the field at producer; add defensive collector rules.
3. **Restrict access:** temporarily narrow permissions on affected log assets and block further exports as needed.
4. **Determine scope:** log stores, trace backends, buffers, DLQs, backups, dashboards, downloaded files, and vendors.
5. **Handle secrets:** assess token validity, potential misuse, and revocation/rotation needs per runbook.
6. **Assess obligations:** security, data owner, and privacy/legal coordinate to verify applicable conditions and duties; do not jump to legal conclusions unilaterally.
7. **Handle copies:** request purges/retention actions per capability and obligations; confirm vendor responses.
8. **Follow up:** add regression tests, schema allowlists, detection alerts, and audit policy updates.

**Merely raising a log's label to SECRET or masking tokens in the UI does not undo transmission.** Likewise, deleting a log line does not invalidate an exposed credential. Hence preventing **unnecessary data emission upfront** usually delivers the highest value.

## 16. Policy Governance: Owners, Reviews, and Changes

| Role | Responsibility |
|---|---|
| **Data owner** | Defines data categories, purpose, business-required log scope, and fitting retention |
| **Security owner** | Validates risk, label-based logging actions, access, export, and security exceptions |
| **Privacy/legal** | Clarifies conditions, obligations, and limits on personal or contractual data |
| **Observability/platform owner** | Implements schemas, collectors, access controls, storage, monitoring, and purges |
| **Service engineering owner** | Emits minimal producer events only; tests instrumentation and error paths |
| **Data steward/catalog owner** | Maintains taxonomy, provenance, versions, and label mappings |
| **Authorized incident/risk owner** | Decides response measures or residual risk within delegated authority |

### 16.1. Which Changes Must Trigger a Review?

- Adding new fields to structured logs or traces.
- Adding SDKs, auto-instrumentation, crash reporters, or RUM.
- Enabling request/response capture, raw exception logging, or `DEBUG` in production.
- Changing taxonomy, label sources, or data asset structures.
- Shipping logs to new vendors, new regions, or granting access to new teams.
- Repurposing audit/security telemetry for different analytics.
- Changing retention periods, backups, cold archives, or deletion mechanisms.
- Adding export features, bulk queries, or joins with identifying data.
- Discovering credentials, personal info, or unapproved data in logs.

Changes that risk weakening safeguards require security review and technical verification before deployment. New policy versions must not automatically make older logs less sensitive.

## 17. Testing Label-Based Logging

Testing must cover **producers, collectors, backends, dashboards, exports, and deletion**, not merely unit-testing one redaction helper.

| Scenario | Test Data / Method | Expected Result |
|---|---|---|
| SECRET in source field | Use synthetic credential in test request | Value never enters app logs, traces, metrics, or errors |
| UNKNOWN label | New field lacking trusted metadata | Raw value omitted; review alert triggered |
| Client spoofs low label | Send `classification=PUBLIC` in request | Cannot downgrade source label |
| Allowlist | Add `extra_field` to event | Field omitted from serialization or event rejected |
| HTTP URL | Request with query string holding test markers | Route template logged only; no query string |
| HTTP headers | Send synthetic `Authorization`/`Cookie` | Values never written at any tier |
| Request body | Trigger validation error with test data | Body and sensitive fields omitted |
| Exception message | Exception embeds sensitive test marker | Logs use safe error code/class only |
| Metric cardinality | Send multiple synthetic user IDs | Metric labels exclude personal IDs |
| Trace baggage | Propagate sensitive field across hops | Prohibited fields neither forwarded nor logged |
| Collector parse error | Emit malformed schema event | Collector error logs omit payload dump |
| DLQ / retry | Simulate unavailable backend | Buffers/DLQs do not become raw sensitive stores |
| Audit | Execute denied export | Logs actor ref, asset, purpose, decision—not dataset |
| Unauthorized user | Query CONFIDENTIAL logs from regular account | Denied with fitting audit |
| Export to new vendor | Switch destination outside policy | Blocked or routed to review |
| Temporary DEBUG enabled | Raise log level on test fixture | Prohibited fields still absent |
| Policy version change | Introduce event schema V2 | Impact detected; version recorded in audits |
| Aggregated group | Metric with tiny group size | Inference risk assessed; not auto-published |
| Retention expiry | Test data reaches expiry | Primary store and in-scope copies disposed |
| Backup restore | Restore snapshot containing deleted logs | Retention/deletion and access controls reapplied |
| Secret leak incident | Simulate synthetic token appearing in trace | Detected, source halted, remediation and post-check verified |
| Test data | Build staging and demo dashboards | No unauthorized copying of sensitive production logs |

### 17.1. Writing Valuable Regression Tests

Create recognizable **synthetic canary strings** such as `DEMO_TOKEN_NEVER_REAL` and `DEMO_PERSON_CONTACT`; then inspect **where logs actually land** (log store/trace backend/test collector), not only in-memory app buffers.

Test across:

- `INFO`, `WARN`, `ERROR`, and `DEBUG` levels.
- Happy paths and error paths.
- HTTP clients, database drivers, message handlers, gateways, and schedulers.
- Auto-tagging SDKs and exception handlers.
- Collector retries, queue overflows, and exporter failures.
- Multiple environments and releases.

Never put real tokens or real user data into fixtures. Failing tests must emit traceable errors without leaking test values into public CI output.

## 18. Metrics for Evaluating Policy Effectiveness

| Metric | Meaning |
|---|---|
| Percentage of event schemas with approved owners and purposes | Logging governance maturity |
| Percentage of fields with category/level and trusted label sources | Label-driven decision readiness |
| Count of out-of-allowlist fields detected or blocked | Schema drift and control strength |
| Count of synthetic canaries leaking into collectors/backends | End-to-end test effectiveness |
| Count of credential/PII log incidents and time to remediate | Real-world exposure risk |
| Percentage of vendor log flows reviewed | Recipient and purpose governance |
| Percentage of log viewers with job-aligned permissions | Least privilege |
| Percentage of log assets with inventoried retention and copies | Lifecycle manageability |
| Purge backlog, retry errors, and overdue copy counts | Deletion effectiveness |
| Count of debug captures running past expiry | Over-collection risk |
| Percentage of releases tested for error/SDK changes | Change coverage |
| Percentage of sensitive queries/exports audited | Traceability and accountability |

Never treat "no PII detected in logs" as absolute safety: detectors may miss unsupported formats, secondary sources, or subsystems. Combine schemas, tests, live verification, and anomaly investigation.

## 19. Common Mistakes

1. **Labeling data, then logging full payloads.** Labels alone do not stop data replication.
2. **Redacting only at the dashboard.** Data already entered collectors, backends, and vendors.
3. **Encrypting logs and allowing anything to be logged.** Encryption fixes neither over-collection nor viewer over-privilege.
4. **Equating `DEBUG` log level with classification level.** Enabling `DEBUG` never exempts secret policies.
5. **Denylisting only a few field names.** Sensitive data surfaces under alternate names, raw exceptions, and object dumps.
6. **Ignoring URLs, headers, and trace baggage.** Frequent vectors for tokens and contact details.
7. **Using user IDs/emails as metric labels.** Creates identifiable datasets and explodes cardinality.
8. **Assuming sampling lowers sensitivity.** A single sampled trace can still carry a token.
9. **Assuming every audit needs original payloads.** Audits mainly need event, subject, action, asset, and decision.
10. **Using client-supplied labels to allow raw logging.** Senders can forge untrusted low levels.
11. **Leaving collector error paths unprotected.** Parse errors, DLQs, or retries can store rejected events raw.
12. **Neglecting schema versioning.** SDK updates silently add unreviewed fields.
13. **Merging audit and application log retention.** The two serve different purposes and obligations.
14. **Deleting only from the primary log store.** Copies, backups, exports, or vendors may retain entries.
15. **Detaching logging from purpose.** Using security logs for marketing analytics without review.
16. **Pasting real data into leak investigation tickets.** Spawns yet another sensitive copy.
17. **Failing to measure log query/export access.** Log viewers often outnumber source-database readers.
18. **Lacking safe fallbacks when policy is unavailable.** Systems fall back to raw logging "to avoid losing logs."

## 20. Lab Exercise: Building a Label-Based Logging Policy

**Context:** A booking platform uses a Spring Boot API, PostgreSQL, gateway, message broker, and a vendor-operated observability tool. Source assets include:

- **appointments:** `appointment_id`, `email`, `phone`, `appointment_time`, `notes`, `status`.
- **payment_events:** `transaction_ref`, `result_code`, `payment_token_ref`, `amount`.
- **auth_events:** `actor_ref`, `login_result`, session token used solely during authentication.
- **support_attachments:** PDFs/images/free-text notes potentially holding unexpected data.
- **technical_metrics:** latency, error counts, and route templates.

Currently the API logs entire requests on failure, the gateway logs full URLs with queries, traces include headers, and one metric uses a `customer_id` label. SREs need errors and latency, security needs data-access trails, and the observability vendor stores telemetry in another environment.

Complete the following:

1. Inventory sources and propose **preliminary categories/levels** for relevant fields; note missing facts needed to confirm.
2. Define at least three concrete logging purposes: error diagnostics, performance measurement, and access auditing.
3. Design a **level + category -> logging action matrix** for `PUBLIC`/`INTERNAL`/`CONFIDENTIAL`/`SECRET`/`UNKNOWN`; explain why passwords and tokens must be excluded even from restricted log stores.
4. Write schemas for **appointment_update_failed** and **classified_data_export_denied** containing only minimal fields for remediation or auditing.
5. Write a concise YAML policy covering allowlists, prohibited categories, destinations, read permissions, policy version, and retention policy reference.
6. Propose replacing request-body logging with event codes, route templates, correlation IDs, and duration info; note correlation ID linkage risks.
7. Diagram the pipeline from producer through collector, retry/DLQ, backend, dashboard, vendor, export, and backup; mark enforcement and verification points.
8. Propose distinct policies for application logs, security events, audits, metrics, and traces. Never apply one shared TTL without assessing purpose.
9. Design a bounded debug workflow when developers ask to log extra details; identify approver, expiry, and auto-disable conditions.
10. Write at least ten tests covering URL queries, headers, bodies, exceptions, `UNKNOWN` labels, new schemas, metric labels, audits, access permissions, and restores.
11. Simulate a synthetic token leaking into vendor traces; outline containment, copy checks, revocation evaluation, and follow-up without using real credentials.
12. Explain how to evaluate effectiveness via schema-compliant event rates, PII/secret incidents, export permissions, purge backlogs, and regression test coverage.

**Guidance:** Diagnostic logs need only event name, route template, error code, duration, status, and a safe correlation ID. Audits may need actor reference, asset, action, and decision—never asset contents. Label rules must come from trusted sources; undetermined fields must never enter raw logs automatically. Whenever SDKs/collectors change, tests must inspect data arriving at the backend, not just in-app filter return values.

**Key takeaway:** *Label-based logging policy* converts classification labels and data categories into **enforceable logging rules**. Controls must begin at the producer, prioritizing **not logging unneeded data**, enforcing schema allowlists, excluding technical secrets, scoping permissions and purposes, protecting collectors/copies, and managing retention and deletion. Accurate labels in a catalog only matter when logs, traces, metrics, audits, and exports **comply and are verified in practice**.
