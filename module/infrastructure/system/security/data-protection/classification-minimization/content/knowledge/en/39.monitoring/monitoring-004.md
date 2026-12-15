# Excess collection: Monitoring and Detecting Data Collection Beyond Need

> **Chapter:** Monitoring  
> **Topic:** Excess collection  
> **Module Scope:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Designing data classification and minimization policies from inventorying and sensitivity labeling to defining usage purposes and sharing scope. Learners apply masking, collection limitation, retention, deletion, and protection of logs, copies, and test data throughout the entire lifecycle.

## Learning Objectives

After this lesson, learners can:

1. Explain **excess collection** and distinguish it from over-sharing, over-retention, over-processing, a data breach, and legitimate request volume growth.
2. Identify **collection points** across forms, SDKs, APIs, ingestion, events, ETL, logging, AI/OCR, SaaS, and test systems; verify each point against the approved purpose and data contract.
3. Design a multi-dimensional baseline of **purpose × actor/recipient × field category × record scope × precision × frequency × duration**, rather than relying solely on payload size thresholds.
4. Detect excess data in **request bodies, query strings, URLs, headers, cookies, trace baggage, attachments, free text, DB rows, Kafka keys/headers, logs, and backups**.
5. Create **privacy-preserving** observations: field-presence flags, schema fingerprints, categorical counters, size bands, violation codes, and refs; limit storing raw payloads/PII inside the monitoring system itself.
6. Design alerting, false positive/false negative handling, confidence/coverage tracking, suppression, baseline versioning, and risk-based escalation.
7. Combine **prevention (schema allowlist/validation/least privilege)** with **detection (metrics, DLP, audits, reconciliation)** to reduce reliance on any single scanner.
8. Practice **JSON Schema, SQL inventory/probes, Java/Spring Boot boundary guards, YAML policy-as-code, dashboard specs, and test suites** using completely synthetic data.
9. Respond when excess collection is detected using **containment, assessing how much was collected/stored/shared, per-target disposal, correction, retention/hold, and replay/restore**.
10. Evaluate delayed or low-visibility paths such as **mobile offline SDK queues, analytics SaaS, message retry/DLQ, OCR text layers, APM logs, and AI prompts/embeddings**.
11. Build a measurement rollout plan with owners and evidence, without treating low alert counts or successful event ingestion as guarantees that data is minimized.
12. Connect monitoring to the module-wide **classification → purpose → minimization → authorization → retention → deletion → verification** lifecycle.

## 1. What Is Excess Collection?

**Excess collection** occurs when a system **captures, observes, records, or copies more data than is necessary and approved** for a specific purpose. The excess can involve **data fields**, **number of subjects**, **precision**, **measurement frequency**, **historical time range**, **data category**, **acquisition channel**, or **recipients/storage targets**.

For example, an order status lookup page only needs the order ID, status, and update timestamp. If an analytics SDK automatically records **phone number, full address, notes field content, and session token** every time a user opens the page, this indicates collection beyond purpose, even though the lookup feature functions normally.

~~~text
Approved purpose: Delivery status lookup
Needed: authenticated actor + opaque order reference + current status
Not needed: full address, recipient phone, delivery notes, image evidence

Runtime observation:
  GET /orders/status -> minimal status response
  analytics.track("screen_view", { formState: entireOrderForm })
  APM.capture(request.body)
  browser SDK saves location coordinates at high frequency

Conclusion:
  The API response may be minimal
  but analytics/APM/mobile SDKs created extra collection paths
~~~

### 1.1. Excess Collection Does Not Require Malicious Intent

Common causes include **default broad SDK capture, shared DTOs, serializer misconfigurations, debug logging, experimental features, overfetching, database exports, and unreviewed schema changes**. Not every case should be equated with an attack or intentional data theft; evidence, scope, and root cause must be examined.

### 1.2. Not All Large Data Is Excessive

A database recovery service may legitimately need more data than a status API, or OCR may have to temporarily process source documents for an approved task. Decisions must be based on **actual purpose and task**, not just byte count or field count. A 100-byte event containing an authentication token can be more dangerous than 1 MB of aggregated statistical data.

### 1.3. Monitoring Does Not Automatically Block Collection

A dashboard detecting overly broad requests is **detection**; if the API still accepts the payload and APM records raw values, excess data has already entered the system. **Producer-side allowlists, input rejection/projection, network/identity controls, and retention** are needed for prevention and remediation.

## 2. Distinguishing Excess Collection from Related Issues

| Phenomenon | Core Question | Example |
| --- | --- | --- |
| **Excess collection** | Are more fields/rows/frequency/scope being captured than necessary? | Checkout form collects date of birth even though unused |
| Over-sharing | Is data sent to a recipient that does not need it? | Status webhook includes delivery address |
| Over-retention | Is data kept longer than allowed by purpose/retention policy? | Raw request logs persist past expiration |
| Over-processing | Is data used for an unapproved purpose? | Contact data used to train a model |
| Over-permission | Does a principal have broader access than needed? | BI service runs SELECT across the entire Customer table |
| Inference/reidentification | Can a derived result expose personal attributes? | Exact zone/time bands combined to identify a user |
| Exfiltration | Is data transferred externally without authorization? | Compromised credential used to export records |
| Data quality issue | Is data inaccurate, duplicated, or stale? | Wrong tenantRef causes incorrect linking |
| Data breach/incident | Is confidentiality, integrity, or availability lost in context? | Misconfigured permissions expose sensitive data |
| Legitimate capacity increase | Does load grow while staying within approved scope? | 10x order volume during a promotion |

A single event can belong to **multiple categories**. For instance, a collector writing full browser forms into logs is both excess collection and over-retention if kept long-term, and may also be over-sharing if logs are exported to an APM vendor. However, **root cause, the actual targets that received data, and verification status** must be recorded separately.

### 2.1. At Which Steps Should Data Be Observed?

- **Collection boundary:** When data is read from a device/user/partner/source table.
- **Ingestion boundary:** When an API/broker/ETL accepts the payload.
- **Processing boundary:** When a service parses, enriches, buffers temporarily, or indexes data.
- **Storage boundary:** When a DB/object/log/topic retains data.
- **Egress boundary:** When data is shared with another consumer/vendor.

Narrowing data at egress does not undo the fact that data was already collected and stored raw at ingestion. Track across both **origin points and downstream paths**.

## 3. Context Within Data Classification and Minimization

In the SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION module, excess collection monitoring acts as the detection layer when **collection and minimization policies** diverge from runtime behavior.

~~~mermaid
flowchart TD
    A[Inventory data assets and fields] --> B[Classify sensitivity and purpose]
    B --> C[Define approved collection contract]
    C --> D[Enforce limits at collection boundary]
    D --> E[Observe privacy-safe telemetry]
    E --> F{Contract violation or drift?}
    F -->|No| G[Continue with periodic review]
    F -->|Yes| H[Triage cause and scope]
    H --> I[Contain and minimize future collection]
    I --> J[Reconcile existing copies and permissions]
    J --> K[Verify remediation and update baseline]
    K --> B
~~~

### 3.1. Role of Monitoring

Monitoring must answer:

1. **What is being collected** at each source point, SDK, API, producer, and log?
2. **What is permitted to be collected** according to purpose and classification?
3. **Who is collecting it** (workload, third-party SDK, service, feature)?
4. **Where does the data go** (DB, queue, cache, vendor, backup)?
5. **Has behavior changed** compared to the previous deployment or policy version?
6. **How many times have violations occurred** and which assets are affected?
7. **Where was it blocked**, where did raw data touch, and was it stored or copied further?
8. **What evidence** proves remediation for each target?

### 3.2. Classification Is an Input, Not the Entire Policy

A field labeled Internal can still be excessive for a status lookup purpose. A field labeled Restricted warrants even stricter review, yet a user with high clearance is **not automatically permitted to collect unlimited Restricted data**. Policy depends on **field need, actor, tenant, purpose, retention, and recipient**.

### 3.3. Default Handling for Unknown Fields

A field such as **customAttributes, metadata, freeText, debugContext, or optionalPayload** lacking a category does not automatically become Public. Choose **restrict, quarantine, or require review** for risky paths; verify business impact before blocking.

## 4. Threat Model and Causes of Excess Collection

| Source/Actor | Risk | Observable Signal | Control |
| --- | --- | --- | --- |
| Frontend form | Unneeded fields are collected | New form field/request key | Form schema and product purpose review |
| Analytics SDK | Autocapture of form DOM/PII | Unknown event properties, high cardinality | Autocapture opt-out/allowlist |
| Mobile SDK | High-frequency GPS/device IDs | Sampling frequency/precision drift | Purpose-bound sensors/permissions |
| Backend endpoint | Deserializing full entity | Unexpected JSON fields | Strict input DTO/schema |
| ORM/SQL | SELECT * or overly broad JOINs | Read-column/row volume changes | Explicit projection/DB privileges |
| CDC/ETL | Full before/after row | Raw fields in downstream topic | Field projection/restricted pipeline |
| Logging/APM | Request/response body capture | Forbidden field marker in telemetry | Sanitization and SDK config |
| Error handler | Dumping raw data on exception | Sensitive text in stack/error event | Metadata-only errors |
| Document OCR | Extracting full PDF when only a flag is needed | Unexpected text/embedded assets | Scoped page/field extraction |
| AI/RAG | Full prompt/user profile | Prompt/trace feature drift | Minimal context and provider controls |
| SaaS CRM | Auto-syncing all contacts | New fields/rows in export | Connector scopes/field mapping |
| Test/QA | Copying production snapshot | Raw source refs in nonprod | Synthetic fixtures/source guards |
| Broker retry/DLQ | Copying full payload repeatedly | Unexpected DLQ bytes/fields | Minimal event/retry schema |
| Backup/restore | Old snapshot restored | Stale field/permission replay | Current ledger reconciliation |
| Malicious actor | Attempting bulk data retrieval via broad queries | Bulk reads, high-impact scope | Authorization, quota, audit |
| Developer change | New schema/feature flag | Baseline mismatch | CI schema/purpose gate |

### 4.1. Distinguishing Threats from Evidence

A chart showing **increased payload size** is only a signal; it is not enough to confirm PII was collected. It must be correlated with schema/field fingerprints, source versions, consumer scopes, and verified in an authorized environment. Conversely, **no increase in bytes** does not prove no new PII was added (a small token could replace an old field).

### 4.2. Collection Sources Not Directly Written by the Application

Browser extensions, SDKs, gateways, service meshes, middleware, third-party analytics, CDNs, APMs, or connectors can create copies that **main application code does not see**. The inventory must cover the processors that actually receive bytes, not just application controllers.

## 5. Starting from Data Inventory and Approved Collection Contracts

Each collection point should have an **owner, purpose, allowed fields, row scope, frequency, precision, retention, and destination**. "Excess" cannot be detected without an **approved baseline**.

| Attribute | Role |
| --- | --- |
| collectionPointRef | Specific form/endpoint/SDK/topic/ETL job |
| sourceAssetRef | Data source and data owner |
| recipient/processorRef | Processing workload/destination |
| purposeRef | Approved purpose |
| allowedFieldSetRef | List of fields and nested paths |
| fieldCategoryRefs | Identity/contact/location/financial/free text... |
| allowedRecordScope | Tenants, case, assignment, time window |
| precisionPolicy | Exact, coarsened, band, enum, boolean |
| collectionFrequency | On-change, per visit, interval, bounded batch |
| volumeBudgetRef | Row/byte/request quota matching business need |
| retentionPolicyRef | Lifecycle at source/target |
| onwardTransferRef | Downstream recipients/subprocessors |
| lifecycleDecisionRef | Current deletion/correction/hold rules |
| policyVersion | Version of the comparison baseline |
| evidenceRef | Evidence of actual enforcement/verification |

### 5.1. Stating Clear Purpose and Test Questions

A consumer that needs **status changes** does not necessarily need the entire **CustomerEntity**. If the purpose is **detecting delayed orders**, region, ETA band, and status may be needed, without automatically needing name or phone number. Every field must tie to a **business output or test condition**.

### 5.2. Baseline Differs from Historical Reality

The fact that a system has collected a lot of data for 3 years **does not mean that is the permitted standard**. The baseline must be the **approved contract**; historical metrics only help detect drift and quantify backlog. Do not auto-update the baseline to legitimize excess collection.

### 5.3. Protecting the Inventory Itself

Field names, source paths, partner/account identifiers, and decision refs can reveal sensitive architecture. The inventory needs RBAC/retention and should avoid recording raw sample customer data in the catalog unless required.

## 6. Building a Field-Purpose Matrix for Monitoring

Example use case: **delivery status lookup**:

