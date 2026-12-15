# Data flow evidence: collecting and verifying evidence of data flows

**Data flow evidence** is a verifiable body of evidence proving where data actually originates, which components it traverses, which trust boundaries it crosses, how it is processed or transformed, and which destinations it reaches. Evidence can come from architectural designs, deployment configurations, logs, traces, events, schemas, permission checks, network telemetry, controlled tests, and operational records.

A data flow diagram shows the intended architecture. It does not prove the running system matches the diagram. A single log entry may show a request reached a service, yet fail to prove which data was read, whether it was sent to another system, or whether it was written to a temporary file. Security assessments therefore require correlating multiple evidence sources against the same activity, asset, timestamp, and deployed version.

In attack surface management, data flow evidence helps pinpoint where sensitive data is collected, copied, transformed, stored, shared, and deleted. It supports verifying trust boundaries, access controls, encryption, logging, retention, data residency, third-party integrations, and data paths during incidents. The goal is to build a traceable, verifiable picture sufficient to assess risk, prioritize controls, and investigate incidents without over-collecting personal data or secrets.

## Where Does Data Flow Evidence Live in the Architecture?

Data flows can traverse browser/mobile clients, API gateways, application services, message brokers, workers, databases, object storage, analytics platforms, SaaS tools, and external partners. Each time data crosses a component, protocol, service account, or trust boundary, it can emit necessary evidence.

~~~mermaid
flowchart LR
    SRC[Source<br/>User / Device / Partner] --> EDGE[Ingress<br/>DNS / WAF / API Gateway]
    EDGE --> APP[Application service]
    APP --> BUS[Queue / Event bus]
    APP --> DB[(Database)]
    BUS --> WORKER[Background worker]
    WORKER --> STORE[(Object storage)]
    WORKER --> EXT[External processor]
    APP --> OBS[Logs / Metrics / Traces]
    BUS --> OBS
    DB --> AUDIT[Audit evidence]
    STORE --> AUDIT
    EXT --> RECEIPT[Partner receipt / callback]
    RECEIPT --> AUDIT
    OBS --> CORR[Evidence correlation]
    AUDIT --> CORR
    CORR --> REVIEW[Flow verification]
~~~

This diagram shows evidence sources that can be correlated. Not every system has full telemetry at every hop. When a hop lacks logs or traces, explicitly document the observation gap rather than assuming data did not pass through it.

### Questions Evidence Must Answer

- Where was the data created or collected?
- Which principal or system initiated the activity?
- What category of data is it, and how sensitive is it?
- Which components read, wrote, transformed, copied, or transmitted the data?
- Which protocols, endpoints, queues, topics, buckets, or databases were used?
- Which trust boundaries or network zones did the data cross?
- Which identity performed the operation, and what permissions applied?
- How was the data encrypted in transit and at rest?
- Which processors, vendors, or regions received the data?
- How long do copies, caches, logs, backups, and temporary files persist?
- What evidence confirms the operation succeeded or failed?
- What telemetry gaps leave conclusions uncertain?

## Distinguishing Diagrams, Declarations, and Runtime Evidence

Different artifacts about data flows serve distinct purposes. Do not treat every descriptive document as runtime proof.

| Information Type | What It Tells You | Limitations |
|---|---|---|
| Data flow diagram | Intended components, flows, and trust boundaries | May be outdated or diverge from runtime |
| Architecture decision/design | Rationale and chosen control design | Does not prove deployed configuration |
| API/schema contract | Supported payload structures, endpoints, and fields | Does not show all actual data passed |
| IaC/configuration | Desired state of resources and connections | May differ from actual state or runtime behavior |
| Runtime logs | Events recorded by components | May be incomplete, filtered, clock-skewed, or tampered |
| Distributed traces | Span relationships within a request | Do not always capture payloads or every async hop |
| Network telemetry | Connections, addresses, ports, bytes, and timing | Usually does not prove exact payload contents |
| Database audits | Database access or mutation activity | Does not cover data before or after the database |
| Test evidence | Behavior observed under a test case | Applies only to tested scope, time, and conditions |
| Partner receipts | External system confirming receipt or processing | Must verify identity, integrity, and receipt semantics |

Sound conclusions combine multiple layers: designs define intended flows, configurations define permitted endpoints, telemetry shows actual activity, and tests verify behavior under concrete conditions.

