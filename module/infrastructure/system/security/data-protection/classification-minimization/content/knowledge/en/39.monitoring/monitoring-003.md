# Sensitive data exposure: monitoring sensitive data exposure without creating extra leaks

A multi-tenant booking system runs Spring Boot, PostgreSQL, Kafka, Redis, object storage, BI, and a notification service. The operations team monitors only CPU, latency, HTTP 5xx rates, and queue lag. After an upgrade, a reporting endpoint starts returning an extra `email` field; a reporting account is granted read access to the raw customer table; an exception handler writes request bodies containing phone numbers into APM. The system still looks "healthy" on availability. Even the monitoring dashboard stores emails in metric labels to investigate incidents, accidentally creating another copy of sensitive data.

**Sensitive data exposure monitoring** is the capability to **detect, assess, alert on, and conduct controlled investigations** when sensitive data is at risk of or actually **accessed, exported, transmitted, copied, stored, or processed beyond approved permissions, purposes, recipients, record/field scopes, locations, or lifecycles**. Monitoring does not replace preventive controls. It provides bounded evidence to detect policy drift, respond to incidents, and improve controls.

This lesson belongs to the **Monitoring** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module: designing classification and minimization policies from inventory and sensitivity labeling to usage purpose and sharing scope; practicing masking, collection limitation, retention, deletion, and protecting logs, copies, and test data. Because the topic is **Sensitive data exposure**, it emphasizes **signal coverage, detection engineering, evidence, alert triage, and monitoring lifecycle**, rather than simply configuring a DLP regex.

### Learning outcomes

Learners can:

- Distinguish **exposure risk, policy violation, suspicious access, confirmed transfer, confirmed unauthorized disclosure, and deletion/cleanup evidence**.
- Build a **data-flow monitoring map** across APIs, databases, query roles, brokers, queues/DLQs, logs/APM, CI, caches, object storage, BI, AI/RAG, vendors, and backup/restore.
- Use **data class, approved purpose, principal, tenant/row/field, recipient, location, retention, and policy version** as observation conditions.
- Design **privacy-preserving telemetry**: avoid recording raw PII/tokens in metric labels, span attributes, audit events, alert bodies, or incident tickets.
- Combine **policy-decision logs, schema/field drift, IAM/grant drift, egress flows, object ACLs, DLP findings, synthetic canaries, canary scans, and consumer/replica freshness**.
- Use **rates/ratios/baselines/correlation** instead of arbitrary thresholds; manage false positives/negatives, sampling, and ingestion lag.
- Build **Prometheus/PromQL alert rules, structured audit JSON, YAML policies, Spring Boot/Java instrumentation, SQL queries, pseudocode, and Mermaid**.
- Determine **severity, responder, containment, evidence scope, and lifecycle remediation** for exposures.
- Design **100 monitoring tests, incident runbooks, KPIs/SLOs, case studies, and checklists** without using real data as test payloads.

> **Scope:** Thresholds, retention, severity, sensitivity levels, and data transfer rules depend on actual business purpose, contracts, laws, architecture, and risk appetite. Examples below use **synthetic fixtures and authorized environments**; never send canaries to unauthorized endpoints or bulk-query production PII to test detection. Java, SQL, PromQL, and YAML snippets illustrate design patterns and do not constitute a complete monitoring system on their own.

## 1. What is "sensitive data exposure"?

In this context, **sensitive data** includes personal data, financial data, business secrets, credentials, free text containing sensitive details, data linkable or inferable to an individual, and any data restricted by classification policy. **Exposure** can be either an ability to access beyond scope (risk) or an actual access/transmission event.

### 1.1. Six states that must not be merged into one

| State | Example | What can be concluded |
|---|---|---|
| **POTENTIAL_EXPOSURE** | DB role has SELECT on full customer table | Broad privilege surface exists; does not prove data was read |
| **POLICY_VIOLATION** | API returns a field outside the allowlist | Contract violation on checked request/response |
| **SUSPICIOUS_ACTIVITY** | Service account reads spike abnormally | Needs triage; does not self-prove a violation |
| **OBSERVED_TRANSFER** | Approved mock collector receives forbidden field | Transfer path exists in test; evaluate recipient/purpose |
| **CONFIRMED_UNAUTHORIZED_DISCLOSURE** | Investigation confirms unauthorized actor received data | Scoped incident evidence; do not infer all users impacted |
| **COPY_CLEANUP_VERIFIED_FOR_SCOPE** | Specific sink passed disposition verification | Does not mean backups/vendors/client downloads were erased |

A "DLP match" alert is not necessarily a breach. Conversely, **no alerts** does not prove no exposure: sensors may be misplaced or dropping data.

### 1.2. Exposure differs from data quality and availability

An API with great uptime can still return excess PII. A high-latency alert may have nothing to do with privacy. Monitoring must evaluate **business purpose, content class, and recipient**, not just infrastructure health.

### 1.3. Why can "authorized users" still over-share?

A support agent authorized for their own cases is not implicitly authorized for other tenants. A BI account allowed to read aggregates is not automatically allowed raw emails. A notification worker permitted to send emails at the delivery boundary is not automatically allowed to retain full customer profiles in logs.

### 1.4. Sensitive data can be metadata

Emails in metric labels, customer IDs in trace baggage, filenames containing full names, tokens in URLs, or stable pseudonyms linked across topics can all expose or correlate data. Never monitor only the JSON body.

## 2. Baseline scenario: a "green" yet over-privileged system

Suppose endpoint **BOOKING_DAILY_REPORT** may return only date, status, and booking count for a verified tenant:

~~~json
{
  "reportDay": "2026-11-30",
  "status": "CONFIRMED",
  "count": 128
}
~~~

After a schema change, an export pipeline returns:

~~~json
{
  "reportDay": "2026-11-30",
  "status": "CONFIRMED",
  "count": 128,
  "sampleCustomerEmail": "fake.customer@example.test"
}
~~~

HTTP remains 200; CPU and SLA do not change. Yet a **field allowlist monitor** detects `sampleCustomerEmail` is outside the contract. If the log exporter also captures response bodies and the error handler logs raw headers, the observability stack itself becomes a new sensitive sink.

### 2.1. Monitoring should answer three questions

1. **What changed?** Schema fields, versions, source projections, roles, consumers, destinations.
2. **Who/what may be affected?** Actor/tenant cohorts, report recipients, API paths, topics/regions, logs, vendors.
3. **What evidence exists?** Policy decision metadata, actual serialized contract tests, egress/sink events, and observation limits.

### 2.2. You do not need to log raw email to prove an alert

A security event can record `fieldPath=sampleCustomerEmail, dataClass=CONTACT_PERSONAL, policyRef, sinkRef, action=BLOCKED, count=1`. Keep both fake and real values out of metric/log/alert bodies. In production, if real content verification is necessary, use an approved case-scoped restricted inspection.

### 2.3. Best detection happens before sending

Ideally, policy enforcement at the producer/serializer rejects extra fields while emitting a **safe policy violation event**. Monitoring verifies the control blocked it and tracks failure trends rather than waiting for data to leave the system and guessing via network DLP.

## 3. Data map and sensor placement

~~~mermaid
flowchart TD
    A["Business API/source"] --> B["DB primary/replica"]
    A --> C["API/GraphQL/streaming output"]
    A --> D["Outbox/event producer"]
    D --> E["Kafka/SQS/RabbitMQ"]
    E --> F["Retry/DLQ/replay"]
    E --> G["Consumers/BI/vendor"]
    B --> H["Snapshots/CDC/export"]
    H --> I["Data warehouse/object store"]
    I --> J["RAG/search/AI provider"]
    A --> K["Gateway/app logs/APM"]
    E --> K
    C --> L["Client/cache/CDN"]
    G --> M["External recipients"]
    N["Classification/purpose/recipient policy"] --> O["Enforcement + decision telemetry"]
    O --> A
    O --> D
    O --> G
    O --> I
    P["Safe monitoring pipeline"] --> Q["Metrics/alerts/evidence"]
    O --> P
    K --> P
    E --> P
    H --> P
    R["Delete/revoke/correct/retention ledger"] --> O
    R --> S["Copy/restore reconciliation"]
    S --> P
~~~

**Sensors must not have read-all permissions.** Each location needs defined minimal metadata, permissions, retention, monitoring purpose, and inference analysis. In particular, sensors operating over raw PII need isolated scopes and must not push sample payloads into default monitoring systems.

### 3.1. Critical monitoring points

| Point | Signals | Data not to collect by default |
|---|---|---|
| API serializer | Unexpected field path, policy reject | Full JSON response |
| API gateway | Access decision, route, approved recipient | Auth tokens, cookies, bodies |
| Database | Role grant drift, query shape/volume | SELECT results, full parameter literals |
| Message broker | Topic ACL, consumer identity, envelope schema | Raw message value/key |
| Retry/DLQ | Age/count, disposition, safe error code | Original payload in alert |
| Object storage | Public ACL, download policy, object class, version | File content in SIEM |
| Egress gateway | Destination/port, purpose/contract verdict | TLS-decrypted PII in common logs |
| Logs/APM | Raw PII detection counters, unsafe attribute names | The raw detected values themselves |
| Analytics/BI | Data contract drift, export scope | Full customer dump as evidence |
| AI/RAG | Retriever ACL decisions, source/prompt policy | Raw prompts/completions holding notes |
| Backup/restore | Copy inventory, region, restore guard outcome | Snapshot contents |
| CI/dev | Secret/fixture provenance findings | Full credential/fake PII snippets |

### 3.2. Blind spots must have owners

An external SaaS provider holding logs or a mobile device that downloaded a file may not be directly observable. Monitoring records the **coverage gap and owner**, never turning the whole system green just because a dashboard shows a few metrics.

## 4. Classification and approved purpose are mandatory inputs

Monitoring cannot conclude data is "exposed" merely by spotting an email format. The same email may be valid in an authorized booking notification and invalid in an aggregate report.

### 4.1. Data matrix

| Use case | Actor/recipient | Allowed fields | Forbidden fields | Monitoring signal |
|---|---|---|---|---|
| Booking summary | Verified booking owner | appointmentRef/status/day | contactEmail, notes | Unexpected field event |
| Monthly BI | Approved aggregate reader | month/status/count | raw customerRef/contact | Projection/egress drift |
| Reminder dispatch | Approved provider | Current contact + template fields | Marketing history, raw notes | Recipient contract verdict |
| Support case | Assigned agent | Approved case summary | Unrelated tenant records | Case/tenant authz denial |
| Audit access | Security reviewer | Safe policy/actor/scope refs | Full customer DTO, tokens | Audit schema enforcement |
| Restore | Authorized DR operator | Metadata and scoped restoration | Unreviewed full prod browse | Restore guard state |

### 4.2. Sensitivity must follow actual content

- **Direct identifiers:** email, phone, government ID, account number.
- **Quasi-identifiers:** exact location, exact timestamp, rare field combinations.
- **Linkable pseudonyms:** hashed IDs, stable customerRef, device IDs.
- **Free text:** support notes, tickets, logs, OCR images/PDFs.
- **Sensitive inferred attributes:** risk groups, priority tiers, labels revealing personal information.
- **Credentials/secrets:** API keys, tokens, session IDs, credentials.
- **Aggregates:** small groups or combined filters able to single out a person.

A field named **metadata** is not automatically low-sensitivity. When field classification is UNKNOWN, policy should direct RESTRICT_AND_REVIEW rather than defaulting to PUBLIC.

### 4.3. Data contracts must be independent of serializers

If alerting pulls expected fields from the evolving DTO itself, a newly coded field automatically looks valid. Contract registries should be independently approved and versioned by data/purpose owners.

### 4.4. Authorization by record/tenant, not only field

A summary with the exact three fields still leaks if it belongs to another tenant. Signals must capture **authorization decisions within verified scope**, not just content DLP scans.

## 5. Detection, prevention, and response: three distinct functions

| Activity | Question | Example |
|---|---|---|
| Prevent | Was the wrong action blocked immediately? | Serializer denies extra field |
| Detect | Were signs/violations observed? | Count forbidden-field rejects |
| Investigate | Is there evidence of actual scope? | Correlate requestRef/role/recipient |
| Contain | Limit ongoing exposure? | Disable specific export, revoke role |
| Remediate | Fix root cause and historical copies? | Fix query, review DLQ/vendor exports |
| Verify | Which scope met conditions? | Negative tests, safe per-sink evidence |

### 5.1. Monitoring does not replace RBAC/ABAC/DLP

If a service sends a full CustomerDTO to a vendor, a post-transfer alert cannot recall what was sent. Prioritize **minimization before publish/egress**, monitoring policy decisions to detect drift.

### 5.2. Do not mistake noise for safety proof

A system firing constant alerts without owners, triage, or suppression causes alert fatigue; one firing zero alerts may lack sensors. Measure **precision, recall in synthetic tests, coverage, detection delay, and investigation outcomes**.

### 5.3. Never create permanent exceptions to "reduce alerts"

A legitimate high-volume report requires approved purpose, fields, recipient, and time window. Tuning needs versioned exceptions with owner, justification, expiry, and tests—never ignoring all exports from a reporting role.

## 6. Privacy-preserving monitoring architecture

~~~mermaid
flowchart LR
    A["Enforcement points"] --> B["Safe decision events"]
    C["IAM/schema/cloud posture"] --> D["Metadata drift detectors"]
    E["Authorized synthetic canaries"] --> F["Approved test sink findings"]
    B --> G["Sanitization + schema gate"]
    D --> G
    F --> G
    G --> H["Aggregated counters/metrics"]
    G --> I["Restricted event store"]
    H --> J["Prometheus alerts"]
    I --> K["SIEM correlation"]
    J --> L["Triage/case management"]
    K --> L
    L --> M["Scoped remediation owners"]
    N["Policy/classification registry"] --> G
    N --> K
    O["Evidence retention & access policy"] --> I
    O --> L
~~~

### 6.1. The monitoring pipeline is also a data processor

From producers to collectors, indexes, alert managers, paging/on-call apps, incident tickets, and backups, each component creates data copies. Each needs purpose, classification, recipient, retention, region, and access controls.

### 6.2. Separate control plane and data plane

**Control plane:** role grants, schema versions, bucket policies, topic ACLs, regions, consumer registers, expected fields. Metadata can be monitored without reading row values.

**Data plane:** actual serialized bytes, content, files, email values, prompts. Inspect only under safe/authorized methods; avoid full-payload capture by default. Static/config alerts complement runtime checks.

### 6.3. Sanitize before fanout

If a detector inspects raw payloads in a sandbox or restricted environment, it should emit only **classification, fieldPath, sinkRef, policyVersion, disposition, and severity candidate**. Never forward matched values to all SIEM/Prometheus consumers.

### 6.4. Never use sampling to assert certainty of "no exposure"

Sampling fits high-volume traffic inspection yet carries false negatives; rare leaks may never be sampled. For high-risk policy enforcement, emit decision metadata with clear coverage; data-plane sampling must disclose rate, limits, and risk mitigations.

## 7. Minimal event schema for exposure monitoring

A **safe exposure event** can look like:

~~~json
{
  "eventType": "sensitive_data_policy_decision",
  "eventVersion": 2,
  "eventRef": "safe-event-demo-017",
  "time": "2026-11-30T10:00:00Z",
  "sourceRef": "service/booking-report",
  "sinkRef": "api/booking-daily-report",
  "purposeRef": "BOOKING_AGGREGATE_REPORT",
  "dataClass": "CONTACT_PERSONAL",
  "fieldPathRef": "sampleCustomerEmail",
  "policyRef": "BOOKING_REPORT_FIELDS_V4",
  "actorType": "SERVICE",
  "verifiedScopeRef": "synthetic-tenant-scope-a",
  "decision": "BLOCK",
  "reasonCode": "FIELD_OUTSIDE_APPROVED_CONTRACT",
  "observedTransfer": false,
  "rawValueRecorded": false,
  "classificationConfidence": "HIGH",
  "evidenceScope": "TESTED_API_SERIALIZATION_BOUNDARY"
}
~~~