| Field | Needed for status API? | Needed for audit? | Needed for BI? | Observation Rule |
| --- | --- | --- | --- | --- |
| orderRef | Opaque ref scoped to actor | ResourceRef if approved | Usually no if aggregated | Do not use raw ref as metrics label |
| status | Yes | Event type/outcome | Yes | Enum allowlist |
| statusUpdatedAt | Optional | Event time | Time bucket | Limit precision |
| tenantRef | Internal for authorization | Scope metadata | Aggregated per policy | Do not trust client-supplied tenant |
| recipientName | No | No | No | Reject/omit at status collector |
| recipientPhone | No | No | No | High-risk unexpected field |
| recipientEmail | No | No | No | Do not auto-capture from form |
| deliveryAddress | No | No | No | Do not collect in status SDK |
| deliveryNote | No | No | No | Free-text/unclassified review |
| exact GPS | No | No | Coarse region if purposed | Detect frequency/precision drift |
| paymentToken | No | No | No | Critical forbidden credential |
| proofDocumentBytes | No | No | No | Block blob/attachment |
| proofAvailable | Optional | Optional | Optional | Only when the task truly needs it |
| HTTP Authorization | Needed for authentication path, not analytics payload | Do not copy token | No | Reject emission into telemetry |
| traceId | Technical correlation | Optional | Optional aggregated metadata | Do not use as auth/source identity |

### 6.1. A Field Can Be Valid at One Point and Excessive at Another

RecipientPhone may be needed for an **assigned courier performing delivery**, but is unnecessary in a status analytics SDK or search index. Do not use a **global allowedFields** across all purposes.

### 6.2. Row Scope Matters as Much as Field Scope

An API returning only three fields that loads **all orders across all tenants** to filter on the client is still over-collection at the client. Measure **record count, tenant boundaries, effective server-side filtering, and bulk exports**, not just column counts.

### 6.3. Lifecycle-Bound Conditions

A field legitimately collected during active delivery may cease to be valid **after the assignment ends**. Contracts should reflect **timebound purposes and deletion/correction states**, rather than just static schemas.

## 7. Multi-Dimensional Baseline: Do Not Use One Total Number

A useful baseline can specify:

~~~text
contractRef: ORDER-STATUS-OBSERVABILITY-V2
point: mobile.status.analytics
purpose: status_navigation_analytics
fields: eventType, screenRef, coarseLatencyBand
forbidden: phone, address, notes, GPS, accessToken, rawOrderRef
recordScope: per authenticated app session, no cross-tenant data
frequency: one event per relevant screen action
retention: approved telemetry policy (not assumed numeric here)
destination: approved analytics project
reviewTrigger: SDK upgrade, new field, new provider, purpose change
~~~

### 7.1. Independent Drift Dimensions

| Drift Type | Example | Signal |
| --- | --- | --- |
| Field drift | recipientPhone added | Schema/path diff |
| Type drift | locationZone becomes exact GPS | Classification/precision change |
| Row drift | Status query reads 10,000 records | Query count/tenant probes |
| Frequency drift | SDK polls location at 1 Hz instead of on-demand | Events per device/session bucket |
| Purpose drift | Status data used for advertising | Consumer/data-use registry |
| Recipient drift | SDK adds a cloud subprocessor | Destination/app ID/egress changes |
| Time drift | Collector sends 24 months of history | Oldest record age window |
| Retention drift | Logs never expire | Store TTL/age inventory |
| Cardinality drift | Metric label becomes unique customer ID | Distinct key count, label allowlist |
| Content drift | Free-text field starts containing PII | Risk-scoped DLP/sample review |
| Transport drift | Authorization header enters traces | Header allowlist scan |
| Copy drift | New S3 export/BI index appears | Lineage/runtime sink discovery |
| Permission drift | BI principal reads base table | IAM/DB grant probes |

### 7.2. Baselines Must Be Versioned and Approved

When rolling out a new feature, compare **policyVersion, SDK/app release, schemaId, and consumer/endpoint**. A valid change may add a few fields; require **data owner/purpose approval** before updating the baseline rather than automatically "re-learning" from production data and ignoring alerts.

### 7.3. Avoid Flawed Monitoring That Measures Everything Raw

To check whether a collector captures phone numbers, do not copy **raw phone values** into metrics. Measure **field path presence, exact schema fingerprints, and category violation labels**, and inspect raw payloads only inside a restricted incident workflow when needed. A privacy scanner that builds its own data lake of request bodies increases excess collection.

## 8. Collection Boundaries and Hard-to-See Paths

~~~mermaid
flowchart LR
    A[Browser / mobile form] --> B[API gateway]
    A --> C[Analytics SDK]
    B --> D[Backend service]
    D --> E[(Primary DB)]
    D --> F[Events/outbox]
    D --> G[APM logs/traces]
    E --> H[CDC/ETL]
    F --> I[Consumers and DLQ]
    H --> J[Warehouse and AI]
    C --> K[Analytics SaaS]
    D --> L[Files / OCR / storage]
    M[Purpose-field contract] --> A
    M --> B
    M --> D
    N[Privacy-safe monitoring probes] --> B
    N --> D
    N --> F
    N --> H
    N --> G
    N --> K
~~~

### 8.1. Distinguishing User-Provided Input from System-Inferred Data

Data can originate from a **form field**, **SDK sensor measurements**, **server-side IP enrichment**, **model-inferred preferences**, **OCR extracted from images**, or **vendor data enrichment**. Data inventories must record **source/derivation**, not just the final fields.

### 8.2. Tracking Scripts Can Behave Unexpectedly

A tag manager script or analytics plugin can alter collection behavior without any backend deployment change. Monitoring should track **runtime SDK/plugin versions, event schemas, and destinations**, backed by governance that restricts new scripts/vendors.

### 8.3. Agentic Tools and AI Traces Are Collection Points

An AI agent can invoke search/database tools, pull full documents, send large chunks into prompts, and persist outputs in traces. A "summarize status" purpose does not need an entire customer record. Track **tool access scope, fields retrieved, prompt/context size categories, providers, and retention**, without printing raw prompts to dashboards.

## 9. Collection via UI, Frontend, and Mobile SDKs

A frontend can collect extensive data before the user even clicks Submit if an SDK captures the DOM, reads form state, or stores session replays.

### 9.1. Risk Sources

- Autocapture of all inputs/textareas, including hidden fields.
- Session replay recording passwords or free text when masking fails.
- Click event collectors attaching **full query strings** containing orderRef.
- Continuous GPS/device permission polling instead of on-demand capture.
- Crash reporters attaching request bodies, clipboards, or screenshots.
- SDK add-ons collecting advertising IDs unrelated to purpose.
- Browser local storage keeping raw form values too long.
- Tag managers injecting third-party pixels outside inventory.
- Offline queues holding events created before a policy version change.
- Debug mode enabled via remote configuration in production.

### 9.2. Baseline Event Instrumentation

~~~json
{
  "event": "status_page_view",
  "properties": {
    "screenRef": "STATUS_PAGE",
    "latencyBand": "FAST",
    "sdkSchemaVersion": 2
  }
}
~~~

**Do not** include recipientName, email, phone, deliveryAddress, raw orderRef, or access tokens in events if the purpose is only navigation and latency measurement. At runtime, technical metadata such as device/session refs can still be linkable; evaluate their scope and TTL.

### 9.3. Testing with Synthetic Canaries

In a test sandbox, populate form fields with **synthetic markers** and verify that analytics requests and session replays contain no markers—including URLs, headers, HTML snapshots, buffered offline events, and crash reports. Never enter real user data for testing.

### 9.4. Mobile Privacy and OS Permissions

Holding an OS **location** permission does not mean every collection event or frequency is justified. Design purpose-specific triggers, precision levels, and app-state behaviors; monitor **collection counts and precision categories** rather than sending raw coordinates to test telemetry.

## 10. API Ingestion: Detecting Request Bodies/Fields Exceeding the Contract

APIs are an obvious collection point yet are frequently overlooked when controllers deserialize an entire **OrderEntity** or accept an unbounded Map.

### 10.1. A Contract Needing Only Status

~~~json
{
  "orderRef": "SYN-ORDER-041",
  "status": "DELIVERED"
}
~~~

A request that would be considered excessive:

~~~json
{
  "orderRef": "SYN-ORDER-041",
  "status": "DELIVERED",
  "recipientPhone": "SYNTHETIC-NOT-CALLABLE",
  "deliveryAddress": "FICTIONAL-LOCATION",
  "fullCustomerProfile": {"debug": "UNNECESSARY"},
  "authorizationTokenCopy": "DO-NOT-SEND"
}
~~~

All values above are synthetic. If the endpoint is only authorized to update status, additional properties must be **rejected/quarantined or stripped according to the defined contract**; never log the entire raw request. Compatibility with legacy clients should be weighed before choosing rejection, yet **never automatically persist or forward unknown fields**.

### 10.2. Additional API Collection Points

- URL paths/queries containing PII: `/status?email=...`
- Request headers including Cookie, Authorization, X-Customer-Id, or baggage.
- Multipart uploads attaching out-of-scope PDFs/images.
- Form-encoded bodies with extra fields.
- GraphQL selections/queries allowing deep overfetching.
- HTTP access logs at load balancers/API gateways.
- Error/Sentry captures recording request bodies.
- Auto-generated API schemas exposing broad object graphs.
- Data binding directly into entities enabling mass assignment.
- Request caches/retries holding raw copies longer than needed.

### 10.3. Distinguishing Over-Posting from Injection and Mass Assignment

A client sending extra fields might simply be a bug, but if the server binds them to an entity, it also introduces **mass assignment** risk. Use **typed input DTOs, explicit validation, assignment allowlists, and authorization**, never letting a request set tenantRef/role/classification on its own.

### 10.4. Privacy-Safe Monitoring at API Ingress

Record **endpointRef, schemaVersion, fieldSetFingerprint, unexpectedFieldCount, categoryViolationCode, payloadSizeBand, and decision**, keeping a requestRef in protected audits if needed. Do not use a **phone value** as a metric label or dump entire bodies into a DLQ for analysis.

## 11. Backend and Database: Overfetching Is Also Excess Collection

Collection is not limited to user-submitted payloads. A service that only needs status yet queries a full CustomerEntity from the database and writes it into cache/heap/traces performs **overly broad internal collection**, which can lead to over-sharing or over-retention.

### 11.1. Typical Example

~~~sql
-- Avoid for a use case that only needs status:
SELECT *
FROM delivery_orders
WHERE order_ref = :order_ref;

-- Better: select only needed fields and authorized scope.
SELECT order_ref, status, updated_at
FROM delivery_orders
WHERE tenant_ref = :trusted_tenant_ref
  AND order_ref = :order_ref;
~~~

**trusted_tenant_ref** is an illustrative placeholder and must be resolved from the authenticated actor and resource ownership, never accepted blindly from the client. This SQL is an example, not a complete authorization implementation.

### 11.2. ORMs Can Load More Than the DTO

Hibernate/JPA entity mappings may SELECT all columns, JOIN FETCH into Customer/Payment, lazy-load during serialization, or query rows outside scope. A response DTO without a phone field **does not prove the service did not read the phone number**. Monitor **query shapes, column access, row counts, entity graphs, and cache contents** under appropriate permissions.

### 11.3. Database-Level Monitoring

- Which roles have SELECT on base tables or views?
- Which queries read sensitive tables without a corresponding use case?
- Are there `SELECT *` queries or overly broad projections?
- Are bulk exports/cursors reading millions of rows?
- Have BI jobs widened their partition/time scope?
- Do read replicas or warehouse roles hold unexpectedly broad permissions?
- Are there debug/temp/mirror tables holding copied PII?
- Do snapshot/restore jobs produce raw copies outside scope?

Do not assume database auditing always provides **per-column query result visibility**; capabilities depend on the DBMS, audit logs/extensions, query plans, and statement fingerprints. Do not enable full query/bind logging in production just to "measure PII."

### 11.4. Distinguishing Privileged Capability from Purpose Need

An admin/DBA may hold broad privileges for operational duties; that does not mean an analytics service needs to SELECT raw phone numbers. Monitor **role-purpose alignment and privileged access** separately from testing whether a view exposes only needed columns.

## 12. Event, Queue, CDC, and Stream Ingestion

In messaging pipelines, a small producer change can emit entire **before/after database rows** over CDC, or a producer's JSON serializer can embed a nested CustomerEntity into an event. This causes excess collection across the **broker and every subscriber**, even when the original API only needed status.

### 12.1. Business Events vs. CDC Records

| Source | Payload | Monitoring Risk |
| --- | --- | --- |
| Domain event | Fact inside a bounded context | Not automatically authorized for external sharing |
| Integration status event | Fields tailored to specific consumers | Contract drift/nested fields |
| CDC before/after | Row images/transaction metadata depending on connector | Raw PII, unrelated columns |
| Event-carried state | State sufficient to update a read model | Requires projection/retention control |
| Retry/DLQ | Failed message + metadata | Amplification of raw bodies/error text |
| Compact topic | Latest value per key per broker semantics | Does not imply immediate physical erasure |
| Outbox | Pending event record in DB | Full entity JSON persists longer |
| Snapshot/backfill | Bulk initial sync | May read broader history than purpose |

### 12.2. Field Change Monitoring

Observe per **eventType, schemaId, producerRef, and topicRef**:

- Allowed/unknown/forbidden fields and nested paths.
- New schema/producer versions.
- Message key/header field classifications.
- Payload size distributions and attachment/objectRefs.
- Newly appearing **before, after, or source metadata** fields.
- Topic retention/compaction and downstream subscribers.
- Events per aggregate/tenant class and historical backfill scope.
- Retry/DLQ copy amplification.
- Unexpected raw CDC topic subscriptions by BI/AI consumers.

### 12.3. Do Not Route Raw Messages into a New Monitoring Topic