## Scoping and Classifying Data

Before gathering evidence, define the data types and boundaries under review. You cannot pick the right telemetry without knowing which data to track and which security questions to answer.

### Data Classification

Common data categories:

- Personal identifiers, contact details, and account information.
- Authentication credentials, tokens, session identifiers, and secret keys.
- Financial, payment, and transaction data.
- Health data or regulated sensitive data.
- Business content, internal documents, and intellectual property.
- Telemetry, logs, traces, crash dumps, and support bundles.
- Metadata such as tenant IDs, device IDs, IPs, locations, or usage patterns.
- Derived data, aggregates, embeddings, features, and copies.

Metadata can also be sensitive. A trace lacking a payload can still expose tenants, users, internal endpoints, resource names, or operational patterns. Classification must consider data-linking potential and inference risks.

### Mapping the Lifecycle

For each data type, document:

1. Collection: where and why it is collected.
2. Ingress: receiving endpoints, protocols, and identities.
3. Processing: services, workers, rules, or models processing it.
4. Transformation: masking, tokenization, aggregation, enrichment, or format conversion.
5. Storage: databases, object stores, caches, indexes, and backups.
6. Sharing: APIs, queues, exports, vendors, and analytics destinations.
7. Retention: active and archive retention windows.
8. Deletion: deletion, tombstones, crypto-erasure, or backup expiration.

A single flow can have multiple branches and copies. Evidence must trace error branches, retries, dead-letter queues, caches, logs, and exports—not only the primary success path.

## Data Flow Inventory and Flow Identifiers

Every flow should hold a stable identifier linking diagrams, telemetry, tests, risks, and owners. Avoid using a generic service name as the sole identifier when a service handles multiple distinct flows.

A flow record should include:

| Field | Contents |
|---|---|
| Flow ID | Stable identifier for the flow |
| Flow name | Human-readable business name |
| Owner | Accountable team |
| Source | User, device, service, database, or partner |
| Entry point | API, topic, upload, webhook, scheduled job |
| Data classes | Data types and sensitivity levels |
| Processing components | Services, workers, libraries, models, and platforms |
| Transformations | Masking, encryption, aggregation, tokenization |
| Destinations | Databases, buckets, queues, SaaS, partners, or regions |
| Trust boundaries | Zones, accounts, tenants, networks, and organizations |
| Identity and policy | Principals, permissions, purpose, and approvals |
| Protocol | HTTPS, gRPC, database protocols, queues, or file transfers |
| Protections | TLS, encryption at rest, key ownership, and integrity |
| Retention/deletion | TTLs, archives, backups, and deletion evidence |
| Evidence sources | Logs, traces, audit events, config snapshots, and tests |
| Version | Schema, service release, deployment, and policy versions |
| Review | Last verified, next review, and change triggers |

Include the Flow ID in trace/event metadata where appropriate. When IDs cannot be attached directly, maintain versioned mappings across routes, topics, schemas, resources, and flows. Mappings must be time-bounded so telemetry from old releases is not misattributed to new flows.

## Collecting Evidence at Each Hop

### Source and Ingress

Evidence at source/ingress may include:

- API gateway/WAF access events.
- Authentication events and identity provider audits.
- Request ID, route, method, client application, and timestamp.
- Schema version, content type, payload size, and validation outcome.
- Upload metadata, file digests, and malware scan results.
- Webhook sender identity, signature verification, and replay checks.

Never log full request bodies merely to prove a flow occurred. Prefer metadata, field classifications, payload digests where appropriate, and validation outcomes. If sample payloads must be retained for investigation, require approval, masking, restricted access, and short retention.

### Application Services and Transformations

Service evidence should show:

- Component/build version and deployment environment.
- Flow ID, operation name, and correlation ID.
- Input/output schema versions.
- Applied transformations, such as redaction or tokenization.
- Authorization decision references and policy versions.
- Logical destination IDs or resource references.
- Outcomes, error classes, and retry states.

Never log raw secrets or verbatim personal data. To prove masking works, use synthetic test fixtures, assertions, policy outputs, and test artifact checksums instead of storing real payloads.

### Queues and Asynchronous Processing

Queues break direct request-response links. Evidence must connect producers, messages, and consumers:

- Producer service identity and publish event ID.
- Topic/queue, schema version, and message key.
- Message ID, correlation ID, and causation ID.
- Publish, receive, retry, and completion timestamps.
- Consumer identity, worker version, and outcome.
- Dead-letter reasons and replay references.

Do not use a single message ID in place of a business correlation ID. One event can spawn multiple messages, or one message may be processed repeatedly. Record retry/attempt counts to spot duplicates and ensure evidence does not claim "processed once" when multiple attempts occurred.

### Databases and Storage

Evidence sources:

- Database audit logs, query/statement events, or access events.
- Resource IDs, table/collection/bucket references, and operation types.
- Principal/service identities, transaction IDs, and timestamps.
- Encryption/key references, regions, and storage classes.
- Object versions, retention locks, or deletion markers.
- Backup/restore events and lifecycle policies.

Not all database audits log row-level detail. Know precisely whether the database engine logs queries, principals, or individual rows; never infer that absence of an event proves absence of access.

### External Processors and Partners

When data crosses organizational boundaries, collect evidence covering:

- Approved partner and legal/service purpose.
- Endpoint, region, account, or processor identity.
- TLS peer/certificate identity or API authentication mechanism.
- Payload schema, data classes, and pre-send transformations.
- Request/reference IDs and receipts/callbacks.
- Retries, timeouts, delivery status, and deletion/return evidence.
- Applicable contracts, data processing agreements, and retention terms.

An HTTP 2xx indicates only that an endpoint returned a protocol-level success response. It does not prove the processor stored, deleted, or processed data as requested. Distinguish transport acknowledgments, business acknowledgments, and completion proofs.

## Correlation: Linking Multiple Evidence Sources

A single operation can emit dozens of events across services. Reconstructing the flow requires a consistent correlation strategy.

### Common Identifiers

- **Trace ID:** links spans within a distributed trace.
- **Span ID:** identifies one unit of work inside a trace.
- **Request ID:** identifies a request at a specific boundary.
- **Correlation ID:** links a business activity across multiple requests or systems.
- **Causation ID:** identifies which event/message triggered the current event/message.
- **Message ID:** identifies a specific message.
- **Job ID:** identifies a background job.
- **Transaction ID:** links mutations inside a transaction or workflow.
- **Flow ID:** identifies the business data flow under evaluation.

Do not collapse all of these into one field. A Trace ID may change when work forks into a new workflow; a business Correlation ID can span multiple traces. Message IDs identify messages, whereas Causation IDs express causal links.

### Example Trace and Event

~~~json
{
  "timestamp": "2026-11-28T13:20:45.120Z",
  "event_name": "data.export.completed",
  "flow_id": "customer-report-export",
  "flow_version": "3",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "correlation_id": "report-job-83912",
  "job_id": "job-83912",
  "actor_ref": "user-ref-184",
  "tenant_ref": "tenant-ref-27",
  "source": "reporting-api",
  "destination": "private-export-store",
  "data_class": ["business-confidential", "personal-data"],
  "schema_version": "5",
  "record_count": 120,
  "authorization_policy": "report-export-v7",
  "result": "success"
}
~~~

This is illustrative metadata. Actor and tenant references must be protected internal identifiers; if logs are forwarded to broader audiences, pseudonymize or restrict linkability. Never include access tokens, emails, usernames, file contents, or sensitive data in events.

## Distributed Tracing and Visibility Limits

Distributed tracing tracks requests across services. OpenTelemetry is a common standard and toolkit for generating, propagating, and collecting traces, metrics, and logs.

A trace can show:

- Which service called which service.
- Span start/end times and latency.
- Status/errors and operation names.
- Attributes such as route, peer service, and messaging system.
- Parent-child relationships or links between spans.

Traces rarely constitute complete proof of data flow payloads. Sampling may drop requests; instrumentation may be missing in a service; async jobs may use span links instead of parent-child spans; spans may close before downstream processing finishes. Document sampling rates, instrumentation coverage, and collector drops.

Never enable payload capture by default in tracing. Payloads can hold credentials, personal data, payment data, or trade secrets. When content debugging is necessary, use synthetic data or approved capture mechanisms with masking, access controls, and strict expirations.

### Propagation Across Messages and Async Boundaries

