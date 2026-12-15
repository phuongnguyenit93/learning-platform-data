# Sensitive data flow

## Learning Objectives

After this lesson, you will be able to:

- Identify sensitive data and classify it by impact if exposed, modified, lost, or misused.
- Map data flows from collection through processing, transmission, storage, sharing, retention, and deletion.
- Identify data owners, processors, consumers, service identities, and receiving parties.
- Draw data flow diagrams (DFDs), marking trust boundaries, data stores, processes, channels, and external entities.
- Distinguish data in transit, data at rest, and data in use, and select appropriate protections.
- Control access permissions, purpose of use, tenant boundaries, and sharing scope.
- Minimize data collection and apply anonymization, masking, tokenization, and pseudonymization as needed.
- Protect data across APIs, queues, logs, telemetry, caches, backups, analytics, and third-party integrations.
- Assess risks when data crosses regions, cloud accounts, environments, or external vendors.
- Detect new, unapproved, or leakage-prone data flows.
- Design retention, deletion, incident response, and scoped data flow testing.

## 1. What Is a Sensitive Data Flow?

A **sensitive data flow** describes how data with a sensitivity classification is collected, processed, transmitted, stored, shared, copied, retained, and deleted across people, applications, services, devices, platforms, and organizations.

Sensitive data can include:
- Personally identifiable information: names, addresses, emails, phone numbers, identifiers.
- Financial data: account numbers, transactions, payment details, invoices.
- Authentication credentials: passwords, tokens, session identifiers, API keys, and private keys.
- Health data, biometric data, or special categories protected under applicable regulations.
- HR data, contracts, customer records, and internal business documents.
- Trade secrets, source code, designs, models, and unpublished documents.
- Location, behavioral, usage history, and telemetry data linkable to individuals.
- Sensitive metadata such as tenant IDs, account IDs, topology, hostnames, or relationships.

A **data flow** is not just a request traveling from frontend to backend. It also encompasses copies in caches, queues, logs, analytics, exports, backups, crash dumps, support bundles, and third-party services.

## 2. Why Do Sensitive Data Flows Belong to the Attack Surface?

An application may implement authentication and encryption yet still expose data if it sends data to the wrong consumer, retains it too long, writes it into logs, or passes it across uncontrolled trust boundaries.

Common risks:
- Collecting more data than the business purpose requires.
- Sending data to unapproved services, tenants, or regions.
- APIs returning sensitive fields that the caller does not need.
- Queues or event streams allowing inappropriate consumers to read payloads.
- Logs, traces, metrics, or crash dumps containing tokens and PII.
- Production data copied to test environments or developer workstations.
- Backups and snapshots carrying broader permissions than the primary data store.
- Third-party processors receiving data outside contract or policy scope.
- Encryption enabled but paired with weak key management or access control.
- Data persisting in caches, replicas, or backups after a deletion request.
- Compromised service accounts able to read massive volumes of data.
- Data transformations stripping classification or lineage metadata.

### 2.1. Core Questions

For every flow, answer:
- What data is moving?
- Who creates, owns, and uses the data?
- Where does the data travel from and to?
- What is the purpose and legal/business basis for using it?
- Which trust boundaries does the data cross?
- Who can read, modify, export, or share it?
- How is the data protected in transit and at rest?
- Where are copies created and how long are they kept?
- How are anomalous accesses or data transfers detected?
- How are deletion requests or leakage incidents handled?

## 3. Data Classification and Sensitivity Levels

Classification is the foundation for selecting controls. Organizations must apply their official taxonomy and policies; the table below is a reference model.

| Level | Examples | Control Direction |
|---|---|---|
| Public | Content approved for public release | Integrity, publication approval |
| Internal | Internal operational documentation | Authenticated access, controlled sharing |
| Confidential | Customer records, internal financial data | Need-to-know, encryption, audit |
| Restricted | Credentials, private keys, highly sensitive regulated data | Strong identity, narrow scope, strong audit, controlled handling |

### 3.1. Impact-Based Classification

Assess the consequences if the data is:
- Disclosed to unauthorized parties.
- Modified or forged.
- Unavailable when needed.
- Linked with other datasets to re-identify individuals.
- Used outside its original purpose.
- Transferred to an unsuitable country, tenant, or vendor.

### 3.2. Field-Level Classification

A single record may contain both public and restricted fields. Do not classify an entire database at one level and let every consumer read every field.

For example, a customer record might include:
- `customer_id`: internal identifier.
- `display_name`: personal data.
- `email`: personal data.
- `payment_token`: restricted credential-like reference.
- `support_note`: free-form text that may unexpectedly contain sensitive details.

### 3.3. Metadata Can Also Be Sensitive

Resource names, tenants, IP addresses, timestamps, and user-service relationships can reveal system structure or individual activity. Never assume metadata is public by default.

### 3.4. Classification Propagation

When data is joined, enriched, aggregated, or exported, evaluate the classification of the output. Aggregated outputs can remain sensitive if they allow inferring specific individuals or activities.

## 4. Data Flow Inventory

An inventory documents known flows and provides the basis for threat modeling, access reviews, privacy reviews, and incident response.

### 4.1. Recommended Inventory Fields

| Field | Contents |
|---|---|
| Flow ID | Stable flow identifier |
| Business purpose | Business purpose |
| Data owner | Data owner |
| Source | Origin or collection source |
| Destination | Consumer or recipient |
| Data elements | Fields or data groups |
| Classification | Sensitivity level |
| Subject/tenant | Data subject or tenant |
| Processing | Transformations, joins, enrichment, or scoring |
| Channel | HTTPS, mTLS, queue, file, stream |
| Storage | Database, cache, object store, log |
| Identity | Principal and workload identity |
| Authorization | Policy, role, or relationship |
| Region/location | Processing and storage locations |
| Retention | Retention duration and deletion conditions |
| Third parties | Processors, subprocessors, and integrations |
| Controls | Encryption, masking, audit, DLP |
| Evidence | DFD, approvals, contracts, policies, and review date |