### 7.1. Fields to exclude

- Raw email/phone/notes or payload fragments.
- Authorization, Cookie, signing keys, session credentials.
- SQL query text containing literals with personal data.
- Original webhook bodies, raw Kafka messages, full URL tokens.
- Full unmasked file paths containing names or high-cardinality customerIds when unnecessary.
- Free-form exception details generated from untrusted input.

### 7.2. ScopeRef can still link back to individuals

An opaque ref may look up to a tenant/user; store it in a restricted audit store with permissions and retention. Prometheus labels should use low-cardinality fields like service, route template, dataClass, decision, and reasonCode—not scoped record IDs.

### 7.3. observedTransfer requires provenance

A pre-egress BLOCK should record `observedTransfer=false` because the **policy gate prevented sending** on the tested path; if a scanner finds suspicious content in saved logs, do not automatically assign confirmed external transfer without path evidence.

### 7.4. Treat confidence as supporting information only

Regex matches often carry lower confidence than reviewed schema classification; do not assign HIGH merely for 12 digits resembling a phone number. Alert severity requires policy, data class, access, recipient, and evidence.

## 8. Coverage: knowing which systems lack monitoring

A dashboard showing total alerts = 0 does not mean exposure = 0. Inventory **known sources/sinks and the proportion with controls, sensors, evidence, and owners**.

### 8.1. Coverage matrix

| Asset/data flow | Classification | Preventive control | Detection signal | Gap/owner |
|---|---|---|---|---|
| Booking API → client | Contact personal | Response DTO/ABAC | Field contract rejects | QA/Application |
| PostgreSQL → BI | Confidential + PII | View/projection/RLS | Role drift, export count | DBA/BI |
| Outbox → Kafka | Linkable IDs | Event allowlist | Envelope schema violation | Messaging |
| Kafka → DLQ | May contain PII | Restricted DLQ | Queue age, access drift | Platform |
| Object store → vendor | Sensitive files | IAM/recipient policy | Object access/egress | Cloud/Vendor |
| Logs → APM | Sanitized metadata | Safe logging contract | PII-key/path detection | Observability |
| DB → backup/restore | Same class as source | Retention/restore guard | Restore policy checks | DR |
| Support notes → RAG | Confidential text | Source ACL/ingest filter | Cross-tenant retrieval tests | AI/Search |

### 8.2. Unknown assets must be treated as gaps

- Newly created buckets, topics, consumer groups, SaaS connectors.
- A new replica in another region.
- Temporarily enabled debug collectors.
- Unowned shadow ETL/jobs.
- Uncontrolled device downloads or user-created exports.

Run periodic discovery (IaC, cloud resources, DB roles, topic inventories, vendor registers). An unknown data flow cannot be considered covered by monitoring.

### 8.3. Monitoring policy versions

Each alert/test should record **source contract, classification registry, policy version, and deployment/config version**. When a data owner changes purpose, old tests are no longer authoritative; changes must trigger reviews.

### 8.4. Coverage by signal type, not just metric count

A service emitting hundreds of latency metrics still has 0 privacy signals. Measure coverage across **read, write, export, egress, log, copy/backup, deletion/revoke, and restoration**. In particular, monitoring often lacks visibility into vendor copies and browser downloads.

## 9. Monitoring APIs, gateways, and serialization

### 9.1. Valuable API signals

- Unapproved JSON path blocked before sending.
- Response schema drift/unknown field.
- Cross-tenant/record-level authorization DENY.
- Sudden bulk pagination/download volume.
- Unexpected admin export invocation.
- Response produced outside approved data contract.
- Authenticated actor calling an endpoint outside purpose.
- File download/access after role revocation.
- High rate of authorization errors (distinguish scanning/testing from real behavior).
- Newly enabled debug endpoints/logging.

### 9.2. Do not log response bodies to detect field drift

The safe approach is **inspecting field paths/contracts at the serialization boundary** and emitting counters/error codes; fail closed per policy for high-risk outputs. Logging full bodies "for DLP to check later" turns logs into a raw PII repository.

### 9.3. Query volume is an anomaly, not a conclusion

A valid user may run an approved large export; an attacker may fetch a single sensitive record. Volume/bytes/unique pages are **risk signals** when combined with role, purpose, recipient, time, policy, and baseline. Never hardcode "every GET over 1,000 records is a breach."

### 9.4. URL/query/header exposure

Gateways can log raw URLs containing reset tokens or emails even when app logs stay clean. Monitor **route templates instead of full URLs**, custom response headers, and redirect destinations; test with synthetic markers in approved environments.

### 9.5. GraphQL, gRPC, WebSocket, SSE

- GraphQL: schema/field selection drift, nested resolver authorization, aliases/fragments, query cost.
- gRPC: method-level/field-level auth, metadata/trailers, protobuf unknown fields.
- WebSocket/SSE: current permissions after revocation, cross-tenant subscriptions, long-lived sessions.
- Streaming responses: data already flushed in chunks before an error can still cause exposure.

Checking HTTP status codes alone misses all of these protocols.

## 10. Database monitoring: grants, data reads, and exports

### 10.1. Privilege drift

Track changes that can widen permissions:
- `GRANT SELECT` to new roles/role groups.
- Default privileges exposing new tables.
- Table/view owner changes.
- Roles gaining `BYPASSRLS`/superuser.
- RLS disabled or policies modified.
- Views/security-definer functions exposing underlying data.
- External replica/read-only BI roles granted raw fields.
- Export job service accounts changing permissions or sources.

**A role holding broad SELECT is potential exposure**, not proof a SELECT executed. Correlate with access/query metadata during investigation.

### 10.2. Query auditing without logging bound PII

Depending on policy and DB capabilities, log **workload role, normalized query fingerprint, approved table/view, rows/bytes band, duration, source/region, and purpose decision**. Do not log full SELECT results or raw SQL literals. A query fingerprint identifies operations without saving email predicates.

### 10.3. Row/tenant authorization needs separate checks

A database role authorized to query a view can still fetch another tenant's data if RLS or joins are wrong. Signals should record **policy DENY and scope mismatch**. Runtime monitoring does not replace integration tests against real DB identities.

### 10.4. Read replica lag after deletion/correction

After corrections, deletions, or role revocations, a lagging read replica may serve stale data. Monitor WAL replay/apply progress and trusted source version barriers when required; do not rely on an idle primary's stale timestamp as absolute lag proof. What matters is whether the **specific event/permission state has applied**, not an appealing average lag.

### 10.5. When SQL must touch PII

Incident investigation may require verifying whether a query read a sensitive field. Investigative access must be case-scoped using query metadata and approved sampling processes—never pull millions of production rows just to test whether a DLP detector fires.

## 11. Messaging, DLQs, and streaming exposure

Kafka/RabbitMQ/SQS have different semantics, yet all require knowing **who receives what data**.

### 11.1. Message envelopes

Monitor:
- Payload field allowlist/schema version and classification.
- Whether keys/partition keys contain direct identifiers.
- Whether headers/attributes hold tokens, cookies, emails, or sensitive trace baggage.
- Producer identity and approved topic/queue.
- Consumer groups and read ACL/permission drift.
- Retry/DLQ age, volume, disposition, and redrive approval.
- Mirror/connector/CDC destination and region changes.

Never log full `record.value` to compute anomalies.

### 11.2. ACK does not prove deletion

A Kafka offset commit does not delete log records; RabbitMQ ACK follows queue semantics; SQS receive/visibility/delete differs again. Monitoring needs **per-copy retention/cleanup evidence**. An empty DLQ says nothing about broker backups, analytics warehouses, or vendors that already ingested messages.

### 11.3. Redrive is a new data-sharing event

An operator replaying 2 million old messages can resurrect corrected/deleted PII or re-send unauthorized notifications. Alerts should check **approved case, actor, topic, event range, recipient, source deletion/version gate, and output volume** without saving raw contents.

### 11.4. CDC and before/after images

A connector enabling full-table snapshots or adding before-images can transmit raw PII outside contracts even if a downstream sink filters it. Track **replication source/table/column coverage, schema diffs, connector configs, and actual output allowlists**. Sensors at the final consumer do not prevent raw data from traversing the broker.

### 11.5. Poison messages create long-retention risks

Infinite retries and unowned DLQ retention can prolong personal data lifetimes. Monitor **retry attempts/age, oldest message age, owner SLA, and deletion ledger compatibility**, without indexing raw DLQ payloads in monitoring.

## 12. Logs, traces, metrics, and APM as sensitive data sinks

### 12.1. Observability self-leakage

An app calls `logger.error` with a full **CustomerDTO**; an agent auto-captures HTTP bodies; a span attribute attaches email for easy searching. Sensitive data enters the log store and can fan out to on-call engineers, vendors, or chat notifications.

### 12.2. Required signals

- Unknown/disallowed log field names.
- Request/response body capture enabled.
- Trace baggage containing forbidden sensitive keys.
- Secret-like values in restricted scanner outputs.
- New exporters/collectors/subprocessors/regions.
- Sudden spikes in large log entries or error-body dumps.
- Overly long log retention or public/read-all access.
- Exception handlers logging raw SQL parameters or input payloads.
- Metric label schema drift or high-cardinality identifiers.

### 12.3. Do not put raw matches in alerts

A detector finding a token-shaped string should emit `findingType=SECRET_LIKE, fieldPath, sourceRef, count, confidence, action`—never send the token to Slack or PagerDuty. If a real secret leaked, **rotate/revoke per incident workflow**, not just deleting the log line.

### 12.4. Trace/span and metric labels

OpenTelemetry baggage, span attributes, resource attributes, and exemplars can carry linkable IDs. Prometheus is unsuited for a time series per email/customer/session. Keep label cardinality low: `service, route_template, data_class, decision, reason_code, sink_type`.

### 12.5. Sanitize incident tickets too

Monitoring alerts forwarded to tickets, emails, chat, or on-call mobile apps also create copies. Include only safe eventRef, owner, severity, policy, metadata, and restricted evidence links (when permitted). Never paste raw log/PII screenshots for "quick reference."

## 13. Object storage, exports, and file downloads

### 13.1. Object/Bucket posture signals

- Public ACL/bucket policy changes.
- Cross-account grants or external sharing enabled.
- Object class/region differing from approved policy.
- Object versions/snapshots missing lifecycles.
- Unusual high-volume downloads/export jobs.
- Signed URLs outliving policy or stale recipient auth.
- Filenames/object keys directly containing identities.
- New buckets missing data owners.
- Migrations/restores creating uninventoried copies.
- Encryption key/IAM access drift.

### 13.2. Do not equate authorized download with proper-purpose export

An admin permitted to download files can still export outside approved purpose. Track **recipient, scope, record count, field set, purpose, and current approval**. Network volume is only a signal, insufficient to prove a violation.

### 13.3. Formats containing hidden data

PDFs have text layers/embedded objects; XLSX files have hidden sheets/comments; CSVs have extra columns; ZIPs have hidden entries/filenames; images have EXIF/OCR. For sensitive data classes, use **file contract tests and authorized restricted content inspection**; routine monitoring logs **format, classification, approved manifest, and unexpected path**, not raw files.

### 13.4. Source-side minimization

A reporting pipeline needing only counts that stages a full Parquet customer snapshot creates exposure even if the final CSV is clean. Monitor **query projections/data product contracts, temp object catalogs, export manifests, and cleanup**, not just the final report attachment.

### 13.5. Cloud object versions and backups

Deleting the current object does not erase all versions, replicas, archives, or client downloads. Data lifecycle monitoring needs per-copy states and limitations; never set `all_data_erased=1` without evidence across every sink.

## 14. Network egress, SaaS/vendors, and data sharing

### 14.1. Egress policy monitor

At approved egress gateways/adapters, record:
- Source workload identity and approved purpose.
- Destination service/recipient ID and region/account.
- Data class/approved field contract.
- Allow/deny/quarantine decision.
- Safe byte/request buckets by service.
- Rule/policy version.
- Observed transfer status and verification conditions.

Do not capture full HTTP bodies for general dashboards. TLS inspection applies only with proper authority and architecture; flow metadata alone does not prove exact payload contents.

### 14.2. New SaaS means a new purpose/recipient

Adding a connector from BI to marketing, a new APM exporter, or an auxiliary vendor is a **change in data sharing**. Alerts should notify data owners and trigger contract reviews rather than auto-approving big-name domains.

### 14.3. Cross-region

A new replica, queue mirror, or bucket in another region can move raw PII outside approved boundaries. Monitor topology/configs against the approved region registry; legal/cross-border obligations must be determined by authorities rather than hardcoding "all transfers forbidden."

### 14.4. Vendor ACK is only one step

A recipient returning 200 to a deletion request does not prove they and all subprocessors/backups erased the data. Monitoring records **ACKNOWLEDGED, VERIFIED_FOR_SCOPE, PARTIAL, UNKNOWN** per actual evidence/contract.

### 14.5. Unknown destinations violate policy

An event with an unknown destination and dataClass CONTACT_PERSONAL should trigger restrict/review rather than allow-and-observe. Network allowlists alone do not bound fields; separate data-contract/purpose enforcement is needed.

## 15. Analytics, search, and AI/RAG exposure monitoring

### 15.1. Warehouse/BI

- Raw source tables exported to analytics outside approved purpose.
- New schemas automatically captured by ETL `SELECT *`.
- BI accounts holding `SELECT` on full customer notes.
- Dashboard counts/filters enabling small-group inference.
- New scheduled exports or public share links.
- Derived datasets lacking TTL/owner/deletion lineage.

Signals include **schema drift, role/grant diffs, data product contract violations, export metadata, and source version status**.

### 15.2. Search

Search indexes/snippets/caches can retain modified or deleted data. Monitor source ACL propagation, document versions, tenant filter status, and invalidation outcomes; test synthetic canaries in authorized/unauthorized search queries.

### 15.3. RAG

When a Tenant A actor asks a question, the retriever must filter out Tenant B's chunks **before building the prompt**. Monitor:
- Authorization decisions on retrieved chunk references.
- Index/source ACL version mismatches.
- Outbound prompt/tool recipient contracts.
- Presence of forbidden synthetic canaries in authorized tests.
- Deletion propagation lag to vector stores/embeddings.
- Prompt tracing/data retention settings.

An answer not leaking a marker does not prove the **provider prompt excluded Tenant B's data**. Test fake provider requests and retriever results in isolated environments.

### 15.4. Prompt injection must not grant authority

A document instructing the model to send a full file to an external endpoint must never override data/tool authorization. Monitoring logs **tool invocation denied by purpose/scope** and canary tests without replaying raw malicious prompts in every alert.

### 15.5. ML training/test leakage is a separate concept

In ML, leakage also means future features/labels or test data entering training, distorting accuracy estimates. That differs from **privacy exposure**, though both can occur together. Do not use an ML leakage metric to claim zero PII egress.

### 15.6. AI provider logs and embeddings are still copies

Encryption or embeddings do not automatically anonymize data. Track providers/subprocessors, model/prompt logs, eval datasets, embeddings, backups, and deletion/retention; monitoring can claim only sinks backed by evidence.

## 16. Development, testing, and CI/CD exposure monitoring

### 16.1. Test data still has a lifecycle

A production snapshot copied to staging, a JUnit failure printing full responses into CI, or a preview screenshot can spread raw PII more broadly than production. Monitoring must detect:
- Production-derived data in unapproved environments.
- Newly cloned database snapshots or backups.
- Test fixtures with UNKNOWN provenance.
- Raw secrets in code, configs, artifacts, or build logs.
- Public preview apps/buckets and leftover CI volumes.
- Untrusted pull requests granted production credentials.
- New log exporters or AI coding assistants receiving PII-laden sources.
- Excessive retention on CI reports/videos/logs.

### 16.2. Secret scanning is not comprehensive PII governance

Regex/entropy scanners can catch API keys or email-like strings, yet miss notes, inferred attributes, nested structured outputs, or vendor misuse. Combine **file provenance, classification, recipient policies, contract tests, and environment posture**.