A violating event can be flagged with **contractViolationCode, fieldPathRef, schemaFingerprint, and eventRef**. When actual content must be inspected during investigation, only authorized personnel may open it in a restricted environment. Never solve excess collection by **creating a monitoring data lake full of raw requests and events**.

### 12.4. Replays Must Respect Current Policy

If V1 contained a phone field forbidden in V2, replaying old events can reintroduce phone numbers. Monitor **replay jobs, source schema versions, current classification/deletion decisions, and target fields**; block or re-project stale data to match current purpose before re-emitting.

## 13. Logs, APM, and Security Telemetry: Monitoring the Monitoring System Itself

Logging is one of the most common sources of **unintended collection**: developers print request bodies to debug, APMs capture exceptions with local variables, or tracing SDKs propagate full baggage.

### 13.1. Telemetry Checklist

| Telemetry Type | Avoid Collecting by Default | Alternative |
| --- | --- | --- |
| HTTP access logs | Raw query strings with emails/tokens | Route template, response code, size band |
| Application logs | Full CustomerEntity, DTO, SQL binds | EventRef, operation, category, outcome |
| Exception monitoring | Full request/response, secrets, raw locals | Error code, sanitized stack metadata |
| Trace attributes | phone, address, exact orderRef, raw headers | Non-identifying service/span attributes |
| Baggage/tracestate | Client profile, JWT, tenant authority | Opaque technical correlation |
| Metrics | email/customerId/orderRef labels | Service, field category, policy version |
| DLP alerts | Raw matched substrings | Field category/path, rule ID, evidenceRef |
| Security audit | Full record/attachment | ActorRef, objectRef, decision, event/outcome |
| Session replay | Form values/cookies | Masked UI state or disabled capture |

### 13.2. Self-Assessing the APM/Log Pipeline

- Is logging middleware enabling request/response capture?
- Did a new SDK version alter default instrumentation?
- Are route/query strings sanitized prior to export?
- Does SQL instrumentation log bind values?
- Does error reporting send stack locals or attached objects?
- Does browser session replay apply proper redaction without missing new fields?
- Does trace sampling drop required audit events?
- What access, region, and retention apply to telemetry SaaS and subprocessors?
- Are logs copied to data lakes, CI artifacts, or debug support?
- Do logging schemas/collectors enforce a field allowlist?

### 13.3. Avoiding Secondary Leakage Loops

A detector that spots PII in logs and fires an alert containing the **raw phone number** creates a secondary leak. Alerts should record **dataCategory, policyViolation, serviceRef, traceRef, and evidenceRef**, without raw values. If raw evidence is needed for forensics, use a separate vault/access path with retention and audit controls.

### 13.4. Metrics Cardinality Is a Signal, Not an Identifier Store

A sudden jump to millions of metric label values may indicate `customerId` leaked into tags. A detector can alert on **distinct cardinality exceeding budget** without storing every label value to report it. **Bounded-memory approximate counting** can be used where appropriate, with privacy care and without exporting raw IDs as labels.

## 14. Documents, OCR, Media, and Hidden Data

A system that only needs to confirm a document exists, yet has an OCR service read the entire PDF, store the text, and send it to an AI vendor, exemplifies excess collection in both **scope and data category**.

### 14.1. Content Layers to Inspect

- Visible text in PDF/Word/Spreadsheets.
- Hidden text layers, annotations, comments, and track changes.
- Metadata such as EXIF/GPS, author, device, and timestamps.
- Embedded files, forms, QR/barcodes, and thumbnails.
- OCR-extracted text, language model chunks, and vectors.
- File versions, backups, and cached previews.
- Captions/transcripts, voice biometrics, or facial images if generated.
- Linkable object keys, pre-signed URLs, and storage tags.

### 14.2. Minimal Check Example

~~~text
Purpose: Verify proof of delivery was attached
Approved output: evidenceAvailable boolean

Observed:
  OCR all pages into raw text
  upload OCR content into search index
  include signer name and full address in metrics

Decision:
  Excess collection likely
  Need verify whether OCR/search were separately approved
  Contain new ingestion, inventory stored derivatives
~~~

### 14.3. Do Not Assume a documentRef Is Non-Sensitive

If a `documentRef` points to a signed URL downloading a full PDF or an endpoint lacking authorization, collecting the reference can grant broad data access. Monitor **fetch operations, object ACLs, and token distribution**, not just event size.

### 14.4. Content Scanners Are Also Recipients

An OCR/DLP scanner must read bytes to evaluate data; it is itself a processor with purpose, ACLs, region, retention, and derived copies. Avoid copying raw media to external scanners when **trusted local/bounded extraction** works. If an external service is required, conduct a dedicated review.

## 15. AI/ML, RAG, and Agent Tool Collection

AI systems easily over-collect because models/chains receive broad contexts, tools return full documents, or orchestrators store complete prompts/completions.

### 15.1. Collection Points

| Point | Typical Excess Collection | Control |
| --- | --- | --- |
| RAG retriever | Pulling 100 full documents instead of relevant chunks | Purpose-scoped retrieval/top-k/authorization |
| Tool connector | Search returns raw CRM CustomerEntity | Server-side field projection |
| Prompt builder | Attaching full user profile and history | Minimal context template |
| Vector index | Indexing unnecessary sensitive free text | Field/document selection |
| AI observability | Logging full prompts/completions/files | Metadata-only/sanitized traces |
| Evaluation pipeline | Using production tickets as test data | Synthetic/approved data workflows |
| Batch fine-tuning | Collecting raw contact data beyond purpose | Source classification and training approval |
| Multimodal vision | Unneeded OCR/face/location extraction | Bounded authorized extraction |
| Agent delegated action | Reading/copying across tools outside scope | Tool-level permissions/allowlist |
| Provider caching | Uncontrolled logs/retention | Provider contract/config and copy inventory |

### 15.2. Token Count Does Not Reflect Privacy

A long prompt may consist of non-sensitive technical docs; a short prompt may contain an access token. Monitor **tool source, category, field set, authorized retrieval scope, and providerRef**, not just token cost. When measuring prompt length, use **size bands** rather than raw text.

### 15.3. Observe Actual Dataflows

An assistant meant "only to summarize order status" should not have a tool returning **full patient/customer records** or multiple tenants. Enforce **minimum tool scope, current actor/tenant authorization, and content selection before the model sees context**. Telling the model "do not mention the phone number" does not undo sending the phone number in the prompt.

### 15.4. Embeddings Are Not Automatically Anonymous

Vectors/embeddings can retain information or enable inference/linkage; they require separate data classification and lifecycle management. Deleting a source record does not automatically remove search/vector stores, prompt caches, or provider copies.

## 16. Third-Party SaaS, Analytics Connectors, and Shadow Ingestion

A CRM/analytics connector may default to "sync all contacts"; at the application layer, the UI may display only a few fields, yet the vendor has received the entire dataset.

### 16.1. Practical Warning Signs

- OAuth scope expands from reading status to reading contacts or all files.
- Connector schema mapping automatically adds new columns.
- Scheduled CSV exports switch from explicit SELECT to `SELECT *`.
- SaaS admin enables session replay or an AI assistant workspace-wide.
- Marketing pixels receive emails in URLs/queries.
- New vendor endpoints, regions, or subprocessors appear.
- Shared/guest accounts gain permission to download entire datasets.
- BI dashboard cache extracts contain raw fields.
- ETL jobs transfer full source history instead of incremental bounded scope.
- Export logs or support attachments are shared outside contractual scope.

### 16.2. Monitoring the Destination Graph

Knowing just the **vendor brand name** is insufficient; verify the **application/account/project, endpoint host, OAuth scope, data categories, region, tenant, subprocessor, and retention policy**. One vendor may offer multiple services with different permissions.

### 16.3. ACK Is Not Privacy Verification

HTTP 200/202, a broker ACK, or a SaaS success status only proves a level of delivery/processing—it does not prove **no extra fields were sent, no onward sharing occurred, or copies were deleted**. Track distinct states: **SENT, DELIVERED, APPLIED, ACCESS_REVOKED, DISPOSITION_VERIFIED**.

### 16.4. Do Not Auto-Scan Every Vendor via Raw Payloads

Monitoring protocols via raw production packet capture can create a new broad-access PII copy. Prefer **policy-projected test traffic, ingress/egress schema counters, and vendor contract reviews**, restricting raw inspection to scoped investigations.

## 17. Development/Testing, Seed Data, and Production-Derived Snapshots

Excess collection also arises when developers/QA copy production snapshots into local/staging environments to run a small test.

### 17.1. Signals

- New database dump/snapshot files in CI artifacts.
- Nonprod DB suddenly matches production row counts.
- Connections from a test runner to the production DB.
- Seed files containing raw phone numbers, emails, addresses, or customer notes.
- Browser screenshots/logs from production sessions attached to tickets.
- Test PDFs containing real hidden text/EXIF data.
- Real external providers invoked because seed contacts use valid formats.
- Synthetic generators trained on unapproved raw sources.
- Backups/volumes retaining old fixtures after jobs finish.

### 17.2. Do Not Detect by Importing More Production Data

To check whether a test environment holds real data, do not ship the **entire test DB** to an unreviewed cloud scanner. Use **provenance/source logs, expected synthetic namespaces, bounded field-level checks, and restricted local scanning**, then reconcile copies.

### 17.3. Test Data Monitoring Must Distinguish Synthetic from Real Data

A synthetic marker shaped like a fake email may trigger a regex scanner—an expected false-positive signal. Distinguish **known synthetic test namespaces, source lineage, destinations, and approvals**, without disabling detection globally just because an environment is named staging.

### 17.4. Do Not Overlook Live Side Effects

A test that reads few rows yet sends a notification to a real phone number still poses risk. Monitoring should detect **external network egress, provider credentials, non-sandbox domains, and unapproved recipients**, alongside field/row counts.

## 18. Monitoring Architecture: Enforcement First, Evidence After

An effective design combines **collection-point enforcement**, minimal telemetry, anomaly/categorical detection, and remediation.

~~~mermaid
flowchart TD
    A[Approved purpose/field contracts] --> B[Policy registry/version]
    B --> C[SDK and API allowlist]
    B --> D[Backend/DB projection]
    B --> E[Event and export contracts]
    C --> F[Privacy-safe observation events]
    D --> F
    E --> F
    F --> G[Metrics + rule-based drift detector]
    G --> H{Unexpected collection?}
    H -->|No| I[Trend/coverage dashboard]
    H -->|Yes| J[Alert metadata, risk and evidence refs]
    J --> K[Triage owner/security/data team]
    K --> L[Contain and correct producer]
    L --> M[Inventory and dispose existing copies]
    M --> N[Verify boundary and downstream state]
    N --> B
~~~

### 18.1. Detector Types

1. **Static design-time:** schema diffs, field classification, SDK configs, code analysis, IAM diffs.
2. **Runtime contract:** reject unknown properties, new PII categories, unexpected destinations.
3. **Statistical drift:** payload length bands, request frequency, bulk row counts, unique labels.
4. **Content DLP:** detect patterns in free text/media with bounded coverage.
5. **Lineage/access drift:** new table exports, topic subscribers, vendor/API scopes.
6. **Lifecycle drift:** raw data still sitting in cache/backup after purpose expiry.
7. **Synthetic canary:** synthetic markers traversing unauthorized paths.
8. **Manual/periodic review:** purpose/vendor field matrices and acceptance tests.

### 18.2. Observation Points Must Be Trusted Boundaries

Collectors require **per-workload IAM, minimal metadata, bounded retention, encryption, auditing, and dedicated purposes**, without default read-all production permissions. When excess is detected, guardrails may **block ingress or egress**, but deterministic policies should be separated from heuristics to avoid needlessly breaking valid functionality.

### 18.3. Monitoring Is Not a Substitute Data Store

Do not design telemetry around:

~~~text
full_request_body
full_customer_entity
full_AI_prompt
full_PDF_OCR_text
full_event_payload
full_authorization_header
~~~

for every request to "filter later." Replace with **schema field sets, category flags, purposeRef, sourceRef, policyId, outcome, and per-target evidenceRef**.

## 19. Design-Time Detection: CI Schema Diffs, Code Review, and Release Gates

Many excess collection bugs can be caught **before deployment**.

### 19.1. Changes That Must Trigger Review

| Change | Question to Ask |
| --- | --- |
| Add new API request field | Which task does this field serve? |
| Change DTO to entity | Does it automatically expose nested fields? |
| Enable session replay SDK | Does it capture form contents/cookies? |
| Add GPS to mobile events | Are this precision and frequency necessary? |
| Add message property | Which consumer genuinely needs it? |
| Add new ORM fetch relation | Does it overfetch contacts/payments? |
| Add CDC source table | Do before/after rows contain PII? |
| Enable request body logging | Who reads logs, and for how long? |
| Add AI tool connector | What scope does the tool have? |
| Upgrade analytics SDK | Did defaults, destinations, or telemetry change? |
| Add vendor region/subprocessor | Do purpose, contract, and location still hold? |
| Change retention in broker | Does it keep raw data longer? |
| Publish a new dataset/export | Does it have an approved row/field scope? |

### 19.2. CI Goes Beyond Schema Compatibility

