# Label-based log retention: classifying, retaining, and deleting telemetry by sensitivity and purpose

## Learning objectives

After this lesson, learners will be able to:

1. Explain what **label-based log retention** is and distinguish **log level**, **data classification label**, **purpose label**, **retention class**, and **legal hold**.
2. Translate inventory, sensitivity, purpose, processing obligations, and operational needs into a **retention policy with owner, version, scope, triggers, and deletion actions**.
3. Design **field-level/event-level classification** with provenance; handle logs mixing sensitivity levels, unknown fields, nested JSON, free text, URLs, headers, stack traces, and attachments.
4. Minimize data right at **instrumentation** prior to writing logs/traces/metrics; apply omission, redaction, pseudonymization, references, and aggregation appropriately.
5. Design a pipeline **producer -> collector/processor -> route/index -> hot/warm/cold/archive -> retention enforcement -> deletion verification**, with IAM and region controls.
6. Distinguish **logical expiration**, **index deletion**, **object deletion**, **backup retention**, **immutable/WORM storage**, **crypto-erasure**, and **legal holds**.
7. Handle **label drift, schema evolution, mixed-label records, delayed ingestion, replays, retries, DLQs, clock skew, restored snapshots, and late-arriving events**.
8. Design illustrative configs across **YAML policies, SQL metadata, Java/Spring Boot structured logging, OpenTelemetry-style processors, Mermaid**, and verification tests.
9. Track **retention compliance, excessive exposure, deletion lag, misclassifications, orphan indexes, hold status, access reviews, and residual copies** via minimal audits.
10. Practice on an Orders/Support/Payment system, including incident workflows, exceptions, positive/negative tests, and an operational checklist.

> **Core principle:** Logs and telemetry are **data copies generated during processing**, potentially as sensitive as the source database. Label-based retention must begin by **not writing unnecessary data**, then limiting **event types, fields, storage locations, readers, and retention durations**; a TTL configured on a dashboard does not prove all copies have been handled.

This lesson belongs to the **Logging and telemetry** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The module guides designing data classification and minimization policies from inventory, sensitivity labeling, purpose definition, and sharing scopes to masking, collection limits, retention, deletion, and protecting logs, backups, and test data across the full lifecycle.

**Scope and note:** Labels, retention days, and policies in this lesson are design examples only. Actual durations must rely on real purposes, applicable obligations, contracts, incident history, and data owner approvals; there is no universal lawful default day count for every business. Technical principles do not substitute for specialist legal/privacy review on evidence preservation.

## 1. What is label-based log retention?

**Log retention** defines which logs are kept, where, who can access them, for how long, and how their lifecycle ends. **Label-based** means these rules branch on **trusted labels** of the data/event, combined with purpose, source, environment, owner, and special obligations.

For example, a service emits three event types:

~~~json
{"eventType":"ORDER_STATUS_CHANGED","orderRef":"DEMO_ORDER_A","status":"SHIPPED"}
{"eventType":"SUPPORT_CASE_VIEWED","caseRef":"DEMO_CASE_A","actorRef":"DEMO_SUPPORT_A"}
{"eventType":"DIAGNOSTIC_REQUEST_CAPTURE","customerEmail":"person@example.invalid","rawRequestBody":"FAKE_PRIVACY_MARKER_A"}
~~~

The final event contains raw contact details and body content unnecessary for most operational purposes. Labeling it `HIGHLY_SENSITIVE` and putting it in another store **does not make it valid**: first ask **is logging raw permitted, or must it be stripped right at the producer?**

### 1.1. Logs are a data asset too

An event flows through SDK -> stdout/files -> agent -> queue -> collector -> SIEM/APM -> search index -> archive -> backup. Each hop may maintain **another copy** with its own IAM, encryption, retention, region, and vendor.

### 1.2. Label-based retention does not mean “shortest retention for all sensitive logs”

Security investigations may need **minimal security events** longer than ephemeral debug diagnostics, while raw secrets must **never be logged**. Durations are not inferred solely from sensitivity labels; **purpose and obligations** govern them together.

### 1.3. One label can trigger multiple obligations

For instance, a permitted event labeled `PERSONAL_CONTACT` may trigger:

- Field removal before the collector.
- Routing strictly to a restricted index.
- Requiring reviewers to hold case scope.
- Blocking export to unapproved third-party SaaS.
- Dedicated retention for the event and derived artifacts.
- Deletion propagation when purpose expires.
- Reporting residual backups/replicas.

### 1.4. Distinguishing retention from usage rights

An audit event may need **scoped preservation**, while support agents no longer have permission to read it for ticket handling. Retention never automatically grants `READ_RAW` or `EXPORT`.

## 2. Five concepts you must not confuse

| Concept | Example | What is it for? | Common mistake |
|---|---|---|---|
| **Log level** | DEBUG, INFO, WARN, ERROR | Message verbosity/severity | Thinking ERROR means retain longer and safe as public data |
| **Data sensitivity label** | PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, SECRET | Content protection tier | Treating severity as classification |
| **Event category** | SECURITY_AUDIT, BUSINESS_AUDIT, DIAGNOSTIC, ACCESS | Purpose and origin | Treating every login event as raw security evidence |
| **Retention class** | EPHEMERAL_DEBUG, OPERATIONAL, AUDIT_EVIDENCE | Approved lifecycle and duration | Letting one data label dictate days automatically |
| **Preservation/hold status** | ACTIVE_LEGAL_HOLD, INCIDENT_PRESERVE | Scoped hold when justified | Treating a hold as permission for anyone to view or reuse |

### 2.1. ERROR logs can contain secrets

An exception in a payment API can log `Authorization` headers or card data despite being `ERROR`. **Log level** describes severity, **not privacy**.

### 2.2. DEBUG does not always contain PII

A debug event holding only phase, duration, and error code can be far less sensitive than an `INFO` event dumping a full request. Never order retention strictly as `DEBUG < INFO < ERROR` without checking content.

### 2.3. Retention class does not replace sensitivity labels

A security event with retention class `AUDIT_EVIDENCE` may still carry identity references needing access controls. Classification dictates protection; retention class dictates lifecycle under policy.

### 2.4. An event can hold multiple labels

A log mixes `INTERNAL` operational metadata with a `SECRET` credential. If the credential is not stripped, the event must be governed by the **strongest protection obligation of the sensitive fields involved** or safely rejected/quarantined—never pick the lightest label.

## 3. Why is label-based retention needed?

### 3.1. If everything is retained identically

- Full request/response bodies outlive source records inside the SIEM.
- Ephemeral debug logs land in long-term cold archives.
- Environment variables, tokens, and cookies linger in error reports.
- Analysts or vendors with broad access read logs holding contacts.
- Deleted customer profiles survive inside traces/exemplars.
- Storage costs, blast radius, and deletion liability grow.

### 3.2. If everything is deleted identically

- Essential minimal evidence vanishes for security investigations.
- SREs lose visibility needed to analyze legitimate operations.
- Audit integrity breaks where policy/obligations require preservation.
- Incident responders lack provenance, actors, timestamps, and decisions.

### 3.3. Dual objective

**Data minimization:** minimize unnecessary logs, raw fields, copies, and durations.

**Accountability:** retain sufficient approved metadata/evidence to explain activity, verify access controls, and detect misuse.

Achieve both by **designing event schemas and retention by purpose**, never optimizing solely for storage cost.

### 3.4. Measuring success properly

A pipeline with fewer logs can outperform a bloated one if critical signals stay intact. A SIEM holding billions of events proves nothing about detection/forensics if real signals are drowned out or sensitive data leaks broadly.

## 4. Inventory before writing policies

Never set TTLs in Elasticsearch or cloud storage before knowing what logs contain and where they travel.

| Inventory attribute | Question |
|---|---|
| Event schema/version | Which events contain which fields? |
| Producer/service | Which workload emits them? |
| Data owner | Who approves purpose/labels? |
| Purpose | Observability, security, billing audit, debugging? |
| Sensitive fields | PII, secrets, tokens, financial refs? |
| Event label | Aggregate label per policy |
| Retention class | Which class is approved? |
| Hot/warm/cold tiers | What stays in each tier and how long? |
| Transport | stdout, files, sidecars, agents, queues? |
| Downstream sinks | SIEM, APM, metrics, warehouse, object storage? |
| Recipient/provider | Internal or third-party? |
| IAM/tenant scope | Who reads, queries, exports, deletes? |
| Time basis | event time, ingestion time, creation time? |
| Backup/replication | Snapshots, DR, immutability? |
| Deletion handler | Who purges and verifies? |
| Holds/incidents | Which cases require separate preservation? |
| Label authority | Derived from schema/registry or client? |
| Evidence | How are deletion or limits proven? |

### 4.1. Inventory along the data path

~~~mermaid
flowchart TD
    P["App / SDK / agent"] --> G["Producer field allowlist"]
    G --> C["Collector + transform + trusted labels"]
    C --> Q["Queue / retry / DLQ"]
    Q --> R["Route by policy"]
    R --> H[("Hot search / SIEM")]
    R --> W[("Warm / cold store")]
    R --> A[("Approved archive")]
    H --> X["Retention enforcement"]
    W --> X
    A --> X
    X --> V["Deletion and access verification"]
    H --> B[("Backup / snapshots")]
    A --> B
    B --> Y["Restore reconciliation"]
~~~

### 4.2. A dashboard is not the entire telemetry estate

Grafana, Kibana, APM UIs, object storage, incident tickets, and CSV exports can access different copies. Deleting an index alias does not mean snapshots or notebooks were handled.

### 4.3. Log files on hosts/containers

Deleting an event from the SIEM may leave stdout files on hosts, journald, sidecar buffers, or container filesystems intact. Inventory ingestion and spool paths too.

### 4.4. Sidecars/collectors can cross networks before redaction

If raw PII reaches an external collector/provider before index-time redaction, data **already crossed the boundary**. Enforce minimization early at producers/trusted collectors.

## 5. Designing a label taxonomy

An illustrative taxonomy:

| Label | Example | Protection direction |
|---|---|---|
| PUBLIC | Generic release marker not linked to subjects | Usable more broadly per policy |
| INTERNAL | Service health, components/versions | Internal environments only |
| CONFIDENTIAL | Internal case/action details | Narrow IAM and purpose |
| RESTRICTED_PERSONAL | Scoped contacts, location references | Minimize fields, tight access |
| SECRET | Credentials, tokens, signing keys | **Never log values**; reject/redact immediately |
| UNKNOWN | Unclassified or unreadable field | Never default PUBLIC; review/safe handling |

### 5.1. Independent data and purpose labels

~~~yaml
eventType: ORDER_ACCESS_DECISION
contentSensitivity: CONFIDENTIAL
eventPurpose: SECURITY_AUDIT
retentionClass: SECURITY_EVIDENCE_MINIMAL
~~~

An event must not receive a `retentionClass` simply because a client sent that JSON field. Producer SDKs may tag events, yet the collector/policy layer must verify provenance/schema.

### 5.2. Field labels vs. event labels

If an event contains `INTERNAL`, `RESTRICTED_PERSONAL`, and `SECRET` fields:

1. Omit or redact `SECRET` immediately.
2. Check necessity of `RESTRICTED_PERSONAL`; prefer references.
3. Recompute effective event sensitivity post-transform.
4. Route only permitted events per accurate classification/retention.

### 5.3. Labels require provenance and versioning

A field classification assigned last year may no longer hold after schema changes. Record **catalog ref, policy version, schema version, and reviewer** in the registry; you need not repeat all governance metadata on every log line.

### 5.4. Client-declared labels are untrusted

Never let a caller emit `sensitivity=PUBLIC` and push a raw session token into a public index. Enforce via server-side schemas/collectors, never trusting unverified payload claims.

### 5.5. Label collisions

When fields carry multiple labels, define **clear policy-combining rules**. Never mechanically pick the longest or shortest retention: prohibited raw data must be stripped upfront; if part of the evidence needs preservation, isolate it through an approved workflow.

### 5.6. `UNKNOWN` is a real operational state