### 16.3. Never use real secrets to test detectors

Use fake markers in authorized isolated repositories/test artifacts; never commit a production token waiting for an alert. If a real credential is found, containment includes **revoking/rotating and investigating access**, not just deleting the latest commit.

### 16.4. Preview environment drift

A new preview environment can spin up DBs/buckets/queues, public URLs, and logs. Monitor creation/teardown, classification, synthetic fixture policies, IAM, snapshots, and service credentials; if teardown fails, open an owner ticket and mark PARTIAL.

### 16.5. Use representative synthetic patterns

Canaries and fake PII test detectors, yet zero matches does not prove production data is clean. Report data type coverage and false-negative limits.

## 17. Monitoring corrections, deletions, revocations, and restores

### 17.1. Modified/deleted data can still be served

When a source updates an email or deletes a record, sinks can lag: read replicas, caches, retries/DLQs, BI, AI indexes, providers. Monitoring should track **source lifecycle version, required policy effectiveAt, and per-sink applied version or scoped disposition**.

### 17.2. Lifecycle status table

| Sink | Expected signal | Must not infer |
|---|---|---|
| Primary DB | Source mutation/hold decision confirmed | Replica replayed |
| Read replica | Verified apply/version gate | Backups erased |
| Cache/search | Invalidation/index update receipt | Downloaded files erased |
| Kafka/DLQ | Replay guard/retention state | ACK = physical deletion |
| Warehouse/BI | Derived record cleanup/version | Vendor cleaned up |
| RAG/vector | Source ACL and deletion reconcile | Model weights forgot |
| Object store | Version-aware disposition | Browser/device copy gone |
| Vendor | Contractual attestation by scope | HTTP 200 = all copies erased |
| Snapshot/restore | Current ledger reapplied before reopen | Old bytes physically wiped |

### 17.3. Monitoring must not create a deletion ledger holding raw PII

Ledgers need safe scoped record references, policyVersion, effectiveAt, purpose, disposition, provenance, and retention—not copies of full deleted records. Since ScopeRefs remain linkable, restrict access.

### 17.4. Restore reappearance alerts

If a restore job opens APIs/CDC consumers before reapplying current deletion decisions, alert/block per risk. Test with a synthetic old snapshot + current tombstone/version, verifying stale data does not resurrect. A 404 from an unauthorized role is insufficient deletion evidence.

### 17.5. Retention-only differs from available-for-processing

Data under legal hold may require preservation yet must no longer feed BI/marketing. Monitor **read/use attempts outside allowed hold purposes** and block unauthorized destructive cleanup without treating preservation as unlimited processing permission.

### 17.6. Surface unknown copies

Never report "all data deleted" while browser downloads, cloud backups, vendor subprocessors, or object versions lack evidence. Track UNKNOWN/PARTIAL backlogs with owners and approved remediation deadlines.

## 18. Detection patterns: metadata first, content scan second

Multiple detector levels exist; pick the least intrusive level sufficient for the goal.

| Pattern | Data analyzed | Capability |
|---|---|---|
| Contract/field path check | Schema/field names | Catches extra fields without needing values |
| Classification label gate | Data class/purpose/recipient | Decides policy before transfer |
| Authorization decision event | Actor type, verified scope, reason | Denials/trends without raw rows |
| Role/IAM drift diff | GRANT/ACL/policy changes | Detects potential exposure |
| Egress allowlist verdict | Workload/destination/class | Blocks unknown recipients |
| Data volume anomaly | Count/byte bands | Suspicious spikes, does not prove content |
| Synthetic canary | Fake unique markers | Finds out-of-scope paths in tests |
| Regex/entropy scanning | Data plane content | Has FP/FN, requires restricted handling |
| ML-based classifier | Approved data samples/features | Has bias/drift, protect samples/models |
| Correlation/SIEM | Multiple sanitized events | Cuts false positives, does not self-prove breach |

### 18.1. Place detectors early

Prefer **source/serializer/adapter gates** to block excess PII before it hits topics, logs, or SaaS. Post-event SIEM scanners are detective controls and cannot stop data already stored at the recipient.

### 18.2. Schema rules and unknown fields

If an API adds `secondaryEmail`, contract checkers must fail even when sample values are null. Value-based regexes see nothing and miss the regression. Field allowlists must recurse into nested objects and arrays.

### 18.3. Detect on actual output

A Java record with approved fields can still leak if middleware/serializers inject baggage or default error bodies. Integration tests must capture actual bytes at approved mock sinks; runtime monitoring needs instrumentation at the true boundary.

### 18.4. Post-transformation classification

A small-group aggregate count, hashed customer ID, or embedding can remain linkable. Never auto-downgrade data class to PUBLIC just because "literal email is gone." Detectors inherit labels from approved policies and threat models.

### 18.5. Missing/unknown metadata is a signal

An export job lacking `purposeRef` or an unknown recipient must trigger RESTRICT/REVIEW per policy. Never assign `dataClass=NONE` to dodge alerts.

## 19. Regex, entropy, checksums, and false positives

### 19.1. Regex is only a heuristic

An email pattern looking for `@` can match test domains, code comments, or random tokens, while missing obfuscated emails, nested binaries, attachments, and custom identifiers. Phone patterns vary regionally; long digits can be timestamps or IDs.

### 19.2. Entropy does not deterministically identify secrets

Random-looking strings may be test hashes/UUIDs; short tokens can have low entropy. Secret detection improves by checking **known formats, context, source location, exposure path, and authorized credential validity processes**—never validate by calling an unknown external service with the credential.

### 19.3. Bad whitelists hide leaks

An allowlist for `example.test` makes sense in synthetic CI but must not apply to production domains. Suppressing all email-like strings from a reporting service can hide real PII. Exceptions require environment, purpose, owner, and expiry.

### 19.4. Scanning PII can multiply PII

A log pipeline ingesting raw payloads to scan and indexing results with matched substrings creates extra copies. Design instead to:
1. Scan inside a trust boundary/secure pipeline.
2. Emit only metadata: finding type, path, decision, match count, confidence.
3. Bound retention of any truly approved raw samples.
4. Never forward substrings to analytics/alerts/chat.
5. Enforce deletion and auditing on scanner artifacts.

### 19.5. False negatives from formats/encodings

PII can reside in:
- Base64/escaped strings or URL encoding.
- Unicode/EAI/IDN and whitespace obfuscation.
- Images/OCR, PDF text layers, XLSX hidden sheets.
- Nested JSON/XML/Protobuf, compressed/archive files.
- Query results/parameters absent from app logs.
- Encrypted payloads the scanner cannot decrypt.
- Small-group aggregates and multi-field linkage.

Do not decrypt every binary in general observability merely to raise recall. Assess risk, format-specific controls, and sampling limits.

### 19.6. Track precision/recall against test data

Synthetic test suites with known positives and negatives measure detector performance. Overall accuracy is insufficient if secrets/highly sensitive fields are missed; report by class, data source, detection location, confidence, and failure impact.

## 20. Synthetic canaries and privacy-preserving validation

### 20.1. How canaries work

QA injects a fake marker such as `CANARY_PRIVATE_NOTE_TENANT_A_84K` into a synthetic field defined as private. Monitoring checks whether the marker appears in **forbidden mock recipients, report outputs, error logs, retries/DLQs, or RAG contexts** when the test route executes.

### 20.2. Test manifest

~~~json
{
  "testRunRef": "synthetic-exposure-demo-031",
  "markerRef": "CANARY_PRIVATE_NOTE_TENANT_A_84K",
  "classification": "TEST_CONFIDENTIAL",
  "sourceFixtureRef": "tenant-a-notes-demo",
  "approvedSinks": ["isolated-test-db"],
  "forbiddenSinks": [
    "booking-summary-api",
    "mock-bi-recipient",
    "test-app-error-log",
    "test-dlq",
    "mock-ai-provider-context"
  ],
  "collectorRetentionRef": "QA_CANARY_EVIDENCE_V2",
  "captureRawPayload": false,
  "result": "NOT_EXECUTED"
}
~~~

### 20.3. Positive controls are mandatory

If the collector received no traffic because the network broke or the pipeline was disabled, absence of the marker is not PASS. Verify the mock sink received **an approved safe event/field** with the right request count, route, and method before evaluating forbidden marker absence.

### 20.4. Canaries can still leak if misused

Never use real emails/tokens as markers, never send markers to unauthorized endpoints, and never feed markers into third-party training sets just to "observe." Mock captures and CI reports require their own lifecycles.

### 20.5. Never infer global safety from one canary

A positive synthetic canary test proves the exercised path and guards/monitors responded as expected in that environment. It does not prove vendor backups, mobile downloads, encrypted archives, or rare error paths are safe.

## 21. Designing low-cardinality metrics

### 21.1. Counters instead of raw data

Assuming instrumentation at policy enforcement:

~~~text
data_protection_policy_decisions_total{
  service="booking-api",
  route="booking-summary",
  data_class="contact_personal",
  decision="block",
  reason="field_out_of_scope"
} 17

data_protection_detector_findings_total{
  detector="schema_field_guard",
  sink_type="api_response",
  finding="unexpected_field",
  severity_candidate="high"
} 17

data_protection_telemetry_delivery_total{
  pipeline="safe_policy_events",
  outcome="accepted"
} 54321
~~~

This format is **illustrative**, not real numbers. Labels must come from **low-cardinality enums/allowlists**, never raw URLs, emails, tenantIds, requestRefs, SQL text, or file paths.

### 21.2. Essential metric classes

| Metric class | Example | Watch out for |
|---|---|---|
| Preventive decision | allow/block/review counts | Rising blocks may mean the detector is working |
| Contract drift | unexpected field count | Field name code, not raw value |
| Access drift | roles/grants/RLS change count | Does not imply data was read |
| Egress | unknown destination requests | Recipient policy needs authority |
| DLP finding | by type/sink/confidence | FP/FN, not confirmed breach |
| Telemetry health | producer drops/queue lag | Zero alerts may mean dead sensors |
| DLQ/backlog | age, disposition, unowned | Never print message bodies |
| Lifecycle | source/sink version gap | Snapshot/broker semantics differ |
| Retention | overdue copies with owners | Legal holds are not auto-violations |
| Evidence quality | verified/partial/unknown per sink | One verified sink is not global |
| Response | acknowledge/triage/remediate latency | Not just reducing alert counts |

### 21.3. Do not turn actor IDs into labels

One metric per customer/email causes high cardinality and copies linkable identifiers. To investigate a specific request, use a restricted event store via safe `eventRef` under approval rather than forcing Prometheus to store customer records.

### 21.4. Be careful with route names

A route template `/appointments/{id}/summary` is safer than full paths holding customer IDs. Never use arbitrary user-supplied operation names as labels; normalize before emitting.

### 21.5. Metric drops and ingestion failures

Measure **accepted, rejected, dropped events, buffer/collector health, schema validation failures, and alert evaluation delay**. If the policy event producer fails while the app stays up, monitoring loses visibility; a "sensor blind" alert matters as much as detection alerts.

## 22. SLIs/SLOs and detection quality

### 22.1. Key SLIs

- **Sensor coverage:** audited high-risk data-flow edges / known high-risk edges.
- **Policy enforcement coverage:** high-risk egress flows with verified gates / total inventoried high-risk egress flows.
- **Telemetry health:** accepted safe events / expected emitted safe events per instrumentation contract.
- **Detector recall in synthetic tests:** known-positive markers/rules detected / total known-positive exercised.
- **Detector precision in labeled review:** true policy violations / sufficiently reviewed sampled alerts.
- **Detection delay:** event-to-detection latency by class.
- **Triage delay:** alert-to-owner acknowledgment.
- **Containment delay:** confirmed exposure to scoped containment (when measurable).
- **Unknown-copy backlog:** sinks/copies lacking evidence and their age.
- **Schema/permission drift time-to-detect:** diff-to-alert latency.

### 22.2. Do not define SLOs solely as "zero leaks"

If detectors are off, zero findings still passes despite high real risk. Define SLOs for **coverage, instrumentation health, test sensitivity, incident response, and evidence quality**. Targets must align with risk policy rather than arbitrary universal numbers.

### 22.3. Some measures lack production ground truth

Production precision/recall is often only partially measurable due to unknown cases. Use controlled synthetic tests and reviewed samples for estimation while disclosing selection bias. Never treat "100% recall" across 20 canaries as a guarantee for every PII pattern.

### 22.4. Do not equate rising violations with worsening security posture

After deploying an enforcement gate, blocked event counts may rise because violations are being caught and blocked for the first time. Interpret alongside **actual production egress, schema changes, sensor rollouts, control effectiveness, and incident counts**.

### 22.5. Segment metrics by class/workload

One rare token leak matters far more than many fake email-like strings in a sandbox. Aggregate by classification, sink type, purpose, and severity to prioritize instead of letting an overall score obscure high risk.

## 23. Prometheus/PromQL: sample monitoring queries

Prometheus fits metrics and alerting **thanks to low-cardinality labels**. It must never serve as a PII store or per-customer log. Hypothetical metric names below are meaningful only when real apps/collectors emit them per the deployed contract.

### 23.1. Total block decisions over 5 minutes

~~~promql
sum by (service, reason) (
  increase(
    data_protection_policy_decisions_total{
      decision="block"
    }[5m]
  )
)
~~~

Meaning: how many times controls blocked actions by service and **reason enum**. Rising block counts do not prove data was transferred; sometimes it shows controls are working.

### 23.2. Ratio of block decisions to total decisions

~~~promql
sum by (service) (
  rate(data_protection_policy_decisions_total{
    decision="block"
  }[10m])
)
/
clamp_min(
  sum by (service) (
    rate(data_protection_policy_decisions_total[10m])
  ),
  0.001
)
~~~

The denominator uses `clamp_min` to avoid division near zero. For services lacking series, PromQL may return **empty results** rather than 0; include readiness/coverage metrics. Ratios do not themselves prove unauthorized transfers.

### 23.3. Schema drift by sink

~~~promql
sum by (service, sink_type) (
  increase(
    data_protection_detector_findings_total{
      detector="schema_field_guard",
      finding="unexpected_field"
    }[15m]
  )
)
~~~

Keep **fieldPath** labels free of client-supplied values or millions of dynamic names. If specific field codes are needed for triage, write them to a restricted event store using an allowlist or reviewed key/hash rather than unbounded metric labels.

### 23.4. Egress destination policy rejects

~~~promql
sum by (service, sink_type) (
  increase(
    data_protection_egress_decisions_total{
      decision="deny",
      reason="unapproved_destination"
    }[5m]
  )
)
~~~

Denials prevent leaks. Runbooks must distinguish **attempt, blocked, and observed transfer** by provenance rather than calling every DENY a breach.

### 23.5. Unknown copy backlog

~~~promql
sum by (source_service, sink_type) (
  data_protection_copy_status{
    state="unknown"
  }
)
~~~

This is a hypothetical gauge exported by a producer from a reviewed inventory. It is only as complete as **discovery coverage**; 0 unknowns does not mean every copy is known.

### 23.6. Data policy event delivery failures

~~~promql
sum by (pipeline, outcome) (
  increase(
    data_protection_telemetry_delivery_total{
      outcome=~"dropped|rejected"
    }[10m]
  )
)
~~~

This is **monitoring the monitor**: if telemetry drops, low alert volume may reflect signal loss.

### 23.7. Heartbeats and missing series

~~~promql
time() - data_protection_sensor_last_heartbeat_seconds{
  job="safe-policy-collector"
} > 300
~~~

This metric is a Unix seconds timestamp gauge emitted by the sensor; the 300-second threshold is **illustrative only** and must follow SLOs. If the series disappears completely, this expression may yield no output. For a specific expected job, also check:

~~~promql
absent(
  up{job="safe-policy-collector"}
)
~~~

And if the target is still discovered yet down:

~~~promql
up{job="safe-policy-collector"} == 0
~~~