### 4.2. The Inventory Must Reflect Copies

A single flow can produce many copies:
- Request bodies in application memory.
- Messages in queues.
- Database records.
- Cache entries.
- Search indexes.
- Log events.
- Analytics tables.
- Backup snapshots.
- Export files.
- Support attachments.

Record all copies and downstream consumers; documenting only the source and primary database fails to capture the full data flow.

### 4.3. Inventory Discovery Sources

Combine architecture docs, API schemas, database schemas, IaC, cloud audits, service catalogs, queue subscriptions, log pipelines, backup policies, and owner interviews. Every source has blind spots; verify against owners and runtime evidence.

## 5. Components of a Data Flow Diagram

A DFD illustrates how data travels through a system and across trust boundaries.

Core components:
- **External entity:** users, partners, devices, or external systems.
- **Process:** applications, services, functions, or processing jobs.
- **Data store:** databases, object storage, caches, queues, or file stores.
- **Data flow:** data transmission paths between components.
- **Trust boundary:** boundaries where trust assumptions or control authority change.
- **Security control:** authentication, authorization, encryption, validation, auditing, or DLP.

~~~mermaid
flowchart LR
    U[Customer / Browser] -->|Sensitive request over TLS| G[API Gateway]
    G -->|Authenticated request| A[Application service]
    A -->|Authorized query| D[(Customer database)]
    A -->|Minimized event| Q[Message queue]
    Q -->|Scoped subscription| W[Worker]
    W -->|Aggregated fields| R[(Analytics store)]
    A -->|Redacted event| L[Central log platform]
    A -->|Approved fields| P[External processor]
    K[Key management service] --> D
    K --> R
    M[Audit and DLP monitoring] --> G
    M --> A
    M --> Q
~~~

The diagram is illustrative. Production DFDs must depict trust boundaries, data classifications, protocols, identities, keys, regions, and copies. Never include real secrets or customer data in widely shared diagrams or docs.

### 5.1. Level 0 and Level 1

- Level 0 shows overall context: actors, the system, and external partners.
- Level 1 decomposes a process into services, stores, queues, and integrations.
- Deeper levels focus on high-risk flows or boundaries.

Do not attempt to draw every implementation detail upfront. Start with the highest-impact flows and add detail where control verification is needed.

### 5.2. Annotations on Each Flow

Annotate data type/classification, direction, protocol, identity, purpose, region, encryption, and retention. If an attribute is unknown, mark it unknown and assign an owner to verify.

## 6. Trust Boundaries and Data Boundaries

A trust boundary is where data crosses into a domain with a different identity, policy, governance, or trust level.

Examples:
- Browser/user device to Internet-facing API.
- API gateway to internal service.
- One service to another service.
- Application to database or message broker.
- One cloud account to another account.
- One tenant to another tenant.
- Internal network to SaaS provider.
- Production to non-production.
- One region or country to another region/country.
- Runtime to logging, analytics, or backup platforms.

### 6.1. Boundaries Are Not Just Network Boundaries

Two services in the same VPC can belong to different trust domains. Conversely, two systems over the Internet can establish trust via mTLS, signed messages, strong identities, and policies.

### 6.2. Re-Evaluate Trust at Every Boundary

At each transition point:
- Authenticate sender or workload identity.
- Enforce authorization for the specific data/action.
- Validate schema, size, and encoding.
- Restrict forwarded fields.
- Protect transport and keys.
- Record appropriate audit logs.
- Define retry, replay, and failure behavior.

### 6.3. Do Not Trust Data Simply Because It Comes from an Internal Service

Internal services can be compromised or return malformed payloads. Consumers must validate data and verify authorization context appropriately.

## 7. Data Lifecycle

Data flows must be examined across the entire lifecycle, not only at transmission time.

~~~mermaid
flowchart TD
    A[Collect] --> B[Validate and classify]
    B --> C[Use / process]
    C --> D[Transmit / share]
    D --> E[Store / replicate]
    E --> F[Retain / archive]
    F --> G{Purpose or retention ends?}
    G -- No --> E
    G -- Yes --> H[Delete / anonymize]
    H --> I[Verify deletion and close lineage]
~~~

### 7.1. Collection

Collect only necessary data, from authorized sources, with appropriate notice and purpose.

### 7.2. Processing

Identify which processes read, transform, join, enrich, or infer from the data. Restrict raw data access when consumers need only reduced-sensitivity outputs.

### 7.3. Transmission

Use appropriate channels, mutually authenticate where needed, and protect integrity/confidentiality.

### 7.4. Storage

Identify data stores, replicas, caches, indexes, backups, regions, encryption, and access policies.

### 7.5. Sharing

Document recipients, purposes, fields, durations, policy/contractual bases, and revocation methods.

### 7.6. Retention

Retain data according to purpose, policy, and applicable obligations. Never keep data indefinitely simply because storage is cheap or cleanup jobs do not exist yet.

### 7.7. Deletion

Plan deletion across primary stores, caches, indexes, queues, exports, and backups per retention design. Backups may require time to expire; document status and how deletion requests are handled.

## 8. Data Minimization and Purpose Limitation

**Data minimization** means collecting, transmitting, and storing only the fields required for the defined purpose. Reducing data shrinks the impact if a component is compromised.

### 8.1. Field Minimization

APIs or events should transmit only fields the consumer requires. For instance, analytics might need only transaction category, amount band, and date bucket rather than a full customer profile.

### 8.2. Purpose Limitation

Do not reuse data for a new purpose merely because the system already holds it. Evaluate purpose compatibility, policies, and approvals before onboarding new consumers.

### 8.3. Derived Data