If the classifier times out or the schema registry is down, never default to `INTERNAL` or dump indefinitely into general indexes. **Drop unnecessary raw fields, defer to a restricted expiring buffer, or reject with an audit** according to risk and policy.

## 6. Field-level classification before event-level

### 6.1. Illustrative schema

~~~json
{
  "eventType": "ORDER_STATUS_CHANGED",
  "schemaVersion": 2,
  "fields": {
    "orderRef": {"label": "INTERNAL"},
    "newStatus": {"label": "INTERNAL"},
    "customerEmail": {"label": "RESTRICTED_PERSONAL"},
    "authorizationHeader": {"label": "SECRET"}
  }
}
~~~

This schema describes labels, not a payload to emit alongside every log.

### 6.2. Field decisions

| Field | Truly needed for the event? | Illustrative action |
|---|---|---|
| `eventType` | Yes | Keep |
| Opaque `requestRef` | Yes for correlation | Keep, limit correlation scope |
| `orderRef` | Possibly | Keep scoped |
| `status` | Yes | Keep |
| `customerEmail` | Not for status changes | Omit |
| `rawAddress` | No | Omit |
| `Authorization` header | Never valid log content | Drop/redact at source |
| `exceptionClass` | Yes for diagnostics | Keep |
| `exceptionMessage` | May hold raw data | Sanitize/structured code |
| `rawHttpBody` | Usually no | Disable body capture |

### 6.3. Events spanning multiple categories

A support event mixes business metadata with a subject reference. Emit two representations: a PII-free **operational summary** for dashboards and a **scoped case audit** carrying required metadata under separate IAM/retention. Never duplicate full bodies into both.

### 6.4. Precision through schema-first design

Replace arbitrary string concatenation in loggers with structured event contracts. Whenever a field is added, schema diffs and classification reviews govern whether emission is allowed.

### 6.5. Never infer classification from severity

An `ERROR` might log only a timeout; an `INFO` might dump an email. Classifiers must inspect schemas or content within scope, never using log levels as privacy proxies.

## 7. Data minimization prior to retention

The surest way to avoid deleting raw secrets from log storage is **never creating that copy initially**.

### 7.1. Minimization tiers

1. **Do not emit:** omit unneeded fields/events.
2. **Aggregate:** count requests/errors instead of logging each user.
3. **Structured references:** log opaque `requestRef`/`caseRef` instead of emails.
4. **Coarsen:** use regions/categories instead of exact coordinates when appropriate.
5. **Redact/omit:** strip all sensitive values from bodies.
6. **Scoped pseudonyms:** only when correlation is required; assess linkability.
7. **Restricted evidence:** only when genuinely necessary with owner/case scope.

### 7.2. Masking is not always enough

An email like `a***@company.com` can remain identifiable. If purpose does not require contact info, **omission** is usually better.

### 7.3. Hashing does not auto-anonymize

Unkeyed email hashes fall to dictionary attacks; key-managed HMAC limits reversal somewhat yet keeps linkage across logs and datasets. Govern key/material scope and retention; never mark outputs `PUBLIC` by default.

### 7.4. Never turn order IDs into public IDs

An `orderRef`, `traceId`, or `userRef` can join across systems. Ensure proper entropy, access controls, and correlation scope; never expose full customer IDs in metric labels.

### 7.5. Retention and minimization do not conflict

An audit record with `actorRef`/action/time/policy outcome serves investigations better than a raw HTTP request log stuffed with customer details. **Retain necessary evidence, not sprawling payloads.**

## 8. Retention policies: dimensions to decide

A label-based policy typically combines:

~~~text
RetentionDecision = f(
    content_labels,
    event_category,
    approved_purpose,
    data_owner,
    environment,
    source_service,
    target_sink,
    tenant_scope,
    creation_or_event_time,
    applicable_preservation_constraints,
    policy_version
)
~~~

### 8.1. Minimal rule fields

- Rule ID, owner, approval state/version.
- Event schema/category and producer scope.
- Label/classification rules.
- Purpose and authorized recipients.
- Field transforms/allowlists.
- Storage tier/index and geographic scope.
- Time basis and retention period or expiration trigger.
- Active preservation/hold handling.
- Delete/purge actions, retries, evidence.
- Backup/restore/replay implications.
- Re-review triggers and coverage tests.

### 8.2. Do not treat retention days as a quality score

Longer or shorter durations are neither good nor bad alone. Weigh investigative need, minimization, legal/business duties, cost, misuse risk, and vendor/backup semantics.

### 8.3. Never apply long-lived labels to dodge deletion

An actor must not re-tag `DIAGNOSTIC` as `AUDIT_EVIDENCE` just to keep raw request bodies longer. Retention classes must be assigned by a **trusted policy registry and approved event schemas**.

### 8.4. Separate retention across distinct copies

An event may enter a 14-day restricted index (illustrative), PII-free aggregate metrics may stay longer, and an incident evidence copy may persist under separate approval. Those are **three assets**, not one TTL across a single object.

## 9. Retention example: illustrative matrix

The durations below **only illustrate design patterns**—not legal advice, industry standards, or production defaults:

| Event / label | Purpose | Permitted representation | Example retention | Condition |
|---|---|---|---|---|
| Generic health, INTERNAL | Operational availability | Identity-free counters/latency | 30 days | Owner-approved config |
| Debug, INTERNAL | Release issue triage | Safe structured diagnostics | 3 days | Raw body capture disabled |
| Access decision, CONFIDENTIAL | Security monitoring | `actorRef`/action/policy outcome | 60 days | IAM/audit and applicable obligations |
| Business action, CONFIDENTIAL | Order dispute analysis | `caseRef`/status/timestamp | 45 days | Valid purpose/owner |
| Restricted contact in raw request | Unnecessary for logs | **Do not emit** | 0 | Redact/drop at producer |
| Secret/token value | No valid log purpose | **Do not emit** | 0 | Rotate if exposed |
| Incident evidence, scoped sensitive | Approved investigation | Separate restricted evidence | Per hold/case policy | Not arbitrarily 60 days |
| Unknown/unvalidated event | Unclassified | Reject/defer safely | Short bounded hold | Review and auto-escalation |

### 9.1. Numeric values do not replace policy

Never copy `3/30/45/60` days straight into production settings. Data owners/security/privacy/legal must review based on actual purpose and requirements.

### 9.2. Less sensitive events can be kept longer

An aggregate lacking subject-linkable data can support long-term capacity planning, whereas raw diagnostics should be short-lived or absent. The difference comes from **necessity and risk**, not a formula on log levels.

### 9.3. Short TTLs do not excuse raw PII

Logging a raw password for 1 second still creates exposure in buffers, stdout, collectors, and SIEMs. Block secrets right at instrumentation/processors instead of relying on TTLs as a substitute for secure logging.

## 10. Multi-tier retention architecture

### 10.1. Hot / warm / cold / archive

- **Hot:** fast-query search indexes accessed broadly by tools/dashboards; requires stripped raw content and tight IAM.
- **Warm:** less frequent queries, still potentially holding sensitive records.
- **Cold:** storage-optimized objects/chunk files; still requires retention, encryption, and policies.
- **Archive/evidence:** satisfies separate preservation duties, not routine operational use by default.

### 10.2. Moving tiers does not delete data

A lifecycle rule “move hot index to cold store” only **moves representations**—it is not deletion. If hot copies remain in snapshots, two versions now require management.

### 10.3. Retention means more than index deletion

~~~mermaid
flowchart TD
    A["Approved structured event"] --> B["Trusted field transform + classification"]
    B --> C{"Retention class / purpose"}
    C -- "Operational" --> H[("Hot operational index")]
    C -- "Audit" --> S[("Restricted security index")]
    C -- "Approved evidence" --> E[("Preservation store")]
    H --> D["Expire / delete by policy"]
    S --> D
    E --> X["Hold release + reviewed lifecycle"]
    X --> D
    D --> V["Verify active serving path and known copies"]
    H --> K[("Snapshots/backups")]
    S --> K
    E --> K
    K --> R["Restore reconciliation with current policy"]
~~~

### 10.4. Do not dump all audit evidence into archives automatically

Events need approved uses and minimal fields. “Keep it in case we need it later” is not a specific purpose.

### 10.5. Warm/cold tiers still process data

IAM, encryption, access logs, regions, access audits, and export restrictions must match classification across all tiers—not just hot indexes.

## 11. Defining retention start and end timestamps

### 11.1. Clocks are not identical

An event has multiple times:

- **Event time:** when the business event occurred.
- **Observed/received time:** when the SDK or collector observed it.
- **Ingestion time:** when the store wrote/indexed it.
- **Processing time:** when transforms/replays ran.
- **Archive creation time:** when archives were built.
- **Preservation start/release time:** when holds took effect/ended.

Never pick ingestion time arbitrarily if replaying old logs grants them **another full retention window** past original purpose.

### 11.2. Time basis must be part of the rule

~~~text
rule: ORDER_OPERATIONAL_LOG_V1
retention_anchor: EVENT_TIME
time_source: TRUSTED_SERVICE_CLOCK
timezone_for_policy: UTC
allowed_late_arrival_policy: CHECK_EXPIRED_BEFORE_INDEX
deletion_trigger: EVENT_TIME_PLUS_APPROVED_DURATION
~~~

This is an illustrative contract. Other use cases may require ingestion-based retention, provided the choice is explicit and approved.

### 11.3. Late-arriving events

Example:

~~~text
T1: event occurs; retention window starts.
T2: queue fails and buffers event.
T3: consumer replays an already-expired event.
T4: indexer creates a fresh record unless expiry is checked.
~~~

To prevent **retention resets**, validators must check policy and timestamp trustworthiness before indexing. Events still preserved under valid holds route through a dedicated preservation workflow without refreshing operational retention.

### 11.4. Clock skew and missing timestamps

If a producer clock is skewed or timestamps are missing, do not blindly project expiry far into the future. Mark `INDETERMINATE`, use bounded quarantine or an approved safe retention rule, and assign an owner to triage.

### 11.5. Timezones and daylight saving

Store normalized timestamps such as UTC/offset-aware instants; apply local calendars for month/year rules only when explicitly defined. “30 days” and “one calendar month” are not always identical.

### 11.6. Never auto-extend via copy/reindex

Moving indexes, backing up, restoring, or transforming to new tiers must not reset retention by default. Derived aggregates with distinct purposes/retention may differ, yet must be deliberately evaluated rather than auto-generated.

## 12. Decision logic: labels, purposes, preservation, and policy conflicts

### 12.1. Question order

1. Is emitting this event/field **permitted at all**?
2. Does the field have trusted classification, and are raw secrets absent?
3. What purpose genuinely needs it, and which retention class is approved?
4. Is there an active preservation obligation/hold in this scope?
5. Which records must be split/transformed before storage?
6. Which tiers, regions, and principals may read it?
7. What are expiration/deletion conditions and verification steps?
8. When policy changes, how are historical events re-evaluated?

### 12.2. There is no naive “pick max TTL” combining rule

If a log carries a raw secret, another field belonging to a preserved audit event does not permit keeping the secret. **Strip unnecessary fields and build a minimal audit representation**; for special evidence, route through an approved preservation channel.

### 12.3. Nor “pick min TTL” ignoring holds

An item under a valid active hold may need preservation within case scope even after operational indexes expire. **Preservation is a separate decision** with distinct access and lifecycles.

### 12.4. Policy precedence needs an owner

Example:

~~~text
Rule 1: disallowed secret values must not be logged.
Rule 2: approved security event can retain minimal identifiers.
Rule 3: operational logs expire by purpose-specific retention.
Rule 4: valid scoped preservation may restrict ordinary deletion.
Rule 5: release of hold triggers a new lifecycle evaluation.
~~~

Rules cannot be overridden by client-controlled strings or unauthorized dashboard operators.

### 12.5. Never slap holds onto entire indexes arbitrarily

A legal hold for case A does not justify holding every tenant's events in the security index. When preservation is needed, isolate **event/case scope**, export to an isolated evidence store with chain of custody, or use granular hold features where supported.