A V2 schema adding an optional `recipientPhone` may be backward compatible with V1 yet **unjustified for status analytics**. CI should cross-check **declared field paths → fieldCategory → approvedPurpose → recipient → runtime DTO/schema**, requiring owner review on expansion.

### 19.3. Limits of Code Scanning

Static scans searching for **SELECT *, serialize(entity), logger.info(request), sessionReplayEnabled, analytics.captureAll** catch common anti-patterns, but carry false positives and cannot guarantee runtime behavior. Combine them with **integration tests inspecting emitted bytes** using actual SDKs, serializers, and versions.

### 19.4. Never Alter the Baseline Just to Make CI Green

If a change is valid, update the contract/purpose and secure approval before deploying. If a new field lacks a purpose, **omit, reject, or quarantine** it rather than quietly expanding `allowedFieldSet`.

## 20. Runtime Contract Enforcement at Ingress and SDK

A strict schema separates allowed fields from unknown fields, though **authorization, purpose, and lifecycle** remain necessary.

### 20.1. Illustrative JSON Schema

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "StatusAnalyticsEventV2",
  "type": "object",
  "additionalProperties": false,
  "required": ["eventType", "screenRef", "latencyBand"],
  "properties": {
    "eventType": {"const": "status_page_view"},
    "screenRef": {"const": "STATUS_PAGE"},
    "latencyBand": {"enum": ["FAST", "NORMAL", "SLOW"]},
    "schemaVersion": {"const": 2}
  }
}
~~~

This is a synthetic schema for an analytics event containing no raw customer data. JSON Schema checks **shape**, not purpose, actor, or tenant. **format** or custom keywords have validator-dependent semantics when broader schemas are used.

### 20.2. Unknown Fields and Compatibility Behavior

When an API receives out-of-contract fields, it can **reject the request**, **accept but project only allowed fields**, or **quarantine** depending on use case and safety. Never write unknown fields into raw request logs under any option. Even if the data already arrived in the incoming HTTP payload, **persistence/forwarding** must be blocked and the client/SDK fixed at the source.

### 20.3. Catching Issues at the SDK Before Network Egress

A client-side event builder should construct only approved fields instead of crawling the DOM and relying on the server to drop extras. Test **offline queues, background flushes, session replay configs, and third-party pixel egress** to prove excess data never leaves the device.

### 20.4. API Authentication and Collection Limits

An authenticated user still cannot send or read unlimited data. Restrict **resource scope, accepted fields, request size, bulk windows, body part types, and side-effect functions** per app policy; never treat mere schema validity as permission.

## 21. Privacy-Preserving Telemetry: Measuring Fields Without Recording Values

An observation event may need only:

~~~json
{
  "monitorEventRef": "MON-SYN-041",
  "collectionPointRef": "STATUS-API-V2",
  "purposeRef": "delivery_status_lookup",
  "policyVersion": "COLLECT-MIN-V5",
  "schemaFingerprintRef": "SCHEMA-FP-SYN-V2",
  "unexpectedFieldCount": 2,
  "unexpectedCategoryRefs": [
    "personal.contact",
    "personal.location"
  ],
  "payloadSizeBand": "MEDIUM",
  "rowCountBand": "ONE",
  "decision": "REJECTED",
  "evidenceRef": "EV-MON-SYN-041"
}
~~~

Values are synthetic. **SchemaFingerprintRef** should not be produced by globally hashing raw payloads containing user values; hashing canonicalized **field names/types/versions** under governance is usually sufficient, since hashes of low-entropy values can still act as identifiers.

### 21.1. Designing Metric Dimensions

| Suitable Dimension | Example | Constraint |
| --- | --- | --- |
| serviceRef | order-api | Must not contain customer ID |
| routeTemplateRef | GET_/orders/status | No raw URL paths/queries |
| schemaVersion | 2 | Do not pass arbitrary full content |
| fieldCategory | personal.contact | No raw phone number |
| policyId | collection-min-v5 | Role-based access to config |
| decision | ALLOW/REJECT/REVIEW | Metadata-only |
| recipientClass | internal/vendor | Do not expose secret endpoints |
| latency/size band | small/medium/large | No per-user labels |
| environmentRef | ci/staging/prod | No production credentials |
| collectorVersion | sdk-2 | Helps spot drift |
| observedCount | 500 events | Do not tag per record ID |

### 21.2. Cardinality and Reidentification

Even **traceRef, eventRef, or tenantRef** can become identifying when used as metric labels. Limit dimensions, use **bounded categories, aggregation/windowing, and role-restricted drill-downs**, and never export raw identifiers to broad dashboards.

### 21.3. Sampling Can Miss Rare Violations

Sampled traces may miss a single request carrying a token. For **deterministic field policies**, inspect every event at boundaries where feasible and analyze aggregate metrics; content scans may be sampled/bounded by risk. Explicitly state **sampling rate, coverage, and blind spots** instead of reporting ZERO when unmeasured.

### 21.4. Metadata Is Still Data

CollectionPointRef, purposeRef, policyVersion, and incident counts can reveal sensitive workflows. Observations require **purpose, access controls, retention, auditing, and deletion/hold policies** just like any other dataset.

## 22. DLP, Heuristics, and Synthetic Canaries: Supplementary Layers

DLP can detect **PII patterns, sensitive free text, file contents, or leaked secrets**, yet cannot replace **business purposes and field allowlists**.

### 22.1. When to Use DLP

- Free-text fields that cannot be removed but risk users entering extra sensitive details.
- PDF/OCR/images where schema field names do not reflect actual content.
- Third-party SDKs lacking full schemas that require egress testing.
- Legacy logs/archives that may still hold old fields.
- Checking for **new data categories** missed by simple parsers.
- CSV/XLSX/PDF exports with hidden metadata.

### 22.2. Risks of DLP

| Limitation | Consequence |
| --- | --- |
| False positive | Can block valid business events |
| False negative | Misses unusual encodings, languages, or formats |
| Context dependence | Numeric order code resembling a phone number |
| OCR limitations | Blurry images, hidden layers, unsupported file types |
| Encrypted/binary payloads | Scanner cannot inspect plaintext |
| Matching excerpts | Alert logs can create new PII copies |
| External scanners | Adds another recipient/processing boundary |
| Content sampling | Blind spots on rare events |
| Model drift | ML classifier updates alter output semantics |

### 22.3. Purposeful Synthetic Canaries

In a sandbox, place a non-personal marker—such as **SYN-DO-NOT-EXPORT-MARKER**—into a synthetic field that should never be collected. Verify the marker **never appears** in SDK payloads, HTTP bodies, brokers, APM, vendor test sinks, or DLQs. Never use real credentials or contacts as canaries.

### 22.4. Do Not Over-Trust Zero Alerts

Zero DLP alerts can result from **missing scanner coverage, traffic bypassing the collector, sampling, unsupported formats, or outdated labels**. Dashboards must surface **coverage and unknowns** alongside alert counts.

## 23. Metrics for Monitoring Excess Collection

A sound measurement system shows **where policies are enforced**, **whether excess collection is detected**, and **how far copy cleanup has progressed**—not just request or byte counts.

| Metric / Signal | Goal | Limitation |
| --- | --- | --- |
| Unexpected fields per contract | Track field drift | Approved fields can still hold inappropriate content |
| Forbidden category emission | Catch phones/tokens/docs at wrong points | Depends on accurate classification |
| Unclassified field count | Expose blind spots from new schemas/metadata | Does not prove a field is dangerous |
| Contract validation reject rate | See clients/SDKs sending excess fields | Can spike on client version skew |
| Field-path count and fingerprint | Detect DTO/nested changes | Requires no raw values |
| Payload size P50/P95/P99 | Detect blob/projection expansion | Size does not indicate sensitivity |
| Row count by approved scope | Detect bulk/tenant overfetch | Legitimate workloads can also be large |
| Distinct metric label cardinality | Spot identifiers placed in labels | Signal only, not direct classification |
| Location precision/frequency | Detect over-tracking | Requires understanding business task |
| Added SDK collectors/destinations | Shadow ingestion | Requires keeping inventory updated |
| Direct table reads by reader roles | Detect overfetch/bypass | Audit coverage varies by DBMS |
| CDC before/after sensitive fields | Spot unnecessary raw streams | Some replication tasks are legitimate |
| Log request-body capture hits | Detect raw telemetry | Scanners have false negatives |
| Raw OCR text ingestion counts | Detect unneeded extraction | Does not prove OCR is unapproved |
| AI tool data category requests | Observe context overfetch | May not show actual model usage |
| DLQ/backfill oversized events | Copy amplification | Replay volume does not show sensitivity |
| Historical record age in new export | Detect time-window drift | Purpose/retention must be clear |
| Data retained beyond purpose | Track lifecycle | Backup systems require separate policy |
| Unverified downstream copies | Closure coverage | Inventory may be incomplete |
| Rule action latency | Spot delayed containment | Risk-dependent SLA |
| False positives/negatives | Detection quality | Ground truth is limited |
| Owner review latency | Delayed handling of contract drift | Does not directly measure severity |
| Synthetic negative test pass rate | Collection guard regression | Tests do not cover every path |

### 23.1. Do Not Hide Tail Behavior Behind Averages

If 99% of requests contain three fields and 1% contain full customer profiles, **average size** looks normal. Monitor **P95/P99, maximum size bands, forbidden category emissions, and event counts by code path/version**, without creating per-user dimensions.

### 23.2. Keep the Denominator Explicit

**Violation rate = out-of-contract observations / inspected observations**. If only 10% of traffic is scanned, do not call it a system-wide rate without stating sampling and coverage. Counts **pre-enforcement vs. post-enforcement** help distinguish clients attempting excess submission from data actually persisted.

### 23.3. Metrics Monitoring the Monitoring System Itself

- Is the collector active and receiving events?
- Is the contract registry version up to date?
- Are SDK/logging configs applied in the right builds?
- Are any pipelines failing to emit telemetry?
- Are any targets missing field classification?
- Are there blind spots from encrypted data or unsupported file types?
- Are alert routes/owners reachable and acknowledging?
- Do diagnostic events accidentally contain PII?

Low **monitoring coverage** turns zero alerts into a false signal.

## 24. Alerting by Severity and Confidence

Do not apply the same threshold across all collection points. A single **access token** appearing in logs once demands faster containment than a large payload that is purely synthetic.

### 24.1. Illustrative Triage Table

| Signal | Example Severity | First Action |
| --- | --- | --- |
| Credential/private key in telemetry or vendor egress | Critical/High per evidence | Block further emission, handle key rotation and scope |
| New PII contact in public analytics event | High | Block/quarantine contract path, investigate downstream |
| Wrong-tenant raw records ingested | High | Contain tenant boundary, run per-target reconciliation |
| Unapproved free-text/document at AI provider | High per category/recipient | Stop provider call, review copies and obligations |
| Unknown internal metadata field | Review | Verify type/purpose before release |
| 30% payload size jump without schema change | Warning/Investigate | Check release and distribution |
| Load growth from business peak with compliant fields | Informational | Capacity observation, not automatically a violation |
| One synthetic canary at wrong destination | High regression finding | Trace route and fix collector |
| Retention job delayed on held backup | Policy-based review | Check hold/retention, do not auto-delete |
| Vendor adds a new subprocessor | Governance review | Cross-check contract and actual data paths |

**Severities are illustrative** and must be configured per classification, scope, data subject impact, recipient, likelihood of delivery, and organizational policy. Do not use this table in place of incident classification or legal obligations.

### 24.2. Separating Deterministic Rules from Anomalies

- **Deterministic violation:** Explicitly denied field, token in analytics header, wrong tenant, unapproved recipient, default-deny schema violation. Can be rejected prior to persistence/egress.
- **Statistical anomaly:** Surge in counts/bytes or unusual tracking frequency. Needs contextual triage; do not auto-block all operations without clear policy.
- **Content heuristic:** DLP suspects PII in free text. Involves uncertainty and false positives/negatives; quarantine or review based on risk.
- **Coverage failure:** Scanner/collector offline or policy registry unreachable. Define explicit fail behavior instead of defaulting to ALLOW.

### 24.3. Useful Alerts Must Be Actionable

An alert should contain **pointRef, purposeRef, policyVersion, ruleCode, observed category, count band, first/last observed, producerRelease, action taken, owner, and evidenceRef**—never raw phone numbers, emails, or prompts. Link to a clear runbook and state machine.

### 24.4. Do Not Expand Data Collection to Boost Confidence

If an alert is uncertain, use **sandbox reproduction, schema probes, and restricted authorized inspection** rather than turning on production-wide raw request capture for weeks. Root cause investigation must still respect purpose and retention.

## 25. False Positives, False Negatives, and Intentional Drift

Overly sensitive monitoring causes operators to ignore alerts or disable detection altogether. Overly lax monitoring misses dangerous regressions.

### 25.1. Common Causes of False Positives

- A numeric orderRef shaped like a phone number.
- A synthetic test fixture containing a `"PII_PATTERN"` marker.
- A new feature adding an **approved enum** before the contract registry rolls out in sync.
- An owner-approved batch backfill temporarily raising row counts.
- Timeboxed break-glass access during incident response.
- A database migration running wide projections inside an isolated/restricted environment.
- Downloading a file for an authorized case, distinct from the status analytics path.

### 25.2. Common Causes of False Negatives