Hashes, aggregates, scores, or feature vectors can still be sensitive if they enable linking or inferring individuals. Never automatically classify derived data as anonymous.

### 8.4. Collection Defaults

Disable unnecessary collection. For optional fields, avoid collecting by default without a clear purpose.

### 8.5. Data Minimization at API Boundaries

Use explicit response DTOs/schemas instead of serializing entire database entities directly. Inspect hidden fields, nested objects, and metadata that could be returned unintentionally.

## 9. Data in Transit

Data in transit is data moving between clients, services, data stores, or third parties.

Controls:
- Use appropriate TLS for HTTP/APIs and supported protocols.
- Verify hostnames and certificate chains.
- Use mTLS for service-to-service communication when required by the threat model.
- Authenticate both sender and recipient.
- Protect message integrity and prevent replay.
- Restrict protocols and ciphers to the security baseline.
- Avoid putting secrets or PII in URL query strings.
- Never downgrade to plaintext when TLS fails.
- Manage certificates and private keys across their lifecycle.

### 9.1. TLS Does Not Replace Authorization

TLS protects the transport channel; it does not prove the caller is permitted to read a resource. Consumers still need application-layer authorization.

### 9.2. Internal Traffic

Internal traffic also needs protection aligned with classification and threat model. Network segmentation does not replace identity and encryption where required.

### 9.3. Message Integrity

For webhooks or events traversing multiple brokers, consider signatures, message authentication, sequence numbers, or idempotency keys. Choose controls suited to replay risks and the threat model.

### 9.4. URLs and Headers

Never place passwords, tokens, or sensitive data in URLs, as URLs appear in access logs, browser history, proxies, and referrers. Use headers/bodies with transport protection and proper redaction.

## 10. Data at Rest

Data at rest includes data in databases, object storage, filesystems, persistent caches, persistent queues, backups, snapshots, and archives.

### 10.1. Encryption at Rest

Apply encryption meeting platform baselines. Define the encryption scope: disk, database, table/column, object, or application-level.

### 10.2. Key Management

Control:
- Key owners and custodians.
- Key generation and origin.
- Access policies and separation of duties.
- Rotation and versioning.
- Backup/recovery.
- Auditing and alerting.
- Revocation and destruction.

Encryption is effective only when keys are protected and access policies do not grant broad decryption rights to every workload.

### 10.3. Database Encryption

Depending on risk, encryption may be needed at the storage layer, column level, or application level. Column encryption can affect queries and indexes; design according to use cases and the threat model.

### 10.4. Object Storage

Review bucket/container policies, public access settings, object ACLs, versioning, replication, lifecycle rules, and presigned URLs. Encryption does not stop an authorized principal from reading objects.

### 10.5. Backups and Snapshots

Backups usually hold complete copies. Separate backup operator permissions from data-reading permissions where appropriate; encrypt, restrict restores, and audit retention.

## 11. Data in Use and In-Memory Processing

Data in use is data actively being processed, computed, or displayed. Encryption at rest and in transit does not fully protect data when applications require plaintext.

Risks:
- Memory dumps or crash dumps containing payloads.
- Debuggers or profilers reading process memory.
- Log statements printing objects or exceptions.
- Shared memory or temporary files.
- Browser storage or client caches.
- Notebooks or analytics workspaces storing intermediate data.

Controls:
- Minimize how long sensitive data resides in memory where feasible.
- Restrict process debugging and dump access.
- Redact prior to logging or telemetry export.
- Isolate workloads and user contexts.
- Protect temporary files and swap per platform policy.
- Use secure enclaves/confidential computing only when requirements and threat models warrant them.
- Do not treat memory encryption as a universal silver bullet for every workload.

## 12. Identity and Authorization Across Data Flows

Every flow must identify the acting principal, accessed resources, and permitted actions.

### 12.1. Human Identity

User authentication must bind to verified sessions/tokens. Authorization must enforce roles, attributes, relationships, tenants, and resource scopes.

### 12.2. Workload Identity

Service accounts or workload identities must be issued per workload or trust domain. Avoid a single shared credential able to read every data store.

### 12.3. Service-to-Service

Authenticate calling services, verify audience/scope, and restrict endpoints/actions. Never trust arbitrary client-sent identity headers unless an authorized gateway strips and sets them securely.

### 12.4. Object-Level Authorization

Every request must check whether the caller is authorized for the specific record/object. Successfully authenticating does not entitle a user to read any object with a valid ID.

### 12.5. Tenant Isolation

Tenant context must come from verified tokens/identities or server-side mappings. Never trust client-supplied `tenant_id` without verification.

### 12.6. Least Privilege

Grant read permissions only on needed fields, tables, topics, buckets, and operations. Separate read, write, export, delete, administer, and key-management permissions.

## 13. Data Flows Across APIs and Microservices

APIs are a primary conduit for sensitive data. Both inbound and outbound flows require control.

### 13.1. Inbound Requests

- Authenticate callers.
- Enforce object- and action-level authorization.
- Validate schemas, sizes, encodings, and content types.
- Limit fields and nested objects.
- Prevent replay or duplicate operations where needed.
- Never log sensitive bodies by default.

### 13.2. Outbound Responses

Use schema/DTO allowlists. Avoid returning internal fields, secret references, hidden attributes, or unintended nested relations.

### 13.3. Service-to-Service

Define data contracts, caller identities, scopes, timeouts, retries, and failure behavior. A service should not pass entire records simply because a downstream service might use one piece.

### 13.4. API Gateways

Gateways can handle authentication, rate limiting, schema validation, and logging. Applications still require object-level authorization and business rules; the gateway is never the sole control.

### 13.5. GraphQL and Nested Queries

Enforce field-level authorization, resolver scoping, query depth/cost limits, and nested relationship checks. A sensitive field must not leak simply because the caller can read the parent object.