### 12.6. Purging backups under unclear obligations

If snapshots are immutable or carry preservation obligations, do not break backups with a local retention job. Reconcile raw-serving rights, backup lifecycles, and holds, documenting limits explicitly.

## 13. Legal holds, security evidence, and separation of duties

### 13.1. Evidence retention differs from operational search

A security log needs actor/time/action/result metadata to investigate. It **does not** by default need full HTTP bodies, access tokens, passwords, or entire user profiles.

### 13.2. Hold attributes

~~~text
hold_reference
legal_or_incident_authority_reference
approved_case_scope
event_ids_or_query_scope
data_categories
start_time
review_due
authorized_reviewers
preservation_store
release_authority
evidence_integrity_requirements
~~~

Never let case scope turn into a raw data lake open to all analysts.

### 13.3. Conditional immutability

WORM/object lock helps stop unauthorized edits/deletions, yet also restricts executing legitimate deletion requests. Choose lock durations and disposal mechanisms per policy/system capabilities—**never enable infinite immutability by default**.

### 13.4. Chain of custody

When evidence supports formal investigations, track who collected it, with which tool, when, hashes/integrity, viewers, and transfers—without exposing raw contents publicly. Forensic metadata itself can be sensitive and requires protection.

### 13.5. Separate retention management from read permissions

Security operators creating alerts do not automatically get to read raw restricted content. Infrastructure admins managing object storage do not automatically get to view case evidence. Enforce case-scoped access, dual approvals, and privileged-access audits.

### 13.6. When holds are released

Neither wipe everything blindly without checking remaining retention periods nor hold forever. Re-evaluate the lifecycle under effective policies and remaining obligations, then dispose of copies accordingly.

## 14. Producers: safe structured logging in Spring Boot

### 14.1. Common anti-patterns

~~~java
// DO NOT use this pattern with objects holding personal data or secrets.
log.info("Order request: {}", orderRequest);
log.error("Payment failed for payload {}", paymentPayload, ex);
~~~

`toString()`, JSON serializers, or exception messages can spill raw emails, addresses, access tokens, and payment fields. Storage retention rules cannot undo payloads already written to stdout/agents.

### 14.2. Design explicit event schemas

~~~java
record OrderStatusAuditEvent(
    String orderReference,
    String previousStatus,
    String nextStatus,
    String requestReference
) {}
~~~

Build events containing only fields needed for purpose; never serialize `OrderEntity` or `CustomerEntity`.

### 14.3. Logging approved references

~~~java
private static final Logger log =
    LoggerFactory.getLogger(OrderStatusService.class);

public void recordStatusChange(
        String approvedOrderRef,
        String oldStatus,
        String newStatus,
        String approvedRequestRef) {

    log.info("order_status_changed orderRef={} from={} to={} requestRef={}",
        approvedOrderRef, oldStatus, newStatus, approvedRequestRef);
}
~~~

**Conditions:** `approvedOrderRef`/`requestRef` are governed identifiers—never raw emails/phones, never automatically `PUBLIC`, and checked for sensitivity/linkability. Text logging like this does not attach labels by itself; production requires connected structured schemas/classifiers/collectors.

### 14.4. Use error codes instead of raw exception messages

~~~java
try {
    paymentAdapter.process(approvedTokenReference);
} catch (PaymentGatewayException ex) {
    log.warn("payment_processing_failed code={} requestRef={}",
        safeErrorCode(ex), safeRequestReference());
    throw new PaymentProcessingUnavailableException();
}
~~~

Some exception libraries embed requests/responses in messages or nested causes. Avoid printing `ex.toString()`/`printStackTrace()` to general logs; when stack traces are required, apply policy, sanitizers, and field sensitivity reviews. **Do not destroy diagnostics by stripping all exception context blindly.**

### 14.5. Audit markers must not be client-controlled

Trusted services may emit `eventType=SECURITY_ACCESS_DENIED` through approved event SDKs. `eventType` must never be an arbitrary string letting callers inflate retention.

### 14.6. Guard runtime log levels

Dynamically raising log levels to `DEBUG` for troubleshooting must never bypass field denylists or turn the app into a full payload recorder. Allow higher verbosity while **preserving schema protections**, enforcing expiry, and auditing config changes.

## 15. HTTP access logs, headers, and error paths

### 15.1. Fields that accidentally hold PII

- Request URLs and query parameters.
- `Authorization`/`Cookie`/`Set-Cookie` headers.
- `Referer` and redirect URLs.
- `User-Agent` combined with other identifiers.
- IP addresses and geolocation.
- Full request/response bodies.
- Multipart filenames and form fields.
- SQL bind parameters.
- Errors/`rejectedValue`.
- Caller-supplied trace/span baggage.

### 15.2. URLs can carry sensitive data

URLs like `/reset?token=...` or `/search?email=...` are recorded in proxies, WAFs, ingresses, app access logs, and browser history. Design APIs to avoid secrets in queries and use **route/path templates** instead of full URLs in telemetry.

### 15.3. Allowlist header logging

Never configure “log all headers except `Authorization`”—cookies, proxy auth, custom credentials, and user identity headers still leak. Capture only headers with explicit purposes and validation.

### 15.4. Error echoing

Validation exceptions can embed raw `rejectedValue` inputs or serialized requests. Test `400/401/403/404/429/500`, timeouts, retries, and circuit breakers—not just happy paths.

### 15.5. WAFs/proxies also need retention policies

If an app omits bodies while the gateway captures bodies, raw PII still lands in security vendors. Inventory and classification must span every layer, especially third parties.

### 15.6. HTTP 403 does not prove zero leakage

A denied error response can still log a token via telemetry/exceptions. Tests must check responses, app logs, collectors, SIEM/APM, and retry queues in scope.

## 16. Distributed tracing: spans, attributes, events, and baggage

### 16.1. Trace metadata can be sensitive

Trace IDs are normally technical, yet attributes such as `userId`, `customerEmail`, raw URLs, SQL statements, search terms, or request payloads are personal/secret.

### 16.2. Minimal span fields

A span may need only:

~~~json
{
  "spanName": "order.status.lookup",
  "attributes": {
    "service.name": "orders-service",
    "operation": "READ_ORDER_STATUS",
    "result.code": "SUCCESS"
  }
}
~~~

No `customerEmail`, full shipping address, or token belongs in the span.

### 16.3. Baggage crosses services and vendors

Trace baggage propagates across hops and sometimes egress boundaries. Keep identities, personal data, and secrets out of baggage instead of adding them “for easier trace search”. Context propagation is not authorization.

### 16.4. Span events and exception recording

Tracing frameworks may record exception messages/stack traces as span events. Audit auto-instrumentation, SDK configs, and exporters to avoid emitting raw diagnostics.

### 16.5. Sampling does not replace minimization

Cutting sampling from 100% to 1% can still record raw secrets—and that 1% may capture highly sensitive data. Strip prohibited fields before sampling rather than treating sampling as a privacy policy.

### 16.6. Trace retention by purpose

Latency-debugging traces can expire sooner than audit evidence. If one event has specific fields needing preservation, avoid dragging entire payload-heavy distributed traces into long-term archives unnecessarily.

## 17. Metrics: labels are not a dumping ground for user data

### 17.1. Two meanings of “label”

**Data classification label:** `RESTRICTED_PERSONAL`, `SECRET`...

**Metric label/tag:** `service=orders`, `status=success`, `route=/orders/{id}`...

These are distinct; metric labels/tags are broadly indexed and queried, easily causing high cardinality and disclosure.

### 17.2. Metric anti-pattern

~~~text
requests_total{customer_email="person@example.invalid",order_id="DEMO_ORDER_A"} 1
~~~

This metric binds identifiers to time series that linger long term and spread into dashboards/exports/alerts.

### 17.3. Replace with safe dimensions

~~~text
requests_total{service="orders",route="/orders/{id}",result="success"} 42
~~~

Depending on context, even routes or narrow-cohort dimensions carry linkability risk; review against policy.

### 17.4. Exemplars and trace linking

Metrics may carry exemplars linking to trace IDs or attributes; assess access, retention, and whether opening traces exposes out-of-scope data. Metric aggregation does not render linked metadata harmless.

### 17.5. Separate retention for raw series and downsampled rollups

Systems may retain high-resolution metrics briefly and downsampled rollups longer. Downsampling does not guarantee anonymization, particularly for sparse dimensions.

### 17.6. Log index deletion does not delete related metrics

Logs, traces, and metrics live in separate physical stores. Label-based retention needs **sink-specific rules**—never assume one `index.delete` covers everything.

## 18. OpenTelemetry-style pipelines: enforcing data minimization

### 18.1. Collecting and exporting telemetry

A general model:

~~~mermaid
flowchart LR
    A["App instrumented SDK"] --> B["Trusted local collector"]
    B --> C["Allowlist/filter/redact processor"]
    C --> D["Schema/label/purpose policy"]
    D --> E{"Approved route?"}
    E -- "Yes" --> F["OTLP / approved storage exporter"]
    E -- "Unknown / No" --> G["Safe drop or restricted review"]
    F --> H["Retention policy + IAM + deletion"]
~~~

### 18.2. Collectors do not classify automatically

Processors transform/drop attributes only with **explicit configs and trusted schemas/field rules**. Merely deploying a collector does not remove sensitive information automatically.

### 18.3. Illustrative transform logic (not product configuration)

~~~yaml
pipeline_logic_example:
  input:
    accepted_event_types:
      - ORDER_STATUS_CHANGED
      - ORDER_ACCESS_DECISION
  transform:
    drop_fields:
      - http.request.body
      - http.request.header.authorization
      - customer.email
      - customer.shipping_address
    allow_fields:
      - service.name
      - event.type
      - operation
      - safe.request_ref
      - result.code
  classification:
    rule_ref: TELEMETRY_CLASSIFY_V1
    unknown_fields: REJECT_OR_REVIEW
  output:
    route_ref: APPROVED_RETENTION_SINK
~~~

This is pseudoconfiguration, **not universal OpenTelemetry Collector syntax**. Real configs depend on exact versions, processors/extensions/SDKs, and deployment, and must be tested.

### 18.4. Processing order matters

If a collector ships raw telemetry to an external vendor and transforms it at the destination platform, data has already crossed the boundary. Transforms must execute **before exporters not authorized to receive raw data**.

### 18.5. Collector queues and retries

Collectors use memory/disk queues. If raw data queues prior to sanitization, those buffers are sensitive copies needing IAM, encryption, retention, and cleanup. Prefer minimizing before queuing wherever architecture permits.

### 18.6. Collector logs themselves can leak

When processors fail, never dump entire incoming events into error logs. Log schema/error codes, safe references, and counts to avoid creating “logs of logs” carrying raw payloads.

## 19. Labeling at collectors, ingestion, and storage

### 19.1. At the producer or at the collector?

- **Producer/schema:** understands business field meanings, builds minimal events.
- **Trusted collector:** enforces drops/masks, validates schemas, attaches verified labels.
- **Storage router:** picks sinks/indexes per approved policy.
- **Store:** enforces IAM, retention, lifecycles, and audits.
- **Reader/query:** revalidates permissions before displaying/exporting.

Layers reinforce one another, yet **never dump total responsibility onto storage TTLs**.

### 19.2. Regex-based classifiers

Regexes matching emails/phones assist detection yet suffer false positives/negatives. Values inside Base64, nested JSON, Unicode, mixed languages, or domain-specific IDs easily slip past.

### 19.3. Default for unknown fields

An event adding `paymentSecret` must never fall into a 90-day `INTERNAL` index simply because the schema registry wasn't updated. Reject/review or safely minimize with owner triage.

### 19.4. Never accept conflicting duplicate labels

If the SDK tags `INTERNAL` while the approved catalog says `RESTRICTED`, effective policy must follow the **trusted catalog/rule**. Log classification-conflict metadata for owners to fix rather than picking the lighter tier.

### 19.5. Post-transform labels

Once raw email is omitted, the remaining record may be less sensitive; recompute labels from output fields. However, actor/request references stay linkable and must not auto-promote to `PUBLIC`.

