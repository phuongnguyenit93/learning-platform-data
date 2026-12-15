# Log file classification

## Learning objectives

After this lesson, learners will be able to:

- Explain **log file classification** and why logs, though generated for operational purposes, can still contain personal data, authentication secrets, or sensitive internal information.
- Distinguish **log types**, **event severity levels** such as `DEBUG`/`INFO`/`ERROR`, **security classification levels**, and **retention rules**; avoid using them interchangeably.
- Determine classification units and criteria from **fields in an event → log lines/blocks → log files/streams → centralized indexes/stores → exports and copies**.
- Design workflows to detect sensitive data in unstructured logs, multiline stack traces, JSON, access logs, third-party service logs, and observability platforms.
- Propose controlled logging: collection limits, field allowlists, source-side redaction, access permissions, classification labels, stream separation, retention, deletion, and copy protection.
- Practice inventorying, labeling, and fixing a log pipeline design so sensitive data does not spread out of purpose.

## 1. What is log file classification?

**Log file classification** is the activity of **identifying, evaluating, and assigning appropriate protection levels** to log records and the sets/files containing them, based on **content, linkability to subjects, impact if disclosed/altered/lost, recipients, processing purpose, and applicable policies**.

For example, an order-processing service logs:

```text
2026-11-30T09:00:00Z INFO  checkout_started request_ref=REQ-A12
2026-11-30T09:00:02Z WARN  payment_retry request_ref=REQ-A12 reason=TIMEOUT
```

These two lines primarily record operational metadata. Yet if an error occurs and a developer adds `requestBody`, `Authorization`, or raw delivery info to logs, **that exact same log file can suddenly hold far more sensitive data**. One cannot judge solely from the `.log` extension, service name, or `WARN` level that a file is low-sensitivity.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, log classification connects **data inventory, data map, purpose statements, and classification policies** to concrete controls: avoiding over-collecting payloads, masking data, restricting log access, purpose-bound retention, scoped deletion, and protecting logs across collectors, archives, backups, and tests.

> **Principle:** Classify logs based on **information that can actually appear in logs and the consequences if mishandled**, not on technical labels like "debug," "access," or "audit."

### 1.1. What are unstructured logs?

**Unstructured logs** are typically free-form text, descriptive strings, exception messages, or stack traces without a schema strict enough to predict every piece of information that will appear. For example:

```text
ERROR Cannot dispatch order: partner rejected payload
java.lang.IllegalStateException: invalid partner response
    at app.shipping.PartnerClient.send(PartnerClient.java:118)
    at app.shipping.DispatchWorker.run(DispatchWorker.java:46)
```

This snippet shows no customer info yet, but if the exception message includes the full JSON request, a URL with sensitive query parameters, or a provider response, the information needing classification changes.

JSON-formatted logs are not automatically safe either: `message`, `payload`, `details`, or `error` can still hold free-form text. Conversely, text logs with strict content rules can be classified and protected effectively if verified.

### 1.2. Why do logs need separate classification?

Logs routinely **create copies outside the primary business processing path**. Within a single API request, data can flow through gateways, application loggers, tracing agents, message brokers, error reporters, log collectors, and search systems. People authorized to read logs are not necessarily authorized to read customer records in the database.

Moreover, logs carry risk-amplifying traits:

- Collected **automatically and at high volume**, including data generated during system errors.
- Can contain **user- or externally-controlled input** that ignores expected structure.
- Accessed by multiple teams for troubleshooting, sometimes with **broader access than the source data**.
- Have many **copies, stores, indexes, and exports**; deleting from the app does not delete already-written logs.
- May have **retention and immutability mechanisms** for security, reconciliation, or recovery.
- Misconfigurations can make **new log paths** capture raw payloads without review.

Therefore, log classification is not a one-time file label. It is ongoing control over **schemas/events, pipelines, and the entire lifecycle**.

## 2. Four concepts never to confuse

| Concept | Question answered | Examples |
|---|---|---|
| **Log type** | What activity does the log record? | Application, access, audit, security, database, system, network |
| **Log severity/level** | How technically important is the event to the logger? | `TRACE`, `DEBUG`, `INFO`, `WARN`, `ERROR` |
| **Data classification label** | What protection level does the log content require per policy? | `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` (illustrative) |
| **Retention policy** | Why is the log kept, for how long, and how does it end? | Aligned with troubleshooting, security, audit, or defined obligations |

An `INFO` line containing a full phone number can be more sensitive than an `ERROR` line containing only an error code. Conversely, a security audit log may hold zero contact info yet remain highly sensitive because it reveals privileged accounts, infra configs, or defensive operations.

### 2.1. Common log groups