## 14. Queues, Event Streams, and Asynchronous Flows

Queues and event streams persist data longer than HTTP requests and often feed multiple consumers.

### 14.1. Event Minimization

Include only fields consumers need in events. Avoid publishing full database rows or complete customer profiles.

### 14.2. Producer and Consumer Identities

Separate permissions to publish, subscribe, manage topics, and read dead-letter queues. Consumers may read only topics/partitions belonging to their use case.

### 14.3. Retention and Replay

Messages persist in brokers, replicas, archives, and dead-letter queues. Define retention, replay authorization, and deletion behavior.

### 14.4. Schema Evolution

Schema changes can introduce sensitive fields. Review classification and consumer lists before publishing new versions.

### 14.5. Retries and Dead Letters

Payloads inside retry queues or dead-letter queues remain sensitive data. Restrict access, retention, exports, and support tooling.

### 14.6. Duplicate Delivery

Use idempotency and event identities to prevent duplicate processing from triggering unintended transactions or data sharing.

## 15. Logs, Traces, Metrics, and Telemetry

Observability is a separate data flow. Logs or traces can capture payloads, tokens, identifiers, URLs, and internal details.

### 15.1. Log Minimization

Log events, outcomes, and minimized identifiers. Never log passwords, access tokens, session cookies, private keys, or full payment data.

### 15.2. Trace Attributes

Never put PII, tokens, or raw request bodies into span attributes. Attributes may be exported to SaaS observability vendors and retained longer than application logs.

### 15.3. Metric Labels

Avoid labels containing user IDs, emails, account numbers, or high-cardinality identifiers. Metrics are often widely shared and long-retained.

### 15.4. Redaction

Redact at the source or instrumentation layer before data leaves the trust boundary. Dashboard-side redaction does not remove data already ingested.

### 15.5. Access and Retention

Restrict who can search raw logs/traces. Set retention by purpose and classification; separate operational troubleshooting access from reading sensitive contents.

### 15.6. Debug Modes and Support Bundles

Debug modes may log additional payloads. Enable them time-boundedly with approval, narrow scope, and verification that they are disabled afterward.

## 16. Caches, Search Indexes, and Temporary Stores

Caches and indexes are frequently overlooked when mapping data flows.

### 16.1. Caches

Caches can hold sessions, profiles, responses, tokens, or query results. Require TTLs, access controls, namespace/tenant isolation, and invalidation.

### 16.2. Shared Caches

Prevent key collisions or missing tenant scopes from serving tenant A's data to tenant B. Cache keys must include full required context, and the server must enforce authorization.

### 16.3. Search Indexes

Indexes can retain copies after source records are updated or deleted. Ensure update/delete propagation and field-level access controls.

### 16.4. Temporary Files

Exports, reports, upload staging, and processing files require owners, TTLs, path isolation, encryption, and cleanup. Never place temporary files inside web roots or uncontrolled shared directories.

### 16.5. Browser/Client Caches

Sensitive responses require appropriate cache directives. Evaluate `localStorage`, `IndexedDB`, browser caches, service workers, and screenshot/download paths.

## 17. Backups, Replicas, Archives, and Disaster Recovery

Backups and replicas extend the data flow beyond the primary system.

Define:
- Source and destination data stores.
- Regions/accounts and encryption keys.
- Backup operators and restore approvers.
- Retention and immutable backup policies.
- Replica lag and consistency.
- Read, export, and restore permissions.
- Restore testing and data masking.
- Deletion propagation.
- Recovery environments and access reviews.

### 17.1. Restores Are a New Data Flow

Restoring can introduce sensitive data into another environment or resurrect old credentials. Review target, owner, access, masking, and network isolation before restoring.

### 17.2. Backups Are Not Indefinite Archives

Define clear purposes and retention periods. Verify expired backups are deleted or disposed of per policy.

### 17.3. Immutable Backups

Immutable storage prevents unauthorized alteration or deletion, but does not prevent authorized readers from viewing data. Encryption, access control, and auditing are still required.

## 18. Third-Party Processors and Data Sharing

When data is sent to vendors, SaaS tools, analytics, payment gateways, or partners, trust boundaries and responsibilities shift.

### 18.1. Identifying Recipients

Record recipient, legal entity, service, region, subprocessors, and data categories—not just product names or hostnames.

### 18.2. Purpose and Data Scope

Define purpose, fields, frequency, retention, onward transfers, and usage rights. Send only the minimum required subset.

### 18.3. Contracts and Governance

Review contracts, DPAs, or security terms under applicable policies and laws. Specify breach notification, deletion, audits, subprocessors, and data return.

### 18.4. Technical Controls

Use TLS, authentication, scoped API keys, signed requests, IP/network restrictions where appropriate, rate limits, and audits. Vendor credentials require owners and rotation.

### 18.5. Data Return and Deletion

Upon contract termination, define export procedures, deletion verification, backup handling, and revocation of integration credentials.

### 18.6. Cross-Border Flows

Record source/destination regions, processing locations, backup locations, and support access locations. Assess transfer requirements under applicable regulations and contracts; never infer residency solely from the primary database region.

## 19. Data Transformation, Masking, and Tokenization

Transformations reduce risk but do not automatically anonymize data.

### 19.1. Masking

Replaces or obscures part of a field to reduce identifiability. Clarify whether masking is irreversible or reversible and who can access original values.

### 19.2. Tokenization

Replaces original data with a token while storing the mapping in a separate vault or service. Protect tokenization services and mapping stores because they can re-link data.

### 19.3. Pseudonymization

Replaces direct identifiers with pseudonyms. The data can still constitute personal data if it can be re-linked using auxiliary information.

### 19.4. Anonymization

Evaluate re-identification risk using auxiliary datasets, uniqueness, granularity, and repeated releases. Never label data anonymous merely because names were removed.