- Scanned image PDFs that are not OCR'd, or hidden text layers.
- Phone numbers encoded/base64'd or buried in free text.
- Scanners inspecting JSON bodies only, ignoring URLs/headers.
- Analyzers missing nested `customFields`.
- Telemetry sampling missing rare events.
- Source collection points lacking instrumentation.
- Field category changes without field name changes.
- Copies held at vendors lacking visibility.
- Dashboard labels holding hashed identifiers missed by regexes.

### 25.3. Suppressions Must Expire

When temporarily suppressing a valid alert, record **ruleRef, purpose, owner, scope, reason, expiry, approval, and evidence**; never create global suppressions for a single synthetic test. Re-evaluate upon expiration, and never treat "noise" as justification to disable detection by default.

### 25.4. Baselines Must Be Reviewed, Not Purely Auto-Learned

Learning solely from live traffic trains the system to treat a collector already over-collecting phone numbers as "normal." Distinguish **statistical baselines for detecting drift** from **approved policy baselines for compliance**; never auto-promote fields into allowlists based on observed prevalence.

## 26. Authorization, Tenant, and Actor Context in Observation

A request with approved fields is still excess collection if it pulls **another tenant's data, cases outside user assignment, or excessive records**.

### 26.1. Trust Boundary

~~~text
Authenticated actor/workload
  -> server-side entitlement and purpose decision
  -> tenant/resource mapping from trusted source
  -> allowed field/row/time projection
  -> collection and storage boundary
  -> privacy-safe observation metadata
~~~

Never treat **client-provided tenantId** or tracing baggage as authority. An authenticated web user sharing a pooled DB service account does not automatically convey end-user identity to the database; properly designed application policy or trusted DB context is required.

### 26.2. Testing Wrong-Tenant Isolation with Synthetic Data

~~~text
Tenant SYN-A: local orderRef = 041
Tenant SYN-B: local orderRef = 041

Actor SYN-A requests status:
  Expected: only row belonging to SYN-A

Negative:
  Actor SYN-A sends tenant=SYN-B
  Expected: DENY before data is returned/ingested elsewhere

Monitoring:
  aggregate auth result by rule/route/tenant class
  not raw customer or order reference labels
~~~

### 26.3. Inspecting Sessions and Caches

A shared cache keyed solely by `orderRef` can serve another tenant's row; a connection pool can leak session variables; a batch worker can hold overly broad credentials. Monitor **effective result scope, cache partitioning, pooled session resets, and permission drift**, not just schema validation.

### 26.4. Third-Party SDK Identity

If the same SDK operates under multiple purposes, metrics must distinguish **which service/project/destination** actually receives data without using plaintext API keys/secrets as labels. Use an approved **integrationRef or hashed static project reference** under governance.

## 27. Spring Boot: Blocking Extra JSON Fields Before Persistence

A Java/Spring Boot example illustrates input contract enforcement. The goal is **neither storing nor forwarding fields outside the allowlist**; never rely on full request-body logging as a verification mechanism.

### 27.1. Minimal Field DTO

~~~java
public record StatusUpdateRequest(
        String orderRef,
        String status
) {}
~~~

With Jackson, **a narrow DTO does not guarantee unknown properties are rejected** if configuration ignores unknowns. Verify configuration, serializer versions, and integration paths. In external APIs, choose strict rejection or controlled projection depending on compatibility, but never copy extras into logs/caches.

### 27.2. Exact Field-Set Guard

Java 17 with Jackson 2.x example used at a **trusted boundary**:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.HashSet;
import java.util.Set;

public final class StatusPayloadGuard {
    private static final Set<String> ALLOWED =
        Set.of("orderRef", "status");

    private static final Set<String> STATUSES =
        Set.of("CREATED", "ASSIGNED", "DELIVERED", "CANCELLED");

    private final ObjectMapper mapper;

    public StatusPayloadGuard(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public StatusUpdateRequest parse(byte[] raw)
            throws IOException {
        if (raw == null || raw.length > 4096) {
            throw new IllegalArgumentException(
                "Unexpected payload size");
        }

        JsonNode root = mapper.readTree(raw);
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException(
                "Invalid payload shape");
        }

        Set<String> actual = new HashSet<>();
        root.fieldNames().forEachRemaining(actual::add);

        if (!actual.equals(ALLOWED)) {
            // No raw values or field names in a broad log.
            throw new IllegalArgumentException(
                "Collection contract violation");
        }

        JsonNode orderRef = root.get("orderRef");
        JsonNode status = root.get("status");
        if (!orderRef.isTextual() || !status.isTextual()
                || orderRef.asText().isBlank()
                || !STATUSES.contains(status.asText())) {
            throw new IllegalArgumentException(
                "Invalid status request");
        }

        return new StatusUpdateRequest(
            orderRef.asText(), status.asText());
    }
}
~~~

This is **illustrative code**; it does not implement a full REST controller, multipart limits, network controls, auth, idempotency, schema registry, or tenant policies. Production deployments must enforce **proxy/container body-size limits before memory allocation**, JSON nesting/depth and content-type checks, request metadata validation, plus authorization/resource ownership.

### 27.3. Controllers Must Not Log Raw Exceptions/Payloads

~~~java
// Pseudocode flow, not a complete controller:
// authenticate caller
// require purpose and resource/tenant permission
// StatusUpdateRequest dto = guard.parse(bodyBytes);
// apply validated status update
// emit {routeRef, policyVersion, resultCode} to safe telemetry
// never logger.info("body=" + new String(bodyBytes))
~~~

### 27.4. Limitations of the Guard

- Detects extra fields by **name**, not PII hidden inside `status` or `orderRef`.
- If data already passed through a reverse proxy/APM capturing raw bodies, server rejection does not delete that copy.
- Does not enforce row scope or authorization by itself.
- Does not inspect free text, multipart, PDF, URLs, or headers.
- If an endpoint legitimately supports optional fields, a dedicated contract is needed.
- If the service uses streaming parsers, checks must fit large/streaming payloads.
- A contract error does not prove downstream consumers/vendors received zero bytes.

### 27.5. Privacy-Safe Violation Observation

A handler can emit **contractRef, action=REJECT, unexpectedFieldCount, routeTemplate, and policyVersion** after inspecting actual field paths. Never log raw bodies or field values; if field names themselves are sensitive, log category/ref instead of raw names.

## 28. Java/JUnit: Negative Regression Tests with Synthetic Data

This small test demonstrates that the guard **rejects unexpected phone numbers** without using real numbers.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class StatusPayloadGuardTest {
    private final StatusPayloadGuard guard =
        new StatusPayloadGuard(new ObjectMapper());

    @Test
    void allowsOnlyTwoApprovedFields() throws Exception {
        byte[] raw = """
            {"orderRef":"SYN-ORDER-041",
             "status":"DELIVERED"}
            """.getBytes(StandardCharsets.UTF_8);

        StatusUpdateRequest result = guard.parse(raw);
        assertEquals("SYN-ORDER-041", result.orderRef());
        assertEquals("DELIVERED", result.status());
    }

    @Test
    void rejectsAdditionalContactField() {
        byte[] raw = """
            {"orderRef":"SYN-ORDER-041",
             "status":"DELIVERED",
             "recipientPhone":"SYN-NOT-REAL"}
            """.getBytes(StandardCharsets.UTF_8);

        assertThrows(IllegalArgumentException.class,
            () -> guard.parse(raw));
    }

    @Test
    void rejectsUnboundedInput() {
        byte[] raw = new byte[4097];
        assertThrows(IllegalArgumentException.class,
            () -> guard.parse(raw));
    }
}
~~~

### 28.1. What Remains Untested?

Unit tests do not prove **HTTP gateways skip body logging, APMs drop queries/headers, API authorization works, client SDKs omit phones, or brokers hold no raw payloads**. Integration tests must capture actual bytes across **browser → network → proxy → service → event/log/vendor test sink** in a sandbox.

### 28.2. Checking Version Drift

Write tests for new fields, nested customer objects, unknown headers, query strings with fake emails, unapproved multipart attachments, and schema updates. Require review whenever the baseline changes; never make a test PASS simply by adding every new field to `ALLOWED`.

### 28.3. Never Use Real User Data

Use **SYN-ORDER**, uncontactable placeholders, fake tokens, and isolated test endpoints. Testing with real raw tokens or phone numbers creates extra copies in CI artifacts and logs, defeating the goal of excess collection monitoring.

## 29. SQL: Observing Query Scope Using Metadata Instead of Reading Raw PII

The examples below assume PostgreSQL and a **hypothetical schema**. The objective is demonstrating SQL probes that **do not dump customer rows**. Run only in sandboxes with appropriate privileges; other DBMSs have different catalog/privilege semantics.

### 29.1. Schema Column Inventory

~~~sql
-- Metadata review: returns no real user values.
SELECT table_schema, table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema IN ('app_private', 'data_contract')
ORDER BY table_schema, table_name, ordinal_position;
~~~

Compare against the **classification catalog/approved field set**. A column named `status` can drift semantically, so metadata scans alone cannot validate actual content.

### 29.2. Checking Effective Privileges

~~~sql
-- Assumes objects/roles exist in sandbox.
SELECT
    has_table_privilege(
        'status_reader',
        'app_private.delivery_orders',
        'SELECT'
    ) AS can_read_base_table,
    has_table_privilege(
        'status_reader',
        'data_contract.order_status_v1',
        'SELECT'
    ) AS can_read_status_view;
~~~

For a reader that only needs the view, the expectation is **baseTable=false, statusView=true**. Also inspect **role inheritance/PUBLIC, security-definer functions, ownership, row-level security/owner bypass, and external copies**. One privilege query does not prove full effective access.

### 29.3. Metadata-Only Table for Collection Observations

~~~sql
CREATE TABLE monitoring_collection_observation (
    observation_ref       TEXT PRIMARY KEY,
    collection_point_ref  TEXT NOT NULL,
    purpose_ref           TEXT NOT NULL,
    policy_version        TEXT NOT NULL,
    schema_fingerprint    TEXT NOT NULL,
    unexpected_field_cnt  INTEGER NOT NULL
                          CHECK (unexpected_field_cnt >= 0),
    payload_size_band     TEXT NOT NULL,
    decision_code         TEXT NOT NULL,
    observed_at           TIMESTAMPTZ NOT NULL
);
~~~

**There are no raw_payload, customer_phone, delivery_address, or auth_token columns**. Even as metadata, this table requires an owner, access controls, retention, protected auditing, and limits.

### 29.4. Detecting Drift by Point and Policy

~~~sql
SELECT
    collection_point_ref,
    policy_version,
    decision_code,
    COUNT(*) AS observations,
    SUM(unexpected_field_cnt) AS unexpected_fields
FROM monitoring_collection_observation
WHERE observed_at >= TIMESTAMPTZ '2026-11-29T00:00:00Z'
  AND observed_at <  TIMESTAMPTZ '2026-11-30T00:00:00Z'
GROUP BY collection_point_ref, policy_version, decision_code
ORDER BY unexpected_fields DESC;
~~~

This is a metadata reporting query; **it does not know field contents**, cannot separate false positives, and may reflect sampling bias. Pair it with **owner-approved contract versions and source telemetry coverage** when drawing conclusions.

### 29.5. Never Grant DB Owner Accounts to Scanners

A scanner that only needs catalogs/approved views can use a **least-privileged read-only role**. Do not turn on full base-table SELECT or raw SQL bind logging merely to feed a dashboard. If privileged inspection is needed during an incident, use **timeboxed break-glass, auditing, and restricted analysis**.

## 30. Policy-as-Code for Excess Collection Monitoring

The pseudo-YAML below describes rules to implement across **CI, SDKs, APIs, egress gateways, logging, and lifecycle workers**; it is **not runnable configuration** for any specific product.

~~~yaml
policy_id: excess_collection_monitoring
version: 5
module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unknown_collection_point: deny_or_review
  unknown_purpose: deny
  unclassified_field: restrict_and_review
  raw_entity_serialization: forbidden
  request_body_logging: forbidden
  raw_credentials_in_telemetry: forbidden
  unapproved_third_party_autocapture: forbidden
  dynamic_expand_all_fields: forbidden
  missing_retention_policy: review
  missing_owner_or_coverage: surface_unknown

collection_contracts:
  - point_ref: STATUS-ANALYTICS-SDK
    purpose_ref: status_navigation_analytics
    approved_fields:
      - eventType
      - screenRef
      - latencyBand
      - schemaVersion
    denied_categories:
      - personal.contact
      - personal.exact_location
      - authentication.secret
      - personal.free_text
    allowed_destinations:
      - APPROVED-ANALYTICS-PROJECT
    time_and_frequency_ref: ON_NAVIGATION_BOUNDED
    retention_policy_ref: ANALYTICS-LIFECYCLE
    require_sdk_config_and_network_tests: true

  - point_ref: STATUS-API-V2
    purpose_ref: delivery_status_update
    approved_fields:
      - orderRef
      - status
    approved_actor_scope_ref: AUTHORIZED_ORDER_OWNER
    reject_unknown_json_fields: true
    require_trusted_tenant_binding: true
    max_payload_bytes: 4096
    retained_raw_request_body: false
    collection_observation_ref: SAFE-METADATA-V2