When publishing messages, producers may propagate trace context in message headers. Consumers continue the trace or start a new trace linked to the prior context. If headers originate from clients or partners, never trust them as identity or authorization claims; trace context serves correlation only and can be spoofed.

Trace propagation requires:

- Validating header formats and capping header sizes.
- Never letting trace metadata substitute for actor identity.
- Keeping sensitive data out of baggage.
- Using span links when processing is not simple parent-child.
- Recording message IDs and causation IDs to reconcile with queue audits.
- Preserving trace context across retries while giving each attempt its own identity.

## Network Evidence and Verifying Trust Boundaries

Network telemetry shows sources/destinations, protocols, ports, byte counts, connection timestamps, DNS resolutions, and firewall decisions. It helps verify whether data traversed unexpected network zones or endpoints.

Evidence sources:

- Firewall/security group rules and change events.
- VPC/VNet flow logs or network flow telemetry.
- DNS query/response logs.
- Proxy, service mesh, and egress gateway logs.
- TLS handshake/certificate metadata.
- API gateway, WAF, and load balancer logs.
- Scoped, approved packet captures when strictly necessary.

Network flows alone do not prove what data a payload contained. A TLS connection to a known host does not reveal which exact fields were transmitted. Verifying data classes requires combining application-level events, schemas/contracts, and test evidence. Packet captures can contain personal data or credentials; strictly control access, cap retention, and delete per policy.

### Trust Boundary Evidence

For every boundary, verify:

- Components on both sides and their owners.
- Identities used to authenticate peers.
- Authorization mechanisms and policy versions.
- Protocols and encryption.
- Network routes, firewall/egress rules, and DNS destinations.
- Data classes permitted to cross.
- Logging/auditing on both sides.
- Exceptions, failovers, and fallback paths.

Boundaries may be Internet-to-service, browser-to-API, tenant-to-tenant, application-to-database, cloud account-to-account, internal-to-vendor, or production-to-analytics. Boundaries are not solely network perimeters; identity, tenant, process, data classification, and administrative ownership also form trust boundaries.

## Evidence of Transformations and Data Lineage

Data can change as it traverses a pipeline. Without recording transformations, assessors may mistake masked data for raw data or fail to see that an aggregate remains re-identifiable.

Common transformations:

- Validation and normalization.
- Encryption/decryption.
- Tokenization and pseudonymization.
- Masking/redaction.
- Aggregation and filtering.
- Enrichment or joining with other datasets.
- Compression, serialization, and format conversion.
- Feature extraction, embeddings, and model inference.
- Deduplication and retention/deletion.

Evidence should record transformation type, component/version, input/output schemas, policies, key references where applicable, and test results. Never log key material or plaintext secrets.

### Data Lineage

Data lineage links datasets or records to their sources, transformations, jobs, and destinations. It is essential for locating affected copies during incidents, schema changes, or deletion requests.

A lineage record should include:

- Source dataset/table/topic and version.
- Job/pipeline ID and code/config version.
- Input snapshot or watermark.
- Transformation steps and versions.
- Output dataset/object and digest/reference.
- Processing timestamp and region.
- Data classification and owner.
- Downstream consumers or sharing destinations.
- Retention/deletion dependencies.

For streaming data, lineage may track windows, partitions, or offsets rather than discrete files. For aggregated data, record sources and transformation logic to assess re-identification risk.

## Integrity, Authenticity, and Chain of Custody

Evidence is useful only when assessors can trust that it came from an identified source, remained unaltered, and was collected within proper scope.

Properties to evaluate:

- **Authenticity:** identifying the system or identity that emitted the evidence.
- **Integrity:** detecting modification, deletion, or replacement of evidence.
- **Time integrity:** synchronized timestamps with understood skew bounds.
- **Completeness:** knowing which sources were collected, which are missing, and how sampling behaves.
- **Provenance:** recording how evidence was generated, transferred, and stored.
- **Chain of custody:** recording who collected, accessed, exported, transferred, and analyzed evidence.
- **Scope:** tying evidence to specific flows, assets, environments, and versions.

### Protecting Evidence