| Log type | Potential data present | What to check when classifying |
|---|---|---|
| Application logs | Request references, business state, exceptions, processing status | Does it serialize objects, raw bodies, emails, phones, or errors carrying source data? |
| Access logs | IP, user agent, path, status, timestamp, cookies/headers if configured | Can IP and path link to people; do query strings hold tokens or IDs? |
| Authentication/security logs | Accounts, auth attempts, permission changes, anomaly alerts | Are there credentials, secrets, infra details, or sensitive user traces? |
| Audit logs | Who did what, when, on which object | Proves activity; avoid copying full accessed records |
| Database/query logs | SQL, parameters, query errors, slow queries | Do bind parameters hold personal values or secrets; does query text hold internal info? |
| API gateway/proxy logs | Method, URL, headers, responses, sometimes bodies | Does logging middleware auto-record out-of-need data? |
| Tracing/APM | Trace ID, spans, tags, baggage, exceptions, request attributes | Do custom tags/baggage contain user IDs, tokens, raw requests? |
| Container/system logs | stdout/stderr, process output, paths, hostnames | Do service outputs hold sensitive data or config keys? |
| ETL/batch/export logs | Job ID, row counts, file paths, per-record errors | Do parse errors print full CSV rows, paths, or file content? |
| Vendor/SDK logs | Telemetry or error reporting emitted by libraries | Which fields does the SDK auto-collect; where is data sent and stored? |

A system may name a log group "audit," yet **the name alone does not guarantee completeness, tamper resistance, or validity**. Check design, collection scope, and real verification.

## 3. Types of sensitive information that can slip into logs

### 3.1. Direct and indirect personal data

Logs can contain names, phone numbers, emails, addresses, account IDs, IPs, cookie IDs, session IDs, locations, paths, or detailed timestamps. These values can constitute **personal data** when relating to an individual identifiable directly or via reasonable linkage with other sources.

For instance, `order_ref=ORDER-7F2` may look like a technical code yet still need evaluation if a mapping table links it to customers. Removing names from logs does not guarantee the logs contain no personal data.

### 3.2. Authentication secrets and access credentials

The following require special attention due to direct exposure risk:

- `Authorization` headers, bearer tokens, access/refresh tokens, API keys.
- Session cookies, one-time codes, passwords, private keys, and connection strings with credentials.
- Signed URLs or download links carrying time-bound tokens.
- Data capable of hijacking sessions or recovering access.
- Config dumps, environment variables, or exceptions printing secrets.

**Do not intentionally log secrets and rely solely on log encryption.** The priority is keeping secrets out of logs in the first place, while maintaining safeguards and incident handling if secrets leak.

### 3.3. Payment, financial, and transaction data

Records like invoice details, payment methods, account numbers, amounts, or transaction info can aid troubleshooting, yet risk depends on **data types, scope, and sector requirements**. Logs are not a default destination for copying card data or payment payloads. If payment systems exist, evaluate specialized requirements and applicable rules before allowing fields to be logged.

### 3.4. Business and internal operational data

Logs with zero personal data can still be sensitive: privileged account names, system topologies, enterprise customer identifiers, firewall rules, admin URLs, pricing strategies, or fraud-detection details.

**Data classification is not only for personal info.** For security logs, disclosing topology, permission policies, or detection logic can increase attack risk.

### 3.5. User- and third-party-supplied content

Fields such as `message`, `comment`, `search_query`, `notes`, HTTP paths, queries, or error responses can hold unpredictable data, including strings intentionally injected by untrusted actors.

For example, a delivery note field might contain health status or personal circumstances even though the schema calls it `delivery_note`. If the logger dumps raw input, logs absorb that data.

Therefore, **checking field names, regexes, or keyword lists is insufficient**. Combine contracts, data-flow checks, safe pattern detection, and context reviews.

## 4. Determining the classification unit: field, event, file, or whole store?

Logs span multiple storage and access levels. The right unit depends on the governance decision needed.

| Level | Example | Pros and limitations |
|---|---|---|
| **Field/attribute** | `request_ref`, `error_code`, `client_ip`, `exception_message` | Useful for designing allowlists/redaction; hard to cover free-form text |
| **Event or record** | A `payment_failed` event | Labels by event type and context; must handle payload changes |
| **Log stream/source** | `checkout-api-prod`, `gateway-access` | Manages permissions/routing per source; can mix varied event types |
| **File / object / partition** | `checkout-2026-11-30.log`, archive object | Supports ACLs and retention; must account for most sensitive event possible inside |
| **Index / dataset / tenant** | Centralized index for multiple services | Easy dataset policy enforcement; risks mixing multiple tiers and owners |
| **Export / dashboard / backup** | CSV downloaded from search, log snapshot | New asset with distinct permissions and lifecycle needing reassessment |

### 4.1. Rules for mixed-sensitivity stores

Suppose an index holds millions of routine metadata events while one error path logs raw tokens or personal data. If events **cannot be separated**, govern the index at **a protection level sufficient for the most sensitive data potentially present**, while engineering fixes the root cause and remediates recorded logs.