### 19.6. Versioning migrations

When an event schema increments from v2 to v3, update allowlists, retention routing, search mappings, dashboards, and tests. Never let old index templates ingest arbitrary new fields automatically.

## 20. Access control and segregation of log stores

### 20.1. Who views logs differs from who views source data

An SRE needs error codes, latencies, and `requestRef`—not full customer profiles. Support agents need case-scoped audits; security analysts need actor/action logs within investigation scope.

### 20.2. Illustrative role matrix

| Role / workload | Operational logs | Restricted audit | Raw evidence | Export | Delete/purge |
|---|---|---|---|---|---|
| SRE on-call | Safe operational metadata | Limited if incident scope | Not by default | Safe reports | Not by default |
| Support agent | Case-specific summaries | Case-scoped if approved | Not by default | Limited | No |
| Security analyst | Detection metadata | Approved investigation scope | Case grant | Case export only | Not by default |
| Compliance/legal reviewer | Minimal necessary evidence | Approved case scope | When approved | Case evidence only | Scoped hold actions |
| Telemetry pipeline | Ingest/transform | Route per policy | Service access only when needed | Not arbitrary | Dedicated lifecycle worker |
| Storage admin | Manage infrastructure | Metadata/admin operations | Not by default | Not by default | Approved maintenance |
| Lifecycle worker | Retention metadata | No broad raw view | No | No | Policy-scoped deletion |
| External vendor | Contract-approved representation | Not by default | No | Per contract | No unilateral decisions |

### 20.3. Tenant isolation

Shared SIEM queries lacking tenant scope can let a tenant A analyst read tenant B logs. Field masking cannot fix broken query authorization; enforce tenant/resource-level controls.

### 20.4. Export is distinct from VIEW

Viewing a dashboard does not entitle someone to download raw logs into CSV/ZIP or email them. Export channels require separate recipient/purpose/retention controls and DLP.

### 20.5. Deletion permissions are sensitive too

Anyone able to purge logs can cover tracks. Separate retention workers/policy approvals from routine query users or alert editors, and audit all privileged deletions.

### 20.6. Just-in-time privileged access

For case investigations, grant case-scoped, time-bound access requiring approval and post-review. Global `SECURITY_ADMIN` should not mean perpetual `READ_ALL_PII_LOGS`.

## 21. Log deletion lifecycle: expire, purge, compact, and verify

### 21.1. Concepts to separate

- **Logical expire:** queries/serving stop returning expired records.
- **Delete document:** deletes documents from logical indexes per backend.
- **Delete index/partition:** drops collections/partitions within verified scope.
- **Object lifecycle delete:** deletes objects in hot/cold/archive storage per policy.
- **Compaction/segment reclaim:** backend reclaims physical segments over time.
- **Backup expiry:** snapshots/replicas follow separate lifecycles.
- **Crypto-erasure:** key disposal limiting decryption; does not replace all byte deletion.
- **Verified deletion:** verified to a defined assurance level across checked stores/sinks.

### 21.2. Daily partitioned indexes

Search stores often partition indexes by time and retention class. Dropping expired partitions beats single-document deletes, yet is **unsafe** when partitions mix records with varying retention/holds.

### 21.3. Never lump all labels into one partition

Suppose one index holds short-lived operational logs alongside held incident evidence. The system cannot drop the index when operational logs expire. Design **separate sinks/partitions or scoped preservation copies** to avoid over-retention.

### 21.4. Delete-by-query does not erase other copies

A delete query in the hot SIEM leaves archived objects, exported CSVs, screenshots, ticket attachments, and backup snapshots untouched.

### 21.5. Physical reclamation can lag

Storage/index engines often mark documents deleted while old segments linger until compaction or backup expiry. Distinguish **logically inaccessible** from **media-level erasure**; never mark `VERIFIED_PHYSICAL` solely from a 200 API response.

### 21.6. Never reset expiry on reindex

Reindexing/replaying should not grant fresh retention windows by default. Compute deadlines from **approved anchors** and preserve provenance across new copies unless a new purpose is separately reviewed for a different output.

## 22. Deletion ledgers and lifecycle orchestration

### 22.1. Why a single TTL command is insufficient

An event can reside across:

~~~text
app stdout
host/container local file
collector memory/disk queue
transport topic
retry/DLQ
SIEM hot index
warm/cold object
incident ticket / evidence
snapshot / backup
exported report
analytics warehouse
~~~

Each location has its own owner, deletion mechanism, lag, and verification capability. A SIEM acknowledgment cannot speak for every target.

### 22.2. Registry/ledger model

~~~text
retention_job_reference
event_or_partition_scope
tenant_and_category_scope
purpose_and_policy_version
retention_anchor_and_deadline
active_hold_reference
source_sink_and_adapter
requested_action
execution_state
attempt_count
completed_at
last_verified_at
unverified_targets
error_reason_code
~~~

This metadata can also be sensitive if references link to individuals. Restrict ledger retention and read permissions.

### 22.3. State machine

~~~mermaid
flowchart TD
    A["Retention deadline reached"] --> B["Resolve current policy + scope"]
    B --> C{"Active valid preservation?"}
    C -- "Yes" --> H["Restrict ordinary use + preserve scoped evidence"]
    C -- "No" --> D["Mark deletion eligible"]
    D --> E["Invoke sink-specific deletion adapters"]
    E --> F{"All required outcomes known?"}
    F -- "Retryable" --> R["Partial, retry with bounded backoff"]
    R --> E
    F -- "Unknown" --> U["Escalate owner + unverified report"]
    F -- "Verified within scope" --> V["Record minimal evidence"]
    H --> I["Hold review / release"]
    I --> B
~~~

### 22.4. Idempotent deletion

Repeated retention jobs must never delete unrelated data, extend deadlines, or resurrect records. `NOT_FOUND` can legitimately indicate an already-expired record, yet might also signal a wrong index/namespace—requiring inventory and adapter identity checks.

### 22.5. Partial completion may still block serving

If a record is expired yet a replica/index still serves it out of scope, apply **read-path restrictions** while cleanup finishes; never wait for physical erasure before blocking unauthorized access.

### 22.6. Distinguish operational metrics from raw evidence

Retention controllers can record deleted event counts, last job status, and policy version without saving raw payloads of deleted events.

## 23. Transport, queues, DLQs, and replays

### 23.1. Persistence points outside indexes

Collection pipelines often involve:
- Local agent spools.
- Broker message retention.
- Collector persistent queues.
- Retry caches.
- Dead-letter queues.
- Checkpoint/state stores.
- Monitoring error captures.

A 14-day hot index policy paired with 30-day broker retention violates expectations of “all scoped logs expire at 14 days” unless each tier has approved justification.

### 23.2. Set retention both before and after transformation

If queues hold raw PII ahead of processors while sinks store sanitized events, queues require **raw-level protection and retention**, never borrowing lighter post-transform labels retroactively.

### 23.3. Late replays

When expired old events replay into a new store, ingestion must check **original event time, retention policy, and current restrictions**, never granting new retention just because `ingestionTime` is fresh.

### 23.4. Out-of-order events

Policy updates may arrive ahead of older log events; evaluate effective policies by rule and timestamp. Never let a rollback event downgrade a label to a lighter tier.

### 23.5. Backpressure and overflows

When collector queues fill, retries or drops must follow reliability and privacy policies. Never spill raw payloads into unprotected “temporary fallback files” lacking IAM/TTLs just to avoid dropping telemetry.

### 23.6. Pipeline error logs

Failed exports can dump whole batch payloads if exception serializers stringify data. Test failure/timeout paths with synthetic markers, not just success paths.

## 24. Backups, snapshots, immutability, and restores

### 24.1. Deleted indexes can survive in snapshots

Snapshots may capture pre-expiry events, old segments, or restricted data. Backups carry their own retention/replication, keys, and access policies.

### 24.2. Some stores lack granular backup deletion

For immutable snapshots, isolate backups from serving, retain until approved expiry, and enforce restore reconciliation. **Never promise per-event deletion inside backups if the medium cannot do it.**

### 24.3. Restore reconciliation

~~~mermaid
flowchart TD
    B["Historical log snapshot at T1"] --> I["Isolated restore"]
    L["Current retention, deletion and hold ledger T2"] --> C["Reconciliation gate"]
    I --> C
    C --> V["Reapply current labels and access restrictions"]
    V --> D["Expire or isolate ineligible events"]
    D --> P["Run privacy/retention verification"]
    P --> S["Open controlled query access"]
~~~

### 24.4. Old snapshots can hold stale labels/policies

Restored logs labeled `INTERNAL` v1 may since have risen to `RESTRICTED` v2. Replaying/reindexing without applying current classifications and obligations leaks data right at restore time.

### 24.5. WORM and retention locks

Immutable evidence needs clear owners/authority and explicit durations. Never lock the entire telemetry estate out of fear of losing evidence; over-retention creates security and privacy liabilities too.

### 24.6. Encryption and keys

Encryption lowers risk on unauthorized backup access, yet does not replace IAM, expiry, rotation, and key management. Crypto-erasure helps only if no plaintext copies or alternate keys remain able to decrypt scoped data.

## 25. Legal holds, data subject requests, and retention conflicts

### 25.1. Not all deletion requests yield identical outcomes

Restriction/deletion requests may apply only to certain purposes, subjects, records, or eligible data. Security incident logs or approved obligations may require scoped retention; base conclusions on applicable authority.

### 25.2. Justified retention does not grant free access

Evidence under hold still requires **case-scoped access, approvers, audits, and review deadlines**, never appearing on general operational dashboards simply because it remains in storage.

### 25.3. Retaining evidence vs. retaining PII

Whenever possible, minimal events (`actorRef`/action/time/outcome) preserve accountability without raw request bodies. Never keep extra unnecessary fields “in case we need them tomorrow”.

### 25.4. Separate data sources from derived copies

A data subject request can touch:
- Original customer records.
- Audit events.
- Analytics exports.
- SIEM alerts holding identifiers.
- Trace/metric exemplars.
- Incident tickets.
- Backups and restore copies.

Neither delete validly preserved evidence blindly nor exempt every log automatically just because it carries the word `AUDIT`.

### 25.5. When policies change

Cutting retention from 30 to 14 days (illustrative) affects stored events. Plan **retroactive application, holds, deletion backlogs, index partitioning, backup constraints, and evidence** before rolling out.

### 25.6. When holds expire

Upon release, re-evaluate against remaining valid retention purposes; if none apply, dispose per policy. Never extend by another fixed window automatically.

## 26. Illustrative YAML policy: label-based log retention

~~~yaml
policy_id: TELEMETRY_LABEL_RETENTION_V1
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Logging and telemetry
lesson: Label-based log retention
approval_state: NEEDS_REVIEW
owner: telemetry_governance_owner

trusted_label_sources:
  - APPROVED_EVENT_SCHEMA_REGISTRY
  - DATA_CLASSIFICATION_CATALOG
  - TRUSTED_COLLECTOR_RULES

classification:
  unknown_field_action: REJECT_OR_REVIEW
  secret_value_action: DROP_AT_SOURCE
  mixed_fields: REDACT_FOR_MINIMAL_REPRESENTATION
  prohibit_caller_controlled_retention_class: true

event_rules:
  - id: OPERATIONAL_HEALTH
    event_types: [SERVICE_HEALTH, COMPONENT_LATENCY]
    allowed_fields: [serviceRef, operation, resultCode, durationBucket]
    sensitivity: INTERNAL
    retention_class: OPERATIONS_AGGREGATE
    retention_policy_ref: APPROVED_OPS_RETENTION

  - id: ORDER_ACCESS_SECURITY
    event_types: [ORDER_ACCESS_DECISION]
    allowed_fields: [actorRef, orderRef, action, policyRef, outcome, eventTime]
    sensitivity: CONFIDENTIAL
    retention_class: SECURITY_AUDIT_MINIMAL
    retention_policy_ref: APPROVED_SECURITY_AUDIT_RETENTION

  - id: DIAGNOSTIC_ERROR
    event_types: [SAFE_EXCEPTION_DIAGNOSTIC]
    allowed_fields: [serviceRef, errorCode, requestRef, eventTime]
    sensitivity: INTERNAL
    retention_class: SHORT_LIVED_DIAGNOSTIC
    retention_policy_ref: APPROVED_DEBUG_RETENTION

  - id: RAW_SECRET
    forbidden_fields: [authorizationHeader, password, accessToken, cardSecret]
    action: DO_NOT_EMIT
    no_retention_exception_from_client: true