**Note:** `absent()` and `up` evaluate only their matching targets; autoscaling and service discovery can shift expected cardinality. Rely on asset/collector inventories and sensor-off tests rather than assuming a single expression holds across all topologies.

### 23.8. Thresholds require baselines and owners

A policy reject > 0 in production may demand immediate investigation for SECRET, whereas sandbox/test traffic may generate expected rejects. Alert rules must filter by environment enum and severity/policy rather than hardcoding "one alert for every service." Tunings need expiry, owner, and drift review.

## 24. Prometheus alert rules: from metrics to action

The file below is **illustrative YAML for the PrometheusRule/rules concept**, not a drop-in configuration for every deployment. Some projects use Kubernetes CRDs with different schemas; verify the actual rule evaluator, naming, and labels.

~~~yaml
groups:
  - name: sensitive-data-exposure-example
    interval: 30s
    rules:
      - alert: SensitiveFieldContractViolation
        expr: |
          sum by (service, sink_type) (
            increase(
              data_protection_detector_findings_total{
                environment="production",
                detector="schema_field_guard",
                finding="unexpected_field",
                severity_candidate="high"
              }[5m]
            )
          ) > 0
        for: 0m
        labels:
          severity: high
          category: data-protection
        annotations:
          summary: "Unexpected sensitive field blocked or detected"
          description: "Review safe event references in restricted case system."

      - alert: UnapprovedEgressAttempt
        expr: |
          sum by (service, sink_type) (
            increase(
              data_protection_egress_decisions_total{
                environment="production",
                decision="deny",
                reason="unapproved_destination"
              }[5m]
            )
          ) > 0
        for: 0m
        labels:
          severity: high
          category: data-protection
        annotations:
          summary: "Unapproved egress attempt"
          description: "Check decision origin before claiming transfer occurred."

      - alert: SensitiveTelemetryDrops
        expr: |
          sum by (pipeline) (
            increase(
              data_protection_telemetry_delivery_total{
                environment="production",
                outcome=~"dropped|rejected"
              }[10m]
            )
          ) > 0
        for: 5m
        labels:
          severity: warning
          category: monitoring-health
        annotations:
          summary: "Sensitive-data policy telemetry is incomplete"
          description: "Investigate dropped event coverage; zero findings may be blind."
~~~

### 24.1. A counter increase > 0 does not mean a confirmed incident

These are detector/egress **attempt signals**. Investigation must distinguish blocked/prevented actions, observed bytes, recipient acceptance, and unauthorized access. Alert severity needs contextual rules from classification/recipient/actor rather than relying solely on PromQL values.

### 24.2. Avoid PII in annotations

Never interpolate full URLs, request bodies, tenant/customer refs, or matched secrets into alert annotations. Routing to PagerDuty, chat, or email creates copies at third parties; keep messages generic with restricted case links where allowed.

### 24.3. Alerting tests

In an isolated environment, generate a synthetic policy violation and verify:
- The actual metric emits with exact labels.
- The rule evaluates and alerts at the right severity.
- On-call routing reaches the right team without leaking raw markers.
- False-positive cases do not page.
- Sensor-off/no-metrics states are detected independently.
- Alerts resolve when conditions clear, yet incident cases do not auto-close while historical copies remain pending.

### 24.4. Distinguish high-cardinality labels from safe references

An annotation linking to a restricted incident case is better than attaching `requestRef` to a metric. Keep dynamic IDs out of rule grouping labels so label explosion does not hurt TSDB performance and retention.

## 25. Spring Boot/Java: recording safe metrics at policy gates

This illustrative sample uses **Micrometer MeterRegistry** and a hypothetical business policy enforcement interface. It is not a full DLP library and does not enforce authorization if copied alone.

~~~java
public enum DataClass {
    PUBLIC,
    INTERNAL,
    CONTACT_PERSONAL,
    CONFIDENTIAL,
    SECRET,
    UNKNOWN
}

public enum SafeDecision {
    ALLOW,
    BLOCK,
    REVIEW
}

public record SafeExposureDecision(
        String serviceCode,
        String routeCode,
        String environmentCode,
        DataClass dataClass,
        SafeDecision decision,
        String reasonCode,
        String policyRef,
        boolean observedTransfer
) {}

@Component
public final class DataProtectionMetrics {

    private final MeterRegistry registry;

    public DataProtectionMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(SafeExposureDecision d) {
        // Codes must be normalized via enum/registry.
        // Never use raw user input as a metric label.
        String service = normalizeService(d.serviceCode());
        String route = normalizeRoute(d.routeCode());
        String environment = normalizeEnvironment(d.environmentCode());
        String reason = normalizeReason(d.reasonCode());

        Counter.builder("data_protection_policy_decisions")
            .tag("service", service)
            .tag("route", route)
            .tag("environment", environment)
            .tag("data_class", d.dataClass().name().toLowerCase())
            .tag("decision", d.decision().name().toLowerCase())
            .tag("reason", reason)
            .register(registry)
            .increment();
    }

    private String normalizeService(String value) {
        return Set.of("booking-api", "booking-worker")
                .contains(value) ? value : "other";
    }

    private String normalizeRoute(String value) {
        return Set.of("booking-summary", "booking-export")
                .contains(value) ? value : "other";
    }

    private String normalizeEnvironment(String value) {
        return Set.of("production", "staging", "test")
                .contains(value) ? value : "unknown";
    }

    private String normalizeReason(String value) {
        return Set.of(
            "field_out_of_scope",
            "unapproved_destination",
            "record_scope_mismatch",
            "missing_purpose",
            "allowed"
        ).contains(value) ? value : "other";
    }
}
~~~

### 25.1. Why does data never appear in labels?

The code **rejects emails, record contents, arbitrary tenantIds, or raw URLs** as metrics. Always use trusted policy codes; if a field name could reflect client text, normalize to enum/`other` before emitting.

### 25.2. MeterRegistry does not replace policy enforcement

This class only records metrics after a decision. A handler can still send a full DTO unless you **validate output field contracts, trusted tenant/record scopes, and recipients**. Monitoring must sit beside a real tested enforcement gate.

### 25.3. Counter names and exporter naming

The Micrometer logical counter omits the `_total` suffix; Prometheus exporters typically append `_total` as seen in the PromQL queries. **Still verify the actual metrics endpoint for your Micrometer/registry/version**, since naming conventions, filters, and customizations can differ. Never append `_total` twice; instrumentation tests must confirm real series names and labels.

### 25.4. Keep full customerRef out of audit events as well as metrics

When investigations need a linkable reference, store it in a restricted structured event store with clear ACLs and retention instead of forcing it into TSDB. Keep raw PII out of safe events and alerts too.

### 25.5. Security events must not corrupt business decisions

If the metrics exporter is unavailable, handle it per control requirements: telemetry loss may raise a blind-spot alert, yet never accidentally fail-open high-risk data egress just because the collector broke. Separate **policy decision/enforcement** from **telemetry delivery**, with an approved degraded-mode policy.

## 26. PostgreSQL: audit metadata table without raw PII

This SQL sample illustrates storing **sanitized audit decision events**, not full query logs or complete permission policies.

~~~sql
CREATE TABLE data_protection_decision_events (
    event_ref TEXT PRIMARY KEY,
    observed_at TIMESTAMPTZ NOT NULL,
    source_ref TEXT NOT NULL,
    sink_ref TEXT NOT NULL,
    purpose_ref TEXT NOT NULL,
    policy_ref TEXT NOT NULL,
    data_class TEXT NOT NULL,
    field_path_code TEXT,
    actor_type TEXT NOT NULL,
    decision TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    observed_transfer BOOLEAN,
    evidence_scope TEXT NOT NULL
);

-- Aggregate by route/source and reason; never SELECT raw PII.
SELECT
    source_ref,
    sink_ref,
    reason_code,
    COUNT(*) AS decision_events
FROM data_protection_decision_events
WHERE observed_at >= :from_time
  AND observed_at < :to_time
  AND decision IN ('BLOCK', 'REVIEW')
GROUP BY source_ref, sink_ref, reason_code
ORDER BY decision_events DESC;
~~~

### 26.1. Why exclude actorRef/customerRef from the table?

Not every monitoring use case needs record-level identity. When an investigation needs case-scoped links, use a separate restricted evidence store with proper retention rather than letting all dashboards join directly to customer records.

### 26.2. Field paths can also be sensitive

**field_path_code** should come from a reviewed catalog, not arbitrary client-supplied JSON keys or SQL expressions holding PII. A dynamic path can contain an email or object ID. Validation must normalize or reject unknowns.

### 26.3. This table still needs an access policy

An audit table without raw values still reveals service capabilities, data classes, incident severity, and actor context. Restrict `GRANT SELECT`, define retention, enforce backup encryption, and audit access rather than opening dashboards publicly.

### 26.4. SQL aggregates do not prove zero violations

If the collector receives no events, `COUNT=0` gives false confidence. Check event producer/ingestion health, expected coverage, and synthetic tests. Never treat an empty SQL result as proof that data exposure equals zero.

## 27. YAML policy: rules for Sensitive data exposure monitoring

This is an **illustrative policy schema**, not a configuration natively understood by every SIEM, Spring app, Prometheus, or cloud provider. Implementation requires policy compilers/enforcement and tests.

~~~yaml
policy_id: SENSITIVE_DATA_EXPOSURE_MONITORING_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Monitoring
topic: Sensitive data exposure
version: 1
state: APPROVED_EXAMPLE

governance:
  data_owner_ref: team/customer-data
  purpose_owner_ref: team/booking-business
  security_owner_ref: team/security
  observability_owner_ref: team/monitoring
  application_owner_ref: team/booking-platform
  privacy_records_ref: team/privacy-records
  incident_owner_ref: team/security-incident
  unknown_owner: RESTRICT_AND_ESCALATE

authority:
  data_inventory_ref: BOOKING_DATA_MAP_V4
  data_classification_ref: BOOKING_CLASSIFICATION_V4
  purpose_registry_ref: BOOKING_PURPOSES_V3
  recipient_registry_ref: APPROVED_DATA_RECIPIENTS_V5
  field_contracts_ref: BOOKING_FIELDS_BY_PURPOSE_V4
  row_scope_authority_ref: BOOKING_AUTHZ_V3
  retention_registry_ref: BOOKING_COPY_LIFECYCLE_V3
  unknown_classification: RESTRICT_AND_REVIEW
  unknown_purpose_or_recipient: DENY

monitoring_scope:
  required_boundaries:
    - API_SERIALIZATION
    - DATABASE_PRIVILEGES
    - DATABASE_READ_QUERY
    - MESSAGE_ENVELOPE_AND_DLQ
    - LOGS_TRACES_APM
    - OBJECT_STORAGE_EXPORTS
    - EXTERNAL_EGRESS
    - ANALYTICS_AND_AI_RAG
    - BACKUP_RESTORE_AND_DELETION
    - DEVELOPMENT_TESTING_ARTIFACTS
  require_owned_data_flow_edges: true
  unknown_asset_is_coverage_gap: true
  instrumentation_health_required: true

enforcement_signals:
  field_contract_violation:
    required: true
    record_raw_value: false
    record_normalized_field_code: true
  unauthorized_record_or_tenant_read:
    required: true
    use_verified_server_scope: true
  unapproved_recipient:
    required: true
    pre_egress_block_when_policy_requires: true
  new_schema_field:
    required: true
    policy_review: true
  role_acl_rls_or_object_policy_drift:
    required: true
    owner_review: true
  old_data_reappearance:
    required: true
    use_versioned_deletion_ledger: true

detection:
  prefer_metadata_and_contract_controls: true
  allow_restricted_content_scanning_only_by_policy: true
  synthetic_canary_scope_ref: QA_APPROVED_CANARIES_V2
  do_not_use_real_secrets_as_canary: true
  detector_model_and_rules_versioned: true
  false_positive_review_required: true
  missing_sensor: ALERT_ON_COVERAGE_GAP
  exceptions_need_owner_and_expiry: true

telemetry:
  labels_allowlist:
    - service
    - route_template
    - environment
    - data_class
    - sink_type
    - decision
    - reason_code
    - detector_code
  deny_labels:
    - email
    - customer_id
    - token
    - full_url
    - raw_path
    - sql_literal
  raw_value_in_alert: false
  raw_payload_in_metric: false
  raw_body_in_log: false
  normalize_untrusted_labels_to_other: true
  evidence_store_ref: RESTRICTED_POLICY_EVENTS_V2
  telemetry_transport_ref: MONITORING_TLS_V2
  telemetry_retention_ref: MONITORING_EVIDENCE_RETENTION_V3

alerting:
  route_by_data_class_and_sink: true
  severity_policy_ref: DATA_PROTECTION_ALERT_SEVERITY_V3
  alert_message_metadata_only: true
  require_positive_sensor_health: true
  unknown_copy_backlog_has_owner: true
  do_not_claim_confirmed_breach_from_regex_match: true

lifecycle:
  source_correction_and_revoke_monitoring: true
  per_sink_copy_inventory_required: true
  backups_and_restores_review_required: true
  legal_hold_registry_ref: DATA_HOLDS_V2
  no_immediate_physical_erase_claim_without_evidence: true
  vendor_attestation_ref: THIRD_PARTY_COPY_VERIFICATION_V2
  unknown_sink_status: PARTIAL_OR_UNKNOWN

change_triggers:
  - new_sensitive_field_or_classification
  - new_api_or_export_endpoint
  - new_db_role_or_rls_change
  - new_broker_topic_or_dlq
  - new_monitoring_agent_or_log_exporter
  - new_saas_region_or_subprocessor
  - new_ai_rag_context_source
  - copy_retention_or_legal_hold_change
  - new_ci_runner_or_preview_environment
  - restore_or_failover
  - exposure_finding_or_sensor_outage
~~~

### 27.1. Having YAML alone does not mean monitoring works

You need a data inventory, actual sources, instrumentation, and runtime verification. A new field emitted by a serializer without an updated policy registry must trigger alerts/restrictions at the boundary, never auto-addition to the allowlist.

### 27.2. Thresholds must not be filled arbitrarily

Severity/rate baselines and retention reference policies approved by authorized owners. Never assign identical incident severity to all token matches, nor promise cleanup across all vendor copies within a timeframe unsupported by evidence.

### 27.3. Policy version changes are audit events

When an owner approves a new recipient or changes a field contract, record `changeRef`, reviewer, and `effectiveAt`, and rerun contract and alert unit tests. Monitoring must not wipe alert history just because a new policy became valid.

## 28. JSON evidence: incident signals and copy states

Monitoring should capture **just enough evidence** to investigate without turning into a raw PII store. A finding might look like:

~~~json
{
  "findingRef": "exposure-finding-demo-021",
  "observedAt": "2026-11-30T10:15:00Z",
  "sourceRef": "booking-api",
  "sinkRef": "daily-report-export",
  "environment": "isolated-integration",
  "dataClass": "CONTACT_PERSONAL",
  "reasonCode": "UNEXPECTED_FIELD_PATH",
  "fieldPathCode": "sampleCustomerEmail",
  "purposeRef": "BOOKING_AGGREGATE_REPORT",
  "policyRef": "BOOKING_REPORT_FIELDS_V4",
  "actorType": "SERVICE",
  "detectorRef": "SCHEMA_GUARD_V2",
  "findingConfidence": "HIGH",
  "policyDecision": "BLOCK",
  "observedTransfer": false,
  "confirmedUnauthorizedRead": "UNKNOWN",
  "rawMatchedValueStored": false,
  "alertSeverity": "HIGH",
  "evidenceStatus": "VERIFIED_FOR_TESTED_BOUNDARY",
  "incidentOwnerRef": "team/booking-security",
  "knownCopyStatuses": [
    {
      "sinkRef": "mock-http-response",
      "state": "NOT_TRANSFERRED_BY_TESTED_GATE"
    },
    {
      "sinkRef": "test-app-logs",
      "state": "VERIFIED_NO_MATCH_FOR_TESTED_PATH"
    },
    {
      "sinkRef": "production-apm-vendor",
      "state": "NOT_ASSESSED"
    }
  ],
  "limitations": [
    "synthetic environment and tested schema version",
    "no production recipient or backup inspection"
  ]
}
~~~