Splitting streams by data type/label allows finer permissions and retention, yet is trustworthy only when routing and redaction are tested. Never downgrade a whole index because "99% of lines are non-sensitive."

### 4.2. Labels do not automatically propagate across copies

Data from apps can become JSON, multiline messages, compressed files, archive objects, or CSV exports. Source-level labels must map to destinations; when data is **combined**, sensitivity scope can increase.

For copies lacking label metadata support, enforce policies at the bucket, permission, folder, index, or system level; document mappings to prevent losing control during format conversions.

## 5. Log classification criteria

A solid classification methodology evaluates **impact**, not just pattern matches.

1. **Data types potentially present:** identifiers, contact info, behavioral data, transactions, secrets, topology, security investigation info.
2. **Linkability:** do events hold user IDs, session IDs, IPs, trace IDs, or order codes linkable to individuals?
3. **Sensitivity from combination:** does combining URLs, timestamps, request refs, and business actions reveal private behavior or info?
4. **Impact if read without authorization:** does it create risks for users, access control, fraud, systems, or trade secrets?
5. **Impact if altered/destroyed:** do logs require integrity preservation for audits or incident investigations?
6. **Recipients and read access:** who are the engineers, support staff, APM providers, partners, and export-authorized users?
7. **Purpose and retention period:** how long are logs needed for troubleshooting, operations, audits, security detection, or specific obligations?
8. **Copy scope:** which streams, indexes, archives, backups, personal machines, or test environments receive the data?
9. **Source trustworthiness:** controlled schema or free text/stack traces driven by external input?
10. **Legal and contractual policies:** are there specific requirements for data, duration, access, or integrity?

For sensitive logs, **integrity** can be as vital as confidentiality: tampering with an audit log can derail fraud investigations. Classification should record related protection needs, not just "who can view."

## 6. Illustrative classification level matrix

Organizations may use different labels and rules. The table below is an **educational model**, not a mandatory legal tier list.

| Illustrative label | Log cases potentially fitting after review | Control direction |
|---|---|---|
| `PUBLIC` | Logs or stats approved for publication without exposing restricted info | Carefully inspect combined data and identifiability before release |
| `INTERNAL` | Low-sensitivity technical metadata without credentials or out-of-need personal data | Internal role-based access, export controls, approved retention |
| `CONFIDENTIAL` | Logs with linkable identifiers, sensitive business info, security activity, or protectable topology | Restricted access, proper encryption, controlled search/export, access auditing |
| `RESTRICTED` | Logs holding access secrets or highly sensitive personal data due to bugs; or logs needing strict policy protection | Prioritize stopping generation and fixing recorded logs; isolate scope, tight permissions, incident and lifecycle checks |

**Important:** A `RESTRICTED` level is not a license to keep logging tokens. When logged secrets are found, **stop generation, assess exposure, and revoke/rotate secrets appropriately**, while handling historical logs per workflow.

An `INFO` log containing only a request reference can still warrant `CONFIDENTIAL` if that reference links to individuals or sensitive internal operations. No "all access logs are INTERNAL" rule fits every system.

### 6.1. Security impact varies by storage location

An identical event carries different risks when sitting in:

- An application system with restricted permissions.
- A search index accessible to many teams.
- A CSV downloaded onto a personal device.
- An external observability vendor's store.
- An archive snapshot kept beyond need.
- A staging log built from production data.

Data labels must follow content; additional controls must evaluate **environment, recipients, and copy-generation capability**.

## 7. Practical log inventory and classification workflow

### Step 1 — Define logging purposes

Separate purposes: bug troubleshooting, system reliability, security, audit, business reconciliation, product analytics. For each purpose, state **the exact questions needing answers**.

For instance, diagnosing failed deliveries may need only `request_ref`, `partner_code`, `error_code`, timestamp, and retry count—not name, phone, address, or full payload.

A **purpose statement** sets boundaries: if a field lacks a clear reason, prefer not logging it.

### Step 2 — Inventory sources and paths

Start at the application without stopping at `app.log`. Record:

- Service loggers, exception handlers, middleware, and SDKs.
- Access logs from gateways, reverse proxies, load balancers, and web servers.
- Container stdout/stderr and platform auto-collected logs.
- Database slow-query logs, audit queries, ETL, and export jobs.
- Tracing/APM, error-reporting SDKs, log forwarding agents, and SIEM.
- Message brokers, retry/dead-letter queues if failed payloads are logged.
- Search indexes, object storage, archives, snapshots, backups, and restores.
- Investigation exports, emailed attachments, support tickets, and admin devices.
- Staging/test environments and external providers.

Link **asset ID, flow ID, owner, data category, purpose ID, and retention rule**. Where payload presence is unknown, mark `needs_review` and assign verification.

### Step 3 — Discover schemas and content safely

Gather metadata, contracts, and configs before inspecting live content. Inspect:

- Source code at logger calls, interceptors, and HTTP logging middleware.
- Logging configs, tracing attributes, access log formats, and SDK settings.
- JSON log schemas, common event definitions, and exceptions.
- Change history of releases that increased log verbosity.
- Index metadata, sizes, retention, permissions, and storage locations.

If content sampling is needed, restrict permissions, sample size, viewing environment, and purpose. Avoid **copying raw sensitive logs into spreadsheets, tickets, chats, or external tools**. Samples for training must be synthetic/sanitized data.

### Step 4 — Detect sensitive data

Combine multiple methods:

- **Contract allowlist/denylist:** which fields are permitted vs. forbidden.
- **Data-flow analysis:** track where sensitive objects get serialized.
- **Pattern detection:** identify data types such as emails, tokens, or contact details via appropriate rules.
- **Semantic inspection:** review event names and context for free-text fields.
- **Owner verification:** distinguish false positives/false negatives and assess linkability.

Do not rely exclusively on regex. Tokens take many shapes; private data can sit inside prose matching no pattern. Conversely, an email-like string in test data may not represent a real person yet still require handling per environment policy.

### Step 5 — Assign labels and control requirements

Determine labels per approved policy at field/event level and propagate appropriately to files, streams, indexes, exports/backups. If logs mix data, enforce commensurate protection or verified separation.

Simultaneously record requirements: who may read, who may export, retention, required integrity, storage location, transit/storage protection, searchability for personal data, and deletion paths.

### Step 6 — Fix root causes and verify

For an event logging excess data:

1. Strip unnecessary data right **at the event emission point**.
2. Use field allowlists, safe DTOs, or standardized error codes.
3. Test normal, exception, timeout, retry, and third-party library paths.
4. Update collector/index policies and related copies.
5. Assess already-recorded historical logs per approved incident and retention workflows.
6. Verify in representative environments and versions; store evidence without raw data.

### Step 7 — Maintain across every change

Changes requiring review triggers: adding loggers, enabling debug, upgrading SDKs, adding HTTP interceptors, changing log formats, adding API fields, integrating vendors, extending retention, creating archives, or changing read permissions.

A filter passing tests today **does not guarantee** a new library tomorrow will not log raw requests. Detect drift and add regression tests.

## 8. Example: classifying a synthetic log set

All values below are **created for learning**, not real user logs. Field names and codes are illustrative only.

```text
L1  INFO  checkout_started request_ref=REQ-001 app_version=2.5
L2  WARN  partner_timeout request_ref=REQ-001 carrier_code=CARRIER_A
L3  ERROR dispatch_failed phone=0900000000 address="Synthetic Address"
L4  ERROR request_rejected auth_header="Bearer TEST-DO-NOT-USE"
L5  INFO  admin_role_changed actor_ref=ADMIN-TEST-2 role=export_manager
L6  DEBUG failed_validation body={"note":"Sample private note","order":"ORD-TEST"}
```

| Line | Potential data present | Initial assessment and action |
|---|---|---|
| **L1** | Request reference and version | Potentially operational metadata; check if `request_ref` links to a person |
| **L2** | Request reference, partner code, timeout | Useful for troubleshooting; inspect permissions and linkability |
| **L3** | Contact info and address | Should not be logged if unneeded; remove raw fields, handle recorded logs, classify accordingly |
| **L4** | Synthetic auth header | Severe in real systems: never log tokens; assess potential revocation/rotation |
| **L5** | Admin privilege change event | Needs both confidentiality and integrity protection; may need dedicated audit |
| **L6** | Free-form body with notes and order code | Never log raw bodies; free-text fields risk capturing unpredictable info |

Crucially, L3 and L4 should not be "accepted" simply by switching the file from `INTERNAL` to `RESTRICTED`. **Labeling controls existing data while unnecessary generation must be fixed at the source.**

### 8.1. JSON still has unstructured fields

Example event:

```json
{
  "timestamp": "2026-11-30T09:02:00Z",
  "level": "ERROR",
  "service": "shipping-service",
  "request_ref": "REQ-001",
  "message": "partner rejected request",
  "exception_detail": "Rejected payload: {recipient_phone: ...}"
}
```

`exception_detail` may originate from an external library; despite JSON having a schema, this field still **holds unpredictable content**. Relying on `ERROR` level or "schema-bound JSON" fails to protect properly.

### 8.2. Before and after fixing logging

**Before (avoid using):**

```java
// Anti-pattern: logs entire request, potentially containing personal data.
log.error("Dispatch failed. payload={}", shippingRequest);
```

**After (reference pattern):**

```java
// Reference ID must be authorized, controlled, and contain no embedded secrets.
log.warn(
    "Dispatch failed requestRef={} carrier={} errorCode={}",
    requestRef,
    approvedCarrierCode,
    safeErrorCode
);
```

The improved snippet still requires evaluating whether `requestRef` links to an individual, whether `approvedCarrierCode` is restricted internal info, and whether `safeErrorCode` is a controlled code catalog rather than an arbitrary message. It illustrates only **narrowing the payload**, not a complete authorization or redaction system.