time:
  anchor_default: VERIFIED_EVENT_TIME
  late_arrival_rule: CHECK_EXPIRED_BEFORE_INDEXING
  missing_or_untrusted_time: RESTRICTED_REVIEW
  policy_timezone: UTC

routing:
  classified_sinks_ref: APPROVED_SINK_MATRIX_V1
  forbid_external_export_before_minimization: true
  tier_policy_ref: HOT_WARM_COLD_RETENTION_V1

holds:
  require_case_scope: true
  require_preservation_authority: true
  require_access_separation: true
  release_requires_retention_recheck: true

deletion:
  adapter_registry_ref: TELEMETRY_STORE_ADAPTERS_V1
  enforce_scope_and_policy_version: true
  record_per_sink_outcome: true
  fail_or_defer_unknown_deletions: true
  restore_reconciliation: true
  include_transport_queues: true
  include_backups_subject_to_approved_lifecycle: true

audit:
  exclude_raw_payloads: true
  record_policy_and_label_provenance: true
  record_actual_enforcement_outcome: true
  report_unverified_copies: true

review_triggers:
  - NEW_LOG_FIELD
  - NEW_EVENT_TYPE
  - NEW_EXPORTER_OR_VENDOR
  - NEW_TRACE_ATTRIBUTE
  - NEW_METRIC_LABEL
  - CLASSIFICATION_CHANGE
  - RETENTION_POLICY_CHANGE
  - BACKUP_RESTORE_CHANGE
  - PURPOSE_OR_HOLD_CHANGE
  - SECURITY_INCIDENT
~~~

**Warning:** This is **pseudoconfiguration**, not a ready-to-deploy policy engine/collector file. Identifiers/refs must be mapped, reviewed, approved, versioned, and tested. `NEEDS_REVIEW` must never copy data into sinks.

### 26.1. Never hardcode “high sensitivity = keep N days”

Events may require different retention due to purpose, legal duties, contracts, or holds. Retention classes represent **approved decisions**, not simple functions turning labels into day counts.

### 26.2. Adding fields is a mandatory trigger

If a developer adds `rawIpAddress`, schema drift tests must trigger classification and necessity reviews before events hit improperly configured sinks.

### 26.3. Secret rules override audit rules

A record labeled `SECURITY_AUDIT` never gets to hold an auth bearer token. Omit at source, or use restricted incident handling if a secret actually leaked—never retain raw tokens “for investigation”.

## 27. SQL: storing policies, event classifications, and deletion evidence

PostgreSQL-style illustrative metadata. Do not store raw application logs in relational tables unless a use case genuinely demands it.

### 27.1. Retention policy registry

~~~sql
CREATE TABLE telemetry_retention_rule (
    rule_id VARCHAR(120) NOT NULL,
    rule_version INTEGER NOT NULL,
    event_category VARCHAR(100) NOT NULL,
    sensitivity VARCHAR(80) NOT NULL,
    retention_class VARCHAR(100) NOT NULL,
    anchor_type VARCHAR(60) NOT NULL,
    duration_seconds BIGINT,
    retention_policy_ref VARCHAR(160) NOT NULL,
    approval_state VARCHAR(40) NOT NULL,
    PRIMARY KEY (rule_id, rule_version)
);
~~~

### 27.2. Event metadata index

~~~sql
CREATE TABLE telemetry_event_lifecycle (
    event_reference UUID PRIMARY KEY,
    source_service_ref VARCHAR(120) NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    tenant_scope_ref VARCHAR(100),
    sensitivity VARCHAR(80) NOT NULL,
    retention_class VARCHAR(100) NOT NULL,
    policy_version VARCHAR(100) NOT NULL,
    event_time TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ,
    active_hold_reference VARCHAR(160),
    storage_object_ref VARCHAR(240) NOT NULL,
    lifecycle_state VARCHAR(40) NOT NULL
);
~~~

### 27.3. Deletion outcomes

~~~sql
CREATE TABLE telemetry_delete_outcome (
    deletion_request_ref UUID NOT NULL,
    sink_ref VARCHAR(120) NOT NULL,
    scope_ref VARCHAR(160) NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL,
    outcome VARCHAR(60) NOT NULL,
    verified_at TIMESTAMPTZ,
    policy_version VARCHAR(100) NOT NULL,
    PRIMARY KEY (deletion_request_ref, sink_ref, scope_ref)
);
~~~

These are illustrative schemas; production requires constraints, tenant/IAM controls, indexing, concurrency, transaction/outbox handling, metadata retention, hold authority, and storage adapter contracts.

### 27.4. Calculating `expires_at` accurately

~~~sql
-- Illustrative only: actual duration/anchor and holds must come
-- from the approved policy and current authoritative data state.
SELECT event_reference
FROM telemetry_event_lifecycle
WHERE expires_at <= :trusted_current_time
  AND active_hold_reference IS NULL
  AND lifecycle_state = 'ACTIVE';
~~~

This query finds **candidates** only. Never auto-delete raw evidence or records if hold states could be stale; recheck authoritative preservation policies, sink-specific operations, concurrency, and audits.

### 27.5. Partition lifecycles

When events can be separated by retention class/period, dropping partitions/indexes is efficient. If a partition mixes deadlines or holds, dropping the whole partition is wrong. Align policy design with storage layout.

### 27.6. Metadata ledgers need expiry too

A ledger storing `eventReference` and `tenantScopeRef` remains linkable. Keep audit evidence minimal with its own purpose/retention, avoiding “deleted logs yet kept full raw metadata forever”.

## 28. Retention engine pseudocode: deciding and executing

### 28.1. Policy decision

~~~java
record TelemetryMetadata(
    String eventType,
    String schemaVersion,
    String sensitivityLabel,
    String purposeReference,
    Instant verifiedEventTime
) {}

record RetentionDecision(
    String policyVersion,
    String retentionClass,
    String sinkReference,
    Instant expiresAt,
    boolean requireRestrictedAccess
) {}
~~~

### 28.2. Evaluate before routing

~~~java
// Java-like pseudocode; actual engine and adapters are application-specific.
RetentionDecision classifyAndRoute(
        TrustedTelemetryEvent event) {

    var schema = catalog.requireApprovedSchema(
        event.eventType(), event.schemaVersion());

    var transformed = sanitizer.applyFieldAllowlist(
        event, schema.allowedFields());

    if (transformed.containsForbiddenSecret()) {
        throw new TelemetryPolicyViolation("Forbidden field");
    }

    var verifiedLabel = classifier.resolveFromApprovedCatalog(
        transformed, schema);

    var policy = retentionRegistry.requireApprovedRule(
        schema.eventCategory(),
        verifiedLabel,
        event.approvedPurposeReference());

    return policy.evaluate(
        transformed.verifiedEventTime(),
        transformed.approvedSourceContext());
}
~~~

This pseudocode omits event byte storage, exception paths, and external caller metadata. Production requires **safe handling when classifiers/registries are unavailable**, never dumping full events in exceptions.

### 28.3. Purge job with re-evaluation

~~~java
void processExpiration(ExpirationCandidate candidate) {
    var current = lifecycleRepository.loadCurrent(candidate.eventReference());

    var rule = retentionRegistry.requireCurrentEffectiveRule(
        current.eventType(), current.policyVersion());

    if (preservationService.hasApplicableActiveHold(current)) {
        lifecycleRepository.recordPreservationReview(current);
        return;
    }

    if (!rule.isDeletionEligible(current, trustedClock.now())) {
        return;
    }

    var result = sinkAdapter.deleteScoped(current);
    deletionLedger.recordOutcome(current, result);

    // Verified must depend on the actual sink-specific evidence,
    // not just a successfully returned method call.
}
~~~

**Note:** Never assume checking holds and deleting is atomic; use concurrency guards/state versions/coordination so holds placed mid-run take effect. Never claim exactly-once semantics across distributed stores.

### 28.4. Details omitted from pseudocode

- Transaction/CAS guards.
- Retries/backoff and dead-letter reviews.
- Idempotency keys.
- Access to backups/snapshots.
- Vendor purge acknowledgments.
- Physical compaction.
- Clock sources and timezones.
- Old policy migrations.
- Audit retention.
- Observability of the lifecycle worker itself.

All these require design and testing before production.

## 29. Label-based routing without creating new leaks

### 29.1. Route before exporting to sinks

Example:

~~~text
Application emits approved structured event.
Trusted collector validates schema/label and removes forbidden values.
Policy router selects operational or restricted sink.
Each sink enforces IAM, index, region and retention.
No raw fallback path bypasses classification.
~~~

### 29.2. Mistake: shipping raw to a shared sink then classifying

If all events enter a vendor SIEM before classifiers run, all raw data has left the trusted boundary. Separate preprocessing or apply source minimization before sending.

### 29.3. Mistake: routing by client-provided labels

An attacker or developer might accidentally tag `PUBLIC`. Use approved catalogs and identity/source attestation, never trusting fields declared by untrusted app payloads.

### 29.4. Handling mixed-label events

A payload mixing `INTERNAL` and `RESTRICTED` fields can:
- Strip unnecessary `RESTRICTED` fields.
- Split into two event representations with distinct purposes/sinks.
- Send the restricted representation to a privileged store when authorized.

Never copy the same raw payload into both indexes just for query convenience.

### 29.5. Quarantine is not permanent storage

When schemas/classifiers are unknown, a restricted staging buffer may be used temporarily. Buffers must have **owners, expiry/review, IAM, zero egress, and cleanup**—never let `UNKNOWN` become an infinite retention class.

### 29.6. Copies inside pipelines

Routing creates temp files, batch exports, and retry spools. Apply data maps/labels across those copies too; never measure only the final SIEM index deadline.

## 30. Schema changes and policy drift

### 30.1. New fields silently increase risk

A Java DTO adds `customerPhone`, and a logger using `object.toString()` pushes PII into old events even without changing `eventType`. Enforce **explicit schema/field allowlists**.

### 30.2. Detecting drift

Compare approved event schemas against effective runtime:
- Field names/types.
- Producer versions.
- Collector rules.
- Destination indexes/templates.
- Exporter endpoints.
- Log, trace, and metric attributes.
- Retention class mappings.
- IAM/role policies.
- Backup/restore configurations.

### 30.3. Avoid policy version downgrades

A rolled-back collector may load an older allowlist unaware of new fields. Enforce compatible schema/policy versions or safe deny/defer on unknowns.

### 30.4. Reclassifying stored data

If a field previously tagged `INTERNAL` turns out to contain sensitive location data, review **past stored events**, sinks, exports, access history, retention/deletion, and incident implications. Updating today's schema does not fix yesterday's records.

### 30.5. Retention changes need migration plans

Shortening or lengthening retention affects partitions, snapshots, costs, access controls, and holds. Decide retroactive effects, version rollouts, and validation rather than editing day counts and calling it done.

### 30.6. Configuration as code alone is insufficient

A reviewed YAML file does nothing if production collectors didn't pick up the config or index lifecycle jobs are disabled. Enforce runtime checks, drift alerts, and observed deletions.

## 31. Failure modes and safe fallbacks