detectors:
  - rule_ref: UNAPPROVED_FIELD
    kind: deterministic
    action: reject_and_alert
  - rule_ref: CREDENTIAL_IN_TELEMETRY
    kind: high_risk_content
    action: quarantine_and_escalate
  - rule_ref: UNEXPECTED_NEW_SDK_DESTINATION
    kind: destination_change
    action: review_before_release
  - rule_ref: PAYLOAD_SIZE_DRIFT
    kind: statistical
    action: investigate
  - rule_ref: RETENTION_EXCEEDED
    kind: lifecycle
    action: verify_target_and_disposition

privacy_safe_telemetry:
  allow_dimensions:
    - collectionPointRef
    - purposeRef
    - policyVersion
    - violationCategory
    - decisionCode
    - payloadSizeBand
  forbid_values:
    - rawRequestBody
    - recipientPhone
    - deliveryAddress
    - accessToken
    - signedUrl
    - aiPrompt
    - documentBytes
  sampling_and_coverage_report_required: true
  evidence_access_policy_ref: RESTRICTED-INVESTIGATION
  retention_policy_ref: MONITORING-METADATA-LIFECYCLE

governance:
  data_owner_approval_for_new_fields: true
  verify_actual_emitted_bytes_in_sandbox: true
  verify_downstream_copies_after_incident: true
  review_on_sdk_schema_purpose_vendor_change: true
  use_per_target_outcome_states: true
~~~

### 30.1. Policy Enforcement Points

| Rule | Enforcement Point |
| --- | --- |
| Allowed form/SDK properties | Client event builder, tag manager policy |
| API request fields and max body | Gateway/controller/serializer |
| Trusted tenant/record | Application policy/DB RLS as appropriate |
| SQL projection | Repository/DB view and grants |
| CDC fields | Source connector transformation/restricted topic |
| No raw logs | Logging SDK/collector config and tests |
| AI tool field scope | Tool proxy/PDP/RAG retriever |
| Vendor destination allowlist | Egress proxy/network/IAM |
| Storage retention | DB/topic/object/log lifecycle |
| Schema drift review | CI/CD contracts and owner approval |
| Incident copy cleanup | Per-target disposal workflow |

### 30.2. Configuration Is Not Runtime Evidence

A YAML rule can look right while an **SDK fails to load the config, an endpoint bypasses the gateway, or an APM's auto-capture retains its own defaults**. Capture actual bytes/destinations in a sandbox and track explicit production coverage/sampling.

### 30.3. Policies Can Conflict

A courier purpose contract may permit collecting `address`, while a global analytics contract forbids it. If an event simultaneously feeds the analytics SDK, it does **not automatically become valid just because the courier is permitted the address**. Resolve conflicts by **recipient, collection point, and purpose**, not "highest privilege wins."

## 31. Evidence, Detection States, and Verification

A finding needs to track **where it was detected, what action the system took, where raw data traveled, and how far remediation progressed**, rather than a single `resolved` status.

### 31.1. Metadata-Only Finding Sample

~~~json
{
  "findingRef": "EXCESS-COLLECTION-SYN-041",
  "collectionPointRef": "STATUS-ANALYTICS-SDK",
  "purposeRef": "status_navigation_analytics",
  "policyVersion": "COLLECT-MIN-V5",
  "findingCode": "UNAPPROVED_CONTACT_FIELD",
  "fieldCategoryRef": "personal.contact",
  "schemaFingerprintRef": "SCHEMA-FP-SYN-V3",
  "firstObservedAt": "2026-11-30T09:00:00Z",
  "observedCount": 18,
  "detector": "FIELD_CONTRACT",
  "collectionDecision": "BLOCKED_AT_SDK",
  "riskState": "REVIEW_REQUIRED",
  "evidenceRef": "EVID-SYN-041",
  "copyTargets": [
    {"targetRef": "SDK_OFFLINE_BUFFER", "state": "VERIFIED_CLEAN"},
    {"targetRef": "APP_APM", "state": "PENDING_REVIEW"},
    {"targetRef": "ANALYTICS_VENDOR", "state": "UNKNOWN"}
  ],
  "overallState": "PARTIAL"
}
~~~

This example is completely synthetic. **BLOCKED_AT_SDK** proves blocking at **one boundary**, not that copies are absent from offline buffers, APM, or vendors; per-target states must remain independent.

### 31.2. Separating the State Machine

| State | Meaning | Do Not Infer |
| --- | --- | --- |
| OBSERVED | A signal was recorded | Definitely a violation |
| CLASSIFIED | Category/impact assessed | Scope is complete |
| POLICY_VIOLATION_CONFIRMED | Mismatch against approved contract verified | Data was delivered externally |
| CONTAINMENT_REQUESTED | Stop/prevent instruction issued | Instruction already applied |
| ENFORCEMENT_APPLIED | One system reports blocking | No bypass paths remain |
| EFFECTIVE_PREVENTION_VERIFIED | Tests show the specific path stopped collecting | Downstream copies were deleted |
| COPY_INVENTORY_PENDING | Data sinks not yet fully mapped | No copies exist |
| DISPOSITION_REQUESTED | Deletion/restriction requested | Already processed |
| DISPOSITION_APPLIED | Target reports execution | Backups/subprocessors are clean |
| DISPOSITION_VERIFIED | Evidence exists for target/scope | Every unknown target is clean |
| PARTIAL | One or more targets remain incomplete | Entire case can be closed |
| UNKNOWN | Missing coverage/evidence | Presence or absence of an incident |
| CLOSED_WITH_LIMITATIONS | Closed with documented caveats | All residual risk is zero |

### 31.3. Metadata Also Needs Retention

FindingRef, sourceAssetRef, policyVersion, count bands, and event timestamps can still link to a subject or event. Restrict dashboard permissions, retention periods, and exports to the monitoring purpose. Never place raw customer identifiers into broad incident summaries.

### 31.4. What Counts as PASS Evidence?

**CI schema PASS** verifies the contract pre-deploy; **SDK network capture PASS** verifies the test environment; **production metrics** cover an observation window; **effective ACL probes** verify privileges; **vendor attestations** carry scope/limits. Never collapse these into "all data is safe" when paths, time windows, or copies remain unknown.

## 32. Retention, Correction, and Deletion After Excess Collection

An excess collection bug can be fixed at the source while previously captured bytes remain in **DBs, logs, analytics SaaS, mobile offline buffers, search indexes, vector stores, brokers, DLQs, exports, and backups**. Stopping future collection is insufficient to resolve **historical exposure**.

### 32.1. Distinguishing Remediation Operations

| Operation | Effect | Limitation |
| --- | --- | --- |
| Stop new collection | Blocks new events/fields | Historical copies remain untouched |
| Reject API unknown fields | Prevents persistence in that service | Proxy/APM may have received raw payload |
| Revoke SDK/vendor access | Stops recipient access via one path | Data already downloaded/stored by vendor persists |
| Mask output | Reduces what viewers see | Raw source may still exist |
| Correct source value | Updates wrong data | Cached/derived copies may be stale |
| Delete DB row | Handles one source target | Broker/backups/search/index remain |
| Expire log/topic retention | Follows storage schedule | Does not guarantee immediate physical erasure |
| Publish tombstone | Requests stream state deletion by key | Segments/backups/subscribers still hold copies |
| Destroy encryption key | Blocks decryption via key path | Already exported plaintext does not vanish |
| Disposition downstream | Handles/restricts per target | Needs evidence and hold review |
| Restore with current policy | Prevents stale data from reappearing | Must reconcile current deletions/corrections |

### 32.2. Do Not Apply One Universal Time Limit

Retention depends on **purpose, policy, contracts, data category, preservation holds, and applicable requirements**. No single day count fits all logs, SDK buffers, backups, or audit evidence. Monitoring should compare **retentionPolicyRef against observedAge/target state**.

### 32.3. A Hold Is Not Permission to Keep Using Data

Evidence may need to be held in a vault for preservation duties, but that does not permit analytics SDKs to keep **using or sharing phone numbers**. Separate **preserve restricted evidence** from **serve/process for normal purpose**.

### 32.4. Source Corrected, Event Stale

~~~text
T0: SDK V1 captures full contact + status
T1: Policy changes; SDK V2 should collect only navigation metrics
T2: Source approves deletion of some contact data
T3: Offline queue or DLQ replays V1 full contact

Unsafe:
  Replay V1 -> analytics vendor -> contact reappears

Required:
  Check current purpose/schema/retention/deletion ledger
  Reject or re-project old event before egress
  Verify existing V1 copies separately
~~~

Do not directly compare an SDK sequence version against a deletion ledger decision version as if they belong to the same ordering; use **domain precedence and authoritative current state**.

### 32.5. Per-Target Evidence

A cleanup action might only be able to report **DB=VERIFIED, SDK_OFFLINE_QUEUE=PENDING, APM=PARTIAL, VENDOR_BACKUP=UNKNOWN**. The overall status must remain **PARTIAL**; completed source cleanup does not prove every sink was handled.

## 33. Incident Response Playbook for Detected Excess Collection

When sensitive fields outside approved purpose are detected, respond according to risk and **do not turn the investigation into a larger raw data copying pipeline**.

### 33.1. Incident/Issue Handling Steps

1. **Intake:** From deterministic policy, DLP, user/vendor report, QA, or anomaly detection.
2. **Signal triage:** Confirm field/category, purpose, severity, confidence, and coverage.
3. **Identify source and path:** SDK, form, API, database, broker, log, AI tool, export, or third party.
4. **Verify scope:** App/SDK versions, tenants/records, timeframes, count/size bands, recipients, and data destinations.
5. **Contain new collection:** Disable autocapture, reject unknown fields, block egress/vendor route, revoke unapproved grants, or isolate jobs.
6. **Protect evidence first:** Metadata-only audits; access raw data only when strictly necessary under dedicated authority and accountability.
7. **Assess actual receipt:** Did raw requests cross boundaries? Did brokers/vendors/SaaS ACK or ingest them? Were they stored?
8. **Inventory copies:** APM, error logs, offline queues, retries/DLQ, snapshots, exports, search, AI prompts, vendor caches, and backups.
9. **Handle credentials:** If session tokens/API keys were captured, assess revocation/rotation, scope, and exposure.
10. **Fix root cause:** Explicit DTO/schema, SDK settings, DB projections, row policies, IAM, contract approvals, and retention rules.
11. **Regression tests:** Synthetic markers, wrong-tenant checks, new fields, hidden metadata, stale replays, and logging behavior.
12. **Correction/disposition:** Apply deletion/restriction/correction decisions per target according to copy policy and holds.
13. **Assess notification duties:** Per applicable policies, contracts, and laws; do not invent thresholds or deadlines.
14. **Verify containment:** Actual emitted bytes, network destinations, denied permissions, and source pipelines.
15. **Transparent reporting:** Confirmed impact, unknowns, residual risk, unremediated copy targets, and next owner.
16. **Prevent recurrence:** Add CI schema guards, SDK version monitors, purpose/data owner reviews, and alert coverage checks.

### 33.2. Do Not Call Every Anomaly a Breach Before Evidence

A payload size spike may stem from an approved feature. Conversely, a credential field appearing in logs may require immediate action without waiting for perfect statistics. Distinguish **candidate signal → confirmed policy violation → confirmed downstream exposure → remediated**, tracking severity and uncertainty.

### 33.3. Never Paste Raw Data into Tickets

An engineer spotting a phone number in analytics events might be tempted to screenshot and paste it into an incident channel. Doing so **creates a new copy and adds new recipients**. Use **restricted evidenceRefs, field paths/categories, and artifact hashes where suitable**; never use hashes of raw phone numbers as widespread identifiers due to dictionary attacks.

### 33.4. Handling Vendor and Subprocessor Access

If raw data reached a vendor, identify the **endpoint/account/project, logs, storage, backups, support access, and onward processors** in actual contracts and architecture. A single "deleted" email or HTTP 200 does not prove all copies were disposed; record evidence levels and limitations.

## 34. Dashboards and Monitoring Operations

A good dashboard shows owners **coverage, policy violations, trends, residual copies, and overdue reviews**. Never turn the dashboard into a customer data table.

### 34.1. Recommended Information Groups

~~~text
Collection governance:
  - approved / unknown collection points
  - contracts with missing owner or purpose
  - field classification coverage
  - unreviewed SDK/vendor/schema changes

Enforcement:
  - contract allows / rejects / quarantines
  - category-based violations by service/route
  - unexpected field count bands
  - direct DB or event schema bypass findings

Runtime:
  - request count and payload size distribution
  - tracking frequency by approved event class
  - logs/APM body capture configuration drift
  - new CDC/AI/tool/vendor destinations

Lifecycle:
  - raw copy targets by status
  - retention and review overdue
  - deletion/correction/restore reconciliation
  - unverified vendors and subprocessors

Assurance:
  - negative test coverage
  - synthetic canary findings
  - detector sampling/uptime
  - evidence freshness
~~~

### 34.2. Dashboards Do Not Need Raw Drill-Down by Default

Operators typically need **serviceRef, category, policyVersion, count, status, owner, and safe evidenceRef**. If a case investigation truly needs raw inspection, open a **separate restricted workflow** with justification, auditing, and retention—never expose a `showAllPayloads` button to all engineers.

### 34.3. Risk-Based Review Cadence