- Use log stores with append-only writes or appropriate tamper-resistance.
- Separate duties across log generation, pipeline administration, and log deletion/retention.
- Synchronize clocks from managed time sources; record timezones and known clock skew.
- Protect logs with encryption and access controls.
- Record collector versions, configurations, and ingestion status.
- Use checksums or signed manifests for exported evidence packages.
- Audit who accesses or alters evidence.
- Enforce retention and legal holds per policy.
- Test restores and evidence retrieval periodically.

File hashes detect tampering only if reference digests are protected. If an attacker can alter both the file and the digest in the same writable store, a bare checksum does not guarantee authenticity. Require signatures, immutable storage, or appropriate trust anchors.

### Chain of Custody for an Evidence Package

An evidence package may contain:

1. A manifest listing Flow ID, scope, timeframe, assets, and collection objectives.
2. An inventory of files/events with source, collector, query, and timestamp.
3. Digests for every artifact and the manifest itself.
4. Signature or issuing identity of the package.
5. Access/transfer logs and recipients.
6. Notes on redactions, sampling, missing sources, and limitations.
7. Retention date and handling classification.

Exclude unnecessary data from evidence packages. If sharing with vendors or teams lacking access to original data, create redacted packages and retain originals inside controlled evidence storage.

## Privacy-Aware Evidence Collection

Collecting more logs does not automatically yield better evidence. Logs and traces can become secondary stores of sensitive data with broader access permissions than operational databases.

Principles:

- Collect metadata sufficient to answer investigative questions; never store payloads by default.
- Pseudonymize actor/customer references when direct identities are unneeded.
- Redact authorization headers, cookies, tokens, passwords, keys, and secrets.
- Bound attribute cardinality to avoid unintentionally creating personal identifiers.
- Avoid logging file contents, sensitive query parameters, or SQL literals unless needed.
- Separate operational evidence from business content.
- Apply access controls, encryption, retention, and deletion to telemetry.
- Document purpose and legal basis when collecting regulated data.
- Use synthetic data for testing and demonstrations.

Pseudonymization is not anonymization. If a reference can be linked back to an individual via a mapping table or auxiliary data, protect it as identifiable data.

## Schemas, Versioning, and Evidence Quality

Evidence loses value when fields are renamed, schemas change, collectors upgrade, or timestamp formats diverge. Manage telemetry schemas as versioned interfaces.

Useful metadata fields:

- Event name and schema version.
- Flow ID and flow version.
- Service name, service version, and deployment ID.
- Environment, region, and account/project reference.
- Event timestamp and ingestion timestamp.
- Trace/request/correlation/message/job IDs.
- Data classes and transformation labels.
- Logical source/destination references.
- Policy version and decision reference.
- Result/error class and retry attempt.

### Event Time vs. Ingestion Time

Event time is when the event occurred at the emitter; ingestion time is when the collector received it. They can diverge due to queues, retries, buffering, clock skew, or network outages. When building timelines, preserve both and cite the clock source.

Never sort all events strictly by ingestion time to infer causality. Use causation IDs, transaction/job IDs, sequences/offsets, and trace links where available. When clock skew is uncertain, report estimated intervals rather than definitive ordering.

### Evidence Quality Checks

- Valid schemas and supported versions.
- Required fields present.
- Valid timestamps with explicit timezones.
- Consistent ID formats and scopes.
- Verified source identities.
- Duplicates and retries distinguished from initial executions.
- Sampling, drops, and ingestion lag measured.
- Collector health and pipeline errors monitored.
- Redaction applied before persistence.
- Data retention and access policies active.

A green dashboard does not prove evidence completeness. Verify coverage per service, flow, trust boundary, and data type.

## Reconstructing Timelines and Verifying a Data Flow

During investigations, connect evidence into an explainable chain of events—for example, a user downloads a report, the API creates a job, a worker queries the database, generates a file, and writes to object storage.

Procedure:

1. Select Flow ID, asset, actor reference, and timeframe.
2. Locate the initial ingress event and request/correlation ID.
3. Retrieve application service traces/spans and downstream calls.
4. Link queue messages via message ID, causation ID, and job ID.
5. Reconcile database audits via query/transaction references.
6. Reconcile storage events via object versions/digests.
7. Check external calls or partner receipts if present.
8. Cross-check policy versions, identities, approvals, and destinations.
9. Document missing events, sampling, timestamp uncertainty, and conclusion limits.
10. Record the timeline, evidence references, and conclusions in a controlled case.