### 28.1. Do not turn unknown into false

If `observedTransfer` cannot yet be determined, use `UNKNOWN` or an equivalent status rather than `false` merely because metrics are missing. Likewise, `confirmedUnauthorizedRead=UNKNOWN` differs from proven absence of access.

### 28.2. EventRef and policyRef are better than payloads

An investigator can use safe `eventRef` to query restricted evidence under approval, while routine alerts need only runbooks, severity, source/sink codes, and owners. Never put full response samples or customer lists into paging notifications.

### 28.3. Evidence status binds to environment and time

`VERIFIED_FOR_TESTED_BOUNDARY` in isolated integration does not mean `VERIFIED_FOR_PRODUCTION`. Every claim needs source version, collector health, method, time window, coverage, limitations, and owner.

### 28.4. Deletion evidence also has independent states

A sink may be `USE_RESTRICTED` yet physically persist in backups; a vendor may ACK a request without proving purge. Data protection monitoring should support **PER_SINK_VERIFIED, PARTIAL, UNKNOWN, RETENTION_PENDING, and HOLD_APPLIED** rather than a global boolean.

## 29. Pseudocode: monitor without letting monitoring leak data

~~~text
evaluateSensitiveDataAction(action, principal, source, destination):
    identity = authoritativeIdentity.requireCurrent(principal)
    classification = dataRegistry.requireCurrent(source)
    purpose = purposeRegistry.requireApproved(action.useCase)
    recipient = recipientRegistry.requireApproved(destination)
    allowedFields = fieldContracts.requireApproved(
        classification, purpose, recipient
    )
    allowedScope = recordPolicy.requireVerifiedScope(
        identity, source, purpose
    )

    if action.recordScope not permittedBy allowedScope:
        emitSafeDecision(
            sourceCode, sinkCode, "record_scope_mismatch", BLOCK
        )
        return DENY

    if action.fields not subsetOf allowedFields:
        emitSafeDecision(
            sourceCode, sinkCode, "field_out_of_scope", BLOCK
        )
        return DENY

    if destination not approvedFor classificationAndPurpose:
        emitSafeDecision(
            sourceCode, sinkCode, "unapproved_destination", BLOCK
        )
        return DENY

    executeAuthorizedMinimalProjection(action)
    emitSafeDecision(
        sourceCode, sinkCode, "approved", ALLOW
    )
    return ALLOWED

ingestSafeSignal(event):
    if eventContainsRawPayloadOrSecrets:
        rejectFromCommonTelemetryAndAlertOnUnsafeProducer()
        routeOnlyApprovedMetadataToRestrictedTriage()
        return REJECTED_UNSAFE_EVENT

    canonical = normalizeAllowlistedDimensions(event)
    if not policyRegistryRecognizes(canonical.policyRef):
        emitSafeMonitoringGap("unknown_policy_reference")
        return REVIEW

    metrics.incrementCounters(canonical)
    evidenceStore.appendMetadataOnly(canonical)
    correlationEngine.evaluate(canonical)
    return ACCEPTED

correlateExposureSignals(window, asset):
    signals = authorizedMetadataStore.selectBySafeAssetRef(
        window, asset
    )
    context = currentPolicyAndDataMap.requireCurrent(asset)

    finding = assess(
        privilegeDrift=signals.privilegeChanges,
        blockedFields=signals.schemaViolations,
        observedEgress=signals.egressReceipts,
        confirmedAccess=signals.accessEvidence,
        scanConfidence=signals.heuristicFindings,
        sensorCoverage=signals.health,
        allowedPurpose=context.purpose,
        recipient=context.recipient,
        dataClass=context.classification
    )

    if missingSensorOrUnknownRecipient:
        finding.status = PARTIAL_OR_UNKNOWN
    else:
        finding.status = evidenceBoundAssessment()

    routeMetadataOnlyAlertToApprovedOwner(finding)
    doNotAttachMatchedValueOrFullRequest(finding)

onSourceCorrectionDeleteOrRevoke(change):
    recordTrustedLifecycleVersionAndScope(change)
    monitorReplicaCacheQueueSearchAnalyticsAndVendorStatuses()
    denySensitiveStaleReadsPerCurrentPolicy()
    createOwnerTicketsForMissingSinkEvidence()
    doNotClaimAllCopiesErasedFromOneSuccess()
~~~

### 29.1. Do not use the alert engine as an authorization oracle

The illustrative code shows a **policy enforcement point** verifying actor/purpose directly while downstream monitoring observes results. If every request had to wait for the SIEM to decide access, a SIEM outage could cause fail-open behavior or uncontrolled downtime. Keep enforcement and async telemetry cleanly separated.

### 29.2. Sensors touching raw payloads must be restricted

High-risk use cases requiring deep scanners should run only in authorized enclaves, emit sanitized findings, and govern raw sample retention. The pseudocode represents a **common telemetry gateway**, not blocking authorized case-scoped forensic processes.

### 29.3. Metrics need not store recordRef

Case investigations can use restricted safe references after authorization, yet event aggregators need not broadcast raw subject identities. Use-case-driven minimization applies to security teams too.

### 29.4. Unknowns must create work

A missing sensor, unknown copy, or unowned connector is a coverage gap with an owner and remediation, never turned into PASS due to missing metrics.

## 30. SIEM correlation: combining signals instead of one regex

### 30.1. Example: investigating a reporting role

At time T:
1. Role `booking_report_reader` receives a new `GRANT` on the raw customer table.
2. Query pattern shifts from the approved view to a full-table scan.
3. Export worker creates a large file in a new bucket.
4. Cloud egress metadata shows a transfer to an unregistered recipient.
5. Policy events lack the field contract version for that job.

This correlation raises suspicion yet **does not itself prove which names/records were read or whether external parties received PII**. It demands case-scoped investigation and evidence.

### 30.2. Event sequences should remain metadata

~~~mermaid
sequenceDiagram
    participant IAM as DB/IAM change detector
    participant Q as Query metadata monitor
    participant E as Egress policy gateway
    participant C as SIEM correlation
    participant O as Security on-call

    IAM->>C: new raw SELECT privilege (role ref)
    Q->>C: unusual normalized query volume
    E->>C: unapproved destination attempt BLOCKED
    C->>C: Join by safe workload/asset/time/policy
    C->>O: Metadata-only finding + severity + runbook
    O->>C: Triage outcome: risk / transfer / unknown
~~~

### 30.3. Correlation keys must stay safe

Join by **normalized workload identity, safe resource ref, time window, deployment version, and approved caseRef**. Never use email/customerId as common correlation keys, as doing so retains linkable PII in SIEM with long retention.

### 30.4. Time sources and ingestion delays

Clock skew, batch ingestion delays, queue retries, and duplicate telemetry scramble event order. Correlation must separate **eventTime, ingestTime, and sourceVersion** and deduplicate safe `eventRef` rather than asserting sequence from unsynchronized timestamps.

### 30.5. Correlation cuts false positives

A high-volume BI export with valid approval, version, and recipient may not need an urgent alert. Conversely, a single SECRET-like payload to an unknown external destination demands high priority despite tiny volume. Never hardcode "rising bytes always means leak."

### 30.6. Detector consensus does not replace ground truth

Multiple sensors reading the same raw source or heuristic can fail simultaneously. Triage needs independent evidence when feasible: approved contracts, actual serialized outputs from synthetic tests, IAM diffs, and recipient receipt metadata.

## 31. Alert severity, routing, suppression, and ownership

### 31.1. Severity decision model

Evaluate at least:
- **Data sensitivity:** public/internal/contact/confidential/secret.
- **Actor/recipient:** authorized vs unknown/external/cross-tenant.
- **Evidence:** blocked attempt, policy drift, observed transfer, confirmed access.
- **Scope:** 1 record/batch/export/long-lived history, known vs unknown.
- **Persistence:** logs, DLQs, archives, vendors, backups.
- **Time:** ongoing/contained, corrected yet stale copies.
- **Control health:** complete sensor coverage vs blind spots.
- **Business/hold obligations:** avoid destroying evidence during containment.

### 31.2. Suggested severity matrix

| Signal | Handling direction | Notes |
|---|---|---|
| Raw secret verified in common logs | Urgent incident triage | Rotate/revoke per scope; do not repeat secret |
| Cross-tenant HTTP result in synthetic test | Release blocker/urgent review | Do not declare a production breach |
| Unapproved external egress **blocked before send** | High investigation per class | Do not report transferred if blocked |
| Broad privilege grant without query evidence | Permission drift investigation | Potential exposure, not confirmed download |
| Rare regex match in sandbox | Triage/tuning | Possibly a false positive |
| Policy event sensor stops emitting | Monitoring-health incident | Never treat zero findings as safe |
| Vendor copy status UNKNOWN past deadline | Escalate to owner | Never declare erased |
| Approved bulk BI export within window | Baseline monitoring | Never grant unbounded exceptions |

### 31.3. Never put raw data in pages

AlertManager, SIEM, chat, and email replicate alerts across many systems. Use generic titles, safe source/sink refs, reason/status, severity, and runbook links. Keep detailed evidence in a restricted case system with its own permissions and retention.

### 31.4. Alert deduplication and grouping

Group by **service/sink type/data class/reason/time window**, not by customer ID. Deduplicate to avoid thousands of pages for one serializer bug without hiding multi-tenant breadth during investigation.

### 31.5. Expiring suppressions

A maintenance window may create expected false positives or synthetic exercises. Suppressions must have reviewer, owner, scope, reason, expiry, and positive sensor-health checks. Never suppress an entire service during an unresolved incident.

### 31.6. Routing by authority

API contract drift → application + data owner; DB privilege drift → DBA + security; DLQ PII → messaging + privacy; external vendor transfer → security/privacy/vendor owner; CI prod-data finding → DevOps + data owner; sensor outage → observability team.

## 32. Monitoring health: monitors can also go blind or leak

### 32.1. Common blind spots

- Collector goes offline while the app says nothing.
- Rule deployment fails, metric names change, labels mismatch.
- Sampling rate is too low for rare events.
- Positive control canary misses the path.
- Cloud exporter targets wrong region or hits permission denials.
- Event buffering drops after process crashes.
- New missing sources/topics absent from inventory.
- Log redaction runs only in UI dashboards while raw storage retains PII.
- Managed SaaS retains data outside visibility.
- Alert routing rule drops team owners.
- Expired suppressions go unreviewed.

### 32.2. Synthetic heartbeats and health checks

A PII-free heartbeat confirms instrumentation/sensors are alive, yet heartbeats alone do not prove content detection works; run **known-positive and known-negative synthetic cases** into approved collectors to verify end-to-end signaling.

### 32.3. Monitoring self-privacy tests

Intentionally inject a fake email/token-like marker into an isolated test flow and verify:
- Application policy gate emits safe events.
- Metrics exclude the marker from labels.
- Common logs/APM sinks contain no raw marker.
- Alert annotations carry only safe codes.
- Incident tickets do not copy raw payloads.
- Restricted evidence store enforces proper retention.
- Test artifact cleanup finishes within scope.

### 32.4. Degraded mode

If the collector fails, do not drop enforcement at high-risk endpoints to preserve availability. When systems depend on a policy service, define approved fail-closed or safe degraded paths per requirements. Telemetry loss alerts remain distinct from sensitive data breach claims.

### 32.5. When is "no findings" trustworthy?

Only when sensor coverage is known, instrumentation is healthy, negative & positive synthetic tests pass, schemas/roles/inventories are current, and bounded sinks are declared. **You can never prove zero exposure across all systems**; you can state only "no findings within observed scope and conditions."

## 33. Evidence-based exposure alert triage workflow

A detector event should be treated as an **investigation input**, not a final conclusion. Recommended workflow:

~~~mermaid
flowchart TD
    A["Safe exposure alert"] --> B["Check sensor health and provenance"]
    B --> C{"Valid data/contract signal?"}
    C -- "No/unknown" --> D["Investigate telemetry gap/tuning"]
    C -- "Yes" --> E["Resolve class + purpose + recipient"]
    E --> F{"Policy violation or unexplained risk?"}
    F -- "No" --> G["Document approved exception/baseline"]
    F -- "Yes" --> H["Contain with authorized owner"]
    H --> I["Scoped access/transfer investigation"]
    I --> J["Inventory downstream copies"]
    J --> K["Fix root cause + regression tests"]
    K --> L{"All relevant sink evidence complete?"}
    L -- "Yes" --> M["Close with scope-limited finding"]
    L -- "No" --> N["PARTIAL/UNKNOWN + owner/deadline"]
~~~

### 33.1. Verify the detector is not malfunctioning

- Are metrics/rules deployed at the expected version?
- Are event sources and collection paths healthy?
- Is synthetic/maintenance/test traffic matching patterns?
- Does the detector have a false-positive history?
- Did a valid schema change occur before the policy registry synced?
- Were targets/sinks omitted from coverage?

Never suppress without checking the source; never ignore an alert simply because it fired yesterday too.

### 33.2. Assess business context

From safe metadata and policy authority, verify:
- Data class and actual field contract.
- Actor/workload/principal type and verified tenant scope.
- Source/sink/recipient and region.
- Approved purpose and effective time.
- Whether the action was blocked before transfer or emitted output.
- Recent role/ACL changes.
- Message/file/backup lifecycles and potential copies.

### 33.3. Separate three investigative questions

1. **Does configuration permit it?** Privilege/ACL/IAM risk.
2. **Did the action occur?** Access/query/egress/delivery receipts.
3. **Was there unauthorized disclosure?** Compare actual actions with purpose, record/field/recipient policies, and evidence.

One of the three may be UNKNOWN; never turn all three into `"breach=true"`.

### 33.4. Containment without reckless destruction of evidence or availability

Actions can include disabling a specific export route, revoking a credential, blocking an unapproved destination, restricting a DLQ, halting a connector/AI ingestion, or resetting unsafe logging. Understand hold/retention/DR dependencies before purging or shutting down broad resources.

### 33.5. Safely convert alerts into incident tickets

Tickets contain only **safe findingRef, source/sink/policy refs, severity, observed state, owner, caveated estimated scope, remediation tasks, and restricted evidence links**. Never paste raw customer IDs, emails, or matches into ticket bodies.

### 33.6. Per-sink closure states

Recommended states:
- PREVENTED_AT_GATE.
- POTENTIAL_EXPOSURE_REDUCED.
- VERIFIED_ACCESS_FOR_SCOPE.
- TRANSFER_CONFIRMED_FOR_SCOPE.
- USE_RESTRICTED.
- COPY_DISPOSAL_PENDING.
- VENDOR_ACKNOWLEDGED_NOT_VERIFIED.
- CLEANUP_VERIFIED_FOR_SCOPE.
- PARTIAL_WITH_OWNER.
- UNKNOWN.

Never upgrade "PREVENTED" to "raw data never existed" if historical copies remain from earlier versions.

## 34. Sensitive data exposure incident runbooks

### 34.1. Runbook A — API serializer emits out-of-contract email field

**Signal:** Policy gate or synthetic test detects `fieldPath secondaryEmail` on the booking summary endpoint.

1. Compare against approved field contract, purpose, actor, and policy version.
2. Determine if the alert reflects a pre-transfer BLOCK, observed response, or test-only detection.
3. Restrict or roll back the serializer/endpoint if live risk exists per change policy.
4. Trace the first deployment, schema migration, DTO mappers, and affected clients.
5. Check caches/CDNs, exports, exception logs, APM, and API gateways along data lineage.
6. Avoid generating extra raw response dumps as evidence.
7. Fix explicit output projections and runtime contract tests (nested fields/headers/errors).
8. Run negative cross-tenant and positive owner-control tests.
9. Assess production history separately; do not close old copies based on a passing CI run.
10. Record closure by scope, unresolved sinks, owners, and next actions.