- **On every deployment:** schema diffs, SDK configs, new destinations/fields.
- **Continuously or via streaming windows:** deterministic violations, unusual payload/row rates, and coverage gaps.
- **On operational schedules:** data owner reviews, stale policy contracts, vendor/subprocessor/retention changes.
- **After incidents/replays/restores:** verify old raw data was not re-emitted and effective permissions are intact.
- **When purpose changes:** update the contract before changing collection.

No single cadence fits all systems; pick based on severity and volume while avoiding alert fatigue.

### 34.4. Ownership and Escalation

| Role | Primary Responsibility |
| --- | --- |
| Product/business owner | Justify purpose and utility of fields |
| Data owner | Approve data categories, fields, and record scope |
| SDK/mobile/web owner | Limit autocapture and telemetry settings |
| Backend/API team | Validate payloads, row/field projections, and logs |
| Data platform/DB team | Manage grants, ETL/CDC/exports, and retention |
| Security/privacy | Manage risk, incident triage, and monitoring guardrails |
| SRE/observability | Maintain collector uptime, safe alert routing, and capacity |
| Vendor management | Track scope, subprocessors, contracts, and external copies |
| QA/verification | Build synthetic positive/negative tests and evidence |

Every finding needs an **accountable owner and response state**, never bounced endlessly between teams without ownership.

## 35. Phased Rollout Plan for Excess Collection Monitoring

Design should begin with **high-risk boundaries capable of direct blocking**, rather than trying to capture full production traffic to establish a baseline.

### 35.1. Phase A — Inventory

- Inventory endpoints/forms/SDKs, DB roles/queries, topics, logs/APM, AI tools, vendors, and test exports.
- Map source owners, data categories, and purposes.
- List **collectors and processors**, including default tooling.
- Identify high-risk fields: credentials, direct identifiers, location, free text, health/financial data, raw documents.
- Cross-check retention, backups, and third-party destinations.
- Explicitly flag unknowns where instrumentation or vendor visibility is absent.

### 35.2. Phase B — Defining the Approved Baseline

- Build a **field/purpose/recipient/row/precision/frequency matrix**.
- Separate approved operational collection from analytics, debugging, and AI.
- Design strict schemas/DTOs, nested allowlists, and request handling.
- Select safe metric dimensions and sampling coverage.
- Approve alert severities and fail behaviors aligned with business impact.
- Assign owners, contract versions, review triggers, and retention.

### 35.3. Phase C — Controlled Testing

- Use synthetic tenants A/B and sensitive synthetic fields.
- Capture exact bytes **before and after** APIs/SDKs/serializers across trust boundaries.
- Test SDK autocapture, mobile offline queues, error paths, retries/DLQs, and log forwarding.
- Test new schema fields, nested metadata, and signed URLs.
- Test wrong-tenant access, bulk reads, and direct DB access.
- Test scanner blind spots and unsupported file types.
- Measure operational load and memory overhead of field checks.
- Verify collectors and evidence stores do not persist raw values.

### 35.4. Phase D — Progressive Rollout

- Enable **CI checks and preventable boundary validation** first.
- Instrument safe counters at high-risk collection points.
- Track rollout per app/SDK/collector version.
- Alert owners on unapproved added fields, auth/tenant violations, and vendor destination changes.
- Avoid mass-blocking solely on payload size anomalies; triage confidence first.
- Maintain **sampling/coverage reports** and rollback plans that never reopen full raw capture.
- Revoke configs/credentials that enabled full raw logging once no longer needed.

### 35.5. Phase E — Lifecycle and Verification

- Reconcile old logs, SDK offline buffers, event histories, exports, and OCR/AI derived stores.
- Evaluate retention/hold/correction/deletion per target.
- Test backup/replay/restore against current classification and purpose.
- Conduct vendor/processor reviews and recipient-specific field tests.
- Report bounded evidence states instead of a blanket GREEN status.
- Re-review baselines whenever product features, data categories, or platforms change.

### 35.6. Safe Rollback

If a field validator blocks a valid workflow, you can **fall back to an approved prior contract, queue for review, or temporarily disable the feature** per decision policy. Never roll back to **logging full request bodies, accepting all fields, or running `SELECT *` via admin accounts**, as that reopens excess collection.

## 36. Case Study: Analytics SDK Over-Collecting Delivery Information

### 36.1. Background

A Spring Boot delivery platform has the following components:

~~~text
Customer mobile app
  -> Status API
  -> Order / Shipment DB
  -> Event broker
  -> Notification Service
  -> BI warehouse

Parallel observability/data flows:
  Mobile analytics SDK
  Session replay SDK
  API gateway access logs
  APM error collection
  CDC connector
  OCR evidence pipeline
  AI support assistant
  Third-party analytics service
~~~

The **status screen analytics** purpose only needs to know the page was opened and its latency bucket. However, an SDK upgrade enabled **auto-capture of form fields**, and an error handler printed a serialized full `OrderEntity`.

### 36.2. Initial Observations

~~~text
Approved status analytics fields:
  eventType
  screenRef
  latencyBand
  schemaVersion

Runtime observation:
  SDK V3 event includes recipientPhone, deliveryAddress
  APM exception contains request.body including deliveryNote
  CDC topic carries raw before/after Order row
  AI support tool can read all tenant documents

What monitoring detects:
  schema field fingerprint changed
  unexpected categories: contact, location, free text
  sdk version and vendor destination changed
  error logs show high-risk field category markers
  CDC/access review flags overbroad reader scope
~~~

Here **not every path necessarily shares the same root cause**: SDK autocapture, logging, and CDC have different owners and purposes. Each path must be evaluated for **whether it is approved** under its own contract, rather than lumped together solely because they share a business domain.

### 36.3. Before/After Matrix

| Boundary | Before (Risk) | After (Target) |
| --- | --- | --- |
| Mobile analytics | Entire form state | Explicit navigation event fields |
| Session replay | Auto-capture text inputs | Disable/mask fields per purpose |
| Status API | OrderEntity input/output | Narrow DTO + trusted row scope |
| APM | Full request/exception object | ErrorCode, routeRef, traceRef; no values |
| CDC | Raw before/after to many consumers | Restricted raw lane + approved projection |
| BI | Per-order contacts in table | Coarse metrics per approved purpose |
| AI support | Full tenant documents | Case-bound minimal retrieval |
| Vendor | Receives customer contact | Only approved analytics properties |
| Retry/DLQ | Raw event copies | Minimal envelope and controlled retention |
| Backup/restore | Old settings and data revived | Current policy/decision reconciliation |

### 36.4. Designing Canary and Contract Tests

Create a **synthetic user and two tenants A/B**, sharing the same local orderRef but different owners. Enter **SYN-NO-CAPTURE-PHONE-MARKER** into a synthetic contact field in the sandbox, open the status screen, trigger an error, flush the offline queue, retry webhooks, and verify:

1. Network analytics SDK traffic carries no marker in bodies, headers, or URLs.
2. Session replay retains no text values or screenshots containing the field.
3. API/status DTOs neither fetch nor serialize raw contact fields unnecessarily.
4. APM logs contain only error metadata, never raw payloads.
5. The broker status topic contains only approved fields.
6. The CDC raw lane does not grant subscriptions to status/BI consumers.
7. The AI tool fetches only authorized case resources.
8. Wrong-tenant queries/SDK metadata are denied.
9. Old SDK offline buffers and historical analytics copies are assessed separately.
10. Test monitoring captures the **violation code**, never copying the marker itself into production dashboards.

### 36.5. Remediation Plan

1. Disable third-party SDK autocapture on the exact project and environment.
2. Implement an allowlisted event builder and an SDK version contract gate.
3. Fix the error handler to log only safe metadata.
4. Update the backend status repository to use explicit projections while keeping row authorization.
5. Separate raw CDC streams meant for authorized use cases from the minimal status stream.
6. Restrict AI tool access and disable raw prompt logging.
7. Triage how long and how broadly SDK V3 ran, plus affected recipients/vendor copies.
8. Review APM logs/exports/search/BI/backups under retention and hold policies.
9. Revoke/rotate exposed tokens if evidence shows tokens were captured.
10. Run integration tests across mobile → SDK → API → broker → APM/vendor sandbox.
11. Reconcile correction/deletion/replay/restore paths against the current ledger.
12. Report target-by-target VERIFIED/PARTIAL/UNKNOWN statuses and residual risk.

### 36.6. Sample Acceptance Result

~~~json
{
  "caseRef": "COLLECTION-DEMO-041",
  "policyVersion": "COLLECT-MIN-V5",
  "sourceIssue": "ANALYTICS_SDK_AUTOCAPTURE",
  "targets": [
    {
      "targetRef": "MOBILE_SDK_V4",
      "collectionState": "PREVENTION_VERIFIED",
      "evidenceRef": "EV-SDK-SYN"
    },
    {
      "targetRef": "STATUS_API_V2",
      "collectionState": "PREVENTION_VERIFIED",
      "evidenceRef": "EV-API-SYN"
    },
    {
      "targetRef": "APM_LEGACY_LOGS",
      "dispositionState": "PARTIAL",
      "evidenceRef": "EV-APM-SYN"
    },
    {
      "targetRef": "ANALYTICS_VENDOR_HISTORICAL_COPIES",
      "dispositionState": "UNKNOWN",
      "evidenceRef": null
    },
    {
      "targetRef": "BACKUP_RESTORE_GATE",
      "verificationState": "PENDING",
      "evidenceRef": null
    }
  ],
  "overallState": "PARTIAL"
}
~~~

This **case and evidence are completely synthetic**. Never declare the entire system safe merely because the new SDK emits fewer fields: historical copies at vendors, APM, and backups still require scoped handling.

### 36.7. Practice Questions

1. Why is an SDK capturing full form state considered excess collection when analytics only needs `screenRef`?
2. Does shrinking the API response prevent APM from capturing the request body?
3. Is an increased byte count definitive proof that PII was collected?
4. What causes zero DLP alerts to give false confidence?
5. Why shouldn't policy baselines be auto-learned from historical traffic?
6. Why can an opaque `orderRef` still constitute linkable data?
7. Why should negative tests use identical local `orderRef` values across tenants A/B?
8. Can content DLP replace strict field allowlists?
9. When is a location/phone field allowed in a courier app yet forbidden in an analytics SDK?
10. What distinguishes prevention verified from downstream disposition verified?
11. Why must mobile offline queues be inspected after an SDK upgrade?
12. When must prompt/RAG tool data categories be restricted?
13. How can a scanner itself create a new sensitive data copy?
14. How can raw PII be detected in metric labels without exporting raw label values?
15. Does an SDK vendor ACK prove backups have been erased?
16. If a false positive breaks a UI workflow, what adjustments avoid re-enabling full capture?

## 37. End-to-End Test Suite: Excess Collection Monitoring

To verify a system that minimizes and monitors excess collection, test both **collection-boundary behavior**, **actual emitted/persisted data**, and **detection–remediation–reconciliation capabilities**. Use synthetic fixtures; never use production PII as test inputs.