### Distinguishing Observation from Inference

| Statement | Conclusion Type |
|---|---|
| API gateway logged request ID X at 10:03 | Direct observation from gateway event |
| Trace shows service A called worker B | Observation within instrumentation coverage |
| Database audit shows principal P read table T | Observation per database auditing capabilities |
| No event exists in system C | Insufficient to conclude C did not receive data |
| Partner returned HTTP 202 | Transport/API acknowledgment; does not prove processing completed |
| Object storage logged object version V with digest D | Evidence object was stored; does not prove all copies were deleted |
| Multiple events share a correlation ID | ID-based linkage; assess emitter authenticity and spoofing risk |

State confidence levels and sources for every conclusion. Avoid claiming "proven" when telemetry supports only a hypothesis.

## Example: Verifying Personal Data Sent to Analytics

An application ingests customer data via an API, stores profiles in a database, and emits events to an analytics pipeline. Design policy requires the pipeline to receive only pseudonymized customer references and aggregated attributes. Assessors must verify raw personal data is not accidentally published to the analytics topic.

Evidence to collect:

- API schemas and ingress events showing accepted field types.
- Service release/configs showing active transformation versions.
- Test evidence confirming direct identifiers are stripped or pseudonymized.
- Producer event metadata and schema versions.
- Broker ACLs, topic configurations, and publish audits.
- Consumer identities and deployed consumer versions.
- Data lineage from topic to analytics datasets.
- Storage policies, regions, retention, and downstream sharing.
- Synthetic sample events verifying payload shapes.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant API as Customer API
    participant DB as Customer DB
    participant T as Transform service
    participant Q as Analytics topic
    participant A as Analytics consumer
    U->>API: Submit customer data
    API->>DB: Store authorized fields
    API->>T: Request analytics event
    T->>T: Validate schema and pseudonymize
    T->>Q: Publish minimized event
    Q->>A: Deliver event
    A->>A: Validate schema and retention
~~~

Draw conclusions only when evidence across producer, broker, and consumer aligns. Having tests showing transformations work without runtime publish evidence cannot prove every runtime event went through transformation. If a topic allows multiple producers, check ACLs and producer identities for all emitters.

## Example: Investigating Data Sent to an Unexpected Endpoint

A network alert indicates a reporting service opened a TLS connection to a new domain. Investigators must determine whether the connection carried business data or only health checks/telemetry.

Steps:

1. Preserve network events, DNS resolutions, source workload, destination IP/domain, port, and timestamps.
2. Identify workload version, service identity, process/container, and recent deployment changes.
3. Locate matching application traces/logs via time windows, trace IDs, or request references.
4. Inspect egress proxy/service mesh logs and TLS peer identities.
5. Cross-check code/config changes, feature flags, and new dependencies.
6. Determine request type, schema, data class, and destination purpose.
7. Check partner allowlists, contracts, and approvals.
8. If unauthorized data transmission is indicated, restrict egress per incident procedures and preserve evidence.
9. Identify sent, retried, or destination-persisted copies.
10. Document what was verified and where telemetry gaps remain.

Network flows confirm only connectivity. Determining payload contents requires application-level evidence or controlled testing. Never decrypt or capture production payloads ad hoc merely to clarify an alert; require scope, authorization, and data protection safeguards.

## Designing a Data Flow Evidence Inventory

The inventory must connect flows, evidence sources, owners, collectors, and confidence levels. Each record can represent one evidence source for one flow.

| Field | Contents |
|---|---|
| Flow ID | Data flow identifier |
| Evidence ID | Evidence source/record identifier |
| Flow owner | Accountable team |
| Source/destination | Component or logical resource |
| Data class | Associated data classification |
| Trust boundary | Boundary observed |
| Evidence type | Log, trace, audit, network, config, test, or receipt |
| Evidence source | Emitting system and resource ID |
| Collector | Agent/pipeline and version |
| Correlation keys | Trace, request, message, job, transaction, and flow IDs |
| Schema version | Schema and field mapping |
| Time coverage | Event time, ingestion time, and retention span |
| Sampling/coverage | Sampling rate, drops, and blind spots |
| Integrity/authenticity | Signatures, digests, immutable storage, or source identity |
| Privacy controls | Redaction, pseudonymization, access, and retention |
| Evidence location | Reference to controlled evidence store |
| Verification result | Pass, fail, partial, or unknown |
| Limitations | Gaps and assumptions |
| Review | Owner, last verified, and review date |