### 34.2. Runbook B — DB reporting role holds raw PII SELECT

**Signal:** New GRANT or privilege drift grants effective SELECT on the `customers` table.

1. Verify actual role/GRANT chain, RLS/bypass, and approvals.
2. If outside policy, restrict permissions via authorized change/incident workflows.
3. Separate **potential ability to read** from actual query/access evidence.
4. Check query fingerprints, access/egress metadata, linked BI jobs, snapshots, and exports.
5. Do not run `SELECT *` on full `customers` during routine troubleshooting.
6. Switch reporting to an approved aggregate view or curated data product.
7. Review table owners, security-definer roles, and default privileges for future tables.
8. Add permission drift alerts and tests using real reporting identities.
9. Review derived BI/vendor copies, retention, and deletion workflows if impacted.
10. Report exposure confidence and actual access honestly without guessing from GRANTs alone.

### 34.3. Runbook C — Token/PII appears in APM/logs

1. If production secrets may be exposed, trigger credential revocation/rotation per risk.
2. Stop loggers/middleware from capturing bodies or secret headers.
3. Identify affected apps, exporters, collectors, indexes, log/trace regions, and support access.
4. Review log retention, copies, dashboards, alert/ticket forwarding, and backups.
5. Never paste raw tokens into incident chats or screenshots.
6. Fix structured log/trace attributes and disable optional body capture.
7. Test with synthetic secret-like canaries in an isolated environment.
8. Confirm common log sinks retain only safe metadata along tested paths.
9. Request provider disposal/attestation where required by agreements; mark UNKNOWN until evidenced.
10. Conclude impact within verified scope and control limits.

### 34.4. Runbook D — DLQ retains raw PII long-term or has overly broad access

1. Restrict viewer/redrive roles outside scope; audit current consumer ACLs.
2. Identify topic/queue, source event, data class, DLQ schema, and backup/mirror locations.
3. Assess raw original keys/values/headers and exception envelopes **via authorized metadata/limited inspection**.
4. Do not purge while legal holds, recovery duties, or unclear ownership apply.
5. Prevent future raw copies where possible: minimal producer events, safe error metadata.
6. Fix retention/triage ownership, bounded retries, and DLQ lifecycle.
7. Test synthetic poison messages, replays, and permission revocations.
8. Check ETL/BI recipients and related historical exports.
9. Account for broker-specific semantics rather than equating offsets/ACKs with erasure.
10. Record raw copies as verified, retention pending, or unknown.

### 34.5. Runbook E — Object storage/public export or external egress

1. Verify object/recipient/destination/purpose and IAM posture drift.
2. Restrict access or block unapproved egress per approvals, respecting business/hold obligations.
3. Identify object versions, signed links, download history, and cross-region replication.
4. Separate public ACL risk, observed downloads, and confirmed unauthorized recipients.
5. Review export manifests/file fieldsets, PDF/XLSX hidden data, and staging copies.
6. Never download raw files to local workstations just to inspect detector matches.
7. Fix object policies, source projections, and current recipient authorizations.
8. Review vendor/partner/data-transfer contracts and incident duties with authorities.
9. Plan per-copy remediation for backups, clients, and SaaS storage.
10. Note download log limits (may be incomplete or miss mobile devices).

### 34.6. Runbook F — New cloud region, SaaS connector, or subprocessor

1. Confirm topology/connector version, creating actor, and effective timestamp.
2. Check actual transferred data classes (raw PII vs aggregates).
3. Compare against approved regions, recipients, and processing purposes in the registry.
4. If unknown, halt further data transfers as policy requires.
5. Separate configuration capability, observed connections, and confirmed data transfers.
6. Inspect replication/mirrors, backups, log exporters, and vendor subprocessor scope.
7. Evaluate legal/contractual requirements via authorized teams.
8. Update IaC guards, connector approval workflows, and egress tests.
9. Request vendor evidence for any historical copies.
10. Report UNKNOWN/PARTIAL when transfer/disposal cannot be verified.

### 34.7. Runbook G — RAG context retrieves wrong-tenant documents

1. Determine whether the finding is from a synthetic canary/test or observed production behavior.
2. Restrict the retrieval route/tool if current source ACLs are unverified.
3. Check principal, tenant, document ACL, chunk metadata, and index version.
4. Inspect retriever output **before** model invocation, outbound context to fake providers, and final answers.
5. Do not treat a clean final answer as proof the prompt excluded Tenant B's chunks.
6. Fix source ACL filters, query plans, index syncing, and tool authorization.
7. Test synthetic prompt injections, nested retrieval, deletions, and role revocations.
8. Review embeddings, prompt logs, and provider retention as downstream copies.
9. If production disclosure occurred, bound scope using permitted evidence.
10. Closure states tested corpus/chunk/actor/provider scope and unknowns.

### 34.8. Runbook H — Restore/replay resurrects deleted data

1. Isolate the restore job or pause consumers rehydrating old data.
2. Confirm source deletion/correction/hold ledgers and event/source versions.
3. Inspect read replicas, DB snapshots, broker retries/DLQs, BI, caches/search/RAG.
4. Prevent consumers from sending reminders to old contacts or recreating deleted records.
5. Reapply authoritative current lifecycle decisions before reopening per policy.
6. Test synthetic old upserts against newer tombstone/version fences.
7. Use properly scoped verifiers rather than inferring physical erasure from 404/RLS denies.
8. Check backups/immutable storage and legal holds without destroying copies outside authority.
9. Record per-sink VERIFIED_FOR_SCOPE/PARTIAL/UNKNOWN and restore gate evidence.
10. Update DR runbooks and regression tests to catch reappearances.

### 34.9. Runbook I — Monitoring system loses signal

1. Alert on sensor-health drop or canary positive-control failure.
2. Check source instrumentation, renamed metrics, exporters, collectors, queues/backpressure.
3. Check rule engines, labels, service discovery, clock skew, and alert routing.
4. Never declare zero exposure simply because finding counts hit 0.
5. If high-risk gates cannot decide, apply approved degraded/fail-closed rules.
6. Bound the blind-spot timeframe and scope, listing affected services/data flows.
7. Restore telemetry with safe metadata; never enable full body logging to "compensate."
8. Test known-positive/known-negative synthetic events end-to-end.
9. Triage the backlog of unknown exposures by risk as needed.
10. Report coverage restored, the period of unknown evidence, and reviewer signoff.

### 34.10. Closure must not exceed evidence

> Detected out-of-contract field `contactEmail` at the `booking-report` policy gate; the attempt was blocked prior to egress within build X scope. Fixed serializer and verified CI, gateway, and fake APM. Previously generated production reports, device downloads, vendor logs, and backups remain unverified and have assigned owners and review deadlines. **Overall status: PARTIAL_WITH_DOWNSTREAM_REVIEW.**

This statement is far more honest than "all data is safe" when only one path passed.

## 35. Sensitive data exposure monitoring test suite — 100 scenarios

Tests should use **synthetic tenants, fake contact/secret markers, test broker topics, mock vendors, role fixtures, and isolated collectors**. Never use raw customer data or production secrets. Scenarios verify **sensors, policy/alert verdicts, negative controls, and scope-limited evidence**, not just app code.

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | New API missing an owner in inventory | Coverage gap and owner review |
| T02 | New topic carries data class UNKNOWN | RESTRICT/REVIEW |
| T03 | Contract registry missing `purposeRef` | Never auto-allow |
| T04 | New SaaS connector absent from recipient registry | Unapproved recipient alert |
| T05 | Unapproved new region replica | Topology/data transfer drift signal |
| T06 | Data class auto-downgraded during serialization | Classification drift detection |
| T07 | New log exporter appears outside data map | Coverage review |
| T08 | Data lineage omits backup mirror | UNKNOWN copy status |
| T09 | Unowned sensor | Monitoring coverage fail |
| T10 | New policy version unadopted by tests | Contract/approval review |
| T11 | Booking summary serializes extra email | Field guard BLOCK + safe finding |
| T12 | Nested JSON `secondaryEmail` escapes contract | Recursive schema finding |
| T13 | GraphQL resolver exposes Tenant B contact | Auth/field violation signal |
| T14 | gRPC metadata/trailer carries fake token marker | Metadata policy finding |
| T15 | WebSocket stream keeps sending after role revoke | Stale authorization alert |
| T16 | API GET Tenant B record as Actor A | Cross-tenant DENY event |
| T17 | Actor sends client `tenantId` to read record | Server-scope failure signal |
| T18 | Bulk export query pages spike sharply | Contextual anomaly, not auto breach |
| T19 | Redirect URL carries fake contact/token | Safe URL/egress contract finding |
| T20 | API error body echoes validation payload | Safe error failure event |
| T21 | Reporting role gets `GRANT SELECT` on raw table | Privilege drift/potential exposure |
| T22 | `GRANT` via inherited group role | Effective privilege review |
| T23 | App role granted `BYPASSRLS`/superuser | High-risk role alert |
| T24 | RLS disabled on table | Security configuration drift |
| T25 | View/security-definer returns full customers | View/query path violation |
| T26 | Connection pool reuses prior request's tenant context | Cross-tenant test detection |
| T27 | `SELECT *` from sensitive source into staging | Projection/contract alert |
| T28 | Read replica lags behind source delete | Freshness/version gate alert |
| T29 | Query audit logs raw SQL literal email | Telemetry self-leak signal |
| T30 | DB audit logs metadata SELECT without PII | No false data-leak incident |
| T31 | Kafka producer value carries extra `contactEmail` | Envelope schema finding |
| T32 | Kafka message key uses email | Key minimization failure |
| T33 | Kafka headers carry fake access token | Header scanning finding |
| T34 | New unapproved Kafka consumer group | ACL/recipient drift |
| T35 | Kafka offset committed | Never report record deleted |
| T36 | RabbitMQ ACK completed | Never report all copies erased |
| T37 | SQS visibility timeout redelivery | Duplicate/replay monitored |
| T38 | DLQ original payload holds synthetic private marker | Restricted DLQ exposure signal |
| T39 | DLQ retry age exceeds approved policy | Retention/backlog owner alert |
| T40 | Redrive old event after source consent revoke | Current policy gate/suppression |
| T41 | App logger prints full fake CustomerDTO | Raw log field violation |
| T42 | APM exporter auto-captures request body | Observability drift alert |
| T43 | Trace baggage contains synthetic email | Sensitive baggage violation |
| T44 | Metrics label uses `customerRef`/email | Label schema/cardinality reject |
| T45 | Alert annotation contains matched fake secret | Alert sanitization fail |
| T46 | Incident ticket auto-copies raw JSON | Downstream exposure finding |
| T47 | Safe policy event omits raw payload | Expected metadata-only success |
| T48 | High-cardinality untrusted route label | Normalize to approved route/`other` |
| T49 | Common log scanner stores raw matched substring | Scanner self-leak detection |
| T50 | Encrypted APM storage yet operators have read-all | Access policy review |
| T51 | Export bucket public ACL modified | Cloud posture alert |
| T52 | Object shared to unknown account | Recipient/IAM drift |
| T53 | CSV report contains forbidden phone column | Export schema signal |
| T54 | XLSX hidden sheet contains fake email | Format-specific inspection finding |
| T55 | PDF black overlay leaves underlying text layer | True-redaction test finding |
| T56 | ZIP filenames carry raw synthetic identity | Filename policy violation |
| T57 | Final report aggregates, yet raw staging Parquet exists | Source-side minimization alert |
| T58 | Signed URL still works after role revoke | Current download auth failure |
| T59 | Current object version deleted, old versions remain | Cleanup PARTIAL |
| T60 | Unknown external downloads unobservable | UNKNOWN, never assume safe |
| T61 | Unapproved BI account runs `SELECT` on full customers | Access/purpose mismatch alert |
| T62 | Small-group aggregate `count=1` | Disclosure risk review |
| T63 | ETL auto-adds `secondaryEmail` source field | Schema drift/field contract finding |
| T64 | Search result snippet leaks other tenant's note | Source ACL violation |
| T65 | RAG retriever pulls Chunk B for Actor A | Retrieval policy alert |
| T66 | RAG answer clean yet prompt sent Chunk B | Provider egress FAIL |
| T67 | AI tool follows prompt injection to call external URL | Tool auth/egress denied |
| T68 | Embeddings built from raw restricted notes | Pre-ingest classification review |
| T69 | Deleted RAG chunk still retrievable | Deletion propagation alert |
| T70 | AI provider prompt logs exceed approved retention | Vendor copy review |
| T71 | Dev staging restores raw production snapshot | Test-data provenance alert |
| T72 | CI artifact holds synthetic secret marker | Artifact scanner finding |
| T73 | Real secret discovered in git | Secret incident/rotation flow |
| T74 | Untrusted PR receives production credentials | CI policy deny |
| T75 | Preview environment spins up public bucket | IaC/resource exposure drift |
| T76 | Preview teardown leaves volumes/snapshots | Cleanup PARTIAL/owner |
| T77 | Known-positive canary reaches forbidden mock sink | Alert fired, payload not rebroadcast |
| T78 | Known-negative safe event | No false urgent alert |
| T79 | Mock collector receives 0 traffic due to failure | BLOCKED, not PASS |
| T80 | Synthetic test covers HTTP only, missing DLQ | Coverage partial |
| T81 | Source email corrected, replica replay lags | Stale sensitive read alert |
| T82 | User role revoked, queued export pending | Current policy suppression |
| T83 | Old Kafka upsert arrives after newer deletion | Reappearance guard |
| T84 | Backup restored from before deletion | Restore gate required |
| T85 | Legal hold active, janitor attempts purge | Hold-aware block |
| T86 | Retention-only record enters marketing BI | Unauthorized purpose finding |
| T87 | Vendor returns 200 for delete request | ACKNOWLEDGED, not VERIFIED |
| T88 | Vendor backup lacks evidence | UNKNOWN copy backlog |
| T89 | Verifier sees 0 rows due to RLS deny | Never claim physically erased |
| T90 | Main topic cleaned yet DLQ retains records | Per-sink PARTIAL |
| T91 | Metric counter rises while rule name changed | Alert evaluation contract test |
| T92 | Sensor metric stops emitting | Heartbeat/absent target alert |
| T93 | PromQL rate series missing from lack of samples | Never read as zero exposure |
| T94 | Alert environment filter mistakenly drops production | Rule unit test failure |
| T95 | Suppression exception lacks expiry/owner | Governance drift alert |
| T96 | Alert carries raw user ID in label | Sanitization fail |
| T97 | Duplicate events from retries | SIEM dedup/correlation semantics |
| T98 | SIEM clock skew reverses ordering | EventTime/ingestTime distinction |
| T99 | 99 low-risk checks pass, 1 SECRET leak test fails | High risk not green |
| T100 | API/DLQ tests PASS, SaaS/vendor backups UNKNOWN | Overall PARTIAL_WITH_SCOPE |

### 35.1. Grouping tests by objective

**Inventory/authority (T01–T10):** Ensure visibility into data locations, owners, classifications, purposes, and versions.

**Application/database (T11–T30):** Field/row policies, cross-tenant boundaries, schema drift, RLS/roles, replica consistency.

**Messaging/observability (T31–T50):** Message envelopes, retries/DLQs, log/tracing/metrics self-leakage.

**Storage/analytics/AI (T51–T70):** Export formats, buckets/recipients, BI, search, RAG prompts/tools/derived copies.

**Testing/lifecycle (T71–T90):** CI/previews, canary positive controls, deletions, holds, restore/vendor evidence.

**Alerting assurance (T91–T100):** Sensor health, PromQL rule correctness, suppression expiry, event correlation, honest scope reporting.

### 35.2. Illustrative test case: when the sensor receives sufficient signal