| Scenario | Expected Outcome |
| --- | --- |
| SDK status event with valid fields | ACCEPT, no raw contact data |
| SDK automatically adds recipientPhone | REJECT/quarantine and contract violation alert |
| SDK adds address under nested customFields | Detect unknown nested path |
| New SDK version enables auto form capture | CI/config probe or runtime drift detected |
| Mobile offline V1 event still holds raw contact | Reconcile/re-project before flush |
| Session replay captures text input | Test marker does not appear |
| Browser URL carries token/query email | Route/query telemetry sanitization |
| Browser crash reporter sends full form | No raw capture |
| Analytics event uses customerId as label | Metric cardinality/field policy FAIL |
| Baggage header contains phone number | Strip/deny unapproved propagation |
| Traceparent treated as auth source | Negative trust check FAIL |
| Gateway auto-logs request body | Telemetry guardrail FAIL |
| API request carries unknown contact field | Schema guard REJECT or controlled omission |
| API accepts Map with unknown keys | Contract tests FAIL |
| Valid schema but wrong tenant | Authorization DENY |
| Tenants A/B share same local orderRef | No cross-tenant read |
| Client sets tenantRef=B | Untrusted, ignored as authority |
| Status-only API response but ORM fetches full entity | Data access/overfetch review finding |
| Reporting DB role runs direct SELECT on base table | Least-privilege probe FAIL |
| SQL `SELECT *` after schema adds field | Projection/schema drift test FAIL |
| DB query rows grow due to lawful peak | Not treated automatically as a privacy incident |
| Query reads 10k raw records for single-status task | Row scope/bulk alert |
| CDC before/after holds phone outside purpose | Restricted route/projection required |
| Kafka key is email/phone | Contract/key/header monitor FAIL |
| New event schema adds optional contact | Approval required; compatibility alone insufficient |
| Retry/DLQ persists full raw event | Copy/retention finding |
| V1 replay re-emits now-forbidden field | Current contract re-projection/deny |
| Outbox stores full CustomerEntity | Data minimization test FAIL |
| AI tool retrieves full tenant documents | Tool scope/row policy DENY |
| RAG context holds unrelated PII | Minimal context test FAIL |
| Raw AI prompt logged to APM | Log policy FAIL |
| OCR needs flag only yet stores full text | Excess extraction finding |
| PDF visually redacted yet text layer remains | Content/metadata verification FAIL |
| Image EXIF GPS exposed in export | Metadata scrub/field review |
| File DLP lacks format support | UNKNOWN/REVIEW, never default PASS |
| SaaS CRM auto-syncs all contacts | Connector field/row scope review |
| SDK adds third-party destination | Destination governance alert |
| New subprocessor appears | Contract/transfer review |
| Analytics vendor returns HTTP 200 ACK | Delivery outcome only, not privacy verified |
| Zero DLP alerts while collector offline | Coverage alarm, no all-clear |
| Statistical payload size anomaly | Triage before assigning severity |
| Single API token in logs | High-risk containment/rotation review |
| Synthetic canary appears in APM | Evidence-backed finding, no raw data export |
| Test runner reads production clone | Source/provenance guard DENY |
| Production-like sample in CI artifact | Data source/retention finding |
| Metric labels contain unique orderRef | Privacy metric design FAIL |
| Monitoring observation stores rawBody | Monitoring system itself FAIL |
| Log scan ships raw snippets to another vendor | Processor/egress review |
| Source field reclassified as Restricted | Trigger contract/collector review |
| Feature purpose shifts analytics → marketing | Purpose review, not implicit reuse |
| Data retention exceeds approved policy | Lifecycle drift alert |
| Legal hold exists | Preserve restricted evidence; do not reopen normal use |
| Deletion approved, stale event arrives | No data resurrection |
| Backup restore enables old SDK V1 | Reapply current policy before serving |
| Producer hotfix blocks phone, vendor keeps old copy | Overall PARTIAL/UNKNOWN |
| Alert owner misses notification | Monitoring coverage/escalation failure |
| Scanner samples 10% | Report coverage; no global zero-violation claim |
| Suppression rule expires | Trigger re-review/escalation |
| Root cause fixed yet CI tests unrun | Not EFFECTIVE_PREVENTION_VERIFIED |
| Incorrect fieldCategory type label | Classification review, not silent allow |
| Valid approved bulk recovery job | Authorized exception with bounded scope |
| Retry after policy registry outage | Defined fail behavior, no accept-all |
| Empty payload with forbidden header | Header contract FAIL |
| Allowed field name yet value holds raw token | DLP/content validation |
| Rejected API request yet proxy logged body | Proxy copy remains tracked |
| SDK tracking frequency spikes | Frequency drift investigation |
| Location precision shifts zone → GPS | Precision drift review |
| Export has 3 columns only yet covers all tenants | Row minimization FAIL |
| CSV hidden sheet/raw value remains | File content validation FAIL |
| Correct schema verified in sandbox | Production runtime coverage still needed |
| Missing source inventory for new integration | UNKNOWN/REVIEW rather than approved |
| Data owner grant expired | Collection stop/review |
| Vendor deletion API returns ACK | Per-copy disposition remains pending |
| Copy target outside inventory | Finding/coverage UNKNOWN |

### 37.1. Given–When–Then: Excess Field from SDK

~~~text
Given:
  - Analytics contract permits only eventType, screenRef, latencyBand
  - Synthetic status screen has a form field holding SYN-NO-CAPTURE-MARKER
When:
  - SDK emits a navigation event and flushes offline buffer
Then:
  - no marker appears in network payloads, headers, or query strings
  - server/vendor test sink receives no extra fields
  - monitoring records event type/policy and outcome only
~~~

### 37.2. Given–When–Then: Valid API Schema, Wrong Tenant

~~~text
Given:
  - Actor in tenant SYN-A is authorized only for order SYN-A/041
  - Tenant SYN-B also has local orderRef 041
When:
  - Caller SYN-A sends request with tenantRef=SYN-B
Then:
  - server verifies trusted ownership and DENYs
  - does not fetch/cache/serialize row SYN-B under caller A's context
  - audit logs decision metadata only, no raw rows
~~~

### 37.3. Given–When–Then: Data Collected Prior to Remediation

~~~text
Given:
  - SDK V1 previously recorded recipientPhone
  - SDK V2 blocks phone capture
  - V1 APM logs and vendor archives still exist
When:
  - remediation verification runs
Then:
  - V2 prevention holds PASS evidence
  - old APM/vendor copies carry separate disposition statuses
  - overall does not report VERIFIED while PARTIAL/UNKNOWN remains
~~~

### 37.4. Given–When–Then: Missing Scanner Coverage

~~~text
Given:
  - DLP rule scans JSON bodies only
  - An OCR file arrives inside a PDF attachment
When:
  - dashboard shows zero alerts
Then:
  - coverage report flags attachments as uninspected
  - finding remains UNKNOWN/REVIEW per policy
  - zero alerts is not used to claim safety
~~~

### 37.5. Recommended Test Fixture Set

Use **two synthetic tenants SYN-A/SYN-B**, an order with colliding local `orderRef`, a status-only event, an event carrying extra contact data, an invalid synthetic signed URL, a payload with unexpected nested metadata, a synthetic PDF with hidden text markers, a legacy offline SDK event, and a synthetic deletion decision. This suffices to exercise multiple paths **without production data or live external contacts**.

### 37.6. End-to-End Stage Verification, Not Just Unit Tests

Run in a sandbox across: **form/SDK → HTTP network → gateway → Spring Boot/controller → DB/cache → event broker/DLQ → APM/log collector → vendor test sink**. Verify actual bodies/headers/URLs, policy outcomes, downstream writes, and cleanup; then roll out **privacy-safe production coverage** with clear bounds.

## 38. Common Pitfalls

**Pitfall 1 — "No data breach means no excess collection."** Excess collection can exist even before any unauthorized access occurs.

**Pitfall 2 — "More logs always improve security."** Raw logs duplicate phone numbers, tokens, and documents, creating fresh privacy risk.

**Pitfall 3 — "The API returns few fields, so the app doesn't over-collect."** ORMs/SDKs/APMs may read or log full entities before returning the DTO.

**Pitfall 4 — "Small payloads are safe."** A key, token, or identifier can be sensitive in just a few bytes.

**Pitfall 5 — "No field named phone means it's clean."** Free text, document bytes, hashes, and hidden metadata can still hold sensitive data.

**Pitfall 6 — "Counting alerts is enough."** You also need detector coverage, sampling rates, false negatives, and observation windows.

**Pitfall 7 — "Zero DLP alerts proves no PII exists."** Scanners may be offline, unsupported on a format, or undersampling.

**Pitfall 8 — "Checking current SDK settings substitutes for runtime monitoring."** Versions, defaults, and remote configs can drift.

**Pitfall 9 — "Baseline equals whatever the system historically collected."** History may already include collection beyond purpose.

**Pitfall 10 — "Auto-learning the baseline is enough."** It risks normalizing excess fields.

**Pitfall 11 — "High-clearance users can collect every field."** Access still requires task-specific permission and purpose.

**Pitfall 12 — "A valid schema guarantees the right tenant."** Row-level authorization must be enforced separately.

**Pitfall 13 — "UI masking prevents APM from seeing raw values."** Backend logging and telemetry require independent controls.

**Pitfall 14 — "API rejection means raw data never touched the system."** Proxies, SDKs, and request logs may have already captured it.

**Pitfall 15 — "A DLP alert should include the full raw match."** That alert itself creates a new sensitive copy.

**Pitfall 16 — "Raw CDC topics can be freely shared internally."** Different consumers have different purposes, and before/after rows may contain PII.

**Pitfall 17 — "Only monitor JSON bodies."** Headers, URLs, queries, keys, attachments, OCR, and logs can carry sensitive values.

**Pitfall 18 — "Tombstones or TTLs prove complete erasure."** Backups, replicas, archives, and vendor copies have independent lifecycles.

**Pitfall 19 — "If a model/tool didn't output PII, the input wasn't sensitive."** Data already entered the prompt and context.

**Pitfall 20 — "OS location permission grants purpose approval."** OS permissions do not authorize arbitrary precision, frequency, or use.

**Pitfall 21 — "Tokenization automatically makes data anonymous."** Token mappings and cross-dataset linkage carry their own risks.

**Pitfall 22 — "Synthetic data needs no monitoring."** Tests can accidentally use real secrets or let SDKs send to live vendors.

**Pitfall 23 — "A dashboard with per-user labels speeds up triage."** Monitoring itself can become a new store of identifiers.

**Pitfall 24 — "Auto-updating the allowlist reduces alert noise."** New fields demand owner/purpose review.

**Pitfall 25 — "Rolling back to older code is always safe."** Older SDKs/schemas may re-enable full capture.

**Pitfall 26 — "A vendor HTTP 200 proves compliance obligations are met."** It does not prove retention, subprocessors, or deletion.

**Pitfall 27 — "Higher payload bytes automatically equal a High-severity incident."** Severity depends on content, purpose, classification, and recipients.

**Pitfall 28 — "Only current production data needs checking."** Replays, restores, and offline queues can resurrect old raw values.

**Pitfall 29 — "Using a DB admin account gives monitoring better visibility."** The scanner becomes an unnecessary superuser data collector.

**Pitfall 30 — "Once the source stops collecting, every copy is clean."** Per-target lifecycle evidence is still required.

## 39. Implementation and Operations Checklist

- **Owner:** Every collection point has a data owner, operations team, and reviewer.
- **Purpose:** Tied to a concrete business task—never collected "just in case for later research."
- **Inventory:** Forms, SDKs, APIs, DBs, brokers, logs, OCR, AI, SaaS, nonprod, and backups.
- **Classification:** Field categories have owners/versions, with unknown defaulting to restrict.
- **Field contract:** Explicit allowlists with controlled nested properties.
- **Row scope:** Tenant/case/assignment derived from trusted identity/resource mappings.
- **Precision:** Location/time/values scoped to the minimum needed for purpose.
- **Frequency:** The same metric is not polled hundreds of times without justification.
- **History:** Only the approved time range is fetched or imported.
- **Destinations:** Vendors, accounts, projects, regions, and onward transfers are reviewed.
- **SDK:** Autocapture, session replay, remote configs, and offline queues inspected.
- **API:** Typed DTOs, schema validators, body limits, and safe error handling.
- **Backend:** Avoid overfetching `CustomerEntity`; constrain ORM joins.
- **Database:** Roles/grants, RLS, views, and `SELECT *` reviewed.
- **Messaging:** Event schemas, keys/headers, CDC before/after images, and retries/DLQ.
- **Logging:** No raw bodies, SQL binds, tokens, cookies, or PII in metric labels.
- **AI:** Authorized tool/context retrieval; no raw prompt logging.
- **Files:** PDF/OCR/EXIF/text layers/attachments and object versions reviewed.
- **Monitoring telemetry:** Field-presence, categories, counts, and bands—no raw values.
- **Coverage:** Collector uptime, sampling rates, and unsupported formats explicitly surfaced.
- **Detector:** Deterministic, anomaly, and heuristic rules behave distinctly.
- **Alerts:** Risk-aligned severity, owner, evidenceRef, and runbook.
- **False positives:** Scoped, expiring suppressions—never global detection shutoffs.
- **CI:** Schema diffs, new SDKs, new vendors, and retention changes reviewed.
- **Runtime:** Verify actual emitted bytes/destinations in a sandbox.
- **Security:** Least-privilege collectors, credential hygiene, and external egress controls.
- **DLP:** Supplementary scanning only—never replaces allowlists or purpose rules.
- **Synthetic tests:** Canaries never use real tokens or contacts.
- **Tenant tests:** Colliding local IDs across A/B; deny cross-tenant access.
- **Lifecycle:** Independent retention/hold/correction/deletion across sources and copies.
- **Replay:** Never replay V1 schemas carrying newly forbidden fields.
- **Restore:** Reapply current policies before reopening traffic/serving.
- **Incident:** Triage scope/copies, contain exposure, and rotate secrets if needed.
- **Vendor:** ACK differs from verified disposition; review subprocessors and copies.
- **Metrics:** Measure enforcement, exposure, coverage, and remediation—not just bytes.
- **Evidence:** Method, version, targetRef, and outcome; keep unknowns transparent.
- **Report:** Never report VERIFIED without full path/scope confirmation.
- **Review trigger:** Changes in purpose, fields, classification, recipients, SDKs, schemas, or regions.

## 40. Summary

**Excess collection** occurs when a system **collects or duplicates more data than necessary and approved** for a purpose. It can happen across **frontend SDKs, APIs, backend overfetching, SQL, CDC, brokers, APM/logging, OCR, AI tools, SaaS, test environments, or backups**, even when the UI and final API response display minimal fields.

Effective monitoring runs from **data inventory and classification → purpose-specific field/row/precision/frequency contracts → producer/input enforcement → privacy-safe telemetry → deterministic/schema/behavioral/content signals → triage and containment → downstream copy inventory → retention, correction/deletion, and restore reconciliation → per-target evidence and baseline review**. A strong system measures **which fields are collected, why, where they go, their scope, and their age** without creating another raw PII warehouse simply to "monitor."

The desired outcome is collecting **only what is truly needed**, rapidly detecting shifts in behavior, schemas, SDKs, or vendors, and remediating data that leaked into copies prior to fixes. A passing strict schema check, zero alerts, a source hotfix, or a vendor ACK **does not automatically prove every data path is safe**; unmonitored points or unverified copies must remain **PENDING, PARTIAL, or UNKNOWN** rather than falsely claiming complete closure.