### 19.5. Aggregation

Aggregation reduces exposure, yet small groups or differencing queries can still reveal individuals. Apply thresholds, suppression, or privacy techniques as required.

### 19.6. Transformation Lineage

Record rules, versions, input classifications, and output classifications. When rules change, review all consumers and downstream copies.

## 20. Encryption and Key Management Across the Flow

Encryption must be designed at every stage of the flow, not solely at the database.

### 20.1. Encryption in Transit

Protect channels and verify peers. Account for TLS termination at gateways, proxies, or service meshes where data may return to plaintext on subsequent hops.

### 20.2. Encryption at Rest

Protect databases, objects, queues, logs, backups, snapshots, and exports. Verify each store individually rather than assuming uniform encryption defaults.

### 20.3. Application-Level Encryption

Fields can be encrypted before storage to limit impact from operator or database compromise. Design key access, searchability, rotation, backup, and recovery carefully.

### 20.4. Key Separation

Separate keys by environment, workload, tenant, or data domain when warranted by the threat model. Never share keys between test and production.

### 20.5. Key Rotation and Revocation

Define key owners, consumers, rotation windows, and data re-encryption procedures. Maintain a revocation and recovery plan if a key is suspected compromised.

### 20.6. Encryption Does Not Replace Access Control

A principal with both the key and data read access can obtain plaintext. Restrict permissions on both the data store and the key service.

## 21. Data Residency and Location Awareness

Data can touch multiple locations: collection regions, processing regions, storage regions, backup regions, support locations, and subprocessor locations.

Document:
- Where data is collected.
- Where applications process it.
- Where primary stores and replicas reside.
- Where backups/archives are stored.
- Where logs/telemetry are exported.
- Where vendors or support teams can access it.
- Transfer mechanisms and legal bases per policy.

Never assume data stays in a single country merely because the primary database sits there. CDNs, analytics, backups, and support tooling can introduce additional transfers.

## 22. Data Flows in Multi-Tenant Systems

In multi-tenant architectures, a single flow may carry data belonging to multiple customers or organizations.

### 22.1. Tenant-Aware Data Paths

Tenant context must be verified at ingress and preserved across services, queues, caches, databases, and analytics. Never trust arbitrary client-supplied tenant IDs.

### 22.2. Tenant Isolation at Every Store

Verify partitions, schemas, row-level policies, bucket prefixes, topics, cache keys, and search filters. An API-layer check is insufficient if background workers or export jobs omit tenant scoping.

### 22.3. Shared Analytics

Cross-tenant data aggregation requires purpose, policy, and re-identification controls. Never grant analysts raw cross-tenant access simply because they work within the same organization.

### 22.4. Cross-Tenant Sharing

Intentional sharing requires recipients, fields, expirations, approvals, and audits. Verify consumers cannot exploit object IDs to cross tenant boundaries.

### 22.5. Tenant Offboarding

When a tenant offboards, handle data stores, events, backups, exports, keys, caches, indexes, integrations, and evidence per retention policy.

## 23. Data Lineage and Downstream Dependencies

Data lineage describes where data comes from, how it has been transformed, and which consumers use it.

### 23.1. Lineage Graph

Record sources, transformations, destinations, and owners. Link datasets to jobs, tables, topics, dashboards, models, and exports.

### 23.2. Downstream Discovery

When classification or purpose changes, locate all downstream consumers and copies. Never update only the primary database while assuming copies update automatically.

### 23.3. Schema Changes

Adding sensitive fields to an event or table can elevate the classification of downstream datasets. Review schema contracts and downstream impact.

### 23.4. Data Quality and Integrity

Record origins, validations, transformation versions, and provenance. Corrupted integrity can drive incorrect business or authorization decisions.

### 23.5. Lineage Does Not Replace Authorization

Knowing where data travels does not mean consumers are permitted to receive it. Every edge requires its own purpose and authorization.

## 24. Threat Modeling for Sensitive Data Flows

Threat modeling identifies attackers, assets, entry points, boundaries, threats, and controls.

### 24.1. STRIDE Mapped to Data Flows

| Category | Flow Questions |
|---|---|
| Spoofing | Can the sender or workload be spoofed? |
| Tampering | Can payloads or metadata be modified? |
| Repudiation | Are audits sufficient for traceability? |
| Information disclosure | Could data reach the wrong consumer or log? |
| Denial of service | Could payloads, queues, or queries exhaust resources? |
| Elevation of privilege | Could consumers read or modify data outside scope? |

### 24.2. Attack Paths

Example: an attacker compromises a worker with broad queue subscription permissions, reads multi-tenant payloads, exports them to object storage, and uses presigned URLs to exfiltrate data externally. DFDs help identify each boundary and privilege that must be restricted.

### 24.3. Abuse Cases

Consider:
- Users tampering with object/tenant IDs.
- Service accounts reading entire buckets.
- Debug logs capturing full payloads.
- Retry queues retaining messages after deletion requests.
- Vendor API keys abused for bulk data export.
- Analytics joining multiple datasets to re-identify individuals.
- Backups restored into less-controlled environments.

### 24.4. Risk Treatment

Prioritize by sensitivity, volume, exposure, privilege, retention, detectability, and business impact. Assign owners, due dates, compensating controls, and residual risk.

## 25. DLP, Egress Control, and Data Loss Prevention

DLP and egress controls help detect or prevent sensitive data from leaving trust boundaries.

### 25.1. DLP Coverage

Define coverage across email, browsers, endpoints, cloud storage, APIs, database exports, SaaS, logs, and network egress. DLP cannot detect every data format or encoding.

### 25.2. Content Inspection

Use classification labels, patterns, fingerprints, or contextual signals. Manage false positives/negatives and exception workflows.

### 25.3. Egress Policies

Allowlist destinations, protocols, identities, and data categories. Restrict outbound connections from workloads handling sensitive data.