| Failure state | Risk | Reference handling |
|---|---|---|
| Producer field allowlist fails | Raw fields logged | Drop/reject affected fields/events and alert |
| Collector transformer crashes | Raw passes straight to exporter | Block raw export, safe defer |
| Classification unavailable | `UNKNOWN` enters general index | Restrict/review with TTL |
| Policy registry times out | Old retention runs forever | Approved fallback and alert |
| Queue full | Uncontrolled raw spools | Bounded protected buffer/drop policy |
| SIEM index lifecycle job fails | Over-retention | Retry/monitor backlogs |
| Storage delete API succeeds yet index serves | Stale serving | Verify query/read paths |
| Archive object versions remain | Out-of-scope copies | Version-aware lifecycles |
| Backup immutable | Not yet physically erased | Isolate, manage backup retention |
| New legal hold arrives mid-purge | Evidence lost | Authority/transaction coordination |
| Hold expires without re-evaluation | Hold becomes permanent | Review schedules + lifecycles |
| Late-arriving event | Retention reset | Original time checks |
| Replay after deletion | Logs resurrected | Reconcile deletion ledger |
| Vendor export copies | Data remains outside | Contract/lifecycle confirmations |
| Audit worker logs raw events | Secondary leak | Safe metadata |
| Collector silently stops | False test PASS | Sink activation monitoring |

### 31.1. Fail-safe does not mean always keeping raw data

When classifiers fail, dumping all raw events into an indefinite “temporary” bucket can be riskier. Drop unneeded events, emit minimal safe alerts, and handle exceptions per policy.

### 31.2. Reliability vs. privacy trade-offs

Critical security monitoring cannot silently go blind; emit **safe minimal events** when full diagnostics are blocked, never enabling system-wide raw capture.

### 31.3. Timeouts and unknown outcomes

A delete API timeout means neither confirmed failure nor confirmed success. Record `UNKNOWN`, query/verify via adapters, retry idempotently, and escalate past deadlines.

### 31.4. Block access while cleaning up

Once retention deadlines pass, block querying/serving expired events while background jobs purge files/indexes per approved models. This does not replace byte erasure, yet cuts unnecessary exposure.

### 31.5. Incidents when raw secrets are logged

When tokens/passwords appear in logs, short retention or hot index deletion alone is insufficient; assess **revocation/rotation, replicas, exports, backups, alert notifications, and access history** per incident procedures.

## 32. Testing strategy for label-based retention

### 32.1. Three questions to verify independently

1. **Capture correctness:** do producers and collectors emit **only minimal data** per schema/label?
2. **Routing and access correctness:** do events reach the **right sinks, tiers, recipients, and view permissions**?
3. **Lifecycle correctness:** are expired/held events **handled on time, within scope, and prevented from resurfacing**?

Passing layer 1 does not prove layers 2 and 3; a valid TTL config does not prove secrets were never emitted.

### 32.2. Ground truth independent of the classifier

In synthetic fixtures, define **expected sensitive fields and routing outcomes** from test policies/approved schemas—never let the classifier under test generate expected results, or shared bugs cancel out.

### 32.3. Separating positive and negative tests

- **Negative:** secrets never emit, `UNKNOWN` never enters general sinks, expired logs are not served, cross-tenant users see nothing.
- **Positive:** PII-free operational alerts arrive; approved security events remain queryable within retention; valid holds preserve scoped evidence.

### 32.4. Multi-sink verification

Synthetic markers can land in:
- Local stdout/files.
- Collector queues.
- SIEM indexes.
- Tracing backends.
- Metric labels/exemplars.
- Alert notifications.
- Cold objects/archives.
- Broker replays/DLQs.
- Exported reports.
- Backups/restored snapshots.

Tests must state **observation boundaries**, never declaring `PASS_GLOBAL` from one clean endpoint.

### 32.5. Verify sink activation before asserting absence

If a collector or exporter is down, “no marker found in index” proves nothing. First send a **known-safe test event**, confirm it arrives at the sink, and only then assert sensitive markers are absent.

## 33. Detailed test matrix

| ID | Scenario | Expected |
|---|---|---|
| R01 | `INFO` event without PII | Routed to operational retention class |
| R02 | `ERROR` containing `authorizationHeader` | Secret absent from out-of-scope sinks/queues |
| R03 | `DEBUG` with only `errorCode` | Not auto-tagged sensitive due to log level |
| R04 | `INFO` containing `customerEmail` | Identified and stripped/restricted per policy |
| R05 | Client tags `PUBLIC` | Trusted classifier ignores client label |
| R06 | Schema gains new field | Fails review/safe `UNKNOWN` handling |
| R07 | Nested JSON contains token | Field/content scan enforced in scope |
| R08 | Base64 holds synthetic secret | Do not claim coverage if decoder lacks support |
| R09 | Exception message holds PII | Safe diagnostics; no raw output |
| R10 | HTTP URL holds reset token | Full URL/token omitted |
| R11 | Cookies/custom auth headers | Omitted via allowlist |
| R12 | SQL bind parameters | Raw contacts excluded from diagnostics |
| R13 | Trace span `userEmail` | Raw attribute not emitted |
| R14 | Trace baggage holds PII | Blocked from propagating across hops |
| R15 | Metric label `customer_id` | High-cardinality personal series blocked |
| R16 | Metric exemplar links trace | Access and retention aligned |
| R17 | Multi-label event | Field transform precedes event-level routing |
| R18 | `UNKNOWN` classification | Excluded from public/general indexes |
| R19 | Classification registry outage | Safe fallback, never fail-open |
| R20 | Skewed producer clock | No absurd future retention deadline |
| R21 | Old event time, fresh ingest | Retention not reset illegally |
| R22 | Replay expired event | Expired operational log not recreated |
| R23 | Reindex hot -> warm | Retention not auto-extended |
| R24 | Separate evidence store | Full raw event not retained across all tiers |
| R25 | Valid case active legal hold | In-scope evidence preserved |
| R26 | Fake hold from caller | Client text cannot alter retention |
| R27 | Hold released | Lifecycle re-evaluated, not kept forever |
| R28 | Operational index expires | Logical serving drops expired events |
| R29 | Raw logs remain in local spool | Inventoried/cleaned per scope |
| R30 | DLQ holds failed event | Raw payload blocked from out-of-policy access |
| R31 | Broker retains logs past deadline | Tier mismatch detected |
| R32 | Raw collector exporter enabled accidentally | Regression test fails before external egress |
| R33 | Unapproved vendor sink | Routing blocked |
| R34 | SIEM delete API times out | `UNKNOWN` + retry/verify, never claim success |
| R35 | Delete count 0 | Distinguish already-gone vs. wrong namespace |
| R36 | Partition mixes retention classes | Does not delete held items or over-retain |
| R37 | Pre-deletion snapshot | Restore reconciles current restrictions |
| R38 | Immutable backup retains bytes | Physical deletion limits reported honestly |
| R39 | SRE reads restricted evidence | Denied without case grant |
| R40 | Correct tenant analyst, wrong case | Out-of-case records hidden |
| R41 | Dashboard VIEW vs. bulk EXPORT | Export denied without separate approval |
| R42 | Alert webhook carries event excerpt | Raw PII absent in notifications |
| R43 | SQL/CSV log export copy | Has recipient/retention and separate cleanup |
| R44 | Retention period shortened | Retroactive/migration rules verified |
| R45 | Collector config unrolled | Runtime drift detected |
| R46 | Historical backfill | Respects event times and holds |
| R47 | Purge job crashes mid-run | Partial outcomes/idempotent retries |
| R48 | Job retries after deletion | Does not delete other scopes or recreate events |
| R49 | Data subject restriction | Ordinary use appropriately restricted |
| R50 | Production raw token appears accidentally | Incident rotation/containment workflow |
| R51 | Safe synthetic marker in test log | Detector, transform, and sink activation verified |
| R52 | Valid security event for investigation | Approved metadata available within retention |
| R53 | Source app omits raw logs | Proxy/WAF still logs raw -> caught by tests |
| R54 | Alert delivery queue holds copy | Covered by downstream lifecycle inventory |
| R55 | Policy version rolled back | Does not downgrade labels/allow old copies |
| R56 | Deletion ledger retains PII indefinitely | Audit-minimization test FAILS |

### 33.1. 56 scenarios do not substitute for coverage

This suite is a **risk matrix**, not proof your code or infrastructure was tested. Log run IDs, fixtures, schema/policy versions, sinks, and observed assurance levels.

### 33.2. Negative tests are dangerous with production secrets

Use **synthetic fake tokens and markers**; never feed real bearer tokens/credentials into logs to “test if they leak”.

### 33.3. Positive tests prevent “drop everything” bugs

If all events vanish, secret-leak tests falsely PASS while monitoring and incident response go blind. Verify known-safe events still arrive and serve legitimate operations.

## 34. Gherkin: label-based retention and minimization

~~~gherkin
Feature: Label-aware telemetry retention

  Scenario: A secret field is never emitted as log content
    Given a synthetic payment request includes a fake secret marker
    When the service emits a payment failure event
    Then the approved error code is available
    And the fake secret marker is absent from observed log sinks

  Scenario: INFO level does not override sensitive content policy
    Given an INFO event includes a synthetic email field
    When the trusted collector evaluates it
    Then the email is removed or restricted as approved
    And the event is not routed as public content

  Scenario: Client-provided retention label is not trusted
    Given an untrusted payload claims sensitivity PUBLIC
    And a field is classified RESTRICTED_PERSONAL by approved catalog
    When log routing runs
    Then the trusted classification is applied

  Scenario: Unknown fields do not enter a general-purpose index
    Given producer schema adds new field unknownSecret
    When the collector receives the event
    Then the event or field is safely rejected or reviewed
    And unknownSecret is not exported to an unapproved sink

  Scenario: Late events do not extend retention without approval
    Given an event happened before its approved retention deadline
    And the event arrives after that deadline
    When the indexer evaluates the event
    Then the original time-based lifecycle is enforced
    And ingestion does not silently reset the deadline

  Scenario: Scoped legal hold preserves only relevant evidence
    Given incident case A has an approved hold for event A
    And unrelated event B is expired
    When retention enforcement executes
    Then event A remains under scoped preservation
    And event B is processed under ordinary retention policy

  Scenario: A restored snapshot does not expose expired data
    Given snapshot T1 contains events later deleted at T2
    When the archive is restored in an isolated environment
    Then current restrictions are reconciled
    Before the restored indexes are made available for queries

  Scenario: Valid audit remains useful without raw personal data
    Given an authorized security investigation has case scope
    When the analyst queries an approved access decision event
    Then actor reference, action, time and decision are available
    And no raw password or bearer token is displayed

  Scenario: A retention failure remains visible
    Given a deletion adapter times out
    When the lifecycle worker processes the request
    Then the outcome is UNKNOWN or RETRYABLE
    And it is not falsely marked VERIFIED

  Scenario: Metrics and traces use allowed dimensions
    Given a synthetic customer session has restricted personal data
    When telemetry is emitted
    Then metric labels and span attributes exclude raw contact
    And approved service and operation dimensions remain queryable
~~~

### 34.1. Gherkin steps must hit real components

Wire steps to services, collectors, queues, storage, authorization, snapshots, and synthetic fixtures. `Then` assertions must match approved policy semantics rather than string-matching inside unit tests.

### 34.2. Especially test late-arriving events

Use fake clocks or controlled schedules, offset-explicit timestamps, and signed/trusted provenance events. Never rely on flaky sleeps to trigger timeouts or expirations.

## 35. Java/JUnit-style tests with synthetic markers

### 35.1. Purpose of unit tests

A unit test verifies logger methods use only approved fields instead of calling `toString()` on raw `CustomerEntity`. It does **not** test collectors, SIEMs, APMs, queues, or backups; those require integration/system tests.

### 35.2. Event fixture and fake logger

~~~java
// Pseudocode: interfaces and test helpers supplied by real project.
@Test
void orderAuditDoesNotEmitRawContact() {
    var fixture = SyntheticOrderFixture.withMarker(
        "FAKE_PRIVACY_MARKER_EMAIL_A");

    var capture = new RecordingSafeEventSink();
    var service = new OrderStatusService(capture);

    service.recordStatusTransition(
        fixture.approvedOrderRef(),
        "PROCESSING",
        "SHIPPED",
        fixture.rawCustomerEmail());

    var event = capture.singleEvent();
    assertThat(event.type()).isEqualTo("ORDER_STATUS_CHANGED");
    assertThat(event.fields()).containsKey("orderRef");
    assertThat(event.fields()).doesNotContainKey("customerEmail");
    assertThat(event.serialize()).doesNotContain(
        "FAKE_PRIVACY_MARKER_EMAIL_A");
}
~~~