Never store full payloads inside the inventory. Store references to controlled evidence stores and enforce access aligned with data classification. For evidence containing personal data, document retention and handling policies.

## Data Flow Evidence Discovery and Assessment Process

### 1. Define the Flow and Questions to Prove

Select the flow, data class, assets, sources, destinations, and trust boundaries. State what needs verification: whether data is transmitted, whether transformations execute, which permissions apply, or whether retention is enforced.

### 2. Build the Data Flow Inventory

List ingress points, services, queues, workers, databases, storage, analytics, partners, caches, backups, and logs. Assign Flow IDs, owners, schema versions, and environments.

### 3. Identify Evidence Sources at Each Hop

Select application logs, distributed traces, database audits, network telemetry, cloud audits, message metadata, storage events, partner receipts, and test evidence. Record coverage and limitations for each source.

### 4. Design Correlation

Specify trace, request, correlation, causation, message, job, and transaction IDs. Verify propagation across sync/async boundaries and never treat trace metadata as identity or authorization claims.

### 5. Enforce Integrity, Privacy, and Retention

Verify source identities, timestamps, immutable storage, digests/signatures, redaction, access controls, retention, and chain of custody. Strip unnecessary sensitive payloads.

### 6. Collect and Build Timelines

Gather evidence within defined scope and time windows. Reconcile events across sources, preserve both event time and ingestion time, and identify retries, duplicates, and missing telemetry.

### 7. Verify Conclusions

Compare design against runtime; verify actual destinations, identities, policies, and transformations. Distinguish observation, inference, and unknown; never infer "did not happen" solely from missing logs.

### 8. Document, Prioritize, and Maintain

Record evidence references, flow versions, owners, outcomes, limitations, risks, and remediations. Update whenever schemas, services, destinations, collectors, policies, partners, or retention rules change.

## Prioritizing Risks from Missing or Faulty Evidence

Missing evidence does not automatically prove a breach, yet creates blind spots impairing detection and verification. Prioritize based on data sensitivity, boundaries, privileges, destinations, and investigative impact.

| Priority | Indicators | Action |
|---|---|---|
| Critical | Evidence of sensitive data reaching unapproved destinations or log/audit tampering during an incident | Trigger incident response, scope-contain the flow, and preserve evidence |
| High | Critical flows lacking trust-boundary evidence, unverified external sharing, or unclear producer identity | Add audit/egress controls, verify destinations, and review access |
| Medium | Missing correlation at async hops, unclear schemas/versions, or unproven retention | Add metadata, lineage, and verification tests |
| Low | Missing evidence for low-sensitivity metadata or internal flows with compensating controls | Schedule coverage improvements and assign owners |

Additional factors:

- Is the data sensitive or legally regulated?
- Does the flow leave the organization, tenant, region, or account?
- Is it reachable from the Internet or broad-privilege service identities?
- Do copies exist in logs, caches, queues, exports, or backups?
- Can evidence be altered by the same identity that operates the system?
- Can timelines be reconstructed after sampling or retention expiry?
- Can conclusions be independently corroborated from both source and destination?

## Testing and Post-Remediation Verification

Tests must confirm evidence truly covers the flow without leaking data:

- Every critical flow has a Flow ID, owner, source, destination, and data class.
- Every trust boundary has at least one appropriate evidence source.
- Sync requests and async jobs link via correlation/causation metadata.
- Event schemas are versioned with required fields.
- Event time and ingestion time are stored separately.
- Retries and duplicates are distinguishable from initial successful runs.
- Sampling, drops, and collector failures emit coverage-gap signals.
- Actor, tenant, and resource references are protected/pseudonymized appropriately.
- Tokens, passwords, keys, and sensitive payloads do not appear in default logs.
- Transformations are verified with synthetic test fixtures.
- External destinations have verified identity, purpose, and receipts.
- Evidence packages use approved digests/signatures or integrity mechanisms.
- Access rights, retention, deletion, and legal holds are verified.
- Timelines distinguish observation, inference, and unknown.
- Evidence packages remain retrievable by authorized personnel after restores.