### 25.4. Alerts and Response

Tie alerts to owners, flow IDs, data classes, principals, and destinations. Establish verification, containment, and evidence-preservation procedures.

### 25.5. Do Not Rely on DLP Alone

DLP complements minimization, authorization, encryption, logging, and governance. If a service already holds permission to export all data, DLP cannot substitute for narrowing privileges.

## 26. Retention, Deletion, and Data Subject Requests

Retention must align with purpose and policy. Every store, replica, and downstream copy requires handling rules.

### 26.1. Retention Schedules

Record data types, purposes, retention periods, start triggers, and owners. Distinguish operational retention, audit retention, legal holds, and backup expiration.

### 26.2. Deletion Propagation

When deleting a record, address:
- Primary databases.
- Caches and search indexes.
- Queues/events and dead-letter queues.
- Data warehouses/lakes.
- Exports, reports, and file shares.
- Third-party processors.
- Replicas, snapshots, and backups.
- Derived datasets capable of re-linking.

### 26.3. Backup Limitations

Immutable or offline backups may not support immediate per-record deletion. Enforce expiration policies, restore filtering, and ensure deleted data is not re-introduced into production after restores.

### 26.4. Deletion Verification

Retain evidence that deletion requests were fulfilled per policy, while avoiding keeping the deleted data itself inside tickets or logs.

### 26.5. Legal Holds

Where legal holds or mandatory retention apply, procedures must define authority, scope, access restrictions, and expiration/review.

## 27. Third-Party Integrations and Data Processor Reviews

Before connecting a new processor, map the data flow and evaluate:
- Data categories and fields.
- Purpose and necessity.
- Recipient legal entity and subprocessors.
- Regions, transfer paths, and support access.
- Authentication, encryption, and key ownership.
- Retention, deletion, and backups.
- Incident notification and audits.
- Contracts, DPAs, and policy approvals.
- API scopes and rate limits.
- Exit, data return, and credential revocation.

### 27.1. Sandboxes vs. Production

Never send real data into sandboxes without explicit approval. Use synthetic or masked data. Sandbox credentials and endpoints must be isolated from production.

### 27.2. Vendor Support

Support access can create temporary data flows. Require just-in-time access, approval, appropriate session recording, data minimization, and expiration.

### 27.3. Subprocessors

Track subprocessors and where they process data. Changes in subprocessors or regions require re-evaluation per policy.

## 28. Monitoring and Auditing Sensitive Data Flows

Monitoring must observe both flow metadata and data access events.

### 28.1. Events to Collect

- Data exports, downloads, bulk reads, and shares.
- Principals, workload identities, and tenants.
- Resources/datasets and classifications.
- Destinations, regions, and protocols.
- Query volumes, record counts, and unusual access patterns.
- Secret/key accesses and decryption operations.
- Queue subscriptions, replays, and dead-letter access.
- Log/trace export configuration changes.
- Backup/restore and snapshot creation.
- Third-party integration changes.
- Retention/deletion operations.
- DLP alerts and policy exceptions.

### 28.2. Anomaly Signals

- Service accounts reading record volumes above baseline.
- Sensitive data sent to unfamiliar domains or regions.
- New consumers subscribing to sensitive topics.
- Exports occurring off-schedule or from unusual principals.
- Log levels changing and payloads beginning to appear in logs.
- Tenant context mismatching resources.
- Data stores becoming public or share links created without expiration.
- Backups copied to unapproved accounts.
- Data read after access was revoked.
- Deletion jobs failing or downstream copies persisting.

### 28.3. Auditing Without Storing Payloads

Log actor, action, resource, flow ID, record count, destination, and outcome. Never store raw payloads or secrets inside audit logs.

### 28.4. Correlation

Link API gateway, application, database, queue, cloud audit, DLP, and vendor events using non-sensitive request/trace IDs. Avoid using PII as correlation IDs unnecessarily.

## 29. Incident Response for Exposed Sensitive Data Flows

When sensitive data is suspected of traveling to the wrong place or being accessed without authorization:

### Step 1: Scope the Incident

Record flow ID, data categories, source, destination, tenants, principals, time window, volume, and involved systems. Never copy raw payloads into tickets.

### Step 2: Preserve Evidence

Collect access logs, API events, database audits, queue events, cloud audits, DLP alerts, network flows, and processor evidence. Protect evidence integrity and access.

### Step 3: Containment

Per the incident commander:
- Halt or throttle affected flows.
- Revoke suspected compromised tokens, keys, or service identities.
- Block unapproved destinations or consumers.
- Pause related exports, queue subscriptions, or integrations.
- Isolate publicly exposed or mis-shared resources.
- Preserve evidence before cleanup erases traces.

### Step 4: Identify Affected Data and Individuals

Determine fields, record counts, classifications, tenants, recipients, regions, and timeframes. Verify whether data was downloaded, retained, or forwarded onward.

### Step 5: Assess Obligations

Under applicable policies, contracts, and regulations, determine whether privacy/legal, customers, regulators, or processors must be notified and within what deadlines. Never infer legal obligations from a single technical indicator alone.

### Step 6: Remediate

Tighten authorization, fix data minimization, delete unauthorized copies per policy, rotate credentials, fix retention, and add DLP/monitoring.

### Step 7: Recover

Re-enable flows only after verifying recipients, identities, purpose, encryption, data scope, and monitoring. Check downstream consumers.

### Step 8: Lessons Learned

Update DFDs, inventories, threat models, contracts, data classifications, and regression tests. Assign owners and deadlines for each remediation item.

## 30. Controlled Testing Procedure for Sensitive Data Flows

### Step 1: Confirm Scope

Record flow ID, source, destination, data categories, tenants, principals, environments, protocols, and permitted actions. Explicitly list external systems and regions in scope.