For errors needing deeper diagnosis, log **correlation IDs, error types, retry counts, timestamps, and necessary technical metrics**, then retrieve source data via a controlled workflow when truly needed rather than opening raw payloads across all logs.

## 9. Designing metadata and policies for logs

An inventory/classification record connects logs with other data governance components. It should contain owner, sources, purpose, data categories, labels, recipients, retention, deletion paths, and verification state.

### 9.1. Illustrative metadata YAML

```yaml
asset_id: logs.shipping.application
asset_type: log_dataset
environment: production
source_service: shipping-service
log_types:
  - application
  - operational_error

purpose_ids:
  - P-SHIPPING-RELIABILITY
business_owner: logistics-operations
technical_owner: platform-sre

allowed_fields:
  - timestamp
  - service
  - request_ref
  - event_name
  - safe_error_code
  - retry_count
prohibited_raw_fields:
  - authorization_header
  - session_cookie
  - recipient_phone
  - delivery_address
  - request_body
  - free_text_note

data_categories:
  - linkable_identifier
  - operational_metadata
classification: CONFIDENTIAL
classification_policy: organization-data-policy-v1

sources:
  - shipping-app-logger
downstream_assets:
  - log.collector
  - log.search_index
  - log.archive

access_policy: incident-operations-read-policy
retention_rule: shipping-operational-log-policy
deletion_workflow: log-lifecycle-and-exception-review
integrity_control_reference: log-integrity-policy

verification_state: pending_technical_review
last_reviewed_at: "2026-11-30"
review_triggers:
  - logging_schema_change
  - added_log_consumer
  - debug_mode_change
  - new_vendor
  - retention_change
```

This is a **hypothetical metadata model**, not a runnable collector config. The `CONFIDENTIAL` label and field lists merely illustrate an internal policy. `pending_technical_review` indicates the entire log path cannot yet be declared compliant.

### 9.2. Metadata to store per log stream

| Attribute | Purpose |
|---|---|
| `asset_id`, `flow_id` | Links streams/indexes/exports to inventory and data map |
| `source`, `destination` | Identifies loggers, agents, collectors, indexes, vendors, and copies |
| `purpose_id` | Business basis for writing and accessing logs |
| `schema_version` | Distinguishes event contracts before/after changes |
| `data_categories`, `classification` | Identifies potentially present info and protection requirements |
| `access_scope` | Roles or systems authorized to read/search/export |
| `retention_trigger`, `retention_rule` | Clock start trigger and policy retention period |
| `deletion_path`, `exceptions` | Deletion/expiry targets, retention exceptions, and restore workflows |
| `evidence`, `last_verified_at` | Verification source and most recent assessment |
| `owner`, `open_findings` | Accountability for unresolved gaps |

**Never store real customer data inside classification records** merely to prove logs were identified. Sample fields should be described by name, data type, label, and permissioned retrieval evidence.

## 10. Routing, redaction, and access control

### 10.1. Prioritize minimizing data at emission

The most effective rule is usually **keeping excess data out of logs**, rather than storing raw logs and trying to scrub every copy afterward.

- Use **event and field allowlists** for permitted items.
- Avoid `toString()` on customer objects or serializing request/response bodies.
- Separate controlled `error_code` values from exception messages or arbitrary text.
- Never log passwords, tokens, auth headers, session cookies, signed URLs, or keys.
- When incident correlation is needed, use request references with appropriate permission scopes and restricted mapping tables.
- Reduce field granularity/precision of timestamps, locations, and content when purpose permits.
- Control logs generated by middleware, gateways, tracing agents, and vendor SDKs too.

Redaction at the collector can act as a defense-in-depth layer, yet **data has already crossed the network and may have been persisted earlier**. Handle as early as possible and protect intermediate pipelines.

### 10.2. Do not rely exclusively on regex redaction

A filter replacing regex-matched phone numbers can miss numbers with spaces, international formats, encoded values, or private facts in prose. It can also falsely mask harmless technical codes.

A stronger design combines **structured logging with constrained schemas**, **omitting excess fields**, **source-side redaction**, and **testing on realistic flows**. For uncontrolled free text, consider omitting content and logging only error codes, statuses, and reference IDs.

### 10.3. Separate logs by need and sensitivity

Instead of dumping all logs into one broadly readable index, separate:

- Minimal operational metrics/logs for operations teams.
- Security event/audit logs with integrity controls and dedicated permissions.
- Sensitive diagnostic logs with restricted access, existing only when validly needed.
- Aggregate metrics dashboards providing no raw events to trend viewers.

Separation requires **accurate routing and testing**. A mislabeled stream or misrouted index can negate the design's benefits.

### 10.4. Encryption and integrity are supplementary layers

Encryption in transit and at rest, key management, role-based access, and access auditing help protect logs **authorized for retention**. Security/audit logs may also require tamper detection, time synchronization, provenance preservation, and compliant storage.