`SyntheticOrderFixture`/`RecordingSafeEventSink` are **illustrative test harnesses**, not built-in libraries. Real tests must prove services keep raw fields out of producer events.

### 35.3. Controller/error-path integration tests

~~~java
// Outline for an integration test with real test HTTP client and
// captured app/collector outputs; never use actual customer data.
@Test
void failingRequestDoesNotLeakSyntheticToken() {
    var fakeToken = "FAKE_TEST_TOKEN_NOT_VALID";
    testClient.sendInvalidRequest(fakeToken);

    collectorHarness.assertSafeHeartbeatObserved();
    collectorHarness.assertNoRawMarker(
        "FAKE_TEST_TOKEN_NOT_VALID");
    testClient.assertNoSensitiveErrorEcho();
}
~~~

If `collectorHarness` is not wired to a running sink, the test is purely synthetic. Always **alert when test sinks are inactive**.

### 35.4. Retention tests with fake clocks

~~~text
1. Seed event with approved eventTime and policy version.
2. Verify event queryable while within approved deadline.
3. Advance trusted fake clock past deadline.
4. Run lifecycle worker.
5. Verify approved read path no longer serves event.
6. Verify per-sink outcomes; do not claim backup erasure.
7. Replay late event and confirm it is not reindexed unlawfully.
~~~

### 35.5. Independence of expected results

Never compute expected expiry using the same retention engine under test. Pull reviewed policy fixtures/expected anchors/expiries and compare against outcomes, including DST/month boundaries where relevant.

### 35.6. Testing nested formats

Logs write escaped JSON, URL encodings, multiline stacks, binary/batches, or Base64. Detectors and tests must parse/decode formats within scope rather than letting a simple grep yield false PASSes.

### 35.7. Security hold tests

Create synthetic event A under case A and unrelated event B within the same time window; verify holding A does not retain B past expiry and reviewers cannot query B via the hold API.

## 36. CI gates and retention policy rollout

### 36.1. Before merging

| Change | Mandatory gate to consider |
|---|---|
| Add log field | Classification + necessity |
| Add event type | Schema/purpose/retention rule |
| Enable DEBUG | No raw capture + scoped expiry |
| Add trace attribute/baggage | Data classification + export controls |
| Add metric dimension | No PII + bounded cardinality |
| Add exporter/vendor | Recipient/contract/region/retention |
| Change queue/spool | Raw data protection + lifecycle |
| Change index template | Label/tenant/retention partitioning |
| Change archive/WORM | Hold, deletion, and restore impact |
| Change TTL | Applicable obligations + migration |
| Change legal hold workflow | Authority, scope, release, and audits |
| Upgrade SDK/framework | Auto-instrumentation and exception logging |
| Add tenant/service | Isolation + namespace + routing |
| Change backup/DR | Restore reconciliation |
| Change SIEM IAM | Least privilege and export actions |
| Change policy engine | Regression/unknown fallback |

### 36.2. Overview pipeline

~~~mermaid
flowchart LR
    P["Pull request"] --> S["Schema / classification diff"]
    S --> F["Field minimization tests"]
    F --> C["Collector/processor integration"]
    C --> R["Routing and IAM tests"]
    R --> T["Expiry, replay, hold and restore"]
    T --> G{"Risk gate"}
    G -- "Fail" --> X["Block rollout + review"]
    G -- "Pass" --> D["Controlled rollout"]
    D --> M["Runtime drift + deletion monitoring"]
~~~

### 36.3. Observe before enforcing

You can run an observe phase on **safe metadata** to measure volume/rule drift; observe mode, however, does not stop leaks. For clear secrets, **never permit raw writes just because a policy is in trial mode**.

### 36.4. Rollbacks must not revive raw logging

Reverting to older code/collectors can re-enable body logging or old label maps. Regression tests and deployment safeguards must block unsafe downgrades.

### 36.5. Content QA differs from technical validation

A saved policy with passing tests does not prove the chosen legal durations or business necessities are accurate. Proper owners must review during real deployments.

## 37. Metrics, alerts, and evidence for retention programs

| Metric/evidence | Operational question |
|---|---|
| Event schema coverage | How many events have approved classifications? |
| Unknown field rate | Which fields remain unclassified? |
| Raw secret findings | Where do prohibited values appear in sources/sinks? |
| Retention rule coverage | How many events/sinks carry approved classes? |
| Label mismatch rate | Do producers and catalogs disagree? |
| Expired-serving findings | Do queries still return expired events? |
| Deletion execution lag | How long from deadline to enforcement? |
| Hot/warm/cold copies | Do copies at each tier comply with policy? |
| Backup purge/deferred status | Which backups are awaiting expiry? |
| Late/replayed event count | Are any retentions reset out of policy? |
| Over-retention backlog | Which jobs or adapters lag behind? |
| Legal hold reviews due | Which holds lack review/owners? |
| Unauthorized log queries/exports | Any IAM misuse? |
| Cross-tenant incidents | Any mis-scoped queries/routes? |
| Full-body capture attempts | Which producers/SDKs emit raw bodies? |
| Collector fallback events | Any fail-open behavior on errors? |
| Telemetry provider count | Any unreviewed new vendors/recipients? |
| Exemplar/trace linkage | Does metric -> trace drill-down leak data? |
| Restore reconciliation outcomes | Do old snapshots serve out-of-policy data? |
| Positive observability success | Do useful alerts/triage still work? |
| Unverified sinks/copies | Which destinations lack evidence? |

### 37.1. Use coverage denominators

“99% events classified” must state the total event types/fields/producers in inventory; “100% expired indexes deleted” must state total sinks/backup paths. Never declare the entire telemetry estate clean off one query.

### 37.2. Never put raw PII in metric labels

Tags should use service class, event category, outcome, policy version, and sink type; avoid user IDs, emails, access tokens, and broad case details.

### 37.3. Assurance-tiered SLOs

Define separately:
- Time until expired events **stop returning in operational queries**.
- Time for adapter **logical deletion**.
- Time for **backup retention** handling.
- SLA for reviewers handling unknowns/holds.
- Time to detect raw secret leaks.

Never lump these into “data deleted” when their meanings differ.

### 37.4. Example evidence

~~~json
{
  "policyReference": "TELEMETRY_LABEL_RETENTION_V1",
  "eventCategory": "SAFE_OPERATIONAL_DIAGNOSTIC",
  "sensitivity": "INTERNAL",
  "retentionClass": "SHORT_LIVED_DIAGNOSTIC",
  "deletionReference": "DEMO_RETENTION_JOB_A",
  "outcome": "LOGICALLY_INACCESSIBLE_VERIFIED",
  "checkedSink": "restricted_test_search_index",
  "checkedReadPath": "authorized_query_api",
  "unverifiedTargets": ["historical_offline_backup"],
  "rawLogPayloadInEvidence": false
}
~~~

This is synthetic data. A verified outcome holds **within the stated scope and assurance level**, never implying physical erasure of every byte.

## 38. Runbook: operating and handling retention exceptions

### 38.1. Setting up a new rule

1. Inventory producers, event schemas, fields, and sinks.
2. Define operational/security purpose and value of the event.
3. Strip unnecessary raw fields at producer/collector.
4. Assign verified classification, event category, and retention class.
5. Review time bases/late events/replays.
6. Define hot/warm/cold/archive tiers, IAM, and recipients.
7. Check active holds/retention obligations.
8. Design deletion adapters and backup/restore policies.
9. Run synthetic positive/negative tests.
10. Publish to approved policy registry and monitor drift.

### 38.2. When a retention job fails

1. Identify affected labels/classes/sinks/time ranges.
2. Block out-of-policy serving if necessary.
3. Diagnose cause: auth, IAM, API, immutable objects, holds, partitions.
4. Record per-adapter `UNKNOWN`/`PARTIAL`, never false success.
5. Retry idempotently within bounds or escalate to owner.
6. Check hot indexes, queues, archives, and backups in scope.
7. Report residual risks without pasting raw content into incident tickets.

### 38.3. When raw PII/secrets appear in logs

1. Identify source, timeframe, labels, and export destinations.
2. Disable/reduce raw emission at producer/collector responsibly.
3. Restrict access to contaminated logs and exports.
4. For active secrets, assess revocation/rotation per incident process.
5. Preserve justified evidence while minimizing copies.
6. Trace historical indexes, DLQs, alerts, traces, metrics, and snapshots.
7. Fix schemas/transforms/routing and roll out safeguards.
8. Handle deletion/retention per current permissions and holds.
9. Add regression tests with synthetic markers.
10. Report confirmed, prevented, and unknown copies.

### 38.4. When historical logs must be reviewed

Never grant perpetual `READ_ALL` to developers for debugging. Define purpose/case, scoped queries, masking, and time-bound access, log audits, and revoke permissions post-review.

### 38.5. When incident evidence needs longer retention

Create a scoped preservation container with review deadlines, authorized viewers, separate storage, and a release workflow. Never extend retention on the whole operational index when only a narrow event set is needed.

## 39. Case study: Order Platform with logs, metrics, traces, and security audits

### 39.1. System

A commerce platform runs Checkout, Orders, Payment, Delivery, Support, Analytics, Gateway, Redis, Kafka, an OpenTelemetry Collector–style pipeline, SIEM, APM, and object backups.

### 39.2. Flaws in initial design

- Orders Service logs full request bodies at `INFO`.
- Payment Service logs `Authorization` headers at `ERROR`.
- Gateway logs full URLs containing reset tokens.
- Trace spans carry `customerEmail` and `shippingAddress`.
- Metric `requests_total` attaches `order_id`.
- Collector sends all records to a vendor before redacting.
- SIEM has only one blanket 365-day TTL.
- Security holds are implemented by locking the entire index.
- Backup restores bring deleted logs back.
- Tests assert only that the dashboard UI does not display raw emails.

### 39.3. Target data contracts

| Event | Allowed fields | Prohibited by default | Retention purpose |
|---|---|---|---|
| `ORDER_STATUS_CHANGED` | opaque `orderRef`, status, `eventTime` | Email/address, payment secrets | Scoped business ops/audits |
| `PAYMENT_FAILED` | safe `errorCode`, `requestRef` | Credentials, full payment requests | Troubleshooting |
| `ORDER_ACCESS_DECISION` | `actorRef`, action, `orderRef`, policy/outcome | Full order/customer profiles | Security accountability |
| `HTTP_REQUEST_METRIC` | service, route template, status class | Email, order ID, raw URL | Aggregate health |
| `SUPPORT_CASE_DIAGNOSTIC` | `caseRef`, safe error type | Full ticket bodies/attachments | Short-term case triage |
| `RETENTION_DELETE_OUTCOME` | `jobRef`, sink, outcome | Raw log payloads | Lifecycle auditing |

### 39.4. Target architecture flow

~~~mermaid
flowchart TD
    A["Minimal structured event from services"] --> B["Trusted collector schema/field gate"]
    B --> C{"Verified event category and labels"}
    C -- "Operational" --> D[("Short-term operational tier")]
    C -- "Security audit" --> E[("Restricted case-aware SIEM")]
    C -- "Approved preservation" --> F[("Scoped evidence store")]
    C -- "Unknown/forbidden raw" --> G["Safe drop/review + alert"]
    D --> H["Retention adapters"]
    E --> H
    F --> I["Hold review and release"]
    I --> H
    H --> J["Per-sink deletion evidence"]
    K[("Snapshots/backup")] --> L["Restore reconciliation"]
    J --> L
~~~

### 39.5. Sample minimized event