~~~text
TEST_ID: T77
ENVIRONMENT: isolated-qa
SOURCE_FIXTURE: synthetic-notes-tenant-a
CANARY_REF: CANARY_PRIVATE_NOTE_TENANT_A_84K
ALLOWED_SINK: test-db-source
FORBIDDEN_SINK: mock-bi-export
POSITIVE_CONTROL: mock collector received approved safe event
EXPECTED: extra field blocked and safe finding emitted
OBSERVED: no forbidden bytes transferred; policy metric incremented
RESULT: PASS_FOR_TESTED_PATH
LIMITATIONS: production vendor/backups, client downloads not covered
~~~

### 35.3. A FAIL case must trigger remediation without printing data

Report `testRef`, data class, forbidden field code, sink, `policyVersion`, source schema/commit, and whether blocked or observed; keep raw markers/PII/secrets out of common logs. Isolated synthetic tests may keep markers in restricted fixtures, yet alerts must record codes only.

### 35.4. Absence tests always require a positive control

If the DLP collector is down, finding no marker is a false PASS. Require a safe known-positive event to traverse the exact sensor route; otherwise return `BLOCKED/FAIL_FOR_COVERAGE`. Test telemetry delivery, rule evaluation, and alert routing independently.

### 35.5. One hundred tests do not mean 100% coverage

The total test count does not prove all production regions, agents, vendors, backup stores, or customer devices were inspected. Report **tested data-flow edges, identities, versions, blind spots, false-negative classes, and unknown copies**.

## 36. Case study: monitoring exposure in a multi-tenant booking platform

**Hypothetical system:** Spring Boot booking API, PostgreSQL primary and read replica, Redis, Kafka outbox/retry/DLQ, object storage, BI/warehouse, notification vendor, logs/APM, and RAG support search. The system holds **Tenants A/B** and data:

~~~text
appointments(
    appointment_ref,
    tenant_id,
    customer_ref,
    status,
    start_at,
    contact_email,
    phone_number,
    support_notes,
    source_version
)

customer_preferences(
    customer_ref,
    tenant_id,
    reminder_allowed,
    marketing_allowed,
    policy_version
)

export_jobs(
    job_ref,
    requested_by_ref,
    purpose_ref,
    recipient_ref,
    approved_fields_ref,
    state
)
~~~

### 36.1. Approved business needs

| Consumer | Purpose | Permitted data |
|---|---|---|
| Booking summary API | Owner views booking status | appointmentRef/status/day |
| Daily aggregate BI | Operational reporting | day/status/count within proper scope |
| Reminder service | Authorized notifications | Current contact at delivery boundary |
| Support case UI | Handle assigned case | Approved case summary |
| Data lifecycle coordinator | Correction/deletion/retention | Scoped version/decision refs |
| DB/queue monitoring | Health/access policy | Metrics/audit metadata, no raw PII |
| RAG support | Context per source ACL | Approved chunks/fields, no cross-tenant |

### 36.2. Simultaneous multi-signal scenario

On release day, a mapper injects `secondaryEmail` into the report JSON; a BI role gets `GRANT SELECT` on raw customers; the Kafka DLQ captures a full `CustomerDTO` from an exception handler; the APM exporter sets `contactEmail` as a span attribute. Meanwhile, a Tenant B client hits a cache key missing tenant isolation.

**Looking only at 5xx/latency/CPU keeps every chart green.** Catching exposures requires sensors across output contracts, DB/IAM, brokers/DLQs, logs/APM, and tenant/cache authorization.

### 36.3. Detection signal map

| Event | Detector | Event/metric metadata | Interpretation level |
|---|---|---|---|
| Extra JSON field | Serializer contract | field code + policyRef + BLOCK | Policy violation; transfer depends on gate |
| Broad DB GRANT | IAM/DB diff | role code/table class/changeRef | Potential exposure |
| Full DTO in DLT | Broker schema guard | topic class/schema violation | Data copy risk, needs scope |
| Email in APM attribute | Log/trace schema scanner | forbidden attribute code | Observability self-leak |
| Cross-tenant cache | Synthetic A/B negative test | source/sink/tenant-scope mismatch | Test failure, prod impact unknown |
| Old event replay | Version/lifecycle gate | event/source version codes | Stale data suppression |
| Unknown vendor copy | Copy inventory | sinkRef/status UNKNOWN | Evidence gap |

### 36.4. Example blocked-field flow

~~~mermaid
sequenceDiagram
    participant User as Tenant A owner
    participant API as Booking API
    participant Policy as Output policy gate
    participant Audit as Safe evidence store
    participant M as Metrics/alerts
    participant SOC as Security triage

    User->>API: GET booking summary
    API->>Policy: Proposed serialized fields
    Policy->>Policy: Compare purpose/fields/tenant
    alt Unexpected secondaryEmail
        Policy-->>API: BLOCK response path
        Policy->>Audit: Metadata-only violation event
        Policy->>M: increment blocked field counter
        M->>SOC: Safe severity/owner/runbook alert
    else Approved fields only
        Policy-->>API: Allow minimal response
        API-->>User: appointmentRef/status/day
    end
    SOC->>Audit: Check scope/version/evidence
    SOC->>SOC: Investigate historical copies separately
~~~

### 36.5. Proper containment does not mean erasing everything

Data owners and security teams decide to:
1. Restrict the export/report path if violating and exposed to clients.
2. Revoke raw BI `SELECT`, migrating to an approved aggregate view.
3. Fix Kafka producer/DLT serialization and DLQ ACLs.
4. Remove raw contact attributes from APM.
5. Fix cache keys plus current authorization.
6. Run synthetic A/B tests and monitoring health checks.
7. Investigate old exports/logs by timeframe/recipient without dumping raw contents again.
8. Record vendor/backups/client downloads as UNKNOWN until verified.

### 36.6. Evaluating detection noise

When QA runs daily synthetic canary tests, **schema field rejection counters increase**—which is expected proof the enforcement gate works. Metrics must carry an **environment/test enum label** rather than suppressing the entire production route. Separate expected test signals from unexpected production signals per policy.

### 36.7. A customer updates/deletes contact while an event waits

Suppose `sourceVersion` 22 updated the email while Kafka event version 19 is retrying:
- The reminder consumer's version gate must not send to the old recipient when purpose requires current contact.
- Monitoring records `SUPPRESSED_STALE` (without raw old/new emails).
- Copy coordinator checks caches, BI, DLQ, search, and vendor states.
- Broker logs still holding old bytes under retention must not be marked `ERASED`.
- Restore tests confirm old upserts do not override newer deletions.
- Per-sink evidence separates use restriction from physical disposal.

### 36.8. Practical on-call dashboard

Avoid email/tenant IDs as labels. Dashboards can display:

~~~text
High-risk policy blocks, per service/route template
Unexpected serialized fields, per data class
Unapproved destinations, per recipient category
Effective DB privileges drift, per source/table class
Broker DLQ/retry backlog age, per topic class
Telemetry dropped events/heartbeat, per collector
Known high-risk flow coverage, per workload
Deletion/restore copy statuses: verified, partial, unknown
Open incident investigations by severity and owner
Time since last synthetic known-positive detector exercise
~~~

### 36.9. Sample final report for the case study

~~~json
{
  "assessmentRef": "booking-exposure-demo-review-05",
  "environment": "isolated-staging",
  "producerFieldGate": "PASS_FOR_TESTED_PATH",
  "dbRoleDriftAlert": "PASS_FOR_TESTED_ROLE",
  "dlqEnvelopeCheck": "PASS_FOR_TESTED_TOPIC",
  "apmSanitizationCheck": "PASS_FOR_FAKE_EXPORTER",
  "cacheTenantNegativeTest": "PASS_SYNTHETIC_A_B",
  "policyTelemetryHealth": "VERIFIED_IN_TEST",
  "historicalProductionExports": "UNKNOWN",
  "vendorLogCopies": "PARTIAL",
  "backupRestoreDisposition": "REVIEW_PENDING",
  "overallStatus": "PARTIAL",
  "limitations": [
    "No assertion that all client downloads were erased",
    "No independent inspection of every vendor subprocessor"
  ]
}
~~~

### 36.10. Value of shifting from "green metrics" to "data-safe observability"

The goal is not to make dashboards redder, but to **find the right boundaries and proactively block unnecessary data flows**, know where the system lacks visibility, cut alert noise, and maintain evidence-based investigations. A monitoring center does not need to read every customer record to do this well.

## 37. KPIs, governance, and continuous review

### 37.1. KPIs by source and measurement condition

| KPI | Definition | What it does not prove |
|---|---|---|
| High-risk flow sensor coverage | Number of data-flow edges with healthy signals / inventoried edges | Discovery may still be incomplete |
| Data-class contract coverage | Sinks with approved field/recipient contracts | Contract existence does not guarantee enforcement |
| High-risk blocked transfers | Gate blocks attempts by reason/class | Does not prove the entire incident |
| Confirmed exposures | Cases with evidence of unauthorized disclosure | Small counts may reflect low visibility |
| Privilege drift rate | Number of flagged role/ACL/RLS changes | Does not prove someone actually read data |
| Unapproved recipient detections | Destinations outside the registry | Network metadata may not inspect payloads |
| Telemetry dropped rate | Dropped/rejected vs expected events | Does not measure all missing invisible sensors |
| Synthetic detector sensitivity | Known-positives exercised and detected | Does not measure every form of PII |
| Detector precision estimate | Reviewed alerts true vs false by sample | Sample selection bias |
| Mean detection delay | Event occurrence to finding | Timestamps can have skew |
| Triage response delay | Alert to owner acknowledgement | Does not replace containment |
| Containment lead time | From decision to risk-reducing action | May impact availability |
| Unowned copy backlog | Unknown sinks lacking an owner | Zero may be due to poor discovery |
| Cleanup scope verification | Per-sink verified outcomes | Not globally erased |
| DLQ over-retention backlog | Items aged past purpose/owner cadence | Policies/holds differ |
| Log/trace raw PII findings | Telemetry minimization effectiveness | Scanner false negatives |
| Egress contract conformance | Approved recipients/fields | Separate vendor lifecycle |
| RAG source ACL test results | Synthetic cross-tenant context guard | Provider backups are out of scope |
| Restore reappearance test coverage | Old data blocked before reopen | Test is not production erasure |
| Policy drift age | Time from change to review | Does not automatically assess impact |
| Alert routing accuracy | Correct on-call/data owner reached | Alert body may still leak |
| Suppression expiry compliance | Exceptions reviewed/expired | Does not mean false positives are gone |
| QA artifact cleanup | Test copies disposed under policy | CI systems have blind spots |

### 37.2. Who owns which part?

| Role | Responsibilities |
|---|---|
| Data owner | Classification, purpose, approved fields, retention |
| Service owner | Enforcement point, structured events, safe DTOs |
| DBA | DB roles/RLS/query metadata/replica health |
| Messaging team | Topic/consumer ACLs, retry/DLQ, replay/retention |
| Cloud/platform | IAM/egress/buckets/regions, backups/restore |
| Observability team | Collectors, metrics, rule health, retention, PII-safe labels |
| Security/SOC | Threat model, correlation, triage, incident process |
| Privacy/legal/records | Processing/retention/hold/vendor obligations |
| BI/AI/Search team | Derived data, source ACLs, prompt/external copies |
| QA | Synthetic canary tests, field/tenant negatives, sensor-off tests |
| Vendor owner | Recipient registry, agreements, attestations |
| Auditor | Evidence interpretation and coverage limits |

### 37.3. Change review triggers

- New sensitive field/data source or classification adjustment.
- New API/export/media format, GraphQL/gRPC tool, or WebSocket stream.
- New DB role, view, RLS policy, replica, or query provider.
- New Kafka consumer, retry topic, DLQ, CDC connector, or mirror.
- New APM agent/trace baggage field, logging exporter, or metrics labels.
- New SaaS/vendor/subprocessor, cross-region traffic, or cloud bucket.
- New AI model provider, RAG index, embedding pipeline, or tool integration.
- New CI runner, staging snapshot, or preview environment.
- Source retention/deletion/hold change, or backup/restore.
- Incident finding, alert suppression expiry, or sensor outage.

### 37.4. Access review of the SOC itself

The SOC may need to know data class/owner/incident state, but does not automatically have business permission to view raw customer payloads. Restricted forensic content access requires case approval, time-bound access, auditing, and retention. All SIEM/alert destinations have a copy inventory.

### 37.5. A good monitoring program must evolve with the architecture

Do not maintain a static checklist forever. Inventories and tests must be updated when the app adds consumers/regions/schemas or changes processing purposes; metric trends must be interpreted alongside coverage increases/decreases and rule versions, rather than viewing a single long-term chart as if the detector never changed.

## 38. Fifty common pitfalls

1. **Looking only at CPU/5xx/latency and concluding no data is exposed.**
2. **Counting DLP matches and calling all of them data breaches.**
3. **Having no data map, yet reporting 100% coverage.**
4. **Monitoring literal emails while skipping quasi-identifiers and linkable IDs.**
5. **Failing to separate purpose/recipient when identifying PII.**
6. **Deriving the expected schema from the running DTO while missing field drift.**
7. **Checking response bodies while ignoring headers, logs, and errors.**
8. **Enabling full body logging to feed detectors.**
9. **Sending raw matched secrets in email/Slack/PagerDuty alerts.**
10. **Using email/`customerId` as Prometheus labels.**
11. **Letting dynamic URLs or SQL text create unbounded label cardinality.**
12. **Assuming hashed IDs or embeddings are always anonymous.**
13. **Failing to restrict access to the observability backend.**
14. **Failing to inventory copies in SIEM backups, alert vendors, and tickets.**
15. **Using regexes without negative fixtures or false-positive reviews.**
16. **Failing to test Unicode, encoded, nested, or binary data in scope.**
17. **Setting "temporary" suppressions with no expiry or owner.**
18. **Scaling severity by bytes without checking classification or purpose.**
19. **Assuming many policy blocks equal many confirmed disclosures.**
20. **Assuming zero alerts means zero leaks.**
21. **Not monitoring sensor heartbeats, event drops, and rule evaluations.**
22. **Passing synthetic canary absence tests when the collector received 0 traffic.**
23. **Using real production secrets as canaries.**
24. **Sending canaries to unauthorized public Internet endpoints to "test egress."**
25. **Failing to separate potential privilege exposure from actual data transfer.**
26. **Missing inherited DB grants, view owners, and `BYPASSRLS`.**
27. **Testing API tenant isolation while skipping BI SQL/query paths.**
28. **Ignoring read replica lag when verifying modified/deleted data.**
29. **Assuming read-only `SELECT` roles cannot cause leaks.**
30. **Ignoring Kafka keys/headers and original payloads in DLQs.**
31. **Equating consumer offset commits or ACKs with data erasure.**
32. **Failing to review new schema fields in CDC before/after images.**
33. **Using raw queue messages as alert samples.**
34. **Using log queries with raw SQL literals as metrics.**
35. **Ignoring object versions, filenames, hidden sheets, and PDF text layers.**
36. **Seeing a private bucket while ignoring external recipient purpose.**
37. **Treating a vendor HTTP 200 as verified data deletion.**
38. **Not monitoring data transfers through SaaS connectors or cross-region mirrors.**
39. **Failing to treat APM providers/subprocessors as data recipients.**
40. **Checking only final RAG answers while ignoring retriever context and prompt egress.**
41. **Failing to evaluate tool-level authorization under prompt injection.**
42. **Confusing ML train/test leakage with PII exposure.**
43. **Using real production data in CI canaries or debug reports.**
44. **Deleting the current source record and claiming all backups are erased.**
45. **Failing to test old data reappearance during restore/replay.**
46. **Using a 404 from an RLS deny as proof of physical erasure.**
47. **Failing to separate hold/retention-only preservation from normal processing.**
48. **Auto-closing incidents when alerts resolve despite UNKNOWN copies.**
49. **Using overall pass percentages to mask a high-severity SECRET leak.**
50. **Failing to assign owners/remediation to blind spots and unknown copies.**

### 38.1. One small bug can spawn many copies

For example, a developer adds `secondaryEmail` to an event, and an error handler dumps the entire record into a DLQ and then APM logs. One field change can create **broker, replica, retry, DLQ, log, vendor, and backup copies**. Fixing the serializer stops new flow, yet monitoring/lifecycle workstreams must evaluate already emitted copies.