However, **encryption does not legitimize logging unneeded data**, and "immutable logs" do not automatically exempt retention reviews or personal data obligations. Obligations and exceptions must be designed together.

## 11. Data map for log pipelines

A pipeline can replicate data across many points:

```mermaid
flowchart TD
    A[Application / Gateway] -->|Minimized logs| G[Forwarder / Agent]
    G -->|Log stream| C[Collector]
    C --> P[Parser / Additional redaction]
    P --> I[(Search Index)]
    P --> O[(Archive Object Storage)]
    I --> D[Dashboard / Permissioned queries]
    I --> E[Investigation exports]
    O --> B[(Backup / Snapshot)]
    C --> V[Observability vendor if approved]
    A --> T[Staging/Test logs per policy]
```

In practice, agents buffer locally, collectors have dead-letter queues, indexes have replicas, and exports may be emailed or attached to tickets. **Temporary stores must also be inventoried** if they can retain data or create new access paths.

### 11.1. Each storage point may need its own policy

| Storage point | Risk | Governance questions |
|---|---|---|
| Files on host/container | File rotation creates old copies; stdout collected by platform | Who reads, how long kept, how does rotation clean up? |
| Log forwarder/buffer | Retries persist payloads on disk | Is buffer encrypted/permissioned/TTL-bound? |
| Collector/parser | Holds pre-redaction raw input and processed output | Do raw inputs get written into collector's own logs? |
| Search index | Mixes multiple sources/labels; queries and exports easily expand | Are tenants/streams separated, with accurate ACLs and retention? |
| Archive/backup | Old copies retain data already expired in index | Duration, restore rights, post-restore deletion handling? |
| APM/vendor | Data leaves organizational boundary | Sharing terms, SDK auto-collected fields, retention, contact points? |
| Dashboard/export | CSVs or search results downloaded and shared with teams | Masking, export permissions, file expiry? |
| Staging/test | May print production data from copies or test errors | Synthetic data preferred, exception tracking, per-env permissions? |

**Deleting a record in a business database does not delete access logs**, and an index lifecycle policy does not purge downloaded exports or archives. Log governance requires referencing data inventory/lineage and per-target cleanup evidence.

## 12. Retention, deletion, and exception handling for logs

### 12.1. Retention must align with purpose

Operational debug logs, access logs, security audit logs, and investigation data can require different retention durations. Do not set a single number of days for all logs simply for configuration convenience. Decisions must weigh:

1. Investigation, reliability, audit/security purpose, or applicable obligations.
2. Data types and actual sensitivity potentially present.
3. Retrieval needs during the useful window.
4. Cost and risk of keeping data longer.
5. Backups, archives, exports, index replicas, and vendor-held stores.
6. Retention trigger events and lifecycle verifiability.

There is no single "universal legal retention period" for all logs. Certain records must be retained under specific obligations; excess content should never be collected in the first place.

### 12.2. Logs may require integrity protection

Audit/security logs may need immutability or tamper controls for investigations. This is a **valid design requirement in proper context**, yet must be balanced with data minimization, access control, retention, and data-subject requests under applicable policy/law.

Never design audit logs by recording full before-and-after snapshots of personal profiles when only **actor, action, object reference, timestamp, and outcome** are needed. Object references themselves can link to individuals and must be protected.

### 12.3. Upon expiration or valid requests

Typical workflow:

1. Verify assets, request scope, purpose, and obligations/retention exceptions.
2. Consult inventory and data map to locate indexes, archives, exports, vendors, backups, and copies.
3. Determine handling per location: index expiration, object deletion, link revocation, cache control, recipient notice, or exception.
4. Execute and verify results, retry failures, document unhandled parts.
5. When restoring from old backups, reapply necessary expiration or deletion rules before bringing restored data into active service.
6. Store minimal evidence: asset ID, scope, timestamps, outcome, owner, and exceptions.

For immutable logs/backups, immediate per-event deletion may be infeasible or disallowed. Record **the reason, scope, restricted permissions, duration, and restore safeguards**; never promise full deletion everywhere without evidence.

### 12.4. Deletion logs also require separate retention

If log-deletion jobs record excessive details about requesters, they can create **new sensitive copies**. Processing evidence should use controlled request IDs, statuses, and necessary metadata, avoiding repeating phone numbers or transaction details.

## 13. When logs are discovered containing sensitive data

Logging bugs occur during temporary debugging, enabling HTTP body logging, upgrading SDKs, adding exception formatters, or writing `log.error("{}", request)`. Treat this as a finding needing verification and impact-based remediation, rather than assuming unauthorized access already occurred.

### 13.1. Response workflow