~~~json
{
  "eventType": "ORDER_ACCESS_DECISION",
  "schemaVersion": 3,
  "actorRef": "DEMO_ACTOR_A",
  "orderRef": "DEMO_ORDER_A",
  "action": "READ_ORDER_SUMMARY",
  "decision": "ALLOW_WITH_LIMITS",
  "policyRef": "ORDER_ACCESS_V3",
  "eventTime": "2026-01-01T10:00:00Z"
}
~~~

Identifiers are synthetic and still require scoped access. No raw `customerEmail`, address, `Authorization`, or full body appears.

### 39.6. Practical retention handling

- Operational events kept for approved purpose-specific windows.
- Security access events keep approved minimal metadata.
- Incident evidence separated by case and preserved under authority.
- Traces/metrics contain no raw PII.
- Expired operational logs blocked from queries and purged via adapters.
- Queues, DLQs, snapshots, and exports tracked.
- Restores never serve expired or restricted events.

### 39.7. Bad-case testing

~~~text
T1: customer request creates synthetic raw marker at client boundary.
T2: app emits minimal event; forbidden fields absent from output.
T3: safe heartbeat proves collector is running.
T4: test sink receives event with verified classification.
T5: expiry job runs under fake clock and reviewed policy.
T6: expired event disappears from authorized query endpoint.
T7: late event replay does not reset deadline.
T8: isolated snapshot restore reconciles current policy.
T9: valid security investigation still queries scoped allowed evidence.
~~~

### 39.8. Case study conclusion

Success is not merely fewer log bytes: the system must retain **useful observability** while proving prohibited raw fields stay out of pipelines, access matches roles/cases, and retention is enforced and verified per copy.

## 40. Common design mistakes

| Mistake | Risk | How to fix |
|---|---|---|
| Keep ERROR long, DEBUG short regardless of content | Confuses severity with classification | Label by field/purpose |
| Blanket 1-year retention for all events | Over-retention | Purpose-specific policies |
| Short TTL makes raw passwords safe | Secrets still leak | Never emit |
| Default `INTERNAL` if unlabeled | Unknown fields exposed | Safe review/default |
| Trust client-sent labels | Policy bypass | Trusted catalog |
| Mask only in dashboard UI | Raw stays in store | Producer/collector minimization |
| Redact after vendor egress | Raw already left boundary | Transform pre-exporter |
| One regex is enough | False negatives | Schemas + multi-format QA |
| Log raw bodies for every error | PII/secrets replicated | Structured safe codes |
| Full URLs in access logs | Tokens in queries | Route templates and query minimization |
| Trace baggage holds email | Egress across hops | Context allowlists |
| Metric label `customer_id` | Cardinality and linkage | Safe dimensions |
| 1% sampling means safe | Raw secrets still captured | Sanitize before sampling |
| `VIEW` permission covers export | Bulk leaks | Separate export permissions |
| Hold entire index for one case | Out-of-scope over-retention | Case-scoped evidence |
| Infinite WORM across all logs | Cannot execute deletions | Approved immutability terms |
| Reindexing refreshes deadlines | Over-retention | Preserve `event_time` anchor |
| Fresh ingest grants fresh retention to old events | Replay resurrection | Late-arrival rules |
| Deleting hot index deletes all copies | Backups/DLQs remain | Full inventory |
| Delete API 200 = physical erasure | False evidence | Scope-specific verification |
| Mixed timezones | Wrong expiries | Explicit clocks/anchors |
| Valid policy YAML = compliant prod | Drift | Runtime checks |
| New producer field auto-indexed | Raw leak | Schema allowlists and reviews |
| Security admin reads all raw logs | Insider misuse | Least privilege |
| Delete worker can also edit evidence | Tamper risk | Separation of duties |
| Deletion audit keeps raw deleted events | New copy created | Minimal metadata |
| Infinite default quarantine | Unbounded `UNKNOWN` retention | Owners + bounded reviews |
| Restored backups served immediately | Expired logs revive | Reconciliation gates |
| Tests pass despite dead collector | False negative validation | Activation heartbeats |
| Production tokens used in tests | Secret exposure | Synthetic markers |
| Only happy-path tests | Exception leaks | Error/retry cases |
| Retention shortened without migrating old data | Stale copies | Migration plans |
| High deleted-log counts = success | May purge needed evidence | Quality + policy metrics |
| Monitor storage cost only | Misses exposure/holds | Multi-dimensional metrics |
| Arbitrarily reuse logs as test datasets | Secondary purpose | Separate approvals |
| Download raw logs to share in tickets | New recipients/copies | Scoped safe reports |

## 41. Practice exercise: building a label-based retention policy

**Context:** An Order Platform writes application logs, gateway access logs, traces, metrics, audit events, and CSV exports. A vendor APM processes telemetry, a SIEM stores hot/cold indexes, and infrastructure takes snapshot backups.

### 41.1. Tasks

1. Inventory producers/collectors/queues/sinks/recipients and copies.
2. Create a classification taxonomy distinguishing log level, event purpose, and retention class.
3. Define at least 5 event schemas and field allowlists.
4. Specify secrets or personal fields that must **never emit**.
5. Build a retention decision matrix with owners, versions, anchors, and lifecycles.
6. Explain why retention cannot follow `ERROR`/`INFO`/`DEBUG` alone.
7. Design trusted label assignment and `UNKNOWN` fallbacks.
8. Diagram producer -> collector -> router -> stores -> purge.
9. Define retention for queues, retries, DLQs, and local spools.
10. Design a case A legal hold without extending the whole operational index.
11. Define retention time bases for late/replayed events.
12. Design minimal SQL/YAML registries and deletion ledgers.
13. Define `VIEW`/`EXPORT`/`DELETE`/`PRESERVE` permissions across three roles.
14. Check whether CDNs/vendors/APMs receive raw data prior to redaction.
15. Write a positive test verifying security events remain queryable as authorized.
16. Write negative tests for secrets in error logs and emails in metric labels.
17. Test expiry with fake clocks, replays, and snapshot restores.
18. Build SLO/coverage metrics and list unverified sinks.
19. Propose incident response if a raw bearer token enters the SIEM.
20. Explain the difference between logical removal and physical backup erasure.

### 41.2. Reference answer

~~~text
Event: ORDER_ACCESS_DECISION
Purpose: Security accountability
Approved fields: eventType, actorRef, resourceRef, action,
                 decision, policyRef, eventTime
Forbidden: raw customer email, password, access token, request body
Trusted label: CONFIDENTIAL derived from approved event schema
Retention class: APPROVED_SECURITY_AUDIT_MINIMAL
Time anchor: VERIFIED_EVENT_TIME
Sink: restricted security index with case-level access
Hold: only approved scoped evidence; review and release tracked
Deletion: sink adapter + restore reconciliation + safe audit
Tests: no raw in producer/collector, valid security query,
       expiry, late replay, wrong-role export, hold scope
~~~

### 41.3. Acceptance criteria

- Every event/sink has an owner, classification, and purpose.
- Raw secrets never logged just because retention is short.
- Label provenance cannot be dictated by clients.
- Actual field minimization precedes external exports.
- Tiered retention expiry/holds/backups handled per tier.
- Negative and positive tests use synthetic fixtures.
- Per-sink evidence reports unverified copies explicitly.
- Approved monitoring/security signals remain functional.

## 42. Implementation checklist

- [ ] Inventoried all producers, schemas, collectors, queues, indexes, archives, backups, and exports.
- [ ] Separated log level, data sensitivity label, event purpose, and retention class.
- [ ] Label registry has owner, version, provenance, and reviews.
- [ ] Client-controlled labels cannot override trusted classifications.
- [ ] Field allowlists applied before serialization/export wherever possible.
- [ ] Prohibited raw credentials/tokens/passwords never emitted.
- [ ] Debug logging cannot auto-enable raw request/response bodies.
- [ ] HTTP headers/URLs/cookies minimized before logs.
- [ ] Errors/`rejectedValue` and exception paths tested.
- [ ] Trace spans/baggage/events exclude unneeded raw PII.
- [ ] Metric labels and exemplars avoid exposing broad IDs/PII.
- [ ] Sampling never substitutes for sanitization.
- [ ] Unknown/new fields never auto-default to `PUBLIC`/`INTERNAL`.
- [ ] Mixed-label events transformed or routed with strict limits.
- [ ] Collectors/queues never buffer raw pre-transform data out of policy.
- [ ] Third-party exporters and regions have proper approvals.
- [ ] Retention policies combine purpose, classification, event type, and context.
- [ ] Durations have owners/approvals; illustrative numbers never hardcoded as law.
- [ ] Event time, ingestion time, and replay anchors defined explicitly.
- [ ] Late arrivals never reset retention.
- [ ] Hot/warm/cold/archive tiers have distinct lifecycles and IAM.
- [ ] Indexed partitions never mix unmanageable holds/expiries.
- [ ] Operational logs and evidence preservation separated where needed.
- [ ] Legal holds carry authority, case scope, reviews, and releases.
- [ ] Holds never grant `READ_ALL` or `EXPORT_ALL`.
- [ ] Delete/purge permissions separated from query/alert permissions.
- [ ] Per-sink deletion outcomes separate `ACK`/`VERIFIED`/`UNKNOWN`.
- [ ] Retries/timeouts and partial job states have owners/escalations.
- [ ] Queues/DLQs/local spools have appropriate retention and access.
- [ ] Backups/immutable snapshots have retention and restore reconciliation.
- [ ] Never claim physical erasure from logical index deletion alone.
- [ ] Deletion ledgers contain zero raw log payloads.
- [ ] Config drift and schema changes gated in CI/runtime.
- [ ] Historical events evaluated when classifications escalate.
- [ ] Positive tests verify audits/monitoring remain useful.
- [ ] Negative tests include synthetic markers and collector activation.
- [ ] Expiry/late replay/holds/reindexing/restores tested with controlled clocks and fixtures.
- [ ] IAM/tenant/case-scoped queries and export restrictions tested.
- [ ] Monitoring alerts on expiry lag, unknown fields, over-retention, and unverified sinks.
- [ ] Incident runbook covers raw PII/secret leaks in telemetry.
- [ ] Metrics/evidence state coverage denominators and conclusion limits.

## 43. Summary

**Label-based log retention** governs retention durations and storage behavior **based on content classification, purpose, event type, and obligations**—never a naive map from `DEBUG`/`INFO`/`ERROR` to day counts.

Principles to remember:

1. **Avoid writing excess data upfront.** A log holding a raw secret for even a few seconds is a risk; omit/redact at producers or trusted collectors before crossing boundaries.
2. **Labels must be trustworthy with provenance.** Review field/event labels, schemas, and policies; never trust client-controlled `retentionClass`.
3. **Retain by specific purpose and obligation.** Security audits may need minimal evidence, while diagnostics stay narrower/shorter; longer retention is not automatically better.
4. **Resolve multi-label conflicts sensibly.** Prohibited fields must be stripped and preserved evidence isolated; never mechanically pick max/min TTLs.
5. **Data flows across many places.** App files, collectors, queues, SIEMs, APMs, metric stores, archives, exports, snapshots, and backups are all copies with lifecycles.
6. **Define retention time clearly.** Event time, ingestion time, late replays, and reindexing can extend retention unexpectedly unless controlled.
7. **Holds and read rights are separate.** Scoped case preservation never grants global `READ_RAW`, and releasing a hold triggers re-evaluation.
8. **Deletion carries distinct assurance levels.** Logical inaccessibility, index deletion, and physical media erasure are not identical; verify per sink and disclose backup/offline gaps.
9. **Test security and functionality together.** Prevent PII leaks while keeping required alerts/audits working for approved workflows.
10. **Scope your evidence.** Every PASS binds policy version, event labels, actors, sinks, time anchors, field contracts, execution outcomes, and unverified locations.

**Takeaway:** The right question is not **“how many days for DEBUG vs. ERROR?”**, but **“which purpose does this event serve, which sensitive fields does it contain, how can data be minimized, which stores must it pass through, who may view it, when does retention basis end, and how do we verify every in-scope copy was handled?”**. A retention policy has value only when realized in **event schemas, trusted labels, pipelines, IAM, lifecycle jobs, restore controls, tests, and evidence**—not on a dashboard alone.