### Step 2: Gather DFDs and Inventories Read-Only

Collect services, stores, queues, APIs, logs, backups, processors, identities, and trust boundaries. Do not retrieve real payloads if metadata suffices for verification.

### Step 3: Verify Classification and Purpose

Cross-check fields against classifications, purposes, owners, and retention. Confirm consumers receive only needed fields.

### Step 4: Test Authorization

Use test principals and synthetic records to verify tenant/resource access boundaries. Run negative tests with cross-tenant fixtures without reading real out-of-scope data.

### Step 5: Inspect Transport and Storage

Verify TLS, peer identities, encryption, key policies, backups, and replica metadata. Never export keys or secret values.

### Step 6: Inspect Copies and Observability

Check logs, traces, metrics, caches, queues, dead-letter queues, exports, and support bundles using non-sensitive canary values.

### Step 7: Test Third-Party Flows

Verify endpoints, identities, regions, scopes, retention, and deletion behavior using approved sandboxes/fixtures.

### Step 8: Test Lifecycle

Use fixture records to verify retention, deletion propagation, cache invalidation, and downstream cleanup. Never delete production data for testing.

### Step 9: Verify Monitoring

Generate approved test events to confirm audits, DLP, and alerts fire. Never trigger out-of-scope bulk exports or heavy traffic.

### Step 10: Document Evidence

Record flow ID, policy version, test principal, destination, control outcomes, and timestamps. Redact payloads, PII, tokens, and secrets.

## 31. Examples of Read-Only Verification Commands

The following commands illustrate how to inspect metadata or permissions in an approved environment. Replace placeholders with valid resources; never dump sensitive data.

Inspect subscriptions for a Kafka topic using an admin tool configured for read-only access:

~~~bash
kafka-consumer-groups --bootstrap-server BROKER --describe --group GROUP_ID
~~~

Inspect schema/table metadata in PostgreSQL:

~~~sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema NOT IN ('pg_catalog', 'information_schema');
~~~

Inspect role privileges on tables in PostgreSQL:

~~~sql
SELECT grantee, table_schema, table_name, privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'APP_SCHEMA';
~~~

Inspect Kubernetes Secret reference metadata in a Pod spec without reading Secret values:

~~~bash
kubectl get pod POD_NAME -n NAMESPACE -o jsonpath='{range .spec.containers[*].env[*]}{.name}{" "}{.valueFrom.secretKeyRef.name}{"\n"}{end}'
~~~

Check whether the current principal has permission to read Secrets:

~~~bash
kubectl auth can-i get secrets -n NAMESPACE
~~~

Check repository status containing DFDs or data contracts:

~~~bash
git status --short --branch
~~~

These commands may display internal schemas, topic names, namespaces, or metadata. Review outputs before saving or sharing. Never run full-table `SELECT` queries, export buckets, dump queue payloads, or read Secret objects during read-only inventorying.

## 32. Real-World Example: Payment Data Flow

An e-commerce application accepts orders and processes payments through a payment processor. Data includes customer ID, email, order ID, amount, currency, payment token, and transaction status.

Evaluation process:

1. **Collection:** the frontend sends order data over HTTPS; the server authenticates the user and checks order permissions.
2. **Minimization:** the application sends the processor only required fields; it never sends passwords or full customer profiles.
3. **Tokenization:** sensitive payment details are handled by the provider; the system stores only the payment token and transaction reference as designed.
4. **Identity:** the payment service uses a workload identity and narrowly scoped API credentials.
5. **Transport:** connections to the processor verify TLS and endpoint allowlists.
6. **Storage:** the order database stores tokens/references and status; encryption and access policies are enforced.
7. **Events:** the message queue receives only order ID, status, and amount needed by consumers; raw payment data is excluded from events.
8. **Analytics:** the warehouse receives de-identified or purpose-appropriate aggregated data.
9. **Logging:** logs capture request IDs, outcomes, and provider references; tokens and payment payloads are never logged.
10. **Backups:** database backups are encrypted with restricted restore rights and clear retention.
11. **Third party:** contracts, regions, subprocessors, retention, and deletion are reviewed.
12. **Deletion:** deletion requests are processed across primary stores and downstream copies per policy; transaction records retained under applicable obligations are managed separately.
13. **Monitoring:** alerts fire if the payment service exports anomalous volumes or calls unallowlisted endpoints.
14. **Incidents:** if API credentials are suspected exposed, revoke/rotate them, halt the flow, and identify affected transactions and recipients.

The desired outcome is that each consumer receives only needed data, credentials are narrowly scoped, and every copy has an owner, retention policy, and audit trail.

## 33. Sample Inventory Entry for a Sensitive Data Flow

Illustrative metadata example containing no real customer data:

~~~yaml
flow_id: ORDER-PAYMENT-01
business_purpose: process_order_payment
owner:
  business: commerce-platform
  technical: payment-service-team
data:
  classification: confidential
  elements:
    - order_id
    - customer_reference
    - amount
    - currency
    - payment_token
  excluded:
    - account_password
    - raw_payment_credential
source:
  system: order-api
  identity: order-api-workload
destination:
  system: approved-payment-processor
  region: approved-region
  identity: payment-api-client
processing:
  minimization: enabled
  tokenization: provider_managed
  validation: schema_and_business_rules
transport:
  protocol: HTTPS
  tls_verification: required
  destination_allowlist: enabled
storage:
  primary: order-database
  encryption_at_rest: enabled
  backup: encrypted
  retention: approved-records-policy
consumers:
  - payment-status-worker
  - finance-reconciliation
logging:
  raw_payload: prohibited
  correlation_id: non_sensitive
  redaction: enabled
third_party:
  contract_review: required
  subprocessor_review: required
  deletion_process: documented
monitoring:
  unusual_export: alerted
  destination_change: alerted
  access_audit: enabled