```mermaid
flowchart TD
    D[Sensitive data detected in logs] --> S[Stop further logging / reduce emission at source]
    S --> I[Inventory collector, index, archive, vendor, exports]
    I --> A[Assess content, permissions, timestamps, scope]
    A --> C{Secrets or exposure risk present?}
    C -->|Yes| R[Execute appropriate response measures]
    C -->|No/Unclear| V[Verify impact and relevant obligations]
    R --> V
    V --> L[Handle recorded logs per policy and exceptions]
    L --> T[Test normal, error, retry, and downstream paths]
    T --> F[Close finding with evidence and owner]
```

If real tokens or authentication credentials are found, immediately consider **revocation/rotation**, investigate access exposure, and protect related systems per incident workflows. Never paste those tokens into tickets, chats, or investigation evidence.

If personal data is found, accountable teams must assess **data scope, access permissions, whether disclosure occurred, and notification/reporting duties under applicable rules**, then decide remediation. Having a sensitive log entry **does not by itself prove an external breach**, yet must never be ignored.

### 13.2. Fixing the logger does not fix history

A code fix stops `requestBody` from entering logs starting today, yet past logs may linger in indexes, archives, replicas, backups, or vendor systems. Separate steps are needed to audit and handle stored copies per approved permissions and policies.

**Appropriate evidence:** fixed code/config versions, contract tests, inspection results for related indexes, historical remediation decisions, and owner verification status. Avoid exporting entire raw logs as "evidence."

## 14. Accountability assignment and verification

A log classification program requires cross-role coordination:

| Role | Sample responsibilities | Evidence |
|---|---|---|
| Product/Business Owner | Defines business purpose and genuinely needed fields | Purpose statement, field-to-purpose mapping |
| Engineering Owner | Controls loggers and event schemas; limits payloads | Code reviews, schema diffs, contract/log tests |
| SRE/Platform | Manages agents, collectors, indexes, archives, backups, and retention | Configs, IAM, lifecycle jobs, restore tests |
| Security | Builds label criteria, impact assessments, security logging, findings | Classification policy, security reviews, permissions/status |
| Privacy/Legal as assigned | Reviews processing terms, obligations, and applicable exceptions | Assessment records and justified decisions |
| Data Governance | Connects inventory, data map, owners, labels, and currency | Asset ID, flow ID, review status |
| Vendor Management | Controls data sent to observability providers | Recipient list, terms, contacts, suitability confirmation |

Do not assume "SRE owns all logs so Product never needs to explain why fields are logged." Business, implementation, and protection accountabilities require clear ownership.

### 14.1. Checks to embed in release workflows

- **Static/code review:** detect loggers serializing raw objects, headers, or bodies.
- **Contract tests:** verify events emit only allowlisted fields.
- **Runtime log tests:** exercise normal, error, timeout, and retry flows; confirm no unauthorized sensitive data appears.
- **Collector tests:** verify parsers/routing/redaction do not drop labels or create new raw copies.
- **IAM tests:** unauthorized users cannot view or export sensitive streams.
- **Retention tests:** indexes, archives, and exports expire per policy; exceptions tracked.
- **Vendor review:** SDK settings and outbound metadata verified.
- **Restore tests:** post-restore checks prevent expired/validly deleted data from returning to out-of-scope use.

A passing test must record **version, environment, log type, and coverage limits**. Never use staging results alone to claim all production configs match.

## 15. Practice exercise: classifying logs for an ordering service

**Scenario:** An ordering platform runs `checkout-api`, `shipping-worker`, an API gateway, and centralized logging. After an SDK upgrade, gateway logs begin storing full URLs, worker logs print full JSON when shipping partners return errors, and the app sends stack traces to an observability provider. Logs reside in an index with archives and backups; QA occasionally copies production logs to staging to reproduce bugs.

### 15.1. Tasks

1. Build an **inventory of at least eight places that may hold logs**: app, gateway, container stdout, agent buffer, collector, index, archive, backup, vendor, staging, or exports.
2. Distinguish **log type**, **severity**, and **data classification label** for each source. Explain why `ERROR` is not a sensitivity label.
3. Create a field table for events `checkout_started`, `shipping_failed`, and `admin_permission_changed`. Mark permitted fields vs. fields to omit/review further.
4. Identify at least **four ways raw personal data or secrets can appear**: full URL/query, HTTP headers, raw body, exception text, stack traces, or vendor SDKs.
5. Sketch the data map from sources to collector/index/backup/vendor/exports, marking org and production/test boundaries.
6. Propose a classification rule for a **mixed stream** containing one raw-token event among millions of metadata events.
7. Write a remediation plan for loggers, permission policies, redaction, retention, and historical handling without putting real personal data in the write-up.
8. List **evidence** needed to confirm coverage of happy path, exceptions, retries, and middleware/SDK-generated logs.

### 15.2. Suggested solution guide

**Sample purpose statement:** "Record minimal technical events to identify and resolve ordering, shipping, and privileged-access issues within approved system boundaries."