Use synthetic data, test environments, and approved destinations. Never generate traffic with real customer data or out-of-scope production packet captures. When testing retention/deletion, use identifiable test records and trace them across copies.

## Maintaining Evidence Through the Lifecycle

Data flow evidence can go stale when systems change topology, schemas, service owners, vendors, regions, or collectors. Trigger reviews when:

- Adding or removing APIs, services, queues, topics, databases, buckets, or partners.
- Changing data classes, schemas, transformations, or masking policies.
- Changing authentication, authorization, service identities, or trust boundaries.
- Changing network routes, egress, DNS, TLS, or regions.
- Changing distributed tracing, logging pipelines, sampling, or collectors.
- Changing message brokers, retries, dead-letter queues, or workers.
- Changing backups, archives, retention, deletion, or exports.
- Changing vendors, subprocessors, contracts, or processing purposes.
- Detecting missing telemetry, log tampering, or data exfiltration.
- Executing incident response, migrations, or disaster recovery.

Set review cadence by risk and change rate. Flows leaving the organization, carrying sensitive data, or using privileged access require more frequent reviews. Event-driven reviews should trigger on changes to destinations, schemas, IAM, egress, or retention.

Useful metrics:

- Percentage of critical flows with up-to-date owners and inventories.
- Percentage of trust boundaries covered by an evidence source.
- Percentage of flows with correlation coverage across async hops.
- Time to detect collector failures or missing events.
- Percentage of events with valid schemas/versions.
- Percentage of evidence packages with integrity verification.
- Number of flows with unverified destinations.
- Number of findings on telemetry redaction, retention, or access control.
- Time to reconstruct a timeline from ingress to destination.
- Percentage of flows re-verified after architectural changes.

Do not optimize coverage by enabling blanket payload logging. Aim for proportional, verifiable evidence aligned with risk.

## Common Misconceptions

- **Having a data flow diagram is enough.** Diagrams describe intent; config and runtime evidence are needed for verification.
- **No logs means no data passed through.** Sampling, collector failures, retention expiry, or missing instrumentation may hide it.
- **Traces prove payload contents.** Traces generally prove span relationships and timing, not data contents.
- **Network flows reveal exact data.** Network telemetry usually reveals connection metadata; application evidence is needed for payload semantics.
- **HTTP 2xx proves a partner finished processing.** Distinguish transport responses from business acknowledgments.
- **Correlation IDs are trusted identities.** IDs serve linkage only and can be forged if accepted from untrusted sources.
- **Hashes prove evidence was never tampered with.** Digests help only when reference values themselves are protected.
- **Pseudonymization is anonymization.** Data can still be re-linked to individuals.
- **More detailed logs are always better.** Payload logging creates an extra sensitive data store.
- **One trace covers an entire async workflow.** Queues, retries, and jobs may start new traces or get sampled out.
- **Evidence collected once lasts forever.** Schema, deployment, destination, or policy changes can invalidate old evidence.
- **A signed evidence package guarantees claims are true.** Signatures prove issuer and integrity under a trust model, not that claims fully reflect reality.

## Self-Check

1. How does data flow evidence differ from a data flow diagram?
2. Why must design, configuration, runtime telemetry, and test evidence be correlated?
3. Distinguish Trace ID, Correlation ID, Message ID, Causation ID, and Job ID.
4. What can distributed traces prove and fail to prove about payloads?
5. Why should event time and ingestion time be stored separately?
6. What evidence helps verify data passing through an external processor?
7. How do you protect evidence integrity and chain of custody?
8. Why can pseudonymized telemetry still be sensitive data?
9. When an event is missing at a hop, how should conclusion limits be stated?
10. Which changes should trigger a re-review of data flow evidence?

## Conclusion

Data flow evidence provides a verifiable basis for understanding where data travels from source to destination, and across which services, queues, storage, and trust boundaries. Reliable evidence requires clear flow scopes, identities, correlation, schema/version tracking, timestamps, provenance, integrity, privacy controls, and explicit coverage limits. Combining design diagrams, effective configurations, application logs, distributed traces, network/database audits, partner receipts, and test evidence enables both flow verification and timeline reconstruction during investigations. Selective collection, telemetry protection, and separating observation from inference keep evidence valuable without creating another data leakage surface.