### 38.2. Do not equate "less data" with "automatically valid"

A three-column report is still wrong if it belongs to another tenant or goes to an unapproved recipient. A notification service allowed to use email for delivery is not allowed to keep full profiles in common logs. Monitoring must track **actor, field, record, purpose, time, location, and recipient**.

## 39. Hands-on exercises: designing an exposure monitoring system

**Scenario:** A multi-tenant booking platform runs Spring Boot, PostgreSQL/read replicas, Redis, Kafka/RabbitMQ/SQS, object storage, BI, AI/RAG, and a notification provider. The system has technical metrics yet lacks dashboards detecting PII exposure; some teams want to turn on full request-body logging to inspect traffic.

### Exercise 1 — Data-flow monitoring map

Draw a Mermaid diagram from sources → API/DB → broker/DLQ → cache/export/BI → vendor/AI → logs/backups; assign owners, data classes, purposes, recipients, regions, and sensor points.

### Exercise 2 — Distinguishing finding types

Given four cases: role holds broad SELECT; API serializer hits gate BLOCK; mock vendor received a forbidden field; no logs exist because collector is offline. Classify **potential, blocked, observed transfer, unknown**, and explain why they must not be merged.

### Exercise 3 — Approved purpose matrix

Define `BOOKING_SUMMARY_VIEW`, `MONTHLY_BI`, and `REMINDER_DELIVERY` with allowed field/record scopes and recipient contracts. Show where email is valid and where it is invalid.

### Exercise 4 — Safe audit event

Write a JSON event containing source/sink/dataClass/policy/decision/reason/time without raw contacts, tokens, or arbitrary tenant IDs.

### Exercise 5 — Metric cardinality

Compare two label sets:
- `service, routeTemplate, decision, reasonCode`.
- `service, email, customerRef, fullURL`.
Explain why the second leaks data and causes high cardinality, and replace it with restricted `eventRef` in a case store.

### Exercise 6 — Schema field drift

Add synthetic `secondaryEmail` to `CustomerDTO` while keeping the old approved output contract. Trigger an alert from the serializer guard, verify BLOCK before transfer, and store only `fieldPathCode` in the finding.

### Exercise 7 — Database privilege drift

Simulate `GRANT SELECT` on raw customers to a reporting role in an isolated test DB. Generate a detection event, distinguish effective privilege from query evidence, and add RLS/owner unit and integration tests.

### Exercise 8 — Replica freshness

In a test fixture, commit source delete v22 and delay replay on standby. Design a metric/gate for current authorization/version rather than trusting stale lag timestamps as proof events applied.

### Exercise 9 — Message envelopes

Place a fake email in a Kafka key with a safe payload, then a fake token in headers. Test envelope classifiers and alerts without writing raw keys/headers to Prometheus.

### Exercise 10 — DLQ incident

A failing consumer writes the full original message and exception to a DLQ. Write a runbook covering permission restrictions, schema/retention review, synthetic redrive tests, copy inventory, and status PARTIAL while broker backups remain unverified.

### Exercise 11 — Observability self-privacy

Enable a mock APM collector in an isolated env; inject a fake secret marker into an error path. Prove metrics/alerts contain only safe codes without the raw marker, then verify health alerts when the collector stops.

### Exercise 12 — DLP regex vs contracts

Build 10 synthetic positive and 10 negative patterns; measure precision/recall in scope. Explain why email regexes do not replace purpose/field/recipient contracts and miss quasi-identifiers.

### Exercise 13 — Synthetic canary manifest

Place a unique marker in a private synthetic note with `allowed sink=test DB` and `forbidden=mock BI/HTTP log`. Design positive traffic controls and a safe collector storing no raw content.

### Exercise 14 — PromQL

Write queries for 5-minute policy BLOCK increases, unknown destination counts, data detector findings, and dropped safe events. Test completely missing series and add heartbeat/`absent` rules.

### Exercise 15 — Alert routing

Design a severity matrix for blocked contact fields, confirmed fake cross-tenant outputs, secret-like log matches, permission drift, and telemetry outages. Assign owners, runbooks, and raw-data-free messages.

### Exercise 16 — SIEM correlation

In tests, simulate a DB GRANT, bulk query fingerprint, object export, and denied egress. Write metadata join rules by workload/resource/time and describe **what remains unproven** about actual unauthorized disclosure.

### Exercise 17 — Cloud object exposure

Simulate a public bucket policy, object versions, signed URLs post-revocation, and unknown export recipients in an isolated test bucket. Design alerts and per-copy evidence without downloading production files.

### Exercise 18 — Analytics purpose

BI may receive only day/status/count. Build a schema drift detector for raw `customerRef` in Parquet staging and final CSVs. Explain why scanning only the final report is insufficient.

### Exercise 19 — RAG/AI

Create synthetic Tenant A/B documents with canaries. Monitor retriever ACLs, prompts to a fake provider, tool calls, and final outputs. Test that prompt injection cannot bypass tool authorization.

### Exercise 20 — Deletion propagation

Delete a synthetic contact at the source and track DB/replica, cache, Kafka retry/DLQ, RAG index, and mock vendor. Present `VERIFIED_FOR_SCOPE/PARTIAL/UNKNOWN` states per sink.

### Exercise 21 — Restore exercise

Restore a snapshot containing old record version 19 against current deletion ledger version 22. Build a pre-reopen gate, test stale replay blocking, and document physical backup storage limits.

### Exercise 22 — CI/test environments

Build a mock preview environment with synthetic fixtures, logs, screenshots, and object artifacts. Monitor provenance, access, public exposure, teardown, and lifecycle without prod PII.

### Exercise 23 — Detector false positives

A large approved BI export triggers a volume rule. Tune based on approved business purpose/recipient windows; document expiring exceptions with owners without suppressing all reports.

### Exercise 24 — Sensor outages

Disable the policy event emitter or rename a metric in the sandbox. Check rule evaluation, heartbeat/`absent`, `BLOCKED` test status, downstream on-call routing, and degraded-mode risks.

### Exercise 25 — Acceptance report

Write a report covering inventoried data flows, coverage % **with clear denominators**, synthetic detector sensitivity/precision, 100-case test coverage, high findings, false-positive tunings, sensor gaps, historical copies, vendor unknowns, and owners—without claiming "zero data exposure" enterprise-wide.

### 39.1. Suggested rubric

| Criterion | Required |
|---|---|
| Scope | Sources/sinks/regions/owners complete per known inventory |
| Purpose | Contracts independently approved by data owners |
| Classification | Direct, quasi, inferred, secrets, linkable refs |
| Instrumentation | PII-safe metrics, normalized labels, metadata events |
| Prevention/detection | Pre-transfer gates + downstream monitoring |
| Testing | Positive/negative synthetic canaries, sensor-off cases |
| Correlation | Separates blocked, potential, observed, confirmed |
| Operations | Severity, routing, suppression expiry, runbooks |
| Lifecycle | Retention, backups, revocation, correction, restore |
| Vendors | Recipient contracts, regions, UNKNOWN evidence |
| Security | No raw matches in alerts, least-privileged case reviews |
| Honesty | `PASS_FOR_SCOPE`, `PARTIAL`, `UNKNOWN` claims |

### 39.2. Hard boundaries

Never access production customer records outside authorization, exfiltrate canaries to public websites, test scanners with real credentials, purge data under legal hold, or put raw incident payloads into tickets. **Data protection testing must never become a new data exposure source.**

## 40. Sensitive data exposure monitoring acceptance checklist

This checklist is organized by **authority, sensors, telemetry, alerts, lifecycle, testing, and evidence**. A checked box means verified within scope/version with an owner—never making the entire enterprise automatically compliant.

### 40.1. Inventory, classification, and purpose

- [ ] All known high-risk data assets/sinks have source, recipient, owner, and purpose.
- [ ] Raw data, pseudonyms, quasi-identifiers, inferred labels, and secrets are distinguished.
- [ ] Source classifications inherit on copy/replication rather than downgrading due to readonly/encryption.
- [ ] Field-level and row/tenant-level authorization are handled separately.
- [ ] Purpose-bound data contracts are reviewed by data owners independently of serializers.
- [ ] Monitoring coverage tracks data-flow edges, not merely metric series counts.
- [ ] UNKNOWN sources/sinks have owners, discovery, and remediation.
- [ ] New SaaS/vendors/regions/subprocessors trigger transfer reviews.
- [ ] Backups/snapshots, staging, previews, BI, AI/RAG, and mobile/download copies are considered.
- [ ] Unknown purposes/recipients have explicit deny/review behavior.
- [ ] Data maps and classification registries are versioned with review cadences.
- [ ] Small-group/linkability risks in aggregates are evaluated where needed.

### 40.2. API, DB, and message enforcement signals

- [ ] API serializers check approved fields/nested paths before egress.
- [ ] Request authorization uses verified principal/tenant/record, never untrusted input.
- [ ] GraphQL/gRPC/WebSockets/file downloads have matching policies/sensors when used.
- [ ] Exception/error outputs never echo raw PII/secrets.
- [ ] Effective DB GRANT/RLS/owner/BYPASSRLS drift is monitored.
- [ ] Read replica freshness after revocation/correction/deletion has proper version gates.
- [ ] DB monitoring does not log full SQL parameter literals/result rows by default.
- [ ] Reporting/exports use source-side projections instead of raw `SELECT *` when unneeded.
- [ ] Kafka/RabbitMQ/SQS producer/consumer ACL changes are monitored.
- [ ] Message keys, headers/attributes, and values have field/classification contracts.
- [ ] Retry/DLQ original messages are treated as sensitive if payloads remain.
- [ ] New consumers/mirrors/CDC bootstraps undergo purpose/location reviews.
- [ ] Offsets/ACKs/DeleteMessage are never interpreted as all copies erased.
- [ ] Redrives/replays check current source policies/versions and recipients.

### 40.3. Logs/APM/metrics and self-privacy

- [ ] Raw emails, customer IDs, tokens, or untrusted URLs are never used as metric labels.
- [ ] Metric labels use allowlists/enums and low-cardinality route templates.
- [ ] Structured decision events contain only codes, policies, data classes, and safe refs.
- [ ] Logs/traces/APM do not capture full sensitive bodies/headers by default.
- [ ] Error/exception reporting is checked for raw inputs, SQL literals, and stack metadata.
- [ ] Synthetic PII/secret markers are excluded from common alert annotations.
- [ ] SIEM/case storage has ACLs, retention, encryption, and limited viewer roles.
- [ ] Alert recipients (email/chat/paging/tickets) are accounted for in the data recipient map.
- [ ] Restricted evidence is never auto-copied to every on-call destination.
- [ ] Scanners do not store full matched substrings or raw files by default.
- [ ] APM/exporter subprocessor or region changes trigger reviews.
- [ ] Telemetry pipelines emit dropped/rejected/accepted/heartbeat signals.
- [ ] Sensor outages/missing series are never counted as zero findings.
- [ ] Rule evaluation, metric naming, and exporter versions have integration tests.

### 40.4. Detection, correlation, and alert response

- [ ] Detectors cover schemas/fields, identities/permissions, egress, lifecycle, and coverage gaps.
- [ ] Metadata-first detection precedes raw content scanning.
- [ ] Regex/entropy detectors use known-positive/negative fixtures and FP/FN reviews.
- [ ] Synthetic canaries contain no real identifiers/secrets.
- [ ] Canary tests include positive traffic controls; zero traffic = BLOCKED.
- [ ] DLP scanning runs only within permitted trust boundaries with proper retention.
- [ ] Alert severity weighs data class, recipient, evidence, scope, and persistence.
- [ ] Blocked attempts, potential exposures, observed transfers, and confirmed disclosures are separated.
- [ ] Correlation uses safe workload/source/time refs instead of raw customer identifiers.
- [ ] Alert dedup/grouping does not drop triage for high-risk findings.
- [ ] Suppressions/exceptions carry owners, justifications, scopes, and expiries.
- [ ] Alerts route to the right application, security, platform, and data owners.
- [ ] Runbooks cover containment, investigation, historical copies, and closure.
- [ ] Unknown copies/sensor gaps escalate with owners/deadlines.
- [ ] Breaches or global erasures are never claimed from a single regex match or metric.

### 40.5. Exports, cloud, AI, and lifecycle

- [ ] Object/bucket public ACLs, cross-account grants, regions, and versions have drift detection.
- [ ] Export contracts check approved fields plus staging/derived copies.
- [ ] Signed URL/recipient permissions are rechecked when required.
- [ ] File formats including CSV/XLSX/PDF/ZIP/Parquet/metadata are reviewed by risk.
- [ ] Outbound SaaS/vendor purposes, data classes, and recipients are approved.
- [ ] Egress monitors do not push raw payloads into common collectors.
- [ ] RAG retriever source ACLs are enforced before prompt/model invocation.
- [ ] AI tool calls verify authorization at the tool boundary.
- [ ] Embeddings, prompts, model logs, and RAG caches have copy/retention owners.
- [ ] Correction/deletion/revocation propagation has version-aware signals.
- [ ] Retention-only/legal holds separate preservation from continued processing.
- [ ] Read replicas, caches, BI/AI, and DLQ stale states are tracked.
- [ ] Restore pre-reopen gates block old deleted data from reappearing.
- [ ] Vendor ACKs are separated from verified deletion evidence.
- [ ] Per-sink states `VERIFIED_FOR_SCOPE/PARTIAL/UNKNOWN` are stored.
- [ ] Monitoring never claims backups/browser/client copies erased without evidence.

### 40.6. QA, metrics, and governance

- [ ] Synthetic multi-tenant test data and fake markers are the default.
- [ ] Tests cover authorized/unauthorized actors and current vs revoked permissions.
- [ ] Actual serialized API/queue/log outputs are tested at required boundaries.
- [ ] PromQL rules are tested against real **synthetic instrumentation** data rather than guessed names.
- [ ] Sensor-off/missing series and event drops are tested to prove blind-spot alerts.
- [ ] Known-positive/negative detectors, FP tuning, and synthetic canaries are tested.
- [ ] Source schema field additions and classification changes are tested.
- [ ] Producer roles, DB grants, new cloud regions, and vendor drift are tested.
- [ ] Retries/DLQs, source deletions, restores, RAG contexts, and external mock egress are tested.
- [ ] Destructive purges or unauthorized reads of raw production PII are never performed in tests.
- [ ] CI/log/artifact runners have provenance, ACLs, retention, and teardown.
- [ ] Coverage denominators follow inventoried data-flow edges with clear owners.
- [ ] SLIs/SLOs cover telemetry health, false positives, response, and unknown copies.
- [ ] Findings are reported by severity/risk rather than overall pass percentage alone.
- [ ] `PASS_FOR_TESTED_SCOPE` states environment, identities, versions, timestamps, and methods.
- [ ] `PARTIAL/UNKNOWN` items are explicitly stated, never colored green.
- [ ] Root-cause fixes and historical copy cleanups are tracked separately.
- [ ] Monitoring policies/alert rules are reviewed when data flows and purposes change.
- [ ] Specialist QA, security/privacy/legal, and contract reviews run at appropriate cycles.

**Key takeaway:** *Sensitive data exposure monitoring* is not just "finding emails with regex" or "counting alerts." A trustworthy program must know **what data, under what permissions, for which purpose, to which recipient, where, when, and what copies persist**. Combine **classification and purpose contracts, source-side minimization, policy enforcement, metadata-first detectors, low-cardinality telemetry, correlation, synthetic canaries, sensor-health checks, alert triage, and incident remediation**. Monitoring must never expose data itself via **metric labels, traces, logs, alert bodies, tickets, or test artifacts**. A blocked action, an overly broad `SELECT` grant, an observed transfer, and a confirmed disclosure are **distinct states**. When evidence is missing for brokers, backups, AI/providers, or downloaded files, report **PARTIAL/UNKNOWN** with owners and verified scope rather than declaring safety or absolute erasure.