| Event | Fields to consider keeping | Data to omit or review |
|---|---|---|
| `checkout_started` | Timestamp, event name, controlled request reference, app version | Raw URL/query, cookies, email, phone, cart contents if unneeded |
| `shipping_failed` | Request reference, partner code, normalized error type, retry count | JSON payload, name and address, contact number, verbatim response |
| `admin_permission_changed` | Actor reference, action, object reference, timestamp, outcome | Secrets, session tokens, unneeded privilege values and unrelated details |

**Classification guidance:** `checkout_started` and `shipping_failed` may need protection because request references link to orders; permission-change audit logs need integrity and access protection; any stream/index **that already captured raw tokens** must be handled at commensurate sensitivity and incident workflows even if most other events are low-sensitivity. Never assign formal labels without policy backing.

**Protection guidance:** fix emission points, avoid body serialization, use field allowlists, audit HTTP logging middleware and SDKs, restrict index/export access, separate security logs where needed, govern archives/backups, stop copying production logs to test when synthetic data works, and implement historical remediation.

**Evidence guidance:** gateway/collector configs; logging schema diffs; tests across normal/error/retry flows; ACL/read-export tests; lists of archives, vendors, and copies; lifecycle results; token assessment outcomes if applicable; retention and exception decisions.

### 15.3. Self-check on results

A submission succeeds if a reviewer sees **what data can appear at each place, required protection levels, accountable owners, actual purpose, how excess collection is stopped, which copies must be handled, and verification evidence**. Do not invent statutory retention periods or declare a data breach solely from one log containing sensitive data.

## 16. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| "`ERROR` means RESTRICTED; `INFO` means PUBLIC." | Confuses technical severity with security labels | Label by content, impact, and policy |
| "Logs are just metadata so no personal data." | IPs, user IDs, session IDs, order codes link individuals | Assess identifiability via other sources |
| "Having a JSON schema means content is safe." | `message`/`details`/`stack` still carry free text | Allowlists, schema governance, payload checks |
| "Dashboard redaction is enough." | Raw indexes, search APIs, or exports still hold raw values | Protect at source and every storage/transit point |
| "Regex catches all tokens and emails." | Misses variants and prose; masks harmless codes | Combine contracts, avoid excess logging, check context |
| "Logs are encrypted so log raw requests." | Authorized/key-holding users still read; out of purpose | Strip unneeded data first, then add safeguards |
| "Deleting the index deletes all logs." | Archives, backups, exports, vendors, buffers persist | Data map and per-target lifecycle verification |
| "Staging logs need no governance." | May hold production dumps or real customer data | Synthetic data, per-env access, and retention |
| "All logs keep the same retention." | Fails to reflect ops, security, audit, and obligations | Retention by type/purpose and approved policy |
| "Marking RESTRICTED allows logging tokens." | Secrets keep leaking across multiple copies | Stop logging at source, respond, protect history |
| "Only the app logger writes data." | Proxies, SDKs, APM, DBs, exception handlers log too | Inventory the full pipeline and emitters |
| "One passing test proves logs stay safe forever." | Config/SDK changes and error paths alter output | Regression tests, change reviews, drift monitoring |

## 17. Log file classification implementation checklist

- [ ] Distinguished log type, severity, classification label, and retention.
- [ ] Purpose statement exists for each retained log group, never assuming raw payloads are needed.
- [ ] Inventoried applications, gateways, databases, stdout, agents, collectors, indexes, archives, exports, backups, tests, and vendors.
- [ ] Evaluated direct/indirect identifiers, credentials, business secrets, free-form data, and combination risks.
- [ ] Label rules exist at field/event level, with handling for mixed-sensitivity streams/indexes/files.
- [ ] Event schemas, field allowlists, and controls stop loggers from serializing excess objects.
- [ ] Redaction applied at source or earliest suitable point; collector is an extra layer, not the sole one.
- [ ] Tested normal, error, timeout, retry, and middleware/SDK/library-generated logs.
- [ ] Read, search, download/export, and modification rights match sensitivity and job need.
- [ ] Security/audit logs have dedicated integrity, traceability, and retention controls where needed.
- [ ] Data map covers indexes, archives, backups, and third parties; labels/controls survive format conversion.
- [ ] Retention triggers, approved durations, expiry/deletion mechanisms, and tracked exceptions exist.
- [ ] Remediation workflow exists for historical logs if unneeded secrets or personal data are found.
- [ ] Raw production logs excluded from tests whenever synthetic logs suffice.
- [ ] Accountable owners, review evidence, unverified states, and reassessment triggers exist when pipelines change.

**Key takeaway:** **Log file classification is not labeling by `.log` extension or `INFO`/`ERROR` level.** It is understanding **what information logs can hold, consequences if mishandled, where data flows, who gains access, and how long it lives**. Durable protection comes from **not logging excess data at the source**, classifying and restricting genuinely needed data, and controlling copies across collectors, indexes, archives, backups, exports, test environments, and third-party systems.