review:
  data_owner: commerce-platform
  date: "2027-05-01"
~~~

Values are illustrative only. Real inventories must verify data elements, recipients, regions, identities, contracts, retention, and controls. Never record raw data, tokens, or secrets in the inventory.

## 34. Common Mistakes

**Mapping only the main request-response path:** caches, queues, logs, backups, and analytics may retain copies.

**Classifying an entire database as internal:** specific fields may be restricted and require dedicated controls.

**Letting every consumer receive full records:** expands blast radius and violates data minimization.

**Assuming TLS is enough:** TLS does not replace authorization, minimization, key management, or endpoint validation.

**Treating the internal network as trusted:** internal services can still be compromised or misconfigured.

**Logging payloads for debugging:** logs/traces can become a second sensitive data store.

**Using client-supplied tenant IDs:** background workers or APIs may process the wrong tenant's data.

**Not controlling queue replays:** stale messages can be re-read after permissions or purposes change.

**Forgetting dead-letter queues:** payloads may linger for long periods and be accessible to broad operators.

**Equating masking with anonymization:** data can still be re-identified via mappings or auxiliary datasets.

**Ignoring backups and replicas:** data deleted from primary stores can persist in copies.

**Failing to evaluate vendor subprocessors:** data may travel onward to parties absent from the inventory.

**Sharing keys across environments:** a test compromise can jeopardize production.

**Not tracking data lineage:** makes it impossible to identify downstream consumers after schema or purpose changes.

**Relying on DLP alone:** DLP does not replace minimization, access control, and governance.

**Failing to verify deletion propagation:** deletion requests may only be processed in the primary database.

## 35. Sensitive Data Flow Review Checklist

- [ ] Every critical flow has a Flow ID, purpose, and owner.
- [ ] Data elements are classified at the appropriate field or dataset level.
- [ ] Sources, processes, destinations, and external entities are mapped.
- [ ] DFDs mark trust boundaries, stores, channels, and identities.
- [ ] Consumers receive only required fields.
- [ ] Purposes and recipients are approved per policy.
- [ ] Tenant context is verified and preserved throughout the flow.
- [ ] Object-level authorization is enforced at every service.
- [ ] Dedicated workload identities and least privilege are enforced.
- [ ] TLS, peer verification, and message integrity fit the flow.
- [ ] Encryption at rest covers databases, objects, queues, logs, and backups.
- [ ] Keys have owners, access policies, rotation, and audits.
- [ ] Data in use, dumps, debug modes, and temporary files are protected.
- [ ] API responses use schema/DTO allowlists.
- [ ] Queues/topics define producer/consumer identities, ACLs, retention, and replay policies.
- [ ] Logs, traces, and metrics contain no secrets or sensitive payloads.
- [ ] Caches, search indexes, and temporary stores enforce tenant isolation and TTLs.
- [ ] Backups, replicas, snapshots, and archives have owners and retention.
- [ ] Third-party processors, subprocessors, and regions are inventoried.
- [ ] Contracts, deletion, and incident notifications are reviewed per policy.
- [ ] Masking, tokenization, and pseudonymization include re-identification assessments.
- [ ] Data lineage and downstream consumers are documented.
- [ ] DLP and egress monitoring cover critical flows.
- [ ] Retention, deletion, and legal holds have explicit procedures.
- [ ] Monitoring logs actor, action, resource, destination, and outcome.
- [ ] Alerts exist for bulk reads, unusual exports, and destination changes.
- [ ] Incident response and evidence-handling procedures exist.
- [ ] Access reviews and data flow reviews occur periodically.
- [ ] The inventory is updated whenever services, fields, consumers, or processors are added.
- [ ] Exceptions have owners, scopes, expirations, and compensating controls.

## 36. Conclusion

A sensitive data flow is the complete journey of sensitive data across people, applications, services, stores, networks, logs, backups, and third parties. The attack surface lies not only where data is stored, but everywhere it is collected, transformed, transmitted, copied, displayed, or deleted.

Secure design requires clear classification, inventories and DFDs with trust boundaries, explicit purposes, data minimization, identity and authorization at each consumer, proper encryption and key management, and control over every copy. Queues, caches, logs, telemetry, backups, and third-party processors must be treated as real data stores and recipients. Retention and deletion must follow lineage to handle downstream copies. Monitoring must detect anomalous access and exports without duplicating payloads into audit logs. Testing with synthetic or canary data validates flows without exposing real data.

## Key Terms to Remember

- **Sensitive data flow:** the flow of collecting, processing, transmitting, storing, sharing, and deleting sensitive data.
- **Data classification:** categorizing data by sensitivity and impact.
- **Data Flow Diagram (DFD):** a diagram of processes, data stores, external entities, flows, and trust boundaries.
- **Trust boundary:** a boundary where trust assumptions or control authority change.
- **Data minimization:** collecting and transferring only necessary data.
- **Purpose limitation:** restricting data usage to defined purposes.
- **Data in transit:** data actively moving between components.
- **Data at rest:** data in persistent or temporary storage.
- **Data in use:** data being processed at runtime.
- **Data lineage:** the origin, transformations, and downstream consumers of data.
- **Data owner:** the role accountable for data and its permitted uses.
- **Data processor:** a party processing data under defined purposes/instructions.
- **Pseudonymization:** replacing direct identifiers with pseudonyms while re-linking remains possible.
- **Tokenization:** replacing original data with tokens backed by a protected mapping.
- **Anonymization:** processing data so individuals can no longer be identified under applicable criteria.
- **DLP:** Data Loss Prevention, detecting and preventing data leakage.
- **Retention:** the duration and conditions for retaining data.
- **Deletion propagation:** propagating deletions across caches, indexes, replicas, and downstream copies.
- **Workload identity:** the identity of an application or service.
- **Least privilege:** granting only the minimum required permissions.
